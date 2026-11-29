# Thiết lập RTO, RPO cùng phạm vi dữ liệu cần bảo vệ

> **Chương:** Sao lưu và phục hồi
>
> **Bối cảnh:** Kubernetes duy trì trạng thái mong muốn của Pod, Deployment và các tài nguyên điều phối, nhưng khả năng tự tạo lại Pod không đồng nghĩa khả năng khôi phục dữ liệu hay toàn bộ dịch vụ sau sự cố. Bài học hướng dẫn đặt mục tiêu thời gian phục hồi, lượng dữ liệu được phép mất và chọn những tài sản phải sao lưu cho workload chạy trên cluster, bao gồm mạng, lưu trữ, RBAC, autoscaling và các phụ thuộc bên ngoài.

## 1. Vì sao cần RTO, RPO trước khi chọn công cụ backup?

Giả sử một Deployment **checkout-api** ở namespace **shop** có ba Pod. Khi một Pod lỗi, ReplicaSet có thể tạo Pod khác. Tuy nhiên, nếu database giao dịch bị xóa nhầm hoặc volume chứa dữ liệu bị hỏng, việc tạo thêm Pod chỉ tái tạo **tiến trình** chứ không phục hồi trạng thái giao dịch.

Ngược lại, có đầy đủ bản backup nhưng phải mất tám giờ để tải dữ liệu, tạo lại secret và chuyển traffic thì tổ chức vẫn không đáp ứng yêu cầu khôi phục trong ba mươi phút. Một hệ thống chỉ có thể được đánh giá là có khả năng phục hồi khi cùng trả lời:

1. **Phải phục hồi nhanh đến đâu?** Đây là câu hỏi về **RTO**.
2. **Được phép mất tối đa bao nhiêu dữ liệu?** Đây là câu hỏi về **RPO**.
3. **Phải khôi phục những tài sản và phụ thuộc nào để hành trình người dùng hoạt động?** Đây là câu hỏi về **phạm vi bảo vệ**.
4. **Kịch bản sự cố nào cần chịu được?** Xóa nhầm một tài nguyên, mất một node, hỏng cả cluster, mất zone, mất region hay bị xâm nhập tài khoản là những bài toán khác nhau.
5. **Có chứng cứ kiểm thử đạt mục tiêu hay không?** Job backup thành công và Pod Running chưa phải là một lần phục hồi thành công.

### Đường thời gian khôi phục

~~~mermaid
flowchart LR
    B["Điểm dữ liệu khôi phục được<br/>14:00"] --> F["Sự cố bắt đầu<br/>14:07"]
    F --> D["Phát hiện và kích hoạt<br/>14:10"]
    D --> R["Dịch vụ hoạt động lại<br/>14:32"]
    B -. "RPO thực tế: 7 phút dữ liệu" .-> F
    F -. "RTO thực tế: 25 phút" .-> R
~~~

Số phút trong sơ đồ **chỉ là ví dụ**. RPO thực tế phải đo từ **điểm nhất quán có thể restore đã kiểm chứng**, không nhất thiết là lúc job sao lưu kết thúc hoặc thời điểm object backup được tạo. RTO phải đo tới khi **tác vụ quan trọng của người dùng chạy được**, không dừng ở thời điểm API server hoặc Pod chuyển trạng thái Ready.

Sau bài này, người học có thể xác định RTO/RPO cho từng dịch vụ, lập danh mục dữ liệu Kubernetes và bên ngoài cần bảo vệ, chọn cơ chế backup theo mục tiêu, thiết kế runbook và diễn tập restore có bằng chứng.

## 2. Định nghĩa chính xác RTO và RPO

### RTO — Recovery Time Objective

**RTO** là **mục tiêu thời gian tối đa chấp nhận để khôi phục chức năng đã cam kết** sau một sự cố theo kịch bản đã định nghĩa.

Ví dụ: RTO của luồng checkout là **30 phút** khi một cluster không còn khả dụng. Tổ chức phải thống nhất:

- **Điểm bắt đầu:** từ lúc sự cố bắt đầu làm mất khả năng phục vụ, hay từ khi được phát hiện? Thông thường nên tính từ thời điểm dịch vụ bị ảnh hưởng, vì khách hàng đã chịu gián đoạn trước khi alert bắn.
- **Điểm kết thúc:** khi người dùng có thể thực hiện một checkout hợp lệ qua endpoint thật, tại chất lượng tối thiểu đã thống nhất. Chỉ tạo được Kubernetes objects hoặc DB khởi động là chưa đủ.
- **Phạm vi chức năng:** có thể yêu cầu checkout hoạt động trở lại trước, còn dashboard quản trị hay báo cáo batch được khôi phục sau.
- **Loại sự cố:** RTO mất một Pod có thể tính bằng giây hoặc phút, còn RTO mất một region thường khác hẳn; ghi rõ RTO nào áp dụng cho kịch bản nào.

Tổng thời gian khôi phục thực tế có thể chia thành:

~~~text
RTO thực đo =
  thời gian phát hiện
+ thời gian phân loại và ra quyết định
+ thời gian provision/định tuyến môi trường thay thế
+ thời gian lấy và restore dữ liệu
+ thời gian khởi động/warm-up phụ thuộc và workload
+ thời gian xác minh, chuyển traffic và kiểm tra giao dịch
~~~

Các bước có thể **chạy song song** và có thể chồng lấn. Khi dự toán RTO, không tự cộng thời gian tối đa từng bước nếu quy trình thiết kế chạy song song; khi đo RTO thật, dùng đồng hồ từ điểm bắt đầu đến kết thúc theo định nghĩa đã thống nhất.

### RPO — Recovery Point Objective

**RPO** là **mức mất dữ liệu tối đa chấp nhận được**, thường biểu diễn bằng khoảng thời gian từ sự cố quay ngược về **điểm dữ liệu nhất quán có thể phục hồi**.

Ví dụ: RPO checkout là **5 phút**. Nếu dữ liệu hiện tại mất tại **14:07**, điểm khôi phục hữu dụng phải đạt **14:02 hoặc mới hơn** theo cách đo thời gian của ứng dụng. Khôi phục tại **14:00** đồng nghĩa khoảng mất dữ liệu là 7 phút và **không đạt RPO 5 phút**, dù job backup chạy đúng lịch.

Cần phân biệt:

| Thuật ngữ | Ý nghĩa | Không thể suy ra trực tiếp |
| --- | --- | --- |
| **Backup schedule** | Bao lâu khởi chạy một job backup | RPO được bảo đảm bằng chính chu kỳ đó |
| **Backup completion time** | Khi công việc sao lưu kết thúc | Mốc nhất quán dữ liệu cuối cùng chứa trong bản backup |
| **Last recoverable point** | Mốc mới nhất thực sự có thể restore một cách nhất quán | Dữ liệu đã hoàn tất replay/kiểm tra nghiệp vụ |
| **RPO objective** | Mức mất dữ liệu lớn nhất được chấp nhận | RPO thực tế luôn đạt mục tiêu |
| **RPO thực tế** | Chênh lệch giữa mốc mất dữ liệu và điểm khôi phục có thể dùng | Số transaction bị mất nếu lưu lượng khác nhau |

Nếu database chấp nhận **50 giao dịch/giây**, mất 5 phút cuối có thể tương đương rất nhiều giao dịch. Vì vậy ngoài RPO theo phút, đôi khi phải theo dõi **số transaction, sự kiện hoặc bản ghi nghiệp vụ bị mất**.

### RTO khác RPO và khác SLA/SLO

| Chỉ tiêu | Trả lời | Ví dụ |
| --- | --- | --- |
| **SLO availability** | Dịch vụ đạt chất lượng trong bao nhiêu thời gian/yêu cầu? | 99,9% yêu cầu checkout hợp lệ thành công trong 30 ngày |
| **RTO** | Sau một sự cố cụ thể, cần phục hồi trong bao lâu? | 30 phút khi mất cluster chính |
| **RPO** | Được mất bao nhiêu dữ liệu mới nhất? | Tối đa 5 phút dữ liệu giao dịch |
| **Retention** | Giữ các bản sao và lịch sử trong bao lâu? | Giữ backup trong 30 ngày, bản lưu trữ theo quy định lâu hơn |
| **Backup success rate** | Bao nhiêu job báo hoàn tất? | 99% job hoàn tất; vẫn cần kiểm tra khả năng restore |

SLO 99,9% không đồng nghĩa mỗi incident có RTO 43,2 phút. SLO mô tả chất lượng trên một cửa sổ đo; RTO là mục tiêu cho một kịch bản khôi phục. Retention 30 ngày không đồng nghĩa RPO 30 ngày.

### RPO bằng không cần thiết kế đặc biệt

Mục tiêu **RPO = 0** đòi hỏi cơ chế không mất dữ liệu đã xác nhận khi chuyển sang hệ thống phục hồi, chẳng hạn các dạng replication đồng bộ/commit có quorum phù hợp **trong failure domain được bảo vệ**, cùng khả năng fencing và consistency của ứng dụng. Chỉ sao lưu thường xuyên hoặc dùng replication bất đồng bộ **không tự bảo đảm RPO = 0**. Cấu hình đồng bộ còn có chi phí về latency và availability; phải cân nhắc với chủ nghiệp vụ.

## 3. Đặt mục tiêu theo tác động kinh doanh, không theo loại tài nguyên

RTO/RPO không nên được quyết định chỉ vì PVC có kích thước 1 TiB hay vì công cụ backup có cron mỗi 6 giờ. Hãy bắt đầu bằng **Business Impact Analysis (BIA)**: điều gì xảy ra khi chức năng không hoạt động hoặc dữ liệu cuối bị mất?

### Câu hỏi phỏng vấn chủ dịch vụ

1. **Chức năng nào là thiết yếu?** Checkout, xác thực, tra cứu đơn hàng, báo cáo, hệ thống quản trị?
2. **Mất dịch vụ trong 5, 30, 60 phút có tác động gì?** Doanh thu, đơn hàng, cam kết đối tác, vận hành nội bộ?
3. **Dữ liệu nào có thể tái tạo từ nguồn khác?** Cache, index tìm kiếm, file build; mất thời gian tái tạo bao lâu?
4. **Dữ liệu nào không thể tái tạo?** Giao dịch được xác nhận, thay đổi của người dùng, khóa mã hóa hoặc dữ liệu nhận từ bên thứ ba.
5. **Có yêu cầu pháp lý hoặc hợp đồng nào?** Địa điểm lưu, thời hạn giữ, quyền xóa, mã hóa, kiểm soát truy cập?
6. **Phải bảo vệ trước sự cố nào?** Xóa nhầm, ransomware, lỗi release, corruption âm thầm, mất cluster hoặc mất cả account cloud?
7. **Ai được quyền tuyên bố mất dữ liệu chấp nhận được và phê duyệt failover?**

### Ví dụ phân loại mục tiêu cho nền tảng thương mại

| Chức năng / dữ liệu | RTO minh họa | RPO minh họa | Lý do |
| --- | --- | --- | --- |
| **Checkout và trạng thái đơn hàng** | 30 phút | 5 phút | Dữ liệu giao dịch và trải nghiệm mua hàng quan trọng |
| **Đăng nhập / danh tính** | 1 giờ | 15 phút | Khó sử dụng hệ thống nếu không thể xác thực |
| **Catalog và giá sản phẩm** | 2 giờ | 1 giờ | Có thể đồng bộ từ nguồn quản trị; sai giá vẫn gây rủi ro |
| **Tìm kiếm và index cache** | 4 giờ | Có thể tái dựng | Cần đo thời gian reindex và tải xuống dữ liệu nguồn |
| **Báo cáo tổng hợp định kỳ** | 24 giờ | 24 giờ | Có thể tính lại từ giao dịch gốc |
| **Manifest GitOps / IaC** | 1 giờ | Theo lịch commit và bản sao repo | Khôi phục định nghĩa hệ thống; không thay thế dữ liệu kinh doanh |

**Tất cả con số là ví dụ để học**, không phải chuẩn mặc định. Chủ sản phẩm, data owner, platform và security phải phê duyệt mục tiêu, xác định scenario cụ thể và đánh giá chi phí. Các mục tiêu quá ngắn làm tăng yêu cầu về sao chép, capacity dự phòng, bảo mật, đồng bộ và diễn tập.

### Liên kết mục tiêu với kịch bản

Một dịch vụ có thể cần nhiều dòng mục tiêu:

| Kịch bản | Điều có thể còn hoạt động | Chiến lược chính |
| --- | --- | --- |
| **Một Pod lỗi** | Các replica và dữ liệu bền vững | Readiness, replica, controller, retry |
| **Một node lỗi** | Replica ở node khác, storage/network | Anti-affinity/topology, capacity và rescheduling |
| **Xóa nhầm ConfigMap/Secret** | Dữ liệu ứng dụng có thể vẫn nguyên | GitOps/backup cấu hình, quy trình truy cập key |
| **Corruption trong database** | Cluster và Pod vẫn chạy nhưng dữ liệu sai | Restore về mốc sạch, WAL/PITR, đối soát dữ liệu |
| **Mất cả cluster** | Có thể vẫn còn external database/object store | IaC, backup Kubernetes objects, cluster bootstrap, chuyển traffic |
| **Mất zone/region hoặc account** | Một phần storage, KMS, registry, DNS có thể mất | Bản sao khác miền lỗi, IAM độc lập, replication và DR site |
| **Ransomware/xóa backup** | Backup trong cùng quyền quản trị có thể bị ảnh hưởng | Immutable/offsite copies, separation of duties, restore drill |

Mục tiêu RTO/RPO phải nói rõ **kịch bản**. Một thiết kế đạt RTO 30 phút khi Pod crash có thể hoàn toàn không đạt khi mất toàn bộ region.

## 4. Lập bản đồ phạm vi dữ liệu cần bảo vệ

Khả năng phục hồi Kubernetes bao gồm nhiều lớp; không phải mọi thứ đều được lưu trong **etcd** hoặc trong một **PVC**.

~~~mermaid
flowchart TB
    U["Hành trình người dùng: checkout"] --> APP["Workload: Deployment / Service / HPA"]
    APP --> K["Cấu hình Kubernetes: manifests, CRDs, RBAC, Secrets"]
    APP --> D["Dữ liệu nghiệp vụ: DB, PVC, object storage, queue"]
    APP --> EXT["Phụ thuộc ngoài cluster: DNS, KMS, IAM, registry, thanh toán"]
    K --> BK["Backup cấu hình + GitOps / IaC"]
    D --> BD["Backup nhất quán dữ liệu + WAL / snapshots / versioning"]
    EXT --> BR["Sao lưu cấu hình, quyền và phương án khôi phục phụ thuộc"]
    BK --> TEST["Restore drill và xác minh RTO/RPO"]
    BD --> TEST
    BR --> TEST
~~~

### 4.1. Tài nguyên Kubernetes

| Nhóm | Ví dụ | Cần lưu / tái tạo thế nào? |
| --- | --- | --- |
| **Workload declarations** | Deployment, StatefulSet, DaemonSet, Job, CronJob | GitOps/IaC hoặc bản backup API objects có version |
| **Traffic/network** | Service, Ingress/Gateway API, NetworkPolicy, DNS settings | Manifest, cấu hình LB/DNS/cloud ngoài cluster, chứng chỉ |
| **Scheduling/availability** | HPA, PDB, ResourceQuota, LimitRange, affinity, topology | Manifest, quyết định sizing và cấu hình node pool |
| **Storage mapping** | StorageClass, PV, PVC, VolumeSnapshot/VolumeSnapshotClass | Cấu hình và metadata khôi phục + dữ liệu volume thực |
| **Security/identity** | ServiceAccount, RBAC, NetworkPolicy, admission policies | Manifest, cloud IAM mapping, KMS và quy trình cấp lại Secrets |
| **Extensions** | CRD, custom resources, operators, webhook configs | Backup CRD/CR và thứ tự cài operator/webhook tương thích |
| **Cluster bootstrap** | Node pools, CNI, CSI, DNS, ingress controller, autoscaler | IaC và runbook theo phiên bản, network/cloud resources |

**etcd** chứa trạng thái API Kubernetes, nhưng không chứa toàn bộ dữ liệu được ghi bên trong ứng dụng, database ở ngoài cluster hay byte trên PV. Ngay cả khi có snapshot etcd, việc khôi phục control plane không phải thao tác “khôi phục từng namespace” đơn giản, nhất là khi chuyển sang một cluster mới hoặc managed Kubernetes.

**GitOps/IaC** giúp tái tạo định nghĩa tài nguyên, nhưng phải xét:

- Bản Git đã đồng bộ tới mốc mong muốn chưa?
- Những thay đổi khẩn cấp ngoài Git có được ghi lại hoặc đồng bộ không?
- CRD/operator đã cài đúng **phiên bản tương thích** trước khi apply custom resources chưa?
- External resources (DNS, load balancer, network, cloud IAM) có được tạo lại khi cluster mất không?
- Git repo/registry/CI/CD có thể truy cập khi region hoặc tài khoản nguồn gặp sự cố không?

### 4.2. Dữ liệu bền vững và dữ liệu có thể tái tạo

| Nơi dữ liệu tồn tại | Có được giữ khi Pod bị thay thế? | Hướng bảo vệ |
| --- | --- | --- |
| **Container writable layer** | Thường mất khi container bị thay thế | Không lưu dữ liệu cần bền vững tại đây |
| **emptyDir** | Tồn tại theo vòng đời Pod, mất khi Pod bị xóa | Dùng cho temp/cache; xác định khả năng tạo lại |
| **PVC/PV** | Có thể bền vững độc lập vòng đời Pod | Snapshot, volume backup, database-native backup, kiểm tra topology/access mode |
| **Database managed ngoài cluster** | Độc lập Pod; theo SLA/backup của dịch vụ DB | Backup/PITR, replication, export nếu cần, test restore |
| **Object storage** | Thường bền vững độc lập Pod | Versioning, replication, retention/immutability, kiểm thử khôi phục |
| **Queue/stream** | Phụ thuộc retention, durability và kiến trúc broker | Replication, replay, checkpoint, backup metadata và ordering |
| **Cache/index/search** | Thường có thể dựng lại nhưng tốn thời gian | Backup tùy chi phí tái tạo; đo thời gian warm-up/reindex |

Không coi **PVC là backup**. PVC là giao diện yêu cầu lưu trữ; nếu dữ liệu bên trong bị xóa hoặc mã hóa sai, Pod mới mount volume vẫn thấy dữ liệu đã hỏng. Tương tự, **replication** có thể sao chép cả lệnh xóa hoặc corruption sang bản sao; cần giữ điểm khôi phục độc lập.

### 4.3. Secrets, certificates và khóa mã hóa

Cần đánh giá riêng:

- **Secret Kubernetes:** có thể nằm trong API/etcd và được biểu diễn bằng base64 khi xuất YAML; base64 **không phải mã hóa bảo mật**. Tránh xuất Secret ra file thường hoặc log trong quy trình backup.
- **KMS keys:** nếu backup được mã hóa bằng key mà cluster dự phòng không truy cập được, dữ liệu có thể không restore được dù bản backup còn nguyên.
- **Credentials/token:** xác định cái gì cần phục hồi, cái gì phải **phát hành lại** vì đã hết hạn hoặc bị thu hồi sau incident.
- **TLS certificates, DNS và registry credentials:** nếu thiếu, ứng dụng có thể Running nhưng không phục vụ được.
- **External Secrets/Vault/secret operator:** manifest chỉ là tham chiếu; phải bảo vệ kho bí mật và quy trình giải mã/bàn giao quyền bên ngoài cluster.

**Không ghi giá trị Secret vào tài liệu, ticket hoặc log kiểm thử.** Bản backup có thể chứa dữ liệu nhạy cảm, nên phân quyền, mã hóa, audit và kiểm tra phục hồi phải được thiết kế như một phần của khả năng khôi phục.

### 4.4. Quan hệ phụ thuộc và thứ tự khôi phục

Một danh mục dữ liệu tốt ghi lại thứ tự phụ thuộc:

~~~mermaid
flowchart TD
    I["Cloud account / IAM / KMS / network"] --> C["Cluster + CNI / CSI / DNS"]
    C --> O["CRDs / operators / admission policy"]
    O --> S["Secrets / config / StorageClass / PVC"]
    S --> D["Database / queue / persistent data"]
    D --> A["Applications / Deployments / Services"]
    A --> G["Ingress / DNS traffic switch / synthetic tests"]
    G --> V["Nghiệm thu giao dịch + RPO/RTO"]
~~~

Đây là thứ tự **tham khảo**, có thể điều chỉnh hoặc chạy song song khi dependency cho phép. Ví dụ external database có thể được phục hồi trước cluster mới; một số secret phải sẵn sàng trước khi cài operator; DNS/LB có thể được tạo trước nhưng chỉ chuyển traffic khi backend đã đạt readiness và dữ liệu đã được đối soát.

## 5. Chọn chiến lược backup theo từng loại dữ liệu

Một công cụ backup Kubernetes có thể lưu API resources và hỗ trợ snapshot/backup volume tùy plugin, nhưng không tự hiểu nhất quán nghiệp vụ của mọi database. Chọn cơ chế ở tầng phù hợp.

| Cơ chế | Phù hợp với | Ưu điểm | Giới hạn cần kiểm chứng |
| --- | --- | --- | --- |
| **GitOps/IaC** | Workload definitions, cloud resources, chính sách | Tái tạo desired state, review và version hóa | Không chứa toàn bộ dữ liệu PV/DB; secret thường nằm ở hệ thống riêng |
| **Kubernetes object backup** | Namespace/resource/CRD metadata và một phần config | Khôi phục tài nguyên khi xóa nhầm hoặc sang cluster | Không đồng nghĩa backup database/PV, thứ tự CRD/operator cần xử lý |
| **CSI VolumeSnapshot** | Dữ liệu volume được driver hỗ trợ | Snapshot nhanh, có thể giảm thời gian tạo điểm khôi phục | Tính nhất quán và khả năng sống sót khi mất region/account tùy storage backend |
| **File-level volume backup** | File trên volume và ứng dụng phù hợp | Có thể chuyển dữ liệu tới object backup độc lập | Tốc độ quét/chuyển lớn, consistency khi file đang được ghi |
| **Database-native backup** | PostgreSQL, MySQL, database phân tán | Hiểu transaction, log backup/PITR tùy database | Cần retention log, quyền, backup verification và restore đúng engine |
| **Replication** | Duy trì bản sao phục vụ hoặc site DR | Rút ngắn failover, giảm lag dữ liệu | Có thể lan truyền xóa nhầm/corruption; không thay thế backup |
| **Object versioning/immutability** | File, artifact, backup objects | Khôi phục phiên bản, giảm rủi ro bị xóa/sửa | Phải cấu hình retention, quyền và lifecycle đúng |
| **Event replay/checkpoint** | Stream/event-driven workloads | Tái tạo trạng thái từ log sự kiện | Phụ thuộc retention, ordering, schema và dữ liệu không bị mất |

### Crash consistency và application consistency

Giả sử database đang xử lý một transaction ghi qua nhiều trang/volume:

- **Crash-consistent snapshot** tương đương trạng thái đĩa tại một thời điểm như sau mất điện; database có thể cần replay journal/WAL khi khởi động. Nó không bảo đảm từng transaction nghiệp vụ đã hoàn tất hoặc nhiều volume đồng bộ cùng mốc.
- **Application-consistent backup** phối hợp với engine để tạo điểm dữ liệu phục hồi hợp lệ. Ví dụ PostgreSQL physical base backup cùng WAL cần thiết, hoặc logical dump theo snapshot nhất quán.
- **Multi-volume consistency** cần cơ chế đồng bộ nhóm hoặc phối hợp ứng dụng; tạo snapshot riêng lẻ của các PVC cách nhau vài phút không tự tạo một checkpoint xuyên nhiều volume.
- **Distributed transaction consistency** có thể yêu cầu lưu checkpoint, thứ tự sự kiện, offset và trạng thái bên ngoài database.

**RPO phải dựa trên điểm có thể restore nhất quán**. Một snapshot tồn tại không có nghĩa ứng dụng khởi động được; một database chạy lên không có nghĩa số dư/đơn hàng và sự kiện downstream nhất quán.

### Point-in-time recovery (PITR)

PITR thường dùng **base backup** cùng **log thay đổi liên tục** (ví dụ WAL của PostgreSQL) để phục hồi tới mốc hợp lệ. Với mục tiêu RPO thấp, phải bảo đảm:

1. Base backup có thể khôi phục và tương thích với engine/phiên bản.
2. Chuỗi log còn đầy đủ, đúng thứ tự, không có khoảng đứt.
3. Độ trễ archive/replication được quan sát; không coi lịch chạy backup là toàn bộ RPO.
4. Có thể chọn mốc **trước khi corruption/xóa nhầm bắt đầu**, không chỉ mốc mới nhất.
5. Dung lượng, thời gian tải/replay và kiểm tra nghiệp vụ đáp ứng RTO.
6. Có quy trình xác định giao dịch đã xác nhận với client nhưng nằm ngoài mốc khôi phục và đối soát theo nghiệp vụ.

Cơ chế PITR phụ thuộc database và dịch vụ managed cụ thể; không áp dụng trực tiếp một lệnh restore của engine này cho engine khác.

## 6. Tần suất backup, retention, bản sao độc lập và tính bất biến

### Chọn lịch theo RPO và khả năng vận hành

Ví dụ checkout có **RPO ≤ 5 phút**. Nếu hệ thống chỉ chụp snapshot **mỗi giờ**, không thể cam kết RPO 5 phút chỉ nhờ giữ snapshot 30 ngày. Cần một luồng bảo vệ khác như WAL archiving/replication với độ trễ thực tế được kiểm chứng.

Một chính sách mẫu:

| Dữ liệu | Nhịp bảo vệ minh họa | Retention minh họa | Kiểm soát chất lượng |
| --- | --- | --- | --- |
| DB giao dịch | Base backup hằng ngày + WAL liên tục | Base/WAL theo chính sách 30 ngày | Theo dõi WAL archive lag, restore PITR định kỳ |
| PVC tài liệu | Snapshot/backup theo mức thay đổi và RPO | 30 ngày + bản theo yêu cầu tuân thủ | Restore file mẫu, checksum và ứng dụng đọc được |
| Manifest/CRD | GitOps mỗi thay đổi + object backup định kỳ | Theo phiên bản và chính sách tổ chức | Rebuild cluster/namespace trong staging |
| Object storage uploads | Versioning và replication/bản sao độc lập | Theo vòng đời dữ liệu | Restore object version, kiểm tra quyền |
| Cache/index | Có thể không backup nếu tái tạo được | Theo nhu cầu | Đo thời gian reindex để kiểm chứng RTO |

Những con số trên chỉ để thiết kế học tập; lựa chọn thực tế cần theo BIA, chi phí, quyền và kịch bản mất dữ liệu. Với dữ liệu có yêu cầu xóa theo chính sách, retention của backup cũng phải tính đến quyền riêng tư và quy trình xử lý yêu cầu xóa.

### Bản backup phải sống sót qua failure domain

Nếu ứng dụng và backup cùng nằm trên một volume hoặc một account có cùng quyền xóa, lỗi vật lý hay sự cố bảo mật có thể phá hủy cả hai. Đánh giá:

- **Tách miền lỗi:** khác node/zone/region hoặc hệ thống lưu trữ ngoài phạm vi sự cố mục tiêu.
- **Tách quyền:** tài khoản/workload ghi backup không có quyền tùy ý xóa hoặc thay đổi retention của backup quan trọng; kiểm soát riêng quyền restore.
- **Immutability / object lock:** ngăn sửa/xóa trong khoảng retention nếu hệ thống hỗ trợ và cấu hình đúng.
- **Mã hóa:** encryption in transit/at rest, quản lý key và khả năng giải mã trong môi trường DR.
- **Độ bền bản sao:** checksum, phát hiện corruption, object integrity và kiểm thử restore.
- **Thời hạn:** lịch retention/lifecycle đủ dài để phát hiện và khôi phục từ **corruption phát hiện muộn**.

Nguyên tắc nhiều bản sao độc lập (ví dụ 3-2-1) là gợi ý về phòng thủ, không phải công thức bảo đảm RPO/RTO. Cần xác định rõ một kịch bản mất region hoặc mất tài khoản cloud có phá hủy cả quyền truy cập backup và key giải mã không.

### Không nhầm job thành công với dữ liệu phục hồi được

Một job backup có trạng thái **Completed** vẫn có thể thiếu PVC, bỏ sót custom resources, không có WAL cần thiết hoặc chứa snapshot không nhất quán. Vì vậy cần ba loại kiểm tra:

1. **Control plane của backup:** job schedule chạy, không lỗi, có metadata, tuổi bản backup trong ngưỡng.
2. **Integrity:** kích thước, checksum, object inventory, log stream liên tục, plugin và key khả dụng.
3. **Restore verification:** thực sự phục hồi vào môi trường cách ly, đọc dữ liệu và chạy phép thử nghiệp vụ.

## 7. Thiết kế kế hoạch khôi phục gắn với RTO

Một RTO có cơ sở cần **critical path** và thời gian đo từ diễn tập.

Ví dụ checkout cần RTO 30 phút khi mất cluster chính. Runbook dự kiến:

| Công đoạn | Thời gian giả định | Điều kiện |
| --- | ---: | --- |
| Phát hiện suy giảm và gọi đúng on-call | 3 phút | SLI và alert đáng tin |
| Xác định phạm vi, chọn phương án DR | 4 phút | Quyền và người phê duyệt sẵn |
| Provision/kiểm tra môi trường dự phòng | 7 phút | IaC, quotas, node pools, image, KMS đã chuẩn bị |
| Restore DB và các trạng thái cần thiết | 12 phút | Có dữ liệu/backup gần, thông lượng restore đủ |
| Khởi động workload và chuyển traffic | 6 phút | DNS/LB/Ingress, readiness, topology hợp lệ |
| Xác minh giao dịch và đóng bước failover | 5 phút | Synthetic checkout, đối soát dữ liệu, error rate |

Tổng tuần tự giả định là **37 phút**, tức **không đạt** RTO 30 phút nếu mọi việc phải nối tiếp. Muốn đạt mục tiêu có thể chuẩn bị sẵn cluster dự phòng, chạy provision song song với data restore, giảm thời gian truyền dữ liệu, tự động hóa kiểm chứng và đo lại. **Không được báo “đạt RTO” chỉ vì bảng thiết kế có tổng đẹp hơn**; kết quả phải đến từ diễn tập.

### Khôi phục phải ưu tiên chức năng

Khi hệ thống gồm checkout, notification, reporting và data warehouse:

- Ưu tiên dependency tối thiểu để người dùng **xác nhận đơn hàng** đúng.
- Xác định thành phần có thể **degrade tạm thời** mà không gây mất tính nhất quán: ví dụ báo cáo chậm, email gửi sau bằng queue bền vững.
- Tránh phục hồi các consumer phụ thuộc trước khi dữ liệu/offset đã được đồng bộ; có thể gây xử lý trùng và phát thông báo sai.
- Cần **idempotency key** và cơ chế đối soát nếu payment gateway đã xác nhận thanh toán nhưng database được restore lùi thời gian.
- Phân biệt **dịch vụ hoạt động tối thiểu** (RTO) với **khôi phục đầy đủ toàn bộ tính năng** (có thể có mục tiêu khác).

### Failover và failback

**Failover** chuyển workload/traffic sang site khỏe. **Failback** đưa dịch vụ về site ban đầu sau khi đã kiểm chứng dữ liệu và khả năng an toàn. Đây không chỉ là đổi DNS:

- **Fencing/quorum:** phải ngăn hai database writer cùng nhận ghi khi mạng partition hoặc primary cũ bất ngờ trở lại.
- **Session và caching:** dữ liệu session lưu cục bộ có thể mất; dùng shared session store hoặc chấp nhận logout theo yêu cầu nghiệp vụ.
- **DNS TTL, LB, certificate, hostname và NetworkPolicy:** phải đã được kiểm thử với đường traffic thay thế.
- **KMS, registry và service endpoints:** site DR phải pull được image và giải mã dữ liệu.
- **Failback:** cần làm rõ nguồn dữ liệu chuẩn, replication ngược, rollback plan và khả năng chênh lệch event.

Một DR plan chỉ mô tả **“kubectl apply tất cả YAML”** thường bỏ sót những điều kiện quyết định RTO và tính đúng đắn dữ liệu.

## 8. Ví dụ chính sách sao lưu Kubernetes với Velero

**Velero** là một giải pháp phổ biến để backup/restore Kubernetes API resources và hỗ trợ volume data qua cơ chế snapshot/backup khi được cấu hình. Nó **không phải thành phần Kubernetes mặc định**; ví dụ chỉ minh họa cách biến mục tiêu thành chính sách. Trước khi sử dụng, phải có bản Velero tương thích, BackupStorageLocation hợp lệ, credential và plugin/CSI/data mover phù hợp.

### Schedule minh họa cho metadata namespace

~~~yaml
apiVersion: velero.io/v1
kind: Schedule
metadata:
  name: shop-objects-every-6h
  namespace: velero
spec:
  schedule: "0 */6 * * *"
  template:
    includedNamespaces:
      - shop
    storageLocation: default
    ttl: 720h0m0s
    snapshotVolumes: false
~~~

Ý nghĩa:

- Chạy lịch **mỗi 6 giờ** theo lịch cron mà hệ thống sử dụng; cần kiểm tra timezone scheduler trong môi trường thật.
- Chỉ chọn namespace **shop**. Các tài nguyên cluster-scoped, phụ thuộc ngoài namespace hoặc resource loại trừ có thể không nằm trong bản backup theo cấu hình thực tế.
- **snapshotVolumes: false** nói rõ ví dụ này **không yêu cầu Velero snapshot volumes**. Đây chỉ là **backup resource/object** theo khả năng của bản Velero đã cài, **không thể dùng làm bằng chứng đã bảo vệ dữ liệu PVC/database**.
- **ttl: 720h0m0s** chỉ định khoảng tồn tại backup theo chính sách của Velero, không thay thế retention/immutability của object storage bên dưới.
- **storageLocation: default** là tên minh họa; BackupStorageLocation phải tồn tại và được xác nhận sử dụng được.

**Tần suất 6 giờ trong ví dụ không đáp ứng RPO 5 phút cho dữ liệu checkout.** Để đáp ứng RPO dữ liệu, cần thêm chính sách database-native backup/PITR hoặc cơ chế nhất quán tương đương. Không dựa vào API-object backup để suy luận rằng DB đã được sao lưu.

### Kiểm tra trạng thái trước khi tin vào bản backup

~~~bash
# Chỉ đọc: xác minh Velero CRDs và dữ liệu vận hành nếu được phép
kubectl api-resources --api-group=velero.io
kubectl -n velero get schedules
kubectl -n velero get backups
kubectl -n velero get backupstoragelocations
kubectl -n shop get deployments,statefulsets,persistentvolumeclaims
~~~

Không phải cluster nào cũng có Velero; nếu CRD không tồn tại, đó là giới hạn của môi trường, **không phải kết luận cluster không có backup**. Có thể dùng giải pháp backup của provider, operator database hoặc cơ chế khác đã được lựa chọn.

Trong hệ thống production cần dashboard/alert cho **backup age, failed/partially failed backups, volume data coverage, restore failures, retention, khả năng truy cập backup storage và key**. Khi dùng Velero volume snapshot/file-system backup, kiểm tra chính xác loại backup data mà plugin đã thực hiện, các volume bị loại trừ và khả năng restore sang cluster hoặc region khác.

## 9. Kiểm kê tài sản và bằng chứng bằng lệnh Kubernetes chỉ đọc

Điều tra phạm vi dữ liệu đang tồn tại trước khi khẳng định đã bảo vệ toàn bộ workload.

~~~bash
# Xác minh context trước khi thu thập
kubectl config current-context
kubectl -n shop get deployments,statefulsets,daemonsets,cronjobs
kubectl -n shop get services,ingresses,networkpolicies
kubectl -n shop get persistentvolumeclaims
kubectl -n shop get serviceaccounts,roles,rolebindings
kubectl -n shop get configmaps
kubectl get storageclasses
kubectl get volumesnapshotclasses
~~~

Tùy cluster, API **VolumeSnapshotClass** chưa được cài hoặc không có quyền xem; cần ghi nhận lỗ hổng quan sát. Không tự xuất nội dung của **Secret** ra terminal hay file vì rủi ro lộ credentials. Để biết Secret nào được tham chiếu, có thể review manifests trong repository có quyền hoặc cấu hình secret manager mà không sao chép giá trị bí mật.

Đối với StatefulSet/volume:

~~~bash
kubectl -n shop get statefulsets -o wide
kubectl -n shop get pvc -o wide
kubectl -n shop describe pvc PVC_NAME
kubectl get persistentvolumes
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

**PVC_NAME** chỉ là placeholder. Từ **PV reclaimPolicy, StorageClass, CSI driver, node affinity và vùng của volume**, xác định nguy cơ khi mất namespace, node, zone hay cluster. Không suy luận **reclaimPolicy: Retain** có nghĩa dữ liệu đã được backup; nó chỉ mô tả hành vi đối với PV khi PVC bị xóa trong những điều kiện tương ứng.

### Mẫu inventory dữ liệu

| Cột cần ghi | Ví dụ checkout-api | Đặc điểm cần xác nhận |
| --- | --- | --- |
| **Business owner / platform owner** | Nhóm checkout / nhóm platform | Ai phê duyệt mục tiêu và chịu trách nhiệm phục hồi? |
| **Dataset/asset** | DB đơn hàng, PVC xuất hóa đơn, manifest checkout | Dữ liệu ở đâu và ai quản lý? |
| **Criticality** | Thiết yếu / Có thể phục hồi sau | Hệ quả khi bị mất hoặc sai |
| **Recovery scenario** | Corruption DB / mất cluster / xóa nhầm | Bảo vệ trước kịch bản nào? |
| **RTO / RPO** | 30 phút / 5 phút cho DB | Mục tiêu đã được owner xác nhận? |
| **Backup mechanism** | DB PITR / snapshot / GitOps | Có hỗ trợ consistency không? |
| **Last recoverable point** | Mốc đã xác minh | Có cảnh báo lag và khoảng hổng? |
| **Retention / location** | 30 ngày / region dự phòng | Có độc lập failure domain và quyền không? |
| **Encryption / key owner** | KMS của tổ chức | Key có thể dùng ở site DR không? |
| **Restore evidence** | Drill ID, mốc phục hồi, kết quả checksum | Đã chứng minh dùng được dữ liệu chưa? |

Một hệ thống có nhiều nguồn dữ liệu cần **inventory cho từng dataset**, tránh ghi “toàn cluster RPO 5 phút” khi một queue hay external object storage chỉ có phương án khôi phục đến ngày hôm trước.

## 10. Quy trình khôi phục: từ điều tra tới xác nhận ứng dụng

### Runbook cho sự cố mất cluster hoặc dữ liệu checkout

**Bước 1 — Tuyên bố sự cố và đóng băng giả thuyết**

- Ghi timestamp, triệu chứng khách hàng (5xx, latency, thanh toán thất bại), cluster/namespace và phạm vi ảnh hưởng.
- Phân biệt lỗi Pod/network với lỗi data corruption, xóa nhầm resource, hỏng PVC hoặc mất cloud region.
- Xác định **thời điểm bắt đầu mất khả năng phục vụ** cho RTO và **thời điểm dữ liệu sai/lost** cho RPO.
- Đảm bảo người chịu trách nhiệm kỹ thuật và nghiệp vụ cùng biết mức mất dữ liệu tiềm năng; kiểm soát thay đổi có thể làm ghi đè bằng chứng.

**Bước 2 — Chọn phương án theo failure domain**

- Lỗi Pod/node: ưu tiên **self-healing, reschedule, rollback hoặc capacity** nếu dữ liệu gốc vẫn nhất quán.
- Lỗi manifest/CRD: khôi phục từ Git/IaC/backup API resources sau khi xác minh phiên bản và dependency.
- Lỗi data corruption: xác định **điểm dữ liệu sạch trước thời điểm gây lỗi**, lựa chọn PITR/snapshot và chuẩn bị đối soát.
- Mất cluster/zone/region: tạo môi trường DR theo IaC, kiểm tra keys/network/quota, khôi phục tài sản theo thứ tự và chuyển traffic.
- Bị xâm nhập: kích hoạt incident security, bảo toàn bằng chứng, dùng **backup độc lập đáng tin**, luân chuyển quyền và keys theo quy trình trước khi mở traffic.

**Bước 3 — Chứng minh bản backup có thể dùng**

- Backup thuộc đúng dataset, có mốc nhất quán, phiên bản engine và manifest/CRD tương thích.
- Đường truyền và quyền tới backup storage vẫn hoạt động tại site DR.
- Encryption key, credentials, metadata và WAL/changelog cần thiết còn nguyên.
- Đã kiểm chứng tính toàn vẹn và có thể restore ít nhất một phần dữ liệu trong môi trường cách ly.
- Mốc sạch đạt RPO mục tiêu; nếu không, báo rõ **khoảng mất dữ liệu dự kiến** và xin quyết định nghiệp vụ theo quy trình.

**Bước 4 — Khôi phục theo dependency**

- Provision/kiểm tra IAM, DNS, mạng, cluster, CNI/CSI, node pool và quota.
- Cài CRDs/operators cần thiết trước CRs và workload phụ thuộc.
- Khôi phục Secrets/config và storage mapping theo quyền, bảo đảm không lộ khóa hoặc giá trị bí mật.
- Khôi phục database, replay WAL nếu cần, sau đó đối chiếu transaction/checkpoints.
- Triển khai Deployments/StatefulSets/Services, đợi readiness, kiểm tra EndpointSlice.
- Chuyển traffic qua LB/DNS/gateway theo phương án failover; theo dõi cả client reconnect và retry.

**Bước 5 — Nghiệm thu theo trải nghiệm người dùng**

- Thực hiện **synthetic transaction an toàn** từ bên ngoài, ví dụ checkout giả lập không tạo thanh toán thật.
- Kiểm tra HTTP/gRPC error rate, latency, số replica Ready và saturation.
- Xác nhận schema/database migrations, dữ liệu đơn hàng, event offsets và các thao tác không bị duplicate.
- Đo **RTO thực tế** và **RPO thực tế** theo điểm bắt đầu và điểm phục hồi đã thống nhất; ghi nếu không đạt.
- Giám sát sau failover, xác định hành động failback và cập nhật incident timeline.

### Runbook cần ghi những ai có quyền

| Công việc | Ví dụ owner | Quyền cần có |
| --- | --- | --- |
| Tuyên bố incident và quyết định mục tiêu | Incident commander / business owner | Xác nhận mức ảnh hưởng và chấp thuận rủi ro |
| Provision cluster và mạng DR | Platform / cloud team | Quyền IaC, cloud IAM, DNS/LB |
| Giải mã hoặc cấp lại secrets | Security / key owner | Quyền KMS/secret manager có kiểm soát |
| Restore database/PVC | DBA / data platform | Quyền backup storage, storage controller, engine |
| Deploy workload | App/SRE | Quyền GitOps/CD và Kubernetes RBAC |
| Kiểm tra giao dịch và đối soát | App owner / business operations | Quyền đọc dữ liệu mẫu đã kiểm soát |
| Failback và đóng incident | Incident commander + các owner | Phê duyệt và audit trail |

Với managed Kubernetes, nhà cung cấp có thể chịu trách nhiệm phục hồi **dịch vụ control plane** theo hợp đồng; đội khách hàng vẫn cần sở hữu quy trình phục hồi dữ liệu/ứng dụng và khả năng tạo lại cluster. Không mặc định có quyền truy cập snapshot etcd của provider.

## 11. Lab an toàn: đo RTO/RPO trên tài nguyên thử nghiệm

Lab thực hiện trong **namespace riêng** trên cluster được cấp phép, ưu tiên staging hoặc cluster lab. Không xóa backup production, không sửa namespace thật, không thử corruption trên database nghiệp vụ.

### Phần A — Tạo dataset thử và ghi mốc thời gian

Tạo namespace và hai ConfigMap đơn giản. Chúng đóng vai **metadata trạng thái ứng dụng** để kiểm thử đường backup/restore, **không phải dữ liệu transactional database**.

~~~bash
kubectl create namespace recovery-lab
kubectl -n recovery-lab create configmap demo-state \
  --from-literal=order-sequence=100 \
  --from-literal=release=v1
kubectl -n recovery-lab get configmap demo-state -o yaml
~~~

**Ghi lại** timestamp tạo dữ liệu T0 (theo timezone thống nhất), tên namespace, loại đối tượng và giá trị **order-sequence=100**. Nếu namespace đã tồn tại hoặc chứa tài nguyên không thuộc lab, không chạy lệnh tạo/xóa cho đến khi xác minh phạm vi sở hữu.

### Phần B — Tạo điểm backup nếu có công cụ phù hợp

Nếu cluster có **Velero** cấu hình được phép dùng cho lab, có thể tạo một **Backup** chỉ chứa ConfigMap trong namespace thử:

~~~yaml
apiVersion: velero.io/v1
kind: Backup
metadata:
  name: recovery-lab-objects
  namespace: velero
spec:
  includedNamespaces:
    - recovery-lab
  includedResources:
    - configmaps
  storageLocation: default
  ttl: 24h0m0s
  snapshotVolumes: false
~~~

Lưu thành **recovery-lab-backup.yml** trên máy lab, kiểm tra **BackupStorageLocation** và quyền trước khi áp dụng. Nếu công cụ backup không có, thay bằng giải pháp được tổ chức cho phép; **không cài thêm operator/CRDs vào cluster dùng chung chỉ để chạy lab**.

~~~bash
kubectl apply -f recovery-lab-backup.yml
kubectl -n velero get backup recovery-lab-objects -o yaml
~~~

Cần đợi đến khi backup thực sự **Completed** và xác nhận các mục được lưu; với CR Velero, chỉ thấy resource Backup tồn tại chưa đủ. Ghi **mốc nhất quán T1** từ metadata/log của công cụ, không tự coi lúc chạy kubectl apply là thời điểm dữ liệu đã được bảo vệ.

### Phần C — Tạo thay đổi mới sau backup để đo RPO

Khi backup đã hoàn tất, thay đổi **ConfigMap trong namespace lab**:

~~~bash
kubectl -n recovery-lab patch configmap demo-state \
  --type=merge -p '{"data":{"order-sequence":"105","release":"v2"}}'
kubectl -n recovery-lab get configmap demo-state -o yaml
~~~

Ghi T2 và giá trị mới. Bây giờ lập kịch bản giả định: **ngay sau T2, dữ liệu phát sinh lỗi và phải quay về bản ở T1**.

Với bài lab đơn giản, có thể tạo một **Restore** từ bản backup vào **namespace đích khác** để không ghi đè tài nguyên nguồn:

~~~yaml
apiVersion: velero.io/v1
kind: Restore
metadata:
  name: recovery-lab-check
  namespace: velero
spec:
  backupName: recovery-lab-objects
  includedNamespaces:
    - recovery-lab
  includedResources:
    - configmaps
  namespaceMapping:
    recovery-lab: recovery-restore-lab
~~~

Tạo namespace đích riêng trước khi restore (để kiểm soát phạm vi và quyền) và lưu file **recovery-lab-restore.yml**:

~~~bash
kubectl create namespace recovery-restore-lab
kubectl apply -f recovery-lab-restore.yml
kubectl -n velero get restore recovery-lab-check -o yaml
kubectl -n recovery-restore-lab get configmap demo-state -o yaml
~~~

**Kỳ vọng:** khi Velero restore thành công và có hỗ trợ namespace mapping, ConfigMap ở namespace đích mang giá trị cũ **order-sequence=100** từ bản backup. Nếu không khôi phục được, đọc Restore status, warning/errors, backup content, namespace mapping và quyền; không tự sửa tài nguyên production để “thử lại”.

**RPO thực đo trong lab:** T2 − T1 theo mốc nhất quán đã xác nhận, trong đó T2 là thời điểm mất dữ liệu giả định. **RTO thực đo:** thời điểm xác nhận khôi phục thành công ở namespace đích trừ thời điểm giả định sự cố bắt đầu. Vì không có ứng dụng thật, đây chỉ là phép đo **khôi phục ConfigMap**, không đại diện RTO checkout hay PVC/database.

### Phần D — Phân tích khoảng trống của lab

Trả lời bằng bằng chứng:

1. Nếu backup chạy **6 giờ/lần** nhưng RPO checkout là **5 phút**, cần cơ chế nào bảo vệ DB?
2. ConfigMap được restore có bảo đảm **PVC hoặc dữ liệu giao dịch** còn nguyên không? Vì sao?
3. Nếu backup nằm trong cùng account và người tấn công có quyền xóa, làm thế nào để bảo vệ bản sao?
4. Nếu cluster DR thiếu KMS key hoặc network route, điều gì xảy ra với RTO?
5. Vì sao phải restore vào namespace cách ly và kiểm tra transaction trước khi chuyển DNS?
6. Nếu bản backup ở T1 đã chứa dữ liệu hỏng mà sự cố chỉ được phát hiện tại T2, phải chọn điểm dữ liệu thế nào?

Khi hoàn tất, **chỉ xóa hai namespace lab nếu chính bài lab tạo ra, đã xác nhận không chứa dữ liệu khác cần giữ**. Backup/Restore thử nghiệm nên được làm sạch theo chính sách của công cụ backup và retention; không xóa hoặc sửa bất kỳ backup production nào.

~~~bash
kubectl delete namespace recovery-lab
kubectl delete namespace recovery-restore-lab
~~~

## 12. Case study: khôi phục Pod thành công nhưng mất đơn hàng

**Tình huống giả định:** checkout-api có bốn replica với topology spread qua hai zone. Database PostgreSQL chạy ngoài cluster dưới dạng managed service. Nhóm vận hành có backup Kubernetes resources hằng đêm và snapshot database mỗi giờ, nhưng chưa kiểm tra khôi phục.

Lúc **14:07**, một migration sai xóa một tập giao dịch vừa ghi. Kubernetes nhanh chóng tái tạo các Pod lỗi, tất cả Pod trở lại Ready lúc **14:11**. Tuy vậy, API vẫn không thể xử lý checkout do dữ liệu thiếu nhất quán. Nhóm chọn snapshot database gần nhất ở **14:00**, restore database và chuyển traffic lúc **14:42**.

**Phân tích:**

- Nếu bắt đầu tính sự cố từ **14:07**, thời gian tới chức năng được xác nhận hồi phục lúc **14:42** là **35 phút**. Với RTO 30 phút, **không đạt**.
- Snapshot gần nhất phục hồi về điểm **14:00**, tức **7 phút dữ liệu** có thể mất trước sự cố. Với RPO 5 phút, **không đạt**; cần đối soát transaction giữa 14:00–14:07 thay vì im lặng chấp nhận.
- Kubernetes API backup hằng đêm không giải quyết dữ liệu database.
- Pod Ready lúc 14:11 không phải mốc kết thúc RTO vì giao dịch chưa phục hồi.
- Nếu PostgreSQL có **PITR** đầy đủ và chọn điểm sạch sát trước migration, có thể giảm lượng dữ liệu mất so với snapshot một giờ; cần xác minh WAL chain, mốc corruption và tính hợp lệ dữ liệu.
- Nếu payment provider đã xử lý giao dịch trong khoảng mất dữ liệu, cần **reconciliation** giữa payment events và DB restore, đảm bảo không thu tiền hai lần hoặc phát đơn trùng.

### Những cải tiến cần đưa vào backlog

| Vấn đề | Biện pháp | Cách kiểm tra hiệu quả |
| --- | --- | --- |
| Snapshot DB mỗi giờ không đáp ứng RPO 5 phút | Bổ sung PITR/WAL archive và monitor lag | Restore tới mốc được chọn, đo chênh lệch dữ liệu |
| Phát hiện corruption muộn | Alert nghiệp vụ, migration guard và audit | Mô phỏng migration sai trong staging |
| Restore mất 35 phút | Pre-provision một phần DR, tự động hóa restore/validation | Diễn tập với dữ liệu gần kích thước production |
| Thiếu đối soát với payment provider | Idempotency keys, event ledger, recovery reconciliation | Kiểm tra đơn/transaction trước và sau restore |
| Backup cùng miền quyền với cluster | Immutable/offsite copy và phân tách key/access | Diễn tập restore khi không còn quyền vào cluster chính |
| Không có owner quyết định điểm khôi phục | Incident commander + data/business owner | Runbook ghi rõ quyền phê duyệt và mức mất dữ liệu |

Kịch bản trên cho thấy **restore có thể đúng kỹ thuật nhưng vẫn không đạt mục tiêu kinh doanh**. Một bài đánh giá RTO/RPO đầy đủ phải đo cả thời gian, điểm dữ liệu sạch và khả năng tiếp tục giao dịch đúng.

## 13. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Đồng nhất nhiều replica hoặc PV với backup | Xóa nhầm/corruption vẫn lan sang dữ liệu chính | Có bản khôi phục độc lập và thử restore |
| Ghi “RPO 5 phút” vì cron chạy 5 phút/lần | Job lỗi, lag hoặc consistency point cũ | Đo **last recoverable point** thực |
| Đo RTO đến khi Pod Running | Người dùng vẫn 503 hoặc dữ liệu chưa đúng | Đo tới synthetic transaction và nghiệm thu nghiệp vụ |
| Backup Kubernetes objects nhưng không backup DB/PVC | Restore được YAML nhưng mất dữ liệu | Kiểm kê dataset và chọn cơ chế riêng |
| Dùng snapshot volume làm bằng chứng app-consistent | Database có thể cần WAL hoặc checkpoint | Dùng backup engine-aware và kiểm thử tính nhất quán |
| Cho rằng replication thay thế backup | Corruption/xóa nhầm lan truyền | Có PITR và bản lưu độc lập, immutable |
| Lưu backup cùng zone/account với dữ liệu chính | Sự cố chung phá hủy cả hai | Chọn failure domain và quyền tách biệt |
| Không quản lý KMS khi backup mã hóa | Backup còn nhưng không giải mã được | Kiểm thử key access trong DR site |
| Retention quá ngắn | Không có điểm sạch khi phát hiện corruption muộn | Gắn retention với khả năng phát hiện và quy định |
| Dựa vào cam kết managed control plane để bảo vệ PVC | Không có backup dữ liệu ứng dụng | Xác định shared responsibility chính xác |
| Thử restore ghi đè lên dữ liệu production | Tăng phạm vi sự cố và mất bằng chứng | Restore vào môi trường/namespace cách ly |
| Quên CRD, webhook, DNS, registry hoặc cloud IAM | Restore dữ liệu xong nhưng ứng dụng không khởi động | Dependency inventory và thứ tự restore |
| Không kiểm tra data reconciliation khi payment đã thành công | Trùng giao dịch, mất đơn, sai số dư | Idempotency, ledger và đối soát sau restore |
| Không diễn tập bằng dung lượng dữ liệu gần thực tế | Dự toán RTO quá lạc quan | Đo throughput restore ở scale đại diện |
| Chỉ theo dõi backup job Completed | Bỏ sót backup trống/lỗi plugin và log WAL thiếu | Restore drill và integrity checks |

## 14. Checklist nghiệm thu mục tiêu RTO, RPO và phạm vi bảo vệ

Một kế hoạch recovery hoàn chỉnh cần trả lời được:

- **Mục tiêu:** RTO/RPO có owner phê duyệt cho từng hành trình và từng kịch bản; phân biệt RTO tối thiểu và phục hồi đầy đủ.
- **Inventory:** có danh sách Kubernetes resources, CRD/operator, PVC, DB, queue, object, Secret/KMS, DNS, registry, cloud IAM và sự phụ thuộc giữa chúng.
- **Data classification:** phân biệt dữ liệu quan trọng, có thể tái tạo và dữ liệu nhạy cảm; xác định retention và vùng lưu trữ được phép.
- **Backup:** có cơ chế phù hợp với consistency, tần suất, WAL/PITR hoặc snapshot, bản sao độc lập và policy immutability.
- **Bằng chứng:** quan sát backup age, last recoverable point, checksum/integrity, backup failures, missing volume coverage và khả năng giải mã.
- **RTO:** có runbook với owner, quyền, thứ tự restore, đồng hồ đo, khả năng provision site DR, chuyển traffic và nghiệm thu nghiệp vụ.
- **RPO:** có thể tính lượng dữ liệu mất thực tế, chọn điểm sạch và đối soát sự kiện/transaction của hệ thống ngoài cluster.
- **Bảo mật:** quyền backup/restore tách biệt phù hợp, key khả dụng trong DR, audit và secrets không bị lộ.
- **Diễn tập:** restore vào môi trường cách ly với dữ liệu đại diện, ghi thời gian, mốc dữ liệu, lỗi gặp phải và bài học cập nhật.
- **Vận hành:** dashboard/alerts theo RTO/RPO, on-call, escalation, failback/fencing và lịch review định kỳ hoặc sau thay đổi kiến trúc.

**Nguyên tắc cốt lõi:** Kubernetes có thể tái tạo **workload mong muốn**, nhưng tổ chức phải tự xác định **dữ liệu nào được bảo vệ, mất bao nhiêu dữ liệu là chấp nhận được và bao lâu dịch vụ phải phục hồi**. RTO/RPO chỉ trở thành cam kết vận hành có ý nghĩa khi được gắn với kịch bản sự cố, bản backup nhất quán, các phụ thuộc đầy đủ và kết quả restore drill đo được.
