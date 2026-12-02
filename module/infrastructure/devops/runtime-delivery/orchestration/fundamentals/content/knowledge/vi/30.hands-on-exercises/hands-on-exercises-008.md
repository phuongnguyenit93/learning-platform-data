# Thử tăng tải và theo dõi mở rộng ứng dụng cùng năng lực cụm

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, Kubernetes có thể mở rộng số Pod của ứng dụng khi tải tăng và kết hợp với cơ chế mở rộng node để bổ sung capacity cho cluster. Hai cơ chế này hoạt động ở hai lớp khác nhau: HorizontalPodAutoscaler (HPA) điều chỉnh số replica của workload; Cluster Autoscaler hoặc cơ chế tương đương của nhà cung cấp điều chỉnh số node khi Pod không thể được schedule do thiếu tài nguyên.

Bài thực hành này triển khai một ứng dụng mẫu có thể tiêu thụ CPU, tạo tải có kiểm soát, quan sát HPA tăng replica, sau đó theo dõi tình trạng scheduling và capacity của node. Người học cũng dừng tải để quan sát scale-down, đọc các chỉ số và phân tích trường hợp HPA tăng Pod nhưng cluster không thêm node.

## 1. Mục tiêu thực hành

Sau bài thực hành, người học có thể:

- Kiểm tra cluster có cung cấp Resource Metrics API cho HPA hay không.
- Triển khai một workload có CPU request rõ ràng và Service nội bộ.
- Cấu hình HPA theo CPU utilization với ngưỡng mục tiêu.
- Tạo tải thử nghiệm và quan sát số replica thay đổi.
- Đọc CPU request, usage, desired replicas, current replicas và Pod readiness.
- Phân biệt scale ứng dụng với scale năng lực node.
- Nhận biết Pod Pending do thiếu capacity và hiểu khi nào node autoscaler có thể thêm node.
- Quan sát scale-down sau khi tải giảm và đánh giá độ ổn định của hệ thống.
- Thu thập bằng chứng, chẩn đoán lỗi và dọn tài nguyên sau thực hành.

## 2. Bối cảnh và kiến trúc lab

Lab sử dụng một Deployment PHP/Apache mẫu, một Service ClusterIP và một HPA. Ứng dụng mẫu được thiết kế để tiêu thụ CPU khi nhận request, giúp quan sát HPA mà không cần viết ứng dụng riêng.

~~~~mermaid
flowchart TD
    L[Load generator] --> S[ClusterIP Service]
    S --> P1[Application Pod 1]
    S --> P2[Application Pod 2]
    S --> P3[Application Pod N]
    M[Metrics Server] --> H[HorizontalPodAutoscaler]
    H --> D[Deployment scale target]
    D --> P1
    D --> P2
    D --> P3
    P1 --> N[Worker nodes]
    P2 --> N
    P3 --> N
    N --> C[Cluster Autoscaler / node autoscaling]
    C --> N2[Additional node when capacity is insufficient]
~~~~

HPA đọc metrics và cập nhật số replica trong scale subresource của Deployment. Deployment controller tạo hoặc xóa Pod để đạt số replica đó. Scheduler đặt Pod lên node phù hợp. Nếu có Pod Pending do thiếu CPU/memory requests và node autoscaler được cấu hình, nó có thể bổ sung node phù hợp.

## 3. Phân biệt hai lớp mở rộng

| Cơ chế | Đối tượng thay đổi | Tín hiệu chính | Kết quả |
|---|---|---|---|
| HPA | Số replica của Deployment/StatefulSet | CPU, memory hoặc custom/external metrics | Tăng hoặc giảm Pod |
| Cluster Autoscaler | Số node trong node group | Pod unschedulable do thiếu tài nguyên hoặc ràng buộc phù hợp | Thêm hoặc xóa node |
| Node autoscaling của cloud provider | Node pool hoặc compute capacity | Chính sách và tín hiệu riêng của provider | Bổ sung hoặc thu hồi máy |

HPA không tạo node. Node autoscaler không tự quyết định ứng dụng cần bao nhiêu replica. Hai cơ chế phối hợp nhưng có cấu hình, giới hạn và độ trễ riêng.

CPU node đang cao không tự động buộc Cluster Autoscaler thêm node. Nó thường cần thấy Pod không thể schedule do requests và constraints. Ngược lại, HPA có thể tăng replica nhưng tất cả Pod mới vẫn Pending nếu node pool hết capacity hoặc không có node nào thỏa affinity/taint/zone.

## 4. Điều kiện và chuẩn bị

Thực hành trong cluster sandbox hoặc namespace được cấp riêng. Không tạo tải thử nghiệm trên production.

Yêu cầu:

- Có quyền tạo Namespace, Deployment, Service và HPA.
- Có quyền đọc Pod, Node, Event và metrics.
- Cluster có ít nhất một worker node schedulable.
- Container registry có thể tải image registry.k8s.io/hpa-example.
- Resource Metrics API hoạt động, thường được cung cấp bởi Metrics Server hoặc tích hợp tương đương.
- Nếu muốn quan sát node scale-up, cluster phải có Cluster Autoscaler/Karpenter hoặc cơ chế node autoscaling đã được quản trị viên cấu hình; node pool còn giới hạn tăng.
- Có đủ quota và capacity để chạy workload thử nghiệm.

Kiểm tra context và phiên bản:

~~~~bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get namespaces
~~~~

Xác nhận context là cluster lab trước khi tạo tài nguyên. Nếu context không đúng hoặc không rõ quyền sở hữu cluster, dừng thực hành và xác minh với người quản trị.

## 5. Kiểm tra Resource Metrics API

HPA cần metrics để tính CPU utilization. Kiểm tra API và lệnh top:

~~~~bash
kubectl get apiservices v1beta1.metrics.k8s.io
kubectl top nodes
~~~~

Nếu APIService không Available hoặc kubectl top trả lỗi, HPA CPU có thể hiển thị unknown và không scale theo metric. Kiểm tra Metrics Server hoặc dịch vụ metrics tương đương, quyền truy cập kubelet, TLS, network và trạng thái Pod của thành phần metrics.

Không cài một manifest Metrics Server bất kỳ vào cluster dùng chung. Cách cài đặt và tham số phụ thuộc bản phân phối Kubernetes, network và chính sách bảo mật. Dùng cơ chế được đội quản trị cluster hỗ trợ.

## 6. Tạo namespace lab

Tạo namespace riêng để gom tài nguyên và dọn dẹp sau bài:

~~~~bash
kubectl create namespace scaling-lab
kubectl get namespace scaling-lab
~~~~

Nếu namespace đã tồn tại, xác nhận đó là môi trường lab của bạn trước khi tiếp tục. Không xóa namespace có tài nguyên của người khác.

## 7. Triển khai ứng dụng mẫu và Service

Tạo file scaling-lab.yaml từ manifest sau:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: php-apache
  namespace: scaling-lab
  labels:
    app: php-apache
spec:
  replicas: 1
  selector:
    matchLabels:
      app: php-apache
  template:
    metadata:
      labels:
        app: php-apache
    spec:
      containers:
        - name: php-apache
          image: registry.k8s.io/hpa-example
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 200m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: php-apache
  namespace: scaling-lab
spec:
  selector:
    app: php-apache
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~~

Áp dụng và kiểm tra:

~~~~bash
kubectl apply -f scaling-lab.yaml
kubectl rollout status deployment/php-apache -n scaling-lab
kubectl get deployment,service,pods -n scaling-lab -o wide
~~~~

Đợi Pod Ready trước khi tạo HPA. Nếu Pod không khởi động, kiểm tra image pull, events, resource quota và node condition.

## 8. Vì sao CPU request cần được khai báo?

HPA CPU utilization tính mức CPU usage trung bình so với CPU request của container. Nếu container không khai báo CPU request, HPA không thể tính phần trăm utilization theo cách này cho container đó.

Với CPU request 200m:

- 100m CPU usage tương đương khoảng 50% utilization.
- 200m CPU usage tương đương khoảng 100% utilization.
- 300m CPU usage tương đương khoảng 150% utilization.

CPU request là cơ sở scheduler dùng để đặt Pod và cũng là mẫu số cho CPU utilization của HPA. CPU limit giới hạn mức CPU tối đa container có thể sử dụng; throttling do limit có thể ảnh hưởng throughput và kết quả load test.

Không đặt request tùy ý chỉ để làm HPA scale nhanh. Request cần phản ánh nhu cầu thực tế và được hiệu chỉnh bằng số liệu.

## 9. Tạo HPA theo CPU utilization

Tạo HPA dùng autoscaling/v2:

~~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: php-apache
  namespace: scaling-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: php-apache
  minReplicas: 1
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 60
~~~~

Lưu phần này vào cùng file hoặc file hpa.yaml rồi áp dụng:

~~~~bash
kubectl apply -f hpa.yaml
kubectl get hpa -n scaling-lab
kubectl describe hpa php-apache -n scaling-lab
~~~~

Ý nghĩa:

- minReplicas: số Pod tối thiểu.
- maxReplicas: số Pod tối đa HPA được phép yêu cầu.
- averageUtilization: mục tiêu CPU usage trung bình bằng 50% CPU request.
- stabilizationWindowSeconds: giữ ổn định quyết định scale-down trong 60 giây để giảm dao động khi tải thay đổi ngắn hạn.

HPA không nhất thiết thay đổi replica ngay ở mọi lần metric vượt ngưỡng. Thuật toán có tolerance, stabilization, giới hạn tốc độ scale, metric availability và trạng thái rollout. Quan sát desiredReplicas, currentReplicas và events thay vì kỳ vọng phản ứng tức thời.

## 10. Ghi nhận baseline trước khi tạo tải

Trước khi tạo tải, lưu số liệu ban đầu:

~~~~bash
kubectl get hpa php-apache -n scaling-lab
kubectl top pods -n scaling-lab
kubectl top nodes
kubectl get deployment php-apache -n scaling-lab
kubectl get pods -n scaling-lab -o wide
~~~~

Ghi lại:

- CPU usage của Pod.
- CPU request và limit.
- HPA current metric và target.
- Desired/current/ready replicas.
- Node đang chứa Pod.
- CPU/memory usage và allocatable của node.

Metrics có thể mất một khoảng thời gian để xuất hiện sau khi Pod khởi động. Nếu giá trị unknown, kiểm tra Metrics API trước khi tạo tải.

## 11. Tạo tải thử nghiệm

Mở terminal riêng và chạy load generator. Lệnh dưới đây gửi request liên tục tới Service trong namespace lab:

~~~~bash
kubectl run load-generator \
  --namespace=scaling-lab \
  --image=busybox:1.36 \
  --restart=Never \
  --command -- /bin/sh -c \
  'while true; do wget -q -O- http://php-apache.scaling-lab.svc.cluster.local >/dev/null; done'
~~~~

Kiểm tra load generator:

~~~~bash
kubectl get pod load-generator -n scaling-lab -o wide
kubectl logs load-generator -n scaling-lab
~~~~

Ứng dụng mẫu tiêu thụ CPU khi xử lý request. Nếu một client không tạo đủ tải trên cluster của bạn, có thể tạo thêm một hoặc hai load generator với tên khác trong cùng namespace. Chỉ tăng tải từng bước và theo dõi tài nguyên; không tạo vòng lặp không giới hạn nhiều process trên một node.

## 12. Quan sát HPA scale-out

Trong terminal khác, theo dõi HPA:

~~~~bash
kubectl get hpa php-apache -n scaling-lab --watch
~~~~

Theo dõi Deployment và Pod:

~~~~bash
kubectl get deployment,pods -n scaling-lab --watch
~~~~

Theo dõi usage:

~~~~bash
kubectl top pods -n scaling-lab
kubectl top nodes
~~~~

Ghi lại các thời điểm:

1. CPU usage vượt mục tiêu.
2. HPA tính desired replicas lớn hơn current replicas.
3. Deployment controller tạo thêm Pod.
4. Scheduler gán Pod vào node.
5. Pod tải image, khởi động và chuyển Ready.
6. Service có thêm endpoint tương ứng.

Nếu desired replicas tăng nhưng ready replicas chưa tăng, kiểm tra Pod Pending, image pull, startup, readiness và capacity node.

## 13. Hiểu cách HPA tính số replica

Với metric CPU utilization, công thức khái quát:

\[
R_{desired} =
\left\lceil R_{current}
\times \frac{M_{current}}{M_{target}} \right\rceil
\]

Trong đó:

- R_current là số replica hiện tại.
- M_current là metric trung bình quan sát được.
- M_target là metric mục tiêu.

Ví dụ có 2 replica, CPU utilization trung bình 120% và mục tiêu 50%:

\[
R_{desired} = \lceil 2 \times 120/50 \rceil = 5
\]

Đây là phép tính định hướng. HPA còn áp dụng tolerance, giới hạn min/max, behavior policies, stabilization và xử lý metric thiếu hoặc Pod chưa Ready. Vì vậy số replica thực tế có thể khác kết quả phép tính đơn giản.

## 14. Quan sát Pod scheduling và capacity của node

Khi HPA tạo thêm Pod, scheduler chọn node dựa trên requests, allocatable, taints/tolerations, affinity, topology spread, volume topology và các ràng buộc khác.

Theo dõi:

~~~~bash
kubectl get pods -n scaling-lab -o wide
kubectl get nodes -o wide
kubectl describe nodes
kubectl get events -n scaling-lab --sort-by=.lastTimestamp
~~~~

Nếu Pod ở trạng thái Pending, đọc Events trong kubectl describe pod. Các thông báo thường gặp:

- Insufficient cpu: tổng CPU requests không thể đặt lên node phù hợp.
- Insufficient memory: không đủ memory allocatable.
- node(s) had untolerated taint: Pod không tolerate taint của node.
- node affinity/selector mismatch: không có node thỏa label/affinity.
- volume node affinity conflict: PV bị giới hạn topology không phù hợp.
- Too many pods: node đạt giới hạn số Pod.

Pod Pending không luôn có nghĩa thiếu CPU hoặc memory. Cần đọc nguyên nhân scheduler ghi trong event.

## 15. Quan sát node autoscaling

Nếu cluster có Cluster Autoscaler hoặc node autoscaling tương đương, kiểm tra node count và event khi có Pod unschedulable:

~~~~bash
kubectl get nodes --watch
kubectl get pods -n scaling-lab -o wide --watch
kubectl get events -A --sort-by=.lastTimestamp
~~~~

Node autoscaler có thể thêm node khi:

- Có Pod Pending vì thiếu tài nguyên hoặc constraint scheduling.
- Một node group có thể tạo ra node thỏa yêu cầu Pod.
- Node pool chưa đạt max size.
- Quota cloud, subnet IP và giới hạn provider còn đủ.
- Pod không bị loại khỏi quyết định scale-up bởi policy hoặc cấu hình autoscaler.

Sau khi node mới đăng ký, đợi Node Ready, CNI/CSI và DaemonSet hệ thống sẵn sàng; scheduler mới có thể đặt Pod lên node đó.

Nếu tất cả Pod đều được đặt lên node hiện có, node autoscaler có thể không scale vì cluster vẫn còn capacity. Điều này không phải lỗi. Node autoscaler không tăng node chỉ vì CPU usage cao nếu chưa có Pod unschedulable theo tiêu chí của nó.

Cluster local như kind hoặc minikube thường không có node autoscaler tự động trong cấu hình mặc định. Với môi trường đó, hoàn thành phần HPA và ghi rõ node scale-up không được cung cấp trong lab.

## 16. Tính capacity bằng requests và allocatable

Scheduler đặt Pod theo resource requests, không chỉ theo CPU usage tức thời. Ví dụ:

| Thành phần | CPU requests |
|---|---:|
| Node allocatable | 4 CPU |
| System/DaemonSet đã đặt | 600m |
| Workload hiện có | 2,400m |
| Capacity requests còn lại | 1,000m |

Nếu mỗi Pod mới request 200m CPU, node còn khoảng capacity requests cho tối đa năm Pod như vậy về mặt CPU. Kết quả thực tế còn phụ thuộc memory, Pod count, taint, affinity, topology và các resource khác.

Đừng dùng tổng CPU usage từ kubectl top để thay thế phép tính requests khi dự đoán scheduler. Cũng cần nhớ node allocatable đã trừ phần tài nguyên dành cho hệ thống theo cấu hình node.

## 17. Thử tình huống HPA tăng Pod nhưng node không tăng

Đây là tình huống quan trọng để hiểu ranh giới hai lớp autoscaling.

Quan sát khi:

- HPA desiredReplicas lớn hơn currentReplicas.
- Một hoặc nhiều Pod Pending.
- Node count không thay đổi.

Điều tra theo thứ tự:

1. Đọc event của Pod Pending để xác định lý do scheduler.
2. Kiểm tra node group có được gắn với node autoscaler không.
3. Kiểm tra node pool max size và min size.
4. Kiểm tra cloud quota, subnet/IP và quyền IAM của autoscaler.
5. Kiểm tra Pod requests có phù hợp loại instance mà node pool tạo được không.
6. Kiểm tra taints, nodeSelector, affinity, topology spread và volume constraints.
7. Kiểm tra log/event của autoscaler qua dashboard hoặc công cụ vận hành của cluster.

Không giảm requests hoặc xóa ràng buộc scheduling chỉ để Pod được đặt nếu các giá trị đó phản ánh yêu cầu thực. Sửa cấu hình sau khi hiểu nguyên nhân và kiểm chứng tác động.

## 18. Quan sát scale-down sau khi dừng tải

Quay lại terminal load generator và xóa Pod:

~~~~bash
kubectl delete pod load-generator -n scaling-lab
~~~~

Theo dõi:

~~~~bash
kubectl get hpa php-apache -n scaling-lab --watch
kubectl get deployment,pods -n scaling-lab --watch
kubectl top pods -n scaling-lab
~~~~

HPA sẽ quan sát CPU giảm và có thể hạ desired replicas sau stabilization window. Việc giảm replica không nhất thiết diễn ra ngay khi load generator dừng.

Nếu node autoscaler được cấu hình, nó có thể scale-down node thừa sau khi Pod đã được di chuyển an toàn và các điều kiện scale-down đáp ứng. PDB, local storage, Pod không thể di chuyển, node utilization, scale-down delay và min size có thể ngăn hoặc trì hoãn việc xóa node.

## 19. Đọc các trạng thái HPA

Các trường thường cần quan sát:

| Trường | Ý nghĩa |
|---|---|
| TARGETS | Metric hiện tại so với mục tiêu, ví dụ 120%/50% |
| MINPODS/MAXPODS | Giới hạn replica |
| REPLICAS | Số replica hiện tại |
| DESIRED | Số replica HPA muốn đạt |
| AbleToScale | HPA có thể thực hiện scale theo trạng thái hiện tại không |
| ScalingActive | Metric có hợp lệ và HPA đang tính toán scale không |
| ScalingLimited | Desired replica bị giới hạn bởi min/max hoặc policy |

Dùng kubectl describe hpa để xem Conditions, Events và metric. Nếu HPA báo unknown, đừng đoán ngưỡng hoặc chỉnh maxReplicas trước khi sửa metrics.

## 20. Thử nghiệm thay đổi target và giới hạn

Trong môi trường lab, thử điều chỉnh:

- averageUtilization từ 50 xuống 30 để HPA nhạy hơn với CPU.
- maxReplicas từ 10 xuống 4 để quan sát giới hạn scale-out.
- stabilizationWindowSeconds của scaleDown để so sánh thời gian scale-in.

Thay đổi manifest rồi apply lại. Ghi lại desired/current/ready replicas và thời gian phản ứng.

Không chỉnh CPU request cùng lúc với target nếu mục tiêu là so sánh một biến. CPU request vừa ảnh hưởng scheduler capacity vừa là mẫu số của utilization; thay cả hai làm kết quả khó phân tích.

## 21. Troubleshooting thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| HPA TARGETS là unknown | Metrics API chưa sẵn sàng hoặc thiếu CPU request | kubectl top, APIService, describe HPA |
| HPA không scale dù có tải | CPU không vượt target, app không tiêu thụ CPU, metric lỗi hoặc HPA bị giới hạn | top pods, HPA conditions/events |
| Desired tăng nhưng Pod Pending | Thiếu requests capacity hoặc constraint không phù hợp | describe Pod, node allocatable, events |
| Pod ImagePullBackOff | Registry/network/credential hoặc image reference | describe Pod, image pull events |
| Pod Running nhưng không Ready | Readiness probe hoặc ứng dụng chưa sẵn sàng | describe Pod, logs |
| Node mới không xuất hiện | Không có node autoscaler, node pool max, quota hoặc cấu hình sai | node pool/provider dashboard, autoscaler logs |
| Node mới Ready nhưng Pod vẫn Pending | Taint, affinity, topology, Pod limit hoặc resource không phù hợp | describe Pod và Node |
| Scale-down chậm | Stabilization, HPA behavior hoặc node scale-down delay | describe HPA, autoscaler status |
| Node không scale-down | PDB, local storage, Pod không di chuyển được hoặc min node size | autoscaler events và Pod placement |
| CPU usage cao nhưng throughput thấp | CPU limit throttling hoặc dependency bottleneck | container metrics, throttling, app metrics |

Lệnh điều tra nhanh:

~~~~bash
kubectl describe hpa php-apache -n scaling-lab
kubectl describe deployment php-apache -n scaling-lab
kubectl get pods -n scaling-lab -o wide
kubectl describe pod <pending-pod> -n scaling-lab
kubectl describe node <node-name>
kubectl get events -A --sort-by=.lastTimestamp
kubectl top pods -n scaling-lab
kubectl top nodes
~~~~

## 22. Ghi lại kết quả thực hành

Điền các giá trị quan sát được vào bảng:

| Thời điểm | CPU usage/target | HPA current/desired | Ready replicas | Pod Pending | Node count |
|---|---|---:|---:|---:|---:|
| Baseline | | | | | |
| Sau khi bắt đầu tải | | | | | |
| Tải cao ổn định | | | | | |
| Sau khi dừng tải | | | | | |
| Sau scale-down | | | | | |

Trả lời:

1. HPA bắt đầu scale-out khi metric đạt mức nào?
2. Desired replicas có tăng ngay bằng số Pod Ready không? Vì sao?
3. Pod mới được schedule lên node nào?
4. Có Pod Pending không? Event cho biết nguyên nhân gì?
5. Node count có thay đổi không? Cluster có node autoscaler hay không?
6. Khi dừng tải, mất bao lâu để HPA giảm replica?
7. CPU request ảnh hưởng phép tính HPA và scheduling như thế nào?
8. Nếu tăng maxReplicas, điều gì có thể xảy ra với node capacity và dependency?
9. Metrics Server khác gì Prometheus/custom metrics adapter?
10. Cần theo dõi thêm metric nào để quyết định scale theo queue depth hoặc request rate?

## 23. Tiêu chí nghiệm thu

Hoàn thành bài khi có đủ bằng chứng:

- Namespace scaling-lab được tạo.
- Deployment và Service hoạt động, Pod Ready.
- Resource Metrics API trả metrics cho Pod và Node.
- HPA hiển thị CPU metric hiện tại và target.
- Load generator tạo được request tới Service.
- HPA tăng desired replicas khi CPU vượt mục tiêu và Deployment tạo thêm Pod.
- Người học quan sát được quá trình Pod được schedule và chuyển Ready.
- Người học giải thích được node autoscaler chỉ thêm node khi có Pod unschedulable và điều kiện node pool đáp ứng.
- Sau khi dừng tải, HPA có thể scale-down theo stabilization/behavior.
- Có bảng kết quả, câu trả lời và nguyên nhân của mọi trạng thái Pending/Unknown nếu xuất hiện.
- Tài nguyên lab được dọn sau khi hoàn thành.

Nếu môi trường không có node autoscaler, ghi rõ điều kiện đó. Bài HPA vẫn có thể nghiệm thu độc lập; không kết luận node autoscaling đã hoạt động khi node count không thay đổi.

## 24. Dọn dẹp tài nguyên

Sau khi lưu kết quả, xóa namespace lab:

~~~~bash
kubectl delete namespace scaling-lab
~~~~

Đợi namespace kết thúc và xác nhận tài nguyên đã được xóa:

~~~~bash
kubectl get namespace scaling-lab
kubectl get pods -A
~~~~

Nếu namespace Terminating lâu, kiểm tra finalizer và tài nguyên còn tồn tại trước khi xử lý. Không xóa finalizer một cách máy móc.

## 25. Những điểm cần nắm vững

- HPA điều chỉnh số Pod dựa trên metric; node autoscaler điều chỉnh số node.
- HPA CPU utilization phụ thuộc CPU requests; thiếu request có thể khiến metric không tính được.
- Metrics Server cung cấp Resource Metrics API cho CPU/memory; custom metrics cần adapter và nguồn metrics phù hợp.
- Scheduler đặt Pod dựa trên requests và constraints, không chỉ dựa trên CPU usage tức thời.
- HPA có thể tăng desired replicas trong khi Pod vẫn Pending vì cluster thiếu capacity.
- Node autoscaler cần Pod unschedulable, node group phù hợp, quota và giới hạn scale cho phép.
- Pod Ready, Deployment replicas và node count là các tín hiệu khác nhau cần quan sát cùng nhau.
- Scale-down có stabilization và điều kiện an toàn; node không nhất thiết bị xóa ngay khi tải giảm.
- CPU request, limit, throttling, replica count và dependency capacity cùng ảnh hưởng kết quả load test.
- Thực hành tốt cần baseline, tải có kiểm soát, số liệu, tiêu chí nghiệm thu và cleanup.

Khi theo dõi đồng thời HPA, Pod scheduling và node capacity, người vận hành có thể xác định ứng dụng đang thiếu replica, cluster đang thiếu tài nguyên hay dependency đã chạm giới hạn. Đây là cơ sở để chọn đúng hành động mở rộng và tránh tăng tài nguyên không cần thiết.
