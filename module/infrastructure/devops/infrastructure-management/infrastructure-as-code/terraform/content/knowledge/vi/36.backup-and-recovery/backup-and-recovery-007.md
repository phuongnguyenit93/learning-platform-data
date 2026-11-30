# Đối soát tài nguyên và import lại khi không thể khôi phục state đầy đủ

Terraform state lưu ánh xạ giữa địa chỉ resource trong cấu hình và đối tượng thật trên nền tảng. Khi state bị mất, hỏng hoặc chỉ còn một phần, tài nguyên trên cloud vẫn có thể đang chạy bình thường nhưng Terraform không còn biết mình quản lý chúng. Nếu chạy `terraform apply` ngay, Terraform có thể đề xuất tạo lại tài nguyên đã tồn tại, hoặc thay đổi những đối tượng đang phục vụ.

Khôi phục state cần bắt đầu bằng việc xác định đúng backend, workspace và phạm vi tài nguyên. Nếu có bản sao lưu đáng tin cậy, hãy đánh giá khả năng phục hồi bản sao đó. Nếu không thể khôi phục đầy đủ, hãy đối soát cấu hình với inventory từ nhà cung cấp rồi import từng tài nguyên cần quản lý vào đúng địa chỉ Terraform. Import khôi phục mối liên kết trong state; nó không tự tạo cấu hình mong muốn và cũng không chứng minh cấu hình hiện tại khớp với tài nguyên thật.

## 1. Phân biệt mất state, sai workspace và drift

Một tài nguyên xuất hiện trong console nhưng không xuất hiện trong `terraform state list` có thể do nhiều nguyên nhân. State có thể bị mất, backend hoặc workspace đang chọn có thể sai, tài nguyên có thể do một state khác quản lý, hoặc tài nguyên đã được tạo thủ công bên ngoài Terraform.

| Hiện tượng | Khả năng cần kiểm tra | Bằng chứng cần thu thập |
| --- | --- | --- |
| Nhiều resource cùng biến mất khỏi `terraform state list` | Sai backend, workspace, key hoặc state bị mất | Cấu hình backend, workspace hiện tại, đường dẫn/key state và lịch sử backend |
| Chỉ một số resource không còn trong state | State bị ghi thiếu, thao tác `state rm`, import chưa hoàn tất hoặc resource thuộc state khác | Lịch sử thay đổi state, pipeline gần nhất, địa chỉ resource và owner của tài nguyên |
| Resource còn trong state nhưng thuộc tính khác với cloud | Drift hoặc dữ liệu state cũ | `terraform state show`, refresh-only plan và thông tin đọc trực tiếp từ API |
| Plan đề xuất tạo resource đã tồn tại | Terraform không có binding cho địa chỉ đó hoặc đang dùng sai ID/phạm vi | Địa chỉ trong plan, account/project, region, workspace và inventory từ xa |
| Plan đề xuất thay thế nhiều resource bất thường | Cấu hình, provider alias, workspace hoặc state không khớp môi trường | Provider/version, biến đầu vào, module source, state lineage và plan chi tiết |

Trước khi kết luận state đã mất, xác nhận Terraform đang dùng đúng cấu hình backend, đúng workspace và đúng thông tin xác thực. Với backend có nhiều key hoặc prefix, kiểm tra chính xác nơi lưu state. Một state trống ở workspace mới không có nghĩa state của môi trường production đã bị xóa.

Các lệnh chỉ đọc hữu ích trong bước đầu:

```bash
terraform workspace show
terraform state list
terraform state pull > state-before-reconcile.json
```

`terraform state pull` xuất nội dung state hiện tại, bao gồm các thuộc tính nhạy cảm mà provider đã lưu. File kết quả phải được bảo vệ như một bí mật: lưu trong vị trí hạn chế quyền truy cập, mã hóa theo chính sách và không commit vào Git hoặc đính kèm issue công khai. Nếu đang dùng state backend từ xa, lệnh này tải state của backend/workspace đang được chọn; nó không tìm kiếm các workspace khác thay bạn.

## 2. Đóng băng thay đổi và bảo toàn bằng chứng

Khi phát hiện state không đầy đủ, tạm dừng các pipeline có thể ghi vào cùng state và thống nhất một cửa sổ bảo trì với người quản lý môi trường. Giữ cơ chế khóa state của backend hoạt động; không tắt locking để nhiều người cùng sửa trong lúc đối soát. Các nhóm khác vẫn có thể quản lý tài nguyên bằng state riêng, vì vậy cần xác định ranh giới ownership trước khi import.

Ghi lại tối thiểu các thông tin sau trước khi chỉnh sửa:

- Module, commit cấu hình và phiên bản Terraform CLI đang dùng.
- Phiên bản provider trong lock file và các provider alias liên quan.
- Backend, workspace, key/prefix, account/project/subscription và region.
- Thời điểm phát hiện sự cố, lần apply gần nhất và các thao tác state đã thực hiện.
- Bản sao state hiện tại, các snapshot/version lịch sử của backend và log pipeline liên quan.
- Inventory tài nguyên từ API hoặc console, kèm ID, tên, tag, vùng và trạng thái hiện tại.

Với backend từ xa, kiểm tra tính năng versioning hoặc lịch sử snapshot của chính dịch vụ lưu state. Nếu có bản sao, xác minh nó thuộc đúng workspace và môi trường, được tạo trước hay sau thay đổi nào, và có chứa các resource đang được quản lý hay không. Không khôi phục một snapshot chỉ vì nó là bản gần nhất: một snapshot cũ có thể không biết các resource mới đã được tạo sau thời điểm đó.

Nếu dùng bản sao lưu để phục hồi, hãy theo quy trình phục hồi chính thức của backend và bảo đảm chỉ một tiến trình được phép ghi state. So sánh nội dung và metadata state trước khi thay thế bản đang dùng. `terraform state push` có thể ghi đè state từ xa và có kiểm tra an toàn riêng; không dùng `-force` để vượt qua cảnh báo lineage hoặc serial trong một quy trình ứng phó thông thường. Khi không thể chứng minh snapshot phù hợp, giữ nguyên bản hiện tại và chuyển sang đối soát/import có kiểm soát.

## 3. Lập inventory và xác định quyền sở hữu

Khi không thể khôi phục đầy đủ state, cần lập danh sách tài nguyên thực tế từ API của nhà cung cấp. Inventory phải phản ánh đúng account/project và region của môi trường. Tùy dịch vụ, có thể dùng API, CLI của cloud, console hoặc công cụ kiểm kê tài sản của tổ chức.

Với mỗi đối tượng, ghi nhận:

1. Loại tài nguyên và định danh duy nhất mà provider dùng để import.
2. ID, tên, vùng, project/account, trạng thái và các thuộc tính quan trọng.
3. Tag/label nhận diện môi trường, module, nhóm sở hữu hoặc hệ thống tạo ra nó.
4. Các quan hệ với tài nguyên khác như network, subnet, security group, role, policy, disk hoặc database.
5. Địa chỉ resource Terraform dự kiến quản lý đối tượng đó.
6. State/workspace nào hiện đang quản lý đối tượng, nếu có.

Không import mọi thứ nhìn thấy trong account. Một tài nguyên có thể thuộc một workspace khác, được quản lý bởi một nhóm khác, hoặc được tạo và quản lý bởi một dịch vụ chuyên dụng. Cùng một đối tượng từ xa không nên bị gắn đồng thời với hai địa chỉ resource trong cùng hoặc các state khác nhau. Việc hai state cùng quản lý một ID có thể khiến các lần apply độc lập cập nhật hoặc xóa tài nguyên của nhau.

Một bảng đối soát có thể dùng cấu trúc sau:

| Loại tài nguyên | ID từ nhà cung cấp | Địa chỉ Terraform dự kiến | Owner/state | Kết quả |
| --- | --- | --- | --- | --- |
| VM | `i-0abc1234` | `aws_instance.app` | `terraform-prod` | Đã xác minh, chờ import |
| Security group | `sg-0123abcd` | `aws_security_group.app` | `terraform-prod` | Đã xác minh, chờ import |
| Database | `db-prod-01` | `aws_db_instance.app` | Nhóm dữ liệu | Không import vào state này |

Các ID trong bảng chỉ minh họa định dạng. Dùng ID thật lấy từ inventory và tài liệu import của đúng provider; không suy ra ID từ tên hiển thị hoặc tên resource trong HCL.

## 4. Chuẩn bị cấu hình khớp với tài nguyên hiện có

Trước khi import, cấu hình Terraform phải có resource block tương ứng với đối tượng thật. Khối cấu hình xác định loại resource, provider, địa chỉ và trạng thái mong muốn. Import chỉ thiết lập binding trong state; nó không tự sinh toàn bộ HCL và không tự điều chỉnh biến, module hoặc provider alias cho đúng môi trường.

Ví dụ, nếu inventory xác nhận một EC2 instance đang tồn tại, cấu hình cần khai báo resource tại địa chỉ sẽ quản lý instance đó:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "app-prod"
    Environment = "production"
  }
}
```

Giá trị cấu hình cần phản ánh trạng thái mong muốn của hệ thống và các thuộc tính thực tế của đối tượng. Kiểm tra provider alias nếu resource nằm ở region hoặc account khác:

```hcl
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "secondary"
  region = var.secondary_region
}

resource "aws_instance" "secondary_app" {
  provider      = aws.secondary
  ami           = var.secondary_ami_id
  instance_type = var.instance_type
  subnet_id     = var.secondary_subnet_id
}
```

Địa chỉ import phải trỏ đến đúng resource block và provider configuration. Nếu import nhầm account, region hoặc alias, Terraform có thể không tìm thấy đối tượng hoặc có thể đọc một đối tượng khác có ID trùng định dạng trong phạm vi khác.

Đối với resource nằm trong module, xác định đúng địa chỉ đầy đủ, ví dụ `module.compute.aws_instance.app`. Nếu dùng `count` hoặc `for_each`, địa chỉ cần có index hoặc key tương ứng. Không đổi cấu trúc module chỉ để làm cho câu lệnh import ngắn hơn; hãy giữ địa chỉ phản ánh thiết kế cấu hình thực tế.

## 5. Import lại tài nguyên vào state

Terraform hỗ trợ hai cách phổ biến để import một tài nguyên đã tồn tại:

- Lệnh `terraform import ADDRESS ID` thực hiện import vào state đang được chọn. Cấu hình resource phải tồn tại trước; lệnh không tạo HCL tương ứng.
- Khối `import` trong cấu hình (Terraform 1.5 trở lên) mô tả địa chỉ đích và ID. Terraform đưa thao tác import vào plan để có thể xem xét trước khi apply.

### Import bằng CLI

Ví dụ import một instance đã được xác minh vào `aws_instance.app`:

```bash
terraform import aws_instance.app i-0abc1234
```

Với resource dùng `for_each`, địa chỉ có key phải được đặt trong dấu nháy để shell không diễn giải dấu ngoặc:

```bash
terraform import 'aws_instance.app["worker-a"]' i-0abc1234
```

Với resource nằm trong child module:

```bash
terraform import 'module.compute.aws_instance.app' i-0abc1234
```

ID ở cuối lệnh là định danh import theo quy định của provider. Một số resource dùng ID đơn, một số dùng chuỗi ghép nhiều trường như project/region/name, và một số loại có quy tắc riêng. Tra cứu tài liệu import của đúng resource và phiên bản provider trước khi thực hiện. Sau mỗi lần import, dùng `terraform state show ADDRESS` để kiểm tra binding và các thuộc tính provider đã đọc được.

### Import bằng khối cấu hình

Khối import giúp đưa thao tác vào plan và lưu lại ý định import cùng cấu hình:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

import {
  to = aws_instance.app
  id = "i-0abc1234"
}
```

Chạy `terraform plan` để xem resource sẽ được import vào địa chỉ nào và các thay đổi nào còn được đề xuất. Nếu plan hợp lý, `terraform apply` thực hiện import và cập nhật state. Nếu plan cho thấy thay thế hoặc xóa tài nguyên đang phục vụ, dừng lại để đối soát cấu hình, provider, ID và các giá trị đầu vào trước khi tiếp tục.

Import block không bỏ qua yêu cầu resource block phải tồn tại và provider phải có khả năng import loại tài nguyên đó. Khi import nhiều resource, có thể khai báo nhiều khối import, nhưng vẫn cần kiểm tra từng ánh xạ ID/địa chỉ và kết quả plan. Không dùng một ID hoặc một địa chỉ cho nhiều đối tượng khác nhau.

## 6. Đối soát sau import và xử lý khác biệt

Sau khi import, Terraform đã biết đối tượng từ xa gắn với địa chỉ resource nào. Bước tiếp theo là xác minh dữ liệu trong state và so sánh với cấu hình:

```bash
terraform state list
terraform state show aws_instance.app
terraform plan -refresh-only
terraform plan
```

`terraform state show` giúp kiểm tra một binding cụ thể. Refresh-only plan yêu cầu provider đọc lại các resource đang có trong state và hiển thị thay đổi quan sát được; chỉ khi áp dụng refresh-only thì state mới được cập nhật theo kết quả đó. Refresh-only không phát hiện một resource hoàn toàn chưa có binding trong state, nên nó không thay thế inventory và import.

Đọc normal plan sau import để phân loại khác biệt:

| Kết quả plan | Ý nghĩa có thể có | Hành động |
| --- | --- | --- |
| Không có thay đổi | Cấu hình và trạng thái quan sát được đã khớp | Ghi nhận đối soát hoàn tất và tiếp tục quy trình quản lý bình thường |
| In-place update | Một hoặc nhiều thuộc tính cấu hình khác trạng thái hiện tại | Xác định đó là trạng thái mong muốn hay cần sửa HCL/biến đầu vào |
| Replace | Có thuộc tính không thể cập nhật tại chỗ hoặc provider phát hiện thay đổi yêu cầu thay thế | Xem kỹ tác động, dữ liệu và downtime; không apply tự động |
| Create cho tài nguyên đã tồn tại | Import sai địa chỉ/ID, sai provider scope hoặc binding chưa được lưu | Kiểm tra state, account, region và ID trước khi chạy lại |
| Delete ngoài dự kiến | Cấu hình không còn resource hoặc state ánh xạ nhầm đối tượng | Dừng và xác minh ownership, địa chỉ module và cấu hình |

Mục tiêu là để cấu hình phản ánh trạng thái mong muốn và state phản ánh đối tượng thật. Nếu tài nguyên hiện có được xem là chuẩn, điều chỉnh HCL và biến đầu vào cho phù hợp sau khi review. Nếu cấu hình là chuẩn và cần thay đổi tài nguyên, hãy xem plan như một thay đổi hạ tầng bình thường, đánh giá tác động và xin phê duyệt theo quy trình triển khai của nhóm.

## 7. Xử lý địa chỉ sai, binding trùng và resource không import được

Import phù hợp khi đối tượng thật đã tồn tại nhưng chưa được gắn với địa chỉ resource cần quản lý. Nếu đối tượng đã có trong state ở địa chỉ cũ và chỉ cần đổi vị trí trong cấu trúc module, cân nhắc `moved` block hoặc `terraform state mv` theo quy trình refactor. Không import lần nữa để giải quyết một thay đổi địa chỉ khi binding cũ vẫn đúng.

Nếu phát hiện cùng một đối tượng từ xa đang được gắn với hai địa chỉ, dừng các lần apply liên quan và xác định địa chỉ/state nào là owner. Việc chuyển binding hoặc bỏ binding cũ phải được thực hiện có kế hoạch, có bản sao state và kiểm tra plan sau thay đổi. `terraform state rm` chỉ bỏ binding khỏi state; nó không xóa tài nguyên thật và cũng không phải thao tác phục hồi tổng quát. Chỉ dùng khi chủ đích là ngừng quản lý binding đó hoặc chuẩn bị chuyển giao ownership theo quy trình rõ ràng.

Không phải mọi loại tài nguyên đều hỗ trợ import. Khả năng import, định dạng ID và những thuộc tính được đọc vào state phụ thuộc vào provider/resource. Nếu resource không hỗ trợ import, xem xét các lựa chọn được nhà cung cấp và provider hỗ trợ, chẳng hạn chuyển giao ownership, thay thế có kế hoạch hoặc quản lý bằng một cơ chế phù hợp hơn. Không tạo resource mới cùng tên khi đối tượng cũ vẫn tồn tại nếu điều đó có thể gây xung đột hoặc gián đoạn.

Một số dịch vụ có tài nguyên con hoặc quan hệ được quản lý riêng. Import một resource cha không có nghĩa mọi resource con đều tự động trở thành binding riêng trong state. Đọc tài liệu provider để biết chính xác phạm vi import và inventory các thành phần cần quản lý độc lập.

## 8. Quy trình phục hồi có kiểm soát

Khi không thể phục hồi state đầy đủ, có thể áp dụng trình tự sau cho từng workspace:

1. Dừng các pipeline có thể ghi vào state và xác nhận backend, workspace, account/project, region cùng provider version.
2. Sao lưu state hiện tại và lưu log; kiểm tra snapshot lịch sử trước khi quyết định có thể phục hồi hay không.
3. Thu thập inventory từ API và phân loại tài nguyên theo owner, ID, vùng và quan hệ phụ thuộc.
4. Đối chiếu từng tài nguyên với cấu hình hiện tại và địa chỉ Terraform dự kiến; loại khỏi danh sách những đối tượng do state hoặc nhóm khác quản lý.
5. Bổ sung hoặc sửa resource block, provider alias và biến đầu vào để mô tả đúng đối tượng cần quản lý.
6. Import theo nhóm nhỏ hoặc theo từng tài nguyên; sau mỗi lần import kiểm tra `terraform state show` và lưu lại bằng chứng.
7. Chạy refresh-only plan nếu cần cập nhật các binding đã có, sau đó chạy normal plan để xem đầy đủ thay đổi còn lại.
8. Xử lý mọi đề xuất create, delete hoặc replace ngoài dự kiến; chỉ apply các thay đổi đã được review và phê duyệt.
9. Chạy plan lần cuối, xác nhận không còn resource bị bỏ sót trong phạm vi ownership và cập nhật tài liệu vận hành.
10. Mở lại pipeline sau khi state, cấu hình và ownership đã được xác minh.

Nếu phải import số lượng lớn, chia theo nhóm có thể kiểm tra độc lập, chẳng hạn network trước, compute sau, rồi database hoặc dịch vụ phụ thuộc. Thứ tự này giúp người vận hành dễ đối chiếu các tham chiếu và phát hiện lỗi sớm; provider vẫn quyết định khả năng đọc và import theo schema của từng resource.

## 9. Ví dụ tình huống

Một backend production bị mất một phần state sau sự cố lưu trữ. Các máy ảo và security group vẫn hoạt động trên cloud. Bản snapshot gần nhất được tạo trước lần triển khai tuần trước, trong khi một số instance mới đã được thêm sau đó. Nhóm vận hành có cấu hình HCL trong Git nhưng không chắc toàn bộ resource còn được state quản lý.

Hãy lập phương án xử lý và giải thích:

1. Những thông tin nào cần xác nhận trước khi chọn workspace và backend để kiểm tra?
2. Vì sao không nên khôi phục snapshot cũ ngay mà không so sánh inventory?
3. Cần thu thập những trường nào để phân biệt resource thuộc state production với resource của nhóm khác?
4. Với một instance không có binding trong state, cần chuẩn bị HCL và xác minh import ID ra sao?
5. Sau import, plan đề xuất thay thế instance do `subnet_id` trong cấu hình khác với giá trị thật. Bạn sẽ kiểm tra điều gì trước khi quyết định?
6. Nếu instance đã nằm trong state ở địa chỉ cũ sau khi module được tái cấu trúc, vì sao `moved` block có thể phù hợp hơn import?

Một quy trình phục hồi tốt phải chứng minh được mỗi binding gắn đúng một đối tượng, mỗi đối tượng có owner rõ ràng, và plan cuối cùng không chứa hành động ngoài dự kiến. Khi không thể chứng minh những điều đó, tiếp tục giữ môi trường ở trạng thái bảo trì và thu thập thêm bằng chứng trước khi cho phép apply.
