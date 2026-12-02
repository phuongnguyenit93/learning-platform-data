# Dùng chung mô hình hạ tầng nhưng thay đổi tham số có kiểm soát

Một hệ thống thường cần nhiều môi trường như development, staging và production. Các môi trường này nên có cấu trúc hạ tầng nhất quán để giảm sai khác do thao tác thủ công, nhưng vẫn cần những giá trị riêng như CIDR, kích thước máy, số bản sao, tên miền, chính sách backup và mức bảo vệ.

Infrastructure as Code (IaC) giải quyết bài toán này bằng cách dùng chung mô hình hoặc module, sau đó truyền bộ tham số phù hợp cho từng môi trường. Mục tiêu là giữ nguyên logic và phiên bản mã đã được kiểm tra trong khi kiểm soát rõ những khác biệt được phép. Nếu sao chép toàn bộ mã cho mỗi môi trường, cấu hình dễ lệch theo thời gian; nếu dùng chung mọi giá trị, môi trường có thể nhận nhầm quyền, mạng hoặc mức tài nguyên.

## 1. Phân biệt mô hình dùng chung và tham số theo môi trường

Mô hình hạ tầng mô tả những thành phần cần có và cách chúng liên kết. Ví dụ, một ứng dụng có thể luôn cần:

- Một mạng riêng với subnet ứng dụng.
- Một nhóm máy chủ hoặc cụm tính toán.
- Một cơ sở dữ liệu trong mạng riêng.
- Quy tắc truy cập và danh tính workload.
- Logging, monitoring và backup.

Những thành phần và quan hệ cốt lõi này có thể được mô tả bằng module dùng chung. Tham số môi trường quyết định cấu hình cụ thể của từng lần triển khai.

| Nhóm thông tin | Ví dụ | Cách quản lý |
|---|---|---|
| Mô hình chung | Thành phần mạng, compute, database và quan hệ phụ thuộc | Module hoặc mã IaC dùng chung, được version hóa |
| Tham số theo môi trường | CIDR, vùng, loại máy, số replica, retention | Tệp biến hoặc cấu hình môi trường được review |
| Chính sách theo mức độ quan trọng | Mã hóa bắt buộc, deletion protection, backup, public access | Policy và validation; production thường có yêu cầu chặt hơn |
| Bí mật và danh tính | Mật khẩu, token, role, workload identity | Secret manager và hệ thống IAM riêng theo môi trường |
| Trạng thái triển khai | Tài nguyên thực tế được quản lý | State backend riêng hoặc vùng state được phân quyền theo môi trường |

Không phải mọi khác biệt đều nên trở thành biến. Nếu một môi trường cần kiến trúc hoàn toàn khác, chẳng hạn production cần vùng dự phòng nhiều khu vực còn dev chỉ dùng một vùng, hãy mô tả rõ biến thể đó hoặc tách module chuyên trách. Một tham số tốt biểu diễn một lựa chọn hợp lệ trong cùng mô hình, không che giấu hai kiến trúc khác nhau sau một boolean khó hiểu.

## 2. Tổ chức mã dùng chung và cấu hình riêng

Một cấu trúc đơn giản có thể tách module khỏi root module của từng môi trường:

```text
infra/
  modules/
    application-stack/
      main.tf
      variables.tf
      outputs.tf
    network/
    database/
  environments/
    dev/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars
    staging/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars
    production/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars
```

Mỗi root module gọi cùng module nguồn nhưng cung cấp tham số và backend riêng. Như vậy, một thay đổi logic được thực hiện một lần trong module dùng chung, còn từng môi trường được cấu hình bằng dữ liệu riêng. Có thể thay đổi cấu trúc thư mục theo quy mô nhóm, nhưng cần giữ nguyên nguyên tắc phân biệt mã dùng chung với cấu hình và state của từng môi trường.

Ví dụ, cả ba root module đều gọi:

```hcl
module "application" {
  source = "../../modules/application-stack"

  environment = var.environment
  network     = var.network
  compute     = var.compute
  database    = var.database
}
```

Mã module xác định cách tạo tài nguyên. Root module cung cấp bộ giá trị đã được phê duyệt cho môi trường đó. Đường dẫn module local trong ví dụ cần điều chỉnh theo vị trí thực tế của root module; khi dùng registry hoặc Git source, nên pin phiên bản hoặc ref bất biến.

## 3. Xác định tham số nào được phép khác nhau

Trước khi tạo tệp biến, nhóm nên lập danh mục các giá trị được phép thay đổi và những giá trị phải giữ nhất quán.

| Tham số | Dev | Staging | Production | Quy tắc kiểm soát |
|---|---|---|---|---|
| `environment` | `dev` | `staging` | `production` | Phải khớp môi trường và backend đích |
| CIDR mạng | Dải riêng không chồng lấn | Dải riêng không chồng lấn | Dải đã quy hoạch, không chồng lấn mạng kết nối | Không tự thay đổi khi chưa đánh giá định tuyến |
| Loại máy | Nhỏ để tiết kiệm | Gần production | Theo tải và yêu cầu sẵn sàng | Chỉ chọn loại được cho phép |
| Số bản sao | Có thể ít | Gần production | Theo năng lực và SLA | Giới hạn min/max bằng validation hoặc policy |
| Backup retention | Ngắn theo nhu cầu thử nghiệm | Theo thời gian kiểm thử | Theo chính sách dữ liệu | Production không được vô tình giảm retention |
| Public access | Chỉ khi thật sự cần | Giới hạn theo kiểm thử | Mặc định đóng, mở theo kiến trúc được duyệt | Policy kiểm tra nguồn và phạm vi truy cập |
| Mã hóa | Bật theo chuẩn | Bắt buộc | Bắt buộc và có kiểm soát khóa | Không cho phép override xuống mức yếu hơn |
| Module version | Phiên bản đang phát triển | Phiên bản candidate đã kiểm tra | Phiên bản đã được phê duyệt | Promotion theo version/commit cụ thể |

Các giá trị minh họa cần được thay bằng quy hoạch và chính sách thực tế của tổ chức. Bảng này nên được xem như hợp đồng cấu hình: giá trị nào được thay đổi, ai được thay đổi và điều kiện nào phải thỏa mãn.

Một cách phân loại hữu ích:

- **Tham số vận hành:** kích thước máy, số replica, vùng triển khai hoặc retention.
- **Tham số định danh:** tên môi trường, project, account, region và CIDR.
- **Tham số bảo mật:** public access, encryption, quyền IAM và chính sách khóa.
- **Tham số phát hành:** phiên bản module, image ID hoặc container digest.
- **Bí mật:** password, token, private key và giá trị xác thực; các giá trị này phải lấy từ secret manager.

Không nên cho phép mọi tham số thay đổi tự do chỉ vì Terraform có thể nhận chúng làm biến. Tham số ảnh hưởng đến bảo mật, dữ liệu hoặc định tuyến cần validation và policy phù hợp.

## 4. Khai báo đầu vào có cấu trúc và validation

Terraform cho phép nhóm các tham số liên quan bằng object để giao diện module rõ ràng hơn. Ví dụ:

```hcl
variable "environment" {
  description = "Tên môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}

variable "compute" {
  description = "Cấu hình năng lực tính toán theo môi trường"
  type = object({
    instance_type = string
    min_size      = number
    max_size      = number
  })

  validation {
    condition = (
      var.compute.min_size >= 1 &&
      var.compute.max_size >= var.compute.min_size &&
      var.compute.max_size <= 20
    )
    error_message = "Số lượng máy phải hợp lệ và max_size không vượt quá 20."
  }
}

variable "database" {
  description = "Cấu hình database theo môi trường"
  type = object({
    instance_class        = string
    backup_retention_days = number
    deletion_protection   = bool
  })
}
```

Kiểu object giúp các giá trị cùng một nhóm được truyền như một đơn vị. Validation kiểm tra quan hệ giữa các trường, chẳng hạn `max_size` không nhỏ hơn `min_size`. Các điều kiện này bảo vệ module khỏi đầu vào vô lý, nhưng không thay thế policy cấp tổ chức. Ví dụ, policy production có thể yêu cầu `deletion_protection = true` và retention tối thiểu, dù object đầu vào vẫn cho phép giá trị khác ở môi trường dev.

Nếu validation cần tham chiếu biến khác hoặc điều kiện theo môi trường, cần bảo đảm phiên bản Terraform được sử dụng hỗ trợ biểu thức đó. Có thể đặt một số quy tắc tại root module hoặc policy engine khi chúng phụ thuộc vào nhiều thành phần hơn một module.

## 5. Ví dụ cấu hình riêng cho từng môi trường

Root module có thể khai báo các biến dùng chung trong `variables.tf`, còn mỗi môi trường cung cấp tệp `terraform.tfvars` riêng.

Ví dụ `environments/dev/terraform.tfvars`:

```hcl
environment = "dev"

compute = {
  instance_type = "t3.small"
  min_size      = 1
  max_size      = 2
}

database = {
  instance_class        = "db.t3.small"
  backup_retention_days = 1
  deletion_protection   = false
}
```

Ví dụ `environments/production/terraform.tfvars`:

```hcl
environment = "production"

compute = {
  instance_type = "m7i.large"
  min_size      = 3
  max_size      = 12
}

database = {
  instance_class        = "db.r7g.large"
  backup_retention_days = 14
  deletion_protection   = true
}
```

Hai tệp cung cấp giá trị khác nhau cho cùng một giao diện. Module không cần nhánh riêng cho `dev` hay `production` ở từng tài nguyên nếu hành vi có thể được điều khiển bằng tham số hợp lệ. Tuy nhiên, các quy tắc bắt buộc của production cần được kiểm tra riêng, tránh để một tệp biến sai vô tình làm giảm mức bảo vệ.

Chạy plan trong đúng thư mục môi trường và truyền tệp biến rõ ràng:

```bash
cd environments/production
terraform init
terraform validate
terraform plan -var-file="terraform.tfvars" -out="tfplan"
```

Pipeline thực tế cần xác nhận root module, backend, provider credentials và môi trường đích trước khi tạo plan. Không nên dựa vào thư mục hiện tại do người vận hành chọn thủ công mà không có kiểm tra.

## 6. Cô lập state, danh tính và quyền truy cập

Dùng chung mã không có nghĩa là dùng chung state hoặc credential. Mỗi môi trường nên có state và quyền truy cập phù hợp với ranh giới tin cậy của nó.

| Thành phần | Cách cô lập khuyến nghị |
|---|---|
| State backend | Key hoặc backend riêng theo môi trường; phân quyền đọc/ghi và khóa phù hợp |
| Cloud account/project | Tách account, subscription hoặc project khi cần ranh giới bảo mật mạnh |
| IAM role | Danh tính plan/apply riêng và giới hạn theo môi trường |
| Secrets | Secret path hoặc namespace riêng; quyền truy cập theo workload và môi trường |
| Pipeline environment | Approval, protected variables và runner phù hợp cho production |
| Artifact triển khai | Gắn với commit, module version và image digest; tránh thay đổi tag sau khi duyệt |

Ví dụ backend có thể dùng key riêng:

```hcl
# environments/dev/backend.tf
terraform {
  backend "s3" {
    bucket = "company-iac-state"
    key    = "dev/application/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
```

Production sử dụng key hoặc backend được phân quyền riêng, chẳng hạn `production/application/terraform.tfstate`. Cần cấu hình mã hóa, versioning, audit log, state locking và sao lưu theo khả năng backend. Không đặt secret trong tệp biến được commit; dùng secret manager hoặc credential ngắn hạn do CI/CD cấp.

Terraform workspace có thể hữu ích khi nhiều instance của cùng một cấu hình cần state riêng, nhưng tên workspace không tự tạo ranh giới bảo mật. Nếu dev và production cần account, quyền, backend hoặc quy trình phê duyệt khác nhau, hãy thiết kế các ranh giới đó tường minh thay vì chỉ dựa vào `terraform.workspace`.

## 7. Giữ nguyên phiên bản mô hình khi promotion giữa môi trường

Một nguyên tắc quan trọng là promotion nên chuyển cùng một phiên bản mã hoặc artifact qua các môi trường. Ví dụ, một commit hoặc module version được kiểm tra ở dev có thể được triển khai ở staging, sau đó được phê duyệt để triển khai ở production. Mỗi môi trường dùng tham số, state và credential riêng, nhưng tham chiếu cùng phiên bản logic.

```mermaid
flowchart TD
    A[Commit/module version] --> B[Kiểm tra và plan Dev]
    B --> C[Apply Dev và kiểm thử]
    C --> D[Plan Staging với cùng phiên bản]
    D --> E[Apply Staging và kiểm thử tích hợp]
    E --> F[Phê duyệt Production]
    F --> G[Plan Production với cùng phiên bản]
    G --> H[Review plan và apply]
    H --> I[Health check và quan sát]
```

Sơ đồ thể hiện promotion tuần tự. Có thể có nhánh kiểm thử song song hoặc nhiều bước phê duyệt, nhưng cần ghi lại phiên bản mã và artifact được dùng ở mỗi môi trường.

Không nên sửa module riêng khi đưa lên production chỉ để làm cho plan “trông đúng”. Nếu production cần một tham số khác, hãy truyền tham số đó qua cấu hình môi trường và review sự khác biệt. Nếu production thật sự cần một hành vi mới, thay đổi module phải đi qua kiểm thử và phát hành phiên bản mới như mọi thay đổi mã khác.

Với image hoặc container, hãy tham chiếu ID hoặc digest bất biến thay vì tag có thể bị ghi đè. Nhờ đó, staging và production có thể triển khai đúng artifact đã được kiểm thử.

## 8. Kiểm soát khác biệt giữa các môi trường

Khác biệt có chủ đích nên được liệt kê và kiểm tra. Những khác biệt ngoài danh mục cần được điều tra.

Ví dụ, nhóm có thể định nghĩa:

- Dev được phép dùng loại máy nhỏ, ít replica và backup retention ngắn.
- Staging gần production về cấu trúc mạng, phiên bản phần mềm và chính sách bảo mật để kiểm thử đáng tin cậy.
- Production cần mã hóa, backup, deletion protection, quyền tối thiểu, logging và phê duyệt apply.

Các quy tắc có thể được kiểm tra ở nhiều lớp:

1. **Validation trong Terraform:** kiểm tra kiểu, miền giá trị và quan hệ giữa các tham số.
2. **Policy-as-code:** kiểm tra các yêu cầu bắt buộc như không tạo storage công khai, yêu cầu encryption hoặc giới hạn region.
3. **Review plan:** xác nhận tài nguyên và giá trị thực tế phù hợp với môi trường đích.
4. **CI/CD guardrails:** bảo vệ branch, environment, approval và danh tính apply.
5. **Kiểm tra sau triển khai:** xác minh cấu hình thực tế và dịch vụ đang hoạt động đúng.

Không nên sao chép nguyên tệp biến production sang dev rồi sửa vài dòng. Hãy lưu mỗi môi trường như một cấu hình độc lập, có cùng schema và các giá trị được review. Cách này giúp phát hiện khi một môi trường thiếu tham số hoặc sử dụng giá trị mặc định ngoài ý muốn.

## 9. Phát hiện và xử lý configuration drift

Drift xuất hiện khi trạng thái thực tế khác với trạng thái được mô tả trong mã hoặc state. Trong môi trường có nhiều bản triển khai, thao tác thủ công ở một môi trường có thể làm môi trường đó lệch khỏi các môi trường khác.

Để phát hiện drift:

- Chạy plan định kỳ hoặc trước mỗi lần promotion để so sánh cấu hình với tài nguyên thực tế.
- Theo dõi thay đổi qua cloud audit log và sự kiện quản trị.
- Ghi nhận thay đổi khẩn cấp, người thực hiện và lý do.
- So sánh các tham số quan trọng giữa môi trường, phân biệt khác biệt được duyệt với sai lệch ngoài ý muốn.
- Không tự động apply một plan có thay đổi chưa được hiểu rõ, đặc biệt khi plan có hành động replace hoặc delete.

Khi phát hiện drift, cần xác định thay đổi thủ công có được giữ lại hay không. Nếu có, cập nhật mã hoặc tham số môi trường theo quy trình review. Nếu không, tạo plan để đưa tài nguyên về trạng thái mong muốn. Với production, cần đánh giá ảnh hưởng đến dịch vụ và dữ liệu trước khi áp dụng.

## 10. Các lỗi thường gặp khi dùng chung mô hình

| Lỗi | Hệ quả | Cách kiểm soát |
|---|---|---|
| Sao chép module cho từng môi trường | Mã và hành vi dần lệch nhau | Dùng chung module có version và truyền tham số riêng |
| Dùng cùng state cho dev và production | Quyền và phạm vi thay đổi bị trộn | Tách state/backend và phân quyền |
| Dùng workspace làm ranh giới bảo mật duy nhất | Người có quyền backend/provider có thể vượt qua ý định phân tách | Cô lập bằng account, IAM, backend và pipeline |
| Cho phép override tùy ý từ CLI hoặc CI variables | Plan dùng giá trị không được review | Quy định nguồn đầu vào và kiểm tra giá trị hiệu lực |
| Có nhiều boolean để thay đổi kiến trúc | Tổ hợp khó kiểm thử và khó dự đoán | Tách module chuyên trách hoặc dùng composition rõ ràng |
| Dùng tag artifact có thể thay đổi | Mỗi môi trường có thể nhận image khác nhau | Pin digest hoặc ID bất biến |
| Dùng default cho yêu cầu production bắt buộc | Có thể triển khai với mức bảo vệ thấp hơn | Bắt buộc truyền giá trị và kiểm tra policy |
| Sửa tay production nhưng không cập nhật mã | Drift kéo dài và khó tái tạo | Ghi nhận ngoại lệ và đồng bộ mã sau khi xử lý |

## 11. Danh sách kiểm tra trước khi triển khai nhiều môi trường

- [ ] Các môi trường dùng cùng module hoặc phiên bản mô hình đã được xác định.
- [ ] Tham số nào được phép khác nhau đã có danh mục và chủ sở hữu.
- [ ] Mỗi môi trường có cấu hình đầu vào riêng với cùng schema.
- [ ] CIDR, region, account, số lượng và các giá trị quan trọng được validation.
- [ ] Chính sách bắt buộc của production được kiểm tra bằng validation hoặc policy.
- [ ] State backend, IAM role, secrets và pipeline environment được cô lập phù hợp.
- [ ] Plan/apply chạy đúng root module và đúng môi trường đích.
- [ ] Promotion sử dụng cùng commit, module version và artifact đã được kiểm thử.
- [ ] Saved plan, state và output nhạy cảm được bảo vệ.
- [ ] Drift được phát hiện, điều tra và xử lý qua quy trình review.
- [ ] Sau apply có health check và bằng chứng xác minh.

Dùng chung mô hình hạ tầng giúp giảm lặp mã và giữ các môi trường nhất quán. Tham số riêng giúp mỗi môi trường đáp ứng nhu cầu vận hành, còn state, quyền truy cập và quy trình promotion được cô lập để kiểm soát tác động. Khi các khác biệt được khai báo, validation và review rõ ràng, nhóm có thể tái sử dụng cùng một mô hình mà vẫn biết chính xác cấu hình nào đang được áp dụng ở từng môi trường.
