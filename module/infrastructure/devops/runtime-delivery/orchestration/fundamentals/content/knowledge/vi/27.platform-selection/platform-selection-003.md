# Phân biệt nền tảng điều phối với dịch vụ container được quản lý

## Hai cách cung cấp năng lực chạy container

Khi chuyển ứng dụng sang container, tổ chức cần chọn cách lập lịch, khởi chạy, giám sát, mở rộng và phục hồi workload. Có thể tự vận hành nền tảng điều phối như Kubernetes, dùng một dịch vụ Kubernetes được quản lý, hoặc dùng dịch vụ container có mô hình triển khai riêng do nhà cung cấp vận hành.

Các lựa chọn này đều giúp chạy container, nhưng khác nhau ở lớp API mà đội ngũ sử dụng và phần hạ tầng mà nhà cung cấp chịu trách nhiệm. Nếu chọn nền tảng quá thấp, nhóm phải đầu tư nhiều công sức vận hành cluster, node, mạng và add-on. Nếu chọn dịch vụ quá trừu tượng, nhóm có thể thiếu khả năng kiểm soát scheduling, networking, storage hoặc các extension đặc thù.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu nền tảng điều phối workload, vòng đời Pod, scheduling, discovery, storage, rollout, tự phục hồi, autoscaling, phân quyền và observability. Những năng lực đó giúp đánh giá khi nào cần toàn bộ mô hình Kubernetes, khi nào dịch vụ container được quản lý đáp ứng đủ yêu cầu và khi nào nên kết hợp nhiều mô hình.

## Phân biệt các mô hình nền tảng

Có thể nhìn thị trường theo một dải mức độ quản lý, thay vì chỉ chia thành hai nhóm:

| Mô hình | API và abstraction | Nhà cung cấp thường quản lý | Đội ngũ sử dụng vẫn chịu trách nhiệm |
| --- | --- | --- | --- |
| Kubernetes tự quản lý | Kubernetes API đầy đủ | Có thể cung cấp máy chủ/VM hoặc compute primitives; không vận hành control plane Kubernetes | Control plane, node, upgrade, networking, storage, add-on, bảo mật và workload |
| Kubernetes được quản lý | Kubernetes API đầy đủ hoặc gần đầy đủ | Một phần hoặc toàn bộ control plane; có thể có tùy chọn quản lý node | Cấu hình cluster, node pool theo mô hình dịch vụ, workload, policy, add-on và tích hợp |
| Dịch vụ điều phối container được quản lý | API riêng như task, service, revision hoặc application | Control plane điều phối và nhiều phần vận hành hạ tầng container | Image, cấu hình ứng dụng, IAM, network, storage, scaling policy, secrets và observability |
| Nền tảng container serverless | API triển khai ứng dụng, job hoặc endpoint | Hạ tầng chạy container và phần lớn scheduling/scale theo yêu cầu | Code/image, cấu hình runtime, quyền truy cập, dữ liệu, giới hạn concurrency và chi phí |

Các tên gọi thương mại không phải lúc nào cũng trùng với các nhóm trên. Một dịch vụ có thể cung cấp nhiều chế độ: managed Kubernetes với node do khách hàng quản lý, managed Kubernetes với node provisioning tự động, hoặc container runtime serverless gắn vào một orchestrator. Cần đọc mô hình trách nhiệm và giới hạn của đúng chế độ dịch vụ đang chọn.

### Kubernetes tự quản lý

Với Kubernetes tự quản lý, tổ chức tự dựng và vận hành control plane cùng worker node. Có thể chạy trên máy vật lý, máy ảo hoặc hạ tầng cloud. Nhóm platform kiểm soát cấu hình API server, etcd, scheduler, controller manager, certificate, network plugin, CSI, ingress, metrics và quá trình nâng cấp.

Mô hình này phù hợp khi tổ chức cần kiểm soát sâu, có yêu cầu hạ tầng đặc thù hoặc có đội ngũ đủ năng lực duy trì nền tảng. Đổi lại, đội ngũ phải chịu trách nhiệm về tính sẵn sàng của control plane, backup/restore etcd, bảo mật, capacity, node lifecycle và quy trình phục hồi.

Tự quản lý không có nghĩa phải tự viết scheduler hoặc container runtime. Kubernetes và các thành phần hệ sinh thái vẫn là phần mềm có sẵn; trách nhiệm nằm ở việc triển khai, cấu hình, cập nhật, giám sát và khắc phục sự cố của chúng.

### Kubernetes được quản lý

Dịch vụ Kubernetes được quản lý cung cấp control plane do nhà cung cấp vận hành ở các mức khác nhau. Người dùng vẫn làm việc với Kubernetes API, khai báo Deployment, StatefulSet, Job, Service, Ingress/Gateway, HPA, RBAC và các resource khác.

Ví dụ đại diện gồm Amazon EKS, Azure Kubernetes Service (AKS) và Google Kubernetes Engine (GKE). Chi tiết control plane, node provisioning, auto mode, networking, upgrade channel và add-on khác nhau theo nhà cung cấp, phiên bản và cấu hình.

Managed Kubernetes giảm gánh nặng vận hành một số thành phần control plane, nhưng không tự động làm ứng dụng an toàn hoặc cluster sẵn sàng. Nhóm vẫn cần quản lý:
- phiên bản Kubernetes và kế hoạch nâng cấp;
- node pool, image node, capacity và autoscaling theo mô hình được chọn;
- CNI, CSI, DNS, ingress/gateway và các add-on;
- namespace, RBAC, NetworkPolicy và Pod Security;
- requests/limits, quota, scheduling và disruption budget;
- backup dữ liệu ứng dụng, secrets, logs, metrics và traces;
- chi phí, giới hạn dịch vụ và tích hợp với hạ tầng xung quanh.

Một số dịch vụ có thể tự quản lý node hoặc cung cấp chế độ node provisioning tự động. Khi đó, phạm vi trách nhiệm thay đổi, nhưng người dùng vẫn phải hiểu các giới hạn về scheduling, storage, network và policy.

### Dịch vụ container được quản lý

Dịch vụ container được quản lý thường cung cấp API ở mức cao hơn Kubernetes. Thay vì khai báo trực tiếp Pod, ReplicaSet và Deployment, người dùng có thể khai báo task, service, application, revision hoặc job. Nhà cung cấp vận hành control plane điều phối và có thể quản lý cả hạ tầng chạy container.

Ví dụ đại diện gồm Amazon ECS, Google Cloud Run và Azure Container Apps. Chúng không có cùng abstraction hoặc mức độ tương thích; một số thiên về task/service orchestration, một số thiên về triển khai ứng dụng HTTP hoặc event-driven. Không nên mặc định rằng mọi dịch vụ trong nhóm đều hỗ trợ daemon, privileged container, stateful workload hoặc mọi kiểu network policy.

Một lựa chọn compute serverless cũng có thể chỉ là lớp chạy container phía dưới một orchestrator khác. Ví dụ, AWS Fargate cung cấp compute cho task ECS hoặc Pod trên EKS; nó không thay thế API điều phối của ECS hay Kubernetes. Khi so sánh, cần tách lớp điều phối (ai quyết định desired state và placement) khỏi lớp compute (ai cấp phát máy và runtime).

Mô hình này phù hợp khi ứng dụng chủ yếu là stateless service, worker hoặc job, và tổ chức muốn giảm công việc quản lý cluster. Đội ngũ thường tập trung vào image, cấu hình, IAM, networking, scaling, logs và dữ liệu.

### Container serverless là một dạng dịch vụ được quản lý

Nền tảng container serverless thường tự cấp phát và thu hồi compute theo nhu cầu, đôi khi có thể scale về zero khi không có request hoặc event. Người dùng không quản lý node theo cách truyền thống.

Điều này giúp giảm capacity nhàn rỗi và công việc vận hành node, nhưng có các trade-off:
- cold start khi nền tảng phải tạo instance mới;
- giới hạn thời gian chạy, concurrency, CPU/memory hoặc loại workload;
- yêu cầu ứng dụng tương thích với mô hình stateless hoặc filesystem tạm;
- khả năng kiểm soát placement và node-level tuning thấp hơn;
- chi phí có thể tăng theo thời lượng xử lý, request, network hoặc mức tối thiểu luôn bật.

Serverless không có nghĩa là không có máy chủ hoặc không cần vận hành ứng dụng. Nhà cung cấp quản lý phần lớn hạ tầng chạy; khách hàng vẫn quản lý độ tin cậy, bảo mật, cấu hình, dữ liệu và chi phí của ứng dụng.

## So sánh qua các lớp trách nhiệm

Ranh giới quan trọng nhất là ai vận hành từng lớp và ai chịu trách nhiệm khi lớp đó lỗi.

| Lớp | Kubernetes tự quản lý | Managed Kubernetes | Managed container service |
| --- | --- | --- | --- |
| Control plane | Đội ngũ khách hàng | Nhà cung cấp phần lớn quản lý | Nhà cung cấp quản lý |
| Scheduler/orchestrator | Khách hàng vận hành Kubernetes | Nhà cung cấp vận hành control plane Kubernetes | Nhà cung cấp vận hành orchestrator riêng |
| Worker node/compute | Khách hàng cấp phát và vận hành | Tùy dịch vụ: khách hàng quản lý node hoặc dùng chế độ tự động | Thường do nhà cung cấp quản lý, có thể có lựa chọn compute riêng |
| Runtime/container host | Khách hàng | Chia sẻ theo mô hình node | Thường do nhà cung cấp |
| Workload và image | Khách hàng | Khách hàng | Khách hàng |
| Network policy và service connectivity | Khách hàng thiết kế/vận hành | Chia sẻ giữa dịch vụ và khách hàng | Theo tính năng và abstraction của dịch vụ |
| Storage và backup dữ liệu ứng dụng | Khách hàng | Khách hàng cùng dịch vụ storage | Khách hàng chọn và vận hành dữ liệu; dịch vụ có thể giới hạn loại volume |
| IAM và quyền workload | Khách hàng | Chia sẻ identity của cloud và Kubernetes RBAC | Chủ yếu qua IAM/service identity của nền tảng |
| Logging/metrics/tracing | Khách hàng tích hợp | Khách hàng tích hợp với dịch vụ quản lý | Thường có tích hợp sẵn, khách hàng vẫn cấu hình và theo dõi |
| Upgrade và patch | Khách hàng | Chia sẻ; control plane có thể do provider nâng cấp | Provider quản lý phần nền tảng, khách hàng cập nhật image và runtime dependencies |

Bảng là mô hình tổng quát. Hợp đồng dịch vụ cụ thể có thể chuyển một trách nhiệm từ khách hàng sang nhà cung cấp hoặc ngược lại. Cần xác minh ai chịu trách nhiệm cho backup control plane, nâng cấp node, vá kernel, CNI, CSI, image host và khôi phục sau sự cố.

### Managed không đồng nghĩa với fully managed

Một dịch vụ có chữ managed trong tên vẫn có thể yêu cầu người dùng:
- tạo và nâng cấp node pool;
- cài đặt ingress controller hoặc service mesh;
- cấu hình CNI/CSI;
- vận hành autoscaler;
- quản lý certificate và secret;
- cấu hình policy, quota và network isolation;
- theo dõi log, metrics, traces và alert.

Ngược lại, một dịch vụ container không cung cấp Kubernetes API vẫn có thể tự động scheduling, health check, restart, rollout và autoscaling. Khác biệt là người dùng điều khiển qua API riêng và không có toàn bộ khả năng mở rộng của Kubernetes.

## Khác biệt về mô hình triển khai và scheduling

Trong Kubernetes, workload được khai báo bằng resource như Deployment, StatefulSet, Job và CronJob. Người dùng có thể đặt requests/limits, nodeSelector, affinity, toleration, topology spread, volume claim, service account và security context.

Trong managed container service, các khái niệm tương tự có thể được thể hiện bằng:
- task definition hoặc container specification;
- service desired count;
- revision và rollout strategy;
- placement constraint hoặc capacity provider;
- job queue và task retry;
- application scaling rule;
- service discovery và network attachment.

Không nên giả định các khái niệm này tương đương hoàn toàn. Ví dụ, một dịch vụ có thể hỗ trợ desired count và health check nhưng không cho người dùng chỉ định Pod topology spread hoặc CSI volume. Nếu ứng dụng cần một tính năng Kubernetes cụ thể, phải kiểm tra API và giới hạn của dịch vụ trước khi chọn.

### Ví dụ workload Kubernetes

Một Deployment có thể khai báo ba replica, resource requests, readiness và rolling update:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: commerce
spec:
  replicas: 3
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
          image: registry.example.com/commerce/catalog-api:2.1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
~~~

Kubernetes controller liên tục đối chiếu trạng thái thực tế với trạng thái mong muốn. Người dùng có thể mở rộng mô hình bằng HPA, PDB, NetworkPolicy, ConfigMap, Secret, Service và nhiều resource khác.

### Ví dụ service container theo abstraction riêng

Một dịch vụ container có thể biểu diễn cùng ý định ở mức cao hơn như sau:

~~~yaml
service:
  name: catalog-api
  image: registry.example.com/commerce/catalog-api:2.1.0
  desiredInstances: 3
  port: 8080
  healthCheck:
    path: /ready
  rollout:
    strategy: rolling
    minimumHealthyInstances: 3
  resources:
    cpu: 0.25
    memory: 256Mi
~~~

Đây là pseudoconfiguration để minh họa ý tưởng, không phải manifest của nhà cung cấp cụ thể. Dịch vụ thực tế có schema, thuật ngữ, health check, placement và rollout semantics riêng.

Khi đánh giá, hãy thử trả lời: có thể đặt Pod lên node cụ thể không; có thể phân tán theo zone không; có thể gắn volume theo yêu cầu không; có thể chạy daemon hoặc privileged workload không; có thể cấu hình retry và disruption theo mong muốn không? Nếu không, xác định liệu giới hạn đó có ảnh hưởng đến yêu cầu ứng dụng.

## Networking và service discovery

Kubernetes cung cấp Service, DNS nội bộ, EndpointSlice, Ingress/Gateway API và NetworkPolicy (nếu CNI hỗ trợ). Ứng dụng thường kết nối đến tên Service ổn định; Pod IP có thể thay đổi theo vòng đời Pod.

Managed container service thường cung cấp service discovery, load balancing và network attachment theo mô hình riêng. Một số dịch vụ tạo DNS name cho service, một số tích hợp trực tiếp với load balancer hoặc event trigger. Cần kiểm tra:
- giao tiếp nội bộ giữa service và namespace/project;
- ingress từ internet hoặc mạng riêng;
- egress đến database, API và dịch vụ bên ngoài;
- DNS, TLS, certificate và service identity;
- network segmentation và policy;
- giới hạn IP, port, load balancer và throughput;
- private connectivity đến hệ thống on-premises.

Nếu tổ chức đã có nhiều NetworkPolicy, service mesh, ingress controller và quy tắc east-west traffic trên Kubernetes, chuyển sang dịch vụ container khác có thể đòi hỏi thiết kế lại. Ngược lại, ứng dụng đơn giản chỉ cần HTTP ingress và kết nối database có thể không cần toàn bộ độ phức tạp của Kubernetes networking.

## Storage và workload có trạng thái

Workload stateless thường dễ chuyển giữa các nền tảng hơn vì trạng thái chính nằm ở database hoặc object storage bên ngoài. Workload stateful có thể phụ thuộc vào:
- volume và access mode;
- volume topology theo zone;
- snapshot và backup;
- attach/detach semantics;
- filesystem performance;
- local persistent storage;
- identity ổn định của replica;
- thứ tự khởi động và phục hồi dữ liệu.

Kubernetes có PersistentVolume, PersistentVolumeClaim, StorageClass và StatefulSet. Managed container service có thể hỗ trợ volume network, ephemeral disk hoặc dịch vụ storage riêng, nhưng không phải lúc nào cũng cung cấp semantics tương đương.

Trước khi chuyển workload stateful, cần kiểm tra cách export dữ liệu, consistency, downtime, replication, cutover và rollback. Không coi việc container khởi chạy thành công là bằng chứng dữ liệu đã được di chuyển an toàn.

## Autoscaling và mô hình chi phí

Các nền tảng có thể mở rộng ở nhiều cấp:
- số replica/task/instance của ứng dụng;
- số node hoặc compute capacity;
- concurrency và request handling;
- worker dựa trên queue depth hoặc event backlog;
- scale-to-zero và scale-from-zero.

Kubernetes có HPA để thay đổi số Pod theo metrics, Cluster Autoscaler hoặc node provisioning để thay đổi số node, và các cơ chế custom metrics/external metrics khi cần. Managed container service có thể cung cấp target tracking, request concurrency, scheduled scaling hoặc event-driven scaling.

Cần xác định scaling trigger và giới hạn:
- CPU/memory hay request rate;
- queue depth hoặc tuổi message;
- min/max instance;
- thời gian khởi tạo instance;
- cold start;
- giới hạn quota và tốc độ tăng capacity;
- graceful scale-in và drain;
- kết nối đến dependency khi số replica tăng.

### So sánh chi phí tổng thể

Không nên so sánh chỉ theo giá CPU/memory. Total cost of ownership (TCO) gồm:

| Thành phần | Kubernetes tự quản lý | Managed Kubernetes | Managed container service |
| --- | --- | --- | --- |
| Compute | Node/VM/bare metal và headroom | Node hoặc compute mode theo dịch vụ | Instance/task hoặc tài nguyên theo thời gian chạy |
| Control plane | Hạ tầng, vận hành và dự phòng do tổ chức chịu | Phí dịch vụ hoặc cấu phần theo nhà cung cấp | Thường nằm trong giá dịch vụ hoặc cách tính riêng |
| Platform engineering | Cao hơn, cần vận hành nhiều thành phần | Trung bình, vẫn cần quản lý cluster/add-on | Thường thấp hơn ở lớp cluster, nhưng vẫn cần vận hành ứng dụng |
| Observability/network/storage | Tổ chức tích hợp và trả phí | Tổ chức trả phí dịch vụ liên quan | Có thể dùng tích hợp sẵn nhưng log, network và storage vẫn phát sinh phí |
| Idle capacity | Node và headroom có thể phải luôn tồn tại | Tùy node autoscaling và workload | Có thể giảm nhờ scale-to-zero; có thể trả phí cho min instances |
| Chi phí gián đoạn | Tác động do lỗi nền tảng tự vận hành | Chia sẻ với provider | Phụ thuộc giới hạn dịch vụ và mức độ phụ thuộc provider |

Managed service có thể giảm chi phí nhân lực vận hành nhưng có đơn giá compute hoặc network cao hơn. Kubernetes có thể tận dụng bin-packing và nhiều loại workload trên cùng cluster, nhưng cần headroom và đội ngũ platform. Serverless có thể hiệu quả cho workload theo request hoặc event, nhưng cold start, thời lượng xử lý và lưu lượng egress có thể làm chi phí thay đổi.

Hãy tính chi phí theo tải thực tế, gồm tải nền, đỉnh tải, số giờ nhàn rỗi, số môi trường, log volume, storage, egress, support plan và nhân lực trực vận hành.

## Portability và mức độ phụ thuộc nhà cung cấp

Kubernetes cung cấp API và resource model chuẩn hóa, giúp workload có cơ hội di chuyển giữa các cluster. Tuy nhiên, Kubernetes không đảm bảo ứng dụng portable hoàn toàn. Các phụ thuộc có thể xuất hiện ở:
- Load balancer, ingress, DNS và CNI;
- StorageClass, CSI driver và snapshot;
- IAM/workload identity;
- secret manager;
- managed database, queue và object storage;
- autoscaling và node provisioning;
- policy engine, service mesh và observability;
- CRD và operator đặc thù.

Managed container service có thể tạo thêm phụ thuộc vào API, deployment descriptor, IAM, event integration và service discovery của nhà cung cấp. Đổi lại, các tích hợp đó có thể giảm đáng kể công việc vận hành.

Không nên coi lock-in luôn là điều xấu. Nếu một dịch vụ được quản lý đáp ứng tốt yêu cầu và giúp đội ngũ tập trung vào sản phẩm, việc sử dụng API riêng có thể là quyết định hợp lý. Điều quan trọng là biết rõ chi phí thoát ra, dữ liệu nào khó chuyển, và có cách tái triển khai hoặc xuất dữ liệu khi cần.

Một kế hoạch portability thực tế nên xác định:
- image có thể chạy ở runtime khác hay không;
- cấu hình có được lưu trong version control không;
- dữ liệu có thể export theo định dạng mở không;
- DNS, network và identity có thể ánh xạ sang nền tảng khác không;
- logs, metrics và traces có thể chuyển backend không;
- thời gian và downtime cần cho migration;
- các dịch vụ cloud-specific nào phải thay thế.

## Bảo mật và mô hình shared responsibility

Dù chọn nền tảng nào, khách hàng vẫn chịu trách nhiệm về bảo mật ứng dụng, dữ liệu, quyền truy cập và cấu hình. Nhà cung cấp chịu trách nhiệm cho các lớp hạ tầng mà hợp đồng dịch vụ quy định.

Với Kubernetes, cần quản lý:
- Kubernetes RBAC và cloud IAM;
- ServiceAccount và workload identity;
- network segmentation;
- Pod Security Admission/admission policy;
- image provenance, scanning và registry access;
- secret management và encryption;
- node patching và control plane upgrade theo ranh giới dịch vụ;
- audit logs và incident response.

Với managed container service, cần kiểm tra:
- task/application identity;
- quyền pull image và truy cập secret;
- network ingress/egress;
- quyền truy cập volume và dịch vụ dữ liệu;
- isolation giữa tenant hoặc project;
- khả năng export audit log;
- giới hạn quyền của runtime và cấu hình privileged.

Managed không loại bỏ misconfiguration. Một service public ingress mở sai, role quá rộng hoặc secret lộ trong environment variable vẫn có thể gây sự cố bảo mật.

## Ví dụ chọn nền tảng theo tình huống

| Tình huống | Lựa chọn thường phù hợp | Lý do và điểm cần kiểm tra |
| --- | --- | --- |
| Nhiều team dùng CRD, operator, policy và service mesh | Kubernetes, thường là managed Kubernetes | Cần API mở rộng, scheduling và governance nhất quán |
| Workload cần topology spread, GPU, PVC và placement tinh vi | Kubernetes | Cần xác minh node pool, device plugin, CSI và capacity |
| API stateless, traffic biến động, team nhỏ | Managed container service hoặc serverless container | Giảm công việc quản lý node; kiểm tra cold start, concurrency và network |
| Worker chạy theo event hoặc queue | Managed container job/service hoặc Kubernetes Job | Chọn theo yêu cầu retry, thời gian chạy, throughput và quyền kiểm soát |
| Batch chạy dài, cần tài nguyên đặc thù | Kubernetes Job hoặc dịch vụ batch/container chuyên dụng | Kiểm tra timeout, retry, checkpoint, storage và scheduling |
| Stateful service cần operator và volume topology | Kubernetes hoặc dịch vụ dữ liệu được quản lý | Cần đánh giá backup, failover, storage và trách nhiệm dữ liệu |
| Tổ chức không có đội ngũ vận hành cluster | Managed container service hoặc managed Kubernetes với mức quản lý cao | Giảm phạm vi vận hành, nhưng vẫn cần năng lực ứng dụng và cloud |

Đây là gợi ý ban đầu, không phải quy tắc tuyệt đối. Một tổ chức có thể dùng Kubernetes cho nền tảng chung, managed container service cho API đơn giản và dịch vụ serverless cho tác vụ event-driven.

## Quy trình đánh giá và chọn nền tảng

### Bước 1: mô tả workload

Phân loại ứng dụng:
- HTTP/API, worker, scheduled job, batch hay stateful service;
- stateless hay stateful;
- thời lượng chạy và concurrency;
- yêu cầu CPU, memory, GPU, storage và network;
- yêu cầu HA, latency, recovery và SLO;
- dependency và cách service discovery;
- mức độ tin cậy của code và tenant.

### Bước 2: xác định năng lực bắt buộc

Liệt kê yêu cầu không thể thỏa hiệp:
- Kubernetes API/CRD/operator có cần không;
- scheduling theo node, zone, taint hoặc affinity;
- volume access mode và storage topology;
- network policy, private networking và service mesh;
- scale-to-zero hoặc scale theo queue;
- job retry, deadline và graceful shutdown;
- IAM, audit, compliance và data residency;
- portability hoặc yêu cầu chạy hybrid/on-premises.

### Bước 3: xác định khả năng vận hành của tổ chức

Đánh giá:
- có đội platform/on-call hay không;
- ai chịu trách nhiệm nâng cấp và vá;
- ai xử lý sự cố CNI/CSI, node và control plane;
- có quy trình backup/restore và disaster recovery;
- có năng lực cost management, observability và security;
- thời gian kỹ sư có thể dành cho nền tảng thay vì sản phẩm.

### Bước 4: thử nghiệm workload đại diện

Dùng một service thực tế và một workload có đặc tính khác, chẳng hạn API stateless cùng một worker. Kiểm tra:
- triển khai và rollback;
- scale out/in và thời gian đạt capacity;
- Pod/task failure và self-healing;
- dependency outage;
- network và storage;
- logging, metrics, traces và audit;
- quyền truy cập và isolation;
- chi phí theo tải bình thường và tải đỉnh.

### Bước 5: đánh giá TCO và rủi ro

Tính compute, control plane, network, storage, observability, support và nhân lực vận hành. Xem thêm chi phí migration, downtime, lock-in và kỹ năng cần tuyển hoặc đào tạo.

### Bước 6: ghi lại quyết định

Một bản ghi quyết định nền tảng nên có:
- yêu cầu và giả định;
- các lựa chọn đã đánh giá;
- lý do chọn và lý do loại lựa chọn khác;
- trách nhiệm của provider và customer;
- giới hạn kỹ thuật đã chấp nhận;
- chi phí dự kiến;
- kế hoạch vận hành, nâng cấp và khôi phục;
- điều kiện cần đánh giá lại quyết định.

## Checklist trước khi đưa workload lên nền tảng

1. Xác định workload cần Kubernetes API hay chỉ cần chạy container và scale.
2. Xác định phần control plane, node và runtime do ai vận hành.
3. Kiểm tra scheduler/placement, zone spread, GPU và giới hạn Pod/task.
4. Xác minh networking, service discovery, ingress, egress và private connectivity.
5. Kiểm tra storage, persistence, backup và khả năng di chuyển dữ liệu.
6. Xác định health check, rollout, retry, disruption và graceful shutdown.
7. Kiểm tra autoscaling, scale-to-zero, cold start và quota.
8. Thiết kế IAM, workload identity, secrets, audit và network isolation.
9. Kiểm tra logs, metrics, traces, alerting và khả năng điều tra.
10. Tính TCO gồm compute, idle capacity, network, storage, telemetry và nhân lực.
11. Ghi nhận các API/dịch vụ đặc thù tạo phụ thuộc nhà cung cấp.
12. Xác định phương án export dữ liệu, migration và rollback.

## Nguyên tắc lựa chọn

- Chọn Kubernetes khi cần API điều phối phong phú, scheduling chi tiết, CRD/operator hoặc governance đa nhóm.
- Chọn managed Kubernetes khi cần Kubernetes API nhưng muốn nhà cung cấp vận hành một phần control plane.
- Chọn managed container service khi abstraction của nhà cung cấp đáp ứng đủ workload và tổ chức muốn giảm công việc quản lý cluster.
- Chọn serverless container khi workload phù hợp với mô hình request/event-driven, giới hạn runtime và scale theo nhu cầu.
- Đánh giá trách nhiệm thực tế theo từng dịch vụ và từng chế độ, không dựa vào chữ managed trong tên.
- So sánh TCO và khả năng vận hành, không chỉ so giá compute.
- Kiểm tra network, storage, security, observability và khả năng phục hồi bằng workload đại diện.
- Ghi nhận lock-in có chủ đích và kế hoạch di chuyển nếu điều kiện kinh doanh thay đổi.

Nền tảng điều phối cung cấp quyền kiểm soát sâu đối với cách workload được khai báo, lập lịch, kết nối, lưu trữ và phục hồi. Dịch vụ container được quản lý đưa ra abstraction cao hơn và nhận thêm trách nhiệm vận hành từ nhà cung cấp. Lựa chọn phù hợp phụ thuộc vào yêu cầu workload, năng lực platform engineering, mức kiểm soát cần thiết, chi phí tổng thể và giới hạn dịch vụ. Khi các tiêu chí này được kiểm chứng bằng workload thực tế, tổ chức có thể chọn đúng mức trừu tượng cho từng loại ứng dụng và vận hành nhất quán theo vòng đời của chúng.
