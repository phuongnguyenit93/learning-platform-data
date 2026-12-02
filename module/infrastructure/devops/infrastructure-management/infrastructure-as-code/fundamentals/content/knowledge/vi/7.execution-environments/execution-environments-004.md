# Danh tính thực thi, tài khoản đích và vùng triển khai

Một cấu hình Infrastructure as Code (IaC) có thể đúng về cú pháp nhưng vẫn triển khai sai nơi hoặc bằng quyền không phù hợp. Ví dụ, kỹ sư định thay đổi môi trường kiểm thử nhưng terminal đang đăng nhập bằng tài khoản sản xuất; pipeline chạy đúng mã nguồn nhưng sử dụng role có quyền quản trị toàn bộ tổ chức; hoặc provider kết nối đúng tài khoản nhưng chọn nhầm vùng triển khai.

Để một lần chạy IaC có thể dự đoán và kiểm soát, cần xác định rõ **ai đang thực thi**, **danh tính đó được phép làm gì**, **tài nguyên sẽ được quản lý trong tài khoản hoặc project nào**, và **tài nguyên được tạo ở vùng nào**. Những thông tin này tạo thành ngữ cảnh thực thi. Ngữ cảnh phải nhất quán giữa lúc khởi tạo, lập kế hoạch, phê duyệt và áp dụng thay đổi.

## Ngữ cảnh thực thi gồm những gì?

Một lần chạy IaC thường phụ thuộc vào các thành phần sau:

| Thành phần | Câu hỏi cần xác định | Ví dụ |
| --- | --- | --- |
| Danh tính thực thi | Ai hoặc workload nào đang gọi API? | Kỹ sư, service account hoặc role do CI runner đảm nhận |
| Quyền truy cập | Danh tính được phép đọc, tạo, cập nhật và xóa những gì? | Role chỉ được quản lý mạng và máy ảo trong một project |
| Tài khoản đích | Tài nguyên thuộc tài khoản, project hoặc subscription nào? | Tài khoản cloud dành cho môi trường staging |
| Vùng triển khai | Tài nguyên khu vực được tạo ở đâu? | `ap-southeast-1` hoặc `asia-southeast1` |
| Môi trường thực thi | Lệnh chạy từ máy nào và với bộ công cụ nào? | Máy phát triển, container hoặc CI runner |
| Backend state | State được đọc và ghi ở đâu, bằng danh tính nào? | Bucket lưu state và cơ chế khóa state riêng |
| Đầu vào triển khai | Mã, biến, workspace và phiên bản provider nào được sử dụng? | Commit đã review, `prod.tfvars`, provider đã ghim phiên bản |

Các thành phần trên có thể dùng những danh tính hoặc phạm vi khác nhau. Chẳng hạn, danh tính dùng để đọc và ghi backend state không nhất thiết là danh tính được cấp quyền tạo tài nguyên trong tài khoản cloud. Cần nhận diện từng kết nối thay vì giả định một lần đăng nhập bao phủ mọi thành phần.

## Danh tính xác thực và quyền được cấp

### Xác thực và phân quyền

Xác thực (authentication) trả lời câu hỏi “đây là ai?”. Phân quyền (authorization) trả lời câu hỏi “danh tính này được phép thực hiện hành động nào trên tài nguyên nào?”. Một lần xác thực thành công không có nghĩa là danh tính có đủ quyền để triển khai.

Ví dụ, một CI runner có thể xác thực thành công với tài khoản cloud nhưng chỉ có quyền đọc thông tin tài nguyên. Lệnh `plan` có thể hoạt động ở mức nhất định, trong khi `apply` thất bại khi cần tạo hoặc cập nhật tài nguyên. Ngược lại, một danh tính có quyền quá rộng có thể thực hiện được mọi thao tác nhưng làm tăng hậu quả nếu pipeline hoặc thông tin xác thực bị lộ.

Quyền nên được cấp theo nguyên tắc đặc quyền tối thiểu (least privilege): chỉ cấp những hành động và phạm vi cần thiết cho nhiệm vụ. Phạm vi có thể giới hạn theo tài khoản, project, subscription, nhóm tài nguyên, vùng, loại tài nguyên hoặc điều kiện của chính sách. Nên phân biệt quyền đọc để lập kế hoạch với quyền ghi để áp dụng khi nền tảng và quy trình cho phép.

### Danh tính con người và danh tính workload

Danh tính con người thường được quản lý qua hệ thống định danh tập trung, đăng nhập đa yếu tố và cơ chế cấp quyền theo vai trò. Kỹ sư có thể dùng danh tính cá nhân để phát triển, kiểm tra plan hoặc thực hiện thao tác được phê duyệt.

Danh tính workload được sử dụng bởi pipeline, máy ảo, container hoặc dịch vụ tự động. Mỗi workload nên có danh tính riêng theo chức năng và môi trường. Không nên dùng chung tài khoản cá nhân của một kỹ sư cho pipeline lâu dài, vì quyền sở hữu, vòng đời và việc thu hồi quyền sẽ khó kiểm soát.

Ví dụ phân tách trách nhiệm:

| Danh tính | Mục đích | Quyền phù hợp |
| --- | --- | --- |
| Kỹ sư phát triển | Chạy kiểm tra cục bộ và xem tài nguyên | Quyền đọc hoặc quyền thử nghiệm trong sandbox |
| CI plan | Khởi tạo provider, đọc state và tạo kế hoạch | Quyền đọc tài nguyên và quyền cần thiết để đọc backend |
| CI apply staging | Áp dụng thay đổi staging đã được duyệt | Quyền ghi giới hạn trong tài khoản/project staging |
| CI apply production | Triển khai production | Role riêng, phạm vi hẹp, yêu cầu phê duyệt và kiểm soát mạnh hơn |
| Dịch vụ kiểm toán | Thu thập trạng thái hoặc log | Quyền đọc đúng phạm vi cần giám sát |

Không phải tổ chức nào cũng cần đúng từng danh tính như bảng. Điều quan trọng là có thể truy vết một thao tác về một người hoặc workload cụ thể, và có thể thu hồi quyền của nó mà không làm gián đoạn những hệ thống không liên quan.

## Thông tin xác thực dài hạn và ngắn hạn

### Rủi ro của khóa truy cập dài hạn

Khóa truy cập tĩnh thường tồn tại lâu và có thể được sao chép vào nhiều nơi. Nếu lưu trong mã nguồn, tệp `.tfvars`, lịch sử terminal, log CI hoặc máy tính cá nhân, khóa có thể bị lộ và tiếp tục sử dụng sau khi người dùng đã rời dự án.

Nếu chưa thể loại bỏ khóa dài hạn, cần lưu chúng trong secret manager hoặc kho bí mật của CI, giới hạn quyền đọc, luân chuyển định kỳ, theo dõi lần sử dụng và thu hồi ngay khi có nghi ngờ lộ lọt. Không ghi giá trị bí mật trực tiếp vào cấu hình provider hoặc file backend được commit vào repository.

### Danh tính tạm thời và liên kết danh tính

Ưu tiên thông tin xác thực ngắn hạn khi nền tảng hỗ trợ. CI runner có thể nhận một token danh tính từ hệ thống CI, sau đó dùng liên kết danh tính (federation) để đảm nhận role trong cloud. Token hoặc credential tạm thời có thời hạn ngắn và được cấp theo điều kiện của workload.

Với OpenID Connect (OIDC), nhà cung cấp cloud tin cậy issuer của hệ thống CI và kiểm tra các claim trong token, chẳng hạn repository, tổ chức, nhánh hoặc môi trường triển khai. Trust policy nên giới hạn rõ những workload nào được phép đảm nhận role. Nếu chỉ kiểm tra issuer mà không giới hạn claim, một phạm vi pipeline rộng hơn dự kiến có thể được cấp quyền.

Luồng khái quát:

```text
CI runner bắt đầu job
        |
        v
Nhận token OIDC từ hệ thống CI
        |
        v
Cloud kiểm tra issuer và các claim
        |
        v
Đảm nhận role được cho phép
        |
        v
Nhận credential tạm thời
        |
        v
Terraform gọi API trong phạm vi role
```

Token OIDC và credential tạm thời vẫn là dữ liệu nhạy cảm. Không in chúng vào log, không lưu vào artifact và không chuyển cho job không cần sử dụng.

### Ví dụ dùng role với AWS provider

Ví dụ sau minh họa provider đảm nhận role triển khai bằng thông tin xác thực ban đầu do môi trường cung cấp:

```hcl
variable "deployment_role_arn" {
  type        = string
  description = "ARN của role triển khai trong tài khoản đích"
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

Thông tin xác thực ban đầu được AWS provider lấy từ chuỗi credential hoặc cơ chế xác thực được cấu hình cho môi trường chạy, ví dụ OIDC federation trong CI. `deployment_role_arn` xác định role ở tài khoản đích. Role cần có trust policy cho phép đúng danh tính nguồn đảm nhận và policy quyền phù hợp với các tài nguyên cần quản lý.

Đoạn HCL không tự thiết lập trust giữa CI và AWS. Phần trust OIDC, quyền của role, quyền truy cập state backend và điều kiện của pipeline phải được cấu hình riêng. Cú pháp cụ thể có thể thay đổi theo phiên bản provider và nền tảng CI.

## Tách tài khoản theo môi trường và phạm vi trách nhiệm

### Vì sao nên tách môi trường?

Tài khoản (account), project hoặc subscription là một ranh giới quan trọng để cô lập tài nguyên, quyền và chi phí. Tổ chức có thể dùng tài khoản riêng cho dev, staging và production; hoặc dùng project riêng cho từng workload hay đơn vị nghiệp vụ.

Tách môi trường giúp giới hạn phạm vi sự cố. Nếu một pipeline thử nghiệm bị cấu hình sai, quyền của nó chỉ nên tác động đến môi trường được giao. Môi trường production có thể yêu cầu role khác, người phê duyệt khác, chính sách mạng chặt hơn và backend state riêng.

Một mô hình khái niệm:

```text
Tổ chức cloud
├── Tài khoản phát triển (dev)
│   └── Role triển khai dev
├── Tài khoản kiểm thử (staging)
│   └── Role triển khai staging
└── Tài khoản sản xuất (prod)
    ├── Role plan prod
    └── Role apply prod (có phê duyệt)
```

Đây là cách tổ chức minh họa. Một số tổ chức phân chia theo workload, đơn vị hoặc mức độ nhạy cảm thay vì chỉ theo môi trường. Dù chọn cấu trúc nào, quyền và quy trình triển khai phải phản ánh đúng ranh giới đó.

### Phân biệt tài khoản chạy lệnh và tài khoản đích

Máy chạy Terraform không nhất thiết thuộc tài khoản cloud đang được quản lý. Một runner có thể chạy trong tài khoản công cụ dùng chung, sau đó đảm nhận role ở nhiều tài khoản đích. Vì vậy, không được suy luận tài khoản đích từ vị trí máy chạy hoặc từ tài khoản đăng nhập mặc định.

Trước khi apply, cần xác nhận danh tính hiện tại và tài khoản đích. Với AWS, data source `aws_caller_identity` có thể giúp hiển thị account ID và ARN mà provider đang sử dụng:

```hcl
data "aws_caller_identity" "current" {}

output "deployment_identity" {
  value = {
    account_id = data.aws_caller_identity.current.account_id
    arn        = data.aws_caller_identity.current.arn
  }
}
```

Thông tin này hữu ích khi review log và output plan. Pipeline cũng nên đối chiếu account ID thực tế với account ID mong đợi từ cấu hình môi trường hoặc chính sách kiểm tra. Nếu sai tài khoản, phải dừng trước khi áp dụng thay đổi.

### Quyền ở cấp tài khoản và cấp tài nguyên

Một role có thể được cấp quyền ở cấp tài khoản, project hoặc một nhóm tài nguyên. Cấp càng rộng thì hậu quả tiềm ẩn khi dùng sai càng lớn. Nếu công cụ hỗ trợ, hãy giới hạn quyền theo loại hành động, ARN, resource group, label hoặc điều kiện chính sách.

Một số thao tác cần quyền cấp cao hơn, ví dụ tạo role, gán policy, thay đổi mạng nền tảng hoặc thiết lập dịch vụ audit. Nên tách chúng thành quy trình bootstrap có kiểm soát, thay vì cấp quyền quản trị toàn cục cho mọi pipeline ứng dụng.

## Vùng triển khai và vị trí tài nguyên

### Vùng là một phần của cấu hình

Vùng (region) xác định khu vực địa lý hoặc khu vực dịch vụ mà tài nguyên khu vực được tạo. Chọn vùng ảnh hưởng đến độ trễ, nơi dữ liệu được lưu, tính sẵn sàng, dịch vụ được hỗ trợ, chi phí và yêu cầu tuân thủ.

Không nên để vùng phụ thuộc ngầm vào cấu hình mặc định trên máy cá nhân hoặc runner. Hãy khai báo rõ vùng như một đầu vào có kiểm soát, xác thực giá trị và truyền nó nhất quán cho provider.

```hcl
variable "environment" {
  type = string
}

variable "region_by_environment" {
  type = map(string)
  default = {
    dev     = "ap-southeast-1"
    staging = "ap-southeast-1"
    prod    = "ap-southeast-1"
  }
}

locals {
  deployment_region = lookup(
    var.region_by_environment,
    var.environment,
    null
  )
}

provider "aws" {
  region = local.deployment_region
}
```

Ví dụ trên cho thấy cách ánh xạ môi trường sang vùng. Trong cấu hình thực tế, nên xác thực rằng `environment` tồn tại trong map và vùng được chọn nằm trong danh sách cho phép. Không dùng giá trị mặc định tùy tiện khi thiếu mapping, vì việc tự rơi về một vùng khác có thể triển khai sai nơi.

### Phân biệt region, zone và phạm vi toàn cục

Region thường chứa nhiều availability zone hoặc zone. Một tài nguyên có thể được tạo ở cấp region, gắn với một zone, hoặc có phạm vi toàn cục tùy dịch vụ. Không phải mọi tài nguyên đều có thuộc tính region, và không phải dịch vụ toàn cục đều hoạt động giống nhau ở mọi nền tảng.

Khi thiết kế cấu hình, hãy xác định phạm vi thực của từng tài nguyên theo tài liệu nhà cung cấp. Ví dụ, mạng con thường thuộc một vùng và một zone cụ thể; một số dịch vụ định danh hoặc DNS có phạm vi rộng hơn. Nếu giả định sai phạm vi, cấu hình có thể tạo tài nguyên trùng lặp hoặc tham chiếu sai giữa các vùng.

### Triển khai nhiều vùng

Một số hệ thống cần triển khai ở nhiều vùng để tăng khả năng sẵn sàng, giảm độ trễ hoặc đáp ứng yêu cầu lưu trú dữ liệu. Terraform có thể khai báo nhiều provider configuration, mỗi cấu hình nhắm tới một vùng hoặc tài khoản khác nhau.

```hcl
variable "primary_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "secondary_region" {
  type    = string
  default = "ap-northeast-1"
}

provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "secondary"
  region = var.secondary_region
}

resource "aws_s3_bucket" "primary_logs" {
  bucket = "example-primary-audit-logs"
}

resource "aws_s3_bucket" "secondary_logs" {
  provider = aws.secondary
  bucket   = "example-secondary-audit-logs"
}
```

Provider mặc định tạo tài nguyên ở vùng chính; tài nguyên có `provider = aws.secondary` dùng cấu hình có alias. Tên bucket trong ví dụ chỉ mang tính minh họa và cần được thay bằng tên duy nhất hợp lệ. Với module con cần dùng provider alias, module phải khai báo `configuration_aliases` và module gọi phải truyền provider phù hợp qua `providers`.

Khi triển khai nhiều vùng, cần xem xét thêm:

- Tài nguyên nào phải tồn tại ở mọi vùng và tài nguyên nào chỉ có một bản dùng chung.
- Dữ liệu được sao chép hay tạo độc lập; cơ chế đồng bộ và khôi phục là gì.
- Role có quyền đúng ở từng tài khoản/vùng hay không.
- Tên tài nguyên có phạm vi duy nhất toàn cục hay chỉ trong vùng.
- Một thay đổi ở vùng chính có thể ảnh hưởng đến vùng dự phòng như thế nào.
- Kế hoạch có tạo hoặc xóa tài nguyên ở đúng vùng dự kiến hay không.

## Provider và backend state có thể dùng hai danh tính khác nhau

Terraform cần kết nối với provider để quản lý tài nguyên, đồng thời cần backend để đọc và ghi state. Hai kết nối này phục vụ hai mục đích khác nhau.

**Provider credentials** được dùng để gọi API của nền tảng hạ tầng, chẳng hạn tạo mạng, máy chủ hoặc bucket. **Backend credentials** được dùng để truy cập nơi lưu state, lấy khóa state và ghi phiên bản state mới. Backend có thể nằm trong tài khoản công cụ riêng, trong khi provider nhắm đến tài khoản workload.

Ví dụ, pipeline có thể dùng một danh tính để đọc/ghi bucket state và đảm nhận một role khác để triển khai tài nguyên ở tài khoản production. Cần cấp quyền riêng cho từng mục đích và bảo đảm state backend có mã hóa, khóa truy cập, phiên bản lưu trữ và cơ chế khóa đồng thời phù hợp.

Không nhúng access key, secret key hoặc token trực tiếp vào khối `backend` hay file cấu hình được commit. Backend thường được khởi tạo trước khi provider được cấu hình, vì vậy không thể giả định provider authentication sẽ tự động cấp quyền cho backend. Hãy dùng cơ chế xác thực backend được hỗ trợ, biến môi trường được bảo vệ hoặc danh tính workload phù hợp.

State có thể chứa giá trị nhạy cảm ngay cả khi biến được đánh dấu `sensitive`. Do đó, quyền đọc state thường cần được giới hạn chặt tương tự hoặc chặt hơn quyền đọc mã nguồn. Log plan và file plan đã lưu cũng cần được bảo vệ.

## Môi trường thực thi: máy cá nhân, container và CI runner

### Máy phát triển cục bộ

Máy cá nhân thuận tiện cho việc viết mã, chạy `fmt`, `validate` và tạo plan thử nghiệm. Tuy nhiên, cấu hình máy có thể khác nhau giữa các kỹ sư: phiên bản Terraform, plugin provider, biến môi trường, profile đăng nhập, proxy hoặc chứng chỉ nội bộ.

Không nên dựa vào cấu hình ngầm chỉ có trên một máy. Hãy ghi rõ phiên bản Terraform, ràng buộc phiên bản provider, lưu `.terraform.lock.hcl`, chuẩn hóa biến đầu vào và hướng dẫn xác thực. Tệp chứa thông tin xác thực hoặc biến môi trường nhạy cảm phải nằm ngoài repository và được bảo vệ theo chính sách.

### Container và môi trường thực thi chuẩn hóa

Container hoặc image công cụ được quản lý theo phiên bản giúp chuẩn hóa môi trường chạy. Nhóm có thể đóng gói Terraform CLI, công cụ kiểm tra, chứng chỉ CA nội bộ và các tiện ích cần thiết trong một image đã được kiểm tra.

Image nên được ghim theo phiên bản hoặc digest để các lần chạy dùng cùng nội dung. Không đưa secret vào image khi build; cấp thông tin xác thực lúc runtime qua cơ chế an toàn. Container chuẩn hóa công cụ nhưng không tự giải quyết quyền cloud, quyền backend hoặc bảo mật state.

### CI runner

CI runner thường là nơi thực thi plan và apply trong quy trình nhóm. Runner có thể là máy dùng chung, máy chuyên dụng hoặc runner tạm thời. Cần kiểm soát ai được kích hoạt pipeline, job nào được truy cập secret, artifact nào được lưu và cách runner bị hủy hoặc tái sử dụng.

Với runner dùng chung, tránh để credential hoặc file cấu hình từ job trước còn tồn tại và bị job sau đọc. Runner tạm thời giảm nguy cơ tồn dư nhưng vẫn cần kiểm soát network egress, quyền truy cập repository, token CI và log.

### Giữ ngữ cảnh nhất quán giữa plan và apply

Plan được tạo dưới một ngữ cảnh cụ thể: commit mã, biến đầu vào, workspace, provider, tài khoản, vùng và state. Nếu apply dùng một ngữ cảnh khác, kết quả có thể không còn tương ứng với những gì người review đã phê duyệt.

Một pipeline tốt nên:

1. Chọn commit đã được review và phiên bản công cụ đã ghim.
2. Chọn đúng môi trường, workspace và tệp biến.
3. Xác nhận danh tính thực thi, tài khoản đích và vùng.
4. Khởi tạo backend và provider bằng cơ chế xác thực dự kiến.
5. Tạo plan và lưu artifact có kiểm soát.
6. Yêu cầu review/phê duyệt theo môi trường.
7. Áp dụng đúng plan đã được phê duyệt, với state và ngữ cảnh tương ứng.
8. Kiểm tra kết quả và lưu dấu vết thực thi.

Không nên thay đổi biến, provider, tài khoản hoặc vùng giữa bước plan và apply mà không tạo plan mới và review lại. Nếu credential hết hạn, pipeline cần xác thực lại bằng đúng workload identity và xác nhận lại danh tính đích trước khi tiếp tục.

## Ví dụ chọn tài khoản và vùng theo môi trường

Ví dụ sau minh họa cách ánh xạ môi trường đến role và vùng. Các ARN là giá trị đầu vào giả định; tổ chức phải thay bằng role thực tế và cấu hình trust policy tương ứng.

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "deployment_roles" {
  type = map(string)
  default = {
    dev     = "arn:aws:iam::111111111111:role/iac-dev"
    staging = "arn:aws:iam::222222222222:role/iac-staging"
    prod    = "arn:aws:iam::333333333333:role/iac-prod"
  }
}

variable "deployment_regions" {
  type = map(string)
  default = {
    dev     = "ap-southeast-1"
    staging = "ap-southeast-1"
    prod    = "ap-southeast-1"
  }
}

locals {
  target_role_arn = var.deployment_roles[var.environment]
  target_region   = var.deployment_regions[var.environment]
}

provider "aws" {
  region = local.target_region

  assume_role {
    role_arn = local.target_role_arn
  }
}

data "aws_caller_identity" "current" {}

output "execution_context" {
  value = {
    environment = var.environment
    account_id  = data.aws_caller_identity.current.account_id
    caller_arn  = data.aws_caller_identity.current.arn
    region      = local.target_region
  }
}
```

Đoạn cấu hình này giúp chọn role và vùng theo môi trường, đồng thời công bố danh tính provider thực sự đang sử dụng. Các account ID trong ví dụ là số giả định để minh họa cấu trúc. Trong môi trường thật, nên quản lý mapping theo một nguồn được review, tránh để người chạy tùy ý thay role production bằng role khác.

Việc xuất `execution_context` giúp người review nhận diện tài khoản và role trong kết quả thực thi. Tuy nhiên, output không tự chặn triển khai sai tài khoản. Cần thêm kiểm tra ở pipeline hoặc chính sách tổ chức để so sánh account ID/role thực tế với giá trị được phép trước khi apply.

## Chẩn đoán lỗi ngữ cảnh thực thi

Khi Terraform không truy cập được nền tảng hoặc tạo tài nguyên sai nơi, hãy kiểm tra theo thứ tự:

| Triệu chứng | Khả năng nguyên nhân | Cách xác minh |
| --- | --- | --- |
| `AccessDenied` hoặc lỗi tương tự | Danh tính xác thực được nhưng thiếu quyền hoặc trust policy không cho phép đảm nhận role | Kiểm tra caller identity, role ARN, trust relationship và policy gắn với role |
| Đăng nhập thành công nhưng sai account | Credential mặc định, profile hoặc role assumption trỏ sang tài khoản khác | Gọi API nhận diện danh tính và đối chiếu account ID với môi trường |
| Tài nguyên xuất hiện ở vùng không mong muốn | Provider lấy region từ biến môi trường hoặc cấu hình mặc định khác dự kiến | Kiểm tra provider block, alias, biến vùng và log plan |
| Backend không truy cập được nhưng provider hoạt động | Backend dùng credential hoặc quyền khác provider | Kiểm tra cấu hình xác thực backend, quyền bucket/state và state lock |
| Máy cá nhân chạy được nhưng CI thất bại | Runner thiếu token, trust claim không khớp, thiếu CA/proxy hoặc phiên bản công cụ khác | So sánh môi trường, phiên bản, claim OIDC và cấu hình network mà không in secret |
| Apply khác với plan đã review | Đầu vào, commit, provider, workspace, state hoặc ngữ cảnh xác thực đã thay đổi | So sánh artifact plan, commit, biến, workspace và danh tính đích |
| Credential hết hạn giữa job | Token ngắn hạn hết thời gian hoặc job chạy quá lâu | Kiểm tra thời hạn, cơ chế cấp lại và cách pipeline xác thực lại |

Với AWS CLI, lệnh `aws sts get-caller-identity` giúp xác nhận account ID và ARN của credential hiện tại. Lệnh này là kiểm tra chẩn đoán cho credential mà AWS CLI đang dùng; Terraform provider có thể sử dụng cấu hình hoặc chuỗi xác thực khác. Khi cần, hãy đối chiếu output `aws_caller_identity` của provider để xác nhận đúng danh tính Terraform.

Không bật log debug chứa credential hoặc token để chẩn đoán nếu chưa có biện pháp che dữ liệu. Không sao chép secret vào ticket, chat hoặc log chia sẻ. Khi nghi ngờ credential bị lộ, thu hồi hoặc xoay vòng theo quy trình quản lý danh tính của tổ chức.

## Checklist trước khi chạy plan hoặc apply

Trước mỗi lần triển khai, có thể rà soát các câu hỏi sau:

- Danh tính đang chạy là người dùng hay workload nào? Có truy vết được không?
- Credential là tạm thời hay dài hạn? Nếu dài hạn, được lưu và xoay vòng ở đâu?
- Role có đúng trust policy và chỉ có quyền cần thiết không?
- Tài khoản, project hoặc subscription đích có khớp môi trường được chọn không?
- Vùng triển khai có được khai báo rõ và nằm trong danh sách cho phép không?
- Provider mặc định và các provider alias có nhắm đúng tài khoản/vùng không?
- Backend state sử dụng danh tính và quyền riêng phù hợp không?
- Máy local hoặc CI runner có phiên bản Terraform, provider và module nhất quán không?
- Plan và apply có dùng cùng commit, biến, workspace, state và ngữ cảnh đích không?
- Log, file plan, state và output có được bảo vệ khỏi lộ dữ liệu nhạy cảm không?
- Có bước phê duyệt phù hợp trước thay đổi production hoặc thay đổi phạm vi rộng không?

Danh tính thực thi, tài khoản đích và vùng triển khai là ba yếu tố nền tảng của một lần chạy IaC an toàn. Khi xác định chúng rõ ràng, cấp quyền theo trách nhiệm, dùng credential phù hợp và giữ nguyên ngữ cảnh giữa plan với apply, nhóm có thể giới hạn phạm vi tác động, tái tạo môi trường nhất quán và truy vết thay đổi khi cần điều tra.
