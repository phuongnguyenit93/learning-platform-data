# Hiểu .terraform.lock.hcl ghi nhận lựa chọn và checksum của provider

Terraform configuration khai báo provider nào được sử dụng và phiên bản nào được phép cài đặt. Nhưng một khoảng phiên bản có thể bao gồm nhiều bản phát hành khác nhau. Nếu mỗi máy phát triển hoặc mỗi lần chạy CI tự chọn một phiên bản mới nhất trong khoảng đó, cùng một cấu hình HCL có thể được thực thi bằng những bộ provider khác nhau.

Terraform giải quyết vấn đề này bằng dependency lock file có tên `.terraform.lock.hcl`. File ghi nhận phiên bản provider cụ thể đã được chọn cho root module và các checksum dùng để xác minh gói provider khi cài đặt. Khi file được lưu cùng mã nguồn, các thành viên trong nhóm và pipeline có thể sử dụng cùng một lựa chọn provider, giúp plan và apply có tính lặp lại cao hơn.

Bài này giải thích quan hệ giữa version constraint, phiên bản đã khóa và checksum; cách Terraform tạo và cập nhật lock file; cách chuẩn bị checksum cho nhiều nền tảng; và cách đưa việc quản lý phiên bản provider vào quy trình review, CI/CD.

## 1. Vì sao Terraform cần dependency lock file?

Trong `required_providers`, module khai báo source address và version constraint. Constraint mô tả tập phiên bản được chấp nhận, không nhất thiết chỉ ra một phiên bản duy nhất.

Ví dụ:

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

Constraint `~> 5.0` cho phép các phiên bản từ 5.0.0 trở lên nhưng thấp hơn 6.0.0. Khi khởi tạo lần đầu, Terraform tìm một phiên bản phù hợp với constraint và ghi lựa chọn đó vào lock file.

Giả sử lần đầu Terraform chọn AWS provider 5.70.0. Nếu một phiên bản 5.x mới hơn được phát hành sau đó, lần khởi tạo tiếp theo vẫn có thể giữ 5.70.0 nhờ lock file. Nhóm chủ động nâng cấp khi đã sẵn sàng kiểm tra thay đổi.

Không có lock file được commit, các máy khác nhau có thể chọn những phiên bản mới nhất khác nhau trong cùng khoảng constraint. Điều này làm tăng khả năng xuất hiện khác biệt về schema, validation, hành vi provider hoặc kế hoạch thay đổi hạ tầng.

## 2. Phân biệt version constraint và phiên bản đã khóa

Hai khái niệm này bổ sung cho nhau:

| Khái niệm | Được khai báo ở đâu | Ý nghĩa |
| --- | --- | --- |
| Version constraint | Khối `required_providers` trong HCL | Những phiên bản provider được phép sử dụng |
| Phiên bản đã khóa | Thuộc tính `version` trong `.terraform.lock.hcl` | Phiên bản cụ thể Terraform đã chọn |
| Checksum | Danh sách `hashes` trong lock file | Dấu kiểm tra để xác minh gói provider |

Ví dụ, constraint có thể cho phép toàn bộ dòng 5.x, trong khi lock file giữ phiên bản 5.70.0. Terraform dùng lựa chọn đã khóa nếu nó vẫn đáp ứng các constraint hiện tại.

Nếu constraint được thay đổi để loại phiên bản đã khóa, Terraform sẽ yêu cầu giải quyết lại lựa chọn. Nếu chỉ mở rộng constraint nhưng phiên bản cũ vẫn hợp lệ, lệnh init thông thường thường tiếp tục dùng phiên bản đã khóa. Dùng `terraform init -upgrade` khi nhóm muốn Terraform xem xét các phiên bản mới hơn trong phạm vi được phép.

Constraint vẫn là hợp đồng của module và cần được review trong HCL. Lock file không thay thế constraint, cũng không phải nơi để nới lỏng giới hạn phiên bản.

## 3. Lock file ghi nhận những gì?

`.terraform.lock.hcl` là file HCL do Terraform quản lý. Mỗi khối `provider` được định danh bằng source address đầy đủ, thường có dạng hostname/namespace/type.

Ví dụ minh họa cấu trúc:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.70.0"
  constraints = "~> 5.0"
  hashes = [
    "h1:<directory-content-hash>",
    "zh:<provider-package-zip-hash>",
  ]
}
```

Các chuỗi hash trong ví dụ là placeholder để giải thích cấu trúc, không phải checksum hợp lệ để sao chép vào dự án.

Một provider entry thường ghi:

- Source address của provider, ví dụ `registry.terraform.io/hashicorp/aws`.
- Phiên bản cụ thể Terraform đã chọn.
- Constraint được ghi nhận khi lựa chọn phiên bản.
- Một hoặc nhiều checksum mà Terraform chấp nhận cho các gói của phiên bản đó.

Lock file không lưu access key, secret, token, region, cấu hình provider, địa chỉ resource hoặc nội dung Terraform state. Nó cũng không khóa phiên bản Terraform CLI đang chạy.

Các alias của cùng một provider source, chẳng hạn `aws` và `aws.security`, dùng chung một provider package version trong root module. Alias là các cấu hình provider khác nhau, không phải những provider package độc lập cần hai lock entry.

## 4. Source address xác định provider nào được khóa

Provider local name trong cấu hình có thể ngắn, nhưng lock file dùng source address để nhận diện nhà cung cấp và loại provider.

Ví dụ:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}
```

Terraform chuẩn hóa các địa chỉ từ Registry công khai thành dạng đầy đủ, ví dụ `registry.terraform.io/hashicorp/aws` và `registry.terraform.io/hashicorp/random`. Hai provider khác source address là hai dependency riêng, dù tên local trong HCL có thể giống nhau ở các module khác nhau.

Khi chuyển provider sang namespace hoặc hostname khác, Terraform xem source address mới là dependency khác. Cần review lock entry mới và xác nhận provider mới thực sự là provider mà tổ chức định tin cậy.

Các module con cũng có thể khai báo yêu cầu provider. Terraform tổng hợp các yêu cầu tương thích trong cây module để chọn một phiên bản cho mỗi provider source trong root module. Nếu các constraint không có giao nhau, quá trình init sẽ báo lỗi thay vì tự chọn một phiên bản vi phạm yêu cầu.

## 5. Checksum xác minh gói provider

Provider được phân phối dưới dạng gói cài đặt theo hệ điều hành và kiến trúc CPU. Cùng một phiên bản provider có thể có các archive khác nhau cho Linux, Windows, macOS hoặc các kiến trúc khác. Lock file lưu các checksum để Terraform kiểm tra gói nhận được có khớp với một gói đã được tin cậy hay không.

Hai tiền tố checksum thường gặp là:

| Tiền tố | Ý nghĩa |
| --- | --- |
| `h1:` | Hash nội dung thư mục package đã giải nén theo cách chuẩn hóa |
| `zh:` | Hash SHA-256 của file ZIP phân phối provider |

`h1` được tính trên nội dung package theo thuật toán directory hash; `zh` kiểm tra archive ZIP. Hai dạng có biểu diễn khác nhau nhưng đều giúp xác minh package. Terraform có thể chấp nhận package nếu checksum của nó khớp với một giá trị thích hợp đã có trong lock file.

Checksum không phải version number và cũng không chứng minh một provider có thiết kế an toàn. Nó giúp phát hiện package khác với package đã được ghi nhận. Việc tin cậy provider ban đầu còn phụ thuộc nguồn phân phối, quy trình xác minh chữ ký và chính sách bảo mật của tổ chức.

Khi cài provider từ Terraform Registry chính thức, Terraform có thể xác minh thông tin checksum và chữ ký do registry công bố trước khi ghi nhận các giá trị tin cậy. Với private registry hoặc mirror, nhóm cần thiết lập nguồn phân phối và quy trình tạo lock file đáng tin cậy; không nên chấp nhận checksum lạ chỉ vì lệnh init đã tải được một archive.

## 6. Vì sao lock file có nhiều checksum?

Một phiên bản provider có thể được phát hành cho nhiều nền tảng, ví dụ:

- `linux_amd64`
- `linux_arm64`
- `darwin_amd64`
- `darwin_arm64`
- `windows_amd64`

Các archive theo nền tảng có nội dung và checksum khác nhau. Do đó, lock entry của một phiên bản có thể chứa nhiều hash. Đây là hành vi bình thường, không có nghĩa Terraform đang khóa nhiều phiên bản provider.

Nếu lock file chỉ có checksum được chuẩn bị từ một máy Linux, máy macOS hoặc Windows khác có thể không tìm thấy checksum phù hợp cho package của nền tảng đó. Việc chuẩn bị hash cho tất cả nền tảng mà nhóm thực sự dùng giúp tránh lỗi cài đặt khi chạy trên máy khác hoặc runner khác.

Không phải mọi provider đều phát hành package cho tất cả hệ điều hành và kiến trúc. Thêm một nền tảng vào lệnh khóa không tạo ra binary mà nhà cung cấp chưa phát hành.

## 7. Terraform tạo lock file khi nào?

Thông thường, lệnh `terraform init` khởi tạo working directory, tải provider/module cần thiết và tạo hoặc cập nhật `.terraform.lock.hcl` khi cần.

Lần khởi tạo đầu tiên:

```bash
terraform init
```

Terraform đọc các khối `required_providers`, giải quyết phiên bản phù hợp, tải package, kiểm tra checksum và ghi lựa chọn vào lock file. Nếu lock file đã tồn tại và lựa chọn vẫn đáp ứng constraint, Terraform thường sử dụng lại phiên bản đã khóa.

Sau khi init, nên xem diff:

```bash
git status --short
git diff -- .terraform.lock.hcl
```

Lock file là một phần của cấu hình dự án và thường cần commit cùng thay đổi HCL. Thư mục `.terraform/` là dữ liệu làm việc cục bộ, không thay thế lock file và thường được loại khỏi version control.

## 8. Khi nào Terraform cập nhật lựa chọn đã khóa?

Terraform có thể cập nhật lock file khi dependency mới cần được giải quyết, constraint thay đổi khiến lựa chọn cũ không còn hợp lệ, hoặc nhóm yêu cầu nâng cấp.

Lệnh nâng cấp phổ biến:

```bash
terraform init -upgrade
```

Tùy chọn `-upgrade` yêu cầu Terraform xem xét các phiên bản mới nhất đáp ứng constraint của provider và module. Với provider, phiên bản được chọn và checksum tương ứng được ghi vào lock file. Với module, Terraform có thể tải lại phiên bản theo constraint/source, nhưng module version không được khóa trong `.terraform.lock.hcl`.

Vì `-upgrade` có thể tác động nhiều dependency cùng lúc, hãy chạy nó trong branch nâng cấp riêng, kiểm tra lock file diff và plan trước khi merge. Nếu muốn nâng cấp một provider cụ thể, có thể tạm thời điều chỉnh constraint hoặc dùng workflow nâng cấp có kiểm soát cho root module; tránh sửa thủ công version trong lock file.

## 9. Chuẩn bị checksum cho nhiều nền tảng

Lệnh `terraform providers lock` tạo hoặc cập nhật checksum trong lock file cho các provider mà cấu hình hiện tại yêu cầu. Có thể chỉ định các nền tảng cần hỗ trợ bằng `-platform`.

Ví dụ chuẩn bị cho runner Linux AMD64, máy phát triển macOS ARM64 và Windows AMD64:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=darwin_arm64 \
  -platform=windows_amd64
```

Lệnh này cập nhật lock file trong working directory. Hãy kiểm tra diff để xác nhận các checksum mới thuộc đúng provider và phiên bản mong muốn.

Nếu tổ chức dùng nhiều nền tảng khác, hãy thêm từng giá trị `OS_ARCH` tương ứng. Có thể xem các nền tảng mà provider phát hành trên trang registry hoặc metadata của provider.

Chạy lệnh trong đúng root module. Một repository có nhiều root module độc lập có thể có nhiều lock file; chạy ở một thư mục không tự cập nhật lock file cho các root module khác.

## 10. Đưa lock file vào Git và pull request

`.terraform.lock.hcl` thường nên được commit vào version control. Khi file thay đổi, reviewer có thể nhìn thấy:

- Provider nào được thêm hoặc loại bỏ.
- Phiên bản nào được chọn mới.
- Constraint được ghi nhận có thay đổi hay không.
- Checksum nào được bổ sung cho nền tảng mới.

Một diff chỉ thêm checksum cho nền tảng Windows có ý nghĩa khác với diff đổi provider từ 5.70.0 sang 5.90.0. Reviewer nên xác định lý do thay đổi, phạm vi nền tảng và kết quả kiểm thử tương ứng.

Không nên xóa lock file chỉ để buộc Terraform chọn lại phiên bản. Cách đó làm mất dấu lựa chọn đã được review và có thể khiến nhiều dependency thay đổi cùng lúc.

Ví dụ `.gitignore` thường loại dữ liệu cục bộ nhưng giữ lock file:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
```

Không thêm `.terraform.lock.hcl` vào `.gitignore`. Plan file và state có thể chứa thông tin nhạy cảm; cần quản lý theo chính sách riêng của tổ chức.

## 11. Dùng lock file ở CI/CD

Pipeline triển khai nên sử dụng lock file đã được commit để bảo đảm lựa chọn provider giống với lựa chọn đã review trong pull request. Một bước init có thể dùng chế độ chỉ đọc:

```bash
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
```

Tùy chọn `-lockfile=readonly` ngăn Terraform sửa lock file trong lúc init. Nếu lock file thiếu hoặc cần cập nhật để đáp ứng cấu hình/platform hiện tại, init sẽ báo lỗi. Đây là tín hiệu để nhóm cập nhật lock file trong một thay đổi mã nguồn được review.

Không nên chạy `terraform init -upgrade` tự động trong job apply thường lệ. Nếu pipeline tự nâng cấp dependency, cùng một commit có thể sử dụng provider version khác nhau ở những lần chạy khác nhau.

Quy trình CI nên tách:

1. Job cập nhật dependency có chủ đích, tạo diff lock file.
2. Pull request review phiên bản và checksum.
3. CI kiểm tra cấu hình bằng lock file ở chế độ readonly.
4. Pipeline triển khai dùng đúng commit đã được phê duyệt.

## 12. Lock file không khóa Terraform CLI hoặc module version

Tên “dependency lock file” có thể khiến người học nghĩ mọi dependency đều được khóa. Trong Terraform, `.terraform.lock.hcl` theo dõi provider dependencies; nó không phải lock file tổng quát cho mọi thành phần.

| Thành phần | Lock file có ghi nhận lựa chọn cụ thể không? | Cách quản lý |
| --- | --- | --- |
| Provider plugin | Có | `.terraform.lock.hcl` |
| Terraform CLI | Không | Quản lý riêng bằng `required_version` và công cụ cài đặt/version manager |
| Registry module | Không | Khai báo `version` constraint trong module block và quản lý quy trình nâng cấp |
| Git module source | Không | Dùng ref rõ ràng, ưu tiên commit SHA bất biến cho triển khai cần tái lập |
| Provider configuration | Không | Quản lý trong HCL và biến/môi trường phù hợp |
| Terraform state | Không | Quản lý bằng backend và cơ chế state locking |

Ví dụ module Registry:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"
}
```

Constraint module giúp giới hạn phiên bản được chấp nhận nhưng lựa chọn module không được ghi trong provider lock file. Với module lấy từ Git, ref dạng branch có thể thay đổi theo thời gian; pin commit SHA giúp source ổn định hơn.

File `.terraform/modules/modules.json` là metadata trong thư mục làm việc về module đã tải, không phải dependency lock file được thiết kế để commit như `.terraform.lock.hcl`.

## 13. Lock file khác state lock như thế nào?

Hai cơ chế có tên gần nhau nhưng giải quyết hai vấn đề khác nhau:

| Cơ chế | Bảo vệ điều gì? | Khi nào hoạt động? |
| --- | --- | --- |
| `.terraform.lock.hcl` | Lựa chọn provider version và tính toàn vẹn package | Khi Terraform khởi tạo/cài dependency |
| State locking | Ngăn nhiều tiến trình ghi cùng state đồng thời | Khi backend hỗ trợ locking và Terraform thực hiện thao tác cần khóa |

Lock file được lưu trong repository để các máy dùng chung lựa chọn dependency. State lock được quản lý bởi backend trong thời gian thao tác state; nó không phải file khóa provider.

Commit lock file không ngăn hai pipeline apply đồng thời. Bật state locking không bảo đảm hai máy cài cùng provider version nếu lock file không được chia sẻ và sử dụng đúng cách. Hai cơ chế cần được thiết lập riêng.

## 14. Private registry, provider mirror và môi trường hạn chế mạng

Một tổ chức có thể dùng private registry hoặc provider mirror để kiểm soát nguồn package, giảm phụ thuộc mạng công cộng hoặc phân phối provider đã được phê duyệt.

Trong các môi trường như vậy, cần thống nhất:

- Provider source address trong `required_providers`.
- Registry hoặc mirror nào là nguồn phân phối chính thức.
- Cách xác minh checksum và chữ ký khi lấy package từ nguồn ban đầu.
- Cách tạo lock file trên máy có quyền truy cập nguồn đáng tin cậy.
- Các nền tảng cần checksum để developer và CI cài được provider.
- Quy trình cập nhật mirror và lock file khi nâng cấp.

Có thể chuẩn bị checksum cho nhiều nền tảng bằng `terraform providers lock -platform=...` trước khi đưa package vào môi trường build hạn chế mạng. Khi sử dụng mirror, cấu hình cài provider của Terraform phải trỏ tới mirror theo chính sách của tổ chức.

Không tự tạo checksum từ một package không rõ nguồn rồi coi nó là đáng tin cậy. Checksum chỉ hữu ích khi giá trị kỳ vọng được lấy qua một chuỗi tin cậy và được review.

## 15. Xử lý lỗi checksum hoặc provider package không khớp

Khi Terraform báo package không khớp checksum trong lock file, không nên xóa hash hoặc bỏ kiểm tra để tiếp tục. Hãy điều tra theo thứ tự:

1. Xác nhận provider source address và version trong lock file.
2. Xác nhận máy đang dùng đúng working directory/root module.
3. Kiểm tra nền tảng OS/architecture và checksum tương ứng có trong lock file không.
4. Xác nhận provider mirror hoặc registry đang phân phối đúng package.
5. Kiểm tra cache cục bộ và cấu hình cài provider nếu có mirror/proxy.
6. So sánh package với checksum từ nguồn registry đáng tin cậy.
7. Nếu cần bổ sung checksum cho nền tảng hợp lệ, dùng `terraform providers lock` và review diff.
8. Nếu package hoặc nguồn phân phối có dấu hiệu bị thay thế, dừng triển khai và xử lý theo quy trình bảo mật.

Không sửa thủ công chuỗi checksum để làm lỗi biến mất. Nếu checksum thay đổi ngoài dự kiến, cần hiểu nguyên nhân trước khi cập nhật lock file.

## 16. Nâng cấp provider có kiểm soát

Nâng cấp provider có thể sửa lỗi, bổ sung tính năng, thay đổi schema hoặc điều chỉnh hành vi. Vì vậy, cập nhật version không nên chỉ là thao tác tải package mới.

Một quy trình nâng cấp có thể gồm:

1. Xem release notes của provider từ phiên bản hiện tại tới phiên bản mục tiêu.
2. Kiểm tra constraint của root module và các child module.
3. Tạo branch nâng cấp riêng.
4. Điều chỉnh constraint nếu nhóm muốn thay đổi phạm vi phiên bản được phép.
5. Chạy `terraform init -upgrade` để giải quyết phiên bản mới.
6. Review diff trong `.terraform.lock.hcl`, xác nhận source address, version và checksum.
7. Chạy `terraform validate` và các kiểm thử module phù hợp.
8. Tạo plan trong môi trường kiểm thử và xem kỹ thay đổi resource.
9. Đánh giá thay đổi schema, deprecation và migration state do provider thực hiện.
10. Merge và triển khai theo quy trình phê duyệt của môi trường.

Ví dụ lệnh:

```bash
terraform init -upgrade
terraform providers
terraform validate
terraform plan -out=provider-upgrade.tfplan
terraform show provider-upgrade.tfplan
```

Lệnh `terraform providers` giúp xem provider requirements được dùng trong cấu hình. Plan cần được review để xác định nâng cấp provider có làm thay đổi tài nguyên hay không.

## 17. Rollback khi nâng cấp provider có vấn đề

Nếu nâng cấp gây lỗi, có thể cần khôi phục lock file và constraint về lựa chọn đã được kiểm chứng trước đó. Tuy nhiên, rollback provider không phải lúc nào cũng chỉ là đổi version rồi chạy init.

Một số provider có thể chuyển đổi biểu diễn dữ liệu trong state khi đọc hoặc ghi state bằng phiên bản mới. Trước khi rollback, cần:

- Giữ bản sao state theo quy trình backup của backend.
- Đọc release notes để xác định thay đổi state schema hoặc migration.
- Xác nhận phiên bản cũ còn tương thích với state hiện tại.
- Khôi phục HCL constraint và lock file từ commit đã biết tốt.
- Chạy init và plan trong môi trường thử nghiệm trước khi triển khai lại.

Không khôi phục một lock file cũ một cách máy móc nếu state đã được ghi bởi provider mới và có thay đổi định dạng không tương thích. Nếu cần phục hồi state, phải theo quy trình backend và quy trình khôi phục đã được kiểm thử.

## 18. Nhiều root module và workspace

Lock file thuộc working directory của root module, không thuộc riêng một Terraform workspace. Các workspace dùng cùng root module thường dùng chung `.terraform.lock.hcl`, dù mỗi workspace có state riêng.

Nếu repository có các root module độc lập:

```text
infrastructure/
  network/
    main.tf
    .terraform.lock.hcl
  application/
    main.tf
    .terraform.lock.hcl
  observability/
    main.tf
    .terraform.lock.hcl
```

Mỗi root module có thể có tập provider requirements khác nhau và do đó có lock file riêng. Chạy init ở thư mục `network` không tự khóa provider cho `application` hoặc `observability`.

Với monorepo, cần xác định rõ thư mục làm việc trong CI để pipeline dùng đúng lock file. Một lỗi phổ biến là chạy init ở root repository trong khi cấu hình thực tế nằm ở thư mục con, dẫn đến lock file được tạo hoặc cập nhật ở sai vị trí.

## 19. Những thay đổi lock file cần được reviewer chú ý

Khi xem pull request, không nên chỉ xác nhận file có mặt. Hãy đọc nội dung diff và đặt câu hỏi:

- Provider nào được thêm hoặc xóa? Thay đổi source address có chủ đích không?
- Version mới có nằm trong constraint và có tương thích với child module không?
- Có phải thay đổi do `-upgrade` ngoài phạm vi dự kiến không?
- Hash mới được thêm vì hỗ trợ nền tảng nào?
- Có hash bị xóa không, và lý do là gì?
- Các checksum có được tạo từ registry/mirror đáng tin cậy không?
- Pipeline có chạy init ở chế độ readonly sau khi commit không?
- Plan và kiểm thử có phản ánh version mới không?

Một pull request chỉ thêm checksum cho `darwin_arm64` có thể là thay đổi hỗ trợ máy Mac ARM. Một pull request thay provider version, source address và nhiều hash cùng lúc cần review kỹ hơn vì phạm vi thay đổi lớn hơn.

## 20. Những nhầm lẫn thường gặp

**"Version constraint đã khóa chính xác provider version."** Không đúng. Constraint xác định khoảng phiên bản được phép; lock file ghi phiên bản cụ thể đã chọn.

**"Lock file chỉ lưu version, không quan tâm package."** Không đúng. Nó lưu checksum để xác minh package provider.

**"Một provider version chỉ có một checksum."** Không đúng. Các package theo OS/architecture có thể có checksum khác nhau; lock entry có thể chứa nhiều hash.

**"H1 và zh là hai provider version khác nhau."** Không đúng. Chúng là hai dạng checksum của package.

**"Chạy init luôn nâng cấp provider lên bản mới nhất."** Không đúng. Init thông thường thường giữ phiên bản đã khóa nếu nó còn thỏa constraint; dùng `-upgrade` để chủ động xem xét nâng cấp.

**"Lock file cũng khóa module version và Terraform CLI."** Không đúng. File này theo dõi provider dependencies. Module và Terraform CLI cần cơ chế quản lý phiên bản riêng.

**"State lock và dependency lock file là một cơ chế."** Không đúng. Một cơ chế khóa lựa chọn provider; cơ chế kia điều phối ghi state đồng thời.

**"Có thể sửa checksum bằng tay khi init báo lỗi."** Không nên. Hãy xác minh nguồn package và tạo checksum từ chuỗi tin cậy.

**"Không cần commit lock file vì máy khác có thể tự chạy init."** Điều đó làm các máy có thể chọn dependency khác nhau và giảm tính tái lập của quy trình triển khai.

## 21. Quy trình thực hành

Giả sử root module đang dùng AWS provider với constraint `~> 5.0`. Nhóm muốn khóa lựa chọn hiện tại, bổ sung checksum cho các nền tảng được hỗ trợ và bảo đảm CI không tự thay đổi lock file.

Thực hiện trong branch làm việc:

```bash
# Khởi tạo dependency và tạo/cập nhật lock file.
terraform init

# Bổ sung checksum cho các nền tảng của nhóm.
terraform providers lock \
  -platform=linux_amd64 \
  -platform=darwin_arm64 \
  -platform=windows_amd64

# Kiểm tra provider được yêu cầu và diff lock file.
terraform providers
git diff -- .terraform.lock.hcl
```

Sau khi review và commit lock file, pipeline CI có thể chạy:

```bash
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
```

Nếu CI báo cần cập nhật lock file, nhóm kiểm tra lý do, chạy lệnh tạo/cập nhật trong branch phù hợp, review diff và commit kết quả. Không để job triển khai tự ý nâng cấp dependency.

## 22. Checklist quản lý provider lock file

- [ ] Mỗi root module có lock file được tạo từ cấu hình thực tế.
- [ ] `.terraform.lock.hcl` được commit vào version control.
- [ ] `.terraform/` và state cục bộ không bị commit nhầm.
- [ ] Provider source address và version constraint rõ ràng.
- [ ] Phiên bản đã khóa đáp ứng tất cả constraint trong cây module.
- [ ] Checksum được lấy từ nguồn phân phối đáng tin cậy.
- [ ] Lock file có checksum cho các nền tảng developer/CI cần dùng.
- [ ] Nâng cấp provider được thực hiện trong thay đổi riêng và có review.
- [ ] CI dùng `terraform init -lockfile=readonly` khi triển khai.
- [ ] Module version và Terraform CLI được quản lý bằng cơ chế riêng.
- [ ] Có quy trình rollback xem xét khả năng tương thích state.
- [ ] Lock file diff được kiểm tra trước khi merge.

## 23. Tự kiểm tra mức độ hiểu bài

1. Version constraint và phiên bản trong `.terraform.lock.hcl` khác nhau thế nào?
2. Vì sao lock file lưu checksum bên cạnh version?
3. Phân biệt checksum `h1:` và `zh:`.
4. Vì sao một provider version có thể có nhiều checksum?
5. `terraform init` và `terraform init -upgrade` khác nhau thế nào?
6. `terraform providers lock -platform=...` giải quyết vấn đề gì?
7. Vì sao lock file cần được commit vào Git?
8. `-lockfile=readonly` giúp CI bảo đảm điều gì?
9. Vì sao lock file không khóa module version hoặc Terraform CLI?
10. Cần kiểm tra điều gì trước khi rollback provider sau khi state đã được ghi bởi phiên bản mới?

Khi trả lời được các câu hỏi này, người học có thể đọc lock file, giải thích lựa chọn provider và checksum, chuẩn bị môi trường nhiều nền tảng, review nâng cấp dependency và tổ chức CI/CD sử dụng đúng provider version đã được phê duyệt.
