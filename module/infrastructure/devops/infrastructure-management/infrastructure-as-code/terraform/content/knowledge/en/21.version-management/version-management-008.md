# Đọc hướng dẫn nâng cấp Terraform và thay đổi schema của provider

Nâng cấp Terraform hoặc provider có thể thay đổi cách cấu hình được phân tích, cách provider đọc state và những hành động Terraform đề xuất trong plan. Một thay đổi phiên bản tưởng như nhỏ có thể làm xuất hiện thuộc tính bị loại bỏ, kiểu dữ liệu mới, mặc định khác, resource cần thay thế hoặc yêu cầu chuyển đổi state. Vì vậy, cần đọc hướng dẫn nâng cấp của đúng phiên bản, kiểm tra phạm vi thay đổi và thử plan trước khi áp dụng vào môi trường dùng chung.

Trong module quản lý hạ tầng bằng Terraform và HCL, cần phân biệt phiên bản Terraform CLI với phiên bản provider. Terraform CLI cung cấp ngôn ngữ, engine lập kế hoạch và định dạng state; provider cung cấp schema cùng logic gọi API cho từng nền tảng. Hai thành phần có lịch phát hành và yêu cầu tương thích riêng, nên cần quản lý và nâng cấp có chủ đích.

## 1. Phân biệt Terraform CLI và provider version

Terraform CLI là chương trình thực thi các lệnh như init, plan, apply và state. Provider là plugin như AWS, AzureRM, Google hoặc Kubernetes provider, chịu trách nhiệm diễn giải resource/data source và giao tiếp với API tương ứng.

| Thành phần | Khai báo phiên bản | Vai trò | Ví dụ thay đổi khi nâng cấp |
|---|---|---|---|
| Terraform CLI | required_version trong block terraform | HCL language, plan engine, state handling và CLI behavior | Thay đổi cú pháp được hỗ trợ, behavior của plan, yêu cầu phiên bản tối thiểu |
| Provider | required_providers trong block terraform | Resource schema, data source và API integration | Thuộc tính bị deprecated/xóa, kiểu dữ liệu đổi, resource mới hoặc state migration |
| Module | source và version đối với module registry | Đóng gói cấu hình Terraform | Input/output thay đổi, resource address hoặc provider requirement thay đổi |

Không nên dùng một ràng buộc phiên bản để kiểm soát cả Terraform CLI và provider. required_version giới hạn Terraform CLI; version trong required_providers giới hạn provider. Module registry có quy tắc version riêng, còn module source từ Git có thể được cố định bằng tag hoặc commit.

## 2. Khai báo ràng buộc phiên bản Terraform

Block terraform có thể đặt giới hạn phiên bản CLI mà cấu hình hỗ trợ:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

Ví dụ trên cho phép Terraform từ 1.6.0 trở lên nhưng chưa chấp nhận major version 2.x. Đây là ràng buộc minh họa; dự án cần chọn mức tối thiểu dựa trên tính năng thực sự sử dụng và phiên bản đã kiểm thử.

Ràng buộc phiên bản không cài đặt Terraform CLI và cũng không tự nâng cấp runner. Nếu runner đang dùng phiên bản ngoài phạm vi, Terraform sẽ báo lỗi để người vận hành chọn binary phù hợp.

Nên đồng bộ phiên bản CLI giữa máy phát triển, CI và môi trường vận hành. Nếu mỗi runner dùng một phiên bản khác nhau, kết quả validate/plan có thể khác do thay đổi ngôn ngữ hoặc hành vi giữa các bản phát hành.

## 3. Khai báo ràng buộc phiên bản provider

Provider được khai báo trong required_providers:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Ràng buộc ~> 5.0 cho phép các bản phát hành tương thích trong nhánh 5.x theo quy tắc pessimistic constraint. Một ràng buộc hẹp hơn như ~> 5.2.0 giới hạn vào nhánh patch 5.2.x. Có thể dùng khoảng phiên bản như >= 5.0.0, < 6.0.0 hoặc ghim chính xác một bản khi dự án cần kiểm soát chặt.

| Cú pháp | Ý nghĩa |
|---|---|
| = 5.2.1 | Chỉ chấp nhận đúng phiên bản 5.2.1 |
| >= 5.0.0 | Chấp nhận 5.0.0 trở lên nếu không có giới hạn khác |
| >= 5.0.0, < 6.0.0 | Chấp nhận trong major version 5 |
| ~> 5.0 | Chấp nhận các phiên bản 5.x phù hợp quy tắc pessimistic constraint |
| ~> 5.2.0 | Chấp nhận các bản vá thuộc nhánh 5.2.x |

Tránh ràng buộc quá rộng nếu chưa có quy trình kiểm thử và review upgrade. Ràng buộc quá hẹp cũng có thể làm dự án không nhận được bản vá bảo mật hoặc sửa lỗi. Chọn phạm vi cân bằng giữa khả năng cập nhật và mức độ ổn định cần thiết.

## 4. Vai trò của .terraform.lock.hcl

Terraform tạo file .terraform.lock.hcl để ghi lại phiên bản provider đã chọn và checksum của các package provider. File này giúp các lần init tiếp theo cài đúng provider đã được chọn và xác minh package tải về.

Ví dụ một phần lock file:

~~~hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.40.0"
  constraints = "~> 5.0"
  hashes = [
    "h1:example-checksum-value",
  ]
}
~~~

Checksum trong ví dụ là minh họa, không phải giá trị hợp lệ để sử dụng. Lock file thực tế được Terraform tạo hoặc cập nhật bằng lệnh init và providers lock.

Nên commit .terraform.lock.hcl vào version control cùng cấu hình root module. Khi thành viên khác hoặc CI chạy terraform init, Terraform có thể cài cùng phiên bản provider đã khóa thay vì tự chọn bản mới nhất thỏa constraint.

Lock file không thay thế version constraint. Constraint xác định tập phiên bản được phép; lock file ghi nhận phiên bản cụ thể đã chọn trong tập đó. Lock file cũng không khóa phiên bản Terraform CLI và không phải lock file dành cho module source.

## 5. Khi nào lock file thay đổi?

Khi chạy terraform init bình thường, Terraform cố gắng giữ phiên bản provider đã khóa nếu nó vẫn thỏa constraint. Khi thay đổi version constraint hoặc cần chọn bản mới, có thể dùng:

~~~bash
terraform init -upgrade
~~~

Tùy chọn -upgrade yêu cầu Terraform xem xét phiên bản mới nhất thỏa ràng buộc cho các provider và module dependencies. Với provider, lựa chọn mới được ghi vào .terraform.lock.hcl. Vì vậy, hãy xem diff lock file như một phần của pull request, không coi đó là file sinh ra có thể bỏ qua.

Nếu chỉ muốn bổ sung checksum cho các nền tảng runner khác nhau, có thể dùng:

~~~bash
terraform providers lock -platform=linux_amd64 -platform=darwin_arm64
~~~

Lệnh trên truy vấn checksum cho các platform được chỉ định và cập nhật lock file. Chỉ khai báo các nền tảng mà nhóm thực sự cần hỗ trợ. Kiểm tra diff trước khi commit.

## 6. Đọc đúng upgrade guide của provider

Khi nâng cấp provider, hãy mở tài liệu phát hành và upgrade guide chính thức của provider đó. Chọn đúng đường nâng cấp từ phiên bản đang dùng tới phiên bản mục tiêu. Một upgrade guide có thể được tổ chức theo major version, ví dụ từ 4.x lên 5.x, hoặc theo thay đổi cụ thể trong các bản phát hành.

Khi đọc, tập trung vào:

1. Phiên bản nguồn và phiên bản đích mà hướng dẫn áp dụng.
2. Yêu cầu phiên bản Terraform CLI tối thiểu.
3. Các breaking changes và thuộc tính bị loại bỏ.
4. Thay đổi tên, kiểu hoặc cấu trúc của argument và nested block.
5. Thay đổi default, computed attribute và behavior của resource.
6. Resource/data source mới, deprecated hoặc đã bị xóa.
7. Yêu cầu migration state, import hoặc thay đổi địa chỉ resource.
8. Các lỗi đã biết, giới hạn API và bước chuẩn bị trước khi apply.

Không chỉ đọc phần release note mới nhất. Nếu nâng qua nhiều major version, cần đọc hướng dẫn của từng major version liên quan hoặc xác nhận provider có hướng dẫn nâng cấp trực tiếp được hỗ trợ. Các bước chuyển đổi trung gian có thể bắt buộc.

## 7. Phân biệt breaking change và thay đổi tương thích

Không phải mọi thay đổi provider đều buộc sửa HCL. Một bản phát hành có thể bổ sung resource mới hoặc sửa lỗi mà không ảnh hưởng cấu hình hiện có. Breaking change có thể khiến cấu hình cũ không còn hợp lệ hoặc thay đổi hành vi khi apply.

| Loại thay đổi | Ví dụ | Việc cần làm |
|---|---|---|
| Thêm resource/data source | Provider bổ sung loại tài nguyên mới | Có thể dùng khi cần; kiểm tra yêu cầu CLI và quyền API |
| Deprecated attribute | Thuộc tính cũ vẫn hoạt động nhưng có cảnh báo | Chuyển sang thuộc tính thay thế theo hướng dẫn |
| Xóa attribute/resource | Schema mới không còn chấp nhận tên cũ | Sửa HCL và kiểm tra mọi module sử dụng |
| Đổi kiểu dữ liệu | Một giá trị string chuyển sang object/list | Chuyển cấu trúc đầu vào và kiểm tra module interface |
| Đổi nested block | Block cũ đổi thành argument hoặc block mới | Sửa HCL theo schema mới |
| Đổi default hoặc computed behavior | Provider áp dụng giá trị mặc định khác | Xem plan để xác định có thay đổi tài nguyên không |
| State schema migration | Provider thay đổi cách lưu thuộc tính trong state | Kiểm tra hướng dẫn migration, backup và thử trên state copy |
| Sửa lỗi provider | Bản mới sửa cách đọc hoặc cập nhật API | Plan có thể phát hiện diff mới; review thay đổi thực tế |

Một thuộc tính bị deprecated không đồng nghĩa đã bị xóa ngay. Hãy đọc thời điểm và phiên bản loại bỏ được nêu trong hướng dẫn. Không tự suy luận thời hạn từ cảnh báo trong plan.

## 8. Schema của provider ảnh hưởng tới HCL như thế nào?

Schema mô tả những resource type, data source, argument, nested block và thuộc tính mà provider hỗ trợ. Schema cũng mô tả kiểu dữ liệu, thuộc tính bắt buộc/tùy chọn/computed và một số đặc điểm như sensitive.

Ví dụ một resource có thể khai báo:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  root_block_device {
    volume_size = 40
    volume_type = "gp3"
  }
}
~~~

Nếu phiên bản provider mới thay đổi cấu trúc nested block hoặc tên argument, cấu hình cũ có thể không còn validate. Nếu schema giữ nguyên nhưng provider thay đổi default hoặc logic API, HCL có thể vẫn hợp lệ nhưng plan cho thấy diff.

Có thể xem schema provider đã cài bằng:

~~~bash
terraform providers schema -json
~~~

Đầu ra JSON hữu ích để công cụ kiểm tra tự động đọc schema của provider hiện tại. Nó không thay thế upgrade guide, không mô tả đầy đủ mọi breaking change trong release note và không chứng minh cấu hình có thể nâng cấp an toàn.

## 9. Thay đổi schema và state migration

State chứa dữ liệu resource theo cách provider và Terraform sử dụng để nhận diện, refresh và lập kế hoạch. Khi provider thay đổi schema lưu state, provider có thể cung cấp cơ chế chuyển đổi từ state schema cũ sang schema mới.

Quá trình này thường được provider thực hiện khi Terraform đọc state hoặc refresh resource bằng phiên bản provider mới, tùy implementation và phiên bản. Một số provider có state upgrader để chuyển dữ liệu cũ; một số thay đổi có thể yêu cầu người vận hành thực hiện bước thủ công theo upgrade guide. Nếu provider không thể đọc state cũ, plan có thể thất bại trước khi tạo ra hành động.

Phân biệt hai loại thay đổi:

- **Configuration schema:** cấu trúc HCL mà Terraform chấp nhận, gồm argument, nested block và kiểu dữ liệu.
- **State schema:** cấu trúc dữ liệu đã lưu cho resource instance, gồm schema version và cách provider diễn giải thuộc tính.

HCL hợp lệ không bảo đảm state cũ tự động chuyển đổi được. Ngược lại, state có thể được provider nâng cấp nhưng HCL vẫn cần sửa vì một argument đã bị loại bỏ. Hãy xử lý cả hai lớp theo hướng dẫn chính thức.

## 10. Kiểm tra phiên bản hiện tại và dependency

Trước khi nâng cấp, ghi nhận phiên bản Terraform CLI, provider và module đang được root module sử dụng:

~~~bash
terraform version
terraform providers
~~~

terraform version hiển thị CLI và provider version đã cài trong working directory. terraform providers hiển thị provider requirements và nguồn dependency trong module tree, giúp xác định module nào yêu cầu provider nào.

Có thể tìm thêm phiên bản đã chọn trong .terraform.lock.hcl và constraint trong các block required_providers. Với module registry, kiểm tra version được khai báo trong module block; với module Git, kiểm tra ref/tag/commit được cố định.

Đừng nâng provider ở một child module riêng lẻ mà không kiểm tra yêu cầu của root module và các module còn lại. Terraform giải quyết provider version ở phạm vi root configuration; nhiều module có thể yêu cầu các constraint khác nhau và không có phiên bản nào thỏa tất cả.

## 11. Quy trình nâng cấp theo từng bước

Một quy trình an toàn có thể thực hiện như sau:

1. Xác định phiên bản Terraform CLI, provider và module hiện tại.
2. Chọn phiên bản đích dựa trên yêu cầu tính năng, sửa lỗi hoặc bảo mật.
3. Đọc upgrade guide và release note từ phiên bản đang dùng tới phiên bản đích.
4. Kiểm tra yêu cầu Terraform CLI tối thiểu và điều chỉnh required_version nếu cần.
5. Tạo nhánh thay đổi riêng, lưu trạng thái HCL và lock file hiện tại.
6. Backup state theo quy trình backend và xác minh có thể khôi phục.
7. Cập nhật version constraint trong required_providers.
8. Chạy terraform init -upgrade để chọn provider mới và cập nhật lock file.
9. Sửa HCL theo schema mới và hướng dẫn migration.
10. Chạy fmt, validate và các kiểm tra module phù hợp.
11. Tạo plan, đọc kỹ diff, replacement, destroy và thay đổi computed/default.
12. Thử trên môi trường không production trước khi triển khai production.
13. Review lock file, plan artifact và phê duyệt trước apply.
14. Sau apply, xác minh state, resource thực tế và các luồng vận hành quan trọng.

Nếu nâng cả Terraform CLI và provider, nên tách thành các thay đổi có thể review riêng khi có thể. Việc thay đổi đồng thời nhiều thành phần khiến khó xác định nguyên nhân khi validate hoặc plan thất bại.

## 12. Backup state trước khi nâng cấp

Trước một nâng cấp có thể làm thay đổi state, hãy dùng cơ chế backup phù hợp với backend. Với state mà CLI có thể truy cập, có thể xuất bản sao:

~~~bash
terraform state pull > state-before-provider-upgrade.json
~~~

File backup có thể chứa password, token, connection string và metadata nhạy cảm. Hãy lưu ở vị trí được mã hóa, giới hạn quyền đọc và không commit vào Git hoặc đưa vào log pipeline. Với remote backend, nên bật versioning hoặc snapshot theo khả năng của dịch vụ và kiểm tra quy trình restore.

Backup phải gắn với đúng backend, workspace, account và thời điểm. Một file state cũ từ workspace khác không thể dùng thay cho backup của môi trường production. Trước khi migration, cần xác định rõ cách khôi phục và người có quyền thực hiện.

## 13. Đọc plan sau khi thay đổi provider

Sau khi init với provider mới và sửa HCL, chạy:

~~~bash
terraform plan -out=provider-upgrade.tfplan
terraform show provider-upgrade.tfplan
~~~

Khi review, phân loại từng thay đổi:

- Update tại chỗ do giá trị cấu hình thay đổi.
- Replacement do thuộc tính mới hoặc schema mới yêu cầu tạo lại resource.
- Destroy/create do resource type hoặc địa chỉ thay đổi.
- Diff do default/computed behavior thay đổi trong provider.
- Giá trị unknown xuất hiện vì dependency hoặc data source được đánh giá muộn.
- Drift từ hạ tầng thực tế được phát hiện trong quá trình refresh.

Không mặc định rằng mọi diff xuất hiện sau nâng cấp đều là breaking change. Provider mới có thể sửa lỗi đọc dữ liệu hoặc trả về giá trị chính xác hơn, khiến plan phát hiện drift trước đây chưa được nhận ra. Cần đối chiếu release note, trạng thái cloud và cấu hình mong muốn để xác định nguyên nhân.

Plan artifact có thể chứa dữ liệu nhạy cảm. Bảo vệ quyền truy cập và áp dụng đúng file plan đã được review; nếu state hoặc cấu hình thay đổi khiến plan không còn hợp lệ, hãy tạo và review plan mới.

## 14. Xử lý resource bị đổi tên hoặc loại bỏ

Khi provider thay đổi resource type hoặc tổ chức module được refactor, cần phân biệt thay đổi địa chỉ Terraform với thay đổi đối tượng thực tế.

Nếu chỉ đổi địa chỉ trong cùng state nhưng vẫn là cùng resource type và đối tượng, có thể dùng moved block để Terraform biết mapping địa chỉ cũ sang mới:

~~~hcl
moved {
  from = aws_instance.web
  to   = aws_instance.application
}
~~~

Moved block không phải công cụ chuyển resource giữa provider type không tương thích hoặc thay thế state schema. Nếu provider upgrade guide yêu cầu import, state move hoặc migration riêng, hãy làm theo đúng quy trình của provider.

Khi resource type bị loại bỏ, không xóa block HCL trước khi hiểu tác động tới state. Xóa block có thể khiến Terraform đề xuất destroy resource. Nếu resource cần được thay thế bằng loại mới, cần có kế hoạch chuyển dữ liệu, import hoặc cutover phù hợp và review plan của cả hai phía.

## 15. Nâng cấp provider qua major version

Major version thường là điểm có khả năng chứa breaking change cao hơn, nhưng không nên giả định mọi major version đều có cùng mức độ ảnh hưởng. Hãy đọc upgrade guide tương ứng và nâng theo lộ trình được provider hỗ trợ.

Ví dụ, nếu dự án đang ở provider 4.x và muốn lên 6.x, có thể cần xử lý thay đổi của 5.x trước khi chuyển sang 6.x. Nếu hướng dẫn cho phép nâng trực tiếp, vẫn cần kiểm tra điều kiện migration và các bước trung gian được nêu.

Không chỉ đổi constraint từ ~> 4.0 sang ~> 6.0 rồi apply ngay. Trước hết, cập nhật HCL theo từng breaking change, chạy init -upgrade trong nhánh riêng, review lock file và plan ở môi trường thử nghiệm. Nếu một major version yêu cầu phiên bản Terraform CLI mới, cần nâng CLI theo lộ trình tương thích.

## 16. Kiểm thử và kiểm soát trong CI/CD

Pipeline nâng cấp nên tái lập được và dùng cùng dependency selection đã review:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
~~~

Các lệnh trên là bước kiểm tra cú pháp và schema mà không khởi tạo backend. Để tạo plan có state thực, hãy dùng một job hoặc working directory được cấp quyền và khởi tạo đúng backend:

~~~bash
terraform init
terraform plan -out=upgrade.tfplan
~~~

Không dùng init -backend=false như thay thế cho việc kiểm tra backend hoặc plan production. Nếu cùng working directory chuyển từ kiểm tra không backend sang plan với backend thực, hãy khởi tạo lại backend theo quy trình dự án và xác minh đúng workspace/state trước khi plan.

Các kiểm tra nên bao gồm:

- Terraform CLI version đúng required_version.
- Provider version được khóa trong .terraform.lock.hcl.
- Provider/module requirements không xung đột.
- HCL được format và validate.
- Plan không có destroy/replacement ngoài dự kiến.
- Integration test hoặc acceptance test cho resource quan trọng.
- Kiểm tra quyền IAM, endpoint, kết nối và health check sau triển khai.
- Plan artifact gắn với commit và được bảo vệ.

Khi CI chạy trên nhiều hệ điều hành hoặc kiến trúc, lock file cần có checksum cho các platform được hỗ trợ. Dùng terraform providers lock với danh sách platform rõ ràng thay vì để từng runner tự sửa lock file ngoài review.

## 17. Chiến lược rollback khi nâng cấp thất bại

Rollback provider không đơn giản chỉ là đổi version constraint về bản cũ. State có thể đã được provider mới chuyển sang schema version mới hoặc resource đã thay đổi trên cloud. Provider cũ có thể không đọc được state mới hoặc diễn giải dữ liệu khác.

Trước khi nâng cấp production, cần xác định:

1. Phiên bản provider trước đó và lock file tương ứng.
2. State backup hoặc backend version có thể khôi phục.
3. Provider cũ có đọc được state sau migration hay không.
4. Resource đã bị replacement hoặc thay đổi dữ liệu chưa.
5. Có cần restore snapshot, import hoặc thao tác chuyển state không.
6. Ai có quyền thực hiện rollback và cách kiểm tra sau phục hồi.

Nếu apply chưa diễn ra và chỉ init/plan thất bại, thường có thể quay lại constraint/lock file đã được review trước đó. Nếu đã apply và provider mới đã thay đổi state hoặc hạ tầng, cần đánh giá state và resource thực tế trước khi khôi phục. Không ghi đè state bằng backup cũ trong khi hạ tầng đã thay đổi mà chưa có kế hoạch reconcile.

## 18. Lỗi thường gặp khi nâng cấp

| Tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Terraform CLI không thỏa required_version | Runner dùng binary quá cũ hoặc quá mới so với constraint | Chọn CLI version phù hợp và đồng bộ local/CI |
| Provider không có phiên bản thỏa constraint | Constraint giữa root module và child module xung đột | Xem terraform providers và điều chỉnh constraint có chủ đích |
| Lock file báo checksum không khớp | Package khác checksum, mirror hoặc platform chưa được ghi nhận | Xác minh nguồn package, registry/mirror và dùng providers lock đúng platform |
| Unsupported argument sau upgrade | Argument đã đổi tên hoặc bị loại khỏi schema | Đọc upgrade guide và sửa HCL |
| State không thể đọc sau upgrade | Provider không hỗ trợ chuyển schema state cũ hoặc có migration cần thiết | Kiểm tra hướng dẫn state migration và thử trên bản sao state |
| Plan đề xuất replacement hàng loạt | Default/computed behavior hoặc thuộc tính ForceNew thay đổi | Phân tích từng resource, so sánh release note và thử trong môi trường riêng |
| Init thay đổi nhiều dependency | Dùng -upgrade trên toàn bộ module/provider tree | Review từng thay đổi lock file và module selection |
| Rollback provider cũ thất bại | State đã được nâng schema hoặc resource đã đổi | Xác minh khả năng tương thích state; dùng backup/restore có kế hoạch |

## 19. Thực hành tốt

Hãy coi nâng cấp Terraform và provider là một thay đổi hạ tầng có kế hoạch. Ghi nhận phiên bản hiện tại, đọc upgrade guide từ đúng phiên bản nguồn, xác định breaking change, backup state và nâng cấp trong nhánh riêng. Giữ lock file trong version control, kiểm tra schema mới và đọc plan trước khi apply.

Tách nâng cấp CLI, provider và module thành các bước review được khi có thể. Thử trên môi trường ít rủi ro trước, kiểm tra replacement/destroy và chuẩn bị rollback dựa trên state compatibility. Không giả định việc quay lại version constraint sẽ tự khôi phục state hoặc tài nguyên.

Việc quản lý phiên bản có kiểm soát giúp Terraform giữ cấu hình nhất quán giữa máy phát triển và CI/CD, đồng thời giúp nhóm hiểu rõ tác động của thay đổi schema. Khi upgrade guide, lock file, state backup và plan review được xử lý cùng nhau, việc nâng cấp provider trở nên có thể kiểm tra, giải thích và khôi phục theo quy trình.
