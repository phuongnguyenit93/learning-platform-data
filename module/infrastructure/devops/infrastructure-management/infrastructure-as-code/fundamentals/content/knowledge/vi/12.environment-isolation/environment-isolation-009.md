# Chuyển cùng một phiên bản cấu hình qua các môi trường

Một thay đổi hạ tầng thường được kiểm tra lần lượt ở development, staging rồi mới đưa vào production. Nếu mỗi môi trường dùng một bản mã khác nhau hoặc pipeline build lại artifact theo cách riêng, kết quả ở production có thể khác với thứ đã được kiểm thử. Infrastructure as Code (IaC) giúp giảm rủi ro này bằng cách quản lý cấu hình theo phiên bản và chuyển cùng một bản phát hành qua các môi trường.

**Promotion (thăng cấp bản phát hành)** là quá trình đưa một phiên bản cấu hình hoặc artifact đã được xác định từ môi trường này sang môi trường tiếp theo sau khi vượt qua các điều kiện kiểm tra. Mục tiêu là giữ nguyên danh tính của phiên bản được phát hành, đồng thời cung cấp các giá trị cấu hình, quyền và tài nguyên phù hợp với từng môi trường.

Chuyển cùng một phiên bản không có nghĩa mọi môi trường phải có cùng giá trị đầu vào hoặc cùng kế hoạch thay đổi. Development, staging và production có thể khác nhau về tài khoản cloud, mạng, quy mô, dữ liệu và secret. Điều cần giữ nhất quán là mã, module, provider, image và các artifact đã được phê duyệt; những khác biệt theo môi trường phải được khai báo và kiểm soát rõ ràng.

## 1. Promotion là gì và vì sao cần thực hiện theo phiên bản?

Giả sử nhóm cập nhật cấu hình để triển khai một dịch vụ web phiên bản 3.2.0. Nhóm kiểm tra thay đổi trong development, chạy kiểm thử tích hợp ở staging rồi triển khai production. Nếu mỗi môi trường lấy mã từ nhánh khác nhau hoặc tự build image mới, nhóm không thể chắc chắn production đang chạy đúng nội dung đã được kiểm thử.

Promotion giải quyết vấn đề này bằng cách xác định một bản phát hành cụ thể, sau đó chuyển bản phát hành đó qua các môi trường theo một luồng có kiểm soát.

Một bản phát hành có thể bao gồm:

- Commit Git chứa mã IaC và cấu hình triển khai.
- Phiên bản module dùng chung.
- Phiên bản Terraform/OpenTofu CLI và provider đã khóa.
- Container image hoặc máy ảo image được tham chiếu bằng digest hoặc ID bất biến.
- Package, script khởi tạo và artifact đã được kiểm tra.
- Policy, template và các tệp cấu hình có ảnh hưởng đến triển khai.
- Metadata cho biết nguồn build, thời điểm, kết quả kiểm thử và người phê duyệt.

Promotion giúp nhóm:

1. Biết chính xác nội dung nào đã được kiểm thử và phát hành.
2. Tránh build lại một artifact khác khi chuyển sang môi trường tiếp theo.
3. Truy vết thay đổi từ commit tới tài nguyên đang chạy.
4. Áp dụng cùng tiêu chuẩn kiểm tra cho nhiều môi trường.
5. Giảm sai lệch do chỉnh sửa thủ công hoặc sao chép cấu hình.
6. Khôi phục một phiên bản đã biết khi bản phát hành mới gặp sự cố.

## 2. Phân biệt phiên bản cấu hình với cấu hình của từng môi trường

Một hệ thống triển khai thường có hai nhóm thông tin.

**Phần dùng chung theo phiên bản** xác định nội dung của bản phát hành:

- Mã nguồn IaC.
- Module và thư viện cấu hình.
- Phiên bản công cụ và provider.
- Image digest hoặc artifact version.
- Policy và script được kiểm thử.
- Quy tắc triển khai và cấu trúc resource.

**Phần riêng theo môi trường** cung cấp giá trị phù hợp với nơi triển khai:

- Cloud account, project hoặc subscription.
- Region, VPC, subnet và địa chỉ mạng.
- Kích thước máy, số bản sao và giới hạn tài nguyên.
- Tên miền, endpoint và cấu hình tích hợp.
- Secret reference và danh tính workload.
- Chính sách backup, retention và quyền truy cập.
- Dữ liệu kiểm thử hoặc dữ liệu vận hành.

| Nội dung | Dùng chung giữa các môi trường | Có thể khác theo môi trường |
|---|---|---|
| Mã IaC | Cùng commit hoặc release | Thường không chỉnh sửa riêng từng môi trường |
| Module | Cùng phiên bản đã phê duyệt | Có thể có cấu hình đầu vào khác |
| Provider | Cùng lock file và phiên bản đã kiểm tra | Endpoint/region theo môi trường |
| Application image | Cùng digest đã phát hành | Cùng image, cấu hình runtime khác |
| Quy mô | Cùng quy tắc và module | Số bản sao, kích thước và quota |
| Network | Cùng mô hình kiến trúc | CIDR, subnet và route thực tế |
| Secret | Cùng cách tham chiếu và cấp phát | Giá trị và quyền riêng theo môi trường |
| State | Cùng quy ước quản lý | State riêng cho từng môi trường |

Không nên sao chép toàn bộ thư mục cấu hình rồi chỉnh sửa thủ công để tạo production. Cách đó dễ làm các môi trường lệch nhau theo thời gian. Hãy dùng cùng cấu trúc mã, truyền giá trị môi trường qua biến hoặc nguồn cấu hình được kiểm soát.

## 3. Luồng promotion từ development đến production

Một luồng phổ biến có ba môi trường chính:

- **Development:** kiểm tra nhanh cấu hình, tích hợp và chức năng trong quá trình phát triển.
- **Staging:** xác minh gần với điều kiện production, bao gồm kiểm thử tích hợp, hiệu năng, bảo mật và quy trình vận hành.
- **Production:** môi trường phục vụ người dùng thật, có yêu cầu cao hơn về phê duyệt, bảo mật, khả năng sẵn sàng và phục hồi.

~~~mermaid
flowchart TD
    A["Commit mã IaC"] --> B["Build và khóa artifact"]
    B --> C["Kiểm tra mã, dependency và policy"]
    C --> D["Deploy development"]
    D --> E["Test và xác minh"]
    E --> F{"Đạt điều kiện?"}
    F -- "Không" --> X["Sửa mã và tạo release mới"]
    X --> A
    F -- "Có" --> G["Promote cùng release sang staging"]
    G --> H["Integration / security / operational tests"]
    H --> I{"Đạt điều kiện?"}
    I -- "Không" --> X
    I -- "Có" --> J["Phê duyệt production"]
    J --> K["Promote cùng release sang production"]
    K --> L["Health check và theo dõi"]
~~~

Quy trình cần xác định rõ điều kiện đi tiếp. Ví dụ, staging phải hoàn tất kiểm thử tích hợp, policy scan và kiểm tra backup trước khi release được phép vào production. Nếu một bước thất bại, nhóm sửa mã hoặc đầu vào rồi tạo phiên bản mới; không âm thầm sửa trực tiếp artifact đã được phê duyệt.

Promotion không nhất thiết phải triển khai ngay lập tức sau khi môi trường trước hoàn tất. Production có thể chờ cửa sổ bảo trì, phê duyệt của người chịu trách nhiệm hoặc điều kiện vận hành khác. Bản phát hành vẫn giữ nguyên danh tính trong thời gian chờ.

## 4. Xác định danh tính của một bản phát hành

Để chuyển cùng một phiên bản qua các môi trường, nhóm cần một cách nhận diện không mơ hồ.

Một release manifest có thể ghi nhận:

~~~yaml
release:
  name: web-platform
  version: "3.2.0"
  source_commit: "4d7c9a2f8b1e6c0a5d3f9e7b2c1a8d6e4f0b1234"

toolchain:
  terraform: "1.9.8"
  provider_lock_file: ".terraform.lock.hcl"

artifacts:
  application_image: "registry.example.invalid/web@sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
  infrastructure_module_release: "network-2.4.1"

validation:
  unit_tests: "passed"
  policy_checks: "passed"
  staging_integration: "passed"
~~~

Đây là ví dụ minh họa về metadata phát hành, không phải schema bắt buộc của một công cụ cụ thể. Manifest nên được lưu cùng hệ thống quản lý artifact hoặc metadata release để pipeline có thể xác minh bản phát hành trước mỗi lần promotion.

Một release ID chỉ có ý nghĩa khi nó liên kết được với nội dung bất biến. Nếu release manifest ghi image tag có thể bị ghi đè hoặc module trỏ tới nhánh Git có thể thay đổi, tên phiên bản không đủ chứng minh nội dung đang được triển khai là nội dung đã kiểm thử.

Những thông tin nên được ghi nhận:

- Commit đầy đủ của mã IaC.
- Digest hoặc checksum của artifact.
- Phiên bản module và provider.
- Kết quả kiểm tra và policy.
- Người hoặc pipeline tạo release.
- Các môi trường đã nhận release.
- Thời điểm promotion và phê duyệt.
- Thông tin thay đổi và liên kết tới plan tương ứng của từng môi trường.

## 5. Dùng cùng mã, cung cấp đầu vào riêng cho từng môi trường

Cùng một module có thể tạo hạ tầng cho nhiều môi trường bằng cách nhận các biến khác nhau. Mã mô tả cách tạo resource; cấu hình môi trường cung cấp giá trị cụ thể.

Ví dụ Terraform:

~~~hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "application_image_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

module "application" {
  source = "../../modules/application"

  environment   = var.environment
  instance_type = var.instance_type
  image_id      = var.application_image_id
  subnet_ids    = var.subnet_ids
}
~~~

Development có thể dùng máy nhỏ, ít bản sao và subnet của tài khoản development. Production có thể dùng máy lớn hơn, nhiều bản sao và subnet thuộc tài khoản production. Cùng một module và cùng một commit được sử dụng ở cả hai nơi.

Các giá trị môi trường có thể nằm trong file biến riêng, hệ thống quản lý cấu hình hoặc nguồn dữ liệu đã được kiểm soát:

~~~text
environments/
  development/
    terraform.tfvars
  staging/
    terraform.tfvars
  production/
    terraform.tfvars
modules/
  application/
    main.tf
    variables.tf
    outputs.tf
~~~

Ví dụ file biến development:

~~~hcl
environment            = "development"
instance_type          = "small"
application_image_id   = "image-approved-3.2.0"
subnet_ids             = ["subnet-dev-a", "subnet-dev-b"]
~~~

Ví dụ file biến production:

~~~hcl
environment            = "production"
instance_type          = "large"
application_image_id   = "image-approved-3.2.0"
subnet_ids             = ["subnet-prod-a", "subnet-prod-b"]
~~~

Image được giữ nguyên giữa hai môi trường; quy mô và network thay đổi theo cấu hình riêng. Trong thực tế, các giá trị như subnet ID phải được cấp từ đúng tài khoản và region. Không chép một ID tài nguyên từ development sang production nếu tài nguyên đó không tồn tại trong môi trường đích.

Cần tránh tạo quá nhiều nhánh điều kiện theo tên môi trường trong module. Nếu module có nhiều biểu thức kiểu development thì làm A, production thì làm B, giao diện có thể đang gộp những trách nhiệm hoặc chính sách không phù hợp. Hãy truyền các giá trị có ý nghĩa và giữ các quy tắc môi trường ở lớp điều phối.

## 6. Tách biệt state và quyền truy cập giữa các môi trường

Dùng cùng mã không có nghĩa các môi trường phải dùng chung state. Mỗi môi trường thường có state riêng để cô lập vòng đời resource và quyền truy cập.

Ví dụ:

| Môi trường | Backend/state | Quyền triển khai |
|---|---|---|
| Development | State development | Nhóm phát triển hoặc pipeline development |
| Staging | State staging | Pipeline staging và người review được chỉ định |
| Production | State production | Pipeline production với quyền hạn giới hạn và phê duyệt |

Tách state giúp một lần chạy ở development không vô tình sửa tài nguyên production. Nó cũng giúp giới hạn quyền đọc state, vì state có thể chứa thông tin nhạy cảm.

Các nguyên tắc cần áp dụng:

- Dùng backend hoặc key riêng cho từng môi trường.
- Bật mã hóa và kiểm soát quyền đọc/ghi state.
- Dùng state locking nếu backend hỗ trợ.
- Bật versioning hoặc backup để phục hồi state.
- Chỉ cấp quyền pipeline cần cho đúng môi trường.
- Tránh cho pipeline development quyền ghi state production.
- Xác minh workspace, backend và account trước khi plan hoặc apply.

Terraform CLI workspaces có thể giúp quản lý nhiều state với cùng cấu hình, nhưng không nên mặc định chúng là ranh giới bảo mật mạnh. Nếu production cần quyền truy cập, backend, tài khoản cloud hoặc chính sách vận hành riêng, nên cân nhắc root module/backend/account tách biệt. Mức cô lập cần phù hợp với rủi ro và yêu cầu tổ chức.

## 7. Tạo plan riêng cho từng môi trường

Dù cùng một commit được promotion, plan phải được tạo cho từng môi trường. Desired state và actual state của development, staging và production khác nhau; biến đầu vào, backend, account, quota và resource hiện có cũng khác.

Vì vậy, không nên tạo một saved plan ở development rồi áp dụng nguyên trạng vào production. Plan được tính từ state và đầu vào cụ thể của một môi trường, có thể chứa hành động hoặc thông tin nhạy cảm và có thể trở nên cũ khi state thay đổi.

Một quy trình đúng hơn:

1. Chọn cùng commit hoặc release ID đã được phê duyệt.
2. Chọn backend, workspace và danh tính cloud của môi trường đích.
3. Nạp file biến và secret reference của môi trường đó.
4. Khởi tạo công cụ bằng phiên bản và lock file của release.
5. Tạo plan mới từ state và actual state của môi trường đích.
6. Kiểm tra resource sẽ create, update, replace hoặc destroy.
7. Review và phê duyệt theo mức rủi ro.
8. Apply đúng plan vừa được chấp thuận trong điều kiện phù hợp.
9. Xác minh kết quả và lưu metadata triển khai.

Ví dụ lệnh cho một môi trường:

~~~bash
terraform init -lockfile=readonly
terraform plan -var-file="environments/staging/terraform.tfvars" -out=staging.tfplan
terraform show staging.tfplan
terraform apply staging.tfplan
~~~

Pipeline production sẽ thực hiện chu trình tương tự với backend, identity và file biến production. Cần bảo vệ saved plan vì nó có thể chứa dữ liệu nhạy cảm; không đưa plan vào artifact công khai hoặc chia sẻ rộng hơn quyền cần thiết.

Nếu state hoặc đầu vào thay đổi sau khi plan được tạo, công cụ có thể từ chối apply vì plan đã cũ. Khi đó cần tạo plan mới, review lại và áp dụng theo quy trình.

## 8. Kiểm thử và điều kiện promotion

Một môi trường trước chỉ nên được coi là đạt yêu cầu khi các kiểm tra phù hợp đã hoàn tất. Kiểm tra cú pháp thành công không đủ chứng minh cấu hình vận hành đúng.

Có thể chia gate promotion theo lớp:

| Gate | Development | Staging | Production |
|---|---|---|---|
| Format/validate | Bắt buộc | Bắt buộc | Bắt buộc |
| Dependency và lock | Kiểm tra | Xác minh lại | Xác minh lại |
| Unit/module test | Bắt buộc | Dùng kết quả release | Dùng kết quả release |
| Policy/security scan | Bắt buộc | Bắt buộc | Bắt buộc |
| Integration test | Kiểm tra cơ bản | Đầy đủ theo luồng nghiệp vụ | Smoke test sau triển khai |
| Plan review | Theo mức rủi ro | Bắt buộc với thay đổi quan trọng | Review và approval theo chính sách |
| Backup/restore readiness | Theo phạm vi | Diễn tập hoặc xác minh | Xác nhận trước thay đổi dữ liệu quan trọng |
| Monitoring/rollback | Xác minh cơ bản | Diễn tập quy trình | Theo dõi và trực vận hành |

Điều kiện promotion cần được định nghĩa trước để tránh quyết định tùy tiện ở từng lần phát hành. Ví dụ, staging chỉ đạt khi toàn bộ integration test quan trọng thành công, policy không có lỗi nghiêm trọng và các chỉ số ứng dụng nằm trong ngưỡng đã xác định.

Nếu staging phát hiện lỗi, nhóm sửa mã hoặc cấu hình nguồn, tạo release mới và bắt đầu lại chu trình kiểm tra. Không nên chỉnh trực tiếp một resource trong staging rồi coi đó là nội dung sẽ được promotion, trừ khi thay đổi được ghi nhận lại vào mã và tạo thành một bản phát hành có thể truy vết.

## 9. Quản lý secret theo môi trường

Mỗi môi trường có thể cần credential, token, chứng chỉ và khóa riêng. Secret production không nên được sao chép sang development hoặc staging chỉ để làm cho cấu hình giống nhau.

Nên giữ cùng cách tham chiếu secret nhưng dùng giá trị và quyền riêng theo môi trường. Ví dụ, module ứng dụng nhận một secret reference hoặc tên secret; môi trường development trỏ tới secret development, production trỏ tới secret production.

Các nguyên tắc:

- Dùng secret manager hoặc cơ chế cấp credential ngắn hạn.
- Tách secret theo môi trường và giới hạn danh tính có thể đọc.
- Không commit giá trị secret vào Git hoặc file tfvars.
- Không in secret ra log, output hoặc plan review.
- Có quy trình rotation và thu hồi credential.
- Kiểm tra quyền của pipeline để bảo đảm chỉ deploy đúng môi trường.
- Xem xét dữ liệu nhạy cảm trong state và saved plan.

Cùng một phiên bản mã có thể được triển khai ở mọi môi trường mà không cần chứa cùng một bí mật. Khả năng tái lập đến từ quy trình cấp secret có kiểm soát, không phải từ việc lưu một giá trị plaintext cố định trong mã.

## 10. Xử lý khác biệt cấu hình và tránh drift giữa các môi trường

Môi trường có thể khác nhau một cách có chủ đích. Ví dụ production có nhiều bản sao hơn development; staging dùng dữ liệu tổng hợp; production bật backup dài hạn. Những khác biệt này cần được khai báo rõ ràng và có người sở hữu.

Drift xảy ra khi tài nguyên thực tế khác với cấu hình đã được chấp nhận. Nếu một người sửa trực tiếp rule mạng production, lần plan tiếp theo có thể phát hiện sai lệch. Nhóm cần xác định thay đổi đó là khẩn cấp hợp lệ hay thao tác ngoài quy trình.

Để giảm drift:

- Hạn chế chỉnh sửa thủ công ngoài quy trình IaC.
- Ghi nhận và review mọi thay đổi cấu hình.
- Chạy kiểm tra drift theo lịch hoặc trước promotion.
- Đưa thay đổi khẩn cấp trở lại mã nguồn sau khi ổn định.
- Không để mỗi môi trường có một nhánh mã dài hạn khác nhau nếu không có lý do rõ ràng.
- So sánh cấu trúc và policy giữa môi trường, đồng thời cho phép các khác biệt đã được phê duyệt.

Một cấu hình promotion tốt giúp nhóm chuyển cùng release qua các môi trường và chỉ thay đổi các đầu vào có chủ đích. Nếu production cần một ngoại lệ, ngoại lệ phải được thể hiện bằng cấu hình, policy hoặc quyết định có thể truy vết.

## 11. Rollback và khôi phục phiên bản trước

Khi bản phát hành mới gây lỗi, nhóm có thể cần quay lại phiên bản cấu hình hoặc artifact trước đó. Việc này cần được chuẩn bị trước khi triển khai.

Rollback có thể gồm:

- Chuyển ứng dụng về image digest trước đó.
- Đưa mã IaC về commit đã biết.
- Dùng phiên bản module/provider tương thích đã được kiểm thử.
- Tạo plan mới trong môi trường cần rollback.
- Review các thao tác thay thế hoặc xóa trước khi apply.
- Chuyển lưu lượng về nhóm tài nguyên cũ nếu chiến lược triển khai hỗ trợ.
- Khôi phục dữ liệu từ backup khi cần và khi đã xác định rõ phạm vi mất dữ liệu.

Không nên giả định rằng chạy lại commit cũ sẽ tự động khôi phục toàn bộ hệ thống. Hạ tầng có thể đã thay đổi, state có thể đã tiến lên, resource cũ có thể đã bị xóa và dữ liệu có thể đã được cập nhật theo schema mới.

### Tương thích dữ liệu trong lúc promotion

Database migration là một phần đặc biệt quan trọng. Nếu phiên bản mới thay đổi schema theo cách phiên bản cũ không hiểu, việc quay lại ứng dụng có thể không còn an toàn.

Một cách giảm rủi ro là dùng chiến lược expand-and-contract:

1. Thêm schema mới theo cách vẫn tương thích với phiên bản ứng dụng hiện tại.
2. Triển khai ứng dụng có thể làm việc với cả cấu trúc cũ và mới.
3. Di chuyển dữ liệu và xác minh kết quả.
4. Chỉ loại bỏ cấu trúc cũ sau khi không còn phiên bản nào cần nó.

Cần backup và kiểm thử restore riêng. Rollback binary không thay thế việc khôi phục dữ liệu nếu migration đã gây biến đổi không thể đảo ngược.

## 12. Ví dụ tổng hợp: promotion một release web qua ba môi trường

Giả sử nhóm phát hành dịch vụ web phiên bản 3.2.0. Mã IaC, module và image đã được khóa theo release ID.

### Development

1. Pipeline lấy commit đã chọn.
2. Cài Terraform và provider theo phiên bản trong release.
3. Dùng backend và cloud identity của development.
4. Tạo plan từ biến development.
5. Review các thay đổi và apply.
6. Chạy smoke test và integration test cơ bản.
7. Ghi nhận release ID, commit, image digest và kết quả.

### Staging

1. Pipeline lấy đúng release ID đã vượt qua development.
2. Dùng cùng mã IaC, module, provider và image digest.
3. Dùng backend, cloud account, network và secret của staging.
4. Tạo plan mới từ state staging.
5. Review plan và apply sau khi được chấp thuận.
6. Chạy integration, security, performance và operational test.
7. Xác nhận gate staging đã đạt.

### Production

1. Pipeline lấy đúng release ID đã vượt qua staging.
2. Dùng cùng mã, module, provider và image digest.
3. Chọn backend và cloud identity production.
4. Nạp biến, secret reference và policy production.
5. Tạo plan production mới.
6. Review các hành động replace/destroy, thay đổi quyền và dữ liệu.
7. Người có trách nhiệm phê duyệt.
8. Apply theo chiến lược rollout đã chọn.
9. Theo dõi health check, log, metric và tín hiệu nghiệp vụ.
10. Ghi nhận release ID cùng kết quả promotion.

Trong ví dụ này, release identity được giữ nguyên: commit, module, provider và image digest không đổi giữa các môi trường. State, plan, biến đầu vào, secret và cloud identity được chọn riêng theo môi trường đích.

## 13. Những sai lầm thường gặp

**“Cùng phiên bản nghĩa là dùng cùng một file biến.”** Mỗi môi trường có tài nguyên, quyền và quy mô khác nhau. Cần giữ cùng mã và artifact, còn đầu vào môi trường được cung cấp riêng.

**“Có thể dùng lại plan development cho production.”** Plan gắn với state và đầu vào cụ thể. Production cần plan mới từ state production và được review riêng.

**“Build lại image ở mỗi môi trường cũng là promotion cùng phiên bản.”** Nếu build tạo digest khác, artifact đã thay đổi. Nên build một lần, kiểm thử rồi promotion cùng artifact bất biến.

**“Chỉ cần đặt tên release là đủ.”** Release ID phải gắn với commit, dependency, artifact digest và bằng chứng kiểm thử.

**“Tách file tfvars là đủ cô lập môi trường.”** Cần tách cả state, quyền cloud, backend, secret và các ranh giới bảo mật phù hợp.

**“Production phải giống staging ở mọi giá trị.”** Staging nên tương đồng về hành vi và kiến trúc quan trọng, nhưng có thể dùng quy mô, dữ liệu và secret riêng.

**“Rollback chỉ là checkout commit cũ.”** Cần xem xét state, tài nguyên đã thay thế, dữ liệu và tương thích giữa các phiên bản.

**“Drift có thể bỏ qua nếu ứng dụng vẫn chạy.”** Sai lệch có thể làm mất kiểm soát bảo mật, chi phí hoặc khả năng tái tạo. Cần ghi nhận và xử lý theo quy trình.

## 14. Checklist trước khi promotion

Trước khi chuyển một release sang môi trường tiếp theo, hãy xác minh:

- Release ID có gắn với commit và artifact digest bất biến không?
- Phiên bản CLI, provider, module và dependency đã được khóa chưa?
- Môi trường đích có dùng đúng backend/state và cloud identity không?
- File biến hoặc nguồn cấu hình có đúng môi trường không?
- Secret reference có trỏ tới secret riêng và đúng quyền không?
- Plan mới đã được tạo từ state hiện tại của môi trường đích chưa?
- Có resource nào sẽ bị thay thế hoặc xóa ngoài dự kiến không?
- Policy, security scan và test gate đã đạt chưa?
- Có đủ backup, quota, capacity và phương án rollback không?
- Người có trách nhiệm đã review và phê duyệt chưa?
- Sau apply, health check và tín hiệu nghiệp vụ có đạt không?
- Metadata promotion đã được lưu để truy vết chưa?

Chuyển cùng một phiên bản cấu hình qua các môi trường giúp giảm khác biệt giữa thứ đã kiểm thử và thứ được triển khai. Hãy xác định release bằng commit và artifact bất biến, cung cấp đầu vào riêng cho từng môi trường, cô lập state và quyền truy cập, tạo plan mới ở môi trường đích và áp dụng gate kiểm tra phù hợp. Khi mọi bước đều có thể truy vết, nhóm có thể promotion nhất quán và phục hồi có kiểm soát.

