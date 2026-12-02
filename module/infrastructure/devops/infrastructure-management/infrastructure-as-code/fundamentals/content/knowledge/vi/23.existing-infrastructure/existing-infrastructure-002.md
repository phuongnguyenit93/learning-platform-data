# Phân biệt tiếp nhận hạ tầng hiện hữu với tạo mới hoàn toàn

Infrastructure as Code thường được áp dụng cho cả hai tình huống: xây dựng môi trường mới và tiếp nhận một hệ thống đã chạy từ trước. Hai tình huống có mục tiêu giống nhau là quản lý hạ tầng bằng mã, nhưng điểm xuất phát và rủi ro rất khác nhau.

Khi tạo mới, mã IaC mô tả tài nguyên cần có và công cụ tạo chúng. Khi tiếp nhận hạ tầng hiện hữu (brownfield adoption), tài nguyên đã tồn tại, đang phục vụ người dùng và có thể chứa dữ liệu quan trọng. Nhóm cần khám phá cấu hình thực tế, xác định quyền sở hữu, đưa đúng tài nguyên vào state và chứng minh rằng lần plan tiếp theo không gây thay thế hoặc xóa ngoài dự kiến.

Tiếp nhận thành công nghĩa là IaC nhận diện và quản lý được tài nguyên hiện tại mà không làm gián đoạn dịch vụ. Việc này đòi hỏi kiểm kê, phân tích phụ thuộc, nhập tài nguyên (import), đối chiếu cấu hình, chia phạm vi quản lý và chuyển giao quyền thay đổi theo từng giai đoạn.

## 1. Hai điểm xuất phát khác nhau

Trong greenfield, nhóm bắt đầu từ yêu cầu và tạo tài nguyên theo cấu hình đã thiết kế. Tên, mạng, quyền, tag và ranh giới state có thể được chuẩn hóa trước khi tài nguyên được tạo.

Trong brownfield, hệ thống đã có trạng thái thực tế. Một số thành phần có thể được tạo thủ công, một số do công cụ khác quản lý, một số được tạo bởi dịch vụ cloud hoặc team khác. Mã IaC cần phản ánh đúng tài nguyên và các quyết định đã được phê duyệt.

| Khía cạnh | Tạo mới hoàn toàn (greenfield) | Tiếp nhận hiện hữu (brownfield) |
|---|---|---|
| Điểm bắt đầu | Yêu cầu và thiết kế | Tài nguyên đang chạy và cấu hình thực tế |
| Tài nguyên | Chưa tồn tại hoặc được tạo trong phạm vi mới | Đã tồn tại, có thể phục vụ production |
| Rủi ro chính | Thiết kế thiếu hoặc cấu hình sai khi tạo | Import sai, thay thế, xóa hoặc làm gián đoạn tài nguyên |
| State | Được tạo khi apply lần đầu | Phải nhận diện và liên kết với resource hiện hữu |
| Cấu hình | Có thể chuẩn hóa trước khi triển khai | Cần khám phá, đối chiếu và xử lý khác biệt |
| Phụ thuộc | Được thiết kế từ đầu | Có thể không được ghi nhận đầy đủ |
| Cách triển khai | Tạo theo từng lớp | Tiếp nhận theo phạm vi nhỏ, xác minh trước khi mở quyền ghi |
| Kiểm thử | Kiểm tra resource mới và dịch vụ | Bảo đảm hành vi không đổi trong quá trình tiếp nhận |

Không nên coi brownfield là một lần apply thông thường. Nếu state chưa biết đến tài nguyên, Terraform có thể đề xuất tạo resource trùng lặp. Nếu cấu hình khai báo không khớp tài nguyên hiện hữu, plan có thể đề xuất update, replace hoặc destroy.

## 2. Xác định phạm vi và quyền sở hữu trước khi import

Trước khi viết resource block hoặc chạy import, hãy xác định chính xác phần hạ tầng nào sẽ được IaC quản lý.

Một hệ thống có thể gồm:

- Tài nguyên do đội nền tảng sở hữu.
- Tài nguyên do đội ứng dụng sở hữu.
- Dịch vụ được cung cấp bởi một nhóm dùng chung.
- Tài nguyên do một công cụ khác quản lý.
- Tài nguyên do nhà cung cấp cloud tự tạo hoặc điều khiển.
- Tài nguyên tạm thời, được tạo tự động và có vòng đời ngắn.

Không phải tài nguyên nào nhìn thấy trong account cũng cần được import. Việc tiếp nhận cần có owner đồng ý và ranh giới trách nhiệm rõ.

Hãy lập danh sách cho từng nhóm tài nguyên:

| Thông tin | Câu hỏi cần trả lời |
|---|---|
| Owner | Nhóm nào chịu trách nhiệm thay đổi và vận hành? |
| Purpose | Tài nguyên phục vụ workload hoặc dịch vụ nào? |
| Environment | Development, staging, production hay shared? |
| Lifecycle | Ai được phép tạo, cập nhật, thay thế và xóa? |
| Dependencies | Tài nguyên nào phụ thuộc vào nó? |
| Existing manager | Có Terraform root, CloudFormation, Ansible hoặc controller khác quản lý không? |
| Data impact | Có lưu dữ liệu hoặc giữ trạng thái quan trọng không? |
| Criticality | Mức ảnh hưởng nếu tài nguyên bị thay đổi hoặc ngừng hoạt động? |

Nếu một resource đang được một state khác quản lý, không import nó vào state mới trước khi giải quyết quyền sở hữu. Hai state cùng quản lý một đối tượng có thể tạo ra các lần apply xung đột và làm mất kiểm soát.

## 3. Khám phá và kiểm kê hạ tầng hiện hữu

Discovery là bước thu thập bằng chứng về tài nguyên thực tế. Không nên dựa hoàn toàn vào tài liệu cũ hoặc trí nhớ của người vận hành.

Các nguồn có thể sử dụng gồm:

- Cloud inventory hoặc resource graph.
- API và CLI của nhà cung cấp.
- Tag và metadata của tài nguyên.
- Cloud audit log và lịch sử thay đổi.
- Terraform state hiện tại nếu có.
- Stack hoặc template của công cụ quản lý khác.
- Dashboard, monitoring và dependency map.
- Tài liệu kiến trúc và runbook của owner.

Kết quả discovery nên tạo thành inventory có thể truy vết, bao gồm resource ID, loại resource, account/project, region, tên, tag, trạng thái, owner và các quan hệ phụ thuộc quan trọng.

Ví dụ một bản ghi inventory:

| Loại tài nguyên | Định danh | Môi trường | Owner | Ghi chú |
|---|---|---|---|---|
| VPC | vpc-0abc123 | Production | Platform | Chứa private subnet |
| Subnet | subnet-0def456 | Production | Platform | Có workload ứng dụng |
| Security group | sg-0123abcd | Production | App Platform | Cho phép HTTPS từ load balancer |
| Database | db-orders-prod | Production | Data Platform | Có dữ liệu quan trọng |
| Load balancer | alb-orders-prod | Production | App Team | Endpoint đang phục vụ người dùng |

Các giá trị trong bảng là ví dụ minh họa. Inventory thực tế phải lấy từ nguồn có thẩm quyền và cần phân biệt resource ID với tên hiển thị, vì tên có thể trùng hoặc thay đổi.

### Kiểm tra tài nguyên bị bỏ sót

Đối chiếu nhiều nguồn để tìm:

- Resource không có tag owner hoặc environment.
- Resource không được ghi trong tài liệu.
- Security rule hoặc route được thêm thủ công.
- Volume, snapshot, DNS record hoặc secret chưa được gắn với workload.
- Tài nguyên đã bị xóa nhưng còn được tham chiếu trong cấu hình.
- Resource được tạo tự động bởi dịch vụ quản lý.

Inventory cần được owner xác nhận trước khi chọn phạm vi import.

## 4. Vẽ dependency và xác định thứ tự tiếp nhận

Tài nguyên hiện hữu hiếm khi độc lập. Một ứng dụng có thể phụ thuộc vào VPC, subnet, security group, load balancer, DNS, IAM role, secret và database.

Sơ đồ phụ thuộc giúp xác định resource nào có thể được tiếp nhận riêng và resource nào cần phối hợp thay đổi.

~~~mermaid
flowchart TD
    DNS["DNS record"] --> LB["Load balancer"]
    LB --> SG["Security group"]
    SG --> APP["Application instances"]
    APP --> DB["Database"]
    APP --> SECRET["Secret manager"]
    APP --> LOG["Logging service"]
    NET["VPC / Subnets"] --> LB
    NET --> APP
    NET --> DB
    IAM["IAM role"] --> APP
    IAM --> SECRET
~~~

Sơ đồ này chỉ minh họa quan hệ thường gặp. Dependency thực tế cần xác minh bằng cấu hình, API và trao đổi với owner.

Một số nguyên tắc:

- Tiếp nhận các thành phần nền tảng ổn định trước, ví dụ network và DNS zone.
- Xác định resource dùng chung trước khi đưa vào state riêng của ứng dụng.
- Xem xét database và storage như tài nguyên có rủi ro dữ liệu cao.
- Xác minh IAM và secret access trước khi chạy test ứng dụng.
- Không thay đổi đồng thời nhiều lớp phụ thuộc nếu chưa có kế hoạch kiểm soát tác động.

Dependency graph cũng giúp phát hiện resource được nhiều ứng dụng dùng chung. Những resource đó có thể cần một root configuration và owner riêng.

## 5. Chọn cách quản lý phù hợp cho từng tài nguyên

Không phải mọi tài nguyên phát hiện được đều phải được import. Có ba lựa chọn phổ biến.

**Import vào state:** khi IaC cần sở hữu vòng đời của resource và owner đồng ý chuyển quyền quản lý.

**Tham chiếu bằng data source:** khi resource tồn tại nhưng thuộc quyền quản lý của nhóm hoặc hệ thống khác. IaC chỉ đọc thông tin cần thiết để cấu hình resource của mình.

**Giữ ngoài phạm vi:** khi resource tạm thời, do dịch vụ tự quản lý hoặc chưa có quyết định tiếp nhận. Cần ghi rõ owner và cách kiểm soát thay đổi.

| Lựa chọn | IaC có quản lý vòng đời? | Khi phù hợp |
|---|---|---|
| Import resource | Có | Nhóm chịu trách nhiệm update và lifecycle |
| Data source/reference | Không, chỉ đọc thông tin | Resource do owner khác quản lý |
| Giữ ngoài phạm vi | Không | Chưa đủ điều kiện hoặc không thuộc trách nhiệm |

Ví dụ Terraform data source:

~~~hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_security_group" "application" {
  name   = "orders-application"
  vpc_id = data.aws_vpc.shared.id
}
~~~

Trong ví dụ này, root configuration đọc VPC dùng chung và tạo security group của ứng dụng. VPC không bị đưa vào state của ứng dụng.

Không dùng data source như cách né tránh chuyển quyền quản lý khi đội hiện tại đã nhận trách nhiệm vận hành resource. Cần quyết định ownership rõ ràng.

## 6. Chuẩn bị state trước khi tiếp nhận

State là nơi Terraform lưu ánh xạ giữa địa chỉ resource trong mã và định danh resource thực tế. Khi tiếp nhận hạ tầng, state cần được tổ chức trước khi import.

Trước tiên xác định:

- Root configuration sẽ sở hữu tài nguyên.
- Backend và workspace đích.
- Quyền đọc, ghi và locking.
- Quy tắc đặt key theo môi trường và phạm vi.
- Danh sách resource đã được owner phê duyệt.
- Resource nào đang nằm trong state khác.
- Quy trình backup và phục hồi.

Không import nhiều resource không liên quan vào một state chỉ vì chúng cùng nằm trong một account. Phạm vi state nên phản ánh ranh giới ownership và vòng đời.

Trước khi thay đổi state:

~~~bash
terraform workspace show
terraform state list
terraform state pull
~~~

Lưu bản backup ở nơi được bảo vệ. State có thể chứa dữ liệu nhạy cảm, nên không commit vào Git hoặc đưa vào ticket không được bảo vệ.

Nếu state đích đã có resource, kiểm tra xem có địa chỉ trùng hoặc resource ID đã được quản lý hay chưa. Không dùng import để tạo thêm binding cho một resource đã được state khác quản lý.

## 7. Viết cấu hình khớp với resource hiện hữu

Sau discovery, tạo resource block phản ánh trạng thái mong muốn đã được xác nhận. Không nên đoán giá trị từ tên resource hoặc chỉ khai báo vài thuộc tính rồi lập tức apply.

Ví dụ một instance hiện hữu:

~~~hcl
resource "aws_instance" "application" {
  ami                    = var.approved_ami_id
  instance_type          = "t3.large"
  subnet_id              = var.application_subnet_id
  vpc_security_group_ids = var.application_security_group_ids

  tags = {
    Name        = "orders-api"
    Environment = "production"
    ManagedBy   = "Terraform"
  }

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Đây là ví dụ minh họa cấu trúc. Khi tiếp nhận instance thật, cần đọc các thuộc tính thực tế như AMI, instance type, subnet, security group, IAM profile, EBS mapping, metadata options và tags. Không áp dụng cấu hình ví dụ trực tiếp vào production.

### Phân biệt thuộc tính cấu hình và thuộc tính do provider tính toán

Một số thuộc tính do cloud/provider tạo ra hoặc chỉ có sau khi resource được tạo. Ví dụ ID, ARN, IP được cấp tự động hoặc trạng thái runtime.

Không cần gán mọi thuộc tính hiển thị từ API vào cấu hình. Hãy xác định thuộc tính nào là input có thể quản lý, thuộc tính nào là computed và thuộc tính nào có thể thay đổi theo thời gian.

### Dùng prevent_destroy đúng phạm vi

Với tài nguyên quan trọng, lifecycle.prevent_destroy có thể thêm một lớp bảo vệ khi resource block còn nằm trong cấu hình:

~~~hcl
lifecycle {
  prevent_destroy = true
}
~~~

Đây không phải cơ chế bảo vệ tuyệt đối. Nếu resource block bị xóa khỏi cấu hình, lifecycle rule cũng không còn được áp dụng theo cách mong đợi. Cần kết hợp review plan, quyền apply, policy và backup.

## 8. Import resource vào Terraform state

Import liên kết địa chỉ resource trong cấu hình với resource ID đang tồn tại. Import không tạo lại tài nguyên và cũng không tự động bảo đảm cấu hình đã khớp hoàn toàn.

Với Terraform hiện đại, có thể dùng import block trong cấu hình:

~~~hcl
import {
  to = aws_instance.application
  id = "i-0123456789abcdef0"
}
~~~

Sau đó chạy:

~~~bash
terraform plan
~~~

Terraform sẽ hiển thị kế hoạch import và các khác biệt cần xử lý. Sau khi review, có thể apply để ghi binding vào state.

Cũng có thể dùng lệnh CLI:

~~~bash
terraform import aws_instance.application i-0123456789abcdef0
~~~

Cú pháp ID phụ thuộc resource và provider. Một số resource cần ID ghép hoặc định dạng riêng; phải kiểm tra tài liệu của resource type đang dùng.

### Import không đồng nghĩa với hoàn tất adoption

Sau import, cần chạy plan và điều chỉnh cấu hình cho khớp trạng thái mong muốn. Nếu plan đề xuất update, replace hoặc destroy, xác định nguyên nhân trước khi apply.

Một quy trình có thể là:

1. Tạo resource block.
2. Khai báo import block hoặc dùng CLI import.
3. Chạy plan để xem binding và khác biệt.
4. Bổ sung các thuộc tính cấu hình cần thiết.
5. Chạy plan lại cho đến khi không còn thay đổi ngoài dự kiến.
6. Review và lưu import record.
7. Chạy plan lần nữa để xác nhận trạng thái ổn định.

Không dùng import để che giấu sự khác biệt giữa cấu hình và thực tế. Mục tiêu là xác lập trạng thái mong muốn có chủ sở hữu và có thể lặp lại.

## 9. Tiếp nhận theo từng nhóm nhỏ

Import toàn bộ account trong một lần làm tăng phạm vi rủi ro và khiến việc điều tra khó khăn. Nên chia theo domain, workload hoặc dependency boundary.

Một trình tự tham khảo:

1. Resource nền tảng ít thay đổi, có owner rõ.
2. Network và DNS dùng chung sau khi thống nhất ownership.
3. IAM role và policy liên quan đến workload.
4. Compute và load balancer.
5. Database, storage và secret sau khi xác minh dữ liệu và quyền.
6. Monitoring, backup và tài nguyên hỗ trợ.

Thứ tự cụ thể phụ thuộc dependency graph. Một số thành phần có thể được import độc lập; một số cần được phối hợp với owner dịch vụ.

Mỗi đợt nên có:

- Danh sách resource và ID.
- Root configuration và state đích.
- Owner phê duyệt.
- Backup state.
- Import plan.
- Kết quả plan sau import.
- Kiểm thử chức năng và bằng chứng.
- Kế hoạch dừng hoặc phục hồi.

Sau mỗi nhóm, xác minh state và plan ổn định trước khi chuyển sang nhóm tiếp theo.

## 10. Xử lý drift có sẵn trước khi adoption

Hạ tầng hiện hữu có thể đã lệch so với tài liệu hoặc chính sách. Nếu import ngay mà chưa hiểu drift, nhóm có thể đưa cấu hình không an toàn vào mã hoặc vô tình đề xuất sửa nhiều thuộc tính.

Phân loại từng khác biệt:

| Loại khác biệt | Cách xử lý |
|---|---|
| Thay đổi đã được phê duyệt và cần duy trì | Cập nhật mã theo trạng thái mong muốn mới |
| Thay đổi ngoài ý muốn | Lập kế hoạch phục hồi theo chính sách và mức rủi ro |
| Thuộc tính do dịch vụ khác điều khiển | Xác định owner; dùng ranh giới quản lý hoặc ignore có giới hạn khi phù hợp |
| Thuộc tính động hoặc computed | Xác minh hành vi provider trước khi đưa vào cấu hình |
| Chưa rõ nguồn gốc | Giữ nguyên, thu thập bằng chứng và yêu cầu owner xác nhận |

Không nên sửa mọi drift ngay trong đợt import đầu tiên. Nếu cần thay đổi có ảnh hưởng, tách thành pull request hoặc change riêng để review tác động.

## 11. Tránh để hai hệ thống cùng quản lý một resource

Một lỗi nghiêm trọng trong brownfield adoption là để Terraform mới và công cụ cũ cùng ghi một resource.

Ví dụ, CloudFormation đang quản lý security group nhưng nhóm import cùng security group vào Terraform. Hai công cụ có thể đưa ra plan khác nhau và ghi đè thay đổi của nhau.

Trước khi chuyển quyền:

1. Xác định công cụ hoặc state hiện đang sở hữu resource.
2. Xác định cách công cụ cũ lưu và cập nhật state.
3. Chọn thời điểm chuyển giao.
4. Ngăn các pipeline cũ tiếp tục ghi trong giai đoạn chuyển.
5. Thực hiện thao tác bàn giao theo tài liệu của công cụ nguồn.
6. Import vào state mới.
7. Chạy plan và kiểm thử.
8. Chỉ mở lại quyền ghi cho công cụ mới sau khi xác minh.

Không được đơn giản xóa resource khỏi template cũ nếu hành động đó có thể xóa resource thật. Cần dùng cơ chế retain, detach hoặc chuyển ownership phù hợp với công cụ nguồn.

## 12. Refactor địa chỉ và cấu trúc module sau khi import

Sau khi resource được import, có thể cần chuyển chúng vào module hoặc tổ chức lại root configuration. Đây là thay đổi địa chỉ state, cần thực hiện riêng và kiểm tra cẩn thận.

Ví dụ moved block:

~~~hcl
moved {
  from = aws_instance.application
  to   = module.application.aws_instance.main
}
~~~

Block này thông báo cho Terraform rằng resource đã chuyển địa chỉ trong cấu hình. Nó giúp giữ binding trong state khi refactor đúng cách.

Không nên đồng thời import hàng loạt, chuyển module, đổi provider alias và đổi backend trong cùng một thay đổi. Tách từng bước giúp phân biệt lỗi import với lỗi refactor hoặc migration.

Khi resource được chia sang nhiều state, cần có kế hoạch chuyển binding rõ ràng và xác minh từng bên. Không để cùng một resource xuất hiện trong nhiều state.

## 13. Bảo vệ dữ liệu và resource có vòng đời nhạy cảm

Database, object storage, volume, encryption key, backup vault và secret cần quy trình tiếp nhận nghiêm ngặt hơn.

Trước khi import:

- Xác định dữ liệu và owner.
- Kiểm tra backup và khả năng restore.
- Xác định retention và deletion protection.
- Xem xét encryption key và quyền sử dụng.
- Kiểm tra replication, failover và maintenance window.
- Xác định thuộc tính nào có thể gây replacement.
- Xác định hành động nào không được phép trong lần apply đầu.

Có thể thêm policy để chặn destroy đối với loại resource quan trọng. Nhưng policy phải được kiểm thử và cần có ngoại lệ được phê duyệt cho trường hợp cần thay thế có kế hoạch.

Không thử import hoặc apply trên resource production có dữ liệu nếu chưa có backup và kế hoạch phục hồi phù hợp.

## 14. Kiểm thử sau khi tiếp nhận

Sau import, cần chứng minh Terraform nhận diện đúng tài nguyên và không đề xuất thay đổi ngoài ý muốn.

Các kiểm tra gồm:

- Resource address có trong state.
- Resource ID khớp với API nền tảng.
- Account, region và provider alias đúng.
- Plan không đề xuất create hoặc destroy ngoài dự kiến.
- Các thuộc tính quan trọng khớp với cấu hình đã phê duyệt.
- Network, IAM và readiness test vẫn đạt.
- Monitoring và backup tiếp tục hoạt động.
- Các hệ thống quản lý cũ không còn ghi cùng resource.

Các lệnh cơ bản:

~~~bash
terraform state list
terraform state show aws_instance.application
terraform plan
~~~

Nếu mục tiêu là tiếp nhận mà không thay đổi hạ tầng, plan ổn định không có thay đổi ngoài dự kiến là một tiêu chí quan trọng. Tuy nhiên, vẫn cần kiểm tra thực tế các hành vi mà provider không thể quan sát đầy đủ.

### Không dùng apply để “thử xem có ổn không”

Plan cần được đọc và review. Nếu có replace hoặc destroy, dừng để điều tra. Không apply chỉ để hoàn tất import.

## 15. Tổ chức CI/CD khi chuyển sang quản lý bằng IaC

Trong giai đoạn adoption, pipeline cần có các guardrail riêng vì tài nguyên đã tồn tại và có thể nhạy cảm.

Một pipeline tham khảo:

~~~mermaid
flowchart TD
    DISCOVERY["Inventory và owner approval"] --> CONFIG["Viết cấu hình và import mapping"]
    CONFIG --> STATIC["Format, validate, lint, policy"]
    STATIC --> BACKUP["Backup state và xác minh backend"]
    BACKUP --> IMPORTPLAN["Import plan"]
    IMPORTPLAN --> REVIEW["Review resource ID và diff"]
    REVIEW --> IMPORT["Import vào state"]
    IMPORT --> VERIFY["State list, state show và normal plan"]
    VERIFY --> TEST["Network, IAM, readiness và backup test"]
    TEST --> GATE{"Không có thay đổi ngoài dự kiến?"}
    GATE -- "Không" --> HOLD["Dừng và điều tra"]
    GATE -- "Có" --> HANDOVER["Chuyển quyền quản lý và mở pipeline"]
~~~

Các kiểm soát cần có:

- Xác minh account, region, backend và workspace trước import.
- Role import có quyền tối thiểu cần thiết.
- Approval của owner resource.
- Backup state trước thao tác thay đổi state.
- Review import ID và địa chỉ đích.
- Chặn plan có destroy/replace không được phê duyệt.
- Giới hạn concurrency theo state.
- Lưu log và evidence theo commit, pipeline run.
- Không mở pipeline apply tự động trước khi hoàn tất adoption.

Trong giai đoạn đầu, có thể chỉ cho phép plan và import theo phê duyệt thủ công. Khi ownership và test đã ổn định, nhóm mới mở rộng quy trình apply tự động phù hợp.

## 16. Các tình huống đặc biệt khi tiếp nhận

### Resource có tên hoặc ID thay đổi

Tên hiển thị có thể không duy nhất. Dùng resource ID chính thức theo provider và xác minh account/region. Không import dựa vào tên gần giống.

### Resource được tạo tự động bởi dịch vụ

Một số dịch vụ tạo resource phụ trợ như network interface, attachment hoặc managed node. Không phải tất cả đều nên import. Kiểm tra tài liệu provider để biết resource nào được quản lý trực tiếp và resource nào thuộc vòng đời của parent resource.

### Resource không hỗ trợ import

Một số resource type hoặc một số trường hợp không hỗ trợ import. Khi đó, cân nhắc data source, giữ ngoài phạm vi hoặc lập kế hoạch thay thế có kiểm soát. Không xóa resource chỉ để tạo lại bằng IaC nếu có thể giữ nguyên.

### Resource đã được import ở state khác

Không import lại. Xác định state owner hiện tại và thống nhất chuyển giao hoặc tham chiếu. Nếu cần di chuyển resource giữa state, dùng quy trình state migration được hỗ trợ và xác minh cả hai phía.

### Resource có thuộc tính không thể đọc đầy đủ

Provider có thể không expose toàn bộ cấu hình thực tế. Cần dùng API hoặc inventory của nền tảng để bổ sung bằng chứng và ghi rõ giới hạn. Không suy luận rằng plan sạch đồng nghĩa mọi thuộc tính đã được quản lý.

## 17. Những lỗi thường gặp khi tiếp nhận hạ tầng hiện hữu

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Import trước khi kiểm kê | Bỏ sót dependency hoặc owner | Hoàn tất inventory và dependency map |
| Import resource đang ở state khác | Hai state cùng quản lý một resource | Xác minh state owner trước |
| Khai báo thiếu thuộc tính quan trọng | Plan đề xuất update hoặc replace | Đối chiếu cấu hình thực tế và schema provider |
| Apply ngay sau import | Có thể thay đổi production ngoài ý muốn | Review plan và test trước apply |
| Import toàn bộ account trong một lần | Phạm vi lỗi lớn và khó rollback | Chia theo domain và nhóm nhỏ |
| Dùng data source cho resource cần chuyển quyền | Không kiểm soát được lifecycle cần thiết | Xác định ownership và chọn import khi phù hợp |
| Xóa template cũ để chuyển quyền | Có thể xóa resource thật | Dùng quy trình retain/detach của công cụ nguồn |
| Bỏ qua drift có sẵn | Đưa trạng thái không an toàn vào mã | Phân loại và xử lý từng khác biệt |
| Chuyển module và import cùng lúc | Khó điều tra sai lệch địa chỉ state | Tách import và refactor |
| Không backup state | Khó phục hồi khi import sai | Backup và xác minh khả năng đọc trước |
| Không kiểm thử sau adoption | Resource có thể được quản lý nhưng dịch vụ bị ảnh hưởng | Chạy network, permission và readiness tests |
| Bật auto-apply quá sớm | Thay đổi ngoài dự kiến được triển khai tự động | Mở quyền ghi sau khi nghiệm thu adoption |

## Danh sách kiểm tra trước khi chuyển hạ tầng hiện hữu sang IaC

- [ ] Phạm vi tài nguyên và owner đã được xác nhận.
- [ ] Inventory có resource ID, account/project, region và trạng thái.
- [ ] Dependency map và tài nguyên dùng chung đã được xem xét.
- [ ] Công cụ hoặc state hiện đang quản lý từng resource đã được xác định.
- [ ] Đã quyết định resource nào import, tham chiếu hoặc giữ ngoài phạm vi.
- [ ] Backend, workspace và ranh giới state đã được thiết kế.
- [ ] State backup đã được tạo và bảo vệ.
- [ ] Cấu hình IaC phản ánh trạng thái thực tế và trạng thái mong muốn đã phê duyệt.
- [ ] Import ID và resource address đã được kiểm tra.
- [ ] Import plan không có thao tác ngoài dự kiến.
- [ ] Sau import, state list và state show khớp resource thật.
- [ ] Normal plan không đề xuất create, replace hoặc destroy ngoài ý muốn.
- [ ] Network, IAM, readiness, backup và monitoring tests đạt.
- [ ] Công cụ quản lý cũ đã bàn giao quyền ghi theo quy trình an toàn.
- [ ] CI/CD có approval, concurrency control và evidence.
- [ ] Chỉ mở auto-apply khi owner đã chấp nhận kết quả adoption.

Tiếp nhận hạ tầng hiện hữu là quá trình chuyển quyền quản lý có kiểm soát. Discovery giúp hiểu tài nguyên và phụ thuộc; inventory cùng owner approval xác định phạm vi; import liên kết resource với state; plan và test chứng minh cấu hình mới không làm thay đổi hành vi ngoài dự kiến. Khi hoàn tất từng nhóm nhỏ và chuyển quyền ghi rõ ràng, IaC có thể trở thành nguồn quản lý đáng tin cậy cho hệ thống đang chạy mà vẫn giữ nguyên tính liên tục của dịch vụ.
