# Cập nhật selector không hợp lệ và nguy cơ selector chồng lấn

Trong Kubernetes, **Deployment** và **ReplicaSet** dùng **label selector** để xác định những đối tượng nằm trong phạm vi quản lý. Selector là một phần quan trọng của *desired state*: nó quyết định controller nên duy trì tập Pod nào. Chọn nhầm selector có thể dẫn tới hai dạng lỗi khác nhau:

1. **Yêu cầu bị API server từ chối** khi tạo Deployment với selector không khớp Pod template, hoặc cố sửa **spec.selector** của một Deployment đã tồn tại.
2. **Yêu cầu vẫn hợp lệ nhưng nguy hiểm về vận hành** khi selector của các controller độc lập chồng lấn. Kubernetes thường không tự ngăn tất cả kiểu chồng lấn xuyên đối tượng; chúng có thể gây tranh chấp khi nhận quản lý đối tượng chưa có owner, tạo replica ngoài dự kiến hoặc khiến Service, PDB và các công cụ khác chọn nhầm Pod.

Bài học thuộc chương **ReplicaSet và Deployment** trong module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Chủ đề gắn với cơ chế điều phối Kubernetes từ Pod, Deployment và Service tới networking, scheduling, lưu trữ, RBAC và autoscaling. Mục tiêu không chỉ là sửa YAML hợp lệ, mà còn đảm bảo rollout, giám sát và thay đổi workload an toàn theo nguyên tắc **trạng thái mong muốn**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích quan hệ **Deployment → ReplicaSet → Pod**, selector, Pod template và **ownerReferences**.
- Viết và đọc **matchLabels**, **matchExpressions**, đồng thời xác định selector có thể khớp những Pod nào.
- Hiểu vì sao **Deployment.spec.selector** của API **apps/v1** là **immutable** sau khi tạo và vì sao Pod template phải khớp selector đó.
- Phân biệt **selector không hợp lệ** với **selector hợp lệ nhưng chồng lấn**; biết giới hạn phát hiện của validation API.
- Nhận diện tác động của selectors đối với ReplicaSet adoption, Service routing, EndpointSlice, HPA, PDB và rolling update.
- Chuyển sang bộ selector mới bằng **Deployment mới + kiểm tra readiness + chuyển Service có kiểm soát**, thay vì cố sửa selector của Deployment cũ.
- Thực hành dùng **kubectl diff**, **--dry-run=server**, labels, ownerReferences và EndpointSlice để kiểm tra trước/sau thay đổi.

## 2. Cơ chế Deployment, ReplicaSet và Pod

Một Deployment mô tả desired state của một workload theo nhóm replica. Deployment controller tạo và quản lý **ReplicaSet**; ReplicaSet controller tạo và duy trì **Pod**. Khi thay **Pod template**, Deployment có thể tạo ReplicaSet mới để thực hiện rollout.

~~~mermaid
flowchart TD
    D["Deployment: web"] -->|ownerReferences| R1["ReplicaSet: web-v1"]
    D -->|ownerReferences| R2["ReplicaSet: web-v2"]
    R1 -->|ownerReferences| P1["Pod v1 - A"]
    R1 -->|ownerReferences| P2["Pod v1 - B"]
    R2 -->|ownerReferences| P3["Pod v2 - C"]
    R2 -->|ownerReferences| P4["Pod v2 - D"]
    S["Service: web"] -->|selector theo nhãn Pod| P1
    S -->|selector theo nhãn Pod| P2
    S -->|selector theo nhãn Pod| P3
    S -->|selector theo nhãn Pod| P4
~~~

Sơ đồ là mô hình khái niệm trong lúc rolling update. ReplicaSet cũ và mới có thể cùng tồn tại tạm thời, tùy chiến lược rollout, readiness và lịch sử revision.

Ba khái niệm rất dễ bị nhầm:

| Thành phần | Vai trò | Có phải bằng chứng sở hữu không? |
| --- | --- | --- |
| **metadata.labels** của Pod | Phân loại Pod để chọn theo điều kiện | **Không**; nhiều Pod khác owner có thể dùng chung nhãn |
| **spec.selector** của Deployment/ReplicaSet | Xác định phạm vi đối tượng mà controller quan tâm | **Là điều kiện lựa chọn, không phải quan hệ owner duy nhất** |
| **metadata.ownerReferences** | Liên kết Pod với ReplicaSet và ReplicaSet với Deployment, bao gồm UID của owner | **Có**, đây là quan hệ sở hữu mà controller và garbage collector dùng |

Một Pod có label **app=web** không tự trở thành con của Deployment **web**. Controller phải xét cả selector và quan hệ ownership. Điều này giải thích tại sao selector chồng lấn có thể tiềm ẩn rủi ro dù hai ReplicaSet vẫn đang sở hữu những Pod riêng.

### 2.1. Selector của Deployment và ReplicaSet không giống selector của Service

- **Deployment.spec.selector** dùng cấu trúc **LabelSelector**, có **matchLabels** và **matchExpressions**.
- **ReplicaSet.spec.selector** cũng là LabelSelector; ReplicaSet controller quản lý Pod phù hợp theo quy tắc ownership.
- **Service.spec.selector** là map khóa/giá trị kiểu **equality**, không hỗ trợ matchExpressions.
- **Service** tìm Pod backend bằng nhãn trong namespace của Service; không yêu cầu Pod phải thuộc một Deployment cụ thể.

Vì vậy, hai Deployment quản lý Pod độc lập nhưng dùng chung **app=web** có thể vẫn vận hành ở cấp controller; tuy nhiên một Service chỉ chọn **app=web** có thể đưa traffic vào **cả hai nhóm Pod**, ngay cả khi nhóm thứ hai là worker hoặc phiên bản thử nghiệm.

## 3. Cú pháp selector và những điều kiện phải thỏa

Ví dụ Deployment đúng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront-api
  namespace: staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: storefront
      app.kubernetes.io/instance: checkout-staging
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: storefront
        app.kubernetes.io/instance: checkout-staging
        app.kubernetes.io/component: api
        app.kubernetes.io/version: "1.4.0"
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - containerPort: 80
~~~

Ở đây, **spec.template.metadata.labels** có đầy đủ ba nhãn mà **spec.selector.matchLabels** yêu cầu. Nhãn bổ sung **app.kubernetes.io/version** không gây lỗi vì selector không đòi Pod phải chỉ có đúng ba nhãn.

### 3.1. matchLabels và matchExpressions

**matchLabels** biểu diễn các phép bằng nhau, kết hợp bằng **AND**.

~~~yaml
selector:
  matchLabels:
    app.kubernetes.io/name: storefront
    app.kubernetes.io/component: api
~~~

**matchExpressions** cho phép In, NotIn, Exists và DoesNotExist:

~~~yaml
selector:
  matchLabels:
    app.kubernetes.io/name: storefront
  matchExpressions:
    - key: app.kubernetes.io/component
      operator: In
      values: ["api", "gateway"]
    - key: environment
      operator: NotIn
      values: ["production"]
~~~

Các biểu thức được kết hợp theo **AND**; trong điều kiện In, các giá trị trong danh sách được hiểu là **OR** của cùng một khóa. Chú ý:

- **NotIn** khớp cả đối tượng **không có khóa** tương ứng.
- **DoesNotExist** chọn các đối tượng thiếu khóa; một nhãn bị thêm về sau có thể làm Pod rời tập lựa chọn.
- Selector của Deployment **apps/v1** phải hợp lệ và **không rỗng**.
- Không thể tạo một Pod template thỏa một selector tự mâu thuẫn, ví dụ cùng khóa vừa bằng **api** vừa bắt buộc bằng **worker**.

Một thiết kế an toàn thường dùng các khóa ổn định: **app.kubernetes.io/name**, **app.kubernetes.io/instance**, **app.kubernetes.io/component**. Không nhất thiết dùng mọi khóa cho mọi trường hợp; điều quan trọng là selector đủ hẹp để tách workload độc lập và đủ ổn định qua rollout.

### 3.2. Selector và Pod template phải khớp

Ví dụ **không hợp lệ** ngay lúc tạo Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invalid-api
  namespace: staging
spec:
  replicas: 1
  selector:
    matchLabels:
      app: storefront
      component: api
  template:
    metadata:
      labels:
        app: storefront
        component: worker
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
~~~

Selector yêu cầu **component=api** nhưng Pod template lại khai báo **component=worker**. API server sẽ từ chối vì selector không khớp nhãn của template; không có chuyện Deployment được tạo rồi tự đổi label của Pod cho phù hợp.

**Lưu ý:** Label trên **metadata.labels của chính Deployment** không thay thế nhãn **spec.template.metadata.labels**. Điều kiện khớp được xác minh với Pod template, không phải tên hoặc labels của Deployment object.

## 4. Vì sao spec.selector của Deployment là immutable?

Trong API **apps/v1**, **Deployment.spec.selector** là trường **bất biến sau khi object được tạo**. Tính bất biến bảo vệ ranh giới quản lý: nếu một controller đang chịu trách nhiệm duy trì số lượng Pod trên tập **A**, cho phép nó bất ngờ chuyển sang tập **B** có thể khiến Pod cũ bị bỏ rơi hoặc nhóm controller khác bị ảnh hưởng.

Ví dụ ban đầu:

~~~yaml
spec:
  selector:
    matchLabels:
      app: storefront
      track: blue
  template:
    metadata:
      labels:
        app: storefront
        track: blue
~~~

Sau khi Deployment tồn tại, thử sửa cả selector và Pod template thành:

~~~yaml
spec:
  selector:
    matchLabels:
      app: storefront
      track: green
  template:
    metadata:
      labels:
        app: storefront
        track: green
~~~

Dù **selector mới khớp Pod template mới**, request cập nhật **Deployment.spec.selector** vẫn bị từ chối vì trường này immutable. Lỗi thường ở dạng:

~~~text
Deployment.apps "storefront" is invalid:
  spec.selector: Invalid value: ... field is immutable
~~~

Thông điệp thực tế, tên field và mã lỗi phụ thuộc API server/kubectl. Một request không hợp lệ về schema hoặc tính bất biến thường được trả **422 Unprocessable Entity**, nhưng hãy đọc lỗi chi tiết thay vì suy từ mã chung.

### 4.1. Những gì còn cập nhật được?

Trong Deployment hiện hữu, bạn thường có thể sửa:

- **spec.replicas** để scale số bản sao.
- **spec.template.spec.containers[*].image**, env, resources, command hoặc nhiều field Pod template khác; sửa template thường kích hoạt rollout.
- **spec.template.metadata.labels/annotations**, với điều kiện **selector cũ vẫn khớp** các nhãn bắt buộc.
- **spec.strategy** và những trường Deployment khác nếu API cho phép.
- **metadata.labels/annotations** trên chính Deployment, theo ràng buộc API/policy.

Bạn **không** được biến một selector hiện hữu thành selector khác bằng cách đồng thời sửa template. Nếu muốn thay nhãn bổ sung không nằm trong selector, có thể chỉnh Pod template rồi rollout, nhưng phải xét ảnh hưởng lên Service, NetworkPolicy và công cụ quan sát.

### 4.2. Vì sao không dùng --force để sửa cho xong?

Một số cú pháp như **kubectl replace --force** thực chất thực hiện **xóa và tạo lại** đối tượng, không biến trường immutable thành mutable. Hệ quả có thể gồm:

- Đối tượng Deployment có **UID mới**, quan hệ owner và history thay đổi.
- Tài nguyên con/Pod có thể bị xóa hoặc tạo lại theo chính sách propagation.
- Gián đoạn traffic, thay đổi số replicas hoặc ảnh hưởng tới HPA/PDB.
- Rủi ro đặc biệt nếu có PVC, ứng dụng stateful, finalizer hoặc automation khác.

Đừng dùng delete/recreate vô kiểm soát trên production để “vượt” lỗi immutable. Khi cần đổi phạm vi selector, hãy lập kế hoạch **di trú workload**.

## 5. Selector chồng lấn: hợp lệ về API chưa chắc an toàn

Xét hai Deployment trong cùng namespace:

~~~text
Deployment A: selector app=storefront
Deployment B: selector app=storefront,component=worker
~~~

Một Pod với:

~~~yaml
metadata:
  labels:
    app: storefront
    component: worker
~~~

sẽ **khớp cả A lẫn B về mặt biểu thức label selector**. API server có thể chấp nhận từng Deployment vì selector của chúng tự hợp lệ và khớp Pod template riêng. Kubernetes **không cung cấp bảo đảm validation tổng quát rằng mọi Deployment trong namespace phải có selector tách biệt**.

Cần phân biệt hai lớp hậu quả:

1. **Ownership/controller:** một Pod đã có **controller ownerReference** hợp lệ không thường bị controller khác tự ý chiếm. Nhưng Pod hoặc ReplicaSet **chưa có owner** có thể được controller phù hợp nhận quản lý (*adopt*), dẫn đến kết quả khó đoán khi các selector chồng lấn.
2. **Chọn Pod bằng nhãn ở tài nguyên khác:** Service, PDB, NetworkPolicy và các truy vấn **kubectl -l** có thể chọn **cả Pod của A và B**, bất kể ownerReferences. Đây là lỗi phổ biến và dễ quan sát nhất.

Vì vậy, **selector chồng lấn không đồng nghĩa hai Deployment luôn giành giật chính những Pod đã có owner**. Nguy cơ phụ thuộc hoàn cảnh: có đối tượng orphan hay không, ownerReferences hiện hữu, bản chất selector và các tài nguyên đang dùng chúng.

~~~mermaid
flowchart TD
    A["Deployment A: app=storefront"] -->|Khớp về nhãn| PA["Pod API"]
    A -. "Cũng khớp" .-> PW["Pod worker"]
    B["Deployment B: app=storefront, component=worker"] -->|Khớp về nhãn| PW
    SA["Service API: app=storefront"] -->|Có thể chọn sai| PW
    SA -->|Chọn| PA
    O["ownerReferences"] -->|Xác định chủ sở hữu controller thực tế| PA
    O -->|Xác định chủ sở hữu controller thực tế| PW
~~~

### 5.1. Tình huống 1 — Hai ReplicaSet có selector chồng lấn

ReplicaSet có thể quan sát Pod khớp selector nhưng chỉ nhận quản lý các Pod phù hợp theo quy tắc ownership. Nếu Pod orphan cùng khớp nhiều ReplicaSet, có thể xảy ra tranh chấp adoption. Khi đó số lượng Pod controller tính vào desired replicas, việc tạo mới/xóa bớt và quan hệ owner có thể khác mong đợi.

**Thực hành:** không thiết kế hai ReplicaSet độc lập cùng nhắm vào một tập Pod có khả năng chứa orphan. Để controller do Deployment tạo quản lý các ReplicaSet của nó; đừng sửa ownerReferences thủ công để “chuyển” một Pod.

### 5.2. Tình huống 2 — Hai Deployment có selector hợp lệ nhưng giống nhau

Ví dụ:

~~~yaml
# Deployment alpha
spec:
  selector:
    matchLabels:
      app: shared
  template:
    metadata:
      labels:
        app: shared
~~~

Và:

~~~yaml
# Deployment beta
spec:
  selector:
    matchLabels:
      app: shared
  template:
    metadata:
      labels:
        app: shared
~~~

Hai đoạn trên chỉ minh họa phần selector/template; mỗi Deployment thực tế cần các field bắt buộc khác. Chúng có thể cùng hợp lệ riêng lẻ nhưng là **thiết kế không an toàn** cho hai controller độc lập trong cùng namespace.

Kubernetes có cơ chế ownerReferences nhằm hạn chế chiếm Pod đã có owner; điều đó **không phải lý do chấp nhận selector chồng lấn**. Rủi ro gồm cạnh tranh nhận tài nguyên orphan, việc các automation hoặc người vận hành chọn nhầm tập Pod, và khó phân định trách nhiệm khi khắc phục sự cố.

### 5.3. Tình huống 3 — Service chọn nhầm hai release

Một Service chọn:

~~~yaml
spec:
  selector:
    app.kubernetes.io/name: storefront
~~~

Trong namespace có hai Deployment:

~~~text
storefront-blue:  name=storefront, track=blue
storefront-green: name=storefront, track=green
~~~

Service sẽ chọn **cả blue và green** nếu các Pod đáp ứng selector và điều kiện endpoint. Đây có thể là chủ đích khi canary, nhưng nguy hiểm nếu green đang thử nghiệm, chưa tương thích schema hoặc cần cô lập hoàn toàn.

Để chỉ chọn blue:

~~~yaml
spec:
  selector:
    app.kubernetes.io/name: storefront
    training.example.com/track: blue
~~~

**Service.spec.selector là mutable** đối với trường hợp cập nhật selector thông thường, khác với **Deployment.spec.selector**. Có thể chuyển Service từ blue sang green sau khi Pod green Ready và đáp ứng điều kiện phát hành, thay vì cố sửa Deployment selector.

### 5.4. Tình huống 4 — PDB và NetworkPolicy cũng bị ảnh hưởng

Một **PodDisruptionBudget** với selector quá rộng có thể tính cả Pod worker hoặc release khác vào ngân sách gián đoạn tự nguyện. Một **NetworkPolicy** dùng podSelector quá rộng có thể bảo vệ sai tập Pod hoặc cho phép/giới hạn sai nhóm lưu lượng.

Đặc biệt:

- **NetworkPolicy.spec.podSelector: {}** chọn mọi Pod trong namespace.
- **Service.spec.selector: {}** hoặc không có selector không tự động chọn tất cả Pod.
- Với **policy/v1 PodDisruptionBudget**, selector rỗng có thể chọn mọi Pod trong namespace, khác hành vi của một số API version cũ.

Ngữ nghĩa selector rỗng và phạm vi lựa chọn phải được kiểm tra theo **kind/API version**, không suy ra từ một manifest khác.

## 6. pod-template-hash và lý do không tự sửa nhãn do Deployment quản lý

Khi tạo ReplicaSet cho một Pod template, Deployment controller thường bổ sung nhãn **pod-template-hash** để phân biệt các revision. Những ReplicaSet thuộc một Deployment có thể dùng chung selector cơ sở của Deployment nhưng có selector cụ thể hơn nhờ hash.

Ví dụ khái niệm:

~~~text
Deployment web selector: app=web

ReplicaSet revision cũ selector:
  app=web, pod-template-hash=aaa

ReplicaSet revision mới selector:
  app=web, pod-template-hash=bbb
~~~

Điều này giúp các ReplicaSet của **cùng một Deployment** quản lý các Pod riêng qua các revision. Nhưng không vì thế mà hai Deployment độc lập dùng selector chồng lấn trở thành thiết kế an toàn.

**Không tự chọn cố định pod-template-hash trong selector Service**, trừ khi bạn đang thiết kế routing theo revision với đầy đủ kiểm soát. Hash thay đổi khi Pod template đổi; Service chọn hash cũ có thể bỏ lỡ Pod mới trong rolling update.

Không chỉnh thủ công nhãn hash trên Pod do Deployment quản lý. Hãy thay đổi **spec.template** đúng quy trình và quan sát các ReplicaSet mới/cũ.

## 7. Thiết kế label để tránh chồng lấn

Một bộ nhãn thường hữu ích:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: storefront
    app.kubernetes.io/instance: checkout-staging
    app.kubernetes.io/component: api
    training.example.com/track: blue
    environment: staging
~~~

| Nhãn | Vai trò | Khi nào nên đưa vào selector? |
| --- | --- | --- |
| **app.kubernetes.io/name** | Tên ứng dụng | Hầu như luôn dùng, nhưng một mình có thể quá rộng |
| **app.kubernetes.io/instance** | Lần triển khai/release | Khi nhiều release cùng namespace |
| **app.kubernetes.io/component** | Vai trò API, worker, cache... | Khi một ứng dụng có nhiều loại Pod |
| **training.example.com/track** | Phân biệt blue/green trong lab | Khi cần hai nhóm Pod không chồng lấn |
| **environment** | Nhóm môi trường | Khi không thể dựa hoàn toàn vào namespace |
| **app.kubernetes.io/version** | Phiên bản binary ứng dụng | Thận trọng: giá trị thay đổi qua rollout |

Đừng đặt nhãn **version** hoặc nhãn hash làm điều kiện bắt buộc của selector Deployment nếu định cập nhật giá trị đó trong Pod template về sau: selector Deployment immutable và Pod template mới vẫn phải khớp selector cũ. Muốn quản lý nhiều phiên bản, dùng nhãn **ổn định** cho phạm vi controller và nhãn version có thể thay đổi bên ngoài selector.

### 7.1. Selector càng hẹp càng tốt?

Không hoàn toàn. Selector cần **đủ hẹp để loại workload khác**, nhưng **không quá hẹp đến mức phá rollout hợp lệ**.

Ví dụ:

- **app=storefront**: có thể quá rộng nếu chứa cả api và worker.
- **app=storefront,component=api,instance=checkout-staging**: thường phù hợp để nhận diện API release cụ thể.
- Thêm **version=1.4.0** vào selector Deployment: dễ gây vấn đề khi muốn nâng version lên 1.5.0.
- Thêm **pod-template-hash=aaa** vào Service selector: dễ mất Pod mới ở lần rollout sau.

Thực hành tốt là xác định rõ **những thuộc tính không đổi trong suốt vòng đời của một Deployment**. Các thuộc tính thay đổi theo release nên được đặt ở mức phân loại hoặc quản lý rollout phù hợp, không tùy tiện biến thành selector bất biến.

## 8. Chuyển selector không hợp lệ: chọn đúng chiến lược

Khi phát hiện selector Deployment hiện tại quá rộng hoặc không còn phù hợp, có ba lựa chọn cần phân biệt.

### 8.1. Chỉ thay nhãn ngoài selector: có thể cập nhật Pod template

Nếu Deployment hiện tại có:

~~~yaml
selector:
  matchLabels:
    app: storefront
    component: api
~~~

Bạn có thể bổ sung nhãn **training.example.com/track: blue** vào **spec.template.metadata.labels** trong khi giữ nguyên các nhãn bắt buộc **app=storefront** và **component=api**. Điều này thay Pod template, kích hoạt rollout mới và giữ Deployment selector cũ.

Nhưng đây **không phải** cách sửa selector quá rộng. Deployment vẫn chọn theo **app=storefront,component=api**; việc thêm nhãn mới vào Pod không làm Deployment selector trở nên hẹp hơn.

### 8.2. Muốn đổi đúng spec.selector: tạo Deployment mới

Khi điều kiện lựa chọn phải đổi, ví dụ từ:

~~~yaml
matchLabels:
  app: storefront
~~~

sang:

~~~yaml
matchLabels:
  app: storefront
  component: api
  training.example.com/track: green
~~~

hãy tạo **Deployment mới** với **tên riêng**, selector hợp lệ và Pod template khớp. Sau khi Pod mới Ready và được kiểm thử, chuyển Service hoặc routing có kiểm soát, rồi giảm/xóa workload cũ theo chính sách.

Việc tạo Deployment mới tránh yêu cầu cập nhật immutable field trên Deployment cũ. Nó cũng cho phép rollback bằng cách giữ deployment cũ tạm thời, nếu capacity và yêu cầu dữ liệu cho phép.

### 8.3. Xóa rồi tạo lại cùng tên: chỉ dùng khi thực sự có kế hoạch

Về mặt API, xóa hoàn toàn Deployment cũ rồi CREATE object có selector mới và cùng tên là tạo **một object mới có UID mới**. Đây không phải update in-place.

Rủi ro cần xét:

- Không còn ReplicaSet/Pod cũ hoặc có giai đoạn không đủ backend.
- Controller khác, HPA hoặc automation tham chiếu tới tên có thể gặp gián đoạn.
- OwnerReferences và revision history thay đổi.
- Các phụ thuộc lưu trữ, network, quota, node capacity và readiness gây rollout dài hoặc lỗi.

Thông thường **Deployment mới + chuyển traffic** minh bạch và an toàn hơn việc force replace. Đừng chỉnh ownerReferences của Pod/ReplicaSet để “chuyển giao” sang Deployment mới nếu không có kế hoạch kỹ thuật rất cụ thể.

## 9. Quy trình di trú an toàn theo blue/green

Giả sử muốn phân biệt API theo nhãn **track**, tránh việc Deployment cũ chọn nhầm Pod của đợt phát hành mới.

~~~mermaid
flowchart LR
    A["Deployment blue: track=blue"] --> P1["Pods blue"]
    B["Deployment green: track=green"] --> P2["Pods green"]
    S["Service: selector track=blue"] --> P1
    G["Kiểm thử green độc lập"] --> P2
    P2 --> C{"Ready, tương thích và được phê duyệt?"}
    C -->|Có| X["Cập nhật Service selector sang green"]
    C -->|Không| Y["Giữ Service trên blue; khắc phục green"]
    X --> P2
~~~

### Bước 1 — Xác nhận hiện trạng

~~~bash
kubectl config current-context
kubectl -n staging get deployments,replicasets,pods --show-labels
kubectl -n staging get service storefront-api -o yaml
kubectl -n staging get endpointslices \
  -l 'kubernetes.io/service-name=storefront-api' -o yaml
~~~

Ghi nhận selector hiện tại, Pod ownerReferences, image version, requests/limits, số replicas, availability và các bên quản lý manifest (GitOps, Helm, operator).

### Bước 2 — Tạo Deployment mới với selector tách biệt

Deployment mới phải có selector mà Pod template của nó đáp ứng. Đảm bảo không chồng lấn với selector của Deployment cũ nếu mục tiêu là phân lập hoàn toàn. **Chỉ thêm nhãn track vào green không đủ**, nếu selector của blue vẫn quá rộng và có thể khớp Pod green; cần chủ động đánh giá giao của hai selector.

Nếu blue selector là **app=storefront**, mọi Pod green có **app=storefront** vẫn khớp selector blue, dù Pod green có nhãn track riêng. Để có hai nhóm selector thực sự rời nhau, có thể:

- Tạo các Deployment mới cho cả **blue-v2** và **green-v2** với selector track cụ thể, rồi di trú dần theo kế hoạch.
- Tách namespace nếu kiến trúc triển khai và routing cho phép.
- Tạm dùng nhãn app phân biệt hoàn toàn trong giai đoạn chuyển đổi, sau đó thống nhất label conventions.
- Bảo đảm các Pod đã thuộc owner đúng và kiểm tra mọi Service/PDB/NetworkPolicy có selector rộng.

Không tuyên bố một hệ thống đã hết overlap chỉ vì đã bổ sung label vào Deployment mới.

### Bước 3 — Kiểm chứng nhóm Pod mới độc lập

~~~bash
kubectl -n staging get pods \
  -l 'app.kubernetes.io/name=storefront,training.example.com/track=green' \
  -o wide
kubectl -n staging describe deployment storefront-green
kubectl -n staging get events --sort-by=.metadata.creationTimestamp
~~~

Kiểm tra Pod Ready, log, metrics và truy cập thử thông qua Service thử nghiệm hoặc cơ chế kiểm tra có kiểm soát.

### Bước 4 — Chuyển Service sau khi đã sẵn sàng

Service selector thường có thể cập nhật để chuyển backend. Cần đảm bảo:

- Green Pod đã Ready và port khớp.
- Không có request dài hoặc kết nối chưa xử lý theo chính sách shutdown.
- Các tác vụ nền, schema, cache và tài nguyên bên ngoài tương thích.
- Có phương án trở về blue, và blue còn đủ replicas khi cần rollback.
- Phần DNS/Ingress/NetworkPolicy phù hợp với đường traffic mới.

Cập nhật Service selector không đảm bảo mọi kết nối lâu dài ngay lập tức chuyển đích; cần xem dataplane, connection tracking và quá trình drain.

### Bước 5 — Dọn dẹp theo kiểm soát

Chỉ scale down hoặc xóa Deployment cũ khi traffic và metrics đã ổn định, đã xét rollback window, PDB, quota, PVC và các controller còn tham chiếu tới nó.

## 10. Lab an toàn: selector bất biến, blue/green không chồng lấn và chuyển Service

Lab này **không tạo ra hai Deployment có selector chồng lấn** để tránh tranh chấp thật. Thay vào đó, ta tạo blue và green với selector tách biệt, rồi thử sửa selector của blue **bằng server dry-run** để thấy validation từ chối. Sau đó chuyển Service từ blue sang green qua manifest có kiểm soát.

**Điều kiện:** Cluster thử nghiệm, kubectl đã đăng nhập context đúng, quyền tạo namespace/Deployment/Service hoặc namespace lab được cấp. Image minh họa là **nginx:1.27.5**; cần khả năng pull image và node phù hợp.

### Bước 1 — Xác nhận context, tạo namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace selector-overlap-lab
kubectl auth can-i create deployments -n selector-overlap-lab
kubectl auth can-i create services -n selector-overlap-lab
~~~

Nếu namespace đã tồn tại, xác nhận nó thuộc phạm vi lab của bạn. Nếu thiếu quyền tạo namespace, dùng namespace thử nghiệm được cấp, đổi tất cả **metadata.namespace** và lệnh **-n** tương ứng. Không ghi đè workload có cùng tên của người khác.

### Bước 2 — Khai báo blue và Service ban đầu

Lưu file **blue-and-service.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-blue
  namespace: selector-overlap-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: selector-demo
      training.example.com/track: blue
  template:
    metadata:
      labels:
        app.kubernetes.io/name: selector-demo
        training.example.com/track: blue
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: selector-overlap-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: selector-demo
    training.example.com/track: blue
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Tạo qua API server:

~~~bash
kubectl apply --dry-run=server -f blue-and-service.yaml
kubectl apply -f blue-and-service.yaml
kubectl -n selector-overlap-lab rollout status deployment/demo-blue --timeout=120s
kubectl -n selector-overlap-lab get pods --show-labels
~~~

**--dry-run=server** kiểm tra admission/validation mà không lưu object, nhưng không khởi chạy container hoặc chứng minh image sẽ pull thành công.

### Bước 3 — Thử sửa selector Deployment đã tồn tại (chỉ dry-run)

Lưu **blue-invalid-update.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-blue
  namespace: selector-overlap-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: selector-demo
      training.example.com/track: changed
  template:
    metadata:
      labels:
        app.kubernetes.io/name: selector-demo
        training.example.com/track: changed
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
~~~

Chạy:

~~~bash
kubectl apply --dry-run=server -f blue-invalid-update.yaml
~~~

**Kỳ vọng:** API server từ chối do **spec.selector** immutable. Mặc dù template trong file này khớp selector mới, Deployment cũ đã được tạo với **training.example.com/track=blue**. Nếu Cluster báo lỗi khác trước, ví dụ thiếu quyền, phải xử lý điều kiện đó để xác minh được trường bất biến; không cố áp dụng thật để “thử”.

Xác nhận Deployment live vẫn dùng blue:

~~~bash
kubectl -n selector-overlap-lab get deployment demo-blue \
  -o jsonpath='{.spec.selector.matchLabels}{"\n"}'
~~~

### Bước 4 — Tạo Deployment green với selector riêng

Lưu **green.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-green
  namespace: selector-overlap-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: selector-demo
      training.example.com/track: green
  template:
    metadata:
      labels:
        app.kubernetes.io/name: selector-demo
        training.example.com/track: green
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
~~~

~~~bash
kubectl apply --dry-run=server -f green.yaml
kubectl apply -f green.yaml
kubectl -n selector-overlap-lab rollout status deployment/demo-green --timeout=120s
kubectl -n selector-overlap-lab get deployments,replicasets,pods --show-labels
~~~

Hai Deployment trong lab có selector **không chồng lấn** vì một Pod không thể đồng thời mang **training.example.com/track=blue** và **training.example.com/track=green**.

### Bước 5 — Kiểm tra tập Pod mà mỗi selector chọn

~~~bash
kubectl -n selector-overlap-lab get pods \
  -l 'app.kubernetes.io/name=selector-demo' --show-labels

kubectl -n selector-overlap-lab get pods \
  -l 'app.kubernetes.io/name=selector-demo,training.example.com/track=blue' \
  -o wide

kubectl -n selector-overlap-lab get pods \
  -l 'app.kubernetes.io/name=selector-demo,training.example.com/track=green' \
  -o wide
~~~

Lệnh đầu trả **cả blue và green**; đó là mô phỏng nguy cơ của selector Service quá rộng. Hai lệnh sau trả hai tập riêng. Nếu không khớp kết quả dự kiến, kiểm tra Pod labels và rollout trước khi thay đổi Service.

Xem ownerReferences của Pod nếu cần:

~~~bash
kubectl -n selector-overlap-lab get pods \
  -l 'app.kubernetes.io/name=selector-demo' -o yaml
~~~

Các Pod của hai ReplicaSet khác nhau có controller ownerReference khác nhau. Tên hoặc nhãn **app** chung không làm chúng có cùng owner.

### Bước 6 — Xem EndpointSlice trước khi chuyển traffic

~~~bash
kubectl -n selector-overlap-lab get service demo-web -o yaml
kubectl -n selector-overlap-lab get endpointslices \
  -l 'kubernetes.io/service-name=demo-web' -o yaml
~~~

Dự kiến Service đang chọn **blue**. Kiểm tra **endpoints[*].targetRef.name** và **conditions.ready**. Các endpoint chưa Ready không phải tín hiệu đủ để chuyển traffic; cần chờ green đạt điều kiện availability.

### Bước 7 — Chuyển Service sang green bằng manifest

Lưu **service-green.yaml**:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: selector-overlap-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: selector-demo
    training.example.com/track: green
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Thử thay đổi và áp dụng:

~~~bash
kubectl diff -f service-green.yaml
kubectl apply --dry-run=server -f service-green.yaml
kubectl apply -f service-green.yaml
~~~

**kubectl diff** có thể trả mã thoát **1** khi có khác biệt, không đồng nghĩa lỗi áp dụng. Việc đổi **Service.spec.selector** hợp lệ theo những giới hạn API/policy thông thường; khác với đổi **Deployment.spec.selector**.

Xác minh:

~~~bash
kubectl -n selector-overlap-lab get service demo-web -o yaml
kubectl -n selector-overlap-lab get endpointslices \
  -l 'kubernetes.io/service-name=demo-web' -o yaml
kubectl -n selector-overlap-lab get pods \
  -l 'training.example.com/track=green' -o wide
~~~

Kỳ vọng EndpointSlice sẽ phản ánh Pod green, sau khi controller quan sát thay đổi. Một số kết nối đã thiết lập trước đó có thể chưa cắt chuyển tức thì; bài lab chỉ kiểm tra selection/routing mong muốn, không chứng minh mọi kết nối mạng được tái định tuyến đồng bộ.

### Bước 8 — Rollback Service nếu cần

Nếu green gặp sự cố, có thể áp dụng lại **Service từ file blue-and-service.yaml**, nhưng file này còn chứa Deployment blue. Để tránh vô tình sửa Deployment, nên dùng **một manifest riêng chỉ cho Service blue** với selector track=blue trước khi thao tác trên production.

Trong lab, nếu manifest Deployment blue không đổi và được xác nhận rõ, có thể dùng:

~~~bash
kubectl apply --dry-run=server -f blue-and-service.yaml
kubectl apply -f blue-and-service.yaml
kubectl -n selector-overlap-lab get service demo-web -o yaml
~~~

Đối với production, rollback cần căn cứ kết quả kiểm thử, tình trạng blue Pods Ready, tính tương thích dữ liệu và quyết định thay đổi có phê duyệt.

### Bước 9 — Dọn tài nguyên

Chỉ xóa những tài nguyên lab do bạn tạo:

~~~bash
kubectl -n selector-overlap-lab delete service demo-web --ignore-not-found
kubectl -n selector-overlap-lab delete deployment demo-blue --ignore-not-found
kubectl -n selector-overlap-lab delete deployment demo-green --ignore-not-found
~~~

Chỉ xóa namespace nếu bạn đã tạo riêng và xác nhận không có tài nguyên của người khác. Không thử áp dụng **blue-invalid-update.yaml** không có dry-run lên production.

## 11. Xác minh selector và ownership bằng kubectl

Một workflow ngắn trước khi sửa manifest:

### 11.1. Xác định context, resource, namespace

~~~bash
kubectl config current-context
kubectl -n staging get deployments -o wide
kubectl -n staging get replicasets,pods --show-labels
kubectl -n staging get services -o wide
~~~

Cùng một tên Pod hoặc Deployment ở hai namespace là hai tài nguyên riêng. Không dùng lệnh mặc định namespace để cập nhật tài nguyên production khi chưa xác minh context.

### 11.2. Đọc selector và Pod template

~~~bash
kubectl -n staging get deployment storefront-api -o yaml
kubectl -n staging get deployment storefront-api \
  -o jsonpath='{.spec.selector}{"\n"}'
~~~

Đối chiếu selector với **spec.template.metadata.labels** và với các Deployment khác cùng namespace. Không dùng **kubectl get deployments -l app=...** để suy luận Pod selector: lệnh đó lọc **metadata.labels của Deployment object**, không phải **spec.selector**.

### 11.3. Truy vấn tập Pod thực tế

~~~bash
kubectl -n staging get pods -l 'app.kubernetes.io/name=storefront' \
  --show-labels
kubectl -n staging get pods \
  -l 'app.kubernetes.io/name=storefront,app.kubernetes.io/component=api' \
  -o wide
~~~

So kết quả với thiết kế mong muốn. Một tập có đúng số replicas nhưng trộn Pod không đúng vai trò vẫn là lỗi.

### 11.4. Đọc ownerReferences và UID

~~~bash
kubectl -n staging get pod <pod-name> -o yaml
kubectl -n staging get replicaset <replicaset-name> -o yaml
~~~

Tìm:

- **metadata.uid** của Pod/ReplicaSet.
- **metadata.ownerReferences** và cờ **controller: true** nếu có.
- **metadata.labels**, đặc biệt app, instance, component, track và pod-template-hash.
- **metadata.deletionTimestamp** nếu một đối tượng đang xóa.

Không tự sửa **ownerReferences** chỉ để giải quyết xung đột selector khi chưa xác định rõ hệ quả đối với garbage collection.

### 11.5. Xem điều kiện rollout và EndpointSlice

~~~bash
kubectl -n staging rollout status deployment/storefront-api --timeout=180s
kubectl -n staging describe deployment storefront-api
kubectl -n staging get endpointslices \
  -l 'kubernetes.io/service-name=storefront-api' -o yaml
kubectl -n staging get events --sort-by=.metadata.creationTimestamp
~~~

Một Deployment có **Available=True** không chứng minh Service đang trỏ đến đúng nhóm Pod. Phải kiểm tra cả selector của Service, EndpointSlice và readiness.

## 12. Lưu ý RBAC, GitOps và Server-Side Apply

**Selector immutable không phải vấn đề thiếu quyền.** Nếu API server trả lỗi trường bất biến, cấp thêm RBAC hoặc đổi **--field-manager** không biến selector thành trường cập nhật được. Với **403 Forbidden**, đó lại là vấn đề phân quyền/policy cần xử lý riêng.

Cơ chế **Server-Side Apply (SSA)** theo dõi field ownership trong **metadata.managedFields**. Nó giúp phân biệt bên nào đang quản lý selector, template hoặc metadata, nhưng không vượt qua validation immutable.

~~~bash
kubectl -n staging get deployment storefront-api -o yaml --show-managed-fields
kubectl auth can-i patch deployments -n staging
kubectl diff --server-side --field-manager=gitops -f deployment.yaml
kubectl apply --server-side --dry-run=server \
  --field-manager=gitops -f deployment.yaml
~~~

Nếu selector hiện tại immutable, **--force-conflicts** của SSA có thể chuyển field ownership khi phù hợp nhưng **không cho phép thay đổi một trường bị API validation cấm**. Không dùng **--force-conflicts** hoặc **--force** để lách quy tắc.

Khi một Deployment do GitOps, Helm hoặc operator quản lý, việc chỉnh trực tiếp ngoài nguồn chính có thể bị đồng bộ trở lại. Hãy sửa manifest nguồn, phối hợp thay đổi nhiều Deployment/Service trong một kế hoạch di trú và theo dõi tác động thực tế.

## 13. HPA, scheduling, PDB và storage khi tách Deployment

### 13.1. Autoscaling

**HPA.spec.scaleTargetRef** trỏ tới workload cụ thể, không tự chuyển sang Deployment mới chỉ vì Pod có cùng labels. Khi di trú blue/green, cần xác định HPA nào điều chỉnh blue và HPA nào sẽ điều chỉnh green.

Nếu cả hai Deployment giữ nhiều replicas để rollback, cần tính tổng capacity trong giai đoạn trùng lặp. HPA không tự tạo node đúng architecture hoặc volume phù hợp. Trong một số hệ thống, cần cấu hình HPA mới trước khi chuyển traffic; ở hệ thống khác, có thể sử dụng số replicas tĩnh trong giai đoạn thử nghiệm.

### 13.2. Scheduling và tài nguyên node

Deployment green tạo Pod mới, phải được scheduler gán node theo **nodeSelector/affinity, taints/tolerations, requests/limits** và capacity thực tế. Một selector được thiết kế đúng vẫn có thể dẫn tới rollout Pending vì thiếu tài nguyên.

Đặc biệt khi chuyển sang Linux ARM64, Windows hoặc node có GPU, cần xác minh **image platform, runtime, CNI/CSI, PV topology** và tài nguyên node; selector Deployment không giúp giải quyết điều kiện platform.

### 13.3. PodDisruptionBudget và rollout strategy

PDB chọn Pod bằng label selector và quản lý một số tình huống **voluntary disruption** qua eviction. Nếu PDB chọn nhầm cả blue/green, ngân sách có thể không phản ánh availability của từng nhóm. Khi triển khai, cũng cần xem **Deployment.maxSurge, maxUnavailable**, readiness và tốc độ Pod mới Ready; không coi PDB là cơ chế bảo đảm cho mọi thao tác Deployment rolling update.

### 13.4. Storage và dữ liệu

Nếu ứng dụng gắn PersistentVolumeClaim hoặc có dữ liệu stateful, tạo hai Deployment cùng lúc có thể vi phạm giới hạn mount/access mode hoặc gây xung đột writer. **Không dùng blue/green song song cho stateful workload chỉ dựa trên ví dụ nginx này.**

Phải xem storage class, PVC access mode, schema migration, dữ liệu trong bộ nhớ, session, producer/consumer semantics và khả năng chạy đồng thời trước khi chuyển traffic hoặc scale down.

## 14. Chẩn đoán lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hướng xác minh |
| --- | --- | --- |
| **spec.selector: field is immutable** | Đang sửa selector Deployment đã tồn tại | Xem spec.selector live và manifest; tạo Deployment mới nếu cần đổi |
| **selector does not match template labels** | Pod template thiếu/sai nhãn bắt buộc | So spec.selector với spec.template.metadata.labels |
| **AlreadyExists** khi tạo Deployment mới | Tên đã dùng trong namespace | Kiểm tra kind/namespace/name và UID, chọn tên riêng |
| Hai Deployment hợp lệ nhưng Pod/traffic không đúng | Selectors chồng lấn hoặc Service selector quá rộng | Liệt kê Pod theo label, xem ownerReferences và Service selector |
| HPA scale nhầm hoặc không scale Deployment mới | scaleTargetRef còn trỏ workload cũ | Kiểm tra HPA và workload đích |
| Service chọn cả blue và green | Chỉ chọn app label chung | Thêm track/instance vào Service selector theo chính sách |
| Service không còn endpoint sau chuyển | Green Pod chưa Ready, nhãn sai, port mismatch | Pod readiness, EndpointSlice, Service selector/targetPort |
| Deployment rollout không hoàn tất | Pod Pending, ImagePullBackOff, CrashLoopBackOff, readiness lỗi | rollout status, describe Deployment/Pod, events |
| ReplicaSet/Pod orphan hoặc số lượng bất thường | Lịch sử ownerReferences, xóa với orphan propagation, overlap | Đọc ownerReferences, controller events, desired replicas |
| PATCH trả **403 Forbidden** | RBAC hoặc admission policy | Xem context, identity, verb/resource/namespace |
| PATCH trả **409 Conflict** | Đồng thời cập nhật hoặc SSA ownership | Đọc resourceVersion, managedFields và lỗi chi tiết |
| Sửa manifest xong bị đổi lại | GitOps/Helm/operator là nguồn desired state chính | Kiểm tra reconciliation và cập nhật đúng nguồn cấu hình |
| Blue/green cùng kéo PVC gây lỗi | Mount/access mode hoặc giới hạn storage | Xem PVC/PV, CSI events, topology và thiết kế writer |

### 14.1. Phân biệt ba lỗi dễ lẫn

**Lỗi A — API từ chối selector không hợp lệ**

Manifest yêu cầu selector đã đổi ở Deployment hiện hữu. Giải pháp là giữ selector hoặc tạo Deployment mới. Không cố PATCH nhiều lần với các cách viết YAML khác nhau mà cùng một ý định bị cấm.

**Lỗi B — API chấp nhận nhưng quản lý không như mong đợi**

Hai Deployment có selector đều hợp lệ nhưng khớp chung Pod. Kiểm tra **ownerReferences**, labels, ReplicaSet và Service; cần thiết kế lại ranh giới của controller. Không kết luận mọi Pod sẽ bị controller khác chiếm vì Kubernetes có quy tắc controller owner.

**Lỗi C — Controller chạy đúng nhưng Service nhận sai backend**

Deployment/ReplicaSet có thể quản lý đúng Pod của mình, trong khi Service quá rộng chọn cả hai nhóm. Giải pháp nằm ở **Service.spec.selector**, readiness, EndpointSlice và quy trình traffic migration chứ không nhất thiết ở Deployment.spec.selector.

## 15. Checklist trước khi tạo hoặc đổi phạm vi controller

Trước khi áp dụng một selector mới, cần trả lời:

1. **Selector có khớp Pod template không?** So từng matchLabels/matchExpressions, không chỉ nhìn tên Deployment.
2. **Đây là CREATE hay UPDATE?** Nếu UPDATE một Deployment đã tồn tại, không định thay spec.selector.
3. **Selector có chồng lấn với Deployment/ReplicaSet khác cùng namespace không?** Kiểm tra các Pod labels dự kiến và hiện có.
4. **Có Pod/ReplicaSet orphan có thể bị controller nhận quản lý không?** Xem ownerReferences trước khi làm sạch tài nguyên.
5. **Service, PDB, NetworkPolicy nào đang dùng các nhãn đó?** Không chỉ xem một tài nguyên.
6. **Có chọn cố định version hoặc pod-template-hash không?** Đánh giá nguy cơ rollout sau này.
7. **ReplicaSet cũ và mới có thể cùng tồn tại an toàn không?** Xem database, sessions, PVC, side effects và capacity.
8. **Đã kiểm tra --dry-run=server và diff chưa?** Xử lý validation/admission trước khi tạo thay đổi.
9. **Có đủ capacity, image, quota, network và storage để tạo Pod mới không?**
10. **Đã kiểm tra readiness, EndpointSlice, SLO và kế hoạch rollback chưa?**
11. **Nguồn desired state thuộc ai?** GitOps, Helm, operator hay người vận hành; tránh thay đổi bị ghi đè.
12. **Khi dọn Deployment cũ, có kiểm soát owner, finalizer và garbage collection không?**

**Quy tắc thực hành:** giữ selector của một Deployment ổn định trong vòng đời object; bảo đảm các controller độc lập có phạm vi selector đủ phân biệt; khi cần thay đổi ranh giới lựa chọn, hãy dùng object mới và chuyển lưu lượng có kiểm soát.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Đổi selector cùng Pod template sẽ được chấp nhận” | Deployment.spec.selector của apps/v1 immutable kể cả khi template mới khớp |
| “Nếu API nhận hai Deployment thì selectors chắc chắn không chồng lấn” | API không đảm bảo kiểm tra hết chồng lấn giữa những controller độc lập |
| “Hai controller selector chồng lấn sẽ luôn chiếm Pod của nhau” | OwnerReferences hạn chế chiếm Pod đã có owner, nhưng orphan/adoption và các tài nguyên khác vẫn là rủi ro |
| “Selector có nhãn app giống nhau nghĩa là cùng owner” | Cần kiểm tra metadata.ownerReferences và UID |
| “Thêm track=green vào Pod là đủ sửa selector quá rộng của Deployment blue” | Selector blue vẫn giữ nguyên và có thể khớp Pod green |
| “Selector của Service và Deployment là cùng một field có quy tắc cập nhật giống nhau” | Service.spec.selector thường mutable; Deployment.spec.selector immutable |
| “Service phải chọn đúng y hệt selector Deployment” | Service chọn Pod backend theo nhu cầu routing; nên nhất quán nhưng không bắt buộc giống hệt |
| “Một Service chỉ chọn Pod của Deployment cùng tên” | Service chọn theo nhãn, không theo Deployment owner |
| “pod-template-hash là label ổn định cho mọi rollout” | Hash thay đổi theo template; không nên phụ thuộc lâu dài khi routing thông thường |
| “--force-conflicts vượt được immutable validation” | SSA force xử lý ownership conflict, không vượt schema/immutable |
| “kubectl replace --force chỉ là update mạnh hơn” | Có thể xóa và tạo lại object, đổi UID và ảnh hưởng workload |
| “Rollout thành công nghĩa traffic đã về đúng Pod” | Cần kiểm tra Service selector, EndpointSlice, readiness và kết quả người dùng |

## 17. Câu hỏi tự kiểm tra

1. Vì sao một Deployment **apps/v1** không cho sửa **spec.selector** sau khi tạo, kể cả khi Pod template mới khớp selector mới?
2. Selector **app=storefront** và **app=storefront,component=worker** có chồng lấn không? Pod nào có thể khớp cả hai?
3. Kubernetes có tự động từ chối mọi cặp Deployment có selector chồng lấn không? Vì sao không nên dựa vào validation để chứng minh thiết kế an toàn?
4. **ownerReferences** khác **metadata.labels** và **spec.selector** ở điểm nào?
5. Một Pod đã thuộc ReplicaSet A có bị ReplicaSet B chiếm ngay chỉ vì selector B cũng khớp nhãn không? Điều gì có thể xảy ra với Pod orphan?
6. Tại sao thêm **track=green** vào Pod template mới chưa đủ để làm selector **app=storefront** của Deployment cũ trở nên tách biệt?
7. Khi sửa **Pod template** nhưng không sửa **Deployment selector**, nhãn nào phải được giữ nguyên để API chấp nhận?
8. Khi di trú sang một Deployment green, cần kiểm chứng những điều gì trước khi đổi Service selector?
9. Vì sao không nên dùng **pod-template-hash** làm selector Service cho một workload rolling update thông thường?
10. HPA và PDB có thể chịu tác động như thế nào khi triển khai hai Deployment blue/green cùng namespace?
11. Khi lỗi **field is immutable** xuất hiện, vì sao **--force-conflicts** hoặc tăng quyền RBAC không phải giải pháp?
12. Một Deployment rollout xong nhưng Service vẫn có endpoint sai. Bạn sẽ kiểm tra tài nguyên và trường nào đầu tiên?

**Ghi nhớ:** **Deployment.spec.selector là ranh giới quản lý bất biến của Deployment**; Pod template phải khớp ranh giới này, và selector của các controller độc lập không nên chồng lấn ngoài chủ đích. Hợp lệ tại API chưa đủ để bảo đảm đúng tập Pod. Hãy kiểm chứng **selectors + labels + ownerReferences**, rồi quan sát **ReplicaSet, rollout, Service, EndpointSlice và readiness**. Khi cần đổi phạm vi chọn Pod, ưu tiên tạo Deployment mới, kiểm thử trước và chuyển lưu lượng an toàn thay vì cố sửa selector bất biến.
