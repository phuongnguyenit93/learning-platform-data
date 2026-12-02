# Định dạng, phân tích cú pháp và kiểm tra tính hợp lệ

Mã Infrastructure as Code (IaC) cũng cần được kiểm tra trước khi dùng để thay đổi hạ tầng. Một dấu ngoặc thiếu, tên thuộc tính sai hoặc kiểu dữ liệu không phù hợp có thể khiến pipeline dừng giữa chừng; một cấu hình khó đọc làm người review bỏ sót thay đổi quan trọng. Vì vậy, bước kiểm tra ban đầu nên bao gồm định dạng mã, phân tích cú pháp và xác thực cấu hình.

Ba hoạt động này có mục tiêu khác nhau. Định dạng giúp mã nhất quán và dễ đọc. Phân tích cú pháp xác định mã có tuân theo ngữ pháp của ngôn ngữ cấu hình hay không. Kiểm tra tính hợp lệ xác minh cấu hình có nhất quán về cấu trúc và phù hợp với schema mà công cụ cùng provider cung cấp hay không. Chúng phát hiện nhiều lỗi sớm, trước khi nhóm cần xem xét plan hoặc thực hiện thay đổi trên hạ tầng thật.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, các bước kiểm tra này là lớp nền cho quy trình kiểm thử IaC: cấu hình cần dễ rà soát, có thể xác thực lặp lại và tích hợp được vào CI/CD. Ví dụ sử dụng Terraform/HCL; OpenTofu và các công cụ IaC khác có lệnh tương tự nhưng cần kiểm tra cú pháp, tùy chọn và phiên bản thực tế.

## 1. Ba lớp kiểm tra ban đầu

| Hoạt động | Câu hỏi cần trả lời | Ví dụ lỗi được phát hiện |
|---|---|---|
| Định dạng (formatting) | Mã có tuân theo quy ước trình bày thống nhất không? | Thụt lề không nhất quán, khoảng trắng hoặc cách xuống dòng khác nhau |
| Phân tích cú pháp (syntax parsing) | Cấu trúc mã có đúng ngữ pháp của ngôn ngữ không? | Thiếu dấu `}`, sai dấu nháy, block không đóng hoặc biểu thức sai cú pháp |
| Kiểm tra tính hợp lệ (validation) | Cấu hình có nhất quán và phù hợp với schema công cụ/provider không? | Thiếu thuộc tính bắt buộc, dùng sai tên argument, sai kiểu thuộc tính hoặc tham chiếu không hợp lệ |

Các lớp này bổ trợ nhau. Formatter không chứng minh cấu hình đúng về nghiệp vụ; parser không xác nhận tài nguyên có thể tạo trên cloud; validate không thay thế việc kiểm tra plan và môi trường đích. Cần hiểu phạm vi của từng lệnh để không diễn giải kết quả PASS quá mức.

## 2. Định dạng mã với `terraform fmt`

Định dạng mã (formatting) chuẩn hóa cách trình bày mà không thay đổi ý nghĩa cấu hình. Với Terraform, `terraform fmt` định dạng các file cấu hình theo quy tắc chuẩn của HCL và Terraform.

Chạy trong thư mục module:

```shell
terraform fmt
```

Lệnh mặc định tìm các file cấu hình Terraform trong thư mục hiện tại và ghi lại file nếu cần định dạng. Có thể dùng các tùy chọn:

```shell
# Kiểm tra, không ghi thay đổi
terraform fmt -check

# Hiển thị khác biệt nếu file chưa đúng định dạng
terraform fmt -check -diff

# Kiểm tra đệ quy các thư mục con
terraform fmt -check -recursive
```

Trong CI, nên dùng `-check` để job chỉ báo lỗi khi file chưa được định dạng. Người phát triển có thể chạy `terraform fmt -recursive` ở máy cá nhân, xem diff và commit thay đổi định dạng cùng với thay đổi mã có chủ đích.

### Vì sao cần định dạng tự động?

- Giảm khác biệt không cần thiết trong pull request.
- Giúp reviewer tập trung vào thay đổi logic và thuộc tính tài nguyên.
- Hạn chế tranh luận về phong cách thụt lề hoặc căn chỉnh.
- Giúp các module do nhiều người viết có cách trình bày nhất quán.
- Có thể kiểm tra nhanh trong pipeline mà không cần truy cập cloud API.

Ví dụ trước khi định dạng:

```hcl
resource "example_server" "api" {
name="api"
instance_type="small"
tags={environment="development",managed_by="terraform"}
}
```

Sau khi chạy formatter, mã được trình bày theo cấu trúc dễ đọc hơn:

```hcl
resource "example_server" "api" {
  name          = "api"
  instance_type = "small"
  tags = {
    environment = "development"
    managed_by  = "terraform"
  }
}
```

Tên resource và thuộc tính trong ví dụ là minh họa, không phải schema của một provider cụ thể.

### Formatter không phải validator

`terraform fmt` tập trung vào định dạng HCL. Nó có thể báo lỗi nếu không phân tích được cấu trúc cần định dạng, nhưng chạy formatter thành công không có nghĩa cấu hình đã hợp lệ về schema hoặc có thể triển khai.

Ví dụ, một thuộc tính được viết đúng cú pháp nhưng không tồn tại trong resource schema vẫn có thể qua bước định dạng. Vì vậy, formatter cần đi cùng `terraform validate` và các bước kiểm tra phù hợp khác.

## 3. Phân tích cú pháp HCL

Phân tích cú pháp (syntax parsing) là quá trình đọc mã và kiểm tra xem các token, biểu thức, block và dấu phân cách có tạo thành cấu trúc hợp lệ theo ngữ pháp hay không.

Trong Terraform, HCL sử dụng các thành phần như:

- block, ví dụ `resource`, `variable`, `output`, `provider`, `module`;
- argument theo dạng `name = expression`;
- object và list;
- biểu thức điều kiện, phép toán và hàm;
- tham chiếu đến biến, local, resource và output;
- chuỗi nội suy và template.

Ví dụ cấu hình có lỗi cú pháp:

```hcl
resource "example_server" "api" {
  name = "api"
  tags = {
    environment = "development"
  # thiếu dấu đóng block
```

Parser có thể báo vị trí gần nơi cấu trúc không còn hợp lệ. Khi sửa, cần kiểm tra cả block bên ngoài lẫn block lồng nhau vì dấu ngoặc thiếu ở phía trên có thể khiến thông báo lỗi xuất hiện ở dòng phía sau.

### Những lỗi cú pháp thường gặp

| Lỗi | Ví dụ sai | Cách kiểm tra/sửa |
|---|---|---|
| Thiếu dấu ngoặc đóng | Block `{` không có `}` tương ứng | Kiểm tra cặp dấu ngoặc và phạm vi block |
| Sai dấu nháy | `name = "api` | Đóng chuỗi và escape ký tự đặc biệt đúng cách |
| Sai cấu trúc object/list | Dùng dấu phân cách không đúng | Kiểm tra dấu `[]`, `{}`, dấu phẩy và biểu thức |
| Viết sai biểu thức | Toán tử hoặc điều kiện không hoàn chỉnh | Kiểm tra toán tử, thứ tự biểu thức và kiểu dữ liệu |
| Đặt argument ngoài block | Thuộc tính resource nằm sai cấp | Đặt argument trong đúng block theo schema |
| Lỗi nội suy/template | Chuỗi template có ký hiệu không hợp lệ | Kiểm tra `${...}`, directive và dấu escape |

### Hỗ trợ từ editor và language server

Editor có hỗ trợ HCL hoặc Terraform language server có thể cung cấp tô màu cú pháp, gợi ý tên thuộc tính, điều hướng tham chiếu và hiển thị lỗi ngay khi gõ. Đây là công cụ phản hồi nhanh trong quá trình phát triển.

Tuy nhiên, kết quả trên editor có thể phụ thuộc phiên bản extension, language server, provider schema đã tải và cấu hình workspace. Pipeline vẫn cần chạy các lệnh kiểm tra chuẩn để có kết quả nhất quán và có thể truy vết.

## 4. Khởi tạo dependency trước khi validate

Terraform cần provider và module tương ứng để hiểu đầy đủ cấu hình. Trước khi chạy `terraform validate`, thư mục làm việc cần được khởi tạo bằng `terraform init`.

Trong CI chỉ cần kiểm tra cấu trúc cấu hình mà không cần truy cập backend state, có thể dùng:

```shell
terraform init -backend=false -lockfile=readonly
terraform validate
```

Ý nghĩa:

- `terraform init` chuẩn bị thư mục làm việc, tải hoặc xác định provider/module cần thiết và xử lý dependency.
- `-backend=false` bỏ qua khởi tạo backend cho bước kiểm tra tĩnh; lệnh này không đọc hoặc ghi state từ backend.
- `-lockfile=readonly` yêu cầu sử dụng dependency lock file hiện có và không tự cập nhật file khóa trong bước CI.
- `terraform validate` kiểm tra cú pháp và tính nhất quán của cấu hình đã khởi tạo.

Lệnh init vẫn có thể cần kết nối đến registry hoặc nguồn module/provider. Nếu dependency chưa có trong cache, runner phải có đường mạng và quyền truy cập phù hợp. `-backend=false` không đồng nghĩa mọi hoạt động mạng đều bị tắt.

### Quản lý phiên bản dependency

Kết quả validate có thể khác nhau nếu các máy dùng provider hoặc module khác phiên bản. Để giảm khác biệt:

- khai báo `required_version` cho Terraform khi module có yêu cầu phiên bản;
- khai báo source và version constraint cho provider;
- commit `.terraform.lock.hcl` cho root module khi dùng Terraform;
- trong CI, dùng `-lockfile=readonly` để phát hiện thay đổi dependency chưa được review;
- tránh dùng `terraform init -upgrade` trong job kiểm tra thông thường nếu mục tiêu là tái lập đúng dependency đã khóa;
- cập nhật provider/module trong thay đổi riêng, đọc ghi chú phát hành và kiểm tra tương thích.

Ví dụ:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    example = {
      source  = "vendor/example"
      version = "~> 4.2"
    }
  }
}
```

Constraint ở ví dụ là minh họa. Dự án cần chọn phiên bản tương thích với module, provider và môi trường triển khai thực tế.

## 5. Kiểm tra tính hợp lệ bằng `terraform validate`

`terraform validate` kiểm tra cấu hình Terraform về cú pháp và tính nhất quán nội bộ. Nó có thể phát hiện những vấn đề như:

- resource hoặc data source dùng argument không có trong schema;
- thiếu argument bắt buộc theo schema;
- kiểu dữ liệu không tương thích;
- tham chiếu đến tên resource, biến hoặc local không tồn tại;
- cấu trúc block hoặc biểu thức không hợp lệ;
- cấu hình provider/module không nhất quán với dependency đã khởi tạo.

Chạy:

```shell
terraform validate
```

Nếu cấu hình hợp lệ, Terraform trả về thông báo xác nhận thành công. Nếu có lỗi, kết quả chỉ ra file, dòng và nội dung chẩn đoán để người phát triển sửa.

### Validate không kiểm tra điều gì?

`terraform validate` không phải là một lần triển khai thử và không chứng minh hạ tầng có thể được tạo thành công. Nó không thay thế các kiểm tra phụ thuộc vào trạng thái và điều kiện thực tế của môi trường đích.

Thông thường, validate không xác nhận:

- thông tin xác thực hiện tại có quyền tạo tài nguyên trên account đích hay không;
- quota hoặc giới hạn dịch vụ còn đủ hay không;
- tên tài nguyên có đang bị sử dụng bởi một đối tượng khác không;
- data source sẽ trả về dữ liệu mong muốn ở thời điểm triển khai;
- giá trị biến thực tế theo môi trường có đáp ứng mọi validation hay không;
- thay đổi có an toàn về vận hành, chi phí hoặc bảo mật hay không.

Validate kiểm tra biểu thức validation và cấu trúc của cấu hình, nhưng không thay thế việc đánh giá giá trị đầu vào cụ thể của một lượt chạy. Để kiểm tra đầu vào thực tế và truy vấn provider, cần chạy plan trong đúng môi trường với quyền phù hợp.

## 6. Phân biệt validate, plan và apply

Các lệnh này có vai trò khác nhau trong workflow:

| Lệnh | Mục tiêu | Có thay đổi hạ tầng không? | Phụ thuộc môi trường đích? |
|---|---|---|---|
| `terraform fmt -check` | Kiểm tra định dạng | Không | Không |
| `terraform validate` | Kiểm tra cú pháp và tính nhất quán cấu hình | Không | Không cần truy cập hạ tầng đích; cần dependency đã khởi tạo |
| `terraform plan` | Tính toán thay đổi dự kiến dựa trên cấu hình, state và provider | Không áp dụng thay đổi dự kiến | Thường có, vì có thể đọc state và gọi API provider |
| `terraform apply` | Thực hiện thay đổi theo plan | Có | Có |

Một cấu hình có thể qua `fmt` và `validate` nhưng plan vẫn thất bại do quyền, quota, data source, state hoặc API. Plan có thể thành công nhưng apply vẫn thất bại do điều kiện nền tảng thay đổi giữa hai thời điểm.

Vì vậy, nên chạy các bước theo mức độ phụ thuộc tăng dần: kiểm tra mã trước, sau đó mới dùng state và môi trường đích để lập kế hoạch. Apply chỉ được thực hiện theo quy trình review và phê duyệt tương ứng.

## 7. Kiểm tra biến và giá trị đầu vào

Khai báo type và validation giúp mô tả hợp đồng của module. Tuy nhiên, cần phân biệt kiểm tra biểu thức với kiểm tra giá trị thật được truyền vào khi chạy.

Ví dụ:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment phải là development, staging hoặc production."
  }
}

variable "instance_count" {
  description = "Số máy chủ cần tạo"
  type        = number

  validation {
    condition     = var.instance_count >= 1 && floor(var.instance_count) == var.instance_count
    error_message = "instance_count phải là số nguyên dương."
  }
}
```

`terraform validate` có thể kiểm tra cấu trúc khai báo và biểu thức validation. Khi chạy plan với giá trị thực tế, Terraform đánh giá điều kiện validation đối với giá trị được cung cấp. Nếu biến chưa có giá trị hoặc giá trị phụ thuộc runtime, thời điểm đánh giá còn tùy cách biến và biểu thức được sử dụng.

Không nên đưa giá trị bí mật vào command line hoặc file log để tiện kiểm tra. Dùng secret manager hoặc biến nhạy cảm của CI/CD, giới hạn quyền và tránh in giá trị ra console.

## 8. Kiểm tra module và cấu trúc thư mục

Trong repository có nhiều module, cần chạy kiểm tra ở đúng phạm vi. Mỗi module có thể có provider requirement, module source và lock file khác nhau. Một lệnh chạy ở root repository không nhất thiết tự động xác thực mọi module con nếu chúng là các root configuration độc lập.

Ví dụ cấu trúc:

```text
infrastructure/
  environments/
    development/
    production/
  modules/
    network/
    compute/
    database/
```

`environments/development` và `environments/production` có thể là hai root module độc lập; các thư mục trong `modules/` là child module được gọi từ root. Cần xác định module nào được khởi tạo và kiểm tra độc lập, module nào chỉ được kiểm tra khi được gọi từ root.

Một cách kiểm tra là chạy init/validate trong từng root configuration. Với module dùng chung, có thể tạo một cấu hình kiểm tra nhỏ hoặc gọi module từ một root test fixture để xác thực schema và cách truyền biến.

Không nên giả định một lần `terraform validate` ở thư mục cha đã kiểm tra mọi thư mục con. Hãy thiết kế pipeline duyệt qua danh sách root module được quản lý và ghi nhận kết quả cho từng module.

## 9. Kết hợp formatter, validator và linter

Formatter và validator là các bước cơ bản. Một số nhóm bổ sung linter hoặc static analyzer để kiểm tra quy ước và lỗi tiềm ẩn.

| Công cụ | Vai trò thường gặp | Ví dụ kiểm tra |
|---|---|---|
| `terraform fmt` | Định dạng HCL | Quy tắc trình bày chuẩn |
| `terraform validate` | Kiểm tra cấu trúc và schema | Argument, type, reference và block hợp lệ |
| TFLint | Lint cấu hình Terraform theo rule và plugin | Quy ước, cấu hình đáng ngờ hoặc thuộc tính theo provider |
| Checkov hoặc công cụ policy/static analysis tương tự | Phân tích cấu hình theo rule bảo mật và tuân thủ | Mã hóa, public exposure, quyền quá rộng hoặc cấu hình rủi ro |
| Editor/language server | Phản hồi khi viết mã | Syntax diagnostics, completion và navigation |

Các công cụ lint và policy có rule set, phiên bản và mức độ bao phủ khác nhau. Kết quả cần được cấu hình theo nền tảng, mức độ rủi ro và tiêu chuẩn của tổ chức. Không nên bật một tập rule lớn mà không hiểu cảnh báo, vì false positive có thể làm nhóm bỏ qua kết quả quan trọng.

Lint và policy không thay thế validate. Chúng kiểm tra những khía cạnh bổ sung như quy ước, cấu hình nguy hiểm hoặc yêu cầu bảo mật.

## 10. Tích hợp vào CI/CD

Các bước format, init và validate thường phù hợp để chạy tự động mỗi khi mở hoặc cập nhật pull request. Chúng phản hồi nhanh và không cần quyền apply lên hạ tầng production.

Ví dụ pipeline tổng quát:

```yaml
jobs:
  validate-iac:
    steps:
      - checkout: source
      - setup: pinned_terraform_version
      - run: terraform fmt -check -recursive
      - run: terraform init -backend=false -lockfile=readonly
      - run: terraform validate
```

Đây là pseudocode độc lập với nhà cung cấp CI/CD. Cấu hình thật cần dùng cú pháp job/step tương ứng và chạy trong thư mục root module chính xác.

### Nguyên tắc thiết kế job kiểm tra

- Dùng phiên bản CLI đã xác định và ghi nhận trong repository hoặc image runner.
- Kiểm tra lock file để dependency không tự thay đổi trong CI.
- Chạy formatter ở chế độ check để không âm thầm sửa file trong job.
- Khởi tạo dependency nhưng bỏ qua backend nếu bước này chỉ cần validate cấu hình.
- Không cấp credential production cho job format/validate.
- Lưu log và diagnostics đủ để người phát triển sửa lỗi.
- Chạy kiểm tra cho mọi root module bị ảnh hưởng bởi thay đổi.
- Đặt timeout và cache dependency có kiểm soát để job ổn định.

### Đọc kết quả validate dạng máy

Terraform hỗ trợ `terraform validate -json` để xuất diagnostics ở định dạng JSON. Pipeline có thể phân tích trạng thái hợp lệ, số lượng lỗi/cảnh báo và nội dung chẩn đoán để hiển thị annotation hoặc tổng hợp kết quả.

```shell
terraform validate -json
```

Khi dùng output JSON, pipeline cần xử lý cả exit code và nội dung diagnostics. Không nên chỉ tìm một chuỗi `Success` trong output văn bản, vì thông báo có thể thay đổi và không phản ánh đầy đủ lỗi.

## 11. Quy trình xử lý lỗi kiểm tra

Khi một bước thất bại, hãy xử lý theo đúng lớp thay vì sửa ngẫu nhiên nhiều phần cùng lúc.

1. **Formatter thất bại:** chạy formatter cục bộ, xem diff, kiểm tra thay đổi chỉ liên quan trình bày rồi commit.
2. **Parser báo lỗi:** kiểm tra vị trí lỗi và cấu trúc block lân cận; xác nhận dấu ngoặc, dấu nháy và biểu thức.
3. **Init thất bại:** kiểm tra nguồn provider/module, mạng, quyền registry, constraint phiên bản và lock file.
4. **Validate thất bại:** đọc diagnostic, xác định resource/module và thuộc tính sai, so sánh với schema provider đúng phiên bản.
5. **Plan thất bại sau validate:** kiểm tra backend, state, biến môi trường, quyền API, quota, data source và trạng thái tài nguyên thực tế.

Không nên giải quyết lỗi bằng cách xóa lock file hoặc nâng tất cả dependency lên phiên bản mới nhất một cách tự động. Điều đó có thể làm thay đổi môi trường kiểm tra và che khuất nguyên nhân gốc.

## 12. Những lỗi thường gặp

| Lỗi | Vì sao xảy ra | Cách cải thiện |
|---|---|---|
| Chỉ chạy `terraform fmt` rồi xem cấu hình đã đúng | Formatter không xác nhận schema hoặc khả năng triển khai | Chạy thêm init và validate |
| Chạy validate trước init | Provider/module cần thiết chưa được tải hoặc chuẩn bị | Khởi tạo thư mục làm việc trước |
| Không commit `.terraform.lock.hcl` | Mỗi máy có thể chọn dependency khác nhau trong constraint | Commit lock file và kiểm tra ở CI |
| Dùng `init -upgrade` trong mọi pipeline | Dependency có thể đổi ngoài ý muốn | Chỉ upgrade trong thay đổi dependency được review |
| Coi validate là kiểm tra giá trị production | Validate không xác nhận toàn bộ đầu vào và trạng thái môi trường thật | Chạy plan với đúng biến, state và quyền phù hợp |
| Chỉ kiểm tra thư mục root | Bỏ sót root module hoặc module độc lập khác | Duyệt danh sách root module bị ảnh hưởng |
| Cấp quyền cloud rộng cho job validate | Tăng rủi ro nếu job hoặc dependency bị khai thác | Dùng init `-backend=false` và không cấp quyền apply không cần thiết |
| Bỏ qua warning của linter theo thói quen | Cảnh báo quan trọng có thể bị bỏ sót | Phân loại rule, đặt ngưỡng và xử lý ngoại lệ có lý do |

## 13. Quy trình thực hành đề xuất

Với một thay đổi IaC, có thể áp dụng trình tự kiểm tra cơ bản sau:

1. Xác định các root module bị ảnh hưởng bởi thay đổi.
2. Kiểm tra phiên bản CLI và dependency lock file.
3. Chạy `terraform fmt -check -recursive`.
4. Chạy `terraform init -backend=false -lockfile=readonly` trong từng root module phù hợp.
5. Chạy `terraform validate` và thu diagnostics.
6. Chạy linter/static analysis theo rule set của nhóm.
7. Sửa lỗi, chạy lại các bước kiểm tra và cập nhật pull request.
8. Sau khi kiểm tra tĩnh đạt, chuyển sang plan với đúng backend, biến và môi trường theo quy trình review riêng.

Các bước format, init và validate có thể chạy tự động trên pull request. Quyền truy cập state và API cloud chỉ nên được cấp ở những job thật sự cần chúng.

## 14. Tự kiểm tra

Với một pull request thay đổi module mạng, hãy trả lời:

- `terraform fmt -check` đang xác nhận điều gì và không xác nhận điều gì?
- Parser phát hiện được lỗi nào trước khi công cụ cần đọc provider schema?
- Vì sao cần `terraform init` trước `terraform validate`?
- `-backend=false` và `-lockfile=readonly` giúp kiểm soát điều gì trong CI?
- Validate có chứng minh account production đủ quota và credential có quyền tạo subnet không?
- Khi nào cần chạy plan với biến môi trường thực tế?
- Làm thế nào bảo đảm mọi root module bị ảnh hưởng đều được kiểm tra?
- Vì sao job format/validate không nên có quyền apply production?

Khi phân biệt rõ định dạng, cú pháp và tính hợp lệ, nhóm có thể phát hiện lỗi cấu hình sớm, giữ mã IaC nhất quán và cung cấp kết quả kiểm tra đáng tin cậy cho các bước plan, review và triển khai tiếp theo.
