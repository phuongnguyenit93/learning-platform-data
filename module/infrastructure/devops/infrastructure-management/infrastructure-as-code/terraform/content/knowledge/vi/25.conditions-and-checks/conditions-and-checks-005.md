# Sử dụng check block và hiểu tính chất cảnh báo khi điều kiện không đạt

Terraform có nhiều cơ chế kiểm tra điều kiện trong cấu hình. Một số cơ chế bảo đảm đầu vào hợp lệ hoặc ngăn một thao tác không an toàn; khi điều kiện không đạt, Terraform dừng kế hoạch hoặc thao tác liên quan. `check` block phục vụ một mục tiêu khác: quan sát và báo cáo những điều kiện mà nhóm muốn theo dõi, nhưng không biến mọi lần kiểm tra thất bại thành lỗi chặn triển khai.

Điểm cốt lõi của `check` block là tính chất cảnh báo. Terraform đánh giá các assertion trong check block ở cuối quá trình plan và apply. Nếu assertion trả về false, Terraform phát ra warning và tiếp tục thao tác. Vì vậy, `check` phù hợp với các kiểm tra sức khỏe, khả năng truy cập hoặc điều kiện vận hành mà nhóm muốn nhìn thấy trong quá trình quản lý hạ tầng. Nó không phù hợp để thực thi một quy tắc bắt buộc mà vi phạm phải ngăn resource được tạo hoặc thay đổi.

Bài này giải thích cú pháp `check` và `assert`, cách kiểm tra bằng data source, thời điểm đánh giá, ý nghĩa warning, sự khác nhau giữa check block với variable validation và precondition/postcondition, cùng cách tích hợp các kiểm tra vào quy trình Terraform và CI/CD.

## 1. Mục đích của check block

`check` block là một cơ chế kiểm tra được khai báo trong root module, được giới thiệu từ Terraform 1.5.0. Nó cho phép nhóm khai báo một hoặc nhiều điều kiện để quan sát trạng thái của hệ thống trong quá trình Terraform thực hiện plan hoặc apply, bao gồm các output được công bố từ module con.

Một check block có thể:

- Kiểm tra một biểu thức dựa trên biến, local, resource hoặc output của module.
- Khai báo một data source bên trong check block để truy vấn một hệ thống bên ngoài.
- Chứa một hoặc nhiều `assert` block.
- Phát warning khi điều kiện assertion không đạt.
- Cho phép plan/apply tiếp tục sau khi cảnh báo được phát ra.

Ví dụ đơn giản:

```hcl
check "minimum_private_subnets" {
  assert {
    condition     = length(module.network.private_subnet_ids) >= 2
    error_message = "Mạng production nên có ít nhất hai private subnet."
  }
}
```

Ví dụ giả định module `network` công bố output `private_subnet_ids`. Check này cảnh báo khi số private subnet nhỏ hơn hai. Nó giúp nhóm nhận ra cấu hình có thể làm giảm tính sẵn sàng, nhưng bản thân check không chặn Terraform tiếp tục.

## 2. Cấu trúc của check và assert

Cấu trúc tổng quát:

```hcl
check "check_name" {
  assert {
    condition     = <boolean-expression>
    error_message = "Mô tả điều kiện không đạt"
  }
}
```

Các thành phần:

| Thành phần | Ý nghĩa |
| --- | --- |
| `check` | Khai báo một nhóm kiểm tra có tên |
| Label `check_name` | Tên định danh của nhóm kiểm tra |
| `assert` | Khai báo một điều kiện cần đánh giá |
| `condition` | Biểu thức phải trả về true hoặc false |
| `error_message` | Nội dung Terraform hiển thị khi assertion không đạt |

`error_message` là tên thuộc tính bắt buộc trong cú pháp assertion, nhưng điều đó không làm check failure trở thành lỗi chặn. Khi condition false, Terraform dùng nội dung này để phát warning.

Một check block có thể chứa nhiều assertion để kiểm tra nhiều điều kiện liên quan:

```hcl
check "application_configuration" {
  assert {
    condition     = var.environment != "production" || var.enable_deletion_protection
    error_message = "Production cần bật deletion protection."
  }

  assert {
    condition     = length(var.application_subnet_ids) >= 2
    error_message = "Ứng dụng nên được phân bố trên ít nhất hai subnet."
  }
}
```

Mỗi assertion được đánh giá riêng. Một assertion thất bại tạo warning tương ứng; nó không tự biến các assertion khác thành một điều kiện tổng hợp duy nhất.

## 3. Yêu cầu phiên bản Terraform

Check block được hỗ trợ từ Terraform 1.5.0. Root module sử dụng tính năng này cần khai báo phiên bản CLI phù hợp:

```hcl
terraform {
  required_version = ">= 1.5.0"
}
```

Nếu CI hoặc máy phát triển dùng Terraform cũ hơn, cấu hình chứa check block sẽ không được hỗ trợ. Hãy thống nhất phiên bản Terraform giữa developer, CI và môi trường triển khai; có thể dùng công cụ quản lý phiên bản để cài đúng CLI theo dự án.

`required_version` kiểm soát phiên bản Terraform CLI. Nó không khóa phiên bản provider và cũng không thay thế `.terraform.lock.hcl`.

## 4. Check block được đánh giá khi nào?

Terraform đánh giá các check block ở cuối các thao tác plan và apply. Thời điểm một assertion có thể được tính toán phụ thuộc vào việc những giá trị mà nó tham chiếu đã biết hay chưa.

- Nếu mọi giá trị đầu vào đã biết khi plan, assertion có thể được đánh giá trong plan.
- Nếu assertion phụ thuộc vào giá trị chỉ được xác định sau khi tạo hoặc cập nhật resource, Terraform trì hoãn đánh giá đến apply khi giá trị đã biết.
- Một check có thể được đánh giá lại trong các lần plan/apply tiếp theo.
- Check block không chạy như một dịch vụ giám sát liên tục giữa các lần Terraform được gọi.

Ví dụ:

```hcl
resource "aws_lb" "application" {
  name               = var.load_balancer_name
  load_balancer_type = "application"
  subnets            = var.public_subnet_ids
}

check "load_balancer_dns_name" {
  assert {
    condition     = length(aws_lb.application.dns_name) > 0
    error_message = "Load balancer chưa cung cấp DNS name."
  }
}
```

DNS name là giá trị do provider trả về sau khi resource được tạo. Terraform chỉ có thể đánh giá điều kiện khi giá trị này đã biết. Check được thực hiện trong quy trình Terraform, không thay thế việc giám sát endpoint theo thời gian thực.

## 5. Check block có thể dùng data source

Một check block có thể chứa một data block để truy vấn hệ thống bên ngoài, sau đó dùng kết quả trong assertion. Cách này hữu ích khi điều kiện không chỉ dựa trên dữ liệu resource trong state mà còn cần kiểm tra một endpoint hoặc dịch vụ.

Ví dụ kiểm tra HTTP health endpoint:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    http = {
      source  = "hashicorp/http"
      version = "~> 3.0"
    }
  }
}

variable "service_health_url" {
  description = "URL health endpoint của ứng dụng"
  type        = string
}

check "application_health" {
  data "http" "health" {
    url = var.service_health_url
  }

  assert {
    condition     = data.http.health.status_code == 200
    error_message = "Health endpoint không trả về HTTP 200."
  }
}
```

Ví dụ sử dụng HTTP provider `hashicorp/http`; root module cần cài provider này theo version constraint đã khai báo. Data source thực hiện request tới URL được truyền vào, assertion kiểm tra status code.

Nếu endpoint trả về mã khác 200, check phát warning và Terraform vẫn tiếp tục. Nhóm có thể dùng warning để điều tra readiness hoặc chất lượng triển khai. Nếu endpoint phải đạt 200 trước khi một resource khác được tạo, hãy dùng cơ chế chặn phù hợp hoặc chia quy trình thành các giai đoạn có điều kiện rõ ràng.

Không đưa token, mật khẩu hoặc dữ liệu nhạy cảm trực tiếp vào URL hay thông báo lỗi. Nếu endpoint yêu cầu xác thực, quản lý thông tin xác thực bằng cơ chế provider và secret phù hợp.

## 6. Warning không chặn plan/apply

Đây là đặc tính quan trọng nhất của check block. Khi condition trả về false, Terraform phát warning nhưng vẫn tiếp tục quá trình plan hoặc apply.

Ví dụ:

```hcl
check "production_capacity" {
  assert {
    condition     = var.instance_count >= 3
    error_message = "Production đang chạy ít hơn ba instance."
  }
}
```

Nếu `instance_count` là 2, Terraform cảnh báo về capacity nhưng vẫn lập kế hoạch và có thể áp dụng các thay đổi khác. Từ `error_message` không nên khiến người đọc nhầm rằng Terraform sẽ dừng.

Điều này tạo ra hai hệ quả vận hành:

1. Một check failure không đồng nghĩa lệnh Terraform thất bại.
2. Pipeline không thể chỉ dựa vào exit code thông thường của Terraform để coi mọi check failure là điều kiện chặn.

Nếu tổ chức cần ngăn triển khai khi một điều kiện không đạt, cần dùng validation, precondition, postcondition hoặc một policy gate phù hợp với mục tiêu. Không dựa vào check block để thực thi quy tắc bắt buộc.

## 7. Phân biệt check với variable validation

Variable validation kiểm tra giá trị đầu vào của biến. Nếu điều kiện validation không đạt, Terraform báo lỗi và không thể tiếp tục thao tác theo cấu hình sai.

Ví dụ:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment phải là development, staging hoặc production."
  }
}
```

Validation phù hợp để bảo đảm giá trị đầu vào nằm trong miền được hỗ trợ. Ví dụ môi trường chỉ được phép là một trong ba giá trị đã định nghĩa.

Ngược lại, check phù hợp khi nhóm muốn quan sát một điều kiện có thể không đạt trong một thời điểm, nhưng vẫn muốn Terraform tiếp tục. Ví dụ endpoint có thể tạm thời chưa healthy trong lúc triển khai; nhóm muốn cảnh báo để theo dõi thay vì biến kiểm tra đó thành lỗi validation của input.

| Tiêu chí | Variable validation | Check assertion |
| --- | --- | --- |
| Mục tiêu | Bảo đảm input hợp lệ | Quan sát điều kiện và phát cảnh báo |
| Dữ liệu thường kiểm tra | Giá trị input variable | Biến, local, resource, module output hoặc data source |
| Khi điều kiện sai | Error, chặn | Warning, tiếp tục |
| Thời điểm | Khi Terraform đánh giá input | Cuối plan/apply, tùy thời điểm dữ liệu sẵn sàng |

## 8. Phân biệt check với precondition

Precondition diễn đạt điều kiện phải đúng trước khi Terraform thực hiện thao tác liên quan đến resource, data source hoặc module. Nếu precondition sai, Terraform báo lỗi và chặn thao tác phụ thuộc.

Ví dụ:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    precondition {
      condition     = var.environment != "production" || var.instance_type != "t3.micro"
      error_message = "Production không được dùng instance type t3.micro."
    }
  }
}
```

Điều kiện này là một quy tắc bắt buộc cho resource. Nếu môi trường là production và instance type là `t3.micro`, Terraform không được tiếp tục tạo hoặc cập nhật resource theo cấu hình đó.

Nếu chỉ muốn nhắc nhóm rằng instance production đang dùng cấu hình nhỏ, có thể dùng check. Nếu muốn cấm cấu hình này, dùng precondition hoặc validation ở nơi thích hợp.

## 9. Phân biệt check với postcondition

Postcondition kiểm tra kết quả sau khi Terraform đọc hoặc tạo resource. Nếu điều kiện không đạt, Terraform báo lỗi và có thể ngăn các resource phụ thuộc tiếp tục sử dụng kết quả đó.

Ví dụ:

```hcl
resource "aws_s3_bucket" "application_data" {
  bucket = var.bucket_name

  lifecycle {
    postcondition {
      condition     = self.arn != ""
      error_message = "Bucket phải có ARN hợp lệ sau khi được tạo."
    }
  }
}
```

Postcondition phù hợp để bảo đảm kết quả của một resource thỏa hợp đồng mà module dựa vào. Check phù hợp để báo cáo một tình trạng quan sát được mà không chặn các thao tác tiếp theo.

## 10. So sánh các cơ chế điều kiện

| Cơ chế | Kiểm tra điều gì? | Khi không đạt | Dùng khi |
| --- | --- | --- | --- |
| Variable validation | Giá trị input | Error, chặn | Input phải thuộc miền hợp lệ |
| Precondition | Điều kiện trước thao tác | Error, chặn | Resource chỉ được tạo/cập nhật khi điều kiện đúng |
| Postcondition | Kết quả sau thao tác | Error, chặn phần phụ thuộc | Kết quả resource phải thỏa hợp đồng |
| Check assertion | Điều kiện quan sát | Warning, tiếp tục | Muốn theo dõi và cảnh báo |

Không chọn cơ chế chỉ dựa trên việc cú pháp nào ngắn hơn. Hãy bắt đầu từ câu hỏi: nếu điều kiện sai, Terraform có được phép tiếp tục hay phải dừng? Câu trả lời quyết định cơ chế phù hợp.

## 11. Dùng nhiều assertion trong một check

Một check có thể gom các điều kiện cùng phục vụ một mục tiêu quan sát. Ví dụ kiểm tra các đặc điểm vận hành của ứng dụng:

```hcl
check "application_readiness" {
  assert {
    condition     = length(module.application.endpoint) > 0
    error_message = "Ứng dụng chưa công bố endpoint."
  }

  assert {
    condition     = length(module.network.private_subnet_ids) >= 2
    error_message = "Ứng dụng hiện có ít hơn hai private subnet."
  }

  assert {
    condition     = var.enable_monitoring
    error_message = "Monitoring chưa được bật cho ứng dụng."
  }
}
```

Ví dụ giả định module `application` và `network` công bố các output tương ứng. Các assertion độc lập giúp nhóm biết cụ thể điều kiện nào không đạt thay vì chỉ nhận một thông báo chung.

Không gom những kiểm tra không liên quan vào một check duy nhất. Tên check nên mô tả mục tiêu, còn mỗi assertion nên có error message đủ rõ để người vận hành biết cần điều tra gì.

## 12. Kiểm tra số lượng và cấu hình tài nguyên

Check có thể cảnh báo về những tiêu chí thiết kế hạ tầng mà nhóm muốn theo dõi nhưng không nhất thiết phải chặn mọi lần triển khai.

Ví dụ:

```hcl
check "network_resilience" {
  assert {
    condition     = length(var.private_subnet_ids) >= 2
    error_message = "Nên triển khai private subnet ở ít nhất hai Availability Zone."
  }

  assert {
    condition     = length(distinct(var.private_subnet_ids)) == length(var.private_subnet_ids)
    error_message = "Danh sách private subnet có phần tử trùng lặp."
  }
}
```

Nếu subnet trùng lặp là đầu vào không hợp lệ và phải chặn triển khai, nên chuyển điều kiện đó sang variable validation. Check phù hợp hơn cho khuyến nghị resilience hoặc tiêu chí vận hành mà nhóm muốn theo dõi.

## 13. Kiểm tra health endpoint sau triển khai

Một ứng dụng có thể được tạo thành công về mặt hạ tầng nhưng chưa sẵn sàng phục vụ request. Check block có thể thực hiện truy vấn tới endpoint sau khi địa chỉ đã biết:

```hcl
check "api_endpoint_health" {
  data "http" "api" {
    url = var.api_health_url
  }

  assert {
    condition     = data.http.api.status_code == 200
    error_message = "API health endpoint không trả HTTP 200; cần kiểm tra readiness của dịch vụ."
  }
}
```

Nếu URL phụ thuộc vào output chỉ có sau khi tạo load balancer, Terraform có thể trì hoãn việc đọc data source và đánh giá assertion đến apply. Khi đó check phản ánh kết quả quan sát được ở thời điểm Terraform chạy.

Kiểm tra này không bảo đảm dịch vụ tiếp tục khỏe sau khi apply kết thúc. Để theo dõi liên tục, cần hệ thống monitoring/alerting chuyên dụng. Check block chỉ bổ sung một phép kiểm tra tại thời điểm plan/apply.

## 14. Khi condition chưa biết tại thời điểm plan

Terraform thường biết một số giá trị trước khi tạo resource, nhưng các giá trị computed như ID, DNS name hoặc endpoint có thể chưa biết cho đến apply.

Ví dụ:

```hcl
resource "aws_lb" "application" {
  name               = var.load_balancer_name
  load_balancer_type = "application"
  subnets            = var.public_subnet_ids
}

check "load_balancer_name_available" {
  assert {
    condition     = length(aws_lb.application.dns_name) > 0
    error_message = "Load balancer chưa có DNS name."
  }
}
```

Nếu DNS name chưa biết trong plan, Terraform trì hoãn đánh giá assertion đến lúc giá trị có sẵn. Không nên coi việc chưa có kết quả ở plan là assertion thành công. Hãy đọc thông tin plan/apply để hiểu điều kiện nào đã được đánh giá và điều kiện nào được trì hoãn.

## 15. Check block và data source có thể ảnh hưởng đến độ tin cậy của plan

Data source bên trong check block có thể gọi API hoặc endpoint bên ngoài. Kết quả phụ thuộc vào:

- Mạng từ máy chạy Terraform tới hệ thống đích.
- DNS, proxy và firewall.
- Credential và quyền truy cập.
- Trạng thái dịch vụ tại thời điểm kiểm tra.
- Timeout và khả năng phản hồi của endpoint.

Một warning có thể phản ánh dịch vụ không khỏe, nhưng cũng có thể do runner không kết nối được endpoint. Vì vậy error message nên phân biệt mục tiêu kiểm tra và thông tin đủ để điều tra; log CI nên giữ ngữ cảnh request mà không làm lộ secret.

Không thiết kế check phụ thuộc vào một endpoint không ổn định nếu cảnh báo liên tục không giúp ích cho quyết định triển khai. Chọn timeout, endpoint health và tần suất chạy phù hợp với môi trường.

## 16. Check block không phải policy gate

Một policy gate là cơ chế buộc thay đổi phải đáp ứng quy tắc trước khi được phép tiếp tục. Check block không có semantics chặn, vì vậy không nên dùng nó cho các yêu cầu bắt buộc như:

- Cấm mở cổng quản trị ra Internet.
- Bắt buộc mã hóa dữ liệu.
- Cấm tắt deletion protection ở production.
- Cấm triển khai image không được phê duyệt.
- Bắt buộc một resource phải nằm trong network được chỉ định.

Những quy tắc đó cần được thực thi bằng validation, precondition, policy-as-code hoặc kiểm soát ở pipeline phù hợp. Check có thể bổ sung cảnh báo để nhóm dễ nhận biết, nhưng không thay thế cơ chế thực thi.

Ví dụ, nếu production bắt buộc bật mã hóa:

```hcl
resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.volume_size
  encrypted         = var.encrypted

  lifecycle {
    precondition {
      condition     = var.environment != "production" || var.encrypted
      error_message = "Volume production bắt buộc phải được mã hóa."
    }
  }
}
```

Nếu dùng check cho cùng quy tắc, Terraform chỉ cảnh báo và vẫn có thể tiếp tục. Đó không phải hành vi phù hợp với một yêu cầu bảo mật bắt buộc.

## 17. Check failure và CI/CD

Do check failure phát warning, job CI không nên giả định rằng mọi assertion false sẽ làm lệnh `terraform plan` hoặc `terraform apply` trả exit code khác 0. Nếu tổ chức muốn coi một số cảnh báo là điều kiện cần xử lý trước khi merge, cần thiết kế một bước policy/quality gate riêng.

Một pipeline có thể chia trách nhiệm:

1. `terraform fmt` và `terraform validate` kiểm tra định dạng, cú pháp và tính hợp lệ của cấu hình.
2. `terraform plan` tạo kế hoạch và phát các warning từ check.
3. Bước thu thập/log cảnh báo giúp reviewer nhìn thấy check failure.
4. Policy gate riêng áp dụng quy tắc bắt buộc nếu nhóm cần chặn.
5. Người có thẩm quyền review plan và quyết định apply.

Không phân tích log bằng một chuỗi văn bản quá mong manh để làm policy gate bảo mật. Với yêu cầu compliance, dùng cơ chế policy có cấu trúc và kiểm tra có thể kiểm chứng.

## 18. Check block và terraform validate/test

`terraform validate` kiểm tra cấu hình có hợp lệ về cú pháp và cấu trúc hay không, đồng thời kiểm tra các tham chiếu và kiểu dữ liệu có thể xác định mà không cần triển khai hạ tầng. Nó không thay thế việc đánh giá các check assertion dựa trên trạng thái runtime.

`terraform test` (được giới thiệu từ Terraform 1.6.0) chạy các test case được định nghĩa cho module/root module, có thể kiểm tra hành vi cấu hình và các điều kiện mong đợi trong môi trường kiểm thử. Test là cơ chế kiểm thử có chủ đích, khác với check block dùng để phát cảnh báo trong plan/apply thông thường; vì vậy dự án dùng Terraform 1.5.x có thể dùng check block nhưng chưa có lệnh `terraform test`.

Các lệnh tham khảo:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan
terraform test
```

Không phải mọi dự án đều cần chạy `terraform test` trong mọi lần plan. Hãy lựa chọn các bước phù hợp với loại thay đổi và môi trường; riêng check block vẫn được Terraform đánh giá trong plan/apply khi các giá trị cần thiết đã sẵn sàng.

## 19. Thiết kế error_message hữu ích

Một thông báo tốt cần nói rõ điều kiện nào không đạt và nên điều tra ở đâu. Tránh thông báo chung chung như:

```hcl
check "service" {
  assert {
    condition     = var.service_ready
    error_message = "Check failed."
  }
}
```

Nên viết rõ mục tiêu và ngữ cảnh:

```hcl
check "service_readiness" {
  assert {
    condition     = var.service_ready
    error_message = "Dịch vụ chưa báo trạng thái ready; kiểm tra deployment status và health endpoint trước khi kết thúc rollout."
  }
}
```

Thông báo nên:

- Nêu tên điều kiện hoặc thuộc tính đang được kiểm tra.
- Nêu trạng thái mong đợi.
- Gợi ý nguồn cần kiểm tra tiếp theo.
- Không chứa secret, token hoặc dữ liệu nhạy cảm.
- Không tuyên bố rằng Terraform đã dừng nếu check failure chỉ tạo warning.

## 20. Tổ chức check theo mục tiêu vận hành

Trong root module điều phối một kiến trúc lớn, có thể nhóm check theo mục tiêu dễ hiểu:

```text
checks/
  availability
  network
  service-health
  capacity
  observability
```

Đây chỉ là cách phân loại về mặt tư duy; check block được khai báo trong file Terraform cùng cấu hình của module, không cần tạo thư mục riêng cho mỗi check.

Tên check nên mô tả phạm vi:

- `network_resilience`
- `application_health`
- `production_capacity`
- `monitoring_enabled`
- `backup_configuration`

Nếu check có data source, hãy bảo đảm nguồn dữ liệu có thể truy cập từ nơi Terraform chạy. Check dựa trên endpoint nội bộ có thể hoạt động trên runner self-hosted trong VPC nhưng thất bại trên runner public bên ngoài.

## 21. Quy trình thêm check block vào root module

Một quy trình thực hiện có thể gồm:

1. Xác định điều kiện cần quan sát và lý do nhóm cần cảnh báo.
2. Quyết định đây là warning hay điều kiện bắt buộc phải chặn.
3. Nếu chỉ cần cảnh báo, thiết kế `check` và `assert`; nếu cần chặn, chọn validation/precondition/postcondition hoặc policy gate.
4. Xác định dữ liệu cần kiểm tra đến từ input, resource, module output hay data source.
5. Kiểm tra phiên bản Terraform tối thiểu là 1.5.0.
6. Viết condition trả về boolean và error message có ngữ cảnh.
7. Kiểm tra trường hợp giá trị chưa biết ở plan và sẽ được đánh giá khi apply.
8. Chạy validate và plan trong môi trường phù hợp.
9. Tạo tình huống điều kiện đạt và không đạt để xác minh warning có đúng như mong đợi.
10. Xác nhận CI ghi nhận warning và không nhầm warning với lỗi chặn.
11. Cập nhật tài liệu để người vận hành hiểu ý nghĩa của check failure.

Đối với check gọi endpoint, kiểm tra từ đúng mạng và runner mà pipeline sẽ sử dụng. Một endpoint có thể truy cập được từ máy cá nhân nhưng không truy cập được từ CI.

## 22. Ví dụ kết hợp cảnh báo và điều kiện bắt buộc

Giả sử production cần bật encryption như một quy tắc bắt buộc, đồng thời nhóm muốn cảnh báo nếu số replica thấp hơn mức khuyến nghị.

```hcl
variable "environment" {
  type = string
}

variable "encrypted" {
  type    = bool
  default = true
}

variable "replica_count" {
  type    = number
  default = 2
}

resource "aws_db_instance" "application" {
  identifier        = var.database_identifier
  instance_class    = var.database_instance_class
  allocated_storage = 100
  engine            = "postgres"
  storage_encrypted = var.encrypted

  lifecycle {
    precondition {
      condition     = var.environment != "production" || var.encrypted
      error_message = "Database production bắt buộc bật storage encryption."
    }
  }
}

check "database_resilience" {
  assert {
    condition     = var.environment != "production" || var.replica_count >= 2
    error_message = "Database production nên có ít nhất hai replica theo tiêu chuẩn resilience của nhóm."
  }
}
```

Ví dụ minh họa sự khác nhau về ý định. Encryption là điều kiện bắt buộc nên dùng precondition; số replica là tiêu chí cảnh báo trong ví dụ nên dùng check. Trong cấu hình thực tế cần khai báo đầy đủ các biến như `database_identifier` và `database_instance_class`, đồng thời triển khai replica theo đúng resource/module của provider.

## 23. Những nhầm lẫn thường gặp

**"Check failure sẽ làm terraform apply thất bại."** Không đúng. Check assertion thất bại tạo warning và Terraform tiếp tục.

**"error_message có chữ error nên đây là lỗi chặn."** Không đúng. Đây là tên thuộc tính của assertion; check failure vẫn mang tính cảnh báo.

**"Check block thay thế variable validation."** Không đúng. Validation bảo đảm input hợp lệ và chặn khi sai; check quan sát điều kiện và cảnh báo.

**"Check block phù hợp để cấm cấu hình không an toàn."** Không đúng. Dùng precondition, validation hoặc policy gate cho quy tắc bắt buộc.

**"Check block là hệ thống monitoring liên tục."** Không đúng. Terraform đánh giá check trong các lần plan/apply, không theo dõi dịch vụ liên tục.

**"terraform validate sẽ chứng minh endpoint đang healthy."** Không đúng. Validate kiểm tra cấu hình; kiểm tra endpoint cần data source và quá trình plan/apply phù hợp.

**"Một check chưa được đánh giá trong plan là đã đạt."** Không đúng. Nếu dữ liệu chưa biết, Terraform có thể trì hoãn assertion đến apply.

**"CI có thể chỉ dựa vào exit code để phát hiện mọi check failure."** Không đúng. Check failure là warning; pipeline cần thu thập và xử lý cảnh báo theo chính sách riêng.

## 24. Checklist review check block

- [ ] Check mô tả một mục tiêu quan sát rõ ràng.
- [ ] Điều kiện thực sự chỉ cần cảnh báo, không phải quy tắc bắt buộc.
- [ ] Nếu phải chặn, đã chọn validation/precondition/postcondition hoặc policy gate.
- [ ] Terraform CLI tối thiểu là 1.5.0.
- [ ] Mỗi condition trả về giá trị boolean.
- [ ] Error message mô tả trạng thái mong đợi và hướng điều tra.
- [ ] Data source có thể truy cập từ môi trường chạy Terraform.
- [ ] Không đưa secret hoặc dữ liệu nhạy cảm vào URL/message/log.
- [ ] Đã hiểu assertion nào có thể bị trì hoãn đến apply.
- [ ] CI có cách hiển thị warning cho reviewer.
- [ ] Không nhầm check block với monitoring liên tục.
- [ ] Có ví dụ kiểm tra cả trường hợp đạt và không đạt.

## 25. Tự kiểm tra mức độ hiểu bài

1. `check` block được giới thiệu từ phiên bản Terraform nào?
2. Một check block gồm những thành phần chính nào?
3. Khi assertion trả về false, Terraform xử lý như thế nào?
4. Vì sao tên `error_message` không có nghĩa check failure sẽ chặn apply?
5. Khi nào assertion được đánh giá ở plan và khi nào bị trì hoãn đến apply?
6. Làm thế nào để dùng data source bên trong check block để kiểm tra HTTP endpoint?
7. Check khác variable validation ở mục tiêu và mức độ chặn như thế nào?
8. Precondition và postcondition phù hợp với loại điều kiện nào?
9. Vì sao check block không thể thay thế policy gate hoặc monitoring liên tục?
10. CI cần xử lý check warning thế nào nếu nhóm muốn reviewer nhìn thấy?

Khi trả lời được các câu hỏi này, người học có thể thiết kế check block phù hợp, diễn giải đúng tính chất warning, lựa chọn cơ chế chặn khi cần và tích hợp cảnh báo vào quy trình Terraform mà không nhầm lẫn giữa quan sát vận hành với kiểm soát điều kiện bắt buộc.
