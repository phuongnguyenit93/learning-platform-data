# Thay đổi tên hoặc cấu trúc trong mã mà vẫn giữ tài nguyên thực

Khi mã Infrastructure as Code (IaC) phát triển, nhóm thường cần đổi tên resource, chuyển resource sang module khác, sắp xếp lại thư mục hoặc thay đổi khóa của `for_each`. Những thay đổi này có thể chỉ nhằm làm mã dễ hiểu và dễ bảo trì hơn. Tuy nhiên, Terraform nhận diện tài nguyên đang quản lý thông qua địa chỉ trong cấu hình và state. Nếu địa chỉ thay đổi mà state không được thông báo, Terraform có thể hiểu khai báo mới là một tài nguyên cần tạo và địa chỉ cũ là tài nguyên cần hủy.

Để refactor cấu trúc mã mà vẫn giữ tài nguyên thực, cần chuyển **địa chỉ quản lý trong state** từ vị trí cũ sang vị trí mới. Với Terraform, có thể khai báo việc chuyển bằng `moved` block hoặc thực hiện trực tiếp bằng `terraform state mv`. Hai cách này thay đổi binding trong state; chúng không đổi tên vật lý hoặc tạo lại đối tượng trên nền tảng.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, kỹ thuật này hỗ trợ tổ chức mã IaC lâu dài mà vẫn giữ state nhất quán, giảm rủi ro replacement và duy trì vòng đời của hạ tầng production.

## Địa chỉ trong mã và danh tính tài nguyên thực tế

Terraform quản lý một tài nguyên thông qua địa chỉ logic, ví dụ:

```text
aws_instance.web
module.network.aws_vpc.main
aws_instance.worker[0]
aws_instance.worker["batch"]
```

Địa chỉ có thể gồm đường dẫn module, loại resource, tên cục bộ và chỉ số hoặc khóa instance. State liên kết địa chỉ đó với đối tượng cụ thể trên nền tảng, chẳng hạn instance ID hoặc VPC ID.

Ví dụ:

```text
Địa chỉ trong cấu hình       Terraform state       Tài nguyên AWS
aws_instance.web       --->  i-0123abcd...    ---> EC2 instance
```

Tên `web` là nhãn cục bộ do người viết cấu hình đặt. AWS không cần đổi tên instance khi nhãn này đổi. Nếu chỉ đổi địa chỉ cấu hình từ `aws_instance.web` sang `aws_instance.application` và chuyển binding đúng cách, cùng instance ID vẫn được quản lý ở địa chỉ mới.

Điều này khác với việc thay đổi thuộc tính vật lý của resource:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "company-build-artifacts"
}
```

Đổi nhãn `artifacts` thành `build_storage` chỉ đổi địa chỉ cấu hình. Đổi giá trị `bucket` có thể là thay đổi tên bucket thực tế hoặc buộc tạo tài nguyên khác, tùy API và provider. Khi review refactor, cần xác định chính xác phần nào thay đổi: nhãn HCL, đường dẫn module, khóa instance hay thuộc tính của đối tượng từ xa.

## Khi nào cần chuyển địa chỉ?

Các tình huống phổ biến:

- Đổi tên resource để phản ánh vai trò mới hoặc quy ước đặt tên.
- Chuyển resource từ root module vào module con hoặc giữa các module.
- Đổi tên module để làm rõ phạm vi trách nhiệm.
- Chuyển một resource đơn lẻ sang `count` hoặc `for_each`.
- Đổi chỉ số `count` hoặc khóa `for_each` khi cấu trúc tập hợp thay đổi.
- Tách hoặc gộp các nhóm khai báo trong quá trình tổ chức lại mã, khi địa chỉ resource cần thay đổi.

Ví dụ, mã ban đầu:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Sau refactor, nhóm muốn dùng tên `application`:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Nếu chỉ đổi tên block mà không chuyển địa chỉ trong state, Terraform có thể đề xuất tạo `aws_instance.application` và xóa `aws_instance.web`. Đây không phải kết quả mong muốn nếu mục tiêu chỉ là đổi tên logic.

## Dùng `moved` block để khai báo refactor

Terraform hỗ trợ `moved` block để mô tả địa chỉ cũ và địa chỉ mới. Tính năng này được hỗ trợ từ Terraform 1.1.0 trở lên.

Ví dụ đổi tên resource:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}

moved {
  from = aws_instance.web
  to   = aws_instance.application
}
```

Khi Terraform lập kế hoạch, block cho biết binding từ `aws_instance.web` cần được chuyển sang `aws_instance.application`. Trong quá trình apply, state được cập nhật để địa chỉ mới tiếp tục đại diện cho cùng instance. Terraform không cần gọi API để tạo một EC2 instance khác chỉ vì nhãn resource đã đổi.

`from` là địa chỉ trước refactor; `to` là địa chỉ sau refactor. Địa chỉ đích phải tương ứng với khai báo có trong cấu hình. Nếu địa chỉ đích đã được state quản lý bởi một đối tượng khác, việc chuyển có thể bị từ chối vì xung đột.

### Chuyển resource vào module

Giả sử resource ban đầu nằm ở root module:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}
```

Sau đó, nhóm chuyển khai báo vào module `network`:

```hcl
module "network" {
  source    = "./modules/network"
  vpc_cidr  = var.vpc_cidr
}

moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.main
}
```

Trong module `./modules/network`, resource vẫn được khai báo với địa chỉ nội bộ `aws_vpc.main`. Địa chỉ đầy đủ ở root là `module.network.aws_vpc.main`. `moved` block ở root kết nối địa chỉ cũ với địa chỉ mới.

Khi chuyển một module hoàn chỉnh, có thể chuyển địa chỉ module:

```hcl
moved {
  from = module.network
  to   = module.platform_network
}
```

Điều này phù hợp khi toàn bộ module được đổi tên hoặc chuyển vị trí mà các resource bên trong vẫn giữ cấu trúc tương ứng. Nếu chỉ một phần resource được chuyển hoặc cấu trúc nội bộ cũng đổi, cần khai báo các mapping cụ thể và kiểm tra plan để bảo đảm mọi instance được ánh xạ đúng.

### Chuyển instance từ `count` sang `for_each`

Giả sử resource ban đầu dùng `count`:

```hcl
resource "aws_instance" "worker" {
  count         = 1
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Địa chỉ instance là `aws_instance.worker[0]`. Sau refactor, nhóm muốn dùng khóa có ý nghĩa:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    primary = "t3.small"
  }

  ami           = var.ami_id
  instance_type = each.value
}

moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["primary"]
}
```

Block chuyển binding từ instance có chỉ số `0` sang instance có khóa `primary`. Với nhiều instance, cần xác định ánh xạ từng instance theo danh tính hoặc vai trò thực tế. Không nên suy luận rằng chỉ số `count` và khóa `for_each` có cùng ý nghĩa chỉ vì chúng đang ở cùng vị trí trong danh sách.

### Đổi khóa `for_each`

Nếu khóa cũ là `batch` và nhóm muốn đổi thành `background`, địa chỉ state cũng thay đổi:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    background = "t3.medium"
  }

  ami           = var.ami_id
  instance_type = each.value
}

moved {
  from = aws_instance.worker["batch"]
  to   = aws_instance.worker["background"]
}
```

Việc đổi khóa phải phản ánh cùng một instance logic. Nếu `batch` bị loại bỏ và `background` là một máy mới với mục đích khác, không nên dùng `moved` để ép hai đối tượng thành một. Hãy phân biệt refactor địa chỉ với thay đổi nghiệp vụ có chủ đích.

## Dùng `terraform state mv` khi phù hợp

`terraform state mv` thay đổi địa chỉ của một đối tượng được ghi trong state. Ví dụ:

```bash
terraform state mv 'aws_instance.web' 'aws_instance.application'
```

Lệnh trên chuyển binding từ địa chỉ cũ sang địa chỉ mới trong state đang được chọn. Nó không tạo, xóa hoặc đổi thuộc tính của instance trên AWS.

Có thể dùng lệnh này khi:

- Phiên bản Terraform trong quy trình chưa hỗ trợ `moved` block.
- Cần thực hiện một lần chuyển state có kiểm soát ngoài cấu hình.
- Đang di chuyển resource giữa địa chỉ hoặc module trong cùng state và quy trình yêu cầu thao tác CLI.

Ví dụ chuyển resource vào module:

```bash
terraform state mv \
  'aws_vpc.main' \
  'module.network.aws_vpc.main'
```

Trước khi chạy, cấu hình mới phải có địa chỉ đích phù hợp. Nên thực hiện trên đúng workspace và backend, trong cửa sổ thay đổi đã thống nhất, đồng thời bảo đảm không có pipeline hoặc người khác đang apply cùng state. Backend có locking giúp ngăn một số thao tác đồng thời, nhưng không thay thế việc điều phối thay đổi giữa các nhóm.

### So sánh `moved` block và `terraform state mv`

| Tiêu chí | `moved` block | `terraform state mv` |
| --- | --- | --- |
| Cách khai báo | Lưu mapping cũ/mới trong mã HCL | Chạy lệnh CLI trực tiếp trên state |
| Review | Có thể review qua pull request và plan | Cần quy trình ghi nhận thao tác CLI và kết quả |
| Thực thi | Terraform áp dụng chuyển binding theo cấu hình | Người vận hành chạy lệnh để chuyển binding |
| Phù hợp | Refactor được quản lý bằng Git, nâng cấp module | Di chuyển thủ công có kiểm soát hoặc trường hợp cần CLI |
| Khả năng tái sử dụng | Người dùng module có thể nhận mapping khi nâng cấp | Thao tác chỉ tác động state được chọn tại thời điểm chạy |
| Rủi ro chính | Mapping sai địa chỉ hoặc thiếu instance | Chọn nhầm workspace/state hoặc sai địa chỉ nguồn/đích |

Không dùng cả hai cách cho cùng một mapping một cách tùy tiện. Hãy chọn một quy trình rõ ràng, xác minh state sau thao tác và tránh chạy lại lệnh khi binding đã được chuyển.

## Những thay đổi không chỉ là refactor địa chỉ

`moved` block chỉ nói rằng một địa chỉ quản lý cũ được tiếp tục dưới địa chỉ mới. Nó không biến một thay đổi cấu hình vật lý thành refactor an toàn.

Ví dụ:

```hcl
resource "aws_instance" "application" {
  ami           = var.new_ami_id
  instance_type = "t3.large"
}

moved {
  from = aws_instance.web
  to   = aws_instance.application
}
```

Binding có thể được chuyển, nhưng nếu `ami` hoặc `instance_type` buộc replacement theo schema và hành vi của provider, plan vẫn có thể đề xuất thay thế instance. `moved` không ngăn replacement do thuộc tính thực tế thay đổi.

Tương tự, các thay đổi sau cần được đánh giá riêng:

- Đổi tên bucket, database identifier hoặc tên tài nguyên ở API đích.
- Thay subnet, VPC, region hoặc tài khoản.
- Thay AMI, image, kích thước máy hoặc thuộc tính buộc thay thế.
- Thay encryption key, policy, network interface hoặc cấu hình dữ liệu.
- Chuyển resource sang provider khác hoặc đổi loại resource.

Nếu vừa refactor địa chỉ vừa thay đổi thuộc tính vật lý, plan có thể chứa cả thao tác move và update/replacement. Tách hai loại thay đổi thành các pull request riêng thường giúp review và chẩn đoán dễ hơn.

## Quy trình refactor an toàn

Trước khi thay đổi địa chỉ, thực hiện các bước sau:

1. **Xác định mục tiêu:** ghi rõ chỉ đổi tên/cấu trúc hay còn thay đổi thuộc tính tài nguyên.
2. **Kiểm tra phiên bản Terraform:** xác nhận phiên bản hỗ trợ `moved` block nếu chọn cách này.
3. **Kiểm kê địa chỉ hiện tại:** dùng `terraform state list` và `terraform state show` để xác nhận binding.
4. **Kiểm tra state và workspace:** xác minh backend, workspace, tài khoản, region và quyền truy cập.
5. **Bảo vệ state:** xác nhận backend locking và backup theo quy trình; state có thể chứa dữ liệu nhạy cảm nên bảo vệ bản sao.
6. **Thực hiện refactor mã:** đổi tên hoặc chuyển resource/module và thêm mapping tương ứng.
7. **Tạo plan:** dùng đúng phiên bản công cụ, provider và đầu vào của môi trường.
8. **Đọc kỹ plan:** xác nhận Terraform nhận diện việc di chuyển địa chỉ; kiểm tra không có create/destroy/replacement ngoài ý muốn.
9. **Review và apply:** phê duyệt đúng plan artifact và áp dụng theo quy trình của môi trường.
10. **Xác minh state:** dùng `terraform state list`, `terraform state show` và plan mới để xác nhận địa chỉ mới quản lý đúng tài nguyên cũ.

Ví dụ chu trình review:

```bash
terraform state list
terraform state show aws_instance.web
terraform plan -out=refactor.tfplan
terraform show refactor.tfplan
terraform apply refactor.tfplan
terraform state list
terraform plan
```

Lệnh `terraform state show` và plan có thể hiển thị thuộc tính nhạy cảm; không đưa output hoặc file plan lên nơi công khai. Nếu dùng remote backend, thực hiện theo chính sách backup và locking của backend. Không kéo state về máy cá nhân nếu quy trình tổ chức không cho phép.

## Đọc plan sau khi thêm `moved` block

Khi mapping đúng và không có thay đổi thuộc tính khác, plan thường thể hiện rằng resource đã được chuyển từ địa chỉ cũ sang địa chỉ mới. Kết quả mong muốn là Terraform tiếp tục quản lý cùng đối tượng mà không tạo mới hoặc xóa đối tượng đó.

Các dấu hiệu cần xem xét:

- Plan xác nhận địa chỉ cũ được chuyển sang địa chỉ mới.
- Không có hành động destroy/create chỉ do đổi nhãn hoặc module path.
- Các resource phụ thuộc vẫn tham chiếu đúng địa chỉ hoặc output.
- Không có thay đổi ngoài dự kiến đối với thuộc tính vật lý.
- Không có xung đột vì địa chỉ đích đã được state dùng cho tài nguyên khác.

Nếu plan vẫn đề xuất destroy/create, hãy dừng lại. Kiểm tra địa chỉ `from` và `to`, module path, chỉ số hoặc khóa instance, cấu hình resource và phiên bản Terraform. Không apply chỉ với hy vọng provider sẽ nhận ra đó là cùng tài nguyên.

## Duy trì `moved` block trong module dùng chung

Nếu một module được nhiều nhóm hoặc repository sử dụng, `moved` block có thể giúp người dùng nâng cấp mà không phải tự chạy `terraform state mv`. Ví dụ, module đổi địa chỉ nội bộ từ `aws_security_group.app` sang `aws_security_group.application`. Giữ mapping trong phiên bản module mới cho phép state của người dùng cũ được chuyển khi họ nâng cấp.

Không nên xóa các `moved` block quá sớm trong module đã phát hành rộng rãi. Người dùng nâng cấp từ phiên bản cũ có thể vẫn cần mapping đó. Trước khi loại bỏ, cần hiểu chính sách tương thích và phạm vi phiên bản mà tổ chức hỗ trợ. Với cấu hình root chỉ dùng nội bộ, nhóm có thể dọn mapping sau khi mọi state liên quan đã chuyển và không còn quy trình nâng cấp cần mapping cũ; quyết định này nên được ghi trong quy ước repository.

Một module công khai hoặc module dùng chung có thể cần giữ lịch sử mapping lâu dài để hỗ trợ người dùng nhảy từ nhiều phiên bản cũ. Khi có nhiều bước refactor, kiểm tra các đường chuyển địa chỉ để bảo đảm người dùng từ phiên bản được hỗ trợ có thể nâng cấp an toàn.

## Các giới hạn và tình huống cần thận trọng

- **Địa chỉ đích đã tồn tại:** Terraform không thể gộp tùy tiện hai binding khác nhau vào cùng một địa chỉ. Xác định rõ tài nguyên nào sẽ được quản lý và xử lý xung đột trước.
- **Đổi khóa instance:** cần ánh xạ đúng từng instance; khóa mới phải đại diện cho cùng đối tượng logic.
- **Thay đổi resource type:** không giả định có thể dùng `moved` block để chuyển mọi loại resource sang loại khác. Kiểm tra khả năng chuyển state được provider và phiên bản Terraform hỗ trợ; có thể cần quy trình migration riêng.
- **Khác state/backend:** `moved` block hoạt động trong phạm vi state mà cấu hình đang quản lý. Chuyển tài nguyên giữa hai state cần quy trình bàn giao riêng, backup và phối hợp để tránh hai state cùng sở hữu một đối tượng.
- **Thay đổi vật lý đồng thời:** moved không triệt tiêu replacement do thuộc tính thay đổi.
- **Provider hoặc account khác:** chuyển địa chỉ không tự chuyển tài nguyên giữa tài khoản, region hoặc provider. Cần kiểm tra import/migration phù hợp.
- **State bị thao tác đồng thời:** chạy refactor khi pipeline khác đang apply có thể gây xung đột. Điều phối và locking trước khi thay đổi.
- **Bản sao state không được bảo vệ:** state có thể chứa dữ liệu nhạy cảm; backup phải được mã hóa, phân quyền và lưu theo chính sách.

## Những sai lầm thường gặp

- **Đổi tên block rồi apply ngay.** Terraform có thể xem địa chỉ mới là tài nguyên mới và địa chỉ cũ là tài nguyên cần xóa.
- **Nhầm nhãn HCL với tên vật lý.** Đổi `aws_instance.web` không giống đổi thuộc tính `name` hoặc tên dịch vụ trên nền tảng.
- **Dùng `moved` để che thay đổi cấu hình thực.** Mapping không ngăn replacement khi thuộc tính buộc tạo lại tài nguyên.
- **Không ánh xạ từng instance của `for_each`/`count`.** Có thể chuyển nhầm instance hoặc để một số binding cũ chưa được xử lý.
- **Chạy `terraform state mv` ở sai workspace.** Lệnh có thể chuyển binding trong state khác môi trường dự kiến.
- **Quên cập nhật tham chiếu và output.** Mã có thể còn dùng tên module hoặc địa chỉ cũ trong các biểu thức khác.
- **Xóa `moved` block quá sớm.** Người dùng module chưa nâng cấp từ địa chỉ cũ có thể gặp replacement ngoài ý muốn.
- **Không đọc plan sau refactor.** Cấu hình hợp lệ về cú pháp không bảo đảm state được ánh xạ đúng.

## Bài tập tự kiểm tra

Một nhóm có resource `aws_instance.worker[0]` trong state production. Nhóm muốn đổi cấu hình từ `count = 1` sang `for_each` với khóa `primary`, đồng thời đổi tên module chứa resource từ `compute` sang `application_compute`. Mục tiêu chỉ là làm rõ cấu trúc mã; instance đang chạy phải được giữ nguyên.

Hãy xác định:

1. Địa chỉ cũ đầy đủ trong state là gì?
2. Địa chỉ mới đầy đủ sau khi đổi module và `for_each` là gì?
3. Cần mapping nào để chuyển đúng instance?
4. Những thuộc tính nào cần giữ nguyên để tránh replacement vật lý?
5. Bằng chứng nào trong plan cho thấy chỉ có chuyển địa chỉ?
6. Cần kiểm tra workspace, backend, backup và pipeline nào trước khi apply?

Gợi ý: xác định địa chỉ nguồn và đích đầy đủ, bao gồm module path và khóa instance. Dùng `moved` block phù hợp nếu phiên bản Terraform hỗ trợ; giữ nguyên các thuộc tính vật lý trong lần refactor này. Tạo plan trên đúng production state và dừng nếu thấy destroy/create. Sau apply, xác minh instance ID không đổi và địa chỉ state mới đang quản lý đúng đối tượng.

Khi thay đổi tên hoặc cấu trúc mã IaC, hãy phân biệt **refactor địa chỉ quản lý** với **thay đổi tài nguyên thực tế**. Dùng `moved` block hoặc `terraform state mv` để chuyển binding, review plan trước apply và xác minh state sau thay đổi. Làm đúng các bước này giúp mã phát triển theo kiến trúc mới mà hạ tầng đang chạy vẫn được giữ nguyên.
