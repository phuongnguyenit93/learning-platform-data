# Lập kế hoạch tiếp nhận một tài nguyên có sẵn mà không tạo lại

Trong một môi trường cloud đang hoạt động, nhiều tài nguyên đã được tạo trước khi nhóm áp dụng Infrastructure as Code (IaC). Chúng có thể được tạo bằng console, CLI, một pipeline cũ hoặc một công cụ khác. Khi muốn đưa những tài nguyên này vào Terraform, nhóm cần để Terraform nhận diện và quản lý đúng đối tượng đang tồn tại.

**Tiếp nhận (adopt/import) một tài nguyên có sẵn là quá trình liên kết địa chỉ resource trong IaC với định danh của tài nguyên thực tế, sau đó viết cấu hình phản ánh trạng thái và quyền sở hữu mong muốn.** Mục tiêu là để công cụ tiếp tục quản lý đúng tài nguyên hiện hữu, không tạo một tài nguyên trùng lặp hoặc vô tình thay thế/xóa đối tượng đang phục vụ hệ thống.

Import không tự hoàn tất việc quản lý. Nó thiết lập binding trong state; người vận hành vẫn phải viết và kiểm tra cấu hình, xác minh provider/account/region, đánh giá dependency và review plan. Nếu cấu hình mới không khớp với tài nguyên thực tế, lần plan sau import có thể đề xuất cập nhật hoặc thay thế. Vì vậy, cần lập kế hoạch trước khi thực hiện và chỉ apply sau khi đã hiểu rõ mọi hành động.

## Khi nào cần tiếp nhận tài nguyên hiện có?

Một số tình huống phổ biến:

- Tổ chức bắt đầu quản lý IaC cho một account đã có sẵn VPC, subnet, database hoặc bucket.
- Một nhóm muốn chuyển tài nguyên được tạo thủ công vào repository và pipeline chuẩn.
- Tài nguyên cần được chuyển từ công cụ IaC cũ sang Terraform.
- Một module mới cần nhận quyền quản lý resource đang do module cũ sở hữu.
- Một nhóm platform tiếp nhận resource từ team ứng dụng hoặc nhà cung cấp.
- Một tài nguyên được tạo ngoài Terraform nhưng cần được kiểm soát version, policy, backup và change workflow.

Không phải tài nguyên nào xuất hiện trong cloud inventory cũng nên import ngay. Một số resource do nền tảng tự sinh, được quản lý bởi controller hoặc thuộc phạm vi shared service. Trước khi tiếp nhận, cần xác định ai đang sở hữu nó, ai có quyền thay đổi và liệu resource có nên thuộc stack IaC đang chuẩn bị hay không.

## Phân biệt remote resource, resource address và state binding

Để import đúng, cần hiểu ba định danh khác nhau:

| Thành phần | Mô tả | Ví dụ |
|---|---|---|
| Remote resource | Đối tượng thực tế trên cloud hoặc nền tảng | Một S3 bucket, VPC, database instance hoặc DNS zone |
| Remote ID | Định danh mà API/provider dùng để tìm đối tượng | Bucket name, ARN, resource ID hoặc ID kết hợp theo yêu cầu provider |
| Resource address | Địa chỉ mà cấu hình Terraform dùng để tham chiếu đối tượng | `aws_s3_bucket.logs`, `module.network.aws_vpc.main` |
| State binding | Liên kết giữa resource address và remote ID trong Terraform state | State ghi nhận `aws_s3_bucket.logs` trỏ tới bucket đã tồn tại |

Import tạo hoặc bổ sung state binding cho resource hiện có. Nó không tự tạo resource trên cloud. Remote ID phải chính xác theo yêu cầu của provider; một số resource dùng tên, một số dùng ARN, ID số hoặc chuỗi kết hợp nhiều trường. Cần tra cứu ID từ API hoặc inventory và đối chiếu tài liệu provider của đúng resource type.

Nếu import nhầm ID hoặc dùng provider trỏ tới account/region khác, Terraform có thể nhận diện sai đối tượng hoặc không tìm thấy resource. Không suy ra remote ID chỉ từ tên hiển thị trong console.

## Nguyên tắc trước khi import

Tiếp nhận tài nguyên đang hoạt động là một thay đổi ownership. Trước khi bắt đầu, hãy áp dụng các nguyên tắc:

- **Một writer có thẩm quyền:** chỉ một state hoặc công cụ được phép apply thay đổi lên resource tại một thời điểm.
- **Không tạo lại resource:** mục tiêu là nhận diện remote object hiện tại; không dùng một cấu hình mới để tạo đối tượng trùng.
- **Không thay đổi ngoài dự kiến:** cấu hình ban đầu phải mô tả sát trạng thái thực tế trước khi nhóm thực hiện các thay đổi chủ động.
- **State được bảo vệ:** sao lưu state và dùng locking của backend trong thao tác import.
- **Dependency được hiểu rõ:** resource có thể được nhiều service, account hoặc stack sử dụng.
- **Quyền tối thiểu:** danh tính import cần quyền đọc resource và quyền cập nhật state; không mặc định cần quyền apply rộng.
- **Có thể kiểm chứng:** plan sau import phải được review và có bằng chứng cho thấy resource được nhận diện đúng.

Nếu resource đang do CloudFormation, Pulumi hoặc công cụ khác quản lý, import vào Terraform chưa tự động chuyển quyền sở hữu. Phải có bước relinquish hoặc detach ở công cụ cũ theo cơ chế được hỗ trợ, đồng thời đóng băng pipeline cũ để tránh hai writer.

## W1 — Kiểm kê và khám phá tài nguyên

Trước khi viết HCL, thu thập thông tin thực tế từ cloud API, inventory, console, audit log, tài liệu kiến trúc và người sở hữu dịch vụ.

Thông tin tối thiểu cần có:

- Resource type và remote ID chính xác.
- Account/project/subscription và region.
- Provider và provider alias dự kiến dùng.
- Các thuộc tính hiện tại có ý nghĩa: network, encryption, IAM, backup, retention, tags, endpoint và lifecycle.
- Resource phụ thuộc và consumer đang sử dụng.
- Owner hiện tại, owner mới và công cụ đang quản lý.
- State hoặc stack hiện tại nếu đã có công cụ khác quản lý.
- Các thay đổi thủ công hoặc drift đã biết.
- Mức độ quan trọng, cửa sổ thay đổi và phương án phục hồi.

Ví dụ, trước khi import một bucket, không chỉ ghi lại bucket name. Cần kiểm tra versioning, encryption, bucket policy, public access block, lifecycle rule, replication, logging, notification, object lock và các workload đang đọc/ghi. Nếu chỉ khai báo tên bucket rồi apply, Terraform có thể đề xuất thay đổi những thuộc tính quan trọng mà nhóm chưa biết.

### Đối chiếu inventory và state hiện có

Tìm xem resource đã xuất hiện trong state Terraform nào chưa. Một remote resource không nên được import vào hai state độc lập có quyền apply cùng lúc.

Nếu resource đã có binding trong state cũ, cần xác định đó là state đang hoạt động, state bỏ quên hay state thuộc một công cụ khác. Không import thêm chỉ vì chưa tìm thấy mã HCL trong repository hiện tại; state có thể được lưu ở backend/workspace khác.

## W2 — Xác định phạm vi ownership và dependency

Trước khi import, xác định stack mới sẽ sở hữu toàn bộ resource hay chỉ một phần cấu hình. Một resource có thể có controller bên ngoài quản lý một số thuộc tính, nhưng ranh giới phải được ghi rõ.

Ví dụ:

| Thành phần | Owner dự kiến | Ghi chú |
|---|---|---|
| VPC và subnet | Terraform network stack | Cấu trúc mạng và CIDR |
| Số lượng replica | Kubernetes HPA | Runtime autoscaling, Terraform chỉ khai báo cấu hình ban đầu hoặc giới hạn phù hợp |
| DNS record ứng dụng | DNS platform stack | Có thể được service team tiêu thụ |
| Backup retention | Backup platform module | Không để nhiều stack cùng thay đổi retention |
| Shared KMS key | Security/platform stack | Workload chỉ tham chiếu và sử dụng theo quyền được cấp |

Hãy lập dependency graph để biết thứ tự tiếp nhận. Nếu một database phụ thuộc subnet, security group, KMS key, secret và backup policy, việc import database riêng lẻ mà không biết ai quản lý các dependency có thể khiến cấu hình mới không thể vận hành hoặc vô tình sửa shared resource.

Tài nguyên được tham chiếu không nhất thiết phải được import vào cùng state. Stack mới có thể đọc output hoặc dùng data source để tham chiếu resource do stack khác sở hữu. Không import một resource chỉ vì cấu hình cần biết ID của nó.

## W3 — Chuẩn bị Terraform root module và provider

Chọn root module và state phù hợp với ranh giới ownership. Xác định phiên bản Terraform, provider source và version constraint trước khi import.

Ví dụ provider có alias:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  alias  = "production"
  region = "ap-southeast-1"
}
```

Ví dụ minh họa constraint và provider alias. Phiên bản thực tế cần phù hợp với module, lock file và provider schema đã được kiểm thử. Trước import, xác minh danh tính đang dùng đúng account và region; không chỉ dựa vào tên profile.

Có thể kiểm tra danh tính cloud bằng công cụ CLI của provider trước khi chạy Terraform. Với AWS, ví dụ:

```bash
aws sts get-caller-identity
```

Đối chiếu account ID trong kết quả với môi trường mục tiêu. Với Azure hoặc Google Cloud, dùng lệnh tương ứng để xác minh subscription/project và principal đang hoạt động.

### Chuẩn bị backend và state

Backend phải là nơi state mới sẽ được quản lý lâu dài. Trước import:

1. Xác nhận backend, state key và workspace đúng môi trường.
2. Kiểm tra quyền đọc/ghi state và cơ chế locking.
3. Sao lưu state hiện tại nếu state đã có resource khác.
4. Đảm bảo không có pipeline apply hoặc thao tác state đang chạy.
5. Xác nhận state đích chưa có binding cho remote resource này.

Không dùng local state tạm rồi quên chuyển sang backend chính thức. Nếu phải chuyển backend, thực hiện như một bước riêng có backup và xác minh.

## W4 — Viết resource configuration mô tả trạng thái hiện tại

Trước khi import, viết HCL với địa chỉ resource mà nhóm muốn duy trì. Các thuộc tính quan trọng cần phản ánh đúng remote reality hoặc được cố ý quản lý như một thay đổi riêng sau khi import.

Ví dụ resource bucket:

```hcl
resource "aws_s3_bucket" "logs" {
  provider = aws.production
  bucket   = "example-production-logs"

  tags = {
    Service     = "audit-platform"
    Environment = "production"
    Owner       = "team-platform"
  }
}
```

Đây là cấu hình rút gọn. Bucket hiện hữu có thể còn nhiều thuộc tính được quản lý bởi các resource riêng như versioning, encryption, policy, lifecycle, public access block và replication. Cần khai báo các thành phần thuộc ownership của stack và giữ nguyên những thành phần do stack khác quản lý.

Không nên bắt đầu bằng cách thêm hàng loạt `ignore_changes` để làm cho plan sạch. Trước tiên cần hiểu vì sao giá trị thực tế khác với HCL. Nếu một controller thực sự sở hữu thuộc tính runtime, ghi rõ ranh giới và chỉ bỏ qua đúng thuộc tính cần thiết, kèm cơ chế giám sát độc lập.

### Tách import khỏi thay đổi cấu hình chủ động

Một cách an toàn là chia thành hai thay đổi:

1. **Adoption:** import resource và điều chỉnh HCL để plan không đề xuất thay đổi ngoài ý muốn.
2. **Improvement:** sau khi ownership ổn định, thực hiện các thay đổi cấu hình như bật encryption, đổi tag, cập nhật policy hoặc thay đổi retention qua PR riêng.

Cách tách này giúp reviewer biết phần nào chỉ tiếp nhận trạng thái hiện tại và phần nào chủ động thay đổi hạ tầng. Nếu vừa import vừa thay đổi nhiều thuộc tính trong một lần, rất khó xác định nguyên nhân khi plan có hành động replace hoặc destroy.

## W5 — Import bằng `import` block

Terraform hỗ trợ `import` block để khai báo resource hiện hữu cần được nhận vào state. Cách này lưu ý định import ngay trong cấu hình và cho phép review cùng plan.

Ví dụ:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "example-production-logs"
}
```

Resource block tương ứng phải được khai báo trong cấu hình:

```hcl
resource "aws_s3_bucket" "logs" {
  provider = aws.production
  bucket   = "example-production-logs"
}
```

Sau khi init và validate, chạy:

```bash
terraform plan -out=adopt.tfplan
terraform show adopt.tfplan
```

Plan sẽ thể hiện hành động import cho resource. Nó cũng có thể hiển thị các thay đổi cấu hình khác nếu HCL chưa khớp với trạng thái thực tế. Cần đọc toàn bộ plan, không chỉ thấy dòng import rồi cho rằng thao tác an toàn.

Nếu plan chỉ import và không có thay đổi remote ngoài ý muốn, có thể đưa saved plan qua review và apply theo quy trình:

```bash
terraform apply adopt.tfplan
```

Apply saved plan thực hiện việc tiếp nhận binding vào state theo kế hoạch đã duyệt. Nếu plan không còn hợp lệ vì state hoặc đầu vào thay đổi, hãy tạo plan mới và review lại.

### `import` block không tự viết cấu hình hoàn chỉnh

`import` block chỉ xác định resource address và remote ID. Nó không tự đảm bảo HCL mô tả đầy đủ các thuộc tính cần quản lý. Một số phiên bản Terraform hỗ trợ sinh cấu hình tham khảo trong quá trình import, nhưng cấu hình được sinh vẫn cần review, chuẩn hóa tên, biến, module, security và lifecycle trước khi sử dụng.

Không nên coi output sinh tự động là thiết kế cuối cùng. Có thể chứa giá trị mặc định, thuộc tính computed hoặc cấu trúc chưa phù hợp với module conventions của tổ chức.

## W6 — Import bằng lệnh CLI

Terraform cũng có lệnh import trực tiếp:

```bash
terraform import aws_s3_bucket.logs example-production-logs
```

Lệnh nhận địa chỉ resource và ID của tài nguyên hiện hữu, sau đó thêm binding vào state. Cần có resource configuration phù hợp trong module và provider đã được cấu hình đúng.

Khác biệt chính:

| Cách làm | Đặc điểm | Phù hợp khi |
|---|---|---|
| `import` block | Ý định import nằm trong mã; plan hiển thị trước và có thể review cùng PR | Quy trình nhóm, CI/CD và thay đổi cần audit |
| `terraform import` CLI | Thực hiện import trực tiếp vào state hiện tại | Thao tác vận hành có kiểm soát hoặc quy trình import thủ công |

Với CLI import, sau khi lệnh hoàn tất, phải chạy plan để xem cấu hình có khớp state và remote object không. CLI import không tự tạo một plan thay đổi cấu hình hoàn chỉnh để reviewer phê duyệt trước thao tác import; cần sao lưu state và thực hiện trong change window phù hợp.

Không chạy CLI import song song với pipeline đang dùng cùng state. Backend locking giúp bảo vệ một số thao tác đồng thời, nhưng vẫn cần điều phối ownership và quy trình để tránh các lần plan/apply cạnh tranh.

## W7 — Đọc plan sau import

Sau import, chạy plan để xác định Terraform có muốn thay đổi remote resource hay không. Kết quả thường rơi vào các trường hợp:

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| Import, không có remote change | Binding được thêm và HCL khớp trạng thái cần quản lý | Review và xác nhận adoption |
| Import kèm update in-place | HCL khác một số thuộc tính có thể cập nhật tại chỗ | Xác định khác biệt có chủ ý hay do cấu hình chưa khớp |
| Import kèm replace | Provider cho biết thuộc tính yêu cầu thay thế resource | Dừng lại, điều tra nguyên nhân; không apply nếu chưa có kế hoạch thay thế được duyệt |
| Import kèm destroy/create hoặc destroy | Có thể sai address, sai resource mapping hoặc cấu hình/ownership không đúng | Không apply; kiểm tra ID, state, provider và resource block |
| Plan lỗi hoặc provider không đọc được resource | Quyền, network, API hoặc schema có vấn đề | Sửa nguyên nhân trước khi tiếp tục |

### Các thuộc tính cần review kỹ

- Account, project, subscription và region.
- Resource name/ID và provider alias.
- Network attachment, subnet, route, firewall và public exposure.
- IAM trust relationship, permission và service identity.
- Encryption, KMS key, key policy và backup.
- Database engine/version, storage, retention và deletion protection.
- Bucket policy, versioning, lifecycle, replication và object lock.
- Tags/labels, ownership và cost center.
- Dependency với resource ngoài stack.
- Các thuộc tính buộc replacement hoặc có thể gây downtime.

Nếu plan có hành động ngoài dự kiến, không dùng `-target` hoặc `ignore_changes` hàng loạt chỉ để ép plan sạch. Hãy hiểu khác biệt, sửa cấu hình hoặc chia adoption và improvement thành các thay đổi riêng.

## W8 — Xử lý resource đã được công cụ khác quản lý

Nếu resource đang thuộc một stack CloudFormation, Pulumi hoặc Terraform state khác, cần chuyển ownership rõ ràng. Import vào state mới khi state cũ vẫn có quyền apply có thể tạo hai writer.

Một quy trình tổng quát:

1. Xác định công cụ và stack hiện tại đang quản lý remote resource.
2. Đóng băng pipeline apply của owner cũ.
3. Sao lưu state/template/metadata và ghi lại remote ID.
4. Viết cấu hình đích và import/adopt resource.
5. Chạy plan/preview để xác nhận resource được nhận diện và không có thay đổi ngoài ý muốn.
6. Thực hiện relinquish/detach ở công cụ cũ mà không destroy resource.
7. Xác minh công cụ cũ không còn binding hoặc quyền writer.
8. Bật pipeline mới và cập nhật ownership, monitoring, runbook.

Mỗi công cụ có cơ chế detach/retain riêng. Ví dụ, CloudFormation có deletion policy/retain behavior; Pulumi có thao tác state và import riêng; Kubernetes controller có reconciliation loop. Cần xác minh semantics của công cụ nguồn trước khi xóa stack hoặc state.

Không xóa state cũ hoặc stack cũ ngay khi import mới thành công. Trước hết phải xác nhận công cụ cũ đã relinquish quyền quản lý và resource không bị destroy bởi thao tác cleanup stack.

## W9 — Dependency, shared resource và thứ tự tiếp nhận

Một resource có thể được nhiều stack sử dụng. Khi tiếp nhận, hãy phân biệt resource được sở hữu với resource chỉ được tham chiếu.

Ví dụ, một application stack có thể cần ID của VPC và subnet nhưng network foundation stack mới là owner của chúng. Application stack không cần import VPC; nó có thể đọc output hoặc data source. Nếu cả hai stack cùng quản lý VPC, thay đổi từ một stack có thể bị stack kia ghi đè.

Khi chuyển một nhóm resource, xác định thứ tự theo dependency graph. Thường nên nhận các resource nền tảng trước rồi tới resource phụ thuộc, nhưng không phải mọi dependency đều cần chuyển ownership. Giữ shared resource ở owner hiện tại có thể an toàn hơn nếu hợp đồng tham chiếu rõ.

Các dependency thường bị bỏ sót:

- KMS key và key policy.
- Secret manager, certificate và private key.
- DNS zone, record và private endpoint.
- Security group, firewall, route table và network ACL.
- Backup plan, snapshot policy và retention.
- IAM role, service account và trust policy.
- Monitoring, log sink, alert và notification.
- Resource do service khác hoặc controller tự động tạo.

## W10 — Xác minh sau khi tiếp nhận

Import chỉ được xem là hoàn tất khi state và vận hành đã được xác minh.

Checklist xác minh:

1. Resource address trong state trỏ tới đúng remote ID.
2. Provider đang dùng đúng account/project, region và danh tính.
3. Plan tiếp theo không có create, destroy hoặc replace ngoài dự kiến.
4. Những thuộc tính quan trọng phản ánh đúng remote reality và ownership.
5. Dependency vẫn hoạt động: kết nối mạng, DNS, IAM, encryption, backup và consumer.
6. Không còn công cụ cũ hoặc state khác có quyền apply lên cùng resource.
7. Pipeline mới có quyền tối thiểu và có thể chạy plan an toàn.
8. Monitoring, alert, budget và runbook đã trỏ tới owner mới.
9. State backup, commit, import record và approval được lưu theo quy trình.
10. Một lần plan sau đó vẫn nhận diện đúng resource và không tạo thay đổi bất ngờ.

Một plan không có thay đổi là tín hiệu quan trọng nhưng chưa đủ. Cần kiểm tra dịch vụ thực tế, log, metric và thao tác nghiệp vụ có ý nghĩa.

## Ví dụ: tiếp nhận VPC hiện có

Giả sử một VPC production được tạo thủ công trước khi tổ chức triển khai IaC. VPC có hai subnet private, hai subnet public, route table, internet gateway, NAT gateway, security group và flow logs. Nhóm platform muốn quản lý VPC bằng Terraform.

### Khám phá

Nhóm thu thập VPC ID, CIDR, subnet IDs, route associations, gateway IDs, security group rules, flow log destination, tags và account/region. Họ kiểm tra workload nào đang dùng subnet và xác định network team là owner.

### Cấu hình và import

Terraform root module được cấu hình với provider đúng account/region. Nhóm viết resource blocks mô tả VPC và các thành phần thuộc phạm vi ownership. Ví dụ một import block:

```hcl
import {
  to = aws_vpc.production
  id = "vpc-0123456789abcdef0"
}

resource "aws_vpc" "production" {
  provider   = aws.production
  cidr_block = "10.40.0.0/16"

  tags = {
    Name        = "production-network"
    Environment = "production"
    Owner       = "team-platform"
  }
}
```

Ví dụ chỉ minh họa VPC và một số tag; các thuộc tính khác và subnet/gateway/route/security group cần được khai báo/import theo phạm vi thực tế. Nếu có nhiều resource, mỗi resource cần được nhận diện và kiểm tra riêng hoặc theo cơ chế import phù hợp.

### Review plan

Nhóm tạo plan và xác nhận Terraform nhận diện VPC hiện tại. Nếu plan đề xuất thay đổi CIDR hoặc thay thế VPC, dừng lại để điều tra. Nếu một số tag cần chuẩn hóa, tách thay đổi tag thành PR riêng sau khi adoption ổn định.

### Bàn giao và xác minh

Sau khi import và apply kế hoạch adoption đã duyệt, nhóm kiểm tra route, NAT, security group, flow logs và kết nối của workload. Nếu VPC trước đó thuộc một công cụ khác, nhóm đó phải relinquish ownership. Cuối cùng, pipeline Terraform mới được bật và inventory/service catalog cập nhật owner.

## Các lỗi thường gặp

- **Viết resource block rồi apply trước khi import:** Terraform có thể cố tạo resource mới hoặc báo xung đột tên. Import remote object trước khi cho phép tạo mới.
- **Dùng sai remote ID:** provider không tìm thấy resource hoặc nhận diện nhầm. Lấy ID từ API và xác minh account/region.
- **Không xác minh provider identity:** có thể thao tác nhầm môi trường. Kiểm tra account/project và role trước import.
- **Import vào state đã có binding:** một resource có thể bị quản lý hai lần hoặc state bị xung đột. Tìm binding hiện có trước.
- **Cho rằng import hoàn tất cấu hình:** import chỉ thiết lập binding. Viết HCL, chạy plan và điều chỉnh cấu hình.
- **Apply ngay plan có replace/destroy:** có thể gây gián đoạn hoặc mất dữ liệu. Dừng lại và điều tra từng hành động.
- **Import trong khi công cụ cũ vẫn apply:** tạo hai writer. Đóng băng nguồn và thực hiện relinquish.
- **Không backup state:** khó khôi phục nếu thao tác import/move sai. Backup và ghi metadata trước khi thay đổi.
- **Import resource dùng chung vào stack ứng dụng:** làm sai ranh giới ownership. Chỉ owner nền tảng quản lý shared resource; stack khác tham chiếu.
- **Dùng `ignore_changes` rộng để làm plan sạch:** che drift và thuộc tính quan trọng. Hiểu từng khác biệt và giới hạn ngoại lệ.
- **Không kiểm tra dependency:** resource được import nhưng workload mất kết nối hoặc quyền. Lập dependency graph và kiểm tra runtime.
- **Xóa state hoặc stack cũ quá sớm:** có thể destroy resource hoặc mất binding cần thiết. Chỉ relinquish theo quy trình được xác minh.
- **Không lưu bằng chứng:** khó truy vết ai đã import và vì sao. Ghi commit, remote ID, state version, plan và approval.

## Checklist lập kế hoạch tiếp nhận tài nguyên

Trước khi import, hãy xác nhận:

**Discovery và ownership**

- Resource type, remote ID, account/project, region và provider đã được xác minh.
- Có owner hiện tại, owner mới và lý do tiếp nhận.
- Đã kiểm tra state/workspace/backend hiện tại và công cụ khác có thể đang quản lý.
- Dependency, consumer và shared resource đã được liệt kê.
- Các thuộc tính quan trọng về network, IAM, encryption, backup và retention đã được ghi nhận.

**Chuẩn bị IaC và state**

- Root module và ranh giới ownership được xác định.
- Provider source, version, alias và identity đúng.
- Backend/state key/workspace đúng và state đã được backup.
- Không có apply hoặc thao tác state cạnh tranh.
- HCL mô tả sát trạng thái thực tế; thay đổi cải tiến được tách riêng khi cần.

**Import và review**

- Import block hoặc CLI import dùng đúng address và remote ID.
- Plan thể hiện import vào resource hiện có.
- Không có create/destroy/replace ngoài dự kiến.
- Các khác biệt thuộc tính đã được giải thích và phê duyệt.
- Plan artifact và state được bảo vệ.

**Cutover và vận hành**

- Công cụ cũ đã relinquish ownership theo cơ chế an toàn.
- Chỉ còn một writer có thẩm quyền.
- Resource và dependency hoạt động bình thường.
- Pipeline mới, monitoring, alert, budget và runbook đã cập nhật.
- Audit record và phương án rollback được lưu.

## Kết luận

Tiếp nhận tài nguyên có sẵn là quá trình nhận diện và chuyển binding quản lý cho IaC, không phải tạo một bản sao mới của tài nguyên. Thành công phụ thuộc vào remote ID chính xác, provider/account/region đúng, HCL phản ánh trạng thái thực tế, state được bảo vệ và ownership không bị trùng lặp.

Quy trình nên bắt đầu bằng inventory và dependency, tiếp theo là chuẩn bị backend/provider, viết cấu hình, import, review plan và xác minh. Nếu resource đang do công cụ khác quản lý, phải đóng băng writer cũ và relinquish ownership trước khi bật writer mới. Khi tách adoption khỏi các cải tiến cấu hình, kiểm tra kỹ hành động replace/destroy và lưu đầy đủ bằng chứng, nhóm có thể đưa hạ tầng hiện hữu vào IaC mà không tạo lại hoặc làm gián đoạn tài nguyên đang vận hành.
