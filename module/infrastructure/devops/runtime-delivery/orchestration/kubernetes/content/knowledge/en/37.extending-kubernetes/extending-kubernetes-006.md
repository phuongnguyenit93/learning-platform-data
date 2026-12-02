# Thiết kế đối soát có thể chạy lặp và xử lý lỗi tạm thời

Kubernetes không điều khiển workload bằng một chuỗi lệnh chạy đúng một lần. Người dùng khai báo **trạng thái mong muốn** của Pod, Deployment, Service hoặc một Custom Resource; các controller liên tục quan sát **trạng thái thực tế** và thực hiện thay đổi cần thiết để hai trạng thái tiến gần nhau. Vì một sự kiện có thể bị gộp, đến muộn, hoặc một lượt xử lý có thể thất bại giữa chừng, logic **reconciliation** phải chạy lại an toàn và xử lý lỗi tạm thời một cách có giới hạn.

Bài thuộc chương **Mở rộng Kubernetes** của học phần **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trong phạm vi điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling, người học sẽ thiết kế một controller/operator đơn giản nhưng có tư duy vận hành production: đúng nguồn trạng thái mong muốn, không tạo tài nguyên lặp, không nhân đôi tác động bên ngoài, báo trạng thái trung thực và phục hồi sau lỗi API server hoặc hệ thống phụ thuộc.

Sau bài này, người học có thể:

- Giải thích vì sao reconcile là phép tính từ **desired state** và **observed state**, không phải handler thực thi một lần cho từng sự kiện.
- Viết logic tạo/cập nhật tài nguyên theo hướng **idempotent**, chỉ patch trường thuộc quyền quản lý và xử lý xung đột đồng thời.
- Phân loại lỗi tạm thời, lỗi cấu hình và lỗi không tìm thấy; áp dụng retry, exponential backoff, jitter và requeue có chủ đích.
- Sử dụng `status.conditions`, `observedGeneration`, finalizer, owner reference và RBAC để mô tả vòng đời Custom Resource.
- Kiểm thử chuỗi reconcile bị lặp, bị gián đoạn, mất API, cache trễ, thay đổi cấu hình, xóa đối tượng và restart controller.

## 1. Reconciliation khác xử lý sự kiện một lần như thế nào?

Giả sử có Custom Resource `WebApp` khai báo image, số replica và cổng phục vụ. Controller phải bảo đảm Deployment và Service liên quan tồn tại, có cấu hình tương ứng, đồng thời quan sát các Pod đã sẵn sàng chưa.

```text
            Người dùng / GitOps
                    |
                    v
        Custom Resource WebApp (spec)
                    |
             watch/informer
                    v
           Workqueue: namespace/name
                    |
                    v
          Reconcile(request key)
                    |
        GET desired + observed state
                    |
        +-----------+-----------+
        |                       |
  Chưa khớp desired        Đã khớp desired
        |                       |
   Create/Patch child         Không ghi gì
        |                       |
        +-----------+-----------+
                    |
       Cập nhật status nếu có thay đổi
                    |
            Kết thúc hoặc retry
```

**Sự kiện là tín hiệu cần kiểm tra lại, không phải bản ghi công việc bảo đảm thực thi đúng một lần.** Một khóa trong workqueue có thể được enqueue nhiều lần, các sự kiện trung gian có thể được gộp, controller có thể restart sau khi gọi API thành công nhưng trước khi cập nhật status. Reconcile nên luôn **đọc lại trạng thái hiện tại** rồi quyết định hành động.

| Cách suy nghĩ dễ lỗi | Cách thiết kế phù hợp |
| --- | --- |
| “Nhận `Add` thì tạo Deployment ngay” | “Khi reconcile, nếu CR tồn tại, bảo đảm Deployment có cấu hình mong muốn” |
| “Nhận `Update` thì tăng replica thêm 1” | “Đặt số replica theo `spec.replicas` và trạng thái scale hiện tại” |
| “Nhận `Delete` thì xóa theo tên bất kể chủ sở hữu” | “Kiểm tra UID/owner, finalizer và vòng đời tài nguyên trước khi cleanup” |
| “HTTP POST trả 201 thì việc đã hoàn tất” | “Xác minh tài nguyên ngoài còn tồn tại với idempotency key; ghi nhận status khi quan sát được kết quả” |
| “Có event nghĩa là trạng thái đã thay đổi” | “Đọc resource version/generation và so trạng thái hiện tại; không cần ghi nếu không khác” |

Hệ thống hướng tới **hội tụ** (*eventual convergence*): sau một số lượt reconcile và khi các phụ thuộc hoạt động, trạng thái thực tế tiến tới trạng thái mong muốn. Điều này không bảo đảm thời gian hội tụ cố định; năng lực node, quota, API availability, lỗi đối tượng và tốc độ retry có thể kéo dài quá trình.

## 2. Định nghĩa nguồn sự thật và quyền sở hữu

Ví dụ người dùng tạo một CR với `spec` mô tả điều cần có, còn `status` do controller cập nhật để phản ánh điều đang xảy ra:

```yaml
apiVersion: platform.example.io/v1alpha1
kind: WebApp
metadata:
  name: catalog
  namespace: shop
spec:
  image: registry.example.com/catalog:v3
  replicas: 3
  port: 8080
```

Đây là **API minh họa**, chỉ dùng được trên cluster khi đã cài CRD tương ứng và controller xử lý `WebApp`. Giả sử CRD có `status` subresource, schema/validation cho các trường và namespace scope phù hợp. Trách nhiệm được phân định như sau:

| Nơi lưu | Ai quyết định? | Ví dụ |
| --- | --- | --- |
| `WebApp.spec` | Người dùng/GitOps | `image`, `replicas`, `port` |
| `Deployment.spec` do controller quản lý | Controller tính từ `WebApp.spec` | Container image, Pod template, selector ổn định |
| `Service.spec` do controller quản lý | Controller tính từ `WebApp.spec` | Selector trỏ tới Pod, Service port và targetPort |
| `WebApp.status` | Controller quan sát và ghi | `observedGeneration`, `conditions`, `readyReplicas` |
| Trường do thành phần khác quản lý | Tôn trọng chủ sở hữu tương ứng | Trạng thái Deployment/Pod do Kubernetes controller; một số annotation được người dùng quản lý |

Không biến `status` thành nguồn cấu hình mong muốn. Nếu `WebApp.spec.replicas=3` nhưng Deployment hiện có 2 replica, controller có thể đưa `Deployment.spec.replicas` về 3. Nhưng nếu HPA cũng đang quản lý **cùng** trường replicas, hai vòng điều khiển có thể tranh nhau; phải thiết kế quyền sở hữu rõ ràng (ví dụ CR không ghi đè `Deployment.spec.replicas` khi HPA được kích hoạt hoặc chuyển cơ chế scale sang nguồn quản lý phù hợp).

### 2.1. Định danh đối tượng bằng namespace/name, xác nhận danh tính bằng UID

`Reconcile(req)` thường nhận khóa `namespace/name`. Đối tượng có thể đã bị xóa trước khi controller đọc, hoặc một đối tượng **mới cùng tên** được tạo lại với UID khác. Vì vậy:

- `NotFound` khi GET CR là kết quả bình thường của thao tác xóa: không được tái tạo CR chỉ vì nhận event cũ.
- Với child resource, kiểm tra `ownerReferences`/UID hoặc nhãn định danh trước khi sửa hoặc nhận quyền quản lý một đối tượng cùng tên. Đừng “adopt” đối tượng của người dùng không liên quan.
- `controllerutil.SetControllerReference` của controller-runtime giúp gắn owner reference cho child cùng namespace, với controller owner phù hợp. Garbage collector có thể dọn child khi owner biến mất, nhưng đây không phải cách dọn **hạ tầng bên ngoài Kubernetes**.
- Owner reference không phải cơ chế bảo mật; RBAC/admission và kiểm tra danh tính vẫn cần thiết.

### 2.2. Tránh phát sinh thay đổi vô nghĩa

Mỗi lượt reconcile chỉ nên ghi khi có khác biệt thực sự. Gọi `Update`/`Patch` liên tục dù object không đổi có thể làm tăng sự kiện, gây vòng lặp reconcile và tải lên API server. Khi so sánh, tính đến defaulting, normalization và trường do API server/controller khác tạo; tránh xóa những trường không do mình sở hữu.

Với Kubernetes object, dùng **Server-Side Apply** với field manager rõ ràng hoặc update/patch chọn lọc phù hợp với thư viện/controller. Nếu dùng `CreateOrUpdate`, logic `mutate` phải xác định trường nào thuộc quyền controller và tránh ghi đè các field độc lập của bên thứ ba. Khi đổi phiên bản API/schema, cần kiểm thử lại phần diff và defaulting để không liên tục chỉnh một trường đã được server chuẩn hóa.

## 3. Các bất biến của một reconciler có thể chạy lặp

Một reconcile đáng tin nên thỏa các bất biến dưới đây:

1. **Idempotency:** xử lý cùng `spec` và trạng thái thực tế nhiều lần không tạo thêm tài nguyên hoặc nhân đôi tác dụng bên ngoài.
2. **Eventual convergence:** khi phụ thuộc hết lỗi, lượt chạy lại đưa tài nguyên tiến gần desired state.
3. **An toàn sau gián đoạn:** controller có thể dừng ở bất kỳ bước nào; lần tiếp theo quan sát và tiếp tục, không phụ thuộc bộ nhớ của tiến trình trước đó.
4. **Tôn trọng quyền sở hữu:** chỉ thay field/tài nguyên được ủy quyền; phát hiện tên trùng hoặc tranh field manager.
5. **Trạng thái quan sát được:** báo `Ready` dựa trên bằng chứng thực tế, phân biệt cấu hình đang chờ với lỗi cần người dùng sửa.
6. **Giới hạn tài nguyên và tốc độ:** retry có backoff, xử lý đồng thời có kiểm soát, không tạo hot loop khi API server hoặc phụ thuộc bị quá tải.
7. **Cleanup có thể lặp:** thao tác xóa chạy lại an toàn; `404 Not Found` từ hệ thống bên ngoài có thể là kết quả cleanup đã hoàn tất.

Có thể mô tả phép chuyển trạng thái theo cách trừu tượng:

\[
R(D, O) \rightarrow (A, S)
\]

Trong đó `D` là desired state đọc từ `spec`, `O` là observed state, `A` là tập thay đổi **tối thiểu** được phép thực hiện và `S` là status phản ánh tiến độ. Nếu `O` đã khớp `D`, thì `A` nên rỗng và chạy thêm một lần không làm thay đổi kết quả.

## 4. Thiết kế một luồng reconcile chuẩn

Với `WebApp` minh họa, thứ tự hợp lý là đọc CR, xử lý delete, kiểm tra `spec`, bảo đảm child resources, quan sát mức sẵn sàng, cập nhật status nếu cần. Một lượt reconcile **không cần đợi đồng bộ** tới khi Pod ready; nó có thể kết thúc và được enqueue lại bởi sự kiện Deployment/Pod hoặc theo khoảng requeue.

```text
function Reconcile(namespace, name):
    app = GET WebApp(namespace, name)
    if app is NotFound:
        return success       # Đối tượng đã bị xóa
    if GET fails transiently:
        return error         # Workqueue sẽ retry

    if app.deletionTimestamp exists:
        return reconcileDeletion(app)

    if spec is invalid by business rules:
        setConditionIfChanged(app, Ready=False, reason=InvalidSpec)
        return success       # Chờ spec đổi; không hot-loop

    ensureFinalizerIfExternalCleanupRequired(app)
    ensureDeploymentWithExpectedOwnerAndFields(app)
    ensureServiceWithExpectedOwnerAndFields(app)

    observed = GET Deployment/Service state
    setConditionsIfChanged(app, observed)
    if observed not yet ready and no event can reliably wake us:
        return requeueAfter(shortBoundedInterval)
    return success
```

Đoạn trên là **pseudocode**, không phải mã chạy trực tiếp. Khi có lỗi tại một bước `ensure*`, không nuốt lỗi và báo `Ready=True`; ghi condition phù hợp nếu khả thi rồi trả lỗi để retry. Để bảo vệ tác động bên ngoài, **finalizer phải được lưu thành công trước khi tạo external resource**. Nếu chỉ quản lý Deployment/Service con với owner reference và không có side effect khác, finalizer có thể không cần thiết.

### 4.1. Khung controller-runtime bằng Go

Ví dụ khung điều khiển dưới đây giả định đã định nghĩa `WebApp` API, phương thức `ensureDeployment`, `ensureService`, `observeAndPatchStatus`, `reconcileDeletion` và các import tương ứng. API của thư viện và event sources cần đối chiếu với phiên bản controller-runtime thực tế của dự án.

```go
func (r *WebAppReconciler) Reconcile(
    ctx context.Context,
    req ctrl.Request,
) (ctrl.Result, error) {
    var app platformv1alpha1.WebApp
    if err := r.Get(ctx, req.NamespacedName, &app); err != nil {
        // Đối tượng bị xóa trước lúc xử lý là trường hợp bình thường.
        return ctrl.Result{}, client.IgnoreNotFound(err)
    }

    if !app.DeletionTimestamp.IsZero() {
        return r.reconcileDeletion(ctx, &app)
    }

    if message := validateBusinessRules(app.Spec); message != "" {
        // Hàm này chỉ ghi status nếu có khác biệt thực sự.
        if err := r.markInvalid(ctx, &app, message); err != nil {
            return ctrl.Result{}, err
        }
        return ctrl.Result{}, nil
    }

    // Nếu có external resource, lưu finalizer trước mọi side effect.
    if err := r.ensureFinalizer(ctx, &app); err != nil {
        return ctrl.Result{}, err
    }
    if err := r.ensureDeployment(ctx, &app); err != nil {
        return ctrl.Result{}, fmt.Errorf("ensure Deployment: %w", err)
    }
    if err := r.ensureService(ctx, &app); err != nil {
        return ctrl.Result{}, fmt.Errorf("ensure Service: %w", err)
    }
    return r.observeAndPatchStatus(ctx, &app)
}
```

Lưu ý đoạn khung giả định `ensureFinalizer` được thiết kế an toàn cả khi không cần finalizer; nếu nó đã ghi object làm tăng `resourceVersion`, các bước kế tiếp cần dùng trạng thái mới hoặc GET lại khi cần. Code production phải xử lý xung đột và trạng thái cache trễ, đồng thời khai báo watch cho CR lẫn child Deployment/Service. Tránh sửa trực tiếp trường `status` bằng `Update` thông thường khi CRD bật status subresource; dùng `Status().Patch/Update` phù hợp.

### 4.2. Đảm bảo một child resource tồn tại đúng cấu hình

Tư duy cho mỗi tài nguyên con:

```text
GET child theo namespace/name
    |
    +-- NotFound -> CREATE cấu hình mong muốn
    |                  |
    |                  +-- AlreadyExists do race -> GET lại/reconcile
    |                  +-- lỗi tạm thời -> trả error để retry
    |
    +-- Found -> kiểm tra owner UID
                    |
                    +-- Khác owner -> báo Conflict, không ghi đè
                    +-- Đúng owner -> so các field do mình quản lý
                                         |
                                         +-- Giống nhau -> no-op
                                         +-- Khác nhau -> PATCH/UPDATE có kiểm soát
```

Ví dụ `Deployment` dùng selector ổn định như `app.kubernetes.io/instance: catalog`, `app.kubernetes.io/managed-by: webapp-controller` và owner reference tới đúng UID của CR. `Service` trỏ vào cùng labels và `targetPort` phù hợp với container. Khi đổi image, chỉ Pod template đổi; Deployment controller phụ trách rolling update và xác nhận replica sẵn sàng. Đừng tạo Deployment mới có tên ngẫu nhiên mỗi lần reconcile; cần tên ổn định hoặc khóa định danh do thiết kế chọn.

**Không nên ghi đè toàn bộ object đọc được** bằng một object mới chỉ có vài field: hành động đó có thể xóa annotation, cấu hình đã được default hoặc trường của controller khác. Với trường bất biến, chẳng hạn `Deployment.spec.selector`, chọn thiết kế ổn định ngay từ đầu; thay selector cần quy trình migrate riêng, không retry `Update` mãi.

## 5. Phân loại lỗi để chọn hành động đúng

Không phải lỗi nào cũng nên retry ngay. Lỗi API server quá tải khác với `spec.image` không hợp lệ; lỗi mất mạng có thể hết sau vài giây, còn thiếu quyền RBAC có thể cần người vận hành sửa quyền.

| Trường hợp | Tín hiệu | Hướng xử lý |
| --- | --- | --- |
| CR không còn tồn tại khi GET | Kubernetes `NotFound` cho đối tượng gốc | Kết thúc thành công; đối tượng đã bị xóa |
| Child không tồn tại | `NotFound` khi tìm child | Tạo child idempotent theo desired state |
| Tạo child bị tranh tên | `AlreadyExists` | Đọc lại, kiểm tra owner; không tạo bản sao khác hay chiếm object lạ |
| `resourceVersion` cũ | HTTP `409 Conflict`/`apierrors.IsConflict` | GET object mới, tính lại thay đổi, thử lại có giới hạn |
| API server timeout, `503`, `429`, mất mạng | Request không được phục vụ hoặc kết quả chưa rõ | Trả lỗi để retry có backoff, xác minh lại trạng thái trước hành động tiếp theo |
| `spec` vi phạm business rule | Image trống, cấu hình không hỗ trợ | `Ready=False/InvalidSpec`, chờ người dùng sửa; không retry nóng |
| Lỗi schema/admission có thể sửa qua spec | Webhook từ chối vì trường đầu vào không hợp lệ | Báo lỗi rõ ràng trong status; chỉ retry khi có tác nhân có thể thay đổi tình trạng |
| RBAC `Forbidden` hoặc chính sách không cho truy cập | Quyền/service account thiếu | Báo `Ready=False/AccessDenied`, sự kiện/cảnh báo; tránh vòng lặp tải cao; retry định kỳ nếu muốn nhận thay đổi quyền |
| External API trả `404` khi cleanup | Tài nguyên đã xóa hoặc chưa từng tồn tại | Có thể coi cleanup thành công **sau khi xác minh đúng đối tượng mục tiêu** |
| External API trả `409`, `429`, `5xx` | Conflict, giới hạn tốc độ hoặc lỗi tạm thời | Đọc lại trạng thái, tuân thủ retry delay/cơ chế idempotency, tránh nhân đôi side effect |

**Chú ý kết quả không chắc chắn:** một thao tác `CREATE` có thể đã được API server/nhà cung cấp ngoài thực hiện nhưng phản hồi bị mất do timeout. Vì vậy khi retry phải **GET/list bằng danh tính xác định trước**, không mặc định lần trước thất bại hoàn toàn.

### 5.1. Lỗi tạm thời: trả error, không tự tạo busy loop

Với controller-runtime phổ biến, trả `error` từ `Reconcile` khiến request được requeue bằng rate limiter của workqueue, thường có backoff. Kết hợp `ctrl.Result{RequeueAfter: ...}` với `nil` error để chủ động kiểm tra lại trạng thái thay đổi chậm (ví dụ chờ external job hoặc API không có watch). Khi trả **cả error và Result**, controller-runtime thường ưu tiên xử lý error và bỏ qua Result; kiểm tra hành vi chính xác theo phiên bản thư viện.

```go
// Lỗi tạm thời: controller-runtime quản lý lần retry theo rate limiter.
return ctrl.Result{}, fmt.Errorf("read Service: %w", err)

// Chờ một hệ thống ngoài chưa có event callback/watch:
return ctrl.Result{RequeueAfter: 30 * time.Second}, nil

// Mọi thứ đã khớp và có watch phù hợp:
return ctrl.Result{}, nil
```

Không dùng vòng `for { retry() }` không giới hạn bên trong một Reconcile; nó chiếm worker, ngăn xử lý đối tượng khác và có thể nhân tải API server khi gặp sự cố chung. Các thao tác retry cục bộ ngắn, ví dụ xử lý update conflict, cũng phải có giới hạn và tuân thủ `ctx.Done()`.

### 5.2. Exponential backoff, jitter và giới hạn tốc độ

Khi phụ thuộc bị lỗi, retry tuyến tính đồng loạt có thể gây **thundering herd**. Backoff cho mỗi đối tượng giúp giảm áp lực; jitter phân tán thời điểm retry:

\[
t_{n}=\min(t_{\max},t_0\times 2^n)+\operatorname{jitter}
\]

Ví dụ lịch cơ sở 1s → 2s → 4s → 8s → 16s → giới hạn 30s, cộng ngẫu nhiên trong phạm vi được phép. Đây là minh họa, không phải cấu hình mặc định bắt buộc của controller-runtime. Nếu external API trả `Retry-After`, có thể dùng thông tin đó cho lịch requeue trong giới hạn chính sách; phân biệt thời gian retry cho từng đối tượng với rate limit chung cho cả controller. Với nhiều CR cùng trỏ một backend, còn cần giới hạn **global concurrency** và ngân sách request cho backend.

`RequeueAfter` ở mức cố định cho hàng nghìn CR có thể tạo đỉnh truy cập đúng cùng giây. Với polling định kỳ, thêm jitter ổn định/phù hợp và ưu tiên event-driven watch nếu hạ tầng cho phép. Không ghi `status` một cách vô ích mỗi lần poll vì chính status update cũng tạo event.

### 5.3. Lỗi vĩnh viễn đối với spec hiện tại

Nếu dữ liệu khai báo không hợp lệ, controller nên đánh dấu `Ready=False`, reason như `InvalidSpec`, message ngắn và dễ sửa, gắn `observedGeneration` hiện tại. Sau đó trả thành công để chờ **spec mới** hoặc trigger hợp lệ khác. Validation mang tính cấu trúc/cross-field nên đưa vào CRD schema/CEL hoặc admission webhook khi phù hợp; reconciliation vẫn cần xử lý dữ liệu cũ và các điều kiện nghiệp vụ phụ thuộc trạng thái cluster.

Không đưa thông tin nhạy cảm (mã truy cập, token, chuỗi kết nối) vào `condition.message` hoặc event. Với RBAC thiếu, webhook downtime và phụ thuộc ngoài, ranh giới “vĩnh viễn” có thể thay đổi khi admin sửa cấu hình, vì vậy cân nhắc polling thưa hoặc watch phụ thuộc, cùng alert vận hành.

## 6. Xử lý race condition, conflict và informer cache trễ

### 6.1. `resourceVersion` bảo vệ khỏi ghi đè đồng thời

Hai worker/controller có thể đọc cùng một object, nhưng một bên cập nhật trước. Khi `Update` với `resourceVersion` cũ, API server có thể trả conflict. Cách đúng là **GET phiên bản mới, tính lại patch rồi retry**, không sửa tay `resourceVersion` để ép ghi.

```go
err := retry.RetryOnConflict(retry.DefaultRetry, func() error {
    var latest platformv1alpha1.WebApp
    // Đọc trực tiếp API server để tránh lặp lại bản cache cũ sau Conflict.
    if err := r.APIReader.Get(ctx, key, &latest); err != nil {
        return err
    }
    before := latest.DeepCopy()
    // Tính condition/status dựa trên latest để tránh ghi đè thay đổi mới.
    setReadyCondition(&latest, desiredCondition)
    if equality.Semantic.DeepEqual(before.Status, latest.Status) {
        return nil
    }
    return r.Status().Patch(ctx, &latest, client.MergeFrom(before))
})
```

Đây là **mẫu minh họa**: reconciler cần được cấp `APIReader` để đọc trực tiếp API server, import các package tương ứng (`client`, `retry`, `equality`) và điều chỉnh xử lý xóa/tái tạo UID, generation thay đổi trong lúc reconcile. Hãy đảm bảo `desiredCondition` được suy ra từ **trạng thái còn phù hợp với latest generation**; nếu spec đã đổi thì cần tính lại hoặc requeue thay vì gắn `Ready=True` cũ cho thế hệ mới.

Với child resource, ngoài `resourceVersion`, Server-Side Apply còn có **field ownership**. Một HTTP `409 Conflict` do SSA field manager tranh cùng trường không tự hết chỉ nhờ đọc lại; cần quyết định ai được sở hữu trường hoặc điều chỉnh cấu hình, không cưỡng ép `force` một cách mặc định.

### 6.2. Informer cache không phải đọc nhất quán tức thì

Controller-runtime thường đọc qua cache/informer, còn ghi trực tiếp tới API server. Ngay sau khi `Create` Deployment thành công, lần `Get` kế tiếp qua cache có thể vẫn trả `NotFound` vì cache chưa bắt kịp. Nếu code coi đó là “create failed” và gửi thêm yêu cầu với tên mới, tài nguyên sẽ bị nhân đôi.

Cách xử lý:

- Tài nguyên con có tên ổn định: `Create` xong có thể kết thúc Reconcile và để event/wait trigger xác nhận trạng thái lần sau.
- Khi gặp `AlreadyExists`, đọc lại, chờ cache cập nhật và kiểm tra owner reference/UID; nếu cần read-after-write nghiêm ngặt, dùng APIReader/direct client đúng trường hợp và đánh giá chi phí.
- Hạn chế coi các trường vừa cập nhật là đã quan sát được bởi controller khác. Deployment có thể chưa tạo ReplicaSet/Pod trong cùng lượt xử lý.
- `generation` thay đổi khi cấu hình mong muốn thay đổi theo cơ chế API; `resourceVersion` phục vụ kiểm soát phiên bản ghi, không là số thứ tự thay thế cho điều kiện readiness.

**Eventual consistency** là một phần bình thường của kiến trúc, không phải nguyên nhân để ép mọi thành phần sync ngay trong một request.

## 7. Status và conditions: báo đúng tiến độ, không tự tạo vòng lặp

`spec` là yêu cầu của người dùng, còn `status` là quan sát của controller. Với `WebApp` minh họa, controller có thể báo:

```yaml
status:
  observedGeneration: 4
  readyReplicas: 2
  conditions:
    - type: Ready
      status: "False"
      reason: Progressing
      message: "Deployment có 2/3 replica sẵn sàng"
      observedGeneration: 4
      lastTransitionTime: "2026-11-28T10:00:00Z"
```

Ví dụ thể hiện trạng thái tại thời điểm quan sát, **không phải đoạn status người học nên tự apply trực tiếp**. Với `Deployment`, chỉ đánh `Ready=True` khi workload đạt tiêu chí đã thiết kế, chẳng hạn observed generation của Deployment đúng, replica đã cập nhật/ready/available đủ và Service phù hợp. Việc Pod có phase `Running` chưa chứng minh ứng dụng sẵn sàng phục vụ.

| Condition | Khi nào sử dụng | Tránh kết luận sai |
| --- | --- | --- |
| `Ready=True` | Đã quan sát đủ bằng chứng của trạng thái mong muốn hiện tại | Không đặt ngay sau khi `Create` Deployment thành công |
| `Ready=False`, `Progressing` | Đang chờ rollout hoặc child resource chuyển trạng thái | Không xem việc chờ bình thường là lỗi vĩnh viễn |
| `Ready=False`, `InvalidSpec` | Cấu hình người dùng cần sửa | Không retry nóng khi spec không đổi |
| `Ready=False`, `DependencyUnavailable` | API/DB/external resource cần thiết chưa hoạt động | Không che lỗi bằng cách luôn return success và không có requeue |
| `Ready=False`, `Conflict` | Tranh quyền sở hữu field/resource | Không tự chiếm tài nguyên có owner khác |

`metadata.generation` tăng khi spec thay đổi theo quy tắc API; `status.observedGeneration` và `conditions[].observedGeneration` phải cho biết controller đang nói về generation nào. Khi người dùng đổi image, `Ready=True` của generation trước là **stale**, chưa chứng minh image mới đã chạy. Đọc thêm status của child Deployment (`observedGeneration`, `updatedReplicas`, `availableReplicas`) và điều kiện thực tế trước khi kết luận.

Khi status không đổi, **không PATCH**. `lastTransitionTime` chỉ nên cập nhật khi condition đổi `status` theo quy ước condition, không đặt bằng `now()` mỗi vòng. Dùng helper quản lý condition như `meta.SetStatusCondition` (khi phù hợp) và so sánh trước khi ghi. Sự kiện Kubernetes `Event` cũng nên phát ở chuyển trạng thái quan trọng, không phát lại `Warning` giống nhau mỗi 10 giây gây nhiễu.

## 8. Finalizer: dọn tài nguyên bên ngoài theo cách lặp lại an toàn

Nếu controller tạo tài nguyên **ngoài Kubernetes** (ví dụ DNS record, database user, cloud resource), garbage collector của Kubernetes không tự xóa nó. **Finalizer** giữ đối tượng gốc tồn tại ở trạng thái đang xóa để controller làm cleanup trước khi cho API server xóa hẳn.

```yaml
metadata:
  finalizers:
    - platform.example.io/external-cleanup
```

Luồng đúng:

1. Khi CR chưa bị xóa, **thêm và lưu finalizer thành công trước khi tạo side effect ngoài Kubernetes**.
2. Khi thấy `metadata.deletionTimestamp`, không tạo thêm tài nguyên mới. Xác định chính xác external resource thuộc CR, dựa trên key/UID đã thiết kế.
3. Gọi delete hoặc kiểm tra trạng thái xóa. Nếu external API timeout, trả lỗi/requeue và **giữ finalizer**; lần sau kiểm tra lại trước khi xóa.
4. Nếu tài nguyên ngoài đã biến mất hoặc `404` đã được xác minh là đúng mục tiêu, coi cleanup thành công.
5. **Chỉ sau khi cleanup hoàn tất** mới gỡ finalizer. Kubernetes tiếp tục xóa CR khi không còn finalizer ngăn cản.

```text
CR xóa -> deletionTimestamp xuất hiện
                    |
                    v
             Finalizer còn?
                /       \
             Không       Có
              |          |
              v          v
        Kết thúc       Dọn external resource
                            |
                       +----+----+
                       |         |
                  Lỗi tạm    Đã xóa/không còn
                       |         |
                     retry       v
                             Gỡ finalizer
                                   |
                                   v
                              CR biến mất
```

Không cho phép finalizer đọng vô hạn mà không có quan sát/alert. Nếu nhà cung cấp ngoài gặp sự cố lâu, cần runbook xử lý ngoại lệ có đánh giá rủi ro; **xóa finalizer thủ công** khi cleanup chưa được xác nhận có thể tạo tài nguyên mồ côi và chi phí/rò rỉ quyền truy cập. Đừng dùng finalizer cho mọi child Deployment/Service nếu owner reference và garbage collector đã đủ quản lý vòng đời.

## 9. Side effect bên ngoài: chống tạo trùng khi timeout

Các hệ thống ngoài như cloud API, DNS provider hoặc database không cùng giao dịch nguyên tử với Kubernetes API. Giả sử controller gọi `POST /databases` tạo database rồi response timeout; lần reconcile sau không biết database đã được tạo. Nếu dùng ID ngẫu nhiên mới mỗi lần, sẽ có hai database.

Thiết kế an toàn có thể dùng:

- **Idempotency key ổn định** nếu provider hỗ trợ, ví dụ hash định danh cluster, namespace và **UID của CR**, cộng loại resource; không dùng request timestamp.
- **Deterministic resource name** hoặc external tags/labels với UID của owner, để GET/list nhận diện đối tượng đã tạo.
- **Read-before-create** và **verify-after-uncertain-result**: nếu GET không thấy thì tạo; nếu timeout thì tìm lại theo key trước khi retry. Lưu ý provider có eventual consistency riêng, nên `GET 404` ngay sau timeout không phải lúc nào cũng chứng minh CREATE chưa xảy ra.
- **Persist external reference** vào `status` khi đã xác minh; sau restart vẫn đối chiếu với provider. Không chỉ dựa vào status: việc tạo resource có thể hoàn tất trước lúc ghi status thất bại.
- **Finalizer + cleanup idempotent** để xóa đúng resource theo UID/external ID, không xóa nhầm resource được tạo lại cùng tên nhưng UID khác.
- **Compensation** có kiểm soát nếu nhiều side effect không có transaction chung; ghi rõ bước nào có thể đảo ngược và bước nào cần can thiệp thủ công.

Ví dụ state machine cho external database:

```text
New -> Ensure finalizer -> Provisioning
                          |
                          +-- provider resource exists by key -> Adopt verified ID
                          +-- provider resource absent -> Create with idempotency key
                          +-- timeout -> Retry lookup/backoff
                          |
                          v
                        Ready
                          |
                    deletionTimestamp
                          |
                          v
                     Deleting
                          |
                    Delete idempotently
                          |
                          v
                    Remove finalizer
```

Tên `Adopt` ở đây chỉ nghĩa là **nhận diện resource do chính CR/UID sở hữu**, không cho phép controller chiếm resource ngoài thuộc đối tượng khác. Với hệ thống yêu cầu tạo đúng một lần nhưng không có idempotency key hoặc khả năng tra cứu tin cậy, phải thừa nhận giới hạn: controller không thể tự bảo đảm *exactly once* chỉ bằng retry; cần thay đổi tích hợp/provider contract hoặc bổ sung bước phê duyệt thủ công.

## 10. Watch, queue và khả năng tự phục hồi của controller

Controller nên watch **CR gốc** và những child resource mà trạng thái của chúng quyết định readiness. Trong controller-runtime, thường dùng `For(&WebApp{})`, `Owns(&appsv1.Deployment{})`, `Owns(&corev1.Service{})` qua builder hoặc mapping tương đương. Nếu nguồn thay đổi không có Kubernetes watch, dùng callback/webhook đã xác thực hoặc `RequeueAfter` định kỳ để kiểm tra.

| Tác nhân gây thay đổi | Controller cần làm gì? |
| --- | --- |
| Người dùng sửa `WebApp.spec.image` | Enqueue CR, đảm bảo Deployment template theo image mới |
| Người dùng xóa child Deployment | Owner watch nhận delete, lần sau tạo lại child nếu CR còn tồn tại |
| Deployment rollout hoàn tất | Owner watch cập nhật, tính lại `WebApp.status.Ready` |
| API server trả lỗi tạm thời | Trả error để workqueue retry có backoff |
| Hệ thống ngoài thay đổi nhưng không có event | Poll theo khoảng có giới hạn, thêm jitter nếu cần |
| Controller restart hoặc leadership chuyển node | Re-list/reconcile từ trạng thái hiện tại; không phụ thuộc biến nhớ trong process |

Chỉ watch event `generation` của CR giúp giảm số lượt do status update, nhưng predicate quá mạnh có thể bỏ qua những thay đổi metadata/finalizer hoặc trigger từ child nếu dùng sai chỗ. Phải thiết kế watch/predicate theo **nguyên nhân cần reconcile**, kiểm thử khi delete và khi readiness child thay đổi. Một lần startup thường cần liệt kê lại các đối tượng hiện có; không kỳ vọng chỉ xử lý resource được tạo sau khi controller chạy.

Để tránh tự làm cluster quá tải, giới hạn số reconcile song song (`MaxConcurrentReconciles`), dùng client rate limiter, ghi metric độ dài workqueue và retry count, và cẩn thận khi nhiều replica controller cùng hoạt động. Leader election hỗ trợ tránh các replica cùng điều khiển theo cách không mong muốn; **dù có leader election vẫn phải viết reconcile idempotent**, vì failover, retry và các actor khác vẫn có thể tạo race.

## 11. Kiểm thử các tình huống gián đoạn và lỗi tạm thời

Controller chỉ được xem là vững khi đã kiểm thử **reconcile lặp và lỗi ở giữa các bước**, không chỉ trường hợp CREATE một CR rồi Deployment xuất hiện. Ma trận kiểm thử gợi ý:

| Kịch bản | Thao tác thử trong môi trường test | Kết quả mong đợi |
| --- | --- | --- |
| Reconcile lặp khi không có thay đổi | Gọi reconcile nhiều lần trên cùng CR/status | Không thay đổi resourceVersion liên tục, không tạo tài nguyên khác, không phát event vô ích |
| Child bị xóa | Xóa Deployment đã được controller quản lý trong test | Reconcile tạo lại đúng một Deployment với owner đúng UID |
| Timeout sau CREATE | Mock API trả timeout nhưng mô phỏng CREATE đã thành công | Lần retry tìm ra child/resource cũ, không tạo bản thứ hai |
| Conflict khi PATCH | Hai actor cập nhật một field trạng thái được phép tranh chấp | Retry đọc phiên bản mới, bảo toàn field không thuộc controller |
| Spec thay khi rollout chưa xong | Đổi image v2 sang v3 ngay khi v2 đang chờ Ready | Không báo Ready=True cho generation v3 dựa trên thông tin của v2 |
| API server trả `429`/`503` | Inject lỗi ngắn hạn ở client test | Controller trả error/requeue có backoff, hồi phục khi API bình thường |
| Spec không hợp lệ | Đặt port ngoài dải hỗ trợ bởi business rule | Condition InvalidSpec, không hot-loop và không gây tác động ngoài |
| Controller restart | Dừng controller sau khi tạo external resource trước khi ghi status | Sau restart lookup theo key/UID và tiếp tục, không nhân đôi resource |
| Xóa CR khi external API timeout | Tạo `deletionTimestamp` và mô phỏng delete lỗi | Finalizer còn, retry; gỡ finalizer khi cleanup xác minh thành công |
| Cache chậm sau Create | Mock cache vẫn trả NotFound trong một lượt | Không tạo resource tên ngẫu nhiên, chờ cache/event rồi hội tụ |
| CR bị xóa rồi tạo lại cùng tên | UID thay đổi | Không nhận/xóa nhầm external resource của UID khác |
| Hai CR khác namespace cùng tên | Tạo `shop/catalog` và `dev/catalog` | Tài nguyên con/các key bên ngoài được phân biệt đúng, không va chạm |

### 11.1. Mức kiểm thử nên dùng

- **Unit test** cho hàm `desiredDeployment`, `desiredService`, validate spec, diff và phân loại error: nhanh, ít phụ thuộc môi trường.
- **Integration test** với API server/etcd giả lập ở mức phù hợp (chẳng hạn `envtest` cho controller-runtime) để kiểm tra CRD schema, status subresource, owner references và optimistic concurrency. `envtest` thường **không chạy kube-scheduler, Deployment controller hoặc kubelet**, nên không tự tạo Pod hay rollout thực.
- **End-to-end** trên cluster test (`kind`, `k3d` hoặc môi trường tích hợp tương đương) để kiểm tra Deployment/Service thực sự reconcile, watch child, readiness, RBAC và trải nghiệm ứng dụng.
- **Failure injection có kiểm soát** cho external API timeout, throttling, API server unavailable, leader election/failover và sự kiện trễ, cùng kịch bản controller restart.

Không cần làm hỏng cluster production để chứng minh retry hoạt động. Test nên dùng namespace/cluster cách ly, tài nguyên demo, cleanup rõ ràng và limit timeout; khi có side effect như cấp cloud resource phải khóa phạm vi tài khoản thử nghiệm và giám sát chi phí.

### 11.2. Chỉ số và log cần quan sát

Để phân biệt hội tụ chậm với reconcile bị kẹt, theo dõi:

| Tín hiệu | Ý nghĩa vận hành |
| --- | --- |
| Số reconcile thành công/lỗi theo loại | Phát hiện lỗi hệ thống so với spec không hợp lệ |
| Thời gian reconcile và độ trễ từ `generation` đến `Ready` | Đo tốc độ hội tụ sau thay đổi |
| Workqueue depth, retries và oldest item age | Phát hiện backlog hoặc hot loop |
| `Ready=False`, reason, observedGeneration của CR | Người dùng biết hệ thống đang chờ gì và dữ liệu có mới không |
| API server 429/5xx, client rate limiter | Nhận diện quá tải hoặc kết nối bất ổn |
| External API latency, 429, 5xx, retry-after | Điều chỉnh backoff và giới hạn song song |
| Finalizer tồn đọng khi deletionTimestamp đã lâu | Cảnh báo cleanup bị kẹt hoặc phụ thuộc ngoài lỗi |

Log nên gắn `namespace/name`, UID, generation, reconcile ID tương quan, thao tác và reason. Dùng log có cấu trúc, không in token hoặc Secret. Đặt cảnh báo theo **SLO của hành vi điều phối** (thời gian từ spec đổi đến Ready, tỷ lệ CR lỗi, độ trễ cleanup) thay vì chỉ cảnh báo số lần Reconcile chạy.

## 12. Runbook chẩn đoán khi controller không hội tụ

Ví dụ các lệnh sau áp dụng cho CRD minh họa `webapps.platform.example.io` ở namespace `shop`; chỉ chạy khi cluster thực tế đã có CRD tương ứng và quyền truy cập thích hợp:

```bash
kubectl config current-context
kubectl -n shop get webapps.platform.example.io
kubectl -n shop get webapp catalog -o yaml
kubectl -n shop get deployment,service,pods -l app.kubernetes.io/instance=catalog
kubectl -n shop get events --sort-by=.lastTimestamp
```

Sau khi xác định **namespace/tên Deployment của controller thực tế**, xem trạng thái và logs:

```bash
kubectl -n <controller-namespace> get deploy,pods
kubectl -n <controller-namespace> logs deploy/<controller-deployment> --since=15m
kubectl -n <controller-namespace> describe deploy <controller-deployment>
```

`<...>` là placeholder phải thay, không chạy nguyên dạng. Không mặc định mọi controller được cài trong `kube-system` hoặc đặt tên `webapp-controller`.

Chuỗi suy luận khi không hội tụ:

1. **CR còn tồn tại và spec hợp lệ?** Kiểm tra `generation`, `deletionTimestamp`, finalizer, validation warnings, admission và trường bắt buộc.
2. **Controller nhận được resource?** Kiểm tra RBAC cho `get/list/watch`, selector namespace, cache/watch và tình trạng Deployment controller.
3. **Đã tạo/patch child chưa?** Đọc event, owner UID, Deployment/Service spec, lỗi `AlreadyExists`, admission, quota và scheduler.
4. **Child đã ready chưa?** Kiểm tra Deployment observedGeneration, ready/available replicas, Pod readiness, image pull, endpoint Service và phụ thuộc network/storage.
5. **Có lỗi tạm thời không?** Phân loại 409/429/503/timeout, xem retry count, backoff và trường hợp API đã thành công trước timeout.
6. **Status có phản ánh đúng generation?** So `observedGeneration` ở CR và child, kiểm tra logic PATCH/conditions, cảnh báo `Ready=True` stale.
7. **Đối tượng đang xóa bị kẹt?** Kiểm tra finalizer và external resource theo UID; không xóa finalizer thủ công khi chưa đánh giá hậu quả.

### Tình huống A: Deployment được tạo hai lần sau khi controller restart

Controller đặt tên Deployment theo timestamp, rồi crash sau CREATE nhưng trước khi ghi status. Lần sau đọc status rỗng và tạo Deployment tên khác. **Gốc lỗi:** thiết kế dựa vào việc “đã làm” trong status thay vì tra cứu state với định danh ổn định. Cách sửa: tên cố định/owner UID, GET trước CREATE, kiểm tra `AlreadyExists`, chỉ patch trường quản lý và retry an toàn; viết test mô phỏng crash sau API thành công.

### Tình huống B: Status luôn thay đổi dù Deployment không đổi

Controller gán `lastTransitionTime = time.Now()` và gọi `Status().Update()` mỗi 2 giây. Sự kiện status lại enqueue chính CR, khiến Reconcile chạy tiếp và tăng tải API server. **Gốc lỗi:** status write thiếu kiểm tra diff. Cách sửa: so điều kiện sau chuẩn hóa, chỉ cập nhật `lastTransitionTime` khi condition chuyển trạng thái và chỉ PATCH khi có khác biệt; cân nhắc predicate phù hợp, nhưng không dùng predicate che lỗi logic ghi vô ích.

### Tình huống C: API server trả `409 Conflict` liên tục

Hai controller cùng sửa `Deployment.spec.replicas`; một bên là HPA, bên kia là WebApp operator. Retry conflict không giải quyết tranh chấp quyền sở hữu trường. **Gốc lỗi:** hai nguồn mong muốn đối nghịch. Cách sửa: định rõ chế độ autoscaling và chủ quản trường replicas, điều chỉnh manifest/field manager; chỉ retry optimistic conflict sau khi quyền sở hữu đã rõ.

### Tình huống D: External API trả timeout, tài nguyên bị nhân đôi

Provider đã tạo database nhưng response mất, controller retry với tên ngẫu nhiên khác. **Gốc lỗi:** side effect ngoài cluster thiếu idempotency key và lookup. Cách sửa: key dựa trên CR UID, xác minh resource tồn tại trước khi retry, lưu external ID khi xác thực, giới hạn concurrency và giữ finalizer để cleanup.

## 13. Checklist thiết kế và câu hỏi tự luyện

| Câu hỏi trước khi phát hành controller | Điều cần đạt |
| --- | --- |
| Reconcile lặp trên cùng trạng thái có tạo thay đổi không? | No-op khi desired và observed đã khớp |
| Nếu request timeout sau khi tạo resource? | GET/verify bằng định danh ổn định trước retry |
| Có hai writer cùng field không? | Quyền sở hữu rõ ràng, xử lý conflict phù hợp |
| Controller có dùng cache? | Tôn trọng eventual consistency và tình huống read-after-write trễ |
| Xử lý `NotFound` cho CR và child khác nhau chưa? | CR gốc mất → success; child mất → ensure/create |
| Lỗi invalid spec có gây retry nóng không? | Condition rõ ràng và chờ spec thay đổi |
| API/server/provider bị throttling? | Backoff, jitter, retry giới hạn và concurrency budget |
| `Ready=True` có gắn generation đúng không? | Dựa trên bằng chứng child ready cho spec mới |
| CR đang xóa và external cleanup lỗi? | Finalizer giữ, retry có quan sát, không xóa nhầm |
| Restart/leader failover có làm sai trạng thái? | Không phụ thuộc process memory, reconcile chạy lặp an toàn |

### Câu hỏi thực hành

1. Vì sao hai sự kiện `Update` liên tiếp cho cùng một CR không bảo đảm controller sẽ thực thi Reconcile hai lần theo thứ tự đó? Khi Reconcile chỉ nhận namespace/name, nó nên đọc dữ liệu gì?
2. Một Service bị xóa ngoài ý muốn nhưng CR vẫn còn. Vì sao trả `NotFound` thành công ngay ở bước đọc child là sai, trong khi `NotFound` ở bước đọc CR gốc lại có thể là bình thường?
3. Controller vừa `Create` Deployment thành công nhưng `Get` qua informer cache trả `NotFound`. Bạn sẽ xử lý gì để tránh tạo trùng?
4. External provider trả timeout sau khi tạo database. Hãy thiết kế idempotency key và trình tự kiểm chứng trước khi tạo lại.
5. Sau khi người dùng đổi image từ `v1` sang `v2`, condition `Ready=True` vẫn có `observedGeneration` của `v1`. Khi nào có thể báo `Ready=True` cho phiên bản mới?
6. Pha xóa CR bị kẹt vì DNS provider trả `503`. Vì sao phải giữ finalizer và nên theo dõi metric/cảnh báo nào?
7. Một HPA và operator cùng chỉnh `Deployment.spec.replicas`. Tại sao tăng số lần retry conflict không phải cách sửa lâu dài?
8. Hãy lập tối thiểu sáu kịch bản kiểm thử để chứng minh controller không nhân đôi child hoặc side effect sau restart và khi API server trả `429`.

### Tài liệu tham chiếu

- [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/) — nguyên tắc control loop và desired state.
- [Kubernetes Operator Pattern](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/) — mở rộng Kubernetes với controller và Custom Resource.
- [Kubernetes Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/) — vòng đời xóa đối tượng và cleanup.
- [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime) — kiểu `Reconcile`, client, builder, cache và các khả năng triển khai controller.
- [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/) — API resource version, optimistic concurrency, watch và hành vi API server.

**Tiêu chí hoàn thành:** một controller có thể nhận cùng yêu cầu nhiều lần mà không tạo tài nguyên trùng, dừng rồi chạy lại mà vẫn hội tụ, xử lý 409/429/timeout đúng cách, báo `status` theo generation hiện tại, dọn side effect bằng finalizer an toàn và có bằng chứng qua kiểm thử/metric. Đó là nền tảng để mở rộng Kubernetes mà vẫn giữ workload vận hành theo **trạng thái mong muốn** dưới các điều kiện lỗi thực tế.
