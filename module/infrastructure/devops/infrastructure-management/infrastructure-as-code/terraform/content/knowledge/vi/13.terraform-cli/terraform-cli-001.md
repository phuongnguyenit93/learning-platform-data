# Khởi tạo thư mục làm việc và tải phụ thuộc bằng terraform init

## Mục tiêu

Trước khi Terraform có thể lập kế hoạch hoặc quản lý hạ tầng, thư mục cấu hình cần được chuẩn bị. Terraform phải biết root module đang sử dụng provider nào, cần tải những module con nào và state sẽ được lưu ở backend nào. Lệnh `terraform init` thực hiện bước khởi tạo này để thư mục làm việc sẵn sàng cho các lệnh tiếp theo.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong quy trình đó, `terraform init` là bước chuẩn bị phụ thuộc và backend có thể lặp lại, giúp các thành viên và pipeline làm việc trên cùng một cấu hình.

Sau khi hoàn thành, bạn có thể:

- Xác định root module và các thành phần Terraform cần khởi tạo.
- Giải thích vai trò của provider, child module, backend và lock file.
- Chạy `terraform init` và nhận biết những tệp, thư mục được tạo ra.
- Hiểu khi nào cần khởi tạo lại sau khi thay đổi provider, module hoặc backend.
- Phân biệt `-upgrade`, `-reconfigure`, `-migrate-state` và `-backend=false`.
- Quản lý `.terraform.lock.hcl` và thư mục `.terraform/` đúng cách trong Git.
- Xử lý các lỗi phổ biến khi tải provider, module hoặc kết nối backend.

## `terraform init` làm gì?

`terraform init` khởi tạo thư mục làm việc Terraform. Lệnh này chuẩn bị những thành phần mà root module cần trước khi chạy `validate`, `plan` hoặc `apply`:

1. Đọc cấu hình Terraform trong thư mục hiện tại và xác định các yêu cầu provider.
2. Cài đặt provider plugin phù hợp với nguồn và ràng buộc phiên bản đã khai báo.
3. Tải hoặc cập nhật các child module được tham chiếu trong cấu hình.
4. Khởi tạo backend để Terraform biết nơi đọc và ghi state.
5. Tạo hoặc cập nhật lock file của provider để ghi nhận lựa chọn phiên bản và checksum.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    A[Thư mục root module] --> B[Đọc cấu hình Terraform]
    B --> C[Xác định provider requirements]
    B --> D[Tìm module sources]
    B --> E[Đọc cấu hình backend]
    C --> F[Tải provider và cập nhật lock file]
    D --> G[Tải child modules]
    E --> H[Khởi tạo backend]
    F --> I[Thư mục sẵn sàng]
    G --> I
    H --> I
~~~

`terraform init` không tạo hoặc cập nhật tài nguyên hạ tầng. Nó chỉ chuẩn bị môi trường làm việc và phụ thuộc. Những thay đổi đối với tài nguyên được xem xét bằng `terraform plan` và thực hiện bằng `terraform apply` sau khi đã review.

## Chuẩn bị root module

Terraform coi thư mục hiện tại chứa các tệp `.tf` là root module của lần chạy. Các file `.tf` trong cùng thư mục được ghép thành một cấu hình logic; tên file như `main.tf`, `variables.tf` hoặc `outputs.tf` chỉ là quy ước tổ chức.

Ví dụ cấu trúc ban đầu:

~~~text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
~~~

Trong `main.tf`, khai báo phiên bản Terraform và provider cần dùng:

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

module "network" {
  source = "./modules/network"
}
~~~

Giải thích các thành phần:

- `required_version` giới hạn phiên bản Terraform CLI mà cấu hình hỗ trợ. Đây là ràng buộc phiên bản CLI, không phải phiên bản provider.
- `required_providers` khai báo provider cần cài đặt. `source` xác định địa chỉ provider, còn `version` giới hạn các phiên bản được chấp nhận.
- Khối `provider` cấu hình cách provider kết nối tới nền tảng đích, ở đây là AWS region.
- Khối `module` gọi một child module từ đường dẫn tương đối `./modules/network`.

Terraform đọc yêu cầu provider từ root module và các module con để xác định những plugin cần có. Các module có thể khai báo yêu cầu provider riêng; root module thường chịu trách nhiệm cấu hình provider và truyền provider configuration cho child module khi cần.

## Kiểm tra Terraform CLI trước khi init

Mở terminal tại thư mục dự án và kiểm tra CLI:

~~~shell
terraform version
~~~

Lệnh hiển thị phiên bản Terraform đang cài. Nếu terminal không nhận diện lệnh, hãy kiểm tra cài đặt và biến môi trường `PATH`, sau đó mở terminal mới.

Nếu cấu hình có `required_version`, phiên bản CLI hiện tại phải thỏa ràng buộc đó. Ví dụ trong bài yêu cầu Terraform `>= 1.10.0`, phù hợp với ví dụ S3 backend dùng native state locking qua `use_lockfile`. Trong CI/CD, nên cố định phiên bản Terraform CLI bằng image hoặc công cụ quản lý phiên bản đã được tổ chức phê duyệt để các lần chạy có hành vi nhất quán.

Chuyển vào thư mục root module:

~~~shell
cd terraform-project
~~~

Hãy chạy `terraform init` từ đúng thư mục root. Nếu chạy trong một thư mục con không phải module độc lập, Terraform có thể không tìm thấy cấu hình mà bạn mong muốn hoặc khởi tạo một module khác.

## Chạy terraform init lần đầu

Tại root module, chạy:

~~~shell
terraform init
~~~

Nếu cấu hình dùng local child module và provider từ Terraform Registry, Terraform sẽ tải module và provider tương ứng. Khi thành công, terminal thường hiển thị thông báo khởi tạo hoàn tất và gợi ý chạy `terraform plan`.

Trong thư mục dự án, bạn sẽ thấy các thành phần như:

| Đường dẫn | Nội dung | Cách quản lý thường dùng |
|---|---|---|
| `.terraform/` | Provider plugin, module đã tải và dữ liệu làm việc nội bộ | Giữ cục bộ; thường thêm vào `.gitignore` |
| `.terraform.lock.hcl` | Phiên bản provider được chọn và checksum để xác minh gói cài đặt | Commit vào Git để nhóm dùng lựa chọn provider nhất quán |
| `terraform.tfstate` | State cục bộ nếu dùng backend mặc định | Không commit; cần bảo vệ vì có thể chứa dữ liệu nhạy cảm |

Không phải dự án nào cũng tạo `terraform.tfstate` ngay sau init. Với backend từ xa, state được lưu ở backend; với thư mục chưa apply tài nguyên, state cục bộ có thể chưa xuất hiện.

## Provider được tải và khóa phiên bản như thế nào?

Provider là plugin cho phép Terraform giao tiếp với một nền tảng hoặc API. Ví dụ `hashicorp/aws` cung cấp resource và data source để quản lý, đọc thông tin AWS. `required_providers` xác định provider cần có và dải phiên bản được phép sử dụng.

Khi init, Terraform tìm một phiên bản thỏa ràng buộc. Nếu chưa có lock file, Terraform chọn một phiên bản phù hợp và ghi lựa chọn cùng checksum vào `.terraform.lock.hcl`. Những lần init tiếp theo sử dụng phiên bản đã khóa nếu phiên bản đó vẫn thỏa các ràng buộc.

Ví dụ lock file có thể chứa một block tương tự:

~~~hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.x.y"
  constraints = "~> 5.0"
  hashes = [
    "h1:...",
    "zh:...",
  ]
}
~~~

Đây là ví dụ minh họa cấu trúc; nội dung thực tế do Terraform sinh ra và chứa phiên bản cùng checksum cụ thể. Không tự sửa lock file bằng tay.

Hãy commit `.terraform.lock.hcl` cùng cấu hình để máy của thành viên khác và pipeline cài cùng phiên bản provider. Lock file giúp bảo đảm tính lặp lại của provider selection; nó không khóa phiên bản Terraform CLI và cũng không thay thế ràng buộc phiên bản module.

Khi triển khai trên nhiều hệ điều hành hoặc kiến trúc, lock file có thể chứa checksum cho nhiều nền tảng. Có thể bổ sung checksum cho nền tảng cần hỗ trợ bằng lệnh `terraform providers lock` trong quy trình chuẩn của nhóm. Chỉ thực hiện khi cần và review thay đổi lock file như một thay đổi phụ thuộc.

## Tải child module

Module cho phép đóng gói resource, variable và output để tái sử dụng. Root module có thể gọi module từ đường dẫn cục bộ, Terraform Registry hoặc nguồn Git.

Ví dụ dùng module cục bộ:

~~~hcl
module "network" {
  source = "./modules/network"
}
~~~

Ví dụ khai báo module từ Terraform Registry:

~~~hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"
}
~~~

Ví dụ khai báo module từ Git với tag cụ thể:

~~~hcl
module "network" {
  source = "git::https://example.com/platform/terraform-network.git?ref=v1.2.0"
}
~~~

URL Git ở trên là địa chỉ minh họa. Trong dự án thực tế, dùng repository đã được phê duyệt và chọn tag hoặc commit phù hợp. Khi dùng module Registry, `version` xác định dải phiên bản module; khi dùng Git, `ref` xác định nhánh, tag hoặc commit cần lấy.

Terraform tải module vào thư mục làm việc `.terraform/modules`. Khi source hoặc version constraint thay đổi, chạy lại `terraform init` để Terraform lấy cấu hình module mới. Với nguồn Git, pin tag hoặc commit giúp tránh việc một nhánh thay đổi làm cấu hình nhận nội dung khác giữa các lần chạy.

Provider lock file và module source version là hai cơ chế khác nhau. `.terraform.lock.hcl` khóa lựa chọn provider; phiên bản module Registry được khai báo trong module block, còn Git module cần ref phù hợp để xác định phiên bản nguồn.

## Khởi tạo backend

Backend xác định nơi Terraform lưu state và cách Terraform truy cập state đó. Nếu không khai báo backend, Terraform dùng local backend và lưu state trong thư mục làm việc. Với nhóm làm việc chung, remote backend có thể cung cấp lưu trữ tập trung, kiểm soát truy cập và locking tùy backend.

Ví dụ khai báo S3 backend:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    use_lockfile = true
    encrypt      = true
  }
}
~~~

Đây là ví dụ cấu hình; bucket phải tồn tại và người chạy cần quyền truy cập phù hợp. Thuộc tính `use_lockfile` bật native S3 state locking, được hỗ trợ từ Terraform 1.10.0; IAM policy cần cho phép thao tác với object lock file theo yêu cầu của backend. Không đưa access key hoặc secret vào block backend. Dùng role, environment hoặc cơ chế xác thực của nền tảng.

Khi chạy `terraform init`, Terraform khởi tạo backend đã khai báo và lưu metadata cấu hình backend cục bộ trong `.terraform/`. Với remote backend, các lệnh tiếp theo đọc và ghi state theo backend đó. Quyền truy cập backend thường quan trọng hơn quyền đọc cấu hình HCL, vì state có thể chứa thông tin nhạy cảm.

Các giá trị trong backend block phải là cấu hình tĩnh; không tham chiếu `var.*`, `local.*` hoặc output của resource vì backend được khởi tạo trước khi Terraform đánh giá graph tài nguyên. Nếu cần thay đổi một vài giá trị backend theo môi trường, có thể truyền file cấu hình backend bằng `-backend-config`:

~~~shell
terraform init -backend-config="backend-prod.hcl"
~~~

File backend config không nên chứa credential lâu dài. Hãy kiểm soát quyền đọc, không commit secret và bảo vệ thông tin định danh backend để tránh khởi tạo nhầm state của môi trường khác.

## Khi nào cần chạy lại terraform init?

`terraform init` được thiết kế để chạy lặp lại. Chạy lại khi:

- Bắt đầu làm việc trên một bản checkout mới hoặc thư mục làm việc chưa được khởi tạo.
- Thêm, xóa hoặc thay đổi yêu cầu provider trong `required_providers`.
- Thay đổi source hoặc version của child module.
- Thêm backend hoặc thay đổi cấu hình backend.
- Chuyển sang một working directory hoặc cấu hình cần tải phụ thuộc mới.
- CI/CD tạo môi trường làm việc sạch trước mỗi lần plan/apply.

Nếu không có thay đổi phụ thuộc, chạy lại `terraform init` thường giữ nguyên lựa chọn đã khóa và xác nhận thư mục làm việc đã sẵn sàng. Đây là lý do pipeline có thể chạy init ở đầu mỗi job.

## Các tùy chọn quan trọng

### `-upgrade`

~~~shell
terraform init -upgrade
~~~

Tùy chọn này yêu cầu Terraform xem xét phiên bản mới hơn của provider và module trong phạm vi các ràng buộc cho phép, thay vì giữ nguyên các lựa chọn đã khóa. Với provider, lock file có thể được cập nhật. Hãy dùng khi chủ động nâng cấp dependency, sau đó review diff của `.terraform.lock.hcl`, kiểm tra thay đổi module và chạy validate/plan trước khi triển khai.

Không nên thêm `-upgrade` vào mọi pipeline một cách vô điều kiện nếu mục tiêu là build lặp lại cùng dependency. Việc nâng cấp nên là thay đổi có chủ đích và được review.

### `-reconfigure`

~~~shell
terraform init -reconfigure
~~~

Dùng khi muốn cấu hình lại backend theo thông tin hiện tại và không yêu cầu Terraform di chuyển state từ backend cũ. Terraform bỏ qua metadata backend cũ trong thư mục làm việc và khởi tạo lại theo cấu hình mới. Tùy chọn này không tự sao chép state cũ sang backend mới.

Chỉ dùng khi bạn đã xác nhận backend đích và hiểu state sẽ được lấy từ đâu. Nếu backend mới cần nhận state hiện tại, hãy tìm hiểu tùy chọn migration thay vì dùng `-reconfigure`.

### `-migrate-state`

~~~shell
terraform init -migrate-state
~~~

Dùng khi thay đổi backend và muốn Terraform cố gắng di chuyển state hiện có sang backend mới. Terraform có thể yêu cầu xác nhận và thực hiện sao chép state. Đây là thao tác ảnh hưởng đến nơi lưu state; hãy sao lưu, xác minh quyền truy cập, kiểm tra backend nguồn/đích và thực hiện theo quy trình thay đổi của nhóm.

Không chạy migration chỉ để thử nghiệm trên state production. Sau khi chuyển, xác minh state mới có đúng resource và backend cũ không còn được pipeline sử dụng.

### `-backend=false`

~~~shell
terraform init -backend=false
~~~

Tùy chọn này bỏ qua bước khởi tạo backend. Nó có thể hữu ích khi cần tải provider/module hoặc kiểm tra cấu hình trong môi trường không thể truy cập backend. Lệnh này không thiết lập nơi lưu state dùng chung và không chứng minh cấu hình backend hoạt động.

## Quy trình khởi tạo trong dự án mới

Một quy trình cơ bản từ thư mục root module:

~~~shell
terraform version
terraform init
terraform fmt -recursive
terraform validate
terraform plan
~~~

Vai trò từng lệnh:

| Lệnh | Mục đích |
|---|---|
| `terraform version` | Kiểm tra CLI hiện tại |
| `terraform init` | Cài provider/module và khởi tạo backend |
| `terraform fmt -recursive` | Định dạng các tệp Terraform trong thư mục và module con |
| `terraform validate` | Kiểm tra tính hợp lệ nội bộ của cấu hình sau khi init |
| `terraform plan` | Đọc trạng thái và hiển thị thay đổi hạ tầng dự kiến |

Đọc kỹ plan trước khi apply. `init`, `fmt` và `validate` không tạo tài nguyên; plan cũng chỉ hiển thị dự kiến. Việc thay đổi hạ tầng diễn ra ở bước `terraform apply`.

## Sử dụng terraform init trong CI/CD

Pipeline thường chạy trong môi trường sạch, vì vậy cần khởi tạo dependency trước khi validate và plan. Một ví dụ shell:

~~~shell
terraform init -input=false
terraform validate
terraform plan -input=false -out=tfplan
~~~

`-input=false` khiến Terraform không chờ nhập tương tác. Nếu backend hoặc module yêu cầu thông tin đầu vào mà pipeline chưa cung cấp, lệnh sẽ báo lỗi thay vì dừng chờ người dùng. Pipeline cần cấp quyền và cấu hình backend trước bước init.

Để tái lập dependency, commit `.terraform.lock.hcl`, pin phiên bản Terraform CLI trong môi trường chạy, đặt version constraint cho provider và module, đồng thời tránh `-upgrade` trừ khi pipeline đang thực hiện một công việc nâng cấp có chủ đích. Artifact `tfplan` có thể chứa dữ liệu nhạy cảm; lưu trữ và truyền nó giữa các job theo quyền truy cập và thời hạn phù hợp.

## Bảo vệ tệp sau khi init

Một `.gitignore` cơ bản có thể gồm:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
~~~

Không ignore `.terraform.lock.hcl`; hãy commit file này để nhóm sử dụng cùng lựa chọn provider. State và plan có thể chứa dữ liệu nhạy cảm, vì vậy không commit vào repository hoặc công khai artifact. Với remote backend, giới hạn quyền truy cập và bật mã hóa, audit cùng locking theo khả năng của backend.

Nếu file state hoặc plan đã từng được Git theo dõi, thêm `.gitignore` không tự gỡ nó khỏi repository. Cần xử lý tracking và lịch sử theo quy trình bảo mật của nhóm; nếu secret đã lộ, phải thu hồi hoặc xoay vòng secret tương ứng.

## Lỗi thường gặp khi init

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `terraform` không được nhận diện | CLI chưa cài hoặc không có trong `PATH` | Kiểm tra cài đặt, `PATH` và mở terminal mới |
| Không tìm được provider | Sai `source` hoặc provider không tồn tại trong Registry/mirror | Kiểm tra `required_providers`, địa chỉ nguồn và cấu hình mirror |
| Không tải được provider | Mạng, proxy, DNS hoặc registry bị chặn | Kiểm tra kết nối, proxy và quyền truy cập registry |
| Không tải được child module | Sai source, tag/ref hoặc không có quyền đọc Git repository | Kiểm tra module source, version/ref và credential của môi trường chạy |
| Phiên bản provider không thỏa constraint | Ràng buộc quá chặt hoặc lock file giữ phiên bản không phù hợp | Kiểm tra constraint; chỉ dùng `-upgrade` khi được phép nâng cấp |
| Backend access denied | Thiếu quyền đọc/ghi state hoặc xác thực sai | Kiểm tra role, policy, bucket/key và cơ chế xác thực; không ghi secret vào HCL |
| Backend configuration changed | Metadata backend cũ khác cấu hình mới | Xác định có cần migration state hay chỉ reconfigure trước khi chọn cờ |
| Init thành công nhưng validate thất bại | Cấu hình HCL sai hoặc thiếu thuộc tính bắt buộc | Đọc vị trí lỗi, sửa cấu hình rồi chạy lại validate |

Khi chẩn đoán lỗi, xác định lỗi nằm ở lớp nào: Terraform CLI, provider registry, module source hay backend. Không xóa `.terraform/` hoặc lock file một cách tùy tiện để xử lý mọi lỗi; trước tiên hãy đọc thông báo và xác định dữ liệu nào cần được giữ lại.

## Bài tự kiểm tra

1. `terraform init` chuẩn bị những thành phần nào của thư mục làm việc?
2. Vì sao `.terraform.lock.hcl` nên được commit nhưng `.terraform/` thường không được commit?
3. Lock file có khóa phiên bản Terraform CLI và module Git hay không?
4. Khi thay đổi backend và cần chuyển state, nên tìm hiểu `-migrate-state` hay `-reconfigure`? Hai tùy chọn khác nhau thế nào?
5. `-upgrade` thay đổi lựa chọn dependency ra sao và vì sao không nên dùng vô điều kiện trong pipeline?
6. Vì sao `terraform init` thành công không có nghĩa tài nguyên hạ tầng đã được tạo?

Bạn hoàn thành bài khi có thể khởi tạo một root module, giải thích nguồn provider/module/backend, xác định các tệp được tạo ra và lựa chọn đúng tùy chọn init khi dependency hoặc backend thay đổi.

Trong quy trình Terraform, hãy xem `terraform init` là bước chuẩn bị có thể lặp lại và cần được kiểm soát phiên bản. Giữ lock file trong Git, pin module source, bảo vệ backend state và review mọi thay đổi dependency trước khi chuyển sang `plan` và `apply`.
