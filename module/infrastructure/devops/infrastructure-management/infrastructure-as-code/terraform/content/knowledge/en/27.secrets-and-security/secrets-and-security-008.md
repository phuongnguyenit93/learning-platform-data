# Đánh giá mã module, provider và script bên ngoài trước khi thực thi

Terraform dùng HCL để mô tả hạ tầng, nhưng cấu hình còn phụ thuộc vào module, provider và các chương trình bên ngoài. Khi khởi tạo dự án, Terraform tải module và cài provider từ những nguồn được khai báo. Trong quá trình plan, provider được khởi chạy để đọc API; data source có thể truy vấn dịch vụ bên ngoài; external data source có thể chạy chương trình cục bộ. Khi apply, provisioner như local-exec hoặc remote-exec có thể thực thi lệnh trên runner hoặc máy đích.

Trước khi sử dụng dependency bên ngoài, nhóm cần xác minh nguồn gốc, phiên bản, dependency bắc cầu, nội dung mã và quyền mà thành phần đó có thể sử dụng. Một module có vẻ nhỏ vẫn có thể kéo theo module con, provider hoặc script khác. Một pipeline plan có thể đã khởi chạy provider và truy vấn API dù chưa tạo tài nguyên nào.

Bài này hướng dẫn cách xác minh module/provider, khóa phiên bản, kiểm tra dependency, nhận diện điểm thực thi mã, review script, bảo vệ credential và chạy Terraform trong môi trường cô lập. Mục tiêu là đưa mã hạ tầng và công cụ bên ngoài vào quy trình triển khai có thể kiểm chứng.

## 1. Xác định bề mặt rủi ro của dự án Terraform

Trước khi review, hãy lập danh sách những thành phần có thể được tải, khởi chạy hoặc cấp quyền truy cập:

| Thành phần | Thời điểm có thể hoạt động | Rủi ro cần xem xét |
| --- | --- | --- |
| Terraform module | Khi init tải source; nội dung được phân tích và dùng trong plan/apply | Source không rõ nguồn, module lồng nhau, data source và resource ngoài dự kiến |
| Provider plugin | Được Terraform khởi chạy trong plan/apply và thao tác cần provider | Binary độc hại, quyền API rộng, truy cập file hoặc mạng của runner |
| Data source | Thường được đọc trong plan/refresh khi dữ liệu đã sẵn sàng | Gọi API, truy cập dữ liệu nhạy cảm hoặc chạy chương trình bên ngoài |
| External data source | Chương trình được chỉ định chạy khi Terraform đọc data source | Thực thi chương trình cục bộ ngay trong quá trình plan |
| Provisioner | Thường chạy khi apply tạo hoặc hủy resource tùy loại provisioner | Thực thi shell trên runner hoặc máy đích |
| Script do module gọi | Theo thời điểm và cách gọi của provisioner/data source | Shell injection, tải mã động, lộ secret, xóa hoặc sửa file |
| Backend và credential | Khi Terraform kết nối state/backend và provider | Lộ state, token hoặc quyền truy cập vượt phạm vi |

HCL có tính khai báo, nhưng provider là chương trình thực thi và một số cấu hình có thể gọi công cụ ngoài. Không nên đánh đồng việc đọc file .tf với việc chạy shell; hãy xác định chính xác thành phần nào được khởi chạy và ở bước nào.

## 2. Hiểu ranh giới giữa init, plan và apply

Các lệnh Terraform có tác động khác nhau:

- `terraform init` tải module và cài provider theo cấu hình. Đây là bước tiếp nhận dependency từ bên ngoài; cần xác minh source và phiên bản trước khi dùng trong môi trường có credential.
- `terraform plan` khởi chạy provider để refresh resource, đọc data source và tính toán kế hoạch. External data source có thể chạy chương trình bên ngoài ở bước này.
- `terraform apply` thực hiện hành động tạo, cập nhật hoặc xóa tài nguyên từ xa. Provisioner có thể chạy lệnh trong quá trình này.
- `terraform validate` kiểm tra cấu trúc và tính hợp lệ của cấu hình sau khi khởi tạo phù hợp; quá trình này có thể cần nạp schema từ provider plugin. Nó không chứng minh dependency đáng tin cậy hoặc script an toàn.
- `terraform fmt` chuẩn hóa định dạng HCL; nó không phải công cụ đánh giá bảo mật.

Một plan không đồng nghĩa với thao tác chỉ đọc hoàn toàn. Provider và data source có thể truy cập API, đọc metadata hoặc thực thi chương trình bên ngoài. Hãy chạy plan của mã chưa được tin cậy trong runner cô lập với credential hạn chế.

## 3. Xác minh nguồn module

Module có thể đến từ Terraform Registry, private registry, Git repository hoặc đường dẫn cục bộ. Mỗi nguồn cần cách xác minh phù hợp:

- Registry công khai: kiểm tra namespace, tên module, publisher, tài liệu, lịch sử phiên bản và source repository được công bố.
- Private registry: xác nhận hostname, tổ chức sở hữu, quyền publish và quy trình review nội bộ.
- Git: kiểm tra tổ chức/repository, quyền truy cập, lịch sử commit, tag và nội dung tại revision được tham chiếu.
- Local path: kiểm tra thư mục thực tế, các file được include và thay đổi trong cùng repository.

Không chỉ tin tên module giống với một dự án phổ biến. Tên gần giống, namespace tương tự hoặc repository fork có thể dẫn đến mã khác. Đối chiếu source address với danh sách dependency được phê duyệt của tổ chức.

Ví dụ module Registry:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "= 5.8.1"
}
```

Version constraint chính xác giúp xác định phiên bản module mong muốn. Trước khi dùng, vẫn cần review source và dependency mà phiên bản đó yêu cầu.

## 4. Pin module vào phiên bản hoặc revision bất biến

Module Registry có thể dùng thuộc tính `version`. Với môi trường triển khai quan trọng, pin một phiên bản cụ thể giúp tránh tự động nhận thay đổi mới chỉ vì nhà phát hành phát hành version tiếp theo.

Module lấy từ Git có thể tham chiếu một commit SHA đầy đủ:

```hcl
module "compute" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/compute?ref=7d2c4a1f9b6e8d3c5a0f1234567890abcdef1234"
}
```

SHA chỉ minh họa định dạng; dự án phải thay bằng commit đã được xác minh. Tham chiếu branch như `main` hoặc tag có thể bị di chuyển theo chính sách repository. Commit SHA bất biến giúp reviewer xác định chính xác nội dung module đã được lấy.

Không giả định `.terraform.lock.hcl` khóa phiên bản module. Dependency lock file của Terraform theo dõi provider package; module Registry/Git cần được quản lý bằng version constraint hoặc revision trong source.

## 5. Kiểm tra module lồng nhau và dependency bắc cầu

Một module có thể gọi module khác. Vì vậy, review riêng thư mục module cấp cao chưa đủ. Cần theo dõi cây dependency:

```hcl
module "application" {
  source  = "example-org/application/aws"
  version = "2.4.0"
}
```

Trong module application có thể tồn tại các module call khác, provider requirements, data source hoặc provisioner. Hãy kiểm tra:

- Tất cả module source được khai báo trực tiếp và gián tiếp.
- Phiên bản hoặc revision của từng module.
- Provider source và version constraint mà các module yêu cầu.
- Script, template và file được tham chiếu qua `path.module`.
- Module có quyền tạo IAM role, policy, key, network rule hoặc resource công khai.
- Thay đổi hành vi giữa phiên bản hiện tại và phiên bản sắp nâng cấp.

Không chỉ đọc README hoặc ví dụ. Hãy kiểm tra mã thực tế mà Terraform sẽ tải và dùng. Một module có thể thay đổi hành vi trong phiên bản mới dù giao diện input/output gần như giữ nguyên.

## 6. Xác minh provider source và publisher

Provider là plugin thực thi, thường chạy như một tiến trình riêng do Terraform khởi chạy. Provider có thể sử dụng credential mà runner cung cấp để gọi API của cloud hoặc hệ thống bên ngoài.

Khai báo source rõ ràng:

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

Khi review provider:

- Xác nhận source address đầy đủ, ví dụ `registry.terraform.io/hashicorp/aws`.
- Kiểm tra namespace/publisher và kênh phân phối.
- Đọc tài liệu, release notes và các thay đổi có ảnh hưởng tới quyền hoặc hành vi.
- Xác nhận provider version tương thích với các module trong cây dependency.
- Ưu tiên registry hoặc mirror nội bộ đã được tổ chức phê duyệt.
- Kiểm tra thông tin chữ ký/provenance nếu nguồn phân phối cung cấp.

Không dùng provider chỉ vì tên local trong HCL trông quen thuộc. Source address mới là thông tin xác định plugin được tải.

## 7. Pin provider và review dependency lock file

Version constraint giới hạn các phiên bản được phép; `.terraform.lock.hcl` ghi nhận phiên bản provider cụ thể đã được chọn và checksum để xác minh package.

Ví dụ constraint chính xác:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 5.86.0"
    }
  }
}
```

Với dự án cho phép một khoảng version, lock file vẫn cần được commit để các máy và pipeline dùng cùng lựa chọn provider. Khi nâng cấp, dùng quy trình có chủ đích, review diff version/hash và chạy kiểm tra phù hợp.

Checksum trong lock file giúp phát hiện package không khớp với package đã ghi nhận. Nó không chứng minh provider có hành vi an toàn; độ tin cậy ban đầu còn phụ thuộc publisher, registry, chữ ký và quy trình review.

Không sửa checksum thủ công để vượt qua lỗi cài đặt. Nếu checksum khác dự kiến, xác minh source và package trước khi cập nhật lock file.

## 8. Nhận diện các điểm thực thi trong HCL

Khi review cấu hình, tìm các khối và thuộc tính có thể gọi chương trình hoặc tạo quyền truy cập:

| Cấu trúc | Điều cần xem xét |
| --- | --- |
| `provisioner "local-exec"` | Shell command chạy trên máy thực thi Terraform |
| `provisioner "remote-exec"` | Command chạy trên máy từ xa qua kết nối được cấu hình |
| `provisioner "file"` | File được sao chép tới máy đích; xem nguồn và nội dung file |
| `data "external"` | Chương trình cục bộ được chạy để cung cấp dữ liệu cho Terraform |
| `data` của provider bên thứ ba | Provider có thể gọi API hoặc dịch vụ khác |
| `provider` configuration | Credential, endpoint, assume role, proxy và quyền |
| `null_resource` hoặc `terraform_data` kết hợp provisioner | Tác vụ phụ thuộc lifecycle có thể chạy shell |

Một data source thông thường không mặc định chạy shell, nhưng provider của nó vẫn là plugin có thể gọi API. External data source là trường hợp đặc biệt vì cấu hình chỉ định một chương trình để chạy.

## 9. Đánh giá local-exec provisioner

`local-exec` chạy command trên máy đang thực thi Terraform, thường là workstation hoặc CI runner. Lệnh có thể truy cập file, biến môi trường, credential và mạng mà tiến trình Terraform được cấp.

Ví dụ:

```hcl
resource "terraform_data" "bootstrap" {
  provisioner "local-exec" {
    command     = "bash scripts/bootstrap.sh"
    interpreter = ["/usr/bin/env", "bash"]
    working_dir = path.module

    environment = {
      DEPLOY_ENV = var.environment
    }
  }
}
```

Khi review, xác định script thực tế được gọi, nội dung script, interpreter, working directory, quyền file và dependency bên trong script. Không dừng ở dòng command vì hành vi thực tế nằm trong file được gọi.

Tránh ghép input không tin cậy trực tiếp vào chuỗi shell. Đặc biệt chú ý giá trị từ variable, output, tag hoặc dữ liệu API có thể chứa ký tự điều khiển shell. Nếu có thể, dùng provider/resource chuyên dụng thay provisioner. HashiCorp khuyến nghị xem provisioner là giải pháp cuối cùng vì Terraform không thể mô hình hóa đầy đủ hành vi và kết quả của lệnh tùy ý.

Ví dụ dùng `terraform_data` cần Terraform 1.4.0 trở lên. Provisioner gắn với resource chỉ chạy theo lifecycle của resource; ví dụ này minh họa điểm thực thi khi resource được tạo.

## 10. Đánh giá remote-exec và file provisioner

`remote-exec` chạy lệnh trên máy từ xa, thường qua SSH hoặc WinRM; `file` sao chép file từ máy chạy Terraform sang máy đích. Các provisioner này có thể tác động trực tiếp lên hệ điều hành và ứng dụng.

Trước khi chấp thuận, kiểm tra:

- Máy đích có đúng hostname/IP và môi trường không.
- Credential SSH/WinRM có quyền tối thiểu và thời hạn phù hợp không.
- Script có tải mã mới từ Internet hoặc nguồn không được pin không.
- Lệnh có sửa firewall, user, service, package hoặc file hệ thống không.
- Có bước backup, rollback và kiểm tra kết quả không.
- File được sao chép có chứa secret hoặc private key không.

Không để private key hoặc password trong HCL, source repository, command argument hay plan output. Dùng secret manager hoặc cơ chế xác thực ngắn hạn được tổ chức phê duyệt.

## 11. Đánh giá external data source

External provider cho phép gọi một chương trình bên ngoài để truy vấn dữ liệu. Chương trình được khai báo trong `program` và có thể chạy khi Terraform đọc data source, thường trong plan/refresh nếu các input đã biết.

Ví dụ:

Khai báo provider external trong root module:

```hcl
terraform {
  required_providers {
    external = {
      source  = "hashicorp/external"
      version = "~> 2.3"
    }
  }
}
```

```hcl
data "external" "image_metadata" {
  program = [
    "python3",
    "${path.module}/scripts/read_image_metadata.py"
  ]

  query = {
    image_id = var.image_id
  }
}
```

Review cả executable và script được chỉ định. Khai báo provider external trong required_providers và pin phiên bản của nó; dùng đường dẫn dựa trên path.module để xác định script ổn định dù runner có working directory khác. Kiểm tra script có đọc file credential, gọi metadata service, gửi dữ liệu ra ngoài, ghi file hoặc chạy lệnh tiếp theo hay không. Cũng cần xem dữ liệu trả về có được dùng trong resource quan trọng không.

External data source nên là chương trình truy vấn nhỏ, có đầu vào/đầu ra xác định, không tạo side effect. Nếu script sửa hạ tầng hoặc triển khai phần mềm, hãy dùng cơ chế triển khai chuyên dụng có trạng thái và lifecycle rõ ràng.

## 12. Review script shell trước khi thực thi

Đọc toàn bộ script được gọi trực tiếp hoặc gián tiếp. Với shell script, kiểm tra:

- Shebang và interpreter thực tế.
- Cách xử lý tham số, khoảng trắng, ký tự đặc biệt và giá trị rỗng.
- Lệnh tải file, giải nén, cài package hoặc chạy executable.
- Nguồn URL, phiên bản và checksum của artifact được tải.
- Quyền `sudo`, thay đổi user/group và quyền file.
- Lệnh xóa, ghi đè, di chuyển hoặc thay đổi thư mục.
- Lệnh sửa firewall, route, DNS, service hoặc user account.
- Xử lý lỗi, exit code, retry, timeout và cleanup.
- Log có vô tình in secret hoặc token không.

Các mẫu như `curl ... | sh`, `wget ... -O- | bash`, `eval`, `Invoke-Expression`, `base64 -d | sh`, `sudo`, `rm -rf` hoặc shell command được ghép từ input động cần được xem xét kỹ. Chúng không tự động chứng minh mã độc, nhưng có thể che giấu hành vi tải và chạy mã, thực thi chuỗi không an toàn hoặc xóa dữ liệu.

Với script PowerShell, chú ý `Invoke-Expression`, tải script từ URL thay đổi, thay đổi execution policy và lệnh xóa đệ quy. Với Python/Node, kiểm tra package cài thêm, subprocess, truy cập file và kết nối mạng.

## 13. Xác minh artifact và dependency của script

Script có thể gọi thêm executable, package manager, container image hoặc binary tải về lúc chạy. Đây là dependency bắc cầu cần review như module/provider.

Nên:

- Pin package vào phiên bản xác định.
- Dùng lock file của package manager nếu hệ sinh thái hỗ trợ.
- Pin container image bằng digest thay vì tag có thể thay đổi.
- Tải artifact từ registry hoặc repository được phê duyệt.
- Xác minh checksum/chữ ký theo nguồn tin cậy.
- Tránh tải script từ branch mặc định hoặc URL không có revision cố định.
- Ghi nhận phiên bản công cụ cần thiết để tái lập kết quả.

Không coi việc một script chạy thành công là bằng chứng source đáng tin cậy. Mã có thể hoạt động đúng trong một lần chạy nhưng thay đổi nội dung ở lần tải sau.

## 14. Tìm dấu hiệu truy cập credential và dữ liệu nhạy cảm

Khi đọc module và script, chú ý các đường dẫn và biến môi trường có thể chứa credential:

- `~/.aws/credentials`, `~/.config/gcloud` và file cấu hình CLI tương tự.
- Biến môi trường có tên chứa `TOKEN`, `SECRET`, `PASSWORD`, `PRIVATE_KEY`.
- File SSH key, certificate, kubeconfig và credential helper.
- Terraform state, plan file và thư mục làm việc.
- Metadata endpoint của cloud instance và workload identity.
- Biến CI chứa access token hoặc deployment key.

Đánh giá script có đọc, sao chép, encode, upload hoặc in những dữ liệu này hay không. Việc encode Base64 không làm secret trở nên an toàn. Cũng không nên cho rằng giá trị đánh dấu `sensitive = true` sẽ bị loại khỏi Terraform state; sensitive chủ yếu kiểm soát cách hiển thị, còn giá trị vẫn có thể được lưu trong state.

## 15. Kiểm tra truy cập mạng và metadata service

Provider và script có thể kết nối tới Internet, API nội bộ hoặc metadata service. Review các URL, hostname, IP, proxy và endpoint được truyền qua biến.

Đặc biệt chú ý:

- Kết nối tới địa chỉ metadata của cloud như `169.254.169.254`.
- Tải executable hoặc script từ domain không thuộc danh sách tin cậy.
- Upload state, plan, log hoặc file cấu hình ra dịch vụ bên ngoài.
- Kết nối tới endpoint nội bộ mà runner có thể truy cập nhờ VPN/VPC.
- Thay đổi DNS, proxy hoặc certificate trust store.

Metadata service có thể cấp credential của instance/workload. Nếu script không cần quyền đó, runner nên được cấu hình để không thể truy cập hoặc chỉ nhận identity giới hạn. Network egress allowlist giúp giảm khả năng mã tải thêm payload hoặc gửi dữ liệu ra ngoài.

## 16. Kiểm tra hành vi IAM và quyền cloud

Một module có thể tạo role/policy hoặc gán quyền cho principal. Provider cũng dùng credential đang có để gọi API. Review cần xác định cả quyền của người chạy Terraform và quyền mà hạ tầng mới sẽ cấp.

Kiểm tra:

- IAM policy có wildcard resource/action không.
- Trust policy có cho phép principal ngoài phạm vi dự kiến assume role không.
- Có quyền tạo access key dài hạn hoặc thay đổi policy quản trị không.
- Có quyền đọc secret, snapshot, database hoặc bucket ngoài phạm vi không.
- Provider có assume role sang account khác không.
- Script có dùng credential của runner để gọi cloud CLI không.

Ưu tiên role ngắn hạn, quyền tối thiểu và phân tách identity cho plan với apply. Không cấp quyền production rộng cho job review pull request chỉ để Terraform đọc được toàn bộ tài nguyên.

## 17. Nhận diện các mẫu mã đáng ngờ

Một số dấu hiệu nên đưa vào review:

| Dấu hiệu | Rủi ro có thể có | Cách xác minh |
| --- | --- | --- |
| Tải script rồi pipe trực tiếp vào shell | Chạy mã chưa review | Tải artifact cố định, kiểm tra nội dung và checksum |
| Shell command ghép từ variable | Injection hoặc thực thi lệnh ngoài ý muốn | Kiểm tra quoting, validate input và thay bằng API/provider nếu có |
| Đọc file credential ngoài phạm vi | Thu thập secret | Xác định lý do, quyền và luồng dữ liệu |
| Gửi request tới domain lạ | Exfiltration hoặc tải payload | Xác minh domain, owner, TLS và mục đích |
| Mã hóa rồi in/đẩy dữ liệu | Che giấu secret hoặc payload | Theo dõi nguồn dữ liệu và đích gửi |
| Tạo user/key hoặc mở quyền quản trị | Persistence hoặc privilege escalation | Review policy, trust relationship và approval |
| Xóa thư mục hoặc state | Mất dữ liệu, phá môi trường | Xác minh đường dẫn, điều kiện và rollback |
| Chạy lệnh trong data source | Thực thi ngay khi plan/refresh | Review executable và cô lập runner |

Không kết luận mã độc chỉ từ một từ khóa. Một lệnh curl có thể tải artifact hợp lệ; một lệnh sudo có thể cần cho cấu hình hệ điều hành. Cần lần theo dữ liệu đầu vào, quyền, đích mạng, artifact và tác động thực tế.

## 18. Dùng công cụ kiểm tra tĩnh

Công cụ static analysis có thể giúp phát hiện cấu hình rủi ro trước khi plan/apply:

- `terraform validate` kiểm tra cấu trúc và tính hợp lệ của cấu hình.
- `TFLint` kiểm tra lỗi phổ biến và quy ước Terraform/provider.
- `Checkov`, `Trivy config` hoặc `Terrascan` tìm cấu hình cloud có rủi ro.
- `Semgrep` có thể tìm pattern trong HCL, shell, Python hoặc script khác.
- `Gitleaks` hoặc công cụ tương đương tìm secret vô tình commit.
- `ShellCheck` kiểm tra lỗi và mẫu nguy hiểm trong shell script.

Các công cụ này hỗ trợ review, không chứng minh module/provider an toàn tuyệt đối. Cần cập nhật rule, kiểm tra false positive và đọc kết quả theo ngữ cảnh. Không chạy script chỉ để xác nhận scanner không báo lỗi.

## 19. Review thay đổi giữa hai phiên bản module/provider

Nâng cấp dependency cần được xem như thay đổi mã nguồn:

1. Xác định version/revision đang dùng và version/revision mục tiêu.
2. Đọc release notes, migration guide và security advisory.
3. So sánh source hoặc changelog giữa hai revision.
4. Kiểm tra module con, provider mới và script mới được thêm.
5. Tìm thay đổi về quyền IAM, network, encryption, secret và provisioner.
6. Cập nhật constraint/lock file có chủ đích.
7. Chạy static checks trong môi trường phù hợp.
8. Tạo plan với credential hạn chế và review diff.
9. Chỉ apply sau khi dependency và kế hoạch được phê duyệt.

Không gộp một đợt nâng cấp nhiều module/provider không liên quan vào cùng một thay đổi lớn nếu làm mất khả năng xác định nguyên nhân khi có sự cố.

## 20. Cô lập môi trường chạy Terraform

Mã chưa được tin cậy cần được kiểm tra trong runner tạm thời hoặc sandbox:

- Dùng runner ephemeral, tạo mới cho mỗi job và hủy sau khi hoàn tất.
- Không mount thư mục cá nhân, SSH key hoặc credential không liên quan.
- Giới hạn network egress; chỉ cho phép registry và API cần thiết.
- Dùng filesystem workspace riêng, tránh quyền truy cập vào host.
- Không cấp Docker socket hoặc quyền administrator nếu không cần.
- Tách môi trường review khỏi tài khoản production.
- Thu thập log có kiểm soát và không ghi secret.
- Xóa artifact nhạy cảm theo retention policy.

Container không tự động là sandbox an toàn nếu được mount host filesystem, Docker socket hoặc credential rộng. Cần đánh giá quyền thực tế mà tiến trình có thể sử dụng.

## 21. Phân tách quyền plan và apply

Plan thường cần đọc tài nguyên và gọi data source; apply cần quyền tạo, cập nhật và xóa. Tách identity giúp giảm hậu quả nếu mã trong pull request không đáng tin cậy.

Một mô hình có thể dùng:

| Giai đoạn | Quyền đề xuất | Mục tiêu |
| --- | --- | --- |
| Static review | Không có cloud credential | Đọc và phân tích source |
| Init/validate | Chỉ truy cập registry/mirror cần thiết; không cấp cloud credential nếu không cần | Tải dependency đã pin, nạp schema provider và kiểm tra cấu hình trong runner cô lập |
| Plan | Read-only API hoặc quyền đọc tối thiểu | Refresh và tính toán thay đổi |
| Apply | Role triển khai theo môi trường, có phê duyệt | Thực hiện thay đổi đã duyệt |

Một số data source hoặc provider có thể yêu cầu quyền đọc rộng hơn dự kiến; cần xem xét từng API thực tế. Không cho job từ fork hoặc pull request chưa tin cậy truy cập secret production. Chỉ cấp quyền apply sau khi xác định commit, plan artifact và người phê duyệt.

## 22. Bảo vệ secret trong cấu hình, script và state

Không hard-code access key, password, token hoặc private key trong HCL, script, variable default, command argument hay repository.

Ưu tiên:

- Workload identity hoặc role ngắn hạn thay cho access key dài hạn.
- Secret manager được tổ chức phê duyệt.
- Truyền secret qua cơ chế CI secret có phạm vi và thời hạn phù hợp.
- Không bật shell tracing như `set -x` khi xử lý secret.
- Không dùng `echo` để debug credential.
- Không đưa secret vào command line vì process list và log có thể làm lộ.
- Bảo vệ backend state, plan file và log vì chúng có thể chứa giá trị nhạy cảm.

Ví dụ đánh dấu output nhạy cảm:

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

Thuộc tính `sensitive` giúp Terraform che giá trị trong một số đầu ra hiển thị. Nó không mã hóa giá trị trong state và không thay thế kiểm soát truy cập backend.

## 23. Quy trình review pull request có dependency bên ngoài

Một pull request thêm module, provider hoặc script mới có thể được review theo các bước:

1. Xác định thành phần mới và lý do cần dùng.
2. Kiểm tra nguồn, publisher, version/revision và provenance.
3. Đọc toàn bộ mã được gọi trực tiếp và dependency bắc cầu.
4. Tìm provisioner, external data source, shell command, network call và credential access.
5. Kiểm tra IAM, endpoint, encryption, secret và dữ liệu được đọc/ghi.
6. Chạy scanner tĩnh trong môi trường không có credential production.
7. Init/validate/plan trong runner cô lập theo quyền tối thiểu.
8. Review warning, log và plan artifact.
9. Yêu cầu phê duyệt bảo mật khi có quyền mới hoặc điểm thực thi mới.
10. Chỉ cho phép apply sau khi commit và plan đã được duyệt.

Nếu không thể xác minh nguồn hoặc hành vi của dependency, chưa đưa nó vào pipeline có quyền triển khai. Có thể thay bằng provider/module đã được tổ chức phê duyệt hoặc tự quản lý mã trong repository nội bộ sau khi review.

## 24. Ví dụ review một module có provisioner

Giả sử module mới khai báo:

```hcl
resource "terraform_data" "setup" {
  provisioner "local-exec" {
    command = "bash scripts/setup.sh"
    working_dir = path.module
  }
}
```

Reviewer cần mở file `scripts/setup.sh` và kiểm tra:

- Có tải thêm script hoặc binary không.
- Có dùng URL cố định và xác minh checksum không.
- Có đọc credential từ home directory hoặc environment không.
- Có gửi dữ liệu ra ngoài không.
- Có sửa cấu hình hệ điều hành hoặc tạo user không.
- Có xóa file, thư mục hoặc state không.
- Có xử lý lỗi và rollback không.

Nếu script tải một installer từ URL thay đổi rồi chạy trực tiếp, hãy yêu cầu pin artifact và xác minh nội dung trước khi dùng. Nếu tác vụ có thể thực hiện bằng resource/provider chuyên dụng, ưu tiên mô hình hóa bằng Terraform thay vì command tùy ý.

Không chạy thử script trong workstation có credential production. Dùng runner tạm thời với dữ liệu giả, quyền tối thiểu và network giới hạn để xác minh hành vi đã review.

## 25. Checklist đánh giá trước khi thực thi

- [ ] Đã xác minh module source, publisher và repository.
- [ ] Module Registry dùng version rõ ràng; Git source dùng revision bất biến.
- [ ] Đã kiểm tra module lồng nhau và dependency bắc cầu.
- [ ] Provider source address và publisher đã được xác minh.
- [ ] Provider version được kiểm soát bằng constraint và lock file.
- [ ] Checksum/chữ ký package được xác minh theo nguồn đáng tin cậy.
- [ ] Đã tìm provisioner, external data source và chương trình được gọi.
- [ ] Đã đọc toàn bộ script và dependency của script.
- [ ] Đã kiểm tra shell injection, lệnh tải mã, xóa file và truy cập credential.
- [ ] Đã kiểm tra URL, metadata endpoint và network egress.
- [ ] IAM policy và quyền provider tuân theo least privilege.
- [ ] Secret không bị hard-code hoặc ghi vào log/command line.
- [ ] Static scanner đã chạy trong môi trường phù hợp và kết quả được review.
- [ ] Runner được cô lập, không có credential production không cần thiết.
- [ ] Plan artifact, state và log được bảo vệ.
- [ ] Apply chỉ dùng commit/plan đã được phê duyệt.

## 26. Tự kiểm tra mức độ hiểu bài

1. Vì sao HCL khai báo không đồng nghĩa mọi hoạt động Terraform đều không thực thi mã?
2. Module Registry version và Git commit SHA giúp kiểm soát source như thế nào?
3. `.terraform.lock.hcl` khóa provider hay module?
4. Provider plugin có thể hoạt động trong những giai đoạn nào?
5. Vì sao external data source có thể thực thi chương trình trong lúc plan?
6. local-exec và remote-exec chạy lệnh ở đâu?
7. Những rủi ro nào xuất hiện khi ghép input động vào shell command?
8. Vì sao sensitive = true không bảo đảm secret biến mất khỏi state?
9. Static scanner có thể phát hiện gì và không thể chứng minh điều gì?
10. Vì sao cần tách quyền plan và apply, đồng thời cô lập runner?
11. Những bằng chứng nào cần kiểm tra trước khi tin một module/provider mới?
12. Khi nào nên thay provisioner bằng resource/provider chuyên dụng?

Khi trả lời được các câu hỏi này, người học có thể lần theo nguồn gốc và dependency của module/provider, nhận diện nơi Terraform có thể khởi chạy mã, review script và quyền truy cập, rồi đưa dependency vào pipeline với kiểm soát phiên bản, credential và môi trường thực thi phù hợp.
