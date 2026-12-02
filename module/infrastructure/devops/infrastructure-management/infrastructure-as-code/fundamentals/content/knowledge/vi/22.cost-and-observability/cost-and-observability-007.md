# Phát hiện tài nguyên bỏ quên và môi trường tạm hết hạn

Trong một nền tảng cloud, tài nguyên có thể được tạo ra cho nhiều mục đích: chạy ứng dụng, thử nghiệm module, kiểm tra pull request, diễn tập sự cố hoặc hỗ trợ một lần migration. Khi công việc kết thúc, không phải tài nguyên nào cũng được xóa. Máy ảo thử nghiệm, disk không còn gắn với máy, load balancer cũ, snapshot, IP public, database staging và môi trường preview có thể tiếp tục tồn tại và phát sinh chi phí.

**Tài nguyên bỏ quên (orphaned resource) là tài nguyên vẫn tồn tại và tiêu thụ chi phí hoặc tạo rủi ro nhưng không còn chủ sở hữu hay mục đích vận hành hợp lệ được xác nhận. Môi trường tạm hết hạn là môi trường được tạo cho một công việc có thời hạn nhưng đã vượt quá thời điểm được phép tồn tại.** Nhóm cần kết hợp inventory, metadata ownership, trạng thái IaC, tín hiệu sử dụng và chính sách thời hạn để nhận diện chúng; sau đó thông báo cho owner, đánh giá dependency và thực hiện cleanup an toàn.

Phát hiện tài nguyên bỏ quên không đơn giản là tìm tài nguyên ít hoạt động rồi xóa. Một database dự phòng có thể ít truy cập nhưng vẫn là thành phần phục hồi quan trọng. Một IP không gắn với máy chủ có thể đang được giữ cho một cutover. Một snapshot cũ có thể là điểm khôi phục duy nhất còn đáp ứng retention. Quy trình phải phân biệt tài nguyên thực sự không còn cần thiết với tài nguyên ít hoạt động nhưng vẫn có mục đích.

## Vì sao tài nguyên bị bỏ quên?

Tài nguyên thường bị bỏ lại sau những hoạt động có thời hạn hoặc khi quyền sở hữu không rõ ràng:

- Môi trường preview được tạo cho pull request nhưng không được xóa khi PR đóng.
- Nhóm tạo máy ảo, database hoặc cluster để thử nghiệm rồi chuyển sang công việc khác.
- Một lần migration tạo volume, snapshot hoặc load balancer tạm nhưng bước cleanup bị bỏ qua.
- Resource được tạo thủ công ngoài IaC và không có owner hoặc ticket liên quan.
- Tên resource thay đổi nhưng tag, inventory hoặc state không được cập nhật.
- Một dự án kết thúc nhưng account, subscription hoặc project vẫn còn hoạt động.
- Pipeline thất bại giữa chừng, tạo được một phần tài nguyên nhưng không hoàn tất bước destroy.
- Một resource bị tách khỏi state hoặc module cũ bị xóa khỏi repository mà không có kế hoạch bàn giao.
- Shared resource được tạo cho một nhóm nhưng không ai nhận trách nhiệm chi phí và vận hành.

Tài nguyên bỏ quên gây ra nhiều loại chi phí. Ngoài chi phí compute và storage, nhóm còn có thể trả tiền cho địa chỉ IP, load balancer, NAT gateway, snapshot, log ingestion, backup retention, license, data transfer và các dịch vụ quản lý. Resource không có owner cũng khó được vá lỗi, giám sát, phân loại dữ liệu hoặc xử lý khi xảy ra sự cố.

## Phân biệt orphaned resource, idle resource và môi trường hết hạn

Ba khái niệm này liên quan nhưng không giống nhau:

| Khái niệm | Ý nghĩa | Ví dụ | Hành động phù hợp |
|---|---|---|---|
| Orphaned resource | Không còn owner hoặc mục đích hợp lệ được xác nhận | Disk không còn gắn với workload, load balancer cũ không có service owner | Xác minh dependency và owner, sau đó cleanup nếu đủ bằng chứng |
| Idle/underutilized resource | Vẫn có owner hoặc mục đích nhưng mức sử dụng thấp | Máy chủ chạy liên tục nhưng CPU gần như không dùng | Đánh giá rightsizing, scale-to-zero hoặc lịch chạy |
| Expired temporary environment | Môi trường tạm đã vượt TTL/lease được cấp | Preview environment của PR đã đóng quá hạn | Thông báo, xác minh, rồi dừng hoặc xóa theo chính sách |

Một tài nguyên idle không tự động là orphan. Một tài nguyên không có traffic trong cuối tuần có thể là hệ thống batch chạy theo lịch. Một môi trường tạm chưa hết TTL không nên bị xóa chỉ vì chưa có hoạt động trong vài giờ. Ngược lại, một môi trường vẫn có traffic nhỏ nhưng đã hết thời hạn và không còn ticket hợp lệ vẫn cần được xem xét.

## Inventory là nền tảng để tìm tài nguyên

Không thể phát hiện tài nguyên bỏ quên nếu nhóm không có danh sách đủ rộng về những gì đang tồn tại. Inventory cần tổng hợp tài nguyên từ nhiều nguồn:

- API hoặc asset inventory của cloud provider.
- Terraform state và danh sách workspace/backend.
- Kubernetes API, cluster inventory và namespace.
- CMDB hoặc hệ thống quản lý service ownership.
- Tag/label metadata như `Owner`, `Environment`, `Project`, `ExpiresAt`.
- Cloud billing, cost allocation và usage report.
- Audit log, event history và deployment record.
- Hệ thống backup, snapshot, certificate, DNS và secret inventory.

Mỗi nguồn có phạm vi và độ trễ riêng. Terraform state chỉ liệt kê tài nguyên mà state đó quản lý; nó không phải inventory toàn cloud. Cloud inventory có thể tìm tài nguyên được tạo thủ công hoặc bởi công cụ khác nhưng không luôn biết resource thuộc ứng dụng nào. Billing report cho thấy chi phí, nhưng thường không giải thích đầy đủ dependency hoặc owner. Vì vậy, cần đối chiếu nhiều nguồn thay vì dựa vào một danh sách duy nhất.

### Các trường dữ liệu nên có trong inventory

| Trường | Mục đích |
|---|---|
| Resource ID/ARN/self link | Định danh ổn định của tài nguyên |
| Resource type | Phân loại compute, storage, network, database, IP, snapshot... |
| Account/project/subscription và region | Xác định phạm vi quản trị và chi phí |
| Name và tags/labels | Hỗ trợ tìm kiếm, phân loại và ownership |
| Owner/team/service | Nhóm chịu trách nhiệm vận hành và chi phí |
| Environment | Production, staging, development, preview hoặc sandbox |
| CreatedAt và LastSeen | Tuổi tài nguyên và lần cuối được inventory quan sát |
| ExpiresAt/TTL | Thời hạn của tài nguyên tạm |
| IaC source/state address | Liên kết với repository, module, workspace và địa chỉ resource |
| Usage signals | CPU, request, connection, IOPS, network hoặc metric phù hợp |
| Cost/CostCenter | Chi phí theo kỳ và đơn vị phân bổ |
| Dependency references | Tài nguyên hoặc dịch vụ đang phụ thuộc vào resource |
| Lifecycle status | Active, pending-expiry, expired, quarantined, cleanup-approved hoặc deleted |

Không phải provider nào cũng cung cấp tất cả trường. Cần ghi nhận nguồn và thời điểm thu thập để người dùng biết dữ liệu có mới hay không. Một inventory không cập nhật trong nhiều ngày có thể khiến thuật toán phân loại nhầm resource vừa được tạo hoặc vừa được chuyển đổi.

## Metadata ownership và quy ước tag

Tag/label giúp liên kết tài nguyên với người chịu trách nhiệm. Nếu mỗi nhóm dùng tên trường khác nhau, hệ thống tổng hợp khó phân bổ chi phí hoặc tìm owner.

Một bộ metadata tối thiểu có thể gồm:

| Tag/label | Ví dụ | Quy tắc |
|---|---|---|
| `Owner` | `team-payments` | Nhóm hoặc service owner có thể liên hệ; tránh dùng tên cá nhân làm owner duy nhất |
| `Service` | `checkout-api` | Tên dịch vụ hoặc hệ thống sử dụng tài nguyên |
| `Environment` | `production`, `staging`, `preview` | Giá trị từ danh mục chuẩn |
| `Project` | `iac-migration` | Mã dự án hoặc workstream |
| `CostCenter` | `CC-1042` | Mã phân bổ chi phí hợp lệ |
| `ManagedBy` | `terraform`, `platform-controller` | Công cụ hoặc hệ thống chịu trách nhiệm quản lý |
| `CreatedAt` | `2026-12-02T10:00:00Z` | Thời điểm tạo theo định dạng thống nhất |
| `ExpiresAt` | `2026-12-09T10:00:00Z` | Thời điểm hết hạn, bắt buộc với tài nguyên tạm |
| `Purpose` | `pr-482-preview` | Lý do tạo resource hoặc liên kết tới công việc |

Ví dụ resource Terraform:

```hcl
locals {
  common_tags = {
    Owner       = "team-payments"
    Service     = "checkout-api"
    Environment = "preview"
    Project     = "pr-482"
    ManagedBy   = "terraform"
    CreatedAt   = "2026-12-02T10:00:00Z"
    ExpiresAt   = "2026-12-09T10:00:00Z"
    Purpose     = "pull-request-preview"
  }
}

resource "aws_instance" "preview" {
  ami           = var.preview_ami
  instance_type = "t3.small"
  tags          = local.common_tags
}
```

Đây là ví dụ minh họa. Với hệ thống thật, `CreatedAt` và `ExpiresAt` nên được tạo tự động từ pipeline hoặc một nguồn thời gian đáng tin cậy, không nhập thủ công theo đồng hồ của máy cá nhân. Một số provider yêu cầu định dạng tag cụ thể hoặc có giới hạn ký tự. Không đưa token, email cá nhân hoặc dữ liệu nhạy cảm vào tag vì metadata có thể hiển thị rộng trong inventory và billing export.

### Tag không phải bằng chứng duy nhất về ownership

Tag có thể thiếu, sai hoặc bị sao chép từ resource khác. Nếu `Owner=team-platform` nhưng team đó không biết tài nguyên tồn tại, tag không tạo ra trách nhiệm thực tế. Nên xác minh ownership bằng cách đối chiếu CMDB, repository, service catalog, deployment record hoặc nhóm chịu trách nhiệm theo account.

Nếu không xác định được owner, inventory nên gán trạng thái `unowned` hoặc `owner-unknown` và mở quy trình điều tra. Không tự động gán tài nguyên vào nhóm có tên gần giống hoặc xóa chỉ vì tag bị thiếu.

## Kết hợp cloud inventory với Terraform state

Terraform state giúp biết tài nguyên nào đang được một root module quản lý. Khi đối chiếu inventory cloud với tập hợp state đã đăng ký, nhóm có thể tìm ra một số ứng viên orphan:

- Tài nguyên xuất hiện trong cloud inventory nhưng không nằm trong bất kỳ state được quản lý nào.
- Tài nguyên có trong state nhưng không còn trong inventory hoặc API trả về không tìm thấy.
- Tài nguyên nằm trong state cũ, workspace không còn owner hoặc repository đã ngừng duy trì.
- Resource có tag `ManagedBy=terraform` nhưng không tìm được source repository/state tương ứng.
- Resource trong state có tag owner hoặc project không khớp với metadata quản lý hiện tại.

Tuy nhiên, “không có trong Terraform state” không đồng nghĩa với orphan. Một số tài nguyên được quản lý bởi CloudFormation, Pulumi, Ansible, Kubernetes controller hoặc dịch vụ managed. Một số resource được cố ý tạo ngoài Terraform như DNS validation record, tài nguyên do nhà cung cấp tự sinh hoặc thành phần shared do platform team quản lý.

Tương tự, resource còn trong state nhưng không thấy trong inventory có thể do quyền API không đủ, region bị bỏ sót, inventory chưa cập nhật hoặc resource đã bị xóa thủ công. Cần xác minh nguyên nhân trước khi thay đổi state hoặc chạy apply.

### Địa chỉ resource và quyền sở hữu state

Mỗi state cần có owner, repository, backend, workspace và quy trình bàn giao rõ. Nếu một stack bị bỏ nhưng state vẫn tồn tại, không nên xóa state để “dọn dẹp”. Trước tiên phải xác định tài nguyên nào đang được quản lý, có cần chuyển quyền sở hữu sang stack khác hay không và việc destroy có được phê duyệt không.

Khi di chuyển resource giữa state, cần dùng quy trình state migration phù hợp và kiểm tra plan sau di chuyển. Không để hai state cùng quản lý một resource vì các lần apply có thể tranh quyền thay đổi hoặc xóa tài nguyên. Cũng không import một resource vào state mới trước khi xác định state cũ đã relinquish quyền quản lý.

## Tín hiệu nhận diện tài nguyên bỏ quên

Không có một thuộc tính đơn lẻ nào chứng minh resource đã bị bỏ quên. Hệ thống nên kết hợp nhiều tín hiệu và chấm điểm hoặc phân loại theo quy tắc.

### Tín hiệu về ownership

- Thiếu tag `Owner`, `Service`, `Project` hoặc `CostCenter` bắt buộc.
- Email/team owner không còn tồn tại hoặc không xác nhận quyền sở hữu.
- Repository hoặc workspace liên quan đã archived mà không có bàn giao.
- Ticket tạo resource đã đóng nhưng tài nguyên vẫn còn và không có lý do duy trì.
- Resource không được đăng ký trong service catalog hoặc CMDB.

### Tín hiệu về thời gian và hoạt động

- `ExpiresAt` đã qua.
- Resource không có traffic, request hoặc kết nối trong một khoảng thời gian phù hợp.
- Máy ảo bị stopped lâu ngày nhưng vẫn giữ disk hoặc IP tính phí.
- Load balancer không có target đang hoạt động.
- Disk không còn gắn với máy hoặc volume attachment nào.
- Snapshot vượt quá retention hoặc không còn nằm trong chuỗi backup được giữ lại.
- Preview environment vẫn tồn tại sau khi pull request đã đóng hoặc merge.

### Tín hiệu về quan hệ và phụ thuộc

- Không có workload, DNS record hoặc dịch vụ nào tham chiếu resource.
- Resource không nằm trong dependency graph của stack đang hoạt động.
- Không có deployment record hoặc change ticket liên quan trong khoảng thời gian xác định.
- Resource được tạo bởi pipeline tạm đã kết thúc.

### Tín hiệu về chi phí

- Chi phí tăng nhưng không có owner hoặc mục đích rõ.
- Tài nguyên có chi phí cố định dù không có usage tương ứng.
- Một project đã kết thúc vẫn có storage, snapshot, IP hoặc logging charge.
- Cost allocation không thể gán khoản chi cho team hoặc service.

Tín hiệu hoạt động thấp cần được diễn giải theo loại tài nguyên. Một backup vault có thể không có traffic thường xuyên nhưng vẫn cần tồn tại; một DNS zone có thể ít thay đổi nhưng là dependency quan trọng. Không áp dụng một ngưỡng “không hoạt động 30 ngày” cho mọi loại resource.

## Phát hiện môi trường tạm hết hạn bằng TTL

TTL (Time To Live) xác định khoảng thời gian một môi trường hoặc tài nguyên tạm được phép tồn tại. Thay vì đợi ai đó nhớ xóa, pipeline tạo môi trường đồng thời ghi lại thời điểm hết hạn. Một scheduler hoặc controller kiểm tra TTL và bắt đầu quy trình thông báo/cleanup.

Ví dụ, môi trường preview của pull request có thể có TTL bảy ngày. Khi PR đóng hoặc merge, môi trường được đánh dấu để xóa sớm. Nếu PR vẫn mở nhưng thời hạn đã hết, owner có thể gia hạn bằng một yêu cầu mới có lý do.

TTL nên là metadata có thể kiểm tra, không chỉ là quy ước trong tên resource. Ví dụ `preview-pr-482` cho biết mục đích nhưng không cho biết khi nào phải xóa. Trường `ExpiresAt` hoặc một lease record riêng giúp scheduler quyết định thời điểm xử lý.

### TTL và lease

- **TTL:** thời điểm hoặc khoảng thời gian tối đa mà tài nguyên được phép tồn tại.
- **Lease:** quyền sử dụng tài nguyên trong một khoảng thời gian, có owner và có thể được gia hạn theo điều kiện.

TTL thường được ghi bằng timestamp tuyệt đối, chẳng hạn `2026-12-09T10:00:00Z`. Lease có thể lưu `issued_at`, `expires_at`, `renewed_by`, `reason` và trạng thái. Với môi trường quan trọng, lease giúp lưu lại ai gia hạn và vì sao.

Không nên chỉ lưu số ngày TTL mà không có thời điểm bắt đầu rõ ràng. Các worker có thể chạy ở timezone khác nhau; dùng UTC và định dạng thời gian chuẩn để tránh sai lệch.

## Vòng đời của môi trường tạm

Một môi trường tạm nên có vòng đời được định nghĩa từ lúc tạo đến khi xóa:

```mermaid
flowchart TD
    A[Pull request hoặc yêu cầu thử nghiệm] --> B[Tạo môi trường qua pipeline]
    B --> C[Gắn Owner, Purpose, CreatedAt, ExpiresAt]
    C --> D[Theo dõi và sử dụng]
    D --> E{PR đóng hoặc TTL sắp hết?}
    E -- Chưa --> D
    E -- Có --> F[Thông báo owner và service]
    F --> G{Có gia hạn hợp lệ?}
    G -- Có --> H[Cập nhật lease và audit]
    H --> D
    G -- Không --> I[Kiểm tra dependency và dữ liệu]
    I --> J[Quarantine/stop nếu policy yêu cầu]
    J --> K[Approval hoặc tự động cleanup theo phạm vi]
    K --> L[Destroy và xác minh]
    L --> M[Đóng inventory, lưu audit và chi phí]
```

Các trạng thái tham khảo:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `active` | Môi trường đang trong thời hạn | Theo dõi usage, cost và owner |
| `expiring-soon` | Sắp hết hạn | Gửi thông báo trước hạn và hướng dẫn gia hạn |
| `expired` | Đã quá TTL | Đưa vào hàng đợi xác minh/cleanup |
| `quarantined` | Đang bị hạn chế hoặc chờ kiểm tra | Ngăn tạo workload mới; giữ dữ liệu theo chính sách |
| `cleanup-approved` | Đã đủ điều kiện và có approval nếu cần | Thực hiện destroy theo dependency |
| `deleting` | Cleanup đang chạy | Theo dõi từng bước và xử lý lỗi |
| `deleted` | Tài nguyên đã được xác minh xóa | Đóng record và giữ audit cần thiết |
| `exception` | Có ngoại lệ TTL còn hiệu lực | Theo dõi owner, lý do và ngày hết hạn ngoại lệ |

TTL không nên kích hoạt lệnh xóa ngay khi timestamp vượt qua mà không có kiểm tra bổ sung. Scheduler cần xác minh resource đúng môi trường tạm, owner và dependency vẫn phù hợp, không có change freeze hoặc incident đang diễn ra.

## Thiết kế cảnh báo trước khi hết hạn

Thông báo trước hạn giúp owner có thời gian lưu dữ liệu, hoàn tất kiểm thử hoặc gia hạn. Lịch thông báo có thể gồm:

- Trước hạn 24 hoặc 48 giờ: thông báo owner, nêu thời điểm hết hạn và chi phí hiện tại.
- Khi hết hạn: tạo finding/ticket và chuyển trạng thái sang `expired`.
- Sau một khoảng grace period: gửi nhắc lại hoặc chuyển cho manager/team owner.
- Trước cleanup: gửi thông báo cuối cùng, liệt kê resource và dependency sẽ bị tác động.
- Sau cleanup: thông báo kết quả, lỗi còn lại và khoản chi dự kiến đã dừng.

Khoảng thời gian phải phù hợp loại môi trường. Một preview environment có thể chỉ cần thông báo ngắn; sandbox chứa dữ liệu kiểm thử quan trọng có thể cần thời gian lưu dài hơn và xác nhận thủ công.

Thông báo cần nêu:

- Tên môi trường và resource chính.
- Owner/team, project và PR/ticket liên quan.
- Thời điểm hết hạn theo UTC.
- Chi phí ước tính hoặc mức tiêu thụ gần đây nếu có dữ liệu đáng tin cậy.
- Các resource phụ thuộc và loại dữ liệu có thể bị xóa.
- Cách gia hạn hoặc yêu cầu giữ lại.
- Thời điểm cleanup dự kiến và người liên hệ.

Không gửi bí mật hoặc toàn bộ cấu hình nhạy cảm qua thông báo. Liên kết tới inventory hoặc ticket có kiểm soát quyền truy cập.

## Gia hạn TTL và quản lý ngoại lệ

Gia hạn không nên là thao tác tùy ý không có dấu vết. Một yêu cầu gia hạn cần ghi:

- Resource/environment ID hoặc lease ID.
- Owner và project/ticket liên quan.
- Lý do cần tiếp tục giữ môi trường.
- Thời gian gia hạn mới.
- Người phê duyệt theo mức chi phí và rủi ro.
- Dữ liệu hoặc dependency cần bảo toàn.
- Ngày xem xét lại tiếp theo.

Nên giới hạn số lần hoặc tổng thời gian gia hạn đối với môi trường preview để tránh biến môi trường tạm thành môi trường dài hạn không có thiết kế vận hành. Nếu cần giữ lâu dài, hãy chuyển nó sang một môi trường được quản lý chính thức với backup, monitoring, ownership, budget và quy trình change phù hợp.

Ngoại lệ có thể cần thiết trong các trường hợp:

- Đang diễn ra incident hoặc điều tra bảo mật.
- Môi trường đang được dùng cho kiểm thử nghiệm thu hoặc migration.
- Cần giữ snapshot theo yêu cầu pháp lý hoặc retention.
- Có dependency của một dự án khác chưa thể chuyển đổi.
- Owner đang thực hiện cutover hoặc failback.

Mỗi ngoại lệ phải có phạm vi, owner, lý do và thời hạn. Ngoại lệ không có expiry sẽ dễ trở thành tài nguyên bỏ quên mới.

## Kiểm tra dependency trước khi cleanup

Một môi trường tạm có thể chứa nhiều resource liên kết: VPC/subnet, security group, instance, disk, database, bucket, DNS, certificate, load balancer, secret và log group. Xóa không đúng thứ tự có thể làm thất bại cleanup hoặc ảnh hưởng tài nguyên dùng chung.

Trước khi destroy, cần:

1. Xác định toàn bộ resource thuộc môi trường theo tag, IaC state, module output và cloud inventory.
2. Xác định dependency giữa resource và những resource bên ngoài đang tham chiếu tới chúng.
3. Phân biệt resource riêng của môi trường với shared resource.
4. Xác định resource chứa dữ liệu cần giữ, snapshot cần bảo tồn hoặc log cần lưu.
5. Kiểm tra DNS, certificate, IP, route, IAM và secret có đang được workload khác sử dụng không.
6. Xác minh không có incident, change freeze hoặc deployment đang chạy.
7. Tạo plan destroy hoặc danh sách hành động cleanup và review trước khi thực thi.

Dependency graph của Terraform thường xác định thứ tự destroy ngược với thứ tự tạo. Nhưng những dependency ngoài Terraform, ví dụ DNS do nhóm khác quản lý hoặc consumer trong account khác, có thể không xuất hiện trong graph. Cần kết hợp inventory và service catalog để tìm các quan hệ này.

### Tài nguyên không nên tự động xóa

Một số loại resource cần quy tắc bảo vệ riêng:

- Database hoặc volume có dữ liệu cần giữ.
- Backup vault, snapshot hoặc object có retention.
- KMS key hoặc secret đang được resource khác dùng.
- Shared VPC, DNS zone, NAT gateway hoặc load balancer.
- IAM role/service account dùng chung.
- Log archive hoặc audit record theo yêu cầu lưu giữ.
- Resource có deletion protection hoặc legal hold.

Tài nguyên này cần được tách khỏi phạm vi cleanup của môi trường tạm hoặc yêu cầu approval chuyên biệt. Không được suy ra rằng một resource thuộc môi trường tạm chỉ vì tag `Project` giống nhau.

## Cleanup bằng Terraform an toàn

Nếu môi trường được quản lý bằng một state riêng, pipeline có thể tạo plan destroy trong đúng workspace và backend sau khi đã xác minh phạm vi.

Ví dụ lệnh theo quy trình kiểm soát:

```bash
terraform init -lockfile=readonly
terraform plan -destroy -out=cleanup.tfplan
terraform show cleanup.tfplan
```

Sau khi plan được review và approval theo chính sách:

```bash
terraform apply -input=false cleanup.tfplan
```

Đây là ví dụ thao tác; pipeline thực tế phải chạy trong đúng root module, backend, workspace và bộ biến của môi trường tạm. Saved plan có thể chứa dữ liệu nhạy cảm và cần được bảo vệ như plan triển khai thông thường.

Không nên chạy `terraform destroy -auto-approve` từ một scheduler tổng quát trên tất cả resource có tag `ExpiresAt` đã qua. Tag có thể sai hoặc resource có dependency ngoài state. Tạo plan, xác minh danh sách resource và chọn approval path phù hợp giúp giảm nguy cơ xóa nhầm.

### Tách state theo môi trường tạm

Mỗi môi trường preview có thể có root module hoặc state key riêng, ví dụ gắn với mã PR hoặc lease ID. Cách này giúp cleanup có phạm vi rõ và tránh destroy resource của môi trường khác.

Tuy nhiên, không nên tạo một state riêng cho từng resource mà không cân nhắc dependency và chi phí vận hành. Cần xác định ranh giới stack hợp lý, shared resource do stack nền tảng quản lý và cách truyền output an toàn.

Khi môi trường bị xóa, giữ lại record audit và trạng thái cuối. Không xóa backend/state record trước khi xác nhận resource đã được xử lý và không còn cần import hoặc điều tra.

## Cleanup resource ngoài Terraform

Inventory có thể phát hiện tài nguyên không thuộc state Terraform hiện tại. Không nên tự động import hoặc xóa chúng chỉ dựa vào chênh lệch inventory.

Quy trình xác minh:

- Tìm công cụ hoặc controller khác có thể đang quản lý resource.
- Tra cứu owner, tag, audit log, creation event và billing project.
- Xác định resource có phải thành phần managed/service-generated hay không.
- Kiểm tra dependency và dữ liệu.
- Liên hệ owner hoặc nhóm nền tảng nếu chưa rõ.
- Tạo change record và plan cleanup riêng.
- Sau khi xóa, cập nhật inventory/CMDB và kiểm tra billing ở kỳ tiếp theo.

Nếu cần đưa resource vào IaC để quản lý, thực hiện import theo quy trình có kiểm soát, sau đó viết cấu hình phù hợp và review plan. Import không tự làm cho resource trở thành an toàn hoặc tự động chuẩn hóa mọi thuộc tính.

## Tự động hóa phát hiện và cleanup

Một hệ thống có thể kết hợp scheduler, inventory, rule engine và pipeline cleanup:

```mermaid
flowchart TD
    A[Cloud inventory và IaC state] --> C[Chuẩn hóa resource metadata]
    B[TTL, usage, cost và audit events] --> C
    C --> D[Phân loại orphan/idle/temporary]
    D --> E{Có dấu hiệu hết hạn hoặc bỏ quên?}
    E -- Không --> F[Tiếp tục theo dõi]
    E -- Có --> G[Xác minh owner và dependency]
    G --> H{Đủ điều kiện cleanup?}
    H -- Không --> I[Tạo ticket hoặc yêu cầu owner xác nhận]
    I --> J[Gia hạn, chuyển owner hoặc giữ lại có lý do]
    H -- Có --> K[Tạo cleanup plan]
    K --> L{Approval theo rủi ro}
    L -- Từ chối --> I
    L -- Cho phép --> M[Thực thi cleanup]
    M --> N[Verify deletion và cập nhật inventory]
    N --> O[Theo dõi cost và lưu audit]
```

Một quy trình tự động nên có các lớp bảo vệ:

- **Discovery:** quét inventory theo account/project/region và nguồn dữ liệu đã đăng ký.
- **Classification:** phân loại theo ownership, TTL, usage, cost và dependency.
- **Notification:** gửi cảnh báo tới owner trước khi hết hạn hoặc trước cleanup.
- **Validation:** kiểm tra shared resource, data retention, incident, freeze và state ownership.
- **Planning:** tạo plan/list hành động có thể review.
- **Approval:** tự động với phạm vi rủi ro thấp đã định nghĩa; thủ công với resource quan trọng hoặc chưa rõ.
- **Execution:** dùng identity giới hạn, idempotent và có log.
- **Verification:** xác nhận resource đã được xóa hoặc dừng đúng, dependency không bị ảnh hưởng và inventory cập nhật.
- **Cost follow-up:** kiểm tra chi phí sau cleanup để phát hiện tài nguyên còn sót.

### Idempotency và retry

Scheduler có thể chạy lặp hoặc job bị retry. Cleanup cần idempotent: nếu resource đã xóa, lần chạy tiếp theo phải nhận biết trạng thái đó và không tạo ra lỗi gây nhầm lẫn. Nếu một bước thất bại giữa chừng, hệ thống cần ghi nhận từng resource đã xử lý, resource còn lại và nguyên nhân lỗi.

Không nên đánh dấu toàn bộ môi trường `deleted` khi chỉ một phần resource đã được xóa. Có thể dùng trạng thái `cleanup-partial` hoặc `cleanup-failed`, rồi tạo tác vụ tiếp tục sau khi owner xử lý dependency còn lại.

## Ví dụ: tự động hết hạn preview environment

Một nhóm tạo môi trường preview cho mỗi pull request. Mỗi môi trường có state riêng và được gắn `Owner`, `Project`, `Environment=preview`, `ExpiresAt` cùng `Purpose` là mã PR.

Quy trình:

1. Khi PR mở, pipeline tạo hạ tầng từ module preview đã được kiểm thử.
2. Pipeline ghi lease với `created_at`, `expires_at`, PR ID, owner và state key.
3. Scheduler chạy mỗi giờ, tìm lease sắp hết hạn hoặc đã hết hạn.
4. Nếu PR đã đóng/merge, môi trường được đánh dấu cleanup sớm.
5. Nếu PR còn mở và chưa hết hạn, tiếp tục theo dõi.
6. Nếu sắp hết hạn, gửi owner thông báo và liên kết tới hướng dẫn gia hạn.
7. Nếu hết hạn, kiểm tra ticket, owner, dependency, database/storage và incident status.
8. Nếu môi trường chỉ chứa dữ liệu thử nghiệm có thể xóa, tạo destroy plan và tự động approve theo policy đã định.
9. Nếu có dữ liệu cần giữ hoặc dependency không rõ, chuyển sang manual review.
10. Sau cleanup, xác minh resource đã xóa, state đã được xử lý, DNS/secret tạm đã thu hồi và inventory được cập nhật.
11. Theo dõi billing để xác nhận không còn chi phí compute, disk, IP hoặc load balancer từ môi trường đó.

Một quy tắc đơn giản có thể là TTL bảy ngày, cảnh báo trước 24 giờ và grace period một ngày. Đây chỉ là ví dụ; thời gian thực tế phải phù hợp với thời lượng review và kiểm thử của nhóm.

## Kiểm soát chi phí và đo lường kết quả

Phát hiện và cleanup cần được liên kết với dữ liệu chi phí. Một tài nguyên bỏ quên có thể có chi phí nhỏ riêng lẻ nhưng tổng hợp thành khoản đáng kể, đặc biệt với storage, snapshot, NAT gateway, IP, load balancer và log ingestion.

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Unowned resource count | Số tài nguyên không xác định được owner |
| Orphan candidate count | Số ứng viên cần xác minh trước cleanup |
| Expired environment count | Số môi trường đã quá TTL |
| Cleanup success rate | Tỷ lệ cleanup hoàn tất và được xác minh |
| Partial cleanup count | Số môi trường còn resource sau lần cleanup |
| Average environment age | Tuổi trung bình của môi trường tạm |
| TTL extension rate | Tỷ lệ môi trường cần gia hạn |
| Unallocated cost | Chi phí không thể gán vào owner/cost center |
| Recovered monthly spend | Chi phí định kỳ ước tính đã tránh được sau cleanup |
| Reappearance rate | Tỷ lệ tài nguyên hoặc môi trường tương tự tái xuất hiện |

Không nên tính “tiết kiệm” bằng toàn bộ chi phí tháng của resource ngay khi có lệnh destroy. Một số chi phí có thể tiếp tục tồn tại do snapshot, log, IP hoặc retention; một số resource đã dừng nhưng vẫn giữ storage. Hãy xác minh billing sau cleanup và phân biệt cost avoided với cost actually removed.

### Ước tính giá trị cleanup

Một ước tính đơn giản cho resource có chi phí ổn định:

\[
\text{Chi phí tránh được} \approx \text{Chi phí theo tháng} \times \text{Số tháng còn lại dự kiến}
\]

Nếu chi phí biến động theo usage, cần dùng dữ liệu usage và rate thực tế thay vì nhân một con số cố định. Với resource có phí phụ thuộc lưu lượng hoặc request, cleanup có thể giảm một phần chi phí nhưng không nhất thiết loại bỏ toàn bộ khoản phí liên quan.

## Quyền và an toàn của quy trình cleanup

Job discovery và job destroy không nên dùng cùng một danh tính quyền rộng.

- **Inventory identity:** quyền đọc tài nguyên, tag, usage và audit log cần thiết.
- **Notification identity:** quyền tạo ticket hoặc gửi thông báo tới owner.
- **Planning identity:** quyền đọc state và provider API cần để lập plan.
- **Cleanup identity:** quyền xóa đúng loại resource trong đúng account/project và phạm vi được phê duyệt.
- **Approval identity:** người hoặc policy được phép chấp thuận thao tác theo mức rủi ro.

Các biện pháp bổ sung:

- Dùng workload identity hoặc credential ngắn hạn.
- Giới hạn cleanup theo account, region, project, environment và resource allowlist.
- Chặn cleanup đối với resource có deletion protection, legal hold hoặc tag bảo vệ.
- Yêu cầu approval cho database, storage chứa dữ liệu, backup, network shared và IAM.
- Không dùng wildcard quyền xóa trên toàn account cho scheduler tổng quát.
- Lưu plan, danh sách resource, người phê duyệt và kết quả thực thi.
- Có cơ chế dừng khẩn cấp để tạm ngưng cleanup toàn hệ thống.
- Kiểm tra kỹ các thao tác destructive trong môi trường thử nghiệm trước khi bật production.

Nếu scheduler hoặc rule engine bị lỗi, hệ thống nên chuyển sang trạng thái an toàn: dừng cleanup và tạo cảnh báo vận hành. Không tự xóa resource khi không thể xác minh owner hoặc dependency.

## Những lỗi thường gặp

- **Xem mọi resource không có trong Terraform state là orphan:** có thể được quản lý bởi công cụ khác hoặc là shared resource. Đối chiếu nhiều nguồn.
- **Xóa resource chỉ vì ít hoạt động:** backup, DNS, standby hoặc batch resource có thể ít usage nhưng vẫn cần thiết. Xét mục đích và dependency.
- **Dựa vào tên để xác định TTL:** tên môi trường không chứa thời điểm hết hạn đáng tin cậy. Dùng timestamp/lease metadata.
- **Không gắn owner và project khi tạo:** sau này không biết ai cần xác nhận hoặc chịu chi phí. Bắt buộc metadata từ pipeline.
- **Gia hạn không giới hạn:** môi trường tạm biến thành môi trường lâu dài không có monitoring/backup. Giới hạn số lần và yêu cầu chuyển sang lifecycle chính thức.
- **Destroy ngay khi TTL hết:** có thể xóa dữ liệu hoặc resource đang phục vụ dependency. Thêm notification, grace period và validation.
- **Chỉ kiểm tra PR đã đóng:** môi trường có thể còn được dùng cho điều tra hoặc release. Xác minh owner và trạng thái công việc.
- **Xóa shared resource cùng môi trường tạm:** tag Project có thể giống nhau nhưng resource dùng chung. Phân định ownership và state boundary.
- **Xóa state trước khi cleanup hoàn tất:** làm mất khả năng Terraform quản lý resource còn sót. Chỉ xử lý state sau khi xác minh.
- **Chỉ đo cost trước cleanup:** chi phí có thể còn do disk, snapshot, IP hoặc log. Kiểm tra inventory và billing sau đó.
- **Không thiết kế retry/idempotency:** job lỗi giữa chừng tạo cleanup một phần khó theo dõi. Lưu trạng thái từng resource và hỗ trợ tiếp tục.
- **Cấp quyền xóa quá rộng:** lỗi scheduler có thể gây tác động diện rộng. Tách identity và giới hạn phạm vi.
- **Không lưu audit:** không thể xác định ai đã yêu cầu, phê duyệt hoặc xóa resource. Ghi đầy đủ bằng chứng.

## Checklist triển khai phát hiện orphan và TTL cleanup

Trước khi bật tự động cleanup, hãy xác nhận:

**Inventory và ownership**

- Có inventory bao phủ account/project/region và loại tài nguyên cần theo dõi.
- Đã đối chiếu cloud inventory, IaC state, CMDB/service catalog, billing và audit log.
- Có chuẩn tag/label cho Owner, Service, Environment, Project, ManagedBy và CostCenter.
- Có trường CreatedAt/ExpiresAt hoặc lease cho tài nguyên tạm.
- Có trạng thái riêng cho owner chưa xác định và resource chưa rõ nguồn quản lý.

**TTL và cảnh báo**

- TTL phù hợp từng loại môi trường và được ghi theo UTC.
- Có cảnh báo trước hạn, grace period và thông báo trước cleanup.
- Gia hạn cần owner, lý do, approval và thời hạn mới.
- Ngoại lệ có scope và expiry; không có suppression vô thời hạn.

**Dependency và cleanup**

- Xác định resource riêng, shared resource và resource chứa dữ liệu.
- Kiểm tra dependency ngoài Terraform state.
- Có plan hoặc danh sách hành động trước destroy.
- Approval phù hợp với loại resource và mức độ rủi ro.
- Cleanup identity có quyền tối thiểu và phạm vi giới hạn.
- Có idempotency, retry có giới hạn, partial-failure state và emergency stop.
- Chỉ xử lý state sau khi resource đã được xác minh.

**Kết quả và chi phí**

- Xác minh resource đã xóa hoặc dừng đúng.
- Inventory, CMDB và lease record được cập nhật.
- DNS, secret, IP, disk, snapshot và log còn sót được kiểm tra.
- Billing được đối chiếu sau cleanup.
- Có chỉ số orphan, expired environment, cleanup success, TTL extension và unallocated cost.
- Audit record lưu yêu cầu, owner, approval, plan và kết quả.

## Kết luận

Phát hiện tài nguyên bỏ quên cần kết hợp inventory, ownership, IaC state, usage, dependency và dữ liệu chi phí. Không có một tín hiệu đơn lẻ như thiếu tag, không có trong state hoặc ít hoạt động đủ để kết luận tài nguyên có thể xóa. Hệ thống cần phân loại ứng viên, xác minh owner và mục đích, rồi chọn hướng xử lý có kiểm soát.

Môi trường tạm nên có TTL hoặc lease ngay từ lúc tạo, kèm cảnh báo trước hạn, quy trình gia hạn và cleanup theo dependency. Tự động hóa có thể xử lý các trường hợp rủi ro thấp, phạm vi rõ và có thể xác minh; resource chứa dữ liệu, shared resource hoặc trường hợp chưa rõ cần review phù hợp. Khi cleanup có quyền tối thiểu, plan, approval, audit và kiểm tra billing sau thực thi, tổ chức có thể giảm chi phí lãng phí mà vẫn bảo vệ dữ liệu và tính ổn định của hạ tầng.
