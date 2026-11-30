# Rà soát bí mật, quyền truy cập, chi phí và dọn toàn bộ tài nguyên thực hành

Trong chương **Thực hành tổng hợp** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài thực hành này yêu cầu người học rà soát một môi trường Terraform đã triển khai, đánh giá bí mật, quyền truy cập và chi phí, sau đó dọn sạch toàn bộ tài nguyên được tạo cho bài lab. Mục tiêu là kết thúc một vòng đời hạ tầng có kiểm soát: biết chính xác những gì đang tồn tại, ai có thể truy cập, dữ liệu nào cần bảo vệ, chi phí nào còn phát sinh và bằng chứng nào xác nhận việc dọn dẹp đã hoàn tất.

Một lệnh `terraform destroy` thành công chưa đủ để kết luận môi trường đã sạch. Lệnh này chỉ xử lý những tài nguyên mà state hiện tại quản lý và provider có thể thao tác. Tài nguyên tạo thủ công, bản sao lưu, snapshot, object version, địa chỉ IP rời, log, hoặc tài nguyên do dịch vụ khác tạo ra có thể vẫn tồn tại. Ngược lại, xóa nhầm backend lưu state có thể làm mất khả năng kiểm toán và khôi phục. Vì vậy, bài thực hành kết hợp rà soát cấu hình, state, quyền, chi phí, kế hoạch hủy và kiểm tra sau hủy.

## Mục tiêu học tập

Sau bài thực hành, người học có thể:

- Kiểm kê tài nguyên qua mã Terraform, state và môi trường cloud thực tế.
- Phát hiện bí mật được hard-code, commit nhầm hoặc đưa vào output và hiểu rủi ro của dữ liệu nhạy cảm trong state.
- Đánh giá danh tính triển khai, quyền của Terraform runner và quyền runtime của workload theo nguyên tắc tối thiểu.
- Ước tính chi phí, nhận diện tài nguyên dễ tiếp tục tính phí và đặt cơ chế tự hết hạn cho môi trường lab.
- Tạo, xem xét và áp dụng destroy plan trong đúng workspace.
- Phát hiện tài nguyên còn sót ngoài state, xác minh kết quả dọn dẹp và lưu hồ sơ hoàn tất.

## 1. Bối cảnh và phạm vi bài lab

Bạn được giao tiếp nhận một môi trường thực hành Terraform trên AWS. Môi trường có thể bao gồm VPC, subnet, route table, security group, máy ảo, volume, load balancer, bucket lưu dữ liệu thử nghiệm và một số tài nguyên giám sát. Mã Terraform được lưu trong repository; state được lưu ở backend từ xa. Một số thông tin xác thực được cấp qua môi trường CI hoặc cơ chế đăng nhập của tổ chức.

Trong bài lab này, hãy dùng một tài khoản hoặc project sandbox được phép tạo và hủy tài nguyên. Chọn một workspace và backend key dành riêng cho bài thực hành. Không chạy quy trình hủy trên tài khoản production, state dùng chung hoặc backend của nhóm khác. Nếu không có quyền xác nhận phạm vi tài khoản và state, dừng lại và yêu cầu người quản trị xác nhận trước khi tiếp tục.

### Thông tin cần ghi nhận trước khi bắt đầu

| Hạng mục | Giá trị cần xác định |
|---|---|
| Repository và root module | Đường dẫn mã Terraform sẽ được rà soát |
| Backend và state key | Nơi lưu state, bucket/container, key hoặc workspace path |
| Workspace | Workspace đang chọn và môi trường tương ứng |
| Tài khoản cloud | Account, project hoặc subscription được provider sử dụng |
| Region | Vùng có thể chứa tài nguyên của bài lab |
| Chủ sở hữu | Nhóm hoặc người chịu trách nhiệm môi trường |
| Thời hạn lab | Thời điểm dự kiến dọn dẹp và nhãn hết hạn |
| Kênh phê duyệt | Người có quyền xem xét destroy plan và xác nhận phạm vi |

Trước khi chạy bất kỳ thao tác thay đổi nào, xác nhận danh tính cloud bằng cơ chế của nền tảng. Với AWS CLI, lệnh sau hiển thị danh tính đang được sử dụng:

```bash
aws sts get-caller-identity
```

Đối chiếu account ID với tài khoản sandbox đã được giao. Không dựa vào tên profile hoặc tên workspace để kết luận tài khoản cloud là đúng.

## 2. Kiểm kê mã nguồn, state và tài nguyên thực tế

Ba nguồn thông tin cần được đối chiếu là mã Terraform, state và môi trường cloud. Mã nguồn mô tả trạng thái mong muốn; state ghi nhận ánh xạ tài nguyên mà Terraform quản lý; cloud API cho biết đối tượng đang tồn tại thực tế. Chúng có thể khác nhau khi có drift, thao tác thủ công, apply bị gián đoạn hoặc tài nguyên được tạo bởi hệ thống khác.

Chạy các lệnh chỉ đọc trong đúng root module:

```bash
terraform workspace show
terraform state list
terraform plan
```

Ghi lại workspace, danh sách resource address và những thay đổi mà plan đề xuất. `terraform state list` chỉ phản ánh các đối tượng được ghi trong state đang chọn; nó không liệt kê tài nguyên tạo thủ công hoặc tài nguyên thuộc state khác. Plan có thể refresh thông tin từ provider và phát hiện một phần drift, nhưng cũng không phải công cụ kiểm kê toàn bộ tài khoản cloud.

Lập bảng đối chiếu tối thiểu:

| Resource address | Loại tài nguyên | ID thực tế | Có trong state? | Có trong cloud? | Owner/nhãn |
|---|---|---|---|---|---|
| `aws_vpc.lab` | VPC | VPC ID | Có/Không | Có/Không | Project lab |
| `aws_instance.web` | EC2 instance | Instance ID | Có/Không | Có/Không | Project lab |
| `aws_ebs_volume.data` | EBS volume | Volume ID | Có/Không | Có/Không | Project lab |
| `aws_lb.web` | Load balancer | ARN | Có/Không | Có/Không | Project lab |
| Tài nguyên ngoài Terraform | Theo kiểm kê cloud | ID | Không | Có/Không | Xác định owner |

Thay các ví dụ bằng tài nguyên thực tế. Với mỗi mục, xác định nguồn tạo, người sở hữu, quan hệ phụ thuộc, mức độ quan trọng và quyết định giữ lại hay hủy. Không đưa tài nguyên dùng chung vào phạm vi lab chỉ vì nó xuất hiện trong cùng tài khoản.

### Gắn nhãn để nhận diện tài nguyên lab

Nhãn giúp tìm tài nguyên và đối chiếu chi phí. Với AWS provider, có thể khai báo nhãn mặc định cho những resource hỗ trợ `tags`:

```hcl
variable "environment" {
  type        = string
  description = "Môi trường của bài thực hành"
}

variable "owner" {
  type        = string
  description = "Nhóm chịu trách nhiệm môi trường"
}

locals {
  common_tags = {
    Project     = "terraform-security-cost-cleanup-lab"
    Environment = var.environment
    Owner       = var.owner
    ManagedBy   = "Terraform"
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.common_tags
  }
}
```

Ví dụ giả định biến `aws_region` đã được khai báo ở phần cấu hình chung. `default_tags` được hỗ trợ bởi AWS provider cho các loại tài nguyên tương thích; vẫn cần kiểm tra từng dịch vụ vì không phải tài nguyên nào cũng hỗ trợ tag giống nhau. Không dùng tag làm bằng chứng duy nhất về ownership: tag có thể bị thiếu, sai hoặc thay đổi ngoài Terraform.

## 3. Rà soát bí mật và dữ liệu nhạy cảm

Rà soát bí mật trên cả mã nguồn, lịch sử Git, biến môi trường, pipeline, output, log và state. Những giá trị cần tìm gồm access key, secret key, mật khẩu database, token API, private key, kubeconfig có token và URL chứa thông tin xác thực.

### Kiểm tra nơi có thể lộ bí mật

- File `.tf`, `.tfvars`, `.tf.json`, YAML, shell script và file cấu hình ứng dụng.
- File mẫu hoặc ví dụ có giá trị thật thay vì placeholder.
- Lịch sử commit Git: xóa giá trị khỏi file mới nhất không loại bỏ bản ghi cũ.
- Biến CI/CD, log job, artifact, cache và output được lưu lại.
- Terraform state, plan file, crash log và bản sao state.
- Output Terraform hoặc thông tin chẩn đoán provider.

Có thể dùng công cụ quét secret như Gitleaks hoặc TruffleHog trong quy trình kiểm tra repository và lịch sử commit. Xem kết quả theo ngữ cảnh để phân biệt chuỗi giả với credential thật. Không tải state hoặc log có bí mật lên dịch vụ quét công khai nếu chưa được tổ chức cho phép.

Nếu phát hiện credential thật đã commit hoặc bị lộ trong log, hãy thu hồi hoặc xoay vòng credential ngay theo quy trình của nền tảng. Xóa chuỗi khỏi file hiện tại không làm credential cũ mất hiệu lực và cũng không xóa bản sao trong lịch sử Git, cache hay artifact. Sau khi xoay vòng, cập nhật hệ thống cấp bí mật và xác minh credential cũ không còn sử dụng được.

### Dùng biến nhạy cảm đúng cách

Không đặt giá trị bí mật trong mã nguồn hoặc giá trị mặc định. Ví dụ khai báo mật khẩu database:

```hcl
variable "db_password" {
  description = "Mật khẩu được cấp từ hệ thống quản lý bí mật"
  type        = string
  sensitive   = true
}
```

Giá trị có thể được cung cấp từ secret store của CI/CD hoặc biến môi trường như `TF_VAR_db_password`. Không ghi giá trị thật vào file `.tfvars` được commit. Nếu cần file biến cục bộ, thêm file đó vào `.gitignore`, giới hạn quyền đọc và có quy trình xóa phù hợp.

`sensitive = true` giúp Terraform che giá trị trong một số đầu ra của CLI và giao diện, nhưng không bảo đảm giá trị bị loại khỏi state hoặc plan file. Nếu provider cần gửi bí mật vào thuộc tính của một resource, state có thể lưu giá trị đó. Hãy mã hóa backend, bật state locking, giới hạn quyền đọc state và plan, bảo vệ bản sao lưu, đồng thời cân nhắc tích hợp secret manager để workload lấy bí mật lúc chạy.

Không tạo output chứa mật khẩu, token hoặc private key. Nếu cần xác nhận ứng dụng đã nhận bí mật, kiểm tra trạng thái hoặc log đã được che dữ liệu theo chính sách; không in giá trị bí mật ra màn hình để đối chiếu.

## 4. Rà soát danh tính và quyền truy cập

Phân biệt ít nhất hai loại danh tính: danh tính Terraform runner dùng để quản lý hạ tầng và danh tính runtime mà ứng dụng hoặc máy ảo sử dụng khi hoạt động. Hai danh tính có mục đích khác nhau và cần quyền riêng.

| Danh tính | Nhiệm vụ | Quyền cần xem xét |
|---|---|---|
| Terraform runner | Đọc state, đọc tài nguyên và tạo/cập nhật/hủy tài nguyên lab | Quyền theo resource và thao tác cần thiết; giới hạn trong sandbox và region được giao |
| Workload role | Cho ứng dụng đọc secret, ghi log hoặc truy cập dịch vụ phụ trợ | Chỉ quyền runtime cần thiết; không có quyền quản trị hạ tầng |
| Người vận hành | Xem plan, phê duyệt apply/destroy, điều tra và khôi phục | Quyền theo vai trò; thao tác phá hủy cần kiểm soát riêng |
| Auditor/read-only | Kiểm tra cấu hình, log, tag và trạng thái | Quyền đọc phù hợp; không có quyền ghi hoặc xóa |

Rà soát các điểm sau:

- Pipeline có dùng danh tính ngắn hạn hoặc OIDC/role assumption thay vì access key dài hạn không?
- Terraform runner có quyền quản trị toàn tài khoản vượt quá nhu cầu lab không?
- Quyền `iam:PassRole` có bị giới hạn vào đúng role cần gắn cho workload không?
- Workload role có quyền xóa tài nguyên hoặc thay đổi IAM không cần thiết không?
- Ai có thể đọc state, plan file, secret store và log CI?
- Có tài khoản hoặc access key cũ không còn owner hay không?
- Có quyền truy cập rộng ở security group, bucket policy hoặc network ACL không?

Nguyên tắc quyền tối thiểu không có nghĩa là làm cho runner thiếu quyền cần thiết để hoàn tất công việc. Runner phải có đủ quyền được thiết kế cho thao tác plan/apply/destroy trong sandbox. Nếu quyền bị từ chối, hãy xác định hành động, resource ARN, principal và policy gây ra lỗi, sau đó điều chỉnh có kiểm soát. Không giải quyết lỗi bằng cách gắn `AdministratorAccess` cho mọi danh tính.

Kiểm tra danh tính và policy hiệu lực bằng công cụ của nền tảng, IAM Access Analyzer hoặc policy simulator nếu phù hợp. Xem CloudTrail hoặc audit log để xác định thao tác đã diễn ra, principal nào thực hiện và thời điểm nào. Thu hồi quyền tạm thời sau khi lab kết thúc theo chính sách tổ chức.

## 5. Đánh giá chi phí trước khi dọn dẹp

Chi phí không chỉ đến từ những tài nguyên đang chạy. Một số tài nguyên tiếp tục tính phí khi máy ảo đã dừng hoặc ứng dụng không còn sử dụng:

| Tài nguyên | Khoản phí hoặc rủi ro còn lại | Điều cần kiểm tra |
|---|---|---|
| EC2 instance | Compute, license hoặc phí theo loại instance | Instance đang chạy, dừng hay bị giữ lại |
| EBS volume | Dung lượng lưu trữ dù không gắn vào instance | Volume còn gắn, detached hoặc snapshot liên quan |
| EBS snapshot | Dung lượng snapshot và dữ liệu được giữ | Snapshot do lab tạo, retention và phụ thuộc AMI |
| Elastic IP/public IPv4 | Có thể phát sinh phí khi không còn gắn hoặc theo chính sách địa phương | Địa chỉ đã release chưa |
| NAT Gateway | Phí theo giờ và dữ liệu xử lý | Gateway, route và thời điểm xóa |
| Load balancer | Phí theo thời gian và đơn vị sử dụng | Listener, target group và load balancer còn tồn tại không |
| S3 bucket | Dung lượng, request, object version và dữ liệu lưu | Object, version, delete marker, replication và multipart upload |
| CloudWatch log | Dung lượng lưu và ingest | Log group, retention và export |
| Database/cluster | Compute, storage, backup và snapshot | Instance, cluster, backup window và bản sao tự động |

### Ước tính và theo dõi

Dùng công cụ ước tính như Infracost hoặc calculator của cloud provider để đánh giá chi phí cấu hình trước khi triển khai. Đối chiếu với Cost Explorer hoặc báo cáo billing để hiểu chi phí thực tế đã phát sinh. `terraform plan` mô tả thay đổi tài nguyên; nó không tự tính đầy đủ chi phí, thuế, phí dữ liệu truyền, mức sử dụng thực tế hoặc các khoản phát sinh từ tài nguyên ngoài state.

Đối với môi trường lab, nên có nhãn Project, Owner, Environment và thời hạn hết hạn. Có thể tạo budget hoặc cảnh báo chi phí để phát hiện môi trường bị bỏ quên. Cảnh báo budget thường không tự dừng tài nguyên; cần có người hoặc automation được phê duyệt xử lý khi vượt ngưỡng.

Ghi nhận các nhóm chi phí chính, ước tính trước khi triển khai và so sánh với hóa đơn sau khi dọn dẹp. Một số khoản phí có độ trễ ghi nhận, vì vậy trạng thái tài nguyên đã xóa không đồng nghĩa hóa đơn ngay lập tức bằng không.

## 6. Chuẩn bị kế hoạch dọn dẹp

Trước khi tạo destroy plan, xác nhận phạm vi tài nguyên sẽ bị xóa và những gì cần giữ lại. Đặc biệt, backend lưu Terraform state thường phải được giữ lại trong thời gian cần thiết cho kiểm toán, đối chiếu và phục hồi. Không đưa backend dùng chung hoặc kho state của các dự án khác vào kế hoạch hủy.

### Phân loại tài nguyên

| Nhóm | Ví dụ | Quyết định trước destroy |
|---|---|---|
| Tài nguyên lab do Terraform quản lý | VPC, subnet, EC2, security group, load balancer | Hủy nếu thuộc đúng phạm vi lab |
| Dữ liệu thử nghiệm | Database, object, volume, file upload | Xác nhận có thể xóa; sao lưu nếu bài tập yêu cầu giữ bằng chứng |
| Tài nguyên phụ trợ có chi phí | Snapshot, log group, NAT Gateway, Elastic IP | Kiểm tra owner, retention và khoản phí tiếp tục phát sinh |
| Tài nguyên dùng chung | Backend state, network dùng chung, role dùng chung, DNS zone chung | Giữ lại; không hủy cùng lab nếu không có phê duyệt riêng |
| Tài nguyên ngoài state | Tạo thủ công, do controller hoặc dịch vụ khác tạo | Xác định owner và quy trình dọn riêng |

Đọc các cấu hình bảo vệ như `prevent_destroy`, termination protection, deletion protection của database/load balancer, retention policy và lifecycle của bucket. Những cơ chế này có thể khiến destroy bị từ chối hoặc yêu cầu bước xử lý riêng. Không xóa các bảo vệ chỉ để lệnh destroy chạy được; trước tiên xác minh mục đích, quyền sở hữu và tác động dữ liệu.

### Xác nhận đúng workspace và tài khoản lần cuối

Ngay trước khi tạo destroy plan, chạy lại các lệnh kiểm tra:

```bash
terraform workspace show
aws sts get-caller-identity
terraform state list
```

Đối chiếu kết quả với hồ sơ ở bước đầu. Nếu workspace, account ID, region, backend hoặc danh sách tài nguyên không khớp với phạm vi được phê duyệt, dừng lại. Không dựa vào tên thư mục hoặc tên biến môi trường để phỏng đoán môi trường đích.

## 7. Tạo và xem xét destroy plan

Tạo một plan phá hủy riêng và lưu nó trong vùng làm việc được kiểm soát:

```bash
terraform plan -destroy -out=destroy.tfplan
```

Xem chi tiết plan đã lưu:

```bash
terraform show destroy.tfplan
```

Plan file có thể chứa dữ liệu nhạy cảm. Giới hạn quyền truy cập, không commit vào Git và xóa theo chính sách sau khi hoàn tất. Không đính kèm plan file vào ticket hoặc chia sẻ rộng.

Trước khi phê duyệt, rà soát:

- Tất cả resource address và ID có thuộc môi trường lab được giao không?
- Có tài nguyên dùng chung, production hoặc thuộc nhóm khác trong danh sách xóa không?
- Có database, volume, bucket hoặc snapshot chứa dữ liệu cần giữ không?
- Có tài nguyên bị giữ lại bởi `prevent_destroy` hoặc deletion protection không?
- Có phụ thuộc nào khiến việc xóa thất bại hoặc để lại tài nguyên bên ngoài Terraform không?
- Có resource nào sẽ bị thay thế hoặc xóa do drift mà không nằm trong mục tiêu dọn lab không?
- Có bằng chứng sao lưu và phê duyệt cần thiết cho dữ liệu trước khi hủy không?

Chỉ sau khi người có trách nhiệm xác nhận phạm vi và plan, mới áp dụng chính xác plan đã xem xét:

```bash
terraform apply destroy.tfplan
```

Có thể dùng `terraform destroy` để tạo và áp dụng kế hoạch tương tác trong một số quy trình, nhưng với bài thực hành cần phê duyệt, lưu và xem xét plan riêng sẽ giúp người vận hành biết chính xác tập thay đổi trước khi thực thi. Tránh dùng `-auto-approve` trong môi trường có dữ liệu hoặc tài nguyên dùng chung.

Terraform thường xóa tài nguyên theo thứ tự ngược với quan hệ phụ thuộc trong graph. Tuy nhiên, tài nguyên do hệ thống ngoài Terraform tạo ra, finalizer của Kubernetes, object trong bucket, snapshot hoặc liên kết ở dịch vụ khác có thể cần xử lý bổ sung. Không xóa thủ công một resource khỏi state chỉ để làm danh sách trống: thao tác đó bỏ ánh xạ quản lý mà không xóa đối tượng thật.

## 8. Dọn tài nguyên còn sót ngoài state

Sau khi apply destroy, thực hiện kiểm tra độc lập bằng cloud console, API hoặc công cụ inventory. Tập trung vào các tài nguyên có thể tồn tại ngoài state hoặc vẫn phát sinh chi phí.

### Máy ảo, volume và địa chỉ mạng

- Xác nhận EC2 instance của lab đã ở trạng thái terminated.
- Kiểm tra EBS volume không còn gắn và xác định volume nào cần xóa.
- Kiểm tra snapshot, AMI do lab tạo và snapshot liên quan; giữ lại những bản sao cần thiết theo chính sách.
- Kiểm tra Elastic IP/public IPv4 và release địa chỉ không còn dùng.
- Xác nhận NAT Gateway đã bị xóa và route table không còn tham chiếu tài nguyên lab.
- Kiểm tra load balancer, listener và target group còn sót.

### Bucket, log và dữ liệu lưu trữ

Bucket có versioning có thể còn object version và delete marker ngay cả khi object mới nhất đã bị xóa. Một số bucket còn multipart upload chưa hoàn tất hoặc replication phụ thuộc. Hãy xem xét retention, legal hold và yêu cầu lưu trữ trước khi xóa dữ liệu. Không xóa dữ liệu chỉ để làm cho lệnh destroy hoàn tất nếu chưa xác định quyền sở hữu.

Log group, metric, alarm và bản sao log có thể tiếp tục tồn tại sau khi compute resource bị hủy. Kiểm tra retention và chính sách audit. Nếu log cần giữ để điều tra hoặc tuân thủ, chuyển sang nơi lưu trữ được phê duyệt và xác nhận quyền truy cập trước khi dọn nguồn.

### Tài nguyên tạo bởi hệ thống khác

Controller, autoscaling, Kubernetes operator, dịch vụ managed hoặc người vận hành có thể tạo tài nguyên ngoài Terraform state. Kiểm tra owner tag, event/audit log và quan hệ phụ thuộc để xác định hệ thống chịu trách nhiệm. Dùng quy trình dọn của hệ thống tạo ra tài nguyên đó; không xóa thủ công nếu đối tượng vẫn được controller quản lý.

Nếu cần xóa tài nguyên ngoài Terraform, ghi nhận ID, owner, lý do và kết quả. Nếu tài nguyên cần tiếp tục tồn tại, ghi rõ ngoại lệ và người chịu trách nhiệm. Mục tiêu là không để tài nguyên lab bị bỏ quên, đồng thời không xóa nhầm tài nguyên dùng chung.

## 9. Xác minh sau khi dọn dẹp

Một lần dọn dẹp hoàn tất cần có bằng chứng từ state, cloud inventory và billing.

### Xác minh state

Chạy:

```bash
terraform state list
terraform plan
```

Sau khi toàn bộ tài nguyên được quản lý trong state đã bị hủy, `terraform state list` không nên còn resource instance của lab. State object trong backend vẫn có thể tồn tại với metadata hoặc output rỗng; đó không phải bằng chứng tài nguyên cloud còn chạy. Giữ backend và bản sao state theo chính sách thay vì xóa backend ngay sau destroy.

Plan thông thường sau cleanup không nên đề xuất tạo lại những tài nguyên lab đã hủy. Nếu plan vẫn muốn tạo tài nguyên, có thể cấu hình vẫn khai báo chúng; nếu plan đề xuất xóa, cập nhật hoặc thay thế, cần xác định nguyên nhân. Không chạy apply chỉ để làm plan trống khi chưa hiểu các thay đổi.

### Xác minh cloud inventory

Kiểm tra theo account và region đã ghi nhận. Xác nhận không còn instance, volume, snapshot, địa chỉ IP, NAT Gateway, load balancer, database, bucket/object, log group hoặc tài nguyên khác thuộc Project lab. Dùng cả tag và bộ lọc theo ID đã lưu trong inventory vì một số loại tài nguyên không hỗ trợ tag hoặc có thể bị thiếu tag.

Nếu có nhiều region, kiểm tra từng region thuộc phạm vi bài lab. Nếu tài nguyên có thể tồn tại toàn cục như bucket hoặc IAM role, kiểm tra phạm vi toàn tài khoản. Ghi lại ngoại lệ được giữ lại và người phê duyệt.

### Xác minh chi phí và quyền

Theo dõi Cost Explorer hoặc billing dashboard sau thời gian cập nhật dữ liệu. Kiểm tra xem các khoản compute, storage, network và backup liên quan đến lab có ngừng phát sinh hay không. Một số dữ liệu billing có độ trễ; ghi rõ thời điểm kiểm tra và lên lịch kiểm tra lại nếu cần.

Thu hồi credential tạm thời, access key hoặc role trust không còn cần thiết theo quy trình. Xác nhận các bí mật đã bị lộ đã được xoay vòng và không còn credential cũ hoạt động. Lưu audit log, plan, kết quả inventory và phê duyệt trong kho tài liệu được kiểm soát.

## 10. Xử lý khi destroy thất bại

Không lặp lại `terraform destroy` một cách máy móc. Đọc lỗi và phân loại nguyên nhân:

| Biểu hiện | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| AccessDenied/Forbidden | Runner thiếu quyền hoặc session hết hạn | Xác minh principal, session và policy; cấp đúng quyền cần thiết rồi lập plan lại |
| ResourceInUse/DependencyViolation | Tài nguyên còn phụ thuộc hoặc dịch vụ khác đang sử dụng | Xác định dependency, gỡ liên kết theo quy trình và xem plan mới |
| Bucket not empty | Còn object, version, delete marker hoặc multipart upload | Kiểm tra retention và dữ liệu; dọn theo chính sách rồi tiếp tục |
| Deletion protection enabled | Cơ chế bảo vệ đang bật | Xác minh owner và phê duyệt trước khi tắt bảo vệ |
| State lock | Một tiến trình khác đang thao tác state | Xác định tiến trình giữ lock; không dùng `-lock=false` để bỏ qua |
| Provider timeout/throttling | API chậm, giới hạn request hoặc dịch vụ đang hội tụ | Kiểm tra trạng thái thực tế, chờ có kiểm soát và lập plan mới |
| Terraform đã xóa một phần | Apply bị gián đoạn hoặc một số thao tác thất bại | Đọc state và inventory hiện tại, lập plan mới để tiếp tục từ trạng thái đã xác minh |

Nếu một tài nguyên đã bị xóa thủ công ngoài Terraform, kiểm tra state và API thực tế trước khi tiếp tục. Nếu state còn ánh xạ tới ID không tồn tại, provider có thể xử lý sai khác trong lần refresh hoặc plan tiếp theo. Chỉ dùng các thao tác state như `state rm` trong một quy trình đã hiểu rõ; lệnh này chỉ xóa ánh xạ trong state, không xóa tài nguyên cloud.

## 11. Bài nộp và tiêu chí hoàn thành

Hoàn tất bài lab bằng một hồ sơ có thể kiểm tra lại, gồm:

1. **Inventory trước cleanup:** workspace, backend key, account/region, resource address, ID và tài nguyên ngoài state.
2. **Báo cáo bí mật:** vị trí đã kiểm tra, kết quả quét, credential cần xoay vòng và xác nhận không còn bí mật thật trong mã nguồn đang dùng.
3. **Báo cáo quyền:** principal của Terraform runner, runtime role, quyền đáng chú ý, quyền đã thu hồi và người phê duyệt.
4. **Báo cáo chi phí:** nhóm tài nguyên có chi phí, ước tính hoặc số liệu billing và các khoản cần theo dõi sau cleanup.
5. **Destroy plan đã xem xét:** phạm vi xóa, tài nguyên được giữ lại, lý do và xác nhận phê duyệt.
6. **Bằng chứng cleanup:** state list sau hủy, kết quả inventory theo account/region, tài nguyên ngoại lệ và trạng thái billing.
7. **Hồ sơ cuối:** thời điểm hoàn tất, người thực hiện, người xác nhận và các việc cần theo dõi.

Có thể dùng bảng sau làm checklist:

- [ ] Đúng repository, root module, backend, workspace, account và region.
- [ ] Đã đối chiếu mã nguồn, state và cloud inventory.
- [ ] Đã quét secret trong mã nguồn và lịch sử theo chính sách.
- [ ] Bí mật bị lộ đã được thu hồi hoặc xoay vòng.
- [ ] Terraform runner và runtime role đã được rà soát quyền.
- [ ] Đã đánh giá chi phí và tài nguyên dễ bị bỏ sót.
- [ ] Destroy plan được xem xét và phê duyệt.
- [ ] Đã áp dụng destroy plan đúng phạm vi.
- [ ] Đã kiểm tra tài nguyên ngoài state và các khoản lưu trữ còn lại.
- [ ] Đã xác minh state, cloud inventory và billing.
- [ ] Backend, audit log và bản sao cần lưu được bảo vệ.
- [ ] Credential tạm thời và quyền lab không còn cần thiết đã được thu hồi.

## 12. Tự kiểm tra

1. Vì sao `terraform destroy` thành công chưa chứng minh mọi tài nguyên tạo cho lab đã được dọn sạch?
2. `sensitive = true` bảo vệ cách hiển thị giá trị như thế nào và không bảo vệ những nơi nào?
3. Vì sao Terraform runner và runtime role cần được rà soát riêng?
4. Kể tên ít nhất bốn loại tài nguyên hoặc dữ liệu có thể tiếp tục phát sinh chi phí sau khi EC2 instance đã bị hủy.
5. Vì sao không nên xóa backend state ngay sau khi cleanup?
6. `terraform state rm` khác `terraform destroy` như thế nào?
7. Sau cleanup, cần đối chiếu những nguồn bằng chứng nào trước khi đóng bài lab?

Kết thúc bài thực hành khi bí mật đã được xử lý, quyền truy cập đã được rà soát, chi phí còn lại đã được giải thích và tài nguyên lab đã được xác minh theo cả state lẫn cloud inventory. Lưu bằng chứng và giữ backend theo chính sách để nhóm có thể kiểm toán, đối chiếu và cải thiện quy trình cho lần triển khai tiếp theo.
