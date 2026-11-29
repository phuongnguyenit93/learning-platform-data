# Owner reference, garbage collection và mối quan hệ đối tượng cha con

Trong Kubernetes, một thao tác tạo `Deployment` có thể dẫn tới việc tạo `ReplicaSet`, rồi `Pod`. Khi Deployment bị xóa, điều gì quyết định ReplicaSet và Pod có bị xóa theo? Vì sao xóa một Pod lại có Pod khác xuất hiện, nhưng xóa Service không làm các Pod biến mất? Để trả lời, cần phân biệt **quan hệ sở hữu đối tượng** (*owner reference*), **bộ thu gom tài nguyên phụ thuộc** (*garbage collection*) và **vòng điều khiển trạng thái mong muốn** (*reconciliation*).

Bài học thuộc chương **API và đối tượng**, trong phạm vi vận hành Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Kiến thức về ownership giúp bạn triển khai và cập nhật workload đúng điểm, hiểu tác động của thao tác xóa, quan sát hiện tượng “tự tạo lại” tài nguyên và xử lý tình huống mắc kẹt ở trạng thái `Terminating` một cách an toàn.

Sau bài học, bạn có thể:

- Đọc và giải thích các trường trong `metadata.ownerReferences`, đặc biệt là `uid`, `controller` và `blockOwnerDeletion`.
- Phân biệt **owner–dependent**, **controller–managed object**, **label/selector**, **finalizer** và **garbage collector**.
- Mô tả chính xác ba chế độ cascading deletion: **background**, **foreground** và **orphan**.
- Phân tích giới hạn quan hệ sở hữu giữa tài nguyên cùng namespace, khác namespace và phạm vi cluster.
- Quan sát quan hệ Deployment → ReplicaSet → Pod và kiểm nghiệm tác động của việc xóa có kiểm soát bằng `kubectl`.
- Chẩn đoán tài nguyên không bị xóa, bị xóa ngoài dự kiến hoặc xuất hiện trở lại mà không phá hủy dữ liệu đang được sử dụng.

## 1. Đối tượng cha, đối tượng con và danh tính tài nguyên

Trong Kubernetes, **owner** (đối tượng sở hữu, thường gọi là “cha”) là tài nguyên được tài nguyên khác trỏ tới qua `metadata.ownerReferences`. Tài nguyên trỏ tới owner gọi là **dependent** (đối tượng phụ thuộc, thường gọi là “con”).

Ví dụ điển hình:

~~~text
Deployment/web                           owner cấp trên
└── ReplicaSet/web-7c64d9c5c8          dependent của Deployment
    ├── Pod/web-7c64d9c5c8-abc12      dependent của ReplicaSet
    ├── Pod/web-7c64d9c5c8-def34      dependent của ReplicaSet
    └── Pod/web-7c64d9c5c8-ghi56      dependent của ReplicaSet
~~~

Các tên ở ví dụ chỉ mang tính minh họa; hậu tố hash và tên Pod thực tế do Kubernetes tạo. **Deployment không thường sở hữu trực tiếp Pod**: Deployment controller điều hòa các ReplicaSet, còn ReplicaSet controller điều hòa số Pod thuộc ReplicaSet.

### 1.1. Name chưa đủ để xác định owner

Mỗi đối tượng Kubernetes có các trường metadata như:

| Trường | Chức năng | Ý nghĩa đối với ownership |
| --- | --- | --- |
| `metadata.name` | Tên tài nguyên trong phạm vi hợp lệ | Dễ đọc, nhưng **có thể được dùng lại** sau khi đối tượng cũ bị xóa |
| `metadata.namespace` | Không gian tên của tài nguyên namespaced | Quyết định phạm vi tham chiếu owner hợp lệ |
| `metadata.uid` | Danh tính duy nhất của một lần tồn tại đối tượng | Giúp phân biệt owner cũ với owner mới trùng tên |
| `metadata.ownerReferences` | Danh sách tham chiếu tới owner | Cơ sở quan trọng để garbage collector nhận biết quan hệ phụ thuộc |
| `metadata.labels` | Nhãn tìm kiếm/nhóm đối tượng | Dùng trong selector và nhiều cơ chế khác; **không tạo ownership** |
| `metadata.finalizers` | Danh sách bước dọn dẹp phải hoàn thành trước khi xóa vật lý | Có thể trì hoãn việc xóa dù `deletionTimestamp` đã có |
| `metadata.deletionTimestamp` | Dấu mốc đối tượng đã được yêu cầu xóa | Hữu ích khi chẩn đoán đối tượng đang `Terminating` |

Nếu xóa `Deployment/web` có UID `U1` rồi tạo một Deployment mới cùng tên nhưng có UID `U2`, các owner reference cũ trỏ tới `U1` **không tự động chuyển** sang `U2`. Điều này ngăn việc một tài nguyên mới tình cờ kế thừa các đối tượng của tài nguyên cũ chỉ vì trùng tên.

### 1.2. Quan hệ sở hữu là một đồ thị

Một dependent có thể có nhiều owner reference hợp lệ; đối tượng chỉ cần còn ít nhất một owner được garbage collector nhận diện là tồn tại thì không thể suy luận rằng nó sẽ bị thu gom chỉ vì một owner biến mất. Tuy nhiên, **một dependent chỉ được có tối đa một owner reference mang `controller: true`**.

Trong mô hình controller thông thường, quan hệ điều khiển có dạng cây/chuỗi:

~~~mermaid
flowchart TD
    D["Deployment: web"] -->|"ownerReferences"| R["ReplicaSet: web-..."]
    R -->|"ownerReferences"| P1["Pod 1"]
    R -->|"ownerReferences"| P2["Pod 2"]
    R -->|"ownerReferences"| P3["Pod 3"]
    S["Service: web"] -.->|"selector app=web (không phải ownership)"| P1
    S -.->|"selector app=web"| P2
    S -.->|"selector app=web"| P3
    C["ConfigMap: web-config"] -.->|"được Pod sử dụng"| P1
~~~

**Service và ConfigMap không tự động trở thành con của Deployment** chỉ vì cùng tên, cùng label hay được Pod sử dụng. Tương tự, Pod tham chiếu `PersistentVolumeClaim` để mount dữ liệu không có nghĩa Deployment mặc nhiên sở hữu PVC. Khi xóa Deployment, Service, ConfigMap hoặc PVC có thể vẫn tồn tại, tùy ownerReferences hoặc chính sách quản lý vòng đời riêng của chúng.

## 2. Phân tích metadata.ownerReferences

Một ReplicaSet do Deployment controller tạo có metadata tương tự ví dụ sau (UID và tên chỉ minh họa):

~~~yaml
apiVersion: apps/v1
kind: ReplicaSet
metadata:
  name: web-7c64d9c5c8
  namespace: demo
  ownerReferences:
    - apiVersion: apps/v1
      kind: Deployment
      name: web
      uid: 11111111-2222-3333-4444-555555555555
      controller: true
      blockOwnerDeletion: true
# Các trường spec/status thực tế đã được lược bỏ trong ví dụ.
~~~

Ý nghĩa từng trường:

| Trường trong owner reference | Vai trò |
| --- | --- |
| `apiVersion` | API version của loại tài nguyên owner |
| `kind` | Loại tài nguyên owner, chẳng hạn `Deployment` hoặc `ReplicaSet` |
| `name` | Tên owner |
| `uid` | Danh tính bất biến của owner trong lần tồn tại cụ thể |
| `controller` | Khi `true`, owner được khai báo là **controller owner** quản lý dependent |
| `blockOwnerDeletion` | Khi `true`, dependent có thể **chặn việc hoàn tất xóa owner ở chế độ foreground** cho tới khi dependent được xử lý |

**Lưu ý:** `blockOwnerDeletion` không có nghĩa đối tượng con vĩnh viễn không thể bị xóa; nó là tín hiệu sử dụng trong **foreground cascading deletion**. Một owner reference không có `controller: true` vẫn là owner reference có ý nghĩa với garbage collection, miễn là hợp lệ.

### 2.1. Vì sao cần UID?

Giả sử:

1. Deployment `web` có UID `A` và sở hữu ReplicaSet `web-old`.
2. Deployment này bị xóa và hệ thống tạo Deployment `web` mới với UID `B`.
3. ReplicaSet `web-old` vẫn tham chiếu owner UID `A`.

GC phải nhận biết `A` và `B` là **hai đối tượng khác nhau**. Chỉ khớp `kind/name` có thể gây gắn nhầm các phụ thuộc đã tồn tại từ trước vào đối tượng mới. Vì vậy, không tự điền một UID dự đoán hoặc copy owner reference giữa các cluster.

### 2.2. Quy tắc controller owner

Một dependent có thể được những controller khác nhau **quan sát**, nhưng chỉ **một** owner reference được khai báo là controller owner. Khi controller tạo các đối tượng con như ReplicaSet hoặc Pod, nó thường thiết lập `controller: true` để thể hiện trách nhiệm điều khiển vòng đời.

Không nên chỉnh `controller` hoặc `uid` thủ công để “sửa” đối tượng bị lạc chủ. Việc sửa sai có thể làm GC xóa tài nguyên ngoài dự kiến hoặc khiến các controller giành quyền điều khiển. Phải kiểm tra loại tài nguyên, UID, namespace và cơ chế adoption chính thức của controller trước khi thay đổi quan hệ sở hữu.

### 2.3. Quyền cập nhật owner reference

Thao tác sửa `ownerReferences` cần quyền cập nhật đối tượng phụ thuộc. Ngoài ra, admission controller `OwnerReferencesPermissionEnforcement` có thể yêu cầu quyền `delete` trên owner khi đặt `blockOwnerDeletion: true`, nhằm ngăn người dùng tạo các phụ thuộc cố ý giữ owner không thể xóa.

**Không cấp quyền admin hoặc sửa metadata điều khiển chỉ để vượt lỗi RBAC.** Với tài nguyên do controller hệ thống quản lý, hãy dùng Deployment, Job, StatefulSet hoặc controller cấp trên để tạo quan hệ đúng cách.

## 3. Giới hạn phạm vi namespace và cluster

Garbage collector không hỗ trợ mọi tham chiếu owner theo ý muốn. Quy tắc quan trọng:

| Dependent | Owner | Hợp lệ? | Giải thích |
| --- | --- | --- | --- |
| Namespaced, trong `team-a` | Namespaced, cũng trong `team-a` | **Có** | Quan hệ cùng namespace |
| Namespaced, trong `team-a` | Namespaced, trong `team-b` | **Không** | Không hỗ trợ owner khác namespace |
| Namespaced | Cluster-scoped, như một loại tài nguyên cấp cluster | **Có**, nếu owner tồn tại và tham chiếu đúng | Namespaced dependent có thể có cluster-scoped owner |
| Cluster-scoped | Cluster-scoped | **Có** | Cả hai cùng cấp cluster |
| Cluster-scoped | Namespaced | **Không** | Owner dạng namespaced không thể được phân giải đúng từ dependent cấp cluster |

Với dependent namespaced tham chiếu một owner namespaced **khác namespace**, tham chiếu không hợp lệ và GC có thể xem owner đó như vắng mặt. Với dependent **cluster-scoped** tham chiếu owner **namespaced**, tham chiếu là không phân giải được; trong các bản Kubernetes hiện đại, GC không thể thu gom dependent theo tham chiếu không hợp lệ này.

Kubernetes có thể phát sự kiện với reason `OwnerRefInvalidNamespace` để giúp phát hiện tham chiếu sai phạm vi (tùy tình huống/phiên bản). Trong cluster có nhiều namespace, việc khắc phục nên bắt đầu bằng xác minh UID và scope, không sửa owner reference bằng cách đổi namespace tùy tiện.

### Ví dụ cần tránh

Một `ConfigMap` ở namespace `development` không thể được GC quản lý như con của một `Deployment` ở namespace `production` bằng cách tự thêm owner reference. Nếu cần quản lý nhiều namespace cùng nhau, hãy dùng công cụ quản trị/automation có vòng đời rõ ràng (như GitOps hoặc operator thích hợp), thay vì dựa vào owner reference không hợp lệ.

## 4. Garbage collector hoạt động ra sao?

**Garbage collector** là controller thuộc control plane, thường chạy như một phần của `kube-controller-manager`. Nó theo dõi các đối tượng API và quan hệ owner–dependent để quyết định khi nào cần xóa hoặc bỏ liên kết các tài nguyên phụ thuộc.

Hình dung GC xây dựng và cập nhật một **đồ thị quan hệ sở hữu**:

~~~mermaid
flowchart TD
    API["API server: tài nguyên + ownerReferences"] --> GC["Garbage collector"]
    GC --> CHECK{"Owner có tồn tại / quan hệ hợp lệ?"}
    CHECK -->|"Owner hiện hữu"| KEEP["Không thu gom chỉ vì ownership"]
    CHECK -->|"Owner không còn, cần dọn"| POLICY{"Chính sách deletion"}
    POLICY -->|"Background"| BG["Xóa dependent bất đồng bộ"]
    POLICY -->|"Foreground"| FG["Xóa dependent chặn owner rồi hoàn tất owner"]
    POLICY -->|"Orphan"| OR["Bỏ tham chiếu owner, giữ dependent"]
    GC -->|"Yêu cầu DELETE / PATCH"| API
~~~

GC thường sử dụng quan sát từ API, cache và các controller nội bộ để xử lý bất đồng bộ. Không coi đây là một lệnh xóa đồng bộ duy nhất xong ngay khi API trả về thành công.

Điểm cốt lõi:

- **Owner reference quyết định quan hệ phụ thuộc**, không phải thứ tự tạo tài nguyên, label hay prefix tên.
- **Garbage collection là cơ chế dọn tài nguyên**, không bảo đảm container hoạt động hoặc workload có đủ replica.
- Khi được yêu cầu xóa theo cascade, **hành vi phụ thuộc vào deletion propagation policy**.
- Các **finalizer** có thể trì hoãn một số đối tượng cho đến khi cleanup xong.
- GC và reconciliation **có thể đồng thời hoạt động**. Một controller cấp trên đang sống có thể tạo lại con bị xóa trong khi GC đang dọn đối tượng không còn owner.

### 4.1. GC khác với ReplicaSet controller

| Thao tác | Thành phần chính | Điều xảy ra |
| --- | --- | --- |
| Xóa một Pod trong ReplicaSet còn sống, muốn 3 replica | **ReplicaSet controller** | Tạo Pod mới để số Pod hội tụ về 3 |
| Xóa Deployment có cascading deletion | **GC**, phối hợp với các controller | Dọn ReplicaSet rồi Pod theo chính sách xóa |
| Tăng `spec.replicas` từ 3 lên 5 | **Deployment/ReplicaSet controllers** | Điều hòa và tạo thêm Pod |
| Pod bị lỗi container nhưng object Pod còn tồn tại | **Kubelet** và controllers tùy tình huống | Restart container theo restart policy; không nhất thiết tạo Pod khác |
| Pod bị gán nhầm owner reference | **GC/controller liên quan** | Có thể dẫn đến không thu gom, xóa nhầm hoặc không adoption được |

Điều đáng nhớ: **“Pod được tạo lại” là biểu hiện của reconciliation** khi owner và desired state vẫn tồn tại; **“Pod bị xóa theo owner” là biểu hiện của garbage collection** khi cascading deletion được áp dụng.

## 5. Ba chính sách xóa: background, foreground và orphan

Khi gọi `DELETE` trên tài nguyên Kubernetes, có thể chỉ định **deletion propagation policy**. Với `kubectl`, dùng `--cascade=background`, `--cascade=foreground` hoặc `--cascade=orphan` để thể hiện rõ ý định. Không nên phụ thuộc vào giá trị mặc định của một client/controller nếu yêu cầu dọn dẹp quan trọng.

Giả sử:

~~~text
Deployment D
└── ReplicaSet R
    └── Pod P
~~~

### 5.1. Background: xóa owner trước, dọn dependents sau

~~~bash
kubectl -n demo delete deployment web --cascade=background
~~~

Trong chế độ **background**:

1. API server chấp nhận yêu cầu xóa owner và owner có thể biến mất khỏi API trước.
2. Garbage collector dọn các dependent không còn owner hợp lệ một cách bất đồng bộ.
3. ReplicaSet và Pod có thể vẫn xuất hiện trong một khoảng thời gian sau khi Deployment không còn.

~~~mermaid
sequenceDiagram
    participant U as kubectl
    participant A as API server
    participant G as Garbage collector
    U->>A: DELETE Deployment (Background)
    A-->>U: Xác nhận theo trạng thái xóa
    G->>A: DELETE ReplicaSet phụ thuộc
    G->>A: DELETE Pod phụ thuộc theo đồ thị
~~~

**Không đồng nhất “Deployment đã biến mất” với “toàn bộ Pod đã biến mất”.** Nếu còn finalizer trên tài nguyên phụ thuộc hoặc GC bị trì hoãn, quá trình dọn có thể kéo dài.

### 5.2. Foreground: giữ owner ở trạng thái đang xóa cho tới khi các dependent chặn được xử lý

~~~bash
kubectl -n demo delete deployment web --cascade=foreground --wait=false
~~~

Trong chế độ **foreground**:

1. API server đánh dấu owner đang xóa bằng `metadata.deletionTimestamp` và thêm finalizer hệ thống `foregroundDeletion` (thông thường là `foregroundDeletion` trong `metadata.finalizers`).
2. GC yêu cầu xóa các dependent. Các dependent có `blockOwnerDeletion: true` **và đang được GC quan sát trong cache** có thể ngăn hoàn tất xóa owner.
3. Khi các dependent chặn đã được xóa và các điều kiện finalizer được giải quyết, GC bỏ finalizer foreground để owner được xóa hẳn.

Lúc kiểm tra:

~~~bash
kubectl -n demo get deployment web -o yaml
kubectl -n demo get rs,pods -l app=web
~~~

Deployment có thể vẫn hiện diện với `deletionTimestamp` và finalizer. Không phải **mọi** dependent đều chặn: điều đó phụ thuộc `blockOwnerDeletion` và việc GC đã quan sát dependent. Foreground không bảo đảm thứ tự thời gian tuyệt đối cho mọi thực thể ở mọi hệ thống.

### 5.3. Orphan: xóa owner, giữ dependent

~~~bash
kubectl -n demo delete deployment web --cascade=orphan
~~~

Trong chế độ **orphan**:

1. Owner bị xóa.
2. GC bỏ owner reference tương ứng khỏi các dependent trực tiếp thay vì xóa chúng.
3. ReplicaSet có thể tiếp tục tồn tại và **vẫn sở hữu Pod** vì việc orphan Deployment chủ yếu tác động lên owner reference **Deployment → ReplicaSet**.

Sau đó, ReplicaSet còn sống vẫn có thể duy trì số Pod của chính nó. Nếu có controller cấp trên khác đủ điều kiện **adopt** một đối tượng orphan theo selector, đối tượng đó có thể được nhận quản lý lại; “orphan” không đồng nghĩa “không bao giờ có owner nữa”.

### 5.4. Bảng quyết định

| Chính sách | Owner sau yêu cầu xóa | Dependent | Tình huống thường dùng |
| --- | --- | --- | --- |
| **Background** | Có thể biến mất trước | GC dọn dần | Dọn workload và các tài nguyên phụ thuộc theo quy trình thông thường |
| **Foreground** | Giữ ở trạng thái đang xóa cho tới khi các dependent chặn được xử lý | GC dọn; tham gia chặn qua `blockOwnerDeletion` | Cần theo dõi việc dọn phụ thuộc trước khi owner biến mất |
| **Orphan** | Bị xóa sau bước bỏ liên kết cần thiết | Được giữ lại, owner ref bị loại bỏ | Muốn giữ ReplicaSet/Pod hoặc chuyển tiếp quản lý một cách có kiểm soát |

**Không có chính sách nào thay thế việc kiểm tra dữ liệu.** Một Pod dùng PVC, một Service trỏ Pod bằng selector hoặc một external resource do controller tự quản lý có thể không cùng vòng đời GC với Deployment. Cần kiểm tra ownerReferences và chính sách cleanup riêng.

## 6. Finalizer, deletionTimestamp và lý do tài nguyên mắc kẹt Terminating

Owner reference và finalizer giải quyết **hai vấn đề khác nhau**:

- **Owner reference:** quan hệ “tài nguyên này thuộc về ai”, phục vụ điều phối ownership và garbage collection.
- **Finalizer:** “phải thực hiện/hoàn tất bước dọn dẹp nào trước khi tài nguyên biến mất hẳn”.

Khi đối tượng có finalizer bị yêu cầu xóa, API thường đặt `metadata.deletionTimestamp` và giữ đối tượng lại. Một controller có trách nhiệm xử lý cleanup sẽ gỡ finalizer khi hoàn thành. Khi danh sách finalizer phù hợp đã rỗng, API mới có thể xóa vật lý đối tượng.

Ví dụ:

~~~yaml
metadata:
  name: sample
  deletionTimestamp: "2026-01-01T00:00:00Z"
  finalizers:
    - example.io/cleanup
~~~

Ví dụ chỉ minh họa metadata, không phải manifest có thể apply độc lập. Nếu controller xử lý `example.io/cleanup` không hoạt động, object có thể ở trạng thái `Terminating` lâu. **Không xóa finalizer bằng tay ngay lập tức**: có thể bỏ qua bước thu hồi tài nguyên bên ngoài, làm rò rỉ storage hoặc bỏ sót xử lý dữ liệu.

### Các finalizer thường gặp

- `foregroundDeletion`: hỗ trợ thứ tự xóa foreground khi dọn dependent.
- `orphan`: dùng trong quá trình orphan propagation để xử lý owner reference trên dependents.
- `kubernetes.io/pv-protection` và `kubernetes.io/pvc-protection`: giúp tránh xóa PV/PVC khi vẫn đang được sử dụng theo quy tắc bảo vệ volume.
- Finalizer của operator/CSI/controller riêng: thường biểu thị bước cleanup external resource cụ thể.

**Cảnh báo dữ liệu:** cách xóa `PersistentVolumeClaim`, `PersistentVolume` và volume backend còn chịu ảnh hưởng của StorageClass, `persistentVolumeReclaimPolicy`, CSI driver và chính sách retention. Garbage collection của Deployment không tự suy ra quyền xóa hay giữ dữ liệu.

### Khi gặp Terminating kéo dài

1. Đọc `metadata.deletionTimestamp` và `metadata.finalizers`.
2. Xác định controller sở hữu finalizer/cleanup và xem log/sự kiện liên quan.
3. Xem dependents có `ownerReferences.blockOwnerDeletion: true` hay không; các dependent có bị giữ bởi finalizer khác không.
4. Kiểm tra API server, GC, webhook, CSI/operator hoặc APIService liên quan có sẵn sàng không.
5. Chỉ áp dụng biện pháp khôi phục được nhà cung cấp/controller khuyến nghị sau khi xác minh tác động lên dữ liệu.

## 7. Selector, adoption và ownership không phải cùng một thứ

Đây là nguồn nhầm lẫn phổ biến khi vận hành Deployment/ReplicaSet.

### 7.1. Label/selector dùng để chọn; ownerReference dùng để sở hữu

Ví dụ, một Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
~~~

Service chọn Pod có nhãn `app: web` để cung cấp endpoint. Nó **không sở hữu** Pod theo nghĩa garbage collection. Xóa Service không yêu cầu xóa Pod; xóa Pod có thể làm EndpointSlice của Service cập nhật khi controller nhận biết sự thay đổi, nhưng Service vẫn tồn tại.

ReplicaSet cũng có `spec.selector` để tìm Pod phù hợp, song quan hệ quản lý của Pod được thể hiện thêm ở `ownerReferences`. Một Pod cùng label **chưa chắc** thuộc ReplicaSet đó.

### 7.2. Controller có thể adopt một số đối tượng orphan

Trong những điều kiện do controller quy định, ReplicaSet controller có thể **nhận quản lý (adopt)** Pod khớp selector và chưa được controller khác sở hữu. Deployment controller cũng có cơ chế xem xét ReplicaSet orphan phù hợp. Việc adoption phụ thuộc trạng thái đối tượng, selector, namespace và kiểm tra đồng thời; không phải bất cứ object khớp label nào cũng bị giành quyền quản lý.

**Rủi ro thực tế:** sau khi xóa Deployment bằng `--cascade=orphan`, nếu tạo lại Deployment có selector tương ứng, controller có thể nhận lại một ReplicaSet cũ. Việc đó có thể khác với kỳ vọng “tạo toàn bộ tài nguyên mới”. Phải xem `ownerReferences` và UID thực tế sau thao tác.

### 7.3. Workload controllers khác nhau có chính sách phụ thuộc khác nhau

| Tài nguyên cấp trên | Tài nguyên thường được tạo/điều hòa | Điều cần nhớ |
| --- | --- | --- |
| Deployment | ReplicaSet; gián tiếp Pod | Thay Pod template bằng cách sửa Deployment, không sửa Pod đang chạy |
| ReplicaSet | Pod | Duy trì số Pod theo `spec.replicas` |
| DaemonSet | Pod trên node phù hợp | Pod có quan hệ điều khiển với DaemonSet |
| StatefulSet | Pod có danh tính ổn định | Vòng đời PVC có chính sách retention riêng; không suy đoán PVC bị xóa theo Pod |
| Job | Pod chạy nhiệm vụ | Job có cơ chế completion/backoff và cleanup riêng |
| CronJob | Job theo lịch | CronJob quản lý Job, Job quản lý Pod |
| Custom controller/operator | CR hoặc các tài nguyên do controller tạo | Tùy cách tác giả controller thiết lập ownerRefs, finalizers và hành vi cleanup |

Trường hợp **StatefulSet và PVC** đặc biệt quan trọng: PVC tạo từ `volumeClaimTemplates` có thể được giữ lại hoặc xóa theo `persistentVolumeClaimRetentionPolicy` nếu tính năng/chế độ được hỗ trợ và cấu hình tương ứng. Không suy luận hành vi của PVC chỉ từ việc StatefulSet hoặc Pod đã bị xóa.

## 8. Thực hành: theo dấu owner reference và thử ba chế độ xóa

### 8.1. Điều kiện và phạm vi

Bạn cần cluster lab có `kubectl` kết nối được, quyền tạo namespace và các tài nguyên Deployment, Service, ConfigMap. Các lệnh sử dụng namespace **`owner-lab`** riêng và chỉ tác động đến workload thử nghiệm.

Tạo namespace:

~~~bash
kubectl create namespace owner-lab
~~~

Lưu nội dung dưới đây thành `owner-lab.yaml` tại máy có `kubectl`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: owner-demo
  namespace: owner-lab
  labels:
    app: owner-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: owner-demo
  template:
    metadata:
      labels:
        app: owner-demo
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
---
apiVersion: v1
kind: Service
metadata:
  name: owner-demo
  namespace: owner-lab
spec:
  selector:
    app: owner-demo
  ports:
    - port: 80
      targetPort: 80
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: owner-demo-config
  namespace: owner-lab
data:
  message: "ConfigMap is not automatically owned by Deployment"
~~~

Đây là manifest minh họa lab, dùng image tag thuận tiện. Trong môi trường sản xuất nên dùng image digest được kiểm chứng và giới hạn quyền triển khai phù hợp.

Triển khai:

~~~bash
kubectl apply -f owner-lab.yaml
kubectl -n owner-lab rollout status deployment/owner-demo
kubectl -n owner-lab get deployments,replicasets,pods,services,configmaps
~~~

Kỳ vọng: Deployment có một ReplicaSet và hai Pod nếu cluster đủ năng lực chạy image. Service và ConfigMap tồn tại độc lập về ownership.

### 8.2. Đọc UID và ownerReferences qua kubectl

Đọc UID của Deployment:

~~~bash
kubectl -n owner-lab get deployment owner-demo -o jsonpath='{.metadata.uid}{"\n"}'
~~~

Đọc danh sách ReplicaSet được lọc theo nhãn:

~~~bash
kubectl -n owner-lab get rs -l app=owner-demo -o custom-columns='RS:.metadata.name,UID:.metadata.uid,OWNER_KIND:.metadata.ownerReferences[0].kind,OWNER_NAME:.metadata.ownerReferences[0].name,OWNER_UID:.metadata.ownerReferences[0].uid'
~~~

Đọc Pod và owner trực tiếp:

~~~bash
kubectl -n owner-lab get pods -l app=owner-demo -o custom-columns='POD:.metadata.name,OWNER_KIND:.metadata.ownerReferences[0].kind,OWNER_NAME:.metadata.ownerReferences[0].name'
~~~

Đọc toàn bộ metadata của một ReplicaSet hoặc Pod cụ thể:

~~~bash
kubectl -n owner-lab get rs <RS_NAME> -o yaml
kubectl -n owner-lab get pod <POD_NAME> -o yaml
~~~

Thay `<RS_NAME>` và `<POD_NAME>` bằng tên có thật từ kết quả liệt kê. Tại `metadata.ownerReferences` bạn sẽ thấy ReplicaSet trỏ tới Deployment, Pod trỏ tới ReplicaSet. So sánh chính xác UID, tránh kết luận chỉ từ prefix tên.

Kiểm tra Service và ConfigMap:

~~~bash
kubectl -n owner-lab get service owner-demo -o yaml
kubectl -n owner-lab get configmap owner-demo-config -o yaml
~~~

Thông thường chúng **không có `ownerReferences` tới Deployment**. Service dùng selector để trỏ tới Pod, còn ConfigMap ví dụ này không được Pod sử dụng, nhằm tách rõ quan hệ sở hữu với việc nhóm tài nguyên theo một ứng dụng.

### 8.3. Thử self-healing trước khi xóa owner

Chọn một tên Pod từ kết quả `kubectl get pods`, sau đó:

~~~bash
kubectl -n owner-lab delete pod <POD_NAME>
kubectl -n owner-lab get pods -l app=owner-demo -w
~~~

Nhấn `Ctrl+C` để dừng watch. Kỳ vọng: ReplicaSet controller tạo Pod khác để duy trì `spec.replicas = 2`. **Đây là reconciliation**, không phải garbage collection; Deployment và ReplicaSet vẫn còn nguyên.

### 8.4. Thử orphan deletion

Xóa riêng Deployment nhưng giữ ReplicaSet:

~~~bash
kubectl -n owner-lab delete deployment owner-demo --cascade=orphan
kubectl -n owner-lab get deployment,replicaset,pod,service,configmap -l app=owner-demo
kubectl -n owner-lab get rs -l app=owner-demo -o yaml
~~~

Lưu ý: lệnh `get ... -l app=owner-demo` sẽ lọc theo nhãn. ConfigMap trong manifest không có nhãn `app=owner-demo` nên **không xuất hiện** trong kết quả có selector. Kiểm tra trực tiếp:

~~~bash
kubectl -n owner-lab get configmap owner-demo-config
kubectl -n owner-lab get service owner-demo
~~~

Kỳ vọng:

- Deployment đã bị xóa sau khi orphan propagation hoàn tất.
- ReplicaSet và Pod vẫn tồn tại; ở ReplicaSet, owner reference tới Deployment đã bị loại bỏ.
- Pod thường vẫn có owner reference tới ReplicaSet, nên ReplicaSet tiếp tục duy trì chúng.
- Service và ConfigMap vẫn tồn tại bởi chúng không tự thuộc Deployment theo ownership.

Nếu dùng `--wait=false` hoặc API/GC đang bận, việc cập nhật owner reference có thể chưa hiển thị ngay. Hãy đọc lại sau khi GC xử lý, không vội kết luận lỗi.

### 8.5. Thử foreground deletion đối với ReplicaSet còn lại

Sau bước orphan, trong namespace lab đang còn ReplicaSet và Pod do nó quản lý. Bây giờ:

~~~bash
kubectl -n owner-lab delete rs -l app=owner-demo --cascade=foreground --wait=false
kubectl -n owner-lab get rs,pod -l app=owner-demo -w
~~~

Quan sát ReplicaSet chuyển sang trạng thái đang xóa, các Pod bị dọn và ReplicaSet biến mất sau khi điều kiện foreground được giải quyết. Thoát watch bằng `Ctrl+C`.

Kiểm tra lại:

~~~bash
kubectl -n owner-lab get rs,pod -l app=owner-demo
kubectl -n owner-lab get service owner-demo
kubectl -n owner-lab get configmap owner-demo-config
~~~

Service và ConfigMap vẫn hiện diện. Nếu Service không còn endpoint hợp lệ vì Pod đã biến mất, điều đó **không đồng nghĩa Service bị xóa**.

### 8.6. Thử background với một Deployment mới (tùy chọn)

Khi ReplicaSet và Pod cũ đã bị xóa hoàn toàn, apply lại **Deployment** từ manifest:

~~~bash
kubectl apply -f owner-lab.yaml
kubectl -n owner-lab rollout status deployment/owner-demo
kubectl -n owner-lab delete deployment owner-demo --cascade=background --wait=false
kubectl -n owner-lab get rs,pods -l app=owner-demo -w
~~~

Với background, Deployment có thể biến mất trước khi ReplicaSet và Pod được GC dọn hết. Thứ tự và tốc độ quan sát phụ thuộc API, GC, tải cluster và trạng thái finalizer. Không giả định thời gian cố định.

### 8.7. Thu dọn môi trường thử nghiệm

Nếu namespace chỉ dùng cho lab này và không có dữ liệu cần giữ:

~~~bash
kubectl delete namespace owner-lab
~~~

**Chỉ xóa namespace sau khi xác nhận nó chỉ chứa dữ liệu lab.** Namespace controller sẽ thực hiện quá trình dọn tài nguyên namespaced; đây là cơ chế vòng đời namespace riêng, có thể liên quan đến finalizer và không nên dùng để suy ra chính xác chính sách GC của từng đối tượng.

## 9. Chẩn đoán khi ownership và garbage collection không như mong đợi

### 9.1. Bộ lệnh quan sát an toàn

Với một đối tượng đang gặp vấn đề, trước tiên:

~~~bash
kubectl -n <NAMESPACE> get deployment <NAME> -o yaml
kubectl -n <NAMESPACE> get replicaset -o wide
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Để xem riêng metadata:

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> -o jsonpath='{.metadata.uid}{"\n"}{.metadata.ownerReferences}{"\n"}{.metadata.finalizers}{"\n"}{.metadata.deletionTimestamp}{"\n"}'
~~~

Trên cluster có nhiều namespace và quyền thích hợp, tìm sự kiện liên quan tham chiếu owner không hợp lệ:

~~~bash
kubectl get events -A --field-selector reason=OwnerRefInvalidNamespace
~~~

Kubernetes Events có thời hạn lưu trữ và không phải nhật ký bất biến của mọi thao tác. Nếu không có sự kiện, vẫn cần kiểm tra metadata và log controller.

### 9.2. Triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Cần kiểm tra | Hướng xử lý an toàn |
| --- | --- | --- |
| Xóa Pod nhưng Pod mới xuất hiện | Pod còn thuộc ReplicaSet/Deployment với desired replicas lớn hơn 0? | Sửa/scale **owner cấp trên**, không liên tục xóa Pod |
| Xóa Deployment nhưng ReplicaSet/Pod còn | Có dùng `--cascade=orphan`? GC có đang xử lý background không? | Đọc ownerReferences và chế độ cascade, đợi hội tụ hợp lý |
| Deployment ở `Terminating` lâu | `deletionTimestamp`, `foregroundDeletion`, `blockOwnerDeletion`, finalizer của dependents | Truy controller đang giữ cleanup, không gỡ finalizer bừa |
| Pod/ReplicaSet bị xóa khi không kỳ vọng | Owner reference chỉ đến UID owner đã bị xóa? Có chính sách cascade? | Xác minh lịch sử thao tác, UID, quyền sửa ownerRefs và GitOps/operator |
| Đối tượng orphan không được adopt | Selector, namespace, owner hiện tại, UID và điều kiện adoption | Kiểm tra logic controller; tránh tự gán `controller: true` |
| GC không dọn đối tượng tưởng như vô chủ | OwnerReference sai namespace, owner khác vẫn tồn tại, GC/API lỗi, finalizer | Kiểm tra toàn bộ ownerRefs, scope, events và component health |
| Xóa Service không xóa Pod | Service trỏ Pod qua selector chứ không sở hữu Pod | Đây là hành vi bình thường; xóa/scale workload owner nếu cần |
| Xóa StatefulSet nhưng PVC còn | Chính sách retention PVC, PV reclaim và ownerRefs | Kiểm tra cấu hình và dữ liệu trước khi xóa thủ công |
| Namespace mắc `Terminating` | Finalizer, tài nguyên chưa dọn, API discovery/extension lỗi | Kiểm tra conditions của namespace và từng finalizer |
| CR của operator xóa nhưng external resource còn | Finalizer/controller của operator có hoàn tất cleanup? | Đọc runbook và log operator, cân nhắc khôi phục controller |

### 9.3. Một lỗi có thể bị hiểu nhầm

Giả sử deployment mong muốn `replicas: 3`. Bạn xóa một Pod đang `CrashLoopBackOff` nhưng Pod mới cũng crash. ReplicaSet controller đang làm đúng việc của nó: giữ ba Pod. GC **không** có nhiệm vụ sửa lỗi ứng dụng. Cần xem `kubectl logs`, container config, probes, image, dependencies và node environment thay vì tắt GC hoặc xóa owner.

Ngược lại, bạn xóa Deployment bằng `--cascade=background`, thấy ReplicaSet còn trong vài giây và nghĩ controller đã “tạo lại” nó. Rất có thể GC chưa dọn xong. Đối chiếu UID, `deletionTimestamp`, ownerReferences và kiểm tra xem có GitOps/operator đang tạo lại Deployment hay không.

## 10. Vận hành an toàn với RBAC, GitOps và controller tùy biến

### 10.1. Chỉnh đúng nguồn trạng thái mong muốn

Nếu Deployment do GitOps quản lý, thao tác `kubectl delete` hoặc `scale` trực tiếp có thể bị GitOps controller điều hòa và tạo lại. Khi đó, vấn đề không nằm ở GC mà ở **vòng điều khiển cấp cao hơn**.

Nguyên tắc:

1. Xác định **nguồn cấu hình chính** (Git, Helm release, operator CR, tài nguyên Kubernetes).
2. Xác định **owner reference thực tế** trên từng đối tượng, không suy luận từ naming convention.
3. Thay đổi từ tài nguyên cấp trên hoặc quy trình GitOps phù hợp.
4. Khi cần dọn một nhóm đối tượng, ghi rõ cascade policy, phạm vi namespace và ảnh hưởng tới dữ liệu.
5. Dùng lệnh đọc trước, kiểm tra kết quả sau, không mặc định xóa hoàn tất khi client trả về thành công.

### 10.2. Phân quyền metadata và thao tác xóa

Quyền `delete`, `patch`, `update` với workloads là quyền có thể thay đổi vòng đời tài nguyên. Quyền sửa `ownerReferences` hoặc finalizer còn có thể làm thay đổi hành vi garbage collection. Cần:

- Giới hạn quyền RBAC theo namespace, resource và tác vụ vận hành.
- Kiểm tra admission policies nếu cluster bảo vệ thao tác sửa metadata nhạy cảm.
- Tránh tự thêm owner reference giữa các namespace/cluster-scoped resource.
- Cẩn trọng với các automation gắn ownerReferences vì chúng phải xử lý đúng UID khi tái tạo owner.
- Đối với operator tùy biến, thiết kế finalizer có khả năng chạy lại, xử lý lỗi tạm thời, và có đường khôi phục khi controller không hoạt động.

### 10.3. Không lạm dụng force delete

Các lệnh ép xóa, xóa finalizer hoặc xóa tài nguyên qua thao tác trực tiếp lên storage backend có thể khiến API và trạng thái thực tế lệch nhau. Đặc biệt với stateful workload, việc bỏ qua cơ chế detach/mount có thể dẫn đến lỗi dữ liệu.

Trước hành động mang tính phá hủy, xác minh **ai là owner, object nào là dependent, policy nào đang áp dụng, finalizer nào chưa xong và dữ liệu nào phải được giữ**.

## 11. Các tình huống tự kiểm tra

**Tình huống 1: Xóa Service làm Pod biến mất?**  
Không phải hành vi mặc định. Service dùng selector để tập hợp endpoint, không sở hữu Pod chỉ vì nhãn trùng. Nếu Pod cũng biến mất, kiểm tra thao tác khác hoặc controller cấp trên.

**Tình huống 2: Xóa Deployment bằng `--cascade=orphan` thì Pod có bị xóa không?**  
Thông thường không theo cascade của Deployment: ReplicaSet bị bỏ owner reference tới Deployment nhưng vẫn sở hữu Pod. ReplicaSet có thể tiếp tục duy trì replica cho đến khi nó bị xóa, scale hoặc được controller khác nhận quản lý.

**Tình huống 3: Có thể tạo ownerReference từ ConfigMap namespace A tới Deployment namespace B để tự động xóa không?**  
Không. Quan hệ owner giữa hai đối tượng namespaced phải ở cùng namespace; cần thiết kế workflow quản lý vòng đời đa namespace bằng công cụ/controller phù hợp.

**Tình huống 4: Tại sao owner ở trạng thái Terminating dù đã yêu cầu foreground deletion từ lâu?**  
Có thể dependent `blockOwnerDeletion: true` vẫn chưa được xóa, dependent có finalizer riêng, GC không xử lý kịp, hoặc API/controller có vấn đề. Cần kiểm tra `deletionTimestamp`, finalizers, ownerRefs và events/log.

**Tình huống 5: Tạo Deployment mới trùng tên owner cũ có tự “cứu” các owner reference cũ không?**  
Không chỉ bằng trùng tên, vì UID thay đổi. Tuy nhiên controller mới có thể adopt đối tượng orphan phù hợp, theo điều kiện và kiểm tra riêng của controller.

**Tình huống 6: Vì sao xóa Pod đang dùng PVC không làm PVC biến mất?**  
PVC không tự là dependent của Pod chỉ vì được mount. Việc xóa PVC chịu quy tắc ownership, retention và storage riêng, đặc biệt với StatefulSet và CSI.

## 12. Những điểm cần nhớ

~~~text
ownerReferences (UID, kind, name, scope)
    → mô tả quan hệ owner / dependent
    → garbage collector dùng để dọn hoặc orphan dependent

deletionPropagation
    ├── background: owner biến mất, dependent được dọn sau
    ├── foreground: owner chờ các dependent chặn hoàn thành
    └── orphan: bỏ liên kết owner, giữ dependent

finalizers
    → giữ object ở trạng thái đang xóa cho đến khi cleanup hoàn tất

reconciliation
    → khi owner/controller còn hoạt động, duy trì desired state
    → có thể tạo lại Pod đã bị xóa để đủ replica
~~~

**Owner reference là quan hệ vòng đời giữa các đối tượng API; garbage collector áp dụng quan hệ này khi dọn tài nguyên, còn controller điều hòa trạng thái mong muốn.** Đọc đúng UID, namespace, `ownerReferences`, `deletionTimestamp` và `finalizers` giúp bạn tránh xóa nhầm hoặc bỏ sót tài nguyên, triển khai và khắc phục sự cố workload Kubernetes theo cách có thể giải thích và kiểm chứng.

### Tài liệu tham khảo chính thức

- [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/) — owner reference, giới hạn phạm vi và quan hệ dependent.
- [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/) — chức năng garbage collector và cascading deletion.
- [Use Cascading Deletion in a Cluster](https://kubernetes.io/docs/tasks/administer-cluster/use-cascading-deletion/) — thao tác foreground, background và orphan.
- [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/) — cơ chế trì hoãn xóa để hoàn tất cleanup.
- [Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — cách Deployment quản lý ReplicaSet và Pod.
