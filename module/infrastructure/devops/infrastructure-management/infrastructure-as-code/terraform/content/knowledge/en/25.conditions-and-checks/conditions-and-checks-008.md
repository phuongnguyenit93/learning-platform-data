# Phân biệt kiểm tra trong cấu hình với kiểm thử tích hợp và chính sách tổ chức

## Mục tiêu

Một cấu hình Terraform có thể đúng cú pháp nhưng vẫn tạo ra hạ tầng sai mục đích: môi trường production dùng loại máy không được phê duyệt, bucket thiếu mã hóa, subnet không thuộc vùng mạng mong muốn hoặc endpoint sau triển khai không phản hồi. Những rủi ro này cần nhiều lớp kiểm tra, bởi mỗi lớp trả lời một câu hỏi khác nhau.

Terraform cung cấp validation cho input, precondition và postcondition cho các điều kiện gắn với resource/data, cùng `check` block để quan sát các điều kiện vận hành. Terraform test và integration test kiểm tra hành vi của cấu hình trong môi trường thử nghiệm. Chính sách tổ chức như Sentinel, OPA hoặc policy gate trong CI/CD kiểm soát quy tắc áp dụng rộng cho nhiều repository và nhóm. Dùng đúng lớp giúp lỗi được phát hiện ở thời điểm phù hợp và tránh nhầm một cảnh báo với một cổng chặn triển khai.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Điều kiện và kiểm tra`, bài này tập trung phân biệt kiểm tra nằm trong cấu hình Terraform với kiểm thử tích hợp và chính sách tổ chức, qua đó thiết kế quy trình kiểm soát nhiều lớp.

Sau khi hoàn thành, bạn có thể:

- Chọn đúng nơi đặt điều kiện: variable validation, precondition, postcondition hoặc `check` block.
- Giải thích thời điểm chạy và mức độ chặn của từng loại condition.
- Phân biệt kiểm tra cấu hình với kiểm thử Terraform và kiểm thử tích hợp trên hạ tầng thật.
- Thiết kế Terraform tests cho plan và apply trong môi trường kiểm thử.
- Dùng policy-as-code để thực thi quy tắc chung trên plan của nhiều nhóm.
- Phân biệt cảnh báo, lỗi cấu hình và policy gate bắt buộc.
- Kết hợp các lớp kiểm tra trong CI/CD mà không lặp lại hoặc bỏ sót trách nhiệm.
- Đọc kết quả kiểm tra, xác định owner và xử lý lỗi theo đúng lớp.

## Vì sao cần nhiều lớp kiểm tra?

Không có một loại check duy nhất có thể xác minh mọi khía cạnh của hạ tầng. Ví dụ, một biến `environment` có thể nhận đúng giá trị `prod`, nhưng cấu hình vẫn có thể tạo bucket không bật mã hóa; resource có thể được tạo thành công nhưng ứng dụng không truy cập được; plan có thể hợp lệ nhưng vi phạm chính sách tổ chức cấm public IP.

Các lớp kiểm tra thường trả lời những câu hỏi sau:

| Lớp | Câu hỏi chính | Phạm vi |
|---|---|---|
| Input validation | Giá trị đầu vào có đúng kiểu và miền giá trị không? | Một biến hoặc tập input của module |
| Preconditions | Điều kiện cần có trước khi Terraform thực hiện thao tác có thỏa mãn không? | Resource, data source hoặc biểu thức liên quan |
| Postconditions | Kết quả đọc/tạo có đáp ứng điều kiện mong muốn không? | Resource hoặc data source sau khi có kết quả |
| `check` block | Một điều kiện vận hành hoặc quan sát có đang đúng không? | Một assertion có thể phát cảnh báo trong plan/apply |
| Terraform test | Cấu hình/module có cho kết quả như mong đợi trong test case không? | Một hoặc nhiều run trong test file |
| Integration test | Hạ tầng và dịch vụ có hoạt động khi kết nối với thành phần thật không? | Một luồng qua nhiều thành phần |
| Organization policy | Thay đổi có tuân thủ tiêu chuẩn chung của tổ chức không? | Nhiều module, repository, team hoặc workspace |

Các lớp có thể cùng kiểm tra một chủ đề nhưng phục vụ mục đích khác nhau. Ví dụ, variable validation xác nhận input `region` thuộc danh sách được hỗ trợ; policy-as-code có thể cấm một số region đối với production; integration test xác minh endpoint trong region đó thực sự phục vụ được yêu cầu.

## Kiểm tra trong cấu hình Terraform

### 1. Variable validation: kiểm tra giá trị đầu vào

Variable validation phù hợp khi một input có miền giá trị hoặc định dạng rõ ràng. Ví dụ module chỉ cho phép ba môi trường:

```hcl
variable "environment" {
  description = "Môi trường triển khai."
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}
```

Ví dụ khác: kiểm tra CIDR có định dạng hợp lệ và không để danh sách subnet rỗng:

```hcl
variable "vpc_cidr" {
  description = "CIDR block của VPC."
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr phải là một IPv4 CIDR hợp lệ."
  }
}

variable "private_subnet_cidrs" {
  description = "Danh sách CIDR của private subnet."
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_cidrs) >= 2
    error_message = "Cần ít nhất hai private subnet CIDR."
  }
}
```

Validation được đánh giá khi Terraform có đủ giá trị để kiểm tra. Nếu điều kiện sai, Terraform báo lỗi và dừng quy trình plan/apply trước khi thực hiện thay đổi resource phụ thuộc vào input đó. Đây là nơi phù hợp để kiểm tra miền giá trị, định dạng, giới hạn số lượng và các bất biến thuộc hợp đồng module.

Không dùng variable validation để xác minh một dịch vụ bên ngoài đã hoạt động. Input `api_domain` có thể đúng định dạng nhưng endpoint vẫn có thể không phân giải DNS hoặc trả về HTTP 500. Việc kiểm tra hoạt động thật thuộc integration/health test.

### 2. Preconditions: điều kiện phải đúng trước thao tác

Precondition diễn tả điều kiện cần thỏa mãn trước khi Terraform tiếp tục thao tác với resource hoặc data source. Ví dụ, production không được dùng instance type thử nghiệm:

```hcl
resource "aws_instance" "api" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    precondition {
      condition = (
        var.environment != "prod" ||
        var.instance_type != "t2.micro"
      )
      error_message = "Production không được dùng t2.micro cho API."
    }
  }
}
```

Precondition phù hợp với quy tắc phụ thuộc vào nhiều giá trị hoặc điều kiện của resource/module, chẳng hạn input phải tương thích với một tài nguyên khác. Khi điều kiện sai, Terraform báo lỗi và không tiếp tục thao tác resource tương ứng.

Ví dụ kiểm tra data source phải tìm thấy một AMI phù hợp:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["123456789012"]

  filter {
    name   = "name"
    values = ["company-approved-*"]
  }

  lifecycle {
    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "AMI được chọn phải hỗ trợ kiến trúc x86_64."
    }
  }
}
```

Ví dụ dùng postcondition vì điều kiện kiểm tra thuộc tính trả về sau khi data source được đọc. Nếu cần kiểm tra điều kiện trước khi truy vấn, có thể đặt precondition phù hợp trong lifecycle của data source.

### 3. Postconditions: kiểm tra kết quả sau thao tác

Postcondition kiểm tra kết quả mà resource hoặc data source trả về. Ví dụ, sau khi tạo bucket, xác minh ARN đã được provider trả về:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name

  lifecycle {
    postcondition {
      condition     = self.arn != ""
      error_message = "Provider phải trả về ARN của bucket logs."
    }
  }
}
```

Postcondition có thể kiểm tra thuộc tính của chính object qua `self` hoặc kết quả data source. Khi postcondition thất bại, Terraform báo lỗi và ngăn các resource phụ thuộc tiếp tục dựa trên kết quả không đạt yêu cầu. Cần hiểu rằng thao tác provider có thể đã xảy ra trước khi postcondition được đánh giá; nếu resource vừa được tạo, lỗi postcondition không nhất thiết có nghĩa resource đã được tự động xóa hoặc rollback.

Vì vậy, postcondition phù hợp để bảo vệ tính hợp lệ của kết quả và dependency downstream, nhưng không nên xem là giao dịch rollback toàn bộ hạ tầng.

### 4. Check blocks: quan sát và cảnh báo

`check` block cho phép khai báo assertion để quan sát điều kiện vận hành. Check blocks được hỗ trợ từ Terraform 1.5.0. Ví dụ kiểm tra một endpoint health:

```hcl
terraform {
  required_providers {
    http = {
      source  = "hashicorp/http"
      version = "~> 3.0"
    }
  }
}

check "api_health" {
  data "http" "api" {
    url = "https://${var.api_domain}/health"
  }

  assert {
    condition     = data.http.api.status_code == 200
    error_message = "API health endpoint không trả về HTTP 200."
  }
}
```

Check block chạy assertion trong quá trình plan/apply khi Terraform có thể đánh giá dữ liệu cần thiết. Nếu assertion thất bại, Terraform phát cảnh báo và tiếp tục quy trình; check block không phải cổng chặn tương đương variable validation, precondition hoặc postcondition.

Điều này hữu ích cho các điều kiện quan sát như endpoint health, trạng thái kết nối hoặc thông tin cần cảnh báo. Nếu tổ chức yêu cầu endpoint phải khỏe trước khi release, cần thêm CI gate hoặc integration test có hành vi thất bại rõ ràng; không dựa vào check warning như một policy bắt buộc.

### So sánh bốn loại điều kiện trong cấu hình

| Cơ chế | Kiểm tra gì? | Thời điểm | Hành vi khi thất bại |
|---|---|---|---|
| Variable validation | Giá trị input | Khi giá trị đủ để đánh giá trong plan | Báo lỗi, chặn tiếp tục |
| Precondition | Điều kiện trước thao tác resource/data | Trước thao tác liên quan | Báo lỗi, chặn thao tác liên quan |
| Postcondition | Kết quả sau khi resource/data được đọc hoặc thao tác | Sau khi có kết quả | Báo lỗi, chặn dependency downstream; thao tác provider có thể đã xảy ra |
| `check` assertion | Điều kiện quan sát/vận hành | Trong plan/apply khi đủ dữ liệu | Cảnh báo, tiếp tục quy trình |

Chọn cơ chế dựa trên ý nghĩa của điều kiện và hậu quả nếu nó sai. Một quy tắc bắt buộc không nên chỉ được viết thành `check` assertion nếu pipeline vẫn có thể apply khi assertion cảnh báo.

## Terraform test: kiểm tra module và cấu hình bằng test case

Terraform test được giới thiệu từ Terraform 1.6.0, sử dụng các file có tên kết thúc bằng `.tftest.hcl` hoặc `.tftest.json`. Test file khai báo biến, các run và assertion để kiểm tra hành vi cấu hình.

Ví dụ test một root module ở chế độ plan:

```hcl
run "dev_uses_expected_tags" {
  command = plan

  variables {
    environment = "dev"
  }

  assert {
    condition     = aws_s3_bucket.logs.tags["Environment"] == "dev"
    error_message = "Bucket logs phải có tag Environment=dev."
  }
}
```

Test này xác minh cấu hình dự kiến tạo tag đúng trong plan. Nó không chứng minh bucket thật đã được tạo hoặc endpoint ứng dụng có thể truy cập.

Chạy test:

```shell
terraform test
```

Terraform test có thể chạy plan hoặc apply tùy `command` của từng run. Với test apply, Terraform có thể tạo tài nguyên thật trong môi trường thử nghiệm và cố gắng dọn dẹp sau test. Cần dùng account/project riêng, dữ liệu thử nghiệm, giới hạn chi phí và tránh chạy test apply trên state production.

### Khi nào dùng Terraform test?

- Kiểm tra module tạo đúng resource type và thuộc tính dự kiến.
- Kiểm tra biến đầu vào và điều kiện validation.
- Kiểm tra output có cấu trúc hoặc giá trị đúng.
- Kiểm tra plan không tạo resource ngoài phạm vi.
- Kiểm tra một số hành vi provider bằng test apply trong môi trường cô lập.
- Bảo đảm refactor module không làm thay đổi hành vi quan trọng.

Terraform test phù hợp với test tự động gần cấu hình. Nó không thay thế kiểm thử end-to-end của ứng dụng, kiểm tra bảo mật chuyên sâu hoặc policy-as-code ở cấp tổ chức.

## Integration test: kiểm tra nhiều thành phần hoạt động cùng nhau

Integration test kiểm tra hành vi khi các thành phần thực tế được kết nối. Sau khi Terraform tạo VPC, load balancer, compute và database, một test có thể xác minh:

- Ứng dụng truy cập được database qua network path dự kiến.
- Endpoint health trả về HTTP 200.
- DNS phân giải tới endpoint đúng.
- Security group cho phép luồng cần thiết và chặn luồng không được phép.
- IAM role cho phép ứng dụng truy cập đúng secret/object.
- Backup/restore hoặc failover hoạt động theo yêu cầu.

Ví dụ pipeline sau khi apply môi trường test:

```shell
terraform apply -auto-approve test.tfplan
./scripts/wait-for-api.ps1 -Url "https://test.example.internal/health"
./scripts/run-integration-tests.ps1 -Environment test
```

Tên script chỉ là ví dụ minh họa. Integration test cần xác định rõ môi trường, endpoint, dữ liệu thử nghiệm, timeout, cleanup và cách xử lý nếu test thất bại.

Integration test thường cần resource thật hoặc dịch vụ mô phỏng đủ gần với môi trường thật. Nó phát hiện lỗi mà static validation hoặc plan assertion không thể thấy, nhưng tốn thời gian và chi phí hơn, phụ thuộc network/credential và có thể không ổn định nếu môi trường dùng chung.

### Kiểm thử không được tự động xóa dữ liệu quan trọng

Test apply có thể tạo tài nguyên và test cleanup có thể destroy chúng. Trước khi chạy, dùng account và state riêng, gắn tag test, giới hạn quyền và bảo đảm resource test không trỏ tới database hoặc bucket production. Có quy trình cleanup độc lập cho trường hợp test bị ngắt giữa chừng.

## Chính sách tổ chức: policy-as-code

Policy-as-code thực thi các quy tắc chung mà từng module riêng lẻ không nên tự quyết định. Ví dụ:

- Production không được tạo resource public trừ ngoại lệ được duyệt.
- Storage phải bật encryption và logging.
- Resource phải có tag owner, cost center và environment.
- Chỉ được triển khai ở region nằm trong danh sách được phê duyệt.
- Instance type phải thuộc danh mục chuẩn.
- Không được tắt backup hoặc audit logging cho tài nguyên quan trọng.
- Thay đổi IAM không được cấp quyền wildcard ngoài ngoại lệ.

Policy có thể chạy trên plan JSON hoặc trong nền tảng thực thi Terraform. Một số hệ thống cung cấp policy framework như Sentinel; tổ chức khác dùng Open Policy Agent (OPA), Conftest hoặc công cụ policy tích hợp CI/CD. Công cụ và ngôn ngữ có thể khác nhau, nhưng nguyên tắc là kiểm tra kế hoạch thay đổi theo chuẩn dùng chung.

### Ví dụ chính sách bắt buộc tag

Một policy kiểm tra resource plan có tag `Owner` và `Environment`:

```rego
package terraform.policy

deny contains msg if {
  rc := input.resource_changes[_]
  rc.change.actions[_] == "create"
  tags := object.get(rc.change.after, "tags", {})
  not tags.Owner
  msg := sprintf("%s thiếu tag Owner", [rc.address])
}

deny contains msg if {
  rc := input.resource_changes[_]
  rc.change.actions[_] == "create"
  tags := object.get(rc.change.after, "tags", {})
  not tags.Environment
  msg := sprintf("%s thiếu tag Environment", [rc.address])
}
```

Đây là ví dụ minh họa Rego/OPA, cần điều chỉnh theo schema plan JSON và policy bundle của tổ chức. Trong thực tế, cần xử lý trường hợp tag được kế thừa, giá trị unknown trong plan, resource type không hỗ trợ tags và ngoại lệ đã phê duyệt.

### Policy có thể advisory hoặc mandatory

Một policy có thể chỉ cảnh báo để nhóm nhận biết rủi ro, hoặc là mandatory gate khiến pipeline/remote run thất bại nếu vi phạm. Hành vi phụ thuộc cấu hình enforcement của công cụ.

Policy tổ chức nên có:

- Owner của policy và người chịu trách nhiệm cập nhật.
- Phạm vi áp dụng: repository, workspace, project, account hoặc resource type.
- Mức độ enforcement: advisory hay mandatory.
- Cách khai báo exception, người phê duyệt và thời hạn hết hiệu lực.
- Test case cho policy pass/fail và dữ liệu unknown.
- Cơ chế versioning, rollout và thông báo thay đổi policy.

Không nên đặt tất cả policy tổ chức trong từng module riêng lẻ. Điều đó gây lặp, khó cập nhật và có thể tạo các chuẩn khác nhau giữa các nhóm. Module vẫn nên cung cấp input/validation để có giao diện tốt; policy-as-code kiểm tra quy tắc dùng chung ở cấp rộng hơn.

## Phân biệt bốn lớp: cấu hình, test, integration và policy

| Tiêu chí | Kiểm tra trong HCL | Terraform test | Integration test | Organization policy |
|---|---|---|---|---|
| Đối tượng | Input, điều kiện và thuộc tính resource | Hành vi cấu hình/module qua run/assertion | Hành vi dịch vụ và thành phần đã triển khai | Kế hoạch thay đổi theo chuẩn tổ chức |
| Dữ liệu | Biến, biểu thức, provider/data source | Test variables, plan/state và provider | Endpoint, API, network, dữ liệu thật | Plan JSON hoặc run metadata |
| Thời điểm | Plan/apply | Trong test job | Sau triển khai hoặc trên môi trường test | Trước apply hoặc trong policy gate |
| Phạm vi | Gần resource/module | Một module/root module | Nhiều thành phần | Nhiều team/repository/workspace |
| Thất bại | Lỗi hoặc cảnh báo tùy loại condition | Test run thất bại | Test pipeline thất bại | Advisory hoặc chặn tùy enforcement |
| Chi phí | Thấp | Thấp đến trung bình; apply test có thể tốn tài nguyên | Trung bình đến cao | Tùy công cụ và quy mô policy |

Ví dụ một thay đổi database:

1. Variable validation kiểm tra `storage_gb` là số hợp lệ và đạt giới hạn module.
2. Precondition kiểm tra encryption được bật khi môi trường là production.
3. Terraform test xác minh plan có `storage_encrypted = true`.
4. Organization policy cấm database production không bật encryption hoặc thiếu backup tag.
5. Integration test xác minh ứng dụng kết nối được database sau triển khai và migration chạy thành công.

Mỗi lớp kiểm tra một phần của yêu cầu; kết hợp đúng cách sẽ giảm khoảng trống kiểm soát.

## Thiết kế pipeline kiểm tra nhiều lớp

Một pipeline Terraform có thể tổ chức theo thứ tự sau:

```text
Pull request / commit
        |
        v
terraform fmt + validate
        |
        v
Variable validation + preconditions
        |
        v
terraform test (plan-oriented tests)
        |
        v
terraform plan -out=tfplan
        |
        v
Policy-as-code gate
        |
        v
Review + approval
        |
        v
terraform apply tfplan
        |
        v
Integration / smoke tests
        |
        v
Audit + report
```

Sơ đồ là một cách tổ chức tham khảo. Variable validation, preconditions, postconditions và check assertions được Terraform đánh giá trong các giai đoạn plan/apply tương ứng khi dữ liệu đã sẵn sàng; chúng không phải một job tuần tự độc lập sau apply. Pipeline cần xử lý cảnh báo của check riêng với lỗi chặn. Integration test thường chạy sau apply khi endpoint và tài nguyên đã sẵn sàng.

### Gợi ý phân chia job

| Job | Nội dung | Quyền cần có |
|---|---|---|
| Static validation | fmt, init readonly, validate | Đọc source và tải provider/module; không cần quyền apply cloud |
| Terraform tests | Chạy test plan; test apply chỉ trong account test | Plan tests có thể cần quyền đọc; apply tests cần quyền tạo resource test |
| Plan and policy | Tạo plan, chuyển plan JSON cho policy engine | Quyền đọc state và refresh resource; policy engine không cần quyền ghi resource |
| Apply | Áp dụng saved plan đã được duyệt | Quyền thay đổi resource và cập nhật state |
| Integration | Gọi endpoint, API và dịch vụ sau triển khai | Credential test giới hạn phạm vi và quyền truy cập dịch vụ |
| Scheduled checks | Kiểm tra health, drift hoặc policy định kỳ | Chỉ cấp quyền đọc nếu không có thao tác sửa |

Tách job theo quyền giúp giảm blast radius. Một job chỉ kiểm tra policy không cần credential có quyền thay đổi hạ tầng; integration test chỉ cần quyền gọi dịch vụ và dữ liệu test.

## Xử lý unknown values trong plan

Một số giá trị chỉ có sau apply, ví dụ ID của resource mới. Điều kiện dùng giá trị đó có thể chưa được Terraform đánh giá hoàn toàn ở thời điểm plan. Khi gặp unknown:

- Xác định biểu thức phụ thuộc vào resource nào.
- Kiểm tra điều kiện có thể được đánh giá sau khi provider trả kết quả không.
- Dùng precondition cho điều kiện cần chặn trước thao tác khi có đủ dữ liệu.
- Dùng postcondition để kiểm tra kết quả sau thao tác.
- Dùng integration test hoặc policy gate khi cần xác minh điều kiện ở phạm vi rộng hơn.
- Không thay unknown bằng giá trị giả chỉ để làm test pass.

Policy engine cũng cần xử lý unknown trong plan JSON. Một policy mandatory nên định nghĩa rõ trường hợp chưa thể kết luận: fail closed, yêu cầu approval hoặc đưa vào trạng thái review tùy mức rủi ro. Không âm thầm bỏ qua thuộc tính unknown quan trọng.

## Quản lý ngoại lệ chính sách

Không phải mọi ngoại lệ đều là sai phạm. Một workload có thể cần public endpoint, một dịch vụ legacy có thể chưa hỗ trợ encryption theo chuẩn mới, hoặc một đợt migration có thời hạn cần dùng cấu hình tạm.

Ngoại lệ nên có:

- Resource address hoặc phạm vi policy được miễn.
- Lý do nghiệp vụ và rủi ro đã đánh giá.
- Owner và người phê duyệt.
- Biện pháp bù trừ nếu có.
- Thời điểm bắt đầu và hết hạn.
- Ticket/record để audit.
- Điều kiện đóng ngoại lệ và cách kiểm tra sau đó.

Tránh viết exception quá rộng như bỏ qua toàn bộ repository hoặc mọi resource cùng loại. Policy engine nên hỗ trợ ngoại lệ hẹp, có thời hạn và có thể truy vết.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Variable validation không bắt được lỗi endpoint | Validation chỉ kiểm tra input, không gọi kiểm tra dịch vụ thật | Dùng integration test hoặc health check sau triển khai |
| Precondition thất bại trước khi tạo resource | Điều kiện đầu vào hoặc dependency không thỏa | Kiểm tra giá trị input, dependency và thông điệp lỗi |
| Postcondition thất bại nhưng resource đã tồn tại | Provider action có thể đã xảy ra trước khi kiểm tra kết quả | Kiểm tra remote resource, xử lý remediation và dependency downstream |
| `check` assertion thất bại nhưng pipeline vẫn tiếp tục | Check block phát cảnh báo, không phải hard gate | Thêm integration test hoặc CI policy gate bắt buộc nếu điều kiện phải chặn release |
| Terraform test pass nhưng ứng dụng không hoạt động | Test chỉ xác minh plan/configuration, không kiểm tra luồng thật | Bổ sung integration test sau apply |
| Integration test không ổn định | Phụ thuộc dịch vụ ngoài, thời gian khởi động hoặc dữ liệu dùng chung | Dùng test environment riêng, retry có giới hạn, health wait và cleanup |
| Policy báo lỗi dù module hợp lệ | Rule tổ chức khác với contract module hoặc chưa xử lý unknown | Review policy input/schema, thống nhất owner và cập nhật test case |
| Policy gate bị bypass thường xuyên | Enforcement hoặc quy trình exception quá lỏng | Chuyển policy quan trọng sang mandatory, giới hạn quyền bypass và audit |
| Policy lặp lại ở nhiều module | Quy tắc tổ chức được triển khai cục bộ | Đưa quy tắc chung vào policy-as-code và giữ validation module cho input riêng |
| Test apply để lại resource và phát sinh chi phí | Cleanup thất bại hoặc test bị ngắt | Gắn tag test, có janitor/cleanup job và kiểm tra resource tồn dư |

## Checklist chọn đúng lớp kiểm tra

- [ ] Giá trị input có type constraint và validation phù hợp.
- [ ] Điều kiện phải đúng trước thao tác được đặt trong precondition.
- [ ] Kết quả sau khi đọc/tạo resource có postcondition khi cần.
- [ ] Check block chỉ dùng cho assertion/quan sát phù hợp với hành vi cảnh báo.
- [ ] Module có Terraform tests cho hành vi cấu hình quan trọng.
- [ ] Luồng kết nối giữa nhiều dịch vụ có integration hoặc smoke test.
- [ ] Quy tắc dùng chung được thực thi bằng policy-as-code.
- [ ] Policy quan trọng có mức enforcement mandatory và quy trình exception.
- [ ] Unknown values được xử lý rõ trong condition và policy.
- [ ] Test apply chạy trong account/state riêng và có cleanup.
- [ ] Credential mỗi job được giới hạn theo quyền cần thiết.
- [ ] Kết quả, warning, failure và exception có owner cùng audit trail.

## Bài tự kiểm tra

1. Variable validation khác precondition ở mục đích nào?
2. Postcondition có thể thất bại sau khi provider đã tạo resource không? Điều này ảnh hưởng gì tới remediation?
3. Vì sao `check` block không phù hợp để làm hard gate cho một policy bắt buộc?
4. Terraform test có thể kiểm tra những gì mà integration test không cần thiết phải kiểm tra?
5. Vì sao integration test cần môi trường và dữ liệu riêng?
6. Policy-as-code khác validation đặt trong từng module như thế nào?
7. Khi một thuộc tính trong plan là unknown, policy engine nên xử lý ra sao?
8. Một ngoại lệ policy cần có những thông tin gì để có thể audit và hết hạn?

Bạn hoàn thành bài khi có thể nhận một yêu cầu kiểm soát hạ tầng, phân loại nó thành input/configuration condition, test hành vi, integration test hoặc policy tổ chức, rồi đặt check vào đúng thời điểm với hành vi pass/fail phù hợp.

Trong module Terraform, hãy dùng validation và pre/postconditions để bảo vệ hợp đồng cùng kết quả của cấu hình; dùng `check` block để quan sát và cảnh báo; dùng Terraform test và integration test để xác minh hành vi; dùng policy-as-code để thực thi tiêu chuẩn chung. Mỗi lớp cần có owner, phạm vi và cách xử lý thất bại rõ ràng để pipeline kiểm soát được thay đổi mà không nhầm cảnh báo với điều kiện bắt buộc.
