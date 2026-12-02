# Tạo plan cho đúng commit, biến đầu vào, backend và môi trường

Terraform plan là bản mô tả những thay đổi Terraform dự kiến thực hiện đối với một state cụ thể. Trong CI/CD, plan chỉ có giá trị review khi được tạo từ đúng mã nguồn, đúng bộ biến đầu vào, đúng backend/state và đúng môi trường triển khai. Nếu một trong các yếu tố này bị lệch, reviewer có thể phê duyệt một thay đổi khác với thay đổi mà pipeline cuối cùng áp dụng.

Một quy trình an toàn cần liên kết bốn thông tin: **commit SHA**, **input values**, **backend/workspace**, và **environment/root module**. Pipeline phải checkout commit bất biến, chọn cấu hình biến phù hợp, khởi tạo đúng backend, tạo saved plan và lưu artifact có kiểm soát. Khi được phê duyệt, apply job phải sử dụng chính saved plan đó, cùng phiên bản Terraform và cùng state context.

Bài học này trình bày cách thiết kế quy trình plan/apply có thể truy vết, cách đồng bộ input và backend giữa các job, cách xử lý plan cũ khi state thay đổi, và cách bảo vệ plan artifact trong CI/CD.

## 1. Vì sao plan phải gắn với đúng bối cảnh triển khai?

Terraform plan không phải một bản preview chung cho mọi môi trường. Kết quả phụ thuộc vào nhiều yếu tố:

- **Mã nguồn:** resource, module, expression và cấu trúc HCL tại commit được checkout.
- **Input variables:** giá trị từ tfvars, environment variables hoặc nguồn cấp biến khác.
- **Provider selection:** phiên bản provider được chọn và ghi trong lock file.
- **Backend/state:** state mà Terraform đọc và dùng để tính toán thay đổi.
- **Workspace:** workspace đang được chọn nếu root module dùng workspace.
- **Environment:** dev, staging, production hoặc môi trường khác.
- **Toolchain:** phiên bản Terraform CLI và các dependency cần thiết.
- **Quyền truy cập:** credential và quyền đọc dữ liệu từ cloud/provider.

Cùng một commit có thể tạo plan khác nhau nếu input, state hoặc provider version khác. Vì vậy, chỉ lưu commit SHA là chưa đủ; pipeline cần ghi nhận toàn bộ bối cảnh quan trọng của plan.

### 1.1. Bốn câu hỏi trước khi tạo plan

Trước khi chạy plan, cần trả lời:

1. Pipeline đang checkout chính xác commit nào?
2. Terraform nhận những giá trị input nào?
3. Backend, state key và workspace nào đang được chọn?
4. Root module này đại diện cho môi trường nào?

Nếu không thể xác định rõ một trong các câu trả lời, chưa nên tạo plan để approval.

### 1.2. Plan và apply phải thuộc cùng một lần triển khai

~~~mermaid
flowchart TD
    A["Chọn commit SHA"] --> B["Checkout đúng commit"]
    B --> C["Chọn root module và environment"]
    C --> D["Khởi tạo đúng backend/workspace"]
    D --> E["Nạp đúng input và provider lock"]
    E --> F["Tạo saved plan"]
    F --> G["Lưu plan artifact + metadata"]
    G --> H["Review và approval"]
    H --> I["Apply chính saved plan"]
    I --> J["Ghi nhận kết quả và commit"]
~~~

Nếu sau approval, pipeline tạo một plan mới từ branch head hoặc input mới, nội dung được apply có thể khác nội dung reviewer đã xem. Khi cần thay đổi commit hoặc input, tạo plan mới và yêu cầu review lại.

## 2. Checkout đúng commit

Commit SHA xác định chính xác phiên bản source code. Pipeline nên checkout một SHA bất biến thay vì dựa vào tên branch có thể thay đổi trong lúc job chạy.

### 2.1. Ghi nhận commit đang được kiểm tra

Trong job plan, có thể ghi nhận:

~~~bash
git rev-parse HEAD
git status --short
~~~

Kết quả đầu tiên là commit SHA hiện tại. Kết quả thứ hai giúp xác nhận working tree không có thay đổi ngoài source đã checkout.

Pipeline nên lưu SHA này cùng plan artifact hoặc metadata của lần triển khai. Nếu repository có submodule hoặc dependency Git riêng, cần ghi nhận revision của chúng theo quy trình dependency của dự án.

### 2.2. Không checkout lại branch mới nhất ở apply job

Một branch như `main` có thể nhận commit mới sau khi plan đã được tạo. Nếu apply job checkout `main` lần nữa, mã nguồn tại thời điểm apply có thể khác mã nguồn đã tạo plan.

Thay vào đó:

- Plan job checkout commit SHA đã được chọn.
- Apply job checkout lại đúng SHA đó.
- Artifact plan được tạo từ lần checkout tương ứng.
- Pipeline xác minh SHA của apply job trùng metadata plan.
- Nếu SHA khác, dừng và tạo plan mới.

Không sử dụng một tên branch thay cho commit identity trong bước xác minh cuối.

### 2.3. Pull request commit và merge commit

Plan trên pull request có thể được tạo từ head commit của nhánh đề xuất hoặc từ merge commit mô phỏng việc hợp nhất với nhánh đích. Hai lựa chọn này có ý nghĩa khác nhau.

Nếu pipeline chỉ plan head commit, sau khi merge vào main có thể phát sinh commit mới hoặc thay đổi nội dung do merge. Plan cũ không còn đại diện cho source được triển khai.

Một quy trình có thể:

1. Tạo plan sơ bộ cho pull request để reviewer thấy tác động.
2. Sau khi merge, checkout commit thực tế trên nhánh được bảo vệ.
3. Tạo plan triển khai mới từ commit đó.
4. Review và approval theo môi trường.
5. Apply đúng plan vừa được duyệt.

Với môi trường production, plan triển khai sau merge thường là căn cứ rõ ràng hơn cho commit sẽ được đưa vào vận hành.

### 2.4. Không sửa source sau khi tạo plan

Nếu pipeline chạy formatter, generate file hoặc thay đổi HCL sau khi plan, source tree không còn giống trạng thái ban đầu. Nên hoàn thành mọi bước chuẩn hóa trước khi tạo plan.

Nếu có thay đổi source sau khi plan:

- Hủy plan artifact cũ.
- Tạo lại plan từ commit/source mới.
- Review lại diff.
- Không dùng approval cũ cho plan mới.

## 3. Chọn đúng root module và environment

Một repository có thể chứa nhiều root module. Mỗi root module là một đơn vị cấu hình được chạy Terraform riêng và thường có backend/state riêng.

Ví dụ:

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

Các thư mục trong `environments` có thể là root module. Thư mục `modules` chứa child module được root module gọi.

### 3.1. Working directory phải rõ ràng

Terraform đọc các file .tf trong working directory hiện tại. Nếu pipeline chạy từ repository root trong khi root module nằm ở `environments/production`, Terraform có thể không xử lý cấu hình mà nhóm dự định.

Trước các lệnh Terraform:

- Chuyển vào đúng root module.
- Ghi lại đường dẫn working directory.
- Xác nhận backend config thuộc môi trường đó.
- Xác nhận tfvars và các file input nằm đúng vị trí.

Không dựa vào tên job như `plan-production` để suy ra working directory; pipeline phải chọn path cụ thể.

### 3.2. Tách root module theo môi trường

Một cấu trúc phổ biến:

~~~text
environments/
├── dev/
│   ├── main.tf
│   ├── backend.tf
│   ├── variables.tf
│   ├── providers.tf
│   └── dev.tfvars
├── staging/
│   ├── main.tf
│   ├── backend.tf
│   ├── variables.tf
│   ├── providers.tf
│   └── staging.tfvars
└── production/
    ├── main.tf
    ├── backend.tf
    ├── variables.tf
    ├── providers.tf
    └── production.tfvars
~~~

Cách tổ chức này giúp mỗi môi trường có cấu hình, state và quy trình phê duyệt riêng. Root module có thể tái sử dụng cùng child module nhưng truyền input khác nhau.

### 3.3. Dùng workspace khi phù hợp

Nếu các môi trường có cùng cấu trúc root module và cùng mô hình quyền/backend, Terraform workspace có thể tách state theo workspace.

Pipeline cần chọn workspace tường minh:

~~~bash
terraform workspace show
terraform workspace select production
terraform workspace show
~~~

Kết quả cuối cần xác nhận workspace là `production`. Không để pipeline phụ thuộc vào workspace còn sót lại từ runner hoặc job trước.

Với môi trường có quyền cloud, approval hoặc vòng đời khác nhau, root module và backend riêng thường giúp ranh giới rõ hơn. Workspace tự nó không tạo ranh giới bảo mật hoặc credential.

## 4. Chọn backend và state đúng môi trường

Backend xác định nơi Terraform lưu state và cách truy cập state đó. Plan cho production phải đọc đúng production state; plan cho dev phải đọc đúng dev state.

### 4.1. Backend configuration là dữ liệu khởi tạo riêng

Backend được khởi tạo bằng `terraform init`. Backend configuration không thể dùng input variable hoặc local value như resource configuration vì backend được thiết lập trước khi Terraform đánh giá các biểu thức trong module.

Một root module có thể khai báo backend với partial configuration:

~~~hcl
terraform {
  required_version = ">= 1.10.0, < 2.0.0"

  backend "s3" {}
}
~~~

Ví dụ file `backend.hcl` cho production:

~~~hcl
bucket       = "org-terraform-state"
key          = "payments/production/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

`use_lockfile` là cơ chế native state locking của S3 backend và cần Terraform 1.10.0 trở lên. Nếu dùng backend khác hoặc phiên bản khác, cấu hình locking theo cơ chế backend hỗ trợ.

File backend chỉ nên chứa thông tin cấu hình cần thiết. Không đưa access key, secret key hoặc credential dài hạn vào file này.

### 4.2. Khởi tạo đúng backend trong plan job

~~~bash
terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
~~~

Lệnh trên:

- Khởi tạo backend được chỉ định.
- Dùng provider selection trong lock file.
- Không yêu cầu input tương tác.
- Sử dụng partial backend configuration đã chọn.

Nếu plan job dùng một backend config khác với apply job, hai job có thể thao tác lên hai state khác nhau. Pipeline cần dùng cùng file/cùng nội dung backend config cho cả hai giai đoạn.

### 4.3. Phân biệt backend config với provider credentials

Backend credentials dùng để truy cập nơi lưu state. Provider credentials dùng để đọc hoặc thay đổi tài nguyên cloud.

Hai loại quyền có thể khác nhau:

- Backend access cho phép đọc state và lấy/giữ lock theo backend.
- Provider access cho phép truy vấn tài nguyên trong plan.
- Apply access cho phép thay đổi resource theo kế hoạch.

Không đặt credential trong backend.hcl hoặc provider block. Dùng role, workload identity, OIDC hoặc credential chain được tổ chức phê duyệt.

### 4.4. State key phải phân biệt môi trường và root module

Ví dụ:

| Root module | State key |
|---|---|
| network/dev | network/dev/terraform.tfstate |
| network/production | network/production/terraform.tfstate |
| application/dev | application/dev/terraform.tfstate |
| application/production | application/production/terraform.tfstate |

Một state key bị dùng nhầm có thể khiến plan đọc hoặc thay đổi tài nguyên của môi trường khác. Ghi backend identity trong metadata plan để reviewer xác nhận trước approval.

### 4.5. Không đổi backend ngầm giữa plan và apply

Nếu backend config thay đổi sau plan, cần đánh giá lại state context. Không apply một plan đã được tạo từ state khác với backend mà apply job đang khởi tạo.

Khi chuyển backend, dùng quy trình migration riêng, backup state và xác nhận state đích. Không gộp chuyển backend với thay đổi hạ tầng thông thường nếu chưa có kế hoạch riêng.

## 5. Quản lý input variables theo môi trường

Input variables ảnh hưởng trực tiếp đến resource values và plan. Cần xác định nguồn của từng biến và giữ cùng giá trị giữa plan và approval.

### 5.1. Khai báo input rõ ràng

~~~hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}

variable "instance_type" {
  description = "Loại EC2 instance"
  type        = string
}

variable "desired_capacity" {
  description = "Số instance mong muốn"
  type        = number
}
~~~

Input nên có type, description và validation cần thiết. Giá trị môi trường cần được quản lý rõ ràng, tránh để default production vô tình được dùng ở dev hoặc ngược lại.

### 5.2. Dùng tfvars cho cấu hình không bí mật

Ví dụ `production.tfvars`:

~~~hcl
environment      = "production"
instance_type    = "m7i.large"
desired_capacity = 3
~~~

Tạo plan với file input rõ ràng:

~~~bash
terraform plan -input=false -var-file=production.tfvars -out=tfplan
~~~

Nếu dùng nhiều file biến, ghi rõ thứ tự nạp vì giá trị ở nguồn có độ ưu tiên cao hơn có thể ghi đè nguồn trước. Tránh để pipeline tự động chọn mọi file .tfvars trong thư mục nếu có thể dẫn tới nạp nhầm môi trường.

### 5.3. Không đưa secret vào tfvars được commit

Với biến nhạy cảm:

~~~hcl
variable "database_password" {
  description = "Mật khẩu database"
  type        = string
  sensitive   = true
}
~~~

Có thể cấp giá trị qua secret store của CI dưới dạng environment variable theo quy ước `TF_VAR_database_password`.

Ví dụ shell minh họa:

~~~bash
export TF_VAR_database_password="$DATABASE_PASSWORD"
terraform plan -input=false -var-file=production.tfvars -out=tfplan
~~~

`DATABASE_PASSWORD` cần được CI inject từ secret manager. Không in giá trị ra log, không đưa vào command line argument dễ bị ghi lại và không lưu trong file tfvars được commit.

### 5.4. Sensitive không có nghĩa là không còn trong plan/state

Terraform có thể che giá trị sensitive trong một số output, nhưng dữ liệu vẫn có thể được lưu trong state hoặc saved plan. Bảo vệ backend, plan artifact, JSON output, log và quyền download.

Không gửi plan binary hoặc plan JSON vào comment pull request công khai nếu chúng có thể chứa dữ liệu nhạy cảm.

### 5.5. Phân biệt input variables với provider credentials

`TF_VAR_*` dùng để truyền input variable của Terraform. Credential xác thực provider hoặc backend thường được cấp bằng cơ chế riêng của provider/SDK/backend.

Không dùng một biến input như aws_access_key trong tfvars để thay thế credential chain được quản lý. Ưu tiên role ngắn hạn và identity federation theo chính sách tổ chức.

## 6. Giữ input nhất quán giữa plan và apply

Saved plan lưu lại kế hoạch đã tính toán cùng các giá trị input cần cho kế hoạch đó. Khi apply saved plan, Terraform sử dụng chính kế hoạch đã tạo thay vì tính toán lại từ các biến mới.

Vì vậy, pipeline cần bảo đảm:

- Plan được tạo từ đúng tfvars.
- Secret inputs được cấp đúng tại thời điểm plan.
- Apply nhận đúng saved plan artifact.
- Apply không tự tạo plan mới.
- Nếu input thay đổi, phải tạo plan mới và review lại.

### 6.1. Không truyền bộ biến mới vào apply saved plan

Quy trình đúng:

~~~bash
terraform plan -input=false -var-file=production.tfvars -out=tfplan
terraform apply -input=false tfplan
~~~

Lệnh apply sử dụng file `tfplan`. Không thêm `-var` hoặc `-var-file` để cố thay input sau khi plan đã được tạo; khi dùng saved plan, các tùy chọn planning không được dùng để tạo lại nội dung kế hoạch.

### 6.2. Provider credentials vẫn cần ở apply

Mặc dù input values đã được lưu trong plan, apply vẫn cần xác thực để truy cập backend và provider. Apply job cần được cấp credential đúng môi trường và quyền cần thiết.

Điều này khác với việc thay đổi input variables. Credential là danh tính thực thi, còn biến là dữ liệu cấu hình đã được dùng để tạo plan.

### 6.3. Nếu secret thay đổi sau khi plan

Nếu secret input được rotate sau khi plan, saved plan vẫn chứa giá trị đã được dùng khi tạo kế hoạch. Không áp dụng plan cũ nếu secret đó không còn hợp lệ hoặc policy yêu cầu sử dụng giá trị mới.

Tạo plan mới với secret hiện hành, bảo vệ artifact và yêu cầu review lại nếu thay đổi ảnh hưởng tới cấu hình.

## 7. Tạo saved plan và lưu artifact

Lệnh plan nên tạo file kế hoạch có thể chuyển từ job plan sang job apply:

~~~bash
terraform plan -input=false -lock-timeout=5m -var-file=production.tfvars -out=tfplan
~~~

`-out=tfplan` lưu kế hoạch. Reviewer có thể xem nội dung bằng:

~~~bash
terraform show tfplan
~~~

Có thể tạo JSON để scanner hoặc policy engine phân tích:

~~~bash
terraform show -json tfplan > tfplan.json
~~~

Plan binary và JSON đều cần được xem là artifact nhạy cảm.

### 7.1. Lưu metadata cùng plan

Một manifest hoặc metadata của CI nên ghi:

| Trường | Giá trị cần ghi |
|---|---|
| Commit SHA | Commit chính xác đã checkout |
| Repository | Repository và revision |
| Root module | Working directory |
| Environment | dev/staging/production |
| Backend identity | Backend, bucket/container, state key hoặc workspace |
| Terraform CLI | Phiên bản CLI |
| Provider lock | Hash/revision của .terraform.lock.hcl |
| Input set | Tên file tfvars và version/identifier của secret bundle |
| Plan artifact | Tên artifact và checksum nếu nền tảng hỗ trợ |
| Created at | Thời điểm tạo plan |
| Approval | Người và thời điểm phê duyệt |

Không đưa secret values vào manifest. Chỉ ghi identifier hoặc version của secret bundle nếu cần truy vết.

### 7.2. Artifact phải gắn với pipeline run

Không dùng plan artifact từ một run khác chỉ vì tên file giống nhau. Gắn artifact với run ID, commit SHA, environment và state identity.

Apply job chỉ tải artifact từ pipeline run đã được approval. Nếu không thể chứng minh artifact thuộc đúng run, dừng apply.

### 7.3. Thời hạn và quyền truy cập artifact

Plan artifact cần:

- Quyền đọc giới hạn cho reviewer và apply job.
- Encryption at rest theo nền tảng CI.
- Retention ngắn phù hợp thời gian approval.
- Không được public.
- Không được chia sẻ qua kênh chat không kiểm soát.
- Có checksum hoặc cơ chế integrity nếu nền tảng hỗ trợ.
- Được xóa khi hết hạn hoặc khi plan bị thay thế.

## 8. Apply đúng saved plan đã được duyệt

Sau approval, apply job cần khôi phục đúng commit, đúng root module, đúng backend/workspace và tải đúng artifact plan.

~~~bash
terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
terraform apply -input=false -lock-timeout=5m tfplan
~~~

Đây là ví dụ khi apply job chạy trong một workspace sạch và cần khởi tạo backend lại. File backend config phải trỏ tới đúng state đã dùng khi plan.

### 8.1. Không tạo plan mới trong apply job

Nếu apply job chạy:

~~~bash
terraform apply -auto-approve
~~~

Terraform sẽ tự tạo một plan mới rồi apply. Đây không còn là saved plan mà reviewer đã xem trước đó.

Với quy trình có approval trên plan artifact, hãy truyền đường dẫn saved plan cho `terraform apply`. Nếu plan không còn hợp lệ, tạo plan mới và review lại.

### 8.2. Apply phải dùng cùng toolchain

Sử dụng cùng phiên bản Terraform CLI và provider selection đã dùng khi tạo plan. `required_version` và `.terraform.lock.hcl` giúp ràng buộc toolchain và provider.

Nếu apply job dùng CLI hoặc provider khác, saved plan có thể không được chấp nhận hoặc hành vi không còn tương ứng với môi trường đã review.

### 8.3. Xác minh trước khi apply

Apply job nên kiểm tra:

- Commit SHA trùng metadata plan.
- Environment và root module đúng.
- Backend identity và workspace đúng.
- Plan artifact thuộc đúng pipeline run.
- Terraform CLI version đúng.
- Provider lock file không thay đổi.
- Approval còn hiệu lực.
- Không có điều kiện dừng hoặc incident mới.

Nếu một điều kiện không khớp, dừng và yêu cầu tạo plan mới.

## 9. Plan có thể trở nên stale

Saved plan phản ánh state mà Terraform đã đọc khi tạo kế hoạch. Nếu state thay đổi trước apply, plan có thể không còn hợp lệ.

Ví dụ:

1. Pipeline A tạo plan cho production.
2. Một pipeline B apply thay đổi khác vào cùng state.
3. Pipeline A nhận approval sau đó.
4. Pipeline A cố apply saved plan cũ.

Terraform có thể từ chối vì state đã thay đổi kể từ khi plan được tạo. Đây là cơ chế bảo vệ để tránh áp dụng kế hoạch dựa trên snapshot cũ.

### 9.1. Khi plan stale

Quy trình xử lý:

1. Không cố ép apply plan cũ.
2. Xác định thay đổi nào đã cập nhật state.
3. Checkout lại commit cần triển khai.
4. Xác nhận input và backend vẫn đúng.
5. Tạo plan mới.
6. Review lại diff.
7. Yêu cầu approval mới theo policy.

Không dùng force unlock hoặc chỉnh state để làm cho plan cũ được chấp nhận. State locking và plan freshness bảo vệ tính nhất quán của quá trình triển khai.

### 9.2. Locking không giữ state bất biến trong suốt thời gian approval

Backend locking bảo vệ các thao tác Terraform trong lúc lock được giữ. Khi plan kết thúc, lock thường được giải phóng; state có thể thay đổi trong khoảng thời gian chờ approval.

Vì vậy, locking không bảo đảm saved plan vẫn hợp lệ vô thời hạn. Apply cần kiểm tra freshness và phải chấp nhận việc plan cũ bị từ chối.

### 9.3. Giới hạn concurrency theo state

Pipeline nên có concurrency group theo state identity hoặc root module để tránh nhiều lần apply đồng thời cùng state.

Ví dụ nguyên tắc:

- Chỉ một apply job được phép ghi vào một state tại một thời điểm.
- Các pipeline cũ có thể bị hủy hoặc yêu cầu re-plan khi commit mới xuất hiện.
- Không cho hai environment dùng chung state key.
- Plan artifact cũ phải bị đánh dấu hết hiệu lực khi có thay đổi state mới.

Backend lock vẫn cần được bật; concurrency control của CI là lớp bổ sung ở cấp workflow.

## 10. Tổ chức plan theo môi trường

Mỗi môi trường có thể khác nhau về input, backend, provider role và approval.

| Yếu tố | Dev | Staging | Production |
|---|---|---|---|
| Commit | Commit được chọn cho dev | Commit đã qua dev | Commit đã được xác nhận release |
| Input file | dev.tfvars | staging.tfvars | production.tfvars |
| Backend state | State dev riêng | State staging riêng | State production riêng |
| Provider identity | Role dev | Role staging | Role production |
| Approval | Theo policy | Reviewer/owner | Approval chặt hơn |
| Apply | Pipeline dev | Pipeline staging | Protected deployment |

Không nên dùng cùng một file tfvars hoặc state key cho mọi môi trường chỉ để giảm cấu hình. Khác biệt phải được thể hiện tường minh.

### 10.1. Promotion giữa môi trường

Một commit có thể được promote từ dev sang staging rồi production. Tuy nhiên, plan cần được tạo riêng cho mỗi môi trường vì input, state và quyền có thể khác nhau.

Không copy plan của dev để apply production. Saved plan được tạo từ state và input của môi trường cụ thể.

### 10.2. Production cần xác minh commit release

Production pipeline nên xác định commit được phê duyệt phát hành. Nếu có release tag, cần xác minh tag trỏ đúng commit SHA và tag không thể bị thay đổi theo policy repository.

Không lấy latest main tại thời điểm apply làm nguồn commit nếu plan đã được tạo từ một SHA khác.

## 11. Ví dụ chuỗi lệnh cho một root module production

Giả sử working directory là `environments/production`, file backend config là `backend.hcl`, file input không bí mật là `production.tfvars`.

### 11.1. Plan job

~~~bash
git rev-parse HEAD
terraform version
terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
terraform workspace show
terraform plan -input=false -lock-timeout=5m -var-file=production.tfvars -out=tfplan
terraform show tfplan
~~~

Trước khi plan, CI cần checkout commit SHA đã chọn và inject các secret inputs cần thiết. Nếu root module không dùng workspace, bước workspace show có thể được thay bằng xác minh backend/state identity phù hợp.

### 11.2. Approval

Reviewer kiểm tra:

- Commit SHA và release identity.
- Root module/environment.
- Backend và workspace/state key.
- Input file và secret bundle version.
- Resource create/update/replace/destroy.
- Policy scan và lint/security findings.
- Plan artifact thuộc đúng pipeline run.

Approval cần gắn với plan artifact cụ thể. Nếu artifact được tạo lại, approval cũ không tự động áp dụng cho nội dung mới.

### 11.3. Apply job

~~~bash
git rev-parse HEAD
terraform version
terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
terraform workspace show
terraform apply -input=false -lock-timeout=5m tfplan
~~~

Apply job cần tải `tfplan` từ đúng run đã được duyệt. So sánh SHA, environment, backend và version với metadata plan trước khi gọi apply.

## 12. Ví dụ pipeline hai job

Ví dụ dưới đây mô tả logic chung, không phụ thuộc một nền tảng CI cụ thể:

~~~yaml
plan_production:
  stage: plan
  variables:
    TF_IN_AUTOMATION: "true"
  script:
    - checkout_exact_commit
    - verify_commit_sha
    - cd environments/production
    - terraform version
    - terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
    - terraform plan -input=false -lock-timeout=5m -var-file=production.tfvars -out=tfplan
    - terraform show tfplan
    - write_plan_metadata
  artifacts:
    paths:
      - environments/production/tfplan
      - plan-metadata.json
    access: restricted
    expire_in: 1 day

apply_production:
  stage: deploy
  needs:
    - plan_production
  when: manual
  script:
    - checkout_same_commit
    - verify_commit_and_plan_metadata
    - cd environments/production
    - terraform version
    - terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
    - terraform apply -input=false -lock-timeout=5m tfplan
~~~

Tên command như `checkout_exact_commit`, `verify_commit_sha`, `write_plan_metadata` và `verify_commit_and_plan_metadata` là placeholder để mô tả logic. Thay chúng bằng cơ chế checkout, kiểm tra và artifact của nền tảng CI thực tế; không chạy nguyên văn các placeholder này.

Trong triển khai thật, cần bảo đảm:

- Plan job và apply job dùng cùng commit SHA.
- Artifact `tfplan` được chuyển từ đúng run.
- Cả hai job dùng cùng root module, backend config và workspace.
- Apply job nhận credential có quyền phù hợp.
- Artifact có ACL và retention an toàn.
- Approval gắn với chính plan được tạo.
- Nếu state thay đổi, pipeline yêu cầu plan mới.

## 13. Xử lý nhiều input sources có độ ưu tiên khác nhau

Terraform có nhiều cách cung cấp input variable: default, environment variables, variable files và command-line options. Khi cùng một biến xuất hiện ở nhiều nguồn, độ ưu tiên có thể làm giá trị cuối khác với điều người viết pipeline dự kiến.

### 13.1. Chọn một nguồn chính cho mỗi nhóm input

Một quy ước dễ review:

- Non-secret environment values: tfvars theo môi trường.
- Secret inputs: CI secret store được inject vào `TF_VAR_*`.
- Provider credentials: workload identity/role hoặc credential chain.
- Backend config: backend file hoặc tham số init không chứa secret.
- CLI flags: chỉ dùng cho override có chủ đích và được ghi nhận.

Không truyền cùng một biến từ nhiều nguồn nếu không có lý do rõ ràng.

### 13.2. Ghi nhận input identity

Không ghi secret value vào metadata. Có thể ghi:

- Tên tfvars file.
- Commit SHA của tfvars.
- Secret bundle/version identifier.
- Tên biến nhạy cảm được cấp.
- Environment được chọn.
- Pipeline run ID.

Nhờ đó reviewer biết plan dùng bộ input nào mà không nhìn thấy dữ liệu bí mật.

### 13.3. Tránh input không xác định

Nếu pipeline để biến bắt buộc chưa được cấp, Terraform có thể yêu cầu nhập tương tác hoặc báo lỗi. Dùng `-input=false` để CI không chờ prompt và cấp đầy đủ biến theo contract.

Không đặt default giả cho biến production quan trọng chỉ để plan chạy qua. Một input thiếu nên làm pipeline dừng với lỗi rõ ràng.

## 14. Phân biệt saved plan với plan text

Lệnh:

~~~bash
terraform plan
~~~

hiển thị plan trong terminal nhưng không tạo artifact có thể apply chính xác sau đó.

Lệnh:

~~~bash
terraform plan -out=tfplan
~~~

lưu saved plan. Đây là file cần chuyển sang apply job nếu muốn apply đúng nội dung đã review.

### 14.1. Không dùng text output làm đầu vào apply

Không thể đưa bản text từ terminal cho `terraform apply` để bảo đảm cùng một kế hoạch. Cần giữ saved plan binary và bảo vệ nó như artifact nhạy cảm.

### 14.2. Không sửa plan artifact

Không chỉnh sửa hoặc tái đóng gói nội dung saved plan bằng công cụ ngoài Terraform. Nếu cần thay đổi input hoặc cấu hình, tạo plan mới.

### 14.3. Plan JSON dùng cho phân tích, không thay thế saved plan

`terraform show -json tfplan` tạo biểu diễn JSON để policy engine hoặc scanner đọc. JSON này không phải file thay thế cho saved plan binary trong bước apply.

Giữ cả hai nếu workflow cần: binary cho apply, JSON cho policy analysis. Bảo vệ cả hai vì chúng có thể chứa thông tin nhạy cảm.

## 15. Các mã thoát và kết quả plan trong CI

Có thể dùng `-detailed-exitcode` để phân biệt trạng thái plan:

~~~bash
terraform plan -detailed-exitcode -out=tfplan
~~~

Theo chế độ này:

| Exit code | Ý nghĩa |
|---|---|
| 0 | Plan thành công và không có thay đổi |
| 1 | Lỗi |
| 2 | Plan thành công và có thay đổi |

CI phải xử lý exit code 2 như một plan hợp lệ có thay đổi, không được coi nó là lỗi chung. Nếu hệ thống CI mặc định đánh dấu mọi mã khác 0 là failed, cần cấu hình bước xử lý rõ ràng.

Dù không có thay đổi, pipeline vẫn nên lưu metadata và ghi nhận commit/environment đã được kiểm tra nếu đó là yêu cầu audit.

## 16. Bảo mật trong quy trình plan/apply

Saved plan và state có thể chứa thông tin nhạy cảm. Bảo vệ chúng trong toàn bộ vòng đời CI.

### 16.1. Quyền của plan job

Plan job thường cần:

- Đọc source repository.
- Tải provider/module.
- Đọc backend state và lấy lock theo backend.
- Đọc thông tin cloud cần thiết cho refresh/data source.
- Đọc secret inputs cần thiết.

Cấp quyền tối thiểu phù hợp với cấu hình. Không mặc định rằng plan job hoàn toàn không cần quyền backend ghi, vì một số backend cần quyền để tạo/giữ lock.

### 16.2. Quyền của apply job

Apply job có quyền thay đổi resource, do đó cần:

- Role/service identity riêng cho môi trường.
- Quyền giới hạn theo account/project và resource scope.
- Approval gate cho môi trường quan trọng.
- Credential ngắn hạn khi có thể.
- Audit log cho người phê duyệt và người thực thi.

Không cấp quyền apply cho job lint hoặc source scanner.

### 16.3. Bảo vệ artifact và log

- Không ghi plan binary hoặc JSON vào public artifact.
- Không in secret variables.
- Không commit state hoặc plan vào Git.
- Giới hạn người có quyền tải artifact.
- Dùng retention ngắn.
- Xóa artifact khi plan hết hiệu lực.
- Kiểm soát debug logging.
- Không gửi plan tới dịch vụ bên ngoài nếu chưa được phê duyệt.

### 16.4. Approval không thay thế identity validation

Người review có thể phê duyệt đúng nội dung plan nhưng pipeline vẫn có thể trỏ nhầm account hoặc backend. Trước apply, xác minh cả approval lẫn identity của môi trường thực thi.

## 17. Các lỗi thường gặp

### Checkout branch thay vì commit SHA

Branch có thể thay đổi giữa plan và apply. Dùng SHA bất biến và xác minh ở cả hai job.

### Plan dev nhưng apply production

Saved plan gắn với state và input cụ thể. Tạo plan riêng cho từng môi trường; không promote plan binary giữa state khác nhau.

### Backend config khác nhau giữa hai job

Plan và apply có thể nhìn hai state khác nhau. Dùng cùng backend identity và xác minh state key/workspace.

### Apply tạo plan mới

`terraform apply -auto-approve` không dùng saved plan đã review. Truyền file saved plan vào apply.

### Input thay đổi sau approval

Nếu input hoặc secret thay đổi, plan có thể không còn đại diện cho cấu hình được phê duyệt. Tạo plan mới và review lại.

### Provider lock file thay đổi

Provider selection khác có thể ảnh hưởng schema và plan. Dùng lock file đã commit và `-lockfile=readonly` trong job kiểm tra/triển khai khi phù hợp.

### Plan stale sau một apply khác

State đã thay đổi kể từ lúc tạo plan. Không force; tạo plan mới.

### Workspace còn sót từ runner trước

Pipeline có thể thao tác nhầm state. Chọn workspace tường minh và xác minh trước plan/apply.

### Artifact lấy từ pipeline run khác

Tên file giống nhau không bảo đảm cùng commit hoặc môi trường. Ràng buộc artifact với run ID và metadata.

### Lưu plan công khai

Plan có thể chứa secret và dữ liệu hạ tầng. Giới hạn ACL, encryption và retention.

## 18. Checklist review plan trước apply

Trước khi phê duyệt một plan, kiểm tra:

- [ ] Commit SHA được checkout là commit dự kiến.
- [ ] Pull request đã merge hoặc plan được tạo từ đúng merge/release commit.
- [ ] Working directory là root module cần triển khai.
- [ ] Environment được xác định rõ.
- [ ] Backend identity và state key đúng môi trường.
- [ ] Workspace được chọn và xác minh nếu có dùng.
- [ ] Terraform CLI version đáp ứng required_version.
- [ ] Provider lock file không bị thay đổi ngoài dự kiến.
- [ ] File tfvars đúng môi trường.
- [ ] Secret inputs đến từ secret store và không lộ trong log.
- [ ] Saved plan được lưu dưới đúng pipeline run.
- [ ] Plan artifact được bảo vệ và chưa hết hạn.
- [ ] Resource create/update/replace/destroy đã được review.
- [ ] Không có thay đổi state khác làm plan stale.
- [ ] Apply job sẽ dùng chính saved plan đã được duyệt.
- [ ] Apply identity có quyền đúng môi trường.
- [ ] Approval gắn với commit và plan artifact cụ thể.

## 19. Ghi nhớ

Một Terraform plan đáng tin cậy phải được tạo từ đúng commit, input, provider selection, backend/state, workspace và root module. Checkout commit SHA bất biến, chọn tfvars rõ ràng, cấp secret qua secret store, khởi tạo đúng backend và ghi metadata của lần plan.

Dùng `terraform plan -out=tfplan` để lưu kế hoạch đã review. Chuyển artifact đó an toàn sang apply job, checkout cùng commit, khởi tạo cùng backend/workspace và chạy `terraform apply tfplan`. Không tạo plan mới sau approval rồi coi đó là cùng kế hoạch.

Saved plan có thể stale khi state thay đổi; backend locking chỉ bảo vệ thao tác trong thời gian lock được giữ. Khi plan không còn hợp lệ, tạo lại và review lại. Tách quyền plan/apply, bảo vệ state và plan artifact, và xác minh environment identity ngay trước apply để tránh triển khai nhầm môi trường.
