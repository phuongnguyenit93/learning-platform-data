# Giữ dữ liệu và danh tính tài nguyên khi tái cấu trúc cấu hình

Một hệ thống IaC thường bắt đầu bằng vài resource trong một thư mục, sau đó phát triển thành nhiều module, môi trường và nhóm chịu trách nhiệm khác nhau. Khi mã lớn lên, nhóm có thể cần đổi tên resource, chuyển resource vào module, đổi cách tạo instance từ count sang for_each hoặc tách cấu hình thành các lớp nền tảng và workload.

Với hạ tầng đã tồn tại, thay đổi cấu trúc mã cần được thực hiện cẩn thận. Terraform không chỉ đọc tên resource trong file; nó còn dùng địa chỉ resource trong state để liên kết cấu hình với đối tượng thật trên cloud. Nếu địa chỉ thay đổi mà state không được di chuyển tương ứng, Terraform có thể nghĩ resource cũ đã bị loại bỏ và resource mới cần được tạo. Với database, bucket, volume hoặc địa chỉ mạng quan trọng, hành động đó có thể gây downtime, phát sinh chi phí hoặc làm mất dữ liệu.

Mục tiêu của tái cấu trúc an toàn là **thay đổi cách tổ chức và địa chỉ quản lý trong mã, đồng thời giữ nguyên danh tính của tài nguyên thực và dữ liệu đang được lưu**. Bài viết tập trung vào cách lập kế hoạch di chuyển địa chỉ, dùng moved block hoặc state mv, tiếp nhận tài nguyên có sẵn và xác minh plan trước khi áp dụng.

## 1. Resource address khác với danh tính tài nguyên thực

Trong Terraform, địa chỉ resource (resource address) xác định vị trí logic của một resource trong cấu hình và state. Ví dụ:

~~~hcl
resource "aws_db_instance" "primary" {
  identifier        = "payments-prod"
  engine            = "postgres"
  instance_class    = "db.t3.medium"
  allocated_storage = 100
  username          = var.db_username
  password          = var.db_password
}
~~~

Địa chỉ logic là **aws_db_instance.primary**. Còn database thực tế có định danh do AWS quản lý, chẳng hạn DB instance identifier, ARN hoặc các ID khác tùy resource.

Cần phân biệt:

- **Resource address:** tên logic trong cấu hình Terraform, có thể đổi khi refactor.
- **Remote identity:** ID, ARN, tên hoặc định danh mà provider/cloud dùng để nhận diện đối tượng thật.
- **State binding:** liên kết trong state giữa resource address và remote identity.
- **Resource attributes:** các thuộc tính cấu hình hoặc computed mà provider đọc/ghi.

Đổi địa chỉ logic không nhất thiết phải đổi đối tượng thật. Nếu state binding được di chuyển đúng cách và các thuộc tính cấu hình vẫn tương thích, Terraform có thể tiếp tục quản lý cùng một database hoặc bucket.

Ngược lại, nếu resource address mới không được liên kết với đối tượng cũ, Terraform có thể đề xuất tạo resource mới và xóa resource cũ. Đây là lý do cần xem state và plan trước khi refactor.

## 2. Vì sao refactor có thể dẫn tới create/destroy?

Terraform xác định tài nguyên cần quản lý bằng địa chỉ trong cấu hình và state. Giả sử trước đây mã có:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-payments-logs"
}
~~~

Sau đó nhóm đổi tên thành:

~~~hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "company-payments-logs"
}
~~~

Nếu chỉ đổi tên block mà không di chuyển state, Terraform có thể thấy:

- Địa chỉ cũ không còn trong cấu hình: resource cũ cần bị destroy.
- Địa chỉ mới chưa có trong state: resource mới cần được create.

Tên bucket có thể đã tồn tại nên thao tác create có thể thất bại; hoặc plan có thể đề xuất thay thế tùy loại resource và provider. Với database, việc thay thế có thể ảnh hưởng dữ liệu và endpoint.

Trong refactor thuần túy, mục tiêu là Terraform hiểu địa chỉ mới chính là đối tượng đã được quản lý ở địa chỉ cũ. Terraform hỗ trợ hai cơ chế chính: **moved block** trong cấu hình và lệnh **terraform state mv**.

## 3. Kiểm kê trước khi thay đổi

Trước khi chỉnh cấu trúc, cần xác định resource nào đang được state quản lý và các phụ thuộc của chúng.

Một số lệnh đọc hữu ích:

~~~bash
terraform workspace show
terraform state list
terraform state show aws_db_instance.primary
terraform plan -refresh-only
~~~

- **terraform workspace show** xác nhận workspace hiện tại.
- **terraform state list** liệt kê địa chỉ resource trong state.
- **terraform state show** hiển thị binding và thuộc tính của một resource.
- **terraform plan -refresh-only** giúp xem khác biệt giữa state và trạng thái đọc được từ provider.

Refresh-only plan là bước chẩn đoán drift. Nếu tài nguyên đã bị thay đổi ngoài luồng, hãy xác định và xử lý khác biệt đó trước hoặc tách riêng khỏi refactor. Không gộp việc đổi địa chỉ với việc thay đổi hành vi tài nguyên nếu chưa có lý do.

Cần ghi lại:

- Backend, state key và workspace.
- Địa chỉ resource hiện tại.
- Remote ID hoặc tên định danh thật.
- Provider và alias đang dùng.
- Module và resource phụ thuộc.
- Thuộc tính có thể gây replacement.
- Dữ liệu hoặc dịch vụ chịu ảnh hưởng nếu resource bị thay thế.
- Các pipeline hoặc nhóm khác đang thao tác state.

## 4. Backup state trước khi refactor

State có thể chứa ID, cấu hình nội bộ và dữ liệu nhạy cảm. Trước thao tác di chuyển state, cần có bản backup có thể khôi phục và bảo vệ nó như một tài sản nhạy cảm.

Với Terraform, có thể xuất bản sao state:

~~~bash
terraform state pull > state-before-refactor.json
~~~

Lưu file ở vị trí được kiểm soát, giới hạn quyền đọc và xóa theo chính sách lưu giữ. Không commit file state vào Git hoặc gửi qua kênh không được bảo vệ.

Nếu backend hỗ trợ versioning, locking và recovery, hãy xác nhận các tính năng đó đang hoạt động. Backup cần gắn với workspace/state key, thời điểm, commit và người thực hiện. Không chỉ dựa vào bản state local cũ vì nó có thể không còn đồng bộ với remote backend.

Trước khi thay đổi, dừng hoặc điều phối các pipeline khác có thể apply cùng state. State locking bảo vệ thao tác ghi đồng thời trong phạm vi backend hỗ trợ; nó không thay thế việc phối hợp các thay đổi cấu hình và kế hoạch triển khai.

## 5. Dùng moved block để đổi địa chỉ có thể review

Moved block khai báo rằng một resource hoặc module đã chuyển từ địa chỉ cũ sang địa chỉ mới. Terraform dùng thông tin đó để cập nhật địa chỉ trong state khi lập kế hoạch và áp dụng.

Ví dụ đổi tên resource:

~~~hcl
moved {
  from = aws_s3_bucket.logs
  to   = aws_s3_bucket.application_logs
}

resource "aws_s3_bucket" "application_logs" {
  bucket = "company-payments-logs"
}
~~~

Khi Terraform đọc cấu hình, moved block cho biết địa chỉ mới tiếp tục đại diện cho đối tượng từng được quản lý ở địa chỉ cũ. Nếu thuộc tính cấu hình không thay đổi và không có drift, plan thường thể hiện resource đã được move thay vì destroy rồi create.

Moved block phù hợp với thay đổi có thể lưu trong repository và review như một phần của pull request. Nó cũng giúp người khác cập nhật state của họ theo cùng quy tắc khi áp dụng phiên bản cấu hình mới.

Với module dùng chung, nên giữ các moved block cần thiết trong phiên bản module đủ lâu để những state đang dùng phiên bản cũ có thể thực hiện migration. Chỉ loại bỏ quy tắc move khi đã có kế hoạch tương thích và xác nhận các consumer còn được hỗ trợ đã chuyển sang địa chỉ mới.

Moved block được hỗ trợ từ Terraform 1.1. Cần xác nhận phiên bản Terraform/OpenTofu và các tính năng tương ứng của môi trường đang dùng trước khi áp dụng.

## 6. Chuyển resource vào module

Một thay đổi phổ biến là chuyển resource từ root module vào module riêng để tái sử dụng.

Trước refactor:

~~~hcl
resource "aws_security_group" "app" {
  name   = "payments-app"
  vpc_id = var.vpc_id
}
~~~

Sau refactor, resource được đặt trong module compute:

~~~hcl
module "compute" {
  source = "./modules/compute"

  vpc_id = var.vpc_id
}
~~~

Trong module, resource có địa chỉ mới:

~~~text
module.compute.aws_security_group.app
~~~

Có thể khai báo move ở root module:

~~~hcl
moved {
  from = aws_security_group.app
  to   = module.compute.aws_security_group.app
}
~~~

Khi plan, Terraform có thể cập nhật binding từ địa chỉ root sang địa chỉ trong module mà không tạo security group mới, miễn là loại resource và cấu hình tương thích.

Nếu module cần provider alias, hãy truyền provider đúng qua thuộc tính providers của module. Việc đổi module mà vô tình đổi provider, account hoặc region có thể khiến resource bị đọc hoặc quản lý ở phạm vi khác. Xác minh provider configuration cùng với địa chỉ move.

## 7. Đổi tên hoặc di chuyển cả module

Có thể tái cấu trúc tên module khi tổ chức lại root configuration.

Ví dụ, module cũ:

~~~hcl
module "network" {
  source = "./modules/network"
}
~~~

Được đổi thành:

~~~hcl
module "platform_network" {
  source = "./modules/network"
}
~~~

Khai báo:

~~~hcl
moved {
  from = module.network
  to   = module.platform_network
}
~~~

Terraform sẽ di chuyển các địa chỉ con thuộc module theo địa chỉ module mới khi move được hỗ trợ. Cần xem plan để xác nhận tất cả resource con được nhận diện đúng.

Khi thay đổi source module cùng lúc với đổi địa chỉ, cần kiểm tra xem module mới có còn khai báo resource tương ứng, cùng provider, cùng thuộc tính và cùng dependency hay không. Tốt nhất tách thay đổi cấu trúc khỏi thay đổi chức năng để dễ xác định nguyên nhân nếu plan đề xuất replacement.

## 8. Chuyển từ count sang for_each với khóa ổn định

Một refactor thường gặp là chuyển từ danh sách có chỉ số sang map có khóa logic.

Cấu hình cũ:

~~~hcl
resource "aws_instance" "app" {
  count         = 2
  ami           = var.ami_id
  instance_type = var.instance_type
}
~~~

State có địa chỉ:

~~~text
aws_instance.app[0]
aws_instance.app[1]
~~~

Cấu hình mới:

~~~hcl
locals {
  app_instances = {
    web = {
      instance_type = "t3.small"
    }
    worker = {
      instance_type = "t3.medium"
    }
  }
}

resource "aws_instance" "app" {
  for_each = local.app_instances

  ami           = var.ami_id
  instance_type = each.value.instance_type
}
~~~

Địa chỉ mới dùng key:

~~~text
aws_instance.app["web"]
aws_instance.app["worker"]
~~~

Nếu instance ở index 0 trước đây chính là máy web, có thể khai báo:

~~~hcl
moved {
  from = aws_instance.app[0]
  to   = aws_instance.app["web"]
}

moved {
  from = aws_instance.app[1]
  to   = aws_instance.app["worker"]
}
~~~

Khóa của for_each nên ổn định và có ý nghĩa, chẳng hạn web, worker hoặc tên dịch vụ. Tránh tạo key từ ID chỉ có sau apply, timestamp hoặc dữ liệu thay đổi theo thứ tự. Nếu key thay đổi, Terraform có thể xem đó là địa chỉ khác và đề xuất tạo/xóa resource.

Trước khi move, lập bảng ánh xạ từng index cũ sang key mới. Không suy luận chỉ từ thứ tự danh sách nếu thứ tự đã từng thay đổi giữa các lần triển khai.

## 9. Khi nào dùng terraform state mv?

Moved block là lựa chọn tốt khi muốn ghi nhận việc di chuyển địa chỉ ngay trong mã. Lệnh **terraform state mv** hữu ích cho thao tác state trực tiếp, ví dụ trong quy trình chuyển đổi đã được kiểm soát hoặc khi phiên bản/tooling không hỗ trợ moved block.

Ví dụ đổi địa chỉ resource trong cùng state:

~~~bash
terraform state mv \
  aws_s3_bucket.logs \
  aws_s3_bucket.application_logs
~~~

Ví dụ chuyển địa chỉ vào module:

~~~bash
terraform state mv \
  aws_security_group.app \
  module.compute.aws_security_group.app
~~~

Lệnh này thay đổi địa chỉ binding trong state; nó không gọi API để đổi tên hoặc tạo lại tài nguyên cloud. Tuy vậy, đây là thao tác ghi state nên cần backup, locking, đúng workspace và phối hợp pipeline.

Không dùng đồng thời moved block và state mv cho cùng một lần di chuyển nếu chưa hiểu thứ tự và trạng thái sau từng bước. Chọn một cơ chế rõ ràng, sau đó chạy plan để xác minh.

## 10. Thay đổi cấu trúc thư mục không nhất thiết là thay đổi resource

Di chuyển file Terraform giữa các thư mục có thể thay đổi root module mà pipeline gọi, dù resource block vẫn giống nhau. Nếu thư mục mới trở thành một root module khác, Terraform có thể dùng backend/state khác hoặc địa chỉ resource khác.

Cần phân biệt:

- Chuyển file trong cùng root module: thường không đổi resource address.
- Chuyển resource sang child module: địa chỉ thay đổi, cần moved block hoặc state mv.
- Chuyển root module/backend: có thể thay đổi phạm vi state và quy trình triển khai.
- Đổi workspace hoặc state key: không tự động di chuyển resource binding.
- Đổi provider/account/region: có thể khiến cùng địa chỉ tham chiếu tới một môi trường khác.

Đừng coi thao tác move folder là thay đổi thuần túy về filesystem. Xác minh working directory, backend config, workspace, provider và lệnh pipeline sau khi tái cấu trúc.

## 11. Tiếp nhận tài nguyên đã tồn tại bằng import

Không phải mọi hạ tầng đều được tạo từ Terraform. Có thể một bucket, database hoặc network đã được tạo thủ công hay bởi công cụ khác và giờ cần đưa vào quản lý.

Import liên kết đối tượng hiện có với resource address trong state. Import không tự động tạo ra cấu hình hoàn chỉnh và không bảo đảm plan sau đó không thay đổi tài nguyên.

Ví dụ dùng import block:

~~~hcl
import {
  to = aws_s3_bucket.logs
  id = "company-payments-logs"
}

resource "aws_s3_bucket" "logs" {
  bucket = "company-payments-logs"
}
~~~

Import block được hỗ trợ từ Terraform 1.5. Có thể dùng lệnh terraform import trong quy trình phù hợp:

~~~bash
terraform import aws_s3_bucket.logs company-payments-logs
~~~

Sau import, cần hoàn thiện cấu hình để phản ánh các thuộc tính mong muốn và chạy plan. Provider có thể đọc được thuộc tính computed, default hoặc cấu hình hiện tại khác với những gì mã khai báo. Plan có thể đề xuất update hoặc replacement nếu cấu hình chưa khớp.

Không apply ngay chỉ vì import thành công. Đọc kỹ plan, xác nhận remote identity và bảo đảm các thay đổi dự kiến đúng với mục tiêu tiếp nhận.

## 12. Phân biệt import, state mv và state rm

Ba thao tác này có ý nghĩa khác nhau:

| Thao tác | Thay đổi gì? | Tài nguyên thật trên cloud |
|---|---|---|
| moved block | Khai báo địa chỉ cũ chuyển sang địa chỉ mới | Không tự tạo/xóa resource |
| terraform state mv | Di chuyển binding giữa hai địa chỉ trong state | Không tự tạo/xóa resource |
| import | Tạo binding từ địa chỉ Terraform tới resource đã tồn tại | Không tạo resource mới |
| terraform state rm | Xóa binding khỏi state | Không xóa resource thật |

**terraform state rm** không phải lệnh xóa tài nguyên cloud. Nó khiến Terraform ngừng quản lý binding đó trong state. Nếu resource block vẫn còn trong cấu hình, plan sau đó có thể đề xuất tạo một resource mới. Nếu resource cũ vẫn tồn tại, có thể phát sinh xung đột hoặc trùng lặp.

Chỉ dùng state rm khi chủ đích là chuyển quyền quản lý hoặc ngừng quản lý resource, và đã có kế hoạch tiếp nhận ở nơi khác hoặc xử lý tài nguyên rõ ràng. Không dùng nó như cách chữa lỗi plan destroy/create do refactor.

## 13. Tách hoặc chuyển tài nguyên giữa các state

Tách một root configuration thành nhiều state có thể giúp phân quyền và giảm blast radius, nhưng đây là thay đổi vận hành nhạy cảm hơn việc move resource trong cùng state.

Ví dụ, trước đây một state quản lý network, database và compute; sau đó nhóm muốn data foundation có state riêng, workload có state riêng.

Cần lập kế hoạch:

1. Xác định resource nào chuyển sang state mới.
2. Dừng các pipeline có thể apply hai state liên quan.
3. Backup cả state nguồn và state đích.
4. Xác định cơ chế chuyển binding được hỗ trợ cho backend và phiên bản đang dùng.
5. Nếu dùng quy trình import/adoption, đưa binding vào state đích và kiểm tra plan ở state đích khi cả hai pipeline vẫn đang bị khóa.
6. Sau khi xác nhận state đích nhận đúng remote identity, loại bỏ binding khỏi state nguồn bằng quy trình phù hợp; đồng thời cập nhật cấu hình nguồn để nó không còn khai báo resource đó.
7. Trong toàn bộ thời gian chuyển giao, không cho hai state cùng chạy apply lên resource. Tránh để source plan tạo lại resource sau khi binding đã được chuyển.
8. Hoàn thiện cấu hình và interface outputs giữa các state.
9. Chạy plan ở cả hai phía và xác nhận không có create/destroy ngoài dự kiến.
10. Chỉ bật lại pipeline sau khi ownership đã rõ.
11. Lưu bản backup và bằng chứng bàn giao.

Không giả định state mv thông thường có thể chuyển trực tiếp giữa mọi remote backend. Khả năng phụ thuộc backend, phiên bản và quy trình migration. Thực hiện theo tài liệu của backend cụ thể; không tự chỉnh JSON state bằng tay nếu không có quy trình phục hồi và kiểm tra chuyên biệt.

## 14. Giữ nguyên dữ liệu và các thuộc tính định danh

Khi refactor resource có dữ liệu, hãy nhận diện thuộc tính nào có thể khiến provider thay thế resource.

Các thuộc tính cần chú ý tùy loại resource:

- Database identifier, engine, storage và encryption key.
- Bucket name, region, versioning và ownership controls.
- Volume ID, availability zone, filesystem và attachment.
- Network ID, subnet CIDR, route và address allocation.
- KMS key ARN và policy.
- PersistentVolume, claim và reclaim policy.
- DNS name hoặc endpoint được ứng dụng tiêu thụ.

Provider schema xác định thuộc tính nào có thể cập nhật tại chỗ và thuộc tính nào buộc replacement. Không nên đoán từ tên thuộc tính. Đọc plan và tài liệu provider của đúng phiên bản.

Với database hoặc storage, xác minh backup, snapshot, retention và khả năng restore trước mọi thay đổi có thể thay thế hoặc xóa. Giữ nguyên resource address không bảo đảm dữ liệu an toàn nếu một thuộc tính cấu hình vẫn buộc resource replacement.

### Tách refactor khỏi thay đổi hành vi

Nếu cùng lúc đổi tên resource, đổi instance type, đổi encryption key và thay storage, plan sẽ khó review hơn. Nên thực hiện theo các bước riêng:

1. Di chuyển địa chỉ, giữ nguyên thuộc tính.
2. Review plan và xác nhận không có replacement.
3. Merge/apply refactor.
4. Sau đó thực hiện thay đổi thuộc tính trong một pull request riêng với đánh giá tác động.

Cách này giúp phân biệt thay đổi cấu trúc state với thay đổi thực tế trên cloud.

## 15. Dùng plan làm bằng chứng xác minh

Sau khi thêm moved block hoặc thực hiện state mv, tạo plan:

~~~bash
terraform plan -out=refactor.tfplan
terraform show refactor.tfplan
~~~

Với refactor thuần túy, kỳ vọng là Terraform nhận diện các resource đã được move và không đề xuất tạo mới hoặc xóa chúng. Plan có thể hiển thị thông báo resource has moved hoặc địa chỉ cũ và mới.

Cần xem từng resource, đặc biệt:

- Có action create không?
- Có action destroy không?
- Có action replace không?
- Resource nào được chuyển địa chỉ?
- Remote ID có còn giống trước refactor không?
- Provider hoặc region có bị đổi không?
- Có drift hoặc update thuộc tính ngoài ý muốn không?
- Data source hoặc dependency có bị thay đổi không?

Một plan không có create/destroy là tín hiệu tốt cho refactor thuần túy, nhưng vẫn phải đọc các update và xác minh trạng thái thật. Nếu plan có replacement, dừng lại và tìm nguyên nhân trước khi apply.

Khi đã review, apply đúng saved plan theo quy trình CI/CD của môi trường. Nếu state thay đổi khiến saved plan stale, tạo plan mới và review lại.

## 16. Di chuyển resource có phụ thuộc

Resource thường có dependency graph. Ví dụ, instance tham chiếu subnet, security group và IAM role; ứng dụng tham chiếu database endpoint. Khi move resource vào module, cần giữ nguyên các dependency và truyền output/input phù hợp.

Một refactor module có thể cần:

- Đưa resource liên quan vào cùng module nếu chúng có vòng đời chung.
- Công bố output cần thiết.
- Nhận input từ module nền tảng.
- Truyền provider alias đúng.
- Giữ nguyên dependency graph.
- Tránh tạo vòng phụ thuộc giữa module.
- Kiểm tra resource được tham chiếu qua data source hoặc remote state.

Ví dụ:

~~~hcl
module "network" {
  source = "./modules/network"
}

module "compute" {
  source = "./modules/compute"

  subnet_id         = module.network.private_subnet_id
  security_group_id = module.network.app_security_group_id
}
~~~

Khi tái cấu trúc module network, cần bảo đảm output vẫn đại diện cùng subnet và security group. Nếu vô tình tạo network mới thay vì move network cũ, compute có thể được chuyển sang một môi trường khác dù tên output vẫn giống.

## 17. Provider, alias và account phải được giữ đúng

Một địa chỉ resource giống nhau trong hai provider configuration không nhất thiết trỏ tới cùng một nơi. Provider có thể khác account, region, endpoint hoặc credentials.

Ví dụ module dùng provider alias:

~~~hcl
provider "aws" {
  alias  = "primary"
  region = var.primary_region
}

module "data" {
  source = "./modules/data"

  providers = {
    aws = aws.primary
  }
}
~~~

Khi di chuyển module hoặc resource, kiểm tra provider mapping và alias. Nếu resource bị quản lý bằng provider khác, Terraform có thể đọc nhầm account/region hoặc báo lỗi khi refresh.

Không dùng cùng một resource address để chuyển ngầm giữa hai account. Chuyển tài nguyên giữa account/region thường là một migration thực tế, có thể cần snapshot, copy, import và cutover; nó khác với refactor địa chỉ trong cùng state.

## 18. Quy trình refactor an toàn theo từng bước

Một quy trình tổng quát:

1. **Xác nhận phạm vi:** workspace, backend, account, region và commit.
2. **Kiểm kê:** liệt kê resource address, remote ID, provider và dependency.
3. **Kiểm tra drift:** chạy refresh-only plan và xử lý khác biệt có chủ đích.
4. **Backup state:** lưu bản backup an toàn và xác nhận khả năng khôi phục.
5. **Đóng băng apply cạnh tranh:** điều phối pipeline và locking.
6. **Chọn cơ chế move:** moved block hoặc state mv; dùng import cho resource đã tồn tại nhưng chưa có binding.
7. **Giữ cấu hình tương đương:** chưa đổi thuộc tính làm replacement trong cùng bước refactor.
8. **Tạo plan:** xem địa chỉ move, create, update, replace và destroy.
9. **Review dữ liệu:** kiểm tra database, bucket, volume, key và backup.
10. **Apply đúng plan:** dùng pipeline và approval phù hợp.
11. **Xác minh sau apply:** state list, remote ID, health và kết nối ứng dụng.
12. **Cập nhật tài liệu:** ghi địa chỉ mới, ownership và quy trình vận hành.

~~~mermaid
flowchart TD
    A["Kiểm kê state và remote identity"] --> B["Backup state và khóa thay đổi cạnh tranh"]
    B --> C["Chọn moved block / state mv / import"]
    C --> D["Refactor mã, giữ nguyên thuộc tính"]
    D --> E["Tạo và review plan"]
    E --> F{"Có create/destroy/replace ngoài dự kiến?"}
    F -->|Có| G["Dừng, điều tra và sửa kế hoạch"]
    G --> D
    F -->|Không| H["Apply saved plan"]
    H --> I["Xác minh state, remote ID và dữ liệu"]
    I --> J["Cập nhật ownership và tài liệu"]
~~~

## 19. Những lỗi thường gặp

**Chỉ đổi tên resource block.** Terraform có thể xem địa chỉ cũ bị xóa và địa chỉ mới cần tạo. Dùng moved block hoặc state mv để giữ binding.

**Nhầm resource address với remote ID.** Đổi tên logic không có nghĩa phải đổi resource thật. Ghi lại remote identity trước và sau refactor.

**Chuyển count sang for_each mà không ánh xạ index.** Terraform có thể tạo/xóa instance do key mới. Lập bảng ánh xạ và dùng khóa ổn định.

**Cho rằng module mới tự nhận state cũ.** Chuyển resource vào module làm thay đổi address. Cần moved block hoặc state mv.

**Dùng state rm để sửa plan.** State rm chỉ xóa binding, không xóa resource cloud. Nếu không có quy trình import/ownership mới, Terraform có thể tạo resource trùng hoặc mất quản lý.

**Import nhưng không hoàn thiện cấu hình.** Import chỉ liên kết resource. Plan sau đó có thể thay đổi hoặc thay thế nếu cấu hình không khớp.

**Refactor cùng lúc với thay đổi thuộc tính lớn.** Khó xác định create/destroy xuất phát từ move hay thay đổi chức năng. Tách thành các bước riêng.

**Bỏ qua provider alias hoặc workspace.** Resource có thể được đọc từ account/region khác. Xác minh backend, workspace và provider trước khi plan.

**Không backup state hoặc không dừng pipeline khác.** Một thao tác state có thể xung đột với apply khác hoặc khó khôi phục. Backup và điều phối locking trước khi thực hiện.

**Chỉ kiểm tra plan summary.** Một dòng tổng kết có thể che khuất replacement database hoặc thay đổi encryption. Đọc từng resource quan trọng.

**Coi prevent_destroy là bảo đảm tuyệt đối.** Lifecycle rule có giới hạn và không thay thế deletion protection, IAM policy, backup và review.

## 20. Ghi nhớ

Tái cấu trúc IaC an toàn đòi hỏi phân biệt địa chỉ resource trong mã với danh tính tài nguyên thật trên cloud. Khi đổi tên resource, chuyển vào module hoặc thay cách đánh địa chỉ instance, hãy di chuyển state binding bằng moved block hoặc state mv. Khi tiếp nhận resource tạo sẵn, dùng import rồi hoàn thiện cấu hình và review plan.

Trước mọi thao tác, kiểm kê resource, remote ID, provider, dependency và backend; backup state; điều phối pipeline; giữ nguyên các thuộc tính có thể gây replacement trong bước refactor; rồi kiểm tra plan để bảo đảm không có create/destroy ngoài dự kiến. Với database, bucket, volume và encryption key, cần thêm backup/restore và deletion safeguards. Chỉ apply sau khi địa chỉ mới, remote identity và tác động dữ liệu đã được xác minh.
