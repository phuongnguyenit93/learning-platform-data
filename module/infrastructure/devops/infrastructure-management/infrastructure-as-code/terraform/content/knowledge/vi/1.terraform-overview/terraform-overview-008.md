# Điều kiện tiên quyết và lộ trình thực hành Terraform an toàn

Terraform giúp mô tả hạ tầng bằng mã và đưa hạ tầng về trạng thái mong muốn một cách có thể lặp lại. Để sử dụng công cụ an toàn, người học cần hiểu cách Terraform đọc cấu hình HCL, gọi provider, xây dựng đồ thị phụ thuộc, lập kế hoạch thay đổi và lưu ánh xạ tài nguyên trong state. Quy trình thực hành cũng phải kiểm soát danh tính truy cập, backend, khóa state và bước phê duyệt trước khi áp dụng thay đổi.

Bài học này trình bày các kiến thức và công cụ cần chuẩn bị, sau đó hướng dẫn một lộ trình từ cấu hình đầu tiên đến quy trình làm việc nhóm có kiểm soát.

## 1. Kết quả cần đạt

Sau khi hoàn thành bài học, người học có thể:

- Giải thích vai trò của Terraform CLI, HCL, provider, resource, module, state và backend.
- Chuẩn bị môi trường thực hành với phiên bản công cụ, provider và thông tin xác thực được quản lý rõ ràng.
- Đọc kết quả `terraform plan`, nhận biết thao tác tạo, cập nhật, thay thế và xóa tài nguyên.
- Thực hiện quy trình `init`, `validate`, `plan`, review và `apply` có kiểm soát.
- Giải thích vì sao state cần được bảo vệ và khóa khi nhiều người cùng làm việc.
- Phát hiện drift, lựa chọn cách đồng bộ phù hợp và kiểm thử thay đổi trước khi triển khai.
- Đề xuất một pipeline CI/CD có bước kiểm tra, lưu plan an toàn và phê duyệt trước khi apply.

## 2. Kiến thức và công cụ cần chuẩn bị

### 2.1. Kiến thức nền tảng

Người học nên quen với dòng lệnh, thư mục và biến môi trường. Các thao tác như chuyển thư mục, đọc biến môi trường, quản lý tệp và xem mã thoát của lệnh sẽ xuất hiện thường xuyên khi làm việc với Terraform.

Hiểu biết cơ bản về JSON, YAML và cấu trúc dữ liệu cũng hữu ích vì HCL dùng các khối, thuộc tính, biểu thức, danh sách và map để mô tả cấu hình. Không cần thành thạo một ngôn ngữ lập trình, nhưng cần phân biệt được cấu hình khai báo với một chuỗi lệnh thủ tục: người viết mô tả trạng thái mong muốn, Terraform tính toán các thao tác cần thiết để tiến tới trạng thái đó.

Cuối cùng, cần có kiến thức nhập môn về hạ tầng mục tiêu. Ví dụ, khi quản lý mạng đám mây, người học nên biết subnet, định tuyến, tường lửa và vùng triển khai là gì. Khi quản lý máy chủ, cần hiểu máy, đĩa, địa chỉ mạng và quyền truy cập. Terraform không thay thế kiến thức về dịch vụ mà nó cấu hình.

### 2.2. Công cụ và tài khoản

Chuẩn bị các thành phần sau:

- **Terraform CLI:** cài đặt một phiên bản được tổ chức hoặc dự án hỗ trợ. Kiểm tra bằng `terraform version` và ghi rõ phiên bản tối thiểu trong cấu hình.
- **Trình soạn thảo:** dùng trình soạn thảo có hỗ trợ HCL, tô màu cú pháp và hiển thị lỗi định dạng.
- **Git:** lưu lịch sử thay đổi, review cấu hình qua pull request và quay lại phiên bản đã biết khi cần.
- **Provider cần dùng:** Terraform sẽ tải plugin provider khi chạy `terraform init`. Xác định đúng provider và nguồn phát hành trước khi sử dụng.
- **Tài khoản sandbox:** ưu tiên tài khoản hoặc project thử nghiệm có giới hạn quyền và ngân sách. Không bắt đầu bằng tài khoản production.
- **Thông tin xác thực:** dùng cơ chế đăng nhập của nền tảng, profile cục bộ hoặc danh tính ngắn hạn của CI. Không ghi access key, mật khẩu hay token trực tiếp vào file `.tf` hoặc Git.

Trước khi tạo tài nguyên, hãy kiểm tra danh tính hiện tại và phạm vi quyền của nó. Tài khoản thực hành chỉ nên có các quyền cần cho bài tập. Một lệnh apply có thể tạo tài nguyên tính phí, thay đổi kết nối mạng hoặc xóa dữ liệu; quyền rộng làm tăng hậu quả nếu cấu hình sai.

### 2.3. Kiểm soát phiên bản

Terraform CLI và provider là hai thành phần có phiên bản độc lập. Khai báo ràng buộc phiên bản giúp nhóm tránh việc mỗi máy tải một phiên bản không tương thích. Ví dụ sau minh họa cách khóa phạm vi Terraform và provider AWS; phiên bản cụ thể cần được chọn theo ma trận hỗ trợ của dự án:

```hcl
terraform {
  required_version = ">= 1.10.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Ràng buộc `~> 5.0` cho phép các bản phát hành tương thích trong nhánh 5.x theo quy tắc pessimistic constraint của Terraform. Sau lần khởi tạo, file `.terraform.lock.hcl` ghi lại phiên bản provider và checksum đã chọn. Nên đưa file này vào Git để các máy và pipeline dùng cùng bộ provider. Chỉ chạy `terraform init -upgrade` khi chủ động nâng cấp và đã review tác động.

## 3. Hiểu các thành phần trước khi triển khai

### 3.1. Cấu hình, provider và resource

File `.tf` chứa cấu hình HCL. Terraform đọc các file trong thư mục làm việc hiện tại như một cấu hình thống nhất. Provider là plugin giao tiếp với một nền tảng hoặc dịch vụ, chẳng hạn AWS, Azure, Google Cloud hay một API khác. Resource mô tả một đối tượng mà provider có thể quản lý, chẳng hạn mạng, máy ảo, bucket hoặc bản ghi DNS.

Ví dụ rút gọn dưới đây mô tả một bucket lưu log và bật các biện pháp cơ bản để hạn chế truy cập công khai, bật versioning và mã hóa phía máy chủ. Đây là ví dụ học tập; tên bucket phải duy nhất và người học cần dùng tài khoản sandbox trước khi apply.

```hcl
variable "aws_region" {
  type        = string
  description = "Region triển khai tài nguyên"
  default     = "ap-southeast-1"
}

variable "bucket_name" {
  type        = string
  description = "Tên bucket duy nhất trong phạm vi toàn cầu"
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  tags = {
    Purpose     = "application-logs"
    Environment = "sandbox"
  }
}

resource "aws_s3_bucket_public_access_block" "logs" {
  bucket                  = aws_s3_bucket.logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "logs" {
  bucket = aws_s3_bucket.logs.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
```

Trong ví dụ, `aws_s3_bucket` là loại resource, còn `logs` là tên định danh cục bộ trong cấu hình. Biểu thức `aws_s3_bucket.logs.id` tham chiếu đến bucket được khai báo ở resource đầu tiên. Terraform hiểu tham chiếu này và tạo quan hệ phụ thuộc giữa các resource liên quan.

### 3.2. Data source, biến và output

Resource biểu diễn đối tượng Terraform quản lý vòng đời. Data source dùng để đọc thông tin của đối tượng đã tồn tại hoặc thông tin do provider cung cấp mà cấu hình hiện tại không sở hữu. Dùng data source khi cần tra cứu, ví dụ lấy ID của một mạng có sẵn để gắn tài nguyên mới vào đó.

Input variable giúp tái sử dụng cấu hình với các giá trị khác nhau theo môi trường. Output công bố một giá trị có ích từ module, chẳng hạn ID mạng hoặc địa chỉ dịch vụ. Nên khai báo `type`, `description` và validation khi có thể để phát hiện đầu vào không hợp lệ sớm. Giá trị nhạy cảm có thể được đánh dấu `sensitive = true` để hạn chế hiển thị trong một số đầu ra, nhưng điều đó không tự mã hóa state hay biến giá trị thành bí mật an toàn.

### 3.3. Module

Module là tập hợp các file Terraform được quản lý cùng nhau. Thư mục đang chạy lệnh Terraform là root module; các module được gọi từ đó là child module. Module giúp đóng gói một nhóm tài nguyên thành giao diện gồm input variable và output.

```hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}
```

Bắt đầu với module khi có một nhóm cấu hình có ranh giới rõ ràng hoặc cần tái sử dụng. Đặt tên input và output dễ hiểu, mô tả rõ điều kiện đầu vào và tránh tạo module chỉ để bọc một resource mà không mang lại giá trị. Với module lấy từ registry hoặc Git, nên ghim phiên bản hoặc revision đã review để lần chạy sau không âm thầm nhận nội dung mới.

### 3.4. Đồ thị phụ thuộc

Từ các tham chiếu giữa resource, Terraform xây dựng đồ thị phụ thuộc để xác định thứ tự thực hiện. Nếu một resource dùng ID của resource khác, Terraform thường suy ra quan hệ đó tự động. `depends_on` dành cho trường hợp có phụ thuộc thực tế nhưng không thể hiện qua một tham chiếu dữ liệu trực tiếp; dùng quá nhiều có thể làm đồ thị khó hiểu và giảm khả năng thực hiện song song.

Khi tạo, Terraform thường xử lý resource phụ thuộc trước rồi mới xử lý resource sử dụng nó. Khi xóa, thứ tự được đảo ngược để tránh xóa đối tượng nền tảng khi đối tượng phụ thuộc vẫn còn. Nếu đồ thị có chu trình, Terraform không thể xác định thứ tự hợp lệ và sẽ báo lỗi. Khi gặp lỗi này, hãy xem lại ranh giới tài nguyên và các tham chiếu thay vì thêm `depends_on` một cách tùy tiện.

## 4. Chuẩn bị một dự án thực hành

Mỗi bài thực hành nên có một thư mục làm việc riêng, một mục tiêu rõ ràng và một môi trường đích đã xác định. Một cấu trúc đơn giản có thể gồm:

```text
terraform-lab/
  versions.tf
  providers.tf
  variables.tf
  main.tf
  outputs.tf
  terraform.tfvars.example
  .gitignore
```

Tách file theo trách nhiệm giúp người đọc tìm cấu hình dễ hơn, nhưng Terraform không yêu cầu một tên file cụ thể cho resource. Các file `.tf` trong cùng thư mục được ghép thành một cấu hình. Khi dự án lớn lên, có thể bổ sung thư mục `modules/`, tài liệu README và cấu hình riêng cho từng môi trường.

Không commit thư mục `.terraform/`, state cục bộ, file plan, crash log hoặc file biến có chứa bí mật. Một `.gitignore` cơ bản có thể là:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
*.tfvars
!terraform.tfvars.example
override.tf
override.tf.json
*_override.tf
*_override.tf.json
```

File `.terraform.lock.hcl` nên được commit. File `terraform.tfvars.example` chỉ chứa giá trị mẫu không nhạy cảm; mỗi môi trường cung cấp giá trị thực qua cơ chế quản lý biến và bí mật phù hợp.

## 5. Quy trình thực hành an toàn

### Bước 1: Xác nhận thư mục, phiên bản và danh tính

Chuyển vào đúng thư mục root module. Kiểm tra `terraform version`, tài khoản hoặc role đang đăng nhập và môi trường đích. Xác nhận region, project, subscription hoặc account ID trước khi chạy lệnh có thể thay đổi hạ tầng. Không dựa vào tên profile hay tên thư mục để suy đoán tài khoản hiện tại.

### Bước 2: Định dạng, khởi tạo và xác thực cấu hình

```bash
terraform fmt -check -recursive
terraform init
terraform validate
```

`terraform fmt` chuẩn hóa định dạng HCL. Dùng `terraform fmt -recursive` để tự sửa định dạng trong các thư mục con; dùng `-check` trong CI để kiểm tra mà không ghi sửa file. `terraform init` tải provider, module cần thiết và khởi tạo backend. `terraform validate` kiểm tra cấu trúc và kiểu dữ liệu của cấu hình sau khi các thành phần cần thiết đã được khởi tạo.

Nếu `init` báo lỗi xác thực backend, hãy kiểm tra danh tính, quyền truy cập và cấu hình backend. Nếu `validate` báo lỗi tham chiếu hoặc kiểu dữ liệu, sửa cấu hình rồi chạy lại. Không bỏ qua lỗi để tiếp tục sang apply.

### Bước 3: Tạo và đọc plan

```bash
terraform plan -out=tfplan
terraform show tfplan
```

Plan là bản dự kiến các thao tác Terraform sẽ thực hiện sau khi so sánh cấu hình, state và thông tin đọc từ hệ thống đích. File plan được lưu bằng `-out` để có thể review rồi áp dụng đúng kế hoạch đó. Trước khi chấp thuận, hãy kiểm tra:

- Đúng tài khoản, vùng và môi trường mục tiêu hay chưa.
- Có resource nào bị xóa hoặc thay thế hay không. Ký hiệu `-/+` thường cho biết resource sẽ bị thay thế; việc thay thế có thể gây gián đoạn hoặc mất dữ liệu.
- Có thay đổi nào mở quyền truy cập mạng, thay đổi IAM, xóa volume, database hoặc bucket hay không.
- Các giá trị thay đổi có phù hợp với yêu cầu và phạm vi của pull request hay không.
- Có thuộc tính nào hiện `known after apply` vì chỉ xác định được khi tạo tài nguyên hay không.

Không giả định rằng plan không có lỗi đồng nghĩa với thay đổi an toàn. Plan cho biết Terraform dự định làm gì; người review vẫn phải đánh giá ảnh hưởng đến dịch vụ và dữ liệu. Một số giá trị nhạy cảm có thể bị che trong màn hình nhưng vẫn nằm trong state hoặc file plan, vì vậy cần bảo vệ cả hai.

### Bước 4: Áp dụng đúng plan đã review

Khi plan đã được review và người có thẩm quyền chấp thuận, áp dụng file plan đã lưu:

```bash
terraform apply tfplan
```

Không dùng `-auto-approve` trong quy trình production thiếu bước phê duyệt độc lập. Nếu cấu hình, state hoặc môi trường thay đổi sau lúc tạo plan, Terraform có thể từ chối áp dụng plan cũ; khi đó cần tạo plan mới và review lại. Không dùng một file plan cũ cho môi trường khác hoặc commit nó vào repository.

### Bước 5: Xác minh sau triển khai

Sau apply, kiểm tra kết quả từ cả Terraform và nền tảng đích. Xác nhận resource ở đúng trạng thái, quyền truy cập phù hợp, ứng dụng hoạt động và các chỉ số vận hành không có dấu hiệu bất thường. Output của Terraform hữu ích cho việc tra cứu, nhưng không thay thế kiểm thử chức năng của dịch vụ.

Quy trình tổng quát có thể hình dung như sau:

```mermaid
flowchart TD
  A[Chuẩn bị cấu hình và môi trường] --> B[fmt, init, validate]
  B --> C[Tạo plan]
  C --> D{Review thay đổi}
  D -- Cần chỉnh sửa --> A
  D -- Đã phê duyệt --> E[Apply plan đã lưu]
  E --> F[Xác minh hạ tầng và ứng dụng]
  F --> G[Theo dõi drift]
```

## 6. State, backend và khóa

### 6.1. State lưu điều gì?

State là dữ liệu Terraform dùng để ánh xạ các địa chỉ resource trong cấu hình với các đối tượng thực tế mà provider quản lý. State còn lưu metadata và một số thuộc tính cần thiết cho lần lập kế hoạch tiếp theo. Vì vậy state là thành phần quan trọng của hệ thống triển khai, không phải file tạm có thể tùy ý xóa hoặc sửa.

State có thể chứa thông tin nhạy cảm, kể cả thuộc tính của resource được đánh dấu `sensitive`. Cờ `sensitive` chủ yếu kiểm soát cách một số giá trị được hiển thị; nó không đảm bảo bí mật được loại khỏi state. Hạn chế quyền đọc state, mã hóa nơi lưu trữ, bật lịch sử phiên bản và quy định thời gian lưu giữ phù hợp.

### 6.2. Vì sao nhóm cần remote backend?

State cục bộ phù hợp với bài tập đơn máy và môi trường dùng thử. Khi nhiều người hoặc pipeline cùng quản lý một môi trường, nên dùng remote backend được hỗ trợ để mọi lần chạy cùng đọc và cập nhật một state dùng chung. Backend thường cung cấp lưu trữ tập trung, kiểm soát truy cập và cơ chế khóa.

Ví dụ dưới đây minh họa backend S3 với mã hóa và khóa bằng lock file. Bucket lưu state phải được tạo và bảo vệ trước; tên bucket, key và region cần được thay bằng giá trị của môi trường. Cấu hình backend được khởi tạo trong `terraform init` và không thể tham chiếu input variable như cấu hình provider thông thường.

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "sandbox/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Với backend S3, `use_lockfile` yêu cầu phiên bản Terraform hỗ trợ cơ chế này. Backend khác có cấu hình khóa riêng; cần làm theo tài liệu của backend đang dùng và không tắt khóa để né lỗi tranh chấp. Bucket state nên bật versioning, mã hóa, chính sách truy cập tối thiểu và cơ chế khôi phục phù hợp. Quyền đọc hoặc ghi state chỉ cấp cho danh tính thực sự cần thiết.

### 6.3. Khóa state và thao tác đồng thời

Khóa state ngăn hai tiến trình cùng ghi lên một state trong lúc thực hiện thao tác có thể làm thay đổi state. Nếu lệnh báo state đang bị khóa, hãy xác minh có tiến trình hợp lệ nào đang chạy và chờ tiến trình đó hoàn tất. Không xóa lock hoặc dùng `force-unlock` chỉ để làm lệnh tiếp tục; chỉ cân nhắc gỡ khóa khi đã xác minh tiến trình giữ khóa không còn hoạt động và thực hiện theo quy trình vận hành của nhóm.

Workspace có thể giúp quản lý nhiều state cho cùng một cấu hình, nhưng không tự tạo ranh giới bảo mật. Với production và sandbox, nên cân nhắc tách tài khoản, quyền, backend key và pipeline. Không dựa riêng vào workspace để ngăn một người có quyền rộng tác động nhầm môi trường.

## 7. Phát hiện và xử lý drift

Drift xảy ra khi hạ tầng thực tế khác với trạng thái mà cấu hình và state mô tả. Nguyên nhân thường gặp là thay đổi thủ công trên console, một công cụ khác chỉnh sửa resource, hoặc thay đổi ngoài quy trình Terraform.

Chạy `terraform plan` định kỳ hoặc trước mỗi lần triển khai để Terraform đọc trạng thái thực tế và chỉ ra khác biệt. Khi thấy drift, trước tiên xác định thay đổi có chủ đích hay là thao tác ngoài quy trình:

- Nếu thay đổi thủ công là không mong muốn, cập nhật hoặc apply cấu hình để đưa hạ tầng về trạng thái đã khai báo, sau khi đánh giá tác động.
- Nếu thay đổi thủ công là quyết định kiến trúc đã được chấp thuận, cập nhật cấu hình để phản ánh trạng thái mong muốn rồi review plan.
- Nếu resource có sẵn cần được Terraform quản lý, dùng quy trình import phù hợp, sau đó viết cấu hình tương ứng và xác minh plan trước khi apply.
- Nếu cần cập nhật state theo thông tin đang có ở hệ thống đích mà không thay đổi hạ tầng, xem xét `terraform plan -refresh-only`; chỉ chạy `terraform apply -refresh-only` sau khi review kết quả.

Không sửa state bằng trình soạn thảo văn bản. Các lệnh `terraform state` có thể thay đổi ánh xạ và gây ảnh hưởng lớn nếu dùng sai địa chỉ. Trước thao tác sửa state, cần có bản sao lưu phù hợp, xác định đúng backend và thực hiện theo quy trình thay đổi được review.

## 8. Kiểm thử và đánh giá thay đổi

Kiểm thử Terraform nên diễn ra ở nhiều lớp:

1. **Kiểm tra cú pháp và định dạng:** chạy `terraform fmt -check` và `terraform validate` để phát hiện lỗi cơ bản.
2. **Review plan:** kiểm tra resource sẽ thay đổi, thay thế hoặc bị xóa; đối chiếu với mục tiêu của thay đổi.
3. **Kiểm tra chính sách và bảo mật:** dùng công cụ kiểm tra cấu hình hoặc policy as code để phát hiện quyền quá rộng, cổng công khai, mã hóa bị thiếu và cấu hình không phù hợp chuẩn nội bộ.
4. **Kiểm thử trong sandbox:** triển khai vào môi trường biệt lập, xác minh kết quả và dọn tài nguyên theo kế hoạch.
5. **Kiểm thử module:** với phiên bản Terraform hỗ trợ, có thể dùng `terraform test` để kiểm tra hành vi module. Một số test tạo tài nguyên thật, vì vậy cần provider, quyền và môi trường thử nghiệm được kiểm soát.

Không coi một plan thành công là bằng chứng đầy đủ cho tính đúng đắn của hệ thống. Cần kiểm tra các yêu cầu phi chức năng như bảo mật, khả năng khôi phục, chi phí, tính sẵn sàng và tác động khi thay thế resource. Với tài nguyên lưu dữ liệu, đặc biệt chú ý chính sách xóa, backup, retention và khả năng phục hồi.

## 9. Tích hợp Terraform vào CI/CD

Một pipeline phổ biến tách kiểm tra và áp dụng thành các giai đoạn rõ ràng:

- **Pull request:** kiểm tra định dạng, khởi tạo provider đã khóa, validate, chạy kiểm tra bảo mật/chính sách và tạo plan cho đúng môi trường.
- **Review:** đính kèm bản tóm tắt plan dưới dạng artifact được bảo vệ; reviewer kiểm tra thay đổi và yêu cầu chỉnh sửa nếu có thao tác ngoài phạm vi.
- **Apply:** chỉ pipeline từ nhánh được bảo vệ mới được áp dụng plan đã duyệt. Có bước phê duyệt phù hợp với mức độ rủi ro của môi trường.
- **Sau triển khai:** xác minh kết quả, lưu log triển khai và theo dõi drift hoặc lỗi vận hành.

CI nên dùng danh tính ngắn hạn, chẳng hạn cơ chế federation/OIDC của nền tảng đám mây, thay vì lưu access key dài hạn trong biến pipeline. Quyền của job plan nên đủ để đọc thông tin cần thiết; quyền apply chỉ cấp cho job và môi trường được bảo vệ. Artifact plan cần giới hạn người truy cập và thời gian lưu vì có thể chứa dữ liệu nhạy cảm.

Các pipeline cùng tác động một state cần được tuần tự hóa hoặc dựa vào khóa backend. Khóa backend bảo vệ state ở tầng Terraform; giới hạn concurrency trong CI còn giúp tránh hai quy trình cạnh tranh, gây khó khăn cho việc review và vận hành. Không tự động apply mọi thay đổi chỉ vì pipeline xanh: production thường cần phê duyệt dựa trên nội dung plan.

## 10. Những lỗi thường gặp khi mới thực hành

| Tình huống | Hệ quả | Cách phòng tránh |
|---|---|---|
| Không ghim phiên bản CLI/provider | Máy khác nhau có thể tạo plan khác nhau | Khai báo `required_version`, `required_providers` và commit `.terraform.lock.hcl` |
| Commit state hoặc file biến chứa bí mật | Lộ dữ liệu nhạy cảm và thông tin hạ tầng | Dùng remote backend, `.gitignore`, secret manager và quyền truy cập tối thiểu |
| Apply mà không đọc plan | Có thể xóa, thay thế hoặc mở quyền ngoài dự kiến | Lưu plan, review từng thay đổi và yêu cầu phê duyệt phù hợp |
| Dùng state cục bộ trong nhóm | Mỗi người có thể có một ánh xạ khác nhau | Dùng remote backend và bật khóa |
| Tắt khóa hoặc gỡ khóa tùy tiện | Có nguy cơ ghi đè state hoặc làm hỏng ánh xạ | Xác minh tiến trình giữ khóa và tuân thủ quy trình backend |
| Dùng `-target` như quy trình triển khai thông thường | Có thể tạo ra trạng thái chỉ được cập nhật một phần | Chỉ dùng trong tình huống khôi phục có chủ đích; sau đó chạy plan đầy đủ |
| Dùng `-auto-approve` cho production | Bỏ qua cơ hội review thay đổi | Đặt approval gate và apply plan đã duyệt |
| Thay đổi tài nguyên thủ công mà không cập nhật cấu hình | Tạo drift và làm plan tiếp theo khó dự đoán | Ghi nhận thay đổi, cập nhật code hoặc hoàn nguyên có kiểm soát |

## 11. Lộ trình thực hành đề xuất

Có thể học theo các chặng tăng dần độ phức tạp sau:

| Chặng | Nội dung thực hành | Bằng chứng hoàn thành |
|---|---|---|
| 1. Làm quen HCL | Khai báo biến, local value, output và một resource trong sandbox | Cấu hình định dạng đúng, `init` và `validate` thành công |
| 2. Hiểu plan và dependency | Tạo nhiều resource có tham chiếu, đọc thứ tự tạo và xóa | Giải thích được vì sao Terraform chọn thứ tự thực hiện |
| 3. Tái sử dụng | Tách một nhóm resource thành module có input/output rõ ràng | Root module gọi được child module và nhận output mong muốn |
| 4. Quản lý state | Chuyển bài tập sang remote backend, bật versioning và khóa | Nhiều người dùng chung state mà không ghi đồng thời |
| 5. Xử lý drift và kiểm thử | Tạo một thay đổi có kiểm soát ngoài Terraform, phát hiện và xử lý | Giải thích được plan và cách đưa code/state về trạng thái nhất quán |
| 6. Tự động hóa | Tạo pipeline PR plan, review và apply có phê duyệt | Pipeline dùng quyền tối thiểu, artifact được bảo vệ và có log |

Ở mỗi chặng, hãy ghi lại mục tiêu, môi trường, lệnh đã chạy, plan trước khi apply và kết quả xác minh. Khi kết thúc bài tập, kiểm tra tài nguyên còn tồn tại và xóa những tài nguyên thử nghiệm không cần giữ. Đối với tài nguyên có dữ liệu, phải xác định rõ chính sách backup và xóa trước khi tạo.

## 12. Checklist trước khi apply

Trước mỗi lần áp dụng thay đổi, hãy tự kiểm tra:

- [ ] Tôi đang ở đúng thư mục root module và đúng phiên bản Terraform.
- [ ] Provider, module và file lock được quản lý trong Git.
- [ ] Danh tính hiện tại, tài khoản, region và môi trường đích đã được xác minh.
- [ ] Quyền truy cập đủ dùng và không rộng hơn yêu cầu.
- [ ] State được lưu ở backend phù hợp, có kiểm soát truy cập và khóa khi làm việc nhóm.
- [ ] `terraform fmt` và `terraform validate` đã đạt.
- [ ] Tôi đã đọc plan và hiểu mọi thao tác tạo, cập nhật, thay thế hoặc xóa.
- [ ] Các thay đổi nhạy cảm về mạng, IAM, dữ liệu và chi phí đã được review.
- [ ] Plan được lưu và bảo vệ; người có thẩm quyền đã chấp thuận nếu môi trường yêu cầu.
- [ ] Có phương án xác minh sau triển khai và xử lý khi kết quả khác dự kiến.

## 13. Tự đánh giá

Người học có thể tự kiểm tra mức độ hiểu bài bằng cách trả lời các câu hỏi sau:

1. Vì sao provider và resource là hai khái niệm khác nhau?
2. Terraform suy ra dependency từ biểu thức tham chiếu như thế nào? Khi nào mới cần `depends_on`?
3. Vì sao `.terraform.lock.hcl` nên được commit nhưng state thường không được commit?
4. Một plan hiển thị resource sẽ bị thay thế. Bạn cần kiểm tra những tác động nào trước khi apply?
5. Remote backend và state locking giải quyết những vấn đề gì khi nhiều người cùng làm việc?
6. Bạn sẽ điều tra drift như thế nào nếu một thay đổi trên console không xuất hiện trong cấu hình?
7. Vì sao pipeline production nên tách bước tạo plan, review và apply?

Có thể xem là sẵn sàng cho bài thực hành tiếp theo khi người học tự chuẩn bị được môi trường sandbox, giải thích được nội dung plan, bảo vệ được state và trình bày được cách phê duyệt một thay đổi trước khi apply.
