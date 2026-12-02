# Phân biệt mức yêu cầu để lập lịch với giới hạn khi thực thi

Khi khai báo tài nguyên cho một container, Kubernetes thường dùng hai nhóm giá trị: **requests** và **limits**. Hai nhóm này có liên quan nhưng giải quyết hai bài toán khác nhau. Requests mô tả lượng tài nguyên mà workload yêu cầu để scheduler đánh giá node có đủ khả năng nhận Pod hay không. Limits đặt ngưỡng sử dụng tài nguyên mà môi trường thực thi áp dụng khi container chạy.

Nếu đặt requests quá cao, Pod có thể Pending dù node vẫn còn tài nguyên đang nhàn rỗi. Nếu đặt requests quá thấp, scheduler có thể xếp quá nhiều Pod lên cùng node và làm tăng nguy cơ tranh chấp tài nguyên. Nếu đặt limits quá thấp, container có thể bị CPU throttling hoặc bị OOM kill dù ứng dụng cần thêm tài nguyên trong thời gian tải tăng.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu cách cluster lập lịch, duy trì trạng thái workload và tự phục hồi khi có sự cố. Phân biệt requests với limits giúp giải thích quyết định scheduling, hành vi CPU và memory ở runtime, chất lượng dịch vụ, autoscaling và các trạng thái như Pending, throttling hoặc OOMKilled.

## 1. Requests và limits trả lời hai câu hỏi khác nhau

**Resource request** là lượng tài nguyên mà container yêu cầu. Scheduler dùng requests để tính xem node có đủ tài nguyên khả dụng cho Pod hay không. Requests cũng được các cơ chế khác, chẳng hạn Horizontal Pod Autoscaler khi tính mức sử dụng theo phần trăm, dùng làm cơ sở tham chiếu.

**Resource limit** là ngưỡng tài nguyên tối đa mà container được phép sử dụng theo cơ chế thực thi của loại tài nguyên đó. Kubelet và container runtime cấu hình các giới hạn tương ứng ở node. Cách giới hạn CPU và memory khác nhau vì hai loại tài nguyên có đặc tính khác nhau.

| Khía cạnh | Requests | Limits |
|---|---|---|
| Câu hỏi | Workload cần bao nhiêu tài nguyên để được lập lịch? | Workload được phép sử dụng tối đa bao nhiêu khi chạy? |
| Thành phần sử dụng chính | Scheduler và bộ điều khiển/autoscaler có dùng request | Kubelet, runtime và cơ chế giới hạn của kernel |
| Ý nghĩa với CPU | Là cơ sở tính tài nguyên đã được cấp phát và trọng số chia CPU khi tranh chấp | Đặt trần CPU; container có thể bị throttling khi vượt mức |
| Ý nghĩa với memory | Là cơ sở tính khả năng xếp Pod và một yếu tố trong xử lý áp lực node | Đặt ngưỡng memory; vượt ngưỡng có thể dẫn đến OOM kill |
| Có phải mức sử dụng thực tế? | Không | Không |
| Có phải cam kết phần cứng riêng biệt? | Không phải phân vùng vật lý dành riêng; là yêu cầu được scheduler tính vào ngân sách node | Không bảo đảm container luôn được cung cấp đủ tài nguyên đến ngưỡng đó |

Requests và limits không thay thế nhau. Một container có thể có request 500m CPU và limit 1 CPU: scheduler tính 500m khi lập lịch, còn runtime cho phép container sử dụng tối đa 1 CPU theo cơ chế giới hạn CPU.

## 2. Scheduler sử dụng requests như thế nào?

Khi chọn node, scheduler so sánh requests của Pod với tài nguyên allocatable còn lại của node. Một cách hình dung đơn giản:

~~~text
Tài nguyên còn có thể cấp phát
  = allocatable của node
  - tổng requests đã được tính cho các Pod đang được gán trên node

Pod chỉ phù hợp về tài nguyên khi:
  requests hiệu lực của Pod <= tài nguyên còn có thể cấp phát
~~~

Đây là phép tính lập lịch dựa trên requests, không phải phép đo CPU hoặc memory đang tiêu thụ tại thời điểm đó. Node có thể đang dùng CPU thấp nhưng vẫn không nhận thêm Pod vì tổng requests đã chiếm hết ngân sách allocatable. Ngược lại, node có thể đang có CPU thực tế cao hơn tổng requests vì container được phép dùng thêm CPU khi còn tài nguyên.

Ví dụ, một node có 4 CPU allocatable. Các Pod đã được scheduler tính tổng requests là 3 CPU. Pod mới yêu cầu 1.5 CPU. Pod không phù hợp với node đó theo phép tính requests, dù biểu đồ CPU hiện tại chỉ báo node đang sử dụng 2 CPU.

### Allocatable khác capacity

Node báo cáo capacity và allocatable:

- **Capacity** là tổng tài nguyên mà node có.
- **Allocatable** là lượng tài nguyên còn được cung cấp cho Pod sau khi dành phần cho hệ thống và các thành phần quản lý node theo cấu hình.

Scheduler dùng allocatable làm cơ sở lập lịch. Vì vậy, không nên lấy tổng CPU/RAM ghi trên cấu hình máy rồi giả định toàn bộ đều có thể cấp cho workload.

### Requests hiệu lực của Pod

Scheduler không chỉ cộng một trường request đơn lẻ. Tài nguyên Pod được tính từ các container trong Pod, bao gồm quy tắc cho init container và các thành phần liên quan. Với các init container thông thường, yêu cầu tài nguyên hiệu lực chịu ảnh hưởng bởi tổng requests của các container ứng dụng và requests lớn nhất của init container, sau đó còn có thể cộng Pod overhead nếu RuntimeClass khai báo overhead. Native sidecar và các tính năng mới có thể làm phép tính chi tiết phức tạp hơn.

Khi điều tra một Pod không schedule được, hãy xem requests ở cấp từng container, init container và overhead của Pod nếu có. Không nên chỉ cộng các container ứng dụng bằng mắt rồi kết luận scheduler tính sai.

## 3. CPU request và CPU limit

CPU là tài nguyên có thể chia sẻ theo thời gian. Nếu một container cần nhiều CPU hơn request, nó vẫn có thể sử dụng phần CPU nhàn rỗi của node nếu không bị limit chặn và có tài nguyên khả dụng. Khi nhiều container cạnh tranh CPU, request góp phần xác định trọng số chia CPU.

### Đơn vị CPU

- 1 CPU tương đương một core hoặc một vCPU theo cách Kubernetes biểu diễn tài nguyên.
- 1000m tương đương 1 CPU.
- 500m tương đương nửa CPU.
- 100m tương đương một phần mười CPU.

Ví dụ khai báo:

~~~yaml
resources:
  requests:
    cpu: 500m
  limits:
    cpu: "1"
~~~

Container yêu cầu 0.5 CPU để scheduler tính khi đặt Pod và được phép dùng tối đa 1 CPU. Nếu workload có lúc cần 800m và node còn CPU, container có thể sử dụng thêm phần đó.

### CPU request không phải trần CPU

Nếu chỉ đặt CPU request mà không đặt CPU limit, container không bị giới hạn ở mức request. Nó có thể dùng nhiều hơn request khi node còn CPU. Khi có nhiều container cạnh tranh, request ảnh hưởng đến trọng số tương đối mà kernel sử dụng để chia CPU.

Do đó, request thấp không có nghĩa container chỉ được chạy ở mức đó. Nó có nghĩa scheduler chỉ tính mức yêu cầu thấp hơn và container có trọng số tương đối thấp hơn khi tranh chấp CPU.

### CPU limit được thực thi bằng throttling

CPU limit thường được triển khai qua cơ chế quota/period của cgroup. Khi container tiêu thụ hết quota trong một chu kỳ, tiến trình có thể bị throttling cho đến chu kỳ tiếp theo. CPU không bị “cắt” vĩnh viễn; tiến trình bị hạn chế thời gian chạy trong các chu kỳ đó.

CPU throttling có thể làm tăng latency, giảm throughput và khiến thời gian xử lý dao động, đặc biệt với workload nhạy độ trễ hoặc có tải tăng đột biến. Một container có CPU limit thấp có thể bị throttling dù node vẫn còn CPU nhàn rỗi, vì limit áp dụng cho container.

Không nên chọn CPU limit chỉ bằng cách lấy request nhân một hệ số cố định. Hãy đo tải thực tế, p95/p99 latency, mức throttling và mục tiêu chia sẻ tài nguyên. Với một số dịch vụ cần độ trễ ổn định, đội vận hành có thể cân nhắc chỉ đặt request và dựa vào chính sách/quota của namespace để kiểm soát tổng tài nguyên; quyết định này cần được đánh giá cùng nguy cơ một container chiếm CPU quá mức.

## 4. Memory request và memory limit

Memory khác CPU ở chỗ đây là tài nguyên không thể chia sẻ theo lát thời gian theo cách tương tự CPU. Khi tiến trình giữ các trang memory, hệ thống không thể đơn giản tạm dừng nó để nhường dung lượng rồi tiếp tục như với CPU.

### Memory request là cơ sở lập lịch

Scheduler dùng memory requests để đánh giá node còn đủ ngân sách cho Pod hay không. Memory request không phải lượng RAM được tách riêng và khóa sẵn cho container. Container có thể sử dụng thấp hơn hoặc cao hơn request nếu limit và điều kiện node cho phép.

Khi node chịu áp lực memory, kubelet có thể phải evict Pod. Requests, mức sử dụng so với requests, QoS class và Pod Priority là những yếu tố có liên quan đến thứ tự xử lý. Vì vậy, request quá thấp có thể khiến workload dễ bị ảnh hưởng hơn khi node thiếu memory.

### Memory limit được thực thi bằng cơ chế OOM

Memory limit đặt ngưỡng memory mà container được phép sử dụng. Kernel theo dõi mức sử dụng theo cgroup; khi vượt ngưỡng, tiến trình trong container có thể bị kernel OOM killer chấm dứt. Kubernetes thường ghi nhận trạng thái container là OOMKilled. Nếu restartPolicy cho phép, kubelet có thể khởi động lại container theo chính sách.

Memory không được throttling theo cách CPU. Khi chạm giới hạn, ứng dụng có nguy cơ bị kill thay vì chỉ chạy chậm lại. Nếu ứng dụng có bộ nhớ tăng theo tải, cache hoặc xử lý dữ liệu lớn, limit quá thấp có thể gây OOMKilled và CrashLoopBackOff.

### Request thấp hơn limit

Một cấu hình phổ biến là memory request thấp hơn memory limit:

~~~yaml
resources:
  requests:
    memory: 512Mi
  limits:
    memory: 1Gi
~~~

Scheduler tính 512Mi khi xếp Pod. Container có thể sử dụng cao hơn 512Mi nếu cần, tối đa theo limit 1Gi. Nếu node bị áp lực memory trước khi container chạm limit, Pod vẫn có thể bị evict theo quyết định của kubelet.

Vì vậy, “container chưa chạm memory limit” không đồng nghĩa “Pod chắc chắn không bị evict”. Limit là ngưỡng của container; eviction do node pressure là cơ chế bảo vệ node ở phạm vi rộng hơn.

## 5. Ephemeral storage và tài nguyên mở rộng

Ngoài CPU và memory, Kubernetes còn cho phép khai báo requests/limits cho ephemeral-storage. Tài nguyên này liên quan đến dung lượng lưu trữ tạm trên node, chẳng hạn writable layer của container, log container và dữ liệu trong một số volume tạm như emptyDir dùng filesystem của node.

Ví dụ:

~~~yaml
resources:
  requests:
    ephemeral-storage: 1Gi
  limits:
    ephemeral-storage: 2Gi
~~~

Kubelet có thể theo dõi mức sử dụng ephemeral storage và evict Pod khi vượt ngưỡng hoặc khi node chịu áp lực dung lượng. Đây là cơ chế khác với CPU throttling và memory OOM. Với emptyDir dùng medium: Memory, dữ liệu được lưu trong memory và được tính vào memory usage, không phải dung lượng ephemeral storage trên đĩa.

Các tài nguyên mở rộng như GPU được node hoặc device plugin quảng bá. Scheduler chỉ đặt Pod lên node có tài nguyên tương ứng còn khả dụng. Với extended resources, thông thường không thể overcommit như CPU; request và limit nếu cùng khai báo phải bằng nhau. Một số tài nguyên thiết bị được khai báo qua limits và request được suy ra theo quy tắc API.

## 6. QoS class: Kubernetes phân loại Pod theo requests và limits

Kubernetes gán một Quality of Service (QoS) class cho Pod dựa trên requests và limits của CPU/memory trong các container:

| QoS class | Điều kiện khái quát | Đặc điểm |
|---|---|---|
| Guaranteed | Tất cả container có CPU và memory request bằng limit, và các trường cần thiết đều được đặt | Mức bảo đảm tài nguyên chặt hơn; có ưu tiên cao hơn BestEffort trong một số tình huống OOM/eviction |
| Burstable | Pod có ít nhất một request hoặc limit nhưng không đáp ứng điều kiện Guaranteed | Có thể dùng thêm tài nguyên trong giới hạn cho phép; mức bảo vệ phụ thuộc cấu hình và áp lực node |
| BestEffort | Không container nào khai báo CPU hoặc memory request/limit | Không có ngân sách request; thường dễ bị ảnh hưởng nhất khi node chịu áp lực |

QoS class không phải điểm đánh giá chất lượng ứng dụng. Nó là phân loại mà Kubernetes dùng trong quản lý tài nguyên và một số quyết định khi node chịu áp lực.

Guaranteed không có nghĩa Pod luôn được bảo đảm chạy không lỗi hoặc không bị OOM. Nếu container chạm memory limit, nó vẫn có thể bị OOMKilled. QoS cũng không thay thế Pod Priority, chính sách eviction, requests, limits hay thiết kế ứng dụng.

## 7. Ví dụ khai báo tài nguyên cho một workload

Giả sử một API có ba replica. Mỗi replica thường cần khoảng 400m CPU và 600Mi memory, nhưng trong giờ cao điểm có thể cần tới 1 CPU và 1Gi memory. Nhóm vận hành chọn request để scheduler xếp Pod theo nhu cầu cơ bản, còn limit đặt ngưỡng tối đa theo thử nghiệm tải.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example/orders-api:3.2
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 400m
              memory: 600Mi
            limits:
              cpu: "1"
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
~~~

Với ba replica, scheduler tính tổng requests xấp xỉ 1.2 CPU và 1800Mi memory cho ba container ứng dụng, ngoài các yếu tố như init container, Pod overhead và tài nguyên khác. Limits tổng theo khai báo là tối đa 3 CPU và 3Gi memory nếu cả ba container cùng chạm ngưỡng; đây không phải lượng tài nguyên được đặt trước cho Deployment.

Nếu mỗi Pod thường dùng 700m CPU nhưng request chỉ là 400m, scheduler có thể xếp nhiều Pod hơn mức phù hợp với tải thực tế. Nếu các Pod cùng tăng tải, chúng có thể cạnh tranh CPU hoặc làm node chịu áp lực memory. Ngược lại, nếu request quá cao so với nhu cầu, scheduler có thể để lãng phí allocatable và không đặt được Pod khác.

Các giá trị trong ví dụ chỉ minh họa cách khai báo. Trong hệ thống thật, cần đo tải, kiểm tra phân bố theo thời gian, xem p95/p99 latency và đánh giá hành vi khi tăng tải hoặc node bị mất.

## 8. Requests, limits và autoscaling

### Horizontal Pod Autoscaler dùng requests làm mẫu số

Horizontal Pod Autoscaler (HPA) có thể điều chỉnh số replica dựa trên CPU hoặc memory utilization. Với loại metric utilization theo phần trăm, mức sử dụng được so sánh với requests tương ứng.

Ví dụ, container có CPU request 500m và đang dùng 250m thì mức sử dụng là 50% request. Nếu request bị bỏ trống, HPA không thể tính utilization theo request cho container đó một cách bình thường; metric utilization có thể không có giá trị để đưa ra quyết định.

Limits không phải mẫu số cho CPU utilization trong HPA. Vì vậy, thay đổi request có thể làm thay đổi tỷ lệ utilization được HPA nhìn thấy dù mức CPU thực tế không đổi.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

HPA cần Metrics Server hoặc nguồn metrics phù hợp cho resource metrics. Nếu metrics không có, requests chưa khai báo hoặc workload chưa có dữ liệu đủ tin cậy, HPA có thể không scale như mong đợi. Khi điều tra, hãy xem trạng thái và Events của HPA thay vì chỉ nhìn số replica.

### Cluster autoscaling dựa vào Pod chưa schedule được

Cluster Autoscaler có thể mở rộng node group khi Pod Pending do thiếu tài nguyên và có thể schedule nếu thêm node phù hợp. Nó dựa vào requests cùng các ràng buộc scheduling của Pod. Nếu requests quá cao hoặc hard constraint không tương thích với node group, việc mở rộng có thể không giải quyết được tình trạng Pending.

### Vertical Pod Autoscaler

Vertical Pod Autoscaler (VPA), khi được triển khai, có thể đề xuất hoặc điều chỉnh requests/limits dựa trên quan sát sử dụng. Cách áp dụng có thể tác động đến Pod lifecycle vì một số chế độ cần tạo lại Pod để cập nhật tài nguyên. VPA cần được phối hợp với HPA, đặc biệt khi cả hai cùng điều chỉnh dựa trên CPU/memory.

## 9. LimitRange và ResourceQuota ở namespace

Quản trị viên có thể dùng LimitRange để đặt mặc định hoặc giới hạn min/max cho tài nguyên của container và Pod trong namespace. Ví dụ, LimitRange có thể điền request/limit mặc định khi manifest không khai báo.

ResourceQuota giới hạn tổng lượng tài nguyên hoặc số lượng đối tượng được sử dụng trong namespace. Khi tổng requests hoặc limits đã đạt quota, việc tạo Pod mới có thể bị từ chối ngay ở admission.

Hai cơ chế có vai trò khác nhau:

| Cơ chế | Mục tiêu | Ví dụ |
|---|---|---|
| LimitRange | Quy định mặc định và biên tài nguyên cho từng container/Pod | Container phải có memory request tối thiểu; nếu bỏ trống thì dùng default |
| ResourceQuota | Giới hạn tổng mức tiêu thụ hoặc yêu cầu trong namespace | Tổng CPU requests không vượt quá 20 cores |

Khi Pod không được tạo do quota, sự kiện hoặc thông báo từ API thường cho biết quota nào bị vượt. Khi Pod đã tạo nhưng Pending do scheduler, cần xem resource requests so với allocatable của các node. Không nên nhầm hai trường hợp này.

## 10. Chọn requests và limits có cơ sở

Không nên đặt requests và limits theo cảm tính hoặc sao chép một mẫu chung cho mọi ứng dụng. Một quy trình thực tế có thể gồm:

1. **Đo tải đại diện.** Thu thập CPU, memory, ephemeral storage, số request, throughput và latency ở tải bình thường lẫn giờ cao điểm.
2. **Xác định request.** Chọn request phản ánh mức tài nguyên cần thiết để lập lịch ổn định. Với CPU, xem mức dùng thường xuyên và mục tiêu hiệu năng; với memory, xem working set và đỉnh hợp lý theo hành vi ứng dụng.
3. **Xác định limit.** Đánh giá hậu quả khi CPU bị throttling hoặc memory chạm ngưỡng. Đặt memory limit đủ khoảng trống cho tải cao điểm nhưng vẫn bảo vệ node.
4. **Kiểm tra tổng tải của replica.** Tính tổng requests theo số replica, init container, Pod overhead và workload khác trên node.
5. **Kiểm tra autoscaling.** Đảm bảo HPA có requests phù hợp và mục tiêu utilization phản ánh năng lực phục vụ.
6. **Thử nghiệm khi có tranh chấp.** Kiểm tra CPU throttling, OOM, eviction, latency và khả năng phục hồi khi mất node.
7. **Điều chỉnh theo dữ liệu.** Theo dõi xu hướng sau triển khai và cập nhật tài nguyên khi profile tải thay đổi.

Một số lưu ý:

- CPU request thấp có thể giúp tăng mật độ Pod nhưng cũng làm giảm trọng số CPU khi tranh chấp.
- CPU limit thấp có thể gây throttling và tăng latency.
- Memory request thấp hơn nhu cầu thực tế làm scheduler đánh giá thấp mức chiếm dụng và có thể tăng rủi ro khi node pressure.
- Memory limit thấp hơn đỉnh sử dụng hợp lệ có thể gây OOMKilled.
- Bỏ limit không có nghĩa tài nguyên vô hạn; container vẫn chịu giới hạn của node, quota, eviction và các chính sách khác.
- Đặt request bằng limit cho mọi workload tạo QoS Guaranteed nhưng có thể làm giảm khả năng tận dụng tài nguyên và tính linh hoạt.

## 11. Chẩn đoán vấn đề liên quan đến requests và limits

### Pod Pending vì thiếu tài nguyên

~~~bash
kubectl describe pod <pod-name>
kubectl get nodes
kubectl describe node <node-name>
~~~

Đọc Events để tìm thông báo FailedScheduling. So sánh requests của Pod với Allocatable và requests đã cấp phát trên node. Kiểm tra cả CPU, memory, extended resources, số Pod tối đa, volume topology và các ràng buộc placement.

### CPU throttling

Kiểm tra CPU usage, CPU throttling metrics từ cgroup hoặc hệ thống monitoring, cùng latency và throughput của ứng dụng. Nếu container thường xuyên chạm quota, hãy xem limit có quá thấp hay không, request có phản ánh mức cần thiết khi tranh chấp không và workload có thể tối ưu xử lý hay không.

~~~bash
kubectl top pod <pod-name> --containers
kubectl describe pod <pod-name>
~~~

kubectl top cho biết mức sử dụng được Metrics Server cung cấp, không trực tiếp cho biết mức throttling. Để xác nhận throttling cần metrics cgroup hoặc công cụ quan sát node phù hợp.

### OOMKilled hoặc memory pressure

~~~bash
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o yaml
kubectl top pod <pod-name> --containers
kubectl describe node <node-name>
~~~

Kiểm tra trạng thái terminated, reason OOMKilled, exit code, restart count, memory usage, memory request/limit và Events của node. Phân biệt container chạm memory limit với kubelet evict Pod do node pressure; hai nguyên nhân có thể có cách xử lý khác nhau.

### Pod bị evict vì ephemeral storage

Kiểm tra Events của Pod và node, mức dùng writable layer, container logs, emptyDir và ephemeral-storage request/limit. Nếu ứng dụng ghi file tạm hoặc log quá nhiều, cần kiểm soát dung lượng và vòng đời dữ liệu.

### HPA không scale như mong đợi

~~~bash
kubectl describe hpa orders-api
kubectl get hpa orders-api
kubectl top pods -l app=orders-api
~~~

Kiểm tra metric có sẵn không, CPU/memory request có khai báo cho các container liên quan không, utilization đang được tính theo request nào, target có hợp lý không và Deployment có bị giới hạn bởi maxReplicas hoặc quota không.

## 12. Những nhầm lẫn thường gặp

**“Request là mức tối đa container được dùng.”** Request là cơ sở cho scheduling và trọng số chia sẻ. Container có thể dùng nhiều hơn request nếu không bị limit chặn và node còn tài nguyên.

**“Limit là lượng tài nguyên được bảo đảm.”** Limit là ngưỡng tối đa, không phải cam kết container sẽ luôn nhận được lượng tài nguyên đó.

**“CPU limit và memory limit hoạt động giống nhau.”** CPU limit có thể gây throttling; memory limit có thể dẫn đến OOM kill khi vượt ngưỡng.

**“Node đang dùng CPU thấp thì Pod chắc chắn schedule được.”** Scheduler tính requests so với allocatable và các Pod đã được cấp phát, không chỉ nhìn mức CPU thực tế tức thời.

**“Container vượt memory request sẽ bị kill ngay.”** Vượt request không tự động đồng nghĩa OOMKilled. Container có thể tiếp tục dùng memory đến limit, nhưng có thể dễ bị ảnh hưởng hơn khi node chịu áp lực memory.

**“HPA dùng limit để tính phần trăm CPU.”** HPA resource utilization theo phần trăm sử dụng requests làm cơ sở. Thiếu request có thể khiến utilization không tính được.

**“Không đặt limit nghĩa là workload không có giới hạn.”** Workload vẫn chịu năng lực node, quota, eviction, QoS và các chính sách khác.

## 13. Tự kiểm tra

1. Một Pod yêu cầu 2 CPU nhưng node chỉ còn 1.5 CPU allocatable theo phép tính requests. Vì sao Pod có thể Pending dù CPU usage thực tế của node đang thấp?
2. Container có CPU request 500m và limit 1 CPU. Khi node nhàn rỗi, container có thể dùng 800m không? Khi chạm quota CPU limit, điều gì xảy ra?
3. Container có memory request 512Mi và limit 1Gi. Nó dùng 800Mi nhưng node chịu áp lực memory. Vì sao Pod vẫn có thể bị evict?
4. Vì sao memory limit có thể gây OOMKilled trong khi CPU limit thường gây throttling?
5. HPA đặt target CPU utilization 60%. Container thiếu CPU request thì điều gì có thể xảy ra với phép tính utilization?
6. Phân biệt LimitRange và ResourceQuota khi một Pod không thể được tạo trong namespace.
7. Một Pod bị Pending với thông báo thiếu CPU, trong khi node có CPU usage thấp. Bạn sẽ kiểm tra những trường nào để xác định requests đã được tính và allocatable còn lại?

Khi hiểu đúng requests và limits, người học có thể thiết kế workload phù hợp với năng lực cluster, giải thích vì sao Pod Pending, nhận diện CPU throttling và OOMKilled, đồng thời cấu hình autoscaling và quota có cơ sở. Đây là nền tảng để quản lý tài nguyên Kubernetes ổn định và duy trì hiệu năng của workload.
