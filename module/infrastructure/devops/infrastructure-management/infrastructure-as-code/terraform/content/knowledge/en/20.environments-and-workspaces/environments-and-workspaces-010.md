# Đánh giá rủi ro quyền đọc rộng khi dùng terraform_remote_state

**Chương: Môi trường và workspace**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi chia hạ tầng thành nhiều root module hoặc state riêng, một stack đôi khi cần sử dụng thông tin do stack khác tạo ra. Data source **terraform_remote_state** cho phép đọc root outputs từ state của một cấu hình khác, nhưng quyền truy cập backend để đọc dữ liệu đó có thể rộng hơn nhiều so với những giá trị mà HCL consumer sử dụng.

Điểm cần đánh giá là ranh giới bảo mật của state. Một consumer có thể chỉ tham chiếu **vpc_id**, nhưng danh tính dùng để đọc remote state thường phải có quyền truy cập snapshot state đầy đủ. Snapshot có thể chứa thuộc tính nhạy cảm của nhiều resource và output khác. Vì vậy, không nên xem **terraform_remote_state** như một cơ chế cấp quyền riêng cho từng output.

Bài học này phân tích cách hoạt động của data source, phạm vi dữ liệu có thể bị lộ, cách giới hạn quyền đọc theo state key hoặc workspace, cách tách state theo trust boundary và những lựa chọn khác để chia sẻ dữ liệu giữa các stack.

## 1. Vì sao cần chia sẻ dữ liệu giữa các state?

Một hệ thống Terraform có thể chia thành nhiều root module để tách vòng đời, quyền sở hữu, backend hoặc nhóm vận hành. Ví dụ:

~~~text
network stack
  ├── VPC
  ├── subnets
  └── route tables

application stack
  ├── compute
  ├── load balancer
  └── application security groups

data stack
  ├── database
  ├── storage
  └── backup configuration
~~~

Application stack có thể cần VPC ID và subnet IDs do network stack tạo. Data stack có thể cần security group ID hoặc subnet IDs. Những thông tin này tạo mối liên hệ giữa các stack dù chúng có state độc lập.

Một cách truyền dữ liệu là dùng output của stack nguồn rồi đọc bằng **terraform_remote_state** trong stack đích. Cách này thuận tiện vì consumer nhận được giá trị trực tiếp từ state mà Terraform đã cập nhật.

Tuy nhiên, chia state không tự động tạo ranh giới bảo mật. Nếu mọi stack đều được cấp quyền đọc toàn bộ state của nhau, việc tách state chỉ còn mang ý nghĩa tổ chức và vòng đời; dữ liệu bên trong vẫn có thể bị truy cập rộng.

## 2. terraform_remote_state hoạt động như thế nào?

**terraform_remote_state** là data source tích hợp của Terraform, dùng backend được chỉ định để đọc state snapshot từ một cấu hình khác. Trong biểu thức HCL, consumer truy cập các root outputs của snapshot thông qua thuộc tính **outputs**.

Ví dụ stack network công bố output:

~~~hcl
output "vpc_id" {
  description = "VPC ID used by application workloads"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Private subnet IDs keyed by logical name"
  value = {
    app_a = aws_subnet.private["app_a"].id
    app_b = aws_subnet.private["app_b"].id
  }
}
~~~

Stack application đọc state của network:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "network/production/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  vpc_id     = data.terraform_remote_state.network.outputs.vpc_id
  subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
~~~

Trong ví dụ:

- **backend** chỉ định loại backend dùng để đọc state.
- **config** cung cấp các tham số cần thiết để định vị state.
- **outputs** là map chứa các root outputs của state snapshot.
- **locals** đặt tên lại dữ liệu để consumer sử dụng trong cấu hình.

Data source không tạo một provider configuration AWS để đọc state. Nó dùng backend được khai báo trong chính data source và credential mà backend đó nhận từ môi trường chạy Terraform. Cần phân biệt credential truy cập state với credential của AWS provider dùng để tạo tài nguyên.

## 3. Chỉ dùng output không có nghĩa chỉ đọc được output

Đây là điểm bảo mật quan trọng nhất khi dùng **terraform_remote_state**.

Trong HCL, consumer chỉ được cung cấp giao diện root outputs thông qua **data.terraform_remote_state.network.outputs**. Tuy nhiên, để lấy các output đó, Terraform phải truy cập state snapshot ở backend. Quyền backend được cấp cho danh tính chạy Terraform thường là quyền đọc snapshot state, chứ không phải một quyền riêng chỉ đọc một output cụ thể.

State snapshot có thể chứa:

- Thuộc tính của resource và data source đã được quản lý.
- Các giá trị do provider trả về.
- Output của root module.
- Giá trị nhạy cảm được lưu trong state.
- Metadata cần cho Terraform theo dõi resource và provider.

Do đó, nếu consumer được cấp quyền đọc state của network stack, người có thể sử dụng cùng credential hoặc danh tính đó có thể truy cập dữ liệu state rộng hơn VPC ID mà HCL đang tham chiếu.

Hãy phân biệt hai phạm vi:

| Phạm vi | Ý nghĩa |
|---|---|
| Giao diện HCL | Consumer tham chiếu root outputs qua thuộc tính outputs |
| Quyền backend | Danh tính phải có quyền đọc state snapshot theo cơ chế của backend |

Không suy luận quyền backend từ những thuộc tính mà HCL consumer đang sử dụng. Việc một module chỉ đọc một output không làm backend tự giới hạn quyền ở output đó.

## 4. Vì sao state có thể chứa dữ liệu nhạy cảm?

State không chỉ lưu những giá trị được khai báo trong output. Nó còn ghi nhận nhiều thuộc tính resource mà provider trả về hoặc Terraform cần cho vòng đời quản lý.

Ví dụ, state có thể chứa:

- Database endpoint, username hoặc thuộc tính cấu hình kết nối.
- Connection string hoặc password do một resource/data source quản lý.
- Thông tin định danh tài khoản, project, subscription hoặc mạng nội bộ.
- Các giá trị được đánh dấu sensitive trong HCL.
- Thông tin chi tiết về cấu hình hạ tầng và quan hệ giữa các resource.

Một số giá trị không phải secret theo nghĩa mật khẩu nhưng vẫn có thể nhạy cảm về vận hành hoặc bảo mật, chẳng hạn internal hostname, private IP, tên bucket, cấu trúc mạng, account ID hoặc policy.

Khi đánh giá dữ liệu trong state, cần xem xét cả bí mật xác thực và thông tin có thể giúp người khác lập bản đồ hệ thống.

## 5. Thuộc tính sensitive không phải ranh giới truy cập

Khai báo **sensitive = true** giúp Terraform che giá trị trong một số đầu ra hiển thị, chẳng hạn plan hoặc output CLI. Nó không có nghĩa giá trị bị loại khỏi state hoặc được mã hóa riêng khỏi người có quyền đọc state.

Ví dụ:

~~~hcl
output "database_password" {
  description = "Password used by the application"
  value       = var.database_password
  sensitive   = true
}
~~~

Giá trị password vẫn có thể được lưu trong state snapshot. Người có quyền đọc state cần được xem là có khả năng tiếp cận dữ liệu đó, bất kể CLI có che giá trị hay không.

Tương tự, đánh dấu một output sensitive không biến **terraform_remote_state** thành cơ chế phân quyền theo output. Không dùng sensitive để thay thế IAM, RBAC, quyền backend hoặc kho bí mật chuyên dụng.

Nguyên tắc an toàn:

- Không đưa password, token, private key hoặc secret vào output chỉ để chia sẻ giữa stack.
- Không xuất dữ liệu nhạy cảm nếu consumer không thực sự cần.
- Không cho rằng giá trị bị che trong CLI thì không thể đọc từ state.
- Bảo vệ state và backup state theo cùng mức độ nhạy cảm với dữ liệu bên trong.

## 6. Mô hình đe dọa khi cấp quyền đọc state rộng

Rủi ro xuất hiện khi danh tính consumer có thể đọc state của một stack vượt quá nhu cầu công việc.

Một số tình huống:

1. Pipeline application chỉ cần VPC ID nhưng role của nó có quyền đọc mọi object trong bucket state.
2. Một team được cấp quyền đọc toàn bộ workspace dù chỉ cần một output từ workspace network.
3. Credential dùng để đọc state bị lộ trong log, runner hoặc máy developer; kẻ có credential có thể tải snapshot state.
4. Một state chứa database password và private endpoint được chia sẻ cho nhiều consumer không cùng mức tin cậy.
5. Một bucket policy cấp quyền đọc theo wildcard cho toàn bộ prefix môi trường production.
6. Bản state cũ hoặc version backup vẫn chứa secret đã bị loại khỏi cấu hình hiện tại.

Tác động có thể gồm lộ secret, lộ sơ đồ hạ tầng, truy cập thông tin nội bộ, tăng khả năng dò tìm tài nguyên hoặc mở rộng phạm vi của một sự cố credential.

Rủi ro không chỉ đến từ người dùng độc hại. Một job CI/CD chạy với role quá rộng, một log được chia sẻ không đúng nhóm hoặc một credential cũ chưa bị thu hồi cũng có thể làm dữ liệu state bị lộ.

## 7. Đánh giá phạm vi quyền trước khi dùng terraform_remote_state

Trước khi cấp quyền đọc state, hãy trả lời:

- Consumer cần chính xác những giá trị nào?
- State nguồn đang lưu những thuộc tính hoặc output nhạy cảm nào?
- Ai có thể sử dụng credential của consumer?
- Danh tính đó có quyền đọc state key, prefix, bucket hoặc workspace nào?
- Có thể giới hạn quyền tới một object hoặc một workspace riêng không?
- Backend có yêu cầu quyền bổ sung như list, decrypt hoặc truy cập metadata không?
- State có version cũ chứa dữ liệu nhạy cảm không?
- Consumer có thực sự cần đọc state trực tiếp hay có thể nhận dữ liệu qua một giao diện hẹp hơn?

Đánh giá theo danh tính thực thi, không chỉ theo mã HCL. Cùng một đoạn terraform_remote_state có thể có phạm vi truy cập rất khác tùy IAM role, service account, Azure identity, workspace permission hoặc credential trên runner.

## 8. Nguyên tắc least privilege cho remote state

Danh tính đọc state chỉ nên được cấp quyền cần thiết để đọc đúng state mà consumer cần.

Các nguyên tắc:

1. Dùng danh tính riêng cho từng pipeline hoặc nhóm consumer có trust level tương tự.
2. Giới hạn quyền đọc theo bucket, container, object key, prefix hoặc workspace khi backend hỗ trợ.
3. Không cấp quyền ghi, xóa hoặc quản trị backend cho consumer chỉ cần đọc.
4. Không dùng wildcard bao phủ mọi môi trường nếu consumer chỉ cần một môi trường.
5. Tách quyền đọc state khỏi quyền tạo hoặc xóa tài nguyên cloud khi phù hợp.
6. Dùng credential ngắn hạn hoặc workload identity thay cho access key dài hạn.
7. Bật audit log và theo dõi các lần đọc state.
8. Thu hồi quyền khi pipeline hoặc consumer không còn cần dữ liệu.

Quyền cụ thể khác nhau theo backend. Ví dụ S3 có thể cần quyền đọc object và quyền giải mã nếu object dùng SSE-KMS; GCS và AzureRM có mô hình IAM/RBAC riêng; HCP Terraform dùng quyền workspace và state tương ứng. Không sao chép một policy mẫu giữa các backend mà không xác minh các API thực tế mà Terraform gọi.

## 9. Ví dụ: giới hạn quyền đọc S3 state theo object key

Giả sử network production state được lưu ở:

~~~text
s3://company-terraform-state/network/production/terraform.tfstate
~~~

Pipeline application chỉ cần đọc state object này. IAM policy có thể được thiết kế để chỉ cấp quyền đọc object được chỉ định và các quyền bổ sung thực sự cần cho cấu hình backend. Ví dụ khái niệm:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject"
      ],
      "Resource": "arn:aws:s3:::company-terraform-state/network/production/terraform.tfstate"
    }
  ]
}
~~~

Đây là ví dụ minh họa phạm vi object, không phải policy triển khai đầy đủ cho mọi cấu hình. Backend, workspace, lock file, mã hóa KMS và các tính năng bucket có thể yêu cầu thêm quyền. Hãy kiểm tra tài liệu S3 backend và CloudTrail/IAM Access Analyzer để xác định quyền thực tế cần thiết.

Không cấp **s3:GetObject** cho toàn bộ bucket nếu consumer chỉ cần một key. Cũng cần xem xét quyền **s3:ListBucket**, quyền đọc các object version và quyền giải mã KMS; chỉ cấp khi quy trình thực tế yêu cầu.

## 10. Tách state theo trust boundary

Giới hạn IAM theo key là một lớp kiểm soát. Một cách giảm rủi ro sâu hơn là thiết kế state boundary phù hợp với nhóm người và hệ thống được phép đọc dữ liệu.

Ví dụ:

~~~text
state storage
├── network-public-contract/
│   └── production.tfstate
├── application-private/
│   └── production.tfstate
└── data-restricted/
    └── production.tfstate
~~~

Trong mô hình này:

- Network contract chỉ chứa dữ liệu cần chia sẻ và được phép đọc rộng hơn.
- Application state giữ thuộc tính nội bộ của workload.
- Data state có quyền đọc hạn chế vì có thể chứa thông tin nhạy cảm hơn.

Không nên tạo một state khổng lồ chứa tất cả tài nguyên rồi cấp quyền đọc cho mọi consumer chỉ vì một số output được chia sẻ. Hãy chia state theo ownership, vòng đời và mức độ tin cậy.

Việc tách state có chi phí: cần quản lý dependency giữa stack, quy trình apply theo thứ tự, xử lý drift và phối hợp thay đổi giao diện. Ranh giới nên phản ánh nhu cầu thực tế, không tách nhỏ đến mức mọi thao tác đều cần nhiều stack phối hợp.

## 11. Công bố contract dữ liệu riêng để chia sẻ

Nếu nhiều consumer chỉ cần một số định danh hạ tầng, có thể tạo một giao diện dữ liệu riêng thay vì cấp quyền đọc state nội bộ.

Ví dụ network stack xuất thông tin không bí mật vào một kho cấu hình:

~~~hcl
resource "aws_ssm_parameter" "network_contract" {
  name  = "/platform/production/network/vpc-id"
  type  = "String"
  value = aws_vpc.main.id
}
~~~

Consumer đọc giá trị qua data source phù hợp:

~~~hcl
data "aws_ssm_parameter" "network_vpc_id" {
  name = "/platform/production/network/vpc-id"
}

locals {
  vpc_id = data.aws_ssm_parameter.network_vpc_id.value
}
~~~

Ví dụ dùng AWS Systems Manager Parameter Store để công bố một giá trị cụ thể. IAM có thể cấp quyền đọc parameter đó thay vì cấp quyền đọc toàn bộ Terraform state. Cần chọn loại parameter, mã hóa và policy phù hợp với độ nhạy của dữ liệu.

Với secret, dùng kho quản lý secret như AWS Secrets Manager, Azure Key Vault hoặc Google Secret Manager theo nền tảng. Không dùng output Terraform hay state làm nơi phân phối secret cho consumer.

## 12. Các lựa chọn thay thế khác

Tùy loại dữ liệu, có thể dùng:

| Nhu cầu | Cơ chế phù hợp | Lưu ý |
|---|---|---|
| ID hoặc endpoint được công bố cho nhiều stack | Parameter Store, config registry hoặc service catalog | Phân quyền theo parameter/key |
| Password, token hoặc private key | Secrets Manager, Key Vault hoặc Secret Manager | Dùng quyền truy cập secret và rotation |
| Địa chỉ dịch vụ động | DNS hoặc service discovery | Phù hợp với dữ liệu định tuyến |
| Metadata triển khai không nhạy cảm | CI/CD artifact hoặc hệ thống configuration | Kiểm soát thời hạn và quyền đọc |
| Chia sẻ output trong hệ sinh thái HCP Terraform | Remote state sharing/workspace permissions | Xác minh phạm vi quyền state theo nền tảng |
| Giá trị được tính lại an toàn | Data source từ API của dịch vụ | Có thể tránh phụ thuộc vào state khác |

Nếu dùng HCP Terraform hoặc nền tảng tương tự, hãy xác minh quyền đọc workspace/state được cấp ở mức nào. Không giả định rằng giao diện hiển thị một số output đồng nghĩa hệ thống có thể áp dụng ACL riêng cho từng output.

## 13. Giữ output nhỏ và ổn định

Nếu vẫn cần dùng **terraform_remote_state**, hãy thiết kế output như một contract công khai giữa các stack.

Một output phù hợp thường:

- Không chứa secret.
- Có ý nghĩa ổn định với consumer.
- Chỉ cung cấp dữ liệu cần thiết để tích hợp.
- Có description rõ ràng.
- Có kiểu dữ liệu nhất quán.
- Không phụ thuộc quá sâu vào tên resource nội bộ.

Ví dụ:

~~~hcl
output "network_contract" {
  description = "Non-sensitive identifiers required by application stacks"
  value = {
    vpc_id = aws_vpc.main.id
    private_subnet_ids = {
      app_a = aws_subnet.private["app_a"].id
      app_b = aws_subnet.private["app_b"].id
    }
  }
}
~~~

Consumer tham chiếu contract:

~~~hcl
locals {
  network = data.terraform_remote_state.network.outputs.network_contract
}
~~~

Gom các giá trị liên quan vào một object có thể giúp contract rõ ràng. Tuy nhiên, output gọn không làm quyền backend hẹp hơn. Nếu snapshot vẫn chứa dữ liệu nhạy cảm khác, người đọc state vẫn có thể truy cập chúng.

## 14. Backend credentials và provider credentials là hai quyền khác nhau

Trong một cấu hình Terraform, có thể tồn tại ít nhất hai nhóm quyền:

- **Backend identity:** truy cập nơi lưu state, lock object hoặc workspace state.
- **Provider identity:** gọi API của nền tảng để đọc hoặc thay đổi tài nguyên cloud.

Ví dụ, pipeline có thể dùng một role để đọc network state trong S3 và một role khác để tạo tài nguyên application trong AWS. Việc tách hai danh tính giúp giới hạn phạm vi quyền và audit rõ hơn.

Không nên cấp quyền quản trị toàn bộ cloud chỉ để pipeline đọc một state object. Ngược lại, không nên cấp quyền ghi/xóa state cho consumer chỉ cần tham chiếu output.

Hãy kiểm tra credential thực tế được dùng trong CI/CD. Một job có thể nhận quyền backend từ environment hoặc role của runner và quyền provider từ assume role riêng. Nếu cả hai cùng dùng một role rộng, việc tách trong HCL không tạo ra ranh giới quyền thật.

## 15. Rủi ro từ workspace và state key dùng chung

Workspace là cách tách state theo backend, nhưng không tự động bảo đảm mỗi workspace có một ranh giới quyền độc lập.

Một số rủi ro:

- Một role có quyền đọc mọi state trong bucket hoặc workspace organization.
- Quy tắc key/prefix dùng chung giữa staging và production.
- Consumer dùng nhầm workspace hoặc state key.
- Một workspace chứa nhiều loại tài nguyên với mức độ nhạy cảm khác nhau.
- Quyền quản trị backend cho phép đọc các phiên bản state cũ.

Hãy tách workspace, bucket, container, account hoặc project khi cần ranh giới bảo mật rõ hơn. Với production và môi trường có dữ liệu nhạy cảm, có thể dùng backend hoặc tài khoản riêng cùng role riêng.

Tên workspace không phải cơ chế phân quyền. Cần kiểm tra policy của backend và danh tính đang thực thi.

## 16. Kiểm soát terraform_remote_state trong CI/CD

Pipeline là nơi thường xuyên đọc remote state bằng service identity. Nên xây dựng các guardrail:

1. Mỗi pipeline dùng identity riêng hoặc identity theo nhóm workload có cùng trust level.
2. Chỉ cấp quyền đọc state nguồn cụ thể.
3. Xác nhận môi trường và backend key trước plan.
4. Không in state JSON hoặc credential ra log.
5. Lưu plan artifact ở kho riêng tư và giới hạn thời hạn.
6. Bật audit log cho backend và identity provider.
7. Kiểm tra dependency giữa stack để tránh consumer dùng state sai môi trường.
8. Thu hồi credential và quyền đọc khi pipeline ngừng hoạt động.

Có thể thêm kiểm tra policy để phát hiện các cấu hình **terraform_remote_state** trỏ vào state key rộng hoặc sai môi trường. Policy nên kiểm tra cả nguồn state và quy tắc identity ở backend; chỉ quét HCL không đủ để chứng minh quyền thực tế.

Ví dụ quy ước key:

~~~text
network/production/terraform.tfstate
network/staging/terraform.tfstate
application/production/terraform.tfstate
application/staging/terraform.tfstate
~~~

Consumer production chỉ nên đọc key production được phê duyệt. Không dùng wildcard key khi không có nhu cầu rõ ràng.

## 17. Quản lý thay đổi và vòng đời output

Output là hợp đồng giữa producer và consumer. Khi producer đổi tên hoặc xóa output, consumer có thể không còn đọc được dữ liệu và plan sẽ thất bại.

Quy trình thay đổi nên gồm:

1. Xác định consumer nào đang sử dụng output.
2. Thêm output mới trước khi loại output cũ nếu cần chuyển đổi.
3. Cập nhật consumer và triển khai theo thứ tự.
4. Xác nhận consumer đã chuyển sang contract mới.
5. Chỉ sau đó mới xóa output cũ.

Không nên dùng remote state để tạo dependency ngầm không được tài liệu hóa. Ghi rõ producer, consumer, output contract, môi trường và nhóm sở hữu.

Khi khôi phục state cũ, cần xem xét các output đã thay đổi và các consumer đang dựa trên giá trị mới. Khôi phục snapshot không tự động khôi phục tài nguyên hoặc đồng bộ các stack phụ thuộc.

## 18. Xử lý khi nghi ngờ state bị đọc trái phép

Nếu phát hiện identity không phù hợp đã đọc state:

1. Xác định backend, state key/workspace và thời điểm truy cập.
2. Tra cứu audit log để xác định identity, nguồn truy cập và hành động.
3. Thu hồi hoặc xoay vòng credential có liên quan.
4. Đánh giá state snapshot và version cũ có chứa secret nào.
5. Xoay vòng secret có nguy cơ bị lộ; không chỉ xóa output khỏi HCL.
6. Thu hẹp IAM/RBAC và kiểm tra các role/pipeline khác có cùng quyền.
7. Kiểm tra log, artifact, cache và backup có thể chứa state.
8. Ghi nhận sự cố và cập nhật ranh giới state hoặc cơ chế chia sẻ dữ liệu.

Xóa một output khỏi cấu hình không làm secret biến mất khỏi mọi state version, backup hoặc artifact đã tạo trước đó. Nếu secret có thể đã bị đọc, hãy xử lý như một sự cố lộ credential và xoay vòng theo quy trình.

## 19. Những lỗi thường gặp

| Lỗi | Rủi ro | Cách khắc phục |
|---|---|---|
| Nghĩ consumer chỉ đọc output nên chỉ cần quyền output | Quyền backend có thể cho phép đọc toàn bộ snapshot | Đánh giá quyền đọc state đầy đủ |
| Dùng sensitive như cơ chế bảo mật state | Giá trị vẫn có thể nằm trong snapshot | Bảo vệ backend và không lưu secret không cần thiết |
| Cấp quyền đọc cả bucket cho một consumer | Lộ state của nhiều môi trường hoặc stack | Giới hạn theo key/prefix/workspace |
| Dùng một state cho nhiều trust level | Consumer ít tin cậy có thể đọc dữ liệu nội bộ | Tách state theo trust boundary |
| Dùng remote state làm secret store | Mở rộng quyền đọc secret cho consumer | Dùng dịch vụ quản lý secret |
| Dùng chung backend và role cho mọi pipeline | Khó giới hạn và audit | Tách identity và quyền theo workload |
| Chỉ kiểm tra HCL mà không kiểm tra IAM | Cấu hình trông hẹp nhưng credential vẫn rộng | Kiểm tra policy và danh tính thực thi |
| Không kiểm tra state version cũ | Secret cũ vẫn có thể được đọc | Quản lý retention, quyền đọc version và rotation |
| Dùng workspace name như ranh giới bảo mật | Workspace không tự giới hạn quyền | Cấu hình RBAC/backend policy riêng |
| Không tài liệu hóa output contract | Consumer phụ thuộc ngầm và dễ hỏng khi nâng cấp | Quản lý version và quy trình thay đổi output |

## 20. Checklist trước khi cấp quyền đọc remote state

- [ ] Đã xác định chính xác consumer cần output nào.
- [ ] Đã kiểm kê dữ liệu nhạy cảm trong state nguồn.
- [ ] Đã hiểu quyền backend cần thiết để đọc snapshot.
- [ ] Đã xác định identity thực tế của local run hoặc CI/CD job.
- [ ] Quyền đọc được giới hạn theo state key, prefix hoặc workspace khi backend hỗ trợ.
- [ ] Consumer không có quyền ghi hoặc xóa state nếu không cần.
- [ ] Secret không được phân phối qua remote state.
- [ ] Sensitive được xem là kiểm soát hiển thị, không phải quyền truy cập.
- [ ] Đã xem xét state version, backup và audit log.
- [ ] Có phương án thay thế nếu consumer không nên đọc state đầy đủ.
- [ ] Producer và consumer có contract, owner và quy trình nâng cấp rõ ràng.
- [ ] Quyền được rà soát và thu hồi khi không còn cần thiết.

## 21. Kết luận

**terraform_remote_state** giúp các root module chia sẻ root outputs từ một state khác, nhưng quyền đọc backend không được giới hạn tự động theo output mà HCL consumer tham chiếu. Người có quyền đọc snapshot state có thể tiếp cận nhiều dữ liệu hơn, bao gồm thuộc tính resource và giá trị nhạy cảm được lưu trong state.

Trước khi sử dụng, hãy đánh giá nội dung state, identity thực thi và quyền backend thực tế. Áp dụng least privilege theo key hoặc workspace, tách state theo trust boundary, giữ output nhỏ và không dùng state làm secret store. Với dữ liệu cần chia sẻ rộng hơn, hãy cân nhắc Parameter Store, configuration registry, service discovery hoặc cơ chế chuyên dụng có thể cấp quyền ở mức dữ liệu cần thiết.

Thiết kế đúng ranh giới state giúp các stack vẫn có thể kết hợp với nhau mà không buộc mọi consumer phải được tin cậy như nhóm sở hữu toàn bộ hạ tầng nguồn.
