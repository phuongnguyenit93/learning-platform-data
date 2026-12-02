# Xử lý vòng lặp khởi động lỗi và thời gian chờ giữa các lần thử

## Khi container liên tục khởi động rồi dừng

Trong một cluster Kubernetes, Pod được giao cho kubelet trên một node để thực thi. Nếu tiến trình chính trong container thoát, bị hệ điều hành kết thúc hoặc bị probe phát hiện không còn khỏe, kubelet có thể khởi động lại container tùy theo chính sách restart của Pod và loại workload. Khi container thất bại liên tiếp trong thời gian ngắn, Kubernetes tăng dần khoảng chờ giữa các lần khởi động lại. Trong `kubectl get pods`, hiện tượng này thường được nhận diện qua trạng thái `CrashLoopBackOff`.

Tình huống này thường xuất hiện khi ứng dụng khởi động không thành công: cấu hình sai, thiếu biến môi trường, không kết nối được dependency, quyền truy cập file không đúng, tiến trình thoát do lỗi hoặc bị kết thúc vì vượt giới hạn bộ nhớ. Nó cũng có thể xảy ra khi liveness probe được cấu hình quá nghiêm ngặt khiến kubelet liên tục kết thúc container trước khi ứng dụng kịp khởi động.

Điều cần hiểu là `CrashLoopBackOff` mô tả cách Kubernetes đang chờ trước lần thử tiếp theo. Nó là một **reason trong trạng thái chờ của container**, không phải Pod phase riêng và cũng không chỉ ra nguyên nhân gốc. Muốn xử lý đúng, cần tìm lý do container kết thúc, xác định ai yêu cầu restart và kiểm tra điều kiện khiến lần khởi động kế tiếp vẫn thất bại.

## Chính sách restart của Pod

Trường `spec.restartPolicy` xác định kubelet xử lý container kết thúc như thế nào. Chính sách áp dụng cho các container trong Pod:

| Chính sách | Hành vi khi container kết thúc |
|---|---|
| `Always` | Luôn thử khởi động lại container, kể cả khi tiến trình thoát với mã 0. Đây là giá trị mặc định của Pod và là chính sách dùng cho Pod template của Deployment. |
| `OnFailure` | Khởi động lại container khi tiến trình kết thúc với mã khác 0. |
| `Never` | Không khởi động lại container sau khi kết thúc. |

Ví dụ khai báo một Pod dùng `OnFailure`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: batch-check
spec:
  restartPolicy: OnFailure
  containers:
    - name: check
      image: busybox:1.36
      command: ["sh", "-c", "./run-check.sh"]
```

`restartPolicy` điều khiển hành vi restart của container trong một Pod. Nó không quyết định số Pod mà Deployment duy trì. Với Deployment, ReplicaSet đảm bảo số Pod mong muốn; nếu một Pod bị xóa hoặc không còn tồn tại, controller có thể tạo Pod mới. Pod mới có danh tính UID mới và bắt đầu vòng đời riêng. Do đó, cần phân biệt container được khởi động lại bên trong cùng Pod với Pod được controller tạo thay thế.

Deployment và DaemonSet yêu cầu `restartPolicy: Always` trong Pod template. Job thường dùng `OnFailure` hoặc `Never` để kiểm soát cách xử lý container thất bại; Job controller theo dõi số lần thử và điều kiện hoàn tất của workload batch. Không nên chọn chính sách chỉ dựa trên tên lỗi đang nhìn thấy: cần xác định workload là dịch vụ chạy liên tục hay tác vụ có điểm kết thúc.

## Vì sao Kubernetes tăng thời gian chờ?

Nếu kubelet khởi động lại container ngay lập tức sau mỗi lần thất bại, một ứng dụng lỗi có thể tạo ra hàng loạt tiến trình khởi động, tiêu thụ CPU, bộ nhớ, I/O và gây tải lên dependency đang gặp sự cố. Cơ chế **exponential backoff** tăng dần thời gian chờ giữa các lần thử để giảm nhịp lặp và tạo cơ hội cho điều kiện bên ngoài phục hồi.

Với cấu hình mặc định phổ biến, khoảng chờ bắt đầu khoảng 10 giây, tăng theo cấp số nhân qua các lần thất bại và bị giới hạn tối đa khoảng 5 phút. Nếu container chạy ổn định đủ lâu (mặc định khoảng 10 phút), bộ đếm backoff được đặt lại. Thời gian quan sát thực tế có thể thay đổi theo phiên bản Kubernetes và cấu hình kubelet.

Ví dụ minh họa một chuỗi chờ tăng dần:

```text
Lần thất bại       Khoảng chờ trước lần thử kế tiếp
1                  khoảng 10 giây
2                  khoảng 20 giây
3                  khoảng 40 giây
4                  khoảng 80 giây
5                  khoảng 160 giây
6 trở đi           tăng tiếp, tối đa khoảng 300 giây
```

Các con số trên giải thích xu hướng backoff, không phải lịch khởi động được bảo đảm chính xác cho mọi cluster. Sự kiện, thời điểm container kết thúc, thời gian kubelet xử lý và cấu hình cụ thể có thể làm thời gian nhìn thấy khác đi.

Backoff chỉ điều tiết nhịp thử lại. Nó không sửa cấu hình, không khôi phục dependency và không làm cho ứng dụng khỏe hơn. Nếu nguyên nhân vẫn còn, container sẽ tiếp tục thất bại sau mỗi lần chờ. Khi nguyên nhân được khắc phục, lần thử kế tiếp có thể thành công; nếu container chạy ổn định đủ lâu, backoff được reset.

## Phân biệt restart với các trạng thái lỗi khác

Không phải mọi Pod không chạy đều đang trong CrashLoopBackOff. Trước khi điều tra, hãy xác định trạng thái cụ thể:

| Dấu hiệu | Ý nghĩa thường gặp | Hướng kiểm tra đầu tiên |
|---|---|---|
| `Pending` | Pod chưa được lập lịch hoặc chưa thể hoàn tất các bước chuẩn bị | Events, requests/limits, node selector, taint/toleration, PVC |
| `ErrImagePull` / `ImagePullBackOff` | Không tải được image | Tên/tag image, registry, imagePullSecret, mạng và quyền truy cập |
| `CreateContainerConfigError` | Không tạo được container do cấu hình tham chiếu hoặc khai báo không hợp lệ | ConfigMap, Secret, key, volume mount và Pod spec |
| `CrashLoopBackOff` | Container đã chạy nhưng liên tục kết thúc và đang chờ trước lần restart tiếp theo | Logs hiện tại và trước đó, exit code, reason, probe, tài nguyên |
| `OOMKilled` | Container bị kết thúc vì thiếu bộ nhớ theo cơ chế OOM | Memory limit, mức dùng bộ nhớ, log ứng dụng và node pressure |
| `Running` nhưng `Ready=False` | Container đang chạy nhưng Pod chưa đáp ứng điều kiện sẵn sàng | Readiness probe, dependency và condition của Pod |

Một Pod có thể có phase `Running` trong khi một container bên trong đang `Waiting` với reason `CrashLoopBackOff`, hoặc có container khác vẫn chạy. Pod phase, container state, readiness và restart count là các tín hiệu khác nhau; nên xem chúng cùng nhau.

## Probe ảnh hưởng thế nào đến vòng đời container?

Kubernetes cung cấp ba loại probe thường dùng để đánh giá ứng dụng:

- **Startup probe:** xác định ứng dụng đã hoàn tất khởi động hay chưa. Trong thời gian startup probe chưa thành công, liveness và readiness probe chưa được thực hiện. Probe này hữu ích cho ứng dụng khởi động chậm.
- **Liveness probe:** kiểm tra tiến trình còn hoạt động đúng cách hay không. Nếu probe thất bại liên tiếp vượt `failureThreshold`, kubelet kết thúc container và xử lý theo `restartPolicy`.
- **Readiness probe:** xác định container có sẵn sàng nhận traffic hay không. Khi readiness thất bại, Pod bị đánh dấu chưa sẵn sàng và thường bị loại khỏi endpoint phục vụ tương ứng; kubelet không khởi động lại container chỉ vì readiness probe thất bại.

Ví dụ cấu hình Deployment có startup, liveness và readiness probe:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:1.8.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Trong ví dụ này, startup probe cho ứng dụng tối đa khoảng 150 giây theo lịch kiểm tra để báo đã khởi động. Khi startup probe thành công, liveness và readiness mới bắt đầu hoạt động. Nếu endpoint liveness báo lỗi liên tục, kubelet có thể restart container; nếu chỉ endpoint readiness báo lỗi, container vẫn chạy nhưng Pod chưa được đưa vào luồng nhận traffic.

Probe phải phản ánh đúng trạng thái ứng dụng. Liveness nên phát hiện tình trạng tiến trình không thể tự phục hồi, chẳng hạn deadlock. Nếu liveness kiểm tra một dependency bên ngoài có thể tạm thời gián đoạn, toàn bộ replica có thể bị restart cùng lúc và làm tình hình nghiêm trọng hơn. Readiness phù hợp hơn để tạm ngừng nhận traffic khi ứng dụng chưa thể phục vụ. Startup probe giúp tránh liveness kết luận ứng dụng lỗi trong giai đoạn khởi động hợp lệ.

## Tìm nguyên nhân từ trạng thái, sự kiện và log

Khi thấy `CrashLoopBackOff`, hãy thu thập bằng chứng trước khi thay đổi workload. Bắt đầu bằng việc xác định Pod, node, container, số lần restart và trạng thái kết thúc gần nhất:

```bash
# Liệt kê Pod và restart count
kubectl get pods -n production -o wide

# Xem chi tiết trạng thái, probe và events của Pod
kubectl describe pod catalog-api-7d8f9c7b6d-ab123 -n production

# Xem log của lần chạy hiện tại
kubectl logs catalog-api-7d8f9c7b6d-ab123 -n production -c api

# Xem log của lần container kết thúc gần nhất
kubectl logs catalog-api-7d8f9c7b6d-ab123 -n production -c api --previous

# Xem các sự kiện mới nhất trong namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

`kubectl logs --previous` đặc biệt hữu ích vì log của tiến trình vừa kết thúc có thể chứa lỗi khởi động mà log hiện tại chưa thể hiện. Với Pod có nhiều container, cần chỉ rõ `-c` để đọc đúng container. Nếu container là init container, hãy xem tên init container và log của chính container đó.

Trong phần `Last State` của `kubectl describe pod`, chú ý `Reason`, `Exit Code`, `Started` và `Finished`. Một số dấu hiệu thường gặp:

- `Reason: OOMKilled`: container bị kết thúc do vượt ngưỡng bộ nhớ. Kiểm tra memory limit, memory request, xu hướng sử dụng bộ nhớ và log ngay trước khi bị kết thúc.
- Exit code khác 0: tiến trình báo lỗi hoặc script entrypoint kết thúc thất bại. Đọc log và xác minh lệnh, tham số, biến môi trường, quyền file và dependency.
- Exit code 0 nhưng container vẫn restart: với `restartPolicy: Always`, tiến trình chính thoát thành công vẫn được khởi động lại. Kiểm tra xem ứng dụng có được thiết kế để chạy liên tục hay đang thực hiện một tác vụ kết thúc bình thường.
- Events có thông báo probe thất bại: kiểm tra endpoint, cổng, thời gian timeout, `initialDelaySeconds`, `periodSeconds`, `failureThreshold` và thời gian khởi động thực tế.
- `FailedMount` hoặc lỗi cấu hình: kiểm tra PVC, Secret, ConfigMap, key và đường dẫn mount.

Các lệnh bổ sung giúp xem cấu hình và lịch sử rollout:

```bash
# Xem Pod dưới dạng YAML, gồm state và lastState của container
kubectl get pod catalog-api-7d8f9c7b6d-ab123 -n production -o yaml

# Xem ReplicaSet và Deployment liên quan
kubectl get deployment,replicaset,pods -n production -l app=catalog-api

# Kiểm tra lịch sử và trạng thái rollout
kubectl rollout history deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production
```

## Các nguyên nhân khởi động lỗi thường gặp

### Cấu hình ứng dụng không đầy đủ hoặc sai

Ứng dụng có thể thoát ngay khi thiếu biến môi trường, không đọc được file cấu hình hoặc không tìm thấy key trong Secret/ConfigMap. Kiểm tra tên biến, tên key, namespace và cách tham chiếu trong Pod spec. Không in giá trị bí mật ra log hoặc chia sẻ trong báo cáo sự cố; chỉ xác minh sự tồn tại và quyền truy cập cần thiết.

### Dependency chưa sẵn sàng

Ứng dụng có thể khởi động bằng cách kết nối database, message broker hoặc dịch vụ nội bộ. Nếu dependency chưa sẵn sàng, tiến trình có thể thoát ngay thay vì tiếp tục retry. Cần xác định hành vi ứng dụng: một dịch vụ lâu dài thường nên có retry với giới hạn và backoff ở cấp ứng dụng, readiness phản ánh khả năng phục vụ, còn liveness chỉ kiểm tra ứng dụng có bị kẹt hay không. Không nên để tất cả replica restart đồng thời chỉ vì một dependency dùng chung đang gián đoạn.

### Lệnh hoặc image không đúng

Sai `command`, `args`, entrypoint, kiến trúc image hoặc tag có thể khiến tiến trình kết thúc ngay. Kiểm tra image digest, command thực tế, quyền thực thi file và tương thích giữa image với node. Nếu image không thể tải xuống, trạng thái thường là `ErrImagePull` hoặc `ImagePullBackOff`, khác với CrashLoopBackOff xảy ra sau khi container đã được tạo và chạy.

### Thiếu tài nguyên hoặc OOM

Nếu ứng dụng dùng bộ nhớ vượt giới hạn, container có thể bị OOMKilled và restart. Nếu node thiếu tài nguyên, Pod có thể không được lập lịch ngay từ đầu. Cần phân biệt thiếu tài nguyên ở cấp scheduling với việc container đã chạy rồi bị kết thúc vì OOM. Xem requests, limits, metrics, node condition và xu hướng sử dụng trước khi tăng giới hạn; giới hạn cao hơn cũng có thể làm node bị quá tải nếu không tính tổng tài nguyên.

### Probe cấu hình không phù hợp

Liveness probe có thể gọi sai cổng, sai đường dẫn hoặc có timeout quá ngắn. Một ứng dụng cần 90 giây để khởi động nhưng liveness bắt đầu sau 10 giây có thể bị restart lặp lại trước khi sẵn sàng. Hãy dùng startup probe với ngưỡng phù hợp, kiểm tra readiness riêng và xác minh endpoint health thực sự phản ánh tình trạng của ứng dụng.

## Quy trình xử lý có kiểm soát

Một quy trình điều tra hiệu quả có thể đi theo thứ tự sau:

1. **Xác nhận đúng workload:** tìm namespace, Deployment/StatefulSet/Job, Pod, container và node liên quan. Xác định Pod được tạo mới hay container trong cùng Pod đang restart.
2. **Ghi nhận bằng chứng:** lấy restart count, `Last State`, exit code, reason, events, log hiện tại và `--previous`; lưu thời điểm để so sánh các lần thử.
3. **Phân loại lỗi:** phân biệt tiến trình tự thoát, OOMKilled, liveness probe thất bại, lỗi mount/cấu hình, lỗi image pull và vấn đề scheduling.
4. **Sửa nguyên nhân:** cập nhật cấu hình, quyền, dependency, tài nguyên, image hoặc probe ở nguồn quản lý phù hợp. Nếu dùng GitOps, thay đổi repository để tránh bị lần đồng bộ tiếp theo hoàn nguyên.
5. **Theo dõi lần thử kế tiếp:** xem Pod mới hoặc container restart, theo dõi events và log, kiểm tra readiness và trạng thái rollout.
6. **Xác nhận ổn định:** kiểm tra restart count có ngừng tăng, các replica đã sẵn sàng, workload nhận traffic bình thường và dependency hoạt động.

```mermaid
flowchart TD
    A[Phát hiện container restart liên tục] --> B[Kiểm tra Pod, container state và events]
    B --> C{Container đã chạy rồi kết thúc?}
    C -->|Không| D[Điều tra scheduling, image pull hoặc cấu hình tạo container]
    C -->|Có| E[Đọc logs và logs --previous]
    E --> F[Kiểm tra exit code, OOMKilled và probe]
    F --> G[Xác định nguyên nhân gốc]
    G --> H[Sửa cấu hình hoặc ứng dụng tại nguồn quản lý]
    H --> I[Theo dõi lần khởi động tiếp theo]
    I --> J{Workload ổn định và Ready?}
    J -->|Chưa| B
    J -->|Rồi| K[Xác nhận rollout và dịch vụ]
```

Không nên xóa Pod liên tục như một cách xử lý mặc định. Nếu Deployment vẫn khai báo cùng cấu hình gây lỗi, controller sẽ tạo Pod thay thế và vòng lặp tiếp tục. Xóa Pod có thể hữu ích để buộc tạo lại sau khi đã sửa nguyên nhân hoặc để loại bỏ một trạng thái bị kẹt, nhưng không thay thế việc chẩn đoán.

Nếu phiên bản mới gây lỗi, có thể cân nhắc rollback Deployment về revision ổn định sau khi kiểm tra lịch sử và tác động:

```bash
kubectl rollout undo deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production
```

Rollback thay đổi phiên bản Pod template của Deployment; nó không tự sửa mọi loại cấu hình phụ thuộc như Secret, ConfigMap được mount, database migration hoặc dữ liệu đã thay đổi. Cần xác định phạm vi rollback và theo dõi ứng dụng sau khi hoàn tất.

## Backoff, retry và khả năng phục hồi của ứng dụng

Backoff của kubelet và retry của ứng dụng là hai cơ chế ở hai lớp khác nhau. Kubelet chờ giữa các lần khởi động lại container sau khi container kết thúc. Ứng dụng có thể tự retry một yêu cầu mạng, kết nối database hoặc thao tác tạm thời trong khi tiến trình vẫn chạy. Cả hai đều cần giới hạn và cách xử lý lỗi phù hợp.

Với một dịch vụ phụ thuộc database, ví dụ, ứng dụng có thể retry kết nối theo exponential backoff có jitter, ghi log có giới hạn và tiếp tục phục vụ các chức năng không phụ thuộc database nếu thiết kế cho phép. Readiness probe có thể giữ Pod khỏi nhận traffic cho đến khi các chức năng cần thiết sẵn sàng. Liveness probe nên tập trung phát hiện tiến trình không thể phục hồi nội bộ. Cách phối hợp này giúp tránh việc restart toàn bộ replica khi dependency dùng chung tạm thời bị gián đoạn.

Nếu mọi replica retry cùng nhịp hoặc cùng restart ngay sau khi database phục hồi, hệ thống có thể tạo ra đợt tải đột biến. Jitter, giới hạn retry, circuit breaker, timeout hợp lý và backoff giúp phân tán tải. Khi thiết kế, cần tính đến cả chính sách retry trong ứng dụng, backoff của kubelet và thời gian chờ của client gọi dịch vụ để tránh nhiều tầng retry nhân lên quá mức.

## Những điều cần xác nhận sau khi xử lý

- Restart count không còn tăng qua một khoảng quan sát đủ dài.
- `Last State` không tiếp tục ghi nhận cùng lỗi và container không còn ở `CrashLoopBackOff`.
- Startup và liveness probe thành công; readiness condition phản ánh đúng khả năng nhận traffic.
- Deployment có đủ `updatedReplicas`, `readyReplicas` và `availableReplicas` theo mục tiêu.
- Sự kiện mới không còn lặp lại lỗi image, mount, probe hoặc thiếu tài nguyên.
- Ứng dụng kết nối được dependency, xử lý request bình thường và không tạo tải retry bất thường.
- Thay đổi đã được ghi vào nguồn cấu hình có thẩm quyền để lần triển khai hoặc GitOps sync tiếp theo không tái tạo lỗi.

Trong điều phối container, vòng lặp khởi động lỗi và backoff là một phần của cơ chế duy trì workload trước sự cố. Hiểu rõ restart policy, container state, probe, events và log giúp người vận hành phân biệt triệu chứng với nguyên nhân, sửa đúng lớp và xác nhận workload đã phục hồi ổn định.
