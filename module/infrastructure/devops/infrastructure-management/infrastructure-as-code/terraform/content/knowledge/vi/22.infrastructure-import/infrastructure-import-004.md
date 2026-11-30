# Sử dụng terraform import và kiểm tra state sau thao tác

Khi một tài nguyên đã tồn tại trên cloud nhưng chưa được Terraform quản lý, có thể đưa tài nguyên đó vào state bằng quy trình import. Import liên kết một đối tượng thực tế với một resource address trong cấu hình Terraform. Sau khi import, Terraform có thể theo dõi và lập kế hoạch thay đổi tài nguyên đó trong các lần plan/apply tiếp theo.

Import không tạo lại tài nguyên trên nền tảng và cũng không tự viết đầy đủ HCL mô tả tài nguyên. Người vận hành phải xác định đúng resource type, địa chỉ, ID theo quy tắc của provider, chuẩn bị cấu hình tương ứng và kiểm tra state sau thao tác. Nếu cấu hình không phản ánh trạng thái thực tế, plan tiếp theo có thể đề xuất cập nhật hoặc thay thế tài nguyên vừa import.

## 1. Import giải quyết tình huống nào?

Import thường được dùng khi:

- Một tài nguyên được tạo thủ công trên cloud console và cần đưa vào quản lý bằng Terraform.
- Tổ chức tiếp nhận hạ tầng do nhóm khác tạo trước đó.
- Một tài nguyên đã tồn tại nhưng state hiện tại chưa theo dõi.
- Cần chuyển quyền quản lý từ quy trình thủ công sang Infrastructure as Code.
- Một tài nguyên bị mất mapping khỏi state nhưng vẫn tồn tại trên nền tảng và cần được quản lý lại.

Ví dụ, một VPC đã được tạo trước đó với ID vpc-0123456789abcdef0. Nhóm muốn Terraform quản lý VPC này thay vì tạo VPC mới. Quy trình import sẽ liên kết ID đó với địa chỉ aws_vpc.main trong state của root module.

Import không phải cách di chuyển resource giữa hai địa chỉ đã được quản lý trong cùng state. Khi chỉ đổi địa chỉ mà đối tượng vẫn là một resource được quản lý, hãy xem xét moved block hoặc state move. Import phù hợp khi đối tượng chưa được quản lý tại địa chỉ đích trong state.

## 2. Ba thành phần phải xác định trước khi import

Trước khi thực hiện, cần xác định chính xác:

1. **Resource type:** provider resource nào đại diện cho đối tượng thực tế, ví dụ aws_vpc, aws_s3_bucket hoặc azurerm_resource_group.
2. **Resource address:** vị trí Terraform sẽ lưu đối tượng, ví dụ aws_vpc.main hoặc module.network.aws_vpc.main.
3. **Import ID:** định danh mà provider yêu cầu để tìm đối tượng, có thể là ID đơn, tên, ARN hoặc chuỗi ghép nhiều trường.

Import ID không có định dạng chung cho mọi provider. Một số resource dùng ID do cloud cấp; resource khác dùng tên, ARN, project/region kết hợp với ID hoặc chuỗi có nhiều thành phần. Hãy đọc tài liệu import của đúng resource type và provider version đang dùng.

| Thành phần | Ví dụ | Cần xác minh |
|---|---|---|
| Resource type | aws_vpc | Provider source và resource type có đúng đối tượng không? |
| Resource address | aws_vpc.main | Địa chỉ này đã được khai báo và chưa có object khác trong state chưa? |
| Import ID | vpc-0123456789abcdef0 | Provider yêu cầu ID, ARN, tên hay composite ID? |
| Provider configuration | aws.production | Credential, account và region có trỏ tới đúng nơi chứa resource không? |
| State destination | Backend key/workspace hiện tại | Có đang thao tác trên đúng môi trường và state không? |

## 3. Chuẩn bị resource configuration trước khi import

Với lệnh CLI terraform import, resource block tương ứng phải tồn tại trong cấu hình. Ví dụ:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name        = "shared-network"
    Environment = "production"
  }
}
~~~

Resource block xác định địa chỉ aws_vpc.main. Các thuộc tính cần được điền theo trạng thái thực tế và yêu cầu của provider. Không nên đoán CIDR, tag, encryption setting hoặc thuộc tính quan trọng từ tên resource.

Lệnh CLI import không tự sinh cấu hình HCL. Nếu chỉ thêm resource block rỗng hoặc khai báo sai thuộc tính, import có thể thành công nhưng plan sau đó đề xuất thay đổi không mong muốn. Hãy thu thập thông tin thực tế từ cloud inventory/API hoặc tài liệu của nhóm sở hữu trước khi hoàn thiện cấu hình.

Một số thuộc tính có thể là computed hoặc optional; không nhất thiết phải gán tất cả giá trị provider hiển thị trong state vào HCL. Hãy khai báo các thuộc tính cần thiết để mô tả trạng thái mong muốn và tuân thủ schema của provider.

## 4. Kiểm tra backend, workspace và provider trước khi import

Import ghi mapping vào state hiện tại, vì vậy phải xác minh đúng root module, backend, workspace, provider configuration và danh tính cloud:

~~~bash
terraform init
terraform workspace show
terraform workspace list
terraform providers
~~~

Nếu dùng remote backend, kiểm tra cấu hình backend và quyền truy cập state. Nếu dùng nhiều workspace, xác nhận workspace đích trước khi import. Nếu dùng provider alias hoặc assume role, xác minh danh tính thực tế có quyền đọc resource trong đúng account/project/subscription và region.

Không dựa vào tên thư mục hoặc tên workspace để suy ra account. Với AWS, có thể dùng data source aws_caller_identity trong cấu hình để xác nhận account ID; với nền tảng khác, dùng cơ chế xác minh identity tương ứng. Chỉ tiếp tục khi đối tượng thực tế và state destination khớp với kế hoạch.

## 5. Sao lưu state và kiểm soát thao tác đồng thời

Trước khi thay đổi state, hãy tạo bản sao theo quy trình backend. Với state mà Terraform CLI có thể đọc:

~~~bash
terraform state pull > state-before-import.json
~~~

File backup có thể chứa password, token, connection string và dữ liệu nhạy cảm khác. Lưu ở vị trí được mã hóa, giới hạn quyền truy cập và không commit vào Git hoặc log CI/CD. Với remote backend, bật versioning/snapshot nếu dịch vụ hỗ trợ và biết cách khôi phục.

Import là thao tác ghi state. Backend có hỗ trợ locking sẽ khóa state trong quá trình thực hiện để ngăn writer khác thao tác đồng thời. Không tắt locking để né lock conflict. Nếu một pipeline khác đang apply trên cùng state, chờ pipeline đó hoàn tất rồi mới import.

## 6. Import bằng lệnh terraform import

Cú pháp cơ bản:

~~~bash
terraform import ADDRESS ID
~~~

Ví dụ import một VPC:

~~~bash
terraform import aws_vpc.main vpc-0123456789abcdef0
~~~

Terraform gọi provider để đọc đối tượng theo ID và ghi thông tin của đối tượng vào state tại địa chỉ aws_vpc.main. Lệnh không tạo VPC mới, không thay đổi CIDR hoặc tags trên cloud và không tự cập nhật HCL.

Với resource nằm trong module:

~~~bash
terraform import module.network.aws_vpc.main vpc-0123456789abcdef0
~~~

Resource block phải tồn tại tại module path tương ứng. Nếu module nhận input từ root module, hãy bảo đảm các biến và provider configuration cần thiết đã được cung cấp.

Sau khi lệnh thành công, state đã có mapping nhưng công việc chưa kết thúc. Cần xem state, so sánh cấu hình với trạng thái thực tế và chạy plan để xác định Terraform có đề xuất thay đổi nào không.

## 7. Import resource dùng count hoặc for_each

Nếu resource có nhiều instance, địa chỉ đích phải chỉ rõ instance cần import:

~~~bash
terraform import 'aws_instance.worker[0]' i-0123456789abcdef0
terraform import 'aws_instance.service["api"]' i-0abcdef1234567890
~~~

Với module instance:

~~~bash
terraform import 'module.application["production"].aws_instance.web' i-0123456789abcdef0
~~~

Dấu ngoặc và key là một phần của resource address. Hãy giữ nguyên địa chỉ đầy đủ khi sao chép từ cấu hình hoặc terraform state list. Dùng dấu nháy quanh địa chỉ để shell không diễn giải dấu ngoặc vuông hoặc dấu nháy kép bên trong key.

Nếu import vào index/key chưa được cấu hình, Terraform có thể báo địa chỉ không tồn tại hoặc cấu hình không khớp. Hãy tạo đúng phần tử count/for_each trong HCL trước khi import.

## 8. Chọn provider alias khi import

Resource có thể sử dụng provider configuration có alias. Cần bảo đảm resource block và provider mapping trỏ tới đúng account/region trước khi import.

~~~hcl
provider "aws" {
  alias  = "production"
  region = "ap-southeast-1"
}

resource "aws_s3_bucket" "logs" {
  provider = aws.production
  bucket   = "company-production-logs"
}
~~~

Lệnh CLI import dùng provider configuration gắn với resource trong cấu hình. Nếu alias, credential hoặc region sai, provider có thể không tìm thấy đối tượng hoặc đọc nhầm một resource khác có tên tương tự. Hãy xác minh identity trước khi chạy lệnh.

Với child module cần provider alias, root module phải truyền cấu hình qua providers map và child module khai báo configuration_aliases nếu cần. Import address phải chỉ đúng module instance trong root module đang thao tác.

## 9. Import bằng import block trong HCL

Terraform hỗ trợ import block khai báo ngay trong cấu hình. Cách này phù hợp khi muốn đưa thao tác import vào pull request để review cùng HCL:

~~~hcl
import {
  to = aws_vpc.main
  id = "vpc-0123456789abcdef0"
}

resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name = "shared-network"
  }
}
~~~

Sau khi khai báo, chạy:

~~~bash
terraform plan
terraform apply
~~~

Plan hiển thị hành động import dự kiến để review. Apply thực hiện import và cập nhật state. Import block không tạo tài nguyên mới trên cloud; nó hướng dẫn Terraform gắn đối tượng hiện hữu vào resource address đã chỉ định.

Import block được hỗ trợ từ Terraform 1.5.0. Với phiên bản cũ hơn, cần dùng CLI import hoặc nâng Terraform CLI theo quy trình tương thích. Sau khi import hoàn tất, có thể giữ import block như một phần lịch sử cấu hình hoặc loại bỏ theo quy ước dự án; việc giữ block không làm Terraform nhập lại resource đã được quản lý.

## 10. Tạo cấu hình ban đầu bằng -generate-config-out

Khi chưa có resource block, import block có thể kết hợp với tùy chọn sinh cấu hình:

~~~hcl
import {
  to = aws_instance.legacy
  id = "i-0123456789abcdef0"
}
~~~

~~~bash
terraform plan -generate-config-out=generated.tf
~~~

Terraform có thể tạo HCL ban đầu cho resource được import mà chưa có cấu hình. Tính năng này hữu ích khi tiếp nhận resource có nhiều thuộc tính, nhưng cấu hình sinh ra cần được review và chỉnh sửa:

- Loại bỏ thuộc tính computed hoặc giá trị chỉ đọc không cần khai báo.
- Kiểm tra default và thuộc tính có thể gây replacement.
- Chuẩn hóa tags, naming và biến đầu vào theo module.
- Bảo đảm không đưa secret hoặc dữ liệu nhạy cảm vào version control.
- Kiểm tra provider version và schema đang dùng.

Không apply chỉ vì cấu hình được sinh tự động. Hãy đọc HCL, chạy validate và xem plan lại sau khi chỉnh sửa để xác nhận Terraform không đề xuất thay đổi ngoài mục tiêu import.

## 11. Import nhiều tài nguyên bằng for_each

Import block hỗ trợ for_each từ Terraform 1.7.0, cho phép mô tả nhiều lần import trong một cấu trúc khai báo:

~~~hcl
locals {
  existing_buckets = {
    logs    = "company-production-logs"
    archive = "company-production-archive"
  }
}

import {
  for_each = local.existing_buckets
  to       = aws_s3_bucket.existing[each.key]
  id       = each.value
}

resource "aws_s3_bucket" "existing" {
  for_each = local.existing_buckets
  bucket   = each.value
}
~~~

Ví dụ dùng cùng một map để xác định import ID và resource instance key. Hãy kiểm tra resource address, ID và điều kiện uniqueness trước khi plan. Mỗi đối tượng thực tế phải được liên kết với một địa chỉ đích duy nhất.

Nếu phiên bản Terraform chưa hỗ trợ for_each trong import block, hãy dùng các import block riêng hoặc CLI import theo từng địa chỉ. Không dùng một resource address cho nhiều ID.

## 12. Kiểm tra state sau import bằng terraform state list

Sau khi import thành công, liệt kê state:

~~~bash
terraform state list
~~~

Kết quả cần có địa chỉ vừa import, ví dụ:

~~~text
aws_vpc.main
aws_security_group.web
module.network.aws_subnet.private[0]
~~~

Nếu không thấy địa chỉ, kiểm tra:

- Lệnh import có chạy thành công trong đúng root module không?
- Backend và workspace có đúng state destination không?
- Resource address có đúng module path/index/key không?
- Có đang xem state ở workspace hoặc backend khác không?

terraform state list chỉ hiển thị địa chỉ đang lưu trong state. Nó không xác minh mọi thuộc tính trên cloud và không tự refresh state.

## 13. Xem thuộc tính đã lưu bằng terraform state show

Dùng địa chỉ vừa import để xem chi tiết:

~~~bash
terraform state show aws_vpc.main
~~~

Với instance có key:

~~~bash
terraform state show 'aws_instance.service["api"]'
~~~

Đối chiếu các thuộc tính quan trọng như:

- ID hoặc ARN của resource.
- Account/project/subscription và region.
- CIDR, subnet, security group và quan hệ mạng.
- Tags, name và thuộc tính định danh.
- Encryption, retention, versioning hoặc policy liên quan dữ liệu.
- Endpoint, connection metadata và thuộc tính được ứng dụng sử dụng.

terraform state show đọc dữ liệu đã lưu trong state, không tự gọi provider để refresh. Nếu resource thay đổi ngoài Terraform sau import, đầu ra có thể chưa phản ánh trạng thái mới nhất. Dùng plan để refresh và kiểm tra drift.

State có thể chứa dữ liệu nhạy cảm. Không dán nguyên đầu ra vào ticket/chat công khai hoặc log CI; chỉ chia sẻ các thuộc tính cần thiết sau khi che giá trị bí mật.

## 14. Chạy plan để kiểm tra cấu hình sau import

Sau khi import, chạy:

~~~bash
terraform plan
~~~

Plan là bước quan trọng để xác nhận HCL mô tả đúng resource thực tế. Kết quả lý tưởng cho resource vừa import là không có thay đổi ngoài dự kiến. Nếu plan đề xuất update, replacement hoặc destroy, hãy xác định nguyên nhân trước khi apply.

| Kết quả plan | Ý nghĩa có thể gặp | Việc cần làm |
|---|---|---|
| No changes | HCL và trạng thái được refresh phù hợp | Xác nhận resource đã được quản lý như mong muốn |
| Update tại chỗ | Một hoặc nhiều thuộc tính HCL khác thực tế | Xác định giá trị nào là nguồn chuẩn và cập nhật HCL nếu cần |
| Replacement | Thuộc tính bất biến hoặc provider yêu cầu tạo lại | Không apply vội; đánh giá dữ liệu, kết nối và downtime |
| Destroy | Resource address không còn trong cấu hình hoặc cấu hình/state không khớp | Kiểm tra resource block, module path và ownership |
| Drift notice | Resource thay đổi ngoài Terraform | Xác định thay đổi có được chấp nhận hay cần khôi phục |
| Unknown values | Provider/dependency chưa xác định được giá trị trong plan | Kiểm tra input, data source và dependency |

Nếu mục tiêu chỉ là đưa resource vào state, không nên apply một plan có hành động thay đổi hạ tầng mà chưa được review. Sửa HCL để mô tả đúng trạng thái hiện tại rồi tạo plan mới.

## 15. Phân biệt import với create, refresh và state move

| Thao tác | Mục đích | Tác động chính |
|---|---|---|
| terraform apply với resource mới | Tạo hạ tầng theo HCL | Tạo đối tượng trên nền tảng và ghi state |
| terraform import ADDRESS ID | Gắn đối tượng hiện hữu vào địa chỉ state | Ghi mapping vào state; không tạo resource mới |
| import block + apply | Khai báo import có thể review trong HCL | Ghi mapping vào state khi apply |
| terraform plan | Refresh và lập kế hoạch thay đổi | Không thực thi thay đổi hạ tầng |
| terraform state mv hoặc moved block | Đổi địa chỉ quản lý của đối tượng đã có trong state | Di chuyển mapping trong state |
| terraform state rm | Bỏ mapping khỏi state | Ngừng theo dõi đối tượng; không xóa đối tượng trên cloud |

Không dùng import để chuyển một resource đang được quản lý từ địa chỉ A sang địa chỉ B trong cùng state nếu moved block hoặc state move là cách phù hợp hơn. Không dùng state rm để xử lý drift hoặc lỗi plan mà chưa hiểu hậu quả: resource sẽ vẫn tồn tại nhưng Terraform không còn quản lý mapping đó.

## 16. Tránh import trùng một đối tượng vào nhiều địa chỉ

Một đối tượng thực tế nên được quản lý bởi một resource address trong một state tại một thời điểm. Nếu cùng ID được import vào hai địa chỉ hoặc hai state, cả hai cấu hình có thể cùng tác động một resource. State locking không ngăn xung đột giữa các state độc lập.

Trước khi import, hãy kiểm tra:

1. Đối tượng đã có trong state hiện tại chưa?
2. Nhóm hoặc root module khác có đang quản lý đối tượng đó không?
3. Có một state cũ hoặc backend khác đang sở hữu resource không?
4. Có kế hoạch chuyển giao ownership được phê duyệt không?

Nếu cần chuyển quyền quản lý giữa hai state, lập quy trình riêng: dừng pipeline liên quan, backup state nguồn/đích, gỡ mapping khỏi nguồn và import vào đích theo thứ tự có kiểm soát, rồi xác minh cả hai plan. Không để hai root module cùng apply trong thời gian chuyển giao.

## 17. Import resource có ID ghép hoặc quy tắc riêng

Không phải mọi provider resource đều dùng ID đơn giản. Một số resource yêu cầu composite ID gồm nhiều thành phần như project, region, resource group, parent ID hoặc tên. Một số provider có cú pháp import thay đổi theo phiên bản.

Ví dụ về dạng ID minh họa:

~~~text
projects/example-project/regions/asia-southeast1/instances/example-instance
~~~

Đây chỉ là chuỗi minh họa cấu trúc đường dẫn, không phải cú pháp áp dụng cho mọi resource. Hãy dùng đúng định dạng được ghi trong tài liệu import của resource type. Không tự ghép ID từ các thuộc tính nhìn thấy trên console nếu provider yêu cầu định dạng khác.

Với resource có quan hệ cha/con, có thể phải import parent trước hoặc bảo đảm parent đã tồn tại trong cấu hình/state. Đọc tài liệu provider để biết resource có thể import độc lập hay cần một tập tài nguyên liên quan.

## 18. Lỗi thường gặp và cách xử lý

| Lỗi/tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Resource configuration not found | Chưa khai báo resource block hoặc sai module path | Tạo đúng resource block và address trước khi dùng CLI import |
| Cannot import non-existent remote object | ID sai, provider alias sai hoặc region/account không đúng | Xác minh ID và danh tính provider |
| Resource already managed by Terraform | Địa chỉ hoặc object đã tồn tại trong state | Kiểm tra state list; không import trùng |
| Import thành công nhưng plan đề xuất update | HCL không khớp trạng thái thực tế | Đối chiếu state show và tài nguyên; cập nhật cấu hình mong muốn |
| Plan đề xuất replacement | Thuộc tính bất biến hoặc cấu hình sai | Kiểm tra ForceNew/schema và đánh giá rủi ro trước apply |
| Không thấy resource trong state list | Import vào backend/workspace khác | Xác minh thư mục, backend, workspace và chạy list đúng nơi |
| Import ID không hợp lệ | Provider yêu cầu composite ID hoặc format riêng | Đọc import documentation của đúng resource/provider version |
| State lock conflict | Pipeline khác đang ghi cùng state | Chờ thao tác kết thúc; không tắt locking để vượt qua |
| Import vào sai module instance | Thiếu index/key hoặc module path | Sao chép địa chỉ đầy đủ từ cấu hình và kiểm tra plan |

## 19. Quy trình import có kiểm soát

Một quy trình phù hợp cho môi trường dùng chung:

1. Xác định owner hiện tại và xác nhận resource chưa được state khác quản lý.
2. Thu thập ID, account/project/subscription, region và thuộc tính thực tế.
3. Chọn root module, backend key, workspace và provider identity đích.
4. Backup state và xác minh cơ chế restore.
5. Khai báo resource block cùng provider configuration chính xác.
6. Chọn CLI import hoặc import block theo yêu cầu review/version.
7. Thực hiện import trong thời gian không có writer khác trên cùng state.
8. Chạy terraform state list và terraform state show để xác minh mapping/thuộc tính.
9. Chạy terraform plan, phân tích mọi update, replacement hoặc destroy.
10. Điều chỉnh HCL để phản ánh trạng thái mong muốn và tạo plan mới.
11. Chỉ apply các thay đổi tiếp theo khi đã review và phê duyệt.
12. Ghi lại resource address, import ID, state destination và owner trong hồ sơ vận hành.

## 20. Thực hành tốt

Hãy coi import là thao tác chuyển một tài nguyên hiện hữu vào phạm vi quản lý của Terraform. Xác minh resource type, ID, provider identity, address và state destination trước khi thực hiện. Backup state, giữ locking và kiểm tra quyền sở hữu để tránh import trùng.

Sau import, luôn đọc state list và state show, sau đó chạy plan để so sánh HCL với trạng thái thực tế. Không coi import thành công là bằng chứng cấu hình đã đúng; provider có thể đã ghi nhận resource nhưng HCL vẫn thiếu hoặc sai thuộc tính. Review mọi hành động update, replacement và destroy trước khi apply.

Khi dùng import block, đưa thao tác vào version control và review cùng cấu hình. Khi dùng CLI import, ghi lại lệnh, ID và địa chỉ đích. Với cả hai cách, state phải được kiểm tra sau thao tác và cấu hình cần được hoàn thiện để Terraform quản lý resource ổn định qua các lần triển khai tiếp theo.
