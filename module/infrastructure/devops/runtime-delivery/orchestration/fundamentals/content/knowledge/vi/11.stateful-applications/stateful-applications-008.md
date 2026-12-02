# Phân định trách nhiệm của nền tảng với operator hoặc hệ thống quản trị dữ liệu

## Vì sao cần phân định trách nhiệm?

Ứng dụng có trạng thái như PostgreSQL, MySQL, Redis, Kafka hoặc hệ thống lưu trữ đối tượng cần nhiều cơ chế hơn việc tạo Pod và giữ container luôn chạy. Chúng cần lưu dữ liệu bền vững, phối hợp các bản sao, xử lý lỗi node, kiểm soát phiên bản, sao lưu và phục hồi nhất quán. Những nhiệm vụ này nằm ở nhiều lớp khác nhau.

Kubernetes cung cấp nền tảng để lập lịch Pod, cấp volume, kết nối mạng và duy trì các đối tượng theo trạng thái mong muốn. **Operator** hoặc hệ thống quản trị dữ liệu bổ sung hiểu biết chuyên biệt về một hệ thống dữ liệu, chẳng hạn cách tạo replica, bầu primary, đồng bộ dữ liệu, thực hiện backup và khôi phục. Nhóm quản trị dữ liệu và chủ sở hữu ứng dụng còn chịu trách nhiệm về schema, quyền truy cập dữ liệu, chính sách lưu giữ và tính đúng đắn nghiệp vụ.

Nếu ranh giới không rõ, nhóm nền tảng có thể bị kỳ vọng xử lý lỗi replication hoặc phục hồi database dù không quản lý logic dữ liệu; ngược lại, nhóm dữ liệu có thể cho rằng StatefulSet hoặc PVC đã tự bảo đảm dữ liệu an toàn. Cả hai cách hiểu đều tạo khoảng trống vận hành.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần phân biệt trách nhiệm của Kubernetes platform, Kubernetes Operator, hệ thống quản trị dữ liệu và đội ngũ sở hữu ứng dụng. Các nhóm phối hợp qua hợp đồng vận hành rõ ràng để workload có trạng thái được triển khai, giám sát và phục hồi đúng cách.

## Bốn lớp trách nhiệm cần nhận diện

Có thể chia trách nhiệm thành bốn lớp liên quan nhưng có mục tiêu khác nhau:

1. **Nền tảng Kubernetes:** cung cấp cluster, compute, mạng, lưu trữ, danh tính, phân quyền và cơ chế điều phối chung.
2. **Operator hoặc controller chuyên biệt:** chuyển khai báo cấp cao của một hệ thống dữ liệu thành các thao tác triển khai và quản lý theo hiểu biết của hệ thống đó.
3. **Hệ thống quản trị dữ liệu:** cung cấp khả năng quản lý dữ liệu như replication, backup, restore, point-in-time recovery, kiểm tra nhất quán hoặc quản lý vòng đời dữ liệu.
4. **Chủ sở hữu dữ liệu và ứng dụng:** xác định dữ liệu nào quan trọng, ai được truy cập, thay đổi schema ra sao, cần giữ dữ liệu bao lâu và mức mất dữ liệu/gián đoạn nào có thể chấp nhận.

Các lớp này có thể nằm trong cùng một tổ chức hoặc được cung cấp bởi các đội, sản phẩm và nhà cung cấp khác nhau. Một sản phẩm operator có thể tích hợp backup, monitoring và failover; điều đó không làm mất nhu cầu xác định ai đặt chính sách, ai xác minh kết quả và ai chịu trách nhiệm khi phục hồi thất bại.

| Lớp | Câu hỏi chính | Ví dụ đầu việc |
| --- | --- | --- |
| Kubernetes platform | Workload có hạ tầng an toàn và đủ năng lực để chạy không? | Cluster, node, CNI, CSI, StorageClass, RBAC, quota, nâng cấp cluster |
| Operator chuyên biệt | Một cụm database cần được tạo và duy trì theo quy tắc nào? | Tạo replica, cấu hình database, failover, nâng cấp theo phiên bản được hỗ trợ |
| Hệ thống quản trị dữ liệu | Dữ liệu được bảo vệ, phục hồi và quản lý vòng đời thế nào? | Backup, restore, PITR, kiểm tra backup, retention, catalog |
| Chủ sở hữu dữ liệu/ứng dụng | Dữ liệu có ý nghĩa gì và mức dịch vụ nào cần đạt? | Schema, migration, phân quyền nghiệp vụ, RPO/RTO, kiểm thử ứng dụng |

## Nền tảng Kubernetes chịu trách nhiệm gì?

Nhóm nền tảng cung cấp môi trường mà các hệ thống dữ liệu có thể sử dụng. Trách nhiệm thường bao gồm:

### Cluster và năng lực tính toán

- Cung cấp và vận hành control plane, worker node, runtime và phiên bản Kubernetes được hỗ trợ.
- Quản lý capacity của CPU, bộ nhớ, node pool, vùng sẵn sàng và cơ chế mở rộng node.
- Cấu hình scheduling, topology, taints, tolerations và chính sách đặt workload trên node phù hợp.
- Quản lý vòng đời node, vá lỗi hệ điều hành, nâng cấp Kubernetes và quy trình bảo trì.
- Công bố giới hạn tài nguyên, quota và cách yêu cầu năng lực bổ sung.

Nền tảng có thể bảo đảm Pod được lập lịch khi đủ điều kiện và cluster còn tài nguyên. Nền tảng không thể tự quyết định một replica database có đủ dữ liệu mới nhất để trở thành primary hay một giao dịch đã được commit có thể khôi phục hay không.

### Mạng và kết nối

- Cung cấp CNI, địa chỉ Pod, định tuyến giữa node và khả năng thực thi NetworkPolicy.
- Cung cấp DNS nội bộ, Service và cơ chế công bố điểm truy cập theo kiến trúc cluster.
- Quản lý ingress, load balancer, firewall hoặc tích hợp mạng theo phạm vi nền tảng.
- Thiết lập giới hạn, chính sách và quan sát lưu lượng mạng dùng chung.

Nền tảng giúp các Pod có thể giao tiếp theo chính sách. Operator hoặc hệ thống dữ liệu cần biết cổng, giao thức và luồng nào phải được cho phép giữa primary, replica, client, backup agent và monitoring. Việc một Service tồn tại không đồng nghĩa database đã sẵn sàng nhận truy vấn.

### Lưu trữ và khả năng gắn volume

- Vận hành CSI driver và tích hợp storage backend.
- Cung cấp StorageClass với thông tin về dung lượng, hiệu năng, topology, access mode, khả năng mở rộng và reclaim policy.
- Quản lý quota lưu trữ, năng lực backend và cảnh báo dung lượng.
- Bảo đảm quy trình attach, detach, mount và mở rộng volume hoạt động trong phạm vi dịch vụ đã công bố.
- Công bố tính năng snapshot hoặc backup hạ tầng nếu nền tảng có cung cấp.

PV và PVC kết nối workload với volume. Chúng không hiểu cấu trúc trang dữ liệu của database, không tự đồng bộ WAL/binlog, không xác nhận transaction đã được ghi bền vững ở các replica và không tự tạo bản backup nhất quán về mặt ứng dụng. Snapshot ở tầng volume có thể cần phối hợp với database để bảo đảm tính nhất quán.

### Danh tính, bảo mật và phân quyền

- Quản lý xác thực và phân quyền truy cập Kubernetes API.
- Cung cấp namespace, RBAC, ServiceAccount, quota và chính sách admission.
- Quản lý bảo mật node, runtime, image policy và các biện pháp bảo vệ cluster.
- Cung cấp cơ chế lưu trữ Secret hoặc tích hợp secret manager theo chuẩn của tổ chức.
- Đặt chính sách mạng, mã hóa và ranh giới tenant ở cấp nền tảng.

Nhóm dữ liệu vẫn phải định nghĩa user database, quyền trên schema/bảng, credential rotation ở tầng database và cách ứng dụng xác thực. RBAC cho phép một ServiceAccount đọc Secret hoặc tạo Pod không đồng nghĩa tài khoản database có quyền truy vấn dữ liệu phù hợp.

### Quan sát và hỗ trợ vận hành nền tảng

Nền tảng giám sát sức khỏe control plane, node, runtime, CNI, CSI và các dịch vụ dùng chung. Nhóm nền tảng cung cấp log, metric, event, cảnh báo và quy trình tiếp nhận sự cố của cluster. Operator hoặc hệ thống dữ liệu cần xuất metric và log chuyên biệt để nhóm dữ liệu theo dõi replication lag, số lần failover, trạng thái backup, dung lượng database và lỗi truy vấn.

## Operator chịu trách nhiệm gì?

Trong Kubernetes, **Operator** là một mẫu thiết kế phần mềm kết hợp Custom Resource Definition (CRD) với controller để tự động hóa việc quản lý một ứng dụng hoặc hệ thống chuyên biệt. Operator không chỉ là một người trực ca. Người vận hành con người có thể sử dụng operator để triển khai và quản lý hệ thống; còn Kubernetes Operator là chương trình chạy trong cluster, đọc khai báo và thực hiện reconciliation.

Ví dụ, thay vì yêu cầu nhóm ứng dụng tự tạo từng Pod, PVC và cấu hình database, operator có thể cung cấp một tài nguyên cấp cao như DatabaseCluster. Người dùng khai báo số replica, phiên bản, dung lượng và chính sách backup; controller chuyên biệt chuyển yêu cầu đó thành các tài nguyên Kubernetes và thao tác database phù hợp.

~~~mermaid
flowchart TD
    User[Nhóm dữ liệu / GitOps] --> CR[Custom Resource: DatabaseCluster]
    CR --> API[Kubernetes API server]
    API --> OP[Database Operator]
    OP --> Reconcile[Reconciliation loop]
    Reconcile --> STS[StatefulSet / Pod]
    Reconcile --> PVC[PVC / Service / Config]
    Reconcile --> DB[Thao tác chuyên biệt với database]
    STS --> Pod[Database Pods]
    PVC --> Storage[(Storage backend)]
    DB --> Pod
    OP --> Status[CR status / Conditions]
    Status --> API
~~~

Tên CRD, trường cấu hình và hành vi của operator phụ thuộc sản phẩm cụ thể. Một operator có thể quản lý PostgreSQL, một operator khác quản lý Kafka; không nên giả định mọi operator có cùng khả năng hoặc cùng cách nâng cấp.

### Các nhiệm vụ thường thuộc operator chuyên biệt

Tùy sản phẩm, operator có thể:

- Tạo và duy trì các thành phần database theo topology được khai báo.
- Quản lý StatefulSet, Pod, Service, PVC, ConfigMap, Secret hoặc các tài nguyên liên quan.
- Khởi tạo database, cấu hình replica và theo dõi trạng thái thành viên.
- Điều phối failover hoặc switchover theo cơ chế mà database hỗ trợ.
- Quản lý một số thay đổi cấu hình, nâng cấp phiên bản hoặc rolling restart.
- Tích hợp backup, restore, snapshot hoặc point-in-time recovery nếu operator có tính năng đó.
- Xuất condition, event và metric để mô tả trạng thái cụm dữ liệu.

Operator có hiểu biết chuyên biệt về hệ thống dữ liệu nên có thể thực hiện những bước mà controller Kubernetes tổng quát không biết. Ví dụ, ReplicaSet biết cần có đủ Pod, nhưng không biết replica database nào đang đồng bộ, replica nào được phép promotion hay cách phục hồi replication sau khi primary mất.

### Operator không tự chịu mọi trách nhiệm dữ liệu

Cần xác minh phạm vi hỗ trợ của operator trước khi giao trách nhiệm:

- Có quản lý replication và failover hay chỉ tạo Pod?
- Có hỗ trợ backup và restore hay chỉ tạo volume snapshot?
- Backup có nhất quán ứng dụng và hỗ trợ PITR không?
- Có kiểm tra backup và tự động phục hồi khi lỗi không?
- Có hỗ trợ nâng cấp từ phiên bản hiện tại sang phiên bản đích và rollback không?
- Có cảnh báo khi replication lag, hết dung lượng hoặc backup thất bại không?
- Những thao tác nào cần DBA phê duyệt hoặc chạy thủ công?

Một operator có thể tự động hóa failover nhưng không bảo đảm ứng dụng không mất dữ liệu trong mọi tình huống. Kết quả còn phụ thuộc chế độ replication, quorum, thời điểm xác nhận giao dịch và chính sách failover. Operator cũng có thể chỉ điều phối backup job; việc đặt retention, lưu bản sao ở vùng độc lập và thử restore có thể thuộc hệ thống backup hoặc đội dữ liệu.

## Hệ thống quản trị dữ liệu chịu trách nhiệm gì?

Hệ thống quản trị dữ liệu là tập hợp database engine, công cụ, dịch vụ và quy trình để duy trì dữ liệu đúng, sẵn sàng và có thể phục hồi. Phạm vi có thể gồm database native tools, backup manager, catalog, replication manager, data governance hoặc dịch vụ database được quản lý.

Các trách nhiệm thường bao gồm:

### Tính đúng đắn và nhất quán dữ liệu

- Chọn mô hình dữ liệu, transaction và mức nhất quán phù hợp.
- Cấu hình replication đồng bộ hoặc bất đồng bộ theo mục tiêu độ trễ và mất dữ liệu chấp nhận được.
- Theo dõi replication lag, lỗi apply log và trạng thái đồng bộ.
- Kiểm soát failover để tránh split-brain hoặc hai primary cùng nhận ghi.
- Xác minh tính toàn vẹn dữ liệu sau sự cố hoặc phục hồi.

Kubernetes không hiểu transaction của database. Việc một Pod ở trạng thái Running hoặc Ready chỉ phản ánh điều kiện được cấu hình cho Pod, không tự chứng minh mọi replica đã đồng bộ hay dữ liệu không bị hỏng.

### Backup, restore và phục hồi thảm họa

- Định nghĩa lịch backup, loại backup, retention và vị trí lưu bản sao.
- Bảo vệ bản backup khỏi xóa nhầm, mã hóa và truy cập trái phép.
- Hỗ trợ phục hồi toàn bộ, phục hồi một phần hoặc point-in-time recovery nếu hệ thống dữ liệu hỗ trợ.
- Xác định RPO (mức mất dữ liệu tối đa chấp nhận) và RTO (thời gian khôi phục mục tiêu).
- Thử phục hồi định kỳ và xác minh dữ liệu sau restore.

Snapshot volume, backup vật lý của database và backup logic có đặc tính khác nhau. Một snapshot crash-consistent có thể không tương đương backup nhất quán ứng dụng. Cần dùng phương thức backup được database và nhà cung cấp hỗ trợ, đồng thời kiểm thử quy trình restore trên môi trường riêng.

### Schema, truy cập và vòng đời dữ liệu

- Quản lý schema, migration, index, constraint và tương thích giữa các phiên bản ứng dụng.
- Quản lý user, role, quyền đọc/ghi và audit ở tầng database.
- Thiết lập retention, archive, xóa dữ liệu và yêu cầu tuân thủ.
- Tối ưu truy vấn, index, connection pool và cấu hình database.
- Đánh giá hiệu năng, dung lượng tăng trưởng và kế hoạch phân vùng hoặc mở rộng.

Những công việc này thường thuộc DBA, data platform team hoặc chủ sở hữu ứng dụng. Operator có thể thực hiện một số bước tự động nhưng không tự biết ý nghĩa nghiệp vụ của bảng, thời hạn lưu trữ hay tác động của một schema migration.

## Ma trận phân công trách nhiệm

Một ma trận dưới đây minh họa cách chia vai trò. Tổ chức cần điều chỉnh theo mô hình đội ngũ và cam kết dịch vụ thực tế.

| Hoạt động | Nền tảng Kubernetes | Operator / controller dữ liệu | Hệ thống quản trị dữ liệu / DBA | Chủ sở hữu ứng dụng |
| --- | --- | --- | --- | --- |
| Cung cấp cluster và node | Chịu trách nhiệm chính | Sử dụng | Tham vấn | Thông báo nhu cầu |
| CNI, DNS, Service và NetworkPolicy | Cung cấp cơ chế và chính sách chung | Khai báo luồng cần thiết | Tham vấn | Xác nhận luồng ứng dụng |
| CSI, StorageClass và năng lực backend | Chịu trách nhiệm hạ tầng | Yêu cầu volume phù hợp | Xác định đặc tính dữ liệu | Cung cấp dung lượng dự kiến |
| Tạo database Pod và topology | Cung cấp tài nguyên cluster | Điều phối theo CRD | Xác nhận topology dữ liệu | Khai báo nhu cầu |
| Replication và failover | Cung cấp điều kiện hạ tầng | Tự động hóa nếu được hỗ trợ | Định nghĩa chính sách, giám sát và xác nhận | Kiểm tra hành vi ứng dụng |
| Backup và restore | Cung cấp storage, quyền và hạ tầng theo thỏa thuận | Tích hợp hoặc điều phối nếu hỗ trợ | Định nghĩa, vận hành và xác minh | Xác nhận dữ liệu nghiệp vụ |
| Schema và migration | Không quản lý nội dung schema | Có thể hỗ trợ hook nếu sản phẩm hỗ trợ | Thiết kế và kiểm soát migration | Phối hợp phát hành ứng dụng |
| Quyền database | Cung cấp danh tính/Secret platform | Có thể tạo user nếu được cấu hình | Quản trị user, role và quyền dữ liệu | Yêu cầu quyền theo nghiệp vụ |
| Giám sát cluster và CSI | Chịu trách nhiệm chính | Xuất metric/event chuyên biệt | Theo dõi sức khỏe dữ liệu | Theo dõi SLI ứng dụng |
| RPO/RTO và mức dịch vụ | Công bố khả năng nền tảng | Công bố khả năng operator | Đề xuất và vận hành mục tiêu dữ liệu | Xác nhận mục tiêu nghiệp vụ |

Ma trận không thay thế hợp đồng dịch vụ. Một số tổ chức giao nhóm data platform vận hành database end-to-end; nơi khác để nhóm ứng dụng tự quản lý database. Điều quan trọng là phải có một chủ thể chịu trách nhiệm cuối cùng cho từng hoạt động, đặc biệt backup, restore, failover và xử lý dữ liệu sai lệch.

## Ví dụ: triển khai một cụm PostgreSQL trên Kubernetes

Giả sử ứng dụng thương mại cần PostgreSQL gồm một primary và hai replica đọc. Nhóm nền tảng cung cấp cluster có node ở nhiều zone, CSI driver, StorageClass phù hợp, network policy và namespace riêng. Nhóm dữ liệu chọn operator PostgreSQL có hỗ trợ topology và phiên bản database cần dùng.

Nhóm dữ liệu khai báo một tài nguyên tùy chỉnh ở mức khái niệm:

~~~yaml
# Ví dụ minh họa cấu trúc mong muốn.
# DatabaseCluster không phải kind Kubernetes có sẵn;
# schema thực tế phụ thuộc operator được cài đặt.
apiVersion: database.example.com/v1
kind: DatabaseCluster
metadata:
  name: commerce-db
  namespace: commerce
spec:
  instances: 3
  databaseVersion: "16"
  storage:
    storageClass: fast-ssd
    size: 200Gi
  replication:
    mode: streaming
  backup:
    schedule: "0 2 * * *"
    retention: 14d
~~~

Trong mô hình này:

1. Nhóm nền tảng bảo đảm namespace, quyền tạo custom resource, StorageClass, quota, node capacity và kết nối mạng cần thiết.
2. Operator nhận DatabaseCluster và tạo các tài nguyên Kubernetes cùng cấu hình database theo schema của nó.
3. Operator tạo hoặc quản lý các Pod, Service và PVC; CSI driver cùng backend cung cấp volume.
4. Database engine thực hiện replication và xử lý transaction.
5. Hệ thống backup thực hiện backup theo chính sách đã cấu hình, lưu bản sao ở vị trí phù hợp và báo cáo kết quả.
6. DBA hoặc data platform team theo dõi replication, backup, dung lượng, hiệu năng và kiểm thử restore.
7. Chủ sở hữu ứng dụng kiểm tra kết nối, tính đúng đắn giao dịch và hành vi khi failover.

Không nên đọc manifest minh họa như một API có thể áp dụng trực tiếp. Trường spec và hành vi phụ thuộc operator cụ thể. Một số operator dùng trường instances, một số dùng replicas, và cơ chế backup có thể nằm trong CRD riêng hoặc hệ thống bên ngoài.

## Các tình huống vận hành cho thấy ranh giới trách nhiệm

### Node gặp sự cố

Nền tảng phát hiện node không còn khỏe, xử lý node và bảo đảm cluster còn capacity để chạy workload khác. Kubernetes có thể tạo lại Pod theo controller. Operator quan sát thay đổi và thực hiện hành động phù hợp với topology database. Hệ thống dữ liệu xác định replica nào đủ điều kiện promotion, xử lý replication và xác minh dữ liệu sau failover. Ứng dụng kiểm tra kết nối và retry giao dịch an toàn.

Việc Pod được tạo lại không đồng nghĩa database đã khôi phục vai trò primary hoặc đã đồng bộ dữ liệu. Cần quan sát trạng thái database và xác minh từ phía ứng dụng.

### PVC không mount được

Nền tảng và nhóm lưu trữ kiểm tra CSI, backend, topology, quyền truy cập và trạng thái attach/mount. Operator có thể báo trạng thái database đang chờ volume, nhưng không thể sửa lỗi storage backend nếu không có quyền và cơ chế tích hợp phù hợp. DBA xác định volume nào chứa dữ liệu quan trọng và đánh giá phương án phục hồi nếu volume hỏng.

Không nên xóa PVC để “thử lại” khi chưa xác định reclaim policy và trạng thái dữ liệu. Một thao tác xóa có thể làm backend volume bị xóa theo chính sách Delete.

### Replication lag tăng cao

Nhóm nền tảng kiểm tra CPU, memory, network latency, disk throughput và throttling của node hoặc volume. Operator cung cấp trạng thái replica và có thể điều phối hành động được hỗ trợ. DBA kiểm tra WAL/binlog, cấu hình replication, truy vấn dài, lock và năng lực database. Chủ sở hữu ứng dụng đánh giá tác động đến truy vấn đọc replica và có thể chuyển một số luồng đọc sang primary hoặc giảm tải.

Không nên mặc định tăng CPU hoặc tạo thêm Pod sẽ giải quyết replication lag. Nguyên nhân có thể nằm ở I/O, mạng, transaction dài hoặc giới hạn của database.

### Backup thành công nhưng restore thất bại

Nền tảng kiểm tra quyền truy cập, dung lượng, tính sẵn sàng của storage và đường truyền đến kho backup. Operator hoặc backup controller cung cấp log và trạng thái job. Đội dữ liệu kiểm tra tính hợp lệ, catalog, WAL/binlog, encryption key, thứ tự phục hồi và tương thích phiên bản. Chủ sở hữu ứng dụng xác minh dữ liệu nghiệp vụ sau khi phục hồi.

Một job báo Completed không đủ chứng minh hệ thống có thể khôi phục đúng RPO/RTO. Chỉ một lần restore được kiểm thử và xác minh mới cung cấp bằng chứng thực tế về khả năng phục hồi.

## Hợp đồng vận hành giữa các nhóm

Để tránh khoảng trống khi có sự cố, nền tảng và nhóm dữ liệu nên thống nhất các thông tin trước khi đưa workload vào production:

- **Năng lực:** CPU, memory, IOPS, throughput, dung lượng, topology và mức tăng trưởng dự kiến.
- **Lưu trữ:** StorageClass, access mode, reclaim policy, mã hóa, snapshot, backup location và giới hạn mở rộng.
- **Mạng:** DNS, cổng, giao thức, luồng giữa các replica, client, backup và monitoring; chính sách NetworkPolicy tương ứng.
- **Bảo mật:** ServiceAccount, RBAC, Secret management, credential rotation, database roles và audit.
- **Tính sẵn sàng:** số replica, quorum, cơ chế failover, maintenance window và hành vi khi mất zone.
- **Bảo vệ dữ liệu:** RPO, RTO, lịch backup, retention, vị trí bản sao độc lập và lịch restore drill.
- **Quan sát:** metric cluster, metric database, replication lag, backup status, dung lượng và cảnh báo.
- **Sở hữu và phản ứng:** người nhận cảnh báo, người có quyền phê duyệt failover/restore, đầu mối sự cố và quy trình escalation.

Các mục tiêu RPO/RTO phải được chuyển thành thiết kế có thể kiểm chứng. Ví dụ, RPO 5 phút cần phương thức backup và replication có thể đáp ứng giới hạn mất dữ liệu đó trong các tình huống đã xác định; RTO 30 phút cần đo thời gian phát hiện, quyết định, phục hồi và xác minh ứng dụng. Không thể suy ra các mục tiêu này chỉ từ số lượng replica hoặc việc chạy trên Kubernetes.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| StatefulSet bảo đảm database có replication | StatefulSet quản lý định danh, thứ tự và PVC theo Pod; replication database cần engine hoặc operator chuyên biệt |
| PVC đã Bound nghĩa là dữ liệu được backup | Bound chỉ cho biết claim đã được ghép với volume; backup và restore là quy trình riêng |
| Pod Running nghĩa là database khỏe | Cần health check ở tầng database, trạng thái replication và khả năng xử lý truy vấn |
| Operator luôn có backup đầy đủ | Khả năng backup/restore khác nhau theo operator và cấu hình; cần kiểm thử tính năng thực tế |
| Kubernetes tự động failover primary database an toàn | Kubernetes khôi phục Pod theo controller; promotion và nhất quán dữ liệu cần logic database-aware |
| Snapshot volume luôn là backup nhất quán | Snapshot có thể chỉ crash-consistent; database có thể cần phối hợp freeze/checkpoint hoặc backup native |
| Nhóm nền tảng sở hữu toàn bộ dữ liệu | Nền tảng sở hữu hạ tầng; quyền và tính đúng đắn dữ liệu cần nhóm dữ liệu/ứng dụng quản lý |

## Checklist trước khi đưa workload có trạng thái vào production

1. Xác định nhóm sở hữu database, nhóm sở hữu hạ tầng và người chịu trách nhiệm cuối cùng cho từng hoạt động.
2. Xác nhận operator hỗ trợ đúng database version, topology, storage và quy trình nâng cấp cần dùng.
3. Kiểm tra StorageClass, access mode, reclaim policy, topology và giới hạn dung lượng.
4. Xác nhận luồng mạng giữa client, replica, primary, backup và monitoring.
5. Thiết lập RBAC, ServiceAccount, Secret management và quyền database tối thiểu.
6. Định nghĩa replication, quorum, failover và cách xử lý split-brain.
7. Đặt RPO/RTO, lịch backup, retention và vị trí bản sao độc lập.
8. Thực hiện restore drill và xác minh dữ liệu bằng kiểm tra kỹ thuật lẫn nghiệp vụ.
9. Tích hợp metric, log, event và cảnh báo từ cả cluster, operator và database.
10. Diễn tập các tình huống node hỏng, mất volume, replication lag, backup lỗi và phục hồi thảm họa.

Kubernetes platform cung cấp môi trường và cơ chế điều phối chung. Operator chuyển yêu cầu cấp cao thành thao tác chuyên biệt cho hệ thống dữ liệu. Hệ thống quản trị dữ liệu và chủ sở hữu ứng dụng bảo đảm replication, backup, restore, schema và quyền dữ liệu đáp ứng mục tiêu nghiệp vụ. Phân định rõ những trách nhiệm này giúp workload có trạng thái được vận hành an toàn và giúp sự cố được chuyển đúng nhóm có khả năng xử lý.
