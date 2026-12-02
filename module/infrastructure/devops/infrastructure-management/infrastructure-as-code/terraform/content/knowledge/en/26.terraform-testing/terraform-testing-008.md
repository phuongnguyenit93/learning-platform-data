# Kết hợp công cụ lint, quét cấu hình và kiểm tra bảo mật khi phù hợp

Terraform có các lệnh kiểm tra như `terraform fmt` và `terraform validate`, nhưng chúng không bao phủ mọi lỗi về chất lượng HCL, quy tắc provider hay rủi ro bảo mật. Một repository hạ tầng còn cần phát hiện cách dùng resource lỗi thời, cấu hình mở quyền quá rộng, storage không mã hóa, secret bị commit và thay đổi vi phạm chính sách tổ chức.

Một pipeline tốt kết hợp nhiều lớp: formatter giữ định dạng nhất quán; validator kiểm tra cấu trúc Terraform; linter tìm cách dùng HCL/provider đáng ngờ; scanner phát hiện misconfiguration; secret scanner tìm dữ liệu nhạy cảm; policy engine đánh giá kế hoạch thay đổi. Các bước này giúp phát hiện vấn đề sớm và tạo bằng chứng review trước khi apply.

Không có một công cụ nào chứng minh toàn bộ hạ tầng an toàn. Mỗi công cụ nhìn cấu hình từ một góc độ, có phạm vi rule và giới hạn riêng. Bài học này giải thích cách chọn, cấu hình và phối hợp các công cụ lint, quét cấu hình và kiểm tra bảo mật trong quy trình Terraform, đồng thời kiểm soát false positive, ngoại lệ và artifact nhạy cảm.

## 1. Các lớp kiểm tra trong quy trình Terraform

Một quy trình kiểm tra thường có nhiều lớp. Mỗi lớp trả lời một nhóm câu hỏi khác nhau:

1. **Formatting:** HCL có được định dạng theo quy ước chung không?
2. **Validation:** Cấu hình có hợp lệ theo Terraform language và provider schema đã tải không?
3. **Linting:** Có cách dùng resource, argument, provider hoặc biểu thức đáng ngờ không?
4. **Misconfiguration scanning:** Có thiết lập nào vi phạm best practice hoặc baseline bảo mật không?
5. **Secret scanning:** Có credential, token hoặc private key bị đưa vào source không?
6. **Policy checking:** Kế hoạch thay đổi có tuân thủ quy tắc tổ chức không?
7. **Plan review:** Thay đổi Terraform dự kiến thực hiện có đúng mục đích không?

~~~mermaid
flowchart TD
    A["Pull request / commit"] --> B["terraform fmt"]
    B --> C["terraform init và validate"]
    C --> D["TFLint"]
    D --> E["Trivy / Checkov"]
    E --> F["Secret scanning"]
    F --> G["terraform plan"]
    G --> H["Policy check trên plan"]
    H --> I["Review và approval"]
    I --> J["Apply theo pipeline"]
~~~

Thứ tự cụ thể tùy repository. Một số scanner có thể chạy song song với validate hoặc lint sau khi source đã được checkout. Plan và policy check cần provider, backend hoặc credential theo cấu hình, nên phải có bước chuẩn bị riêng.

### 1.1. Formatting không phải linting

`terraform fmt` chuẩn hóa cách trình bày HCL: indentation, khoảng trắng và bố cục biểu thức. Nó không đánh giá liệu security group có mở Internet, bucket có public hay IAM policy có quyền quá rộng.

~~~bash
terraform fmt -check -recursive
~~~

Lệnh trên kiểm tra định dạng và trả mã lỗi nếu file cần được format. Khi chạy local để sửa tự động, dùng `terraform fmt -recursive`.

### 1.2. Validate không phải security scan

`terraform validate` kiểm tra cấu hình có hợp lệ theo cú pháp và schema đã tải hay không. Nó có thể phát hiện argument sai, tham chiếu không hợp lệ hoặc kiểu dữ liệu không tương thích.

Tuy nhiên, cấu hình hợp lệ vẫn có thể không an toàn. Ví dụ, một security group mở cổng quản trị ra toàn Internet có thể đúng schema provider nhưng vi phạm policy bảo mật.

### 1.3. Linting và scanning bổ sung cho nhau

Linter thường tập trung vào chất lượng mã, cách dùng Terraform và provider. Scanner tập trung vào các cấu hình có thể tạo ra rủi ro bảo mật, compliance hoặc reliability.

Một lỗi có thể được phát hiện bởi nhiều công cụ, nhưng kết quả và mức độ nghiêm trọng không nhất thiết giống nhau. Nhóm nên xác định công cụ nào là nguồn chính cho từng loại kiểm tra để tránh cảnh báo trùng lặp khó xử lý.

## 2. Chọn công cụ theo mục tiêu

Không nên cài thật nhiều scanner mà không xác định ai sẽ xử lý kết quả. Chọn bộ công cụ vừa đủ với quy mô repository, cloud provider, yêu cầu bảo mật và khả năng duy trì rule.

| Công cụ/cơ chế | Mục đích chính | Ví dụ phát hiện |
|---|---|---|
| `terraform fmt` | Định dạng HCL | Indentation hoặc format không nhất quán |
| `terraform validate` | Kiểm tra cấu hình Terraform | Argument sai, reference lỗi, type không tương thích |
| TFLint | Lint Terraform và quy tắc provider | Deprecated usage, cấu hình provider/resource đáng ngờ |
| Trivy config | Quét misconfiguration trong IaC | Storage/network/identity cấu hình rủi ro |
| Checkov | Static analysis và policy checks cho IaC | Encryption, public access, IAM và compliance |
| Gitleaks hoặc secret scanner tương đương | Phát hiện secret trong repository | Token, key, credential bị commit |
| OPA/Conftest hoặc policy engine | Kiểm tra policy tùy chỉnh trên plan/config | Chặn resource thiếu tag hoặc vi phạm vùng triển khai |

Tên rule, mức độ nghiêm trọng và khả năng hỗ trợ phụ thuộc phiên bản công cụ. Cần pin phiên bản scanner và kiểm tra tài liệu của phiên bản đang sử dụng.

### 2.1. TFLint phù hợp cho chất lượng Terraform

TFLint là linter dành cho Terraform. Nó có thể kiểm tra các vấn đề về Terraform language, cấu hình provider và các rule set mở rộng.

TFLint có thể giúp tìm:

- Cách dùng argument hoặc resource không còn được khuyến nghị.
- Biểu thức và cấu hình có dấu hiệu lỗi.
- Quy tắc naming hoặc convention của tổ chức.
- Cấu hình provider-specific theo plugin tương ứng.
- Một số lỗi có thể không bị phát hiện chỉ bằng validate.

TFLint không thay thế scanner bảo mật chuyên dụng. Một cấu hình có thể lint sạch nhưng vẫn chứa misconfiguration nguy hiểm.

### 2.2. Trivy và Checkov phù hợp cho misconfiguration scanning

Trivy có thể quét cấu hình IaC để tìm các thiết lập không an toàn. Checkov cũng hỗ trợ phân tích Terraform và nhiều định dạng IaC khác, với bộ kiểm tra theo policy.

Nhóm có thể chọn một công cụ làm scanner chính, sau đó bổ sung công cụ thứ hai nếu nó cung cấp rule hoặc workflow thực sự cần thiết. Chạy hai scanner với cùng mục tiêu nhưng không có quy trình hợp nhất findings sẽ làm tăng cảnh báo và thời gian xử lý.

### 2.3. Secret scanning là lớp riêng

Secret scanner tìm credential hoặc dữ liệu nhạy cảm trong source và lịch sử repository. Misconfiguration scanner không nhất thiết phát hiện đầy đủ secret trong mọi file.

Ví dụ dữ liệu cần phát hiện:

- Cloud access key.
- API token.
- Private key.
- Password hardcode trong variable default.
- Credential trong file tfvars.
- Secret bị ghi trong shell script hoặc pipeline YAML.

Khi phát hiện secret đã commit, xóa dòng khỏi commit mới chưa đủ. Cần revoke/rotate credential và xử lý lịch sử Git theo quy trình bảo mật của tổ chức.

### 2.4. Policy engine kiểm tra quy tắc riêng của tổ chức

Các scanner phổ biến có rule set tổng quát, nhưng mỗi tổ chức có thể có yêu cầu riêng:

- Production resource phải có tag owner và cost center.
- Workload chỉ được triển khai trong region được phê duyệt.
- Storage chứa dữ liệu nhạy cảm phải bật encryption.
- Security group không được mở cổng quản trị ra dải Internet.
- Resource quan trọng phải có backup/retention.
- Public endpoint phải có exception được phê duyệt.

Có thể dùng OPA/Conftest hoặc policy framework phù hợp để kiểm tra Terraform plan hoặc dữ liệu cấu hình.

## 3. Chuẩn hóa môi trường kiểm tra

Kết quả lint và scan chỉ có thể so sánh nếu các lần chạy dùng cùng source, phiên bản công cụ và rule set.

Trước khi thiết kế pipeline, xác định:

- Phiên bản Terraform CLI được hỗ trợ.
- Provider version và lock file.
- Phiên bản TFLint.
- Phiên bản Trivy/Checkov/secret scanner.
- Bộ plugin hoặc rule set cần cài.
- Nguồn tải công cụ và cách xác minh package.
- Cách lưu log và artifact.
- Quy tắc cập nhật công cụ.

### 3.1. Pin phiên bản công cụ

Không nên dùng một binary thay đổi theo thời gian mà không ghi nhận version. Khi rule set thay đổi, cùng một commit có thể đột nhiên có kết quả scan khác.

Có thể pin phiên bản qua:

- Container image có tag version hoặc digest.
- Tool version manager.
- Action/plugin đã pin version trong pipeline.
- Internal artifact repository.
- Script cài đặt có checksum được xác minh.

Ghi lại phiên bản công cụ trong log CI để reviewer biết kết quả được tạo bởi môi trường nào.

### 3.2. Dùng Terraform lock file

File `.terraform.lock.hcl` ghi lại provider selection và checksum. Commit file này theo chính sách repository để các runner sử dụng provider đã được xác minh.

~~~bash
terraform init -backend=false -lockfile=readonly
terraform validate
~~~

Cách chạy trên giả định repository đã commit lock file và runner có thể tải provider/module cần thiết. Nếu lock file chưa tồn tại hoặc cần cập nhật provider, thực hiện quy trình init riêng và review thay đổi lock file trước khi merge.

### 3.3. Không để công cụ tự cập nhật dependency trong bước lint

Một bước lint nên kiểm tra source ở trạng thái commit. Tránh để CI tự chạy nâng cấp provider hoặc module ngoài ý muốn, vì kết quả scan khi đó không còn phản ánh chính xác dependency mà pull request đang đề xuất.

## 4. Formatting và Terraform validation

Bước format và validate thường là nền tảng tối thiểu của mọi Terraform pipeline.

### 4.1. Kiểm tra format

~~~bash
terraform fmt -check -recursive
~~~

Nếu thất bại, developer chạy:

~~~bash
terraform fmt -recursive
~~~

Sau đó review diff và commit phần format. Không nên để CI tự format rồi sửa file trong workspace mà không tạo diff rõ cho pull request.

### 4.2. Khởi tạo không dùng backend

Với kiểm tra cấu hình không cần đọc/ghi state remote, có thể dùng:

~~~bash
terraform init -backend=false -lockfile=readonly
~~~

Tùy cấu hình, Terraform vẫn cần truy cập registry để tải provider và module. Nếu runner không có network hoặc dependency cache, bước init có thể thất bại dù HCL không sai.

### 4.3. Validate

~~~bash
terraform validate
~~~

Validate kiểm tra cấu hình trong working directory sau khi dependency đã được khởi tạo. Với monorepo có nhiều root module, chạy trong từng root module cần kiểm tra.

Không chạy validate chỉ ở thư mục gốc nếu Terraform configuration thực tế nằm trong các thư mục con và không được gọi như một root module.

## 5. Cấu hình TFLint

TFLint đọc cấu hình từ file `.tflint.hcl`. Có thể bật rule set Terraform và cấu hình các plugin cần thiết.

Ví dụ cấu hình cơ bản:

~~~hcl
config {
  format = "compact"
}

plugin "terraform" {
  enabled = true
  preset  = "recommended"
}
~~~

Preset và rule có thể thay đổi theo phiên bản TFLint. Hãy đọc tài liệu phiên bản được pin và chọn rule phù hợp với Terraform CLI mà repository hỗ trợ.

### 5.1. Khởi tạo plugin và chạy lint

~~~bash
tflint --init
tflint
~~~

Với repository chứa nhiều module hoặc root module:

~~~bash
tflint --recursive
~~~

TFLint có thể cần tải plugin trong bước init. Trong CI có kiểm soát mạng chặt, có thể cache plugin hoặc cung cấp plugin qua nguồn nội bộ theo chính sách tổ chức.

### 5.2. Thêm provider-specific ruleset

TFLint có các plugin ruleset cho một số provider. Nếu dự án cần AWS, Azure hoặc Google Cloud, chọn plugin đúng provider và pin version.

Ví dụ cấu trúc plugin cần được lấy theo tài liệu plugin đang dùng:

~~~hcl
plugin "provider_rules" {
  enabled = true
  source  = "github.com/terraform-linters/tflint-ruleset-provider"
  version = "VERSION_APPROVED_BY_TEAM"
}
~~~

Tên plugin, source và version trong ví dụ là placeholder minh họa. Thay bằng plugin thực tế được tổ chức phê duyệt; không commit placeholder vào cấu hình chạy thật.

### 5.3. Phân loại finding của TFLint

Khi TFLint báo lỗi, xem xét:

- Đây là lỗi cấu hình có thể gây failure hay chỉ là convention?
- Rule áp dụng cho provider version hiện tại không?
- Có module cũ cần migration không?
- Có lý do hợp lệ để ngoại lệ không?
- Sửa có làm thay đổi resource address hoặc plan không?

Không tắt toàn bộ rule set chỉ vì một rule không phù hợp. Điều chỉnh cấu hình hẹp và ghi rõ lý do.

## 6. Quét misconfiguration bằng Trivy

Trivy có lệnh config scan dành cho cấu hình IaC. Lệnh tổng quát:

~~~bash
trivy config .
~~~

Có thể đặt ngưỡng severity và mã thoát cho pipeline:

~~~bash
trivy config --severity HIGH,CRITICAL --exit-code 1 .
~~~

Lệnh ví dụ yêu cầu pipeline trả lỗi khi phát hiện finding ở mức HIGH hoặc CRITICAL theo rule set và phiên bản Trivy đang dùng.

### 6.1. Chọn phạm vi scan

Đối với Terraform repository, cần xác định scanner có nhìn thấy:

- Root module trong từng môi trường.
- Child module nội bộ.
- File HCL dùng chung.
- Module source được tải từ registry hoặc Git.
- File template sinh cấu hình.
- Các file JSON/YAML liên quan đến deployment.

Scanner có thể có hành vi khác nhau với module từ xa hoặc file được sinh ra. Đọc tài liệu công cụ để biết phạm vi thực tế và tránh giả định rằng một lệnh ở repository root đã kiểm tra mọi dependency.

### 6.2. Chọn severity threshold

| Mức | Cách xử lý gợi ý |
|---|---|
| CRITICAL | Chặn merge/deploy; cần xử lý hoặc exception có phê duyệt khẩn |
| HIGH | Thường chặn merge; yêu cầu owner và thời hạn xử lý |
| MEDIUM | Tạo finding để xử lý theo SLA hoặc risk acceptance |
| LOW | Theo dõi và cải thiện theo mức ưu tiên |
| UNKNOWN | Review thủ công trước khi quyết định |

Severity của scanner không tự phản ánh đầy đủ mức ảnh hưởng trong môi trường. Một rule HIGH trên resource không được dùng có thể có rủi ro thực tế thấp hơn một rule MEDIUM trên resource public production. Kết hợp severity với exposure, dữ liệu, blast radius và khả năng khai thác.

### 6.3. Tránh scan chỉ một phần cấu hình

Nếu repository có nhiều root module, xác định cách scanner duyệt tất cả thư mục. Với monorepo, có thể chạy từng root module hoặc scan toàn bộ các thư mục IaC đã được xác định.

Không quét cả repository một cách mù quáng nếu nó chứa generated output, vendor code hoặc fixture không thuộc phạm vi triển khai. Cấu hình include/exclude phải được review để không bỏ sót module production.

## 7. Quét Terraform bằng Checkov

Checkov hỗ trợ phân tích cấu hình Terraform theo các rule bảo mật và compliance.

~~~bash
checkov -d . --framework terraform
~~~

Có thể chỉ định thư mục cụ thể của root module hoặc cấu hình framework theo repository. Các flag và rule set cần được kiểm tra theo phiên bản Checkov được pin.

### 7.1. Những loại cấu hình có thể được kiểm tra

Tùy provider và rule set, scanner có thể tìm:

- Storage không bật encryption.
- Bucket hoặc database cho phép public access.
- Security group mở cổng không phù hợp.
- IAM policy cấp quyền rộng.
- Logging hoặc audit chưa được bật.
- Resource quan trọng thiếu backup.
- TLS hoặc transport policy yếu.
- Resource thiếu tag hoặc thuộc tính bắt buộc.

Không coi danh sách này là bảo đảm mọi rule đều được bật mặc định. Xem kết quả và cấu hình rule set thực tế.

### 7.2. Source scan và plan scan

Source scan kiểm tra cấu hình HCL. Plan scan kiểm tra dữ liệu kế hoạch đã được Terraform tạo, giúp phát hiện trạng thái resource và giá trị sau khi đánh giá expression.

Một số scanner hỗ trợ đọc Terraform plan JSON. Khi dùng plan JSON, cần bảo vệ artifact vì dữ liệu có thể chứa secret hoặc thuộc tính nhạy cảm.

Không upload plan JSON lên hệ thống công khai hoặc lưu thành artifact không giới hạn quyền truy cập. Áp dụng retention ngắn và xóa theo chính sách sau khi review.

### 7.3. Chọn scanner chính

Nếu đã dùng Trivy, Checkov hoặc công cụ tương đương, hãy đánh giá độ phủ rule và cách tích hợp với workflow. Chỉ thêm Checkov bên cạnh Trivy khi có nhu cầu rõ ràng, chẳng hạn custom policy, report format hoặc rule coverage bổ sung.

Chạy nhiều scanner không đồng nghĩa bảo mật tăng theo số lượng. Cần đo tỷ lệ finding có thể hành động, mức trùng lặp và thời gian xử lý.

## 8. Secret scanning cho Terraform repository

Terraform thường cần tham chiếu secret, nhưng không nên hardcode giá trị bí mật vào HCL, tfvars hoặc pipeline file.

Secret scanner có thể chạy trên:

- Working tree hiện tại.
- Pull request diff.
- Git history theo lịch.
- File cấu hình và script liên quan.
- Artifact được tạo từ pipeline nếu có quy định phù hợp.

Ví dụ với Gitleaks:

~~~bash
gitleaks dir .
~~~

Cú pháp và hành vi phụ thuộc phiên bản Gitleaks. Lệnh trên quét working tree; để quét Git history, dùng chế độ repository tương ứng của phiên bản đang pin, chẳng hạn `gitleaks git .`. Có thể dùng chế độ quét diff hoặc history theo nhu cầu. Trong CI, chọn chế độ phù hợp để phát hiện secret mới và tránh quét lại toàn bộ lịch sử không cần thiết trong mọi pull request.

### 8.1. Khi phát hiện secret

Quy trình xử lý:

1. Xác định loại credential và nơi nó có thể đã bị lộ.
2. Revoke hoặc rotate credential theo quy trình.
3. Xác định phạm vi truy cập và hoạt động đáng ngờ.
4. Loại bỏ secret khỏi source hiện tại.
5. Xử lý Git history nếu chính sách yêu cầu.
6. Cập nhật secret manager hoặc cơ chế cấp credential.
7. Ghi nhận incident và kiểm tra lại repository.

Chỉ xóa secret khỏi file không làm credential cũ mất hiệu lực. Nếu đã commit hoặc push, giả định rằng secret có thể đã bị lộ và xử lý theo quy trình incident.

### 8.2. Terraform sensitive không đồng nghĩa secret an toàn

Thuộc tính `sensitive = true` giúp hạn chế hiển thị giá trị trong một số đầu ra Terraform. Nó không tự mã hóa mọi bản sao của secret trong state hoặc plan.

Không commit state, plan hoặc tfvars chứa secret vào Git. Bảo vệ backend, CI artifact, log và quyền truy cập người dùng.

## 9. Policy as code trên Terraform plan

Static scanner đọc source HCL, nhưng một số policy cần đánh giá cấu hình sau khi Terraform đã giải quyết module, variable và expression. Khi đó, có thể kiểm tra Terraform plan JSON.

~~~bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
conftest test tfplan.json --policy policy/
~~~

Cần pin phiên bản Conftest/OPA và viết policy phù hợp schema plan JSON của Terraform. Không chạy ví dụ này nếu chưa thiết kế policy và bảo vệ artifact.

### 9.1. Những policy có thể kiểm tra trên plan

- Resource production phải có tag owner.
- Resource chỉ được tạo trong region được cho phép.
- Không tạo public IP cho workload thuộc nhóm private.
- Storage cần encryption.
- Security group không mở cổng quản trị cho dải không được phê duyệt.
- Database production phải có backup retention.
- Resource có thay đổi destructive phải có approval bổ sung.

### 9.2. Xử lý unknown values

Trong plan, một số thuộc tính có thể chưa biết cho tới apply. Policy cần phân biệt:

- Giá trị đã biết và vi phạm.
- Giá trị đã biết và hợp lệ.
- Giá trị unknown.
- Thuộc tính không tồn tại trong resource type.
- Resource đang bị xóa hoặc thay thế.

Không tự động coi unknown là hợp lệ. Với policy quan trọng, có thể yêu cầu dữ liệu đầu vào rõ hơn hoặc chặn plan để review thủ công.

### 9.3. Policy check không thay thế plan review

Policy engine chỉ kiểm tra những điều kiện đã được viết. Nó không hiểu mọi tác động nghiệp vụ của thay đổi. Reviewer vẫn cần đọc resource diff, replacement, destroy, dependency và blast radius.

## 10. Tổ chức pipeline CI cho lint và security scan

Một pipeline cơ bản có thể chia thành các stage:

| Stage | Công cụ | Kết quả cần có |
|---|---|---|
| Format | terraform fmt | HCL nhất quán |
| Init/Validate | terraform init, validate | Cấu hình và dependency hợp lệ |
| Lint | TFLint | Không còn lint error chưa được chấp nhận |
| IaC scan | Trivy hoặc Checkov | Không có finding vượt ngưỡng chặn |
| Secret scan | Gitleaks hoặc tương đương | Không phát hiện secret mới |
| Plan | Terraform plan | Tập thay đổi cụ thể |
| Policy | OPA/Conftest hoặc scanner plan mode | Plan đáp ứng policy |
| Review | Pull request approval | Người có thẩm quyền chấp thuận |

### 10.1. Ví dụ các lệnh CI

~~~bash
terraform fmt -check -recursive
terraform init -backend=false -lockfile=readonly
terraform validate
tflint --init
tflint
trivy config --severity HIGH,CRITICAL --exit-code 1 .
gitleaks detect --source . --no-git
~~~

Đây là chuỗi lệnh minh họa cho một root module đã chuẩn bị dependency và công cụ. Tùy cấu trúc repository, cần chạy trong từng root module hoặc điều chỉnh phạm vi scan. Không copy nguyên chuỗi vào mọi pipeline mà chưa kiểm tra flag, version và quyền truy cập.

### 10.2. Phân biệt stage cần credential và stage không cần credential

Các bước fmt, lint và source scan thường có thể chạy mà không cần cloud credential. Init có thể cần truy cập registry/module source; plan với remote backend hoặc data source có thể cần credential cloud.

Giảm quyền theo stage:

- Job source scan chỉ cần đọc repository.
- Job init chỉ cần tải dependency từ nguồn được phép.
- Job plan dùng role read-only hoặc quyền tối thiểu theo cấu hình.
- Job apply dùng role có quyền thay đổi và approval tương ứng.

Không cấp quyền apply cho job lint hoặc scanner chỉ vì pipeline dùng chung runner.

### 10.3. Chạy nhiều root module

Với monorepo:

~~~text
terraform/
├── environments/
│   ├── dev/
│   ├── staging/
│   └── production/
└── modules/
    ├── network/
    ├── compute/
    └── database/
~~~

Cần xác định scanner chạy trên module dùng chung và từng root module. Nếu chỉ scan thư mục environments/dev, module production hoặc module dùng chung có thể bị bỏ sót.

Có thể dùng ma trận pipeline theo root module, hoặc một bước discovery đã được kiểm soát để chạy công cụ trên mọi thư mục Terraform thuộc phạm vi.

## 11. Quản lý finding, false positive và exception

Scanner sẽ tạo finding có mức độ tin cậy và bối cảnh khác nhau. Một quy trình tốt cần có cách xác minh và xử lý nhất quán.

### 11.1. Xác minh finding

Với mỗi finding, ghi:

- Scanner và rule ID.
- File, dòng hoặc resource address.
- Severity và mô tả.
- Tác động nếu khai thác.
- Resource có thực sự được triển khai không.
- Môi trường và exposure.
- Owner xử lý.
- Quyết định fix, accept hoặc suppress.

Đừng đóng finding chỉ vì scanner báo sai. Cần ghi bằng chứng tại sao rule không áp dụng hoặc tại sao rủi ro đã được kiểm soát.

### 11.2. Phân biệt false positive và risk acceptance

- **False positive:** scanner hiểu sai cấu hình hoặc rule không áp dụng với trường hợp thực tế.
- **Risk acceptance:** finding là đúng, nhưng owner chấp nhận rủi ro có thời hạn và có biện pháp kiểm soát.
- **Exception:** policy cho phép ngoại lệ có điều kiện và người phê duyệt.
- **Fix:** thay đổi cấu hình để loại bỏ nguyên nhân.

Không dùng nhãn false positive cho một rủi ro có thật chỉ vì sửa khó hoặc tốn thời gian.

### 11.3. Exception cần có thời hạn

Một exception nên ghi:

- Rule ID và resource/module cụ thể.
- Lý do kỹ thuật.
- Owner và người phê duyệt.
- Biện pháp bù trừ.
- Ngày hết hạn hoặc ngày review.
- Ticket theo dõi.
- Phạm vi áp dụng tối thiểu.

Tránh suppress toàn bộ rule hoặc toàn repository khi chỉ một resource cần ngoại lệ.

### 11.4. Không để exception trở thành cấu hình vĩnh viễn

Tạo báo cáo exception sắp hết hạn. Khi điều kiện không còn, bỏ suppression và chạy scan lại. Với resource production, cần review định kỳ theo chính sách bảo mật.

## 12. Ưu tiên xử lý finding

Không phải finding nào cũng cần xử lý cùng lúc. Kết hợp severity, exposure và tác động:

1. Secret đã lộ hoặc credential có quyền cao.
2. Public exposure dẫn tới dữ liệu hoặc control plane quan trọng.
3. IAM permission quá rộng hoặc trust relationship không an toàn.
4. Storage/database không mã hóa hoặc thiếu backup quan trọng.
5. Network policy mở rộng ngoài yêu cầu.
6. Logging/audit thiếu ở tài nguyên nhạy cảm.
7. Naming, tagging hoặc convention.
8. Cải thiện chất lượng và maintainability.

Danh sách này là thứ tự tham khảo. Chính sách nội bộ và mức ảnh hưởng thực tế có thể thay đổi thứ tự.

### 12.1. Đánh giá blast radius

Một finding trên module dùng chung có thể ảnh hưởng hàng chục root module. Một lỗi trong module chỉ dùng cho sandbox có blast radius nhỏ hơn. Ưu tiên dựa trên phạm vi sử dụng, số lượng môi trường và khả năng khai thác.

### 12.2. Xử lý theo owner

Mỗi finding nên có owner rõ. Platform team có thể chịu trách nhiệm module chung, security team quản lý baseline, application team xử lý input và cấu hình workload.

Không chuyển tất cả finding cho nhóm bảo mật. Người sở hữu resource thường là người có thể sửa đúng cấu hình và đánh giá tác động.

## 13. Bảo vệ artifact và dữ liệu scan

Terraform plan, state và báo cáo scanner có thể chứa thông tin nhạy cảm. Pipeline cần bảo vệ dữ liệu này như dữ liệu vận hành.

### 13.1. Plan và plan JSON

Plan binary và JSON có thể chứa giá trị nhạy cảm, kể cả những giá trị Terraform che trong giao diện terminal. Khi xuất JSON:

~~~bash
terraform show -json tfplan > tfplan.json
~~~

Cần:

- Lưu trong artifact storage có ACL hạn chế.
- Không publish ra log hoặc pull request comment công khai.
- Đặt retention ngắn.
- Không gửi tới dịch vụ scan bên ngoài nếu chưa được phê duyệt.
- Xóa sau thời hạn theo chính sách.
- Kiểm soát ai có quyền download.

### 13.2. Log scanner

Log có thể chứa đường dẫn nội bộ, tên resource, account ID hoặc đoạn cấu hình. Cần giới hạn quyền đọc và tránh bật debug output nếu không cần thiết.

### 13.3. State và lock file

Không commit state vào repository. Lock file provider không phải state và thường được commit để giữ dependency selection. Phân biệt hai loại file trong .gitignore và quy trình review.

## 14. Tích hợp policy và scanner vào pull request

Kết quả scanner nên xuất hiện ở nơi reviewer có thể hành động, nhưng không tiết lộ secret hoặc toàn bộ plan nhạy cảm.

Một pull request report hữu ích có thể gồm:

- Trạng thái từng stage.
- Phiên bản Terraform và công cụ.
- Số finding theo severity.
- Rule ID và đường dẫn source.
- Finding mới so với baseline.
- Exception còn hiệu lực.
- Link tới artifact bảo mật có quyền truy cập.
- Người owner và trạng thái xử lý.

### 14.1. Chặn finding mới hay chặn mọi finding?

Có hai chiến lược:

- **Baseline mode:** không tạo thêm finding mới; phù hợp repository cũ có backlog lớn.
- **Strict mode:** chặn mọi finding thuộc mức severity được chọn; phù hợp repository mới hoặc baseline đã được xử lý.

Nếu dùng baseline, cần có kế hoạch giảm backlog. Nếu không, các finding cũ có thể tồn tại vô thời hạn.

### 14.2. Không dùng soft-fail cho mọi stage

Một số công cụ có chế độ soft-fail để không làm pipeline thất bại. Chế độ này hữu ích trong giai đoạn triển khai thử hoặc thu thập baseline, nhưng không nên bật vô thời hạn cho các rule chặn quan trọng.

Phân biệt stage quan sát và stage enforcement. Khi chuyển sang enforcement, thông báo rõ ngưỡng, exception và ngày hiệu lực cho nhóm phát triển.

## 15. Những giới hạn cần hiểu khi dùng scanner

### Scanner chỉ nhìn dữ liệu mà nó nhận được

Nếu module remote chưa được tải hoặc file nằm ngoài phạm vi scan, kết quả không bao phủ chúng. Kiểm tra command, working directory và cấu hình exclude.

### Rule set không bao phủ mọi rủi ro

Một scanner không thể biết toàn bộ kiến trúc, luồng dữ liệu, threat model và policy nội bộ. Bổ sung policy riêng và review con người.

### Source scan không giống runtime scan

Source scan phân tích cấu hình mong muốn. Nó không xác minh resource đang chạy thực tế có drift hay không. Muốn kiểm tra runtime, cần cloud security posture management, inventory hoặc công cụ audit phù hợp.

### Validate không chứng minh resource deploy được

Provider schema hợp lệ không đảm bảo API cloud chấp nhận request, quota còn đủ hoặc IAM có quyền. Plan và môi trường thử nghiệm cung cấp thêm bằng chứng.

### Không phải mọi finding đều là lỗ hổng khai thác được

Một misconfiguration có thể là risk indicator, nhưng cần đánh giá exposure, dữ liệu và quyền truy cập trước khi kết luận mức ảnh hưởng.

### Scanner không thay thế approval

Một pipeline xanh không đồng nghĩa thay đổi đã được phê duyệt. Production apply vẫn cần quy trình review và quyền hạn phù hợp.

## 16. Quy trình triển khai bộ kiểm tra theo từng giai đoạn

Với repository mới hoặc đang bổ sung security scanning, có thể triển khai theo các giai đoạn:

### Giai đoạn 1 — Baseline

- Chọn một root module đại diện.
- Bật fmt và validate.
- Bật TFLint với preset phù hợp.
- Chạy một IaC scanner.
- Chạy secret scanner.
- Thu thập finding và phân loại.

### Giai đoạn 2 — Chuẩn hóa

- Pin version công cụ.
- Chuẩn hóa cấu hình rule.
- Thống nhất severity threshold.
- Xác định exception process.
- Phân công owner và SLA.
- Bảo vệ artifact và log.

### Giai đoạn 3 — Enforce trên pull request

- Chặn lỗi format/validate.
- Chặn lint error đã thống nhất.
- Chặn finding bảo mật nghiêm trọng.
- Chặn secret mới.
- Đưa policy check vào plan khi cần.
- Yêu cầu approval cho exception.

### Giai đoạn 4 — Mở rộng toàn repository

- Thêm các root module khác.
- Kiểm tra module dùng chung.
- Bổ sung rule theo provider.
- Theo dõi thời gian pipeline.
- Loại bỏ rule trùng lặp.
- Định kỳ cập nhật tool version và rule set.

### Giai đoạn 5 — Cải tiến liên tục

- Review finding và exception hết hạn.
- Kiểm tra độ phủ scan.
- Đo tỷ lệ false positive.
- Kiểm tra toolchain mới trong branch thử nghiệm.
- Cập nhật policy khi kiến trúc thay đổi.
- Audit log và quyền truy cập artifact.

## 17. Ví dụ pipeline tổng hợp

Đây là một ví dụ logic pipeline, không gắn với một nền tảng CI cụ thể:

~~~yaml
stages:
  - quality
  - security
  - plan
  - review

terraform_quality:
  stage: quality
  script:
    - terraform fmt -check -recursive
    - terraform init -backend=false -lockfile=readonly
    - terraform validate
    - tflint --init
    - tflint

terraform_security:
  stage: security
  script:
    - trivy config --severity HIGH,CRITICAL --exit-code 1 .
    - gitleaks detect --source . --no-git

terraform_plan:
  stage: plan
  script:
    - terraform init -lockfile=readonly
    - terraform plan -out=tfplan
    - terraform show -json tfplan > tfplan.json
    - conftest test tfplan.json --policy policy/
  artifacts:
    paths:
      - tfplan
      - tfplan.json
    expire_in: 1 day
    access: restricted
~~~

Các trường trong YAML là minh họa khái niệm; cú pháp artifact, access control và cách khai báo job phụ thuộc nền tảng CI. Không dùng nguyên mẫu này nếu nền tảng không hỗ trợ các thuộc tính đó.

Trong pipeline thật, nên:

- Pin phiên bản Terraform, TFLint, Trivy, Gitleaks và Conftest.
- Chạy trong đúng root module.
- Cấp credential tối thiểu cho plan.
- Bảo vệ plan artifact và JSON.
- Đặt approval trước apply production.
- Lưu kết quả và commit SHA để truy vết.

## 18. Checklist review lint và security scanning

Trước khi merge pipeline hoặc thay đổi cấu hình scanner, kiểm tra:

- [ ] Đã xác định mục tiêu riêng cho formatter, validator, linter và scanner.
- [ ] Terraform CLI và provider lock file được quản lý.
- [ ] Phiên bản TFLint và plugin được pin.
- [ ] Trivy/Checkov được chọn theo độ phủ cần thiết.
- [ ] Secret scanner quét đúng phạm vi repository.
- [ ] Các root module và module dùng chung đều được kiểm tra.
- [ ] Exclude không bỏ sót cấu hình production.
- [ ] Severity threshold và quy tắc chặn được công bố.
- [ ] False positive và exception có owner, lý do và hạn review.
- [ ] Secret bị lộ có quy trình revoke/rotate.
- [ ] Plan JSON, state và log được bảo vệ.
- [ ] Policy xử lý unknown values có chủ đích.
- [ ] Pipeline không cấp quyền apply cho job lint/scan.
- [ ] Plan được review trước khi apply.
- [ ] Công cụ và rule set được cập nhật theo lịch.

## 19. Ghi nhớ

Kết hợp lint, quét cấu hình và kiểm tra bảo mật giúp Terraform phát hiện lỗi ở nhiều lớp. Dùng `terraform fmt` cho format, `terraform validate` cho tính hợp lệ của cấu hình, TFLint cho linting, Trivy hoặc Checkov cho misconfiguration, secret scanner cho credential và OPA/Conftest hoặc policy engine cho quy tắc tổ chức.

Chọn công cụ theo mục tiêu, pin version, xác định phạm vi scan và phân công owner xử lý finding. Severity cần được đặt trong bối cảnh exposure và blast radius; false positive, risk acceptance và exception phải có bằng chứng, người phê duyệt và thời hạn.

Source scan, plan scan và runtime audit cung cấp các góc nhìn khác nhau. Bảo vệ state, plan JSON, log và artifact; không cấp quyền apply cho job lint/scan. Pipeline xanh là một phần bằng chứng review, còn quyết định apply vẫn cần plan được đọc và phê duyệt theo quy trình của môi trường.
