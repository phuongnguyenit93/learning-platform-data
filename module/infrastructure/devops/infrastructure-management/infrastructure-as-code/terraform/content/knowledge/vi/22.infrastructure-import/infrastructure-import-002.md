# Phân biệt import tài nguyên với tự động suy ra toàn bộ kiến trúc

## 1. Import giải quyết vấn đề gì?

Trong nhiều tổ chức, hạ tầng đã tồn tại trước khi Terraform được đưa vào sử dụng. Tài nguyên có thể được tạo thủ công trên cloud console, bằng script, bởi một nhóm khác hoặc bằng một công cụ IaC trước đó. Khi muốn quản lý những tài nguyên này bằng Terraform, nhóm cần liên kết chúng với cấu hình và state.

**Import** là quá trình đưa một đối tượng đang tồn tại vào Terraform state tại một resource address cụ thể. Import giúp Terraform nhận diện rằng một resource trong cấu hình tương ứng với một đối tượng thực tế do provider quản lý.

Ví dụ, một EC2 instance đã tồn tại có ID `i-0123456789abcdef0`. Nhóm muốn quản lý nó tại địa chỉ `aws_instance.web`. Import tạo liên kết giữa địa chỉ đó và ID do AWS cấp.

Import không đồng nghĩa với việc Terraform tự khám phá toàn bộ hệ thống. Nó không tự suy ra đầy đủ VPC, subnet, route, security group, IAM, database, DNS, module, biến, output hay các quan hệ kiến trúc chỉ từ một resource được nhập.

Cần phân biệt ba hoạt động:

- **Inventory/discovery:** tìm hiểu những đối tượng đang tồn tại trên nền tảng và thu thập thông tin của chúng.
- **Import:** liên kết một đối tượng đã tồn tại với một resource address trong Terraform state.
- **Architecture/configuration design:** thiết kế HCL, dependency graph, module boundary, input/output và chính sách vòng đời để Terraform quản lý hệ thống theo mục tiêu mong muốn.

Ba hoạt động có thể hỗ trợ nhau, nhưng không thể thay thế nhau.

## 2. Import thay đổi state như thế nào?

Terraform state lưu ánh xạ giữa resource address và đối tượng thực tế. Khi import thành công, Terraform ghi nhận định danh của đối tượng vào state để các lần plan tiếp theo có thể quản lý nó.

Trước import:

~~~text
Cấu hình:
  aws_instance.web

State:
  (chưa có aws_instance.web)

Hạ tầng thực tế:
  EC2 instance i-0123456789abcdef0
~~~

Sau import:

~~~text
Cấu hình:
  aws_instance.web

State:
  aws_instance.web -> i-0123456789abcdef0

Hạ tầng thực tế:
  EC2 instance i-0123456789abcdef0
~~~

Import không tạo thêm EC2 instance và cũng không tự thay đổi cấu hình instance trên AWS. Nó thiết lập quan hệ quản lý trong state. Những thay đổi hạ tầng chỉ xảy ra khi nhóm thực hiện các thao tác Terraform tiếp theo như apply một plan đã review.

Một resource address trong Terraform cần được liên kết với một đối tượng từ xa duy nhất. Không nên import cùng một remote object vào nhiều resource address khác nhau trong cùng state, vì Terraform có thể đưa ra các thao tác xung đột trên cùng đối tượng.

## 3. Import không phải là architecture discovery

Giả sử một ứng dụng đang chạy trên AWS với các thành phần:

- Một VPC.
- Nhiều subnet.
- Route table và route association.
- Security group.
- EC2 instance.
- IAM role và instance profile.
- Load balancer.
- DNS record.
- Database.

Import một EC2 instance chỉ đưa instance đó vào state tại địa chỉ đã chọn. Terraform không tự kết luận tất cả thành phần còn lại thuộc cùng ứng dụng, cũng không tự tạo module `network`, `compute`, `database` hoặc thiết kế dependency giữa chúng.

Có thể hình dung sự khác nhau:

~~~mermaid
flowchart TD
    A["Hạ tầng đang tồn tại"] --> B["Inventory / discovery"]
    B --> C["Danh sách resource và thuộc tính"]
    C --> D["Thiết kế HCL và module"]
    D --> E["Import từng resource vào state"]
    E --> F["Review plan và reconcile"]
    F --> G["Quản lý bằng Terraform"]
    A --> E
~~~

Inventory giúp nhóm biết những gì tồn tại. HCL thể hiện những gì nhóm muốn Terraform quản lý. Import kết nối một resource address với một remote object. Plan sau import giúp xác định cấu hình và state đã phù hợp với hạ tầng thực tế đến đâu.

Không nên xem danh sách resource từ API cloud là một bản thiết kế kiến trúc hoàn chỉnh. API thường cung cấp thuộc tính và quan hệ kỹ thuật, nhưng không nhất thiết cho biết ownership, mục đích nghiệp vụ, ranh giới môi trường, chính sách bảo mật hay cách phân chia module.

## 4. Hai cách import phổ biến

Terraform hỗ trợ hai cách chính để import resource vào state:

| Cách | Cơ chế | Đặc điểm |
|---|---|---|
| CLI `terraform import` | Thực hiện import trực tiếp từ dòng lệnh | Cần resource configuration tương ứng; thao tác ghi state diễn ra khi lệnh chạy |
| Import block | Khai báo import trong HCL | Có thể review trong plan và thực hiện qua apply; phù hợp với quy trình khai báo và CI/CD |

Cả hai cách đều cần provider hỗ trợ import và một định danh mà provider hiểu. Định dạng ID phụ thuộc từng resource type; có resource dùng một ID đơn, resource khác dùng chuỗi ghép hoặc định danh đặc thù.

Import không tự xác định resource type chỉ từ ID. Người vận hành cần đọc tài liệu provider để biết loại resource, địa chỉ, định dạng ID và điều kiện import.

## 5. Dùng terraform import từ CLI

Lệnh cơ bản:

~~~bash
terraform import aws_instance.web i-0123456789abcdef0
~~~

Trong ví dụ:

- `aws_instance.web` là resource address.
- `i-0123456789abcdef0` là ID của đối tượng đang tồn tại.
- Provider AWS sử dụng ID để đọc đối tượng và ghi liên kết vào state.

Với CLI import truyền thống, resource configuration phải tồn tại trong cấu hình để Terraform biết địa chỉ đích và loại resource cần nhập.

Ví dụ HCL tối thiểu:

~~~hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
}
~~~

Sau đó chạy import:

~~~bash
terraform import aws_instance.web i-0123456789abcdef0
~~~

Lệnh import không tạo instance mới. Tuy nhiên, cấu hình trên có thể chưa phản ánh đầy đủ thuộc tính hiện tại của instance. Sau import, cần đọc state và chạy plan để phát hiện khác biệt.

### Import vào module

Có thể import vào resource address nằm trong module:

~~~bash
terraform import module.application.aws_instance.web i-0123456789abcdef0
~~~

Module và resource đích phải được khai báo phù hợp trong cấu hình. Nếu địa chỉ có `count` hoặc `for_each`, cần chỉ định đúng instance:

~~~bash
terraform import 'aws_instance.worker[0]' i-0123456789abcdef0
terraform import 'aws_instance.service["api"]' i-0123456789abcdef0
~~~

Dấu ngoặc và dấu nháy cần được shell truyền nguyên vẹn cho Terraform. Cú pháp quoting có thể khác giữa Bash, PowerShell và các shell khác.

## 6. Dùng import block theo hướng khai báo

Import block cho phép mô tả việc import trong HCL:

~~~hcl
import {
  to = aws_instance.web
  id = "i-0123456789abcdef0"
}
~~~

Resource configuration tương ứng:

~~~hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
}
~~~

Sau đó chạy:

~~~bash
terraform plan
~~~

Plan thể hiện thao tác import và các thay đổi liên quan mà Terraform dự kiến. Review kết quả trước khi apply:

~~~bash
terraform apply
~~~

Import block phù hợp với quy trình review vì thao tác được thể hiện trong cấu hình và plan. Nó có thể được đưa vào pull request để reviewer xem địa chỉ đích, ID và những thay đổi dự kiến trước khi cập nhật state.

Sau khi import thành công, nhóm có thể giữ import block như một phần lịch sử khai báo hoặc loại bỏ nó nếu không còn cần thiết. Dù chọn cách nào, cần bảo đảm cấu hình resource và state đã được kiểm tra.

### Import block với nhiều resource

Có thể khai báo nhiều import block trong cùng root module:

~~~hcl
import {
  to = aws_vpc.main
  id = "vpc-0123456789abcdef0"
}

import {
  to = aws_subnet.app
  id = "subnet-0123456789abcdef0"
}

import {
  to = aws_security_group.app
  id = "sg-0123456789abcdef0"
}
~~~

Mỗi block ánh xạ một resource address đến một remote object. Việc import nhiều resource cùng lúc không có nghĩa Terraform đã suy ra toàn bộ quan hệ kiến trúc. Nhóm vẫn phải viết các resource configuration và expression thể hiện quan hệ cần quản lý.

## 7. Phân biệt import với generate-config-out

Một điểm dễ nhầm là Terraform có khả năng hỗ trợ tạo cấu hình cho resource được import trong một số trường hợp. Tùy chọn `-generate-config-out` của lệnh plan có thể giúp sinh HCL ban đầu cho các resource được khai báo trong import block nhưng chưa có resource configuration tương ứng.

Ví dụ import block:

~~~hcl
import {
  to = aws_instance.legacy
  id = "i-0123456789abcdef0"
}
~~~

Có thể yêu cầu Terraform sinh cấu hình vào một tệp mới:

~~~bash
terraform plan -generate-config-out=generated.tf
~~~

Tệp được sinh là điểm khởi đầu để người vận hành xem xét. Nó có thể chứa nhiều thuộc tính được provider trả về, bao gồm các giá trị không cần thiết hoặc cần được điều chỉnh cho cấu hình mong muốn.

Cần lưu ý:

- `-generate-config-out` hỗ trợ sinh resource configuration cho các import target phù hợp; nó không tự thiết kế toàn bộ hệ thống.
- Nó không tự chia resource thành module theo ownership hoặc domain nghiệp vụ.
- Nó không tự tạo đầy đủ output, input variable, naming convention hoặc policy của tổ chức.
- Nó không bảo đảm mọi quan hệ dependency được biểu diễn thành expression HCL.
- Cấu hình sinh ra cần được review, làm gọn và kiểm tra bằng plan.
- Tệp đầu ra cần được chọn và quản lý cẩn thận; không ghi đè cấu hình đang dùng.

Vì vậy, có thể nói Terraform hỗ trợ sinh cấu hình resource ban đầu trong phạm vi import, nhưng không tự động suy ra toàn bộ kiến trúc hạ tầng.

## 8. Provider quyết định cách nhận diện resource

Mỗi provider định nghĩa cách import resource type mà nó quản lý. Provider cần biết cách chuyển ID đầu vào thành một truy vấn API và cách đọc thuộc tính của đối tượng từ xa.

Ví dụ:

| Resource | Dạng ID minh họa | Lưu ý |
|---|---|---|
| AWS VPC | `vpc-...` | ID VPC |
| AWS subnet | `subnet-...` | ID subnet |
| AWS EC2 instance | `i-...` | ID instance |
| AWS security group | `sg-...` | ID security group |
| Azure resource | Resource ID dạng đường dẫn | Thường chứa subscription, resource group và resource name |
| Google Cloud resource | Định danh theo resource type | Có thể cần project, region/zone và tên resource |

Các định dạng trên chỉ minh họa. Hãy tra cứu tài liệu import của đúng provider version và resource type đang dùng. Một số resource hỗ trợ nhiều dạng ID hoặc import identity; một số resource có quy tắc đặc thù.

Nếu truyền sai ID, provider có thể báo không tìm thấy đối tượng hoặc không thể đọc resource. Không nên tự đoán định dạng ID từ tên hiển thị trên console.

## 9. Resource address phải được thiết kế trước

Import cần địa chỉ đích chính xác. Địa chỉ đó trở thành một phần của state và ảnh hưởng đến cách tổ chức cấu hình sau này.

Ví dụ:

~~~text
aws_instance.web
module.application.aws_instance.web
aws_instance.worker[0]
aws_instance.service["api"]
module.environments["prod"].aws_instance.web
~~~

Trước khi import, hãy quyết định resource thuộc root module hay child module, tên logic là gì và có dùng `count` hoặc `for_each` không.

Nếu nhóm import vào root module rồi sau đó refactor vào module con, cần quản lý thay đổi địa chỉ bằng `moved` block hoặc quy trình state migration phù hợp. Thiết kế địa chỉ ngay từ đầu thường giúp giảm bước migration.

Không nên chọn địa chỉ chỉ theo tên tài nguyên trên cloud console. Resource address nên phản ánh cấu trúc cấu hình và ownership của Terraform.

## 10. Import không tự tạo dependency graph

Terraform xây dựng dependency graph từ các tham chiếu thuộc tính và các khai báo dependency trong HCL. Import chỉ thiết lập liên kết state cho từng resource address.

Giả sử hệ thống có VPC và subnet. Sau khi import cả hai, cấu hình vẫn cần thể hiện quan hệ:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.220.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.220.1.0/24"
}
~~~

Expression `aws_vpc.main.id` tạo implicit dependency từ subnet đến VPC. Nếu chỉ import hai đối tượng nhưng không khai báo resource reference, Terraform không tự viết expression này vào HCL.

Một số quan hệ không được thể hiện trực tiếp qua dữ liệu có thể cần `depends_on`, nhưng nên ưu tiên tham chiếu thuộc tính. Dependency graph cần phản ánh quan hệ thực thi thật sự, không phải chỉ là danh sách resource đã import.

Import cũng không xác nhận ứng dụng đã sẵn sàng. Một instance có thể được import thành công nhưng vẫn thiếu IAM permission, DNS, secret, route hoặc cấu hình bên ngoài để chạy ứng dụng.

## 11. Inventory giúp gì và không giúp gì?

Trước khi import, nhóm thường cần inventory để biết resource nào đang tồn tại. Có thể dùng:

- API và CLI chính thức của cloud.
- Cloud asset inventory hoặc configuration inventory.
- Provider data source.
- Báo cáo từ công cụ quản lý tài sản.
- Công cụ discovery hoặc code generation của bên thứ ba.

Inventory giúp trả lời:

- Có những resource nào?
- Resource nằm ở account, project, region hoặc subscription nào?
- ID, tags, labels và thuộc tính hiện tại là gì?
- Resource nào có thể liên quan đến nhau qua ID hoặc reference?
- Resource nào đang được nhóm hoặc công cụ khác quản lý?

Nhưng inventory không tự quyết định:

- Resource nào nên được Terraform quản lý.
- Nhóm nào sở hữu resource.
- Resource nên nằm trong root module hoặc module nào.
- Hành vi lifecycle mong muốn.
- Input/output nào nên công bố.
- Dependency nào là yêu cầu vận hành và dependency nào chỉ là liên kết dữ liệu.
- Có nên thay đổi resource hiện tại để phù hợp với chuẩn tổ chức hay không.

Các công cụ sinh HCL từ inventory có thể tiết kiệm thời gian ban đầu, nhưng kết quả cần được review như mã do con người viết. Không nên đưa toàn bộ output sinh tự động vào production mà chưa hiểu tác động.

## 12. Import và tài nguyên đang được công cụ khác quản lý

Một tài nguyên có thể đang được quản lý bởi CloudFormation, ARM/Bicep, Deployment Manager, Pulumi hoặc một hệ thống IaC khác. Import vào Terraform không tự động chuyển quyền sở hữu từ công cụ cũ.

Nếu hai công cụ cùng quản lý một resource, chúng có thể đưa ra các thay đổi xung đột. Một bên có thể cập nhật thuộc tính mà bên kia kỳ vọng giữ nguyên, hoặc một bên xóa resource mà bên kia vẫn coi là bắt buộc.

Trước khi import resource do công cụ khác quản lý:

1. Xác định owner hiện tại.
2. Kiểm tra phạm vi resource mà công cụ cũ quản lý.
3. Quyết định rõ thời điểm chuyển quyền sở hữu.
4. Xác định công cụ nào tiếp tục quản lý resource sau migration.
5. Sao lưu state và cấu hình của hệ thống hiện tại.
6. Tránh để hai hệ thống cùng áp dụng thay đổi lên cùng resource.
7. Chạy plan và kiểm tra hành vi sau khi chuyển.

Import chỉ tạo mapping trong Terraform state. Nó không tự tháo resource khỏi state của công cụ cũ, không tắt pipeline cũ và không thay đổi chính sách ownership ở cấp tổ chức.

## 13. Quy trình import có kiểm soát

Một quy trình adoption an toàn có thể chia thành các giai đoạn:

### Giai đoạn A — Khảo sát

1. Xác định account/project/subscription và môi trường.
2. Thu thập inventory cùng resource IDs.
3. Xác định owner hiện tại và công cụ đang quản lý.
4. Phân loại resource theo domain như network, compute, storage, identity.
5. Xác định resource nào nằm trong phạm vi Terraform adoption.

### Giai đoạn B — Thiết kế cấu hình

1. Chọn root module và backend/workspace.
2. Chọn resource address cho từng đối tượng.
3. Xác định module boundary và provider configuration.
4. Viết resource configuration hoặc import block.
5. Khai báo các dependency bằng reference.
6. Xác định lifecycle và các input/output cần thiết.

### Giai đoạn C — Import

1. Sao lưu state theo cơ chế backend.
2. Xác nhận đúng workspace và backend.
3. Xác nhận state locking đang hoạt động nếu backend hỗ trợ.
4. Chạy plan với import blocks hoặc dùng CLI import theo quy trình.
5. Review các resource được đưa vào state.
6. Kiểm tra địa chỉ và ID đã ánh xạ đúng.

### Giai đoạn D — Reconcile

1. Dùng `terraform state list` để xác nhận resource address.
2. Dùng `terraform state show ADDRESS` để xem thuộc tính.
3. Chạy `terraform plan` đầy đủ.
4. Phân tích update, replace, delete và unknown values.
5. Điều chỉnh HCL để mô tả trạng thái mong muốn.
6. Review lại plan cho đến khi các thay đổi phù hợp.
7. Chỉ apply các thay đổi đã được chấp thuận.

~~~mermaid
flowchart TD
    A["Inventory và xác định owner"] --> B["Thiết kế resource address / HCL"]
    B --> C["Backup và xác minh backend"]
    C --> D["Import vào Terraform state"]
    D --> E["State list / state show"]
    E --> F["Full terraform plan"]
    F --> G{"Plan đã đúng mục tiêu?"}
    G -->|Chưa| H["Điều chỉnh HCL và review lại"]
    H --> F
    G -->|Đạt| I["Approval và apply thay đổi cần thiết"]
    I --> J["Theo dõi và vận hành bằng Terraform"]
~~~

## 14. Đọc plan sau import

Import thành công không có nghĩa cấu hình đã hoàn chỉnh. Lần plan tiếp theo có thể đề xuất:

- Update: cấu hình HCL khác thuộc tính hiện tại.
- Replace: một thuộc tính buộc provider tạo lại resource.
- Delete: resource trong state không còn được cấu hình yêu cầu.
- Create: cấu hình có resource chưa có trong state.
- No-op: cấu hình và state đã phù hợp theo những gì Terraform biết.

Ví dụ, instance hiện tại có loại máy `t3.medium`, nhưng HCL khai báo `t3.small`. Plan có thể đề xuất update hoặc replace tùy schema và hành vi của provider.

Không nên apply chỉ để “làm cho plan sạch” khi chưa hiểu từng thay đổi. Với database, network gateway, bucket hoặc resource lưu dữ liệu, một replace/delete có thể gây gián đoạn hoặc mất dữ liệu.

Khi plan hiển thị thay đổi ngoài dự kiến:

1. Kiểm tra resource address.
2. Đối chiếu state với thuộc tính thực tế trên nền tảng.
3. Kiểm tra provider version và tài liệu resource.
4. Xác định cấu hình có mô tả đúng trạng thái mong muốn không.
5. Điều chỉnh HCL hoặc quy trình ownership.
6. Chạy lại plan và review từ đầu.

## 15. Import nhiều resource mà vẫn giữ ranh giới rõ ràng

Khi adoption một hệ thống lớn, không nên nhập tất cả resource trong một lần chỉ vì inventory có thể xuất hàng trăm đối tượng.

Có thể chia theo nhóm có quan hệ và owner rõ ràng:

| Nhóm | Ví dụ | Câu hỏi cần giải quyết |
|---|---|---|
| Network foundation | VPC, subnet, route, security group | Ai sở hữu mạng và quy tắc truy cập? |
| Compute | VM, instance profile, autoscaling group | Ai chịu trách nhiệm lifecycle và capacity? |
| Storage | Bucket, volume, file system | Chính sách retention, encryption và backup là gì? |
| Identity | IAM role, policy, service principal | Quyền nào được phép Terraform thay đổi? |
| Application edge | Load balancer, DNS, certificate | Ai sở hữu endpoint và quy trình chuyển traffic? |

Có thể import từng nhóm vào cùng root module hoặc các root module riêng, tùy ranh giới state và ownership. Không nên tách state chỉ dựa trên loại resource nếu điều đó khiến các dependency và quyền quản lý khó hiểu.

Với nhiều import block, có thể dùng `for_each` khi phiên bản Terraform và cấu trúc import block hỗ trợ, nhưng cần kiểm tra địa chỉ và ID cho từng instance. Không nên dùng vòng lặp để che khuất nguồn gốc ID hoặc bỏ qua kiểm tra inventory.

## 16. Import với count và for_each

Nếu resource configuration dùng `for_each`, import cần ánh xạ remote object vào đúng key:

~~~hcl
resource "aws_instance" "service" {
  for_each = var.services

  ami           = each.value.ami
  instance_type = each.value.instance_type
}

import {
  to = aws_instance.service["api"]
  id = "i-0123456789abcdef0"
}
~~~

Với `count`, địa chỉ import chứa chỉ số:

~~~hcl
import {
  to = aws_instance.worker[0]
  id = "i-0123456789abcdef1"
}
~~~

Khóa hoặc chỉ số cần khớp với cấu hình tại thời điểm plan. Nếu dùng `for_each`, hãy chọn key logic ổn định như tên service hoặc môi trường thay vì vị trí trong list.

Với nhiều resource, có thể khai báo nhiều import block hoặc dùng `for_each` trong import block nếu phiên bản Terraform hỗ trợ. Cần xác minh phiên bản CLI và cú pháp hiện hành trước khi dùng tính năng này trong module dùng chung.

## 17. Import không thay thế data source

Data source dùng để đọc thông tin từ nền tảng mà Terraform không sở hữu vòng đời. Managed resource đại diện cho đối tượng Terraform quản lý và có thể tạo, cập nhật hoặc xóa.

Nếu một nhóm chỉ cần tham chiếu VPC có sẵn mà không chịu trách nhiệm thay đổi nó, có thể dùng data source thay vì import resource.

Ví dụ:

~~~hcl
data "aws_vpc" "shared" {
  id = "vpc-0123456789abcdef0"
}
~~~

Data source đọc VPC để các resource khác sử dụng, nhưng không đưa VPC vào state như một managed resource để Terraform quản lý lifecycle.

Nếu nhóm muốn Terraform quản lý VPC đó, cần khai báo managed resource và import vào state theo quy trình phù hợp.

Chọn giữa data source và import dựa trên ownership:

- Dùng data source khi chỉ cần đọc và tham chiếu tài nguyên do nhóm khác quản lý.
- Dùng import khi nhóm nhận trách nhiệm quản lý resource trong Terraform.
- Không import chỉ vì muốn truy cập thuộc tính của một resource đã tồn tại.

## 18. Những giới hạn của cấu hình sinh tự động

Cấu hình được sinh từ import có thể giúp tạo resource block ban đầu, nhưng thường cần tinh chỉnh.

Một số vấn đề có thể gặp:

- Nhiều thuộc tính được ghi rõ dù có thể dùng default.
- Giá trị hiện tại bị đưa thành literal thay vì input variable.
- Tên resource chưa phản ánh domain hoặc ownership.
- Tags và naming convention chưa theo chuẩn tổ chức.
- Quan hệ giữa resource chưa được biểu diễn thành reference.
- Một số thuộc tính computed hoặc provider-specific cần được hiểu trước khi giữ trong HCL.
- Cấu hình sinh ra có thể chứa thông tin nhạy cảm cần loại bỏ hoặc bảo vệ.
- Resource block chưa được phân chia thành module phù hợp.

Quy trình làm sạch cấu hình:

1. Giữ lại các argument cần thiết để mô tả trạng thái mong muốn.
2. Thay literal phù hợp bằng input variable hoặc local.
3. Chuẩn hóa tên resource và tags.
4. Viết reference để biểu diễn dependency.
5. Xem xét module boundary theo ownership.
6. Kiểm tra lifecycle và deletion protection.
7. Chạy validate và plan.
8. Review mọi replace/delete trước khi apply.

Không nên xóa hàng loạt thuộc tính chỉ để HCL ngắn hơn. Một thuộc tính bị bỏ đi có thể làm Terraform đề xuất thay đổi ngoài dự kiến nếu default của provider khác trạng thái hiện tại.

## 19. State safety trong quá trình import

Import là thao tác thay đổi Terraform state, vì vậy cần bảo vệ state giống như các thao tác apply khác.

Trước import:

- Xác nhận đúng backend và workspace.
- Kiểm tra có pipeline hoặc người khác đang chạy plan/apply.
- Dùng state locking nếu backend hỗ trợ.
- Tạo backup theo cơ chế backend.
- Xác nhận resource chưa được quản lý tại địa chỉ khác.
- Kiểm tra remote object đúng account/project/region.

Trong và sau import:

- Không chạy import đồng thời trên cùng state nếu quy trình không hỗ trợ.
- Không chỉnh sửa state JSON trực tiếp.
- Kiểm tra state list và state show.
- Chạy full plan sau khi import.
- Giữ saved plan và state snapshot trong vùng lưu trữ được bảo vệ.
- Không in state hoặc secret vào log công khai.

Nếu import sai địa chỉ, dừng lại và đánh giá cách sửa bằng lệnh state phù hợp. Không tạo thêm một mapping thứ hai cho cùng remote object để “thử lại”.

## 20. Các lỗi thường gặp

| Lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Import báo không tìm thấy resource | Sai ID, region, account hoặc provider | Xác minh danh tính và ID bằng API/provider docs |
| Không tìm thấy resource address | Chưa khai báo resource hoặc sai module path/key | Kiểm tra HCL và địa chỉ chính xác |
| Import xong plan đề xuất replace | HCL không khớp thuộc tính hiện tại hoặc provider yêu cầu replacement | Đối chiếu state, cấu hình và provider behavior |
| Import nhầm object | Inventory hoặc môi trường sai | Dừng, xác minh ID và xử lý state có kiểm soát |
| Cùng object xuất hiện ở hai địa chỉ | Import trùng mapping | Xác định địa chỉ sở hữu duy nhất và reconcile |
| Generated HCL quá dài | Provider trả về nhiều thuộc tính | Review từng argument và đơn giản hóa có kiểm soát |
| Không có dependency trong graph | Chỉ import state, chưa viết reference | Bổ sung expression hoặc dependency thực sự |
| Import resource do hệ thống khác quản lý | Chưa chuyển ownership | Thống nhất migration và tránh dual management |
| Import một resource nhưng thiếu thành phần liên quan | Nhầm import với discovery toàn hệ thống | Inventory và lập kế hoạch adoption theo nhóm |
| Apply sau import gây gián đoạn | Không review replace/delete | Phân tích plan, lifecycle và approval trước apply |

## 21. Checklist trước khi nhận quản lý một resource

**Inventory và ownership**

- Đã xác minh ID và môi trường của đối tượng chưa?
- Resource đang được công cụ hoặc nhóm nào quản lý?
- Có đồng ý chuyển ownership sang Terraform không?
- Có resource liên quan cần đưa vào cùng phạm vi không?

**Cấu hình**

- Resource address đã được chọn ổn định chưa?
- Provider và phiên bản có hỗ trợ import không?
- ID import đúng định dạng theo tài liệu provider chưa?
- HCL có mô tả đúng trạng thái mong muốn không?
- Dependency đã được biểu diễn bằng reference chưa?
- Lifecycle và deletion protection có phù hợp không?

**State**

- Đúng backend và workspace chưa?
- Có backup và locking phù hợp không?
- Resource đã có trong state dưới địa chỉ khác chưa?
- Import có thể gây xung đột với pipeline khác không?

**Review sau import**

- State list/show xác nhận đúng ID chưa?
- Full plan có replace/delete ngoài dự kiến không?
- Drift đã được hiểu và xử lý đúng chưa?
- Generated HCL đã được review chưa?
- Có cần chia module hoặc chuyển địa chỉ bằng moved block không?
- Người review đã phê duyệt trước apply chưa?

## 22. Ghi nhớ

Import đưa một resource đang tồn tại vào Terraform state tại một địa chỉ được chỉ định. CLI `terraform import` và import block đều cần resource type, địa chỉ và ID phù hợp với provider. Import không tạo lại đối tượng từ xa và cũng không tự thiết kế dependency graph.

Terraform có thể sinh cấu hình ban đầu cho một số import target bằng `terraform plan -generate-config-out`, nhưng cấu hình đó chỉ là điểm khởi đầu cần review. Inventory/discovery tools có thể hỗ trợ thu thập danh sách tài nguyên, song không tự quyết định ownership, module boundary, lifecycle hay kiến trúc mong muốn.

Hãy khảo sát và xác định ownership trước, thiết kế resource address và HCL, backup state, import theo nhóm có kiểm soát, rồi kiểm tra state và full plan. Chỉ khi cấu hình, state và hạ tầng thực tế đã được đối chiếu, nhóm mới nên đưa resource vào quy trình quản lý và apply các thay đổi đã được phê duyệt.
