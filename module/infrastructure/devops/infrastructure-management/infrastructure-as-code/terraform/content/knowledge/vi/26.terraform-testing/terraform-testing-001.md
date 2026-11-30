# Xây dựng chiến lược kiểm thử từ kiểm tra tĩnh đến hạ tầng thực tế

Kiểm thử Terraform cần trả lời nhiều câu hỏi ở các mức khác nhau: HCL có đúng cú pháp và nhất quán không, module có đáp ứng contract đã công bố không, plan có tạo ra hành động đúng không, và hạ tầng sau khi triển khai có hoạt động như mong đợi không. Một lệnh terraform validate thành công chỉ xác nhận một phần nhỏ trong số đó. Chiến lược tốt kết hợp kiểm tra tĩnh, kiểm thử module, kiểm thử plan, kiểm thử tích hợp và kiểm thử chấp nhận trên môi trường được kiểm soát.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, kiểm thử là một phần của quy trình đưa thay đổi hạ tầng qua review và CI/CD. Bài thuộc chương **Kiểm thử Terraform**, hướng dẫn chọn tầng kiểm thử theo rủi ro, dùng công cụ Terraform có sẵn, viết test cho module, kiểm tra plan, triển khai vào môi trường cô lập và thu thập bằng chứng trước khi phát hành.

## 1. Mục tiêu và phạm vi của kiểm thử Terraform

Terraform mô tả và thay đổi hạ tầng thông qua provider, resource, data source, module và state. Một cấu hình có thể hợp lệ về cú pháp nhưng vẫn sai về ý định hoặc gây tác động ngoài dự kiến khi apply.

Chiến lược kiểm thử nên xác minh ít nhất bốn nhóm:

1. **Tính hợp lệ của cấu hình:** HCL được format, tham chiếu hợp lệ, provider requirements tương thích và các biểu thức có thể đánh giá.
2. **Hành vi của module:** input được kiểm tra, resource được cấu hình đúng, output phản ánh contract và các điều kiện bất biến được giữ.
3. **Tác động dự kiến:** plan chứa đúng thay đổi, không có create/update/delete/replace ngoài ý muốn.
4. **Kết quả vận hành:** tài nguyên được tạo hoặc cập nhật hoạt động được, đáp ứng kết nối, bảo mật, khả năng quan sát và yêu cầu dịch vụ.

Không phải mọi thay đổi đều cần chạy toàn bộ tầng kiểm thử. Một thay đổi chỉ sửa mô tả hoặc ví dụ có thể cần kiểm tra format và validate; thay đổi module network hoặc database có thể cần test module, plan trên môi trường đại diện và integration test.

### 1.1. Phân biệt các tầng kiểm thử

| Tầng | Câu hỏi chính | Có cần hạ tầng thật? | Ví dụ |
|---|---|---:|---|
| Formatting và validation | Cấu hình có hợp lệ về cấu trúc và tham chiếu không? | Không | `terraform fmt`, `terraform validate` |
| Static analysis | Có pattern lỗi, cấu hình yếu hoặc vi phạm policy không? | Không | TFLint, Checkov, Trivy |
| Module/unit test | Input, output và logic module có đúng contract không? | Thường không | `terraform test` với mock provider |
| Plan test | Terraform dự kiến thực hiện hành động gì? | Không cần apply; refresh có thể cần truy cập provider | `terraform plan`, plan assertions |
| Integration test | Các resource và dịch vụ có phối hợp được không? | Có hoặc dùng dịch vụ giả lập | Tạo VPC, subnet, instance trong tài khoản test |
| Acceptance test | Kết quả có đáp ứng yêu cầu sử dụng thực tế không? | Thường có | Kiểm tra endpoint, kết nối, policy và health |

Các tầng bổ sung cho nhau. Static analysis không chứng minh resource chạy được; mock provider không chứng minh API cloud thật chấp nhận cấu hình; integration test thành công không thay thế review plan và policy.

### 1.2. Chọn kiểm thử theo rủi ro

Đánh giá rủi ro dựa trên phạm vi thay đổi:

- **Thấp:** format, comment, tên output hoặc tài liệu; chạy format, validate và kiểm tra diff.
- **Trung bình:** thay đổi input validation, locals, output hoặc logic module; thêm module test và plan test.
- **Cao:** thay đổi network, IAM, encryption, database, storage, state/backend hoặc resource lifecycle; yêu cầu plan review, kiểm tra bảo mật và integration test phù hợp.
- **Rất cao:** replacement, migration, thay đổi state address, backend hoặc resource chứa dữ liệu quan trọng; cần kế hoạch rollback/recovery, thử nghiệm trong môi trường tương đương và phê duyệt riêng.

Mức rủi ro phải xét cả môi trường đích. Một thay đổi nhỏ trên module dùng chung có thể ảnh hưởng nhiều workspace hoặc nhiều đội triển khai.

## 2. Kiểm tra format và tính hợp lệ của cấu hình

Đây là tầng nhanh, ít tốn kém và nên chạy trên mọi pull request.

### 2.1. Chuẩn hóa HCL bằng terraform fmt

Chạy:

```shell
terraform fmt -check -recursive
```

Lệnh kiểm tra các file Terraform theo định dạng chuẩn mà không tự sửa chúng khi dùng `-check`. Nếu muốn tự format trong môi trường phát triển:

```shell
terraform fmt -recursive
```

Trong CI, dùng chế độ check để phát hiện file chưa được format và yêu cầu cập nhật trong commit. Không nên để pipeline âm thầm sửa mã nguồn rồi tiếp tục kiểm thử trên nội dung khác với pull request.

### 2.2. Khởi tạo dependency và validate

`terraform validate` cần thư mục đã được khởi tạo để Terraform có schema provider cần thiết. Với bước kiểm tra cấu hình không cần backend thực, có thể khởi tạo như sau:

```shell
terraform init -backend=false -lockfile=readonly
terraform validate
```

`-backend=false` bỏ qua cấu hình backend khi init cho mục đích kiểm tra. Nó không có nghĩa là bỏ qua provider; Terraform vẫn cần tải và khởi tạo dependency phù hợp.

`terraform validate` kiểm tra cú pháp, cấu trúc, tham chiếu và tính nhất quán nội bộ của cấu hình. Nó không xác nhận:

- Credential có quyền thao tác trên cloud.
- Resource ID hoặc tên remote object có tồn tại.
- API cloud chấp nhận mọi giá trị runtime.
- Plan không gây replacement hoặc downtime.
- Ứng dụng chạy đúng sau khi hạ tầng được tạo.

Vì vậy, validate là gate cần thiết nhưng không phải bằng chứng đủ để triển khai.

### 2.3. Giữ provider dependency nhất quán

CI nên dùng provider lock file đã commit:

```shell
terraform init -backend=false -lockfile=readonly
```

Nếu lock file chưa có checksum cho nền tảng chạy CI, cập nhật lock file trong pull request dependency riêng, có review. Không xóa lock file trong pipeline để tránh việc mỗi lần chạy tự chọn provider khác.

Module source và version cũng cần được pin theo quy ước repository. Provider lock file không khóa phiên bản module Registry; test phải chạy trên module source/ref đã được xác định.

## 3. Static analysis và policy checks

Static analysis tìm các vấn đề có thể nhận diện từ mã nguồn mà không cần triển khai resource thật.

### 3.1. Lint và kiểm tra provider conventions

TFLint có thể kiểm tra một số lỗi cấu hình, quy tắc provider và convention theo plugin. Ví dụ:

```shell
tflint --init
tflint
```

Plugin và phiên bản TFLint nên được pin trong cấu hình của repository để kết quả CI có thể tái lập. Chỉ bật rule phù hợp với provider và tiêu chuẩn của nhóm; review false positive thay vì tắt hàng loạt rule.

### 3.2. Kiểm tra bảo mật và tuân thủ

Các công cụ như Checkov hoặc Trivy có thể phân tích HCL để tìm cấu hình rủi ro, chẳng hạn:

- Storage hoặc database cho phép truy cập công khai.
- Encryption chưa được bật theo policy.
- Security group mở cổng hoặc CIDR quá rộng.
- IAM policy có quyền vượt quá nhu cầu.
- Logging, backup hoặc monitoring chưa được cấu hình.
- Secret hoặc thông tin nhạy cảm bị ghi trực tiếp vào source.

Ví dụ một bước kiểm tra có thể chạy trên thư mục cấu hình:

```shell
checkov -d .
```

Công cụ và rule set cần được lựa chọn theo cloud provider, phiên bản và tiêu chuẩn tổ chức. Một finding phải được đánh giá theo ngữ cảnh; không phải mọi cảnh báo đều là lỗi có thể sửa bằng cách thay một thuộc tính.

### 3.3. Tổ chức kết quả static analysis

Mỗi finding nên có:

- File, resource address hoặc block liên quan.
- Rule ID và mức độ nghiêm trọng.
- Mô tả rủi ro.
- Cách khắc phục hoặc lý do chấp nhận ngoại lệ.
- Người phê duyệt và thời hạn nếu có exception.

Không lưu credential trong biến CI không được bảo vệ, source code hoặc file plan công khai. Static analysis cũng có thể in ra giá trị cấu hình; cần kiểm soát log và artifact.

## 4. Kiểm thử contract của module

Module là đơn vị tái sử dụng, vì vậy cần kiểm tra contract giữa người gọi và module.

### 4.1. Kiểm tra input và validation

Giả sử module network nhận CIDR:

```hcl
variable "vpc_cidr" {
  type        = string
  description = "CIDR block của VPC"

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr phải là một CIDR hợp lệ."
  }
}
```

Có thể kiểm tra các trường hợp:

- CIDR hợp lệ được chấp nhận.
- Chuỗi sai định dạng bị từ chối.
- Giá trị rỗng hoặc null được xử lý theo contract.
- Giá trị ngoài phạm vi được phép bị từ chối.
- Default value tạo ra cấu hình hợp lệ.

Validation nên phản ánh quy tắc nghiệp vụ và giới hạn thực sự. Không viết validation quá chặt tới mức loại bỏ các cấu hình hợp lệ mà module cần hỗ trợ.

### 4.2. Kiểm tra precondition và postcondition

Precondition xác nhận điều kiện cần đúng trước khi Terraform thực hiện hành động liên quan. Postcondition xác nhận kết quả sau khi provider đọc hoặc tạo resource.

Ví dụ:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  lifecycle {
    precondition {
      condition     = var.environment != "production" || var.versioning_enabled
      error_message = "Bucket production phải bật versioning."
    }

    postcondition {
      condition     = self.bucket == var.bucket_name
      error_message = "Tên bucket trả về không khớp cấu hình."
    }
  }
}
```

Precondition và postcondition là guardrails trong cấu hình. Chúng không thay thế test độc lập: test vẫn cần chứng minh điều kiện hợp lệ được chấp nhận và điều kiện sai bị phát hiện.

### 4.3. Kiểm tra output contract

Output là giao diện mà root module hoặc module khác sử dụng. Test nên xác nhận:

- Output tồn tại và có đúng type.
- Output trỏ tới resource đúng.
- Giá trị có format phù hợp với caller.
- Sensitive output được đánh dấu khi cần.
- Thay đổi output không phá vỡ module consumer.

Ví dụ:

```hcl
output "vpc_id" {
  description = "ID của VPC được tạo"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Danh sách subnet riêng"
  value       = aws_subnet.private[*].id
}
```

Nếu đổi tên output hoặc thay type từ string sang list, đây là thay đổi contract. Cần kiểm tra mọi caller bị ảnh hưởng và ghi nhận breaking change nếu không tương thích ngược.

## 5. Native Terraform tests với terraform test

Terraform cung cấp lệnh `terraform test` để kiểm thử cấu hình bằng các file test viết bằng HCL. Terraform test được giới thiệu từ Terraform 1.6.0.

Test file thường có phần mở rộng `.tftest.hcl` và đặt ở root module hoặc thư mục `tests/`. Các khối `run` mô tả từng trường hợp kiểm thử.

### 5.1. Cấu trúc test file

Ví dụ cấu trúc repository:

```text
modules/
└── network/
    ├── main.tf
    ├── variables.tf
    ├── outputs.tf
    └── tests/
        └── network.tftest.hcl
```

Một test file đơn giản:

```hcl
run "network_uses_requested_cidr" {
  command = plan

  variables {
    vpc_cidr = "10.40.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.40.0.0/16"
    error_message = "VPC phải sử dụng CIDR do caller cung cấp."
  }
}
```

Trong ví dụ:

- `run` tạo một trường hợp kiểm thử.
- `command = plan` yêu cầu Terraform tạo plan để đánh giá cấu hình.
- `variables` truyền input cho lần chạy test.
- `assert` kiểm tra biểu thức và báo lỗi nếu điều kiện sai.

Test plan phù hợp để xác minh giá trị cấu hình và logic mà không cần tạo hạ tầng thật. Provider có thể được mock để test không cần truy cập API cloud.

### 5.2. Test nhiều trường hợp input

Một module nên được kiểm tra với nhiều tình huống đại diện:

- Input hợp lệ tối thiểu.
- Input có giá trị tùy chỉnh.
- Danh sách rỗng hoặc map rỗng nếu được hỗ trợ.
- Nhiều instance được tạo bằng `for_each`.
- Biên của các validation rule.
- Input không hợp lệ phải bị từ chối.

Mỗi run nên có tên diễn tả mục tiêu để khi CI thất bại, người review hiểu ngay contract nào bị vi phạm.

### 5.3. Kiểm thử lỗi mong đợi

Terraform test hỗ trợ `expect_failures` để xác nhận một lần chạy phải thất bại tại một đối tượng hoặc điều kiện cụ thể.

Ví dụ:

```hcl
run "rejects_invalid_cidr" {
  command = plan

  variables {
    vpc_cidr = "not-a-cidr"
  }

  expect_failures = [
    var.vpc_cidr
  ]
}
```

Cách này hữu ích để kiểm tra variable validation. Có thể dùng cho các đối tượng có thể phát sinh lỗi được Terraform test hỗ trợ, như check, precondition hoặc postcondition. Test phải chỉ rõ lỗi mong đợi để tránh việc một lỗi không liên quan khiến test bị hiểu nhầm là pass.

## 6. Mock provider để kiểm thử không tạo hạ tầng thật

Terraform 1.7.0 bổ sung khả năng mock provider trong Terraform tests. Mock provider cho phép test dùng phản hồi giả lập thay vì gọi provider thật, phù hợp với unit test cho module.

Ví dụ:

```hcl
mock_provider "aws" {
  mock_resource "aws_vpc" {
    defaults = {
      id = "vpc-00000000000000000"
    }
  }
}

run "network_plan_has_expected_cidr" {
  command = plan

  variables {
    vpc_cidr = "10.50.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.50.0.0/16"
    error_message = "CIDR của VPC phải khớp input."
  }
}
```

Mock provider có thể cung cấp giá trị mặc định cho các thuộc tính cần thiết của resource. Điều này giúp test biểu thức, module wiring và output mà không cần credential cloud hoặc tạo resource.

### 6.1. Khi nào mock provider phù hợp?

Mock provider phù hợp để kiểm tra:

- Input được truyền tới resource đúng cách.
- Locals và biểu thức tạo ra giá trị mong đợi.
- Output phản ánh đúng resource attribute.
- Module tạo đúng số lượng và địa chỉ resource theo input.
- Validation, precondition và postcondition.
- Các nhánh logic cấu hình mà không cần API cloud.

### 6.2. Giới hạn của mock provider

Mock provider không xác nhận:

- API cloud thật chấp nhận cấu hình.
- IAM credential có đủ quyền.
- Resource thực tế được tạo thành công.
- Network route, DNS, firewall hoặc service endpoint hoạt động.
- Provider behavior trong môi trường thật giống hoàn toàn phản hồi mock.
- Policy cloud hoặc dịch vụ bên ngoài không can thiệp sau apply.

Không dùng mock test làm bằng chứng duy nhất cho module có tác động lớn. Với thay đổi quan trọng, kết hợp mock test với plan và integration test trên môi trường cô lập.

## 7. Kiểm thử plan và hành động Terraform dự kiến

Plan là lớp kiểm tra quan trọng trước khi apply. Nó giúp review hành động Terraform dự kiến sau khi kết hợp HCL, state, provider refresh và dependency graph.

### 7.1. Tạo plan có thể review

```shell
terraform plan -out=tfplan
terraform show -no-color tfplan
```

Review:

- Resource nào sẽ được tạo?
- Resource nào sẽ update tại chỗ?
- Resource nào sẽ bị destroy hoặc replace?
- Có thay đổi IAM, network, firewall, encryption hoặc public access không?
- Có resource nào bị thay đổi do module upgrade hoặc provider schema không?
- Có output hoặc dependency nào thay đổi?
- Có hành động nào vượt ngoài phạm vi pull request không?

Plan có thể chứa giá trị nhạy cảm. Không đưa plan artifact vào repository hoặc log công khai. Lưu và chia sẻ trong hệ thống CI có kiểm soát quyền truy cập.

### 7.2. Phân biệt thay đổi hợp lệ và ngoài ý muốn

Không nên chỉ kiểm tra số lượng action. Một plan có một replacement vẫn có thể rủi ro hơn plan có nhiều update metadata.

Cần xem cả:

- Dấu `-/+` thể hiện replacement.
- Resource có dữ liệu hoặc phụ thuộc quan trọng.
- Thay đổi network path hoặc security boundary.
- Thay đổi state address và resource identity.
- Provider hoặc module có thể tạo side effect.
- Các resource downstream bị ảnh hưởng trong graph.

Có thể dùng policy-as-code để chặn một số hành động không được phép, ví dụ public storage hoặc replacement resource được đánh dấu critical. Policy cần hiểu plan data và được kiểm thử độc lập.

### 7.3. Lưu ý về exit code

Khi dùng `terraform plan -detailed-exitcode` trong CI:

| Exit code | Ý nghĩa |
|---|---|
| `0` | Plan thành công, không có thay đổi |
| `1` | Có lỗi khi tạo plan |
| `2` | Plan thành công và có thay đổi |

Exit code `2` không mặc nhiên là lỗi. Pipeline cần xử lý đúng theo mục tiêu job: job drift detection có thể coi `2` là tín hiệu cần review; job triển khai có thể tiếp tục tới bước approval sau khi plan được đánh giá.

## 8. Integration test trên hạ tầng cô lập

Integration test xác nhận các thành phần thật có thể phối hợp. Đây là bước cần thiết khi mock provider không thể kiểm chứng API, IAM, network hoặc hành vi dịch vụ.

Ví dụ, một module network có thể tạo:

- VPC.
- Public và private subnet.
- Route table và association.
- NAT gateway hoặc network path phù hợp.
- Security group.
- Output được module compute sử dụng.

Integration test có thể triển khai module vào một account/project test hoặc một môi trường tạm riêng biệt, sau đó kiểm tra tài nguyên và kết nối.

### 8.1. Thiết kế môi trường test

Môi trường cần có:

- Account, subscription hoặc project dành cho kiểm thử.
- Credential có quyền tối thiểu cần thiết.
- Backend/state riêng hoặc cơ chế cô lập state rõ ràng.
- Naming prefix duy nhất theo run hoặc pull request.
- Quota và giới hạn chi phí.
- Network isolation và policy phù hợp.
- Thời hạn tồn tại và cơ chế cleanup.

Không dùng workspace riêng như bằng chứng duy nhất của cách ly. Workspace vẫn có thể dùng chung account, quota, backend và phạm vi quyền API. Với test có thể gây tác động, ưu tiên account/project hoặc stack test tách biệt.

### 8.2. Chạy apply test và cleanup

Native Terraform test hỗ trợ run với `command = apply`. Trường hợp này thực sự tạo hạ tầng trong môi trường mà provider đang trỏ tới.

Ví dụ:

```hcl
run "creates_test_network" {
  command = apply

  variables {
    vpc_cidr = "10.60.0.0/16"
    name     = "terraform-test-network"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.60.0.0/16"
    error_message = "VPC được tạo phải có CIDR mong đợi."
  }
}
```

Terraform test quản lý vòng đời tài nguyên được tạo bởi test và cố gắng destroy chúng khi hoàn tất. Nếu cleanup thất bại, tài nguyên có thể còn tồn tại và phát sinh chi phí. Vì vậy:

- Chỉ chạy apply test trong môi trường cô lập.
- Không trỏ test vào production backend hoặc production account.
- Đặt naming convention và tag nhận diện test.
- Kiểm tra kết quả cleanup sau khi chạy.
- Có quy trình tìm và dọn resource mồ côi nếu test bị gián đoạn.
- Không giả định mọi thao tác bên ngoài test đều được Terraform test tự dọn.

### 8.3. Kiểm tra tương tác giữa các module

Ví dụ một module compute nhận subnet IDs từ module network. Integration test cần xác nhận:

- Subnet IDs được truyền đúng.
- Instance hoặc service gắn vào đúng subnet.
- Security group cho phép luồng cần thiết.
- DNS và route hoạt động.
- Output từ module network tương thích với input module compute.
- Xóa stack test không để lại dependency hoặc resource mồ côi.

Test nên xác minh behavior có ý nghĩa với người sử dụng hạ tầng thay vì chỉ xác nhận resource tồn tại.

## 9. Acceptance test và kiểm tra sau triển khai

Acceptance test kiểm tra hạ tầng đã triển khai có đáp ứng tiêu chí vận hành hay không.

Ví dụ với một service nội bộ:

- DNS resolve về endpoint dự kiến.
- TLS certificate hợp lệ.
- Endpoint health check trả về trạng thái mong đợi.
- Workload kết nối được tới database.
- Security group hoặc firewall chỉ cho phép luồng cần thiết.
- Logging và monitoring gửi dữ liệu.
- Backup policy và retention được áp dụng.
- IAM role có đúng quyền cần thiết và không có quyền dư.

Acceptance test có thể được thực hiện bằng test script của hệ thống ứng dụng, health check, API probe hoặc công cụ chuyên dụng. Kết quả phải liên kết với commit, plan và deployment run để truy nguyên khi thất bại.

Không nên coi một HTTP 200 đơn lẻ là bằng chứng đầy đủ cho cả stack. Xác định rõ tiêu chí, timeout, retry và cách phân biệt lỗi ứng dụng với lỗi hạ tầng.

## 10. Kiểm thử thay đổi có thể phá vỡ state hoặc resource lifecycle

Một số thay đổi có thể hợp lệ về HCL nhưng nguy hiểm với tài nguyên hiện hữu.

Các trường hợp cần test kỹ:

- Đổi resource name hoặc module path làm thay đổi Terraform address.
- Đổi `count` sang `for_each` hoặc đổi instance key.
- Thay immutable argument khiến resource bị replace.
- Thay backend hoặc workspace mapping.
- Nâng provider làm thay đổi schema/behavior.
- Nâng module làm đổi resource graph.
- Thay encryption key, database storage hoặc network identity.

Với các trường hợp này, cần kiểm tra migration plan, moved block/state operation và dependency trước khi apply. Test trong môi trường đại diện để xác nhận resource được giữ lại hoặc thay thế đúng dự kiến.

Nếu resource chứa dữ liệu, kiểm tra backup/restore và khả năng khôi phục trước khi thực hiện test có destroy hoặc replacement.

## 11. Tổ chức test trong CI/CD

Một pipeline có thể chia thành các stage:

```mermaid
flowchart TD
    A["Pull request"]
    B["Format và validate"]
    C["Static analysis và security scan"]
    D["Module tests với mock provider"]
    E["Plan và policy review"]
    F["Approval"]
    G["Integration test trên môi trường cô lập"]
    H["Acceptance checks"]
    I["Phát hành hoặc triển khai"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Không phải repository nào cũng cần chạy integration test trên mọi pull request. Có thể chạy static và mock tests thường xuyên, còn integration/acceptance test chạy theo nhãn thay đổi, lịch hoặc trước khi phát hành module.

### 11.1. Ví dụ chuỗi lệnh kiểm tra cơ bản

```shell
terraform fmt -check -recursive
terraform init -backend=false -lockfile=readonly
terraform validate
tflint
terraform test
```

Các công cụ ngoài như TFLint phải được cài và cấu hình riêng trong runner. Nếu dùng security scanner, thêm stage phù hợp và pin phiên bản tool/rule set.

Plan và integration test cần môi trường, credential và backend riêng; không nên chạy chúng bằng credential có quyền production rộng trong stage kiểm tra source code.

### 11.2. Chia pipeline theo loại thay đổi

| Loại thay đổi | Kiểm tra tối thiểu | Kiểm tra bổ sung |
|---|---|---|
| Chỉ sửa tài liệu/comment | Markdown/source diff | Không cần apply test |
| Sửa locals hoặc expression | fmt, validate, module tests | Plan nếu ảnh hưởng resource |
| Sửa input/output contract | fmt, validate, positive/negative tests | Test caller/consumer |
| Sửa provider/module version | init với lock file, validate, test, plan | Integration test nếu behavior thay đổi |
| Sửa IAM/network/storage/database | static/security scan, test, plan review | Integration và acceptance test |
| Sửa state/backend/address | validate, migration review, plan | Test migration trong state/môi trường riêng |

### 11.3. Quản lý concurrency và state

Nếu nhiều job cùng thao tác một backend hoặc workspace, cần tránh các job ghi state đồng thời. Terraform state locking chỉ có hiệu lực theo khả năng backend và không thay thế cách ly môi trường.

Quy tắc vận hành:

- Dùng state/backend riêng cho test stack.
- Tránh hai apply test cùng dùng một workspace.
- Đặt lock timeout phù hợp nếu backend hỗ trợ.
- Không dùng state production cho unit hoặc integration test.
- Dọn state và resource test theo cùng một run hoặc quy trình có thể truy nguyên.
- Không chạy apply song song vào cùng một resource scope.

## 12. Đo chất lượng kiểm thử và xử lý lỗi

Số lượng test không phản ánh đầy đủ chất lượng. Cần đánh giá test có bao phủ các rủi ro quan trọng và phát hiện lỗi trước khi triển khai hay không.

Một số chỉ số có ích:

- Tỷ lệ module quan trọng có test.
- Số input validation được kiểm tra cả trường hợp đúng và sai.
- Số resource có plan assertions hoặc policy checks.
- Tỷ lệ integration test cleanup thành công.
- Số lần test phát hiện lỗi trước apply.
- Thời gian chạy pipeline theo từng tầng.
- Tỷ lệ false positive của static/security scanner.
- Số drift hoặc incident xuất hiện sau khi phát hành.

Khi test thất bại, phân loại trước khi sửa:

1. **Lỗi cấu hình:** HCL, type, reference hoặc provider requirement sai.
2. **Lỗi contract:** input/output hoặc validation không đúng mong đợi.
3. **Lỗi plan:** hành động resource không phù hợp hoặc có replacement ngoài dự kiến.
4. **Lỗi môi trường:** credential, quota, API limit, network hoặc dependency bên ngoài.
5. **Lỗi test:** mock không phản ánh provider behavior, assertion sai hoặc cleanup không đầy đủ.

Không bỏ qua test chỉ vì lần chạy trước thất bại do môi trường. Ghi nhận nguyên nhân, bằng chứng và cách chạy lại có kiểm soát.

## 13. Lỗi thường gặp khi thiết kế chiến lược test

| Hiện tượng | Nguyên nhân | Cách cải thiện |
|---|---|---|
| Validate pass nhưng apply thất bại | Validate không gọi API cloud để xác nhận quyền hoặc runtime behavior | Thêm plan và integration test phù hợp |
| Unit test cần credential cloud | Test đang dùng provider thật | Dùng mock provider cho logic module |
| Mock test pass nhưng resource thật lỗi | Mock không mô phỏng đầy đủ API/provider | Bổ sung integration test trong môi trường cô lập |
| Plan có replacement nhưng CI vẫn pass | Chỉ kiểm tra exit code hoặc validate | Review plan action và áp dụng policy gate |
| Integration test để lại resource | Cleanup lỗi hoặc test bị ngắt | Kiểm tra cleanup, tag resource và quy trình dọn mồ côi |
| Nhiều test xung đột state | Dùng chung backend/workspace | Cô lập state và điều phối concurrency |
| Scanner có quá nhiều cảnh báo | Rule không phù hợp hoặc thiếu phân loại severity | Tinh chỉnh rule có review và quản lý exception |
| Test chỉ kiểm tra resource tồn tại | Assertion chưa xác minh behavior | Kiểm tra output, kết nối, policy và health |
| Module thay đổi làm caller lỗi | Không test consumer contract | Thêm test cho module caller và output |
| Apply test gây chi phí ngoài dự kiến | Dùng account hoặc resource đắt tiền | Giới hạn scope, quota, TTL và cleanup |

## 14. Quy trình xây dựng chiến lược kiểm thử

Có thể triển khai theo trình tự:

1. **Liệt kê module và resource quan trọng:** phân loại theo môi trường, owner, dữ liệu và mức ảnh hưởng.
2. **Xác định contract:** ghi input, output, validation, invariant và các hành vi cần bảo đảm.
3. **Chọn tầng test:** quyết định phần nào cần static, mock, plan, integration hoặc acceptance test.
4. **Tạo test fixtures:** chuẩn bị input đại diện, input biên và trường hợp thất bại.
5. **Viết module tests:** dùng `terraform test` và mock provider cho logic có thể kiểm tra không cần cloud.
6. **Thiết lập static/security checks:** pin tool, rule set và cách xử lý exception.
7. **Tạo plan gate:** lưu plan an toàn, phân loại update/replacement/delete và review policy.
8. **Tạo môi trường integration riêng:** account/project, backend, credential, naming và cleanup.
9. **Viết acceptance checks:** xác minh behavior dịch vụ, network, IAM, logging và backup.
10. **Tích hợp CI/CD:** đặt stage và approval theo mức rủi ro.
11. **Theo dõi chất lượng:** đo lỗi phát hiện trước apply, thời gian chạy và cleanup.
12. **Cập nhật test theo thay đổi:** khi module contract, provider hoặc service behavior thay đổi.

## Checklist

- [ ] Đã phân loại module/resource theo mức rủi ro và môi trường.
- [ ] Đã xác định input, output và invariant của module.
- [ ] `terraform fmt -check -recursive` chạy trong CI.
- [ ] `terraform init -backend=false -lockfile=readonly` dùng dependency đã khóa.
- [ ] `terraform validate` chạy thành công.
- [ ] Static analysis và security scan có rule set được quản lý.
- [ ] Module tests kiểm tra cả input hợp lệ và không hợp lệ.
- [ ] Mock provider được dùng cho các test không cần API cloud.
- [ ] Test có assertion rõ và lỗi mong đợi được khai báo cụ thể.
- [ ] Plan được review theo resource action và dependency.
- [ ] Replacement, delete và thay đổi security boundary có approval phù hợp.
- [ ] Integration test dùng account/project và state cô lập.
- [ ] Apply test có cơ chế cleanup và kiểm tra resource mồ côi.
- [ ] Acceptance test xác minh behavior có ý nghĩa với người sử dụng.
- [ ] CI quản lý concurrency, credential, plan và state an toàn.
- [ ] Kết quả test liên kết được với commit và deployment run.
- [ ] Test được cập nhật khi provider, module contract hoặc lifecycle thay đổi.

## Tài liệu tham khảo

- [Terraform CLI: test](https://developer.hashicorp.com/terraform/cli/commands/test)
- [Terraform Language: Tests](https://developer.hashicorp.com/terraform/language/tests)
- [Terraform Language: Mock Providers](https://developer.hashicorp.com/terraform/language/tests/mocking)
- [Terraform CLI: validate](https://developer.hashicorp.com/terraform/cli/commands/validate)
- [Terraform CLI: fmt](https://developer.hashicorp.com/terraform/cli/commands/fmt)
- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [TFLint documentation](https://github.com/terraform-linters/tflint)
- [Checkov documentation](https://www.checkov.io/)
