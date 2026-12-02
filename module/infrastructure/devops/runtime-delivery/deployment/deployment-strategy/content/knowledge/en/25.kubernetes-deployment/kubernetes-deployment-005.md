# Phân biệt rollout history, rollback ứng dụng và quay lui dữ liệu

**Chương: Triển khai Kubernetes**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, giúp người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Khi một bản phát hành gặp lỗi, ba câu hỏi thường bị gộp thành một: đã triển khai phiên bản nào, có thể đưa ứng dụng về phiên bản trước không, và dữ liệu đã thay đổi có thể quay lui an toàn không? Kubernetes lưu lịch sử rollout của workload, nhưng lịch sử đó không phải bản sao toàn bộ hệ thống. Lệnh undo có thể khôi phục Pod template cũ; nó không tự hoàn tác database migration, transaction, event đã phát, file đã ghi, Secret Manager version hoặc side effect ở dịch vụ bên ngoài.

Cần phân biệt ba phạm vi:

- **Rollout history:** ghi nhận các revision của workload và thay đổi Pod template.
- **Application rollback:** khôi phục code/config/routing về một release đã biết.
- **Data rollback/recovery:** đưa dữ liệu về trạng thái nhất quán hoặc sửa sai lệch dữ liệu bằng migration ngược, restore, point-in-time recovery, compensation hoặc roll-forward.

Một ứng dụng chỉ có thể rollback an toàn khi phiên bản cũ tương thích với schema và dữ liệu hiện tại. Nếu dữ liệu đã bị biến đổi theo cách code cũ không hiểu, lựa chọn phù hợp có thể là roll-forward hoặc phục hồi dữ liệu có kiểm soát.

## 1. Ba loại lịch sử không phải một

Trong một hệ thống Kubernetes thường có nhiều nơi lưu lịch sử:

| Lịch sử | Ghi nhận | Không tự bảo đảm |
|---|---|---|
| Kubernetes Deployment rollout history | Revision và Pod template được lưu qua ReplicaSet | Git commit, toàn bộ config ngoài Pod template, database state |
| Helm release history | Các revision của release chart/values và trạng thái release | Hoàn tác dữ liệu database hoặc side effect ngoài Helm |
| Git/GitOps history | Commit, manifest mong muốn và thay đổi được review | Trạng thái thực tế đã hội tụ trong cluster |
| Database migration history | Migration đã áp dụng theo migration tool | Có thể chạy migration ngược mà không mất dữ liệu |
| Artifact registry | Image/package và digest | Runtime config, secret hoặc dữ liệu đang chạy |

Một release có thể có Helm revision 12, Deployment revision 8, Git commit abc123 và database migration 47. Các số revision này thuộc những hệ thống khác nhau, không có quan hệ một-một.

Khi điều tra incident, hãy ghi lại release ID, Git commit, image digest, Deployment revision, Helm revision, config revision và database schema version riêng biệt.




## 2. Kubernetes Deployment revision được tạo khi nào?

Deployment controller tạo revision mới khi Pod template thay đổi. Pod template nằm trong spec.template của Deployment, bao gồm image, command, environment reference, volume, labels/annotations của Pod, probe, resource requests/limits và các thuộc tính Pod khác.

Ví dụ thay image:

~~~yaml
spec:
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:4.8.2
~~~

Khi Pod template thay đổi, Deployment controller tạo ReplicaSet mới và tăng revision. Việc thay đổi các trường ở cấp Deployment nhưng không làm thay đổi Pod template thường không tạo revision mới.

Điểm cần nhớ:

- Một revision tương ứng với một phiên bản Pod template được Deployment controller quản lý.
- ReplicaSet là đối tượng lưu Pod template của revision đó.
- Deployment history không phải audit log đầy đủ cho mọi thao tác trong cluster.
- Revision có thể bị xóa theo revisionHistoryLimit.
- Revision không lưu database snapshot hoặc toàn bộ nội dung Secret/ConfigMap được tham chiếu bên ngoài.
- Một image tag có thể bị ghi đè ở registry; giữ cùng tag không bảo đảm cùng image bytes.

Để tái tạo release, nên dùng image digest bất biến và version hóa config/secret reference. Không chỉ dựa vào tag như latest hoặc một tag có thể bị push lại.

## 3. Xem rollout history và chi tiết revision

Các lệnh thường dùng:

~~~bash
kubectl rollout history deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production --revision=7
kubectl get rs -n production -l app=catalog-api
kubectl describe deployment/catalog-api -n production
~~~

Lệnh history cho biết các revision mà Kubernetes còn lưu và có thể hiển thị change-cause nếu metadata đó được ghi nhận. Chi tiết revision giúp xem Pod template tại thời điểm revision được tạo.

Có thể ghi change-cause để hỗ trợ điều tra:

~~~bash
kubectl annotate deployment/catalog-api -n production   kubernetes.io/change-cause="release 4.8.2; commit abc123; incident CHG-1042"
~~~

Ghi annotation trước khi thay đổi Pod template để change-cause được gắn với revision mới; sau rollout, kiểm tra lại nội dung trong rollout history. Cần thiết lập quy ước ghi release ID, commit và ticket trong pipeline. Annotation chỉ là metadata mô tả do quy trình triển khai ghi vào; nó không chứng minh nội dung thay đổi đã được review hay triển khai thành công.

### 3.1. Revision history có giới hạn

Deployment có thuộc tính revisionHistoryLimit để giới hạn số ReplicaSet cũ được giữ lại sau rollout. Mặc định thường giữ 10 revision; có thể đặt thấp hơn hoặc cao hơn tùy tài nguyên và chính sách lưu lịch sử.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 4
  revisionHistoryLimit: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api@sha256:0123456789abcdef
~~~

Nếu revision cũ đã bị garbage collection, kubectl rollout undo không thể khôi phục revision đó từ Deployment history. Cần giữ artifact và manifest trong registry/Git/Helm hoặc release store có chính sách retention riêng.

Đặt revisionHistoryLimit bằng 0 có thể khiến các ReplicaSet cũ được dọn sau khi rollout hoàn tất; khi đó không còn lịch sử ReplicaSet để undo. Không giảm giới hạn chỉ để tiết kiệm một lượng nhỏ tài nguyên mà chưa đánh giá nhu cầu điều tra và rollback.

## 4. Ghi release metadata để truy vết được

Một rollout history hữu ích nên liên kết revision với các định danh bất biến:

- Release ID và service name.
- Git commit SHA.
- Image digest, không chỉ tag.
- Chart version và Helm revision nếu dùng Helm.
- ConfigMap/Secret reference version.
- Feature flag/routing policy revision.
- Database schema/migration version.
- Người hoặc pipeline khởi tạo release.
- Thời điểm bắt đầu/kết thúc và incident/change ID.

Không ghi giá trị Secret vào annotation, change-cause, event hoặc label. Chỉ ghi secret reference/version nếu cần truy vết.

## 5. Application rollback bằng kubectl rollout undo

Với Deployment, có thể xem lịch sử rồi quay về revision trước:

~~~bash
kubectl rollout history deployment/catalog-api -n production
kubectl rollout undo deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production
~~~

Hoặc chỉ định revision:

~~~bash
kubectl rollout undo deployment/catalog-api -n production --to-revision=7
~~~

Lệnh undo cập nhật Pod template của Deployment về template được lưu trong revision được chọn. Deployment controller sau đó thực hiện một rollout mới theo strategy hiện tại.

Điểm quan trọng: rollback tạo một revision mới cho trạng thái Pod template được khôi phục. Số revision không quay ngược về số cũ; history tiếp tục tiến lên. Ví dụ revision 9 bị lỗi, undo về template của revision 7 có thể tạo revision 10 chứa template của revision 7.

Lệnh undo không khôi phục:

- Database schema hoặc dữ liệu.
- ConfigMap/Secret object đã bị sửa tại chỗ.
- Helm values hoặc Git desired state.
- Feature flag và routing rule ở hệ thống ngoài.
- Message đã ack/commit hoặc event đã phát.
- File/object đã ghi vào storage.
- Side effect ở payment provider, email hoặc webhook.
- PVC data hoặc volume snapshot.

Sau khi undo, phải xác minh image digest, Pod template, traffic, health và business behavior.

## 6. Khi nào dùng rollout undo và khi nào dùng apply lại manifest?

kubectl rollout undo tiện cho rollback trực tiếp trong Kubernetes khi Deployment revision đúng đã được lưu và không có controller khác ghi đè desired state.

Dùng manifest/Git revert khi:

- Hệ thống dùng GitOps và Git là nguồn desired state.
- Cần review/audit thay đổi trước khi apply.
- Cần khôi phục đồng thời nhiều resource.
- Cần đưa cả ConfigMap/Service/Ingress/HPA hoặc policy về một revision đã biết.
- Cần tái tạo môi trường từ artifact đã lưu.

Không để GitOps controller và thao tác kubectl thủ công tranh quyền điều khiển. Nếu sửa cluster bằng kubectl rollout undo nhưng Git vẫn khai báo Candidate, Argo CD/Flux hoặc controller tương tự có thể áp dụng lại Candidate. Với GitOps, revert commit hoặc cập nhật desired state theo quy trình được duyệt; sau đó theo dõi reconciliation.

## 7. ConfigMap và Secret có thể làm rollback không đầy đủ

Deployment revision lưu Pod template, không phải snapshot của mọi object mà Pod tham chiếu.

Ví dụ Pod template tham chiếu ConfigMap tên cố định catalog-config. Nếu nội dung ConfigMap được sửa tại chỗ nhưng Pod template không đổi, Deployment có thể không tạo revision mới. Với volume mount, kubelet có thể cập nhật nội dung projected volume theo cơ chế của Kubernetes; với environment variable, process đang chạy không tự nhận giá trị mới. Một rollback Deployment vẫn có thể tham chiếu cùng ConfigMap đã bị sửa.

Cách kiểm soát:

- Dùng tên ConfigMap/Secret có version hoặc content hash.
- Gắn checksum annotation vào Pod template để thay đổi config tạo revision mới.
- Quản lý config trong Git/secret manager có version.
- Không ghi plaintext Secret vào annotation hoặc checksum input có thể làm lộ giá trị.
- Giữ bản config cũ trong retention window.
- Kiểm tra cách application reload config.

Ví dụ checksum annotation cho ConfigMap không nhạy cảm:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "sha256:config-content-hash"
~~~

Nếu nội dung config đổi, pipeline cập nhật checksum trong Pod template để kích hoạt rollout. Với Secret, chỉ dùng hash/reference được thiết kế an toàn; tránh tạo hash dễ bị dò từ secret entropy thấp.

## 8. Rollout history khác với Helm release history

Helm có lịch sử release riêng:

~~~bash
helm history catalog-api -n production
helm status catalog-api -n production
helm rollback catalog-api 12 -n production
~~~

Helm rollback áp dụng lại manifest của một Helm revision theo cơ chế Helm. Nó không tự hoàn tác dữ liệu database, external API hoặc side effect của hook. Kubernetes Deployment sau đó có thể tạo revision mới dựa trên Pod template được áp dụng.

Một lần Helm rollback có thể cập nhật nhiều resource, nhưng cần kiểm tra hook, CRD, resource được quản lý ngoài release và các thay đổi thủ công. Helm history và Deployment history phải được ghi lại riêng trong incident timeline.

Không đưa Secret plaintext vào Helm values hoặc --set. Nếu Helm release lưu secret reference, chỉ reference/version được phép xuất hiện trong history và log.

## 9. Rollback ứng dụng không phải rollback database

Ứng dụng và database có vòng đời khác nhau:

- Code thường có thể thay bằng image trước.
- Schema có thể đã được mở rộng, thu hẹp hoặc đổi kiểu.
- Dữ liệu có thể đã được ghi theo semantics mới.
- Event có thể đã phát đến consumer khác.
- Một transaction bên ngoài có thể đã hoàn tất không thể đảo ngược.
- Backup có thể không bao gồm side effect ở hệ thống khác.

Ví dụ release mới thêm cột order_status_v2, backfill dữ liệu và bắt đầu chỉ ghi vào cột mới. Nếu code cũ chỉ đọc order_status cũ, rollback image có thể phục vụ dữ liệu stale hoặc sai. Nếu migration đã xóa cột cũ, code cũ có thể crash.

Trước khi rollback ứng dụng, phải xác định schema/data compatibility của target release.

## 10. Thiết kế migration theo Expand-Contract

Expand-Contract giảm nhu cầu rollback database bằng cách giữ tương thích giữa code cũ và mới trong thời gian rollout.

~~~mermaid
flowchart TD
    A["Schema cũ + App v1"] --> B["Expand: thêm schema mới tương thích"]
    B --> C["Deploy App v2 hỗ trợ schema cũ và mới"]
    C --> D["Backfill và xác minh dữ liệu"]
    D --> E["Chuyển read/write sang schema mới"]
    E --> F["Loại bỏ App v1 và hết rollback window"]
    F --> G["Contract: xóa schema cũ trong release riêng"]
~~~

Quy trình:

1. **Expand:** thêm bảng/cột/index mới theo cách code cũ vẫn hoạt động.
2. **Compatible application:** triển khai code có thể đọc/ghi theo cách tương thích cả hai schema.
3. **Backfill:** chuyển dữ liệu theo batch có checkpoint, giới hạn tải và có thể resume.
4. **Switch:** chuyển read path hoặc write path sang cấu trúc mới; xác minh invariant.
5. **Retire old code:** bảo đảm không còn Pod, worker hoặc consumer nào cần schema cũ.
6. **Contract:** chỉ xóa cột/bảng cũ sau rollback window và sau khi đã xác nhận không còn reader/writer cũ.

Không gộp expand và contract vào một deployment nếu còn cần khả năng rollback về code cũ. Migration destructive nên là bước riêng, có review và recovery plan.

## 11. Migration ngược có thực sự reversible không?

Một migration có file down hoặc script reverse không có nghĩa là dữ liệu có thể quay lại nguyên trạng.

| Thay đổi | Khả năng đảo ngược |
|---|---|
| Thêm nullable column chưa dùng | Thường có thể drop nếu chưa có dữ liệu cần giữ |
| Thêm index | Có thể drop index nếu không còn phụ thuộc |
| Rename column | Có thể rename ngược nếu chưa có writer mới gây lệch semantics |
| Chuyển dữ liệu từ cột A sang B | Có thể cần dual-write hoặc mapping để đảo ngược |
| Drop column chứa dữ liệu | Không thể khôi phục chỉ bằng migration down |
| Hash/encrypt/normalize dữ liệu có mất thông tin | Có thể không thể đảo ngược nếu không lưu bản gốc |
| Gộp nhiều record hoặc xóa duplicate | Có thể mất thông tin cần thiết để tách lại |
| Thay đổi trạng thái nghiệp vụ | Cần compensation theo nghiệp vụ, không chỉ SQL update |

Trước khi chạy migration down, hỏi:

- Dữ liệu mới có được ghi vào schema mới chưa?
- Có writer version mới đang hoạt động không?
- Có event hoặc consumer phụ thuộc schema mới không?
- Reverse mapping có mất thông tin không?
- Có backup/checkpoint đủ mới không?
- Migration có lock table hoặc downtime không?
- Rollback có gây duplicate/lost update không?

Nếu câu trả lời chưa rõ, không chạy migration down trong incident chỉ vì file tồn tại.


## 12. Ba lựa chọn phục hồi dữ liệu

### 12.1. Migration down hoặc reverse migration

Phù hợp khi thay đổi thực sự có thể đảo ngược và chưa có dữ liệu mới không thể map về schema cũ.

Cần chạy trên bản sao/staging trước, kiểm tra thời gian lock, transaction size, constraint và dữ liệu sau reverse. Migration down phải có precondition; nếu dữ liệu đã vượt khả năng reverse thì dừng và chuyển sang phương án khác.

### 12.2. Backup restore hoặc Point-in-Time Recovery

Restore từ backup/PITR phù hợp khi dữ liệu bị hỏng hoặc bị xóa trên phạm vi lớn và cần đưa database về thời điểm trước sự cố.

Cần biết:

- RPO: lượng dữ liệu tối đa có thể mất theo mục tiêu phục hồi.
- RTO: thời gian mục tiêu để dịch vụ hoạt động lại.
- Backup consistency và thời điểm snapshot.
- WAL/binlog/transaction log retention.
- Encryption key và quyền truy cập backup.
- Cách kiểm tra restore trước khi cutover.
- Cách reconcile transaction hợp lệ phát sinh sau restore point.

PITR về thời điểm trước sự cố sẽ loại bỏ các thay đổi sau thời điểm đó khỏi bản database được phục hồi. Điều này có thể làm mất giao dịch hợp lệ đã xảy ra sau restore point. Cần restore vào môi trường cô lập, kiểm tra dữ liệu và lập kế hoạch replay/reconcile trước khi chuyển traffic.

### 12.3. Roll-forward hoặc compensating action

Roll-forward thường phù hợp khi schema đã thay đổi hoặc dữ liệu mới không thể đảo ngược an toàn. Phát hành migration/code sửa lỗi để đưa dữ liệu về invariant đúng mà không xóa các transaction hợp lệ.

Compensation dùng khi side effect đã xảy ra ở hệ thống bên ngoài: hoàn tiền, hủy booking, phát event bù, điều chỉnh ledger hoặc gửi thông báo đính chính. Compensation là hành động nghiệp vụ mới có audit trail; không giả vờ rằng transaction trước chưa từng xảy ra.

## 13. Backup không phải là rollback tức thời

Backup giúp phục hồi dữ liệu nhưng có thể cần thời gian restore dài, ảnh hưởng RTO. Snapshot không luôn nhất quán nếu database hoặc storage chưa được quiesce/flush theo yêu cầu.

Trước khi phụ thuộc vào backup, cần kiểm tra:

- Backup thành công và có thể đọc.
- Restore test đã chạy gần đây.
- PITR log đủ liên tục.
- Encryption key có sẵn và có người được quyền dùng.
- RPO/RTO được đo thực tế.
- Database, object storage và message/event store có consistency plan.
- Restore không ghi đè dữ liệu hợp lệ mới hơn ngoài dự kiến.

Không kết luận “có backup” là đủ. Bằng chứng là restore test và khả năng đạt RPO/RTO.

## 14. Phối hợp rollback với Rolling Update, Blue-Green và Canary

| Chiến lược | Khôi phục ứng dụng | Rủi ro dữ liệu cần kiểm tra |
|---|---|---|
| Recreate | Tạo lại workload từ image/config cũ; có thể có downtime | Request/job đang xử lý, transaction dang dở và session mất |
| Rolling Update | Roll về Pod template cũ hoặc apply manifest cũ | Code cũ phải tương thích với schema và dữ liệu đã ghi bởi Candidate |
| Blue-Green | Chuyển route về Blue nếu Blue còn khả dụng | Green có thể đã ghi dữ liệu/schema/event mà Blue không hiểu |
| Canary | Đưa Candidate weight về 0 hoặc về mức an toàn, rồi phục hồi stable | Candidate đã xử lý một phần transaction; cần kiểm tra ownership, duplicate và side effect |

Traffic rollback không đồng nghĩa data rollback. Khi Candidate đã nhận production traffic, nó có thể đã ghi dữ liệu hoặc phát event trước khi bị rút. Cần đánh giá mọi write trong cửa sổ Candidate exposure.

Với background worker, cần dừng nhận job mới, xử lý job in-flight và kiểm tra offset/ack/lease. Không chỉ đưa HTTP route về stable rồi cho rằng toàn bộ release đã rollback.

## 15. Ví dụ triển khai an toàn với image và config revision

Dùng image digest bất biến và config reference version hóa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 4
  revisionHistoryLimit: 10
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
      annotations:
        release.example.com/id: "catalog-4.8.2"
        config.example.com/revision: "catalog-config-184"
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api@sha256:0123456789abcdef
          envFrom:
            - configMapRef:
                name: catalog-api-config-184
~~~

Ví dụ dùng digest rút gọn để minh họa; manifest thực tế phải có digest đầy đủ. ConfigMap version hóa giúp rollback Pod template tham chiếu đúng config revision. Nếu có Secret, chỉ tham chiếu object/version phù hợp và không ghi secret value vào annotation.

Khi phát hành revision mới, lưu manifest đã render, image digest, config revision và schema version trong release record. Đó là dữ liệu cần để tái tạo release, không phải chỉ số Deployment revision.

## 16. Trình tự quyết định rollback ứng dụng và dữ liệu

Một decision flow có thể dùng:

~~~mermaid
flowchart TD
    A["Phát hiện release lỗi"] --> B["Dừng mở rộng traffic"]
    B --> C["Xác định target app/config revision"]
    C --> D["Kiểm tra schema và data compatibility"]
    D --> E{"Code cũ tương thích dữ liệu hiện tại?"}
    E -->|Có| F["Rollback app/routing"]
    E -->|Không| G{"Có thể reverse migration an toàn?"}
    G -->|Có, đã kiểm chứng| H["Reverse migration có kiểm soát"]
    G -->|Không| I{"Có thể roll-forward/compensate?"}
    I -->|Có| J["Triển khai fix hoặc compensation"]
    I -->|Không| K["Restore/PITR trong môi trường cô lập và reconcile"]
    F --> L["Verify traffic, business và data invariants"]
    H --> L
    J --> L
    K --> L
    L --> M["Recovery window và sign-off"]
~~~

Trước hết dừng tăng exposure. Sau đó xác định target code/config và kiểm tra dữ liệu đã bị tác động đến đâu. Chỉ rollback app ngay khi target cũ tương thích; nếu không, chọn reverse migration, roll-forward/compensation hoặc restore/PITR theo bằng chứng.

## 17. Runbook: xem lịch sử và rollback Deployment

**Bước 1 – Thu thập release identity**

- Ghi incident/change ID, release ID, Git commit và image digest.
- Ghi Deployment revision, Helm revision và config revision.
- Ghi schema/migration version và thời điểm Candidate bắt đầu nhận traffic.

**Bước 2 – Kiểm tra rollout history**

~~~bash
kubectl rollout history deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production --revision=7
kubectl get rs -n production -l app=catalog-api -o wide
~~~

- Xác minh revision mục tiêu còn tồn tại.
- Kiểm tra image digest, command, env references, volume và probe.
- Xác minh revision không trỏ tới mutable tag hoặc config object đã bị sửa.

**Bước 3 – Kiểm tra data compatibility**

- Xác định migration đã chạy.
- Kiểm tra cột/bảng/index đã thêm, đổi hoặc xóa.
- Xác định Candidate đã ghi loại dữ liệu nào.
- Kiểm tra consumer, event và external side effect.
- Chọn rollback, roll-forward, reverse migration hoặc restore.

**Bước 4 – Cập nhật nguồn desired state**

- Với GitOps, revert/update commit theo review policy.
- Với Helm, chọn revision phù hợp và xem manifest trước.
- Với triển khai trực tiếp, xác nhận revision và target image/config.
- Tránh để controller khác ghi đè quyết định.

**Bước 5 – Thực hiện application rollback khi tương thích**

~~~bash
kubectl rollout undo deployment/catalog-api -n production --to-revision=7
kubectl rollout status deployment/catalog-api -n production
~~~

- Theo dõi Pod mới, readiness và events.
- Xác minh revision mới được tạo từ Pod template mục tiêu.
- Kiểm tra route và traffic thực tế.

**Bước 6 – Phục hồi dữ liệu nếu cần**

- Chạy reverse migration chỉ khi đã chứng minh an toàn.
- Hoặc roll-forward/compensation.
- Hoặc restore PITR vào môi trường cô lập rồi reconcile.
- Ghi rõ RPO, RTO và data loss window.

**Bước 7 – Xác minh và đóng incident**

- Chạy synthetic transaction.
- Kiểm tra SLI/SLO và business invariant.
- Kiểm tra queue, event, duplicate và missing record.
- Xác nhận mọi region đã hội tụ.
- Lưu recovery report và sign-off.

## 18. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Nghĩ rollout undo hoàn tác database | Code cũ gặp schema/data mới hoặc sai nghiệp vụ | Kiểm tra migration compatibility riêng |
| Coi Deployment revision là release record đầy đủ | Thiếu Git, image digest, config và schema identity | Lưu release manifest/metadata bất biến |
| Dùng mutable image tag | Rollback về cùng tag nhưng image bytes đã đổi | Pin image digest |
| Sửa ConfigMap tại chỗ | Revision cũ vẫn tham chiếu nội dung config mới | Version hóa config và checksum Pod template |
| Đặt revisionHistoryLimit quá thấp | Không còn ReplicaSet để undo | Giữ lịch sử phù hợp và lưu artifact độc lập |
| Manual undo trong GitOps | Controller đưa Candidate trở lại | Cập nhật Git desired state |
| Chạy migration down tự động | Mất dữ liệu hoặc làm hỏng dữ liệu mới | Đánh giá reversibility và precondition |
| Restore backup trực tiếp lên production | Ghi đè giao dịch hợp lệ sau restore point | Restore cô lập và reconcile trước cutover |
| Chỉ chuyển Canary weight về 0 | Worker/connection cũ vẫn tạo side effect | Kiểm tra traffic, ownership và in-flight work |
| Đóng incident khi Pod Ready | Business flow hoặc data integrity chưa phục hồi | Recovery gates và recovery window |

## 19. Bài thực hành: rollback code nhưng giữ dữ liệu đúng

Thực hiện trong lab/staging với database test, hai image version và dữ liệu giả lập. Không chạy migration destructive trên production.

**Bước 1 – Tạo baseline**

- Deploy app v1 với schema v1.
- Tạo một số record test.
- Ghi Deployment revision, image digest và schema version.
- Chạy synthetic transaction và lưu kết quả.

**Bước 2 – Thực hiện expand migration**

- Thêm cột mới nullable hoặc bảng mới.
- Giữ schema cũ để v1 vẫn hoạt động.
- Kiểm tra query và constraint.
- Xác nhận migration không làm gián đoạn request hiện tại.

**Bước 3 – Deploy app v2**

- Deploy image digest v2.
- Cho app v2 đọc/ghi theo logic tương thích.
- Ghi Deployment revision mới và config revision.
- Tạo thêm record bằng v2.

**Bước 4 – Mô phỏng release lỗi**

- Kích hoạt lỗi ứng dụng có kiểm soát.
- Dừng mở rộng traffic.
- Xác định record nào đã được v2 tạo/cập nhật.
- Xác minh v1 có thể đọc dữ liệu hiện tại.

**Bước 5 – Rollback ứng dụng**

- Xem rollout history.
- Rollback về Pod template v1.
- Xác minh Deployment tạo revision mới.
- Chạy synthetic transaction bằng v1.
- Kiểm tra dữ liệu do v2 ghi vẫn đọc được và không mất.

**Bước 6 – Thử data recovery trong database test riêng**

- Tạo một thay đổi có thể reverse và kiểm tra precondition.
- Tạo một thay đổi không thể reverse, không cố chạy migration down.
- Mô phỏng restore PITR trên bản sao và tính lượng transaction sau restore point cần reconcile.
- Ghi quyết định roll-forward/compensation.

**Bước 7 – Xác minh hoàn tất**

- Kiểm tra image digest/config/schema version.
- Kiểm tra data invariant và duplicate.
- Kiểm tra queue/event side effect.
- Ghi recovery report, RPO/RTO và data loss window giả lập.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Release identity | Release ID, Git commit, image digest |
| Kubernetes history | Deployment revision, ReplicaSet và change-cause |
| Config | ConfigMap/Secret reference version |
| Helm/GitOps | Helm revision và Git desired-state commit |
| Schema | Current migration/schema version |
| Compatibility | Code cũ có đọc/ghi dữ liệu hiện tại được không |
| Application rollback | Target revision và rollout result |
| Data recovery | Down migration / roll-forward / PITR / compensation |
| RPO/RTO | Mục tiêu và kết quả đo |
| Data integrity | Missing, duplicate và business invariants |
| Kết luận | Pass / Fail / Inconclusive và rủi ro còn lại |

## 20. Tiêu chí hoàn thành

Nhóm vận hành phân biệt đúng rollout history, application rollback và data rollback khi chứng minh được:

- Deployment revision gắn với Pod template và ReplicaSet, không bị nhầm với Git/Helm/database revision.
- Rollout history còn đủ revision cần thiết và image digest có thể tái tạo.
- Lệnh rollout undo được hiểu là khôi phục Pod template, tạo rollout revision mới.
- ConfigMap/Secret reference và GitOps desired state được kiểm soát khi rollback.
- Release identity liên kết code, image, config, schema và routing.
- Schema/data compatibility của target release được kiểm tra trước application rollback.
- Expand-Contract được dùng để giữ tương thích trong rollback window.
- Migration down chỉ chạy khi thực sự reversible và đã kiểm chứng.
- Backup/PITR có restore test, RPO/RTO và kế hoạch reconcile transaction sau restore point.
- Roll-forward/compensation được chọn khi đảo ngược dữ liệu không an toàn.
- Side effect, event, queue, worker và external system được kiểm tra.
- Recovery được xác minh bằng business transaction, data invariants và recovery window.

Kubernetes rollout history trả lời workload đã dùng Pod template nào; application rollback đưa code/config/routing về một trạng thái đã biết; data recovery xử lý những thay đổi đã xảy ra trong database và hệ thống bên ngoài. Ba việc này cần được điều phối cùng nhau nhưng phải có bằng chứng riêng. Thiết kế migration tương thích và giữ release metadata bất biến giúp rollback ứng dụng nhanh hơn, còn kế hoạch backup, PITR, roll-forward và compensation bảo vệ dữ liệu khi code cũ không thể quay lại an toàn.





