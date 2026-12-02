# Khởi tạo nơi lưu trạng thái và các phụ thuộc cần có trước lần chạy đầu

Trước khi một dự án Infrastructure as Code (IaC) có thể tạo hoặc thay đổi hạ tầng, công cụ cần biết nơi lưu trạng thái quản lý, cần dùng những provider và module nào, và có đủ điều kiện để truy cập các hệ thống liên quan hay không. Nếu những thành phần này chưa được chuẩn bị, lần chạy đầu có thể thất bại trước khi công cụ kịp tạo tài nguyên. Nếu cấu hình backend hoặc dependency bị thay đổi thiếu kiểm soát, nhóm còn có thể mất liên kết với state hiện có hoặc tạo ra kế hoạch khác với dự kiến.

**Khởi tạo môi trường thực thi là quá trình chuẩn bị backend lưu state, cài đặt đúng provider và module, thiết lập danh tính cùng quyền truy cập, và xác nhận các điều kiện mạng, công cụ trước khi chạy plan hoặc apply.** Với Terraform, lệnh `terraform init` là bước khởi tạo chính. Lệnh này chuẩn bị thư mục làm việc, cấu hình backend và tải các dependency cần thiết; nó không tự tạo máy chủ, mạng hay các tài nguyên hạ tầng được mô tả trong cấu hình.

Trong module DEVOPS_IAC_FUNDAMENTALS, việc chuẩn bị lần chạy đầu phải gắn với mục tiêu quản lý state và dependency nhất quán. Mỗi môi trường cần có nơi lưu state phù hợp, quyền truy cập rõ ràng, phiên bản công cụ có thể tái lập và quy trình khởi tạo có thể review. Các lần chạy tiếp theo cũng phải sử dụng cùng những quy ước này để tránh khác biệt giữa máy cá nhân và CI/CD.

## Những gì cần sẵn sàng trước lần chạy đầu

Một dự án IaC thường phụ thuộc vào nhiều thành phần. Có thể chia thành các nhóm sau:

| Thành phần | Vai trò | Ví dụ cần chuẩn bị |
|---|---|---|
| Mã cấu hình | Mô tả trạng thái hạ tầng mong muốn | Root module, module con, tệp biến và quy ước môi trường |
| Backend và state | Lưu ánh xạ giữa khai báo và tài nguyên đã quản lý | Storage backend, quyền đọc/ghi, mã hóa, khóa state và sao lưu |
| Provider | Giao tiếp với API của nền tảng đích | Provider source, version constraint, credential và endpoint |
| Module | Đóng gói cấu hình dùng chung | Module registry, Git source hoặc module cục bộ cùng phiên bản |
| Toolchain | Chạy và kiểm tra mã IaC | Terraform/OpenTofu CLI, runtime và tiện ích phụ trợ |
| Danh tính và quyền | Cho phép khởi tạo backend và thao tác tài nguyên | Workload identity, role, service account hoặc credential ngắn hạn |
| Mạng và chứng thư | Kết nối tới backend, registry và API | DNS, route, firewall, proxy, CA và TLS |
| Pipeline và runner | Thực hiện quy trình thống nhất | Runner chuẩn hóa, biến môi trường, secret manager và cơ chế phê duyệt |

Không phải mọi dự án đều dùng cùng một loại backend hoặc provider. Tuy nhiên, cần xác định trước mỗi thành phần thuộc về ai, được cấu hình ở đâu và cách kiểm tra nó hoạt động.

## Backend và state là gì?

State là dữ liệu mà công cụ IaC dùng để liên kết các khai báo trong mã với tài nguyên thực tế mà công cụ đang quản lý. State có thể chứa định danh tài nguyên, thuộc tính đã biết, quan hệ phụ thuộc và một số giá trị nhạy cảm. Nó cho phép công cụ biết tài nguyên nào đã tồn tại, tài nguyên nào cần cập nhật và tài nguyên nào có thể cần tạo hoặc xóa.

Backend xác định nơi và cách công cụ lưu state. Với Terraform, nếu không khai báo backend từ xa, state thường được lưu cục bộ trong tệp `terraform.tfstate` của thư mục làm việc. Cách này có thể phù hợp cho thử nghiệm cá nhân, nhưng gây khó khăn khi nhiều người hoặc pipeline cùng quản lý một môi trường.

Trong nhóm làm việc, backend từ xa thường được dùng để:

- Cho phép các thành viên và pipeline truy cập cùng một state theo quyền được cấp.
- Hỗ trợ khóa state khi backend có khả năng locking, giảm nguy cơ hai tiến trình cùng ghi state.
- Mã hóa dữ liệu khi lưu và khi truyền theo khả năng của backend.
- Tích hợp sao lưu, phiên bản hóa hoặc chính sách lưu giữ.
- Tách state theo môi trường, tài khoản, hệ thống hoặc ranh giới sở hữu.

Backend không tự động tạo ra tính an toàn. Nhóm vẫn phải cấu hình quyền tối thiểu, mã hóa, sao lưu, logging và khóa phù hợp. Không phải backend nào cũng hỗ trợ locking; cần kiểm tra khả năng và cách cấu hình của backend đang dùng.

## Phân biệt backend, provider và module

Ba thành phần này thường được chuẩn bị trong cùng lần `terraform init`, nhưng chúng có trách nhiệm khác nhau:

| Thành phần | Dùng để làm gì? | Thời điểm cần thiết |
|---|---|---|
| Backend | Đọc, ghi và có thể khóa state | Khi khởi tạo thư mục làm việc và thực hiện thao tác cần state |
| Provider | Gọi API để đọc hoặc thay đổi tài nguyên của nền tảng | Khi validate một số cấu hình provider, lập plan hoặc áp dụng thay đổi cần provider |
| Module | Tái sử dụng các nhóm tài nguyên và logic cấu hình | Khi cấu hình tham chiếu module bên ngoài hoặc module cục bộ |

Backend thường được khởi tạo trước khi công cụ có thể quản lý state của root module. Provider chịu trách nhiệm giao tiếp với hệ thống đích, còn module cung cấp cấu trúc cấu hình. Credential dùng cho backend và credential dùng cho provider có thể khác nhau. Ví dụ, pipeline cần quyền đọc/ghi bucket state và quyền tạo máy ảo trong cloud; hai quyền này nên được cấp và kiểm soát riêng nếu có thể.

Với Terraform, cấu hình backend không thể tham chiếu biến, local, data source hoặc thuộc tính resource như cấu hình provider thông thường. Backend phải được xác định ở giai đoạn khởi tạo, trước khi Terraform có thể đọc state và xây dựng đồ thị tài nguyên. Vì vậy, các giá trị như tên bucket, đường dẫn state hoặc endpoint backend cần được cung cấp qua cấu hình backend tĩnh hoặc cơ chế partial configuration phù hợp.

## Khai báo backend và provider

Ví dụ dưới đây minh họa một root module dùng backend S3 và AWS provider:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    bucket = "company-iac-state"
    key    = "production/network/terraform.tfstate"
    region = "ap-southeast-1"
    encrypt = true
  }
}

provider "aws" {
  region = var.aws_region
}
```

Đây là ví dụ minh họa; dự án cần chọn phiên bản Terraform, provider và thuộc tính backend tương thích với môi trường thực tế. Bucket state phải được tạo và cấu hình quyền trước khi khởi tạo backend. Ví dụ trên cũng chưa thể hiện đầy đủ cấu hình locking, logging, versioning và chính sách mã hóa cần có của một backend production.

Các điểm cần phân biệt:

- `backend "s3"` chỉ định nơi lưu state; nó không phải AWS provider.
- `provider "aws"` dùng để đọc và quản lý tài nguyên AWS.
- `required_version` giới hạn phiên bản Terraform mà cấu hình hỗ trợ.
- `required_providers` khai báo nguồn và constraint phiên bản provider.
- `key` xác định vị trí state trong backend; cần thiết kế khác nhau cho từng môi trường hoặc phạm vi quản lý.

Không nên đặt access key hoặc secret key trực tiếp trong khối backend hoặc provider. Backend configuration có thể được lưu trong metadata thư mục làm việc và plan file; đưa bí mật vào đó có thể làm lộ thông tin xác thực. Hãy dùng workload identity, role hoặc biến môi trường được cấp an toàn theo hướng dẫn của backend.

## Partial backend configuration

Một số thông tin backend có thể khác theo môi trường hoặc không muốn lưu trong mã nguồn. Terraform hỗ trợ partial backend configuration: giữ một phần khai báo trong khối backend, sau đó cung cấp phần còn lại trong tệp cấu hình backend hoặc qua tham số `-backend-config` khi chạy `terraform init`.

Ví dụ trong mã nguồn:

```hcl
terraform {
  backend "s3" {}
}
```

Tệp cấu hình cho production có thể chứa các giá trị không bí mật:

```hcl
bucket = "company-iac-state"
key    = "production/network/terraform.tfstate"
region = "ap-southeast-1"
encrypt = true
```

Khởi tạo bằng:

```bash
terraform init -backend-config=backend-production.hcl
```

Tệp backend config cần được quản lý phiên bản hoặc được tạo từ nguồn cấu hình có kiểm soát. Không đưa credential bí mật vào tệp này. Nếu mỗi môi trường có backend khác nhau, hãy dùng tệp hoặc tham số riêng có tên rõ ràng và kiểm tra rằng pipeline đang khởi tạo đúng môi trường đích.

Backend configuration không hỗ trợ biểu thức Terraform như `var.environment` hoặc `data.aws_caller_identity.current.account_id`. Điều này có nghĩa là không thể dùng một data source trong cùng cấu hình để tự tìm nơi lưu state trước khi backend được khởi tạo. Thông tin backend phải có sẵn từ quy trình bootstrap hoặc từ cấu hình triển khai bên ngoài.

## Chuẩn bị backend từ xa trước khi dùng

Một tình huống thường gặp là chính dự án IaC cần tạo bucket, storage account hoặc database dùng để lưu state. Đây là quan hệ phụ thuộc vòng tròn: muốn chạy IaC cần backend, nhưng backend lại là tài nguyên mà IaC muốn tạo.

Giải pháp phổ biến là tách bước bootstrap backend:

1. Tạo backend bằng quy trình nền tảng đã được phê duyệt, một stack bootstrap riêng hoặc thao tác quản trị có kiểm soát.
2. Cấu hình mã hóa, versioning/snapshot, quyền truy cập, logging và locking nếu backend hỗ trợ.
3. Xác minh danh tính chạy IaC có thể truy cập backend đúng phạm vi.
4. Khởi tạo root module chính với backend đã sẵn sàng.
5. Sau khi backend hoạt động ổn định, có thể đưa việc quản lý vòng đời backend vào một stack riêng, với state và quyền sở hữu độc lập.

Ví dụ sơ đồ:

```mermaid
flowchart TD
    A[Quy trình bootstrap được kiểm soát] --> B[Tạo storage backend và quyền]
    B --> C[Kiểm tra mã hóa, versioning và locking]
    C --> D[Terraform init root module chính]
    D --> E[Đọc state và cài dependency]
    E --> F[Plan và review]
    F --> G[Apply tài nguyên hạ tầng]
```

Không nên để stack quản lý backend phụ thuộc vào chính state backend mà nó đang tạo nếu chưa có quy trình chuyển state được thiết kế. Cần xác định rõ ai sở hữu backend, cách phục hồi backend và thứ tự khi phải xóa hoặc di chuyển môi trường.

## Lệnh `terraform init` làm những gì?

`terraform init` chuẩn bị thư mục làm việc cho root module. Các tác vụ chính thường gồm:

- Khởi tạo hoặc cấu hình lại backend theo khai báo hiện tại.
- Tải provider plugin cần thiết theo constraint và lock file.
- Tải module bên ngoài được tham chiếu trong cấu hình.
- Tạo hoặc cập nhật `.terraform.lock.hcl` khi cần và khi được phép.
- Chuẩn bị metadata trong thư mục `.terraform` để các lệnh tiếp theo sử dụng.

Lệnh này không thực hiện việc tạo hoặc cập nhật tài nguyên cloud được mô tả trong module. Việc thay đổi tài nguyên được thể hiện trong `terraform plan` và thực thi qua `terraform apply`.

Luồng cơ bản:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
```

Trong môi trường nhóm, nên gọi init từ pipeline với phiên bản CLI đã được khóa, đúng backend config, quyền và lock file. Không nên coi việc init thành công là bằng chứng rằng cấu hình có thể triển khai an toàn; nó chỉ xác nhận bước chuẩn bị cần thiết đã hoàn thành.

## Khóa phiên bản provider và quản lý lock file

Provider là plugin do Terraform tải về để giao tiếp với API. Nếu không quản lý phiên bản, lần init đầu trên máy này có thể tải phiên bản khác với lần init sau trên runner khác, dẫn đến khác biệt schema, hành vi hoặc kết quả plan.

Để hạn chế vấn đề:

- Khai báo source chính xác của từng provider.
- Đặt version constraint phù hợp với phiên bản đã kiểm thử.
- Commit tệp `.terraform.lock.hcl` vào Git để cố định phiên bản provider và checksum đã chọn.
- Trong CI, dùng `terraform init -lockfile=readonly` để không tự ý thay đổi lock file.
- Chỉ nâng cấp provider trong một thay đổi có chủ đích, sau khi review changelog và chạy kiểm thử.

Ví dụ lock file có thể ghi nhận provider `hashicorp/aws` ở một phiên bản cụ thể cùng checksum tương ứng. Người viết không nên tự sửa nội dung lock file bằng tay; hãy dùng lệnh Terraform để cập nhật.

Nếu nhóm có runner chạy trên nhiều hệ điều hành hoặc kiến trúc, có thể chuẩn bị checksum cho các nền tảng mục tiêu bằng lệnh `terraform providers lock -platform=...`. Việc này giúp các runner có thể xác minh provider mà không phải tự tạo lock entry khác nhau ngoài quy trình review.

### Khi nào dùng `-upgrade`?

`terraform init -upgrade` yêu cầu Terraform tìm phiên bản provider và module mới hơn trong phạm vi constraint cho phép, rồi có thể cập nhật lock file. Đây là thao tác nâng cấp dependency, không nên tự động chạy trong mỗi pipeline production.

Quy trình nâng cấp nên gồm:

1. Tạo pull request riêng cho thay đổi constraint hoặc dependency.
2. Chạy `terraform init -upgrade` trong môi trường phát triển.
3. Review thay đổi `.terraform.lock.hcl` và phiên bản module.
4. Chạy format, validate, test module và plan trên môi trường thử nghiệm.
5. Đánh giá thay đổi hành vi hoặc thuộc tính tài nguyên trước khi merge.

Khi pipeline triển khai thông thường chạy `terraform init`, nó nên dùng lock file đã được review. Việc nâng cấp dependency được thực hiện theo nhịp phát hành riêng.

## Quản lý module và nguồn dependency

Module có thể đến từ thư mục cục bộ, Terraform Registry hoặc Git. Module dùng chung giúp chuẩn hóa cách tạo mạng, máy chủ, quyền, lưu trữ và các thành phần hạ tầng khác. Tuy nhiên, nếu nguồn module thay đổi mà không có phiên bản cố định, cùng mã root module có thể tải nội dung khác giữa các lần init.

Ví dụ module từ registry:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = var.network_name
  cidr = var.vpc_cidr
}
```

Ví dụ module từ Git với ref cố định:

```hcl
module "network_baseline" {
  source = "git::https://git.example.com/platform/iac-modules.git//network?ref=v2.3.0"
}
```

Với Git source, `ref` nên là tag phát hành hoặc commit bất biến được kiểm soát. Tránh dùng nhánh thay đổi liên tục như `main` cho triển khai cần tái lập. Với module registry, khai báo `version` để giới hạn phiên bản. Sau khi thay đổi source hoặc version, chạy init để tải dependency mới và review kết quả.

Module cục bộ cũng là dependency. Cần bảo đảm đường dẫn tương đối được tính từ đúng module gọi và các tệp cần thiết được lưu trong repository. Không tham chiếu một thư mục riêng chỉ tồn tại trên máy người phát triển.

## Cài provider và module trong môi trường hạn chế mạng

Runner cần kết nối tới Terraform Registry, Git server hoặc nguồn module, và endpoint tải provider. Trong mạng doanh nghiệp, truy cập có thể đi qua proxy, firewall hoặc registry mirror. Nếu runner không có Internet, nhóm cần chuẩn bị nguồn dependency nội bộ.

Một số cách tổ chức:

- Cấu hình provider network mirror hoặc filesystem mirror được quản trị tập trung.
- Dùng module registry nội bộ hoặc Git server có quyền truy cập được cấp.
- Chuẩn bị cache provider cho runner để giảm tải lặp lại, nhưng vẫn phải xác minh checksum và lock file.
- Đóng gói toolchain trong container image đã được kiểm tra, gồm phiên bản Terraform và tiện ích cần thiết.
- Kiểm soát chứng thư CA của proxy hoặc registry nội bộ để xác minh TLS đúng cách.

Cache giúp tăng tốc nhưng không thay thế version constraint hoặc lock file. Một cache cũ hoặc không đáng tin cậy không được phép quyết định phiên bản dependency mà dự án sử dụng. Khi chuyển sang runner mới, pipeline vẫn phải có khả năng lấy đúng dependency từ nguồn đã cấu hình.

## Danh tính và quyền truy cập khi khởi tạo

Khởi tạo backend và provider có thể yêu cầu hai nhóm quyền khác nhau. Ví dụ, danh tính backend cần đọc/ghi state và lấy lock; danh tính provider cần đọc hoặc thay đổi tài nguyên trong cloud account. Nếu dùng cùng một credential quyền rộng cho cả hai mục đích, sự cố ở một phần pipeline có thể ảnh hưởng tới phạm vi lớn hơn cần thiết.

Nên chuẩn bị:

- Danh tính riêng cho pipeline hoặc workload thay vì dùng tài khoản cá nhân.
- Quyền backend giới hạn vào đúng bucket, container, key hoặc workspace state.
- Quyền provider giới hạn theo account, project, subscription, region và nhóm tài nguyên cần quản lý.
- Xác thực ngắn hạn hoặc workload identity/OIDC khi nền tảng hỗ trợ.
- Secret manager cho credential cần thiết; không commit token hoặc khóa vào Git.
- Quyền đọc/ghi state và quyền apply tài nguyên được tách biệt khi quy trình cho phép.
- Log truy cập backend và API để truy vết hoạt động.

Lưu ý rằng `terraform init` có thể cần credential backend ngay cả khi provider chưa được dùng. Ngược lại, cấu hình backend hoạt động không chứng minh provider đã có quyền đọc hoặc tạo tài nguyên. Cần kiểm tra từng danh tính ở đúng endpoint và phạm vi.

## Mạng, DNS, proxy và chứng thư

Runner phải truy cập được các dịch vụ cần thiết trong quá trình init và triển khai. Những endpoint thường gặp gồm:

- Backend state và dịch vụ khóa state.
- Terraform Registry hoặc provider mirror.
- Git server hoặc module registry.
- Cloud API, private endpoint hoặc API của nền tảng ảo hóa.
- Secret manager, identity provider và dịch vụ cấp token.

Trước lần chạy đầu, kiểm tra DNS phân giải đúng, route và firewall cho phép kết nối, proxy được cấu hình phù hợp, và chứng thư TLS được tin cậy. Nếu dùng proxy doanh nghiệp, không nên tắt xác minh TLS để khắc phục lỗi chứng thư; hãy cài CA chain hợp lệ vào runner hoặc cấu hình trust store theo chính sách.

Một số lỗi init thường do:

- Không phân giải được hostname registry hoặc backend.
- Runner không có route tới private endpoint.
- Proxy chặn phương thức HTTP hoặc endpoint tải provider.
- Chứng thư CA nội bộ chưa được cài đặt.
- Git server yêu cầu credential mà runner chưa được cấp.
- API backend hoặc provider bị giới hạn tốc độ hoặc tạm thời không khả dụng.

Khi gặp lỗi, cần xác định lỗi thuộc backend, provider, module source hay mạng. Không nên đổi backend hoặc xóa thư mục state chỉ để làm cho lệnh init chạy qua.

## Thay đổi backend sau khi đã khởi tạo

Sau lần init đầu, cấu hình backend có thể thay đổi khi nhóm chuyển từ local state sang remote state, chuyển vùng lưu trữ hoặc tách state theo môi trường. Đây là thay đổi quan trọng vì state chứa mối liên hệ với tài nguyên thực tế.

Terraform cung cấp các tùy chọn init liên quan:

| Tùy chọn | Ý nghĩa | Khi dùng |
|---|---|---|
| `terraform init` | Khởi tạo theo cấu hình hiện tại | Lần đầu hoặc khi dependency cần được cài đặt |
| `terraform init -reconfigure` | Bỏ qua cấu hình backend đã lưu trong thư mục làm việc và khởi tạo lại theo backend hiện tại | Khi muốn dùng cấu hình backend khác mà không di chuyển state cũ |
| `terraform init -migrate-state` | Thử di chuyển state từ backend cũ sang backend mới | Khi chuyển vị trí state và cần giữ lịch sử quản lý |
| `terraform init -upgrade` | Cập nhật provider/module trong phạm vi constraint cho phép | Khi thực hiện nâng cấp dependency có kiểm soát |

Không dùng `-reconfigure` như một cách di chuyển state. Nếu mục tiêu là chuyển state, phải xác định rõ nguồn và đích, sao lưu state, kiểm tra quyền và thực hiện quy trình migration phù hợp. Sau khi chuyển, xác minh state ở backend mới và chạy plan để bảo đảm công cụ vẫn nhận diện đúng tài nguyên.

Trước khi thay backend:

1. Dừng các pipeline và phiên chạy khác đang thao tác với state.
2. Sao lưu state hiện tại theo quy trình bảo mật.
3. Xác minh backend đích tồn tại, có mã hóa, quyền và locking cần thiết.
4. Chạy init với tùy chọn phù hợp và review thông báo migration.
5. Xác minh state ở vị trí mới, quyền truy cập và khóa.
6. Chạy plan để kiểm tra không có thay đổi ngoài dự kiến.
7. Cập nhật pipeline và tài liệu vận hành sau khi xác nhận hoàn tất.

## Quy trình khởi tạo lần đầu

Một quy trình có thể áp dụng cho dự án Terraform trong nhóm:

1. **Xác nhận root module:** xác định thư mục chứa cấu hình gốc, môi trường đích và phạm vi state mà module quản lý.
2. **Chuẩn bị backend:** tạo storage, quyền, mã hóa, versioning/snapshot, logging và locking nếu hỗ trợ.
3. **Chuẩn bị danh tính:** cấp credential ngắn hạn hoặc workload identity cho backend và provider theo quyền tối thiểu.
4. **Chuẩn bị toolchain:** cài đúng phiên bản Terraform/OpenTofu và công cụ phụ trợ trên runner chuẩn hóa.
5. **Kiểm tra dependency:** khai báo provider constraint, commit lock file, ghim module version/ref và kiểm tra nguồn tải.
6. **Kiểm tra mạng:** xác nhận DNS, route, proxy, CA và quyền truy cập registry, Git, backend, API.
7. **Chạy init:** thực hiện `terraform init` với backend config và lock file đúng môi trường.
8. **Kiểm tra cấu hình:** chạy format, validate, policy check và tạo plan.
9. **Review plan:** xác nhận account, region, backend, state và các hành động tạo/thay thế/xóa tài nguyên.
10. **Apply có kiểm soát:** chỉ áp dụng sau khi kế hoạch được phê duyệt và điều kiện state còn hợp lệ.
11. **Xác minh sau apply:** kiểm tra tài nguyên, chạy plan lại để xem trạng thái đã hội tụ và lưu kết quả vận hành.

```mermaid
flowchart TD
    A[Chọn root module và môi trường] --> B[Bootstrap backend và quyền]
    B --> C[Chuẩn hóa toolchain và dependency]
    C --> D[Kiểm tra mạng, DNS và TLS]
    D --> E[terraform init]
    E --> F[fmt, validate và policy check]
    F --> G[terraform plan]
    G --> H{Review và phê duyệt?}
    H -- Không --> I[Điều chỉnh cấu hình hoặc đầu vào]
    I --> F
    H -- Có --> J[terraform apply]
    J --> K[Xác minh tài nguyên và state]
    K --> L[Plan lại và lưu kết quả]
```

## Ví dụ cấu trúc repository và pipeline

Một repository có thể tổ chức theo môi trường và module như sau:

```text
infrastructure/
  modules/
    network/
    compute/
  environments/
    development/
      main.tf
      backend.hcl
      terraform.tfvars
      .terraform.lock.hcl
    production/
      main.tf
      backend.hcl
      terraform.tfvars
      .terraform.lock.hcl
```

Đây là một cách tổ chức minh họa; lock file thường được đặt ở root module mà nó áp dụng. Nếu các môi trường là các root module độc lập, mỗi root module có thể cần lock file riêng để phản ánh chính xác provider dependency. Cần xác định cách tổ chức phù hợp với cấu trúc repository thực tế.

Pipeline cho production có thể thực hiện:

```bash
terraform -chdir=environments/production init \
  -backend-config=backend.hcl \
  -lockfile=readonly

terraform -chdir=environments/production fmt -check
terraform -chdir=environments/production validate
terraform -chdir=environments/production plan -out=tfplan
terraform -chdir=environments/production show tfplan
```

Sau bước review và phê duyệt, pipeline apply đúng plan artifact đã được tạo và kiểm tra. Plan artifact có thể chứa dữ liệu nhạy cảm hoặc chi tiết hạ tầng; cần giới hạn quyền tải, thời gian lưu và nơi lưu trữ. Nếu state hoặc điều kiện thay đổi khiến plan không còn hợp lệ, hãy tạo plan mới và review lại.

Không nên dùng cùng một backend key cho development và production. Mỗi môi trường cần state riêng hoặc cơ chế cô lập tương đương để giảm nguy cơ một lần chạy tác động nhầm sang môi trường khác. Cần kiểm tra môi trường đích trong log và trong nội dung plan trước khi apply.

## Các lỗi thường gặp trong lần khởi tạo đầu

- **Backend chưa tồn tại:** `terraform init` không tự tạo bucket hoặc storage backend. Hãy bootstrap backend trước.
- **Sai key hoặc workspace:** hai môi trường có thể vô tình dùng cùng vị trí state. Xác minh backend config và phạm vi state trước khi plan.
- **Nhầm credential backend với provider:** truy cập được state không có nghĩa có quyền tạo tài nguyên, và ngược lại. Kiểm tra hai danh tính riêng.
- **Không commit lock file:** provider có thể được chọn khác ở lần init sau. Commit lock file và dùng chế độ readonly trong CI triển khai thông thường.
- **Dùng `-upgrade` ở mọi lần chạy:** dependency có thể đổi ngoài ý muốn. Chỉ nâng cấp trong thay đổi được review.
- **Tham chiếu module từ nhánh thay đổi:** nội dung module có thể đổi mà không có thay đổi trong mã gọi. Ghim version hoặc commit.
- **Đưa bí mật vào backend config:** credential có thể bị lưu trong metadata hoặc plan. Dùng cơ chế danh tính và secret an toàn.
- **Bỏ qua lỗi TLS bằng cách tắt xác minh:** điều này làm suy yếu bảo vệ kết nối. Cài CA hợp lệ và sửa trust chain.
- **Chuyển backend bằng `-reconfigure` nhưng không migrate state:** công cụ có thể khởi tạo backend mới mà không chuyển state cũ. Chọn đúng quy trình migration và xác minh state.
- **Cùng lúc nhiều runner init/apply:** nhiều tiến trình có thể xung đột state hoặc backend. Dùng locking nếu hỗ trợ và điều phối pipeline.
- **Commit thư mục `.terraform`:** thư mục này chứa metadata và dependency đã tải, có thể khác giữa môi trường. Thông thường không commit `.terraform`; quản lý `.terraform.lock.hcl` trong Git.
- **Cho rằng init thành công nghĩa là triển khai đã sẵn sàng:** init không xác nhận mọi quyền runtime, quota, policy hoặc điều kiện tài nguyên. Cần validate, plan và kiểm tra kết nối API.

## Checklist trước lần plan/apply đầu tiên

Trước khi cho phép pipeline tạo thay đổi hạ tầng, hãy xác nhận:

- Đang chạy đúng root module và môi trường.
- Backend tồn tại, state path/key đúng và quyền truy cập đã được giới hạn.
- Locking, mã hóa, backup/versioning và logging được cấu hình theo khả năng backend.
- Credential backend và provider được cấp riêng hoặc có phạm vi quyền phù hợp.
- Phiên bản CLI, provider và module được kiểm soát; lock file đã được review.
- Module source có version hoặc commit bất biến.
- Runner truy cập được backend, registry, Git server và API qua DNS, route, proxy và TLS hợp lệ.
- `terraform init` hoàn tất mà không có thay đổi dependency ngoài dự kiến.
- Format, validate và policy checks đạt yêu cầu.
- Plan được review, đúng môi trường và không có hành động tạo/thay thế/xóa ngoài dự kiến.
- Có phương án xử lý khi apply dừng giữa chừng và cách phục hồi state.

## Kết luận

Khởi tạo nơi lưu state và các dependency là bước nền tảng trước lần chạy IaC đầu tiên. Backend phải sẵn sàng và được bảo vệ; provider, module và toolchain phải được khóa hoặc quản lý phiên bản; danh tính và quyền truy cập phải rõ ràng; runner cần kết nối an toàn tới các endpoint cần thiết.

Với Terraform, `terraform init` kết nối các thành phần này trong thư mục làm việc, nhưng không thay thế việc bootstrap backend, cấp quyền, kiểm tra mạng hoặc review kế hoạch thay đổi. Khi quy trình khởi tạo được chuẩn hóa và ghi nhận, các thành viên cùng pipeline có thể dùng chung cấu hình dependency và state một cách nhất quán, tạo nền tảng cho việc tái tạo môi trường và triển khai IaC an toàn.
