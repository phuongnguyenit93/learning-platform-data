# Thực hành kiểm tra, xem trước, áp dụng và xác minh trong môi trường tách biệt

Một quy trình Infrastructure as Code (IaC) đáng tin cậy cần đi qua nhiều bước: kiểm tra mã, xem trước thay đổi, áp dụng vào môi trường phù hợp và xác minh kết quả trên nền tảng thực tế. Lệnh terraform apply thành công chỉ cho biết provider đã hoàn tất các thao tác mà công cụ yêu cầu; nó chưa chứng minh rằng tài nguyên nằm đúng môi trường, kết nối hoạt động hoặc ứng dụng đáp ứng yêu cầu.

Bài thực hành này xây dựng một vòng đời triển khai có thể lặp lại trong môi trường thử nghiệm tách biệt. Người học sẽ xác nhận danh tính và phạm vi, kiểm tra cấu hình, tạo plan, rà soát thay đổi, apply đúng plan đã xem, kiểm tra tài nguyên qua API và hành vi đọc/ghi, đánh giá trạng thái sau triển khai rồi thu hồi môi trường. Mục tiêu là hình thành thói quen dựa trên bằng chứng ở từng bước và giữ cho thao tác thử nghiệm không tác động đến production.

## 1. Mục tiêu và kết quả cần đạt

Sau bài thực hành, người học có thể:

- Chuẩn bị một account/project, backend và danh tính dành riêng cho kiểm thử.
- Xác nhận công cụ đang thao tác đúng account, region, workspace và state.
- Chạy format, validate, test và policy checks trước khi tạo tài nguyên.
- Tạo saved plan và phân biệt create, update, replace, delete.
- Phát hiện thay đổi ngoài dự kiến trước khi apply.
- Áp dụng đúng plan đã được rà soát.
- Kiểm tra cấu hình tài nguyên qua API và xác minh luồng hoạt động thực tế.
- Chạy plan lần hai để kiểm tra tính hội tụ.
- Thu hồi tài nguyên, xác minh cleanup và lưu bằng chứng.

Kết quả mong đợi là một lần chạy có thể truy vết từ commit và đầu vào đến plan, danh tính thực thi, tài nguyên được tạo, kết quả kiểm tra và trạng thái cleanup.

## 2. Phạm vi và giả định của phòng thực hành

Ví dụ sử dụng Terraform và AWS S3 để minh họa một tài nguyên có thể kiểm tra qua control plane API và thao tác dữ liệu. Có thể thay bằng dịch vụ tương đương trên cloud khác, nhưng cần giữ nguyên nguyên tắc cô lập và xác minh.

Môi trường cần có:

- Một AWS account dành cho sandbox hoặc một account thử nghiệm được phê duyệt.
- Một region được phép sử dụng.
- Danh tính tạm thời có quyền giới hạn để tạo, đọc và xóa tài nguyên của bài thực hành.
- Terraform CLI và AWS CLI đã cài đặt.
- Provider và module được cố định phiên bản trong repository.
- Một backend/state key riêng cho bài thực hành nếu dùng remote state.
- Ngân sách hoặc giới hạn chi phí phù hợp với tài nguyên thử nghiệm.

Không dùng production account, production backend, production credentials hoặc dữ liệu thật. Không dùng workspace Terraform như ranh giới bảo mật duy nhất: cần kiểm tra account/project và backend riêng. Nếu tổ chức chỉ cho phép thực hành trong môi trường mô phỏng, hãy thay bước gọi cloud API bằng API giả lập hoặc môi trường local tương đương.

## 3. Chuẩn bị danh tính và môi trường tách biệt

Trước khi chạy Terraform, xác nhận danh tính của công cụ:

~~~bash
aws sts get-caller-identity
aws configure list
terraform version
~~~

Đối chiếu account ID, role hoặc principal, region và phiên bản công cụ với thông tin sandbox đã được cấp. Không tiếp tục nếu CLI đang dùng profile hoặc role production.

Với pipeline, ưu tiên thông tin xác thực ngắn hạn qua OIDC/workload identity. Với thao tác thủ công, dùng SSO hoặc role session có thời hạn. Không ghi access key, secret key hoặc session token vào file .tf, .tfvars, shell script hay repository.

Danh tính thử nghiệm chỉ nên có quyền cần cho bài thực hành. Nếu bài tạo bucket, role cần quyền quản lý bucket trong phạm vi sandbox; không cấp quyền quản trị toàn account chỉ để tránh lỗi permission.

## 4. Tách state và khóa phạm vi triển khai

State liên kết địa chỉ resource trong cấu hình với tài nguyên thật. Dùng state riêng giúp lần thực hành không ảnh hưởng đến môi trường khác.

Trước khi init, xác định:

- Backend và bucket/container lưu state.
- State key hoặc đường dẫn riêng cho bài thực hành.
- Workspace hoặc environment label.
- Cơ chế khóa state nếu backend hỗ trợ.
- Quyền đọc/ghi state của danh tính thực thi.
- Chính sách backup, versioning và retention.

Ví dụ một state key dành riêng:

~~~text
training/iac-lab/foundational-practice-004/terraform.tfstate
~~~

Backend nên được cấu hình qua file cấu hình không chứa secret hoặc qua cơ chế credential của SDK. Nếu dùng local backend cho một bài thực hành cá nhân, hãy bảo đảm state không được commit và thư mục chứa state nằm ngoài nơi chia sẻ công khai.

Không xóa state thủ công khi chưa xác minh tài nguyên. Sau destroy, state có thể vẫn tồn tại nhưng không còn resource được quản lý; việc lưu giữ hoặc xóa state tuân theo chính sách backend và quy trình của nhóm.

## 5. Tổ chức thư mục thực hành

Một cấu trúc đơn giản:

~~~text
iac-lab/
├── versions.tf
├── provider.tf
├── variables.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars.example
├── .terraform.lock.hcl
└── tests/
    └── checks.tftest.hcl
~~~

Không commit terraform.tfstate, file plan, credential hoặc file biến chứa secret. Có thể thêm các đường dẫn này vào .gitignore theo chính sách repository:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
terraform.tfvars
~~~

.terraform.lock.hcl nên được commit để cố định provider selection và checksum. Không đưa thư mục .terraform/ hoặc state cục bộ vào repository.

## 6. Khai báo hạ tầng mẫu có kiểm tra account

Ví dụ sau tạo một S3 bucket riêng, bật mã hóa phía server và chặn public access. Bucket được đặt tên duy nhất bằng random_id. Precondition kiểm tra account hiện tại có khớp account sandbox được khai báo hay không.

versions.tf:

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
      version = "~> 3.6"
    }
  }
}
~~~

provider.tf:

~~~hcl
provider "aws" {
  region = var.aws_region
}

data "aws_caller_identity" "current" {}

resource "random_id" "suffix" {
  byte_length = 4
}
~~~

variables.tf:

~~~hcl
variable "aws_region" {
  description = "AWS region dành cho sandbox"
  type        = string
}

variable "sandbox_account_id" {
  description = "Account ID được phê duyệt cho bài thực hành"
  type        = string
}

variable "owner" {
  description = "Nhóm chịu trách nhiệm tài nguyên thử nghiệm"
  type        = string
}
~~~

main.tf:

~~~hcl
resource "aws_s3_bucket" "lab" {
  bucket = format("iac-lab-%s", random_id.suffix.hex)

  tags = {
    Name        = "iac-foundational-practice"
    Environment = "sandbox"
    Owner       = var.owner
    ManagedBy   = "terraform"
    Exercise    = "foundational-practice-004"
  }

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.sandbox_account_id
      error_message = "The active AWS account is not the approved sandbox account."
    }
  }
}

resource "aws_s3_bucket_public_access_block" "lab" {
  bucket = aws_s3_bucket.lab.id

  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "lab" {
  bucket = aws_s3_bucket.lab.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
~~~

outputs.tf:

~~~hcl
output "bucket_name" {
  description = "Tên bucket thử nghiệm"
  value       = aws_s3_bucket.lab.bucket
}

output "bucket_arn" {
  description = "ARN của bucket thử nghiệm"
  value       = aws_s3_bucket.lab.arn
}
~~~

terraform.tfvars.example:

~~~hcl
aws_region         = "ap-southeast-1"
sandbox_account_id = "111122223333"
owner              = "platform-training"
~~~

Thay account ID bằng giá trị sandbox được cấp. File .example không chứa credential. Có thể truyền giá trị qua biến pipeline hoặc file tfvars riêng được quản lý phù hợp.

Precondition là lớp bảo vệ bổ sung. Nó không thay thế xác nhận account trước khi chạy và không bảo đảm mọi tài nguyên trong cấu hình đều được giới hạn vào sandbox.

## 7. Kiểm tra mã trước khi khởi tạo

Chạy format và validate:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
~~~

terraform fmt -check phát hiện định dạng chưa chuẩn mà không sửa file. terraform init -backend=false tải và khởi tạo provider/module cần thiết nhưng không khởi tạo backend đã khai báo. Sau khi cấu hình hợp lệ, pipeline hoặc người vận hành mới init với backend dành riêng cho sandbox.

Nếu repository có unit test, Terraform test, policy as code hoặc security scanning, hãy chạy chúng trước khi tạo tài nguyên. Kiểm tra ít nhất:

- Không có public access ngoài ý muốn.
- Có mã hóa theo yêu cầu.
- Có tag owner, environment và mục đích.
- Provider và module dùng phiên bản được phép.
- Không có secret viết trực tiếp trong mã hoặc biến.
- Tài nguyên nằm trong region và account được chấp thuận.

Không tiếp tục nếu format, validate, test hoặc policy check thất bại. Cần hiểu lỗi và sửa cấu hình trước khi truy cập backend hoặc gọi API tạo tài nguyên.

## 8. Khởi tạo backend và xác nhận state

Sau khi kiểm tra mã, khởi tạo Terraform với backend test:

~~~bash
terraform init -backend-config=backend-sandbox.hcl
terraform workspace show
terraform state list
~~~

File backend-sandbox.hcl chỉ chứa cấu hình không bí mật như bucket, key, region hoặc tên container tùy backend. Credential cần được cấp qua danh tính của CLI/SDK.

Xác minh:

- Backend đang trỏ đến vị trí dành riêng cho sandbox.
- State key không trùng với môi trường khác.
- Workspace là workspace dự kiến.
- State không chứa tài nguyên production hoặc tài nguyên của bài thực hành khác.
- Cơ chế khóa state hoạt động khi có nhiều tiến trình.

Nếu state key đã có tài nguyên ngoài dự kiến, dừng và xác minh nguồn gốc trước khi plan. Không đổi key hoặc xóa state chỉ để làm cho lần chạy bắt đầu từ trạng thái trống.

## 9. Xem trước thay đổi bằng plan

Tạo saved plan:

~~~bash
terraform plan -var-file="sandbox.tfvars" -out="sandbox.tfplan"
~~~

Đọc plan:

~~~bash
terraform show sandbox.tfplan
~~~

Plan cần thể hiện các resource dự kiến tạo và không có thao tác xóa hoặc thay thế ngoài phạm vi. Với ví dụ này, thường sẽ có bucket, public access block và encryption configuration được tạo mới.

Trước khi chấp nhận plan, kiểm tra:

1. Account, region, backend và workspace đúng sandbox.
2. Tên bucket và tag thể hiện rõ đây là tài nguyên thử nghiệm.
3. Không có tài nguyên ngoài bài thực hành bị sửa hoặc xóa.
4. Public access block được bật đầy đủ.
5. Server-side encryption được cấu hình.
6. Không có secret hoặc giá trị nhạy cảm bị lộ trong plan.
7. Quota, ngân sách và thời gian tồn tại phù hợp.

Nếu plan chứa replacement hoặc delete hoặc thay đổi quyền ngoài dự kiến, không apply. Hãy xác định nguyên nhân, kiểm tra state và cấu hình rồi tạo plan mới.

Saved plan là artifact nhạy cảm. Lưu ở nơi có phân quyền, gắn với commit SHA và lần chạy, đặt thời hạn lưu phù hợp và không commit vào Git. Nếu mã nguồn, state hoặc đầu vào thay đổi sau khi plan được tạo, hãy tạo lại plan và review từ đầu.

## 10. Phân biệt kết quả plan và lỗi thực thi

Khi dùng terraform plan -detailed-exitcode, mã thoát có ý nghĩa:

| Exit code | Ý nghĩa |
|---:|---|
| 0 | Plan thành công và không có thay đổi |
| 1 | Lỗi khi tạo plan |
| 2 | Plan thành công và có thay đổi |

Pipeline cần xử lý mã thoát 2 như một kết quả plan có thay đổi, không nhầm với lỗi. Mã thoát 1 cần dừng và điều tra.

Plan không có thay đổi là dấu hiệu cấu hình đã hội tụ theo dữ liệu mà provider đọc được ở thời điểm đó. Nó không chứng minh ứng dụng hoạt động đúng hoặc mọi dịch vụ phụ thuộc đều khỏe mạnh.

## 11. Áp dụng đúng plan đã xem

Sau khi plan được review và chấp thuận, áp dụng saved plan:

~~~bash
terraform apply sandbox.tfplan
~~~

Dùng saved plan giúp apply thực hiện các hành động đã được xem xét. Nếu Terraform báo plan đã lỗi thời hoặc state đã thay đổi, không cố ép apply; hãy tạo plan mới và review lại.

Trong pipeline, cần liên kết plan artifact với:

- Commit SHA và repository.
- Pipeline run ID.
- Backend, workspace và account/project.
- Region và danh tính tạo plan.
- Thời điểm tạo và digest của artifact.
- Người review/phê duyệt.

Job apply cần xác minh artifact là đúng artifact đã được duyệt. Không dùng plan từ một pull request chưa tin cậy hoặc từ một lần chạy khác có cùng tên file.

## 12. Xác minh tài nguyên qua Terraform output và API

Sau apply, đọc output:

~~~bash
terraform output
terraform output -raw bucket_name
terraform output -raw bucket_arn
~~~

Xác minh danh tính vẫn là sandbox:

~~~bash
aws sts get-caller-identity
~~~

Sau đó kiểm tra cấu hình thực tế qua API:

~~~bash
BUCKET_NAME="$(terraform output -raw bucket_name)"

aws s3api get-public-access-block --bucket "$BUCKET_NAME"
aws s3api get-bucket-encryption --bucket "$BUCKET_NAME"
aws s3api get-bucket-location --bucket "$BUCKET_NAME"
~~~

Đối chiếu kết quả với yêu cầu:

- Bốn thuộc tính public access block đều bật.
- Bucket có server-side encryption với thuật toán mong muốn.
- Bucket nằm trong region dự kiến.
- Tag và tên tài nguyên nhận diện được mục đích thử nghiệm.

Output cho biết giá trị Terraform quản lý và cung cấp. API xác minh trạng thái control plane thực tế. Hai nguồn nên được đối chiếu để phát hiện lỗi provider, sai account hoặc khác biệt cấu hình.

## 13. Kiểm tra hành vi đọc/ghi thực tế

Một tài nguyên có cấu hình đúng vẫn cần được kiểm tra từ góc nhìn client. Với bucket thử nghiệm, tạo một file văn bản không chứa dữ liệu nhạy cảm:

~~~bash
printf "IaC integration probe\n" > integration-probe.txt

BUCKET_NAME="$(terraform output -raw bucket_name)"

aws s3api put-object \
  --bucket "$BUCKET_NAME" \
  --key integration-probe.txt \
  --body integration-probe.txt

aws s3api get-object \
  --bucket "$BUCKET_NAME" \
  --key integration-probe.txt \
  downloaded-probe.txt

cmp integration-probe.txt downloaded-probe.txt

aws s3api delete-object \
  --bucket "$BUCKET_NAME" \
  --key integration-probe.txt
~~~

Các bước này xác minh danh tính thử nghiệm có thể ghi, đọc và xóa đối tượng. Nếu ứng dụng cần quyền chỉ đọc hoặc chỉ ghi, hãy kiểm tra bằng đúng role runtime của ứng dụng thay vì dùng role triển khai có quyền rộng.

Kiểm tra cả hành động bị cấm nếu phù hợp, ví dụ xác nhận danh tính runtime không thể xóa bucket hoặc thay đổi bucket policy. Không thực hiện thử nghiệm phá hoại trên tài nguyên dùng chung.

Nếu bài thực hành bật versioning, cần xóa cả object version và delete marker trước khi destroy bucket. Ví dụ trên không bật versioning để quy trình cleanup đơn giản.

## 14. Kiểm tra tính hội tụ sau triển khai

Sau khi xác minh API và hành vi, chạy plan lần nữa:

~~~bash
terraform plan -var-file="sandbox.tfvars" -detailed-exitcode
~~~

Kết quả mong đợi là exit code 0, nghĩa là không còn thay đổi cần áp dụng theo cấu hình hiện tại và trạng thái provider đọc được.

Nếu vẫn có thay đổi:

- Xác định thuộc tính nào khác biệt.
- Phân loại drift thực, computed value, giá trị động hoặc API normalization.
- Kiểm tra có controller khác đang quản lý thuộc tính không.
- Xem provider có đọc trạng thái nhất quán không.
- Không thêm ignore_changes chỉ để làm cho plan trống.

Một môi trường hội tụ là môi trường mà cấu hình và trạng thái quản lý nhất quán theo quyền sở hữu đã xác định. Nó không có nghĩa mọi số liệu vận hành hoặc giá trị động phải bất biến.

## 15. Thực hành phát hiện sai lệch có kiểm soát

Nếu tổ chức cho phép thử drift trong sandbox, hãy chọn một thuộc tính ít rủi ro và có thể khôi phục, chẳng hạn tag mô tả. Ghi lại giá trị ban đầu, thay đổi qua API hoặc console test, sau đó chạy:

~~~bash
terraform plan -refresh-only
~~~

Lệnh này cho biết state cần được cập nhật thế nào để phản ánh trạng thái vừa đọc từ nền tảng; nó không tự khôi phục tài nguyên về cấu hình trong mã.

Tiếp theo, chạy plan thông thường để xem Terraform đề xuất gì nhằm đưa trạng thái thực tế về cấu hình khai báo. Nếu thay đổi thủ công được chấp nhận, cập nhật mã nguồn theo quy trình review rồi tạo plan mới. Nếu không được chấp nhận, khôi phục cấu hình bằng plan đã xem xét.

Không thực hiện drift test bằng cách mở public access, thay đổi IAM admin, xóa dữ liệu hoặc sửa tài nguyên ngoài phạm vi thử nghiệm. Nếu không có quyền thử drift, chỉ cần đọc refresh-only plan và phân tích các khác biệt đang có.

## 16. Xử lý khi apply hoặc kiểm tra thất bại

Apply có thể dừng giữa chừng do timeout, throttling, quota, lỗi API hoặc mất kết nối. Một số thao tác có thể đã thành công trước khi công cụ báo lỗi.

Quy trình xử lý:

1. Lưu lỗi, exit code, thời điểm và pipeline run ID.
2. Kiểm tra state hiện tại và trạng thái tài nguyên qua API.
3. Xác định thao tác nào đã hoàn tất và thao tác nào chưa.
4. Không tạo lại tài nguyên thủ công khi chưa xác minh nó có tồn tại không.
5. Tạo plan mới để đối chiếu cấu hình, state và thực tế.
6. Rà soát lại các hành động còn lại trước khi tiếp tục.
7. Nếu có tài nguyên mồ côi, import hoặc thu hồi theo quy trình có kiểm soát.

Nếu test hành vi thất bại nhưng cấu hình tài nguyên đúng, hãy điều tra network, IAM, endpoint, DNS hoặc danh tính runtime. Không kết luận IaC sai chỉ từ một lỗi ứng dụng; cũng không đánh dấu thành công chỉ vì apply đã hoàn tất.

## 17. Thu hồi môi trường và xác minh cleanup

Sau khi hoàn tất kiểm thử, cần xóa tài nguyên thử nghiệm. Trước khi destroy:

- Kiểm tra đúng account, backend, workspace và state key.
- Xác nhận bucket không còn object hoặc version cần giữ.
- Đọc plan destroy để biết chính xác tài nguyên nào bị xóa.
- Đảm bảo không có tài nguyên dùng chung hoặc production trong plan.

Tạo và xem trước destroy plan:

~~~bash
terraform plan -destroy -var-file="sandbox.tfvars" -out="destroy.tfplan"
terraform show destroy.tfplan
~~~

Nếu phạm vi đúng, áp dụng plan:

~~~bash
terraform apply destroy.tfplan
~~~

Sau đó kiểm tra state:

~~~bash
terraform state list
~~~

Với root module chỉ chứa tài nguyên của bài thực hành, danh sách resource được quản lý cần rỗng. Kiểm tra thêm inventory/API để xác nhận bucket đã bị xóa:

~~~bash
aws s3api list-buckets \
  --query "Buckets[?starts_with(Name, 'iac-lab-')].Name" \
  --output text
~~~

Nếu account có các bucket lab khác, lọc theo đúng tên bucket được lưu từ output trước khi destroy. Không xóa hàng loạt theo tiền tố nếu tiền tố đó được dùng chung.

Nếu cleanup thất bại, giữ lại state và bằng chứng để tiếp tục xử lý. Không xóa state trước khi xác định tài nguyên nào còn tồn tại. Khi xác nhận tài nguyên đã được thu hồi, xử lý state và artifact theo chính sách lưu giữ của nhóm.

## 18. Lưu bằng chứng của lần thực hành

Một báo cáo ngắn nên ghi:

| Bằng chứng | Nội dung |
|---|---|
| Source | Repository, commit SHA và phiên bản module |
| Environment | Account ID, region, workspace và backend key test |
| Identity | Role/principal thực thi, không lưu token |
| Toolchain | Terraform CLI, provider và lock file |
| Preflight | Kết quả fmt, validate, test và policy |
| Plan | Plan summary, digest, reviewer và approval |
| Apply | Thời gian, exit code và tài nguyên được tạo |
| Verification | API checks, hành vi đọc/ghi và kết quả hội tụ |
| Cleanup | Destroy plan, kết quả destroy và xác minh không còn tài nguyên |

Không đưa state, credential, secret hoặc plan nhạy cảm vào báo cáo mở. Có thể lưu liên kết đến artifact được bảo vệ thay vì sao chép nội dung.

## 19. Tiêu chí hoàn thành

Đánh dấu bài thực hành hoàn tất khi tất cả điều kiện phù hợp đã đạt:

- [ ] Đã xác minh account, role, region và môi trường là sandbox.
- [ ] Backend/state key riêng và workspace đúng.
- [ ] Format, validate, test và policy checks đạt.
- [ ] Plan chỉ chứa thay đổi dự kiến và đã được review.
- [ ] Saved plan được liên kết với commit và lần chạy.
- [ ] Apply dùng đúng plan đã được xem xét.
- [ ] API xác nhận cấu hình tài nguyên đúng.
- [ ] Kiểm tra đọc/ghi thực tế đạt theo quyền mong muốn.
- [ ] Plan lần hai không còn thay đổi ngoài dự kiến.
- [ ] Destroy plan chỉ tác động tài nguyên thử nghiệm.
- [ ] Cleanup hoàn tất và tài nguyên được xác minh đã thu hồi.
- [ ] Bằng chứng được lưu an toàn, không chứa secret.

Nếu một bước chưa đạt, ghi rõ trạng thái và nguyên nhân; không đánh dấu toàn bộ bài là thành công chỉ vì một số lệnh đã chạy xong.

## 20. Nguyên tắc thực hành

- Luôn xác minh danh tính, account/project, region và backend trước khi plan/apply.
- Tách state và quyền truy cập của sandbox khỏi production.
- Kiểm tra mã, dependency và policy trước khi tạo tài nguyên.
- Đọc plan và xác định rõ create, update, replace, delete trước khi apply.
- Áp dụng saved plan đã được review và tạo lại plan nếu đầu vào hoặc state thay đổi.
- Xác minh cả cấu hình qua API lẫn hành vi từ góc nhìn client.
- Chạy plan lần hai để kiểm tra hội tụ.
- Xử lý apply lỗi bằng cách đọc state và trạng thái thực tế trước khi tiếp tục.
- Destroy trong đúng phạm vi, xác minh cleanup rồi mới xử lý state/artifact.
- Lưu bằng chứng có thể truy vết nhưng không làm lộ thông tin nhạy cảm.

Thực hành kiểm tra, xem trước, áp dụng và xác minh trong môi trường tách biệt tạo thành một vòng lặp IaC có thể kiểm soát. Khi mỗi bước đều có phạm vi, danh tính, bằng chứng và tiêu chí hoàn thành rõ ràng, nhóm có thể phát hiện lỗi trước khi phát hành và giảm nguy cơ thay đổi ngoài ý muốn trên hạ tầng đang vận hành.
