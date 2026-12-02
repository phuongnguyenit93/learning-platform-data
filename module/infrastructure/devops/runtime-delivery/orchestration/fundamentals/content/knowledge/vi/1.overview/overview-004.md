# Vòng đời từ khai báo ứng dụng đến phục vụ và kết thúc

Trong module `DEVOPS_ORCHESTRATION_FUNDAMENTALS`, chúng ta tìm hiểu cách nền tảng điều phối biến một khai báo ứng dụng thành các workload đang chạy trên cluster, giữ chúng ở trạng thái mong muốn, đưa lưu lượng đến đúng nơi và xử lý việc cập nhật hoặc kết thúc. Đây là nền tảng để hiểu scheduling, service discovery, lưu trữ, rollout, tự phục hồi, autoscaling, phân quyền và chẩn đoán sự cố trong môi trường Kubernetes.

Một ứng dụng được điều phối không chỉ là một container đang chạy. Ứng dụng còn có số bản sao cần duy trì, tài nguyên cần cấp, điều kiện được nhận lưu lượng, cấu hình, dữ liệu cần lưu bền vững và quy tắc dừng an toàn. Cluster phối hợp nhiều thành phần để biến các yêu cầu đó thành trạng thái thực tế.

## 1. Nhìn ứng dụng như một vòng đời

Vòng đời thường bắt đầu khi nhóm phát triển đóng gói ứng dụng thành image và khai báo cách chạy ứng dụng bằng các tài nguyên của Kubernetes. Sau đó, cluster tiếp nhận khai báo, tạo Pod, chọn node, khởi chạy container, kiểm tra tình trạng sẵn sàng và công bố điểm truy cập. Trong thời gian phục vụ, các controller tiếp tục đối chiếu trạng thái thực tế với trạng thái mong muốn. Khi có thay đổi, cluster cập nhật hoặc mở rộng workload. Khi ứng dụng không còn cần thiết, cluster gỡ nó khỏi đường phục vụ và kết thúc tiến trình theo thời hạn được cấu hình.

```mermaid
flowchart TD
    A[Đóng gói ứng dụng thành image] --> B[Khai báo workload và tài nguyên]
    B --> C[API Server xác thực và lưu trạng thái mong muốn]
    C --> D[Controller tạo ReplicaSet và Pod]
    D --> E[Scheduler chọn node]
    E --> F[Kubelet và container runtime khởi chạy Pod]
    F --> G[Kiểm tra readiness]
    G -->|Sẵn sàng| H[EndpointSlice và Service nhận Pod]
    H --> I[Ingress hoặc Gateway đưa lưu lượng vào]
    I --> J[Quan sát, tự phục hồi và điều chỉnh quy mô]
    J --> K[Cập nhật hoặc kết thúc workload]
    K -->|Cập nhật| B
    K -->|Kết thúc| L[Ngừng nhận lưu lượng và dừng tiến trình]
```

Các bước trong sơ đồ có thể diễn ra song song. Ví dụ, controller tiếp tục tạo Pod trong khi scheduler lần lượt phân công các Pod; endpoint và cấu hình mạng cũng được cập nhật qua các thành phần điều khiển riêng. Sơ đồ thể hiện luồng khái niệm để người học định vị trách nhiệm của từng thành phần.

## 2. Khai báo trạng thái mong muốn

Kubernetes sử dụng mô hình khai báo. Người vận hành mô tả trạng thái cần có, còn các controller liên tục tìm cách đưa cluster về trạng thái đó. Với một ứng dụng web, khai báo thường trả lời những câu hỏi sau:

- Cần chạy image nào và phiên bản nào?
- Cần bao nhiêu bản sao của ứng dụng?
- Container dùng cổng nào, cần CPU và bộ nhớ bao nhiêu?
- Điều kiện nào cho biết ứng dụng đã khởi động, còn sống và sẵn sàng nhận yêu cầu?
- Ứng dụng cần cấu hình, thông tin xác thực hay vùng lưu trữ nào?
- Các Pod cần được truy cập qua tên dịch vụ nào?

Một `Deployment` phù hợp với ứng dụng không lưu trạng thái cục bộ và cần duy trì một số Pod. `Deployment` quản lý `ReplicaSet`; `ReplicaSet` đảm bảo số Pod phù hợp với số bản sao mong muốn. Người vận hành thường khai báo `Deployment` thay vì tự tạo từng Pod, vì Pod có thể bị thay thế trong quá trình tự phục hồi hoặc cập nhật.

Ví dụ dưới đây khai báo ba bản sao của một dịch vụ web. Các đường dẫn health check chỉ là ví dụ; ứng dụng thực tế cần cung cấp endpoint phù hợp với cách nó khởi tạo và xử lý yêu cầu.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  labels:
    app.kubernetes.io/name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app.kubernetes.io/name: web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: web
          image: ghcr.io/example/web:1.4.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "500m"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
```

`spec.replicas` mô tả số Pod mong muốn. `selector` phải khớp với nhãn trong `template`; nếu hai phần không khớp, Deployment không thể quản lý đúng các Pod của nó. Nhãn cũng được Service dùng để tìm Pod đích. Image nên được gắn phiên bản rõ ràng; trong môi trường yêu cầu khả năng tái lập cao, có thể ghim image bằng digest để tránh việc cùng một tag trỏ đến nội dung khác nhau theo thời gian.

`resources.requests` là lượng tài nguyên Kubernetes dùng để lập lịch Pod. `limits` đặt giới hạn tài nguyên cho container theo cơ chế của runtime và hệ điều hành. Nếu request quá thấp, scheduler có thể xếp Pod vào node không đủ năng lực khi tải tăng; nếu request quá cao, cluster có thể không còn node phù hợp. CPU và bộ nhớ cũng có hành vi khác nhau khi chạm giới hạn: CPU thường bị throttling, còn vượt giới hạn bộ nhớ có thể khiến container bị hệ thống kết thúc.

Một `Service` cung cấp địa chỉ ổn định cho nhóm Pod có cùng nhãn. Ví dụ, Service dưới đây nhận kết nối tại cổng 80 và chuyển đến cổng có tên `http` trong các Pod phù hợp:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app.kubernetes.io/name: web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

`ClusterIP` tạo điểm truy cập nội bộ trong cluster. Để công bố ứng dụng ra ngoài, hệ thống thường kết hợp Service với Ingress hoặc Gateway và bộ điều khiển tương ứng. Service và Ingress/Gateway có vai trò khác nhau: Service xác định nhóm backend ổn định; Ingress hoặc Gateway định tuyến lưu lượng từ bên ngoài theo host, đường dẫn, giao thức và chính sách được cấu hình.

## 3. Cluster tiếp nhận khai báo và đối chiếu trạng thái

Khi người vận hành gửi manifest bằng công cụ như `kubectl apply`, yêu cầu đi qua API Server. API Server xác thực danh tính, kiểm tra quyền, chạy các bước admission và kiểm tra dữ liệu trước khi lưu trạng thái mong muốn vào kho dữ liệu của cluster, thường là etcd. Quyền đọc hoặc thay đổi từng loại tài nguyên phụ thuộc vào RBAC và các chính sách admission có hiệu lực.

API Server là cổng truy cập vào API của Kubernetes; nó không trực tiếp khởi chạy container. Các controller theo dõi tài nguyên thông qua API và thực hiện vòng lặp điều khiển:

1. Đọc trạng thái mong muốn, chẳng hạn Deployment yêu cầu ba bản sao.
2. Quan sát trạng thái hiện tại, chẳng hạn mới có hai Pod phù hợp.
3. Tạo hoặc cập nhật tài nguyên cần thiết để thu hẹp chênh lệch.
4. Lặp lại khi có thay đổi hoặc khi trạng thái thực tế chưa đạt yêu cầu.

Với Deployment, Deployment controller tạo hoặc điều chỉnh ReplicaSet. ReplicaSet controller tạo Pod để đạt số lượng bản sao. Khi một Pod bị xóa hoặc không còn được duy trì, ReplicaSet có thể tạo Pod thay thế. Vì vậy, manifest mô tả kết quả mong muốn và các controller chịu trách nhiệm duy trì kết quả đó qua thời gian.

Đây là lý do nên tư duy theo trạng thái thay vì xem cluster như một tập hợp lệnh chạy một lần. Một lệnh tạo Pod thành công chưa đảm bảo ứng dụng sẽ tiếp tục hoạt động; controller vẫn cần theo dõi và điều chỉnh khi node, container hoặc tài nguyên thay đổi.

## 4. Scheduling: chọn nơi chạy Pod

Pod mới thường bắt đầu ở trạng thái `Pending` khi chưa được gán node hoặc còn chờ một điều kiện cần thiết. Scheduler quan sát các Pod chưa được phân công, đánh giá những node có thể đáp ứng yêu cầu rồi chọn node phù hợp. Scheduler không khởi chạy container; nó ghi nhận quyết định phân công để kubelet trên node thực hiện phần việc tiếp theo.

Quyết định scheduling phụ thuộc vào nhiều yếu tố:

- **Tài nguyên:** CPU và bộ nhớ được yêu cầu phải phù hợp với tài nguyên còn có thể cấp phát trên node. Scheduler chủ yếu dùng requests để đánh giá khả năng đặt Pod.
- **Nhãn và affinity:** `nodeSelector`, node affinity và Pod affinity/anti-affinity giới hạn hoặc ưu tiên vị trí chạy theo đặc điểm node hay quan hệ giữa các Pod.
- **Taints và tolerations:** taint có thể ngăn Pod thông thường chạy trên một node; Pod cần có toleration tương ứng để được xem xét trên node đó.
- **Phân bố theo topology:** topology spread constraints giúp phân tán bản sao theo zone, node hoặc miền lỗi để giảm nguy cơ một sự cố đơn lẻ làm mất toàn bộ dịch vụ.
- **Ràng buộc lưu trữ và phần cứng:** volume, kiến trúc CPU, thiết bị đặc biệt và các ràng buộc của cluster có thể thu hẹp tập node hợp lệ.

Nếu không node nào đáp ứng yêu cầu, Pod có thể tiếp tục ở trạng thái `Pending`. Khi đó cần xem sự kiện của Pod để xác định nguyên nhân, chẳng hạn thiếu CPU, thiếu bộ nhớ, taint chưa được chấp nhận, yêu cầu affinity không thể thỏa mãn hoặc volume chưa sẵn sàng. Tăng số node không phải lúc nào cũng giải quyết được vấn đề nếu ràng buộc trong manifest vốn không thể thỏa mãn.

## 5. Kubelet khởi chạy và duy trì container

Sau khi Pod được gán node, kubelet trên node nhận mô tả Pod và phối hợp với container runtime thông qua CRI. Kubelet yêu cầu runtime tải image nếu cần, tạo container, áp dụng cấu hình và giám sát trạng thái. CNI cung cấp kết nối mạng cho Pod; CSI có thể tham gia cung cấp và gắn volume khi Pod yêu cầu lưu trữ.

Một Pod có thể chứa một hoặc nhiều container chia sẻ một số tài nguyên như network namespace và volume được khai báo. Các container trong cùng Pod thường được đặt cạnh nhau khi chúng cần phối hợp chặt chẽ, ví dụ ứng dụng chính và sidecar hỗ trợ proxy hoặc thu thập log. Không nên gom nhiều dịch vụ độc lập vào cùng một Pod chỉ vì chúng thuộc cùng một sản phẩm; mỗi workload cần có vòng đời và khả năng mở rộng phù hợp.

Trạng thái Pod và trạng thái container là hai lớp thông tin khác nhau. Pod có các phase phổ biến như `Pending`, `Running`, `Succeeded`, `Failed` và `Unknown`. Container có thể đang `Waiting`, `Running` hoặc `Terminated`. Pod ở phase `Running` không đồng nghĩa ứng dụng đã sẵn sàng nhận lưu lượng: container có thể đang khởi tạo, probe chưa đạt hoặc phụ thuộc bên ngoài chưa sẵn sàng.

### Ba loại probe và ý nghĩa của chúng

Kubernetes cung cấp ba loại probe thường dùng để kiểm tra vòng đời container:

| Probe | Câu hỏi cần trả lời | Hành động khi probe thất bại |
|---|---|---|
| `startupProbe` | Ứng dụng đã khởi động xong chưa? | Kubelet tiếp tục kiểm tra; khi vượt ngưỡng thất bại, container bị khởi động lại. Trong thời gian startup probe chưa thành công, liveness và readiness probe chưa được thực hiện. |
| `readinessProbe` | Ứng dụng hiện có thể nhận yêu cầu không? | Pod được đánh dấu chưa sẵn sàng và thường bị loại khỏi các endpoint phục vụ lưu lượng của Service. Container không bị khởi động lại chỉ vì readiness thất bại. |
| `livenessProbe` | Container có còn hoạt động theo tiêu chí của ứng dụng không? | Khi vượt ngưỡng thất bại, kubelet khởi động lại container. |

Probe cần phản ánh đúng ý nghĩa của từng trạng thái. Readiness có thể kiểm tra khả năng xử lý yêu cầu và những phụ thuộc bắt buộc của ứng dụng. Liveness nên kiểm tra tình trạng nội tại mà việc khởi động lại có thể khắc phục; nếu liveness phụ thuộc vào một dịch vụ bên ngoài đang gián đoạn, nhiều container khỏe mạnh có thể bị khởi động lại đồng loạt. Startup probe hữu ích với ứng dụng khởi động chậm vì nó tránh để liveness kết luận quá sớm rằng container bị treo.

## 6. Từ Pod sẵn sàng đến lưu lượng người dùng

Service chọn Pod dựa trên selector. Kubernetes duy trì EndpointSlice để biểu diễn các địa chỉ backend tương ứng và trạng thái của chúng. Pod chưa sẵn sàng thường không được đưa vào danh sách endpoint sẵn sàng phục vụ thông thường. Nhờ đó, Service có thể giữ địa chỉ ổn định trong khi các Pod phía sau được tạo mới, thay thế hoặc mở rộng.

Trong cluster, DNS thường cho phép workload tìm Service bằng tên như `web` hoặc tên đầy đủ theo namespace. Data plane của cluster, chẳng hạn kube-proxy hoặc một triển khai mạng dùng eBPF, thực hiện việc chuyển tiếp kết nối đến các backend phù hợp. Chi tiết triển khai phụ thuộc vào giải pháp mạng và cấu hình cluster.

Đường đi phổ biến của một yêu cầu HTTP bên ngoài là:

1. Client kết nối tới địa chỉ công khai hoặc bộ cân bằng tải của cluster.
2. Ingress controller hoặc Gateway controller áp dụng quy tắc host, path, TLS và chính sách định tuyến.
3. Lưu lượng được chuyển tới Service backend.
4. Service data plane chọn một endpoint phù hợp.
5. Container trong Pod xử lý yêu cầu và trả kết quả.

Nếu Pod đang chạy nhưng Service không có endpoint sẵn sàng, hãy kiểm tra selector của Service, nhãn trên Pod và readiness probe. Nếu Service có endpoint nhưng client bên ngoài không truy cập được, tiếp tục kiểm tra Ingress/Gateway, DNS, load balancer, NetworkPolicy, firewall và đường đi mạng. Chẩn đoán theo từng lớp giúp thu hẹp nguyên nhân nhanh hơn.

## 7. Cấu hình và dữ liệu đi cùng workload

Ứng dụng thường cần cấu hình theo môi trường. `ConfigMap` phù hợp với dữ liệu cấu hình không nhạy cảm; `Secret` dành cho dữ liệu nhạy cảm như token hoặc mật khẩu. Việc dùng Secret không tự động bảo đảm bí mật tuyệt đối: cần giới hạn RBAC, bảo vệ dữ liệu lưu trong cluster, kiểm soát log và cân nhắc tích hợp hệ thống quản lý bí mật phù hợp. Không nên đưa mật khẩu hoặc token trực tiếp vào image hay manifest được lưu trong kho mã nguồn công khai.

Container có thể bị thay thế bất cứ lúc nào, vì vậy dữ liệu cần tồn tại qua vòng đời Pod nên được lưu trên volume thích hợp. Một `PersistentVolumeClaim` (PVC) mô tả nhu cầu lưu trữ; PVC có thể được liên kết với PersistentVolume có sẵn hoặc được cấp phát động thông qua StorageClass và provisioner của cluster.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: web-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
```

PVC trên chỉ là ví dụ yêu cầu 10 GiB; khả năng cấp phát thực tế phụ thuộc StorageClass, provisioner, quota và chính sách của cluster. Khi dùng PVC trong Pod, khai báo volume tham chiếu tới claim và mount volume vào đường dẫn mà ứng dụng sử dụng. `ReadWriteOnce` không có nghĩa là mọi container trên mọi node đều có thể ghi đồng thời; ý nghĩa truy cập phụ thuộc loại volume và triển khai lưu trữ.

Với workload cần định danh mạng và lưu trữ ổn định cho từng bản sao, `StatefulSet` có thể phù hợp hơn Deployment. Tuy nhiên, StatefulSet không thay thế thiết kế sao lưu, khôi phục, replication hay xử lý nhất quán dữ liệu ở tầng ứng dụng. Điều phối có thể gắn và duy trì volume theo quy tắc, nhưng không tự bảo đảm dữ liệu luôn đúng hoặc có thể khôi phục sau mọi sự cố.

## 8. Duy trì dịch vụ: tự phục hồi và mở rộng

Tự phục hồi là kết quả của nhiều lớp điều khiển. Nếu tiến trình trong container kết thúc, kubelet có thể khởi động lại container theo restart policy. Nếu Pod do ReplicaSet quản lý bị xóa hoặc không còn tồn tại, ReplicaSet controller tạo Pod thay thế. Nếu node gặp sự cố, các controller và scheduler có thể giúp workload được tạo lại trên node khác khi điều kiện cho phép. Readiness probe giúp ngừng gửi lưu lượng đến Pod không còn đủ điều kiện phục vụ.

Các cơ chế này có giới hạn. Pod thay thế không tự khôi phục dữ liệu chỉ lưu trong filesystem tạm thời của Pod cũ. Cluster cũng không thể tự sửa lỗi logic trong ứng dụng, khôi phục một database bị hỏng hay bảo đảm phụ thuộc bên ngoài luôn hoạt động. Tự phục hồi cần đi cùng thiết kế dữ liệu bền vững, sao lưu, phân bố bản sao qua miền lỗi và quan sát hệ thống.

Khi tải thay đổi, có thể tăng hoặc giảm số Pod. Horizontal Pod Autoscaler (HPA) điều chỉnh số replica dựa trên metric, chẳng hạn CPU, bộ nhớ hoặc metric tùy chỉnh. Với metric CPU theo tỷ lệ sử dụng so với request, request cần được khai báo hợp lý; thiếu request hoặc metric pipeline không hoạt động có thể khiến autoscaling không cho kết quả mong muốn. HPA cũng cần thời gian để thu thập metric, tạo Pod, scheduling và khởi động ứng dụng, nên không thể phản ứng tức thời với mọi đột biến tải.

Autoscaling workload và autoscaling node giải quyết hai lớp khác nhau. HPA tăng số Pod; nếu các node hiện có không đủ chỗ, Pod mới có thể Pending. Cluster Autoscaler hoặc cơ chế tương đương có thể bổ sung node khi cluster được cấu hình hỗ trợ. Năng lực mở rộng còn phụ thuộc quota, giới hạn của cloud, tài nguyên sẵn có và thời gian khởi tạo node.

## 9. Cập nhật phiên bản và rollout

Khi image hoặc cấu hình Pod template thay đổi, Deployment tạo ReplicaSet mới. Với chiến lược `RollingUpdate`, Kubernetes tăng dần số Pod của phiên bản mới và giảm dần Pod của phiên bản cũ theo các giới hạn `maxSurge` và `maxUnavailable`. Trong ví dụ ở trên, `maxSurge: 1` cho phép có thêm tối đa một Pod vượt số replica mong muốn trong quá trình cập nhật; `maxUnavailable: 0` yêu cầu duy trì đủ số Pod khả dụng theo điều kiện của Deployment trong rollout.

Readiness probe ảnh hưởng trực tiếp đến việc rollout có thể tiến triển hay không. Nếu Pod mới không sẵn sàng, Deployment có thể chờ thay vì tiếp tục loại bỏ các Pod cũ. Đây là cơ chế hữu ích để hạn chế gián đoạn, nhưng không thay thế kiểm thử tương thích giữa phiên bản, migration dữ liệu có kế hoạch, giám sát lỗi và chiến lược rollback.

Có thể theo dõi và quay lại revision trước bằng các lệnh như:

```bash
kubectl rollout status deployment/web
kubectl rollout history deployment/web
kubectl rollout undo deployment/web
```

`rollout undo` khôi phục Pod template về revision trước được lưu trong lịch sử Deployment. Lệnh này không tự đảo ngược thay đổi dữ liệu mà phiên bản mới đã ghi vào database. Vì vậy, rollback ứng dụng và rollback schema dữ liệu cần được thiết kế riêng.

## 10. Kết thúc workload an toàn

Khi xóa Deployment hoặc giảm số replica về 0, Kubernetes bắt đầu kết thúc các Pod tương ứng. API ghi nhận yêu cầu xóa; EndpointSlice và các thành phần mạng cập nhật trạng thái endpoint trong quá trình này. Việc cập nhật đường đi lưu lượng có độ trễ phân phối, nên ứng dụng vẫn cần tự xử lý trường hợp nhận thêm yêu cầu trong giai đoạn shutdown.

Kubelet thực hiện quy trình kết thúc container theo thời hạn `terminationGracePeriodSeconds`:

1. Pod chuyển sang trạng thái kết thúc và được đánh dấu không còn sẵn sàng phục vụ theo cơ chế endpoint thông thường.
2. Nếu có `preStop` hook, kubelet chạy hook đó. Thời gian chạy hook nằm trong thời hạn kết thúc được cấp.
3. Kubelet gửi tín hiệu `SIGTERM` tới tiến trình chính của container để ứng dụng có cơ hội dừng có trật tự.
4. Ứng dụng ngừng nhận công việc mới, hoàn tất hoặc đóng các yêu cầu đang xử lý, giải phóng tài nguyên và thoát.
5. Nếu tiến trình chưa kết thúc khi hết thời hạn, runtime có thể buộc kết thúc bằng `SIGKILL`.

Ứng dụng phục vụ request nên xử lý `SIGTERM`, dừng nhận kết nối mới và drain các yêu cầu đang chạy trong giới hạn thời gian cho phép. Worker xử lý hàng đợi nên ngừng nhận job mới, hoàn tất hoặc trả lại job theo cơ chế an toàn. Cần đặt thời hạn shutdown phù hợp với thời gian xử lý tối đa và cấu hình của load balancer. Không nên giả định mọi thành phần mạng cập nhật đồng thời ngay khi bắt đầu xóa Pod.

Xóa workload cũng không đồng nghĩa mọi tài nguyên liên quan đều bị xóa. PVC, PV, Secret, ConfigMap, Service hoặc tài nguyên do controller khác quản lý có thể có vòng đời riêng. Trước khi xóa dữ liệu lưu trữ, cần hiểu reclaim policy và chính sách bảo vệ dữ liệu của hệ thống.

## 11. Theo dõi và chẩn đoán theo từng chặng

Khi ứng dụng không hoạt động như mong muốn, hãy xác định bước đầu tiên trong vòng đời mà trạng thái thực tế khác trạng thái mong muốn. Một số lệnh thường dùng:

```bash
# Xem Deployment, ReplicaSet và Pod
kubectl get deployment,replicaset,pods -o wide

# Xem lý do và sự kiện của một Pod
kubectl describe pod <pod-name>

# Xem log của container trong Pod
kubectl logs <pod-name> --all-containers=true

# Theo dõi tiến trình cập nhật
kubectl rollout status deployment/web

# Kiểm tra Service và EndpointSlice
kubectl get service web
kubectl get endpointslice

# Kiểm tra claim lưu trữ
kubectl get pvc

# Xem metric nếu cluster đã cài Metrics Server
kubectl top pods
```

| Triệu chứng | Lớp cần kiểm tra trước | Một số nguyên nhân thường gặp |
|---|---|---|
| Pod `Pending` | Scheduling và volume | Thiếu CPU/bộ nhớ, node selector không khớp, taint chưa được toleration, PVC chưa bind. |
| `ImagePullBackOff` hoặc `ErrImagePull` | Image và registry | Sai tên/tag, registry không truy cập được, thiếu image pull secret hoặc quyền tải image. |
| `CrashLoopBackOff` | Khởi chạy container | Ứng dụng thoát liên tục, cấu hình sai, thiếu biến môi trường, lệnh khởi chạy lỗi hoặc probe không phù hợp. |
| Pod `Running` nhưng `NotReady` | Readiness | Endpoint health check sai, ứng dụng chưa khởi tạo xong, phụ thuộc bắt buộc chưa sẵn sàng. |
| Service không có endpoint sẵn sàng | Service và nhãn | Selector không khớp, Pod không có nhãn mong đợi hoặc readiness chưa đạt. |
| Có endpoint nhưng không truy cập được từ ngoài | Ingress/Gateway và mạng | Quy tắc định tuyến, DNS, TLS, load balancer, NetworkPolicy hoặc firewall sai. |
| PVC `Pending` | Lưu trữ | StorageClass không tồn tại, quota, provisioner hoặc ràng buộc topology không phù hợp. |
| HPA không tăng replica như dự kiến | Metric và autoscaling | Metrics API không khả dụng, thiếu resource request, metric không hợp lệ hoặc giới hạn replica đã đạt. |

Nên đọc `kubectl describe` và Events để biết Kubernetes đang chờ điều kiện nào hoặc đã gặp lỗi gì. Log của container giải thích hành vi bên trong ứng dụng; trạng thái và sự kiện của Pod giải thích hành vi điều phối. Hai nguồn thông tin bổ sung cho nhau. Khi chẩn đoán Service, kiểm tra lần lượt selector, EndpointSlice, chính sách mạng và đường truy cập từ client để tránh quy mọi lỗi kết nối về ứng dụng.

## 12. Một lượt triển khai từ đầu đến cuối

Giả sử nhóm phát triển phát hành phiên bản `1.4.0` của một dịch vụ web. Nhóm tạo image và đẩy image lên registry, sau đó cập nhật manifest Deployment để yêu cầu ba bản sao. API Server kiểm tra yêu cầu và lưu trạng thái mong muốn. Deployment controller tạo ReplicaSet; ReplicaSet tạo ba Pod. Scheduler chọn node phù hợp dựa trên requests và các ràng buộc placement. Kubelet trên từng node tải image, tạo container, cấu hình mạng và mount volume nếu có.

Khi ứng dụng khởi động xong, startup probe thành công. Readiness probe tiếp tục kiểm tra khả năng phục vụ; những Pod đạt readiness được công bố qua EndpointSlice của Service. Client trong cluster gọi Service bằng DNS; lưu lượng từ bên ngoài có thể đi qua Ingress hoặc Gateway. Nếu một Pod bị lỗi, readiness có thể loại Pod khỏi endpoint; kubelet hoặc ReplicaSet tiếp tục xử lý việc khởi động lại hay thay thế theo loại lỗi.

Khi tải tăng, HPA có thể nâng số replica. Nếu cluster thiếu chỗ, Pod mới chờ scheduling cho đến khi có tài nguyên phù hợp hoặc node được bổ sung. Khi nhóm phát hành `1.5.0`, Deployment tạo ReplicaSet mới và rollout theo chiến lược đã khai báo. Nếu Pod mới không đạt readiness, rollout có thể dừng tiến triển để người vận hành điều tra. Khi dịch vụ cần ngừng hoạt động, nhóm giảm replica hoặc xóa workload; các Pod rời đường phục vụ, xử lý shutdown và kết thúc trong thời hạn cho phép.

Trong suốt vòng đời, người vận hành cần theo dõi ít nhất số replica khả dụng, trạng thái Pod, tỷ lệ lỗi và độ trễ yêu cầu, mức sử dụng tài nguyên, trạng thái rollout, tình trạng volume và các sự kiện của cluster. Các tín hiệu này cho biết cluster có đang đạt trạng thái mong muốn và ứng dụng có thực sự phục vụ tốt hay không.

## 13. Những điểm cần nắm vững

- Manifest mô tả trạng thái mong muốn; API Server tiếp nhận và lưu trạng thái, còn controller liên tục đối chiếu để duy trì trạng thái đó.
- Deployment và ReplicaSet duy trì số Pod; scheduler chọn node; kubelet và container runtime khởi chạy container trên node được giao.
- Pod `Running` chưa chắc đã sẵn sàng. Startup, readiness và liveness probe phục vụ ba mục đích khác nhau.
- Service tạo điểm truy cập ổn định tới các Pod phù hợp; EndpointSlice phản ánh backend, còn Ingress/Gateway xử lý đường vào từ bên ngoài.
- Requests ảnh hưởng scheduling và cách tính một số metric autoscaling; volume phù hợp giúp dữ liệu tồn tại qua vòng đời Pod.
- Tự phục hồi và autoscaling phụ thuộc vào controller, metric, tài nguyên và thiết kế ứng dụng; chúng không thay thế sao lưu hoặc xử lý lỗi ở tầng ứng dụng.
- Rollout cần readiness và khả năng tương thích giữa phiên bản; rollback Pod template không tự đảo ngược thay đổi dữ liệu.
- Shutdown an toàn cần loại workload khỏi đường phục vụ, xử lý `SIGTERM`, drain công việc và tôn trọng thời hạn kết thúc.

Khi hiểu được các bước này, người học có thể lần theo một yêu cầu từ manifest đến container đang phục vụ, xác định thành phần chịu trách nhiệm ở mỗi chặng và chọn đúng tín hiệu để chẩn đoán khi vòng đời bị gián đoạn.
