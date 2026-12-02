# Định dạng mã với terraform fmt và kiểm tra bằng terraform validate

Terraform có hai lệnh cơ bản giúp giữ cấu hình HCL nhất quán và phát hiện lỗi trước khi lập kế hoạch triển khai: `terraform fmt` và `terraform validate`. `fmt` chuẩn hóa cách trình bày file Terraform; `validate` kiểm tra cấu hình có đúng cú pháp và nhất quán về mặt cấu trúc hay không.

Hai lệnh này thường xuất hiện ở đầu quy trình làm việc và trong CI. Chúng giúp nhóm phát hiện lỗi sớm, review diff dễ hơn và giữ các module Terraform có cùng quy ước. Tuy nhiên, kết quả `validate` thành công không có nghĩa là hạ tầng chắc chắn triển khai được: cần tiếp tục kiểm tra input, quyền truy cập, trạng thái thực tế và plan.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích và phạm vi của `terraform fmt` và `terraform validate`.
- Định dạng một file hoặc toàn bộ cây thư mục bằng `terraform fmt`.
- Dùng `-check`, `-diff` và `-recursive` để kiểm tra định dạng mà không sửa file.
- Khởi tạo cấu hình phục vụ validate bằng `terraform init -backend=false`.
- Đọc và xử lý lỗi cú pháp, tham chiếu, kiểu dữ liệu và cấu trúc module.
- Kiểm tra riêng từng root module và ví dụ độc lập trong repository.
- Tổ chức thứ tự fmt, init, validate và plan trong CI.
- Phân biệt kiểm tra tĩnh với kiểm tra cần provider API, credentials hoặc trạng thái hạ tầng.

## 2. Quy trình kiểm tra cấu hình

Một vòng kiểm tra cơ bản thường gồm:

1. Định dạng các file HCL để diff dễ đọc.
2. Khởi tạo provider và module cần thiết cho cấu hình hiện tại.
3. Chạy validate để phát hiện lỗi cấu trúc và tham chiếu.
4. Sửa lỗi, chạy lại các bước kiểm tra và review diff.
5. Khi cần kiểm tra giá trị input và thay đổi hạ tầng, tiếp tục bằng `terraform plan`.

```mermaid
flowchart TD
  A[Sửa file Terraform] --> B[terraform fmt]
  B --> C[Review diff định dạng]
  C --> D[terraform init -backend=false]
  D --> E[terraform validate]
  E --> F{Cấu hình hợp lệ?}
  F -- Chưa --> G[Sửa lỗi HCL hoặc tham chiếu]
  G --> B
  F -- Đạt --> H[Review và chạy terraform plan]
```

`fmt` và `validate` bổ sung cho nhau. Một file có thể được format đúng nhưng vẫn tham chiếu resource không tồn tại. Ngược lại, cấu hình có thể validate được nhưng cách trình bày không thống nhất.

## 3. Định dạng mã bằng `terraform fmt`

### 3.1. `terraform fmt` làm gì?

`terraform fmt` đọc các file cấu hình Terraform và ghi lại chúng theo quy tắc định dạng chuẩn của HCL/Terraform. Lệnh thường chuẩn hóa:

- Thụt lề trong block và object.
- Khoảng trắng quanh dấu `=`.
- Căn chỉnh các phép gán liền nhau trong một block.
- Cách trình bày list, map, argument và biểu thức nhiều dòng.
- Một số chi tiết trình bày khác theo phiên bản Terraform CLI.

Ví dụ trước khi format:

```hcl
resource "aws_instance" "app" {
ami=var.ami_id
instance_type="t3.small"
tags={Name="orders-api",Environment="dev"}
}
```

Sau khi chạy `terraform fmt`, cấu hình có thể được trình bày như sau:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"
  tags = {
    Name        = "orders-api"
    Environment = "dev"
  }
}
```

Việc format không thay đổi ý nghĩa biểu thức hoặc hành vi mong muốn của cấu hình. Mục tiêu là đưa cách trình bày về một chuẩn chung để người đọc tập trung vào nội dung thay đổi.

### 3.2. Định dạng thư mục hiện tại

Chạy lệnh trong thư mục root module:

```bash
terraform fmt
```

Lệnh định dạng các file Terraform trong thư mục hiện tại và ghi thay đổi vào file. Đây là thao tác có sửa file; sau khi chạy nên xem `git diff` để xác nhận chỉ có thay đổi định dạng dự kiến.

```bash
git diff -- "*.tf" "*.tf.json"
```

Không chạy lệnh từ một thư mục không rõ phạm vi. Nếu repository có nhiều module hoặc ví dụ, xác định trước các thư mục cần định dạng để tránh tạo diff ngoài ý muốn.

### 3.3. Định dạng đệ quy bằng `-recursive`

Khi repository chứa các module con hoặc ví dụ ở nhiều thư mục, dùng `-recursive` để Terraform tìm và định dạng file trong các thư mục con:

```bash
terraform fmt -recursive
```

Ví dụ repository:

```text
terraform-project/
  main.tf
  variables.tf
  outputs.tf
  modules/
    network/
      main.tf
      outputs.tf
    security/
      main.tf
  examples/
    minimal/
      main.tf
    complete/
      main.tf
```

Chạy `terraform fmt -recursive` từ `terraform-project/` sẽ định dạng các file Terraform trong cây thư mục đó. Đây là lựa chọn hữu ích khi muốn chuẩn hóa toàn bộ repository trước khi tạo pull request.

`-recursive` chỉ mở rộng phạm vi tìm file để định dạng. Nó không biến tất cả thư mục con thành một root module duy nhất; mỗi thư mục cấu hình vẫn có ranh giới module theo quy tắc Terraform.

### 3.4. Kiểm tra định dạng mà không sửa file: `-check`

Trong CI, thông thường cần phát hiện file chưa được format và yêu cầu tác giả sửa ở nhánh làm việc. Dùng `-check` để kiểm tra mà không ghi lại file:

```bash
terraform fmt -check
```

Với repository nhiều thư mục:

```bash
terraform fmt -check -recursive
```

Nếu file chưa đúng chuẩn, lệnh trả mã thoát khác 0 để CI đánh dấu bước kiểm tra thất bại. `-check` không tự sửa file. Tác giả có thể chạy `terraform fmt -recursive` ở máy phát triển, xem diff và commit phần định dạng.

### 3.5. Hiển thị khác biệt bằng `-diff`

Có thể kết hợp `-diff` với `-check` để hiển thị phần Terraform muốn thay đổi:

```bash
terraform fmt -check -diff -recursive
```

`-diff` hữu ích trong CI vì log có thể cho biết dòng nào chưa đúng chuẩn. Nó giúp người review xác định vấn đề mà không cần chạy lệnh ghi file trên runner.

### 3.6. Các tùy chọn thường dùng

| Tùy chọn | Công dụng | Có sửa file? |
|---|---|---|
| `terraform fmt` | Định dạng file trong thư mục hiện tại | Có |
| `-recursive` | Tìm file trong các thư mục con | Tùy lệnh kết hợp |
| `-check` | Kiểm tra file đã đúng định dạng chưa | Không |
| `-diff` | Hiển thị diff định dạng | Theo chế độ ghi của lệnh; kết hợp `-check` để chỉ kiểm tra |
| `-list=false` | Không in danh sách tên file đã thay đổi | Không quyết định việc ghi |

Có thể xem các tùy chọn được CLI hiện tại hỗ trợ bằng:

```bash
terraform fmt -help
```

### 3.7. Khi nào nên format?

Các thời điểm phù hợp gồm:

- Sau khi tạo hoặc sửa file `.tf`/`.tf.json`.
- Trước khi commit thay đổi.
- Trước khi mở pull request.
- Trong CI để bảo đảm mọi thay đổi tuân theo cùng quy ước.
- Khi nâng phiên bản Terraform CLI nếu quy tắc formatter mới tạo ra diff.

Formatter có thể thay đổi cách trình bày giữa các phiên bản Terraform. Nhóm nên thống nhất phiên bản CLI dùng trên máy phát triển và CI, ví dụ qua công cụ quản lý phiên bản hoặc image runner đã ghim phiên bản.

## 4. Kiểm tra cấu hình bằng `terraform validate`

### 4.1. `terraform validate` kiểm tra gì?

`terraform validate` kiểm tra cấu hình Terraform trong thư mục làm việc hiện tại có hợp lệ về cú pháp và cấu trúc hay không. Các kiểm tra thường bao gồm:

- Cú pháp HCL và cấu trúc block.
- Tên resource, data source, module và tham chiếu có được khai báo phù hợp.
- Thuộc tính hoặc argument có phù hợp với schema provider đã cài đặt.
- Biểu thức có thể được phân tích và kiểm tra kiểu trong phạm vi dữ liệu hiện có.
- Các lời gọi module và cấu hình provider có cấu trúc hợp lệ.

Ví dụ lỗi tham chiếu một local value không tồn tại:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = local.instance_szie
}
```

`local.instance_szie` bị viết sai tên so với local value dự kiến. Validate có thể phát hiện tham chiếu không hợp lệ trước khi cấu hình được dùng để tạo plan.

### 4.2. Khởi tạo trước khi validate

Thông thường cần chạy `terraform init` trước `terraform validate` để tải provider và module cần thiết. Trong môi trường kiểm tra cấu hình, có thể tắt khởi tạo backend bằng `-backend=false`:

```bash
terraform init -backend=false
terraform validate
```

`-backend=false` yêu cầu Terraform khởi tạo working directory mà không kết nối hoặc cấu hình backend từ xa. Lệnh vẫn có thể tải provider và module từ registry hoặc nguồn đã khai báo, vì vậy runner cần truy cập các nguồn đó.

Với cấu hình dùng provider lock file, hãy quản lý `.terraform.lock.hcl` trong repository theo chính sách của nhóm. File này ghi lại lựa chọn phiên bản provider và checksum đã được chọn để các lần khởi tạo nhất quán hơn. Không chỉnh sửa lock file thủ công.

### 4.3. Chạy validate

Trong thư mục root module đã khởi tạo:

```bash
terraform validate
```

Khi cấu hình hợp lệ, CLI trả thông báo thành công. Nếu có lỗi, thông báo thường chỉ ra file, dòng và vị trí liên quan. Hãy sửa lỗi gần nguồn phát sinh, sau đó chạy lại validate để xác nhận.

### 4.4. Đọc thông báo lỗi

Một lỗi validate thường có các phần:

- Loại lỗi hoặc thông điệp tổng quát.
- Đường dẫn file và số dòng/cột.
- Đoạn cấu hình liên quan.
- Giải thích vì sao biểu thức hoặc cấu trúc không hợp lệ.

Ví dụ minh họa lỗi cú pháp:

```text
Error: Missing required argument

  on main.tf line 12, in resource "aws_instance" "app":
  12: resource "aws_instance" "app" {

The argument "ami" is required, but no definition was found.
```

Khi gặp lỗi, kiểm tra block được nêu trước, sau đó kiểm tra biến, module hoặc provider schema liên quan. Không nên sửa bằng cách thêm giá trị tùy ý chỉ để validate vượt qua; giá trị phải phù hợp với yêu cầu của hạ tầng.

## 5. Những điều `terraform validate` không bảo đảm

Validate là kiểm tra cấu hình tĩnh trong ngữ cảnh đã khởi tạo. Nó không thay thế `terraform plan` hoặc kiểm tra tích hợp.

| Validate có thể kiểm tra | Validate không chứng minh được |
|---|---|
| Cú pháp và cấu trúc HCL | Resource có tạo thành công trên cloud hay không |
| Tham chiếu đến biến, local, resource và module | Người chạy có đủ quyền API hay không |
| Schema provider đã cài đặt | Tên tài nguyên hoặc ID từ xa có tồn tại hay không |
| Tính hợp lệ của nhiều biểu thức trong cấu hình | Quota, billing hoặc policy thực tế có cho phép triển khai hay không |
| Cấu trúc module trong cấu hình | Kết quả plan có an toàn hoặc không gây downtime hay không |

Ví dụ, `validate` có thể chấp nhận một cấu hình dùng `var.ami_id` hợp lệ về mặt biểu thức. Nó không bảo đảm AMI đó tồn tại trong region đã chọn hoặc tài khoản có quyền sử dụng AMI. Những điều này cần được kiểm tra khi chạy plan với provider và thông tin xác thực phù hợp.

Các giá trị input cụ thể và điều kiện validation phụ thuộc giá trị thường được đánh giá khi Terraform có giá trị thực tế, thường trong quá trình plan. Do đó, cấu hình có thể qua `terraform validate` nhưng vẫn thất bại khi plan vì thiếu biến, sai kiểu giá trị hoặc không thỏa variable validation.

## 6. Kiểm tra nhiều module và ví dụ

### 6.1. Phân biệt module source và root module

Terraform coi thư mục làm việc hiện tại là root module. Một thư mục con chỉ được xử lý như child module khi được gọi từ cấu hình thông qua khối `module` và `source`.

Khi chạy `terraform validate` trong root module, Terraform kiểm tra cấu hình và các module con được gọi trong cấu hình đó. Tuy nhiên, thư mục ví dụ độc lập thường là root module riêng; cần khởi tạo và validate riêng từng ví dụ.

### 6.2. Ví dụ lệnh cho từng root module

Giả sử repository có cấu trúc:

```text
terraform-module/
  main.tf
  variables.tf
  outputs.tf
  examples/
    minimal/
      main.tf
    complete/
      main.tf
  modules/
    network/
      main.tf
```

Có thể kiểm tra root module:

```bash
terraform init -backend=false
terraform validate
```

Sau đó kiểm tra ví dụ tối giản:

```bash
terraform -chdir=examples/minimal init -backend=false
terraform -chdir=examples/minimal validate
```

Và ví dụ đầy đủ:

```bash
terraform -chdir=examples/complete init -backend=false
terraform -chdir=examples/complete validate
```

`-chdir` yêu cầu Terraform chạy lệnh trong thư mục được chỉ định. Mỗi root module có thể có tập provider, module và lock file riêng; không giả định việc init ở root repository tự động khởi tạo mọi ví dụ độc lập.

### 6.3. Không nhầm `fmt -recursive` với validate đệ quy

`terraform fmt -recursive` có tùy chọn đệ quy để định dạng các file trong cây thư mục. `terraform validate` không có tùy chọn `-recursive` tương tự để tự động chạy qua mọi thư mục root module độc lập.

Với repository nhiều ví dụ, liệt kê rõ các thư mục cần kiểm tra trong CI hoặc dùng ma trận job. Điều này giúp biết root module nào đã được khởi tạo và validate thành công.

## 7. Tổ chức bước kiểm tra trong CI

### 7.1. Pipeline cơ bản

Một job CI cơ bản có thể chạy các lệnh theo thứ tự:

```bash
# 1. Kiểm tra định dạng toàn repository
terraform fmt -check -diff -recursive

# 2. Khởi tạo root module mà không cấu hình backend từ xa
terraform init -backend=false

# 3. Kiểm tra cấu hình
terraform validate
```

Bước fmt không cần provider hoặc credentials. Bước init có thể cần mạng để tải provider/module. Bước validate sử dụng các thành phần đã được init.

### 7.2. Ví dụ workflow GitHub Actions

Ví dụ sau minh họa một job kiểm tra root module. Trong dự án thực tế, nên ghim phiên bản action và Terraform CLI theo chính sách bảo mật, cập nhật dependency của nhóm:

```yaml
name: Terraform checks

on:
  pull_request:
  push:
    branches: [main]

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.9.8

      - name: Check formatting
        run: terraform fmt -check -diff -recursive

      - name: Initialize without backend
        run: terraform init -backend=false

      - name: Validate configuration
        run: terraform validate
```

Phiên bản trong ví dụ là giá trị minh họa; chọn phiên bản đã được dự án hỗ trợ và đồng bộ giữa máy phát triển, CI và môi trường triển khai. Khi thay phiên bản Terraform, review diff do formatter tạo ra và chạy lại các bước kiểm tra.

### 7.3. Kiểm tra nhiều ví dụ trong CI

Với repository module, có thể tạo các bước riêng cho từng ví dụ:

```yaml
- name: Validate minimal example
  working-directory: examples/minimal
  run: |
    terraform init -backend=false
    terraform validate

- name: Validate complete example
  working-directory: examples/complete
  run: |
    terraform init -backend=false
    terraform validate
```

Khi thêm ví dụ mới, thêm thư mục đó vào danh sách kiểm tra. Nếu có nhiều ví dụ, có thể dùng ma trận job để mỗi root module được khởi tạo và validate độc lập.

Không đưa credentials production vào job chỉ chạy fmt/validate. Nếu cần kiểm tra plan hoặc gọi API thật, tạo một job khác với quyền tối thiểu, môi trường sandbox và quy trình phê duyệt phù hợp.

## 8. Kết hợp fmt, validate và plan

Ba bước này kiểm tra các lớp khác nhau:

| Lệnh | Câu hỏi được trả lời |
|---|---|
| `terraform fmt -check` | File đã theo định dạng chuẩn chưa? |
| `terraform validate` | Cấu hình có hợp lệ về cú pháp và cấu trúc không? |
| `terraform plan` | Với input, provider, credentials và state hiện tại, Terraform dự định thay đổi gì? |

Quy trình đầy đủ hơn có thể là:

```bash
terraform fmt -check -diff -recursive
terraform init
terraform validate
terraform plan -out=review.tfplan
terraform show review.tfplan
```

Ở bước plan, backend và thông tin xác thực thường cần được cấu hình theo môi trường. Plan có thể truy vấn API, đọc state từ xa và phát hiện thay đổi thực tế. Vì vậy, không nên dùng plan như một bước thay thế cho validate trong mọi pull request nếu pipeline chưa có quyền hoặc môi trường phù hợp.

Với job chỉ kiểm tra chất lượng HCL, `init -backend=false` thường phù hợp hơn. Với job triển khai hoặc kiểm tra plan, dùng backend đúng và áp dụng quyền truy cập có kiểm soát.

## 9. Các lỗi thường gặp

| Lỗi | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Chạy `terraform validate` trước init | Provider hoặc module chưa được cài đặt | Chạy `terraform init -backend=false` trước |
| Nghĩ fmt kiểm tra logic | Formatter chỉ chuẩn hóa cách trình bày | Chạy thêm validate và plan phù hợp |
| Dùng `fmt -check` rồi mong file tự sửa | `-check` chỉ kiểm tra | Chạy `terraform fmt` để ghi định dạng |
| Chỉ format thư mục root | Bỏ sót file trong module hoặc examples | Dùng `-recursive` từ thư mục repository phù hợp |
| Nghĩ validate kiểm tra cloud API | Validate không xác minh quyền, quota hay resource từ xa | Chạy plan trong môi trường và credentials phù hợp |
| Chỉ validate root module nhưng bỏ examples | Ví dụ độc lập là root module riêng | Init và validate từng ví dụ |
| CI dùng phiên bản Terraform khác máy phát triển | Formatter hoặc schema có thể khác nhau | Ghim và đồng bộ phiên bản CLI |
| Init trong CI thay đổi lock file ngoài ý muốn | Runner chọn provider mới hoặc lock file không được kiểm soát | Review lock file, dùng quy trình dependency có chủ đích |
| Dùng credentials production cho validate | Bước kiểm tra tĩnh không cần quyền triển khai production | Tách job validate khỏi job plan/apply |

## 10. Quy trình xử lý lỗi đề xuất

Khi CI thất bại, xử lý theo thứ tự:

1. Xem bước nào thất bại: fmt, init hay validate.
2. Nếu fmt thất bại, chạy `terraform fmt -recursive` ở môi trường phát triển.
3. Xem diff để chắc chắn chỉ có thay đổi định dạng, sau đó commit.
4. Nếu init thất bại, kiểm tra `required_providers`, source module, lock file, mạng và registry.
5. Nếu validate thất bại, đọc file/dòng được chỉ ra và sửa lỗi HCL hoặc tham chiếu.
6. Chạy lại cùng phiên bản Terraform và cùng phạm vi root module.
7. Khi fmt/init/validate đã đạt, tiếp tục review plan nếu thay đổi cần kiểm tra tác động hạ tầng.

Không sửa lỗi bằng cách xóa kiểm tra CI hoặc bỏ qua validate. Nếu một provider hoặc module chưa hỗ trợ phiên bản CLI hiện tại, xác định phiên bản tương thích và cập nhật ràng buộc có kiểm soát.

## 11. Lộ trình thực hành

Có thể thực hành trên một repository Terraform sandbox:

| Bước | Thực hành | Kết quả cần xác nhận |
|---|---|---|
| 1. Tạo file chưa format | Cố ý bỏ thụt lề và khoảng trắng trong một block | Nhìn thấy diff từ `terraform fmt -check -diff` |
| 2. Format file | Chạy `terraform fmt` | File được chuẩn hóa và diff sạch |
| 3. Format đệ quy | Thêm một file chưa format trong `modules/` | `terraform fmt -recursive` xử lý cả thư mục con |
| 4. Kiểm tra cú pháp | Tạo một lỗi HCL có kiểm soát | `terraform validate` chỉ ra vị trí lỗi |
| 5. Kiểm tra tham chiếu | Tham chiếu một local hoặc output không tồn tại | Validate báo lỗi tham chiếu |
| 6. Khởi tạo không backend | Chạy `terraform init -backend=false` | Provider/module được chuẩn bị mà không khởi tạo remote backend |
| 7. Kiểm tra ví dụ | Chạy init và validate trong từng thư mục `examples/` | Mỗi root module độc lập được kiểm tra |
| 8. Tích hợp CI | Thêm fmt và validate vào pull request | Pull request thất bại khi có lỗi định dạng hoặc cấu hình |

## 12. Checklist trước khi merge

- [ ] Phiên bản Terraform CLI trong máy phát triển và CI đã thống nhất.
- [ ] `terraform fmt -check -diff -recursive` chạy thành công.
- [ ] Diff không chứa thay đổi định dạng ngoài phạm vi dự kiến.
- [ ] Root module đã được khởi tạo trước khi validate.
- [ ] `terraform validate` chạy thành công trong đúng thư mục.
- [ ] Các ví dụ độc lập và root module khác đã được kiểm tra riêng.
- [ ] Provider requirements và `.terraform.lock.hcl` được quản lý có chủ đích.
- [ ] CI không cần credentials production cho bước fmt/validate.
- [ ] Các lỗi validate đã được sửa tại nguồn, không bị bỏ qua.
- [ ] Nếu cần plan, đã dùng đúng backend, input và credentials của môi trường.

## 13. Câu hỏi tự đánh giá

1. `terraform fmt` chuẩn hóa những khía cạnh nào của file HCL?
2. Khác biệt giữa `terraform fmt -recursive` và `terraform fmt -check` là gì?
3. Khi nào nên kết hợp `-check` với `-diff`?
4. Vì sao cần chạy `terraform init -backend=false` trước `terraform validate`?
5. Validate kiểm tra được điều gì và không bảo đảm điều gì về hạ tầng thực tế?
6. Vì sao từng ví dụ độc lập trong `examples/` cần được init và validate riêng?
7. Tại sao CI nên dùng cùng phiên bản Terraform với môi trường phát triển?
8. Khi nào cần tiếp tục từ validate sang plan?

Người học sẵn sàng áp dụng quy trình CLI khi có thể format toàn bộ repository, đọc và sửa lỗi validate, giải thích được giới hạn của kiểm tra tĩnh và thiết lập CI để phát hiện lỗi trước khi thay đổi hạ tầng.
