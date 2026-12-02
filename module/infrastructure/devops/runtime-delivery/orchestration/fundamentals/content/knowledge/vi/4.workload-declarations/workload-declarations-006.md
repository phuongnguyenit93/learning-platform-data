# Xác định phạm vi tài nguyên theo nhóm, dự án hoặc namespace

## Vì sao cần chia phạm vi tài nguyên?

Một cluster Kubernetes có thể phục vụ nhiều nhóm phát triển, nhiều sản phẩm và nhiều môi trường. Nếu tất cả workload cùng được triển khai trong một phạm vi chung, việc kiểm soát ai được phép thay đổi tài nguyên nào, nhóm nào được dùng bao nhiêu CPU và bộ nhớ, hay chi phí phát sinh thuộc về dự án nào sẽ trở nên khó khăn.

Kubernetes cung cấp **Namespace** để chia các tài nguyên namespaced thành những phạm vi logic. Trong thực tế, tổ chức thường ánh xạ một namespace hoặc một nhóm namespace vào team, dự án, ứng dụng hoặc môi trường như development, staging và production. Sau đó, họ kết hợp namespace với **ResourceQuota**, **LimitRange**, RBAC và các chính sách khác để quản lý mức sử dụng tài nguyên và quyền truy cập.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, việc xác định phạm vi theo nhóm, dự án hoặc namespace giúp người học hiểu cách đặt workload vào đúng miền quản lý, giới hạn mức tiêu thụ và duy trì cluster dùng chung có trật tự.

## Namespace là phạm vi logic trong Kubernetes

Namespace tạo ra phạm vi tên cho nhiều loại đối tượng Kubernetes. Ví dụ, hai namespace khác nhau có thể cùng có một Deployment tên là **api** mà không xung đột:

- Namespace **payments-dev** có Deployment **api** cho môi trường phát triển.
- Namespace **payments-prod** có Deployment **api** phục vụ production.

Một số tài nguyên thường được tạo trong namespace gồm Pod, Deployment, ReplicaSet, Service, ConfigMap, Secret, Job, PersistentVolumeClaim, Role và RoleBinding. Khi thao tác với những tài nguyên này, người vận hành có thể chỉ định namespace bằng tùy chọn **-n** hoặc **--namespace**.

Không phải mọi tài nguyên Kubernetes đều thuộc namespace. Node, Namespace, PersistentVolume, StorageClass, CustomResourceDefinition, ClusterRole và ClusterRoleBinding là những ví dụ về tài nguyên cấp cluster. ResourceQuota trong một namespace không giới hạn trực tiếp số node hoặc các tài nguyên cấp cluster này.

~~~mermaid
flowchart TB
    Cluster[Cluster Kubernetes]
    Cluster --> NS1[Namespace: payments-dev]
    Cluster --> NS2[Namespace: payments-prod]
    Cluster --> NS3[Namespace: analytics]
    NS1 --> W1[Deployment / Pod / Service]
    NS1 --> Q1[ResourceQuota và LimitRange]
    NS2 --> W2[Deployment / Pod / Service]
    NS2 --> Q2[ResourceQuota và LimitRange]
    NS3 --> W3[Job / Pod / PVC]
    NS3 --> Q3[ResourceQuota và LimitRange]
    Cluster --> Shared[Tài nguyên cấp cluster<br/>Node / StorageClass / ClusterRole]
~~~

Namespace giúp tổ chức và quản lý tài nguyên theo phạm vi. Nó không tự tạo ra một cluster vật lý riêng, không chia CPU hay bộ nhớ thành phần cứng riêng, và không tự bảo đảm cách ly bảo mật hoàn chỉnh giữa các nhóm.

## Ánh xạ nhóm, dự án và môi trường vào namespace

Kubernetes tiêu chuẩn không có đối tượng Project hoặc Team dùng chung cho mọi tổ chức. Namespace là cơ chế gốc thường được nền tảng nội bộ sử dụng để đại diện cho một phạm vi quản lý. Một số nền tảng phân phối Kubernetes có khái niệm Project riêng, nhưng cách triển khai đó phụ thuộc nền tảng.

Có nhiều cách tổ chức namespace. Ví dụ, một dự án thanh toán có thể dùng một namespace cho toàn bộ vòng đời hoặc tách theo môi trường:

| Cách tổ chức | Ví dụ | Phù hợp khi |
| --- | --- | --- |
| Một namespace cho mỗi dự án | **payments** | Dự án có cùng nhóm vận hành, chính sách và mức độ tin cậy |
| Một namespace cho mỗi dự án và môi trường | **payments-dev**, **payments-staging**, **payments-prod** | Các môi trường cần quyền, quota, cấu hình hoặc vòng đời khác nhau |
| Một namespace cho mỗi nhóm và môi trường | **team-a-dev**, **team-a-prod** | Nhóm sở hữu nhiều ứng dụng và chia sẻ chính sách quản trị |
| Namespace dùng chung theo chức năng | **observability**, **platform-tools** | Các thành phần nền tảng được quản lý tập trung |

Không có một cách đặt namespace đúng cho mọi cluster. Khi chọn ranh giới, hãy xem xét quyền sở hữu, mức độ tin cậy, chính sách tài nguyên, vòng đời triển khai và nhu cầu vận hành. Tách production khỏi development thường hữu ích vì quyền truy cập, độ ưu tiên và mức tài nguyên của hai môi trường khác nhau. Ngược lại, tạo namespace riêng cho từng Pod hoặc từng lần chạy ngắn có thể làm tăng chi phí quản trị mà không mang lại lợi ích tương xứng.

Có thể dùng nhãn để ghi thêm thông tin tổ chức:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-prod
  labels:
    team: payments
    project: payments-platform
    environment: production
    cost-center: finance-042
~~~

Nhãn như **team**, **project**, **environment** và **cost-center** hỗ trợ tìm kiếm, báo cáo chi phí và áp dụng chính sách tự động. Nhãn không tự tạo quota, không cấp quyền và cũng không tự ngăn lưu lượng mạng. Các cơ chế tương ứng phải được cấu hình riêng.

Namespace trong Kubernetes là một cấu trúc phẳng. Nếu tổ chức có phân cấp công ty → khối → dự án → môi trường, Kubernetes không tự động kế thừa quota hoặc quyền từ namespace cha vì không có quan hệ cha-con gốc giữa các namespace. Nền tảng có thể mô hình hóa phân cấp bằng nhãn, quy ước tên, công cụ quản lý hoặc extension chuyên dụng. Khi cần giới hạn ngân sách tổng cho một dự án trải trên nhiều namespace, cần có cơ chế quản trị cấp cao hơn để cộng gộp và áp chính sách cho từng namespace.

## ResourceQuota: giới hạn tổng mức sử dụng trong namespace

**ResourceQuota** đặt giới hạn tổng hợp cho tài nguyên được tính trong một namespace. Khi một người dùng hoặc controller tạo hay cập nhật đối tượng làm vượt quota, API server có thể từ chối yêu cầu. Cơ chế này giúp tránh việc một nhóm tạo quá nhiều Pod, yêu cầu quá nhiều CPU hoặc bộ nhớ, hay sử dụng quá nhiều dung lượng lưu trữ trong cluster dùng chung.

ResourceQuota có thể quản lý hai nhóm chính:

- **Quota tài nguyên tính toán:** tổng requests và limits của CPU, bộ nhớ; số Pod; và một số tài nguyên tính toán khác.
- **Quota số lượng đối tượng và lưu trữ:** số Service, ConfigMap, Secret, PVC, số đối tượng theo loại API, và tổng dung lượng lưu trữ yêu cầu qua PVC.

Ví dụ, namespace production có thể được giới hạn tối đa 30 Pod, tổng CPU requests 12 core, tổng bộ nhớ requests 24 GiB, tổng CPU limits 24 core, tổng bộ nhớ limits 48 GiB và tổng dung lượng PVC yêu cầu 500 GiB.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: payments-prod-quota
  namespace: payments-prod
spec:
  hard:
    pods: "30"
    requests.cpu: "12"
    requests.memory: 24Gi
    limits.cpu: "24"
    limits.memory: 48Gi
    persistentvolumeclaims: "10"
    requests.storage: 500Gi
    services: "20"
    configmaps: "50"
    secrets: "60"
~~~

Trường **hard** định nghĩa ngưỡng tối đa. Kubernetes theo dõi lượng đã sử dụng trong trường **used** của trạng thái ResourceQuota. Quota chỉ có hiệu lực trong namespace chứa đối tượng ResourceQuota đó. Ví dụ, quota ở **payments-prod** không tự giới hạn tài nguyên trong **payments-dev**.

### Requests và limits được tính như thế nào?

CPU và bộ nhớ trong quota thường được tính qua tổng requests và limits của các container trong Pod. Requests thể hiện lượng tài nguyên mà workload yêu cầu để scheduler tính khả năng đặt Pod lên node. Limits đặt giới hạn sử dụng ở cấp container theo cơ chế của Kubernetes và runtime.

Cần phân biệt ba khái niệm:

- **ResourceQuota** giới hạn tổng mức tài nguyên được khai báo hoặc số đối tượng trong namespace.
- **LimitRange** đặt giá trị mặc định và giới hạn cho từng container, Pod hoặc PVC trong namespace.
- **Scheduler** kiểm tra node có đủ tài nguyên phù hợp để chạy Pod hay không.

Quota không tạo thêm CPU hoặc bộ nhớ và cũng không bảo đảm các node có thể đáp ứng mọi requests được phép. Một namespace có thể còn quota nhưng Pod vẫn Pending vì không node nào đủ tài nguyên hoặc không thỏa ràng buộc scheduling. Ngược lại, cluster có thể còn tài nguyên vật lý nhưng một namespace đã hết quota nên yêu cầu tạo Pod mới bị từ chối.

Khi ResourceQuota quy định **requests.cpu** hoặc **requests.memory**, các container mới cần khai báo requests tương ứng để API server có thể tính mức sử dụng. Tương tự, khi quota quy định **limits.cpu** hoặc **limits.memory**, container cần khai báo limits tương ứng. LimitRange có thể cung cấp giá trị mặc định để người tạo Pod không phải lặp lại cấu hình ở mọi manifest.

### Quota cho số lượng đối tượng

Ngoài CPU và bộ nhớ, quota số lượng giúp kiểm soát việc tạo quá nhiều đối tượng. Ví dụ, giới hạn số Pod giảm nguy cơ một nhóm vô tình tạo hàng nghìn Pod; giới hạn PVC và requests.storage giúp kiểm soát số yêu cầu cấp phát lưu trữ.

Có thể giới hạn số đối tượng theo tên tài nguyên:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: object-count-quota
  namespace: payments-dev
spec:
  hard:
    count/jobs.batch: "40"
    count/cronjobs.batch: "10"
    count/deployments.apps: "25"
    count/services: "30"
    count/secrets: "80"
~~~

Tên tài nguyên trong quota số lượng dùng dạng API resource tương ứng. Trước khi áp dụng, cần xác nhận API resource có trong cluster và cú pháp phù hợp với phiên bản Kubernetes đang vận hành.

## LimitRange: đặt mặc định và giới hạn cho từng workload

ResourceQuota kiểm soát tổng mức sử dụng của namespace. Tuy nhiên, nếu không có quy tắc cho từng container, một Pod có thể khai báo requests quá thấp, limits quá cao hoặc thiếu giá trị tài nguyên cần thiết. **LimitRange** bổ sung lớp kiểm soát ở cấp từng đối tượng.

LimitRange có thể:

- Đặt requests và limits mặc định khi manifest không khai báo.
- Đặt giá trị nhỏ nhất và lớn nhất cho CPU hoặc bộ nhớ.
- Giới hạn tỷ lệ giữa limit và request.
- Đặt khoảng dung lượng cho PVC trong namespace.

Ví dụ sau áp dụng cho container trong namespace **payments-dev**:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: payments-dev
spec:
  limits:
    - type: Container
      default:
        cpu: "500m"
        memory: 512Mi
      defaultRequest:
        cpu: "100m"
        memory: 128Mi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "2"
        memory: 2Gi
      maxLimitRequestRatio:
        cpu: "4"
        memory: "2"
~~~

Với cấu hình này, container không khai báo tài nguyên sẽ nhận requests và limits mặc định. Container khai báo giá trị thấp hơn min, cao hơn max hoặc có tỷ lệ limit/request vượt ngưỡng sẽ bị từ chối khi admission kiểm tra. Cần thiết kế giá trị mặc định phù hợp với đặc tính workload; một mức mặc định quá cao có thể làm namespace nhanh hết quota hoặc khiến scheduler khó tìm node phù hợp.

LimitRange không phải cơ chế autoscaling và không điều chỉnh tài nguyên theo tải. Nó kiểm tra và áp dụng chính sách khi đối tượng được tạo hoặc cập nhật.

## Kết hợp ResourceQuota và LimitRange

Hai cơ chế giải quyết hai cấp độ khác nhau. ResourceQuota trả lời câu hỏi “Tổng cộng namespace được dùng bao nhiêu?”. LimitRange trả lời câu hỏi “Một container, Pod hoặc PVC được phép yêu cầu bao nhiêu và mặc định là bao nhiêu?”.

Ví dụ, nhóm nền tảng đặt ResourceQuota cho **payments-dev** tối đa 8 CPU requests và 16 GiB bộ nhớ requests. LimitRange đặt mỗi container mặc định 100m CPU và 128Mi bộ nhớ, tối đa 2 CPU và 2Gi bộ nhớ. Khi đó:

1. Manifest tạo container không khai báo requests/limits có thể được điền giá trị mặc định từ LimitRange.
2. API server kiểm tra giới hạn tối thiểu, tối đa và tỷ lệ của LimitRange.
3. API server kiểm tra tổng requests/limits của namespace có vượt ResourceQuota hay không.
4. Nếu vượt một trong các chính sách, yêu cầu tạo hoặc cập nhật đối tượng bị từ chối và trả về thông báo lỗi.
5. Nếu được chấp nhận, scheduler vẫn phải tìm node đáp ứng requests và các ràng buộc scheduling.

Sơ đồ dưới đây minh họa vị trí của các chính sách trong luồng tạo workload:

~~~mermaid
flowchart TD
    Manifest[Manifest tạo Pod / workload] --> API[API server]
    API --> Auth[Xác thực và phân quyền]
    Auth --> Admission[Admission và kiểm tra chính sách]
    Admission --> LR[LimitRange<br/>mặc định và min/max]
    LR --> RQ[ResourceQuota<br/>tổng mức sử dụng namespace]
    RQ -->|Hợp lệ| Store[(Lưu đối tượng)]
    RQ -->|Vượt giới hạn| Reject[Từ chối yêu cầu]
    Store --> Controller[Controller tạo Pod]
    Controller --> Scheduler[Scheduler chọn node]
~~~

Thứ tự thực thi chi tiết của admission plugin có thể phụ thuộc cấu hình cluster. Sơ đồ tập trung vào vai trò của các chính sách: đối tượng phải qua kiểm tra admission và quota trước khi được chấp nhận, sau đó controller và scheduler mới tiếp tục xử lý workload.

## RBAC: xác định nhóm nào được quản lý namespace nào

Quota giới hạn mức sử dụng, nhưng không xác định ai được phép tạo hoặc xóa tài nguyên. Kubernetes dùng **Role**, **RoleBinding**, **ClusterRole** và **ClusterRoleBinding** để kiểm soát quyền truy cập API.

Role định nghĩa tập hành động được phép trong một namespace, chẳng hạn xem Pod, tạo Deployment hoặc đọc log. RoleBinding gắn Role hoặc ClusterRole với user, group hoặc ServiceAccount trong một namespace. Vì vậy, một RoleBinding trong **payments-dev** chỉ cấp quyền trong phạm vi namespace đó. Quyền cluster-wide cần cơ chế khác và phải được cấp thận trọng.

Ví dụ, gắn một ClusterRole có sẵn tên **view** cho nhóm **payments-developers** trong namespace **payments-dev**:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payments-developers-view
  namespace: payments-dev
subjects:
  - kind: Group
    name: payments-developers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: view
  apiGroup: rbac.authorization.k8s.io
~~~

Quyền **view** phù hợp cho nhu cầu quan sát thông thường nhưng không cho phép sửa workload. Nếu nhóm cần triển khai, nền tảng có thể tạo Role với đúng quyền cần thiết hoặc cấp quyền thông qua quy trình CI/CD. Không nên cấp quyền quản trị toàn cluster chỉ để một nhóm có thể quản lý ứng dụng trong namespace của mình.

Cần kiểm tra quyền bằng lệnh **kubectl auth can-i** với danh tính phù hợp. Ví dụ:

~~~bash
kubectl auth can-i create deployments -n payments-dev
kubectl auth can-i delete pods -n payments-prod
kubectl get rolebindings -n payments-dev
kubectl describe rolebinding payments-developers-view -n payments-dev
~~~

## Namespace không tự tạo ra ranh giới bảo mật hoàn chỉnh

Namespace hữu ích để phân chia tên, quota và phạm vi của RoleBinding, nhưng không thay thế mọi lớp bảo mật. Các nhóm dùng chung cluster vẫn cần cấu hình quyền truy cập, mạng, danh tính workload và chính sách admission phù hợp.

Một mô hình quản trị thường kết hợp:

- **RBAC** giới hạn ai được đọc hoặc thay đổi tài nguyên qua Kubernetes API.
- **NetworkPolicy** giới hạn Pod nào có thể giao tiếp với Pod hoặc endpoint khác, nếu plugin mạng hỗ trợ chính sách này.
- **Pod Security Admission** hoặc admission policy kiểm soát cấu hình Pod, ví dụ quyền đặc biệt, host namespace hoặc đặc quyền container.
- **Secret management** kiểm soát quyền đọc thông tin nhạy cảm và cách mã hóa dữ liệu lưu trữ.
- **ResourceQuota và LimitRange** kiểm soát mức tiêu thụ và cấu hình tài nguyên.

Một namespace có thể được truy cập bởi nhiều nhóm nếu RoleBinding cấp quyền cho họ; ngược lại, một nhóm có thể được cấp quyền trên nhiều namespace. Vì vậy, ranh giới tổ chức và quyền thực tế cần được thể hiện bằng policy rõ ràng thay vì chỉ dựa vào tên namespace.

## Theo dõi quota và điều tra lỗi vượt giới hạn

Người vận hành có thể xem ResourceQuota và LimitRange bằng các lệnh:

~~~bash
kubectl get namespaces
kubectl get resourcequota -n payments-dev
kubectl describe resourcequota -n payments-dev
kubectl get limitrange -n payments-dev
kubectl describe limitrange -n payments-dev
kubectl get pods -n payments-dev
kubectl describe pod <pod-name> -n payments-dev
~~~

Khi yêu cầu tạo Pod bị từ chối do quota, thông báo thường chỉ rõ tài nguyên nào vượt giới hạn, lượng đang dùng và mức hard được cấu hình. Ví dụ, nếu quota requests.cpu là 8 CPU và mức đã dùng là 7.8 CPU, một Pod mới yêu cầu thêm 500m CPU sẽ vượt quota. Người vận hành có thể xem lại requests, giảm replica không cần thiết, xóa đối tượng đã hết vòng đời hoặc đề nghị điều chỉnh quota qua quy trình quản trị.

Không nên giải quyết lỗi bằng cách tùy tiện tăng quota. Trước tiên cần xác định mức dùng đến từ workload nào, có phải do cấu hình requests quá lớn, autoscaling tăng replica, Job chạy đồng thời hay tài nguyên cũ chưa được dọn dẹp. Sau đó đối chiếu với năng lực cluster và ngân sách của nhóm.

Một số dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Tạo Pod bị từ chối với thông báo vượt quota | Tổng requests, limits hoặc số Pod vượt mức hard | Xem ResourceQuota, mức used và cấu hình tài nguyên của workload |
| Pod Pending dù namespace còn quota | Node không đủ tài nguyên hoặc ràng buộc scheduling không thỏa | Xem event, requests, node affinity, taints và tình trạng node |
| Container bị từ chối do LimitRange | Requests/limits thiếu giá trị bắt buộc, thấp hơn min, cao hơn max hoặc sai tỷ lệ | Kiểm tra LimitRange và khai báo tài nguyên của container |
| Tạo PVC bị từ chối | Hết quota số PVC hoặc tổng requests.storage vượt ngưỡng | Kiểm tra quota lưu trữ, PVC hiện có và StorageClass |
| Một nhóm không thể xem hoặc cập nhật tài nguyên | RBAC không cấp hành động cần thiết trong namespace | Kiểm tra RoleBinding và dùng kubectl auth can-i |

## Ví dụ quản lý nhiều nhóm trong một cluster

Giả sử cluster của công ty phục vụ ba nhóm: Payments, Analytics và Platform. Nhóm Platform vận hành control plane, node, hệ thống giám sát và các dịch vụ dùng chung. Payments có hai môi trường dev và prod; Analytics chạy các Job xử lý dữ liệu theo lịch.

Một cách tổ chức có thể là:

| Nhóm hoặc dự án | Namespace | Chính sách minh họa |
| --- | --- | --- |
| Payments development | **payments-dev** | Quota vừa phải, cho phép nhóm phát triển tạo workload và thử nghiệm |
| Payments production | **payments-prod** | Quota được lập kế hoạch, quyền ghi hạn chế, rollout qua CI/CD |
| Analytics | **analytics** | Quota kiểm soát số Pod và CPU/memory để Job không chiếm hết cluster |
| Platform | **observability**, **platform-tools** | Quyền quản trị do nhóm nền tảng kiểm soát, có quota riêng cho agent và dịch vụ dùng chung |

Nền tảng gắn nhãn team, project và environment cho từng namespace; tạo ResourceQuota và LimitRange phù hợp; thiết lập RoleBinding cho từng nhóm; đồng thời áp NetworkPolicy và chính sách Pod theo yêu cầu bảo mật. Dashboard có thể tổng hợp mức quota và mức sử dụng thực tế theo namespace, sau đó nhóm theo nhãn để báo cáo cho dự án hoặc trung tâm chi phí.

Nếu Payments cần ngân sách tổng cho cả dev và prod, hai ResourceQuota riêng không tự cộng thành một quota cha. Hệ thống quản trị cần theo dõi tổng mức dùng của cả hai namespace và điều chỉnh từng quota khi ngân sách thay đổi. Đây là điểm quan trọng khi chuyển từ cách nghĩ “một dự án có một ngân sách” sang cách triển khai thực tế trên các namespace độc lập.

## Nguyên tắc lựa chọn phạm vi

Khi thiết kế phạm vi tài nguyên cho cluster dùng chung, nên bắt đầu từ cách tổ chức chịu trách nhiệm vận hành:

1. Xác định ai sở hữu ứng dụng và ai chịu trách nhiệm khi có sự cố.
2. Tách namespace khi quyền, môi trường, quota hoặc vòng đời cần được quản lý độc lập.
3. Dùng nhãn nhất quán để biểu diễn nhóm, dự án, môi trường và trung tâm chi phí.
4. Đặt ResourceQuota theo ngân sách và năng lực cluster; đặt LimitRange để chuẩn hóa yêu cầu của từng workload.
5. Cấp quyền qua RoleBinding trong từng namespace theo nguyên tắc tối thiểu.
6. Bổ sung NetworkPolicy và admission policy khi cần cách ly giao tiếp hoặc cấu hình workload.
7. Theo dõi mức sử dụng, cảnh báo khi gần hết quota và định kỳ rà soát các namespace không còn được sử dụng.

Namespace tạo ra ranh giới quản lý logic; ResourceQuota và LimitRange đặt quy tắc sử dụng tài nguyên; RBAC quyết định ai có thể thao tác; các chính sách mạng và bảo mật kiểm soát những rủi ro khác. Kết hợp đúng các cơ chế này giúp nhiều nhóm và dự án cùng sử dụng cluster mà vẫn có giới hạn, quyền sở hữu và khả năng quan sát rõ ràng.
