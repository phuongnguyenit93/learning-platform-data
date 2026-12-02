# Quản lý thư mục làm việc, biến môi trường và tham số CLI trong script

Terraform CLI thường được gọi nhiều lần trong một quy trình: khởi tạo thư mục làm việc, kiểm tra cấu hình, tạo plan, review thay đổi rồi apply. Khi đưa các lệnh này vào script hoặc CI/CD, cần bảo đảm mỗi lệnh chạy đúng root module, nhận đúng biến đầu vào và dùng cùng ngữ cảnh backend, workspace cùng dependency đã khóa.

Một script Terraform đáng tin cậy phải làm rõ ba điều: lệnh đang chạy ở thư mục nào, giá trị cấu hình đến từ đâu và tham số nào được truyền cho từng lệnh. Bài này thuộc module Terraform về quản lý hạ tầng bằng HCL, provider, resource, state và quy trình triển khai có kiểm soát; các ví dụ dưới đây minh họa cách tổ chức CLI cho môi trường phát triển và pipeline.

Các đoạn HCL và lệnh CLI trong bài là ví dụ theo từng tình huống, không phải một dự án hoàn chỉnh có thể ghép nguyên trạng. Những tên root path, biến runner, module con và resource provider cần được thay bằng cấu trúc thực tế của repository.

## 1. Root module và thư mục làm việc

Terraform đọc các tệp cấu hình `.tf` và `.tf.json` trong một thư mục làm việc. Thư mục chứa cấu hình gốc được gọi là root module. Terraform không tự động tìm cấu hình trong mọi thư mục con, vì vậy việc chọn sai thư mục có thể khiến lệnh chạy trên một module khác hoặc báo không tìm thấy cấu hình.

Ví dụ một repository có thể tổ chức nhiều root module:

```text
infrastructure/
  environments/
    development/
      main.tf
      variables.tf
      backend.tf
    staging/
      main.tf
      variables.tf
      backend.tf
    production/
      main.tf
      variables.tf
      backend.tf
  modules/
    network/
    application/
    monitoring/
```

Các thư mục `development`, `staging` và `production` là những root module độc lập. Mỗi thư mục có thể có backend, biến đầu vào và vòng đời triển khai riêng, đồng thời gọi các module dùng chung trong thư mục `modules`.

Khi chạy Terraform, thư mục hiện tại của shell thường là root module. Có thể chuyển thư mục trước khi gọi lệnh:

```bash
cd infrastructure/environments/staging
terraform init
terraform plan
```

Trong script, việc dùng `cd` làm thay đổi working directory của toàn bộ tiến trình shell. Nếu script còn chạy các lệnh khác, đường dẫn tương đối của những lệnh đó cũng có thể thay đổi. Hãy xác định root module rõ ràng trước khi thực hiện các thao tác Terraform.

## 2. Dùng -chdir để chọn root module

Terraform cung cấp global option `-chdir` để chỉ định thư mục làm việc cho một lệnh mà không cần đổi thư mục của shell. Tùy chọn này phải đặt trước subcommand:

```bash
terraform -chdir=infrastructure/environments/staging init
terraform -chdir=infrastructure/environments/staging plan
```

Có thể dùng đường dẫn tuyệt đối trong script để tránh phụ thuộc vào thư mục mà runner khởi chạy:

```bash
TF_ROOT="/workspace/repository/infrastructure/environments/staging"

terraform -chdir="$TF_ROOT" init -input=false
terraform -chdir="$TF_ROOT" validate
terraform -chdir="$TF_ROOT" plan -input=false
```

Với PowerShell:

```powershell
$TerraformRoot = (Resolve-Path ".\infrastructure\environments\staging").Path

terraform "-chdir=$TerraformRoot" init -input=false
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

terraform "-chdir=$TerraformRoot" validate
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
```

`-chdir` giúp mỗi lệnh Terraform chỉ rõ root module cần xử lý. Đường dẫn của `-var-file`, file plan và các file được cấu hình bằng đường dẫn tương đối cần được hiểu theo thư mục Terraform đang làm việc sau khi áp dụng `-chdir`.

### Phân biệt path.root, path.module và path.cwd

Trong HCL, các biểu thức đường dẫn có ý nghĩa khác nhau:

| Biểu thức | Ý nghĩa |
| --- | --- |
| `path.root` | Đường dẫn thư mục root module |
| `path.module` | Đường dẫn thư mục chứa module hiện tại |
| `path.cwd` | Thư mục làm việc ban đầu của tiến trình Terraform |

Khi dùng `-chdir`, `path.cwd` vẫn phản ánh thư mục ban đầu nơi lệnh được gọi, còn `path.root` phản ánh root module Terraform đang xử lý. Với file nằm cạnh cấu hình module, ưu tiên `path.module`; với file thuộc root module, dùng `path.root`. Điều này giúp cấu hình ít phụ thuộc vào vị trí gọi lệnh từ shell.

Ví dụ:

```hcl
locals {
  common_policy_path = "${path.module}/policies/common.json"
  environment_file  = "${path.root}/config/environment.json"
}
```

Tránh dùng `path.cwd` làm cơ sở cho file đầu vào của module nếu script có thể được gọi từ nhiều thư mục khác nhau.

## 3. Tách root module theo môi trường

Có thể tách môi trường bằng thư mục root module, workspace hoặc cách kết hợp hai phương pháp. Dù chọn cách nào, script cần xác định rõ môi trường trước khi gọi `init`, `plan` hoặc `apply`.

Với root module riêng cho từng môi trường:

```bash
ENVIRONMENT="staging"
TF_ROOT="$REPOSITORY_ROOT/infrastructure/environments/$ENVIRONMENT"

terraform -chdir="$TF_ROOT" init -input=false
terraform -chdir="$TF_ROOT" plan -input=false \
  -var-file="terraform.tfvars"
```

Với workspace, có thể chọn workspace bằng lệnh CLI:

```bash
terraform -chdir="$TF_ROOT" workspace select staging
```

Hoặc đặt biến môi trường `TF_WORKSPACE` để chỉ định workspace cho các lệnh Terraform trong tiến trình:

```bash
export TF_WORKSPACE="staging"
terraform -chdir="$TF_ROOT" plan -input=false
```

Workspace tách state theo workspace trong cùng cấu hình/backend có hỗ trợ workspace. Nó không tự tạo ranh giới bảo mật, tài khoản cloud, quyền truy cập hay chính sách phê duyệt. Với môi trường production có yêu cầu cô lập cao, hãy cân nhắc root module, backend, thông tin xác thực và quyền triển khai riêng. Không chọn workspace production chỉ bằng một giá trị mặc định dễ bị kế thừa từ shell.

## 4. Truyền input variable qua biến môi trường

Terraform hỗ trợ quy ước `TF_VAR_name` để cung cấp giá trị cho input variable tên `name`. Cách này hữu ích khi script nhận thông tin từ hệ thống CI/CD hoặc secret manager:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string
}

variable "instance_type" {
  description = "Loại máy chủ ứng dụng"
  type        = string
  default     = "t3.small"
}
```

Trong Bash hoặc shell tương thích POSIX:

```bash
export TF_VAR_environment="staging"
export TF_VAR_instance_type="t3.medium"

terraform -chdir="$TF_ROOT" plan -input=false
```

Trong PowerShell:

```powershell
$env:TF_VAR_environment = "staging"
$env:TF_VAR_instance_type = "t3.medium"

terraform "-chdir=$TerraformRoot" plan -input=false
```

Các biến môi trường chỉ có hiệu lực trong tiến trình và tiến trình con được kế thừa chúng. Để bỏ biến trong PowerShell:

```powershell
Remove-Item Env:TF_VAR_environment
Remove-Item Env:TF_VAR_instance_type
```

Với biến phức tạp như list, map hoặc object, Terraform có thể chuyển đổi chuỗi môi trường sang kiểu khai báo nếu biểu diễn đúng cú pháp. Tuy nhiên, nên dùng `-var-file` cho cấu trúc lớn hoặc cấu hình nhiều giá trị để dễ review và quản lý hơn.

### Thứ tự ưu tiên của nguồn giá trị biến

Terraform có nhiều nguồn cung cấp input variable. Khi một biến được đặt ở nhiều nơi, nguồn có độ ưu tiên cao hơn sẽ được dùng. Theo thứ tự tổng quát từ thấp đến cao:

1. Giá trị `default` trong khai báo variable.
2. Biến môi trường `TF_VAR_name`.
3. File `terraform.tfvars` hoặc `terraform.tfvars.json`.
4. Các file `*.auto.tfvars` hoặc `*.auto.tfvars.json`; nếu có nhiều file, Terraform xử lý theo thứ tự tên.
5. Tham số `-var` và `-var-file` trên dòng lệnh; các tham số được xử lý theo thứ tự truyền.

Không nên khai báo cùng một giá trị ở nhiều nguồn nếu không có chủ đích. Với pipeline, hãy xác định một nguồn đầu vào chính cho mỗi loại cấu hình, ghi rõ file biến nào được dùng và giữ các giá trị môi trường khác nhau tách biệt.

## 5. Những biến môi trường Terraform thường dùng

Terraform CLI nhận nhiều biến môi trường để điều khiển input, workspace, logging, vị trí dữ liệu cục bộ và cách xử lý tham số:

| Biến môi trường | Công dụng | Lưu ý |
| --- | --- | --- |
| `TF_VAR_name` | Cung cấp input variable tên `name` | Kiểu dữ liệu phải tương thích với khai báo variable |
| `TF_WORKSPACE` | Chọn workspace cho lệnh CLI | Phải kiểm tra đúng workspace trước plan/apply |
| `TF_INPUT` | Bật/tắt prompt tương tác | Đặt `0` để không hỏi input trong automation |
| `TF_IN_AUTOMATION` | Báo Terraform đang chạy trong automation | Điều chỉnh một số thông báo đầu ra; không thay thế kiểm soát phê duyệt |
| `TF_CLI_CONFIG_FILE` | Chỉ định file CLI configuration | Có thể chứa cấu hình mirror và plugin cache |
| `TF_DATA_DIR` | Chỉ định thư mục dữ liệu Terraform theo working directory | Phải nhất quán giữa các lệnh của cùng working directory |
| `TF_PLUGIN_CACHE_DIR` | Chỉ định thư mục cache provider plugin | Cần tạo thư mục và quản lý quyền truy cập phù hợp |
| `TF_LOG` | Bật log chẩn đoán theo cấp độ | Có thể làm lộ dữ liệu nhạy cảm trong log |
| `TF_LOG_PATH` | Ghi log chẩn đoán vào file | Có hiệu lực khi logging được bật |
| `TF_CLI_ARGS` | Thêm tham số mặc định cho các subcommand | Dễ gây tác động ngầm nếu áp dụng toàn cục |
| `TF_CLI_ARGS_name` | Thêm tham số mặc định cho subcommand cụ thể | Ví dụ `TF_CLI_ARGS_plan` chỉ áp dụng cho `plan` |

### Điều khiển prompt và đầu ra automation

`TF_INPUT=0` tương đương việc tắt các prompt yêu cầu nhập giá trị. Trong script, vẫn phải cung cấp đầy đủ biến bắt buộc; tắt prompt không làm cho biến thiếu tự có giá trị.

`TF_IN_AUTOMATION=1` giúp Terraform nhận biết ngữ cảnh tự động hóa và điều chỉnh cách hiển thị thông báo. Biến này không tự động phê duyệt thay đổi và không thay thế các tham số như `-input=false`.

Ví dụ:

```bash
export TF_INPUT=0
export TF_IN_AUTOMATION=1

terraform -chdir="$TF_ROOT" init -input=false -no-color
```

### Quản lý thư mục dữ liệu Terraform

Mặc định, Terraform lưu dữ liệu làm việc cục bộ trong thư mục `.terraform` của root module. Có thể đặt `TF_DATA_DIR` để chuyển dữ liệu này sang thư mục khác:

```bash
export TF_DATA_DIR="$RUNNER_TEMP/terraform-data/staging"
terraform -chdir="$TF_ROOT" init -input=false
terraform -chdir="$TF_ROOT" plan -input=false
```

Phải dùng cùng giá trị `TF_DATA_DIR` cho các lệnh tiếp theo trong cùng một working directory. Nếu mỗi lệnh trỏ đến một thư mục dữ liệu khác, Terraform có thể không tìm thấy metadata backend hoặc provider đã khởi tạo. `TF_DATA_DIR` không phải cách cấu hình backend để lưu state từ xa; backend vẫn quyết định nơi state được lưu.

`TF_PLUGIN_CACHE_DIR` có mục đích khác: lưu bản sao provider package để giảm tải lại plugin. Không nhầm cache provider với thư mục dữ liệu của một root module.

Thư mục cache cần tồn tại và có quyền truy cập phù hợp. Tránh để nhiều tiến trình Terraform đồng thời ghi vào cùng một plugin cache dùng chung nếu môi trường không bảo đảm an toàn đồng thời; có thể dùng cache riêng theo runner hoặc chuẩn bị cache theo quy trình quản trị của CI.

### Logging và chẩn đoán

Khi cần điều tra lỗi, có thể bật logging:

```bash
export TF_LOG="INFO"
export TF_LOG_PATH="$RUNNER_TEMP/terraform.log"

terraform -chdir="$TF_ROOT" plan -input=false -no-color
```

Các mức thường dùng gồm `TRACE`, `DEBUG`, `INFO`, `WARN` và `ERROR`. Log chi tiết có thể chứa đường dẫn, cấu hình, thông tin request hoặc dữ liệu nhạy cảm tùy provider. Chỉ bật trong thời gian điều tra, giới hạn quyền đọc file log và xóa/luân chuyển log theo chính sách bảo mật. Không lưu log debug vào artifact công khai.

## 6. Thêm tham số mặc định bằng TF_CLI_ARGS

`TF_CLI_ARGS` cho phép thêm tham số mặc định cho các lệnh Terraform. Terraform chèn các tham số này sau tên subcommand và trước những tham số được ghi rõ trên dòng lệnh.

Ví dụ:

```bash
export TF_CLI_ARGS="-input=false -no-color"
terraform -chdir="$TF_ROOT" plan
```

Chỉ riêng lệnh `plan` có thể nhận tham số mặc định:

```bash
export TF_CLI_ARGS_plan="-lock-timeout=5m -parallelism=10"
terraform -chdir="$TF_ROOT" plan -var-file="terraform.tfvars"
```

Có thể hình dung lệnh thứ hai nhận các tham số trong `TF_CLI_ARGS_plan` trước tham số được truyền trực tiếp. Vì vậy, tham số ghi rõ trên command line có thể ghi đè giá trị mặc định trùng tên. Cơ chế này tiện dụng nhưng dễ tạo hành vi khó thấy khi người khác đọc script.

Chính sách thực hành:

- Dùng tham số trực tiếp trong script cho những lựa chọn quan trọng như root module, workspace, var file và plan output.
- Chỉ dùng `TF_CLI_ARGS` cho các mặc định chung, ổn định và được ghi rõ trong tài liệu môi trường.
- Hạn chế đặt `-target`, `-destroy` hoặc `-auto-approve` trong biến mặc định vì có thể ảnh hưởng ngoài dự kiến đến nhiều lệnh.
- In hoặc ghi nhận các thiết lập không nhạy cảm để người review biết ngữ cảnh chạy.
- Xóa các biến tạm sau khi hoàn tất nếu shell tiếp tục được dùng cho công việc khác.

## 7. Các tham số CLI thường dùng trong script

Các tham số nên được chọn theo mục tiêu từng subcommand:

| Tham số | Subcommand thường dùng | Mục đích |
| --- | --- | --- |
| `-input=false` | init, plan, apply | Không chờ prompt nhập dữ liệu |
| `-no-color` | Nhiều subcommand | Đầu ra không có mã màu, phù hợp log CI |
| `-var-file=FILE` | plan, apply và một số lệnh liên quan | Nạp input variable từ file |
| `-var="name=value"` | plan, apply | Truyền một input variable |
| `-out=FILE` | plan | Lưu execution plan |
| `-detailed-exitcode` | plan | Phân biệt không thay đổi, có thay đổi và lỗi |
| `-lock-timeout=5m` | plan, apply | Chờ state lock trong thời gian chỉ định |
| `-parallelism=N` | plan, apply | Giới hạn số thao tác đồng thời |
| `-lock=false` | Một số lệnh thao tác state | Tắt khóa state; chỉ dùng khi có lý do rõ ràng và kiểm soát độc quyền |
| `-upgrade` | init | Tìm dependency provider mới hơn trong constraint |
| `-lockfile=readonly` | init | Không cập nhật provider lock file |

Không cần truyền mọi tham số cho mọi lệnh. Ví dụ, `-out` thuộc `plan`; plan đã lưu được đưa vào `apply` dưới dạng đối số positional.

### Nạp file biến

Có thể chỉ định file biến theo môi trường:

```bash
terraform -chdir="$TF_ROOT" plan \
  -input=false \
  -var-file="config/staging.tfvars"
```

File biến cần nằm trong phạm vi đường dẫn mà runner có thể đọc. Không đưa file chứa secret vào repository công khai; dùng secret manager hoặc file tạm được bảo vệ nếu cần truyền dữ liệu nhạy cảm.

### Giới hạn thời gian chờ khóa và mức song song

Với backend hỗ trợ locking, `-lock-timeout` yêu cầu Terraform chờ khóa state trong khoảng thời gian nhất định trước khi thất bại:

```bash
terraform -chdir="$TF_ROOT" plan \
  -input=false \
  -lock-timeout=5m \
  -parallelism=10
```

`-parallelism` giới hạn số thao tác resource Terraform thực hiện đồng thời. Giảm giá trị này có thể giúp tránh quá tải API hoặc hạn chế rate limit; tăng giá trị không bảo đảm triển khai nhanh hơn nếu provider hoặc dịch vụ đích bị giới hạn.

Không dùng `-lock=false` để giải quyết tranh chấp state trong pipeline thông thường. Tắt khóa khi có nhiều tiến trình cùng sửa state có thể dẫn đến ghi đè hoặc hỏng state.

## 8. Hiểu exit code của terraform plan

Khi dùng `-detailed-exitcode`, lệnh `terraform plan` trả về ba trạng thái:

| Exit code | Ý nghĩa | Cách xử lý thường gặp |
| --- | --- | --- |
| `0` | Plan thành công, không có thay đổi | Kết thúc bước plan thành công |
| `1` | Lỗi khi tạo plan | Dừng pipeline và xử lý lỗi |
| `2` | Plan thành công, có thay đổi | Lưu plan để review hoặc chuyển sang bước phê duyệt |

Nếu script chỉ kiểm tra exit code khác 0 là thất bại, nó sẽ hiểu nhầm mã `2` là lỗi. Hãy xử lý riêng trường hợp này.

Ví dụ Bash:

```bash
set +e
terraform -chdir="$TF_ROOT" plan \
  -input=false \
  -no-color \
  -detailed-exitcode \
  -out="$PLAN_PATH"
PLAN_EXIT_CODE=$?
set -e

case "$PLAN_EXIT_CODE" in
  0)
    echo "Không có thay đổi."
    exit 0
    ;;
  2)
    echo "Có thay đổi; plan cần được review."
    ;;
  *)
    echo "Terraform plan thất bại."
    exit "$PLAN_EXIT_CODE"
    ;;
esac
```

Script chỉ phân loại kết quả plan; việc có apply hay không phải tuân theo bước review và phê duyệt của pipeline.

## 9. Tạo plan đã lưu và apply đúng plan đó

Trong pipeline có review, nên tách bước tạo plan khỏi bước apply. Dùng `-out` để lưu plan:

```bash
terraform -chdir="$TF_ROOT" plan \
  -input=false \
  -no-color \
  -var-file="config/staging.tfvars" \
  -out="$PLAN_PATH"
```

Sau khi plan được review và phê duyệt, apply đúng file plan đó:

```bash
terraform -chdir="$TF_ROOT" apply \
  -input=false \
  -no-color \
  "$PLAN_PATH"
```

Khi truyền file plan đã lưu, Terraform áp dụng các hành động trong plan đó mà không tạo một plan mới tương tác. Không cần thêm `-auto-approve` cho cách gọi này.

Plan file có thể chứa giá trị cấu hình nhạy cảm và thông tin đủ để thực hiện thay đổi hạ tầng. Hãy lưu artifact trong vùng được kiểm soát quyền truy cập, đặt thời hạn lưu hợp lý, không đính kèm vào log công khai và bảo đảm bước apply sử dụng đúng artifact đã review. Nếu cấu hình hoặc state thay đổi khiến plan không còn phù hợp, hãy tạo plan mới và review lại.

`-auto-approve` bỏ qua bước xác nhận tương tác khi apply một plan mới. Không dùng nó như cách thay thế review; trong pipeline sản xuất, hãy dùng saved plan cùng một cổng phê duyệt phù hợp.

## 10. Ví dụ script Bash cho quy trình plan

Ví dụ sau chọn root module, nạp biến môi trường, khởi tạo dependency ở chế độ lock file chỉ đọc và tạo plan. Script xử lý riêng exit code `0`, `1` và `2`:

```bash
#!/usr/bin/env bash
set -euo pipefail

TF_ROOT="${REPOSITORY_ROOT}/infrastructure/environments/staging"
PLAN_PATH="${RUNNER_TEMP}/staging.tfplan"

export TF_IN_AUTOMATION=1
export TF_INPUT=0
export TF_VAR_environment="staging"

terraform -chdir="$TF_ROOT" init \
  -input=false \
  -no-color \
  -lockfile=readonly

terraform -chdir="$TF_ROOT" validate -no-color

set +e
terraform -chdir="$TF_ROOT" plan \
  -input=false \
  -no-color \
  -lock-timeout=5m \
  -var-file="config/staging.tfvars" \
  -detailed-exitcode \
  -out="$PLAN_PATH"
PLAN_EXIT_CODE=$?
set -e

case "$PLAN_EXIT_CODE" in
  0)
    echo "Không có thay đổi."
    ;;
  2)
    echo "Plan đã được tạo: $PLAN_PATH"
    echo "Chuyển artifact sang bước review."
    ;;
  *)
    echo "Plan thất bại với exit code $PLAN_EXIT_CODE."
    exit "$PLAN_EXIT_CODE"
    ;;
esac
```

Các biến `REPOSITORY_ROOT` và `RUNNER_TEMP` cần được runner hoặc bước gọi script cung cấp. Script chỉ tạo plan và phân loại kết quả; bước apply là một job riêng sau review.

## 11. Ví dụ PowerShell cho quy trình plan

Với runner Windows, có thể dùng `$env:` để đặt biến môi trường và kiểm tra `$LASTEXITCODE` sau mỗi lệnh Terraform:

```powershell
$TerraformRoot = (Resolve-Path ".\infrastructure\environments\staging").Path
$PlanPath = Join-Path $env:TEMP "staging.tfplan"

$env:TF_IN_AUTOMATION = "1"
$env:TF_INPUT = "0"
$env:TF_VAR_environment = "staging"

terraform "-chdir=$TerraformRoot" init -input=false -no-color -lockfile=readonly
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

terraform "-chdir=$TerraformRoot" validate -no-color
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

terraform "-chdir=$TerraformRoot" plan -input=false -no-color -lock-timeout=5m -var-file="config/staging.tfvars" -detailed-exitcode "-out=$PlanPath"
$PlanExitCode = $LASTEXITCODE

switch ($PlanExitCode) {
    0 {
        Write-Output "Không có thay đổi."
        exit 0
    }
    2 {
        Write-Output "Plan đã được tạo: $PlanPath"
    }
    default {
        Write-Error "Terraform plan thất bại với exit code $PlanExitCode."
        exit $PlanExitCode
    }
}
```

Nếu bước apply nằm ở job khác, hãy chuyển plan artifact qua kênh lưu trữ an toàn rồi kiểm tra artifact tồn tại trước khi gọi:

```powershell
terraform "-chdir=$TerraformRoot" apply -input=false -no-color $PlanPath
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
```

Đường dẫn plan trong ví dụ phải trỏ tới đúng file đã được review. Không tạo lại plan giữa bước phê duyệt và apply rồi coi đó là cùng một thay đổi.

## 12. Quản lý secret và dữ liệu nhạy cảm

Có thể truyền secret qua biến môi trường `TF_VAR_name` do hệ thống quản lý secret cấp cho tiến trình. Không ghi secret trực tiếp vào script, file biến được commit, tham số dòng lệnh hoặc log.

Một số nguyên tắc:

- Dùng secret store của CI/CD để cấp giá trị cho job tại thời điểm chạy.
- Giới hạn quyền đọc biến môi trường và artifact của runner.
- Tránh đưa secret vào `-var="password=..."` vì tham số dòng lệnh có thể xuất hiện trong log hoặc danh sách tiến trình.
- Đặt `sensitive = true` cho input variable để Terraform hạn chế hiển thị giá trị trong đầu ra thông thường.
- Hiểu rằng `sensitive` chỉ kiểm soát việc hiển thị; giá trị vẫn có thể được lưu trong state hoặc plan nếu được sử dụng trong resource.
- Bảo vệ remote state, plan file, log và file tạm theo cùng mức độ nhạy cảm phù hợp.

Ví dụ khai báo:

```hcl
variable "database_password" {
  description = "Mật khẩu database do secret store cung cấp"
  type        = string
  sensitive   = true
}
```

Trong pipeline, secret store có thể đặt `TF_VAR_database_password` cho tiến trình Terraform. Sau khi job kết thúc, cần bảo đảm runner không giữ lại biến hoặc file tạm ngoài chính sách lưu trữ.

## 13. Quản lý nhiều tiến trình và thư mục làm việc trong CI

Không nên để nhiều job cùng thao tác trong một working directory Terraform đang được sử dụng đồng thời. Các lệnh init có thể cập nhật metadata cục bộ; các lệnh plan/apply có thể tranh chấp backend lock hoặc dùng artifact chung ngoài dự kiến.

Một số cách tổ chức:

- Mỗi job có checkout hoặc workspace thư mục riêng.
- Mỗi môi trường có root module và file biến được xác định rõ.
- Dùng plan artifact riêng cho từng lần chạy, không tái sử dụng tên file chung giữa các job song song.
- Dùng backend locking để bảo vệ state khi nhiều tiến trình có thể tác động cùng một state.
- Dùng thư mục dữ liệu Terraform riêng cho từng job nếu đặt `TF_DATA_DIR`.
- Không chia sẻ biến `TF_WORKSPACE` hoặc secret giữa các job có môi trường khác nhau.

Backend lock giúp điều phối thao tác trên state; nó không bảo vệ các file cấu hình cục bộ hoặc plan artifact khỏi bị ghi đè. Pipeline cần quản lý cả hai lớp.

## 14. Chẩn đoán lỗi thường gặp trong script

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Terraform không tìm thấy cấu hình | Sai working directory hoặc sai `-chdir` | In root path, xác minh thư mục chứa file cấu hình |
| Không tìm thấy var file | Đường dẫn tương đối được tính từ root module khác dự kiến | Kiểm tra đường dẫn sau khi áp dụng `-chdir` |
| Terraform hỏi giá trị trong CI | Thiếu input variable hoặc chưa tắt prompt | Kiểm tra `TF_VAR_*`, var file và `-input=false` |
| Provider/backend không được khởi tạo | `TF_DATA_DIR` thay đổi giữa init và plan | Dùng cùng thư mục dữ liệu trong mọi lệnh của root module |
| Workspace sai | Biến `TF_WORKSPACE` được kế thừa từ môi trường | In workspace hiện tại và chọn đúng workspace rõ ràng |
| Pipeline báo plan thất bại dù có thay đổi | Chưa xử lý exit code `2` của `-detailed-exitcode` | Phân biệt mã 0, 1 và 2 |
| Apply khác plan đã review | Pipeline tạo plan mới hoặc dùng nhầm artifact | Apply đúng file plan đã được phê duyệt |
| State lock timeout | Job khác đang giữ khóa hoặc tiến trình cũ chưa kết thúc | Kiểm tra job đang chạy và backend lock; không tắt khóa tùy tiện |
| Log có dữ liệu nhạy cảm | Logging quá chi tiết hoặc artifact mở quyền | Giảm mức log, giới hạn quyền và xử lý artifact |

Khi debug, ghi nhận root module, workspace, backend context, phiên bản Terraform và nguồn biến đầu vào. Không ghi secret vào log để giúp tái hiện lỗi.

## 15. Quy trình chuẩn cho một lần chạy Terraform tự động

Một quy trình script có thể tổ chức theo thứ tự:

1. Xác định repository root và root module bằng đường dẫn rõ ràng.
2. Chọn môi trường và workspace; xác minh chúng phù hợp với job hiện tại.
3. Nạp biến môi trường từ cấu hình và secret store.
4. Chạy `terraform init` với lock file phù hợp với chính sách.
5. Chạy `terraform validate` để kiểm tra cấu hình.
6. Chạy `terraform plan` với var file, lock timeout và output plan riêng.
7. Xử lý exit code của plan; dừng nếu có lỗi, kết thúc nếu không có thay đổi.
8. Lưu plan artifact ở nơi bảo vệ và chuyển qua bước review/phê duyệt.
9. Apply đúng plan artifact đã được phê duyệt.
10. Lưu kết quả thực thi và dọn dữ liệu tạm theo chính sách.

Luồng tổng quát:

```mermaid
flowchart TD
  A[Chọn root module và môi trường] --> B[Nạp biến môi trường và secret]
  B --> C[terraform init]
  C --> D[terraform validate]
  D --> E[terraform plan -out]
  E --> F{Exit code}
  F -->|0: Không thay đổi| G[Kết thúc thành công]
  F -->|1: Lỗi| H[Dừng và chẩn đoán]
  F -->|2: Có thay đổi| I[Lưu plan artifact]
  I --> J[Review và phê duyệt]
  J --> K[Apply đúng plan đã duyệt]
```

Quy trình này giúp mỗi lần chạy có thể truy vết được cấu hình, môi trường, biến đầu vào và plan đã được phê duyệt. Cổng phê duyệt và quyền apply cần được cấu hình ở hệ thống CI/CD theo mức độ rủi ro của môi trường.

## 16. Những nhầm lẫn thường gặp

**"Terraform chạy tất cả file trong repository."** Không đúng. Terraform xử lý cấu hình của root module trong working directory đã chọn; module con được nạp thông qua khai báo module.

**"Đặt `TF_VAR_name` là cách duy nhất để truyền biến."** Không đúng. Có thể dùng var file hoặc tham số `-var`; cần chọn một nguồn rõ ràng và hiểu thứ tự ưu tiên.

**"`TF_IN_AUTOMATION=1` tự phê duyệt apply."** Không đúng. Biến này chỉ báo ngữ cảnh automation; nó không thay thế quy trình review hoặc tham số điều khiển prompt.

**"`TF_DATA_DIR` là nơi lưu remote state."** Không đúng. Nó điều khiển dữ liệu làm việc cục bộ của Terraform; backend quyết định nơi state được lưu.

**"Mã exit 2 của plan là lỗi."** Không đúng khi dùng `-detailed-exitcode`; mã 2 có nghĩa plan thành công và có thay đổi.

**"Có thể apply lại plan artifact cũ bất cứ lúc nào."** Không đúng. Plan gắn với trạng thái và cấu hình tại thời điểm tạo; nếu state hoặc điều kiện liên quan thay đổi, Terraform có thể từ chối hoặc plan không còn phản ánh ý định mới.

**"Đặt `-auto-approve` trong biến môi trường giúp pipeline đơn giản hơn."** Điều đó có thể bỏ qua điểm kiểm soát cần thiết. Hãy dùng plan artifact đã review và cổng phê duyệt phù hợp.

## 17. Tự kiểm tra mức độ hiểu bài

1. Root module là gì và Terraform xác định cấu hình từ thư mục nào?
2. `-chdir` được đặt ở vị trí nào trong lệnh Terraform?
3. Phân biệt `path.root`, `path.module` và `path.cwd`.
4. `TF_VAR_name` cung cấp input variable như thế nào, và các nguồn biến có thứ tự ưu tiên ra sao?
5. `TF_WORKSPACE`, `TF_INPUT` và `TF_IN_AUTOMATION` giải quyết những vấn đề nào?
6. Phân biệt `TF_DATA_DIR` với backend state và `TF_PLUGIN_CACHE_DIR`.
7. `TF_CLI_ARGS_plan` ảnh hưởng đến lệnh plan ra sao?
8. Vì sao script dùng `-detailed-exitcode` phải xử lý riêng exit code 2?
9. Vì sao nên apply đúng saved plan đã được review?
10. Những dữ liệu nào trong quy trình CLI cần được bảo vệ như secret?

Khi trả lời được các câu hỏi này, người học có thể tổ chức root module theo môi trường, điều khiển Terraform bằng biến môi trường và tham số CLI, viết script xử lý lỗi rõ ràng và kết nối plan/apply với quy trình review an toàn.
