# Điều chỉnh cấu hình để plan không thay đổi ngoài mong muốn sau import

**Chương: Nhập hạ tầng có sẵn**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi đưa một tài nguyên đang tồn tại vào Terraform, thao tác import chỉ thiết lập mối liên hệ giữa resource address trong cấu hình và đối tượng thực tế. Nó không tự tạo ra một cấu hình HCL hoàn chỉnh, cũng không bảo đảm lần plan tiếp theo sẽ không đề xuất thay đổi.

Sau import, Terraform so sánh cấu hình mong muốn với thuộc tính đọc được từ provider và dữ liệu đã ghi nhận trong state. Nếu HCL bỏ sót một thuộc tính có giá trị thực tế khác với mặc định của provider, khai báo sai giá trị, dùng nhầm provider configuration hoặc gắn đối tượng vào sai resource address, plan có thể đề xuất update hoặc replacement ngoài ý muốn.

Mục tiêu của bài học là giúp người vận hành điều chỉnh HCL sau import để mô tả chính xác hạ tầng cần quản lý, nhận diện các thay đổi mà plan đề xuất và chỉ apply khi tác động đã được hiểu rõ.

## 1. Import chỉ tạo binding, không tự đồng bộ cấu hình

Terraform quản lý một tài nguyên thông qua ba thành phần:

- **Configuration:** HCL mô tả trạng thái mong muốn.
- **State:** ghi nhận binding giữa resource address và đối tượng thực tế, cùng thuộc tính Terraform đã biết.
- **Remote object:** tài nguyên thực tế trên nền tảng cloud hoặc hệ thống đích.

Import gắn một remote object đã tồn tại vào một địa chỉ resource trong state. Sau đó, plan đọc trạng thái từ provider và so sánh với HCL.

~~~text
Tài nguyên đã tồn tại
        |
        v
Import vào resource address
        |
        v
Terraform State ghi binding
        |
        v
Provider refresh thuộc tính thực tế
        |
        v
So sánh HCL với trạng thái thực tế
        |
        v
Plan: no-op, update hoặc replacement
~~~

Vì vậy, import thành công không đồng nghĩa cấu hình đã chính xác. Một resource có thể đã nằm trong state nhưng plan vẫn đề xuất nhiều thay đổi. Đây là bước bình thường trong quá trình đưa hạ tầng hiện hữu vào quản lý, và cần được xử lý trước khi apply.

## 2. Phân biệt import bằng CLI và import block

Terraform hỗ trợ hai cách phổ biến để import resource.

### 2.1. Lệnh terraform import

Lệnh CLI import một đối tượng vào địa chỉ đã khai báo trong cấu hình:

~~~bash
terraform import aws_vpc.main vpc-0123456789abcdef0
~~~

Resource block phải tồn tại trong cấu hình và provider phải có khả năng tìm đối tượng theo import ID. Lệnh import CLI cập nhật state; nó không tạo resource trên cloud và cũng không tự sinh đầy đủ HCL cho mọi thuộc tính.

Sau khi import, cần kiểm tra state và chạy plan:

~~~bash
terraform state show aws_vpc.main
terraform plan
~~~

### 2.2. Import block

Với Terraform hỗ trợ import block, có thể khai báo ý định import trong HCL:

~~~hcl
import {
  to = aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
~~~

Import block cho phép Terraform đưa thao tác import vào execution plan. Khi review plan, người vận hành có thể thấy resource sẽ được import và những thay đổi cấu hình nào còn được đề xuất. Apply kế hoạch đã review sẽ thực hiện import và cập nhật state.

Import block được hỗ trợ từ Terraform 1.5.0. Một số khả năng bổ sung, chẳng hạn import với for_each, phụ thuộc phiên bản Terraform cụ thể; hãy kiểm tra tài liệu phiên bản đang sử dụng.

Dù dùng cách nào, mục tiêu sau import vẫn giống nhau: mỗi remote object được gắn với đúng một resource instance trong state, và HCL mô tả đúng trạng thái mà nhóm muốn quản lý.

## 3. Khảo sát tài nguyên trước khi viết HCL

Không nên đoán cấu hình chỉ từ tên resource hoặc từ một vài thuộc tính nhìn thấy trên console. Trước khi import, hãy thu thập thông tin cần thiết từ API, console, CLI của nền tảng hoặc hệ thống inventory.

Thông tin nên khảo sát:

- Resource ID và loại tài nguyên.
- Account, project, subscription hoặc tenant sở hữu tài nguyên.
- Region, zone hoặc endpoint.
- Các thuộc tính cấu hình có thể quản lý.
- Tag, label, policy và metadata.
- Quan hệ với subnet, security group, network, disk hoặc tài nguyên khác.
- Thuộc tính do dịch vụ tự sinh hoặc chỉ đọc.
- Các thay đổi ngoài Terraform đang diễn ra.
- Quyền của provider identity dùng để import và refresh.

Ví dụ, khi import một VPC, cần biết CIDR, DNS support, DNS hostnames, tenancy, tags và account/region chính xác. Chỉ biết VPC ID là chưa đủ để viết cấu hình mong muốn.

Hãy phân biệt trạng thái hiện tại với trạng thái mục tiêu. Nếu nhóm muốn tiếp tục giữ nguyên tài nguyên, HCL cần phản ánh các giá trị hiện tại có ý nghĩa quản lý. Nếu nhóm chủ đích muốn thay đổi một thuộc tính sau import, plan phải thể hiện đúng thay đổi đã được dự kiến và phê duyệt.

## 4. Chọn đúng resource address trước khi import

Import cần gắn remote object vào đúng địa chỉ Terraform. Địa chỉ có thể nằm ở root module, trong module con hoặc là một instance có khóa.

Ví dụ địa chỉ:

| Trường hợp | Resource address |
|---|---|
| Resource trong root module | **aws_vpc.main** |
| Resource trong module | **module.network.aws_vpc.main** |
| Resource dùng count | **aws_instance.worker[0]** |
| Resource dùng for_each | **aws_subnet.private["app_a"]** |
| Resource trong module có khóa | **module.region["ap-southeast-1"].aws_vpc.main** |

Nếu resource dùng for_each, khóa nên ổn định và phản ánh danh tính logic. Đổi khóa sau import có thể làm Terraform xem instance cũ đã biến mất và instance mới cần được tạo.

Ví dụ import vào một module instance:

~~~hcl
import {
  to = module.network.aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
~~~

Địa chỉ đích phải khớp với resource block thực tế. Nếu import vào sai address, Terraform có thể không tìm được cấu hình hoặc sau đó đề xuất tạo thêm resource ở address khác.

Không import cùng một remote object vào nhiều resource address hoặc nhiều state độc lập. Một đối tượng nên có một chủ sở hữu Terraform rõ ràng.

## 5. Viết resource block phản ánh thuộc tính thực tế

Sau khi xác định address, viết resource block với những input mà provider cần để quản lý tài nguyên. Không phải mọi thuộc tính hiển thị trong state đều phải khai báo trong HCL.

Ví dụ một VPC đã tồn tại:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block           = "10.140.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "platform-production"
    Environment = "production"
    ManagedBy   = "Terraform"
  }
}

import {
  to = aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
~~~

Các giá trị trong ví dụ là dữ liệu minh họa. Khi áp dụng cho VPC thật, phải thay chúng bằng CIDR, DNS settings và tags đã khảo sát từ chính đối tượng đó hoặc bằng trạng thái mục tiêu đã được phê duyệt.

Nếu VPC thực tế có DNS support tắt, nhưng HCL khai báo true, plan có thể đề xuất bật DNS support. Nếu CIDR cấu hình khác CIDR thực tế, provider có thể đề xuất replacement vì CIDR của VPC không thể thay đổi theo cách update thông thường. Vì vậy, cần xác minh từng thuộc tính có ảnh hưởng lớn trước khi apply.

## 6. Phân biệt thuộc tính cấu hình và thuộc tính computed

State có thể chứa nhiều thuộc tính hơn những gì người vận hành cần khai báo. Provider schema thường có các nhóm thuộc tính:

- **Required:** phải được cấu hình để tạo resource.
- **Optional:** người dùng có thể khai báo hoặc để provider áp dụng hành vi mặc định.
- **Computed:** provider hoặc dịch vụ trả về; người dùng không trực tiếp đặt giá trị.
- **Optional + Computed:** có thể nhận giá trị từ cấu hình hoặc được provider quyết định nếu bỏ trống, tùy schema.

Ví dụ, resource có thể có ID, ARN, creation timestamp, DNS name hoặc trạng thái do dịch vụ tạo. Đây thường là computed attributes. Không cố gắng gán các giá trị đó vào HCL nếu provider không cho phép.

Ngược lại, những thuộc tính như CIDR, kích thước, encryption setting, policy hoặc tags có thể là input có ý nghĩa quản lý. Nếu bỏ qua một input quan trọng, provider có thể áp dụng default khác với giá trị đang có trên remote object.

Hãy đọc tài liệu resource của đúng provider version đang được khóa. Không suy luận rằng thuộc tính computed trong state có thể được chuyển nguyên văn thành cấu hình HCL.

## 7. Cẩn trọng với default của provider và dịch vụ

Một nguyên nhân phổ biến gây plan ngoài ý muốn là cấu hình bỏ trống thuộc tính trong khi giá trị thực tế khác với default mà provider sử dụng.

Ví dụ:

- Resource hiện tại bật encryption, nhưng HCL bỏ qua thuộc tính encryption và provider mặc định khác.
- Resource có DNS support tắt, trong khi provider hoặc dịch vụ mặc định bật.
- Một thuộc tính timeout, retention hoặc deletion protection có giá trị hiện tại khác với default.
- Tags hiện có được quản lý một phần bởi provider-level default tags.

Sau import, hãy so sánh giá trị thực tế với default của đúng provider version. Với thuộc tính có tác động bảo mật, chi phí hoặc khả năng sẵn sàng, nên khai báo tường minh nếu đó là một phần của desired state.

Không khai báo tường minh mọi thuộc tính một cách máy móc. Chỉ đưa vào HCL những thuộc tính cần thiết để thể hiện hợp đồng quản lý và tránh phụ thuộc vào default thay đổi giữa các phiên bản provider.

## 8. Xử lý tags và provider default_tags

Tags thường là nguồn tạo ra các thay đổi nhỏ nhưng lặp lại sau import. Provider có thể hỗ trợ tags mặc định ở provider configuration và resource có thể khai báo tags riêng.

Ví dụ:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"

  default_tags {
    tags = {
      ManagedBy = "Terraform"
      Team      = "platform"
    }
  }
}

resource "aws_vpc" "main" {
  cidr_block = "10.140.0.0/16"

  tags = {
    Name        = "platform-production"
    Environment = "production"
  }
}
~~~

Giá trị effective tags có thể là kết quả kết hợp giữa provider default tags và resource tags theo quy tắc của provider. Khi import, cần so sánh tags thực tế, tags khai báo trong resource và tags mặc định ở provider.

Không dùng thuộc tính tổng hợp hoặc computed như **tags_all** để thay thế input **tags** nếu schema của provider quy định khác. Hãy tham chiếu tài liệu provider version hiện tại để biết thuộc tính nào được cấu hình và thuộc tính nào chỉ phản ánh kết quả sau khi hợp nhất.

Nếu một hệ thống khác chịu trách nhiệm quản lý một nhóm tag, hãy xác định rõ quyền sở hữu. Tránh để Terraform và công cụ khác liên tục ghi đè tags của nhau.

## 9. Đọc plan sau import

Plan cho biết Terraform dự kiến làm gì khi cấu hình được áp dụng. Sau import, cần đọc kỹ từng resource và từng thuộc tính thay đổi.

Các ký hiệu thường gặp trong plan:

| Ký hiệu | Ý nghĩa |
|---|---|
| **+** | Tạo resource |
| **~** | Cập nhật tại chỗ |
| **-** | Xóa resource |
| **-/+** | Xóa rồi tạo lại resource |
| **+/-** | Tạo mới trước rồi xóa resource cũ khi lifecycle cho phép |
| **<=** | Đọc data source |

Mục tiêu khi import một resource hiện hữu và muốn giữ nguyên nó thường là plan không đề xuất thay đổi ngoài ý muốn. Nếu plan hiển thị import action cùng với update hoặc replacement, cần hiểu rõ từng thay đổi trước khi apply.

Ví dụ plan có thể cho thấy:

~~~text
  # aws_vpc.main will be imported
    id = "vpc-0123456789abcdef0"

  # aws_vpc.main will be updated in-place
  ~ enable_dns_hostnames = false -> true
~~~

Điều này cho biết Terraform dự kiến import VPC rồi bật DNS hostnames. Nếu mục tiêu là giữ nguyên hiện trạng, cần sửa HCL để phản ánh giá trị false. Nếu thay đổi true là chủ đích, cần đánh giá tác động và phê duyệt riêng.

Không xem một plan có nhiều dòng màu xanh hoặc ít thay đổi là an toàn theo mặc định. Cần review cả replacement, destroy, update, thay đổi IAM, encryption, network access và dữ liệu nhạy cảm.

## 10. Phân biệt no-op, update và replacement

Sau import, plan có thể thuộc một trong ba nhóm chính:

### 10.1. No-op

Terraform đã biết resource, provider refresh không phát hiện khác biệt cần điều chỉnh và HCL khớp với desired state. Đây là kết quả mong đợi nếu mục tiêu là tiếp nhận tài nguyên mà không thay đổi nó.

### 10.2. Update tại chỗ

Provider có thể cập nhật thuộc tính mà không thay thế resource. Ví dụ một số tags, description hoặc setting có API update. Dù không replacement, thay đổi vẫn có thể ảnh hưởng vận hành.

### 10.3. Replacement

Provider yêu cầu tạo resource mới và xóa resource cũ khi một thuộc tính không thể cập nhật tại chỗ hoặc thay đổi địa chỉ/state khiến Terraform xem đó là resource khác.

Replacement có thể gây downtime, mất địa chỉ IP, đổi endpoint, gián đoạn kết nối hoặc mất dữ liệu tùy loại resource. Không apply replacement chỉ để làm plan sạch.

## 11. Nhận diện nguyên nhân plan đề xuất replacement

Các nguyên nhân thường gặp:

- HCL khai báo khác một thuộc tính bất biến hoặc yêu cầu replacement theo schema provider.
- Resource import vào sai account, region hoặc provider configuration.
- Import vào sai resource address.
- Khóa for_each hoặc chỉ số count không khớp.
- Resource trong module bị đổi tên hoặc đổi đường dẫn.
- Provider version thay đổi cách xử lý một thuộc tính.
- Default của provider khác với cấu hình thực tế.
- Một thuộc tính bị bỏ trống và provider tính lại theo default.
- Resource đã bị thay đổi ngoài Terraform sau khi khảo sát.

Trong plan, chú ý các ghi chú như **forces replacement**, **must be replaced** hoặc dấu **-/+**. Đọc thuộc tính cụ thể gây replacement và kiểm tra tài liệu provider. Không kết luận chỉ từ việc Terraform hiển thị resource có thay đổi.

Nếu địa chỉ resource bị đổi do tái cấu trúc HCL, có thể dùng moved block để chuyển binding khi cùng một đối tượng vẫn được quản lý:

~~~hcl
moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.main
}
~~~

Moved block xử lý thay đổi địa chỉ trong Terraform state; nó không làm cho một thuộc tính bất biến trở thành thuộc tính có thể update.

## 12. Chọn desired state khi hiện trạng khác mong muốn

Sau khi khảo sát, có thể gặp hai trường hợp:

1. Nhóm muốn giữ nguyên hạ tầng hiện tại và đưa nó vào Terraform.
2. Nhóm muốn tiếp nhận hạ tầng rồi thay đổi có chủ đích một số thuộc tính.

Hai trường hợp cần cách review khác nhau. Nếu muốn giữ nguyên, HCL nên mô tả các giá trị hiện tại có ý nghĩa quản lý. Nếu muốn thay đổi, hãy ghi rõ thay đổi nào được phép, lý do và tác động.

Ví dụ một bucket hiện đang bật versioning nhưng cấu hình HCL bỏ qua versioning. Nếu desired state là giữ versioning, cần khai báo trạng thái phù hợp với schema resource. Nếu mục tiêu là tắt versioning, plan phải thể hiện rõ thay đổi và người vận hành phải đánh giá ảnh hưởng đến khả năng khôi phục object.

Không dùng import như một cách lén đưa hạ tầng vào state rồi apply các thay đổi chưa được review. Import và apply thay đổi cấu hình là hai quyết định có thể tách biệt.

## 13. Dùng lifecycle ignore_changes có giới hạn

Đôi khi một thuộc tính được một hệ thống khác quản lý hoặc thường xuyên thay đổi ngoài Terraform. Lifecycle meta-argument **ignore_changes** có thể ngăn Terraform đề xuất update cho những thuộc tính được chỉ định trong quá trình lập kế hoạch cập nhật.

Ví dụ:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    ignore_changes = [
      tags["LastPatchedBy"]
    ]
  }
}
~~~

Trong ví dụ, hệ thống quản lý bản vá bên ngoài chịu trách nhiệm cập nhật tag LastPatchedBy. Terraform vẫn quản lý các thuộc tính khác, còn thay đổi của tag được chọn sẽ không tạo update plan theo quy tắc ignore_changes.

Chỉ dùng ignore_changes khi có quyền sở hữu thuộc tính rõ ràng và có tài liệu giải thích. Không dùng **ignore_changes = all** để làm cho plan trông sạch; cách đó có thể che giấu drift quan trọng.

ignore_changes không:

- Ngăn Terraform tạo hoặc xóa resource.
- Bảo đảm resource không bị replacement do nguyên nhân khác.
- Thay thế việc hiểu thuộc tính nào đang được quản lý bên ngoài.
- Sửa giá trị thực tế hoặc cập nhật state theo cách tổng quát.

Hãy giới hạn danh sách vào đúng thuộc tính được quản lý bên ngoài và rà soát định kỳ xem ngoại lệ còn cần thiết không.

## 14. Lifecycle prevent_destroy không sửa được cấu hình sai

**prevent_destroy** có thể chặn một plan cần destroy resource khi lifecycle rule còn hiện diện trong cấu hình:

~~~hcl
resource "aws_db_instance" "main" {
  identifier = var.database_identifier

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Đây là guardrail hữu ích cho resource quan trọng, nhưng không làm cho một plan replacement trở thành no-op. Terraform có thể báo lỗi vì plan cần destroy mà cấu hình đang ngăn điều đó.

prevent_destroy không thay thế backup, review plan hoặc cấu hình đúng. Nếu xóa hẳn resource block khỏi cấu hình, rule lifecycle cũng không còn để bảo vệ resource theo cách người vận hành mong đợi. Hãy dùng nó như một lớp bảo vệ bổ sung và duy trì resource block trong cấu hình.

## 15. Xử lý import vào module, count và for_each

Đối với resource nằm trong module hoặc được tạo theo nhiều instance, import address phải bao gồm đầy đủ module path và instance key.

Ví dụ resource trong module:

~~~hcl
import {
  to = module.network.aws_subnet.private["app_a"]
  id = "subnet-0123456789abcdef0"
}
~~~

Ví dụ resource có count:

~~~hcl
import {
  to = aws_instance.worker[0]
  id = "i-0123456789abcdef0"
}
~~~

Ví dụ resource có for_each:

~~~hcl
import {
  to = aws_subnet.private["app_a"]
  id = "subnet-0123456789abcdef0"
}
~~~

Khóa trong địa chỉ phải khớp với khóa được tạo bởi cấu hình for_each. Nếu khóa bị đổi, Terraform có thể xem instance cũ không còn tồn tại và đề xuất destroy/create.

Với import nhiều instance, cần kiểm tra mỗi remote ID được gắn vào đúng key. Không dùng cùng một ID cho nhiều key trừ khi provider và loại resource có mô hình đặc biệt được tài liệu hóa rõ; thông thường một remote object chỉ nên có một binding trong state.

## 16. Kiểm tra provider configuration trước khi import

Provider configuration xác định account, region, project hoặc endpoint nơi Terraform thao tác. Nếu import bằng sai provider alias, có thể không tìm thấy tài nguyên hoặc đọc nhầm đối tượng có ID tương tự ở môi trường khác.

Trước import:

- Xác nhận provider source và version.
- Xác nhận region hoặc endpoint.
- Xác nhận account/project/subscription identity.
- Kiểm tra quyền đọc và quyền quản lý cần thiết.
- Với module dùng alias, xác minh mapping trong providers.
- Không ghi credential trực tiếp vào HCL hoặc log.

Sau import, dùng data source hoặc công cụ nền tảng phù hợp để xác nhận account identity nếu cần. Đừng suy luận account từ tên alias như primary hoặc production.

## 17. Phân biệt import với data source

Không phải tài nguyên nào Terraform đọc được cũng cần import.

| Nhu cầu | Cơ chế |
|---|---|
| Terraform cần sở hữu vòng đời tạo, cập nhật và xóa resource | Resource block và import |
| Chỉ cần đọc thông tin một tài nguyên do hệ thống khác sở hữu | Data source |
| Cần tham chiếu output từ một stack Terraform khác | Cơ chế chia sẻ output hoặc terraform_remote_state sau khi đánh giá quyền |
| Cần đưa resource hiện có vào state của một root module | Import |

Nếu resource thuộc quyền sở hữu của một team hoặc hệ thống khác và module chỉ cần ID hoặc endpoint, data source thường phù hợp hơn. Import sẽ đưa resource vào state của cấu hình hiện tại và có thể tạo xung đột ownership nếu hệ thống khác vẫn quản lý cùng đối tượng.

## 18. Quy trình đưa resource về plan ổn định sau import

Có thể áp dụng quy trình sau:

1. **Xác định ownership:** xác nhận resource chưa được một state khác quản lý.
2. **Khảo sát hiện trạng:** thu thập ID, account, region và thuộc tính quan trọng.
3. **Chọn address:** xác định root/module path và key của count hoặc for_each.
4. **Viết resource block:** khai báo các input cần thiết theo provider schema.
5. **Khai báo import:** dùng import block hoặc CLI với đúng ID.
6. **Kiểm tra binding:** đọc state và xác nhận resource address gắn đúng object.
7. **Chạy plan:** phân loại no-op, update, replacement và destroy.
8. **Điều chỉnh HCL:** sửa các giá trị không khớp nếu mục tiêu là giữ nguyên hiện trạng.
9. **Review ngoại lệ:** chỉ dùng ignore_changes cho thuộc tính có owner bên ngoài rõ ràng.
10. **Plan lại:** xác nhận không còn thay đổi ngoài mong muốn.
11. **Apply có kiểm soát:** chỉ apply import hoặc thay đổi đã được review và phê duyệt.
12. **Xác minh sau apply:** kiểm tra state, resource thực tế và log.

Các lệnh tham khảo:

~~~bash
terraform import aws_vpc.main vpc-0123456789abcdef0
terraform state show aws_vpc.main
terraform plan
~~~

Nếu dùng import block, review import action trong plan rồi apply theo quy trình của nhóm. Các lệnh trên chỉ minh họa trình tự; ID và address phải thay bằng giá trị của môi trường thực tế.

## 19. Những nguyên nhân phổ biến làm plan thay đổi ngoài mong muốn

| Nguyên nhân | Dấu hiệu | Hướng xử lý |
|---|---|---|
| HCL bỏ sót thuộc tính khác default | Plan đề xuất update | Khảo sát hiện trạng và khai báo desired value rõ ràng |
| Khai báo sai CIDR hoặc thuộc tính bất biến | Plan đề xuất replacement | Xác minh resource ID và thuộc tính thực tế |
| Import sai provider/account/region | Không tìm thấy hoặc đọc sai resource | Kiểm tra provider identity và mapping |
| Import sai resource address | Plan đề xuất tạo resource ở address khác | Chỉnh import target hoặc chuyển binding có kiểm soát |
| for_each key không ổn định | Instance cũ bị xóa và instance mới được tạo | Giữ khóa logic ổn định |
| Tags xung đột với default_tags | Plan liên tục sửa tags | Hợp nhất quy ước tag và xác định owner |
| Provider version khác | Schema/default hoặc plan thay đổi | Pin version và review changelog |
| Hệ thống ngoài Terraform thay đổi thuộc tính | Drift xuất hiện sau refresh | Xác định owner và cân nhắc ignore_changes hẹp |
| Dùng resource thay vì data source | Terraform muốn sở hữu tài nguyên không thuộc team | Chọn đúng mô hình quản lý |
| State khác đã quản lý cùng object | Xung đột hoặc hai bên ghi đè | Xác lập một state owner duy nhất |

## 20. Checklist review plan sau import

- [ ] Resource ID và resource address khớp nhau.
- [ ] Resource chỉ được quản lý bởi một state owner.
- [ ] Provider source, version, account và region đúng.
- [ ] HCL phản ánh các thuộc tính thực tế cần giữ.
- [ ] Computed attributes không bị khai báo sai như input.
- [ ] Default của provider và dịch vụ đã được kiểm tra.
- [ ] Tags và provider default_tags không xung đột.
- [ ] Không có replacement hoặc destroy ngoài dự kiến.
- [ ] Mọi update tại chỗ đều có lý do và tác động được review.
- [ ] for_each keys/count indexes ổn định.
- [ ] ignore_changes chỉ áp dụng cho thuộc tính có owner bên ngoài rõ ràng.
- [ ] prevent_destroy được dùng như guardrail bổ sung, không thay thế review.
- [ ] Output và dữ liệu nhạy cảm được bảo vệ.
- [ ] Plan sau điều chỉnh phản ánh đúng desired state.
- [ ] Import/apply chỉ thực hiện sau khi có phê duyệt cần thiết.

## 21. Kết luận

Import đưa một tài nguyên hiện hữu vào Terraform state bằng cách tạo binding với resource address. Để plan không thay đổi ngoài mong muốn, HCL phải mô tả đúng những thuộc tính cần quản lý của tài nguyên, đúng provider configuration và đúng địa chỉ instance. Cần hiểu khác biệt giữa input và computed attributes, kiểm tra default, tags, provider schema và các thuộc tính có thể gây replacement.

Hãy khảo sát hiện trạng trước khi viết cấu hình, review import address, đọc kỹ plan và phân biệt no-op với update hoặc replacement. Chỉ dùng lifecycle ignore_changes cho những thuộc tính có quyền sở hữu bên ngoài rõ ràng; không dùng nó để che giấu sai lệch cấu hình. Khi plan phản ánh đúng trạng thái mong muốn và mọi thay đổi đã được đánh giá, tài nguyên mới sẵn sàng được quản lý bằng Terraform một cách có kiểm soát.
