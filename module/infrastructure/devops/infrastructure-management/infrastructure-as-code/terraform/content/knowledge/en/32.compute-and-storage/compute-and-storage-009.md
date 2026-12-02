# Xác minh chi phí, tài nguyên còn sót và thứ tự dọn dẹp

Khi kết thúc một môi trường Terraform, việc xóa resource trong cấu hình hoặc thấy lệnh destroy hoàn tất chưa đủ để kết luận hạ tầng đã được dọn sạch. Một số tài nguyên có thể vẫn tồn tại ngoài Terraform state, được giữ lại có chủ đích, được tạo thủ công, hoặc tiếp tục phát sinh chi phí sau khi workload chính đã dừng. Ngược lại, xóa quá sớm một volume, snapshot, backup hay network dependency có thể làm mất dữ liệu hoặc ảnh hưởng hệ thống khác.

Quy trình dọn dẹp cần trả lời ba câu hỏi: chi phí nào đang phát sinh và thuộc về ai; resource nào còn tồn tại hoặc không còn được quản lý trong state; và phải tháo gỡ theo thứ tự nào để không phá vỡ dependency hoặc mất dữ liệu. Terraform giúp quản lý vòng đời resource theo dependency graph, còn inventory cloud, billing data, audit log và kiểm tra vận hành giúp xác nhận kết quả thực tế.

## 1. Vì sao cần kiểm tra sau khi workload đã dừng?

Compute và storage thường tạo ra nhiều chi phí gián tiếp ngoài máy chủ chính:

- Instance hoặc VM còn chạy, kể cả khi không còn request.
- Disk/volume được detach nhưng vẫn được tính phí.
- Snapshot, image và backup giữ lại sau khi xóa instance.
- Public IP, NAT gateway, load balancer hoặc network appliance vẫn tồn tại.
- Provisioned IOPS, throughput hoặc dung lượng storage đã cấp phát.
- Log, metric, artifact và bản sao dữ liệu có retention dài.
- Database, cache, file system hoặc cluster còn ở trạng thái active.
- License, reserved capacity hoặc commitment vẫn còn hiệu lực.

Một môi trường có thể không còn instance nào nhưng vẫn phát sinh phí storage, snapshot, IP, load balancer, NAT hoặc backup. Do đó, cần kiểm tra cả resource đang chạy, resource rời rạc và cam kết chi phí theo chu kỳ.

## 2. Phân biệt ba góc nhìn: Terraform state, cloud inventory và billing

Không có một nguồn dữ liệu duy nhất trả lời đầy đủ câu hỏi dọn dẹp:

| Nguồn | Cho biết điều gì | Giới hạn |
|---|---|---|
| Terraform state | Resource address và ID mà Terraform đang quản lý | Không bao gồm mọi resource tạo ngoài Terraform hoặc đã bị đưa khỏi state |
| Cloud inventory/API | Resource thực tế trong account/project/subscription | Có thể cần quyền, region và dịch vụ inventory phù hợp; dữ liệu có thể cập nhật trễ |
| Billing/cost management | Chi phí được ghi nhận theo account, service, tag, usage và thời gian | Có độ trễ, phân bổ chưa đầy đủ hoặc chi phí dùng chung khó quy về một resource |

Đối chiếu ba góc nhìn giúp phát hiện:

- Resource có trong state và còn tồn tại trên cloud.
- Resource có trong state nhưng cloud resource đã bị xóa ngoài luồng.
- Resource còn trên cloud nhưng không có trong state.
- Resource đã xóa nhưng billing vẫn ghi nhận usage trước đó hoặc khoản phí cam kết.
- Chi phí dùng chung không thể quy trực tiếp cho một resource.

Không coi `terraform state list` là inventory đầy đủ của account. Cũng không coi danh sách resource trong console cloud là bằng chứng resource thuộc module Terraform đang xử lý.

## 3. Lập phạm vi cleanup trước khi thao tác

Trước khi dọn dẹp, xác định rõ:

- Account, project hoặc subscription.
- Region/location và environment.
- Terraform root module, backend key và workspace.
- Các state liên quan có thể cùng quản lý một hệ thống.
- Owner của workload, dữ liệu và network dependency.
- Thời điểm bắt đầu và kết thúc change window.
- Resource được phép xóa, resource phải giữ và resource cần chuyển giao.
- Chính sách backup, retention, legal hold và compliance.

Không dùng tên môi trường hoặc tag đơn lẻ để quyết định xóa. Tên có thể trùng, tag có thể thiếu hoặc đã lỗi thời. Dùng resource ID, account/region, state mapping, owner và audit history để xác nhận đúng đối tượng.

Tạo một cleanup record có phạm vi, người phê duyệt, danh sách resource, lý do giữ/xóa và bằng chứng xác minh. Với môi trường production hoặc dữ liệu quan trọng, cần có owner dữ liệu và owner dịch vụ tham gia quyết định.

## 4. Kiểm kê resource do Terraform quản lý

Trong đúng working directory, backend và workspace, có thể xem resource address:

~~~bash
terraform workspace show
terraform state list
~~~

Để xem thông tin một resource:

~~~bash
terraform state show aws_instance.app
terraform state show aws_ebs_volume.data
~~~

Các lệnh này đọc state hiện tại. Output có thể chứa địa chỉ nội bộ, ID, thuộc tính nhạy cảm hoặc dữ liệu secret; chỉ lưu phần cần thiết trong nơi được bảo vệ.

Đối chiếu từng address với resource ID trên cloud. Nếu module dùng `for_each` hoặc `count`, kiểm tra đầy đủ instance key/index; không bỏ sót resource chỉ vì address không giống tên hiển thị trong console.

## 5. Kiểm kê resource thực tế trên cloud

Inventory nên bao phủ các dịch vụ compute, storage, network và managed service có thể tồn tại độc lập:

| Nhóm | Ví dụ tài nguyên cần rà soát |
|---|---|
| Compute | VM/instance, autoscaling group, VM scale set, node pool, container task |
| Block storage | Disk/volume, attachment, snapshot, image |
| File/object storage | File system, bucket/container, object version, lifecycle rule |
| Database | Instance, cluster, replica, backup, snapshot, read replica |
| Network | Public IP, NAT gateway, load balancer, gateway, endpoint, firewall |
| Observability | Log group, log bucket, metric workspace, trace store |
| Recovery | Backup vault, recovery point, replication copy, archive |
| Platform | Managed cluster, registry, cache, queue hoặc service phụ trợ |

Tìm theo tag, label, resource group, project, owner và thời điểm tạo. Kết hợp truy vấn API/inventory với audit log để nhận diện resource được tạo bởi deployment cụ thể. Resource không có tag không mặc nhiên là resource bỏ quên; cần kiểm tra owner và dependency trước khi xóa.

## 6. Phát hiện orphan resource

Orphan resource là tài nguyên còn tồn tại nhưng không còn được workload hoặc cấu hình quản lý mong đợi sử dụng. Một số ví dụ:

- Volume detach khỏi VM nhưng chưa xóa.
- Snapshot còn tồn tại sau khi volume gốc đã xóa.
- Public IP không còn gắn với interface hoặc load balancer.
- Load balancer còn target rỗng sau khi application đã bị gỡ.
- Disk hoặc file system không còn client mount.
- Backup vault chứa recovery point của môi trường đã kết thúc.
- NAT gateway hoặc endpoint còn tồn tại sau khi subnet/workload bị xóa.
- Resource được tạo thủ công hoặc từ pipeline khác nhưng không còn owner rõ ràng.

Để xác nhận orphan:

1. Xác định resource ID, account/project, region và thời điểm tạo.
2. Kiểm tra tag, label, owner và audit log.
3. Kiểm tra attachment, reference, route, DNS, target hoặc consumer.
4. Tìm xem resource có được state khác hoặc stack khác quản lý không.
5. Kiểm tra backup, retention và yêu cầu lưu dữ liệu.
6. Hỏi owner khi chưa đủ bằng chứng.
7. Chỉ đánh dấu orphan khi không còn dependency hoặc owner xác nhận có thể dọn.

Không xóa resource chỉ vì không thấy trong một Terraform state. Có thể resource thuộc state khác, shared platform hoặc được cố ý quản lý ngoài Terraform.

## 7. Phân loại resource trước khi dọn

Mỗi resource nên được gán một trong các quyết định:

| Quyết định | Ý nghĩa | Hành động |
|---|---|---|
| Delete | Không còn cần và đã được xác nhận | Lập kế hoạch xóa |
| Retain | Phải giữ do dữ liệu, compliance hoặc workload khác | Giữ nguyên và gán owner |
| Snapshot/archive | Cần giữ dữ liệu nhưng không cần resource active | Tạo bản sao, xác minh rồi mới xóa nguồn |
| Transfer | Resource dùng chung hoặc được chuyển cho owner khác | Chuyển quyền quản lý và cập nhật inventory |
| Investigate | Chưa rõ owner, dependency hoặc chi phí | Tạm giữ, tiếp tục điều tra |

Phân loại rõ giúp tránh tình huống cleanup hoàn thành về kỹ thuật nhưng làm mất tài nguyên cần lưu hoặc bỏ sót tài nguyên đang tính phí.

## 8. Xác minh chi phí theo resource và theo dịch vụ

Cost management thường tổng hợp chi phí theo account, service, region, usage type, tag hoặc cost center. Nên kiểm tra cả chi phí chi tiết và xu hướng:

- Chi phí theo ngày/tháng trước và sau thời điểm cleanup.
- Chi phí theo dịch vụ compute, storage, network, database và backup.
- Usage type như GB-month, IOPS, data transfer, public IP-hour hoặc request.
- Resource ID nếu billing provider hỗ trợ chi tiết theo resource.
- Tag phân bổ chi phí như owner, environment, application và cost center.
- Chi phí dùng chung, discount, credit và commitment.

Ví dụ, sau khi xóa VM, bill có thể vẫn tăng do volume, snapshot hoặc public IP còn tồn tại. Nếu chi phí theo service giảm nhưng chưa về 0, cần xác định khoản còn lại có phải commitment, shared service, data transfer hoặc usage đã phát sinh trước thời điểm xóa hay không.

## 9. Hiểu độ trễ và cách tính billing

Billing data thường không cập nhật tức thời. Một số provider hiển thị usage sau vài giờ hoặc vài ngày; chi phí có thể được điều chỉnh khi nhận dữ liệu cuối kỳ. Một số khoản tính theo giờ, một số theo dung lượng trung bình, request, throughput hoặc mức sử dụng.

Khi xác minh:

- Ghi nhận timestamp và timezone của thao tác xóa.
- Chờ chu kỳ cập nhật billing theo provider.
- Phân biệt usage trước và sau cleanup.
- Kiểm tra amortized/unblended cost hoặc phương pháp phân bổ đang dùng.
- Xem discount, credit, reservation và committed use riêng.
- Không kết luận cleanup thất bại chỉ vì invoice chưa giảm ngay.

Đặt một mốc kiểm tra ban đầu sau khi resource đã xóa và một mốc đối soát billing sau khi dữ liệu chi phí hội tụ. Ghi rõ khoảng thời gian quan sát để người đọc hiểu giới hạn của kết quả.

## 10. Các khoản chi phí dễ bị bỏ sót

| Thành phần | Vì sao có thể tiếp tục phát sinh phí |
|---|---|
| Detached disk/volume | Dung lượng vẫn được cấp phát dù không gắn vào VM |
| Snapshot/backup | Bản sao được lưu theo dung lượng và thời gian retention |
| Machine image | Image và snapshot nền có thể còn tồn tại |
| Public IP | Địa chỉ chưa release hoặc đang được giữ |
| NAT gateway | Có thể tính theo thời gian tồn tại và dữ liệu xử lý |
| Load balancer | Listener/target rỗng không đồng nghĩa load balancer đã bị xóa |
| File system | Storage capacity hoặc throughput vẫn được tính |
| Object version | Xóa object hiện tại chưa xóa version cũ hoặc delete marker |
| Log/metric store | Retention và ingestion tiếp tục tạo chi phí |
| Database backup | Backup tự động/manual còn lưu sau khi database bị xóa |
| Data transfer | Egress hoặc inter-zone/inter-region transfer vẫn phát sinh |
| Reservation/commitment | Cam kết chi phí không tự hủy khi resource bị xóa |

Cleanup checklist phải dựa trên catalog dịch vụ thực tế của cloud provider và kiến trúc đang dùng. Bảng trên là danh sách rà soát, không có nghĩa mọi dịch vụ đều tính phí theo cùng một cách.

## 11. Xác định dependency trước khi chọn thứ tự xóa

Terraform xây dựng dependency graph từ các tham chiếu giữa resource và module. Khi destroy, Terraform thường thực hiện theo thứ tự ngược với dependency tạo resource: resource phụ thuộc được gỡ trước, resource mà chúng phụ thuộc được gỡ sau.

Ví dụ:

~~~text
Application / VM
       |
       v
Network interface
       |
       v
Subnet / security policy
       |
       v
VPC / network

VM
 |
 v
Volume attachment
 |
 v
Block volume
 |
 v
Snapshot / backup retention
~~~

Đây là mô hình khái niệm; thứ tự thực tế phụ thuộc provider và dependency trong cấu hình. Volume hoặc snapshot có thể có lifecycle riêng và cần quyết định giữ/xóa độc lập với VM.

Không chỉ dựa vào thứ tự tên resource. Kiểm tra tham chiếu, attachment, service dependency và resource dùng chung trước khi xóa.

## 12. Thứ tự cleanup tổng quát

Một quy trình có kiểm soát thường gồm:

1. Dừng nhận workload mới và thông báo change window.
2. Xác nhận owner, phạm vi và yêu cầu retention.
3. Drain traffic, gỡ consumer hoặc chuyển endpoint nếu cần.
4. Sao lưu dữ liệu, tạo snapshot và xác minh khả năng restore.
5. Dừng ứng dụng, worker, scheduler và compute workload.
6. Detach volume hoặc network interface theo quy trình dịch vụ.
7. Xóa compute resource đã được phê duyệt.
8. Gỡ load balancer, target, public IP, NAT, gateway hoặc network attachment không còn dùng.
9. Xóa volume, file system hoặc database chỉ sau khi xác nhận dữ liệu đã được bảo toàn.
10. Xử lý snapshot, image, backup và log theo retention.
11. Gỡ network resource nền sau cùng khi không còn consumer.
12. Kiểm tra inventory, state và billing sau cleanup.

Thứ tự cụ thể cần điều chỉnh theo dependency graph và loại dịch vụ. Không xóa VPC/subnet hoặc gateway khi còn resource khác đang sử dụng chúng.

## 13. Bảo vệ dữ liệu trước khi xóa compute và storage

Trước khi xóa VM, volume, database hoặc file system, xác nhận:

- Dữ liệu cần giữ, thời gian retention và owner.
- Snapshot/backup đã hoàn tất và có trạng thái thành công.
- Bản backup có thể đọc/restore trong một môi trường thử nghiệm phù hợp.
- Encryption key cần thiết vẫn còn hiệu lực và được bảo vệ.
- Application đã flush dữ liệu và dừng ghi.
- Replication/replica đã đồng bộ hoặc được chuyển giao.
- Legal hold, compliance và policy không yêu cầu lưu bản gốc.

Snapshot thành công không luôn chứng minh backup có thể phục hồi. Với workload quan trọng, kiểm tra restore và tính toàn vẹn dữ liệu trước khi xóa nguồn. Không xóa encryption key khi vẫn còn snapshot hoặc backup cần key đó để decrypt.

## 14. Xử lý volume, disk và attachment

Block storage có thể có vòng đời độc lập với compute:

- Volume được giữ lại khi instance bị terminate.
- Volume detach nhưng chưa delete.
- Attachment còn metadata hoặc đang ở trạng thái detaching.
- Snapshot phụ thuộc volume gốc hoặc policy backup.
- Volume mã hóa phụ thuộc key vẫn còn tồn tại.

Trước khi xóa volume:

1. Xác minh không còn VM hoặc service cần volume.
2. Dừng ghi và unmount theo hệ điều hành.
3. Detach theo quy trình provider.
4. Kiểm tra snapshot/backup và retention.
5. Xác nhận owner đã chấp thuận xóa dữ liệu.
6. Xóa volume và kiểm tra inventory/billing sau đó.

Không force detach chỉ để vượt qua lỗi dependency nếu chưa xác định trạng thái filesystem và workload. Có thể gây corruption hoặc mất dữ liệu chưa flush.

## 15. Xử lý snapshot, image và backup

Snapshot và image thường bị bỏ quên vì không còn gắn trực tiếp với instance. Rà soát:

- Snapshot thủ công và snapshot do backup policy tạo.
- Image/AMI hoặc image version không còn được sử dụng.
- Recovery point trong backup vault.
- Cross-region hoặc cross-account copy.
- Incremental snapshot có quan hệ với chuỗi snapshot.
- Retention policy và legal hold.
- Encryption key, vault lock và quyền restore.

Không xóa snapshot chỉ vì tên chứa môi trường đã ngừng. Snapshot có thể là bản phục hồi cuối cùng hoặc được dùng bởi image khác. Xác minh lineage, owner, retention và khả năng restore trước khi xóa.

## 16. Xử lý object storage và file system

Object storage có thể bật versioning, replication, lifecycle, retention hoặc object lock. Xóa bucket/container có thể thất bại khi còn object/version; ngược lại, xóa version hoặc retention lock sai cách có thể làm mất dữ liệu vĩnh viễn.

Checklist:

- Kiểm tra object versions và delete markers.
- Kiểm tra replication destination và trạng thái đồng bộ.
- Kiểm tra lifecycle transition sang archive/cold tier.
- Xác minh retention, legal hold và object lock.
- Kiểm tra access log, inventory report và consumer còn hoạt động.
- Đánh giá chi phí storage class, retrieval và request.

Với file system, xác minh client mount, process ghi dữ liệu, backup và throughput mode. Unmount ở client và xóa file system là hai thao tác khác nhau; đảm bảo không còn consumer trước khi xóa resource.

## 17. Dọn database và dịch vụ stateful

Database, cache và queue thường có dữ liệu hoặc trạng thái khó tái tạo. Trước cleanup:

- Xác định primary, replica, read replica và cluster member.
- Dừng writer hoặc chuyển traffic.
- Kiểm tra replication lag và consistency.
- Tạo snapshot/backup cuối cùng theo chính sách.
- Lưu endpoint, schema, migration metadata và key cần thiết.
- Xác nhận retention và owner dữ liệu.
- Xóa replica/cluster theo thứ tự provider yêu cầu.
- Xóa backup riêng chỉ khi đã hết retention và được duyệt.

Không xóa database chỉ vì ứng dụng đã scale về zero. Một service có thể tạm dừng nhưng database vẫn cần được giữ cho restore, audit hoặc migration.

## 18. Terraform lifecycle và bảo vệ resource quan trọng

Có thể dùng lifecycle rule để bảo vệ resource khỏi bị destroy ngoài ý muốn:

~~~hcl
resource "aws_ebs_volume" "critical_data" {
  availability_zone = "ap-southeast-1a"
  size              = 200
  type              = "gp3"

  lifecycle {
    prevent_destroy = true
  }
}
~~~

`prevent_destroy` chặn kế hoạch destroy khi lifecycle rule còn được áp dụng trong cấu hình. Đây không phải cơ chế backup và không thay thế quyền truy cập, retention hoặc snapshot. Nếu resource block bị xóa khỏi cấu hình, rule cũng không còn để bảo vệ resource trong lần lập kế hoạch đó; vì vậy cần review thay đổi cấu hình và policy bảo vệ dữ liệu.

`create_before_destroy` có thể giúp giảm downtime khi thay thế một số resource, nhưng có thể làm tăng chi phí tạm thời hoặc không phù hợp với resource cần tên/địa chỉ duy nhất. Không bật mặc định cho mọi resource.

`ignore_changes` có thể che khuất drift ở thuộc tính bị bỏ qua. Không dùng nó như cách cleanup drift hoặc giấu thay đổi ngoài ý muốn.

## 19. Xóa resource bằng Terraform đúng phạm vi

Với resource được Terraform quản lý, thay đổi cấu hình để thể hiện trạng thái đích rồi tạo plan:

~~~bash
terraform plan
~~~

Nếu cần xem kế hoạch destroy cho một root module:

~~~bash
terraform plan -destroy
~~~

Review toàn bộ resource sẽ bị xóa, replacement, dependency và dữ liệu liên quan trước khi apply. Trong môi trường có approval, lưu saved plan và apply chính artifact đã được chấp thuận.

Không chạy `terraform destroy` chỉ vì muốn dọn một resource lẻ mà chưa xác định phạm vi state. Lệnh destroy áp dụng cho các resource Terraform quản lý trong working directory/workspace tương ứng và có thể xóa nhiều thành phần hơn dự kiến.

Không dùng `-target` như phương pháp cleanup mặc định. Targeted operation có thể bỏ qua một phần dependency và làm trạng thái cấu hình khó hiểu; chỉ dùng trong tình huống đặc biệt theo runbook, sau khi hiểu rõ graph và kiểm tra plan.

## 20. Resource còn trên cloud nhưng không còn trong Terraform state

Một resource có thể bị đưa khỏi state do `terraform state rm`, thao tác import/move, state migration hoặc được tạo ngoài Terraform. State removal không xóa resource trên cloud; nó chỉ bỏ mapping quản lý.

Nếu resource cần tiếp tục được quản lý:

- Xác minh resource ID và owner.
- Xác định đúng resource address trong cấu hình.
- Dùng import block hoặc quy trình `terraform import` phù hợp.
- Tạo plan để xác minh mapping và thuộc tính.
- Ghi nhận state change trong change record.

Nếu resource thực sự cần xóa, quyết định xóa phải được quản lý rõ ràng. Có thể import trước để Terraform quản lý rồi tạo plan destroy, hoặc dùng quy trình cloud deletion được phê duyệt khi resource không thuộc state. Không xóa trực tiếp bằng console mà không ghi lại owner, ID và bằng chứng.

## 21. Resource có trong state nhưng không còn trên cloud

Nếu resource đã bị xóa thủ công hoặc bởi dịch vụ khác, Terraform state có thể còn mapping cũ. Chạy plan/refresh trong đúng context để provider phát hiện resource không còn tồn tại và xác định hành động tiếp theo.

Không xóa state entry bằng tay chỉ để làm danh sách sạch. Terraform cần có cơ hội refresh và tính lại plan. Nếu resource phải được tạo lại, plan sẽ đề xuất create; nếu cấu hình đã bỏ resource, cần xác minh trạng thái mong muốn trước khi apply.

Với resource quan trọng, kiểm tra audit log để biết ai xóa, thời điểm và lý do. Việc resource mất khỏi cloud có thể là sự cố hoặc thay đổi ngoài quy trình, không phải dấu hiệu cleanup hợp lệ.

## 22. Dọn network dependency sau compute

Sau khi workload đã dừng và không còn consumer, rà soát:

- Network interface và secondary IP.
- Load balancer, listener, target group/backend pool.
- Public IP hoặc static IP allocation.
- NAT gateway, egress gateway và route.
- Peering, VPN attachment, transit gateway attachment.
- Private endpoint/service endpoint.
- DNS record, private zone association và resolver rule.
- Firewall/security group rule và network ACL.

Không xóa DNS hoặc endpoint ngay nếu client còn cache hoặc traffic đang chuyển sang đích mới. Với migration, có thể cần giữ record trong khoảng TTL và thời gian chuyển tiếp. Không xóa gateway hoặc shared network chỉ vì một workload đã kết thúc.

## 23. Đối chiếu billing sau khi cleanup

Sau khi resource đã được xóa hoặc chuyển giao:

1. Ghi timestamp hoàn tất cleanup.
2. Lưu danh sách resource ID đã xóa, giữ lại và chuyển giao.
3. Kiểm tra inventory/API để xác nhận trạng thái thực tế.
4. Đối chiếu Terraform state để phát hiện mapping còn sót.
5. Kiểm tra billing theo service, region, usage type, tag và resource ID nếu có.
6. Chờ dữ liệu billing cập nhật theo chu kỳ provider.
7. Giải thích khoản phí còn lại: snapshot, backup, storage, commitment, shared service hoặc usage trước thời điểm xóa.
8. Giao owner và deadline cho khoản phí chưa giải quyết.

Một báo cáo cleanup tốt không chỉ nói “đã destroy”. Nó ghi rõ resource nào được xóa, resource nào được giữ, chi phí còn lại thuộc nhóm nào và bằng chứng nào xác nhận kết quả.

## 24. Ví dụ: dọn một môi trường ứng dụng đã ngừng

Giả sử một môi trường gồm VM, volume dữ liệu, load balancer, public IP, NAT gateway, DNS record và snapshot backup.

Trước tiên, owner xác nhận ứng dụng không còn nhận traffic và dữ liệu cần giữ. Nhóm chuyển DNS hoặc traffic nếu cần, dừng ứng dụng, flush dữ liệu và tạo snapshot cuối cùng. Sau khi xác minh snapshot và thời hạn retention, detach volume rồi xóa VM. Tiếp theo, kiểm tra target group/load balancer, public IP và NAT gateway có còn được workload khác dùng không; chỉ gỡ những resource thuộc phạm vi môi trường này.

Volume có thể được giữ để archive hoặc xóa theo quyết định dữ liệu. Snapshot giữ lại theo retention và được gán owner. DNS record được xóa sau khi thời gian chuyển tiếp kết thúc. Cuối cùng, inventory được đối chiếu với Terraform state và billing để tìm volume, snapshot, IP hoặc network resource còn phát sinh phí.

Thứ tự này chỉ là ví dụ. Nếu volume chứa database hoặc NAT gateway dùng chung, thứ tự và quyết định phải thay đổi theo dependency và owner thực tế.

## 25. Các lỗi cleanup thường gặp

| Cách xử lý sai | Hậu quả | Cách xử lý đúng |
|---|---|---|
| Chỉ kiểm tra Terraform state | Bỏ sót resource tạo thủ công hoặc state khác quản lý | Đối chiếu state, cloud inventory và billing |
| Xóa VM trước khi xác minh dữ liệu | Mất dữ liệu hoặc không thể restore | Snapshot/backup và kiểm tra restore trước |
| Xóa volume ngay sau khi detach | Mất dữ liệu cần giữ | Xác nhận owner và retention |
| Giữ snapshot vô thời hạn | Chi phí storage tích lũy | Gán owner, expiry và lifecycle policy |
| Xóa NAT/LB dùng chung | Ảnh hưởng workload khác | Kiểm tra consumer và owner |
| Xóa resource qua console nhưng không cập nhật Terraform | State drift và plan bất ngờ | Ghi change record và reconcile state |
| Dùng state rm để “xóa resource” | Resource vẫn tồn tại trên cloud | Phân biệt state removal với cloud deletion |
| Tin billing cập nhật tức thời | Kết luận sai về chi phí | Xét billing latency và usage window |
| Dùng destroy cho toàn workspace không review | Xóa nhầm resource ngoài phạm vi | Review plan destroy theo đúng state |

## 26. Checklist trước khi dọn dẹp

- [ ] Xác định đúng account/project/subscription, region, backend và workspace.
- [ ] Có owner xác nhận workload đã ngừng hoặc được chuyển giao.
- [ ] Xác định resource shared và dependency còn sử dụng.
- [ ] Có danh sách resource ID, state address và owner.
- [ ] Xác định dữ liệu phải giữ, retention và legal hold.
- [ ] Backup/snapshot hoàn tất và restore được kiểm chứng khi cần.
- [ ] Review plan destroy và thứ tự dependency.
- [ ] Xác nhận public IP, NAT, load balancer, DNS và gateway có thể gỡ.
- [ ] Có approval/change record cho thao tác xóa.
- [ ] Có kế hoạch đối soát inventory và billing sau cleanup.

## 27. Checklist xác nhận cleanup hoàn tất

- [ ] Compute resource trong phạm vi đã được dừng/xóa theo quyết định.
- [ ] Volume/disk và attachment đã được xử lý đúng.
- [ ] Snapshot, image và backup có owner, retention và expiry rõ.
- [ ] Load balancer, public IP, NAT và endpoint không còn dùng đã được gỡ.
- [ ] DNS và route đã được chuyển hoặc xóa sau thời gian chuyển tiếp.
- [ ] Không còn orphan resource chưa có owner.
- [ ] Terraform state phản ánh trạng thái quản lý mong muốn.
- [ ] Cloud inventory xác nhận resource đã xóa hoặc được giữ có chủ đích.
- [ ] Billing được đối soát sau độ trễ dữ liệu.
- [ ] Khoản phí còn lại có giải thích, owner và thời hạn xử lý.
- [ ] Bằng chứng cleanup được lưu trong change record.

## 28. Thực hành tốt

Trước cleanup, xác định phạm vi, owner, dependency và yêu cầu dữ liệu. Đối chiếu Terraform state với cloud inventory để tìm resource còn tồn tại hoặc không còn được quản lý; dùng billing để nhận diện chi phí compute, storage, snapshot, network và commitment còn lại. Phân loại từng resource thành delete, retain, snapshot/archive, transfer hoặc investigate.

Dọn theo dependency graph và theo thứ tự an toàn: ngừng workload, bảo toàn dữ liệu, gỡ consumer/attachment, xóa compute, xử lý storage và backup, rồi mới gỡ network dependency không còn dùng. Review plan destroy trước khi apply, không dùng state removal như cloud deletion và không tự động xóa resource không rõ owner.

Sau cleanup, xác minh bằng cả state, cloud inventory và billing. Ghi lại resource đã xóa/giữ, chi phí còn lại, độ trễ billing và owner xử lý tiếp. Như vậy, kết thúc môi trường Terraform không chỉ là hoàn tất một lệnh destroy mà là xác nhận có bằng chứng rằng hạ tầng, dữ liệu và chi phí đã được xử lý đúng phạm vi.
