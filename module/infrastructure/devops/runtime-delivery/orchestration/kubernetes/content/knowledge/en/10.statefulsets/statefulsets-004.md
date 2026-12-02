# Chính sách quản lý Pod và thứ tự tạo hoặc kết thúc

## 1. Vì sao thứ tự Pod quan trọng với StatefulSet?

Một ứng dụng không lưu trạng thái thường chỉ cần đủ số replica đang **Ready**: nếu Pod bị thay thế, client truy cập qua Service và không cần phân biệt replica nào đang chạy. Một số workload có trạng thái lại có yêu cầu khác: thành viên phải có tên cố định, node đầu tiên cần khởi tạo trước, replica mới cần chờ thành viên cũ sẵn sàng, hoặc các thành viên phải dừng theo thứ tự để tránh ảnh hưởng dữ liệu.

**StatefulSet** quản lý một tập Pod có **định danh ổn định theo số thứ tự (ordinal)**. Ví dụ với StatefulSet tên `ledger` và ba replica theo cấu hình mặc định:

```text
ledger-0
ledger-1
ledger-2
```

Khi thay thế Pod `ledger-1`, controller tạo lại Pod có **cùng tên và ordinal**; đối tượng mới có UID khác và có thể nhận IP khác. Nếu khai báo `volumeClaimTemplates`, Pod ordinal đó còn được gắn với PVC riêng theo quy tắc đặt tên của StatefulSet.

Chính sách **`spec.podManagementPolicy`** quyết định cách controller **tạo và xóa các Pod khi tạo hoặc scale StatefulSet**. Hai giá trị chính là **`OrderedReady`** (mặc định) và **`Parallel`**. Chúng có tác động rất khác đến tốc độ khởi tạo, thứ tự dừng và khả năng một Pod chưa Ready khiến quá trình mở rộng bị chặn.

Bài thuộc chương **StatefulSet** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nó kết nối các khái niệm Pod, Service, readiness, networking, lưu trữ, scheduling và vận hành theo **trạng thái mong muốn**: khai báo `replicas` và chính sách, quan sát controller hội tụ, xác định vì sao Pod chờ tạo hoặc chờ kết thúc, sau đó điều chỉnh an toàn.

Sau bài này, bạn có thể:

1. Phân biệt `OrderedReady` và `Parallel` khi **tạo, scale up, scale down** Pod.
2. Giải thích quan hệ giữa ordinal, readiness, DNS headless Service và PVC riêng theo Pod.
3. Phân biệt **`podManagementPolicy`** với **`updateStrategy`** khi cập nhật image hoặc Pod template.
4. Chẩn đoán tình huống StatefulSet bị chặn do Pod trước đó chưa Running/Ready hoặc chưa kết thúc.
5. Thực hành hai StatefulSet riêng trên cluster lab, so sánh thứ tự tạo/dừng và dọn tài nguyên an toàn.

## 2. Các thành phần của StatefulSet cần hiểu trước

Một StatefulSet có các thuộc tính quan trọng:

| Thành phần | Vai trò | Tác động lên thứ tự Pod |
| --- | --- | --- |
| `metadata.name` | Tên StatefulSet, ví dụ `ledger` | Pod có tên `ledger-0`, `ledger-1`... theo ordinal |
| `spec.replicas` | Số Pod mong muốn | Tạo thêm hoặc kết thúc các Pod khi scale |
| `spec.selector` và `spec.template.metadata.labels` | Chọn đúng Pod do StatefulSet quản lý | Phải nhất quán để controller quản lý đúng workload |
| `spec.serviceName` | Tên Service quản trị mạng cho StatefulSet, thường là headless Service | Đóng góp vào tên DNS ổn định cho từng Pod |
| `spec.podManagementPolicy` | `OrderedReady` hoặc `Parallel` | Quy định thứ tự và điều kiện chờ khi tạo/xóa/scale |
| `spec.updateStrategy` | `RollingUpdate` hoặc `OnDelete` | Quy định cách cập nhật Pod template; **khác** `podManagementPolicy` |
| `spec.volumeClaimTemplates` | Mẫu PVC riêng cho mỗi ordinal | Giúp Pod thay thế dùng lại PVC phù hợp, tùy chính sách lưu trữ |
| `spec.minReadySeconds` | Thời gian Pod cần duy trì Ready trước khi được coi Available | Có thể ảnh hưởng việc chờ tiến triển của StatefulSet |

Mặc định các ordinal bắt đầu từ `0`. Một số phiên bản Kubernetes hỗ trợ cấu hình ordinal bắt đầu khác qua `spec.ordinals.start`; trong bài và lab này dùng mặc định để quan sát rõ thứ tự `0 → 1 → 2`.

**Điểm dễ nhầm:** tên Pod và quan hệ PVC có thể ổn định qua lần tái tạo, nhưng **IP của Pod không được bảo đảm giữ nguyên**. Client nên dùng tên DNS phù hợp, Service hoặc giao thức khám phá thành viên thay vì lưu cứng Pod IP.

### 2.1. StatefulSet không thay thế chức năng của ứng dụng

StatefulSet giúp quản lý vòng đời và danh tính, nhưng **không tự bảo đảm** tính nhất quán dữ liệu, bầu leader, quorum, chống split-brain, chuyển primary hay backup. Ví dụ một database cần thứ tự bootstrap/stop riêng vẫn phải có logic an toàn trong database hoặc operator; chỉ khai báo `OrderedReady` là chưa đủ để hệ thống chịu lỗi an toàn.

## 3. `OrderedReady`: tạo tuần tự, dừng theo thứ tự ngược

`OrderedReady` là giá trị **mặc định** nếu bạn không khai báo `podManagementPolicy`.

Khi StatefulSet mới có `replicas: 3`:

1. Controller tạo `ledger-0`.
2. Chờ `ledger-0` ở trạng thái **Running và Ready** (và đáp ứng điều kiện sẵn sàng liên quan, như `minReadySeconds` nếu khai báo).
3. Mới tạo `ledger-1`; tiếp tục chờ nó Running/Ready.
4. Sau đó mới tạo `ledger-2`.

Khi **scale từ 3 xuống 1**, controller kết thúc Pod theo **thứ tự ordinal giảm dần**: `ledger-2` rồi `ledger-1`. Pod `ledger-0` được giữ lại. Controller đợi Pod có ordinal lớn hơn kết thúc trước khi tiến tới Pod ordinal nhỏ hơn trong thứ tự dừng.

```mermaid
flowchart TD
    A["StatefulSet replicas=3, OrderedReady"] --> B["Tạo ledger-0"]
    B --> C{"ledger-0 Running & Ready?"}
    C -->|Chưa| C
    C -->|Có| D["Tạo ledger-1"]
    D --> E{"ledger-1 Running & Ready?"}
    E -->|Chưa| E
    E -->|Có| F["Tạo ledger-2"]
    F --> G["3 replica đã được tạo"]
    G --> H["Scale xuống 1"]
    H --> I["Kết thúc ledger-2"]
    I --> J["Đợi ledger-2 kết thúc"]
    J --> K["Kết thúc ledger-1"]
    K --> L["Giữ ledger-0"]
```

### Vì sao phải chờ Ready?

Điều này phù hợp với hệ thống cần các thành viên nền tảng khởi động trước, ví dụ node đầu tiên tạo cấu hình ban đầu rồi node thứ hai tham gia. Khi một Pod thấp hơn chưa Ready, controller có thể **chưa tạo Pod ordinal tiếp theo**. Đó là cơ chế đúng theo chính sách, không nhất thiết là lỗi scheduler hoặc thiếu tài nguyên.

Nhưng **readiness phải phản ánh đúng bước khởi tạo**. Nếu `ledger-0` chỉ Ready sau khi `ledger-1` đã kết nối và `ledger-1` chưa được tạo vì controller đợi `ledger-0`, bạn đã tạo **vòng chờ (deadlock)**. Với hệ thống cần nhiều thành viên xuất hiện trước khi đạt quorum, `Parallel` có thể phù hợp hơn, kết hợp logic bootstrap thực sự của ứng dụng.

### Điều gì không được bảo đảm tuyệt đối?

Thứ tự do controller điều phối không đồng nghĩa bảo đảm hệ thống dữ liệu chỉ có một tiến trình chạy ở mọi thời điểm. Pod trên node mất liên lạc hoặc bị ép xóa khỏi API có thể vẫn còn tiến trình và giữ volume/kết nối bên ngoài. Nếu cần bảo đảm một writer duy nhất, phải dùng cơ chế fencing/lease/khóa ở tầng ứng dụng và lưu trữ; **không dùng force delete chỉ để bỏ qua cơ chế chờ**.

## 4. `Parallel`: tạo và dừng Pod mà không chờ nhau Ready

Khi đặt:

```yaml
spec:
  podManagementPolicy: Parallel
```

StatefulSet controller có thể **tạo nhiều Pod đồng thời** để đạt `replicas` mong muốn, không phải chờ Pod ordinal nhỏ hơn đạt Running/Ready. Khi scale down, nó cũng có thể **khởi động việc kết thúc nhiều Pod cùng lúc** thay vì đợi hoàn tất từng Pod theo trật tự ngược như `OrderedReady`.

```mermaid
flowchart TD
    A["StatefulSet replicas=3, Parallel"] --> B["Tạo ledger-0"]
    A --> C["Tạo ledger-1"]
    A --> D["Tạo ledger-2"]
    B --> E["Mỗi Pod khởi động và Ready độc lập"]
    C --> E
    D --> E
    E --> F["Scale xuống 1"]
    F --> G["Yêu cầu kết thúc ledger-2"]
    F --> H["Yêu cầu kết thúc ledger-1"]
    G --> I["Giữ ledger-0"]
    H --> I
```

**Parallel không loại bỏ ordinal hoặc danh tính ổn định.** Pod vẫn mang tên `ledger-0`, `ledger-1`, `ledger-2` và vẫn có thể dùng PVC riêng qua `volumeClaimTemplates`. Chỉ **trình tự điều phối vòng đời** thay đổi.

Nó cũng không có nghĩa mọi Pod sẽ đạt Running cùng lúc: scheduler vẫn phải chọn node, kubelet kéo image, mạng CNI cấp Pod IP, PVC được provision/attach và probe đánh giá readiness. Nếu thiếu CPU, quota hoặc volume phù hợp, các Pod có thể khởi tạo chậm hoặc `Pending` dù controller đã tạo chúng.

### Ma trận quyết định nhanh

| Câu hỏi | `OrderedReady` | `Parallel` |
| --- | --- | --- |
| Khi tạo mới 3 Pod | Tạo `0`, chờ Ready; sau đó `1`, rồi `2` | Yêu cầu tạo `0`, `1`, `2` mà không chờ readiness của nhau |
| Khi scale up | Tăng ordinal theo thứ tự với điều kiện chờ | Các Pod cần thêm có thể được tạo đồng thời |
| Khi scale down | Kết thúc ordinal lớn trước, chờ rồi mới giảm tiếp | Có thể yêu cầu kết thúc nhiều ordinal cần giảm cùng lúc |
| Pod `0` chưa Ready khi tạo lần đầu | Có thể chặn tạo `1`, `2` | Không chặn tạo `1`, `2` chỉ vì `0` chưa Ready |
| Thứ tự phù hợp để bootstrap | Phù hợp khi thành viên sau phụ thuộc thành viên trước | Phù hợp khi các thành viên phải cùng xuất hiện để lập quorum |
| Tốc độ khởi tạo | Có thể chậm do đợi tuần tự | Thường nhanh hơn nếu cluster đủ tài nguyên |
| Định danh Pod/PVC | Ổn định theo ordinal | Vẫn ổn định theo ordinal |
| Cập nhật image bằng RollingUpdate | Có trình tự **updateStrategy** riêng | **Không trở thành cập nhật song song** chỉ vì đặt Parallel |

Đừng chỉ chọn `Parallel` để tăng tốc nếu ứng dụng đòi dừng thành viên theo trật tự. Ngược lại, đừng dùng `OrderedReady` khi readiness của thành viên đầu tiên phụ thuộc các thành viên chưa được tạo.

## 5. Phân biệt `podManagementPolicy` và `updateStrategy`

Đây là phần quan trọng nhất để tránh thiết kế sai:

- **`podManagementPolicy`** điều khiển cách StatefulSet **tạo/loại bỏ Pod khi tạo hoặc scale**.
- **`updateStrategy`** điều khiển cách StatefulSet **cập nhật Pod khi Pod template thay đổi**, chẳng hạn đổi image hoặc cấu hình container.

StatefulSet thường dùng `updateStrategy.type: RollingUpdate` nếu không chỉ rõ loại khác. Với RollingUpdate thông thường, controller cập nhật Pod theo **ordinal giảm dần** (ví dụ `2 → 1 → 0`) và đợi Pod mới Running/Ready theo điều kiện sẵn sàng trước khi cập nhật Pod ordinal thấp hơn. Quy tắc này **vẫn áp dụng khi `podManagementPolicy: Parallel`**.

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
spec:
  serviceName: ledger-headless
  replicas: 3
  podManagementPolicy: Parallel
  updateStrategy:
    type: RollingUpdate
  # selector và template được lược bỏ trong ví dụ này
```

Đoạn YAML trên chỉ minh họa **hai trường chiến lược**, không phải manifest hoàn chỉnh. Kết luận đúng là: **scale có thể song song; rollout image vẫn tuân theo thứ tự update của StatefulSet**.

### 5.1. Hai kiểu `updateStrategy`

| Kiểu | Khi sửa `spec.template` | Tình huống sử dụng |
| --- | --- | --- |
| `RollingUpdate` | Controller tự động thay lần lượt Pod theo chính sách rollout StatefulSet | Khi muốn controller quản lý tiến độ cập nhật |
| `OnDelete` | Controller **không** tự xóa Pod cũ để cập nhật; Pod chỉ nhận template mới sau khi người vận hành xóa Pod tương ứng | Khi cần kiểm soát thủ công thứ tự và thời điểm cập nhật |

Với RollingUpdate, trường `spec.updateStrategy.rollingUpdate.partition` cho phép **chỉ cập nhật những Pod có ordinal từ partition trở lên**. Ví dụ `replicas: 3`, `partition: 2` thì chỉ `ledger-2` nằm trong phần cần cập nhật; `ledger-0` và `ledger-1` còn chạy revision cũ. Partition có thể dùng để kiểm thử một thành viên trước khi mở rộng đợt rollout. Trong môi trường thật, phải xác minh phụ thuộc dữ liệu/giao thức giữa các phiên bản.

### 5.2. Lưu ý khi một Pod mới không Ready trong RollingUpdate

Nếu Pod mới của ordinal lớn nhất bị lỗi image hoặc readiness, StatefulSet RollingUpdate có thể **dừng tiến độ cập nhật ở ordinal đó**; sửa `spec.template` về cấu hình cũ không phải lúc nào cũng khiến controller tự vượt qua Pod lỗi. Trong trường hợp rollback bị chặn, có thể cần xử lý hoặc xóa **đúng Pod đã cập nhật lỗi** theo runbook và để controller tái tạo từ template đã sửa; phải kiểm tra dữ liệu/PVC và quyền trước.

Không nhầm tình huống đó với việc `podManagementPolicy: Parallel`: đổi thành Parallel không phải giải pháp sửa một RollingUpdate bị kẹt.

### 5.3. Có thể sửa `podManagementPolicy` của StatefulSet đã tạo không?

Thông thường **`spec.podManagementPolicy` là trường không được cập nhật tại chỗ** sau khi StatefulSet đã được tạo. Vì vậy, bài lab bên dưới dùng **hai StatefulSet có tên riêng** để so sánh `OrderedReady` và `Parallel`. Không hướng dẫn `kubectl patch` đổi chính sách trên một StatefulSet đang chạy rồi kỳ vọng nó được chấp nhận.

Nếu cần đổi chính sách trên hệ thống thật, phải thiết kế quy trình chuyển đổi controller thích hợp, đánh giá các Pod/PVC giữ lại, identity, dữ liệu và thời gian gián đoạn. Không xóa StatefulSet production chỉ để thử thay trường này.

## 6. Thứ tự Pod liên hệ thế nào với DNS và lưu trữ?

### 6.1. Tên Pod và headless Service

StatefulSet thường được ghép với **headless Service** (`clusterIP: None`) và trỏ tới Service qua `spec.serviceName`. Với StatefulSet `ledger`, Service `ledger-headless`, namespace `data` và cluster domain `cluster.local` thường gặp, tên DNS từng Pod có dạng:

```text
ledger-0.ledger-headless.data.svc.cluster.local
ledger-1.ledger-headless.data.svc.cluster.local
ledger-2.ledger-headless.data.svc.cluster.local
```

`cluster.local` chỉ là ví dụ: cluster có thể dùng DNS domain khác. Headless Service trả địa chỉ cho từng endpoint theo trạng thái/điều kiện EndpointSlice; khi Pod chưa Ready, bản ghi DNS có thể chưa được công bố theo hành vi mặc định. Nếu một hệ thống **cần khám phá thành viên trước khi Ready** để bootstrap, có thể đánh giá `publishNotReadyAddresses: true` trên headless Service. Nhưng tùy chọn này làm địa chỉ Pod chưa sẵn sàng được công bố và có thể khiến client gửi traffic quá sớm; phải phân biệt traffic khám phá thành viên với traffic phục vụ người dùng.

**Pod có tên ổn định không đồng nghĩa DNS luôn phân giải tức thì hoặc Pod IP cố định**. DNS caching, negative caching và readiness có thể ảnh hưởng thời điểm bản ghi xuất hiện.

### 6.2. PVC riêng theo ordinal

Một StatefulSet có thể khai báo `volumeClaimTemplates` để controller tạo PVC riêng cho từng Pod:

```yaml
volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes: ["ReadWriteOnce"]
      resources:
        requests:
          storage: 1Gi
```

Nếu template có tên `data`, StatefulSet `ledger` thường tạo các PVC tên `data-ledger-0`, `data-ledger-1`...; Pod cùng ordinal sẽ gắn lại PVC phù hợp khi được tạo lại. **Đây là đoạn cấu hình bổ sung**, không nằm trong lab để tránh phụ thuộc StorageClass và phí ổ đĩa.

Theo chính sách mặc định, PVC tạo từ `volumeClaimTemplates` **được giữ lại** khi scale down hoặc xóa StatefulSet; các phiên bản Kubernetes có thể hỗ trợ `persistentVolumeClaimRetentionPolicy` để điều chỉnh việc giữ/xóa PVC khi scale hay xóa controller. Không giả định rằng xóa Pod hoặc giảm `replicas` sẽ xóa dữ liệu. Hãy kiểm tra PVC, PV, reclaim policy, snapshot/backup và quyền lưu trữ trước mọi thao tác dọn.

### 6.3. Readiness không chứng minh dữ liệu đã an toàn

Một database có thể phản hồi probe HTTP nhưng chưa đồng bộ log hoặc đang mất quorum. Thứ tự Pod và readiness chỉ có ích khi **ứng dụng phát tín hiệu sức khỏe đúng ngữ nghĩa**. Với workload có dữ liệu, cần thêm kiểm tra replication, leader, quá trình chuyển vai trò, phục hồi volume và thao tác dừng theo hướng dẫn của hệ thống đó.

## 7. Lab: so sánh OrderedReady và Parallel trên một cluster

Lab dùng **hai StatefulSet độc lập**, mỗi bộ có ba Pod BusyBox và một headless Service. Container cố ý mất khoảng 10 giây mới tạo marker `/tmp/ready`; readiness probe kiểm tra marker này. Quan sát sẽ cho thấy:

- `ordered-demo-0` cần Ready rồi mới đến `ordered-demo-1`, sau đó `ordered-demo-2`.
- `parallel-demo-0`, `parallel-demo-1`, `parallel-demo-2` có thể được tạo gần như cùng lúc, nhưng mỗi Pod vẫn cần thời gian trở thành Ready.
- Khi giảm replica, OrderedReady tiến hành theo ordinal giảm dần; Parallel có thể gửi yêu cầu kết thúc đồng thời cho nhiều Pod.

Đây là lab **không chứa dữ liệu thật, không có PVC, không mở cổng ứng dụng**. Port trong headless Service chỉ minh họa cấu trúc Service và danh tính DNS; bài học tập trung vào **vòng đời Pod và readiness**, không kiểm thử HTTP.

### 7.1. Xác minh cluster lab

Sử dụng kind, minikube hoặc cụm thử nghiệm được phép thao tác. Bạn cần `kubectl` và quyền tạo Namespace, Service, StatefulSet, Pod và đọc log/exec trong namespace. **`LAB_CONTEXT` là placeholder phải thay bằng context thực tế** sau khi kiểm tra:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace stateful-lab
```

Lệnh cuối kiểm tra tên namespace đã có chưa; nếu namespace tồn tại với tài nguyên của người khác, chọn tên lab riêng và thay đồng nhất các tên trong manifest/lệnh. Không xóa namespace có sẵn để lấy chỗ.

### 7.2. Khai báo hai StatefulSet

Lưu nội dung dưới đây vào `stateful-order-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: stateful-lab
---
apiVersion: v1
kind: Service
metadata:
  name: ordered-headless
  namespace: stateful-lab
spec:
  clusterIP: None
  selector:
    app: ordered-demo
  ports:
    - name: peer
      port: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: parallel-headless
  namespace: stateful-lab
spec:
  clusterIP: None
  selector:
    app: parallel-demo
  ports:
    - name: peer
      port: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ordered-demo
  namespace: stateful-lab
spec:
  serviceName: ordered-headless
  replicas: 3
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: ordered-demo
  template:
    metadata:
      labels:
        app: ordered-demo
    spec:
      terminationGracePeriodSeconds: 5
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "BOOT $HOSTNAME"
              sleep 10
              touch /tmp/ready
              echo "READY $HOSTNAME"
              exec sleep 36000
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /tmp/ready"]
            periodSeconds: 2
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: parallel-demo
  namespace: stateful-lab
spec:
  serviceName: parallel-headless
  replicas: 3
  podManagementPolicy: Parallel
  selector:
    matchLabels:
      app: parallel-demo
  template:
    metadata:
      labels:
        app: parallel-demo
    spec:
      terminationGracePeriodSeconds: 5
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "BOOT $HOSTNAME"
              sleep 10
              touch /tmp/ready
              echo "READY $HOSTNAME"
              exec sleep 36000
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /tmp/ready"]
            periodSeconds: 2
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

Manifest này dùng **cùng image, tài nguyên và readiness** cho cả hai StatefulSet; khác biệt cần quan sát nằm ở `podManagementPolicy`. Container ngủ 10 giây trước khi tạo marker, nên Pod sẽ ở Running nhưng chưa Ready trong giai đoạn đầu. Sau đó marker xuất hiện và probe có thể trả thành công.

Trong triển khai thật, readiness phải gắn với khả năng phục vụ dữ liệu/truy vấn, không phải marker giả định. Image `busybox:1.36` trong lab có thể dùng để học; hệ thống yêu cầu tái lập nghiêm ngặt nên ghim image digest đã kiểm chứng.

### 7.3. Áp dụng và quan sát thứ tự tạo

Mở terminal thứ nhất để xem các Pod đã/đang được tạo:

```bash
kubectl --context LAB_CONTEXT apply -f stateful-order-demo.yaml
kubectl --context LAB_CONTEXT -n stateful-lab get pods -o wide
kubectl --context LAB_CONTEXT -n stateful-lab get pods --watch
```

Giữ terminal `--watch` và mở terminal khác để xem riêng từng StatefulSet:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab get statefulsets
kubectl --context LAB_CONTEXT -n stateful-lab get pods -l app=ordered-demo -o wide
kubectl --context LAB_CONTEXT -n stateful-lab get pods -l app=parallel-demo -o wide
```

**Kết quả dự kiến:** bên OrderedReady, thứ tự tạo sẽ đi từ `ordered-demo-0` rồi mới xuất hiện `ordered-demo-1`, cuối cùng `ordered-demo-2` sau mỗi lần Ready. Bên Parallel, cả ba tên Pod có thể xuất hiện sớm gần nhau trong API, nhưng các Pod có thể chuyển từ Pending sang Running/Ready ở thời điểm khác nhau.

Không dùng thời gian trong `kubectl get pods` như thước đo tuyệt đối: kết quả phụ thuộc tốc độ image pull, node và thời điểm bạn mở phiên `--watch`. Nếu muốn quan sát rõ hơn, xóa **namespace lab do mình tạo** và chạy lại khi chắc chắn không có tài nguyên cần giữ.

Sau khi quan sát, xác nhận hai StatefulSet đã đủ 3 replica Ready:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab rollout status statefulset/ordered-demo --timeout=180s
kubectl --context LAB_CONTEXT -n stateful-lab rollout status statefulset/parallel-demo --timeout=180s
kubectl --context LAB_CONTEXT -n stateful-lab get pods -o wide
kubectl --context LAB_CONTEXT -n stateful-lab logs pod/ordered-demo-0 -c worker --tail=20
kubectl --context LAB_CONTEXT -n stateful-lab logs pod/parallel-demo-2 -c worker --tail=20
```

`rollout status` cho biết trạng thái tiến triển của controller; kiểm tra thêm `get pods` để quan sát readiness cụ thể. Nếu lệnh hết thời gian, đọc `describe pod`, Events và log trước khi kết luận về chính sách.

### 7.4. Kiểm tra định danh và DNS

```bash
kubectl --context LAB_CONTEXT -n stateful-lab get pod ordered-demo-0 -o jsonpath='{.metadata.name}{" IP="}{.status.podIP}{"\n"}'
kubectl --context LAB_CONTEXT -n stateful-lab get pod ordered-demo-1 -o jsonpath='{.metadata.name}{" IP="}{.status.podIP}{"\n"}'
kubectl --context LAB_CONTEXT -n stateful-lab get service ordered-headless
kubectl --context LAB_CONTEXT -n stateful-lab get endpointslices -l kubernetes.io/service-name=ordered-headless
```

Thử DNS từ một container BusyBox đang chạy:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab exec pod/parallel-demo-0 -c worker -- nslookup ordered-demo-0.ordered-headless
```

Kỳ vọng: tên đầu cuối theo StatefulSet/headless Service được phân giải thành địa chỉ Pod phù hợp trong cluster khi Pod đích đã Ready và DNS hoạt động. Trường hợp tên chưa phân giải, kiểm tra Service/selector, EndpointSlice, CoreDNS và caching trước khi kết luận lỗi policy. Chúng ta **không thực hiện HTTP đến cổng 8080**, vì container BusyBox trong lab không mở listener cổng này.

### 7.5. Thử chặn scale up bằng readiness của Pod trước đó

Khi cả ba Pod OrderedReady đã Ready, chủ động làm **`ordered-demo-2`** không Ready bằng cách xóa marker trong **namespace lab**:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab exec pod/ordered-demo-2 -c worker -- rm /tmp/ready
kubectl --context LAB_CONTEXT -n stateful-lab describe pod ordered-demo-2
kubectl --context LAB_CONTEXT -n stateful-lab scale statefulset/ordered-demo --replicas=4
kubectl --context LAB_CONTEXT -n stateful-lab get pods -l app=ordered-demo --watch
```

Sau khi readiness probe chạy, `ordered-demo-2` chuyển thành **NotReady**. Vì Pod đứng trước ordinal cần tạo chưa Ready, OrderedReady có thể giữ `ordered-demo-3` chưa được tạo. Dừng `--watch` bằng `Ctrl+C` khi đã quan sát đủ.

Khôi phục marker để tiếp tục:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab exec pod/ordered-demo-2 -c worker -- touch /tmp/ready
kubectl --context LAB_CONTEXT -n stateful-lab wait --for=condition=Ready pod/ordered-demo-2 --timeout=60s
kubectl --context LAB_CONTEXT -n stateful-lab wait --for=condition=Ready pod/ordered-demo-3 --timeout=120s
kubectl --context LAB_CONTEXT -n stateful-lab get pods -l app=ordered-demo -o wide
```

Kỳ vọng: sau khi `ordered-demo-2` Ready, controller có thể tạo `ordered-demo-3` và đợi Pod này Ready. Đây là ví dụ **điều kiện chờ của policy**, không phải lời khuyên thao tác sửa marker trên ứng dụng production.

### 7.6. Scale down và quan sát thứ tự kết thúc

Trước khi scale, có thể mở hai terminal `--watch` riêng cho hai selector. Sau đó trong terminal khác chạy:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab scale statefulset/ordered-demo --replicas=1
kubectl --context LAB_CONTEXT -n stateful-lab scale statefulset/parallel-demo --replicas=1
kubectl --context LAB_CONTEXT -n stateful-lab get pods -o wide
```

Với OrderedReady, kỳ vọng thứ tự giảm là `ordered-demo-3`, rồi `ordered-demo-2`, rồi `ordered-demo-1`. Với Parallel, controller có thể bắt đầu kết thúc `parallel-demo-2` và `parallel-demo-1` gần như đồng thời. Vì tiến trình BusyBox dừng rất nhanh, các sự kiện có thể trôi qua trước khi bạn nhìn thấy; lặp lại lab hoặc đọc Events nếu muốn quan sát kỹ.

**Cả hai vẫn giữ `*-0` khi `replicas: 1`.** Scale down không đổi tên Pod còn lại hoặc sinh ordinal ngẫu nhiên.

### 7.7. Dọn sạch namespace lab

Chỉ xóa namespace khi xác nhận **`stateful-lab` là namespace do bạn tạo và không chứa resource ngoài bài học**:

```bash
kubectl --context LAB_CONTEXT get namespace stateful-lab
kubectl --context LAB_CONTEXT -n stateful-lab get statefulsets,pods,services
kubectl --context LAB_CONTEXT delete namespace stateful-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/stateful-lab --timeout=120s
```

Nếu đã dùng một namespace có tài nguyên khác, chỉ xóa các đối tượng do lab tạo theo đúng tên, không xóa cả namespace. Lab này **không tạo PVC**, nên không phát sinh ổ đĩa từ `volumeClaimTemplates`. Với StatefulSet thật có PVC, phải đối chiếu PV, StorageClass, policy giữ/xóa dữ liệu và tài nguyên cloud sau cleanup.

## 8. Các tình huống chẩn đoán khi thứ tự Pod không như mong đợi

| Hiện tượng | Nguyên nhân có thể | Lệnh kiểm tra / hướng xử lý |
| --- | --- | --- |
| Chỉ thấy Pod `-0`, không thấy `-1` | `OrderedReady` đang chờ `-0` Running/Ready | `describe pod -0`, Events, readiness, startup, volume, image |
| Pod `-0` Running nhưng không tạo ordinal tiếp | Container chưa Ready, readiness gate hoặc `minReadySeconds` chưa đủ | `get pod -o yaml`, `describe`, ứng dụng health endpoint |
| Dùng Parallel nhưng các Pod Ready không đồng thời | Scheduler, image pull, PVC attach, CNI hoặc tài nguyên node khác nhau | `get pods -o wide`, `describe pod`, Events |
| Scale down OrderedReady dường như bị treo | Pod ordinal cao còn Terminating, finalizer, volume unmount hoặc node không phản hồi | `get pods`, `describe pod`, kubelet/CSI logs theo quyền |
| Pod vẫn có tên cũ nhưng IP khác | Pod được tạo lại, identity tên giữ theo ordinal nhưng IP cấp mới | Dùng DNS headless Service; kiểm tra EndpointSlice |
| DNS của Pod chưa phân giải khi Pod chưa Ready | Endpoint/DNS mặc định phụ thuộc readiness, negative caching | Kiểm tra `publishNotReadyAddresses`, Service/selector, EndpointSlice, DNS |
| PVC bị Pending khi scale up | StorageClass, quota, topology, provisioner, access mode | `describe pvc`, `get storageclass`, Pod Events và CSI controller |
| Rollout image vẫn cập nhật từng Pod dù `Parallel` | `podManagementPolicy` không điều khiển RollingUpdate | Kiểm tra `spec.updateStrategy` và revision |
| Không sửa được `podManagementPolicy` | Trường này bị giới hạn cập nhật trên StatefulSet hiện hữu | Lập kế hoạch chuyển đổi controller; không patch cưỡng ép |
| Pod mới trong RollingUpdate không Ready | Image lỗi, readiness, cấu hình hoặc phụ thuộc chưa đáp ứng | Xem rollout status/conditions, Pod log, Events; sửa template và khôi phục an toàn |
| Pod ordinal cũ vẫn chạy trên node bị cách ly | Node mất liên lạc hoặc xóa ép làm API/object và tiến trình lệch nhau | Không force delete tùy tiện; xác minh fencing và tình trạng volume/dữ liệu |

Một chuỗi lệnh quan sát nền tảng:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n stateful-lab get statefulsets -o wide
kubectl --context LAB_CONTEXT -n stateful-lab describe statefulset ordered-demo
kubectl --context LAB_CONTEXT -n stateful-lab get pods -o wide
kubectl --context LAB_CONTEXT -n stateful-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n stateful-lab get endpointslices
```

Khi cần điều tra một Pod:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab describe pod ordered-demo-0
kubectl --context LAB_CONTEXT -n stateful-lab logs pod/ordered-demo-0 -c worker --tail=100
kubectl --context LAB_CONTEXT -n stateful-lab get pod ordered-demo-0 -o yaml
```

Các quyền đọc cần tương ứng với `get/list` cho StatefulSet, Pod, Service, EndpointSlice và `get pods/log`; `kubectl exec` đòi quyền truy cập `pods/exec` phù hợp. Nếu bị `Forbidden`, xác minh context, namespace và RoleBinding. Không cấp `cluster-admin` chỉ để khắc phục lỗi readiness trong một bài lab.

## 9. Thiết kế thứ tự khởi động và tắt an toàn cho ứng dụng có trạng thái

### 9.1. Tránh vòng chờ readiness khi bootstrap

Giả sử ứng dụng yêu cầu **ba thành viên được tạo trước**, sau đó chúng mới có thể đồng thuận/quorum và chuyển Ready. Nếu dùng OrderedReady, `member-0` không Ready thì `member-1`, `member-2` chưa tồn tại; quorum không thể đạt được.

Cách tiếp cận có thể là **Parallel** để tạo ba Pod, đi kèm một quy trình bootstrap được thiết kế cho quorum. Trong một số hệ thống, ta còn cần phân biệt **Pod đã được tạo**, **Pod đã được DNS công bố**, **tiến trình đã nghe cổng peer** và **dịch vụ đã sẵn sàng nhận traffic người dùng**. Sử dụng readiness cho giao thức bootstrap cần cẩn trọng; `publishNotReadyAddresses` có thể hỗ trợ khám phá peer sớm nhưng phải ngăn client nghiệp vụ đi vào Pod chưa sẵn sàng.

### 9.2. Dừng theo thứ tự là một tín hiệu, không thay thế shutdown ứng dụng

OrderedReady có thể giúp Pod ordinal lớn dừng trước Pod ordinal nhỏ, nhưng mỗi tiến trình vẫn cần xử lý `SIGTERM`, `preStop`, `terminationGracePeriodSeconds` và việc rút khỏi luồng traffic. Với hệ thống có primary/secondary, thứ tự Pod không tự động thực hiện chuyển vai trò leader, flush WAL hay bảo đảm dữ liệu đã được nhân bản đủ.

Không dùng `--force --grace-period=0` để phá cơ chế chờ khi có ổ đĩa độc quyền hoặc giao thức cần một writer. Nếu node không phản hồi, đối chiếu tình trạng máy và volume trước khi cho Pod thay thế nhận quyền ghi.

### 9.3. Luôn tính đến scheduling và storage

StatefulSet vẫn phụ thuộc scheduler, requests/limits, taint/toleration, topology spread, node affinity, StorageClass, volume binding, CNI và RBAC. Parallel có thể gửi yêu cầu tạo nhiều Pod cùng lúc nhưng không làm cluster có thêm CPU, RAM, PV hay network route.

Với trạng thái mong muốn trong GitOps/Helm, hãy cập nhật `replicas`, Pod template và các tham số điều phối từ nguồn cấu hình chính thức; những thay đổi thủ công bằng `kubectl scale` có thể bị controller khác ghi đè. Kiểm tra cả HPA hoặc công cụ autoscaling khác nếu có để biết ai đang ghi số replica.

## 10. Câu hỏi tự kiểm tra

1. **StatefulSet `db` có 3 replica và `OrderedReady`; `db-0` chưa Ready. `db-1` có được tạo ngay không?** Theo cơ chế OrderedReady thông thường, chưa; controller chờ Pod ordinal trước Running/Ready.
2. **Đổi sang `Parallel` có làm mất tên `db-0`, `db-1` không?** Không. Định danh theo ordinal vẫn giữ; chỉ thay thứ tự tạo/loại bỏ Pod.
3. **Scale OrderedReady từ 4 xuống 1, thứ tự dừng mong đợi?** `db-3`, rồi `db-2`, rồi `db-1`; giữ `db-0`.
4. **Parallel có nghĩa ba Pod sẽ Ready đúng cùng một giây?** Không. Scheduler, image, volume, network và ứng dụng có thời gian khởi động khác nhau.
5. **StatefulSet có `podManagementPolicy: Parallel` và `updateStrategy: RollingUpdate`. Cập nhật image có tự thay cả ba Pod cùng lúc không?** Không. RollingUpdate của StatefulSet vẫn điều khiển thứ tự cập nhật, thường từ ordinal cao xuống thấp.
6. **Khi nào `OrderedReady` có thể tạo deadlock?** Khi Pod đầu tiên chỉ Ready sau khi các ordinal chưa được tạo đã xuất hiện, chẳng hạn chờ quorum ba thành viên.
7. **Pod `db-1` bị thay thế, tên và IP có luôn giữ nguyên không?** Tên/ordinal giữ ổn định; UID thay đổi và IP có thể đổi.
8. **Scale down một StatefulSet có `volumeClaimTemplates` có luôn xóa PVC không?** Không. Chính sách mặc định thường giữ PVC; phải xem chính sách retention và tài nguyên lưu trữ thực tế.
9. **Có thể đổi `podManagementPolicy` từ OrderedReady sang Parallel bằng patch sau khi tạo StatefulSet không?** Thông thường không được, vì trường này không thể cập nhật tại chỗ; cần quy trình chuyển đổi được lập kế hoạch.
10. **Pod ordinal cao `Terminating` lâu, có nên force delete để scale down nhanh?** Không mặc định. Cần xác minh kubelet/node, finalizer, volume và rủi ro nhiều writer trước.

### Ghi nhớ

- **`OrderedReady`** tạo Pod theo ordinal tăng dần và chờ Running/Ready; khi scale down, kết thúc theo ordinal giảm dần.
- **`Parallel`** không chờ Pod trước Ready khi tạo và có thể gửi yêu cầu dừng nhiều Pod cùng lúc, nhưng vẫn giữ **danh tính ordinal/PVC**.
- **`podManagementPolicy` và `updateStrategy` là hai cơ chế khác nhau.** Chọn Parallel không làm RollingUpdate của StatefulSet tự trở thành cập nhật song song.
- **Tên Pod ổn định không có nghĩa IP cố định.** Headless Service và DNS giúp các thành viên tìm nhau, nhưng readiness/DNS caching có thể ảnh hưởng thời điểm truy cập.
- **Sự an toàn của dữ liệu do ứng dụng và storage đảm bảo.** Thứ tự tạo/dừng không thay thế quorum, replication, fencing, backup hay graceful shutdown.
- **Quan sát trạng thái thực tế trước khi can thiệp:** StatefulSet spec, Pod Ready, Events, log, EndpointSlice, PVC/PV và khả năng của node.

Lựa chọn chính sách quản lý Pod phải dựa trên **điều kiện phụ thuộc giữa các thành viên khi khởi động và kết thúc**. Nếu thành viên sau phải chờ thành viên trước sẵn sàng, `OrderedReady` diễn đạt đúng yêu cầu. Nếu tất cả thành viên phải tồn tại trước khi bất kỳ ai Ready, `Parallel` thường là điểm khởi đầu hợp lý hơn, cùng với cơ chế đảm bảo tính nhất quán và khôi phục của chính ứng dụng.
