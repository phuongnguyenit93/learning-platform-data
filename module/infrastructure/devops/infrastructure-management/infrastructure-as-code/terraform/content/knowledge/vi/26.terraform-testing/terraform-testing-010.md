# Chọn kiểm thử có ý nghĩa thay vì chỉ lặp lại cấu trúc cấu hình

**Chương: Kiểm thử Terraform**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Một cấu hình Terraform có thể hợp lệ về cú pháp nhưng vẫn triển khai sai ý định: mở cổng mạng quá rộng, chọn sai subnet, bỏ qua encryption, tạo số lượng instance không đúng hoặc công bố output không phù hợp với consumer.

Kiểm thử có ý nghĩa cần xác minh hành vi và hợp đồng mà module cam kết, thay vì chỉ lặp lại từng dòng HCL trong assertion. Nếu cấu hình khai báo instance type là t3.small rồi test chỉ xác nhận resource cũng có instance type là t3.small, bài test có thể xanh nhưng không chứng minh thiết kế đáp ứng yêu cầu về capacity, môi trường hay bảo mật.

Bài học này trình bày cách chọn mục tiêu kiểm thử, phân tầng các loại kiểm tra, sử dụng Terraform native tests, mock provider, kiểm thử trường hợp hợp lệ và không hợp lệ, đánh giá ranh giới plan/apply, xây dựng integration/acceptance tests và đưa kết quả vào CI/CD.

## 1. Kiểm thử cần trả lời câu hỏi nào?

Trước khi viết test, hãy mô tả hành vi mong đợi bằng ngôn ngữ vận hành. Ví dụ:

- Mạng production phải dùng CIDR nằm trong dải đã được phê duyệt.
- Instance production phải dùng subnet private.
- Database phải bật encryption và deletion protection.
- Module phải từ chối input sai định dạng hoặc ngoài giới hạn.
- Consumer chỉ nhận các output cần thiết, không nhận secret.
- Một cấu hình staging không được vô tình tạo resource production.
- Thay đổi một input không liên quan không được làm thay đổi resource khác.

Mỗi câu hỏi nên dẫn đến một hoặc nhiều assertion có thể quan sát được. Test tốt giúp người review hiểu điều gì sẽ được bảo vệ nếu cấu hình thay đổi trong tương lai.

| Yêu cầu | Hành vi cần xác minh |
|---|---|
| Production cần ít nhất hai instance | Input một instance phải bị từ chối |
| Database cần encryption | Resource plan phải khai báo encryption bật |
| Module chỉ quản lý subnet private | Subnet CIDR và route association phải thuộc phạm vi private |
| Output là contract công khai | Output có ID cần thiết và không xuất credential |
| Staging dùng sizing nhỏ hơn production | Mỗi environment phải chọn đúng sizing policy |

Hãy bắt đầu từ yêu cầu và rủi ro. Sau đó mới chọn cơ chế kiểm thử và dữ liệu test.

## 2. Phân biệt kiểm tra cú pháp, kiểm tra cấu hình và kiểm thử hành vi

Các lệnh và công cụ Terraform có vai trò khác nhau:

| Lớp kiểm tra | Ví dụ | Điều có thể phát hiện |
|---|---|---|
| Format | terraform fmt -check | Định dạng HCL không thống nhất |
| Init và provider resolution | terraform init | Provider/module source hoặc version không thể khởi tạo |
| Static validation | terraform validate | Cấu trúc, kiểu dữ liệu và tham chiếu không hợp lệ |
| Native module tests | terraform test | Hành vi module qua assertion và các run |
| Plan review | terraform plan | Thay đổi Terraform dự kiến thực hiện |
| Integration test | Plan/apply trong môi trường thử nghiệm | Tương tác giữa module, provider và dịch vụ thật |
| Acceptance test | Tạo, kiểm tra và dọn resource trên cloud | Hành vi thực tế của hạ tầng và API |
| Policy/security scan | TFLint, Checkov, Trivy, OPA/Conftest | Quy tắc chất lượng, bảo mật và tuân thủ |

terraform validate không chứng minh cấu hình đạt yêu cầu nghiệp vụ. terraform plan cũng không tự chứng minh mọi assertion của hệ thống đã đúng. Mỗi lớp bổ sung một loại bằng chứng khác nhau.

Không nên gọi một cấu hình là đã được kiểm thử đầy đủ chỉ vì fmt, validate hoặc plan chạy thành công.

## 3. Chọn test theo rủi ro và hợp đồng module

Module Terraform thường có ba nhóm hợp đồng:

1. **Input contract:** kiểu dữ liệu, giá trị hợp lệ, mặc định và quan hệ giữa các input.
2. **Resource contract:** resource nào được tạo, với thuộc tính bảo mật, network, capacity và lifecycle nào.
3. **Output contract:** dữ liệu nào được công bố cho consumer và kiểu/ý nghĩa của dữ liệu đó.

Ví dụ module network có thể cam kết:

- Chỉ chấp nhận CIDR IPv4 hợp lệ.
- Mỗi môi trường có CIDR được cấp riêng.
- VPC bật DNS support.
- Subnet ứng dụng thuộc đúng VPC.
- Tag Environment luôn phản ánh input.
- Output chỉ công bố VPC ID và subnet IDs.

Test nên kiểm tra các cam kết này. Không cần tạo assertion cho mọi thuộc tính nếu thuộc tính đó không đại diện cho hành vi hoặc rủi ro cần bảo vệ.

## 4. Một test có ý nghĩa khác gì một test lặp lại HCL?

Giả sử module luôn tạo một security group. Test chỉ kiểm tra resource tồn tại sẽ không phát hiện ingress rule mở toàn bộ internet ở một port quản trị.

Test có ý nghĩa cần kiểm tra yêu cầu bảo mật, chẳng hạn:

- Không có ingress từ 0.0.0.0/0 cho port quản trị.
- Chỉ CIDR của mạng VPN được phép truy cập.
- Egress rule tuân theo policy của module.

Test sau chỉ lặp lại cấu hình:

~~~hcl
assert {
  condition     = aws_instance.application.instance_type == "t3.small"
  error_message = "The instance type must be t3.small."
}
~~~

Nếu yêu cầu thực tế là production cần ít nhất một loại instance có capacity đã phê duyệt, assertion trên quá hẹp. Nó khóa một giá trị cụ thể mà không kiểm tra lý do chọn giá trị.

Một assertion tốt hơn có thể kiểm tra policy theo environment hoặc giới hạn capacity đã được định nghĩa. Ví dụ, test xác minh production không dùng sizing thuộc nhóm development, và input invalid bị từ chối.

## 5. Chọn các lớp test phù hợp

Không phải mọi module đều cần một bộ acceptance test lớn. Có thể phân lớp theo chi phí và độ tin cậy:

| Lớp | Phạm vi | Chi phí | Khi nên dùng |
|---|---|---|---|
| Static checks | HCL, type, provider/module requirements | Thấp | Mọi thay đổi |
| Unit-style module tests | Input, resource arguments, outputs và điều kiện | Thấp đến trung bình | Module có logic hoặc policy |
| Integration tests | Kết hợp module và provider/API | Trung bình đến cao | Các thành phần tương tác |
| Acceptance tests | Tạo và kiểm tra hạ tầng thật | Cao | Module cung cấp resource quan trọng hoặc hành vi provider cần xác nhận |
| Policy tests | Security, compliance và organization rules | Thấp đến trung bình | Hạ tầng có yêu cầu quản trị |

Chạy nhiều test nhỏ và nhanh cho từng thay đổi; dành test dùng cloud thật cho các luồng có giá trị cao. Cách này giúp CI cung cấp phản hồi sớm mà vẫn giữ bằng chứng cho các hành vi chỉ xác minh được trên nền tảng thật.

## 6. Terraform native test framework

Terraform hỗ trợ test files có phần mở rộng .tftest.hcl hoặc .tftest.json. Test file chứa các khối như run, assert, variables, provider và mock_provider tùy phiên bản.

Terraform native testing framework được giới thiệu từ Terraform 1.6.0. Mock provider được bổ sung từ Terraform 1.7.0. Hãy pin Terraform CLI version và chỉ dùng cú pháp được phiên bản dự án hỗ trợ.

Ví dụ cấu trúc thư mục:

~~~text
network-module/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── tests/
    └── network.tftest.hcl
~~~

Terraform tìm test files ở thư mục module root và thư mục tests theo quy ước của test framework. Một test file có thể chứa nhiều run blocks để kiểm tra các trường hợp khác nhau.

Chạy test bằng:

~~~bash
terraform test
~~~

Lệnh này thực thi các run trong test files. Test có thể dùng plan mode hoặc apply mode; cần khai báo rõ mode phù hợp với mục tiêu và tác động mong muốn.

## 7. Ví dụ module có input contract rõ ràng

Giả sử module network tạo một VPC và cần xác minh CIDR cùng environment.

File versions.tf:

~~~hcl
terraform {
  required_version = ">= 1.7.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"
    }
  }
}
~~~

File variables.tf:

~~~hcl
variable "vpc_cidr" {
  description = "IPv4 CIDR block for the VPC"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR block."
  }
}

variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment must be development, staging, or production."
  }
}
~~~

File main.tf:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
~~~

File outputs.tf:

~~~hcl
output "vpc_id" {
  description = "Identifier of the managed VPC"
  value       = aws_vpc.main.id
}

output "environment" {
  description = "Environment associated with the VPC"
  value       = var.environment
}
~~~

Module này có các cam kết kiểm thử được: CIDR phải hợp lệ, environment thuộc danh sách cho phép, DNS support và DNS hostnames phải bật, tag Environment phải phản ánh input.

## 8. Test positive case bằng plan mode

Một positive test xác minh input hợp lệ tạo ra cấu hình resource đúng với hợp đồng.

File tests/network.tftest.hcl:

~~~hcl
mock_provider "aws" {}

run "accepts_valid_production_network" {
  command = plan

  variables {
    vpc_cidr    = "10.20.0.0/16"
    environment = "production"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.20.0.0/16"
    error_message = "The VPC must use the approved production CIDR."
  }

  assert {
    condition     = aws_vpc.main.enable_dns_support
    error_message = "DNS support must be enabled."
  }

  assert {
    condition     = aws_vpc.main.tags["Environment"] == "production"
    error_message = "The Environment tag must match the selected environment."
  }
}
~~~

Mock provider cho phép test đánh giá cấu hình mà không cần tạo VPC thật. Plan mode phù hợp với các assertion về input và resource arguments đã biết trong plan.

Test này không chứng minh AWS API thật sẽ chấp nhận mọi thuộc tính hoặc resource có thể hoạt động trong môi trường cloud. Nó xác minh hợp đồng cấu hình và logic Terraform trong phạm vi mock provider.

## 9. Test negative case và validation failure

Chỉ kiểm tra input hợp lệ là chưa đủ. Module cũng cần từ chối input sai.

Có thể bổ sung run:

~~~hcl
run "rejects_invalid_cidr" {
  command = plan

  variables {
    vpc_cidr    = "10.20.0.0/33"
    environment = "production"
  }

  expect_failures = [
    var.vpc_cidr
  ]
}

run "rejects_unknown_environment_name" {
  command = plan

  variables {
    vpc_cidr    = "10.30.0.0/16"
    environment = "prod"
  }

  expect_failures = [
    var.environment
  ]
}
~~~

expect_failures giúp test xác nhận một lỗi được mong đợi xuất hiện ở đúng đối tượng, chẳng hạn variable validation. Điều này khác với việc test chỉ chấp nhận bất kỳ lỗi nào; một lỗi provider hoặc lỗi cấu hình không liên quan không nên làm test negative trở thành xanh.

Khi thiết kế negative tests, hãy xác định failure address hoặc đối tượng cần thất bại. Nếu test fail vì lý do khác, cần coi đó là lỗi test hoặc lỗi cấu hình.

## 10. Kiểm thử ranh giới và trường hợp biên

Các giá trị ở ranh giới thường bộc lộ lỗi mà happy path không phát hiện.

Ví dụ với input:

- CIDR nhỏ nhất hoặc lớn nhất được module chấp nhận.
- Danh sách rỗng và danh sách có một phần tử.
- Số lượng instance bằng min, bằng max và vượt max.
- Environment viết hoa/thường không đúng quy ước.
- Object thiếu optional attribute.
- Map có key không hợp lệ.
- Boolean bật/tắt tính năng bảo mật.

Một bảng test case có thể giúp nhóm nhìn thấy khoảng trống:

| Trường hợp | Input | Kết quả mong đợi |
|---|---|---|
| CIDR production hợp lệ | CIDR thuộc dải đã cấp | Plan được |
| CIDR sai prefix | 10.20.0.0/33 | Validation thất bại |
| Environment hợp lệ | staging | Plan được |
| Environment không hợp lệ | prod | Validation thất bại |
| Số instance tại min | 2 | Được chấp nhận |
| Số instance dưới min | 1 | Bị từ chối nếu policy yêu cầu ít nhất hai |

Không cần liệt kê mọi tổ hợp input nếu chúng không tạo ra hành vi khác nhau. Chọn các trường hợp đại diện cho nhánh logic, ranh giới và rủi ro.

## 11. Kiểm thử output contract

Output là giao diện giữa module và consumer. Test output nên xác minh:

- Output có tồn tại và có kiểu dữ liệu mong muốn.
- Giá trị output trỏ đến đúng resource hoặc đúng input.
- Collection có key ổn định.
- Output không công bố credential hoặc dữ liệu không nên chia sẻ.

Ví dụ trong test run:

~~~hcl
assert {
  condition     = output.environment == "production"
  error_message = "The module must publish the selected environment."
}
~~~

Trong plan mode, ID do provider tạo có thể unknown. Không viết assertion yêu cầu ID có một giá trị cụ thể nếu mock provider chưa cung cấp giá trị đó. Hãy kiểm tra thuộc tính đã biết trong plan, hoặc dùng mock/default phù hợp nếu cần kiểm tra output computed.

Không kiểm tra secret bằng cách in giá trị ra test output. Với output nhạy cảm, hãy xác minh sensitivity contract và quyền truy cập ở các lớp phù hợp; đừng đưa secret vào assertion message.

## 12. Test behavior thay vì kiểm tra tên resource

Một module có thể đổi tên resource hoặc di chuyển resource vào module con mà không làm thay đổi hành vi bên ngoài. Test phụ thuộc quá sâu vào địa chỉ nội bộ có thể hỏng khi refactor dù contract vẫn đúng.

Ưu tiên kiểm tra:

- Output public của module.
- Thuộc tính resource ảnh hưởng trực tiếp tới yêu cầu.
- Điều kiện bảo mật hoặc giới hạn capacity.
- Resource được tạo hoặc không được tạo theo input.
- Quan hệ giữa các resource mà consumer cần dựa vào.

Chỉ kiểm tra resource address nội bộ khi address là một phần quan trọng của mục tiêu test, chẳng hạn cần xác minh for_each tạo đúng instance keys hoặc module phải duy trì một state address ổn định.

Nếu mọi assertion đều tham chiếu sâu vào implementation, việc đổi tên resource có thể buộc sửa hàng loạt test mà không làm tăng độ tin cậy.

## 13. Test điều kiện tạo resource và logic chọn môi trường

Một module có thể tạo resource tùy input. Test nên xác minh cả nhánh bật và nhánh tắt.

Ví dụ:

~~~hcl
variable "enable_flow_logs" {
  description = "Whether VPC flow logs should be enabled"
  type        = bool
  default     = true
}

resource "aws_flow_log" "vpc" {
  count = var.enable_flow_logs ? 1 : 0

  vpc_id          = aws_vpc.main.id
  traffic_type    = "ALL"
  log_destination = var.flow_log_destination_arn
}
~~~

Các test có thể xác minh:

- Khi enable_flow_logs = true, một flow log instance được đưa vào plan.
- Khi enable_flow_logs = false, không có flow log instance.
- Khi bật flow logs, destination ARN phải hợp lệ hoặc được kiểm tra bằng precondition phù hợp.

Với count, test có thể kiểm tra số instance hoặc resource address trong run context theo cấu trúc module. Hãy chọn assertion dựa trên API test framework và tránh gắn test với chi tiết không thuộc contract.

## 14. Mock provider và giới hạn của mock

Mock provider giúp chạy test mà không gọi API thật. Từ Terraform 1.7.0, test framework hỗ trợ khai báo mock provider và một số cơ chế override để kiểm soát dữ liệu resource/data source trong test.

Ví dụ tối thiểu:

~~~hcl
mock_provider "aws" {}
~~~

Mock phù hợp để:

- Kiểm tra logic HCL.
- Kiểm tra resource arguments đã biết trong plan.
- Kiểm tra input validation và các nhánh điều kiện.
- Tránh phụ thuộc credential cloud trong test nhanh.

Mock không chứng minh:

- API thật chấp nhận cấu hình.
- IAM policy có quyền đúng.
- Resource được tạo thành công trong account thật.
- Dịch vụ thực hiện đúng hành vi runtime.
- Provider và cloud service tương tác không có lỗi.

Không nên biến mock test thành bằng chứng duy nhất cho một module quản lý database, IAM hoặc network có rủi ro cao. Cần thêm integration hoặc acceptance test cho các hành vi quan trọng.

## 15. Khi nào cần override resource hoặc data source?

Mock provider có thể tạo giá trị giả cho các thuộc tính computed. Khi test cần một kết quả cụ thể, có thể dùng cơ chế override phù hợp với phiên bản Terraform.

Ví dụ về ý tưởng override data source:

~~~hcl
run "uses_selected_ami" {
  command = plan

  variables {
    environment = "staging"
  }

  override_data {
    target = data.aws_ami.application

    values = {
      id           = "ami-0123456789abcdef0"
      architecture = "x86_64"
    }
  }

  assert {
    condition     = aws_instance.application.ami == "ami-0123456789abcdef0"
    error_message = "The application instance must use the selected AMI."
  }
}
~~~

Override giúp cô lập test khỏi kết quả động của data source. Tuy nhiên, cần kiểm tra cú pháp và khả năng hỗ trợ trong Terraform CLI đã pin. Không dùng override để giả lập hành vi provider mà test đang có nhiệm vụ xác minh; khi đó nên dùng provider thật trong môi trường thử nghiệm.

## 16. Plan mode và apply mode trong Terraform tests

Test run có thể thực hiện ở plan mode hoặc apply mode.

| Mode | Hành vi | Phù hợp với |
|---|---|---|
| command = plan | Lập kế hoạch, không tạo hạ tầng thật | Kiểm tra input, resource arguments, policy và điều kiện có thể đánh giá trong plan |
| command = apply | Thực hiện thay đổi trong test run | Kiểm tra tương tác provider và kết quả resource thực tế |

Plan mode nhanh và phù hợp cho phần lớn unit-style tests. Apply mode cần credential, quyền cloud và môi trường an toàn.

Ví dụ:

~~~hcl
run "creates_network_in_sandbox" {
  command = apply

  variables {
    vpc_cidr    = "10.40.0.0/16"
    environment = "development"
  }

  assert {
    condition     = output.vpc_id != ""
    error_message = "A VPC identifier must be available after apply."
  }
}
~~~

Apply mode có thể tạo resource thật. Terraform test cố gắng dọn các resource được tạo bởi test run sau khi hoàn tất, nhưng cleanup có thể thất bại do quyền, dependency, API hoặc resource protection. Vì vậy, test apply phải dùng account/project sandbox, tên tài nguyên dễ nhận diện, budget và quy trình xử lý resource còn sót.

Không chạy apply tests trong production chỉ để kiểm tra một module.

## 17. Kiểm thử module có nhiều provider hoặc nhiều region

Module sử dụng provider alias cần test mapping và hành vi theo từng cấu hình.

Những điều nên xác minh:

- Child module khai báo đúng configuration_aliases.
- Root module truyền đúng provider qua providers map.
- Resource quan trọng chọn đúng alias.
- Output hoặc resource không bị tạo ở sai region/account.
- CI identity có quyền phù hợp với từng provider configuration.

Mock provider có thể kiểm tra logic cấu hình, nhưng không chứng minh credential alias thực sự trỏ đến đúng account. Integration test nên xác minh account identity và region trong một môi trường được kiểm soát.

Không viết test chỉ dựa trên tên alias như primary hoặc secondary. Tên alias là nhãn do người viết đặt; test integration cần kiểm tra danh tính thực tế nếu account boundary quan trọng.

## 18. Integration test và acceptance test

Khi một hành vi phụ thuộc vào provider API hoặc dịch vụ cloud, cần test với môi trường thật.

Ví dụ các hành vi phù hợp:

- VPC và subnet được tạo trong đúng account/region.
- Security group thực sự chặn hoặc cho phép luồng mạng dự kiến.
- Database encryption và deletion protection có hiệu lực.
- IAM role có thể thực hiện đúng thao tác và bị từ chối với thao tác ngoài quyền.
- Resource có thể update hoặc destroy theo lifecycle mong đợi.

Integration test thường xác minh một nhóm thành phần hoạt động cùng nhau. Acceptance test kiểm tra kết quả cuối theo tiêu chí người dùng hoặc vận hành.

Một test thực tế cần xác định:

- Account/project riêng cho test.
- Provider identity giới hạn quyền.
- Tên resource duy nhất theo lần chạy.
- Budget và giới hạn tài nguyên.
- Timeout và retry phù hợp.
- Cách cleanup và cách phát hiện resource còn sót.
- Quy trình xử lý khi apply thành công nhưng test hoặc cleanup thất bại.

## 19. Kiểm thử bảo mật và policy

Một module có thể tạo resource hợp lệ về schema nhưng vi phạm policy tổ chức. Ví dụ:

- Security group mở SSH/RDP ra internet.
- Bucket không bật encryption.
- Database không bật deletion protection.
- IAM policy dùng wildcard quá rộng.
- Resource production thiếu tags ownership.
- Public endpoint được bật ngoài ý muốn.

Có thể dùng policy-as-code hoặc security scanners để kiểm tra những quy tắc này. Tùy repository, nhóm có thể dùng Checkov, Trivy, TFLint, OPA/Conftest hoặc công cụ nội bộ.

Nên phân biệt:

- Static policy scan đọc cấu hình và phát hiện pattern rủi ro.
- Terraform test xác minh contract/hành vi trong test run.
- Integration test xác minh quyền và hành vi thực tế.

Không một công cụ đơn lẻ chứng minh toàn bộ hệ thống an toàn. Kết hợp các lớp kiểm tra theo mức độ rủi ro.

## 20. Test phải phát hiện được thay đổi sai

Một cách đánh giá chất lượng test là tự hỏi: nếu ai đó vô tình thay đổi cấu hình theo hướng sai, test có thất bại không?

| Thay đổi sai | Test nên phát hiện |
|---|---|
| Bỏ bật encryption | Assertion encryption thất bại |
| Mở port quản trị cho mọi IP | Policy/security assertion thất bại |
| Dùng CIDR sai | Variable validation hoặc network contract test thất bại |
| Tạo một instance thay vì hai trong production | Environment/capacity test thất bại |
| Đưa secret vào output | Output contract/security scan thất bại |
| Bỏ deletion protection | Resource policy assertion thất bại |

Nếu thay đổi sai vẫn làm toàn bộ test xanh, test chưa bảo vệ yêu cầu đó. Đây là lý do nên chọn assertion theo hành vi và rủi ro thay vì chỉ xác nhận resource tồn tại hoặc giá trị đúng bằng hằng số đã chép từ HCL.

## 21. Tránh test mong manh và assertion dư thừa

Một số test tạo cảm giác có độ bao phủ cao nhưng khó bảo trì:

- Assertion cho mọi thuộc tính dù không có yêu cầu tương ứng.
- So sánh toàn bộ plan text, kể cả phần có thể thay đổi theo Terraform/provider version.
- Phụ thuộc vào thứ tự resource hoặc nội dung log không ổn định.
- Kiểm tra tên resource nội bộ thay vì contract.
- Dùng mock data quá giống implementation nên không phát hiện lỗi.
- Một test duy nhất kiểm tra quá nhiều hành vi không liên quan.

Hãy chia test theo hành vi, đặt tên theo mục tiêu và giữ assertion nhỏ. Một lỗi nên chỉ ra yêu cầu nào không còn được đáp ứng.

Test cũng cần có tính độc lập: không dựa vào state còn lại từ lần test trước, không dùng chung resource name có thể xung đột và không phụ thuộc thứ tự thực thi trừ khi có lý do.

## 22. Tổ chức test data và môi trường

Test data cần dễ hiểu và không chứa thông tin production. Với Terraform:

- Dùng CIDR dành riêng cho môi trường test.
- Dùng tên resource có tiền tố test và định danh lần chạy.
- Không hardcode credential.
- Không dùng ID resource thật của production trong mock hoặc fixture.
- Dùng provider version đã pin.
- Tách backend/state test khỏi backend production.
- Dọn resource test sau khi hoàn thành.

Với test chỉ dùng plan và mock provider, có thể chạy thường xuyên mà không cần cloud credential. Với test apply, dùng sandbox có giới hạn quyền và chi phí.

Nếu nhiều test chạy song song, cần bảo đảm resource name, state và account không va chạm. Có thể dùng workspace hoặc backend tách biệt theo run, nhưng phải xác nhận quyền và cleanup.

## 23. Đưa Terraform tests vào CI/CD

Một pipeline kiểm thử thường có thể chia thành các bước:

1. Kiểm tra format.
2. Khởi tạo provider/module dependencies.
3. Validate cấu hình.
4. Chạy unit-style Terraform tests.
5. Chạy static policy/security scans.
6. Tạo plan cho môi trường đích và lưu artifact an toàn.
7. Yêu cầu review/phê duyệt theo policy.
8. Chạy integration/acceptance tests trong sandbox theo lịch hoặc khi thay đổi rủi ro cao.

Ví dụ các lệnh thường dùng:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform test
~~~

Tùy module và test, init với backend=false có thể phù hợp cho validation/test không cần kết nối backend từ xa. Một số test apply hoặc test phụ thuộc remote state cần cấu hình backend/provider riêng.

Pipeline nên pin Terraform CLI và provider versions để kết quả có thể tái lập. Lưu test logs và plan artifacts theo quyền truy cập phù hợp; chúng có thể chứa thông tin nhạy cảm.

Không tự động apply chỉ vì test xanh. Test chứng minh một số hợp đồng và hành vi đã được kiểm tra; plan production vẫn cần review tác động và phê duyệt theo quy trình.

## 24. Khi nào nên dùng terraform test và khi nào dùng công cụ khác?

| Nhu cầu | Công cụ/cách làm |
|---|---|
| Kiểm tra HCL format | terraform fmt |
| Kiểm tra cấu trúc và provider schema | terraform validate |
| Kiểm tra input, resource arguments, output và điều kiện | terraform test |
| Kiểm tra thay đổi thực tế dự kiến | terraform plan |
| Kiểm tra cloud API và resource thật | Integration/acceptance test |
| Kiểm tra policy bảo mật | Checkov, Trivy, OPA/Conftest hoặc policy engine |
| Kiểm tra style và best practices Terraform | TFLint hoặc quy tắc nội bộ |

Chọn công cụ theo câu hỏi cần trả lời. Không cần dùng một test framework để thay thế mọi lớp kiểm tra.

## 25. Quy trình thiết kế một bộ test có ý nghĩa

Trước khi viết test:

1. Đọc contract của module: inputs, resources, outputs và lifecycle.
2. Xác định rủi ro nếu cấu hình sai.
3. Viết các yêu cầu thành hành vi quan sát được.
4. Chọn test layer phù hợp: static, unit-style, integration hoặc acceptance.
5. Xác định dữ liệu đầu vào hợp lệ, không hợp lệ và trường hợp biên.
6. Chọn plan mode, apply mode hoặc mock provider.
7. Viết assertion mô tả yêu cầu, không chỉ lặp lại giá trị HCL.
8. Kiểm tra negative cases và expected failures.
9. Xác định test nào cần cloud thật và cách cleanup.
10. Đưa test nhanh vào CI cho mọi thay đổi; đặt test tốn kém vào workflow phù hợp.
11. Đánh giá test có phát hiện được một số thay đổi sai có chủ đích hay không.
12. Cập nhật test khi contract thay đổi, không sửa test chỉ để hợp thức hóa regression.

## 26. Ví dụ ma trận kiểm thử module network

Một ma trận ngắn giúp nhóm nhìn thấy phạm vi hành vi:

| Mục tiêu | Loại test | Kết quả mong đợi |
|---|---|---|
| CIDR hợp lệ | Positive unit-style | Plan thành công |
| CIDR sai | Negative unit-style | Variable validation thất bại |
| Environment sai | Negative unit-style | Variable validation thất bại |
| DNS support bật | Resource contract | Assertion đúng |
| Tag Environment đúng | Resource contract | Giá trị tag khớp input |
| Output VPC ID có mặt | Output contract | Output được công bố |
| VPC tạo được trong sandbox | Integration | API tạo thành công |
| Network policy đúng | Acceptance/security | Kết nối cho phép/chặn đúng tiêu chí |
| Cleanup hoàn tất | Integration lifecycle | Không còn resource test |

Ma trận không yêu cầu mọi hàng đều chạy trong mỗi commit. Nó giúp xác định bằng chứng nào cần có và chọn tần suất phù hợp với chi phí/rủi ro.

## 27. Những lỗi thường gặp khi kiểm thử Terraform

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ chạy fmt và validate | Không phát hiện sai hành vi | Thêm test theo contract |
| Test lặp lại hằng số trong HCL | Test xanh nhưng không bảo vệ yêu cầu | Assertion theo policy/rủi ro |
| Chỉ kiểm tra happy path | Input sai và ranh giới không được bảo vệ | Thêm negative và boundary tests |
| Dùng mock để khẳng định API thật hoạt động | Bằng chứng không đúng phạm vi | Thêm integration/acceptance test |
| Chạy apply test trong production | Rủi ro downtime và chi phí | Dùng sandbox |
| Không kiểm tra cleanup | Resource test còn tồn tại | Kiểm tra lifecycle và xử lý orphan |
| So sánh toàn bộ plan text | Test dễ vỡ khi version thay đổi | Assertion vào hành vi cần bảo vệ |
| Bỏ qua provider version | Test không tái lập | Pin CLI/provider và lock file |
| Test dùng chung state | Xung đột khi chạy song song | Cô lập state và resource name |
| Coi test xanh là phê duyệt apply | Bỏ qua tác động môi trường đích | Review plan và phê duyệt riêng |

## 28. Checklist review chất lượng test

- [ ] Mỗi test có mục tiêu hành vi hoặc contract rõ ràng.
- [ ] Assertion bảo vệ một yêu cầu có ý nghĩa.
- [ ] Có positive case và negative case quan trọng.
- [ ] Có test boundary cho các input hoặc policy quan trọng.
- [ ] Test không chỉ chép lại hằng số từ cấu hình.
- [ ] Test không phụ thuộc implementation nội bộ nếu không cần.
- [ ] Mock chỉ được dùng cho phạm vi có thể mô phỏng.
- [ ] Hành vi provider/API quan trọng có integration hoặc acceptance test.
- [ ] Apply tests chạy trong sandbox với quyền và budget giới hạn.
- [ ] Có cách kiểm tra cleanup và resource còn sót.
- [ ] Test data và state được cô lập.
- [ ] Terraform CLI/provider versions được pin.
- [ ] CI lưu log/artifact an toàn và phân loại lỗi rõ ràng.
- [ ] Test xanh không thay thế plan review hoặc approval.
- [ ] Test có khả năng phát hiện các thay đổi sai quan trọng.

## 29. Kết luận

Kiểm thử Terraform có giá trị khi chứng minh module đáp ứng hợp đồng và yêu cầu vận hành: input hợp lệ, resource có thuộc tính đúng, policy được giữ, output an toàn và các nhánh điều kiện hoạt động như mong đợi. Test chỉ lặp lại cấu trúc HCL thường không phát hiện được regression có ý nghĩa.

Hãy kết hợp static checks, Terraform native tests, mock provider, integration và acceptance tests theo rủi ro. Dùng plan mode cho kiểm tra nhanh, apply mode trong sandbox khi cần xác minh API thật, và kiểm tra cả positive, negative cùng boundary cases. Đưa test phù hợp vào CI/CD nhưng vẫn review plan và phê duyệt thay đổi môi trường đích theo quy trình.

Một bộ test tốt không nhất thiết có nhiều assertion nhất. Nó là bộ test có thể chỉ ra chính xác yêu cầu nào bị phá vỡ khi cấu hình thay đổi sai, đồng thời đủ ổn định để tiếp tục bảo vệ module qua các lần refactor và nâng cấp provider.
