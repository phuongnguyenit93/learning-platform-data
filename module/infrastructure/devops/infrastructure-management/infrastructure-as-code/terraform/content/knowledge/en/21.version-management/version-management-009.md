# Thử nghiệm nâng cấp trên phạm vi nhỏ trước môi trường quan trọng

## Vì sao cần thử nghiệm nâng cấp theo từng giai đoạn?

Nâng cấp Terraform có thể liên quan đến nhiều thành phần: Terraform CLI, provider, module dùng chung và các module nội bộ. Mỗi thành phần có cách quản lý phiên bản và mức ảnh hưởng khác nhau. Một phiên bản provider mới có thể thay đổi schema, giá trị mặc định hoặc cách xử lý thuộc tính; module mới có thể đổi resource address, input/output hoặc thứ tự phụ thuộc; Terraform CLI mới có thể thay đổi hành vi kiểm tra cấu hình và lập kế hoạch.

Nếu nâng cấp trực tiếp trong môi trường production, một thay đổi tưởng như nhỏ có thể dẫn đến replacement, destroy, cập nhật ngoài dự kiến hoặc lỗi khi đọc state. Cách an toàn hơn là thử nâng cấp trên một phạm vi nhỏ có state riêng, dùng dữ liệu đại diện và quyền hạn giới hạn, sau đó mở rộng qua dev, staging rồi mới đến môi trường quan trọng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, thử nghiệm nâng cấp là một phần của quản lý phiên bản có kiểm soát. Mục tiêu không chỉ là xác nhận lệnh `terraform init` chạy thành công, mà còn đánh giá plan, khả năng tương thích state, hành vi provider, output, dependency graph và kết quả sau apply trước khi mở rộng thay đổi.

## Phân biệt các lớp phiên bản cần quản lý

Một cấu hình Terraform có nhiều lớp phiên bản độc lập. Cần xác định lớp nào đang được nâng cấp để chọn đúng cách kiểm soát.

| Thành phần | Cách khai báo/kiểm soát | Tác động cần đánh giá |
|---|---|---|
| Terraform CLI | `required_version` và phiên bản toolchain trong máy/CI | Cú pháp, hành vi plan/apply, khả năng đọc state và tương thích provider |
| Provider | `required_providers`, version constraints và `.terraform.lock.hcl` | Schema resource/data source, API behavior, computed attributes và state migration |
| Registry module | `source` và `version` trong module block | Input/output, resource address, defaults, dependency và breaking changes |
| Git module | `source` kèm `ref` hoặc revision | Nội dung module tại commit/tag được chọn |
| Module nội bộ | Quy ước version/revision của repository và quy trình phát hành | Tương thích giao diện, migration resource address và hành vi triển khai |

Không nên gộp tất cả thay đổi thành một lần nâng cấp nếu chưa có lý do. Tách từng lớp giúp xác định nguyên nhân khi plan thay đổi và giúp rollback rõ ràng hơn.

## Quản lý phiên bản Terraform CLI

Terraform CLI là công cụ chạy cấu hình. Root module có thể giới hạn các phiên bản CLI được hỗ trợ bằng `required_version`:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

`required_version` kiểm tra phiên bản Terraform CLI, không cài đặt hoặc tự nâng cấp Terraform. Máy phát triển và pipeline vẫn cần chọn một phiên bản cụ thể thông qua công cụ quản lý toolchain hoặc image đã được kiểm soát.

Trước khi nâng cấp CLI, ghi nhận phiên bản đang dùng:

```bash
terraform version
```

Sau đó chọn phiên bản đích, đọc release notes và kiểm tra yêu cầu tương thích. Thử trên một nhánh riêng hoặc runner thử nghiệm, dùng đúng cấu hình và state thử nghiệm. Không nâng CLI đồng thời với nhiều thay đổi provider/module nếu mục tiêu là xác định chính xác thay đổi nào làm plan khác đi.

`required_version` là một khoảng phiên bản được chấp nhận, không phải khóa phiên bản duy nhất. Nếu tổ chức cần kết quả CI nhất quán, hãy pin phiên bản Terraform CLI trong cấu hình runner hoặc công cụ quản lý phiên bản và đồng bộ giữa các pipeline.

## Version constraint của provider

Provider được khai báo trong `required_providers`. Version constraint xác định những phiên bản provider mà cấu hình chấp nhận:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Một số cách viết thường gặp:

| Constraint | Phạm vi được chấp nhận |
|---|---|
| `"= 5.31.0"` | Chỉ phiên bản `5.31.0` |
| `">= 5.20.0, < 6.0.0"` | Từ `5.20.0` đến trước `6.0.0` |
| `"~> 5.0"` | Từ `5.0.0` đến trước `6.0.0` |
| `"~> 5.31.0"` | Từ `5.31.0` đến trước `5.32.0` |

Toán tử `~>` cho phép cập nhật trong phạm vi tương thích được xác định bởi số thành phần phiên bản. Cần đọc constraint chính xác: `~> 5.0` rộng hơn `~> 5.31.0`.

Constraint không tự ghi nhận phiên bản đã cài đặt. Nó chỉ mô tả tập phiên bản hợp lệ. Terraform dùng lock file để ghi lại lựa chọn provider cụ thể và checksum của package.

## Vai trò của .terraform.lock.hcl

`.terraform.lock.hcl` là dependency lock file do Terraform tạo để ghi nhận phiên bản provider đã được chọn và checksum xác minh package. File này giúp các lần `terraform init` tiếp theo trên các máy hoặc runner khác nhau sử dụng cùng lựa chọn provider, miễn là constraint vẫn cho phép và package phù hợp nền tảng.

Ví dụ rút gọn:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.31.0"
  constraints = "~> 5.0"
  hashes = [
    "h1:example-checksum-placeholder"
  ]
}
```

Đây chỉ là ví dụ cấu trúc; không tự viết checksum minh họa vào lock file thật. Terraform tạo và xác minh các hash thực tế khi khởi tạo provider.

Lock file áp dụng cho provider dependencies. Nó không khóa phiên bản Terraform CLI và không đóng vai trò lock version cho registry module. Với module từ registry, khai báo `version` trong module block; với module Git, pin `ref` hoặc revision phù hợp.

Nên commit `.terraform.lock.hcl` vào version control để nhóm và CI dùng cùng lựa chọn provider. Khi nâng cấp provider, review diff của lock file như một phần thay đổi mã nguồn. Không xóa lock file chỉ để giải quyết lỗi init; việc đó có thể khiến Terraform chọn phiên bản khác trong phạm vi constraint.

## Nâng cấp provider có chủ đích

Thông thường, `terraform init` giữ lựa chọn provider trong lock file nếu lựa chọn đó vẫn đáp ứng constraint. Để yêu cầu Terraform tìm phiên bản mới nhất phù hợp với các constraint hiện tại, dùng:

```bash
terraform init -upgrade
```

Lệnh này có thể cập nhật lựa chọn provider trong lock file và cũng có thể nâng cấp module dependencies theo quy tắc source/version đã khai báo. Vì vậy, trước khi dùng trong một thay đổi chỉ nhằm nâng provider, cần kiểm tra các module source có được pin rõ ràng không và review toàn bộ diff sau init.

Quy trình có kiểm soát:

1. Tạo nhánh nâng cấp riêng.
2. Xác nhận version constraints và phiên bản provider hiện tại trong lock file.
3. Chọn phiên bản đích và đọc release notes, deprecation, breaking changes.
4. Điều chỉnh constraint nếu cần để giới hạn phạm vi nâng cấp.
5. Chạy `terraform init -upgrade` trong working directory thử nghiệm.
6. Review `.terraform.lock.hcl` để biết provider nào thay đổi và phiên bản nào được chọn.
7. Chạy `terraform validate` và tạo plan trên state thử nghiệm.
8. Kiểm tra replacement, destroy, thay đổi computed attributes và các giá trị unknown.

Trong CI cần bảo đảm lock file được sử dụng đúng như đã review. Có thể dùng chế độ chỉ đọc lock file khi init:

```bash
terraform init -lockfile=readonly
```

Chế độ này giúp pipeline thất bại nếu cần thay đổi lock file thay vì âm thầm ghi lại lựa chọn dependency. Chỉ dùng sau khi lock file đã được tạo và commit phù hợp với nền tảng runner.

## Nâng cấp module

Module từ Terraform Registry có thể khai báo version constraint ngay trong module block:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "production"
  cidr = "10.60.0.0/16"
}
```

Với module Git, có thể pin tag hoặc commit revision:

```hcl
module "application" {
  source = "git::https://example.com/platform/application.git?ref=v2.4.0"
}
```

Không nên dùng branch thay đổi liên tục như `main` cho một triển khai cần tái lập, trừ khi pipeline có cơ chế khóa revision đã resolve và review đầy đủ. Module source/version nên thể hiện rõ phiên bản nội dung được sử dụng.

Nâng cấp module có thể thay đổi:

- Tên, kiểu hoặc tính bắt buộc của input variables.
- Output names hoặc cấu trúc dữ liệu trả về.
- Resource types, resource addresses và `for_each` keys.
- Giá trị mặc định, tags, encryption hoặc cấu hình bảo mật.
- Dependency graph, lifecycle meta-arguments và hành vi replacement.
- Provider version constraints và yêu cầu Terraform CLI.

Đọc changelog và migration guide của module trước khi nâng cấp. Nếu module đổi resource address, kiểm tra `moved` blocks hoặc hướng dẫn migration để Terraform không hiểu nhầm là xóa tài nguyên cũ và tạo tài nguyên mới.

## Tạo phạm vi thử nghiệm nhỏ và cô lập

Một thử nghiệm nâng cấp có giá trị cần dùng cấu hình đại diện nhưng có blast radius thấp. Có thể chọn một root configuration thử nghiệm hoặc một môi trường dev riêng, dùng backend key/state riêng và tài khoản/project có quyền hạn giới hạn.

Phạm vi thử nghiệm nên:

- Dùng cùng phiên bản module và provider dự kiến triển khai rộng hơn.
- Bao gồm những resource types và tính năng quan trọng đang dùng ở production.
- Có dữ liệu đầu vào tương tự nhưng không chứa dữ liệu production nhạy cảm.
- Dùng state riêng, backend riêng hoặc workspace chỉ khi ranh giới quyền và vòng đời phù hợp.
- Không dùng credential có quyền thay đổi production nếu thử nghiệm không cần đến.
- Có thể tạo và dọn tài nguyên với chi phí, quota và thời gian giới hạn.

Workspace CLI chỉ tách state; nó không tự tạo account, credential hoặc security boundary. Nếu thử nghiệm cần bảo đảm không thể tác động production, dùng tài khoản/project và danh tính triển khai riêng, backend/policy riêng và pipeline có quyền tối thiểu. Không xem một workspace tên `test` là đủ để cô lập.

Một bài thử nhỏ không nhất thiết chỉ có một resource. Nó cần đủ đại diện để kiểm tra những schema và dependency có nguy cơ bị ảnh hưởng, nhưng chỉ bao gồm phạm vi có thể khôi phục và quan sát được.

## Quy trình nâng cấp từ nhỏ đến lớn

Một rollout theo giai đoạn giúp phát hiện vấn đề trước khi ảnh hưởng đến môi trường quan trọng.

### Giai đoạn 1: chuẩn bị và đánh giá thay đổi

- Ghi nhận phiên bản Terraform CLI, provider và module hiện tại.
- Xác định phiên bản đích, lý do nâng cấp và thời hạn hỗ trợ.
- Đọc release notes, deprecation và breaking changes.
- Xem các resource types, data sources và module interfaces có liên quan.
- Xác định state nào sẽ thử trước và ai chịu trách nhiệm review.

### Giai đoạn 2: thử trong môi trường dev hoặc sandbox

Tạo nhánh riêng, cập nhật constraint hoặc module version, chạy init theo kế hoạch và review lock file. Sau đó chạy:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan -out=upgrade-dev.tfplan
```

Review toàn bộ plan, đặc biệt các hành động replace/destroy, thay đổi `count`/`for_each`, unknown values và output. Nếu plan phù hợp, phê duyệt rồi apply saved plan trên state thử nghiệm. Sau apply, xác minh tài nguyên thực tế, health check và log.

### Giai đoạn 3: thử trên staging

Áp dụng cùng bộ phiên bản đã được thử ở dev. Không chạy `init -upgrade` một cách độc lập để staging tự chọn phiên bản mới khác; hãy dùng lock file và module source/revision đã review. Tạo plan mới trên state staging, vì state và dữ liệu môi trường có thể khác dev.

Kiểm tra integration, kết nối dịch vụ, quyền, output, logging, metric và các thao tác vận hành. Nếu phát hiện vấn đề, dừng rollout và sửa trong nhánh nâng cấp trước khi thử lại.

### Giai đoạn 4: triển khai có kiểm soát lên production

Chỉ sau khi dev và staging đạt yêu cầu mới mở rộng sang production. Sao lưu state theo chính sách, xác minh backend/workspace, tạo plan mới trên state production và yêu cầu review độc lập. Áp dụng saved plan đã phê duyệt, theo dõi apply và kiểm tra sau triển khai.

Không dùng saved plan từ dev hoặc staging để apply vào production. Saved plan gắn với state và dữ liệu của lần plan cụ thể; mỗi môi trường phải có plan riêng.

## Đọc plan khi nâng cấp

Nâng cấp provider hoặc module có thể tạo ra nhiều khác biệt hơn một lần thay đổi input thông thường. Cần đọc cả summary và từng resource:

| Dấu hiệu trong plan | Cần kiểm tra |
|---|---|
| `~` update in-place | Thuộc tính nào thay đổi, API có downtime hoặc side effect không |
| `-/+` destroy rồi create | Vì sao cần replacement, dữ liệu có bị mất và phụ thuộc có bị gián đoạn không |
| `+/-` create rồi destroy | Nền tảng có cho phép hai resource cùng tồn tại, quota và tên có xung đột không |
| `known after apply` | Giá trị nào chưa biết, có ảnh hưởng khóa `for_each` hoặc số lượng `count` không |
| Resource address biến mất/xuất hiện | Có đổi module path, `for_each` key hoặc resource name không; có cần `moved` block không |
| Nhiều resource thay đổi cùng lúc | Có phải do provider default/schema mới, module refactor hay drift đã tồn tại không |

Không đánh giá thành công chỉ bằng việc plan không báo lỗi. Một plan có thể hợp lệ về mặt cú pháp nhưng vẫn đề xuất replacement hoặc thay đổi bảo mật ngoài ý muốn. Cần so sánh hành động với mục tiêu nâng cấp và yêu cầu vận hành.

Không dùng `-target` như chiến lược canary mặc định để chỉ apply một phần graph. Targeted plan có thể bỏ sót thay đổi liên quan và tạo trạng thái triển khai khó hiểu. Nếu cần thử một phần nhỏ, hãy tạo root configuration hoặc state thử nghiệm được thiết kế rõ ràng, với ranh giới tài nguyên phù hợp.

## Sao lưu state và chuẩn bị rollback

Trước lần apply đầu tiên bằng phiên bản mới, cần có bản sao state và khả năng khôi phục từ backend. Có thể xuất state đang chọn:

```bash
terraform state pull > state-before-upgrade.json
```

File state có thể chứa dữ liệu nhạy cảm; lưu ở vùng được bảo vệ và không commit vào Git. Với remote backend hỗ trợ versioning, xác nhận lịch sử phiên bản và quy trình khôi phục. Nếu có nhiều workspace, sao lưu và ghi nhận từng workspace riêng.

Rollback cần được phân biệt theo loại thay đổi:

- Nếu chỉ thay đổi code/constraint và chưa apply, thường có thể quay lại commit trước và lock file cũ.
- Nếu provider/module mới đã apply, state có thể đã được cập nhật hoặc migrate schema; phiên bản cũ có thể không đọc được state mới.
- Nếu resource đã bị replacement hoặc destroy, khôi phục code không tự phục hồi dữ liệu hoặc tài nguyên đã mất.
- Nếu module đổi resource address, cần xem `moved` block và trạng thái binding trước khi revert.

Không giả định downgrade provider luôn an toàn. Một số provider có state schema mới mà phiên bản cũ không hỗ trợ. Trước khi nâng cấp trên production, kiểm tra tài liệu provider về state compatibility và chuẩn bị cách khôi phục đã được thử nghiệm. Khôi phục backup state chỉ khi hiểu rõ các thao tác đã xảy ra sau thời điểm backup; ghi đè state mới hơn bằng bản cũ có thể làm mất binding và cập nhật.

## Ví dụ quy trình nâng cấp provider

Giả sử dự án đang dùng AWS provider `5.31.0` và muốn thử một bản cập nhật trong cùng major version. Cấu hình ban đầu:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.31.0"
    }
  }
}
```

Sau khi đọc release notes và chọn phiên bản phù hợp, nhóm có thể mở rộng constraint trong một nhánh nâng cấp, ví dụ:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.32.0"
    }
  }
}
```

Sau đó chạy `terraform init -upgrade`, review `.terraform.lock.hcl`, validate và plan trên state thử nghiệm. Nếu phiên bản được chọn không phù hợp hoặc lock file có thay đổi ngoài dự kiến, dừng và điều chỉnh constraint trước khi apply.

Khi thử nghiệm đạt, commit cấu hình và lock file đã review. Staging và production dùng cùng commit/revision đó, nhưng mỗi môi trường tạo plan riêng và được phê duyệt theo quy trình của nó.

## Kiểm soát nâng cấp trong CI/CD

Pipeline nên tách bước cập nhật dependency khỏi bước triển khai thường xuyên:

1. Job nâng cấp dependency chạy trong nhánh riêng, cập nhật constraint, module version và lock file.
2. CI kiểm tra format, validate và các kiểm thử module phù hợp.
3. Reviewer kiểm tra changelog, lock file diff và plan của môi trường thử nghiệm.
4. Pipeline triển khai dev, sau đó staging, theo cùng bộ dependency đã khóa.
5. Production yêu cầu plan riêng, approval gate và quyền apply hạn chế.
6. Sau apply, pipeline hoặc hệ thống vận hành kiểm tra health, metric và log.

Trong pipeline triển khai bình thường, tránh chạy `terraform init -upgrade` mỗi lần vì có thể chọn dependency mới trong phạm vi constraint và làm kết quả thay đổi mà không có commit lock file tương ứng. Dùng `terraform init` cùng lock file đã review; nếu cần khóa không cho pipeline sửa file, dùng `-lockfile=readonly`.

Plan artifact có thể chứa thông tin nhạy cảm và các hành động đã được tính toán. Giới hạn quyền đọc, không đưa file plan hoặc state vào artifact công khai, và chỉ apply plan được tạo cho đúng backend/workspace/environment.

## Những lỗi thường gặp và cách xử lý

**Nâng cấp nhiều thành phần cùng lúc.** Khi plan thay đổi, khó xác định nguyên nhân. Tách CLI, provider và module thành các thay đổi có phạm vi rõ, trừ khi có yêu cầu tương thích bắt buộc phải nâng cùng nhau.

**Xóa `.terraform.lock.hcl` để ép cập nhật.** Việc này loại bỏ lựa chọn provider đã được kiểm soát. Dùng `terraform init -upgrade` trong nhánh nâng cấp và review diff thay vì xóa lock file.

**Cho rằng lock file khóa cả module và CLI.** Lock file ghi nhận provider selection. Pin Terraform CLI trong toolchain và pin module bằng `version` hoặc Git revision.

**Chạy `init -upgrade` trong mọi pipeline.** Các runner có thể chọn provider khác nhau theo thời điểm. Dùng lock file đã commit và chỉ cập nhật dependency qua quy trình review riêng.

**Dùng workspace làm ranh giới bảo mật cho thử nghiệm.** Workspace chỉ tách state. Dùng account/project, credential, backend và policy riêng nếu cần cô lập khỏi production.

**Plan có nhiều replacement nhưng vẫn apply vì validate đã qua.** Validate kiểm tra cấu hình; nó không xác nhận hành động runtime là an toàn. Review từng replacement, dữ liệu và dependency trước apply.

**Cho rằng rollback chỉ cần hạ version.** State schema có thể đã được provider mới migrate; resource có thể đã bị thay thế hoặc xóa. Backup state, backend versioning và kế hoạch phục hồi cần được chuẩn bị trước.

**Dùng `-target` để nâng cấp từng resource trong production.** Targeted apply không phải rollout strategy tổng quát và có thể bỏ qua dependency. Thiết kế phạm vi thử nghiệm bằng state/root configuration riêng.

## Checklist trước khi mở rộng nâng cấp

| Hạng mục | Điều kiện đạt |
|---|---|
| Phạm vi nâng cấp | Đã xác định rõ CLI, provider hoặc module nào thay đổi |
| Tương thích | Đã đọc release notes, deprecation và migration guide |
| Phiên bản | Constraint và toolchain được pin theo chính sách |
| Lock file | `.terraform.lock.hcl` được review và commit |
| Module source | Registry version hoặc Git revision được cố định |
| Môi trường thử nghiệm | Có state riêng, quyền giới hạn và dữ liệu đại diện |
| Plan | Không có create/replace/destroy ngoài mục tiêu; mọi diff được giải thích |
| Apply thử nghiệm | Thành công và được kiểm tra bằng health/log/metric |
| Rollback | Có backup state, backend versioning và phương án tương thích schema |
| Staging | Đã xác minh trên cùng dependency revision dự kiến dùng ở production |
| Production | Có plan riêng, approval gate và người chịu trách nhiệm |

## Kết luận

Thử nâng cấp trên phạm vi nhỏ giúp phát hiện vấn đề về CLI, provider, module và state trước khi chúng ảnh hưởng môi trường quan trọng. Hãy quản lý riêng version constraints, Terraform CLI, provider lock file và module source; tạo state thử nghiệm có ranh giới quyền phù hợp; đọc release notes, review lock file và plan; sau đó triển khai lần lượt qua dev, staging và production. Sao lưu state và chuẩn bị rollback trước lần apply đầu tiên, vì downgrade provider không phải lúc nào cũng tương thích với state đã được nâng cấp. Chỉ mở rộng khi hành vi resource, dependency, dữ liệu và ứng dụng đã được xác minh trong phạm vi nhỏ.
