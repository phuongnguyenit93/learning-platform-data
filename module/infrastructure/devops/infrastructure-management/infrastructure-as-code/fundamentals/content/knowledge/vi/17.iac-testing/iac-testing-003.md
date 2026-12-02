# Phân tích tĩnh để phát hiện cấu hình thiếu an toàn

Infrastructure as Code (IaC) đưa cấu hình hạ tầng vào các tệp có thể review, quản lý phiên bản và tự động triển khai. Điều đó giúp thay đổi có thể tái lập, nhưng cũng khiến một cấu hình thiếu an toàn có thể được sao chép sang nhiều môi trường chỉ bằng một lần merge. Ví dụ, một security group mở cổng quản trị ra Internet, một bucket cho phép truy cập công khai hoặc một role IAM có quyền quá rộng có thể được triển khai lặp lại nếu không được phát hiện trước.

**Phân tích tĩnh (static analysis)** là việc kiểm tra mã và cấu hình IaC mà không cần triển khai tài nguyên thật. Công cụ phân tích đọc các tệp Terraform, CloudFormation, Kubernetes manifest hoặc định dạng IaC khác để tìm lỗi cấu trúc, cấu hình rủi ro và vi phạm chính sách. Kết quả có thể được đưa vào pull request và CI/CD để nhóm phát hiện vấn đề trước khi thay đổi chạm tới hạ tầng.

Phân tích tĩnh không chứng minh hệ thống an toàn tuyệt đối. Nó chỉ phát hiện những vấn đề mà quy tắc và dữ liệu đầu vào có thể quan sát. Vì vậy, cần kết hợp scanner với review, kiểm tra plan, quản lý bí mật, kiểm thử và giám sát sau triển khai.

## Phân tích tĩnh nằm ở đâu trong quy trình kiểm thử IaC?

Một thay đổi IaC có thể được kiểm tra qua nhiều lớp. Mỗi lớp trả lời một câu hỏi khác nhau:

| Lớp kiểm tra | Nội dung | Có cần tạo tài nguyên thật không? | Ví dụ |
| --- | --- | --- | --- |
| Định dạng | Mã có theo quy ước định dạng không? | Không | `terraform fmt -check` |
| Cú pháp và cấu trúc | Cấu hình có hợp lệ theo Terraform/provider schema không? | Không | `terraform validate` |
| Lint và chất lượng | Có lỗi phổ biến, cấu hình đáng ngờ hoặc quy ước bị vi phạm không? | Thường không | TFLint, kiểm tra module và naming |
| Phân tích tĩnh bảo mật | Có cấu hình công khai, quyền quá rộng, thiếu mã hóa hoặc thiếu kiểm soát không? | Không | Checkov, Trivy config, KICS |
| Policy as Code | Cấu hình hoặc plan có vi phạm chính sách tổ chức không? | Không | OPA/Conftest, Sentinel hoặc policy engine tương đương |
| Plan review | Terraform dự kiến tạo, cập nhật, thay thế hoặc xóa tài nguyên nào? | Không áp dụng thay đổi; có thể cần quyền đọc cloud | `terraform plan` và kiểm tra plan JSON |
| Kiểm thử tích hợp/runtime | Tài nguyên thật và dịch vụ có hoạt động đúng không? | Có | Deploy vào sandbox, kiểm tra network, IAM và health check |

`terraform fmt` và `terraform validate` rất hữu ích nhưng không thay thế scanner bảo mật. Một file HCL có thể đúng cú pháp và vẫn mở cổng SSH cho toàn Internet. Tương tự, scanner có thể phát hiện một cấu hình rủi ro trong mã nhưng không biết đầy đủ trạng thái thực tế của tài khoản cloud.

## Phân tích tĩnh kiểm tra những gì?

Các quy tắc thường được chia theo nhóm rủi ro để dễ hiểu và ưu tiên xử lý.

### 1. Mạng và dịch vụ bị phơi bày công khai

Một lỗi phổ biến là mở cổng quản trị hoặc cổng dữ liệu cho mọi địa chỉ IPv4 (`0.0.0.0/0`) hoặc IPv6 (`::/0`). Ví dụ:

```hcl
resource "aws_security_group" "admin" {
  name = "admin-access"

  ingress {
    description = "SSH from anywhere"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
```

Rule này cho phép kết nối SSH từ mọi địa chỉ IPv4. Trong đa số hệ thống, cổng quản trị nên được giới hạn vào dải IP VPN, bastion hoặc mạng quản trị được phê duyệt. Nếu dịch vụ cần public, chỉ mở đúng cổng ứng dụng và kết hợp xác thực, TLS, WAF hoặc lớp kiểm soát phù hợp.

Scanner nên tìm các quy tắc ingress có CIDR công khai, cổng quản trị như SSH/RDP, database hoặc giao thức quản trị khác. Cần xem cả IPv4 và IPv6; chỉ kiểm tra `0.0.0.0/0` sẽ bỏ sót `::/0`. Cũng cần phân biệt cổng public có chủ đích với cổng quản trị không nên công khai.

### 2. Quyền IAM quá rộng

Quyền `*` trong `Action` hoặc `Resource` có thể cấp phạm vi lớn hơn nhu cầu. Ví dụ:

```hcl
resource "aws_iam_policy" "application" {
  name = "application-admin"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "*"
      Resource = "*"
    }]
  })
}
```

Policy này cho phép mọi action trên mọi resource theo phạm vi mà principal có thể sử dụng. Thay vào đó, hãy cấp các action cụ thể trên ARN hoặc tài nguyên cần thiết, tách quyền đọc và ghi khi phù hợp, dùng condition để giới hạn region, tag hoặc ngữ cảnh gọi API.

Không phải mọi wildcard đều nguy hiểm như nhau. Một số API yêu cầu `Resource: "*"` vì không hỗ trợ resource-level permission; trong trường hợp đó, cần giới hạn `Action`, thêm condition nếu có thể và ghi rõ lý do. Scanner có thể cảnh báo wildcard để yêu cầu review, nhưng policy tổ chức nên đánh giá ngữ cảnh thay vì chỉ tìm ký tự `*`.

### 3. Thiếu mã hóa và bảo vệ dữ liệu

Các cấu hình cần được kiểm tra gồm:

- Bucket hoặc object storage không bật mã hóa mặc định.
- Volume, disk hoặc database storage không mã hóa.
- Database cho phép truy cập công khai ngoài ý muốn.
- Backup hoặc snapshot có quyền chia sẻ quá rộng.
- TLS bị tắt, dùng giao thức yếu hoặc chứng chỉ không được xác minh.
- Log chứa dữ liệu nhạy cảm hoặc không có chính sách lưu giữ phù hợp.

Ví dụ bucket S3 có thể bật mã hóa mặc định và chặn public access:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
}

resource "aws_s3_bucket_server_side_encryption_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "logs" {
  bucket                  = aws_s3_bucket.logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

Đây là ví dụ sử dụng S3 và các resource tương ứng của AWS provider. Với dữ liệu có yêu cầu quản lý khóa riêng, tổ chức có thể cần SSE-KMS thay cho SSE-S3, cùng policy khóa và quyền giải mã phù hợp. Mã hóa không tự thay thế phân quyền truy cập hoặc backup.

### 4. Bí mật bị hard-code hoặc rò rỉ

Scanner có thể tìm chuỗi giống access key, mật khẩu, token, private key hoặc connection string trong file `.tf`, `.tfvars`, shell script, cloud-init/user data và file cấu hình. Các giá trị giả trong ví dụ cũng có thể bị cảnh báo, nên cần xác định đúng nguồn và ngữ cảnh.

Không nên viết bí mật trực tiếp vào cấu hình:

```hcl
variable "db_password" {
  type      = string
  sensitive = true
}

resource "example_database" "app" {
  password = var.db_password
}
```

Đánh dấu `sensitive = true` giúp Terraform che giá trị trong một số đầu ra, nhưng không tự ngăn giá trị được lưu trong state hoặc plan. Nên cấp secret từ secret manager hoặc cơ chế runtime phù hợp, giới hạn quyền đọc state và tránh in giá trị vào log.

Nếu scanner phát hiện một secret thực đã được commit, xóa dòng khỏi commit mới là chưa đủ. Cần thu hồi hoặc xoay vòng credential, đánh giá lịch sử Git và log, xác định nơi secret đã bị truy cập, rồi loại bỏ bản sao theo quy trình của tổ chức. Không đưa secret thật vào báo cáo scanner hoặc ticket.

### 5. Thiếu logging, giám sát và backup

Một cấu hình có thể tạo tài nguyên thành công nhưng không có khả năng điều tra hoặc phục hồi khi sự cố. Các quy tắc thường kiểm tra:

- Audit log của control plane đã được bật và gửi đến nơi lưu trữ phù hợp chưa?
- Log có được mã hóa, giới hạn quyền đọc và có retention không?
- Database quan trọng có backup, retention và kế hoạch restore không?
- Object storage có versioning hoặc retention khi yêu cầu nghiệp vụ cần không?
- Tài nguyên có metric, alert hoặc health check cần thiết không?
- Backup có nằm trong miền lỗi hoặc tài khoản độc lập phù hợp không?

Một scanner có thể phát hiện thuộc tính `backup_retention_period` thiếu hoặc logging chưa bật, nhưng không chứng minh backup có thể restore. Khả năng phục hồi cần được kiểm thử bằng quy trình restore thực tế.

### 6. Phiên bản và nguồn cung ứng không an toàn

Phân tích tĩnh cũng có thể kiểm tra nguồn module, provider, image và package:

- Provider không có version constraint rõ ràng.
- Module Git dùng branch thay đổi liên tục thay vì tag/commit được kiểm soát.
- Container image dùng tag `latest` khiến nội dung có thể thay đổi giữa các lần triển khai.
- Image hoặc package đến từ registry không được tổ chức tin cậy.
- Phiên bản có lỗ hổng đã biết hoặc không còn được hỗ trợ.
- Lockfile provider không được commit hoặc bị thay đổi ngoài review.

Version pinning giúp tái lập nhưng không tự bảo đảm phiên bản đã chọn an toàn. Pipeline cần kết hợp kiểm tra advisory, nguồn phát hành, checksum/chữ ký khi có, và quy trình nâng cấp có kiểm soát.

### 7. Metadata và cấu hình vận hành

Các chính sách tổ chức có thể yêu cầu tag chủ sở hữu, môi trường, hệ thống, trung tâm chi phí, phân loại dữ liệu hoặc thông tin liên hệ. Thiếu metadata không nhất thiết là lỗ hổng trực tiếp, nhưng gây khó khăn cho phân quyền, phân bổ chi phí, phản ứng sự cố và thu hồi tài nguyên.

Scanner có thể kiểm tra tag bắt buộc, tên resource, region được phép, loại instance, cấu hình public IP và các thuộc tính vận hành. Quy tắc nên dựa trên tiêu chuẩn của tổ chức, có ngoại lệ được ghi nhận khi workload thực sự cần khác biệt.

## Phân biệt quét mã nguồn với quét Terraform plan

Quét mã nguồn và quét plan bổ sung cho nhau.

### Quét mã nguồn IaC

Source scanning đọc các tệp cấu hình trước khi Terraform tạo plan. Nó có thể phát hiện cấu hình nguy hiểm được viết trực tiếp, như public ingress, encryption tắt hoặc IAM wildcard. Ưu điểm là chạy sớm, thường không cần credential cloud và có thể phản hồi ngay trong pull request.

Giới hạn là scanner có thể không biết giá trị cuối cùng của biến, module được tải, data source hoặc provider sẽ đánh giá như thế nào. Một biến có thể được truyền từ file khác hoặc môi trường CI; nếu scanner không phân giải được, kết quả có thể chưa đầy đủ.

### Quét plan đã tính toán

Terraform plan thể hiện hành động dự kiến sau khi kết hợp cấu hình, biến, module, provider, state và dữ liệu mà provider đọc được. Có thể xuất plan thành JSON để policy engine kiểm tra:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

Plan JSON có thể chứa giá trị nhạy cảm. Phải bảo vệ file như một artifact nhạy cảm: không commit, không đăng lên log công khai, giới hạn quyền truy cập và thời hạn lưu.

Quét plan có thể phát hiện kết quả cuối cùng như resource sẽ public, IAM policy được tạo, hoặc database sắp bị thay thế. Tuy nhiên, nó vẫn không chứng minh mọi thuộc tính runtime hay hành vi của dịch vụ. Cần dùng policy engine hiểu schema plan và phiên bản Terraform tương ứng.

### Khi nào cần dùng cả hai?

| Tình huống | Source scan | Plan scan |
| --- | --- | --- |
| Pull request mới sửa HCL | Phản hồi sớm và chỉ ra vị trí cấu hình | Có thể chạy sau khi init và tạo plan |
| Giá trị phụ thuộc biến môi trường | Có thể không biết giá trị thực | Thường thấy giá trị đã phân giải nếu plan biết được |
| Thay đổi resource do provider tính toán | Có thể không nhận ra hành động replace | Thể hiện hành động tạo/cập nhật/thay thế/hủy |
| Kiểm tra policy trên toàn bộ plan | Chỉ thấy mã nguồn và một phần ngữ cảnh | Phù hợp hơn để kiểm tra tác động dự kiến |
| Không có quyền truy cập cloud | Thường vẫn chạy được | Có thể bị giới hạn nếu provider cần đọc dữ liệu từ cloud |

Nên chạy source scan sớm và plan scan trước phê duyệt/apply. Với thay đổi nhỏ hoặc môi trường sandbox, độ sâu có thể khác production, nhưng các chính sách tối thiểu về secret, public exposure và quyền quá rộng nên được áp dụng nhất quán.

## Công cụ phân tích tĩnh thường dùng

Các công cụ khác nhau về định dạng hỗ trợ, bộ quy tắc, mức độ tùy biến và cách tích hợp. Cần chọn công cụ dựa trên IaC thực tế và duy trì phiên bản công cụ trong pipeline.

| Công cụ/nhóm công cụ | Vai trò thường gặp | Lưu ý |
| --- | --- | --- |
| Checkov | Quét cấu hình IaC và một số loại plan để tìm cấu hình thiếu an toàn | Cần chọn framework và định dạng đầu vào đúng; xem chi tiết rule và mức độ phù hợp |
| Trivy config | Phân tích cấu hình IaC và một số manifest để tìm misconfiguration | Kết quả phụ thuộc phiên bản scanner và policy bundle |
| KICS | Quét nhiều định dạng IaC theo bộ query bảo mật | Cần quản lý query, ngoại lệ và phạm vi file được quét |
| TFLint | Lint Terraform, kiểm tra lỗi cấu hình và quy tắc theo provider | Không thay thế scanner bảo mật chuyên biệt |
| OPA/Conftest hoặc Sentinel | Thực thi policy tùy chỉnh trên dữ liệu cấu hình/plan | Cần quản lý policy, test policy và phiên bản schema đầu vào |
| Secret scanner | Tìm token, key và credential có khả năng bị commit | Cần xử lý false positive và xoay vòng secret thật bị lộ |

Ví dụ chạy một số công cụ trên thư mục IaC:

```bash
# Định dạng và xác thực Terraform
terraform fmt -check -recursive
terraform init -backend=false
terraform validate

# Quét cấu hình bằng Checkov
checkov -d . --framework terraform

# Quét cấu hình bằng Trivy
trivy config .

# Lint Terraform
tflint --init
tflint
```

Các lệnh là ví dụ phổ biến; tùy phiên bản, framework, plugin hoặc cấu hình repository, cú pháp và kết quả có thể khác. Trong CI, nên ghim phiên bản công cụ, ghi nhận bộ quy tắc được dùng và kiểm tra tài liệu của phiên bản đang cài.

## Đọc và phân loại phát hiện

Scanner thường trả về tên rule, file, dòng, resource, mức độ nghiêm trọng và mô tả rủi ro. Không nên chỉ nhìn tổng số lỗi; cần xác định phát hiện nào thực sự có thể tạo ra tác động bảo mật.

### Severity và mức độ ưu tiên

Có thể phân loại theo mức độ ảnh hưởng và khả năng khai thác:

| Mức độ | Ví dụ | Cách xử lý thường dùng |
| --- | --- | --- |
| Critical | Credential production bị hard-code; storage nhạy cảm public; quyền cho phép chiếm quyền quản trị diện rộng | Chặn merge/deploy, thu hồi hoặc xoay vòng secret, xử lý ngay |
| High | SSH/RDP public; database public; IAM wildcard trên tài nguyên quan trọng | Chặn triển khai cho môi trường quan trọng hoặc yêu cầu phê duyệt ngoại lệ khẩn cấp |
| Medium | Thiếu logging, backup, mã hóa hoặc tag bắt buộc ở tài nguyên có rủi ro vừa | Tạo việc khắc phục có thời hạn, ưu tiên theo dữ liệu và môi trường |
| Low/Info | Naming, metadata hoặc khuyến nghị cấu hình | Sửa theo chuẩn, có thể không chặn pipeline |

Đây là ví dụ về cách ưu tiên, không phải thang điểm áp dụng cho mọi tổ chức. Một phát hiện medium ở database production có thể cần xử lý trước một high ở môi trường thử nghiệm không chứa dữ liệu thật. Severity của scanner cần được kết hợp với mức độ quan trọng của tài nguyên, khả năng phơi bày và phạm vi ảnh hưởng.

### Xác minh ngữ cảnh trước khi kết luận

Với mỗi finding, hãy kiểm tra:

1. Scanner chỉ đúng file, resource và thuộc tính chưa?
2. Giá trị bị cảnh báo có được ghi trực tiếp hay được truyền từ biến/module khác?
3. Tài nguyên có thực sự public hoặc quyền có thực sự rộng trong ngữ cảnh triển khai không?
4. Có lớp kiểm soát khác như firewall, organization policy hoặc private endpoint không?
5. Lớp kiểm soát đó có được scanner nhìn thấy và có được kiểm thử không?
6. Ngoại lệ có yêu cầu nghiệp vụ, chủ sở hữu và thời hạn rõ ràng không?

Không bỏ qua finding chỉ vì “hệ thống đang chạy được”. Một cấu hình có thể hoạt động bình thường nhưng vẫn tạo rủi ro bảo mật.

## False positive và ngoại lệ có kiểm soát

False positive là cảnh báo không phản ánh một vấn đề thực tế trong ngữ cảnh cụ thể. Ví dụ, scanner cảnh báo một security group mở cổng cho `0.0.0.0/0`, nhưng tài nguyên chỉ là một endpoint public có WAF, xác thực và yêu cầu nghiệp vụ rõ. Tuy nhiên, sự tồn tại của WAF không tự động làm cho mọi cổng mở đều an toàn; cần xác minh luồng truy cập và thiết kế thực tế.

Khi xử lý ngoại lệ:

- Xác minh finding và ghi lại lý do không áp dụng rule.
- Gắn ngoại lệ với đúng resource hoặc rule, không tắt toàn bộ scanner.
- Chỉ định người chịu trách nhiệm và người phê duyệt.
- Ghi thời hạn xem xét hoặc ngày hết hạn.
- Nêu biện pháp bù trừ và cách kiểm chứng.
- Theo dõi thay đổi để ngoại lệ không tiếp tục áp dụng khi cấu hình đã khác.

Không xóa finding khỏi báo cáo mà không có dấu vết. Ngoại lệ không có chủ sở hữu hoặc không có thời hạn dễ trở thành lỗ hổng tồn tại lâu dài.

### Baseline cho hệ thống cũ

Khi đưa scanner vào repository đã có nhiều cảnh báo, việc chặn toàn bộ pipeline ngay có thể làm gián đoạn quy trình. Có thể tạo baseline để ghi nhận finding hiện hữu, sau đó yêu cầu không phát sinh finding mới và khắc phục dần lỗi cũ theo mức độ rủi ro.

Baseline cần được review, giới hạn theo repository và có kế hoạch giảm dần. Không nên cập nhật baseline tự động sau mỗi lần chạy, vì cách đó có thể vô tình chấp nhận lỗ hổng mới như một trạng thái bình thường.

## Viết policy tùy chỉnh cho tiêu chuẩn của tổ chức

Bộ quy tắc mặc định không thể bao phủ mọi yêu cầu nghiệp vụ. Tổ chức có thể viết policy để kiểm tra:

- Chỉ cho phép triển khai ở region được phê duyệt.
- Tài nguyên production phải có tag owner, environment và data classification.
- Database production phải mã hóa và có backup retention tối thiểu.
- Không cho phép public IP trên workload xử lý dữ liệu nhạy cảm.
- Role ứng dụng không được có quyền quản trị tài khoản.
- Image container phải được ghim digest hoặc phiên bản được phê duyệt.
- Tài nguyên lưu trữ phải có logging và retention theo chính sách.

Ví dụ logic policy ở mức khái niệm:

```text
FOR EACH resource in planned_changes:
    IF resource.environment == "prod":
        REQUIRE resource.tags.owner
        REQUIRE resource.tags.data_classification

    IF resource.type == "database" AND resource.environment == "prod":
        REQUIRE resource.encryption_enabled
        REQUIRE resource.backup_retention >= policy.minimum_backup_days

    IF resource.has_public_admin_ingress:
        DENY unless approved_exception_exists(resource)
```

Đây là pseudocode mô tả ý tưởng, không phải cú pháp có thể chạy trực tiếp. Khi triển khai bằng OPA, Sentinel hoặc công cụ khác, cần viết policy theo schema dữ liệu thực tế và kiểm thử bằng bộ input đại diện.

### Kiểm thử policy

Policy cũng là mã và có thể có lỗi. Nên tạo bộ test gồm:

- Cấu hình an toàn được chấp nhận.
- Cấu hình không an toàn bị từ chối.
- Cấu hình hợp lệ có ngoại lệ được phê duyệt.
- Giá trị thiếu, null hoặc không xác định được xử lý rõ ràng.
- Thay đổi schema của Terraform plan không làm policy bỏ sót dữ liệu.

Policy cần được review và phát hành theo phiên bản. Khi rule thay đổi, ghi nhận phiên bản đã dùng để đánh giá từng plan.

## Tích hợp phân tích tĩnh vào CI/CD

Scanner có giá trị nhất khi chạy tự động ở thời điểm người viết có thể sửa lỗi với chi phí thấp. Một pipeline IaC có thể chia thành các bước:

```text
Pull Request
     |
     v
Kiểm tra định dạng và cú pháp
     |
     v
Secret scanning
     |
     v
Lint và static security scanning
     |
     v
Custom policy checks
     |
     v
Terraform plan
     |
     v
Plan JSON / policy on planned changes
     |
     v
Review finding và plan
     |
     v
Approval -> Apply -> Runtime verification
```

### Chạy scanner ở pull request

Pull request nên nhận phản hồi sớm, hiển thị finding cùng file và dòng. Có thể chạy scanner trên các file thay đổi hoặc toàn repository tùy khả năng công cụ. Quét toàn repository giúp phát hiện vấn đề cũ nhưng có thể làm thời gian CI dài hơn; quét phần thay đổi cần bảo đảm không bỏ qua tác động lan sang module hoặc biến dùng chung.

### Đặt ngưỡng chặn hợp lý

Không phải mọi finding đều cần chặn cùng một cách. Một chính sách có thể:

- Chặn merge khi phát hiện secret thật, public database hoặc quyền nguy hiểm diện rộng.
- Chặn apply production nếu có finding critical/high chưa được xử lý hoặc phê duyệt ngoại lệ.
- Cho phép finding low/info nhưng ghi nhận để cải thiện.
- Yêu cầu owner và hạn khắc phục cho finding medium.

Ngưỡng cần được thống nhất, công bố và áp dụng nhất quán. Nếu scanner tạo quá nhiều cảnh báo không liên quan, nhóm sẽ mất niềm tin và có xu hướng bỏ qua kết quả.

### Lưu báo cáo và bằng chứng

Pipeline nên lưu báo cáo scanner, phiên bản công cụ, phiên bản rule, commit SHA và kết quả policy. Báo cáo không nên chứa secret nguyên văn. Artifact plan và plan JSON cần được bảo vệ riêng vì có thể chứa dữ liệu nhạy cảm.

### Quét định kỳ ngoài pull request

Một repository có thể không thay đổi nhưng bộ quy tắc, advisory hoặc nguồn module có thể cập nhật. Quét định kỳ giúp phát hiện vấn đề mới theo tiêu chuẩn hiện hành. Kết quả cần được so sánh với baseline và tạo việc khắc phục có chủ sở hữu.

## Ví dụ pipeline GitHub Actions minh họa

Đoạn workflow sau minh họa các bước kiểm tra tĩnh cho Terraform. Phiên bản action và công cụ cần được ghim, kiểm tra theo chính sách supply chain của tổ chức trước khi dùng production.

```yaml
name: IaC static checks

on:
  pull_request:
    paths:
      - "**/*.tf"
      - "**/*.tfvars"
      - ".terraform.lock.hcl"

permissions:
  contents: read

jobs:
  static-analysis:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"

      - name: Format check
        run: terraform fmt -check -recursive

      - name: Initialize without backend
        run: terraform init -backend=false -input=false

      - name: Validate
        run: terraform validate

      - name: Checkov scan
        uses: bridgecrewio/checkov-action@v12
        with:
          directory: .
          framework: terraform
          quiet: true
```

Workflow này chỉ là ví dụ. Trong môi trường thật, nên ghim action theo commit SHA thay vì chỉ dùng tag có thể di chuyển, kiểm tra phiên bản Terraform và scanner được hỗ trợ, quản lý cache/provider plugin an toàn, cấu hình severity threshold và xử lý báo cáo. Không cấp cloud credential cho job source scanning nếu không cần thiết.

Nếu pipeline cần quét plan, cần một job riêng có quyền đọc state và gọi provider phù hợp. Job này phải được cô lập, bảo vệ plan artifact và không tự động apply chỉ vì scanner không phát hiện lỗi.

## Giới hạn của phân tích tĩnh

Static analysis không quan sát đầy đủ trạng thái và hành vi runtime. Một số giới hạn thường gặp:

- **Giá trị động:** biến được truyền lúc chạy, data source hoặc output từ state khác có thể khiến scanner nguồn không biết giá trị cuối cùng.
- **Module bên ngoài:** scanner có thể không tải hoặc phân tích đầy đủ module private, Git source hoặc module được sinh động.
- **Quyền thực tế:** cấu hình IAM có thể được kết hợp với policy ở cấp tổ chức, SCP, permission boundary hoặc policy khác mà scanner không thấy.
- **Mạng thực tế:** luồng truy cập phụ thuộc route, peering, firewall, DNS, endpoint và cấu hình ngoài repository.
- **Trạng thái dịch vụ:** một thuộc tính khai báo không chứng minh dịch vụ đã áp dụng đúng hoặc đang hoạt động an toàn.
- **Dữ liệu runtime:** scanner không xác minh database có dữ liệu nhạy cảm hay log có lộ thông tin trong thực tế.
- **Lỗi logic nghiệp vụ:** một cấu hình có thể an toàn theo rule chung nhưng không đáp ứng yêu cầu riêng của ứng dụng.

Vì vậy, không nên diễn giải “không có finding” thành “hệ thống an toàn”. Kết quả chỉ cho biết các rule được chạy không phát hiện vấn đề trong phạm vi dữ liệu đã phân tích.

## Checklist triển khai phân tích tĩnh

Trước khi đưa scanner vào quy trình IaC, hãy kiểm tra:

- Đã xác định định dạng IaC và phạm vi repository cần quét chưa?
- Scanner có hỗ trợ đúng phiên bản Terraform, provider và module đang dùng không?
- Có kiểm tra public exposure, IAM, encryption, secrets, logging, backup và nguồn cung ứng không?
- Có phân biệt source scanning và plan scanning không?
- Công cụ, action, rule bundle và policy có được ghim phiên bản không?
- Severity và ngưỡng chặn merge/apply có được thống nhất không?
- Finding có file, dòng, resource, mô tả và hướng khắc phục rõ ràng không?
- False positive có quy trình ngoại lệ, owner và thời hạn không?
- Baseline có được review và giảm dần không?
- Policy tùy chỉnh có test cho trường hợp an toàn, vi phạm và ngoại lệ không?
- Báo cáo, plan và plan JSON có được bảo vệ khỏi lộ dữ liệu nhạy cảm không?
- Pipeline có lưu commit SHA, tool version và policy version để audit không?
- Có quét định kỳ và quy trình xử lý finding mới không?
- Có kiểm thử tích hợp và runtime để xác nhận các lớp mà static analysis không thể quan sát không?

Phân tích tĩnh giúp chuyển nhiều lỗi cấu hình thiếu an toàn thành phản hồi sớm trong quá trình phát triển. Khi kết hợp source scanning, plan scanning, policy as code, quản lý ngoại lệ và kiểm thử runtime, nhóm có thể phát hiện rủi ro trước khi apply, giảm khả năng triển khai lặp lại cấu hình nguy hiểm và tạo bằng chứng kiểm soát cho quy trình CI/CD.
