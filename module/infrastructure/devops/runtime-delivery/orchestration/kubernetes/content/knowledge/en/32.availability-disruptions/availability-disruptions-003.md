# PodDisruptionBudget với minAvailable hoặc maxUnavailable

Khi bảo trì một node Kubernetes, thao tác `kubectl drain` có thể cần đưa nhiều Pod ra khỏi node cùng lúc. Nếu tất cả replica của một ứng dụng bị đưa xuống trước khi replica thay thế sẵn sàng, dịch vụ có thể gián đoạn dù Deployment vẫn khai báo `replicas: 3`. **PodDisruptionBudget (PDB)** là tài nguyên Kubernetes giúp giới hạn số Pod khỏe mạnh có thể bị gián đoạn bởi những thao tác *tự nguyện* sử dụng **Eviction API**, chẳng hạn drain node để bảo trì.

Bài thuộc chương **Khả dụng và gián đoạn** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung kết nối trạng thái mong muốn của Deployment/StatefulSet, tình trạng Ready của Pod, scheduling, rolling update và các thao tác bảo trì an toàn. Hai cấu hình quan trọng nhất là `minAvailable` và `maxUnavailable`: chúng khác nhau về cách biểu đạt ngân sách khả dụng, đặc biệt khi số replica thay đổi hoặc phần trăm được làm tròn.

## 1. Sau bài học, bạn làm được gì?

- Giải thích PDB bảo vệ **loại gián đoạn nào**, những trường hợp PDB **không** bảo vệ và vì sao PDB không tự sinh Pod mới.
- Tính `desiredHealthy` và `disruptionsAllowed` từ số Pod mong muốn, số Pod Ready, `minAvailable` hoặc `maxUnavailable`.
- Quyết định khi nào dùng giá trị tuyệt đối, khi nào dùng phần trăm và cách xử lý trường hợp một replica.
- Viết PDB `policy/v1` có selector đúng, kiểm tra status và dự đoán phản ứng của `kubectl drain`.
- Phân biệt PDB `maxUnavailable` với tham số `Deployment.spec.strategy.rollingUpdate.maxUnavailable`.
- Chẩn đoán node drain bị chặn, Pod không Ready, cấu hình selector sai hoặc ngân sách thiếu thực tế; xử lý có bằng chứng và kiểm tra sau bảo trì.

## 2. PDB nằm ở đâu trong cơ chế điều phối Kubernetes?

Deployment/StatefulSet duy trì số replica theo trạng thái mong muốn; scheduler tìm node phù hợp; kubelet chạy container và đánh dấu Pod Ready khi các điều kiện liên quan được đáp ứng. PDB **không thay thế** các thành phần này. Nó đặt một ràng buộc khi một tác nhân yêu cầu **evict Pod thông qua Eviction API**.

```mermaid
flowchart TD
    M["Quản trị viên / công cụ bảo trì"] --> DR["kubectl drain: cordon node"]
    DR --> EV["Gửi yêu cầu Eviction API"]
    EV --> PDB{"PDB có cho phép eviction?"}
    PDB -->|"Có ngân sách"| DEL["API chấp nhận eviction; Pod bắt đầu kết thúc"]
    PDB -->|"Không đủ ngân sách"| DEN["Từ chối eviction; công cụ chờ/thử lại"]
    DEL --> CTRL["Controller khôi phục số replica mong muốn"]
    CTRL --> SCHED["Scheduler tìm node đủ điều kiện"]
    SCHED --> READY["Pod thay thế khởi động và Ready"]
    READY --> EV
```

Trong thực tế, Pod bị evict có thời gian kết thúc theo `terminationGracePeriodSeconds`; controller có thể tạo Pod thay thế trong khi Pod cũ đang kết thúc. Việc Pod mới Ready phụ thuộc tài nguyên, volume, taint/toleration, image, cấu hình và chính ứng dụng. PDB chỉ quyết định có cho phép thêm eviction hay không tại một thời điểm, **không hứa sẽ có chỗ để lên lịch**.

### 2.1. Gián đoạn tự nguyện và không tự nguyện

| Tình huống | PDB có tác dụng như thế nào? |
| --- | --- |
| `kubectl drain` node theo mặc định dùng Eviction API | **Có**: drain có thể bị từ chối/tạm dừng nếu eviction làm vi phạm PDB. |
| Công cụ nâng cấp/bảo trì node sử dụng Eviction API | **Có**: áp dụng cùng nguyên tắc ngân sách. |
| Gửi yêu cầu trực tiếp tới Eviction API | **Có**: API kiểm tra PDB phù hợp. |
| Node đột ngột mất nguồn, lỗi phần cứng hoặc mất kết nối | **Không ngăn được**: đây là gián đoạn không tự nguyện. |
| Container crash, Pod OOMKilled hoặc readiness thất bại | **Không ngăn được** sự cố; việc mất Pod Ready sẽ làm ngân sách eviction còn lại giảm. |
| `kubectl delete pod` trực tiếp | **Không được bảo vệ bởi cơ chế PDB qua Eviction API**; xóa trực tiếp có thể vượt ngân sách. |
| Deployment rolling update hoặc thay đổi số replica | **Không bị PDB trực tiếp giới hạn** theo cách Eviction API; controller dùng các quy tắc rollout/scale riêng. |
| Force deletion, một số thao tác bỏ qua eviction, hoặc node bị mất | Có thể vượt cơ chế bảo vệ của PDB; cần quy trình vận hành riêng. |

PDB giúp giảm rủi ro **gián đoạn do bảo trì có kiểm soát**. Nó không phải SLA, không bảo đảm phân bố replica trên nhiều node/zone và không bù được một ứng dụng chỉ có một replica.

### 2.2. Vì sao trạng thái Ready quan trọng?

Kubernetes xác định Pod “khỏe” trong tính toán PDB dựa vào điều kiện **`Ready=True`**; Pod chỉ có phase `Running` chưa đủ. Ví dụ 4 replica được tạo nhưng chỉ 2 Pod Ready, thì `currentHealthy` thường là 2, không phải 4.

Readiness có thể giảm do container chưa khởi động xong, probe thất bại, mất kết nối dependency hoặc Pod đang kết thúc. Khi ngân sách không còn, drain bị chặn có thể là **hành vi an toàn đúng**, phản ánh ứng dụng đang thiếu khả dụng, không nhất thiết là lỗi của drain.

## 3. Hai cách khai báo ngân sách

Trong `PodDisruptionBudget.spec`, khai báo **một trong hai** trường:

- `minAvailable`: số lượng tối thiểu Pod khỏe mạnh cần còn lại.
- `maxUnavailable`: số lượng Pod tối đa được phép không khả dụng so với tổng số replica mong muốn.

**Không khai báo đồng thời** `minAvailable` và `maxUnavailable` trong cùng một PDB.

### 3.1. `minAvailable`: giữ lại ít nhất bao nhiêu Pod Ready?

Ví dụ một ứng dụng có 4 Pod Ready, PDB quy định:

```yaml
spec:
  minAvailable: 3
```

Hệ thống cần giữ **ít nhất 3 Pod khỏe mạnh**. Khi cả 4 Ready, có thể cho phép gián đoạn 1 Pod. Sau khi một Pod được evict và số Ready giảm còn 3, ngân sách còn 0 cho tới khi ứng dụng có thêm Pod Ready.

`minAvailable` có thể là số nguyên tuyệt đối, hoặc chuỗi phần trăm như `"75%"`:

```yaml
spec:
  minAvailable: "75%"
```

Giá trị phần trăm được tính trên số Pod mong muốn được suy ra từ workload controller phù hợp và **làm tròn lên**. Với 7 replica, `minAvailable: "75%"` yêu cầu `ceil(7 × 0,75) = 6` Pod khỏe; nếu cả 7 Ready thì cho phép một gián đoạn.

Giá trị tuyệt đối hữu ích khi hệ thống thật sự cần một ngưỡng năng lực cố định, ví dụ luôn giữ ít nhất 3 replica phục vụ. Cần đặc biệt chú ý khi HPA hoặc người vận hành scale xuống dưới ngưỡng đó: PDB không ngăn việc scale down, nhưng có thể khiến những lần eviction sau bị chặn liên tục.

### 3.2. `maxUnavailable`: tối đa bao nhiêu Pod được mất?

Ví dụ 4 replica, PDB:

```yaml
spec:
  maxUnavailable: 1
```

Ngân sách cho phép tối đa **1 Pod không khỏe** so với số replica mong muốn. Khi cả 4 Ready, có thể evict 1. Khi còn 3 Ready, ngân sách eviction bằng 0.

Tương tự, giá trị có thể là phần trăm:

```yaml
spec:
  maxUnavailable: "25%"
```

Với 7 replica, số Pod tối đa không khả dụng được làm tròn **lên**: `ceil(7 × 0,25) = 2`. Vì vậy số Pod cần giữ khỏe mạnh là `7 - 2 = 5`, tức có thể mất đến 2 Pod khi cả 7 đang Ready. Làm tròn lên của `maxUnavailable` có thể cho phép tỷ lệ gián đoạn thực tế **lớn hơn** con số phần trăm được viết trong manifest ở workload nhỏ.

Để dùng `maxUnavailable`, các Pod được chọn cần thuộc workload controller có quy mô mong muốn xác định được qua `scale` subresource; Deployment và StatefulSet là những ví dụ phổ biến. Với nhóm Pod không do controller phù hợp quản lý, `minAvailable` dạng số tuyệt đối thường dễ dự đoán hơn.

### 3.3. Công thức tính để hiểu status

Đặt:

- `N` = `expectedPods`, tổng số Pod mong muốn của các controller liên quan mà PDB có thể xác định.
- `H` = `currentHealthy`, số Pod Ready hiện tại được PDB tính là khỏe.
- `D` = `desiredHealthy`, số Pod khỏe tối thiểu cần giữ sau khi tính ngân sách.

Khi dùng `minAvailable: m` dạng số nguyên:

```text
D = m
```

Khi dùng `minAvailable: "p%"`:

```text
D = ceil(N × p / 100)
```

Khi dùng `maxUnavailable: u` dạng số nguyên:

```text
D = N - u
```

Khi dùng `maxUnavailable: "p%"`:

```text
D = N - ceil(N × p / 100)
```

Trong điều kiện bình thường, không có eviction đang xử lý, số lần gián đoạn còn được phép gần với:

```text
disruptionsAllowed = max(H - D, 0)
```

Đây là mô hình tư duy để tính ngân sách. Bộ điều khiển PDB còn tính đến Pod đang bị gián đoạn/đã được cấp quyền eviction, tình trạng xóa Pod và trạng thái đồng bộ; **`.status.disruptionsAllowed` thực tế là nguồn cần đọc trước khi thực hiện bảo trì**, không thay thế bằng phép tính thủ công nếu status chưa đồng bộ.

### 3.4. Bảng so sánh bằng số

Giả sử mọi replica đều Ready lúc đầu và chưa có eviction đang tiến hành:

| Replicas mong muốn | PDB | `desiredHealthy` | Gián đoạn có thể cho phép | Diễn giải |
| ---: | --- | ---: | ---: | --- |
| 4 | `minAvailable: 3` | 3 | 1 | Luôn giữ ít nhất 3 Pod khỏe. |
| 4 | `maxUnavailable: 1` | 3 | 1 | Cho phép 1 Pod không khỏe. |
| 7 | `minAvailable: "75%"` | 6 | 1 | `ceil(5,25) = 6`. |
| 7 | `maxUnavailable: "25%"` | 5 | 2 | `ceil(1,75) = 2` được phép không khả dụng. |
| 3 | `minAvailable: 2` | 2 | 1 | Một Pod có thể bị evict. |
| 1 | `minAvailable: 1` | 1 | 0 | Không thể evict Pod duy nhất khi cần giữ 1 khỏe. |
| 1 | `maxUnavailable: 1` | 0 | 1 | **Cho phép evict Pod duy nhất**, có thể làm dịch vụ ngừng phục vụ. |
| 1 | `maxUnavailable: "30%"` | 0 | 1 | `ceil(0,3) = 1`; phần trăm nhỏ vẫn có thể cho phép gián đoạn toàn bộ. |

**Không thể coi `minAvailable: "75%"` và `maxUnavailable: "25%"` là hai cách viết luôn tương đương.** Với 7 Pod, chúng cho kết quả khác nhau vì cả hai phép tính phần trăm đều làm tròn lên.

## 4. Cấu trúc PDB và điều kiện để chọn đúng Pod

Một PDB thường có dạng:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: demo
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: web
```

Giải thích:

| Trường | Tác dụng |
| --- | --- |
| `apiVersion: policy/v1` | API PDB ổn định trong Kubernetes hiện đại. |
| `metadata.namespace` | PDB có phạm vi **namespace**; nó không bảo vệ các Pod ở namespace khác. |
| `spec.selector` | Chọn các Pod mà PDB áp dụng, thường khớp label trong template Deployment/StatefulSet. |
| `spec.minAvailable` | Đặt ngưỡng số Pod Ready tối thiểu; chỉ dùng một trong hai trường ngân sách. |
| `spec.maxUnavailable` | Phương án thay thế theo số lượng/tỷ lệ Pod cho phép không khả dụng. |
| `spec.unhealthyPodEvictionPolicy` | Tùy chọn điều chỉnh hành vi eviction của Pod `Running` nhưng chưa Ready; sẽ phân tích ở phần sau. |

**Cảnh báo về selector:** với `policy/v1`, một selector rỗng `selector: {}` có thể chọn **tất cả Pod trong namespace**, gây ảnh hưởng ngoài ý muốn; selector `null`/không chọn đối tượng có ý nghĩa khác. Hãy dùng selector label cụ thể và kiểm tra Pod thực sự được chọn. Đừng dùng một label chung quá rộng, chẳng hạn `app: backend`, khi nhiều workload độc lập chia sẻ nhãn đó.

Ngoài ra, các PDB chồng lấn selector trên cùng Pod có thể khiến eviction không xử lý được như mong muốn. Thiết kế mỗi nhóm replica có ngân sách rõ ràng, tránh để một Pod thuộc nhiều PDB. Đặt cùng nhãn giữa Deployment và PDB chỉ có ý nghĩa khi số replica ấy thật sự là nhóm khả dụng cần bảo vệ.

## 5. Ví dụ đầy đủ: Deployment, Service và PDB

Giả sử một API web có 4 replica, cần giữ ít nhất 3 replica Ready khi bảo trì node. Dưới đây là manifest minh họa cho namespace `demo` **đã tồn tại**. Image `nginx:stable` thuận tiện cho lab; trong hệ thống production nên pin phiên bản/digest và dùng readiness endpoint thực sự của ứng dụng.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
spec:
  replicas: 4
  selector:
    matchLabels:
      app: web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: demo
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: web
```

Khi cả 4 Pod Ready, `web-pdb` thường cho phép 1 eviction. Trong một lần drain, kubelet kết thúc Pod cũ và Deployment tạo Pod thay thế theo trạng thái mong muốn. Khi số Pod Ready xuống còn 3, PDB không cho phép eviction tiếp theo cho đến khi một Pod mới Ready.

Phương án **thay thế** nếu muốn biểu đạt ngân sách theo số Pod được phép không khả dụng:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: demo
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: web
```

Hai manifest PDB trên dùng cùng tên và là **hai cách cấu hình lựa chọn**, không áp dụng cùng lúc như hai PDB khác nhau. Với 4 replica, chúng thường cho kết quả ngân sách tương đương. Khi scale lên 6 replica, `minAvailable: 3` có thể cho phép tới 3 Pod không Ready, còn `maxUnavailable: 1` vẫn chỉ cho phép 1. Khi scale xuống 2, `minAvailable: 3` trở thành ngưỡng không đạt được trong trạng thái ổn định, làm mọi eviction tiếp theo bị chặn, còn `maxUnavailable: 1` tính theo quy mô 2 replica.

**Lưu ý:** `Deployment.strategy.rollingUpdate.maxUnavailable: 1` ở đây là cấu hình riêng cho quá trình rollout của Deployment. Việc tình cờ cùng giá trị với PDB **không làm hai cơ chế thay thế nhau**.

## 6. Quan sát ngân sách trên cluster

Trước khi drain node hoặc thay đổi cấu hình PDB, thu thập thông tin **read-only**:

```bash
kubectl get deployment web -n demo -o wide
kubectl get pods -n demo -l app=web -o wide
kubectl get pdb -n demo
kubectl describe pdb web-pdb -n demo
kubectl get pdb web-pdb -n demo -o yaml
kubectl get events -n demo --sort-by=.metadata.creationTimestamp
```

Các trường thường có trong `status` của PDB:

```yaml
status:
  observedGeneration: 1
  expectedPods: 4
  desiredHealthy: 3
  currentHealthy: 4
  disruptionsAllowed: 1
```

Đây là **giá trị minh họa**, không phải đầu ra từ cluster thực. Trong YAML thật, mỗi khóa chỉ xuất hiện một lần; thứ tự và các trường khác có thể thay đổi theo phiên bản API/đối tượng.

| Trường | Cách hiểu trong ví dụ |
| --- | --- |
| `status.expectedPods` | Controller mong muốn tổng cộng 4 replica phù hợp. |
| `status.desiredHealthy` | Ngân sách yêu cầu có ít nhất 3 Pod khỏe. |
| `status.currentHealthy` | Có 4 Pod hiện Ready và được tính khỏe. |
| `status.disruptionsAllowed` | Hiện còn có thể cho phép 1 disruption nữa. |
| `status.observedGeneration` | Phiên bản cấu hình PDB gần nhất đã được controller xử lý. |
| `status.conditions` | Ví dụ condition `DisruptionAllowed` kèm `status`, `reason` và `message` giải thích vì sao có/không còn ngân sách. |
| `status.disruptedPods` | Thông tin các Pod có eviction đã được xử lý nhưng đang trong khoảng theo dõi, nếu có. |

Nếu `status.observedGeneration` thấp hơn `metadata.generation`, status có thể chưa phản ánh chỉnh sửa mới nhất. Nếu không thấy `disruptionsAllowed` như dự đoán, kiểm tra selector, số replica mong muốn, Pod Ready, các eviction đang diễn ra và trạng thái điều khiển. Đừng tự sửa `status`: đây là phần do controller duy trì.

### 6.1. Phân biệt cột PDB và Pod

`kubectl get pdb -n demo` thường hiển thị ngân sách `MIN AVAILABLE` hoặc `MAX UNAVAILABLE` và cột `ALLOWED DISRUPTIONS`. Cột này là số **eviction còn được phép theo PDB**, không phải số replica đang chạy. Quan sát thêm:

```bash
kubectl get deploy web -n demo
kubectl get pod -n demo -l app=web -w
kubectl describe pod POD_NAME -n demo
kubectl describe pdb web-pdb -n demo
```

Thay `POD_NAME` bằng một Pod thực tế. Từ `describe pod`, xem `Ready`, readiness probe, Events, Pod đang terminating và khả năng scheduling. Nếu Pods chưa Ready, số replica `AVAILABLE` của Deployment có thể thấp hơn `READY` trong một số tình huống vì `minReadySeconds`; cần đọc từng trường trong ngữ cảnh.

## 7. Vì sao `kubectl drain` bị chặn?

Khi bảo trì, lệnh phổ biến:

```bash
kubectl drain NODE_NAME --ignore-daemonsets --timeout=10m
```

Lệnh này tác động đến cluster: đánh dấu node không thể lập lịch Pod mới và cố gắng loại các Pod thích hợp bằng eviction. Chỉ chạy sau khi đã kiểm tra đúng node và lập kế hoạch bảo trì. Tùy Pod có dữ liệu cục bộ, Pod không do controller quản lý hoặc các điều kiện khác, drain còn có thể yêu cầu xử lý riêng; không thêm `--force` hay `--delete-emptydir-data` một cách máy móc.

Lỗi điển hình:

```text
Cannot evict pod as it would violate the pod's disruption budget
```

Ý nghĩa: API Server chưa cho phép eviction vì ngân sách của PDB liên quan không đáp ứng. Công cụ drain thường thử lại; nếu không có Pod thay thế nào trở thành Ready, drain có thể chờ đến timeout hoặc bị chặn kéo dài.

### 7.1. Một chu kỳ drain an toàn với 4 replica

Giả sử 4 Pod Ready được trải đều trên các node và `minAvailable: 3`:

| Mốc | Pod Ready | `disruptionsAllowed` dự kiến | Điều gì xảy ra |
| --- | ---: | ---: | --- |
| Ban đầu | 4 | 1 | Có thể chấp nhận một eviction. |
| Sau khi cho phép evict Pod A, trước khi Pod mới Ready | 3 | 0 | Eviction Pod B bị chặn. |
| Pod thay thế của A đã Ready | 4 | 1 | Có thể tiếp tục evict một Pod. |
| Pod khác bị lỗi readiness, còn 2 Ready | 2 | 0 | Không có ngân sách; cần xử lý tình trạng không khỏe trước. |

Trong một thời điểm cụ thể, controller có thể ghi nhận một Pod đang bị disruption, vì vậy `disruptionsAllowed` giảm ngay khi eviction được chấp thuận, kể cả trước khi nhìn thấy Pod giảm Ready. Bảng trên mô tả trạng thái ổn định để dễ hình dung, không phải lịch cập nhật chính xác đến từng mili giây.

### 7.2. Vì sao chờ mãi mà ngân sách không tăng?

Thứ tự điều tra:

1. **Đếm replica thật sự Ready:** `kubectl get pods -n NS -l app=...`, `kubectl get deployment/statefulset`, `describe pod`. Nếu thiếu Pod Ready, tìm lỗi readiness/CrashLoopBackOff, image, volume, cấu hình hoặc tài nguyên.
2. **Xem Pod thay thế Pending ở đâu:** `kubectl describe pod` cho biết `FailedScheduling`, thiếu CPU/RAM, taint/toleration, node affinity, topology/anti-affinity hoặc volume zone.
3. **Kiểm tra node còn capacity:** `kubectl get nodes`, `kubectl describe node NODE_NAME`; node đã cordon không nhận Pod mới. Nếu mọi node phù hợp đều bị cordon, có thể không có nơi chạy Pod thay thế.
4. **Kiểm tra PDB:** selector có đúng workload không? `desiredHealthy` có lớn hơn số replica hiện mong muốn? Có eviction đang dở, controller chưa đồng bộ hay nhiều PDB chồng lấn?
5. **Xem controller HPA/rollout:** workload có đang scale down, rolling update, thay revision hoặc bị giới hạn replica/tài nguyên không?

Một PDB quá nghiêm ngặt có thể giữ lại Pod đang chạy nhưng làm kế hoạch bảo trì không tiến triển. Điều này không nhất thiết là lý do chính đáng để xóa PDB: trước hết nên khôi phục Pod Ready hoặc bổ sung node/replica nếu mục tiêu là giữ dịch vụ liên tục.

## 8. PDB và rolling update: hai `maxUnavailable` khác nhau

Đây là nhầm lẫn phổ biến trong vận hành.

| Tiêu chí | PDB `spec.maxUnavailable` | Deployment `strategy.rollingUpdate.maxUnavailable` |
| --- | --- | --- |
| Đối tượng | `PodDisruptionBudget` (`policy/v1`). | `Deployment` (`apps/v1`). |
| Phạm vi | Pod do selector PDB chọn trong namespace. | Pod thuộc Deployment đang rollout. |
| Được áp dụng khi | Có yêu cầu eviction qua Eviction API, như drain. | Deployment controller thay replica cũ bằng replica mới trong rolling update. |
| Dựa trên | Số replica mong muốn và Pod Ready của workload được bảo vệ. | Số replica mong muốn, tính khả dụng trong quá trình rollout, kết hợp `maxSurge` và các điều kiện rollout. |
| Có tự ngăn rolling update không? | Không điều khiển trực tiếp hoạt động rolling update. | Có, đây là ngưỡng của chính chiến lược rollout. |
| Có điều khiển drain không? | Có, nếu drain đi qua Eviction API. | Không trực tiếp. |

Nếu Deployment đang rollout khiến nhiều Pod chưa Ready, PDB có thể báo `disruptionsAllowed: 0` và chặn drain **trong cùng thời gian**. Đây là tương tác gián tiếp: rollout làm giảm `currentHealthy`, không phải vì PDB kiểm soát từng bước của rollout.

Khi triển khai phiên bản mới, hãy kiểm tra readiness, `maxSurge`, `maxUnavailable` của Deployment và năng lực cluster. Khi bảo trì node, kiểm tra PDB và Pod Ready. Không coi việc `kubectl rollout status` thành công là bằng chứng rằng có thể drain mọi node ngay lập tức.

## 9. Những góc cạnh dễ gây gián đoạn

### 9.1. Chỉ có một replica

Với `replicas: 1`:

- `minAvailable: 1` hoặc `minAvailable: "100%"` cho phép **0 eviction** khi Pod duy nhất Ready, dẫn tới không drain được node nếu không thay đổi điều kiện.
- `maxUnavailable: 1` cho phép evict Pod duy nhất: đơn giản cho bảo trì nhưng dịch vụ có thể ngừng cho đến khi Pod thay thế Ready.
- `maxUnavailable: "30%"` cũng có thể cho phép 1 eviction vì phần trăm được làm tròn lên.

Không có cấu hình PDB nào tự biến một replica thành dịch vụ luôn sẵn sàng trong lúc Pod bị kết thúc. Nếu yêu cầu không gián đoạn, cần thiết kế ứng dụng có nhiều replica có thể phục vụ đồng thời, đủ capacity và lập lịch phân tán.

### 9.2. Scale thay đổi: HPA hoặc người vận hành

`minAvailable: 3` gắn với ngưỡng **cố định**. Với 6 replica Ready, về lý thuyết có thể cho phép 3 eviction; với 2 replica mong muốn, ngưỡng 3 không đạt được nên ngân sách là 0. PDB không chặn HPA/controller giảm replica xuống 2.

`maxUnavailable: 1` giữ ngân sách theo số replica hiện mong muốn. `maxUnavailable: "25%"` thay đổi theo quy mô nhưng có hiệu ứng làm tròn tại các số nhỏ. Khi dùng HPA, cần mô phỏng cả `minReplicas`, `maxReplicas` và quy mô thường gặp, không chỉ tính với số Pod hiện có.

### 9.3. Nhiều Pod Ready nhưng cùng nằm trên một node

PDB có thể cho phép một eviction mà vẫn không đủ khả dụng nếu cả cụm node/zone gặp sự cố không tự nguyện. PDB **không bảo đảm phân bố replica**. Kết hợp với `topologySpreadConstraints` hoặc pod anti-affinity phù hợp, replica đủ số lượng, tài nguyên dự phòng và chiến lược rollout để giảm sự cố đồng thời.

### 9.4. Workload có trạng thái và volume

Với StatefulSet dùng PersistentVolume, Pod thay thế có thể chờ volume detach/attach hoặc node đúng zone, làm `disruptionsAllowed` chưa phục hồi. PDB không rút ngắn thời gian attach, không khôi phục dữ liệu và không bảo đảm quorum của database. Ví dụ một hệ lưu trữ phân tán có 3 thành viên cần quorum 2 có thể chọn `minAvailable: 2` như một lớp bảo vệ, nhưng thiết kế bầu leader, replication, fencing và độ trễ phục hồi phải được xem xét riêng.

### 9.5. PDB không thay thế graceful shutdown

Khi eviction được chấp nhận, ứng dụng vẫn cần xử lý tín hiệu kết thúc, đóng kết nối, flush dữ liệu phù hợp, giải quyết request đang xử lý và có `terminationGracePeriodSeconds` thực tế. Readiness chuyển sang NotReady để dừng nhận traffic mới cũng cần phối hợp với độ trễ cập nhật endpoint và load balancer. PDB kiểm soát **số lượng** Pod được gián đoạn qua eviction, không điều khiển chất lượng shutdown.

### 9.6. Selector rỗng hoặc overlap

Một PDB với `selector: {}` trong `policy/v1` có thể bảo vệ ngoài ý muốn toàn bộ Pod cùng namespace. Nếu hai PDB chọn chung Pod, quá trình eviction có thể bị từ chối do không xác định được ngân sách phù hợp. Kiểm tra chính xác `spec.selector` và tập Pod matching trước khi áp dụng trên namespace đông workload.

## 10. Xử lý Pod không khỏe khi drain: `unhealthyPodEvictionPolicy`

Một tình huống khó: Pod bị kẹt ở `Running` nhưng `Ready=False`, trong khi PDB đã hết ngân sách. Để không khiến drain mắc kẹt bởi một Pod hỏng khó phục hồi, PDB hỗ trợ `spec.unhealthyPodEvictionPolicy` trên các phiên bản Kubernetes có tính năng này.

| Giá trị | Hành vi với Pod `Running` nhưng không Ready |
| --- | --- |
| `IfHealthyBudget` (mặc định) | Chỉ cho phép evict Pod không khỏe khi ứng dụng được bảo vệ **không đang bị gián đoạn**, thường được xác định qua `currentHealthy >= desiredHealthy`. |
| `AlwaysAllow` | Cho phép evict Pod không khỏe kể cả khi ngân sách PDB đã hết. Các Pod khỏe vẫn chịu quy tắc PDB thông thường. |

Ví dụ cấu hình:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: demo
spec:
  minAvailable: 3
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: web
```

`AlwaysAllow` hữu ích khi một Pod đã không phục vụ được và cần được giải phóng khỏi node để tiếp tục bảo trì. Tuy nhiên, **không dùng nó để che lỗi readiness hoặc thiếu capacity**; nếu tất cả Pod đều không khỏe thì dịch vụ vốn đã gặp sự cố. Cần quan sát hệ thống và quyết định chính sách theo yêu cầu vận hành. Đối với cluster đời cũ, xác minh trường này được API Server hỗ trợ trước khi triển khai.

## 11. Quy trình bảo trì node có kiểm soát

### Trước khi drain

1. Xác định node, workload trọng yếu và namespace liên quan; ghi lại trạng thái số replica Ready, PDB và Service endpoints.
2. Đọc `disruptionsAllowed` của từng PDB bảo vệ các Pod trên node. Nếu là 0, tìm nguyên nhân và kế hoạch khôi phục trước khi drain.
3. Xác nhận các node còn lại có đủ CPU/memory, volume placement, affinity/toleration và quota để nhận Pod thay thế.
4. Tránh bảo trì đồng thời nhiều node đang chứa replica của cùng một dịch vụ khi ngân sách/capacity không đáp ứng.
5. Chuẩn bị phương án khôi phục/hoàn tác, theo dõi error rate, latency và thời gian Pod trở lại Ready.

Các lệnh kiểm tra:

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide --field-selector spec.nodeName=NODE_NAME
kubectl get pdb -A
kubectl describe node NODE_NAME
kubectl get deployments,statefulsets -n demo
kubectl get pods -n demo -o wide
```

### Trong khi drain

Sau khi được chấp thuận thay đổi và đã kiểm tra đúng node:

```bash
kubectl drain NODE_NAME --ignore-daemonsets --timeout=10m
```

Ở terminal khác:

```bash
kubectl get pods -n demo -l app=web -w
kubectl get pdb web-pdb -n demo -w
kubectl get events -n demo --sort-by=.metadata.creationTimestamp
```

Nếu gặp lỗi PDB, đọc `kubectl describe pdb` và trạng thái Pod; không tự động chuyển sang `kubectl delete pod --force` hoặc thay cấu hình PDB mà không tính ảnh hưởng. Nếu Pod Pending, cần sửa capacity/scheduling/volume hoặc trì hoãn bảo trì.

### Sau khi bảo trì

Chỉ khi node có thể nhận workload trở lại và các điều kiện hạ tầng đã được xác nhận:

```bash
kubectl uncordon NODE_NAME
kubectl get node NODE_NAME
kubectl get pods -n demo -l app=web -o wide
kubectl get pdb web-pdb -n demo -o yaml
```

Kiểm tra Pod Ready đạt mức mục tiêu, PDB có lại ngân sách thích hợp, ứng dụng trả request qua Service/Ingress/Gateway, không xuất hiện restart hoặc tăng lỗi bất thường. `uncordon` cho phép node nhận Pod mới nhưng không chứng minh node hay ứng dụng đã phục hồi; xác nhận từ metrics và request thực tế.

## 12. Bài thực hành tính ngân sách và chẩn đoán

### Bài A: Tính ngân sách trước bảo trì

Ứng dụng `order-api` có 5 replica mong muốn, nhưng chỉ 4 Pod Ready vì một Pod đang Pending.

1. Với `minAvailable: 4`, tính `desiredHealthy` và số eviction còn được phép nếu không có eviction đang xử lý.
2. Với `maxUnavailable: 1`, kết quả khác gì?
3. Nếu Pod Pending chuyển sang Ready, số eviction được phép thay đổi ra sao?
4. Vì sao không thể thay biểu thức `maxUnavailable: 1` bằng `maxUnavailable: "20%"` rồi mặc định mọi quy mô đều giống nhau?

**Đáp án:** Ở cả (1) và (2), `N=5`, `H=4`, `D=4` nên `disruptionsAllowed=0`. Khi đủ 5 Ready, có thể cho phép 1 eviction. `"20%"` với 5 replica đúng là làm tròn lên thành 1; nhưng khi scale xuống 1 replica, `ceil(1×20%)=1` vẫn cho phép mất Pod duy nhất, trong khi nhu cầu vận hành có thể khác. Khi scale lên 11, `ceil(11×20%)=3` nên kết quả không còn tương đương với số tuyệt đối 1.

### Bài B: Vì sao drain bị chặn?

Một StatefulSet có 3 replica, PDB `minAvailable: 2`. Trước drain có 3 Ready, nên một Pod được evict. Pod thay thế bị Pending do volume chỉ attach được trong một zone thiếu node khả dụng. Drain node tiếp theo báo:

```text
Cannot evict pod as it would violate the pod's disruption budget
```

**Câu hỏi:** Có nên giảm `minAvailable` xuống 1 để drain tiếp không? Cần kiểm tra bằng chứng gì? PDB có tự sửa vấn đề volume không?

**Đáp án định hướng:** Không thể quyết định chỉ từ thông báo lỗi. Kiểm tra `currentHealthy`, `desiredHealthy`, `disruptionsAllowed`, Pod Pending Events, PVC/PV topology, zone, node capacity và quorum ứng dụng. Khi chỉ còn 2 Ready, eviction tiếp có thể làm ứng dụng dưới ngưỡng khả dụng hoặc mất quorum. Ưu tiên bổ sung node phù hợp/khôi phục Pod thay thế rồi mới bảo trì tiếp. PDB không sửa vấn đề volume hoặc scheduling.

### Bài C: Chọn chính sách khi HPA thay đổi replicas

Một Deployment được HPA mở rộng từ 3 lên 12 replica vào giờ cao điểm rồi thu về 3. Nhóm vận hành yêu cầu “khi drain, tối đa một replica bị gián đoạn tại một thời điểm”.

**Lựa chọn:** `minAvailable: 2`, `maxUnavailable: 1` hay `maxUnavailable: "25%"`?

**Đáp án:** `maxUnavailable: 1` thể hiện đúng nhất ràng buộc **một replica** trên nhiều quy mô. `minAvailable: 2` với 12 replica có thể cho phép nhiều Pod bị evict; `maxUnavailable: "25%"` với 12 replica có thể cho phép 3. Cần kiểm tra cả năng lực còn lại và khi HPA scale xuống mức nhỏ nhất.

### Bài D: Khác biệt giữa rollout và drain

Deployment có `replicas: 4`, `strategy.rollingUpdate.maxUnavailable: 1`, PDB `minAvailable: 4`.

**Câu hỏi:** Khi cập nhật image, Deployment có bị PDB chặn mọi Pod update không? Khi drain node bằng Eviction API có cho phép evict Pod đang Ready không?

**Đáp án:** PDB không trực tiếp kiểm soát rolling update; Deployment sử dụng quy tắc rollout của chính nó. Ngược lại, PDB `minAvailable: 4` khi chỉ có 4 Ready cho phép 0 eviction. Một rollout có thể vẫn diễn ra, trong khi node drain chờ. Trong thực tế nên quan sát số Pod Ready và cấu hình `maxSurge` trước khi phối hợp rollout với bảo trì node.

## 13. Checklist hiện trường

- [ ] Xác định đây có phải yêu cầu **Eviction API** (drain/bảo trì) hay một loại gián đoạn khác.
- [ ] Kiểm tra PDB `policy/v1`, namespace, selector và tập Pod đang được chọn; tránh selector rỗng hoặc chồng lấn.
- [ ] Chỉ khai báo một trong `minAvailable` hoặc `maxUnavailable`; tính lại cho cả min/max replicas của HPA.
- [ ] Hiểu quy tắc **làm tròn lên** của phần trăm, nhất là workload 1–3 replica.
- [ ] Đọc `expectedPods`, `desiredHealthy`, `currentHealthy`, `disruptionsAllowed`, conditions và `observedGeneration`.
- [ ] Nếu ngân sách bằng 0, tìm nguyên nhân Pod NotReady, Pending, rollout, scale down hoặc eviction đang dở.
- [ ] Xác nhận node/capacity/zone/volume/affinity cho replica thay thế trước khi drain.
- [ ] Phân biệt PDB `maxUnavailable` với `Deployment.rollingUpdate.maxUnavailable`.
- [ ] Đánh giá `unhealthyPodEvictionPolicy` khi Pod Running nhưng NotReady làm drain mắc kẹt.
- [ ] Bảo trì từng phần có kiểm soát; theo dõi readiness, Service endpoints, request thật, error rate và PDB sau thao tác.

**Ghi nhớ:** `minAvailable` đặt *mức khỏe tối thiểu cần giữ*; `maxUnavailable` đặt *mức không khả dụng tối đa được phép*. Cả hai chỉ định hướng các yêu cầu **eviction tự nguyện** qua PDB. Chúng phát huy tác dụng khi kết hợp với replica đủ lớn, scheduling phân tán, readiness chính xác và đủ năng lực để thay thế Pod sau gián đoạn.
