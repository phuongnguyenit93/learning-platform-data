# Đồng bộ phiên bản Terraform, provider và tệp lock giữa thành viên

Khi nhiều người cùng phát triển một repository Terraform, họ cần chạy các phiên bản công cụ và dependency tương thích. Nếu máy cá nhân dùng một phiên bản Terraform CLI, CI dùng phiên bản khác, hoặc mỗi người tự chọn provider mới nhất, cùng một cấu hình có thể tạo ra kết quả format, validate và plan khác nhau.

Terraform có nhiều lớp phiên bản cần quản lý riêng: phiên bản Terraform CLI, phiên bản provider và phiên bản module được gọi. `.terraform.lock.hcl` giúp đồng bộ lựa chọn provider, nhưng không khóa phiên bản Terraform CLI và cũng không khóa phiên bản module. Muốn kết quả có thể tái lập, nhóm cần quy ước rõ cho cả ba lớp, lưu lock file trong Git và dùng cùng quy trình init trên máy phát triển lẫn CI.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt phiên bản Terraform CLI, provider và module.
- Dùng `required_version` và công cụ quản lý phiên bản để đồng bộ Terraform CLI.
- Khai báo `required_providers` và hiểu ý nghĩa version constraint.
- Giải thích `.terraform.lock.hcl` lưu thông tin gì và không lưu thông tin gì.
- Dùng `terraform init` để cài dependency theo lock file hiện tại.
- Dùng `terraform init -upgrade` trong một thay đổi nâng cấp có kiểm soát.
- Dùng `-lockfile=readonly` trong CI để ngăn thay đổi lock file ngoài dự kiến.
- Chuẩn bị checksum cho nhiều nền tảng bằng `terraform providers lock`.
- Xử lý lock file conflict và thay đổi dependency trong pull request.
- Đồng bộ quy trình trên máy phát triển, CI và môi trường triển khai.

## 2. Ba lớp phiên bản cần đồng bộ

### 2.1. Terraform CLI

Terraform CLI là chương trình thực thi các lệnh `init`, `fmt`, `validate`, `plan`, `apply` và quản lý state. Phiên bản CLI ảnh hưởng đến cú pháp được hỗ trợ, hành vi lập kế hoạch, formatter và cách Terraform tương tác với provider.

Root module có thể khai báo ràng buộc CLI trong khối `terraform`:

```hcl
terraform {
  required_version = ">= 1.8.0, < 2.0.0"
}
```

`required_version` kiểm tra phiên bản CLI đang chạy có thỏa constraint hay không. Nó không tự cài đặt hoặc tự chuyển đổi phiên bản Terraform. Thành viên và CI vẫn cần cài đúng phiên bản theo quy ước của repository.

### 2.2. Provider

Provider là plugin giao tiếp với nền tảng như AWS, Azure, Google Cloud hoặc hệ thống SaaS. Phiên bản provider quyết định schema resource/data source, cách đọc dữ liệu, lập kế hoạch và gọi API.

Khai báo provider dependency trong `required_providers`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Constraint trên cho phép các phiên bản tương thích trong nhánh 5.x theo quy tắc pessimistic constraint. Provider được chọn thực tế sẽ được ghi trong `.terraform.lock.hcl` của root module.

### 2.3. Module

Module đóng gói cấu hình Terraform để dùng lại. Module từ registry có thể khai báo version constraint trong `module` block; module Git thường được chọn bằng tag hoặc commit reference.

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "application"
  cidr = "10.40.0.0/16"
}
```

Phiên bản module không được khóa trong `.terraform.lock.hcl`. Muốn đồng bộ module, nhóm phải khai báo version rõ ràng cho registry module hoặc ref ổn định cho Git source.

### 2.4. Bảng phân biệt

| Thành phần | Cách kiểm soát | Nơi ghi nhận lựa chọn |
|---|---|---|
| Terraform CLI | `required_version` và tool/version manager hoặc CI image | File cấu hình công cụ của nhóm, workflow CI hoặc image tag/digest |
| Provider | `required_providers` version constraint | `.terraform.lock.hcl` của root module |
| Registry module | `version` trong `module` block | `module` block trong HCL |
| Git module | Tag hoặc commit trong `source` reference | `module` block trong HCL |

Không dùng một cơ chế để thay thế tất cả. Lock file provider không đảm bảo mọi thành viên dùng cùng Terraform CLI hoặc cùng module revision.

## 3. Đồng bộ phiên bản Terraform CLI

### 3.1. Constraint không phải công cụ cài đặt

Ví dụ:

```hcl
terraform {
  required_version = "~> 1.9.0"
}
```

Constraint này cho phép một phạm vi phiên bản Terraform 1.9 phù hợp với quy tắc `~>`. Nếu thành viên chạy CLI ngoài phạm vi, Terraform báo lỗi và yêu cầu dùng phiên bản tương thích.

Nhóm nên thống nhất:

- Phiên bản tối thiểu được hỗ trợ.
- Phiên bản cụ thể dùng trong CI.
- Cách thành viên cài và chuyển đổi phiên bản ở máy cá nhân.
- Quy trình nâng cấp CLI và kiểm tra lại formatter, validate, plan.

### 3.2. Dùng version manager hoặc file cấu hình công cụ

Có thể chọn một công cụ quản lý phiên bản như `tfenv`, `asdf` hoặc `mise`, tùy chuẩn của nhóm. Ví dụ với một repository sử dụng `tfenv`, file `.terraform-version` có thể ghi phiên bản CLI mong muốn:

```text
1.9.8
```

Các công cụ khác có thể dùng file như `.tool-versions` hoặc `mise.toml`. Đây là quy ước của tool manager, không phải file mà Terraform CLI tự đọc. Ghi rõ công cụ được hỗ trợ trong README và cung cấp hướng dẫn cài đặt tương ứng.

### 3.3. Khai báo phiên bản trong CI

CI nên cài đúng phiên bản đã thống nhất, thay vì luôn dùng `latest`. Ví dụ GitHub Actions:

```yaml
- name: Setup Terraform
  uses: hashicorp/setup-terraform@v3
  with:
    terraform_version: 1.9.8
```

Phiên bản `1.9.8` chỉ là ví dụ. Trong repository thật, chọn bản đã được kiểm thử, đồng bộ với file version manager và `required_version`. Với yêu cầu chuỗi cung ứng phần mềm nghiêm ngặt, ghim cả action theo commit SHA hoặc dùng runner/container image đã kiểm soát.

### 3.4. Xác minh phiên bản đang chạy

```bash
terraform version
```

Lệnh hiển thị phiên bản Terraform CLI và thông tin nền tảng. Chạy lệnh này ở máy phát triển và CI khi điều tra lỗi chỉ xuất hiện ở một môi trường.

Không dựa vào thông tin phiên bản trong README nếu workflow thực tế cài một bản khác. CI log cần thể hiện rõ phiên bản đã cài để reviewer có thể đối chiếu.

## 4. Khai báo provider version constraints

### 4.1. `required_providers`

Provider dependency được khai báo trong khối `terraform`, thường ở `versions.tf` hoặc file tương đương:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.20.0, < 6.0.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}
```

`source` xác định địa chỉ provider trong registry. `version` xác định các phiên bản được phép chọn. Terraform tổng hợp constraint từ root module và các module con; nếu không có phiên bản nào đáp ứng toàn bộ constraint, `init` sẽ báo lỗi không giải được dependency.

### 4.2. Hiểu các toán tử constraint

| Constraint | Ý nghĩa khái quát |
|---|---|
| `= 5.20.0` | Chỉ chấp nhận đúng phiên bản 5.20.0 |
| `>= 5.20.0` | Chấp nhận 5.20.0 trở lên |
| `> 5.20.0` | Chấp nhận phiên bản lớn hơn 5.20.0 |
| `< 6.0.0` | Chỉ chấp nhận phiên bản thấp hơn 6.0.0 |
| `~> 5.0` | Chấp nhận các bản tương thích trong nhánh 5.x |
| `~> 5.20.0` | Chấp nhận các bản từ 5.20.0 nhưng thấp hơn 5.21.0 |

Constraint quá rộng có thể cho phép phiên bản mới với hành vi khác. Constraint quá chặt có thể khiến module khó cập nhật bản vá. Chọn phạm vi dựa trên compatibility, chính sách cập nhật và khả năng kiểm thử của nhóm.

### 4.3. Constraint và lock file phối hợp

Constraint mô tả tập phiên bản được phép. Lock file ghi phiên bản provider cụ thể đã được chọn trong tập đó cùng thông tin checksum.

Ví dụ: constraint `~> 5.0` cho phép nhiều bản provider 5.x; lock file có thể khóa lựa chọn hiện tại ở `5.31.0`. Khi thành viên khác chạy `terraform init` với lock file đã commit, Terraform sẽ dùng phiên bản đã khóa nếu nó vẫn thỏa constraint.

Nếu constraint thay đổi và phiên bản đã khóa không còn thỏa mãn, Terraform cần giải lại dependency và cập nhật lock file theo quy trình init. Không chỉnh sửa version trong lock file bằng tay để ép dependency.

## 5. Hiểu `.terraform.lock.hcl`

### 5.1. Lock file lưu thông tin gì?

Ví dụ rút gọn:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.31.0"
  constraints = ">= 5.20.0, < 6.0.0"
  hashes = [
    "h1:example-checksum-value",
    "zh:example-package-checksum-value",
  ]
}
```

Đây là ví dụ minh họa cấu trúc; checksum thực tế do Terraform tạo và xác minh. Lock file ghi provider source, phiên bản đã chọn, constraint áp dụng tại thời điểm chọn và các hash dùng để xác minh package.

Khi `terraform init` cài provider, Terraform kiểm tra package tải về với checksum được khóa. Điều này giúp phát hiện package không khớp với dependency đã được nhóm chấp thuận.

### 5.2. Lock file không lưu những gì?

`.terraform.lock.hcl` không phải bản sao của toàn bộ môi trường. Nó không khóa:

- Phiên bản Terraform CLI.
- Phiên bản module registry hoặc Git source.
- Input variables, tfvars hoặc giá trị môi trường.
- State, backend configuration hoặc workspace.
- Credentials và quyền truy cập cloud.
- Phiên bản của hệ điều hành hoặc công cụ CI.

Nhóm phải kiểm soát các yếu tố này bằng quy ước và công cụ riêng.

### 5.3. Lock file thuộc root module

Lock file được tạo và sử dụng trong root module. Nếu repository có nhiều root module độc lập, mỗi thư mục có thể có `.terraform.lock.hcl` riêng vì provider dependency và lựa chọn version có thể khác nhau.

Child module được gọi từ root module không dùng lock file riêng để quyết định provider selection cho lần init của root. Root module quản lý lựa chọn provider được dùng trong cấu hình triển khai.

### 5.4. Có nên commit lock file?

Với root module được triển khai, thông thường nên commit `.terraform.lock.hcl`. Điều này giúp thành viên, CI và môi trường triển khai cùng dùng lựa chọn provider đã được review.

Khi thêm provider mới hoặc nâng provider, lock file thay đổi là một phần của pull request. Reviewer cần kiểm tra cả version mới, checksum và plan phát sinh.

## 6. Khởi tạo theo lock file hiện tại

### 6.1. `terraform init` mặc định

Trong root module đã có lock file:

```bash
terraform init
```

Terraform tải provider và module cần thiết. Với provider đã có lựa chọn trong lock file và còn đáp ứng constraint, Terraform sử dụng phiên bản đã khóa thay vì tự chọn phiên bản mới hơn.

Nếu có provider mới chưa được khóa, Terraform chọn phiên bản đáp ứng constraint và cập nhật lock file. Vì vậy, lần đầu thêm provider có thể tạo diff `.terraform.lock.hcl` cần được review và commit.

### 6.2. Dùng `-lockfile=readonly`

Trong CI hoặc môi trường chỉ được phép cài đúng dependency đã commit, có thể dùng:

```bash
terraform init -lockfile=readonly
```

Tùy chọn này yêu cầu Terraform không ghi thay đổi vào dependency lock file. Nếu cần bổ sung hoặc thay đổi lựa chọn provider nhưng lock file không cho phép cập nhật, init sẽ thất bại thay vì tự sửa file.

Đây là cách hữu ích để phát hiện pull request quên commit lock file sau khi thêm provider hoặc đổi constraint. Không dùng `-lockfile=readonly` cho bước nâng cấp dependency có chủ đích.

### 6.3. Init khi không dùng remote backend

Đối với job chỉ kiểm tra cấu hình, có thể khởi tạo provider/module mà không cấu hình backend từ xa:

```bash
terraform init -backend=false -lockfile=readonly
```

Lệnh vẫn cần tải dependency. Nó không kiểm tra plan với state production và không thay thế init bình thường trong pipeline triển khai.

## 7. Nâng cấp provider có kiểm soát

### 7.1. Khi nào cần `terraform init -upgrade`?

`terraform init -upgrade` yêu cầu Terraform bỏ qua lựa chọn provider/module hiện có trong lock/cache ở phạm vi nâng cấp và chọn phiên bản mới nhất phù hợp với constraint hiện tại. Lock file có thể được cập nhật.

```bash
terraform init -upgrade
```

Không chạy lệnh này tự động trong mọi lần CI. Nếu mỗi pipeline tự nâng dependency, hai lần chạy cùng một commit ở hai thời điểm có thể dùng phiên bản provider khác nhau trong giới hạn constraint.

### 7.2. Quy trình nâng provider

1. Tạo branch riêng cho thay đổi dependency.
2. Xác nhận constraint trong `required_providers` và `required_version`.
3. Đọc release notes, breaking changes và migration guide của provider.
4. Chạy `terraform init -upgrade` trong từng root module liên quan.
5. Review diff `.terraform.lock.hcl` và xác nhận version/checksum thay đổi có chủ đích.
6. Chạy `terraform fmt -check`, `terraform validate` và các kiểm tra module.
7. Tạo plan trong môi trường phù hợp và đọc mọi update/replacement/destroy.
8. Cập nhật tài liệu, ví dụ và ghi chú nâng cấp nếu hành vi thay đổi.
9. Commit lock file cùng thay đổi constraint và mã HCL liên quan.

### 7.3. Nâng một provider hay nhiều provider?

`terraform init -upgrade` có thể cập nhật nhiều provider trong phạm vi constraint của root module, đồng thời cập nhật module source theo các quy tắc nâng cấp. Nếu muốn thay đổi nhỏ và dễ review, cân nhắc điều chỉnh constraint hoặc chia đợt nâng cấp theo dependency, nhưng vẫn cần xác minh toàn bộ dependency graph.

Không sửa lock file bằng tay để chỉ thay một version mà không chạy init và kiểm tra package. Terraform cần xác minh checksum và tính tương thích với các constraint đang có.

### 7.4. Hạ cấp provider

Nếu phiên bản mới gây lỗi, nhóm có thể quay lại một phiên bản provider trước đó bằng cách điều chỉnh constraint phù hợp và chạy init để chọn lại phiên bản. Sau đó review lock file và plan.

Không chỉ revert lock file mà bỏ qua constraint hoặc thay đổi HCL đi kèm. Provider mới có thể đã yêu cầu schema hoặc cú pháp mới; cần xác nhận cấu hình vẫn tương thích với provider được chọn.

## 8. Đồng bộ checksum giữa các nền tảng

### 8.1. Vì sao cần nhiều platform hashes?

Provider package được phân phối theo hệ điều hành và kiến trúc CPU, ví dụ Linux AMD64, Windows AMD64 hoặc macOS ARM64. Một lock file được tạo trên máy này có thể chưa có đủ checksum cho nền tảng mà CI hoặc đồng nghiệp khác sử dụng.

Khi một người init trên nền tảng chưa có hash, Terraform có thể cần cập nhật lock file hoặc không thể xác minh package trong một số nguồn phân phối. Điều này dễ tạo ra diff lock file chỉ xuất hiện trên máy của một thành viên.

### 8.2. Tạo checksum cho các nền tảng mục tiêu

Dùng `terraform providers lock` để lấy và ghi checksum cho các platform cần hỗ trợ:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=windows_amd64 \
  -platform=darwin_arm64
```

Ví dụ trên chuẩn bị checksum cho Linux AMD64, Windows AMD64 và macOS ARM64. Chọn danh sách dựa trên máy phát triển và runner CI thực tế của nhóm.

Lệnh cập nhật `.terraform.lock.hcl`; hãy review và commit thay đổi. Nó không cài Terraform CLI cho các platform và không khóa module version.

### 8.3. Nền tảng và nguồn provider

Checksum có thể được xác minh theo metadata do registry cung cấp hoặc theo nguồn mirror được cấu hình. Với provider riêng hoặc mirror nội bộ, cần bảo đảm quy trình phân phối package có nguồn gốc và checksum đáng tin cậy.

Không tự điền hash giả hoặc sao chép hash từ một package không xác minh. Nếu provider không cung cấp checksum phù hợp cho platform mục tiêu, làm theo quy trình ký/xác minh và mirror của tổ chức.

## 9. Đồng bộ module versions

### 9.1. Registry module

Khi gọi module từ registry, khai báo `version` để xác định phạm vi phiên bản:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.8.0"
}
```

Terraform chọn phiên bản module đáp ứng constraint khi init. Phiên bản module không được ghi vào `.terraform.lock.hcl`, nên source code phải thể hiện rõ constraint mong muốn.

### 9.2. Git module

Với Git source, dùng ref ổn định:

```hcl
module "network" {
  source = "git::https://example.com/platform/terraform-network.git?ref=v2.4.1"
}
```

Có thể dùng tag bất biến theo chính sách repository hoặc commit SHA. Tránh dùng nhánh như `main` cho triển khai production nếu nhánh có thể thay đổi mà không tạo một revision rõ ràng.

### 9.3. Nâng module

Khi nâng module, review changelog, input/output contract, moved blocks, provider constraints và ví dụ. Sau khi đổi version/ref, chạy init để tải module mới rồi validate và plan.

Không giả định provider lock file sẽ cố định module. Module source/version phải được review trực tiếp trong HCL.

## 10. Xử lý lock file conflict trong Git

### 10.1. Vì sao có conflict?

Conflict có thể xảy ra khi hai branch cùng thêm provider, nâng cùng provider lên hai phiên bản khác nhau hoặc thay đổi constraint không tương thích. Vì lock file được sinh tự động, việc chọn tùy tiện một phía có thể làm mất dependency selection của branch còn lại.

### 10.2. Quy trình giải quyết

1. Xác định các thay đổi HCL trong cả hai branch: provider source, version constraints và module dependencies.
2. Thống nhất constraint cuối cùng và phiên bản provider cần hỗ trợ.
3. Không giữ marker conflict hoặc tự ghép các checksum theo phỏng đoán.
4. Trong root module đã resolve conflict, chạy `terraform init -upgrade` để Terraform tính lại lựa chọn provider theo constraint đã thống nhất.
5. Nếu cần platform hashes, chạy `terraform providers lock` cho toàn bộ platform mục tiêu.
6. Review lock file mới và xác nhận chỉ chứa các provider cần thiết.
7. Chạy init readonly, validate và plan sau khi lock file đã được commit.

Nếu mục tiêu là giữ nguyên các version đã khóa thay vì nâng dependency, giải quyết source conflict theo lựa chọn đã review rồi chạy init bình thường để xác minh. Không tự ý nâng tất cả provider chỉ để làm hết conflict.

### 10.3. Không commit file lock còn marker conflict

Các marker như `<<<<<<<`, `=======`, `>>>>>>>` làm file HCL không hợp lệ. Trước khi commit, xác nhận lock file parse được thông qua `terraform init` và không còn marker conflict.

## 11. Plugin cache và thư mục làm việc

### 11.1. Provider plugin cache

Terraform có thể dùng plugin cache để tránh tải lại provider package trên cùng máy hoặc runner. Ví dụ, cấu hình biến môi trường `TF_PLUGIN_CACHE_DIR` tới một thư mục cache.

```bash
# Ví dụ trên môi trường Unix
export TF_PLUGIN_CACHE_DIR="$HOME/.terraform.d/plugin-cache"
```

Cache chỉ giúp tái sử dụng package đã tải. Nó không thay thế `required_providers`, `.terraform.lock.hcl` hoặc checksum verification. Hai máy có cache khác nhau vẫn cần cùng constraint và lock file để chọn cùng provider version.

### 11.2. Không commit `.terraform/`

Thư mục `.terraform/` chứa dữ liệu làm việc như provider đã cài, module đã tải và metadata backend. Đây là dữ liệu cục bộ, không nên commit vào Git.

Không nhầm `.terraform/` với `.terraform.lock.hcl`: thư mục làm việc thường được ignore, còn lock file thường được version control.

### 11.3. Cache không phải nguồn chân lý

Nếu cache bị lỗi hoặc chứa package không mong muốn, có thể xóa cache theo hướng dẫn của công cụ và chạy init lại. Không xóa lock file chỉ để sửa lỗi cache; trước hết xác định lỗi nằm ở package, checksum, registry, quyền truy cập hay constraint.

## 12. Quy trình đồng bộ giữa thành viên

Một quy trình làm việc thống nhất có thể gồm:

1. Clone repository và cài phiên bản Terraform CLI được ghi trong tài liệu/tool version file.
2. Xác nhận `terraform version` phù hợp với `required_version`.
3. Chạy `terraform init` để cài provider/module theo lock file đã commit.
4. Không chạy `-upgrade` trừ khi đang thực hiện thay đổi nâng dependency.
5. Chạy fmt và validate trước khi commit.
6. Nếu thêm provider hoặc đổi constraint, review lock file được cập nhật.
7. Mở pull request gồm HCL, lock file và ghi chú version changes.
8. CI cài cùng Terraform CLI và chạy `terraform init -lockfile=readonly` cho kiểm tra thông thường.
9. Job CI kiểm tra các root module độc lập bằng lock file tương ứng.
10. Khi nâng cấp, tạo plan và review tác động provider trước khi merge.

## 13. Ví dụ pipeline CI

Ví dụ GitHub Actions cho một root module:

```yaml
name: Terraform validation

on:
  pull_request:
  push:
    branches: [main]

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.9.8

      - name: Show Terraform version
        run: terraform version

      - name: Check formatting
        run: terraform fmt -check -diff -recursive

      - name: Initialize with committed lock file
        run: terraform init -backend=false -lockfile=readonly

      - name: Validate
        run: terraform validate
```

Phiên bản action và Terraform trong ví dụ cần được thay theo chính sách của repository. Với nhiều root module, thêm job hoặc ma trận để init/validate từng thư mục. Mỗi root module có lock file riêng và cần được kiểm tra trong đúng working directory.

### 13.1. CI cho pull request nâng cấp provider

Pull request nâng cấp có thể có một bước riêng chạy `terraform init -upgrade` trong môi trường nâng cấp, sau đó lưu diff lock file để review. Khi lock file đã được cập nhật và commit, pipeline kiểm tra thông thường chuyển lại `-lockfile=readonly`.

Không để job validate thông thường vừa kiểm tra vừa tự nâng provider, vì như vậy CI có thể thay đổi dependency ngoài commit đang được review.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Nghĩ lock file khóa cả Terraform CLI | Máy cá nhân và CI vẫn có thể chạy CLI khác nhau | Dùng `required_version` và pin CLI trong tool manager/CI |
| Không commit `.terraform.lock.hcl` | Thành viên có thể chọn provider version khác | Commit lock file của từng root module |
| Ignore lock file | Mỗi lần init có thể giải dependency khác | Bỏ pattern ignore lock file và thêm file vào Git |
| Chạy `init -upgrade` trong mọi CI | Dependency thay đổi theo thời điểm chạy | Chỉ nâng cấp trong PR riêng |
| Sửa lock file thủ công | Version/hash có thể không khớp package | Dùng Terraform init và providers lock để sinh lại |
| Dùng constraint quá rộng | Provider mới có thể thay đổi hành vi | Chọn constraint theo compatibility và release policy |
| Dùng module Git branch mutable | Cùng commit HCL có thể tải module source khác nhau | Pin tag hoặc commit ổn định |
| Chỉ có hash cho máy cá nhân | CI platform có thể thiếu checksum | Dùng `terraform providers lock -platform` cho platform mục tiêu |
| Nhầm plugin cache với lock file | Cache khác nhau gây hiểu nhầm dependency | Dùng lock file làm nguồn chọn version; cache chỉ tối ưu tải |
| Dùng CLI khác phiên bản giữa môi trường | Formatter, validate hoặc plan có thể khác | Đồng bộ CLI local và CI |
| Dùng `-lockfile=readonly` trong bước nâng cấp | Init không thể cập nhật lựa chọn mới | Dùng chế độ ghi trong PR upgrade; readonly cho kiểm tra thường lệ |

## 15. Quy trình nâng cấp phiên bản tổng thể

Khi cần nâng Terraform CLI hoặc provider, thực hiện theo thứ tự:

1. Xác định thành phần cần nâng: CLI, provider hay module.
2. Đọc release notes và kiểm tra yêu cầu tương thích.
3. Cập nhật tool version, `required_version`, provider constraint hoặc module version/ref tương ứng.
4. Tạo branch riêng và ghi rõ phạm vi nâng cấp.
5. Cài CLI mục tiêu; xác nhận bằng `terraform version`.
6. Chạy init phù hợp: bình thường để giữ lock hiện tại, hoặc `-upgrade` khi chủ động nâng provider/module.
7. Tạo platform hashes nếu repository cần hỗ trợ thêm hệ điều hành/kiến trúc.
8. Review lock file, source references và diff HCL.
9. Chạy fmt, validate, test và plan.
10. Đánh giá replacement, update, destroy, API behavior và chi phí.
11. Merge sau khi reviewer chấp thuận và CI dùng lock file readonly thành công.
12. Thông báo phiên bản mới và hướng dẫn thành viên đồng bộ môi trường.

## 16. Checklist review

- [ ] Phiên bản Terraform CLI được ghi rõ và thống nhất giữa local/CI.
- [ ] `required_version` phản ánh phạm vi đã kiểm thử.
- [ ] `required_providers` khai báo đúng source và constraint.
- [ ] `.terraform.lock.hcl` của từng root module được commit.
- [ ] Lock file không có conflict marker hoặc chỉnh sửa checksum thủ công.
- [ ] CI dùng phiên bản CLI đã ghim và `init -lockfile=readonly` trong kiểm tra thường lệ.
- [ ] Provider upgrade được thực hiện trong thay đổi riêng và có review lock diff.
- [ ] Module registry có version constraint; Git module có ref ổn định.
- [ ] Lock file có checksum cho các platform cần hỗ trợ.
- [ ] Plugin cache không được dùng thay lock file.
- [ ] Các root module độc lập đều được init và validate trong đúng thư mục.
- [ ] Plan sau nâng cấp được review, đặc biệt replacement và destroy.
- [ ] README hướng dẫn thành viên cài đúng CLI và đồng bộ dependency.

## 17. Câu hỏi tự đánh giá

1. Terraform CLI, provider và module version khác nhau như thế nào?
2. `required_version` có tự cài phiên bản Terraform không?
3. `required_providers` constraint và `.terraform.lock.hcl` phối hợp ra sao?
4. Lock file ghi thông tin gì và không khóa những thành phần nào?
5. Vì sao cần commit lock file của từng root module?
6. `terraform init` mặc định khác `terraform init -upgrade` như thế nào?
7. `-lockfile=readonly` giúp CI phát hiện vấn đề gì?
8. Khi nào nên dùng `terraform providers lock -platform`?
9. Vì sao plugin cache không thay thế dependency lock file?
10. Làm thế nào xử lý lock file conflict mà không ghép checksum bằng phỏng đoán?

Người học sẵn sàng cộng tác trên Terraform khi có thể xác định đúng phiên bản CLI, provider và module, đồng bộ lựa chọn provider qua lock file đã commit, và thực hiện nâng cấp có kiểm tra trên máy phát triển lẫn CI.
