# Tách mã cấu hình khỏi bí mật, tệp trạng thái và dữ liệu sinh ra

Infrastructure as Code (IaC) biến cấu hình hạ tầng thành mã có thể quản lý phiên bản, rà soát và tái sử dụng. Tuy nhiên, một thư mục làm việc IaC thường chứa nhiều loại dữ liệu với mục đích và mức độ nhạy cảm khác nhau: mã nguồn mô tả trạng thái mong muốn, thông tin xác thực, state phản ánh các tài nguyên đã quản lý, tệp kế hoạch, cache provider, log và các dữ liệu được sinh trong quá trình chạy.

Nếu đưa tất cả vào cùng một kho mã nguồn, nhóm có thể vô tình công khai bí mật, ghi đè state, commit dữ liệu tạm thời hoặc làm repository phình to. Nếu tách chúng theo ranh giới rõ ràng, nhóm vẫn có thể tái tạo quy trình triển khai mà không phải lưu mọi dữ liệu vận hành trong Git.

Nguyên tắc tổ chức là giữ mã và cấu hình không nhạy cảm trong hệ thống kiểm soát phiên bản; đưa bí mật vào hệ thống quản lý bí mật; lưu state trong backend có kiểm soát truy cập; quản lý tệp kế hoạch, log và dữ liệu sinh ra theo vòng đời riêng. Mỗi loại dữ liệu cần có chủ sở hữu, quyền truy cập, thời hạn lưu và cách khôi phục phù hợp.

## 1. Phân biệt các loại dữ liệu trong dự án IaC

Trước khi thiết kế cấu trúc thư mục, cần biết từng loại dữ liệu dùng để làm gì.

| Loại dữ liệu | Ví dụ | Vai trò | Nơi lưu phù hợp |
|---|---|---|---|
| Mã nguồn IaC | `.tf`, `.tf.json`, module, template | Mô tả tài nguyên và trạng thái mong muốn | Git repository |
| Cấu hình không nhạy cảm | Tên môi trường, region, CIDR, kích thước máy | Cung cấp giá trị triển khai có thể rà soát | Git hoặc kho cấu hình được quản lý |
| Bí mật và credential | Password, token, private key, access key | Xác thực và truy cập dịch vụ | Secret manager hoặc kho bí mật CI/CD |
| State | `terraform.tfstate`, state remote | Ánh xạ địa chỉ resource với tài nguyên thực tế | Backend state có bảo vệ |
| Tệp kế hoạch | `*.tfplan` | Ghi lại thay đổi đã được tính toán để review/apply | Artifact store hạn chế quyền và thời hạn |
| Cache và dependency tải về | `.terraform/`, plugin đã tải | Phục vụ quá trình khởi tạo và thực thi | Cache của runner hoặc thư mục làm việc |
| Dữ liệu sinh ra | Rendered config, manifest, file tạm | Kết quả của generator hoặc pipeline | Thư mục build/artifact riêng |
| Log và báo cáo | Log CLI, kiểm tra policy, kết quả test | Chẩn đoán, kiểm toán và truy vết | Hệ thống log/artifact có kiểm soát |

Điểm quan trọng là không phải mọi tệp cấu hình đều là bí mật. Một tệp `prod.tfvars` chỉ chứa region, instance size và số lượng bản sao có thể được quản lý trong Git nếu chính sách của tổ chức cho phép. Tệp có password, token hoặc dữ liệu nhạy cảm cần được đưa ra khỏi repository. Ngược lại, state có thể chứa dữ liệu nhạy cảm dù phần lớn cấu hình nguồn không chứa bí mật.

## 2. Tổ chức cấu trúc thư mục

Một cấu trúc rõ ràng giúp người phát triển nhận biết mã nào được review, dữ liệu nào được sinh và thành phần nào được lưu ở hệ thống khác. Ví dụ:

```text
infrastructure/
  modules/
    network/
    application/
    database/
  environments/
    dev/
      main.tf
      variables.tf
      outputs.tf
      dev.tfvars
    staging/
      main.tf
      variables.tf
      outputs.tf
      staging.tfvars
    production/
      main.tf
      variables.tf
      outputs.tf
      production.tfvars
  scripts/
    validate.sh
  policies/
  docs/
  .gitignore
  .terraform.lock.hcl
```

Trong ví dụ này:

- `modules/` chứa các thành phần IaC có giao diện đầu vào/đầu ra rõ ràng.
- `environments/` chứa cấu hình gốc hoặc bộ giá trị không nhạy cảm cho từng môi trường.
- `scripts/` chứa các tiện ích kiểm tra hoặc điều phối được quản lý phiên bản.
- `policies/` chứa chính sách kiểm tra cấu hình nếu nhóm sử dụng policy as code.
- `docs/` chứa hướng dẫn triển khai, quy ước và tài liệu vận hành.
- `.terraform.lock.hcl` ghi nhận lựa chọn phiên bản provider của Terraform và thường cần được commit để các lần khởi tạo dùng phiên bản đã được kiểm soát.

Không cần áp dụng nguyên xi cấu trúc này cho mọi dự án. Có thể tổ chức mỗi môi trường thành root module riêng, hoặc dùng một root module với các tệp biến. Điều quan trọng là người vận hành biết thư mục nào là working directory, state nào được sử dụng, và lệnh chạy đang nhắm đến môi trường nào.

Không lưu state, credential, cache hoặc file kế hoạch trong thư mục mã nguồn đã commit. Nếu công cụ tạo ra thư mục `generated/` hoặc `build/`, hãy xác định rõ đó là đầu ra tái tạo được hay dữ liệu cần lưu như artifact.

## 3. Giữ bí mật ngoài mã nguồn

Bí mật gồm dữ liệu cho phép truy cập hệ thống hoặc có thể gây hại nếu bị tiết lộ: mật khẩu database, API token, access key, private key, chứng chỉ riêng và thông tin xác thực dịch vụ.

Không nên ghi trực tiếp bí mật vào:

- Tệp `.tf` hoặc module được commit.
- Tệp `.tfvars` hoặc `.auto.tfvars` chứa giá trị bí mật.
- Tệp JSON/YAML được generator tạo ra rồi lưu trong repository.
- Lệnh shell, tham số dòng lệnh hoặc nội dung pull request.
- Log, output, ảnh chụp màn hình và báo cáo pipeline.

Nên lấy bí mật từ secret manager của nền tảng, dịch vụ quản lý bí mật của tổ chức hoặc kho bí mật tích hợp trong CI/CD. Runner có thể nhận bí mật tại thời điểm thực thi thông qua cơ chế được bảo vệ, sau đó cung cấp cho provider hoặc công cụ theo cách phù hợp.

Ví dụ Terraform khai báo một biến nhạy cảm:

```hcl
variable "database_password" {
  description = "Mật khẩu kết nối database"
  type        = string
  sensitive   = true
}
```

Biến có thể được cấp qua biến môi trường `TF_VAR_database_password` do hệ thống CI/CD thiết lập từ secret store. Ví dụ lệnh bên dưới chỉ minh họa cách Terraform nhận biến môi trường; không ghi giá trị bí mật trực tiếp vào lệnh:

```bash
terraform plan
```

`sensitive = true` giúp che giá trị trong một số output của Terraform, nhưng không tự bảo đảm bí mật không xuất hiện trong state, tệp kế hoạch, log debug hoặc dữ liệu do provider lưu lại. Vì vậy, cần bảo vệ cả những nơi có thể chứa giá trị sau khi công cụ xử lý.

Ưu tiên danh tính ngắn hạn, workload identity hoặc role gắn với runner thay cho access key dài hạn. Cấp quyền tối thiểu, giới hạn ai có thể đọc secret và xoay vòng credential khi có thay đổi nhân sự hoặc nghi ngờ lộ lọt.

## 4. Tách state khỏi repository

Terraform state ánh xạ địa chỉ resource trong cấu hình với đối tượng thực tế trên nền tảng. State có thể chứa ID, thuộc tính do provider trả về và dữ liệu nhạy cảm. Vì vậy, không nên commit `terraform.tfstate`, `terraform.tfstate.backup` hoặc các bản state vào Git.

Trong nhóm, nên sử dụng remote backend có các khả năng phù hợp:

- Mã hóa khi truyền và khi lưu.
- Xác thực và phân quyền theo nhóm hoặc workload identity.
- Khóa state để tránh nhiều tiến trình ghi đồng thời.
- Sao lưu hoặc versioning để hỗ trợ khôi phục.
- Nhật ký truy cập và thay đổi phục vụ kiểm toán.
- Phân tách state theo môi trường hoặc ranh giới sở hữu tài nguyên.

Ví dụ khai báo backend Terraform dùng dịch vụ lưu trữ từ xa:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-iac-state"
    key          = "production/application/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Đây là ví dụ cấu hình backend S3; bucket, quyền truy cập, mã hóa, versioning và cơ chế xác thực cần được thiết lập phù hợp trước khi sử dụng. Backend và khả năng khóa phụ thuộc phiên bản Terraform cùng backend cụ thể. Với backend khác, cấu hình và cơ chế locking có thể khác.

Không nên để state production và dev dùng chung một key hoặc một phạm vi quyền quá rộng. Tách state theo môi trường và phạm vi vòng đời giúp giới hạn tác động của một lần chạy. Quyền đọc state cũng cần được bảo vệ vì state có thể chứa dữ liệu nhạy cảm.

## 5. Tệp kế hoạch và dữ liệu sinh ra

Terraform có thể ghi kế hoạch vào tệp bằng `terraform plan -out=change.tfplan`. Tệp này hữu ích khi muốn áp dụng đúng kế hoạch đã được review:

```bash
terraform plan -out=change.tfplan
terraform show change.tfplan
terraform apply change.tfplan
```

Tuy nhiên, tệp kế hoạch có thể chứa dữ liệu nhạy cảm và thông tin về hạ tầng. Không nên commit nó vào Git hoặc gửi qua kênh chat không được bảo vệ. Nếu pipeline cần truyền kế hoạch giữa các job, hãy dùng artifact store có giới hạn quyền, mã hóa và thời hạn lưu ngắn; chỉ job được phép mới có thể tải và áp dụng.

Các dữ liệu sinh ra khác cũng cần được phân loại:

- **Cache provider/module:** có thể tái tạo bằng `terraform init`; thường không cần commit `.terraform/`.
- **Rendered configuration:** nếu được sinh từ template, cần quyết định có phải artifact phục vụ triển khai hay có thể tạo lại từ mã nguồn và đầu vào.
- **Log:** phục vụ điều tra, nhưng cần che bí mật, hạn chế quyền đọc và đặt thời hạn lưu.
- **Test output và báo cáo policy:** có thể lưu như artifact của pipeline để reviewer kiểm tra.
- **Tệp tạm và kết quả cục bộ:** cần được dọn dẹp theo chính sách runner để tránh lưu dữ liệu ngoài dự kiến.

Một nguyên tắc hữu ích là phải biết artifact được sinh từ commit nào, công cụ và phiên bản nào, bộ tham số nào, và ai có quyền sử dụng nó. Nếu không thể tái tạo đầu ra từ các đầu vào đã biết, cần xem xét lưu artifact cùng metadata và quy trình kiểm chứng.

## 6. Thiết lập `.gitignore` có chủ đích

`.gitignore` giúp tránh thêm nhầm các tệp cục bộ hoặc dữ liệu sinh ra vào Git. Với Terraform, có thể dùng các quy tắc như:

```gitignore
# Terraform working directory and downloaded providers
.terraform/

# Local state and backups
*.tfstate
*.tfstate.*

# Saved plans
*.tfplan
*.plan

# Variable files that may contain secrets
*.secret.tfvars
*.secret.tfvars.json
secrets.auto.tfvars

# Local CLI overrides
override.tf
override.tf.json
*_override.tf
*_override.tf.json

# Local crash and debug output
crash.log
crash.*.log
*.log

# Generated or temporary output
generated/
build/
tmp/
```

Danh sách trên là điểm bắt đầu, cần điều chỉnh theo dự án. Không nên bỏ qua tất cả tệp `.tfvars` một cách máy móc: các tệp chỉ chứa cấu hình không nhạy cảm có thể được commit để review và tái tạo môi trường. Cần đặt tên rõ cho tệp chứa bí mật và loại chúng khỏi Git.

Đặc biệt, không nên ignore `.terraform.lock.hcl` trong dự án Terraform thông thường. Tệp lock ghi nhận phiên bản provider đã chọn và checksum cần thiết để các lần khởi tạo nhất quán. Nó thường được quản lý trong Git. Thư mục `.terraform/` là dữ liệu làm việc được tải về và có thể tái tạo, nên không commit.

`.gitignore` chỉ ngăn các tệp chưa được theo dõi tự động được thêm vào. Nếu bí mật hoặc state đã được commit trước đó, thêm quy tắc ignore không xóa chúng khỏi lịch sử Git. Cần xử lý sự cố như một lần lộ dữ liệu: thu hồi hoặc xoay vòng bí mật, đánh giá phạm vi truy cập, làm sạch lịch sử nếu cần và kiểm tra các bản sao, fork hoặc artifact liên quan.

## 7. Quản lý tệp biến theo môi trường

Tệp biến giúp tách giá trị triển khai khỏi mã resource. Có thể lưu các giá trị không nhạy cảm theo môi trường trong Git:

```hcl
# production.tfvars: chỉ chứa giá trị không nhạy cảm
environment    = "production"
region         = "ap-southeast-1"
instance_count = 3
instance_type  = "m6i.large"
```

Các bí mật như database password hoặc token nên được lấy từ secret manager tại thời điểm chạy. Không đưa chúng vào `production.tfvars` chỉ vì tệp này đã được chọn cho production.

Trong CI/CD, pipeline nên chọn rõ bộ giá trị tương ứng với môi trường và kiểm tra rằng các biến bắt buộc đã có. Tránh để biến môi trường trên runner hoặc tệp tự động nạp cũ ghi đè giá trị ngoài ý muốn. Nên ghi nhận nguồn cấu hình và phiên bản đầu vào trong log triển khai, nhưng không ghi giá trị bí mật.

## 8. Kiểm tra repository trước khi commit

Trước khi tạo pull request, nhóm nên kiểm tra cả nội dung dự kiến commit và những tệp không được đưa vào repository.

Ví dụ quy trình cơ bản:

```bash
terraform fmt -check
terraform validate
git status --short
git diff --cached --stat
git diff --cached
```

Các lệnh Git giúp xem danh sách tệp và nội dung sẽ được commit. Cần kiểm tra kỹ các tệp `.tfvars`, JSON/YAML được sinh, log và file tạm. Có thể bổ sung secret scanning để phát hiện credential vô tình xuất hiện trong diff hoặc lịch sử.

Một quy trình kiểm tra phù hợp có thể gồm:

1. Kiểm tra định dạng và cú pháp IaC.
2. Xác thực module và provider.
3. Quét secret trong mã và thay đổi đang chuẩn bị commit.
4. Kiểm tra `.gitignore` và danh sách file staged.
5. Tạo plan trong môi trường CI có quyền phù hợp.
6. Rà soát plan và chính sách trước khi apply.
7. Lưu log và artifact trong hệ thống có quyền truy cập được kiểm soát.

Không nên dựa hoàn toàn vào `.gitignore` hoặc sự cẩn thận của từng kỹ sư. Secret scanning, kiểm tra tự động trong pull request và chính sách repository giúp phát hiện lỗi sớm hơn.

## 9. Nếu bí mật đã bị commit

Khi phát hiện credential trong repository, cần giả định bí mật có thể đã bị sao chép, kể cả khi commit vừa được tạo hoặc repository là private.

Quy trình xử lý thường gồm:

1. Thu hồi hoặc xoay vòng credential ngay tại hệ thống phát hành nó.
2. Kiểm tra log truy cập và xác định tài nguyên hoặc tài khoản có thể bị ảnh hưởng.
3. Thay credential trong secret manager và cập nhật pipeline.
4. Loại giá trị khỏi mã nguồn hiện tại.
5. Đánh giá việc làm sạch lịch sử Git và các bản sao repository theo quy trình của tổ chức.
6. Kiểm tra artifact, log, cache, fork và bản sao có thể còn giữ giá trị cũ.
7. Bổ sung secret scanning hoặc quy tắc review để ngăn tái diễn.

Chỉ xóa dòng chứa bí mật trong commit mới không làm bí mật cũ biến mất khỏi lịch sử. Làm sạch lịch sử có thể ảnh hưởng commit hash và các nhánh đã clone, nên cần phối hợp với quy trình quản trị repository. Việc này không thay thế thu hồi credential.

## 10. Quyền truy cập và vòng đời dữ liệu

Tách vị trí lưu trữ là chưa đủ nếu quyền truy cập vẫn quá rộng. Mỗi loại dữ liệu cần quyền và thời hạn lưu tương ứng:

| Dữ liệu | Quyền truy cập gợi ý | Vòng đời |
|---|---|---|
| Mã nguồn | Thành viên dự án theo quyền repository | Theo chính sách lưu trữ mã và lịch sử review |
| Cấu hình không nhạy cảm | Nhóm triển khai và reviewer | Giữ cùng phiên bản mã hoặc cấu hình phát hành |
| Bí mật | Danh tính workload và người được ủy quyền | Xoay vòng, thu hồi khi không còn cần |
| State | Runner và người vận hành có quyền quản lý state | Sao lưu, versioning và giữ theo chính sách phục hồi |
| Tệp kế hoạch | Job review/apply và reviewer được phép | Xóa hoặc hết hạn sau thời gian ngắn phù hợp |
| Log và báo cáo | Nhóm vận hành, bảo mật hoặc kiểm toán theo nhu cầu | Theo chính sách log và yêu cầu kiểm toán |
| Cache và tệp tạm | Runner tạo ra dữ liệu | Dọn sau job hoặc theo chính sách cache |

Tách quyền theo môi trường cũng rất quan trọng. Một pipeline dev không nên có quyền đọc secret production hoặc ghi state production. Danh tính triển khai cần được giới hạn theo tài khoản, subscription, project, workspace và loại thao tác.

## 11. Ví dụ quy trình CI/CD có ranh giới dữ liệu rõ ràng

Giả sử nhóm triển khai ứng dụng trên AWS bằng Terraform. Repository chứa module, root module cho từng môi trường, tệp biến không nhạy cảm, policy và pipeline. State nằm trong backend S3 được mã hóa và khóa; credential được cấp qua role của runner; tệp kế hoạch là artifact tạm có quyền truy cập hạn chế.

Luồng xử lý có thể là:

1. Kỹ sư thay đổi `.tf` hoặc tệp `.tfvars` không nhạy cảm và mở pull request.
2. Pipeline chạy formatter, validator, secret scanning và kiểm tra diff.
3. Runner nhận role ngắn hạn, khởi tạo provider và kết nối backend state.
4. Pipeline tạo plan, lưu artifact có kiểm soát và hiển thị phần thay đổi đã che dữ liệu nhạy cảm.
5. Reviewer xác nhận đúng môi trường, resource và tác động.
6. Sau phê duyệt, job apply lấy đúng plan artifact và dùng danh tính được cấp quyền triển khai.
7. State được cập nhật trong backend; log và kết quả kiểm tra được lưu ở hệ thống CI/CD.
8. Runner dọn workspace và tệp tạm; artifact hết hạn theo chính sách.

```mermaid
flowchart TD
    A[Git: mã IaC và cấu hình không nhạy cảm] --> B[Pull request]
    B --> C[Format, validate và secret scan]
    C --> D[Runner nhận credential ngắn hạn]
    D --> E[Đọc/khóa remote state]
    E --> F[Tạo plan]
    F --> G[Lưu plan artifact có kiểm soát]
    G --> H[Review và phê duyệt]
    H --> I[Apply đúng plan]
    I --> J[Cập nhật remote state]
    I --> K[Log và báo cáo]
    K --> L[Hết hạn artifact, dọn workspace]
```

Luồng này tách mã nguồn khỏi dữ liệu cần bảo vệ, đồng thời giữ đủ thông tin để truy vết lần triển khai. Nếu pipeline cần dùng một artifact ở job khác, artifact phải được gắn với commit và lần chạy cụ thể để tránh áp dụng nhầm kế hoạch cũ.

## 12. Những điểm cần ghi nhớ

- Commit mã IaC, module, tài liệu và cấu hình không nhạy cảm có ích cho review và tái tạo.
- Đưa password, token, private key và credential ra khỏi repository; lấy chúng từ secret manager hoặc cơ chế bí mật của CI/CD.
- Không commit state, state backup, cache `.terraform/` hoặc tệp kế hoạch.
- Lưu remote state trong backend có mã hóa, kiểm soát truy cập, khóa và sao lưu phù hợp.
- Bảo vệ plan artifact, log và dữ liệu sinh ra vì chúng có thể chứa thông tin nhạy cảm.
- Commit `.terraform.lock.hcl` để kiểm soát phiên bản provider; không nhầm nó với thư mục cache `.terraform/`.
- Dùng `.gitignore` có chủ đích và kiểm tra staged diff; ignore không xóa dữ liệu đã được commit.
- Nếu bí mật bị lộ, thu hồi hoặc xoay vòng trước, sau đó xử lý lịch sử và các bản sao liên quan.
- Phân quyền theo môi trường và dọn dữ liệu tạm theo vòng đời của pipeline.

Một repository IaC tốt chỉ giữ những gì cần thiết để review và tái tạo mã nguồn. Bí mật, state và dữ liệu sinh ra vẫn cần thiết cho vận hành, nhưng phải được lưu ở nơi có quyền truy cập, bảo vệ và vòng đời phù hợp. Ranh giới rõ ràng giúp giảm nguy cơ lộ dữ liệu, tránh xung đột state và làm cho quy trình CI/CD dễ kiểm soát hơn.
