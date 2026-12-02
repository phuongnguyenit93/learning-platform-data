# Xây dựng quy tắc về vùng triển khai, mã hóa, nhãn và tài nguyên cho phép

## Mục tiêu

Một cấu hình Terraform có thể hợp lệ về cú pháp và vẫn vi phạm tiêu chuẩn của tổ chức: triển khai workload production vào region chưa được phê duyệt, tạo storage không bật encryption, thiếu nhãn owner/cost center hoặc sử dụng loại tài nguyên có chi phí và rủi ro vượt giới hạn. Những yêu cầu này cần được chuyển thành quy tắc có thể kiểm tra tự động trước khi thay đổi được áp dụng.

Policy-as-code giúp mô tả guardrail bằng mã và thực thi nhất quán trên nhiều repository, module hoặc workspace. Terraform vẫn cần validation và precondition ở gần cấu hình để phản hồi lỗi đầu vào sớm; tổ chức có thể dùng Sentinel, Open Policy Agent (OPA), Conftest hoặc policy gate trong CI/CD để kiểm soát các chuẩn chung. Với chi phí, cost estimation và quy tắc về loại/kích cỡ tài nguyên giúp reviewer nhận diện thay đổi tốn kém trước apply.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Chính sách và chi phí`, bài này tập trung xây dựng quy tắc về region, encryption, tagging và allowlist tài nguyên để mọi thay đổi được kiểm tra trước khi triển khai.

Sau khi hoàn thành, bạn có thể:

- Phân biệt validation ở cấp module với policy áp dụng ở cấp tổ chức.
- Chuyển yêu cầu vùng triển khai, encryption, nhãn và loại tài nguyên thành guardrail có thể kiểm tra.
- Chọn nơi thực thi policy: Terraform configuration, HCP Terraform policy set hoặc CI policy gate.
- Đọc plan JSON và nhận biết các giới hạn do unknown values, provider schema và resource type khác nhau.
- Thiết kế policy advisory và mandatory, cùng quy trình exception có thời hạn.
- Kết hợp cost estimation, ngưỡng chi phí và review thay đổi lớn.
- Kiểm thử policy bằng các trường hợp pass, fail và dữ liệu chưa xác định.
- Tổ chức policy versioning, rollout và audit trong CI/CD.

## Guardrail là gì và nên đặt ở đâu?

Guardrail là một quy tắc giới hạn những cấu hình hoặc thay đổi được phép triển khai. Một quy tắc tốt có phạm vi rõ, có thể kiểm tra, có owner và định nghĩa hành vi khi không đủ dữ liệu để kết luận.

Không phải mọi quy tắc đều thuộc cùng một lớp:

| Lớp | Phạm vi | Ví dụ | Vai trò |
|---|---|---|---|
| Variable validation | Input của module/root module | Region thuộc danh sách module hỗ trợ | Phản hồi lỗi input gần nơi khai báo |
| Preconditions/postconditions | Điều kiện trước/sau resource hoặc data source | Production phải bật encryption trước khi tạo resource | Bảo vệ bất biến gắn với cấu hình cụ thể |
| Module design | Resource được tạo bởi module dùng chung | Module storage luôn cấu hình versioning và encryption | Cung cấp mặc định an toàn, giảm khả năng cấu hình sai |
| Policy-as-code | Nhiều module/repository/workspace | Cấm region không được tổ chức phê duyệt | Thực thi chuẩn chung ở cấp tổ chức |
| Cost gate | Plan hoặc dữ liệu ước tính chi phí | Yêu cầu approval nếu monthly delta vượt ngưỡng | Đưa tác động tài chính vào quyết định triển khai |
| Runtime governance | Tài nguyên thực sau triển khai | Theo dõi tag/encryption/drift ngoài Terraform | Phát hiện thay đổi và vi phạm sau apply |

Validation trong module không thể thay thế policy tổ chức vì một repository có thể bỏ qua module đó hoặc khai báo resource trực tiếp. Ngược lại, policy tổ chức không nên gánh mọi lỗi input đơn giản mà module có thể phát hiện sớm.

## Xác định policy từ yêu cầu tổ chức

Trước khi viết Sentinel/OPA, chuyển yêu cầu tự nhiên thành một bảng quy tắc. Ví dụ:

| Chủ đề | Quy tắc | Phạm vi | Hành vi khi vi phạm |
|---|---|---|---|
| Region | Workload production chỉ triển khai tại `ap-southeast-1` hoặc `ap-southeast-2` | Workspace production và mọi resource thuộc phạm vi | Mandatory |
| Encryption | Storage chứa dữ liệu phải bật encryption bằng key được phê duyệt | Storage resource có hỗ trợ encryption | Mandatory |
| Tag | Resource phải có `Owner`, `Environment`, `CostCenter` | Resource type hỗ trợ tag | Mandatory; exception có lý do |
| Resource allowlist | Chỉ dùng resource type và SKU nằm trong danh mục chuẩn | Managed resource do Terraform tạo | Mandatory hoặc advisory theo giai đoạn rollout |
| Public exposure | Không mở public access nếu chưa có exception | Network/storage/database | Mandatory |
| Cost | Tăng chi phí dự kiến vượt ngưỡng cần approval | Workspace hoặc môi trường được chỉ định | Approval gate |

Mỗi policy cần trả lời:

1. Ai sở hữu và phê duyệt thay đổi quy tắc?
2. Áp dụng cho môi trường, account, project hay workspace nào?
3. Dữ liệu kiểm tra lấy từ HCL, plan JSON, policy input hay cost estimate?
4. Nếu thuộc tính unknown hoặc không có trong schema, xử lý thế nào?
5. Vi phạm là cảnh báo, chặn apply hay yêu cầu người duyệt?
6. Exception được cấp bởi ai, có thời hạn bao lâu và lưu audit ở đâu?

Không viết policy trước khi xác định rõ các câu hỏi này. Nếu phạm vi không rõ, một policy có thể chặn nhầm workload hợp lệ hoặc bỏ lọt resource quan trọng.

## Kiểm soát vùng triển khai

### Validation ở cấp module

Module có thể kiểm tra input region để developer nhận lỗi sớm:

```hcl
variable "deployment_region" {
  description = "Region được phép cho module này."
  type        = string

  validation {
    condition = contains(
      ["ap-southeast-1", "ap-southeast-2"],
      var.deployment_region
    )
    error_message = "Chỉ hỗ trợ ap-southeast-1 và ap-southeast-2."
  }
}
```

Root module truyền biến vào provider:

```hcl
provider "aws" {
  region = var.deployment_region
}
```

Validation này bảo vệ contract của module. Nếu một repository khai báo provider/resource bên ngoài module hoặc dùng provider alias khác, validation không tự kiểm soát được toàn bộ cấu hình. Vì vậy, tổ chức cần policy tập trung để kiểm tra region của các workspace và resource thuộc phạm vi.

### Phân biệt region của provider và region của resource

Một số provider chọn region ở provider configuration; một số resource có thuộc tính region riêng hoặc có thể tham chiếu provider alias. Không nên giả định mọi resource đều có field `region`. Policy cần hiểu provider schema/configuration hoặc dùng metadata đã chuẩn hóa từ pipeline.

Ví dụ cấu hình nhiều region:

```hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

resource "aws_s3_bucket" "logs" {
  provider = aws.primary
  bucket   = var.logs_bucket_name
}
```

Policy cần xem resource gắn với provider configuration nào. Chỉ kiểm tra một biến `region` ở root module có thể bỏ sót alias hoặc child module có provider mapping khác.

### Quy tắc region ở cấp tổ chức

Với HCP Terraform, policy set có thể được gắn vào phạm vi workspace/project phù hợp để áp dụng cùng một chuẩn cho nhiều nhóm. Sentinel có thể sử dụng dữ liệu cấu hình và plan theo import được hỗ trợ; OPA/Conftest có thể kiểm tra plan JSON hoặc input đã được chuẩn hóa trong CI. Cần chọn đúng dữ liệu để xác định provider configuration và resource location.

Không nên viết một policy chỉ tìm chuỗi region trong toàn bộ JSON hoặc source code. Cách đó có thể khớp nhầm comment, biến không được dùng hoặc một resource không liên quan. Policy phải kiểm tra giá trị có liên hệ với resource/provider thực sự được plan.

## Bắt buộc encryption

Encryption policy nên gắn với loại dữ liệu và resource. Ví dụ, storage chứa log hoặc backup cần encryption at rest bằng key được phê duyệt; database có thể cần encryption khi lưu và khi truyền; object storage có thể cần cả encryption, versioning và public access block.

Ví dụ cấu hình S3 bucket và server-side encryption bằng KMS:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
}

resource "aws_s3_bucket_server_side_encryption_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = var.logs_kms_key_arn
    }

    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "logs" {
  bucket                  = aws_s3_bucket.logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

Ví dụ minh họa cấu hình AWS provider; cần kiểm tra phiên bản provider và yêu cầu của dịch vụ. Policy có thể yêu cầu encryption resource tương ứng, thuật toán được phép và key thuộc danh mục tổ chức. Không nên chỉ kiểm tra `encrypted = true` chung chung nếu provider dùng nhiều resource/field khác nhau.

### Encryption không chỉ là một boolean

Một policy encryption đầy đủ có thể cần xác minh:

- Resource có bật encryption at rest hay không.
- Thuật toán hoặc loại key có nằm trong danh sách cho phép không.
- Key có thuộc account/project/region được phê duyệt không.
- Key policy có cho workload cần thiết sử dụng không.
- Rotation và lifecycle của key có đáp ứng chuẩn không.
- Public access và transport encryption có được kiểm soát riêng không.

Encryption at rest không thay thế TLS, access control hoặc quản lý key. Policy cần phân biệt các yêu cầu đó thay vì gộp chúng thành một điều kiện duy nhất.

### Phát hiện cấu hình encryption không đầy đủ

Khi kiểm tra plan, một resource có thể chưa có thuộc tính encryption trong `change.after` vì resource/provider biểu diễn encryption bằng resource liên kết riêng. Ví dụ S3 encryption có thể là một resource độc lập gắn với bucket. Policy phải kiểm tra cả resource liên quan và quan hệ giữa chúng, hoặc kiểm tra cấu hình cấp account nếu dịch vụ áp dụng default encryption.

Không kết luận storage an toàn chỉ vì không thấy field `encrypted = false`. Trường bị thiếu hoặc unknown cần được xử lý theo schema cụ thể và policy phải có test chứng minh trường hợp đó.

## Bắt buộc nhãn (tags/labels)

Nhãn giúp xác định owner, môi trường, chi phí và mục đích của tài nguyên. Một bộ nhãn phổ biến:

| Nhãn | Mục đích | Ví dụ |
|---|---|---|
| `Owner` | Nhóm hoặc cá nhân chịu trách nhiệm | `platform-team` |
| `Environment` | Môi trường | `dev`, `staging`, `prod` |
| `CostCenter` | Mã phân bổ chi phí | `CC-042` |
| `Application` | Dịch vụ sử dụng tài nguyên | `orders-api` |
| `ManagedBy` | Công cụ quản lý | `terraform` |
| `DataClassification` | Mức phân loại dữ liệu | `internal`, `confidential` |

Không dùng tag để chứa password, token, email cá nhân hoặc dữ liệu nhạy cảm. Tag thường được hiển thị qua API, billing export, inventory và công cụ quản trị.

### Gắn default tags bằng provider

AWS provider hỗ trợ `default_tags` để thêm nhãn mặc định vào resource tương thích:

```hcl
provider "aws" {
  region = var.deployment_region

  default_tags {
    tags = {
      Environment = var.environment
      Owner       = var.owner
      CostCenter  = var.cost_center
      ManagedBy   = "terraform"
    }
  }
}
```

Default tags giảm lặp lại trong resource blocks nhưng không bảo đảm mọi loại resource đều hỗ trợ tags hoặc mọi tag value đều hợp lệ. Một số resource/provider có ngoại lệ, tag có thể bị override và module có thể dùng provider alias khác. Policy tập trung vẫn cần kiểm tra các resource type có hỗ trợ tag.

### Kiểm tra input tag ở module

```hcl
variable "owner" {
  type = string

  validation {
    condition     = length(trimspace(var.owner)) > 0
    error_message = "owner không được để trống."
  }
}

variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}
```

Validation bảo đảm input của module có giá trị hợp lệ. Policy-as-code có thể kiểm tra tag thực tế trong plan để phát hiện resource không nhận default tags, bị override hoặc được tạo ngoài module chuẩn.

## Allowlist và denylist tài nguyên

Resource allowlist xác định loại resource, SKU, instance class hoặc dịch vụ được phép sử dụng. Ví dụ tổ chức có thể chỉ cho phép:

- Managed database thuộc các engine đã phê duyệt.
- Instance class có kích thước và hiệu năng phù hợp.
- Storage class có encryption và lifecycle policy.
- Network resource theo kiến trúc hub-and-spoke.
- Dịch vụ có audit log và backup phù hợp.

Denylist thường dùng để cấm rõ những loại tài nguyên hoặc cấu hình có rủi ro cao. Tuy nhiên, denylist dễ bỏ sót loại mới khi provider bổ sung resource. Allowlist có tính fail-closed tốt hơn nhưng cần quy trình cập nhật khi có resource type mới.

### Phạm vi allowlist

| Loại quy tắc | Ví dụ | Dữ liệu cần kiểm tra |
|---|---|---|
| Resource type | Chỉ cho phép `aws_s3_bucket`, `aws_iam_role` và một số type đã duyệt | `resource_changes[].type` và `mode` |
| Instance/SKU | Chỉ cho phép instance family được chuẩn hóa | Thuộc tính `instance_type` hoặc SKU cụ thể |
| Image | Chỉ dùng image/AMI từ publisher được phê duyệt | ID, owner, metadata hoặc data source result |
| Network exposure | Không cho phép ingress `0.0.0.0/0` trên port quản trị | Rule và nested ingress attributes |
| Region | Chỉ cho phép region trong danh sách | Provider configuration/resource location đã resolve |
| Encryption key | Chỉ dùng key ARN thuộc account/region được duyệt | KMS key reference và resource relationship |

Allowlist cần tính đến resource type do module bên thứ ba tạo ra, data source, ephemeral resource và resource được import. Xác định rõ policy áp dụng cho managed resource, data source hay cả hai.

## Policy-as-code với OPA/Conftest

OPA có thể kiểm tra Terraform plan JSON được tạo từ saved plan. Quy trình phổ biến là tạo plan, xuất JSON bằng `terraform show -json`, rồi đưa JSON vào policy engine. Plan JSON có thể chứa thông tin nhạy cảm; lưu và xử lý file như artifact bảo mật.

Ví dụ policy Rego minh họa allowlist cho managed resource được tạo mới:

```rego
package terraform.guardrails

allowed_resource_types := {
  "aws_s3_bucket",
  "aws_s3_bucket_versioning",
  "aws_s3_bucket_server_side_encryption_configuration",
  "aws_s3_bucket_public_access_block",
  "aws_iam_role"
}

deny contains msg if {
  some rc in input.resource_changes
  rc.mode == "managed"
  rc.change.actions[_] == "create"
  not allowed_resource_types[rc.type]
  msg := sprintf("Resource type %q chưa nằm trong allowlist", [rc.type])
}
```

Policy này chỉ minh họa việc kiểm tra resource type tạo mới. Trong môi trường thực, tổ chức cần quyết định cách xử lý update, replace, import, module address, provider source và các resource type ngoại lệ. Một allowlist cứng có thể chặn cả resource mới hợp lệ; cần quy trình review để cập nhật danh sách.

### Policy yêu cầu tag

Ví dụ kiểm tra tag `Owner` và `CostCenter` cho resource type hỗ trợ thuộc tính `tags`:

```rego
package terraform.guardrails

tagged_resource_types := {
  "aws_s3_bucket",
  "aws_instance",
  "aws_iam_role"
}

deny contains msg if {
  some rc in input.resource_changes
  rc.mode == "managed"
  rc.change.actions[_] == "create"
  rc.type in tagged_resource_types
  tags := object.get(rc.change.after, "tags", {})
  not object.get(tags, "Owner", "")
  msg := sprintf("%s thiếu tag Owner", [rc.address])
}

deny contains msg if {
  some rc in input.resource_changes
  rc.mode == "managed"
  rc.change.actions[_] == "create"
  rc.type in tagged_resource_types
  tags := object.get(rc.change.after, "tags", {})
  not object.get(tags, "CostCenter", "")
  msg := sprintf("%s thiếu tag CostCenter", [rc.address])
}
```

Đây là Rego v1 minh họa; cần kiểm tra cú pháp theo phiên bản OPA đang chạy và schema plan JSON thực tế. Policy cần mở rộng cho update/replace theo yêu cầu. Với resource có tag unknown trong plan, `after` có thể chưa cung cấp giá trị; hãy xác định rõ fail-closed, yêu cầu review hay cho phép một exception có kiểm soát.

### Unknown values và xử lý an toàn

Terraform plan có thể chứa thuộc tính chưa biết cho tới apply. Plan JSON cung cấp thông tin `after_unknown` để biểu diễn những phần chưa xác định. Không nên coi giá trị unknown là giá trị hợp lệ hoặc mặc định pass.

Với từng policy:

- Nếu thuộc tính quan trọng phải biết trước apply, fail closed hoặc yêu cầu approval bổ sung.
- Nếu giá trị chỉ được provider tạo sau apply, kiểm tra bằng postcondition/runtime policy phù hợp.
- Nếu resource type không có thuộc tính đó, dùng schema-aware exception thay vì bỏ qua mọi resource.
- Nếu policy không đủ dữ liệu để kết luận, trả trạng thái `indeterminate`/review theo khả năng engine, không giả mạo kết quả pass.

Policy engine cần được test bằng plan có known, unknown, null, thiếu field và nested object. Đây là các trường hợp thường làm policy viết đơn giản hoạt động sai.

## Sentinel trong HCP Terraform và Terraform Enterprise

Sentinel là policy-as-code framework có thể được tích hợp vào quy trình run của HCP Terraform/Terraform Enterprise. Policy có thể sử dụng dữ liệu từ plan, cấu hình và run context qua các import được hỗ trợ, chẳng hạn `tfplan/v2`, `tfconfig/v2` và `tfrun`.

Một policy set có thể áp dụng cho nhiều workspace theo phạm vi organization/project/workspace tùy cấu hình và quyền của gói dịch vụ. Điều này giúp nhóm platform duy trì cùng một chuẩn region, encryption, tags và resource type mà không cần sao chép logic vào mọi repository.

Mức enforcement thường gồm:

- **Advisory:** báo vi phạm để nhóm biết; tùy cấu hình, run có thể tiếp tục.
- **Soft-mandatory:** chặn theo mặc định nhưng có cơ chế override bởi người có quyền phù hợp.
- **Hard-mandatory:** không cho phép override thông thường; cần sửa cấu hình hoặc policy theo quy trình quản trị.

Tên mức enforcement và khả năng override phụ thuộc nền tảng/phiên bản. Không nên dựa vào tên gọi trong tài liệu nội bộ; hãy xác minh chính sách đang cấu hình trên organization và kiểm tra ai có quyền override.

Sentinel policy có thể kiểm tra resource actions, thuộc tính sau plan, cấu hình provider và run metadata. Cần chọn đúng import và cấu trúc dữ liệu; không giả định `tfplan/v2` luôn có đầy đủ giá trị của mọi thuộc tính provider.

## Kiểm soát chi phí bằng cost estimation

Policy về vùng, encryption và tags giảm rủi ro vận hành; policy chi phí giúp phát hiện thay đổi làm tăng chi phí trước khi apply. Cost estimation có thể cung cấp ước tính chi phí hàng tháng hoặc mức thay đổi dự kiến dựa trên resource trong plan và dữ liệu pricing được hỗ trợ.

Ước tính không phải hóa đơn thực tế. Chi phí thực tế còn phụ thuộc thời gian chạy, traffic, I/O, data transfer, storage growth, discount, reserved capacity, license, region pricing và cách sử dụng dịch vụ. Resource hoặc thuộc tính không được công cụ hỗ trợ có thể không xuất hiện đầy đủ trong estimate.

### Các loại ngưỡng chi phí

| Ngưỡng | Ý nghĩa | Cách xử lý |
|---|---|---|
| Absolute monthly estimate | Tổng chi phí ước tính sau thay đổi vượt mức cho môi trường | Yêu cầu reviewer/owner xác nhận |
| Monthly delta | Chi phí tăng thêm so với trạng thái trước | Mandatory approval khi vượt ngưỡng |
| Resource-level limit | Một resource type/SKU có chi phí cao hơn chuẩn | Cấm hoặc yêu cầu exception |
| Environment budget | Tổng ngân sách được phân bổ cho workspace/project | Chặn triển khai hoặc escalates theo chính sách |
| Cost anomaly | Estimate tăng bất thường so với lịch sử | Yêu cầu phân tích nguyên nhân |

Ví dụ chính sách tham khảo:

- Development: tăng chi phí dự kiến trên 200 USD/tháng cần team owner duyệt.
- Staging: không tạo resource GPU hoặc database tier lớn nếu chưa có exception.
- Production: mọi thay đổi làm tăng trên 1.000 USD/tháng cần finance/platform approval.
- Tài nguyên không có estimate đáng tin cậy phải được đánh dấu để review thủ công.

Các số trên chỉ là ví dụ. Mỗi tổ chức cần chọn ngưỡng theo ngân sách, đơn vị tiền tệ, mô hình chargeback và mức rủi ro.

### Cost estimation và budget không giống nhau

Cost estimation dự báo tác động của plan. Budget/actual cost theo dõi chi tiêu thực tế trong account hoặc billing system. Một plan có estimate thấp vẫn có thể tạo chi phí lớn nếu workload scale, traffic tăng hoặc lưu trữ tích lũy.

Kết hợp các lớp:

1. Plan cost estimation để phát hiện thay đổi trước apply.
2. Policy giới hạn loại resource/SKU và kích thước không được phép.
3. Budget alert theo account/project để theo dõi chi tiêu thực tế.
4. Tag `CostCenter`, `Application`, `Environment` để phân bổ chi phí.
5. Review định kỳ và anomaly detection sau triển khai.

### Khi estimate thiếu dữ liệu

Nếu cost estimation không hỗ trợ resource hoặc thiếu input, không coi mức estimate bằng 0 là chi phí bằng 0. Đánh dấu resource là chưa ước tính được, yêu cầu owner đánh giá bằng pricing calculator hoặc dữ liệu billing phù hợp. Với thay đổi lớn, cần ghi assumptions và phạm vi estimate để reviewer hiểu giới hạn.

## Kết hợp policy và cost gate trong pipeline

Một pipeline có thể tổ chức như sau:

```text
Pull request
    |
    v
terraform fmt / validate / module tests
    |
    v
terraform plan (trusted context)
    |
    +------> Policy-as-code
    |          - allowed regions
    |          - encryption
    |          - required tags
    |          - resource allowlist
    |
    +------> Cost estimation
               - monthly estimate
               - cost delta
               - unsupported resources
    |
    v
Advisory / mandatory / approval decision
    |
    v
Human review and apply
    |
    v
Post-deploy compliance and cost monitoring
```

PR không tin cậy không nên được cấp credential production hoặc quyền đọc state chỉ để tạo plan. Tạo plan trong trusted context theo ranh giới bảo mật của tổ chức, hoặc dùng sandbox không chứa dữ liệu production. Plan JSON và cost artifact có thể chứa metadata nhạy cảm; bảo vệ chúng như artifact nội bộ.

### Cổng kiểm soát cần có

- Static validation phát hiện lỗi cấu hình cơ bản.
- Policy gate kiểm tra chuẩn organization.
- Cost gate yêu cầu review khi estimate vượt ngưỡng.
- Approval gắn với commit, plan và workspace cụ thể.
- Apply chỉ dùng plan đã được duyệt và state còn phù hợp.
- Runtime compliance kiểm tra drift hoặc vi phạm xuất hiện sau apply.

Không để cùng một workflow tự đánh giá policy, tự cấp exception và tự apply production mà không có separation of duties nếu tổ chức yêu cầu phê duyệt độc lập.

## Advisory, mandatory và exception governance

Không phải policy nào cũng nên bắt đầu ở chế độ chặn. Khi tổ chức chưa có inventory đầy đủ, có thể triển khai advisory để đo tỷ lệ vi phạm và tìm ngoại lệ hợp lệ. Sau khi chuẩn hóa dữ liệu và test policy, chuyển các quy tắc quan trọng sang mandatory theo lộ trình.

| Giai đoạn | Cách làm | Mục đích |
|---|---|---|
| Discover | Chạy advisory, thu thập vi phạm | Hiểu hiện trạng và resource legacy |
| Normalize | Bổ sung tag, module, provider defaults và owner | Chuẩn hóa dữ liệu để policy có thể đánh giá |
| Pilot | Mandatory trên nhóm workspace thử nghiệm | Kiểm chứng tác động và quy trình exception |
| Enforce | Mandatory theo môi trường/phạm vi | Bảo đảm quy tắc được thực thi |
| Review | Đánh giá false positive, exception và policy version | Duy trì độ chính xác và phù hợp |

### Exception có kiểm soát

Một số workload có thể cần region đặc biệt, public endpoint, resource type mới hoặc thời gian migration chưa đáp ứng encryption. Exception cần có:

- Resource address hoặc phạm vi workspace cụ thể.
- Policy được miễn và lý do nghiệp vụ.
- Rủi ro đã đánh giá cùng biện pháp bù trừ.
- Owner chịu trách nhiệm và người phê duyệt.
- Ticket/record liên kết.
- Thời điểm bắt đầu và ngày hết hạn.
- Điều kiện đóng exception và cách kiểm tra sau đó.

Không tạo exception toàn organization khi chỉ một resource cần miễn. Không dùng biến `skip_policy = true` do chính PR kiểm soát để tự bỏ qua guardrail. Ngoại lệ phải được cấp từ nguồn tin cậy và có audit trail.

## Kiểm thử policy

Policy là mã và cần test trước khi áp dụng mandatory. Một bộ test nên có:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Region nằm trong allowlist | Pass |
| Region ngoài allowlist | Deny hoặc approval theo policy |
| Resource có encryption và key hợp lệ | Pass |
| Resource thiếu encryption | Deny |
| Resource có tag Owner/CostCenter đầy đủ | Pass |
| Resource thiếu tag bắt buộc | Deny |
| Resource type trong allowlist | Pass |
| Resource type chưa được duyệt | Deny hoặc review |
| Plan có unknown ở thuộc tính quan trọng | Fail closed hoặc indeterminate theo thiết kế |
| Resource type không hỗ trợ tags/encryption | Áp dụng exception theo schema đã định nghĩa |
| Resource bị replace hoặc import | Được kiểm tra theo action/mode policy đã quy định |
| Cost estimate vượt ngưỡng | Yêu cầu approval hoặc deny theo policy |
| Cost estimate không có dữ liệu | Review thủ công, không coi là zero cost |

Với OPA, dùng test file Rego và các plan JSON fixture đã làm sạch. Với Sentinel, dùng bộ test phù hợp với imports và mock data của framework. Không đưa secret thật hoặc raw production state vào fixture policy.

### Test false positive và false negative

- False positive: policy chặn resource hợp lệ do thiếu schema exception hoặc đọc sai provider alias.
- False negative: policy bỏ qua resource vì field unknown, resource type chưa nằm trong danh sách kiểm tra hoặc chỉ kiểm tra action create mà bỏ update/replace.

Review cả hai loại trước khi chuyển mandatory. Theo dõi policy failure theo workspace, resource type, policy version và exception reason để phát hiện quy tắc không còn phù hợp.

## Quản lý policy như một sản phẩm nội bộ

Policy cần versioning và quy trình phát hành tương tự module Terraform:

- Lưu source policy trong repository được bảo vệ.
- Pin phiên bản policy bundle hoặc policy set khi có thể.
- Review thay đổi bởi platform/security owner.
- Có test fixture và expected result cho mỗi policy.
- Phát hành advisory trước khi enforce nếu ảnh hưởng rộng.
- Ghi version policy vào run metadata/audit.
- Có rollback policy version nếu phát hiện false positive nghiêm trọng.
- Công bố cách yêu cầu exception và người liên hệ.

Không thay đổi policy mandatory trực tiếp mà không có thông báo và đánh giá impact. Một policy lỗi có thể chặn nhiều team cùng lúc hoặc cho phép một thay đổi nguy hiểm lọt qua.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Region ngoài danh sách vẫn được plan | Chỉ validate một biến hoặc bỏ sót provider alias | Kiểm tra provider configuration và resource mapping trong plan/config |
| Policy encryption không phát hiện bucket thiếu mã hóa | Encryption được khai báo bằng resource liên kết hoặc default account setting | Kiểm tra relationship và schema resource phù hợp |
| Tag có trong provider default nhưng policy vẫn báo thiếu | Resource type không hỗ trợ tag, provider alias khác hoặc tag bị override | Kiểm tra schema, provider mapping và planned tags; thêm exception có căn cứ |
| Policy chặn resource legacy | Allowlist chỉ xét create hoặc chưa có migration exception | Phân loại create/update/delete/replace và triển khai advisory/pilot |
| Unknown value bị coi là pass | Policy chỉ kiểm tra giá trị đã biết, không xét `after_unknown` | Thêm trạng thái indeterminate/fail-closed cho thuộc tính quan trọng |
| OPA policy đọc sai field | Plan JSON schema hoặc nested attribute khác dự kiến | Dùng fixture đúng Terraform/provider version và test từng resource type |
| Cost estimate bằng 0 dù resource tốn phí | Resource không được hỗ trợ hoặc thiếu dữ liệu pricing | Đánh dấu unsupported và yêu cầu estimate thủ công |
| Chi phí thực tế vượt estimate | Traffic, data transfer, runtime hoặc storage growth khác giả định | Kết hợp billing budget, anomaly detection và review usage |
| Exception tồn tại vô thời hạn | Không có expiry/owner hoặc policy không kiểm tra ticket | Bắt buộc owner, approval, expiry và rà soát định kỳ |
| Policy advisory bị hiểu nhầm là gate | Reviewer không phân biệt warning với mandatory | Ghi rõ enforcement mode trong report và pipeline status |
| Policy thay đổi làm hàng loạt run thất bại | Không có rollout/pilot hoặc version pin | Phát hành theo nhóm, thông báo trước và có rollback policy |

## Checklist review policy và chi phí

- [ ] Mỗi policy có owner, mục đích và phạm vi workspace/resource rõ ràng.
- [ ] Region được kiểm tra theo provider configuration/resource thực tế, gồm cả alias.
- [ ] Encryption được kiểm tra theo resource schema và yêu cầu key cụ thể.
- [ ] Tag bắt buộc có tên, format, owner và giá trị hợp lệ.
- [ ] Resource allowlist/denylist xác định rõ create, update, replace, import và data source.
- [ ] Unknown values và thuộc tính không có trong schema được xử lý rõ.
- [ ] Policy test có pass, fail, unknown, null và ngoại lệ.
- [ ] Enforcement mode là advisory, soft-mandatory hay hard-mandatory theo mục đích.
- [ ] Exception có phạm vi hẹp, owner, approval, ticket và expiry.
- [ ] Cost estimation được hiểu là dự báo, không phải hóa đơn hoặc budget actual.
- [ ] Resource không có estimate được đánh dấu để review thủ công.
- [ ] Cost threshold phân biệt tổng chi phí, monthly delta và resource-level limit.
- [ ] CI artifact/plan JSON được bảo vệ và gắn với đúng commit/run.
- [ ] Policy version được review, test, rollout và audit.
- [ ] Có runtime compliance/billing monitoring sau apply.

## Bài tự kiểm tra

1. Variable validation khác policy-as-code ở phạm vi và khả năng thực thi như thế nào?
2. Vì sao kiểm tra một biến `region` duy nhất có thể bỏ sót provider alias?
3. Encryption policy cần kiểm tra những thuộc tính nào ngoài một boolean?
4. Vì sao `default_tags` không bảo đảm mọi resource đều có đầy đủ tag?
5. Allowlist khác denylist ở khả năng xử lý resource type mới như thế nào?
6. `after_unknown` trong Terraform plan JSON ảnh hưởng đến policy decision ra sao?
7. Advisory và mandatory enforcement khác nhau như thế nào?
8. Vì sao cost estimation không thể thay thế budget monitoring và billing actuals?
9. Một exception policy cần có những thông tin nào để audit?
10. Cần test những trường hợp nào trước khi chuyển policy từ advisory sang mandatory?

Bạn hoàn thành bài khi có thể chuyển yêu cầu bảo mật/chi phí thành quy tắc có thể kiểm tra, chọn đúng dữ liệu từ HCL hoặc plan, xử lý unknown/exception có chủ đích và giải thích vì sao một thay đổi được pass, cảnh báo, yêu cầu approval hoặc bị chặn.

Trong Terraform, module validation giúp developer sửa input sớm; policy-as-code giúp tổ chức áp dụng cùng chuẩn region, encryption, tags và resource allowlist; cost estimation giúp review tác động tài chính trước apply. Hãy test policy với plan thực tế, xử lý unknown theo mức rủi ro, triển khai advisory trước khi enforce rộng và quản lý exception có thời hạn. Kết hợp các guardrail trước apply với billing/compliance monitoring sau triển khai để duy trì kiểm soát xuyên suốt vòng đời hạ tầng.

## Tài liệu tham khảo

- [HCP Terraform: Policy enforcement](https://developer.hashicorp.com/terraform/cloud-docs/policy-enforcement)
- [Sentinel: Terraform imports](https://developer.hashicorp.com/sentinel/docs/terraform)
- [Terraform: JSON output format](https://developer.hashicorp.com/terraform/internals/json-format)
- [Open Policy Agent: Policy language](https://www.openpolicyagent.org/docs/latest/policy-language/)
- [HCP Terraform: Cost estimation](https://developer.hashicorp.com/terraform/cloud-docs/cost-estimation)
