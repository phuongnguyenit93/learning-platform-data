# Cấu trúc thư mục cho cấu hình, thành phần dùng lại và tài liệu

Một dự án Infrastructure as Code (IaC) thường bắt đầu bằng vài file cấu hình, nhưng sẽ nhanh chóng phát triển khi phải quản lý nhiều môi trường, tài khoản, vùng triển khai và nhóm tài nguyên. Nếu mọi cấu hình nằm trong một thư mục hoặc một file lớn, nhóm khó xác định phần nào dùng chung, phần nào chỉ dành cho production, tài liệu nằm ở đâu và thay đổi sẽ ảnh hưởng đến phạm vi nào.

Tổ chức mã nguồn tốt giúp người đọc tìm đúng cấu hình, hiểu ranh giới quản lý và xem xét tác động của thay đổi. Cấu trúc thư mục nên thể hiện cách nhóm vận hành hạ tầng: nơi khai báo các môi trường triển khai, nơi định nghĩa thành phần có thể tái sử dụng, nơi lưu kiểm thử và chính sách, cùng tài liệu hướng dẫn.

Bài viết dùng Terraform để minh họa, đồng thời chỉ ra những nguyên tắc có thể áp dụng cho các công cụ IaC khác.

## 1. Mục tiêu của cấu trúc mã nguồn

Một repository IaC cần hỗ trợ những công việc thường xuyên:

- Tìm nhanh cấu hình chịu trách nhiệm cho một môi trường hoặc thành phần.
- Phân biệt cấu hình triển khai thực tế với module dùng lại.
- Xác định rõ phạm vi tài nguyên, state và quyền triển khai.
- Truyền đầu vào theo môi trường mà không sao chép toàn bộ mã.
- Tìm được ví dụ, kiểm thử, chính sách và tài liệu liên quan.
- Rà soát được thay đổi trong pull request và biết pipeline nào cần chạy.
- Tái tạo được môi trường từ mã nguồn cùng các phiên bản phụ thuộc đã kiểm soát.

Cấu trúc tốt không nhất thiết phải có thật nhiều tầng thư mục. Mỗi tầng nên thể hiện một ranh giới có ý nghĩa như môi trường, tài khoản, vùng, thành phần hoặc loại nội dung. Nếu người đọc phải mở nhiều cấp thư mục chỉ để tìm một file cấu hình, cách tổ chức có thể đang quá phức tạp.

Một số nguyên tắc nền tảng:

**Tách cấu hình triển khai và thành phần dùng lại.** Cấu hình triển khai xác định nơi, khi nào và với tham số nào một thành phần được tạo. Module dùng lại mô tả cách tạo thành phần đó mà không gắn cứng vào một môi trường cụ thể.

**Giữ một nguồn sự thật cho mỗi tài nguyên.** Một tài nguyên cần có chủ sở hữu quản lý vòng đời rõ ràng. Không nên khai báo cùng một tài nguyên trong nhiều root configuration hoặc nhiều công cụ mà không có quy ước bàn giao.

**Đặt tài liệu gần phần mã mà tài liệu giải thích.** Hướng dẫn dùng module nên ở cạnh module; hướng dẫn triển khai môi trường nên ở cạnh cấu hình môi trường.

**Tổ chức theo cách nhóm làm việc.** Cấu trúc cần hỗ trợ phân quyền, review, kiểm thử và triển khai. Không nên chọn bố cục chỉ vì nó trông gọn trên cây thư mục.

## 2. Một cấu trúc repository tham khảo

Với một dự án có nhiều môi trường và một số thành phần dùng chung, có thể bắt đầu bằng cấu trúc:

~~~text
infrastructure/
├── README.md
├── versions.tf
├── .gitignore
├── environments/
│   ├── dev/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   ├── backend.hcl.example
│   │   └── dev.tfvars.example
│   ├── staging/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   ├── backend.hcl.example
│   │   └── staging.tfvars.example
│   └── prod/
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       ├── backend.hcl.example
│       └── prod.tfvars.example
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   ├── README.md
│   │   ├── examples/
│   │   └── tests/
│   ├── web-service/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   ├── README.md
│   │   ├── examples/
│   │   └── tests/
│   └── database/
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       ├── README.md
│       └── tests/
├── policies/
│   ├── security/
│   └── cost/
├── tests/
│   └── integration/
├── docs/
│   ├── architecture/
│   ├── decisions/
│   └── runbooks/
└── scripts/
    ├── plan/
    └── validation/
~~~

Đây là bố cục tham khảo, không phải quy tắc bắt buộc. Dự án nhỏ có thể gộp bớt thư mục; hệ thống lớn có thể chia thành nhiều repository hoặc thêm cấp tổ chức, tài khoản và vùng.

Các khu vực có vai trò riêng:

| Thư mục | Trách nhiệm |
|---|---|
| environments | Root configuration và tham số triển khai của từng môi trường |
| modules | Thành phần IaC có giao diện đầu vào/đầu ra để tái sử dụng |
| policies | Quy tắc bảo mật, tuân thủ và chi phí |
| tests | Kiểm thử tích hợp hoặc kiểm thử nhiều thành phần |
| docs | Kiến trúc, quyết định thiết kế và hướng dẫn vận hành |
| scripts | Công cụ hỗ trợ kiểm tra hoặc quy trình lặp lại |

Một thư mục chỉ nên được tạo khi có nội dung hoặc trách nhiệm rõ ràng. Không cần tạo sẵn hàng chục thư mục trống cho những nhu cầu chưa xuất hiện.

## 3. Root configuration: nơi kết hợp các thành phần

Trong Terraform, mỗi thư mục làm việc chứa root module riêng. Root module là điểm bắt đầu của một lần plan hoặc apply. Nó kết hợp module, data source, provider và các biến để mô tả một phạm vi triển khai cụ thể.

Ví dụ root configuration của môi trường development:

~~~text
environments/dev/
├── main.tf
├── variables.tf
├── outputs.tf
├── providers.tf
├── versions.tf
├── locals.tf
└── dev.tfvars.example
~~~

File main.tf có thể chỉ tập trung kết hợp các module:

~~~hcl
module "network" {
  source = "../../modules/network"

  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}

module "web_service" {
  source = "../../modules/web-service"

  environment = var.environment
  subnet_ids  = module.network.application_subnet_ids
  instance_type = var.instance_type
}
~~~

Root module nên thể hiện những quyết định triển khai của môi trường: module nào được gọi, kết nối đầu ra với đầu vào nào, biến nào được truyền và provider nào được sử dụng. Chi tiết triển khai bên trong mạng hoặc dịch vụ web nên nằm trong module tương ứng nếu thành phần đó cần được tái sử dụng hoặc quản lý như một đơn vị độc lập.

Không phải mọi resource đều cần tách thành module. Một tài nguyên nhỏ, chỉ được dùng một lần và không có giao diện tái sử dụng đáng kể có thể nằm trực tiếp trong root module. Tạo module cho từng resource đơn lẻ có thể làm mã khó theo dõi hơn vì người đọc phải chuyển qua nhiều thư mục để hiểu một thay đổi đơn giản.

### Tách file trong một root module

Terraform nạp tất cả file có đuôi .tf trong cùng thư mục như một cấu hình. Việc chia thành main.tf, variables.tf hay outputs.tf chủ yếu giúp con người đọc và duy trì mã; tên file không tạo ra phạm vi riêng.

Một cách phân chia phổ biến:

| File | Nội dung nên đặt |
|---|---|
| versions.tf | Phiên bản Terraform và yêu cầu provider |
| providers.tf | Khai báo provider và alias |
| backend.tf | Khai báo loại backend, không chứa bí mật hoặc giá trị động |
| variables.tf | Input variables của root module |
| locals.tf | Giá trị dẫn xuất dùng chung trong root module |
| data.tf | Data source, nếu số lượng và độ phức tạp đủ lớn |
| main.tf | Resource và lời gọi module chính |
| outputs.tf | Output công bố từ root module |

Có thể điều chỉnh cách chia theo quy mô. Nếu một root module chỉ có vài chục dòng, một file main.tf cùng variables.tf và outputs.tf có thể đủ. Nếu main.tf chứa hàng trăm resource thuộc nhiều miền trách nhiệm, hãy cân nhắc tách theo thành phần như network.tf, compute.tf và storage.tf.

Không cần chia file chỉ để đạt một số lượng file nhất định. Mục tiêu là giúp người đọc hiểu cấu hình và tìm đúng nơi cần thay đổi.

## 4. Module dùng lại: giao diện rõ, phụ thuộc tường minh

Module nên đại diện cho một thành phần có ý nghĩa vận hành, chẳng hạn mạng ứng dụng, cụm máy chủ web, cơ sở dữ liệu hoặc bucket lưu trữ. Module nhận cấu hình qua input variables và công bố kết quả qua outputs.

Một module có thể tổ chức như sau:

~~~text
modules/web-service/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
├── README.md
├── examples/
│   ├── basic/
│   └── with-load-balancer/
└── tests/
    └── web-service.tftest.hcl
~~~

Giao diện module nên làm rõ:

- Thành phần nào do module tạo và quản lý.
- Đầu vào nào bắt buộc, đầu vào nào có default.
- Các kiểu dữ liệu và giới hạn hợp lệ.
- Provider nào được yêu cầu hoặc được truyền từ bên gọi.
- Những thuộc tính nào được công bố qua output.
- Những tài nguyên hoặc dịch vụ bên ngoài nào phải tồn tại trước.

Ví dụ module web service nhận subnet ID và loại máy chủ:

~~~hcl
variable "subnet_ids" {
  description = "Danh sách subnet mà dịch vụ được phép sử dụng"
  type        = list(string)
}

variable "instance_type" {
  description = "Loại máy chủ cho dịch vụ"
  type        = string
}

variable "environment" {
  description = "Môi trường triển khai"
  type        = string
}

output "service_name" {
  description = "Tên định danh của dịch vụ"
  value       = aws_lb.application.name
}
~~~

Module không nên đọc trực tiếp file biến của root module hoặc giả định một thư mục môi trường cụ thể. Những giá trị phụ thuộc môi trường phải được truyền qua input. Nhờ vậy, cùng một module có thể được gọi từ dev, staging và production.

Module cũng không nên tự khai báo backend state của root configuration. Backend thuộc phạm vi root module và được quyết định bởi nơi triển khai. Child module có thể khai báo yêu cầu provider, nhưng cấu hình xác thực và phạm vi tài khoản thường do root module hoặc pipeline cung cấp.

### Khi nào nên tách module?

Nên cân nhắc tách khi có một hoặc nhiều dấu hiệu:

- Thành phần được dùng ở nhiều môi trường hoặc dự án.
- Thành phần có giao diện đầu vào/đầu ra rõ ràng.
- Thành phần có vòng đời hoặc quyền sở hữu riêng.
- Thành phần cần được kiểm thử và phát hành độc lập.
- Chi tiết triển khai của thành phần đang làm root configuration quá khó đọc.

Không nên tách module chỉ vì một file có nhiều dòng. Nếu việc tách khiến các giá trị phải truyền qua nhiều lớp mà không tạo ra ranh giới trách nhiệm rõ ràng, hãy giữ cấu hình gần nhau.

## 5. Tổ chức nhiều môi trường

Dev, staging và production thường chia sẻ phần lớn logic nhưng khác nhau về tài khoản, region, kích thước, mạng, số lượng tài nguyên và quyền truy cập. Cần tổ chức sao cho các khác biệt này được thể hiện bằng cấu hình có thể truy vết.

Có hai cách thường gặp.

### Cùng module, root configuration riêng theo môi trường

~~~text
environments/
├── dev/
│   ├── main.tf
│   ├── providers.tf
│   └── dev.tfvars
├── staging/
│   ├── main.tf
│   ├── providers.tf
│   └── staging.tfvars
└── prod/
    ├── main.tf
    ├── providers.tf
    └── prod.tfvars
~~~

Mỗi thư mục là một root module và có thể dùng backend state, provider identity và quy trình phê duyệt riêng. Các root module gọi cùng module dùng chung nhưng truyền giá trị khác nhau.

Ưu điểm là phạm vi triển khai rõ ràng. Pipeline có thể chạy riêng cho từng môi trường, phân quyền production độc lập và giới hạn tác động của một lần apply.

Nhược điểm là có thể lặp lại một phần mã kết hợp module. Hãy giữ phần lặp ở mức nhỏ, hoặc tạo một lớp cấu hình chung nếu việc đó thực sự giảm công sức duy trì mà vẫn giữ được khác biệt giữa các môi trường.

### Một root configuration, nhiều file biến

~~~text
environments/shared/
├── main.tf
├── variables.tf
├── outputs.tf
└── vars/
    ├── dev.tfvars
    ├── staging.tfvars
    └── prod.tfvars
~~~

Cách này phù hợp khi môi trường có cùng cấu trúc triển khai và cùng ranh giới quản lý. Pipeline chọn file biến tương ứng khi chạy plan.

~~~bash
terraform plan -var-file="vars/dev.tfvars"
terraform plan -var-file="vars/staging.tfvars"
~~~

Tuy nhiên, nếu mỗi môi trường cần backend, tài khoản, role, quyền phê duyệt hoặc vòng đời độc lập, một root configuration duy nhất có thể làm ranh giới vận hành kém rõ ràng. File biến không thay thế backend và danh tính thực thi riêng.

### Không dùng workspace thay cho mọi ranh giới

Terraform workspace hữu ích khi cần nhiều state instance từ cùng một cấu hình. Tuy nhiên, workspace không tự tạo ranh giới bảo mật, tài khoản cloud hoặc quyền truy cập riêng. Với production, cần đánh giá backend key, role, tài khoản, quy trình phê duyệt và khả năng giới hạn người có quyền đọc state.

Chọn mô hình dựa trên ranh giới vận hành thực tế, không chỉ dựa vào số lượng file cấu hình.

## 6. Chia state theo vòng đời và quyền sở hữu

Cấu trúc thư mục thường phản ánh phạm vi state, nhưng hai khái niệm này không nhất thiết phải trùng một-một. Một repository có thể chứa nhiều root configuration; mỗi root configuration có thể dùng state riêng.

Ví dụ:

~~~text
environments/prod/
├── network/
│   ├── main.tf
│   └── outputs.tf
├── platform/
│   ├── main.tf
│   └── outputs.tf
└── applications/
    ├── payments/
    │   ├── main.tf
    │   └── outputs.tf
    └── catalog/
        ├── main.tf
        └── outputs.tf
~~~

Cấu trúc này có thể tương ứng với các phạm vi state độc lập: network, platform, payments và catalog. Mỗi phạm vi có thể có nhóm sở hữu, quyền triển khai và lịch thay đổi khác nhau.

Khi chia state, cần cân nhắc:

- Tài nguyên có cùng vòng đời hay thường được thay đổi cùng nhau?
- Nhóm nào chịu trách nhiệm review và apply?
- Có cần quyền truy cập hoặc lịch triển khai khác nhau không?
- Các phạm vi trao đổi ID và endpoint bằng cách nào?
- Nếu một lần apply thất bại, phạm vi ảnh hưởng đến đâu?
- Có nguy cơ hai state cùng quản lý một tài nguyên không?

Chia quá ít khiến state lớn, quyền rộng và một thay đổi nhỏ có thể ảnh hưởng nhiều thành phần. Chia quá nhiều khiến việc truyền output, quản lý phụ thuộc và phối hợp triển khai trở nên phức tạp. Nên chọn ranh giới theo vòng đời và trách nhiệm sở hữu.

## 7. Quy ước đặt tên và sắp xếp file

Quy ước nhất quán giúp tìm kiếm, review và tự động hóa dễ hơn.

Một số gợi ý:

| Đối tượng | Quy ước gợi ý | Ví dụ |
|---|---|---|
| Thư mục môi trường | Chữ thường, tên ngắn, thống nhất | dev, staging, prod |
| Module | Tên mô tả thành phần hoặc trách nhiệm | network, web-service, database |
| File Terraform | Tên theo nội dung | variables.tf, outputs.tf, network.tf |
| Resource local name | snake_case, mô tả chức năng | application, private_subnet |
| Input variable | snake_case, thể hiện ý nghĩa | instance_type, subnet_ids |
| Output | snake_case, thể hiện dữ liệu trả về | application_endpoint |
| Tài liệu | README hoặc tên theo chủ đề | README.md, deployment.md |

Tên module nên thể hiện trách nhiệm thay vì công nghệ quá cụ thể nếu module có khả năng hỗ trợ nhiều cách triển khai. Ví dụ, application-network có thể rõ nghĩa hơn aws-vpc-module nếu module mô tả mạng ứng dụng ở mức kiến trúc. Tuy nhiên, tên cụ thể theo provider vẫn phù hợp khi module thực sự gắn chặt với một nền tảng.

Không nên đặt tên file theo người viết, ngày sửa hoặc trạng thái tạm thời như final2.tf, new.tf hay old-working.tf. Lịch sử Git đã lưu các phiên bản; tên file nên thể hiện nội dung hiện tại.

## 8. Đặt tài liệu ở nơi người dùng mã cần tìm

Tài liệu IaC cần giúp người khác trả lời: module này tạo gì, cần đầu vào nào, triển khai ra sao, kết quả ở đâu và khi có lỗi thì xử lý thế nào.

Một bộ tài liệu thực tế có thể gồm:

| Tài liệu | Vị trí gợi ý | Nội dung |
|---|---|---|
| Hướng dẫn repository | README.md ở gốc | Mục đích, cấu trúc, cách bắt đầu, lệnh kiểm tra |
| Hướng dẫn module | README.md trong module | Mô tả, input, output, ví dụ và phụ thuộc |
| Sơ đồ kiến trúc | docs/architecture | Thành phần, luồng dữ liệu, ranh giới mạng và state |
| Quyết định kiến trúc | docs/decisions | Bối cảnh, lựa chọn, lý do và hệ quả |
| Runbook | docs/runbooks | Triển khai, xử lý sự cố, phục hồi và thao tác vận hành |
| Hướng dẫn môi trường | README trong environments hoặc docs/environments | Backend, role, biến và quy trình triển khai |
| Ví dụ | modules/<name>/examples | Cách gọi module trong tình huống cụ thể |

README ở gốc không nên lặp lại toàn bộ tài liệu của từng module. Nó nên đóng vai trò mục lục và hướng dẫn chung, dẫn người đọc đến phần chi tiết.

Tài liệu cần được cập nhật cùng pull request thay đổi giao diện module, đầu vào, output, quyền truy cập hoặc quy trình triển khai. Nếu cấu hình đã thay đổi mà hướng dẫn vẫn mô tả cách cũ, tài liệu sẽ trở thành nguồn gây lỗi.

### Ghi lại quyết định kiến trúc

Những quyết định như tách state production, chọn một module dùng chung hay chia repository nên được ghi lại ngắn gọn. Một bản ghi quyết định kiến trúc (ADR) thường nêu:

- Bối cảnh và vấn đề cần giải quyết.
- Các lựa chọn đã xem xét.
- Quyết định được chọn.
- Lý do và hệ quả.
- Những điều kiện khiến quyết định cần được xem xét lại.

ADR giúp thành viên mới hiểu vì sao repository có cấu trúc hiện tại và tránh lặp lại các cuộc thảo luận cũ.

## 9. Tổ chức kiểm thử, chính sách và công cụ hỗ trợ

Kiểm thử và policy nên được đặt ở vị trí dễ tìm, gắn với thành phần mà chúng bảo vệ.

Ví dụ:

~~~text
modules/network/
├── main.tf
├── variables.tf
├── outputs.tf
├── README.md
├── examples/
│   └── basic/
└── tests/
    ├── network.tftest.hcl
    └── fixtures/
~~~

Có thể phân chia kiểm tra theo tầng:

- **Kiểm tra định dạng:** xác nhận mã theo quy ước định dạng.
- **Kiểm tra cấu hình:** xác nhận cú pháp, provider và tham chiếu hợp lệ.
- **Phân tích tĩnh:** tìm cấu hình lỗi thời, quy ước sai hoặc mẫu rủi ro.
- **Kiểm tra bảo mật:** phát hiện quyền quá rộng, cổng mạng không phù hợp hoặc bí mật bị nhúng.
- **Kiểm thử module:** kiểm tra đầu vào, output và hành vi của module.
- **Kiểm thử tích hợp:** triển khai trong môi trường thử nghiệm và xác minh kết quả thực tế.
- **Policy check:** kiểm tra quy tắc tổ chức trước khi cho phép apply.

Không nhất thiết mỗi module đều cần cùng một số lượng test. Module quản lý mạng, IAM hoặc dữ liệu quan trọng cần kiểm thử sâu hơn module tạo một nhãn hoặc cấu hình nhỏ. Cấu trúc repository nên giúp người review biết test nào được chạy và test đó bảo vệ điều gì.

Thư mục policies có thể chứa quy tắc dùng chung. Ví dụ, policy ngăn tạo storage công khai, yêu cầu mã hóa hoặc yêu cầu resource có tag chi phí. Cần liên kết policy với pipeline để quy tắc được thực thi nhất quán, không chỉ tồn tại dưới dạng tài liệu.

## 10. Quản lý file sinh ra, state và bí mật

Repository nên lưu mã nguồn và các file cần thiết để tái lập cấu hình. Các file tạm, cache, state thật, plan và bí mật cần được quản lý riêng.

Một .gitignore cho Terraform có thể gồm:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
override.tf
override.tf.json
*_override.tf
*_override.tf.json
.terraformrc
terraform.rc
~~~

Không nên tự động bỏ qua mọi file .tfvars nếu dự án có các file biến mẫu không chứa bí mật và cần được review. Có thể commit các file như dev.tfvars.example hoặc prod.tfvars.example để mô tả cấu trúc đầu vào. File biến thực chứa bí mật hoặc giá trị nhạy cảm cần được lưu ở secret manager hoặc kho cấu hình được bảo vệ.

File .terraform.lock.hcl thường cần được commit để cố định phiên bản provider và checksum đã chọn. Không nên bỏ qua lock file này nếu mục tiêu là tái lập môi trường.

Các nguyên tắc quan trọng:

- Không commit terraform.tfstate thật vào repository.
- Không commit file plan có thể chứa dữ liệu nhạy cảm.
- Không lưu access key, token, mật khẩu hoặc private key trong mã.
- Dùng danh tính workload hoặc cơ chế xác thực ngắn hạn cho CI/CD.
- Bảo vệ backend state bằng mã hóa và quyền truy cập tối thiểu.
- Giữ file mẫu không bí mật để người mới biết cần cung cấp biến nào.
- Kiểm tra lịch sử Git nếu bí mật từng bị commit; xóa file ở commit mới không tự xóa dữ liệu khỏi lịch sử.

## 11. Monorepo hay nhiều repository?

Có hai cách tổ chức phổ biến ở cấp dự án.

### Monorepo

Một repository chứa nhiều root configuration, module, tài liệu và kiểm thử.

Ưu điểm:

- Dễ xem thay đổi liên quan giữa module và môi trường trong cùng pull request.
- Dễ chia sẻ quy ước, policy, workflow và công cụ kiểm tra.
- Có thể nâng cấp module cùng với nơi sử dụng.
- Thành viên có một điểm truy cập chung.

Hạn chế:

- Repository có thể lớn và pipeline cần xác định đúng phạm vi cần chạy.
- Quyền ghi có thể khó tách nếu nhiều nhóm sở hữu các thành phần khác nhau.
- Một thay đổi dùng chung có thể ảnh hưởng nhiều môi trường, cần kiểm tra tác động.

### Nhiều repository

Tách repository theo nền tảng, nhóm sở hữu, sản phẩm hoặc vòng đời triển khai.

Ưu điểm:

- Ranh giới quyền và lịch phát hành độc lập hơn.
- Repository nhỏ hơn và pipeline có phạm vi rõ.
- Nhóm có thể phát triển, review và phát hành thành phần theo nhịp riêng.

Hạn chế:

- Cần quản lý phiên bản module và tương thích giữa các repository.
- Thay đổi xuyên nhiều thành phần cần nhiều pull request.
- Tài liệu, policy và công cụ chung có thể bị sao chép nếu không có cơ chế chia sẻ.

### Chọn theo ranh giới sở hữu

| Tiêu chí | Monorepo | Nhiều repository |
|---|---|---|
| Chia sẻ module | Dễ tham chiếu và cập nhật cùng lúc | Cần phát hành phiên bản module |
| Phân quyền | Cần quy tắc theo thư mục và bảo vệ nhánh | Dễ tách quyền ở cấp repository |
| Thay đổi liên thành phần | Có thể review trong một pull request | Có thể cần phối hợp nhiều pull request |
| Pipeline | Cần lọc theo đường dẫn hoặc phạm vi | Thường có phạm vi nhỏ hơn |
| Phù hợp khi | Nhóm phối hợp chặt và dùng chung quy ước | Nhóm hoặc thành phần có vòng đời độc lập |

Không có một lựa chọn phù hợp cho mọi tổ chức. Có thể bắt đầu với monorepo khi nhóm còn nhỏ, sau đó tách repository khi ranh giới quyền sở hữu, lịch phát hành hoặc quy mô khiến việc chia tách đem lại lợi ích rõ ràng.

## 12. Tổ chức CI/CD theo đường dẫn và phạm vi triển khai

Khi repository có nhiều root configuration, pipeline nên xác định thay đổi ảnh hưởng đến phần nào. Một thay đổi trong modules/network có thể yêu cầu kiểm tra các môi trường sử dụng module đó; thay đổi chỉ trong docs không nhất thiết cần tạo plan.

Ví dụ phân loại phạm vi:

| Đường dẫn thay đổi | Kiểm tra phù hợp |
|---|---|
| modules/network/** | Format, validate, test module và plan các môi trường sử dụng mạng |
| modules/web-service/** | Test module và plan các root configuration gọi module |
| environments/dev/** | Plan môi trường dev |
| environments/prod/** | Plan production cùng các bước phê duyệt tương ứng |
| policies/** | Chạy kiểm tra policy trên các cấu hình liên quan |
| docs/** | Kiểm tra liên kết hoặc định dạng tài liệu |

Pipeline nên bảo đảm:

- Plan được tạo từ đúng root configuration.
- Provider, backend và biến đầu vào khớp với môi trường.
- Mã nguồn và module version được cố định trong lần chạy.
- File plan được review và apply đúng bản đã phê duyệt.
- Quyền apply production được giới hạn theo môi trường.
- Thay đổi module dùng chung được kiểm tra với các consumer có liên quan.
- Log và artifact không làm lộ state hoặc bí mật.

Không nên chỉ chạy pipeline theo tên branch mà bỏ qua đường dẫn và phạm vi tài nguyên. Một pull request thay đổi module mạng dùng chung có thể ảnh hưởng nhiều root configuration dù chỉ chạm một thư mục.

## 13. Tránh lặp mã và tránh trừu tượng hóa quá mức

Tổ chức mã nguồn cần cân bằng giữa tái sử dụng và khả năng hiểu trực tiếp. Sao chép cấu hình nhiều lần làm các môi trường dần khác nhau; nhưng đưa mọi thứ vào một module tổng quát với hàng chục cờ tùy chọn cũng làm module khó dùng.

Nên tách phần dùng chung khi:

- Có ít nhất một vài nơi sử dụng cùng một hành vi hoặc thành phần.
- Các đầu vào và đầu ra đã đủ ổn định để tạo hợp đồng.
- Thay đổi ở một nơi cần được áp dụng đồng nhất ở các nơi khác.
- Có thể kiểm thử module độc lập.

Nên giữ cấu hình tại nơi sử dụng khi:

- Thành phần chỉ xuất hiện một lần và rất nhỏ.
- Việc tạo module không giảm lặp đáng kể.
- Các trường hợp sử dụng khác nhau về bản chất, không chỉ khác giá trị.
- Module phải nhận quá nhiều tham số hoặc nhánh điều kiện để hỗ trợ mọi tình huống.

Một module tốt không cần hỗ trợ mọi khả năng có thể tưởng tượng. Hãy bắt đầu từ nhu cầu thực tế, giữ giao diện hẹp và mở rộng khi có trường hợp sử dụng được xác nhận.

## 14. Quy trình thay đổi mã nguồn có thể review

Một thay đổi IaC nên dễ lần theo từ yêu cầu đến mã, plan và kết quả triển khai.

Quy trình tham khảo:

~~~mermaid
flowchart TD
    A["Xác định yêu cầu và phạm vi"] --> B["Tìm root configuration và module liên quan"]
    B --> C["Sửa mã và tài liệu cùng nhau"]
    C --> D["Chạy format, validate, lint và test"]
    D --> E["Tạo pull request"]
    E --> F["Review giao diện, phụ thuộc và phạm vi ảnh hưởng"]
    F --> G["CI tạo plan và chạy policy"]
    G --> H{"Plan được chấp nhận?"}
    H -- "Cần sửa" --> C
    H -- "Đạt" --> I["Phê duyệt và apply theo môi trường"]
    I --> J["Xác minh và lưu bằng chứng"]
~~~

Trong pull request, người viết nên cung cấp:

- Mục tiêu và lý do thay đổi.
- Root configuration và module bị ảnh hưởng.
- Những biến, output hoặc giao diện module thay đổi.
- Tài nguyên có thể được tạo, cập nhật, thay thế hoặc xóa.
- Kết quả kiểm thử và plan.
- Tác động đến chi phí, bảo mật, khả năng sẵn sàng và phụ thuộc.
- Tài liệu hoặc runbook cần cập nhật.

Một thay đổi nhỏ trong module dùng chung có thể ảnh hưởng nhiều môi trường. Vì vậy, review cần xem cả nơi định nghĩa module lẫn nơi sử dụng module.

## 15. Các lỗi tổ chức thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Đặt mọi cấu hình trong một thư mục | Khó phân biệt môi trường và phạm vi state | Tách root configuration theo môi trường hoặc đơn vị triển khai |
| Sao chép toàn bộ mã giữa dev, staging và prod | Các môi trường dần lệch nhau | Dùng module chung và truyền đầu vào riêng |
| Đưa mọi resource vào một module khổng lồ | Giao diện phức tạp, thay đổi có phạm vi ảnh hưởng lớn | Chia theo trách nhiệm và vòng đời |
| Tạo module cho mọi resource nhỏ | Tăng số lớp và khó lần theo phụ thuộc | Chỉ tách khi có ranh giới tái sử dụng hoặc sở hữu rõ |
| Đặt tài liệu ở nơi không liên quan | Người dùng module khó tìm hướng dẫn | Đặt README cạnh module và runbook cạnh môi trường |
| Dùng một state cho nhiều phạm vi không liên quan | Tăng blast radius và khó phân quyền | Chia state theo vòng đời và quyền sở hữu |
| Commit state, plan hoặc secret | Có thể lộ dữ liệu nhạy cảm | Dùng backend và secret manager; cấu hình ignore phù hợp |
| Không khóa phiên bản provider | Các lần chạy có thể dùng bộ phụ thuộc khác nhau | Quản lý required_providers và commit lock file |
| Pipeline chạy plan cho toàn repository | Chậm và gây nhiễu khi thay đổi nhỏ | Lọc theo đường dẫn và dependency của module |
| Không kiểm tra nơi sử dụng module dùng chung | Thay đổi có thể phá vỡ consumer khác | Xác định consumer và kiểm tra phạm vi ảnh hưởng |

## Danh sách kiểm tra cho repository IaC

- [ ] Root configuration được phân biệt với module dùng lại.
- [ ] Mỗi thư mục triển khai có phạm vi state và trách nhiệm sở hữu rõ.
- [ ] Cấu hình dev, staging và production được truyền qua đầu vào có thể truy vết.
- [ ] Module có input, output, yêu cầu provider và README rõ ràng.
- [ ] Không để child module phụ thuộc trực tiếp vào file hoặc biến nội bộ của root module.
- [ ] Quy ước tên file, thư mục, resource và biến được dùng nhất quán.
- [ ] Tài liệu kiến trúc, ADR và runbook được đặt ở vị trí dễ tìm.
- [ ] Ví dụ và kiểm thử nằm cạnh module hoặc trong khu vực kiểm thử phù hợp.
- [ ] Policy bảo mật và chi phí được tích hợp vào pipeline.
- [ ] State, plan, cache và bí mật không bị commit nhầm vào Git.
- [ ] Provider và module được khóa phiên bản theo chính sách dự án.
- [ ] Pipeline chỉ chạy những phạm vi cần thiết nhưng vẫn kiểm tra consumer của module dùng chung.
- [ ] Pull request mô tả phạm vi, plan, rủi ro và bằng chứng kiểm thử.
- [ ] Mỗi tài nguyên có một chủ sở hữu quản lý vòng đời rõ ràng.

Một repository IaC dễ duy trì là repository mà người mới có thể tìm được cấu hình cần sửa, hiểu module nhận và trả dữ liệu gì, biết state thuộc phạm vi nào và tìm được hướng dẫn triển khai tương ứng. Khi cấu trúc thư mục phản ánh ranh giới trách nhiệm, tài liệu nằm cạnh mã, còn pipeline kiểm tra đúng phạm vi, nhóm có thể mở rộng hạ tầng mà vẫn giữ được khả năng review, tái sử dụng và vận hành nhất quán.

