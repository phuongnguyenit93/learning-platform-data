# Hiểu chế độ không tương tác, -input=false và xử lý mã thoát

## Mục tiêu

Terraform thường chạy trong terminal tương tác: CLI có thể yêu cầu nhập giá trị cho input variable, xác nhận thao tác apply hoặc quyết định cách xử lý thay đổi backend. Trong CI/CD, container hoặc tác vụ tự động, không có người ngồi chờ trả lời các câu hỏi đó. Một pipeline cần biết trước dữ liệu đầu vào, tắt các prompt tương tác, phân biệt kế hoạch không có thay đổi với kế hoạch có thay đổi, và xử lý chính xác mã thoát của tiến trình Terraform.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Bài này tập trung vào chế độ chạy không tương tác, cách dùng `-input=false`, sự khác nhau giữa đầu vào và phê duyệt, cùng cách đọc exit code để pipeline không nhầm thay đổi dự kiến với lỗi thực thi.

Sau khi hoàn thành, bạn có thể:

- Phân biệt lệnh Terraform chạy tương tác và không tương tác.
- Giải thích `-input=false` làm gì và những việc nó không làm.
- Cấp input variable và thông tin xác thực backend/provider cho tiến trình tự động.
- Phân biệt `-input=false` với `-auto-approve`.
- Giải thích các exit code `0`, `1`, `2` khi dùng `terraform plan -detailed-exitcode`.
- Viết nhánh xử lý exit code an toàn trong Bash và PowerShell.
- Thiết kế pipeline chỉ apply sau khi plan có thay đổi đã được review và phê duyệt.
- Bảo vệ saved plan, state và log trong quy trình CI/CD.

## Vì sao pipeline cần chế độ không tương tác?

Trong terminal cá nhân, Terraform có thể hỏi người dùng khi thiếu input variable hoặc cần xác nhận một thao tác. Điều này hữu ích khi học và thử nghiệm, nhưng không phù hợp với pipeline tự động vì tiến trình có thể bị treo chờ input hoặc thất bại khi không có terminal.

Các tình huống có thể phát sinh prompt gồm:

- Input variable không có `default` và chưa được cấp giá trị.
- Lệnh `terraform apply` cần người vận hành xác nhận kế hoạch.
- `terraform init` phát hiện thay đổi backend và cần xác nhận cách xử lý state.
- Một tùy chọn CLI hoặc backend yêu cầu giá trị mà pipeline chưa cung cấp.

Một job CI/CD nên nhận mọi đầu vào từ cấu hình đã review, file biến phù hợp với môi trường, biến môi trường hoặc secret store. Khi thiếu dữ liệu bắt buộc, job cần thất bại sớm với thông báo rõ ràng thay vì chờ người dùng.

## `-input=false` có tác dụng gì?

`-input=false` yêu cầu Terraform không hỏi người dùng nhập dữ liệu tương tác trong lệnh đang chạy. Có thể dùng với các lệnh như `init`, `plan` và `apply`:

```shell
terraform init -input=false
terraform plan -input=false
terraform apply -input=false
```

Khi tắt input, Terraform cần nhận giá trị từ nguồn đã được cung cấp. Nếu một input variable bắt buộc chưa có giá trị, Terraform báo lỗi thay vì hiển thị prompt. Tùy tình huống, thao tác cần xác nhận tương tác như migration backend cũng không thể chờ người dùng trả lời và sẽ thất bại nếu chưa được giải quyết bằng cấu hình hoặc tùy chọn phù hợp.

`-input=false` không tự tạo giá trị mặc định, không cấp credential, không bỏ qua lỗi cấu hình và không tự phê duyệt thay đổi. Nó chỉ tắt khả năng hỏi đáp trong lệnh đó.

Có thể đặt biến môi trường `TF_INPUT=0` để tắt input cho các lệnh Terraform trong môi trường hiện tại. Khi cần kiểm soát rõ từng bước của pipeline, truyền `-input=false` ngay trên command line giúp người đọc thấy hành vi không tương tác tại vị trí sử dụng.

## Cấp input variable trước khi chạy

Giả sử cấu hình có các biến:

```hcl
variable "environment" {
  description = "Môi trường triển khai."
  type        = string
}

variable "instance_count" {
  description = "Số instance cần tạo."
  type        = number
  default     = 2
}
```

`environment` không có default nên Terraform cần được cấp giá trị. Với lệnh không tương tác, có thể dùng file biến:

```hcl
# prod.tfvars
environment    = "prod"
instance_count = 3
```

Sau đó chạy:

```shell
terraform plan -input=false -var-file="prod.tfvars"
```

Terraform đọc giá trị từ file và không cần hỏi người dùng. Những nguồn cấp biến phổ biến gồm:

| Nguồn | Ví dụ | Lưu ý |
|---|---|---|
| Giá trị `default` trong variable | `default = 2` | Dùng khi biến không được ghi đè từ nguồn khác |
| File biến tự động | `terraform.tfvars`, `*.auto.tfvars` | Terraform tự nạp theo quy tắc tên file |
| File được chỉ định | `-var-file="prod.tfvars"` | Thể hiện rõ môi trường đang chạy |
| Tham số CLI | `-var="environment=prod"` | Phù hợp với giá trị nhỏ, không nhạy cảm; tránh secret trên command line |
| Biến môi trường | `TF_VAR_environment=prod` | Hữu ích khi nền tảng CI/CD inject giá trị lúc chạy |

Khi cùng một biến được đặt ở nhiều nguồn, Terraform áp dụng quy tắc ưu tiên của input variable. Tránh đặt cùng biến ở nhiều nơi nếu không cần thiết; pipeline nên có một nguồn giá trị rõ ràng để việc review dễ dàng.

## Cấp credential cho provider và backend

`-input=false` không đăng nhập vào cloud hoặc backend thay cho bạn. Provider và backend cần được xác thực bằng cơ chế phù hợp của nền tảng chạy, chẳng hạn workload identity, IAM role, service principal hoặc secret được inject từ secret manager.

Ví dụ, khi chạy trên môi trường AWS đã được gán IAM role phù hợp, provider có thể sử dụng credential chain mặc định:

```hcl
provider "aws" {
  region = var.aws_region
}
```

Pipeline không cần ghi access key vào HCL. Với nền tảng khác, dùng cơ chế xác thực tương ứng của provider và backend. Đảm bảo job có quyền tối thiểu cần thiết để đọc dependency, truy cập state và thực hiện những thay đổi đã được phê duyệt.

Không truyền mật khẩu hoặc token trong tham số `-var` nếu có thể tránh, vì command line có thể xuất hiện trong shell history, log hoặc thông tin tiến trình. Nếu cần input variable nhạy cảm, hãy inject qua secret store và bảo vệ state, plan artifact cùng log; `sensitive = true` chỉ che một số cách hiển thị, không tự loại secret khỏi state.

## Phân biệt `-input=false` và `-auto-approve`

Hai tùy chọn giải quyết hai loại tương tác khác nhau:

| Tùy chọn | Điều khiển điều gì? | Tác động |
|---|---|---|
| `-input=false` | Prompt nhập dữ liệu | Terraform không yêu cầu người dùng nhập giá trị; thiếu dữ liệu bắt buộc sẽ thành lỗi |
| `-auto-approve` | Prompt xác nhận apply | Bỏ qua câu hỏi xác nhận kế hoạch và cho phép apply trực tiếp |

Ví dụ:

```shell
terraform apply -input=false
```

Lệnh này tắt prompt nhập dữ liệu. Nếu apply trực tiếp cần xác nhận mà không có saved plan, Terraform không hỏi người dùng và mặc định xem xác nhận là bị từ chối, nên thay đổi không được áp dụng.

```shell
terraform apply -input=false -auto-approve
```

Lệnh này vừa tắt prompt nhập dữ liệu, vừa bỏ qua bước xác nhận apply. Chỉ dùng khi pipeline đã có cơ chế phê duyệt và quyền triển khai rõ ràng. Không thêm `-auto-approve` chỉ để job chạy qua được; nếu không có gate review, một thay đổi sai có thể được áp dụng tự động.

Một quy trình khác là tạo saved plan, review artifact, rồi apply đúng plan đã lưu:

```shell
terraform plan -input=false -out=tfplan
terraform show tfplan
terraform apply -input=false tfplan
```

Khi truyền saved plan file vào `terraform apply`, Terraform thực hiện chính kế hoạch đã lưu mà không hỏi xác nhận lần nữa. Saved plan vì thế có thể được đưa qua một bước review hoặc approval riêng trước khi apply. Plan file cần được bảo vệ vì có thể chứa dữ liệu nhạy cảm.

## Exit code cơ bản của Terraform

Exit code là mã số mà tiến trình trả về cho shell hoặc hệ thống CI/CD khi lệnh kết thúc. Thông thường, mã `0` biểu thị lệnh hoàn tất thành công và mã khác `0` biểu thị lỗi hoặc một trạng thái đặc biệt được lệnh quy định.

Đối với nhiều lệnh Terraform như `init`, `validate` và `apply`, pipeline thường xử lý `0` là thành công và `1` là lỗi. Tuy nhiên, cần đọc quy ước riêng của lệnh đang chạy; không nên áp một quy tắc duy nhất cho tất cả lệnh và mọi tùy chọn.

Điểm đặc biệt quan trọng là `terraform plan -detailed-exitcode`:

| Exit code | Ý nghĩa khi dùng `-detailed-exitcode` | Cách pipeline nên hiểu |
|---:|---|---|
| `0` | Plan thành công, không có thay đổi | Không cần apply |
| `1` | Có lỗi khi tạo plan | Dừng job và báo lỗi |
| `2` | Plan thành công, có thay đổi | Lưu plan, chuyển sang review/approval |

Nếu không dùng `-detailed-exitcode`, một plan thành công thường trả về `0` dù có hay không có thay đổi. Vì vậy, pipeline muốn phân biệt “không có thay đổi” với “có thay đổi” cần bật tùy chọn này và xử lý mã `2` như một trạng thái hợp lệ cần review, không phải lỗi kỹ thuật.

## Kết hợp `-detailed-exitcode` với saved plan

Có thể tạo plan file và nhận exit code trong cùng một lệnh:

```shell
terraform plan -input=false -detailed-exitcode -var-file="prod.tfvars" -out="prod.tfplan"
```

Nếu mã trả về là `0`, cấu hình không có thay đổi cần áp dụng. Nếu mã là `2`, Terraform đã tạo một kế hoạch có thay đổi; file `prod.tfplan` có thể được chuyển tới bước review. Nếu mã là `1`, quá trình tạo plan thất bại và pipeline cần dừng.

Không tự động apply chỉ vì mã trả về là `2`. Mã này chỉ nói rằng có thay đổi; nó không xác nhận thay đổi đó an toàn hoặc đã được phê duyệt. Hãy review nội dung bằng `terraform show`, áp dụng policy check nếu có, rồi mới cho phép bước apply.

Khi apply saved plan, state có thể đã thay đổi sau thời điểm tạo plan. Terraform có thể từ chối một saved plan đã lỗi thời; khi đó cần tạo plan mới và review lại thay vì cố áp dụng artifact cũ.

## Xử lý exit code trong Bash

Trong Bash, `$?` chứa exit code của lệnh gần nhất. Cần lưu mã ngay sau lệnh Terraform, trước khi chạy `echo`, `cat` hoặc lệnh khác vì những lệnh tiếp theo sẽ thay đổi `$?`.

Ví dụ xử lý `terraform plan -detailed-exitcode`:

```bash
if terraform plan -input=false -detailed-exitcode -out=tfplan; then
  plan_rc=0
else
  plan_rc=$?
fi

case "$plan_rc" in
  0)
    echo "No changes detected."
    ;;
  2)
    echo "Changes detected. Review the saved plan before apply."
    ;;
  *)
    echo "Terraform plan failed with exit code $plan_rc."
    exit "$plan_rc"
    ;;
esac
```

Cách viết `if ... else` giúp bắt cả mã `2` như một nhánh có thể xử lý. Nếu script dùng `set -e`, cần thiết kế nhánh kiểm tra có chủ đích như ví dụ để mã `2` không khiến shell dừng trước khi pipeline phân loại nó.

Nếu plan có thay đổi, bước tiếp theo nên lưu artifact, yêu cầu review/approval và chỉ apply sau khi được cho phép:

```bash
terraform apply -input=false tfplan
```

Khi apply saved plan, không cần thêm `-auto-approve` để vượt prompt xác nhận của plan đã lưu. Quyền chạy bước apply và approval gate vẫn phải được kiểm soát ở nền tảng CI/CD.

## Xử lý exit code trong PowerShell

Trong PowerShell, `$LASTEXITCODE` lưu mã thoát của chương trình native gần nhất, chẳng hạn `terraform.exe`. Hãy đọc giá trị này ngay sau lệnh Terraform:

```powershell
terraform plan -input=false -detailed-exitcode -out=tfplan
$planExitCode = $LASTEXITCODE

switch ($planExitCode) {
    0 {
        Write-Host "No changes detected."
    }
    2 {
        Write-Host "Changes detected. Review the saved plan before apply."
    }
    default {
        Write-Error "Terraform plan failed with exit code $planExitCode."
        exit $planExitCode
    }
}
```

`$?` và `$LASTEXITCODE` không giống nhau. `$?` cho biết trạng thái thành công của câu lệnh PowerShell gần nhất; `$LASTEXITCODE` chứa mã số tiến trình native. Khi cần phân biệt chính xác `0`, `1` và `2` từ Terraform, hãy dùng `$LASTEXITCODE`.

Trong PowerShell 7, cấu hình `$PSNativeCommandUseErrorActionPreference` có thể ảnh hưởng cách native command trả mã khác 0 tương tác với error preference. Dù dùng phiên bản PowerShell nào, hãy kiểm tra và lưu `$LASTEXITCODE` ngay sau lệnh Terraform để nhánh xử lý không phụ thuộc vào output văn bản.

## Mẫu luồng CI/CD có kiểm soát

Một pipeline có thể chia thành các bước sau:

~~~mermaid
flowchart TD
    A[Checkout cấu hình] --> B[Inject identity và input variables]
    B --> C[terraform init -input=false]
    C --> D[terraform validate]
    D --> E[terraform plan -detailed-exitcode -out=tfplan]
    E --> F{Exit code?}
    F -->|0: no changes| G[Đánh dấu plan thành công, không apply]
    F -->|1: error| H[Dừng pipeline và báo lỗi]
    F -->|2: changes| I[Publish plan artifact bảo mật]
    I --> J[Review và approval]
    J --> K[terraform apply tfplan]
    K --> L[Hậu kiểm và ghi nhận kết quả]
~~~

Mẫu Bash rút gọn cho phần plan:

```bash
set -e

terraform init -input=false
terraform validate

if terraform plan -input=false -detailed-exitcode -var-file=prod.tfvars -out=tfplan; then
  plan_rc=0
else
  plan_rc=$?
fi

if [ "$plan_rc" -eq 0 ]; then
  echo "No infrastructure changes."
elif [ "$plan_rc" -eq 2 ]; then
  echo "Plan artifact is ready for review."
  # Pipeline lưu tfplan và chờ approval ở job riêng.
else
  echo "Plan failed with exit code $plan_rc."
  exit "$plan_rc"
fi
```

Đoạn trên chỉ minh họa phần tạo và phân loại plan. Pipeline thực tế cần truyền artifact `tfplan` qua kênh bảo mật, gắn approval với đúng commit và môi trường, rồi chạy apply ở job có quyền triển khai. Không dùng lại plan artifact sau khi cấu hình hoặc state đã thay đổi.

## Các lỗi thường gặp khi chạy không tương tác

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Job dừng vì thiếu input variable | Biến không có default và chưa được cấp | Dùng file biến, `TF_VAR_` hoặc nguồn đầu vào được kiểm soát |
| Job lỗi khi init backend | Thiếu credential, backend config hoặc prompt migration không thể trả lời | Cấp identity/config trước init; xác định rõ `-reconfigure` hay `-migrate-state` |
| Apply thất bại do không có xác nhận | `-input=false` tắt prompt nhưng không tự phê duyệt apply trực tiếp | Dùng saved plan qua approval gate hoặc `-auto-approve` chỉ khi policy cho phép |
| Pipeline coi plan có thay đổi là lỗi | Xử lý mọi mã khác 0 như lỗi | Khi dùng `-detailed-exitcode`, phân biệt mã `2` với mã `1` |
| Pipeline báo thành công dù plan lỗi | Chỉ đọc text output hoặc ghi đè `$?`/`$LASTEXITCODE` trước khi lưu | Kiểm tra exit code ngay sau tiến trình Terraform |
| Pipeline apply plan cũ | Artifact được dùng sau khi state hoặc cấu hình thay đổi | Tạo plan mới và review lại khi saved plan không còn hợp lệ |
| Secret xuất hiện trong log | In biến môi trường, bật debug log hoặc truyền secret qua command line | Dùng secret store, masking, hạn chế log và bảo vệ state/plan |

## Checklist review trước khi bật non-interactive mode

- Mọi input variable bắt buộc đã có nguồn cấp rõ ràng.
- Backend và provider xác thực được bằng identity hoặc secret được inject an toàn.
- Lệnh Terraform dùng `-input=false` ở các bước tự động phù hợp.
- Quy trình apply có approval gate; `-auto-approve` chỉ được dùng khi đã có chính sách cho phép.
- Nếu dùng `-detailed-exitcode`, pipeline xử lý riêng mã `0`, `1` và `2`.
- Exit code được lưu ngay sau lệnh native, không suy ra từ thông báo trên màn hình.
- Saved plan và state được bảo vệ như dữ liệu có thể chứa secret.
- Artifact plan gắn với đúng commit, workspace, backend và môi trường.
- Job thất bại rõ ràng khi thiếu input, credential hoặc khi plan có lỗi.

## Bài tự kiểm tra

1. `-input=false` làm gì khi Terraform thiếu một input variable bắt buộc?
2. Vì sao `-input=false` không tương đương với `-auto-approve`?
3. Khi dùng `terraform plan -detailed-exitcode`, mã `2` biểu thị điều gì?
4. Vì sao pipeline cần lưu `$?` trong Bash hoặc `$LASTEXITCODE` trong PowerShell ngay sau lệnh Terraform?
5. Khi plan trả mã `2`, những bước nào cần diễn ra trước khi apply?
6. Vì sao saved plan cần được bảo vệ và không nên áp dụng lại sau khi state đã thay đổi?

Bạn hoàn thành bài khi có thể cấu hình một lệnh Terraform chạy không tương tác, cấp đủ biến và credential, phân biệt được prompt nhập dữ liệu với prompt phê duyệt, và viết được nhánh xử lý exit code đúng cho `terraform plan -detailed-exitcode`.

Trong module Terraform, non-interactive mode giúp CI/CD chạy ổn định và không bị treo chờ input. Chất lượng của pipeline phụ thuộc vào việc cấp dữ liệu có kiểm soát, review saved plan và xử lý exit code theo đúng ngữ nghĩa của lệnh; một tiến trình kết thúc với mã `2` vì có thay đổi cần được review, không nên bị hiểu nhầm thành lỗi hoặc tự động apply.
