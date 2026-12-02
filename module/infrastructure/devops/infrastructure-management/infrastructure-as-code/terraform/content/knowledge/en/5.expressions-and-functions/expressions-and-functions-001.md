# Tham chiếu thuộc tính và kết hợp biểu thức trong cấu hình

Terraform HCL cho phép một cấu hình lấy dữ liệu từ biến đầu vào, local value, resource, data source và module, sau đó kết hợp chúng thành giá trị cấu hình mới. Những tham chiếu và biểu thức này giúp các thành phần hạ tầng liên kết với nhau, giảm việc lặp lại giá trị và để Terraform tự xác định thứ tự phụ thuộc.

Bài học này hướng dẫn cách đọc tham chiếu thuộc tính, kết hợp nhiều biểu thức, sử dụng hàm dựng sẵn và áp dụng chúng vào cấu hình mạng AWS. Trọng tâm là hiểu dữ liệu đến từ đâu, kiểu dữ liệu của kết quả và tác động của tham chiếu tới đồ thị phụ thuộc.

## 1. Biểu thức trong HCL là gì?

Biểu thức (expression) là phần cấu hình được Terraform đánh giá để tạo ra một giá trị. Giá trị đó có thể là chuỗi, số, boolean, danh sách, tập hợp, map, object hoặc giá trị đặc biệt như **null**.

~~~hcl
variable "environment" {
  type    = string
  default = "dev"
}

locals {
  instance_count = 2
  is_production  = var.environment == "prod"
  name_prefix    = format("demo-%s", var.environment)
}
~~~

Trong ví dụ này:

- **var.environment** là tham chiếu tới biến đầu vào.
- **2** là biểu thức hằng kiểu number.
- **var.environment == "prod"** là biểu thức so sánh trả về boolean.
- **format("demo-%s", var.environment)** là lời gọi hàm tạo chuỗi từ chuỗi định dạng và giá trị của biến.

Biểu thức có thể được đặt ở những vị trí nhận giá trị trong HCL, chẳng hạn đối số resource, giá trị biến, output, điều kiện, thuộc tính module hoặc khối locals. Terraform đánh giá biểu thức trong ngữ cảnh của cấu hình và các dữ liệu đã biết tại thời điểm plan hoặc apply.

## 2. Cú pháp tham chiếu thuộc tính

Một tham chiếu (reference) chỉ tới một giá trị đã được khai báo ở nơi khác trong cấu hình. Dạng tổng quát thường gồm tên đối tượng, tên thuộc tính và có thể có chỉ số hoặc khóa:

~~~hcl
<OBJECT>.<ATTRIBUTE>
<OBJECT>.<ATTRIBUTE>[<INDEX>]
<OBJECT>.<ATTRIBUTE>["<KEY>"]
~~~

Ví dụ, **aws_vpc.main.id** tham chiếu thuộc tính **id** của resource có loại **aws_vpc** và tên cục bộ **main**. Terraform dùng tên và thuộc tính để xác định giá trị cần đọc.

### 2.1. Tham chiếu biến đầu vào

Biến đầu vào được tham chiếu qua tiền tố **var**:

~~~hcl
variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

provider "aws" {
  region = var.aws_region
}
~~~

**var.aws_region** lấy giá trị của biến **aws_region**. Giá trị có thể đến từ default, tệp biến, đối số dòng lệnh, biến môi trường theo quy ước của Terraform hoặc đầu vào từ hệ thống tự động hóa.

Khi thay đổi giá trị đầu vào, các biểu thức phụ thuộc vào biến đó được đánh giá lại. Ví dụ, thay đổi region có thể khiến provider làm việc với một vùng AWS khác; cần xem plan và xác nhận đúng tài khoản, region trước khi apply.

### 2.2. Tham chiếu local value

Local value được khai báo trong khối **locals** và tham chiếu qua tiền tố **local**:

~~~hcl
locals {
  project_name = "inventory"
  environment  = "dev"
  name_prefix  = format("%s-%s", local.project_name, local.environment)
}

resource "aws_s3_bucket" "logs" {
  bucket = format("%s-logs", local.name_prefix)
}
~~~

Local value giúp đặt tên cho một biểu thức được dùng nhiều lần. Có thể khai báo nhiều local trong một hoặc nhiều khối **locals**. Local không phải biến đầu vào; người dùng không truyền giá trị local từ bên ngoài theo cách truyền biến **var**.

Nên dùng local cho giá trị được suy ra từ input hoặc các tham chiếu khác, chẳng hạn tên chuẩn hóa, nhãn chung, map được biến đổi hoặc danh sách đã lọc. Điều này giúp tránh sao chép cùng một biểu thức ở nhiều resource.

### 2.3. Tham chiếu resource

Resource được tham chiếu theo dạng:

~~~hcl
<RESOURCE_TYPE>.<LOCAL_NAME>.<ATTRIBUTE>
~~~

Ví dụ:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.1.0/24"
}
~~~

Thuộc tính **vpc_id** của subnet lấy ID từ **aws_vpc.main**. Vì subnet cần ID của VPC, Terraform hiểu subnet phụ thuộc vào VPC và có thể tạo VPC trước subnet.

Tham chiếu resource có thể lấy nhiều thuộc tính mà provider công bố, ví dụ **id**, **arn**, **name**, **private_ip** hoặc **bucket**. Tên thuộc tính hợp lệ phụ thuộc schema của loại resource do provider cung cấp.

Một tham chiếu tới resource có nhiều instance sẽ cần chỉ rõ instance tương ứng. Với **count**, dùng chỉ số:

~~~hcl
aws_instance.web[0].id
~~~

Với **for_each**, dùng khóa:

~~~hcl
aws_subnet.private["app_a"].id
~~~

### 2.4. Tham chiếu data source

Data source dùng tiền tố **data**:

~~~hcl
data.<DATA_SOURCE_TYPE>.<LOCAL_NAME>.<ATTRIBUTE>
~~~

Ví dụ:

~~~hcl
data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  first_available_zone = data.aws_availability_zones.available.names[0]
}
~~~

**data.aws_availability_zones.available.names** là danh sách tên Availability Zone mà data source trả về; **[0]** lấy phần tử đầu tiên. Đây là dữ liệu được truy vấn từ AWS, không phải resource mà cấu hình này tạo ra.

Data source có thể được đọc trong giai đoạn plan khi các đối số truy vấn đã biết. Nếu một đối số chỉ có giá trị sau khi apply, Terraform có thể hoãn việc đọc data source tới apply. Khi đó thuộc tính kết quả có thể xuất hiện dưới dạng chưa biết trong plan.

### 2.5. Tham chiếu output của module

Một module có thể công bố dữ liệu cho module gọi bằng output. Từ root module hoặc module gọi, tham chiếu có dạng:

~~~hcl
module.<MODULE_CALL_NAME>.<OUTPUT_NAME>
~~~

Ví dụ:

~~~hcl
module "network" {
  source = "./modules/network"
}

resource "aws_instance" "web" {
  subnet_id = module.network.public_subnet_id
}
~~~

**module.network.public_subnet_id** lấy output **public_subnet_id** từ lần gọi module tên **network**. Resource EC2 có thể sử dụng output đó mà không cần biết chi tiết cách module con tạo subnet.

Output là giao diện dữ liệu giữa các module. Nên công bố những giá trị module gọi thực sự cần, đặt tên dễ hiểu và tránh xuất thông tin nhạy cảm không cần thiết.

### 2.6. Một số đối tượng tham chiếu đặc biệt

Terraform cung cấp một số đối tượng có thể dùng trong biểu thức:

| Tham chiếu | Ý nghĩa |
|---|---|
| **path.module** | Đường dẫn thư mục của module hiện tại |
| **path.root** | Đường dẫn thư mục của root module |
| **path.cwd** | Thư mục làm việc hiện tại của tiến trình Terraform |
| **terraform.workspace** | Tên workspace hiện tại |
| **count.index** | Chỉ số của instance trong resource hoặc module dùng count |
| **each.key** | Khóa của instance đang được xử lý bởi for_each |
| **each.value** | Giá trị tương ứng với khóa trong for_each |

**count.index** chỉ có trong ngữ cảnh khai báo có **count**. **each.key** và **each.value** chỉ có trong ngữ cảnh resource hoặc module sử dụng **for_each**. Không thể dùng các đối tượng này tùy ý ở mọi vị trí trong cấu hình.

## 3. Kết hợp biểu thức

Một biểu thức có thể lồng nhiều phép toán, tham chiếu và lời gọi hàm. Terraform đánh giá các thành phần theo quy tắc của HCL và kiểu dữ liệu của chúng.

### 3.1. Kết hợp chuỗi bằng template interpolation

Khi cần ghép giá trị biểu thức vào một chuỗi, dùng cú pháp **${...}**:

~~~hcl
locals {
  service_name  = "orders"
  environment   = "staging"
  resource_name = "${local.service_name}-${local.environment}-api"
}
~~~

Kết quả của **local.resource_name** là **orders-staging-api**.

Template string có thể chứa nhiều biểu thức:

~~~hcl
locals {
  description = "Service ${var.service_name} in ${var.aws_region}"
}
~~~

Nếu toàn bộ giá trị là một biểu thức, nên viết trực tiếp biểu thức đó thay vì dùng template interpolation chỉ để bọc lại:

~~~hcl
locals {
  normalized_name = lower(trimspace(var.project_name))
}
~~~

Cách viết trực tiếp thể hiện rõ kiểu và cấu trúc của biểu thức.

### 3.2. Toán tử số học, so sánh và logic

Các toán tử cho phép kết hợp giá trị thành biểu thức mới.

| Nhóm | Toán tử | Ý nghĩa |
|---|---|---|
| Số học | `+`, `-`, `*`, `/`, `%` | Cộng, trừ, nhân, chia, chia lấy dư |
| So sánh | `==`, `!=`, `<`, `<=`, `>`, `>=` | So sánh hai giá trị |
| Logic | `&&`, `||`, `!` | AND, OR, NOT |
| Điều kiện | `? :` | Chọn một trong hai giá trị theo điều kiện |

Ví dụ:

~~~hcl
locals {
  total_nodes    = var.web_nodes + var.worker_nodes
  is_production  = var.environment == "prod"
  allow_deletion = var.environment != "prod" && var.allow_destroy
}
~~~

Kết quả của biểu thức so sánh và logic là boolean. Có thể dùng kết quả đó làm điều kiện trong biểu thức điều kiện hoặc đối số boolean của resource.

### 3.3. Biểu thức điều kiện

Cú pháp:

~~~hcl
condition ? true_value : false_value
~~~

Ví dụ:

~~~hcl
locals {
  instance_type = var.environment == "prod" ? "t3.large" : "t3.micro"
}
~~~

Nếu **var.environment** là **prod**, local chọn **t3.large**; các môi trường khác chọn **t3.micro**.

Hai nhánh kết quả cần có kiểu dữ liệu tương thích để Terraform xác định kiểu của biểu thức. Nên dùng điều kiện cho lựa chọn giá trị có quy tắc rõ ràng; nếu biểu thức trở nên quá dài, hãy tách thành local có tên mô tả mục đích.

### 3.4. Biểu thức for

Biểu thức **for** biến đổi list, tuple, set, map hoặc object thành một collection khác.

Tạo list mới:

~~~hcl
locals {
  upper_names = [for name in var.service_names : upper(name)]
}
~~~

Tạo map mới từ map đầu vào:

~~~hcl
locals {
  service_ports = {
    for name, port in var.services : name => port
  }
}
~~~

Có thể thêm điều kiện lọc:

~~~hcl
locals {
  production_services = {
    for name, service in var.services :
    name => service
    if service.enabled && service.environment == "prod"
  }
}
~~~

Biểu thức **for** giúp chuẩn hóa dữ liệu trước khi truyền vào resource hoặc module. Khi tạo map, phần trước dấu **=>** là khóa kết quả, phần sau là giá trị kết quả. Khóa map phải duy nhất; nếu nhiều phần tử tạo cùng khóa, Terraform sẽ báo lỗi trừ khi dùng cú pháp gom nhóm phù hợp.

### 3.5. Truy cập phần tử trong collection

Có thể truy cập phần tử bằng chỉ số hoặc khóa:

~~~hcl
locals {
  first_service = var.service_names[0]
  api_port      = var.services["api"]
}
~~~

Các hàm **keys**, **values** và **length** giúp xử lý collection:

~~~hcl
locals {
  service_names = keys(var.services)
  service_ports = values(var.services)
  service_count = length(var.services)
}
~~~

Với list, chỉ số bắt đầu từ **0**. Với map, dùng khóa. Nếu phần tử không tồn tại, biểu thức truy cập có thể phát sinh lỗi; hãy kiểm tra cấu trúc đầu vào hoặc dùng **lookup** và **try** khi cần giá trị dự phòng có chủ đích.

## 4. Dùng hàm dựng sẵn trong biểu thức

Terraform có các hàm dựng sẵn để xử lý chuỗi, số, collection, mã hóa, đường dẫn và dữ liệu mạng. Hàm được gọi theo dạng:

~~~hcl
function_name(argument1, argument2, ...)
~~~

Hàm nhận các đối số, trả về một giá trị và có thể lồng với tham chiếu hoặc hàm khác.

### 4.1. Hàm xử lý chuỗi

| Hàm | Công dụng | Ví dụ |
|---|---|---|
| **lower(string)** | Chuyển thành chữ thường | **lower("DEV")** → **"dev"** |
| **upper(string)** | Chuyển thành chữ hoa | **upper("api")** → **"API"** |
| **trimspace(string)** | Bỏ khoảng trắng ở hai đầu | **trimspace(" api ")** → **"api"** |
| **replace(string, search, replace)** | Thay chuỗi con | **replace("a_b", "_", "-")** → **"a-b"** |
| **format(format, args...)** | Tạo chuỗi theo định dạng | **format("%s-%s", "app", "dev")** → **"app-dev"** |
| **join(separator, list)** | Ghép list thành chuỗi | **join(",", ["a", "b"])** → **"a,b"** |
| **split(separator, string)** | Tách chuỗi thành list | **split(",", "a,b")** → **["a", "b"]** |

Ví dụ kết hợp:

~~~hcl
locals {
  project_slug  = replace(lower(trimspace(var.project_name)), " ", "-")
  resource_name = format("%s-%s-%s", local.project_slug, var.environment, var.component)
}
~~~

Việc chuẩn hóa chuỗi giúp tên resource nhất quán. Tuy nhiên, mỗi nền tảng có quy tắc riêng về độ dài, ký tự hợp lệ và tính duy nhất; hàm xử lý chuỗi không tự đảm bảo tên tạo ra đáp ứng mọi quy tắc của dịch vụ đích.

### 4.2. Hàm xử lý collection

| Hàm | Công dụng |
|---|---|
| **length(value)** | Đếm số phần tử hoặc độ dài chuỗi |
| **keys(map)** | Trả về list các khóa của map |
| **values(map)** | Trả về list các giá trị của map |
| **merge(map1, map2, ...)** | Kết hợp nhiều map hoặc object |
| **lookup(map, key, default)** | Lấy giá trị theo khóa; trả về default nếu không có |
| **concat(list1, list2, ...)** | Nối nhiều list |
| **distinct(list)** | Loại bỏ phần tử trùng lặp |
| **flatten(list)** | Làm phẳng các list lồng nhau |
| **toset(value)** | Chuyển collection tương thích thành set |
| **tolist(value)** | Chuyển collection tương thích thành list |

Ví dụ dùng **merge** để kết hợp tag chung với tag riêng:

~~~hcl
locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }

  network_tags = merge(local.common_tags, {
    Component = "network"
  })
}
~~~

Nếu hai map có cùng khóa, giá trị ở map xuất hiện sau sẽ ghi đè giá trị trước. Vì vậy, trong ví dụ **Component** được bổ sung vào map tag chung, còn các khóa trùng lặp sẽ lấy giá trị từ map cuối cùng.

### 4.3. Hàm kiểm tra và xử lý giá trị tùy chọn

Ba hàm thường dùng khi xử lý đầu vào không chắc chắn:

- **lookup(map, key, default)** trả về giá trị của khóa nếu tồn tại, nếu không thì trả về giá trị mặc định.
- **try(expression, fallback, ...)** lần lượt đánh giá các biểu thức và trả về kết quả của biểu thức đầu tiên không phát sinh lỗi.
- **can(expression)** trả về true nếu biểu thức có thể được đánh giá mà không lỗi; thường dùng trong validation.

Ví dụ:

~~~hcl
variable "settings" {
  type    = map(string)
  default = {}
}

locals {
  instance_type = lookup(var.settings, "instance_type", "t3.micro")
}
~~~

Ví dụ dùng **try** khi khóa có thể không tồn tại trong map đầu vào:

~~~hcl
variable "service" {
  type    = map(string)
  default = {}
}

locals {
  description = try(var.service["description"], "No description provided")
}
~~~

**try** hữu ích khi dữ liệu đầu vào có cấu trúc linh hoạt, nhưng không nên dùng để che giấu lỗi cấu hình mà người viết cần sửa. Chỉ nên cung cấp fallback khi đó là hành vi dự kiến.

Ví dụ dùng **can** trong kiểm tra biến:

~~~hcl
variable "vpc_cidr" {
  type    = string
  default = "10.50.0.0/16"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr phải là một dải CIDR IPv4 hợp lệ."
  }
}
~~~

Ở đây, **cidrnetmask** kiểm tra và tính subnet mask IPv4 từ dải CIDR. **can** biến kết quả đánh giá thành boolean để validation có thể báo lỗi dễ hiểu khi đầu vào không hợp lệ.

### 4.4. Hàm tính toán CIDR

Khi cấu hình mạng, các hàm CIDR giúp chia dải địa chỉ thành các subnet:

- **cidrhost(prefix, hostnum)** tính địa chỉ host trong một dải CIDR.
- **cidrnetmask(prefix)** trả về subnet mask dạng IPv4.
- **cidrsubnet(prefix, newbits, netnum)** tạo một subnet nhỏ hơn từ dải CIDR ban đầu.
- **cidrsubnets(prefix, newbits...)** tạo nhiều subnet con liên tiếp theo các độ dài prefix bổ sung.

Ví dụ:

~~~hcl
locals {
  vpc_cidr         = "10.50.0.0/16"
  application_cidr = cidrsubnet(local.vpc_cidr, 8, 1)
  database_cidr    = cidrsubnet(local.vpc_cidr, 8, 2)
}
~~~

Với dải **10.50.0.0/16**, thêm 8 bit prefix tạo các subnet **/24**. **netnum** xác định số thứ tự subnet trong phần bit mới; ví dụ trên lần lượt tạo **10.50.1.0/24** và **10.50.2.0/24**.

Cần chọn **newbits** và **netnum** sao cho các subnet không chồng lấn và nằm trong dải CIDR cha. Terraform có thể tính được địa chỉ nhưng không tự xác nhận thiết kế mạng có phù hợp với kiến trúc hệ thống hay không.

## 5. Kết hợp tham chiếu và hàm trong cấu hình thực tế

Ví dụ sau tạo một VPC và nhiều subnet ứng dụng. Cấu hình kết hợp biến đầu vào, data source, local value, biểu thức for, hàm CIDR, hàm merge và tham chiếu thuộc tính resource.

### 5.1. Khai báo biến và data source

~~~hcl
variable "project_name" {
  description = "Tên dự án"
  type        = string
  default     = "orders platform"
}

variable "environment" {
  description = "Môi trường triển khai"
  type        = string
  default     = "dev"
}

variable "vpc_cidr" {
  description = "Dải CIDR của VPC"
  type        = string
  default     = "10.50.0.0/16"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr phải là một dải CIDR IPv4 hợp lệ."
  }
}

variable "subnets" {
  description = "Cấu hình subnet theo tên, số bit mới, số subnet và chỉ số AZ"
  type = map(object({
    newbits  = number
    netnum   = number
    az_index = number
  }))

  default = {
    app_a = {
      newbits  = 8
      netnum   = 1
      az_index = 0
    }
    app_b = {
      newbits  = 8
      netnum   = 2
      az_index = 1
    }
  }
}

data "aws_availability_zones" "available" {
  state = "available"
}
~~~

Biến **subnets** là một map các object. Mỗi khóa (**app_a**, **app_b**) xác định tên subnet; object đi kèm cung cấp số bit dùng để chia CIDR, số thứ tự subnet và chỉ số Availability Zone.

Data source truy vấn danh sách Availability Zone đang khả dụng trong region của provider. Cấu hình giả định region có ít nhất hai zone khả dụng vì hai subnet mẫu lần lượt dùng chỉ số 0 và 1. Trong môi trường khác, cần chọn region và chỉ số phù hợp.

### 5.2. Tính toán giá trị bằng locals

~~~hcl
locals {
  project_slug = replace(lower(trimspace(var.project_name)), " ", "-")
  name_prefix  = format("%s-%s", local.project_slug, var.environment)

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }

  subnet_cidrs = {
    for name, subnet in var.subnets :
    name => cidrsubnet(var.vpc_cidr, subnet.newbits, subnet.netnum)
  }
}
~~~

Các local ở đây thực hiện ba phép biến đổi:

1. **project_slug** loại bỏ khoảng trắng ở hai đầu, chuyển thành chữ thường rồi thay dấu cách bằng dấu gạch ngang.
2. **name_prefix** dùng **format** để ghép tên dự án với môi trường.
3. **subnet_cidrs** dùng biểu thức for duyệt map **var.subnets**, gọi **cidrsubnet** cho từng object và tạo map mới có cùng khóa.

Với đầu vào mặc định, **local.project_slug** có giá trị **orders-platform**, **local.name_prefix** có giá trị **orders-platform-dev**, còn **local.subnet_cidrs** chứa hai dải **10.50.1.0/24** và **10.50.2.0/24**.

### 5.3. Dùng tham chiếu để tạo resource

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = merge(local.common_tags, {
    Name = local.name_prefix
  })
}

resource "aws_subnet" "application" {
  for_each = var.subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = local.subnet_cidrs[each.key]
  availability_zone = data.aws_availability_zones.available.names[each.value.az_index]

  tags = merge(local.common_tags, {
    Name = format("%s-%s", local.name_prefix, each.key)
  })
}

output "subnet_ids" {
  description = "ID subnet ứng dụng theo tên"
  value = {
    for name, subnet in aws_subnet.application :
    name => subnet.id
  }
}
~~~

Cấu hình sử dụng nhiều loại tham chiếu:

- **var.vpc_cidr** lấy dải CIDR đầu vào.
- **local.common_tags** và **local.name_prefix** lấy các giá trị đã tính ở khối locals.
- **aws_vpc.main.id** lấy ID VPC để gắn subnet vào đúng mạng.
- **data.aws_availability_zones.available.names** lấy danh sách AZ từ data source.
- **each.key** và **each.value** truy cập khóa và object của instance hiện tại do **for_each** tạo.
- **local.subnet_cidrs[each.key]** lấy đúng dải CIDR đã tính cho subnet theo khóa.
- **aws_subnet.application** trong output đại diện cho map các instance resource; biểu thức for chuyển map đó thành map ID theo tên subnet.

Khi plan, Terraform nhìn thấy tham chiếu **aws_vpc.main.id** trong resource subnet và biết VPC cần được tạo trước các subnet. Các tham chiếu data source và local cũng tạo nên chuỗi dữ liệu để Terraform tính giá trị cấu hình. Không cần thêm **depends_on** cho quan hệ VPC-subnet vì phụ thuộc đã được thể hiện qua thuộc tính **vpc_id**.

Ví dụ này chỉ tạo VPC và subnet, chưa tạo internet gateway, route table, NAT gateway hoặc quy tắc bảo mật. Tên subnet và dải CIDR cần được kiểm tra với quy hoạch mạng thực tế trước khi triển khai. Với mục tiêu học biểu thức, các phần mạng còn lại được lược bỏ.

## 6. Hiểu phụ thuộc được suy ra từ tham chiếu

Terraform không chỉ lấy giá trị từ tham chiếu; Core còn dùng các tham chiếu để xây dựng đồ thị phụ thuộc. Nếu resource B dùng thuộc tính của resource A, Terraform hiểu rằng A phải sẵn sàng trước khi B thực hiện thao tác cần giá trị đó.

~~~mermaid
flowchart TD
    A["var.vpc_cidr"] --> B["aws_vpc.main"]
    B -->|"aws_vpc.main.id"| C["aws_subnet.application"]
    D["data.aws_availability_zones.available.names"] --> C
    E["var.subnets"] --> F["local.subnet_cidrs"]
    F --> C
    C --> G["output subnet_ids"]
~~~

Trong sơ đồ:

- Biến đầu vào cung cấp giá trị ban đầu.
- Local value biến đổi dữ liệu đầu vào.
- Data source cung cấp dữ liệu đọc từ nền tảng.
- Resource VPC tạo ra ID được subnet sử dụng.
- Output công bố ID subnet sau khi các resource được quản lý.

### 6.1. Khi nào cần depends_on?

Thông thường, tham chiếu thuộc tính đã đủ để Terraform suy ra phụ thuộc. Chỉ dùng **depends_on** khi có một quan hệ cần thứ tự thực thi nhưng không thể biểu diễn bằng tham chiếu dữ liệu.

Ví dụ, một thao tác có thể cần một cấu hình hoặc điều kiện bên ngoài đã được thiết lập bởi resource khác, dù không sử dụng thuộc tính đầu ra của resource đó. Trong tình huống như vậy, **depends_on** có thể khai báo phụ thuộc rõ ràng.

Không nên dùng **depends_on** chỉ để ép Terraform chạy theo thứ tự mà người viết mong muốn khi không có quan hệ phụ thuộc thực tế. Phụ thuộc quá rộng làm plan khó hiểu và có thể khiến Terraform phải chờ nhiều giá trị tới apply.

## 7. Giá trị null, chưa xác định và nhạy cảm

Ba khái niệm này ảnh hưởng đến cách đọc biểu thức và kết quả plan.

### 7.1. Giá trị null

**null** biểu thị sự vắng mặt của một giá trị. Với một số thuộc tính tùy chọn, truyền **null** có ý nghĩa tương đương không cung cấp thuộc tính đó; provider có thể dùng giá trị mặc định hoặc xử lý theo schema.

~~~hcl
variable "description" {
  type    = string
  default = null
}
~~~

Không phải thuộc tính nào cũng chấp nhận **null**. Nếu thuộc tính bắt buộc hoặc kiểu dữ liệu không cho phép, Terraform sẽ báo lỗi khi đánh giá cấu hình hoặc validate.

### 7.2. Giá trị chưa xác định trong plan

Một số giá trị chỉ có sau khi resource được tạo. Ví dụ, **aws_vpc.main.id** chưa tồn tại ở lần plan đầu tiên. Terraform vẫn có thể lập kế hoạch và hiển thị giá trị đó là **(known after apply)**.

Giá trị chưa xác định không đồng nghĩa với lỗi. Terraform giữ lại mối quan hệ phụ thuộc và đánh giá giá trị khi apply nhận được kết quả từ provider. Nếu một giá trị chưa biết khiến một phép tính hoặc điều kiện không thể quyết định ngay trong plan, phần phụ thuộc có thể cũng chưa xác định cho tới apply.

### 7.3. Giá trị nhạy cảm

Khi một biến hoặc output được đánh dấu **sensitive**, Terraform cố gắng che giá trị đó trong các thông báo CLI và một số đầu ra hiển thị. Nhãn sensitive không phải mã hóa và không thay thế kiểm soát quyền truy cập state hoặc plan file.

Khi kết hợp biểu thức với dữ liệu nhạy cảm, cần bảo vệ mọi nơi lưu trữ kết quả. Không đưa secret vào tên resource, tag, log hoặc output công khai.

## 8. Lỗi thường gặp khi tham chiếu và kết hợp biểu thức

### Tham chiếu sai tên hoặc sai tiền tố

**var.region**, **local.region**, **data.aws_region.current.name** và **module.network.region** là những đường dẫn khác nhau. Kiểm tra nơi khai báo giá trị và dùng đúng tiền tố. Terraform phân biệt tên local với tên biến đầu vào.

### Truy cập phần tử không tồn tại

Biểu thức **var.subnets["app_c"]** sẽ lỗi nếu map không có khóa **app_c**. Có thể dùng **lookup(var.subnets, "app_c", default_value)** nếu muốn một giá trị mặc định hợp lệ, hoặc sửa khóa đầu vào nếu việc thiếu khóa là lỗi cấu hình.

### Dùng count.index hoặc each.value sai ngữ cảnh

**count.index** chỉ có trong resource hoặc module dùng **count**; **each.key** và **each.value** chỉ có trong resource hoặc module dùng **for_each**. Nếu cần dùng giá trị ở ngoài khối đó, hãy đưa dữ liệu vào biến hoặc local phù hợp.

### Kết hợp các kiểu dữ liệu không tương thích

Một thuộc tính có thể yêu cầu string nhưng biểu thức trả về number, hoặc nhánh của biểu thức điều kiện có kiểu không tương thích. Kiểm tra type của biến, output và giá trị trả về từ hàm; dùng chuyển đổi kiểu rõ ràng khi cần.

### Dùng hàm fallback để che lỗi

**try** và **lookup** có thể làm cấu hình tiếp tục chạy với giá trị mặc định. Nếu dùng quá rộng, chúng có thể che giấu dữ liệu đầu vào sai hoặc thiếu. Chỉ dùng fallback khi đó là hành vi mong muốn và có mô tả rõ ràng.

### Biểu thức quá dài và khó đọc

Một biểu thức lồng nhiều hàm có thể khó kiểm tra. Tách các bước thành local value có tên mô tả ý nghĩa, ví dụ **project_slug**, **name_prefix**, **subnet_cidrs**. Điều này giúp plan, review và bảo trì dễ hơn.

### Phụ thuộc bị ẩn

Nếu hai resource có quan hệ thứ tự nhưng không có tham chiếu dữ liệu nối chúng, Terraform có thể không suy ra được phụ thuộc. Hãy thể hiện quan hệ bằng output hoặc thuộc tính tham chiếu nếu phù hợp; chỉ bổ sung **depends_on** khi cần thiết.

## 9. Nguyên tắc viết biểu thức dễ bảo trì

- Dùng tên biến, local và output mô tả ý nghĩa nghiệp vụ.
- Tách các phép biến đổi phức tạp thành nhiều local có tên rõ ràng.
- Chọn kiểu dữ liệu cụ thể cho biến đầu vào, đặc biệt với map và object.
- Ưu tiên tham chiếu trực tiếp để Terraform tự xây dựng đồ thị phụ thuộc.
- Dùng hàm dựng sẵn cho phép biến đổi phổ biến, không lặp lại logic chuỗi hoặc CIDR ở nhiều nơi.
- Kiểm tra khóa, chỉ số và dữ liệu đầu vào có thể thiếu trước khi truy cập.
- Chỉ dùng **try**, **can** và giá trị mặc định khi có chủ đích.
- Xem **terraform plan** để kiểm tra giá trị được suy ra, thao tác resource và những giá trị chưa xác định.
- Không đưa thông tin xác thực hoặc dữ liệu bí mật vào biểu thức tạo tên, tag hay log.

## 10. Ghi nhớ

Tham chiếu thuộc tính cho phép một phần cấu hình lấy dữ liệu từ biến, local, resource, data source hoặc output của module. Biểu thức kết hợp những dữ liệu đó bằng template string, toán tử, biểu thức điều kiện, biểu thức for và các hàm dựng sẵn. Khi resource tham chiếu thuộc tính của resource khác, Terraform thường suy ra được quan hệ phụ thuộc và sắp xếp thứ tự thực thi.

Khi đọc hoặc viết một biểu thức, hãy xác định nguồn dữ liệu, kiểu dữ liệu, giá trị có thể chưa biết tại plan hay không và liệu tham chiếu có tạo ra phụ thuộc cần thiết hay không. Những câu hỏi đó giúp cấu hình HCL rõ ràng, dễ review và có thể thay đổi an toàn hơn.
