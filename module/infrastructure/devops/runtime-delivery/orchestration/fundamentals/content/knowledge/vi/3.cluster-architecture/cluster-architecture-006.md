# Phân biệt trạng thái cụm với dữ liệu nghiệp vụ của ứng dụng

Trong một nền tảng điều phối container, cluster và ứng dụng cùng tồn tại nhưng quản lý hai loại thông tin khác nhau. **Trạng thái cụm (cluster state)** mô tả tài nguyên hạ tầng, cấu hình triển khai và tình trạng vận hành mà nền tảng cần duy trì. **Dữ liệu nghiệp vụ của ứng dụng (application business data)** là thông tin ứng dụng tạo ra hoặc xử lý để phục vụ người dùng, chẳng hạn đơn hàng, hồ sơ, giao dịch, nội dung và lịch sử hoạt động.

Phân biệt hai loại thông tin này là nền tảng để thiết kế lưu trữ, mở rộng, khôi phục và bảo vệ dữ liệu. Kubernetes có thể tạo lại Pod, điều chỉnh số replica hoặc đưa workload sang node khác để khôi phục trạng thái chạy. Những hành động đó không tự động khôi phục một đơn hàng đã bị xóa, sửa một bản ghi sai hoặc bảo đảm dữ liệu giao dịch đã được ghi bền vững. Điều phối workload và bảo vệ dữ liệu ứng dụng là hai trách nhiệm có liên quan nhưng có cơ chế riêng.

## 1. Hai lớp trạng thái trong một hệ thống điều phối

Hãy xét một dịch vụ bán hàng chạy trên Kubernetes. Cluster có thể quản lý Deployment của API, Service để định tuyến request, ConfigMap chứa cấu hình không bí mật, Secret chứa thông tin xác thực, số replica và các yêu cầu lưu trữ. Ứng dụng API lại xử lý dữ liệu khách hàng, giỏ hàng, đơn hàng và thanh toán trong cơ sở dữ liệu.

Khi một Pod API bị lỗi, controller có thể tạo Pod thay thế. Đây là hành động khôi phục trạng thái workload. Pod mới tiếp tục phục vụ được nếu nó kết nối tới cơ sở dữ liệu đang giữ dữ liệu nghiệp vụ. Nếu ứng dụng chỉ ghi đơn hàng vào filesystem tạm của Pod cũ, việc tạo Pod mới không thể tự khôi phục những đơn hàng đó.

| Khía cạnh | Trạng thái cụm | Dữ liệu nghiệp vụ ứng dụng |
| --- | --- | --- |
| Mục đích | Mô tả và duy trì cách cluster được cấu hình, phân bổ và vận hành | Lưu thông tin mà ứng dụng cần để thực hiện nghiệp vụ |
| Ví dụ | Deployment, Pod, Service, Node, ConfigMap, Secret, PVC | Đơn hàng, người dùng, số dư, hồ sơ, tệp tải lên |
| Thành phần quản lý chính | API server, etcd, scheduler, controller, kubelet và các thành phần bổ trợ | Ứng dụng, database, message broker, object storage hoặc dịch vụ dữ liệu |
| Vòng đời | Thay đổi khi triển khai, scale, scheduling, rollout hoặc node gặp lỗi | Thay đổi khi người dùng hoặc tiến trình nghiệp vụ tạo, cập nhật, xóa dữ liệu |
| Khôi phục | Khôi phục cấu hình/tài nguyên cluster và đưa workload về trạng thái mong muốn | Phục hồi bản sao lưu, log giao dịch hoặc bản sao dữ liệu theo chính sách của hệ thống dữ liệu |
| Rủi ro điển hình | Tài nguyên không được tạo, Pod không sẵn sàng, cấu hình sai, node mất kết nối | Mất dữ liệu, ghi trùng, sai lệch dữ liệu, hỏng dữ liệu hoặc không nhất quán |

Hai lớp có tương tác với nhau. Ví dụ, trạng thái cụm quyết định database Pod chạy ở đâu và volume nào được gắn vào. Tuy vậy, việc cluster biết một Pod database đang `Running` không chứng minh database đã khởi tạo đúng, có thể nhận ghi hoặc chứa đủ dữ liệu cần thiết.

## 2. Cluster state được lưu và quan sát như thế nào?

### 2.1. Tài nguyên khai báo và trạng thái quan sát được

Kubernetes cung cấp API theo mô hình khai báo. Người vận hành tạo hoặc cập nhật đối tượng API để mô tả trạng thái mong muốn (desired state). Ví dụ, một Deployment khai báo image cần chạy, số replica, nhãn chọn Pod và cấu hình Pod template.

Đối tượng thường có hai phần quan trọng:

- `spec` mô tả trạng thái hoặc cấu hình mà người dùng yêu cầu.
- `status` phản ánh trạng thái mà các thành phần trong cluster quan sát và cập nhật.

Ví dụ, `spec.replicas: 3` thể hiện mong muốn có ba Pod replica. Các trường trạng thái có thể cho biết bao nhiêu replica đã được tạo, cập nhật hoặc sẵn sàng. Khi một Pod bị xóa, controller quan sát chênh lệch và tạo Pod khác để tiến gần đến trạng thái mong muốn.

Trạng thái quan sát được có thể chậm hơn thay đổi thực tế vì controller, kubelet và các thành phần khác cần thời gian để phát hiện và cập nhật. Do đó, một đối tượng có thể đang ở trạng thái chuyển tiếp. Trạng thái `Running` của Pod cũng chỉ mô tả trạng thái vòng đời ở mức Pod; cần xem readiness, điều kiện của container và khả năng phục vụ thực tế để đánh giá ứng dụng.

### 2.2. Vai trò của API server và etcd

API server là điểm truy cập chính cho Kubernetes API. Nó xác thực và xử lý yêu cầu, áp dụng kiểm tra quyền, kiểm tra dữ liệu theo schema và cung cấp giao diện để các thành phần đọc hoặc thay đổi tài nguyên.

etcd là kho key-value phân tán mà Kubernetes sử dụng để lưu dữ liệu trạng thái của cluster, bao gồm các đối tượng API và cấu hình tương ứng. Đây là dữ liệu điều khiển của Kubernetes. etcd không phải cơ sở dữ liệu nghiệp vụ mặc định cho ứng dụng. Không nên lưu đơn hàng, hồ sơ khách hàng hoặc dữ liệu giao dịch của ứng dụng bằng cách tạo các đối tượng Kubernetes tùy tiện.

Các thành phần control plane phối hợp quanh API:

- **Scheduler** theo dõi Pod chưa được gán node và chọn node phù hợp dựa trên tài nguyên, ràng buộc và chính sách lập lịch.
- **Controller** quan sát tài nguyên và điều chỉnh trạng thái để giảm chênh lệch giữa mong muốn với thực tế.
- **API server** tiếp nhận và phân phối thay đổi trạng thái qua Kubernetes API.
- **etcd** lưu dữ liệu trạng thái của các đối tượng cluster mà API server quản lý.

Sơ đồ khái quát luồng điều khiển:

```mermaid
flowchart TB
    U[Người vận hành hoặc CI/CD] -->|Khai báo tài nguyên| API[API server]
    API <--> ETCD[(etcd: trạng thái cluster)]
    API --> SCH[Scheduler]
    API <--> CTRL[Controllers]
    SCH -->|Gán Pod vào node| API
    CTRL -->|Điều chỉnh tài nguyên| API
    API <--> K[Kubelet trên worker node]
    K <--> CR[Container runtime]
    CR --> P[Container và workload]
    P -->|Đọc/ghi dữ liệu nghiệp vụ| DB[(Database hoặc data service)]
```

Sơ đồ thể hiện quan hệ logic ở mức khái quát. Trong hệ thống thật, các thành phần giao tiếp qua API và nhiều vòng quan sát, cập nhật diễn ra đồng thời. Đường dữ liệu nghiệp vụ từ workload tới database là một luồng riêng với luồng điều khiển cluster.

### 2.3. Những gì thuộc cluster state?

Cluster state thường gồm các nhóm thông tin sau:

| Nhóm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Hạ tầng và node | Node, nhãn node, taint, điều kiện node | Mô tả tài nguyên và tình trạng các máy tham gia cluster |
| Workload | Pod, Deployment, ReplicaSet, StatefulSet, Job | Mô tả ứng dụng cần chạy và vòng đời workload |
| Mạng và discovery | Service, EndpointSlice, NetworkPolicy, Ingress hoặc Gateway API resource | Mô tả cách workload được tìm thấy và cách lưu lượng được kiểm soát |
| Cấu hình và danh tính | ConfigMap, Secret, ServiceAccount, Role, RoleBinding | Cung cấp cấu hình và quyền truy cập cho workload hoặc người dùng |
| Lưu trữ | PersistentVolume, PersistentVolumeClaim, StorageClass | Mô tả yêu cầu và tài nguyên lưu trữ được cấp cho workload |
| Tình trạng và điều phối | Status, conditions, events và thông tin rollout | Cho biết trạng thái quan sát, sự kiện và tiến trình điều khiển |

Một số thông tin quan sát như metrics hoặc log có thể được lưu trong hệ thống bên ngoài cluster. Chúng giúp chẩn đoán trạng thái vận hành nhưng không nhất thiết là dữ liệu trạng thái có thẩm quyền được lưu trong etcd. Cần phân biệt nguồn dữ liệu gốc với bản ghi quan sát được tạo ra để hỗ trợ vận hành.

## 3. Dữ liệu nghiệp vụ thuộc về ứng dụng

### 3.1. Dữ liệu phát sinh trong quá trình phục vụ nghiệp vụ

Dữ liệu nghiệp vụ là nội dung ứng dụng cần giữ và truy vấn để thực hiện chức năng. Tùy loại ứng dụng, dữ liệu có thể gồm:

- Bản ghi có cấu trúc trong cơ sở dữ liệu quan hệ hoặc NoSQL.
- Tệp ảnh, video, tài liệu và nội dung lớn trong object storage hoặc hệ thống tệp dùng chung.
- Sự kiện, thông điệp và tác vụ chờ xử lý trong message broker hoặc hàng đợi.
- Chỉ mục tìm kiếm, cache và dữ liệu dẫn xuất có thể tái tạo từ nguồn dữ liệu khác.
- Nhật ký giao dịch hoặc audit log cần được giữ theo chính sách nghiệp vụ và pháp lý của tổ chức.

Không phải dữ liệu nào ứng dụng tạo ra cũng có cùng yêu cầu lưu giữ. Cache có thể được tạo lại; dữ liệu giao dịch đã xác nhận thường cần bảo đảm độ bền, tính toàn vẹn và khả năng kiểm toán. Thiết kế lưu trữ cần xác định rõ dữ liệu nào là nguồn có thẩm quyền (source of truth), dữ liệu nào chỉ là bản sao hoặc dữ liệu tạm.

### 3.2. Ứng dụng truy cập dữ liệu qua dịch vụ phù hợp

Một workload thường truy cập dữ liệu qua giao thức hoặc API của hệ thống lưu trữ: kết nối database, API object storage, message broker hoặc volume được mount. Kubernetes giúp cấp cấu hình kết nối, danh tính, network path và tài nguyên lưu trữ; ứng dụng vẫn chịu trách nhiệm về schema, transaction, validation, xử lý lỗi và quy tắc nghiệp vụ.

Ví dụ, một ứng dụng API có thể dùng Service DNS để tìm database trong cluster, lấy thông tin xác thực từ Secret và đọc endpoint cùng tên bucket từ ConfigMap. Các đối tượng Kubernetes này cung cấp thông tin để kết nối. Bản ghi khách hàng và đơn hàng vẫn nằm trong database hoặc data service mà ứng dụng sử dụng.

### 3.3. ConfigMap và Secret không phải kho dữ liệu nghiệp vụ

ConfigMap dùng để cung cấp cấu hình không bí mật, chẳng hạn tên môi trường, tham số tính năng hoặc endpoint dịch vụ. Secret được thiết kế để chứa dữ liệu nhạy cảm như mật khẩu, token hoặc chứng chỉ. Cả hai là tài nguyên Kubernetes và thuộc cluster state.

Secret không tự động đồng nghĩa với dữ liệu đã được mã hóa an toàn trong mọi cấu hình cluster. Cách mã hóa dữ liệu lưu trữ, quyền RBAC, quyền đọc từ Pod, kiểm soát log và quy trình xoay vòng bí mật đều cần được cấu hình phù hợp. Secret cũng không phải nơi lưu trữ danh sách lớn các bản ghi nghiệp vụ hoặc tệp người dùng.

Nếu một giá trị cấu hình thay đổi, workload có thể cần được khởi động lại hoặc có cơ chế nạp lại cấu hình để nhận giá trị mới. Việc cập nhật ConfigMap hay Secret không đồng nghĩa với việc sửa dữ liệu nghiệp vụ trong database.

## 4. Pod, container và volume: dữ liệu tồn tại bao lâu?

### 4.1. Filesystem của container có vòng đời ngắn

Container có lớp filesystem ghi được riêng. Khi container bị thay thế, lớp ghi tạm này thường không được giữ lại cho container mới. Nếu ứng dụng ghi dữ liệu quan trọng vào đường dẫn nằm trong lớp ghi tạm, dữ liệu có thể mất khi container bị xóa hoặc được tạo lại.

Pod cũng là đơn vị workload có thể bị thay thế. Khi Pod bị xóa, được lập lịch lại hoặc tạo lại bởi controller, Pod mới có thể chạy trên node khác và có filesystem tạm mới. Vì vậy, không nên giả định rằng tệp được ghi vào filesystem cục bộ của Pod sẽ tồn tại qua vòng đời Pod.

### 4.2. Volume và PersistentVolume

Volume cung cấp dữ liệu cho container thông qua một cơ chế lưu trữ được gắn vào Pod. Một số volume có vòng đời gắn với Pod; một số volume sử dụng tài nguyên lưu trữ tồn tại độc lập với Pod. Trong Kubernetes, PersistentVolume (PV) biểu diễn tài nguyên lưu trữ, còn PersistentVolumeClaim (PVC) biểu diễn yêu cầu sử dụng dung lượng và chế độ truy cập của workload.

StorageClass mô tả loại lưu trữ và có thể hỗ trợ cấp phát động. CSI (Container Storage Interface) cho phép Kubernetes tích hợp với các hệ thống lưu trữ thông qua driver. Backend có thể là ổ đĩa mạng, lưu trữ khối, filesystem phân tán hoặc dịch vụ lưu trữ do nhà cung cấp cung cấp.

Khi đánh giá độ bền dữ liệu, cần kiểm tra:

- Backend lưu trữ thực sự nằm ở đâu và có phụ thuộc vào node hay không.
- PV/PVC có được giữ lại khi Pod hoặc workload bị xóa không.
- Reclaim policy của PV quyết định tài nguyên lưu trữ được xử lý thế nào sau khi claim được giải phóng.
- Snapshot, backup và quy trình restore có được cấu hình và kiểm thử không.
- Hệ thống hỗ trợ chế độ truy cập nào, hiệu năng ra sao và có giới hạn gắn đồng thời hay không.

Một PVC tồn tại không tự động chứng minh dữ liệu đã được sao lưu. Persistent storage giúp dữ liệu tồn tại ngoài vòng đời container hoặc Pod theo thiết kế backend, nhưng vẫn có thể gặp lỗi thiết bị, xóa nhầm, hỏng dữ liệu, lỗi ứng dụng hoặc sự cố vùng lưu trữ.

### 4.3. StatefulSet không thay thế thiết kế database

StatefulSet phù hợp với workload cần danh tính Pod ổn định, thứ tự triển khai hoặc volume gắn với từng Pod. Đây là cơ chế điều phối vòng đời workload có trạng thái. Nó không tự động cung cấp replication database đúng đắn, transaction, failover an toàn hoặc backup nhất quán.

Khi chạy database trong cluster, người thiết kế vẫn phải giải quyết replication, quorum hoặc cơ chế bầu chọn leader, đồng bộ dữ liệu, xử lý split-brain, nâng cấp phiên bản, backup và khôi phục. Có thể sử dụng operator hoặc dịch vụ database được quản lý để tự động hóa một số công việc, nhưng cần hiểu rõ cam kết và giới hạn của cơ chế đó.

## 5. Quan hệ giữa trạng thái cụm và dữ liệu nghiệp vụ

Hai loại thông tin độc lập về mục đích nhưng liên kết qua triển khai và vận hành:

1. Cluster state mô tả một workload cần chạy với image, cấu hình, quyền, tài nguyên và volume cụ thể.
2. Scheduler chọn node phù hợp; kubelet và container runtime tạo môi trường chạy container.
3. Network và Service discovery cho phép workload kết nối tới database hoặc data service.
4. Workload dùng cấu hình và danh tính được cấp để đọc, ghi dữ liệu nghiệp vụ.
5. Controller tiếp tục quan sát workload và điều chỉnh số replica hoặc vòng đời theo trạng thái mong muốn.

```mermaid
flowchart LR
    subgraph C[Cluster state]
        D[Deployment / StatefulSet]
        CM[ConfigMap / Secret]
        PVC[PVC / PV]
        SVC[Service / DNS]
    end
    subgraph W[Workload]
        POD[Pod và container]
    end
    subgraph A[Application data]
        DB[(Database)]
        OBJ[(Object storage)]
        MQ[(Message broker)]
    end
    D --> POD
    CM --> POD
    PVC --> POD
    SVC --> POD
    POD -->|SQL hoặc API| DB
    POD -->|Object API| OBJ
    POD -->|Publish / consume| MQ
```

Cluster state quyết định cách workload được tạo và kết nối. Ứng dụng quyết định ý nghĩa dữ liệu và cách cập nhật dữ liệu. Dịch vụ lưu trữ chịu trách nhiệm lưu giữ dữ liệu theo các cam kết mà nó cung cấp. Một hệ thống đáng tin cậy cần cả ba phần phối hợp đúng.

## 6. Vì sao không nên nhầm lẫn hai loại dữ liệu?

### 6.1. Tạo lại Pod không đồng nghĩa phục hồi dữ liệu

Giả sử một Pod xử lý đơn hàng ghi dữ liệu vào `/app/data/orders.db` trên filesystem tạm của container. Pod bị lỗi và Deployment tạo Pod mới. Pod mới có thể đạt trạng thái `Running` và `Ready`, nhưng tệp của Pod cũ không tự xuất hiện trên Pod mới. Cluster đã khôi phục workload theo yêu cầu; dữ liệu nghiệp vụ vẫn bị mất nếu không được lưu ở nơi bền vững.

### 6.2. Tăng replica không tự động đồng bộ dữ liệu

Khi Deployment tăng từ hai lên năm replica, Kubernetes tạo thêm Pod. Nếu mỗi Pod lưu một bản dữ liệu riêng trong filesystem cục bộ, các replica có thể nhìn thấy dữ liệu khác nhau. Tăng replica giúp mở rộng năng lực xử lý stateless khi ứng dụng được thiết kế phù hợp; nó không tự động tạo một database dùng chung hoặc đồng bộ các tệp dữ liệu.

### 6.3. Backup etcd và backup database phục vụ hai mục tiêu khác nhau

Backup etcd giúp khôi phục dữ liệu trạng thái Kubernetes, chẳng hạn tài nguyên API và cấu hình cluster được lưu tại đó. Nó không thay thế backup của database nghiệp vụ, object storage hoặc message broker. Ngược lại, backup database không khôi phục Deployment, Service, RBAC hay cấu hình cluster.

Một kế hoạch khôi phục thảm họa thường cần xác định riêng:

- Cách khôi phục control plane và trạng thái cluster, bao gồm backup etcd theo hướng dẫn của nền tảng.
- Cách khôi phục dữ liệu database, object storage và các hệ thống dữ liệu khác.
- Cách khôi phục cấu hình triển khai từ nguồn quản lý phiên bản hoặc bản sao lưu phù hợp.
- Thứ tự khởi động các phụ thuộc để ứng dụng có thể phục vụ sau khi khôi phục.
- RPO (Recovery Point Objective): lượng dữ liệu tối đa có thể chấp nhận mất, biểu diễn bằng khoảng thời gian.
- RTO (Recovery Time Objective): thời gian mục tiêu để khôi phục dịch vụ.

RPO và RTO có thể khác nhau giữa API, database, tệp đính kèm và hệ thống báo cáo. Cần thống nhất các mục tiêu này theo mức độ quan trọng của từng loại dữ liệu và quy trình nghiệp vụ.

## 7. Các tình huống vận hành thường gặp

| Tình huống | Cluster có thể làm gì? | Cần xử lý dữ liệu nghiệp vụ ra sao? |
| --- | --- | --- |
| Container bị crash | Runtime hoặc kubelet khởi động lại container theo chính sách; controller có thể thay Pod | Kiểm tra transaction đang xử lý, tính idempotent và tính toàn vẹn của bản ghi |
| Pod bị xóa | Controller tạo Pod thay thế nếu workload được quản lý và còn đủ điều kiện | Xác nhận dữ liệu nằm trong database hoặc volume bền vững, không phụ thuộc filesystem tạm |
| Node mất kết nối | Cluster cập nhật điều kiện node và có thể lập lịch workload thay thế sau các ngưỡng phù hợp | Kiểm tra volume detach/attach, khả năng truy cập dữ liệu và nguy cơ ghi đồng thời |
| Rollout image mới | Deployment thay thế Pod theo chiến lược rollout | Kiểm tra tương thích schema, migration, rollback ứng dụng và khả năng đọc dữ liệu cũ |
| Scale từ 2 lên 5 replica | Controller điều chỉnh số Pod theo cấu hình hoặc autoscaler | Bảo đảm các replica dùng chung nguồn dữ liệu phù hợp; xem xét connection pool và tải database |
| PVC bị xóa hoặc backend lỗi | Trạng thái claim/volume thay đổi; Pod có thể không mount được volume | Thực hiện quy trình khôi phục storage, snapshot hoặc backup; xác minh tính nhất quán dữ liệu |
| Cluster cần khôi phục từ backup | Khôi phục control plane và tài nguyên cluster theo quy trình | Khôi phục riêng database và data services theo RPO/RTO; kiểm tra thứ tự phụ thuộc |

Một số hành động của cluster có thể tác động gián tiếp đến dữ liệu, chẳng hạn xóa PVC hoặc rollout ứng dụng có migration. Vì vậy, quyền thực hiện thao tác phá hủy, reclaim policy, retention và quy trình thay đổi schema cần được kiểm soát cẩn thận.

## 8. Thiết kế ứng dụng để chịu được vòng đời workload

### 8.1. Tách xử lý nghiệp vụ khỏi trạng thái cục bộ của Pod

Ứng dụng chạy trên nhiều replica nên ưu tiên stateless ở tầng xử lý request. Trạng thái cần chia sẻ như phiên đăng nhập, giỏ hàng hoặc tiến trình nghiệp vụ nên được lưu trong database, cache hoặc dịch vụ phù hợp, thay vì chỉ giữ trong bộ nhớ của một Pod. Nếu sử dụng session affinity, cần hiểu rằng nó không thay thế lưu trữ bền vững và không bảo đảm trạng thái sống sót khi Pod mất.

### 8.2. Xử lý request lặp và transaction

Khi Pod bị dừng hoặc kết nối bị ngắt, client có thể gửi lại request mà không biết lần trước đã được xử lý hay chưa. Với thao tác tạo đơn hàng, trừ tiền hoặc phát hành vé, ứng dụng cần dùng transaction, khóa duy nhất, idempotency key hoặc cơ chế tương đương để tránh thực hiện nghiệp vụ trùng.

Cluster có thể khởi động lại workload, nhưng không thể tự quyết định một request được phép ghi hai lần hay không. Đây là quy tắc thuộc thiết kế ứng dụng và data store.

### 8.3. Triển khai schema và migration an toàn

Rollout có thể khiến phiên bản cũ và mới cùng chạy trong một khoảng thời gian. Nếu phiên bản mới thay đổi schema database theo cách không tương thích ngay lập tức, Pod cũ có thể lỗi khi truy cập dữ liệu. Một quy trình thường dùng là mở rộng schema trước (expand), triển khai ứng dụng tương thích cả schema cũ và mới, chuyển đổi dữ liệu nếu cần, rồi mới loại bỏ cấu trúc cũ (contract).

Migration cần có kế hoạch kiểm tra, giới hạn quyền, theo dõi tiến độ và phương án phục hồi. Rollback image không tự động đảo ngược các thay đổi dữ liệu đã commit.

### 8.4. Quan sát riêng sức khỏe workload và sức khỏe dữ liệu

Readiness probe cho biết workload có nên nhận lưu lượng hay không; liveness probe giúp phát hiện tiến trình cần khởi động lại; startup probe hỗ trợ ứng dụng khởi động lâu. Những probe này không thay thế kiểm tra tính toàn vẹn của dữ liệu.

Ứng dụng nên phát metrics và log về độ trễ truy vấn, tỷ lệ lỗi, số kết nối database, backlog hàng đợi, kết quả replication và tình trạng backup. Một Pod có thể `Ready` trong khi database đang chậm, replication bị trễ hoặc hàng đợi tăng nhanh. Cần theo dõi cả sức khỏe dịch vụ và sức khỏe data layer.

## 9. Phân quyền và bảo vệ dữ liệu

RBAC kiểm soát ai được xem hoặc thay đổi tài nguyên Kubernetes. Quyền đọc Secret, sửa PVC, xóa namespace hoặc thay đổi workload có thể ảnh hưởng trực tiếp đến khả năng truy cập và độ bền của dữ liệu. Cần cấp quyền tối thiểu theo vai trò và giới hạn quyền ở namespace hoặc phạm vi phù hợp.

Quyền Kubernetes không thay thế quyền ở database hoặc object storage. Một ServiceAccount có thể được workload dùng để gọi Kubernetes API, nhưng quyền đọc bảng dữ liệu hoặc bucket vẫn cần được quản lý ở lớp dịch vụ dữ liệu. Tách biệt hai lớp danh tính giúp giới hạn tác động khi một thành phần bị xâm phạm.

Các biện pháp nên được xem xét cùng nhau:

- Mã hóa dữ liệu khi truyền và khi lưu trữ theo khả năng của backend.
- Quản lý Secret, xoay vòng thông tin xác thực và hạn chế quyền đọc.
- Áp dụng backup có retention, kiểm soát quyền xóa và kiểm tra khả năng restore.
- Theo dõi audit log cho thao tác thay đổi tài nguyên và truy cập dữ liệu quan trọng.
- Tách môi trường phát triển, thử nghiệm và production; tránh sao chép dữ liệu thật không cần thiết.
- Xác định người chịu trách nhiệm cho cluster, ứng dụng và từng data service.

## 10. Quy trình chẩn đoán: lỗi ở cluster hay ở dữ liệu?

Khi người dùng báo ứng dụng mất dữ liệu hoặc không truy cập được, hãy xác định lớp lỗi trước khi thay đổi tài nguyên:

1. **Xác nhận triệu chứng nghiệp vụ.** Bản ghi không tồn tại, truy vấn chậm, dữ liệu cũ, request lỗi hay toàn bộ dịch vụ không truy cập được? Xác định thời điểm và phạm vi ảnh hưởng.
2. **Kiểm tra workload.** Xem Pod phase, container state, restart count, readiness, events và log. Một Pod không sẵn sàng có thể làm giảm số endpoint phục vụ.
3. **Kiểm tra cấu hình và kết nối.** Xác nhận ConfigMap, Secret, DNS, Service, NetworkPolicy, endpoint database và thông tin xác thực.
4. **Kiểm tra lưu trữ.** Xem PVC/PV, trạng thái mount, dung lượng, độ trễ, lỗi backend và quyền đọc/ghi.
5. **Kiểm tra data service.** Xem trạng thái database, replication, transaction, connection pool, backup và log truy vấn.
6. **Đối chiếu sự kiện thay đổi.** Kiểm tra rollout, scale, migration, thay đổi cấu hình, thao tác xóa tài nguyên hoặc sự cố node xảy ra gần thời điểm lỗi.
7. **Chọn biện pháp phục hồi đúng lớp.** Sửa workload/configuration khi lỗi ở cluster; dùng quy trình khôi phục database hoặc storage khi dữ liệu bị ảnh hưởng. Trước thao tác có thể ghi đè hoặc xóa dữ liệu, cần xác minh nguồn backup và phạm vi tác động.

Một số lệnh Kubernetes hỗ trợ quan sát trạng thái cluster:

```bash
kubectl get nodes
kubectl get pods -A -o wide
kubectl get deployments,services,pvc -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl logs <pod-name> -n <namespace> --all-containers=true
```

Các lệnh này giúp quan sát tài nguyên và log trong cluster. Chúng không thay thế công cụ truy vấn, kiểm tra tính toàn vẹn hoặc backup/restore của database. Tránh in Secret hoặc thông tin xác thực ra terminal và log khi chẩn đoán.

## 11. Ví dụ tổng hợp: dịch vụ đơn hàng

Một hệ thống đơn hàng có thể gồm API stateless, database quan hệ, object storage cho hóa đơn và message broker để xử lý thông báo sau giao dịch.

| Thành phần | Tài nguyên hoặc dịch vụ | Dữ liệu/trách nhiệm |
| --- | --- | --- |
| API | Deployment, Pod, Service | Nhận request, kiểm tra nghiệp vụ và truy cập data services |
| Cấu hình API | ConfigMap, Secret, ServiceAccount | Endpoint, tham số không bí mật, thông tin xác thực và danh tính workload |
| Database | Dịch vụ database hoặc StatefulSet cùng PVC | Đơn hàng, khách hàng, trạng thái thanh toán và transaction |
| Tệp hóa đơn | Object storage hoặc dịch vụ tệp | Nội dung hóa đơn và metadata liên quan |
| Xử lý nền | Deployment hoặc worker workload, message broker | Sự kiện cần xử lý, retry và trạng thái tác vụ |
| Điều phối | Control plane, scheduler, controllers, kubelet | Duy trì số replica, vị trí chạy, kết nối và vòng đời workload |

Khi một Pod API bị lỗi, cluster tạo Pod mới và Service chuyển lưu lượng tới endpoint sẵn sàng. API mới kết nối lại database và tiếp tục xử lý. Nếu request tạo đơn hàng đã commit trước khi kết nối bị ngắt, client retry có thể gửi cùng yêu cầu lần nữa; ứng dụng phải có cơ chế idempotency để tránh tạo đơn trùng. Nếu database bị lỗi, việc tạo thêm Pod API không khôi phục được dữ liệu hoặc khả năng ghi của database. Cần khôi phục database theo cơ chế riêng.

Ví dụ này cho thấy trạng thái cluster giúp duy trì khả năng chạy của các thành phần, còn tính đúng đắn và độ bền của đơn hàng phụ thuộc vào thiết kế ứng dụng cùng hệ thống dữ liệu.

## 12. Checklist thiết kế và vận hành

Trước khi đưa workload có dữ liệu vào cluster, hãy trả lời các câu hỏi sau:

- [ ] Đã xác định rõ tài nguyên nào là cluster state và dữ liệu nào là dữ liệu nghiệp vụ chưa?
- [ ] Dữ liệu có thẩm quyền được lưu ở database, object storage hay hệ thống nào?
- [ ] Dữ liệu nào là tạm thời, có thể tái tạo và dữ liệu nào phải giữ lâu dài?
- [ ] Ứng dụng có phụ thuộc vào filesystem hoặc bộ nhớ cục bộ của Pod không?
- [ ] Nếu dùng volume, đã hiểu vòng đời PV/PVC, backend, access mode và reclaim policy chưa?
- [ ] Đã có backup riêng cho etcd và cho từng data service chưa?
- [ ] Đã kiểm thử restore và đo được RPO/RTO chưa?
- [ ] Ứng dụng xử lý request lặp, transaction và migration schema an toàn chưa?
- [ ] Readiness/liveness/startup probe có phản ánh đúng trạng thái phục vụ không?
- [ ] RBAC, quyền database, Secret và audit log đã được giới hạn phù hợp chưa?
- [ ] Quy trình rollout, scale, node failure và disaster recovery có người chịu trách nhiệm rõ ràng chưa?

## 13. Tự kiểm tra kiến thức

1. Một Deployment yêu cầu ba replica và cả ba Pod đều `Ready`. Điều đó chứng minh những gì về cluster state? Điều gì vẫn chưa thể kết luận về dữ liệu đơn hàng trong database?
2. Vì sao backup etcd không thể thay thế backup database nghiệp vụ?
3. Pod bị xóa và được tạo lại. Những loại dữ liệu nào có thể mất, và cơ chế nào giúp giữ dữ liệu cần tồn tại lâu dài?
4. Tăng số replica của API từ hai lên sáu có tự động tăng số bản sao database hoặc đồng bộ dữ liệu giữa các Pod không? Giải thích.
5. PVC còn tồn tại nhưng Pod không mount được volume. Cần kiểm tra những thành phần nào ở lớp cluster và lớp storage?
6. Một rollout mới làm thay đổi schema database. Vì sao rollback image có thể chưa đủ để khôi phục ứng dụng?
7. Hãy đề xuất cách phân quyền để một nhóm triển khai API có thể cập nhật Deployment nhưng không thể tùy ý xóa PVC hoặc đọc mọi Secret.

Người học nắm vững chủ đề khi có thể giải thích được nơi lưu cluster state, nơi lưu dữ liệu nghiệp vụ, cách workload truy cập dữ liệu và giới hạn của cơ chế tự phục hồi. Đây là nền tảng để tiếp tục học scheduling, discovery, storage, rollout, autoscaling, phân quyền và xử lý sự cố trong cluster.
