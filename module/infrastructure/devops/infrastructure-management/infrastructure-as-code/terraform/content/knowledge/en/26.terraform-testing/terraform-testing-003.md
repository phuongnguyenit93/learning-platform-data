# Phân biệt test chạy plan với test tạo tài nguyên bằng apply

## 1. Vì sao cần phân biệt hai kiểu test?

Terraform có thể kiểm tra cấu hình ở nhiều mức. `terraform fmt` chuẩn hóa HCL, `terraform validate` kiểm tra cấu trúc cấu hình, còn `terraform plan` cho biết Terraform dự kiến thay đổi những gì. Khi cần kiểm thử tự động, Terraform cung cấp lệnh `terraform test` với các `run` block để thiết lập input và assertion.

Trong một test run, có thể chọn hai cách thực thi chính:

- **Plan test:** Terraform lập kế hoạch và kiểm tra kết quả dự kiến mà không apply thay đổi hạ tầng.
- **Apply test:** Terraform thực hiện apply để kiểm tra hành vi sau khi provider tạo hoặc cập nhật resource.

Hai kiểu test trả lời các câu hỏi khác nhau. Plan test phù hợp để kiểm tra logic cấu hình, input, điều kiện và các giá trị đã biết trước khi triển khai. Apply test phù hợp khi cần xác minh thuộc tính chỉ xuất hiện sau khi provider thực hiện thao tác thật, hoặc cần kiểm tra tích hợp với API của nền tảng.

Một apply test có thể tạo tài nguyên cloud thật, phát sinh chi phí và cần quyền truy cập tương ứng. Vì vậy, phải lựa chọn rõ mode cho từng test run, chuẩn bị môi trường riêng và kiểm soát cleanup.

## 2. Bảng so sánh plan test và apply test

| Tiêu chí | Test chạy plan | Test chạy apply |
|---|---|---|
| Run command | `command = plan` | `command = apply` |
| Thực hiện thay đổi cloud | Không apply thay đổi được đề xuất | Có thể tạo/cập nhật tài nguyên thật |
| Giá trị có thể kiểm tra | Cấu hình và giá trị biết được trong plan | Cả giá trị sau khi provider thực thi |
| Thời gian | Thường nhanh hơn | Thường lâu hơn |
| Credential cloud | Có thể cần nếu dùng provider thật để đọc API | Cần quyền tạo/cập nhật và thường cần quyền xóa để cleanup |
| Chi phí cloud | Không tạo tài nguyên mới, nhưng có thể phát sinh chi phí API hoặc data source | Có thể phát sinh chi phí tài nguyên, API và dữ liệu |
| Phù hợp | Kiểm tra input, cấu hình, resource arguments, guardrails | Kiểm tra kết quả triển khai, thuộc tính computed, tích hợp thật |
| Rủi ro | Thấp hơn nhưng không bằng không | Cao hơn; cần sandbox và cleanup |

Điểm quan trọng: plan test không đồng nghĩa với việc không gọi provider. Terraform vẫn có thể cần provider để đọc data source, refresh thông tin hoặc lập kế hoạch. Plan test chỉ không thực hiện apply các thay đổi được đề xuất.

Apply test có thể kiểm tra nhiều hành vi hơn, nhưng cũng cần môi trường, credential, quota và cơ chế dọn dẹp phù hợp.

## 3. Terraform test framework và cấu trúc tệp

Terraform có lệnh `terraform test` để chạy các test file có phần mở rộng:

- `.tftest.hcl`
- `.tftest.json`

Một cấu trúc thường dùng:

~~~text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── tests/
    ├── plan.tftest.hcl
    ├── apply.tftest.hcl
    └── validation.tftest.hcl
~~~

Terraform tìm test file ở vị trí kiểm thử được cấu hình, thường là thư mục hiện tại và thư mục `tests/` mặc định. Có thể tổ chức file theo loại kiểm tra hoặc theo thành phần module.

Một test file có thể chứa:

- Khai báo provider hoặc mock provider dành cho test.
- Block `variables` cung cấp input.
- Một hoặc nhiều block `run`.
- Assertion kiểm tra điều kiện mong đợi.
- `expect_failures` để xác nhận một test run thất bại theo dự kiến.

Ví dụ khung đơn giản:

~~~hcl
run "plan_for_development" {
  command = plan

  variables {
    environment   = "dev"
    instance_type = "t3.small"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Instance phải dùng loại t3.small trong test dev."
  }
}
~~~

Block `run` xác định một lần thực thi và các assertion liên quan. Trường `command` chọn plan hoặc apply cho run đó.

## 4. Chọn command tường minh cho từng run

Một test run có thể dùng:

~~~hcl
command = plan
~~~

hoặc:

~~~hcl
command = apply
~~~

Terraform test mặc định dùng apply nếu không chỉ định command. Vì apply có thể tạo tài nguyên thật, nên hãy khai báo `command` tường minh cho mọi run để reviewer biết chính xác test sẽ làm gì.

Ví dụ một test file chỉ có plan test:

~~~hcl
run "check_default_configuration" {
  command = plan

  assert {
    condition     = var.environment == "test"
    error_message = "Test phải chạy với environment=test."
  }
}
~~~

Một test file có thể chứa nhiều run với mục đích khác nhau. Hãy đọc toàn bộ test file và xác định command của từng run trước khi chạy `terraform test`.

Không nên dựa vào tên file như `plan.tftest.hcl` để kết luận file không tạo tài nguyên. Nội dung `command` bên trong từng run mới quyết định hành vi.

## 5. Plan test kiểm tra điều gì?

Plan test phù hợp để kiểm tra các thuộc tính Terraform có thể xác định trước khi apply:

- Giá trị input đã được truyền đúng.
- Resource arguments phản ánh cấu hình mong muốn.
- Tags, labels, tên và metadata được tạo đúng.
- Điều kiện validation và precondition hoạt động.
- Module chọn đúng resource options theo môi trường.
- Một số output hoặc biểu thức có giá trị đã biết.
- Cấu hình không tạo ra thay đổi ngoài dự kiến trong phạm vi plan có thể xác định.

Ví dụ, module nhận loại instance từ input:

~~~hcl
variable "instance_type" {
  type = string
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
~~~

Plan test:

~~~hcl
run "uses_requested_instance_type" {
  command = plan

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Resource phải sử dụng instance_type từ input."
  }
}
~~~

Assertion kiểm tra giá trị cấu hình của resource trong plan. Test không cần tạo EC2 instance thật để xác minh Terraform đã gán đúng argument.

Plan test rất phù hợp với các module có nhiều nhánh cấu hình theo môi trường, kích thước, tags, subnet hoặc feature flag.

## 6. Giới hạn của plan test

Plan test không thể xác minh những gì chỉ có sau khi provider thực hiện apply.

Ví dụ, các thuộc tính sau thường chỉ được biết sau khi tạo resource:

- ID do cloud cấp.
- Public IP hoặc endpoint được gán động.
- DNS name của load balancer.
- Trạng thái hoặc thuộc tính computed do API trả về sau create/update.
- Khả năng truy cập thực tế của một dịch vụ sau triển khai.

Trong plan, các giá trị này có thể là `unknown`. Assertion so sánh một giá trị unknown với giá trị mong đợi không chứng minh được kết quả cuối cùng.

Plan test cũng không xác minh đầy đủ hành vi API. Nó có thể tạo kế hoạch hợp lệ nhưng apply vẫn thất bại vì quota, IAM permission, API throttling, giới hạn region hoặc một điều kiện runtime.

Khi viết assertion, hãy ưu tiên thuộc tính đã biết tại plan time. Nếu cần xác minh thuộc tính computed hoặc hành vi cloud thực tế, hãy dùng apply test có kiểm soát.

## 7. Apply test kiểm tra điều gì?

Apply test thực hiện các thay đổi theo plan và kiểm tra kết quả sau khi provider thực thi.

Các trường hợp phù hợp:

- Resource được tạo thành công.
- Provider trả về ID hoặc endpoint.
- Output có giá trị thực tế.
- Quan hệ giữa resource được triển khai đúng.
- Một data source sau triển khai đọc được resource vừa tạo.
- Tích hợp giữa module và provider hoạt động trên môi trường thử nghiệm.
- Một quy tắc postcondition được đáp ứng sau thao tác.

Ví dụ:

~~~hcl
run "creates_web_instance" {
  command = apply

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
  }

  assert {
    condition     = aws_instance.web.id != ""
    error_message = "Provider phải trả về ID sau khi tạo EC2 instance."
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Instance được tạo phải có đúng instance type."
  }
}
~~~

Khi dùng provider thật, run này có thể tạo EC2 instance trên tài khoản cloud đã cấu hình. AMI phải tồn tại trong region, credential phải có quyền cần thiết và tài khoản phải còn quota.

Không dùng ví dụ ID minh họa trong môi trường thật nếu chưa xác minh AMI tương ứng.

## 8. Apply test không chỉ là plan test chạy lâu hơn

Plan và apply khác nhau về dữ liệu và tác động:

- Plan đánh giá cấu hình, đọc dữ liệu cần thiết và dự kiến thay đổi.
- Apply thực hiện các thao tác create/update/delete theo kế hoạch.
- Apply có thể nhận các thuộc tính computed mà plan chưa biết.
- Apply có thể gặp lỗi API, quota, quyền hoặc lỗi runtime mà plan chưa phát hiện.
- Apply test cần cleanup tài nguyên đã tạo và xử lý trường hợp cleanup thất bại.

Một test apply có thể phát hiện lỗi tích hợp thật, nhưng không thay thế kiểm thử tải, kiểm thử bảo mật, kiểm thử ứng dụng hoặc diễn tập phục hồi.

Hãy dùng apply test cho câu hỏi mà plan test không thể trả lời. Không cần tạo hạ tầng thật chỉ để kiểm tra một chuỗi input hoặc một tag.

## 9. Ví dụ test file chạy plan

Giả sử module triển khai EC2 và có input `environment`, `instance_type`, `ami_id`.

File `tests/plan.tftest.hcl`:

~~~hcl
run "development_uses_small_instance" {
  command = plan

  variables {
    environment   = "dev"
    instance_type = "t3.small"
    ami_id        = "ami-0123456789abcdef0"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Development phải dùng t3.small."
  }

  assert {
    condition     = aws_instance.web.tags["Environment"] == "dev"
    error_message = "Tag Environment phải là dev."
  }
}

run "production_uses_approved_instance" {
  command = plan

  variables {
    environment   = "prod"
    instance_type = "t3.large"
    ami_id        = "ami-0123456789abcdef0"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.large"
    error_message = "Production phải dùng instance type đã chọn."
  }
}
~~~

Hai run kiểm tra hai bộ input khác nhau. Terraform lập kế hoạch và đánh giá assertion mà không apply thay đổi resource.

Nếu module có validation cho `environment` hoặc `instance_type`, plan test cũng có thể xác minh input hợp lệ và các trường hợp không hợp lệ theo dự kiến.

## 10. Kiểm thử input không hợp lệ với expect_failures

Một test tốt không chỉ xác nhận trường hợp thành công. Nó còn kiểm tra guardrail từ chối input sai.

Ví dụ variable:

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}
~~~

Test mong đợi validation thất bại:

~~~hcl
run "rejects_unknown_environment" {
  command = plan

  variables {
    environment = "sandbox"
  }

  expect_failures = [
    var.environment
  ]
}
~~~

`expect_failures` cho phép test mô tả đối tượng hoặc điều kiện được mong đợi sẽ thất bại. Nếu run không gặp failure như khai báo, test không đạt.

Cần dùng đúng địa chỉ của variable, resource, output hoặc check tùy loại điều kiện và phiên bản Terraform. Không dùng `expect_failures` để che một lỗi không liên quan; test phải xác định được nguyên nhân thất bại dự kiến.

## 11. Apply test có thể xác minh computed attributes

Giả sử module tạo load balancer. DNS name chỉ được provider trả về sau khi tạo.

~~~hcl
run "creates_load_balancer" {
  command = apply

  variables {
    name = "test-application"
  }

  assert {
    condition     = aws_lb.application.dns_name != ""
    error_message = "Load balancer phải có DNS name sau khi tạo."
  }
}
~~~

Assertion này cần apply vì DNS name có thể unknown trong plan.

Apply test nên giới hạn số resource và dùng tên/tag nhận diện test. Với resource có chi phí cao hoặc cần thời gian provisioning dài, cân nhắc kiểm thử trong môi trường ephemeral có ngân sách và thời gian sống giới hạn.

## 12. Mock provider: kiểm tra apply mà không tạo hạ tầng thật

Terraform 1.7 trở lên hỗ trợ mock provider trong Terraform test. Mock provider mô phỏng provider để test có thể kiểm tra nhiều đường đi cấu hình mà không gọi API cloud thật.

Ví dụ:

~~~hcl
mock_provider "aws" {}

run "plans_web_instance" {
  command = plan

  variables {
    ami_id        = "ami-test"
    instance_type = "t3.small"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Instance type phải được truyền đúng."
  }
}
~~~

Mock provider cung cấp hành vi giả lập và giá trị cho các thuộc tính cần thiết. Nó hữu ích cho kiểm thử nhanh và giảm phụ thuộc vào credential, quota hoặc network.

Có thể dùng mock provider trong apply test để kiểm tra luồng apply của Terraform và assertion trên giá trị giả lập. Tuy nhiên, đó không phải bằng chứng provider thật có thể tạo tài nguyên trên cloud.

Cần phân biệt:

- **Mocked apply:** Terraform chạy command apply với provider giả lập; không tạo resource cloud thật.
- **Real apply:** Terraform gọi provider thật và có thể tạo/cập nhật tài nguyên thật.

Mock test kiểm tra cấu hình và cách Terraform điều phối thao tác. Integration test với provider thật kiểm tra tương tác thực tế với API.

## 13. Khi nào nên dùng mock provider?

Mock provider phù hợp khi muốn:

- Kiểm tra nhiều bộ input trong CI nhanh.
- Kiểm tra resource arguments và module logic.
- Kiểm tra output dựa trên dữ liệu giả lập.
- Kiểm tra nhánh điều kiện mà không cần tạo cloud resource.
- Giảm phụ thuộc vào credential hoặc dịch vụ bên ngoài.
- Kiểm tra trường hợp lỗi hoặc dữ liệu trả về đặc biệt.

Mock provider không thay thế:

- Kiểm tra schema và behavior của provider thật ở mọi trường hợp.
- Xác minh quyền IAM hoặc credential.
- Xác minh API endpoint, quota và giới hạn region.
- Kiểm tra resource lifecycle thực tế.
- Integration test hoặc acceptance test trên cloud.

Nếu mock quá sát với kỳ vọng của chính test, test có thể chỉ xác nhận dữ liệu giả lập mà nhóm đã viết. Hãy giữ một số integration test thật cho các module có rủi ro cao.

## 14. Test file, state và tính cô lập

Terraform test quản lý state dành cho quá trình test, tách khỏi state triển khai thông thường của nhóm. Điều này giúp test không ghi trực tiếp vào state production của root module.

Tuy nhiên, state isolation không tự cô lập tài nguyên cloud. Nếu apply test dùng provider thật, tài nguyên vẫn được tạo trong account/project/region mà credential trỏ tới.

Vì vậy:

- Dùng tài khoản hoặc project dành riêng cho test.
- Không trỏ test vào workspace production.
- Không tái sử dụng tên resource cố định có thể va chạm giữa các lần chạy.
- Dùng prefix, suffix hoặc identifier duy nhất cho test run.
- Không để test phụ thuộc vào dữ liệu của người dùng khác.
- Xác định cách chia sẻ state giữa các run nếu test cần kiểm tra chuỗi thao tác.
- Đọc tài liệu phiên bản Terraform đang dùng trước khi dựa vào semantics state của test framework.

Các test file nên độc lập và có thể chạy lặp lại. Nếu một test phụ thuộc vào resource do test khác tạo, hãy thể hiện rõ quan hệ và state behavior thay vì dựa vào thứ tự chạy ngầm.

## 15. Cleanup sau apply test

Terraform test cố gắng dọn dẹp các tài nguyên do apply test tạo ra khi test hoàn tất. Tuy nhiên, cleanup có thể thất bại vì:

- Credential không còn quyền delete.
- Resource có deletion protection.
- Resource phụ thuộc vào dịch vụ chưa sẵn sàng.
- API timeout hoặc throttling.
- Provider gặp lỗi khi destroy.
- Resource bị thay đổi ngoài băng trong lúc test.
- Một resource được tạo nhưng provider không ghi nhận đầy đủ state do lỗi.

Do đó, không được giả định mọi apply test chắc chắn không để lại tài nguyên.

Biện pháp giảm rủi ro:

1. Dùng tài khoản/project sandbox.
2. Cấp quyền create/read/update/delete đúng phạm vi test.
3. Dùng tag nhận diện như `ManagedBy=TerraformTest`.
4. Hạn chế resource có chi phí cao hoặc thời gian sống dài.
5. Theo dõi log cleanup.
6. Có quy trình tìm và dọn resource còn sót.
7. Kiểm tra chi phí sau test nếu chạy thường xuyên.

Không cấp quyền production rộng chỉ để một test có thể tự cleanup. Nếu resource yêu cầu quyền đặc biệt, cần đánh giá trước phạm vi và cách cấp credential.

## 16. Credential và quyền khi chạy apply test

Plan test dùng provider thật vẫn có thể cần credential để đọc data source hoặc refresh thông tin. Apply test với provider thật cần quyền thực hiện các hành động được cấu hình.

Một apply test có thể cần quyền:

- Tạo resource.
- Đọc resource và data source.
- Gắn policy, role hoặc security group.
- Cập nhật thuộc tính.
- Xóa resource khi cleanup.
- Đọc trạng thái để xác minh kết quả.

Dùng least privilege và giới hạn credential theo sandbox. Không nhúng access key hoặc secret vào test file. Dùng cơ chế credential của runner, workload identity hoặc secret manager theo chính sách tổ chức.

Nếu test dùng mock provider, không cần credential cloud cho các thao tác được mock, nhưng vẫn cần kiểm soát mọi provider/data source thật khác có thể xuất hiện trong cấu hình.

## 17. Chi phí, quota và thời gian chạy

Apply test có thể tiêu thụ tài nguyên thật. Một số dịch vụ tính phí theo giờ, request, dung lượng, lưu lượng hoặc số lần thao tác. Một test tưởng như nhỏ có thể tạo load balancer, NAT gateway, database hoặc cluster với chi phí đáng kể.

Trước khi thêm apply test vào CI:

- Ước lượng chi phí mỗi lần chạy.
- Chọn loại resource nhỏ và thời gian sống ngắn.
- Tránh tạo tài nguyên đắt tiền cho mỗi pull request.
- Dùng lịch chạy hoặc pipeline riêng cho integration tests nếu phù hợp.
- Kiểm tra quota và rate limits.
- Hạn chế số test chạy song song trên cùng account/region.
- Theo dõi resource còn sót và chi phí theo tag.

Không nên chạy apply test thật trên mọi commit nếu thời gian, chi phí và quota không phù hợp. Có thể chạy plan/mock test thường xuyên và integration apply test theo lịch, khi merge hoặc trước release.

## 18. So sánh test framework với các lệnh Terraform khác

| Công cụ | Mục đích | Có tự apply không? |
|---|---|---|
| `terraform fmt` | Định dạng HCL | Không |
| `terraform validate` | Kiểm tra cấu trúc cấu hình | Không |
| `terraform plan` | Xem thay đổi dự kiến | Không |
| `terraform apply` | Thực hiện thay đổi đã được duyệt | Có |
| `terraform test` với `command = plan` | Chạy test và assertion trên plan | Không apply |
| `terraform test` với `command = apply` | Chạy test và assertion sau apply | Có thể tạo/cập nhật resource thật |
| Terraform test với mock provider | Kiểm thử bằng provider giả lập | Có thể chạy apply trong môi trường giả lập, không tạo cloud resource thật qua provider mock |

`terraform validate` không thay thế test. Validate không chạy các run block và không kiểm tra các assertion mà nhóm viết.

`terraform plan` không tự thay thế test framework. Plan hiển thị thay đổi, còn test framework cho phép chạy nhiều kịch bản với input và assertion được định nghĩa trong test file.

## 19. Chọn plan hay apply cho từng mục tiêu

| Mục tiêu kiểm tra | Cách phù hợp |
|---|---|
| Input được truyền vào resource đúng | Plan test |
| Tags và naming convention | Plan test |
| Variable validation từ chối giá trị sai | Plan test với `expect_failures` |
| Precondition chặn cấu hình không hợp lệ | Plan test |
| Module chọn đúng nhánh theo environment | Plan test |
| Giá trị ID hoặc endpoint sau create | Apply test |
| Provider thật tạo resource thành công | Apply integration test |
| Quan hệ runtime giữa các resource | Apply test hoặc integration test |
| Logic cấu hình với nhiều kịch bản nhanh | Plan test hoặc mock provider |
| API cloud, IAM và quota thực tế | Apply test trong sandbox |
| Kiểm tra dữ liệu trả về do provider giả lập | Mock provider test |

Không cần chọn duy nhất một loại test cho cả module. Một bộ test cân bằng thường có nhiều plan tests và một số apply tests tập trung vào hành vi tích hợp có rủi ro.

## 20. Ví dụ kết hợp plan test và apply test

Giả sử module tạo một EC2 instance. Có thể tách test thành hai file.

`tests/plan.tftest.hcl`:

~~~hcl
run "checks_instance_configuration" {
  command = plan

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    environment   = "test"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Plan phải cấu hình instance type t3.small."
  }

  assert {
    condition     = aws_instance.web.tags["Environment"] == "test"
    error_message = "Plan phải gắn tag Environment=test."
  }
}
~~~

`tests/apply.tftest.hcl`:

~~~hcl
run "creates_instance_and_returns_id" {
  command = apply

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    environment   = "test"
  }

  assert {
    condition     = aws_instance.web.id != ""
    error_message = "Apply phải tạo instance và nhận được ID."
  }
}
~~~

File thứ nhất kiểm tra kế hoạch cấu hình. File thứ hai kiểm tra provider thật tạo resource và trả về ID. Apply test cần AMI hợp lệ, credential sandbox và khả năng cleanup.

Để giảm chi phí, có thể dùng mock provider cho phần lớn logic và chỉ giữ một số apply integration tests thật cho những hành vi quan trọng.

## 21. Tổ chức test theo tầng trong CI/CD

Một pipeline có thể phân tầng:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["terraform fmt -check"]
    B --> C["terraform init"]
    C --> D["terraform validate"]
    D --> E["Plan tests / mock tests"]
    E --> F["Review cấu hình"]
    F --> G{"Cần kiểm tra tích hợp thật?"}
    G -->|Không| H["Merge theo chính sách"]
    G -->|Có| I["Apply tests trên sandbox"]
    I --> J["Xác minh và cleanup"]
    J --> K["Ghi nhận kết quả"]
    K --> H
~~~

Có thể áp dụng:

- Mọi pull request chạy format, validate và plan/mock tests.
- Thay đổi module quan trọng chạy apply integration test trong sandbox.
- Trước release chạy ma trận tương thích và integration tests cần thiết.
- Production deployment vẫn đi qua plan review và approval riêng.

Không dùng kết quả apply test như quyền tự động apply production. Test sandbox và deployment production là hai hoạt động khác nhau, với phạm vi quyền và mục tiêu khác nhau.

## 22. Lưu ý khi dùng Terraform test trong CI

Một số thực hành giúp pipeline ổn định:

- Chỉ định rõ Terraform CLI version.
- Khóa provider version bằng `.terraform.lock.hcl`.
- Cài dependencies trước khi chạy test theo yêu cầu của pipeline.
- Không chia sẻ credential production với test runner thông thường.
- Hạn chế concurrency nếu test tạo resource có tên hoặc quota dùng chung.
- Giữ log đủ để xác định run nào thất bại.
- Không in secret hoặc state nhạy cảm vào artifact công khai.
- Phân biệt assertion failure với provider/API failure.
- Thu thập thông tin cleanup nếu apply test thất bại.
- Dùng retry có chủ đích cho lỗi tạm thời, không retry mù các lỗi cấu hình.

Có thể chạy:

~~~bash
terraform test
~~~

Để hiển thị thêm chi tiết:

~~~bash
terraform test -verbose
~~~

Hãy kiểm tra help của đúng phiên bản Terraform đang cài để xác nhận các tùy chọn hỗ trợ trong môi trường CI.

## 23. Đọc và xử lý kết quả test

Khi một run thất bại, cần xác định lỗi thuộc lớp nào:

1. **Test configuration error:** test file sai cú pháp hoặc tham chiếu sai.
2. **Assertion failure:** cấu hình hoặc kết quả không đáp ứng điều kiện test.
3. **Expected failure mismatch:** run không thất bại như `expect_failures` dự kiến hoặc thất bại ở đối tượng khác.
4. **Provider error:** provider không đọc/tạo/cập nhật được resource.
5. **Credential/permission error:** runner thiếu quyền hoặc xác thực sai.
6. **Quota/API error:** nền tảng từ chối do quota, throttling hoặc giới hạn dịch vụ.
7. **Cleanup failure:** resource được tạo nhưng không xóa được sau test.

Không sửa assertion để làm test xanh nếu chưa hiểu nguyên nhân. Nếu provider thật trả về giá trị khác dự kiến, hãy kiểm tra cấu hình và môi trường. Nếu cleanup thất bại, xác định resource còn tồn tại và xử lý theo quy trình sandbox.

## 24. Anti-pattern thường gặp

| Anti-pattern | Vấn đề | Cách cải thiện |
|---|---|---|
| Không khai báo `command` | Run có thể dùng mặc định apply | Ghi rõ plan hoặc apply trong từng run |
| Dùng apply để kiểm tra mọi input | Tốn thời gian và có thể tạo tài nguyên | Dùng plan/mock tests cho logic cấu hình |
| Nghĩ plan test không gọi provider | Có thể vẫn đọc data source/refresh | Xem provider và data source trong cấu hình |
| Dùng apply test trên production | Có thể tạo, sửa hoặc xóa tài nguyên thật | Dùng sandbox riêng |
| Không cấp quyền cleanup | Tài nguyên test có thể bị bỏ lại | Thiết kế quyền xóa và quy trình dọn dẹp |
| Tin rằng cleanup luôn thành công | Có thể phát sinh chi phí kéo dài | Theo dõi cleanup và quét resource test còn sót |
| Mock mọi thứ rồi coi là integration test | Không kiểm tra API thật | Giữ một số apply test với provider thật |
| Chạy apply test song song không giới hạn | Va chạm tên, quota và rate limit | Giới hạn concurrency và dùng tên duy nhất |
| Assertion phụ thuộc giá trị unknown trong plan | Không xác minh được điều kiện | Chuyển kiểm tra sang apply hoặc thiết kế assertion khác |
| Gộp test và deployment production | Khó phân biệt quyền và mục đích | Tách pipeline test sandbox và deploy |

## 25. Checklist trước khi chạy test

**Đối với plan test**

- Mỗi run đã khai báo `command = plan` chưa?
- Input có phản ánh các kịch bản cần kiểm tra không?
- Assertion có dựa vào giá trị biết được tại plan time không?
- Provider/data source có cần credential hoặc network không?
- Có test cả trường hợp hợp lệ và không hợp lệ không?

**Đối với apply test**

- Mỗi run đã khai báo `command = apply` chưa?
- Có dùng sandbox/project riêng không?
- Credential có quyền create/read/update và cleanup cần thiết không?
- Resource có chi phí, quota hoặc thời gian provisioning đáng kể không?
- Tên và tags có nhận diện được tài nguyên test không?
- Có kiểm tra cleanup và quy trình xử lý resource còn sót không?

**Đối với CI/CD**

- Terraform CLI và provider versions có được kiểm soát không?
- Mock tests và integration tests đã được phân tầng chưa?
- Concurrency có phù hợp với quota và tài nguyên dùng chung không?
- Log có đủ thông tin nhưng không lộ secret không?
- Kết quả test có được lưu và phân biệt theo từng run không?

## 26. Ghi nhớ

Plan test dùng `command = plan` để đánh giá cấu hình và assertion trên những giá trị Terraform biết trong giai đoạn lập kế hoạch. Nó không apply thay đổi, nhưng vẫn có thể gọi provider để đọc dữ liệu hoặc refresh. Apply test dùng `command = apply` để kiểm tra kết quả sau khi provider thực hiện thao tác; với provider thật, test có thể tạo tài nguyên cloud và phát sinh chi phí.

Terraform test mặc định dùng apply nếu run không chỉ định command, vì vậy hãy ghi rõ command trong từng run. Mock provider giúp kiểm tra luồng cấu hình mà không tạo cloud resource thật qua provider mock, nhưng không thay thế integration test. Apply tests cần sandbox, credential least privilege, quota, cleanup và giám sát resource còn sót. Một chiến lược tốt dùng plan/mock tests thường xuyên và apply integration tests có chọn lọc cho các hành vi chỉ xác minh được khi triển khai thật.
