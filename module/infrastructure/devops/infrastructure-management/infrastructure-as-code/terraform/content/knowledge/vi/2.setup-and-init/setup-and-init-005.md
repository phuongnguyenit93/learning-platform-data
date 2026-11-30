# Thực hiện init, fmt, validate, plan và apply lần đầu

Terraform cung cấp một quy trình có thể lặp lại để chuyển cấu hình HCL thành thay đổi hạ tầng. Trong lần chạy đầu tiên, người vận hành cần khởi tạo thư mục làm việc, chuẩn hóa và kiểm tra cấu hình, xem trước kế hoạch rồi mới thực thi. Năm lệnh **init**, **fmt**, **validate**, **plan** và **apply** đảm nhiệm những vai trò khác nhau trong quy trình này.

Bài học này hướng dẫn chuẩn bị một dự án Terraform nhỏ, chạy lần lượt các lệnh trên và đọc kết quả để biết Terraform sẽ làm gì. Ví dụ dùng AWS provider và tạo một S3 bucket có tên duy nhất. Việc tạo bucket là thao tác thật trên tài khoản AWS; hãy dùng tài khoản thử nghiệm, kiểm tra chi phí và quyền truy cập trước khi apply, sau đó xóa tài nguyên thực hành khi hoàn tất.

## 1. Chuẩn bị môi trường làm việc

Trước khi chạy Terraform, cần chuẩn bị ba thành phần: Terraform CLI, cấu hình dự án và thông tin xác thực cho nền tảng đích.

### 1.1. Cài đặt và kiểm tra Terraform CLI

Terraform CLI là chương trình dòng lệnh dùng để khởi tạo dự án, kiểm tra cấu hình, lập kế hoạch và thực thi thay đổi. Có thể cài Terraform theo hướng dẫn chính thức phù hợp với hệ điều hành và phương thức quản lý phần mềm của máy.

Sau khi cài đặt, mở terminal mới và kiểm tra:

~~~bash
terraform -version
~~~

Kết quả cần hiển thị phiên bản Terraform đang cài đặt. Nếu terminal báo không tìm thấy lệnh, hãy kiểm tra lại quá trình cài đặt và biến môi trường PATH, sau đó mở terminal mới.

Cấu hình dự án có thể khai báo phiên bản Terraform tối thiểu bằng khối **terraform**. Ràng buộc này giúp dự án nêu rõ phiên bản CLI mà cấu hình cần:

~~~hcl
terraform {
  required_version = ">= 1.5.0"
}
~~~

Ràng buộc phiên bản không tự cài đặt Terraform. Nó giúp Terraform từ chối chạy nếu phiên bản CLI hiện tại không đáp ứng yêu cầu của dự án.

### 1.2. Chuẩn bị quyền truy cập AWS

Ví dụ thực hành sử dụng AWS provider, vì vậy Terraform cần thông tin xác thực hợp lệ và quyền thao tác với S3 bucket. Nên dùng IAM role, IAM Identity Center/SSO, profile hoặc cơ chế danh tính ngắn hạn phù hợp với môi trường. Không ghi access key, secret key, session token hay mật khẩu trực tiếp vào tệp HCL hoặc repository.

Nếu sử dụng AWS CLI với một profile đã cấu hình SSO, có thể đăng nhập bằng lệnh:

~~~bash
aws sso login --profile dev
~~~

Sau đó đặt profile cho phiên terminal hiện tại.

PowerShell:

~~~powershell
$env:AWS_PROFILE = "dev"
~~~

Linux hoặc macOS:

~~~bash
export AWS_PROFILE=dev
~~~

AWS provider sử dụng chuỗi thông tin xác thực chuẩn của AWS SDK, nên có thể nhận profile hoặc role từ môi trường đã cấu hình. Nếu tổ chức dùng một cơ chế xác thực khác, hãy thiết lập cơ chế đó trước khi chạy plan.

Tài khoản thực hành cần được cấp quyền tối thiểu đủ để tạo, đọc, gắn thẻ và xóa bucket. Nếu thiếu quyền hoặc thông tin xác thực hết hạn, provider có thể báo lỗi khi Terraform truy cập AWS trong giai đoạn plan hoặc apply.

### 1.3. Tạo thư mục dự án

Mỗi root module nên có thư mục làm việc riêng. Tạo thư mục và chuyển vào đó:

~~~bash
mkdir terraform-first-run
cd terraform-first-run
~~~

Tạo tệp cấu hình **main.tf** trong thư mục này. Terraform tự nạp các tệp có phần mở rộng **.tf** và **.tf.json** trong cùng thư mục làm việc; không cần chỉ định tên tệp khi chạy các lệnh thông thường.

Một cấu trúc ban đầu có thể như sau:

~~~text
terraform-first-run/
├── main.tf
└── .gitignore
~~~

Trong lần thực hành đầu tiên, Terraform sẽ tạo thêm thư mục và tệp phục vụ quá trình khởi tạo, cùng state sau khi apply.

## 2. Viết cấu hình HCL đầu tiên

Tệp **main.tf** dưới đây khai báo hai provider: AWS provider để tạo bucket và Random provider để sinh hậu tố ngẫu nhiên cho tên bucket. Tên S3 bucket phải duy nhất trên phạm vi toàn cầu, vì vậy hậu tố ngẫu nhiên giúp tránh xung đột với bucket của tài khoản khác.

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  description = "AWS region dùng cho bài thực hành"
  type        = string
  default     = "ap-southeast-1"
}

resource "random_id" "suffix" {
  byte_length = 8
}

resource "aws_s3_bucket" "practice" {
  bucket = "tf-first-run-${random_id.suffix.hex}"

  tags = {
    Name        = "terraform-first-run"
    Environment = "learning"
    ManagedBy   = "terraform"
  }
}

output "bucket_name" {
  description = "Tên S3 bucket được tạo"
  value       = aws_s3_bucket.practice.bucket
}
~~~

Các phần chính trong cấu hình:

- Khối **terraform** khai báo phiên bản Terraform tối thiểu và các provider cần cài.
- **required_providers** xác định địa chỉ nguồn và ràng buộc phiên bản của AWS và Random provider.
- Khối **provider "aws"** chọn region để thao tác.
- Biến **aws_region** cho phép thay đổi region mà không phải sửa trực tiếp logic resource.
- Resource **random_id.suffix** sinh một chuỗi hex ổn định được lưu trong state.
- Resource **aws_s3_bucket.practice** tạo bucket với tên được ghép từ tiền tố và hậu tố ngẫu nhiên.
- Output **bucket_name** công bố tên bucket sau khi tạo thành công.

Ràng buộc **~> 5.0** cho AWS provider cho phép các phiên bản tương thích trong nhánh 5.x. Ràng buộc **~> 3.0** áp dụng tương tự cho Random provider. Terraform sẽ chọn phiên bản phù hợp với ràng buộc và ghi lựa chọn cụ thể vào tệp lock trong quá trình init.

Ví dụ này tạo một bucket rỗng, không bật cấu hình truy cập công khai. Bucket vẫn là tài nguyên AWS thật và có thể phát sinh chi phí nếu lưu dữ liệu hoặc phát sinh request. Hãy kiểm tra region, tài khoản và kế hoạch trước khi thực thi.

## 3. Khởi tạo dự án bằng terraform init

Lệnh đầu tiên cần chạy trong thư mục root module là:

~~~bash
terraform init
~~~

**terraform init** chuẩn bị thư mục làm việc để Terraform có thể thực thi cấu hình. Trong dự án này, lệnh sẽ:

1. Đọc cấu hình để xác định các provider cần thiết.
2. Tải AWS provider và Random provider theo các ràng buộc phiên bản.
3. Chuẩn bị thư mục làm việc cho provider đã cài đặt.
4. Tạo hoặc cập nhật **.terraform.lock.hcl** để ghi nhận phiên bản provider được chọn và checksum tương ứng.
5. Khởi tạo backend dùng để lưu state. Nếu chưa cấu hình backend riêng, Terraform sử dụng local backend.

Khi thành công, terminal thường hiển thị thông báo khởi tạo hoàn tất và cho biết các provider đã được cài đặt. Nội dung thông báo có thể khác nhau theo phiên bản Terraform và provider.

### 3.1. Những tệp và thư mục được tạo

Sau init, thư mục dự án thường có dạng:

~~~text
terraform-first-run/
├── .terraform/
│   └── providers/
├── .terraform.lock.hcl
├── main.tf
└── .gitignore
~~~

Thư mục **.terraform/** chứa dữ liệu làm việc cục bộ như plugin đã cài và metadata của backend. Không cần đưa thư mục này vào Git; có thể tái tạo bằng init.

Tệp **.terraform.lock.hcl** ghi nhận lựa chọn phiên bản provider để những lần init sau và các môi trường khác có thể cài cùng phiên bản đã khóa. Với dự án dùng Git, nên commit tệp lock này. Không xóa hoặc sửa checksum bằng tay để xử lý lỗi cài đặt.

Nếu thay đổi ràng buộc provider hoặc thêm provider mới, chạy lại **terraform init**. Chỉ dùng tùy chọn **-upgrade** khi chủ động muốn Terraform tìm các phiên bản mới hơn trong phạm vi ràng buộc đã khai báo:

~~~bash
terraform init -upgrade
~~~

Không nên thêm **-upgrade** vào mọi lần khởi tạo thông thường, vì việc nâng phiên bản provider có thể làm thay đổi hành vi hoặc kế hoạch hạ tầng.

### 3.2. Khi nào cần chạy lại init?

Chạy lại **terraform init** trong các tình huống phổ biến:

- Thêm, xóa hoặc thay đổi yêu cầu provider.
- Thay đổi nguồn hoặc phiên bản module.
- Thay đổi cấu hình backend.
- Làm việc trên máy mới hoặc checkout một bản sao repository chưa có thư mục làm việc Terraform.

Khi backend đã được cấu hình và có thay đổi, Terraform có thể yêu cầu lựa chọn cách khởi tạo lại. **-reconfigure** dùng khi muốn cấu hình lại backend mà không di chuyển state hiện tại; **-migrate-state** dùng khi muốn chuyển state sang backend mới. Cần hiểu rõ vị trí và bản sao lưu state trước khi chọn một trong hai tùy chọn này.

## 4. Chuẩn hóa HCL bằng terraform fmt

Sau khi khởi tạo, chạy:

~~~bash
terraform fmt
~~~

Lệnh **terraform fmt** tự động định dạng các tệp cấu hình Terraform trong thư mục hiện tại theo quy tắc chuẩn của HCL. Lệnh có thể thay đổi khoảng trắng, căn chỉnh dấu bằng, cách xuống dòng và bố cục các khối.

Để định dạng cả các thư mục con, dùng:

~~~bash
terraform fmt -recursive
~~~

Nếu chỉ muốn kiểm tra tệp đã đúng định dạng hay chưa mà không ghi thay đổi, dùng:

~~~bash
terraform fmt -check -recursive
~~~

Khi chạy với **-check**, Terraform trả về mã thoát khác 0 nếu phát hiện tệp cần định dạng lại. Đây là lựa chọn phù hợp trong CI để kiểm tra định dạng mà không sửa tệp trên máy runner.

Ví dụ, cấu hình trước khi định dạng có thể viết:

~~~hcl
resource "random_id" "suffix" {
byte_length=8
}
~~~

Sau khi chạy **terraform fmt**, cấu hình được căn chỉnh thành:

~~~hcl
resource "random_id" "suffix" {
  byte_length = 8
}
~~~

Nên chạy fmt trước khi commit để các thành viên trong nhóm có cách trình bày nhất quán. Fmt chỉ chuẩn hóa hình thức; nó không chứng minh cấu hình đúng về logic, quyền truy cập hay tác động lên hạ tầng.

## 5. Kiểm tra cấu hình bằng terraform validate

Tiếp theo, chạy:

~~~bash
terraform validate
~~~

**terraform validate** kiểm tra cấu hình Terraform về mặt cú pháp và cấu trúc. Lệnh có thể phát hiện:

- Lỗi cú pháp HCL.
- Khối cấu hình không hợp lệ hoặc thiếu thuộc tính bắt buộc theo schema.
- Tham chiếu tới biến, resource hoặc output không tồn tại.
- Kiểu dữ liệu không tương thích với yêu cầu của thuộc tính.
- Cách khai báo module hoặc provider không phù hợp với cấu trúc cấu hình.

Nếu cấu hình hợp lệ, Terraform hiển thị thông báo tương tự:

~~~text
Success! The configuration is valid.
~~~

Validate cần môi trường đã được khởi tạo để có schema của provider và module. Vì vậy, thứ tự thông thường là chạy **terraform init** trước **terraform validate**.

### 5.1. Validate kiểm tra điều gì và không kiểm tra điều gì?

Validate tập trung vào tính hợp lệ của cấu hình. Nó không tạo tài nguyên, không thay thế bước plan và không chứng minh rằng thông tin xác thực có quyền thực hiện mọi thao tác.

Ví dụ, một cấu hình có thể vượt qua validate nhưng vẫn thất bại khi plan vì:

- Không thể kết nối tới API của nền tảng.
- Thông tin xác thực hết hạn hoặc thiếu quyền.
- Data source truy vấn không tìm thấy đối tượng phù hợp.
- Một giá trị được chấp nhận về kiểu dữ liệu nhưng không đáp ứng ràng buộc nghiệp vụ của nền tảng.

Do đó, validate và plan bổ sung cho nhau: validate kiểm tra cấu trúc cấu hình, còn plan đánh giá các thay đổi dự kiến dựa trên state và trạng thái có thể đọc từ hệ thống đích.

## 6. Xem trước thay đổi bằng terraform plan

Khi init và validate thành công, chạy:

~~~bash
terraform plan
~~~

**terraform plan** đánh giá cấu hình và tạo kế hoạch thay đổi để đưa hạ tầng về trạng thái mong muốn. Terraform sử dụng cấu hình, state hiện tại và thông tin đọc được từ provider để xác định resource nào cần tạo, cập nhật, thay thế hoặc xóa.

Với dự án mới chưa có state và chưa có bucket, kế hoạch dự kiến có một resource **random_id.suffix** và một resource **aws_s3_bucket.practice** cần được tạo. Trong output, dấu **+** biểu thị một resource sẽ được tạo. Kết quả cụ thể phụ thuộc vào cấu hình, provider và tài khoản đang sử dụng.

Một số ký hiệu thường gặp trong phần kế hoạch:

| Ký hiệu | Ý nghĩa |
|---|---|
| **+** | Tạo resource |
| **~** | Cập nhật resource tại chỗ |
| **-** | Xóa resource |
| **-/+** | Thay thế resource, thường gồm xóa và tạo lại |
| **<=** | Đọc data source |

Nếu plan báo **No changes**, Terraform không tìm thấy thay đổi cần thực hiện tại thời điểm lập kế hoạch. Điều đó có thể có nghĩa hạ tầng đã khớp cấu hình, hoặc cấu hình hiện tại không khai báo thêm resource cần tạo.

### 6.1. Đọc kết quả plan

Trước khi apply, cần kiểm tra:

- **Đúng tài khoản và region:** provider có đang trỏ tới môi trường dự kiến hay không.
- **Đúng resource:** tên và loại tài nguyên có đúng mục tiêu không.
- **Đúng thao tác:** resource nào được tạo, cập nhật, thay thế hoặc xóa.
- **Giá trị quan trọng:** CIDR, region, tên bucket, kích thước máy, quyền truy cập và các thuộc tính ảnh hưởng chi phí.
- **Thông tin chưa xác định:** giá trị nào chỉ được biết sau apply và có ảnh hưởng tới quyết định triển khai không.

Nếu kế hoạch chứa thao tác xóa hoặc thay thế ngoài dự kiến, dừng lại để kiểm tra cấu hình, state và dữ liệu đầu vào. Không nên apply chỉ vì lệnh plan kết thúc mà không báo lỗi.

### 6.2. Lưu kế hoạch vào tệp

Trong quy trình có review hoặc CI/CD, có thể lưu kế hoạch thành tệp:

~~~bash
terraform plan -out=tfplan
~~~

Tệp **tfplan** chứa kế hoạch đã tạo tại thời điểm chạy lệnh. Có thể đọc lại nội dung bằng:

~~~bash
terraform show tfplan
~~~

Kế hoạch đã lưu giúp bước apply thực thi đúng kế hoạch đã được xem xét, thay vì tự lập một kế hoạch mới. Tuy nhiên, plan file có thể chứa dữ liệu nhạy cảm hoặc giá trị đầu vào quan trọng. Không commit tệp plan vào repository và chỉ lưu trữ, truyền tải nó qua kênh có quyền truy cập phù hợp.

Một kế hoạch đã lưu cũng có thể không còn áp dụng được nếu state thay đổi sau khi plan được tạo. Khi Terraform báo kế hoạch đã cũ, hãy tạo plan mới và review lại.

## 7. Thực thi kế hoạch bằng terraform apply

Sau khi đã xem xét kế hoạch và xác nhận đúng môi trường, chạy:

~~~bash
terraform apply
~~~

Terraform tạo kế hoạch mới hoặc hiển thị kế hoạch cần thực thi, sau đó yêu cầu xác nhận. Với thao tác tạo tài nguyên, terminal thường hiển thị câu hỏi xác nhận tương tự:

~~~text
Do you want to perform these actions?
  Terraform will perform the actions described above.
  Only 'yes' will be accepted to approve.

  Enter a value:
~~~

Chỉ nhập **yes** khi kế hoạch đã được xem xét và phù hợp với mục tiêu. Nếu không muốn thực thi, nhập giá trị khác hoặc nhấn Ctrl+C để hủy.

Khi apply thành công:

1. Terraform Core điều phối các thao tác theo đồ thị phụ thuộc.
2. Provider gọi API của nền tảng để tạo hoặc cập nhật resource.
3. Terraform nhận kết quả và cập nhật state.
4. Các output được hiển thị ở cuối lần chạy.

Với ví dụ này, output **bucket_name** hiển thị tên bucket được tạo. Có thể truy vấn lại bằng:

~~~bash
terraform output
terraform output -raw bucket_name
~~~

### 7.1. Apply một kế hoạch đã lưu

Nếu trước đó đã chạy **terraform plan -out=tfplan** và đã review tệp đó, thực thi bằng:

~~~bash
terraform apply tfplan
~~~

Khi truyền tệp plan đã lưu, Terraform áp dụng đúng kế hoạch trong tệp và không hỏi xác nhận tương tác lần nữa. Vì vậy, việc review và phê duyệt phải diễn ra trước lệnh này. Tệp plan cần được bảo vệ như một artifact có thể chứa thông tin nhạy cảm.

### 7.2. Vì sao không nên mặc định dùng auto-approve?

Tùy chọn **-auto-approve** bỏ qua bước xác nhận tương tác:

~~~bash
terraform apply -auto-approve
~~~

Tùy chọn này có thể phù hợp trong pipeline đã có bước review, phê duyệt và kiểm soát quyền riêng. Trong lần thực hành đầu tiên hoặc khi chạy thủ công, nên giữ bước xác nhận để người vận hành kiểm tra kế hoạch trước khi thay đổi hạ tầng.

## 8. Theo dõi state và dọn dẹp tài nguyên thực hành

Với cấu hình chưa khai báo backend từ xa, Terraform dùng local backend và lưu state trong tệp **terraform.tfstate** ở thư mục làm việc. State ghi nhận liên kết giữa địa chỉ resource trong cấu hình và đối tượng thực tế, cùng dữ liệu cần thiết cho các lần plan/apply sau.

Có thể xem các resource đang được state quản lý bằng:

~~~bash
terraform state list
~~~

Với bài thực hành, danh sách dự kiến có:

~~~text
aws_s3_bucket.practice
random_id.suffix
~~~

Tên và địa chỉ có thể khác nếu cấu hình được thay đổi.

State có thể chứa thông tin nhạy cảm, kể cả khi một output được đánh dấu sensitive. Vì vậy:

- Không commit **terraform.tfstate** hoặc các tệp backup state.
- Không sửa state bằng trình soạn thảo văn bản.
- Giới hạn quyền đọc state và bảo vệ bản sao lưu.
- Với nhóm làm việc, dùng remote backend phù hợp và cơ chế khóa state nếu backend hỗ trợ.
- Chỉ một quy trình ghi state nên thực thi apply tại một thời điểm; khóa state giúp ngăn các lần ghi đồng thời ngoài ý muốn.

Sau khi học xong, xóa tài nguyên được tạo bằng:

~~~bash
terraform destroy
~~~

Terraform hiển thị kế hoạch xóa và yêu cầu xác nhận. Chỉ xác nhận nếu state và thư mục hiện tại đúng là môi trường thực hành. Sau khi xóa thành công, Terraform cập nhật state để không còn theo dõi các resource đã bị xóa.

Lệnh destroy chỉ tác động tới các resource Terraform đang quản lý trong state của root module và backend hiện tại. Trước khi chạy, hãy kiểm tra thư mục làm việc, backend và kế hoạch xóa. Không dùng state của môi trường dùng chung để thực hành lệnh này.

## 9. Quản lý tệp trong repository

Một dự án Terraform nên loại bỏ dữ liệu làm việc và state khỏi Git, đồng thời giữ lại cấu hình và lock file. Có thể tạo **.gitignore** như sau:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
*.tfvars
!*.tfvars.example
~~~

Các tệp thường được quản lý bằng Git:

- Các tệp cấu hình **.tf**.
- Tệp **.terraform.lock.hcl**.
- Tệp ví dụ biến không chứa bí mật, chẳng hạn **terraform.tfvars.example**.
- Tài liệu hướng dẫn và các kiểm thử cấu hình phù hợp.

Các tệp thường không đưa vào Git:

- Thư mục **.terraform/**.
- State và bản sao lưu state.
- Plan file đã lưu.
- Tệp biến có thể chứa thông tin nhạy cảm.
- Thông tin xác thực và secret.

Không nên bỏ qua **.terraform.lock.hcl** trong .gitignore. Lock file giúp các máy và pipeline dùng cùng lựa chọn phiên bản provider, giảm sự khác biệt do cài đặt provider ở những thời điểm khác nhau.

## 10. Quy trình chuẩn từ init đến apply

Luồng làm việc cơ bản cho một root module có thể ghi nhớ theo thứ tự:

~~~mermaid
flowchart TD
    A["Chuẩn bị Terraform CLI, credentials và HCL"] --> B["terraform init"]
    B --> C["terraform fmt"]
    C --> D["terraform validate"]
    D --> E["terraform plan"]
    E --> F{"Kế hoạch đúng và được duyệt?"}
    F -->|Không| G["Sửa cấu hình hoặc dữ liệu đầu vào"]
    G --> C
    F -->|Có| H["terraform apply"]
    H --> I["Kiểm tra output và state"]
    I --> J["Theo dõi drift / thay đổi tiếp theo"]
~~~

Có thể dùng các lệnh sau như một checklist khi làm việc trong thư mục dự án:

~~~bash
terraform init
terraform fmt -recursive
terraform validate
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
terraform output
terraform state list
~~~

Trong quy trình này, **fmt** có thể sửa tệp cấu hình; **validate** kiểm tra cấu trúc; **plan** dự báo tác động; **apply** thực thi thay đổi và ghi state. Thứ tự đó giúp phát hiện lỗi sớm và tạo điểm review rõ ràng trước khi hạ tầng bị thay đổi.

## 11. Lỗi thường gặp và cách xử lý

### Terraform không nhận diện lệnh

Terminal báo không tìm thấy **terraform**. Kiểm tra Terraform CLI đã cài đặt chưa, thư mục cài đặt có trong PATH không và terminal đã được mở lại sau khi cập nhật PATH chưa.

### Init không tải được provider

Lỗi có thể do mất kết nối mạng, proxy, DNS, registry không truy cập được hoặc cache plugin gặp vấn đề. Kiểm tra kết nối và cấu hình proxy trước. Không xóa lock file chỉ để thử vận may; lock file là dữ liệu khóa phiên bản của dự án.

### Provider không xác thực được

Kiểm tra profile đang dùng, phiên đăng nhập SSO, role được cấp và thời hạn của credential. Xác nhận provider đang dùng đúng region và tài khoản. Không đưa access key vào mã nguồn để khắc phục lỗi xác thực.

### Validate báo lỗi tham chiếu hoặc kiểu dữ liệu

Đọc thông báo lỗi và vị trí tệp, kiểm tra tên biến, địa chỉ resource, output và kiểu dữ liệu. Sau khi sửa, chạy lại **terraform fmt** và **terraform validate**.

### Plan báo thiếu quyền hoặc không tìm thấy tài nguyên

Plan cần provider đọc trạng thái thực tế và truy vấn các data source. Kiểm tra quyền đọc, quyền truy cập API, region, filter và thông tin xác thực. Validate thành công không có nghĩa API đã truy cập được.

### Apply thất bại giữa chừng

Một số thao tác có thể đã thành công trước khi thao tác khác thất bại. Terraform thường cập nhật state theo kết quả đã nhận được, vì vậy không nên xóa state hoặc tạo lại tài nguyên bằng tay ngay lập tức. Hãy chạy **terraform plan** để xem trạng thái hiện tại và xác định bước tiếp theo. Nếu cần can thiệp, phải kiểm tra đối tượng thực tế và state trước khi import, sửa cấu hình hoặc thực hiện thao tác phục hồi.

### Plan muốn thay thế hoặc xóa resource ngoài dự kiến

Kiểm tra thuộc tính thay đổi, cách provider đánh dấu thuộc tính cần thay thế, biến đầu vào và state. Không apply khi chưa hiểu lý do. Nếu tài nguyên đã thay đổi bên ngoài Terraform, cần đánh giá drift và quyết định có cập nhật cấu hình hay đưa hạ tầng về trạng thái mong muốn.

## 12. Từ quy trình thủ công đến CI/CD

Khi đưa Terraform vào CI/CD, có thể chia quy trình thành các giai đoạn:

1. **Format check:** chạy **terraform fmt -check -recursive** để phát hiện tệp chưa được chuẩn hóa.
2. **Validate:** chạy **terraform init** và **terraform validate** để kiểm tra cấu hình trong môi trường pipeline.
3. **Plan:** tạo plan artifact, lưu lại log và thông tin thay đổi cần review.
4. **Approval:** yêu cầu người có thẩm quyền xem xét kế hoạch, đặc biệt khi có thay đổi production hoặc thao tác xóa/thay thế.
5. **Apply:** chỉ áp dụng plan đã được phê duyệt, với quyền xác thực được cấp theo nguyên tắc tối thiểu.
6. **Record:** lưu log thực thi và kết quả theo chính sách của tổ chức.

Pipeline cần bảo vệ state và plan artifact, sử dụng remote backend có cơ chế khóa phù hợp, giới hạn quyền truy cập và tránh để nhiều job apply đồng thời vào cùng một state. Không đưa credential dài hạn vào log hoặc biến pipeline hiển thị công khai.

Các bước trên tạo nền tảng cho quy trình triển khai hạ tầng có kiểm soát. Khi dự án phát triển, có thể bổ sung kiểm thử module, kiểm tra chính sách, quét bảo mật, phát hiện drift và phê duyệt theo môi trường.

## 13. Ghi nhớ

- **terraform init** chuẩn bị thư mục làm việc, backend, module và provider.
- **terraform fmt** chuẩn hóa cách trình bày HCL.
- **terraform validate** kiểm tra cú pháp, cấu trúc và tính nhất quán của cấu hình.
- **terraform plan** cho biết Terraform dự kiến thay đổi những gì.
- **terraform apply** thực thi kế hoạch đã được xem xét và cập nhật state.

Hãy coi plan là điểm kiểm soát trước mỗi thay đổi hạ tầng. Đọc kỹ tài khoản, region, resource và thao tác dự kiến; chỉ apply khi hiểu tác động và có quyền thực hiện. Bảo vệ state, lock file và plan artifact đúng cách để những lần chạy tiếp theo có thể lặp lại một cách nhất quán.
