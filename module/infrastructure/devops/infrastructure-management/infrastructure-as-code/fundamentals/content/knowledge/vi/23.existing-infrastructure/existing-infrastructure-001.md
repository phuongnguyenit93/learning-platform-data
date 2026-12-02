# Kiểm kê tài nguyên, quyền sở hữu và công cụ đang quản lý

Khi bắt đầu quản lý một hệ thống bằng Infrastructure as Code (IaC), nhóm thường không làm việc với một môi trường hoàn toàn mới. Hạ tầng có thể đã được tạo qua cloud console, CLI, Terraform, Ansible, Kubernetes, GitOps hoặc các pipeline khác nhau. Một số tài nguyên được chia sẻ giữa nhiều ứng dụng; một số đã không còn người phụ trách; một số khác đang được tự động điều chỉnh bởi dịch vụ runtime.

Trước khi viết mã IaC hoặc import tài nguyên, cần biết hệ thống hiện có những gì, ai chịu trách nhiệm và công cụ nào đang quản lý từng tài nguyên hoặc thuộc tính. Kiểm kê giúp tránh tạo trùng, ghi đè cấu hình, làm mất quyền quản lý hoặc tạo xung đột giữa các công cụ. Đây là bước nền tảng để đưa hạ tầng hiện hữu vào một quy trình có thể kiểm soát và tái tạo.

## 1. Vì sao cần kiểm kê trước khi đưa hạ tầng vào IaC?

Nếu chỉ nhìn vào repository, nhóm có thể thấy một phần cấu hình nhưng không biết toàn bộ tài nguyên đang tồn tại. Ngược lại, nếu chỉ xem cloud inventory, nhóm biết tài nguyên nào có mặt nhưng chưa chắc biết mục đích, owner hoặc cách tài nguyên được tạo ra.

Kiểm kê cần trả lời bốn câu hỏi:

1. **Có những gì?** Tài nguyên, dịch vụ, kết nối, dữ liệu và phụ thuộc nào đang tồn tại?
2. **Ai chịu trách nhiệm?** Nhóm hoặc cá nhân nào sở hữu vận hành, chi phí, dữ liệu và quyết định thay đổi?
3. **Công cụ nào đang quản lý?** Terraform state, Ansible, GitOps, image pipeline, cloud-native controller hay thao tác thủ công nào có quyền ghi?
4. **Trạng thái nào là chuẩn?** Mã nguồn, state, CMDB, cloud inventory hay một controller nào được xem là nguồn thông tin có thẩm quyền cho từng thuộc tính?

Không trả lời được các câu hỏi này có thể dẫn đến việc Terraform tạo một VPC trùng với VPC hiện tại, một nhóm khác tiếp tục quản lý cùng security group, hoặc một resource quan trọng bị xóa vì không có trong state mới.

## 2. Phân biệt inventory, state và cấu hình khai báo

Ba nguồn dữ liệu thường được dùng trong quá trình kiểm kê nhưng có mục đích khác nhau:

- **Inventory tài nguyên:** danh sách những tài nguyên đang tồn tại và thuộc tính quan sát được từ cloud API, nền tảng hoặc hệ thống quản lý tài sản.
- **IaC state:** ánh xạ giữa địa chỉ resource trong cấu hình và định danh tài nguyên thực tế mà một state đang quản lý.
- **Cấu hình khai báo:** mã nguồn mô tả trạng thái mong muốn và các tham số để tạo hoặc cập nhật tài nguyên.

Một resource có trong cloud inventory nhưng không có trong Terraform state có thể là tài nguyên chưa được quản lý, tài nguyên do công cụ khác quản lý hoặc tài nguyên đã bị bỏ quên. Một resource có trong state nhưng không còn tồn tại trên cloud có thể là mapping cũ hoặc tài nguyên đã bị xóa ngoài quy trình. Cần điều tra trước khi quyết định import, bỏ mapping hay tạo lại.

| Nguồn | Trả lời câu hỏi | Giới hạn cần nhớ |
|---|---|---|
| Cloud/provider inventory | Tài nguyên nào đang tồn tại? | Có thể thiếu mục đích, owner và lịch sử thay đổi |
| Terraform state | State này đang quản lý resource address nào? | Không liệt kê toàn bộ tài nguyên trong account; chỉ phản ánh phạm vi state |
| Repository IaC | Mã đang khai báo những gì? | Có thể chưa áp dụng, đã lỗi thời hoặc chưa bao phủ tài nguyên thủ công |
| CMDB/asset register | Ai sở hữu và tài nguyên phục vụ dịch vụ nào? | Có thể không cập nhật kịp trạng thái thực tế |
| Audit log | Ai hoặc công cụ nào đã thay đổi tài nguyên? | Lịch sử có thể bị giới hạn theo retention hoặc dịch vụ |
| GitOps/config management | Công cụ nào đang đồng bộ cấu hình? | Có thể quản lý workload hoặc cấu hình bên trong máy, không phải toàn bộ cloud resource |

Không có một nguồn duy nhất luôn đúng cho mọi câu hỏi. Cần đối chiếu các nguồn, ghi thời điểm lấy dữ liệu và chỉ định nguồn có thẩm quyền theo từng loại thông tin.

## 3. Xác định phạm vi kiểm kê

Trước khi thu thập, cần xác định ranh giới để tránh bỏ sót hoặc kiểm tra ngoài phạm vi:

- Cloud account, subscription, project hoặc tenant.
- Region, zone, cluster và network segment.
- Môi trường dev, staging, production và disaster recovery.
- Nhóm ứng dụng, sản phẩm, business service hoặc cost center.
- Các nền tảng dùng chung như network hub, DNS, identity, logging và registry.
- Hệ thống on-premises, thiết bị mạng hoặc dịch vụ SaaS có kết nối đến cloud.
- Tài nguyên dữ liệu và dịch vụ có yêu cầu retention hoặc tuân thủ riêng.

Nên thống nhất thời điểm snapshot inventory. Nếu các nguồn được lấy vào thời điểm khác nhau, một tài nguyên mới tạo hoặc đã xóa có thể khiến số liệu không khớp. Với hệ thống thay đổi liên tục, ghi timestamp và lặp lại discovery giúp nhận diện tài nguyên mới phát sinh trong lúc kiểm kê.

## 4. Thu thập inventory từ nhiều nguồn

### 4.1. Cloud console, CLI và API

Cloud provider thường cung cấp API hoặc lệnh CLI để liệt kê tài nguyên theo account, region, loại resource và tag. Đây là nguồn hữu ích để phát hiện cả tài nguyên không có trong repository IaC.

Ví dụ với AWS, có thể dùng Resource Groups Tagging API để truy vấn tài nguyên đã được gắn tag trong các region được chỉ định:

```bash
aws resourcegroupstaggingapi get-resources \
  --region ap-southeast-1
```

Lệnh này chỉ trả về tài nguyên phù hợp với phạm vi và khả năng hỗ trợ của API; không nên coi đây là danh sách đầy đủ cho mọi dịch vụ hoặc tài nguyên chưa được tag. Cần kết hợp các dịch vụ inventory chuyên biệt, API theo resource type và việc duyệt account/region.

Với môi trường lớn, có thể sử dụng dịch vụ cloud asset inventory/configuration để lưu lịch sử cấu hình và truy vấn tài nguyên tập trung. Cần xác minh phạm vi account, region, loại tài nguyên và thời gian lưu dữ liệu trước khi kết luận không có resource.

### 4.2. Terraform state và workspace

Terraform state cho biết những resource address đang được một state quản lý. Trong đúng root module và backend đã xác minh, có thể dùng:

```bash
terraform init
terraform workspace show
terraform state list
terraform state show 'aws_vpc.main'
```

`terraform state list` chỉ liệt kê các địa chỉ trong state hiện tại. Nếu tổ chức có nhiều backend, key, workspace hoặc root module, cần kiểm kê từng phạm vi được giao. Không giả định một lần chạy ở thư mục hiện tại bao phủ toàn bộ tổ chức.

`terraform state show` hiển thị thuộc tính của resource trong state và có thể tiết lộ dữ liệu nhạy cảm. Không đưa output nguyên văn vào ticket hoặc log công khai. Khi cần lưu báo cáo, chỉ trích xuất các trường không nhạy cảm và bảo vệ artifact theo chính sách.

Không chạy `terraform apply` chỉ để thu thập inventory. Nếu cần cập nhật thông tin từ provider, dùng quy trình plan/refresh được phê duyệt và review thay đổi trước khi ghi state.

### 4.3. Repository và công cụ quản lý cấu hình

Kiểm tra các repository và pipeline được phép truy cập để xác định:

- Root module, module nguồn, workspace và backend Terraform.
- Phiên bản provider/module và lịch sử apply.
- Ansible inventory, playbook, role và nhóm host.
- Packer template, image build pipeline và image ID được triển khai.
- Kubernetes manifest, Helm chart, Kustomize overlay và GitOps application.
- Cloud CLI script, deployment template hoặc pipeline có thao tác trực tiếp qua API.
- Công cụ policy/remediation có khả năng tự sửa cấu hình.

Một công cụ có thể quản lý một lớp khác nhau. Terraform có thể tạo cluster và node group; GitOps quản lý Deployment và Service bên trong cluster; Ansible cấu hình hệ điều hành; image pipeline tạo image nền. Cần ghi rõ ranh giới thay vì chỉ ghi tên công cụ ở cấp hệ thống.

### 4.4. CMDB, tài liệu vận hành và audit log

CMDB hoặc asset register có thể cung cấp owner, ứng dụng, criticality, cost center, ngày hết hạn và quan hệ dịch vụ. Runbook, sơ đồ kiến trúc và ticket thay đổi giúp giải thích mục đích của tài nguyên.

Audit log giúp xác định ai đã tạo hoặc thay đổi resource và công cụ nào đã gọi API. Tuy nhiên, audit log không nhất thiết lưu vô thời hạn hoặc thể hiện đầy đủ thao tác bên trong máy chủ. Cần đối chiếu với pipeline log và hệ thống quản lý cấu hình khi điều tra nguồn gốc.

## 5. Xác định quyền sở hữu tài nguyên

Một tài nguyên có thể có nhiều bên liên quan nhưng cần phân biệt vai trò:

- **Service owner:** chịu trách nhiệm về kết quả và mức dịch vụ của ứng dụng.
- **Technical/resource owner:** chịu trách nhiệm thiết kế, cấu hình và vận hành tài nguyên.
- **Data owner:** quyết định phân loại, quyền truy cập, retention và phục hồi dữ liệu.
- **Platform owner:** quản lý nền tảng dùng chung và ranh giới giữa các nhóm.
- **Cost owner:** theo dõi ngân sách, phân bổ chi phí và xử lý tài nguyên lãng phí.
- **Change approver:** phê duyệt thay đổi có ảnh hưởng đến dịch vụ hoặc môi trường.

Không nên dùng một trường `owner` chung để thay thế mọi trách nhiệm nếu quy trình cần phân tách. Ví dụ, đội nền tảng có thể sở hữu VPC dùng chung, nhưng đội ứng dụng chịu trách nhiệm workload và đội dữ liệu chịu trách nhiệm database content.

### Metadata ownership nên ghi nhận

Một bộ metadata cơ bản có thể gồm:

| Trường | Mục đích | Ví dụ |
|---|---|---|
| `service` | Dịch vụ sử dụng tài nguyên | `orders-api` |
| `owner_team` | Nhóm chịu trách nhiệm chính | `commerce-platform` |
| `technical_contact` | Kênh liên hệ kỹ thuật | Nhóm trực vận hành hoặc địa chỉ nhóm |
| `environment` | Môi trường | `production` |
| `criticality` | Mức độ quan trọng | `high` |
| `cost_center` | Phân bổ chi phí | `CC-204` |
| `data_classification` | Phân loại dữ liệu | `confidential` |
| `managed_by` | Công cụ hoặc hệ thống quản lý | `terraform`, `gitops`, `ansible` |
| `lifecycle` | Trạng thái vòng đời | `active`, `deprecated`, `temporary` |
| `review_date` | Ngày rà soát tiếp theo | `2026-12-31` |

Tên trường và giá trị cần theo chuẩn tổ chức. Không đặt email cá nhân, token hoặc thông tin nhạy cảm vào tag công khai. Metadata cần được cập nhật cùng quy trình thay đổi và có kiểm tra khi tạo resource mới.

## 6. Xác định công cụ đang quản lý từng tài nguyên

Một resource có thể được nhìn thấy bởi nhiều công cụ nhưng chỉ nên có một chủ sở hữu ghi chính cho mỗi thuộc tính có thể xung đột. Ví dụ, cloud inventory đọc tài nguyên, Terraform quản lý security group, policy scanner kiểm tra rule và cloud remediation service có thể tự sửa rule. Cần phân biệt công cụ quan sát với công cụ có quyền ghi.

Một ma trận quản lý có thể dùng các cột sau:

| Tài nguyên/phạm vi | Công cụ quản lý chính | Công cụ quan sát/kiểm tra | Quyền ghi khác | Ghi chú |
|---|---|---|---|---|
| VPC, subnet, route | Terraform network root module | Cloud inventory, policy scanner | Break-glass console access | Thay đổi qua pull request |
| OS package và file cấu hình | Ansible hoặc image pipeline | Compliance scanner | Cloud-init ở giai đoạn bootstrap | Chọn một owner cho từng thuộc tính |
| Kubernetes Deployment | GitOps controller | Kubernetes API, monitoring | HPA điều chỉnh replicas | Git quản lý desired config, HPA quản lý runtime replicas |
| Database instance | Terraform data platform module | Cloud config inventory | Managed service tự failover | Terraform quản lý cấu hình nền, dịch vụ quản lý trạng thái nội bộ |
| DNS record | DNS IaC module | DNS monitoring | Incident operator trong trường hợp khẩn cấp | Ngoại lệ cần ticket và thời hạn |

Ma trận chỉ là ví dụ. Tổ chức cần điền theo công cụ thực tế và có thể phân nhỏ đến cấp thuộc tính. Một Terraform resource có thể quản lý `min_size`/`max_size`, trong khi autoscaler quản lý `desired_capacity`. Nếu chỉ ghi “Terraform quản lý Auto Scaling Group”, ranh giới này chưa đủ rõ.

### Phân biệt các vai trò của công cụ

- **Authoritative writer:** nguồn duy nhất được phép ghi cấu hình của thuộc tính.
- **Observer:** đọc và hiển thị trạng thái, không thay đổi resource.
- **Policy evaluator:** đánh giá trạng thái và đưa ra finding.
- **Runtime controller:** tự điều chỉnh một tập thuộc tính theo quy tắc đã định.
- **Emergency operator:** có quyền thay đổi tạm thời trong sự cố, phải ghi nhận và đồng bộ sau đó.

Nếu hai công cụ cùng được xem là authoritative writer cho một thuộc tính, cần giải quyết xung đột trước khi đưa resource vào IaC.

## 7. Phát hiện tài nguyên không có owner, orphan và tài nguyên trùng lặp

Inventory thường phát hiện các trường hợp cần điều tra:

- **Unowned resource:** thiếu owner hoặc nhóm phụ trách không còn hoạt động.
- **Orphan resource:** tài nguyên không còn consumer rõ ràng hoặc không có cấu hình quản lý đang được duy trì.
- **Unmanaged resource:** tồn tại trên nền tảng nhưng chưa được đưa vào một hệ thống quản lý có kiểm soát.
- **Duplicate resource:** nhiều tài nguyên có chức năng tương tự do tạo trùng hoặc migration chưa cleanup.
- **Stale resource:** tài nguyên cũ, image, volume, IP hoặc snapshot không còn cần thiết.
- **Conflicting ownership:** nhiều công cụ hoặc nhóm cùng ghi một resource/attribute.

Không nên xóa một resource chỉ vì thiếu tag hoặc không thấy trong repository. Tài nguyên có thể là dependency dùng chung, backup, standby hoặc thành phần DR. Cần kiểm tra network flow, attachment, DNS, API reference, audit history, backup policy và owner trước khi kết luận.

Một quy trình phân loại có thể là:

1. Đánh dấu finding và mức độ tin cậy của dữ liệu.
2. Tra owner, service và dependency từ CMDB, tag, ticket và tài liệu vận hành.
3. Kiểm tra hoạt động gần đây qua metric, log và audit event.
4. Xác nhận với nhóm chịu trách nhiệm.
5. Chọn hành động: gắn owner, tiếp tục quản lý, chuyển giao, đưa vào IaC, đánh dấu deprecated hoặc lập kế hoạch xóa.
6. Chỉ xóa sau khi có phê duyệt, backup/retention phù hợp và kiểm tra consumer.

## 8. Đối chiếu inventory với Terraform state

Khi xác định một resource sẽ được quản lý bằng Terraform, cần so sánh ba thứ: resource đang tồn tại, state dự kiến quản lý và cấu hình khai báo.

| Tình huống | Ý nghĩa có thể có | Hành động tiếp theo |
|---|---|---|
| Có trong cloud, có trong state, có trong mã | Đang được quản lý theo cấu hình | Review plan và owner hiện tại |
| Có trong cloud, không có trong state, không có trong mã | Chưa được quản lý hoặc do công cụ khác tạo | Tìm nguồn gốc, owner và quyết định có đưa vào IaC không |
| Có trong cloud, không có trong state, có trong mã | Có thể là resource mới chưa apply hoặc resource hiện hữu chưa import | Tạo plan và xác minh Terraform dự định create hay import |
| Có trong state, không còn trong cloud | Có thể đã bị xóa ngoài quy trình hoặc state mapping cũ | Refresh/plan có kiểm soát và điều tra trước khi thay đổi state |
| Có trong state, không có trong mã | Có thể resource block bị xóa, bị refactor hoặc state cần bàn giao | Kiểm tra plan destroy và lịch sử refactor |
| Có trong nhiều state | Có nguy cơ hai root module cùng quản lý một resource | Dừng thay đổi, xác định owner và hợp nhất/bàn giao mapping |

Trước khi import, xác nhận resource ID, account/project, region, loại resource và đúng state đích. Import sai state hoặc sai resource có thể làm Terraform quản lý nhầm tài nguyên.

Ví dụ import bằng block:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-production-logs"
}

resource "aws_s3_bucket" "logs" {
  bucket = "company-production-logs"
}
```

Block trên minh họa cách khai báo resource address và ID để Terraform import resource hiện có vào state khi chạy quy trình plan/apply phù hợp. Cấu hình resource phải mô tả đúng thuộc tính hiện tại và cần bổ sung các thuộc tính, policy hoặc lifecycle cần quản lý. Import không tự bảo đảm mã cấu hình đã đầy đủ hay không có thay đổi tiếp theo.

Sau import:

1. Kiểm tra state list và state show trong đúng backend.
2. Chạy plan để xem Terraform còn muốn thay đổi gì.
3. Điều tra mọi diff, đặc biệt replace, destroy, public access, IAM, encryption và retention.
4. Điều chỉnh mã để phản ánh trạng thái được phê duyệt hoặc tạo kế hoạch thay đổi riêng.
5. Chỉ apply khi owner xác nhận hành vi dự kiến.

## 9. Xác định nguồn chuẩn và xử lý nhiều công cụ

Một hệ thống có thể có nhiều nguồn dữ liệu và nhiều công cụ. Cần ghi rõ nguồn nào có thẩm quyền cho từng loại thuộc tính.

Ví dụ:

| Phạm vi | Nguồn chuẩn | Công cụ thực thi | Công cụ kiểm tra |
|---|---|---|---|
| Cloud network topology | Repository IaC đã phê duyệt | Terraform | Cloud inventory, policy scanner |
| OS package baseline | Image pipeline hoặc config repository | Packer/Ansible | Vulnerability scanner |
| Kubernetes workload spec | Git repository | GitOps controller | Kubernetes API, monitoring |
| Runtime replica count | Autoscaling policy/metrics | HPA hoặc autoscaler | Monitoring, policy bounds |
| Cloud resource ownership | CMDB/asset register theo quy trình | Inventory automation cập nhật metadata | Audit và ownership review |

Nếu Terraform quản lý một resource nhưng GitOps cũng ghi cùng thuộc tính, cần chọn một owner hoặc tách thuộc tính rõ ràng. Ví dụ, Terraform có thể tạo cluster và node pool; GitOps quản lý workload; HPA quản lý replica count. Không nên để cả Terraform và HPA cùng liên tục ghi giá trị replica.

Khi chuyển quyền quản lý từ công cụ cũ sang IaC, cần xác định thời điểm dừng writer cũ, cách chuyển state/mapping, người chịu trách nhiệm và điều kiện xác nhận. Trong giai đoạn chuyển tiếp, tránh để hai công cụ cùng apply không phối hợp.

## 10. Đánh giá rủi ro trước khi tiếp nhận tài nguyên hiện hữu

Không phải tài nguyên nào cũng nên import ngay. Có thể phân loại theo mức độ quan trọng và khả năng tiếp nhận:

| Nhóm | Ví dụ | Cách tiếp cận |
|---|---|---|
| Nền tảng dùng chung, critical | VPC hub, DNS lõi, IAM nền tảng, KMS | Kiểm kê kỹ, owner rõ, import theo kế hoạch riêng và review nhiều lớp |
| Dữ liệu quan trọng | Database, bucket dữ liệu, volume | Xác minh backup, retention, encryption, dependency và deletion protection trước |
| Workload ứng dụng | VM, load balancer, security group, cluster | Có thể tiếp nhận theo service/module sau khi xác định owner và consumer |
| Tài nguyên tạm thời | Test instance, preview environment, ephemeral volume | Xác minh lifecycle và automation tạo/xóa; có thể không cần import lâu dài |
| Tài nguyên không rõ owner | IP, disk, snapshot, security group cũ | Điều tra trước; không import hoặc xóa khi chưa biết mục đích |

Đối với resource critical, cần có change window, backup, state backup, người phê duyệt và phương án khôi phục. Import thường không thay đổi tài nguyên cloud, nhưng những lần apply tiếp theo có thể thay đổi hoặc xóa resource nếu cấu hình không khớp.

## 11. Quy trình kiểm kê và bàn giao vào IaC

Một quy trình có thể chia thành các bước:

1. **Xác định phạm vi:** account, region, môi trường, dịch vụ và nền tảng liên quan.
2. **Thu thập inventory:** dùng API/cloud inventory, Terraform state, repository, CMDB và audit log.
3. **Chuẩn hóa định danh:** resource ID, ARN, project, region, tên, loại và tag.
4. **Xác định owner:** service owner, technical owner, data owner và nhóm vận hành.
5. **Xác định công cụ quản lý:** authoritative writer, observer, controller và emergency path.
6. **Đối chiếu trạng thái:** so sánh inventory, state và mã khai báo; đánh dấu unmanaged, orphan, duplicate và conflict.
7. **Đánh giá rủi ro:** dữ liệu, IAM, network, availability, chi phí và khả năng rollback.
8. **Lập kế hoạch tiếp nhận:** chọn module/root module, resource address, backend/state và thứ tự import.
9. **Review và thực hiện:** import hoặc bàn giao theo từng nhóm nhỏ, tạo plan và phê duyệt.
10. **Xác minh và duy trì:** kiểm tra không có diff ngoài ý muốn, cập nhật metadata và đặt lịch rà soát.

Nên bắt đầu với một nhóm resource có owner rõ và rủi ro vừa phải để kiểm chứng quy trình trước khi tiếp nhận network, identity hoặc database lõi.

## 12. Mẫu bảng inventory tối thiểu

Một bản kiểm kê hữu ích có thể dùng cấu trúc:

| Trường | Nội dung cần ghi |
|---|---|
| Resource ID/address | ID provider và địa chỉ IaC nếu đã quản lý |
| Resource type | Loại tài nguyên/dịch vụ |
| Account/project/region | Ranh giới triển khai |
| Environment | Dev, staging, production, DR |
| Service/application | Dịch vụ sử dụng |
| Owner team | Nhóm chịu trách nhiệm |
| Data classification | Mức phân loại dữ liệu nếu có |
| Managed by | Terraform state, Ansible, GitOps, cloud service hoặc manual |
| Authoritative writer | Công cụ được phép ghi cấu hình |
| Dependencies | Consumer, network, identity, storage và dịch vụ liên quan |
| Lifecycle/status | Active, temporary, deprecated, orphan candidate |
| Last observed | Thời điểm inventory được thu thập |
| Evidence/source | API, state, repository, CMDB hoặc audit log |
| Next action | Keep, import, transfer, investigate hoặc decommission |

Không cần thu thập mọi thuộc tính của mọi resource vào một bảng duy nhất. Có thể giữ inventory tổng hợp và liên kết đến chi tiết trong hệ thống chuyên dụng. Tránh lưu secret, private key hoặc nội dung state vào bảng kiểm kê.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ xem repository IaC | Bỏ sót tài nguyên tạo thủ công hoặc do công cụ khác quản lý | Đối chiếu cloud inventory, state và audit log |
| Coi Terraform state là inventory toàn account | Không thấy resource ngoài phạm vi state | Kiểm kê từng account/region và công cụ |
| Import ngay khi thấy resource chưa có state | Nhận nhầm resource hoặc tạo xung đột owner | Xác định ID, owner, nguồn tạo và state đích trước |
| Nhiều state cùng quản lý một resource | Hai pipeline có thể ghi đè nhau | Chọn một state owner và bàn giao có kiểm soát |
| Không ghi owner và lifecycle | Resource bị bỏ quên hoặc không ai phê duyệt xóa | Bắt buộc metadata owner và lịch rà soát |
| Gộp Terraform, Ansible và GitOps thành một owner | Công cụ ghi trùng thuộc tính | Phân định theo resource và thuộc tính |
| Xóa resource thiếu tag | Có thể xóa dependency dùng chung hoặc DR | Điều tra consumer, audit, backup và owner |
| Lưu toàn bộ state show vào ticket | Có nguy cơ lộ secret và thông tin nội bộ | Chỉ lưu trường cần thiết, bảo vệ artifact |
| Không ghi thời điểm inventory | Không biết dữ liệu có còn mới không | Lưu timestamp và lặp lại discovery |

## 14. Danh sách kiểm tra trước khi tiếp nhận hạ tầng hiện hữu

- [ ] Phạm vi account/project, region, môi trường và dịch vụ đã rõ.
- [ ] Inventory được đối chiếu từ cloud API, IaC state, repository và CMDB.
- [ ] Mỗi resource quan trọng có service owner và technical owner.
- [ ] Owner dữ liệu, cost owner và approver được xác định khi cần.
- [ ] Công cụ authoritative writer được xác định theo resource/attribute.
- [ ] Observer, policy evaluator, runtime controller và emergency operator được phân biệt.
- [ ] Tài nguyên unmanaged, orphan, duplicate và conflicting ownership đã được phân loại.
- [ ] Dependency và consumer đã được kiểm tra trước khi import hoặc xóa.
- [ ] Backend, state key, resource ID, account và region của import đã xác minh.
- [ ] Backup/state backup và phương án khôi phục phù hợp với mức rủi ro.
- [ ] Plan sau import không có replace/destroy hoặc thay đổi ngoài ý muốn chưa được giải thích.
- [ ] Metadata ownership, nguồn bằng chứng và thời điểm inventory được lưu.
- [ ] Có owner và lịch rà soát định kỳ cho tài nguyên hiện hữu.

Kiểm kê là bước giúp nhóm hiểu đúng hệ thống trước khi đưa nó vào IaC. Khi tài nguyên, owner, dependency và công cụ quản lý được xác định rõ, nhóm có thể chọn đúng resource để import, tránh hai công cụ cùng ghi một thuộc tính và xử lý tài nguyên mồ côi có trách nhiệm. Inventory cần được duy trì như một hoạt động vận hành liên tục để mã IaC luôn phản ánh đúng ranh giới quản lý của hệ thống.
