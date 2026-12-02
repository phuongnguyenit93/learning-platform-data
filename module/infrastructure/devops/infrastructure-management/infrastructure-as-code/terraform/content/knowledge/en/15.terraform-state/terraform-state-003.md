# Đọc địa chỉ resource, module và instance trong state

## State lưu những gì và vì sao cần đọc đúng địa chỉ?

Terraform dùng state để ghi nhận các đối tượng mà cấu hình đang quản lý và liên kết chúng với địa chỉ trong module. State cũng lưu các thuộc tính mà Terraform cần cho những lần lập kế hoạch tiếp theo, thông tin output và dữ liệu liên quan đến provider. Khi cần kiểm tra một máy ảo, subnet hoặc resource nằm sâu trong module, người vận hành phải xác định đúng địa chỉ trong state trước khi đọc chi tiết.

Địa chỉ trong state là tên định danh theo cấu trúc Terraform. Nó được hình thành từ đường dẫn module, loại resource, tên cục bộ và chỉ số hoặc khóa instance nếu resource được lặp. Địa chỉ này khác với ID do cloud cấp, ARN, tên hiển thị hoặc địa chỉ IP của đối tượng thực tế. Ví dụ, `aws_instance.web` là địa chỉ Terraform; `i-0123456789abcdef0` có thể là ID instance AWS được lưu trong thuộc tính `id` của đối tượng đó.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, đọc đúng địa chỉ state là bước cần thiết để kiểm tra tài nguyên, đối chiếu plan, điều tra drift và chuẩn bị các thao tác quản lý state có kiểm soát. Bài này tập trung vào việc đọc địa chỉ resource, module và instance từ state bằng các lệnh CLI chỉ đọc.

## Cấu trúc địa chỉ trong state

Một resource đơn lẻ trong root module thường có địa chỉ:

```text
<resource_type>.<resource_name>
```

Ví dụ cấu hình:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Địa chỉ tương ứng là `aws_instance.web`. Trong đó:

- `aws_instance` là loại resource do provider cung cấp.
- `web` là tên cục bộ do người viết HCL đặt trong module.

Khi resource nằm trong child module, địa chỉ được thêm tiền tố module:

```text
module.<module_name>.<resource_type>.<resource_name>
```

Ví dụ `module.network.aws_vpc.main` chỉ resource `aws_vpc.main` bên trong lần gọi module có nhãn `network` ở root module. Với module lồng nhau, mỗi cấp module được thêm vào đường dẫn:

```text
module.platform.module.network.aws_subnet.private
```

Địa chỉ được đọc từ root xuống module chứa resource. Tên thư mục không tự quyết định địa chỉ; nhãn trong khối `module "..."` mới tạo nên thành phần `module.<name>`.

## Địa chỉ của module và resource bên trong module

Một module call có nhãn do người viết cấu hình chọn:

```hcl
module "network" {
  source   = "./modules/network"
  vpc_cidr = "10.180.0.0/16"
}
```

Trong child module, giả sử có:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  cidr_block = "10.180.1.0/24"
  vpc_id     = aws_vpc.main.id
}
```

Địa chỉ resource trong state sẽ có dạng:

```text
module.network.aws_vpc.main
module.network.aws_subnet.private
```

Module call có địa chỉ module như `module.network`, nhưng `terraform state list` chủ yếu liệt kê các địa chỉ resource instance đang có trong state. Không nhất thiết có một dòng riêng chỉ ghi `module.network`. Ta nhận ra các resource thuộc module bằng tiền tố `module.network.` trong địa chỉ của chúng.

Nếu module gọi một module khác, đường dẫn tiếp tục được lồng:

```text
module.network.module.subnets.aws_subnet.private
```

Đường dẫn này giúp phân biệt các resource cùng loại và tên cục bộ nhưng thuộc những lần gọi module khác nhau.

## Địa chỉ instance với count

Khi resource dùng `count`, Terraform tạo các instance có chỉ số bắt đầu từ `0`. Địa chỉ của từng instance có chỉ số đặt sau tên resource:

```hcl
resource "aws_instance" "worker" {
  count         = 3
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Các địa chỉ instance là:

```text
aws_instance.worker[0]
aws_instance.worker[1]
aws_instance.worker[2]
```

Nếu resource nằm trong module, chỉ số của module và chỉ số của resource xuất hiện ở đúng cấp tương ứng:

```text
module.application[0].aws_instance.worker[1]
```

Địa chỉ này có nghĩa là instance module thứ nhất (chỉ số `0`) chứa resource worker instance thứ hai (chỉ số `1`). Khi đọc state, cần phân biệt hai chỉ số để không nhầm module instance với resource instance.

## Địa chỉ instance với for_each

Với `for_each`, Terraform dùng khóa của map hoặc phần tử của set để định danh instance. Địa chỉ có khóa trong ngoặc vuông:

```hcl
resource "aws_instance" "service" {
  for_each = {
    api    = "t3.small"
    worker = "t3.micro"
  }

  ami           = var.ami_id
  instance_type = each.value
}
```

Các địa chỉ instance là:

```text
aws_instance.service["api"]
aws_instance.service["worker"]
```

Module cũng có thể dùng `for_each`:

```hcl
module "network" {
  for_each = {
    primary   = "10.190.0.0/16"
    secondary = "10.200.0.0/16"
  }

  source   = "./modules/network"
  vpc_cidr = each.value
}
```

Resource VPC bên trong module có địa chỉ:

```text
module.network["primary"].aws_vpc.main
module.network["secondary"].aws_vpc.main
```

Nếu resource bên trong module cũng dùng `for_each`, địa chỉ sẽ có cả khóa module và khóa resource, ví dụ:

```text
module.network["primary"].aws_subnet.private["app"]
```

Khóa `primary` xác định module instance; khóa `app` xác định resource instance bên trong module đó. Khi khóa bị đổi hoặc bị loại khỏi đầu vào, địa chỉ state có thể thay đổi và Terraform có thể đề xuất xóa/tạo instance tương ứng. Vì vậy, khóa `for_each` nên có ý nghĩa và ổn định.

## Địa chỉ data source trong state

Data source dùng để đọc dữ liệu từ provider. Địa chỉ của nó có tiền tố `data.`:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["approved-app-image-*"]
  }
}
```

Địa chỉ data source là:

```text
data.aws_ami.approved
```

Data source cũng có thể nằm trong module hoặc được lặp bằng `count`/`for_each`:

```text
data.aws_availability_zones.available
module.network.data.aws_subnets.private
data.aws_subnet.selected[0]
module.network["primary"].data.aws_subnet.selected["app"]
```

Data source không tạo tài nguyên mới theo cách của resource, nhưng kết quả đọc có thể được lưu trong state để Terraform dùng ở các lần đánh giá tiếp theo. Vì vậy, `terraform state list` có thể hiển thị địa chỉ `data.*` bên cạnh các địa chỉ resource.

## Liệt kê địa chỉ bằng terraform state list

Lệnh `terraform state list` liệt kê các địa chỉ resource instance mà state hiện tại biết đến:

```bash
terraform state list
```

Đầu ra minh họa:

```text
aws_s3_bucket.logs
module.application.aws_instance.web
module.network.aws_vpc.main
module.network.aws_subnet.private["app"]
module.network.aws_subnet.private["data"]
```

Từ danh sách này, có thể nhận biết resource nào nằm ở root module, resource nào nằm trong child module và instance nào được tạo bằng `for_each`. Với resource lặp bằng `count`, địa chỉ sẽ có chỉ số số nguyên như `[0]`, `[1]`.

Có thể giới hạn danh sách theo một địa chỉ hoặc tiền tố module để tập trung kiểm tra:

```bash
terraform state list 'module.network'
```

Lệnh này giúp xem các resource thuộc module `network` và các module con của nó. Nếu không có kết quả, chưa nên kết luận tài nguyên không tồn tại trên nền tảng; có thể bạn đang ở sai workspace/backend hoặc tài nguyên chưa được import vào state hiện tại.

### Tìm địa chỉ bằng ID từ nền tảng

Khi biết ID do cloud cấp nhưng chưa biết địa chỉ Terraform, có thể lọc bằng tùy chọn `-id`:

```bash
terraform state list -id='i-0123456789abcdef0'
```

Terraform trả về địa chỉ trong state có thuộc tính ID khớp giá trị được cung cấp. Cách này hữu ích khi nhận ticket có ID từ AWS console nhưng cần tìm resource tương ứng trong cấu hình Terraform.

ID có thể không duy nhất trên mọi loại resource hoặc provider. Nếu lệnh trả nhiều địa chỉ, hãy kiểm tra từng địa chỉ bằng `terraform state show` và xác minh loại tài nguyên, module, workspace cùng thuộc tính liên quan.

## Xem chi tiết một instance bằng terraform state show

Sau khi tìm được địa chỉ, dùng `terraform state show` để đọc các thuộc tính đã lưu cho một resource instance:

```bash
terraform state show 'module.application.aws_instance.web'
```

Đầu ra minh họa:

```text
# module.application.aws_instance.web:
resource "aws_instance" "web" {
    ami           = "ami-0123456789abcdef0"
    id            = "i-0123456789abcdef0"
    instance_type = "t3.micro"
    private_ip    = "10.20.1.15"
    subnet_id     = "subnet-0123456789abcdef0"
}
```

Đầu ra cho biết địa chỉ Terraform và các thuộc tính state đang lưu. `id` là định danh từ AWS, còn địa chỉ `module.application.aws_instance.web` là định danh trong Terraform. Các thuộc tính có thể bao gồm giá trị do người dùng cấu hình, giá trị provider trả về và thông tin được lưu để Terraform lập kế hoạch.

Với resource có nhiều instance, phải chỉ rõ instance cần xem:

```bash
terraform state show 'aws_instance.worker[1]'
terraform state show 'aws_instance.service["api"]'
terraform state show 'module.network["primary"].aws_subnet.private["app"]'
```

Không dùng địa chỉ collection chung khi mục tiêu là xem một instance cụ thể. Nếu resource có `count` hoặc `for_each`, hãy lấy đúng địa chỉ đầy đủ từ `terraform state list` rồi truyền cho `state show`.

## Đặt dấu nháy cho địa chỉ có khóa hoặc chỉ số

Địa chỉ có ngoặc vuông, khóa chuỗi và dấu nháy kép cần được truyền nguyên vẹn qua shell. Cách đơn giản là đặt toàn bộ địa chỉ trong dấu nháy đơn:

```bash
terraform state show 'aws_instance.service["api"]'
```

Dạng này phù hợp với Bash và PowerShell: dấu nháy đơn bao toàn bộ đối số, còn dấu nháy kép bên trong được giữ nguyên cho Terraform phân tích địa chỉ. Nếu bỏ dấu nháy, shell có thể diễn giải một phần ký tự hoặc làm thay đổi đối số được truyền.

Khi viết script, cần chú ý quy tắc quoting của shell đang dùng. Không tự ý thêm dấu gạch chéo ngược vào địa chỉ nếu shell đã bảo toàn chuỗi; hãy kiểm tra chính xác đối số được truyền để tránh địa chỉ sai.

## Xác minh đúng backend và workspace trước khi đọc state

`terraform state list` và `terraform state show` đọc state của root module, backend và workspace hiện đang được chọn. Cùng một thư mục cấu hình có thể gắn với nhiều state độc lập, ví dụ các workspace `dev`, `staging` và `production`.

Trước khi kết luận một địa chỉ không có trong state, kiểm tra workspace:

```bash
terraform workspace show
```

Sau đó liệt kê state:

```bash
terraform state list
```

Nếu backend dùng remote state, hãy xác nhận cấu hình backend và thông tin đăng nhập đang trỏ đúng môi trường. Không chuyển workspace hoặc đổi backend chỉ để tìm một địa chỉ nếu chưa hiểu quy trình vận hành của dự án. Việc đọc state sai môi trường có thể dẫn đến kết luận sai về tài nguyên hoặc tạo rủi ro nếu sau đó dùng nhầm địa chỉ cho một lệnh thay đổi state.

Một địa chỉ có thể tồn tại trong state `production` nhưng không xuất hiện trong state `dev`. Đây không nhất thiết là lỗi; hai workspace có thể quản lý các instance độc lập dù dùng cùng một HCL.

## Phân biệt các lệnh đọc state

Một số lệnh CLI có tên gần nhau nhưng phục vụ mục đích khác nhau:

| Lệnh | Phạm vi hiển thị | Mục đích |
|---|---|---|
| `terraform state list` | Địa chỉ resource instance trong state hiện tại | Tìm địa chỉ cần kiểm tra |
| `terraform state show ADDRESS` | Thuộc tính của một instance | Kiểm tra chi tiết đối tượng đã lưu |
| `terraform show` | Snapshot state hiện tại hoặc saved plan được chỉ định | Xem trạng thái hoặc kế hoạch ở phạm vi rộng hơn |
| `terraform output` | Các output root module đã lưu trong state | Đọc kết quả được module công bố |
| `terraform state pull` | Nội dung state thô dưới dạng JSON | Phục vụ kiểm tra hoặc sao lưu nâng cao |

`terraform state pull` có thể in toàn bộ nội dung state, trong đó có thể có mật khẩu, token hoặc dữ liệu nhạy cảm. Không đưa đầu ra này vào log công khai, issue hoặc chat. Với nhu cầu xác định địa chỉ và xem một resource, `state list` và `state show` thường đủ dùng.

`terraform show` không thay thế hoàn toàn `terraform state show`: lệnh đầu hiển thị snapshot hoặc plan tổng thể, còn lệnh sau tập trung vào một địa chỉ resource instance trong state.

## Đọc địa chỉ state để điều tra drift và review plan

Khi plan hiển thị một thay đổi bất ngờ, địa chỉ giúp xác định đúng resource instance đang bị tác động. Có thể đối chiếu theo quy trình:

1. Đọc địa chỉ trong phần resource của plan, bao gồm module path và khóa instance.
2. Dùng `terraform state list` để xác nhận địa chỉ thuộc state hiện tại.
3. Dùng `terraform state show '<address>'` để xem các thuộc tính đang lưu.
4. So sánh thuộc tính state với cấu hình HCL và thông tin trên nền tảng.
5. Xác định thay đổi đến từ cấu hình, thao tác ngoài Terraform, dữ liệu provider mới hay việc đổi địa chỉ do `count`/`for_each`.
6. Chỉ sau khi hiểu nguyên nhân mới quyết định sửa HCL, import, di chuyển địa chỉ hoặc thực hiện thay đổi khác theo quy trình được phê duyệt.

Ví dụ, plan hiển thị `module.application.aws_instance.web` cần thay thế. Địa chỉ này cho biết instance thuộc module `application`. Dùng state show để xem ID hiện tại, AMI, subnet và các thuộc tính liên quan; sau đó kiểm tra HCL và dữ liệu provider để hiểu vì sao replacement được đề xuất.

Địa chỉ state cũng giúp phân biệt một resource bị thay thế với một instance mới do khóa `for_each` thay đổi. Nếu plan cho thấy `aws_instance.service["worker"]` bị destroy và `aws_instance.service["batch"]` được create, có thể khóa đầu vào đã đổi từ `worker` sang `batch`. Đây là thay đổi định danh instance, không chỉ là cập nhật một thuộc tính.

## Những lưu ý bảo mật khi đọc state

Các lệnh đọc state không thay đổi tài nguyên, nhưng dữ liệu được hiển thị vẫn có thể nhạy cảm. `terraform state show`, `terraform show` và đặc biệt `terraform state pull` có thể tiết lộ giá trị đã lưu trong state.

- Chỉ đọc state trong môi trường và tài khoản được cấp quyền.
- Không sao chép output có token, mật khẩu, private key hoặc connection string vào log hay kênh công khai.
- Bảo vệ quyền truy cập remote backend và bật mã hóa theo khả năng của backend.
- Không commit state file hoặc bản sao state vào repository.
- Khi cần chia sẻ kết quả điều tra, chỉ trích phần địa chỉ và thuộc tính không nhạy cảm.
- Không dùng các lệnh thay đổi state như `state mv` hoặc `state rm` trong một bước chỉ nhằm kiểm tra địa chỉ.

`state list` thường chỉ hiển thị địa chỉ nên phù hợp để tìm kiếm ban đầu. Dù vậy, vẫn cần tuân thủ quyền truy cập và quy trình audit của môi trường.

## Quy trình thực hành đọc địa chỉ

Một quy trình ngắn để xác định và kiểm tra resource instance:

```bash
terraform workspace show
terraform state list
terraform state list 'module.network'
terraform state show 'module.network.aws_vpc.main'
```

Nếu chỉ biết ID từ nền tảng:

```bash
terraform state list -id='i-0123456789abcdef0'
```

Sau khi nhận địa chỉ từ kết quả, dùng `terraform state show` với đúng địa chỉ để đọc thuộc tính. Nếu có khóa `for_each` hoặc chỉ số `count`, đặt địa chỉ trong dấu nháy đơn để shell giữ nguyên chuỗi.

Các lệnh trên là thao tác đọc. Những thao tác như `terraform state mv`, `terraform state rm` hoặc import có thể thay đổi binding trong state và cần quy trình riêng, backup phù hợp cùng review. Không dùng chúng chỉ để thử xem địa chỉ nào tồn tại.

## Những nhầm lẫn thường gặp

**Nhầm địa chỉ Terraform với ID cloud.** `module.network.aws_vpc.main` là địa chỉ trong state; `vpc-...` là ID do AWS cấp. Dùng địa chỉ cho `state show`, còn ID có thể dùng để tìm kiếm bằng `state list -id`.

**Quên module path.** Resource trong child module có tiền tố `module.<name>`. Nếu module lồng nhau, cần ghi đủ từng cấp.

**Quên chỉ số hoặc khóa instance.** Với `count` hoặc `for_each`, một instance cụ thể có `[0]` hoặc `["key"]`. Dùng địa chỉ đầy đủ được liệt kê bởi `terraform state list`.

**Cho rằng module luôn xuất hiện như một dòng riêng.** State list chủ yếu liệt kê resource instance. Module path được nhìn thấy qua tiền tố trên địa chỉ các resource bên trong module.

**Nhầm resource và data source.** Data source có tiền tố `data.`; resource thông thường không có tiền tố này.

**Tìm không thấy địa chỉ rồi kết luận resource đã bị xóa.** Kiểm tra workspace, backend, state hiện tại và khả năng resource chưa được import hoặc đã đổi địa chỉ.

**Chia sẻ toàn bộ output state để nhờ hỗ trợ.** State có thể chứa bí mật. Chỉ chia sẻ địa chỉ và phần thuộc tính đã loại bỏ dữ liệu nhạy cảm.

## Kết luận

Địa chỉ trong state kết hợp đường dẫn module, loại resource, tên cục bộ và chỉ số hoặc khóa instance. Resource ở root có dạng `aws_instance.web`; resource trong child module có dạng `module.network.aws_vpc.main`; instance lặp có thêm `[0]` hoặc `["key"]`; data source có tiền tố `data.`. Dùng `terraform state list` để tìm địa chỉ và `terraform state show` để xem chi tiết một instance, đồng thời xác minh đúng backend và workspace. Phân biệt địa chỉ Terraform với ID cloud giúp điều tra plan và drift chính xác; bảo vệ đầu ra state giúp tránh làm lộ thông tin nhạy cảm trong quá trình vận hành.
