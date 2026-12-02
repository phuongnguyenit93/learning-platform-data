# Server-Side Apply, quyền sở hữu field và xung đột giữa các bên quản lý

Trong Kubernetes, một Deployment có thể được cấu hình bởi nhóm phát triển, cập nhật bởi pipeline CI/CD, đồng bộ bởi GitOps controller và điều chỉnh số lượng Pod bởi Horizontal Pod Autoscaler (HPA). Khi các bên cùng ghi vào **một đối tượng API**, vấn đề không chỉ là “ai ghi sau cùng”, mà còn là **ai chịu trách nhiệm quản lý từng field**. **Server-Side Apply (SSA)** giúp Kubernetes API server theo dõi việc quản lý field và phát hiện khi một bên cố thay đổi field do bên khác quản lý.

Bài học thuộc chương **kubectl và kubeconfig** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, trong lộ trình triển khai và vận hành Kubernetes từ Pod, Deployment, Service tới networking, lưu trữ, scheduling, RBAC và autoscaling. Hiểu SSA giúp triển khai theo **desired state**, phát hiện xung đột cấu hình trước khi ghi, và tránh phá vỡ những quyết định mà controller khác đang thực thi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **Client-Side Apply** và **Server-Side Apply**, biết dùng **kubectl apply --server-side** đúng trường hợp.
- Giải thích **field manager**, **metadata.managedFields**, ownership của field và các kiểu operation **Apply**/**Update**.
- Biết khi nào SSA trả lỗi **409 Conflict**, khi nào nhiều manager có thể cùng sở hữu một field và khi nào field bị xóa khỏi object.
- Giải quyết conflict bằng cách thống nhất nguồn quản lý, nhường field, dùng cùng giá trị hoặc chuyển ownership có chủ đích.
- Phối hợp manifest GitOps với HPA, operator, admission controller và các workflow imperative mà không tranh chấp field.
- Sử dụng **kubectl diff**, **--dry-run=server**, **--field-manager**, **--show-managed-fields** để quan sát tác động trước và sau khi áp dụng.
- Thực hành lab hai manager trên ConfigMap để tái hiện conflict và xử lý một cách có kiểm soát.

## 2. Vì sao cần quyền sở hữu ở cấp field?

Hãy tưởng tượng một Deployment có cấu hình:

~~~yaml
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/api:1.4.0
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
~~~

Ba bên vận hành hệ thống:

| Bên quản lý | Ý định | Field thường muốn quản lý |
| --- | --- | --- |
| GitOps controller | Giữ phiên bản ứng dụng và Pod template theo Git | **spec.template.spec.containers**, labels và nhiều field của template |
| HPA | Tăng/giảm số Pod theo metrics | **spec.replicas** qua scale subresource |
| Nhóm vận hành | Thay đổi cấu hình tạm thời khi ứng cứu | Một số field cần can thiệp, tùy chính sách và thời hạn |

Nếu GitOps liên tục ghi **spec.replicas: 3** trong khi HPA muốn **spec.replicas: 8**, hai bên có thể thay nhau thay đổi cùng một trường. Thông báo “configured” hoặc “applied” chưa giải thích được bên nào chịu trách nhiệm. Một trường hợp khác: pipeline triển khai image mới ngay khi một operator cũng quản lý image của container đó.

**Server-Side Apply** cung cấp mô hình để khai báo “manager này mong muốn những field nào có giá trị gì”, để API server có thể so sánh với các manager đang sở hữu field đó và báo conflict khi cần.

### Ranh giới với RBAC

**Field manager không phải danh tính bảo mật.** Chuỗi như **gitops**, **platform-team** hay **hpa-controller** là tên ghi nhận bên quản lý field trong metadata. Client có thể gửi tên manager; bản thân tên này **không cấp quyền** tạo/sửa object. Kubernetes vẫn thực hiện **authentication, authorization (RBAC)**, admission và validation theo danh tính API request.

Do đó:

- **403 Forbidden** thường nghĩa là yêu cầu không được phép theo RBAC hoặc chính sách liên quan.
- **409 Conflict** của SSA thường nghĩa là yêu cầu hợp lệ về quyền truy cập, nhưng giá trị muốn áp dụng xung đột với ownership.
- Hai lỗi cần hai cách xử lý khác nhau: không cấp cluster-admin để “sửa” một xung đột field, và không dùng ép ownership để vượt một lỗi thiếu quyền.

## 3. Client-Side Apply và Server-Side Apply khác nhau thế nào?

Lệnh **kubectl apply** hỗ trợ hai cơ chế:

| Khía cạnh | Client-Side Apply (CSA) | Server-Side Apply (SSA) |
| --- | --- | --- |
| Lệnh minh họa | **kubectl apply -f app.yaml** | **kubectl apply --server-side -f app.yaml** |
| Nơi tính merge cho apply | kubectl thực hiện logic apply phía client rồi gửi patch | API server xử lý declarative apply và hợp nhất field |
| Dữ liệu quản lý thường dùng | Annotation **kubectl.kubernetes.io/last-applied-configuration** | **metadata.managedFields** tại API server |
| Cách ghi nhận field manager | Không dựa vào SSA field-ownership model cho merge của CSA | Theo dõi tập field từng manager quản lý |
| Phát hiện xung đột ownership | Không có cùng cơ chế SSA conflict rõ ràng | API server có thể từ chối field conflict với **409** |
| Tình huống phù hợp | Workflow cũ chưa chuyển đổi | GitOps, nhiều controller và workflow khai báo có quản lý field rõ ràng |

Cần phân biệt **“mọi request do kubectl thực hiện”** với **“Server-Side Apply”**. Các lệnh **kubectl patch**, **kubectl edit**, **kubectl scale**, **kubectl replace** và các controller có thể dùng các hoạt động cập nhật thông thường. Chúng vẫn có thể ảnh hưởng tới tập field ownership được ghi trong **managedFields**, nhưng không có cùng hành vi xung đột như một request Apply.

### 3.1. Lệnh SSA cơ bản

~~~bash
kubectl apply --server-side --field-manager=gitops -f deployment.yaml
~~~

Ý nghĩa:

- **--server-side:** sử dụng SSA thay cho Client-Side Apply.
- **--field-manager=gitops:** chỉ định tên manager để API server ghi nhận field ownership.
- **-f deployment.yaml:** manifest desired state của manager đó.

Có thể đặt namespace bằng **-n** hoặc trong **metadata.namespace**. Nên dùng một convention nhất quán để tránh cập nhật nhầm môi trường. **--field-manager** là tên ổn định cho một luồng quản lý; không nên đổi tên manager tùy hứng giữa các lần deploy.

### 3.2. Phần nào của yêu cầu được xử lý trên API server?

~~~mermaid
sequenceDiagram
    participant C as kubectl / GitOps
    participant A as kube-apiserver
    participant S as Storage / etcd
    participant K as Controller
    C->>A: Apply PATCH + fieldManager=gitops + manifest
    Note over A: Xác thực, phân quyền, admission, validation
    A->>A: Hợp nhất field và kiểm tra ownership
    alt Field conflict chưa được giải quyết
        A-->>C: 409 Conflict, object không được áp dụng theo yêu cầu
    else Apply hợp lệ
        A->>S: Lưu object và managedFields mới
        A-->>C: Phản hồi object đã cập nhật
        A-->>K: Watch thấy thay đổi
        K->>A: Tiếp tục đối soát workload
    end
~~~

SSA sử dụng HTTP **PATCH** với nội dung ở dạng **Apply patch**; xử lý merge dựa trên kiểu dữ liệu và schema Kubernetes. Cách ghi “PATCH” ở đây không có nghĩa mọi loại JSON Merge Patch đều tự động trở thành SSA.

Một thao tác SSA thành công cho biết desired state đã được API server chấp nhận. **Nó không đảm bảo Deployment đã rollout xong, Pod đã Ready hoặc Service đã có endpoint hoạt động**. Các controller, scheduler và kubelet tiếp tục đối soát sau đó.

## 4. Field manager và metadata.managedFields

Kubernetes lưu thông tin quản lý field trong **metadata.managedFields** của object. Các entry thường thể hiện:

- **manager:** tên bên quản lý, ví dụ **gitops**, **team-a**, **kubectl-patch**.
- **operation:** **Apply** hoặc **Update**.
- **apiVersion:** phiên bản API đã dùng khi xử lý các field.
- **fieldsType** và **fieldsV1:** biểu diễn tập đường dẫn field thuộc quyền quản lý.
- **time:** thời điểm cập nhật liên quan, khi có.
- **subresource:** subresource tương ứng như **status** hoặc **scale**, khi áp dụng.

Ví dụ rút gọn để minh họa, không phải đầu ra đầy đủ của API:

~~~yaml
metadata:
  name: api
  managedFields:
    - manager: gitops
      operation: Apply
      apiVersion: apps/v1
      fieldsType: FieldsV1
      fieldsV1:
        f:spec:
          f:template: {}
    - manager: workload-controller
      operation: Update
      apiVersion: apps/v1
      subresource: status
      fieldsType: FieldsV1
      fieldsV1:
        f:status: {}
~~~

**fieldsV1** là một cấu trúc máy đọc dùng các khóa như **f:spec**, **f:replicas**; những mảnh trên được giản lược để giải thích ý nghĩa. Không tự chỉnh sửa **managedFields** như cách phối hợp manager thông thường.

### 4.1. Cách xem ownership bằng kubectl

~~~bash
kubectl -n demo get deployment api -o yaml --show-managed-fields
~~~

Theo mặc định, **kubectl get -o yaml** có thể ẩn **managedFields** cho dễ đọc. Dùng **--show-managed-fields** để xem đầy đủ.

Muốn xem danh sách manager nhanh:

~~~bash
kubectl -n demo get deployment api \
  -o jsonpath='{range .metadata.managedFields[*]}{.manager}{"\t"}{.operation}{"\t"}{.subresource}{"\n"}{end}'
~~~

Lệnh trên dùng cú pháp shell kiểu Bash; các shell khác có thể cần điều chỉnh quoting. Để xem cụ thể ownership của một field, cần đọc cấu trúc **fieldsV1** và xét schema, thay vì chỉ nhìn danh sách manager.

### 4.2. Ownership không phải khóa độc quyền toàn object

Một object có thể được nhiều manager cập nhật hợp lệ nếu họ quản lý **những field tách biệt**. Ví dụ với ConfigMap:

~~~yaml
data:
  logLevel: info
  supportContact: team-b
~~~

Manager **team-a** có thể sở hữu **data.logLevel**, còn manager **team-b** sở hữu **data.supportContact**. Hai bên vẫn quản lý chung một ConfigMap mà không xung đột, miễn là không tranh chấp thay đổi trên cùng field hoặc trên một cấu trúc được schema xem là atomic.

**Một field cũng có thể có nhiều owner** khi manager khác áp dụng **cùng giá trị hiện hữu**. Khi một trong các manager muốn đổi giá trị đó, xung đột có thể phát sinh với owner còn lại. Do đó không nên suy luận “manager nào xuất hiện trước là chủ sở hữu duy nhất mãi mãi”.

## 5. Chính xác khi nào SSA trả 409 Conflict?

Giả sử object hiện có field:

~~~yaml
data:
  logLevel: info
~~~

Manager **team-a** đang sở hữu **data.logLevel**. Manager **team-b** gửi SSA với:

~~~yaml
data:
  logLevel: debug
~~~

Vì **team-b** muốn đổi field do **team-a** quản lý, API server thường từ chối với **409 Conflict**. Lỗi có thể chỉ ra manager và đường dẫn field gây tranh chấp, chẳng hạn:

~~~text
Apply failed with 1 conflict:
  conflict with "team-a": .data.logLevel
~~~

Đây là ví dụ thông điệp rút gọn; nội dung thực tế phụ thuộc tài nguyên và phiên bản công cụ.

Các trường hợp cần phân biệt:

| Tình huống | Hành vi điển hình |
| --- | --- |
| B áp dụng field chưa ai sở hữu, không vi phạm schema/policy | Apply thành công; B quản lý field đó |
| B áp dụng cùng giá trị với field do A sở hữu | Có thể cùng sở hữu field, không nhất thiết gây conflict |
| B muốn đổi giá trị field do A sở hữu | Thường trả **409 Conflict** nếu không yêu cầu ép chuyển ownership |
| A áp dụng lại giá trị mới cho field A sở hữu độc lập | Thường thành công nếu các điều kiện khác hợp lệ |
| A bỏ một field từng quản lý khỏi manifest SSA | API server có thể xóa field hoặc trả về default nếu không có owner khác |
| Manager dùng thao tác **Update** thay vì Apply | Có quy tắc ownership khác; không suy luận sẽ báo conflict SSA như Apply |

Một conflict SSA không nhất thiết có nghĩa API server lỗi hoặc cluster không khỏe. Đây thường là tín hiệu hai bên đang khai báo **ý định khác nhau** đối với cùng phần dữ liệu.

## 6. Quy tắc nhường field và xóa field khi dùng SSA

SSA lưu lại **những field mà một manager khai báo quản lý**. Khi manager áp dụng lại manifest và **bỏ một field trước đây mình sở hữu**, API server hiểu manager đó không còn muốn quản lý field này.

Tùy tình trạng ownership:

1. **Không manager nào khác sở hữu field:** field có thể bị xóa khỏi live object, hoặc được đặt lại giá trị mặc định nếu schema/admission áp dụng default.
2. **Có manager khác cũng sở hữu field:** field có thể được giữ lại với giá trị hiện tại, và manager bỏ field không còn sở hữu nó.
3. **Field thuộc cấu trúc atomic hoặc đặc thù:** hiệu ứng có thể áp dụng cho cả map/list, không chỉ một mục con mà người viết manifest nhìn thấy.
4. **Field bị ràng buộc immutable/validation:** API server vẫn có thể từ chối thay đổi dù ownership không xung đột.

Ví dụ một manifest cũ của **team-a**:

~~~yaml
data:
  logLevel: info
  featureFlag: "on"
~~~

Nếu phiên bản tiếp theo của chính manager đó chỉ còn:

~~~yaml
data:
  featureFlag: "on"
~~~

và không có ai khác sở hữu **data.logLevel**, key **logLevel** có thể biến mất khỏi ConfigMap sau Apply. Đây là hành vi quan trọng khi dùng GitOps: **xóa một field khỏi Git có thể làm thay đổi hoặc xóa field thật trên cluster**.

Không áp dụng quy tắc này giống nhau cho mọi lệnh **kubectl patch** hay **kubectl edit**; đây là ngữ nghĩa declarative của Apply cùng ownership và schema.

## 7. Bốn cách xử lý xung đột đúng mục đích

Khi nhận conflict, trước tiên tìm **field bị tranh chấp**, **manager hiện sở hữu**, **nguồn mong muốn** và **ai phải là chủ sở hữu lâu dài**. Sau đó chọn một trong các hướng:

### 7.1. Giữ nguyên ownership hiện tại

Nếu HPA là bên được giao quản lý replicas, GitOps không nên liên tục khai báo một số replicas cố định làm trái HPA. Điều chỉnh manifest GitOps để không sở hữu field đó và kiểm tra tình trạng ownership thực tế trước khi tiếp tục sync.

Đây thường là cách tốt nhất khi hai bên có trách nhiệm rõ ràng: GitOps sở hữu image/template; HPA sở hữu số replicas.

### 7.2. Bên cũ nhường field có chủ đích

Manager A xóa field khỏi cấu hình SSA của mình, rồi **áp dụng lại bằng đúng tên manager A**. Sau đó manager B có thể áp dụng field với giá trị mới mà không cần ép. Nếu field tạm biến mất hoặc được default lại giữa hai thao tác, phải xem tác động đến workload và chọn thời điểm thực hiện thích hợp.

Trên môi trường production, có thể phải thiết kế quy trình chuyển giao tránh khoảng gián đoạn; không coi việc nhường một field nhạy cảm là thao tác luôn vô hại.

### 7.3. Các bên thống nhất dùng cùng giá trị

Nếu hai manager muốn một giá trị giống nhau, Apply của manager thứ hai có thể thành công và tạo **shared ownership**. Tuy nhiên, shared ownership làm việc thay đổi sau này phức tạp hơn: muốn đổi, cần phối hợp để tránh xung đột với manager còn lại.

Điều này có ích khi có mục tiêu chia sẻ rõ ràng, nhưng không thay thế thiết kế trách nhiệm lâu dài.

### 7.4. Chuyển ownership bằng --force-conflicts

~~~bash
kubectl apply --server-side \
  --field-manager=team-b \
  --force-conflicts \
  -f desired.yaml
~~~

**--force-conflicts** cho phép một request SSA cố ý chiếm quyền quản lý các field đang xung đột, cập nhật giá trị theo manifest và chuyển ownership tương ứng. Nó **không** vượt qua RBAC, validation, policy hay hạn chế immutable field. Tùy tình huống, controller khác có thể tiếp tục ghi lại field đó, tạo vòng tranh chấp.

Chỉ dùng sau khi đã xác định rõ tác động và bên nào sẽ tiếp tục quản lý field về lâu dài. **Không đặt --force-conflicts mặc định trong mọi pipeline** chỉ để không thấy lỗi 409.

## 8. Thực hành đầy đủ: hai manager cùng quản lý một ConfigMap

Lab này minh họa việc **tách biệt field** rồi chủ động tạo xung đột. Chỉ thao tác trên cluster thử nghiệm. Bạn cần **kubectl**, quyền tạo namespace hoặc namespace lab có sẵn, và quyền quản lý ConfigMap trong phạm vi đó.

### Bước 1 — Xác nhận context và namespace thử nghiệm

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace ssa-field-lab
kubectl auth can-i create configmaps -n ssa-field-lab
kubectl auth can-i patch configmaps -n ssa-field-lab
~~~

Nếu không có quyền tạo namespace, dùng một namespace lab được cấp, sửa các manifest và lệnh ở dưới cho thống nhất. Nếu namespace **ssa-field-lab** đã tồn tại, phải xác minh đó là namespace dành riêng cho bài lab; không ghi đè ConfigMap người khác tạo.

### Bước 2 — Manager A tạo object và sở hữu hai key

Lưu file **config-a.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shared-config
  namespace: ssa-field-lab
data:
  logLevel: info
  featureFlag: "on"
~~~

Áp dụng:

~~~bash
kubectl apply --server-side --field-manager=team-a -f config-a.yaml
kubectl -n ssa-field-lab get configmap shared-config -o yaml --show-managed-fields
~~~

Kết quả: ConfigMap được tạo, với **data.logLevel = info** và **data.featureFlag = on**. Trong managedFields, **team-a** xuất hiện với operation **Apply**, quản lý các field đã khai báo theo schema.

### Bước 3 — Manager B thêm key khác, không gây conflict

Lưu **config-b-add.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shared-config
  namespace: ssa-field-lab
data:
  teamNote: managed-by-team-b
~~~

Áp dụng bằng manager khác:

~~~bash
kubectl apply --server-side --field-manager=team-b -f config-b-add.yaml
kubectl -n ssa-field-lab get configmap shared-config -o yaml --show-managed-fields
~~~

Kỳ vọng cả ba key tồn tại:

~~~yaml
data:
  featureFlag: "on"
  logLevel: info
  teamNote: managed-by-team-b
~~~

Ở đây **team-a** vẫn quản lý **featureFlag**, **logLevel** và **team-b** quản lý **teamNote**. Việc B không khai báo **logLevel** trong manifest của mình **không tự xóa logLevel** vì B chưa sở hữu key đó.

### Bước 4 — Manager B cố thay đổi field do A sở hữu

Lưu file **config-b-conflict.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shared-config
  namespace: ssa-field-lab
data:
  teamNote: managed-by-team-b
  logLevel: debug
~~~

Thử trước bằng server dry-run:

~~~bash
kubectl apply --server-side --dry-run=server \
  --field-manager=team-b \
  -f config-b-conflict.yaml
~~~

Lệnh có thể trả conflict chỉ tới **data.logLevel** của **team-a**. Tiếp tục kiểm tra trực tiếp object:

~~~bash
kubectl -n ssa-field-lab get configmap shared-config -o jsonpath='{.data.logLevel}'
~~~

Giá trị vẫn là **info** vì Apply thử nghiệm đã bị từ chối và **--dry-run=server** không lưu thay đổi. Ngay cả khi không có conflict, dry-run cũng không ghi vào object thật.

### Bước 5 — Giải quyết bằng cách manager A nhường quyền

Sửa file **config-a.yaml** thành:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shared-config
  namespace: ssa-field-lab
data:
  featureFlag: "on"
~~~

Áp dụng bằng **đúng field manager team-a** đã dùng ban đầu:

~~~bash
kubectl apply --server-side --field-manager=team-a -f config-a.yaml
kubectl -n ssa-field-lab get configmap shared-config -o yaml
~~~

Vì **team-a** bỏ **logLevel** và chưa có manager nào khác sở hữu field này sau lần Apply conflict, key **logLevel** thường bị xóa khỏi ConfigMap. **teamNote** của manager B vẫn còn.

Bây giờ manager B có thể áp dụng cấu hình mà trước đó bị từ chối:

~~~bash
kubectl apply --server-side --field-manager=team-b -f config-b-conflict.yaml
kubectl -n ssa-field-lab get configmap shared-config -o yaml --show-managed-fields
~~~

Kết quả mong đợi:

~~~yaml
data:
  featureFlag: "on"
  logLevel: debug
  teamNote: managed-by-team-b
~~~

**team-a** quản lý **featureFlag**, **team-b** quản lý **logLevel** và **teamNote**. UID của ConfigMap giữ nguyên xuyên suốt các lần Apply thành công vì đây vẫn là một đối tượng, nhưng **resourceVersion** thay đổi khi dữ liệu hoặc metadata được lưu mới.

### Bước 6 — Quan sát khác biệt trước khi áp dụng lần tiếp theo

~~~bash
kubectl diff --server-side --field-manager=team-a -f config-a.yaml
kubectl apply --server-side --dry-run=server --field-manager=team-a -f config-a.yaml
~~~

**kubectl diff** có thể dùng mã thoát **1** để biểu thị có khác biệt, khác với mã thoát khi công cụ không thể xử lý yêu cầu. **--dry-run=server** chạy quá trình kiểm tra trên server mà không lưu thay đổi; nó không mô phỏng được mọi tác động lâu dài của controller hay workload.

### Bước 7 — Dọn tài nguyên lab

~~~bash
kubectl -n ssa-field-lab delete configmap shared-config
~~~

Chỉ xóa toàn bộ namespace nếu bạn tạo nó riêng cho lab và đã xác nhận không chứa tài nguyên của người khác. Không dùng bài lab để ép field của một Deployment/GitOps controller đang chạy production.

## 9. Khi nào dùng cùng field, khi nào nên chia field?

Có thể chia ownership ở cấp **trường đơn**, **key trong map**, hoặc **phần tử trong list**, nhưng mức độ chi tiết phụ thuộc **schema của loại tài nguyên**. Kubernetes có khái niệm các collection như **atomic**, **map** và **set**:

- **Map được quản lý theo từng key:** các manager có thể quản lý các key khác nhau, như **data.logLevel** và **data.teamNote** của ConfigMap.
- **Atomic map/list:** API xem cả cấu trúc là một đơn vị ownership; hai bên sửa các phần tử nhìn có vẻ khác nhau vẫn có thể conflict.
- **List dạng map:** phần tử được nhận diện bằng key do schema định nghĩa; ví dụ một số list container dùng **name** để xác định phần tử.
- **List dạng set:** ownership dựa trên phần tử theo semantics của schema.

Với **CustomResourceDefinition (CRD)**, cấu trúc **OpenAPI schema** và các extension như **x-kubernetes-list-type**, **x-kubernetes-list-map-keys**, **x-kubernetes-map-type** quyết định cách SSA phân biệt field.

Ví dụ đoạn schema minh họa list phần tử có key **name**:

~~~yaml
type: array
x-kubernetes-list-type: map
x-kubernetes-list-map-keys:
  - name
items:
  type: object
  required:
    - name
  properties:
    name:
      type: string
    port:
      type: integer
~~~

Đây là **đoạn schema bên trong CRD**, không phải manifest Kubernetes hoàn chỉnh. Trong thiết kế CRD, cần xác nhận schema structural, cơ chế defaulting và các quy tắc hiện hành tương ứng phiên bản cluster.

**Không suy luận rằng hai manager luôn sửa được hai phần tử khác nhau của mọi list.** Nếu list được định nghĩa atomic, SSA có thể coi toàn bộ list là một field; việc chia ownership phải xét schema.

## 10. Các tình huống phối hợp thực tế: GitOps, HPA và operator

### 10.1. GitOps quản lý Pod template, HPA quản lý số replicas

HPA điều chỉnh số replicas theo metrics bằng cách làm việc với scale subresource của workload. Manifest GitOps khai báo một số replicas cố định có thể cạnh tranh với HPA nếu workflow liên tục ép giá trị đó.

Mẫu Deployment dùng với HPA thường tránh ghi cứng **spec.replicas** khi cơ chế autoscaling sẽ quản lý trường này:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: demo
spec:
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/api:1.4.0
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
~~~

Tuy nhiên, **chỉ xóa replicas khỏi Git chưa chắc ngay lập tức giải quyết mọi ownership conflict**: cần kiểm tra manager nào đang sở hữu trường, lịch sử áp dụng và cách công cụ GitOps xử lý field. HPA cũng cần metrics, requests và cấu hình autoscaling phù hợp; SSA không thay thế HPA.

### 10.2. Operator quản lý một phần spec và status

Nhiều operator đọc custom resource để tạo các Deployment/Service/Secret liên quan, rồi cập nhật **status**. Với những tài nguyên có **status subresource**, các thao tác tới **/status** có semantics riêng và được phân quyền riêng; không nên đưa status do operator điều khiển vào manifest desired state của người dùng.

Một controller cần đặt **field manager ổn định**, chỉ ghi các field được giao và tránh sửa cả object theo kiểu replace khi chỉ muốn đổi một số field.

### 10.3. Admission webhook có thể thay đổi dữ liệu trước khi lưu

Mutating admission webhook có thể thêm hoặc điều chỉnh các field. Khi SSA gặp dữ liệu do webhook hoặc controller khác thêm, cần xem **live object**, **managedFields**, schema và chính sách admission để phân tích. Không nên kết luận ngay cứ có field lạ là GitOps drift do người vận hành sửa tay.

### 10.4. Imperative hotfix và GitOps

Lệnh như:

~~~bash
kubectl -n demo set image deployment/api api=registry.example.com/api:1.4.1
~~~

có thể sửa image trực tiếp trong cluster. Nhưng nếu GitOps vẫn yêu cầu **1.4.0**, đợt đồng bộ tiếp theo có thể đưa object về desired state hoặc phát sinh xung đột tùy cơ chế áp dụng và ownership.

Quy trình khuyến nghị: ghi nhận hotfix, xác định manager nào sở hữu image, cập nhật nguồn cấu hình Git tương ứng và lên kế hoạch đồng bộ/rollback. Không để hai nguồn cấu hình tiếp tục tranh chấp không có chủ sở hữu rõ ràng.

## 11. Chuyển từ Client-Side Apply sang Server-Side Apply

Trong nhiều cluster cũ, tài nguyên được quản lý bằng Client-Side Apply và annotation:

~~~text
kubectl.kubernetes.io/last-applied-configuration
~~~

Khi chuyển sang SSA, cần hiểu rằng:

1. **CSA** sử dụng annotation last-applied phục vụ tính toán apply ba chiều phía client.
2. **SSA** ghi nhận field ownership trong **metadata.managedFields** của API server.
3. Kubernetes/kubectl có cơ chế hỗ trợ chuyển ownership trong các workflow chuyển từ CSA sang SSA, nhưng kết quả cụ thể phụ thuộc lịch sử quản lý, phiên bản công cụ và object.
4. Các field đã được controller khác sửa hoặc quản lý vẫn có thể phát sinh conflict khi lần đầu SSA khai báo lại desired state.

Một quy trình chuyển đổi an toàn:

~~~bash
kubectl config current-context
kubectl -n demo get deployment api -o yaml --show-managed-fields
kubectl diff --server-side --field-manager=gitops -f deployment.yaml
kubectl apply --server-side --dry-run=server --field-manager=gitops -f deployment.yaml
~~~

Sau khi kiểm tra diff, conflict và tác động tới workload, mới áp dụng thay đổi thực:

~~~bash
kubectl apply --server-side --field-manager=gitops -f deployment.yaml
kubectl -n demo rollout status deployment/api --timeout=180s
~~~

Trên production, hãy thử với một ứng dụng có phạm vi nhỏ trước. Không tự xóa annotation last-applied hay managedFields để “làm sạch” khi chưa hiểu cơ chế migration đang dùng. Nếu tài nguyên do Helm, Argo CD, Flux hoặc operator quản lý, hãy kiểm tra chiến lược apply của công cụ đó; chúng không nhất thiết có cùng cách sử dụng SSA hoặc xử lý conflict.

## 12. Kubeconfig, RBAC và điều kiện vận hành an toàn

Vì SSA có thể thay đổi desired state, việc chọn đúng cluster và namespace quan trọng tương đương chọn đúng manager.

### 12.1. Kiểm tra context và quyền trước khi ghi

~~~bash
kubectl config current-context
kubectl config view --minify
kubectl auth can-i patch deployments -n demo
kubectl auth can-i patch configmaps -n demo
~~~

SSA là một dạng **PATCH** API request; quyền truy cập phụ thuộc resource, verb, namespace, subresource và chính sách cluster. Với các tài nguyên có subresource chuyên biệt, phải kiểm tra đúng quyền cho hành động đang thực hiện.

**--field-manager=gitops** không thay đổi danh tính trong kubeconfig và không cấp thêm quyền. Nếu gặp lỗi RBAC, sửa binding/quyền theo nguyên tắc ít quyền nhất, không đổi tên manager để thử vượt kiểm soát.

### 12.2. Nhìn diff trước khi áp dụng

~~~bash
kubectl diff --server-side --field-manager=gitops -f deployment.yaml
kubectl apply --server-side --dry-run=server --field-manager=gitops -f deployment.yaml
~~~

Cả hai lệnh đều hữu ích để phát hiện thay đổi ngoài ý muốn trước khi ghi. Tuy nhiên, server dry-run không thực thi việc chạy container hoặc toàn bộ hoạt động bất đồng bộ của controller. Khi quản lý workloads thật, tiếp tục theo dõi:

~~~bash
kubectl -n demo rollout status deployment/api --timeout=180s
kubectl -n demo get deployment api
kubectl -n demo get pods -l app=api
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

Cập nhật API thành công chưa đồng nghĩa ứng dụng sẵn sàng phục vụ traffic. Đây là điểm nối SSA với cơ chế vận hành desired state của Kubernetes.

### 12.3. Chọn field manager ổn định

Nên dùng các tên mô tả **luồng quản lý thật** như **team-a**, **platform-gitops**, **release-controller**. Tránh đặt manager bằng tên build ngẫu nhiên mỗi lần chạy vì làm ownership phân mảnh và khó giải thích. Manager có thể là một chuỗi không bí mật; không dùng nó để chứa token, thông tin tài khoản hay dữ liệu riêng tư.

## 13. Chẩn đoán nhanh các lỗi SSA

| Dấu hiệu | Khả năng nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| **409 Conflict** kèm đường dẫn field | Manager khác đang sở hữu field với giá trị trái ý định | Xem managedFields, xác định bên chịu trách nhiệm; phối hợp nhường/nhận field |
| **403 Forbidden** | Thiếu RBAC hoặc chính sách từ chối | Kiểm tra context, identity, namespace, resource và verb |
| **422 Unprocessable Entity** | Manifest vi phạm schema hoặc validation | Xem lỗi chi tiết, field immutable, định dạng dữ liệu |
| **404 NotFound** | Sai namespace, kind, name hoặc đường dẫn API | Xác minh cluster/context, namespaced resource và manifest |
| **kubectl apply** thành công nhưng config bị đổi lại | GitOps, HPA, operator hoặc automation khác tiếp tục đối soát | Tìm controller sở hữu field và nguồn desired state |
| Bỏ field khỏi manifest rồi live field biến mất | SSA manager ngừng sở hữu field và không còn owner khác | Xem quy tắc omission, schema/defaulting, phục hồi field nếu cần |
| Hai manager khác key vẫn conflict | Trường chứa key có thể thuộc cấu trúc atomic | Xem schema/map/list ownership và field path trong lỗi |
| Không thấy **managedFields** trong kubectl get | Kubectl ẩn thông tin mặc định | Thêm **--show-managed-fields** |
| **--force-conflicts** áp dụng được rồi bị đổi lại | Controller cũ vẫn chạy hoặc hệ thống có nguồn desired state khác | Sửa nguồn cấu hình và luồng quản lý, đừng lặp force không kiểm soát |
| SSA hợp lệ nhưng rollout Pending/CrashLoopBackOff | Vấn đề scheduling, image, quota, CNI, CSI hoặc ứng dụng | Xem Deployment/Pod status và Events; không quy kết ngay cho SSA |

### Phân biệt SSA conflict và optimistic concurrency conflict

Kubernetes còn có **metadata.resourceVersion** để kiểm soát cập nhật đồng thời. Một lỗi 409 có thể xuất hiện vì client gửi bản object cũ trong cơ chế optimistic concurrency, **không nhất thiết vì SSA field ownership**.

Đọc chi tiết thông báo để phân loại:

- **Field-ownership conflict:** lỗi thường chỉ manager/field đang xung đột; giải quyết trách nhiệm quản lý.
- **ResourceVersion conflict:** client cập nhật trên phiên bản đã cũ; đọc lại live object, hòa giải rồi retry hợp lệ.

Không tự cộng hoặc so sánh resourceVersion như số tuần tự phổ thông; đây là giá trị phiên bản do API server quản lý.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “SSA là kubectl apply mặc định trong mọi phiên bản” | Phải biết đang dùng **--server-side** hay cơ chế CSA của lệnh |
| “Field manager là tài khoản có quyền RBAC” | Manager là metadata về ownership; danh tính và quyền đến từ cơ chế xác thực/phân quyền |
| “Chỉ một manager được sở hữu cả object” | Nhiều manager có thể quản lý các field tách biệt |
| “Hai manager cùng sở hữu một field chắc chắn conflict ngay” | Cùng giá trị có thể tạo shared ownership; đổi giá trị về sau có thể conflict |
| “Mỗi key trong mọi list đều sở hữu độc lập” | Granularity phụ thuộc schema; một số cấu trúc atomic |
| “Xóa field khỏi YAML chỉ có nghĩa ngừng quan tâm tới field” | Với SSA, field từng sở hữu có thể bị xóa hoặc default lại nếu không còn owner khác |
| “Force conflict chỉ là cách bỏ qua cảnh báo” | Đây là hành động chuyển ownership và cập nhật giá trị, có thể ảnh hưởng controller khác |
| “Giải quyết conflict bằng tăng replicas hoặc restart Pod” | Conflict là vấn đề quản lý desired state, không phải lỗi runtime Pod |
| “Apply thành công là rollout hoàn tất” | Controllers và kubelet vẫn phải đối soát; cần xem conditions, readiness và events |
| “managedFields là cấu hình nghiệp vụ cần chỉnh tay” | Đây là metadata quản lý field do API server duy trì |

## 15. Câu hỏi tự kiểm tra

1. Vì sao GitOps quản lý **spec.template** và HPA quản lý **spec.replicas** thường hợp lý hơn việc cả hai liên tục ghi replicas?
2. Sự khác biệt giữa **kubectl apply -f** và **kubectl apply --server-side -f** là gì?
3. Khi xem **metadata.managedFields**, bạn tìm các thông tin nào để xác định manager đang sở hữu field?
4. Manager A sở hữu **data.logLevel = info**. Manager B SSA giá trị **debug** mà không dùng force sẽ gặp kết quả gì?
5. Nếu B áp dụng **data.logLevel = info** và trở thành shared owner, điều gì cần cân nhắc trước khi A muốn đổi logLevel?
6. Nếu A loại field từng sở hữu khỏi manifest SSA của mình và không manager khác sở hữu, field trên live object có thể thay đổi ra sao?
7. Vì sao hai manager sửa hai phần tử khác nhau của một list có thể vẫn conflict đối với CRD?
8. **--force-conflicts** thay đổi điều gì và vì sao không nên bật mặc định trong CI/CD?
9. Một lệnh SSA thành công nhưng Pod không Ready. Bạn sẽ tiếp tục kiểm tra những thành phần và trạng thái nào?
10. Vì sao cần phân biệt lỗi 409 do ownership với lỗi 409 do **resourceVersion**?

**Ghi nhớ:** **Server-Side Apply** là cách khai báo desired state qua Kubernetes API với cơ chế **quản lý ownership theo field**. **metadata.managedFields** giúp nhận biết bên quản lý, còn lỗi conflict buộc các bên làm rõ trách nhiệm trước khi thay đổi giá trị. Quy trình an toàn là **xem context và quyền → xem managedFields → diff/dry-run → áp dụng với manager ổn định → kiểm tra rollout và trạng thái thực tế**.
