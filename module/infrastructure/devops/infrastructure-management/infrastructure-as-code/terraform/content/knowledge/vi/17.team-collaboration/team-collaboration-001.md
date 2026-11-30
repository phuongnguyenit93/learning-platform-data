# Thiết lập kho Git cho cấu hình Terraform và quy tắc đóng góp

Một kho Git dành cho Terraform cần giúp cả nhóm hiểu cấu hình nào quản lý hạ tầng nào, ai chịu trách nhiệm review và cách một thay đổi đi từ máy phát triển đến môi trường triển khai. Cấu trúc repository, quy ước nhánh, cách lưu dependency và quy trình pull request đều ảnh hưởng trực tiếp đến độ an toàn của state và hạ tầng.

Khác với mã ứng dụng thông thường, một thay đổi Terraform có thể tạo, thay thế hoặc xóa tài nguyên thật. Vì vậy, đóng góp vào repository phải gắn với việc review plan, kiểm soát quyền apply, bảo vệ state và bí mật, cũng như phối hợp giữa các nhóm cùng sử dụng tài nguyên.

Bài học này hướng dẫn thiết lập repository Terraform, tổ chức root module và reusable module, xây dựng quy tắc Git và pull request, phân công review, bảo vệ dữ liệu nhạy cảm và tích hợp kiểm tra tự động.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Thiết kế cấu trúc repository để phân biệt root module, reusable module và ví dụ.
- Chọn cách tổ chức cấu hình theo môi trường và state boundary.
- Thiết lập `.gitignore` phù hợp mà vẫn quản lý provider lock file.
- Áp dụng quy tắc branch, commit và pull request cho thay đổi Terraform.
- Xác định nội dung cần review trong plan trước khi chấp thuận.
- Phân công ownership bằng CODEOWNERS hoặc quy tắc bảo vệ nhánh.
- Bảo vệ state, plan, tfvars và credentials khỏi bị commit hoặc lộ trong log.
- Tích hợp fmt, init, validate, plan và approval vào CI/CD.
- Phối hợp khi thay đổi module, state ownership hoặc tài nguyên dùng chung.
- Xử lý rollback, drift và hotfix theo quy trình có kiểm soát.

## 2. Nguyên tắc thiết kế repository Terraform

### 2.1. Phân biệt root module và reusable module

Root module là cấu hình tại thư mục mà nhóm chạy Terraform. Nó thường xác định backend, provider, input values, module calls và state của một phạm vi triển khai cụ thể.

Reusable module là cấu hình được gọi từ một root module hoặc module khác thông qua `module` block. Module dùng chung thường cung cấp interface ổn định qua variables và outputs; nó không nên tự quyết định backend của root module gọi nó.

Ví dụ cấu trúc:

```text
infrastructure/
  environments/
    dev/
      main.tf
      providers.tf
      backend.tf
      variables.tf
      outputs.tf
      terraform.tfvars
    prod/
      main.tf
      providers.tf
      backend.tf
      variables.tf
      outputs.tf
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
    application/
      main.tf
      variables.tf
      outputs.tf
  examples/
    network-basic/
      main.tf
  .gitignore
  README.md
```

Trong ví dụ, `environments/dev` và `environments/prod` là hai root module độc lập, có thể dùng backend key hoặc workspace riêng. `modules/network` và `modules/application` là module dùng lại. `examples/network-basic` là root module minh họa để người dùng thử module.

Không bắt buộc repository nào cũng phải có cấu trúc này. Chọn cách tổ chức phù hợp quy mô, quyền truy cập và vòng đời của hạ tầng; điều quan trọng là người đọc nhận biết được thư mục nào là root module và state nào sẽ bị tác động.

### 2.2. Xác định ranh giới state

Mỗi root module cần có ranh giới state và quyền sở hữu rõ ràng. Có thể tách theo môi trường, hệ thống, đội phụ trách hoặc vòng đời triển khai.

Ví dụ:

| Root module | Phạm vi quản lý | State boundary |
|---|---|---|
| `environments/dev` | Tài nguyên ứng dụng dev | State dev riêng |
| `environments/prod` | Tài nguyên ứng dụng production | State prod riêng, quyền truy cập chặt hơn |
| `platform/network` | VPC và mạng dùng chung | State platform-network |
| `platform/identity` | Role và policy nền tảng | State platform-identity |

Không chia state chỉ theo số lượng file. Chọn ranh giới sao cho các tài nguyên thường thay đổi cùng nhau, có cùng nhóm sở hữu và có thể được triển khai với cùng mức quyền.

Không để hai root module cùng khai báo resource để quản lý một đối tượng từ xa. Các stack khác nên tham chiếu qua output, data source hoặc giao diện chia sẻ được tài liệu hóa.

### 2.3. Tổ chức theo môi trường

Có hai kiểu phổ biến:

- **Thư mục root module riêng cho từng môi trường:** mỗi môi trường có backend, provider configuration, variables và state riêng. Cách này làm ranh giới triển khai rõ ràng.
- **Một root module dùng nhiều workspace:** có chung cấu trúc cấu hình và chọn state qua workspace. Cần kiểm soát chặt giá trị biến, backend và quyền truy cập giữa workspace.

Không dùng workspace để thay thế ranh giới bảo mật nếu các môi trường cần quyền truy cập, policy hoặc vòng đời khác nhau. Production thường cần kiểm soát quyền và phê duyệt độc lập với dev.

### 2.4. Không commit dữ liệu runtime

Repository nên chứa cấu hình có thể review và tái tạo. Các dữ liệu runtime như state, plan artifact, thư mục cache provider hoặc credential không phải source code.

File `.terraform.lock.hcl` là ngoại lệ quan trọng: đây là lock file provider dependency của root module, thường nên được commit để nhóm và CI dùng cùng lựa chọn provider đã kiểm tra. Không nhầm nó với thư mục `.terraform/` được tạo bởi `terraform init`.

## 3. Thiết lập `.gitignore`

### 3.1. Những file và thư mục cần loại khỏi Git

Một `.gitignore` cơ bản cho Terraform có thể gồm:

```gitignore
# Terraform working directory
.terraform/

# Local state and state backups
*.tfstate
*.tfstate.*

# Crash logs
crash.log
crash.*.log

# Saved plan files
*.tfplan
*.plan

# Local override files
override.tf
override.tf.json
*_override.tf
*_override.tf.json

# Variable files that may contain secrets
secret.tfvars
secrets.tfvars
*.secret.tfvars

# Local CLI configuration
.terraformrc
terraform.rc
```

Danh sách trên là điểm khởi đầu. Điều chỉnh theo quy ước repository và kiểm tra các pattern để không vô tình loại bỏ file cấu hình cần review.

### 3.2. Không bỏ qua provider lock file

Không thêm `.terraform.lock.hcl` vào `.gitignore` một cách mặc định. Root module nên commit lock file để ghi nhận phiên bản provider đã chọn và checksum. Khi nâng provider, review diff lock file cùng plan.

Lock file được quản lý theo root module. Các root module độc lập có thể có lock file riêng vì chúng có dependency graph và yêu cầu provider khác nhau. Với module dùng chung được gọi như child module, người tiêu dùng thường khóa provider trong root module của họ.

### 3.3. Xử lý tfvars

Không phải mọi file `.tfvars` đều chứa bí mật. File chỉ có giá trị cấu hình không nhạy cảm có thể được version control nếu nhóm muốn review input theo môi trường. File chứa password, token, private key hoặc dữ liệu nhạy cảm phải được giữ ngoài Git và lấy từ secret manager hoặc cơ chế CI an toàn.

Có thể dùng file mẫu không có secret:

```hcl
# terraform.tfvars.example
project_name = "orders"
environment  = "dev"
aws_region   = "ap-southeast-1"
```

README cần hướng dẫn sao chép file mẫu và cung cấp secret qua nguồn phù hợp. Không đặt giá trị giả trông giống secret thật trong repository.

### 3.4. Nếu file nhạy cảm đã bị commit

Xóa file khỏi commit mới không làm bí mật biến mất khỏi lịch sử Git. Cần thu hồi hoặc rotate credential, đánh giá phạm vi truy cập, xử lý lịch sử repository theo quy trình bảo mật và kiểm tra bản sao hoặc artifact đã được tạo.

Không chỉ dựa vào `.gitignore`: file đã được Git theo dõi vẫn tiếp tục được theo dõi sau khi thêm pattern. Kiểm tra trạng thái bằng `git status` và xử lý file đã track theo quy trình của nhóm.

## 4. Quản lý phiên bản Terraform và provider

### 4.1. Ràng buộc phiên bản Terraform

Root module nên khai báo phiên bản Terraform tối thiểu và phạm vi tương thích đã được kiểm thử:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Đây là ví dụ minh họa; chọn constraint phù hợp với các tính năng HCL, import block, test hoặc provider mà module đang dùng. CI và máy phát triển cần chạy phiên bản Terraform tương thích.

### 4.2. Commit và review `.terraform.lock.hcl`

Lock file ghi lại lựa chọn phiên bản provider cùng checksum đã xác minh. Commit file này giúp những lần init sau không tự chọn provider mới ngoài dự kiến trong phạm vi constraint.

Khi chủ động nâng provider:

1. Tạo branch riêng cho nâng cấp.
2. Cập nhật constraint nếu cần.
3. Chạy `terraform init -upgrade` trong root module liên quan.
4. Review thay đổi `.terraform.lock.hcl`.
5. Chạy fmt, validate và plan.
6. Đọc release notes và xác nhận các thay đổi hành vi.

Không chạy `init -upgrade` trong mọi pipeline một cách tự động nếu mục tiêu của pipeline là tái lập đúng dependency đã được review.

### 4.3. Pin module source

Module lấy từ registry hoặc Git cần có version hoặc revision ổn định theo chính sách nhóm. Ví dụ:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "application"
  cidr = "10.40.0.0/16"
}
```

Với module Git, có thể tham chiếu tag hoặc commit cụ thể. Tránh để production phụ thuộc vào nhánh thay đổi liên tục nếu không có quy trình kiểm soát tương ứng.

## 5. Quy tắc branch và commit

### 5.1. Dùng branch ngắn hạn

Mỗi thay đổi nên được thực hiện trên branch ngắn hạn, có mục tiêu rõ ràng. Ví dụ:

```text
feature/add-private-subnets
fix/iam-policy-scope
chore/upgrade-aws-provider
refactor/network-module-addresses
hotfix/prod-security-rule
```

Branch ngắn hạn giúp giảm xung đột và giảm thời gian cấu hình lệch khỏi nhánh chính. Trước khi mở pull request, đồng bộ branch với nhánh đích và chạy lại các bước kiểm tra.

### 5.2. Commit nhỏ và mô tả mục đích

Mỗi commit nên thể hiện một nhóm thay đổi liên quan. Ví dụ:

```text
feat(network): add private application subnets
fix(iam): restrict artifact bucket permissions
chore(terraform): pin aws provider version
refactor(state): move network resource addresses
```

Commit message cần nêu phạm vi và mục đích. Với thay đổi state hoặc replacement, mô tả lý do và cách migration trong pull request thay vì chỉ ghi “update terraform”.

### 5.3. Không gộp thay đổi không liên quan

Tách nâng provider, thay đổi kiến trúc mạng, sửa policy và format toàn repository thành các pull request riêng khi có thể. Review tập trung hơn và dễ xác định nguyên nhân nếu plan xuất hiện thay đổi ngoài dự kiến.

Nếu formatter tạo ra diff lớn do thay phiên bản CLI, cân nhắc một commit format riêng để người review phân biệt thay đổi trình bày với thay đổi hạ tầng.

## 6. Quy trình pull request cho Terraform

### 6.1. Nội dung pull request

Một pull request nên cung cấp đủ thông tin để reviewer hiểu tác động trước khi đọc plan:

- Mục tiêu và bối cảnh của thay đổi.
- Root module, môi trường và state có thể bị ảnh hưởng.
- Tài nguyên mới, thay đổi, replacement hoặc destroy dự kiến.
- Thay đổi provider/module version hoặc backend nếu có.
- Migration state, import, moved block hoặc thay đổi resource address.
- Tác động đến bảo mật, dữ liệu, downtime, chi phí và quota.
- Cách kiểm tra và cách khôi phục nếu triển khai thất bại.

### 6.2. Ví dụ mẫu mô tả pull request

```markdown
## Mục tiêu
Mô tả vấn đề và kết quả mong muốn.

## Phạm vi
- Root module / môi trường:
- Backend / workspace:
- Resource hoặc module liên quan:

## Thay đổi dự kiến
- Create:
- Update:
- Replace:
- Destroy:

## Kiểm tra
- [ ] terraform fmt -check
- [ ] terraform validate
- [ ] terraform plan đã được review
- [ ] Đã kiểm tra bảo mật và chi phí

## Vận hành
- Rủi ro và downtime:
- Migration hoặc state operation:
- Backup / rollback:

## Reviewer
- Nhóm hoặc CODEOWNER:
```

Điền các mục liên quan; không để reviewer phải suy đoán root module hoặc state sẽ bị tác động.

### 6.3. Đính kèm plan an toàn

Plan là bằng chứng quan trọng để review hành động Terraform. CI có thể lưu plan như artifact có kiểm soát hoặc hiển thị phần tóm tắt đã loại bỏ dữ liệu nhạy cảm.

Plan file và kết quả `terraform show -json` có thể chứa secret hoặc dữ liệu nhạy cảm. Không commit chúng vào Git, không đăng công khai vào pull request và không lưu artifact vô thời hạn. Giới hạn quyền tải, thời gian lưu và quyền truy cập log.

Nếu quy trình dùng saved plan, cần apply đúng plan đã review và bảo đảm plan còn hợp lệ. Khi state hoặc cấu hình thay đổi làm plan cũ lỗi thời, tạo plan mới và review lại thay vì cố áp dụng artifact cũ.

### 6.4. Không xem số lượng thay đổi là đủ

Reviewer cần đọc từng resource có hành động. Một plan có “1 to destroy” vẫn có thể xóa database quan trọng; một plan có nhiều update có thể thay đổi policy trên diện rộng.

Ưu tiên kiểm tra:

- `-/+` hoặc `+/-` replacement và lý do `forces replacement`.
- Resource bị destroy và dữ liệu phụ thuộc.
- IAM, security group, route, firewall và network exposure.
- Encryption, backup, retention và logging.
- Tags, cost, quota và region.
- Provider defaults, data source và giá trị `known after apply`.

## 7. Quy tắc review và phân quyền

### 7.1. CODEOWNERS

Có thể dùng CODEOWNERS để yêu cầu nhóm phụ trách review các khu vực nhạy cảm:

```text
# .github/CODEOWNERS
/environments/prod/       @platform-operations
/modules/network/         @network-team
/modules/identity/        @security-team
/.github/workflows/       @devops-platform
```

Đường dẫn và tên nhóm trong ví dụ cần thay bằng nhóm thật của repository. Kết hợp CODEOWNERS với branch protection để yêu cầu approval trước khi merge; chỉ có file CODEOWNERS mà không bật quy tắc bảo vệ nhánh thì chưa đảm bảo review bắt buộc.

### 7.2. Phân tách quyền plan và apply

Có thể cấp quyền đọc state và tạo plan cho CI hoặc reviewer, còn quyền apply được giới hạn cho pipeline triển khai đã được phê duyệt. Production nên có approval hoặc environment protection theo chính sách tổ chức.

Không dùng chung credential toàn quyền cho mọi contributor. Dùng identity riêng cho CI, quyền tối thiểu theo root module và môi trường, đồng thời kiểm tra audit log của backend và nền tảng cloud.

### 7.3. Bảo vệ nhánh chính

Quy tắc thường áp dụng:

- Chặn push trực tiếp vào `main` hoặc nhánh triển khai được bảo vệ.
- Yêu cầu pull request và số lượng approval phù hợp.
- Yêu cầu CODEOWNER review cho vùng nhạy cảm.
- Yêu cầu CI checks bắt buộc thành công.
- Yêu cầu cập nhật branch trước merge khi có xung đột hoặc thay đổi nền.
- Giới hạn người có quyền bypass branch protection.

Với production, có thể yêu cầu approval độc lập trước apply ngay cả sau khi pull request đã merge.

## 8. CI checks cho repository Terraform

### 8.1. Các lớp kiểm tra

| Bước | Mục đích | Yêu cầu thường gặp |
|---|---|---|
| `terraform fmt -check` | Kiểm tra định dạng | Không cần cloud credentials |
| `terraform init -backend=false` | Cài provider và module | Cần truy cập registry hoặc nguồn module |
| `terraform validate` | Kiểm tra cú pháp và cấu trúc | Cần working directory đã init |
| Static/security scan | Tìm cấu hình rủi ro theo policy | Chọn công cụ và quy tắc của tổ chức |
| `terraform plan` | Tính thay đổi dự kiến với state và provider | Cần backend, credentials và quyền đọc phù hợp |
| Approval/apply | Triển khai thay đổi | Quyền ghi, approval và state lock |

Fmt và validate không chứng minh plan an toàn. Plan cũng không thay thế review của con người cho thay đổi có rủi ro cao.

### 8.2. Chạy checks theo từng root module

`terraform fmt -recursive` có thể định dạng file trong cây thư mục. Nhưng `terraform validate` cần được chạy trong từng root module độc lập sau khi init. CI cần biết thư mục nào là root module và kiểm tra từng thư mục đó.

Ví dụ cho một root module:

```bash
terraform fmt -check -diff -recursive
terraform -chdir=environments/dev init -backend=false
terraform -chdir=environments/dev validate
```

Lặp lại init/validate cho các root module khác như `environments/prod` hoặc `examples/minimal`. Với root module production, bước plan cần dùng backend thật và quyền phù hợp; không dùng `-backend=false` nếu mục tiêu là kiểm tra trạng thái production.

### 8.3. Ma trận CI

Với nhiều root module, có thể cấu hình ma trận CI để chạy validate song song cho từng thư mục. Mỗi job nên:

1. Checkout cùng commit.
2. Cài cùng phiên bản Terraform đã ghim.
3. Chạy fmt check trên phạm vi repository hoặc thư mục được chọn.
4. Init riêng root module với backend phù hợp cho loại kiểm tra.
5. Validate và lưu log không chứa secret.

Không chạy plan/apply đồng thời trên cùng backend/workspace nếu chưa có cơ chế locking và điều phối. State lock bảo vệ thao tác ghi state, còn CI concurrency group giúp giảm các job cạnh tranh cùng môi trường.

### 8.4. Apply sau khi merge

Một quy trình triển khai có kiểm soát thường tạo plan cho commit đã merge, lưu artifact có quyền truy cập giới hạn, hiển thị tóm tắt và yêu cầu approval cho môi trường nhạy cảm. Sau approval, pipeline apply đúng plan còn hợp lệ.

Nếu có thay đổi state hoặc một pipeline khác đã apply kể từ lúc tạo plan, Terraform có thể từ chối plan cũ. Tạo plan mới và lặp lại review/approval theo chính sách thay vì bỏ qua lỗi.

## 9. Phối hợp khi nhiều người cùng làm Terraform

### 9.1. Tránh nhiều người apply cùng state

Backend locking giúp ngăn nhiều tiến trình ghi cùng một state đồng thời, nhưng không thay thế việc phối hợp. Một người có thể đang sửa cấu hình, trong khi pipeline khác đã apply commit mới. Cần thông báo thay đổi đang triển khai và đảm bảo plan được tạo từ đúng commit.

Không dùng `-lock=false` để tránh phải chờ state lock trong quy trình bình thường. Nếu lock tồn tại lâu bất thường, xác minh tiến trình và làm theo hướng dẫn backend trước khi can thiệp.

### 9.2. Chia sẻ tài nguyên dùng chung

Khi nhiều nhóm dùng chung VPC, cluster, DNS zone hoặc IAM role, chỉ định một nhóm và một state chịu trách nhiệm quản lý resource nền tảng. Nhóm tiêu thụ dùng output, data source hoặc contract được tài liệu hóa.

Quy trình đóng góp vào tài nguyên dùng chung cần chỉ rõ reviewer của nhóm sở hữu, tác động đến consumer và thời điểm triển khai. Không import cùng một đối tượng vào state của từng nhóm.

### 9.3. Thay đổi module dùng chung

Khi sửa reusable module, kiểm tra các ví dụ và root module tiêu thụ trong phạm vi repository. Nếu module được dùng qua registry hoặc Git ở nhiều repository, cần phát hành version mới và cập nhật consumer theo kế hoạch.

Thay đổi input/output có thể phá vỡ tương thích. Ghi rõ variable mới, default, output thay đổi, moved block và phiên bản module yêu cầu. Không thay đổi ý nghĩa output chỉ vì implementation nội bộ được refactor.

### 9.4. State migration và import

Các thay đổi như `moved` block, import, `state mv`, `state rm` hoặc chuyển ownership giữa hai state cần được mô tả riêng trong pull request. Xác định state nguồn/đích, remote ID, backup, cửa sổ đóng băng apply và kế hoạch xác minh.

Khi chuyển giữa hai state độc lập, locking của một state không khóa state còn lại. Phối hợp để không có pipeline hoặc người dùng ghi vào hai state trong lúc bàn giao.

## 10. Rollback, hotfix và drift

### 10.1. Revert Git không tự hoàn tác hạ tầng

Revert commit chỉ thay đổi source code trong Git. Nó không tự gọi provider để khôi phục hạ tầng đã được apply. Sau revert, cần tạo plan mới và review hành động Terraform muốn thực hiện.

Ví dụ, nếu một commit đổi instance type đã được apply, revert commit có thể làm plan đề xuất đổi lại instance type cũ. Hành động thực tế còn phụ thuộc provider và trạng thái hiện tại.

Không dùng force push để “rollback” cấu hình đã triển khai trên nhánh chính. Tạo revert commit hoặc hotfix có review để lịch sử và quyết định vận hành được ghi lại.

### 10.2. Hotfix production

Hotfix có thể cần quy trình rút gọn khi có sự cố, nhưng vẫn phải giữ thông tin về người phê duyệt, plan, phạm vi state và cách đồng bộ lại Git. Nếu thay đổi trực tiếp ngoài Terraform, ghi nhận drift và tạo thay đổi cấu hình tương ứng sau khi dịch vụ ổn định.

Không để một hotfix thủ công trở thành trạng thái không được ghi lại. Lần plan tiếp theo có thể đề xuất ghi đè thay đổi đó.

### 10.3. Phát hiện drift

Định kỳ tạo plan hoặc refresh-only plan theo chính sách vận hành để phát hiện thay đổi ngoài Terraform. Phân loại drift thành:

- Thay đổi hợp lệ được phê duyệt và cần cập nhật vào HCL.
- Thay đổi tạm thời cần khôi phục về cấu hình mong muốn.
- Thay đổi do hệ thống khác được giao quản lý thuộc tính cụ thể.
- Thay đổi ngoài ý muốn cần điều tra bảo mật hoặc sự cố.

Không tự động apply mọi drift mà chưa hiểu nguyên nhân, đặc biệt với database, network policy, IAM và resource có dữ liệu.

## 11. Tài liệu cần có trong repository

README của repository nên giúp contributor bắt đầu mà không cần suy đoán:

- Mục đích repository và phạm vi hạ tầng.
- Danh sách root module và môi trường.
- State boundary, backend và workspace naming convention; không ghi credential.
- Phiên bản Terraform CLI và cách cài đặt.
- Cách init, fmt, validate và tạo plan.
- Cách cung cấp input và secret an toàn.
- Quy trình branch, commit, pull request và approval.
- Nhóm CODEOWNER và người liên hệ khi thay đổi tài nguyên dùng chung.
- Quy trình import, state migration, hotfix và rollback.
- Chính sách artifact, log và dữ liệu nhạy cảm.

Ví dụ phần hướng dẫn lệnh trong README:

```bash
# Chạy từ repository root
terraform fmt -check -diff -recursive

# Kiểm tra một root module
terraform -chdir=environments/dev init -backend=false
terraform -chdir=environments/dev validate

# Tạo plan trong môi trường đã cấu hình backend và credentials
terraform -chdir=environments/dev plan -out=dev.tfplan
```

README nên nêu rõ lệnh nào chỉ kiểm tra tĩnh và lệnh nào truy cập backend hoặc cloud API. Không để người mới chạy nhầm apply trên production.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Không phân biệt root module và reusable module | Init/validate/plan sai thư mục hoặc state | Ghi rõ từng root module trong README |
| Commit `.terraform/` hoặc state | Repository chứa cache hoặc dữ liệu nhạy cảm | Dùng `.gitignore` và kiểm tra staged files |
| Ignore `.terraform.lock.hcl` | Máy và CI có thể chọn provider khác nhau | Commit lock file của từng root module |
| Commit secret trong tfvars | Bí mật có thể tồn tại trong lịch sử Git | Dùng secret manager và rotate nếu đã lộ |
| Chỉ review HCL, bỏ qua plan | Không thấy replacement, destroy hoặc diff lan rộng | Bắt buộc review plan phù hợp |
| Merge trực tiếp vào nhánh chính | Bỏ qua approval và CI | Bật branch protection |
| Dùng credential toàn quyền cho mọi contributor | Tăng phạm vi tác động khi credential bị lộ | Dùng identity riêng và quyền tối thiểu |
| Nhiều root module quản lý cùng đối tượng | State xung đột và thao tác xóa ngoài dự kiến | Chỉ định một state sở hữu |
| Chạy init -upgrade trong mọi CI job | Dependency có thể đổi ngoài kế hoạch | Chỉ nâng cấp trong pull request riêng |
| Nghĩ revert Git sẽ hoàn tác apply | Hạ tầng vẫn ở trạng thái đã triển khai | Tạo plan mới để đánh giá hành động khôi phục |
| Apply đồng thời cùng state | Job cạnh tranh hoặc kế hoạch lỗi thời | Locking và CI concurrency theo state/workspace |

## 13. Quy trình đóng góp chuẩn

1. Đọc README, xác định root module, môi trường và state bị ảnh hưởng.
2. Tạo branch ngắn hạn với tên thể hiện mục tiêu.
3. Sửa cấu hình và cập nhật tài liệu hoặc ví dụ liên quan.
4. Chạy `terraform fmt` và review diff.
5. Chạy init/validate cho từng root module cần kiểm tra.
6. Tạo plan trong môi trường phù hợp; lưu artifact theo chính sách bảo mật.
7. Viết pull request nêu phạm vi, hành động, rủi ro và cách khôi phục.
8. Nhận review từ CODEOWNER và nhóm chịu trách nhiệm tài nguyên liên quan.
9. Chờ CI và approval bắt buộc thành công trước khi merge.
10. Pipeline triển khai tạo hoặc xác minh plan, yêu cầu approval và apply theo quyền được cấp.
11. Xác minh hạ tầng sau apply, theo dõi drift và cập nhật tài liệu nếu cần.

## 14. Checklist review repository và pull request

- [ ] Cấu trúc repository phân biệt rõ root module, reusable module và examples.
- [ ] Mỗi root module có backend/workspace và state boundary rõ ràng.
- [ ] Không có hai state cùng sở hữu một đối tượng từ xa.
- [ ] `.gitignore` loại cache, state, plan và file local có thể chứa secret.
- [ ] `.terraform.lock.hcl` của root module được commit và review.
- [ ] Không có credential hoặc secret trong file, commit, log hay artifact.
- [ ] Terraform/provider/module versions được ràng buộc và nâng cấp có kiểm soát.
- [ ] Branch và commit message nêu rõ mục đích thay đổi.
- [ ] Pull request mô tả root module, môi trường, state và hành động dự kiến.
- [ ] Plan được review, đặc biệt replacement, destroy và thay đổi bảo mật.
- [ ] CODEOWNERS và branch protection yêu cầu đúng người review.
- [ ] CI chạy fmt, init và validate cho từng root module liên quan.
- [ ] Plan/apply dùng đúng backend, identity, locking và concurrency controls.
- [ ] Production apply có approval và audit trail.
- [ ] State migration, import và hotfix có kế hoạch riêng.
- [ ] README mô tả cách đóng góp và vận hành an toàn.

## 15. Câu hỏi tự đánh giá

1. Root module khác reusable module ở vai trò nào trong repository?
2. Vì sao mỗi root module cần state boundary rõ ràng?
3. Những file Terraform nào nên ignore và vì sao `.terraform.lock.hcl` cần được commit?
4. Có phải mọi file tfvars đều cần bỏ khỏi Git không? Hãy giải thích cách phân biệt.
5. Một pull request Terraform cần mô tả những thông tin gì để reviewer đánh giá được rủi ro?
6. CODEOWNERS và branch protection phối hợp như thế nào?
7. Vì sao plan artifact cần được bảo vệ như dữ liệu nhạy cảm?
8. Vì sao CI cần init/validate riêng từng root module?
9. Revert commit có tự động khôi phục hạ tầng đã apply không?
10. Làm thế nào để phối hợp chuyển ownership giữa hai Terraform state?

Người học sẵn sàng cộng tác trên repository Terraform khi có thể tổ chức root module và state rõ ràng, đóng góp qua pull request có plan được review, bảo vệ state và secret, đồng thời phối hợp được với nhóm sở hữu tài nguyên trong suốt vòng đời thay đổi.
