# Chuẩn bị checksum cho nhiều nền tảng thực thi

## Mục tiêu

Một nhóm có thể chạy cùng cấu hình Terraform trên nhiều môi trường: máy phát triển macOS Apple Silicon, laptop Windows, runner Linux x86-64 và runner Linux ARM64. Các nền tảng này không dùng cùng một gói provider nhị phân. Nếu lock file chỉ có checksum của nền tảng đã khởi tạo ban đầu, thành viên hoặc pipeline trên nền tảng khác có thể phải cập nhật `.terraform.lock.hcl` trong lúc chạy, hoặc không thể xác minh gói provider theo chế độ lock file chỉ đọc.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Quản lý phiên bản`, bài này hướng dẫn chuẩn bị checksum provider cho tất cả nền tảng thực thi mà nhóm hỗ trợ, để cùng một lock file có thể được dùng nhất quán trên máy phát triển và CI/CD.

Sau khi hoàn thành, bạn có thể:

- Giải thích checksum bảo vệ tính toàn vẹn của provider package như thế nào.
- Đọc các trường provider version, constraints và hashes trong `.terraform.lock.hcl`.
- Phân biệt tên nền tảng `OS_ARCH` và chọn đúng các nền tảng nhóm thực sự sử dụng.
- Dùng `terraform providers lock -platform` để thêm checksum cho nhiều nền tảng.
- Phân biệt việc thêm checksum đa nền tảng với việc nâng cấp provider version.
- Kiểm tra lock file trên runner thật bằng `terraform init -lockfile=readonly`.
- Xử lý tình huống provider không hỗ trợ nền tảng hoặc thiếu checksum.
- Quản lý lock file trong Git, registry/mirror và pipeline CI/CD.

## Vì sao cần checksum cho nhiều nền tảng?

Provider là plugin được Terraform tải về và thực thi để giao tiếp với API của nền tảng đích. Provider package thường được phân phối riêng theo hệ điều hành và kiến trúc CPU. Ví dụ, cùng một phiên bản AWS provider có thể có các gói dành cho Linux AMD64, Linux ARM64, macOS ARM64 và Windows AMD64.

Lock file `.terraform.lock.hcl` ghi nhận phiên bản provider đã chọn và danh sách checksum được Terraform tin cậy cho các gói tương ứng. Khi một máy chạy `terraform init`, Terraform chọn gói phù hợp với nền tảng hiện tại và xác minh gói đó với checksum trong lock file.

Nếu lock file chỉ chứa checksum cho `darwin_arm64`, một runner `linux_amd64` có thể cần bổ sung checksum khi khởi tạo. Khi nhiều máy cùng làm việc, điều này tạo ra các diff lock file khác nhau và khiến pipeline khó bảo đảm tính tái lập. Chuẩn bị checksum trước cho các nền tảng được hỗ trợ giúp lock file đã có đủ dữ liệu để mỗi runner xác minh package mà không cần tự ý thay đổi lock file.

Checksum giúp phát hiện package bị thay đổi so với package đã được tin cậy. Nó không chứng minh provider không có lỗ hổng, không thay thế việc xác minh nhà phát hành và cũng không bảo vệ nếu chính lock file bị thay đổi bởi một nguồn không đáng tin cậy.

## Lock file lưu những thông tin nào?

Terraform tạo `.terraform.lock.hcl` tại root module. Một block provider thường có cấu trúc tương tự:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.XX.Y"
  constraints = "~> 5.0"
  hashes = [
    "h1:...",
    "zh:...",
  ]
}
```

Các giá trị checksum trong ví dụ được rút gọn để minh họa; không tự tạo hoặc chép các dấu `...` vào lock file thật.

| Trường | Ý nghĩa |
|---|---|
| Provider address | Địa chỉ nguồn đầy đủ của provider, ví dụ `registry.terraform.io/hashicorp/aws` |
| `version` | Phiên bản provider Terraform đã chọn và khóa |
| `constraints` | Các ràng buộc phiên bản áp dụng cho provider trong cấu hình |
| `hashes` | Các checksum mà Terraform chấp nhận để xác minh provider package |

Hai tiền tố checksum thường gặp:

- `zh:` biểu diễn checksum SHA-256 của provider package dạng ZIP.
- `h1:` biểu diễn checksum nội dung package theo định dạng hash của Terraform.

Một lock entry có thể chứa nhiều checksum vì các nền tảng có package khác nhau. Các checksum này không phải mật khẩu hay credential; chúng là dữ liệu xác minh tính toàn vẹn của package.

Lock file ghi nhận lựa chọn provider cho root module. Các child module được gọi từ root module có thể bổ sung provider requirements; Terraform kết hợp những ràng buộc đó khi giải quyết provider dependency. Root module giữ lock file được dùng cho lần khởi tạo cấu hình đó.

## Tên nền tảng OS_ARCH

Tùy chọn `-platform` nhận giá trị theo dạng `OS_ARCH`, trong đó:

- `OS` là tên hệ điều hành theo quy ước nền tảng của Terraform.
- `ARCH` là kiến trúc CPU mà provider package được biên dịch cho.

Một số giá trị thường gặp:

| Nền tảng | Giá trị `-platform` |
|---|---|
| Linux x86-64 | `linux_amd64` |
| Linux ARM64 | `linux_arm64` |
| macOS Intel | `darwin_amd64` |
| macOS Apple Silicon | `darwin_arm64` |
| Windows x86-64 | `windows_amd64` |
| FreeBSD x86-64 | `freebsd_amd64` |

Chỉ thêm những nền tảng mà nhóm thực sự dùng hoặc cần hỗ trợ. Ví dụ, nếu developer sử dụng macOS Apple Silicon, pipeline chạy Linux AMD64 và một số job chạy Linux ARM64, lock file nên có checksum cho cả ba nền tảng.

Không nhầm kiến trúc CPU với phiên bản hệ điều hành. `linux_amd64` và `linux_arm64` là hai nền tảng khác nhau dù cùng chạy Linux; package provider cho một nền tảng không thể mặc định dùng cho nền tảng còn lại.

## Dùng terraform providers lock để chuẩn bị checksum

Lệnh `terraform providers lock` đọc provider requirements của cấu hình hiện tại và cập nhật lock file. Có thể lặp lại tùy chọn `-platform` để chỉ định nhiều nền tảng:

```shell
terraform providers lock -platform=linux_amd64 -platform=linux_arm64 -platform=darwin_arm64 -platform=windows_amd64
```

Chạy lệnh từ thư mục root module chứa cấu hình Terraform. Terraform xem xét các provider mà cấu hình cần, lựa chọn phiên bản phù hợp với constraint và bổ sung checksum cho những nền tảng được chỉ định vào `.terraform.lock.hcl`.

Nếu lock file đã có phiên bản provider còn thỏa các ràng buộc, lệnh thường giữ lựa chọn đó và bổ sung dữ liệu checksum cần thiết. Nếu chưa có lựa chọn được khóa, Terraform cần giải quyết phiên bản phù hợp theo constraint. Vì vậy, hãy review cả trường `version` lẫn `hashes` sau khi chạy lệnh.

Ví dụ nhóm chỉ hỗ trợ Linux AMD64 và macOS ARM64:

```shell
terraform providers lock -platform=linux_amd64 -platform=darwin_arm64
```

Không cần thêm mọi tổ hợp OS/architecture có thể tồn tại. Mỗi nền tảng bổ sung làm tăng số package cần xác minh và phạm vi hỗ trợ mà nhóm phải duy trì.

## Quy trình chuẩn bị lock file cho dự án mới

Một quy trình có thể thực hiện theo các bước sau:

### 1. Khai báo provider requirements

Trong root module, khai báo source address và version constraint cho các provider:

```hcl
terraform {
  required_version = ">= 1.6.0"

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
```

Mỗi module cần khai báo provider requirements mà chính module đó sử dụng. Root module là nơi Terraform giải quyết provider dependencies cho toàn bộ cấu hình được gọi và lưu lựa chọn provider trong lock file.

### 2. Khởi tạo dependency ban đầu

```shell
terraform init
```

Lệnh init tải provider/module cần thiết cho nền tảng hiện tại và tạo hoặc cập nhật `.terraform.lock.hcl`. Lock file ban đầu có thể mới chỉ chứa checksum được bổ sung trong lần khởi tạo trên máy đang chạy.

### 3. Bổ sung checksum cho các nền tảng mục tiêu

```shell
terraform providers lock -platform=linux_amd64 -platform=linux_arm64 -platform=darwin_arm64 -platform=windows_amd64
```

Lệnh cập nhật lock file để bao gồm checksum cho các nền tảng nhóm cần hỗ trợ. Nếu provider không phát hành package cho một nền tảng, lệnh có thể báo không tìm thấy package phù hợp; không thể tạo checksum hợp lệ cho một binary không tồn tại.

### 4. Review thay đổi lock file

```shell
git diff -- .terraform.lock.hcl
```

Kiểm tra:

- Provider address có đúng namespace và source không?
- Phiên bản provider có thay đổi ngoài dự kiến không?
- Constraint có bị nới hoặc siết ngoài chủ đích không?
- Checksum mới có tương ứng các nền tảng cần hỗ trợ không?
- Có provider nào biến mất hoặc xuất hiện bất ngờ không?

Không tự sửa hash bằng tay. Nếu có thay đổi phiên bản, xác định đó là kết quả của việc thêm checksum hay một đợt nâng cấp dependency riêng.

### 5. Commit lock file

Commit `.terraform.lock.hcl` cùng thay đổi cấu hình để developer và CI dùng cùng lựa chọn provider và cùng tập checksum. Không commit thư mục `.terraform/`, provider binaries đã tải hoặc state file chỉ vì chúng được tạo trong quá trình init.

## Bổ sung checksum khác với nâng cấp provider

Hai thao tác này có mục tiêu khác nhau:

| Thao tác | Mục đích | Tác động mong đợi |
|---|---|---|
| `terraform providers lock -platform=...` | Thêm checksum cho các nền tảng được chỉ định | Mở rộng tập checksum trong lock file; thường giữ phiên bản đã khóa nếu còn thỏa constraint |
| `terraform init -upgrade` | Tìm phiên bản provider/module mới hơn trong phạm vi constraint | Có thể thay đổi phiên bản provider đã chọn và lock file |

Nếu muốn nâng cấp provider, thực hiện có chủ đích:

```shell
terraform init -upgrade
terraform providers lock -platform=linux_amd64 -platform=linux_arm64 -platform=darwin_arm64 -platform=windows_amd64
```

Sau đó review phiên bản được chọn, changelog của provider, checksum cho các nền tảng và plan của môi trường kiểm thử. Không dùng `-upgrade` trong mọi pipeline chỉ để bổ sung checksum; điều đó có thể làm dependency thay đổi ngoài ý muốn.

## Xác minh trên runner bằng lock file chỉ đọc

Sau khi chuẩn bị checksum đa nền tảng, kiểm tra lock file trên từng nền tảng mà nhóm hỗ trợ. Trên mỗi runner, chạy:

```shell
terraform init -lockfile=readonly
terraform validate
```

`-lockfile=readonly` yêu cầu init sử dụng lock file hiện có và không tự cập nhật file đó. Nếu checksum của package dành cho nền tảng runner chưa có hoặc package không khớp checksum được khóa, init sẽ thất bại thay vì âm thầm sửa lock file.

Một job matrix CI có thể chạy trên các runner Linux AMD64, Linux ARM64, macOS ARM64 và Windows AMD64. Mỗi job khởi tạo trên nền tảng thật của nó để xác minh provider package tương ứng có thể tải và kiểm tra bằng lock file.

Tùy chọn `-platform` của `terraform providers lock` chuẩn bị metadata checksum trong lock file; nó không biến một runner AMD64 thành ARM64 và cũng không thay thế việc kiểm thử init trên môi trường đích. Hãy dùng runner hoặc môi trường thực thi phù hợp để xác minh package.

## Registry, chữ ký và provider mirror

Terraform có thể lấy provider package và thông tin checksum từ provider registry hoặc mirror được cấu hình. Khi provider origin công bố checksum và chữ ký nhà phát hành, Terraform có thể xác minh chữ ký để tăng độ tin cậy vào nguồn checksum. Kết quả của `terraform providers lock` có thể hiển thị thông tin về nhà phát hành và trạng thái xác minh chữ ký.

Hãy review thông tin nhà phát hành theo chính sách tổ chức. Với provider chính thức, xác minh namespace và publisher đúng như dự kiến. Với provider nội bộ, cần có quy trình phát hành, ký và phân phối package đáng tin cậy.

Trong môi trường dùng filesystem/network mirror:

- Mirror phải lấy package từ nguồn đã được phê duyệt và giữ nguyên nội dung package.
- Quy trình tạo lock file cần truy cập được checksum đáng tin cậy của provider origin hoặc nguồn mirror đã được xác thực.
- Không chấp nhận checksum chỉ vì package được đặt trong một thư mục nội bộ.
- Nếu tổ chức vận hành private provider registry, duy trì quy trình ký, công bố checksum và phân phối phiên bản cho từng nền tảng.
- Khi runner không có internet, chuẩn bị lock file và mirror package từ môi trường kết nối đáng tin cậy trước khi triển khai.

Checksum chỉ xác nhận package khớp với hash đã tin cậy. Nếu người tạo lock file lấy hash từ package bị thay thế hoặc registry không đáng tin, lock file có thể khóa nhầm package. Vì vậy, xác minh nguồn phát hành và review lock file là một phần của chuỗi cung ứng phần mềm.

## Xử lý provider không hỗ trợ nền tảng

Không phải provider nào cũng phát hành package cho mọi OS/architecture. Khi `terraform providers lock -platform` báo không có package cho nền tảng được yêu cầu:

1. Xác minh chính xác giá trị `OS_ARCH` đã nhập.
2. Kiểm tra provider source address và phiên bản đang khóa.
3. Kiểm tra danh sách platform mà provider publisher hỗ trợ.
4. Xác định runner đó có thực sự cần được hỗ trợ không.
5. Nếu cần nền tảng đó, chọn provider version có package phù hợp hoặc trao đổi với publisher/provider maintainer.
6. Không sao chép checksum từ nền tảng khác hoặc tự tạo hash giả để vượt qua init.

Nếu provider nội bộ được build riêng, quy trình phát hành phải tạo package cho từng nền tảng mục tiêu, công bố checksum đáng tin cậy và bảo đảm mirror/registry cung cấp đúng package tương ứng.

## Lock file chỉ khóa provider, không khóa module source

`.terraform.lock.hcl` quản lý lựa chọn và checksum của provider dependencies. Nó không khóa nội dung của child module theo cùng cơ chế.

Với module Registry, khai báo version constraint trong module block:

```hcl
module "network" {
  source  = "example/network/aws"
  version = "~> 2.4"
}
```

Với module Git, dùng tag hoặc commit ref ổn định:

```hcl
module "network" {
  source = "git::https://example.com/platform/terraform-network.git?ref=v2.4.1"
}
```

Để tái lập toàn bộ cấu hình, cần quản lý riêng version/ref của module source, provider constraints, provider lock file và phiên bản Terraform CLI. Bổ sung checksum đa nền tảng không thay thế việc pin module version.

## Tổ chức lock file trong repository

Một repository có thể chứa nhiều root module độc lập. Mỗi root module cần lock file phù hợp với provider requirements và các nền tảng thực thi của chính nó.

Ví dụ:

```text
infrastructure/
├── network/
│   ├── main.tf
│   └── .terraform.lock.hcl
├── database/
│   ├── main.tf
│   └── .terraform.lock.hcl
└── application/
    ├── main.tf
    └── .terraform.lock.hcl
```

Chạy `terraform providers lock` trong từng root module. Không dùng một lock file duy nhất cho nhiều root module độc lập nếu chúng có provider requirements hoặc version constraints khác nhau.

Các child module được dùng như thành phần tái sử dụng thường không cần commit lock file riêng để áp đặt provider selection cho root module gọi chúng. Root module là nơi giải quyết và khóa provider dependencies cho lần triển khai.

## Tích hợp vào CI/CD

Một pipeline có thể chia thành hai loại job:

**Job cập nhật dependency:** chạy khi pull request thay đổi provider requirements hoặc chủ động nâng cấp provider. Job này tạo/cập nhật lock file cho toàn bộ platform mục tiêu, review diff và yêu cầu approval.

**Job kiểm tra và triển khai:** sử dụng lock file đã commit, không tự nâng cấp dependency. Ví dụ:

```shell
terraform init -input=false -lockfile=readonly
terraform validate
terraform plan -input=false -out=tfplan
```

Job triển khai dùng saved plan đã được review theo quy trình riêng. Việc init ở chế độ readonly giúp pipeline phát hiện lock file chưa chuẩn bị đủ checksum cho runner hiện tại thay vì tạo một diff không được review.

Một checklist CI nên xác nhận:

- Phiên bản Terraform CLI nằm trong `required_version`.
- Runner OS/architecture thuộc danh sách hỗ trợ.
- Provider source và phiên bản có trong lock file.
- Checksum phù hợp với platform của runner.
- Job thường ngày dùng `-lockfile=readonly` và không tự chạy `-upgrade`.
- Job nâng cấp dependency có review diff và kiểm thử plan.
- Lock file được commit cùng thay đổi provider requirements.
- Registry/mirror và chữ ký publisher tuân theo chính sách supply chain.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `terraform init` yêu cầu cập nhật lock file trên máy khác | Lock file chưa có checksum cho OS/architecture hiện tại | Chạy `terraform providers lock` với platform đó và commit thay đổi |
| Init readonly thất bại do thiếu checksum | Nền tảng runner chưa được chuẩn bị trong lock file | Bổ sung `-platform=OS_ARCH` trong job dependency update rồi review |
| Không tìm thấy provider package cho platform | Publisher không phát hành binary cho OS/architecture hoặc version đó | Kiểm tra platform hỗ trợ, chọn version/provider phù hợp hoặc đổi runner |
| Lock file thay đổi phiên bản ngoài ý muốn | Chạy `terraform init -upgrade` hoặc constraint thay đổi | Review version/constraint; tách nâng cấp khỏi việc thêm checksum |
| Hash không khớp | Package bị thay đổi, mirror không đồng nhất hoặc nguồn package khác | Dừng triển khai, xác minh publisher/registry/mirror và lock file; không bỏ qua xác minh |
| Máy local và CI dùng provider khác nhau | Lock file không được commit hoặc pipeline không dùng lock file | Commit lock file và dùng `terraform init -lockfile=readonly` |
| Đã thêm platform nhưng CI vẫn thất bại | Sai `OS_ARCH`, runner khác kiến trúc hoặc provider không có binary tương ứng | Kiểm tra nền tảng runner thực tế và package availability |
| Tưởng lock file khóa cả module | Nhầm provider dependency lock với module source version | Pin module Registry version hoặc Git ref riêng |

Khi gặp lỗi checksum, không xóa `.terraform.lock.hcl` như cách khắc phục đầu tiên. Xóa lock file có thể khiến Terraform chọn phiên bản provider khác và làm mất dấu vết lựa chọn đã review. Hãy xác định platform, package source và checksum đang thiếu hoặc không khớp trước khi thay đổi lock file.

## Bài tự kiểm tra

1. Vì sao một provider version có thể cần nhiều checksum trong cùng lock file?
2. `linux_amd64` khác `linux_arm64` như thế nào?
3. `terraform providers lock -platform=...` cập nhật thông tin nào trong `.terraform.lock.hcl`?
4. Bổ sung checksum đa nền tảng có đồng nghĩa nâng cấp provider không?
5. Vì sao CI nên dùng `terraform init -lockfile=readonly` sau khi lock file đã được chuẩn bị?
6. Nếu provider không phát hành package cho một nền tảng, có thể lấy checksum từ nền tảng khác để thay thế không?
7. Lock file có khóa phiên bản child module không? Cần quản lý module version bằng cách nào?
8. Vì sao checksum cần được kết hợp với xác minh publisher và nguồn registry/mirror đáng tin cậy?

Bạn hoàn thành bài khi có thể xác định platform của từng runner, tạo lock file chứa checksum cho tất cả nền tảng được hỗ trợ, review thay đổi và xác minh rằng từng runner cài provider thành công mà không cần sửa lock file.

Trong module Terraform, `.terraform.lock.hcl` là một phần của quy trình kiểm soát dependency. Hãy chuẩn bị checksum đa nền tảng một lần trong thay đổi được review, commit lock file, rồi để các runner sử dụng chế độ readonly. Cách làm này giúp cùng một cấu hình dùng đúng provider package trên nhiều hệ điều hành và kiến trúc, đồng thời giữ thay đổi dependency trong một quy trình có thể truy vết.
