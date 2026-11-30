# Cố định nguồn module Git bằng tag hoặc commit phù hợp

Terraform có thể tải module trực tiếp từ một Git repository. Cách gọi này thuận tiện khi nhóm muốn tái sử dụng module qua nhiều repository hoặc phát hành module theo quy trình Git. Tuy nhiên, kết quả triển khai phụ thuộc vào Git ref được chọn. Nếu dùng branch luôn thay đổi như `main`, cùng một cấu hình Terraform có thể tải mã nguồn khác nhau ở hai thời điểm khác nhau.

Để plan và apply có thể được review, tái lập và kiểm toán, cần cố định module Git bằng một tag phát hành được bảo vệ hoặc một commit SHA cụ thể. Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài học này giải thích cú pháp Git source, cách chọn ref, trade-off giữa tag và commit, quy trình cập nhật module và cách xác thực private repository an toàn.

## Mục tiêu

Sau bài học, người học có thể:

- Khai báo module Git bằng `git::` và tham số `ref`.
- Phân biệt branch, tag và commit SHA.
- Chọn tag hoặc commit phù hợp với yêu cầu tái lập của từng môi trường.
- Hiểu rủi ro khi tag hoặc branch bị di chuyển.
- Dùng Git source có thư mục con và shallow clone đúng cách.
- Cập nhật module có review bằng `terraform init` và `terraform init -upgrade`.
- Xác thực private Git repository mà không nhúng secret vào source URL.
- Kiểm tra provenance, checksum/signature và lịch sử phát hành của module.

## 1. Vì sao phải cố định Git ref?

Một Git repository có thể tiếp tục thay đổi sau khi module được gọi. Nếu module source trỏ tới branch `main`, branch đó có thể nhận commit mới mà không cần thay đổi file `.tf` của root module.

Ví dụ:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=main"
}
```

Ở lần khởi tạo đầu tiên, `main` có thể trỏ tới commit `A`. Một tuần sau, branch có thể trỏ tới commit `B`. Hai lần cài đặt module từ cùng một dòng cấu hình có thể dùng hai phiên bản nội dung khác nhau.

Điều này tạo ra các rủi ro:

- Một lần chạy mới có thể thay đổi resource mà người review không thấy diff module trong repository ứng dụng.
- Hai pipeline chạy ở hai thời điểm có thể lập plan từ hai nội dung module khác nhau.
- Khó xác định commit nào đã tạo ra một thay đổi production.
- Rollback trở nên khó khăn nếu branch đã tiến lên hoặc bị force-push.
- Sự cố từ module mới có thể lan tới nhiều root module cùng tham chiếu branch.

Ghim Git ref giúp xác định rõ nội dung module mà một lần triển khai sẽ sử dụng. Với production, ưu tiên tag phát hành được bảo vệ hoặc commit SHA đầy đủ đã được review.

## 2. Cú pháp Git source của Terraform

Terraform nhận diện Git source bằng tiền tố `git::`. Cấu trúc tổng quát:

```text
git::<git-url>//<module-subdirectory>?ref=<git-ref>
```

Ví dụ:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.2"

  name       = "orders-prod"
  cidr_block = "10.40.0.0/16"
}
```

Các thành phần:

- `git::`: chỉ định Terraform sử dụng Git để tải source.
- URL repository: địa chỉ Git repository, ví dụ GitHub, GitLab hoặc máy chủ Git nội bộ.
- `//modules/network`: đường dẫn thư mục con bên trong repository.
- `?ref=v1.4.2`: chọn Git ref có tên `v1.4.2`, thường là tag phát hành.

Nếu module nằm ngay ở repository root, có thể bỏ phần `//<module-subdirectory>`:

```hcl
module "shared" {
  source = "git::https://github.com/example-org/terraform-shared.git?ref=v2.1.0"
}
```

Khi dùng subdirectory, dấu `//` phân cách repository root với thư mục module. Không thay bằng một dấu `/` thông thường vì phần sau có thể bị hiểu là một phần của URL repository.

## 3. Branch, tag và commit SHA khác nhau thế nào?

Git ref có thể là branch, tag hoặc commit. Cả ba đều có thể được dùng trong tham số `ref`, nhưng mức độ ổn định khác nhau.

| Ref | Đặc điểm | Rủi ro | Cách dùng phù hợp |
| --- | --- | --- | --- |
| Branch, ví dụ `main` | Con trỏ di chuyển khi có commit mới | Nội dung thay đổi theo thời gian; có thể bị force-push | Phát triển và thử nghiệm module |
| Tag, ví dụ `v1.4.2` | Tên phát hành dễ đọc, thường gắn với một commit | Tag có thể bị xóa hoặc di chuyển nếu repository cho phép | Tiêu thụ release đã được bảo vệ |
| Commit SHA | Xác định một commit cụ thể trong lịch sử Git | Dài và khó đọc; source có thể không còn khả dụng nếu repository bị xóa/rewritten | Production hoặc triển khai cần tái lập chính xác |

Branch thuận tiện khi phát triển liên tục. Tag thuận tiện cho quản lý release. Commit SHA cung cấp cách ghim chính xác nhất vào một commit cụ thể trong repository.

## 4. Ghim module bằng tag phát hành

Tag thường được dùng để đánh dấu một bản phát hành module. Nhóm có thể áp dụng Semantic Versioning để tên tag thể hiện mức thay đổi:

- `v1.4.2`: bản vá tương thích trong nhánh 1.x.
- `v1.5.0`: bổ sung tính năng có thể tương thích.
- `v2.0.0`: thay đổi lớn có thể phá vỡ interface cũ.

Ví dụ gọi module bằng tag:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.2"

  environment = "production"
  cidr_block  = "10.40.0.0/16"
}
```

Ưu điểm của tag:

- Dễ đọc trong cấu hình và plan review.
- Thể hiện ý định sử dụng một release cụ thể.
- Dễ liên hệ với release notes, changelog và pull request phát hành.
- Hỗ trợ quy trình promotion cùng một module release qua nhiều môi trường.

Tag chỉ ổn định nếu repository có chính sách bảo vệ ref. Git cho phép người có quyền xóa tag hoặc tạo lại tag cùng tên ở commit khác. Vì vậy:

- Bảo vệ tag release khỏi force update và xóa ngoài quy trình.
- Giới hạn quyền tạo và sửa tag.
- Dùng annotated/signed tag nếu quy trình phát hành yêu cầu xác thực người phát hành.
- Lưu commit SHA tương ứng trong release record hoặc deployment metadata.
- Review nội dung commit trước khi cập nhật tag được dùng bởi production.

Terraform không tự xác minh chữ ký tag hoặc danh tính người phát hành chỉ vì source URL chứa tag. Việc xác minh chữ ký/provenance cần được thực hiện trong quy trình Git/CI phù hợp.

## 5. Ghim module bằng commit SHA

Commit SHA xác định một commit cụ thể. Ví dụ:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=0123456789abcdef0123456789abcdef01234567"

  environment = "production"
  cidr_block  = "10.40.0.0/16"
}
```

Trong môi trường production, dùng full commit SHA giúp reviewer biết chính xác nội dung Git cần tải. Khi branch tiến lên commit mới, source vẫn trỏ tới commit cũ.

Ưu điểm:

- Không bị thay đổi chỉ vì branch nhận commit mới.
- Không phụ thuộc tag có bị di chuyển hay không.
- Dễ đối chiếu với commit đã được kiểm tra và phê duyệt.
- Phù hợp với deployment cần tái lập hoặc điều tra sự cố.

Nhược điểm:

- Khó đọc hơn tên tag phát hành.
- Cần quy trình cập nhật SHA có review.
- Repository phải tiếp tục lưu giữ commit đó; nếu repository bị xóa hoặc lịch sử bị rewrite, việc tải lại có thể thất bại.

Với hệ thống yêu cầu độ bền cao, có thể mirror repository hoặc lưu trữ source artifact theo chính sách tổ chức. Ghim SHA xác định nội dung commit, nhưng không tự bảo đảm máy chủ Git luôn sẵn sàng.

## 6. Không dùng branch thay cho release pin trong production

Branch là con trỏ thay đổi theo lịch sử commit. Nếu cấu hình production dùng `ref=main`, một commit mới trên branch có thể trở thành module được tải trong lần init tiếp theo.

Ví dụ không phù hợp cho triển khai production cần tái lập:

```hcl
module "database" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/database?ref=main"
}
```

Branch vẫn hữu ích trong quá trình phát triển module, thử nghiệm pull request hoặc môi trường sandbox. Trước khi promotion, cần tạo tag release hoặc chọn commit SHA đã được review.

Quy trình gợi ý:

1. Phát triển module trên branch tính năng.
2. Review code, chạy kiểm tra và tạo pull request.
3. Merge vào branch chính.
4. Tạo tag release sau khi xác nhận chất lượng.
5. Cập nhật root module để dùng tag hoặc commit SHA tương ứng.
6. Tạo plan và review tác động ở development.
7. Promotion cùng ref đã chọn qua staging và production.

Không thay ref giữa các môi trường trong cùng một đợt promotion nếu mục tiêu là xác nhận cùng một module artifact. Nếu cần thử phiên bản mới, hãy tạo một thay đổi nâng cấp riêng.

## 7. Git source với thư mục con

Một repository có thể chứa nhiều module:

```text
terraform-modules/
├── modules/
│   ├── network/
│   ├── database/
│   └── application/
├── examples/
└── README.md
```

Có thể tải từng module từ cùng repository và cùng ref:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.2"
}

module "database" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/database?ref=v1.4.2"
}
```

Điều này giúp các module cùng sử dụng một release của repository. Nếu mỗi module cần vòng đời phát hành độc lập, nhóm có thể tách repository hoặc thiết kế tag/versioning policy phù hợp để tránh nâng cấp một module làm ảnh hưởng module khác.

Đường dẫn subdirectory phải tồn tại tại ref đã chọn. Nếu tag cũ chưa có thư mục module mới, Terraform sẽ không tìm thấy module khi init.

## 8. Shallow clone với depth

Để giảm dữ liệu Git cần tải, source có thể dùng query parameter `depth`:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.2&depth=1"
}
```

Shallow clone tải lịch sử giới hạn thay vì toàn bộ repository. Cách này có thể giảm thời gian và băng thông khi repository lớn.

Khi dùng `depth`, Git ref phải là tên branch hoặc tag mà Git có thể checkout theo shallow clone; không dùng commit SHA tùy ý làm `ref` trong cấu hình shallow clone. Nếu cần ghim commit SHA cụ thể, bỏ `depth` để Terraform có thể checkout commit đó theo cơ chế Git thông thường.

Chỉ thêm `depth=1` khi hiểu giới hạn của máy chủ Git và ref. Nếu init thất bại do không tìm thấy ref hoặc không thể shallow fetch, hãy kiểm tra URL/ref và bỏ `depth` khi cần.

## 9. Private Git repository và xác thực

Module có thể nằm trong repository riêng của tổ chức. Terraform cần quyền đọc repository trong giai đoạn init.

### Dùng SSH

```hcl
module "network" {
  source = "git::ssh://git@github.com/example-org/private-terraform-modules.git//modules/network?ref=v1.4.2"
}
```

Máy chạy Terraform cần SSH key hoặc agent có quyền đọc repository. Trong CI/CD, có thể dùng deploy key chỉ đọc và giới hạn vào repository cần thiết.

### Dùng HTTPS

Với HTTPS, dùng Git credential helper hoặc cơ chế xác thực do nền tảng CI cung cấp. Không nhúng token vào URL như sau:

```hcl
# Không nên: token có thể bị lưu trong source hoặc log
module "network" {
  source = "git::https://user:token@example.com/org/modules.git?ref=v1.4.2"
}
```

Thay vào đó:

- Cấp token qua secret manager hoặc credential helper.
- Dùng token có quyền read-only và thời hạn phù hợp.
- Không in credential ra log init.
- Kiểm tra host key hoặc TLS certificate theo chính sách.
- Thu hồi và luân chuyển credential khi người dùng/runner không còn cần quyền.

Xác thực thành công chỉ chứng minh runner có thể đọc repository; nó không chứng minh module đáng tin cậy. Vẫn phải review source và commit provenance.

## 10. Source phải là chuỗi tĩnh

Terraform cần biết module source trong giai đoạn `terraform init`. Vì vậy, `source` phải được khai báo bằng chuỗi literal trong module block.

Ví dụ không hợp lệ:

```hcl
variable "module_ref" {
  type = string
}

module "network" {
  source = "git::https://github.com/example-org/modules.git//network?ref=${var.module_ref}"
}
```

Không thể dùng input variable, local hoặc output để ghép source/ref. Nếu cần nâng cấp module, hãy thay đổi chuỗi `source` trong một pull request có review.

Thiết kế này giúp nguồn module hiển thị rõ trong cấu hình và có thể được kiểm tra trước khi init tải mã nguồn.

## 11. Cập nhật module bằng terraform init

`terraform init` tải module source vào working directory và khởi tạo các dependency cần thiết:

```bash
terraform init
```

Module được cài vào thư mục `.terraform/modules` và metadata cài đặt được ghi trong `.terraform/modules/modules.json`. Đây là cache/metadata cục bộ, không phải nơi quản lý version chính thức.

Khi thay đổi source URL, thư mục con hoặc ref trong cấu hình, chạy lại `terraform init` để cài module theo source mới.

### Dùng -upgrade

Khi muốn cập nhật các dependency đã cài lên phiên bản mới phù hợp với ràng buộc, dùng:

```bash
terraform init -upgrade
```

Với Git source, ref trong source quyết định nội dung được checkout. Nếu ref là branch, lần upgrade có thể tải commit mới nhất của branch. Nếu ref là tag hoặc commit SHA, Terraform dùng ref đã chỉ định; tuy nhiên tag vẫn có thể bị di chuyển nếu repository không bảo vệ tag.

Không chạy `init -upgrade` một cách tự động trong bước deploy production mà không review. Lệnh có thể cập nhật cả provider và module dependency theo cấu hình hiện tại. Hãy xem diff source, provider selection và plan sau khi nâng cấp.

## 12. Git module ref không được ghim bởi .terraform.lock.hcl

`.terraform.lock.hcl` ghi nhận lựa chọn provider và checksum của provider package. File này không phải lockfile để cố định Git module ref.

Đối với module Git, thông tin ghim nằm trong `source`, ví dụ:

```hcl
module "network" {
  source = "git::https://github.com/example-org/modules.git//network?ref=0123456789abcdef0123456789abcdef01234567"
}
```

Đối với Registry module, version constraint được khai báo bằng `version`. Với Git module, dùng `ref` trong URL. Không thêm thuộc tính `version` vào Git module để mong Terraform tự khóa tag hoặc commit.

Khi review thay đổi module Git, hãy xem trực tiếp diff của `source`. Nếu muốn lưu thông tin dễ đọc cho release, có thể ghi tag và commit SHA tương ứng trong release note hoặc deployment metadata.

## 13. Tag phát hành và commit SHA: chọn cách nào?

Có thể chọn theo mục tiêu vận hành:

| Nhu cầu | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Phát triển nhanh trong branch | Branch | Dễ nhận thay đổi liên tục, phù hợp sandbox. |
| Dùng một release module đã công bố | Protected tag | Dễ đọc, gắn với release notes và quy trình phát hành. |
| Triển khai production cần tái lập tuyệt đối | Full commit SHA | Ghim chính xác commit được review. |
| Cần hiển thị release name và audit commit | Tag kèm ghi nhận SHA | Con người đọc tag, hệ thống lưu thêm commit identity. |
| Repository dùng quy trình release nghiêm ngặt | Signed/protected tag và SHA | Có thể kiểm tra publisher và nội dung đã phát hành. |

Một quy ước thực tế là root module production dùng tag release được bảo vệ, đồng thời pipeline ghi lại commit SHA thực tế đã tải. Với hệ thống yêu cầu khả năng tái lập nghiêm ngặt, có thể đặt thẳng full SHA trong source.

## 14. Kiểm tra module trước khi cập nhật ref

Trước khi đổi từ ref cũ sang ref mới, hãy kiểm tra:

1. Repository có đúng tổ chức/publisher và đúng quyền sở hữu không?
2. Tag hoặc commit có tồn tại trên remote repository không?
3. Tag có được bảo vệ khỏi việc di chuyển hoặc xóa không?
4. Commit có được review và merge qua quy trình đã phê duyệt không?
5. Release notes có mô tả thay đổi input/output và breaking changes không?
6. Module có thay đổi provider requirements hoặc provider version constraints không?
7. Có resource nào bị thay thế, xóa hoặc thay đổi quyền truy cập không?
8. Các ví dụ và kiểm thử module có chạy trên phiên bản Terraform/provider mục tiêu không?
9. Private Git credential có quyền tối thiểu và còn hiệu lực không?
10. Có thể quay lại ref cũ nếu plan mới gây tác động không mong muốn không?

Terraform không tự bảo đảm tag được ký, commit đã qua code review hoặc repository không bị xâm phạm. Những yêu cầu đó cần được thực thi bởi Git hosting, CI policy và quy trình release của tổ chức.

## 15. Quy trình nâng cấp module Git có kiểm soát

Một quy trình nâng cấp có thể gồm:

1. Chọn release tag hoặc commit SHA mới từ repository module.
2. Đọc changelog, release notes và diff từ ref đang dùng tới ref mới.
3. Kiểm tra tag/signature/provenance theo chính sách tổ chức.
4. Cập nhật `source` trong root module bằng một pull request.
5. Chạy `terraform init` để cài ref mới; dùng `-upgrade` khi cần cập nhật dependency đã cài.
6. Chạy `terraform validate` và các kiểm tra phù hợp cho cấu hình.
7. Tạo plan mới và review mọi create/update/destroy/replacement.
8. Thử nghiệm ở development, sau đó staging.
9. Promotion cùng ref đã được chọn sang production sau phê duyệt.
10. Ghi lại commit SHA thực tế, source URL, thời điểm và kết quả triển khai.

Không đổi tag hoặc commit của module sau khi plan đã được review mà không tạo lại plan. Plan được tạo từ nội dung module cũ không thể đại diện cho source mới.

## 16. Rollback về module ref trước đó

Nếu module mới gây lỗi, rollback thường là đưa `source` về tag hoặc commit đã được xác định trước đó, sau đó init và lập plan mới.

Ví dụ:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.1"
}
```

Quy trình rollback:

1. Xác định ref trước đó và commit SHA tương ứng.
2. Khôi phục source trong pull request hoặc revert commit cấu hình.
3. Chạy `terraform init` để cài lại module source.
4. Tạo plan mới và kiểm tra tác động trước apply.
5. Xác minh resource state và dịch vụ sau rollback.

Rollback module source không tự động khôi phục hạ tầng về trạng thái cũ. Nếu module mới đã apply thay đổi không tương thích hoặc đã xóa dữ liệu, việc quay lại mã nguồn cũ có thể tạo plan khác hoặc không thể khôi phục. Cần đánh giá migration, backup và khả năng tương thích ngược trước khi nâng cấp.

## 17. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Terraform tải module khác giữa hai lần init | Source dùng branch thay đổi | Ghim tag được bảo vệ hoặc full commit SHA. |
| `Module not found` | Sai repository URL, subdirectory hoặc ref | Kiểm tra URL, `//subdirectory` và ref trên remote. |
| Không tìm thấy tag | Tag chưa được push hoặc tên tag sai | Xác minh tag trên remote và cập nhật source đúng tên. |
| Tag cùng tên nhưng nội dung thay đổi | Tag bị xóa/tạo lại hoặc di chuyển | Bảo vệ tag và lưu commit SHA trong release metadata. |
| Shallow clone không checkout được commit | `depth` được dùng với commit SHA thay vì branch/tag | Bỏ `depth` khi cần ghim commit SHA cụ thể. |
| Private repository trả về permission denied | SSH key/token thiếu quyền hoặc credential chưa được cấp | Kiểm tra deploy key, credential helper và quyền read-only. |
| `terraform init` vẫn dùng module đã cài | Source/ref chưa đổi hoặc chưa yêu cầu cập nhật | Kiểm tra `.terraform/modules/modules.json`, source và chạy init phù hợp. |
| `version` không có tác dụng với Git source | `version` dành cho Registry module | Dùng `ref` trong Git URL. |
| `.terraform.lock.hcl` không thay đổi khi module ref đổi | Lockfile này quản lý provider | Review diff `source` trong module block. |
| Rollback source nhưng plan vẫn có thay đổi lớn | Hạ tầng đã thay đổi theo phiên bản mới hoặc module không tương thích ngược | Review plan, state và migration; không apply chỉ dựa trên việc đổi ref. |

## 18. Bài thực hành

Mục tiêu là mô phỏng việc ghim module bằng tag và commit SHA. Có thể tạo repository Git local riêng cho lab; không cần tài khoản cloud.

Tạo repository có cấu trúc:

```text
terraform-module-lab/
├── modules/
│   └── service-info/
│       ├── main.tf
│       └── outputs.tf
└── README.md
```

Trong `modules/service-info/main.tf`:

```hcl
variable "service_name" {
  type = string
}

resource "terraform_data" "service" {
  input = {
    name = var.service_name
  }
}
```

Trong `modules/service-info/outputs.tf`:

```hcl
output "service_id" {
  value = terraform_data.service.id
}
```

Thực hiện:

1. Tạo Git repository local và commit module ban đầu.
2. Tạo tag `v1.0.0` trỏ tới commit đầu tiên.
3. Tạo root module riêng gọi Git source bằng `ref=v1.0.0` và đúng subdirectory.
4. Chạy `terraform init`, `terraform validate` và `terraform plan` trong thư mục lab.
5. Thay đổi module, commit phiên bản mới và tạo tag `v1.1.0`.
6. Cập nhật source sang `ref=v1.1.0`, chạy init và so sánh plan.
7. Thay source bằng full commit SHA của tag `v1.1.0`, sau đó giải thích vì sao nội dung được ghim cụ thể.
8. Thử dùng branch `main` trong lab và mô tả cách kết quả có thể thay đổi khi branch nhận commit mới.
9. Mô tả cách dùng private SSH repository trong CI/CD mà không nhúng private key vào HCL.
10. Dùng `terraform destroy` trong thư mục lab để dọn resource thử nghiệm.

Trong báo cáo, lập bảng source URL, ref, commit SHA, cách xác thực, thời điểm init và kết quả plan của từng lần cập nhật.

## Tự kiểm tra

- Vì sao dùng `ref=main` có thể làm thay đổi module mà không sửa root module?
- Branch, tag và commit SHA khác nhau về identity như thế nào?
- Khi nào tag phát hành là lựa chọn phù hợp?
- Vì sao full commit SHA phù hợp với triển khai cần tái lập cao?
- Terraform có tự xác minh chữ ký tag hay không?
- Cú pháp Git source với thư mục con gồm những phần nào?
- Khi nào có thể dùng `depth=1` và giới hạn của nó là gì?
- Vì sao không nên nhúng token vào HTTPS source URL?
- `.terraform.lock.hcl` có cố định Git module ref không?
- Cần thực hiện những bước nào khi nâng cấp hoặc rollback module Git?
