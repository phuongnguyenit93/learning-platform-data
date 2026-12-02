# Phân biệt tệp cấu hình .tf, tệp biến .tfvars và biểu diễn .tf.json

**Chương: Cấu trúc cấu hình**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Việc tổ chức cấu hình rõ ràng giúp kiểm soát thay đổi, bảo vệ state, phát hiện drift, kiểm thử và tích hợp CI/CD. Một nền tảng quan trọng của việc tổ chức đó là hiểu đúng vai trò của ba nhóm tệp thường gặp: **.tf**, **.tfvars** và **.tf.json**.

Các phần mở rộng này nhìn khá giống nhau nhưng phục vụ mục đích khác nhau. Tệp **.tf** chứa cấu hình Terraform viết bằng HCL; tệp **.tfvars** cung cấp giá trị cho các input variable; còn **.tf.json** biểu diễn chính cấu hình Terraform bằng cú pháp JSON. Ngoài ra còn có **.tfvars.json**, là dạng JSON của tệp giá trị biến. Phân biệt đúng các loại tệp giúp tránh đặt nhầm khai báo, nạp sai biến hoặc vô tình đưa dữ liệu nhạy cảm vào kho mã nguồn.

## 1. Bức tranh tổng thể

| Loại tệp | Nội dung chính | Cú pháp | Mục đích |
|---|---|---|---|
| **.tf** | terraform, provider, variable, locals, resource, data, module, output và các khối cấu hình khác | HCL native | Khai báo cấu hình và trạng thái hạ tầng mong muốn |
| **.tfvars** | Các phép gán tên biến với giá trị | Cú pháp giá trị HCL | Cung cấp input variable cho lần chạy Terraform |
| **.tf.json** | Các khối cấu hình Terraform được biểu diễn dưới dạng đối tượng JSON | Terraform JSON syntax | Khai báo cùng loại cấu hình như .tf, thường hữu ích khi cấu hình được sinh tự động |
| **.tfvars.json** | Một đối tượng JSON ánh xạ tên biến sang giá trị | JSON | Cung cấp input variable ở dạng JSON |

Điểm cần nhớ là **.tf** và **.tf.json** đều là tệp cấu hình của một module. **.tfvars** và **.tfvars.json** là tệp giá trị đầu vào. Đuôi **.json** tự nó không nói lên mục đích: phải xem toàn bộ phần mở rộng để phân biệt **.tf.json** với **.tfvars.json**.

## 2. Tệp cấu hình .tf

### 2.1. Vai trò và nội dung

Tệp **.tf** sử dụng cú pháp HCL native của Terraform để mô tả tài nguyên và cách Terraform quản lý chúng. Một module có thể gồm nhiều tệp **.tf**; Terraform đọc các tệp cấu hình trong cùng thư mục và xem chúng như một cấu hình module thống nhất.

Ví dụ, một thư mục root module có thể được tổ chức theo quy ước sau:

~~~text
terraform/
├── versions.tf
├── providers.tf
├── variables.tf
├── locals.tf
├── main.tf
├── outputs.tf
└── environments/
    ├── dev.tfvars
    └── prod.tfvars
~~~

Tên **versions.tf**, **providers.tf**, **variables.tf**, **locals.tf**, **main.tf** và **outputs.tf** là quy ước để người đọc tìm nội dung nhanh hơn. Terraform không yêu cầu phải dùng đúng những tên này. Việc đặt resource trong main.tf hay chia resource ra nhiều tệp theo chức năng không làm thay đổi ý nghĩa cấu hình. Ranh giới module được xác định bởi thư mục, không phải bởi tên từng tệp **.tf**.

Các loại khối thường xuất hiện trong tệp **.tf**:

- **terraform**: đặt các yêu cầu về phiên bản Terraform và provider.
- **provider**: cấu hình kết nối với nền tảng, chẳng hạn vùng triển khai hoặc endpoint.
- **variable**: khai báo input variable, kiểu dữ liệu, mô tả, giá trị mặc định, validation và thuộc tính nhạy cảm.
- **locals**: đặt các biểu thức hoặc giá trị được tính toán để tái sử dụng trong module.
- **resource**: khai báo tài nguyên Terraform cần tạo hoặc quản lý.
- **data**: đọc thông tin từ đối tượng hoặc hệ thống có sẵn.
- **module**: gọi một module con và truyền input cho module đó.
- **output**: công bố các giá trị mà module cung cấp cho người gọi hoặc người vận hành.

### 2.2. Ví dụ cấu hình HCL

Ví dụ dưới đây minh họa một phần root module tạo bucket lưu log:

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

variable "aws_region" {
  description = "AWS region used by this environment"
  type        = string
}

variable "log_bucket_name" {
  description = "Globally unique name for the log bucket"
  type        = string
}

resource "aws_s3_bucket" "logs" {
  bucket = var.log_bucket_name
}

output "log_bucket_arn" {
  value = aws_s3_bucket.logs.arn
}
~~~

Trong ví dụ, **variable** khai báo tên và kiểu dữ liệu mà module cần; **provider** và **resource** tham chiếu các biến bằng biểu thức var.<tên biến>. Giá trị cụ thể có thể được truyền từ tệp **.tfvars**, biến môi trường hoặc tùy chọn dòng lệnh. Việc tách khai báo khỏi giá trị giúp dùng lại cùng một cấu hình cho nhiều môi trường.

### 2.3. Các tệp .tf trong cùng thư mục được ghép thành một module

Terraform không xử lý từng tệp **.tf** như một chương trình độc lập. Các tệp cấu hình trong cùng thư mục cùng tạo thành một module. Vì vậy, resource trong main.tf có thể tham chiếu variable trong variables.tf, local trong locals.tf và output hoặc resource khác trong bất kỳ tệp **.tf** nào cùng module.

Thứ tự tên tệp không quyết định thứ tự thực thi. Terraform xây dựng đồ thị phụ thuộc từ các tham chiếu giữa tài nguyên và biểu thức. Ví dụ, nếu một resource dùng thuộc tính của resource khác, Terraform suy ra quan hệ phụ thuộc từ tham chiếu đó. Có thể dùng **depends_on** khi cần khai báo phụ thuộc mà biểu thức không thể hiện trực tiếp.

Một thư mục con là một module riêng. Tệp **.tf** trong thư mục con không tự động được ghép vào root module. Root module cần gọi module con bằng khối **module** và truyền các giá trị đầu vào qua các đối số tương ứng.

## 3. Tệp biến .tfvars

### 3.1. Vai trò

Tệp **.tfvars** cung cấp giá trị cho các input variable đã được khai báo trong module. Tệp này không phải nơi khai báo variable block, resource, provider hay output. Nó trả lời câu hỏi: “Lần chạy này dùng những giá trị đầu vào nào?”

Ví dụ, với hai biến aws_region và log_bucket_name đã khai báo trong cấu hình, tệp prod.tfvars có thể chứa:

~~~hcl
aws_region      = "ap-southeast-1"
log_bucket_name = "acme-prod-application-logs"
~~~

Tệp biến cũng có thể cung cấp giá trị phức hợp:

~~~hcl
instance_count = 3
enable_backup  = true
availability_zones = [
  "ap-southeast-1a",
  "ap-southeast-1b",
]

tags = {
  Environment = "production"
  ManagedBy   = "Terraform"
}
~~~

Các tên ở bên trái phải khớp với input variable mà root module nhận. Nếu tệp gán một tên không được khai báo, Terraform có thể cảnh báo rằng giá trị đó không được sử dụng. Nếu biến bắt buộc không có giá trị và không có default, Terraform cần được cung cấp giá trị khi plan/apply; trong môi trường tự động, nên truyền đầy đủ đầu vào và thường đặt **-input=false** để tránh chờ nhập tương tác.

### 3.2. Khai báo biến và gán giá trị là hai việc khác nhau

Khai báo biến thuộc cấu hình **.tf**:

~~~hcl
variable "instance_count" {
  description = "Number of application instances"
  type        = number
  default     = 2

  validation {
    condition     = var.instance_count >= 1
    error_message = "instance_count must be at least 1."
  }
}
~~~

Gán giá trị cho lần chạy thuộc **.tfvars**:

~~~hcl
instance_count = 4
~~~

**type**, **description**, **default** và **validation** mô tả hợp đồng của biến trong module. Giá trị **4** chỉ là input cho một lần chạy hoặc một môi trường. Tệp **.tfvars** không thể thay thế khai báo biến và không nên chứa resource hay provider block.

### 3.3. Terraform nạp tệp .tfvars như thế nào?

Terraform có một số quy tắc nạp giá trị biến:

1. Các biến môi trường theo mẫu **TF_VAR_<tên_biến>** có thể cung cấp giá trị đầu vào.
2. Tệp **terraform.tfvars**, nếu có, được tự động nạp.
3. Tệp **terraform.tfvars.json**, nếu có, cũng được tự động nạp.
4. Các tệp **\*.auto.tfvars** và **\*.auto.tfvars.json** được tự động nạp theo thứ tự tên từ điển.
5. Các tùy chọn **-var** và **-var-file** trên dòng lệnh được áp dụng sau các nguồn trên; nếu một biến được gán nhiều lần, giá trị ở nguồn có độ ưu tiên cao hơn sẽ được dùng. Khi có nhiều tùy chọn dòng lệnh, thứ tự truyền tùy chọn quyết định giá trị cuối cùng.

Tên tệp tùy ý như **dev.tfvars**, **staging.tfvars** hoặc **prod.tfvars** không tự động được nạp chỉ vì có phần mở rộng **.tfvars**. Cần chỉ định rõ:

~~~bash
terraform plan -var-file="environments/prod.tfvars"
terraform apply -var-file="environments/prod.tfvars"
~~~

Trong CI/CD, nên truyền cùng một tệp biến hoặc cùng một bộ giá trị đã được kiểm soát cho bước tạo plan và bước apply tương ứng. Khi dùng saved plan, các giá trị đầu vào đã được ghi nhận trong kế hoạch đã lưu; pipeline cần bảo vệ file plan vì nó có thể chứa thông tin nhạy cảm.

Có thể dùng **TF_VAR_aws_region** để cung cấp một biến qua môi trường, ví dụ:

~~~bash
TF_VAR_aws_region="ap-southeast-1"
~~~

Trong PowerShell, cú pháp thiết lập biến môi trường cho tiến trình hiện tại là:

~~~powershell
$env:TF_VAR_aws_region = "ap-southeast-1"
~~~

Nên chọn một cơ chế cấu hình nhất quán cho từng pipeline. Việc cùng một biến xuất hiện ở nhiều nguồn có độ ưu tiên khác nhau dễ khiến người vận hành nhầm lẫn về giá trị Terraform thực sự sử dụng.

### 3.4. Tệp biến áp dụng cho root module

Terraform tự động nạp các tệp biến trong thư mục làm việc của root module. Một module con không tự tìm và nạp các tệp **.tfvars** của root module hoặc các tệp biến đặt trong thư mục riêng của nó.

Nếu module con cần region, instance_type hoặc một giá trị khác, root module phải truyền rõ giá trị trong khối **module**:

~~~hcl
module "application" {
  source = "./modules/application"

  region        = var.aws_region
  instance_type = var.application_instance_type
}
~~~

Cách truyền tường minh này giúp hợp đồng giữa các module dễ đọc và dễ kiểm tra. Nó cũng tránh việc module con phụ thuộc ngầm vào một tệp biến nằm ngoài phạm vi của chính module.

## 4. Tệp .tf.json

### 4.1. Vai trò và cú pháp

**.tf.json** là cách biểu diễn cấu hình Terraform bằng cú pháp JSON. Nó mô tả các khối cấu hình như terraform, provider, variable, resource, module và output, tương tự một tệp **.tf** viết bằng HCL native.

Ví dụ, một phần cấu hình bucket ở dạng JSON:

~~~json
{
  "terraform": {
    "required_providers": {
      "aws": {
        "source": "hashicorp/aws",
        "version": "~> 5.0"
      }
    }
  },
  "provider": {
    "aws": {
      "region": "${var.aws_region}"
    }
  },
  "variable": {
    "aws_region": {
      "type": "string"
    },
    "log_bucket_name": {
      "type": "string"
    }
  },
  "resource": {
    "aws_s3_bucket": {
      "logs": {
        "bucket": "${var.log_bucket_name}"
      }
    }
  },
  "output": {
    "log_bucket_arn": {
      "value": "${aws_s3_bucket.logs.arn}"
    }
  }
}
~~~

Terraform JSON syntax có quy tắc ánh xạ riêng để biểu diễn loại khối và nhãn khối. Các giá trị chuỗi trong vị trí biểu thức được diễn giải theo quy tắc template của Terraform; cú pháp biểu thức dùng để tham chiếu biến hoặc thuộc tính resource, như giá trị region hoặc ARN trong ví dụ. Vì vậy, **.tf.json** không chỉ là một file JSON dữ liệu tùy ý: nội dung phải tuân theo cấu trúc JSON dành cho Terraform.

### 4.2. Khi nào nên dùng?

**.tf.json** hữu ích khi cấu hình được tạo bởi một chương trình khác, một hệ thống sinh mã hoặc một quy trình tích hợp vốn làm việc với JSON. Công cụ sinh có thể xuất cấu trúc JSON hợp lệ mà không cần tự ghép chuỗi HCL.

Với cấu hình được con người viết và bảo trì thường xuyên, HCL native thường dễ đọc hơn. HCL hỗ trợ biểu thức, khối lồng nhau và chú thích với cách trình bày gần với mục đích cấu hình. JSON yêu cầu dấu ngoặc, dấu phẩy và dấu nháy chính xác, không hỗ trợ chú thích JSON tiêu chuẩn và có thể khó đọc khi biểu thức phức tạp.

Terraform có thể đọc **.tf** và **.tf.json** trong cùng một module. Dù vậy, nên thống nhất một phong cách chính trong một nhóm cấu hình để review, định dạng và bảo trì thuận tiện. Nếu một hệ thống sinh mã xuất **.tf.json**, cần kiểm tra đầu ra, quản lý phiên bản và chạy các bước validate/plan như với cấu hình HCL.

## 5. Phân biệt .tf.json và .tfvars.json

Hai phần mở rộng này thường gây nhầm lẫn vì đều kết thúc bằng **.json**, nhưng chức năng khác nhau:

| Tiêu chí | **.tf.json** | **.tfvars.json** |
|---|---|---|
| Mục đích | Khai báo cấu hình Terraform | Cung cấp giá trị input variable |
| Nội dung | Các khối resource, provider, variable, output và các khối cấu hình khác | Một đối tượng JSON ánh xạ tên biến sang giá trị |
| Tương đương gần nhất | **.tf** | **.tfvars** |
| Cách Terraform sử dụng | Đọc như một phần cấu hình của module | Nạp như nguồn giá trị biến |
| Có khai báo resource không? | Có thể | Không |
| Có gán giá trị biến đầu vào không? | Có thể chứa khai báo và biểu thức trong cấu hình; không thay vai trò của variable file | Có, đây là chức năng chính |

Ví dụ **.tfvars.json** cho root module ở trên:

~~~json
{
  "aws_region": "ap-southeast-1",
  "log_bucket_name": "acme-prod-application-logs"
}
~~~

Tệp này chỉ cung cấp hai giá trị. Nó không khai báo **aws_s3_bucket**, không cấu hình provider và không định nghĩa kiểu của **aws_region**. Những việc đó thuộc cấu hình **.tf** hoặc **.tf.json**.

Tên tệp quyết định cách Terraform diễn giải nội dung:

- **main.tf.json**: Terraform configuration ở dạng JSON.
- **production.tfvars.json**: variable values ở dạng JSON; cần nạp bằng **-var-file** nếu tên không thuộc nhóm tự động nạp.
- **terraform.tfvars.json**: variable values ở dạng JSON và được tự động nạp theo quy tắc tên mặc định.

Không đổi tên một file **.tf.json** thành **.tfvars.json** chỉ để “lưu JSON gọn hơn”; việc đổi phần mở rộng làm thay đổi loại dữ liệu Terraform mong đợi.

## 6. Tổ chức cấu hình cho nhiều môi trường

Một cách tổ chức phổ biến là giữ cấu hình hạ tầng dùng chung trong root module, còn giá trị theo môi trường được đặt trong các tệp biến:

~~~text
infra/
├── versions.tf
├── providers.tf
├── variables.tf
├── main.tf
├── outputs.tf
└── environments/
    ├── dev.tfvars
    ├── staging.tfvars
    └── prod.tfvars
~~~

Ví dụ dev.tfvars:

~~~hcl
aws_region      = "ap-southeast-1"
log_bucket_name = "acme-dev-application-logs"
instance_count  = 1
~~~

Ví dụ prod.tfvars:

~~~hcl
aws_region      = "ap-southeast-1"
log_bucket_name = "acme-prod-application-logs"
instance_count  = 4
~~~

Hai môi trường sử dụng chung cấu hình **.tf**, nhưng nhận giá trị đầu vào khác nhau:

~~~bash
terraform plan -var-file="environments/dev.tfvars"
terraform plan -var-file="environments/prod.tfvars"
~~~

Đây là một cách tổ chức, không phải cấu trúc thư mục bắt buộc. Một hệ thống lớn có thể dùng thư mục root module riêng cho từng môi trường, workspace hoặc một cách quản lý biến khác. Dù chọn cách nào, cần xác định rõ thư mục nào là root module, nguồn giá trị nào được nạp và ai có quyền thay đổi giá trị production.

## 7. Bảo mật và quản lý giá trị đầu vào

Tệp **.tfvars** và **.tfvars.json** có thể chứa tên tài nguyên, vùng triển khai, kích thước máy, ID mạng và cả thông tin nhạy cảm. Cần xem nội dung thực tế trước khi đưa tệp vào Git hoặc chia sẻ qua pipeline.

Một số nguyên tắc thực hành:

- Đưa tệp biến chứa bí mật hoặc giá trị riêng của môi trường vào **.gitignore** nếu chính sách yêu cầu không lưu chúng trong repository.
- Có thể commit một tệp ví dụ như **dev.tfvars.example** với giá trị giả để minh họa cấu trúc, nhưng không sao chép credential thật vào ví dụ.
- Ưu tiên secret manager hoặc cơ chế cấp credential ngắn hạn; truyền bí mật theo cơ chế được CI/CD bảo vệ.
- Giới hạn quyền đọc đối với biến môi trường, tệp biến, log pipeline và file plan.
- Bảo vệ backend state bằng mã hóa, phân quyền tối thiểu, state locking và versioning phù hợp.

Đặt **sensitive = true** trong khai báo biến giúp Terraform che giá trị trong một số đầu ra hiển thị. Thuộc tính này không tự mã hóa hoặc loại giá trị khỏi state. Tương tự, chuyển bí mật từ **.tfvars** sang **.tfvars.json** không làm dữ liệu an toàn hơn; định dạng tệp không phải cơ chế bảo mật.

Không nên truyền secret bằng đối số **-var** nếu command line có thể bị ghi lại trong lịch sử shell, log hoặc thông tin tiến trình. Hãy chọn cách cấp bí mật phù hợp với hệ thống CI/CD và backend đang sử dụng, đồng thời xác minh nơi giá trị có thể xuất hiện.

## 8. Kiểm tra cấu hình và giá trị biến

Mỗi loại tệp có vai trò riêng trong quy trình kiểm tra:

1. **terraform fmt** giúp chuẩn hóa cách trình bày các tệp cấu hình Terraform.
2. **terraform init** khởi tạo thư mục làm việc và cài provider/module cần thiết.
3. **terraform validate** kiểm tra cú pháp và tính nhất quán nội bộ của cấu hình sau khi khởi tạo.
4. **terraform plan -var-file="..."** đánh giá cấu hình với bộ giá trị đầu vào cụ thể và cho biết thay đổi dự kiến.
5. Review plan trước apply, đặc biệt chú ý thao tác thay thế hoặc xóa tài nguyên.

Ví dụ một lượt kiểm tra với tệp biến production:

~~~bash
terraform init
terraform fmt -check
terraform validate
terraform plan -var-file="environments/prod.tfvars" -out="prod.tfplan"
~~~

Các lệnh cần được chạy trong đúng thư mục root module. Nếu dùng **.tfvars.json**, thay đường dẫn tệp biến bằng tên file JSON tương ứng. **validate** không thay thế việc kiểm tra plan với bộ giá trị thực tế; plan mới thể hiện các giá trị đầu vào được dùng để tính toán thay đổi cho môi trường đó.

Trong CI/CD, nên lưu lại bằng chứng review của plan, kiểm soát quyền apply và bảo vệ artifact kế hoạch. Với thay đổi cấu hình, cần xem xét cả giá trị biến mới, provider và resource bị tác động. Việc file JSON parse thành công chỉ xác nhận cú pháp JSON; Terraform vẫn phải kiểm tra cấu trúc và ý nghĩa cấu hình.

## 9. Các lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Đặt variable block trong **.tfvars** | Nhầm khai báo biến với gán giá trị | Chuyển variable block sang **.tf** hoặc **.tf.json**; giữ phép gán trong variable file |
| Tạo resource trong **.tfvars** | Dùng file đầu vào như file cấu hình | Khai báo resource trong **.tf** hoặc **.tf.json** |
| Tệp **prod.tfvars** không được nạp | Tên tệp tùy ý không thuộc nhóm tự động nạp | Truyền **-var-file="prod.tfvars"** |
| Dùng **.tf.json** nhưng Terraform báo lỗi cấu trúc | JSON hợp lệ nhưng không đúng Terraform JSON syntax | Kiểm tra ánh xạ block type, labels và expression theo cú pháp Terraform |
| Dùng **.tfvars.json** để khai báo resource | Nhầm variable JSON với configuration JSON | Đưa resource vào **.tf** hoặc **.tf.json** |
| Giá trị biến bị ghi đè ngoài dự kiến | Cùng biến xuất hiện ở nhiều nguồn có độ ưu tiên khác nhau | Kiểm tra environment, auto tfvars và tùy chọn dòng lệnh |
| Module con không nhận biến từ file của root | Cho rằng module con tự nạp variable file của root | Truyền giá trị qua đối số trong **module** block |
| Bí mật xuất hiện trong state hoặc log | Cho rằng file biến hay sensitive tự bảo vệ dữ liệu | Dùng secret manager, bảo vệ state và giới hạn log/quyền truy cập |
| Hai môi trường dùng nhầm giá trị | Chọn sai **-var-file** hoặc dựa vào auto-load không rõ ràng | Ghi rõ file biến trong pipeline và review đầu vào trước plan |

## 10. Checklist chọn đúng loại tệp

Trước khi tạo hoặc chỉnh sửa tệp, hãy xác định:

- Tôi đang khai báo cấu trúc hạ tầng hay chỉ cung cấp giá trị cho biến?
- Nếu khai báo cấu hình, nhóm có dùng HCL trong **.tf** hay cần sinh cấu hình JSON trong **.tf.json**?
- Nếu cung cấp giá trị, tệp **.tfvars** hay **.tfvars.json** phù hợp với công cụ và quy trình hiện tại?
- Tệp có được Terraform tự động nạp không, hay pipeline cần truyền **-var-file**?
- Các biến đã được khai báo đúng kiểu và có validation cần thiết chưa?
- Module con đã nhận giá trị qua **module** block chưa?
- Tệp hoặc plan có chứa secret không, và nơi lưu trữ đã được bảo vệ chưa?
- Pipeline có chạy validate và plan với đúng bộ giá trị của môi trường mục tiêu không?

## 11. Kết luận

**.tf** và **.tf.json** là hai cách viết cấu hình Terraform; **.tfvars** và **.tfvars.json** là hai cách cung cấp giá trị cho input variable. HCL native thường thuận tiện cho người viết và review cấu hình; JSON configuration hữu ích khi cần sinh mã hoặc tích hợp với công cụ xử lý JSON. Variable files giúp tái sử dụng cùng một module cho nhiều môi trường bằng cách thay đổi đầu vào có kiểm soát.

Khi tổ chức module, hãy giữ khai báo cấu hình trong **.tf** hoặc **.tf.json**, đặt giá trị môi trường trong variable files, nêu rõ cách nạp chúng trong pipeline và bảo vệ mọi nơi có thể chứa bí mật. Cấu trúc tệp rõ ràng giúp plan dễ review, apply dễ kiểm soát và giảm nguy cơ triển khai nhầm cấu hình giữa các môi trường.
