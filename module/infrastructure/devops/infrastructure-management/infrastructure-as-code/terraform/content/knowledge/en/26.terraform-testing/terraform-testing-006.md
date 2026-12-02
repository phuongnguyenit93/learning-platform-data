# Sử dụng mock provider và override theo khả năng của phiên bản

## Mục tiêu

Một module Terraform thường cần provider để đọc data source và quản lý resource. Nếu mọi lần chạy test đều gọi API cloud thật, việc kiểm thử sẽ cần credential, mạng, account thử nghiệm và tài nguyên có chi phí. Test cũng có thể chậm hoặc không ổn định vì phụ thuộc trạng thái của dịch vụ bên ngoài. Mock provider và override trong Terraform test giúp thay thế dữ liệu provider trả về bằng dữ liệu giả có kiểm soát, để kiểm tra logic cấu hình mà không cần tạo hạ tầng thật cho các đối tượng được mock.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Kiểm thử Terraform`, bài này tập trung vào `mock_provider`, `mock_resource`, `mock_data`, `override_resource`, `override_data` và `override_module`, cùng cách chọn tính năng phù hợp với phiên bản Terraform đang dùng.

Sau khi hoàn thành, bạn có thể:

- Xác định phiên bản Terraform hỗ trợ `terraform test`, mock provider và override blocks.
- Dùng `mock_provider` để thay provider thật trong một test run.
- Thiết lập giá trị mặc định cho resource/data source giả bằng `mock_resource` và `mock_data`.
- Dùng `override_resource`, `override_data` và `override_module` để thay kết quả tại một địa chỉ cụ thể.
- Chọn `override_during = plan` hoặc `apply` khi test cần computed value ở thời điểm nhất định.
- Kết hợp provider thật và mock provider bằng alias khi cần thiết.
- Nhận biết giới hạn của dữ liệu giả và phần nào vẫn cần integration test.
- Tổ chức test case để kiểm tra cả tình huống thành công lẫn điều kiện lỗi.

## Khả năng phụ thuộc phiên bản Terraform

Các tính năng kiểm thử xuất hiện qua nhiều phiên bản. Không nên sao chép cú pháp mock vào một dự án đang chạy Terraform cũ mà chưa kiểm tra phiên bản CLI.

| Phiên bản Terraform | Khả năng liên quan |
|---|---|
| Trước 1.6 | Chưa có Terraform native test framework hiện hành với lệnh `terraform test` |
| 1.6.x | Có `terraform test`, test files và các run/assertions; chưa có mock provider framework |
| 1.7.0 trở lên | Có `mock_provider`, `mock_resource`, `mock_data` và các override blocks |

Để dùng các ví dụ trong bài, khai báo yêu cầu CLI phù hợp:

```hcl
terraform {
  required_version = ">= 1.7.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

`required_version` kiểm soát phiên bản Terraform CLI, còn `required_providers` xác định provider source và version constraint. Hai yêu cầu này độc lập. Lock file `.terraform.lock.hcl` giữ lựa chọn provider; nó không nâng cấp Terraform CLI.

Trong CI, kiểm tra phiên bản thực tế bằng `terraform version` và dùng một phiên bản CLI nằm trong constraint của root module. Nếu dự án cần hỗ trợ Terraform 1.6, có thể viết các test không dùng mock provider; những test dùng mock/override phải chạy trong job với Terraform 1.7 trở lên.

## Terraform test và mock hoạt động như thế nào?

Terraform test chạy các run trong một môi trường test riêng. Một run có thể thực hiện `plan` hoặc `apply`, kiểm tra kết quả bằng các `assert` block và truyền biến/provider configuration từ test file. Terraform test giữ state riêng cho các run và không thao tác vào state production của root module.

Mock provider thay provider thật bằng một provider giả nhưng dùng cùng schema resource/data source. Khi Terraform test chạy với mock provider:

- Các giá trị cấu hình được giữ theo input của resource/data source.
- Các thuộc tính `computed` chưa có giá trị được Terraform tạo dữ liệu giả.
- Không gọi API cloud của provider thật cho các đối tượng được mock.
- Các resource giả vẫn tham gia plan/apply trong test và được lưu trong state test tạm thời.

Mock provider không phải một provider mới được cài từ registry. Nó là khả năng của Terraform test framework, dựa trên schema của provider đã khai báo trong cấu hình. Vì vậy, vẫn cần khai báo provider source/version và chạy `terraform init` để Terraform có schema cần thiết.

## Mock provider mặc định

Giả sử root module tạo một S3 bucket:

```hcl
variable "bucket_name" {
  description = "Tên bucket logs."
  type        = string
}

resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  tags = {
    Environment = "test"
    Owner       = "platform"
  }
}
```

Tạo test file `tests/bucket.tftest.hcl`:

```hcl
mock_provider "aws" {}

run "bucket_uses_expected_name_and_tags" {
  command = plan

  variables {
    bucket_name = "example-test-logs"
  }

  assert {
    condition     = aws_s3_bucket.logs.bucket == "example-test-logs"
    error_message = "Bucket phải dùng đúng tên được truyền vào."
  }

  assert {
    condition     = aws_s3_bucket.logs.tags["Owner"] == "platform"
    error_message = "Bucket phải có tag Owner=platform."
  }
}
```

`mock_provider "aws" {}` tạo provider giả cho provider local name `aws`. Test có thể kiểm tra giá trị cấu hình trong plan mà không cần AWS credentials hoặc tạo bucket thật.

Chạy test bằng:

```shell
terraform init
terraform test
```

Lệnh trên chỉ minh họa cách chạy; trong assignment này không thực hiện các lệnh kiểm thử. Mock provider phù hợp để kiểm tra logic cấu hình, biểu thức, tags và quan hệ giữa các resource mà không cần gọi API cloud.

## Giá trị giả do Terraform tự sinh

Mock provider tự sinh dữ liệu cho các thuộc tính computed nếu test không cung cấp giá trị cụ thể. Quy tắc chung gồm:

| Kiểu dữ liệu | Giá trị giả mặc định |
|---|---|
| Number | `0` |
| Boolean | `false` |
| String | Chuỗi ngẫu nhiên gồm 8 ký tự chữ/số |
| List, set, map | Collection rỗng |
| Object | Các thuộc tính con bắt buộc được sinh đệ quy theo quy tắc tương ứng |

Các giá trị required vẫn phải được cấu hình theo schema. Mock provider chỉ tạo dữ liệu cho các thuộc tính computed; nó không tự điền mọi input bắt buộc còn thiếu.

Giá trị tự sinh giúp test chạy mà không cần API, nhưng có thể không giống định dạng thật. Ví dụ ARN, ID, CIDR, DNS name hoặc resource identifier do mock sinh ra có thể chỉ là chuỗi ngẫu nhiên và không thỏa biểu thức kiểm tra định dạng của ứng dụng. Khi test phụ thuộc vào hình dạng dữ liệu, hãy cung cấp giá trị mặc định cụ thể bằng `mock_resource`, `mock_data` hoặc override block.

## Đặt giá trị mặc định bằng mock_resource và mock_data

`mock_resource` thiết lập giá trị mặc định cho resource type được chỉ định; `mock_data` làm điều tương tự cho data source. Các block này nằm bên trong `mock_provider`.

Ví dụ:

```hcl
mock_provider "aws" {
  mock_resource "aws_s3_bucket" {
    defaults = {
      arn = "arn:aws:s3:::example-test-logs"
    }
  }

  mock_data "aws_ami" {
    defaults = {
      id           = "ami-0123456789abcdef0"
      architecture = "x86_64"
      name         = "company-approved-test-image"
    }
  }
}
```

Trong ví dụ:

- Mọi `aws_s3_bucket` được mock bằng provider này có thể dùng ARN mặc định đã khai báo.
- Data source `aws_ami` có các computed value phù hợp để test logic chọn image.
- Thuộc tính computed không được chỉ định vẫn dùng quy tắc sinh dữ liệu mặc định.

Giá trị trong `defaults` áp dụng cho các instance của resource/data source type tương ứng trong mock provider đó. Nếu cần một giá trị khác cho đúng một địa chỉ, dùng override block có `target` cụ thể.

### Chọn thời điểm sinh giá trị bằng override_during

Mặc định, mock provider tạo computed values trong giai đoạn apply; ở plan, giá trị đó thường còn unknown và hiển thị `(known after apply)`. Có thể yêu cầu Terraform tạo giá trị ngay trong plan:

```hcl
mock_provider "aws" {
  override_during = plan
}
```

Các giá trị hợp lệ là `plan` hoặc `apply`:

- `plan`: computed values được tạo trong plan và được dùng lại khi apply.
- `apply`: computed values được tạo trong apply; plan có thể vẫn thể hiện unknown.

Có thể đặt `override_during` riêng trong `mock_resource`, `mock_data` hoặc override block để thay hành vi ở phạm vi cụ thể. Thiết lập cục bộ sẽ ưu tiên hơn thiết lập kế thừa từ `mock_provider`.

Dùng `plan` khi assertion cần đọc một computed value ngay trong plan. Giữ `apply` khi test cần mô phỏng việc giá trị chỉ xuất hiện sau thao tác apply. Không chọn `plan` chỉ để làm mọi giá trị trở nên known; cần giữ đúng hành vi mà test muốn xác minh.

## Override một resource cụ thể

`override_resource` thay kết quả của một resource tại địa chỉ cụ thể. Terraform không gọi provider thật cho resource bị override; các giá trị trong `values` được dùng thay kết quả provider.

Ví dụ root module có:

```hcl
resource "aws_instance" "api" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Test file:

```hcl
mock_provider "aws" {}

run "api_instance_has_private_address" {
  command = plan

  override_resource {
    target = aws_instance.api
    values = {
      id         = "i-test-api-001"
      private_ip = "10.20.1.15"
    }
  }

  assert {
    condition     = aws_instance.api.private_ip == "10.20.1.15"
    error_message = "Instance API phải có private IP trong dải test."
  }
}
```

`target` là resource address trong cấu hình. `values` cung cấp những giá trị cần thay thế. Các giá trị phải phù hợp schema và kiểu dữ liệu của provider. Override hữu ích khi test logic downstream phụ thuộc vào ID hoặc thuộc tính do provider trả về, nhưng không cần kiểm tra quá trình provider tạo resource đó.

Override một resource không có nghĩa mọi resource khác trong cấu hình cũng bị thay thế. Những resource/data source còn lại vẫn dùng provider configuration của run. Nếu chúng có thể gọi API thật, hãy mock provider tương ứng hoặc override chúng riêng.

## Override một data source cụ thể

`override_data` thay dữ liệu provider trả về cho một data source address. Đây là cách hữu ích để test các nhánh logic dựa trên dữ liệu discovery mà không cần truy vấn cloud thật.

Ví dụ root module:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["123456789012"]

  filter {
    name   = "name"
    values = ["company-approved-*"]
  }
}

resource "aws_instance" "api" {
  ami           = data.aws_ami.approved.id
  instance_type = var.instance_type
}
```

Test file:

```hcl
mock_provider "aws" {}

run "uses_approved_ami" {
  command = plan

  override_data {
    target = data.aws_ami.approved
    values = {
      id           = "ami-test-approved"
      architecture = "x86_64"
      name         = "company-approved-test-image"
    }
  }

  assert {
    condition     = aws_instance.api.ami == "ami-test-approved"
    error_message = "Instance phải sử dụng AMI đã được test cung cấp."
  }
}
```

Khi data source bị override, Terraform dùng các giá trị trong `values` thay cho việc gọi provider để đọc target đó. Có thể dùng override để mô phỏng nhiều tình huống: AMI hợp lệ, kiến trúc không tương thích, subnet không đủ điều kiện hoặc data source trả về kết quả rỗng theo schema phù hợp.

## Override toàn bộ module

`override_module` thay output của một module call. Terraform không tạo các resource nằm bên trong module bị override. Đây là cách cô lập module consumer khỏi chi tiết triển khai của module dependency.

Giả sử root module gọi:

```hcl
module "network" {
  source = "./modules/network"
}

resource "aws_instance" "api" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = module.network.private_subnet_id
}
```

Test file:

```hcl
mock_provider "aws" {}

run "api_uses_private_subnet" {
  command = plan

  override_module {
    target = module.network
    outputs = {
      private_subnet_id = "subnet-test-private-001"
      vpc_id             = "vpc-test-001"
    }
  }

  assert {
    condition     = aws_instance.api.subnet_id == "subnet-test-private-001"
    error_message = "API phải được đặt trong private subnet."
  }
}
```

`outputs` phải khớp với tên output mà module consumer đang tham chiếu. Module bị override không tạo resource bên trong, vì vậy test này chỉ xác minh cách consumer sử dụng output của module network; nó không kiểm tra logic tạo VPC, subnet hoặc route của module network. Hãy có test riêng cho module dependency đó.

## Phạm vi đặt override và thứ tự ưu tiên

Override blocks có thể đặt ở:

- Root level của file `.tftest.hcl` để áp dụng cho các run trong file.
- Bên trong một `run` block để chỉ áp dụng cho run đó.
- Bên trong `mock_provider` đối với `override_resource` và `override_data`.
- Mock data file dùng chung với `mock_provider`.

Khi cùng target được khai báo ở nhiều phạm vi, override cục bộ trong run có độ ưu tiên cao hơn override ở cấp file. Override có thể sử dụng cùng provider thật hoặc mock provider. Với target bị override, Terraform dùng giá trị thay thế và không gọi provider cho target đó.

Ví dụ một override chung ở cấp file và một override riêng cho run:

```hcl
mock_provider "aws" {}

override_data {
  target = data.aws_ami.approved
  values = {
    id           = "ami-default-test"
    architecture = "x86_64"
  }
}

run "uses_default_ami" {
  command = plan

  assert {
    condition     = aws_instance.api.ami == "ami-default-test"
    error_message = "Run đầu phải dùng AMI mặc định của file test."
  }
}

run "uses_special_ami" {
  command = plan

  override_data {
    target = data.aws_ami.approved
    values = {
      id           = "ami-special-test"
      architecture = "arm64"
    }
  }

  assert {
    condition     = aws_instance.api.ami == "ami-special-test"
    error_message = "Run thứ hai phải dùng AMI được override riêng."
  }
}
```

Trong ví dụ, override trong run thứ hai ghi đè giá trị cấp file cho run đó. Khi thiết kế test suite, nên đặt mock dùng chung ở cấp file và chỉ override cục bộ khi một test case cần dữ liệu khác biệt.

## Kết hợp provider thật và mock provider

Một test suite đôi khi cần gọi một dịch vụ thật để lấy dữ liệu setup, nhưng muốn mock provider cloud để kiểm tra phần còn lại. Provider thật và mock provider cùng dùng local provider name, vì vậy cần alias để phân biệt.

Ví dụ:

```hcl
provider "aws" {
  alias  = "real"
  region = "ap-southeast-1"
}

mock_provider "aws" {
  alias = "mock"
}

run "unit_test_with_mock_aws" {
  command = plan

  providers = {
    aws = aws.mock
  }
}
```

Trong run này, provider configuration `aws` của root module được ánh xạ sang mock alias. Nếu một run khác cần provider thật, có thể ánh xạ sang `aws.real`, nhưng run đó sẽ cần credential, network và có thể gọi API thật. Không trộn provider thật vào test unit một cách vô tình; hãy đặt tên run và mục đích rõ ràng.

Với module yêu cầu nhiều provider alias qua `configuration_aliases`, test phải truyền đúng từng alias trong `providers` map. Kiểm tra module contract để không bỏ sót alias hoặc ánh xạ nhầm account/region.

## Chia sẻ dữ liệu mock qua mock data file

Nếu nhiều test file cần cùng tập dữ liệu mặc định, có thể lưu `mock_resource` và `mock_data` trong file có đuôi `.tfmock.hcl` hoặc `.tfmock.json`, rồi tham chiếu bằng `source` trong `mock_provider`.

Ví dụ `tests/mocks/aws.tfmock.hcl`:

```hcl
mock_resource "aws_s3_bucket" {
  defaults = {
    arn = "arn:aws:s3:::shared-test-bucket"
  }
}

mock_data "aws_ami" {
  defaults = {
    id           = "ami-shared-test"
    architecture = "x86_64"
  }
}
```

Test file sử dụng:

```hcl
mock_provider "aws" {
  source = "./mocks/aws.tfmock.hcl"
}
```

Có thể kết hợp `source` với các mock block khai báo trực tiếp trong `mock_provider`. Nếu cùng một resource/data type xuất hiện ở cả hai nơi, khai báo trực tiếp trong `mock_provider` có độ ưu tiên cao hơn dữ liệu từ source file. Giữ mock data gọn, có tên thể hiện mục đích và không chứa secret thật.

## Chọn mock provider hay override?

| Nhu cầu | Cơ chế phù hợp | Lý do |
|---|---|---|
| Thay toàn bộ tương tác provider trong test | `mock_provider` | Tất cả resource/data của provider dùng dữ liệu giả |
| Đặt giá trị mặc định cho mọi resource cùng type | `mock_resource` | Tái sử dụng computed defaults theo resource type |
| Đặt giá trị mặc định cho mọi data source cùng type | `mock_data` | Tái sử dụng dữ liệu discovery giả |
| Thay kết quả một resource cụ thể | `override_resource` | Target theo resource address |
| Thay kết quả một data source cụ thể | `override_data` | Mô phỏng dữ liệu API đọc về |
| Bỏ qua toàn bộ module dependency | `override_module` | Consumer chỉ nhận output giả, không tạo resource bên trong module |
| Cần giá trị computed ngay khi plan | `override_during = plan` | Giúp assertion trong plan đọc được giá trị |
| Cần xác minh tương tác với API thật | Provider thật và integration test | Mock không xác minh hành vi dịch vụ thật |

Mock provider là lựa chọn tốt khi phần lớn tương tác với một provider đều có thể giả lập. Override phù hợp khi chỉ một vài target cần dữ liệu được kiểm soát hoặc cần cô lập một module dependency. Có thể kết hợp hai cách trong cùng test file.

## Thiết kế test case có giá trị

Mocking chỉ hữu ích nếu test kiểm tra một hành vi có ý nghĩa. Không nên chỉ assert rằng một thuộc tính bằng chính giá trị đã hard-code trong mock mà không xác minh logic module.

Một bộ test cho module triển khai ứng dụng có thể gồm:

1. **Happy path:** AMI đúng kiến trúc, subnet riêng hợp lệ và instance dùng đúng input.
2. **Sai kiến trúc:** override data source trả AMI `arm64` trong khi module yêu cầu `x86_64`; xác minh condition hoặc validation chặn cấu hình.
3. **Thiếu output dependency:** override module với output không đúng kiểu hoặc thiếu output bắt buộc để xác minh module consumer xử lý hợp đồng.
4. **Computed value:** dùng `mock_resource` để đặt ID/ARN có định dạng ổn định rồi kiểm tra output của module.
5. **Nhiều môi trường:** dùng biến khác nhau cho dev/prod và kiểm tra policy/configuration branch tương ứng.
6. **Resource không mong muốn:** assert plan/configuration không tạo public IP hoặc resource ngoài phạm vi.

Với test âm tính, cần xác minh chính xác lỗi mong muốn. Nếu mục tiêu là kiểm tra variable validation hoặc precondition, tạo input sai để Terraform test run thất bại theo cách có thể dự đoán. Không dùng mock value ngẫu nhiên để tạo test âm tính vì kết quả có thể không ổn định.

## Giới hạn của mock và override

Mocking giảm phụ thuộc vào hạ tầng thật nhưng không chứng minh provider/API hoạt động đúng. Cần nhớ:

- Mock provider vẫn dựa trên schema provider đã cài; nó không thay thế việc kiểm tra tương thích schema/version.
- Giá trị computed tự sinh có thể không đúng định dạng thực tế hoặc không thỏa ràng buộc nghiệp vụ.
- Mock không kiểm tra IAM permission, network path, eventual consistency hoặc quota của cloud.
- `override_resource` và `override_data` bỏ qua lời gọi provider cho target; chúng không kiểm tra cách provider thực hiện thao tác.
- `override_module` bỏ qua resource bên trong module; cần test riêng module bị override.
- Test `command = plan` kiểm tra kế hoạch và biểu thức, không chứng minh tài nguyên đã hoạt động sau triển khai.
- Test `command = apply` với mock vẫn không tạo cloud resource thật, nhưng test state giả có thể chứa giá trị và output cần review.
- Provider thật có thể vẫn được dùng nếu test file không ánh xạ mock đúng cách hoặc còn resource/data source ngoài phạm vi mock.

Do đó, nên kết hợp unit-style Terraform tests với một số integration tests chạy trên account/project test có giới hạn quyền. Mock test kiểm tra logic nhanh; integration test xác minh hành vi với provider và dịch vụ thật.

## Bảo vệ dữ liệu và credential trong test

Mock data không cần chứa credential thật. Không sao chép access key, password, private key hoặc secret production vào `.tftest.hcl`, `.tfmock.hcl`, output hay test artifact. Dùng chuỗi giả không có giá trị truy cập và không giống secret thật.

Nếu test suite có provider thật cho một bước setup, cấp identity tạm thời và quyền tối thiểu. Tách run integration khỏi run unit mock, giới hạn quyền đọc saved plan/log và không commit state hoặc artifact chứa dữ liệu nhạy cảm.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Terraform báo không nhận ra `mock_provider` | CLI thấp hơn 1.7.0 | Nâng phiên bản CLI cho test job hoặc bỏ tính năng mock/override khỏi test file chạy trên CLI cũ |
| Mock provider vẫn cần tải provider package | Terraform cần schema provider thật để biết resource/data attributes | Khai báo source/version và chạy init; mock chỉ thay tương tác API |
| Test báo thiếu required argument | Mock provider không tự sinh giá trị cho required input | Cung cấp đầy đủ thuộc tính bắt buộc trong cấu hình resource/data |
| Assertion nhận chuỗi ngẫu nhiên hoặc collection rỗng | Computed value đang dùng dữ liệu giả mặc định | Đặt `defaults` bằng `mock_resource`/`mock_data` hoặc dùng override cụ thể |
| Assertion trong plan thấy `(known after apply)` | Mock mặc định sinh computed value ở apply | Dùng `override_during = plan` khi test cần giá trị known trong plan |
| Override không áp dụng | `target` sai địa chỉ hoặc type không khớp | Kiểm tra resource/data/module address và schema |
| Module vẫn tạo resource dù có override | Override target không phải module call đúng hoặc module khác vẫn được gọi | Kiểm tra `target = module.<name>` và output references |
| Một số API vẫn bị gọi thật | Chưa mock provider tương ứng hoặc run ánh xạ provider sai | Dùng `mock_provider` đúng local name/alias và kiểm tra `providers` map |
| Test pass nhưng triển khai thật thất bại | Mock không mô phỏng API, IAM, network hoặc quota | Bổ sung integration test và kiểm tra provider thật trong môi trường test |
| Hai test cần dữ liệu khác nhau nhưng dùng chung defaults | Mock provider defaults áp dụng cho nhiều instance cùng type | Dùng override theo target trong từng run |

## Quy trình đưa mock/override vào CI/CD

Một pipeline có thể chia thành các bước:

```text
Pull request
    |
    v
Kiểm tra Terraform CLI >= 1.7 cho mock tests
    |
    v
terraform init -lockfile=readonly
    |
    v
terraform fmt / validate
    |
    v
terraform test (mock provider + overrides)
    |
    v
Plan review / policy gate
    |
    v
Integration test với provider thật trong môi trường test
    |
    v
Approval và triển khai
```

Gợi ý vận hành:

- Pin Terraform CLI trong CI và xác minh phiên bản trước khi chạy test.
- Dùng lock file đã commit để tải đúng provider schema.
- Chạy mock tests thường xuyên trong pull request vì nhanh và không cần cloud credentials.
- Chạy integration tests theo lịch hoặc ở các thay đổi có rủi ro phù hợp.
- Tách identity của integration test khỏi credential production.
- Lưu kết quả test, phiên bản CLI/provider và commit SHA để truy vết.
- Không tự động bỏ qua mock test chỉ vì CLI cũ; báo rõ version incompatibility.

## Checklist review test mock và override

- [ ] Terraform CLI của test job từ 1.7.0 trở lên.
- [ ] Provider source/version được khai báo và lock file đã commit.
- [ ] `mock_provider` dùng đúng local provider name.
- [ ] Provider alias và `providers` map được ánh xạ đúng trong từng run.
- [ ] Required attributes có giá trị cấu hình hợp lệ.
- [ ] Computed values quan trọng được đặt defaults hoặc override ổn định.
- [ ] `override_during` phù hợp với thời điểm assertion cần dữ liệu.
- [ ] Target address của override trỏ đúng resource/data/module.
- [ ] `override_module` chỉ dùng khi test không cần xác minh phần triển khai bên trong module đó.
- [ ] Test có cả happy path và các trường hợp lỗi quan trọng.
- [ ] Test mock không bị nhầm là bằng chứng provider/API thật hoạt động.
- [ ] Integration test được duy trì cho các luồng cần xác minh trên dịch vụ thật.
- [ ] Không có credential hoặc secret thật trong mock data và artifact.

## Bài tự kiểm tra

1. Terraform 1.6 và 1.7 khác nhau như thế nào về khả năng mock provider?
2. `mock_provider` thay thế thành phần nào và vì sao vẫn cần cài provider package?
3. Mock provider tự sinh giá trị cho thuộc tính nào? Required attributes cần được xử lý ra sao?
4. Khi nào nên dùng `mock_resource` và khi nào nên dùng `override_resource`?
5. `override_data` khác `override_module` ở target và dữ liệu thay thế như thế nào?
6. `override_during = plan` giúp giải quyết vấn đề gì?
7. Vì sao mock test pass không chứng minh IAM permission hoặc network connectivity đúng?
8. Khi kết hợp provider thật và mock provider cùng namespace, cần dùng alias và `providers` map ra sao?

Bạn hoàn thành bài khi có thể viết test dùng mock provider để kiểm tra logic module, đặt dữ liệu giả có chủ đích cho computed attributes, override đúng resource/data/module target và giải thích phần nào vẫn cần integration test với provider thật.

Trong module Terraform, hãy dùng mock provider để thay tương tác API trong test và dùng override để kiểm soát kết quả của một target cụ thể. Chọn tính năng theo phiên bản CLI, cung cấp computed values có định dạng ổn định và giữ integration test cho các hành vi phụ thuộc cloud thật. Mock giúp kiểm thử nhanh, nhưng kết quả chỉ có ý nghĩa khi test xác minh đúng logic và ranh giới của phần được giả lập.

## Tài liệu tham khảo

- [Terraform test: Provider mocking](https://developer.hashicorp.com/terraform/language/tests/mocking)
- [Terraform test: Configuration language](https://developer.hashicorp.com/terraform/language/tests)
