# Sử dụng moved block để ghi nhận thay đổi địa chỉ tài nguyên

Trong Terraform, địa chỉ resource là một phần của danh tính mà Terraform dùng để liên kết cấu hình với đối tượng được quản lý trong state. Khi đổi tên resource, chuyển resource vào module con hoặc đổi tên module, địa chỉ trong HCL có thể thay đổi dù đối tượng trên cloud vẫn là cùng một đối tượng. Nếu Terraform không biết hai địa chỉ cũ và mới đại diện cho cùng một đối tượng, plan có thể đề xuất xóa resource cũ và tạo resource mới.

Khối `moved` cho phép khai báo tường minh rằng một địa chỉ Terraform trước đây đã được chuyển sang địa chỉ mới. Terraform dùng thông tin này để cập nhật binding trong state trước khi lập kế hoạch cho cấu hình mới. Nhờ đó, việc tổ chức lại mã nguồn có thể được thực hiện mà không buộc hạ tầng phải bị thay thế chỉ vì tên hoặc vị trí resource thay đổi.

Bài này trình bày cấu trúc địa chỉ Terraform, cú pháp `moved` block, các trường hợp đổi tên và di chuyển resource/module, cách xử lý `count` và `for_each`, quy trình review plan, cũng như cách duy trì tương thích khi phát hành module dùng chung.

## 1. Địa chỉ Terraform xác định vị trí của resource trong cấu hình

Terraform không chỉ nhận diện một đối tượng bằng ID do cloud provider cấp. Terraform còn quản lý một địa chỉ cấu hình để biết đối tượng đó thuộc resource block nào và thuộc module instance nào.

Ví dụ:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Địa chỉ của resource này trong root module là:

```text
aws_instance.application
```

Nếu resource nằm trong module:

```hcl
module "compute" {
  source = "./modules/compute"
}
```

và module con khai báo `aws_instance.server`, địa chỉ đầy đủ có dạng:

```text
module.compute.aws_instance.server
```

Khi module hoặc resource có `count`/`for_each`, địa chỉ còn có instance key, ví dụ:

```text
aws_instance.application[0]
aws_instance.application["api"]
module.compute["primary"].aws_instance.server
```

Địa chỉ này là khóa liên kết giữa cấu hình và state. Đổi tên block hoặc chuyển vị trí có thể làm địa chỉ thay đổi dù ID cloud không đổi. Đây là lý do cần một cơ chế ghi nhận việc di chuyển.

## 2. Vì sao cần moved block?

Giả sử resource ban đầu có tên `aws_instance.web`, sau đó nhóm muốn đổi tên thành `aws_instance.application` để thống nhất quy ước:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Sau refactor:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Nếu chỉ đổi tên mà không cung cấp thông tin di chuyển, Terraform có thể hiểu `aws_instance.web` đã bị loại bỏ và `aws_instance.application` là resource mới. Plan khi đó có thể hiển thị destroy/create.

Thêm `moved` block:

```hcl
moved {
  from = aws_instance.web
  to   = aws_instance.application
}
```

Khối này thông báo cho Terraform rằng địa chỉ cũ `aws_instance.web` được chuyển sang `aws_instance.application`. Terraform cập nhật địa chỉ binding trong state rồi tiếp tục so sánh cấu hình mới với đối tượng đã có.

`moved` block không tạo một resource mới trên cloud và cũng không tự thay đổi thuộc tính của resource. Nó ghi nhận thay đổi địa chỉ trong Terraform state. Plan vẫn có thể đề xuất update hoặc replace nếu các thuộc tính HCL thực sự thay đổi.

## 3. Cú pháp và phiên bản Terraform

Cấu trúc cơ bản:

```hcl
moved {
  from = <old-address>
  to   = <new-address>
}
```

`from` và `to` là địa chỉ Terraform, không phải chuỗi được đặt trong dấu ngoặc kép. Chúng phải là các địa chỉ tĩnh mà Terraform có thể xác định khi phân tích cấu hình.

`moved` block được hỗ trợ từ Terraform 1.1.0. Root module hoặc module công bố block này cần khai báo phiên bản tối thiểu phù hợp:

```hcl
terraform {
  required_version = ">= 1.1.0"
}
```

Không đặt biểu thức động, biến hoặc hàm vào `from`/`to`. `moved` block là chỉ dẫn migration tĩnh để Terraform có thể xác định quan hệ giữa địa chỉ cũ và mới trước khi lập kế hoạch.

## 4. Đổi tên một resource trong cùng module

Đây là trường hợp đơn giản nhất. Ban đầu:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
}
```

Sau khi đổi tên block:

```hcl
resource "aws_s3_bucket" "audit_logs" {
  bucket = var.logs_bucket_name
}

moved {
  from = aws_s3_bucket.logs
  to   = aws_s3_bucket.audit_logs
}
```

Terraform tìm binding cũ và chuyển nó sang địa chỉ mới. Nếu thuộc tính cấu hình không đổi, plan thường cho biết resource đã được chuyển và không đề xuất thay thế chỉ vì tên block thay đổi.

Đổi tên block không đổi tên bucket trên AWS. Tên bucket là thuộc tính cấu hình và chịu quy tắc riêng của dịch vụ. `moved` block chỉ xử lý địa chỉ Terraform.

## 5. Đổi tên module call

Địa chỉ resource bao gồm tên module call. Vì vậy, đổi tên module cũng có thể làm thay đổi địa chỉ của tất cả resource bên trong module.

Trước refactor:

```hcl
module "app" {
  source = "./modules/application"
}
```

Sau refactor:

```hcl
module "application" {
  source = "./modules/application"
}

moved {
  from = module.app
  to   = module.application
}
```

Di chuyển toàn bộ module instance bằng một `moved` block ở root module giúp Terraform chuyển các địa chỉ con theo module path mới. Không cần khai báo riêng một block cho từng resource con khi ý định là chuyển cả module instance.

Nếu module call dùng `count` hoặc `for_each`, địa chỉ module cũng có instance key. Khi chuyển toàn bộ module collection, hãy kiểm tra địa chỉ cũ/mới và plan của từng instance; nếu chỉ một số instance được đổi key, cần khai báo ánh xạ cụ thể cho những instance đó.

## 6. Chuyển resource từ root module vào module con

Khi một cấu hình lớn được chia thành module chuyên trách, resource có thể chuyển từ root module vào module con. Ví dụ ban đầu:

```hcl
resource "aws_instance" "api" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

Sau refactor, root module gọi module compute:

```hcl
module "compute" {
  source = "./modules/compute"

  ami_id        = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

moved {
  from = aws_instance.api
  to   = module.compute.aws_instance.server
}
```

Trong module con `modules/compute`, resource được khai báo:

```hcl
resource "aws_instance" "server" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

Địa chỉ cũ ở root module được chuyển sang địa chỉ có tiền tố `module.compute`. Terraform có thể tiếp tục quản lý cùng instance trên cloud nếu loại resource và dữ liệu state tương thích.

Khi thực hiện, cần kiểm tra các tham chiếu tới resource cũ trong output, policy, data flow và các module khác. Chuyển địa chỉ state không tự sửa những tham chiếu HCL đã đổi tên.

## 7. Chuyển resource giữa các module con

Một trường hợp khác là resource đang nằm trong module tổng hợp nhưng sau đó được chuyển sang module chuyên trách.

Ví dụ địa chỉ cũ:

```text
module.platform.aws_db_instance.primary
```

Địa chỉ mới:

```text
module.database.aws_db_instance.primary
```

Ở root module, khai báo:

```hcl
moved {
  from = module.platform.aws_db_instance.primary
  to   = module.database.aws_db_instance.primary
}
```

Module đích phải được khai báo và chứa resource tại địa chỉ mới. Terraform dùng block ở root module để nhận diện việc di chuyển giữa hai nhánh module trong cùng cấu hình/state.

Nếu module cũ và mới được phát hành như hai module độc lập cho các nhóm khác nhau, cần xác định rõ nơi đặt migration block. Migration phải được khai báo trong cấu hình có thể nhìn thấy cả địa chỉ cũ và địa chỉ mới của cùng state.

## 8. Di chuyển resource có count

Resource dùng `count` có địa chỉ instance theo chỉ số số nguyên. Ví dụ:

```hcl
resource "aws_instance" "worker" {
  count         = length(var.worker_amis)
  ami           = var.worker_amis[count.index]
  instance_type = "t3.small"
}
```

Địa chỉ các instance có dạng:

```text
aws_instance.worker[0]
aws_instance.worker[1]
```

Nếu đổi tên resource block nhưng vẫn giữ cách đánh chỉ số, có thể khai báo di chuyển cả resource:

```hcl
resource "aws_instance" "batch_worker" {
  count         = length(var.worker_amis)
  ami           = var.worker_amis[count.index]
  instance_type = "t3.small"
}

moved {
  from = aws_instance.worker
  to   = aws_instance.batch_worker
}
```

Terraform chuyển các instance từ địa chỉ resource cũ sang resource mới tương ứng. Nếu chỉ muốn di chuyển một instance cụ thể, có thể dùng địa chỉ có index ở cả hai đầu:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = aws_instance.batch_worker[0]
}
```

Khi thay đổi số lượng hoặc thứ tự phần tử, không nên mặc định rằng index cũ vẫn đại diện cùng một máy chủ. Hãy đối chiếu từng instance với ý nghĩa thực tế và kiểm tra plan để tránh gán nhầm state.

## 9. Chuyển từ count sang for_each

Chuyển từ `count` sang `for_each` thường giúp địa chỉ instance ổn định hơn vì key có ý nghĩa thay vì phụ thuộc vị trí trong list.

Trước:

```hcl
resource "aws_instance" "worker" {
  count         = length(var.worker_amis)
  ami           = var.worker_amis[count.index]
  instance_type = "t3.small"
}
```

Sau:

```hcl
variable "workers" {
  type = map(string)
}

resource "aws_instance" "worker" {
  for_each      = var.workers
  ami           = each.value
  instance_type = "t3.small"
}
```

Nếu instance cũ ở index 0 tương ứng với worker key `api`, cần ánh xạ chính xác:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["api"]
}
```

Lặp lại cho các instance còn lại, với key phản ánh đúng đối tượng đang tồn tại:

```hcl
moved {
  from = aws_instance.worker[1]
  to   = aws_instance.worker["scheduler"]
}
```

Không suy ra key chỉ từ thứ tự list nếu list có thể thay đổi. Nên tạo bảng đối chiếu index cũ với key mới dựa trên thuộc tính ổn định như instance ID, vai trò hoặc tên workload. Mỗi instance phải được ánh xạ đúng một lần.

## 10. Di chuyển instance khi đổi key for_each

Resource dùng `for_each` có địa chỉ instance theo key:

```text
aws_instance.service["frontend"]
aws_instance.service["backend"]
```

Nếu nhóm đổi key từ `frontend` sang `web`, có thể khai báo:

```hcl
moved {
  from = aws_instance.service["frontend"]
  to   = aws_instance.service["web"]
}
```

Block này giữ binding của instance khi key thay đổi. Cần cập nhật mọi tham chiếu dùng key cũ, chẳng hạn `aws_instance.service["frontend"].id`, sang key mới.

Nếu đổi nhiều key, khai báo một block cho mỗi ánh xạ. `moved` block không hỗ trợ vòng lặp để sinh migration tự động từ map; các địa chỉ cần được viết tường minh và review được.

Không dùng một moved block có địa chỉ nguồn và đích trùng hoặc tạo chuỗi ánh xạ mâu thuẫn. Một địa chỉ đích không nên được nhận đồng thời từ nhiều địa chỉ nguồn.

## 11. Đổi cả địa chỉ resource và kiểu resource

Phần lớn refactor chỉ đổi tên hoặc module path trong khi resource type vẫn giữ nguyên. Một số tình huống nâng cao có thể chuyển state giữa hai resource type khác nhau, nhưng chỉ thực hiện được khi provider hỗ trợ cơ chế chuyển đổi state tương ứng và phiên bản Terraform/provider có hỗ trợ.

Không giả định rằng có thể chuyển tùy ý `aws_instance` thành một resource type khác chỉ bằng cách sửa `from` và `to`. Trước khi thực hiện:

- Kiểm tra tài liệu của Terraform và provider về resource state move.
- Xác nhận hai resource type có thể chuyển đổi state an toàn.
- Đọc hướng dẫn migration và giới hạn phiên bản.
- Tạo backup state theo quy trình backend.
- Thử trong môi trường có state đại diện và review plan.

Nếu provider không hỗ trợ chuyển đổi, cần thiết kế migration khác. Có thể phải tạo resource mới, chuyển dữ liệu hoặc traffic, xác nhận hoạt động rồi mới loại bỏ resource cũ. Không dùng moved block để che giấu một thay đổi kiến trúc không tương thích.

## 12. Terraform xử lý moved block trong plan như thế nào?

Khi chạy plan, Terraform đọc các `moved` block và so sánh địa chỉ cũ với địa chỉ mới trong state. Nếu tìm thấy binding tại địa chỉ nguồn, Terraform chuyển binding sang địa chỉ đích trước khi tính toán những thay đổi còn lại.

Quy trình khái quát:

1. Đọc cấu hình và xác định các địa chỉ resource/module hiện tại.
2. Tìm state binding theo địa chỉ cũ được khai báo trong `from`.
3. Chuyển binding sang địa chỉ `to` nếu phù hợp.
4. Refresh và so sánh thuộc tính với cấu hình mới.
5. Tạo plan cho những thay đổi thuộc tính còn lại.

Plan có thể hiển thị thông báo resource đã được moved từ địa chỉ cũ sang địa chỉ mới. Khi refactor chỉ thay đổi địa chỉ, mục tiêu là không có hành động destroy/create ngoài dự kiến.

Việc chuyển binding là thao tác state; apply kế hoạch đã duyệt sẽ ghi nhận state theo địa chỉ mới. Nếu plan đồng thời có update thuộc tính, đó là thay đổi riêng cần review.

## 13. Quy trình sử dụng moved block an toàn

Một quy trình refactor có thể thực hiện theo các bước:

1. Xác định địa chỉ hiện tại bằng `terraform state list` và đối chiếu với HCL.
2. Ghi lại địa chỉ đích dự kiến sau refactor.
3. Tạo backup state theo quy trình của backend trước thay đổi có rủi ro.
4. Di chuyển hoặc đổi tên resource/module trong HCL.
5. Thêm `moved` block ánh xạ từ địa chỉ cũ sang địa chỉ mới.
6. Chạy `terraform fmt` và `terraform validate`.
7. Tạo plan và kiểm tra thông báo moved.
8. Xác nhận không có destroy/create ngoài ý định; xem riêng mọi update/replace khác.
9. Review pull request và phê duyệt theo quy trình môi trường.
10. Apply plan đã duyệt và kiểm tra state sau migration.
11. Kiểm tra output, dependency và hành vi ứng dụng.

Ví dụ các lệnh quan sát:

```bash
terraform state list
terraform plan -out=refactor.tfplan
terraform show refactor.tfplan
terraform state list
```

Không chạy `terraform state mv` cùng lúc với một `moved` block cho cùng một ánh xạ. Chọn một cơ chế migration phù hợp và tránh để hai thao tác cùng cố chuyển một binding.

## 14. Đọc plan để phát hiện migration sai

Sau khi thêm `moved` block, không chỉ tìm từ khóa “moved” rồi kết luận thành công. Hãy kiểm tra:

- Địa chỉ nguồn có đúng với state hiện tại không?
- Địa chỉ đích có khớp resource/module mới trong HCL không?
- Resource có được chuyển đúng instance key không?
- Có resource nào bị destroy hoặc create vì thiếu mapping không?
- Có resource nào bị replace do thuộc tính cấu hình thay đổi không?
- Output và các tham chiếu downstream có được cập nhật không?
- Plan có tác động ngoài phạm vi refactor không?

Nếu Terraform báo địa chỉ nguồn không tồn tại, có thể state đã được di chuyển trước đó, workspace đang dùng khác, hoặc địa chỉ cũ không chính xác. Kiểm tra state và workspace trước khi sửa migration block.

Nếu địa chỉ đích đã có một object khác trong state, Terraform không thể tùy tiện ghi đè binding. Cần xác minh object nào là chủ sở hữu và lập kế hoạch xử lý xung đột trước khi tiếp tục.

## 15. moved block và terraform state mv khác nhau thế nào?

Hai cách đều có thể thay đổi địa chỉ binding trong state nhưng phục vụ quy trình khác nhau:

| Tiêu chí | `moved` block | `terraform state mv` |
| --- | --- | --- |
| Cách khai báo | Trong HCL, có thể review cùng pull request | Lệnh CLI chạy trực tiếp trên state |
| Khả năng lặp lại | Có, mọi state dùng cấu hình có thể áp dụng migration | Cần chạy riêng cho từng state |
| Lưu dấu migration trong repository | Có | Không tự tạo migration block |
| Phù hợp | Refactor có kiểm soát, module dùng chung, nhiều workspace | Thao tác state thủ công hoặc migration đặc biệt |
| Kiểm tra | Thể hiện trong plan trước apply | Cần backup và xác minh kết quả state sau lệnh |

Ví dụ lệnh CLI:

```bash
terraform state mv \
  aws_instance.web \
  aws_instance.application
```

Lệnh này thực hiện thay đổi địa chỉ state ngay khi chạy. Trong khi đó, `moved` block ghi migration vào cấu hình và Terraform xử lý nó trong quy trình plan/apply.

Với module tái sử dụng được nhiều nhóm gọi, `moved` block thường thuận tiện hơn vì migration đi cùng phiên bản module. Với thao tác một lần trên state cụ thể, `state mv` có thể phù hợp nếu đã có backup, khóa state và quy trình phê duyệt.

## 16. Giữ moved block để hỗ trợ state cũ

Một `moved` block có thể là một phần của hợp đồng nâng cấp module. Giả sử phiên bản 1 của module dùng địa chỉ `aws_instance.web`; phiên bản 2 đổi thành `aws_instance.application` và thêm moved block.

Người dùng module nâng cấp lên phiên bản 2 có state cũ sẽ được Terraform hướng dẫn chuyển địa chỉ. Nếu nhà cung cấp module xóa moved block quá sớm, người dùng có state chưa được nâng cấp có thể gặp plan destroy/create khi chuyển sang phiên bản mới.

Vì vậy:

- Giữ moved block trong các phiên bản module tiếp theo theo chính sách tương thích.
- Chỉ cân nhắc loại bỏ khi đã có cơ sở rằng các state được hỗ trợ đều đã đi qua migration.
- Với module công khai hoặc dùng chung, ưu tiên giữ migration history lâu dài nếu chi phí duy trì thấp.
- Ghi rõ phiên bản module nào giới thiệu thay đổi địa chỉ.
- Cung cấp hướng dẫn nếu người dùng bỏ qua nhiều phiên bản module.

Mỗi root module/workspace có state riêng. Một nhóm có thể đã nâng cấp staging nhưng production vẫn còn state cũ; việc giữ moved block giúp production vẫn có đường migration khi được nâng cấp sau.

## 17. moved block không thay thế quy trình chuyển state giữa backend

`moved` block xử lý thay đổi địa chỉ trong phạm vi state mà cấu hình đang quản lý. Nó không tự chuyển state từ backend này sang backend khác, không hợp nhất hai state và không chuyển ownership giữa hai hệ thống Terraform độc lập.

Nếu cần chuyển resource từ một state sang state khác, phải có quy trình migration riêng:

- Xác định state nguồn và state đích.
- Ngăn các pipeline hoặc người vận hành cùng ghi hai state trong thời gian chuyển.
- Backup cả hai state.
- Chuyển binding bằng công cụ/quy trình phù hợp, hoặc import vào state đích và loại binding khỏi state nguồn theo thứ tự đã thiết kế.
- Kiểm tra không có hai state cùng quản lý một đối tượng.
- Tạo plan ở cả hai phía trước khi tiếp tục apply.

Không dùng `moved` block để giải quyết việc một resource được chuyển sang repository hoặc backend độc lập mà không có quan hệ state chung.

## 18. Các giới hạn và lỗi thường gặp

Một số trường hợp cần chú ý:

- `from` không khớp địa chỉ đang có trong state.
- `to` chưa tồn tại trong cấu hình mới.
- Hai địa chỉ nguồn cùng trỏ tới một đích.
- Địa chỉ đích đã có binding của đối tượng khác.
- Instance key bị ánh xạ sai khi đổi `count` sang `for_each`.
- Module/resource mới có thuộc tính khác và plan cần update hoặc replace.
- Người dùng module đang chạy phiên bản Terraform thấp hơn 1.1.
- Migration được thêm vào một root module nhưng plan thực tế chạy ở root module khác.
- State đã được di chuyển thủ công nhưng moved block vẫn mô tả một mapping không còn phù hợp với các state còn lại.

Khi gặp lỗi, hãy kiểm tra địa chỉ và state trước. Không xóa resource khỏi state hoặc thêm `-target` chỉ để làm plan hết lỗi mà chưa hiểu nguyên nhân.

## 19. Ví dụ refactor hoàn chỉnh: đổi tên resource và module

Giả sử root module ban đầu:

```hcl
module "app" {
  source = "./modules/application"
}
```

Trong module application có:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Nhóm muốn đổi tên module thành `application` và resource thành `server`. Cấu hình sau refactor:

```hcl
module "application" {
  source = "./modules/application"
}

moved {
  from = module.app
  to   = module.application
}
```

Trong module application, resource đổi thành:

```hcl
resource "aws_instance" "server" {
  ami           = var.ami_id
  instance_type = var.instance_type
}

moved {
  from = aws_instance.web
  to   = aws_instance.server
}
```

Ở root module, block đầu tiên chuyển toàn bộ module instance từ `module.app` sang `module.application`. Trong module con, block thứ hai chuyển địa chỉ resource bên trong module từ `aws_instance.web` sang `aws_instance.server`.

Trước khi apply, cần chạy plan ở root module sử dụng module này. Kiểm tra toàn bộ địa chỉ được chuyển, không có destroy/create ngoài dự kiến và các output của module vẫn được root module sử dụng đúng.

## 20. Checklist review moved block

- [ ] Đã xác định địa chỉ cũ từ state thực tế.
- [ ] Địa chỉ mới tồn tại trong HCL sau refactor.
- [ ] `from` và `to` là địa chỉ tĩnh, chính xác.
- [ ] Resource/module type và khả năng chuyển state tương thích.
- [ ] Instance key được ánh xạ đúng khi dùng `count` hoặc `for_each`.
- [ ] Không có mapping xung đột hoặc nhiều nguồn về một đích.
- [ ] Có backup state theo quy trình trước migration rủi ro.
- [ ] Plan hiển thị move như dự kiến.
- [ ] Không có destroy/create ngoài ý định.
- [ ] Mọi update/replace còn lại đã được giải thích và review.
- [ ] Output, tham chiếu và dependency downstream đã được cập nhật.
- [ ] Moved block được giữ đủ lâu để hỗ trợ state cũ ở các workspace/module consumer.
- [ ] CI chạy đúng root module, Terraform version và workspace.

## 21. Tự kiểm tra mức độ hiểu bài

1. Vì sao đổi tên resource block có thể khiến Terraform đề xuất destroy/create?
2. `moved` block khai báo điều gì qua `from` và `to`?
3. Vì sao `moved` block không thay đổi tên hoặc thuộc tính resource trên cloud?
4. Khi nào có thể chuyển toàn bộ module bằng một moved block?
5. Cần làm gì khi chuyển resource từ `count` sang `for_each`?
6. Vì sao mapping instance key cần dựa trên danh tính thực tế thay vì thứ tự list?
7. `moved` block và `terraform state mv` khác nhau ở cách review và áp dụng như thế nào?
8. Vì sao module dùng chung nên giữ migration block qua nhiều phiên bản?
9. `moved` block có thể chuyển state giữa hai backend độc lập không?
10. Những dấu hiệu nào trong plan cho thấy migration chưa đúng?

Khi trả lời được các câu hỏi này, người học có thể thay đổi cấu trúc Terraform configuration mà vẫn duy trì liên kết giữa địa chỉ cũ và mới, đọc plan để phát hiện migration sai và thiết kế quy trình refactor có thể review, lặp lại và tương thích với state cũ.
