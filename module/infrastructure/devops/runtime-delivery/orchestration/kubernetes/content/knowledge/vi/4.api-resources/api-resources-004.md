# Định danh name, namespace, UID cùng vòng đời một đối tượng

Trong Kubernetes, một Deployment tên **web**, một Service tên **web** và một Pod tên **web** có thể là ba tài nguyên hoàn toàn khác nhau. Hai ConfigMap cùng tên **settings** có thể cùng tồn tại ở hai namespace, nhưng khi xóa rồi tạo lại một ConfigMap tên **settings** trong cùng namespace, Kubernetes sẽ cấp **UID mới**. Ba trường **metadata.name**, **metadata.namespace** và **metadata.uid** giúp trả lời ba câu hỏi khác nhau: *tài nguyên được gọi là gì*, *nó thuộc phạm vi nào*, và *đây chính xác là lần tồn tại nào của đối tượng*.

Đây là kiến thức nền của chương **API và đối tượng** thuộc module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Khi triển khai Pod, Deployment và Service, hoặc theo dõi networking, lưu trữ, scheduling, RBAC và autoscaling, bạn cần xác định đúng đối tượng mà API server, controller và kubelet đang xử lý. Bài học đặt trọng tâm vào nguyên tắc **desired state** và thao tác vận hành an toàn: một lệnh ghi thành công chưa chắc workload đã Ready; một tên tài nguyên trông quen thuộc chưa chắc còn đại diện cho chính đối tượng trước đó.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **name**, **namespace**, **UID** và cách chúng phối hợp để xác định một Kubernetes API object.
- Nhận biết tài nguyên **namespaced** và **cluster-scoped**; truy cập đúng tài nguyên bằng namespace và loại đối tượng.
- Giải thích vai trò của **generateName**, **creationTimestamp**, **resourceVersion**, **generation**, **deletionTimestamp**.
- Mô tả vòng đời tạo, đọc, cập nhật, đối soát, yêu cầu xóa và xóa hẳn một đối tượng.
- Hiểu vì sao **finalizers** có thể khiến đối tượng còn ở trạng thái Terminating và **ownerReferences** liên quan đến garbage collection.
- Dùng **kubectl** để kiểm chứng UID giữ nguyên sau cập nhật nhưng thay đổi khi xóa và tạo lại đối tượng.
- Phân tích một số sự cố thường gặp như nhầm namespace, xung đột cập nhật, Pod được tạo lại và đối tượng không xóa xong.

## 2. Kubernetes object là gì?

Kubernetes biểu diễn trạng thái cluster bằng các **API object**. Một object được gửi tới Kubernetes API thường có các phần:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: staging
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27.5
~~~

| Thành phần | Vai trò |
| --- | --- |
| **apiVersion** | Phiên bản và nhóm API của đối tượng, ví dụ **apps/v1** |
| **kind** | Loại đối tượng, ví dụ **Deployment**, **Pod**, **Service** |
| **metadata.name** | Tên dùng để gọi đối tượng trong phạm vi loại tài nguyên và namespace tương ứng |
| **metadata.namespace** | Namespace sở hữu tài nguyên nếu loại tài nguyên có phạm vi namespace |
| **metadata.uid** | Mã định danh do hệ thống cấp cho **lần tồn tại cụ thể** của đối tượng |
| **metadata.labels** | Nhãn phục vụ lựa chọn, nhóm và tổ chức tài nguyên |
| **spec** | Trạng thái mong muốn, nếu loại đối tượng có spec |
| **status** | Trạng thái quan sát được, nếu loại đối tượng có status |

**Không phải mọi đối tượng đều có đủ spec/status.** Chẳng hạn ConfigMap dùng **data** để lưu cấu hình và không có spec như Deployment. Tương tự, các metadata do server quản lý, như UID và creationTimestamp, thường xuất hiện sau khi đối tượng được tạo thành công.

Một đối tượng Kubernetes không đồng nghĩa một tiến trình hoặc container. Một Deployment là đối tượng API mô tả cấu hình workload, trong khi controller sẽ tạo ReplicaSet, và ReplicaSet controller tạo Pod; kubelet mới quản lý container thực tế.

## 3. metadata.name: tên dễ đọc, duy nhất trong đúng phạm vi

**metadata.name** là tên một đối tượng trong Kubernetes API. Ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: application-config
  namespace: staging
data:
  logLevel: info
~~~

Trong namespace **staging**, Kubernetes không cho tạo thêm một ConfigMap thứ hai cũng tên **application-config** khi ConfigMap thứ nhất còn tồn tại. Tuy nhiên, vẫn có thể có:

- ConfigMap **application-config** ở namespace **production**.
- Secret **application-config** trong namespace **staging**.
- Service **application-config** trong namespace **staging**.

Điều này xảy ra vì tính duy nhất của tên được xét **trong phạm vi loại tài nguyên/API resource và namespace tương ứng**. Tên đơn lẻ không thể xác định chính xác đối tượng nếu chưa biết loại tài nguyên và phạm vi.

### 3.1. Tên không phải danh tính vĩnh viễn

Kubernetes cho phép dùng lại tên **sau khi đối tượng cũ được xóa hoàn toàn**. Ví dụ:

~~~text
10:00  ConfigMap staging/application-config tồn tại, UID = A
10:05  Xóa ConfigMap có UID = A
10:06  Tạo ConfigMap cùng tên staging/application-config, UID = B
~~~

Tên và namespace không đổi, nhưng **A và B là hai đối tượng khác nhau**. Vì vậy, một hệ thống theo dõi đối tượng trong thời gian dài, một controller hoặc một công cụ audit cần đối chiếu UID nếu muốn khẳng định đang nói về đúng lần tồn tại.

Nếu thao tác tạo mới đụng tên đối tượng đang tồn tại, API thường trả lỗi **AlreadyExists**. Nếu tài nguyên cũ đang trong quá trình xóa nhưng chưa biến mất khỏi API, tên đó vẫn chưa được giải phóng để tạo đối tượng mới.

### 3.2. Quy tắc đặt tên

Kubernetes áp dụng các quy tắc đặt tên dựa trên chuẩn DNS cho nhiều tài nguyên, nhưng yêu cầu cụ thể có thể khác nhau giữa các kind. Tên thường dùng chữ thường, số, dấu gạch ngang và trong một số loại cho phép dấu chấm; Service và Pod có thể có những ràng buộc khác nhau. Không nên mặc định mọi resource đều có cùng độ dài và bộ ký tự hợp lệ.

Ví dụ tên dễ đọc:

~~~text
web
web-api
orders-worker
application-config
~~~

Nên chọn tên ổn định, phản ánh vai trò ứng dụng; dùng **labels** để biểu diễn phiên bản, môi trường hoặc thuộc tính thay đổi theo thời gian. Không nhồi trạng thái tạm thời vào tên nếu không có nhu cầu vận hành rõ ràng.

### 3.3. generateName: để API server tạo tên

Trường **metadata.generateName** cho phép khai báo tiền tố thay vì đặt tên cố định:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  generateName: temporary-config-
  namespace: staging
data:
  mode: test
~~~

Khi gửi yêu cầu **CREATE**, API server tạo tên duy nhất với tiền tố này, ví dụ **temporary-config-xxxxx**. Cách làm phù hợp với những đối tượng cần nhiều bản độc lập, chẳng hạn Job chạy theo phiên hoặc Pod do controller tạo.

Không dùng **kubectl apply** làm quy trình quản lý lâu dài cho manifest chỉ có generateName; apply cần nhận diện đối tượng cụ thể để đối soát các lần cập nhật tiếp theo. Với mẫu này, dùng **kubectl create -f** rồi ghi lại tên do server trả về. Không dựa vào một hậu tố được đoán trước.

## 4. metadata.namespace: ranh giới đặt tên và quản trị

**Namespace** là phạm vi logic để tổ chức nhiều tài nguyên Kubernetes trong cùng một cluster. Với tài nguyên có namespace, cùng một tên có thể tồn tại ở nhiều namespace:

~~~text
ConfigMap staging/application-config
ConfigMap production/application-config
Service   staging/web
Service   production/web
~~~

Namespace hữu ích cho việc tách môi trường, nhóm ứng dụng, quyền RBAC, ResourceQuota và các chính sách theo phạm vi. Tuy nhiên, **namespace tự nó không bảo đảm cô lập mạng hoặc bảo mật tuyệt đối**. Muốn giới hạn traffic cần cấu hình networking/NetworkPolicy phù hợp; muốn hạn chế thao tác API cần cấp RBAC chính xác.

### 4.1. Namespaced và cluster-scoped

| Phạm vi | Ví dụ | Cách xác định |
| --- | --- | --- |
| **Namespaced** | Pod, Deployment, Service, ConfigMap, Secret, Job, Role, RoleBinding | Loại resource + namespace + name |
| **Cluster-scoped** | Node, Namespace, PersistentVolume, ClusterRole, ClusterRoleBinding | Loại resource + name, không có namespace |

Một **Namespace** cũng là đối tượng cluster-scoped. Không có cơ chế namespace lồng nhau trong API Kubernetes tiêu chuẩn: không có đường dẫn kiểu **department/team/application** được Kubernetes hiểu là ba cấp namespace.

Có thể hỏi trực tiếp API server loại resource nào thuộc namespace:

~~~bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
~~~

Phạm vi của **CustomResourceDefinition (CRD)** được chọn khi định nghĩa resource: custom resource có thể là Namespaced hoặc Cluster-scoped. Không suy đoán từ tên kind.

### 4.2. Namespace mặc định và lựa chọn context

Các lệnh sau có ý nghĩa khác nhau:

~~~bash
kubectl get configmaps
kubectl -n staging get configmaps
kubectl -n production get configmaps
kubectl get configmaps --all-namespaces
~~~

Lệnh đầu dùng namespace trong context hiện tại, hoặc **default** nếu context không chỉ định namespace. Đừng mặc định rằng shell đang trỏ vào production hay staging chỉ dựa vào thư mục hiện hành.

Kiểm tra trước khi thay đổi:

~~~bash
kubectl config current-context
kubectl config view --minify
kubectl auth can-i update configmaps -n staging
~~~

Nếu manifest chỉ định **metadata.namespace: staging** nhưng lệnh lại hướng tới namespace khác, tùy thao tác kubectl có thể báo xung đột namespace. Nên ghi namespace rõ trong manifest hoặc nhất quán dùng **-n**; tránh pha trộn hai nguồn chỉ định khác nhau.

### 4.3. Namespace trong API URL

Với một Deployment tên **web** trong namespace **staging**, đường dẫn API tương ứng là:

~~~text
GET /apis/apps/v1/namespaces/staging/deployments/web
~~~

Trong khi đó, Node tên **worker-1** là tài nguyên cluster-scoped:

~~~text
GET /api/v1/nodes/worker-1
~~~

Những đường dẫn này cho thấy **namespace là một thành phần của đường dẫn resource** khi API resource có namespace. Việc đổi namespace cho một đối tượng đang tồn tại không phải thao tác sửa metadata thông thường; cách thực tế là tạo đối tượng ở namespace đích và quản lý việc chuyển workload, dữ liệu và truy cập.

## 5. metadata.uid: danh tính của lần tồn tại

**UID (Unique Identifier)** được API server cấp khi tạo đối tượng. Trong vòng đời của **cùng một đối tượng**, UID giữ nguyên qua các lần cập nhật. Nếu xóa hẳn rồi tạo một đối tượng khác có cùng kind, namespace và name, đối tượng mới có **UID khác**.

Ví dụ đầu ra rút gọn của lệnh GET:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: application-config
  namespace: staging
  uid: 5a47a244-1fc7-4d5f-9a8b-19a3f398bce6
  creationTimestamp: "2026-11-29T01:00:00Z"
  resourceVersion: "10452"
data:
  logLevel: info
~~~

UID trong đoạn YAML chỉ để minh họa. **Không khai báo UID tùy ý khi tạo đối tượng mới**; hãy để Kubernetes gán.

| Thuộc tính | Khi cập nhật cùng object | Sau khi xóa hẳn rồi tạo lại cùng tên |
| --- | --- | --- |
| **metadata.name** | Giữ nguyên | Có thể dùng lại tên cũ |
| **metadata.namespace** | Giữ nguyên đối với namespaced object | Có thể dùng cùng namespace |
| **metadata.uid** | **Giữ nguyên** | **UID mới** |
| **metadata.creationTimestamp** | Giữ nguyên | Thời điểm tạo mới |
| **metadata.resourceVersion** | Thay đổi khi trạng thái lưu trữ thay đổi | Được cấp cho đối tượng mới; không coi là mã định danh |
| **metadata.generation** | Có thể tăng khi thay đổi desired state, tùy kind | Bắt đầu lại theo semantics của resource |

### 5.1. UID giải quyết vấn đề trùng tên theo thời gian

Giả sử một controller nhận sự kiện rằng Pod **web-abc** đã bị xóa. Sau đó một Pod khác được tạo với cùng tên. Nếu controller chỉ lưu chuỗi **namespace/name**, nó có thể nhầm sự kiện cũ với Pod hiện tại. **UID** cho phép phân biệt hai lần tồn tại.

Một số cơ chế cũng sử dụng UID để ràng buộc danh tính:

- **ownerReferences** xác định owner theo loại, tên và UID; garbage collector dùng quan hệ owner/dependent để dọn tài nguyên.
- Hệ thống audit hoặc công cụ giám sát có thể lưu UID để theo dõi chính xác đối tượng qua các sự kiện.
- Khi Pod được controller tạo thay thế, Pod mới có UID khác dù vẫn phục vụ cùng một ứng dụng hoặc selector.

### 5.2. Tên của Service và UID của Service không có cùng mục đích

Ứng dụng thường truy cập một Service qua tên DNS, chẳng hạn **web.staging.svc.cluster.local** trong cluster có DNS domain mặc định. Đây là cơ chế tra cứu theo tên Service và namespace. UID giúp hệ thống phân biệt đối tượng Service qua các lần tạo/xóa, nhưng không phải thành phần trong tên DNS này.

Tương tự, selector của Service thường dùng **labels** để tìm Pod backend. **Label không phải danh tính**: nhiều Pod có cùng label, và label có thể thay đổi.

## 6. Phân biệt UID, resourceVersion, generation và các metadata khác

Các trường metadata cùng nằm trong một object nhưng phục vụ các mục đích khác nhau:

| Trường | Ai tạo/quản lý chính | Ý nghĩa vận hành |
| --- | --- | --- |
| **name** | Người dùng/client hoặc server qua generateName | Cách gọi object trong phạm vi resource |
| **namespace** | Người dùng/client khi tạo namespaced resource | Phạm vi sở hữu object |
| **uid** | API server | Danh tính duy nhất của lần tồn tại |
| **creationTimestamp** | API server | Thời điểm object được tạo |
| **resourceVersion** | API server/hệ thống lưu trữ | Phiên bản dùng cho watch và điều kiện cập nhật đồng thời |
| **generation** | API server theo semantics từng loại resource | Thế hệ desired state; thường tăng khi **spec** đổi |
| **labels** | Client và controller | Chọn và nhóm object; không duy nhất |
| **annotations** | Client và controller | Metadata phụ trợ, không dùng làm khóa nhận dạng |
| **managedFields** | API server | Thông tin field manager và quyền sở hữu trường |
| **deletionTimestamp** | API server khi yêu cầu xóa ở trạng thái chờ | Cho biết quá trình xóa đã được yêu cầu và chưa hoàn tất |
| **finalizers** | Client/controller có quyền | Các khóa buộc hoàn thành bước dọn dẹp trước khi xóa hẳn |
| **ownerReferences** | Client/controller có quyền | Quan hệ owner/dependent phục vụ quản lý vòng đời |

### 6.1. resourceVersion không phải UID

**metadata.resourceVersion** phục vụ các luồng LIST/WATCH và **optimistic concurrency**. Khi hai client cố cập nhật một object dựa trên các trạng thái khác nhau, API có thể trả **409 Conflict** và yêu cầu xử lý lại dựa trên bản mới nhất.

Giá trị resourceVersion phải được xem là **opaque**: không tự cộng 1, không suy luận thứ tự tuyệt đối giữa các object và không dùng nó làm ID cho nghiệp vụ. Cùng một object có thể trải qua nhiều resourceVersion trong khi UID vẫn không đổi.

Ví dụ về logic cập nhật an toàn:

~~~text
Client A đọc ConfigMap với resourceVersion = R1
Client B đọc cùng ConfigMap với resourceVersion = R1
Client A cập nhật -> trạng thái mới, resourceVersion = R2
Client B cố cập nhật với tiền điều kiện R1 -> có thể gặp 409 Conflict
Client B đọc lại, hòa giải nội dung, rồi thử cập nhật thích hợp
~~~

**kubectl apply**, server-side apply, patch và replace có semantics về cập nhật khác nhau; khi nhiều hệ thống quản lý chung object, cần phân định trường sở hữu và xử lý conflict thay vì ghi đè bừa.

### 6.2. generation so với status.observedGeneration

Với resource có **spec**, **metadata.generation** thường tăng khi desired state thay đổi; controller có thể công bố **status.observedGeneration** để chỉ ra thế hệ đã xử lý.

Ví dụ Deployment:

~~~text
metadata.generation: 7
status.observedGeneration: 6
~~~

Điều này gợi ý controller chưa quan sát/xử lý đến generation mới nhất. Ngay cả khi hai giá trị bằng nhau, vẫn phải xem **status.conditions**, **availableReplicas**, **readyReplicas** và sự kiện để biết workload có đạt yêu cầu hay không.

Không nên trông đợi **generation** và **observedGeneration** xuất hiện trên mọi loại tài nguyên. ConfigMap không có spec/status theo mô hình Deployment; resourceVersion vẫn có thể thay đổi khi dữ liệu ConfigMap đổi, còn generation không phải chỉ báo tương đương để theo dõi các lần sửa ConfigMap.

## 7. Vòng đời một Kubernetes object

Vòng đời của object mô tả việc **API object được tạo, lưu, cập nhật và cuối cùng bị xóa**, không đồng nghĩa với trạng thái nội bộ của container. Một Pod có thể trải qua trạng thái Pending, Running, Succeeded hoặc Failed trong khi object Pod vẫn tồn tại với cùng UID.

~~~mermaid
flowchart TD
    A["Client gửi yêu cầu CREATE"] --> B["API server: authentication, authorization, admission, validation"]
    B --> C["Lưu object, cấp UID, creationTimestamp, resourceVersion"]
    C --> D["Object tồn tại, client/controller có thể GET/LIST/WATCH"]
    D --> E["PATCH / UPDATE theo quyền và kiểm tra hợp lệ"]
    E --> F["Lưu trạng thái mới; UID giữ nguyên"]
    F --> D
    D --> G["Client/controller yêu cầu DELETE"]
    G --> H{"Có thời gian chờ, finalizer hoặc phụ thuộc cần xử lý?"}
    H -->|Có| I["Object có thể còn tồn tại với deletionTimestamp"]
    I --> J["Thực hiện dọn dẹp; gỡ finalizer / hết thời gian chờ"]
    J --> K["Object bị loại khỏi API và storage"]
    H -->|Không| K
    K --> L["Tên có thể dùng lại; tạo mới nhận UID khác"]
~~~

Đây là sơ đồ khái niệm: khi không có chờ đợi, một đối tượng có thể biến mất nhanh mà người quan sát không kịp thấy **deletionTimestamp**.

### 7.1. Giai đoạn tạo (CREATE)

Khi client tạo object, API server xác thực, phân quyền và áp dụng các bước validation/admission phù hợp, kiểm tra tên có trùng không, sau đó lưu trạng thái trong etcd qua storage layer. Server cấp UID và các metadata nội bộ.

Ví dụ tạo ConfigMap:

~~~bash
kubectl -n staging create configmap application-config --from-literal=logLevel=info
~~~

Nếu ConfigMap cùng tên đã tồn tại trong namespace **staging**, yêu cầu CREATE sẽ không tự biến thành UPDATE. Hãy xác định mình muốn **tạo mới**, **cập nhật có kiểm soát** hay **khai báo desired state** bằng apply.

### 7.2. Giai đoạn tồn tại, đọc và đối soát

Object có thể được truy cập bằng **GET**, **LIST**, và quan sát qua **WATCH**. Controller đọc desired state, so với thực tế, rồi điều chỉnh các đối tượng liên quan.

Ví dụ Deployment **web** có **spec.replicas = 3** nhưng chỉ có hai Pod Ready: object Deployment vẫn tồn tại với cùng UID, còn controller tiếp tục đối soát. Những biến đổi của các Pod không nhất thiết làm thay đổi UID của Deployment.

~~~mermaid
sequenceDiagram
    participant U as kubectl / client
    participant API as kube-apiserver
    participant C as controller
    participant K as kubelet
    U->>API: CREATE Deployment "web"
    API-->>U: Deployment có UID D
    API-->>C: Watch thấy Deployment UID D
    C->>API: Tạo/điều chỉnh ReplicaSet và Pod
    API-->>K: Pod đã gán node
    K->>API: Cập nhật trạng thái Pod
    C->>API: Cập nhật status Deployment
    U->>API: PATCH spec.replicas
    API-->>U: Cùng Deployment UID D, resourceVersion mới
    API-->>C: Watch thấy thay đổi
    C->>API: Đối soát số Pod
~~~

### 7.3. Giai đoạn cập nhật (UPDATE/PATCH/APPLY)

Cập nhật một object đang tồn tại thường giữ nguyên **name**, **namespace**, **UID** và **creationTimestamp**. Những trường có thể thay đổi tùy loại resource: **labels**, **annotations**, **spec**, **data**, **status** hoặc các field được API cho phép.

Một số trường hoặc cấu trúc là **immutable**. Ví dụ không thể tùy tiện đổi name/namespace của một object đã tồn tại; nhiều field trong Pod và Deployment cũng có quy tắc riêng. Khi cần đổi một thuộc tính bất biến, có thể phải tạo đối tượng mới hoặc dùng cơ chế rollout được thiết kế cho loại resource đó.

Cẩn thận phân biệt:

- **Thay đổi đối tượng Deployment:** Deployment UID vẫn giữ nguyên nếu bạn cập nhật spec hợp lệ.
- **Rollout Pod template:** Controller có thể tạo ReplicaSet mới và Pod mới, mỗi object mới có UID riêng.
- **Container restart:** Container ID có thể đổi mà bản thân Pod object vẫn giữ nguyên UID.
- **Pod bị xóa rồi tái tạo bởi controller:** Pod thay thế có UID mới, dù labels và chức năng giống Pod cũ.

### 7.4. Giai đoạn xóa (DELETE)

Khi client yêu cầu DELETE, hệ thống không nhất thiết xóa object ngay. Với **grace period**, **finalizers** hoặc quy tắc garbage collection, object có thể còn hiển thị một thời gian với **metadata.deletionTimestamp**.

Sau khi những điều kiện cần thiết kết thúc và object được xóa khỏi API, tên mới có thể được sử dụng lại. Một lệnh xóa nhận phản hồi thành công có thể cho biết yêu cầu xóa đã được tiếp nhận, chứ chưa chắc mọi tài nguyên liên quan đã biến mất.

Ví dụ:

~~~bash
kubectl -n staging delete deployment web
kubectl -n staging get deployment web
~~~

Tùy chọn **--wait**, quy tắc propagation và trạng thái controller quyết định lệnh delete có đợi đến khi object biến mất hay trả về sau khi tiếp nhận yêu cầu. Xem kết quả GET/status thực tế để xác nhận thay vì suy diễn từ thông báo đầu tiên.

## 8. Finalizers: vì sao một object có thể mắc ở Terminating?

**Finalizer** là chuỗi tên khóa trong **metadata.finalizers** mà controller sử dụng để bảo đảm bước dọn dẹp được hoàn thành trước khi Kubernetes xóa hẳn object.

Ví dụ khái niệm:

~~~yaml
metadata:
  name: external-resource
  namespace: staging
  finalizers:
    - example.com/external-cleanup
~~~

Khóa **example.com/external-cleanup** chỉ là ví dụ; **không áp dụng nguyên mẫu này trên cluster** nếu không có controller được lập trình để xử lý và gỡ khóa đó.

Quy trình phổ biến:

1. Một controller thêm finalizer khi quản lý object có tài nguyên phụ thuộc.
2. Người dùng hoặc hệ thống yêu cầu DELETE object.
3. API server ghi **deletionTimestamp**, nhưng object chưa bị xóa khỏi storage khi còn finalizer.
4. Controller thấy yêu cầu xóa, dọn tài nguyên cần thiết rồi gỡ finalizer của mình.
5. Khi không còn điều kiện chặn, Kubernetes hoàn tất việc xóa object.

Finalizer bản thân nó **không thực thi mã dọn dẹp**. Nếu controller phụ trách bị hỏng, mất quyền hoặc không thể hoàn tất thao tác ngoại vi, object có thể mắc ở trạng thái đang xóa.

Kiểm tra bằng:

~~~bash
kubectl -n staging get <resource> <name> -o yaml
kubectl -n staging describe <resource> <name>
~~~

Chú ý **metadata.deletionTimestamp**, **metadata.finalizers** và Events. Khi cần khắc phục, xác định controller nào sở hữu finalizer và lý do dọn dẹp thất bại; **không xóa finalizer bằng tay chỉ để làm biến mất thông báo Terminating** nếu việc đó có thể bỏ lại cloud load balancer, volume hoặc tài nguyên bên ngoài.

## 9. ownerReferences và garbage collection

Một số object được controller tạo và quản lý theo quan hệ **owner/dependent**:

~~~text
Deployment
  └── ReplicaSet
        └── Pod
~~~

Ví dụ rút gọn của Pod do ReplicaSet tạo:

~~~yaml
metadata:
  name: web-7c9d8-example
  namespace: staging
  ownerReferences:
    - apiVersion: apps/v1
      kind: ReplicaSet
      name: web-7c9d8
      uid: 048de30f-02e9-46ca-8c90-4ab02d4ed19f
      controller: true
      blockOwnerDeletion: true
~~~

Giá trị UID chỉ để minh họa. **ownerReferences.uid** gắn dependent với **đúng lần tồn tại của owner**. Nếu ReplicaSet cũ bị xóa rồi ReplicaSet mới được tạo với cùng tên, owner UID mới không tự nhiên khớp UID cũ.

### Ba chiến lược xóa dependent

Kubernetes hỗ trợ các cách propagation khác nhau:

| Chính sách | Ý nghĩa khái quát |
| --- | --- |
| **Background** | Yêu cầu xóa owner và hệ thống dọn dependent ở nền |
| **Foreground** | Giữ owner trong quá trình xóa cho tới khi các dependent liên quan đã được xử lý theo quy tắc garbage collection |
| **Orphan** | Xóa owner nhưng giữ dependent; quan hệ sở hữu được điều chỉnh phù hợp |

Chi tiết phụ thuộc loại resource, ownerReferences, finalizers và các quyền có liên quan. Với tài nguyên namespaced, không tạo ownerReference trỏ sang owner namespaced ở namespace khác; quan hệ owner/dependent phải tuân thủ quy tắc scope của Kubernetes.

**Khác biệt với label selector:** selector của Deployment/Service giúp tìm tập object theo label để quản lý hoặc chuyển traffic. Label selector không thay thế **ownerReferences.uid** trong việc xác định quan hệ sở hữu và garbage collection. Một Pod có label **app=web** không tự trở thành con của Deployment **web** chỉ vì trùng label.

## 10. Lab: chứng minh update giữ UID, xóa/tạo lại đổi UID

Lab dùng **ConfigMap** vì đơn giản và không cần chạy container hoặc kéo image. Mọi ví dụ thao tác trong namespace **object-identity-lab**; cần cluster thử nghiệm và quyền tạo namespace/ConfigMap. Kiểm tra context trước khi ghi hoặc xóa; nếu namespace đã được người khác dùng, hãy chọn namespace lab riêng rồi sửa manifest tương ứng.

### Bước 1 — Xác nhận cluster và tạo namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace object-identity-lab
kubectl auth can-i create configmaps -n object-identity-lab
~~~

Nếu không có quyền tạo namespace, dùng namespace được cấp trước và cập nhật **metadata.namespace** trong file YAML. Nếu namespace đã tồn tại, không xóa hoặc ghi đè tài nguyên của người khác.

### Bước 2 — Khai báo ConfigMap có name/namespace rõ ràng

Lưu nội dung sau thành **identity-config.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-config
  namespace: object-identity-lab
  labels:
    app.kubernetes.io/name: identity-demo
data:
  mode: initial
~~~

Tạo qua API:

~~~bash
kubectl apply -f identity-config.yaml
kubectl -n object-identity-lab get configmap demo-config -o yaml
~~~

Trong kết quả, quan sát **metadata.name**, **metadata.namespace**, **metadata.uid**, **metadata.creationTimestamp** và **metadata.resourceVersion**. Manifest ban đầu không chứa UID; API server đã cấp giá trị đó.

Có thể in tập trường gọn:

~~~bash
kubectl -n object-identity-lab get configmap demo-config -o custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,UID:.metadata.uid,RESOURCE_VERSION:.metadata.resourceVersion
~~~

Ghi lại UID lúc này là **UID_A**. Cột UID chỉ chứa mã giá trị thật của cluster, không phải chuỗi UID_A.

### Bước 3 — Cập nhật data và đối chiếu UID

Sửa **data.mode** trong file thành **updated**:

~~~yaml
data:
  mode: updated
~~~

Phần này chỉ là đoạn thay thế **data** trong cùng file **identity-config.yaml**. Áp dụng và đọc lại:

~~~bash
kubectl apply -f identity-config.yaml
kubectl -n object-identity-lab get configmap demo-config -o yaml
~~~

Kết quả kỳ vọng:

- **name = demo-config** và **namespace = object-identity-lab** không đổi.
- **uid = UID_A** vẫn không đổi vì đây là cùng object.
- **resourceVersion** đổi khi trạng thái mới được lưu.
- **data.mode = updated**.

Không dùng **metadata.generation** để đếm những lần sửa ConfigMap: ConfigMap không có spec/status và cách API quản lý generation khác Deployment.

### Bước 4 — Xóa hẳn và tạo lại cùng tên

Chỉ thực hiện nếu ConfigMap **demo-config** là tài nguyên do chính bài lab vừa tạo:

~~~bash
kubectl -n object-identity-lab delete configmap demo-config
kubectl apply -f identity-config.yaml
kubectl -n object-identity-lab get configmap demo-config -o custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,UID:.metadata.uid,RESOURCE_VERSION:.metadata.resourceVersion
~~~

Kết quả kỳ vọng: name và namespace giữ nguyên nhưng **UID_B khác UID_A**. Nếu việc xóa trước đó chưa hoàn tất, CREATE có thể gặp lỗi trùng tên; hãy kiểm tra object cũ trước khi thử lại.

Điều này giải thích vì sao công cụ vận hành cần dùng UID khi theo dõi lifecycle và garbage collection, nhất là khi tên object có thể tái sử dụng.

### Bước 5 — Thử generateName với CREATE

Tạo file **generated-config.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  generateName: snapshot-
  namespace: object-identity-lab
  labels:
    app.kubernetes.io/name: identity-demo
data:
  purpose: generated-name-lab
~~~

Gửi yêu cầu CREATE:

~~~bash
kubectl create -f generated-config.yaml
kubectl -n object-identity-lab get configmaps -l app.kubernetes.io/name=identity-demo
~~~

API server sẽ cấp tên bắt đầu bằng **snapshot-** cho đối tượng mới. Chạy lại **kubectl create -f generated-config.yaml** có thể tạo thêm một ConfigMap độc lập với tên và UID riêng; đó là hành vi có chủ đích của generateName.

### Bước 6 — Dọn tài nguyên lab

Chỉ khi namespace này được dành riêng cho bài lab và selector không bắt vào tài nguyên của người khác:

~~~bash
kubectl -n object-identity-lab delete configmaps -l app.kubernetes.io/name=identity-demo
~~~

Chỉ xóa namespace **object-identity-lab** nếu bạn tạo nó riêng và chắc chắn không chứa dữ liệu của người khác. Không chạy lệnh xóa trên namespace production để tái hiện thử nghiệm.

## 11. Theo dõi định danh trong workload thực tế

ConfigMap giúp minh họa trường metadata, còn với workload, vòng đời liên quan nhiều object cùng lúc.

### 11.1. Deployment update không đồng nghĩa Pod update tại chỗ

Khi sửa **spec.template** của Deployment **web**, Kubernetes có thể tạo ReplicaSet mới và Pod mới. Deployment **web** thường giữ nguyên UID vì vẫn là cùng Deployment object; các Pod mới có UID riêng.

~~~text
Deployment staging/web             UID = D1  (không đổi khi rollout)
  ReplicaSet web-v1                UID = R1
    Pod web-v1-abc                 UID = P1
  ReplicaSet web-v2                UID = R2
    Pod web-v2-def                 UID = P2
~~~

Ví dụ này giản lược cơ chế đặt tên. Tên ReplicaSet/Pod do controller tạo thực tế thường có hậu tố phụ thuộc template/hash và cơ chế sinh tên.

Kiểm tra:

~~~bash
kubectl -n staging get deployments,replicasets,pods -l app=web
kubectl -n staging get deployment web -o yaml
kubectl -n staging get pods -l app=web -o wide
~~~

Để theo dấu owner, xem **metadata.ownerReferences** của ReplicaSet và Pod. Không suy đoán quan hệ sở hữu chỉ từ tên có cùng tiền tố.

### 11.2. Pod bị thay thế không phải Pod cũ được hồi sinh

Nếu một Pod do ReplicaSet quản lý bị xóa, controller có thể tạo Pod khác để duy trì số replica mong muốn. Pod mới có **UID khác**; nó cũng có thể chạy trên node khác và có IP khác. Service có thể tiếp tục cung cấp địa chỉ truy cập logic ổn định bằng cách chọn các Pod backend phù hợp.

Điều đó lý giải vì sao không nên:

- Dùng Pod UID như một địa chỉ mạng.
- Giữ cứng Pod name/IP trong cấu hình client lâu dài.
- Giả định lịch sử logs/container ID của Pod mới thuộc Pod cũ.
- Giả định Pod cũ và mới cùng UID chỉ vì có cùng Deployment hoặc labels.

### 11.3. Xóa namespace có thể ảnh hưởng nhiều object

Một Namespace là cluster-scoped object có vòng đời riêng. Xóa namespace có thể kích hoạt dọn dẹp hàng loạt namespaced resource bên trong. Namespace cũng có cơ chế finalization đặc biệt, vì vậy trạng thái **Terminating** cần kiểm tra resource, API discovery và controller liên quan trước khi can thiệp.

Việc một Deployment và Service trong namespace đó cùng mất đi không có nghĩa các object có chung UID. Mỗi object có danh tính riêng, trong khi namespace cung cấp phạm vi quản lý cho chúng.

## 12. RBAC và kiểm soát sai namespace

**Namespace** là thành phần của phạm vi phân quyền đối với nhiều API request. Một ServiceAccount có thể được cấp quyền đọc ConfigMap trong **staging** nhưng không được đọc ConfigMap cùng tên ở **production**.

Ví dụ kiểm tra quyền của danh tính hiện tại:

~~~bash
kubectl auth can-i get configmaps -n staging
kubectl auth can-i get configmaps -n production
kubectl auth can-i delete configmaps -n staging
~~~

Khi điều tra một lỗi **Forbidden**, cần xác định đủ **resource**, **verb**, **namespace**, **identity** và có phải subresource hay không. Khi gặp **NotFound**, cần kiểm tra thêm context, namespace, tên object và loại resource. Cùng một name không đủ để kết luận object tồn tại ở nơi client đang truy cập.

**Thực hành an toàn:** luôn xác minh kubeconfig context, quyền và namespace trước các lệnh mutate như **apply**, **patch**, **scale**, **delete**. Với các thao tác nhạy cảm, nên ghi rõ namespace trong lệnh và dùng manifest nhất quán.

## 13. Bảng chẩn đoán sự cố về định danh và lifecycle

| Dấu hiệu | Giải thích có thể xảy ra | Cách kiểm tra |
| --- | --- | --- |
| **AlreadyExists** khi CREATE | Một object cùng resource/namespace/name vẫn tồn tại | GET object, kiểm tra UID và deletionTimestamp |
| **NotFound** dù “vừa thấy tên” | Sai namespace/context/kind hoặc object đã bị xóa | Xác minh context, **-n**, **--all-namespaces**, loại resource |
| Cập nhật trả **409 Conflict** | Phiên bản object đã thay đổi hoặc xung đột theo cơ chế cập nhật | Đọc lại object, xem resourceVersion/managedFields; hòa giải trước khi retry |
| Pod mới có UID khác dù Deployment vẫn như cũ | Pod cũ bị thay thế bởi controller | Đọc ownerReferences và sự kiện rollout |
| Đối tượng hiển thị **Terminating** lâu | Finalizer, graceful termination hoặc dependent chưa dọn xong | Xem deletionTimestamp, finalizers, ownerReferences, Events/controller logs |
| Xóa Deployment nhưng vẫn thấy Pod một lúc | Garbage collection hoặc quá trình chấm dứt Pod chưa hoàn tất | Quan sát owner/dependent và propagation policy |
| Service có tên ổn định nhưng backend đổi | Service trỏ đến endpoints theo selector; Pod được tạo lại | Xem Service selector, EndpointSlices và tình trạng Pod |
| Cùng tên nhưng dữ liệu khác sau một khoảng thời gian | Object đã bị xóa và tạo lại với UID mới | So sánh UID, creationTimestamp và audit logs nếu có |
| **get** tìm thấy ConfigMap nhưng app không đọc được | Quyền, namespace, mount/config của Pod không phù hợp | So namespace của Pod/ConfigMap, RBAC, events và cấu hình workload |

### Một quy trình điều tra gọn

1. **Xác định bối cảnh:** cluster context, namespace và resource kind là gì?
2. **Xác định object hiện tại:** đọc name, namespace, UID và creationTimestamp.
3. **Xác định thay đổi:** kiểm tra resourceVersion, generation và managedFields khi cần.
4. **Xác định giai đoạn lifecycle:** object đang hoạt động, được cập nhật hay đang xóa với deletionTimestamp/finalizers?
5. **Kiểm tra quan hệ:** có ownerReferences, dependent và controller đối soát không?
6. **Xác minh kết quả thực tế:** status, conditions, Events và workload Ready đã đúng chưa?

Quy trình này cũng áp dụng cho Deployment, Service, PVC, Job và nhiều loại custom resource. Với mỗi loại, cần đọc đúng schema và semantics; không áp dụng máy móc trường status hoặc hành vi finalizer của một kind sang kind khác.

## 14. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Tên tài nguyên là duy nhất toàn cluster” | Chỉ duy nhất trong phạm vi API resource và namespace tương ứng |
| “Mọi đối tượng đều có namespace” | Node, Namespace, PersistentVolume và nhiều resource khác là cluster-scoped |
| “Cùng tên nghĩa là cùng object vĩnh viễn” | Sau khi xóa hẳn, name có thể dùng lại; UID xác định lần tồn tại cụ thể |
| “resourceVersion là UID” | UID dùng nhận dạng đối tượng; resourceVersion phục vụ thay đổi, watch và đồng thời |
| “Đổi labels nghĩa là tạo object mới” | Labels có thể thay đổi mà UID giữ nguyên |
| “kubectl apply thành công tức Pod Ready” | Ghi trạng thái mong muốn và việc controller/kubelet hiện thực hóa là hai bước khác nhau |
| “Xóa object là ngay lập tức biến mất” | Grace period, finalizers và garbage collection có thể trì hoãn |
| “finalizer tự thực thi mã dọn dẹp” | Controller tương ứng phải xử lý dọn dẹp và gỡ khóa finalizer |
| “Xóa finalizer thủ công luôn là cách sửa Terminating” | Có thể bỏ lại tài nguyên ngoài cluster; phải xử lý nguyên nhân trước |
| “Service name và Pod UID là cùng định danh” | Service DNS/selector phục vụ truy cập; mỗi Pod object có UID riêng |

## 15. Câu hỏi tự kiểm tra

1. Có hai ConfigMap cùng tên **settings** ở namespace **staging** và **production**. Điều gì phân biệt chúng? Nếu cùng namespace có thêm một Secret **settings** thì có hợp lệ không?
2. Vì sao một controller nên dùng **UID** khi theo dõi owner thay vì chỉ lưu **namespace/name**?
3. Sau khi cập nhật **data** của ConfigMap, những trường metadata nào dự kiến giữ nguyên và trường nào có thể thay đổi?
4. Khi xóa ConfigMap rồi tạo lại cùng tên, tại sao UID mới quan trọng đối với event, audit và ứng dụng theo dõi tài nguyên?
5. Vì sao một Deployment giữ nguyên UID khi rollout nhưng các Pod mới lại có UID khác?
6. Phân biệt **resourceVersion**, **generation** và **status.observedGeneration**. Trường nào không nên coi là bộ đếm số học do client quản lý?
7. Khi object bị mắc ở **Terminating**, cần kiểm tra những trường metadata nào trước khi can thiệp?
8. Namespace có đủ để bảo đảm hai ứng dụng không giao tiếp mạng với nhau không? Cần bổ sung cơ chế gì?
9. **generateName** phù hợp với dạng thao tác nào, và vì sao không nên dùng một manifest chỉ có generateName để cập nhật lặp đi lặp lại bằng apply?
10. Lệnh kubectl trả **NotFound** nhưng bạn chắc có tài nguyên tên đó. Bạn sẽ kiểm tra những yếu tố nào trước?

**Ghi nhớ:** **name** là tên có thể tái sử dụng, **namespace** là phạm vi của namespaced resource, còn **UID** là danh tính của một lần tồn tại cụ thể. Trong vòng đời object, API server quản lý việc tạo/cập nhật/xóa; controller và kubelet đối soát trạng thái thực tế; finalizers và ownerReferences giúp tổ chức quá trình dọn dẹp. Đọc đúng những thông tin này là nền tảng để triển khai, giám sát và khắc phục sự cố Kubernetes có kiểm soát.
