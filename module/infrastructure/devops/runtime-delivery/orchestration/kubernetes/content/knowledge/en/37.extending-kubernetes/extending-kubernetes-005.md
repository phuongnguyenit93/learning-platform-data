# List, watch, informer và hàng đợi công việc trong một controller

Một controller Kubernetes không nên chạy vòng lặp “mỗi giây liệt kê tất cả Pod rồi cập nhật ngay” để duy trì trạng thái mong muốn. Khi số lượng tài nguyên tăng, polling toàn bộ API vừa tốn băng thông vừa dễ tạo nhiều thao tác trùng lặp. Kubernetes cung cấp mô hình **list → watch → informer/cache → workqueue → reconcile** giúp controller nhận tín hiệu thay đổi, xử lý với tốc độ có kiểm soát và liên tục đưa **trạng thái thực tế** tiến gần **trạng thái mong muốn**.

Ví dụ một đối tượng tùy chỉnh `WebApp` khai báo image và số replica. Controller cần tạo/cập nhật một Deployment tương ứng; khi Deployment bị người khác chỉnh sửa, nó phải nhận biết và sửa lại cho phù hợp. Khi API server hoặc chính controller khởi động lại, nó phải tiếp tục hoạt động mà không cần nhận lại đúng mọi event cũ. Đây là lý do **event dùng để đánh thức quá trình đối chiếu; bản thân event không phải mệnh lệnh nghiệp vụ cần xử lý đúng một lần**.

Bài thuộc chương **Mở rộng Kubernetes** của module điều phối Kubernetes. Trọng tâm là cơ chế list/watch, `resourceVersion`, cache của informer, xử lý event, hàng đợi giới hạn tốc độ, vòng lặp reconcile, đồng bộ nhiều replica, RBAC và các tình huống lỗi thực tế. Những ví dụ Go ở đây minh họa cách tổ chức dựa trên client-go/controller patterns; tên hàm của workqueue có thể khác giữa các phiên bản client-go. Mã `pseudocode` được ghi rõ và không được coi là chương trình có thể chạy ngay nếu chưa tạo client, informer, CRD và các phụ thuộc thích hợp.

## 1. Controller là cơ chế đối chiếu trạng thái, không phải một chuỗi callback

### 1.1. Desired state, actual state và vòng lặp điều khiển

Trong Kubernetes, `spec` mô tả điều người dùng mong muốn, còn `status` và trạng thái của tài nguyên liên quan phản ánh kết quả quan sát. Một controller đọc hai phía, tính phần khác biệt và thực hiện thay đổi cần thiết.

Ví dụ:

```yaml
# WebApp là custom resource minh họa;
# không thể apply nếu cluster chưa cài CRD và controller tương ứng.
apiVersion: apps.demo.example.io/v1alpha1
kind: WebApp
metadata:
  name: catalog
  namespace: app
spec:
  image: registry.example.com/catalog:v2
  replicas: 3
```

Controller có thể bảo đảm Deployment `catalog` mang image `v2` và ba replica. Nếu Deployment đang chỉ có hai Pod Ready vì Node thiếu tài nguyên, controller không tự coi việc tạo Deployment là “hoàn tất ứng dụng”; nó cần phân biệt trạng thái spec của Deployment với availability thực tế để đặt condition có ý nghĩa.

```mermaid
flowchart TD
    CR["WebApp: spec.image=v2, replicas=3"] --> R["Reconcile namespace/name"]
    R --> READ["Đọc WebApp và Deployment hiện tại"]
    READ --> DIFF{"Actual state khớp desired state?"}
    DIFF -->|Không| ACT["Create/patch Deployment, status nếu cần"]
    DIFF -->|Có| DONE["Không cần ghi thêm"]
    ACT --> OBS["API/controller khác xử lý thay đổi"]
    OBS --> WATCH["Informer nhận event / lần đối chiếu kế tiếp"]
    WATCH --> R
    DONE --> WATCH
```

Hai tính chất quan trọng:

- **Level-based reconciliation:** mỗi lần chạy nhìn vào trạng thái **hiện tại**, không tin rằng từng event trước đó được phát và xử lý đúng một lần.
- **Idempotency:** chạy lại reconcile với cùng desired/actual state không được tạo thêm side effect vô ích, ví dụ không liên tục ghi Deployment không thay đổi hoặc tạo hai tài nguyên bên ngoài.

### 1.2. Vì sao không làm toàn bộ công việc ngay trong event handler?

Callback nhận `OnAdd`/`OnUpdate`/`OnDelete` có thể được gọi nhanh và liên tục. Nếu callback gọi API chậm, chạy migration hoặc retry vô hạn, nó sẽ làm nghẽn đường phân phối event, khiến informer chậm theo kịp nguồn.

Thiết kế nên dùng callback để **tính key và đưa vào queue**. Worker riêng mới đọc state, quyết định và gọi API. Cơ chế này tách tốc độ nhận event khỏi tốc độ xử lý, giúp áp concurrency, retry/backoff, shutdown và observability.

| Vai trò | Chịu trách nhiệm | Không nên làm |
| --- | --- | --- |
| `List` | Lấy tập đối tượng ban đầu cùng metadata version | Tự giả định snapshot sẽ không bao giờ thay đổi |
| `Watch` | Nhận thay đổi tiếp diễn từ API server | Xem stream là bền vững vĩnh viễn hoặc đúng một lần |
| `Informer` | Duy trì cache và phát callback theo đối tượng | Dùng cache như transaction serializable với các API write |
| Event handler | Đổi event thành key cần xử lý | Thực hiện logic nghiệp vụ nặng, ghi API lặp |
| Workqueue | Gộp, lập lịch, hạn chế tốc độ retry cho key | Đóng vai durable message broker hoặc nơi lưu trạng thái duy nhất |
| Reconcile worker | So sánh desired/actual rồi ghi thay đổi có kiểm soát | Chỉ chạy khi có một loại event cụ thể; tin event payload luôn mới |
| Controller manager | Khởi chạy informer/worker, leader election, shutdown | Cho nhiều replica cùng ghi vào hệ thống ngoài mà không điều phối |

## 2. List: biết cluster đang có gì trước khi theo dõi thay đổi

### 2.1. Một lệnh LIST cung cấp tập đối tượng và phiên bản quan sát

Kubernetes API cho phép liệt kê các resource theo scope. Với client-go, một lệnh `List` thường trả một tập object kèm `ListMeta.ResourceVersion`; đối với tập lớn, API có thể trả nhiều trang qua `limit` và `continue`. Các trang `continue` trong một danh sách nhất quán được thiết kế để thấy cùng một snapshot theo ngữ nghĩa API, nếu quá trình phân trang vẫn hợp lệ.

Ví dụ lệnh chỉ đọc:

```bash
kubectl config current-context
kubectl -n app get deployments -o wide
kubectl -n app get deployments -o json
kubectl -n app get pods -l app=catalog -o wide
```

Trong JSON, phân biệt:

- `metadata.resourceVersion` của **List object**: checkpoint phiên bản tập kết quả dùng cho các thao tác watch/list tiếp theo theo quy tắc API.
- `items[i].metadata.resourceVersion`: phiên bản của từng object, hữu ích cho optimistic concurrency khi update.
- `metadata.uid`: danh tính object; cùng `namespace/name` có thể được xóa rồi tạo lại với UID mới.
- `metadata.generation`: thường tăng khi phần desired spec thay đổi; controller có thể dùng để báo `status.observedGeneration`.

`resourceVersion` là **opaque token**, không phải đồng hồ, mốc thời gian hay số cho phép cộng/trừ tùy tiện. Giá trị/version semantics có thể phụ thuộc loại thao tác và cơ chế lưu trữ; không viết thuật toán “cộng 1 rồi watch”.

### 2.2. Vì sao phải List trước Watch?

Nếu chỉ mở Watch từ thời điểm controller khởi động, những object đã tồn tại từ trước nhưng không có thay đổi mới có thể **không bao giờ được reconcile**. Nếu chỉ List rồi ngừng, mọi thay đổi sau snapshot sẽ bị bỏ qua.

Mô hình kết hợp:

1. List tập đối tượng ban đầu theo scope/selector.
2. Xây dựng cache từ snapshot và nắm checkpoint `resourceVersion` tương ứng.
3. Watch từ checkpoint đó để nhận thay đổi tiếp theo.
4. Nếu watch hết thời gian hoặc mất kết nối, nối lại đúng cách; nếu phiên bản quá cũ, thực hiện relist/khôi phục qua cơ chế thư viện.

Bỏ qua bước 3 có **khoảng trống quan sát** giữa lần List và lần poll tiếp. Làm watch mà không có bước dựng state ban đầu cũng khiến controller không xử lý các object không thay đổi.

```mermaid
sequenceDiagram
    participant C as Controller / Informer
    participant A as API server
    participant K as Local cache
    C->>A: LIST /webapps
    A-->>C: Snapshot + list.resourceVersion=rvA
    C->>K: Lưu trạng thái ban đầu
    C->>A: WATCH /webapps từ rvA
    A-->>C: ADDED / MODIFIED / DELETED...
    C->>K: Cập nhật cache, phát handler
    Note over C,A: Stream có thể đóng do timeout/connection
    C->>A: WATCH tiếp với checkpoint phù hợp
    Note over C,A: Nếu resourceVersion quá cũ: relist/khởi tạo lại stream
```

`rvA` là ký hiệu minh họa, **không** phải cú pháp version thật. Ở mức client-go, `Reflector` và các thành phần bên trong informer thường thực hiện list/watch và quản lý checkpoint; người viết controller không nên tự dựng một watch loop mới chỉ để thay thế cơ chế đã được thư viện xử lý.

### 2.3. LIST lớn: pagination và giới hạn tải

Khi hàng chục nghìn object cùng loại tồn tại:

- Dùng informer có phạm vi namespace hoặc selector hợp lý nếu kiến trúc cho phép.
- Không lặp List toàn cluster cho mỗi event.
- Không đọc toàn bộ Kubernetes API mỗi lần reconcile một key.
- Chọn `limit`/pagination phù hợp nếu tự dùng client API để thống kê; không kết hợp tùy tiện các trang ở thời điểm khác nhau thành một snapshot nhất quán.
- Theo dõi API server request rate, response size, LIST latency, cache memory và quyền truy cập.

Không lạm dụng label selector để **bỏ mất** object cần cleanup: nếu một object thôi còn khớp selector, controller phải hiểu nó sẽ biến mất khỏi tập quan sát; logic lọc và ownership phải được thiết kế cho cả thêm, sửa và xóa.

## 3. Watch: luồng thay đổi liên tục nhưng không phải log vĩnh viễn

### 3.1. Các loại event cơ bản

Một Watch API có thể phát:

| Event type | Ý nghĩa thông thường | Cách dùng ở controller |
| --- | --- | --- |
| `ADDED` | Object xuất hiện trong tập đang watch | Enqueue key để đối chiếu |
| `MODIFIED` | Object có phiên bản/trạng thái mới | Enqueue nếu thay đổi đáng quan tâm hoặc cần bảo đảm reconcile |
| `DELETED` | Object rời tập quan sát hoặc đã bị xóa | Enqueue key cho cleanup/reconcile ownership |
| `BOOKMARK` | Mốc tiến độ `resourceVersion` nếu server gửi | Hữu ích cho checkpoint; không mang object nghiệp vụ đầy đủ |
| `ERROR` | API báo lỗi của watch, có thể kèm status | Xử lý theo client/watch machinery, tránh coi là object bình thường |

`BOOKMARK` không được đảm bảo xuất hiện theo lịch; việc yêu cầu bookmark cũng không biến watch thành hàng đợi bền vững. Một số API behavior tùy khả năng server, version và resource. Hãy dựa vào client-go informer đúng cách thay vì phụ thuộc một số lượng event bookmark nhất định.

Khi Pod/Deployment/CR thay đổi liên tục, có thể có nhiều event trước khi worker kịp xử lý. Controller không cần thực thi từng payload event nếu mục tiêu là **trạng thái cuối**; nó phải có cơ chế đọc state mới nhất và cập nhật idempotent.

### 3.2. `resourceVersion` quá cũ và lỗi HTTP 410 Gone

API server chỉ giữ lịch sử thay đổi giới hạn; watch từ checkpoint quá cũ có thể thất bại với lỗi `410 Gone`/`ResourceExpired`. Cách đúng không phải “tiếp tục cộng version” hoặc bỏ qua tất cả thay đổi đã mất. Phải khôi phục **tập state hiện tại** (relist) rồi tiếp tục watch theo checkpoint mới; thư viện informer/reflector thường xử lý chu trình này.

Tình huống:

1. Controller ngắt kết nối lâu, từ lúc còn Deployment `replicas=2`.
2. Người dùng đổi lên 5, rồi xuống 3 trong lúc controller offline.
3. Khi reconnect, sự kiện tăng lên 5 có thể không còn trong watch history.
4. Reconcile nhìn spec hiện tại là 3 và đưa Deployment về **3 replica**, không cần “phát lại” lịch sử 2 → 5 → 3 để đúng desired state.

Với nghiệp vụ phải xử lý **mọi chuyển đổi trạng thái** như mỗi payment hay event audit, **không dùng Kubernetes Watch làm durable event bus**. Dùng hệ thống thông điệp/bản ghi giao dịch phù hợp và thiết kế dedup/idempotency riêng.

### 3.3. Watch có thể đóng mà không có lỗi logic

Watch connection có thể đóng do timeout, cân bằng tải, chuyển leader API server, mạng lỗi hoặc pressure. Đây là sự kiện bình thường trong vận hành một controller dài hạn. Điều quan trọng là:

- Client reconnect với retry/backoff hợp lý, tránh vòng lặp request dồn lên API khi lỗi.
- Không xóa local cache hoặc tạo lại mọi resource khi vừa thấy một lần disconnect.
- Theo dõi watch errors, relist rate, độ trễ cache và thời gian đến khi đồng bộ trở lại.
- Nếu API không còn khả dụng, worker có thể đọc cache **cũ**; không coi state cache là xác nhận chắc chắn điều kiện hiện tại của cluster.
- Không ghi side effect ngoài cluster liên tục chỉ vì watch bị reconnect.

### 3.4. Khác nhau giữa `kubectl --watch` và informer

`kubectl get pods --watch` rất hữu ích để **quan sát** trong lúc debug:

```bash
kubectl -n app get pods --watch
kubectl -n app get deployments --watch
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Nhưng CLI watch không phải thư viện cache + queue + retry chuyên dùng cho controller. Việc nhìn màn hình liên tục hiển thị nhiều sự kiện không có nghĩa controller phải xử lý riêng từng dòng. CLI cũng bị giới hạn RBAC và có thể ngắt khi terminal đóng.

## 4. Informer: biến ListWatch thành cache có callback

### 4.1. Các khối bên trong

Trong client-go, luồng xây dựng cơ bản có những khái niệm:

- **ListerWatcher / ListWatch:** thực hiện lệnh List và Watch cho một resource/scope/selector.
- **Reflector:** đưa trạng thái list/watch vào cấu trúc lưu cục bộ; thực hiện xử lý reconnect/relist.
- **Store/indexer:** cache object, thường lập chỉ mục theo namespace/name và có thể có index khác.
- **SharedInformer:** chia sẻ một luồng quan sát/cache cho nhiều handler của cùng tập object, thay vì mỗi handler mở watch riêng.
- **Event handler:** `OnAdd`, `OnUpdate`, `OnDelete` nhận tín hiệu từ informer để enqueue key.
- **Lister:** cung cấp truy cập nhanh đối tượng từ cache, **không** thực hiện GET trực tiếp tới API server mỗi lần gọi.

```mermaid
flowchart LR
    A["API server"] -->|LIST + WATCH| B["Reflector / ListWatch"]
    B --> C["Local indexer / informer store"]
    C --> E["Lister.Get(namespace/name)"]
    C --> D["OnAdd / OnUpdate / OnDelete"]
    D --> Q["Workqueue: keys"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    W1 --> R["Reconcile state"]
    W2 --> R
    E --> R
    R -->|Create / Patch / Status| A
    A -.->|Event tiếp theo| B
```

Tài nguyên API được viết bởi worker sẽ tạo event mới và có thể quay về queue. Đây không phải lỗi: **reconciliation phải hội tụ**, nghĩa là khi state đã khớp thì các lần gọi tiếp theo không tạo thêm write vô ích.

### 4.2. Một informer được chia sẻ có ý nghĩa gì?

Nếu controller cần nhiều handler đối với Deployments, dùng cùng một shared informer (qua factory phù hợp) để tránh mở nhiều luồng watch/list giống nhau. Khi theo dõi nhiều loại resource khác nhau (ví dụ `WebApp` và `Deployment`), vẫn cần các informer tương ứng; factory giúp quản lý lifecycle và scope thống nhất.

Lợi ích và giới hạn:

| Lợi ích | Giới hạn cần nhớ |
| --- | --- |
| Giảm request List/Watch lặp | Cache tiêu thụ RAM; phạm vi quá rộng gây tăng memory |
| Đọc nhanh từ local lister | Dữ liệu có **eventual consistency**, có thể chưa phản ánh update vừa ghi |
| Handler nhận thông báo thêm/sửa/xóa | Callback có thể đến nhiều lần do relist/resync; không là exactly-once |
| Hỗ trợ index theo key | Index chỉ trả dữ liệu đã có trong cache; sai selector/scope thì thiếu object |
| Có thể WaitForCacheSync trước worker | Cache sync ban đầu không bảo đảm hai informer có snapshot đồng thời tuyệt đối |

### 4.3. `HasSynced` và `WaitForCacheSync`

Khi start informer, cần chờ cache ban đầu đồng bộ trước khi cho worker bắt đầu reconcile. Nếu worker chạy quá sớm, lister có thể trả `NotFound` cho object thật đang tồn tại, dẫn đến hành động tạo trùng hoặc dọn dẹp sai.

Pseudocode:

```go
// Pseudocode khái niệm, không phải API client-go hoàn chỉnh.
factory := NewInformerFactory(client, namespace, options)
webAppInformer := factory.WebApps()
deploymentInformer := factory.Deployments()

factory.Start(ctx.Done())

if !WaitForCacheSync(ctx.Done(),
    webAppInformer.HasSynced,
    deploymentInformer.HasSynced) {
    return fmt.Errorf("initial informer cache sync failed")
}

startWorkers(ctx, 3)
<-ctx.Done()
shutdownQueueAndWaitWorkers()
```

Trong code thực, tên factory/client cho CRD tùy code generator/dynamic informer/framework. Với client-go `SharedInformerFactory` có phương thức start và cache-sync; phải kiểm tra API đúng version dependency. Điểm quan trọng là **không bỏ qua lỗi sync**, đồng thời tôn trọng cancellation để tránh controller treo vô hạn lúc API server không kết nối được.

**Cache sync** chủ yếu nói rằng giai đoạn list ban đầu được xử lý xong. Nó không có nghĩa mọi API controller khác đã cập nhật hoặc cache của hai resource có cùng thời điểm snapshot.

### 4.4. Resync khác relist

Đây là chỗ rất dễ hiểu sai:

- **Relist** là truy vấn API lại để đồng bộ tập object khi cần, chẳng hạn sau checkpoint quá cũ.
- **Informer resync** có thể kích hoạt callback `OnUpdate` lại cho object có trong local store theo chu kỳ được cấu hình, ngay cả khi `resourceVersion` không thay đổi; không nhất thiết tạo một lần gọi LIST mới lên API.
- **Reconcile định kỳ** là quyết định cấp controller, có thể dùng `AddAfter`, resync hoặc cơ chế riêng để kiểm tra drift, nhất là với tài nguyên bên ngoài Kubernetes.

Không dựa vào resync để “chữa” vòng reconcile không idempotent. Nếu một `OnUpdate` do resync làm controller gửi email lần nữa, lỗi nằm trong thiết kế điều khiển side effect.

### 4.5. OnUpdate nên quyết định enqueue thế nào?

Ví dụ cập nhật Deployment chỉ thay `status.availableReplicas` thường không cần sửa `spec` của WebApp, nhưng lại có thể cần update `status` của WebApp. Nếu lọc hết mọi update có `metadata.generation` không đổi, bạn có thể **bỏ qua status change** quan trọng. Ngược lại, enqueue mọi update đều an toàn về tính đúng đắn khi reconcile hội tụ, nhưng có thể tăng tải.

Một cách cân bằng:

- Enqueue mọi thay đổi có ảnh hưởng desired state hoặc condition cần công bố.
- Dùng predicates/so sánh cụ thể nếu cần giảm tải, với test chứng minh không bỏ sót tín hiệu.
- Khi không chắc, ưu tiên reconcile rẻ/idempotent trước khi tối ưu lọc event.
- Không so sánh pointer của object cache như dữ liệu có thể mutate; coi object nhận từ lister là **read-only**, deep-copy nếu cần sửa bản tạm.

## 5. Event handlers: chuyển thay đổi thành key

### 5.1. Key không phải toàn bộ object

Với namespace-scoped resource, key thường ở dạng `namespace/name`; với cluster-scoped object, key có thể chỉ là `name`. Handler nên chuyển object thành key và đưa vào queue, thay vì đưa con trỏ object vào một luồng xử lý dài (object có thể đã cũ).

```go
// Pseudocode: tên type và hàm khái niệm, minh họa ba callback.
OnAdd(obj):
    key := NamespaceNameKey(obj)
    queue.Add(key)

OnUpdate(oldObj, newObj):
    key := NamespaceNameKey(newObj)
    queue.Add(key)

OnDelete(objOrTombstone):
    key := KeyFromObjectOrDeletedTombstone(objOrTombstone)
    queue.Add(key)
```

Trong client-go, có thể dùng helper `cache.MetaNamespaceKeyFunc` và `cache.DeletionHandlingMetaNamespaceKeyFunc` theo API version phù hợp. Cần phân biệt:

- **Key dedupe**: nhiều event cùng key có thể được queue gộp; không cần tạo một task độc lập cho từng event.
- **UID**: nếu object bị xóa rồi tạo lại cùng `namespace/name`, controller phải nhận diện object mới qua UID/generation khi quản lý external resources hoặc finalizer.
- **Event payload**: chỉ là tín hiệu; khi worker thực hiện có thể đã có bản mới hơn, thậm chí object không còn.

### 5.2. `DeletedFinalStateUnknown` và tombstone

Trong một số trường hợp, informer có thể không nhận đúng event xóa của một object trước khi cache đồng bộ lại. Handler `OnDelete` có thể nhận một **tombstone** thay vì object trực tiếp, thường biểu diễn bằng `cache.DeletedFinalStateUnknown` trong client-go. Tombstone có thể chứa object cuối cùng và key.

Nếu handler cast trực tiếp `obj.(*v1.Pod)` mà không xét tombstone, controller có thể panic hoặc bỏ qua cleanup. Dùng hàm chuyển key hỗ trợ tombstone hoặc nhánh xử lý rõ ràng.

Pseudocode:

```go
func keyForDelete(obj interface{}) (string, error) {
    // Hàm từ client-go xử lý cả object và DeletedFinalStateUnknown.
    return cache.DeletionHandlingMetaNamespaceKeyFunc(obj)
}
```

Tình huống delete và recreate nhanh cùng tên cần cẩn thận: reconcile key đọc được object mới thì **không được xóa tài nguyên của object mới** chỉ vì event đến từ object cũ. Khi tác động hệ thống ngoài, có thể phải giữ UID cũ trong metadata công việc hoặc dựa vào finalizer/owner identity và kiểm tra precondition.

### 5.3. Watch cả resource chính lẫn resource phụ

Controller WebApp quan tâm ít nhất hai nguồn:

1. **WebApp**: thay `spec.image`, `spec.replicas`, deletion timestamp hoặc finalizer làm desired state thay đổi.
2. **Deployment do controller quản lý**: bị chỉnh trực tiếp, bị xóa, rollout đổi condition; cần enqueue **WebApp chủ sở hữu** để sửa drift/cập nhật status.

Mẫu quan hệ:

```mermaid
flowchart TD
    WA["WebApp catalog thay đổi"] -->|OnAdd/Update/Delete| Q["Queue: app/catalog"]
    DP["Deployment catalog thay đổi hoặc bị xóa"] -->|Owner reference| OWNER["Xác định WebApp chủ sở hữu"]
    OWNER --> Q
    Q --> RECON["Reconcile WebApp app/catalog"]
    RECON --> APPLY["Đối chiếu và điều chỉnh Deployment/status"]
    APPLY --> DP
```

Khi dùng `ownerReferences`, phải tôn trọng quy tắc namespace/scope của Kubernetes. Không tham chiếu owner khác namespace cho dependent namespace-scoped. Phải kiểm tra owner kind/API group/UID, không chỉ tên; tránh vô tình “adopt” Deployment người dùng tự tạo mà không có quyền sở hữu phù hợp.

Có thể dùng informer Deployment theo namespace hoặc indexer theo owner UID để map event phụ về parent. Nếu resource phụ thiếu owner reference hoặc owner đã bị xóa, controller cần có chính sách rõ ràng: bỏ qua, dọn nếu đúng ownership, hoặc báo lỗi để can thiệp.

## 6. Workqueue: không xử lý event như một durable message queue

### 6.1. Tại sao cần queue?

Informer có thể nhận 100 event trong vài giây, nhưng API tạo Deployment chỉ đáp ứng được vài chục thao tác mỗi giây. Workqueue dùng key giúp:

- Chống các event liên tiếp cùng key tạo nhiều lần xử lý không cần thiết.
- Phân tách callback và xử lý chậm.
- Có nhiều worker song song cho **những key khác nhau**.
- Hỗ trợ delayed requeue và rate-limited retry.
- Cho phép shutdown có kiểm soát, không tiếp tục nhận vô hạn work mới.

Một workqueue điển hình có các thao tác ý nghĩa như `Add`, `Get`, `Done`, `AddRateLimited`, `Forget`, `NumRequeues` và `ShutDown`. Với client-go mới, API queue có thể dùng kiểu generic `Typed...`; tên constructor khác theo version nhưng semantics ở đây là cốt lõi.

### 6.2. Queue có deduplication theo key, không có exactly-once

Giả sử informer nhận:

```text
10:00:00 WebApp app/catalog replicas 2 -> 3
10:00:01 Deployment app/catalog available 1 -> 2
10:00:02 WebApp app/catalog image v1 -> v2
10:00:03 Deployment app/catalog available 2 -> 3
```

Tất cả có thể dẫn tới cùng key `app/catalog`. Queue có thể gộp hoặc đánh dấu key đang xử lý là dirty để chạy lại một lần sau; worker **không nhất thiết chạy bốn lần**. Nếu worker đã xử lý lần đầu và có update trong lúc đó, key cần được tái đưa vào sau `Done` theo semantics queue.

Chú ý:

- Key trong queue là **ý định kiểm tra lại**, không phải payload event đủ để replay.
- Sau crash, queue nằm trong RAM có thể mất. Khi controller khởi động lại, informer sẽ List các object hiện có để tái tạo công việc.
- Cùng key không được worker xử lý đồng thời từ một queue theo thiết kế cơ bản, nhưng **hai controller replica có queue riêng** vẫn có thể cùng reconcile nếu không leader election hoặc cơ chế điều phối khác.
- Workqueue không tự mang lại transaction hoặc phân tán khóa cho hệ thống bên ngoài.

### 6.3. Vòng worker và quy tắc xử lý thành công/lỗi

Pseudocode mô tả trình tự:

```go
// Pseudocode phiên bản-neutral, không phải code client-go đầy đủ.
func worker(ctx, queue):
    while not ctx.Done():
        key, shutdown := queue.Get()
        if shutdown:
            return

        err := reconcile(ctx, key)
        queue.Done(key)

        if err == nil:
            queue.Forget(key)            // reset retry history
        else if isPermanentError(err):
            recordConditionAndEvent(key, err)
            queue.Forget(key)            // đừng retry nóng mãi
        else:
            queue.AddRateLimited(key)    // backoff theo rate limiter
```

Trong code thực, nên dùng `defer queue.Done(item)` trong hàm xử lý để chắc chắn luôn gọi khi return/panic được xử lý. Tùy cách triển khai, thứ tự `Forget`/`Done` và type của item nên tuân thủ semantics workqueue phiên bản đã chọn; pseudocode trên nhấn mạnh rằng **mỗi Get phải có Done**, thành công phải **Forget**, lỗi tạm thời phải **backoff**, lỗi vĩnh viễn phải **ghi condition và tránh vòng lặp vô hạn**.

Cần một cơ chế để lỗi “vĩnh viễn” được đánh giá lại khi người dùng sửa `spec`, Secret hoặc dependency; việc `Forget` không có nghĩa không bao giờ enqueue lại key. Handler phải quan sát các nguồn thay đổi có liên quan hoặc có lịch kiểm tra được kiểm soát.

### 6.4. Rate limiter và retry budget

Các lỗi tạm thời như HTTP 429/503, timeout API, conflict hoặc backend chưa sẵn sàng cần retry theo backoff. Các lỗi cấu hình như invalid image format, thiếu field bắt buộc hoặc policy cấm tạo đối tượng thường không nên bị retry nóng liên tục. Từng loại lỗi có thể cần policy khác nhau:

| Lỗi | Hướng xử lý |
| --- | --- |
| API timeout/`TooManyRequests` | Retry có rate limiting, tôn trọng `Retry-After` nếu thư viện/hợp đồng cung cấp |
| `Conflict` khi update | GET lại state mới nhất rồi tính patch/update mới; retry có giới hạn |
| Dependency chưa Ready | Requeue sau khoảng thời gian thích hợp, cập nhật status điều kiện |
| Validation lỗi từ `spec` | Đặt `InvalidSpec` condition; chờ người dùng sửa và event mới |
| `Forbidden` do RBAC sai | Báo lỗi vận hành và cấu hình quyền; không request liên tục vô hạn |
| API server không liên lạc | Backoff cấp worker và kiểm soát tổng QPS; tránh retry storm |
| External API tạo resource thành công nhưng response mất | Kiểm tra idempotency/operation ID trước khi tạo lại |

Tránh một vòng lặp retry không giới hạn chạy ở **cả worker, HTTP client, framework và gateway**. Kết hợp nhiều tầng có thể nhân số lần request. Giữ retry budget và giới hạn concurrency phù hợp với API server cũng như external services.

### 6.5. Requeue có thời gian và hoạt động dài

Nếu controller cần kiểm tra lại một trạng thái sau 30 giây, có thể enqueue key bằng cơ chế delayed scheduling như `AddAfter` hoặc trả một kết quả tương đương `RequeueAfter` trong framework điều khiển. Không ngủ `time.Sleep(30s)` trong worker: như vậy chiếm worker và cản các key khác.

Với external resource có trạng thái asynchronous, ví dụ yêu cầu tạo load balancer rồi đợi cloud controller hoàn tất, reconcile nên:

1. Gửi một yêu cầu idempotent với correlation ID/operation ID.
2. Lưu/gắn trạng thái đủ để biết yêu cầu đã được gửi.
3. Requeue có kiểm soát.
4. Lần sau đọc lại trạng thái thật từ API/cloud.
5. Cập nhật condition khi hoàn tất hoặc thất bại.

## 7. Reconcile: thuật toán hội tụ qua nhiều lần gọi

### 7.1. Các bước điển hình

Với key `app/catalog`:

1. Phân tách namespace/name; kiểm tra định dạng key.
2. Lấy `WebApp` từ informer lister. Nếu không tồn tại, xử lý xóa/garbage collection theo ownership và finalizer.
3. Nếu có `deletionTimestamp`, chạy nhánh cleanup đã xác định.
4. Validate spec và điều kiện tiên quyết.
5. Tính desired Deployment từ spec hiện tại.
6. Lấy Deployment hiện có và so sánh những field do controller sở hữu.
7. Create nếu chưa có, patch/update nếu khác, không ghi nếu đã khớp.
8. Lấy/đánh giá status availability phù hợp, update `WebApp.status.conditions` và `observedGeneration` khi đã quan sát được thay đổi.
9. Trả kết quả: thành công, retry có backoff hoặc requeue sau để đợi readiness.

```mermaid
flowchart TD
    K["Get key từ queue"] --> P["Đọc parent WebApp từ cache"]
    P --> E{"Parent còn tồn tại?"}
    E -->|Không| CLEAN["Cleanup nếu cần và an toàn"]
    E -->|Có| DEL{"Có deletionTimestamp?"}
    DEL -->|Có| FIN["Finalizer cleanup, gỡ finalizer khi hoàn tất"]
    DEL -->|Không| VAL{"Spec hợp lệ?"}
    VAL -->|Không| STATUS["Ghi InvalidSpec condition; chờ sửa"]
    VAL -->|Có| DES["Tính desired Deployment"]
    DES --> ACT{"Child tồn tại và khớp spec?"}
    ACT -->|Chưa tồn tại| CREATE["Create child"]
    ACT -->|Có nhưng lệch| PATCH["Patch field do controller sở hữu"]
    ACT -->|Đã khớp| CHECK["Quan sát child status"]
    CREATE --> CHECK
    PATCH --> CHECK
    CHECK --> NEXT["Update status, requeue nếu cần"]
    CLEAN --> END["Done"]
    FIN --> END
    STATUS --> END
    NEXT --> END
```

Sơ đồ không thay thế xử lý conflict, stale cache và quy tắc concurrency. Với đối tượng vừa được create, lister có thể chưa nhận event kịp nên ngay sau create mà lister trả `NotFound` vẫn có thể là bình thường. Reconcile cần chờ/requeue hoặc đọc trực tiếp khi quyết định bắt buộc xác nhận.

### 7.2. Khi nào dùng cache, khi nào GET trực tiếp?

| Tình huống | Gợi ý |
| --- | --- |
| Tính desired state, tra parent hoặc child thông thường | Lister/cache thường đủ và giảm QPS API |
| Vừa update/create và cần ngay lập tức biết bản server mới nhất | Có thể cần GET trực tiếp hoặc đợi event/requeue; cache chưa chắc đã cập nhật |
| Update yêu cầu `resourceVersion` mới, gặp `Conflict` | GET lại từ API hoặc theo helper retry-on-conflict, tính lại thay đổi |
| Cleanup liên quan nguy cơ xóa external resource | Xác minh UID/identity, owner và trạng thái authoritative để tránh xóa nhầm |
| Chỉ hiển thị số liệu trạng thái có thể trễ ngắn | Cache thường chấp nhận được, nhưng cần thông báo tính eventual consistency |

**Không mutate object trả về từ informer cache.** Nếu cần patch từ object, tạo bản sao và xây patch có chủ đích. Đối với Server-Side Apply, phải hiểu `fieldManager`, ownership và conflict thay vì liên tục ghi đè mọi field của Deployment do controller khác quản lý.

### 7.3. Optimistic concurrency và status subresource

Kubernetes lưu `resourceVersion` để phát hiện một số trường hợp cập nhật dựa trên phiên bản cũ. Khi hai controller/người dùng cùng sửa object, một update có thể trả `Conflict`. Không vượt conflict bằng cách lặp update từ bản stale:

```go
// Pseudocode logic update có điều kiện.
for attempt := 1; attempt <= maxAttempts; attempt++ {
    current := apiGetWebApp(namespace, name)
    if current.notFound {
        return nil
    }
    desiredStatus := deriveStatus(current, deploymentState)
    if equalStatus(current.status, desiredStatus) {
        return nil
    }
    err := apiUpdateStatus(current.withStatus(desiredStatus))
    if err == nil {
        return nil
    }
    if !isConflict(err) {
        return err
    }
}
return RetryableConflict()
```

Lưu ý `status` thường là subresource riêng khi CRD cấu hình `subresources.status`; quyền `update/patch` cho `webapps/status` khác quyền sửa `webapps`. Controller phải tránh tự cập nhật `spec`/`metadata` không có lý do, và đặt `status.observedGeneration` tương ứng generation đã thực sự được đánh giá. Nếu viết status mỗi vòng kể cả khi không đổi, event `MODIFIED` có thể khiến controller tạo vòng tự kích hoạt không cần thiết.

### 7.4. Finalizer và vòng đời xóa

Nếu controller phải xóa external resource trước khi xóa WebApp, sử dụng finalizer có kiểm soát. Trình tự:

- Khi WebApp mới hợp lệ và chưa có finalizer, thêm finalizer theo chuẩn riêng của controller.
- Khi người dùng xóa WebApp, API ghi `deletionTimestamp`; object còn tồn tại vì finalizer.
- Reconcile thấy deletion, thực hiện cleanup **idempotent** ở external API; nếu resource đã không còn, coi như cleanup hoàn tất.
- Sau khi xác nhận dọn dẹp thành công và không để lại dữ liệu cần bảo vệ, gỡ finalizer.
- Nếu cleanup lỗi, giữ finalizer, đặt condition/Event và retry có backoff.

**Không giữ finalizer mà không có kế hoạch phục hồi controller**: nếu controller chết vĩnh viễn hoặc thiếu quyền cleanup, resource sẽ kẹt `Terminating`. Cũng không được gỡ finalizer tùy tiện chỉ để object biến mất. Thao tác hủy external resource phải dùng ID/UID phù hợp, không chỉ dựa vào tên vì tên có thể bị tái sử dụng.

### 7.5. Reconcile có thể chạy nhiều lần cho cùng một trạng thái

Giả sử một WebApp yêu cầu Deployment có ba replica; reconcile chạy năm lần liên tiếp do watch reconnect, resync và update status của Deployment. Nếu Deployment đã đúng desired spec, bốn lần tiếp theo nên gần như chỉ đọc, không gửi năm yêu cầu `Patch`/`Update` giống hệt.

Với hệ thống ngoài cluster, “create database nếu chưa có” có thể bị race giữa nhiều replica hoặc lỗi mất response. Cần idempotency key, unique external identifier, query-before-create có ràng buộc nghiệp vụ, hoặc công cụ transactional phù hợp. **Leader election giảm xác suất nhiều instance đồng thời hoạt động nhưng không thay thế thiết kế idempotent**, nhất là khi lease chuyển chủ hoặc process cũ chưa dừng.

## 8. Ví dụ kiến trúc controller WebApp từ đầu đến cuối

Ví dụ mang tính khái niệm để nối các mảnh đã học, **không phải mã production có thể biên dịch ngay**. Một triển khai thật cần định nghĩa CRD, generated typed client/informer/lister hoặc dynamic client, scheme/serializer, controller-runtime nếu chọn, RBAC, error handling và unit/integration tests.

### 8.1. Tài nguyên và quan hệ ownership

Người dùng tạo WebApp. Controller tạo Deployment với owner reference trỏ về WebApp và gắn nhãn phân biệt. Event của cả WebApp và Deployment sẽ enqueue **cùng key của WebApp**.

```yaml
apiVersion: apps.demo.example.io/v1alpha1
kind: WebApp
metadata:
  name: catalog
  namespace: app
spec:
  image: registry.example.com/catalog:v2
  replicas: 3
  port: 8080
```

Cần CRD tương thích và controller riêng để mẫu YAML trên có hiệu lực. Không dùng `kubectl apply` nếu chưa cài CRD. Nếu Pod template Deployment cần readiness/liveness, resource requests, Secret hoặc Service, controller phải quyết định rõ field do nó quản lý và cách người dùng cấu hình chúng trong WebApp spec.

### 8.2. Khởi chạy informer và workers

```go
// Pseudocode, tên type chỉ minh họa kiến trúc.
func RunController(ctx, webAppClient, kubeClient) error {
    webApps := NewWebAppInformer(webAppClient, namespace="app")
    deployments := NewDeploymentInformer(kubeClient, namespace="app")
    queue := NewRateLimitingKeyQueue("webapp-controller")

    webApps.AddEventHandler(
        OnAdd:    func(obj) { queue.Add(key(obj)) },
        OnUpdate: func(old, now) { queue.Add(key(now)) },
        OnDelete: func(obj) { queue.Add(deleteAwareKey(obj)) },
    )
    deployments.AddEventHandler(
        OnAdd:    func(obj) { enqueueOwnerWebApp(queue, obj) },
        OnUpdate: func(old, now) { enqueueOwnerWebApp(queue, now) },
        OnDelete: func(obj) { enqueueOwnerWebApp(queue, unwrapTombstone(obj)) },
    )

    webApps.Run(ctx.Done())
    deployments.Run(ctx.Done())

    if !WaitForCacheSync(ctx.Done(),
        webApps.HasSynced, deployments.HasSynced) {
        return Error("cache not synced")
    }

    runWorkerPool(ctx, workerCount=3, queue, reconcile)
    return nil
}
```

Những điểm quan trọng không nằm ở cú pháp:

- Có hai informer vì controller quản lý parent WebApp và theo dõi child Deployment.
- Handler **chỉ** enqueue; không tạo Deployment ngay khi OnAdd chạy.
- Worker chỉ bắt đầu sau khi cả hai cache sync xong.
- Workqueue có hạn chế tốc độ retry; số worker có giới hạn.
- Shutdown tôn trọng cancellation: ngừng enqueue, cho các thao tác đang chạy kết thúc trong thời hạn, gọi `Done` phù hợp.

### 8.3. Pseudocode reconcile

```go
func Reconcile(ctx, key string) error {
    ns, name := splitNamespaceName(key)
    parent, err := webAppLister.Get(ns, name)

    if IsNotFound(err) {
        // Parent đã biến mất: không được xóa child cùng tên
        // nếu UID/owner không khớp.
        return reconcileOrphansSafely(ctx, ns, name)
    }
    if err != nil { return err }

    if parent.DeletionTimestamp != nil {
        return finalizeIdempotently(ctx, parent)
    }
    if err := validate(parent.Spec); err != nil {
        return updateInvalidSpecCondition(ctx, parent, err)
    }

    desired := buildDeployment(parent)
    actual, err := deploymentLister.Get(ns, name)

    if IsNotFound(err) {
        err = createDeployment(ctx, desired)
        if IsAlreadyExists(err) { return RequeueSoon() }
        return err
    }
    if err != nil { return err }

    if !ownedByUID(actual, parent.UID) {
        return PermanentConflict("Deployment exists with different owner")
    }

    if !desiredFieldsEqual(actual, desired) {
        return patchOwnedFieldsWithConflictHandling(ctx, actual, desired)
    }
    return updateWebAppStatusIfChanged(ctx, parent, actual.Status)
}
```

`RequeueSoon`, `PermanentConflict` và các hàm khác chỉ diễn tả chính sách xử lý; không phải API Kubernetes thật. Trong implementation thực, chú ý:

- `NotFound` và `AlreadyExists` có thể phát sinh do cache chưa đồng bộ theo thời điểm hay do cuộc đua API.
- Parent có thể bị xóa/tái tạo trong lúc worker chạy; phải xét UID.
- Owner reference phải hợp lệ và đúng scope; tên Deployment trùng chưa đủ điều kiện để chiếm quyền quản lý.
- `Deployment.status.availableReplicas` cập nhật bất đồng bộ sau khi spec thay đổi.
- Khi tạo/patch thành công, một lần reconcile mới có thể được kích hoạt bởi watch, không cần tự chạy vòng bận chờ ngay.
- Trạng thái lỗi nghiệp vụ nên được công bố trong `WebApp.status.conditions`; không nên chỉ log error rồi retry nóng.

### 8.4. RBAC tối thiểu cho ví dụ

Ví dụ `Role` namespace `app` dưới đây giả định CRD `webapps.apps.demo.example.io` đã tồn tại và controller chỉ quản lý namespace này. Không cấp cluster-admin chỉ để triển khai một controller demo.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: webapp-controller
  namespace: app
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: webapp-controller
  namespace: app
rules:
  - apiGroups: ["apps.demo.example.io"]
    resources: ["webapps"]
    verbs: ["get", "list", "watch", "patch", "update"]
  - apiGroups: ["apps.demo.example.io"]
    resources: ["webapps/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: webapp-controller
  namespace: app
subjects:
  - kind: ServiceAccount
    name: webapp-controller
    namespace: app
roleRef:
  kind: Role
  name: webapp-controller
  apiGroup: rbac.authorization.k8s.io
```

Quyền `patch/update` `webapps` được nêu để xử lý metadata finalizer; nếu controller không dùng finalizer hoặc chỉ patch metadata, có thể giới hạn quyền hơn theo thiết kế API. Nếu controller cần quản lý Service, Event, Lease hoặc resource khác, cần bổ sung **chính xác** quyền cần thiết. CRD là cluster-scoped và việc cài CRD không thuộc Role namespace này. Đây là ví dụ minh họa, không bao gồm YAML Deployment chạy binary controller hay CRD schema.

Kiểm tra quyền trong cluster được phép:

```bash
kubectl auth can-i list webapps.apps.demo.example.io \
  -n app --as=system:serviceaccount:app:webapp-controller
kubectl auth can-i watch webapps.apps.demo.example.io \
  -n app --as=system:serviceaccount:app:webapp-controller
kubectl auth can-i patch webapps.apps.demo.example.io/status \
  -n app --as=system:serviceaccount:app:webapp-controller
kubectl auth can-i create deployments.apps \
  -n app --as=system:serviceaccount:app:webapp-controller
```

`--as` có thể yêu cầu **quyền impersonate**; nếu không được phép, không kết luận service account thiếu quyền chỉ vì lệnh bị `Forbidden` ở bước impersonation. Có thể dùng `kubectl auth can-i` với đúng danh tính đang đăng nhập hoặc nhờ quản trị viên kiểm tra qua quy trình thích hợp.

## 9. Nhiều controller replica và leader election

### 9.1. Một leader hoạt động, replica dự phòng chờ

Khi chạy nhiều Pod controller để tăng khả dụng, mỗi Pod có bộ nhớ, informer và queue riêng. Nếu tất cả đều reconcile đồng thời:

- Cùng create Deployment có thể tranh `AlreadyExists`.
- Status update có thể trả `Conflict`.
- External side effect có thể bị tạo trùng nếu API ngoài không hỗ trợ idempotency.
- Hai instance có thể phản ứng trái ngược khi dùng cache ở những thời điểm khác nhau.

Một giải pháp phổ biến là **leader election bằng Lease** trong Kubernetes: chỉ replica giữ lease điều khiển active reconciliation; những replica khác chờ để takeover. Lease có hạn sử dụng và cần renew; nếu một leader không thể gia hạn, nó phải dừng công việc nhanh, tôn trọng cancellation.

Ví dụ object Lease minh họa:

```yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: webapp-controller-leader
  namespace: app
spec:
  holderIdentity: controller-instance-a
  leaseDurationSeconds: 15
```

Không tạo/sửa Lease này thủ công để “chiếm leader”. Trong implementation thật, thư viện leader election cập nhật `renewTime`, `acquireTime`, `leaseTransitions` và xử lý tranh chấp bằng API. Người viết controller chọn cấu hình thời gian/identity phù hợp, **không** xem Lease như mutex tuyệt đối bảo vệ external resource trong mọi phân vùng mạng.

### 9.2. Failover vẫn cần idempotency

Khi Node chứa leader mất mạng, leader cũ có thể chưa nhận ra đã mất lease trong một khoảng ngắn, còn replica mới được bầu leader. Nếu cả hai có thể chạm external API, vẫn tồn tại nguy cơ overlapping operations. Vì vậy:

- Dùng precondition/UID/resourceVersion khi update tài nguyên Kubernetes.
- Dùng external operation ID, fencing token, lease bên ngoài hoặc cơ chế transactional phù hợp khi quản lý stateful resources nhạy cảm.
- Thiết kế mỗi reconcile chạy lại an toàn sau khi controller crash.
- Dừng worker đúng khi context bị hủy và tránh chạy goroutine detached không thể dừng.

Leader election tăng tính sẵn sàng controller nhưng không tự bảo đảm đúng một lần xử lý ở tất cả hệ thống liên quan.

## 10. Vận hành và quan sát một controller có informer/workqueue

### 10.1. Bộ metric cần có

| Metric / tín hiệu | Cách sử dụng |
| --- | --- |
| `workqueue_depth` | Số key đang chờ; tăng bền vững gợi ý worker không theo kịp |
| `workqueue_adds_total` | Lưu lượng enqueue; tăng đột biến có thể do event storm hoặc feedback loop |
| `workqueue_retries_total` | Số lần requeue vì lỗi; tăng liên tục cần điều tra nguyên nhân |
| Queue latency / unfinished work | Key chờ bao lâu và task bị xử lý lâu đến đâu |
| Reconcile duration / error / result | Latency, tỉ lệ lỗi, mã nguyên nhân và giới hạn theo controller |
| LIST/WATCH errors và reconnect | API/RBAC/network/thời gian checkpoint quá cũ |
| Cache sync time / failure | Khởi động chậm hay không thể list/watch |
| API QPS, HTTP 429, conflict | Controller có đang gây tải hoặc cạnh tranh quá mức không |
| `observedGeneration` lag và status conditions | Desired spec mới đã được controller quan sát và xử lý chưa |
| Leader status / lease renewal | Leader active, failover, số lần tranh chấp |

Các metric name tùy client-go/framework và phiên bản; một số workqueue metrics có thể tự được phát nếu đăng ký provider tương ứng, nhưng **không giả định** mọi controller đã xuất các metric đó. Tránh gắn key `namespace/name` hoặc UID vào mọi metric histogram vì cardinality có thể tăng rất cao; nên dùng log/trace cho từng key và metric aggregate theo controller/result.

### 10.2. Truy tìm lỗi theo đúng tầng

```bash
kubectl config current-context
kubectl -n app get deployment webapp-controller -o wide
kubectl -n app get pods -l app=webapp-controller -o wide
kubectl -n app describe deployment webapp-controller
kubectl -n app get events --sort-by=.metadata.creationTimestamp

# Các lệnh sau giả định deployment và label trên tồn tại.
kubectl -n app logs deployment/webapp-controller \
  --all-containers --tail=200 --timestamps

# Với leader election Lease:
kubectl -n app get lease webapp-controller-leader -o yaml

# Kiểm tra CRD/CR nếu được cài:
kubectl get crd webapps.apps.demo.example.io
kubectl -n app get webapps.apps.demo.example.io
```

Lệnh với tên minh họa không có nghĩa cluster nào cũng cài controller này. Nếu Deployment có nhiều replica, `kubectl logs deployment/...` có thể chỉ đọc một tập Pod nhất định tùy cách gọi và client version; để điều tra lỗi leader/follower nên chỉ định Pod và container cụ thể.

Phân loại triệu chứng:

- **Không có cache sync:** kiểm tra RBAC `list/watch`, CRD/API group có tồn tại, API connectivity, namespace selector và logs.
- **Cache có nhưng queue không tăng:** kiểm tra handler registration, mapping child→owner, filter/predicate và event type.
- **Queue tăng, worker không tiến:** kiểm tra worker start, Get/Done, deadlock, API latency, backoff và concurrency.
- **Reconcile liên tục dù state đã đúng:** kiểm tra patch status mỗi vòng, so sánh field sai, resync và feedback loop.
- **Create trùng/Conflict cao:** kiểm tra UID/owner, stale cache, nhiều replica không leader election và thuật toán retry.
- **Object kẹt Terminating:** kiểm tra finalizer, cleanup error, RBAC, external dependency và cơ chế phục hồi.
- **Đã create child nhưng không thấy Ready:** đọc status Deployment/Pod, scheduling, image pull, readiness, Service/network và Event; không đổ lỗi tự động cho informer.

### 10.3. Mẫu log có tương quan

```text
time=... controller=webapp key=app/catalog uid=... generation=12
action=reconcile-start queue_retries=2
desired_replicas=3 observed_replicas=2
action=patch-deployment result=success
action=update-status condition=Progressing
duration_ms=125
```

Không đưa Secret, token hoặc payload chứa dữ liệu cá nhân vào log. Key, UID, generation, correlation ID và kết quả API thường đủ để lần theo chuỗi xử lý. Log lỗi nên phân biệt: lỗi vĩnh viễn chờ user sửa, lỗi tạm thời retry, và lỗi không biết trạng thái external operation cần reconciliation.

## 11. Các tình huống điển hình

### Tình huống A: controller khởi động lại, object cũ không được xử lý

**Hiện tượng:** CR đã tồn tại trước khi controller khởi động; controller chỉ watch sự kiện mới nên bỏ sót object không thay đổi.

**Nguyên nhân:** không List ban đầu hoặc không enqueue tất cả object đã có khi cache khởi tạo.

**Sửa thiết kế:** dùng informer/ListWatch chuẩn, chờ cache sync và bảo đảm event `OnAdd` từ initial population hoặc enqueue thông qua cơ chế initial reconciliation. Test controller restart khi không có ai chỉnh CR.

### Tình huống B: watch ngắt lâu, lỗi `410 Gone`

**Hiện tượng:** controller offline, khi kết nối lại watch cũ bị từ chối vì version đã hết hạn.

**Nguyên nhân:** checkpoint resourceVersion quá cũ, không thể replay lịch sử từng event.

**Sửa thiết kế:** để reflector/informer relist/resume đúng cơ chế; reconcile dựa trên state hiện tại và kiểm tra kết quả hội tụ. Không cố xử lý “mọi sự kiện” bằng watch nếu nghiệp vụ cần log bền vững.

### Tình huống C: status update tạo vòng lặp vô hạn

**Hiện tượng:** sau mỗi OnUpdate, controller ghi lại `status.conditions` y nguyên; API phát MODIFIED, queue lại được enqueue, reconcile và ghi tiếp.

**Nguyên nhân:** luôn update status dù không thay đổi; không so sánh semantic equality hoặc observed generation.

**Sửa thiết kế:** chỉ update nếu status thật sự khác; lọc event có cân nhắc hoặc tối ưu reconcile idempotent; đo request QPS và reconcile count trước/sau.

### Tình huống D: Pod controller thứ hai tạo external resource trùng

**Hiện tượng:** hai replica đồng thời reconcile một CR và đều gọi external API tạo resource.

**Nguyên nhân:** mỗi Pod có queue/cache riêng; không có leader election/idempotency/fencing.

**Sửa thiết kế:** leader election hợp lệ, context cancellation khi mất lease, external operation ID hoặc unique constraint/fencing theo tính chất nghiệp vụ. Test kill leader ngay sau external API success nhưng trước status update.

### Tình huống E: lỗi RBAC khiến informer không sync

**Hiện tượng:** controller `Ready` ở Pod level nhưng không xử lý WebApp; log báo `Forbidden: cannot list ...`; queue rỗng.

**Nguyên nhân:** ServiceAccount có quyền `get` nhưng thiếu `list` hoặc `watch` trong namespace/cluster scope.

**Sửa thiết kế:** phân biệt Role/ClusterRole theo scope CRD instance, cấp đúng `get/list/watch` cho informer; thêm quyền `patch/update` subresource status nếu cần; startup/readiness nên phản ánh cache sync thực sự. Tránh cấp cluster-admin như giải pháp nhanh.

### Tình huống F: Deployment bị người dùng sửa nhưng WebApp không sửa lại

**Hiện tượng:** controller watch WebApp nhưng không watch Deployment; người dùng đổi Deployment image trực tiếp, WebApp spec không đổi nên không có event mới.

**Nguyên nhân:** thiếu nguồn kích hoạt từ child hoặc cơ chế periodic reconcile để phát hiện drift.

**Sửa thiết kế:** watch Deployment thuộc đúng owner UID, map child event về WebApp key; thêm resync/requeue định kỳ theo yêu cầu nếu external drift không xuất hiện trong watch.

### Tình huống G: delete callback panic vì tombstone

**Hiện tượng:** controller thỉnh thoảng panic khi object bị xóa trong lúc informer đang reconnect/relist.

**Nguyên nhân:** `OnDelete` giả định mọi payload là typed object, không xử lý `DeletedFinalStateUnknown`.

**Sửa thiết kế:** dùng helper lấy key có hỗ trợ tombstone, test delete/recreate nhanh và so UID trước cleanup.

### Tình huống H: queue backlog tăng sau lỗi API server

**Hiện tượng:** API 429/503 tăng, queue depth và retries tăng; worker tiếp tục gọi API liên tục làm cluster khó phục hồi.

**Nguyên nhân:** retry nóng, quá nhiều workers, patch không cần thiết hoặc nhiều tầng client cùng retry.

**Sửa thiết kế:** giảm QPS/concurrency, bật rate limiter/backoff và retry budget; chỉ ghi khi state thay đổi; giám sát workqueue depth/latency, phân biệt lỗi tạm thời/vĩnh viễn.

## 12. Thực hành an toàn trong sandbox

### 12.1. Bài thực hành quan sát List và Watch

Trong cluster thử nghiệm đã có quyền đọc Deployment/Pod:

```bash
kubectl config current-context
kubectl -n app get deployments -o wide
kubectl -n app get deployments -o json
kubectl -n app get deployments --watch
```

Ở terminal khác, trong **namespace lab được cấp phép**, cập nhật một Deployment thử nghiệm hoặc thay image/tag từ pipeline hợp lệ. Quan sát lệnh watch có event mới. Cần ghi lại `metadata.uid`, `metadata.resourceVersion` và `metadata.generation` qua những lần `get -o json`. Không giả định `resourceVersion` tăng đúng một đơn vị giữa hai lần đọc.

Nếu không có quyền thay tài nguyên hoặc không có Deployment thử nghiệm, chỉ thực hiện phần đọc; không sửa workload production để “tạo event”.

### 12.2. Bài thực hành cache và key dedupe

Trong một project demo riêng dùng client-go/framework được duyệt:

1. Đăng ký informer cho một namespace sandbox và chờ cache sync.
2. Handler chỉ enqueue key, log số lần nhận event và số lần reconcile.
3. Thay đổi nhanh một field của CR/Deployment demo nhiều lần.
4. Đo số event so với số reconcile thực tế; quan sát queue gộp key và reconcile dùng state mới nhất.
5. Restart controller khi resource không đổi; xác minh initial List khiến resource được đối chiếu.
6. Ngắt kết nối API tạm thời trong sandbox, xác minh reconnect/relist và không có duplicate external side effects.

**Tiêu chí đạt:** controller hội tụ về desired spec cuối cùng, không phải “số reconcile bằng số event”. Nếu controller phải duy trì tiến độ qua restart, state nghiệp vụ phải ở CR/status, resource liên quan hoặc datastore bền vững, không chỉ biến trong RAM.

### 12.3. Bài thực hành reconcile và retry

Dùng WebApp demo đã có CRD/controller phù hợp:

- Tạo một WebApp với `replicas=2`, xác minh child Deployment đúng owner UID.
- Thay `replicas=3`, xác minh controller cập nhật Deployment.
- Nếu được phép, sửa child Deployment bằng tay, xác minh controller sửa drift.
- Trong sandbox, khiến một dependency tạm thời unavailable, xem worker `AddRateLimited` thay vì retry nóng.
- Sửa lỗi cấu hình vĩnh viễn, xác minh status condition và event mới đánh thức reconcile.
- Xóa WebApp và kiểm tra finalizer xử lý cleanup an toàn; không xóa CRD hay PV dùng chung.

Khi fault-inject, đặt ranh giới để không phá API server, namespace hệ thống hoặc workload người khác; dừng bài khi không còn đủ thông tin an toàn.

### 12.4. Bảng kết quả cần nộp

| Kịch bản | Điều quan sát | Kỳ vọng |
| --- | --- | --- |
| Startup khi CR đã tồn tại | Cache sync và reconcile | Parent được xử lý không cần edit |
| Watch disconnect / expired RV | Informer reconnect, relist | State hội tụ, không phụ thuộc event history |
| Burst update cùng key | Event count, queue depth, reconcile count | Key được gộp; spec cuối đúng |
| Child drift | Deployment event → parent key | Drift được phát hiện, sửa đúng ownership |
| API 429/Conflict | Retries, delay, API QPS | Backoff có giới hạn, không storm |
| Delete/tombstone | Delete handler, cleanup, UID | Không panic, không xóa nhầm object mới |
| Controller failover | Leader lease, external effects | Không tạo trùng nghiệp vụ, status đúng |
| Shutdown | Workers dừng và queue xử lý có kiểm soát | Không rò goroutine, restart khôi phục từ API state |

## 13. Checklist production và các hiểu nhầm cần tránh

### 13.1. Checklist thiết kế

- **Scope/RBAC:** Namespace và resource được theo dõi rõ, quyền `list/watch/get`, status/finalizer/child resource tối thiểu.
- **Informer:** dùng shared factory/lister khi phù hợp; `WaitForCacheSync` trước worker, có cơ chế xử lý sync failure.
- **Watch errors:** không phụ thuộc stream vĩnh viễn; xử lý reconnect, relist, `410 Gone` và API backoff.
- **Handlers:** callback chỉ enqueue key; hỗ trợ tombstone; xử lý owner reference và UID chính xác.
- **Queue:** key dedupe, rate limiting, `Done`/`Forget`, concurrency bound, graceful shutdown, retry budget.
- **Reconcile:** level-based/idempotent, chỉ patch khi khác; đọc từ cache có hiểu eventual consistency; xử lý conflict và AlreadyExists/NotFound races.
- **Status:** update `observedGeneration`/conditions đúng, tránh vòng status write liên tục; tách spec/status subresource.
- **Finalizers:** cleanup idempotent, có phương án khôi phục khi controller hỏng; không gỡ finalizer khi chưa an toàn.
- **Multi-replica:** leader election và/hoặc fencing/idempotency cho external API; cancel work khi mất lease.
- **Observability:** queue depth, retry rate, work duration, cache sync, watch errors, API 429, reconcile result và leader health.
- **Test:** restart, reconnect, event burst, delete/recreate, stale cache, RBAC denied, conflict, API outage và failover.

### 13.2. Bảng các hiểu nhầm

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Watch sẽ đưa tất cả sự kiện từng xảy ra vĩnh viễn.” | Lịch sử watch có giới hạn; lỗi 410 Gone đòi khôi phục state bằng relist |
| “Có informer rồi không bao giờ cần xử lý stale data.” | Cache có eventual consistency, có thể chưa thấy write vừa thực hiện |
| “Resync đồng nghĩa gửi LIST toàn bộ API mỗi phút.” | Resync có thể replay callback từ local store, khác relist |
| “Một event tương đương một lần xử lý nghiệp vụ.” | Queue có thể gộp key, reconcile lấy state cuối và cần idempotent |
| “Handler nên patch Deployment ngay cho nhanh.” | Handler nên enqueue; worker xử lý retry/limit/concurrency |
| “Queue bảo đảm exactly-once và sống qua restart.” | Workqueue thường là in-memory; state phải khôi phục từ Kubernetes/external datastore |
| “Pod cùng namespace/name luôn cùng một object.” | Sau delete/recreate, UID khác; phải kiểm tra identity trước cleanup |
| “OnDelete luôn nhận typed object.” | Có thể nhận tombstone `DeletedFinalStateUnknown` |
| “Gọi UpdateStatus liên tục không sao.” | Có thể tạo feedback loop, tăng watch/API QPS |
| “Leader election thay thế idempotency.” | Lease failover vẫn có ranh giới split-brain; external effects cần bảo vệ riêng |
| “Cache đã sync nên Deployment chắc chắn Ready.” | Cache sync chỉ xác nhận initial observation, không phải health của workload |
| “Lỗi RBAC list/watch thì cứ cấp cluster-admin.” | Cấp đúng verbs/scope cần thiết và kiểm tra startup logs/conditions |

## 14. Câu hỏi tự kiểm tra

1. Vì sao một controller cần **List trước Watch** thay vì chỉ nhận event sau khi khởi động?
2. `ListMeta.ResourceVersion` và `metadata.resourceVersion` của từng item khác nhau thế nào? Có nên cộng số vào token resourceVersion không?
3. Khi Watch báo `410 Gone`, vì sao cách phục hồi đúng thường là relist và reconcile state hiện tại?
4. Phân biệt **relist**, **informer resync** và **requeue định kỳ**.
5. Vì sao cần `WaitForCacheSync` trước khi cho worker xử lý key?
6. Cùng một key có bốn event liên tiếp. Controller có bắt buộc xử lý bốn lần không? Điều gì bảo đảm kết quả cuối đúng?
7. `OnDelete` nhận `DeletedFinalStateUnknown`. Nếu handler cast trực tiếp thành typed object, rủi ro nào xuất hiện?
8. Khi worker gọi `Get` từ queue, những trường hợp nào đòi `Done`, `Forget` và `AddRateLimited`?
9. Vì sao không nên mutate object được trả về bởi informer lister?
10. Controller cập nhật `status` y nguyên mỗi lần chạy. Vì sao điều này tạo feedback loop?
11. Khi Deployment bị đổi ngoài controller, làm sao map event của Deployment về key WebApp chủ sở hữu?
12. Hai controller replica cùng ghi resource ngoài. Leader election giảm rủi ro nào, và vì sao vẫn cần idempotency/fencing?
13. Một child Deployment trùng tên nhưng có owner UID khác. Controller có nên chiếm quyền sửa không?
14. Trong production, những metric nào phân biệt “không nhận được event”, “queue nghẽn” và “reconcile bị API 429”?
15. Khi WebApp bị xóa nhưng external resource chưa dọn xong, finalizer có vai trò gì và làm sao bảo đảm không kẹt vĩnh viễn?

**Kết quả cần đạt:** người học hiểu pipeline **List/Watch → Reflector/SharedInformer → cache/indexer → event handler → rate-limiting workqueue → idempotent reconcile**, biết lý do cần `resourceVersion`, cache sync, tombstone, retry/backoff, status/finalizer, ownership và leader election. Một controller đáng tin cậy không cần nhớ chính xác mọi event đã xảy ra; nó phải **luôn có thể dựng lại trạng thái hiện tại và hội tụ an toàn về trạng thái mong muốn sau lỗi, restart hoặc Pod thay thế**.
