# Kiểm tra nguồn, phiên bản và quyền thực thi của provider hoặc module

Infrastructure as Code (IaC) phụ thuộc vào các thành phần bên ngoài để mô tả và quản lý hạ tầng. Terraform hoặc OpenTofu tải provider plugin để giao tiếp với cloud API; module cung cấp các khối cấu hình có thể tái sử dụng; các dependency khác có thể cung cấp script, template hoặc công cụ hỗ trợ. Nếu nguồn tải về không đáng tin cậy, phiên bản thay đổi ngoài dự kiến hoặc runner có quyền quá rộng, một lần plan/apply có thể trở thành đường đưa mã độc hoặc thay đổi trái phép vào hạ tầng.

Vì vậy, review IaC cần kiểm tra ba câu hỏi riêng biệt: **dependency đến từ đâu, phiên bản nào được sử dụng và mã hoặc plugin đó được chạy với quyền gì**. Việc pin phiên bản chỉ giúp kiểm soát tính lặp lại; nó không tự chứng minh nguồn phát hành an toàn. Một provider có chữ ký hợp lệ vẫn có thể có hành vi không phù hợp; một module được lấy từ repository đáng tin cậy vẫn có thể chứa lệnh provisioner hoặc gọi provider với quyền rộng.

Bài viết hướng dẫn kiểm soát nguồn, phiên bản, tính toàn vẹn và quyền thực thi của provider/module trong Terraform và OpenTofu; đồng thời xây dựng quy trình review, kiểm thử và triển khai dependency an toàn trong CI/CD.

## 1. Phân biệt provider và module

Provider và module có vai trò khác nhau, vì vậy cần đánh giá theo các rủi ro khác nhau.

**Provider** là plugin giúp Terraform/OpenTofu giao tiếp với một nền tảng hoặc dịch vụ. Ví dụ provider AWS, Azure, Google Cloud, Kubernetes hoặc DNS. CLI khởi chạy provider plugin trong quá trình làm việc. Plugin có thể đọc cấu hình, nhận credential từ môi trường và gọi API theo hành động được yêu cầu.

**Module** là tập hợp các file cấu hình Terraform được đóng gói để sử dụng lại. Module có thể tạo resource, gọi child module, khai báo data source và nhận provider configuration từ root module. Module thường không phải một plugin thực thi độc lập, nhưng cấu hình bên trong có thể yêu cầu hành vi bên ngoài thông qua provider, external data source, provisioner hoặc dependency khác.

| Thành phần | Vai trò | Rủi ro cần review |
|---|---|---|
| Provider plugin | Giao tiếp với API và quản lý resource/data source | Mã plugin, nguồn phát hành, chữ ký/checksum, credential và quyền API |
| Registry module | Tái sử dụng cấu hình IaC | Mã nguồn, phiên bản, dependency con, provisioner và provider được sử dụng |
| Git module | Lấy cấu hình từ repository | Repository owner, commit/ref, quyền truy cập và lịch sử thay đổi |
| Local module | Dùng cấu hình trong filesystem/repository | Thay đổi trong cùng repository, đường dẫn và quyền sửa |
| Provisioner | Chạy lệnh tại thời điểm tạo/cập nhật/hủy resource | Shell command, quyền OS, network access và secret |
| External data source | Chạy chương trình để trả dữ liệu cho plan | Executable được gọi, input/output, môi trường và quyền runner |

Không nên áp dụng cùng một checklist cho tất cả các loại dependency. Provider cần kiểm tra plugin binary và API permissions; module cần kiểm tra mã HCL, nguồn, dependency graph và hành vi mà cấu hình kích hoạt.

## 2. Rủi ro chuỗi cung ứng của dependency IaC

Một dependency có thể trở thành điểm xâm nhập nếu bị thay đổi hoặc bị giả mạo. Các tình huống thường gặp:

- **Typosquatting:** tên provider/module gần giống dependency phổ biến nhưng thuộc namespace khác.
- **Dependency confusion:** pipeline tải package công khai thay vì package nội bộ có cùng tên hoặc ưu tiên nguồn không đúng.
- **Repository takeover:** tài khoản hoặc repository phát hành bị chiếm quyền.
- **Release bị thay đổi:** tag hoặc branch được di chuyển tới commit khác.
- **Dependency con không đáng tin:** module được tin cậy gọi tiếp một module hoặc provider chưa được review.
- **Package bị thay thế:** binary tải về khác với package đã được kiểm tra trước đó.
- **Quyền quá rộng:** plugin hoặc lệnh trong module chạy bằng credential có thể sửa nhiều tài nguyên hơn phạm vi cần thiết.

Rủi ro không chỉ nằm ở mã độc. Một phiên bản mới có thể thay đổi default, schema hoặc hành vi resource, dẫn tới replacement, mở rộng network access hoặc thay đổi chính sách bảo mật mà reviewer không nhận ra.

Do đó, dependency cần có nguồn được phê duyệt, phiên bản có thể tái tạo, tính toàn vẹn được xác minh và quyền thực thi được giới hạn.

## 3. Khai báo nguồn provider một cách tường minh

Trong Terraform, khai báo required_providers nên chỉ rõ source address và version constraint.

Ví dụ:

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

Source address xác định namespace và tên provider. hashicorp/aws chỉ rõ provider AWS thuộc namespace HashiCorp. Không nên dựa vào tên ngắn hoặc suy đoán namespace khi có thể khai báo đầy đủ.

Với provider nội bộ, source address cần trỏ tới hostname/namespace của registry riêng theo quy ước tổ chức. Hãy xác minh hostname và namespace trong allowlist; không tự động chuyển sang registry công khai khi provider nội bộ không tìm thấy.

### Allowlist provider

Tổ chức có thể duy trì danh sách provider được phép:

| Provider | Source được phê duyệt | Phạm vi sử dụng |
|---|---|---|
| AWS | hashicorp/aws | Cloud resource thuộc AWS |
| Kubernetes | hashicorp/kubernetes | Resource trong cluster được chỉ định |
| Random | hashicorp/random | Giá trị ngẫu nhiên phục vụ cấu hình |
| Provider nội bộ | Registry private của tổ chức | API hoặc nền tảng nội bộ |

Bảng trên chỉ là ví dụ. Danh sách thật phải do platform/security owner quản lý, có quy trình yêu cầu provider mới và ghi nhận lý do sử dụng.

Kiểm tra source giúp ngăn việc vô tình tải một package cùng tên từ namespace khác. Tuy nhiên, namespace đúng chưa đủ để kết luận provider an toàn; cần xem publisher, release, signature/checksum, changelog và quyền mà plugin sẽ nhận.

## 4. Version constraint và phiên bản thực sự được cài

Version constraint trong required_providers xác định những phiên bản mà cấu hình chấp nhận. Ví dụ:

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

Constraint ~> 5.0 cho phép các phiên bản từ 5.0.0 trở lên nhưng nhỏ hơn 6.0.0. Constraint ~> 5.0.0 cho phép các phiên bản từ 5.0.0 trở lên nhưng nhỏ hơn 5.1.0. Cách chọn constraint phụ thuộc chính sách cập nhật và khả năng tương thích đã kiểm thử.

Cần phân biệt:

- **Version constraint:** phạm vi phiên bản cấu hình chấp nhận.
- **Selected version:** phiên bản được chọn khi khởi tạo dependency.
- **Lock file:** ghi lại phiên bản provider đã chọn và các checksum đã được chấp nhận.

Constraint rộng giúp nhận cập nhật tương thích trong phạm vi cho phép nhưng có thể làm lần khởi tạo đầu tiên trên hai máy chọn phiên bản khác nhau nếu không dùng lock file. Constraint quá hẹp có thể làm chậm cập nhật bảo mật. Cần kết hợp constraint với lock file và lịch nâng cấp có kiểm soát.

## 5. Dùng .terraform.lock.hcl đúng cách

Terraform tạo .terraform.lock.hcl để ghi nhận phiên bản provider được chọn và các checksum package đã được chấp nhận. File này cần được commit cùng cấu hình root module để những lần init sau có thể cài cùng phiên bản và xác minh package.

Ví dụ rút gọn:

~~~hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.XX.X"
  constraints = "~> 5.0"
  hashes = [
    "h1:...",
    "zh:..."
  ]
}
~~~

Các giá trị hash ở ví dụ chỉ mang tính minh họa. Không tự tạo hoặc sao chép hash không xác minh được.

Trong CI, có thể dùng:

~~~bash
terraform init -input=false -lockfile=readonly
~~~

Tùy chọn -lockfile=readonly yêu cầu Terraform không cập nhật lock file trong quá trình init. Nếu dependency chưa được khóa phù hợp, pipeline sẽ báo lỗi để nhóm xử lý thay đổi trong pull request.

Không xóa .terraform.lock.hcl để “sửa lỗi init” mà không xác định nguyên nhân. Không bỏ lock file khỏi version control trong một dự án cần triển khai lặp lại.

### Lock file bảo vệ điều gì?

Lock file giúp cố định phiên bản provider và kiểm tra tính toàn vẹn package theo checksum đã được tin cậy. Nó không:

- Khóa phiên bản Terraform CLI.
- Khóa phiên bản module registry.
- Khóa commit của Git module.
- Chứng minh logic provider an toàn.
- Giới hạn quyền API của provider.
- Thay thế review nguồn và chữ ký phát hành.

Vì vậy, lock file là một lớp kiểm soát dependency, không phải chứng nhận an toàn toàn diện.

## 6. Xác minh checksum và chữ ký provider

Khi cài provider từ registry, Terraform có thể kiểm tra chữ ký của package nếu publisher cung cấp cơ chế ký được hỗ trợ và kiểm tra checksum so với lock file. Người review cần chú ý thông tin publisher/fingerprint và nguồn package được xác minh.

Các nguyên tắc:

- Cài provider từ registry hoặc mirror đã được phê duyệt.
- Kiểm tra publisher và thông tin xác minh của provider.
- Đọc fingerprint/chữ ký khi khởi tạo hoặc thêm provider mới.
- Xem xét nguồn gốc checksum trước khi chấp nhận lock file.
- Commit lock file sau khi dependency được xác minh.
- Không tự thêm checksum từ một nguồn không tin cậy.
- Dùng cùng lock file cho các nền tảng CI/dev được hỗ trợ.

Một badge xác minh publisher trên registry là tín hiệu hữu ích về danh tính publisher theo cơ chế registry, nhưng không chứng minh mọi phiên bản đều không có lỗi hoặc không có hành vi độc hại. Vẫn cần review release, changelog, issue bảo mật và phạm vi quyền.

### Chuẩn bị checksum cho nhiều nền tảng

Nếu developer và CI dùng các hệ điều hành/kiến trúc khác nhau, lock file có thể cần checksum tương ứng. Terraform hỗ trợ lệnh:

~~~bash
terraform providers lock -platform=linux_amd64 -platform=windows_amd64
~~~

Chỉ thêm các nền tảng thực sự cần dùng. Sau khi cập nhật lock file, review diff và xác minh package/signature theo quy trình tổ chức. Không sửa hash thủ công để làm pipeline pass.

## 7. Nâng cấp provider có kiểm soát

Không nên để mỗi pipeline tự động nâng cấp provider theo thời điểm chạy. Một quy trình nâng cấp có thể gồm:

1. Chọn provider và phiên bản mục tiêu.
2. Đọc release notes, breaking changes và advisory bảo mật.
3. Cập nhật version constraint nếu cần.
4. Chạy terraform init -upgrade trong nhánh nâng cấp có kiểm soát.
5. Review thay đổi trong .terraform.lock.hcl.
6. Chạy fmt, validate, lint và test module.
7. Tạo plan cho các môi trường đại diện.
8. Kiểm tra replacement, default và thay đổi hành vi.
9. Merge sau review và triển khai theo từng môi trường.
10. Theo dõi lỗi sau nâng cấp và giữ phương án rollback phù hợp.

Ví dụ:

~~~bash
terraform init -upgrade
terraform providers
terraform validate
terraform plan
~~~

terraform init -upgrade có thể cập nhật lựa chọn provider trong phạm vi constraint và tải lại module theo version constraint của chúng. Lock file chỉ ghi nhận provider; module version vẫn được kiểm soát trong cấu hình module hoặc Git ref. Vì vậy, chỉ chạy trong workflow nâng cấp được review và kiểm tra cả provider lẫn module diff; CI triển khai thông thường nên dùng lock file hiện có và version/ref đã khai báo.

Không nâng cấp nhiều provider lớn cùng lúc nếu chưa có khả năng xác định provider nào gây ra thay đổi. Tách nâng cấp theo nhóm liên quan giúp điều tra và rollback dễ hơn.

## 8. Khai báo và khóa phiên bản module registry

Module từ Terraform Registry có thể khai báo source và version:

~~~hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "3.2.1"

  name = "payments"
  cidr = "10.40.0.0/16"
}
~~~

3.2.1 là phiên bản minh họa; thay bằng phiên bản đã được tổ chức kiểm tra và phê duyệt. Không dùng một phiên bản bất kỳ chỉ vì nó mới nhất.

Module registry có version constraint riêng trong block module. Cần review:

- Namespace và publisher.
- Phiên bản module.
- Source code của đúng phiên bản.
- Provider requirements của module.
- Child modules mà module gọi.
- Provisioners, external data source và các hành vi có tác động bên ngoài.
- Breaking changes và migration notes.

### Module version không nằm trong provider lock file

.terraform.lock.hcl khóa provider dependency, không phải module version. Module registry version được khai báo trong cấu hình module; Git module cần kiểm soát bằng ref/commit. Vì vậy, không thể chỉ nhìn lock file để biết toàn bộ module dependency đang dùng phiên bản nào.

Đối với module registry, dùng version cụ thể hoặc constraint hẹp theo chính sách tổ chức. Nếu dùng constraint cho phép nhiều version, hãy bảo đảm workflow cập nhật và review module được kiểm soát.

## 9. Dùng Git module với ref bất biến

Module có thể lấy từ Git repository:

~~~hcl
module "network" {
  source = "git::https://github.com/example-org/iac-modules.git//modules/network?ref=0123456789abcdef0123456789abcdef01234567"
}
~~~

Ví dụ dùng commit SHA minh họa. Trong cấu hình thực tế, thay bằng commit hash đã review trong repository đúng.

Không nên dùng branch mutable như main cho dependency production vì nội dung branch có thể thay đổi mà không cần sửa cấu hình gọi module. Tag cũng có thể bị di chuyển nếu repository cho phép; cần chính sách bảo vệ tag hoặc ưu tiên commit SHA đầy đủ.

Khi dùng Git module:

- Xác minh repository owner và URL.
- Dùng commit SHA đầy đủ hoặc ref được bảo vệ bất biến.
- Review commit diff và lịch sử.
- Xem module con và source phụ thuộc.
- Kiểm tra quyền truy cập token/SSH của runner.
- Không dùng credential cá nhân có quyền ghi repository cho CI.
- Ghi nhận commit module trong artifact hoặc deployment metadata.

Một ref bất biến giúp tái tạo đúng mã nguồn, nhưng không tự chứng minh commit đó an toàn. Phải review code và nguồn phát hành trước khi chấp thuận.

## 10. Module local và ranh giới tin cậy trong repository

Module local thường được tham chiếu bằng đường dẫn:

~~~hcl
module "compute" {
  source = "./modules/compute"
}
~~~

Local module không có version registry riêng. Phiên bản của nó gắn với commit của repository chứa root module và module con. Khi pull request sửa cả root và local module, reviewer cần xem toàn bộ diff có ảnh hưởng tới dependency đó.

Một số quy tắc:

- Không dùng path trỏ tới thư mục không được kiểm soát trên runner.
- Không mount thư mục có secret hoặc source ngoài phạm vi cần thiết.
- Review thay đổi trong module local cùng với root configuration.
- Ghi nhận commit repository đã triển khai.
- Tách module có vòng đời phát hành độc lập sang repository/registry riêng khi cần.
- Không giả định local module an toàn chỉ vì nó nằm cùng repository.

Nếu module được lấy từ thư mục được ghi bởi một job khác, cần bảo đảm job đó là nguồn tin cậy và nội dung không thể bị thay đổi giữa lúc review và apply.

## 11. Kiểm tra dependency bắc cầu

Một module có thể gọi nhiều module con và yêu cầu nhiều provider. Chỉ review module ở cấp cao nhất là chưa đủ.

Ví dụ dependency graph:

~~~mermaid
flowchart TD
    A["Root configuration"] --> B["Network module"]
    A --> C["Application module"]
    C --> D["Database module"]
    C --> E["Monitoring module"]
    B --> F["AWS provider"]
    D --> F
    E --> G["Monitoring provider"]
~~~

Cần lập danh sách dependency bắc cầu:

- Module trực tiếp và module con.
- Provider được yêu cầu ở từng module.
- Source registry, Git hoặc local path.
- Version constraint/ref.
- Provider alias và cách truyền provider.
- Provisioner/external program.
- Script được gọi trong quá trình plan/apply.
- Dependency không còn dùng hoặc có thể loại bỏ.

Dùng các lệnh hỗ trợ kiểm tra:

~~~bash
terraform providers
terraform init -lockfile=readonly
~~~

terraform providers hiển thị provider requirements theo cấu hình/module tree. Lệnh này giúp review dependency provider nhưng không phải công cụ kiểm kê đầy đủ mọi module source, commit hoặc hành vi runtime. Cần kiểm tra source và version trong cấu hình module cùng với dependency graph của repository.

## 12. Kiểm tra hành vi thực thi trong module

Module thường là HCL, nhưng cấu hình bên trong có thể kích hoạt lệnh hoặc chương trình. Các điểm cần tìm trong code review:

- local-exec và remote-exec provisioner.
- external data source.
- Provider có thể chạy lệnh hoặc gọi API bên ngoài.
- Script được tham chiếu từ file() hoặc template.
- Module gọi chương trình thông qua provider đặc thù.
- Lệnh shell dùng biến môi trường hoặc credential.
- URL tải binary hoặc script trong quá trình triển khai.

Ví dụ provisioner:

~~~hcl
resource "terraform_data" "bootstrap" {
  provisioner "local-exec" {
    command = "./scripts/bootstrap.sh"
  }
}
~~~

Lệnh trên chạy trên máy thực thi Terraform khi resource được tạo theo điều kiện của provisioner. Nếu CI runner có quyền đọc secret, ghi repository hoặc quản trị cloud, script có thể thừa hưởng các quyền đó.

Provisioner thường khó dự đoán và quản lý hơn resource native. Chỉ dùng khi có lý do rõ ràng; ưu tiên cơ chế cấu hình có thể khai báo và kiểm thử. Nếu buộc phải dùng, review script, pin dependency, giới hạn quyền và log.

### External data source

External data source chạy một chương trình bên ngoài để trả dữ liệu cho Terraform. Nó có thể được gọi trong quá trình plan khi cần đọc dữ liệu. Vì vậy, không nên cho rằng chỉ apply mới có thể chạy mã từ dependency.

Cần kiểm tra chương trình được gọi, đường dẫn, input, output, môi trường và network access. Không dùng external program tải lệnh từ URL không cố định hoặc thực thi dữ liệu không được xác minh.

## 13. Quyền thực thi của provider plugin

Provider plugin chạy dưới tiến trình Terraform/OpenTofu và thường kế thừa quyền của tài khoản OS đang chạy CLI hoặc runner. Provider cũng nhận cấu hình và credential mà pipeline cung cấp để gọi API.

Điều đó có nghĩa provider có thể có khả năng:

- Đọc biến môi trường và file mà process được phép truy cập.
- Gọi API bằng credential được cấu hình.
- Đọc dữ liệu từ các resource/data source.
- Tạo, cập nhật hoặc xóa resource theo quyền IAM/API.
- Truy cập network mà runner được phép sử dụng.

Không nên chạy provider không được phê duyệt trên máy cá nhân hoặc runner có quyền quản trị rộng. Một plugin không đáng tin có thể tận dụng quyền của process để đọc file, lấy credential hoặc gửi dữ liệu ra ngoài.

Cần phân biệt quyền OS và quyền cloud API:

- Quyền OS quyết định plugin có thể đọc file, chạy process và truy cập network nào.
- Quyền cloud API quyết định plugin có thể thực hiện hành động nào trên tài nguyên.
- Quyền backend quyết định CLI có thể đọc hoặc ghi state hay không.

Giới hạn cả ba lớp thay vì chỉ giới hạn IAM.

## 14. Phân quyền cloud theo giai đoạn và phạm vi

Dùng danh tính riêng cho môi trường và pipeline khi có thể:

| Giai đoạn | Quyền cần thiết | Kiểm soát |
|---|---|---|
| Validate/static scan | Đọc repository | Không cấp cloud credential nếu không cần |
| Plan | Đọc state và truy vấn API cần cho refresh/data source | Read role hẹp, backend lock quyền tối thiểu |
| Apply | Tạo/sửa/xóa resource trong phạm vi được giao | Write role riêng, approval và protected environment |
| Cleanup | Thu hồi resource lab đã xác định | Role giới hạn account, tag, resource scope và thời hạn |
| Module release | Đọc/ghi registry hoặc repository phát hành | Chỉ release identity được phép publish |

Plan không phải lúc nào cũng chỉ cần quyền đọc tuyệt đối: backend locking có thể cần thao tác ghi lock; một số API hoặc provider có hành vi phụ trợ riêng. Hãy xác định quyền thật sự theo backend và provider thay vì cấp role admin mặc định.

Không dùng credential có quyền ghi production cho pull request từ fork hoặc nguồn chưa tin cậy. Runner xử lý mã chưa tin cậy không được truy cập secrets hoặc token có khả năng triển khai.

## 15. Dùng OIDC hoặc credential ngắn hạn

Nếu nền tảng cloud và CI hỗ trợ, ưu tiên identity federation/OIDC để cấp credential ngắn hạn cho job. Điều này giảm nhu cầu lưu access key dài hạn trong CI variables hoặc repository.

Các nguyên tắc:

- Ràng buộc trust policy với repository, organization, branch hoặc protected environment phù hợp.
- Giới hạn audience và subject claim.
- Cấp role theo giai đoạn plan/apply.
- Đặt thời hạn session ngắn phù hợp thời gian job.
- Không ghi token hoặc credential vào log.
- Thu hồi quyền hoặc session khi phát hiện pipeline bị xâm nhập.
- Không dùng token của developer cá nhân làm credential mặc định cho pipeline.

OIDC chỉ giải quyết cách cấp danh tính; nó không tự giới hạn quyền. Role được assume vẫn cần policy tối thiểu theo resource, action, account và region.

## 16. Cô lập runner và kiểm soát môi trường thực thi

Runner là ranh giới bảo mật quan trọng vì provider, script và provisioner chạy trong môi trường đó.

Nên áp dụng:

- Runner ephemeral hoặc được tái tạo sau job nhạy cảm.
- Tài khoản OS không có quyền quản trị không cần thiết.
- Workspace chỉ chứa source và artifact cần thiết.
- Không mount thư mục home hoặc credential store của người dùng.
- Không mount Docker socket hoặc host filesystem rộng nếu không cần.
- Giới hạn outbound network tới registry, cloud API và endpoint cần thiết.
- Tách runner cho pull request không tin cậy và runner apply production.
- Pin image/toolchain theo digest hoặc phiên bản đã kiểm tra.
- Xóa file plan, state export và secret tạm sau job theo chính sách.
- Thu thập log/audit mà không ghi nội dung nhạy cảm.

Nếu runner được tái sử dụng giữa nhiều repository hoặc nhóm, một job độc hại có thể để lại file, process hoặc credential cho job tiếp theo. Runner cô lập và ngắn hạn giảm rủi ro lưu sót.

## 17. Kiểm soát nguồn module/provider riêng tư

Registry hoặc mirror nội bộ giúp tổ chức kiểm soát nguồn dependency và phân phối package đã được phê duyệt.

Một quy trình private registry nên có:

- Namespace rõ ràng theo tổ chức.
- Quyền publish tách khỏi quyền consume.
- Review trước release.
- Phiên bản bất biến hoặc chính sách cấm ghi đè version.
- Audit log cho publish/download.
- Quy trình thu hồi phiên bản có lỗ hổng.
- Metadata về source commit, build và publisher.
- Kiểm soát token của runner chỉ đọc dependency khi cần.

Với provider mirror, cần xác định mirror là nguồn tin cậy, kiểm soát ai có quyền thêm package và bảo vệ metadata/checksum. Mirror giúp giảm tải và giới hạn nguồn tải nhưng không tự làm package an toàn.

Không cấu hình fallback tự do từ private registry sang public registry cho package nội bộ nếu có nguy cơ dependency confusion. Quy tắc nguồn cần rõ ràng và được kiểm tra trong CI.

## 18. Review release và provenance

Trước khi chấp thuận provider/module mới hoặc phiên bản mới, review:

- Publisher/repository có đúng owner không?
- Release có được ký hoặc có provenance/attestation không?
- Commit phát hành có khớp source đã review không?
- Changelog có thay đổi quyền, API hoặc default không?
- Có advisory/CVE hoặc issue bảo mật liên quan không?
- Dependency bắc cầu có thay đổi không?
- Có script hoặc provisioner mới không?
- Có yêu cầu quyền API rộng hơn không?
- Có thay đổi resource replacement hoặc migration không?
- Có test cho phiên bản mới không?

Provenance hoặc attestation có thể giúp liên kết artifact với quy trình build và source commit khi dự án hỗ trợ. Nếu không có, ghi nhận giới hạn và tăng mức review thủ công. Không nên tự tuyên bố package an toàn chỉ vì có checksum; checksum chỉ chứng minh nội dung khớp với giá trị tham chiếu đã tin cậy.

## 19. Tích hợp kiểm tra dependency vào CI/CD

Một pipeline kiểm soát dependency có thể gồm:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Kiểm tra source và version"]
    B --> C["Init với lock file readonly"]
    C --> D["Kiểm tra provider/module tree"]
    D --> E["Static scan và review scripts"]
    E --> F["Validate và module tests"]
    F --> G["Plan với quyền đọc hạn chế"]
    G --> H["Policy và plan review"]
    H --> I{"Được phê duyệt?"}
    I -->|Không| J["Dừng và yêu cầu sửa"]
    I -->|Có| K["Apply bằng identity riêng"]
    K --> L["Audit và post-deploy verification"]
~~~

Các bước đề xuất:

1. Kiểm tra source address của provider.
2. Kiểm tra module registry version hoặc Git commit ref.
3. Xác nhận lock file có trong repository và không tự thay đổi ngoài ý muốn.
4. Chạy init với lock file readonly.
5. Liệt kê provider requirements.
6. Quét module và script có hành vi thực thi.
7. Chạy format, validate và test.
8. Tạo plan bằng quyền đọc phù hợp.
9. Chạy policy và review hành động.
10. Apply bằng identity có quyền ghi riêng sau approval.
11. Ghi lại commit, provider version, module ref và toolchain version.

Ví dụ lệnh cơ bản:

~~~bash
terraform init -input=false -lockfile=readonly
terraform providers
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
~~~

Lệnh plan có thể chạy provider plugin, data source và external program theo cấu hình. Vì vậy, bước này vẫn phải chạy trên runner tin cậy/cô lập với credential tối thiểu.

## 20. Kiểm tra bằng policy và static analysis

Có thể bổ sung policy để ngăn dependency không được phép:

- Chỉ chấp nhận provider source trong allowlist.
- Từ chối Git module dùng branch mutable trong production.
- Yêu cầu module registry version cụ thể.
- Bắt buộc .terraform.lock.hcl được commit.
- Từ chối local-exec hoặc remote-exec nếu chưa có ngoại lệ.
- Cảnh báo external data source hoặc provider không được phê duyệt.
- Yêu cầu review bổ sung khi thay provider major version.
- Kiểm tra IAM policy và role có quyền quá rộng.

Static scanner có thể phát hiện một số mẫu cấu hình rủi ro, nhưng không chứng minh module không có hành vi độc hại. Cần review source và test trong môi trường cô lập.

Ngoại lệ cần có resource/repository cụ thể, lý do, owner, approver, biện pháp bù trừ và ngày hết hạn. Không tạo allowlist rộng cho toàn bộ namespace chỉ để tránh xử lý từng dependency mới.

## 21. Xử lý khi phát hiện dependency bị xâm phạm

Nếu provider/module bị nghi ngờ hoặc có advisory nghiêm trọng:

1. Xác định repository, version, commit và pipeline đã dùng dependency.
2. Tạm dừng pipeline có thể tải hoặc thực thi phiên bản bị ảnh hưởng.
3. Bảo toàn log, plan artifact và metadata cần cho điều tra.
4. Xác định runner, credential và account có thể bị truy cập.
5. Thu hồi hoặc xoay credential nếu có khả năng bị lộ.
6. Kiểm tra audit log cloud và registry/repository.
7. Xác định tài nguyên đã bị thay đổi hoặc tạo thêm.
8. Chuyển sang phiên bản hoặc nguồn đã được xác minh.
9. Cập nhật lock file/module ref trong pull request được review.
10. Chạy plan mới, kiểm tra drift và phục hồi tài nguyên nếu cần.
11. Ghi nhận phạm vi ảnh hưởng và bài học.

Không chỉ nâng version rồi tiếp tục apply. Nếu plugin đã chạy với credential rộng, cần đánh giá khả năng credential hoặc state đã bị truy cập. Nếu mã độc có thể đã thay đổi cloud resource, cần kiểm tra trạng thái thực tế và audit trail.

## 22. Ví dụ review dependency trong pull request

Giả sử một pull request thay đổi:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

module "network" {
  source = "git::https://github.com/example-org/iac-modules.git//modules/network?ref=main"
}
~~~

Reviewer cần nhận ra hai thay đổi khác nhau:

- Provider constraint chuyển sang major version mới, có thể có breaking changes và lock file cần được cập nhật có chủ đích.
- Module Git dùng branch main có thể thay đổi theo thời gian, khiến lần init sau tải nội dung khác dù source string không đổi.

Một cách review an toàn hơn là chọn provider version đã kiểm thử, cập nhật lock file trong cùng pull request, đổi Git ref sang commit SHA đã review, đọc diff module và chạy test/plan trên môi trường sandbox.

## 23. Checklist kiểm tra provider/module

**Nguồn**

- [ ] Provider source address có namespace/hostname đầy đủ và nằm trong allowlist.
- [ ] Module registry, Git hoặc local path thuộc nguồn được phê duyệt.
- [ ] Publisher/repository owner đã được xác minh.
- [ ] Không có dependency confusion hoặc fallback nguồn không mong muốn.
- [ ] Dependency bắc cầu đã được kiểm tra.

**Phiên bản và tính toàn vẹn**

- [ ] Provider version constraint phù hợp chính sách.
- [ ] .terraform.lock.hcl được commit và review.
- [ ] CI dùng -lockfile=readonly khi triển khai thông thường.
- [ ] Module registry version được khai báo rõ.
- [ ] Git module dùng commit/ref bất biến đã kiểm tra.
- [ ] Checksum/signature/provenance được xác minh theo khả năng nguồn.
- [ ] Nâng cấp có changelog, test và plan.

**Quyền thực thi**

- [ ] Provider plugin chỉ chạy trên runner tin cậy/cô lập.
- [ ] Module không có provisioner hoặc external program không được review.
- [ ] Plan và apply dùng identity phù hợp, có quyền tối thiểu.
- [ ] Pull request không tin cậy không nhận production secrets.
- [ ] Runner không có quyền OS/network rộng không cần thiết.
- [ ] Credential ngắn hạn và audit log được dùng khi có thể.

**Vận hành**

- [ ] Toolchain và runner image được kiểm soát phiên bản.
- [ ] Dependency metadata gắn với commit/deployment.
- [ ] Có quy trình thu hồi dependency bị xâm phạm.
- [ ] Ngoại lệ có owner, approver và thời hạn.

## 24. Những lỗi thường gặp

**Chỉ pin version constraint mà không commit lock file.** Hai lần init có thể chọn provider version khác nhau trong phạm vi constraint. Commit .terraform.lock.hcl và dùng readonly trong CI.

**Cho rằng lock file khóa module.** Lock file Terraform theo dõi provider, không khóa module registry/Git version. Khai báo module version hoặc commit ref riêng.

**Dùng branch mutable cho module production.** Nội dung có thể thay đổi mà không đổi cấu hình. Dùng commit SHA hoặc tag có chính sách bất biến và được xác minh.

**Tin publisher badge là đủ.** Badge chỉ hỗ trợ xác minh danh tính theo registry. Vẫn phải review release, code, permission và security advisory.

**Coi module là dữ liệu thuần túy không có hành vi.** Provisioner hoặc external data source có thể chạy chương trình. Kiểm tra mọi lệnh và executable được gọi.

**Chỉ giới hạn IAM mà bỏ qua quyền OS của runner.** Provider hoặc script có thể đọc file và biến môi trường mà process được phép truy cập. Cô lập runner và giới hạn filesystem/network.

**Cấp cloud admin cho plan job.** Mã chưa tin cậy có thể chạy trong plan. Dùng quyền đọc hẹp, không cấp apply credential cho pull request không tin cậy.

**Chạy init upgrade trong mọi pipeline.** Dependency có thể thay đổi tự động và không qua review. Chỉ upgrade trong workflow riêng có kiểm thử.

**Dùng private registry nhưng ai cũng có quyền publish.** Nguồn nội bộ vẫn có thể bị xâm phạm. Tách quyền publish/consume, audit và bảo vệ version.

**Chỉ scan root module.** Module con và provider bắc cầu có thể đưa dependency khác vào. Kiểm tra toàn bộ dependency graph.

**Không có quy trình phản ứng khi dependency bị xâm phạm.** Nâng version đơn thuần có thể bỏ sót credential hoặc resource đã bị tác động. Kiểm tra audit, xoay secret và xác minh hạ tầng.

## 25. Ghi nhớ

Provider và module là một phần của chuỗi cung ứng IaC. Hãy xác minh source address, publisher và repository; khóa provider bằng version constraint cùng .terraform.lock.hcl; khóa module registry bằng version và Git module bằng ref bất biến; kiểm tra checksum/chữ ký/provenance khi nguồn hỗ trợ; đồng thời review dependency bắc cầu.

Provider plugin chạy trong môi trường thực thi của Terraform và có thể dùng credential được cấp cho process. Module có thể kích hoạt lệnh bên ngoài qua provisioner hoặc external data source. Vì vậy, cần cô lập runner, giới hạn quyền OS/network, tách identity plan/apply, bảo vệ secrets và không cấp quyền production cho mã chưa tin cậy.

Một dependency chỉ nên được đưa vào pipeline khi tổ chức biết nó đến từ đâu, nội dung nào sẽ được tải và quyền nào nó có thể sử dụng. Kết hợp kiểm soát nguồn, phiên bản, tính toàn vẹn, review mã và least privilege giúp triển khai lặp lại mà vẫn giữ được ranh giới bảo mật.
