# Tách cấu hình môi trường và bảo vệ credentials, state

## 1. Mục tiêu của bài học

Khi dùng API và Terraform để quản lý Datadog, một thay đổi có thể nhắm sai môi trường dù code HCL hợp lệ. Nguyên nhân có thể là chọn nhầm file biến, dùng credential production trong job development hoặc khởi tạo backend trỏ tới state khác.

Bài này hướng dẫn tách bốn phần: cấu hình môi trường, danh tính gọi Datadog, nơi lưu state và artifact của quá trình plan/apply. Mục tiêu là biết rõ **thay đổi sẽ đi đâu**, **ai đang thực hiện**, **state nào được đọc/ghi** và **dữ liệu nhạy cảm tồn tại ở đâu**.

Sau bài học, bạn cần:

- Phân biệt tag môi trường với ranh giới quyền.
- Tổ chức root configuration, biến và backend theo phạm vi quản lý.
- Cấp credential cho provider và backend mà không đưa secret vào source.
- Hiểu giới hạn của `sensitive`, state, plan và ephemeral values.
- Thiết kế locking, quyền đọc/ghi, lưu phiên bản và phục hồi state.
- Lập bộ kiểm tra để phát hiện job đang nhắm sai môi trường.

Tên bucket, tài khoản, đường dẫn và ID trong bài là **ví dụ giả lập**. Thông tin tính năng được đối chiếu ngày 29/11/2026; cần kiểm tra Terraform, provider, backend và organization thực tế. Bài không tạo backend, credential hoặc tài nguyên thật.

## 2. Tách bốn mặt phẳng quản lý

| Thành phần | Câu hỏi | Ví dụ giả lập |
| --- | --- | --- |
| Cấu hình mục tiêu | Muốn tạo hoặc sửa gì? | Monitor checkout cho env dev |
| Datadog identity | Danh tính nào gọi API, được sửa phạm vi nào? | Service account của job dev |
| State backend identity | Danh tính nào đọc/ghi state? | Vai trò lưu trữ state dev |
| Artifact và tiến trình | Plan, log và workspace chạy ở đâu? | Job CI dành cho dev |

Hai credential khác nhau có thể cần cho cùng một lần chạy: một cho Datadog provider, một cho backend lưu state. Có quyền đọc state không đồng nghĩa có quyền sửa Datadog; có quyền sửa Datadog cũng không tự cấp quyền vào kho state.

```mermaid
flowchart LR
    A["Root và biến của môi trường"] --> B["Terraform run"]
    C["Danh tính gọi Datadog"] --> B
    D["Danh tính truy cập backend"] --> B
    B --> E["Datadog API và tài nguyên"]
    B --> F["State đúng môi trường"]
    B --> G["Plan, log và artifact"]
```

Một tag như `env:dev` giúp nhận diện dữ liệu hoặc tài nguyên. Nó không tự ngăn credential có quyền rộng sửa tài nguyên production. Một key state có chữ `dev` cũng không tự giới hạn quyền nếu danh tính backend có thể đọc mọi key.

Vì vậy, hồ sơ môi trường phải có cả tên và quyền thực tế, không chỉ quy ước đặt tên.

## 3. Chọn đơn vị tách môi trường

Terraform CLI workspace cho phép nhiều state trong một cấu hình với backend hỗ trợ. HashiCorp lưu ý đây không phải lựa chọn phù hợp cho deployment cần credentials và access controls riêng. [Terraform Workspaces](https://developer.hashicorp.com/terraform/language/state/workspaces)

Một cấu trúc tự soạn cho hai môi trường:

```text
observability/
  modules/
    checkout-monitoring/
  environments/
    dev/
      main.tf
      variables.tf
      values.tfvars
      backend.hcl
      .terraform.lock.hcl
    prod/
      main.tf
      variables.tf
      values.tfvars
      backend.hcl
      .terraform.lock.hcl
```

Đây là cây thư mục minh họa, không mô tả các file đang tồn tại trong workspace người học. Module dùng chung chứa logic có thể tái sử dụng; mỗi root có đầu vào, state và cách cấp quyền được quyết định riêng.

| Cách tổ chức | Điều cần đánh giá |
| --- | --- |
| Một root và nhiều file biến | Job phải ràng buộc đúng biến, backend và credential |
| Root riêng theo môi trường | Cần giữ phần dùng chung trong module và tránh drift cấu trúc |
| CLI workspaces | Có state riêng nhưng không tự tạo ranh giới credential |
| HCP Terraform workspaces | Có mô hình quản lý run/state/variables riêng, cần cấu hình quyền theo hệ thống đó |

Không đồng nhất Terraform CLI workspace với mọi sản phẩm cũng dùng chữ “workspace”. Cần biết đơn vị nào đang giữ state, variables, runner và quyền.

## 4. Tách cấu hình không bí mật khỏi credential

Ví dụ phần cấu hình provider không chứa secret:

```hcl
terraform {
  required_version = ">= 1.10.0, < 2.0.0"

  required_providers {
    datadog = {
      source  = "DataDog/datadog"
      version = "= 4.31.0"
    }
  }
}

provider "datadog" {
  api_url = var.datadog_api_url
}

variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "environment phải là dev hoặc prod."
  }
}

variable "datadog_api_url" {
  type = string
}

locals {
  common_tags = [
    format("env:%s", var.environment),
    "managed_by:terraform"
  ]
}
```

Provider 4.31.0 là release đã được đối chiếu cho ví dụ; mỗi dự án cần chọn và kiểm chứng version phù hợp. Provider nhận `api_url` theo API host của Datadog site. [Datadog provider](https://registry.terraform.io/providers/DataDog/datadog/latest/docs)

Ví dụ `values.tfvars` không bí mật:

```hcl
environment     = "dev"
datadog_api_url = "https://api.datadoghq.eu"
```

API URL trong ví dụ là một site cụ thể để minh họa. Cùng URL không chứng minh cùng organization; danh tính và cấu hình thực tế vẫn cần được xác nhận.

Giá trị môi trường còn phải được đưa vào query, tên hoặc tham số resource theo thiết kế. Chỉ tạo local tag chưa làm mọi monitor tự lọc đúng env.

## 5. Chọn file biến tường minh và hiểu precedence

Terraform tự nạp một số file như `terraform.tfvars` và `*.auto.tfvars`; các nguồn giá trị có thứ tự ưu tiên. Có thể chọn file bằng `-var-file`. [Input variables](https://developer.hashicorp.com/terraform/language/values/variables)

Nếu đặt cả `dev.auto.tfvars` và `prod.auto.tfvars` trong cùng root, Terraform có thể đọc cả hai theo quy tắc của nó. Không nên dùng cách đặt tên đó như một menu chọn môi trường.

Một lệnh plan minh họa trong root đã được chuẩn bị:

```text
terraform plan -var-file=values.tfvars -out=review.tfplan
```

Trong pipeline, tránh để người chạy tự ghép các phần không liên quan:

```text
Lựa chọn "dev" phải trỏ tới cùng một bộ đã được kiểm soát:
- root dev
- variables dev
- backend dev
- danh tính Datadog dev
- danh tính backend dev
- nơi lưu artifact dev
```

Kiểm tra các giá trị kế thừa từ runner, biến môi trường, file tự nạp và variable set của nền tảng CI. Không cần in giá trị secret; cần xác nhận nguồn nào đang cấp cấu hình.

Một phép validation cho `environment` chỉ kiểm tra giá trị nằm trong tập cho phép. Nó không chứng minh token đang thuộc organization mong muốn hoặc backend đang trỏ đúng key.

## 6. Cấp credential theo danh tính công việc

Datadog provider hỗ trợ API/application key qua `DD_API_KEY`, `DD_APP_KEY`, cùng các cơ chế token hoặc federation tùy cấu hình và khả năng được hỗ trợ. Cần đọc precedence và điều kiện của provider version đang dùng. [Provider authentication](https://registry.terraform.io/providers/DataDog/datadog/latest/docs)

Mẫu ràng buộc giả lập:

| Job | Danh tính Datadog | Danh tính backend |
| --- | --- | --- |
| Dev plan/apply | Service account được giao cho dev | Chỉ state và lock liên quan dev |
| Prod plan/apply | Service account được giao cho prod | Chỉ state và lock liên quan prod |
| Kiểm tra code không cần API | Không cấp credential Datadog nếu không cần | Không cấp state nếu không cần |

Runner nhận secret qua cơ chế được tổ chức quản lý. Không đưa giá trị thật vào HCL, file biến đã commit hoặc tham số lệnh được ghi lại.

Một credential production có thể ghi vào cùng organization với dev nếu quyền thực tế cho phép. Tách tên secret thành `DEV_TOKEN` và `PROD_TOKEN` chỉ là tổ chức dữ liệu; còn phải xác nhận các danh tính có phạm vi quyền phù hợp.

Nếu dùng federation hoặc credential ngắn hạn, vẫn cần quản lý mapping danh tính, scope, TTL và ai có thể chạy job. Giảm secret tĩnh không thay thế kiểm soát quyền của runner.

Khi chẩn đoán, ghi credential ID, loại danh tính và phạm vi, không ghi secret. Kiểm tra biến xác thực cũ còn sót trên runner vì nó có thể ảnh hưởng cơ chế xác thực được provider chọn.

## 7. State là dữ liệu cần được bảo vệ

State giữ ánh xạ giữa resource address và đối tượng remote, cùng các thuộc tính phục vụ quản lý. Nó có thể chứa thông tin nhạy cảm. Local state được lưu dạng plaintext; việc chia sẻ cần xét người có quyền đọc và các bản sao. [Manage sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)

Các đường tồn tại cần kiểm kê:

| Nơi | Điều cần quản lý |
| --- | --- |
| State hiện tại | Quyền đọc/ghi và tính toàn vẹn |
| Backup hoặc version cũ | Có thể còn giá trị đã được thay |
| Plan đã lưu | Có thể chứa input và thuộc tính nhạy cảm |
| Thư mục làm việc | Backend metadata, cache và file tạm |
| Log/debug/crash output | Có thể lộ nội dung cấu hình hoặc response |
| Artifact CI | Người tải được, thời hạn và nơi sao chép |
| Máy cá nhân | Quyền local, backup và cleanup theo quy trình |

Quyền ghi state có tác động khác quyền đọc. Người có thể làm sai ánh xạ hoặc thay state có thể gây ảnh hưởng lần chạy tiếp theo. Thiết kế cần bảo vệ cả tính bí mật lẫn tính toàn vẹn.

Đừng gửi state vào ticket để minh họa một lỗi nhỏ. Trích phần metadata tối thiểu được phép hoặc dùng cơ chế chia sẻ có kiểm soát.

## 8. Sensitive và ephemeral giải quyết hai việc khác nhau

`sensitive = true` làm Terraform che giá trị ở các đầu ra giao diện phù hợp; nó không loại bỏ giá trị khỏi state hoặc plan. `ephemeral` dùng để không lưu giá trị vào state/plan trong các context được hỗ trợ; variables có khả năng này từ Terraform 1.10. [Sensitive và ephemeral values](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)

Ví dụ một input credential tạm cho provider, dùng khi dự án chọn truyền qua variable:

```hcl
variable "datadog_run_token" {
  type      = string
  sensitive = true
  ephemeral = true
}

provider "datadog" {
  api_url      = var.datadog_api_url
  bearer_token = var.datadog_run_token
}
```

Đây là **phương án thay thế** cho cách provider lấy credential từ môi trường, không cần cấu hình chồng nhiều nguồn. Cần provider version hỗ trợ token và Terraform đáp ứng yêu cầu.

Ephemeral values chỉ được tham chiếu ở các context cho phép, gồm provider configuration. Không thể đưa giá trị ephemeral vào mọi resource argument tùy ý. Write-only argument còn phụ thuộc resource/provider cụ thể. [Ephemeral contexts](https://developer.hashicorp.com/terraform/language/manage-sensitive-data#omit-values-from-state-and-plan-files)

So sánh mục tiêu:

| Mục tiêu | Cơ chế cần đánh giá |
| --- | --- |
| Không hiện secret trong output thông thường | Sensitive và kiểm soát logging |
| Không lưu input tạm vào state/plan | Ephemeral ở context hợp lệ |
| Không commit secret | Cách cấp secret, review và quản lý repository |
| Không cho người ngoài xem state | Backend access control và quản lý bản sao |
| Credential hết hiệu lực | Thu hồi hoặc TTL tại hệ thống phát hành |

Cách lấy secret không bảo đảm mọi dữ liệu liên quan trong cấu hình đều được xử lý giống nhau. Nếu token bị chèn vào message, output hoặc thuộc tính resource thông thường, phải đánh giá đường đó riêng.

## 9. Backend configuration không giống input variables

Backend được chọn trong `terraform` block. Backend block không tham chiếu trực tiếp input variables, locals hoặc data source attributes. Backend cũng có cơ chế cấp credential riêng theo loại. [Backend configuration](https://developer.hashicorp.com/terraform/language/backend)

Ví dụ khai báo partial backend:

```hcl
terraform {
  backend "s3" {}
}
```

Thông tin không bí mật của từng môi trường có thể được quản lý riêng trong file cấu hình backend phù hợp. Không nhét access key hoặc secret key vào file đó.

Một lần khởi tạo minh họa:

```text
terraform init -backend-config=backend.hcl
```

Lệnh này có thể truy cập hoặc cấu hình state backend. Chỉ dùng trong root và môi trường đã được chuẩn bị; bài không thực thi lệnh.

HashiCorp cảnh báo credential đặt trong backend configuration hoặc `-backend-config` có thể được lưu vào thư mục `.terraform` và plan. Nên dùng cơ chế credential được backend hỗ trợ như môi trường hoặc danh tính của runner. [Backend credentials](https://developer.hashicorp.com/terraform/language/backend/s3#credentials-and-shared-configuration)

Khi đổi backend, cần phân biệt:

- Chọn lại cấu hình backend cho root.
- Di chuyển state hiện có sang nơi khác.
- Tạo một state mới.
- Khôi phục state từ bản sao.

Các việc đó có tác động khác nhau. Không sửa key rồi chạy tiếp mà chưa xác định state cũ phải được giữ hoặc di chuyển thế nào.

## 10. Ví dụ S3: key riêng, quyền riêng, lock và phiên bản

Ví dụ file `backend.hcl` giả lập:

```hcl
bucket       = "example-observability-state"
key          = "datadog/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

Tên bucket chỉ để minh họa. Backend không tự tạo toàn bộ hạ tầng lưu trữ và quyền cần thiết; phải chuẩn bị theo môi trường thực tế.

S3 backend hỗ trợ lockfile qua `use_lockfile`. HashiCorp khuyến nghị bật bucket versioning để hỗ trợ phục hồi khi xóa nhầm hoặc có lỗi vận hành. Quyền state và lockfile cần được cấp theo backend documentation. [S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3)

Bảng thiết kế:

| Lớp | Điều cần chốt |
| --- | --- |
| Địa chỉ | Bucket/key đúng môi trường |
| Truy cập | Danh tính dev chỉ có phần state được giao |
| Mã hóa | Cơ chế at rest và quyền với khóa nếu áp dụng |
| Truyền tải | Kênh bảo vệ theo backend |
| Lock | Cấu hình và quyền thao tác lock |
| Version/backup | Chính sách giữ và phục hồi |
| Audit | Ai đọc, ghi hoặc thay cấu hình |
| Bản sao cũ | Ai còn truy cập và thời hạn giữ |

Key `datadog/dev/...` và `datadog/prod/...` trong cùng bucket không tạo ranh giới nếu IAM vẫn cho đọc/ghi cả bucket. Muốn tách quyền, policy và danh tính phải thực thi phạm vi đó.

Versioning giúp phục hồi nhưng cũng giữ bản cũ có thể chứa dữ liệu nhạy cảm. Khi xử lý một secret đã lộ, xem cả version và backup theo quy trình tổ chức.

Terraform locking phụ thuộc backend hỗ trợ. Không dùng `-lock=false` để vượt một lock đang có; force unlock chỉ phù hợp khi xác định lock của chính công việc đã bị bỏ lại, tránh tạo nhiều writer. [State Locking](https://developer.hashicorp.com/terraform/language/state/locking)

Lock ngăn ghi đồng thời theo cơ chế backend; nó không kiểm tra một job đang nhắm đúng dev hay prod.

## 11. Plan và artifact cần cùng ranh giới với môi trường

Saved plan chứa cấu hình, input và giá trị liên quan tới thay đổi; thông tin nhạy cảm có thể tồn tại trong file dù terminal đã che. HashiCorp yêu cầu coi saved plan là artifact có thể nhạy cảm. [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan)

Một pipeline nên gắn plan với:

```text
Commit:
Root:
Environment:
Backend identity/location:
Datadog organization/site:
Danh tính provider:
Provider lock và toolchain:
Plan artifact ID/digest:
Thời điểm và người review:
```

Không lấy một plan tạo cho dev rồi apply trong job được cấp quyền prod. Tên file `review.tfplan` không mô tả đủ mục tiêu.

Quy tắc thiết kế artifact:

| Nội dung | Cần quản lý |
| --- | --- |
| Quyền tải | Chỉ người và job có nhiệm vụ |
| Lưu giữ | Theo thời gian cần review hoặc điều tra |
| Chuyển giai đoạn | Dùng đúng artifact đã được xác định |
| Tính toàn vẹn | Biết artifact có bị thay không |
| Log hiển thị | Không xuất toàn bộ plan/state nhạy cảm |
| Job từ nguồn không tin cậy | Không tự cấp secrets hoặc quyền state |
| Runner | Tránh dùng lại môi trường có credential còn sót |

Mask secret trong giao diện CI là một lớp bảo vệ hiển thị. Nó không tự xử lý mọi file artifact, lệnh debug, dump môi trường hoặc bản sao được job tạo ra.

Một plan có thể hết phù hợp nếu cấu hình hoặc remote state đã thay đổi theo cách cần đánh giá lại. Hãy có quy tắc tạo lại và review thay vì giữ plan vô hạn như một lệnh chung cho mọi lần chạy.

## 12. Repository và chia sẻ output

Ví dụ các mẫu ignore cần cân nhắc cho dự án:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
tfplan
*.secret.tfvars
*.secret.auto.tfvars
crash.log
crash.*.log
.env
```

Đây là mẫu thảo luận, cần ghép với quy ước dự án. Đừng dùng một pattern quá rộng làm mất file cấu hình không bí mật cần review.

File `.terraform.lock.hcl` ghi lựa chọn provider và checksum; nên được quản lý trong version control để các lần chạy dùng lựa chọn đã được review theo workflow. Nó khác thư mục `.terraform/` và khác state. [Dependency Lock File](https://developer.hashicorp.com/terraform/language/files/dependency-lock)

Các file biến không bí mật như `values.tfvars` có thể cần commit để review mục tiêu. File chứa secret phải đi theo cơ chế riêng; thêm vào ignore sau khi đã commit không xóa secret khỏi lịch sử hoặc bản sao.

Khi chia sẻ một giá trị giữa cấu hình, tránh cấp quyền state rộng chỉ vì bên nhận cần một output nhỏ. `terraform_remote_state` hiển thị outputs nhưng người dùng cơ chế đó cần quyền vào state snapshot đầy đủ. HashiCorp khuyến nghị cân nhắc công bố dữ liệu cần chia sẻ ra nơi riêng có quyền phù hợp. [Remote state data](https://developer.hashicorp.com/terraform/language/state/remote-state-data)

Ví dụ, một job báo cáo chỉ cần ID dashboard không nhất thiết cần được đọc toàn bộ state quản lý credential hoặc connection. Chọn cách chia sẻ tối thiểu phù hợp với hệ thống đang dùng.

## 13. Ràng buộc môi trường trong pipeline

Thay vì nhận nhiều tham số độc lập, pipeline có thể ánh xạ một môi trường được chọn sang một bộ cấu hình đã được quản lý.

Mẫu ánh xạ tự soạn:

```text
dev:
  root: environments/dev
  variables: values.tfvars
  backend_config: backend.hcl
  backend_identity: state-dev-runner
  datadog_identity: datadog-dev-deployer
  artifact_scope: dev-review

prod:
  root: environments/prod
  variables: values.tfvars
  backend_config: backend.hcl
  backend_identity: state-prod-runner
  datadog_identity: datadog-prod-deployer
  artifact_scope: prod-review
```

Các tên là nhãn quản lý trong ví dụ, không phải syntax của một nền tảng CI cụ thể.

Trước plan, job cần xác nhận:

| Kiểm tra | Bằng chứng cần |
| --- | --- |
| Root | Đúng thư mục từ mapping đã chọn |
| Biến | File và nguồn override được xác định |
| Backend | Đúng backend type/location và danh tính |
| Datadog | Đúng site, organization và danh tính |
| Credential | Chỉ có nguồn xác thực đã chọn |
| Provider/toolchain | Theo version và lock đã review |
| Phạm vi tài nguyên | Module/query/tag phù hợp yêu cầu |
| Artifact | Có nơi lưu đúng quyền của môi trường |

Không in toàn bộ environment để chẩn đoán. Có thể ghi các giá trị không bí mật như root, tên môi trường, API host, định danh job và credential ID nếu được phép.

Với production, cơ chế giới hạn ai chạy job và ai thay mapping là một phần của ranh giới quyền. Nếu một người có thể sửa workflow để lấy secret prod trong job tùy ý, việc tách tên file chưa đủ.

Mỗi lần chạy nên dùng môi trường làm việc riêng để tránh metadata backend và credential còn sót từ lần trước. Khi dùng runner tái sử dụng, có quy trình dọn dữ liệu và xác nhận nguồn cấu hình.

## 14. Tình huống giả lập: backend dev nhưng credential prod

Giả sử hai organization dùng cùng Datadog site. Job được chọn là dev nhưng một secret binding bị sai:

| Thành phần | Mong muốn | Thực tế giả lập |
| --- | --- | --- |
| Root | Dev | Dev |
| File biến | Dev | Dev |
| State key | Dev | Dev |
| Datadog credential | Danh tính dev | Danh tính prod có quyền tạo |
| API URL | Site của tổ chức | Cùng site, không phát hiện sai org chỉ từ URL |
| Artifact | Dev review | Dev review |

Nếu không có kiểm tra và quyền ngăn chặn phù hợp, job có thể gọi API bằng danh tính prod và ghi ánh xạ vào state dev. HCL hợp lệ và tag có chữ dev không giải quyết được sự ghép sai này.

Cần làm rõ trước khi tiếp tục:

```text
- Danh tính nào thực sự gọi API?
- Organization remote nào đã nhận request?
- Có tài nguyên nào được tạo hoặc thay đổi chưa?
- State dev đang ghi ID nào?
- Plan hoặc artifact nào được tạo với binding sai?
- Job nào khác có thể dùng cùng binding?
```

Không xóa state dev để làm mất lỗi rồi chạy lại. Nếu đã có thay đổi remote, cần đối chiếu tài nguyên và ánh xạ với người quản lý; xóa state không tự hoàn tác tài nguyên.

Biến thể thứ hai: credential dev nhưng backend trỏ state prod. Job có thể đọc ánh xạ không thuộc nhiệm vụ và tạo plan không mong đợi. Đây vừa là vấn đề truy cập state vừa là vấn đề tính đúng đắn.

Biến thể thứ ba: mọi cấu hình đúng nhưng plan prod được tải ra một kênh rộng quyền. Tách môi trường không chỉ ở lúc gọi API; còn ở vòng đời artifact.

Đầu ra xử lý tình huống cần ghi rõ thay đổi đã xảy ra, artifact bị ảnh hưởng, state nào cần đối chiếu và bằng chứng đã sửa binding.

## 15. Thay credential, đổi backend và phục hồi state

Ba công việc có mục tiêu khác nhau:

| Công việc | Điều thay đổi | Điều phải giữ hoặc xác nhận |
| --- | --- | --- |
| Thay credential | Danh tính hoặc secret dùng để truy cập | Công việc hợp lệ và quyền đích |
| Đổi backend | Nơi hoặc cơ chế lưu state | Ánh xạ state, quyền, lock và bản sao |
| Phục hồi state | Một phiên bản state dùng lại | Mức khớp với tài nguyên remote hiện tại |

### Thay credential

Liệt kê consumer, xác nhận quyền mới, chuyển job theo phạm vi nhỏ, kiểm tra hành vi rồi thu hồi credential cũ theo kế hoạch. Nếu credential bị lộ hoặc phải chấm dứt truy cập khẩn cấp, ưu tiên quy trình ứng cứu phù hợp.

Không cần thay state chỉ vì token xác thực thay đổi. Tuy nhiên, nếu token đã bị ghi vào resource, plan, log hoặc bản sao, phần dữ liệu đó cần được xử lý riêng.

### Đổi backend

Chuẩn bị một kế hoạch có:

```text
Backend hiện tại:
Backend đích:
State và root liên quan:
Danh tính đọc/ghi hai phía:
Cơ chế locking:
Bản sao có kiểm soát:
Cách xác nhận ánh xạ sau chuyển:
Người theo dõi và điều kiện dừng:
```

Terraform có quy trình khởi tạo lại và migration backend; cần đọc đúng hướng dẫn cho phiên bản và backend. Việc thay cấu hình backend phải được review theo kế hoạch chuyển state, không chỉ là chỉnh một chuỗi key. [Backend initialization](https://developer.hashicorp.com/terraform/language/backend)

### Phục hồi state

Một bản backup hợp lệ về file vẫn có thể không khớp trạng thái remote mới nhất. Trước khôi phục, xác định các lần apply đã xảy ra, writer còn hoạt động và tài nguyên remote liên quan.

Không khôi phục state cũ rồi chạy apply mà chưa đọc plan. Tài nguyên đã được tạo sau bản backup có thể cần đối chiếu, và dữ liệu cũ có thể chứa credential đã hết nhu cầu.

Giữ bằng chứng phục hồi theo quyền phù hợp, không phát tán toàn bộ state như một báo cáo công khai.

## 16. Bộ kiểm tra thiết kế

Các ca dưới đây dùng danh tính và tài nguyên giả hoặc môi trường thực hành được phép. Đây là expected của bài, chưa phải kết quả đã chạy.

| Ca | Điều cần chứng minh |
| --- | --- |
| Job dev với bộ cấu hình dev | Plan nhắm đúng root, state và organization |
| Job dev cố đọc state prod | Bị giới hạn theo quyền backend |
| Job dev có biến môi trường prod còn sót | Guard hoặc kiểm tra phát hiện trước thay đổi |
| Hai writer cùng state | Lock hoạt động theo backend |
| File auto.tfvars ngoài dự kiến | Nguồn giá trị được phát hiện |
| Secret được đánh dấu sensitive | Hiểu rõ phần che và nơi vẫn có thể lưu |
| Ephemeral input hợp lệ | Không lưu input theo cơ chế được hỗ trợ |
| Plan bị đưa sai artifact scope | Chính sách pipeline ngăn hoặc phát hiện |
| Backup/phiên bản state | Có quy trình đọc và phục hồi được kiểm chứng |
| Reader chỉ cần một output | Không vô tình nhận toàn bộ state ngoài nhu cầu |
| Credential cũ bị thu hồi | Job đích dùng credential mới và secret cũ hết hiệu lực |
| Đổi backend | State đích khớp, không mất ánh xạ hoặc tạo writer song song |

Không thử khả năng đọc prod bằng cách phát tán credential thật vào máy người học. Người có trách nhiệm có thể thực hiện kiểm tra quyền trong môi trường và quy trình đã được cho phép.

Các bất biến cần giữ:

```text
- Môi trường được chọn xác định cùng một bộ cấu hình.
- Danh tính backend và provider được kiểm tra độc lập.
- Không đưa secret vào source hoặc log.
- Không coi sensitive là mã hóa state.
- Không bỏ locking để né lỗi vận hành.
- Không apply plan không gắn được với môi trường và artifact.
- Không chia sẻ state rộng hơn nhu cầu.
- Không báo migration/rotation hoàn tất chỉ từ một lệnh thành công.
```

Kết quả kiểm tra phải có thời điểm, người xác minh và phạm vi. Một lần thử thành công với dev chưa chứng minh prod có cùng cấu hình quyền.

## 17. Bài thực hành và hồ sơ bàn giao

### Bài tập A: Tách bộ cấu hình

Thiết kế hai môi trường dev và prod cho monitor checkout. Với mỗi môi trường, ghi root, variables, backend, Datadog identity, backend identity và nơi lưu plan. Giải thích phần nào chỉ là tên và phần nào thực thi quyền.

### Bài tập B: Tìm dữ liệu nhạy cảm còn tồn tại

Một token được bỏ khỏi `values.tfvars`, nhưng từng có trong plan và state backup. Lập danh sách nơi cần xem, cách thu hồi credential và cách xử lý bản sao theo quy trình. Giải thích vì sao thêm file vào ignore chưa đủ.

### Bài tập C: Sensitive và ephemeral

Viết hai input mẫu: một giá trị cần che trên giao diện và một credential tạm chỉ dùng trong provider. Chỉ rõ yêu cầu phiên bản và context. Không đưa credential giả thành giá trị mặc định rồi coi đó là mô hình quản lý secret thật.

### Bài tập D: Phân tích binding sai

Dùng tình huống ở mục 14. Đề xuất bằng chứng để xác định state và organization bị ảnh hưởng, sau đó viết kế hoạch sửa binding cùng cách kiểm tra lại. Không đề xuất xóa state hoặc tạo lại tài nguyên khi chưa đối chiếu.

### Mẫu bàn giao

```text
MÔI TRƯỜNG
Tên, root, variables và nguồn override

DATADOG
Site, organization mong muốn, danh tính và phạm vi quyền

BACKEND
Loại, location, danh tính, quyền state/lock, mã hóa và versioning

SECRET
Loại credential, ID quản lý, nguồn cấp, thời hạn
Không ghi secret

TOOLCHAIN
Terraform, provider selection và lock

ARTIFACT
Plan ID/digest, nguồn tạo, quyền và thời hạn

KIỂM CHỨNG
Expected, actual, danh tính thử, thời điểm và bằng chứng

THAY ĐỔI
Rotation/migration/recovery nếu có, tài nguyên đã bị tác động

CÒN LẠI
Giới hạn, người phụ trách và bước tiếp theo
```

Một người tiếp nhận cần biết có thể tái tạo cấu hình ở đâu, credential nào cần được cấp và state nào là nguồn đúng, mà không cần nhận secret hoặc toàn bộ state qua chat.

## 18. Tài liệu đối chiếu

Nguồn chính thức để kiểm tra hành vi theo phiên bản:

- [Datadog Terraform provider](https://registry.terraform.io/providers/DataDog/datadog/latest/docs): authentication, API URL và schema provider.
- [Input variables](https://developer.hashicorp.com/terraform/language/values/variables): file biến và thứ tự ưu tiên.
- [Terraform Workspaces](https://developer.hashicorp.com/terraform/language/state/workspaces): phạm vi và giới hạn của CLI workspaces.
- [Manage sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data): state, plan, sensitive và ephemeral.
- [Backend configuration](https://developer.hashicorp.com/terraform/language/backend): cấu hình và credential của backend.
- [S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3): lockfile, versioning và quyền liên quan.
- [State Locking](https://developer.hashicorp.com/terraform/language/state/locking): locking và force unlock.
- [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan): saved plan và dữ liệu nhạy cảm.
- [Dependency Lock File](https://developer.hashicorp.com/terraform/language/files/dependency-lock): lựa chọn provider và checksum.
- [Remote state data](https://developer.hashicorp.com/terraform/language/state/remote-state-data): giới hạn khi chia sẻ output từ state.

Lưu cùng nhau mapping môi trường, danh tính, backend và bằng chứng plan. Tách cấu hình chỉ đạt mục tiêu khi quyền thực tế, state và artifact đều đi theo đúng phạm vi đã chọn.
