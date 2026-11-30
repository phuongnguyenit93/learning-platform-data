# Quản lý một đối tượng hạ tầng bằng một địa chỉ sở hữu rõ ràng

Terraform cần biết resource address nào trong cấu hình chịu trách nhiệm quản lý từng đối tượng hạ tầng. State lưu mối liên hệ giữa địa chỉ đó và định danh của đối tượng thật trên nền tảng. Khi một đối tượng bị gắn với nhiều địa chỉ hoặc nhiều state độc lập, các cấu hình có thể cùng cố gắng cập nhật, thay thế hoặc xóa nó.

Vì vậy, mỗi đối tượng được Terraform quản lý cần có một địa chỉ sở hữu duy nhất trong một state được xác định rõ. Các module hoặc stack khác có thể sử dụng thông tin của đối tượng qua output, data source hoặc một giao diện chia sẻ phù hợp. Khi cần đổi địa chỉ hoặc chuyển quyền sở hữu, hãy di chuyển binding trong state theo quy trình có kiểm soát để Terraform tiếp tục nhận ra đúng đối tượng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích quan hệ giữa resource block, resource address, state binding và định danh đối tượng trên nền tảng.
- Đọc địa chỉ resource ở root module, child module, `count` và `for_each`.
- Xác định một state và một địa chỉ sở hữu có thẩm quyền cho mỗi đối tượng.
- Phân biệt đổi địa chỉ Terraform với đổi hoặc tạo lại đối tượng hạ tầng.
- Di chuyển địa chỉ trong cùng state bằng `moved` block hoặc `terraform state mv`.
- Import một đối tượng có sẵn vào đúng resource address.
- Dùng `terraform state rm` khi ngừng quản lý hoặc bàn giao quyền sở hữu.
- Lập kế hoạch chuyển đối tượng giữa hai state mà không để hai stack cùng quản lý.
- Kiểm tra state, lock và plan trước khi thay đổi binding.

## 2. Mô hình sở hữu trong Terraform

### 2.1. Resource block mô tả ý định quản lý

Resource block khai báo loại đối tượng và cấu hình mong muốn. Ví dụ:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts"

  tags = {
    ManagedBy = "Terraform"
    Team      = "platform"
  }
}
```

`aws_s3_bucket` là loại resource do provider cung cấp; `artifacts` là tên định danh trong module hiện tại. Tên này không phải tên bucket trên AWS và cũng không phải ID từ xa. Nó tạo nên một phần của resource address mà Terraform dùng để tìm binding trong state.

### 2.2. Resource address xác định vị trí sở hữu

Resource address là địa chỉ duy nhất của một resource instance trong một cấu hình/state. Một số dạng thường gặp:

| Trường hợp | Resource address |
|---|---|
| Resource ở root module | `aws_vpc.main` |
| Resource có `count` | `aws_instance.worker[0]` |
| Resource có `for_each` | `aws_instance.worker["api"]` |
| Resource trong child module | `module.network.aws_subnet.private` |
| Module có `for_each` và resource bên trong | `module.application["prod"].aws_instance.app` |
| Resource có `for_each` trong child module | `module.network.aws_subnet.private["zone-a"]` |

Địa chỉ đầy đủ gồm đường dẫn module, loại resource, tên resource và khóa instance nếu có. Khi chạy `terraform state list`, Terraform hiển thị những địa chỉ đang có binding trong state hiện tại.

### 2.3. State binding nối địa chỉ với đối tượng thật

State lưu thông tin để Terraform biết resource address nào tương ứng với đối tượng nào trên nền tảng. Ví dụ đơn giản:

```text
Resource address: aws_s3_bucket.artifacts
Remote object ID:  platform-build-artifacts
Provider:         registry.terraform.io/hashicorp/aws
```

Địa chỉ Terraform là tên nội bộ trong cấu hình; remote ID là định danh do provider/nền tảng sử dụng. Hai giá trị này có vai trò khác nhau. Đổi tên resource block không tự đổi tên bucket từ xa; đổi tên bucket từ xa cũng không tự cập nhật resource address.

Khi plan, Terraform so sánh cấu hình với binding trong state và trạng thái đọc từ provider. Nếu binding bị mất hoặc sai địa chỉ, Terraform có thể tưởng đối tượng chưa được quản lý và đề xuất tạo mới.

### 2.4. Quy tắc một đối tượng, một chủ sở hữu

Với một đối tượng API được Terraform quản lý, cần duy trì một binding sở hữu có thẩm quyền: một resource address trong một state xác định. Tránh import cùng một đối tượng vào nhiều địa chỉ hoặc nhiều state độc lập.

Ví dụ rủi ro:

```text
State platform-network:
  aws_vpc.shared -> vpc-0123456789abcdef0

State application-prod:
  aws_vpc.shared -> vpc-0123456789abcdef0
```

Hai state đều cho rằng mình quản lý cùng một VPC. Một stack có thể thay đổi CIDR hoặc tags; stack kia có thể đọc trạng thái cũ và đề xuất cập nhật ngược lại. Một lệnh destroy ở bất kỳ stack nào cũng có thể xóa VPC mà stack còn lại đang sử dụng.

Nguyên tắc này áp dụng cho cùng một đối tượng được provider quản lý. Một số provider có resource riêng để quản lý các phần hoặc liên kết độc lập của một hệ thống; trong trường hợp đó, tuân thủ mô hình ownership mà tài liệu provider quy định và tránh để hai resource cùng ghi đè một tập thuộc tính.

## 3. Phân biệt sở hữu với tham chiếu

### 3.1. Resource quản lý vòng đời

Khi stack chịu trách nhiệm tạo, cập nhật và xóa đối tượng, khai báo resource:

```hcl
resource "aws_vpc" "shared" {
  cidr_block = "10.70.0.0/16"

  tags = {
    Name      = "platform-shared-vpc"
    ManagedBy = "Terraform"
  }
}
```

State của stack này giữ binding `aws_vpc.shared` với VPC thật. Những cấu hình khác không nên khai báo resource để quản lý lại cùng VPC.

### 3.2. Data source chỉ đọc thông tin

Stack ứng dụng có thể đọc VPC do stack nền tảng quản lý:

```hcl
variable "shared_vpc_id" {
  type        = string
  description = "ID của VPC do platform stack quản lý"
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_security_group" "application" {
  name        = "application-sg"
  description = "Security group for application workloads"
  vpc_id      = data.aws_vpc.shared.id
}
```

Stack ứng dụng sở hữu security group của nó, còn VPC vẫn thuộc quyền quản lý của platform stack. Data source không tạo binding lifecycle cho VPC và không xóa VPC khi data block bị bỏ khỏi cấu hình.

### 3.3. Chia sẻ dữ liệu qua output

Nếu một root module gọi child module trong cùng cấu hình, sử dụng output của module thay vì truy cập resource nội bộ:

```hcl
module "network" {
  source = "./modules/network"
}

resource "aws_security_group" "application" {
  name   = "application-sg"
  vpc_id = module.network.vpc_id
}
```

Với các stack độc lập, có thể chia sẻ ID qua output đã công bố, remote state hoặc data source. Remote state có thể chứa nhiều dữ liệu nhạy cảm hơn các output mà bên tiêu thụ cần; cấp quyền đọc tối thiểu và cân nhắc một registry hoặc hệ thống cấu hình chuyên dụng nếu chỉ cần vài thuộc tính công khai.

## 4. Kiểm tra địa chỉ sở hữu hiện tại

Trước khi đổi cấu hình hoặc state, xác định backend, workspace và địa chỉ đang sở hữu đối tượng.

### 4.1. Xác nhận đúng state

```bash
terraform workspace show
terraform workspace list
terraform state list
```

State được xác định bởi backend và workspace đang sử dụng. Cùng một resource address trong hai workspace khác nhau là hai binding độc lập. Đừng giả định `aws_vpc.shared` ở workspace `dev` và `aws_vpc.shared` ở workspace `prod` là cùng một đối tượng hoặc cùng quyền sở hữu.

Trước khi chạy lệnh state, xác nhận:

- Đúng thư mục root module.
- Đúng backend và workspace.
- Đúng tài khoản, project/subscription và region của provider.
- Đúng state mà nhóm đã xác định là nơi quản lý đối tượng.
- Không có một thao tác apply khác đang chạy trên cùng state.

### 4.2. Liệt kê và xem một binding

```bash
terraform state list
terraform state show aws_vpc.shared
```

`state list` hiển thị địa chỉ đang được state theo dõi. `state show` hiển thị thuộc tính của một instance, bao gồm ID từ xa và một số giá trị cấu hình hoặc computed. Kết quả có thể chứa thông tin nhạy cảm; không đưa nguyên output vào log hoặc ticket công khai.

### 4.3. Đối chiếu với cấu hình và nền tảng

Với mỗi đối tượng cần xác minh, đối chiếu ba phía:

1. Resource address trong file `.tf`.
2. Binding và remote ID trong state.
3. Đối tượng thật được truy vấn trên nền tảng bằng đúng account/project và region.

Nếu ba phía không khớp, dừng trước khi apply. Xác định xem địa chỉ bị đổi, binding bị mất, đối tượng bị thay thế ngoài Terraform hay đang có state khác quản lý.

## 5. Đổi địa chỉ mà vẫn giữ nguyên đối tượng

Đổi tên resource hoặc chuyển resource vào module là refactor cấu hình. Nếu đối tượng từ xa vẫn là cùng một đối tượng và chỉ địa chỉ Terraform thay đổi, cần di chuyển binding để Terraform không hiểu nhầm rằng một resource bị xóa và resource khác được tạo.

### 5.1. Dùng `moved` block

Từ Terraform 1.1, có thể khai báo `moved` block để mô tả địa chỉ cũ và mới. Ví dụ đổi tên resource trong cùng root module:

```hcl
moved {
  from = aws_instance.old_app
  to   = aws_instance.application
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Khi plan, Terraform nhận biết binding cũ cần được chuyển sang địa chỉ mới. Mục tiêu là giữ nguyên đối tượng thật, không tạo hoặc xóa instance chỉ vì tên resource trong HCL được đổi.

`moved` block cũng có thể mô tả một số refactor từ root module vào child module hoặc thay đổi địa chỉ instance. Địa chỉ `from` phải là địa chỉ cũ hợp lệ trong state; địa chỉ `to` phải khớp cấu hình mới.

### 5.2. Giữ `moved` block trong module đã phát hành

Với module dùng chung, nên giữ lại `moved` block trong một giai đoạn tương thích để người dùng nâng cấp từ địa chỉ cũ. Khi Terraform chạy plan với state cũ, block hướng dẫn di chuyển binding.

Không xóa block di chuyển quá sớm nếu còn người dùng có thể nâng cấp trực tiếp từ phiên bản trước. Nếu loại bỏ, người dùng bỏ qua phiên bản trung gian có thể không còn được hướng dẫn di chuyển địa chỉ.

### 5.3. Dùng `terraform state mv`

Khi cần thao tác trực tiếp trên state thay vì đưa migration vào cấu hình, có thể dùng `terraform state mv`:

```bash
terraform state mv \
  aws_instance.old_app \
  aws_instance.application
```

Lệnh này chuyển binding từ địa chỉ cũ sang địa chỉ mới trong state đang chọn. Nó không đổi ID hoặc tạo lại instance trên nền tảng.

`state mv` là thao tác ghi state. Trước khi chạy, cần backup state an toàn, xác nhận backend/workspace và dừng các thao tác đồng thời. Sau khi di chuyển, chạy `terraform plan` để xác nhận địa chỉ mới được nhận diện và không có create/destroy ngoài dự kiến.

### 5.4. Khi nào dùng moved block và khi nào dùng state mv?

| Cách làm | Phù hợp khi | Đặc điểm |
|---|---|---|
| `moved` block | Refactor được quản lý qua Git hoặc module phát hành | Migration có thể review, chia sẻ và tái sử dụng khi nâng phiên bản |
| `terraform state mv` | Cần thao tác state trực tiếp trong một lần chuyển đổi có kiểm soát | Thay đổi binding ngay trong state được chọn |

Không chạy cả hai một cách tùy tiện cho cùng một lần di chuyển. Chọn một cơ chế, tạo plan sau thay đổi và xác nhận Terraform nhận đúng địa chỉ.

## 6. Import một đối tượng hiện có vào địa chỉ sở hữu

Khi đối tượng đã tồn tại nhưng chưa được state quản lý, import gắn đối tượng đó vào một resource address. Import không tạo đối tượng mới; nó ghi nhận binding để Terraform có thể quản lý từ thời điểm đó.

### 6.1. Khai báo resource trước khi import

Ví dụ một bucket đã được tạo thủ công và cần chuyển quyền quản lý cho root module:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts"

  tags = {
    ManagedBy = "Terraform"
    Team      = "platform"
  }
}
```

Resource block cần mô tả đúng đối tượng hiện tại và trạng thái mong muốn. Nếu cấu hình khác thực tế, plan sau import có thể đề xuất cập nhật hoặc replacement. Không apply cho đến khi các khác biệt đã được hiểu.

### 6.2. Dùng import block

Từ Terraform 1.5, có thể mô tả import trong cấu hình:

```hcl
import {
  to = aws_s3_bucket.artifacts
  id = "platform-build-artifacts"
}
```

Chạy `terraform plan` để xem Terraform sẽ import đối tượng nào và có thay đổi nào đi kèm. Khi plan đúng, apply theo quy trình phê duyệt của nhóm. Sau khi import thành công, có thể giữ hoặc loại bỏ import block theo chính sách repository; resource block vẫn cần được giữ để quản lý đối tượng.

### 6.3. Dùng lệnh `terraform import`

Có thể import bằng CLI:

```bash
terraform import aws_s3_bucket.artifacts platform-build-artifacts
```

Định dạng ID phụ thuộc từng resource/provider; luôn kiểm tra tài liệu import của resource cụ thể. Lệnh CLI ghi binding vào state nhưng không tự sinh đầy đủ resource configuration. Sau import, viết hoặc điều chỉnh HCL để phản ánh trạng thái mong muốn rồi chạy plan.

### 6.4. Chỉ import vào một địa chỉ

Trước khi import, tìm xem đối tượng đã được quản lý trong state nào khác chưa. Nếu một state khác đang là chủ sở hữu, không import trực tiếp vào state mới vì sẽ tạo hai binding độc lập cho cùng đối tượng.

Nếu cần chuyển quyền sở hữu, thực hiện quy trình bàn giao giữa hai state ở phần tiếp theo. Nếu chỉ cần đọc ID hoặc thuộc tính, dùng data source thay vì import.

## 7. Ngừng quản lý mà không xóa đối tượng

`terraform state rm` loại bỏ binding khỏi state nhưng không gọi provider để xóa đối tượng từ xa:

```bash
terraform state rm aws_s3_bucket.artifacts
```

Đây là thao tác “ngừng theo dõi” trong state hiện tại, không phải destroy. Nếu resource block vẫn còn trong cấu hình, lần plan tiếp theo có thể đề xuất tạo một đối tượng mới tại địa chỉ đó vì state không còn binding.

### 7.1. Khi nào dùng state rm?

Các trường hợp có thể cần:

- Bàn giao đối tượng sang một state khác.
- Đối tượng sẽ được quản lý bằng công cụ khác và Terraform cần ngừng theo dõi.
- Binding sai cần được loại bỏ trước khi import lại đúng đối tượng.
- Một đối tượng được tách khỏi phạm vi quản lý của root module hiện tại.

Không dùng `state rm` để sửa plan khó hiểu khi chưa xác định nguyên nhân. Xóa binding không sửa cấu hình, không sửa hạ tầng và có thể làm Terraform đề xuất tạo mới ở lần plan kế tiếp.

### 7.2. Phân biệt các thao tác

| Thao tác | Binding trong state | Đối tượng thật trên nền tảng |
|---|---|---|
| `terraform state mv` | Chuyển sang địa chỉ mới | Giữ nguyên |
| `moved` block | Hướng dẫn Terraform chuyển địa chỉ khi xử lý plan | Giữ nguyên |
| `terraform import` | Tạo binding tại địa chỉ đích | Giữ nguyên |
| `terraform state rm` | Xóa binding khỏi state hiện tại | Giữ nguyên |
| `terraform destroy` hoặc apply plan destroy | Xóa binding sau khi destroy thành công | Bị yêu cầu xóa theo provider |

Đọc đúng tác động của lệnh trước khi chạy. Đặc biệt, `state rm` và `destroy` có mục tiêu khác nhau dù đều có thể khiến resource không còn xuất hiện trong state.

## 8. Chuyển quyền sở hữu giữa hai state

Chuyển đối tượng từ state nguồn sang state đích là thao tác nhạy cảm vì locking thường chỉ bảo vệ từng state riêng lẻ. Hai backend khác nhau không tự phối hợp một transaction duy nhất.

### 8.1. Chuẩn bị trước khi bàn giao

Trước khi thay đổi, xác định:

- State nguồn: backend, workspace và resource address hiện tại.
- State đích: backend, workspace và resource address mới.
- Remote object ID và provider/account/region sở hữu đối tượng.
- Resource configuration ở state đích phải khớp đối tượng hiện có.
- Ai được phép thực hiện thao tác và khoảng thời gian đóng băng apply.
- Backup state nguồn và đích được lưu an toàn ở đâu.
- Kế hoạch khôi phục nếu import hoặc xác minh thất bại.

Không chuyển một đối tượng nếu chưa thống nhất rõ bên nhận quyền quản lý và trách nhiệm vận hành sau bàn giao.

### 8.2. Quy trình bàn giao có kiểm soát

Một quy trình tổng quát:

1. Thông báo cửa sổ bàn giao và tạm dừng mọi plan/apply có thể thay đổi hai state.
2. Xác nhận đối tượng đúng ID và đúng địa chỉ trong state nguồn bằng `terraform state show`.
3. Backup state nguồn và state đích theo cơ chế backend; bảo vệ backup như dữ liệu nhạy cảm.
4. Xóa resource block tương ứng khỏi cấu hình nguồn để stack nguồn không còn yêu cầu quản lý đối tượng.
5. Dùng `terraform state rm` trên state nguồn để bỏ binding mà không xóa đối tượng thật.
6. Trong cấu hình đích, khai báo resource block phản ánh đối tượng hiện có.
7. Import đối tượng vào đúng địa chỉ của state đích bằng import block hoặc `terraform import`.
8. Chạy plan ở state đích và kiểm tra không có thao tác tạo bản sao, replacement hoặc cập nhật ngoài ý muốn.
9. Chạy plan ở state nguồn và xác nhận đối tượng không còn bị đề xuất destroy hoặc tạo lại.
10. Xác nhận ownership, output và tài liệu bàn giao; sau đó mới mở lại quy trình apply.

Trong khoảng giữa bước bỏ binding nguồn và import vào state đích, đối tượng thật vẫn tồn tại nhưng không có state nào quản lý. Vì vậy phải đóng băng thao tác thay đổi ở cả hai stack trong toàn bộ cửa sổ. Không import đích trước rồi mới xóa nguồn vì cách đó tạo giai đoạn hai state cùng sở hữu.

### 8.3. Locking không thay thế phối hợp giữa hai state

Backend có hỗ trợ locking sẽ ngăn nhiều tiến trình ghi cùng một state đồng thời. Tuy nhiên, lock của state nguồn không tự khóa state đích. Cần một quy trình điều phối để bảo đảm không có job khác chạy giữa các bước bàn giao.

Không dùng `-lock=false` để vượt qua lock trong lúc chuyển ownership. Nếu lock có vẻ bị treo, xác minh tiến trình và hướng dẫn backend trước khi xử lý; không xóa lock chỉ vì lệnh đang chờ.

### 8.4. Xác minh sau bàn giao

Sau khi hoàn tất:

- `terraform state list` ở nguồn không còn địa chỉ cũ.
- `terraform state list` ở đích có địa chỉ mới.
- `terraform state show` ở đích hiển thị đúng remote ID.
- Plan ở đích không đề xuất tạo mới hoặc thay thế ngoài dự kiến.
- Plan ở nguồn không còn đề xuất destroy hoặc tái tạo đối tượng đã bàn giao.
- Các stack tiêu thụ dùng output hoặc data source từ giao diện mới.
- Tài liệu ownership ghi rõ state, workspace, resource address và nhóm chịu trách nhiệm.

Nếu import đích thất bại sau khi đã bỏ binding nguồn, giữ nguyên trạng thái đóng băng. Xác minh đích chưa có binding, sau đó khôi phục quyền sở hữu bằng cách import lại vào state nguồn hoặc thực hiện kế hoạch phục hồi đã được phê duyệt. Không phục hồi bằng cách ghi đè state JSON thủ công.

## 9. Giữ resource address ổn định

### 9.1. Dùng key ổn định với for_each

`for_each` tạo địa chỉ instance dựa trên key. Key nên phản ánh định danh ổn định của đối tượng, không phải vị trí tạm thời trong một danh sách:

```hcl
variable "services" {
  type = map(object({
    instance_type = string
    ami           = string
  }))
}

resource "aws_instance" "service" {
  for_each = var.services

  ami           = each.value.ami
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Với key `api`, địa chỉ là `aws_instance.service["api"]`. Thêm key `worker` tạo thêm instance mới mà không làm đổi địa chỉ `api`. Nếu đổi key `api` thành `backend`, Terraform có thể xem đó là địa chỉ cũ bị xóa và địa chỉ mới được tạo.

### 9.2. Dùng moved block khi đổi key chỉ là refactor

Nếu key đổi tên nhưng vẫn là cùng một đối tượng, có thể mô tả việc di chuyển địa chỉ:

```hcl
moved {
  from = aws_instance.service["api"]
  to   = aws_instance.service["backend"]
}
```

Chỉ dùng khi hai địa chỉ đại diện cho cùng một đối tượng cần giữ nguyên. Nếu key mới thực sự là một service khác, hãy để Terraform tạo và hủy theo plan mong muốn.

### 9.3. Hạn chế phụ thuộc vào chỉ số count

`count` tạo địa chỉ theo chỉ số `[0]`, `[1]`, `[2]`. Nếu danh sách đầu vào thay đổi thứ tự hoặc xóa phần tử ở giữa, cùng một chỉ số có thể đại diện cho dữ liệu khác. Điều này có thể gây thay đổi thuộc tính hoặc replacement ngoài dự kiến.

Với các đối tượng có định danh tự nhiên, map cùng `for_each` thường giúp địa chỉ dễ hiểu và ổn định hơn. Nếu vẫn dùng `count`, bảo đảm thứ tự danh sách được kiểm soát và hiểu tác động của việc thêm, xóa hoặc sắp xếp lại phần tử.

## 10. Bảo vệ và vận hành state

State chứa mapping, thuộc tính resource và có thể cả dữ liệu nhạy cảm. Các thao tác state phải được xem như thao tác trên dữ liệu vận hành quan trọng.

Thực hành nên áp dụng:

- Dùng remote backend có quyền truy cập hạn chế và mã hóa khi lưu trữ.
- Bật locking nếu backend hỗ trợ.
- Backup state trước các thao tác `state mv`, `state rm` hoặc chuyển ownership.
- Không commit state, plan hoặc backup state vào repository.
- Không chỉnh sửa state JSON trực tiếp bằng editor.
- Không chia sẻ output `state show` hoặc `state pull` nếu chưa loại bỏ dữ liệu nhạy cảm.
- Chỉ cấp quyền đọc/ghi state cho danh tính cần thiết.
- Ghi nhận backend, workspace, địa chỉ và người chịu trách nhiệm trong tài liệu vận hành.

Có thể xem state bằng `terraform state list` và `terraform state show`. `terraform state pull` xuất state hiện tại ra stdout; nếu redirect ra file để backup, file đó phải được bảo vệ như bản sao đầy đủ của state.

Không dùng `terraform force-unlock` trừ khi đã xác minh chắc chắn lock thuộc một thao tác đã kết thúc bất thường và làm theo quy trình của backend. Mở khóa nhầm khi một tiến trình vẫn đang ghi có thể làm hỏng state.

## 11. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Import cùng một remote ID vào hai state | Hai stack cùng cập nhật hoặc xóa một đối tượng | Chọn một state sở hữu, các stack khác dùng data source/output |
| Đổi tên resource block mà không di chuyển binding | Plan có thể đề xuất destroy/create | Dùng `moved` block hoặc `terraform state mv` |
| Nhầm resource address với remote ID | Import hoặc truy vấn sai đối tượng | Đối chiếu địa chỉ Terraform và ID do provider cấp |
| Dùng state rm để xóa tài nguyên | Đối tượng thật vẫn còn, nhưng Terraform ngừng theo dõi | Dùng destroy nếu mục tiêu là xóa; dùng state rm chỉ khi muốn bỏ binding |
| Xóa resource block nhưng không bàn giao state | Plan có thể đề xuất destroy đối tượng | Lập kế hoạch chuyển ownership trước khi bỏ cấu hình |
| Thay key for_each không có moved mapping | Địa chỉ instance thay đổi và có thể tạo/xóa | Giữ key ổn định hoặc mô tả địa chỉ cũ/mới |
| Import vào state đích khi nguồn vẫn quản lý | Hai state cùng có binding | Đóng băng apply và thực hiện bàn giao tuần tự |
| Chạy state command ở sai workspace | Binding của môi trường khác bị thay đổi | Xác nhận backend và workspace trước lệnh |
| Bỏ qua backup và locking | Tăng nguy cơ mất hoặc ghi đè state | Backup, locking và phối hợp thao tác |

## 12. Quy trình chuẩn trước khi thay đổi ownership

1. Xác định đối tượng thật bằng provider ID và account/region.
2. Xác định state, workspace và resource address đang sở hữu.
3. Xác định mục tiêu: refactor địa chỉ, import lần đầu, ngừng theo dõi hay bàn giao state.
4. Chọn đúng thao tác: `moved`, `state mv`, import hoặc `state rm`.
5. Backup state và dừng các job có thể ghi state liên quan.
6. Thực hiện thay đổi cấu hình/state theo trình tự đã review.
7. Chạy `terraform state list` và `terraform state show` để xác minh binding.
8. Chạy plan đầy đủ ở state liên quan và đọc mọi hành động.
9. Xác nhận một chủ sở hữu duy nhất và cập nhật tài liệu vận hành.
10. Mở lại apply sau khi bên nhận và bên bàn giao cùng xác nhận.

## 13. Checklist review

- [ ] Đã xác nhận đúng backend, workspace và tài khoản/region.
- [ ] Đã xác định resource address hiện tại và remote object ID.
- [ ] Đối tượng chỉ có một state sở hữu có thẩm quyền.
- [ ] Các stack khác chỉ tham chiếu qua output, data source hoặc giao diện chia sẻ.
- [ ] Đã phân biệt refactor address với thay đổi đối tượng từ xa.
- [ ] Đã chọn `moved`, `state mv`, import hoặc `state rm` đúng mục tiêu.
- [ ] `for_each` sử dụng key ổn định và có kế hoạch khi đổi key.
- [ ] Đã backup state và xác nhận locking trước thao tác ghi.
- [ ] Nếu chuyển giữa hai state, đã đóng băng apply ở cả hai stack.
- [ ] Đã xác minh địa chỉ nguồn/đích và remote ID sau thao tác.
- [ ] Plan ở tất cả state liên quan không có create/destroy ngoài dự kiến.
- [ ] State, backup và log được bảo vệ như dữ liệu nhạy cảm.
- [ ] Ownership mới được ghi nhận trong tài liệu vận hành.

## 14. Câu hỏi tự đánh giá

1. Resource address và remote object ID khác nhau như thế nào?
2. State binding cho Terraform biết điều gì?
3. Vì sao một đối tượng không nên được import vào hai state độc lập?
4. Khi đổi tên resource block nhưng giữ nguyên đối tượng thật, nên dùng `moved` block hay `state mv` trong trường hợp nào?
5. Import block và `terraform import` có tạo đối tượng mới trên nền tảng không?
6. `terraform state rm` khác `terraform destroy` như thế nào?
7. Vì sao chuyển ownership giữa hai backend cần đóng băng apply ở cả hai bên?
8. Key của `for_each` ảnh hưởng resource address và state binding ra sao?
9. Các stack khác nên sử dụng đối tượng do platform stack quản lý bằng cách nào?
10. Cần xác minh điều gì sau khi hoàn tất một lần bàn giao state?

Người học sẵn sàng quản lý ownership khi có thể xác định chính xác state và địa chỉ đang sở hữu một đối tượng, thực hiện refactor hoặc import mà không tạo bản sao, và bàn giao giữa các stack theo một quy trình có backup, locking và xác minh plan.
