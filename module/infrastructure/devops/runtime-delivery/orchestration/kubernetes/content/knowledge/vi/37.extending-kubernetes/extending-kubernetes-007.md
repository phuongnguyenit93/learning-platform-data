# Status, condition, finalizer và vòng đời tài nguyên ngoài cụm

## 1. Bài toán: Kubernetes quản lý thứ không chạy trong cluster

Kubernetes có thể điều phối Pod, Deployment, Service, networking và volume nhờ các controller liên tục so sánh **trạng thái mong muốn** với trạng thái quan sát được. Khi xây dựng **Custom Resource Definition (CRD) và controller/operator**, ta có thể mở rộng mô hình này sang tài nguyên ngoài cụm: bucket object storage, database được nhà cung cấp quản lý, tài khoản của dịch vụ SaaS, DNS record hoặc hàng đợi thông điệp.

Khó khăn là API của nhà cung cấp bên ngoài không nằm trong một giao dịch với API server Kubernetes. Một yêu cầu tạo bucket có thể thành công nhưng controller mất kết nối trước khi ghi kết quả về cluster. Một lệnh xóa có thể chỉ trả về “đã tiếp nhận” và cần thêm vài phút mới xóa xong. Có trường hợp người dùng xóa Custom Resource (CR) trong khi tài nguyên ngoài vẫn đang phục vụ dữ liệu thật.

Bốn cơ chế cần phối hợp:

1. **`spec`** ghi điều người dùng muốn: cấu hình bucket, vị trí đặt, chính sách giữ hay xóa khi CR bị xóa.
2. **`status`** ghi controller quan sát được gì: ID ngoài cụm, tình trạng sẵn sàng, lỗi, phiên bản `spec` đã xử lý.
3. **`conditions`** là các nhận định có cấu trúc về trạng thái hiện thời, ví dụ `Ready=True` hoặc `Ready=False` với lý do có thể đọc và tự động hóa.
4. **`finalizers`** cho controller cơ hội hoàn tất cleanup hoặc bàn giao tài nguyên bên ngoài trước khi đối tượng Kubernetes thực sự biến mất.

**Mục tiêu học:** phân biệt nguồn trạng thái mong muốn và trạng thái quan sát; đọc `conditions` đúng với `observedGeneration`; triển khai reconcile an toàn khi bị gọi lặp; xử lý xóa bất đồng bộ bằng finalizer; và chẩn đoán các vòng đời bị mắc kẹt mà vẫn bảo vệ dữ liệu cùng quyền truy cập.

**Ví dụ xuyên suốt:** một CR có `kind: ManagedBucket` trong namespace `team-a` mô tả bucket do nhà cung cấp cloud quản lý. Controller `managedbucket-controller` gọi API bên ngoài để tạo/đối chiếu/xóa bucket rồi cập nhật trạng thái CR. Đây là ví dụ học thuật; tên API group, resource và endpoint cloud đều minh họa, cần tích hợp SDK, IAM và cơ chế quản lý tài nguyên thật trước khi sử dụng.

## 2. Mô hình trạng thái mong muốn và vòng lặp reconcile

~~~mermaid
flowchart TD
    U["Người dùng / GitOps"] -->|"Tạo hoặc thay đổi spec"| API["Kubernetes API server"]
    API -->|"Watch / enqueue"| Q["Controller work queue"]
    Q --> R["Reconcile CR"]
    R -->|"Đọc spec / metadata / status"| API
    R -->|"Create / Read / Update / Delete"| E["API nhà cung cấp bên ngoài"]
    E -->|"Trả trạng thái hoặc lỗi"| R
    R -->|"Patch status / conditions"| API
    R -->|"Requeue sau / retry khi lỗi"| Q
~~~

Controller có thể chạy reconcile nhiều lần cho **cùng một object** vì event bị gom, request bị retry, cache đồng bộ lại, controller restart hoặc lỗi mạng. Vì vậy **reconcile phải hướng tới tính idempotent**: gọi lần thứ hai với cùng `spec` không được tạo thêm một bucket ngoài cụm ngoài ý muốn.

Các dữ liệu có vai trò khác nhau:

| Trường | Ai thường ghi? | Ý nghĩa | Không nên dùng cho |
| --- | --- | --- | --- |
| `metadata.name/namespace` | Người tạo CR | Danh tính object trong Kubernetes. | Danh tính duy nhất bất biến qua xóa rồi tạo lại cùng tên. |
| `metadata.uid` | API server | Danh tính duy nhất của **lần tồn tại** cụ thể của object. | Hiển thị như tên dễ nhớ hay tái sử dụng sau khi tạo lại. |
| `metadata.generation` | API server | Thế hệ cấu hình mong muốn; thường tăng khi `spec` đổi. | Đếm số lần controller đã reconcile. |
| `spec` | Người dùng hoặc GitOps | Cấu hình mong muốn. | Lưu ID phát sinh, lỗi tạm thời hay kết quả quan sát runtime. |
| `status` | Controller | Kết quả đối chiếu với hệ bên ngoài, thời điểm và điều kiện hiện tại. | Thể hiện ý định mới cần được người dùng quyết định. |
| `status.observedGeneration` | Controller | Generation của `spec` mà controller đã quan sát/xử lý đến bước được mô tả. | Xác nhận tài nguyên đã sẵn sàng nếu `Ready` vẫn `False`. |
| `metadata.finalizers` | Controller | Tên các bước dọn dẹp phải hoàn thành trước khi xóa object. | “Khóa” không cho phép người dùng yêu cầu xóa. |
| `metadata.deletionTimestamp` | API server | Object đã nhận yêu cầu xóa, đang chờ hoàn tất các điều kiện xóa. | Thời điểm chính xác tài nguyên ngoài cụm đã biến mất. |

**Sự khác nhau cốt lõi:** `spec` là **đầu vào** của hệ điều khiển; `status` là **kết quả quan sát**. Đừng để controller sửa `spec` chỉ để đánh dấu “đã provision”, và đừng coi việc CR tồn tại là bằng chứng dịch vụ ngoài cụm đã hoạt động.

## 3. Status subresource: ghi trạng thái mà không phá cấu hình

Với CRD, nên khai báo `subresources.status: {}` để API cung cấp endpoint `/status`. Khi subresource này được bật, cập nhật đối tượng thông qua endpoint tài nguyên chính sẽ không dùng để thay đổi `status`; controller phải ghi trạng thái qua API **status subresource** tương ứng. Nhờ đó người dùng/GitOps có thể quản lý `spec` mà không giẫm lên những cập nhật quan sát do controller thực hiện.

Một CRD tối giản cho `ManagedBucket`:

~~~yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: managedbuckets.storage.example.com
spec:
  group: storage.example.com
  scope: Namespaced
  names:
    plural: managedbuckets
    singular: managedbucket
    kind: ManagedBucket
    shortNames:
      - mbkt
  versions:
    - name: v1alpha1
      served: true
      storage: true
      subresources:
        status: {}
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              required: ["region", "deletionPolicy"]
              properties:
                region:
                  type: string
                  minLength: 1
                deletionPolicy:
                  type: string
                  enum: ["Retain", "Delete"]
            status:
              type: object
              properties:
                externalID:
                  type: string
                observedGeneration:
                  type: integer
                  format: int64
                conditions:
                  type: array
                  x-kubernetes-list-type: map
                  x-kubernetes-list-map-keys: ["type"]
                  items:
                    type: object
                    required:
                      - type
                      - status
                      - reason
                      - message
                      - lastTransitionTime
                    properties:
                      type:
                        type: string
                      status:
                        type: string
                        enum: ["True", "False", "Unknown"]
                      reason:
                        type: string
                      message:
                        type: string
                      lastTransitionTime:
                        type: string
                        format: date-time
                      observedGeneration:
                        type: integer
                        format: int64
~~~

Lưu ý khi thiết kế schema:

- `status` nằm trong **schema** của custom resource, nhưng controller mới là thành phần nên cập nhật `/status`. API chỉ tự động bảo đảm tách endpoint, không tự quyết định khi nào `Ready=True`.
- `x-kubernetes-list-type: map` cùng khóa `type` giúp danh sách condition có ngữ nghĩa phần tử theo loại, giảm va chạm khi patch bằng công cụ hỗ trợ. Controller vẫn cần xử lý xung đột cập nhật đúng cách.
- `externalID` là **tham chiếu không bí mật**, không phải access token hoặc private key. Không đưa credential API ngoài cụm vào status.
- `deletionPolicy` được khai báo **bắt buộc** trong ví dụ nhằm tránh chọn ngầm một cách xóa có thể hủy dữ liệu.
- Đặt quyền ghi `status` cho controller service account; người dùng thường chỉ cần quyền đọc CR và status, trong khi quyền thay đổi `spec` được cấp theo vai trò.

Ví dụ CR người dùng tạo:

~~~yaml
apiVersion: storage.example.com/v1alpha1
kind: ManagedBucket
metadata:
  name: reports-archive
  namespace: team-a
spec:
  region: ap-southeast-1
  deletionPolicy: Retain
~~~

Bản CR trên chỉ mô tả mong muốn. Controller sẽ quản lý finalizer, external ID và các condition trong quá trình xử lý.

### 3.1. Phân quyền riêng cho status

Ví dụ phân quyền namespace cho controller, giả sử CRD và ServiceAccount đã tồn tại:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: managedbucket-controller
  namespace: team-a
rules:
  - apiGroups: ["storage.example.com"]
    resources: ["managedbuckets"]
    verbs: ["get", "list", "watch", "patch"]
  - apiGroups: ["storage.example.com"]
    resources: ["managedbuckets/status"]
    verbs: ["get", "patch", "update"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: managedbucket-controller
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: managedbucket-controller
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: managedbucket-controller
~~~

Quyền `patch` trên tài nguyên chính cho phép controller thêm/gỡ `metadata.finalizers`; quyền trên `managedbuckets/status` chỉ dùng cho đường cập nhật trạng thái. **Role này không tự cấp quyền gọi cloud API**: IAM/workload identity ngoài cụm là lớp quyền riêng, phải giới hạn theo bucket/region/thao tác thực tế. Với controller theo dõi nhiều namespace, chọn Role/RoleBinding hoặc ClusterRole/ClusterRoleBinding phù hợp, tránh mở quyền không cần thiết.

## 4. Conditions: đọc tình trạng như một hợp đồng API

`status.conditions` là cách phổ biến để mô tả những khía cạnh độc lập của vòng đời. Mỗi phần tử thường mang các trường:

| Trường | Cách hiểu | Quy tắc vận hành |
| --- | --- | --- |
| `type` | Tên nhận định, ví dụ `Ready`, `Reconciling`, `Stalled`. | Định nghĩa ngữ nghĩa cụ thể trong tài liệu controller; không giả định mọi operator dùng giống nhau. |
| `status` | Một trong `True`, `False`, `Unknown`. | `Unknown` là không xác định, không đồng nghĩa thất bại vĩnh viễn. |
| `reason` | Mã lý do máy đọc được, ví dụ `Provisioning`, `ProviderUnavailable`, `Available`. | Giữ ổn định, theo quy ước đặt tên nhất quán để automation lọc. |
| `message` | Giải thích cho người vận hành. | Nêu hướng xử lý; không ghi token, mật khẩu hoặc dữ liệu nhạy cảm. |
| `lastTransitionTime` | Thời điểm `status` của **condition đó** đổi trạng thái. | Thông thường giữ nguyên nếu chỉ `reason/message` thay đổi mà `status` không đổi. |
| `observedGeneration` | Generation mà nhận định condition này tương ứng. | Dùng để phân biệt kết quả mới với điều kiện còn sót từ cấu hình trước. |

Một hệ thống có thể giữ nhiều condition cùng lúc, ví dụ `Ready=False` và `Reconciling=True`. Tên/ý nghĩa `Ready`, `Reconciling`, `Stalled` **không có cùng ràng buộc cho mọi CRD**; controller cần công bố hợp đồng trạng thái rõ ràng. Không dùng `conditions[0]` như “trạng thái tổng” vì thứ tự mảng không mang ngữ nghĩa ưu tiên.

Ví dụ status sau khi tạo bucket thành công:

~~~yaml
status:
  externalID: "provider-bucket-id-74c2"
  observedGeneration: 2
  conditions:
    - type: Ready
      status: "True"
      reason: Available
      message: "Bucket exists and matches desired configuration"
      observedGeneration: 2
      lastTransitionTime: "2026-11-29T02:00:00Z"
~~~

Với một yêu cầu đổi vùng đang chờ xử lý, nếu `metadata.generation=3` mà condition `Ready=True` vẫn `observedGeneration=2`, điều đó chỉ chứng minh generation **cũ** đã sẵn sàng. Công cụ tự động không nên đọc riêng `Ready=True` rồi kết luận thay đổi mới đã thành công.

### 4.1. Khi nào cập nhật observedGeneration?

Một hợp đồng hợp lý cho controller:

1. Khi nhận `spec` thế hệ mới, xác định controller **đã tiếp nhận** generation đó và bắt đầu điều phối.
2. Nếu thao tác ngoài cụm chưa xong, đặt `Ready=False`, `reason=Provisioning` hoặc `Reconciling`, với `observedGeneration` tương ứng nếu controller thực sự đang xử lý generation này.
3. Khi tài nguyên ngoài cụm đã đạt trạng thái yêu cầu, cập nhật `Ready=True`, `reason=Available` và `observedGeneration` bằng `metadata.generation` đã được reconcile.
4. Khi gặp lỗi tạm thời, đặt `Ready=False` hoặc `Unknown` với lý do phù hợp và kế hoạch retry; không đánh dấu thành công khi chưa xác minh thực tế.

Điều kiện **sẵn sàng của generation mới** thường cần cả hai mệnh đề: condition `Ready=True` **và** `Ready.observedGeneration == metadata.generation` (hoặc `status.observedGeneration` theo hợp đồng controller). `observedGeneration` chỉ cho biết version controller đã quan sát, không thay thế điều kiện khả dụng.

Với object vừa tạo, có thể chưa có `status`, `conditions` hoặc `observedGeneration`. Đó là trạng thái **chưa được reconcile**, không tự động là lỗi của API server. Sau một thời gian vượt SLO, cần xem log, work queue và event của controller.

### 4.2. Vì sao không dùng một field phase duy nhất?

Một field như `status.phase: Running` có thể tiện hiển thị nhưng khó biểu diễn nhiều sự thật đồng thời: tài nguyên ngoài đang có, credential hết hạn, đồng bộ cấu hình đang diễn ra và giới hạn quota mới bị chạm. Conditions cho phép phân biệt **khả dụng**, **đang reconcile** và **lỗi cần can thiệp**, miễn là controller định nghĩa ý nghĩa, thứ tự ưu tiên và trường hợp thiếu condition rõ ràng.

Không suy diễn mọi condition bị thiếu là `False`; khi thiếu dữ liệu, client nên biểu diễn `Unknown`/chưa có thông tin theo contract của CRD.

## 5. Finalizer: giao ước dọn dẹp trước khi xóa object

Finalizer là chuỗi định danh trong `metadata.finalizers`, ví dụ:

~~~yaml
metadata:
  finalizers:
    - storage.example.com/external-resource-cleanup
~~~

Đây **không phải hook được API server tự chạy**. API server chỉ thực thi quy tắc: khi object có finalizer nhận yêu cầu `DELETE`, nó đặt `metadata.deletionTimestamp` và giữ object tồn tại cho đến khi danh sách finalizers rỗng. Controller sở hữu finalizer phải tự thực thi công việc bên ngoài rồi gỡ chuỗi đó. Khi deletion đã bắt đầu, không thể “hủy” yêu cầu xóa bằng cách xóa `deletionTimestamp`; cũng không nên cố thêm finalizer mới sau thời điểm này.

~~~mermaid
stateDiagram-v2
    [*] --> Active: CR được tạo
    Active --> Protected: Controller thêm finalizer
    Protected --> Reconciling: Đồng bộ hệ bên ngoài
    Reconciling --> Protected: Thành công / thử lại
    Protected --> Terminating: Người dùng DELETE CR
    Terminating --> Waiting: Xóa hoặc bàn giao tài nguyên ngoài
    Waiting --> Waiting: API lỗi / thao tác chưa hoàn tất
    Waiting --> Done: Đã xác minh theo deletionPolicy
    Done --> [*]: Gỡ finalizer, API xóa CR
~~~

Khác với `ownerReferences` và garbage collection của Kubernetes, **tài nguyên của cloud/SaaS ở ngoài cluster không tự bị Kubernetes garbage collector xóa**. Controller có trách nhiệm quản lý lifecycle của chúng, hoặc phải lưu rõ rằng chúng được giữ lại.

### 5.1. Thứ tự quan trọng: đăng ký finalizer trước khi tạo bên ngoài

Quy trình an toàn khi tạo mới:

1. Controller đọc CR và xác nhận **chưa có `deletionTimestamp`**.
2. Nếu thiếu finalizer do mình quản lý, **patch metadata để thêm finalizer rồi đợi API server xác nhận lưu thành công**.
3. Sau khi finalizer hiện diện, mới gọi API tạo hoặc nhận diện tài nguyên ngoài cụm.
4. Ghi `status.externalID` và conditions sau khi đã quan sát kết quả.

Nếu tạo bucket **trước** rồi mới thêm finalizer, người dùng có thể xóa CR trong khoảng giữa. CR sẽ biến mất mà controller không còn đối tượng để điều phối cleanup, dẫn tới **orphan resource** và chi phí phát sinh.

Tuy vậy, có finalizer trước vẫn **không bảo đảm thao tác cloud “exactly once”**: controller có thể chết sau khi API tạo bucket thành công nhưng trước khi ghi `externalID`. Vì thế bước tạo còn phải có cơ chế **idempotency và tìm lại tài nguyên bằng danh tính ổn định**.

### 5.2. Hai chính sách xóa có ý nghĩa khác nhau

Ví dụ CR quy định `spec.deletionPolicy`:

| Chính sách | Khi người dùng xóa CR | Điều kiện gỡ finalizer |
| --- | --- | --- |
| **Delete** | Controller gửi yêu cầu xóa tài nguyên ngoài cụm. | Xác minh tài nguyên đã không còn hoặc API báo “không tồn tại” theo ngữ nghĩa nhà cung cấp; lỗi tạm phải retry. |
| **Retain** | Controller chủ động **giữ tài nguyên ngoài cụm**, có thể ghi nhận thông tin bàn giao. | Xác nhận quy trình bàn giao/ghi nhận đã hoàn tất; không gọi xóa tài nguyên ngoài. |

Không coi `Retain` là “quên dọn rác”: phải có hồ sơ chủ sở hữu, external ID, nhãn, chi phí, kiểm soát truy cập và phương án quản lý tiếp. Ngược lại, `Delete` có thể hủy dữ liệu vĩnh viễn; chỉ cung cấp hoặc cho sử dụng chính sách này sau khi làm rõ tác động với resource thực tế. Ví dụ dùng `Retain` mặc định ở tầng quy trình để giảm rủi ro vô tình mất dữ liệu, và **bắt buộc khai báo policy** trong schema để người dùng quyết định rõ ràng.

## 6. Reconcile an toàn khi API bên ngoài chậm, lỗi hoặc trả kết quả bất đồng bộ

Khi tạo tài nguyên ngoài cụm, có thể có các kết quả:

- **Thành công tức thời:** API trả external ID và tài nguyên có thể sử dụng.
- **Accepted/In progress:** API nhận thao tác nhưng provisioning mất thời gian; controller phải kiểm tra lại sau một khoảng.
- **Timeout/connection reset:** không biết request đã tạo được tài nguyên hay chưa; gửi lặp không kiểm soát có thể gây duplicate.
- **429/quota hoặc 5xx:** lỗi có thể thử lại, nhưng phải phân biệt rate-limit, quota dài hạn và lỗi cấu hình không thể sửa bằng retry.
- **403/validation error:** quyền hoặc `spec` sai; không nên retry dồn dập vô hạn mà không phản hồi lỗi rõ trong status.
- **External drift:** người khác chỉnh hoặc xóa tài nguyên ngoài thông qua console; controller cần chính sách rõ: tái lập theo spec, báo lỗi, hoặc chuyển quyền quản lý.

### 6.1. Dùng Kubernetes UID để tránh nhầm vòng đời

`metadata.name` có thể được dùng lại sau khi xóa CR rồi tạo CR mới cùng tên, nhưng `metadata.uid` khác. Nếu provider hỗ trợ, truyền một **idempotency token dựa trên UID** và gắn nhãn/tag gồm `namespace`, `name`, `uid` vào tài nguyên ngoài.

Ví dụ hai lần tồn tại của `team-a/reports-archive`:

| Lần tồn tại | Kubernetes UID | Quy tắc xử lý |
| --- | --- | --- |
| CR cũ | `uid-old-111` | Chỉ được cleanup bucket xác minh thuộc UID cũ. |
| CR mới cùng tên | `uid-new-222` | Controller phải tránh nhận bucket cũ là của object mới trừ khi có quy trình import rõ ràng. |

Trước khi **xóa** tài nguyên ngoài, controller phải đối chiếu external ID **và danh tính quản lý/ownership** nếu API hỗ trợ. Điều này tránh trường hợp finalizer cũ chạy chậm và vô tình xóa tài nguyên mà người khác đã chuyển giao hoặc gán lại.

### 6.2. Pseudocode vòng lặp reconcile

Đoạn dưới mô tả thuật toán, **không phải mã Go hoàn chỉnh có thể chạy ngay**. Các hàm `patchMetadata`, `patchStatus`, `provider.*` phải tự xử lý retry, concurrency, IAM và lỗi thực tế.

~~~text
reconcile(namespace, name):
    cr = kubernetes.getManagedBucket(namespace, name)
    if cr.notFound:
        return success  # Object đã bị xóa hoàn toàn.

    ownedFinalizer = "storage.example.com/external-resource-cleanup"

    if cr.metadata.deletionTimestamp != null:
        if ownedFinalizer not in cr.metadata.finalizers:
            return success

        # Chỉ thao tác lên tài nguyên đã xác minh do UID này sở hữu.
        external = provider.findByUID(cr.metadata.uid, cr.status.externalID)

        if cr.spec.deletionPolicy == "Delete":
            if external.exists:
                result = provider.deleteIdempotently(external.id)
                if result.inProgress:
                    patchStatus(cr, Ready=False, reason="Deleting")
                    return requeueAfter(shortInterval)
                if result.error:
                    patchStatus(cr, Ready=False, reason="DeletionBlocked")
                    return retryWithBackoff(result.error)
            # Not found cũng là thành công của phép xóa.
        else:
            recordRetainedResourceOwnership(cr, external)

        patchMetadata(removeOwnedFinalizer)
        return success

    if ownedFinalizer not in cr.metadata.finalizers:
        patchMetadata(addOwnedFinalizer)
        return requeueImmediately

    desiredGeneration = cr.metadata.generation
    external = provider.findByUID(cr.metadata.uid, cr.status.externalID)

    if external.notFound:
        result = provider.createWithIdempotencyToken(
            token=cr.metadata.uid,
            region=cr.spec.region,
            ownerUID=cr.metadata.uid
        )
        if result.error:
            patchStatus(cr, Ready=False, reason="ProvisionFailed",
                        observedGeneration=desiredGeneration)
            return retryWithBackoff(result.error)
        external = result.resource

    if not external.matchesDesiredState(cr.spec):
        result = provider.updateIdempotently(external.id, cr.spec)
        if result.error:
            patchStatus(cr, Ready=False, reason="UpdateFailed",
                        observedGeneration=desiredGeneration)
            return retryWithBackoff(result.error)

    if external.isStillProvisioning:
        patchStatus(cr, externalID=external.id,
                    Ready=False, reason="Provisioning",
                    observedGeneration=desiredGeneration)
        return requeueAfter(shortInterval)

    patchStatus(cr, externalID=external.id,
                Ready=True, reason="Available",
                observedGeneration=desiredGeneration)
    return success
~~~

**Các điểm phải làm cẩn thận khi triển khai thật:**

- `patchStatus` cần dùng đúng **`/status` subresource** và cơ chế optimistic concurrency hoặc merge patch an toàn, xử lý lỗi `409 Conflict`. Đừng `Update` nguyên object cũ rồi ghi đè `spec` mới của người dùng.
- Trước các thao tác có thể gây hậu quả lớn như **xóa**, cần làm mới dữ liệu hoặc kiểm tra UID/generation/deletionPolicy; reconcile có thể đang dùng bản cache cũ trong khi `spec` đã đổi.
- Nếu một request đến provider bị timeout, hãy **tìm lại theo idempotency key/owner UID** trước khi gửi `create` mới. Nếu provider không có idempotency API hoặc khả năng truy vấn ổn định, cần thiết kế tên tài nguyên duy nhất/tags và quy trình phát hiện orphan.
- `status` là quan sát **cuối cùng đã ghi**, không phải giao dịch xuyên hệ thống. Sau khi `Ready=True`, nhà cung cấp vẫn có thể hỏng hoặc tài nguyên bị sửa; controller phải định kỳ đối chiếu hoặc nhận event theo mức SLO.
- Không retry dồn dập liên tục: dùng rate limiting, exponential backoff và jitter phù hợp. Ghi `reason`/event/metrics để trực ca biết đang lỗi gì.
- Đảm bảo controller hoạt động đúng khi restart, khi nhiều replica tranh cùng một CR và khi lease leader election thay đổi. “Một leader” cũng không thay thế idempotency phía provider.

## 7. Status, conditions và finalizer trong một kịch bản đầy đủ

Giả sử `ManagedBucket` ban đầu có `generation=1` và `deletionPolicy: Retain`.

| Thời điểm | Metadata/spec | Status/condition dự kiến | Hành động controller |
| --- | --- | --- | --- |
| T0 — Tạo CR | Chưa có finalizer; generation 1. | Chưa có status. | Đọc CR và thêm finalizer trước mọi side effect ngoài cụm. |
| T1 — Provisioning | Finalizer đã lưu. | `Ready=False`, `reason=Provisioning`, `observedGeneration=1`. | Tạo bucket bằng khóa idempotent, chờ provider hoàn tất. |
| T2 — Sẵn sàng | Spec vẫn là generation 1. | `externalID` được ghi, `Ready=True`, `observedGeneration=1`. | Đối chiếu cấu hình, tiếp tục quan sát định kỳ. |
| T3 — Người dùng thay spec | Generation tăng 2. | Condition cũ có thể còn `Ready=True` cho generation 1. | Reconcile generation mới, đặt status cho bước đang tiến hành. |
| T4 — Đồng bộ xong | Generation 2. | `Ready=True`, `observedGeneration=2`. | Báo thay đổi đã được hiện thực hóa ngoài cụm. |
| T5 — Người dùng DELETE | Có `deletionTimestamp`; finalizer còn. | Có thể hiện `Ready=False` / `Deleting` theo contract. | Với `Retain`, ghi nhận bàn giao và gỡ finalizer. |
| T6 — Hoàn tất | CR biến mất khỏi API. | Không còn CR để đọc status. | Bucket vẫn tồn tại ngoài cụm theo chính sách Retain. |

Nếu policy là `Delete`, bước T5 phải **chờ provider xác minh xóa xong** mới gỡ finalizer. Trạng thái `Terminating` kéo dài không tự là bug của Kubernetes; nó có thể là cleanup đang làm thật, API provider không phản hồi hoặc controller đã chết.

### 7.1. Mối quan hệ giữa deletionTimestamp và ownerReferences

Kubernetes garbage collector có thể xóa **những đối tượng Kubernetes** theo `ownerReferences` và propagation policy. Finalizer phục vụ công việc dọn dẹp cần controller thực hiện trước khi xóa object. **OwnerReference không trỏ được tới bucket cloud ở ngoài API Kubernetes** và không thay thế lời gọi delete của provider.

Với các CR phụ thuộc nhau, thiết kế ownerReferences, propagation và finalizer cần tránh deadlock: CR cha chờ CR con được xóa nhưng CR con lại cần controller/Secret vừa bị xóa để cleanup. Phải bảo đảm các dependency cần cho việc xóa còn hoạt động đến cuối vòng đời.

## 8. Khi nào finalizer bị kẹt và nên điều tra ra sao?

Lệnh `kubectl delete` có thể chờ hoặc trả về trước nhưng CR vẫn ở trạng thái `Terminating`. Một số nguyên nhân:

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `deletionTimestamp` đã có, finalizer không đổi | Controller ngừng chạy, không còn watch được CR, mất leader election hoặc thiếu RBAC patch. | Pod/log controller, leader lease, Role/ClusterRole, metrics work queue. |
| Log báo `403 Forbidden` từ cloud | Credential hết hạn/thiếu IAM `Delete`. | Workload identity, chính sách IAM, token refresh, scope resource. |
| Provider báo xóa đang xử lý | Delete bất đồng bộ, bucket chưa rỗng hoặc phải qua retention/lock. | Trạng thái operation, retention rule, dữ liệu còn lại; tránh xóa cưỡng bức. |
| Controller không tìm thấy external ID | Status chưa lưu trước khi crash, hoặc tài nguyên bị sửa/xóa ngoài ý muốn. | Tra cứu bằng UID/tag/idempotency key và audit provider. |
| `409 Conflict` khi patch finalizer | Nhiều reconciler hoặc object thay đổi song song. | Fetch bản mới, merge/patch chỉ finalizer của mình, retry có giới hạn. |
| API Kubernetes hoặc webhook admission lỗi | Không patch được metadata/status. | API health, webhook rules/availability, timeout và quyền controller. |
| Xóa CR cha/con phụ thuộc lẫn nhau | Finalizer cleanup thiếu ServiceAccount, Secret, controller hoặc CR con. | Đồ thị phụ thuộc, thứ tự xóa và các finalizer đang giữ tài nguyên. |

**Quy trình điều tra an toàn:**

1. Xác định đúng CR, namespace, UID, `deletionTimestamp` và chuỗi finalizer còn lại.
2. Xem `status.conditions`, `observedGeneration`, event và log controller tại thời điểm xóa.
3. Kiểm tra IAM, kết nối và trạng thái thực tế của tài nguyên ngoài bằng công cụ có quyền đọc phù hợp.
4. Xác định cleanup đang **chờ có chủ đích**, gặp lỗi có thể retry, hay bị kẹt bởi vấn đề vận hành.
5. Khôi phục controller/quyền/kết nối hoặc xử lý retention/operation theo runbook; quan sát đến khi finalizer tự được gỡ.

**Không gỡ finalizer bằng tay chỉ để CR biến mất nhanh.** Việc đó bảo API server xóa object mà **không đợi cleanup**; bucket/cloud resource có thể bị bỏ rơi, tiếp tục tính phí hoặc chứa dữ liệu chưa xử lý. Nếu buộc phải can thiệp khẩn cấp, cần có quyết định được ghi nhận, xác minh external ownership, kế hoạch xóa/bàn giao ngoài cụm và audit sau thao tác. Những rủi ro này càng nghiêm trọng khi policy `Delete` nhằm đáp ứng yêu cầu bảo vệ dữ liệu.

## 9. Lệnh quan sát và kiểm chứng ở môi trường thực hành

Giả sử CRD, controller và namespace `team-a` đã được cài trên cluster thực hành, còn CR `reports-archive` đã được tạo từ manifest ví dụ.

~~~bash
# Kiểm tra đúng cluster trước khi thao tác
kubectl config current-context

# Khám phá schema và status subresource qua CRD
kubectl get crd managedbuckets.storage.example.com -o yaml
kubectl explain managedbucket.spec
kubectl explain managedbucket.status

# Kiểm tra tài nguyên và trạng thái quan sát
kubectl -n team-a get managedbuckets
kubectl -n team-a get managedbucket reports-archive -o yaml
kubectl -n team-a get managedbucket reports-archive \
  -o jsonpath='{.metadata.generation}{"\n"}{.status.observedGeneration}{"\n"}'
kubectl -n team-a get managedbucket reports-archive \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.finalizers}{"\n"}{.metadata.deletionTimestamp}{"\n"}'

# Chờ condition Ready; cần kiểm tra thêm observedGeneration
kubectl -n team-a wait --for=condition=Ready \
  managedbucket/reports-archive --timeout=120s

# Sự kiện Kubernetes cho namespace
kubectl -n team-a get events --sort-by=.lastTimestamp
~~~

Tùy cách controller được triển khai, đọc logs ở namespace/nơi triển khai thực tế. Ví dụ nếu controller Deployment nằm trong `operators-system`:

~~~bash
kubectl -n operators-system get deployments
kubectl -n operators-system logs deployment/managedbucket-controller --since=30m
kubectl -n operators-system describe deployment managedbucket-controller
~~~

Lệnh `kubectl wait --for=condition=Ready` kiểm tra condition thông qua API; **không tự kiểm tra `observedGeneration` của generation vừa thay đổi**. Do đó cần đọc cả `metadata.generation` và condition `Ready.observedGeneration` hoặc trường `status.observedGeneration` theo hợp đồng controller.

Với CRD có `/status` được bật, có thể quan sát trực tiếp endpoint status bằng đường API tương ứng nếu được cấp quyền:

~~~bash
kubectl get --raw='/apis/storage.example.com/v1alpha1/namespaces/team-a/managedbuckets/reports-archive/status'
~~~

Lệnh trên chỉ đọc và trả lỗi nếu namespace/CR/CRD/API không tồn tại hoặc quyền không đủ.

### 9.1. Phép thử tạo, cập nhật và xóa có chủ đích

Chỉ chạy trong cluster thực hành và với tài nguyên ngoài thử nghiệm đã được phép sử dụng. Có thể tạo từ YAML người dùng quản lý:

~~~bash
kubectl apply -f managedbucket.yaml
kubectl -n team-a get managedbucket reports-archive -w
~~~

Một phép thử nên gồm:

1. Tạo CR; xác nhận **finalizer xuất hiện trước external ID**, và provider không tạo nhiều bản sao khi reconcile lặp.
2. Giả lập API provider phản hồi chậm/timeout; kiểm chứng `Ready=False`/reason, retry có backoff và cuối cùng không phát sinh duplicate.
3. Thay đổi một giá trị `spec` mà provider hỗ trợ cập nhật; chứng minh `generation` tăng, condition được cập nhật theo generation mới và `Ready=True` chỉ đến sau khi thực trạng khớp mong muốn.
4. Khởi động lại controller giữa một tác vụ đang chạy; kiểm chứng find-by-UID/idempotency giúp tiếp tục mà không tạo lại tài nguyên.
5. Với `deletionPolicy: Retain`, xóa CR rồi xác minh bucket vẫn hiện diện, có hồ sơ chủ sở hữu mới; với policy `Delete` **chỉ dùng bucket thử nghiệm rỗng**, xóa và chứng minh finalizer chờ đến lúc provider trả xác nhận đã hết tài nguyên.
6. Thử lỗi quyền xóa hoặc provider unavailable có chủ đích; xác nhận CR còn `Terminating` và finalizer được giữ, sau khi phục hồi dependency thì hoàn tất.

Không thử xóa bucket thật chứa dữ liệu sản xuất. Đừng dùng thao tác patch finalizer thủ công như ca thử thông thường vì nó bỏ qua logic cleanup mà bài học cần xác minh.

## 10. Thiết kế API và vận hành controller để tránh mất dấu trạng thái

### 10.1. Hợp đồng API với người dùng

Với mỗi custom resource, tài liệu thiết kế tối thiểu nên trả lời:

- `spec` nào **bất biến** sau khi tạo? Nếu người dùng muốn đổi vùng lưu trữ, controller có thể cập nhật hay phải tạo tài nguyên mới?
- `Ready=True` có nghĩa tài nguyên tồn tại, có thể truy cập, đã đồng bộ policy, hay đã kiểm tra hoạt động end-to-end?
- `status.externalID` là ID do provider cấp hay tên do người dùng chỉ định? Có thể tìm lại từ owner UID/tags khi status mất không?
- Khi bị xóa, mặc định **Retain** hay **Delete**? Ai chịu trách nhiệm dữ liệu tồn lưu và chi phí?
- Khi provider tạm lỗi, condition nào được đặt, bao lâu controller retry và khi nào cảnh báo?
- Khi thay `spec` giữa quá trình provision hoặc trong lúc xóa, controller giải quyết cạnh tranh thế nào?
- Khi có nhiều namespace/tenant, quyền cloud có được giới hạn đúng vùng tài nguyên mà mỗi tenant được phép yêu cầu không?

Không dùng condition thay cho log/audit. `status` là API dành cho người dùng và automation; log, metric, trace, event là dữ liệu để vận hành và gỡ lỗi.

### 10.2. Đo lường và cảnh báo

| Chỉ số | Ý nghĩa vận hành | Cảnh báo cần cân nhắc |
| --- | --- | --- |
| Số CR có `Ready=False/Unknown` vượt ngưỡng | Workload ngoài cụm không đáp ứng trạng thái mong muốn. | Theo namespace/loại tài nguyên và `reason`, tránh cảnh báo khi provision bình thường trong thời gian ngắn. |
| Chênh lệch `metadata.generation - observedGeneration` kéo dài | Controller chưa kịp xử lý yêu cầu mới. | Theo SLO reconcile, ưu tiên generation tăng nhưng không có tiến triển. |
| CR có `deletionTimestamp` lâu và finalizer còn | Cleanup bị kẹt hoặc chậm bất thường. | Theo deletionPolicy và trạng thái operation bên ngoài. |
| Tỷ lệ lỗi/429/latency API provider | Tắc nghẽn hoặc giới hạn rate/quota. | Backoff, quota, credential, network. |
| Reconcile retries/work queue depth | Controller thiếu capacity hoặc có lỗi lặp. | Controller replica, leader, API throttling, lỗi logic. |
| Tài nguyên ngoài không có owner UID hợp lệ | Nguy cơ orphan hoặc resource bị thay đổi ngoài controller. | Quy trình kiểm kê, bàn giao/xóa có kiểm soát. |

Vì status có thể chậm hơn sự kiện thật, cảnh báo nên kết hợp metrics của controller và nhà cung cấp. Một condition `Ready=True` từ nhiều giờ trước không chứng minh cloud bucket còn khỏe khi provider đã xảy ra outage sau đó.

### 10.3. Các trường hợp dễ dẫn tới lỗi nguy hiểm

| Sai lầm | Hậu quả | Thiết kế tốt hơn |
| --- | --- | --- |
| Tạo tài nguyên ngoài trước khi thêm finalizer | CR bị xóa trong khoảng trống; resource bị bỏ rơi. | Lưu finalizer trước, rồi mới phát sinh side effect. |
| Tạo lại khi timeout mà không tìm theo UID/idempotency key | Nhiều bucket/database trùng mục đích, tính phí hoặc rò rỉ dữ liệu. | Token ổn định và tra cứu theo identity. |
| Coi `Ready=True` bất kể generation | Automation báo hoàn thành cho spec mới khi status còn từ spec cũ. | So `observedGeneration` với `metadata.generation`. |
| Ghi status bằng update nguyên object | Ghi đè spec/metadata từ người dùng hoặc tranh chấp controller. | Dùng `/status`, patch có kiểm soát và retry conflict. |
| Đưa credential vào `status.message` | Lộ dữ liệu qua quyền read CR, log/audit/backup. | Dùng Secret manager/IAM, ghi mã lỗi và thông tin đã lược bỏ bí mật. |
| Finalizer luôn retry không giới hạn với lỗi không thể tự sửa | CR mắc `Terminating` vô thời hạn, không ai biết vì sao. | Condition reason cụ thể, cảnh báo, phân loại lỗi và runbook can thiệp. |
| Gỡ finalizer trước khi provider xóa xong | Object biến mất, resource bên ngoài còn tồn tại. | Chờ xác nhận theo provider contract và kiểm tra ownership. |
| Tự động Delete tài nguyên dữ liệu mà không có policy rõ | Mất dữ liệu ngoài mong muốn. | `deletionPolicy` tường minh, bảo vệ/ghi nhận dữ liệu và yêu cầu quyền phù hợp. |
| Chỉ dựa vào ownerReferences | Kubernetes không cleanup được resource cloud/SaaS. | Controller quản lý lifecycle và finalizer riêng. |

## 11. Bài thực hành phân tích sự cố

**Bối cảnh:** operator quản lý bucket ngoài cluster qua `ManagedBucket`. Người vận hành tạo `team-a/monthly-reports`; controller gọi API provider. Sau khi API trả `201 Created`, controller bị restart trước khi ghi `status.externalID`. Khi khởi động lại, controller lại gọi create. Một lúc sau, người vận hành xóa CR và thấy nó mắc `Terminating`.

**Dữ kiện:**

- `metadata.uid` của CR không đổi trong suốt quá trình restart.
- Cloud provider có hỗ trợ tag owner UID và API tra cứu tài nguyên theo tag.
- Có hai bucket gần giống nhau vì tạo lặp; một bucket có tag UID đúng, bucket còn lại chưa được xác định owner.
- CR có finalizer `storage.example.com/external-resource-cleanup` và `deletionPolicy: Delete`.
- Log controller ghi `403 Forbidden` khi xóa bucket có tag UID đúng.

**Câu hỏi và hướng giải:**

1. **Sai ở đâu?** Controller không tìm lại tài nguyên bằng UID/idempotency key sau khi crash; việc ghi status không cùng transaction với API provider nên create lặp. Gắn finalizer không giải quyết tự động tính idempotent.
2. **Có nên gỡ finalizer bằng tay?** Chưa. Trước hết phải xác minh quyền IAM cho hành động delete và vị trí bucket thuộc đúng CR; gỡ sớm làm mất đối tượng điều phối cleanup.
3. **Xử lý bucket còn lại thế nào?** Dùng audit provider, tag, thời điểm tạo và runbook đối chiếu ownership; không xóa tài nguyên chỉ vì trùng tên nếu chưa xác định chủ sở hữu.
4. **Cần sửa controller ra sao?** Lưu finalizer trước side effect; dùng stable idempotency token theo UID; tìm resource trước create; ghi status từ kết quả đã quan sát; dùng backoff và condition có lý do; khi Delete xác minh owner UID và sự vắng mặt của resource trước khi gỡ finalizer.
5. **Tiêu chí hoàn thành?** `Delete` của bucket đúng UID hoàn tất, external object đã được xác minh biến mất; finalizer tự gỡ; tài nguyên nghi orphan được xử lý theo quy trình độc lập, không gây mất dữ liệu của chủ thể khác.

Bài học từ tình huống: controller có thể đảm bảo **hành vi cuối cùng hội tụ** thông qua retry và idempotency, nhưng không thể giả định một giao dịch “exactly once” trải từ Kubernetes API sang cloud API.

## 12. Checklist triển khai một controller quản lý tài nguyên ngoài cụm

- [ ] `spec` mô tả mong muốn, có validation và chính sách xóa tường minh; `status` chỉ lưu quan sát.
- [ ] CRD bật `subresources.status` và khai báo schema/conditions đầy đủ.
- [ ] Controller có RBAC tối thiểu cho CR/status và IAM ngoài cluster đúng phạm vi.
- [ ] Controller ghi finalizer thành công **trước** khi tạo tài nguyên bên ngoài.
- [ ] Tạo/cập nhật/xóa có idempotency, tìm lại được theo UID/tags/external ID sau crash.
- [ ] Status condition có type/status/reason/message/transition time và observedGeneration nhất quán.
- [ ] Automation đọc Ready kèm generation, xử lý condition thiếu hoặc Unknown.
- [ ] Xử lý timeout, 429, 403 và eventual consistency của provider theo loại lỗi.
- [ ] Cleanup khi xóa là bất đồng bộ an toàn, kiểm tra ownership trước thao tác phá hủy.
- [ ] Finalizer chỉ gỡ sau khi hoàn thành đúng deletionPolicy, có cảnh báo nếu Terminating quá lâu.
- [ ] Có metric/log/event theo reconcile, cảnh báo drift, orphan và quyền provider.
- [ ] Đã thử controller restart, retry, spec thay đổi nhanh, tạo-xóa-tạo lại cùng tên và mất kết nối provider.
- [ ] Có runbook cho lỗi cleanup và can thiệp khẩn cấp, không tùy tiện xóa finalizer hoặc private data.

**Ghi nhớ:** `spec` thể hiện điều muốn có, `status.conditions` giải thích controller đã đạt đến đâu, `observedGeneration` xác nhận kết quả thuộc thế hệ cấu hình nào, còn `finalizers` giữ lại đối tượng đủ lâu để hoàn thành nghĩa vụ với hệ bên ngoài. Khi kết hợp **reconcile idempotent, ownership theo UID, retry có kiểm soát và cleanup được xác minh**, Kubernetes có thể điều phối vòng đời tài nguyên ngoài cụm một cách an toàn ngay cả khi các hệ thống không có giao dịch chung.
