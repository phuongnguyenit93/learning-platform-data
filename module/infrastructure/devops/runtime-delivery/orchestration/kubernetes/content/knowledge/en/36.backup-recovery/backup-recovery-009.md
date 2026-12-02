# Diễn tập phục hồi định kỳ và bảo vệ bản sao lưu khỏi truy cập trái phép

## 1. Vì sao "backup thành công" chưa đồng nghĩa "phục hồi được"?

Một Kubernetes cluster có thể vận hành ổn định trong nhiều tháng, sau đó gặp sự cố xóa nhầm namespace, mất PersistentVolume (PV), lỗi cấu hình admission webhook, hỏng dữ liệu ứng dụng hoặc mất control plane. Khi sự cố xảy ra, đội vận hành phải phục hồi không chỉ các đối tượng Kubernetes mà còn **dữ liệu có trạng thái**, khóa mã hóa, cấu hình và các phụ thuộc bên ngoài.

Hệ thống báo job sao lưu `Succeeded` thường chỉ xác nhận một quy trình đã chạy theo điều kiện của công cụ. Nó **không tự chứng minh** bản sao đủ dữ liệu, có thể đọc được sau này, có quyền giải mã, khôi phục tương thích với phiên bản mới hay ứng dụng có thể phục vụ yêu cầu thật.

Trong chương **Sao lưu và phục hồi** của mô-đun Kubernetes, mục tiêu của bài này là xây dựng một **chu trình diễn tập phục hồi định kỳ** và bảo vệ backup như một tài sản nhạy cảm. Điều này hỗ trợ vận hành Pod, Deployment, Service, storage, networking, RBAC và autoscaling theo **trạng thái mong muốn (desired state)** khi cluster hoặc workload bị gián đoạn.

**Sau bài học, bạn có thể:**

- Phân loại chính xác thứ cần sao lưu: etcd, đối tượng Kubernetes, dữ liệu PVC, database ngoài cluster, khóa và cấu hình hạ tầng.
- Định nghĩa RPO/RTO và xây dựng lịch diễn tập theo mức độ quan trọng, không chỉ theo tần suất backup.
- Phục hồi thử trong **môi trường cô lập** theo các checkpoint có khả năng kiểm chứng.
- Đánh giá tính toàn vẹn dữ liệu và việc ứng dụng thực sự hoạt động sau restore.
- Thiết kế quyền truy cập tối thiểu, mã hóa, lưu bản sao bất biến, bảo vệ khóa và kiểm toán truy cập.
- Viết báo cáo diễn tập, ghi rõ điểm không đạt và hành động cải thiện cho lần sau.

## 2. Xác định các lớp dữ liệu phải bảo vệ

Kubernetes có nhiều lớp trạng thái. Backup một lớp không tự động bảo vệ những lớp khác.

```mermaid
flowchart TD
    G["GitOps / IaC / Release artifacts"] --> K["Kubernetes API objects<br/>Deployment, Service, RBAC, CRD, Secret"]
    K --> E["etcd: trạng thái Kubernetes API"]
    K --> W["Workload: Pod, StatefulSet,<br/>operator, controller"]
    W --> V["PVC / PV / CSI backend"]
    W --> D["Database / queue / object storage<br/>bên ngoài cluster"]
    W --> C["External dependencies:<br/>DNS, certificate, KMS, registry"]
    E --> BR["Kế hoạch sao lưu và khôi phục"]
    V --> BR
    D --> BR
    G --> BR
    C --> BR
```

| Lớp | Nội dung nên xem xét | Giới hạn của bản sao |
| --- | --- | --- |
| **etcd** (cluster tự quản) | Trạng thái đối tượng trong Kubernetes API tại mốc snapshot | Không chứa mọi byte dữ liệu trên PVC hoặc database bên ngoài |
| **Kubernetes resources** | Namespace, Deployments, StatefulSets, Services, RBAC, CRDs, webhook, operator CRs | Bản YAML không tự bảo đảm Secret, volume, dependencies và thứ tự reconcile |
| **PV/PVC** | Dữ liệu filesystem/block do CSI hoặc backend lưu | Snapshot có thể cùng failure domain với volume gốc; consistency phụ thuộc workload |
| **Database / queue ngoài cluster** | Transaction logs, backup database, offset/message, object data | Không thuộc phạm vi etcd snapshot; thường cần công cụ ứng dụng riêng |
| **Artifacts cấu hình** | Git commit, Helm values, chart version, image digest, Terraform, scripts | Git HEAD không nhất thiết là bản đã triển khai; image registry có thể đã xóa artifact |
| **Khóa và định danh** | KMS, certificate CA, TLS cert/key, restore credentials, secret manager | Mất khóa có thể khiến bản backup đã mã hóa trở nên vô dụng |
| **Metadata phục hồi** | Backup ID, timestamp UTC, resource versions, checksum, manifest checksum, runbook | Metadata cần xác thực được và không nên chỉ nằm ở hệ thống đã hỏng |

**Đừng nhầm cluster snapshot với backup ứng dụng.** Ví dụ, etcd snapshot có thể khôi phục StatefulSet và PVC object, nhưng dữ liệu trên disk của database có thể đã thay đổi, bị xóa hoặc hỏng. Ngược lại, khôi phục volume dữ liệu mà thiếu Secret, ConfigMap, image, CRD hoặc ServiceAccount cũng có thể khiến ứng dụng không khởi động.

Một chiến lược phục hồi tốt liệt kê **đường phụ thuộc** của workload: workload cần Secret nào, storage backend nào, endpoint nào, certificate nào, DNS/ingress nào và có yêu cầu nhất quán dữ liệu ở thời điểm nào.

## 3. RPO, RTO và phạm vi chịu lỗi

Hai mục tiêu quan trọng nhất cần thống nhất với chủ hệ thống:

- **RPO — Recovery Point Objective:** mức mất dữ liệu theo thời gian tối đa có thể chấp nhận. Ví dụ RPO 15 phút nghĩa là cần chiến lược khôi phục dữ liệu đến mốc không cũ hơn 15 phút so với thời điểm sự cố theo kịch bản đã định.
- **RTO — Recovery Time Objective:** thời gian tối đa mong muốn để phục hồi chức năng dịch vụ được định nghĩa, tính từ mốc sự cố/khởi động quy trình đã thống nhất đến khi đạt tiêu chí phục vụ.

RPO và RTO là **mục tiêu**, không phải kết quả tự sinh ra từ việc đặt lịch backup.

### 3.1. Ví dụ tính toán theo timeline

```text
12:00 UTC   Bản backup hoàn tất, đã xác minh
12:12 UTC   Sự cố làm mất dữ liệu
12:17 UTC   Đội vận hành bắt đầu restore
12:42 UTC   Khôi phục dữ liệu và API thành công
12:49 UTC   Ứng dụng vượt health checks, kiểm thử giao dịch đạt

Recovery point thực tế: 12:00
Mất dữ liệu tối đa quan sát: 12 phút (12:00 → 12:12)
Thời gian gián đoạn phục vụ: 37 phút (12:12 → 12:49)
```

Nếu mục tiêu RPO là 15 phút và RTO là 45 phút, lần diễn tập minh họa này đạt hai mục tiêu **theo các giả định thời gian và tập dữ liệu đã kiểm chứng**. Tuy nhiên, nếu một database replica bị mất dữ liệu transaction trước 12:00, không thể kết luận chỉ từ timestamp của backup.

Một bản backup chạy mỗi giờ không thể tự đáp ứng RPO 15 phút. Có thể phải kết hợp snapshot, point-in-time recovery (PITR), transaction log/WAL hoặc cơ chế replication phù hợp với ứng dụng. **Replication không thay thế backup:** dữ liệu bị xóa nhầm, mã hóa độc hại hoặc thay đổi sai có thể bị sao chép tới mọi replica.

### 3.2. Phân tầng theo độ quan trọng

| Cấp workload minh họa | Ví dụ | Trọng tâm diễn tập |
| --- | --- | --- |
| Cấp A — giao dịch quan trọng | Thanh toán, ledger, đặt hàng | RPO/RTO chặt; transaction consistency, PITR, failover |
| Cấp B — dịch vụ nội bộ | Quản lý nội dung, hệ thống nghiệp vụ | Restore namespace/app + PVC và phụ thuộc |
| Cấp C — dữ liệu tái tạo được | Cache, xử lý batch, index có thể rebuild | Tái tạo từ source of truth, thời gian khôi phục và backlog |

Những cấp này là **ví dụ tổ chức**, không phải tiêu chuẩn Kubernetes. RPO/RTO thực tế cần do chủ sở hữu dữ liệu và đội chịu trách nhiệm rủi ro quyết định.

## 4. Mô hình sao lưu đa lớp và độc lập failure domain

### 4.1. Sao lưu và snapshot khác nhau ở đâu?

**Snapshot** thường là ảnh trạng thái tại một thời điểm của hệ thống lưu trữ. Nó có thể rất nhanh và hữu ích để tạo restore point, nhưng có thể nằm trong cùng tài khoản, region, storage cluster hoặc cùng quyền xóa với dữ liệu gốc.

**Backup** trong chiến lược phục hồi là bản dữ liệu được quản lý với retention, kiểm chứng, khả năng khôi phục và phạm vi failure domain đã xác định. Nó có thể được tạo từ snapshot rồi **xuất/copy sang nơi lưu độc lập**. Chỉ bật CSI VolumeSnapshot không tự bảo đảm đã có bản sao ngoài failure domain của volume.

```mermaid
flowchart LR
    PROD["Cluster / namespace production"] --> SNAP["Application-consistent backup<br/>hoặc CSI/DB snapshot"]
    SNAP --> DEST1["Kho backup chính<br/>mã hóa + hạn chế quyền"]
    DEST1 --> DEST2["Bản sao khác tài khoản/region<br/>immutable retention"]
    DEST2 --> RESTORE["Cluster phục hồi cô lập<br/>diễn tập định kỳ"]
    AUDIT["Audit log / alert độc lập"] -. "quan sát truy cập và xóa" .-> DEST1
    AUDIT -. "quan sát truy cập và xóa" .-> DEST2
```

Một nguyên tắc phổ biến là có nhiều bản sao trên các phương tiện hoặc failure domain khác nhau, trong đó có bản ngoài vị trí chính và bản không thể bị sửa/xóa dễ dàng. Có thể dùng mô hình **3-2-1** hoặc biến thể tương ứng; điều cần kiểm chứng là sự độc lập thật của credential, mạng, KMS và quyền quản trị, không chỉ số lượng bucket.

### 4.2. Ứng dụng có trạng thái cần consistency level rõ ràng

| Kiểu khôi phục | Ý nghĩa | Khi nào phù hợp? |
| --- | --- | --- |
| **Crash-consistent** | Snapshot tương tự trạng thái khi máy mất điện đột ngột | Filesystem hoặc database có khả năng tự recovery từ journal/WAL đã được kiểm thử |
| **Application-consistent** | Ứng dụng phối hợp flush/quiesce hoặc dùng backup API của database | Dữ liệu giao dịch nhạy cảm, nhiều volume hoặc yêu cầu nhất quán cao |
| **PITR** | Khôi phục tới một mốc thời gian nhờ full backup + log phù hợp | RPO ngắn, cần tránh mất nhiều transaction |
| **Logical export** | Trích xuất đối tượng/record qua công cụ ứng dụng | Di chuyển schema, phục hồi chọn lọc, không nhất thiết giữ byte layout |

Đối với database chạy trên PVC, snapshot filesystem lúc database đang ghi **không mặc nhiên application-consistent**. Cần hướng dẫn backup/restore chính thức của PostgreSQL, MySQL, Cassandra, Kafka hoặc hệ quản trị tương ứng; một số hệ thống cần quiesce, checkpoint hoặc backup operator.

Với dữ liệu trải trên nhiều PVC, snapshot của từng PVC ở các thời điểm khác nhau có thể không tạo được một trạng thái giao dịch hợp lệ. Phải kiểm tra khả năng group snapshot hoặc cơ chế nhất quán ở tầng ứng dụng.

## 5. Chọn lịch sao lưu và diễn tập định kỳ

Backup và diễn tập phục hồi là **hai lịch khác nhau**. Backup có thể chạy nhiều lần mỗi ngày, nhưng diễn tập phục hồi toàn diện thường cần môi trường, thời gian và người đánh giá.

### 5.1. Lịch mẫu theo rủi ro

| Hoạt động | Ví dụ tần suất | Bằng chứng cần có |
| --- | --- | --- |
| Theo dõi backup job | Sau mỗi lần chạy | Thành công/thất bại, kích thước, duration, backup ID |
| Kiểm tra metadata/integrity | Hằng ngày hoặc theo lô | Checksum, manifest, object count, cấu trúc archive |
| Restore một namespace/ứng dụng | Hằng tháng | Pod Ready, Service reachable, dữ liệu mẫu khớp |
| Restore workload có dữ liệu | Hằng tháng/quý tùy mức quan trọng | Transaction/checksum, PITR point và latency |
| Diễn tập mất cluster/vùng lỗi | Hằng quý/nửa năm theo RTO/RPO | Runbook đầy đủ, DNS/ingress/KMS/secrets, thời gian phục hồi |
| Rà soát IAM và quyền xóa backup | Định kỳ và khi nhân sự/quyền thay đổi | Access review, audit, kiểm chứng deny tests |
| Thử tình huống mất/thu hồi credential | Theo kế hoạch DR | Break-glass, key recovery, audit trail |
| Cập nhật runbook | Sau sự cố, nâng cấp và diễn tập | Phiên bản tài liệu, danh sách điểm chưa đạt |

Các tần suất chỉ là **mẫu**. Workload có RPO/RTO ngắn hoặc rủi ro ransomware có thể cần kiểm thử thường xuyên hơn. Nếu API, CSI, encryption/KMS, operator hoặc phiên bản database thay đổi, nên thực hiện diễn tập liên quan **trước** khi thay đổi production hoặc ngay sau khi triển khai có kiểm soát.

### 5.2. Phân biệt ba mức diễn tập

1. **Tabletop:** chạy qua kịch bản và vai trò, kiểm tra liên hệ, quyền, phương án khôi phục và tài liệu; không thực thi restore.
2. **Component restore:** khôi phục một PVC, namespace, database hoặc cấu hình đã chọn trong sandbox.
3. **End-to-end DR:** dựng lại hạ tầng cần thiết, control plane hoặc cluster thay thế và ứng dụng cùng đường truy cập, kiểm chứng giao dịch thực với dữ liệu thử nghiệm.

Tabletop có giá trị nhưng **không thể thay thế** bài test đọc lại dữ liệu. Một diễn tập component restore thành công cũng chưa chứng minh failover DNS, ingress, IAM hoặc certificate đã xử lý được.

## 6. Chuẩn bị trước diễn tập: phạm vi, an toàn và kiểm soát thay đổi

### 6.1. Mục tiêu rõ ràng cho mỗi cuộc thử

Mỗi diễn tập phải ghi:

- **Kịch bản lỗi:** xóa namespace, hỏng PVC, restore sai revision, mất một region, mất credential hay bị ransomware sửa/xóa backup?
- **Nguồn bản sao:** backup ID, thời điểm UTC, ứng dụng/version, schema, cluster nguồn và snapshot dependencies.
- **Đích restore:** cluster lab/DR, namespace test, network isolation, storage class, DNS test.
- **RPO/RTO:** mục tiêu và điểm bắt đầu/kết thúc đo; tiêu chí kiểm thử nghiệp vụ.
- **Vai trò và quyền:** ai được đọc backup, ai có thể restore, ai phê duyệt thao tác, ai giám sát.
- **Điểm dừng:** khi nào hủy diễn tập vì nguy cơ tác động production, dữ liệu sai hoặc xuất hiện lỗi bảo mật.
- **Dọn dẹp:** retention của môi trường diễn tập và cách xóa dữ liệu thử nghiệm an toàn sau kiểm chứng.

### 6.2. Bảo đảm không ảnh hưởng hệ thống thật

Tuyệt đối không mặc định rằng đặt tên namespace `dr-test` là đủ cách ly. Một workload được restore có thể vẫn:

- Dùng Secret/credential production để truy cập database hoặc API thật.
- Gửi email, webhook, thanh toán, tin nhắn hoặc tiêu thụ queue chung.
- Đăng ký endpoint/DNS bên ngoài, nhận traffic ngoài ý muốn hoặc tranh chấp lease/lock.
- Mount nhầm volume production nếu storage binding không được kiểm soát.
- Chạy CronJob đồng thời với bản production và tạo hiệu ứng kép.

**Biện pháp:** dùng cluster sandbox/DR riêng hoặc giới hạn toàn diện bằng NetworkPolicy, cloud IAM, Secret riêng, endpoints giả và DNS/ingress test; tạm dừng các CronJob nguy hiểm; khử nhạy cảm dữ liệu; đối chiếu PV/PVC binding trước khi chạy Pod ứng dụng.

Với backup chứa dữ liệu production, ngay cả khi chỉ restore vào lab, môi trường lab **vẫn phải được bảo vệ tương ứng với độ nhạy của dữ liệu**, hoặc sử dụng dữ liệu đã được khử định danh theo quy trình được duyệt.

## 7. Runbook phục hồi mẫu trong cluster cô lập

Ví dụ giả định cần khôi phục namespace `shop-prod` thành `shop-restore` trong cluster `dr-sandbox`. Công cụ sao lưu hỗ trợ Kubernetes API objects và, nếu có cấu hình thích hợp, dữ liệu PV. Các câu lệnh sau ưu tiên **đọc/kiểm tra**; bước restore thay đổi đích chỉ được thực hiện sau phê duyệt và kiểm tra isolation.

### Bước 1 — Xác thực danh tính cluster và phạm vi

```bash
kubectl config get-contexts
kubectl --context dr-sandbox cluster-info
kubectl --context dr-sandbox get namespaces
kubectl --context dr-sandbox get storageclasses
```

Đọc đúng context rất quan trọng: nhầm cluster có thể biến bài diễn tập thành một thao tác sửa production. `kubectl config current-context` chỉ in context đang đặt mặc định, **không chứng minh** một lệnh có `--context dr-sandbox` đã chọn đúng cluster. Để kiểm tra phiên bản API từ context đích:

```bash
kubectl config get-contexts
kubectl --context dr-sandbox get --raw='/version'
```

Ghi cluster identifier, namespace đích, Kubernetes version, CNI/CSI, storage class, phiên bản công cụ backup/restore và người thực hiện theo runbook.

### Bước 2 — Chọn restore point có bằng chứng

Kiểm tra:

- Backup hoàn tất **trước** thời điểm mô phỏng sự cố và thỏa mốc RPO theo yêu cầu.
- Danh sách resource, namespace, PVC và cấu trúc dữ liệu có đủ; backup không báo `PartiallyFailed`, `Failed` hoặc warning chưa xử lý.
- Có khóa giải mã, quyền đọc object storage và version công cụ tương thích.
- Bản sao nằm ở nơi lưu thực sự độc lập với failure domain cần giả lập.
- Checksum/manifest được đối chiếu bằng nguồn đáng tin cậy để phát hiện thiếu hoặc thay đổi dữ liệu.

Ví dụ khi hệ thống dùng Velero (công cụ **tùy chọn**, không phải thành phần mặc định của Kubernetes):

```bash
velero backup get
velero backup describe <backup-name> --details
velero backup logs <backup-name>
velero restore get
```

Lệnh và flags hỗ trợ phụ thuộc phiên bản Velero. Danh sách backup hiển thị trong một cluster không tự chứng minh backup đang nằm ở bucket/credential và retention đúng; cần kiểm tra cấu hình BackupStorageLocation và dữ liệu ở nơi lưu.

### Bước 3 — Khôi phục dependency theo thứ tự

Một thứ tự khái niệm phổ biến:

1. Xây dựng **cluster đích và mạng cách ly**, cấp storage classes/CSI driver phù hợp.
2. Cài đặt các **CRD, controller/operator và admission webhook** cần cho resource loại tùy biến, với version tương thích.
3. Tạo namespace, RBAC/service account và những tài nguyên cấu hình cần thiết, bảo đảm không đưa credential production vào hệ thử nghiệm.
4. Khôi phục các đối tượng Kubernetes và dữ liệu PVC/database theo phương pháp đã chọn.
5. Chỉ khởi động workload khi volume, dữ liệu, ConfigMap/Secret thử nghiệm và external dependencies đã sẵn sàng.
6. Kiểm tra Service, EndpointSlice, DNS/ingress test, probes, job/queue và quyền truy cập nghiệp vụ.

Thứ tự thật phụ thuộc công cụ restore: một số công cụ có cơ chế restore hooks hoặc sắp xếp resource riêng. Tránh tự áp dụng `kubectl apply` một tập YAML chưa rà soát, đặc biệt khi có cluster-scoped RBAC, webhook, StorageClass, PV hoặc namespace resources có thể đụng cấu hình đích.

### Bước 4 — Thực hiện restore trong sandbox

Minh họa **cú pháp Velero phụ thuộc version và plugin**:

```bash
# Chỉ chạy khi kubeconfig và Velero đang trỏ đến môi trường DR cô lập.
# Không chạy với dữ liệu/cấu hình production trực tiếp.
velero restore create dr-restore-20261129 \
  --from-backup <backup-name> \
  --include-namespaces shop-prod \
  --namespace-mappings shop-prod:shop-restore
```

**Đọc cảnh báo trước khi dùng:**

- Tùy backup và plugin, thao tác có thể restore resource cluster-scoped hoặc volume theo cách khác dự kiến. Đọc kỹ danh sách included/excluded resources, PV/PVC, VolumeSnapshot, storage class mapping và quyền của công cụ trước khi chạy.
- Mapping namespace không tự sửa mọi hard-coded URL, Secret, Helm values, service DNS, ingress host hoặc reference trong ứng dụng.
- Nếu namespace đích đã có resource, chính sách xử lý xung đột/merge/skip phải được xác định rõ; không ghi đè dữ liệu hoặc Secret của môi trường khác.
- Không dùng toàn bộ namespace backup production như dữ liệu test nếu chưa có phê duyệt xử lý dữ liệu nhạy cảm.
- Nếu công cụ/phiên bản không hỗ trợ flag, phải dùng cú pháp chính thức tương ứng; **không bỏ kiểm soát isolation để cho lệnh chạy qua**.

Sau khi restore:

```bash
velero restore get
velero restore describe dr-restore-20261129 --details
velero restore logs dr-restore-20261129

kubectl --context dr-sandbox -n shop-restore get deployments,statefulsets,jobs,pods -o wide
kubectl --context dr-sandbox -n shop-restore get pvc
kubectl --context dr-sandbox -n shop-restore get events \
  --sort-by=.metadata.creationTimestamp
```

Restore có status `Completed` không tự bảo đảm workload nghiệp vụ hoạt động, dữ liệu nhất quán hoặc network isolation đúng. Cần kiểm tra thêm ở những bước tiếp theo.

### Bước 5 — Xác minh dữ liệu và giao dịch

Với mỗi loại workload:

| Workload | Phép kiểm chứng sau restore |
| --- | --- |
| HTTP stateless | Deployment available, Service endpoint Ready, route và response đúng |
| Database StatefulSet | Dữ liệu mẫu/transaction ID, schema, checksum, WAL/PITR, khả năng read/write theo runbook |
| File storage | File count, kích thước, checksum của tập dữ liệu đại diện, quyền POSIX/ACL |
| Job/CronJob | Job mẫu chạy đúng, lịch không nhân đôi, không gọi external service thật |
| Queue consumer | Message offset hoặc checkpoint khôi phục đúng, không tiêu thụ queue production |
| Operator/CRD | Custom resource reconcile thành công, conditions đúng, resource con được tạo |
| Identity/RBAC | Đúng danh tính được phép/bị từ chối, không có quyền mở rộng ngoài thiết kế |
| Monitoring | Log, metrics, tracing và alert của ứng dụng thử nghiệm truy vấn được |

Chọn dữ liệu so sánh có nguồn tin cậy **được ghi trước backup**. Nếu chỉ đo checksum của file sau restore mà không có checksum gốc, bạn mới chứng minh đã đọc được file, chưa chứng minh không bị thay đổi.

### Bước 6 — Đo RPO/RTO, ghi sai lệch và dọn dẹp

Đặt timestamp theo UTC cho:

```text
T0  Sự cố giả lập bắt đầu
T1  Bắt đầu quy trình điều tra/phục hồi
T2  Xác nhận restore point và quyền giải mã
T3  Restore API objects và dữ liệu hoàn tất
T4  Pods/Service/Ingress test sẵn sàng
T5  Giao dịch đọc/ghi và kiểm tra toàn vẹn đạt

RTO thực đo = T5 - T0 (nếu định nghĩa khôi phục yêu cầu giao dịch đạt)
RPO thực đo = thời điểm sự cố T0 - mốc dữ liệu mới nhất phục hồi được
```

Trong diễn tập, nếu xác định mục tiêu RTO bắt đầu tại một mốc khác, phải ghi rõ; không thay đổi định nghĩa giữa các lần thử để kết quả đẹp hơn. Dọn dữ liệu thử nghiệm theo chính sách, thu hồi tài khoản tạm và đảm bảo không xóa dữ liệu nguồn hay bản backup chuẩn.

## 8. Phục hồi etcd: một runbook khác với restore namespace

Với **cluster Kubernetes tự quản**, etcd snapshot là lớp bảo vệ trạng thái Kubernetes API. Khôi phục etcd thường ảnh hưởng toàn cluster, membership/quorum và tính nhất quán giữa control plane với những hệ thống bên ngoài. Đây **không phải** thao tác tương đương restore vài Deployment.

### 8.1. Những gì etcd snapshot có và không có

Snapshot etcd lưu trạng thái đối tượng trong Kubernetes API tại một điểm thời gian; có thể bao gồm Kubernetes Secret (tùy cơ chế mã hóa tại nơi lưu trữ). Snapshot thường **không chứa**:

- Dữ liệu file của PVC/PV nằm ở backend khác.
- Nội dung database/queue ngoài cluster.
- Toàn bộ tài nguyên cloud và image registry.
- Mọi private key/chứng chỉ cần để dựng cluster khi chúng nằm ngoài etcd.

Ví dụ đọc thông tin snapshot bằng công cụ tương thích **trên bản sao file an toàn**:

```bash
# Chỉ thực hiện trên host lab/DR có snapshot file và công cụ tương thích.
# Với nhiều phiên bản etcd hiện đại, dùng etcdutl để đọc snapshot.
etcdutl snapshot status /secure/dr/etcd-snapshot.db --write-out=table
```

File đường dẫn là ví dụ. Với cluster/kubeadm đang dùng phiên bản công cụ khác, xác nhận lệnh `snapshot status` tương ứng; không tự copy binary/credential từ internet vào control plane.

### 8.2. Bài diễn tập etcd cần những bước riêng

1. Xây **cluster sandbox cô lập** cùng version/đường khôi phục được hỗ trợ; chuẩn bị API Server, CA, certificate, bootstrap configs và networking.
2. Xác minh snapshot, độ mới, tính toàn vẹn, version và **quyền giải mã** nếu có.
3. Thực hiện restore theo runbook chính thức của bản Kubernetes/etcd/kubeadm hoặc nhà cung cấp trong sandbox, không ghi đè data directory production.
4. Kiểm tra etcd member health/quorum, kube-apiserver readiness, khả năng authn/authz, controllers/scheduler và reconciling.
5. Kiểm tra khôi phục namespace, workload cùng dữ liệu PVC/database tương ứng **từ các backup độc lập**.
6. Rà soát các resource bên ngoài được tạo sau snapshot để tránh controller vô tình tái tạo/xóa đối tượng cloud hoặc mất đồng bộ.

**Cảnh báo:** các lệnh restore thực tế có thể yêu cầu dừng etcd, thay data directory, cấu hình lại cluster membership hoặc thay static Pod manifest. Không chạy `etcdutl snapshot restore` hay `force-new-cluster` trên production như thao tác thử nghiệm. Thiết kế và kiểm thử theo phạm vi recovery, RPO/RTO và quy trình quản trị.

Với managed Kubernetes, nhiều nhà cung cấp không cho khách hàng truy cập etcd trực tiếp; phải dùng năng lực backup/restore và API được **provider hỗ trợ**, đồng thời tiếp tục có kế hoạch backup dữ liệu workload riêng.

## 9. Bảo vệ bản sao lưu: giả định tài khoản có thể bị xâm nhập

Backup có thể chứa dữ liệu nhạy cảm hơn một lần log: **Kubernetes Secret, thông tin danh tính, dữ liệu khách hàng, database và toàn bộ cấu hình hệ thống**. Vì vậy, phải ngăn không chỉ người ngoài đọc backup mà cả việc **xóa/sửa/mã hóa lại bản sao bởi credential bị chiếm quyền**.

### 9.1. Mô hình đe dọa

| Mối đe dọa | Hậu quả có thể xảy ra | Biện pháp cần kiểm tra |
| --- | --- | --- |
| Người dùng có quyền đọc quá rộng | Trích xuất Secret, dữ liệu cá nhân, schema, topology | Least privilege, encryption, access audit |
| Token backup bị lộ trong Pod/log | Đọc hoặc xóa object storage | Workload identity, credential ngắn hạn, rotation |
| Tài khoản production bị chiếm | Xóa/ghi đè backup trong cùng tài khoản | Cross-account copy, immutable storage, quyền xóa tách biệt |
| Ransomware thay đổi backup | Không còn restore point sạch | Immutability/Object Lock/WORM, versioning, kiểm tra tính toàn vẹn |
| Mất KMS key hoặc secret manager | Không thể giải mã backup | Key lifecycle/recovery, kiểm thử giải mã từ DR |
| Xóa nhầm qua automation | Mất các bản cũ do retention/script lỗi | Soft delete/versioning, retention và guardrail |
| Lạm dụng tài khoản restore | Restore dữ liệu production sang nơi không được phép | Phê duyệt, audit, network/storage isolation |
| Insider có quyền admin toàn diện | Có thể đọc, sửa, xóa backup và dấu vết | Phân tách nhiệm vụ, quy trình nhiều người duyệt, audit độc lập |

**Phạm vi thực tế:** Không hệ thống nào miễn nhiễm với mọi mức xâm nhập. Nếu một người có toàn quyền thay đổi cả IAM, KMS, retention và hạ tầng lưu trữ, nhiều biện pháp ở cùng trust domain có thể bị vượt qua. Thiết kế cần cách ly quản trị và lưu trữ để giảm xác suất mất mọi bản sao cùng lúc.

### 9.2. Phân quyền tối thiểu và tách vai trò

Nên tách các danh tính:

- **Backup writer:** chỉ ghi đối tượng backup mới vào đường dẫn/bucket cho phép, có thể cần đọc metadata; **không có quyền xóa hàng loạt backup**.
- **Restore operator:** chỉ được đọc/decrypt bản sao theo phạm vi và chạy restore vào môi trường đích đã duyệt; không mặc định có quyền xóa bản sao gốc.
- **Retention administrator:** thay đổi lifecycle/retention theo cơ chế kiểm soát, tách với service account chạy job hằng ngày.
- **Security auditor:** đọc log/audit và metadata, không được giải mã mọi backup nếu không cần.
- **Break-glass:** quyền khẩn cấp có phê duyệt, thời hạn, MFA và logging, không dùng cho job bình thường.

Trong cloud object storage, các quyền tương đương `PutObject`, `GetObject`, `ListBucket`, `DeleteObject`, quyền đối với KMS `Encrypt/Decrypt` và quyền thay policy phải được quản lý **riêng**. Tên quyền cụ thể tùy provider; đừng sao chép chính sách IAM của hệ thống khác rồi cho rằng đã đạt least privilege.

**Kubernetes RBAC** quản lý quyền thao tác đối tượng trong API cluster, nhưng **không tự thay thế cloud IAM** đối với bucket lưu backup. Ngược lại, cho ServiceAccount quyền vào bucket không có nghĩa nên cho nó quyền `cluster-admin` trong Kubernetes.

### 9.3. Danh tính workload và credential

Ưu tiên cơ chế **workload identity**/federated identity do nền tảng hỗ trợ thay cho access key dài hạn đặt trong Secret. Nếu bắt buộc dùng credential dài hạn:

- Giới hạn quyền, thời hạn và vùng/bucket; lưu trong secret manager được bảo vệ.
- Không in credential vào log/trace, biến môi trường dump, Helm values ở Git hay lệnh shell công khai.
- Có cơ chế rotation và revoke khi sự cố; bảo đảm backup jobs không ngừng chạy khi rotate.
- Theo dõi việc sử dụng credential từ network/location khác thường.
- Tách credential của production backup writer và sandbox restore reader.

## 10. Mã hóa backup và bảo vệ khóa

### 10.1. Mã hóa lúc lưu và lúc truyền

- **In transit:** dùng TLS khi gửi backup từ cluster đến object storage hoặc hệ thống DR; xác thực đúng endpoint/chứng chỉ.
- **At rest:** mã hóa object/volume backup bằng cơ chế được quản trị và kiểm soát ai có thể giải mã.
- **Client-side encryption:** nếu dùng, dữ liệu có thể được mã hóa trước khi tới kho; nhưng phải có kế hoạch lưu/khôi phục key độc lập.
- **Key management:** lưu KMS keys trong hệ thống có phân quyền, rotation, audit và quy trình phục hồi/thoát phụ thuộc.

**Quan trọng:** mã hóa bản backup không làm nó an toàn nếu tài khoản bị chiếm có luôn quyền giải mã cùng khả năng export dữ liệu. Cần kiểm soát đường giải mã, identity federation, điều kiện truy cập và audit.

Snapshot etcd có thể chứa Secret được mã hóa tại lớp Kubernetes API nếu cấu hình encryption at rest; nhưng phương thức, khóa và metadata cần thiết để giải mã có thể khác giữa lần backup và restore. Đừng giả định "etcd đã bật encryption at rest" nghĩa là file snapshot lưu ở bucket đã được bảo vệ đầy đủ hoặc có thể khôi phục khi KMS mất.

### 10.2. Diễn tập **khả năng giải mã**, không chỉ mã hóa

Trong môi trường DR đã cấp quyền:

1. Sử dụng danh tính restore được phép, không dùng tài khoản admin production.
2. Truy cập bản backup đã lưu bằng đường DR dự kiến.
3. Xác minh decrypt thành công và kiểm tra integrity.
4. Tắt/quay vòng một credential thử nghiệm theo runbook để xác nhận cơ chế recovery, không làm mất key production.
5. Ghi lại key ID, chính sách cấp quyền và quy trình hỗ trợ khi provider/KMS mất khả dụng.

Không đưa private key hoặc giá trị giải mã vào báo cáo diễn tập. Ghi **kết quả kiểm thử** và tham chiếu tới bản ghi audit có phân quyền.

## 11. Immutability, retention và chống xóa backup

### 11.1. Vì sao versioning và "immutable" không giống nhau?

- **Versioning** giúp giữ phiên bản đối tượng cũ khi có ghi đè/xóa theo cơ chế provider; quyền cao vẫn có thể xóa các phiên bản hoặc thay cấu hình.
- **Soft delete** hỗ trợ khôi phục trong cửa sổ quy định; có thể không chống được người có quyền hủy vĩnh viễn.
- **Object Lock/WORM/immutable retention** nhằm ngăn sửa/xóa bản sao trong thời hạn được cấu hình, tùy chế độ và hỗ trợ của backend.
- **Cross-account/cross-region copy** giúp giảm failure domain nhưng cần tính độc lập của IAM, KMS, replication config và quyền lifecycle.

Một kho backup tuy có retention 30 ngày nhưng cùng service account có quyền xóa bucket và tắt retention có thể không đáp ứng mục tiêu chống ransomware.

### 11.2. Các quyết định phải xác định trước khi bật

| Quyết định | Câu hỏi |
| --- | --- |
| Retention | Cần giữ những restore point nào để đáp ứng RPO và yêu cầu dữ liệu? |
| Immutability mode | Ai có thể gia hạn/rút ngắn retention, có quyền override không? |
| Capacity/cost | Dung lượng phát triển bao nhiêu khi không thể xóa trước hạn? |
| Legal/privacy | Quy định xóa dữ liệu và retention có mâu thuẫn không, xử lý ra sao? |
| Cross-region/account | Điều gì xảy ra nếu mất region, identity provider hoặc KMS? |
| Monitoring | Có alert khi thay retention, xóa bản sao, sửa policy hoặc giảm số bản sao không? |

Một số chế độ WORM có thể **không cho rút ngắn retention** sau khi khóa; cần thử trong sandbox và được phê duyệt trước khi áp dụng toàn bộ dữ liệu. Không coi tắt lifecycle hoặc giảm retention là cách dọn dung lượng thông thường.

### 11.3. Bài kiểm tra quyền xóa

Dùng **đối tượng thử nghiệm không chứa dữ liệu thật** trong bucket/namespace test:

1. Với backup writer, thử xóa đối tượng test: kết quả mong đợi là bị từ chối nếu policy thiết kế như vậy.
2. Với restore reader, thử đọc object test và xác nhận truy cập đúng phạm vi.
3. Với danh tính không được cấp, xác nhận không thể list/read/decrypt.
4. Với retention immutable test, xác nhận không thể xóa hoặc ghi đè trước hạn theo cơ chế provider.
5. Kiểm tra các thao tác bị từ chối được ghi vào audit log độc lập.

Tuyệt đối không dùng lệnh xóa lên backup production để "thử xem policy có chặn". Thao tác xóa bị chặn do policy không đủ để kết luận mọi đường xóa khác (quyền đổi policy, account root, xóa KMS key) đều đã được bảo vệ.

## 12. Kiểm toán và phát hiện backup bị can thiệp

### 12.1. Nguồn kiểm toán cần giữ

- Ai tạo/sửa backup policy, retention, bucket ACL, IAM role và KMS key policy?
- Tài khoản nào đọc/export/download/decrypt backup, từ vị trí nào và lúc nào?
- Backup nào bị xóa, đánh dấu xóa hoặc thay version?
- Có thất bại bất thường, backup size giảm đột ngột, backup schedule bị tắt không?
- Có restore ngoài khung thời gian, ra environment hoặc account không được duyệt?
- Có người cấp tạm quyền `cluster-admin`, quyền xóa object storage hoặc `kms:Decrypt` quá rộng không?

Đặt audit logs ở nơi truy cập chỉ đọc và **tách biệt quyền xóa** với backup writer/restore operator. Audit trail chỉ hữu ích khi người đang thực hiện hành vi nguy hiểm không thể sửa hoặc xóa dấu vết dễ dàng.

### 12.2. Những cảnh báo nên có

| Cảnh báo | Ý nghĩa |
| --- | --- |
| Backup gần nhất vượt RPO/schedule | Nguy cơ mất dữ liệu lớn hơn mục tiêu |
| Backup job thất bại hoặc `PartiallyFailed` | Có thể thiếu resource/volume |
| Backup size/objects giảm bất thường | Có thể phạm vi backup bị thu hẹp, dữ liệu không được bảo vệ |
| Không có bản sao ngoài failure domain | Không chịu được mất vùng/tài khoản |
| KMS decryption error hoặc key disabled | Restore point có thể không dùng được |
| Thay đổi retention/IAM/backup location | Rủi ro bypass chính sách bảo vệ |
| Xóa nhiều phiên bản/restore point | Có thể là thao tác sai hoặc tấn công |
| Restore bất thường | Nguy cơ trích xuất dữ liệu hoặc hoạt động DR không được phép |

Giám sát thành công backup cũng cần theo dõi **tuổi của restore point đã xác minh**, không chỉ nhìn giá trị `success=1` từ lần chạy gần nhất. Một backup có status hoàn tất nhưng thiếu volume quan trọng phải bị coi là không đạt coverage.

## 13. Theo dõi backup bằng metric, log và đối soát inventory

### 13.1. Điều gì cần xuất ra hệ thống quan sát?

Nên theo dõi tối thiểu:

| Metric/tín hiệu | Cách hiểu |
| --- | --- |
| Timestamp lần backup hoàn tất và **được xác minh** | Đo độ mới của restore point |
| Duration | Phát hiện backup vượt cửa sổ dự kiến |
| Số resource/volume đã bảo vệ | Phát hiện thiếu scope |
| Tổng byte và thay đổi so với lịch sử | Phát hiện backup bất thường, không tự khẳng định integrity |
| Tình trạng export/copy sang nơi độc lập | Phát hiện thiếu bản sao DR |
| Tuổi của lần **restore test** PASS gần nhất | Phân biệt có backup với đã kiểm chứng restore |
| Lỗi decrypt/restore | Phát hiện KMS/credential/compatibility |
| Sự kiện thay IAM/retention/key | Cảnh báo nguy cơ truy cập trái phép |

Lưu ý một số công cụ xuất metric riêng; không mặc định metric mẫu dưới đây tồn tại.

### 13.2. Ví dụ PromQL khi tự phát metric có kiểm soát

Giả sử hệ thống backup có metric custom:

```promql
# Tuổi (giây) của lần backup được xác minh gần nhất.
time() - backup_last_verified_success_timestamp_seconds{
  backup_policy="orders-critical"
}
```

```promql
# Tuổi (giây) của lần diễn tập restore PASS gần nhất.
time() - backup_restore_test_last_success_timestamp_seconds{
  backup_policy="orders-critical"
}
```

```promql
# Số lần job backup thất bại trong 24 giờ (nếu là counter).
increase(backup_job_failures_total{
  backup_policy="orders-critical"
}[24h])
```

Tên metric trong ví dụ là **do tổ chức tự định nghĩa**, không phải metric Kubernetes/Velero mặc định. Nếu hệ thống không có metric đó, cần lấy từ cơ chế monitoring thực tế. Dùng một label có tập giá trị hữu hạn như `backup_policy`; không đưa token, đường dẫn chứa Secret, backup object ID ngẫu nhiên hoặc dữ liệu người dùng vào metric labels.

### 13.3. Đối soát coverage

Một backup job có thể báo `Completed` dù không đưa vào đối tượng vừa xuất hiện hoặc bỏ lỡ namespace do selector sai. Nên đối soát:

- Danh sách namespace/workload cần backup từ inventory được duyệt.
- Dung lượng và danh sách PVC, phương pháp sao lưu từng loại volume.
- CRD/Custom Resource và Secret/ConfigMap quan trọng có nằm trong scope không.
- Có backup database ngoài cluster và artifacts ứng dụng chưa?
- Bản sao đã xuất sang vị trí độc lập và được kiểm tra integrity chưa?

Đối soát nên chạy **trước** mỗi lần diễn tập và khi topology workload thay đổi, chẳng hạn chuyển từ Deployment stateless sang StatefulSet có volume.

## 14. Tình huống 1: sao lưu namespace thành công nhưng Pod không thể đọc dữ liệu

**Bối cảnh minh họa:** Đội vận hành restore namespace `orders` vào staging. Deployment, ConfigMap, Secret references và PVC objects đều xuất hiện, nhưng ứng dụng nhận `I/O error` khi mở dữ liệu.

**Bằng chứng có thể gặp:**

```text
Restore status: Completed
Deployment: desired=2, available=0
PVC: Bound
Pod Event: FailedMount hoặc application log đọc file lỗi
Filesystem: thiếu file dữ liệu hoặc quyền không đúng
```

**Điều tra theo lớp:**

1. Backup có chứa **dữ liệu volume** hay chỉ metadata PV/PVC?
2. CSI driver, StorageClass, volume snapshot/content và backend có tương thích với cluster đích không?
3. Access mode, `fsGroup`, UID/GID và volume mount có giống yêu cầu ứng dụng không?
4. Source backup có quiesce database hay snapshot ở thời điểm không nhất quán không?
5. Trước backup có checksum/transaction marker để đối chiếu không?
6. Nếu restore thiếu dữ liệu, có bản backup thứ hai từ nơi lưu độc lập và phù hợp mốc RPO không?

**Bài học:** `PVC Bound` và `Restore Completed` chưa đủ; phép thử phải đọc được dữ liệu hợp lệ bằng chính ứng dụng hoặc công cụ được thiết kế cho workload đó.

## 15. Tình huống 2: ransomware xóa snapshot bằng quyền backup job

**Bối cảnh minh họa:** Một service account ghi backup có quyền sửa policy và xóa cả bucket. Khi credential bị lộ, kẻ tấn công có thể xóa nhiều restore point; lịch backup vẫn có thể đang chạy nhưng không còn lịch sử để khôi phục.

**Điểm yếu gốc:**

- Backup writer, backup administrator và restore operator dùng chung danh tính.
- Backup và production nằm cùng account, cùng KMS key policy và cùng quyền xóa.
- Chỉ bật versioning nhưng không có immutable retention độc lập.
- Audit logs nằm trong bucket/tài khoản có thể bị cùng credential xóa.

**Thiết kế giảm rủi ro:**

1. Dùng workload identity giới hạn quyền ghi bản sao mới; không cấp quyền delete/policy administration.
2. Copy backup đã kiểm chứng sang account/failure domain riêng, dùng quyền đọc/decrypt tách biệt.
3. Bật WORM/Object Lock/immutable retention theo nhu cầu và policy đã rà soát.
4. Tách quyền giữ KMS key; hạn chế xóa/disable key và kiểm tra restore từ DR.
5. Theo dõi audit/event thay đổi quyền/retention và thao tác xóa bất thường.
6. Diễn tập bằng **canary object không chứa dữ liệu thật**, xác nhận quyền xóa bị chặn.

**Không nên kết luận** hệ thống chống ransomware chỉ vì có nhiều bản backup: nếu mọi bản dùng một credential có quyền delete, tất cả có thể bị xóa cùng lúc.

## 16. Tình huống 3: phục hồi mất quá lâu dù snapshot còn mới

**Bối cảnh minh họa:** Database có RPO 15 phút, RTO 60 phút. Snapshot cách sự cố 7 phút, nhưng việc cấp lại cluster, CSI volume, certificate và DNS mất 2 giờ.

**Đánh giá:** RPO theo dữ liệu kiểm chứng có thể đạt, nhưng RTO **không đạt**. Nguyên nhân không nhất thiết là tốc độ tải snapshot; có thể là:

- Không có runbook/automation tái tạo network, ingress, secret manager, storage và endpoint.
- Restore operator không có quyền tạm thời, phải chờ cấp thủ công.
- KMS key không truy cập được từ region DR.
- Image đã bị xóa khỏi registry hoặc bản Helm chart không còn.
- Database recovery/checksum tốn nhiều thời gian hơn ước lượng.
- Chuyển DNS và chờ client reconnect không được đo trong diễn tập trước.

**Hướng cải thiện:** tiền chuẩn bị capacity và dependency cần thiết, diễn tập provisioning IaC, giữ artifacts bất biến, kiểm tra key access, tự động hóa các bước có thể lặp lại và ghi thời gian cho từng checkpoint. **Không nới RTO trên giấy** chỉ để lần diễn tập đạt; thay đổi mục tiêu cần thỏa thuận với chủ hệ thống.

## 17. Báo cáo diễn tập: chứng minh thay vì chỉ ghi "thành công"

Mẫu báo cáo có thể dùng trong ticket nội bộ:

```text
Exercise ID: DR-K8S-2026-11-29-01
Owner / reviewer: <nhom-phu-trach>
Nguồn: <production-cluster-id>, namespace/workload: <scope>
Đích: <dr-sandbox-cluster-id>, isolation: <cach-ly>
Kịch bản: <namespace-deletion|pv-corruption|regional-outage|...>
Backup ID / restore point UTC: <id> / <timestamp>
Backup coverage: API objects, PVC data, DB, keys, artifacts: <evidence>
Backup immutable copy / failure domain: <evidence>
Tool and version: <velero|db-backup-tool|provider-API>
Kubernetes version / CSI / operator versions: <versions>
RPO target: <duration>
RTO target: <duration>

Timeline UTC:
  T0: Incident start
  T1: Restore authorized
  T2: Backup point verified / decrypted
  T3: API resources + data restore completed
  T4: Workload Ready / Service reachable
  T5: Integrity check and business transaction passed

RPO actual: <duration + source of truth>
RTO actual: <duration + starting/ending definition>
Tests:
  Kubernetes API objects: PASS | FAIL | BLOCKED
  Persistent data checksum: PASS | FAIL | BLOCKED
  Database transaction consistency: PASS | FAIL | BLOCKED
  Service/Ingress/DNS: PASS | FAIL | BLOCKED
  RBAC/Secret replacement: PASS | FAIL | BLOCKED
  Network isolation from production: PASS | FAIL | BLOCKED
  Backup access/decryption: PASS | FAIL | BLOCKED
  Backup delete-deny canary: PASS | FAIL | BLOCKED

Findings / cause / corrective actions: <list>
Unverified dependencies or risks: <list>
Evidence references: <private-access-controlled-location>
Result: PASS | PARTIAL | FAIL
Decision on DR readiness: <approved-or-not>
Next exercise date / owners: <plan>
```

Một lần thử **PARTIAL** có thể đã khôi phục được resource nhưng chưa chứng minh dữ liệu/giao dịch đạt. Phải lưu lý do cụ thể; không chuyển `BLOCKED` thành `PASS` để đủ số bài test.

### 17.1. Đo thời gian theo từng công đoạn

| Công đoạn | Bắt đầu | Kết thúc | Bằng chứng |
| --- | --- | --- | --- |
| Chấp thuận truy cập | T0 | T1 | Incident log, audit |
| Chọn backup/decrypt | T1 | T2 | Backup ID, key audit, checksum |
| Dựng cluster/dependency | T2 | T3a | IaC logs, API readiness |
| Restore trạng thái và dữ liệu | T3a | T3 | Restore logs, PVC/data |
| Pod/Service sẵn sàng | T3 | T4 | `kubectl`, EndpointSlice, probes |
| Xác minh nghiệp vụ | T4 | T5 | Transaction checks, SLI |

Bảng này giúp tìm nút thắt RTO. Một cách cải thiện là giảm thời gian chờ quyền hoặc dựng dependency, không nhất thiết tăng tốc công cụ backup.

## 18. Checklist diễn tập phục hồi

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| RPO/RTO đã được chủ hệ thống xác nhận? | Mục tiêu và cách tính rõ ràng |
| Backup có đủ API objects và dữ liệu workload? | Inventory, PVC/DB artifacts và backup scope |
| Restore point có trước sự cố giả lập và đúng mục tiêu? | Timestamp UTC, version và trạng thái xác minh |
| Có bản sao độc lập failure domain production? | Account/region/storage path và quyền tách biệt |
| Có quyền đọc/decrypt ở DR mà không cần production admin? | Restore identity và KMS access test |
| Môi trường restore có cô lập dữ liệu/traffic? | IAM, NetworkPolicy, endpoints giả, no external side effects |
| Restore đã chạy thật, không chỉ tabletop? | Restore logs, resource status, volume data |
| Database/volume có consistency phù hợp? | Checksum, transaction/PITR tests |
| Service chạy và phục vụ giao dịch thử nghiệm? | Readiness, EndpointSlice, API test, latency/error |
| RBAC, webhook, CRD/operator có hoạt động? | Authorization, admission/reconcile tests |
| CronJob/queue/webhook được kiểm soát? | Không tác động workload ngoài lab |
| RPO/RTO thực đo có đạt không? | Timeline và số liệu trước/sau |
| Có kiểm thử deny access/delete trên object giả? | Policy logs và audit records |
| Backup có mã hóa và được bảo vệ key? | KMS policy, decrypt test, rotation plan |
| Retention/immutability có được xác minh? | Provider configuration và canary test |
| Có cảnh báo backup failed, key disabled, IAM/retention changes? | Monitoring và audit tách biệt |
| Runbook đã cập nhật sau diễn tập? | Owner, actions, residual risks, next date |

## 19. Tổng kết

Trong Kubernetes, **backup là điều kiện cần, nhưng khả năng phục hồi đã được diễn tập mới là bằng chứng**. Etcd snapshot, tài nguyên Kubernetes, PVC, database, KMS và artifacts có thể nằm ở các failure domain khác nhau; chỉ khi đủ thành phần và thứ tự restore phù hợp thì workload mới tiến về desired state và phục vụ người dùng.

Một chương trình phục hồi đáng tin cậy phải **đặt RPO/RTO rõ ràng, diễn tập trong môi trường cô lập, kiểm chứng dữ liệu và giao dịch, đo thời gian thật**, đồng thời bảo vệ backup trước mất mát và truy cập trái phép bằng **least privilege, mã hóa, quản lý khóa, immutable retention, lưu bản sao tách biệt và audit độc lập**. Kết quả diễn tập cần dẫn tới hành động cải thiện cụ thể, để khi xảy ra sự cố production đội vận hành không phải khám phá lần đầu rằng bản sao lưu thiếu dữ liệu, không giải mã được hoặc không thể phục hồi đúng thời hạn.
