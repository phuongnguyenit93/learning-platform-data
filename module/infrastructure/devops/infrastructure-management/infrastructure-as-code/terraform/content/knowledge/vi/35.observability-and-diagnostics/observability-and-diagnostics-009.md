# Nhận diện trường hợp cấu hình đúng nhưng provider có lỗi hoặc giới hạn

## Mục tiêu

Một cấu hình Terraform có thể hợp lệ về cú pháp, vượt qua terraform validate và tạo được plan, nhưng vẫn thất bại khi provider gọi API của cloud hoặc dịch vụ đích. Nguyên nhân có thể nằm ở quyền truy cập, quota, giới hạn API, eventual consistency, timeout, khác biệt giữa schema provider và API, lỗi phiên bản plugin hoặc hành vi của dịch vụ. Những tình huống này cần được chẩn đoán theo từng lớp thay vì liên tục sửa HCL hoặc chạy apply lại.

Provider là lớp chuyển đổi giữa Terraform và API bên ngoài. Provider đọc schema, xác thực cấu hình, chuyển resource arguments thành API request, xử lý response và đồng bộ kết quả vào state. Provider cũng có thể chuẩn hóa giá trị, retry một số lỗi tạm thời, che khác biệt do API và quyết định thuộc tính nào cần replace. Vì vậy, lỗi có thể phát sinh dù HCL không sai.

Bài học thuộc module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương **Quan sát và chẩn đoán**, bài này tập trung nhận diện trường hợp cấu hình đúng nhưng provider có lỗi hoặc giới hạn, thu thập bằng chứng và chọn cách xử lý an toàn.

Sau khi hoàn thành, bạn có thể:

- Phân biệt lỗi HCL, lỗi schema, lỗi provider, lỗi API và lỗi môi trường chạy.
- Đọc thông báo lỗi để xác định giai đoạn và request có vấn đề.
- Kiểm tra provider version, lock file, alias, region, account và identity.
- Nhận diện throttling, quota, eventual consistency và giới hạn dịch vụ.
- Hiểu tác động của timeout, retry và parallelism.
- Nhận biết khác biệt giữa provider schema, API behavior và giá trị thực tế trong state.
- Điều tra diff lặp lại, drift, ForceNew và lỗi read-after-write.
- Xử lý apply thất bại một phần mà không tạo resource trùng hoặc làm hỏng state.
- Thu thập log an toàn và xây dựng báo cáo lỗi provider có thể tái hiện.
- Chọn workaround hoặc nâng cấp provider dựa trên bằng chứng.

## Vì sao HCL đúng nhưng thao tác vẫn thất bại?

Terraform có nhiều lớp xử lý. terraform validate chủ yếu kiểm tra cấu trúc cấu hình và các ràng buộc tĩnh mà Terraform biết; nó không chứng minh API đích sẽ chấp nhận mọi request, identity có đủ quyền hoặc dịch vụ đang sẵn sàng.

~~~mermaid
flowchart TD
    A[HCL configuration] --> B[Terraform core validation]
    B --> C[Provider schema and configuration]
    C --> D[Plan and refresh]
    D --> E[Provider API request]
    E --> F[Remote service]
    F --> G[Provider response handling]
    G --> H[Terraform state]
    F -->|API error| I[Error diagnosis]
    G -->|Plugin or mapping issue| I
    I --> J[Fix config, identity, version or service dependency]
~~~

Một cấu hình có thể qua lớp A và B nhưng thất bại ở C đến H. Ví dụ:

- Resource type tồn tại nhưng service API chưa bật trong account.
- Field hợp lệ theo schema nhưng giá trị vượt quota hoặc không được region hỗ trợ.
- Provider dùng credential đúng định dạng nhưng identity không có quyền trên resource cụ thể.
- API trả 202 Accepted, resource chưa sẵn sàng khi provider đọc lại.
- API throttling do nhiều resource được tạo đồng thời.
- Provider version có bug khi chuyển đổi một field hoặc xử lý response.
- Dịch vụ chuẩn hóa giá trị khác với giá trị HCL, tạo diff lặp lại.

Điều quan trọng là xác định lỗi xảy ra ở giai đoạn nào và lớp nào sở hữu hành vi đó.

## Phân loại lỗi theo giai đoạn

| Giai đoạn | Dấu hiệu | Hướng kiểm tra |
|---|---|---|
| init | Không tải được provider, checksum mismatch, version conflict | Required provider, lock file, registry/mirror, network |
| Provider configuration | Thiếu endpoint, region hoặc credential | Provider block, environment, alias, identity |
| Schema/validation | Unsupported argument, invalid type hoặc block | Provider version/schema và resource documentation |
| Plan/refresh | Read API thất bại, state không khớp, provider crash | Remote object, permission, API response và provider logs |
| Apply/create | API từ chối request, quota, throttling hoặc timeout | Request parameters, quota, retry, service health |
| Apply/update | Update không hỗ trợ hoặc provider yêu cầu replacement | API capability, schema ForceNew và lifecycle |
| Read-after-write | Create thành công nhưng lần đọc kế tiếp chưa thấy object | Eventual consistency và provider retry |
| Delete | Resource đã bị xóa ngoài Terraform hoặc API không còn truy cập | Remote inventory, state và delete semantics |
| State refresh | Giá trị thay đổi liên tục hoặc diff không ổn định | API normalization, computed fields và provider bug |

Không gộp tất cả thành “Terraform lỗi”. Ghi lại lệnh/giai đoạn, resource address, provider source/version, error code và thời điểm để khoanh vùng.

## Bắt đầu bằng provider version và schema

Provider schema thay đổi theo phiên bản. Một field có thể được thêm, đổi kiểu, đổi default hoặc thay đổi cách xử lý replacement. Provider cũ có thể không hiểu thuộc tính mới; provider mới có thể sửa bug hoặc thay đổi behavior.

### Khóa phiên bản provider

Ví dụ khai báo version constraint:

~~~hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}
~~~

Constraint cho biết phạm vi phiên bản được chấp nhận. File .terraform.lock.hcl ghi lại phiên bản provider đã chọn và checksum tương ứng để các lần init có thể cài cùng một binary đã được xác minh. Commit lock file vào source control theo quy trình của dự án.

Không dùng terraform init -upgrade như phản xạ đầu tiên khi gặp lỗi production. Upgrade có thể thay đổi schema, default, diff behavior hoặc yêu cầu Terraform CLI mới hơn. Trước khi nâng cấp:

1. Đọc release notes và changelog của provider.
2. Xác định phiên bản hiện tại trong lock file.
3. Tạo nhánh hoặc workspace thử nghiệm.
4. Chạy init/plan và review diff trên môi trường an toàn.
5. Kiểm tra resource có thay đổi replacement hoặc state migration không.
6. Chỉ cập nhật lock file sau khi đã đánh giá kết quả.

### Kiểm tra schema mà Terraform đang sử dụng

Có thể xuất provider schema để xác minh tên argument, kiểu dữ liệu, nested block và thuộc tính computed:

~~~bash
terraform providers schema -json
~~~

Schema cho biết provider binary hiện tại công bố gì; nó không mô tả đầy đủ mọi giới hạn runtime của API. Hãy đối chiếu thêm tài liệu provider version đang khóa và tài liệu API của dịch vụ.

### Provider source và lock file

Kiểm tra provider source address, namespace và version constraint. Hai provider có tên hiển thị giống nhau nhưng source khác nhau có thể là hai implementation khác nhau. Trong môi trường có registry mirror, kiểm tra mirror cung cấp đúng version và checksum.

Không sửa tay checksum trong lock file để vượt qua lỗi. Nếu checksum không khớp, xác minh nguồn binary, mirror và quy trình phân phối provider trước khi tiếp tục.

## Kiểm tra provider configuration, alias và identity

Một cấu hình đúng có thể gọi nhầm account, project, subscription hoặc region nếu provider alias và environment không được truyền như dự định.

~~~hcl
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "shared_network"
  region = var.network_region

  assume_role {
    role_arn = var.network_read_role_arn
  }
}

data "aws_vpc" "shared" {
  provider = aws.shared_network
  id       = var.shared_vpc_id
}
~~~

Khi lỗi chỉ xuất hiện ở một resource, kiểm tra resource đó đang dùng provider mặc định hay alias. Child module có thể cần được truyền provider configuration tường minh:

~~~hcl
module "network_consumer" {
  source = "./modules/network-consumer"

  providers = {
    aws = aws.shared_network
  }
}
~~~

### Những câu hỏi cần xác minh

- Provider đang gọi đúng account/project/subscription không?
- Region có hỗ trợ loại resource và tính năng đang dùng không?
- Credential lấy từ environment, profile, OIDC hay assume role?
- Role session có hết hạn hoặc bị giới hạn bởi session policy không?
- Child module có nhận đúng provider alias không?
- Runner có dùng cùng identity như khi kiểm tra thủ công không?
- Có biến môi trường như AWS_PROFILE, ARM_*, GOOGLE_* hoặc endpoint override làm thay đổi credential chain không?

Lệnh kiểm tra identity nên được chạy bằng đúng shell và identity của pipeline. Ví dụ AWS có thể dùng aws sts get-caller-identity; Azure và Google Cloud có công cụ tương ứng để hiển thị principal hiện tại. Chỉ kiểm tra danh tính, không in access token hoặc secret ra log.

### Authentication khác authorization

Authentication trả lời “request được gửi bởi ai”; authorization quyết định principal đó có được thực hiện action trên resource hay không. 401 hoặc Unauthenticated thường gợi ý credential thiếu, sai hoặc hết hạn. 403 hoặc AccessDenied thường gợi ý permission, trust policy, resource policy hoặc organization policy.

Tuy nhiên, mã lỗi không phải lúc nào cũng tuyệt đối: một số dịch vụ trả 404 để che resource mà caller không có quyền nhìn thấy. Đọc error code, request ID và audit log của dịch vụ trước khi kết luận.

## API validation và giới hạn dịch vụ

Provider schema kiểm tra những điều mà provider biết trước khi gọi API. Dịch vụ đích vẫn có thể áp dụng thêm quy tắc:

- Tên resource có giới hạn ký tự/độ dài hoặc phải duy nhất toàn cục.
- Một loại instance/SKU không có ở region đang chọn.
- Feature chỉ khả dụng với một tier hoặc API version nhất định.
- Encryption key phải ở cùng region/account hoặc có policy tương thích.
- Network range, subnet count, attachment hoặc size vượt giới hạn.
- Resource phụ thuộc service quota, license hoặc feature flag.
- Organization policy cấm một loại resource dù identity có IAM permission.

Thông báo InvalidParameter, InvalidConfiguration, QuotaExceeded hoặc FeatureNotAvailable thường là bằng chứng từ service API. Sửa HCL theo yêu cầu thực tế của dịch vụ; đổi provider version không thể làm quota tăng hoặc mở một feature chưa được bật.

### Kiểm tra quota trước khi apply

Khi một resource tạo được trong môi trường dev nhưng thất bại ở production, so sánh quota và usage của hai account/project. Kiểm tra quota theo region và resource family, không chỉ tổng quota cấp account.

Nếu cần tăng quota, dùng quy trình của cloud provider và chờ xác nhận quota mới đã có hiệu lực. Không lặp lại apply liên tục vì mỗi request có thể tiếp tục bị từ chối hoặc tạo thêm áp lực lên API.

## Eventual consistency và read-after-write

Nhiều API cloud xử lý thao tác bất đồng bộ. API có thể xác nhận create đã được chấp nhận trong khi inventory, data source hoặc endpoint khác chưa nhìn thấy resource ngay lập tức. Đây là eventual consistency.

Ví dụ:

1. Terraform gửi request tạo IAM role hoặc network resource.
2. API trả về ID và trạng thái accepted.
3. Provider gọi API khác để đọc resource hoặc gắn policy.
4. Dịch vụ phụ trợ chưa đồng bộ dữ liệu nên trả NotFound hoặc Conflict.
5. Một khoảng thời gian sau, cùng truy vấn đó thành công.

Provider tốt thường có retry/backoff cho các trường hợp được biết là tạm thời. Tuy vậy, retry không thể giải quyết mọi lỗi hoặc mọi giới hạn.

### Phân biệt lỗi tạm thời và lỗi cấu hình

| Dấu hiệu | Có thể là lỗi tạm thời | Có thể là lỗi cấu hình/quyền |
|---|---|---|
| NotFound ngay sau create | Read replica chưa đồng bộ | Sai ID, account hoặc region |
| Conflict khi attach/update | Một thao tác trước chưa hoàn tất | Resource đã ở trạng thái không tương thích |
| 429/throttling | Request vượt rate limit tạm thời | Pipeline concurrency quá cao hoặc quota API thấp |
| 5xx | Service incident hoặc backend quá tải | Request gây lỗi dịch vụ do bug/edge case |
| 401 | Token hết hạn trong job dài | Credential chain sai |
| 403 | Policy vừa cập nhật chưa propagate | Thiếu IAM/RBAC hoặc organization policy |

Không retry vô hạn với lỗi InvalidParameter, AccessDenied hoặc cấu hình sai. Retry chỉ hữu ích khi lỗi có khả năng tự hết sau một khoảng thời gian.

### Backoff và timeout

Exponential backoff tăng dần thời gian giữa các lần thử; jitter thêm độ ngẫu nhiên để nhiều worker không retry cùng một thời điểm. Provider SDK có thể đã triển khai retry cho một số status code. Hãy đọc tài liệu provider/SDK để hiểu:

- Lỗi nào được retry.
- Số lần thử tối đa.
- Thời gian chờ tối đa.
- Retry có áp dụng cho create/update/delete hay không.
- Request có an toàn để gửi lại hay không.

Không giả định mọi provider có cùng retry policy. Cấu hình timeout thường nằm trong resource-specific timeouts block, nhưng chỉ dùng khi resource/provider hỗ trợ. Ví dụ minh họa:

~~~hcl
resource "aws_db_instance" "application" {
  identifier        = var.database_identifier
  instance_class    = var.database_instance_class
  allocated_storage = 100
  engine            = "postgres"
  username          = var.database_username
  password          = var.database_password

  timeouts {
    create = "90m"
    update = "90m"
    delete = "90m"
  }
}
~~~

Đây là ví dụ về hình thức cấu hình timeout của resource provider; hãy xác minh các operation và argument hỗ trợ theo provider version đang dùng. Tăng timeout chỉ cho phép thao tác chờ lâu hơn. Nó không sửa request sai, permission thiếu hoặc service quota.

## Throttling, rate limit và parallelism

Terraform thực hiện các thao tác độc lập song song. Khi một cấu hình có nhiều resource hoặc nhiều pipeline cùng gọi một API, request rate có thể vượt giới hạn của dịch vụ.

Dấu hiệu thường gặp:

- 429 Too Many Requests, Throttling, Rate exceeded.
- 503 Service Unavailable trong giai đoạn nhiều thao tác.
- Apply thất bại không ổn định; chạy lại một số resource thì thành công.
- API audit log ghi nhận request burst từ cùng principal.

### Giảm mức song song như biện pháp chẩn đoán

Terraform CLI có tùy chọn -parallelism để giới hạn số operation đồng thời. Ví dụ:

~~~bash
terraform apply -parallelism=5
~~~

Giảm parallelism có thể giúp xác định lỗi có liên quan đến tải API hay không và giảm burst tạm thời. Đây không phải cách thay thế quota hoặc retry policy đúng. Nếu pipeline khác vẫn gọi API đồng thời, cần quản lý concurrency ở cấp pipeline/workspace và theo giới hạn của dịch vụ.

### Cách xử lý bền vững

1. Xác định API/action nào bị throttling từ error code và request ID.
2. Đọc quota/rate limit của dịch vụ theo account, region và operation.
3. Kiểm tra số pipeline và resource operation chạy đồng thời.
4. Dùng provider/SDK version có retry behavior phù hợp.
5. Giảm parallelism có mục tiêu nếu cần để giảm request burst.
6. Chia rollout thành batch nếu dịch vụ có giới hạn theo thời điểm.
7. Theo dõi tỷ lệ throttling sau thay đổi.

Không thêm time_sleep trước mọi resource. Sleep cố định thường làm pipeline chậm mà không bảo đảm request sẽ qua rate limit hoặc consistency window.

## Provider schema không phải toàn bộ API contract

Provider schema là giao diện HCL mà provider công bố. API đích có thể có thêm ràng buộc, default, trạng thái hoặc behavior không được thể hiện đầy đủ trong schema.

Ví dụ:

- Provider chấp nhận string nhưng API chỉ chấp nhận một tập giá trị theo region.
- Field optional được provider gửi default khác với default trên console.
- API trả giá trị chuẩn hóa, ví dụ tên viết hoa/thường hoặc CIDR canonical.
- Một field được đánh dấu ForceNew vì provider không hỗ trợ update dù API mới đã hỗ trợ.
- API thêm thuộc tính mới nhưng provider version chưa expose.
- API response bỏ qua field khi giá trị bằng default; provider phải suy luận hoặc đọc lại.

Khi cần tính năng mới, kiểm tra API support và provider release notes. Không thêm argument không tồn tại vào HCL rồi kỳ vọng provider sẽ chuyển tiếp trực tiếp.

### Optional, computed và default

Một số thuộc tính có thể là:

- **Required:** người dùng phải cung cấp.
- **Optional:** người dùng có thể bỏ qua.
- **Computed:** provider/API trả về sau khi đọc hoặc tạo.
- **Optional + Computed:** người dùng có thể đặt giá trị, nếu bỏ qua provider/API quyết định.

Nếu bỏ qua một field, giá trị trong state có thể khác điều bạn dự đoán từ console hoặc tài liệu API. Đọc schema của đúng version và kiểm tra state sau refresh.

### Diff normalization và perpetual diff

Provider có thể chuẩn hóa giá trị trước khi gửi hoặc sau khi đọc API. Nếu HCL và response khác nhau liên tục, plan có thể hiển thị thay đổi lặp lại dù không có thay đổi nghiệp vụ.

Ví dụ:

- API sắp xếp danh sách CIDR hoặc rule theo thứ tự khác.
- Provider không chuẩn hóa case của một field.
- API tự thêm default tags hoặc metadata.
- Một timestamp hoặc generated field thay đổi sau mỗi lần read.
- Provider xử lý nested block không nhất quán.

Hãy kiểm tra diff cụ thể, state hiện tại và response/API behavior. ignore_changes có thể phù hợp với thuộc tính được một hệ thống khác chủ động quản lý, nhưng không nên dùng để che perpetual diff do bug hoặc che drift của thuộc tính bảo mật.

~~~hcl
resource "aws_autoscaling_group" "application" {
  name                = var.asg_name
  min_size            = 1
  max_size            = 4
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = var.launch_template_id
    version = "$Latest"
  }

  # Ví dụ: chỉ bỏ qua desired_capacity khi autoscaler bên ngoài
  # được xác định là owner của giá trị runtime này.
  desired_capacity = var.initial_capacity

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

Chỉ áp dụng ignore_changes khi ownership của field đã rõ và có cơ chế quan sát/kiểm soát riêng. Không bỏ qua toàn bộ resource hoặc nhiều field chỉ để plan sạch.

## Update, replacement và giới hạn của provider

Terraform plan có thể đề xuất replace vì provider schema đánh dấu một thuộc tính là immutable hoặc ForceNew. Điều này có thể phản ánh giới hạn API, quyết định thiết kế của provider hoặc một phiên bản provider chưa hỗ trợ update.

Trước khi chấp nhận replacement:

- Đọc action trong plan và xác định field kích hoạt replacement.
- Kiểm tra tài liệu provider và API version.
- Xác minh dịch vụ có hỗ trợ update tại chỗ không.
- Đánh giá downtime, IP/DNS change, data loss và dependency.
- Kiểm tra lifecycle như create_before_destroy có khả thi không.
- Xác định provider version mới có thay đổi behavior hay không.

Không xóa ForceNew bằng cách sửa state thủ công. Nếu API hỗ trợ update nhưng provider chưa hỗ trợ, cân nhắc nâng cấp provider, dùng API/native tool có kiểm soát hoặc báo issue cho maintainer. Không để hai công cụ cùng quản lý một resource mà không có ownership boundary.

## Import và read behavior

Import có thể thành công nhưng lần refresh tiếp theo vẫn lỗi nếu provider không thể đọc đầy đủ resource, thiếu permission hoặc import ID không đúng format. Import chỉ gắn địa chỉ resource vào state; nó không tự bảo đảm provider có thể quản lý mọi thuộc tính.

Quy trình chẩn đoán:

1. Xác nhận resource tồn tại trong account/region đúng.
2. Kiểm tra import ID theo tài liệu provider.
3. Xác nhận identity có quyền read/describe.
4. Chạy refresh/plan trong môi trường kiểm soát và đọc lỗi gốc.
5. So sánh thuộc tính API trả về với HCL và provider schema.
6. Không apply thay đổi cho đến khi hiểu các replacement hoặc delete action được đề xuất.

Một số API chỉ trả một phần thuộc tính nếu caller thiếu quyền hoặc resource ở trạng thái đặc biệt. Provider có thể coi field thiếu là null/default và tạo diff. Kiểm tra audit log và permission trước khi sửa cấu hình để khớp với dữ liệu không đầy đủ.

## Apply thất bại một phần và state

Terraform apply không phải giao dịch ACID bao trùm mọi API. Một số resource có thể đã tạo thành công trước khi resource khác thất bại. Provider có thể timeout sau khi dịch vụ đã tạo resource nhưng trước khi response được ghi vào state.

Ví dụ:

1. Terraform gửi create request.
2. Cloud API tạo resource thành công.
3. Provider chờ read-after-write nhưng timeout.
4. Terraform báo lỗi và state có thể chưa ghi đủ thông tin.
5. Resource vẫn tồn tại trên cloud.

Nếu chạy lại apply ngay, Terraform có thể cố tạo resource lần nữa hoặc báo tên/ID đã tồn tại.

### Quy trình phục hồi an toàn

- Giữ lại error message, request ID và log của lần apply.
- Kiểm tra remote inventory bằng cloud console/API với đúng identity.
- Kiểm tra state và resource address liên quan.
- Xác định thao tác cuối cùng có thành công ở phía dịch vụ không.
- Nếu resource tồn tại nhưng state thiếu, chọn quy trình import/reconciliation phù hợp.
- Nếu resource chưa tồn tại, xác định nguyên nhân gốc trước khi retry.
- Sao lưu state theo quy trình backend trước thao tác state repair.
- Chỉ chạy plan lại sau khi remote object và state đã được đối chiếu.

Không dùng terraform state rm để làm biến mất một lỗi provider nếu resource vẫn còn tồn tại. Không xóa resource thủ công trước khi đánh giá dependency và dữ liệu. Các thao tác state repair cần được review như một thay đổi vận hành quan trọng.

## Plugin crash và lỗi giao tiếp provider

Provider chạy như plugin riêng và giao tiếp với Terraform Core qua protocol. Lỗi có thể do:

- Provider process panic hoặc crash.
- Terraform Core và provider protocol không tương thích.
- Binary không đúng OS/architecture.
- Provider cache hoặc mirror bị hỏng.
- Lỗi bộ nhớ hoặc bug khi xử lý response lớn.
- Network/proxy đóng kết nối khi request dài.

Dấu hiệu có thể gồm Plugin did not respond, Plugin crashed, RPC error hoặc process exit bất thường. Hãy ghi lại Terraform CLI version, provider source/version, OS/architecture và đoạn log liên quan. Không xóa cache hoặc đổi version hàng loạt trước khi lưu bằng chứng.

Nếu lỗi chỉ xảy ra ở một version provider:

1. Xác nhận version thực tế từ lock file.
2. Tìm issue/changelog của đúng version.
3. Tạo reproducer nhỏ không chứa secret hoặc dữ liệu production.
4. Thử phiên bản đã biết ổn định trong môi trường thử nghiệm.
5. Khóa version tạm thời nếu cần workaround và ghi lại thời hạn review.

Không dùng provider binary tự build hoặc mirror không xác minh trong pipeline production.

## Quan sát và log provider an toàn

Terraform có thể ghi log chi tiết khi cần chẩn đoán. Các biến môi trường thường dùng:

~~~bash
TF_LOG=DEBUG
TF_LOG_PROVIDER=TRACE
TF_LOG_PATH=./terraform-provider-debug.log
~~~

Mức log càng chi tiết càng có khả năng chứa request metadata, endpoint, identifier hoặc dữ liệu nhạy cảm. Provider có thể log payload hoặc response ngoài dự kiến. Vì vậy:

- Chỉ bật log trong một lần chạy có mục tiêu.
- Lưu log ở thư mục hạn chế quyền truy cập.
- Không commit log vào repository hoặc artifact công khai.
- Redact token, secret, private key, account metadata và dữ liệu khách hàng trước khi chia sẻ.
- Tắt debug logging sau khi thu thập đủ bằng chứng.
- Áp dụng retention ngắn cho log nhạy cảm.

### Thu thập bằng chứng tối thiểu

| Bằng chứng | Mục đích |
|---|---|
| Terraform CLI version | Xác định core behavior và protocol compatibility |
| Provider source/version | Tìm schema, changelog và issue liên quan |
| .terraform.lock.hcl entry | Xác nhận binary/version/checksum được chọn |
| Resource address | Xác định resource hoặc data source gây lỗi |
| Error code/message | Phân loại API validation, permission, quota hoặc timeout |
| Request/correlation ID | Tìm request trong cloud audit/support log |
| Timestamp và region | Đối chiếu service health, quota và propagation |
| Provider alias/account context | Xác định request đi đúng môi trường |
| Sanitized plan/diff | Hiểu action và field liên quan |
| Sanitized debug log | Theo dõi request/response và retry |

Không gửi raw state hoặc raw plan nếu chưa kiểm tra nội dung. Chúng có thể chứa secret hoặc dữ liệu nhạy cảm ngay cả khi output đã được đánh dấu sensitive.

## Quy trình chẩn đoán có hệ thống

~~~mermaid
flowchart TD
    A[Provider operation failed] --> B[Identify stage and resource address]
    B --> C[Check provider version, schema and lock]
    C --> D[Verify alias, identity, account and region]
    D --> E[Classify API error]
    E --> F{Permanent or transient?}
    F -->|Validation, permission, quota| G[Fix request, policy or quota]
    F -->|Throttling, 5xx, consistency| H[Review retry, backoff, timeout and concurrency]
    F -->|Plugin crash or diff bug| I[Build reproducer and inspect provider issue]
    G --> J[Refresh evidence and create new plan]
    H --> J
    I --> J
    J --> K[Review plan and apply under control]
~~~

Thực hiện theo thứ tự:

1. **Khoanh vùng:** resource address, thao tác create/read/update/delete và thời điểm lỗi.
2. **Giữ bằng chứng:** error code, request ID, timestamp và plan đã làm sạch.
3. **Xác minh binary:** Terraform CLI, provider source/version, lock file và schema.
4. **Xác minh ngữ cảnh:** provider alias, account/project, region, endpoint và identity.
5. **Phân loại response:** validation, permission, quota, throttling, consistency, service 5xx hay plugin failure.
6. **Đối chiếu remote và state:** resource đã tồn tại chưa, state đã ghi gì, có drift hoặc partial apply không.
7. **Chọn biện pháp:** sửa HCL, policy, identity, network, quota, timeout, concurrency hoặc provider version.
8. **Kiểm tra lại:** plan mới, review replacement/delete, rồi mới apply.

Tránh thay nhiều yếu tố cùng lúc. Nếu đổi provider version, credential, timeout và HCL trong một lần, bạn sẽ khó biết yếu tố nào đã sửa được lỗi.

## Ví dụ chẩn đoán theo tình huống

### Tình huống 1: tạo resource bị AccessDenied

HCL và plan hợp lệ nhưng apply trả AccessDenied. Kiểm tra principal thực tế, role trust, action và resource scope. Xác minh permission boundary, session policy, resource policy và organization-level policy. Nếu provider alias trỏ sang account khác, policy trên account dự kiến có thể không áp dụng.

Không khắc phục bằng cách cấp AdministratorAccess hoặc wildcard toàn account. Tìm API action bị từ chối từ error/audit log và thêm đúng quyền tối thiểu nếu thay đổi được phê duyệt.

### Tình huống 2: tạo xong nhưng data source báo NotFound

Nếu data source đọc resource ngay sau create, có thể API read replica chưa đồng bộ. Kiểm tra resource có tồn tại trong inventory, trạng thái provisioning và request ID. Nếu provider có retry cho lỗi này, xác minh version và timeout. Nếu đây là lỗi consistency đã biết, cân nhắc stage riêng hoặc readiness check; không thêm sleep cố định cho mọi resource.

### Tình huống 3: apply bị throttling

Nếu nhiều resource cùng gọi một API, xem request rate và số pipeline đồng thời. Thử giảm parallelism có mục tiêu để xác định quan hệ với burst. Sau đó quản lý concurrency, rollout theo batch và kiểm tra retry/backoff của provider. Không coi giảm parallelism là sửa lỗi lâu dài nếu rate limit vẫn bị vượt.

### Tình huống 4: plan luôn muốn thay đổi cùng một field

So sánh HCL, plan, state và giá trị API trả về. Xác định field có bị normalize hoặc default khác nhau không. Kiểm tra provider release notes/issue. Chỉ dùng ignore_changes nếu một controller khác là owner có chủ đích của field đó; nếu là provider bug, lưu reproducer và chọn phiên bản/workaround có kiểm soát.

### Tình huống 5: provider timeout nhưng resource đã tồn tại

Không apply lặp lại ngay. Kiểm tra remote inventory và state, xác định API create đã thành công chưa. Nếu object có nhưng state thiếu, thực hiện import/reconciliation theo resource address và import ID chính xác. Nếu object không có, tìm nguyên nhân timeout rồi mới thử lại.

### Tình huống 6: plugin không phản hồi

Xác nhận provider binary và Terraform CLI version, lấy log plugin đã làm sạch, tái hiện với một resource tối thiểu. Kiểm tra issue/changelog theo đúng version. Nếu workaround bằng version khác, pin version và kiểm tra plan trước khi áp dụng vào môi trường thật.

## Khi nào cần workaround hoặc báo lỗi provider?

Workaround phù hợp khi có bằng chứng rõ ràng và giới hạn ảnh hưởng. Ví dụ:

- Tách resource phụ thuộc eventual consistency sang stage sau.
- Giảm parallelism hoặc chia batch để tránh API throttling.
- Dùng API version/provider version đã được xác minh hỗ trợ tính năng.
- Truyền ID ổn định thay vì discovery bằng filter mơ hồ.
- Dùng data source/output khác khi provider hiện tại không expose field cần thiết.
- Dùng công cụ native có kiểm soát cho thao tác chưa được provider hỗ trợ, với ownership và state reconciliation được thiết kế rõ.

Không nên:

- Che lỗi bằng ignore_errors, try hoặc ignore_changes không có lý do.
- Thêm sleep dài vào mọi resource.
- Tắt TLS validation hoặc mở quyền rộng để “thử cho chạy”.
- Sửa state thủ công khi chưa xác minh remote object.
- Dùng local-exec để lặp lại API call mà provider vốn phải quản lý.
- Để Terraform và một công cụ khác cùng ghi một resource.

### Nội dung một báo cáo provider issue tốt

Một báo cáo có thể tái hiện nên bao gồm:

- Provider source và version; Terraform CLI version.
- OS/architecture và cách cài provider.
- Resource/data source type và resource address đã làm sạch.
- Cấu hình tối thiểu tái hiện lỗi, thay secret bằng placeholder.
- Các bước thực hiện và thao tác cụ thể gây lỗi.
- Error message, API error code, request ID và timestamp đã redacted.
- Kết quả mong đợi và kết quả thực tế.
- Có xảy ra ở version trước hay chỉ version hiện tại không.
- Có workaround nào đã thử và tác động của nó.

Không đính kèm state, plan, kubeconfig, token hoặc log thô nếu chưa rà soát secret và dữ liệu nội bộ.

## Checklist trước khi kết luận provider có bug

- [ ] HCL hợp lệ và đúng schema của provider version đã khóa.
- [ ] Provider source/version/checksum được xác minh.
- [ ] Alias, account/project, subscription và region đúng.
- [ ] Identity thực tế đã được xác minh; authentication và authorization được kiểm tra riêng.
- [ ] Service API, feature flag và quota đã sẵn sàng.
- [ ] Network, DNS, proxy và TLS tới API endpoint hoạt động.
- [ ] Error code, request ID và timestamp đã được thu thập.
- [ ] Đã phân biệt lỗi permanent với throttling/5xx/eventual consistency.
- [ ] Timeout/retry/parallelism được kiểm tra theo khả năng provider cụ thể.
- [ ] Remote object và Terraform state đã được đối chiếu sau partial failure.
- [ ] Perpetual diff đã được so sánh với API response và provider normalization.
- [ ] Replacement/ForceNew đã được đánh giá về downtime và data loss.
- [ ] Debug log đã được bảo vệ và redacted.
- [ ] Có reproducer tối thiểu trước khi báo provider maintainer.

## Bài tự kiểm tra

1. Vì sao terraform validate không chứng minh apply sẽ thành công?
2. Provider schema và service API contract khác nhau ở điểm nào?
3. Khi nào cần kiểm tra provider alias, account và region?
4. Phân biệt 401, 403, 404, 429 và 5xx trong chẩn đoán như thế nào?
5. Eventual consistency tạo ra lỗi read-after-write ra sao?
6. Vì sao tăng timeout không sửa được quota hoặc request sai?
7. parallelism giúp chẩn đoán throttling như thế nào và giới hạn của nó là gì?
8. Perpetual diff có thể đến từ normalization hoặc computed field như thế nào?
9. Vì sao apply timeout không có nghĩa resource chắc chắn chưa được tạo?
10. Cần bảo vệ những dữ liệu nào khi bật provider debug logging?

Bạn hoàn thành bài khi có thể điều tra một lỗi provider bằng bằng chứng, phân biệt lỗi cấu hình với giới hạn dịch vụ hoặc bug plugin, kiểm tra state sau partial failure và đề xuất biện pháp có phạm vi rõ ràng trước khi apply lại.

Khi HCL hợp lệ nhưng provider thất bại, hãy xác định giai đoạn, resource address và API response trước. Kiểm tra version/schema, alias/identity, quota, consistency, timeout và concurrency; sau đó đối chiếu remote object với state. Chỉ retry khi hiểu lỗi có thể tự hết, chỉ dùng workaround khi ownership rõ và luôn bảo vệ log, plan cùng state trong quá trình chẩn đoán.

## Tài liệu tham khảo

- [Terraform: Providers](https://developer.hashicorp.com/terraform/language/providers)
- [Terraform: Dependency lock file](https://developer.hashicorp.com/terraform/language/files/dependency-lock)
- [Terraform: Debugging](https://developer.hashicorp.com/terraform/internals/debugging)
- [Terraform: Resource behavior](https://developer.hashicorp.com/terraform/language/resources)
- [AWS: API request throttling](https://docs.aws.amazon.com/general/latest/gr/api-retries.html)
- [Google Cloud: Retry strategy](https://cloud.google.com/storage/docs/retry-strategy)
