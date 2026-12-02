# Nhãn chủ sở hữu, môi trường và mục đích để phân bổ chi phí

Infrastructure as Code (IaC) giúp tạo và thay đổi hạ tầng một cách nhất quán, nhưng để quản lý chi phí hiệu quả, nhóm còn cần biết tài nguyên nào thuộc về ai, phục vụ môi trường nào và được tạo ra cho mục đích gì. Một tài khoản cloud có thể chứa hàng trăm máy ảo, database, bucket, volume, IP và dịch vụ dùng chung. Nếu các tài nguyên không có thông tin phân loại nhất quán, báo cáo billing thường chỉ cho thấy chi phí theo dịch vụ, region hoặc loại tài nguyên; nhóm khó xác định đội nào chịu trách nhiệm và khoản chi nào phục vụ sản phẩm nào.

Tags hoặc labels cung cấp metadata để liên kết tài nguyên với chủ sở hữu, môi trường và mục đích sử dụng. Khi được thiết kế và áp dụng nhất quán trong IaC, chúng tạo nền tảng cho cost allocation, showback, chargeback, theo dõi chi phí và trách nhiệm vận hành.

Nhãn không tự đo mức tiêu thụ và không thay thế dữ liệu billing. Chúng là chiều phân loại để hệ thống chi phí nhóm và phân bổ các khoản sử dụng. Muốn có báo cáo đáng tin cậy, tổ chức cần chuẩn hóa taxonomy, gắn nhãn đúng lúc tạo tài nguyên, kiểm tra độ bao phủ, kết nối với dữ liệu billing và xử lý các khoản dùng chung hoặc chưa được gắn nhãn.

## 1. Vì sao cần phân bổ chi phí?

Cloud billing thường ghi nhận mức sử dụng theo dịch vụ, tài khoản, region, SKU hoặc loại tài nguyên. Những chiều này hữu ích cho đội nền tảng nhưng chưa trả lời đầy đủ các câu hỏi quản trị:

- Dịch vụ hoặc sản phẩm nào đang tạo ra chi phí?
- Đội nào sở hữu và chịu trách nhiệm tối ưu tài nguyên?
- Bao nhiêu chi phí phục vụ production, staging hoặc development?
- Một cụm tài nguyên được dùng cho workload nào?
- Chi phí nào là chi phí dùng chung và cần phân bổ theo quy tắc?
- Tài nguyên nào chưa có chủ sở hữu hoặc không còn được sử dụng?

Phân bổ chi phí (cost allocation) gắn các dòng chi phí với đơn vị chịu trách nhiệm như team, product, application, project hoặc cost center. Dữ liệu đó hỗ trợ:

- **Showback:** cung cấp báo cáo chi phí cho đội sử dụng để họ nhìn thấy mức tiêu thụ.
- **Chargeback:** phân bổ hoặc tính chi phí vào ngân sách của đơn vị chịu trách nhiệm theo quy tắc tài chính.
- **Cost optimization:** xác định workload có chi phí cao, tài nguyên nhàn rỗi hoặc môi trường phát triển vượt ngân sách.
- **Budgeting và forecasting:** so sánh chi phí thực tế với ngân sách và dự báo.
- **Governance:** phát hiện tài nguyên thiếu owner, sai môi trường hoặc không tuân thủ quy ước.

Tags giúp trả lời “chi phí thuộc về ai và phục vụ việc gì”; dữ liệu billing vẫn là nguồn xác định mức tiêu thụ và số tiền.

## 2. Ba nhãn cốt lõi: owner, environment và purpose

Ba chiều cơ bản nên có mặt trên phần lớn tài nguyên có thể gắn nhãn:

| Nhãn | Ý nghĩa | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|---|
| `owner` | Nhóm hoặc đơn vị chịu trách nhiệm vận hành và chi phí | `team-platform`, `team-data` | Ai chịu trách nhiệm? |
| `environment` | Môi trường vòng đời của tài nguyên | `dev`, `test`, `staging`, `prod` | Tài nguyên phục vụ môi trường nào? |
| `purpose` | Workload, sản phẩm hoặc chức năng mà tài nguyên hỗ trợ | `customer-api`, `analytics`, `artifact-storage` | Tài nguyên được dùng để làm gì? |

Ba nhãn này cần có định nghĩa rõ:

### Owner

`owner` nên đại diện cho một nhóm hoặc đơn vị ổn định, không nên phụ thuộc vào tên cá nhân. Ví dụ `team-platform` bền vững hơn `alice@example.com`, vì nhân sự có thể chuyển nhóm hoặc rời tổ chức trong khi trách nhiệm của dịch vụ vẫn tồn tại.

Giá trị owner cần ánh xạ được tới danh mục nhóm hoặc hệ thống quản lý dịch vụ. Nếu dùng mã nhóm như `team-042`, cần có nguồn dữ liệu cho phép tra cứu nhóm đó và người liên hệ hiện tại.

### Environment

`environment` nên dùng tập giá trị được kiểm soát. Ví dụ: `dev`, `test`, `staging`, `prod`, `sandbox`. Tránh các biến thể tự phát như `production`, `prd`, `live` và `prod1` nếu chúng cùng chỉ một môi trường.

Nếu tổ chức có nhiều vùng production hoặc nhiều loại sandbox, hãy mô hình hóa chi tiết ở nhãn khác như `region`, `environment_tier` hoặc `workspace`; không nên tạo quá nhiều giá trị gần nghĩa cho một trường.

### Purpose

`purpose` mô tả workload hoặc mục đích nghiệp vụ cụ thể. Giá trị như `customer-api`, `data-warehouse` hoặc `build-runner` hữu ích hơn `server` hay `storage`, vì loại tài nguyên đã thể hiện đó là máy chủ hoặc lưu trữ.

Purpose nên ổn định đủ lâu để phân tích chi phí theo thời gian. Khi workload đổi tên hoặc được thay thế, cần có quy tắc chuyển đổi để báo cáo lịch sử không bị chia nhỏ ngoài ý muốn.

## 3. Bổ sung các chiều phân loại cần thiết

Ba nhãn cốt lõi thường chưa đủ cho báo cáo tài chính và vận hành. Có thể bổ sung:

| Nhãn | Mục đích | Ví dụ |
|---|---|---|
| `cost_center` | Ánh xạ đến mã ngân sách hoặc đơn vị tài chính | `CC-2040` |
| `application` | Nhóm tài nguyên thuộc ứng dụng nào | `checkout` |
| `service` | Tên dịch vụ hoặc capability | `payments-api` |
| `project` | Mã dự án hoặc chương trình | `migration-2026` |
| `managed_by` | Công cụ hoặc quy trình quản lý | `terraform` |
| `data_classification` | Mức phân loại dữ liệu để hỗ trợ governance | `internal`, `confidential` |
| `lifecycle` | Vòng đời hoặc thời hạn của tài nguyên | `temporary`, `persistent` |

Không cần gắn mọi nhãn vào mọi loại tài nguyên. Hãy xác định nhãn bắt buộc theo nhóm tài nguyên và nhu cầu báo cáo. Một taxonomy quá lớn làm tăng chi phí duy trì và tạo nhiều giá trị trống; taxonomy quá nhỏ lại không đủ để phân tích.

## 4. Thiết kế taxonomy nhất quán

Taxonomy là bộ quy tắc chung cho tên khóa, giá trị, định dạng và ý nghĩa của nhãn. Trước khi triển khai, cần thống nhất:

1. Tên khóa và cách viết, ví dụ dùng chữ thường và dấu gạch dưới.
2. Ý nghĩa chính xác của từng nhãn.
3. Nhãn nào bắt buộc, tùy chọn hoặc chỉ áp dụng cho một số loại tài nguyên.
4. Danh sách giá trị được phép hoặc nguồn chuẩn để tra cứu.
5. Ai được quyền tạo giá trị mới và phê duyệt thay đổi taxonomy.
6. Cách xử lý tài nguyên cũ, tài nguyên dùng chung và ngoại lệ.
7. Cách giữ ổn định dữ liệu khi team, cost center hoặc product đổi tên.

Ví dụ quy ước:

```text
owner              = team-platform
environment        = prod
purpose            = customer-api
cost_center        = CC-2040
application        = checkout
managed_by         = terraform
data_classification = confidential
```

Không nên trộn `Owner`, `owner`, `team_owner` và `owner_team` cho cùng một ý nghĩa. Tên khóa có thể phân biệt chữ hoa/chữ thường tùy nền tảng và công cụ billing; thống nhất một dạng giúp tránh dữ liệu bị chia thành nhiều nhóm.

Giá trị nên ngắn, ổn định, không chứa khoảng trắng hoặc ký tự không cần thiết nếu hệ thống báo cáo có giới hạn. Cần kiểm tra giới hạn độ dài, số lượng tag và ký tự hợp lệ theo từng nền tảng.

## 5. Tags và labels trên các nền tảng cloud

Các nền tảng dùng thuật ngữ và phạm vi hỗ trợ khác nhau:

- **AWS:** nhiều tài nguyên hỗ trợ tags dạng key-value. Người dùng có thể định nghĩa cost allocation tags và cần kích hoạt các tag phù hợp trong hệ thống Billing/Cost Management trước khi dùng chúng trong báo cáo chi phí.
- **Microsoft Azure:** tags có thể được gắn vào nhiều resource và resource group. Azure Policy có thể yêu cầu hoặc kế thừa tag trong những trường hợp được cấu hình; việc kế thừa và dữ liệu cost management cần được thiết lập phù hợp.
- **Google Cloud:** labels được hỗ trợ trên nhiều loại tài nguyên và có thể xuất hiện trong dữ liệu billing cho những dịch vụ/tài nguyên được hỗ trợ. Google Cloud tags có mục đích và cơ chế khác labels, thường dùng cho quản trị và điều kiện policy.

Không nên giả định mọi tài nguyên của mọi dịch vụ đều hỗ trợ cùng một bộ tags/labels hoặc tự động kế thừa từ resource cha. Cần kiểm tra hỗ trợ theo loại tài nguyên, provider version và dịch vụ billing cụ thể.

Tags và labels thường có thể được đọc bởi người có quyền xem metadata tài nguyên, xuất hiện trong API, log hoặc báo cáo chi phí. Không lưu password, token, private key, dữ liệu cá nhân hoặc thông tin nhạy cảm vào tag value.

## 6. Đưa nhãn vào mã Terraform

Một cách phổ biến là xây dựng bộ nhãn chuẩn từ input của module, sau đó truyền vào resource hoặc module con. Ví dụ:

```hcl
variable "owner" {
  description = "Nhóm chịu trách nhiệm vận hành tài nguyên"
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.owner)) > 0
    error_message = "owner phải có giá trị và không được để trống."
  }
}

variable "environment" {
  description = "Môi trường triển khai"
  type        = string
  nullable    = false

  validation {
    condition     = contains(["dev", "test", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, test, staging hoặc prod."
  }
}

variable "purpose" {
  description = "Workload hoặc mục đích của tài nguyên"
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.purpose)) > 0
    error_message = "purpose phải mô tả workload hoặc mục đích sử dụng."
  }
}

variable "cost_center" {
  description = "Mã cost center được tổ chức phê duyệt"
  type        = string
  nullable    = false
}

variable "additional_tags" {
  description = "Nhãn bổ sung không thay thế các nhãn bắt buộc"
  type        = map(string)
  default     = {}
}

locals {
  required_tags = {
    owner       = var.owner
    environment = var.environment
    purpose     = var.purpose
    cost_center = var.cost_center
    managed_by  = "terraform"
  }

  common_tags = merge(
    var.additional_tags,
    local.required_tags
  )
}

resource "aws_s3_bucket" "artifacts" {
  bucket = "example-artifacts-bucket"
  tags   = local.common_tags
}
```

Trong `merge()`, các map đứng sau có quyền ưu tiên khi trùng khóa. Ví dụ này đặt `required_tags` sau `additional_tags`, nên caller không thể ghi đè `owner`, `environment`, `purpose`, `cost_center` hoặc `managed_by` bằng map bổ sung.

Ví dụ chỉ minh họa cấu trúc nhãn; tên bucket thực tế cần đáp ứng quy tắc của S3 và phải được tạo duy nhất theo phạm vi dịch vụ.

## 7. Áp dụng nhãn ở cấp provider và module

Với AWS provider, có thể cấu hình `default_tags` để thêm nhãn chung cho các resource được provider hỗ trợ:

```hcl
provider "aws" {
  region = var.region

  default_tags {
    tags = local.common_tags
  }
}
```

Cách này giảm lặp lại và giúp nhiều resource nhận cùng bộ nhãn mặc định. Tuy nhiên, `default_tags` không tự bảo đảm mọi loại resource đều hỗ trợ tags. Resource cụ thể có thể có hành vi riêng; tag khai báo trực tiếp ở resource có thể ghi đè giá trị mặc định theo quy tắc provider. Cần kiểm tra tài liệu provider và plan thực tế.

Đối với module dùng chung, có thể truyền `common_tags` như một input:

```hcl
module "application" {
  source      = "../../modules/application"
  environment = var.environment
  common_tags = local.common_tags
}
```

Module con cần khai báo biến nhận map và gắn nhãn vào các resource hỗ trợ. Không nên giả định truyền map vào module sẽ tự động gắn nhãn lên tất cả tài nguyên bên trong; module phải chủ động áp dụng nó.

## 8. Gắn nhãn ngay khi tạo tài nguyên

Để dữ liệu billing có thể phân loại từ đầu, nên gắn nhãn trong cấu hình tạo tài nguyên thay vì đợi đến khi tài nguyên đã chạy. Một số dịch vụ ghi nhận chi phí ngay khi resource được tạo; tag thêm sau có thể không phân loại lại toàn bộ dữ liệu sử dụng trước đó.

Những điểm cần kiểm tra:

- Resource chính có nhận tags không?
- Volume, disk, snapshot, network interface hoặc resource phụ có hỗ trợ tag riêng không?
- Dịch vụ được quản lý có tạo tài nguyên con mà không kế thừa tag không?
- Resource group, project hoặc subscription có cơ chế kế thừa thực sự hay chỉ hỗ trợ policy bổ sung tag?
- Có thao tác nào tạo resource ngoài Terraform khiến tag bị thiếu không?

Tag propagation không đồng nhất giữa các nền tảng và loại tài nguyên. Cần kiểm tra từng nhóm resource quan trọng và không dựa vào giả định rằng tag của resource cha luôn xuất hiện trên mọi chi phí của resource con.

## 9. Kết nối tags với dữ liệu billing

Việc khai báo tag trong IaC chưa đủ để tag xuất hiện trong báo cáo tài chính. Thường cần cấu hình thêm ở hệ thống billing:

1. Xác định tag key được dùng làm chiều phân bổ.
2. Kích hoạt hoặc đưa tag vào dữ liệu cost allocation nếu nền tảng yêu cầu.
3. Cấu hình billing export hoặc cost management dataset.
4. Kiểm tra tag có xuất hiện trong dòng chi phí của resource hỗ trợ hay không.
5. Xây dựng mapping từ tag value sang team, product hoặc cost center.
6. Đặt quy tắc xử lý tài nguyên thiếu tag và chi phí dùng chung.
7. Đối chiếu báo cáo với tổng hóa đơn để phát hiện chi phí chưa được phân loại.

Quá trình cập nhật dữ liệu billing có thể có độ trễ. Khả năng phân bổ tag còn phụ thuộc loại dịch vụ, loại usage record, thời điểm gắn tag và cấu hình billing. Không nên kết luận tag không hoạt động chỉ từ một dòng chi phí mới tạo hoặc một lần export chưa hoàn tất.

## 10. Phân bổ chi phí trực tiếp và chi phí dùng chung

Chi phí trực tiếp có thể được nhóm theo `owner`, `environment`, `purpose` hoặc `cost_center` khi dòng billing mang đủ metadata.

Ví dụ:

- Máy chủ chỉ phục vụ `customer-api` có thể được phân bổ trực tiếp cho product hoặc team sở hữu API.
- Database chỉ phục vụ workload analytics có thể được phân bổ cho nhóm data.
- Tài nguyên dev và staging có thể được báo cáo riêng để nhóm thấy chi phí môi trường ngoài production.

Chi phí dùng chung cần quy tắc phân bổ riêng. Ví dụ, NAT gateway, shared network, logging platform, build runner hoặc monitoring cluster có thể phục vụ nhiều đội. Có thể phân bổ theo một driver có thể đo lường:

```text
Chi phí phân bổ cho team
  = Chi phí shared pool
    × Mức sử dụng của team
    / Tổng mức sử dụng của các team
```

Driver có thể là lưu lượng mạng, số request, vCPU-hours, dung lượng lưu trữ, số pipeline phút hoặc tỷ trọng đã được tài chính phê duyệt. Nếu không có số đo đáng tin cậy, tổ chức có thể dùng tỷ lệ cố định nhưng cần ghi rõ giả định và thời điểm rà soát.

Không nên gắn toàn bộ shared resource cho một team chỉ vì team đó tạo tài nguyên. `owner` của shared service có thể là đội vận hành, trong khi chi phí sử dụng cần được phân bổ cho các consumer. Hai khái niệm ownership và cost beneficiary có thể khác nhau; cần mô hình hóa rõ trong quy tắc báo cáo.

## 11. Phát hiện tài nguyên thiếu hoặc sai nhãn

Độ chính xác của cost allocation phụ thuộc vào độ bao phủ và chất lượng tag. Một báo cáo có thể phân bổ sai nếu:

- Resource thiếu `owner`, `environment` hoặc `purpose`.
- Giá trị không thuộc taxonomy được duyệt, ví dụ `prd` thay vì `prod`.
- Một resource có tag owner của team cũ sau khi chuyển giao.
- Resource con không có tag dù resource cha đã có.
- Nhãn được sửa sau khi phát sinh chi phí và dữ liệu lịch sử không được cập nhật tương ứng.
- Resource dùng chung bị gán cho một consumer duy nhất.

Có thể kiểm tra bằng nhiều lớp:

- Validation trong module để yêu cầu biến bắt buộc.
- Policy as Code trên plan để từ chối resource thiếu nhãn hoặc dùng giá trị không hợp lệ.
- Cloud policy hoặc admission control để kiểm tra tài nguyên tạo ngoài Terraform.
- Báo cáo định kỳ về untagged resources và giá trị không thuộc danh mục.
- Đối chiếu owner với catalog dịch vụ hoặc danh mục nhóm.

Không phải mọi tài nguyên đều hỗ trợ tags. Báo cáo kiểm tra cần phân biệt resource không hỗ trợ tag với resource đáng lẽ phải có tag nhưng đang thiếu. Nếu gộp hai trường hợp, nhóm có thể tạo nhiều cảnh báo sai hoặc bỏ qua lỗ hổng thực sự.

## 12. Policy kiểm tra nhãn trong Terraform plan

Policy có thể kiểm tra các resource thay đổi trong plan trước khi apply. Một quy tắc có thể yêu cầu các tag bắt buộc:

```rego
package terraform.tags

required := {"owner", "environment", "purpose", "cost_center"}

deny[msg] {
  some i
  rc := input.resource_changes[i]
  rc.change.actions[_] == "create"
  tags := object.get(rc.change.after, "tags", {})
  missing := {key | key := required[_]; object.get(tags, key, "") == ""}
  count(missing) > 0
  msg := sprintf("%s thiếu tag bắt buộc: %v", [rc.address, missing])
}
```

Đây là ví dụ minh họa logic Rego; cần kiểm tra schema JSON plan, kiểu dữ liệu tags và cách xử lý giá trị unknown/null theo phiên bản Terraform/provider. Policy thực tế cần xem cả update, replace, resource có tag nằm trong thuộc tính khác và các loại resource có cấu trúc tag riêng.

Policy cũng cần có danh sách ngoại lệ có kiểm soát cho resource không hỗ trợ tag hoặc có lý do không thể gắn nhãn. Ngoại lệ cần owner, lý do, phạm vi và thời hạn; không nên thêm một điều kiện bỏ qua chung cho toàn bộ loại resource mà không đánh giá.

## 13. Bảo đảm nhãn không chứa dữ liệu nhạy cảm

Tags thường hiển thị trong console, API, inventory, log và dữ liệu billing. Vì vậy, không dùng chúng để lưu:

- Password, API token, access key hoặc private key.
- Dữ liệu cá nhân như tên đầy đủ, email hoặc số điện thoại nếu không có yêu cầu và kiểm soát phù hợp.
- Nội dung khách hàng, thông tin giao dịch hoặc dữ liệu bí mật.
- Thông tin nội bộ có thể tạo rủi ro khi bị hiển thị rộng rãi.

Ưu tiên mã team hoặc mã cost center thay cho thông tin cá nhân. Tag `owner=team-platform` thường phù hợp hơn tag chứa địa chỉ email cá nhân. Tag `purpose=customer-api` mô tả workload mà không tiết lộ dữ liệu người dùng.

## 14. Duy trì nhãn trong vòng đời tài nguyên

Metadata có thể trở nên lỗi thời khi tổ chức đổi tên team, chuyển dịch vụ hoặc thay đổi môi trường. Cần quản lý vòng đời nhãn như một phần của quản trị cấu hình:

1. Tạo taxonomy và công bố chủ sở hữu của từng nhãn.
2. Gắn nhãn khi tạo resource và truyền nhãn qua module.
3. Kiểm tra tag coverage trong CI/CD và sau triển khai.
4. Đồng bộ giá trị owner/cost center với danh mục tổ chức.
5. Khi chuyển giao resource, cập nhật owner và thông tin phân bổ cùng thay đổi IaC.
6. Khi tài nguyên hết vòng đời, dọn resource và đóng các ngoại lệ tag liên quan.
7. Rà soát định kỳ giá trị không còn được dùng hoặc bị trùng nghĩa.

Nếu thay đổi taxonomy, cần có quy trình chuyển đổi để báo cáo các kỳ trước và sau vẫn có thể so sánh. Ví dụ, khi `team-platform` tách thành hai nhóm, cần xác định thời điểm hiệu lực và cách ánh xạ chi phí lịch sử; không nên đổi nhãn tùy tiện khiến dữ liệu cũ mất ý nghĩa.

## 15. Quy trình triển khai cost allocation bằng IaC

Một quy trình thực tế có thể gồm:

1. **Xác định mục tiêu:** chọn đơn vị cần phân bổ như team, application, environment hoặc cost center.
2. **Thiết kế taxonomy:** thống nhất key, value, quy tắc bắt buộc và nguồn dữ liệu chuẩn.
3. **Thiết kế module:** nhận nhãn bắt buộc dưới dạng input và truyền đến resource con.
4. **Áp dụng mặc định có kiểm soát:** dùng provider default tags khi phù hợp và bổ sung nhãn cho resource không được kế thừa.
5. **Kiểm tra trong CI:** validate input, chạy policy và hiển thị resource thiếu tag.
6. **Triển khai:** tạo tài nguyên với nhãn ngay từ đầu.
7. **Kích hoạt billing metadata:** cấu hình cost allocation tags, labels hoặc billing export tùy nền tảng.
8. **Đối chiếu dữ liệu:** kiểm tra tỷ lệ chi phí được phân loại và khoản chưa gắn nhãn.
9. **Phân bổ shared cost:** chọn driver, ghi lại phương pháp và tránh tính trùng.
10. **Báo cáo và cải tiến:** cung cấp showback/chargeback, theo dõi ngoại lệ và cập nhật taxonomy.

```mermaid
flowchart TD
    A[Taxonomy: owner, environment, purpose] --> B[Input và module IaC]
    B --> C[Policy kiểm tra tag trong plan]
    C --> D[Apply tài nguyên có nhãn]
    D --> E[Cloud tags/labels và billing export]
    E --> F[Cost allocation dataset]
    F --> G[Phân bổ direct và shared cost]
    G --> H[Showback / chargeback / budget]
    H --> I[Rà soát untagged và taxonomy]
    I --> A
```

## 16. Ví dụ phân bổ chi phí theo team và môi trường

Giả sử một tổ chức có ba nhóm: `team-platform`, `team-commerce` và `team-data`. Mỗi tài nguyên được gắn `owner`, `environment`, `purpose` và `cost_center`.

| Owner | Environment | Purpose | Cost center | Chi phí trực tiếp minh họa/tháng |
|---|---|---|---|---:|
| `team-platform` | `prod` | `shared-observability` | `CC-1000` | 1.200 USD |
| `team-commerce` | `prod` | `customer-api` | `CC-2040` | 2.400 USD |
| `team-commerce` | `dev` | `customer-api` | `CC-2040` | 300 USD |
| `team-data` | `prod` | `analytics` | `CC-3050` | 1.600 USD |

Chi phí observability 1.200 USD là shared pool. Nếu các nhóm consumer có tỷ lệ sử dụng đo được lần lượt là 50%, 30% và 20%, chi phí được phân bổ theo driver:

| Nhóm consumer | Tỷ lệ sử dụng | Shared cost được phân bổ |
|---|---:|---:|
| `team-platform` | 50% | 600 USD |
| `team-commerce` | 30% | 360 USD |
| `team-data` | 20% | 240 USD |

Nhóm platform có thể vừa là owner của dịch vụ observability vừa là consumer. Báo cáo cần tách chi phí vận hành dịch vụ với chi phí sử dụng của các đội khác để không tính trùng. Các con số chỉ minh họa cách tính; phương pháp driver cần được tài chính và các đội liên quan phê duyệt.

## 17. Những sai lầm thường gặp

- **Chỉ gắn `Name`:** tên tài nguyên không đủ để xác định owner, môi trường và mục đích.
- **Dùng giá trị tự do:** `prod`, `production`, `prd` làm cùng một nhóm bị chia nhỏ trong báo cáo.
- **Gắn owner là cá nhân:** dữ liệu nhanh lỗi thời khi nhân sự thay đổi.
- **Giả định tag tự kế thừa:** resource con hoặc dịch vụ được quản lý có thể không nhận tag của resource cha.
- **Chỉ gắn tag sau khi triển khai:** chi phí phát sinh trước đó có thể không được phân loại như mong muốn.
- **Tin provider default tags bao phủ mọi resource:** một số resource không hỗ trợ hoặc có quy tắc riêng.
- **Dùng tag để lưu secret hoặc dữ liệu cá nhân:** metadata có thể được hiển thị rộng và xuất vào billing.
- **Không kích hoạt tag trong hệ thống billing:** tag có trên resource nhưng không xuất hiện như chiều phân bổ trong báo cáo.
- **Gán toàn bộ shared cost cho owner của tài nguyên:** owner và consumer có thể là hai đơn vị khác nhau.
- **Không rà soát untagged resources:** chi phí chưa phân loại bị bỏ qua hoặc dồn vào một nhóm chung.

## 18. Những điểm cần ghi nhớ

- `owner` xác định nhóm chịu trách nhiệm; `environment` xác định môi trường; `purpose` xác định workload hoặc mục đích.
- Bổ sung `cost_center`, `application`, `service` và `managed_by` khi có nhu cầu quản trị rõ ràng.
- Dùng taxonomy thống nhất về key, value, kiểu chữ và danh mục được phép.
- Gắn nhãn ngay khi tạo tài nguyên và truyền qua module IaC.
- Provider default tags và cơ chế kế thừa không bao phủ mọi loại resource; cần kiểm tra độ bao phủ.
- Kích hoạt hoặc cấu hình tag/label trong hệ thống billing để sử dụng làm chiều cost allocation.
- Phân biệt chi phí trực tiếp với shared cost và công bố driver phân bổ.
- Kiểm tra untagged resources, giá trị sai taxonomy và owner đã lỗi thời.
- Không đưa secret hoặc dữ liệu cá nhân vào tag/label.
- Duy trì taxonomy và nhãn trong toàn bộ vòng đời tài nguyên, team và sản phẩm.

Nhãn owner, environment và purpose tạo ngữ cảnh cần thiết để biến dữ liệu billing thành thông tin có thể hành động. Khi taxonomy được chuẩn hóa, áp dụng ngay trong IaC, kiểm tra tự động và liên kết đúng với dữ liệu billing, tổ chức có thể phân bổ chi phí rõ ràng hơn, xác định trách nhiệm và ưu tiên tối ưu hóa theo từng đội, môi trường và workload.
