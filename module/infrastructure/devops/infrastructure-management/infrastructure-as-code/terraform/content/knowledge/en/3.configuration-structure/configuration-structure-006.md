# Tổ chức thư mục examples, modules, tests và tài liệu sử dụng

Một dự án Terraform dễ bảo trì cần cho người đọc biết cấu hình chính nằm ở đâu, cách dùng lại logic, cách chạy ví dụ, cách kiểm tra thay đổi và nơi tìm hướng dẫn. Cấu trúc thư mục rõ ràng giúp người vận hành review plan đúng phạm vi, giúp nhóm dùng module nhất quán và giúp CI kiểm tra được các phần quan trọng trước khi triển khai.

Trong module Terraform, các thư mục `examples/`, `modules/`, `tests/` và `docs/` thường đảm nhiệm những vai trò khác nhau. Terraform không tự động ghép mọi thư mục con thành một cấu hình. Mỗi thư mục chứa file `.tf` có thể là một module riêng; muốn sử dụng module ở thư mục khác, cấu hình phải gọi nó bằng một khối `module` với `source` phù hợp.

## 1. Mục tiêu và nguyên tắc tổ chức

Bài học này tập trung vào cách tổ chức một module Terraform có thể tái sử dụng. Sau khi hoàn thành, người học có thể:

- Phân biệt root module, child module, ví dụ độc lập và bộ kiểm thử.
- Chọn vị trí hợp lý cho file cấu hình, biến, output, ví dụ, kiểm thử và tài liệu.
- Tạo một ví dụ tối giản để người dùng thử module mà không cần sao chép cấu hình nội bộ.
- Tổ chức child module khi có ranh giới chức năng và nhu cầu tái sử dụng rõ ràng.
- Viết kiểm thử phù hợp với module và đưa các bước kiểm tra vào CI.
- Duy trì tài liệu sử dụng, yêu cầu phiên bản và hướng dẫn nâng cấp đồng bộ với code.

Một số nguyên tắc nên được áp dụng xuyên suốt:

1. **Mỗi thư mục cấu hình có một mục đích rõ ràng.** Thư mục root của module chứa cấu hình của chính module; ví dụ và môi trường triển khai có root module riêng.
2. **Giữ cấu trúc vừa đủ.** Bắt đầu với một root module và chỉ tách child module khi có lý do về tái sử dụng, ranh giới trách nhiệm hoặc khả năng kiểm thử.
3. **Khai báo giao diện công khai.** Input variable và output là hợp đồng giữa module với người gọi; tên, kiểu, validation và mô tả phải rõ ràng.
4. **Để cấu hình môi trường ở root module của môi trường.** Provider configuration và backend thuộc cấu hình triển khai gọi module; module tái sử dụng nên nhận provider từ bên gọi.
5. **Đưa cách sử dụng và cách kiểm tra vào tài liệu.** Người dùng phải biết chạy ví dụ, test và quy trình review trước khi apply.

## 2. Hiểu đúng về module và thư mục

### 2.1. Root module và child module

Terraform coi thư mục làm việc hiện tại là root module. Tất cả file `.tf` và `.tf.json` trực tiếp trong thư mục đó được đọc như một cấu hình. Tên file như `main.tf`, `variables.tf` hay `outputs.tf` là quy ước giúp con người tìm nội dung; Terraform không gán ý nghĩa đặc biệt cho các tên này và không dùng thứ tự tên file để quyết định thứ tự tạo tài nguyên.

Một thư mục con không tự động thuộc cấu hình của thư mục cha. Khi một thư mục có các file Terraform và được gọi bằng `module` với `source`, thư mục đó trở thành child module trong lần chạy của root module gọi nó.

```hcl
module "network" {
  source   = "./modules/network"
  name     = var.name
  vpc_cidr = var.vpc_cidr
}
```

Trong ví dụ, `./modules/network` là một module độc lập. Terraform đọc các file `.tf` bên trong thư mục đó khi xử lý lời gọi `module.network`. Nếu chỉ tạo thư mục `modules/network` mà không có lời gọi tương ứng, các resource ở đó không tự xuất hiện trong root module.

### 2.2. Module tái sử dụng và cấu hình triển khai

Module tái sử dụng mô tả một nhóm tài nguyên với giao diện đầu vào và đầu ra ổn định. Cấu hình triển khai (còn gọi là root configuration hoặc live configuration) quyết định gọi module nào, ở phiên bản nào, với giá trị biến nào, dùng provider nào và lưu state ở backend nào.

Phân biệt hai loại này giúp tránh đặt thông tin của một môi trường cụ thể vào module dùng chung. Ví dụ, module mạng có thể nhận `vpc_cidr` và `environment` qua input variables. Cấu hình `environments/dev` chọn CIDR của môi trường phát triển, provider region và backend key dành riêng cho state của môi trường đó.

Provider configuration thường được khai báo ở root module triển khai. Module con cần khai báo `required_providers` để nêu provider và ràng buộc phiên bản mà nó sử dụng, nhưng thông thường nhận cấu hình provider được truyền từ root module. Không đặt backend block trong child module; backend được cấu hình ở root module của lần chạy Terraform.

## 3. Cấu trúc thư mục tham khảo

Với một module hạ tầng có thể tái sử dụng, có thể bắt đầu từ cấu trúc sau:

```text
terraform-network-module/
  main.tf
  variables.tf
  outputs.tf
  versions.tf
  locals.tf
  README.md
  CHANGELOG.md
  LICENSE
  .gitignore
  examples/
    minimal/
      main.tf
      outputs.tf
    complete/
      main.tf
      variables.tf
      outputs.tf
  modules/
    subnet/
      main.tf
      variables.tf
      outputs.tf
      versions.tf
  tests/
    network.tftest.hcl
  docs/
    architecture.md
    operations.md
  .github/
    workflows/
      validate.yml
```

Đây là cấu trúc tham khảo, không phải danh sách bắt buộc. Một module nhỏ có thể chỉ cần `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf` và `README.md`. Chỉ thêm `modules/`, `examples/`, `tests/` hoặc `docs/` khi chúng thực sự có nội dung cần quản lý.

| Thành phần | Vai trò | Ai thường dùng? |
|---|---|---|
| File `.tf` ở root | Khai báo resource, biến, local value, output và yêu cầu provider của module | Người phát triển module và người gọi module |
| `examples/` | Các root configuration nhỏ, chạy được để minh họa cách gọi module | Người dùng module và người review |
| `modules/` | Các child module được root module hoặc module khác gọi rõ ràng | Người phát triển module |
| `tests/` | Các kịch bản kiểm tra hành vi và điều kiện của module | Người phát triển và CI |
| `docs/` | Tài liệu kiến trúc, vận hành, quyết định thiết kế và xử lý sự cố | Người phát triển và người vận hành |
| `README.md` | Trang hướng dẫn chính, điểm bắt đầu cho người dùng | Mọi người dùng module |
| `CHANGELOG.md` | Lịch sử thay đổi có ảnh hưởng đến người dùng | Người duy trì và người nâng cấp |
| `.github/workflows/` | Quy trình tự động kiểm tra khi có pull request hoặc thay đổi nhánh | CI và người review |

## 4. Tổ chức các file ở root module

Các file ở root module nên được chia theo trách nhiệm để người đọc dễ tìm thông tin. Terraform vẫn tải tất cả file `.tf` cùng thư mục như một cấu hình thống nhất.

| File thường dùng | Nội dung nên đặt |
|---|---|
| `main.tf` | Resource chính và các lời gọi child module |
| `variables.tf` | Input variable, kiểu dữ liệu, mô tả, giá trị mặc định và validation |
| `outputs.tf` | Các giá trị module công bố cho bên gọi |
| `versions.tf` | `required_version` và `required_providers` |
| `providers.tf` | Provider configuration nếu đây là root module triển khai; module tái sử dụng thường không cần file này |
| `locals.tf` | Local value dùng để đặt tên, chuẩn hóa hoặc tính toán giá trị nội bộ |
| `data.tf` | Data source nếu nhóm muốn tách riêng phần truy vấn dữ liệu |

Không cần tạo tất cả file trên ngay từ đầu. Khi module còn nhỏ, có thể để ít file hơn. Khi một file trở nên quá dài, hãy tách theo trách nhiệm hoặc nhóm tài nguyên, đồng thời giữ các biến và output ở vị trí dễ tìm.

### 4.1. Khai báo phiên bản và provider

`versions.tf` của module nên khai báo phiên bản Terraform tối thiểu và provider cần thiết. Ràng buộc phiên bản phải phản ánh tính năng mà code thực sự sử dụng và khoảng tương thích đã được kiểm thử.

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}
```

Các con số trên chỉ minh họa cách khai báo; dự án cần chọn khoảng phiên bản phù hợp với provider và ma trận kiểm thử của mình. Module nên tránh ràng buộc quá chặt nếu không cần thiết, nhưng cũng không nên tuyên bố hỗ trợ một phiên bản chưa được kiểm tra.

File lock provider thường được quản lý tại root module của cấu hình chạy Terraform để cố định phiên bản provider đã chọn. Trong repository module, mỗi ví dụ hoặc cấu hình kiểm thử có thể là một root module riêng và có nhu cầu lock riêng. Người gọi module vẫn quản lý lựa chọn provider của cấu hình triển khai theo lock file của họ.

### 4.2. Input variable và output

Input variable xác định module cần nhận gì. Nên khai báo kiểu, mô tả và validation cho dữ liệu có ràng buộc. Output chỉ nên công bố thông tin người gọi thực sự cần, chẳng hạn ID mạng, ARN hoặc subnet IDs.

```hcl
variable "name" {
  type        = string
  description = "Tên định danh cho mạng được tạo"

  validation {
    condition     = length(trimspace(var.name)) > 0
    error_message = "name phải là chuỗi không rỗng."
  }
}

variable "vpc_cidr" {
  type        = string
  description = "Dải CIDR IPv4 của mạng"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr phải là một dải IPv4 CIDR hợp lệ."
  }
}

output "network_id" {
  description = "ID của mạng được tạo"
  value       = aws_vpc.this.id
}
```

Ví dụ giả định resource `aws_vpc.this` được khai báo trong module. Nếu output chứa dữ liệu nhạy cảm, cần cân nhắc `sensitive = true`; việc đánh dấu này chỉ ảnh hưởng cách hiển thị ở một số ngữ cảnh, không loại bỏ dữ liệu khỏi state.

## 5. Tổ chức `examples/`

### 5.1. Mỗi ví dụ là một root module độc lập

Thư mục `examples/` nên chứa những cấu hình nhỏ cho thấy người dùng gọi module ra sao. Mỗi ví dụ có thể có provider configuration, biến đầu vào và output riêng vì nó là một root module độc lập. Người dùng có thể chuyển vào thư mục ví dụ rồi chạy `terraform init`, `terraform validate` và `terraform plan` theo hướng dẫn.

Ví dụ tối giản nên chứng minh đường đi ngắn nhất từ input đến output. Ví dụ đầy đủ có thể thể hiện các tùy chọn thường gặp như nhiều subnet, tags, logging hoặc kết hợp module với data source.

```text
examples/
  minimal/
    main.tf
    outputs.tf
  complete/
    main.tf
    variables.tf
    outputs.tf
```

### 5.2. Ví dụ gọi module từ repository

Khi phát triển module trong cùng repository, ví dụ có thể tham chiếu root module bằng đường dẫn tương đối. Từ `examples/minimal/`, đường dẫn `../..` trỏ về thư mục module ở root repository.

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

module "network" {
  source   = "../.."
  name     = "demo-network"
  vpc_cidr = "10.40.0.0/16"
}

output "network_id" {
  value = module.network.network_id
}
```

Ví dụ này giả định module ở root repository có input `name`, `vpc_cidr` và output `network_id`. Provider configuration và thông tin xác thực thuộc môi trường chạy ví dụ. Không ghi access key hoặc token vào file; dùng profile, biến môi trường hay danh tính ngắn hạn theo nền tảng.

Khi module đã phát hành, có thể bổ sung ví dụ sử dụng source từ Terraform Registry hoặc Git với phiên bản/revision được ghim. Trong lúc phát triển, đường dẫn cục bộ giúp kiểm tra thay đổi chưa phát hành. Không nên để ví dụ phụ thuộc vào file cục bộ hoặc bí mật chỉ tồn tại trên máy của tác giả.

### 5.3. Tiêu chí của một ví dụ tốt

- Có mục tiêu cụ thể và tên thư mục mô tả đúng tình huống.
- Chạy độc lập từ thư mục của ví dụ, có đủ khai báo provider và biến cần thiết.
- Dùng giá trị minh họa an toàn, không chứa thông tin xác thực hoặc dữ liệu production.
- Cho thấy input quan trọng và output có ích của module.
- Có hướng dẫn `init`, `validate`, `plan` và cách dọn tài nguyên sau khi thử nghiệm.
- Được kiểm tra định kỳ để tránh ví dụ lỗi khi module hoặc provider thay đổi.

Không biến `examples/` thành nơi lưu các bản sao đầy đủ của module. Ví dụ chỉ nên thể hiện cách gọi module; logic hạ tầng dùng chung vẫn thuộc module chính hoặc child module được gọi rõ ràng.

## 6. Tổ chức `modules/`

### 6.1. Khi nào nên tách child module?

Child module hữu ích khi một nhóm tài nguyên có ranh giới chức năng rõ ràng, cần tái sử dụng trong nhiều phần của cấu hình hoặc có giao diện riêng đủ ổn định. Ví dụ, một module nền tảng có thể gọi `modules/subnet` để tạo subnet theo cùng quy tắc đặt tên và tags.

Không nên tạo module con chỉ để chuyển một resource sang thư mục khác. Mỗi module mới tạo thêm giao diện, biến, output, ràng buộc provider và chi phí bảo trì. Nếu nhóm tài nguyên chỉ được dùng một lần và không cần ranh giới riêng, giữ chúng trong root module có thể dễ đọc hơn.

### 6.2. Cấu trúc và lời gọi child module

```text
modules/
  subnet/
    main.tf
    variables.tf
    outputs.tf
    versions.tf
```

Root module gọi child module bằng source tương đối:

```hcl
module "private_subnet" {
  source      = "./modules/subnet"
  name        = "private-a"
  cidr_block  = var.private_subnet_cidr
  vpc_id      = aws_vpc.this.id
  environment = var.environment
}
```

Child module khai báo input cần thiết và output có ý nghĩa. Không nên để child module đọc ngầm biến môi trường hoặc phụ thuộc vào tên profile trên máy người chạy; dữ liệu cần thiết nên được truyền qua input hoặc provider.

### 6.3. Provider trong module con

Module tái sử dụng thường không khai báo provider configuration riêng. Nó khai báo `required_providers` và sử dụng provider được kế thừa từ root module. Khi cần provider alias, root module truyền provider rõ ràng qua thuộc tính `providers` trong lời gọi module và child module khai báo alias cần thiết theo quy ước Terraform.

```hcl
module "network_secondary_region" {
  source = "./modules/network"

  providers = {
    aws = aws.secondary
  }

  name     = "secondary-network"
  vpc_cidr = var.secondary_vpc_cidr
}
```

Cách truyền provider này làm rõ module đang dùng cấu hình nào và cho phép root module kiểm soát tài khoản, region, assume role hoặc endpoint. Backend vẫn thuộc root module của lần chạy; child module không nên tự quản lý state riêng bằng backend block.

## 7. Tổ chức `tests/`

### 7.1. Kiểm thử những điều gì?

Kiểm thử module cần xác nhận hợp đồng và hành vi mà người dùng dựa vào, chẳng hạn:

- Input hợp lệ được chấp nhận và input không hợp lệ bị từ chối bằng thông báo dễ hiểu.
- Giá trị mặc định, local value và output có kết quả như mong đợi.
- Resource được cấu hình với thuộc tính bảo mật, tags và quan hệ phụ thuộc cần thiết.
- Các nhánh cấu hình tùy chọn hoạt động đúng khi bật và tắt.
- Thay đổi giao diện không âm thầm phá vỡ ví dụ hoặc module đang gọi.

Kiểm tra định dạng và `terraform validate` phát hiện lỗi cấu trúc cơ bản; chúng không thay thế kiểm thử hành vi. Review `terraform plan` giúp đánh giá thay đổi hạ tầng, còn kiểm thử tự động giúp phát hiện hồi quy lặp lại được.

### 7.2. Terraform native tests

Từ Terraform 1.6, có thể dùng `terraform test` với các file có đuôi `.tftest.hcl` hoặc `.tftest.json`. Đặt các file này trong `tests/` giúp tách kịch bản kiểm thử khỏi cấu hình module. Một file test có các khối `run`, mỗi khối chạy một kịch bản bằng lệnh plan hoặc apply và có thể chứa các assertion.

Ví dụ khái niệm sau kiểm tra validation của biến `vpc_cidr`; địa chỉ biến và điều kiện lỗi phải khớp với module thực tế:

```hcl
run "rejects_invalid_cidr" {
  command = plan

  variables {
    vpc_cidr = "not-a-cidr"
  }

  expect_failures = [
    var.vpc_cidr,
  ]
}
```

Với module phụ thuộc provider bên ngoài, có thể dùng mock provider nếu phiên bản Terraform hỗ trợ và kiểm thử phù hợp với cách module được thiết kế. Khi test cần gọi API thật hoặc tạo resource, hãy dùng tài khoản sandbox, giới hạn quyền, kiểm soát chi phí và xác định cách dọn tài nguyên. Các test dùng `command = apply` có thể tạo hạ tầng thực và cần được xử lý như một lần triển khai.

### 7.3. Phân biệt kiểm thử module và kiểm thử tích hợp

Kiểm thử module tập trung vào hành vi của module trong phạm vi đã định. Kiểm thử tích hợp xác minh nhiều module hoặc dịch vụ hoạt động cùng nhau trong một cấu hình hoàn chỉnh. Kiểm thử tích hợp thường tốn thời gian và có thể cần môi trường đám mây; nên chạy ở pipeline hoặc lịch riêng phù hợp với chi phí và rủi ro.

Không để test phụ thuộc vào state production hoặc tự động xóa tài nguyên không thuộc môi trường test. Mỗi test cần có phạm vi tài nguyên, danh tính và quy tắc cleanup xác định.

## 8. Viết tài liệu sử dụng

### 8.1. README là điểm bắt đầu

`README.md` nên giúp một người chưa biết repository hiểu module làm gì và cách sử dụng nó. Tài liệu nên ngắn gọn ở phần mở đầu, sau đó cung cấp đủ chi tiết để tích hợp module an toàn.

Một README hữu ích thường có các mục:

1. **Mục đích và phạm vi:** module tạo hoặc quản lý những thành phần nào; những gì nằm ngoài phạm vi.
2. **Kiến trúc tổng quan:** sơ đồ hoặc mô tả resource chính và quan hệ giữa chúng.
3. **Yêu cầu:** phiên bản Terraform, provider, quyền cần có và điều kiện nền tảng.
4. **Cách sử dụng nhanh:** ví dụ gọi module tối thiểu và lệnh khởi tạo/kiểm tra.
5. **Inputs:** tên biến, kiểu, mặc định, bắt buộc hay không, mô tả và validation.
6. **Outputs:** tên output, kiểu hoặc ý nghĩa, trường hợp sử dụng.
7. **Examples:** liên kết đến ví dụ tối giản và ví dụ đầy đủ.
8. **Testing:** cách chạy `terraform fmt`, `validate`, `test` và kiểm thử tích hợp nếu có.
9. **Vận hành và bảo mật:** yêu cầu IAM, xử lý state, backup, logging và lưu ý dữ liệu.
10. **Nâng cấp và tương thích:** thay đổi có thể gây phá vỡ tương thích, cách chuyển đổi và phiên bản hỗ trợ.

README không nên chứa token, mật khẩu, state, file plan hay ID tài nguyên nhạy cảm của môi trường thật. Giá trị ví dụ phải là dữ liệu giả lập hoặc dữ liệu công khai có chủ đích.

### 8.2. Dùng `docs/` cho tài liệu chuyên sâu

Khi README quá dài hoặc nội dung phục vụ một nhóm người đọc riêng, tách tài liệu vào `docs/`. Ví dụ:

- `architecture.md`: sơ đồ thành phần, luồng dữ liệu và ranh giới module.
- `operations.md`: quy trình plan/apply, phê duyệt, rollback hoặc khôi phục.
- `troubleshooting.md`: lỗi thường gặp và cách điều tra.
- `decisions/`: các quyết định thiết kế quan trọng cùng lý do và hệ quả.

README vẫn phải dẫn tới các tài liệu này. Không tạo tài liệu trùng lặp khiến một hướng dẫn được cập nhật còn hướng dẫn khác bị lỗi thời.

### 8.3. CHANGELOG và hướng dẫn nâng cấp

`CHANGELOG.md` ghi nhận thay đổi theo phiên bản, đặc biệt là đổi tên input/output, thay đổi giá trị mặc định, thay đổi resource address, yêu cầu provider hoặc hành vi có thể làm plan thay đổi lớn. Với thay đổi phá vỡ tương thích, cần ghi rõ phiên bản bị ảnh hưởng, bước chuyển đổi và ví dụ cấu hình trước/sau.

Khi đổi địa chỉ resource do tái cấu trúc module, đánh giá xem người dùng có cần `moved` block hoặc quy trình di chuyển state hay không. Tài liệu nâng cấp cần được kiểm tra cùng ví dụ để người dùng không phải tự đoán tác động.

## 9. Tổ chức cấu hình theo môi trường

Repository module dùng chung và repository cấu hình triển khai có thể được tổ chức khác nhau. Khi một nhóm quản lý nhiều môi trường, một cấu trúc thường gặp là:

```text
infrastructure-live/
  environments/
    dev/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars.example
    staging/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars.example
    prod/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars.example
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
```

Mỗi thư mục môi trường là một root module có state và backend key riêng. Các root module có thể gọi module dùng chung qua source cục bộ, Git revision hoặc Terraform Registry. Tách môi trường bằng tài khoản, quyền và backend riêng giúp giới hạn phạm vi tác động khi có lỗi. Không đưa bí mật vào `terraform.tfvars.example`; file thực chứa bí mật cần được quản lý ngoài Git.

Workspaces có thể phù hợp khi cần nhiều instance của cùng một cấu hình và cùng mô hình quyền/backend. Tuy nhiên, workspace không tự tạo ranh giới bảo mật giữa development và production. Nếu hai môi trường có quyền, vòng đời hoặc mức độ rủi ro khác nhau, nên cân nhắc root configuration và state tách biệt.

## 10. Kiểm tra cấu trúc trong CI

CI nên kiểm tra cấu hình module, ví dụ và test trên mỗi pull request. Một chuỗi kiểm tra cơ bản có thể gồm:

```bash
# Kiểm tra định dạng của toàn repository
terraform fmt -check -recursive

# Kiểm tra module ở root, không khởi tạo backend thật
terraform init -backend=false
terraform validate

# Chạy các native tests trong repository
terraform test

# Kiểm tra ví dụ tối giản như một root module độc lập
terraform -chdir=examples/minimal init -backend=false
terraform -chdir=examples/minimal validate
```

Với nhiều ví dụ, CI cần lặp lại `init` và `validate` cho từng thư mục ví dụ có cấu hình. Nếu ví dụ cần thông tin xác thực hoặc đọc tài nguyên thực tế, tách nó thành kiểm thử tích hợp có môi trường được kiểm soát thay vì để bước validate thông thường phụ thuộc vào tài khoản production.

Ngoài các lệnh trên, nhóm có thể bổ sung lint HCL, kiểm tra bảo mật và policy as code. Kết quả plan cần được review theo quy trình của môi trường. CI không nên tự động apply chỉ vì mọi bước kiểm tra cú pháp đã đạt.

Quy trình phát triển module có thể hình dung như sau:

```mermaid
flowchart TD
  A[Sửa root module hoặc child module] --> B[Cập nhật examples và tests]
  B --> C[Cập nhật README và CHANGELOG]
  C --> D[fmt và validate]
  D --> E[terraform test]
  E --> F[Kiểm tra examples và review plan]
  F --> G{Review đạt?}
  G -- Chưa đạt --> A
  G -- Đạt --> H[Phát hành phiên bản module]
  H --> I[Cấu hình triển khai ghim phiên bản mới]
```

## 11. Những lỗi tổ chức thường gặp

| Lỗi | Vì sao gây khó khăn | Cách cải thiện |
|---|---|---|
| Đặt file `.tf` trong thư mục con và nghĩ Terraform tự tải | Thư mục con là module riêng, không tự thuộc root module | Gọi child module bằng `module` và `source` rõ ràng |
| Tạo quá nhiều child module nhỏ | Tăng số giao diện và chi phí bảo trì | Chỉ tách khi có ranh giới chức năng hoặc nhu cầu tái sử dụng |
| Đặt provider config trong module tái sử dụng | Làm người gọi khó kiểm soát tài khoản và provider alias | Để root module cấu hình provider và truyền xuống module con |
| Đặt backend trong child module | Backend thuộc root module của lần chạy Terraform | Cấu hình backend ở root module triển khai |
| Dùng examples làm nơi lưu logic chính | Nhiều bản sao cấu hình dễ lệch nhau | Giữ logic trong module, ví dụ chỉ minh họa cách gọi |
| Bỏ qua kiểm thử | Thay đổi input/output có thể phá vỡ người dùng hiện tại | Viết test cho hợp đồng và các nhánh quan trọng |
| README không cập nhật theo code | Người dùng truyền sai biến hoặc dùng sai phiên bản | Review docs cùng code và kiểm tra ví dụ trong CI |
| Để bí mật trong ví dụ hoặc tài liệu | Rò rỉ thông tin xác thực và dữ liệu môi trường | Dùng giá trị mẫu, secret manager và kiểm tra nội dung trước commit |
| Dùng workspace như ranh giới bảo mật | Quyền và state vẫn có thể dùng chung | Tách root configuration, tài khoản và backend khi cần cách ly |

## 12. Lộ trình thực hành

Có thể xây dựng một module mẫu theo các chặng sau:

| Chặng | Việc cần làm | Kết quả cần kiểm tra |
|---|---|---|
| 1. Tạo root module | Tách `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf` | `terraform fmt` và `terraform validate` đạt |
| 2. Viết ví dụ tối giản | Tạo `examples/minimal` gọi module bằng source cục bộ | Người khác có thể đọc và chạy plan theo README |
| 3. Bổ sung ví dụ đầy đủ | Minh họa các tùy chọn quan trọng và output | Ví dụ không chứa bí mật và dùng đúng giao diện module |
| 4. Tách child module | Chuyển một nhóm resource có ranh giới rõ vào `modules/` | Root module truyền đủ input và nhận output cần thiết |
| 5. Viết tests | Kiểm tra input validation, output và nhánh cấu hình | `terraform test` chạy lặp lại được |
| 6. Hoàn thiện docs | Viết README, changelog và hướng dẫn vận hành | Người mới có thể sử dụng mà không cần hỏi tác giả |
| 7. Tích hợp CI | Chạy fmt, init, validate, test và kiểm tra examples | Pull request có kết quả kiểm tra rõ ràng |

Khi hoàn tất, thử thay đổi một input hoặc output có ảnh hưởng đến người gọi. Cập nhật test, ví dụ, README và changelog; sau đó review diff để xác nhận cấu trúc vẫn dễ hiểu và không phát sinh thay đổi hạ tầng ngoài dự kiến.

## 13. Checklist review repository Terraform

Trước khi coi một module sẵn sàng cho người khác sử dụng, hãy kiểm tra:

- [ ] Root module có cấu trúc file dễ tìm và khai báo `required_version`, `required_providers` rõ ràng.
- [ ] Input variable có kiểu, mô tả và validation phù hợp; output chỉ công bố dữ liệu cần thiết.
- [ ] Child module có ranh giới hợp lý và được gọi bằng `source` rõ ràng.
- [ ] Provider configuration và backend được đặt ở root module phù hợp.
- [ ] Mỗi ví dụ là một root module độc lập, không chứa bí mật và có hướng dẫn chạy.
- [ ] Tests kiểm tra các hợp đồng quan trọng và không tác động nhầm môi trường thật.
- [ ] README mô tả mục đích, yêu cầu, inputs, outputs, examples, tests và lưu ý vận hành.
- [ ] CHANGELOG và hướng dẫn nâng cấp phản ánh các thay đổi có ảnh hưởng đến người dùng.
- [ ] CI kiểm tra định dạng, validate, tests và các ví dụ cần thiết.
- [ ] State, file plan, thư mục `.terraform/` và file biến chứa bí mật không bị commit.

## 14. Câu hỏi tự đánh giá

1. Vì sao Terraform không tự động tải các file `.tf` nằm trong thư mục con của root module?
2. `examples/` và `modules/` khác nhau như thế nào về vai trò và cách được gọi?
3. Vì sao provider configuration và backend thường được đặt ở root module triển khai?
4. Khi nào nên tách một nhóm resource thành child module?
5. Một native test trong `tests/` có thể kiểm tra những loại hành vi nào? Vì sao test dùng `apply` cần môi trường riêng?
6. README cần có thông tin gì để người mới sử dụng module an toàn?
7. Khi thay đổi input hoặc output, những phần nào trong repository cần được review cùng nhau?

Người học sẵn sàng cho bước tiếp theo khi có thể giải thích vai trò của từng thư mục, tạo một ví dụ chạy độc lập, viết một test cho giao diện module và chỉ ra nơi đặt hướng dẫn sử dụng cũng như quy trình kiểm tra.
