# Phân tầng kiểm tra từ cấu hình đến hành vi hạ tầng

Một cấu hình Infrastructure as Code (IaC) có thể hợp lệ về cú pháp nhưng vẫn tạo ra hạ tầng sai yêu cầu, thiếu quyền, mở cổng mạng không an toàn hoặc không phục vụ được ứng dụng. Vì vậy, kiểm thử IaC cần bao phủ nhiều lớp: từ kiểm tra mã và giao diện module, đánh giá kế hoạch thay đổi, kiểm tra chính sách, đến xác minh tài nguyên thực tế và hành vi dịch vụ sau triển khai.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, IaC mô tả trạng thái hạ tầng mong muốn, quản lý phụ thuộc, state và sai lệch cấu hình để có thể tái tạo môi trường nhất quán. Một chiến lược kiểm thử tốt cung cấp bằng chứng ở từng lớp, giúp phát hiện lỗi sớm, giảm chi phí sửa lỗi và kiểm soát rủi ro trước khi thay đổi đến production.

## Vì sao cần phân tầng kiểm thử?

Không có một lệnh kiểm tra duy nhất chứng minh toàn bộ hạ tầng sẽ hoạt động đúng. Mỗi loại kiểm tra trả lời một nhóm câu hỏi khác nhau:

- Cấu hình có đúng cú pháp và đúng kiểu dữ liệu không?
- Module có đáp ứng hợp đồng input/output và quy tắc thiết kế không?
- Plan có tạo, sửa, thay thế hoặc xóa đúng tài nguyên không?
- Các thay đổi có vi phạm chính sách bảo mật hoặc quản trị không?
- Provider và API của nền tảng có tạo được tài nguyên đúng như mong muốn không?
- Các tài nguyên có kết nối và phối hợp được với nhau không?
- Ứng dụng có thực sự hoạt động sau khi hạ tầng được cấp phát không?

Các lớp kiểm tra khác nhau về tốc độ, chi phí, độ tin cậy và phạm vi phát hiện. Kiểm tra tĩnh thường nhanh và rẻ, phù hợp chạy trên mọi pull request. Kiểm thử tích hợp hoặc end-to-end cần tài khoản, quyền và tài nguyên thật nên tốn thời gian, chi phí và công sức dọn dẹp. Phân tầng giúp chạy nhiều kiểm tra nhanh thường xuyên và dành kiểm tra tốn kém cho các thay đổi phù hợp.

## Mô hình các tầng kiểm thử

Có thể tổ chức kiểm thử IaC thành sáu tầng chính:

| Tầng | Đối tượng kiểm tra | Câu hỏi chính | Ví dụ công cụ/cách làm |
| --- | --- | --- | --- |
| 1. Kiểm tra tĩnh | Cú pháp, định dạng, kiểu và cấu trúc cấu hình | Mã có hợp lệ và nhất quán không? | `terraform fmt`, `terraform validate`, TFLint |
| 2. Kiểm thử đơn vị/module | Input, output, biểu thức, quy tắc của module | Module có thực hiện đúng hợp đồng không? | `terraform test` với mock provider, test biểu thức |
| 3. Kiểm tra plan và policy | Kế hoạch thay đổi, thuộc tính trước/sau và quy tắc tổ chức | Thay đổi dự kiến có an toàn và được phép không? | Saved plan, JSON plan, OPA/Conftest, Sentinel |
| 4. Kiểm thử tích hợp | Tương tác giữa các resource và dịch vụ thật | Các thành phần có được tạo và kết nối đúng không? | Terraform test/apply trên môi trường thử nghiệm, Terratest |
| 5. Kiểm thử hành vi/end-to-end | Hành vi dịch vụ hoặc ứng dụng sử dụng hạ tầng | Người dùng hoặc workload có thực hiện được tác vụ không? | Smoke test, API test, health check, synthetic test |
| 6. Kiểm tra vận hành liên tục | Drift, tình trạng và độ tin cậy sau triển khai | Hạ tầng có tiếp tục ở trạng thái mong muốn không? | Scheduled plan, drift detection, monitoring và alert |

Các tầng có thể chạy trong cùng pipeline hoặc ở những giai đoạn khác nhau. Không phải thay đổi nào cũng cần chạy toàn bộ bộ kiểm thử end-to-end, nhưng mọi thay đổi cần có kiểm tra tương xứng với phạm vi và rủi ro của nó.

## Tầng 1: kiểm tra tĩnh cấu hình

Kiểm tra tĩnh không cần tạo tài nguyên thật. Đây là lớp đầu tiên nên chạy sau khi thay đổi mã.

### Định dạng mã

Với Terraform, `terraform fmt -check -recursive` kiểm tra định dạng các file HCL mà không tự sửa chúng:

```bash
terraform fmt -check -recursive
```

Nếu muốn chuẩn hóa định dạng ở môi trường phát triển, có thể chạy `terraform fmt -recursive` trước khi commit. Pipeline thường dùng chế độ `-check` để phát hiện file chưa được định dạng và yêu cầu người viết cập nhật mã.

### Khởi tạo và xác thực cấu hình

```bash
terraform init -backend=false
terraform validate
```

`terraform init` tải provider/module cần thiết và chuẩn bị thư mục làm việc. Trong kiểm tra tĩnh độc lập với state từ xa, `-backend=false` giúp tránh khởi tạo backend thực tế. `terraform validate` kiểm tra cú pháp và tính nhất quán nội bộ của cấu hình sau khi các provider/module cần thiết đã được cài đặt.

Validate không chứng minh quyền truy cập cloud hợp lệ, tài nguyên có thể được tạo, quota còn đủ hoặc ứng dụng hoạt động. Những điều đó cần kiểm tra ở tầng sau.

### Lint và phân tích cấu hình

TFLint có thể phát hiện một số lỗi và cảnh báo theo quy tắc Terraform hoặc provider, ví dụ thuộc tính không phù hợp, cấu hình có khả năng gây lỗi và quy ước đặt tên. Các công cụ phân tích bảo mật như Checkov hoặc Trivy có thể kiểm tra cấu hình để tìm những mẫu rủi ro như storage public, mã hóa chưa bật hoặc quyền quá rộng.

Ví dụ lệnh tổng quát:

```bash
tflint --init
tflint
```

```bash
checkov -d . --framework terraform
```

Quy tắc của linter và scanner cần được cấu hình phù hợp với nền tảng, phiên bản provider và chính sách của tổ chức. Cảnh báo cần được phân loại, xử lý hoặc miễn trừ có lý do và thời hạn; không nên tắt toàn bộ rule chỉ để pipeline xanh.

## Tầng 2: kiểm thử đơn vị và module

Module IaC có thể được xem như một thành phần phần mềm với hợp đồng đầu vào, đầu ra và các điều kiện cần duy trì. Kiểm thử module tập trung xác nhận hợp đồng đó mà không nhất thiết phải cấp phát tài nguyên thật.

Ví dụ module mạng có thể nhận:

- `vpc_cidr`: dải địa chỉ của VPC.
- `private_subnet_cidrs`: danh sách CIDR subnet riêng.
- `enable_flow_logs`: có bật flow logs hay không.

Và xuất:

- `vpc_id`: ID của VPC.
- `private_subnet_ids`: danh sách subnet được tạo.

Những điều nên kiểm tra:

- Input bắt buộc, kiểu dữ liệu, giá trị mặc định và validation.
- Tổ hợp input hợp lệ và không hợp lệ.
- Số lượng resource hoặc cấu trúc instance theo input.
- Output có tham chiếu đúng resource và giữ đúng kiểu dữ liệu không.
- Quy tắc bảo mật quan trọng có được thể hiện trong cấu hình không.
- Module có tạo dependency đúng và tránh phụ thuộc vòng không.

### Ví dụ validation cho input

```hcl
variable "vpc_cidr" {
  type        = string
  description = "CIDR block for the VPC"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR block."
  }
}

variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment must be development, staging, or production."
  }
}
```

Validation giúp chặn đầu vào không hợp lệ ngay khi Terraform đánh giá cấu hình. Có thể bổ sung test cho cả trường hợp hợp lệ và trường hợp mong đợi báo lỗi.

### Dùng `terraform test`

Terraform có framework kiểm thử native qua các file `.tftest.hcl`. Một test file có thể chứa `run` block, đặt biến đầu vào, chọn command `plan` hoặc `apply`, rồi dùng `assert` để kiểm tra kết quả.

Ví dụ cấu hình module:

```hcl
variable "environment" {
  type = string
}

resource "terraform_data" "metadata" {
  input = {
    environment = var.environment
  }
}

output "environment" {
  value = terraform_data.metadata.output.environment
}
```

Test file `module.tftest.hcl`:

```hcl
run "accepts_staging_environment" {
  command = plan

  variables {
    environment = "staging"
  }

  assert {
    condition     = output.environment == "staging"
    error_message = "The module must expose the requested environment."
  }
}
```

Chạy:

```bash
terraform test
```

Đây là ví dụ nhỏ minh họa cách kiểm tra input/output. Trong test thực tế, cần xác định rõ resource nào được mock và resource nào sẽ gọi API thật. Terraform hỗ trợ `mock_provider` trong các phiên bản mới; cần khóa và xác minh phiên bản Terraform trước khi sử dụng. Test dùng mock có thể kiểm tra logic cấu hình nhưng không chứng minh API cloud thực sự tạo được tài nguyên.

### Phân biệt unit test với kiểm thử có provider thật

Một test `command = plan` có thể xác nhận biểu thức và output dự kiến mà không thực hiện apply. Test `command = apply` có thể tạo tài nguyên thật nếu provider không được mock. Vì vậy, trước khi chạy `terraform test`, phải hiểu test file đang dùng provider thật hay mock, workspace/backend nào được chọn và resource nào có thể phát sinh chi phí.

Mock provider hữu ích cho test nhanh và lặp lại, nhưng dữ liệu trả về có thể là giá trị giả. Dùng mock để kiểm tra cấu trúc, điều kiện và hợp đồng module; dùng kiểm thử tích hợp để xác minh hành vi thực của provider và API.

## Tầng 3: kiểm tra plan và chính sách

Một cấu hình hợp lệ vẫn có thể tạo ra kế hoạch thay đổi nguy hiểm. Plan review là lớp quan trọng trước khi apply.

### Tạo saved plan

```bash
terraform plan -out=tfplan
terraform show tfplan
```

Reviewer cần kiểm tra:

- Tài nguyên nào được tạo, cập nhật, thay thế hoặc xóa?
- Có thao tác replacement hoặc destroy nào ngoài mục tiêu không?
- Giá trị nào chưa biết cho đến apply?
- Có thay đổi network, IAM, encryption, public access hoặc retention không?
- Có tài nguyên dữ liệu cần backup hoặc migration không?
- Plan có được tạo từ đúng commit, workspace, backend, provider version và biến đầu vào không?

Saved plan gắn với trạng thái và đầu vào tại thời điểm tạo. Nếu state hoặc cấu hình thay đổi, plan có thể không còn áp dụng được. Pipeline nên áp dụng đúng saved plan đã review; nếu cần tạo lại plan, cần review lại hiện vật mới.

### Kiểm tra plan JSON

Có thể chuyển saved plan thành JSON để policy engine hoặc script kiểm tra tự động:

```bash
terraform show -json tfplan > tfplan.json
```

Một policy có thể từ chối:

- Tạo storage có public access ngoài danh sách cho phép.
- Tạo tài nguyên production ở region không được phê duyệt.
- Mở ingress từ `0.0.0.0/0` cho cổng quản trị.
- Xóa database hoặc storage có dữ liệu mà không có approval bổ sung.
- Tạo IAM policy với quyền wildcard quá rộng.
- Tắt encryption, logging hoặc backup bắt buộc.

Ví dụ kiểm tra logic ở mức khái niệm:

```text
Đọc resource_changes từ plan JSON
Với mỗi resource:
    Xác định loại tài nguyên và hành động
    Đọc thuộc tính after và before
    Nếu storage public ngoài ngoại lệ:
        Từ chối plan
    Nếu database bị destroy:
        Yêu cầu phê duyệt dữ liệu
    Nếu ingress mở cổng quản trị ra Internet:
        Từ chối plan
Trả báo cáo policy và các địa chỉ resource vi phạm
```

OPA/Conftest hoặc Sentinel có thể thực thi các chính sách này tùy kiến trúc công cụ. Cần kiểm tra cả giá trị đã biết và `after_unknown`, vì một thuộc tính chưa biết có thể khiến policy không đủ bằng chứng để cho phép thay đổi.

Plan JSON có thể chứa giá trị nhạy cảm. Cần bảo vệ file plan, JSON plan và log bằng quyền truy cập phù hợp, mã hóa khi lưu, giới hạn thời gian tồn tại và tránh đưa chúng lên artifact công khai.

## Tầng 4: kiểm thử tích hợp với hạ tầng thật

Kiểm thử tích hợp xác minh nhiều resource và dịch vụ có thể phối hợp trong môi trường thực. Khác với mock, tầng này sử dụng provider/API thật và thường tạo tài nguyên tạm thời.

Các tình huống nên kiểm tra:

- Tạo VPC, subnet, route và security group trong đúng thứ tự.
- Tạo IAM role và xác minh workload có đúng quyền cần thiết.
- Tạo database, kiểm tra endpoint và kết nối từ subnet ứng dụng.
- Tạo load balancer, đăng ký target và xác nhận health check.
- Tạo storage với encryption, versioning và lifecycle policy theo yêu cầu.
- Xóa môi trường thử nghiệm và xác nhận tài nguyên tạm đã được dọn dẹp.

Nên dùng tài khoản, subscription hoặc project thử nghiệm với quyền giới hạn. Tên tài nguyên cần có định danh duy nhất cho mỗi lần chạy để tránh xung đột giữa các test. Mỗi test phải có timeout, xử lý lỗi và bước cleanup đáng tin cậy.

### Ví dụ kiểm thử với Terratest

Terratest là thư viện Go thường dùng để kiểm thử hạ tầng bằng cách chạy Terraform, đọc output và xác minh tài nguyên thực tế qua SDK/API hoặc lệnh hệ thống.

Ví dụ khái quát:

```go
func TestNetworkModule(t *testing.T) {
    t.Parallel()

    options := &terraform.Options{
        TerraformDir: "../examples/network",
        Vars: map[string]interface{}{
            "environment": "test",
        },
    }

    defer terraform.Destroy(t, options)

    terraform.InitAndApply(t, options)

    vpcID := terraform.Output(t, options, "vpc_id")
    require.NotEmpty(t, vpcID)

    // Bổ sung truy vấn API để xác nhận VPC tồn tại
    // và các thuộc tính mạng đúng yêu cầu.
}
```

Đây là ví dụ minh họa cấu trúc test, cần bổ sung import package, thiết lập xác thực, region, tên tài nguyên duy nhất và assertion thực tế trước khi chạy. `defer terraform.Destroy` hỗ trợ cleanup khi test kết thúc bình thường; vẫn cần cơ chế phát hiện và dọn tài nguyên còn sót nếu runner bị hủy đột ngột hoặc destroy thất bại.

Không chạy integration test trên production state. Tạo state hoặc workspace thử nghiệm riêng, giới hạn quyền, kiểm soát quota và đặt ngân sách cho tài nguyên được tạo.

## Tầng 5: kiểm thử hành vi và end-to-end

Tài nguyên được tạo thành công chưa chứng minh hệ thống có thể phục vụ người dùng. Kiểm thử hành vi xác nhận các đường đi thực tế qua nhiều lớp mạng, danh tính, lưu trữ và ứng dụng.

Ví dụ sau khi triển khai một API:

- DNS phân giải tên dịch vụ đến endpoint mong muốn.
- TLS certificate hợp lệ và hostname khớp.
- Client kết nối được qua load balancer hoặc ingress.
- Health endpoint trả trạng thái sẵn sàng.
- Ứng dụng truy cập được database bằng danh tính và quyền đã cấp.
- Ứng dụng ghi/đọc được dữ liệu kiểm thử theo hợp đồng.
- Logging và metric được gửi đến hệ thống quan sát.
- Luồng truy cập không được phép bị từ chối đúng như chính sách.

Một smoke test có thể gửi request đến endpoint và xác nhận mã trạng thái, response schema hoặc một phép kiểm tra nghiệp vụ nhỏ. Test nên dùng dữ liệu không nhạy cảm, có thể xóa và không làm thay đổi dữ liệu production ngoài ý muốn.

### Kiểm thử cả đường thành công và đường bị từ chối

Kiểm thử hạ tầng không chỉ xác nhận quyền truy cập hợp lệ. Cũng cần xác nhận các ranh giới bảo mật hoạt động:

- Workload được phép đọc bucket đúng phạm vi.
- Workload không được phép đọc bucket ngoài phạm vi.
- Port cần thiết được mở từ nguồn hợp lệ.
- Port quản trị không được mở từ Internet nếu chính sách cấm.
- Danh tính không được cấp quyền quản trị rộng hơn nhu cầu.
- Endpoint private không thể truy cập từ mạng không được phép.

Negative test giúp phát hiện policy bị cấu hình quá rộng mà positive test không nhìn thấy.

## Tầng 6: kiểm tra sau triển khai và drift liên tục

Kiểm thử không kết thúc ngay khi apply thành công. Tài nguyên có thể bị thay đổi thủ công, một controller khác có thể điều chỉnh thuộc tính hoặc một dịch vụ bên ngoài có thể ngừng hoạt động.

Các hoạt động liên tục gồm:

- Chạy plan định kỳ để phát hiện khác biệt giữa mã, state và trạng thái thực tế.
- Theo dõi trạng thái tài nguyên, health check và kết nối dịch vụ.
- Thu thập metric, log và cảnh báo về lỗi hoặc thay đổi bất thường.
- Kiểm tra backup và thực hiện restore test theo lịch.
- Xác minh certificate, quyền, DNS và endpoint trước khi hết hạn hoặc bị thu hồi.
- Ghi nhận thay đổi ngoài băng và xác định nguồn sở hữu cấu hình.

Terraform plan có thể giúp phát hiện drift trong phạm vi state và provider đọc được. Nó không phát hiện mọi vấn đề hành vi ứng dụng, mọi thay đổi trong hệ thống ngoài phạm vi hoặc mọi thuộc tính mà provider không theo dõi. Cần kết hợp IaC drift detection với monitoring và kiểm thử dịch vụ.

## Thiết kế bộ test theo rủi ro

Không phải mọi module đều cần cùng mức độ kiểm thử. Hãy tăng cường test cho các thành phần có ảnh hưởng lớn:

| Loại thay đổi | Kiểm tra tối thiểu nên có | Kiểm tra tăng cường khi rủi ro cao |
| --- | --- | --- |
| Đổi tên biến hoặc output | fmt, validate, unit/module test | Test tương thích consumer của module |
| Thêm resource stateless | Static, plan và policy | Integration test tạo/xóa trong môi trường thử nghiệm |
| Thay đổi mạng dùng chung | Static, plan, policy, dependency review | Connectivity test, staged rollout và xác nhận owner |
| Thay đổi IAM | Static, plan, security policy | Positive/negative access test và review bảo mật |
| Thay đổi database/storage | Static, plan, policy và backup check | Restore test, migration test, data integrity test |
| Thay đổi module/provider version | Validate, unit và plan của consumer | Integration test trên các môi trường đại diện |
| Thay đổi endpoint/DNS | Plan và kiểm tra cấu hình DNS | DNS resolution, TLS, traffic cutover và rollback test |

Một nguyên tắc hữu ích là kiểm thử gần nơi lỗi có thể được phát hiện nhất. Lỗi cú pháp nên bị chặn ở static check; lỗi hợp đồng module ở unit test; vi phạm chính sách ở plan policy; lỗi API hoặc dependency ở integration test; lỗi luồng người dùng ở end-to-end test.

## Tổ chức pipeline CI/CD cho kiểm thử IaC

Một pipeline có thể phân tầng theo thứ tự sau:

```mermaid
flowchart TD
    A[Pull request] --> B[Format và static analysis]
    B --> C[Init và validate]
    C --> D[Unit/module tests]
    D --> E[Plan và policy checks]
    E --> F{Đạt kiểm tra và approval?}
    F -- Không --> G[Trả lỗi và yêu cầu sửa]
    F -- Có --> H[Apply vào môi trường phù hợp]
    H --> I[Integration tests]
    I --> J[End-to-end và smoke tests]
    J --> K{Hành vi đạt yêu cầu?}
    K -- Không --> L[Rollback hoặc phục hồi theo runbook]
    K -- Có --> M[Theo dõi và drift detection]
```

Một cách phân chia thực tế:

1. **Mỗi pull request:** format, validate, lint, scan bảo mật, unit/module test và plan.
2. **Trước apply production:** policy check, review plan cụ thể và approval theo mức rủi ro.
3. **Sau apply ở staging hoặc môi trường thử nghiệm:** integration test, connectivity test và smoke test.
4. **Sau phát hành production:** health check, metric/log, synthetic test và theo dõi drift.

Có thể chạy integration test trên mọi pull request nếu môi trường và chi phí cho phép. Nếu không, chọn các thay đổi ảnh hưởng resource/provider quan trọng để chạy test thật, hoặc chạy trên lịch và trước release. Không để kiểm thử tốn kém trở thành lý do bỏ qua kiểm tra tĩnh nhanh.

## Quản lý state, bí mật và môi trường kiểm thử

Test IaC thường cần quyền tạo tài nguyên và đọc state. Đây là khu vực cần kiểm soát chặt:

- Dùng backend/state riêng cho test; không dùng chung state production.
- Bật locking nếu backend hỗ trợ và tránh nhiều test cùng ghi một state.
- Cấp quyền tối thiểu theo resource và môi trường cần kiểm thử.
- Dùng workload identity hoặc credential ngắn hạn thay cho access key dài hạn khi có thể.
- Không commit secret, private key hoặc file `.tfstate` vào Git.
- Bảo vệ saved plan, JSON plan, log và test output vì chúng có thể chứa dữ liệu nhạy cảm.
- Dùng dữ liệu giả hoặc đã ẩn danh; không sao chép dữ liệu production tùy tiện.
- Đặt tag/label nhận diện tài nguyên test và có cơ chế dọn tài nguyên sót.
- Thiết lập quota, timeout và ngân sách để test không tạo chi phí ngoài dự kiến.

Nếu test thất bại trước cleanup, cần có cách truy tìm tài nguyên theo run ID hoặc tag. Không dựa hoàn toàn vào `defer` hoặc hook cuối pipeline vì runner có thể bị terminate, mất kết nối hoặc hết thời gian thực thi.

## Đánh giá kết quả kiểm thử

Một báo cáo test hữu ích nên cho biết:

- Commit, module, phiên bản Terraform và provider đã kiểm tra.
- Môi trường, account/project, region và state được sử dụng.
- Các tầng test đã chạy và tầng nào được bỏ qua.
- Kết quả pass/fail cùng lỗi và địa chỉ resource liên quan.
- Plan artifact và policy decision có thể truy vết.
- Resource test đã tạo và kết quả cleanup.
- Các ngoại lệ hoặc rủi ro còn tồn tại, owner và thời hạn xử lý.

Không nên chỉ báo “pipeline xanh”. Reviewer cần biết test nào thực sự chạy, test nào dùng mock, test nào gọi API thật và phần nào chưa được xác minh. Một unit test dùng mock pass không thay thế bằng chứng từ integration test.

## Những lỗi thường gặp

- **Coi `terraform validate` là đủ.** Validate kiểm tra cấu trúc cấu hình, không xác nhận API hoặc hành vi ứng dụng.
- **Chỉ test đường thành công.** Negative test giúp phát hiện quyền quá rộng và ranh giới mạng bị mở sai.
- **Dùng mock rồi kết luận provider hoạt động.** Mock không kiểm tra hành vi API thật.
- **Chạy integration test trên production.** Có thể tạo chi phí, thay đổi dữ liệu hoặc gây gián đoạn.
- **Không cleanup tài nguyên test.** Runner bị dừng có thể để lại tài nguyên tính phí.
- **Không kiểm tra plan.** Cấu hình hợp lệ vẫn có thể xóa hoặc thay thế tài nguyên quan trọng.
- **Không gắn approval với saved plan.** Plan có thể thay đổi sau khi state hoặc đầu vào thay đổi.
- **Bỏ qua drift sau triển khai.** Hạ tầng có thể thay đổi ngoài IaC sau khi pipeline hoàn tất.
- **Lưu plan/state/log không an toàn.** Các hiện vật kiểm thử có thể chứa thông tin nhạy cảm.
- **Không kiểm tra cleanup failure.** Báo cáo pass nhưng tài nguyên tạm vẫn tồn tại có thể làm phát sinh chi phí và rủi ro.

## Bài tập tự kiểm tra

Một module Terraform tạo VPC, subnet riêng, security group, IAM role và database. Hãy đề xuất bộ kiểm thử theo tầng trước khi module được dùng ở production:

1. Những lệnh static check nào nên chạy ở mọi pull request?
2. Input/output và validation nào cần được kiểm thử bằng mock provider?
3. Những hành động nào trong plan cần policy hoặc approval tăng cường?
4. Integration test nào cần tạo tài nguyên thật để xác minh mạng, quyền và database?
5. Smoke test nào chứng minh ứng dụng có thể kết nối database qua endpoint dự kiến?
6. Negative test nào chứng minh workload không có quyền vượt phạm vi?
7. Làm thế nào cô lập state, credential, dữ liệu và cleanup cho môi trường test?
8. Sau khi apply production, những metric, log và drift check nào cần tiếp tục theo dõi?

Gợi ý: bắt đầu với fmt, init, validate, lint và scan bảo mật; dùng `terraform test` với mock để xác minh hợp đồng module; kiểm tra saved plan và policy trước approval; sau đó tạo một môi trường thử nghiệm riêng để kiểm tra VPC, route, IAM và kết nối database. Chạy cả positive/negative access test, xác nhận cleanup và bảo vệ artifact. Khi triển khai production, tiếp tục theo dõi health, log, metric và drift.

Một chiến lược kiểm thử IaC hiệu quả kết hợp **kiểm tra tĩnh, kiểm thử module, đánh giá plan/policy, kiểm thử tích hợp, kiểm thử hành vi và giám sát liên tục**. Mỗi tầng cung cấp một loại bằng chứng khác nhau. Khi đặt đúng kiểm tra ở đúng giai đoạn, nhóm có thể phát hiện lỗi sớm, phê duyệt thay đổi dựa trên bằng chứng và duy trì hạ tầng nhất quán trong suốt vòng đời vận hành.
