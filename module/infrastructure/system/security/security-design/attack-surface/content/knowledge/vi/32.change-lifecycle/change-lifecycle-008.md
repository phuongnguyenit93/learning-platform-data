# Decommission service

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Change và lifecycle**. Bài học hướng dẫn cách ngừng và loại bỏ một dịch vụ không còn cần thiết mà không để sót điểm truy cập, danh tính, dữ liệu, tài nguyên cloud hoặc phụ thuộc vận hành. Decommission là một thay đổi có rủi ro: nếu chỉ tắt tiến trình mà không thu hồi các thành phần liên quan, dịch vụ cũ có thể tiếp tục tạo bề mặt tấn công thông qua DNS, tài khoản, API key, bucket, endpoint, pipeline hoặc tài nguyên không còn chủ sở hữu.

## 1. Decommission service là gì?

**Decommission service** là quy trình đưa một dịch vụ ra khỏi hoạt động một cách có kiểm soát, xử lý các phụ thuộc và tài sản liên quan, thu hồi quyền truy cập, bảo toàn dữ liệu cần thiết và xác minh rằng dịch vụ không còn tạo ra rủi ro hoặc gián đoạn cho hệ thống khác.

Cần phân biệt một số trạng thái:

- **Stop:** dừng một tiến trình hoặc instance tạm thời; cấu hình, dữ liệu và khả năng khởi động lại vẫn còn.
- **Disable:** ngăn dịch vụ nhận request hoặc tự khởi động, nhưng tài nguyên và cấu hình có thể vẫn được giữ.
- **Retire:** ngừng cung cấp chức năng hoặc sản phẩm; có thể vẫn còn thời gian chuyển tiếp, hỗ trợ và lưu trữ dữ liệu.
- **Decommission:** hoàn tất việc loại bỏ có kiểm soát các thành phần vận hành, kết nối, danh tính và tài nguyên không còn cần thiết.

Một service có thể được thay thế, hợp nhất, hết vòng đời, không còn người dùng hoặc không còn phù hợp với kiến trúc. Lý do ngừng cần được ghi nhận để xác định dữ liệu nào phải giữ, dịch vụ nào thay thế và ai chịu trách nhiệm.

Decommission không đồng nghĩa xóa mọi dữ liệu ngay lập tức. Log, audit trail, backup, hồ sơ giao dịch hoặc dữ liệu phải lưu theo hợp đồng và pháp luật có thể cần được bảo toàn trong thời hạn quy định. Việc giữ lại phải có mục đích, quyền truy cập, thời hạn và biện pháp bảo vệ rõ ràng.

## 2. Vì sao dịch vụ không dùng vẫn là rủi ro?

Một dịch vụ không còn được sử dụng thường ít được cập nhật và giám sát, nhưng vẫn có thể tồn tại listener, public IP, DNS record, credential hoặc quyền truy cập. Kẻ tấn công có thể tìm các tài sản bị bỏ quên vì chúng thường có owner không rõ ràng và cấu hình lỗi thời.

| Thành phần còn sót | Rủi ro |
|---|---|
| Public endpoint hoặc load balancer | Dịch vụ cũ vẫn có thể bị dò quét hoặc khai thác |
| DNS record trỏ đến tài nguyên đã xóa | Dangling DNS hoặc subdomain takeover nếu đích có thể được đăng ký lại |
| Service account, API key, token hoặc certificate | Credential cũ vẫn có thể được dùng để truy cập hệ thống |
| Firewall rule, security group hoặc route | Mở đường kết nối không còn mục đích và tạo pivot point |
| Bucket, database, snapshot hoặc volume | Dữ liệu nhạy cảm tồn tại ngoài quy trình owner và retention |
| Webhook, queue subscription hoặc scheduled job | Tác vụ cũ tiếp tục nhận hoặc gửi dữ liệu, tạo side effect |
| CI/CD pipeline, deployment manifest hoặc image | Dịch vụ có thể bị triển khai lại ngoài dự kiến hoặc artifact cũ tiếp tục tồn tại |
| Monitoring agent và integration | Alert sai, lộ telemetry hoặc tạo tài khoản tích hợp không cần thiết |
| Tài khoản vendor hoặc OAuth application | Bên thứ ba vẫn giữ quyền truy cập sau khi dịch vụ chấm dứt |

Tài sản không có lưu lượng trong một khoảng thời gian chưa chắc là không còn cần thiết. Một dịch vụ có thể chạy theo tháng, theo quý, phục vụ quy trình khẩn cấp hoặc chỉ được gọi trong tình huống đặc biệt. Cần xác minh với owner và phụ thuộc trước khi ngừng.

## 3. Xác định phạm vi và quyền sở hữu

Trước khi thay đổi, xác định chính xác service, môi trường, phiên bản, tài khoản cloud, cluster, region, domain và owner. Không dựa riêng vào tên hiển thị hoặc một máy chủ; một dịch vụ logic có thể gồm nhiều thành phần phân tán.

Kiểm kê tối thiểu cần có:

| Nhóm | Những gì cần xác định |
|---|---|
| Service identity | Service ID, tên, môi trường, version, business owner và technical owner |
| Compute | VM, container, pod, serverless function, process, autoscaling group và runner |
| Network | Listener, public/private IP, load balancer, firewall, security group, route và peering |
| Naming | DNS A/AAAA/CNAME, hostname, certificate, service discovery và domain phụ |
| Identity | User, service account, IAM role, OAuth client, API key, token, certificate và trust relationship |
| Data | Database, schema, bucket, volume, cache, queue, backup, snapshot và log |
| Integration | API client, webhook, event subscription, message topic, partner endpoint và SaaS connector |
| Delivery | Repository, pipeline, deployment manifest, IaC module, container image và package |
| Operations | Monitoring, alert, dashboard, runbook, on-call, backup job và scheduled task |
| Compliance | Retention, legal hold, audit, hợp đồng, quyền riêng tư và nghĩa vụ với khách hàng |

Mỗi tài sản phải có owner hoặc người xác nhận. Nếu chưa xác định được owner, không tự động xóa tài nguyên; cần chuyển sang quy trình điều tra tài sản mồ côi và xin quyết định có thẩm quyền.

## 4. Lập bản đồ phụ thuộc trước khi ngừng

Một dịch vụ có thể được gọi bởi nhiều thành phần mà không xuất hiện trong sơ đồ kiến trúc ban đầu. Hãy xác định phụ thuộc theo cả chiều vào và chiều ra:

- Client, ứng dụng di động, frontend, API gateway và đối tác nào đang gọi service?
- Service nào gọi API hoặc đọc dữ liệu từ service sắp ngừng?
- Có batch job, cron, queue consumer, webhook hoặc quy trình đối soát nào phụ thuộc không?
- DNS, service discovery, certificate pinning hoặc cấu hình client có tham chiếu endpoint không?
- Pipeline có triển khai lại service hoặc tạo tài nguyên liên quan không?
- Có shared database, shared storage, shared account hoặc shared network rule không?
- Có quy trình nghiệp vụ, báo cáo, backup, audit hoặc điều tra sự cố cần dữ liệu của service không?

Kết hợp inventory, flow log, API gateway log, DNS query, tracing, message broker metrics, repository search và trao đổi với owner. Dữ liệu quan sát cần bao phủ chu kỳ nghiệp vụ đủ dài; không thấy traffic trong một ngày không chứng minh không còn phụ thuộc.

Ví dụ sơ đồ phụ thuộc:

```mermaid
flowchart LR
    C[Web client / Partner] --> G[API gateway]
    G --> S[Service planned for retirement]
    S --> D[(Database)]
    S --> Q[(Message queue)]
    J[Scheduled job] --> S
    S --> H[Third-party webhook]
    N[Replacement service] -. migration target .-> D
```

Trước khi ngừng, cần chuyển client và job sang replacement service hoặc xác nhận chức năng đã kết thúc. Database và queue có thể dùng chung; không được xóa chúng chỉ vì một service ngừng hoạt động.

## 5. Phê duyệt và kế hoạch decommission

Decommission cần có change record với phạm vi, lý do, rủi ro, kế hoạch chuyển đổi, thời điểm, người phê duyệt và cách rollback. Các bên liên quan có thể gồm service owner, application owner, platform/SRE, security, data owner, compliance/privacy, finance và nhà cung cấp.

Kế hoạch cần nêu:

1. Service và toàn bộ tài sản thuộc phạm vi.
2. Lý do ngừng và dịch vụ thay thế hoặc xác nhận không còn nhu cầu.
3. Danh sách client, integration, data flow và phụ thuộc cần chuyển hoặc chấm dứt.
4. Kế hoạch thông báo người dùng, đối tác và nhóm vận hành.
5. Cách xử lý dữ liệu, backup, legal hold và retention.
6. Thứ tự disable, drain, revoke, remove và verify.
7. Thời điểm thay đổi, cửa sổ bảo trì và tiêu chí dừng.
8. Rủi ro còn lại, biện pháp bù và người chấp nhận nếu cần.
9. Điều kiện rollback và thời hạn giữ khả năng khôi phục.
10. Bằng chứng cần thu thập để xác nhận hoàn tất.

Không tiến hành xóa tài nguyên không thể khôi phục trước khi owner dữ liệu xác nhận việc lưu giữ, xuất dữ liệu và legal hold. Nếu phụ thuộc chưa rõ, hoãn bước phá hủy và tiếp tục điều tra.

## 6. Trình tự decommission an toàn

Một quy trình tham khảo gồm các giai đoạn sau.

### Giai đoạn 1: Chuẩn bị và chuyển đổi

- Xác nhận replacement service hoặc kế hoạch kết thúc nghiệp vụ.
- Di chuyển client, API route, DNS consumer, scheduled job và webhook sang đích mới.
- Chuyển dữ liệu cần thiết, kiểm tra tính toàn vẹn và đối soát kết quả.
- Cập nhật tài liệu, runbook, monitoring và quy trình hỗ trợ.
- Thông báo cho người dùng, đối tác và nhóm vận hành theo kế hoạch.

### Giai đoạn 2: Disable có kiểm soát

- Ngừng nhận traffic mới bằng gateway, routing hoặc service discovery.
- Dừng tạo giao dịch hoặc job mới nếu phù hợp.
- Drain request, queue và worker đang xử lý; xử lý message chưa hoàn tất.
- Theo dõi lỗi, retry, dead-letter queue và traffic còn tiếp tục đến endpoint cũ.
- Giữ khả năng rollback trong khoảng thời gian đã phê duyệt.

### Giai đoạn 3: Thu hồi truy cập và kết nối

- Thu hồi service account, IAM role, API key, OAuth grant, token, certificate và trust relationship không còn cần.
- Xóa webhook subscription, partner integration, queue binding và scheduled task cũ.
- Gỡ firewall rule, security group, route, NAT mapping và listener liên quan.
- Cập nhật hoặc xóa DNS record theo thứ tự an toàn, tránh dangling record.
- Thu hồi quyền quản trị và tài khoản vendor liên quan.

### Giai đoạn 4: Xử lý dữ liệu và tài nguyên

- Xuất hoặc chuyển dữ liệu cần giữ đến nơi có owner và kiểm soát phù hợp.
- Áp dụng retention, legal hold và quy trình xóa đã được phê duyệt.
- Xóa hoặc archive database, bucket, volume, snapshot và backup khi đủ điều kiện.
- Gỡ compute, container, serverless function, load balancer, public IP và tài nguyên cloud không còn dùng.
- Gỡ artifact, image, deployment manifest hoặc pipeline trigger không còn cần; giữ bằng chứng phát hành theo chính sách.

### Giai đoạn 5: Xác minh và đóng thay đổi

- Kiểm tra service không còn listener hoặc endpoint hoạt động ngoài dự kiến.
- Xác minh credential đã bị thu hồi và không còn principal cũ có quyền.
- Xác nhận DNS, route, firewall và public exposure không còn đường truy cập.
- Kiểm tra dữ liệu đã được chuyển, lưu giữ hoặc xóa đúng chính sách.
- Kiểm tra client, job và integration đã chuyển sang replacement hoặc được chấm dứt.
- Cập nhật inventory, ownership, CMDB, sơ đồ kiến trúc, runbook và risk register.
- Lưu bằng chứng, kết quả retest, người xác nhận và thời điểm hoàn tất.

## 7. Quản lý dữ liệu, backup và nghĩa vụ lưu giữ

Trước khi xóa database hoặc storage, phân loại dữ liệu và xác định chủ sở hữu. Cần kiểm tra:

- Dữ liệu nào phải chuyển sang dịch vụ thay thế?
- Dữ liệu nào phải giữ vì hợp đồng, thuế, kiểm toán, điều tra hoặc legal hold?
- Dữ liệu nào có thể xóa ngay và dữ liệu nào phải chờ hết retention?
- Backup, snapshot, replica, export, cache và bản sao ở bên thứ ba nằm ở đâu?
- Ai được truy cập bản lưu và thời hạn lưu trữ là bao lâu?
- Việc xóa có cần bằng chứng hoặc xác nhận của nhà cung cấp không?

Mã hóa dữ liệu lưu trữ và quản lý khóa trong suốt thời gian retention. Nếu cần xóa bằng crypto-erasure, phải xác nhận phạm vi khóa, bản sao và khả năng khôi phục. Không xóa khóa mã hóa hoặc backup trước khi xác nhận không còn nghĩa vụ khôi phục hoặc lưu trữ.

Log và audit trail có thể cần được giữ lại để điều tra sau khi service ngừng. Tách dữ liệu audit khỏi quyền vận hành của service đã ngừng, giới hạn truy cập và bảo đảm retention theo chính sách. Không giữ dữ liệu vô thời hạn chỉ vì chi phí lưu trữ thấp.

## 8. Thu hồi danh tính, secret và chứng thư

Credential của service cũ có thể vẫn được dùng sau khi compute đã tắt. Lập danh sách tất cả principal và bí mật có liên quan:

- Service account, IAM role, workload identity và trust policy.
- API key, client secret, OAuth refresh token và delegated consent.
- SSH key, certificate, mTLS identity và signing key riêng của service.
- Database user, message broker credential, storage access key.
- Webhook signing secret và credential của đối tác.
- Tài khoản quản trị, automation user và vendor account.

Thu hồi hoặc vô hiệu hóa credential sau khi đã chuyển workload và xác nhận không còn phụ thuộc hợp lệ. Nếu secret được dùng chung, không xóa mù quáng; phải xác định consumer khác, xoay secret và cập nhật các hệ thống còn sử dụng. Kiểm tra audit log để xác nhận credential cũ không còn được chấp nhận.

Xóa secret khỏi secret manager hoặc repository theo quy trình phù hợp, nhưng lưu metadata audit cần thiết như secret ID, owner, thời điểm thu hồi và trạng thái rotation. Không đưa giá trị secret vào change record.

## 9. DNS, endpoint và nguy cơ dangling resource

DNS và endpoint cần được xử lý cẩn thận vì một record cũ có thể trỏ đến dịch vụ cloud đã bị xóa hoặc tài nguyên bên ngoài có thể được đăng ký lại. Điều này tạo nguy cơ subdomain takeover hoặc định tuyến traffic đến một đích không còn thuộc quyền kiểm soát.

Trước khi gỡ endpoint:

1. Xác định tất cả A, AAAA, CNAME, SRV, TXT và wildcard record liên quan.
2. Kiểm tra record được dùng bởi client, certificate validation, email, service discovery hoặc đối tác.
3. Chuyển consumer sang endpoint mới và xác nhận không còn traffic hợp lệ.
4. Gỡ mapping ở load balancer, CDN, API gateway hoặc platform provider theo đúng thứ tự.
5. Xóa DNS record không còn cần và xác minh authoritative DNS cùng resolver cache theo TTL.
6. Kiểm tra hostname cũ không còn trỏ đến tài nguyên có thể bị bên khác claim.

Không để CNAME dangling tới một SaaS hoặc cloud resource đã bị giải phóng. Nếu cần giữ hostname để ngăn tái sử dụng, dùng một đích được kiểm soát hoặc quy trình reservation phù hợp; không duy trì một endpoint mở không có owner.

## 10. Thay đổi firewall, cloud và orchestration

Decommission có thể để lại tài nguyên và rule ngoài dự kiến nếu chỉ xóa VM hoặc container. Rà soát toàn bộ control plane:

- Security group, firewall policy, network ACL, route table, peering và private endpoint.
- Public IP, NAT gateway, load balancer, target group, ingress và service exposure.
- Kubernetes Deployment, StatefulSet, Service, Ingress, CronJob, Secret, ConfigMap, ServiceAccount và NetworkPolicy.
- Serverless function, event trigger, queue subscription, API gateway route và scheduled event.
- Container registry, image tag, artifact, autoscaling configuration và deployment controller.
- Monitoring agent, alert, dashboard, log pipeline và backup schedule.

Thực hiện thay đổi ở nguồn quản lý như IaC, Helm chart hoặc configuration management để tránh tài nguyên bị tạo lại. Sau khi xóa, kiểm tra drift và chạy inventory để phát hiện resource orphan. Đối với tài nguyên dùng chung, chỉ gỡ rule hoặc thành phần thuộc service đã ngừng.

## 11. Ví dụ: decommission một API nội bộ

Một API cũ được thay thế bằng service mới. API cũ chạy trên container trong cluster, có hostname nội bộ, OAuth client, service account, queue subscription và database schema riêng. Một batch job vẫn gọi API vào cuối tháng.

**Khảo sát:** kiểm tra access log và tracing qua chu kỳ tháng, xác nhận batch job là consumer cuối cùng. Owner chuyển job sang API mới, chạy thử và đối soát kết quả. Dữ liệu trong schema cũ được xác định retention và kế hoạch archive.

**Disable:** cập nhật gateway để ngừng route mới đến API cũ sau khi consumer chuyển đổi. Dừng queue subscription, drain message và quan sát request đến hostname cũ. Giữ deployment ở trạng thái scale-to-zero trong cửa sổ rollback đã duyệt.

**Thu hồi:** thu hồi OAuth client và service account riêng của API cũ, xóa certificate và secret liên quan, gỡ NetworkPolicy rule chỉ phục vụ service cũ. Kiểm tra batch job và các client không còn dùng credential cũ.

**Cleanup:** archive schema theo retention, xóa deployment và service, gỡ DNS record sau khi xác nhận không còn consumer, xóa image và pipeline trigger theo chính sách. Không xóa database cluster dùng chung.

**Verification:** quét inventory và cluster để xác nhận không còn pod, service, ingress, account hoặc endpoint cũ. Kiểm tra audit log cho thấy credential bị từ chối, DNS không còn record và API gateway không còn route. Lưu kết quả, owner xác nhận và đóng change record.

Ví dụ checklist thao tác:

```text
service: legacy-internal-api
replacement: api-v2
change: CHG-2026-0184

preconditions:
  - all_consumers_migrated: verified
  - monthly_batch_job: migrated_and_tested
  - data_retention: approved
  - rollback_window: approved

disable:
  - stop_new_requests: complete
  - drain_queue: complete
  - observe_old_endpoint: no_valid_traffic

revoke:
  - oauth_client: revoked
  - service_account: disabled
  - certificate: revoked
  - obsolete_network_rules: removed

cleanup:
  - deployment_and_service: removed
  - dns_record: removed_after_consumer_check
  - old_schema: archived_per_retention

verification:
  - inventory_scan: no_orphaned_service_assets
  - endpoint_test: old_endpoint_unavailable
  - replacement_test: passed
  - owner_signoff: recorded
```

Đây là ví dụ minh họa. Thứ tự và trạng thái thực tế phải được xác nhận trong môi trường triển khai; không dùng checklist như bằng chứng tự động nếu chưa có kết quả kiểm tra.

## 12. Rollback và xử lý sự cố trong quá trình ngừng

Rollback chỉ khả thi khi đã xác định điều kiện khôi phục và giữ lại các thành phần cần thiết trong thời gian được phê duyệt. Trước khi xóa dữ liệu hoặc thu hồi không thể đảo ngược credential, xác định điểm không thể quay lại và yêu cầu owner xác nhận.

Điều kiện dừng hoặc rollback có thể gồm:

- Consumer quan trọng vẫn gọi endpoint cũ.
- Dữ liệu chuyển đổi không đầy đủ hoặc đối soát sai.
- Replacement service không đạt tiêu chí availability hoặc correctness.
- Queue còn message chưa xử lý hoặc giao dịch chưa hoàn tất.
- Tác động ngoài phạm vi change được phát hiện.
- Hệ thống audit hoặc monitoring không đủ để xác minh trạng thái.

Nếu phát hiện credential cũ bị sử dụng trái phép hoặc tài nguyên mồ côi bị truy cập, chuyển sang quy trình incident response. Bảo toàn log, xác định phạm vi dữ liệu, thu hồi credential, cô lập endpoint và đánh giá khả năng compromise. Không xóa bằng chứng trong lúc cleanup.

## 13. Kiểm thử và xác minh sau decommission

Chỉ đóng change khi có bằng chứng kiểm tra trên môi trường thực tế. Các kiểm tra nên gồm:

1. Quét inventory để xác nhận compute, listener, endpoint và public IP thuộc service đã được loại bỏ hoặc chuyển owner.
2. Thử truy cập endpoint cũ từ các vùng được phép; endpoint phải không còn phục vụ chức năng ngoài kế hoạch.
3. Kiểm tra DNS và certificate để xác nhận hostname cũ không còn trỏ đến tài nguyên có thể bị claim.
4. Xác minh service account, API key, OAuth client, token và certificate cũ đã bị thu hồi.
5. Kiểm tra firewall, security group, route, ingress và egress rule không còn quyền mở rộng không cần thiết.
6. Xác nhận queue, webhook, scheduled job, event trigger và partner integration đã được chuyển hoặc tắt.
7. Đối soát dữ liệu đã chuyển, archive hoặc xóa; kiểm tra retention và legal hold.
8. Xác nhận backup, snapshot, replica và log được xử lý theo chính sách.
9. Kiểm tra IaC, pipeline và deployment controller không thể tự tạo lại service ngoài dự kiến.
10. Kiểm tra service thay thế, monitoring và runbook hoạt động bình thường.
11. Rà soát tài nguyên cloud, registry và tài khoản vendor để phát hiện orphaned asset.
12. Thu thập owner sign-off, change evidence và kết quả retest.

## 14. Checklist decommission service

- [ ] Có lý do ngừng, service owner, technical owner và change approval.
- [ ] Đã kiểm kê compute, network, DNS, identity, data, integration và delivery pipeline.
- [ ] Đã lập bản đồ consumer, dependency và chu kỳ nghiệp vụ.
- [ ] Replacement hoặc kết thúc nghiệp vụ được xác nhận và kiểm thử.
- [ ] Dữ liệu, backup, retention và legal hold có quyết định của data owner.
- [ ] Có kế hoạch disable, drain, revoke, cleanup và verification.
- [ ] Consumer và job đã được chuyển; không còn traffic hợp lệ đến endpoint cũ.
- [ ] Credential, certificate, role, OAuth grant và vendor access đã được thu hồi.
- [ ] DNS, public endpoint, firewall, route và cloud resource đã được xử lý an toàn.
- [ ] Queue, webhook, event trigger và scheduled task đã được chuyển hoặc tắt.
- [ ] IaC, pipeline, image và deployment controller không tạo lại service ngoài ý muốn.
- [ ] Log và bằng chứng cần giữ được bảo toàn theo chính sách.
- [ ] Rollback window và điều kiện dừng đã được xác định trước khi thay đổi.
- [ ] Inventory, CMDB, sơ đồ, runbook và monitoring đã được cập nhật.
- [ ] Retest xác nhận không còn điểm truy cập hoặc tài nguyên mồ côi.
- [ ] Owner sign-off và bằng chứng hoàn tất được lưu trong change record.

## Kết luận

Decommission service là quá trình loại bỏ cả chức năng lẫn các dấu vết vận hành và quyền truy cập liên quan. Cần kiểm kê và lập bản đồ phụ thuộc trước khi ngừng, chuyển đổi consumer, xử lý dữ liệu theo retention, thu hồi credential, dọn endpoint và hạ tầng, sau đó xác minh không còn tài nguyên mồ côi hoặc đường truy cập ngoài dự kiến. Thực hiện theo change plan có rollback và bằng chứng giúp giảm bề mặt tấn công mà không làm gián đoạn dịch vụ khác.
