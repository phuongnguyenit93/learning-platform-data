# Khai báo import block để mô tả việc nhập trong cấu hình

Nhiều hệ thống đã có hạ tầng được tạo bằng giao diện cloud, CLI, công cụ khác hoặc thao tác thủ công trước khi Terraform được đưa vào sử dụng. Khi muốn quản lý các tài nguyên đó bằng Terraform, nhóm cần đưa chúng vào state và viết cấu hình HCL mô tả trạng thái mong muốn. `import` block cho phép khai báo thao tác nhập ngay trong cấu hình, để Terraform lập kế hoạch, review và thực hiện việc liên kết tài nguyên hiện có với một resource address.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, import là bước tiếp nhận hạ tầng vào quy trình quản lý bằng cấu hình. Bài học này tập trung vào cú pháp `import` block, cách xác định địa chỉ và ID, chọn provider, nhập nhiều tài nguyên bằng `for_each`, xem plan, tạo cấu hình hỗ trợ và hoàn tất quá trình đồng bộ sau khi import.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích `import` block làm gì và không làm gì đối với tài nguyên hiện có.
- Khai báo `to` và `id` để ánh xạ resource address với đối tượng thực tế.
- Chọn provider hoặc provider alias phù hợp cho thao tác import.
- Dùng `for_each` để nhập nhiều resource có cùng cấu trúc.
- Nhập resource nằm trong module hoặc module instance.
- Review plan để phân biệt thao tác import với thay đổi cấu hình sau import.
- Dùng `-generate-config-out` khi cần tạo bản nháp cấu hình cho resource chưa có block HCL.
- Hoàn thiện HCL và xác minh state sau khi import.

## 1. Import block giải quyết vấn đề gì?

Giả sử một tổ chức đã tạo bucket lưu log bằng giao diện cloud. Bucket đang chứa dữ liệu vận hành và cần được quản lý bằng Terraform từ nay về sau. Nếu chỉ viết một resource block mới rồi apply, Terraform có thể cố tạo một bucket khác hoặc gặp lỗi vì tên đã tồn tại.

Import đưa đối tượng hiện có vào state tại một địa chỉ resource cụ thể. Sau đó Terraform có thể so sánh cấu hình HCL với thuộc tính mà provider đọc được và lập plan cho các thay đổi tiếp theo.

```mermaid
flowchart TD
    A[Hạ tầng đã tồn tại] --> B[Xác định resource type và ID]
    B --> C[Viết resource block và import block]
    C --> D[terraform plan]
    D --> E{Review plan}
    E -->|Đúng đối tượng, tác động phù hợp| F[terraform apply]
    E -->|Sai ID hoặc có thay đổi ngoài dự kiến| G[Sửa cấu hình hoặc dừng]
    F --> H[Resource được ghi nhận trong state]
    H --> I[Review plan tiếp theo và vận hành bằng HCL]
```

Import block là khai báo có thể review trong Git. Nó cho biết Terraform cần liên kết đối tượng nào với địa chỉ nào khi apply.

## 2. Import block không tạo lại tài nguyên

Import không phải lệnh tạo resource mới. Nó không sao chép dữ liệu, không nhân bản tài nguyên và bản thân thao tác import không yêu cầu provider tạo một đối tượng mới trên cloud. Mục đích chính là ghi nhận mapping giữa địa chỉ Terraform và đối tượng đã tồn tại.

Tuy nhiên, plan sau import có thể đồng thời đề xuất cập nhật thuộc tính nếu cấu hình HCL khác với trạng thái thực tế. Vì vậy, cần đọc toàn bộ plan, không chỉ dòng thông báo import.

Ví dụ, bucket đang có versioning bật nhưng cấu hình HCL khai báo `versioning` tắt hoặc bỏ sót block cấu hình. Plan có thể đề xuất thay đổi sau khi nhập. Nếu apply plan đó, Terraform sẽ thực hiện cả những thay đổi được đề xuất bên cạnh việc ghi nhận resource vào state.

Nguyên tắc quan trọng:

- Import chỉ gắn một resource address với một đối tượng hiện có.
- Import không tự tạo đầy đủ cấu hình HCL tương ứng.
- Import không thay thế backup dữ liệu hoặc state.
- Import không tự bảo đảm cấu hình mới khớp với mọi thuộc tính hiện tại.
- Import không nên đưa cùng một đối tượng vào hai state đang được quản lý độc lập.

## 3. Cú pháp cơ bản của import block

Import block cơ bản có hai thuộc tính chính:

- `to`: địa chỉ resource trong cấu hình Terraform mà đối tượng hiện có sẽ được nhập vào.
- `id`: định danh mà provider sử dụng để tìm đối tượng thực tế.

Ví dụ với AWS S3 bucket:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-prod-logs"
}

import {
  to = aws_s3_bucket.logs
  id = "company-prod-logs"
}
```

Ở đây:

- `aws_s3_bucket.logs` là resource address.
- `company-prod-logs` là ID theo quy ước import của resource trong AWS provider.
- Terraform sẽ dùng provider tương ứng để tìm bucket và ghi mapping vào state khi import được apply.

Resource block cần mô tả tài nguyên sau khi nhập. Nếu cấu hình không khớp trạng thái hiện tại, plan có thể đề xuất cập nhật. Hãy tham khảo tài liệu import của đúng resource/provider để biết định dạng ID; không phải resource nào cũng dùng tên đơn giản.

## 4. Xác định resource address trong thuộc tính to

`to` phải chỉ tới địa chỉ resource hợp lệ trong cấu hình. Địa chỉ có thể là resource ở root module hoặc resource nằm bên trong module.

Ví dụ resource root:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-prod-logs"
}
```

Ví dụ resource bên trong child module:

```hcl
module "logging" {
  source = "./modules/logging"

  bucket_name = "company-prod-logs"
}

import {
  to = module.logging.aws_s3_bucket.this
  id = "company-prod-logs"
}
```

Địa chỉ chính xác phụ thuộc tên module block và tên resource trong module con. Nếu module có `for_each` hoặc `count`, địa chỉ phải chỉ rõ instance tương ứng, ví dụ:

```hcl
import {
  to = module.network["production"].aws_vpc.this
  id = "vpc-0123456789abcdef0"
}
```

Trước khi import resource trong module, xác nhận module source đã được cài bằng `terraform init` và địa chỉ resource thực sự tồn tại trong cấu hình đã tải.

## 5. Định dạng ID phụ thuộc vào provider và resource

Không có một quy tắc ID duy nhất cho tất cả resource. Mỗi provider quy định cách xác định đối tượng trong import documentation của resource tương ứng.

Ví dụ minh họa:

| Resource | ID import thường gặp | Lưu ý |
| --- | --- | --- |
| AWS S3 bucket | Tên bucket | Một số resource con cần ID hoặc tổ hợp khác. |
| AWS EC2 instance | Instance ID, ví dụ `i-...` | Phải thuộc đúng account và region. |
| AWS IAM role | Tên role | Kiểm tra partition/account và resource path nếu provider yêu cầu. |
| AWS VPC | VPC ID, ví dụ `vpc-...` | Cần chọn đúng region/account. |
| Azure resource | Có thể là Azure resource ID đầy đủ | Định dạng phụ thuộc loại resource và provider. |

Một số resource dùng composite ID gồm nhiều thành phần, chẳng hạn `project/name`, `region/name` hoặc các giá trị được nối bằng dấu phân cách. Không tự suy đoán bằng cách ghép tên; hãy lấy định dạng chính xác từ tài liệu provider đang dùng.

Khi nhập, xác minh ít nhất:

- Account, subscription hoặc project.
- Region, zone hoặc endpoint.
- Resource type và ID.
- Đối tượng có thực sự là tài nguyên muốn Terraform quản lý không.
- Đối tượng đã được quản lý trong state khác chưa.

## 6. Chọn provider hoặc provider alias

Nếu cấu hình có nhiều provider configuration, import block có thể khai báo `provider` để chỉ định provider dùng cho thao tác import.

Ví dụ:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "west"
  region = "us-west-2"
}

resource "aws_s3_bucket" "archive" {
  provider = aws.west
  bucket   = "company-west-archive"
}

import {
  provider = aws.west
  to       = aws_s3_bucket.archive
  id       = "company-west-archive"
}
```

Provider alias phải trỏ tới đúng account/region nơi tài nguyên tồn tại. Nếu bỏ qua alias, Terraform có thể dùng provider mặc định và không tìm thấy resource hoặc tìm nhầm một đối tượng có cùng tên ở môi trường khác.

Với resource nằm trong child module, cần bảo đảm module nhận provider configuration phù hợp qua `providers` map và import block dùng provider tương ứng khi cần.

## 7. Khai báo nhiều import bằng for_each

Terraform hỗ trợ `for_each` trong import block từ phiên bản 1.7. Tính năng này cho phép mô tả nhiều lần import có cùng cấu trúc bằng một tập khóa đã biết tại plan time.

Ví dụ nhập nhiều bucket:

```hcl
locals {
  existing_buckets = {
    logs    = "company-prod-logs"
    archive = "company-prod-archive"
  }
}

resource "aws_s3_bucket" "existing" {
  for_each = local.existing_buckets
  bucket   = each.value
}

import {
  for_each = local.existing_buckets
  to       = aws_s3_bucket.existing[each.key]
  id       = each.value
}
```

Terraform tạo các mapping:

| Key | Resource address | Import ID |
| --- | --- | --- |
| `logs` | `aws_s3_bucket.existing["logs"]` | `company-prod-logs` |
| `archive` | `aws_s3_bucket.existing["archive"]` | `company-prod-archive` |

Các khóa `for_each` phải biết tại plan time để Terraform xác định trước địa chỉ cần nhập. Với map, key tạo identity còn value có thể chứa ID; với set(string), mỗi phần tử đồng thời là key và value.

Không dùng danh sách ID chỉ biết sau apply để xác định các import instance. Hãy chuẩn bị inventory đầu vào ổn định và review danh sách địa chỉ/ID trước khi chạy plan.

## 8. Nhập resource có count hoặc for_each

Nếu resource block dùng `for_each`, import block phải ánh xạ đúng từng key. Ví dụ trên dùng cùng một map cho resource và import, giúp key trong state nhất quán.

Nếu resource dùng `count`, có thể chỉ định index trong `to`:

```hcl
resource "aws_instance" "legacy" {
  count         = 2
  ami           = var.ami_id
  instance_type = "t3.small"
}

import {
  to = aws_instance.legacy[0]
  id = "i-0123456789abcdef0"
}

import {
  to = aws_instance.legacy[1]
  id = "i-0fedcba9876543210"
}
```

Hãy xác minh mỗi index gắn với đúng đối tượng và dữ liệu đầu vào. Nếu thứ tự list thay đổi, địa chỉ index có thể đổi ý nghĩa; với các tài nguyên có identity riêng, `for_each` thường dễ quản lý hơn.

Không khai báo `count` trong import block. Khi cần nhiều import, dùng các block riêng hoặc `for_each` theo phiên bản Terraform hỗ trợ.

## 9. Quy trình plan và apply import block

Import block đi qua quy trình plan/apply thông thường. Một quy trình cơ bản:

1. Khai báo provider và xác thực quyền đọc tài nguyên.
2. Viết resource block mô tả tài nguyên đích.
3. Thêm import block với `to`, `id` và `provider` nếu cần.
4. Chạy `terraform init` để khởi tạo backend/provider/module.
5. Chạy `terraform validate` để kiểm tra cấu hình.
6. Chạy `terraform plan` và đọc toàn bộ kết quả.
7. Xác minh import target, ID, account/region và các thay đổi thuộc tính đi kèm.
8. Lưu saved plan nếu quy trình yêu cầu review/approval.
9. Apply đúng plan đã duyệt.
10. Kiểm tra state và chạy plan mới để xác nhận cấu hình đã hội tụ.

Ví dụ:

```bash
terraform init
terraform validate
terraform plan -out=import.tfplan
terraform show import.tfplan
terraform apply import.tfplan
```

Khi plan hiển thị import, kiểm tra địa chỉ đích và ID trước. Nếu cùng plan còn đề xuất update, replace hoặc destroy, cần hiểu rõ lý do. Không apply chỉ vì thấy import target đúng.

## 10. Đọc kết quả plan khi có import

Plan có thể hiển thị một hành động import cho resource:

```text
  # aws_s3_bucket.logs will be imported
    resource "aws_s3_bucket" "logs" {
      bucket = "company-prod-logs"
      # (other attributes omitted)
    }
```

Thông báo cho biết Terraform dự định ghi nhận resource hiện có tại địa chỉ `aws_s3_bucket.logs`. Nếu cấu hình HCL không khớp với thuộc tính provider đọc được, plan có thể hiển thị thêm hành động cập nhật.

Các tình huống cần phân biệt:

- **Import only:** đối tượng được thêm vào state, không có thay đổi hạ tầng khác được đề xuất.
- **Import và update:** đối tượng được nhập, đồng thời Terraform đề xuất chỉnh thuộc tính để khớp HCL.
- **Import và replacement:** một số thuộc tính cấu hình có thể buộc resource thay thế sau khi nhập; đây là rủi ro lớn cần điều tra.
- **Import không tìm thấy đối tượng:** ID, provider, account hoặc region có thể sai; plan có thể báo lỗi từ provider.

Không xem import và update là một thao tác giống nhau. Reviewer cần xác định phần nào chỉ ghi nhận state và phần nào sẽ gọi API để thay đổi tài nguyên.

## 11. Tạo cấu hình ban đầu bằng generate-config-out

Khi resource đã tồn tại nhưng chưa có HCL, Terraform có thể tạo bản nháp cấu hình bằng tùy chọn `-generate-config-out` trong `terraform plan` (Terraform 1.5 trở lên).

Ví dụ:

```hcl
import {
  to = aws_instance.imported
  id = "i-0123456789abcdef0"
}
```

Sau đó chạy:

```bash
terraform plan -generate-config-out=generated.tf
```

Terraform có thể ghi cấu hình resource được suy ra từ dữ liệu provider vào `generated.tf`. Đây là điểm khởi đầu để người vận hành hoàn thiện HCL.

Không xem file sinh tự động là cấu hình production hoàn chỉnh. Hãy review:

- Các thuộc tính bắt buộc và giá trị mặc định.
- Thuộc tính nào nên được cấu hình rõ ràng, thuộc tính nào có thể bỏ.
- Secret hoặc giá trị nhạy cảm có bị ghi ra file không.
- Các block lồng nhau, lifecycle và provider alias.
- Tên resource, input variables và module boundary.
- Những thuộc tính có thể gây update hoặc replacement khi plan lại.

Sau khi hoàn thiện generated configuration, chạy lại `terraform plan` và review. Nếu file đích đã tồn tại, Terraform không nên được phép ghi đè cấu hình hiện có một cách ngoài ý muốn; chọn đường dẫn đầu ra mới hoặc xử lý file theo quy trình review của nhóm.

## 12. Import vào module

Có thể nhập resource vào địa chỉ bên trong module nếu module đã được khai báo và resource address hợp lệ.

Ví dụ:

```hcl
module "database" {
  source = "./modules/database"

  database_name = "orders"
}

import {
  to = module.database.aws_db_instance.this
  id = "orders-db-instance"
}
```

Nếu module được gọi bằng `for_each`, địa chỉ cần có key:

```hcl
import {
  to = module.database["production"].aws_db_instance.this
  id = "orders-production-db"
}
```

Trước khi import, kiểm tra module source, phiên bản, input variables và provider mapping. Nếu resource block trong module dùng tên khác, `to` phải theo đúng địa chỉ thực tế, không theo tên dự đoán.

## 13. Import block và lệnh terraform import khác nhau

Terraform có hai cách phổ biến để nhập tài nguyên:

| Tiêu chí | `import` block | `terraform import` CLI |
| --- | --- | --- |
| Cách mô tả | Khai báo trong HCL | Thực hiện bằng lệnh với address và ID |
| Review | Có thể review cùng pull request và plan | Thường là thao tác trực tiếp của operator |
| Plan trước khi nhập | Có, qua `terraform plan` | Không có cùng quy trình plan import declarative |
| Apply | Dùng `terraform apply` để thực hiện import | Lệnh import ghi mapping vào state |
| Nhiều đối tượng | Có thể dùng nhiều block hoặc `for_each` | Thường gọi lệnh cho từng đối tượng |
| Cấu hình resource | Cần có resource block hoặc sinh cấu hình hỗ trợ | Không tự tạo HCL; người dùng phải hoàn thiện cấu hình |

`terraform import ADDRESS ID` vẫn hữu ích cho thao tác state theo quy trình thủ công hoặc trong các phiên bản/hoàn cảnh phù hợp. Với quy trình IaC cần review, import block giúp lưu ý định nhập ngay trong mã nguồn và xem tác động qua plan.

Không chạy cả import block và lệnh CLI cho cùng một đối tượng/địa chỉ. Điều đó có thể gây lỗi vì địa chỉ đã tồn tại trong state hoặc tạo ra quy trình khó kiểm soát.

## 14. Sau import: hoàn thiện cấu hình và state

Import thành công mới chỉ là bước đầu. Sau đó cần đưa HCL về trạng thái mô tả đúng tài nguyên và thống nhất với chính sách quản lý.

Quy trình sau import:

1. Dùng `terraform state list` để xác nhận resource address đã xuất hiện.
2. Dùng `terraform state show ADDRESS` để kiểm tra các thuộc tính provider ghi nhận.
3. Đối chiếu HCL với trạng thái thực tế và yêu cầu vận hành.
4. Bổ sung input variables, tags, encryption, network, IAM và lifecycle phù hợp.
5. Chạy `terraform plan` mới để xác định drift hoặc thay đổi còn lại.
6. Review mọi update, replacement hoặc destroy trước khi apply.
7. Xóa import block khỏi cấu hình sau khi hoàn tất nếu không cần giữ lại như hồ sơ; resource vẫn được quản lý trong state.
8. Ghi nhận nguồn gốc resource, ID, ngày import và người phê duyệt trong tài liệu vận hành.

Nếu giữ import block làm hồ sơ, bảo đảm cấu hình và state đã hoàn tất để block không tạo ra hành vi ngoài dự kiến ở các lần plan tiếp theo.

## 15. Tránh nhập trùng hoặc nhập nhầm resource

Mỗi đối tượng thực tế nên có một địa chỉ quản lý duy nhất trong state của một ranh giới quản lý. Không nhập cùng một cloud object vào nhiều root module/state độc lập chỉ để các nhóm cùng tham chiếu nó.

Trước khi import, xác minh:

- Resource chưa được quản lý ở địa chỉ khác trong cùng state.
- Resource không đang được một state khác quản lý với ownership độc quyền.
- ID thuộc đúng account/region/project.
- Resource address đích đúng module và instance.
- Không có pipeline khác đang thay đổi resource hoặc state trong lúc import.

Nếu tài nguyên đang được quản lý trong state khác, cần thực hiện quy trình chuyển ownership có kiểm soát, chẳng hạn loại bỏ mapping ở state nguồn và import vào state đích theo kế hoạch được review. Không tạo hai owner độc lập cho cùng một resource.

## 16. Bảo mật và kiểm soát thay đổi khi import

Import thường bắt đầu từ inventory của hạ tầng hiện có. Inventory có thể chứa tên nội bộ, account ID, endpoint, tag, metadata và thông tin nhạy cảm. Hãy xử lý theo chính sách bảo mật của tổ chức.

Thực hành phù hợp:

- Dùng danh tính chỉ đọc để khám phá resource trước khi import.
- Cấp quyền provider tối thiểu cần thiết cho thao tác đọc/import.
- Giới hạn quyền ghi backend và bảo vệ state vì state có thể chứa dữ liệu nhạy cảm.
- Review plan trước apply, đặc biệt khi import có update hoặc replacement.
- Backup state trước các đợt import lớn hoặc thao tác chuyển ownership.
- Dùng state locking để ngăn thao tác đồng thời.
- Ghi audit trail về resource address, ID, provider, môi trường và commit cấu hình.

Không đưa access key, password hoặc token vào import ID nếu provider không yêu cầu theo tài liệu chính thức. Nếu ID có chứa thông tin nhạy cảm, bảo vệ plan, log và file cấu hình tương ứng.

## 17. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `Cannot import non-existent remote object` | ID sai, sai provider/account/region hoặc resource không còn tồn tại | Xác minh ID qua API và chọn đúng provider configuration. |
| Resource address không hợp lệ | Sai tên resource, module path, index hoặc key | Đối chiếu địa chỉ trong cấu hình và state address syntax. |
| Resource đã tồn tại trong state | Địa chỉ đích đã được quản lý | Kiểm tra `terraform state list`; không import trùng. |
| Import thành công nhưng plan đề xuất update lớn | HCL không khớp trạng thái thực tế | Hoàn thiện cấu hình và review thuộc tính trước apply. |
| Plan đề xuất replacement ngay sau import | Thuộc tính immutable hoặc cấu hình khác biệt | Xác minh nguyên nhân; không apply nếu chưa có kế hoạch thay thế. |
| Import vào sai region/account | Provider mặc định hoặc alias sai | Chỉ định đúng provider alias và xác minh cloud identity. |
| `for_each` import báo unknown key | Tập khóa chưa biết ở plan time | Dùng inventory có khóa ổn định và biết trước. |
| Generated config quá lớn hoặc có thuộc tính không mong muốn | Provider trả về nhiều thuộc tính và giá trị mặc định | Review, tối giản và tổ chức lại cấu hình bằng variables/module. |
| Import trùng resource ở hai state | Không xác định ownership trước khi nhập | Dừng một luồng, xác định owner duy nhất và chuyển mapping có kiểm soát. |

## 18. Quy trình import có kiểm soát

Một quy trình tổng thể nên chia thành các bước:

1. **Inventory:** liệt kê resource hiện có, ID, account/region, owner và dependency.
2. **Ownership check:** xác nhận resource chưa được state khác quản lý hoặc có kế hoạch chuyển ownership được phê duyệt.
3. **Configuration:** viết resource block và import block với địa chỉ, ID và provider chính xác.
4. **Initialization:** chạy `terraform init` và xác minh backend/workspace đúng.
5. **Plan:** tạo plan, đọc import actions và mọi thay đổi đi kèm.
6. **Review:** kiểm tra identity, quyền, dữ liệu, replacement, downtime và tác động chi phí.
7. **Approval:** lấy phê duyệt theo môi trường và mức độ quan trọng.
8. **Apply:** apply đúng saved plan đã review.
9. **Reconcile:** kiểm tra state, hoàn thiện HCL và chạy plan mới.
10. **Record:** lưu thông tin import, nguồn gốc, người thực hiện và kết quả xác minh.

Với số lượng resource lớn, chia import thành các nhóm theo dependency hoặc service boundary. Nhập theo từng đợt giúp phát hiện sai mapping sớm và giảm phạm vi ảnh hưởng nếu có lỗi.

## 19. Bài thực hành

Tạo lab bằng `terraform_data` để hiểu cách import block gắn resource address với ID. Resource này thường được tạo bởi Terraform, vì vậy bài thực hành có thể dùng một state lab ban đầu rồi mô phỏng việc tiếp nhận mapping trong một working directory khác. Không dùng state production.

Ví dụ cấu hình đích:

```hcl
terraform {
  required_version = ">= 1.5.0"
}

resource "terraform_data" "existing" {
  input = {
    name = "legacy-service"
  }
}

import {
  to = terraform_data.existing
  id = "existing-terraform-data-id"
}
```

Thực hiện:

1. Đọc tài liệu provider/resource để hiểu định dạng ID import.
2. Tạo một resource lab ở working directory nguồn và ghi nhận ID trong state.
3. Chuẩn bị working directory đích riêng, resource block và import block tương ứng theo hướng dẫn import của resource đang thực hành.
4. Chạy `terraform init`, `terraform validate` và `terraform plan`; đọc địa chỉ đích và ID.
5. Quan sát plan để phân biệt import với thay đổi thuộc tính sau import.
6. Thực hiện apply trong lab khi đã xác nhận state/backend đúng.
7. Dùng `terraform state list` và `terraform state show` để kiểm tra mapping.
8. Chỉnh HCL để khớp trạng thái mong muốn, chạy plan lần nữa.
9. Mô tả cách dùng `for_each` để nhập nhiều bucket hoặc instance từ inventory có sẵn.
10. Dùng `terraform destroy` chỉ trong các state lab do bạn sở hữu để dọn tài nguyên thử nghiệm.

Với resource provider cụ thể, thay ví dụ `terraform_data` bằng resource có quy trình import được tài liệu provider hỗ trợ. Không giả định mọi resource đều có cùng định dạng ID hoặc hành vi import.

## Tự kiểm tra

- `import` block liên kết những thành phần nào?
- Vì sao import không tự tạo hoặc sao chép tài nguyên thực tế?
- Thuộc tính `to` khác `id` như thế nào?
- Khi nào cần chỉ định provider alias trong import block?
- Vì sao định dạng ID phải tra theo tài liệu của từng resource/provider?
- `for_each` trong import block được hỗ trợ từ Terraform phiên bản nào và key cần đáp ứng điều kiện gì?
- Làm thế nào để nhập resource nằm trong module instance?
- `-generate-config-out` giúp gì và vì sao kết quả cần review?
- Import block khác `terraform import` CLI ở quy trình review ra sao?
- Vì sao phải chạy plan sau khi import và kiểm tra mọi update/replacement?
- Tại sao không nên quản lý cùng một resource trong hai state độc lập?
