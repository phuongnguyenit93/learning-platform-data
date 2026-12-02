# Đọc định danh tài nguyên và địa chỉ resource trong cấu hình

## Vì sao cần hiểu địa chỉ resource?

Trong Terraform, mỗi resource được khai báo bằng một loại tài nguyên và một tên cục bộ trong module. Terraform kết hợp các thành phần này để tạo **địa chỉ resource** (resource address). Địa chỉ cho biết chính xác đối tượng nào trong cấu hình hoặc state đang được nhắc đến, kể cả khi đối tượng nằm sâu trong child module hoặc có nhiều instance do `count` hay `for_each` tạo ra.

Địa chỉ resource xuất hiện trong nhiều thao tác hằng ngày: đọc kết quả `terraform plan`, xem state, di chuyển resource trong state, import tài nguyên có sẵn hoặc tham chiếu thuộc tính giữa các resource. Nếu nhầm địa chỉ với tên hiển thị trên nền tảng cloud hoặc ID do provider cấp, bạn có thể xem nhầm đối tượng hoặc thao tác lên sai phần state.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, việc đọc đúng địa chỉ resource giúp hiểu đồ thị phụ thuộc, kiểm soát state và review thay đổi trước `apply`. Bài này tập trung vào cấu trúc địa chỉ của resource và data source, cách địa chỉ thay đổi theo module và instance, cùng cách dùng địa chỉ an toàn trong các lệnh Terraform.

## Cấu trúc cơ bản của một địa chỉ

Đối với một resource đơn lẻ trong root module, địa chỉ có dạng:

```text
<resource_type>.<resource_name>
```

Ví dụ:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Địa chỉ của resource này là `aws_instance.web`:

- `aws_instance` là loại resource (resource type), xác định loại đối tượng mà provider cung cấp.
- `web` là tên cục bộ (resource name) do người viết cấu hình chọn trong module.

Tên `web` chỉ cần duy nhất trong phạm vi các resource cùng loại trong module đó. Có thể khai báo một resource loại khác cũng tên `web`, nhưng không thể khai báo hai resource `aws_instance` cùng tên `web` trong cùng module. Tên này giúp cấu hình tham chiếu resource; nó không nhất thiết là tên máy ảo trên giao diện cloud.

Một resource có thể có nhiều thuộc tính. Để lấy thuộc tính trong biểu thức HCL, thêm tên thuộc tính sau địa chỉ:

```hcl
output "web_instance_id" {
  value = aws_instance.web.id
}

output "web_private_ip" {
  value = aws_instance.web.private_ip
}
```

`aws_instance.web` là địa chỉ resource; `.id` và `.private_ip` là thuộc tính được tham chiếu. ID thật của instance do provider trả về, còn địa chỉ resource được xác định từ cấu hình Terraform.

## Địa chỉ của resource trong child module

Khi resource nằm trong child module, địa chỉ bắt đầu bằng đường dẫn module. Mỗi thành phần `module.<module_name>` xác định một lần gọi module trong module cha.

Ví dụ root module gọi module `network`:

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = "10.60.0.0/16"
}
```

Trong `modules/network/main.tf`, có resource:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}
```

Địa chỉ đầy đủ của resource là:

```text
module.network.aws_vpc.main
```

Nếu module `network` lại gọi module con `subnets`, resource subnet bên trong module đó có địa chỉ lồng nhau:

```text
module.network.module.subnets.aws_subnet.private
```

Địa chỉ đầy đủ bắt đầu từ root module và đi lần lượt qua các lần gọi module đến resource đích. Tên thư mục `modules/network` không tự tạo thành địa chỉ; thành phần `network` trong địa chỉ lấy từ nhãn của khối `module "network"` ở cấu hình gọi module.

Một module có thể được gọi nhiều lần bằng các nhãn khác nhau:

```hcl
module "primary_network" {
  source   = "./modules/network"
  vpc_cidr = "10.60.0.0/16"
}

module "analytics_network" {
  source   = "./modules/network"
  vpc_cidr = "10.70.0.0/16"
}
```

Hai module dùng cùng source nhưng là hai module instance khác nhau. Resource VPC bên trong chúng có địa chỉ lần lượt là `module.primary_network.aws_vpc.main` và `module.analytics_network.aws_vpc.main`.

## Địa chỉ khi dùng count

Khi một resource hoặc module dùng `count`, Terraform tạo một dãy instance được đánh số bắt đầu từ `0`. Địa chỉ instance có thêm chỉ số trong ngoặc vuông:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Hai địa chỉ instance là:

```text
aws_instance.worker[0]
aws_instance.worker[1]
```

Địa chỉ không có chỉ số `aws_instance.worker` thường được dùng để chỉ toàn bộ resource collection trong biểu thức HCL, còn một instance cụ thể cần có chỉ số. Khi đọc state hoặc chạy lệnh tác động lên một instance, hãy dùng địa chỉ có chỉ số.

`count` cũng có thể áp dụng cho module:

```hcl
module "network" {
  count    = 2
  source   = "./modules/network"
  vpc_cidr = var.network_cidrs[count.index]
}
```

Resource VPC bên trong từng module instance có địa chỉ:

```text
module.network[0].aws_vpc.main
module.network[1].aws_vpc.main
```

Vì chỉ số được xác định theo vị trí, khi danh sách đầu vào thay đổi thứ tự hoặc giảm số lượng, một số chỉ số có thể đại diện cho nội dung khác trước đó. Với tập đối tượng có định danh ổn định, `for_each` thường giúp địa chỉ dễ hiểu và ít bị dịch chuyển hơn.

## Địa chỉ khi dùng for_each

`for_each` tạo instance theo khóa của map hoặc phần tử của set. Địa chỉ instance dùng khóa trong ngoặc vuông; với map, khóa được biểu diễn như chuỗi:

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

Địa chỉ của hai instance là:

```text
aws_instance.service["api"]
aws_instance.service["worker"]
```

Khóa là một phần của địa chỉ và phải được biết tại thời điểm lập kế hoạch. Nếu đổi khóa `worker` thành `batch`, Terraform xem đó là địa chỉ instance khác; kế hoạch có thể đề xuất xóa instance cũ và tạo instance mới, trừ khi bạn khai báo việc di chuyển địa chỉ bằng cơ chế phù hợp.

`for_each` cũng có thể dùng trên module:

```hcl
module "network" {
  for_each = {
    primary   = "10.80.0.0/16"
    secondary = "10.90.0.0/16"
  }

  source   = "./modules/network"
  vpc_cidr = each.value
}
```

Resource bên trong module có địa chỉ như:

```text
module.network["primary"].aws_vpc.main
module.network["secondary"].aws_vpc.main
```

So sánh hai cách lặp:

| Cách khai báo | Thành phần định danh instance | Ví dụ địa chỉ |
|---|---|---|
| Không dùng `count`/`for_each` | Một instance duy nhất | `aws_instance.web` |
| `count` | Chỉ số nguyên bắt đầu từ 0 | `aws_instance.web[0]` |
| `for_each` với map | Khóa map | `aws_instance.web["api"]` |
| `for_each` với set | Phần tử chuỗi của set | `aws_instance.web["worker"]` |

Với `for_each`, nên chọn khóa mang ý nghĩa nghiệp vụ ổn định như `api`, `worker` hoặc `primary`. Không nên tạo khóa từ giá trị ngẫu nhiên hoặc dữ liệu thay đổi không có chủ đích, vì khóa thay đổi đồng nghĩa địa chỉ instance thay đổi.

## Địa chỉ của data source

Data source dùng để đọc thông tin từ provider, không phải resource mà Terraform tạo và quản lý vòng đời theo cùng cách. Địa chỉ data source có tiền tố `data.`:

```hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}

resource "aws_instance" "web" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.micro"
}
```

Địa chỉ data source là `data.aws_ami.ubuntu`. Biểu thức `data.aws_ami.ubuntu.id` đọc thuộc tính `id` mà provider trả về. Địa chỉ resource tạo máy ảo là `aws_instance.web`. Hai địa chỉ khác nhau dù resource dùng dữ liệu từ data source.

Data source có thể nằm trong child module, dùng `count` hoặc `for_each`. Ví dụ địa chỉ có thể là:

```text
data.aws_availability_zones.available
data.aws_subnet.selected[0]
data.aws_ami.by_environment["production"]
module.network.data.aws_subnets.private
module.network["primary"].data.aws_subnets.private
```

Tiền tố `data.` giúp phân biệt khối `data` với khối `resource`. Data source thường được đọc trong plan khi đầu vào đã biết; nếu phụ thuộc vào giá trị chỉ có sau apply, Terraform có thể trì hoãn việc đọc và hiển thị thuộc tính là `(known after apply)`.

## Phân biệt địa chỉ resource với các loại tên khác

Trong dự án Terraform, có nhiều chuỗi cùng mô tả một đối tượng nhưng thuộc các hệ quy chiếu khác nhau:

| Giá trị | Ví dụ | Ý nghĩa |
|---|---|---|
| Địa chỉ resource | `aws_instance.web` | Định danh trong cấu hình và state Terraform |
| Địa chỉ instance | `aws_instance.web["api"]` | Định danh một instance trong resource lặp |
| Địa chỉ module | `module.network` | Định danh một lần gọi child module |
| Địa chỉ data source | `data.aws_ami.ubuntu` | Định danh khối đọc dữ liệu |
| Provider configuration | `aws.secondary` | Chọn cấu hình provider có alias trong module |
| ID do cloud cấp | `i-0123456789abcdef0` | Định danh đối tượng trên nền tảng AWS |
| ARN | `arn:aws:s3:::example-logs` | Tên tài nguyên theo định dạng của AWS |
| Tên hiển thị | `application-web-prod` | Nhãn do cấu hình hoặc nền tảng lưu cho người vận hành |

Địa chỉ Terraform được tạo từ cấu trúc module, loại và tên cục bộ, cùng khóa instance nếu có. Nó không phải ID hay ARN của đối tượng trên cloud. Khi provider trả `aws_instance.web.id`, đó là giá trị thuộc tính của resource; `aws_instance.web` vẫn là địa chỉ để Terraform tìm đúng resource trong state.

Tương tự, `aws.secondary` là tham chiếu đến provider configuration alias, không phải địa chỉ resource. Thuộc tính `provider = aws.secondary` trong một resource chỉ định cấu hình provider dùng để thao tác; nó không đổi địa chỉ của resource đó.

## Địa chỉ trong biểu thức HCL và trong lệnh CLI

Trong HCL, bạn thường tham chiếu resource bằng địa chỉ dạng biểu thức:

```hcl
resource "aws_security_group" "web" {
  name   = "web"
  vpc_id = aws_vpc.main.id
}

output "web_security_group_id" {
  value = aws_security_group.web.id
}
```

Trong CLI, một số lệnh yêu cầu địa chỉ resource làm đối số. Ví dụ xem danh sách resource trong state:

```bash
terraform state list
```

Xem chi tiết một resource:

```bash
terraform state show 'aws_instance.web["api"]'
```

Hoặc xem resource nằm trong child module:

```bash
terraform state show 'module.network.aws_vpc.main'
```

Khi địa chỉ có dấu ngoặc vuông, dấu ngoặc kép hoặc ký tự đặc biệt, hãy đặt toàn bộ địa chỉ trong dấu nháy phù hợp với shell để nó được truyền nguyên vẹn cho Terraform. Ví dụ trên dùng dấu nháy đơn theo cú pháp Bash và cũng giữ nguyên phần dấu nháy kép bên trong địa chỉ trong PowerShell.

Có thể dùng `terraform show -json` để xem biểu diễn máy đọc được của state hoặc plan. Trong JSON, địa chỉ thường xuất hiện ở trường `address`, hữu ích cho công cụ tự động hóa. Cần bảo vệ output JSON vì state và plan có thể chứa dữ liệu nhạy cảm.

## Địa chỉ và đồ thị phụ thuộc

Terraform dùng tham chiếu giữa các resource để suy ra quan hệ phụ thuộc. Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.100.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.100.1.0/24"
}
```

Tham chiếu `aws_vpc.main.id` tạo phụ thuộc từ subnet đến VPC. Terraform biết cần tạo VPC trước khi tạo subnet. Trong kết quả plan, các địa chỉ như `aws_vpc.main` và `aws_subnet.app` giúp người đọc nhận diện từng node trong kế hoạch.

Với resource lặp, mỗi instance có địa chỉ riêng. Terraform có thể lập kế hoạch cho một instance cụ thể mà không nhầm với các instance cùng resource type và name. Với module lồng nhau, đường dẫn module cho biết resource thuộc phần triển khai nào. Khi dùng `terraform graph`, các địa chỉ cũng giúp lần theo quan hệ giữa các thành phần trong đồ thị.

Không nên thêm `depends_on` chỉ vì muốn địa chỉ resource xuất hiện theo một thứ tự nhất định trong plan. Thứ tự hiển thị không phải cam kết thứ tự thao tác; Terraform điều phối dựa trên đồ thị phụ thuộc. Hãy dùng tham chiếu thuộc tính khi có quan hệ dữ liệu thực tế và chỉ khai báo `depends_on` cho phụ thuộc ẩn không thể biểu diễn bằng tham chiếu.

## Khi đổi tên hoặc di chuyển địa chỉ resource

Đổi tên resource trong HCL làm thay đổi địa chỉ. Ví dụ:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Nếu đổi thành `resource "aws_instance" "frontend"`, địa chỉ thay đổi từ `aws_instance.web` sang `aws_instance.frontend`. Nếu không khai báo việc di chuyển, Terraform có thể hiểu đây là một resource cũ cần xóa và một resource mới cần tạo.

Với phiên bản Terraform hỗ trợ `moved` block, có thể mô tả việc đổi địa chỉ để Terraform chuyển binding trong state:

```hcl
moved {
  from = aws_instance.web
  to   = aws_instance.frontend
}
```

Với thao tác di chuyển một địa chỉ cụ thể, lệnh `terraform state mv` cũng có thể được dùng:

```bash
terraform state mv 'aws_instance.web[0]' 'aws_instance.frontend[0]'
```

Đổi địa chỉ trong state không trực tiếp đổi ID của tài nguyên trên cloud. Nó thay đổi cách Terraform liên kết đối tượng thực tế với địa chỉ cấu hình. Trước khi di chuyển, cần sao lưu state theo quy trình, kiểm tra đúng workspace/backend và review kế hoạch sau thao tác.

`terraform state rm` có ý nghĩa khác: lệnh này xóa binding khỏi state nhưng không xóa tài nguyên thực tế. Resource đó sẽ không còn được Terraform quản lý qua địa chỉ cũ; nếu cấu hình vẫn còn, plan có thể đề xuất tạo resource mới. Chỉ dùng khi bạn chủ động muốn Terraform ngừng quản lý đối tượng đó và đã hiểu cách tiếp tục quản lý.

Nếu cần đưa một đối tượng hiện có vào state, `terraform import` hoặc `import` block có thể liên kết ID từ nền tảng với một địa chỉ cấu hình. Import không tự viết đầy đủ cấu hình mong muốn; sau khi import, cần hoàn thiện HCL và chạy plan để xác nhận cấu hình khớp với đối tượng thực tế.

## Quy trình đọc và xác minh địa chỉ

Khi cần thao tác với một resource, hãy thực hiện theo trình tự:

1. Tìm khối `resource` hoặc `data` trong HCL và ghi lại loại cùng tên cục bộ.
2. Xác định resource nằm ở root module hay child module; lần theo nhãn các khối `module` từ root đến module chứa nó.
3. Kiểm tra có `count` hoặc `for_each` hay không. Nếu có, xác định chỉ số hoặc khóa của instance cụ thể.
4. Dùng `terraform state list` để đối chiếu địa chỉ trong state hiện tại.
5. Dùng `terraform state show '<address>'` để xem thuộc tính của đối tượng được chọn.
6. Trước khi di chuyển, import hoặc xóa binding, xác nhận workspace/backend và tạo bản sao state theo quy trình vận hành.
7. Chạy `terraform plan` sau thay đổi để xác nhận Terraform hiểu đúng ý định và không đề xuất tạo/xóa ngoài dự kiến.

Ví dụ, khi cần kiểm tra instance `api` nằm trong module `application`, có thể dùng:

```bash
terraform state list
terraform state show 'module.application.aws_instance.service["api"]'
```

Nếu địa chỉ không xuất hiện trong state, đừng suy luận ngay rằng tài nguyên không tồn tại trên cloud. Nó có thể thuộc workspace khác, backend khác, chưa được import, hoặc địa chỉ HCL hiện tại không khớp với binding đã lưu. Hãy xác minh đúng workspace và backend trước khi thực hiện thay đổi state.

## Những nhầm lẫn thường gặp

**Nhầm địa chỉ resource với ID cloud.** `aws_instance.web` là định danh trong Terraform; `i-...` là ID do AWS cấp. Lệnh state dùng địa chỉ Terraform, còn một số lệnh import cần cả địa chỉ Terraform lẫn ID đối tượng từ nền tảng.

**Bỏ qua module path.** Resource nằm trong child module không có địa chỉ chỉ gồm `aws_vpc.main`; phải thêm `module.<name>` và các cấp module lồng nhau.

**Quên chỉ số hoặc khóa instance.** Khi resource dùng `count` hoặc `for_each`, một instance cụ thể có địa chỉ `[0]` hoặc `[...]`. Thiếu khóa có thể khiến lệnh CLI không xác định được instance mong muốn.

**Nhầm resource và data source.** Địa chỉ data source có tiền tố `data.` như `data.aws_ami.ubuntu`; resource thường như `aws_instance.web` không có tiền tố đó.

**Đổi tên resource rồi nghĩ Terraform tự hiểu đó là cùng một đối tượng.** Đổi tên làm đổi địa chỉ. Dùng `moved` block hoặc `terraform state mv` theo quy trình để giữ binding khi mục tiêu là di chuyển địa chỉ.

**Cho rằng `terraform state rm` xóa tài nguyên trên nền tảng.** Lệnh này chỉ bỏ binding trong state. Muốn xóa tài nguyên được quản lý, cần dùng quy trình destroy phù hợp và review plan trước khi áp dụng.

## Kết luận

Địa chỉ resource xác định một đối tượng trong cấu hình và state bằng loại resource, tên cục bộ, đường dẫn module và khóa instance nếu có. Resource đơn lẻ có địa chỉ như `aws_instance.web`; resource lặp có địa chỉ như `aws_instance.web[0]` hoặc `aws_instance.web["api"]`; resource trong child module có tiền tố `module.<name>`; data source có tiền tố `data.`. Phân biệt địa chỉ Terraform với ID cloud, ARN và provider alias giúp đọc plan, kiểm tra state, di chuyển hoặc import tài nguyên đúng cách. Khi thao tác với state, luôn xác minh workspace/backend và review kế hoạch để giữ vòng đời hạ tầng có kiểm soát.
