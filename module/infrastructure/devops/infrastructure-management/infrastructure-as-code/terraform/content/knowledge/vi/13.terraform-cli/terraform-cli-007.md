# Phân biệt terraform destroy với thay đổi cấu hình loại bỏ tài nguyên

## Hai cách khác nhau để yêu cầu Terraform xóa hạ tầng

Terraform có thể xóa tài nguyên từ xa trong hai tình huống thường gặp. Người vận hành có thể chủ động yêu cầu hủy toàn bộ tài nguyên được quản lý trong state hiện tại bằng lệnh `terraform destroy`. Hoặc người phát triển có thể sửa cấu hình để một resource không còn được khai báo, khiến Terraform đề xuất xóa đối tượng tương ứng khi chạy một plan thông thường.

Hai thao tác đều có thể dẫn đến hành động destroy trên nền tảng, nhưng ý nghĩa và phạm vi khác nhau. `terraform destroy` là một chế độ lập kế hoạch và áp dụng nhằm dọn toàn bộ hạ tầng thuộc root module và state đang được chọn. Xóa một khối `resource`, giảm `count`, hoặc loại một khóa khỏi `for_each` là thay đổi trạng thái mong muốn trong cấu hình; Terraform chỉ đề xuất xóa những instance không còn được cấu hình quản lý, trong khi các resource khác tiếp tục được quản lý.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, cần phân biệt hai cách này để tránh xóa nhầm môi trường, bảo vệ tài nguyên dùng chung và kiểm soát vòng đời hạ tầng qua plan/apply. Cũng cần phân biệt việc xóa tài nguyên thực tế với việc ngừng quản lý một đối tượng trong state mà vẫn để nó tồn tại trên nền tảng.

## terraform destroy: hủy hạ tầng trong state hiện tại

`terraform destroy` là lệnh tiện ích tương đương với `terraform apply -destroy`. Nó yêu cầu Terraform lập kế hoạch hủy các resource instance được quản lý bởi state của root module đang chạy, sau đó áp dụng kế hoạch đó nếu người vận hành xác nhận.

```bash
terraform destroy
```

Theo mặc định, Terraform hiển thị kế hoạch destroy và yêu cầu xác nhận trước khi thực hiện. Khi được xác nhận, Terraform gọi provider để xóa các đối tượng từ xa theo thứ tự phù hợp với đồ thị phụ thuộc, rồi cập nhật state để phản ánh kết quả.

Có thể xem trước kế hoạch hủy mà chưa thực hiện bằng:

```bash
terraform plan -destroy
```

Trong quy trình cần review và phê duyệt, lưu kế hoạch vào file:

```bash
terraform plan -destroy -out=destroy.tfplan
```

Sau khi người có trách nhiệm kiểm tra và phê duyệt đúng file plan đó, áp dụng:

```bash
terraform apply destroy.tfplan
```

Saved plan ghi lại các hành động đã được lập kế hoạch. Khi apply saved plan, không cần truyền lại `-destroy`. Nếu state đã thay đổi hoặc plan không còn hợp lệ, Terraform có thể từ chối áp dụng; khi đó cần tạo và review một plan mới.

`terraform destroy` không xóa mã HCL trong repository. Các khối resource vẫn còn trong cấu hình, nhưng sau khi hủy thành công, state hiện tại không còn binding của các đối tượng đã bị xóa. Nếu chạy `terraform plan` thông thường sau đó mà vẫn giữ nguyên cấu hình, Terraform sẽ đề xuất tạo lại những resource đó. Đây là điểm quan trọng: destroy hủy hạ tầng đang được quản lý, còn cấu hình vẫn mô tả rằng hạ tầng ấy cần tồn tại.

## Phạm vi của terraform destroy

Phạm vi destroy được xác định bởi root module, backend và workspace đang hoạt động khi chạy lệnh. Lệnh này tác động đến các resource mà state tương ứng quản lý; nó không tự động hủy mọi tài nguyên trong tài khoản cloud hoặc mọi workspace của dự án.

Trước khi chạy, hãy xác minh:

- Thư mục làm việc có đúng root module cần dọn không.
- Backend đã khởi tạo có trỏ đến state mong muốn không.
- Workspace hiện tại có đúng môi trường cần hủy không.
- State đang quản lý những resource instance nào.
- Có tài nguyên dùng chung, dữ liệu bền vững hoặc dịch vụ phụ thuộc cần giữ lại không.

Các lệnh hỗ trợ kiểm tra:

```bash
terraform workspace show
terraform state list
terraform plan -destroy
```

Ví dụ, cùng một root module có thể dùng các workspace `dev`, `staging` và `production`. Nếu backend và workspace tách biệt đúng cách, destroy trong workspace `dev` chỉ nhắm đến state của `dev`; nó không phải lệnh xóa cả `staging` và `production`. Tuy nhiên, nếu các môi trường không được tách state đúng cách hoặc nhiều cấu hình cùng quản lý một tài nguyên, phạm vi thực tế có thể khác dự kiến. Luôn kiểm tra state và plan thay vì suy luận chỉ từ tên thư mục.

## Thay đổi cấu hình để loại bỏ một resource

Terraform so sánh cấu hình hiện tại với state và trạng thái từ provider. Khi một resource đã được quản lý trong state nhưng khối khai báo tương ứng bị xóa khỏi cấu hình, Terraform nhận thấy đối tượng đó không còn thuộc trạng thái mong muốn. Một plan thông thường sẽ đề xuất destroy resource đó.

Ban đầu cấu hình có:

```hcl
resource "aws_instance" "temporary_worker" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}

resource "aws_s3_bucket" "application_logs" {
  bucket = var.logs_bucket_name
}
```

Sau khi xóa riêng khối `aws_instance.temporary_worker` khỏi HCL, cấu hình chỉ còn:

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = var.logs_bucket_name
}
```

Khi chạy:

```bash
terraform plan
```

Terraform đề xuất xóa instance `aws_instance.temporary_worker` vì resource này vẫn có trong state nhưng không còn trong cấu hình. Bucket log vẫn được quản lý và không bị xóa chỉ vì khối instance đã bị loại bỏ. Sau khi review và apply, Terraform xóa máy ảo được chỉ định và giữ bucket theo cấu hình.

Đây là cách phù hợp khi mục tiêu là thay đổi lâu dài thiết kế hạ tầng: một thành phần không còn cần tồn tại trong môi trường. Mã HCL và plan cùng thể hiện trạng thái mong muốn mới; các lần plan tiếp theo không đề xuất tạo lại resource đã loại bỏ.

## Loại bỏ một phần instance bằng count hoặc for_each

Không cần xóa toàn bộ khối resource mới có thể làm Terraform xóa tài nguyên. Với `count`, giảm số lượng sẽ loại các instance có chỉ số không còn nằm trong phạm vi:

```hcl
resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Nếu `worker_count` giảm từ `3` xuống `2`, instance có địa chỉ `aws_instance.worker[2]` sẽ được đề xuất destroy. Hai instance `[0]` và `[1]` vẫn nằm trong cấu hình và tiếp tục được quản lý.

Với `for_each`, bỏ một khóa khỏi map đầu vào sẽ loại instance tương ứng:

```hcl
variable "services" {
  type = map(string)
}

resource "aws_instance" "service" {
  for_each      = var.services
  ami           = var.ami_id
  instance_type = each.value
}
```

Nếu map đầu vào ban đầu có khóa `api`, `worker` và `scheduler`, sau đó chỉ còn `api` và `worker`, Terraform sẽ đề xuất xóa `aws_instance.service["scheduler"]`. Các instance có khóa còn lại được giữ nếu những thuộc tính khác không yêu cầu thay đổi.

Địa chỉ instance là một phần quan trọng của state. Với `count`, việc đổi thứ tự danh sách có thể làm cùng một chỉ số đại diện cho nội dung khác; với `for_each`, đổi khóa có thể khiến Terraform xem đó là instance cũ bị xóa và instance mới được tạo. Hãy chọn khóa ổn định và đọc kỹ địa chỉ trong plan trước khi áp dụng.

## So sánh ba cách tạo ra hành động destroy

| Thao tác | Ý định | Phạm vi thông thường | Cấu hình sau thao tác |
|---|---|---|---|
| `terraform destroy` | Hủy hạ tầng đang được state hiện tại quản lý | Tất cả resource instance thuộc root module/state đang chọn | HCL vẫn mô tả resource nên plan thông thường có thể tạo lại chúng |
| Xóa khối `resource` khỏi HCL | Không còn quản lý và duy trì resource đó theo cấu hình | Resource instance thuộc khối bị loại bỏ | Resource không còn trong HCL; các lần plan sau không tạo lại nó |
| Giảm `count` hoặc bỏ khóa `for_each` | Giảm một phần tập instance mong muốn | Những instance không còn được biểu diễn bởi số lượng hoặc khóa hiện tại | Các instance còn lại tiếp tục được quản lý |

Trong cả ba trường hợp, Terraform cần lập kế hoạch trước khi gọi provider để xóa tài nguyên. Khác biệt nằm ở ý định được thể hiện trong cấu hình hay trong chế độ destroy của lệnh, và ở số lượng đối tượng bị tác động.

## Thay đổi cấu hình có thể kéo theo xóa các resource phụ thuộc

Xóa một khối resource không bảo đảm chỉ có một hành động destroy. Nếu các resource khác phụ thuộc vào đối tượng bị loại bỏ, cấu hình có thể không còn hợp lệ hoặc Terraform có thể cần thay đổi thêm những đối tượng liên quan. Ví dụ, nếu một resource vẫn tham chiếu `aws_vpc.main.id` nhưng khối VPC đã bị xóa, Terraform không thể đánh giá tham chiếu đó như cấu hình hợp lệ. Cần cập nhật hoặc loại bỏ các thành phần tiêu thụ trước khi bỏ resource nền.

Khi nhiều resource cùng được loại bỏ, Terraform dùng dependency graph để xác định thứ tự hủy. Thông thường, đối tượng phụ thuộc được hủy trước đối tượng mà nó phụ thuộc vào, tức thứ tự hủy đảo ngược thứ tự tạo. Điều này giúp tránh xóa network hoặc identity nền khi resource phía trên vẫn cần chúng.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.120.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.120.1.0/24"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.application.id
}
```

Đồ thị tạo đi từ VPC đến subnet rồi đến instance. Nếu cả ba resource bị loại bỏ khỏi cấu hình hoặc bị hủy bằng destroy, Terraform cần xử lý instance trước, subnet tiếp theo và VPC cuối cùng. Nếu chỉ muốn xóa instance, hãy loại riêng khối instance và giữ subnet/VPC; plan thông thường sẽ giữ các thành phần nền.

Không nên bỏ qua các hành động destroy bổ sung trong plan. Chúng có thể xuất phát từ phụ thuộc, thuộc tính buộc thay thế, thay đổi khóa `for_each`, hoặc cấu hình khác cùng bị sửa. Review toàn bộ kế hoạch để xác nhận từng hành động phù hợp với mục tiêu.

## Ngừng quản lý một resource nhưng giữ nó trên nền tảng

Đôi khi mục tiêu không phải xóa tài nguyên thật, mà là chuyển quyền quản lý sang một công cụ hoặc nhóm khác. Nếu chỉ xóa khối `resource` khỏi HCL, Terraform mặc định sẽ đề xuất destroy đối tượng. Để bỏ resource khỏi state mà vẫn giữ đối tượng trên nền tảng, cần dùng cơ chế chuyển giao phù hợp.

Với các phiên bản Terraform hỗ trợ `removed` block, có thể khai báo:

```hcl
removed {
  from = aws_instance.legacy

  lifecycle {
    destroy = false
  }
}
```

`destroy = false` yêu cầu Terraform quên binding của địa chỉ đó mà không gọi provider để xóa tài nguyên. Khi plan, cần xác nhận hành động là ngừng quản lý (forget/remove from state), không phải destroy. Sau khi chuyển giao, một hệ thống hoặc state khác có thể tiếp nhận quản lý; cần xác định rõ chủ sở hữu mới và tránh để hai state cùng quản lý một đối tượng.

Một cách thao tác trực tiếp khác là:

```bash
terraform state rm 'aws_instance.legacy'
```

Lệnh này loại binding khỏi state hiện tại nhưng không xóa máy ảo trên nền tảng. Nếu khối resource vẫn còn trong HCL, plan tiếp theo có thể đề xuất tạo một instance mới vì Terraform không còn binding cho đối tượng cũ. Vì vậy, khi dùng `state rm`, cần phối hợp thay đổi cấu hình hoặc chuyển giao state để tránh tạo trùng tài nguyên.

Không nhầm `removed` block với xóa resource block thông thường. Một bên chủ động khai báo việc ngừng quản lý mà không destroy; bên còn lại khiến Terraform thấy resource không còn được cấu hình và mặc định lập kế hoạch destroy.

## Data source không bị destroy như resource

Data source dùng để đọc thông tin từ provider, ví dụ AMI, availability zone hoặc subnet hiện có. Nó không đại diện cho một đối tượng mà Terraform tạo và sở hữu vòng đời theo cách của resource. Vì vậy, xóa khối `data` khỏi HCL không yêu cầu provider xóa đối tượng từ xa.

Ví dụ:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["approved-application-image-*"]
  }
}
```

Nếu xóa khối `data "aws_ami" "approved"`, Terraform ngừng truy vấn data source đó trong cấu hình. AMI mà truy vấn từng trả về vẫn tồn tại trên AWS; Terraform không xóa AMI chỉ vì data block biến mất. Tuy nhiên, nếu một resource còn tham chiếu `data.aws_ami.approved.id`, cần cập nhật tham chiếu đó để cấu hình hợp lệ.

## Tương tác với prevent_destroy

`lifecycle { prevent_destroy = true }` có thể chặn kế hoạch destroy khi lifecycle rule còn hiện diện trong cấu hình:

```hcl
resource "aws_db_instance" "primary" {
  identifier = var.database_identifier
  engine     = "postgres"

  lifecycle {
    prevent_destroy = true
  }
}
```

Nếu resource vẫn còn trong HCL với `prevent_destroy = true`, một kế hoạch muốn destroy hoặc replace resource đó sẽ bị Terraform từ chối. Điều này có thể chặn cả `terraform destroy` nếu resource được bảo vệ vẫn có mặt trong cấu hình.

Tuy nhiên, `prevent_destroy` không phải một khóa bảo vệ độc lập được lưu trong state. Nếu xóa toàn bộ khối resource khỏi HCL, lifecycle rule cũng biến mất; Terraform không còn thấy `prevent_destroy` để chặn việc xóa resource đã bị loại khỏi cấu hình. Do đó, không được xem việc thêm `prevent_destroy` là bảo đảm rằng resource không thể bị xóa sau này. Với tài nguyên quan trọng, cần thêm quy trình review, quyền apply hạn chế, backup và chính sách bảo vệ ở cấp nền tảng.

## Quy trình chọn cách xóa phù hợp

Trước khi thực hiện, hãy xác định chính xác kết quả mong muốn:

1. **Muốn dọn toàn bộ môi trường tạm:** xác minh root module, backend và workspace; xem `terraform state list`; chạy `terraform plan -destroy` hoặc tạo saved destroy plan; review rồi apply.
2. **Muốn một resource không còn tồn tại trong thiết kế:** loại khối resource khỏi HCL hoặc điều chỉnh `count`/`for_each`; chạy plan thông thường và xác nhận chỉ các instance dự kiến bị destroy.
3. **Muốn giữ lại một số instance:** thay đổi số lượng hoặc khóa đầu vào, kiểm tra địa chỉ instance bị loại và các resource phụ thuộc.
4. **Muốn chuyển giao mà không xóa đối tượng thật:** dùng `removed` block với `destroy = false` nếu phiên bản hỗ trợ, hoặc quy trình `terraform state rm` có kiểm soát; đồng thời xác định chủ sở hữu mới.
5. **Chỉ muốn ngừng truy vấn dữ liệu:** loại data source khỏi HCL và cập nhật các biểu thức tham chiếu; không cần quy trình destroy cho đối tượng được đọc.

Một quy trình kiểm tra cơ bản cho thay đổi cấu hình:

```bash
terraform workspace show
terraform state list
terraform fmt -check
terraform validate
terraform plan -out=change.tfplan
```

Sau khi review plan, áp dụng chính file đã phê duyệt:

```bash
terraform apply change.tfplan
```

Đối với destroy toàn bộ, thay bước tạo plan bằng:

```bash
terraform plan -destroy -out=destroy.tfplan
```

Sau khi phê duyệt, chạy `terraform apply destroy.tfplan`. Không dùng `-auto-approve` để bỏ qua hàng rào phê duyệt trong môi trường có dữ liệu hoặc dịch vụ quan trọng. Nếu pipeline cần tự động hóa, hãy thiết kế approval gate riêng, phân quyền người tạo plan và người apply, đồng thời bảo vệ plan artifact và state.

## Các lỗi và rủi ro thường gặp

**Chạy destroy ở nhầm workspace.** Lệnh có thể hủy toàn bộ tài nguyên của state hiện tại. Kiểm tra `terraform workspace show`, backend và plan trước khi xác nhận.

**Nghĩ rằng terraform destroy xóa cấu hình HCL.** Lệnh chỉ hủy tài nguyên thuộc state hiện tại; mã cấu hình vẫn còn và có thể tạo lại tài nguyên ở lần plan/apply thông thường tiếp theo.

**Xóa khối resource nhưng quên resource tiêu thụ nó.** Tham chiếu đến địa chỉ không còn tồn tại có thể làm cấu hình không hợp lệ. Cập nhật luồng dữ liệu và phụ thuộc trước khi bỏ resource nền.

**Cho rằng prevent_destroy luôn chặn được xóa.** Khi toàn bộ resource block bị xóa, lifecycle rule cũng biến mất. Hãy dùng nhiều lớp bảo vệ thay vì chỉ dựa vào meta-argument này.

**Dùng state rm khi thực ra muốn destroy.** `terraform state rm` chỉ bỏ binding trong state; đối tượng trên nền tảng vẫn tồn tại. Nếu cấu hình còn resource đó, Terraform có thể đề xuất tạo thêm một đối tượng mới.

**Dùng state rm khi vẫn muốn Terraform tiếp tục quản lý.** Nếu mục tiêu là xóa một resource khỏi thiết kế, hãy thay đổi HCL và review plan; không bỏ binding thủ công vì điều đó làm Terraform mất thông tin quản lý.

**Không xem xét dữ liệu bền vững và phụ thuộc bên ngoài.** Destroy database, volume hoặc bucket có thể gây mất dữ liệu và gián đoạn dịch vụ. Xác minh backup, retention, snapshot và kế hoạch phục hồi trước khi apply.

**Coi plan thành công là bảo đảm destroy sẽ thành công.** Provider vẫn có thể gặp lỗi quyền, quota, dependency bên ngoài hoặc API. Theo dõi apply, xác minh state và kiểm tra tài nguyên thực tế sau khi thao tác hoàn tất.

## Kết luận

`terraform destroy` yêu cầu hủy các resource instance thuộc state của root module và workspace đang hoạt động; cấu hình HCL vẫn còn nên một plan thông thường có thể tạo lại chúng. Loại bỏ khối resource, giảm `count` hoặc bỏ khóa `for_each` thể hiện thay đổi lâu dài trong trạng thái mong muốn và chỉ nhắm đến các instance không còn được khai báo. Nếu muốn ngừng quản lý mà vẫn giữ đối tượng trên nền tảng, dùng `removed` block với `destroy = false` hoặc `terraform state rm` theo quy trình chuyển giao. Hãy phân biệt resource với data source, kiểm tra `prevent_destroy`, xác minh workspace/backend, đọc toàn bộ plan và bảo vệ state trước khi apply để tránh xóa nhầm hạ tầng hoặc dữ liệu.
