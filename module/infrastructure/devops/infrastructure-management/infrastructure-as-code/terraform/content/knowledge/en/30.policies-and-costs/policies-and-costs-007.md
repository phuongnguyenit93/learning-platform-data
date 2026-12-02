# Thiết lập nhãn phân bổ chi phí và quyền sở hữu tài nguyên

## Vì sao cần chuẩn hóa nhãn tài nguyên?

Một tài khoản cloud có thể chứa hàng nghìn tài nguyên được tạo bởi nhiều nhóm, ứng dụng và pipeline. Nếu mỗi nhóm tự đặt tag hoặc label theo cách riêng, tổ chức sẽ khó trả lời các câu hỏi cơ bản: tài nguyên này thuộc đội nào, phục vụ ứng dụng nào, chi phí tính cho cost center nào, ai chịu trách nhiệm vận hành và có thể xóa khi nào.

Nhãn tài nguyên (tag hoặc label tùy nền tảng) là metadata gắn với resource để phân loại, tìm kiếm, phân bổ chi phí và xác định ownership. Nhãn không thay thế IAM, policy hoặc inventory; chúng cung cấp một lớp thông tin nhất quán để kết nối hạ tầng với tổ chức và quy trình tài chính.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, Terraform có thể đưa taxonomy nhãn vào cấu hình để tài nguyên mới được tạo theo cùng quy ước. Provider có thể hỗ trợ nhãn mặc định; module có thể truyền nhãn xuống resource; policy as code có thể kiểm tra nhãn bắt buộc trước apply. Để nhãn thực sự hỗ trợ chargeback hoặc showback, tổ chức còn phải xác minh dịch vụ cloud có ghi nhận nhãn vào dữ liệu billing và đã bật cơ chế phân bổ tương ứng.

## Phân biệt tag, label, ownership và cost allocation

Các khái niệm liên quan nhưng có mục đích khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Tag/label | Cặp khóa-giá trị mô tả resource | `Environment=production` |
| Ownership | Nhóm hoặc vai trò chịu trách nhiệm về tài nguyên | `Owner=team-platform` |
| Cost allocation | Quy tắc quy chi phí cho đơn vị chịu ngân sách | `CostCenter=CC-4201` |
| Showback | Báo cáo chi phí cho nhóm sử dụng mà chưa trực tiếp chuyển hóa đơn | Báo cáo tháng theo `Application` và `Owner` |
| Chargeback | Phân bổ chi phí vào ngân sách hoặc sổ chi phí của đơn vị chịu trách nhiệm | Chi phí production của ứng dụng được tính vào cost center tương ứng |
| Resource inventory | Danh sách tài nguyên, trạng thái, vị trí và thuộc tính | Resource ID, account, region, type, tags |

`Owner` nên chỉ ra một nhóm hoặc vai trò ổn định, ví dụ `team-platform`, thay vì tên một cá nhân có thể chuyển nhóm hoặc nghỉ việc. `CostCenter` nên dùng mã được bộ phận tài chính quản lý. `Application` nên là mã ứng dụng ổn định, không phải mô tả tùy ý do từng người nhập.

Tag chỉ là dữ liệu metadata. Một tag `Owner=team-platform` không tự cấp quyền quản trị cho nhóm đó, và một tag `Environment=production` không tự bảo vệ resource khỏi thao tác xóa. Quyền thực tế vẫn phải được kiểm soát bằng IAM, policy, approval và quy trình vận hành.

## Thiết kế taxonomy nhãn dùng chung

Taxonomy nên đủ nhỏ để dễ áp dụng, nhưng đủ thông tin để phục vụ tài chính và vận hành. Một bộ nhãn nền tảng có thể gồm:

| Key | Mục đích | Ví dụ giá trị | Bắt buộc ở đâu? |
|---|---|---|---|
| `Environment` | Phân biệt môi trường | `dev`, `staging`, `production` | Hầu hết tài nguyên có vòng đời theo môi trường |
| `Owner` | Nhóm chịu trách nhiệm vận hành | `team-platform` | Resource có owner xác định |
| `CostCenter` | Đơn vị chịu ngân sách | `CC-4201` | Tài nguyên có chi phí cần phân bổ |
| `Application` | Ứng dụng hoặc sản phẩm sử dụng | `orders` | Tài nguyên phục vụ workload |
| `ManagedBy` | Công cụ hoặc quy trình quản lý | `terraform` | Tài nguyên do IaC quản lý |
| `Repository` | Nguồn cấu hình | `platform/terraform-live` | Khi cần truy vết tới source code |
| `DataClassification` | Phân loại dữ liệu | `public`, `internal`, `confidential` | Resource lưu trữ hoặc xử lý dữ liệu |
| `ExpiryDate` | Ngày dự kiến hết hạn | `2026-12-31` | Tài nguyên tạm hoặc môi trường thử nghiệm |

Không nhất thiết mọi resource phải có tất cả key. Ví dụ, một VPC dùng chung có thể mang `Owner`, `CostCenter`, `Environment` và `ManagedBy`; một tài nguyên tạm còn cần `ExpiryDate`. Taxonomy cần quy định phạm vi bắt buộc theo loại tài nguyên, không nên ép một tag vô nghĩa lên mọi loại resource.

### Quy tắc đặt tên và giá trị

Một quy ước tốt cần định nghĩa:

- Key có phân biệt chữ hoa/chữ thường hay không; nên chọn một kiểu cố định, ví dụ PascalCase hoặc lowercase.
- Giá trị có dùng chữ thường, dấu gạch nối và mã định danh hay không.
- Danh sách giá trị hợp lệ cho `Environment`, `DataClassification` và các trường có controlled vocabulary.
- Định dạng mã `CostCenter` và nơi tra cứu mã hợp lệ.
- Cách biểu diễn tài nguyên dùng chung hoặc chưa có owner rõ ràng.
- Cách xử lý tag không được dịch vụ cloud hỗ trợ hoặc có giới hạn độ dài/ký tự.

Ví dụ, nếu tổ chức chọn key PascalCase, `CostCenter` và `costcenter` phải được xem là hai key khác nhau trên nền tảng có tag phân biệt chữ hoa/chữ thường. Không để mỗi module tự chọn cách viết.

Tránh đưa password, token, email cá nhân, dữ liệu khách hàng hoặc thông tin nhạy cảm vào tag. Tag thường xuất hiện trong billing export, inventory API, log và dashboard; hãy coi chúng là metadata có thể được nhiều người đọc.

## Xác định ownership rõ ràng

Một nhãn ownership hữu ích phải trỏ tới một nhóm có thể tiếp nhận yêu cầu và chịu trách nhiệm. Tổ chức nên có danh mục owner/team và cách liên hệ ổn định, chẳng hạn alias nhóm hoặc hệ thống ticket.

Trước khi áp dụng taxonomy, thống nhất các vai trò:

| Vai trò | Trách nhiệm |
|---|---|
| Platform/IaC team | Duy trì taxonomy, module dùng chung và policy kiểm tra nhãn |
| Application owner | Xác nhận ứng dụng, môi trường và team chịu trách nhiệm |
| Finance/FinOps | Quản lý mã cost center, mô hình showback/chargeback và quy tắc phân bổ |
| Security/Governance | Xác định nhãn phân loại dữ liệu và quy tắc bảo mật |
| Resource operator | Cập nhật metadata khi thay đổi ownership hoặc vòng đời |
| Cloud administrator | Bật tính năng billing tag/label và cung cấp inventory/billing export |

Không dùng `Owner=unknown` như một giá trị bình thường kéo dài. Nếu chưa biết owner, có thể dùng trạng thái tạm được kiểm soát như `Owner=pending-assignment`, đồng thời tạo công việc có thời hạn để xác định nhóm chịu trách nhiệm. Cần theo dõi số resource chưa có owner và thời gian tồn tại của chúng.

## Truyền nhãn qua Terraform variables và locals

Với module dùng chung, nên nhận nhãn từ input có kiểu rõ ràng, chuẩn hóa giá trị mặc định ở locals và bảo vệ các key bắt buộc khỏi bị ghi đè ngoài ý muốn.

Ví dụ:

```hcl
variable "environment" {
  description = "Môi trường triển khai."
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], lower(var.environment))
    error_message = "environment '${var.environment}' không hợp lệ; chọn dev, staging hoặc production."
  }
}

variable "owner_team" {
  description = "Nhóm chịu trách nhiệm vận hành tài nguyên."
  type        = string

  validation {
    condition     = can(regex("^team-[a-z0-9-]+$", lower(var.owner_team)))
    error_message = "owner_team '${var.owner_team}' phải theo dạng team-<ten-nhom>, ví dụ team-platform."
  }
}

variable "cost_center" {
  description = "Mã cost center do Finance quản lý."
  type        = string

  validation {
    condition     = can(regex("^CC-[0-9]{4}$", upper(var.cost_center)))
    error_message = "cost_center '${var.cost_center}' phải theo dạng CC-1234; xác nhận mã với Finance."
  }
}

variable "application" {
  description = "Mã ứng dụng sở hữu workload."
  type        = string
}

variable "additional_tags" {
  description = "Các nhãn bổ sung không thay thế key bắt buộc."
  type        = map(string)
  default     = {}
}

locals {
  required_tags = {
    Environment = lower(var.environment)
    Owner       = lower(var.owner_team)
    CostCenter  = upper(var.cost_center)
    Application = lower(var.application)
    ManagedBy   = "terraform"
  }

  resource_tags = merge(var.additional_tags, local.required_tags)
}
```

`merge` nhận các map theo thứ tự; key ở map đứng sau ghi đè key trùng ở map đứng trước. Vì `required_tags` đứng cuối, caller không thể thay `Owner`, `CostCenter` hoặc `ManagedBy` bằng giá trị khác thông qua `additional_tags`. Các key bổ sung vẫn được giữ lại.

Validation định dạng mã không chứng minh cost center thực sự tồn tại trong hệ thống tài chính. Nếu cần kiểm tra mã có hiệu lực, hãy dùng một nguồn dữ liệu đáng tin cậy hoặc policy kiểm tra danh mục đã được đồng bộ; không coi regex là bằng chứng rằng mã đã được cấp.

## Áp dụng tag mặc định ở provider và tag riêng ở resource

Một số provider hỗ trợ cấu hình tag mặc định để giảm lặp lại. Với AWS provider, `default_tags` có thể áp dụng tag chung cho các resource type hỗ trợ tagging. Ví dụ:

```hcl
provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      ManagedBy   = "terraform"
      Environment = lower(var.environment)
      Owner       = lower(var.owner_team)
      CostCenter  = upper(var.cost_center)
    }
  }
}
```

Resource có thể bổ sung tag riêng:

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = var.log_bucket_name

  tags = merge(local.resource_tags, {
    DataClassification = "internal"
    Component          = "logs"
  })
}
```

Tag mặc định và tag resource được hợp nhất theo hành vi của provider; tag ở resource có thể ghi đè key trùng. Cần kiểm tra tài liệu provider version đang pin để hiểu chính xác cách hợp nhất và các resource type hỗ trợ. `default_tags` là tính năng riêng của AWS provider, không phải cú pháp Terraform chung và không tự áp dụng cho mọi provider.

Không phải dịch vụ nào cũng hỗ trợ tag ở mọi resource type. Một số thuộc tính tag có thể được quản lý bằng resource riêng, có giới hạn key/value, hoặc không xuất hiện trong billing record. Module cần kiểm tra khả năng hỗ trợ theo provider và dịch vụ thay vì giả định `tags` có ở mọi resource.

## Thiết kế module để nhãn không bị thất lạc

Module root thường biết `environment`, `owner_team`, `cost_center` và `application`. Nó nên truyền map nhãn chuẩn hóa xuống child module.

Ví dụ ở root module:

```hcl
module "application_network" {
  source = "../../modules/network"

  name = "orders"
  tags = local.resource_tags
}

module "application_compute" {
  source = "../../modules/compute"

  name = "orders-api"
  tags = local.resource_tags
}
```

Child module khai báo input:

```hcl
variable "tags" {
  description = "Tag chuẩn từ root module."
  type        = map(string)
  default     = {}
}

locals {
  module_tags = merge(var.tags, {
    Component = "network"
  })
}

resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
  tags       = local.module_tags
}
```

Child module có thể thêm tag `Component` nhưng nên giữ nguyên các key ownership/cost do root module cung cấp. Nếu child module tự ghi đè `Owner` hoặc `CostCenter`, báo cáo phân bổ có thể gán sai chi phí. Hãy quy định rõ key nào do root quản lý và key nào child module được phép bổ sung.

Với module Registry, version và contract input cần được quản lý như dependency khác. Khi thêm input `tags` hoặc thay đổi cách merge, kiểm tra mọi caller trước khi nâng version. Không giả định provider `default_tags` sẽ tự truyền qua provider configuration vào mọi module nếu module dùng alias hoặc provider riêng.

## Phân biệt tag của Terraform với nhãn trong dữ liệu billing

Resource có tag trong console chưa chắc đã xuất hiện dưới cùng key trong báo cáo chi phí. Có thể có các bước riêng:

1. Dịch vụ phải hỗ trợ tagging hoặc label cho resource type đó.
2. Tag phải được gắn đúng vào tài nguyên hoặc thành phần tạo ra usage.
3. Nền tảng billing phải hỗ trợ trường tag/label tương ứng.
4. Với một số nền tảng, user-defined cost allocation tags cần được bật hoặc kích hoạt trong billing settings.
5. Billing export hoặc cost report cần chứa trường nhãn và được cập nhật theo chu kỳ dữ liệu.
6. FinOps cần chuẩn hóa giá trị, xử lý resource thiếu tag và thống nhất cách phân bổ chi phí dùng chung.

Ví dụ trên AWS, user-defined cost allocation tags cần được kích hoạt trong Billing and Cost Management trước khi dùng trong báo cáo phân bổ chi phí. Tag được gắn vào resource qua Terraform không có nghĩa mọi dòng usage sẽ lập tức được phân loại; cần kiểm tra trạng thái kích hoạt, dịch vụ hỗ trợ và thời điểm dữ liệu billing được cập nhật.

Trên Azure, Cost Management có thể dùng tag trong phân tích chi phí theo phạm vi và resource type hỗ trợ; cần xác minh cách tag được kế thừa hoặc không được kế thừa theo dịch vụ và cấu hình export. Trên Google Cloud, labels được hỗ trợ trên nhiều resource và có thể xuất hiện trong billing export, nhưng không phải mọi loại tài nguyên hoặc mọi dimension đều có cùng khả năng. Không nên giả định ba nền tảng có cùng hành vi kế thừa và ghi nhận tag.

## Thiết lập mô hình phân bổ chi phí

Một mô hình showback/chargeback cần thống nhất cách ánh xạ nhãn sang tổ chức và cách xử lý tài nguyên dùng chung.

| Dimension | Nguồn dữ liệu | Cách dùng |
|---|---|---|
| Cost center | Danh mục mã từ Finance | Gán chi phí cho đơn vị ngân sách |
| Application | Danh mục ứng dụng | Tổng hợp chi phí theo sản phẩm/workload |
| Owner | Danh mục team | Xác định nhóm chịu trách nhiệm và nhận cảnh báo |
| Environment | Chuẩn môi trường | So sánh dev, staging và production |
| Service/Component | Taxonomy kỹ thuật | Phân tích network, compute, storage, database |
| Data classification | Chính sách dữ liệu | Kết hợp chi phí với mức độ bảo vệ cần thiết |

Không phải mọi chi phí đều có thể gán trực tiếp theo tag resource. Support plan, shared network, logging platform, data transfer, discount, committed-use benefit hoặc chi phí cấp account có thể cần quy tắc phân bổ riêng.

Ví dụ, một NAT Gateway dùng chung cho nhiều ứng dụng có thể được phân bổ theo số byte truyền, số workload hoặc tỷ lệ thỏa thuận. Không nên gán toàn bộ chi phí cho team tạo resource nếu nhiều nhóm cùng sử dụng. Quy tắc phân bổ cần được Finance/FinOps công bố, có thể tái lập và được áp dụng nhất quán qua các kỳ báo cáo.

### Ví dụ phân bổ shared cost

Giả sử chi phí network dùng chung trong tháng là 1.000 USD và hai ứng dụng chiếm 60%/40% lưu lượng được đo. Theo quy tắc phân bổ theo usage:

| Ứng dụng | Tỷ trọng usage | Chi phí được phân bổ |
|---|---:|---:|
| `orders` | 60% | 600 USD |
| `catalog` | 40% | 400 USD |
| **Tổng** | **100%** | **1.000 USD** |

Đây là ví dụ tính toán. Nếu không có usage metric đáng tin cậy, tổ chức có thể dùng tỷ lệ cố định hoặc driver khác, nhưng cần ghi rõ giả định và owner của quy tắc.

## Áp dụng policy để kiểm tra nhãn bắt buộc

Taxonomy chỉ hữu ích khi có cơ chế phát hiện tài nguyên thiếu hoặc sai nhãn. Có thể kiểm tra ở nhiều lớp:

- Variable validation kiểm tra format của `environment`, `owner_team` và `cost_center` trong module.
- Module contract yêu cầu caller truyền map `tags` và giữ các key bắt buộc.
- Policy as code kiểm tra plan để phát hiện resource được tạo/cập nhật thiếu `Owner`, `CostCenter` hoặc `Environment`.
- Cloud policy/tag policy có thể ngăn hoặc kiểm soát thay đổi ngoài Terraform theo khả năng nền tảng.
- Inventory job định kỳ tìm tài nguyên hiện hữu thiếu tag, kể cả tài nguyên không được Terraform quản lý.

Ví dụ một policy gate nên phân biệt resource managed và data resource, đồng thời xử lý resource type không hỗ trợ tag. Nếu plan có giá trị tag unknown, policy cần xác định cách xử lý thay vì mặc định pass. Policy chỉ kiểm tra create có thể bỏ sót resource cũ được cập nhật; hãy xác định rõ actions nào cần kiểm tra.

Không dựa hoàn toàn vào Terraform để quản lý nhãn cho mọi tài nguyên trong account. Resource được tạo thủ công, bởi managed service hoặc bởi một pipeline khác vẫn cần được phát hiện qua cloud inventory và quy trình governance.

## Tích hợp kiểm tra nhãn vào CI/CD

CI/CD có thể kiểm tra nhãn trước khi apply và chạy inventory audit định kỳ sau triển khai. Một pipeline điển hình gồm:

1. Kiểm tra `terraform fmt` và `terraform validate` để phát hiện lỗi cấu hình.
2. Tạo plan trong đúng backend, workspace và environment.
3. Đánh giá plan để kiểm tra `Owner`, `CostCenter`, `Application`, `Environment` và các key bắt buộc theo resource type.
4. Đưa vi phạm vào pull request với resource address, key bị thiếu và hướng khắc phục; không in plan JSON hoặc giá trị nhạy cảm vào comment công khai.
5. Yêu cầu approval cho ngoại lệ và apply đúng saved plan đã được kiểm tra.
6. Sau apply, chạy inventory job để tìm resource thiếu nhãn, kể cả tài nguyên được tạo ngoài Terraform.
7. Đối chiếu billing export theo chu kỳ để xác nhận nhãn thực sự xuất hiện trong dữ liệu chi phí.

Không nên chỉ kiểm tra HCL text vì tag có thể được tạo qua locals, module input, provider defaults hoặc biểu thức động. Với quy tắc bắt buộc trước apply, đánh giá plan JSON hoặc policy engine tích hợp vào run để kiểm tra giá trị cuối cùng có thể biết được. Nếu key quan trọng còn unknown, policy cần từ chối hoặc yêu cầu bước xác minh riêng theo mức độ rủi ro.

Pipeline cũng nên lưu commit SHA, run ID, workspace, policy version và kết quả kiểm tra. Khi nhãn bị thay đổi ngoài Terraform, inventory audit và normal plan có thể giúp xác định resource, owner hiện tại và nguồn drift. Việc cập nhật tag cần đi qua source of truth của hệ thống đang quản lý resource.

## Backfill nhãn cho tài nguyên hiện hữu

Khi bắt đầu taxonomy mới, nhiều resource đang chạy có thể chưa có tag hoặc dùng key/value không thống nhất. Cần có kế hoạch backfill theo phạm vi và owner.

1. Thu thập inventory từ từng account, subscription, project và region.
2. Đối chiếu resource ID/ARN với hệ thống CMDB, repository, stack hoặc owner hiện tại.
3. Phân loại tài nguyên theo owner, application, environment và cost center.
4. Đánh dấu resource chưa xác định được owner để xử lý riêng; không tự gán cost center dựa trên tên gần giống.
5. Với resource do Terraform quản lý, cập nhật HCL và review plan trước khi apply tag changes.
6. Với resource do công cụ khác quản lý, cập nhật qua đúng hệ thống owner hoặc quy trình phối hợp.
7. Với resource chưa được quản lý, xác minh quyền sở hữu và cách gắn tag trước khi thay đổi.
8. Kiểm tra lại inventory và billing export sau khi dữ liệu cập nhật.

Không import mọi resource chỉ để gắn tag. Import có nghĩa là chuyển resource vào Terraform state và cần ownership rõ ràng. Nếu Terraform chỉ cần đọc thông tin để báo cáo, dùng data source hoặc inventory API; nếu một hệ thống khác đang quản lý vòng đời, hãy cập nhật tag qua owner đó.

### Tránh gây replacement khi backfill

Một thay đổi tag thường là update in-place với nhiều resource, nhưng hành vi phụ thuộc provider và loại resource. Trước khi apply, đọc plan để chắc chắn không có replacement hoặc destroy ngoài dự kiến. Một số resource có immutable attributes hoặc provider schema riêng; không giả định thêm tag luôn là thao tác không gián đoạn.

Backfill theo nhóm nhỏ, bắt đầu từ môi trường ít rủi ro. Giữ log mapping giữa resource ID và tag mới để có thể giải thích thay đổi. Không ghi đè tag do một hệ thống khác quản lý nếu ownership của key chưa rõ.

## Theo dõi chất lượng nhãn và coverage

Một taxonomy tốt cần được đo lường. Các chỉ số có thể gồm:

- Tỷ lệ resource có đủ `Owner`, `CostCenter`, `Application` và `Environment`.
- Tỷ lệ chi phí có thể phân bổ theo cost center/application.
- Chi phí không phân loại được (untagged/unallocated spend).
- Số mã cost center không tồn tại hoặc đã ngừng hoạt động.
- Số resource dùng `Owner=pending-assignment` và tuổi của chúng.
- Tỷ lệ resource được quản lý bởi Terraform nhưng thiếu `ManagedBy` hoặc source metadata.
- Số exception policy còn hiệu lực và ngày hết hạn.
- Độ trễ từ khi gắn tag tới khi tag xuất hiện trong billing report.

Ví dụ báo cáo coverage theo tháng:

| Chỉ số | Tháng trước | Tháng này | Mục tiêu |
|---|---:|---:|---:|
| Resource có Owner | 92% | 97% | 99% |
| Spend có CostCenter | 88% | 95% | 98% |
| Spend không phân loại | 12% | 5% | Dưới 2% |
| Resource pending owner quá 30 ngày | 24 | 8 | 0 |

Số liệu chỉ minh họa cách theo dõi. Nên đo cả tỷ lệ resource và tỷ lệ spend: một resource nhỏ thiếu tag và một database lớn thiếu tag có tác động phân bổ rất khác nhau.

## Vận hành vòng đời ownership và tag

Ownership có thể thay đổi khi ứng dụng chuyển nhóm, hệ thống được tách hoặc hợp nhất, cost center thay đổi hay resource được chuyển từ dự án sang vận hành. Khi đó, cần cập nhật HCL hoặc hệ thống quản lý tag theo quy trình change management.

Quy trình thay đổi ownership nên:

1. Có owner cũ và owner mới xác nhận bàn giao.
2. Cập nhật `Owner`, `CostCenter` và các nhãn liên quan trong source of truth.
3. Review plan hoặc thay đổi tag qua công cụ đang quản lý resource.
4. Xác minh billing report sẽ ghi nhận thay đổi theo thời điểm và cơ chế của nền tảng.
5. Cập nhật inventory/CMDB và danh sách liên hệ vận hành.
6. Giữ lịch sử thay đổi để giải thích chênh lệch giữa các kỳ báo cáo.

Không sửa tag trực tiếp trên console cho resource do Terraform quản lý nếu không có kế hoạch đồng bộ HCL. Nếu sửa ngoài Terraform, drift có thể khiến normal plan đề xuất hoàn nguyên tag; hãy cập nhật source of truth và review plan.

## Bảo vệ metadata và tránh lạm dụng tag

Tag có thể được nhiều nhóm đọc và xuất hiện trong billing, inventory, log hoặc API. Vì vậy:

- Không lưu secret, token, password, thông tin cá nhân hoặc dữ liệu khách hàng.
- Không dùng tag làm cơ chế phân quyền duy nhất.
- Giới hạn số lượng key/value theo giới hạn của nền tảng.
- Tránh tạo key tự do như `OwnerName`, `owner`, `teamOwner` cho cùng một ý nghĩa.
- Không nhúng dữ liệu có thể thay đổi liên tục như timestamp mỗi lần deploy nếu nó làm tăng noise và chi phí quản lý.
- Hạn chế tag có giá trị tự do; dùng controlled vocabulary cho trường cần báo cáo.
- Xác định ai được thay đổi tag ownership/cost và ghi audit.
- Kiểm tra tag propagation qua resource con và dịch vụ managed thay vì giả định kế thừa tự động.

Tag `ManagedBy=terraform` có thể hỗ trợ inventory, nhưng không chứng minh state đang quản lý resource. Cần đối chiếu resource address/state hoặc nguồn tạo thực tế trước khi thực hiện hành động phá hủy.

## Checklist triển khai taxonomy nhãn

| Hạng mục | Điều kiện đạt |
|---|---|
| Taxonomy | Key, format, controlled values và phạm vi bắt buộc được công bố |
| Ownership | Owner là nhóm ổn định, có kênh liên hệ và quy trình bàn giao |
| Cost center | Mã được xác thực theo danh mục Finance |
| Terraform input | Variables có type/validation; required tags được merge nhất quán |
| Provider support | Đã xác minh provider default tags và resource type hỗ trợ |
| Module propagation | Root truyền tags xuống child modules; key bắt buộc không bị ghi đè |
| Billing activation | Tag/label được bật trong công cụ billing nếu nền tảng yêu cầu |
| Cost coverage | Billing export có dimension cần thiết và có quy tắc shared cost |
| Policy | Plan được kiểm tra; unknown và resource không hỗ trợ tag được xử lý rõ |
| Existing resources | Có inventory, owner mapping và kế hoạch backfill an toàn |
| Lifecycle | Có quy trình đổi owner, cost center, expiry và retire resource |
| Security | Không lưu secret/PII; tag không thay thế IAM |
| Monitoring | Theo dõi coverage theo resource và spend, unallocated cost và exception |
| Audit | Có lịch sử thay đổi, người duyệt và bằng chứng đối chiếu billing |

## Kết luận

Nhãn phân bổ chi phí và quyền sở hữu chỉ phát huy tác dụng khi taxonomy được chuẩn hóa, truyền nhất quán qua Terraform modules và được kiểm tra trong policy gate. Hãy dùng các key ổn định như `Owner`, `CostCenter`, `Application`, `Environment` và `ManagedBy`; xác định owner là nhóm có thể tiếp nhận trách nhiệm; bảo vệ các key bắt buộc khi merge tag; và xác minh provider cùng dịch vụ cloud thực sự hỗ trợ nhãn. Để dùng cho showback/chargeback, cần bật tính năng billing tương ứng, kiểm tra coverage trong cost export và quy định cách phân bổ chi phí dùng chung. Với tài nguyên hiện hữu, backfill theo inventory và owner đã xác minh, review plan trước khi cập nhật và theo dõi chất lượng nhãn định kỳ. Quy trình này giúp kết nối hạ tầng với trách nhiệm vận hành và ngân sách mà vẫn giữ được khả năng truy vết, kiểm soát và bảo mật.
