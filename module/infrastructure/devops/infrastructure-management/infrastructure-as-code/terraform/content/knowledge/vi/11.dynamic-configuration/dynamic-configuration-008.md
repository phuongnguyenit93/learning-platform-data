# Phân biệt dynamic block với resource hoặc module dùng for_each

Terraform có hai cách thường gặp để lặp cấu hình: `dynamic` block tạo nhiều nested block bên trong một resource hoặc data source, còn meta-argument `for_each` tạo nhiều instance độc lập của resource hoặc module. Hai cơ chế đều nhận dữ liệu lặp, nhưng tạo ra cấu trúc khác nhau trong cấu hình, dependency graph, địa chỉ state và cách tham chiếu kết quả.

Khi thiết kế hạ tầng bằng Terraform và HCL, cần chọn cơ chế theo đối tượng muốn nhân bản. Nếu provider yêu cầu một resource chứa nhiều block con như `ingress`, `rule` hoặc `setting`, `dynamic` block có thể sinh các block đó từ collection. Nếu mỗi phần tử cần có vòng đời và địa chỉ Terraform riêng, hãy dùng `for_each` ở resource hoặc module.

## 1. Hai cơ chế giải quyết hai cấp độ lặp khác nhau

`dynamic` block lặp nội dung của một nested block được provider hỗ trợ. Nó không tạo resource Terraform mới và không có địa chỉ instance độc lập trong state. Các block được sinh ra trở thành một phần cấu hình của resource hoặc data source chứa chúng.

Ngược lại, `for_each` đặt trên resource hoặc module tạo một instance riêng cho từng phần tử trong map hoặc set chuỗi. Mỗi instance có khóa định danh ổn định, được quản lý và tham chiếu riêng trong state.

| Tiêu chí | `dynamic` block | `for_each` trên resource/module |
|---|---|---|
| Đối tượng lặp | Nested block trong schema provider | Resource hoặc module instance |
| Kết quả | Nhiều block con trong cùng một đối tượng cha | Nhiều instance Terraform độc lập |
| Địa chỉ state riêng cho từng phần tử | Không | Có, theo key của `for_each` |
| Dữ liệu đầu vào | Collection hoặc cấu trúc có thể lặp | Map hoặc set(string) |
| Cách truy cập phần tử | Iterator, mặc định là tên label của dynamic block | `each.key` và `each.value` |
| Phù hợp khi | Một resource cần nhiều cấu hình con | Mỗi phần tử cần vòng đời riêng |

Không nên chọn `dynamic` chỉ vì muốn giảm số dòng HCL. Trước tiên hãy xác định provider định nghĩa một nested block hay một loại resource riêng, rồi quyết định phần tử cần quản lý độc lập hay chỉ là cấu hình bên trong resource cha.

## 2. Cú pháp và cách hoạt động của dynamic block

Một `dynamic` block có các thành phần chính:

```hcl
dynamic "ingress" {
  for_each = var.ingress_rules
  iterator = rule

  content {
    from_port   = rule.value.from_port
    to_port     = rule.value.to_port
    protocol    = rule.value.protocol
    cidr_blocks = rule.value.cidr_blocks
  }
}
```

- `"ingress"` là loại nested block mà provider cho phép bên trong resource cha.
- `for_each` cung cấp collection để tạo các block lặp.
- `iterator` đặt tên biến iterator; nếu bỏ qua, Terraform dùng tên label `ingress`.
- `content` mô tả nội dung của mỗi block được sinh ra.
- `labels` có thể được dùng khi nested block cần một hoặc nhiều nhãn ngoài tên block.

Mỗi vòng lặp tạo một nested block `ingress`. Iterator có hai thuộc tính: `key` là khóa hoặc vị trí phần tử tùy loại collection, còn `value` là giá trị phần tử. Dùng tên iterator riêng như `rule` giúp biểu thức dễ đọc khi một cấu hình có nhiều dynamic block lồng nhau.

`dynamic` block chỉ có thể sinh loại nested block mà schema của resource hoặc data source hỗ trợ. Nó không thể tạo một argument tùy ý hoặc meta-argument của Terraform như `lifecycle`, `provisioner` hay `depends_on`.

## 3. Ví dụ: sinh nhiều ingress rule trong một security group

Giả sử một security group cần cho phép nhiều dải mạng truy cập. Thay vì viết lặp nhiều block `ingress`, có thể truyền danh sách rule qua input variable.

Khai báo biến đầu vào cho VPC và danh sách rule:

```hcl
variable "vpc_id" {
  type        = string
  description = "VPC ID chứa security group"
}

variable "ingress_rules" {
  description = "Các quy tắc inbound cho ứng dụng"
  type = list(object({
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))
  default = [
    {
      from_port   = 443
      to_port     = 443
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    },
    {
      from_port   = 8443
      to_port     = 8443
      protocol    = "tcp"
      cidr_blocks = ["192.0.2.0/24"]
    }
  ]
}
```

Resource dùng dynamic block:

```hcl
resource "aws_security_group" "app" {
  name        = "application-sg"
  description = "Inbound access for application"
  vpc_id      = var.vpc_id

  dynamic "ingress" {
    for_each = var.ingress_rules
    iterator = rule

    content {
      from_port   = rule.value.from_port
      to_port     = rule.value.to_port
      protocol    = rule.value.protocol
      cidr_blocks = rule.value.cidr_blocks
      description = "Managed by Terraform"
    }
  }
}
```

Với hai phần tử trong `var.ingress_rules`, Terraform tạo hai nested block `ingress` bên trong cùng resource `aws_security_group.app`. State vẫn quản lý một security group với một địa chỉ resource; từng ingress block không trở thành một resource Terraform riêng.

Ví dụ này minh họa cú pháp nested block của AWS provider. Trong dự án thật, cần kiểm tra phiên bản provider và chọn một cách quản lý security group rule nhất quán; không trộn các nested rule inline với resource rule độc lập nếu provider cảnh báo chúng có thể ghi đè hoặc tranh chấp cùng cấu hình.

## 4. Dùng labels và iterator trong dynamic block

Một số nested block yêu cầu label. Thuộc tính `labels` của dynamic block cung cấp danh sách label cho mỗi block được sinh ra. Ví dụ minh họa với một block có một label:

```hcl
dynamic "setting" {
  for_each = var.settings
  iterator = item
  labels   = [item.key]

  content {
    value = item.value
  }
}
```

Đoạn trên chỉ hợp lệ nếu schema của resource cha định nghĩa nested block `setting` với đúng một label và argument `value`. Số lượng label trong danh sách phải khớp yêu cầu schema. `labels` không phải cách đặt tên instance Terraform; nó chỉ cung cấp label cho nested block được tạo.

Nếu không chỉ định `iterator`, tên iterator mặc định trùng với label dynamic block. Khi nhiều block lặp nằm trong cùng một cấu hình, đặt iterator rõ ràng giúp tránh nhầm lẫn:

```hcl
dynamic "origin" {
  for_each = var.origins
  iterator = origin_item

  content {
    domain_name = origin_item.value.domain_name
  }
}
```

## 5. `for_each` trên resource tạo các instance độc lập

Khi mỗi phần tử đại diện cho một tài nguyên có vòng đời riêng, dùng `for_each` trực tiếp trên resource. Ví dụ tạo nhiều bucket từ một map:

```hcl
variable "buckets" {
  type = map(object({
    tags = map(string)
  }))
}

variable "project_name" {
  type        = string
  description = "Tiền tố duy nhất cho tên bucket"
}

resource "aws_s3_bucket" "assets" {
  for_each = var.buckets

  bucket = "${var.project_name}-${each.key}"
  tags   = each.value.tags
}
```

Mỗi key trong `var.buckets` tạo một instance độc lập, chẳng hạn:

```hcl
buckets = {
  logs = {
    tags = {
      Purpose = "logs"
    }
  }
  artifacts = {
    tags = {
      Purpose = "build-artifacts"
    }
  }
}
```

Địa chỉ Terraform tương ứng là `aws_s3_bucket.assets["logs"]` và `aws_s3_bucket.assets["artifacts"]`. Có thể tham chiếu một instance cụ thể bằng key hoặc lặp qua toàn bộ map instance để tạo output.

Mỗi key tạo một bucket với bộ tags riêng. Nếu cần quản lý versioning hoặc các cấu hình phụ trợ khác, có thể tạo resource tương ứng dùng cùng map key để duy trì quan hệ một-một giữa các instance.

## 6. `for_each` trên module

Meta-argument `for_each` cũng có thể đặt trên block `module`. Terraform tạo một module instance cho mỗi phần tử của map hoặc set(string). Cách này phù hợp khi mỗi môi trường, region hoặc nhóm ứng dụng cần cùng một cấu trúc module nhưng có đầu vào riêng.

```hcl
variable "networks" {
  type = map(object({
    cidr_block = string
    region     = string
  }))
}

module "network" {
  for_each = var.networks
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
  region     = each.value.region
}
```

Nếu `var.networks` có key `development` và `production`, Terraform tạo hai module instance với địa chỉ `module.network["development"]` và `module.network["production"]`. Có thể truy cập output của một instance cụ thể bằng cú pháp:

```hcl
output "production_vpc_id" {
  value = module.network["production"].vpc_id
}
```

Module instance không phải một nested block trong resource khác. Nó là một phần của cấu trúc module tree và các resource bên trong mỗi instance được quản lý với địa chỉ có key tương ứng.

## 7. Kiểu collection và khóa của for_each

Với resource và module, `for_each` chấp nhận map hoặc set(string). Map phù hợp khi mỗi instance có nhiều thuộc tính; set(string) phù hợp khi giá trị phần tử cũng chính là định danh instance.

Ví dụ dùng set chuỗi:

```hcl
variable "bucket_names" {
  type    = set(string)
  default = ["logs", "artifacts", "backups"]
}

resource "aws_s3_bucket" "named" {
  for_each = var.bucket_names
  bucket   = "${var.project_name}-${each.key}"
}
```

Với set(string), `each.key` và `each.value` cùng là chuỗi của phần tử hiện tại. Với map, `each.key` là khóa và `each.value` là giá trị được ánh xạ.

Khóa map trở thành một phần địa chỉ Terraform và định danh instance. Vì vậy, nên chọn khóa ổn định theo ý nghĩa nghiệp vụ như `logs`, `monitoring` hoặc `production`, thay vì dùng vị trí hoặc giá trị có thể thay đổi thường xuyên. Khi đổi key, Terraform xem đó là một instance khác; nếu không xử lý địa chỉ, plan có thể đề xuất xóa instance cũ và tạo instance mới.

Không thể dùng `list(object)` trực tiếp làm `for_each` của resource hoặc module. Có thể chuyển thành map với khóa ổn định:

```hcl
variable "network_list" {
  type = list(object({
    name       = string
    cidr_block = string
  }))
}

locals {
  networks_by_name = {
    for network in var.network_list : network.name => network
  }
}

module "network" {
  for_each = local.networks_by_name
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
}
```

Hãy bảo đảm giá trị `network.name` duy nhất; nếu hai phần tử tạo cùng key, biểu thức map sẽ báo lỗi trùng khóa trừ khi có xử lý grouping phù hợp.

## 8. Khác biệt về địa chỉ và state

Sự khác nhau quan trọng nhất giữa hai cơ chế thể hiện trong địa chỉ Terraform:

| Cấu hình | Địa chỉ hoặc cách tham chiếu |
|---|---|
| Resource có dynamic nested blocks | `aws_security_group.app` |
| Resource dùng `for_each` | `aws_s3_bucket.assets["logs"]` |
| Module dùng `for_each` | `module.network["production"]` |

Với dynamic block, các phần tử được xem là một phần cấu hình của resource cha. Provider xử lý toàn bộ nested block khi tạo, đọc hoặc cập nhật đối tượng. Terraform không cung cấp địa chỉ resource độc lập cho từng phần tử dynamic.

Với `for_each`, mỗi key tạo instance riêng trong state. Có thể lập kế hoạch, thay đổi hoặc xóa một instance theo địa chỉ. Đây là lợi thế khi các đối tượng có vòng đời, quyền sở hữu hoặc yêu cầu vận hành khác nhau.

Vì khóa `for_each` là một phần định danh, thay đổi key cần được xem xét cẩn thận. Nếu chỉ đổi cách đặt tên key nhưng vẫn muốn giữ nguyên đối tượng từ góc nhìn Terraform, có thể cần dùng `moved` block hoặc quy trình `terraform state mv` phù hợp để chuyển địa chỉ. Luôn review plan trước khi apply việc đổi địa chỉ.

## 9. Giá trị phải biết trước và các giới hạn của for_each

Đối với resource và module, các key của `for_each` phải xác định được trước khi Terraform thực hiện thao tác từ xa. Terraform cần biết địa chỉ instance để lập kế hoạch. Vì vậy, không thể dùng ID chỉ được provider cấp sau apply làm key của `for_each` trong cùng một lần plan.

Ví dụ không phù hợp:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

resource "aws_subnet" "private" {
  for_each = toset([aws_vpc.main.id])

  vpc_id     = each.key
  cidr_block = "10.30.1.0/24"
}
```

Nếu VPC mới chưa được tạo, `aws_vpc.main.id` chưa biết tại thời điểm plan. Terraform không thể xác định địa chỉ instance của subnet nên báo lỗi vì key `for_each` chưa biết.

Hãy dùng các key tĩnh hoặc biết trước, còn giá trị chưa biết có thể được đặt trong value của map:

```hcl
locals {
  subnet_specs = {
    private_a = {
      vpc_id     = aws_vpc.main.id
      cidr_block = "10.30.1.0/24"
    }
    private_b = {
      vpc_id     = aws_vpc.main.id
      cidr_block = "10.30.2.0/24"
    }
  }
}

resource "aws_subnet" "private" {
  for_each = local.subnet_specs

  vpc_id     = each.value.vpc_id
  cidr_block = each.value.cidr_block
}
```

Trong ví dụ, các key `private_a` và `private_b` đã biết trước. `vpc_id` có thể unknown trong plan vì chỉ là value được truyền vào resource, không quyết định địa chỉ instance.

Ngoài ra, biểu thức `for_each` không được mang nhãn `sensitive`, vì Terraform phải hiển thị key trong địa chỉ và thông báo plan. Không dùng bí mật làm key; nếu dữ liệu đầu vào chứa secret, hãy tách tập key không nhạy cảm khỏi phần giá trị nhạy cảm và chỉ tra cứu secret bên trong cấu hình cần dùng. Cũng không dùng collection ephemeral làm nguồn định danh instance lâu dài. Hãy giữ định danh ổn định và biết được trước khi apply.

## 10. Khi nào nên chọn dynamic block?

Dùng dynamic block khi provider yêu cầu nhiều nested block cùng loại bên trong một resource hoặc data source và số lượng block phụ thuộc dữ liệu đầu vào.

Các trường hợp phù hợp:

- Nhiều ingress hoặc egress rule được provider định nghĩa bên trong một resource.
- Nhiều cấu hình listener, route, condition hoặc setting là nested block của resource cha.
- Một module cần nhận collection để tạo cấu hình con có cấu trúc lặp.

Không nên dùng dynamic block nếu mỗi phần tử thực chất là một resource độc lập mà provider đã cung cấp resource type riêng. Khi đó, resource-level `for_each` thường giúp mỗi phần tử có state address, lifecycle và plan riêng rõ ràng hơn.

Nếu số nested block ít và cố định, viết block tường minh có thể dễ đọc hơn dynamic block. Dynamic block hữu ích khi collection có độ dài thay đổi hoặc cấu hình cần tái sử dụng qua nhiều môi trường.

## 11. Khi nào nên chọn for_each trên resource hoặc module?

Dùng `for_each` khi từng phần tử cần được Terraform theo dõi như một instance riêng. Ví dụ:

- Tạo một bucket cho mỗi mục đích lưu trữ.
- Tạo nhiều VPC, subnet hoặc security group theo map cấu hình.
- Gọi cùng một module cho nhiều môi trường hoặc nhóm dịch vụ.
- Quản lý nhiều tài khoản hoặc project với cấu hình riêng.

`for_each` đặc biệt hữu ích khi map có khóa nghiệp vụ ổn định. Khi thêm hoặc xóa một key, Terraform có thể xác định instance nào được thêm hoặc bỏ mà không làm thay đổi địa chỉ các phần tử còn lại.

Nếu chỉ cần số lượng instance giống nhau và không cần key riêng có ý nghĩa, `count` có thể là lựa chọn đơn giản. Tuy nhiên, `count` định danh instance bằng chỉ số; xóa một phần tử ở giữa list có thể làm dịch chuyển index của những phần tử sau. Với tập đối tượng có danh tính riêng, `for_each` thường dễ kiểm soát hơn.

## 12. Không thể dùng dynamic block để sinh resource hoặc meta-argument

Một lỗi thiết kế thường gặp là cố tạo resource bằng dynamic block:

```hcl
# Không hợp lệ: dynamic block không tạo resource Terraform.
dynamic "resource" {
  for_each = var.instances
  content {
    # Nội dung resource không được tạo theo cách này.
  }
}
```

Terraform chỉ cho dynamic block sinh nested block được schema của block cha hỗ trợ. Để tạo nhiều resource, đặt `for_each` trực tiếp trên resource:

```hcl
variable "instances" {
  type = map(object({
    ami_id        = string
    instance_type = string
    tags          = map(string)
  }))
}

resource "aws_instance" "app" {
  for_each = var.instances

  ami           = each.value.ami_id
  instance_type = each.value.instance_type
  tags          = each.value.tags
}
```

Tương tự, dynamic block không thể sinh `lifecycle`, `provisioner`, `depends_on` hoặc `provider` meta-argument. Terraform cần xử lý các meta-argument này ở giai đoạn xây dựng graph, trước khi có thể đánh giá nội dung dynamic block. Nếu cần điều khiển lifecycle hoặc dependency theo instance, hãy dùng resource/module instance riêng với `for_each` và cấu hình meta-argument tĩnh phù hợp.

## 13. Lỗi thường gặp và cách xử lý

| Lỗi hoặc tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `Unsupported block type` | Dynamic block sinh loại nested block không có trong schema resource | Kiểm tra đúng tên block và tài liệu provider |
| `Unsupported argument` trong content | Gán argument không tồn tại trong nested block | Đối chiếu schema và sửa tên hoặc cấu trúc argument |
| `for_each` resource/module không chấp nhận list | Truyền list hoặc object thay vì map/set(string) | Chuyển thành map có key ổn định hoặc set(string) |
| Invalid for_each argument | Key hoặc phần tử định danh chưa biết trong plan | Dùng key tĩnh đã biết trước, giữ giá trị unknown trong map value |
| Duplicate object key | Nhiều phần tử được chuyển thành map với cùng key | Bảo đảm key duy nhất hoặc xử lý grouping có chủ đích |
| Nhiều instance bị destroy/create sau khi đổi key | Key là một phần địa chỉ state | Review địa chỉ mới và dùng `moved` block hoặc state move khi phù hợp |
| Dynamic block khó đọc | Logic lặp lồng nhau hoặc iterator trùng tên | Dùng iterator có tên rõ, tạo local đã chuẩn hóa và giữ content ngắn |
| Muốn cấu hình lifecycle theo từng dynamic element | Dynamic block không tạo resource instance và không sinh meta-argument | Chuyển sang resource/module `for_each` hoặc thiết kế module riêng |

## 14. Quy trình lựa chọn và kiểm tra

Khi cần lặp cấu hình, hãy làm theo trình tự:

1. Xem tài liệu provider để xác định phần tử cần lặp là nested block hay resource type riêng.
2. Nếu là nested block trong cùng một resource, cân nhắc dynamic block; xác định iterator, content và labels nếu schema yêu cầu.
3. Nếu mỗi phần tử cần vòng đời riêng, dùng `for_each` trên resource hoặc module.
4. Với `for_each`, chọn map hoặc set(string), thiết kế key ổn định và bảo đảm key biết trước plan.
5. Kiểm tra các giá trị `sensitive`, unknown hoặc ephemeral không bị dùng làm key định danh.
6. Chạy `terraform fmt` và `terraform validate` để kiểm tra HCL.
7. Chạy `terraform plan`, xem địa chỉ instance, nested block và hành động tạo/xóa/cập nhật.
8. Nếu đổi key, review kỹ việc thay đổi địa chỉ state trước khi apply.

Dynamic block và `for_each` đều giúp giảm lặp trong HCL, nhưng tác động tới Terraform khác nhau. Dynamic block sinh nested configuration nằm trong resource cha; `for_each` sinh resource hoặc module instance có địa chỉ và vòng đời riêng. Chọn đúng cấp độ lặp giúp state rõ ràng, plan dễ dự đoán và việc thay đổi từng thành phần được kiểm soát tốt hơn.
