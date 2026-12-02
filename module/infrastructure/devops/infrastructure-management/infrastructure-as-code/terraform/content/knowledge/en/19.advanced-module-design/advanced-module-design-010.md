# Phân phối module nội bộ với quy tắc sở hữu và chất lượng rõ ràng

## 1. Vì sao cần quy trình phân phối module nội bộ?

Khi nhiều nhóm cùng dùng Terraform, các module dùng chung trở thành một phần quan trọng của nền tảng hạ tầng. Một module mạng, database, logging hoặc workload có thể được gọi từ nhiều root module và nhiều môi trường. Nếu mỗi nhóm tự sao chép cấu hình, các bản sao dần khác nhau về bảo mật, tags, provider constraints, cách đặt tên và quy trình vận hành.

Phân phối module nội bộ giúp tổ chức duy trì một cách triển khai nhất quán. Nhóm nền tảng phát triển và phát hành module; nhóm ứng dụng chọn phiên bản phù hợp và sử dụng thông qua một giao diện được công bố.

Một quy trình phân phối đáng tin cậy cần giải quyết đồng thời bốn vấn đề:

- **Nguồn đáng tin cậy:** người dùng biết module đến từ repository hoặc registry nào và phiên bản nào.
- **Quyền sở hữu rõ ràng:** có nhóm chịu trách nhiệm review, phát hành, hỗ trợ và xử lý sự cố.
- **Chất lượng có thể kiểm tra:** mỗi thay đổi đi qua các bước format, validate, test, plan và policy phù hợp.
- **Vòng đời minh bạch:** phiên bản được quản lý, thay đổi phá vỡ tương thích được công bố và phiên bản cũ có lộ trình ngừng hỗ trợ.

Một module nội bộ không chỉ là một thư mục HCL. Nó là một sản phẩm kỹ thuật có người dùng, giao diện, lịch phát hành, chính sách bảo mật và trách nhiệm vận hành.

## 2. Phân biệt module source và nơi lưu Terraform state

Module source xác định nơi Terraform tải mã cấu hình của module. State backend xác định nơi Terraform lưu trạng thái các resource trong một lần chạy.

Hai khái niệm này có liên quan trong quy trình triển khai nhưng có mục đích khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Module source | Cung cấp mã HCL để root module gọi | Private Registry, Git repository, đường dẫn local |
| Module version | Xác định phiên bản mã module được dùng | `1.4.2`, Git tag `v1.4.2` |
| Root module | Điểm bắt đầu của một lần chạy Terraform | Repository triển khai môi trường production |
| Backend | Lưu state và hỗ trợ locking theo khả năng backend | S3, HCP Terraform, Azure Blob |
| Provider | Gọi API của nền tảng để quản lý resource | AWS, Azure, Google Cloud provider |

Một module được phân phối từ private registry vẫn không tự tạo backend riêng. Khi được gọi như child module, nó tham gia state và dependency graph của root module. Nếu cần state độc lập, cần một root module hoặc một lần chạy Terraform riêng.

Không dùng module registry để giải quyết bài toán phân quyền state. Cũng không dùng việc tách state để thay thế quản lý source/version của module.

## 3. Chọn kênh phân phối phù hợp

Terraform hỗ trợ nhiều loại module source. Với module nội bộ, hai cách thường gặp là private registry và Git repository.

| Tiêu chí | Private Registry | Git repository |
|---|---|---|
| Cách tham chiếu | Registry address và version | Git URL và ref |
| Khám phá module | Có thể duyệt module trong registry | Dựa vào repository catalog hoặc tài liệu nội bộ |
| Version constraint | Hỗ trợ argument `version` cho module registry | Dùng `ref` trong source URL |
| Quyền truy cập | Theo tổ chức, project hoặc registry token | Theo quyền repository và credential Git |
| Metadata | Có thể công bố provider, version và tài liệu | Nhóm tự duy trì release notes và catalog |
| Phù hợp | Nhiều nhóm tiêu thụ module theo phiên bản phát hành | Nhóm muốn kiểm soát trực tiếp repository hoặc đang xây dựng quy trình đơn giản |

Có thể dùng đường dẫn local trong giai đoạn phát triển hoặc trong monorepo:

~~~hcl
module "network" {
  source = "./modules/network"
}
~~~

Đường dẫn local tiện cho phát triển nhưng không phải cơ chế phát hành phiên bản độc lập. Người gọi cần có mã module tại đúng đường dẫn trong repository.

Với tổ chức có nhiều nhóm tiêu thụ, private registry thường cung cấp trải nghiệm khám phá và version rõ ràng hơn. Git source vẫn hữu ích khi module được phát triển cùng repository triển khai hoặc khi tổ chức có quy trình review/release dựa trên Git.

Không nên chọn kênh chỉ theo sự tiện lợi của người phát triển. Hãy cân nhắc quyền truy cập, khả năng audit, versioning, khả năng tái tạo và chi phí vận hành lâu dài.

## 4. Phân phối qua private registry

Private Registry cho Terraform cho phép tổ chức công bố module để các root module khác sử dụng bằng địa chỉ nguồn có cấu trúc.

Một module trong private registry thường được tham chiếu theo dạng:

~~~hcl
module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = "1.4.2"

  name     = "application"
  vpc_cidr = "10.180.0.0/16"
}
~~~

Địa chỉ trên minh họa hostname Terraform Cloud/Enterprise, tổ chức, tên module và provider. Tên tổ chức và module phải tồn tại trong registry tương ứng, còn version phải là phiên bản đã được phát hành.

Với private registry tự quản hoặc dịch vụ tương thích Terraform Registry Protocol, hostname và cấu trúc source address sẽ theo cấu hình của registry đó.

Một quy trình publish thường gồm:

1. Chuẩn bị repository module với cấu trúc và tài liệu rõ ràng.
2. Tạo tag phát hành theo chính sách version.
3. Đăng ký hoặc publish module trong private registry.
4. Registry đọc metadata và source theo cơ chế của nền tảng.
5. Người dùng chọn version đã phát hành trong root module.
6. CI/CD tải module và chạy các bước kiểm tra/triển khai.

Private registry giúp người dùng nhìn thấy các version có sẵn, nhưng không thay thế review mã nguồn, kiểm thử, quyền truy cập hoặc quy trình phê duyệt release.

## 5. Phân phối qua Git với ref cố định

Module có thể được tải trực tiếp từ Git repository:

~~~hcl
module "network" {
  source = "git::https://git.example.internal/platform/terraform-modules.git//modules/network?ref=v1.4.2"
}
~~~

Phần `//modules/network` chỉ ra thư mục con trong repository. `ref` chọn tag, branch hoặc commit mà Terraform sẽ lấy.

Với triển khai cần tái tạo, nên dùng tag phát hành bất biến theo chính sách hoặc commit SHA cụ thể. Tránh dùng branch phát triển như `main` hoặc `develop` trong production vì nội dung branch có thể thay đổi giữa hai lần init.

Ví dụ dùng commit SHA:

~~~hcl
module "network" {
  source = "git::https://git.example.internal/platform/terraform-modules.git//modules/network?ref=0123456789abcdef0123456789abcdef01234567"
}
~~~

Khi ref thay đổi, người dùng cần chạy `terraform init -upgrade` hoặc quy trình init phù hợp để tải source mới. Sau đó phải review thay đổi module và chạy plan.

Module source từ Git không được khóa bằng `.terraform.lock.hcl` theo cơ chế provider lock. Vì vậy, tổ chức cần quản lý ref, tag, commit, release notes và quyền ghi tag rõ ràng.

## 6. Thiết kế repository module nội bộ

Một repository có thể chứa một module hoặc nhiều module liên quan. Dù chọn mô hình nào, cấu trúc cần giúp người dùng nhận diện nhanh module, tài liệu, ví dụ và chính sách release.

Ví dụ repository nhiều module:

~~~text
terraform-modules/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   ├── versions.tf
│   │   └── README.md
│   ├── storage/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   └── README.md
│   └── application/
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       └── README.md
├── examples/
│   ├── network-basic/
│   └── storage-encrypted/
├── tests/
├── CHANGELOG.md
├── CONTRIBUTING.md
└── README.md
~~~

Đây là một cách tổ chức tham khảo. Terraform không yêu cầu repository phải có các thư mục `examples`, `tests` hay tệp `CHANGELOG.md`; chúng là cấu trúc hỗ trợ cộng tác và phát hành.

Với repository nhiều module, cần xác định module nào được phát hành độc lập. Nếu mỗi module có lịch và version riêng, nên dùng quy tắc tag và release rõ ràng cho từng module. Nếu toàn repository phát hành như một sản phẩm, cần công bố rằng thay đổi ở một module có thể đi cùng version repository.

Không nên tạo cấu trúc quá phức tạp khi chỉ có một module nhỏ. Điều quan trọng là người dùng tìm được source, cách gọi, input/output, ví dụ và người chịu trách nhiệm.

## 7. Xác định ownership cho từng module

Mỗi module nội bộ cần một nhóm hoặc cá nhân chịu trách nhiệm chính. Ownership phải đủ rõ để người dùng biết gửi câu hỏi, báo lỗi hoặc đề xuất thay đổi ở đâu.

Một mô hình ownership có thể gồm:

| Vai trò | Trách nhiệm |
|---|---|
| Module owner | Quyết định hướng phát triển, giao diện và chính sách hỗ trợ |
| Maintainer | Review PR, xử lý issue và duy trì chất lượng |
| Release manager | Chuẩn bị version, changelog và phát hành |
| Security reviewer | Đánh giá thay đổi có tác động đến quyền, secret hoặc bề mặt tấn công |
| Consumer team | Sử dụng module, phản hồi lỗi và kiểm thử nâng cấp |

Một người có thể đảm nhiệm nhiều vai trò ở nhóm nhỏ. Tuy nhiên, với module quan trọng, nên có ít nhất một người thay thế để việc review và phát hành không phụ thuộc vào một cá nhân duy nhất.

Ownership cần được ghi trong repository hoặc catalog nội bộ, ví dụ:

- Tên nhóm chịu trách nhiệm.
- Kênh liên hệ hoặc hệ thống issue.
- Phạm vi module được sở hữu.
- SLA hoặc kỳ vọng phản hồi nếu tổ chức có quy định.
- Người phê duyệt release.
- Quy trình escalation khi có lỗ hổng hoặc lỗi production.

Không dùng tên cá nhân làm ranh giới sở hữu duy nhất nếu tổ chức có thay đổi nhân sự thường xuyên. Nhóm hoặc vai trò bền vững giúp ownership tiếp tục tồn tại khi người phụ trách thay đổi.

## 8. Dùng CODEOWNERS và bảo vệ nhánh

Nếu repository dùng GitHub hoặc nền tảng Git có cơ chế tương đương, có thể dùng tệp `CODEOWNERS` để gán người hoặc nhóm review theo đường dẫn.

Ví dụ:

~~~text
/modules/network/      @platform-network
/modules/storage/      @platform-storage
/modules/application/  @platform-runtime
/examples/             @platform-infra
~~~

Đây là ví dụ cú pháp theo GitHub CODEOWNERS; cú pháp và hành vi có thể khác trên nền tảng Git khác. Nhóm cần bảo đảm tên team tồn tại và có quyền truy cập repository.

CODEOWNERS chỉ xác định reviewer/owner theo đường dẫn. Để biến ownership thành kiểm soát thực tế, cần kết hợp branch protection hoặc ruleset:

- Yêu cầu pull request thay vì push trực tiếp vào nhánh phát hành.
- Yêu cầu approval từ code owner.
- Yêu cầu CI checks bắt buộc thành công.
- Hạn chế force push và xóa tag/branch phát hành.
- Yêu cầu review lại khi commit mới thay đổi sau approval.
- Bảo vệ môi trường release và quyền publish registry.

Không nên chỉ tạo CODEOWNERS rồi cho phép mọi người bypass review. Quyền quản trị bypass cần được giới hạn và audit.

## 9. Định nghĩa tiêu chuẩn chất lượng module

Chất lượng module không chỉ là HCL hợp lệ. Module cần đáp ứng các tiêu chuẩn về giao diện, an toàn, khả năng tái sử dụng và vận hành.

**Cấu hình và tương thích**

- Có `required_providers` với source address và version constraint rõ ràng.
- Có `required_version` phù hợp với tính năng sử dụng.
- Input có type, description và validation cần thiết.
- Output được đặt tên rõ và chỉ công bố dữ liệu cần dùng.
- Không hard-code region, account, credentials hoặc môi trường nếu caller cần quyết định.

**Bảo mật**

- Không lưu secret trong source, ví dụ, test fixture hoặc log.
- Có cấu hình encryption, access control và network boundary phù hợp với chức năng.
- Không cấp quyền provider vượt nhu cầu module.
- Không xuất dữ liệu nhạy cảm không cần thiết.
- Kiểm tra các thay đổi IAM, firewall, public access và encryption kỹ lưỡng.

**Khả năng vận hành**

- Có ví dụ sử dụng tối thiểu.
- Có hướng dẫn nâng cấp và thay đổi phá vỡ tương thích.
- Có output phục vụ module gọi mà không buộc caller tham chiếu resource nội bộ.
- Có hướng dẫn về state migration khi refactor địa chỉ.
- Có người sở hữu và quy trình hỗ trợ.

**Khả năng kiểm tra**

- Format và validate thành công.
- Unit hoặc module tests phù hợp.
- Integration test ở môi trường sandbox khi cần.
- Policy checks cho các cấu hình quan trọng.
- Plan review để phát hiện replace/delete ngoài dự kiến.

Các tiêu chuẩn nên được công bố trước để contributor biết điều kiện cần đạt trước khi module được phát hành.

## 10. Quality gates trong pull request

Mỗi thay đổi module nên đi qua các quality gate có mục đích rõ ràng. Một pipeline tham khảo:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Format check"]
    B --> C["Validate"]
    C --> D["Static analysis / security checks"]
    D --> E["Module tests"]
    E --> F["Example plan"]
    F --> G["Owner review"]
    G --> H{"Tất cả đạt?"}
    H -->|Không| I["Yêu cầu sửa đổi"]
    H -->|Có| J["Merge"]
    J --> K["Release pipeline"]
~~~

Các bước có thể gồm:

1. **Format:** kiểm tra định dạng HCL bằng `terraform fmt -check -recursive`.
2. **Init:** tải provider/module dependency theo lock và cấu hình test.
3. **Validate:** kiểm tra cú pháp và cấu trúc bằng `terraform validate`.
4. **Static analysis:** kiểm tra các quy tắc về cấu hình, bảo mật và conventions.
5. **Tests:** kiểm tra input, output và hành vi module.
6. **Example plan:** tạo plan trong môi trường không production để đánh giá resource changes.
7. **Owner review:** maintainer và code owner xem thay đổi giao diện, bảo mật và compatibility.
8. **Policy gate:** yêu cầu approval bổ sung với thay đổi nhạy cảm.

Không phải mọi module đều cần một môi trường cloud thật cho mọi PR. Có thể kết hợp validate, mock/test framework và sandbox integration tùy rủi ro. Nhưng module quản lý IAM, network public hoặc database production cần kiểm tra sâu hơn module chỉ tạo tags hoặc một resource đơn giản.

## 11. Kiểm thử module theo nhiều cấp độ

Kiểm thử module nên phản ánh cách người dùng thực sự gọi module.

### Kiểm tra tĩnh

Các lệnh cơ bản:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
~~~

`-backend=false` có thể phù hợp trong job kiểm tra cấu hình không cần kết nối backend. Cần bảo đảm provider/module dependencies vẫn được khởi tạo phù hợp với môi trường test.

Static analysis có thể phát hiện một số cấu hình nguy hiểm như security group mở rộng, bucket public hoặc encryption bị tắt. Kết quả cần được review theo ngữ cảnh, vì không phải mọi rule đều áp dụng giống nhau cho mọi module.

### Kiểm thử giao diện

Kiểm tra các trường hợp:

- Input hợp lệ tối thiểu.
- Input tùy chọn.
- Input thiếu hoặc sai kiểu.
- Giá trị ngoài phạm vi.
- Khóa trùng hoặc tên không hợp lệ.
- Output có đúng shape và ý nghĩa.
- Sensitive output được xử lý phù hợp.

### Kiểm thử hành vi

Dùng Terraform test framework hoặc môi trường sandbox phù hợp với phiên bản Terraform và provider. Kiểm tra resource được tạo đúng, dependency đúng và thay đổi input không tạo thao tác ngoài dự kiến.

Với module có khả năng thay thế hoặc xóa dữ liệu, cần kiểm tra plan và điều kiện an toàn trước khi thực hiện integration test. Không dùng tài khoản production cho test tự động thông thường.

### Kiểm thử tương thích

Khi module hỗ trợ nhiều phiên bản provider hoặc Terraform, kiểm tra các phiên bản trong phạm vi đã công bố. Không nhất thiết chạy mọi tổ hợp nếu chi phí quá lớn; có thể chọn ma trận đại diện và kiểm tra đầy đủ trước release lớn.

## 12. Quản lý version bằng Semantic Versioning

Module nội bộ nên có version rõ ràng để người dùng quyết định khi nào nâng cấp. Một quy ước phổ biến là Semantic Versioning:

~~~text
MAJOR.MINOR.PATCH
~~~

- **MAJOR:** thay đổi phá vỡ tương thích, ví dụ xóa input hoặc đổi output khiến caller cũ không còn chạy.
- **MINOR:** thêm tính năng tương thích ngược, ví dụ thêm input tùy chọn hoặc output mới.
- **PATCH:** sửa lỗi hoặc cải thiện nhỏ không làm thay đổi giao diện theo cách phá vỡ tương thích.

Ví dụ:

| Phiên bản | Thay đổi |
|---|---|
| 1.2.0 | Phát hành tính năng subnet mới qua input tùy chọn |
| 1.2.1 | Sửa lỗi tags mà không đổi giao diện |
| 2.0.0 | Đổi cấu trúc input bắt buộc và loại bỏ output cũ |

Semantic Versioning là quy ước quản lý kỳ vọng. Nhóm cần định nghĩa rõ thế nào là breaking change đối với module, kể cả thay đổi hành vi mặc định có thể gây replace resource.

Không nên phát hành cùng version cho nội dung khác nhau. Tag release cần được bảo vệ để không bị di chuyển hoặc ghi đè sau khi người dùng đã tham chiếu.

## 13. Ghi changelog và công bố thay đổi

Mỗi release nên có changelog để consumer hiểu điều gì thay đổi và cần làm gì khi nâng cấp.

Một mục changelog có thể chia thành:

- Added: input/output hoặc khả năng mới.
- Changed: thay đổi hành vi hoặc default.
- Fixed: sửa lỗi.
- Deprecated: thành phần sẽ bị loại bỏ trong phiên bản tương lai.
- Breaking changes: thay đổi yêu cầu điều chỉnh caller hoặc migration.

Ví dụ:

~~~markdown
## 2.0.0 - 2026-11-30

### Breaking changes
- Đổi input `subnet_ids` thành object `subnets`.
- Xóa output `legacy_subnet_id`; sử dụng `private_subnet_ids`.

### Added
- Hỗ trợ map subnet theo khóa logic.

### Migration
- Cập nhật module call theo schema input mới.
- Review plan để xác nhận địa chỉ resource không bị thay đổi ngoài dự kiến.
~~~

Changelog không nên chỉ liệt kê commit message. Nó cần giải thích tác động đối với người gọi, đặc biệt khi thay đổi có thể làm Terraform đề xuất replace hoặc destroy resource.

Với thay đổi lớn, nên có migration guide riêng và ví dụ trước/sau. Nếu cần state migration, hãy ghi rõ moved blocks hoặc thao tác cần thiết, cùng điều kiện backup và review.

## 14. Quy trình release module

Một release pipeline có thể thực hiện:

1. Xác định commit đã merge và được owner chấp thuận.
2. Kiểm tra quality gates cuối cùng.
3. Xác nhận version mới tuân theo chính sách.
4. Cập nhật changelog và tài liệu.
5. Tạo tag release bất biến theo quy trình.
6. Publish module vào private registry hoặc công bố Git tag.
7. Xác minh registry hiển thị đúng version và source.
8. Chạy một consumer smoke test với version vừa phát hành.
9. Công bố release notes và hướng dẫn nâng cấp.
10. Lưu audit record về commit, tag, pipeline và người phê duyệt.

Không nên publish từ một working tree chưa review hoặc tag trỏ đến commit chưa qua CI. Release pipeline nên chạy bằng danh tính có quyền publish module nhưng không mặc định có quyền triển khai production.

Với private registry, việc publish có thể được kích hoạt bằng tag hoặc thao tác từ giao diện/API tùy nền tảng. Với Git source, việc tạo tag và bảo vệ tag là một phần quan trọng của release.

## 15. Pin version khi tiêu thụ module

Root module nên chọn version cụ thể hoặc một phạm vi version được kiểm soát. Với registry module:

~~~hcl
module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = "~> 1.4"

  name     = "application"
  vpc_cidr = "10.190.0.0/16"
}
~~~

Constraint `~> 1.4` cho phép các phiên bản tương thích theo quy tắc pessimistic constraint, thường là từ 1.4.0 trở lên nhưng nhỏ hơn 2.0.0. Nếu cần cố định chính xác một bản, có thể dùng `version = "1.4.2"`.

Với Git source, dùng tag hoặc commit trong query `ref`. Không dùng argument `version` cho Git source như thể đó là registry module.

Khi nâng cấp:

1. Đọc changelog và migration guide.
2. Xác nhận version nằm trong constraint.
3. Chạy `terraform init -upgrade` nếu cần tải version mới.
4. Review source module đã tải.
5. Chạy validate và plan.
6. Kiểm tra replace/delete, thay đổi IAM/network và output.
7. Apply theo quy trình phê duyệt của môi trường.

Module source/version là một phần của cấu hình triển khai. Thay đổi version có thể thay đổi graph và hành vi resource, nên cần được review như một thay đổi hạ tầng thực sự.

## 16. Quản lý breaking change và deprecation

Không phải thay đổi nào cũng có thể thêm vào mà vẫn tương thích ngược. Khi cần thay đổi phá vỡ giao diện, hãy có lộ trình rõ:

1. Xác định input/output hoặc hành vi sẽ bị thay đổi.
2. Đánh dấu deprecated nếu có thể duy trì tạm thời.
3. Công bố phiên bản dự kiến loại bỏ.
4. Cung cấp cách thay thế.
5. Viết migration guide và ví dụ.
6. Phát hành major version khi thay đổi được áp dụng.
7. Duy trì hỗ trợ version cũ trong thời gian đã công bố nếu có khả năng.

Ví dụ, module có output `subnet_id` đơn lẻ nhưng sau đó cần hỗ trợ nhiều subnet. Có thể thêm output mới `subnet_ids`, đánh dấu output cũ deprecated trong tài liệu và chỉ xóa ở major release sau khi consumer có thời gian nâng cấp.

Với thay đổi địa chỉ resource bên trong module, cần đánh giá state migration. Moved block có thể giúp Terraform chuyển địa chỉ trong state; nhưng không thay thế việc kiểm tra resource thực tế và plan.

Không nên phát hành major version chỉ vì muốn làm sạch mã nếu không có breaking change thực sự. Ngược lại, không nên phát hành patch khi thay đổi default có thể làm resource production bị thay thế.

## 17. Bảo mật chuỗi cung ứng module

Module Terraform có thể tạo quyền IAM, mở cổng mạng, tạo bucket, database hoặc thay đổi hạ tầng quan trọng. Vì vậy, nguồn module cần được bảo vệ như mã triển khai có quyền cao.

Một số biện pháp:

- Giới hạn quyền ghi repository và quyền tạo tag release.
- Yêu cầu review từ code owner.
- Bảo vệ branch và tag phát hành.
- Dùng CI runner được quản lý và giới hạn credential.
- Kiểm tra dependency provider và module source.
- Pin Git source theo ref bất biến hoặc commit cụ thể.
- Quét secret trong repository và artifact.
- Kiểm tra cấu hình bằng policy/security scanner phù hợp.
- Lưu audit record về commit và pipeline đã phát hành.
- Bảo vệ token publish registry và rotate khi cần.

Terraform provider lock file `.terraform.lock.hcl` ghi nhận provider selection và checksum; nó không khóa module source theo cùng cơ chế provider lock. Do đó, kiểm soát module version/ref và bảo vệ release artifact cần được thực hiện riêng.

Nếu tổ chức ký tag hoặc tạo provenance/attestation cho release, hãy công bố cách consumer xác minh chữ ký và nguồn gốc. Terraform không tự động thay thế hệ thống xác minh chữ ký artifact của tổ chức; đây là lớp kiểm soát bổ sung trong chuỗi cung ứng.

## 18. Quy tắc ownership cho thay đổi nhạy cảm

Một số thay đổi module có rủi ro cao hơn thay đổi thông thường. Có thể định nghĩa review bổ sung cho:

- IAM policy, role trust và quyền assume role.
- Security group, network ACL, route và public endpoint.
- Encryption, key management và secret handling.
- Database deletion, backup, retention và replication.
- Bucket public access hoặc lifecycle xóa dữ liệu.
- Lifecycle rules có thể chặn destroy hoặc thay đổi replace order.
- Provider version và module source.
- State migration hoặc thay đổi địa chỉ resource.

Ví dụ, thay đổi mở ingress từ một CIDR nội bộ sang `0.0.0.0/0` nên yêu cầu security owner review. Thay đổi database retention hoặc deletion protection nên yêu cầu data/platform owner review.

Có thể quy định số approval hoặc nhóm reviewer theo mức rủi ro. Các quy tắc này cần được tự động hóa ở branch protection/policy khi nền tảng hỗ trợ, thay vì chỉ ghi trong tài liệu.

Không nên biến mọi thay đổi thành quy trình phê duyệt nặng nề giống nhau. Mục tiêu là tăng mức kiểm soát ở những điểm có thể gây ảnh hưởng lớn.

## 19. Hỗ trợ consumer và quản lý issue

Module nội bộ chỉ hữu ích khi người dùng biết cách tìm tài liệu và nhận hỗ trợ.

Một catalog module nên cung cấp:

- Tên module và mục đích.
- Source address.
- Phiên bản hiện hành và các phiên bản được hỗ trợ.
- Owner và kênh liên hệ.
- Link README, examples và changelog.
- Provider requirements.
- Yêu cầu quyền và giả định môi trường.
- Hướng dẫn nâng cấp và deprecation.
- Trạng thái hỗ trợ hoặc bảo trì.

Khi nhận issue, maintainer nên phân loại:

- Lỗi module.
- Sai cách truyền input hoặc gọi module.
- Không tương thích provider/Terraform version.
- Vấn đề credential/backend của consumer.
- Hành vi provider hoặc nền tảng cloud.
- Yêu cầu tính năng hoặc thay đổi giao diện.

Ghi lại version module, Terraform version, provider version và phần plan đã được làm sạch khi cần điều tra. Không yêu cầu consumer gửi state hoặc saved plan nguyên vẹn qua kênh không bảo mật vì chúng có thể chứa secret.

Nếu có sự cố bảo mật, dùng quy trình báo cáo riêng, hạn chế công bố chi tiết cho đến khi đã có biện pháp khắc phục và hướng dẫn consumer.

## 20. Ngừng hỗ trợ một module

Khi module không còn phù hợp, cần có kế hoạch decommission thay vì xóa repository hoặc registry entry đột ngột.

Quy trình có thể gồm:

1. Xác định các consumer đang dùng module và version nào.
2. Chọn module thay thế hoặc phương án chuyển đổi.
3. Công bố thời gian deprecation và ngày kết thúc hỗ trợ.
4. Cung cấp migration guide.
5. Giữ lại source và release metadata cần thiết trong thời gian chuyển đổi.
6. Theo dõi consumer đã nâng cấp.
7. Thu hồi quyền publish và credential không còn dùng.
8. Lưu audit và tài liệu cần thiết theo chính sách tổ chức.

Xóa một version khỏi registry có thể làm các root module cũ không còn tải được khi init lại. Vì vậy, cần cân nhắc khả năng tái tạo deployment và quy định lưu giữ release. Nếu có lỗ hổng nghiêm trọng, có thể cần chặn sử dụng version hoặc thu hồi quyền theo chính sách khẩn cấp; quyết định cần được truyền đạt rõ.

Không nên xóa module chỉ vì không có hoạt động gần đây nếu vẫn còn hệ thống đang phụ thuộc. Hãy xác minh consumer trước khi kết thúc hỗ trợ.

## 21. Ví dụ quy trình đóng góp và phát hành

Một thay đổi module mạng có thể đi qua quy trình sau:

~~~mermaid
flowchart TD
    A["Contributor tạo branch"] --> B["Sửa module và ví dụ"]
    B --> C["Mở pull request"]
    C --> D["Format / validate / tests"]
    D --> E["Security và policy checks"]
    E --> F["Code owner review"]
    F --> G{"Đạt yêu cầu?"}
    G -->|Không| H["Sửa và chạy lại checks"]
    H --> D
    G -->|Có| I["Merge"]
    I --> J["Tạo version và changelog"]
    J --> K["Publish private registry hoặc Git tag"]
    K --> L["Consumer smoke test"]
    L --> M["Thông báo release"]
~~~

Trong ví dụ:

- Contributor không tự quyết định bỏ qua owner review.
- CI checks xác minh cấu hình và các ví dụ.
- Security owner tham gia khi thay đổi có tác động nhạy cảm.
- Release pipeline tạo tag từ commit đã merge.
- Consumer smoke test xác minh module có thể được tải và gọi theo giao diện đã công bố.

Mỗi bước cần có log hoặc audit record đủ để truy lại commit, version, người review và pipeline đã tạo release.

## 22. Những lỗi thường gặp khi phân phối module

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng branch thay đổi liên tục trong production | Hai lần init có thể tải nội dung khác nhau | Pin tag hoặc commit bất biến |
| Không có owner rõ ràng | PR và sự cố không có người chịu trách nhiệm | Ghi ownership và CODEOWNERS |
| Publish trước khi test | Module lỗi đến nhiều consumer | Bắt buộc quality gates trước release |
| Dùng lại version đã phát hành | Consumer không biết source có thay đổi | Không di chuyển tag; phát hành version mới |
| Chỉ có README sơ sài | Người dùng hiểu sai input/output | Công bố ví dụ, defaults, requirements và migration |
| Changelog không nêu breaking change | Consumer nâng cấp gây replace hoặc lỗi | Ghi rõ tác động và hướng dẫn migration |
| Nhầm lock file provider với module lock | Module source không được pin như mong đợi | Quản lý registry version hoặc Git ref riêng |
| Credential publish quá rộng | Token bị lộ có thể ảnh hưởng nhiều module | Dùng token scope hẹp, ngắn hạn và audit |
| Không kiểm tra consumer | Release có thể tải được nhưng giao diện không dùng được | Thêm smoke test với root module mẫu |
| Xóa module cũ quá sớm | Root module cũ không init được | Có deprecation và migration window |

## 23. Checklist phát hành module nội bộ

**Ownership và governance**

- Có module owner và maintainer được công bố.
- Có CODEOWNERS hoặc cơ chế review tương đương.
- Có branch/tag protection.
- Có quy tắc review cho thay đổi nhạy cảm.
- Có kênh issue và escalation.

**Chất lượng**

- HCL được format và validate.
- Input/output có type, description và validation phù hợp.
- Có examples và tests.
- Có static/security/policy checks theo rủi ro.
- Có consumer smoke test cho release quan trọng.

**Version và phân phối**

- Source address được công bố rõ.
- Version tuân theo chính sách.
- Tag/release không bị ghi đè.
- Changelog và migration guide đầy đủ.
- Private registry hoặc Git access được kiểm tra.
- Consumer biết version nào được hỗ trợ.

**Bảo mật và vận hành**

- Không có secret trong source hoặc artifact.
- Token publish được giới hạn quyền.
- Provider/module dependencies được review.
- Có audit trail cho release.
- Có quy trình xử lý vulnerability.
- Có deprecation và decommission plan.

## 24. Ghi nhớ

Phân phối module nội bộ cần một nguồn source đáng tin cậy, version có thể tái tạo, ownership rõ ràng và quality gates trước khi phát hành. Private registry giúp công bố module theo version; Git source phù hợp khi nhóm quản lý trực tiếp repository, nhưng cần pin ref bất biến. Module source không được khóa bằng `.terraform.lock.hcl` theo cơ chế provider lock, nên version/ref cần được quản lý riêng.

Hãy công bố module owner, dùng CODEOWNERS và branch protection, kiểm tra format/validate/test/security/plan, ghi changelog và migration guide, rồi phát hành từ commit đã được review. Với module đang được nhiều nhóm sử dụng, cần theo dõi consumer, hỗ trợ nâng cấp và deprecation có lộ trình. Những quy tắc này biến module HCL thành sản phẩm nền tảng có chất lượng, quyền sở hữu và vòng đời minh bạch.
