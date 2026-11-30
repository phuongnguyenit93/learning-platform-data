# Sử dụng plugin cache và nguồn phụ thuộc ổn định trong CI

Terraform cần tải provider plugins và có thể cần tải module sources trước khi chạy plan hoặc apply. Trong CI, việc tải lại các provider giống nhau ở mọi job làm pipeline chậm, phụ thuộc vào kết nối mạng và dễ gặp lỗi khi registry hoặc mirror tạm thời không sẵn sàng. Plugin cache giúp tái sử dụng provider packages đã tải, còn dependency lock file và nguồn module được pin giúp các lần chạy sử dụng cùng phiên bản đã được review.

Cache chỉ là tối ưu hiệu năng. Nó không phải nguồn sự thật về phiên bản, không thay thế checksum verification và không bảo đảm một build có thể tái lập. Tính ổn định đến từ việc khai báo provider source/version, commit `.terraform.lock.hcl`, pin module versions hoặc Git commit references, kiểm soát registry/mirror và chạy `terraform init` theo chế độ phù hợp trong CI.

Sau bài học này, người học có thể:

- Giải thích vai trò của provider plugin cache và dependency lock file.
- Cấu hình plugin cache trong Terraform CLI và CI runner.
- Thiết kế cache key theo nền tảng, kiến trúc, Terraform/provider versions và lock file.
- Tránh dùng chung một cache ghi đồng thời giữa nhiều Terraform processes.
- Khai báo provider source và version constraints rõ ràng.
- Tạo, review và sử dụng `.terraform.lock.hcl` trong CI.
- Phân biệt lock file của provider với version pin của module.
- Pin module registry version hoặc Git commit SHA.
- Dùng provider registry mirror nội bộ và kiểm soát nguồn cài đặt.
- Tách pipeline thông thường khỏi workflow nâng cấp dependencies.
- Xử lý cache miss, checksum mismatch và nguồn phụ thuộc không ổn định.

## 1. Vì sao CI cần cache và dependency ổn định?

Một Terraform root module có thể dùng nhiều provider và module. Mỗi lần runner mới được tạo, Terraform có thể cần tải lại provider packages, xác minh checksum, tải module và khởi tạo backend. Khi nhiều workspace dùng cùng provider versions, thời gian tải lặp lại có thể chiếm phần đáng kể của pipeline.

Hai mục tiêu cần giải quyết:

- **Hiệu năng:** tránh tải lại provider packages không đổi giữa các lần chạy.
- **Tính tái lập:** bảo đảm cùng source configuration sử dụng cùng dependency versions và cùng nguồn đáng tin cậy.

Hai mục tiêu liên quan nhưng không thay thế nhau. Cache có thể giảm thời gian init, trong khi lock file và version pin mới kiểm soát phiên bản. Nếu cache bị xóa, Terraform vẫn phải cài đúng provider theo lock file. Nếu cache còn dữ liệu cũ, Terraform không được dùng dữ liệu đó để bỏ qua kiểm tra nguồn và checksum.

### Bốn lớp cần phân biệt

| Thành phần | Vai trò | Có phải nguồn sự thật về version? |
| --- | --- | --- |
| `required_providers` | Khai báo provider source address và version constraints. | Đặt phạm vi phiên bản được phép. |
| `.terraform.lock.hcl` | Ghi provider version đã chọn và package checksums. | Có, cho provider selections của root module. |
| Module version/source pin | Cố định module registry version, Git revision hoặc source reference. | Có, cho module dependency. |
| Plugin cache | Lưu provider packages đã tải để tái sử dụng. | Không. |

Terraform dependency lock file khóa provider dependencies, không khóa module versions. Module sources phải được pin riêng trong `module` blocks hoặc bằng quy trình quản lý source.

## 2. Terraform provider plugin là gì?

Terraform Core dùng provider plugin để giao tiếp với API của nền tảng hoặc dịch vụ. Ví dụ AWS, Azure, Google Cloud, Kubernetes và các dịch vụ SaaS đều có provider riêng.

Provider plugin được xác định bằng source address, thường có dạng:

```text
registry.terraform.io/hashicorp/aws
registry.terraform.io/hashicorp/kubernetes
registry.terraform.io/hashicorp/random
```

Source address gồm hostname registry, namespace và provider type. Không nên dựa vào tên ngắn của provider khi cần xác định nguồn một cách rõ ràng.

Khai báo provider:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}

provider "aws" {
  region = var.aws_region
}
```

Version constraint cho biết những phiên bản nào được chấp nhận. `~> 5.80` cho phép các phiên bản tương thích trong nhánh 5.x theo quy tắc pessimistic constraint; phiên bản được chọn cụ thể được ghi trong `.terraform.lock.hcl`.

### Constraint không giống lock

Nếu chỉ có constraint, hai lần init ở hai thời điểm khác nhau có thể chọn phiên bản khác nhau khi registry xuất hiện bản mới phù hợp. Khi lock file đã được tạo và commit, Terraform có thể giữ provider selection đó cho các lần init thông thường.

Trong CI, cần cả constraint hợp lý lẫn lock file được review. Constraint tránh nhận phiên bản ngoài phạm vi; lock file giúp giữ lựa chọn cụ thể.

## 3. Plugin cache hoạt động như thế nào?

Terraform CLI có thể lưu provider packages đã tải vào một thư mục cache. Khi một lần `terraform init` tiếp theo cần đúng provider version và package tương ứng, Terraform có thể dùng bản trong cache thay vì tải lại từ registry hoặc mirror.

Cache thường được đặt ở vị trí dùng chung cho nhiều working directories trên cùng runner, ví dụ:

```text
~/.terraform.d/plugin-cache/
```

Cache có thể chứa package theo provider source, version và platform. Một runner Linux `amd64` không thể dùng binary package dành cho macOS hoặc Windows; kiến trúc CPU cũng cần khớp.

### Cache miss là hành vi bình thường

Nếu provider package chưa có trong cache, Terraform tải từ nguồn cài đặt được cấu hình. Nếu cache bị xóa, init vẫn có thể thành công khi registry/mirror sẵn sàng. Vì vậy, cache không nên là nơi duy nhất lưu provider package hoặc là điều kiện bắt buộc để deploy.

### Cache không thay thế checksum verification

Terraform dùng checksum trong dependency lock file để xác minh provider package. Một cache package bị hỏng hoặc không khớp checksum không nên được tin chỉ vì nó nằm trong thư mục cache. Giữ `.terraform.lock.hcl`, kiểm tra thay đổi lock file và dùng nguồn package đáng tin cậy.

## 4. Cấu hình plugin cache trong Terraform CLI

Plugin cache được cấu hình qua CLI configuration file, thường là `~/.terraformrc` trên Unix-like systems hoặc `%APPDATA%\\terraform.rc` trên Windows. Có thể đặt đường dẫn khác bằng biến `TF_CLI_CONFIG_FILE`.

Ví dụ cấu hình:

```hcl
plugin_cache_dir = "$HOME/.terraform.d/plugin-cache"
```

Trên Windows, có thể dùng đường dẫn tương ứng với profile của runner:

```hcl
plugin_cache_dir = "C:/terraform/plugin-cache"
```

Thư mục cache cần được tạo trước khi Terraform sử dụng. Không đặt plugin cache trùng với thư mục cài đặt provider riêng của working directory như `.terraform/providers`.

Một số môi trường có thể cấu hình đường dẫn cache qua biến `TF_PLUGIN_CACHE_DIR`. Nếu dùng biến môi trường, cần kiểm tra phiên bản Terraform và cách runner truyền biến để tránh cấu hình CLI không nhất quán giữa local và CI.

### Tạo thư mục cache trong CI

Ví dụ shell trên Linux:

```bash
mkdir -p "$HOME/.terraform.d/plugin-cache"
```

Sau đó tạo hoặc cung cấp CLI config file cho job:

```hcl
plugin_cache_dir = "$HOME/.terraform.d/plugin-cache"
```

Đảm bảo biến `$HOME` được mở rộng bởi shell khi tạo file hoặc dùng đường dẫn cố định trong runner. Không ghi literal `$HOME` vào file nếu Terraform không mở rộng biến trong ngữ cảnh cấu hình đang dùng.

### Không commit cache vào Git

Provider binaries là artifact tải xuống, không phải source code của module. Không commit plugin cache hoặc `.terraform/` vào repository. Commit `.terraform.lock.hcl` để ghi nhận provider selections và checksums; cache được quản lý riêng trong runner hoặc CI cache service.

## 5. Cache key cho CI runner

Cache key cần phân biệt các yếu tố ảnh hưởng tới provider package:

- Operating system.
- CPU architecture.
- Terraform CLI version hoặc compatibility policy.
- Nội dung `.terraform.lock.hcl`.
- Provider installation configuration nếu mirror/source strategy thay đổi.

Ví dụ cache key khái niệm:

```text
terraform-plugin-cache-
  linux-
  amd64-
  terraform-1.9-
  lock-<hash-of-.terraform.lock.hcl>
```

Không dùng một cache key chung cho mọi OS/architecture. Nếu cache chứa package cho nhiều provider versions, lock file hash giúp runner chỉ khôi phục cache tương ứng với dependency set đã được commit.

### Cache key và fallback key

CI cache service thường hỗ trợ exact key và restore prefix. Có thể dùng exact key theo lock file hash, sau đó fallback về cache cùng platform/Terraform compatibility. Khi fallback được sử dụng, Terraform vẫn phải kiểm tra version và checksum theo lock file; cache chỉ là nguồn package candidate.

Tránh fallback sang cache không phân biệt platform hoặc provider source. Một cache cũ không nên làm thay đổi dependency selection.

### Cache `.terraform` hay plugin cache?

Ưu tiên cache plugin directory được cấu hình rõ. Thư mục `.terraform` trong working directory có thể chứa backend metadata, module checkout, provider links và dữ liệu phụ thuộc workspace/path. Khôi phục toàn bộ `.terraform` giữa nhiều project hoặc branch có thể gây lỗi do cấu trúc và backend khác nhau.

Nếu tổ chức cache `.terraform` vì lý do cụ thể, phải dùng key riêng theo working directory, backend, platform, Terraform version và lock file; đồng thời xác minh không phục hồi dữ liệu nhạy cảm hoặc metadata sai workspace. Với phần lớn pipeline, cache plugin packages có ranh giới rõ hơn.

## 6. An toàn khi nhiều job dùng cache đồng thời

Không nên giả định mọi phiên bản/cấu hình plugin cache đều an toàn khi nhiều Terraform processes cùng ghi vào một thư mục cache. Hai job có thể cùng tải hoặc ghi provider package tại một thời điểm.

Các lựa chọn an toàn hơn:

- Dùng cache restore riêng cho mỗi job, rồi ghi lại cache sau khi job kết thúc.
- Dùng thư mục cache tách theo job hoặc runner.
- Serialize các job nếu phải ghi vào một cache dùng chung.
- Dùng filesystem/network mirror được quản trị để phân phối provider packages.
- Tránh cho các runner không tin cậy ghi vào cache được production job sử dụng.

### Tách quyền đọc và ghi cache

Cache được chia sẻ giữa pipeline pull request và pipeline production có thể trở thành đường đưa artifact không đáng tin cậy vào môi trường deploy nếu cơ chế ghi/đọc không được kiểm soát. Nên coi cache như artifact có nguồn gốc: xác định ai có thể ghi, ai có thể đọc, cache được tạo từ lock file nào và cách xác minh checksum.

Không đưa credential cloud, API token, backend secret hoặc state vào cache. Plugin cache chỉ nên chứa provider packages.

## 7. Dependency lock file `.terraform.lock.hcl`

Terraform tạo `.terraform.lock.hcl` để ghi lại provider version được chọn và checksum của provider packages. File này nên được commit cùng root module để mọi developer và CI runner sử dụng cùng lựa chọn.

Ví dụ rút gọn:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.80.0"
  constraints = "~> 5.80"
  hashes = [
    "h1:exampleHashForIllustrationOnly=",
    "zh:examplePackageHashForIllustrationOnly",
  ]
}
```

Các hash trên chỉ là placeholder minh họa, không dùng trong dự án thật. Lock file thực tế được Terraform tạo với checksums tương ứng.

### Lock file bảo vệ điều gì?

- Provider source address được nhận diện rõ.
- Provider version đã chọn được ghi lại.
- Version constraints tại thời điểm chọn được lưu cùng entry.
- Package checksums được dùng để xác minh nội dung provider.
- Các lần init sau có thể tái sử dụng cùng provider selection.

Lock file không lưu provider binary, không lưu module source version và không thay thế `required_providers`. Nó là metadata để Terraform chọn và xác minh provider packages.

### Commit lock file

Thông thường cần commit `.terraform.lock.hcl` vào cùng repository với root module. Khi file thay đổi, reviewer có thể nhìn thấy provider version hoặc checksum selection thay đổi và yêu cầu lý do nâng cấp.

Không xóa lock file mỗi lần CI chạy. Xóa file sẽ làm Terraform giải quyết lại provider versions và có thể tạo thay đổi dependency ngoài ý muốn.

## 8. Chạy init ở chế độ chỉ đọc lock file

Trong CI thông thường, nên dùng `-lockfile=readonly` để Terraform không tự ghi thay đổi lock file khi dependency selection không còn phù hợp.

```bash
terraform init -input=false -lockfile=readonly
```

Nếu lock file thiếu provider hoặc thiếu checksum cần thiết cho platform hiện tại, init có thể báo lỗi. Đây là tín hiệu cần cập nhật lock file trong workflow riêng, review và commit thay đổi trước khi CI deploy.

Không giải quyết lỗi bằng cách cho CI tự động chạy `terraform init -upgrade` trong mọi build. Làm vậy có thể khiến cùng một commit sử dụng provider version khác nhau theo thời điểm chạy.

### Khi nào dùng `-upgrade`?

Dùng `terraform init -upgrade` trong workflow nâng cấp dependencies có chủ đích, khi nhóm muốn Terraform tìm phiên bản mới nhất thỏa constraints. Sau đó:

1. Review provider version changes.
2. Chạy format/validate/tests.
3. Review plan và behavior changes.
4. Cập nhật lock file.
5. Commit thay đổi sau khi được chấp thuận.

Không kết hợp `-upgrade` với pipeline production thường lệ nếu yêu cầu là triển khai đúng dependency đã review.

## 9. Thêm checksums cho nhiều nền tảng

Lock file có thể cần checksums cho nhiều operating systems và architectures nếu cùng một root module được chạy từ nhiều môi trường.

Ví dụ tạo lock file cho các platform:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=darwin_arm64 \
  -platform=windows_amd64
```

Lệnh này giúp bổ sung package checksums cho các platform được chỉ định. Chạy trong workflow dependency maintenance có nguồn registry đáng tin cậy, sau đó review và commit lock file.

### Vì sao cần platform coverage?

Một developer dùng macOS ARM có thể cần package khác với CI Linux AMD64. Nếu lock file chỉ có checksum cho một platform, lần init trên platform khác có thể không xác minh được package theo cách mong muốn hoặc yêu cầu bổ sung checksums.

Không tự sao chép checksum giữa platform. Mỗi package/platform cần checksum được Terraform lấy và xác minh từ nguồn cài đặt phù hợp.

## 10. Provider version constraints và upgrade policy

Provider constraint nên cân bằng giữa ổn định và khả năng nhận bản vá. Một constraint quá rộng có thể cho phép thay đổi lớn; constraint quá hẹp có thể khiến nhóm bỏ lỡ bản vá cần thiết.

Ví dụ:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }

    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.35"
    }
  }
}
```

Constraint `~> 5.80` cho phép các bản patch/minor tương thích trong phạm vi 5.x từ 5.80 trở lên theo quy tắc của Terraform. Lock file cố định phiên bản đã chọn cho root module. Khi nâng cấp, thay đổi constraint và lock file cần được review như một thay đổi kỹ thuật.

### Pin exact version hay dùng range?

- Range trong `required_providers` mô tả phạm vi tương thích mà module chấp nhận.
- Lock file ghi phiên bản cụ thể đã được chọn.
- Chính sách tổ chức có thể yêu cầu exact constraints trong một số module quan trọng, nhưng lock file vẫn cần thiết cho root module.
- Không dùng constraint để thay thế kiểm thử tương thích.

## 11. Module dependencies không được khóa bởi `.terraform.lock.hcl`

Terraform dependency lock file chỉ khóa provider dependencies. Module sources cần được pin riêng.

### Module từ Terraform Registry

Khai báo version cụ thể:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.21.0"

  name = var.network_name
  cidr = var.vpc_cidr
}
```

Version cố định giúp tránh việc cùng source configuration nhận một module release mới ngoài dự kiến. Cần chọn version đã được review và kiểm tra tương thích provider.

### Module từ Git

Một Git branch như `main` hoặc tag có thể bị thay đổi hoặc di chuyển. Để pin chính xác, dùng commit SHA:

```hcl
module "application" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/application?ref=4d2f8a7c9b1e6f305d4a8c2e7f90123456789abc"

  environment = var.environment
}
```

Commit SHA trong ví dụ là placeholder. Trong repository thật, dùng commit đã được review và tồn tại trong source repository.

### Module từ Git tag

Tag dễ đọc và có ý nghĩa release, nhưng Git cho phép tag có thể bị di chuyển nếu repository policy không bảo vệ. Nếu yêu cầu tính bất biến cao, pin commit SHA hoặc dùng registry version đã được phát hành theo policy.

### Local module

Source path tương đối như `./modules/network` lấy module từ cùng checkout. CI cần checkout đầy đủ thư mục liên quan và không được xóa local module trước khi init/plan hoàn tất.

## 12. Pin Terraform CLI và provider platform

Provider lock file không khóa Terraform CLI binary. Nên khai báo `required_version` và cố định Terraform CLI version trong CI tool setup.

Ví dụ:

```hcl
terraform {
  required_version = "~> 1.9.0"
}
```

CI runner nên cài một phiên bản Terraform cụ thể phù hợp với constraint và dùng nhất quán giữa plan/apply. Không để một job tự lấy `latest` còn job khác dùng version cũ.

Ngoài Terraform CLI, cần quản lý:

- Runner image và OS packages.
- Architecture.
- Provider installation configuration.
- Git client và credential helper cho module sources.
- CA certificates và proxy configuration.
- External tools được gọi trong pipeline.

Một pipeline chỉ pin provider nhưng không pin Terraform CLI hoặc runner image vẫn có thể thay đổi behavior theo thời gian.

## 13. Dùng provider registry mirror

Trong môi trường enterprise hoặc CI có network restrictions, có thể dùng provider mirror nội bộ để phân phối provider packages. Mirror giúp kiểm soát nguồn tải, giảm phụ thuộc vào public registry và hỗ trợ runner không truy cập Internet trực tiếp.

Ví dụ CLI configuration dùng filesystem mirror:

```hcl
provider_installation {
  filesystem_mirror {
    path    = "/opt/terraform/provider-mirror"
    include = ["registry.terraform.io/hashicorp/*"]
  }

  direct {
    exclude = ["registry.terraform.io/hashicorp/*"]
  }
}
```

Đây là cấu hình minh họa. Filesystem mirror phải có layout package phù hợp và được đồng bộ theo quy trình đáng tin cậy. `direct` cho phép Terraform cài provider từ các nguồn registry khác không bị exclude; cấu hình thực tế phải xác định rõ provider nào được phép tải từ đâu.

### Network mirror

Có thể cấu hình `network_mirror` trỏ tới mirror service theo giao thức Terraform provider network mirror. Endpoint cần được bảo vệ bằng TLS, authentication/network controls và quy trình cập nhật package.

### Không dùng mirror để bỏ qua nguồn gốc

Mirror là điểm phân phối, không tự chứng minh package an toàn. Cần kiểm soát ai được publish package, cách xác minh checksums, cách đồng bộ version và audit khi mirror thay đổi.

## 14. Cấu hình nguồn cài đặt provider có kiểm soát

`provider_installation` trong CLI config xác định Terraform tìm provider packages ở đâu và theo thứ tự nào. Điều này quan trọng khi dùng private registry, filesystem mirror hoặc network mirror.

Ví dụ private provider:

```hcl
provider_installation {
  filesystem_mirror {
    path    = "/srv/terraform/provider-mirror"
    include = ["registry.terraform.io/hashicorp/*", "terraform.example.com/*/*"]
  }

  direct {
    exclude = ["terraform.example.com/*/*"]
  }
}
```

Với private registry, xác định hostname, namespace và provider type chính xác. Tránh cấu hình include/exclude quá rộng khiến một provider cùng tên có thể được lấy từ nguồn không mong muốn.

### Development overrides

`dev_overrides` có thể hữu ích khi phát triển provider local, nhưng không nên được bật trong CI production. Nó có thể thay đổi nguồn provider so với lock file và quy trình cài đặt thông thường. Chỉ dùng trong CLI config riêng cho môi trường phát triển, không đưa vào runner deploy.

## 15. Cấu trúc cache và mirror trong CI

Một pipeline có thể kết hợp cache và mirror:

1. Runner khởi tạo CLI config với plugin cache directory.
2. CI khôi phục cache theo OS, architecture và lock file hash.
3. Terraform init đọc `required_providers` và `.terraform.lock.hcl`.
4. Terraform kiểm tra cache/mirror/registry theo provider installation configuration.
5. Package cần thiết được xác minh checksum.
6. Cache được cập nhật sau khi job thành công nếu chính sách cho phép.

```mermaid
flowchart TD
    A[CI runner starts] --> B[Restore plugin cache by platform and lock hash]
    B --> C[Read required_providers]
    C --> D[Read .terraform.lock.hcl]
    D --> E{Provider package in cache?}
    E -- Yes --> F[Verify package checksum]
    E -- No --> G[Install from approved mirror/registry]
    G --> F
    F --> H[terraform init completes]
    H --> I[Plan and tests]
    I --> J[Save cache after successful job]
```

Cache không được phép làm thay đổi provider selection. Nếu lock file thay đổi, cache key mới giúp tách dependency set; nếu package thiếu, Terraform tải từ nguồn đã cấu hình.

## 16. Ví dụ pipeline CI có plugin cache

Ví dụ YAML tổng quát cho CI:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4

  - name: Create Terraform plugin cache
    run: mkdir -p "$HOME/.terraform.d/plugin-cache"

  - name: Configure Terraform CLI
    run: |
      cat > "$HOME/.terraformrc" <<'EOF'
      plugin_cache_dir = "$HOME/.terraform.d/plugin-cache"
      EOF

  - name: Restore plugin cache
    uses: actions/cache@v4
    with:
      path: ~/.terraform.d/plugin-cache
      key: terraform-plugin-cache-linux-amd64-${{ hashFiles('**/.terraform.lock.hcl') }}

  - name: Setup Terraform
    uses: hashicorp/setup-terraform@v3
    with:
      terraform_version: 1.9.8

  - name: Terraform init
    run: terraform init -input=false -lockfile=readonly

  - name: Terraform validate
    run: terraform validate

  - name: Terraform plan
    run: terraform plan -input=false
```

Đây là skeleton minh họa; action versions cần được ghim theo commit SHA theo chính sách supply chain của tổ chức. Cache key phải được điều chỉnh theo runner OS/architecture, Terraform compatibility và lock files thực sự của root modules. Nếu job có nhiều root module, không nên giả định một lock file duy nhất đại diện cho toàn bộ dependency set.

### Một số điểm cần chỉnh cho pipeline thực tế

- Dùng đúng working directory trước khi chạy init/validate/plan.
- Cấu hình cache save chỉ sau khi init thành công.
- Nếu CI cache action tự lưu cache sau job, hiểu rõ behavior khi job fail.
- Tránh nhiều job cùng ghi một plugin cache directory.
- Pin action bằng commit SHA.
- Đảm bảo CLI config file được tạo trước `terraform init`.
- Không in token hoặc provider credentials trong log.
- Chạy `terraform init -lockfile=readonly` trong pipeline deploy thường lệ.

## 17. Monorepo và nhiều root modules

Monorepo có thể chứa nhiều root modules, mỗi root module có `.terraform.lock.hcl` riêng vì provider requirements và selections có thể khác nhau.

Ví dụ:

```text
infrastructure/
├── environments/
│   ├── dev/network/
│   │   ├── main.tf
│   │   └── .terraform.lock.hcl
│   ├── staging/network/
│   │   ├── main.tf
│   │   └── .terraform.lock.hcl
│   └── production/network/
│       ├── main.tf
│       └── .terraform.lock.hcl
└── modules/
    ├── network/
    └── compute/
```

Cache plugin packages có thể dùng chung giữa các root modules nếu platform và security policy cho phép; tuy nhiên, lock file và module source pins vẫn được quản lý riêng theo root module.

Cache key có thể dựa trên lock file của root module đang chạy. Nếu một cache key dùng hash tổng hợp mọi lock file trong repository, thay đổi một environment có thể làm cache của tất cả environment miss; cách đó đơn giản nhưng giảm hiệu quả. Hãy chọn key cân bằng giữa độ chính xác và chi phí cache.

## 18. Private module registry và Git source ổn định

Module source cần có nguồn đáng tin và version pin. Với private module registry, dùng version release được quản lý và quyền truy cập chỉ cấp cho runner cần thiết.

Ví dụ:

```hcl
module "compute" {
  source  = "app.terraform.io/example-org/compute/aws"
  version = "2.4.1"

  environment = var.environment
}
```

Với Git source, dùng commit SHA hoặc ref bất biến theo policy. Không dùng branch mutable cho production nếu cần tái lập chính xác.

### Git credentials

Private Git module có thể cần credential để checkout. Dùng credential helper, CI token có scope đọc repository hoặc cơ chế workload identity phù hợp. Không nhúng token vào URL source trong HCL vì URL có thể xuất hiện trong logs, process arguments hoặc repository history.

### Module transitive dependencies

Một module có thể gọi module khác. Để build ổn định, cần review source pins của toàn bộ dependency graph, không chỉ module root. Khi nâng cấp module, xem xét các module con và provider constraints của chúng.

## 19. Không nhầm cache với vendoring

Cache lưu provider packages đã tải trên runner/cache service để tăng tốc. Vendoring hoặc mirror nội bộ có mục tiêu kiểm soát phân phối nguồn phụ thuộc và có thể hỗ trợ môi trường hạn chế mạng.

| Cách | Mục tiêu | Vòng đời |
| --- | --- | --- |
| Plugin cache | Tăng tốc init bằng cách tái sử dụng package. | Có thể xóa bất cứ lúc nào; Terraform tải lại khi cần. |
| Filesystem/network mirror | Cung cấp provider packages từ nguồn được quản trị. | Cần quy trình publish, retention và audit. |
| Provider lock file | Khóa version/checksum đã chọn. | Commit cùng root module và cập nhật có review. |
| Module version pin | Chọn release/revision cụ thể của module. | Thay đổi qua source configuration và review. |

Không đưa provider binaries vào repository chỉ để giải quyết cache miss nếu tổ chức đã có mirror hoặc cache service. Nếu cần lưu dependencies nội bộ vì yêu cầu supply chain, dùng quy trình artifact repository có kiểm soát.

## 20. Workflow nâng cấp dependencies riêng biệt

CI deploy thường lệ nên dùng lock file hiện có. Nâng cấp provider/module nên là một workflow có chủ đích.

Một quy trình upgrade:

1. Chọn provider/module cần nâng cấp và lý do.
2. Kiểm tra release notes, compatibility và security advisories.
3. Cập nhật version constraint hoặc module version pin.
4. Chạy `terraform init -upgrade` trong branch riêng.
5. Chạy `terraform providers lock` cho các platform được hỗ trợ nếu cần.
6. Review diff của `.terraform.lock.hcl` và module source changes.
7. Chạy fmt, validate, tests và plan.
8. Kiểm tra breaking changes, deprecations và replacement behavior.
9. Apply trong môi trường test/staging.
10. Promote dependency set đã xác minh sang production.

### Tại sao không nâng cấp trong mỗi build?

Nếu CI tự nâng cấp provider theo registry mỗi lần chạy, cùng một commit có thể tạo plan khác nhau ở hai thời điểm. Điều này làm giảm khả năng tái lập và khiến reviewer khó xác định thay đổi đến từ HCL hay dependency version.

## 21. Bảo vệ supply chain của provider packages

Provider plugin là executable code chạy trong quá trình Terraform. Vì vậy, nguồn tải và tính toàn vẹn của package là một phần của supply chain security.

Các biện pháp:

- Dùng source address rõ ràng trong `required_providers`.
- Giữ lock file và review checksum changes.
- Dùng registry/mirror được tổ chức phê duyệt.
- Giới hạn ai có thể publish provider nội bộ.
- Bảo vệ credential truy cập private registry.
- Không dùng development overrides trong production CI.
- Pin Terraform CLI và runner image.
- Scan/verify artifact theo quy trình tổ chức.
- Ghi lại provider source, version và runner identity trong build evidence.

Checksum giúp phát hiện package không khớp lock file; nó không thay thế việc xác định nguồn provider ban đầu có đáng tin hay không. Khi tạo lock file lần đầu, review nguồn và checksum trong môi trường tin cậy.

## 22. Xử lý cache miss và checksum mismatch

### Cache miss

Cache miss thường không phải lỗi correctness. Terraform tải provider từ mirror/registry theo cấu hình. Kiểm tra:

- Cache key có khớp platform và lock file không?
- Cache path có đúng CLI config không?
- Thư mục có tồn tại và runner có quyền ghi không?
- Registry/mirror có truy cập được không?
- Cache có được save sau lần init thành công trước đó không?

Nếu cache miss liên tục nhưng init thành công, pipeline vẫn đúng về mặt dependency; cần tối ưu key/path để cải thiện hiệu năng.

### Checksum mismatch

Checksum mismatch là vấn đề integrity, không phải chỉ là cache miss. Không bỏ qua xác minh hoặc xóa lock file để làm pipeline xanh một cách tự động.

Điều tra:

1. Provider source và version có đúng không?
2. Package có đến từ registry/mirror được phê duyệt không?
3. Mirror có bị cập nhật hoặc đồng bộ sai không?
4. Cache package có bị hỏng hoặc bị thay thế không?
5. Lock file có thay đổi ngoài quy trình review không?
6. Runner có platform khác chưa được ghi checksum không?

Sau khi xác định nguyên nhân, cập nhật checksum qua workflow tin cậy và review thay đổi. Nếu nghi ngờ package bị xâm nhập, dừng deploy và xử lý theo incident process.

## 23. Những lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Cache không được sử dụng | CLI config không được load hoặc path sai. | Kiểm tra `TF_CLI_CONFIG_FILE`, `plugin_cache_dir` và directory. |
| Terraform init vẫn tải provider | Cache miss, platform khác hoặc provider version khác. | Kiểm tra cache key, lock file và OS/architecture. |
| Hai job lỗi khi cùng ghi cache | Shared cache không xử lý concurrent writes. | Tách cache theo job hoặc serialize writers. |
| CI tự đổi provider version | Chạy `init -upgrade` hoặc lock file không được commit. | Dùng lock file và `-lockfile=readonly` trong deploy CI. |
| Local chạy được, CI không chạy | Lock file thiếu checksum cho platform CI. | Bổ sung platform checksums bằng `terraform providers lock`. |
| Module thay đổi dù root HCL không đổi | Module source dùng branch/tag mutable hoặc version không pin. | Pin registry version hoặc Git commit SHA. |
| Private module checkout thất bại | Credential scope/host/credential helper sai. | Dùng read-only token và cấu hình Git credential an toàn. |
| Mirror không tìm thấy provider | Layout, include/exclude hoặc package sync sai. | Kiểm tra provider address và mirror protocol/layout. |
| Provider package bị từ chối | Checksum không khớp lock file. | Điều tra source/cache/mirror; không tắt checksum validation. |
| Cache dùng sai binary | Cache key không phân biệt OS/architecture. | Đưa platform vào key và tách cache. |
| Pipeline phục hồi `.terraform` sai workspace | Cache quá rộng và chứa workspace/backend metadata. | Cache plugin directory riêng; không restore `.terraform` tùy tiện. |
| Production plan khác staging | Terraform/provider/module versions hoặc variables khác nhau. | Chuẩn hóa dependency lock/pins và ghi rõ environment inputs. |

## 24. Quy trình chuẩn hóa dependency cho một root module

1. **Khai báo Terraform version:** đặt `required_version` và pin CLI version trong CI.
2. **Khai báo provider source:** dùng source address đầy đủ và version constraints phù hợp.
3. **Tạo lock file:** chạy init trong môi trường tin cậy và commit `.terraform.lock.hcl`.
4. **Bổ sung platform hashes:** thêm checksums cho OS/architecture mà team/CI hỗ trợ.
5. **Pin module sources:** registry version, Git commit SHA hoặc local path được quản lý.
6. **Cấu hình registry/mirror:** xác định nguồn được phép và credentials.
7. **Cấu hình plugin cache:** chọn path riêng, tạo directory và thiết kế cache key.
8. **Kiểm soát concurrency:** không để nhiều writer dùng chung cache không an toàn.
9. **Chạy CI readonly:** `terraform init -input=false -lockfile=readonly`.
10. **Review dependency diff:** thay đổi provider/module phải qua workflow upgrade riêng.
11. **Lưu build evidence:** Terraform version, platform, provider selections và source references.
12. **Rà soát định kỳ:** cache retention, mirror contents, token permissions và security advisories.

## 25. Checklist review

**Provider dependencies**

- Provider source address có được khai báo rõ không?
- Version constraints có giới hạn hợp lý không?
- `.terraform.lock.hcl` có được commit không?
- Lock file có checksums cho các platform cần hỗ trợ không?
- CI có chạy `-lockfile=readonly` không?
- `-upgrade` có chỉ chạy trong workflow riêng không?

**Module dependencies**

- Registry modules có version cụ thể không?
- Git modules có pin commit SHA hoặc ref bất biến không?
- Có kiểm tra dependency graph của module con không?
- Private source credentials có scope đọc và không lộ trong log không?

**Plugin cache**

- CLI config có load đúng không?
- Cache directory có tồn tại và khác `.terraform/providers` không?
- Cache key có OS, architecture và lock file hash không?
- Có tránh concurrent writes không an toàn không?
- Cache có chứa secret/state hoặc artifact không tin cậy không?
- Cache miss có thể fallback về mirror/registry không?

**Supply chain và reproducibility**

- Terraform CLI và runner image có được pin không?
- Provider mirror/registry có owner và audit không?
- Checksum mismatch có làm pipeline dừng để điều tra không?
- Có review provider/module upgrades và breaking changes không?
- Có lưu dependency versions và build evidence cho từng run không?

## Kết luận

Plugin cache giúp Terraform CI giảm thời gian tải provider packages, nhưng cache chỉ là tối ưu có thể tái tạo và xóa bỏ. Tính ổn định của build đến từ provider source/version constraints, `.terraform.lock.hcl` được commit và xác minh, module sources được pin riêng, Terraform CLI/runner được kiểm soát và registry/mirror có nguồn gốc rõ ràng. Trong pipeline deploy thường lệ, dùng `terraform init -lockfile=readonly`; thực hiện nâng cấp dependency qua workflow riêng có test và review. Thiết kế cache key theo platform và lock file, tránh ghi đồng thời vào cache dùng chung và không lưu secrets. Khi các lớp này được quản lý nhất quán, CI có thể khởi tạo nhanh hơn mà vẫn giữ dependency set có thể kiểm tra và tái lập.
