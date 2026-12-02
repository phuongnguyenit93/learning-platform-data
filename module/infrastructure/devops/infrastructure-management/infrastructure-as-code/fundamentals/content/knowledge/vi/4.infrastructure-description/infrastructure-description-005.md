# Diễn giải biểu thức, nội suy và tham chiếu giữa các giá trị

Khi mô tả hạ tầng bằng Infrastructure as Code (IaC), cấu hình thường chứa nhiều giá trị có quan hệ với nhau. Tên tài nguyên có thể được tạo từ tên dự án và môi trường; máy chủ cần nhận ID của mạng đã tạo; đầu ra của một module có thể được module khác sử dụng; số lượng bản sao có thể thay đổi theo môi trường. Nếu nhập từng giá trị cố định, cấu hình nhanh chóng bị lặp lại và khó thay đổi đồng bộ.

Ngôn ngữ cấu hình của Terraform giải quyết việc này bằng **biểu thức (expression)**, **nội suy chuỗi (interpolation)** và **tham chiếu (reference)**. Biểu thức tính ra một giá trị; nội suy đưa giá trị vào chuỗi văn bản; tham chiếu lấy giá trị từ biến, local, tài nguyên, nguồn dữ liệu, module hoặc đối tượng khác. Những tham chiếu này còn giúp Terraform hiểu quan hệ phụ thuộc giữa các thành phần hạ tầng.

Bài viết dùng HCL của Terraform làm ví dụ cụ thể. Ý tưởng về biểu thức và tham chiếu cũng xuất hiện trong nhiều công cụ IaC khác, nhưng cú pháp và thời điểm đánh giá phụ thuộc vào từng ngôn ngữ, vì vậy không nên sao chép cú pháp HCL sang công cụ khác mà không kiểm tra tài liệu tương ứng.

## Biểu thức là gì?

Biểu thức là một phần cấu hình mà Terraform có thể đánh giá để tạo ra một giá trị. Giá trị đó có thể là chuỗi, số, boolean, danh sách, tập hợp, map, object hoặc `null`. Một biểu thức đơn giản có thể là một giá trị cố định; biểu thức phức tạp có thể kết hợp biến, phép toán, hàm và tham chiếu.

```hcl
"ap-southeast-1"                 # Chuỗi cố định
3                                # Số
var.environment == "prod"        # Biểu thức boolean
var.instance_count * 2           # Biểu thức số học
["web", "worker", "scheduler"]  # Danh sách
```

Trong một thuộc tính HCL, biểu thức thường được viết trực tiếp:

```hcl
variable "instance_count" {
  type    = number
  default = 2
}

resource "example_instance_group" "web" {
  instance_count = var.instance_count * 2
}
```

Ví dụ trên dùng tên resource minh họa để tập trung vào cú pháp ngôn ngữ; loại tài nguyên và tên thuộc tính thực tế phải được thay bằng loại mà provider đang sử dụng. Terraform đọc `var.instance_count`, nhân giá trị với `2`, rồi cung cấp kết quả cho thuộc tính `instance_count`.

Biểu thức giúp cấu hình phản ánh quy tắc thay vì chỉ lưu kết quả của quy tắc. Khi biến đầu vào thay đổi, các thuộc tính phụ thuộc vào biến được tính lại trong lần lập kế hoạch tiếp theo.

## Tham chiếu đến các giá trị

Tham chiếu là cách truy cập một giá trị được khai báo hoặc được tạo ở nơi khác trong cấu hình. Cú pháp tham chiếu thường có dạng `đối_tượng.thành_phần`; một số loại tham chiếu có thêm chỉ số hoặc khóa.

### Tham chiếu biến đầu vào

Biến đầu vào (`variable`) cung cấp giá trị từ bên ngoài module. Cấu hình khai báo tên, kiểu dữ liệu, mô tả và có thể có giá trị mặc định. Bên gọi module hoặc người chạy Terraform có thể truyền giá trị phù hợp.

```hcl
variable "project_name" {
  description = "Tên ngắn của dự án"
  type        = string
}

variable "environment" {
  description = "Môi trường triển khai"
  type        = string
  default     = "dev"
}

resource "example_service" "api" {
  name        = "${var.project_name}-${var.environment}-api"
  environment = var.environment
}
```

`var.project_name` và `var.environment` là hai tham chiếu đến biến đầu vào. Kiểu dữ liệu giúp Terraform phát hiện nhiều lỗi truyền giá trị không phù hợp trước khi thay đổi hạ tầng.

Không nên đặt bí mật trực tiếp trong giá trị mặc định hoặc mã nguồn. Có thể đánh dấu biến là `sensitive = true` để hạn chế hiển thị giá trị trong một số đầu ra của Terraform, đồng thời cấp bí mật từ nguồn phù hợp như biến môi trường được bảo vệ hoặc hệ thống quản lý bí mật. Việc đánh dấu `sensitive` không tự mã hóa state và không thay thế kiểm soát quyền truy cập backend state.

### Tham chiếu local value

Local value (`locals`) đặt tên cho một biểu thức dùng lại trong module. Nó hữu ích khi một quy tắc hoặc phép tính được dùng ở nhiều nơi.

```hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

locals {
  name_prefix = "${var.project_name}-${var.environment}"
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
```

Sau khi khai báo, cấu hình có thể dùng `local.name_prefix` hoặc `local.common_tags`:

```hcl
resource "example_service" "api" {
  name = "${local.name_prefix}-api"
  tags = local.common_tags
}

resource "example_service" "worker" {
  name = "${local.name_prefix}-worker"
  tags = local.common_tags
}
```

Local value giúp tập trung quy tắc đặt tên và metadata. Nó không phải biến có thể được truyền trực tiếp từ bên ngoài module; nếu cần tùy chỉnh từ bên gọi, hãy khai báo biến đầu vào rồi dùng local để tính giá trị dẫn xuất.

### Tham chiếu tài nguyên

Một tài nguyên được khai báo bằng loại tài nguyên và tên cục bộ. Cấu hình khác có thể tham chiếu đến thuộc tính của nó theo dạng `resource_type.resource_name.attribute`.

```hcl
resource "aws_s3_bucket" "assets" {
  bucket = "${var.project_name}-${var.environment}-assets"
}

resource "aws_s3_bucket_versioning" "assets" {
  bucket = aws_s3_bucket.assets.id

  versioning_configuration {
    status = "Enabled"
  }
}
```

`aws_s3_bucket.assets.id` lấy ID của bucket do tài nguyên `aws_s3_bucket.assets` tạo ra. Terraform nhận ra tài nguyên versioning cần bucket đó và xây dựng quan hệ phụ thuộc: bucket phải sẵn sàng trước khi cấu hình versioning được áp dụng.

Tham chiếu tài nguyên có thể truy cập nhiều thuộc tính khác nhau, chẳng hạn ID, ARN, địa chỉ IP hoặc hostname. Thuộc tính cụ thể do provider định nghĩa. Cần tham chiếu đúng thuộc tính theo tài liệu provider, không giả định mọi loại tài nguyên đều có cùng bộ thuộc tính.

### Tham chiếu nguồn dữ liệu

Data source (`data`) đọc thông tin về tài nguyên hoặc dữ liệu đã tồn tại mà cấu hình hiện tại không trực tiếp tạo ra. Nó có thể lấy thông tin tài khoản, vùng, mạng có sẵn, image hoặc một tài nguyên được quản lý ở nơi khác.

```hcl
data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  deployment_label = "${data.aws_caller_identity.current.account_id}-${data.aws_region.current.name}"
}
```

Tham chiếu `data.aws_caller_identity.current.account_id` và `data.aws_region.current.name` sử dụng kết quả do data source cung cấp. Data source không đồng nghĩa với việc Terraform sở hữu vòng đời của tài nguyên được truy vấn. Nếu cần thay đổi tài nguyên đó, phải có khai báo quản lý phù hợp và quyền cần thiết.

### Tham chiếu module và output

Module con có thể công bố giá trị thông qua `output`. Module gọi truy cập giá trị đó theo dạng `module.<tên_module>.<tên_output>`.

Ví dụ module mạng công bố ID của mạng:

```hcl
# Trong module mạng
output "network_id" {
  description = "ID của mạng được tạo"
  value       = aws_vpc.main.id
}
```

Module gọi sử dụng output:

```hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
}

module "application" {
  source     = "./modules/application"
  network_id = module.network.network_id
}
```

Tham chiếu `module.network.network_id` vừa truyền dữ liệu sang module ứng dụng, vừa thể hiện rằng module ứng dụng cần kết quả từ module mạng. Interface output nên công bố những giá trị cần thiết cho bên gọi, tránh để module khác phụ thuộc vào cấu trúc nội bộ của module.

### Tham chiếu phần tử trong tập hợp

Khi tài nguyên được tạo bằng `count` hoặc `for_each`, tham chiếu cần xác định đúng phần tử.

Với `count`, Terraform tạo các thể hiện có chỉ số bắt đầu từ `0`:

```hcl
resource "example_instance" "web" {
  count = var.web_instance_count
  name  = "web-${count.index}"
}

output "web_instance_ids" {
  value = example_instance.web[*].id
}
```

Với `for_each`, mỗi thể hiện được nhận diện bằng khóa:

```hcl
variable "subnet_cidrs" {
  type = map(string)
  default = {
    public_a  = "10.10.1.0/24"
    private_a = "10.10.2.0/24"
  }
}

resource "example_subnet" "this" {
  for_each   = var.subnet_cidrs
  name       = each.key
  cidr_block = each.value
}

output "private_subnet_id" {
  value = example_subnet.this["private_a"].id
}
```

`example_subnet.this["private_a"].id` truy cập đúng subnet có khóa `private_a`. Cần chọn khóa ổn định và duy nhất; đổi khóa `for_each` có thể khiến Terraform xem thể hiện cũ và mới là hai địa chỉ quản lý khác nhau nếu không có thao tác chuyển địa chỉ phù hợp.

## Nội suy chuỗi

Nội suy chuỗi cho phép chèn giá trị của biểu thức vào một chuỗi. Trong HCL, biểu thức nội suy được đặt trong `${ ... }` khi nằm bên trong chuỗi được đặt trong dấu nháy kép.

```hcl
variable "project" {
  type    = string
  default = "inventory"
}

variable "environment" {
  type    = string
  default = "staging"
}

locals {
  service_name = "${var.project}-${var.environment}-api"
}
```

Nếu hai biến có giá trị như ví dụ, `local.service_name` được đánh giá thành `inventory-staging-api`.

Khi chuỗi chỉ chứa một tham chiếu hoặc một biểu thức, có thể dùng trực tiếp biểu thức mà không cần tạo chuỗi nội suy:

```hcl
resource "example_service" "api" {
  name        = local.service_name
  environment = var.environment
}
```

Điều này giúp thể hiện đúng kiểu dữ liệu. Ví dụ `instance_count = var.instance_count` giữ nguyên giá trị số; nếu viết thành `"${var.instance_count}"`, kết quả là chuỗi. Không nên biến số, boolean hoặc object thành chuỗi nếu thuộc tính đích yêu cầu kiểu dữ liệu gốc.

### Nội suy trong template nhiều dòng

Terraform hỗ trợ template directive để điều khiển nội dung chuỗi. `%{ if ... }` và `%{ for ... }` cho phép tạo nội dung có điều kiện hoặc lặp qua một tập hợp.

```hcl
variable "enable_metrics" {
  type    = bool
  default = true
}

variable "allowed_cidrs" {
  type    = list(string)
  default = ["10.0.0.0/8", "192.168.0.0/16"]
}

locals {
  agent_config = <<-EOT
    [agent]
    %{ if var.enable_metrics ~}
    metrics = true
    %{ else ~}
    metrics = false
    %{ endif ~}

    [network]
    %{ for cidr in var.allowed_cidrs ~}
    allow = "${cidr}"
    %{ endfor ~}
  EOT
}
```

Các ký hiệu `~` ở hai phía directive giúp loại bỏ khoảng trắng hoặc dòng thừa gần ranh giới template. Template hữu ích khi cần sinh nội dung văn bản như cấu hình agent hoặc script khởi tạo. Tuy nhiên, nếu cần sinh JSON hoặc YAML có cấu trúc, nên ưu tiên hàm `jsonencode` hoặc `yamlencode` để tránh lỗi dấu nháy, ký tự đặc biệt và thụt lề.

### Ký tự nội suy theo nghĩa đen

Nếu nội dung đầu ra cần chứa nguyên văn `${` hoặc `%{` mà không muốn Terraform diễn giải chúng như template, có thể escape bằng `$${` và `%%{` tương ứng.

```hcl
locals {
  shell_example = "echo \"$${HOME}\""
}
```

Trong chuỗi kết quả, `$${HOME}` trở thành `${HOME}`. Điều này hữu ích khi tạo script mà shell sẽ xử lý biến môi trường ở thời điểm chạy. Cần phân biệt giai đoạn Terraform tạo chuỗi với giai đoạn shell hoặc ứng dụng diễn giải chuỗi đó.

## Kết hợp biểu thức, toán tử và hàm

Biểu thức có thể kết hợp các phép toán và hàm để chuyển đổi, lựa chọn hoặc kiểm tra dữ liệu.

### Biểu thức điều kiện

Biểu thức điều kiện có dạng `điều_kiện ? giá_trị_nếu_đúng : giá_trị_nếu_sai`.

```hcl
variable "environment" {
  type = string
}

locals {
  instance_count = var.environment == "prod" ? 3 : 1
  enable_backup  = var.environment == "prod" ? true : false
}
```

Kết quả của hai nhánh cần có kiểu tương thích để Terraform xác định được kiểu của toàn biểu thức. Điều kiện thường dùng để chọn cấu hình theo môi trường, nhưng không nên lạm dụng các biểu thức lồng nhau quá sâu. Khi quy tắc phức tạp, hãy tách thành nhiều local có tên rõ ràng.

### Phép toán số học, so sánh và logic

HCL hỗ trợ các toán tử như `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `>`, `>=`, `<`, `<=`, `&&`, `||` và `!`.

```hcl
locals {
  total_nodes      = var.web_nodes + var.worker_nodes
  needs_large_pool = local.total_nodes >= 5
  enable_public_ip = var.environment != "prod" && var.allow_public_access
}
```

Biểu thức logic nên phản ánh chính sách có thể giải thích được. Ví dụ, việc bật IP công cộng cần được quyết định bởi yêu cầu triển khai và chính sách bảo mật, không nên chỉ dựa vào một điều kiện thuận tiện mà không rà soát tác động.

### Hàm xử lý chuỗi và tập hợp

Hàm giúp chuẩn hóa tên, tra cứu giá trị và biến đổi tập hợp. Một số ví dụ thường gặp:

```hcl
locals {
  normalized_name = lower(replace(var.project_name, "_", "-"))
  first_subnet    = element(var.subnet_ids, 0)
  unique_zones    = toset(var.availability_zones)
  zone_count      = length(local.unique_zones)
}
```

Các hàm có quy tắc kiểu và điều kiện đầu vào riêng. Chẳng hạn `element` cần danh sách không rỗng; `toset` loại bỏ phần tử trùng lặp và không giữ thứ tự như list. Nên kiểm tra kiểu dữ liệu và trường hợp biên trước khi sử dụng.

### Biểu thức `for`

Biểu thức `for` biến đổi list, tuple, set hoặc map thành một tập hợp mới. Nó phù hợp khi cần tạo map metadata, lọc phần tử hoặc chuyển đổi dữ liệu đầu vào.

```hcl
variable "services" {
  type = map(object({
    port    = number
    enabled = bool
  }))
}

locals {
  enabled_service_ports = {
    for name, service in var.services : name => service.port
    if service.enabled
  }
}
```

`enabled_service_ports` chỉ chứa các dịch vụ có `enabled = true`, với tên dịch vụ làm khóa và cổng làm giá trị. Cú pháp `for` giúp xử lý dữ liệu theo quy tắc thống nhất thay vì sao chép từng phần tử.

### `lookup`, `try` và `coalesce`

Một số hàm thường dùng để xử lý giá trị tùy chọn:

```hcl
locals {
  service_tier = lookup(var.service_tiers, var.environment, "standard")
  display_name = coalesce(var.display_name, var.project_name)
  safe_zone = try(var.network_settings.zone, "default-zone")
}
```

- `lookup(map, key, default)` trả về giá trị theo khóa hoặc giá trị mặc định nếu khóa không tồn tại.
- `coalesce(...)` trả về đối số đầu tiên không phải `null` hoặc chuỗi rỗng.
- `try(...)` trả về biểu thức đầu tiên không phát sinh lỗi khi đánh giá.

Các hàm này cần được sử dụng có chủ đích. `try` có thể che khuất lỗi cấu trúc nếu được dùng để thay mọi lỗi bằng một giá trị mặc định chung. Hãy dùng nó cho các trường hợp dữ liệu tùy chọn đã được dự kiến, đồng thời kiểm tra đầu vào để lỗi cấu hình quan trọng vẫn được phát hiện.

## Giá trị `null`, kiểu dữ liệu và giá trị chưa biết

`null` biểu thị việc không cung cấp giá trị. Trong nhiều thuộc tính tài nguyên, Terraform xem `null` tương tự như bỏ qua thuộc tính để provider áp dụng giá trị mặc định hoặc hành vi tương ứng. Hành vi cuối cùng vẫn phụ thuộc schema của provider và thuộc tính đó.

```hcl
variable "custom_description" {
  type    = string
  default = null
}

resource "example_service" "api" {
  name        = local.service_name
  description = var.custom_description
}
```

Nếu người dùng không truyền `custom_description`, thuộc tính có thể được xem như không khai báo. Điều này khác với chuỗi rỗng `""`, vốn là một giá trị chuỗi có mặt và có thể mang ý nghĩa riêng.

Terraform cũng có thể gặp giá trị chưa biết tại thời điểm lập kế hoạch (thường hiển thị là `(known after apply)`). Ví dụ, ID của một mạng mới tạo chưa tồn tại trước khi áp dụng. Biểu thức tham chiếu ID đó vẫn hợp lệ; Terraform biết giá trị sẽ đến từ tài nguyên nào và có thể hoãn việc đánh giá đến giai đoạn phù hợp.

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.private_subnet_cidr
}
```

Trong ví dụ, `aws_vpc.main.id` có thể chưa biết khi chạy `plan`, nhưng tham chiếu này vẫn xác định được quan hệ phụ thuộc. Giá trị chưa biết không giống `null`: `null` là giá trị có chủ đích, còn giá trị chưa biết sẽ được xác định sau khi có kết quả từ tài nguyên hoặc dữ liệu phụ thuộc.

## Tham chiếu tạo đồ thị phụ thuộc

Terraform xây dựng đồ thị phụ thuộc từ các tham chiếu giữa tài nguyên và các thành phần cấu hình. Khi tài nguyên B sử dụng thuộc tính của tài nguyên A, Terraform hiểu rằng A cần được xử lý trước B trong quá trình tạo. Khi hủy, thứ tự thường được đảo ngược để bảo vệ quan hệ phụ thuộc.

```hcl
resource "aws_security_group" "web" {
  name   = "${var.project_name}-web"
  vpc_id = aws_vpc.main.id
}

resource "aws_instance" "web" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.web.id]
}
```

Từ các tham chiếu `aws_vpc.main.id`, `aws_subnet.public.id` và `aws_security_group.web.id`, Terraform suy ra các quan hệ cần thiết. Người viết cấu hình không phải tự sắp xếp một danh sách lệnh tạo tài nguyên theo thứ tự cố định.

### Phụ thuộc ngầm và `depends_on`

Phụ thuộc ngầm được tạo khi một biểu thức tham chiếu trực tiếp giá trị của thành phần khác. Trong một số trường hợp, có quan hệ vận hành nhưng không có thuộc tính nào cần tham chiếu. Ví dụ, một dịch vụ cần chính sách IAM được gắn hoàn tất trước khi dịch vụ được gọi, nhưng cấu hình dịch vụ không sử dụng trực tiếp thuộc tính của chính sách.

Khi đó có thể khai báo phụ thuộc tường minh bằng `depends_on`:

```hcl
resource "example_service" "api" {
  name = local.service_name

  depends_on = [
    example_iam_policy_attachment.api_access
  ]
}
```

Chỉ dùng `depends_on` khi có quan hệ thật mà Terraform không thể suy ra từ tham chiếu dữ liệu. Thêm phụ thuộc quá rộng có thể làm giảm khả năng lập kế hoạch song song và khiến đồ thị khó hiểu. Tham chiếu trực tiếp thường diễn đạt được cả dữ liệu cần dùng lẫn quan hệ phụ thuộc, nên nên được ưu tiên khi phù hợp.

### Tránh tham chiếu vòng

Tham chiếu vòng xảy ra khi A cần B trước khi hoàn tất, trong khi B lại cần A. Ví dụ, hai tài nguyên cùng yêu cầu thuộc tính được tạo từ tài nguyên còn lại có thể tạo thành chu trình trong đồ thị phụ thuộc. Terraform không thể tìm ra thứ tự hợp lệ để áp dụng chu trình đó.

Khi gặp lỗi chu trình, hãy xem lại mô hình dữ liệu và ranh giới tài nguyên. Có thể cần tách một giá trị dùng chung thành biến hoặc local, tạo một tài nguyên nền tảng độc lập, hoặc chia quá trình triển khai thành các bước có giao diện rõ ràng. Không nên cố xử lý bằng cách thêm nhiều `depends_on`, vì điều đó không loại bỏ nguyên nhân của chu trình.

## Thực hành viết biểu thức dễ đọc và an toàn

Biểu thức là một phần của hợp đồng cấu hình. Cách viết rõ ràng giúp người khác hiểu giá trị đến từ đâu, quy tắc nào tạo ra nó và thay đổi đầu vào sẽ ảnh hưởng đến tài nguyên nào.

### Đặt tên có ý nghĩa và gom quy tắc dùng chung

Ưu tiên `local.name_prefix`, `local.private_subnet_ids` hoặc `local.enable_backup` thay cho các tên quá chung như `local.value1`. Khi một biểu thức dài được sử dụng nhiều lần, hãy tách nó thành local có tên mô tả mục đích. Tránh tạo local chỉ để đổi tên một tham chiếu đơn giản nếu điều đó không làm cấu hình dễ hiểu hơn.

### Giữ đúng kiểu dữ liệu

Không nội suy mọi giá trị thành chuỗi. Thuộc tính số nên nhận số; thuộc tính boolean nên nhận `true` hoặc `false`; list và map nên được truyền dưới dạng collection. Việc giữ đúng kiểu giúp Terraform kiểm tra cấu hình sớm và giảm chuyển đổi không cần thiết.

### Kiểm tra đầu vào và điều kiện biên

Biến đầu vào nên khai báo `type`, `description` và validation khi có quy tắc rõ ràng. Ví dụ:

```hcl
variable "environment" {
  type        = string
  description = "Môi trường triển khai"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}
```

Validation ngăn giá trị ngoài danh sách hợp lệ đi sâu vào các biểu thức và tên tài nguyên. Các kiểm tra phức tạp hơn có thể dùng validation, precondition hoặc postcondition tùy nơi cần bảo đảm điều kiện.

### Không để biểu thức che giấu bí mật

Không ghép token, mật khẩu hoặc khóa truy cập vào tên tài nguyên, tag, log hay chuỗi template. `sensitive = true` giúp hạn chế hiển thị trong đầu ra, nhưng dữ liệu nhạy cảm vẫn có thể được lưu trong state tùy thuộc cách provider và Terraform xử lý. Hãy cấp bí mật từ secret manager, hạn chế quyền đọc state và tránh in giá trị bí mật trong output hoặc thông báo lỗi.

### Ưu tiên cấu trúc dữ liệu cho nội dung có cấu trúc

Khi cần sinh JSON, dùng `jsonencode` với object hoặc map thay vì ghép chuỗi thủ công:

```hcl
locals {
  application_settings = {
    environment = var.environment
    log_level   = var.environment == "prod" ? "warn" : "debug"
    features = {
      metrics = true
      tracing = var.enable_tracing
    }
  }

  application_settings_json = jsonencode(local.application_settings)
}
```

Terraform xử lý việc escape chuỗi và biểu diễn kiểu JSON. Cách này dễ bảo trì hơn khi cấu trúc có nhiều trường hoặc giá trị chứa ký tự đặc biệt.

### Kiểm tra biểu thức trong quy trình làm việc

Trước khi áp dụng thay đổi, nên chạy các bước kiểm tra phù hợp với dự án, chẳng hạn:

```bash
terraform fmt -check -recursive
terraform validate
terraform plan
```

`fmt` kiểm tra định dạng; `validate` kiểm tra cấu trúc và tính hợp lệ của cấu hình trong ngữ cảnh provider/module đã khởi tạo; `plan` cho thấy Terraform dự kiến tạo, cập nhật hoặc hủy tài nguyên nào. Kế hoạch cần được xem xét để xác nhận tham chiếu, giá trị dẫn xuất và phạm vi thay đổi đúng với ý định. Không nên xem việc lệnh chạy thành công là bằng chứng duy nhất rằng cấu hình đáp ứng yêu cầu vận hành hoặc bảo mật.

## Ví dụ tổng hợp

Ví dụ sau kết hợp biến, local, nội suy, điều kiện, tham chiếu tài nguyên và output trong một cấu hình nhỏ:

```hcl
variable "project_name" {
  type    = string
  default = "catalog"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

locals {
  name_prefix = "${var.project_name}-${var.environment}"
  web_count   = var.environment == "prod" ? 3 : 1

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"

  tags = merge(local.common_tags, {
    Name = "${local.name_prefix}-vpc"
  })
}

resource "aws_subnet" "web" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.20.1.0/24"
  availability_zone = "ap-southeast-1a"

  tags = merge(local.common_tags, {
    Name = "${local.name_prefix}-web-subnet"
  })
}

output "vpc_id" {
  description = "ID của VPC được tạo"
  value       = aws_vpc.main.id
}

output "subnet_id" {
  description = "ID subnet dành cho web"
  value       = aws_subnet.web.id
}
```

Trong ví dụ, `local.name_prefix` tạo tiền tố tên thống nhất; biểu thức điều kiện chọn số lượng máy theo môi trường; `merge` kết hợp tag chung với tên riêng của từng tài nguyên; `aws_vpc.main.id` được truyền vào subnet và tạo quan hệ phụ thuộc; output công bố ID để bên gọi hoặc bước tiếp theo sử dụng. Resource `aws_vpc` và `aws_subnet` là ví dụ của AWS provider, nên CIDR, vùng, loại tài nguyên và các ràng buộc triển khai phải được điều chỉnh theo kiến trúc thực tế.

Khi thay `environment` từ `dev` sang `prod`, các biểu thức liên quan được đánh giá lại: tên tài nguyên thay đổi theo tiền tố và `web_count` chuyển sang giá trị dành cho sản xuất. Terraform sẽ so sánh cấu hình mới với state và hạ tầng thực tế để tạo kế hoạch thay đổi. Người vận hành cần kiểm tra kế hoạch vì đổi tên hoặc một số thuộc tính có thể dẫn đến thay thế tài nguyên, ảnh hưởng dữ liệu hoặc gây gián đoạn.

## Tóm tắt cách đọc một biểu thức IaC

Khi gặp một thuộc tính có biểu thức, hãy lần theo ba câu hỏi:

1. **Giá trị đầu vào đến từ đâu?** Đó là biến, local, data source, tài nguyên, output của module hay một giá trị cố định?
2. **Giá trị được biến đổi như thế nào?** Có nội suy chuỗi, phép toán, điều kiện, hàm hoặc biểu thức `for` nào tham gia không?
3. **Tham chiếu tạo ra ảnh hưởng gì?** Nó chỉ cung cấp dữ liệu, tạo quan hệ phụ thuộc, hay mở rộng phạm vi thay đổi sang một tài nguyên khác?

Khi hiểu được nguồn dữ liệu, cách tính và quan hệ phụ thuộc, người viết có thể dự đoán tốt hơn kết quả của cấu hình. Đây là nền tảng để tổ chức mã IaC có thể tái sử dụng, rà soát kế hoạch thay đổi chính xác và tích hợp kiểm tra vào CI/CD an toàn.
