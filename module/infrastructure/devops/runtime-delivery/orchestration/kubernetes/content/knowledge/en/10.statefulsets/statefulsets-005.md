# RollingUpdate, partition và chiến lược cập nhật có kiểm soát

> **Chương:** StatefulSet  
> **Bối cảnh:** Với Deployment, các Pod thường được xem như những bản sao có thể thay thế cho nhau. StatefulSet dành cho workload cần **danh tính Pod ổn định**, thứ tự tạo/xóa có chủ đích và, khi cấu hình, **volume bền vững riêng cho từng replica**. Do đó thay phiên bản một StatefulSet không chỉ là thay image: còn phải giữ an toàn dữ liệu, thứ tự tham gia cụm, tính sẵn sàng và tương thích giữa các phiên bản. Bài này tập trung vào `RollingUpdate`, `partition`, `OnDelete` và quy trình cập nhật có kiểm soát theo trạng thái mong muốn của Kubernetes.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cơ chế **StatefulSet → Pod có ordinal ổn định**, vai trò của headless Service, `volumeClaimTemplates`, ControllerRevision và controller.
2. Hiểu `spec.updateStrategy.type: RollingUpdate`, thứ tự cập nhật từ **ordinal cao xuống thấp** và điều kiện chờ Pod mới `Running`/`Ready`.
3. Dùng `rollingUpdate.partition` để giữ một nhóm Pod ở revision cũ, cập nhật từng nhóm có chủ đích và kiểm chứng từng ordinal.
4. Phân biệt chiến lược `RollingUpdate` với `OnDelete`; nêu ảnh hưởng của `podManagementPolicy`, `minReadySeconds` và giới hạn tài nguyên.
5. Tạo StatefulSet ba replica cùng headless Service, thay dấu phiên bản từ `v1` sang `v2`, hạ partition `3 → 2 → 1 → 0`, quan sát kết quả thật.
6. Nhận diện rollout bị kẹt do readiness, image, storage hoặc quorum; hiểu tình huống **revert template nhưng Pod hỏng vẫn cần can thiệp**.
7. Xây kế hoạch nâng cấp/rollback an toàn cho database, broker, hệ thống có shard/replication và PVC, không nhầm thao tác Kubernetes với migration dữ liệu.
8. Vận dụng `kubectl get/describe/rollout`, ControllerRevision, Pod Events và DNS để chẩn đoán đúng tầng.

---

## 1. Vì sao StatefulSet cần chiến lược cập nhật riêng?

StatefulSet thường được dùng khi từng bản sao có **danh tính riêng**. Ví dụ một cụm dữ liệu ba thành viên:

```text
db-0   → thành viên ổn định số 0, có volume của riêng nó
db-1   → thành viên ổn định số 1, có volume của riêng nó
db-2   → thành viên ổn định số 2, có volume của riêng nó
```

Khi Pod `db-1` bị thay thế, Kubernetes cố tạo lại **Pod cùng tên `db-1`** và, nếu đã cấu hình PVC đúng, gắn lại claim dữ liệu thuộc ordinal đó. Pod IP và node có thể đổi, nhưng tên và mối liên hệ Pod–PVC được duy trì theo hợp đồng StatefulSet.

Với ứng dụng stateless dùng Deployment, có thể tạo các Pod mới rồi loại Pod cũ, miễn đủ capacity và readiness. Với StatefulSet, thứ tự và danh tính của từng Pod có thể ảnh hưởng đến:

- Quorum và bầu leader.
- Sự tương thích giao thức giữa các thành viên.
- Replication, khôi phục WAL/snapshot, đồng bộ shard.
- Volume có thể gắn vào một node ở một thời điểm, ví dụ access mode `ReadWriteOnce`.
- Nguy cơ hai tiến trình ghi vào cùng dữ liệu hoặc dữ liệu chưa được flush.
- Thời gian Pod mới bắt kịp dữ liệu và thực sự an toàn để phục vụ.

**Kết luận đầu tiên:** Kubernetes cung cấp cơ chế đổi Pod có thứ tự, **không tự biết** replica nào giữ leader/quorum hay một bản nâng cấp có tương thích định dạng dữ liệu hay không. Ứng dụng hoặc operator phải thể hiện các điều kiện an toàn đó.

### 1.1. Sơ đồ đối tượng

```mermaid
flowchart TB
    OP["Manifest StatefulSet: replicas, template, updateStrategy"] --> STS["StatefulSet controller"]
    STS --> R0["Pod store-0"]
    STS --> R1["Pod store-1"]
    STS --> R2["Pod store-2"]
    STS --> REV["ControllerRevision: lịch sử template"]
    H["Headless Service: store-headless"] -. "DNS theo ordinal" .-> R0
    H -. "DNS theo ordinal" .-> R1
    H -. "DNS theo ordinal" .-> R2
    PVC0["PVC data-store-0"] --> R0
    PVC1["PVC data-store-1"] --> R1
    PVC2["PVC data-store-2"] --> R2
```

Các đường nối PVC trong sơ đồ là **trường hợp có `volumeClaimTemplates`**, không phải bắt buộc mọi StatefulSet đều tạo PVC. Headless Service phục vụ danh tính mạng; nó không trực tiếp bảo đảm traffic balancing hay tính nhất quán dữ liệu.

### 1.2. StatefulSet khác Deployment ở đâu?

| Đặc tính | Deployment | StatefulSet |
| --- | --- | --- |
| Danh tính Pod | Tên thường sinh động, Pod có thể thay thế lẫn nhau | Tên ổn định theo ordinal, ví dụ `store-0` |
| Bản sao | Nhiều Pod cùng template, thường stateless | Pod có ordinal và vai trò có thể khác nhau |
| Lưu trữ | Có thể mount PVC, nhưng không tự sinh PVC riêng mỗi replica từ Pod template | `volumeClaimTemplates` cho phép PVC riêng theo ordinal |
| DNS danh tính từng Pod | Thường truy cập qua Service | Có thể dùng headless Service và tên Pod ổn định |
| Cập nhật mặc định | Rolling update với các tham số Deployment | Rolling update có thứ tự ordinal |
| Kiểm soát subset | Tùy chiến lược/thiết kế release | `rollingUpdate.partition` chọn ngưỡng ordinal cập nhật |
| Manual per-Pod update | Có thể, nhưng không là cơ chế chính | `OnDelete` chủ động thay Pod được chọn |
| Sự an toàn dữ liệu | Ứng dụng chịu trách nhiệm | Ứng dụng vẫn chịu trách nhiệm, StatefulSet chỉ giúp ổn định identity/volume |

Đừng chọn StatefulSet chỉ vì ứng dụng có database ở phía sau. Một HTTP API **stateless** truy cập một database qua Service thường vẫn nên dùng Deployment.

---

## 2. Danh tính ổn định, ordinal và network identity

### 2.1. Ordinal là số thứ tự Pod

Mặc định, StatefulSet `store` với `replicas: 3` có các Pod:

```text
store-0
store-1
store-2
```

Các chỉ số `0`, `1`, `2` là **ordinal**. Kubernetes có hỗ trợ cấu hình ordinal bắt đầu khác 0 trong các phiên bản phù hợp; trong bài này ta dùng mặc định `0..replicas-1` để dễ quan sát.

Trong chiến lược có thứ tự thông thường:

- Scale lên: tạo `store-0`, rồi `store-1`, rồi `store-2`, với các điều kiện chờ theo `podManagementPolicy`.
- Scale xuống: xóa từ ordinal cao nhất trở xuống.
- Rolling update: thay Pod từ **ordinal cao nhất xuống thấp nhất**, có chờ health.

Quy tắc update theo ordinal giúp làm từng Pod một, nhưng **ordinal cao nhất không tự đồng nghĩa follower, canary an toàn hoặc bản sao ít quan trọng nhất**. Hệ thống database có thể tự bầu leader tại bất kỳ ordinal nào.

### 2.2. Tên Pod và DNS ổn định

Giả sử:

```yaml
metadata:
  name: store
spec:
  serviceName: store-headless
```

và có headless Service cùng namespace:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: store-headless
spec:
  clusterIP: None
  selector:
    app: store
  ports:
    - name: client
      port: 8080
```

Với namespace `stateful-lab`, Pod có thể được truy cập theo:

```text
store-0.store-headless.stateful-lab.svc.cluster.local
store-1.store-headless.stateful-lab.svc.cluster.local
store-2.store-headless.stateful-lab.svc.cluster.local
```

`cluster.local` là domain phổ biến, **không phải cố định trên mọi cluster**. DNS trả record theo endpoint đủ điều kiện; readiness, DNS caching và `publishNotReadyAddresses` (nếu cấu hình có chủ đích) ảnh hưởng việc discovery trong các trường hợp cụ thể.

**Headless Service (`clusterIP: None`) không có một virtual ClusterIP dùng để load balance như Service thông thường.** Nó thường được dùng để biết địa chỉ các thành viên cụ thể của StatefulSet. Khi cần một điểm client truy cập cân bằng qua backend Ready, có thể tạo thêm một Service `ClusterIP` riêng.

### 2.3. Danh tính ổn định không đồng nghĩa Pod tồn tại vĩnh viễn

Khi `store-2` được cập nhật:

1. Controller yêu cầu xóa Pod cũ `store-2`.
2. Pod cũ kết thúc theo cơ chế graceful termination.
3. Pod mới **cùng tên `store-2`** được tạo theo revision cần áp dụng.
4. Scheduler có thể đặt Pod lên node khác.
5. Pod mới có thể có IP khác.
6. Nếu dùng PVC riêng, claim tương ứng được gắn lại khi điều kiện storage cho phép.

Do đó, **tên** và liên kết claim là ổn định, còn **UID, IP, thời điểm chạy và node** có thể thay đổi. Client phải có reconnect/retry và không giữ Pod IP cũ như một địa chỉ bất biến.

---

## 3. Cấu trúc `updateStrategy` của StatefulSet

Trong StatefulSet, chiến lược cập nhật nằm tại:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 0
```

Đây là **mảnh manifest**, không phải tài nguyên độc lập.

### 3.1. Hai chiến lược chính

| `type` | Hành vi khi `spec.template` đổi | Người vận hành điều khiển bằng |
| --- | --- | --- |
| `RollingUpdate` | Controller tự thay các Pod trong tập được phép, theo thứ tự StatefulSet | `rollingUpdate.partition`, template và health |
| `OnDelete` | Controller **không tự thay** Pod hiện tại chỉ vì template đổi | Chủ động xóa Pod cụ thể; controller tái tạo Pod theo template mới |

Mặc định, StatefulSet dùng `RollingUpdate` nếu không cấu hình chiến lược khác. Với các bài triển khai thực tế, nên ghi rõ strategy để người review biết ý định.

### 3.2. Update template khác scale replicas

Các trường trong StatefulSet có vai trò khác:

```yaml
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: app
          image: example.invalid/app:v2
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 2
```

- Đổi `spec.template` (image, env, command, Pod labels/annotations...) tạo ý định **revision mới**.
- Đổi `spec.replicas` tạo ý định **tăng/giảm số Pod**.
- Đổi `updateStrategy.rollingUpdate.partition` quyết định **ordinal nào được cập nhật** sang template mới.
- Đổi `volumeClaimTemplates` không phải thao tác nâng schema PVC thông thường và nhiều trường có tính bất biến; cần kế hoạch storage riêng.

Không nhầm với Deployment: Deployment thường dùng `spec.strategy`, còn StatefulSet dùng **`spec.updateStrategy`**. StatefulSet cũng không có `progressDeadlineSeconds` như Deployment để suy ra một deadline rollout tương tự.

### 3.3. `partition` là ngưỡng ordinal, không phải phần trăm

Định nghĩa cốt lõi:

> Với `RollingUpdate`, các Pod có ordinal **lớn hơn hoặc bằng `partition`** thuộc tập được cập nhật sang `spec.template` mới; các Pod có ordinal **nhỏ hơn `partition`** tiếp tục ở revision cũ khi template thay đổi.

Với mặc định `store-0`, `store-1`, `store-2`:

| `partition` | Pod được cập nhật khi template đổi | Pod được giữ ở revision cũ |
| ---: | --- | --- |
| `3` | Không Pod nào trong ba Pod | `store-0`, `store-1`, `store-2` |
| `2` | `store-2` | `store-0`, `store-1` |
| `1` | `store-2`, rồi `store-1` | `store-0` |
| `0` | `store-2`, `store-1`, `store-0` | Không Pod nào bị giữ chỉ do partition |

Nếu `partition` **lớn hơn số replicas** trong trường hợp ordinal mặc định bắt đầu từ 0, không có Pod nào đủ ngưỡng để rollout; đây là một cách “đóng băng” cập nhật template. Với StatefulSet có `.spec.ordinals.start` khác 0, cần so sánh với **ordinal thực**, không suy ra tập cập nhật chỉ từ số replicas.

### 3.4. Partition không phải số lượng bản sao mới

Một nhầm lẫn thường gặp:

```yaml
replicas: 5
rollingUpdate:
  partition: 2
```

**Không** có nghĩa “chỉ cập nhật 2 Pod”. Với ordinal mặc định `0..4`, các Pod đủ ngưỡng là `2,3,4` — tức **ba Pod**. Partition là điểm cắt ordinal:

```text
0, 1  |  2, 3, 4
old   |  eligible for new template
```

Vì thế phải tính dựa trên ordinal, không dựa theo số `partition` như một `maxSurge` hay phần trăm canary.

---

## 4. RollingUpdate thay Pod theo thứ tự nào?

Khi `spec.template` thay đổi và `type: RollingUpdate`, StatefulSet controller thường cập nhật **từ ordinal lớn nhất xuống ordinal nhỏ nhất** trong phần không bị partition chặn.

Với ba Pod:

```mermaid
flowchart TD
    A["Template v2 được apply"] --> P{"partition = 0?"}
    P -->|Có| T2["Thay store-2 bằng revision v2"]
    T2 --> R2{"store-2 Running và Ready, đủ minReadySeconds?"}
    R2 -->|Chưa| HOLD2["Chờ, không cập nhật store-1"]
    HOLD2 --> R2
    R2 -->|Đạt| T1["Thay store-1 bằng revision v2"]
    T1 --> R1{"store-1 Running/Ready?"}
    R1 -->|Chưa| HOLD1["Chờ, không cập nhật store-0"]
    HOLD1 --> R1
    R1 -->|Đạt| T0["Thay store-0 bằng revision v2"]
    T0 --> R0{"store-0 Running/Ready?"}
    R0 -->|Đạt| DONE["Hoàn tất theo các điều kiện controller"]
```

Sơ đồ giả sử Pod template đang hợp lệ, ba Pod đã tồn tại, update strategy là RollingUpdate và không có các cơ chế đặc biệt ảnh hưởng thứ tự. Controller xử lý bất đồng bộ; không coi thời điểm xử lý chính xác từng giây là cố định.

### 4.1. `OrderedReady` nghĩa là gì?

`podManagementPolicy: OrderedReady` là chính sách mặc định cho nhiều hoạt động quản lý Pod của StatefulSet. Nó giúp tạo/scale với thứ tự và điều kiện chờ. Khi RollingUpdate thay Pod, controller đợi Pod đã cập nhật **Running và Ready** trước khi sang Pod có ordinal thấp hơn.

**Nguy cơ:** Một Pod v2 không Ready sẽ chặn tiến độ rollout sang các ordinal còn lại. Đây là tính năng an toàn ở cấp workload availability, nhưng nó không đảm bảo dữ liệu đã đồng bộ hoàn toàn hoặc quorum đủ an toàn.

### 4.2. `podManagementPolicy: Parallel` có làm RollingUpdate song song không?

Không theo cách thường bị hiểu nhầm. `podManagementPolicy: Parallel` chủ yếu thay đổi cách StatefulSet tạo/xóa Pod trong một số hoạt động scale, **không biến RollingUpdate có thứ tự thành cập nhật đồng thời mọi ordinal**.

Nếu muốn cập nhật có kiểm soát, phải thiết kế bằng `updateStrategy`, partition, kiểm tra readiness và, nếu nền tảng cho phép, tham số tăng tốc được hỗ trợ theo phiên bản. Không chỉ đặt `Parallel` rồi giả định các Pod tự rollout song song.

### 4.3. `minReadySeconds` là lớp bảo vệ bổ sung

Ví dụ:

```yaml
spec:
  minReadySeconds: 10
```

Giá trị này yêu cầu Pod mới duy trì trạng thái Ready đủ khoảng thời gian tối thiểu trước khi được tính Available cho tiến trình liên quan. Điều đó giúp tránh trường hợp probe vừa xanh trong một khoảnh khắc rồi hỏng ngay.

Nhưng **Ready không đồng nghĩa leader ổn định hoặc dữ liệu đã replicate xong**. Với database/broker, cần health endpoint hoặc bước xác minh từ hệ thống ứng dụng.

### 4.4. Không có đảm bảo zero downtime tuyệt đối

Ngay cả khi update từng Pod:

- Một cụm hai thành viên không có quorum dự phòng có thể bị gián đoạn.
- Pod mới có thể Ready nhưng chưa bắt kịp bản sao dữ liệu.
- Storage attach/detach mất thời gian.
- Client giữ connection tới Pod cũ có thể bị reset.
- Pod đang là leader có thể cần chuyển vai trò trước khi terminate.
- Chính sách rollout chỉ kiểm tra tín hiệu Kubernetes được cung cấp, không kiểm tra transaction consistency.

**Nên coi StatefulSet RollingUpdate là cơ chế thực thi từng bước**, không phải chứng nhận HA/durability.

---

## 5. Partition như công cụ staged rollout

Partition giúp biến “cập nhật tất cả Pod” thành **nhiều chặng có thể quan sát**.

Giả sử StatefulSet có ba Pod `web-0`, `web-1`, `web-2` đang ở v1:

```text
Bắt đầu:
web-0 = v1
web-1 = v1
web-2 = v1
```

Người vận hành cập nhật Pod template lên v2, nhưng giữ:

```yaml
rollingUpdate:
  partition: 3
```

Các Pod cũ được giữ nguyên:

```text
partition = 3
web-0 = v1
web-1 = v1
web-2 = v1
```

Tiếp theo hạ partition lần lượt:

```text
partition = 2
web-0 = v1
web-1 = v1
web-2 = v2  ← xác minh trước khi tiếp tục

partition = 1
web-0 = v1
web-1 = v2  ← xác minh
web-2 = v2

partition = 0
web-0 = v2  ← xác minh
web-1 = v2
web-2 = v2
```

### 5.1. Điểm mạnh của cách phân chặng

- Tạm giữ một số ordinal ở revision đã biết tốt.
- Tạo một chặng **quan sát thực tế** trước khi hạ partition tiếp.
- Kiểm tra kết quả tương thích protocol, metrics, replication, readiness sau từng Pod.
- Có thể điều phối việc nâng version với bước migration/config bên ngoài.

### 5.2. Giới hạn quan trọng

Partition **không phải** cơ chế canary traffic theo phần trăm. Nếu chỉ `web-2` chạy v2, nó có thể nhận ít hoặc nhiều request tùy Service, client, topology và loại ứng dụng.

Partition cũng không hiểu **leader/follower**. Nếu replica ordinal cao nhất đang là leader, việc nâng nó đầu tiên có thể gây failover; muốn an toàn cần ứng dụng/operator kiểm tra vai trò và cơ chế drain/leadership transfer.

**Canary ở đây là canary theo *ordinal/revision***, không tự bảo đảm canary theo phần trăm traffic hay theo mức độ ảnh hưởng nghiệp vụ.

### 5.3. Pod dưới partition vẫn giữ revision cũ khi bị thay thế

Với StatefulSet có partition, các Pod dưới ngưỡng thường được tạo lại theo **revision cũ** tương ứng nếu bị xóa, để giữ cam kết staged rollout. Đừng xóa `web-0` khi `partition: 2` rồi kỳ vọng nó được nâng v2; nó được giữ ở revision cũ theo chính sách.

Ngược lại, Pod có ordinal từ partition trở lên được tạo với revision mới theo tiến trình update. Hãy kiểm tra trực tiếp template/container image hoặc dấu revision của từng Pod, không chỉ số Pod hiện có.

---

## 6. Thực hành: một StatefulSet ba replica cập nhật v1 → v2

Phần lab dùng ứng dụng HTTP NGINX chỉ để **quan sát thứ tự rollout**, không đại diện cho hệ thống database thật. Mỗi Pod trả về **tên Pod và dấu phiên bản**; vì vậy bạn có thể xác nhận chính xác ordinal nào đang chạy `v1` hay `v2`.

> **Giới hạn an toàn:** Chạy trên cluster thử nghiệm và namespace chỉ dành riêng cho bài. Kiểm tra context, RBAC, quota và node resources. Bài lab **không dùng PVC** để tránh yêu cầu StorageClass; không diễn giải nó như bằng chứng dữ liệu stateful đã được bảo vệ. Mục PVC thực tế nằm ở phần sau.

### 6.1. Kiểm tra đích cluster

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create statefulsets.apps -n sts-rollout-lab
kubectl auth can-i create services -n sts-rollout-lab
```

Đảm bảo đang kết nối **đúng cluster**. Quyền API không đảm bảo admission, capacity hay image pull; nếu thiếu quyền, không cố vượt chính sách.

Tạo namespace riêng:

```bash
kubectl create namespace sts-rollout-lab
kubectl get namespace sts-rollout-lab
```

Nếu namespace đã tồn tại và bạn không biết ai đang dùng, **không xóa hoặc ghi đè**. Hãy dùng namespace lab khác đã được cấp quyền và thay mọi tên trong ví dụ.

### 6.2. Manifest headless Service, client Service và StatefulSet

Lưu file `stateful-rollout.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: rollout-web-headless
  namespace: sts-rollout-lab
  labels:
    app: rollout-web
spec:
  clusterIP: None
  selector:
    app: rollout-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: rollout-web
  namespace: sts-rollout-lab
  labels:
    app: rollout-web
spec:
  type: ClusterIP
  selector:
    app: rollout-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: rollout-web
  namespace: sts-rollout-lab
  labels:
    app: rollout-web
spec:
  serviceName: rollout-web-headless
  replicas: 3
  podManagementPolicy: OrderedReady
  minReadySeconds: 5
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: rollout-web
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 3
  template:
    metadata:
      labels:
        app: rollout-web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:stable-alpine
          command:
            - /bin/sh
            - -ec
          args:
            - |
              printf 'pod=%s\nrelease=%s\n' "$HOSTNAME" "$RELEASE_ID" \
                > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          env:
            - name: RELEASE_ID
              value: "v1"
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

**Vì sao không có `volumeClaimTemplates`?** Bài này cô lập hành vi **RollingUpdate/partition**. Nếu thêm PVC, kết quả còn phụ thuộc StorageClass/CSI và chính sách PV. Đối với dữ liệu bền vững thực tế, phải bổ sung PVC và kiểm chứng nội dung sống qua Pod replacement trước khi xem xét release production.

**Vì sao có hai Service?**

- `rollout-web-headless`: dùng làm `serviceName` của StatefulSet để hỗ trợ tên DNS từng Pod.
- `rollout-web`: Service `ClusterIP` bình thường cho client gửi HTTP đến các Pod Ready, không cần biết Pod nào.

Hai Service cùng chọn Pod qua `app: rollout-web`. Tên Service khớp tên StatefulSet **không tạo quan hệ tự động**; quan hệ nằm ở `spec.serviceName`, selectors và Pod labels.

**Vì sao dùng `partition: 3` lúc đầu?** Khi tạo StatefulSet lần đầu, ba Pod được tạo theo template v1. Việc đặt partition bằng 3 giúp **đóng băng cập nhật tự động về sau** khi bạn thay template lên v2, cho tới khi chủ động giảm ngưỡng.

**Lưu ý security:** Image NGINX chuẩn thường chạy với quyền mặc định và cần quyền ghi file/port theo cách đóng gói. Đây là lab, không phải cấu hình production theo Pod Security Restricted. Ở môi trường có admission yêu cầu non-root/read-only filesystem, dùng image được phê duyệt, cấu hình port/volume writable và `securityContext` đúng thay vì tắt policy. Với production nên pin image theo digest, không dựa vào tag `stable-alpine`.

### 6.3. Kiểm tra và apply

```bash
kubectl apply --dry-run=client -f stateful-rollout.yaml
kubectl apply --dry-run=server -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml
```

Server dry-run dùng quyền/validation/admission ở cluster nhưng không tạo Pod thật. Vì namespace đã có từ bước trước, tránh vấn đề dry-run tạo namespace nhưng các resource phụ thuộc lại không thấy namespace.

Kiểm tra:

```bash
kubectl -n sts-rollout-lab get statefulsets,services,pods -o wide
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
kubectl -n sts-rollout-lab describe statefulset rollout-web
kubectl -n sts-rollout-lab get events --sort-by=.lastTimestamp
```

Đợi ba Pod Ready:

```bash
kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-0 --timeout=180s

kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-1 --timeout=180s

kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-2 --timeout=180s
```

Với `OrderedReady`, Pod `rollout-web-1` thông thường được tạo sau khi `rollout-web-0` đạt điều kiện cần thiết, và `rollout-web-2` sau `rollout-web-1`. Thời gian tạo Pod và thời điểm nhận trạng thái phụ thuộc controller/kubelet.

### 6.4. Xác minh tên Pod và bản v1

```bash
kubectl -n sts-rollout-lab get pods -l app=rollout-web -o wide

kubectl -n sts-rollout-lab exec rollout-web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-2 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Kết quả mong đợi:

```text
pod=rollout-web-0
release=v1

pod=rollout-web-1
release=v1

pod=rollout-web-2
release=v1
```

Đây là ba lần xuất nội dung từ ba Pod; đầu ra trên chỉ minh họa, mỗi lệnh trả hai dòng của Pod đó.

Kiểm tra trạng thái StatefulSet:

```bash
kubectl -n sts-rollout-lab get statefulset rollout-web

kubectl -n sts-rollout-lab get statefulset rollout-web \
  -o jsonpath='{.status.readyReplicas}{" ready\n"}{.status.currentRevision}{" current\n"}{.status.updateRevision}{" update\n"}'
```

Khi chưa cập nhật template, `currentRevision` và `updateRevision` thường trỏ tới cùng revision; khi có staged update, chúng có thể khác nhau.

---

## 7. Quan sát DNS ổn định và đường client Service

### 7.1. Tạo client Pod

Dùng BusyBox cho các lệnh DNS/HTTP đơn giản:

```bash
kubectl -n sts-rollout-lab run probe-client \
  --image=busybox:1.36 \
  --restart=Never --command -- sleep 3600

kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/probe-client --timeout=120s
```

Nếu Pod client không chạy do image, quota hay policy, hãy đọc Events trước khi kết luận Service lỗi.

### 7.2. Kiểm tra DNS từng ordinal

```bash
kubectl -n sts-rollout-lab exec probe-client -- \
  nslookup rollout-web-0.rollout-web-headless

kubectl -n sts-rollout-lab exec probe-client -- \
  nslookup rollout-web-1.rollout-web-headless

kubectl -n sts-rollout-lab exec probe-client -- \
  nslookup rollout-web-2.rollout-web-headless
```

Tên đầy đủ nếu cluster domain dùng mặc định:

```text
rollout-web-0.rollout-web-headless.sts-rollout-lab.svc.cluster.local
```

Các truy vấn từ Pod cùng namespace thường phân giải được dạng ngắn `rollout-web-0.rollout-web-headless`. Nếu DNS không phân giải ngay lúc mới tạo, xem readiness, CoreDNS, service/headless endpoints và negative DNS cache; đừng nhầm DNS propagation delay với dữ liệu bị mất.

### 7.3. Gọi trực tiếp từng thành viên

```bash
kubectl -n sts-rollout-lab exec probe-client -- \
  wget -qO- http://rollout-web-0.rollout-web-headless/

kubectl -n sts-rollout-lab exec probe-client -- \
  wget -qO- http://rollout-web-1.rollout-web-headless/

kubectl -n sts-rollout-lab exec probe-client -- \
  wget -qO- http://rollout-web-2.rollout-web-headless/
```

Ba lệnh trên chứng minh mỗi Pod có DNS identity và có khả năng trả HTTP từ client lab. Chúng chưa chứng minh replication/quorum vì ứng dụng trong ví dụ chỉ là web server độc lập.

### 7.4. Gọi Service cân bằng thông thường

```bash
kubectl -n sts-rollout-lab exec probe-client -- \
  wget -qO- http://rollout-web/

kubectl -n sts-rollout-lab get endpointslices \
  -l kubernetes.io/service-name=rollout-web -o yaml
```

`rollout-web` là ClusterIP Service, có thể chọn các Pod Ready. Không có bảo đảm mỗi HTTP request liên tiếp sẽ đến Pod khác nhau. Muốn kiểm chứng tất cả ordinal, dùng DNS riêng như mục 7.3 và trạng thái EndpointSlice thay vì suy luận từ vài request cân bằng tải.

### 7.5. Không xóa Service headless giữa rollout

StatefulSet vẫn có thể duy trì Pod khi headless Service gặp lỗi, nhưng các thành viên có thể mất tên DNS danh tính và discovery cụm. Trong môi trường stateful, xóa Service headless hoặc đổi `serviceName` không phải thao tác release bình thường.

Bảo đảm DNS/Service tồn tại và monitor khả năng discovery trước khi hạ partition vào bước tiếp theo.

---

## 8. Chặng 1: thay template lên v2 nhưng giữ `partition: 3`

### 8.1. Sửa duy nhất dấu release trong manifest

Trong `stateful-rollout.yaml`, giữ `partition: 3` và thay:

```diff
           env:
             - name: RELEASE_ID
-              value: "v1"
+              value: "v2"
```

Đây là trích đoạn diff, không phải YAML độc lập.

Chạy:

```bash
kubectl diff -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml

kubectl -n sts-rollout-lab get statefulset rollout-web -o yaml
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
```

### 8.2. Điều gì xảy ra?

- StatefulSet nhận **template mới có `RELEASE_ID=v2`**.
- Controller có revision mới tương ứng.
- Partition bằng 3, nhưng các Pod hiện có chỉ có ordinal `0`, `1`, `2`.
- **Không Pod nào có ordinal ≥ 3**, nên controller **chưa thay** bất kỳ Pod nào chỉ do update template.

Trạng thái mong đợi:

```text
rollout-web-0 → v1
rollout-web-1 → v1
rollout-web-2 → v1

spec.template của StatefulSet → v2
updateStrategy.partition       → 3
```

Hãy kiểm chứng, không chỉ tin bảng:

```bash
kubectl -n sts-rollout-lab exec rollout-web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-2 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Nếu cả ba vẫn trả `release=v1`, bạn đã thấy template v2 được khai báo nhưng chưa được đưa vào các Pod hiện có do partition.

### 8.3. Kiểm tra ControllerRevision

```bash
kubectl -n sts-rollout-lab get controllerrevisions.apps
kubectl -n sts-rollout-lab describe statefulset rollout-web
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
```

StatefulSet thường dùng ControllerRevision để ghi nhận lịch sử template/update; các Pod mang label `controller-revision-hash` giúp xác định chúng đang thuộc revision nào.

Có thể đọc:

```bash
kubectl -n sts-rollout-lab get sts rollout-web \
  -o jsonpath='{.status.currentRevision}{"\n"}{.status.updateRevision}{"\n"}'
```

Khi mới thay template, `updateRevision` có thể khác `currentRevision`, dù tất cả Pod vẫn đang ở v1. **Không coi `spec.template` của StatefulSet là bằng chứng rằng mỗi Pod đang chạy phiên bản đó.**

### 8.4. Có nên xem `kubectl rollout status` là đủ?

Không. Với **partitioned update**, trạng thái rollout có ý nghĩa theo tập Pod mà controller hiện được phép cập nhật. Dù một công cụ báo hoàn tất hoặc không báo lỗi, bạn vẫn phải ghi nhận:

- Partition hiện là bao nhiêu.
- Ordinal nào thật sự chạy revision mới.
- `currentRevision`, `updateRevision`, `updatedReplicas`.
- Readiness và kiểm thử ứng dụng của từng ordinal.

Đặc biệt `partition: 3` trong lab có thể giữ **cả ba Pod cũ**. Vì thế thông báo rollout chung không thay bảng kiểm chứng từng Pod.

---

## 9. Chặng 2: `partition: 2` — cập nhật đúng ordinal cao nhất

### 9.1. Thay partition theo nguồn YAML

Trong `stateful-rollout.yaml`:

```diff
   updateStrategy:
     type: RollingUpdate
     rollingUpdate:
-      partition: 3
+      partition: 2
```

Giữ `RELEASE_ID: v2`. Chạy:

```bash
kubectl diff -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml

kubectl -n sts-rollout-lab get pods -l app=rollout-web -w
```

Có thể chạy theo dõi trong một terminal riêng, ngắt `-w` bằng `Ctrl+C` sau khi quan sát.

### 9.2. Kết quả mong đợi

StatefulSet controller cập nhật `rollout-web-2`, vì đó là Pod duy nhất có ordinal ≥ 2:

```text
rollout-web-0 → v1
rollout-web-1 → v1
rollout-web-2 → v2
```

Việc thay Pod có thể làm tên `rollout-web-2` **giữ nguyên**, trong khi Pod UID, IP, node và thời gian khởi chạy thay đổi. Đừng dựa vào tên không đổi để kết luận Pod chưa bị thay.

Đọc chính xác:

```bash
kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-2 --timeout=180s

kubectl -n sts-rollout-lab exec rollout-web-2 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Ngoài `Ready`, chờ đủ `minReadySeconds` và xem status controller nếu muốn xác nhận chặng update hoàn tất. Các dấu `v1/v2` trả về trong ví dụ là tín hiệu **mức ứng dụng lab**, không chỉ trường Kubernetes.

### 9.3. Tại sao nên dừng ở chặng này?

Với workload stateful thực tế, trước khi nâng thành viên thứ hai cần kiểm tra:

1. Phiên bản v2 có bắt tay protocol với các thành viên v1 không?
2. Replica v2 đã bắt kịp replication/log chưa?
3. Quorum còn đủ nếu thêm một replica bị gián đoạn?
4. Pod mới có gắn **đúng PVC** theo ordinal, không gắn nhầm dữ liệu?
5. Chỉ số latency, error rate, CPU/memory, disk I/O, replication lag có bình thường?
6. Có thay đổi schema/protocol không tương thích với các replica v1?
7. Tên DNS và Service endpoint của Pod mới hoạt động?
8. Rollback v2 → v1 có được ứng dụng cho phép khi dữ liệu đã bị ghi theo format mới?

**Readiness xanh là điều kiện cần, không luôn là điều kiện đủ.** Một database replica có thể trả TCP 200 hoặc một HTTP health endpoint chung nhưng vẫn chưa đồng bộ xong hoặc không an toàn để nhận write.

---

## 10. Chặng 3 và 4: `partition: 1` rồi `0`

### 10.1. Hạ partition xuống 1

Sửa trong manifest:

```yaml
updateStrategy:
  type: RollingUpdate
  rollingUpdate:
    partition: 1
```

Áp dụng:

```bash
kubectl diff -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml

kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-1 --timeout=180s

kubectl -n sts-rollout-lab exec rollout-web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Lúc này kỳ vọng:

```text
rollout-web-0 → v1
rollout-web-1 → v2
rollout-web-2 → v2
```

Không nên hạ partition tiếp nếu `rollout-web-1` chưa Ready, đang crash hoặc ứng dụng báo replication/quorum chưa an toàn.

### 10.2. Hạ partition xuống 0

Sau khi kiểm thử chặng 1 đạt yêu cầu, sửa:

```yaml
updateStrategy:
  type: RollingUpdate
  rollingUpdate:
    partition: 0
```

Áp dụng và kiểm tra:

```bash
kubectl diff -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml

kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-0 --timeout=180s

kubectl -n sts-rollout-lab get sts rollout-web
kubectl -n sts-rollout-lab get pods -l app=rollout-web -o wide
```

Đọc trạng thái cả ba:

```bash
kubectl -n sts-rollout-lab exec rollout-web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-2 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Mong đợi:

```text
rollout-web-0 → v2
rollout-web-1 → v2
rollout-web-2 → v2
```

Kiểm tra ControllerRevision/status:

```bash
kubectl -n sts-rollout-lab get sts rollout-web \
  -o jsonpath='{.status.replicas}{" replicas\n"}{.status.readyReplicas}{" ready\n"}{.status.updatedReplicas}{" updated\n"}{.status.currentRevision}{" current\n"}{.status.updateRevision}{" update\n"}'

kubectl -n sts-rollout-lab get controllerrevisions.apps
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
```

Khi mọi Pod đã về revision mới và controller đã quan sát đầy đủ, `currentRevision` và `updateRevision` thường hội tụ. Đọc `status` sau khi controller có thời gian cập nhật, không đòi các trường phản ánh tức thời ngay sau `apply`.

### 10.3. Bảng ghi nhận theo chặng

| Chặng | Template khai báo | Partition | `web-0` | `web-1` | `web-2` | Quyết định tiếp theo |
| --- | --- | ---: | --- | --- | --- | --- |
| A | v1 | 3 | v1 | v1 | v1 | Ghi baseline |
| B | v2 | 3 | v1 | v1 | v1 | Chỉ chuẩn bị revision |
| C | v2 | 2 | v1 | v1 | v2 | Test phiên bản mới đầu tiên |
| D | v2 | 1 | v1 | v2 | v2 | Kiểm tra nhóm v2 lớn hơn |
| E | v2 | 0 | v2 | v2 | v2 | Test toàn bộ cụm và ghi kết quả |

Bảng này áp dụng cho mặc định ordinal 0–2, các Pod đều khỏe và không có controller/operator ngoài thay template. Trong hệ thống sản xuất, không hạ partition chỉ vì đủ Pod: cần tiêu chí nghiệp vụ, replication và duyệt thay đổi.

---

## 11. `OnDelete`: khi muốn người vận hành quyết định từng Pod

Một lựa chọn khác là:

```yaml
spec:
  updateStrategy:
    type: OnDelete
```

Với `OnDelete`, việc apply Pod template mới **không tự yêu cầu StatefulSet thay toàn bộ Pod cũ**. Người vận hành chủ động xóa Pod được chọn; StatefulSet controller tạo lại Pod đó theo template đã được khai báo và quy tắc của controller.

### 11.1. Quy trình OnDelete khái niệm

Giả sử Pod `store-0`, `store-1`, `store-2` đang ở v1. Sau khi cập nhật template lên v2, bạn lần lượt:

1. Xác minh topology/quorum; chọn thành viên an toàn để dừng.
2. Chuyển leader nếu cần và bảo đảm ứng dụng drain/flush.
3. Xóa **một** Pod được chọn.
4. Chờ Pod cùng tên được tạo lại với revision mới.
5. Kiểm tra PVC, readiness, replication, transaction và metrics.
6. Tiếp tục với Pod tiếp theo khi đã đủ điều kiện.

Các lệnh sau **chỉ dành cho cluster lab hoặc theo change plan được duyệt**:

```bash
kubectl -n sts-rollout-lab get pods -l app=rollout-web
kubectl -n sts-rollout-lab delete pod rollout-web-2
kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-2 --timeout=180s
```

Để thử thật, trước hết phải **chuyển StatefulSet sang `OnDelete`** và có template mới. Đừng áp dụng những lệnh này trong bài RollingUpdate khi không định thử xóa Pod.

### 11.2. RollingUpdate với partition hay OnDelete?

| Tiêu chí | RollingUpdate + partition | OnDelete |
| --- | --- | --- |
| Controller tự cập nhật | Có, trong tập ordinal ≥ partition | Không, cần xóa Pod |
| Kiểm soát theo chặng | Hạ partition theo từng ordinal/nhóm | Chọn Pod cần xóa theo kế hoạch |
| Thứ tự mặc định | Ordinal cao → thấp trong rollout | Phụ thuộc Pod bạn chủ động xóa |
| Giữ subset phiên bản cũ | Có, bằng partition | Có, khi chưa xóa Pod |
| Phù hợp với | Staged rollout có thứ tự và gates quan sát | Nâng cấp cần quy trình app-specific theo vai trò/leader |
| Rủi ro | Hạ partition khi chưa kiểm tra; readiness sai | Xóa nhầm leader/Pod; thiếu tự động hóa, khó audit |
| Cách hoàn tất | Hạ partition về mức bao trùm mọi ordinal | Thay từng Pod theo change plan |

**OnDelete không tự giải quyết an toàn leader/quorum.** Nó chỉ chuyển quyết định “thay Pod nào, khi nào” sang người vận hành hoặc operator.

### 11.3. Đổi strategy có phải thay phiên bản ứng dụng?

Không. Strategy mô tả **cách áp dụng template vào Pod**. Bạn vẫn phải thay `spec.template` để có revision v2. Chỉ chuyển `RollingUpdate` sang `OnDelete` khi template không đổi không tự khiến ứng dụng chạy phiên bản mới.

Trên cluster production, đừng vừa thay strategy vừa nâng schema/dữ liệu mà không có kế hoạch phân quyền, health checks và rollback rõ ràng.

---

## 12. Trạng thái và revision: cách chứng minh Pod đã cập nhật

### 12.1. Không đủ nếu chỉ đọc `spec.template`

StatefulSet có thể mang template v2 nhưng partition vẫn giữ Pod v1. Cần phân biệt:

| Trường/tín hiệu | Nó trả lời |
| --- | --- |
| `spec.template` | Template **mong muốn mới nhất** của StatefulSet |
| `spec.updateStrategy` | Cách controller áp dụng template vào Pod |
| `status.currentRevision` | Revision đại diện cho trạng thái hiện hành/nhóm Pod cũ theo controller |
| `status.updateRevision` | Revision của template đang được cập nhật |
| `status.updatedReplicas` | Số Pod quan sát được theo revision cập nhật |
| `status.readyReplicas` | Số Pod đạt Ready |
| Label Pod `controller-revision-hash` | Pod gắn với ControllerRevision nào |
| Pod container `image`, `env` | Giá trị template **đang chạy trên Pod** |
| Probe và app response | Thành viên mới có thể phục vụ và đáp ứng điều kiện kiểm tra? |

Không coi `status.updatedReplicas=1` đồng nghĩa “cụm dữ liệu đã an toàn”; đó là số lượng object theo revision, không phải chỉ số replication lag/quorum.

### 12.2. Lệnh điều tra trạng thái

```bash
kubectl -n sts-rollout-lab get sts rollout-web -o yaml
kubectl -n sts-rollout-lab describe sts rollout-web

kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
kubectl -n sts-rollout-lab get controllerrevisions.apps

kubectl -n sts-rollout-lab get pod rollout-web-2 \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.containers[0].image}{"\n"}'
```

Để kiểm tra env:

```bash
kubectl -n sts-rollout-lab exec rollout-web-2 -c nginx -- \
  sh -c 'printf "RELEASE_ID=%s\n" "$RELEASE_ID"'
```

Nếu image tối giản không có shell, dùng biểu diễn Pod JSON/YAML hoặc endpoint ứng dụng chuyên dụng. Lệnh `exec` cần quyền RBAC riêng trên `pods/exec`, không tự có vì được phép `get pods`.

### 12.3. `kubectl rollout status` không thay phép thử dữ liệu

Bạn có thể thử:

```bash
kubectl -n sts-rollout-lab rollout status \
  statefulset/rollout-web --timeout=180s
```

Ý nghĩa thông báo tùy trạng thái StatefulSet, phân vùng update và phiên bản công cụ. Dù báo complete, vẫn kiểm tra **partition, ordinal revision, readiness và nghiệp vụ**. Nếu Pod mới Ready nhưng database không đồng bộ, Kubernetes không tự biết đây là rollout không an toàn.

### 12.4. `kubectl rollout history` và rollback

StatefulSet lưu revision ở dạng ControllerRevision theo giới hạn `revisionHistoryLimit`. Tùy version/khả năng công cụ, các lệnh rollout có thể hỗ trợ xem lịch sử và quay lại revision:

```bash
kubectl -n sts-rollout-lab rollout history statefulset/rollout-web
```

Tuy nhiên, **khả năng quay lại Pod template không đồng nghĩa rollback dữ liệu**. Một image cũ có thể không đọc được storage format mới; quá trình migrate schema có thể không đảo ngược.

Không đặt `revisionHistoryLimit: 0` trong production chỉ vì muốn tiết kiệm object mà chưa đánh giá tác động tới khả năng quay lại revision.

---

## 13. PVC và dữ liệu bền vững khi cập nhật StatefulSet

### 13.1. `volumeClaimTemplates` cấp PVC theo ordinal

Một StatefulSet dữ liệu thường khai báo:

```yaml
spec:
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
```

Trong Pod template, container mount claim đó bằng tên:

```yaml
volumeMounts:
  - name: data
    mountPath: /var/lib/app
```

Các đoạn này phải đặt **đúng vị trí trong StatefulSet spec**. Khi StatefulSet tên `store` tạo các Pod ordinal mặc định 0–2, các PVC thường có tên:

```text
data-store-0
data-store-1
data-store-2
```

PVC là tài nguyên namespaced; PV và storage backend có cơ chế/quyền riêng. StorageClass/CSI cần hỗ trợ provisioning và topology/attach phù hợp. Nếu không có StorageClass tương ứng, Pod có thể `Pending` hoặc `ContainerCreating`, không phải lỗi RollingUpdate.

### 13.2. RollingUpdate thay Pod, không chủ đích xóa dữ liệu

Khi controller thay `store-1`:

- Pod cũ kết thúc theo cơ chế lifecycle.
- Pod mới với cùng ordinal được tạo.
- PVC `data-store-1` vẫn là claim tương ứng theo cấu hình.
- CSI và scheduler cần gắn/mount volume đúng node và quyền access.
- Ứng dụng phải phục hồi dữ liệu/lock, đảm bảo không có writer cạnh tranh và kiểm tra consistency.

**Không kết luận dữ liệu bền vững chỉ vì PVC có tên ổn định.** Cần backup, kiểm tra restore, quy trình failover, đồng bộ replica và chính sách lưu trữ phù hợp với RPO/RTO.

### 13.3. PVC retention policy và rủi ro xóa dữ liệu

Trong các phiên bản Kubernetes hỗ trợ, StatefulSet có thể cấu hình `persistentVolumeClaimRetentionPolicy`:

```yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
```

Giữ `Retain` là cách thận trọng khi học/vận hành dữ liệu. Phải kiểm tra API support và chính sách thực của cluster; không chỉ dựa vào snippet.

- `whenDeleted`: liên quan hành vi giữ/xóa PVC khi StatefulSet bị xóa.
- `whenScaled`: liên quan PVC của các ordinal bị loại khi scale xuống.
- **PV reclaim policy** là lớp khác: nếu PVC bị xóa, storage backend có thể bị xử lý theo reclaim policy của PV/StorageClass, kể cả xóa đĩa thật.

**Không bao giờ xóa PVC để “sửa rollout bị kẹt” khi chưa có xác nhận dữ liệu và phương án khôi phục.**

### 13.4. Rủi ro thay đổi cấu trúc dữ liệu

Một image v2 có thể mở database file và nâng format nội bộ. Sau khi đã ghi dữ liệu mới, image v1 có thể **không đọc lại được**. Partition không ngăn tình huống này nếu bạn chọn Pod v2 đầu tiên và nó ghi dữ liệu không tương thích.

Trước khi nâng:

1. Xác nhận ma trận tương thích v1↔v2 và upgrade path được vendor hỗ trợ.
2. Backup có điểm phục hồi được kiểm thử.
3. Đảm bảo schema migration backward-compatible khi có mixed versions.
4. Đo replication lag/quorum và khả năng leader transfer.
5. Chuẩn bị rollback ứng dụng **và** data restore/fail-forward strategy.
6. Thử trên bản dữ liệu gần production trong môi trường tách biệt.

---

## 14. Khi rollout bị kẹt: vì sao sửa template chưa chắc đủ?

Đây là một **cạm bẫy StatefulSet quan trọng**.

### 14.1. Tình huống

Bạn có:

```text
store-0 = v1, Ready
store-1 = v1, Ready
store-2 = v1, Ready
```

Chuyển template lên v2 với `partition: 0`. StatefulSet bắt đầu từ `store-2`. Nhưng image v2 sai hoặc readiness luôn trả lỗi:

```text
store-2 = v2, NotReady
store-1 = v1, Ready
store-0 = v1, Ready
```

Vì update có thứ tự, controller chờ `store-2` Ready trước khi thay `store-1`. Rollout **bị kẹt**.

### 14.2. Vì sao revert template về v1 đôi khi không tự sửa?

StatefulSet có một hành vi cần chú ý trong tình huống **forced rollback**: khi một Pod đã được tạo theo template hỏng và không bao giờ Ready, chỉ sửa `spec.template` trở về bản tốt **có thể chưa đủ**. Controller vẫn có thể chờ Pod hỏng đạt Ready trước khi tiếp tục thao tác để hoàn nguyên.

Tài liệu Kubernetes về StatefulSet nêu tình huống này: sau khi revert về template tốt, người vận hành còn cần **xóa những Pod đã tạo theo revision hỏng** để controller tái tạo chúng theo template đã phục hồi.

### 14.3. Quy trình phục hồi có kiểm soát

**Bước 1 — Xác định Pod đang hỏng và nguyên nhân**

```bash
kubectl -n sts-rollout-lab get sts rollout-web -o yaml
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
kubectl -n sts-rollout-lab describe pod rollout-web-2
kubectl -n sts-rollout-lab get events --sort-by=.lastTimestamp
```

Đọc container image/env, Events, `lastState`, `restartCount`, readiness và revision hash. Trong database thật phải kiểm tra tình trạng dữ liệu/leader/quorum.

**Bước 2 — Khôi phục manifest nguồn về Pod template đã biết tốt**

Thay lại image/config/revision phù hợp và apply bằng quy trình review. Đừng “rollback” bằng cách xóa PVC hoặc xóa nguyên StatefulSet.

**Bước 3 — Nếu Pod hỏng vẫn không được controller tự thay và đã xác minh điều kiện an toàn, xóa đúng Pod đang mang revision hỏng**

Ví dụ trong **lab**:

```bash
kubectl -n sts-rollout-lab delete pod rollout-web-2
```

Controller sẽ tái tạo Pod cùng ordinal theo revision/template phù hợp. Với hệ thống có dữ liệu, việc xóa Pod phải đi kèm kiểm tra writer, failover, quorum, volume detach và backup; **không** xóa máy móc theo ví dụ.

**Bước 4 — Chờ và xác minh**

```bash
kubectl -n sts-rollout-lab get pods -l app=rollout-web -w
kubectl -n sts-rollout-lab describe sts rollout-web
kubectl -n sts-rollout-lab get events --sort-by=.lastTimestamp
```

Quan sát revision hash, readiness, dữ liệu trên PVC và application metrics trước khi tiếp tục.

### 14.4. Cần phân biệt lỗi template với lỗi storage

Nếu Pod hỏng vì `FailedAttachVolume`, `FailedMount` hoặc topology PV/node, việc revert image không nhất thiết giúp. Nếu Pod `OOMKilled`, tăng partition cũng không giải quyết mức memory. Hãy chẩn đoán nguyên nhân tại **tầng Pod, storage, image, readiness, network và ứng dụng**, rồi mới quyết định rollback hoặc sửa tiến trình.

---

## 15. Thực hành bổ sung: mô phỏng update không thể Ready

> **Tùy chọn, chỉ trên lab và sau khi hiểu phần 14.** Thao tác này cố tình tạo lỗi rollout để học cách giữ nguyên ordinal thấp, theo dõi Events và phục hồi. Không làm trên cụm database thực hoặc namespace shared.

### 15.1. Tạo một revision không thể Ready ở ordinal cao nhất

Bắt đầu từ trạng thái ba Pod v2 Ready; đặt `partition: 2`, rồi sửa readiness probe của **template StatefulSet** thành đường dẫn NGINX không tồn tại:

```diff
           readinessProbe:
             httpGet:
-              path: /
+              path: /this-path-does-not-exist
               port: http
```

Việc đổi Pod template tạo revision mới (giả sử v3 về mặt template), nhưng partition=2 chỉ cho phép controller cập nhật ordinal `2`.

```bash
kubectl diff -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml
kubectl -n sts-rollout-lab get pods -l app=rollout-web -w
```

Pod `rollout-web-2` có thể chạy NGINX nhưng không Ready vì endpoint trả 404; ordinal 0,1 vẫn dùng template trước đó. Khi probe không thể đạt, update bị kẹt tại Pod 2.

### 15.2. Chẩn đoán

```bash
kubectl -n sts-rollout-lab describe pod rollout-web-2
kubectl -n sts-rollout-lab get sts rollout-web -o yaml
kubectl -n sts-rollout-lab get events --sort-by=.lastTimestamp
```

Phân biệt:

- `Container Running`: process NGINX có thể đang chạy.
- `Readiness False`: controller chưa coi Pod đủ điều kiện update tiếp.
- `Liveness` trong ví dụ vẫn gọi `/`, nên container có thể không restart; việc **NotReady kéo dài** cũng đủ chặn rollout.
- Status của StatefulSet cho biết số Pod Ready, updated và revision đang xử lý.

### 15.3. Phục hồi

1. Sửa readiness path trong file về `/`.
2. Apply để template tốt được ghi vào StatefulSet.
3. Xác minh nếu `rollout-web-2` vẫn ở template hỏng và NotReady.
4. Nếu cần, trong lab xóa **đúng** `rollout-web-2` để controller tái tạo theo revision đã phục hồi.
5. Chờ Pod Ready và kiểm tra dấu release.
6. Chỉ khi đã khỏe mới hạ partition tiếp hoặc kết thúc lab.

**Không xóa PVC, không force delete Pod và không giảm ngưỡng sức khỏe giả** để làm chỉ số xanh. Với môi trường có quorum, thao tác phục hồi phải được quyết định theo trạng thái thành viên cụ thể.

---

## 16. Những giới hạn của phân vùng cập nhật với database/broker

### 16.1. Leader không nhất thiết là ordinal 0

Một số hệ thống gán vai trò primary/leader theo cơ chế bầu chọn động. Nếu `store-2` đang là leader, quy tắc StatefulSet cập nhật ordinal cao nhất trước **không biết** cần chuyển leader.

Do đó:

- Query ứng dụng để biết leader hiện tại.
- Thực hiện leadership transfer/drain khi sản phẩm hỗ trợ.
- Giữ đủ quorum và số replica khỏe theo tài liệu sản phẩm.
- Tránh xóa Pod duy nhất chứa dữ liệu chưa replicate.
- Chỉ thay Pod tiếp theo sau khi replication lag giảm dưới ngưỡng an toàn.

Kubernetes readiness probe có thể được tích hợp với điều kiện này, nhưng phải thiết kế thật, không giả định readiness mặc định của database đủ.

### 16.2. Mixed-version compatibility là yêu cầu bắt buộc

Trong các chặng partition `v1/v2`, cụm có thể tồn tại đồng thời hai phiên bản. Phải kiểm tra:

- Protocol giữa v1 và v2 có tương thích?
- Thành viên v1 có đọc được log/metadata do v2 ghi?
- Schema migration có thể thực hiện online mà cả hai phiên bản đọc/ghi an toàn?
- Nếu nâng một member trước, liệu nó có tự động nâng trạng thái toàn cluster không?
- Quá trình rollback có được vendor hỗ trợ sau bước đó?
- Client kết nối tới member cũ/new có chịu được thay đổi API?

**Partition không tạo ra khả năng tương thích phiên bản.** Nó chỉ giúp kiểm soát những Pod nào đang chạy template mới, cho phép phát hiện incompatibility sớm hơn nếu test đúng.

### 16.3. Storage topology và attach/detach

Pod được thay thế có thể cần gắn một PV vào node mới. Với StorageClass `WaitForFirstConsumer`, zone/placement và PVC binding có thể ảnh hưởng việc schedule.

Đặc biệt:

- Volume `ReadWriteOnce` thường có ràng buộc attach/mount thích hợp; không đồng nghĩa mọi node được mount đồng thời.
- Pod cũ đang terminate có thể giữ volume attach trong một khoảng, làm Pod mới chờ detach.
- PV bị ràng buộc availability zone có thể không mount được trên node ở zone khác.
- Thay Pod không phải migration dữ liệu tự động sang storage class mới.

Các lỗi này hiện ra trong Pod Events như `FailedMount`/`FailedAttachVolume` hoặc scheduling events; sửa readiness/partition không tự chữa đúng vấn đề storage.

### 16.4. PDB, update strategy và quorum

PodDisruptionBudget (PDB) giúp kiểm soát **một số gián đoạn chủ động đi qua Eviction API**, ví dụ node drain phù hợp. PDB không phải bảo đảm chống mọi lỗi node hay thay thế hoàn toàn điều kiện an toàn khi StatefulSet controller rollout.

Quorum phải được bảo vệ bằng thiết kế ứng dụng, chiến lược rollout, số replica và runbook. **Đừng suy ra PDB có `minAvailable` là đủ để đảm bảo cluster database không bao giờ mất quorum.**

---

## 17. Checklist cập nhật có kiểm soát trên production

Trước khi bắt đầu nâng StatefulSet có dữ liệu, cần một **runbook** với người phụ trách và điều kiện dừng rõ ràng.

### 17.1. Trước cập nhật

| Nhóm kiểm tra | Cần xác nhận |
| --- | --- |
| Phiên bản | Vendor hỗ trợ đường nâng v1→v2, có ma trận tương thích mixed-version |
| Dữ liệu | Backup gần nhất **đã thử restore**, xác định RPO/RTO và cách fail-forward |
| Quorum | Các replica khỏe, biết leader và số thành viên được phép gián đoạn |
| Replication | Lag, WAL/snapshot, follower health ở mức an toàn |
| PVC/PV | Các PVC đang Bound, reclaim/retention policy đã hiểu, đủ disk/free space |
| Cluster | Node capacity, topology, quota, scheduler và CNI/CSI bình thường |
| Manifest | `spec.template`, partition, resources, probes và image digest đã review |
| Security | Image trust, RBAC, Pod security, Secret và quyền volume |
| Monitoring | Metrics/alerts, log, traces và người giám sát trong lúc release |
| Rollback | Biết cách revert template, xử lý Pod hỏng, giới hạn không thể rollback dữ liệu |
| Thay đổi | Có lịch nâng, stakeholder thông báo, change record và tiêu chí abort |

### 17.2. Trong cập nhật

1. Ghi baseline của `currentRevision`, `updateRevision`, ordinal/version và trạng thái từng member.
2. Đặt partition đóng băng update, apply template mới có kiểm tra diff.
3. Hạ partition đến ordinal được chọn đầu tiên hoặc dùng `OnDelete` theo runbook ứng dụng.
4. Chờ kubelet/controller hội tụ, xem Pod Events nếu có delay.
5. Test read/write ở mức phù hợp, đo replication lag/quorum/leader và SLO.
6. Dừng nếu xuất hiện data inconsistency, replica không Ready, errors tăng hoặc lag vượt ngưỡng.
7. Chỉ hạ partition tiếp khi mọi tiêu chí đạt.
8. Sau khi toàn bộ Pod lên revision mới, xác nhận source Git, current/update revision và metrics dài hơn khoảng ổn định.

### 17.3. Khi cần dừng

Các tín hiệu dừng có thể gồm:

- Member v2 không thể tham gia cụm hoặc lag không giảm.
- Client write errors/latency tăng vượt SLO.
- Quorum không bảo đảm nếu gián đoạn tiếp theo.
- Data format đã thay đổi ngoài kế hoạch.
- PVC mount lỗi hoặc disk sắp đầy.
- Rollout bị kẹt bởi readiness/probe hoặc image.
- Có tín hiệu operator/reconciler khác đang tranh quyền update.

Không ép partition xuống 0 để “làm xong việc” khi chưa biết nguyên nhân. Dừng là kết quả đúng khi bằng chứng chưa đạt.

### 17.4. Sau cập nhật

- Tất cả Pod thuộc revision mong muốn, không còn member lạc phiên bản không chủ ý.
- PVC của từng ordinal được mount đúng và dữ liệu có thể đọc/ghi hợp lệ.
- Replication/quorum đạt tiêu chí, không có leader churn bất thường.
- Service DNS và request path hoạt động.
- Metrics, logs, alert và capacity không suy giảm.
- Nguồn manifest/Git và cluster thống nhất; không có drift do patch thủ công.
- Runbook ghi nhận các mốc, sự cố và bài học.

---

## 18. Troubleshooting theo từng tầng

### 18.1. Bộ lệnh chẩn đoán đầu tiên

```bash
kubectl -n sts-rollout-lab get sts rollout-web -o wide
kubectl -n sts-rollout-lab describe sts rollout-web

kubectl -n sts-rollout-lab get pods -l app=rollout-web -o wide
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels

kubectl -n sts-rollout-lab get controllerrevisions.apps
kubectl -n sts-rollout-lab get events --sort-by=.lastTimestamp

kubectl -n sts-rollout-lab describe pod rollout-web-2
kubectl -n sts-rollout-lab logs rollout-web-2 -c nginx --tail=100
```

Khi có lỗi đã restart container:

```bash
kubectl -n sts-rollout-lab logs rollout-web-2 \
  -c nginx --previous --tail=100
```

`--previous` chỉ có ích nếu phiên trước từng tồn tại và log còn trên node.

### 18.2. Bảng nguyên nhân gợi ý

| Triệu chứng | Cần kiểm tra | Ý nghĩa |
| --- | --- | --- |
| Đổi template nhưng không Pod nào đổi | Partition đang ≥ ordinal lớn nhất + 1 | Update bị đóng băng có chủ đích |
| Chỉ ordinal cao nhất được cập nhật | `partition` hiện đặt tại ordinal đó | Hành vi staged rollout |
| Pod cao nhất NotReady, các Pod khác không update | Readiness/image/storage/app của Pod cao nhất | RollingUpdate chờ điều kiện trước khi tiếp tục |
| Revert template nhưng Pod hỏng không tự phục hồi | Forced rollback limitation | Sau revert có thể cần xóa đúng Pod revision hỏng |
| `Pending`, `FailedScheduling` | Node resources, taints, affinity, PV topology | Pod chưa có node phù hợp |
| `ContainerCreating`, `FailedMount` | PVC/CSI/volume attach/detach | Chưa mount được storage |
| `ImagePullBackOff` | Image tag/digest, registry, pull secret | Container chưa chạy |
| `CrashLoopBackOff` | Process, OOM, config, probes | App restart nhiều lần |
| Pod Running nhưng không Ready | Readiness, init/startup, dependency | Không đáp ứng điều kiện controller |
| Pod v2 Ready nhưng replication lag cao | Database/broker application metrics | Kubernetes readiness chưa bao quát an toàn dữ liệu |
| DNS của member không phân giải | Headless Service, EndpointSlice, CoreDNS, readiness, cache | Không suy ra PVC đã mất |
| Pod khác node, không attach volume | CSI topology/ReadWriteOnce, volume đang còn gắn node cũ | Cần xử lý storage an toàn |
| CurrentRevision khác UpdateRevision | Đang staged/rolling update hoặc controller chưa hội tụ | Kiểm tra partition, `updatedReplicas` và labels |
| Sau patch manual xuất hiện drift | GitOps/SSA/field manager | Xác định nguồn cấu hình chính thức |
| Dữ liệu mất khi Pod thay | Dùng `emptyDir` thay vì PVC, storage issue hoặc ứng dụng ghi sai đường dẫn | Kiểm tra kiến trúc durability |
| `rollout status` không phản ánh phiên bản theo kỳ vọng | Partition/revision semantics | Kiểm tra từng ordinal, không chỉ một thông báo |

### 18.3. Tại sao Pod vẫn `Running` khi update bị kẹt?

`Running` là Pod phase, không tự đồng nghĩa `Ready`. Một Pod có container chạy nhưng readiness probe sai có thể ở `Running`/`Ready=False` mãi.

Dùng:

```bash
kubectl -n sts-rollout-lab get pod rollout-web-2 -o yaml
kubectl -n sts-rollout-lab describe pod rollout-web-2
```

Đọc `containerStatuses[].ready`, `state`, `lastState`, `restartCount`, Pod conditions và Events. Khi troubleshoot StatefulSet, **trạng thái từng ordinal** quan trọng hơn chỉ biết tổng số Pod.

### 18.4. Nếu một Pod đang là leader thì sao?

Kubernetes không tự biết leader của hệ thống dữ liệu. Đừng dùng thông tin tên `store-0`/`store-2` để suy đoán chắc chắn. Phải dùng lệnh/metric của sản phẩm (PostgreSQL operator, MongoDB replica set, Kafka controller/quorum, etc.) theo runbook thực tế. Với cơ chế tự động của operator, tránh can thiệp trực tiếp StatefulSet nếu operator là nguồn quản lý: chỉnh CustomResource/đường nâng cấp được operator hỗ trợ.

---

## 19. Bài tập tình huống

### Bài 1 — Tính tập ordinal cập nhật

StatefulSet có `replicas: 5`, ordinal mặc định `0..4`, template chuyển v1→v2 và `partition: 3`.

**Hỏi:** Pod nào được cập nhật?

**Đáp án gợi ý:** `store-4` rồi `store-3`. `store-0`, `store-1`, `store-2` giữ revision cũ.

### Bài 2 — Partition bằng số replicas

Có ba Pod `store-0`..`store-2`, đặt `partition: 3`, apply image mới.

**Hỏi:** Vì sao không Pod nào đổi?

**Gợi ý:** Không ordinal nào ≥ 3. Đây là cách giữ template mới nhưng chưa triển khai lên Pod hiện hữu.

### Bài 3 — Partition nhỏ hơn replicas một đơn vị

`replicas: 6`, `partition: 5`.

**Hỏi:** Có bao nhiêu Pod được nâng phiên bản đầu tiên?

**Gợi ý:** Chỉ ordinal `5`. Chờ health/application checks trước khi hạ tiếp.

### Bài 4 — Readiness fail ở ordinal cao nhất

`store-2` lên v2 nhưng readiness liên tục 503; `store-1` và `store-0` ở v1.

**Hỏi:** Có nên hạ partition về 0 để ép update hết?

**Gợi ý:** Không. Tìm nguyên nhân Pod 2 NotReady, kiểm tra dữ liệu/quorum. Update có thứ tự chờ Pod đó khỏe; hạ partition không sửa ứng dụng.

### Bài 5 — Force rollback limitation

Sau khi nâng image lỗi, bạn revert template về v1 nhưng Pod `store-2` vẫn không Ready.

**Hỏi:** Bước kế tiếp an toàn là gì?

**Gợi ý:** Xác định Pod mang revision lỗi, kiểm tra dữ liệu/leader/quorum, sau revert có thể cần xóa đúng Pod lỗi để controller tái tạo. **Không xóa PVC** và không force delete bừa bãi.

### Bài 6 — PVC và dữ liệu

`data-store-1` chứa dữ liệu. `store-1` bị thay do RollingUpdate.

**Hỏi:** PVC có phải bị xóa rồi tạo lại không?

**Gợi ý:** Không phải hành vi mặc định của update. Pod ordinal được tái tạo và gắn claim liên quan, tùy CSI/volume topology. Vẫn phải có backup và verify dữ liệu.

### Bài 7 — Thay `podManagementPolicy: Parallel`

Một kỹ sư muốn cập nhật cả ba member đồng thời nên đổi từ `OrderedReady` sang `Parallel`.

**Hỏi:** Đúng không?

**Gợi ý:** Không. `Parallel` chủ yếu ảnh hưởng thao tác tạo/xóa trong scaling, không biến StatefulSet RollingUpdate thành cập nhật đồng thời mọi ordinal.

### Bài 8 — OnDelete nhưng không có Pod đổi

StatefulSet `OnDelete`, template image v2 đã được apply, nhưng mọi Pod vẫn v1.

**Hỏi:** Đây là lỗi controller?

**Gợi ý:** Không. Đây là hành vi OnDelete. Cần người vận hành chủ động thay Pod theo thứ tự an toàn.

### Bài 9 — Pod Ready nhưng dữ liệu chưa đồng bộ

Member v2 trả health 200, nhưng replication lag tăng.

**Hỏi:** Có thể hạ partition tiếp không?

**Gợi ý:** Không chỉ dựa trên readiness. Cần điều kiện app-specific về lag/quorum/transaction và tiêu chí SLO.

### Bài 10 — Scale xuống sau rollout

StatefulSet ba Pod với PVC. Người vận hành giảm replicas xuống hai.

**Hỏi:** Có được giả định PVC của ordinal 2 tự xóa không?

**Gợi ý:** Không. Cần xem `persistentVolumeClaimRetentionPolicy` và reclaim policy. Mặc định truyền thống là giữ PVC; việc xóa tự động cần cấu hình có chủ đích và hỗ trợ phiên bản.

### Bài 11 — `currentRevision` khác `updateRevision`

StatefulSet vừa apply v2, partition đang 2; chỉ `store-2` lên v2.

**Hỏi:** Sự khác biệt revision có nhất thiết là lỗi?

**Gợi ý:** Không. Đây có thể là staged rollout dự kiến. Kiểm tra partition và revision hash từng Pod.

### Bài 12 — Leader tình cờ là ordinal 2

Với database có leader ở `store-2`, bạn dự kiến partition=2 để canary.

**Hỏi:** Vì sao kế hoạch có rủi ro?

**Gợi ý:** Ordinal không thể hiện vai trò leader. Cần leader transfer/failover và quorum validation theo sản phẩm trước khi cập nhật.

### Bài 13 — `replicas: 3`, `partition: 1`, nhưng vẫn chỉ một Pod v2

**Hỏi:** Vì sao chưa có hai Pod v2?

**Gợi ý:** Ordinal 2 có thể chưa Ready, update chưa qua thứ tự, hoặc controller chưa hội tụ. Kiểm tra Pod 2 Events, readiness, CSI và status.

### Bài 14 — StatefulSet không có PVC nhưng tên Pod ổn định

**Hỏi:** Có thể gọi workload này là persistent không?

**Gợi ý:** Không chỉ vì tên ổn định. Nếu dữ liệu nằm ở `emptyDir`/filesystem container, thay Pod có thể mất dữ liệu. Cần lưu trữ bền vững và kế hoạch backup.

### Bài 15 — Có nên dùng `rollout status` để tuyên bố nâng cấp database an toàn?

**Gợi ý:** Không. Cần thêm application metrics, replication/quorum, test đọc/ghi, dữ liệu trên PVC, compatibility và rollback/restore plan.

---

## 20. Tổng kết và quy trình ghi nhớ

| Khi cần... | Công cụ/khái niệm | Điều phải quan sát |
| --- | --- | --- |
| Giữ identity của từng thành viên | StatefulSet ordinal, headless Service | Pod name, DNS, PVC mapping |
| Cập nhật template có thứ tự | `updateStrategy.type: RollingUpdate` | Pod cao → thấp, readiness và revision |
| Đóng băng update trước khi phát hành | Partition ≥ ngưỡng ordinal toàn bộ Pod | Không Pod hiện hữu nào lên revision mới |
| Cập nhật một member đầu tiên | Hạ partition đến ordinal cao nhất | Health + dữ liệu member đó |
| Tiếp tục theo chặng | Hạ partition dần, kiểm thử mỗi lần | Pod Ready, replication/quorum, SLO |
| Chủ động quyết định Pod nào thay | `updateStrategy.type: OnDelete` | Pod được chọn, health trước/sau |
| Xem revision mới/cũ | `currentRevision`, `updateRevision`, ControllerRevision | Revision hash và template thực của từng Pod |
| Chẩn đoán Pod kẹt | `describe pod`, Events, logs | Readiness, image, scheduler, CSI |
| Revert template khi update hỏng | Manifest phiên bản tốt + runbook forced rollback | Pod lỗi có thể cần được xóa có kiểm soát |
| Bảo vệ dữ liệu | PVC retention, PV reclaim, backup/restore | Không xóa PVC ngoài kế hoạch |
| Bảo vệ quorum | Application health, leader transfer, replication | Không phụ thuộc thứ tự ordinal như logic dữ liệu |
| Kết thúc release | Partition bao phủ mọi member, version thống nhất | SLO, data consistency, source Git và status |

**Nguyên tắc cốt lõi:** `RollingUpdate` cho StatefulSet cập nhật Pod có **danh tính ổn định**, thường **từ ordinal cao xuống thấp** và chờ Pod mới khỏe trước khi đi tiếp. `partition` là **ngưỡng ordinal** giúp triển khai có chặng; `OnDelete` trao quyền quyết định thời điểm thay Pod cho người vận hành. Cả hai là **cơ chế điều khiển Pod**, không tự biết dữ liệu, quorum, leader hay version compatibility. Bởi vậy một nâng cấp StatefulSet an toàn cần **kiểm tra context → sao lưu/khôi phục thử → review manifest → khóa partition → cập nhật từng ordinal → xác minh readiness và dữ liệu → tiếp tục hoặc rollback theo runbook → kiểm tra toàn cụm**.

### Tài liệu tham khảo

- [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — Danh tính Pod, update strategies, partition, forced rollback và giới hạn.
- [StatefulSet API Reference](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/stateful-set-v1/) — `spec`, `status`, `updateStrategy`, revision và storage.
- [Deploying Stateful Applications](https://kubernetes.io/docs/tutorials/stateful-application/basic-stateful-set/) — Headless Service, DNS và ordinal.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC, reclaim policy và lifecycle dữ liệu.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — Dynamic provisioning và binding mode.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Readiness, termination và restart.
- [Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Probe và trạng thái Ready.
- [Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Headless và ClusterIP Service.
- [PodDisruptionBudgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — Giới hạn một số voluntary disruptions.
- [kubectl rollout](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/) — Theo dõi revision và rollout.
