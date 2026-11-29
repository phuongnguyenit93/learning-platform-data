# Selector, EndpointSlice và cách tìm các Pod làm backend

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Ở chương **Service và DNS**, bài này tập trung trả lời một câu hỏi vận hành thường gặp: **Một Service đang tồn tại và có DNS/ClusterIP, nhưng Kubernetes thực sự tìm những Pod backend nào để gửi lưu lượng?**

Sau bài học, bạn có thể:

1. Giải thích chính xác `Service.spec.selector` chọn Pod theo **label** như thế nào, và phân biệt nó với selector của Deployment hoặc ReplicaSet.
2. Truy vết luồng **Service → EndpointSlice → Pod** và đối chiếu `targetRef`, Pod IP, trạng thái Ready, cổng backend.
3. Hiểu `EndpointSlice`, những trường `addressType`, `ports`, `endpoints`, `conditions`, `nodeName` và giới hạn của một snapshot.
4. Phân biệt **Service có backend**, **backend đủ điều kiện nhận traffic**, và **ứng dụng thực sự trả lời đúng**.
5. Hiểu khác biệt giữa ClusterIP Service, headless Service, DNS discovery và Service **không có selector**.
6. Thực hành tạo Deployment/Service/Pod client, quan sát EndpointSlice, cố ý làm sai selector rồi sửa để phục hồi lưu lượng.
7. Chẩn đoán những lỗi phổ biến: selector lệch label, sai namespace, readiness thất bại, `targetPort` không khớp, NetworkPolicy chặn hoặc node/network chưa hoạt động.

> **Phạm vi an toàn:** Chỉ áp dụng các lệnh thay đổi tài nguyên trong cluster/namespace **lab** được phép sử dụng. Không sửa selector hoặc xóa EndpointSlice của một Service production để “thử”. Bài tập không chứa Secret, không cần `privileged`, `hostNetwork`, quyền quản trị node hay can thiệp trực tiếp kube-proxy.

## 1. Mô hình tư duy: Service không lưu một danh sách Pod cố định

Pod trong Kubernetes có vòng đời ngắn: bị tạo lại khi node lỗi, Deployment rollout, HPA thay replica hoặc Pod không còn đáp ứng điều kiện sức khỏe. **Tên và IP của Pod có thể thay đổi**, nhưng client cần một địa chỉ ổn định để kết nối.

`Service` cung cấp tên truy cập và, với loại Service phù hợp, một **ClusterIP** ổn định trong vòng đời Service. Với Service có selector, controller quan sát các **Pod cùng namespace** có label phù hợp và duy trì các **EndpointSlice** thể hiện tập backend.

```mermaid
flowchart TD
    D["Deployment: replicas=3\nPod template có labels"]
    P1["Pod A\napp=catalog-api; tier=backend\nIP 10.244.1.11"]
    P2["Pod B\napp=catalog-api; tier=backend\nIP 10.244.2.12"]
    P3["Pod C\napp=other-api; tier=backend\nIP 10.244.3.13"]
    S["Service catalog-api\nselector: app=catalog-api, tier=backend\nport 8080 -> targetPort http"]
    ES["EndpointSlice của catalog-api\nPod A, Pod B + IP/port/conditions"]
    C["Client\nDNS catalog-api.service-lab.svc.cluster.local"]
    D --> P1
    D --> P2
    D --> P3
    S -->|"Controller đối chiếu labels"| ES
    ES --> P1
    ES --> P2
    C -->|"DNS tới ClusterIP / service data plane"| S
    S -. "không chọn vì app khác" .-> P3
```

Sơ đồ là **mô hình khái niệm**. Trong một cluster thật, một Deployment không nhất thiết sở hữu Pod C; nó được vẽ để nhấn mạnh rằng Service chọn theo **label**, không theo “Pod có cùng Deployment” hay “Pod có cùng tên”.

Một Service có thể trỏ đến Pod do Deployment, StatefulSet, DaemonSet, Job hoặc người vận hành tạo thủ công, miễn selector và các điều kiện khác phù hợp. Ngược lại, Pod của cùng Deployment cũng có thể **không được Service chọn** nếu nhãn không khớp.

### 1.1. Bốn thành phần phải kiểm tra riêng

| Thành phần | Câu hỏi cần trả lời | Lệnh quan sát chính |
| --- | --- | --- |
| **Service** | Tên, namespace, `selector`, `port`, `targetPort` là gì? | `kubectl get svc`, `kubectl describe svc` |
| **Pod** | Pod nào có label khớp, IP nào, Ready không? | `kubectl get pods --show-labels -o wide` |
| **EndpointSlice** | Controller đang công bố những địa chỉ, cổng và điều kiện nào cho Service? | `kubectl get endpointslices -l kubernetes.io/service-name=... -o yaml` |
| **Data plane / ứng dụng** | Traffic thực sự đi được đến backend, ứng dụng trả lời không? | Test từ Pod client, kiểm tra NetworkPolicy, CNI, logs |

**Service đã có ClusterIP hoặc DNS record không có nghĩa Service đang có backend sẵn sàng.** Một Service với selector sai vẫn có thể được API tạo hợp lệ và DNS phân giải được, nhưng kết nối sẽ thất bại.

## 2. Service selector: quy tắc chọn Pod bằng label

Một Service có thể khai báo:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: service-lab
spec:
  selector:
    app: catalog-api
    tier: backend
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
  type: ClusterIP
```

Ở đây:

- `metadata.name: catalog-api` là tên Service, **không phải** một selector tự động.
- `metadata.namespace: service-lab` xác định phạm vi namespaced.
- `spec.selector.app: catalog-api` yêu cầu Pod có label `app=catalog-api`.
- `spec.selector.tier: backend` yêu cầu Pod **đồng thời** có label `tier=backend`.
- `spec.ports[].port: 8080` là cổng **client gọi trên Service**.
- `spec.ports[].targetPort: http` là tên cổng của **container trong Pod**, ở manifest phù hợp sẽ được resolve sang số cổng.

**Nhiều cặp trong `Service.spec.selector` kết hợp theo phép AND.** Pod phải đáp ứng **tất cả cặp key=value** của Service selector, dù nó có thể mang thêm những label khác.

### 2.1. Selector khớp và không khớp

Giả sử các Pod đều thuộc namespace `service-lab`:

| Pod | Labels | Selector `app=catalog-api,tier=backend` |
| --- | --- | --- |
| `catalog-0` | `app=catalog-api, tier=backend, version=v1` | **Khớp** |
| `catalog-1` | `app=catalog-api, tier=backend, version=v2` | **Khớp** |
| `catalog-2` | `app=catalog-api, tier=frontend` | Không khớp `tier` |
| `payment-0` | `app=payment, tier=backend` | Không khớp `app` |
| `catalog-3` | `app=catalog-api` | Thiếu `tier`, **không khớp** |
| Pod ở `another-ns` | `app=catalog-api, tier=backend` | **Không thuộc namespace Service** |

Trong thiết kế rollout, selector thường dùng các **nhãn ổn định** như `app`/`tier`, không chọn cứng `version=v1` nếu bạn muốn cả Pod phiên bản cũ và mới có thể phục vụ trong quá trình RollingUpdate.

### 2.2. Phân biệt ba selector dễ nhầm

| Selector | Nằm ở đâu? | Chọn cái gì? |
| --- | --- | --- |
| `Service.spec.selector` | Service | Chọn Pod backend theo label, phục vụ xây dựng EndpointSlice |
| `Deployment.spec.selector.matchLabels` | Deployment | Xác định tập Pod thuộc phạm vi quản lý qua ReplicaSet; phải phù hợp Pod template |
| `ReplicaSet.spec.selector` | ReplicaSet | Chọn các Pod do ReplicaSet quản lý |

Hai selector trên Deployment và Service **không bắt buộc giống hệt nhau**, nhưng cần thiết kế để Service tìm đúng tập Pod. Một lỗi thường gặp là:

```yaml
# Trích đoạn Deployment
spec:
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
        tier: backend

# Trích đoạn Service ở object khác
spec:
  selector:
    app: catalog-api
    tier: backend
```

Đây là tổ hợp **hợp lệ**: Deployment quản lý Pod theo `app`, còn Service chỉ chọn những Pod có thêm `tier=backend`. Ngược lại, nếu template viết nhầm `tier: back-end`, Deployment vẫn có thể tạo đủ replica Ready nhưng Service **không chọn Pod nào**.

### 2.3. Label Service và label Pod không có liên kết ngầm

Một lỗi khác:

```yaml
metadata:
  labels:
    app: catalog-api
spec:
  selector:
    app: wrong-name
```

Label trên `Service.metadata.labels` **không sửa** `Service.spec.selector`. Nó chỉ gắn nhãn cho object Service để công cụ khác tìm/quản lý Service. Hệ thống chọn backend theo **`spec.selector`**.

### 2.4. Service selector không dùng toàn bộ cú pháp matchExpressions

Với Service bình thường, `spec.selector` là map các cặp **key=value**. Nó **không** có cấu trúc `matchExpressions` như một số loại label selector ở Deployment, affinity hoặc NetworkPolicy.

Muốn chọn nhiều phiên bản, đừng cố thêm:

```yaml
# SAI khi đặt trong Service.spec:
selector:
  matchExpressions:
    - key: version
      operator: In
      values: [v1, v2]
```

Thay vào đó dùng một nhãn chung/ổn định trên những Pod phù hợp, hoặc tách các Service/traffic policy theo kiến trúc cần thiết. Khi cần canary có kiểm soát theo tỷ lệ request, Service selector đơn giản **không tự cung cấp tính năng chia 90%/10% theo phiên bản**.

## 3. EndpointSlice là gì và vì sao không chỉ nhìn Service?

`EndpointSlice` thuộc API group `discovery.k8s.io/v1`, lưu thông tin **nhóm các endpoint mạng** liên quan một Service: địa chỉ, cổng, protocol, điều kiện sẵn sàng và metadata bổ sung.

Với Service **có selector**, Kubernetes EndpointSlice controller tự theo dõi Pod phù hợp rồi tạo/cập nhật các EndpointSlice. Nó giúp hệ thống xử lý tập backend lớn linh hoạt hơn so với tư duy một object `Endpoints` chứa toàn bộ địa chỉ.

### 3.1. Quan hệ một Service – nhiều EndpointSlice

```mermaid
flowchart TD
    S["Service catalog-api"]
    E1["EndpointSlice catalog-api-aaaaa\ncác endpoint 1..N"]
    E2["EndpointSlice catalog-api-bbbbb\ncác endpoint khác"]
    E3["EndpointSlice catalog-api-ccccc\nnếu cần thêm"]
    P1["Pod backend A"]
    P2["Pod backend B"]
    P3["Pod backend C"]
    S --> E1
    S --> E2
    S --> E3
    E1 --> P1
    E1 --> P2
    E2 --> P3
```

Một Service **có thể có nhiều EndpointSlice**, ví dụ khi số endpoint lớn hoặc nhóm backend có đặc điểm IP family/ports khác nhau. Số Pod trong một EndpointSlice không phải thông số để ứng dụng tự dựa vào khi load balancing. Controller thường hướng tới tối đa khoảng **100 endpoints mỗi slice** theo cấu hình mặc định, nhưng không đảm bảo một Service nhỏ luôn đúng một slice hay số lượng slice cố định.

**Không đếm số EndpointSlice để suy ra số Pod.** Hãy đọc phần `endpoints` của **tất cả EndpointSlice** gắn Service, rồi đối chiếu danh tính Pod/địa chỉ và điều kiện của từng endpoint.

### 3.2. EndpointSlice được gắn với Service bằng label nào?

Một EndpointSlice do controller duy trì thường có những metadata kiểu:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: catalog-api-abcde
  namespace: service-lab
  labels:
    kubernetes.io/service-name: catalog-api
    endpointslice.kubernetes.io/managed-by: endpointslice-controller.k8s.io
```

Đoạn YAML này **chỉ minh họa các trường metadata**, không phải manifest để áp. Tên slice có hậu tố do hệ thống tạo, nên **không dự đoán** chính xác tên EndpointSlice trong lab.

Label quan trọng để tìm slice thuộc Service là:

```text
kubernetes.io/service-name: catalog-api
```

Lệnh lọc:

```bash
kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api
```

Tên resource đầy đủ là `endpointslices.discovery.k8s.io`. Viết tắt thường dùng `endpointslice` hoặc `endpointslices`; tùy phiên bản/kubectl, bạn có thể dùng tên đầy đủ để tránh nhầm với tài nguyên `endpoints` cũ.

### 3.3. Một EndpointSlice chứa những trường nào?

Ví dụ **rút gọn về mặt ý nghĩa**, với Pod IP giả:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: catalog-api-abcde
  namespace: service-lab
  labels:
    kubernetes.io/service-name: catalog-api
    endpointslice.kubernetes.io/managed-by: endpointslice-controller.k8s.io
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 80
endpoints:
  - addresses:
      - 10.244.1.11
    conditions:
      ready: true
      serving: true
      terminating: false
    nodeName: worker-a
    targetRef:
      kind: Pod
      namespace: service-lab
      name: catalog-api-abc123
  - addresses:
      - 10.244.2.12
    conditions:
      ready: false
      serving: false
      terminating: false
    nodeName: worker-b
    targetRef:
      kind: Pod
      namespace: service-lab
      name: catalog-api-def456
```

**Đọc từ ngoài vào trong:**

- `addressType: IPv4`: các địa chỉ trong slice thuộc IP family IPv4; cũng có IPv6 hoặc một số kiểu khác theo API/tình huống.
- `ports[].name`: tên cổng của Service được ánh xạ tới nhóm endpoint.
- `ports[].port: 80`: **cổng backend đã resolve**, không phải cổng client truy cập Service 8080.
- `endpoints[].addresses[]`: địa chỉ endpoint, thường là **Pod IP** với Service selector.
- `conditions.ready`: endpoint có đủ điều kiện “ready” để consumer chọn trong tình huống thông thường không.
- `conditions.serving`: trạng thái phục vụ có thể được quan sát độc lập với việc endpoint đang terminating.
- `conditions.terminating`: endpoint đang trong quá trình kết thúc hay không.
- `nodeName`: node liên quan đến endpoint nếu có.
- `targetRef.kind/name/namespace`: thường trỏ về object Pod tương ứng đối với endpoint do controller tạo từ Pod.

Hai IP và tên Pod trong ví dụ **không phải** dữ liệu thật từ cluster. Cũng đừng giả định mọi EndpointSlice đều có `targetRef: Pod`: EndpointSlice quản lý thủ công hoặc các cơ chế khác có thể dùng endpoint không tương ứng với Pod thông thường.

### 3.4. Tại sao các endpoint lại được phân nhóm theo port?

Service có thể có nhiều cổng; Pod được chọn có thể công bố cổng mang tên theo nhiều kiểu. Với `targetPort` là tên, controller cần resolve tên ấy từ container ports của từng Pod. Các endpoint có **bộ port/protocol khác nhau** có thể nằm ở những EndpointSlice riêng.

Khi một Pod có label khớp nhưng **thiếu tên port** mà Service trỏ đến, EndpointSlice không thể giả định cổng backend tương đương với `Service.spec.ports[].port`. Vì vậy phải kiểm tra đồng thời selector, `targetPort` và `containerPort.name`.

## 4. EndpointSlice và trạng thái Ready

**Pod được selector chọn** là một chuyện; **endpoint đủ điều kiện nhận traffic** là chuyện khác.

Kubernetes dựa vào thông tin từ Pod, đặc biệt là readiness và termination, để duy trì các điều kiện endpoint. Consumer của EndpointSlice (ví dụ service proxy) sử dụng các điều kiện đó trong quá trình xác định backend có thể nhận lưu lượng.

### 4.1. Trạng thái phổ biến

| Pod/endpoint | Điều người vận hành thường thấy | Diễn giải |
| --- | --- | --- |
| Pod mới đang `Pending`, chưa có Pod IP | Chưa có endpoint với IP sẵn sàng cho Pod đó | Chưa thể nhận traffic theo IP của Pod |
| Pod có IP nhưng readiness probe chưa đạt | Endpoint có thể hiện `ready: false` | Chưa nên gửi traffic thông thường đến Pod này |
| Pod `Running` và `Ready=True` | Endpoint thường có `ready: true` | Backend có thể được chọn; chưa chứng minh logic ứng dụng đúng 100% |
| Pod đang `Terminating` | `terminating: true`; `ready` thường là false | Cần phối hợp drain/kết thúc kết nối |
| EndpointSlice được tạo thủ công | `targetRef`/readiness có thể khác cách Pod controller tạo | Không dùng giả định “slice = danh sách Pod Ready” một cách tuyệt đối |

Thông thường, với EndpointSlice của Service thông dụng, **endpoint terminating được đặt `ready: false` vì khả năng tương thích**. Trường `serving` giúp biểu diễn liệu endpoint đang terminating vẫn còn khả năng phục vụ trong quá trình drain. Cách data plane sử dụng endpoint đang terminating phụ thuộc loại Service, chính sách traffic và implementation; không coi `ready=false` là bảo đảm mọi packet cũ biến mất tức thì.

### 4.2. Ngoại lệ: `publishNotReadyAddresses`

Service có trường:

```yaml
spec:
  publishNotReadyAddresses: true
```

Nó được dùng trong các kịch bản cần **peer discovery khi Pod chưa Ready**, thường gặp ở headless Service của StatefulSet. Cấu hình này ảnh hưởng cách thông tin readiness được công bố cho endpoint/discovery.

**Rủi ro:** Khi bật `publishNotReadyAddresses`, `EndpointSlice.conditions.ready` có thể được công bố là **true dù Pod chưa Ready hoặc đang ở trạng thái đặc biệt**, theo semantics của trường này. Vì vậy **đừng dùng duy nhất `ready` ở EndpointSlice làm kiểm tra sức khỏe tuyệt đối** nếu Service bật tính năng ấy. Phải xem `Pod.status.conditions` và ý nghĩa nghiệp vụ của peer discovery.

Không bật `publishNotReadyAddresses` cho API web thông thường chỉ để vượt một readiness probe đang lỗi. Làm vậy có thể đưa traffic đến backend chưa khởi tạo xong.

### 4.3. Readiness khác liveness và startup

- **Readiness probe**: Pod/container đã sẵn sàng nhận traffic chưa; ảnh hưởng endpoint eligibility.
- **Liveness probe**: container có cần được restart không; probe thất bại có thể làm Pod mất sẵn sàng trong quá trình restart.
- **Startup probe**: cho ứng dụng thời gian khởi động trước khi liveness/readiness được áp theo cơ chế tương ứng.

Pod `Running` nhưng readiness probe sai có thể xuất hiện dưới dạng **backend được selector chọn nhưng `ready=false`**. Ngược lại, Service selector sai có thể khiến **không có endpoint nào**, dù tất cả Pod đều Ready.

**Hai lỗi này có nguyên nhân và cách khắc phục khác nhau.**

## 5. Đường đi của lưu lượng: ClusterIP, port và targetPort

Một Service `type: ClusterIP` thường cung cấp địa chỉ IP ảo của Service bên trong cluster. Client kết nối tới **Service IP và `port`**; cơ chế service data plane ở node/chỗ triển khai xử lý chuyển tiếp tới **endpoint IP và backend port**.

```mermaid
flowchart LR
    C["Pod client\nHTTP catalog-api:8080"]
    DNS["Cluster DNS\ncatalog-api -> ClusterIP"]
    VIP["Service ClusterIP:8080"]
    DP["Service data plane\nkube-proxy hoặc triển khai tương đương"]
    E1["Pod A IP:80\nReady"]
    E2["Pod B IP:80\nReady"]
    C --> DNS --> VIP --> DP
    DP --> E1
    DP --> E2
```

Trong nhiều cụm, **kube-proxy** triển khai service networking bằng iptables, IPVS, nftables hoặc backend được hỗ trợ tương ứng phiên bản. Một số CNI/eBPF data plane có thể thay thế hoặc bổ sung cơ chế này. **EndpointSlice là thông tin về backend**, không phải bản thân proxy hay bảng NAT.

### 5.1. Port mapping cụ thể

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

Pod backend:

```yaml
containers:
  - name: nginx
    image: nginx:1.27-alpine
    ports:
      - name: http
        containerPort: 80
        protocol: TCP
```

Khi đó:

```text
Client kết nối Service:8080
                |
                v
Service.spec.ports[0].targetPort: http
                |
                v
Pod containerPort name "http" -> 80/TCP
                |
                v
EndpointSlice.ports[0].port: 80
```

Bạn cũng có thể đặt `targetPort: 80` bằng số. Với named port, **tên** phải khớp tên được định nghĩa ở Pod container port theo protocol tương ứng; `name: http` ở Service port là một tên port riêng, không phải bằng chứng Pod chắc chắn có named port `http`.

**Sai `targetPort` có thể gây kết nối thất bại dù selector khớp và endpoint có IP.** Nếu targetPort là số nhưng ứng dụng không thực sự listen ở số đó, API vẫn có thể nhận Service; Kubernetes không kiểm tra application socket cho bạn.

### 5.2. Service không tự bảo đảm mỗi request tới Pod khác

Service data plane thường phân phối theo **kết nối/luồng** và chính sách, không phải cam kết strict round-robin cho từng HTTP request. Với HTTP keep-alive, nhiều request liên tiếp có thể đi qua cùng một kết nối đến cùng backend.

Nếu cần sticky session, cân nhắc `sessionAffinity` với giới hạn tương ứng; nếu cần weight 90/10, retries, circuit breaking hoặc canary theo header, thường cần Gateway/Ingress/service mesh/progressive delivery controller hoặc logic ở tầng ứng dụng phù hợp, không chỉ Service selector.

### 5.3. Traffic policy có thể lọc backend thêm

Một Service có backend trong EndpointSlice nhưng data plane **không nhất thiết chọn mọi endpoint cho mọi nguồn traffic**:

- `internalTrafficPolicy: Local` có thể yêu cầu lưu lượng nội bộ chỉ dùng **endpoint local trên node nguồn**. Nếu không có endpoint local phù hợp, traffic có thể thất bại dù ở node khác còn backend Ready.
- Với NodePort/LoadBalancer, `externalTrafficPolicy: Local` có semantics lọc/định tuyến liên quan node nhận lưu lượng.
- Topology hints, traffic distribution preferences hoặc triển khai proxy có thể ưu tiên endpoint theo zone/node khi được hỗ trợ.
- NetworkPolicy và CNI có thể chặn kết nối sau khi backend đã được tìm.

**Vì vậy “EndpointSlice có 2 IP Ready” vẫn chưa đồng nghĩa mọi client trong cluster kết nối được.**

## 6. DNS Service: tên ổn định không nói lên số backend

Trong namespace `service-lab`, client thường có thể gọi:

```text
catalog-api
catalog-api.service-lab
catalog-api.service-lab.svc
catalog-api.service-lab.svc.cluster.local
```

Với Service type ClusterIP, bản ghi DNS thông thường trỏ tới **ClusterIP**, không trả tất cả Pod IP như một danh sách địa chỉ để client tự chọn. `cluster.local` là hậu tố domain thường gặp nhưng có thể được cấu hình khác trong cluster.

Vì Pod được tìm qua EndpointSlice/data plane sau khi đã kết nối Service IP, **DNS có thể trả kết quả dù danh sách endpoint hiện đang rỗng**. Đây là một dấu hiệu chẩn đoán quan trọng:

```text
DNS phân giải được Service -> chứng minh tên/IP Service tồn tại theo DNS
Không chứng minh         -> Service có endpoint đủ điều kiện
Không chứng minh         -> NetworkPolicy cho phép kết nối
Không chứng minh         -> App đang listen và trả HTTP 200
```

### 6.1. Khác namespace thì phải gọi tên rõ hơn

Từ một Pod trong `service-lab`, tên ngắn `catalog-api` thường tìm Service cùng namespace nhờ DNS search domains.

Từ Pod trong namespace `payments`, tên ngắn `catalog-api` có thể tìm Service tên đó **ở payments**, không phải service-lab. Khi gọi khác namespace, dùng:

```text
catalog-api.service-lab.svc.cluster.local
```

hoặc tên rút gọn phù hợp với DNS search domains đã cấu hình. Đây là khác biệt về **tra cứu tên**, không có nghĩa Service selector có thể chọn Pod ở namespace `payments`.

### 6.2. Headless Service khác ClusterIP

`Headless Service` khai báo:

```yaml
spec:
  clusterIP: None
```

Với headless Service **có selector**, DNS có thể trả các **địa chỉ endpoint/Pod** phù hợp trực tiếp, thay vì chỉ một ClusterIP. Đây là cơ chế hay gặp với StatefulSet cần phát hiện peer có danh tính ổn định.

| Kiểu Service | DNS trả về điển hình | Backend nằm ở đâu? |
| --- | --- | --- |
| ClusterIP có selector | IP ảo của Service | EndpointSlice và service data plane dùng để chuyển tới Pod |
| Headless có selector | Địa chỉ của những endpoint/Pod đủ điều kiện theo DNS policy | EndpointSlice và DNS discovery |
| Service không selector | Không tự động tìm Pod theo label | EndpointSlice cần được quản lý riêng hoặc qua integration |

Lưu ý: DNS records có TTL/cache và cách trả lời theo tình huống; client có thể giữ địa chỉ cũ trong một khoảng. Không coi việc DNS vừa trả một IP là bằng chứng endpoint ấy chắc chắn còn sẵn sàng ở thời điểm request được gửi.

## 7. Cách tìm Pod backend: quy trình điều tra từng lớp

Đây là một chuỗi truy vết có thể tái sử dụng cho Service bất kỳ khi bạn có quyền xem tài nguyên.

### Bước 1 — Xác định Service, namespace và selector

```bash
kubectl get service catalog-api -n service-lab -o wide
kubectl describe service catalog-api -n service-lab
kubectl get service catalog-api -n service-lab -o yaml
```

Ghi lại:

- `spec.type` và `spec.clusterIP`.
- `spec.selector` chính xác; **đừng lấy nhãn metadata của Service làm selector**.
- `spec.ports[]` gồm `port`, `targetPort`, `protocol`, `name`.
- Các policy liên quan như `publishNotReadyAddresses`, `internalTrafficPolicy` nếu có.

Nếu `selector` trống/vắng mặt, **không thể** lấy danh sách backend bằng cách chạy `kubectl get pods -l ...` như với Service có selector. Phải xác định EndpointSlice nào đang được quản lý thủ công/theo controller riêng.

### Bước 2 — Liệt kê Pod thật sự khớp selector

Với selector ví dụ `app=catalog-api,tier=backend`:

```bash
kubectl get pods -n service-lab \
  -l 'app=catalog-api,tier=backend' \
  -o wide --show-labels
```

Chú ý:

- Cột `IP` và `NODE`: Pod đã có IP hay chưa, được gán node nào?
- Cột `READY`: số container Ready, **không phải** số endpoint có thể dùng.
- `STATUS`: Pod có đang `Running`/`Terminating` không?
- `LABELS`: có thực sự khớp tất cả selector key/value?

Nếu không có Pod:

1. Thử liệt kê **mọi Pod trong đúng namespace** để xem label hiện tại.
2. So sánh với `Deployment.spec.template.metadata.labels` hoặc controller của workload.
3. Xem lỗi chính tả/viết hoa/thường, namespace và các bản rollout.

```bash
kubectl get pods -n service-lab --show-labels -o wide
kubectl get deployments -n service-lab --show-labels
```

**Đừng sửa label Pod một cách bừa bãi**: controller có thể tái tạo Pod theo Pod template cũ. Hãy sửa nguồn tạo label (Deployment/StatefulSet/GitOps manifest) khi đó là nguyên nhân thật.

### Bước 3 — Tìm tất cả EndpointSlice của Service

```bash
kubectl get endpointslices.discovery.k8s.io \
  -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o wide

kubectl get endpointslices.discovery.k8s.io \
  -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
```

Tập trung vào:

- `metadata.labels.kubernetes.io/service-name`.
- `metadata.labels.endpointslice.kubernetes.io/managed-by`.
- `addressType`; `ports[].name/protocol/port`.
- `endpoints[].addresses`.
- `endpoints[].conditions.ready/serving/terminating` khi hiện diện.
- `endpoints[].targetRef.name` và `nodeName` khi có.

EndpointSlice có thể **không tồn tại** nếu không còn backend/Pod phù hợp hoặc controller chưa tạo/đã dọn slice. Đừng quy định rằng một Service không có Pod thì vẫn phải có chính xác “một slice rỗng”.

### Bước 4 — Đối chiếu `targetRef` với Pod và Pod IP

Khi EndpointSlice do selector controller tạo từ Pod, `targetRef.kind: Pod` và `targetRef.name` là manh mối trực tiếp để tìm backend:

```bash
kubectl get pods -n service-lab \
  -l 'app=catalog-api,tier=backend' -o wide

kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
```

Đối chiếu từng endpoint:

| EndpointSlice field | Đối chiếu ở Pod |
| --- | --- |
| `targetRef.name` | `metadata.name` |
| `addresses[0]` | `status.podIP` hoặc địa chỉ Pod tương ứng IP family |
| `nodeName` | `spec.nodeName` |
| `conditions.ready` | `Pod.status.conditions[type=Ready]`, kèm ngoại lệ `publishNotReadyAddresses` |
| `ports[].port` | Container port được resolve từ `Service.spec.ports[].targetPort` |

Một cách đọc JSONPath **minh họa** khi mọi EndpointSlice có cấu trúc thông thường:

```bash
kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .endpoints[*]}{"  pod="}{.targetRef.name}{" ip="}{.addresses[0]}{" ready="}{.conditions.ready}{" terminating="}{.conditions.terminating}{"\n"}{end}{end}'
```

Với EndpointSlice manual, `targetRef` có thể trống hoặc trỏ đối tượng khác; output lúc đó không đủ để suy ra Pod. Khi backend có nhiều địa chỉ hoặc nhóm ports, hãy xem YAML đầy đủ chứ không chỉ địa chỉ `[0]`.

### Bước 5 — Kiểm chứng health của từng Pod

```bash
kubectl describe pod POD_NAME -n service-lab
kubectl get pod POD_NAME -n service-lab -o yaml
kubectl logs POD_NAME -n service-lab -c nginx --tail=100
```

Kiểm tra readiness probe, restart, image, tài nguyên, port và lỗi ứng dụng. Nếu Pod có nhãn khớp nhưng `Ready=False`, sửa readiness/app thay vì ép Service chọn Pod chưa đủ điều kiện.

### Bước 6 — Thử đường Service thực tế từ một Pod client

Trong lab, dùng client chạy **cùng namespace**:

```bash
kubectl exec -n service-lab service-client -- \
  wget -qO- http://catalog-api:8080/
```

Test thành công chứng minh ít nhất một luồng DNS/Service/data plane/application hoạt động ở thời điểm đó. **Không chứng minh mọi backend đều phục vụ đúng**. Nếu thất bại, phân biệt lỗi DNS, TCP, timeout, HTTP 404/500 và readiness, rồi đối chiếu EndpointSlice.

### Bước 7 — Đọc chính sách mạng, data plane và traffic policy

Nếu EndpointSlice có backend Ready nhưng client vẫn không kết nối được:

```bash
kubectl get networkpolicies -n service-lab
kubectl get service catalog-api -n service-lab -o yaml
kubectl get pods -n service-lab -o wide
```

Khi có quyền và runbook phù hợp, điều tra CNI/kube-proxy/eBPF dataplane, DNS (CoreDNS) và node networking. **Không xóa NetworkPolicy, restart CNI hoặc flush iptables production** chỉ để thử một Service chưa phản hồi.

## 8. Thực hành: nhìn thấy Service chọn Pod qua EndpointSlice

### 8.1. Điều kiện và phạm vi lab

Lab dùng:

- Deployment `catalog-api`, **2 replica** chạy NGINX.
- Service `catalog-api` chọn `app=catalog-api,tier=backend`, cung cấp port **8080/TCP** tới named port `http` trên Pod.
- Một Pod `service-client` chạy BusyBox để test DNS/HTTP bên trong cluster.

Yêu cầu cluster có ít nhất một node Linux đủ điều kiện chạy Pod, có thể pull `nginx:1.27-alpine` và `busybox:1.36`, DNS/CNI/service data plane hoạt động, và tài khoản có quyền tạo namespace, Deployment, Service, Pod.

**Các image tag chỉ để minh họa học thuật.** Với môi trường thật, dùng image đang được bảo trì, đã kiểm thử và cân nhắc ghim digest; không mặc định tag trong tài liệu luôn phù hợp registry/kiến trúc node của bạn.

Kiểm tra context trước:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i create services -n default
kubectl auth can-i create deployments.apps -n default
```

Chỉ tạo namespace nếu tên đó chưa bị team khác dùng:

```bash
kubectl create namespace service-lab
```

Nếu `service-lab` đã có tài nguyên của người khác, **không dùng và không xóa** namespace ấy; chọn namespace riêng, sửa toàn bộ tên namespace trong manifest/lệnh.

### 8.2. Tạo manifest Deployment, Service và client

Tạo file `service-backends-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: service-lab
  labels:
    app: catalog-api
spec:
  replicas: 2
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
        tier: backend
        version: v1
    spec:
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "200m"
              memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: service-lab
  labels:
    app: catalog-api
spec:
  type: ClusterIP
  selector:
    app: catalog-api
    tier: backend
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: service-client
  namespace: service-lab
  labels:
    role: service-client
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

**Vì sao manifest này giúp hiểu Service?**

1. Deployment selector dùng `app=catalog-api`; Pod template có thêm `tier=backend`, `version=v1`.
2. Service chọn `app=catalog-api,tier=backend` **không có `version`**, nên có thể chọn cả v1 và v2 khi bạn triển khai rolling update sau này.
3. Client gọi `catalog-api:8080`; EndpointSlice thường công bố **PodIP:80** vì `targetPort: http` resolve sang `containerPort: 80`.
4. Readiness probe kiểm tra `GET /`; NGINX trả trang mặc định nếu image chạy đúng.
5. Pod client không được Service chọn vì thiếu các nhãn `app/tier`.
6. Không container nào cần cluster-admin, privileged, hostPath hoặc ServiceAccount token để gửi HTTP đến Service.

### 8.3. Áp manifest và chờ Pod sẵn sàng

```bash
kubectl apply --dry-run=server -f service-backends-demo.yaml
kubectl apply -f service-backends-demo.yaml

kubectl rollout status deployment/catalog-api \
  -n service-lab --timeout=180s
kubectl wait --for=condition=Ready pod/service-client \
  -n service-lab --timeout=120s

kubectl get deployments,services,pods -n service-lab -o wide
```

Nếu Deployment chưa hoàn tất, xem Pod/Events trước khi tiếp tục. ResourceQuota, scheduler, image registry, readiness hoặc CNI có thể khiến Pod chưa sẵn sàng; không dùng kết quả một cluster lỗi để bác bỏ quy tắc selector.

### 8.4. Tìm tập Pod theo selector

```bash
kubectl get pods -n service-lab \
  -l 'app=catalog-api,tier=backend' \
  -o wide --show-labels

kubectl get pods -n service-lab \
  -l 'role=service-client' \
  -o wide --show-labels
```

Kỳ vọng:

- Hai Pod NGINX được Service chọn, có các label `app=catalog-api,tier=backend,version=v1`.
- Client Pod mang `role=service-client`, không được chọn.
- Pod NGINX đã Ready và có IP riêng; Pod IP có thể khác khi bị tạo lại.

### 8.5. Xem EndpointSlice và khớp Pod IP

```bash
kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o wide

kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
```

Đối chiếu `targetRef.name` với `kubectl get pods -o wide` và `addresses` với IP từng Pod. Xem các `ports`: cổng backend dự kiến là **80**, dù client truy cập Service qua **8080**.

Đừng giả định tên EndpointSlice hoặc thứ tự Pod nhất định. Controller có thể cập nhật/reorganize slices trong quá trình rollout, và `kubectl` là một snapshot bất đồng bộ.

Kiểm tra selector chính xác từ Service:

```bash
kubectl get svc catalog-api -n service-lab \
  -o jsonpath='{.spec.selector}{"\n"}'
kubectl describe svc catalog-api -n service-lab
```

### 8.6. Kiểm chứng DNS và HTTP

```bash
kubectl exec -n service-lab service-client -c client -- \
  nslookup catalog-api

kubectl exec -n service-lab service-client -c client -- \
  wget -qO- http://catalog-api:8080/
```

Trên cluster đã sẵn sàng, DNS trả Service IP, `wget` đọc được trang mặc định của NGINX. Kết quả HTTP không in ra Pod nào đã phục vụ vì cả hai Pod NGINX trả trang giống nhau; **không kết luận load balancing chỉ bằng một response**.

Nếu `nslookup` thất bại, kiểm tra DNS trước; nếu DNS thành công nhưng `wget` thất bại, xem EndpointSlice, port mapping, NetworkPolicy và data plane.

### 8.7. Cố ý tạo selector sai — không xóa Pod

**Chỉ làm trên Service lab.** Sửa `spec.selector.tier` thành giá trị không Pod nào mang:

```bash
kubectl patch service catalog-api -n service-lab \
  --type=merge \
  -p '{"spec":{"selector":{"app":"catalog-api","tier":"frontend"}}}'

kubectl get service catalog-api -n service-lab \
  -o jsonpath='{.spec.selector}{"\n"}'
```

Đợi controller cập nhật bất đồng bộ rồi đối chiếu:

```bash
kubectl get pods -n service-lab -l app=catalog-api -o wide
kubectl get pods -n service-lab \
  -l 'app=catalog-api,tier=frontend' -o wide

kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api -o yaml
```

Kỳ vọng **Pod NGINX vẫn chạy**, vì thay selector của Service **không thay Deployment Pod template**. Nhưng Service không còn chọn chúng; các EndpointSlice của Service có thể bị dọn hoặc không có endpoint usable.

Thử HTTP:

```bash
kubectl exec -n service-lab service-client -c client -- \
  wget -T 5 -qO- http://catalog-api:8080/
```

Lệnh này **dự kiến có thể thất bại/timeout** vì Service không có backend Ready; thông báo cụ thể phụ thuộc proxy/data plane. Lúc này **DNS của Service vẫn có thể phân giải bình thường**, nhưng DNS không giải quyết được lỗi selector.

### 8.8. Khôi phục selector và xác minh

Khôi phục ngay sau khi quan sát:

```bash
kubectl patch service catalog-api -n service-lab \
  --type=merge \
  -p '{"spec":{"selector":{"app":"catalog-api","tier":"backend"}}}'

kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api -o yaml

kubectl exec -n service-lab service-client -c client -- \
  wget -T 5 -qO- http://catalog-api:8080/
```

Nếu controller chưa cập nhật slices ngay, đợi một khoảng phù hợp và quan sát lại; không sửa tay EndpointSlice do controller sở hữu. Nếu vẫn thất bại, đối chiếu Pod readiness, selector, Pod IP và Events thay vì liên tục patch selector ngẫu nhiên.

**Bài học cốt lõi:** Một thay đổi rất nhỏ ở `Service.spec.selector` có thể cắt lưu lượng đến tất cả backend trong khi Deployment vẫn báo `Available=True`.

### 8.9. Một thử nghiệm tùy chọn: scale Pod về 0

Chỉ nếu bạn muốn so sánh **“selector sai”** với **“selector đúng nhưng không còn Pod backend”** trong lab không có dữ liệu:

```bash
# Thao tác có chủ đích làm Service lab không còn backend.
kubectl scale deployment/catalog-api -n service-lab --replicas=0
kubectl get pods -n service-lab -l app=catalog-api
kubectl get endpointslices -n service-lab \
  -l kubernetes.io/service-name=catalog-api -o yaml

# Khôi phục số replica ngay sau khi quan sát.
kubectl scale deployment/catalog-api -n service-lab --replicas=2
kubectl rollout status deployment/catalog-api \
  -n service-lab --timeout=180s
```

Với `replicas=0`, selector vẫn đúng nhưng không có Pod thích hợp để thêm vào EndpointSlice. Lần này phải khôi phục **workload**, không chỉ selector. Đừng áp dụng lên Service production có người dùng đang truy cập.

### 8.10. Dọn tài nguyên lab

Chỉ khi namespace `service-lab` do bạn tạo riêng và không chứa dữ liệu cần giữ:

```bash
kubectl delete -f service-backends-demo.yaml
kubectl delete namespace service-lab
```

Nếu namespace dùng chung, **không xóa namespace** và chỉ xóa đúng các resource lab được cho phép. Lệnh xóa namespace có thể xóa mọi Secret/PVC/Pod/Service của team khác. Lệnh `kubectl delete -f` dựa vào tên/kind/namespace trong file, không phải hành động “rollback Service selector”.

## 9. Một Service không có selector hoạt động ra sao?

Không phải mọi Service đều chọn Pod bằng label. Kubernetes cho phép Service **không có `spec.selector`**; trong trường hợp đó, EndpointSlice không được tự động xây từ các Pod có nhãn tương tự.

### 9.1. Khi nào cần?

- Service đại diện cho một backend được quản lý **bên ngoài** tập Pod thông thường.
- Cần proxy/abstract một tập địa chỉ do controller riêng quản lý.
- Một số kiểu tích hợp hệ thống cũ hoặc kiến trúc kết nối đến service ngoài cluster.

Ví dụ Service không selector:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: external-backend
  namespace: service-lab
spec:
  type: ClusterIP
  ports:
    - name: http
      port: 8080
      targetPort: 8080
      protocol: TCP
```

**Không có `selector`** nghĩa là không tự động có Pod backend. Cần một nguồn quản lý EndpointSlice phù hợp riêng.

### 9.2. EndpointSlice thủ công: ví dụ để hiểu, không áp trong lab

```yaml
# CHỈ MINH HỌA, IP 192.0.2.10 là địa chỉ tài liệu (TEST-NET).
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: external-backend-manual
  namespace: service-lab
  labels:
    kubernetes.io/service-name: external-backend
    endpointslice.kubernetes.io/managed-by: example.com/manual-controller
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 192.0.2.10
    conditions:
      ready: true
```

Ví dụ dùng IP dành riêng cho tài liệu, **không route được thành một backend thực tế**. Không copy áp vào cluster với kỳ vọng kết nối thành công.

Các nguyên tắc:

1. Label `kubernetes.io/service-name` liên kết EndpointSlice với Service cần phục vụ.
2. `endpointslice.kubernetes.io/managed-by` biểu thị tác nhân quản lý; controller riêng **không nên giả danh** giá trị của Kubernetes EndpointSlice controller.
3. Người vận hành/controller phải chịu trách nhiệm lifecycle và sức khỏe endpoint. Label Pod **không tự tạo** EndpointSlice cho Service không selector.
4. Địa chỉ endpoint phải tuân quy tắc API/cluster; không dùng ClusterIP của Service khác, loopback hoặc địa chỉ không hợp lệ làm backend.
5. API server có giới hạn bảo mật với việc proxy tới endpoint không được ánh xạ từ Pod; đừng suy ra `kubectl proxy`/`port-forward service` sẽ hỗ trợ mọi backend ngoài Pod.

**Không sửa trực tiếp EndpointSlice do Kubernetes controller quản lý** để “thêm một IP backend”. Controller có thể ghi đè, chia lại slices hoặc xóa thay đổi ngoài ý muốn. Nếu cần backend đặc biệt, dùng Service không selector và một controller quản lý slices rõ ràng theo kiến trúc đã thống nhất.

## 10. EndpointSlice trong rollout, terminating Pod và topology

### 10.1. RollingUpdate thay Pod IP nhưng Service selector ổn định

Deployment thay Pod template từ phiên bản v1 sang v2:

```text
T0: Pod v1-A Ready, Pod v1-B Ready
    EndpointSlice -> [v1-A, v1-B]

T1: tạo Pod v2-C; Pod v2-C chưa Ready
    EndpointSlice -> [v1-A, v1-B], v2-C có thể hiện ready=false

T2: Pod v2-C Ready; Pod v1-A bắt đầu terminating
    EndpointSlice -> các điều kiện ready/serving/terminating thay đổi

T3: Pod mới thay thế dần Pod cũ
    EndpointSlice -> [v2-C, v2-D] đủ điều kiện
```

Đây là **mô tả minh họa**, không cam kết thứ tự chính xác của từng update trên mọi cụm. Controller cập nhật bất đồng bộ; EndpointSlice có thể tạm chứa endpoint đang terminating hoặc chưa Ready.

Khi dùng Service selector chỉ trên các label ổn định (`app`, `tier`), các Pod v1 và v2 có thể cùng được chọn. Nếu Service cố định `version=v1`, rollout sang v2 **không tự làm v2 trở thành backend**, dù Deployment hoàn tất.

### 10.2. Một IP có thể xuất hiện trong nhiều snapshot/slice chuyển tiếp

Kubernetes có thể thêm/sắp xếp lại EndpointSlice trong lúc đồng bộ. Consumer theo dõi slices cần xử lý cập nhật, xóa cũ và **khử trùng lặp** khi thích hợp; một snapshot tức thời không phải một giao dịch atomic trên tất cả slices.

Khi đếm Pod backend trong một hệ thống giám sát, đừng đơn giản cộng mọi entry qua các slices mà bỏ qua `targetRef`, địa chỉ, port, readiness và thay đổi theo thời gian.

### 10.3. Endpoint terminating và graceful shutdown

Pod đang kết thúc có thể:

1. Nhận deletion timestamp.
2. EndpointSlice cập nhật `terminating`/`ready`/`serving` theo trạng thái.
3. Kubelet cho phép `preStop`/SIGTERM và thời gian grace phù hợp.
4. Data plane dần ngừng gửi traffic mới hoặc có hành vi fallback trong các chính sách đặc biệt.
5. Pod thực sự kết thúc và endpoint bị loại khi controller reconcile.

Những bước diễn ra **bất đồng bộ**, vì vậy “Pod Terminating” không đồng nghĩa “mọi client connection đã được drain”. Để giảm lỗi trong rollout cần readiness phù hợp, shutdown idempotent, xử lý keep-alive, `terminationGracePeriodSeconds` và kiểm thử cả trường hợp request đang chạy.

### 10.4. Topology hints không thay selector

EndpointSlice có thể chứa `zone`/`hints` để hỗ trợ cơ chế định tuyến ưu tiên địa phương, tùy cluster và tính năng. Nhưng:

- Hints không làm một Pod thiếu label selector tự nhiên trở thành backend.
- Traffic policy có thể khiến một client chỉ dùng subset backend dù EndpointSlice còn nhiều endpoint.
- Việc hỗ trợ và ưu tiên endpoint theo zone/node phụ thuộc data plane và phiên bản.

Vì thế, khi có lỗi chỉ xảy ra trên **một node hoặc một zone**, hãy kiểm tra `internalTrafficPolicy`, chính sách topology/traffic distribution, endpoint `nodeName` và nơi client thực sự chạy.

## 11. Bảng tình huống lỗi và cách xác định lớp gây lỗi

| Triệu chứng | Nguyên nhân cần nghi ngờ | Kiểm tra trước / cách xử lý |
| --- | --- | --- |
| `kubectl get service` có ClusterIP nhưng không có backend | Selector không khớp hoặc không có Pod | So `spec.selector` với `kubectl get pods --show-labels` cùng namespace |
| Deployment `2/2 Ready` nhưng Service rỗng | Label trên Pod template khác selector của Service | Đọc Pod labels, EndpointSlice, sửa nguồn template/Service có kiểm soát |
| Một số Pod khớp selector nhưng EndpointSlice `ready=false` | Readiness chưa đạt, Pod đang terminating hoặc policy liên quan | `describe pod`, probes, `publishNotReadyAddresses` |
| Service DNS phân giải nhưng HTTP timeout | Không endpoint usable, NetworkPolicy, CNI, data plane hoặc app không listen | EndpointSlice, port mapping, NetworkPolicy, test từ Pod client |
| DNS `NXDOMAIN`/không tìm thấy Service | Tên/namespace/search domain sai, Service chưa tồn tại, DNS lỗi | `get svc`, nslookup FQDN, CoreDNS theo quyền |
| Service trả `connection refused` | Pod/app không nghe đúng backend port hoặc data plane chuyển tới cổng sai | `Service.targetPort`, `containerPort.name` và app logs |
| `targetPort: http` nhưng Pod không có named port `http` | Không resolve được targetPort tương ứng | Kiểm tra container ports, sửa template |
| Chỉ một số request thất bại | Một backend lỗi nhưng vẫn Ready, keep-alive/session affinity hoặc topology | Kiểm tra từng Pod/IP, app health, policy và connection reuse |
| Pod mới Ready nhưng traffic vẫn về Pod cũ | Chuyển tiếp rollout, kết nối cũ, DNS/cache/headless hoặc controller sync | Endpoint conditions, Pod termination, data plane |
| Service headless trả Pod IP chứ không phải ClusterIP | Đúng ngữ nghĩa `clusterIP: None` | Kiểm tra loại Service và DNS policy |
| Service không selector, không có EndpointSlice | Không có controller tự tạo backend từ Pod labels | Cần quản lý EndpointSlice riêng theo thiết kế |
| EndpointSlice có nhiều entry hơn dự đoán | Nhiều slices, endpoint terminating, chuyển tiếp hoặc grouping port | Đọc `targetRef`, ready/serving/terminating và thời điểm |
| Chỉ client trên một node lỗi | `internalTrafficPolicy: Local`, endpoint local thiếu, CNI/node issue | So client node với endpoint `nodeName`, policies |
| EndpointSlice có Ready IP nhưng kết nối bị policy chặn | NetworkPolicy hoặc chính sách mạng ngoài API Service | Xem ingress/egress NetworkPolicy và CNI enforcement |
| Sửa tay EndpointSlice có hiệu lực rồi biến mất | Slice do controller quản lý bị reconcile | Sửa Pod labels/readiness/Service selector hoặc controller riêng |
| Client namespace khác gọi tên ngắn và đi nhầm Service | DNS search domain ưu tiên namespace hiện tại | Dùng tên Service có namespace/FQDN |

### 11.1. Cây quyết định đơn giản

```mermaid
flowchart TD
    A["Client không gọi được Service"] --> B{"Service tồn tại,\nDNS đúng?"}
    B -->|"Không"| C["Sửa tên, namespace,\nDNS/CoreDNS"]
    B -->|"Có"| D{"Service có selector?"}
    D -->|"Có"| E{"Pod labels khớp\ntrong cùng namespace?"}
    E -->|"Không"| F["Sửa selector hoặc\nPod template labels"]
    E -->|"Có"| G{"EndpointSlice có\nbackend usable?"}
    D -->|"Không"| H["Kiểm tra EndpointSlice\nquản lý riêng"]
    G -->|"Không"| I["Readiness, port name,\nPod IP, terminating"]
    G -->|"Có"| J["NetworkPolicy,\ntraffic policy,\nCNI/proxy, app port/log"]
```

Đây là thứ tự ưu tiên điều tra. Khi một lỗi liên quan nhiều lớp, bạn có thể phải quay lại bước trước sau khi xử lý một nguyên nhân.

## 12. Kịch bản thực tế: sai selector trong hệ thống có autoscaling

### 12.1. HPA tăng replica nhưng Service vẫn không có backend

Giả sử HPA scale Deployment từ 3 lên 6 Pod nhưng Pod template mới dùng `app=order-api` trong khi Service còn `app=orders-api`. Dù HPA tạo đủ Pod và scheduler phân bổ thành công, **không Pod nào khớp Service selector**.

Điều cần kiểm tra:

```bash
kubectl get deploy,hpa,pods -n NAMESPACE -o wide
kubectl get svc SERVICE_NAME -n NAMESPACE -o yaml
kubectl get pods -n NAMESPACE --show-labels
kubectl get endpointslices -n NAMESPACE \
  -l kubernetes.io/service-name=SERVICE_NAME -o yaml
```

**Không tăng replica thêm nữa** khi lỗi nằm ở nhãn. Sửa đúng template/Service selector và giữ dữ liệu desired state nhất quán.

### 12.2. Readiness probe kiểm tra sai port

Pod đang chạy NGINX trên cổng 80, nhưng readiness probe gọi cổng 8080 trong Pod; container vẫn chạy nhưng Pod không Ready. Service đã chọn Pod theo label, nhưng endpoint chưa usable.

Giải pháp là **sửa readiness probe theo cổng ứng dụng thực** trong Pod template rồi rollout; không dùng `publishNotReadyAddresses: true` hoặc xóa probe chỉ để thấy endpoint Ready.

### 12.3. NetworkPolicy chỉ cho phép traffic từ một namespace

Một NetworkPolicy ingress có thể chỉ cho phép Pod trong namespace `frontend` gọi các Pod backend. Client từ namespace `qa` có thể phân giải Service và thấy endpoint (nếu có quyền API) nhưng **không gửi được traffic**.

Việc này có thể là **đúng chính sách bảo mật**. Kiểm tra selector của NetworkPolicy, nhãn namespace/Pod, port và protocol; chỉ sửa policy nếu quyền truy cập là yêu cầu đã được duyệt.

### 12.4. StatefulSet và headless Service

Với StatefulSet `db` và headless Service `db-headless`, endpoint có thể đại diện các Pod có ordinal như `db-0`, `db-1`. DNS peer discovery dùng địa chỉ ổn định theo tên Pod, còn Pod IP vẫn có thể thay đổi khi reschedule.

Trong một số cụm database, các peer cần biết nhau **trước khi Ready**, nên `publishNotReadyAddresses` có thể được chọn có chủ đích. Nhưng đó là quyết định về protocol khởi tạo cụm dữ liệu, **không phải cách sửa mọi probe lỗi**.

### 12.5. Một Service chọn cả Pod không thuộc ứng dụng dự định

Nếu Service selector quá rộng:

```yaml
spec:
  selector:
    tier: backend
```

mọi Pod trong namespace mang `tier=backend` có thể trở thành ứng viên, kể cả Pod của ứng dụng khác có cùng label. Hệ quả có thể là request đến nhầm backend, lỗi giao thức hoặc rò rỉ thông tin giữa các thành phần.

Nên chọn nhãn rõ ràng, ổn định và đủ đặc hiệu, ví dụ `app=catalog-api` cộng `tier=backend`. **Không đưa thông tin nhạy cảm hoặc token vào label**; label hiển thị trong metadata và được dùng cho nhiều controller khác.

## 13. Vận hành an toàn và kiểm soát thay đổi

### 13.1. Trước khi sửa Service selector

1. Xác nhận kubeconfig context, namespace, chủ sở hữu Service và source of truth.
2. Ghi lại selector hiện tại, số lượng Pod khớp và EndpointSlice hiện tại.
3. Xác định Service có loại `ClusterIP`, `Headless`, `NodePort` hay `LoadBalancer`, cùng traffic policy liên quan.
4. Kiểm tra rollout/HPA/Deployment template có sắp đổi nhãn hoặc số replica không.
5. Xem Pod readiness, endpoint conditions và cổng backend thực.
6. Đánh giá nếu selector mới chọn **quá rộng**, chọn nhầm tenant/workload hoặc chọn Pod chưa Ready.
7. Lập kế hoạch rollback selector và test theo namespace/zone.
8. Phối hợp với GitOps/Helm/Operator để tránh live patch bị ghi đè.

### 13.2. Quyền API và ranh giới bảo mật

Người có quyền `get/list endpointslices` có thể xem Pod IP, nodeName, nhãn Service và thông tin topology. Đó không phải Secret plaintext, nhưng vẫn có thể là metadata nội bộ cần bảo vệ theo chính sách.

RBAC nên giới hạn ai có thể **sửa Service selector** hoặc **tạo/chỉnh sửa EndpointSlice thủ công**, bởi thay đổi sai có thể điều hướng traffic đến backend không mong muốn. Không cấp quyền sửa tất cả Service/EndpointSlice trên mọi namespace cho công cụ chỉ cần đọc health.

Service không tạo ra ranh giới NetworkPolicy tự động. Muốn kiểm soát ai được nói chuyện với backend, cần thiết kế CNI/NetworkPolicy/authorization của ứng dụng và xác minh thực tế.

### 13.3. Giám sát không chỉ kiểm tra Service tồn tại

Những tín hiệu hữu ích cho production:

- Số Pod khớp selector, số endpoint usable và số backend Ready theo Service.
- Số endpoint `ready=false` và Pod đang terminating.
- EndpointSlice update latency bất thường trong rollout.
- Tỉ lệ lỗi HTTP/TCP, latency, connection resets và request timeout.
- Chỉ số app/process của **từng Pod** và sự phân bố theo node/zone.
- Sự khác biệt giữa Deployment `availableReplicas` và số backend của Service.
- NetworkPolicy deny metrics/log CNI nếu nền tảng cung cấp.

**“Service tồn tại” là một kiểm tra quá yếu.** Ít nhất phải giám sát cả tập backend thực và hành vi người dùng.

## 14. Checklist điều tra Service không có backend hoặc kết nối lỗi

- [ ] Đã xác nhận đúng context, namespace, Service name và resource type.
- [ ] Đã đọc `Service.spec.selector`, không nhầm với `Service.metadata.labels`.
- [ ] Đã kiểm tra từng label key/value với Pod hiện có trong **cùng namespace**.
- [ ] Đã phân biệt selector của Service với `Deployment.spec.selector`.
- [ ] Đã kiểm tra Pod template labels của controller, không sửa Pod thủ công vô căn cứ.
- [ ] Đã liệt kê **tất cả** EndpointSlice có label `kubernetes.io/service-name` đúng.
- [ ] Đã đối chiếu `endpoints[].targetRef.name`, IP và `nodeName` với Pod.
- [ ] Đã đọc `ready`, `serving`, `terminating` và kiểm tra `publishNotReadyAddresses` nếu có.
- [ ] Đã đối chiếu `Service.ports[].port` với `targetPort`, named container port và protocol.
- [ ] Đã kiểm tra DNS theo đúng namespace/FQDN, phân biệt ClusterIP và headless.
- [ ] Nếu EndpointSlice có Ready backend mà vẫn lỗi, đã kiểm tra `internalTrafficPolicy`/`externalTrafficPolicy` khi liên quan.
- [ ] Đã kiểm tra NetworkPolicy/CNI/data plane theo quyền, không gỡ policy bừa.
- [ ] Đã test từ Pod client đúng vị trí mạng và xem lỗi DNS/TCP/HTTP riêng.
- [ ] Đã xem readiness probe, ứng dụng listen port, restart và terminating grace.
- [ ] Nếu Service **không selector**, đã xác định tác nhân quản lý EndpointSlice riêng.
- [ ] Đã nhận diện dữ liệu EndpointSlice là snapshot bất đồng bộ, tránh kết luận từ một lần đọc cũ.
- [ ] Thay đổi được thực hiện ở source of truth và có phương án rollback.
- [ ] Sau sửa đã xác minh endpoint usable, traffic thực tế, lỗi ứng dụng và giám sát ổn định.

## 15. Câu hỏi tự kiểm tra

1. Service selector chọn backend dựa vào tên Deployment hay nhãn Pod?
2. Nếu Service có `selector: {app: catalog-api, tier: backend}`, Pod chỉ có `app=catalog-api` có được chọn không?
3. Một Service có thể chọn Pod từ namespace khác chỉ vì label giống nhau không?
4. `Service.metadata.labels` và `Service.spec.selector` khác chức năng thế nào?
5. Vì sao Deployment `availableReplicas=3` nhưng Service vẫn có thể không có endpoint?
6. EndpointSlice thuộc API group/version nào và được gắn với Service bằng label nào?
7. Vì sao không nên đếm số EndpointSlice để suy ra số Pod backend?
8. `targetRef.name` trong EndpointSlice selector-based thường giúp xác định gì?
9. Nếu client gọi `catalog-api:8080`, `Service.targetPort: http` và Pod container port `name=http, containerPort=80`, cổng backend là bao nhiêu?
10. Pod `Running` nhưng `Ready=False` có chắc được service data plane gửi traffic thông thường không?
11. Ba điều kiện `ready`, `serving` và `terminating` khác nhau về ý nghĩa thế nào?
12. Vì sao `publishNotReadyAddresses: true` khiến bạn phải thận trọng khi suy ra sức khỏe từ EndpointSlice `ready`?
13. Với ClusterIP Service, DNS thường trả ClusterIP hay mọi Pod IP?
14. Với headless Service có selector, DNS discovery khác ClusterIP ở điểm nào?
15. Service selector đúng và EndpointSlice có backend Ready nhưng HTTP timeout. Hãy nêu ít nhất ba nguyên nhân ngoài selector.
16. Khi một Service không có selector, ai tạo và duy trì tập EndpointSlice?
17. Vì sao việc sửa tay EndpointSlice do controller quản lý không phải biện pháp sửa lỗi bền vững?
18. `internalTrafficPolicy: Local` có thể làm gì khi client ở node không có backend local?
19. Vì sao cùng Service vẫn có thể có Pod v1 và v2 cùng làm backend trong rolling update?
20. Sau khi patch selector bằng `kubectl` để cứu production, cần làm gì để GitOps/Helm không áp lại lỗi?

**Gợi ý trả lời:** (1) nhãn Pod; (2) không, mọi cặp đều phải khớp; (3) không, selector Service chọn Pod cùng namespace; (4) label của Service khác rule chọn Pod; (5) selector sai, Pod label không khớp hoặc endpoint không usable; (6) `discovery.k8s.io/v1`, `kubernetes.io/service-name`; (7) mỗi slice có nhiều endpoint và có thể nhiều slice cho một Service; (8) Pod tương ứng; (9) 80/TCP; (10) thường không; (11) sẵn sàng, còn phục vụ, đang kết thúc; (12) có thể công bố ready dù Pod chưa Ready; (13) ClusterIP; (14) trả địa chỉ endpoint trực tiếp; (15) targetPort sai, NetworkPolicy/CNI, app không listen, traffic policy; (16) người vận hành/controller riêng; (17) controller reconcile ghi đè; (18) không có endpoint local có thể khiến traffic không tới backend dù remote có; (19) selector dựa trên label ổn định không khóa version; (20) cập nhật source of truth và theo dõi rollback.

## Tổng kết

**Service selector** là quy tắc chọn Pod theo các cặp label `key=value` **trong cùng namespace**, không phải phép liên kết tự động theo tên Deployment. **EndpointSlice** thể hiện tập endpoint thực tế gắn với Service, gồm địa chỉ, cổng backend, `targetRef` và các điều kiện `ready/serving/terminating`. Nhờ đó, bạn có thể lần ngược từ tên Service qua EndpointSlice đến đúng Pod/IP làm backend và phát hiện vì sao một Pod không được chọn hoặc không đủ điều kiện nhận lưu lượng.

**DNS phân giải được Service hoặc ClusterIP tồn tại chưa đủ để chứng minh ứng dụng có backend hoạt động.** Cần đồng thời kiểm tra selector, Pod labels, readiness, `targetPort`, EndpointSlice, traffic policy, NetworkPolicy và data plane. Với headless Service hoặc Service không selector, semantics khám phá/cấp phát endpoint khác với ClusterIP selector-based thông thường.

Quy trình đáng tin cậy là **đọc Service → lọc Pod theo labels → liệt kê mọi EndpointSlice → đối chiếu `targetRef`/IP/port/conditions → test từ client → sửa nguyên nhân gốc và đồng bộ source of truth**. Đây là nền tảng để triển khai, cập nhật và khắc phục sự cố Kubernetes Service an toàn ngay cả khi Pod liên tục thay đổi theo trạng thái mong muốn.
