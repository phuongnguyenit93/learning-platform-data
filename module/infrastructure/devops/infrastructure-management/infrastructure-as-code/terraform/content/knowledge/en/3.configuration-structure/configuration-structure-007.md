# Quản lý .terraform, .terraform.lock.hcl, state và plan trong Git

Terraform dùng nhiều loại tệp và dữ liệu để biến cấu hình HCL thành thay đổi hạ tầng có thể kiểm soát. Một số thành phần phục vụ riêng cho máy đang chạy Terraform, một số ghi nhận phiên bản provider, một số lưu trạng thái tài nguyên, và một số mô tả thay đổi dự kiến. Khi đưa dự án vào Git, cần xác định rõ thành phần nào thuộc mã nguồn cần chia sẻ, thành phần nào là dữ liệu vận hành hoặc có thể chứa thông tin nhạy cảm.

Trong quy trình quản lý hạ tầng bằng Terraform, Git lưu lịch sử thay đổi của cấu hình và các quyết định phụ thuộc cần tái lập. State và plan phục vụ quá trình vận hành nên cần được quản lý theo cơ chế bảo mật, phân quyền và lưu trữ phù hợp. Đưa nhầm các tệp này vào repository có thể làm lộ dữ liệu, gây xung đột giữa thành viên hoặc khiến pipeline sử dụng sai trạng thái.

Sau bài học này, người học có thể:

- Phân biệt thư mục `.terraform/`, tệp `.terraform.lock.hcl`, state và saved plan.
- Xác định tệp nào nên commit và tệp nào cần loại khỏi Git.
- Viết `.gitignore` phù hợp cho repository Terraform.
- Giải thích vì sao lock file provider cần được review và commit.
- Chọn cách lưu state và plan phù hợp với quy trình làm việc nhóm, CI/CD.
- Xây dựng luồng Git từ thay đổi cấu hình đến review plan và apply có kiểm soát.

## 1. Bốn thành phần có vai trò khác nhau

Một thư mục dự án Terraform có thể chứa cấu hình `.tf`, biến đầu vào, lock file provider, thư mục làm việc cục bộ, state và plan. Các thành phần này không có cùng mục đích và không nên được quản lý giống nhau.

| Thành phần | Nội dung và mục đích | Cách quản lý thông thường trong Git |
| --- | --- | --- |
| `.terraform/` | Dữ liệu làm việc cục bộ do Terraform tạo khi khởi tạo, gồm metadata backend, provider đã cài và module đã tải. | Không commit; thêm vào `.gitignore`. |
| `.terraform.lock.hcl` | Ghi nhận các lựa chọn phiên bản provider và checksum để những lần khởi tạo sau dùng cùng dependency đã được chọn. | Commit và review cùng thay đổi cấu hình. |
| State, thường là `terraform.tfstate` khi dùng local backend | Ánh xạ cấu hình với đối tượng thực tế, lưu định danh và thuộc tính tài nguyên mà Terraform quản lý. | Không commit; lưu bằng backend và cơ chế bảo vệ phù hợp. |
| Saved plan, ví dụ `change.tfplan` | Kết quả kế hoạch đã lưu để có thể review hoặc áp dụng chính kế hoạch đó. | Không commit; nếu cần chia sẻ qua CI/CD, dùng kho artifact có kiểm soát truy cập và thời hạn lưu. |

Điểm cần nhớ là lock file không phải state lock. `.terraform.lock.hcl` giúp cố định lựa chọn phiên bản provider; khóa state ngăn nhiều tiến trình cùng ghi state trong lúc thao tác và phụ thuộc vào backend hỗ trợ locking.

## 2. Thư mục `.terraform/`: dữ liệu làm việc cục bộ

Khi chạy `terraform init`, Terraform chuẩn bị thư mục làm việc cho cấu hình hiện tại. Thư mục `.terraform/` thường chứa các dữ liệu như:

- Metadata cho backend đã khởi tạo và thông tin cấu hình làm việc.
- Provider plugin đã tải về cho dự án.
- Các module được tải về từ nguồn đã khai báo.
- Những dữ liệu nội bộ khác mà Terraform cần để vận hành thư mục cấu hình.

Đây là dữ liệu có thể tái tạo bằng cách khởi tạo lại dự án. Nội dung của thư mục phụ thuộc cấu hình, nền tảng và môi trường đang chạy. Vì vậy, commit `.terraform/` sẽ làm repository phình to, đưa dữ liệu máy cá nhân vào lịch sử Git và có thể gây khác biệt không cần thiết giữa các môi trường.

Thông thường, sau khi clone repository, thành viên chạy:

```bash
terraform init
```

Terraform đọc cấu hình, lock file và backend để chuẩn bị lại thư mục `.terraform/` trên máy đó. Nếu lock file được commit và không yêu cầu nâng cấp dependency, Terraform có thể chọn lại các phiên bản provider đã được nhóm ghi nhận.

Không xóa hoặc sửa thủ công metadata bên trong `.terraform/` khi Terraform đang chạy. Nếu thư mục bị hỏng hoặc cần khởi tạo lại, hãy dừng tiến trình đang thao tác trên thư mục cấu hình, xem xét nguyên nhân rồi thực hiện lại `terraform init`. Không xóa state chỉ vì muốn làm mới `.terraform/`: state là dữ liệu riêng và có vòng đời khác.

## 3. `.terraform.lock.hcl`: khóa lựa chọn phiên bản provider

Terraform cần provider để giao tiếp với nền tảng hạ tầng. Cấu hình có thể đặt ràng buộc phiên bản provider trong khối `required_providers`, nhưng một ràng buộc như `~> 5.0` vẫn có thể cho phép nhiều phiên bản cụ thể. Lock file ghi lại phiên bản đã được chọn và các checksum mà Terraform dùng để xác minh gói provider.

Ví dụ cấu hình khai báo provider:

```hcl
terraform {
  required_providers {
    example = {
      source  = "example-org/example"
      version = "~> 2.4"
    }
  }
}
```

Sau khi chạy `terraform init`, Terraform có thể tạo hoặc cập nhật `.terraform.lock.hcl`. Nội dung có dạng HCL và có thể bao gồm phiên bản cụ thể cùng các giá trị `h1:` hoặc `zh:` dùng để xác minh package:

```hcl
provider "registry.terraform.io/example-org/example" {
  version     = "2.4.3"
  constraints = "~> 2.4"
  hashes = [
    "h1:...",
    "zh:...",
  ]
}
```

Đây là ví dụ rút gọn để minh họa cấu trúc; checksum thực tế do Terraform tạo và phải được giữ nguyên. Không tự điền checksum giả hoặc chỉnh phiên bản trong lock file bằng tay.

### Vì sao cần commit lock file?

Nếu không chia sẻ lock file, mỗi máy hoặc pipeline có thể chọn một phiên bản provider khác nhau trong phạm vi ràng buộc cho phép. Điều này làm giảm khả năng tái lập và có thể tạo ra khác biệt khi provider thay đổi hành vi giữa các bản phát hành.

Với một dự án ứng dụng Terraform, `.terraform.lock.hcl` thường là một phần của mã nguồn cần đưa vào Git. Khi người phát triển thêm provider hoặc chủ động nâng cấp provider, thay đổi lock file cần xuất hiện trong pull request để reviewer biết dependency nào sẽ được dùng.

### Cách làm việc với lock file

Khởi tạo hoặc đồng bộ dependency theo lock file hiện có:

```bash
terraform init
```

Trong pipeline cần bảo đảm không tự ý thay đổi lựa chọn provider, có thể dùng chế độ chỉ đọc lock file:

```bash
terraform init -lockfile=readonly
```

Khi chủ động cập nhật provider trong phạm vi ràng buộc đã khai báo, dùng:

```bash
terraform init -upgrade
```

Lệnh `-upgrade` cho phép Terraform tìm các phiên bản mới thỏa ràng buộc và cập nhật lock file. Vì vậy, chỉ nên dùng khi có chủ đích nâng cấp dependency. Sau đó cần review diff, kiểm thử cấu hình và commit thay đổi lock file cùng với thay đổi liên quan.

Nếu nhóm phát triển trên nhiều hệ điều hành hoặc kiến trúc, lock file có thể cần checksum cho nhiều nền tảng. Có thể dùng `terraform providers lock` với các tùy chọn nền tảng thích hợp để chuẩn bị checksum cho các môi trường cần hỗ trợ. Hãy tạo lock file bằng Terraform và review kết quả, thay vì tự sửa danh sách checksum.

### Lock file không khóa mọi dependency

`.terraform.lock.hcl` tập trung vào provider. Nó không thay thế việc quản lý nguồn và phiên bản module. Với module lấy từ registry, nên khai báo `version` phù hợp trong khối `module`; với module lấy từ Git, nên dùng ref ổn định như tag hoặc commit đã xác định thay vì phụ thuộc vào nhánh thay đổi liên tục.

Lock file cũng không ghi nhận phiên bản Terraform CLI đang chạy. Phiên bản CLI được ràng buộc riêng bằng `required_version` trong khối `terraform` và cần được thống nhất trong tài liệu môi trường hoặc cấu hình CI/CD.

## 4. State: dữ liệu vận hành cần được bảo vệ

Terraform state ánh xạ các địa chỉ resource trong cấu hình với định danh của đối tượng thực tế. State giúp Terraform biết resource nào đã được tạo, thuộc tính nào đã được ghi nhận và cần so sánh điều gì khi lập kế hoạch thay đổi.

Với local backend mặc định, state thường nằm trong tệp `terraform.tfstate` tại thư mục cấu hình. Terraform cũng có thể tạo bản sao lưu cục bộ, chẳng hạn `terraform.tfstate.backup`. Khi dùng remote backend, state được lưu ở hệ thống backend thay vì được quản lý như một tệp thông thường trong repository.

### Vì sao không commit state?

State có thể chứa:

- Tên, định danh, địa chỉ mạng và thuộc tính của tài nguyên hạ tầng.
- Thông tin kết nối hoặc giá trị nhạy cảm mà provider trả về.
- Giá trị bí mật được đưa vào cấu hình hoặc được ghi nhận trong quá trình tạo tài nguyên.
- Cấu trúc nội bộ giúp suy ra cách tổ chức hệ thống.

Đánh dấu một biến là `sensitive` chủ yếu kiểm soát cách Terraform hiển thị giá trị trong một số đầu ra; điều đó không có nghĩa giá trị bị loại khỏi state hoặc mọi plan. Do đó, state cần được xem là dữ liệu nhạy cảm ngay cả khi cấu hình đã dùng `sensitive = true`.

Đưa state vào Git còn tạo ra các bản sao trong lịch sử commit, nhánh, bản clone và bản sao lưu. Xóa tệp khỏi commit mới không tự loại bỏ dữ liệu khỏi lịch sử đã được chia sẻ. Vì thế, repository không phải nơi lưu state dùng chung.

### Dùng backend phù hợp cho nhóm

Khi nhiều người hoặc pipeline cùng quản lý một môi trường, nên dùng remote backend phù hợp để lưu state tập trung. Backend cần đáp ứng các yêu cầu vận hành của tổ chức, gồm:

- Lưu trữ bền vững và có cơ chế mã hóa phù hợp.
- Phân quyền truy cập theo người, nhóm hoặc workload identity.
- Hỗ trợ state locking nếu backend cung cấp khả năng này.
- Có lịch sử phiên bản hoặc cơ chế phục hồi theo yêu cầu vận hành.
- Có quy trình sao lưu, giám sát và xử lý sự cố.

Ví dụ minh họa một backend từ xa:

```hcl
terraform {
  backend "remote" {
    organization = "example-organization"

    workspaces {
      name = "network-production"
    }
  }
}
```

Đây là cấu hình minh họa cho backend remote tương ứng; tên organization, workspace và cách xác thực phải được thay bằng giá trị của môi trường thực tế. Mỗi loại backend có cú pháp và khả năng khác nhau. Cần đọc tài liệu của backend được chọn để cấu hình lưu trữ, xác thực và locking.

Backend và provider là hai thành phần khác nhau. Provider quản lý tài nguyên của nền tảng; backend lưu state và có thể cung cấp cơ chế phối hợp truy cập state. Cấu hình backend thường được chuẩn bị trong `terraform init`.

### State locking và thao tác đồng thời

Khi backend hỗ trợ locking, Terraform khóa state trong một số thao tác có khả năng ghi để ngăn các tiến trình cùng cập nhật một state đồng thời. Nếu một tiến trình khác đang giữ khóa, tiến trình mới có thể phải chờ hoặc kết thúc với thông báo state lock.

Không nên tìm cách vượt khóa chỉ để làm lệnh chạy tiếp. Trước hết, xác định tiến trình nào đang giữ khóa và nó còn hoạt động hay không. Chỉ sử dụng thao tác force-unlock theo quy trình xử lý sự cố của nhóm, sau khi đã xác minh khóa bị bỏ sót và không còn tiến trình hợp lệ đang thao tác. Mở khóa sai thời điểm có thể khiến hai tiến trình cùng ghi state.

Lock file `.terraform.lock.hcl` không cung cấp cơ chế này. Việc commit lock file không ngăn hai người chạy `terraform apply` cùng lúc; điều đó phụ thuộc vào backend và quy trình vận hành.

## 5. Saved plan: kế hoạch thay đổi đã lưu

Lệnh `terraform plan` đọc cấu hình, state và thông tin provider để tính toán các thay đổi dự kiến. Nếu chạy không có `-out`, Terraform hiển thị kế hoạch trên terminal. Nếu cần lưu lại kế hoạch để áp dụng đúng nội dung đã review, có thể dùng:

```bash
terraform plan -out=change.tfplan
```

Tệp `change.tfplan` là saved plan ở định dạng nhị phân. Có thể đọc nội dung dễ hiểu bằng:

```bash
terraform show change.tfplan
```

Và áp dụng chính kế hoạch đã lưu bằng:

```bash
terraform apply change.tfplan
```

Khi truyền tệp plan đã lưu vào `terraform apply`, Terraform thực hiện các hành động trong kế hoạch đó và không yêu cầu tạo lại một kế hoạch tương tác mới. Nếu state hoặc điều kiện liên quan đã thay đổi khiến plan không còn áp dụng được, Terraform có thể từ chối và yêu cầu lập plan mới.

### Vì sao không commit saved plan?

Saved plan có thể chứa dữ liệu nhạy cảm và thông tin về tài nguyên, kể cả các giá trị được đánh dấu `sensitive`. Định dạng nhị phân cũng không phù hợp để review bằng diff Git. Kế hoạch còn gắn với trạng thái và thời điểm tạo ra nó; lưu lâu hoặc dùng lại sau khi môi trường đã thay đổi có thể khiến nó lỗi thời.

Vì vậy, không đưa `*.tfplan` hoặc tệp saved plan tương tự vào repository. Nếu quy trình CI/CD cần chuyển plan từ bước review sang bước apply, hãy dùng artifact storage riêng có phân quyền, mã hóa, thời hạn lưu ngắn và liên kết rõ với commit, workspace hoặc môi trường đã tạo plan. Chỉ người hoặc workload được phê duyệt mới có quyền đọc và sử dụng artifact đó.

Đầu ra dạng văn bản từ `terraform plan` cũng cần được xem xét trước khi đăng lên pull request hoặc hệ thống log công khai. Nó có thể hiển thị thông tin nội bộ và một số giá trị không nên chia sẻ rộng rãi. Đầu ra JSON từ `terraform show -json` đặc biệt cần được bảo vệ vì có thể chứa nhiều dữ liệu cấu trúc và giá trị nhạy cảm.

## 6. Cấu hình `.gitignore` cho repository Terraform

Repository cần bỏ qua dữ liệu có thể tái tạo, state cục bộ, plan đã lưu và các tệp sự cố. Ví dụ:

```gitignore
# Terraform working directory
/.terraform/

# Local state and state backups
*.tfstate
*.tfstate.*

# Saved plan files
*.tfplan
*.plan

# Crash logs
crash.log
crash.*.log

# Local CLI configuration and override files
.terraformrc
terraform.rc
override.tf
override.tf.json
*_override.tf
*_override.tf.json
```

Không thêm `.terraform.lock.hcl` vào danh sách ignore. Đây là tệp dependency cần được commit để các môi trường dùng lựa chọn provider nhất quán.

Không nhất thiết phải ignore tất cả `*.tfvars` một cách máy móc. Một số dự án commit các tệp biến mẫu hoặc giá trị mặc định không nhạy cảm. Với tệp chứa mật khẩu, token, private key hoặc dữ liệu nhạy cảm, hãy loại khỏi Git và dùng secret manager hoặc cơ chế cấp bí mật của CI/CD. Có thể thêm các đường dẫn cụ thể vào `.gitignore`, ví dụ:

```gitignore
# Examples: ignore only local files that contain secrets
secrets.tfvars
secrets.auto.tfvars
local.private.tfvars
```

Tệp mẫu có thể được commit nếu đã loại bỏ bí mật và dùng giá trị giả, ví dụ `terraform.tfvars.example`. Cần thống nhất quy ước đặt tên trong nhóm để tránh nhầm tệp mẫu với tệp chứa thông tin thật.

Sau khi cập nhật `.gitignore`, kiểm tra những gì Git đang theo dõi:

```bash
git status --short
git check-ignore -v .terraform/ terraform.tfstate change.tfplan
```

`git check-ignore -v` giúp xác định quy tắc nào đang bỏ qua một đường dẫn. Nếu một tệp đã được Git theo dõi từ trước, thêm quy tắc ignore không tự bỏ tệp đó khỏi index. Cần gỡ khỏi index một cách có chủ đích, ví dụ:

```bash
git rm --cached terraform.tfstate
```

Lệnh trên chỉ bỏ tệp khỏi index của Git, không xóa tệp trong working tree. Nếu state đã từng được commit hoặc đẩy lên remote, việc này không xóa các bản sao trong lịch sử; hãy coi đó là một sự cố dữ liệu và thực hiện quy trình xử lý, thu hồi hoặc xoay vòng bí mật phù hợp.

## 7. Nên commit gì trong dự án Terraform?

Một repository thường cần giữ các tệp mô tả hạ tầng và dependency đã được nhóm review:

| Nên commit | Chỉ commit khi đã kiểm tra | Không commit |
| --- | --- | --- |
| Tệp cấu hình `.tf`, cấu trúc module, tài liệu và ví dụ không chứa bí mật. | Tệp `.tfvars` chứa tham số môi trường nhưng đã xác nhận không có secret và phù hợp chính sách dự án. | Thư mục `.terraform/`. |
| `.terraform.lock.hcl`. | Tệp output hoặc báo cáo plan đã được làm sạch, được phép công khai và có mục đích review rõ ràng. | `terraform.tfstate`, state backup và mọi state export. |
| Tệp biến mẫu như `terraform.tfvars.example`. | Tệp cấu hình backend mẫu đã bỏ thông tin định danh hoặc bí mật của môi trường. | Saved plan như `change.tfplan`, `*.tfplan` hoặc artifact plan nhạy cảm. |
| `.gitignore`, tài liệu quy trình và cấu hình kiểm tra CI/CD. | Tệp cấu hình môi trường không nhạy cảm theo chính sách lưu trữ của tổ chức. | Credential, private key, token, tệp secret và log có thể chứa dữ liệu nhạy cảm. |

Quyết định commit cần xét cả nội dung và chính sách của tổ chức. Tên tệp không bảo đảm tệp đó an toàn: một tệp `.tf` hoặc log vẫn có thể chứa bí mật nếu người viết đưa giá trị trực tiếp vào cấu hình.

## 8. Quy trình Git cho thay đổi Terraform

Một luồng làm việc có kiểm soát có thể tổ chức như sau:

```mermaid
flowchart TD
    A[Clone repository] --> B[terraform init]
    B --> C[Chỉnh sửa cấu hình HCL]
    C --> D[terraform fmt và validate]
    D --> E[Review diff cấu hình và lock file]
    E --> F[Commit và mở pull request]
    F --> G[CI tạo terraform plan]
    G --> H[Review plan theo môi trường]
    H --> I{Được phê duyệt?}
    I -- Chưa --> J[Điều chỉnh hoặc đóng yêu cầu]
    I -- Rồi --> K[Apply theo quy trình được duyệt]
    K --> L[Kiểm tra kết quả và lưu dấu vết triển khai]
```

Trong luồng này, Git lưu cấu hình, lock file và lịch sử review. Backend lưu state. Saved plan được tạo trong bước CI hoặc trong môi trường triển khai và chỉ lưu ở nơi phù hợp nếu cần chuyển tiếp sang bước apply.

### Bước 1: Đồng bộ repository và khởi tạo

```bash
git switch main
git pull --ff-only
terraform init
```

Nếu pipeline hoặc môi trường cần tuân thủ lock file nghiêm ngặt, dùng `terraform init -lockfile=readonly`. Với remote backend, xác nhận đang làm việc đúng workspace hoặc phạm vi state của môi trường dự kiến.

### Bước 2: Kiểm tra thay đổi trước khi commit

```bash
terraform fmt -check -recursive
terraform validate
git status --short
git diff -- . ':!*.tfstate'
```

Review cả cấu hình HCL và `.terraform.lock.hcl`. Nếu lock file thay đổi ngoài dự kiến, tìm nguyên nhân trước khi commit. Không đưa state, plan hoặc tệp bí mật vào staging.

### Bước 3: Tạo pull request và plan

Sau khi thay đổi được commit, pipeline nên khởi tạo đúng phiên bản CLI và provider, rồi tạo plan cho đúng môi trường. Ví dụ:

```bash
terraform init -lockfile=readonly
terraform plan -out=review.tfplan
terraform show review.tfplan
```

Nếu cần lưu plan để bước apply sử dụng chính xác kết quả đã review, chuyển tệp qua artifact storage được bảo vệ. Không đẩy tệp đó vào Git. Pull request cần cho reviewer biết phạm vi môi trường, commit được kiểm tra, thay đổi dự kiến và yêu cầu phê duyệt tương ứng.

### Bước 4: Apply và xác minh

Sau khi đáp ứng phê duyệt, pipeline hoặc người có quyền thực hiện apply theo quy trình của môi trường. Nếu dùng saved plan đã review, áp dụng đúng artifact được tạo từ commit tương ứng. Sau triển khai, kiểm tra kết quả thực tế, theo dõi lỗi và bảo đảm state được backend cập nhật thành công.

Không dùng lại plan cũ sau khi có thay đổi cấu hình, state hoặc điều kiện môi trường làm mất hiệu lực của kế hoạch. Khi Terraform từ chối plan vì không còn hợp lệ, cần tạo và review plan mới.

## 9. Các tình huống thường gặp

| Tình huống | Nguyên nhân hoặc rủi ro | Cách xử lý |
| --- | --- | --- |
| `.terraform/` xuất hiện trong `git status` | Repository chưa ignore thư mục làm việc hoặc thư mục đã được track. | Thêm `/.terraform/` vào `.gitignore`; nếu đã track, gỡ khỏi index sau khi xác nhận đúng đường dẫn. |
| `.terraform.lock.hcl` thay đổi sau `terraform init` | Provider mới được thêm, lock file chưa có lựa chọn cho nền tảng hiện tại hoặc lệnh nâng cấp đã được chạy. | Review diff, kiểm tra phiên bản và checksum; chỉ commit khi thay đổi có chủ đích. |
| CI báo lock file cần cập nhật | Cấu hình provider và lock file không đồng bộ, hoặc pipeline dùng chế độ readonly. | Cập nhật lock file trong môi trường phát triển, review và commit; không tắt readonly để che giấu sai lệch trong pipeline. |
| State bị conflict hoặc đang bị khóa | Nhiều tiến trình cùng thao tác hoặc lần chạy trước kết thúc bất thường. | Xác định tiến trình giữ khóa và backend; chờ hoặc xử lý theo quy trình sự cố. Chỉ force-unlock sau khi xác minh an toàn. |
| State bị commit lên Git | `.gitignore` thiếu quy tắc hoặc tệp đã được track trước đó. | Ngăn chia sẻ tiếp, báo người phụ trách, xử lý lịch sử và bản sao theo quy trình; đánh giá, thu hồi hoặc xoay vòng bí mật có thể đã lộ. |
| Apply báo saved plan không còn hợp lệ | State hoặc điều kiện liên quan đã thay đổi kể từ lúc plan được tạo. | Tạo plan mới, review lại và xin phê duyệt theo quy trình. |
| Thành viên khác nhau chọn provider khác phiên bản | Lock file không được commit hoặc mỗi người tự nâng cấp dependency. | Commit lock file, dùng `terraform init` theo lock file và chỉ nâng cấp qua thay đổi được review. |

## 10. Checklist trước khi đưa thay đổi lên Git

Trước khi mở pull request hoặc chạy pipeline triển khai, hãy kiểm tra:

1. Các tệp `.tf` và module chỉ chứa cấu hình, không nhúng credential hoặc bí mật.
2. `.terraform/` được bỏ qua bởi Git.
3. `.terraform.lock.hcl` được theo dõi và thay đổi của nó đã được review.
4. `terraform.tfstate`, state backup và các bản export state không nằm trong staging hoặc commit.
5. Saved plan không được commit; nếu cần chuyển sang bước apply, artifact được lưu trong nơi có phân quyền và thời hạn phù hợp.
6. Các tệp biến chứa bí mật được quản lý qua secret manager hoặc cơ chế cấp secret của môi trường.
7. Pipeline sử dụng phiên bản Terraform CLI và provider phù hợp với repository.
8. Plan được tạo cho đúng môi trường và được review trước khi apply.
9. Backend có cấu hình truy cập, bảo vệ state và locking phù hợp với số lượng người hoặc pipeline cùng thao tác.

## Kết luận

Quản lý Terraform trong Git cần tách bạch mã nguồn, dependency và dữ liệu vận hành. Thư mục `.terraform/` có thể tái tạo nên được bỏ qua; `.terraform.lock.hcl` cần commit để giữ lựa chọn provider nhất quán; state phải được lưu ở backend an toàn; saved plan cần được bảo vệ như artifact vận hành và không đưa vào repository. Khi kết hợp `.gitignore`, review lock file, backend có kiểm soát truy cập và quy trình pull request, plan, apply rõ ràng, nhóm có thể tái lập thay đổi hạ tầng và giảm rủi ro rò rỉ dữ liệu hoặc ghi state đồng thời.
