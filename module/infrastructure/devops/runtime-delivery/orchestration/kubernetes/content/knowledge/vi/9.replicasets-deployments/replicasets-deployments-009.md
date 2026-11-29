# MinReadySeconds, progressDeadlineSeconds và nhận diện rollout bị kẹt

Giả sử bạn cập nhật một API từ phiên bản v1 sang v2 bằng Kubernetes Deployment. Các Pod v2 đã xuất hiện và một Pod thậm chí hiển thị `Running`, nhưng Deployment vẫn chưa báo rollout thành công. Vài phút sau, lệnh `kubectl rollout status` báo vượt thời gian chờ. Liệu ứng dụng đã hỏng, hay chỉ cần đợi thêm? Có nên tăng timeout, khởi động lại Pod hoặc lập tức rollback?

Để trả lời, cần phân biệt **Pod đang chạy**, **Pod sẵn sàng**, **Pod đã đủ ổn định để được tính là khả dụng** và **Deployment có tiếp tục tiến triển hay không**. Hai trường cấu hình quan trọng của Deployment là:

- **`spec.minReadySeconds`:** thời gian một Pod mới phải giữ trạng thái Ready liên tục trước khi được tính là *Available*.
- **`spec.progressDeadlineSeconds`:** khoảng thời gian tối đa Deployment được phép **không ghi nhận tiến triển rollout** trước khi controller báo điều kiện *Progressing=False*, với reason `ProgressDeadlineExceeded`.

Hai trường không tự làm ứng dụng khỏe hơn và không thay thế readiness probe hay cơ chế rollback. Chúng giúp Kubernetes **đánh giá tiến độ triển khai theo trạng thái mong muốn** và giúp người vận hành phát hiện cập nhật có vấn đề. Bài thuộc chương **ReplicaSet và Deployment**, trong hành trình vận hành Kubernetes từ Pod, Service, networking, storage, scheduling, RBAC đến autoscaling.

Sau bài học, bạn có thể đọc chính xác các trường `READY`, `UP-TO-DATE`, `AVAILABLE`, điều kiện Deployment, xác định rollout đang tiếp tục hay bị kẹt, và thực hành điều tra/khôi phục một bản cập nhật lỗi bằng `kubectl` mà không thao tác trên workload production.

## 1. Deployment đang cố duy trì điều gì?

**Deployment** khai báo trạng thái mong muốn cho một ứng dụng dạng replica, thường là stateless: số Pod, Pod template và chiến lược cập nhật. Deployment điều khiển **ReplicaSet**, còn ReplicaSet duy trì số Pod phù hợp với template và selector; scheduler chọn node, kubelet chạy container.

~~~mermaid
flowchart TD
    D["Deployment: replicas=3<br/>template v2"] --> RS2["ReplicaSet mới: v2"]
    D --> RS1["ReplicaSet cũ: v1"]
    RS1 --> P1["Pod v1 A"]
    RS1 --> P2["Pod v1 B"]
    RS2 --> P3["Pod v2 C"]
    RS2 --> P4["Pod v2 D"]
    P3 --> R["Ready?"]
    R --> T["Ready đủ minReadySeconds?"]
    T --> AV["Được tính là Available"]
~~~

Khi Pod template thay đổi (chẳng hạn image, biến môi trường hoặc liveness/readiness probe), Deployment thường tạo **ReplicaSet mới** và lần lượt tăng replica của ReplicaSet mới, giảm ReplicaSet cũ theo chiến lược RollingUpdate. Đến khi đạt trạng thái mong muốn, các Pod mới phải đáp ứng yêu cầu sẵn sàng/khả dụng để rollout được xem là hoàn tất.

Ba nhóm trạng thái cần tách biệt:

| Cấp độ | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Container / Pod** | Pod đã được lập lịch, container có chạy, readiness có đạt? | `Running` nhưng `0/1 Ready` |
| **ReplicaSet / Deployment** | Bao nhiêu replica là mới nhất, đang Ready hoặc Available? | `updatedReplicas=2`, `availableReplicas=1` |
| **Rollout progress** | Deployment có ghi nhận tiến triển kể từ một mốc gần đây không? | `Progressing=False`, `ProgressDeadlineExceeded` |

**Service** là lớp truy cập đến những endpoint phù hợp; nó không tạo Deployment/Pod và cũng không quyết định `minReadySeconds`. Pod Ready có thể được chọn làm endpoint Service trước khi đủ `minReadySeconds`, vì **readiness và điều kiện Available của Deployment phục vụ hai mục đích khác nhau**.

## 2. Phân biệt Running, Ready và Available

### 2.1. Running không đồng nghĩa Ready

Pod phase `Running` có nghĩa Pod đã được gán node và các container đã được tạo, với ít nhất một container đang chạy hoặc trong quá trình khởi động/khởi động lại theo định nghĩa API. Nó **không** xác nhận ứng dụng có thể phục vụ HTTP hoặc đã khởi tạo xong dữ liệu.

Ví dụ một API đã chạy tiến trình nhưng chưa kết nối được database:

~~~text
Pod phase: Running
Containers: Running
Ready condition: False
Deployment availableReplicas: chưa tính Pod này
~~~

**Readiness probe** giúp kubelet xác định container có sẵn sàng nhận lưu lượng không. Khi một container chưa ready và điều kiện liên quan chưa được đáp ứng, Pod không đạt Ready. Readiness thường ảnh hưởng danh sách Service endpoint thích hợp, nhưng không trực tiếp restart container; liveness/startup probe có nhiệm vụ khác.

### 2.2. Ready vẫn có thể chưa Available

Khi Deployment có `minReadySeconds: 20`, Pod cần giữ trạng thái **Ready liên tục trong ít nhất 20 giây** để được tính là Available. Nếu readiness thất bại ở giây thứ 18, khoảng thời gian Ready liên tục bị gián đoạn; Pod phải ổn định trở lại và đáp ứng đủ thời gian yêu cầu.

~~~text
Pod mới được tạo
      |
      v
Container Running
      |
      v
Readiness probe thành công → Pod Ready
      |
      |  Ready liên tục trong minReadySeconds
      v
Pod được tính Available trong Deployment
~~~

| Thời điểm giả định | Readiness của Pod | Đủ minReadySeconds=20? | Được tính Available? |
| --- | --- | --- | --- |
| Giây 0 | Chưa Ready | Chưa | Không |
| Giây 8 | Chuyển sang Ready | Chưa | Chưa |
| Giây 19 | Vẫn Ready | Mới liên tục 11 giây | Chưa |
| Giây 25 | Readiness thất bại | Chuỗi Ready bị ngắt | Không |
| Giây 30 | Ready trở lại | Bắt đầu chuỗi mới | Chưa |
| Giây 50 trở đi | Vẫn Ready | Đã đủ 20 giây liên tục | Có thể được tính Available |

Đây là mốc thời gian **minh họa**, không phải số liệu cố định hoặc đồng hồ cập nhật chính xác tức thời của controller. Kubelet, probe và các vòng reconciliation cập nhật trạng thái bất đồng bộ.

### 2.3. minReadySeconds là bộ lọc tính ổn định, không phải probe

`minReadySeconds` **không thực hiện kiểm tra HTTP**, không ping database và không tự xác định ứng dụng đúng chức năng. Nó chỉ yêu cầu trạng thái Ready ổn định một khoảng thời gian.

Muốn dùng nó hữu ích:

- Thiết kế **readiness probe đúng ngữ nghĩa**: trả thành công khi replica có thể nhận việc.
- Nếu ứng dụng cần khởi tạo lâu, cấu hình **startup probe** (nếu phù hợp) để tránh liveness probe giết container quá sớm.
- Dùng `minReadySeconds` để tránh tính ngay một Pod vừa Ready nhưng có nguy cơ dao động.
- Giám sát request error, latency và business metrics. Một Pod Ready liên tục vẫn có thể phục vụ lỗi logic hoặc gây quá tải hệ thống phụ thuộc.

## 3. Cấu hình minReadySeconds

Trường nằm tại **`Deployment.spec.minReadySeconds`**, không phải dưới `spec.template.spec` hay trong cấu hình container.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  minReadySeconds: 20
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: example.invalid/company/checkout-api:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
~~~

Đây là manifest **minh họa cấu trúc**: image `example.invalid` không phải image triển khai thật. Nếu muốn áp dụng, cần thay bằng image có ứng dụng nghe cổng 8080, hỗ trợ `/readyz`, bổ sung resources và các chính sách vận hành phù hợp.

Đặc điểm:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| Vị trí | `spec.minReadySeconds` của Deployment |
| Giá trị mặc định | `0` giây |
| Giá trị hợp lệ cơ bản | Số nguyên không âm |
| `0` | Pod có thể được tính Available ngay sau khi Ready theo các lần cập nhật trạng thái |
| `20` | Cần Ready liên tục ít nhất 20 giây trước khi được tính Available |
| Tác động | Ảnh hưởng `availableReplicas`, điều kiện availability và nhịp rollout |
| Không tác động trực tiếp | Không tự sửa lỗi readiness, không làm container restart, không tăng số replica |

### 3.1. MinReadySeconds lớn có phải càng tốt?

Không hẳn. Với ứng dụng ổn định, giá trị quá lớn khiến Pod mới phải chờ lâu trước khi rollout có thể thu hẹp ReplicaSet cũ hoặc báo hoàn tất. Điều này làm tăng thời gian cập nhật và có thể giữ nhiều Pod hoạt động, tiêu tốn tài nguyên.

Ngược lại, giá trị quá nhỏ có thể khiến controller tính Pod Available ngay sau lần Ready đầu tiên, dù ứng dụng thực tế có xu hướng dao động trong các giây tiếp theo.

Chọn giá trị dựa trên:

1. Thời gian khởi động và làm nóng cache/pool kết nối.
2. Độ ổn định readiness sau khi Pod mới nhận lưu lượng.
3. Khả năng chịu lỗi và số replica còn phục vụ.
4. Yêu cầu cập nhật nhanh so với mức độ rủi ro.
5. Kết quả rollout thử nghiệm dưới tải có kiểm soát.

Đừng dùng `minReadySeconds` như cách che một readiness probe luôn báo Ready quá sớm. Khi Pod báo Ready nhưng request vẫn lỗi, **sửa probe và ứng dụng** trước, rồi mới cân nhắc độ trễ ổn định.

## 4. progressDeadlineSeconds đo điều gì?

Trường `spec.progressDeadlineSeconds` quy định số giây Deployment có thể **không tiến triển** trước khi controller đánh dấu rollout không đạt mục tiêu thời gian.

**Giá trị mặc định là 600 giây** khi không khai báo. Giá trị phải **lớn hơn `minReadySeconds`**; Kubernetes kiểm tra ràng buộc này. Ví dụ:

~~~yaml
spec:
  minReadySeconds: 20
  progressDeadlineSeconds: 180
~~~

Với mẫu này:

- Pod phải giữ Ready liên tục 20 giây để được tính Available.
- Nếu Deployment không có tiến triển theo định nghĩa của controller trong khoảng deadline 180 giây, nó có thể bị đánh dấu `ProgressDeadlineExceeded`.
- Không được hiểu rằng “toàn bộ rollout bắt buộc xong đúng trong 180 giây tính từ lệnh apply”: **deadline đánh giá tình trạng không tiến triển**, nên rollout có thể kéo dài hơn tổng thời gian đó nếu các mốc tiến triển được ghi nhận.

### 4.1. Kubernetes coi những gì là tiến triển?

Những hoạt động tiêu biểu Deployment controller có thể ghi nhận là tiến triển bao gồm:

- Tạo một **ReplicaSet mới** cho Pod template mới.
- **Scale up** ReplicaSet mới.
- **Scale down** các ReplicaSet cũ.
- Pod mới trở nên **Ready hoặc Available** theo quá trình cập nhật.

Không phải mọi thay đổi số lượng Event đều là progress có ý nghĩa. Ví dụ container cứ crash, kubelet liên tục khởi động lại nhưng không có replica mới đạt Ready/Available, rollout có thể vẫn bị kẹt.

### 4.2. Deadline không thay thế giám sát và không tự rollback

Khi vượt deadline, Deployment controller thường cập nhật điều kiện:

~~~yaml
status:
  conditions:
    - type: Progressing
      status: "False"
      reason: ProgressDeadlineExceeded
      message: Deployment "checkout-api" has timed out progressing.
~~~

Đây là **ví dụ cấu trúc trạng thái**, không phải output duy nhất hoặc thông điệp bắt buộc. Hai trường quan trọng nhất là:

- `type: Progressing`, `status: "False"`.
- `reason: ProgressDeadlineExceeded`.

**Controller chỉ báo cáo rollout không tiến triển đúng hạn; nó không tự rollback Deployment về image cũ.** Cần con người hoặc automation bên ngoài giám sát điều kiện, phân tích nguyên nhân và quyết định rollback, sửa cấu hình hay tiếp tục chờ theo quy trình.

### 4.3. Không nhầm progress deadline với kubectl timeout

| Cấu hình | Ở đâu? | Ai sử dụng? | Hết thời gian nghĩa là gì? |
| --- | --- | --- | --- |
| `spec.progressDeadlineSeconds: 180` | API object Deployment | Deployment controller | Không ghi nhận tiến triển theo hạn; có thể đánh dấu `ProgressDeadlineExceeded` |
| `kubectl rollout status ... --timeout=60s` | Tham số một lần gọi `kubectl` | Client `kubectl` | Lệnh theo dõi kết thúc do **người dùng chờ quá 60 giây**; chưa đủ chứng minh Deployment controller đã đánh dấu thất bại |
| `kubectl --request-timeout=10s ...` | Tham số client/API request | Client Kubernetes | Một yêu cầu API quá thời gian chờ; không có nghĩa rollout bị kẹt |
| `spec.minReadySeconds: 20` | API object Deployment | Deployment controller | Pod cần Ready ổn định 20 giây mới được tính Available |

Ví dụ: `kubectl rollout status deployment/web --timeout=15s` có thể báo timeout client do Pod đang trong 20 giây ổn định `minReadySeconds`, trong khi Deployment vẫn tiến triển bình thường. **Không nên rollback chỉ dựa trên một lần timeout ngắn của lệnh CLI.**

### 4.4. Paused Deployment và deadline

Khi Deployment được **pause** để giữ lại trạng thái trong quá trình thực hiện nhiều thay đổi Pod template, controller **không đánh giá progress deadline như khi rollout đang chạy**. Vì vậy, rollout lâu trong trạng thái pause không phải bằng chứng đã vượt deadline.

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT \
  -o jsonpath='{.spec.paused}{"\n"}'
~~~

Nếu giá trị là `true`, kiểm tra lý do pause trong quy trình thay đổi của đội. Lệnh `rollout resume` sẽ cho Deployment tiếp tục xử lý, nhưng chỉ sử dụng sau khi biết kế hoạch cập nhật và tác động. **Không tự động resume một Deployment đang được người khác chủ đích pause.**

## 5. Đọc đúng các cột của kubectl get deployment

Ví dụ:

~~~text
NAME             READY   UP-TO-DATE   AVAILABLE   AGE
rollout-demo     2/3     3            2           2m
~~~

Không nên đọc `UP-TO-DATE=3` là “cả ba Pod đều phục vụ được”. Các cột phản ánh các khái niệm khác nhau:

| Cột | Cách hiểu | Bẫy thường gặp |
| --- | --- | --- |
| `READY 2/3` | Hai replica Ready trên ba replica mong muốn, theo trạng thái được tổng hợp | Bỏ qua nguyên nhân replica còn lại không Ready |
| `UP-TO-DATE 3` | Ba replica khớp Pod template hiện tại của Deployment (đã được cập nhật), không có nghĩa đã Ready | Coi số updated bằng số healthy |
| `AVAILABLE 2` | Hai replica được tính Available theo điều kiện Ready liên tục và các điều kiện controller | Coi Pod mới Ready là Available ngay khi `minReadySeconds > 0` |
| `AGE 2m` | Tuổi đối tượng Deployment | Không phản ánh trực tiếp thời điểm rollout mới nhất bắt đầu |

Các con số giữa các lần `kubectl` có thể thay đổi do reconciliation bất đồng bộ, và tổng số Pod thực tế có thể vượt `spec.replicas` tạm thời trong RollingUpdate vì `maxSurge` hoặc do Pod đang terminating.

### 5.1. Đọc status chi tiết bằng JSONPath

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT \
  -o jsonpath='{.spec.replicas}{" desired\n"}{.status.replicas}{" current\n"}{.status.updatedReplicas}{" updated\n"}{.status.readyReplicas}{" ready\n"}{.status.availableReplicas}{" available\n"}'
~~~

Tùy thời điểm, một trường `status` có thể chưa có giá trị và JSONPath in rỗng. Luôn xem cả `kubectl describe deployment` để đọc Events/Conditions.

### 5.2. Điều kiện Progressing và Available

~~~bash
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
~~~

Điều kiện quan trọng:

| Condition | Trạng thái/Reason thường gặp | Ý nghĩa cần hiểu |
| --- | --- | --- |
| `Progressing=True` | `NewReplicaSetCreated`, `ReplicaSetUpdated` | Đã ghi nhận mốc tiến triển của rollout |
| `Progressing=True` | `NewReplicaSetAvailable` | Rollout có thể đã hoàn thành khi trạng thái theo template và availability đạt yêu cầu |
| `Progressing=False` | `ProgressDeadlineExceeded` | Controller phát hiện thời gian không tiến triển vượt hạn |
| `Available=True` | `MinimumReplicasAvailable` | Số replica khả dụng đạt ngưỡng tối thiểu cần thiết theo chiến lược |
| `Available=False` | `MinimumReplicasUnavailable` | Chưa có đủ replica khả dụng theo ngưỡng |

**`Available=True` không đồng nghĩa “rollout v2 hoàn tất”.** Deployment có thể vẫn có đủ Pod v1 khả dụng trong lúc Pod v2 lỗi. Cần kiểm tra đồng thời `updatedReplicas`, `availableReplicas`, ReplicaSet và `Progressing`.

### 5.3. Kiểm tra ReplicaSet và Pod

~~~bash
kubectl -n TEN_NAMESPACE get replicasets
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get pods --show-labels
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Đối chiếu:

1. **ReplicaSet nào là mới?** Kiểm tra Pod template/image và revision.
2. **ReplicaSet cũ còn replica không?** Có thể các Pod cũ vẫn giữ khả năng phục vụ trong rollout.
3. **Pod mới có Pending, ContainerCreating, ImagePullBackOff, CrashLoopBackOff hoặc Running/NotReady không?**
4. **Readiness probe đã thành công chưa, trong bao lâu?**
5. **Deployment có đủ năng lực để tạo Pod surge không?**

Không chỉ nhìn một Pod tên “mới hơn” để suy kết luận; controller đánh giá trạng thái của cả nhóm replica.

## 6. RollingUpdate quyết định rollout có thể tiếp tục hay không

Hai tham số của RollingUpdate ảnh hưởng số Pod được tạo/thay trong từng thời điểm:

- **`maxSurge`:** số Pod được phép vượt `spec.replicas` trong rollout.
- **`maxUnavailable`:** số replica có thể không khả dụng so với `spec.replicas` trong rollout.

Giá trị có thể là số nguyên hoặc tỷ lệ phần trăm. Với phần trăm, `maxSurge` được làm tròn **lên**, `maxUnavailable` làm tròn **xuống**. Hai giá trị không được đồng thời bằng 0.

Ví dụ:

~~~yaml
spec:
  replicas: 3
  minReadySeconds: 15
  progressDeadlineSeconds: 120
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

Ở đây, Deployment có thể tạm tạo Pod thứ tư, nhưng cố giữ tối thiểu ba replica Available trong rollout. Khi Pod mới chưa Available, controller có thể không giảm tiếp Pod cũ. Nếu cluster không còn CPU/memory hoặc node phù hợp cho Pod thứ tư, Pod mới có thể `Pending` và rollout chậm hoặc kẹt.

### 6.1. Khi chỉ có một replica

Giả sử `replicas=1`, `maxSurge=0`, `maxUnavailable=1`. Deployment có thể dừng replica cũ trước khi replica mới Ready, tạo thời gian gián đoạn. Ngược lại, `maxSurge=1`, `maxUnavailable=0` cho phép tạo replica mới trước khi dừng cũ, nhưng yêu cầu thêm tài nguyên tạm thời.

Vì vậy, **không có một cặp số surge/unavailable tối ưu cho mọi cluster**. Cần cân bằng độ sẵn sàng, chi phí tài nguyên và số lượng replica.

### 6.2. Readiness lỗi có thể giữ lại Pod cũ

~~~text
Mong muốn: 3 replica v2

ReplicaSet v1: 3 Pod Available
ReplicaSet v2: 1 Pod Running nhưng NotReady

maxSurge: 1       → có thể có tối đa 4 Pod trong giai đoạn này
maxUnavailable: 0 → controller không muốn giảm v1 khi v2 chưa đủ Available

Kết quả: v1 vẫn phục vụ, rollout v2 chưa hoàn tất.
~~~

Đây có thể là hành vi bảo vệ availability **đúng thiết kế**, không phải controller bị treo. Cần sửa nguyên nhân Pod v2 không Ready hoặc điều kiện lập lịch, thay vì xóa bừa Pod v1 để “giải phóng rollout”.

## 7. Thực hành: quan sát minReadySeconds và một rollout lỗi

Phần này sử dụng NGINX trên **namespace thử nghiệm**. Bạn sẽ quan sát sự khác nhau giữa Ready/Available rồi tạo một Pod template lỗi có chủ đích để kiểm tra `ProgressDeadlineExceeded`. **Không chạy các lệnh gây lỗi trên production.**

Cần có `kubectl` đã kết nối cluster thử nghiệm, quyền tạo namespace và Deployment/Service, quyền đọc Pod/ReplicaSet/Events. Cluster cần tải được image `nginx:1.27-alpine`; nếu registry bị hạn chế, dùng image mirror đã được tổ chức cho phép.

### 7.1. Preflight và chuẩn bị namespace

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace rollout-lab
~~~

Lệnh đọc namespace có thể trả `NotFound` khi chưa tạo; đây là điều mong đợi. Chỉ tiếp tục nếu `rollout-lab` chưa thuộc quyền sở hữu của người khác và context trỏ tới cluster thử nghiệm:

~~~bash
kubectl create namespace rollout-lab
kubectl auth can-i create deployments -n rollout-lab
kubectl auth can-i update deployments -n rollout-lab
kubectl auth can-i get pods -n rollout-lab
~~~

Nếu thiếu quyền, dùng namespace thử nghiệm được quản trị viên cấp và thay tên namespace ở các lệnh. Không thay RBAC production để vượt qua bài lab.

### 7.2. Tạo một Deployment dễ quan sát

Lưu tệp `rollout-demo.yaml` trên máy có `kubectl`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rollout-demo
spec:
  replicas: 2
  minReadySeconds: 15
  progressDeadlineSeconds: 120
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: rollout-demo
  template:
    metadata:
      labels:
        app: rollout-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 3
            failureThreshold: 2
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: rollout-demo
spec:
  selector:
    app: rollout-demo
  type: ClusterIP
  ports:
    - name: http
      port: 80
      targetPort: 80
~~~

Áp dụng:

~~~bash
kubectl -n rollout-lab apply -f rollout-demo.yaml
kubectl -n rollout-lab get deployment rollout-demo -w
~~~

Lệnh `get -w` liên tục quan sát Deployment; nhấn `Ctrl+C` để kết thúc theo dõi. Trong một terminal khác:

~~~bash
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
kubectl -n rollout-lab get replicasets
kubectl -n rollout-lab describe deployment rollout-demo
~~~

### 7.3. Chứng minh Ready có thể trước Available

Khi Pod NGINX Ready, cột `READY` có thể đã tăng, nhưng `AVAILABLE` của Deployment **chưa tăng ngay** vì `minReadySeconds: 15`. Chờ đủ thời gian Ready liên tục rồi quan sát `AVAILABLE` tăng.

~~~bash
kubectl -n rollout-lab get deployment rollout-demo
kubectl -n rollout-lab rollout status deployment/rollout-demo --timeout=180s
kubectl -n rollout-lab get deployment rollout-demo
~~~

Kỳ vọng khi rollout hoàn tất:

~~~text
NAME           READY   UP-TO-DATE   AVAILABLE
rollout-demo   2/2     2            2
~~~

Điều kiện đầu ra có thể thay đổi giữa các lần xem; số liệu trên là **kết quả mong đợi sau khi workload khỏe và ổn định**, không phải log chắc chắn của cluster.

Nếu thấy `READY 2/2` nhưng `AVAILABLE 0` hoặc `1` trong vài giây đầu, **đừng vội kết luận lỗi**. Kiểm tra tuổi Ready, thời điểm rollout, giá trị `minReadySeconds` và Events.

### 7.4. Tạo rollout lỗi có chủ đích: image không tồn tại

Khi phiên bản khỏe đã hoạt động, đổi image **chỉ trong Deployment thử nghiệm** sang tag không tồn tại:

~~~bash
kubectl -n rollout-lab set image deployment/rollout-demo \
  web=nginx:tag-khong-ton-tai-cho-bai-lab
kubectl -n rollout-lab get deployment rollout-demo
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
kubectl -n rollout-lab get replicasets
~~~

Trên PowerShell, viết lệnh `kubectl -n rollout-lab set image deployment/rollout-demo web=nginx:tag-khong-ton-tai-cho-bai-lab` **trên một dòng**, vì `\` nối dòng trong ví dụ trên là cú pháp shell Unix.

Kỳ vọng:

- Deployment tạo ReplicaSet mới cho Pod template có image không tồn tại.
- Pod mới có thể chuyển sang `ErrImagePull` hoặc `ImagePullBackOff`, dù Pod cũ vẫn đang phục vụ.
- `UP-TO-DATE` có thể tăng theo số Pod tạo từ template mới, nhưng Pod mới **không Ready/Available**.
- Với `maxSurge: 1`, `maxUnavailable: 0`, các Pod cũ khỏe có thể tiếp tục duy trì availability.

Quan sát nguyên nhân chính:

~~~bash
kubectl -n rollout-lab describe deployment rollout-demo
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
~~~

Sau khi Deployment **không ghi nhận tiến triển** tới hạn `progressDeadlineSeconds: 120`, điều kiện có thể chuyển sang `Progressing=False`, reason `ProgressDeadlineExceeded`.

~~~bash
kubectl -n rollout-lab rollout status deployment/rollout-demo --timeout=180s
kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{.status.conditions[?(@.type=="Progressing")].reason}{"\n"}'
kubectl -n rollout-lab describe deployment rollout-demo
~~~

Lệnh `rollout status` có thể kết thúc với lỗi vì controller báo deadline exceeded hoặc do thời gian chờ phía client, tùy diễn biến cluster. **Chỉ kết luận Deployment bị đánh dấu `ProgressDeadlineExceeded` khi đọc được reason này trong trạng thái Deployment**, không chỉ từ thông báo timeout của CLI.

Để có mốc quan sát khác biệt, bạn có thể chạy `kubectl -n rollout-lab rollout status deployment/rollout-demo --timeout=20s`. Timeout 20 giây của client chỉ cho biết bạn ngừng chờ; nó **không rút ngắn `progressDeadlineSeconds`** đang lưu trong Deployment.

### 7.5. Vì sao không nên sửa deadline trước khi chẩn đoán?

Nếu Pod mới đang `ImagePullBackOff` vì tag không tồn tại, tăng `progressDeadlineSeconds` từ 120 lên 600 giây chỉ khiến cảnh báo muộn hơn. Image vẫn không tải được. Cần đọc Events xác định tag sai rồi **sửa image hoặc rollback**.

Ngược lại, nếu Pod mới đang kéo image dung lượng lớn hợp lệ qua mạng chậm, hoặc startup probe cần thời gian khởi động thực sự dài, deadline có thể quá ngắn so với tải và môi trường. Khi đó cần đánh giá bằng số liệu trước khi chỉnh.

### 7.6. Rollback phiên bản lỗi

Khi đã xác nhận image mới sai trong namespace lab, có thể dùng:

~~~bash
kubectl -n rollout-lab rollout history deployment/rollout-demo
kubectl -n rollout-lab rollout undo deployment/rollout-demo
kubectl -n rollout-lab rollout status deployment/rollout-demo --timeout=180s
kubectl -n rollout-lab get deployment rollout-demo
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
~~~

`rollout undo` sẽ yêu cầu Deployment quay lại Pod template của revision trước phù hợp. Đó là một **thao tác thay đổi workload**, phải có quyền và quy trình phê duyệt trong môi trường thật. Nếu nguồn cấu hình GitOps/Helm vẫn khai báo image lỗi, controller triển khai bên ngoài có thể đưa lỗi trở lại; cần sửa **source of truth** tương ứng.

Đối chiếu sau rollback:

1. Pod mới dùng image hợp lệ `nginx:1.27-alpine`.
2. `READY 2/2`, `UP-TO-DATE 2`, `AVAILABLE 2` sau khi ổn định.
3. Điều kiện Progressing không còn giữ lỗi của rollout hỏng theo trạng thái mới; đọc lại `describe deployment`.
4. NGINX Service vẫn phục vụ qua những endpoint ready.

### 7.7. Một biến thể: rollout lỗi vì readiness probe

Image có thể tải và container chạy bình thường, nhưng `readinessProbe` kiểm tra một đường dẫn sai. Trên Deployment **đã khôi phục khỏe**, có thể chủ động thay endpoint probe:

~~~bash
kubectl -n rollout-lab patch deployment rollout-demo --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/duong-dan-khong-co"}]'
kubectl -n rollout-lab get pods -l app=rollout-demo
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
~~~

Cú pháp `-p` ở đây minh họa cho shell Unix. Trên PowerShell, quy tắc escape JSON khác nhau theo phiên bản shell và cách gọi chương trình; nên tạo patch qua công cụ quản lý manifest của đội thay vì đoán cách escape trên terminal production.

Kỳ vọng:

- Pod mới có container `Running` nhưng readiness probe trả HTTP 404, nên Pod `NotReady`.
- ReplicaSet cũ có thể tiếp tục giữ Pod phục vụ.
- Đủ thời gian không tiến triển sẽ dẫn tới `ProgressDeadlineExceeded` nếu không được sửa/rollback.

Sau khi ghi nhận bằng chứng, khôi phục:

~~~bash
kubectl -n rollout-lab rollout undo deployment/rollout-demo
kubectl -n rollout-lab rollout status deployment/rollout-demo --timeout=180s
kubectl -n rollout-lab get deployment rollout-demo
~~~

Không có yêu cầu phải chạy cả hai kịch bản trong một phiên; kịch bản image lỗi đã đủ để minh họa deadline. Nếu cluster đang dùng chung, chỉ chạy các phép thử trong namespace được cấp riêng.

### 7.8. Dọn dẹp an toàn

Sau khi kết thúc và xác nhận namespace chỉ chứa tài nguyên thử nghiệm của bạn:

~~~bash
kubectl -n rollout-lab get all
kubectl -n rollout-lab get pvc
kubectl delete namespace rollout-lab
~~~

Xóa namespace là thao tác có thể xóa nhiều tài nguyên, trong đó có PVC; khi StorageClass dùng reclaim policy `Delete`, xóa PVC có thể dẫn tới xóa volume lưu trữ thực. **Không dùng lệnh này trong namespace có dữ liệu/workload của người khác.**

## 8. Quy trình điều tra rollout bị kẹt trên cluster thật

Trong sự cố, không nên sửa liên tiếp nhiều trường khi chưa hiểu nguồn lỗi. Hãy đi từ Deployment controller tới ReplicaSet, Pod, rồi những phụ thuộc scheduler/network/storage.

~~~mermaid
flowchart TD
    A["Rollout chưa hoàn tất"] --> B["Đọc Deployment conditions<br/>Progressing, Available"]
    B --> C{"ProgressDeadlineExceeded?"}
    C -->|Có| D["Xác nhận đã thiếu tiến triển quá hạn"]
    C -->|Không| E["Kiểm tra rollout đang chờ<br/>hay client timeout/paused"]
    D --> F["Đọc ReplicaSet mới và Pod"]
    E --> F
    F --> G{"Pod mới chạy được?"}
    G -->|Không| H["Scheduling / image / mount / admission"]
    G -->|Có| I{"Pod mới Ready?"}
    I -->|Không| J["Readiness / startup / config / dependency"]
    I -->|Có| K{"Đủ minReadySeconds?"}
    K -->|Không| L["Chờ ổn định và đo flapping"]
    K -->|Có| M["Kiểm tra availableReplicas<br/>và khả năng scale-down RS cũ"]
~~~

### 8.1. Bước 1 — Chụp trạng thái Deployment

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o wide
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE rollout history deployment/TEN_DEPLOYMENT
~~~

Ghi lại:

- `spec.replicas`, `spec.minReadySeconds`, `spec.progressDeadlineSeconds`.
- `spec.paused` và RollingUpdate `maxSurge`, `maxUnavailable`.
- `status.replicas`, `updatedReplicas`, `readyReplicas`, `availableReplicas`, `unavailableReplicas` nếu có.
- Conditions `Progressing`, `Available` cùng reason, message và timestamp.
- Revision, image/Pod template hiện tại và thời điểm bắt đầu thay đổi.

**Trạng thái mong muốn** trong Deployment có thể đã đổi vì hệ thống CI/CD, GitOps, Helm, HPA hoặc người vận hành. Không mặc định người đang chẩn đoán là người đã tạo rollout.

### 8.2. Bước 2 — Xác định ReplicaSet mới/cũ và Pod liên quan

~~~bash
kubectl -n TEN_NAMESPACE get replicasets
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get pods --show-labels
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Nếu namespace chứa nhiều workload, lọc Pod bằng selector đã xác minh từ Deployment, thay vì kết luận từ toàn bộ Pod. Đọc `ownerReferences` hoặc dùng `describe` để xác định Pod thuộc ReplicaSet nào.

### 8.3. Bước 3 — Phân loại triệu chứng Pod

| Trạng thái/dấu hiệu | Nhóm nguyên nhân cần điều tra | Bước xác minh |
| --- | --- | --- |
| `Pending` + `FailedScheduling` | CPU/memory requests quá lớn, taint, node selector/affinity, topology spread, quota | `describe pod`, Node capacity/allocatable, scheduler Events |
| `ImagePullBackOff` / `ErrImagePull` | Sai image/tag, registry, secret pull, mạng/DNS | Container waiting reason, Pod Events, imagePullSecrets |
| `CreateContainerConfigError` | Secret/ConfigMap tham chiếu không tồn tại hoặc cấu hình container sai | `describe pod`, env/volume references, namespace |
| `ContainerCreating` quá lâu | CNI sandbox, mount PVC/CSI, runtime hoặc image đang xử lý | Pod Events: `FailedMount`, `FailedCreatePodSandBox` và lý do khác |
| `CrashLoopBackOff` | App crash, tham số sai, OOM, probe gây restart | `logs --previous`, lastState, reason/exit code, probes |
| `Running` nhưng `0/1 Ready` | Readiness probe sai, ứng dụng chưa sẵn sàng, dependency lỗi | `describe pod`, probe path/port, ứng dụng log |
| Pod `Ready` rồi rớt Ready liên tục | Flapping, tài nguyên, dependency, probe threshold quá nhạy | Pod Conditions, Events, metrics, `minReadySeconds` |
| Pod Ready ổn định nhưng Deployment Available chưa tăng | Chưa đủ `minReadySeconds` hoặc status chưa được cập nhật | So sánh thời điểm Ready, cấu hình minReady và controller status |
| Pod mới Ready/Available nhưng rollout chưa hoàn tất | Còn RS cũ, scale down bị chậm, số updated chưa đủ | Deployment strategy, RS sizes, terminating Pods, Events |

Không được sửa `progressDeadlineSeconds` chỉ vì thấy `ProgressDeadlineExceeded`. Trước hết sửa **nguyên nhân thực tế** khiến Deployment không tiến triển.

### 8.4. Bước 4 — Xác định vấn đề nằm ở lớp nào

Ví dụ:

- **Networking:** Pod chạy, readiness HTTP timeout vì Service/backend hoặc network policy không đúng. Kiểm tra Pod IP, cổng, probe, network policy và ứng dụng log.
- **Storage:** Pod không mount được PVC, giữ ở ContainerCreating, không có Pod mới Ready. Kiểm tra PVC/PV/StorageClass/CSI và Events.
- **Scheduling:** ReplicaSet tạo Pod nhưng `Pending` vì không có node đủ tài nguyên cho `maxSurge`. Kiểm tra requests, allocatable, taints/affinity và autoscaling node nếu có.
- **RBAC/admission:** ứng dụng hoặc controller cần ServiceAccount/quyền API cụ thể hoặc Pod bị policy từ chối. Kiểm tra Events và yêu cầu quyền tối thiểu; không tự dùng cluster-admin để khắc phục.
- **Autoscaling:** HPA điều khiển `spec.replicas` trong khi rollout đang thực hiện. So sánh HPA scale target và replica mong muốn; tránh để nhiều controller/manifest tranh chấp trường `replicas`.
- **Ứng dụng:** Pod mới pass probe nhưng trả lỗi nghiệp vụ. Cần kiểm thử chức năng và metrics; không dựa vào Deployment Available để khẳng định không còn lỗi.

### 8.5. Bước 5 — Quyết định tiếp tục, sửa hay rollback

| Tình huống | Quyết định thường hợp lý | Lưu ý |
| --- | --- | --- |
| Pod mới vẫn đang startup đúng dự kiến | Theo dõi thêm, điều chỉnh deadline nếu đã có dữ liệu chứng minh | Không thay image khi chưa có bằng chứng sai |
| Image/tag sai hoặc cấu hình gây crash | Sửa manifest hoặc rollback có kiểm soát | Đảm bảo source of truth cũng được sửa |
| Readiness probe sai | Sửa probe/ứng dụng, rollout lại và giám sát | Không vô hiệu hóa readiness để tạo báo cáo “xanh” |
| Thiếu node capacity cho maxSurge | Tăng dung lượng hoặc điều chỉnh chiến lược sau khi đánh giá availability | Giảm `maxUnavailable`/`maxSurge` tùy tiện có thể gây gián đoạn |
| Tài nguyên phiên bản cũ đang phục vụ ổn | Giữ capacity cũ khi điều tra, tránh xóa Pod cũ | Kiểm tra toàn bộ luồng Service và SLO |
| Pod mới gây lỗi nghiêm trọng và đã xác định revision cũ an toàn | Rollback theo quy trình sự cố | Rollback Pod template không rollback database/schema hay dữ liệu |

**Không cố tình xóa Pod của ReplicaSet cũ** để ép cập nhật khi Pod mới chưa khả dụng. Việc đó có thể làm giảm năng lực phục vụ và bỏ qua ý nghĩa của `maxUnavailable`.

## 9. Các hiểu lầm thường gặp

**“Pod Running nghĩa là rollout thành công.”** Không. Container có thể chạy mà readiness thất bại. Chưa Ready thì chưa Available.

**“Pod vừa Ready sẽ lập tức được tính Available.”** Không nếu Deployment có `minReadySeconds > 0`. Cần Ready liên tục đủ số giây.

**“minReadySeconds bắt ứng dụng chạy ổn định trong toàn bộ lần rollout.”** Không. Nó kiểm tra **thời gian Ready liên tục của từng Pod** trước khi tính Available. Không thay monitoring/SLO thực tế.

**“progressDeadlineSeconds là timeout tính từ lúc bắt đầu đến lúc hoàn thành tất cả Pod.”** Không chính xác. Nó phát hiện khoảng thời gian rollout **không có tiến triển** theo controller, không đơn thuần là tổng thời gian wall-clock.

**“ProgressDeadlineExceeded sẽ tự rollback.”** Không. Kubernetes chỉ cập nhật điều kiện thất bại; cần người vận hành hoặc automation bên ngoài quyết định khôi phục.

**“kubectl rollout status --timeout=30s báo timeout nên Deployment cũng đã vượt progress deadline.”** Không nhất thiết. Đó có thể là timeout do client tự đặt. Hãy đọc `status.conditions`.

**“Deployment Available=True nghĩa là mọi Pod đã chạy image mới.”** Sai. Pod cũ có thể giữ availability trong khi ReplicaSet mới đang kẹt.

**“Tăng progressDeadlineSeconds sẽ sửa ImagePullBackOff.”** Không. Nó chỉ trì hoãn phát hiện thiếu tiến triển.

**“Chỉ cần maxSurge=1 thì chắc chắn có Pod mới.”** Không. Scheduler vẫn cần node, requests, quyền, image và volume hợp lệ.

**“Liveness và readiness tương đương.”** Không. Readiness quyết định trạng thái phục vụ; liveness có thể dẫn đến restart container.

**“ProgressDeadlineExceeded chứng minh cluster không còn phục vụ được.”** Không nhất thiết. Các Pod cũ có thể vẫn phục vụ người dùng; cần kiểm tra Service endpoints và request metrics.

## 10. Bài tập tư duy và kiểm tra kết quả

1. Một Deployment có `minReadySeconds: 30`. Pod bắt đầu Ready ở giây 10, giữ Ready đến giây 28 rồi NotReady, sau đó Ready lại ở giây 40. Theo mô hình đơn giản, sớm nhất khi nào Pod được tính Available?
2. Bạn chạy `kubectl rollout status deployment/api --timeout=10s`, lệnh báo timeout. Trong Deployment, `progressDeadlineSeconds=600` và Pod mới đã Ready trong 8 giây, `minReadySeconds=20`. Có đủ cơ sở kết luận rollout bị kẹt không?
3. Deployment có 3 replicas, `maxSurge=1`, `maxUnavailable=0`. Pod mới `ImagePullBackOff` còn ba Pod cũ vẫn Available. Giải thích vì sao Deployment chưa thể giảm hết Pod cũ.
4. Condition `Available=True`, `Progressing=False` với `reason=ProgressDeadlineExceeded` có mâu thuẫn không? Mô tả tình huống có thể tạo ra trạng thái này.
5. Một Pod mới Running/Ready nhưng chưa Available. Bạn sẽ đọc trường nào để kiểm tra đây có phải là chờ `minReadySeconds`?
6. Kể tên ít nhất bốn sự kiện được Deployment controller xem là mốc tiến triển rollout.
7. Nếu Deployment đang `paused: true`, vì sao không nên lấy thời gian đã pause rồi kết luận nó vượt deadline?
8. HPA đang điều chỉnh `spec.replicas` trong lúc GitOps liên tục apply manifest có trường `replicas: 2`. Vì sao điều này gây khó chẩn đoán? Cần xác định bên nào sở hữu trường scale?
9. Rollout bị kẹt vì PVC không attach được. Việc tăng `minReadySeconds` hoặc `progressDeadlineSeconds` có giải quyết nguyên nhân không?
10. Rollback về Pod template cũ có tự khôi phục migration database đã chạy khi cập nhật v2 không? Cần chuẩn bị gì trước khi triển khai thay đổi schema?

### Gợi ý đối chiếu

- **Câu 1:** khoảng Ready liên tục bắt đầu lại từ giây 40; sớm nhất khoảng giây 70, cộng sai số cập nhật controller.
- **Câu 2:** chưa; timeout CLI 10 giây khác deadline controller, còn phải chờ Ready đủ 20 giây.
- **Câu 3:** chiến lược muốn giữ ít nhất 3 Available, Pod mới chưa available nên không nên giảm Pod cũ theo nhịp rollout đó.
- **Câu 4:** không mâu thuẫn; Pod cũ vẫn đáp ứng ngưỡng minimum availability nhưng rollout mới không tiến triển.
- **Câu 5:** `spec.minReadySeconds`, Pod Ready condition/timestamp, `status.readyReplicas` và `status.availableReplicas`, Events.
- **Câu 6:** tạo ReplicaSet mới, scale up RS mới, scale down RS cũ, Pod mới Ready/Available.
- **Câu 7:** deadline không bị đánh giá như rollout đang chạy trong thời gian pause.
- **Câu 8:** hai nguồn cùng thay `replicas` tạo tranh chấp và biến động; cần quy ước source of truth, để HPA quản lý scale subresource khi thiết kế như vậy.
- **Câu 9:** không; phải điều tra PV/PVC/CSI, node affinity, driver attach và Events.
- **Câu 10:** không; schema/data cần kế hoạch tương thích ngược, backup/restore, migration và rollback riêng.

## 11. Checklist rollout an toàn trước production

| Kiểm tra | Bằng chứng |
| --- | --- |
| Context/namespace đúng | `kubectl config current-context` và `-n` tường minh |
| Có đủ replica và năng lực node | Requests/limits, allocatable, maxSurge phù hợp |
| Readiness phản ánh khả năng phục vụ | Probe đúng endpoint và được kiểm chứng dưới tải |
| Startup/liveness không tự tạo crash loop | Startup thời gian đủ; liveness chỉ phát hiện tình huống restart hữu ích |
| `minReadySeconds` được chọn dựa trên dữ liệu | Đo độ ổn định Ready của Pod mới trước khi nhận tải lớn |
| `progressDeadlineSeconds` đủ rộng nhưng không che sự cố | Có cảnh báo khi rollout không tiến triển và quy trình ứng cứu |
| Monitoring phân biệt Ready/Available/Updated | Dashboard và alerts đọc được Deployment conditions, Pod Events |
| Strategy phù hợp SLO | `maxSurge`, `maxUnavailable` không tạo khoảng mất backend cần thiết |
| Có phương án rollback và quản trị revision | Đã xác định source of truth và bản đã biết hoạt động |
| Có kiểm soát dependency và dữ liệu | Database/schema, PVC, Service, network và secret version tương thích |
| Quyền và chính sách deploy rõ ràng | RBAC tối thiểu, admission, audit và phê duyệt |
| Test rollout lỗi trong staging | Đã thử image lỗi, readiness lỗi, thiếu tài nguyên và cách khôi phục |

Lưu ý, nhiều hệ thống vừa cập nhật image vừa đổi schema database, cấu hình Secret hoặc contract API. `kubectl rollout undo` chỉ trả Pod template về revision phù hợp, **không đảo ngược tự động** các thay đổi dữ liệu/phụ thuộc bên ngoài. Chiến lược triển khai an toàn còn cần tương thích phiên bản, monitoring nghiệp vụ và kế hoạch phục hồi.

## Ghi nhớ

**`minReadySeconds`** yêu cầu một Pod giữ Ready liên tục đủ lâu trước khi Deployment tính nó **Available**; giá trị mặc định là **0 giây**. **`progressDeadlineSeconds`** là khoảng thời gian không có tiến triển rollout trước khi Deployment controller đánh dấu **`Progressing=False` với `ProgressDeadlineExceeded`**; mặc định thường là **600 giây** và phải lớn hơn `minReadySeconds`. Khi deadline bị vượt, Deployment **không tự rollback**. Để biết rollout có thực sự kẹt hay không, hãy đối chiếu `READY`, `UP-TO-DATE`, `AVAILABLE`, Deployment conditions, ReplicaSet mới/cũ, Pod Events và những giới hạn scheduler/network/storage. Không dùng một lần timeout của `kubectl` hay một Pod `Running` để kết luận toàn bộ rollout thành công hoặc thất bại; hãy xác định nguyên nhân rồi mới chọn tiếp tục, sửa hay rollback theo quy trình vận hành an toàn.
