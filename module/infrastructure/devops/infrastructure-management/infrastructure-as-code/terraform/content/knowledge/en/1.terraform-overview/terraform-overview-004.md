# Vai trò của Terraform Core, provider, resource, data source và module

Terraform là công cụ quản lý hạ tầng dưới dạng mã (Infrastructure as Code, IaC). Thay vì tạo từng máy chủ, mạng hoặc tài nguyên bằng thao tác thủ công, người vận hành mô tả trạng thái mong muốn bằng HCL (HashiCorp Configuration Language). Terraform đọc cấu hình, xác định những thay đổi cần thực hiện rồi gọi các hệ thống đích để đưa hạ tầng về trạng thái đó.

Để hiểu một cấu hình Terraform, cần phân biệt năm thành phần thường xuất hiện cùng nhau:

- **Terraform Core** điều phối việc đọc cấu hình, xây dựng kế hoạch, quản lý state và thực thi thay đổi.
- **Provider** kết nối Terraform với API của một nền tảng hoặc dịch vụ.
- **Resource** mô tả một đối tượng mà Terraform chịu trách nhiệm tạo và quản lý vòng đời.
- **Data source** truy vấn thông tin từ một đối tượng hoặc hệ thống có sẵn.
- **Module** nhóm các cấu hình liên quan thành một đơn vị có thể tái sử dụng.

Các thành phần này có trách nhiệm khác nhau nhưng phối hợp trong cùng một quy trình. Nắm rõ ranh giới giữa chúng giúp thiết kế cấu hình dễ đọc, dự đoán được tác động của plan và giảm rủi ro khi thay đổi hạ tầng.

## 1. Bức tranh tổng thể

Một dự án Terraform thường gồm một **root module** (module gốc) và có thể gọi nhiều **child module** (module con). Bên trong các module là những khai báo resource, data source và cấu hình provider. Terraform Core xử lý toàn bộ cấu hình đó; provider thực hiện các thao tác đặc thù với nền tảng đích.

~~~mermaid
flowchart TD
    A["HCL trong root module"] --> B["Các child module"]
    A --> C["Terraform Core"]
    B --> C
    C <--> D["State và backend"]
    C --> E["Provider plugin"]
    E <--> F["API của cloud / nền tảng / dịch vụ"]
    G["Resource và data source"] --> C
~~~

Có thể hình dung luồng trách nhiệm như sau:

1. Người viết cấu hình mô tả tài nguyên cần có, dữ liệu cần tra cứu và cách ghép các module.
2. Terraform Core đọc cấu hình, nạp module và provider, kiểm tra các tham chiếu rồi xây dựng đồ thị phụ thuộc.
3. Core phối hợp với provider để đọc trạng thái hiện tại và tính toán khác biệt giữa trạng thái hiện tại với cấu hình mong muốn.
4. Khi người vận hành chấp thuận kế hoạch, Core yêu cầu provider thực hiện các thao tác cần thiết.
5. Kết quả được ghi nhận vào state thông qua backend đang cấu hình.

Resource và data source là các khối khai báo trong HCL. Provider cung cấp cách hiểu và thao tác cụ thể đối với từng loại resource hoặc data source. Module tổ chức các khối khai báo; Terraform Core điều phối chúng.

## 2. Terraform Core: bộ máy điều phối

Terraform Core là phần lõi chịu trách nhiệm điều phối vòng đời của một lần chạy Terraform. Core hiểu ngôn ngữ cấu hình và mô hình thực thi của Terraform, nhưng không tự triển khai API riêng cho AWS, Azure, Kubernetes hay các dịch vụ khác.

Các trách nhiệm chính của Core gồm:

- **Đọc và đánh giá cấu hình:** nạp các tệp HCL, biến đầu vào, biểu thức, output và cấu trúc module; phát hiện lỗi cú pháp hoặc tham chiếu không hợp lệ.
- **Nạp module và provider:** xác định module được gọi từ đâu, provider nào cần dùng và phiên bản phù hợp theo cấu hình.
- **Xây dựng đồ thị phụ thuộc:** xác định thứ tự cần thiết giữa các thao tác. Ví dụ, subnet phải có VPC trước; máy ảo cần subnet và security group trước khi được tạo.
- **Tạo execution plan:** so sánh cấu hình mong muốn với state và thông tin đọc được từ hệ thống đích để xác định thao tác tạo, cập nhật, thay thế hoặc xóa.
- **Điều phối apply:** gửi yêu cầu tới provider theo đồ thị phụ thuộc, xử lý kết quả và cập nhật state.
- **Làm việc với state và backend:** đọc, ghi state và phối hợp với backend để lưu trữ, khóa state nếu backend hỗ trợ cơ chế khóa.

Khi làm việc với Terraform CLI, các lệnh thường dùng gồm:

| Lệnh | Vai trò |
|---|---|
| **terraform init** | Khởi tạo thư mục làm việc, tải provider và module cần thiết, cấu hình backend |
| **terraform fmt** | Chuẩn hóa định dạng tệp HCL |
| **terraform validate** | Kiểm tra tính hợp lệ của cấu hình ở mức tĩnh |
| **terraform plan** | Tạo kế hoạch thay đổi để xem trước |
| **terraform apply** | Thực thi kế hoạch và cập nhật state |
| **terraform destroy** | Lập và thực thi kế hoạch xóa các resource do cấu hình quản lý |

Core không trực tiếp gọi API tạo máy ảo của AWS. Khi cần tạo một resource AWS, Core dựa vào schema và chức năng do AWS provider cung cấp, sau đó điều phối provider thực hiện thao tác.

## 3. Provider: lớp tích hợp với nền tảng đích

Provider là plugin mở rộng Terraform để làm việc với một nền tảng, dịch vụ hoặc API cụ thể. Ví dụ, AWS provider quản lý tài nguyên AWS; AzureRM provider làm việc với Azure Resource Manager; Kubernetes provider tương tác với Kubernetes API.

Một provider thường cung cấp:

- **Schema:** định nghĩa những loại resource và data source được hỗ trợ, các thuộc tính bắt buộc, tùy chọn và thuộc tính do hệ thống trả về.
- **Cấu hình kết nối:** nhận các thông tin như region, endpoint, tenant hoặc phương thức xác thực.
- **Các thao tác với API:** đọc thông tin, tạo, cập nhật và xóa đối tượng theo khả năng của từng loại resource.
- **Xử lý dữ liệu:** chuyển đổi dữ liệu giữa mô hình Terraform và mô hình API của nền tảng.

### 3.1. Khai báo provider cần dùng

Khối **required_providers** nằm trong khối **terraform**. Nó cho Terraform biết tên định danh cục bộ, địa chỉ nguồn plugin và ràng buộc phiên bản cần cài đặt.

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Trong ví dụ này:

- **aws** là tên định danh provider được dùng trong cấu hình.
- **hashicorp/aws** là địa chỉ nguồn provider trên Terraform Registry.
- **~> 5.0** cho phép các bản phát hành tương thích trong nhánh 5.x theo quy tắc ràng buộc phiên bản của Terraform.

Khi chạy **terraform init**, Terraform tải provider phù hợp và ghi lựa chọn phiên bản vào **.terraform.lock.hcl**. Nên đưa tệp lock này vào hệ thống quản lý phiên bản để các môi trường có kết quả khởi tạo nhất quán.

### 3.2. Cấu hình provider

Khối **provider** cấu hình một instance của plugin đã khai báo:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}
~~~

Hai khái niệm cần phân biệt:

- **required_providers** xác định plugin nào và phiên bản nào cần cài đặt.
- **provider "aws"** xác định cách cấu hình một instance của plugin đó, chẳng hạn region hoặc endpoint.

Thông tin xác thực nên được cung cấp qua biến môi trường, profile, workload identity hoặc hệ thống quản lý bí mật phù hợp. Không nên ghi access key, secret key hay token trực tiếp vào tệp HCL hoặc đưa chúng vào hệ thống quản lý phiên bản.

### 3.3. Nhiều cấu hình cho cùng một provider

Một module có thể cần kết nối tới nhiều region hoặc nhiều tài khoản. Khi đó có thể khai báo provider mặc định và provider có alias:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}
~~~

Resource có thể chọn cấu hình tương ứng bằng meta-argument **provider**:

~~~hcl
resource "aws_s3_bucket" "logs" {
  provider = aws.secondary
  bucket   = "example-logs-bucket"
}
~~~

Module con thường kế thừa cấu hình provider mặc định từ module gọi nó. Nếu module con cần provider có alias, module cần khai báo alias được chấp nhận trong **configuration_aliases**, còn module gọi truyền cấu hình tương ứng qua meta-argument **providers** của khối **module**. Việc truyền provider tường minh giúp tránh nhầm lẫn khi triển khai nhiều region hoặc tài khoản.

Ví dụ, nếu module con tham chiếu trực tiếp cấu hình **aws.secondary**, nó cần khai báo alias đó trong **required_providers**:

~~~hcl
terraform {
  required_providers {
    aws = {
      source                = "hashicorp/aws"
      configuration_aliases = [aws.secondary]
    }
  }
}
~~~

Module gọi sau đó truyền cả cấu hình mặc định lẫn cấu hình alias qua **providers**. Nếu chỉ ánh xạ một provider alias ở module gọi vào tên provider mặc định trong module con, như ví dụ **network_secondary** bên dưới, module con không cần tham chiếu alias riêng.

## 4. Resource: đối tượng Terraform quản lý

Resource là khai báo cho một đối tượng mà Terraform chịu trách nhiệm quản lý vòng đời. Đối tượng đó có thể là máy ảo, mạng, subnet, bucket lưu trữ, bản ghi DNS, namespace Kubernetes hoặc một thành phần dịch vụ khác được provider hỗ trợ.

Cú pháp tổng quát:

~~~hcl
resource "<RESOURCE_TYPE>" "<LOCAL_NAME>" {
  argument = value
}
~~~

Ví dụ:

~~~hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "example-application-logs"

  tags = {
    Environment = "dev"
    ManagedBy   = "terraform"
  }
}
~~~

Trong khai báo trên:

- **aws_s3_bucket** là loại resource do AWS provider định nghĩa.
- **application_logs** là tên cục bộ để tham chiếu resource trong cấu hình.
- **bucket** và **tags** là các đối số cấu hình.
- Địa chỉ Terraform của resource là **aws_s3_bucket.application_logs**.

Tên cục bộ không nhất thiết trùng với tên đối tượng trên nền tảng. Terraform dùng địa chỉ resource để nhận diện đối tượng trong cấu hình và liên kết nó với thông tin tương ứng trong state.

### 4.1. Vòng đời của resource

Một resource thường trải qua các thao tác sau:

1. **Create:** provider tạo đối tượng khi resource chưa tồn tại trong state và cần được tạo.
2. **Read:** provider đọc thông tin hiện tại của đối tượng để làm mới state và hỗ trợ lập kế hoạch.
3. **Update:** provider cập nhật đối tượng khi có thay đổi được hỗ trợ tại chỗ.
4. **Delete:** provider xóa đối tượng khi cấu hình yêu cầu loại bỏ resource hoặc khi cần thay thế.

Không phải mọi thuộc tính đều có thể cập nhật tại chỗ. Một thay đổi có thể khiến Terraform phải thay thế resource bằng cách tạo đối tượng mới rồi xóa đối tượng cũ, hoặc theo thứ tự khác tùy thuộc kế hoạch và các ràng buộc vòng đời. Kết quả cụ thể được thể hiện trong **terraform plan**.

Resource có thể chứa các meta-argument chung như:

- **count:** tạo nhiều instance theo số lượng.
- **for_each:** tạo các instance theo tập hợp hoặc map có khóa ổn định.
- **depends_on:** khai báo phụ thuộc rõ ràng khi phụ thuộc không thể hiện qua tham chiếu thuộc tính.
- **lifecycle:** điều chỉnh một số quy tắc vòng đời, ví dụ **create_before_destroy**, **prevent_destroy** hoặc **ignore_changes**.

Nên ưu tiên để Terraform tự suy ra phụ thuộc từ tham chiếu. Chỉ dùng **depends_on** khi có quan hệ phụ thuộc thực sự nhưng không thể biểu diễn bằng một tham chiếu dữ liệu.

### 4.2. Resource và state

State lưu thông tin liên kết giữa địa chỉ resource trong cấu hình với đối tượng thực tế trên nền tảng, cùng các dữ liệu Terraform cần cho những lần chạy tiếp theo. Ví dụ, sau khi tạo bucket, state ghi nhận ID hoặc định danh tương ứng để Terraform biết resource nào đang được quản lý.

State không phải bản sao đầy đủ của toàn bộ cấu hình hay toàn bộ hạ tầng. Cấu hình mô tả trạng thái mong muốn; state ghi nhận các liên kết và dữ liệu quản lý; provider giúp đọc trạng thái thực tế từ hệ thống đích.

Nếu một đối tượng đã tồn tại nhưng chưa được Terraform quản lý, có thể cần quy trình import phù hợp để đưa đối tượng vào state trước khi tiếp tục quản lý. Không nên khai báo cùng một đối tượng thực tế dưới nhiều địa chỉ resource độc lập vì điều đó có thể gây ra kế hoạch xung đột hoặc thao tác ngoài ý muốn.

## 5. Data source: truy vấn thông tin có sẵn

Data source cho phép cấu hình đọc thông tin từ một đối tượng hoặc hệ thống mà Terraform không trực tiếp quản lý vòng đời thông qua khai báo đó. Data source thường được dùng để tìm ID, thuộc tính hoặc thông tin cần thiết cho một resource khác.

Cú pháp:

~~~hcl
data "<DATA_SOURCE_TYPE>" "<LOCAL_NAME>" {
  argument = value
}
~~~

Ví dụ, tra cứu một AMI Ubuntu hiện có trên AWS:

~~~hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}
~~~

Sau đó dùng kết quả truy vấn làm đầu vào cho resource:

~~~hcl
resource "aws_instance" "web" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.micro"

  tags = {
    Name = "web-server"
  }
}
~~~

Địa chỉ tham chiếu có dạng **data.<TYPE>.<NAME>.<ATTRIBUTE>**; trong ví dụ là **data.aws_ami.ubuntu.id**.

### 5.1. Data source khác resource như thế nào?

| Tiêu chí | Resource | Data source |
|---|---|---|
| Mục đích | Khai báo đối tượng cần quản lý | Truy vấn thông tin cần sử dụng |
| Cú pháp | **resource** | **data** |
| Vòng đời qua khai báo | Có create, read, update, delete theo khả năng của provider | Chủ yếu đọc dữ liệu |
| Tác động thường gặp | Có thể tạo, cập nhật, thay thế hoặc xóa đối tượng | Không yêu cầu tạo hoặc xóa đối tượng được truy vấn |
| Ví dụ | Tạo EC2 instance | Tìm AMI để khởi tạo EC2 instance |

Data source không có nghĩa là dữ liệu không xuất hiện trong state. Terraform có thể ghi nhận kết quả đọc và metadata liên quan trong state để phục vụ lập kế hoạch. Điểm khác biệt nằm ở trách nhiệm vòng đời: khai báo data source không biến đối tượng được truy vấn thành đối tượng do cấu hình đó tạo và quản lý.

### 5.2. Thời điểm đọc data source

Terraform có thể đọc data source trong giai đoạn plan nếu đã biết đủ các giá trị đầu vào. Nếu truy vấn phụ thuộc vào một giá trị chỉ có sau khi apply, Terraform có thể hoãn việc đọc đến giai đoạn apply. Khi đó kết quả data source chưa biết tại thời điểm lập kế hoạch và các thuộc tính phụ thuộc vào kết quả đó có thể được đánh dấu là chưa xác định.

Nên làm bộ lọc data source đủ cụ thể để kết quả ổn định và có thể dự đoán. Ví dụ, tra cứu AMI theo owner, tên, kiến trúc và trạng thái phù hợp sẽ an toàn hơn một truy vấn quá rộng có thể trả về nhiều kết quả ngoài dự kiến.

## 6. Module: đơn vị tổ chức và tái sử dụng cấu hình

Module là tập hợp các tệp Terraform trong cùng một thư mục. Một module có thể chứa resource, data source, biến đầu vào, output, cấu hình provider và các module con khác.

Mọi cấu hình Terraform đang được chạy đều thuộc về một module:

- **Root module:** module trong thư mục làm việc hiện tại, nơi người vận hành chạy các lệnh Terraform.
- **Child module:** module được root module hoặc module khác gọi thông qua khối **module**.

Module giúp nhóm các thành phần hạ tầng theo chức năng, chuẩn hóa cách tạo tài nguyên và tái sử dụng cấu hình giữa nhiều môi trường hoặc dự án.

### 6.1. Gọi một module con

Ví dụ root module gọi module mạng được lưu trong thư mục cục bộ:

~~~hcl
module "network" {
  source   = "./modules/network"
  vpc_cidr = "10.20.0.0/16"
}
~~~

Trong đó:

- **network** là tên cục bộ của lần gọi module.
- **source** xác định nơi lấy mã module.
- **vpc_cidr** là giá trị truyền vào biến đầu vào mà module con khai báo.

Ngoài đường dẫn cục bộ, module có thể được lấy từ Terraform Registry, Git hoặc các nguồn từ xa được Terraform hỗ trợ. Với module từ Registry, có thể dùng thuộc tính **version** để ràng buộc phiên bản. Sau khi thay đổi nguồn hoặc phiên bản module, cần chạy **terraform init** để cập nhật module đã cài đặt.

### 6.2. Giao tiếp qua input và output

Module con nhận dữ liệu qua biến đầu vào và công bố các giá trị cần thiết qua output.

Trong module con:

~~~hcl
variable "vpc_cidr" {
  description = "Dải CIDR của VPC"
  type        = string
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

output "vpc_id" {
  description = "ID của VPC được tạo"
  value       = aws_vpc.main.id
}
~~~

Trong root module, có thể truyền biến và sử dụng output:

~~~hcl
module "network" {
  source   = "./modules/network"
  vpc_cidr = "10.20.0.0/16"
}

output "network_vpc_id" {
  value = module.network.vpc_id
}
~~~

Tham chiếu **module.network.vpc_id** cho phép root module sử dụng giá trị do module con công bố. Các resource bên trong module con vẫn được quản lý trong state với địa chỉ có tiền tố module, ví dụ **module.network.aws_vpc.main**.

### 6.3. Phạm vi provider trong module

Module con thường dùng cấu hình provider được kế thừa từ module gọi. Vì vậy, cách tổ chức phổ biến là cấu hình xác thực và region ở root module, sau đó truyền provider phù hợp xuống các module con.

Nếu cần nhiều cấu hình provider, module gọi có thể truyền rõ cấu hình vào module:

~~~hcl
module "network_secondary" {
  source = "./modules/network"

  providers = {
    aws = aws.secondary
  }

  vpc_cidr = "10.30.0.0/16"
}
~~~

Module con cần được thiết kế để chấp nhận cấu hình provider tương ứng. Tránh đặt cấu hình xác thực riêng rẽ trong nhiều module con vì sẽ làm việc quản lý môi trường và thay đổi thông tin kết nối khó hơn.

### 6.4. Thiết kế module có thể tái sử dụng

Một module tốt có giao diện rõ ràng và phạm vi trách nhiệm hợp lý:

- Đặt tên biến và output theo ý nghĩa nghiệp vụ, không phụ thuộc vào một môi trường duy nhất.
- Khai báo kiểu dữ liệu, mô tả và giá trị mặc định có chủ đích cho input.
- Chỉ công bố output mà module gọi thực sự cần.
- Giữ các resource liên quan trong cùng module, nhưng tránh gom những thành phần không liên quan vào một module quá lớn.
- Hạn chế hard-code tên môi trường, region, CIDR hoặc kích thước máy; đưa các giá trị cần thay đổi thành input.
- Ràng buộc phiên bản module và provider để việc nâng cấp có thể được xem xét, kiểm thử và triển khai có kiểm soát.

Module là đơn vị tổ chức mã và phạm vi cấu hình. Bản thân khối **module** không phải một máy chủ hay tài nguyên cloud độc lập; những đối tượng thực tế được tạo ra là các resource bên trong module.

## 7. Ví dụ kết hợp các thành phần

Ví dụ dưới đây thể hiện một root module dùng AWS provider, gọi module mạng, tra cứu AMI bằng data source và tạo EC2 instance bằng resource. Các tệp được rút gọn để làm rõ quan hệ giữa các thành phần.

### 7.1. Cấu hình trong root module

Tệp **main.tf**:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

module "network" {
  source   = "./modules/network"
  vpc_cidr = var.vpc_cidr
}

resource "aws_instance" "web" {
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = var.instance_type
  subnet_id              = module.network.public_subnet_id
  vpc_security_group_ids = [module.network.web_security_group_id]

  tags = {
    Name        = "demo-web"
    Environment = "dev"
  }
}

output "instance_id" {
  value = aws_instance.web.id
}

output "vpc_id" {
  value = module.network.vpc_id
}
~~~

Tệp **variables.tf**:

~~~hcl
variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "instance_type" {
  type    = string
  default = "t3.micro"
}
~~~

### 7.2. Cấu hình trong child module mạng

Tệp **modules/network/main.tf**:

~~~hcl
variable "vpc_cidr" {
  description = "Dải CIDR của VPC"
  type        = string
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = "demo-vpc"
  }
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, 1)
  map_public_ip_on_launch = true

  tags = {
    Name = "demo-public-subnet"
  }
}

resource "aws_security_group" "web" {
  name        = "demo-web"
  description = "Security group for the demo instance"
  vpc_id      = aws_vpc.main.id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
~~~

Tệp **modules/network/outputs.tf**:

~~~hcl
output "vpc_id" {
  value = aws_vpc.main.id
}

output "public_subnet_id" {
  value = aws_subnet.public.id
}

output "web_security_group_id" {
  value = aws_security_group.web.id
}
~~~

Ví dụ này cho thấy:

- **Terraform Core** đọc root module và child module, đánh giá biểu thức, xây dựng đồ thị phụ thuộc và điều phối các bước plan/apply.
- **AWS provider** cung cấp schema và thao tác API cho các loại như **aws_vpc**, **aws_subnet**, **aws_security_group**, **aws_ami** và **aws_instance**.
- **Data source** **aws_ami.ubuntu** truy vấn AMI phù hợp; kết quả **id** được dùng làm thuộc tính **ami** của EC2 instance.
- **Module** **network** đóng gói VPC, subnet và security group; module công bố ID qua output để root module sử dụng.
- **Resource** trong cả root module và child module mô tả những đối tượng được Terraform quản lý.

Các tham chiếu tạo ra phụ thuộc ngầm. VPC phải được tạo trước subnet và security group vì các resource này dùng **aws_vpc.main.id**. EC2 instance phụ thuộc vào subnet và security group thông qua output của module, đồng thời phụ thuộc vào kết quả AMI. Terraform Core dựa trên các quan hệ đó để xác định thứ tự thực thi.

Security group trong ví dụ chỉ khai báo lưu lượng đi ra, chưa mở cổng truy cập vào instance. Khi triển khai thực tế, cần bổ sung quy tắc ingress theo yêu cầu ứng dụng và giới hạn nguồn truy cập phù hợp. Subnet cũng chưa có internet gateway hoặc route table, vì vậy việc bật cấp public IP tự động chưa đủ để tạo đường đi tới Internet. Ví dụ giả định thông tin xác thực AWS đã được cung cấp qua môi trường hoặc profile có quyền cần thiết.

## 8. Các nhầm lẫn thường gặp

**Nhầm required_providers với khối provider:** phần đầu khai báo plugin và phiên bản cần cài; khối provider cấu hình một instance để kết nối với nền tảng.

**Nhầm resource với data source:** resource là đối tượng Terraform quản lý vòng đời; data source đọc thông tin để cấu hình có thể sử dụng. Một đối tượng được truy vấn qua data source không tự động trở thành resource do Terraform quản lý.

**Cho rằng Core biết mọi API:** Core điều phối quy trình và đồ thị phụ thuộc. Provider mới là thành phần triển khai các thao tác đặc thù cho API của nền tảng.

**Cho rằng module tạo ra một loại tài nguyên mới:** module là đơn vị đóng gói cấu hình. Resource bên trong module mới đại diện cho các đối tượng hạ tầng cụ thể.

**Cho rằng mọi thay đổi resource đều cập nhật tại chỗ:** khả năng cập nhật phụ thuộc schema và API của provider. Một số thay đổi buộc Terraform thay thế resource; cần xem kỹ ký hiệu và thông tin trong plan trước khi apply.

**Cho rằng data source luôn được đọc ngay khi plan bắt đầu:** nếu đầu vào của truy vấn chưa xác định cho đến khi apply, Terraform có thể trì hoãn việc đọc data source.

**Dùng depends_on cho mọi quan hệ:** tham chiếu thuộc tính thường đã đủ để Core suy ra phụ thuộc. Khai báo phụ thuộc tường minh chỉ cần thiết khi có quan hệ thực tế nhưng không thể biểu diễn qua dữ liệu tham chiếu.

## 9. Quy trình làm việc và thực hành an toàn

Khi xây dựng hoặc thay đổi cấu hình, có thể áp dụng quy trình sau:

1. **Xác định nền tảng và provider:** chọn provider phù hợp, khai báo source và ràng buộc phiên bản.
2. **Thiết kế module:** chia cấu hình theo chức năng, xác định input và output rõ ràng.
3. **Khai báo resource và data source:** dùng resource cho đối tượng cần quản lý; dùng data source cho thông tin cần tra cứu.
4. **Khởi tạo và kiểm tra:** chạy **terraform init**, **terraform fmt -check** và **terraform validate**.
5. **Xem kế hoạch:** chạy **terraform plan**, kiểm tra resource nào sẽ được tạo, cập nhật, thay thế hoặc xóa.
6. **Thực thi có kiểm soát:** chỉ chạy **terraform apply** khi kế hoạch đã được xem xét và phù hợp với mục tiêu thay đổi.
7. **Bảo vệ state:** dùng backend phù hợp với môi trường làm việc chung; bật cơ chế khóa state nếu backend hỗ trợ để tránh nhiều lần apply đồng thời.
8. **Theo dõi sai lệch:** định kỳ xem plan để nhận biết drift giữa cấu hình, state và hạ tầng thực tế.

Một số nguyên tắc nên duy trì:

- Commit **.terraform.lock.hcl** để cố định lựa chọn provider giữa các máy và pipeline.
- Quản lý state từ xa cho nhóm làm việc; giới hạn quyền đọc/ghi state vì state có thể chứa dữ liệu nhạy cảm.
- Không đưa thông tin xác thực vào HCL, biến mặc định hoặc repository.
- Kiểm tra plan trong CI trước khi phê duyệt apply; tách quyền lập kế hoạch và quyền thay đổi hạ tầng khi quy trình yêu cầu.
- Nâng cấp provider và module theo từng bước, đọc ghi chú thay đổi và kiểm tra plan trước khi triển khai.
- Dùng output có chọn lọc; đánh dấu output nhạy cảm bằng **sensitive = true** khi phù hợp, đồng thời vẫn kiểm soát quyền truy cập state.

## 10. Ghi nhớ

Terraform Core điều phối cấu hình và thực thi; provider kết nối với API và định nghĩa khả năng quản lý của từng nền tảng; resource biểu diễn đối tượng cần quản lý; data source truy vấn thông tin có sẵn; module tổ chức các thành phần thành đơn vị có giao diện để tái sử dụng.

Khi đọc một đoạn HCL, hãy tự hỏi: cấu hình đang yêu cầu Terraform **quản lý** đối tượng nào, đang **đọc** thông tin nào, dùng **provider** nào để thao tác, và các khai báo được **module** nào đóng gói? Trả lời được bốn câu hỏi đó sẽ giúp bạn hiểu cấu trúc và luồng thực thi của phần lớn dự án Terraform.
