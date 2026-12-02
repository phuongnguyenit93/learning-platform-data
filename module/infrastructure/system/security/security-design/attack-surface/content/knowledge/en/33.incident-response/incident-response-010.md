# Bảo toàn bằng chứng trong ứng phó sự cố

> Chương: Incident response  
> Đề bài: Preserve evidence

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của bằng chứng số trong xác định phạm vi, nguyên nhân, tác động và trách nhiệm xử lý sự cố.
- Phân biệt dữ liệu vận hành, artifact điều tra và bằng chứng cần bảo toàn.
- Lập kế hoạch thu thập theo độ biến động, mức độ quan trọng và nguy cơ mất dữ liệu.
- Thu thập, ghi nhận, băm kiểm tra tính toàn vẹn, lưu trữ và bàn giao bằng chứng có kiểm soát.
- Bảo toàn bằng chứng từ endpoint, máy chủ, cloud, container, mạng, danh tính và ứng dụng.
- Duy trì chain of custody, quyền truy cập, thời gian và ngữ cảnh của từng artifact.
- Phối hợp hoạt động containment, eradication và recovery với yêu cầu bảo toàn bằng chứng.
- Xác minh chất lượng hồ sơ và nhận diện các sai sót làm giảm giá trị điều tra.

## 1. Vì sao phải bảo toàn bằng chứng?

Khi xảy ra sự cố bảo mật, đội ứng phó cần biết điều gì đã xảy ra, hệ thống nào bị ảnh hưởng, kẻ tấn công đã truy cập bằng cách nào, dữ liệu nào có thể bị tác động và biện pháp nào ngăn sự cố tái diễn. Câu trả lời phụ thuộc vào dữ liệu quan sát được tại thời điểm sự cố và khả năng chứng minh dữ liệu đó không bị thay đổi ngoài kiểm soát.

**Bảo toàn bằng chứng (preserve evidence)** là quá trình nhận diện, thu thập, ghi nhận, bảo vệ và duy trì dữ liệu có thể hỗ trợ điều tra sự cố. Bằng chứng có thể là log, ảnh đĩa, memory dump, packet capture, snapshot cloud, audit trail, bản sao cấu hình, file nghi vấn, metadata hoặc bản ghi từ hệ thống quản lý danh tính.

Bằng chứng tốt giúp:

- Tái dựng trình tự sự kiện và mốc thời gian.
- Xác định tài khoản, thiết bị, workload, dịch vụ và tài nguyên bị ảnh hưởng.
- Phân biệt hoạt động hợp lệ, lỗi cấu hình và hành vi trái phép.
- Đánh giá dữ liệu có bị truy cập, thay đổi hoặc lấy ra ngoài hay không.
- Xác định điểm xâm nhập, persistence và đường di chuyển ngang.
- Hỗ trợ quyết định containment, khôi phục và cải thiện kiểm soát.
- Cung cấp hồ sơ có thể được xem xét bởi kiểm toán, pháp chế, khách hàng hoặc cơ quan có thẩm quyền khi phù hợp.

Bảo toàn bằng chứng không chỉ là sao chép file. Người thu thập phải ghi được nguồn, thời điểm, phương pháp, công cụ, người thực hiện, trạng thái ban đầu, hash, nơi lưu và mọi lần bàn giao. Thiếu ngữ cảnh hoặc chain of custody có thể làm cho artifact khó diễn giải hoặc không đủ tin cậy.

## 2. Bằng chứng số và nguồn dữ liệu

Bằng chứng có thể đến từ nhiều lớp của kiến trúc. Một sự kiện thường cần đối chiếu nhiều nguồn vì mỗi nguồn chỉ phản ánh một phần hoạt động.

| Nguồn | Artifact có thể thu thập | Câu hỏi hỗ trợ điều tra |
|---|---|---|
| Endpoint | Disk image, memory capture, event log, process tree, autoruns | Tiến trình nào chạy, file nào thay đổi, persistence nằm ở đâu? |
| Server | System log, application log, config, audit log, filesystem metadata | Request nào được xử lý, service nào bị tác động? |
| Identity provider | Sign-in log, MFA event, token issuance, role assignment | Principal nào đăng nhập, token nào được cấp, quyền nào thay đổi? |
| Cloud control plane | Audit trail, resource event, snapshot, IAM policy history | Ai tạo, sửa hoặc xóa tài nguyên? |
| Container/Kubernetes | Pod metadata, image digest, event, audit log, node evidence | Workload nào chạy image nào, cấu hình và quyền ra sao? |
| Network | Firewall log, DNS, proxy, flow log, packet capture | Nguồn và đích nào trao đổi dữ liệu, khi nào? |
| Application/API | Request log, trace, error log, database audit | Endpoint nào được gọi, dữ liệu nào có thể bị truy cập? |
| Email/collaboration | Message header, attachment, audit event | Nội dung lừa đảo được gửi tới ai, ai tương tác? |
| SaaS/third party | Audit export, access history, configuration snapshot | Hoạt động nào xảy ra trong hệ thống bên ngoài? |
| Backup/DR | Snapshot, backup catalog, restore metadata | Có bản sao sạch hoặc mốc trước sự cố để so sánh không? |

Một nguồn dữ liệu có thể được tạo bởi hệ thống đã bị xâm nhập. Log trên máy bị kiểm soát có thể bị xóa hoặc sửa; vì vậy, đối chiếu với nguồn độc lập như SIEM, cloud audit service, identity provider hoặc network provider giúp tăng độ tin cậy.

Cần phân biệt dữ liệu gốc, bản sao làm việc và kết quả phân tích. Bản gốc được bảo vệ hạn chế truy cập; phân tích thực hiện trên bản sao đã xác minh. Kết quả như timeline, IOC, báo cáo hoặc trích xuất cần liên kết ngược tới artifact nguồn.

## 3. Nguyên tắc bảo toàn

### Giữ nguyên trạng thái và giảm tác động

Hạn chế thao tác trên hệ thống nghi bị xâm nhập. Mọi hành động như đăng nhập, chạy lệnh, cài agent, dừng tiến trình hoặc khởi động lại đều có thể thay đổi dữ liệu. Ghi lại những thao tác cần thiết và thời điểm thực hiện.

### Thu thập có mục tiêu

Thu thập đủ để trả lời câu hỏi điều tra, đồng thời tránh thu thập dữ liệu không liên quan. Phạm vi cần dựa trên hệ thống bị ảnh hưởng, loại sự cố, yêu cầu pháp lý và chính sách dữ liệu.

### Bảo toàn tính toàn vẹn

Dùng hash mật mã như SHA-256 để kiểm tra bản sao có khớp với dữ liệu tại thời điểm thu thập hay không. Ghi thuật toán, giá trị hash, thời điểm và công cụ. Hash không chứng minh nguồn gốc hoặc tính đúng đắn của nội dung; nó chỉ hỗ trợ phát hiện thay đổi của dữ liệu đã băm.

### Ghi nhận đầy đủ ngữ cảnh

Lưu timezone, đồng hồ hệ thống, hostname, asset ID, user, process, source IP, cloud account, region, namespace và các metadata cần thiết. Một file không có nguồn và thời điểm có thể rất khó sử dụng trong timeline.

### Bảo vệ bí mật và quyền riêng tư

Bằng chứng có thể chứa dữ liệu cá nhân, nội dung khách hàng, credential hoặc thông tin kinh doanh. Chỉ người có nhiệm vụ mới được truy cập; mã hóa khi truyền và lưu; áp dụng retention, legal hold và quy trình xóa theo chính sách.

### Có thể tái lập

Ghi lại công cụ, phiên bản, câu lệnh hoặc thao tác, tham số, người thực hiện và kết quả. Người điều tra khác cần hiểu artifact được tạo ra như thế nào và có thể kiểm tra lại quá trình.

## 4. Ưu tiên thu thập theo độ biến động

Không phải mọi dữ liệu đều tồn tại lâu như nhau. Dữ liệu dễ mất có thể biến mất khi tiến trình kết thúc, máy tắt hoặc cache bị ghi đè. Vì vậy, cần cân nhắc thứ tự thu thập.

Một thứ tự tham khảo từ dữ liệu biến động cao tới thấp:

1. Trạng thái hiện tại của hệ thống: thời gian, logged-in users, process, network connection, socket và mount.
2. Dữ liệu trong bộ nhớ: RAM, process memory hoặc thông tin runtime có thể thu thập hợp lệ.
3. Dữ liệu mạng đang diễn ra: packet capture, connection state, flow và DNS cache.
4. Dữ liệu tạm thời: temporary file, cache, container writable layer, queue và ephemeral storage.
5. Dữ liệu lưu trữ bền vững: filesystem, database, volume, snapshot và backup.
6. Dữ liệu tập trung hoặc bên ngoài: SIEM, cloud audit, identity provider, SaaS audit và hệ thống logging độc lập.

Thứ tự thực tế phụ thuộc sự cố và mục tiêu. Nếu máy đang tiếp tục mã hóa dữ liệu hoặc exfiltrate, containment có thể phải thực hiện ngay dù việc đó làm thay đổi trạng thái. Trong trường hợp này, ghi lại lý do, thời điểm, người phê duyệt và dữ liệu đã thu thập trước hoặc trong khi hành động nếu điều kiện cho phép.

Không áp dụng thứ tự máy móc. Một máy ảo cloud có thể bị terminate theo autoscaling; snapshot hoặc disk attachment cần được bảo toàn trước khi tài nguyên bị xóa. Một container ephemeral có thể biến mất khi Pod bị thay thế; cần thu thập metadata và log từ control plane sớm.

## 5. Lập kế hoạch thu thập bằng chứng

Trước khi thu thập, xác định mục tiêu và phạm vi. Một kế hoạch ngắn giúp tránh bỏ sót và giảm thay đổi không cần thiết.

Các câu hỏi cần trả lời:

- Sự cố được phát hiện khi nào và từ nguồn nào?
- Những tài sản, tài khoản, dịch vụ và môi trường nào liên quan?
- Cần trả lời câu hỏi điều tra nào?
- Dữ liệu nào có nguy cơ bị mất sớm?
- Ai có quyền phê duyệt và thực hiện thu thập?
- Công cụ nào được phép sử dụng và đã được xác minh?
- Dữ liệu có chứa thông tin nhạy cảm hoặc chịu yêu cầu pháp lý nào?
- Bằng chứng được lưu ở đâu, ai được truy cập và thời hạn giữ là bao lâu?
- Cách ghi hash, chain of custody và bàn giao như thế nào?
- Hoạt động containment nào có thể ảnh hưởng đến artifact?

Phân công vai trò rõ ràng: incident commander điều phối, forensic lead quyết định phương pháp kỹ thuật, evidence custodian quản lý kho bằng chứng, system owner hỗ trợ nguồn dữ liệu và legal/privacy đại diện khi cần.

Trong sự cố nhỏ, một người có thể đảm nhận nhiều vai trò nhưng cần ghi rõ trách nhiệm và phê duyệt. Với sự cố lớn, tách người thu thập, người kiểm tra và người quản lý kho giúp giảm xung đột lợi ích và sai sót.

## 6. Ghi nhận hiện trường và trạng thái ban đầu

Trước khi thay đổi hệ thống, ghi nhận những gì có thể quan sát được:

- Asset ID, hostname, serial number hoặc cloud resource ID.
- Người đang quản lý hệ thống và vị trí hoặc region.
- Ngày giờ, timezone, trạng thái đồng hồ và nguồn đồng bộ thời gian.
- Trạng thái nguồn điện, kết nối mạng, workload và service.
- Process, logged-in user, network connection và mount khi phù hợp.
- Alert, ticket, request ID hoặc sự kiện dẫn tới hoạt động điều tra.
- Ảnh màn hình hoặc bản ghi thao tác nếu chính sách cho phép.
- Người có mặt, người thực hiện và mọi hành động đã xảy ra trước khi forensic bắt đầu.

Ghi nhận sự khác biệt giữa thời gian của thiết bị và thời gian UTC. Không tự sửa đồng hồ hệ thống nghi bị xâm nhập trước khi ghi lại độ lệch. Timeline có thể bị sai nếu các nguồn dùng timezone hoặc clock skew khác nhau.

Nếu thiết bị đang tắt, không bật lên chỉ để xem trạng thái nếu điều đó có thể làm thay đổi bằng chứng. Nếu thiết bị đang chạy, đánh giá việc thu thập volatile data trước khi cô lập hoặc tắt máy. Quyết định phải dựa trên tình trạng thực tế và quy trình ứng phó.

## 7. Thu thập endpoint và máy chủ

Endpoint và server có thể chứa dữ liệu hệ thống, file người dùng, process, registry hoặc cấu hình service.

Các artifact thường quan trọng:

- Disk image hoặc bản sao forensic của volume.
- Memory image khi có mục tiêu điều tra phù hợp và công cụ được phê duyệt.
- Event log, syslog, journal và audit log.
- Process list, process tree, open file và network connection.
- Scheduled task, service, startup entry và persistence mechanism.
- Shell history, authentication record và remote access log.
- File nghi vấn, metadata, hash và đường dẫn.
- Registry hive hoặc cấu hình hệ điều hành tùy nền tảng.
- EDR alert, quarantine record và telemetry.

Ưu tiên công cụ có chế độ thu thập forensic, ghi log thao tác và hạn chế ghi lên nguồn. Nếu cần tạo disk image, sử dụng quy trình và thiết bị phù hợp với hệ điều hành, filesystem và yêu cầu tổ chức. Không tự ý chạy lệnh xóa, sửa file hoặc quét có khả năng cách ly file trước khi thu thập nếu điều đó có thể làm mất bằng chứng quan trọng.

Với máy chủ production, cân nhắc tác động hiệu năng, dữ liệu khách hàng và yêu cầu continuity. Có thể lấy snapshot storage hoặc bản sao volume theo cơ chế nền tảng, nhưng phải ghi nhận tính nhất quán của snapshot và trạng thái ứng dụng/database tại thời điểm tạo.

## 8. Bảo toàn bằng chứng trên cloud

Cloud resource có vòng đời nhanh và nhiều hoạt động được ghi ở control plane. Bằng chứng cần kết hợp dữ liệu từ provider, workload và dịch vụ bảo mật.

Các nguồn nên xem xét:

- Cloud audit log về tạo, sửa, xóa resource và thay đổi IAM.
- VPC/flow log, firewall log, load balancer và DNS log.
- Snapshot disk, volume, database và object storage.
- Metadata của VM, instance, network interface, security group và tag.
- Identity event, role assumption, token issuance và access key activity.
- Serverless invocation log, function version và deployment artifact.
- Cloud configuration history và policy change.
- Region/account/project liên quan và resource relationship.

Lưu ý:

- Ghi chính xác account, subscription/project, region, resource ID và thời điểm.
- Bảo toàn log ở nơi độc lập với tài khoản nghi bị xâm nhập.
- Kiểm tra retention và khả năng log bị tắt hoặc thay đổi.
- Ghi nhận snapshot ID, trạng thái, encryption key và quyền truy cập.
- Tránh xóa hoặc terminate resource trước khi xác định dữ liệu cần giữ.
- Nếu cần cô lập resource, ghi lại security group, route, policy và thao tác thay đổi.

Cloud snapshot không phải lúc nào cũng là bản sao nhất quán ở mức ứng dụng. Database có transaction đang mở hoặc filesystem có ghi đang diễn ra có thể cần quy trình snapshot phù hợp, backup application-consistent hoặc export chuyên dụng. Ghi rõ loại snapshot và giới hạn của nó.

## 9. Bảo toàn bằng chứng container và Kubernetes

Container có thể ngắn hạn; Pod bị thay thế, node bị scale down và writable layer biến mất khi container bị xóa. Vì vậy, thu thập cần gắn với cluster, namespace, workload và image digest.

Artifact nên bảo toàn:

- Cluster ID, context, namespace và node.
- Pod UID, owner reference, labels, annotations và thời điểm tạo/xóa.
- Image reference và image digest thực tế.
- Container ID, restart count, trạng thái và termination reason.
- Pod spec, Deployment/StatefulSet/DaemonSet/Job và service account.
- Kubernetes audit log, event và control-plane log.
- Container stdout/stderr, application log và node log.
- Persistent volume, ephemeral volume và snapshot liên quan.
- Network policy, service, ingress, secret reference và role binding.
- Image gốc, SBOM, chữ ký và provenance nếu có.

Ví dụ lưu metadata workload ở định dạng JSON:

```bash
kubectl get pod report-api-7c8d9 -n production -o json > pod-report.json
kubectl describe pod report-api-7c8d9 -n production > pod-describe.txt
kubectl logs report-api-7c8d9 -n production --all-containers --timestamps > pod-logs.txt
```

Các lệnh trên là ví dụ thu thập metadata và log qua Kubernetes API. Cần dùng đúng context, cluster và namespace; xác minh quyền đọc; ghi lại thời điểm và danh tính người thực hiện. Log có thể bị xoay vòng hoặc không đầy đủ. Việc xuất JSON không bảo toàn tự động mọi dữ liệu runtime hoặc filesystem của container.

Khi cần bảo toàn filesystem, sử dụng snapshot volume, node-level acquisition hoặc phương pháp forensic đã được phê duyệt. Không mặc định chạy `kubectl exec` vào container bị xâm nhập vì thao tác này có thể thay đổi process, shell history, file tạm hoặc trạng thái ứng dụng. Nếu buộc phải thực hiện, ghi lại mục đích và mọi lệnh đã chạy.

## 10. Bảo toàn log và dữ liệu mạng

Log là nguồn quan trọng để tái dựng sự kiện, nhưng thường có retention giới hạn, clock skew và khả năng bị thay đổi.

Đối với log:

- Export bản gốc theo API hoặc cơ chế chính thức.
- Ghi nguồn, query/filter, time range, timezone và thời điểm export.
- Lưu metadata như log stream, sequence number, event ID và partition.
- Tính hash cho file export và giữ bản gốc ở kho kiểm soát.
- Ghi lại việc thiếu log, khoảng trống retention hoặc lỗi collector.
- Đối chiếu với nguồn độc lập như SIEM, cloud audit hoặc identity provider.

Đối với packet capture và network evidence:

- Ghi interface, sensor, filter, snap length, thời gian bắt đầu/kết thúc và timezone.
- Ghi rõ packet capture có thể chỉ bao phủ một đoạn mạng hoặc một phần phiên.
- Lưu flow log, DNS, proxy, firewall và load balancer log để bổ sung.
- Bảo vệ dữ liệu có thể chứa nội dung nhạy cảm.
- Kiểm tra đồng bộ thời gian giữa sensor và các thiết bị liên quan.

Không giả định một file PCAP phản ánh toàn bộ giao tiếp. Mất packet, NAT, TLS encryption, routing asymmetry và vị trí sensor có thể làm thiếu ngữ cảnh. Ghi lại giới hạn thu thập để người phân tích không kết luận vượt quá bằng chứng.

## 11. Hash và xác minh tính toàn vẹn

Hash mật mã tạo dấu vân tay cho dữ liệu. SHA-256 thường được dùng để kiểm tra một file hoặc image có thay đổi so với giá trị đã ghi hay không.

Ví dụ trên hệ thống có công cụ sha256sum:

```bash
sha256sum evidence.tar
```

Ví dụ trên PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\evidence.tar
```

Quy trình cơ bản:

1. Tính hash của artifact ngay sau khi thu thập hoặc khi nguồn được snapshot.
2. Ghi thuật toán, giá trị hash, tên file, kích thước, thời điểm và công cụ.
3. Sao chép vào kho bằng chứng qua kênh được kiểm soát.
4. Tính lại hash của bản sao sau khi truyền.
5. So sánh với giá trị ban đầu và ghi kết quả.
6. Tính hash lại trước khi bàn giao hoặc phân tích nếu chính sách yêu cầu.

Hash khớp cho thấy nội dung hai bản sao giống nhau theo thuật toán đã dùng, với xác suất va chạm rất thấp. Hash không chứng minh artifact được thu thập từ đúng hệ thống, không chứng minh đồng hồ chính xác và không ngăn người có quyền thay đổi cả file lẫn manifest hash. Vì vậy, bảo vệ manifest, audit log và kho bằng chứng cũng quan trọng.

Đối với nhiều file, tạo manifest gồm relative path, size, hash và metadata cần thiết. Bảo vệ manifest bằng quyền truy cập, chữ ký hoặc cơ chế lưu trữ bất biến theo chính sách.

## 12. Chain of custody

Chain of custody là hồ sơ liên tục ghi nhận ai đã thu thập, kiểm soát, truy cập, sao chép, chuyển giao và lưu giữ bằng chứng từ khi tạo artifact đến khi kết thúc lưu trữ.

Một bản ghi bàn giao nên có:

| Trường | Nội dung |
|---|---|
| Evidence ID | Định danh duy nhất |
| Description | Mô tả artifact, nguồn và phạm vi |
| Source asset | Asset ID, hostname, cluster, account hoặc resource ID |
| Collector | Người hoặc hệ thống thu thập |
| Collection time | Thời điểm thu thập và timezone |
| Method/tool | Phương pháp, công cụ và phiên bản |
| Hash | Thuật toán và giá trị hash |
| Storage location | Kho, bucket, case folder hoặc evidence locker |
| Transfer | Người giao, người nhận, thời điểm và mục đích |
| Access history | Người truy cập, thời điểm và thao tác |
| Seal/status | Trạng thái niêm phong hoặc kiểm soát |
| Notes | Sai lệch, giới hạn, ngoại lệ và hành động đã thực hiện |

Ví dụ mẫu nhật ký:

```text
Evidence ID: IR-2026-0042-E03
Source asset: cloud-instance-id-123
Artifact: volume snapshot metadata export
Collector: analyst-17
Collected at: 2026-11-28T10:15:00Z
Method: approved cloud snapshot workflow
Hash: SHA-256 <recorded-value>
Stored at: restricted-evidence/IR-2026-0042/
Transferred to: evidence-custodian-02
Transfer time: 2026-11-28T10:42:00Z
Purpose: preserve source metadata for investigation
```

Đây là dữ liệu minh họa; thay bằng thông tin thực tế của case. Không ghi secret, dữ liệu xác thực hoặc thông tin cá nhân không cần thiết vào chain-of-custody record.

Mỗi lần truy cập hoặc thay đổi vị trí lưu phải được ghi nhận. Nếu artifact được mở bằng công cụ phân tích, nên làm việc trên bản sao và giữ bản gốc chỉ đọc. Nếu có thao tác làm thay đổi bản làm việc, ghi rõ thao tác và tạo hash mới khi cần.

## 13. Lưu trữ và kiểm soát truy cập bằng chứng

Kho bằng chứng phải được bảo vệ ít nhất tương đương hoặc cao hơn mức nhạy cảm của dữ liệu bên trong.

Các biện pháp cần xem xét:

- Mã hóa khi truyền và khi lưu.
- RBAC hoặc quyền theo case, chỉ cấp cho nhóm điều tra được phê duyệt.
- MFA và danh tính riêng cho người quản lý bằng chứng.
- Versioning, object lock hoặc immutable storage khi phù hợp.
- Audit log cho đọc, tải xuống, xóa, thay đổi quyền và chia sẻ.
- Tách kho bằng chứng khỏi tài khoản hoặc hệ thống có thể đã bị xâm nhập.
- Backup và kiểm tra khả năng khôi phục.
- Retention theo chính sách, legal hold và yêu cầu hợp đồng.
- Xóa an toàn khi hết thời hạn và được phép.
- Quản lý encryption key độc lập với dữ liệu được mã hóa.

Không lưu bằng chứng duy nhất trên endpoint đang bị điều tra hoặc trong tài khoản có thể bị kẻ tấn công kiểm soát. Với cloud, sử dụng account hoặc project chuyên biệt, policy ngăn xóa và quyền ghi hạn chế.

Nếu cần chia sẻ cho nhà cung cấp, khách hàng hoặc cơ quan chức năng, chỉ chia sẻ phần đã được phê duyệt, dùng kênh bảo mật, ghi người nhận, mục đích và thời hạn truy cập. Dữ liệu cần che hoặc giảm thiểu phải được xử lý trên bản sao và lưu liên kết tới artifact gốc.

## 14. Thời gian, timezone và timeline sự kiện

Timeline điều tra thường kết hợp log từ nhiều hệ thống. Nếu thời gian không chuẩn hóa, thứ tự sự kiện có thể sai.

Khi thu thập, ghi:

- Timestamp nguyên gốc từ nguồn.
- Timezone hoặc offset.
- Timestamp chuẩn hóa UTC nếu có thể.
- Clock skew ước tính và nguồn đối chiếu.
- Thời điểm collector nhận sự kiện.
- Thời điểm export và xử lý.

Không ghi đè timestamp gốc khi chuẩn hóa. Giữ cả giá trị gốc và giá trị chuẩn hóa để có thể truy vết phép chuyển đổi. Nếu một thiết bị lệch đồng hồ 7 phút, ghi nhận độ lệch và mức độ tin cậy của phép hiệu chỉnh.

Đối với log có độ trễ, phân biệt event time và ingestion time. Một log được ingest lúc 10:30 có thể mô tả sự kiện xảy ra lúc 10:12. Không dùng thời điểm nhận log thay cho thời điểm sự kiện nếu nguồn cung cấp cả hai.

## 15. Phối hợp bảo toàn bằng chứng với containment

Ứng phó sự cố thường cần cô lập endpoint, disable account, chặn IP, revoke token, dừng service hoặc xóa workload độc hại. Các hành động này có thể thay đổi trạng thái hệ thống hoặc làm mất dữ liệu.

Cách tiếp cận:

1. Đánh giá nguy cơ tiếp diễn: mã hóa dữ liệu, exfiltration, persistence hoặc lây lan.
2. Xác định dữ liệu dễ mất và giá trị điều tra.
3. Thu thập volatile evidence nếu thời gian và điều kiện cho phép.
4. Thực hiện containment cần thiết để ngăn tác động tăng thêm.
5. Ghi lại chính xác hành động, người phê duyệt và thời điểm.
6. Thu thập artifact còn lại sau containment và ghi rõ trạng thái đã thay đổi.
7. Duy trì bản sao log và dữ liệu từ nguồn độc lập.

Bảo toàn bằng chứng không được làm chậm một hành động cần thiết để ngăn thiệt hại nghiêm trọng. Nếu phải ưu tiên containment, ghi rõ lý do và chấp nhận giới hạn bằng chứng. Quyết định nên do incident commander phối hợp với forensic lead và owner đưa ra theo mức độ khẩn cấp.

Không tự ý xóa malware, reimage host hoặc rebuild workload trước khi đánh giá dữ liệu cần bảo toàn, trừ khi cần hành động ngay để bảo vệ con người, dữ liệu hoặc hệ thống. Khi đã reimage hoặc rebuild, lưu lại thông tin về image, thời điểm, cấu hình và bản sao còn lại.

## 16. Quyền riêng tư, pháp lý và dữ liệu nhạy cảm

Bằng chứng có thể chứa email, tin nhắn, dữ liệu khách hàng, thông tin nhân viên, token, private key hoặc dữ liệu thuộc khu vực pháp lý khác nhau. Việc thu thập phải có căn cứ và tuân theo chính sách tổ chức, hợp đồng và quy định áp dụng.

Nguyên tắc thực hiện:

- Xác định mục đích và phạm vi thu thập.
- Thu thập tối thiểu dữ liệu cần thiết.
- Tham vấn pháp chế hoặc privacy team khi cần.
- Bảo toàn legal hold nếu có yêu cầu.
- Giới hạn người được xem nội dung nhạy cảm.
- Che hoặc tách dữ liệu không liên quan trong bản chia sẻ.
- Ghi nhận vị trí lưu, region và bên xử lý dữ liệu.
- Theo dõi retention và yêu cầu xóa khi hết căn cứ lưu giữ.

Không tự suy đoán rằng mọi log hoặc mailbox đều được phép thu thập toàn bộ. Nếu phạm vi chưa rõ, bảo toàn metadata cần thiết và xin quyết định từ người có thẩm quyền trước khi mở rộng truy cập nội dung.

## 17. Bàn giao cho forensic analyst và các nhóm liên quan

Bàn giao cần giúp người tiếp nhận hiểu artifact là gì, được tạo ra như thế nào, có giới hạn gì và cần trả lời câu hỏi nào.

Gói bàn giao nên có:

- Case ID, tóm tắt sự cố và phạm vi.
- Danh sách Evidence ID và mô tả.
- Chain-of-custody log.
- Manifest hash và kết quả kiểm tra integrity.
- Nguồn, thời điểm, timezone và phương pháp thu thập.
- Tool name/version và tham số chính.
- Những hành động đã thực hiện trên hệ thống nguồn.
- Các khoảng trống dữ liệu, lỗi thu thập hoặc giới hạn coverage.
- Câu hỏi điều tra và giả thuyết cần xác minh.
- Quyền truy cập và vị trí lưu.
- Người bàn giao, người nhận và thời điểm.

Không đưa kết luận chưa được kiểm chứng vào mô tả artifact như thể đó là sự thật. Phân biệt quan sát trực tiếp, suy luận và giả thuyết. Người phân tích cần có khả năng kiểm tra lại nguồn và đánh giá độc lập.

## 18. Ví dụ tình huống: bảo toàn bằng chứng khi nghi lộ tài khoản cloud

Hệ thống giám sát phát hiện một service principal thực hiện thao tác tạo access key và thay đổi policy ngoài lịch triển khai. Nhóm ứng phó nghi credential của service đã bị lộ.

**Mục tiêu điều tra**

- Xác định principal và credential nào được sử dụng.
- Xác định thời điểm, IP, session và API action bất thường.
- Xác định tài nguyên và policy bị thay đổi.
- Xác định secret hoặc dữ liệu có thể đã bị truy cập.
- Xác định liệu credential mới có được tạo và sử dụng tiếp hay không.

**Bảo toàn dữ liệu**

1. Lưu cloud audit log, identity sign-in log và alert gốc ở kho độc lập.
2. Ghi account, region, principal ID, key ID, request ID và timestamp.
3. Export policy history, role binding, resource metadata và network flow liên quan.
4. Tính hash cho file export, lưu manifest và chain of custody.
5. Ghi lại trạng thái credential và mọi thao tác containment.
6. Sau khi thu thập dữ liệu quan trọng, disable credential nghi bị lộ và revoke session/token liên quan theo quyết định incident commander.
7. Theo dõi các request tiếp tục dùng credential cũ và lưu cả phản hồi bị từ chối.
8. Bàn giao gói evidence cho nhóm forensic và cập nhật timeline.

**Điểm cần tránh**

- Chỉ lưu screenshot của dashboard mà không export log gốc.
- Thu hồi key nhưng không giữ key ID, principal và thời điểm.
- Xóa resource hoặc policy trước khi lưu history.
- Chỉ dựa vào log từ workload nghi đã bị xâm nhập.
- Ghi token hoặc secret thực tế vào ticket.
- Tuyên bố credential đã mất hiệu lực chỉ dựa trên trạng thái tại issuer mà chưa kiểm tra resource server.

Tình huống cho thấy cần phối hợp giữa bảo toàn audit trail, containment và xác minh hiệu lực thu hồi. Bằng chứng phải phản ánh cả trạng thái trước và sau hành động ứng phó.

## 19. Lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ chụp ảnh màn hình | Thiếu dữ liệu gốc, metadata và khả năng phân tích | Export artifact gốc qua API/cơ chế chính thức |
| Không ghi timezone | Timeline có thể sai thứ tự | Lưu timestamp gốc, timezone và UTC |
| Không tính hash | Khó phát hiện thay đổi sau thu thập | Hash và xác minh bản sao |
| Chỉ giữ một bản trên máy nguồn | Bằng chứng có thể bị xóa cùng hệ thống | Sao chép vào kho độc lập có kiểm soát |
| Không ghi người bàn giao | Đứt chain of custody | Ghi từng lần chuyển giao và truy cập |
| Phân tích trên bản gốc | Có thể thay đổi dữ liệu nguồn | Tạo bản sao làm việc và giữ bản gốc chỉ đọc |
| Tắt máy quá sớm | Mất memory và trạng thái runtime | Đánh giá volatile data trước khi shutdown nếu an toàn |
| Trì hoãn containment để thu thập | Thiệt hại có thể tiếp tục tăng | Cân bằng theo mức độ khẩn cấp và ghi lại quyết định |
| Không lưu nguồn độc lập | Log trên hệ thống bị xâm nhập có thể bị sửa | Đối chiếu SIEM, cloud audit, IdP và network |
| Thu thập quá rộng | Rủi ro quyền riêng tư và chi phí lưu trữ | Giới hạn theo mục tiêu, legal hold và chính sách |
| Không ghi công cụ/version | Không thể tái lập phương pháp | Ghi tool, version, tham số và operator |
| Coi hash là chứng minh nguồn gốc | Kết luận vượt quá ý nghĩa hash | Kết hợp chain of custody và provenance |

## 20. Chỉ số theo dõi

Các chỉ số giúp đánh giá chất lượng bảo toàn bằng chứng:

- Thời gian từ phát hiện sự cố đến khi tạo evidence preservation plan.
- Tỷ lệ nguồn log quan trọng được bảo toàn trước khi hết retention.
- Tỷ lệ artifact có Evidence ID, source, collector, timestamp và hash.
- Tỷ lệ bản sao được xác minh hash sau truyền.
- Số lần bàn giao thiếu thông tin chain of custody.
- Tỷ lệ evidence được lưu trong kho có kiểm soát truy cập và audit.
- Thời gian từ containment đến khi bảo toàn các artifact còn lại.
- Số nguồn có clock skew hoặc thiếu timezone.
- Tỷ lệ case có danh sách giới hạn và khoảng trống dữ liệu.
- Số lần phát hiện artifact bị thay đổi hoặc không khớp hash.

Không đánh giá thành công chỉ bằng số lượng file thu thập. Bằng chứng phải phù hợp mục tiêu, đủ ngữ cảnh, toàn vẹn và có thể truy vết.

## 21. Checklist bảo toàn bằng chứng

### Chuẩn bị và thu thập

- [ ] Có case ID, mục tiêu và phạm vi điều tra.
- [ ] Xác định asset, principal, nguồn dữ liệu và owner.
- [ ] Đánh giá dữ liệu biến động cao và nguy cơ mất bằng chứng.
- [ ] Ghi trạng thái ban đầu, thời gian và timezone.
- [ ] Chọn công cụ và phương pháp được phê duyệt.
- [ ] Ghi lại mọi hành động làm thay đổi hệ thống.
- [ ] Thu thập log từ nguồn độc lập khi có thể.

### Integrity và custody

- [ ] Mỗi artifact có Evidence ID và mô tả.
- [ ] Có source asset, collector, thời điểm và tool/version.
- [ ] Có SHA-256 hoặc thuật toán được tổ chức phê duyệt.
- [ ] Hash được xác minh sau khi sao chép.
- [ ] Có manifest và chain-of-custody record.
- [ ] Bản gốc được bảo vệ; phân tích trên bản sao.
- [ ] Mọi lần truy cập và bàn giao được ghi nhận.

### Lưu trữ và bàn giao

- [ ] Kho evidence được mã hóa và giới hạn quyền.
- [ ] Có audit log, backup và retention phù hợp.
- [ ] Dữ liệu nhạy cảm được xử lý theo privacy/legal policy.
- [ ] Có ghi nhận giới hạn, khoảng trống và clock skew.
- [ ] Gói bàn giao có đủ artifact, hash, timeline và phương pháp.
- [ ] Người nhận xác nhận số lượng, hash và quyền truy cập.

## 22. Bài tập thực hành

**Bài tập 1: Thiết kế evidence plan**

Chọn một tình huống giả lập endpoint bị xâm nhập. Liệt kê dữ liệu volatile và persistent, thứ tự thu thập, người thực hiện, công cụ, rủi ro thay đổi trạng thái và tiêu chí containment.

**Bài tập 2: Tạo manifest và xác minh hash**

Tạo một tập file thử nghiệm không chứa dữ liệu nhạy cảm. Tính SHA-256, tạo manifest, sao chép sang thư mục khác và tính lại hash. Cố ý thay đổi một bản sao để quan sát kết quả kiểm tra.

**Bài tập 3: Chain of custody**

Tạo Evidence ID cho ba artifact: cloud audit export, disk image và packet capture. Ghi người thu thập, thời điểm, tool/version, hash, nơi lưu và hai lần bàn giao giả lập.

**Bài tập 4: Thu thập Kubernetes**

Trong cluster học tập, export Pod JSON, event, log và image digest. Ghi context, namespace, collector identity và timestamp. Giải thích dữ liệu nào không được bao phủ bởi các lệnh thu thập.

**Bài tập 5: Cân bằng containment và evidence**

Giả lập credential cloud đang bị lạm dụng. Đề xuất thứ tự bảo toàn audit log, ghi nhận trạng thái credential, disable/revoke, kiểm tra session và xác minh request bị từ chối. Nêu rõ hành động nào có thể làm thay đổi bằng chứng.

**Tiêu chí hoàn thành**

Người học hoàn thành khi xây dựng được evidence plan có phạm vi, thu thập artifact với metadata đầy đủ, xác minh hash, duy trì chain of custody, bảo vệ kho lưu trữ và giải thích được giới hạn của bằng chứng cũng như tác động của containment.

## Thuật ngữ

- **Digital evidence:** Dữ liệu số có thể hỗ trợ điều tra hoặc xác minh một sự kiện.
- **Artifact:** File, log, snapshot, bản ghi hoặc dữ liệu thu thập được.
- **Forensic acquisition:** Quy trình tạo bản sao dữ liệu phục vụ điều tra theo phương pháp được kiểm soát.
- **Volatile data:** Dữ liệu dễ mất khi trạng thái hệ thống thay đổi, ví dụ RAM hoặc kết nối đang mở.
- **Integrity:** Tính toàn vẹn, khả năng phát hiện dữ liệu đã thay đổi.
- **Hash:** Giá trị băm dùng để kiểm tra tính nhất quán của dữ liệu.
- **Chain of custody:** Hồ sơ liên tục về người kiểm soát, truy cập và bàn giao bằng chứng.
- **Evidence manifest:** Danh sách artifact kèm metadata và hash.
- **Legal hold:** Yêu cầu bảo toàn dữ liệu phục vụ mục đích pháp lý hoặc điều tra.
- **Containment:** Biện pháp ngăn sự cố tiếp tục lan rộng hoặc gây thêm tác động.
- **Clock skew:** Độ lệch giữa đồng hồ của một hệ thống và mốc thời gian tham chiếu.
- **Immutable storage:** Cơ chế lưu trữ hạn chế hoặc ngăn sửa/xóa dữ liệu trong thời hạn xác định.

Bảo toàn bằng chứng có chất lượng đòi hỏi dữ liệu đúng nguồn, được thu thập có kiểm soát, có hash, ngữ cảnh và lịch sử bàn giao. Khi hoạt động này được tích hợp vào incident response, nhóm có thể vừa hạn chế tác động của sự cố vừa duy trì cơ sở đáng tin cậy để điều tra, khắc phục và rút kinh nghiệm.

