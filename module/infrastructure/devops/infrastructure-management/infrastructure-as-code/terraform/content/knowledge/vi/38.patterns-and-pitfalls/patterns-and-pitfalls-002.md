# Tổ chức tài nguyên dùng chung và tài nguyên riêng của từng môi trường

Một hệ thống thường có nhiều môi trường như development, staging và production. Các môi trường này cần dùng chung một số nền tảng: vùng DNS, mạng trung tâm, kho image, registry, hệ thống ghi log, dịch vụ định danh hoặc các chính sách bảo mật cấp tổ chức. Đồng thời, mỗi môi trường phải có tài nguyên riêng như máy chủ ứng dụng, cơ sở dữ liệu, hàng đợi, cân bằng tải và cấu hình mạng phục vụ workload của môi trường đó.

Nếu gom tất cả vào một root module và một state, một thay đổi nhỏ ở môi trường thử nghiệm có thể làm plan của production trở nên khó review; nhiều nhóm cũng phải tranh cùng một state lock. Nếu sao chép toàn bộ mã cho từng môi trường, cấu hình dễ lệch theo thời gian và việc cập nhật bảo mật trở nên tốn công. Thiết kế tốt cần xác định rõ tài nguyên nào có vòng đời dùng chung, tài nguyên nào thuộc riêng từng môi trường, ai sở hữu chúng và các phần trao đổi dữ liệu với nhau bằng cách nào.

Bài học này trình bày cách tổ chức root module, child module, backend, state, provider và pipeline để tái sử dụng mã mà vẫn giữ được ranh giới vận hành. Mục tiêu là triển khai hạ tầng bằng Terraform có thể mở rộng, review được và hạn chế ảnh hưởng dây chuyền giữa các môi trường.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại tài nguyên dùng chung và tài nguyên riêng của từng môi trường dựa trên quyền sở hữu và vòng đời.
- Thiết kế cấu trúc thư mục gồm root module cho từng stack và child module tái sử dụng.
- Chọn ranh giới state phù hợp để giới hạn blast radius, khóa state và quyền truy cập.
- Trao đổi thông tin giữa các state qua output, remote state hoặc một giao diện dịch vụ được công bố.
- Quản lý provider, credential, region, biến môi trường và naming convention nhất quán.
- Phân biệt module với workspace và giải thích giới hạn của workspace khi cô lập production.
- Tổ chức pipeline theo thứ tự phụ thuộc, tạo plan riêng cho từng môi trường và kiểm chứng thay đổi trước apply.
- Nhận diện các lỗi phổ biến như quản lý trùng tài nguyên, state dùng chung quá rộng và cấu hình môi trường bị phân nhánh quá mức.

## 1. Phân biệt tài nguyên dùng chung và tài nguyên riêng

Không nên quyết định ranh giới chỉ dựa trên việc tài nguyên có thể được nhiều môi trường truy cập hay không. Câu hỏi quan trọng hơn là ai chịu trách nhiệm thay đổi, vòng đời của tài nguyên có độc lập không và nếu tài nguyên bị thay thế thì những hệ thống nào bị ảnh hưởng.

### Tài nguyên dùng chung

Tài nguyên dùng chung thường có vòng đời dài hơn một lần phát hành ứng dụng và được nhiều môi trường hoặc nhóm sử dụng. Ví dụ:

- Mạng trung tâm, transit gateway, hub-and-spoke, kết nối VPN hoặc kết nối tới mạng nội bộ.
- DNS zone, domain, chứng thư hoặc dịch vụ phân giải tên dùng chung.
- Artifact registry, image repository và kho module nội bộ.
- Nền tảng log, metric, tracing, audit và cảnh báo tập trung.
- Danh tính workload, vai trò nền tảng, chính sách bảo mật cấp tổ chức.
- Dịch vụ nền tảng dùng chung như secrets manager, key management hoặc dịch vụ định tuyến.

Tài nguyên dùng chung thường do một nhóm nền tảng hoặc nhóm hạ tầng sở hữu. Nhóm này chịu trách nhiệm về thay đổi, quyền truy cập, backup, giám sát và thông báo khi có ảnh hưởng tới consumer.

### Tài nguyên riêng của môi trường

Tài nguyên riêng thuộc một môi trường và có thể được tạo, thay đổi hoặc hủy theo vòng đời của môi trường đó. Ví dụ:

- Máy ảo, cụm container, load balancer và autoscaling group của ứng dụng.
- Database, cache, queue hoặc bucket chứa dữ liệu của môi trường.
- Security group, subnet ứng dụng và route riêng khi mô hình mạng yêu cầu.
- Tài khoản dịch vụ, policy và secret chỉ phục vụ workload của môi trường.
- Cấu hình số lượng bản sao, kích thước máy, retention và capacity riêng cho dev, staging hoặc production.

Production thường cần mức bảo vệ, quyền phê duyệt và chính sách dữ liệu cao hơn dev. Do đó, dù mã nguồn module giống nhau, credential, backend, biến đầu vào và quy trình triển khai có thể khác nhau.

### Bảng phân loại ví dụ

| Tài nguyên | Phân loại thường gặp | Câu hỏi quyết định |
|---|---|---|
| DNS zone cấp tổ chức | Dùng chung | Có nhiều ứng dụng hoặc môi trường cùng quản lý record trong một zone không? |
| DNS record của một ứng dụng | Riêng môi trường hoặc riêng ứng dụng | Ai chịu trách nhiệm tên miền và vòng đời record? |
| Mạng hub trung tâm | Dùng chung | Có nhiều VPC/VNet hoặc môi trường kết nối vào hub này không? |
| Subnet của workload production | Riêng production | Có cần chính sách route, CIDR và quyền thay đổi độc lập không? |
| Registry image nền tảng | Dùng chung | Có nhiều môi trường kéo image từ cùng registry không? |
| Database production | Riêng production | Dữ liệu, backup, quyền truy cập và yêu cầu sẵn sàng có độc lập không? |
| Hệ thống log tập trung | Dùng chung | Có thể tách quyền ghi theo môi trường và quyền đọc theo nhóm không? |
| Secret kết nối database của staging | Riêng staging | Secret có chỉ phục vụ một môi trường và một workload không? |

Một dịch vụ có thể là dùng chung ở lớp nền tảng nhưng có cấu hình hoặc đối tượng riêng ở lớp consumer. Ví dụ, log platform là dùng chung, còn log group hoặc workspace quan sát của từng ứng dụng có thể thuộc riêng từng môi trường. Hãy xác định owner cho từng đối tượng cụ thể thay vì gắn nhãn chung cho cả dịch vụ.

## 2. Chọn ranh giới quản lý và ranh giới state

Terraform state ghi nhận các resource mà một root module quản lý. Ranh giới state nên phản ánh quyền sở hữu và vòng đời vận hành. Không có một số lượng state cố định cho mọi hệ thống; một state quá lớn làm tăng phạm vi ảnh hưởng, còn quá nhiều state nhỏ tạo ra nhiều hợp đồng phụ thuộc và chi phí vận hành.

Một cách phân chia thường hiệu quả:

- Một state cho nền tảng dùng chung có vòng đời độc lập, chẳng hạn mạng trung tâm.
- Một state cho mỗi môi trường hoặc mỗi workload có quyền thay đổi và lịch phát hành độc lập.
- Tách thêm state khi có lý do rõ ràng về quyền truy cập, vòng đời, tốc độ thay đổi hoặc blast radius.

Ví dụ, nhóm nền tảng sở hữu state shared/network; nhóm ứng dụng sở hữu dev/app, staging/app và prod/app. Nhóm ứng dụng có thể đọc các output được công bố từ state mạng chung, nhưng không được tự tạo lại hoặc xóa mạng hub.

### Vì sao không nên gom tất cả vào một state?

Khi shared network và toàn bộ workload dev, staging, production nằm trong một state:

- Mỗi lần plan có thể chứa nhiều thay đổi không liên quan nhau.
- Các nhóm cùng tranh state lock dù đang thay đổi các môi trường khác nhau.
- Một thao tác destroy hoặc thay thế có thể ảnh hưởng nhiều môi trường.
- Quyền backend khó giới hạn theo môi trường; người chỉ quản lý dev có thể cần quyền đọc/ghi state chứa thông tin production.
- Lỗi apply một phần làm việc khôi phục phức tạp hơn vì nhiều vòng đời bị trộn lẫn.

Một state lớn vẫn có thể hợp lý nếu tài nguyên cần được thay đổi như một đơn vị nguyên tử và có cùng owner. Nhưng không nên chọn nó chỉ vì muốn có ít file cấu hình hơn.

### Vì sao không nên tách state theo từng resource nhỏ?

Mỗi state độc lập làm mất dependency graph xuyên state. Pipeline phải điều phối thứ tự apply, truyền dữ liệu giữa các state và xử lý khi một phần cập nhật thành công còn phần khác thất bại. Nếu chia một cụm ứng dụng thành hàng chục state mà không có ranh giới ownership rõ ràng, nhóm sẽ phải quản lý nhiều hợp đồng và quy trình release hơn lợi ích nhận được.

Hãy tách theo đơn vị có owner, vòng đời và quy trình thay đổi độc lập, không phải theo từng resource chỉ vì Terraform cho phép.

## 3. Cấu trúc thư mục cho nhiều môi trường

Một cấu trúc phổ biến là đặt child module tái sử dụng trong modules/, còn các root module triển khai thật nằm trong live/. Mỗi thư mục root có cấu hình backend, provider, biến và output riêng.

~~~text
terraform/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── application/
│   └── database/
└── live/
    ├── shared/
    │   └── network/
    │       ├── backend.tf
    │       ├── providers.tf
    │       ├── main.tf
    │       ├── variables.tf
    │       └── outputs.tf
    ├── dev/
    │   └── application/
    │       ├── backend.tf
    │       ├── providers.tf
    │       ├── main.tf
    │       ├── variables.tf
    │       └── dev.tfvars
    ├── staging/
    │   └── application/
    └── prod/
        └── application/
~~~

modules/network mô tả cách tạo mạng có thể tái sử dụng. live/shared/network là root module gọi child module đó để tạo mạng dùng chung. live/dev/application, live/staging/application và live/prod/application là các root module độc lập, dùng chung child module ứng dụng nhưng có backend và đầu vào riêng.

Mỗi root module là một đơn vị có thể chạy terraform init, plan và apply riêng. Thư mục child module không nên được chạy trực tiếp như một stack triển khai nếu nó được thiết kế chỉ để được gọi từ root module.

### Root module và child module có trách nhiệm khác nhau

Root module quyết định:

- Backend và state key.
- Provider, region, account/project và danh tính triển khai.
- Các biến đầu vào cụ thể của môi trường.
- Những module hoặc resource được kết hợp thành một stack.
- Output nào được công bố cho consumer khác.

Child module nên tập trung vào một năng lực hạ tầng có interface ổn định. Nó nhận đầu vào qua variables, tạo resource và công bố output cần thiết. Module không nên tự chọn workspace, backend hoặc credential của production.

Một module được gọi từ nhiều root module vẫn thuộc state của root module đang gọi nó. Module không tạo ra state riêng và cũng không phải ranh giới bảo mật.

## 4. Tái sử dụng mã mà vẫn giữ cấu hình môi trường rõ ràng

Tái sử dụng module giúp các môi trường có cùng cấu trúc hạ tầng. Mỗi môi trường truyền giá trị phù hợp với nhu cầu và mức độ bảo vệ của mình.

Ví dụ, root module của môi trường dev gọi module ứng dụng:

~~~hcl
module "application" {
  source = "../../../modules/application"

  name          = "orders"
  environment   = "dev"
  instance_type = "small"
  min_size      = 1
  max_size      = 2
  network_id    = data.terraform_remote_state.shared_network.outputs.network_contract.network_id
  subnet_ids    = data.terraform_remote_state.shared_network.outputs.network_contract.private_subnet_ids
}
~~~

Root module staging có thể dùng cùng source nhưng truyền kích thước lớn hơn, số bản sao khác hoặc policy kiểm thử riêng. Production có thể dùng cấu hình capacity, backup, encryption và availability zone chặt chẽ hơn.

Các giá trị theo môi trường nên được đặt trong file biến riêng hoặc nguồn cấu hình pipeline:

~~~hcl
# dev.tfvars
environment   = "dev"
instance_type = "small"
min_size      = 1
max_size      = 2
~~~

~~~hcl
# prod.tfvars
environment   = "prod"
instance_type = "large"
min_size      = 3
max_size      = 12
~~~

Đây là ví dụ về dữ liệu cấu hình, không phải nơi lưu credential. Không commit mật khẩu, token, private key hoặc secret production vào tfvars trong repository. Dùng secret manager, workload identity hoặc cơ chế cấp credential của CI.

### Dùng kiểu dữ liệu để xác định hợp đồng đầu vào

Module nên khai báo kiểu dữ liệu và validation để phát hiện cấu hình sai trước khi gọi API:

~~~hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "capacity" {
  description = "Số lượng instance tối thiểu và tối đa"
  type = object({
    min = number
    max = number
  })

  validation {
    condition     = var.capacity.min >= 1 && var.capacity.max >= var.capacity.min
    error_message = "capacity.max phải lớn hơn hoặc bằng capacity.min và min phải ít nhất là 1."
  }
}
~~~

Một interface có kiểu rõ ràng giúp consumer hiểu module cần gì. Tránh truyền một object không có cấu trúc với hàng chục cờ boolean như is_prod, enable_special_mode, use_new_network nếu các cờ đó không phản ánh một hợp đồng thực sự.

### Tránh phân nhánh môi trường trong mọi resource

Một module có thể nhận environment để đặt tên, tag hoặc chọn cấu hình phù hợp. Tuy nhiên, nếu hầu hết resource đều có điều kiện phức tạp kiểu so sánh environment rồi chọn nhiều cấu trúc khác nhau, module có thể đã gánh quá nhiều khác biệt về kiến trúc.

Hãy giữ các khác biệt nhỏ trong biến cấu hình. Khi production có kiến trúc, quyền, dữ liệu hoặc vòng đời khác đáng kể, cân nhắc một module chuyên biệt hoặc một root module riêng. Không ép mọi môi trường vào cùng một module khổng lồ chỉ để giảm số thư mục.

## 5. Backend và state riêng cho từng stack

Mỗi root module cần một định danh state ổn định, không trùng với root module khác. Với remote backend, key hoặc đường dẫn state phải phản ánh stack và môi trường.

Ví dụ cấu hình backend S3:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "terraform/shared/network.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

Ở root module production, key có thể là terraform/prod/application.tfstate; staging và dev dùng key khác. Mỗi root module có thể dùng file backend config riêng hoặc partial backend configuration được cấp cho terraform init.

Backend configuration được xử lý trong giai đoạn init và có giới hạn riêng. Không thể tham chiếu input variable, local hoặc data source trong block backend như trong resource thông thường. Không đưa access key hoặc secret vào block backend; sử dụng credential chain, role assumption hoặc cơ chế xác thực được backend hỗ trợ.

Ví dụ trên minh họa backend S3 có native lock file. Hãy xác nhận phiên bản Terraform và tính năng backend mà dự án sử dụng; cấu hình khóa có thể khác ở phiên bản cũ hoặc backend khác. Backend phải được bảo vệ bằng encryption, versioning/backup phù hợp, quyền truy cập tối thiểu và cơ chế khóa khi nhiều tiến trình có thể cùng thao tác.

### Các nguyên tắc bảo vệ state

- Mỗi root module có key riêng, ổn định và được ghi nhận trong quy trình vận hành.
- Không để hai root module độc lập cùng quản lý một state key.
- Giới hạn quyền đọc/ghi backend theo nhóm và môi trường.
- Bật mã hóa và kiểm soát truy cập ở lớp lưu trữ; state có thể chứa dữ liệu nhạy cảm.
- Bật locking nếu backend hỗ trợ và tránh vô hiệu hóa khóa để chạy song song.
- Có versioning hoặc backup để phục hồi khi state bị hỏng hoặc thao tác nhầm.
- Theo dõi ai đã đọc, ghi hoặc thay đổi state khi backend có audit log.

Tách key không tự động tạo ra bảo mật nếu mọi pipeline vẫn dùng cùng một credential có quyền truy cập toàn bộ bucket. Hãy kết hợp ranh giới state với IAM, role hoặc policy ở backend.

## 6. Workspaces, thư mục môi trường và ranh giới cô lập

Terraform workspace cho phép một cấu hình root module có nhiều state độc lập. Đây là cách hữu ích cho một số môi trường tạm thời hoặc nhiều bản triển khai có cùng cấu trúc và cùng cách cấp quyền.

Tuy nhiên, workspace không tạo ra ranh giới bảo mật đầy đủ. Các workspace thường dùng chung mã cấu hình, provider configuration và cách triển khai. Nếu người chạy có quyền thao tác workspace production, việc chọn nhầm workspace hoặc biến đầu vào có thể gây thay đổi production.

### Khi nào workspace phù hợp?

- Tạo môi trường ngắn hạn cho nhánh hoặc thử nghiệm.
- Triển khai nhiều bản sao có cấu trúc gần như giống hệt nhau.
- Quy trình và quyền truy cập giống nhau, chỉ khác state và một số biến đầu vào.

### Khi nào nên dùng root module và backend riêng?

- Production cần credential hoặc approval khác dev.
- Môi trường nằm ở account, subscription, project hoặc region khác nhau.
- Nhóm vận hành khác nhau sở hữu các môi trường.
- Chính sách dữ liệu, backup, network hoặc compliance khác biệt.
- Muốn pipeline và quyền backend chỉ cho phép một nhóm triển khai một môi trường cụ thể.

Với các yêu cầu đó, thư mục root riêng và state riêng thường làm ranh giới rõ ràng hơn. Có thể dùng cùng child module để tái sử dụng mã, nhưng giữ backend, provider và quyền của từng môi trường độc lập.

Không nên dùng workspace như cơ chế duy nhất để bảo vệ production. Cũng không nên tạo một workspace cho mỗi resource; workspace là đơn vị state của cả root module.

## 7. Kết nối tài nguyên dùng chung với môi trường

Khi state dùng chung tạo ra tài nguyên mà state môi trường cần tham chiếu, cần một hợp đồng dữ liệu ổn định. Có ba hướng thường gặp:

1. Công bố output từ state dùng chung và đọc qua terraform_remote_state.
2. Đăng ký thông tin cần thiết vào một dịch vụ discovery hoặc parameter store có quyền truy cập riêng.
3. Dùng data source của provider để tìm resource do hệ thống khác quản lý, nếu có tiêu chí nhận diện ổn định.

### Công bố output rõ ràng

Root module mạng dùng chung có thể công bố một object contract:

~~~hcl
output "network_contract" {
  description = "Thông tin mạng được công bố cho các môi trường tiêu thụ"
  value = {
    network_id         = module.network.network_id
    private_subnet_ids = module.network.private_subnet_ids
    region             = var.region
  }
}
~~~

Root module dev đọc output:

~~~hcl
data "terraform_remote_state" "shared_network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "terraform/shared/network.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  shared_network = data.terraform_remote_state.shared_network.outputs.network_contract
}
~~~

Sau đó module ứng dụng có thể nhận local.shared_network.network_id và local.shared_network.private_subnet_ids. Output nên có tên, kiểu và ý nghĩa ổn định; hãy xem nó như API giữa các stack. Khi đổi cấu trúc output, cần phối hợp producer và consumer để tránh làm hỏng pipeline môi trường.

### Giới hạn bảo mật của remote state

terraform_remote_state chỉ đưa các root outputs ra giao diện cấu hình, nhưng để đọc chúng, consumer vẫn cần truy cập snapshot state ở backend. State có thể chứa nhiều dữ liệu nhạy cảm ngoài các output được công bố. Do đó, quyền đọc backend phải được xem là quyền nhạy cảm.

Nếu consumer chỉ cần một vài ID hoặc giá trị cấu hình và không nên có quyền đọc state, hãy công bố chúng qua một dịch vụ chuyên dụng như parameter store, service discovery hoặc API nội bộ có quyền đọc giới hạn. Không dùng output sensitive như một ranh giới bảo mật giữa các state.

### Data source và ownership

Nếu một tài nguyên được quản lý bởi hệ thống khác, có thể dùng data source của provider để tìm nó theo ID hoặc thuộc tính được kiểm soát. Điều này giúp consumer đọc trạng thái qua API mà không cần state của producer. Tuy nhiên, việc tìm bằng tên hoặc tag phải đủ duy nhất và có quy tắc đặt tên rõ ràng.

Không khai báo cùng một đối tượng bằng resource trong hai state. Data source chỉ đọc; resource thể hiện quyền sở hữu và thay đổi. Nếu hai state cùng nghĩ mình sở hữu một VPC, bucket hoặc security policy, một lần apply/destroy có thể làm hỏng hạ tầng mà state còn lại đang sử dụng.

### Dependency xuyên state

Terraform dependency graph chỉ quản lý phụ thuộc bên trong một lần chạy root module. Việc đọc remote state không tạo ra một dependency graph chung giữa producer và consumer.

Pipeline hoặc hệ thống orchestration cần bảo đảm:

- Shared foundation được triển khai và kiểm chứng trước khi consumer cần nó.
- Thay đổi output contract được review trước khi triển khai consumer.
- Consumer được nâng cấp hoặc chuyển đổi trước khi producer xóa output cũ.
- Môi trường phụ thuộc được dừng hoặc chuyển hướng trước khi hủy tài nguyên dùng chung.

Không thể trông chờ depends_on trong một root module tự điều phối một root module khác. Hãy thể hiện thứ tự trong pipeline hoặc quy trình release.

## 8. Quản lý provider và danh tính triển khai

Provider xác định cách Terraform kết nối tới API và account/region nơi tài nguyên được tạo. Cùng một module có thể được gọi ở nhiều môi trường, nhưng danh tính triển khai và provider configuration phải trỏ tới đúng phạm vi.

Ví dụ một root module dùng AWS provider:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}
~~~

Version constraint cần phù hợp với provider đã được dự án kiểm thử; ví dụ ~> 5.0 cho phép các phiên bản tương thích trong nhánh 5.x theo quy tắc constraint của Terraform. Lock file ghi lại phiên bản cụ thể đã được chọn. Không thay đổi constraint hoặc lock file ngoài một thay đổi có review.

### Dùng provider alias khi một root module cần nhiều phạm vi

Một số stack cần tạo resource ở account hoặc region khác nhau. Có thể dùng provider alias và truyền provider cụ thể vào module:

~~~hcl
provider "aws" {
  region = var.application_region
}

provider "aws" {
  alias  = "shared"
  region = var.shared_region
  assume_role {
    role_arn = var.shared_role_arn
  }
}

module "shared_dns_record" {
  source = "../../../modules/dns-record"

  providers = {
    aws = aws.shared
  }

  zone_id = var.shared_zone_id
  name    = var.application_domain
}
~~~

Đây là ví dụ minh họa; child module phải khai báo provider requirement phù hợp và không tự cấu hình credential. Hãy đặt tên alias theo mục đích hoặc account rõ ràng, tránh các alias mơ hồ như aws2 hoặc other.

Nếu production và dev cần danh tính khác nhau, cách an toàn thường là chạy từng root module trong job riêng với credential riêng. Đừng chỉ dựa vào một biến environment để chuyển account nếu runner vẫn giữ quyền rộng ở tất cả account.

### Credential và quyền tối thiểu

- Ưu tiên workload identity, OIDC hoặc assume role với thời hạn ngắn.
- Cấp quyền backend và quyền provider riêng biệt; đọc state và tạo resource là hai loại quyền khác nhau.
- Không lưu access key hoặc mật khẩu trong HCL, tfvars, backend config hoặc repository.
- Dùng role chỉ cho môi trường đang triển khai và giới hạn theo resource/scope.
- Ghi nhận account, subscription, project và region trong log triển khai mà không ghi credential.
- Có approval riêng cho production và kiểm tra lại identity trước apply.

## 9. Đặt tên, tag và khác biệt cấu hình giữa các môi trường

Tên resource nên giúp người vận hành nhận diện môi trường và owner. Một quy tắc đơn giản có thể kết hợp tổ chức, ứng dụng, môi trường và thành phần:

~~~hcl
locals {
  name_prefix = "${var.organization}-${var.application}-${var.environment}"

  common_tags = {
    Application = var.application
    Environment = var.environment
    ManagedBy   = "Terraform"
    Owner       = var.owner
  }
}
~~~

Sử dụng cùng quy tắc ở các module để tìm kiếm và phân loại resource. Không đặt tên chỉ dựa trên số thứ tự hoặc tên người triển khai; những thông tin đó không giúp xác định ownership lâu dài.

Các tag có thể hỗ trợ cost allocation, inventory, policy và truy vết thay đổi. Nhưng tag không tự tạo ranh giới bảo mật. Quyền truy cập phải được thực thi bằng IAM, network policy và backend permission.

### Dùng for_each với khóa ổn định

Khi tạo nhiều tài nguyên tương tự, dùng for_each với key có ý nghĩa thường dễ quản lý hơn count dựa trên vị trí:

~~~hcl
variable "environments" {
  type = map(object({
    cidr = string
  }))
}

resource "aws_vpc" "environment" {
  for_each   = var.environments
  cidr_block = each.value.cidr

  tags = {
    Name        = "${var.application}-${each.key}"
    Environment = each.key
  }
}
~~~

Khi danh sách thay đổi thứ tự, key ổn định giúp địa chỉ resource không bị đổi chỉ vì vị trí phần tử. Tuy nhiên, ví dụ này tạo nhiều VPC trong cùng một state; nếu mỗi môi trường cần quyền, vòng đời hoặc backend độc lập, hãy triển khai các root module riêng thay vì đưa tất cả vào một map trong một state.

## 10. Kiểm soát thay đổi và pipeline cho từng môi trường

Một pipeline nhiều môi trường cần giữ cùng chất lượng kiểm tra nhưng áp dụng quyền và approval khác nhau. Không nên để một job dùng credential production thực hiện cả plan dev lẫn plan production nếu không có lý do rõ ràng.

Một trình tự thường dùng:

1. Kiểm tra format, validate và module interface.
2. Khởi tạo root module với backend đúng môi trường.
3. Chạy plan với biến và credential của môi trường đó.
4. Lưu plan trong nơi được bảo vệ và review các hành động create/update/replace/destroy.
5. Yêu cầu approval bổ sung cho production.
6. Apply đúng plan đã được review, với cùng cấu hình và bối cảnh.
7. Kiểm chứng tài nguyên và dịch vụ; lưu lại kết quả.

Các lệnh minh họa khi chạy từ thư mục repository:

~~~bash
terraform -chdir=live/dev/application init
terraform -chdir=live/dev/application plan -var-file=dev.tfvars -out=dev.tfplan
terraform -chdir=live/dev/application show dev.tfplan
~~~

Với production, chạy trong job và danh tính production, dùng file biến hoặc nguồn biến production, lưu plan ở vùng bảo vệ và yêu cầu approval theo chính sách. Không copy plan dev sang production; plan gắn với root module, backend, state và đầu vào cụ thể.

### Trình tự giữa shared và environment

Một pipeline có thể tổ chức các stage:

- shared-foundation: triển khai mạng trung tâm, DNS hoặc dịch vụ nền tảng.
- environment-foundation: tạo các thành phần riêng môi trường cần thiết.
- application: triển khai workload.
- verification: kiểm tra kết nối, health và log.

Không nhất thiết mọi lần phát hành ứng dụng đều phải apply shared foundation. Chỉ chạy stage shared khi có thay đổi liên quan hoặc theo lịch quản trị của nhóm nền tảng. Điều này giảm rủi ro thay đổi không cần thiết vào tài nguyên có nhiều consumer.

### Tránh hai pipeline cùng apply một state

State locking ngăn nhiều thao tác ghi state đồng thời khi backend hỗ trợ, nhưng pipeline vẫn nên có concurrency control để tránh queue dài và các apply cạnh tranh. Không tắt locking để tăng tốc. Nếu một job đang chạy, job khác cần chờ hoặc bị hủy theo chính sách; không force-unlock chỉ vì job chờ.

Các môi trường có state riêng có thể triển khai song song nếu chúng không chia sẻ tài nguyên đang thay đổi và backend/provider cho phép. Nếu cùng phụ thuộc một shared resource đang được sửa, pipeline phải điều phối để consumer không dùng một contract ở trạng thái chuyển tiếp.

## 11. Quản lý thay đổi đối với tài nguyên dùng chung

Tài nguyên dùng chung có thể ảnh hưởng nhiều môi trường. Thay đổi CIDR mạng trung tâm, DNS, role nền tảng hoặc endpoint logging có thể làm nhiều consumer gián đoạn dù plan chỉ thuộc một state.

Trước khi sửa shared resource:

- Xác định toàn bộ consumer và owner.
- Kiểm tra khả năng tương thích ngược của output contract.
- Xác định có cần thay thế resource hay chỉ cập nhật thuộc tính.
- Đánh giá downtime, route, DNS TTL, policy và khả năng rollback.
- Thông báo thời điểm thay đổi và cách kiểm tra cho các nhóm consumer.
- Tạo plan riêng cho shared state và review kỹ mọi replace/destroy.
- Triển khai theo giai đoạn nếu nền tảng cho phép, sau đó kiểm tra từng consumer.

### Thay đổi output contract an toàn

Giả sử output private_subnet_ids được đổi thành một object có tên khác. Consumer hiện tại có thể đang tham chiếu trực tiếp output cũ. Nếu xóa output cũ trước khi cập nhật consumer, plan của consumer sẽ lỗi.

Một cách chuyển đổi an toàn:

1. Producer công bố output mới đồng thời giữ output cũ.
2. Consumer được cập nhật để dùng output mới và được triển khai.
3. Xác nhận không còn consumer nào dùng output cũ.
4. Producer xóa output cũ trong một thay đổi riêng.

Đây là cách thay đổi interface theo hướng tương thích ngược. Không thể dùng dependency graph nội bộ của Terraform để tự phát hiện tất cả consumer ở state khác; cần inventory hoặc hợp đồng quản lý ngoài.

### Bảo vệ shared resource khỏi thao tác nhầm

Có thể cân nhắc lifecycle prevent_destroy cho resource có mức độ quan trọng cao:

~~~hcl
resource "aws_vpc" "shared" {
  cidr_block = var.shared_network_cidr

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Đây là một guardrail trong cấu hình. Nó không thay thế backup, quyền backend, review plan hoặc quy trình phục hồi. Nếu resource bị xóa khỏi cấu hình hoàn toàn, guardrail có thể không còn bảo vệ theo cách người vận hành kỳ vọng; hãy kiểm tra plan và chính sách bảo vệ ở lớp nền tảng.

## 12. Chuyển đổi cấu trúc hoặc tách state an toàn

Khi một dự án phát triển từ một state chung thành shared state và state riêng theo môi trường, cần xem đây là một thay đổi ownership. Không chỉ tạo thư mục mới rồi apply; làm như vậy có thể khiến hai state cùng cố quản lý một đối tượng.

Một quy trình chuyển đổi nên gồm:

1. Lập danh sách resource hiện tại, địa chỉ Terraform và owner dự kiến.
2. Xác định resource nào sẽ ở shared state, resource nào thuộc từng environment state.
3. Chọn thời điểm freeze apply và thông báo cho các nhóm liên quan.
4. Tạo backup state và xác minh khả năng đọc/khôi phục.
5. Chuẩn bị cấu hình mới, backend key và quyền truy cập trước khi chuyển ownership.
6. Thực hiện state move/import theo quy trình được kiểm thử cho backend và phiên bản Terraform đang dùng.
7. Kiểm tra state mới có đúng ID resource và state cũ không còn claim resource đã chuyển.
8. Tạo plan cho cả producer và consumer; xác nhận không có thao tác tạo trùng, replace hoặc destroy ngoài dự kiến.
9. Mở lại pipeline theo thứ tự phụ thuộc và theo dõi sau chuyển đổi.

moved block hữu ích khi đổi địa chỉ resource trong cùng một state, chẳng hạn chuyển resource vào module hoặc đổi tên địa chỉ. Nó không tự giải quyết toàn bộ việc chuyển resource giữa hai backend/state độc lập. Việc tách state cần một quy trình chuyển ownership phù hợp, backup và kiểm tra hai phía.

Không xóa state cũ trước khi xác minh state mới đã quản lý đúng resource. Cũng không để hai state cùng ghi nhận một resource như thể cả hai đều có quyền thay đổi nó.

## 13. Các lỗi thường gặp khi tổ chức nhiều môi trường

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Apply dev lại đề xuất thay đổi production | Nhiều môi trường dùng chung state hoặc workspace bị chọn nhầm | Xác minh workspace/backend và tách root/state theo ranh giới vận hành |
| Hai pipeline cùng thay đổi một VPC | Resource dùng chung bị khai báo trong nhiều state | Chọn một state làm owner; các consumer dùng output hoặc data source |
| Module hoạt động ở dev nhưng lỗi ở prod | Khác provider, region, credential hoặc biến đầu vào | So sánh identity, version, tfvars và provider config; pin dependency |
| Consumer không đọc được shared output | Sai backend key, thiếu quyền hoặc output contract đổi | Kiểm tra backend, policy và version contract; cập nhật consumer có thứ tự |
| Xóa shared resource làm nhiều môi trường lỗi | Không kiểm kê consumer hoặc destroy sai thứ tự | Xác định consumer, di chuyển workload và chỉ xóa khi không còn phụ thuộc |
| State lock bị tranh chấp thường xuyên | Nhiều nhóm cùng dùng state quá rộng hoặc pipeline chạy đồng thời | Tách state theo owner/lifecycle và đặt concurrency control |
| Production dùng nhầm credential dev | Pipeline không cô lập danh tính hoặc provider alias sai | Cấp credential theo job/môi trường và kiểm tra account trước plan/apply |
| Mã dev và prod lệch dần | Sao chép cấu hình và sửa thủ công từng môi trường | Tái sử dụng child module, giữ khác biệt trong biến và review thay đổi chung |
| Backend key bị trùng | Copy root module nhưng không đổi backend config | Kiểm tra key duy nhất cho từng root/state trước init |
| Remote state bị dùng như secret store | Consumer có quyền đọc state để lấy một giá trị nhỏ | Công bố dữ liệu cần thiết qua parameter store hoặc API có quyền đọc hẹp |
| Module có quá nhiều cờ môi trường | Một module đang gánh kiến trúc khác nhau đáng kể | Chia interface hoặc module theo năng lực và vòng đời thực tế |

## 14. Checklist review thiết kế

Trước khi đưa một cấu trúc nhiều môi trường vào vận hành, hãy kiểm tra:

- [ ] Mỗi tài nguyên có một owner chịu trách nhiệm rõ ràng.
- [ ] Shared resource được quản lý trong một state có vòng đời phù hợp.
- [ ] Mỗi môi trường có state key riêng và backend permission phù hợp.
- [ ] Không có hai state cùng quản lý một đối tượng.
- [ ] Child module có interface rõ, kiểu dữ liệu và validation phù hợp.
- [ ] Khác biệt giữa môi trường được truyền qua biến có kiểm soát.
- [ ] Production dùng credential, approval và pipeline riêng khi cần.
- [ ] Provider version được khóa và có quy trình nâng cấp.
- [ ] Remote state/output contract không bị dùng như ranh giới bảo mật.
- [ ] Pipeline có thứ tự cho shared foundation và consumer.
- [ ] Thay đổi shared resource có inventory consumer và kế hoạch rollback.
- [ ] State có backup/versioning, encryption, locking và audit phù hợp.
- [ ] Plan được tạo trong đúng root, workspace, backend và biến đầu vào.
- [ ] Destroy được review theo thứ tự phụ thuộc và tác động dữ liệu.

## 15. Bài tập vận dụng

### Bài tập 1: Phân loại tài nguyên

Một công ty có ba môi trường dev, staging và production. Công ty sử dụng DNS zone chung, mạng hub chung, registry image chung, ba database độc lập và ba nhóm máy ứng dụng.

Hãy phân loại tài nguyên, đề xuất owner và state cho từng nhóm. Giải thích vì sao database production không nên nằm trong cùng state với database dev nếu hai môi trường có quyền, backup và lịch phát hành khác nhau.

Gợi ý: DNS, hub network và registry có thể thuộc shared foundation state nếu có cùng owner và vòng đời. Database và máy ứng dụng nên nằm trong state riêng từng môi trường hoặc từng workload độc lập. Consumer đọc thông tin shared qua một contract được công bố.

### Bài tập 2: Thiết kế cấu trúc thư mục

Hãy đề xuất cây thư mục Terraform cho:

- Một mạng trung tâm do nhóm nền tảng quản lý.
- Một ứng dụng được triển khai ở dev, staging và production.
- Một module database dùng chung mã nhưng có backup policy khác nhau.

Nêu backend key, provider identity và file biến của từng root module. Giải thích thư mục nào là root module và thư mục nào là child module.

### Bài tập 3: Đọc plan của shared state

Một thay đổi shared network đề xuất thay thế VPC hiện tại. Có bốn môi trường đang dùng các subnet của VPC này.

Hãy lập danh sách bằng chứng và câu hỏi cần trả lời trước khi review plan: consumer nào bị ảnh hưởng, subnet/route có thể giữ lại không, có migration hay downtime không, output contract có đổi không, và pipeline cần chạy theo thứ tự nào.

Không phê duyệt chỉ dựa trên việc plan không có lỗi. Cần đánh giá tác động vận hành và khả năng chuyển consumer sang tài nguyên mới.

### Bài tập 4: Phát hiện lỗi ownership

Hai root module khác nhau cùng khai báo một bucket log dùng chung. Cả hai state đều đã ghi nhận cùng bucket. Một nhóm chuẩn bị destroy stack dev.

Giải thích rủi ro và đề xuất cách xác định state owner, kiểm tra trạng thái, chuyển ownership và bảo đảm consumer còn lại không bị mất dữ liệu. Không dùng thao tác xóa state tùy tiện làm bước đầu tiên.

## 16. Tự kiểm tra

**Câu 1.** Điều gì nên quyết định việc một resource thuộc shared state hay environment state?

- A. Tên resource có chữ shared hay không.
- B. Owner, vòng đời, quyền thay đổi và phạm vi ảnh hưởng của resource.
- C. Số lượng dòng HCL trong file.
- D. Việc resource được tạo bằng module hay resource trực tiếp.

Đáp án: B. Ranh giới state nên phản ánh quyền sở hữu và vòng đời vận hành để giới hạn blast radius.

**Câu 2.** Một child module được gọi từ ba root module khác nhau sẽ có bao nhiêu state?

- A. Một state do module tự tạo.
- B. Ba state, mỗi state thuộc root module gọi nó.
- C. Không có state vì module chỉ tái sử dụng mã.
- D. Một state chung cho toàn bộ môi trường.

Đáp án: B. Child module không tạo state riêng; resource của nó thuộc state của root module đang triển khai.

**Câu 3.** Vì sao không nên coi workspace là ranh giới bảo mật duy nhất cho production?

- A. Workspace không tạo state độc lập.
- B. Workspace không dùng được với remote backend.
- C. Các workspace thường dùng chung cấu hình và cách cấp quyền; chọn nhầm workspace có thể gây thay đổi sai môi trường.
- D. Workspace không hỗ trợ biến đầu vào.

Đáp án: C. Workspace giúp tách state trong cùng root module nhưng không tự tạo credential, backend permission hoặc approval riêng.

**Câu 4.** terraform_remote_state có hạn chế bảo mật nào?

- A. Không thể đọc output.
- B. Consumer cần truy cập state snapshot ở backend, vốn có thể chứa dữ liệu nhạy cảm ngoài output.
- C. Nó tự tạo dependency graph giữa các state.
- D. Nó tự khóa mọi pipeline consumer.

Đáp án: B. Chỉ output được đưa ra trong biểu thức, nhưng quyền đọc backend vẫn cần được bảo vệ như quyền truy cập state.

**Câu 5.** Khi tách một resource từ state chung sang state riêng, hành động nào phù hợp?

- A. Apply cấu hình mới ở state đích ngay để tạo resource lần nữa.
- B. Xóa state cũ trước, sau đó chạy apply ở state mới.
- C. Lập kế hoạch chuyển ownership, backup state, thực hiện move/import có kiểm soát và kiểm tra cả hai state.
- D. Để cả hai state cùng quản lý resource cho tới khi ổn định.

Đáp án: C. Tách state là thay đổi ownership. Cần bảo đảm resource chỉ có một state quản lý và không tạo trùng hoặc mất liên kết.

## Kết luận

Tổ chức tài nguyên dùng chung và tài nguyên riêng của từng môi trường là quyết định về ownership, vòng đời và quyền vận hành. Hãy gom tài nguyên dùng chung vào stack do một nhóm chịu trách nhiệm, tách workload theo môi trường khi quyền và lịch thay đổi độc lập, rồi tái sử dụng child module để giữ cấu hình nhất quán. Backend key, credential và pipeline cần phản ánh đúng ranh giới đó. Khi các state trao đổi dữ liệu, hãy công bố output có hợp đồng rõ ràng và bảo vệ quyền đọc state. Một thiết kế tốt giúp thay đổi ở dev có phạm vi ảnh hưởng giới hạn, production có kiểm soát riêng và shared foundation được nâng cấp mà không làm các consumer mất kết nối bất ngờ.
