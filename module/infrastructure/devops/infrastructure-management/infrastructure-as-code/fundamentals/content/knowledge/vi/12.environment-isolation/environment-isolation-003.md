# Phân tách trạng thái và danh tính thực thi giữa các môi trường

Một hệ thống thường có nhiều môi trường như development, staging và production. Chúng có thể dùng cùng một module IaC nhưng cần quản lý tài nguyên, dữ liệu trạng thái và quyền triển khai riêng. Nếu pipeline staging vô tình sử dụng state hoặc danh tính của production, một thay đổi được review cho staging có thể tác động đến tài nguyên production.

Tách biệt môi trường vì vậy cần được thực hiện ở nhiều lớp: **state và backend**, **cloud account hoặc project**, **danh tính và quyền thực thi**, **đầu vào cấu hình**, và **pipeline triển khai**. Chỉ đặt tên workspace là `production` hoặc khai báo biến `environment=prod` không đủ để tạo ranh giới bảo vệ.

Bài học dùng Terraform trên AWS để minh họa cách tổ chức các môi trường độc lập. Các nguyên tắc tương tự áp dụng cho Azure subscription, Google Cloud project, Pulumi stack và các công cụ IaC khác.

## 1. Vì sao cần tách biệt môi trường?

Development, staging và production có mục đích, dữ liệu và mức độ quan trọng khác nhau:

| Môi trường | Mục đích | Đặc điểm vận hành |
|---|---|---|
| Development | Phát triển tính năng và thử nghiệm sớm | Thay đổi thường xuyên, tài nguyên có thể ngắn hạn |
| Staging | Kiểm thử tích hợp và xác nhận trước phát hành | Cấu hình gần production, dùng dữ liệu kiểm thử được kiểm soát |
| Production | Phục vụ người dùng thật | Quyền hạn chặt, thay đổi có phê duyệt, yêu cầu sẵn sàng và khôi phục cao |

Nếu các môi trường dùng chung state hoặc danh tính có quyền quá rộng, một thao tác nhầm có thể vượt khỏi phạm vi dự kiến. Một số rủi ro thường gặp:

- Plan của staging đọc nhầm state production và đề xuất thay đổi trên tài nguyên production.
- Pipeline dùng nhầm AWS account, Azure subscription hoặc GCP project.
- Role dùng cho development có quyền ghi vào production.
- Bí mật và dữ liệu cấu hình của production bị đưa vào log hoặc artifact của môi trường khác.
- Một lần chạy đồng thời ghi đè hoặc xung đột state.
- Tài nguyên thử nghiệm bị tạo trong production gây phát sinh chi phí hoặc ảnh hưởng dịch vụ.
- Nhóm không thể xác định rõ ai có quyền triển khai vào môi trường quan trọng.

Tách biệt môi trường giúp giảm phạm vi tác động của lỗi, làm rõ quyền sở hữu và cho phép áp dụng mức phê duyệt phù hợp với từng môi trường.

## 2. Những lớp cần được tách biệt

Không nên xem môi trường chỉ là một giá trị trong tệp biến. Một thiết kế đầy đủ cần xem xét nhiều lớp:

| Lớp | Cách tách biệt | Câu hỏi cần trả lời |
|---|---|---|
| Cloud boundary | Account, subscription hoặc project riêng | Tài nguyên thuộc phạm vi cloud nào? |
| State | Backend và key/container riêng | Terraform đang theo dõi tài nguyên nào? |
| Identity | Role, service principal hoặc service account riêng | Pipeline đang thực thi với quyền của ai? |
| Configuration | Tệp biến và secret riêng | Đầu vào nào được dùng cho môi trường này? |
| Pipeline | Workflow, approval và protected environment riêng | Ai được phép tạo plan và apply? |
| Network và data | VPC/VNet, subnet, database và dữ liệu riêng | Lưu lượng và dữ liệu có bị trộn giữa môi trường? |

Mức độ tách biệt phụ thuộc yêu cầu tổ chức. Với hệ thống nhỏ, có thể dùng một account nhưng tách role, state và pipeline. Với production quan trọng, account hoặc project riêng thường tạo ranh giới rõ hơn vì policy và quyền được kiểm soát độc lập.

## 3. Tách state và backend theo môi trường

Terraform state lưu ánh xạ giữa resource trong cấu hình với tài nguyên thực tế. Mỗi môi trường nên có state riêng để một lần plan hoặc apply chỉ tác động đến tập tài nguyên thuộc môi trường đó.

Ví dụ, cùng một module ứng dụng được triển khai ba lần nhưng mỗi lần có backend key khác nhau:

| Môi trường | Backend bucket | State key |
|---|---|---|
| Development | `org-iac-state` | `orders/dev/terraform.tfstate` |
| Staging | `org-iac-state` | `orders/staging/terraform.tfstate` |
| Production | `org-iac-state` | `orders/prod/terraform.tfstate` |

Có thể dùng một bucket được bảo vệ với key riêng cho từng môi trường, hoặc dùng bucket/backend riêng khi cần ranh giới quyền mạnh hơn. Dù chọn cách nào, cần phân quyền đọc, ghi, khóa state, mã hóa và sao lưu phù hợp.

### 3.1. Khai báo backend

Trong root module, có thể khai báo backend S3 mà không ghi cứng thông tin xác thực:

```hcl
terraform {
  backend "s3" {}
}
```

Mỗi môi trường cung cấp một tệp cấu hình backend riêng. Ví dụ `backend/dev.s3.tfbackend`:

```hcl
bucket       = "org-iac-state"
key          = "orders/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

Tệp `backend/staging.s3.tfbackend` dùng key `orders/staging/terraform.tfstate`; tệp `backend/prod.s3.tfbackend` dùng key `orders/prod/terraform.tfstate`. Những tệp này chỉ chứa thông tin định tuyến backend không nhạy cảm và có thể được quản lý trong Git sau khi review. Không đặt access key, secret key hoặc session token trong backend configuration.

Ví dụ dùng S3 lock file yêu cầu phiên bản Terraform và backend hỗ trợ thuộc tính `use_lockfile`. Nếu tổ chức đang dùng cơ chế khóa khác, hãy cấu hình theo backend đã được phê duyệt và bảo đảm các lần ghi state được tuần tự hóa.

### 3.2. Khởi tạo đúng backend

Từ thư mục root module của môi trường development:

```bash
terraform init -backend-config=backend/dev.s3.tfbackend
```

Với staging hoặc production, pipeline phải truyền đúng tệp backend tương ứng. Không dựa vào cấu hình backend còn sót trên máy runner từ lần chạy trước.

Thay đổi backend là thao tác có ảnh hưởng đến state. Nếu cần chuyển state từ backend hoặc key cũ sang mới, phải lập kế hoạch, sao lưu, xác minh nguồn và đích, rồi dùng quy trình migration được kiểm soát. Không tùy tiện chạy `terraform init -reconfigure` hoặc `-migrate-state` chỉ để làm cho pipeline vượt qua lỗi khởi tạo.

### 3.3. Bảo vệ state

State cần được xem như dữ liệu nhạy cảm:

- Bật mã hóa khi lưu trữ và khi truyền theo khả năng backend.
- Giới hạn quyền đọc và ghi theo môi trường.
- Bật cơ chế khóa để tránh nhiều tiến trình cùng cập nhật.
- Bật versioning hoặc backup theo chính sách khôi phục.
- Ghi log truy cập và thay đổi backend.
- Không commit state vào Git hoặc đính kèm state vào pull request.
- Tránh in state hoặc giá trị nhạy cảm ra log pipeline.

Nếu dùng cùng một bucket cho nhiều môi trường, IAM policy nên giới hạn role của từng môi trường vào đúng prefix hoặc object key. Ví dụ role staging không nên có quyền đọc hoặc ghi `orders/prod/*`.

## 4. Tách cloud account, subscription hoặc project

Tách state giúp phân chia phạm vi Terraform quản lý. Tách cloud account hoặc project còn tạo ranh giới tài nguyên và policy ở cấp nền tảng.

Một mô hình AWS thường gặp:

| Môi trường | AWS account | Vai trò |
|---|---|---|
| Development | Account phát triển | Tài nguyên và dữ liệu thử nghiệm |
| Staging | Account tiền sản xuất | Kiểm thử tích hợp và phát hành |
| Production | Account sản xuất | Dịch vụ người dùng thật |

Mỗi account có VPC, database, IAM policy, log và quota riêng. Điều này giảm nguy cơ một thao tác xóa hoặc thay đổi trong account phát triển tác động trực tiếp đến production.

Trên Azure, có thể dùng subscription riêng cho từng môi trường hoặc nhóm workload. Trên Google Cloud, có thể dùng project riêng, đặt trong folder và organization policy phù hợp. Cấu trúc cụ thể cần theo mô hình quản trị cloud của tổ chức.

Tách account/project không loại bỏ mọi rủi ro. Các môi trường vẫn có thể chia sẻ DNS, identity provider, image registry, artifact repository hoặc dịch vụ nền tảng. Những kết nối dùng chung cần được xác định rõ, cấp quyền tối thiểu và kiểm tra trong plan.

## 5. Tách danh tính và quyền thực thi

Mỗi môi trường nên có danh tính triển khai riêng. Ví dụ, pipeline staging dùng role `iac-staging-deployer`, còn production dùng `iac-production-deployer`. Role production chỉ được cấp cho workflow được bảo vệ và có phê duyệt phù hợp.

### 5.1. Quyền tối thiểu

Role của từng môi trường chỉ nên có quyền cần thiết để quản lý tài nguyên thuộc phạm vi đó:

- Role development chỉ quản lý tài nguyên development.
- Role staging chỉ quản lý tài nguyên staging.
- Role production chỉ được dùng bởi pipeline production đã được phê duyệt.
- Quyền đọc state và quyền thay đổi tài nguyên được cấp theo nhu cầu.
- Quyền quản trị IAM, KMS, network hoặc policy nhạy cảm cần được tách và kiểm soát chặt hơn.

Không nên dùng một access key hoặc role quản trị toàn bộ tổ chức cho mọi môi trường. Nếu một credentials bị lộ hoặc một pipeline bị cấu hình sai, phạm vi quyền quá rộng sẽ làm tăng tác động.

### 5.2. Dùng danh tính ngắn hạn

Với CI/CD, ưu tiên federation hoặc OIDC để runner nhận credentials ngắn hạn thay vì lưu access key dài hạn trong secret variables. Trust policy nên giới hạn repository, branch, workflow hoặc protected environment được phép assume role.

Một luồng triển khai khái niệm:

```mermaid
flowchart TD
    A["Pipeline được kích hoạt"] --> B["Xác minh repository và branch"]
    B --> C["OIDC token"]
    C --> D["Assume role của môi trường"]
    D --> E["Kiểm tra account và role"]
    E --> F["Plan với state đúng môi trường"]
    F --> G["Review và phê duyệt"]
    G --> H["Apply bằng quyền được cấp"]
```

Danh tính dùng để truy cập backend state có thể khác với danh tính provider dùng để tạo tài nguyên. Terraform khởi tạo backend và provider theo các cấu hình xác thực riêng; cần xác minh cả hai. Không nên giả định rằng kiểm tra account của provider cũng chứng minh backend đang dùng đúng account hoặc role.

## 6. Cấu hình provider để giới hạn môi trường

Với AWS provider, có thể khai báo region, account ID mong đợi và role cần assume:

```hcl
variable "aws_region" {
  type = string
}

variable "expected_account_id" {
  type = string
}

variable "deployment_role_arn" {
  type = string
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.expected_account_id]

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

`allowed_account_ids` giúp provider từ chối làm việc nếu account hiệu lực không nằm trong danh sách cho phép. Role ARN và account ID phải được truyền từ cấu hình môi trường đã được bảo vệ và review.

Tệp biến development có thể chứa:

```hcl
aws_region          = "ap-southeast-1"
expected_account_id = "111122223333"
deployment_role_arn = "arn:aws:iam::111122223333:role/iac-dev-deployer"
```

Tệp staging và production có giá trị tương ứng. Account ID và role ARN thường không phải bí mật, nhưng vẫn là cấu hình có ảnh hưởng đến phạm vi triển khai nên phải được quản lý có kiểm soát. Không lưu credentials thực tế trong tệp biến.

Nếu provider có alias hoặc module dùng nhiều provider, phải kiểm tra từng provider configuration. Một provider phụ có thể trỏ sang account khác, vì vậy một kiểm tra duy nhất cho provider mặc định chưa đủ.

## 7. Tổ chức root module và cấu hình môi trường

Một cách tổ chức đơn giản là dùng chung module nhưng có root module riêng cho từng môi trường:

```text
infrastructure/
├── modules/
│   └── orders-service/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── environments/
    ├── dev/
    │   ├── main.tf
    │   ├── backend.s3.tfbackend
    │   └── environment.tfvars
    ├── staging/
    │   ├── main.tf
    │   ├── backend.s3.tfbackend
    │   └── environment.tfvars
    └── prod/
        ├── main.tf
        ├── backend.s3.tfbackend
        └── environment.tfvars
```

Mỗi `main.tf` gọi cùng module với các đầu vào riêng. Backend config xác định state key; provider config xác định account, region và role. Cấu trúc này giúp pipeline chọn đúng thư mục trước khi chạy Terraform.

Không cần sao chép toàn bộ mã module giữa các môi trường. Chỉ các giá trị thay đổi theo môi trường như CIDR, kích thước instance, số bản sao và ID account nên được cung cấp qua biến. Các chính sách nền tảng quan trọng có thể được dùng chung và kiểm tra bằng policy as code.

## 8. Workspace có đủ để tách biệt môi trường không?

Terraform workspace tạo nhiều state riêng cho cùng một cấu hình làm việc. Workspace có thể hữu ích khi các bản triển khai có cấu trúc tương tự và cùng quyền sở hữu. Tuy nhiên, workspace không tự tạo ranh giới bảo mật ở cấp cloud account, IAM role, backend permission hoặc pipeline.

| Tiêu chí | Workspace riêng | Root module/backend/identity riêng |
|---|---|---|
| State | Có thể tách state theo workspace | Tách theo backend key hoặc backend |
| Cloud account | Không tự tách | Có thể cấu hình account/project riêng |
| Danh tính | Không tự tách | Có thể dùng role riêng |
| Quyền truy cập | Thường phụ thuộc backend và pipeline dùng chung | Dễ giới hạn theo môi trường |
| Ranh giới vận hành | Phù hợp môi trường đơn giản, cùng chủ sở hữu | Phù hợp môi trường có yêu cầu tách biệt mạnh |

Nếu dùng workspace, pipeline cần xác minh workspace hiện tại trước khi plan/apply. Nhưng với production, nên cân nhắc root module, backend, account và role riêng để giảm khả năng chọn nhầm state hoặc dùng nhầm quyền.

Một lệnh `terraform workspace select prod` chỉ chọn state có tên đó trong backend hiện tại. Nó không xác minh account, role, region hoặc quyền của người chạy.

## 9. Bí mật và dữ liệu cấu hình riêng theo môi trường

Mỗi môi trường có thể cần mật khẩu database, API token, certificate hoặc khóa mã hóa khác nhau. Không nên dùng chung secret giữa dev, staging và production nếu có thể tách riêng.

Cách quản lý phù hợp:

- Lưu secret trong secret manager hoặc dịch vụ quản lý khóa.
- Cấp quyền đọc secret theo role của môi trường.
- Dùng credentials ngắn hạn và rotation theo chính sách.
- Không đưa secret vào Git, tfvars đã commit, plan artifact công khai hoặc log.
- Hạn chế output nhạy cảm và bảo vệ state vì giá trị secret có thể được lưu trong state.
- Dùng dữ liệu giả lập hoặc đã ẩn danh trong development và staging; không sao chép dữ liệu production tùy tiện.

Nếu một ứng dụng staging cần truy cập secret staging, role staging chỉ nên đọc path hoặc secret tương ứng. Không cấp quyền đọc toàn bộ namespace secret của production.

## 10. Cổng kiểm tra trước khi plan và apply

Trước khi Terraform thay đổi hạ tầng, pipeline nên kiểm tra tối thiểu:

1. Môi trường được chọn có hợp lệ và được phép triển khai từ branch/workflow hiện tại không?
2. Backend bucket, key hoặc workspace có đúng môi trường không?
3. Account, subscription hoặc project có đúng ID mong đợi không?
4. Provider và backend đang dùng danh tính nào?
5. Role có đúng role triển khai của môi trường và có quyền tối thiểu không?
6. Region và tệp biến có khớp với môi trường không?
7. Plan có chỉ tác động đến tài nguyên thuộc phạm vi dự kiến không?

Ví dụ preflight AWS rút gọn:

```bash
set -euo pipefail

: "${EXPECTED_ACCOUNT_ID:?missing expected account}"
: "${EXPECTED_ROLE_NAME:?missing expected role}"
: "${EXPECTED_REGION:?missing expected region}"

IDENTITY="$(aws sts get-caller-identity)"
ACCOUNT_ID="$(printf '%s' "$IDENTITY" | jq -r '.Account')"
CALLER_ARN="$(printf '%s' "$IDENTITY" | jq -r '.Arn')"

if [ "$ACCOUNT_ID" != "$EXPECTED_ACCOUNT_ID" ]; then
  echo "Wrong AWS account for selected environment" >&2
  exit 1
fi

case "$CALLER_ARN" in
  *":assumed-role/$EXPECTED_ROLE_NAME/"*) ;;
  *)
    echo "Wrong deployment role for selected environment" >&2
    exit 1
    ;;
esac

if [ "$AWS_REGION" != "$EXPECTED_REGION" ]; then
  echo "Wrong AWS region for selected environment" >&2
  exit 1
fi

terraform init -backend-config="$BACKEND_CONFIG"
terraform validate
terraform plan -var-file="$ENVIRONMENT_TFVARS" -out=tfplan
```

Script giả định runner đã được cấp credentials bằng cơ chế an toàn, có `jq`, và các biến mong đợi đến từ protected environment hoặc cấu hình pipeline đã được review. `BACKEND_CONFIG` và `ENVIRONMENT_TFVARS` phải được chọn theo cùng một môi trường. Trong hệ thống có backend role riêng hoặc provider assume role, cần xác minh danh tính và phạm vi của từng phần độc lập.

Plan chỉ nên được apply sau khi reviewer xác nhận account, state, role và phạm vi thay đổi. Nếu đầu vào, state hoặc cấu hình thay đổi sau khi tạo plan, cần tạo và review plan mới.

## 11. Pipeline và phê duyệt riêng cho production

Pipeline có thể dùng cùng các bước kiểm tra nhưng đặt điều kiện khác nhau theo môi trường:

| Bước | Development | Staging | Production |
|---|---|---|---|
| Trigger | Pull request hoặc nhánh phát triển | Merge vào nhánh phát hành | Release hoặc workflow được bảo vệ |
| Credentials | Role dev | Role staging | Role production ngắn hạn |
| Plan | Tự động | Tự động và review | Tự động, review bắt buộc |
| Approval | Có thể không cần cho thay đổi nhỏ | Theo chính sách | Người có thẩm quyền phê duyệt |
| Apply | Sau kiểm tra CI | Sau review | Sau approval và trong cửa sổ triển khai nếu cần |
| Post-check | Kiểm tra chức năng cơ bản | Kiểm thử tích hợp | Smoke test, health check và quan sát chặt |

Job production nên sử dụng protected environment, branch protection và approval rules của nền tảng CI/CD. Người phê duyệt cần xem plan thực tế, bao gồm thao tác tạo, sửa, thay thế và xóa. Không dùng một biến đầu vào tự do để cho phép workflow bất kỳ assume role production.

## 12. Khi cần thay đổi hoặc di chuyển tài nguyên giữa môi trường

Tách biệt môi trường không có nghĩa là có thể sao chép state từ dev sang production. Mỗi môi trường có tài nguyên, ID, secret, dữ liệu và vòng đời riêng.

Khi cần tạo một môi trường mới, quy trình thường là:

1. Tạo account/project hoặc xác định phạm vi cloud được cấp.
2. Cấp role và policy riêng cho môi trường.
3. Tạo backend và state mới với quyền truy cập riêng.
4. Khởi tạo root module với cấu hình đầu vào đã review.
5. Tạo plan và xác nhận tài nguyên sẽ được tạo trong đúng phạm vi.
6. Apply và kiểm tra trạng thái thực tế.
7. Thiết lập giám sát, backup và quy trình khôi phục.

Nếu cần di chuyển một tài nguyên từ môi trường này sang môi trường khác, phải đánh giá dữ liệu và phụ thuộc. Thông thường, tài nguyên được tạo mới trong môi trường đích rồi chuyển dữ liệu theo quy trình ứng dụng. Không dùng một state để đồng thời quản lý hai bản tài nguyên độc lập và không sao chép state như cách nhân bản môi trường.

## 13. Những lỗi thường gặp

- **Chỉ đổi biến environment:** giá trị `environment=prod` không ngăn provider hoặc backend trỏ nhầm nơi khác.
- **Dùng chung state:** các môi trường có thể tác động lên cùng tập tài nguyên hoặc gây xung đột khi chạy song song.
- **Dùng chung role quản trị:** pipeline dev có thể có quyền ghi production.
- **Tin rằng workspace là ranh giới bảo mật:** workspace chủ yếu tách state, không tách account hoặc quyền.
- **Bỏ qua danh tính backend:** provider có thể đúng account nhưng backend lại đọc state từ phạm vi khác.
- **Lưu credentials trong backend config hoặc tfvars:** bí mật có thể bị commit hoặc xuất hiện trong log.
- **Không kiểm tra provider alias:** một provider phụ có thể triển khai sang account ngoài dự kiến.
- **Dùng plan cũ:** plan được tạo với state và đầu vào trước đó có thể không còn phù hợp.
- **Không có phê duyệt production:** một thao tác apply tự động có thể vượt qua kiểm soát thay đổi.
- **Sao chép dữ liệu production vào môi trường thấp hơn:** có thể làm lộ dữ liệu và mở rộng quyền truy cập không cần thiết.

## Kết luận

Phân tách trạng thái và danh tính thực thi là nền tảng để quản lý IaC an toàn qua nhiều môi trường. Mỗi môi trường cần state/backend, account hoặc project, role, đầu vào và pipeline được xác định rõ. Terraform workspace có thể hỗ trợ tổ chức state nhưng không thay thế ranh giới cloud và quyền truy cập. Khi pipeline xác minh đúng backend, account, role, region và biến trước plan/apply, đồng thời áp dụng quyền tối thiểu và phê duyệt production, nhóm giảm được nguy cơ triển khai nhầm môi trường và giới hạn phạm vi tác động của sự cố.
