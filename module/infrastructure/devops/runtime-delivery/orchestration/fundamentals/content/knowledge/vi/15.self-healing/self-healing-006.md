# Phân biệt lỗi tạm thời với lỗi cấu hình cần con người sửa

Kubernetes có thể tự khởi động lại container, tạo lại Pod, lập lịch lại workload và thử lại một tác vụ thất bại. Những cơ chế này giúp hệ thống phục hồi khi lỗi chỉ tồn tại trong thời gian ngắn, chẳng hạn một node mất kết nối hoặc dịch vụ phụ thuộc tạm thời quá tải. Nhưng nếu nguyên nhân là cấu hình sai, quyền không đủ, image không tồn tại hoặc ứng dụng có lỗi xác định, việc thử lại thường lặp lại cùng một thất bại.

Điều quan trọng là phân biệt **lỗi có khả năng tự hết khi thử lại** với **lỗi cần thay đổi cấu hình, quyền hoặc mã ứng dụng**. Kubernetes không tự hiểu nguyên nhân nghiệp vụ của mọi lỗi. Controller phản ứng với trạng thái quan sát được và tiếp tục đưa hệ thống về trạng thái mong muốn đã khai báo. Nếu trạng thái mong muốn chứa cấu hình sai, controller có thể duy trì một workload sai rất bền bỉ.

## 1. Tự phục hồi của Kubernetes giải quyết điều gì?

Kubernetes vận hành theo mô hình khai báo. Người dùng mô tả trạng thái mong muốn, ví dụ Deployment cần ba replica. Controller liên tục so sánh trạng thái thực tế với trạng thái mong muốn rồi thực hiện hành động để giảm chênh lệch.

Ví dụ với Deployment:

1. Người vận hành khai báo `replicas: 3`.
2. Deployment controller tạo hoặc cập nhật ReplicaSet.
3. ReplicaSet controller tạo Pod để đạt ba replica.
4. Scheduler chọn node cho Pod chưa được gán node.
5. Kubelet và container runtime trên node khởi chạy container.
6. Nếu Pod bị xóa, ReplicaSet có thể tạo Pod thay thế; nếu container thoát trong Pod, kubelet xử lý theo `restartPolicy`.

```mermaid
flowchart TD
    A[Trạng thái mong muốn] --> B[Controller so sánh desired và actual]
    B --> C{Có chênh lệch?}
    C -->|Không| D[Tiếp tục quan sát]
    C -->|Có| E[Thực hiện hành động điều chỉnh]
    E --> F[Kubelet / Scheduler / API controllers]
    F --> G[Trạng thái thực tế thay đổi]
    G --> B
    D --> B
```

Vòng lặp này là **reconciliation**. Nó có thể tự phục hồi khi nguyên nhân biến mất mà không cần sửa trạng thái mong muốn. Nhưng controller không nhất thiết biết vì sao ứng dụng lỗi và không tự sửa nội dung cấu hình sai.

### Những việc Kubernetes có thể tự làm

- Khởi động lại container khi container kết thúc theo `restartPolicy`.
- Tạo Pod mới khi Pod do Deployment, StatefulSet, DaemonSet hoặc Job quản lý bị mất theo quy tắc của controller.
- Lập lịch Pod chưa được gán node khi có node phù hợp.
- Thử lại việc tạo Pod hoặc thực hiện tác vụ theo cơ chế backoff của controller.
- Cập nhật endpoint Service khi Pod readiness thay đổi.
- Thay Pod trên node khác khi controller và scheduler có thể tìm được vị trí phù hợp.

### Những việc thường cần con người hoặc hệ thống quản trị sửa

- Sửa image tag/digest không tồn tại hoặc registry credential sai.
- Bổ sung ConfigMap, Secret, key hoặc biến môi trường bị thiếu.
- Sửa port, path, command, arguments hoặc probe cấu hình sai.
- Cấp quyền RBAC/IAM phù hợp hoặc sửa ServiceAccount.
- Điều chỉnh request/limit, node selector, affinity, taint/toleration hoặc topology constraint không thể thỏa.
- Sửa PVC, StorageClass, access mode hoặc cấu hình CSI không phù hợp.
- Sửa lỗi ứng dụng khiến mọi lần khởi chạy đều thất bại.

## 2. Lỗi tạm thời và lỗi cấu hình khác nhau thế nào?

Lỗi tạm thời (transient failure) thường có thể hết khi điều kiện bên ngoài thay đổi hoặc khi thử lại sau một khoảng chờ. Lỗi cấu hình hoặc lỗi xác định (deterministic failure) thường tiếp tục xảy ra cho tới khi có thay đổi về cấu hình, quyền, image hoặc mã nguồn.

| Dấu hiệu | Lỗi tạm thời | Lỗi cấu hình/xác định |
| --- | --- | --- |
| Tính lặp lại | Có thể biến mất ở lần thử sau | Thường tái diễn với cùng đầu vào và môi trường |
| Phụ thuộc môi trường | Thường gắn với mạng, node, registry, dịch vụ ngoài hoặc thiếu năng lực nhất thời | Thường gắn với manifest, credential, image, quyền, port, volume hoặc code |
| Hiệu quả của retry | Có thể thành công sau khi dịch vụ hồi phục | Thường lặp lại cùng lỗi và tiêu tốn tài nguyên |
| Hướng xử lý | Chờ có giới hạn, retry có backoff, theo dõi điều kiện phục hồi | Xác định nguyên nhân và sửa cấu hình/quyền/image/code |
| Ví dụ | DNS tạm thời không phản hồi, registry timeout, node reboot | Sai password, thiếu Secret, image tag sai, probe trỏ nhầm port |

Không phải mọi lỗi đều thuộc tuyệt đối một nhóm. `ImagePullBackOff` có thể do registry tạm ngừng, nhưng cũng có thể do image tag không tồn tại hoặc `imagePullSecret` sai. `FailedScheduling` có thể do node tạm thời hết CPU, nhưng cũng có thể do `nodeSelector` trỏ tới nhãn không có trên bất kỳ node nào. Phải đọc nguyên nhân cụ thể, không suy luận chỉ từ tên trạng thái.

### Bốn câu hỏi để phân loại

1. **Điều kiện gây lỗi có thể tự thay đổi không?** Một node đang reboot có thể trở lại; một giá trị `containerPort` sai sẽ không tự đổi.
2. **Lỗi có xuất hiện giống nhau qua nhiều lần thử không?** Cùng exit code và cùng thông báo cấu hình qua nhiều lần restart thường gợi ý lỗi xác định.
3. **Có bằng chứng từ thành phần phụ thuộc không?** Registry, DNS, storage backend, cloud API hoặc node có thể đang gặp sự cố.
4. **Một thay đổi nhỏ có thể làm lỗi biến mất không?** Nếu sửa tên Secret, image tag hoặc RBAC là điều kiện cần, retry đơn thuần không đủ.

## 3. Cơ chế restart và backoff

`restartPolicy` điều khiển việc kubelet khởi động lại container trong cùng Pod:

| Giá trị | Hành vi khi container kết thúc | Loại workload thường dùng |
| --- | --- | --- |
| `Always` | Kubelet khởi động lại container sau mọi lần kết thúc, kể cả exit code `0` | Deployment, StatefulSet, DaemonSet và Pod thông thường |
| `OnFailure` | Khởi động lại container khi container kết thúc với lỗi | Pod của Job khi muốn thử lại trong cùng Pod |
| `Never` | Không khởi động lại container trong Pod hiện tại | Pod của Job khi muốn controller tạo Pod mới cho lần thử tiếp theo |

Deployment, StatefulSet và DaemonSet yêu cầu Pod template dùng `Always`. Job chỉ chấp nhận `OnFailure` hoặc `Never`.

### Vì sao có backoff?

Nếu container lỗi liên tục, restart ngay lập tức có thể tạo vòng lặp tốn CPU, bộ nhớ, kết nối và log. Kubelet dùng thời gian chờ tăng dần (exponential backoff) trước khi thử khởi động lại. Mức chờ thường bắt đầu khoảng 10 giây, tăng dần và có thể đạt mức trần khoảng 5 phút; chi tiết phụ thuộc phiên bản và cấu hình kubelet.

`CrashLoopBackOff` cho biết container đã thất bại lặp lại và đang chờ trước lần khởi động lại tiếp theo. Đây là trạng thái backoff, không phải nguyên nhân gốc. Cần xem exit code, reason, log lần chạy trước, probe và sự kiện của Pod.

### Container restart không giống Pod replacement

- Khi container restart, Pod UID thường giữ nguyên; container mới có container ID mới. Volume của Pod như `emptyDir` và PVC vẫn gắn với Pod.
- Khi Pod bị xóa và controller tạo Pod mới, Pod UID thay đổi. Writable layer của container cũ không được mang sang Pod mới; volume phụ thuộc loại lưu trữ và chính sách của nó.

Nếu một Pod liên tục bị tạo lại, cần tìm nguyên nhân controller hoặc node khiến Pod mất. Nếu chỉ container restart trong cùng Pod, hãy tập trung vào tiến trình, probe, tài nguyên và runtime.

## 4. Retry có ích khi nào và có thể gây hại ra sao?

Retry phù hợp khi lỗi có khả năng hết trong một khoảng thời gian hợp lý, ví dụ request tới API phụ thuộc bị timeout ngắn. Retry không thể sửa password sai, schema không tương thích hoặc file cấu hình thiếu.

Một chính sách retry tốt nên có:

- **Giới hạn số lần thử:** tránh vòng lặp vô hạn với tác vụ hữu hạn.
- **Exponential backoff:** tăng khoảng chờ giữa các lần thử.
- **Jitter:** thêm độ ngẫu nhiên để nhiều client không retry cùng thời điểm.
- **Timeout tổng:** giới hạn thời gian chờ toàn bộ thao tác.
- **Phân loại lỗi:** chỉ retry lỗi tạm thời; lỗi xác thực hoặc request không hợp lệ thường cần dừng và báo lỗi.
- **Idempotency:** bảo đảm retry không tạo tác dụng phụ trùng lặp, đặc biệt với thao tác ghi hoặc thanh toán.
- **Giới hạn retry toàn hệ thống:** tránh mỗi tầng tự retry làm số request nhân lên theo cấp số nhân.

Ví dụ, một ứng dụng gọi dịch vụ thanh toán có thể retry lỗi kết nối tạm thời với backoff và idempotency key. Nếu dịch vụ trả lỗi xác thực `401` do credential hết hạn, ứng dụng cần làm mới credential hoặc yêu cầu quản trị sửa; retry cùng token sẽ không giúp.

### Retry storm và khuếch đại sự cố

Giả sử 100 Pod cùng gọi một database đang quá tải. Nếu mỗi Pod retry liên tục, database nhận thêm nhiều request đúng lúc năng lực đã giảm. Tình trạng này làm độ trễ tăng, timeout nhiều hơn và kích hoạt thêm retry.

Để tránh khuếch đại:

- Dùng exponential backoff và jitter.
- Đặt timeout và retry budget cho từng request.
- Dùng circuit breaker ở tầng ứng dụng hoặc service mesh khi phù hợp.
- Hạn chế số kết nối và concurrency tới dependency.
- Không để liveness probe restart mọi Pod chỉ vì database đang tạm mất kết nối.
- Dùng readiness để ngừng nhận request nếu Pod thực sự không thể phục vụ.

## 5. Phân loại lỗi theo giai đoạn vòng đời Pod

Chẩn đoán nhanh hơn nếu xác định lỗi xảy ra ở giai đoạn nào: API admission, scheduling, image pull, mount volume, container startup, health check hay xử lý request.

| Giai đoạn | Lỗi có thể tạm thời | Lỗi cấu hình/xác định | Hướng kiểm tra đầu tiên |
| --- | --- | --- | --- |
| API request/admission | API server hoặc webhook tạm thời không phản hồi | Schema sai, policy từ chối, thiếu trường bắt buộc | Response từ `kubectl apply`, admission event và webhook logs |
| Scheduling | Node tạm thời thiếu CPU/memory hoặc đang cordon | Node selector không khớp, taint không có toleration, topology constraint bất khả thi | `kubectl describe pod`, node labels, taints và allocatable |
| Image pull | Registry timeout, DNS hoặc mạng registry gián đoạn | Image tag sai, image private thiếu credential, quyền registry bị từ chối | Pod events, image name, `imagePullSecrets`, registry status |
| Volume mount | CSI controller/node plugin hoặc storage backend tạm lỗi | PVC sai, StorageClass không tồn tại, access mode/topology không tương thích | PVC/PV events, VolumeAttachment và CSI logs |
| Container startup | Node/runtime bận, dependency khởi động chậm | Command/args sai, biến môi trường thiếu, binary hoặc thư viện không tồn tại | Container logs, exit code, Pod events |
| Health check | Dependency tạm chậm, ứng dụng đang warm up | Probe path/port sai, timeout quá ngắn, liveness kiểm tra sai điều kiện | Probe events, cấu hình probe và log ứng dụng |
| Runtime request | Network timeout hoặc dependency quá tải | Credential sai, endpoint sai, schema/config không tương thích | Application logs, trace, DNS, network policy và dependency health |

## 6. Scheduling: thiếu năng lực hay constraint sai?

Pod `Pending` không đồng nghĩa cluster bị lỗi. Scheduler có thể chưa tìm được node thỏa mọi điều kiện.

### Tình huống có thể tự hết

- Node đang khởi động lại hoặc tạm thời `NotReady`.
- Một workload khác kết thúc và giải phóng CPU/bộ nhớ.
- Autoscaler bổ sung node mới, nếu cluster autoscaler được cấu hình và có quota/capacity ở hạ tầng.
- Một volume detach khỏi node cũ và có thể attach lại.

### Tình huống cần sửa cấu hình

- `nodeSelector` yêu cầu label không tồn tại.
- Node affinity hoặc topology spread constraint loại tất cả node.
- Pod yêu cầu GPU hoặc extended resource không có trong cluster.
- Taint không có toleration tương ứng.
- PVC có topology không tương thích với node mà Pod được phép chạy.
- CPU/memory request lớn hơn năng lực của mọi node phù hợp.

Thông báo `FailedScheduling` thường chỉ rõ điều kiện nào không thỏa. Không nên giảm request hoặc bỏ constraint ngay khi chưa xác định workload thực sự cần tài nguyên và vị trí nào.

## 7. ImagePullBackOff: mạng hay thông tin image sai?

Kubernetes cần tải image trước khi khởi chạy container. Nếu tải thất bại, Pod có thể chuyển sang `ErrImagePull` rồi `ImagePullBackOff`.

| Nguyên nhân | Khả năng phân loại | Hành động |
| --- | --- | --- |
| Registry tạm thời không truy cập được | Có thể tạm thời | Kiểm tra registry/network/DNS; để kubelet thử lại theo backoff |
| Registry rate limit hoặc quá tải | Có thể tạm thời hoặc cần tăng quota | Kiểm tra response và giới hạn pull; dùng cache/mirror nếu phù hợp |
| Image tag hoặc digest không tồn tại | Lỗi tham chiếu image | Sửa image reference và triển khai lại |
| Private registry thiếu `imagePullSecrets` | Lỗi cấu hình credential | Tạo/cập nhật Secret registry và gắn đúng ServiceAccount/Pod |
| Credential hết hạn hoặc bị thu hồi | Lỗi danh tính/quyền, cần cấp credential hợp lệ | Làm mới credential và xác minh quyền pull |
| Node không tin CA của registry | Lỗi cấu hình trust/runtime | Cài CA đúng theo quy trình node/runtime |

Retry có thể giúp khi registry phục hồi. Nếu image tag sai hoặc credential không hợp lệ, mỗi lần retry sẽ lặp cùng lỗi. Cần xem thông báo trong Pod Events thay vì chỉ nhìn trạng thái `ImagePullBackOff`.

## 8. Container startup và CrashLoopBackOff

Container có thể thoát ngay sau khi khởi chạy vì command sai, thiếu biến môi trường, lỗi cấu hình, dependency không sẵn sàng hoặc lỗi trong code.

Các trường cần kiểm tra:

- `state.waiting.reason`, `state.terminated.reason`, `exitCode` và `signal`.
- `lastState.terminated` để xem lần chạy trước.
- `restartCount` để biết số lần container restart.
- `kubectl logs --previous` để xem log trước lần restart gần nhất.
- Pod Events để phát hiện lỗi mount, pull image, probe hoặc runtime.

Ví dụ:

```bash
kubectl get pod <pod-name> -o wide
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c <container-name>
kubectl logs <pod-name> -c <container-name> --previous
```

### Cách đọc exit code

Exit code giúp định hướng nhưng không tự chứng minh nguyên nhân:

| Dấu hiệu | Ý nghĩa có thể có | Cần xác minh |
| --- | --- | --- |
| `0` | Tiến trình kết thúc thành công | Với Deployment/DaemonSet, `Always` vẫn restart container; có thể command kết thúc ngoài ý muốn |
| `1` | Lỗi ứng dụng tổng quát | Log, exception, cấu hình và dependency |
| `126` | Có thể không thực thi được command | Quyền file, binary, mount và shell |
| `127` | Command không tìm thấy | Image, PATH, command/args |
| `137` | Tiến trình thường bị SIGKILL; có thể do OOM hoặc bị kết thúc cưỡng bức | `reason`, memory usage, node pressure và termination events |
| `139` | Có thể do segmentation fault | Log ứng dụng, runtime và lỗi native library |

Exit code phụ thuộc ứng dụng và shell. Ví dụ `137` không tự động chứng minh OOMKilled; cần xem `reason` trong container status và sự kiện node.

### Lỗi ứng dụng hay lỗi cấu hình?

- Nếu log báo thiếu biến môi trường hoặc không đọc được file cấu hình, kiểm tra ConfigMap/Secret, key, mount path và namespace.
- Nếu log báo không xác thực được, kiểm tra credential, expiry, RBAC/IAM và thời điểm rotation.
- Nếu log báo lỗi parse, kiểm tra định dạng, version schema và giá trị cấu hình.
- Nếu process bị OOMKilled, kiểm tra memory request/limit và mức sử dụng thực tế; tăng limit chỉ khi workload thực sự cần thêm bộ nhớ.
- Nếu process chết do dependency timeout, kiểm tra DNS, route, NetworkPolicy, firewall và tình trạng dependency trước khi thay đổi liveness.

## 9. Probe: phân biệt chưa sẵn sàng với tiến trình cần restart

Readiness, liveness và startup probe tạo ra các phản ứng khác nhau:

| Probe | Khi thất bại | Có restart container? | Khi nên dùng |
| --- | --- | --- | --- |
| Readiness | Container/Pod chuyển NotReady; endpoint bị loại khỏi Service thông thường | Không | Ứng dụng chưa thể nhận request nhưng có thể tiếp tục chạy và phục hồi |
| Liveness | Kubelet kết thúc container sau ngưỡng thất bại | Có, theo restart policy | Tiến trình bị treo hoặc không thể tự phục hồi |
| Startup | Kubelet kết thúc container nếu startup không thành công trong giới hạn | Có, theo restart policy | Ứng dụng khởi động lâu hoặc có giai đoạn bootstrap |

Ví dụ: database tạm thời không truy cập được. Readiness có thể chuyển false để ngừng gửi request tới Pod. Nếu liveness cũng kiểm tra database, tất cả Pod có thể restart đồng loạt, dù tiến trình vẫn hoạt động và chỉ cần chờ database hồi phục.

Probe cấu hình sai là lỗi cấu hình. Ví dụ `/healthz` thực tế lắng nghe ở port 8080 nhưng probe gọi port 80; kubelet sẽ liên tục đánh dấu thất bại. Retry không thể sửa port sai. Hãy kiểm tra endpoint, port, scheme, timeout, threshold và thời gian khởi động.

## 10. Job và giới hạn thử lại

Job là workload hữu hạn. Controller theo dõi số lần hoàn tất thành công và thất bại; `backoffLimit` giới hạn số lần thất bại được phép trước khi Job bị đánh dấu Failed. Mặc định `backoffLimit` thường là 6 nếu không khai báo.

Hai cách thử lại:

- `restartPolicy: OnFailure`: kubelet restart container lỗi trong cùng Pod; số lần restart container được tính vào cơ chế backoff của Job.
- `restartPolicy: Never`: Pod thất bại được giữ lại để quan sát, Job controller có thể tạo Pod mới cho lần thử tiếp theo.

Ví dụ:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: invoice-export
spec:
  backoffLimit: 3
  activeDeadlineSeconds: 900
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: exporter
          image: example.com/finance/exporter:2.1
          args: ["--period", "daily"]
```

`backoffLimit` giới hạn lần thất bại; `activeDeadlineSeconds` giới hạn tổng thời gian Job được phép chạy. Nếu chương trình luôn lỗi do tham số sai hoặc thiếu quyền, Job sẽ thử lại đến giới hạn rồi thất bại. Cần sửa nguyên nhân và tạo Job mới hoặc khởi chạy lại theo quy trình.

Tác vụ cần retry phải idempotent hoặc có cơ chế chống thực hiện trùng. Nếu một lần chạy đã ghi dữ liệu một phần rồi Pod bị mất, lần thử tiếp theo cần biết cách tiếp tục an toàn hoặc dọn trạng thái dở dang.

## 11. ConfigMap, Secret, RBAC và lỗi phụ thuộc cấu hình

Các lỗi sau thường không tự biến mất khi kubelet restart container:

| Lỗi | Vì sao retry không đủ? | Việc cần sửa |
| --- | --- | --- |
| ConfigMap không tồn tại | Pod không thể lấy object được tham chiếu | Tạo đúng ConfigMap trong namespace hoặc sửa tên tham chiếu |
| Secret thiếu key | Container không có giá trị cần thiết | Bổ sung key và xác minh nguồn phát hành credential |
| Password sai/hết hạn | Hệ thống đích từ chối cùng credential | Rotation hoặc cấp lại credential, sau đó reload consumer |
| ServiceAccount thiếu quyền | API server tiếp tục trả `Forbidden` | Sửa Role/RoleBinding tối thiểu cần thiết |
| Image pull credential sai | Registry tiếp tục từ chối xác thực | Sửa `imagePullSecret` hoặc workload identity |
| Port/path probe sai | Kubelet gọi sai endpoint mỗi lần kiểm tra | Sửa probe theo ứng dụng thực tế |
| Config schema không tương thích | Ứng dụng parse cùng dữ liệu sai ở mọi lần chạy | Sửa cấu hình hoặc phiên bản ứng dụng |

Khi cập nhật Secret hoặc ConfigMap:

- Biến môi trường đã nạp vào container không tự đổi; cần restart/rollout để nhận giá trị mới.
- Secret/ConfigMap volume có thể được cập nhật eventual consistency; ứng dụng phải đọc lại file hoặc reload.
- Mount bằng `subPath` không nhận cập nhật tự động.
- Sau khi sửa, kiểm tra mọi replica đã dùng phiên bản cấu hình mong muốn và dependency chấp nhận giá trị mới.

## 12. Storage và lỗi attach/mount

Pod có thể ở `Pending` hoặc `ContainerCreating` vì volume chưa attach/mount được. Một số lỗi storage có thể tạm thời, ví dụ CSI controller đang restart hoặc backend chậm. Một số lỗi cần sửa, ví dụ StorageClass không tồn tại, access mode không được hỗ trợ hoặc volume nằm ở zone không phù hợp.

| Dấu hiệu | Có thể tạm thời khi | Cần sửa khi |
| --- | --- | --- |
| PVC `Pending` | Provisioner đang xử lý hoặc backend tạm chậm | StorageClass/provisioner sai, không có quota hoặc topology không thể thỏa |
| `FailedAttachVolume` | Attach/detach cũ chưa hoàn tất hoặc CSI backend tạm lỗi | Volume không hỗ trợ node/zone hoặc cấu hình driver sai |
| `Multi-Attach error` | Volume đang detach khỏi node cũ | Có hai workload cùng yêu cầu volume theo cách backend không hỗ trợ |
| `FailedMount` | Node plugin hoặc backend tạm không phản hồi | Secret CSI, quyền, filesystem hoặc mount option sai |

Kiểm tra PVC/PV, StorageClass, VolumeAttachment, Pod Events và log CSI controller/node plugin. Với StatefulSet, không cưỡng bức detach volume khi node cũ có thể vẫn đang ghi dữ liệu; cần xác minh fencing và trạng thái ứng dụng trước khi failover.

## 13. Controller không sửa cấu hình sai

Controller làm việc theo trạng thái mong muốn được lưu trong API. Nếu Deployment yêu cầu image `orders:9.9` nhưng registry chỉ có `orders:1.0`, controller vẫn duy trì Pod template chứa `9.9`. Kubelet tiếp tục thử pull image và backoff; không có cơ chế tự chọn image gần nhất.

Tương tự:

- Nếu readiness probe trỏ sai port, kubelet tiếp tục probe đúng port đã khai báo.
- Nếu ServiceAccount không có quyền, API server tiếp tục từ chối request.
- Nếu node selector không khớp node nào, scheduler tiếp tục không tìm được node.
- Nếu PVC yêu cầu access mode mà driver không hỗ trợ, provisioner không thể tự thay đổi yêu cầu.
- Nếu ứng dụng có bug làm process thoát với cùng lỗi, kubelet có thể restart nhưng không sửa code.

Khi sửa cấu hình, hãy thay đổi nguồn khai báo có thẩm quyền (GitOps repository, Helm values, Kustomize overlay hoặc manifest pipeline). Nếu chỉ sửa trực tiếp object trong cluster mà hệ thống GitOps vẫn giữ cấu hình cũ, controller GitOps có thể ghi đè thay đổi thủ công.

## 14. Quy trình chẩn đoán và quyết định retry hay sửa

Một quy trình ngắn, có thể áp dụng cho Pod, Deployment và Job:

1. **Xác định phạm vi:** một container, một Pod, một node, một namespace hay nhiều workload cùng lúc?
2. **Xác định giai đoạn lỗi:** admission, scheduling, image pull, volume mount, startup, probe hay request runtime?
3. **Thu thập bằng chứng:** Pod conditions, container state/exit code, Events, log hiện tại và `--previous`, metric node và trạng thái dependency.
4. **Phân loại nguyên nhân:** lỗi có khả năng tự hết hay cần thay đổi spec, credential, quyền, image hoặc code?
5. **Chọn hành động:** retry có giới hạn cho lỗi tạm thời; sửa nguồn cấu hình cho lỗi xác định; tạm dừng rollout nếu phiên bản mới gây lỗi.
6. **Xác minh phục hồi:** Pod Ready, endpoint được đưa lại vào Service, Job hoàn tất, rollout tiến triển và dependency không bị retry storm.
7. **Ghi nhận phòng ngừa:** thêm alert, validation, policy, test cấu hình hoặc runbook để lỗi không tái diễn.

### Ma trận quyết định

| Bằng chứng | Hành động trước mắt | Hành động tiếp theo |
| --- | --- | --- |
| Dependency báo sự cố ngắn hạn, lỗi giảm sau khi chờ | Retry có backoff và timeout | Theo dõi dependency, giới hạn concurrency và cảnh báo |
| Node NotReady nhưng đang phục hồi | Chờ controller/scheduler xử lý; kiểm tra replica còn lại | Xác minh capacity và nguyên nhân node mất kết nối |
| Registry timeout trên nhiều node | Kiểm tra registry/network; tránh rollout thêm nếu image không tải được | Khôi phục registry/mirror và theo dõi pull rate |
| Sai image tag, thiếu Secret hoặc `Forbidden` | Dừng retry/rollout vô ích và sửa nguồn cấu hình | Xác minh Pod mới dùng đúng image/credential/quyền |
| Probe liên tục thất bại với cùng port/path | Kiểm tra manifest và endpoint ứng dụng | Sửa probe, rollout và theo dõi Ready condition |
| Job thất bại cùng exit code qua nhiều lần thử | Dừng hoặc để Job chạm giới hạn theo chính sách | Sửa tham số, code hoặc dependency; chạy lại với idempotency |
| PVC/CSI lỗi lặp lại | Tránh xóa claim hoặc cưỡng bức detach khi chưa rõ dữ liệu | Kiểm tra topology, driver và trạng thái backend |

## 15. Lệnh quan sát hữu ích

```bash
# Trạng thái Pod, restart count và node
kubectl get pods -A -o wide

# Chi tiết trạng thái, reason và events
kubectl describe pod <pod-name> -n <namespace>

# Log hiện tại và lần chạy trước
kubectl logs <pod-name> -c <container-name> -n <namespace>
kubectl logs <pod-name> -c <container-name> -n <namespace> --previous

# Trạng thái Deployment và rollout
kubectl get deployments,replicasets -n <namespace>
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>

# Job và PVC
kubectl get jobs,pods,pvc -n <namespace>
kubectl describe job <job-name> -n <namespace>
kubectl describe pvc <pvc-name> -n <namespace>

# Sự kiện gần đây
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp

# Node health và tài nguyên
kubectl get nodes
kubectl describe node <node-name>
kubectl top nodes
kubectl top pods -n <namespace>
```

`kubectl top` cần metrics-server hoặc nguồn metrics tương ứng. Events có thể bị dọn theo thời gian; hãy thu thập chúng sớm và đối chiếu log, metric cùng timestamp. Không chỉ dựa vào một trạng thái như `CrashLoopBackOff` hoặc `Pending` để kết luận nguyên nhân.

## 16. Những nhầm lẫn thường gặp

- **Kubernetes tự sửa mọi lỗi vì có self-healing:** không đúng. Nó duy trì trạng thái mong muốn và thực hiện retry/recreate; cấu hình sai vẫn cần được sửa.
- **`CrashLoopBackOff` là nguyên nhân gốc:** không đúng. Đây là trạng thái chờ giữa các lần restart; cần xem exit code, logs, probes và events.
- **Retry càng nhiều thì khả năng phục hồi càng cao:** không đúng. Retry vô hạn có thể tạo retry storm và làm dependency quá tải hơn.
- **`ImagePullBackOff` luôn là lỗi registry tạm thời:** không đúng. Sai tag, credential hoặc CA có thể khiến mọi lần thử thất bại.
- **Pod `Pending` luôn có nghĩa cluster thiếu CPU:** không đúng. Constraint, taint, affinity, GPU, volume topology hoặc quota cũng có thể ngăn scheduling.
- **Readiness thất bại sẽ restart container:** không đúng. Readiness loại endpoint khỏi traffic; liveness/startup mới có thể kết thúc container.
- **Job tự thử lại vô hạn:** không đúng. Job có `backoffLimit` và có thể có `activeDeadlineSeconds` để giới hạn.
- **Controller sẽ tự đổi image sang phiên bản tốt:** không đúng. Nó dùng image được khai báo trong Pod template.
- **Sửa trực tiếp object trong cluster luôn giữ nguyên:** không đúng nếu GitOps hoặc pipeline tiếp tục áp dụng nguồn cấu hình cũ.
- **Xóa Pod là cách sửa mọi lỗi:** không đúng. Pod mới thường lặp lại cùng lỗi nếu nguyên nhân nằm trong spec, dependency hoặc dữ liệu.

## Tự kiểm tra

**Tình huống 1:** Một Deployment có ba replica. Một Pod bị xóa do node mất kết nối; hai Pod còn lại vẫn phục vụ. Đây có phải lỗi tạm thời không? Kubernetes có thể tự làm gì và cần theo dõi điều gì?

**Tình huống 2:** Pod ở `ImagePullBackOff`. Làm thế nào phân biệt registry tạm lỗi với image tag sai hoặc thiếu credential?

**Tình huống 3:** Một container ở `CrashLoopBackOff`, exit code và log giống nhau qua nhiều lần restart. Vì sao không nên chỉ tăng số lần retry? Những thông tin nào cần xem trước?

**Tình huống 4:** Deployment Pod không Ready vì readiness probe gọi nhầm port. Vì sao restart container không sửa được lỗi này? Cần sửa ở đâu?

**Tình huống 5:** Job chạy tác vụ ghi dữ liệu, sau đó thất bại và được tạo Pod mới để retry. Những điều kiện nào giúp tránh ghi trùng hoặc dữ liệu dở dang?

**Tình huống 6:** GitOps liên tục khôi phục image tag cũ sau khi operator sửa Deployment trực tiếp. Nguồn nào cần cập nhật để thay đổi được giữ bền vững?

Gợi ý trả lời:

1. Node mất kết nối có thể là lỗi tạm thời. ReplicaSet có thể tạo Pod thay thế và scheduler chọn node phù hợp khi cluster ổn định. Theo dõi Node condition, số replica Ready, Pod events, capacity và EndpointSlice.
2. Đọc Pod Events để xem lỗi DNS/timeout, rate limit, `not found`, `unauthorized` hoặc lỗi CA. Đối chiếu image reference, registry status, `imagePullSecrets` và quyền của credential.
3. Backoff chỉ làm chậm lần thử tiếp theo, không sửa lỗi xác định. Xem `lastState`, exit code/reason, `kubectl logs --previous`, Pod Events, command/args, config, Secret, probe và resource pressure.
4. Kubelet tiếp tục gọi sai port theo manifest; restart không thay đổi cấu hình. Sửa `readinessProbe` trong nguồn khai báo Deployment rồi rollout và xác minh Pod Ready.
5. Tác vụ cần idempotency key, transaction hoặc checkpoint, xác định ranh giới commit và có quy trình phục hồi/dọn dữ liệu dở dang. Retry cần backoff và giới hạn số lần.
6. Cập nhật GitOps repository, Helm values hoặc Kustomize overlay đang là nguồn có thẩm quyền, rồi để pipeline/controller áp dụng thay đổi.

Tự phục hồi hiệu quả khi lỗi có thể biến mất mà không cần thay đổi trạng thái mong muốn. Khi lỗi lặp lại với cùng nguyên nhân, hãy dùng log, event, trạng thái container và điều kiện scheduling để xác định cấu hình hoặc thành phần cần sửa. Retry có giới hạn giúp vượt qua gián đoạn ngắn; sửa đúng nguồn cấu hình giúp ngăn controller lặp lại một trạng thái lỗi.
