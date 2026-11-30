# Quản lý quyền đọc state và quyền thay đổi tài nguyên độc lập

## 1. Vì sao phải tách quyền state và quyền tài nguyên?

Khi nhiều người cùng làm việc với Terraform, họ cần các quyền khác nhau tùy nhiệm vụ. Một người có thể cần xem kế hoạch triển khai để review, một pipeline cần đọc state và tạo hạ tầng, còn một nhóm vận hành có thể chỉ cần điều tra trạng thái mà không được phép thay đổi tài nguyên.

Terraform làm việc với hai vùng quyền riêng biệt:

- **Quyền backend/state:** cho phép truy cập nơi lưu Terraform state, đọc hoặc ghi state và thực hiện thao tác khóa nếu backend hỗ trợ.
- **Quyền provider/tài nguyên:** cho phép gọi API của nền tảng để đọc, tạo, cập nhật hoặc xóa tài nguyên.

Hai nhóm quyền này không tự động đồng nhất. Người có quyền đọc state không nhất thiết cần quyền tạo EC2, VPC hay database. Ngược lại, một danh tính có quyền đọc thông tin cloud qua provider không mặc nhiên được phép đọc state của workspace.

Tách quyền giúp nhóm:

- Cho phép reviewer xem thay đổi mà không cấp quyền triển khai.
- Cho phép nhóm điều tra đọc state mà không cấp quyền thay đổi hạ tầng.
- Giới hạn phạm vi ảnh hưởng nếu credential bị lộ.
- Phân định trách nhiệm giữa nhóm quản lý state và nhóm quản lý tài nguyên.
- Kiểm toán được ai truy cập state và ai gọi API thay đổi tài nguyên.
- Thiết kế pipeline plan/apply theo quyền tối thiểu.

Đây là nguyên tắc quan trọng trong quản lý hạ tầng bằng Terraform và HCL. Backend bảo vệ dữ liệu quản lý của Terraform; provider thực hiện các thao tác trên nền tảng đích. Quyền cần được cấp riêng cho từng vai trò.

## 2. Backend và provider là hai ranh giới phân quyền

Backend là nơi Terraform lưu state và phối hợp các thao tác trên state. Với remote backend, quyền thường được kiểm soát bởi IAM, RBAC, token hoặc cơ chế xác thực của dịch vụ lưu trữ.

Provider là plugin gọi API của cloud hoặc dịch vụ đích. Quyền provider được kiểm soát bởi danh tính mà provider sử dụng, ví dụ IAM role, service principal, managed identity hoặc API token.

| Nội dung | Backend/state | Provider/tài nguyên |
|---|---|---|
| Đối tượng được bảo vệ | State object, workspace, state key, lock record | VPC, máy ảo, database, bucket, policy và dịch vụ |
| Thao tác đọc | Đọc state và metadata liên quan | Đọc tài nguyên, truy vấn data source, refresh |
| Thao tác ghi | Ghi state sau apply, cập nhật lock khi cần | Tạo, cập nhật, thay thế hoặc xóa tài nguyên |
| Cơ chế phân quyền | IAM/RBAC của backend, quyền workspace hoặc token | IAM/RBAC/API permission của nền tảng |
| Rủi ro khi cấp quá rộng | Lộ state, secrets, thông tin hạ tầng | Thay đổi hoặc xóa tài nguyên ngoài phạm vi |
| Ví dụ danh tính | `terraform-state-reader`, `terraform-state-writer` | `infrastructure-readonly`, `infrastructure-deployer` |

Một người có thể có nhiều vai trò trong các tình huống khác nhau, nhưng không nên mặc định cấp toàn bộ quyền cho mọi thành viên. Nên cấp danh tính theo nhiệm vụ, môi trường và thời gian cần thiết.

## 3. Hiểu các quyền theo giai đoạn plan và apply

Terraform cần quyền khác nhau ở từng giai đoạn. Ma trận dưới đây là mô hình tham khảo; quyền cụ thể còn tùy backend, provider, resource và quy trình của tổ chức.

| Giai đoạn | Backend/state | Provider/tài nguyên |
|---|---|---|
| `terraform init` | Truy cập backend, workspace hoặc state location khi cần | Cài provider; chưa nhất thiết cần quyền tạo tài nguyên |
| `terraform plan` | Đọc state và dùng locking nếu backend hỗ trợ | Thường cần quyền đọc/refresh tài nguyên và truy vấn data source |
| Review plan | Có thể chỉ cần đọc plan artifact đã được bảo vệ | Không nhất thiết cần credential provider nếu chỉ review artifact |
| `terraform apply` | Đọc state, khóa và ghi state mới | Cần quyền API để thực hiện các thao tác đã được duyệt |
| Điều tra state | Quyền đọc state phù hợp với phạm vi cần điều tra | Có thể không cần quyền thay đổi tài nguyên |
| Kiểm toán cloud độc lập | Không nhất thiết cần đọc state | Có thể dùng quyền đọc cloud API riêng |

Plan thường gọi provider để refresh resource và đọc data source. Do đó, một job plan có thể cần quyền đọc API dù không được phép tạo hoặc xóa tài nguyên. Một số provider hoặc data source có yêu cầu quyền đặc thù; hãy kiểm tra theo cấu hình thực tế.

Apply có thể thực hiện create, update, delete hoặc replace. Danh tính provider của job apply cần các quyền tương ứng với hành động được phép. Backend cũng cần quyền ghi state và thao tác lock để lưu kết quả.

Không nên đánh đồng “chạy được plan” với “được phép apply”. Cũng không nên cho rằng một người chỉ xem được plan thì cần đọc toàn bộ state backend.

## 4. State là dữ liệu nhạy cảm

Terraform state có thể chứa nhiều thông tin hơn những gì người dùng nhìn thấy trong HCL. Provider có thể lưu thuộc tính được trả về từ API, bao gồm password, token, connection string, endpoint nội bộ, địa chỉ mạng, ID tài nguyên và dữ liệu nhạy cảm khác.

Đánh dấu biến hoặc output bằng `sensitive = true` giúp Terraform che giá trị trong một số giao diện và đầu ra, nhưng không có nghĩa giá trị không được lưu trong state. Người có quyền đọc state có thể có khả năng xem dữ liệu nhạy cảm được lưu ở đó.

Vì vậy, quyền đọc state cần được coi là quyền truy cập dữ liệu quan trọng, không phải quyền xem mã nguồn thông thường.

Một số nguyên tắc:

- Chỉ cấp quyền đọc state cho người và tiến trình thực sự cần.
- Giới hạn quyền theo workspace, bucket, container, object key hoặc prefix khi backend hỗ trợ.
- Mã hóa state khi lưu và khi truyền.
- Không đưa state hoặc bản sao state vào repository.
- Không in toàn bộ state ra CI log hoặc ticket.
- Bảo vệ saved plan và JSON plan như artifact nhạy cảm.
- Theo dõi hoạt động đọc, ghi và tải state theo khả năng audit của backend.
- Có quy trình thu hồi quyền khi thành viên chuyển nhóm hoặc kết thúc nhiệm vụ.

## 5. Thiết kế vai trò nhóm

Một nhóm Terraform có thể chia vai trò theo trách nhiệm:

| Vai trò | Nhiệm vụ | Quyền phù hợp |
|---|---|---|
| Developer | Đề xuất thay đổi HCL và chạy kiểm tra ở môi trường phát triển | Quyền đọc state dev và quyền provider dev theo phạm vi |
| Plan runner | Tạo plan tự động | Quyền đọc state/lock và quyền đọc provider cần cho refresh |
| Reviewer | Đánh giá plan và policy result | Quyền đọc plan artifact; không cần quyền apply |
| Apply runner | Thực hiện plan đã phê duyệt | Quyền backend đọc/ghi/lock và provider deploy theo môi trường |
| State operator | Điều tra hoặc thực hiện migration state | Quyền state có phạm vi hẹp và quy trình phê duyệt |
| Cloud auditor | Kiểm tra tài nguyên thực tế | Quyền đọc cloud API; không mặc định có quyền đọc state |

Không nhất thiết mỗi vai trò phải là một tài khoản người dùng tĩnh. Có thể dùng nhóm IAM/RBAC, role ngắn hạn, workload identity hoặc OIDC federation để cấp danh tính theo pipeline.

Điều quan trọng là quyền được xác định theo hành động và phạm vi, thay vì chỉ dựa vào tên nhóm hoặc chức danh.

## 6. Ví dụ tách quyền với AWS S3 backend và AWS provider

Giả sử một root module dùng S3 để lưu state và AWS provider để tạo tài nguyên mạng. Có thể dùng hai role:

- `TerraformStateAccess`: truy cập đúng bucket/prefix chứa state và lock file nếu được dùng.
- `InfrastructureDeployer`: đọc và thay đổi các resource AWS mà module quản lý.

Cấu hình minh họa:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/production.tfstate"
    region       = "ap-southeast-1"
    profile      = "terraform-state"
    use_lockfile = true
  }

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

provider "aws" {
  region  = "ap-southeast-1"
  profile = "infrastructure-deployer"
}
```

Backend profile và provider profile là hai cấu hình riêng. Chúng có thể ánh xạ đến hai role khác nhau. Role backend cần quyền truy cập state object và lock file theo cơ chế backend; role provider cần quyền quản lý VPC, subnet hoặc các resource khác.

Ví dụ này giả định backend S3 và phiên bản Terraform hỗ trợ S3 lock file. Nếu dùng cơ chế locking khác, quyền cần cấp cũng khác. Cần đối chiếu tài liệu backend và chính sách IAM thực tế.

Không nên cấp quyền toàn bucket hoặc quyền quản trị AWS chỉ để Terraform đọc/ghi một state key. Hãy giới hạn quyền theo prefix và các thao tác thực sự cần thiết.

## 7. Quyền đọc và ghi state nên được phân biệt

Một số backend cho phép phân biệt quyền đọc state với quyền ghi state ở mức object hoặc workspace. Khi thiết kế chính sách, cần cân nhắc các loại thao tác:

- Đọc state object hiện tại.
- Đọc metadata hoặc version của object.
- Ghi state mới.
- Tạo, đọc và xóa lock record.
- Liệt kê workspace hoặc key nếu backend cần.
- Đọc bản backup hoặc version cũ khi điều tra.

Không phải backend nào cũng hỗ trợ phân quyền chi tiết đến từng thao tác. Một số dịch vụ cung cấp quyền ở mức workspace hoặc project; một số object storage có thể giới hạn theo bucket/prefix. Hãy dùng mức phân quyền nhỏ nhất mà backend thực tế hỗ trợ.

### Ví dụ phân tách vai trò

| Vai trò backend | Quyền dự kiến |
|---|---|
| State reader | Đọc state và metadata cần thiết; không ghi state |
| Plan runner | Đọc state và dùng lock theo yêu cầu của backend |
| Apply runner | Đọc/ghi state và dùng lock |
| State migration operator | Đọc state nguồn, ghi state đích và thực hiện thao tác migration đã duyệt |
| Backup operator | Đọc hoặc khôi phục bản backup theo quy trình riêng |

Plan runner có thể cần quyền thao tác lock dù không được phép ghi state cuối cùng. Locking là cơ chế đồng bộ thao tác, không đồng nghĩa với quyền thay đổi tài nguyên cloud.

Cũng cần kiểm tra cách backend thực hiện lock. Ví dụ S3 lock file có các thao tác object riêng; backend dùng DynamoDB hoặc dịch vụ khác có yêu cầu quyền khác. Không sao chép một policy IAM cho mọi backend.

## 8. Quyền provider chỉ nên bao gồm API cần thiết

Danh tính provider cần quyền đọc để refresh tài nguyên và quyền ghi tương ứng với các hành động triển khai được cho phép.

Ví dụ, một module chỉ quản lý VPC và subnet có thể không cần quyền quản trị IAM, database hoặc EC2. Nếu provider role được cấp quyền quản trị toàn tài khoản, một lỗi cấu hình hoặc credential bị lộ có thể tác động đến tài nguyên ngoài phạm vi module.

Hãy xác định quyền theo:

- Resource type mà module quản lý.
- Data source mà module truy vấn.
- Các thao tác read cần cho plan.
- Các thao tác create/update/delete cần cho apply.
- Các API phụ trợ mà provider gọi để kiểm tra trạng thái hoặc chờ hoàn tất.
- Môi trường và tài khoản cloud tương ứng.

Quyền provider không nên chỉ được xác định từ những argument HCL xuất hiện trong resource block. Provider có thể gọi thêm API để refresh, đọc metadata, tìm resource hoặc thực hiện các thao tác hỗ trợ. Cần dựa vào tài liệu provider và log audit trong môi trường thử nghiệm để xác định phạm vi thực tế.

### Provider alias không thay thế phân quyền backend

Provider alias cho phép cấu hình nhiều danh tính hoặc vùng kết nối provider trong cùng root module:

```hcl
provider "aws" {
  region  = "ap-southeast-1"
  profile = "network-deployer"
}

provider "aws" {
  alias   = "audit"
  region  = "ap-southeast-1"
  profile = "cloud-auditor"
}
```

Resource có thể chọn alias phù hợp:

```hcl
data "aws_caller_identity" "audit" {
  provider = aws.audit
}
```

Provider alias ảnh hưởng đến cách resource/data source gọi API. Nó không tạo backend riêng và không cấp quyền đọc state. Backend vẫn được cấu hình độc lập trong block `terraform`.

## 9. Quyền reviewer: đọc plan không đồng nghĩa đọc state

Reviewer thường cần biết:

- Resource nào được tạo, cập nhật, thay thế hoặc xóa.
- Thuộc tính nào thay đổi.
- Thay đổi có ảnh hưởng production hay không.
- Policy checks có đạt không.
- Có giá trị unknown hoặc cảnh báo nào cần xem xét không.

Những thông tin này có thể được cung cấp qua saved plan, báo cáo đã làm sạch hoặc giao diện của hệ thống CI/CD. Reviewer không nhất thiết phải có quyền đọc trực tiếp state backend.

Tuy nhiên, saved plan và JSON plan có thể chứa dữ liệu nhạy cảm. Việc cấp quyền tải artifact cần được bảo vệ tương tự state:

- Chỉ reviewer được chỉ định mới truy cập.
- Không đính kèm plan vào issue hoặc pull request công khai.
- Không in toàn bộ JSON vào log.
- Làm sạch báo cáo để loại bỏ giá trị secret.
- Đặt thời hạn lưu giữ artifact.
- Gắn artifact với đúng commit, workspace và lần chạy pipeline.

Một báo cáo tóm tắt có thể hiển thị địa chỉ resource, loại hành động và rule policy mà không sao chép toàn bộ giá trị trước/sau. Khi cần xem chi tiết, reviewer có thể dùng giao diện được bảo vệ theo quyền.

## 10. Phân biệt state access, remote state và output chia sẻ

Một module có thể đọc output của state khác thông qua data source `terraform_remote_state`. Cách này giúp các root module chia sẻ dữ liệu như VPC ID hoặc subnet ID.

Ví dụ:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  vpc_id = data.terraform_remote_state.network.outputs.vpc_id
}
```

Dù cấu hình chỉ sử dụng output `vpc_id`, credential truy cập backend nguồn có thể cần quyền đọc toàn bộ state snapshot. Không nên mặc định rằng người dùng chỉ có thể đọc đúng một output vì HCL chỉ tham chiếu output đó.

Nếu cần chia sẻ một giá trị ít nhạy cảm, hãy cân nhắc một cơ chế công bố riêng có quyền truy cập phù hợp, chẳng hạn parameter store hoặc dịch vụ cấu hình nội bộ. Chỉ chia sẻ dữ liệu thực sự cần thiết và giới hạn quyền đọc theo nhóm tiêu thụ.

Không dùng remote state để chia sẻ secrets rộng rãi. State nguồn có thể chứa nhiều thuộc tính khác ngoài output được module tiêu thụ.

## 11. State locking không phải cơ chế phân quyền

State locking ngăn các thao tác Terraform đồng thời gây xung đột trên cùng state khi backend hỗ trợ. Locking giúp điều phối việc ai đang thực hiện thao tác, nhưng không xác định người đó có quyền đọc state hoặc thay đổi tài nguyên hay không.

Cần phân biệt:

- **Authentication:** xác định danh tính người hoặc tiến trình.
- **Authorization:** quyết định danh tính đó được phép đọc/ghi state hoặc gọi API nào.
- **Locking:** điều phối thao tác đồng thời trên state.
- **Review/approval:** xác nhận thay đổi được phép triển khai theo quy trình của tổ chức.

Một người có credential hợp lệ nhưng không có quyền đọc object state vẫn không thể lấy state. Một pipeline có quyền provider nhưng không có quyền backend phù hợp vẫn không thể hoàn tất quy trình state. Một lock được giữ không có nghĩa thao tác đó đã được reviewer phê duyệt.

Không tắt locking để giải quyết lỗi phân quyền. Hãy sửa đúng quyền backend hoặc xử lý lock theo quy trình vận hành.

## 12. Phân quyền theo môi trường và workspace

State của dev, staging và production nên được cô lập để tránh một nhóm hoặc pipeline vô tình tác động đến môi trường khác.

Có thể tách theo:

- Workspace riêng.
- Backend key hoặc prefix riêng.
- Bucket/container riêng.
- Tài khoản hoặc subscription cloud riêng.
- IAM role hoặc service principal riêng.
- Policy approval khác nhau theo môi trường.

Ví dụ ma trận:

| Môi trường | State access | Provider read | Provider change |
|---|---|---|---|
| Development | Developer và CI dev | Developer/CI dev | CI dev hoặc nhóm được cấp |
| Staging | CI staging và operator | CI staging, reviewer phù hợp | Apply runner staging |
| Production | Apply runner và state operator được chỉ định | Plan runner/auditor | Apply runner production sau approval |

Không nên dựa vào tên workspace như một ranh giới bảo mật duy nhất nếu backend hoặc hệ thống quản lý không áp dụng quyền theo workspace. Cần xác nhận cách phân quyền thực tế của backend.

Với môi trường production, nên giới hạn danh tính có thể ghi state và danh tính có thể thay đổi cloud. Các quyền nhạy cảm cần được audit và cấp thông qua quy trình phê duyệt.

## 13. Thiết kế CI/CD với quyền plan và apply riêng

Một pipeline có thể sử dụng các danh tính khác nhau cho từng giai đoạn:

```mermaid
flowchart TD
    A["Pull request"] --> B["Plan job"]
    B --> C["Backend read + lock"]
    C --> D["Provider read-only"]
    D --> E["Saved plan + policy report"]
    E --> F["Reviewer approval"]
    F --> G["Apply job"]
    G --> H["Backend read/write + lock"]
    H --> I["Provider deploy role"]
    I --> J["Apply approved plan"]
```

### Plan job

Plan job cần:

- Đọc state và dùng locking theo backend.
- Đọc tài nguyên qua provider để refresh.
- Truy vấn data source.
- Tạo saved plan và báo cáo.
- Không có quyền thay đổi cloud nếu quy trình yêu cầu plan chỉ đọc.

Không phải mọi provider đều có thể lập plan với một role read-only thuần túy. Một số data source hoặc API kiểm tra có thể cần quyền bổ sung. Hãy thử nghiệm quyền trên môi trường không production và bổ sung chính xác các API đọc còn thiếu.

### Apply job

Apply job cần:

- Truy cập đúng backend/workspace/state.
- Dùng lock và ghi state sau khi triển khai.
- Có quyền provider cho các thao tác trong plan đã duyệt.
- Nhận đúng saved plan từ plan job.
- Dùng credential ngắn hạn và được cấp đúng lúc.

Nếu plan và apply chạy ở hai job, phải bảo đảm cấu hình, provider version, backend và saved plan gắn với cùng lần chạy. Nếu state thay đổi khiến saved plan không còn hợp lệ, cần tạo plan mới, chạy lại policy và approval.

### Không truyền secret qua artifact

Artifact nên chứa saved plan và báo cáo được bảo vệ theo chính sách. Không đưa access key, token hoặc file credential vào artifact. Apply job cần tự nhận credential từ secret manager hoặc workload identity.

## 14. Quy trình cộng tác và phê duyệt

Một quy trình nhóm rõ ràng có thể gồm:

1. Developer tạo branch và thay đổi HCL.
2. Pull request kích hoạt validate và plan.
3. Plan runner dùng quyền đọc state và provider.
4. Policy checks phân tích thay đổi và tạo báo cáo.
5. Reviewer đánh giá resource actions, rủi ro và tác động.
6. Người có thẩm quyền phê duyệt production.
7. Apply runner nhận credential riêng và áp dụng saved plan.
8. Backend ghi state và giải phóng lock.
9. Pipeline ghi audit record về commit, người phê duyệt, danh tính chạy và kết quả.
10. Nhóm kiểm tra trạng thái sau triển khai theo quy trình vận hành.

Không nên cho developer tùy ý dùng credential production của apply runner trên máy cá nhân. Nếu cần thao tác khẩn cấp, hãy dùng quy trình break-glass có thời hạn, ghi nhận lý do, giới hạn quyền và review sau sự cố.

## 15. Audit và thu hồi quyền

Phân quyền chỉ hiệu quả khi được rà soát thường xuyên. Khi một người chuyển nhóm, nghỉ việc hoặc kết thúc nhiệm vụ, cần thu hồi các quyền state và provider không còn cần thiết.

Nên theo dõi:

- Ai đọc hoặc tải state.
- Ai tạo, cập nhật hoặc xóa state.
- Ai thực hiện lock/unlock.
- Danh tính nào gọi API cloud để thay đổi tài nguyên.
- Pipeline, commit và saved plan nào được dùng cho apply.
- Ai phê duyệt thay đổi.
- Quyền nào được cấp tạm thời và thời điểm hết hạn.

Log backend và log cloud provider thường nằm ở hệ thống khác nhau. Kết hợp chúng với mã pipeline, commit SHA và workspace giúp điều tra một thay đổi từ lúc review đến khi state được cập nhật.

Không lưu token hoặc secret vào audit record. Chỉ lưu principal/role, thời gian, resource address, action và mã sự kiện cần thiết.

## 16. Các lỗi phân quyền thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `terraform init` bị AccessDenied | Backend identity thiếu quyền đọc state hoặc workspace | Kiểm tra backend credential và policy |
| Plan không đọc được resource | Provider identity thiếu quyền API đọc/refresh | Xác định API bị từ chối và bổ sung quyền đọc cần thiết |
| Plan chạy được nhưng apply thất bại | Provider role chỉ có quyền đọc | Cấp quyền thay đổi cho apply runner theo phạm vi plan |
| Apply tạo resource được nhưng không ghi state | Backend thiếu quyền ghi hoặc lock | Kiểm tra backend writer và lock permissions |
| Reviewer không xem được plan artifact | Quyền artifact chưa được cấp | Cấp quyền review riêng, không nhất thiết cấp quyền state |
| Reviewer đọc được state ngoài nhu cầu | Backend policy quá rộng | Giới hạn workspace, key, prefix hoặc nhóm |
| Remote state consumer có thể đọc dữ liệu nhạy cảm | Credential truy cập toàn bộ state nguồn | Dùng cơ chế chia sẻ output ít nhạy cảm hơn |
| Job dev tác động production | Dùng chung credential hoặc backend scope | Tách workspace, state key, role và approval |
| Lock bị từ chối | Thiếu quyền thao tác lock hoặc có lock đang tồn tại | Phân biệt lỗi authorization với lock contention |

Khi gặp lỗi, xác định thành phần bị từ chối trước: backend, provider, artifact store hay hệ thống approval. Tránh cấp quyền quản trị rộng để giải quyết một lỗi chưa được phân loại.

## 17. Checklist thiết kế quyền độc lập

Trước khi đưa module vào cộng tác nhóm, hãy xác nhận:

- Backend và provider có danh tính riêng hoặc cơ chế quyền được tách rõ.
- Người chỉ review không có quyền apply production.
- Plan runner có quyền đọc state, lock và đọc provider cần thiết.
- Apply runner có quyền ghi state và thay đổi resource theo phạm vi.
- State reader được giới hạn theo workspace/key/prefix nếu backend hỗ trợ.
- Quyền đọc state được coi là quyền truy cập dữ liệu nhạy cảm.
- Provider role chỉ có quyền API cần thiết.
- Remote state không vô tình mở rộng quyền đọc secrets.
- State locking được bật và không bị dùng thay authorization.
- Saved plan và log được bảo vệ.
- Credential được cấp ngắn hạn, không commit vào Git.
- Có audit và quy trình thu hồi quyền.
- Production có approval và quy trình break-glass được kiểm soát.

## 18. Ghi nhớ

Quyền đọc Terraform state và quyền thay đổi tài nguyên qua provider là hai ranh giới phân quyền riêng. Backend identity kiểm soát việc truy cập state, workspace và lock; provider identity kiểm soát các API đọc hoặc thay đổi hạ tầng. Plan thường cần quyền đọc state và provider, còn apply cần thêm quyền ghi state và quyền thực hiện các hành động được duyệt.

Hãy cấp quyền theo vai trò, môi trường và nhiệm vụ; giới hạn state reader, plan runner, reviewer và apply runner theo nhu cầu. State và saved plan có thể chứa dữ liệu nhạy cảm, nên quyền đọc cũng cần được bảo vệ nghiêm túc. Kết hợp IAM/RBAC, state locking, policy checks, approval, audit và credential ngắn hạn giúp nhóm cộng tác an toàn mà vẫn giữ được quy trình triển khai có thể truy vết.
