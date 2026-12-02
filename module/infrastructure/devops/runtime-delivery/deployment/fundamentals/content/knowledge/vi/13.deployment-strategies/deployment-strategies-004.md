# Giới hạn bản sao không sẵn sàng và bản sao bổ sung khi cuốn chiếu

Khi triển khai phiên bản mới theo chiến lược rolling update, hệ thống thường chạy đồng thời Pod cũ và Pod mới trong một khoảng thời gian. Cách thay thế từng phần này giúp giảm gián đoạn, nhưng cần cân bằng hai giới hạn: có thể có bao nhiêu bản sao tạm thời không sẵn sàng và có thể tạo thêm bao nhiêu bản sao vượt số lượng mong muốn. Trong Kubernetes Deployment, hai tham số **maxUnavailable** và **maxSurge** kiểm soát sự cân bằng đó.

Nếu cho phép quá nhiều Pod không sẵn sàng, dịch vụ có thể thiếu năng lực phục vụ trong lúc rollout. Nếu cho phép quá ít Pod không sẵn sàng nhưng không có đủ tài nguyên để chạy Pod bổ sung, rollout có thể bị mắc kẹt vì Pod mới không được lập lịch. Vì vậy, lựa chọn hai tham số này cần dựa trên yêu cầu availability, số replica, thời gian khởi động, readiness, dung lượng node và quota của môi trường.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, maxUnavailable và maxSurge là các nút điều khiển quan trọng của rollout cuốn chiếu. Chúng giúp xác định tốc độ thay thế, mức dự phòng tài nguyên và giới hạn rủi ro khi chuyển từ phiên bản cũ sang phiên bản mới.

## 1. Rolling update thay thế Pod như thế nào?

Với Deployment, trường **spec.replicas** xác định số Pod mong muốn. Khi cập nhật Pod template, Deployment controller tạo ReplicaSet mới cho phiên bản mới và giảm dần ReplicaSet cũ. Trong một giai đoạn, cả hai ReplicaSet có thể cùng tồn tại.

Một luồng đơn giản:

1. Deployment nhận Pod template mới.
2. Controller tạo một hoặc nhiều Pod mới, trong giới hạn rollout.
3. Pod mới được lập lịch, tải image, khởi động và chạy startup/readiness probe.
4. Khi Pod mới được xem là available, controller có thể giảm số Pod cũ.
5. Quá trình lặp lại cho đến khi số Pod mới đạt số replica mong muốn và Pod cũ được thay thế.

~~~mermaid
flowchart TD
    A["Bắt đầu: N Pod phiên bản cũ"] --> B["Tạo Pod phiên bản mới"]
    B --> C["Pod mới được schedule và khởi động"]
    C --> D{"Readiness và availability đạt?"}
    D -- "Chưa" --> E["Giữ Pod cũ, chờ hoặc báo rollout chậm"]
    E --> C
    D -- "Đạt" --> F["Cho phép giảm một phần Pod cũ"]
    F --> G{"Đã thay hết Pod cũ?"}
    G -- "Chưa" --> B
    G -- "Rồi" --> H["Hoàn tất rollout"]
~~~

Việc tạo Pod mới và giảm Pod cũ không nhất thiết diễn ra từng cặp một. Controller có thể điều chỉnh số lượng theo giới hạn và trạng thái hiện tại. Hai tham số maxUnavailable và maxSurge quy định phạm vi điều chỉnh đó.

## 2. maxUnavailable là gì?

**maxUnavailable** là số lượng Pod tối đa được phép không available trong quá trình rolling update, tính so với số replica mong muốn. Nó kiểm soát mức giảm năng lực phục vụ mà rollout được phép tạo ra.

Ví dụ Deployment có 4 replica và maxUnavailable bằng 1. Trong rollout, controller có thể để số Pod available giảm xuống tối thiểu 3 do việc thay thế có chủ đích. Nếu readiness của Pod mới chưa đạt, controller cần giữ lại đủ Pod cũ để không vượt giới hạn.

Có thể diễn đạt giới hạn availability ở mức khái niệm:

\[
\text{Available tối thiểu} \approx \text{Desired replicas} - \text{maxUnavailable}
\]

Đây là cách hiểu để thiết kế rollout; số Pod thực tế còn phụ thuộc trạng thái hiện tại, tiến trình điều khiển và các sự cố ngoài kế hoạch.

### Khi maxUnavailable thấp

- Giữ lại nhiều Pod cũ trong khi Pod mới khởi động.
- Giảm mức suy giảm năng lực phục vụ do rollout.
- Có thể kéo dài thời gian triển khai nếu Pod mới khởi động chậm.
- Cần nhiều năng lực dự phòng hơn, đặc biệt khi kết hợp với maxSurge thấp.

### Khi maxUnavailable cao

- Có thể thay thế nhanh hơn vì controller được phép giảm nhiều Pod cũ.
- Giảm nhu cầu chạy đồng thời nhiều Pod mới và cũ nếu maxSurge thấp.
- Làm giảm số bản sao phục vụ trong giai đoạn chuyển đổi.
- Tăng rủi ro quá tải hoặc gián đoạn nếu lưu lượng không giảm tương ứng.

Nếu maxUnavailable bằng 0, rollout không được chủ động làm giảm số Pod available dưới số replica mong muốn chỉ để tiến hành thay thế. Điều này thường cần maxSurge lớn hơn 0 để tạo Pod mới trước khi loại Pod cũ.

## 3. maxSurge là gì?

**maxSurge** là số lượng Pod bổ sung tối đa được phép tạo vượt số replica mong muốn trong quá trình rolling update. Nó cung cấp dung lượng tạm thời để Pod mới có thể khởi động và trở nên available trước khi Pod cũ bị loại bỏ.

Ví dụ Deployment có 4 replica và maxSurge bằng 1. Trong rollout, tổng số Pod do Deployment quản lý có thể tăng lên tối đa 5 theo giới hạn surge. Khi Pod mới trở nên available, controller có thể giảm Pod cũ rồi tiếp tục thay thế.

### Khi maxSurge thấp

- Cần ít tài nguyên bổ sung hơn.
- Giảm số Pod chạy đồng thời trong giai đoạn chuyển đổi.
- Có thể khiến rollout chậm nếu phải chờ từng Pod mới available trước khi giảm Pod cũ.
- Có thể không đủ dung lượng để giữ availability nếu maxUnavailable cũng bằng 0 và cluster không lập lịch được Pod mới.

### Khi maxSurge cao

- Có thể khởi động nhiều Pod mới song song.
- Rút ngắn thời gian rollout nếu cluster có đủ CPU, memory, storage, IP và quota.
- Tăng tải tạm thời lên node, registry, network và dependency khi nhiều Pod cùng khởi động.
- Có thể làm tăng chi phí hoặc gây tranh chấp tài nguyên với workload khác.

maxSurge là giới hạn số Pod bổ sung của rollout, không phải cam kết cluster chắc chắn có đủ tài nguyên để chạy chúng. Nếu Pod mới ở trạng thái Pending do thiếu CPU, memory, quota, volume hoặc node phù hợp, rollout có thể dừng chờ.

## 4. Hai tham số phối hợp với nhau

maxUnavailable và maxSurge tạo thành một cặp giới hạn. Một tham số quyết định mức availability có thể giảm; tham số kia quyết định mức số lượng Pod có thể tăng.

| Cấu hình | Hành vi dự kiến | Đánh đổi |
| --- | --- | --- |
| maxUnavailable thấp, maxSurge cao | Giữ nhiều Pod available và tạo thêm nhiều Pod mới | Availability tốt hơn nhưng cần nhiều tài nguyên tạm thời |
| maxUnavailable cao, maxSurge thấp | Có thể giảm Pod cũ sớm và thay thế chậm theo từng đợt | Tiết kiệm tài nguyên hơn nhưng giảm năng lực phục vụ |
| maxUnavailable 0, maxSurge lớn hơn 0 | Tạo Pod mới trước khi loại Pod cũ | Hạn chế suy giảm do rollout nhưng cần capacity dự phòng |
| maxUnavailable lớn hơn 0, maxSurge 0 | Giảm Pod cũ trước hoặc trong lúc tạo Pod mới | Không cần Pod vượt desired nhưng có thể giảm availability |
| Cả hai bằng 0 | Không có bước thay thế hợp lệ | Kubernetes không chấp nhận cấu hình rolling update này |

Trong Kubernetes Deployment RollingUpdate, ít nhất một trong hai giá trị maxUnavailable hoặc maxSurge phải lớn hơn 0. Không thể vừa cấm giảm availability vừa cấm tạo Pod bổ sung.

## 5. Dùng số nguyên hay phần trăm?

Hai tham số có thể được khai báo bằng số lượng tuyệt đối hoặc phần trăm số replica mong muốn.

Ví dụ:

~~~yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 1
    maxSurge: 2
~~~

Hoặc:

~~~yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 25%
    maxSurge: 25%
~~~

Khi dùng phần trăm:

- **maxUnavailable** được làm tròn xuống (round down).
- **maxSurge** được làm tròn lên (round up).

Quy tắc làm tròn này quan trọng với Deployment có ít replica.

### Ví dụ với các quy mô khác nhau

Giả sử dùng mặc định 25% cho cả hai tham số:

| Desired replicas | maxUnavailable 25% | maxSurge 25% | Tổng Pod tối đa theo giới hạn surge |
| ---: | ---: | ---: | ---: |
| 1 | 0 | 1 | 2 |
| 3 | 0 | 1 | 4 |
| 4 | 1 | 1 | 5 |
| 5 | 1 | 2 | 7 |
| 8 | 2 | 2 | 10 |
| 10 | 2 | 3 | 13 |

Ví dụ với 3 replica, 25% của 3 là 0,75. maxUnavailable làm tròn xuống thành 0, còn maxSurge làm tròn lên thành 1. Vì vậy, mặc định có thể tạo thêm một Pod mới nhưng không cho phép rollout chủ động làm giảm số Pod available dưới 3.

Với 5 replica, 25% của 5 là 1,25. maxUnavailable thành 1 và maxSurge thành 2. Deployment có thể cho phép tối đa 1 Pod unavailable do rollout và tạo tối đa 2 Pod vượt số replica mong muốn.

Các con số trong bảng minh họa giới hạn cấu hình. Số Pod thực tế có thể thấp hơn do controller chưa cần tạo đủ surge, Pod chưa được schedule, readiness chưa đạt hoặc rollout đang chờ.

## 6. Ví dụ chọn giới hạn cho dịch vụ có 5 replica

Giả sử orders API có 5 replica, mỗi Pod phục vụ một phần lưu lượng. Đội vận hành muốn giữ ít nhất 4 Pod available trong lúc cập nhật và có đủ capacity để tạo hai Pod mới cùng lúc.

Cấu hình:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:4d3f...full-digest
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Với cấu hình này:

- Desired replicas là 5.
- maxUnavailable bằng 1, nên mức available mục tiêu thấp nhất do rollout cho phép là 4.
- maxSurge bằng 2, nên Deployment có thể tạo tối đa 2 Pod vượt số lượng mong muốn.
- Tổng số Pod đang được tính trong rollout có thể lên đến 7, chưa kể Pod cũ đang terminating vẫn có thể tiếp tục chiếm tài nguyên trong thời gian grace period.

Một chuỗi thay thế minh họa:

| Giai đoạn | Pod cũ | Pod mới | Ghi chú |
| --- | ---: | ---: | --- |
| Ban đầu | 5 | 0 | Năm Pod cũ đang phục vụ |
| Tạo đợt đầu | 5 | 2 | Có thể có tối đa hai Pod mới được tạo |
| Pod mới available | 5 | 2 | Hai Pod mới đã qua readiness và thời gian available cần thiết |
| Giảm Pod cũ | 3 | 2 | Hai Pod cũ được giảm; số Pod còn lại tiếp tục phục vụ |
| Tạo và thay tiếp | 3 | 2 hoặc nhiều hơn | Controller tiếp tục theo giới hạn |
| Hoàn tất | 0 | 5 | Năm Pod mới thay thế toàn bộ Pod cũ |

Bảng là minh họa logic, không phải lịch trình cố định của controller. Số lượng và thứ tự thực tế phụ thuộc trạng thái Pod, thời gian available, sự cố và quyết định điều khiển của Deployment.

## 7. Chọn cấu hình theo yêu cầu availability

Không nên chọn maxUnavailable và maxSurge chỉ vì dùng giá trị mặc định. Hãy bắt đầu từ số replica tối thiểu cần phục vụ và năng lực tài nguyên có thể cấp trong rollout.

### Dịch vụ cần giữ availability cao

Với API quan trọng, có thể chọn:

~~~yaml
rollingUpdate:
  maxUnavailable: 0
  maxSurge: 1
~~~

Hoặc maxSurge cao hơn nếu cluster có đủ capacity và cần rút ngắn thời gian rollout. Cấu hình này yêu cầu Pod mới available trước khi Pod cũ bị giảm theo tiến trình rollout.

Tuy nhiên, nó không đảm bảo hệ thống không gián đoạn. Pod cũ có thể gặp lỗi độc lập, node có thể mất, dependency có thể ngừng hoạt động hoặc readiness có thể đánh giá sai. Đây là giới hạn cho hành vi rollout, không phải cam kết uptime tuyệt đối.

### Dịch vụ chấp nhận suy giảm năng lực ngắn hạn

Với worker hoặc dịch vụ nền có thể giảm số replica trong một khoảng thời gian, có thể chọn maxUnavailable lớn hơn 0 và maxSurge thấp. Điều này giảm nhu cầu capacity tạm thời nhưng cần xác nhận backlog, throughput và thời gian xử lý còn trong giới hạn.

### Dịch vụ có tài nguyên khởi động đắt

Nếu mỗi Pod cần nhiều memory, GPU, volume hoặc license, maxSurge cao có thể làm cluster không đủ capacity. Có thể chọn surge nhỏ, nhưng cần cân nhắc rollout chậm và mức unavailable được phép. Một số workload có thể cần chiến lược khác như blue-green với capacity được cấp riêng hoặc rollout theo nhóm.

### Workload stateful

Deployment rolling update phù hợp nhất với workload có thể chạy nhiều phiên bản cùng lúc và không phụ thuộc vào trạng thái cục bộ khó chia sẻ. Với database, broker hoặc workload cần danh tính/volume ổn định, cần xem xét StatefulSet, chiến lược nâng cấp riêng, quorum và tương thích giao thức. Không áp dụng máy móc maxSurge/maxUnavailable của Deployment cho mọi workload.

## 8. Readiness và minReadySeconds quyết định khi nào Pod được xem là available

Một Pod có thể đang Running nhưng chưa Ready. Deployment không nên xem Pod mới là available chỉ vì container đã khởi động.

Readiness probe kiểm tra instance có thể nhận yêu cầu mới hay không. Khi readiness thất bại, Pod không được tính là ready để phục vụ thông thường và controller có thể phải giữ lại Pod cũ.

Deployment còn có **minReadySeconds**, quy định Pod phải ở trạng thái Ready liên tục trong khoảng thời gian tối thiểu trước khi được xem là Available:

~~~yaml
spec:
  minReadySeconds: 10
~~~

Tham số này giúp tránh coi một Pod vừa chuyển Ready trong chốc lát là ổn định. Nếu container crash hoặc readiness chuyển thất bại trong khoảng thời gian đó, Pod chưa đạt trạng thái Available theo yêu cầu.

minReadySeconds không thay thế readiness probe. Probe quyết định Ready; minReadySeconds bổ sung thời gian ổn định trước khi Deployment coi Pod là Available.

Nếu readiness endpoint luôn trả thành công quá sớm, rollout có thể giảm Pod cũ trước khi ứng dụng thật sự sẵn sàng. Nếu readiness quá nghiêm ngặt hoặc phụ thuộc vào dịch vụ tùy chọn, rollout có thể không tiến triển dù ứng dụng vẫn phục vụ được phần lớn chức năng.

## 9. Tài nguyên và scheduling ảnh hưởng đến maxSurge

maxSurge chỉ cho phép tạo Pod bổ sung ở cấp controller. Scheduler vẫn phải tìm node đáp ứng yêu cầu của Pod mới.

Các nguyên nhân khiến Pod surge ở trạng thái Pending:

- Thiếu CPU hoặc memory trên node.
- ResourceQuota của namespace không đủ.
- LimitRange hoặc policy từ chối cấu hình tài nguyên.
- Node selector, affinity hoặc taint/toleration không có node phù hợp.
- Pod anti-affinity hoặc topology spread hạn chế vị trí có thể schedule.
- PersistentVolume chưa được cấp hoặc không thể attach đồng thời.
- Thiếu IP hoặc giới hạn tài nguyên mạng.
- GPU, thiết bị hoặc license cần thiết không còn khả dụng.

Vì vậy, trước rollout cần tính capacity cho cả workload hiện tại và phần surge. Không chỉ cộng CPU/memory của Pod mới; cần tính thêm daemonset, sidecar, overhead runtime, giới hạn node và tài nguyên dùng chung.

### Pod terminating có thể tiếp tục chiếm tài nguyên

Khi controller giảm Pod cũ, Pod có thể ở trạng thái Terminating trong thời gian chờ graceful shutdown. Trong khoảng đó, tiến trình vẫn có thể dùng CPU, memory, volume và network. Do đó, mức sử dụng tài nguyên thực tế có thể tạm thời vượt replicas cộng maxSurge nếu tính cả Pod đang terminating.

Nếu ứng dụng có termination grace period dài hoặc drain kết nối lâu, cần dự trù phần tài nguyên này. Việc chỉ tính maxSurge có thể đánh giá thấp peak capacity của rollout.

## 10. Quan hệ với PodDisruptionBudget

PodDisruptionBudget (PDB) và maxUnavailable có tên gọi gần giống nhưng kiểm soát những tình huống khác nhau.

- **maxUnavailable** của Deployment điều khiển số Pod unavailable được phép trong quá trình rolling update do Deployment controller thực hiện.
- **maxSurge** giới hạn số Pod bổ sung trong rolling update.
- **PDB** giới hạn số Pod bị gián đoạn do các hành động eviction tự nguyện, chẳng hạn drain node qua Eviction API.

PDB không thay thế maxUnavailable/maxSurge và không phải cơ chế kiểm soát trực tiếp rolling update của Deployment. Deployment controller tự quản lý availability theo chiến lược rollout đã khai báo. Ngược lại, khi bảo trì node hoặc drain node, PDB giúp bảo vệ số Pod còn phục vụ.

Ví dụ PDB:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api
spec:
  minAvailable: 4
  selector:
    matchLabels:
      app: orders-api
~~~

PDB này yêu cầu ít nhất bốn Pod phù hợp còn available trong các eviction tự nguyện được kiểm soát bởi PDB. Cần bảo đảm selector trùng đúng workload và minAvailable không khiến node drain bị chặn vô thời hạn.

## 11. Quan hệ với Horizontal Pod Autoscaler

Horizontal Pod Autoscaler (HPA) có thể thay đổi số replica mong muốn dựa trên CPU, memory hoặc custom metrics. Khi desired replicas thay đổi, số lượng Pod cần duy trì và cách tính giới hạn phần trăm của rollout cũng có thể thay đổi.

Khi kết hợp HPA với rolling update:

- Cần dự trù capacity cho cả tải tăng do autoscaling và Pod surge.
- Tránh đặt quota sát mức sử dụng bình thường khiến HPA hoặc rollout không thể tạo Pod.
- Theo dõi desired replicas, updated replicas, available replicas và số Pod Pending.
- Kiểm tra HPA không liên tục thay đổi số replica trong lúc rollout gây khó quan sát tiến độ.
- Dùng metric phản ánh tải thực tế và đặt min/max replicas phù hợp.

HPA tăng replica không thay thế maxSurge. HPA điều chỉnh số lượng mong muốn theo tải; Deployment strategy điều khiển quá trình thay thế phiên bản.

## 12. Quan sát tiến độ rollout và phát hiện bị mắc kẹt

Một rollout có thể chậm vì Pod mới không khởi động, readiness thất bại, image không tải được hoặc thiếu capacity. Cần theo dõi:

- Desired, updated, ready và available replicas.
- Số Pod cũ và mới theo ReplicaSet.
- Pod Pending, ContainerCreating, CrashLoopBackOff hoặc ImagePullBackOff.
- Event scheduling và lý do không thể cấp tài nguyên.
- Readiness/liveness probe failure.
- CPU, memory, quota, storage, IP và node capacity.
- Error rate, latency, throughput và queue backlog.
- Trạng thái rollout và thời gian từ khi bắt đầu.

Một số lệnh:

~~~bash
kubectl rollout status deployment/orders-api
kubectl describe deployment orders-api
kubectl get rs -l app=orders-api
kubectl get pods -l app=orders-api -o wide
kubectl describe pod <pod-name>
kubectl get events --sort-by=.lastTimestamp
~~~

kubectl rollout status cho biết rollout đã hoàn tất hay đang chờ. describe và Events giúp tìm nguyên nhân Pod không được schedule hoặc probe thất bại. Cần xem cả metric ứng dụng vì rollout hoàn tất không tự động chứng minh chất lượng nghiệp vụ.

### progressDeadlineSeconds

Deployment có **progressDeadlineSeconds** để xác định khoảng thời gian tối đa không có tiến triển trước khi Deployment báo điều kiện ProgressDeadlineExceeded. Giá trị này giúp phát hiện rollout bị kẹt, nhưng bản thân nó không tự rollback. Pipeline hoặc người vận hành cần quyết định dừng, điều tra hoặc khôi phục theo runbook.

## 13. Ví dụ so sánh ba cấu hình

Giả sử một API có 6 replica. Ba cấu hình sau thể hiện ba cách cân bằng khác nhau:

| Mục tiêu | maxUnavailable | maxSurge | Đặc điểm |
| --- | ---: | ---: | --- |
| Giữ availability cao | 0 | 2 | Tạo tối đa hai Pod mới trước khi giảm Pod cũ; cần nhiều capacity dự phòng |
| Cân bằng | 1 | 1 | Cho phép giảm một Pod available và tạo một Pod bổ sung |
| Ưu tiên tiết kiệm capacity | 2 | 0 | Không tạo Pod vượt desired; chấp nhận giảm tối đa hai Pod available trong rollout |

### Cấu hình giữ availability

Với maxUnavailable bằng 0 và maxSurge bằng 2, Deployment có thể tạo hai Pod mới. Chỉ sau khi các Pod mới trở nên available, controller mới có thể giảm Pod cũ. Nếu cluster chỉ còn đủ tài nguyên cho sáu Pod, hai Pod surge có thể Pending và rollout không tiến triển.

### Cấu hình cân bằng

Với maxUnavailable bằng 1 và maxSurge bằng 1, controller có thể giảm một Pod cũ hoặc tạo một Pod mới theo trạng thái rollout. Cấu hình cần ít capacity dự phòng hơn nhưng cho phép năng lực phục vụ giảm trong một giai đoạn.

### Cấu hình tiết kiệm capacity

Với maxUnavailable bằng 2 và maxSurge bằng 0, không tạo Pod vượt số lượng mong muốn. Controller phải giảm một phần Pod cũ để có chỗ thay thế, nên có thể có ít nhất hai replica unavailable theo giới hạn rollout. Cấu hình này chỉ phù hợp khi dịch vụ chịu được mức giảm năng lực đó.

## 14. Các lỗi thiết kế thường gặp

**Đặt maxUnavailable bằng 0 và maxSurge bằng 0:** Deployment RollingUpdate không có cách thay thế Pod hợp lệ. Cần ít nhất một tham số lớn hơn 0.

**Chọn maxSurge lớn nhưng không kiểm tra capacity:** Pod mới Pending do thiếu tài nguyên hoặc quota, khiến rollout bị kẹt.

**Đặt maxUnavailable cao mà không tính tải:** số Pod còn lại có thể quá ít để xử lý lưu lượng, gây tăng latency và lỗi.

**Tin rằng maxUnavailable bằng 0 bảo đảm không downtime:** node failure, dependency outage, lỗi ứng dụng và cấu hình readiness sai vẫn có thể gây gián đoạn.

**Không thiết kế readiness đúng:** Pod mới bị đánh dấu Ready trước khi thực sự phục vụ hoặc bị đánh dấu NotReady vì dependency không thiết yếu.

**Bỏ qua Pod terminating:** tài nguyên vẫn bị chiếm trong thời gian graceful shutdown, làm peak usage cao hơn dự tính.

**Nhầm PDB với Deployment rollout budget:** PDB chủ yếu kiểm soát eviction tự nguyện; maxUnavailable/maxSurge điều khiển rolling update của Deployment.

**Không theo dõi HPA và quota:** desired replicas tăng hoặc quota chạm ngưỡng có thể làm surge không schedule được.

**Cho rằng rollout hoàn tất đồng nghĩa ứng dụng tốt:** cần xác minh error rate, latency, giao dịch nghiệp vụ và phiên bản thực tế đang nhận lưu lượng.

## 15. Checklist chọn maxUnavailable và maxSurge

- [ ] Xác định số replica mong muốn và số replica tối thiểu cần phục vụ.
- [ ] Ước lượng lưu lượng, throughput và mức tải của mỗi replica.
- [ ] Chọn mức unavailable có thể chấp nhận trong rollout.
- [ ] Chọn surge dựa trên CPU, memory, storage, IP, quota và năng lực node.
- [ ] Tính đến Pod terminating và thời gian graceful shutdown.
- [ ] Xác nhận readiness probe phản ánh khả năng phục vụ thực tế.
- [ ] Đặt minReadySeconds nếu cần thời gian ổn định trước khi coi Pod là Available.
- [ ] Kiểm tra image pull, startup time, dependency và scheduling constraints.
- [ ] Xem xét tác động của HPA và autoscaling node.
- [ ] Phân biệt Deployment rollout budget với PDB cho eviction tự nguyện.
- [ ] Đặt progressDeadlineSeconds và cảnh báo rollout chậm.
- [ ] Theo dõi available replicas, error rate, latency và throughput trong rollout.
- [ ] Có tiêu chí dừng rollout và phương án rollback/roll-forward đã được chuẩn bị.

## Kết luận

maxUnavailable giới hạn mức giảm số Pod available do rolling update; maxSurge giới hạn số Pod bổ sung vượt số replica mong muốn. maxUnavailable thấp bảo vệ availability nhưng có thể làm rollout chậm; maxSurge cao giúp tạo phiên bản mới song song nhưng cần thêm tài nguyên. Cách chọn phù hợp phải dựa trên số replica, tải, readiness, thời gian khởi động, quota, capacity và khả năng chịu suy giảm của dịch vụ. Khi kết hợp hai giới hạn với giám sát rollout và kiểm tra sau phát hành, đội vận hành có thể thay phiên bản có kiểm soát hơn.
