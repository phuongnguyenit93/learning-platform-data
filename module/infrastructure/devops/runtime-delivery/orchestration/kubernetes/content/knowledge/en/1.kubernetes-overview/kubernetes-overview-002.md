# Từ một container đơn lẻ đến ứng dụng nhiều bản sao trên nhiều máy

Một ứng dụng chạy thành công trong một container mới chỉ giải quyết được câu hỏi: **“Làm thế nào đóng gói và khởi chạy ứng dụng?”** Khi có người dùng thật, bài toán nhanh chóng mở rộng: nếu máy chủ ngừng hoạt động thì sao, làm thế nào phục vụ nhiều yêu cầu cùng lúc, cập nhật phiên bản mà không làm gián đoạn dịch vụ, và làm cách nào tìm đúng container khi địa chỉ của nó liên tục thay đổi?

Đây là lý do Kubernetes xuất hiện trong chuỗi triển khai ứng dụng. Kubernetes là nền tảng **điều phối container**: chúng ta mô tả trạng thái mong muốn của workload, còn hệ thống phối hợp nhiều máy để tạo, duy trì, phân bố và thay thế các instance cần thiết. Bài học thuộc chương **Tổng quan Kubernetes**, đặt nền tảng để tiếp tục học Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC, autoscaling, giám sát và khắc phục sự cố.

Sau bài này, bạn có thể:

- Giải thích vì sao chạy một container trên một máy chưa đáp ứng nhu cầu sẵn sàng cao và mở rộng.
- Phân biệt container, Pod, Node, Deployment, ReplicaSet và Service theo vai trò thực tế.
- Mô tả đường đi của một yêu cầu đến nhiều replica và cách Kubernetes khôi phục Pod lỗi.
- Triển khai một web workload nhiều replica, quan sát vị trí Pod, tăng số bản sao và thực hiện rolling update.
- Nhận diện các điều kiện để nhiều replica thực sự tăng độ tin cậy, cũng như giới hạn của cơ chế tự phục hồi.

## 1. Khởi đầu: một container chạy trên một máy

Giả sử một nhóm phát triển website bán hàng. Ứng dụng đã được đóng gói thành image, và nhóm chạy thử một HTTP server bằng Docker:

~~~bash
docker run -d --name web-demo -p 8080:80 nginx:1.27-alpine
docker ps
~~~

Trình duyệt truy cập `http://localhost:8080` và nhận trang mặc định của NGINX. Mô hình này dễ hiểu:

~~~text
Người dùng
    |
    v
Máy chủ A :8080
    |
    v
Container NGINX :80
~~~

Container mang theo ứng dụng và các phụ thuộc cần thiết; Docker hoặc container runtime chịu trách nhiệm chạy tiến trình. Tuy nhiên, với **một container trên một máy**, ta gặp nhiều giới hạn:

| Tình huống | Hệ quả nếu chỉ có một container |
| --- | --- |
| Tiến trình trong container bị lỗi | Không còn instance phục vụ cho đến khi có cơ chế khởi chạy lại. |
| Máy chủ A hỏng hoặc mất kết nối | Khởi động lại container trên chính máy A không giải quyết được sự cố. |
| Lượng truy cập tăng mạnh | Một tiến trình hoặc một máy có thể cạn CPU, RAM, kết nối hoặc băng thông. |
| Cần triển khai phiên bản mới | Việc dừng container cũ để thay bằng container mới có thể tạo khoảng gián đoạn. |
| Muốn chạy nhiều container | Phải tự bố trí container lên máy, tìm địa chỉ và phân phối lưu lượng. |
| Địa chỉ instance thay đổi | Client hoặc proxy trỏ vào địa chỉ cũ có thể không còn kết nối được. |

Có thể chạy `docker run` nhiều lần với các cổng khác nhau, dựng reverse proxy và viết script theo dõi tiến trình. Nhưng khi có hàng chục hoặc hàng trăm instance trên nhiều máy, việc tự duy trì danh sách instance, trạng thái khỏe mạnh và quy trình cập nhật sẽ trở nên phức tạp. **Điều phối** giải quyết phần phối hợp đó theo một mô hình thống nhất.

### Mở rộng dọc và mở rộng ngang

- **Mở rộng dọc (scale up):** tăng CPU hoặc RAM cho một máy/instance. Cách này có giới hạn phần cứng và vẫn phụ thuộc vào máy đó.
- **Mở rộng ngang (scale out):** chạy nhiều bản sao ứng dụng và phân phối yêu cầu giữa chúng. Nếu một bản sao hỏng, các bản sao còn lại có thể tiếp tục phục vụ.

Mở rộng ngang phù hợp nhất khi các replica **có thể xử lý yêu cầu độc lập**, chẳng hạn API stateless hoặc web server đọc nội dung tĩnh. Việc nhân bản container của một cơ sở dữ liệu không tự tạo ra tính nhất quán dữ liệu hay khả năng chuyển đổi vai trò khi lỗi; workload có trạng thái cần thiết kế riêng.

## 2. Từ một máy đến cluster Kubernetes

Một **cluster Kubernetes** gồm các máy, vật lý hoặc ảo, cùng tham gia vận hành workload. Mỗi máy là một **Node**. Thành phần điều khiển chung gọi là **control plane**; các node thực thi chạy ứng dụng thường gọi là **worker nodes**. Tùy môi trường, một node có thể kiêm nhiều vai trò.

| Thành phần | Trách nhiệm chính |
| --- | --- |
| `kube-apiserver` | Cổng tiếp nhận các yêu cầu và khai báo cấu hình; `kubectl` giao tiếp với cluster qua API này. |
| `etcd` | Kho dữ liệu khóa–giá trị lưu trạng thái cấu hình và trạng thái cluster. |
| `kube-scheduler` | Chọn node phù hợp cho các Pod chưa được gán nơi chạy. |
| `kube-controller-manager` | Chạy các bộ điều khiển liên tục so sánh trạng thái thực tế với trạng thái mong muốn. |
| `kubelet` trên node | Theo dõi các Pod được giao cho node và làm việc với container runtime để chạy container. |
| Container runtime | Tải image, tạo và quản lý vòng đời container theo yêu cầu của kubelet. |
| CNI / dataplane mạng | Cung cấp kết nối mạng cho Pod; cách triển khai Service có thể dùng kube-proxy hoặc cơ chế khác như eBPF. |

### Ý tưởng trung tâm: trạng thái mong muốn

Với cách chạy thủ công, ta ra lệnh “hãy tạo container này”. Trong Kubernetes, ta khai báo **“tôi muốn luôn có ba bản sao ứng dụng này”**. Bộ điều khiển sẽ liên tục tìm cách đưa trạng thái thực tế về đúng trạng thái mong muốn; quá trình này gọi là **reconciliation**.

Ví dụ:

1. Người vận hành khai báo một Deployment mong muốn **3 replica**.
2. Deployment điều khiển một ReplicaSet; ReplicaSet tạo các Pod để tiến tới số lượng mong muốn.
3. Scheduler chọn node cho các Pod đang chờ; kubelet và container runtime trên node khởi chạy container.
4. Một Pod bị xóa hoặc kết thúc bất ngờ. ReplicaSet phát hiện thiếu replica và tạo Pod thay thế.
5. Pod mới được scheduler xếp lên một node đủ điều kiện; nó có thể nằm trên node khác và có địa chỉ IP khác.

Kubernetes hoạt động theo chu trình kiểm tra và điều chỉnh, **không phải một thao tác tức thời bảo đảm hệ thống luôn đúng**. Việc tạo Pod mới còn phụ thuộc tài nguyên, image, chính sách đặt Pod, mạng và trạng thái cluster.

## 3. Những đối tượng kết nối với nhau như thế nào?

Khi đi từ container đơn lẻ đến workload phân tán, cần phân biệt rõ các lớp:

- **Container:** tiến trình ứng dụng cùng môi trường chạy được đóng gói bằng image.
- **Pod:** đơn vị triển khai và lập lịch nhỏ nhất của Kubernetes. Một Pod thường chứa một container ứng dụng chính, nhưng có thể chứa nhiều container cần phối hợp chặt chẽ. Các container trong cùng Pod dùng chung không gian mạng của Pod và có thể cùng sử dụng volume.
- **Node:** máy mà scheduler có thể chọn để chạy Pod. Một node thường chạy nhiều Pod.
- **ReplicaSet:** bộ điều khiển bảo đảm số lượng Pod phù hợp với nhãn được chọn và mẫu Pod đã khai báo.
- **Deployment:** đối tượng quản lý workload stateless ở mức cao hơn, bao gồm số replica, mẫu Pod, cập nhật và quay lui phiên bản. Deployment tạo/quản lý ReplicaSet thay cho người vận hành.
- **Service:** địa chỉ và tên truy cập ổn định để client tìm đến một nhóm Pod phù hợp, ngay cả khi từng Pod được thay thế.

Sơ đồ sau minh họa một trạng thái **có thể đạt được** trên cluster gồm nhiều node:

~~~mermaid
flowchart TB
    D["Deployment: web-demo<br/>replicas = 3"] --> R["ReplicaSet"]
    R -. "duy trì số Pod" .-> A["Pod web-1<br/>Node A"]
    R -. "duy trì số Pod" .-> B["Pod web-2<br/>Node B"]
    R -. "duy trì số Pod" .-> C["Pod web-3<br/>Node C"]
    U["Client bên trong cluster"] --> S["Service: web-demo"]
    S --> A
    S --> B
    S --> C
~~~

Trong sơ đồ, **Deployment/ReplicaSet** phụ trách số lượng và vòng đời Pod; **Service** phụ trách đường truy cập đến các Pod sẵn sàng nhận yêu cầu. Đây là hai trách nhiệm độc lập. Service không tạo Pod; Deployment cũng không tự cấp cho client một địa chỉ truy cập ổn định.

Ba replica **không đồng nghĩa** chắc chắn có ba máy khác nhau. Scheduler có thể đặt nhiều Pod trên cùng một node, đặc biệt ở cluster chỉ có một node hoặc khi tài nguyên các node khác không đáp ứng yêu cầu. Muốn kiểm soát sự phân bố cần dùng scheduling policy thích hợp, sẽ được thử ở phần thực hành.

### Vì sao không quản lý riêng từng Pod?

Pod được xem là đơn vị **có thể bị thay thế**. Khi cần tăng từ 3 lên 5 replica, không nên tạo thêm hai Pod thủ công rồi theo dõi từng tên Pod. Ta đổi số bản sao trong Deployment; bộ điều khiển sẽ thực hiện phần còn lại. Pod thay thế thường có tên và IP mới, nhưng vẫn mang nhãn để Service tìm được.

Một Pod không phải “một container bất tử”. Container có thể được kubelet khởi động lại **bên trong cùng Pod** theo restart policy; nếu Pod bị xóa hoặc node bị mất, controller tạo **Pod khác**. Phân biệt hai cơ chế này giúp đọc sự kiện và xử lý lỗi chính xác.

## 4. Đường đi của yêu cầu: Service và mạng

Giả sử có ba Pod web cùng mang nhãn `app: web-demo`. Mỗi Pod có IP riêng trong mạng cluster, nhưng IP đó không được thiết kế để client ghi cố định. Một Service với selector `app: web-demo` xác định các Pod đích.

Luồng cơ bản khi client nằm trong cùng cluster:

~~~text
Client ---> DNS: web-demo.demo-k8s.svc.cluster.local
       ---> Service ClusterIP:80
       ---> một trong các Pod endpoint sẵn sàng:80
~~~

Điểm cần hiểu:

1. **Nhãn và selector** liên kết Service với nhóm Pod. Sai nhãn có thể khiến Service không có endpoint.
2. **EndpointSlice** lưu và cung cấp thông tin các endpoint được Service chọn, bao gồm điều kiện sẵn sàng. Data plane sử dụng các thông tin này để điều hướng kết nối.
3. **Readiness probe** cho biết Pod có sẵn sàng nhận lưu lượng hay chưa. Pod chưa ready thường không được chọn làm endpoint phục vụ lưu lượng thông thường.
4. Service cung cấp **tên DNS và địa chỉ ảo ổn định trong cluster**, nhưng không bảo đảm mỗi HTTP request sẽ được chuyển luân phiên hoàn hảo. Việc cân bằng phụ thuộc vào kết nối, giao thức và cách hiện thực mạng.
5. `ClusterIP` chỉ phục vụ phạm vi mạng cluster theo mặc định. Để người dùng bên ngoài truy cập, có thể dùng `LoadBalancer`, `NodePort`, hoặc Ingress/Gateway cùng controller và hạ tầng mạng phù hợp.

Service không thay thế load balancer ứng dụng trong mọi trường hợp. Ví dụ, một kết nối TCP lâu dài có thể tiếp tục đi tới cùng một backend. Ứng dụng cần thiết kế cách quản lý phiên, timeout và việc dừng nhận kết nối khi rollout.

## 5. Thực hành: chạy ba replica trên cluster

Bài thực hành dùng image NGINX để thấy rõ cơ chế điều phối trước khi đưa ứng dụng nghiệp vụ vào. Các lệnh giả định bạn có `kubectl` và quyền tạo Deployment, Service trong một cluster thử nghiệm.

### 5.1. Kiểm tra môi trường

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace demo-k8s
~~~

Hãy kiểm tra context trước khi thao tác để tránh triển khai nhầm cluster. Cluster **một node** vẫn đủ để học Deployment và Service; để quan sát replica nằm trên nhiều máy, cluster cần ít nhất **hai node có thể chạy Pod**, có mạng Pod hoạt động và đủ tài nguyên. Namespace `demo-k8s` giúp giới hạn phạm vi bài thực hành.

### 5.2. Khai báo Deployment và Service

Tạo file `web-demo.yaml` trên máy đang sử dụng `kubectl` với nội dung:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: web-demo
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
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
~~~

Giải thích những phần quan trọng:

| Khai báo | Tác dụng |
| --- | --- |
| `replicas: 3` | Đề nghị Deployment duy trì ba Pod replica. |
| `selector.matchLabels` và `template.metadata.labels` | Xác định Pod thuộc Deployment; hai bộ nhãn phải khớp. |
| `image` | Image NGINX dùng trong mỗi Pod. Với môi trường production, nên dùng phiên bản được kiểm soát chặt và cân nhắc cố định digest. |
| `requests` | Lượng CPU/RAM scheduler dùng để đánh giá node có thể nhận Pod; không phải mức dùng thực tế bắt buộc. |
| `limits` | Giới hạn tài nguyên runtime áp dụng; vượt memory limit có thể dẫn đến OOM kill, còn CPU limit có thể gây throttling. |
| `readinessProbe` | Khi kiểm tra không đạt, Pod không sẵn sàng phục vụ qua Service. |
| `livenessProbe` | Khi kiểm tra liên tục thất bại theo ngưỡng mặc định, kubelet có thể khởi động lại container để phục hồi. |
| `topologySpreadConstraints` | Ưu tiên phân bố Pod đều theo tên node (`kubernetes.io/hostname`). |
| Service `selector` | Chọn các Pod có `app: web-demo`. |
| Service `port` / `targetPort` | Client gọi Service ở cổng 80; lưu lượng được chuyển đến cổng 80 của Pod đích. |

Ở ví dụ này, `whenUnsatisfiable: ScheduleAnyway` nghĩa là **ưu tiên** phân bố đều nhưng vẫn có thể xếp Pod lên node khác với phân bố mong muốn để không chặn lịch chạy. Vì vậy, dù có ba replica, ta vẫn phải **kiểm tra thực tế** trước khi kết luận workload đã trải trên nhiều máy. Trong hệ thống yêu cầu phân bố nghiêm ngặt, có thể xem xét `DoNotSchedule`, điều kiện topology, anti-affinity và dung lượng node; khi ràng buộc không thỏa, Pod có thể ở trạng thái `Pending`.

Các probe HTTP ở đây phù hợp với NGINX trả trang tại đường dẫn `/`. Với ứng dụng thật, nên tạo endpoint readiness và liveness có ngữ nghĩa rõ ràng, tránh để liveness phụ thuộc trực tiếp vào hệ thống bên ngoài khiến container bị restart hàng loạt khi một dịch vụ khác gặp sự cố.

### 5.3. Áp dụng trạng thái mong muốn

~~~bash
kubectl -n demo-k8s apply -f web-demo.yaml
kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s get deployment,replicaset,pods,service -o wide
kubectl -n demo-k8s get pods -l app=web-demo -o wide
~~~

Quan sát output:

- Deployment có `DESIRED` hoặc số replica mong muốn bằng 3; cột `READY` cho thấy bao nhiêu Pod đã sẵn sàng.
- Mỗi dòng Pod có một cột `NODE`: đây là bằng chứng để biết các replica đang chạy ở máy nào.
- `READY 1/1` của Pod thường nghĩa là container duy nhất trong Pod đã ready; `Running` đơn thuần chưa chắc đã ready.
- Service có `CLUSTER-IP` và một tên ổn định; các Pod có tên sinh động, như `web-demo-...`, và IP riêng.

Nếu chưa có đủ ba Pod ready, hãy quan sát trạng thái trước khi chạy bước tiếp theo:

~~~bash
kubectl -n demo-k8s describe deployment web-demo
kubectl -n demo-k8s get events --sort-by=.lastTimestamp
~~~

### 5.4. Truy cập dịch vụ

Vì Service trong ví dụ là `ClusterIP`, cách đơn giản để thử từ máy cài `kubectl` là chuyển tiếp cổng:

~~~bash
kubectl -n demo-k8s port-forward service/web-demo 8080:80
~~~

Trong cửa sổ terminal khác:

~~~bash
curl http://localhost:8080/
~~~

Bạn sẽ thấy phản hồi HTML từ NGINX. `port-forward` là đường hầm phục vụ kiểm thử và quản trị; **không phải** một phương thức công bố ứng dụng ổn định cho người dùng Internet. Muốn truy cập ngoài cluster trong triển khai thực tế phải cấu hình giải pháp ingress/gateway hoặc Service phù hợp.

Có thể kiểm tra các backend mà Service chọn bằng:

~~~bash
kubectl -n demo-k8s get endpointslices \
  -l kubernetes.io/service-name=web-demo
kubectl -n demo-k8s describe service web-demo
~~~

Lưu ý: dấu `\` ở cuối dòng trong ví dụ shell biểu thị lệnh tiếp tục ở dòng sau trên shell Unix. Trong PowerShell, hãy chạy lệnh `get endpointslices` trên **một dòng** và bỏ dấu nối dòng.

## 6. Thử sự cố: replica có ý nghĩa gì?

### 6.1. Xóa một Pod thử nghiệm

Lấy tên một Pod từ kết quả `kubectl get pods` rồi thay `POD_NAME` bằng tên đó:

~~~bash
kubectl -n demo-k8s get pods -l app=web-demo -o wide
kubectl -n demo-k8s delete pod POD_NAME
kubectl -n demo-k8s get pods -l app=web-demo -w
~~~

Nhấn `Ctrl+C` để ngừng theo dõi `-w`. Trong lúc một Pod bị xóa, ReplicaSet sẽ tạo Pod mới để trở lại ba bản sao. Đây là minh họa cho **self-healing dựa trên trạng thái mong muốn**. Nếu các Pod còn lại đủ sức xử lý lưu lượng, dịch vụ có thể tiếp tục phục vụ trong quá trình thay thế.

Tuy vậy, xóa Pod **không tương đương** với việc ngắt cả node. Khi node mất liên lạc, Kubernetes cần thời gian nhận biết node bất thường, đánh dấu trạng thái, xử lý Pod không còn khả dụng và tạo Pod thay thế nếu thích hợp. Thời gian hồi phục phụ thuộc cấu hình controller, điều kiện node và các phụ thuộc như volume.

### 6.2. Ba Pod trên một node chưa phải chịu lỗi của nhiều node

Hãy so sánh hai cách bố trí ba bản sao:

| Bố trí | Nếu Node A hỏng |
| --- | --- |
| Cả ba Pod đều trên Node A | Tất cả bản sao cùng mất khả năng phục vụ; phải chờ thay thế trên node khác nếu cluster còn node đủ điều kiện. |
| Một Pod ở Node A, hai Pod trên Node B/C | Các Pod trên Node B/C có thể tiếp tục phục vụ, miễn là Service, mạng và các phụ thuộc khác còn hoạt động. |

Đây là sự khác nhau giữa **nhiều replica** và **đa dạng miền lỗi (failure domain)**. Máy chủ, rack, availability zone và vùng địa lý là những miền lỗi khác nhau. Chỉ đặt Pod trên nhiều node trong cùng một zone không tự bảo vệ trước mất cả zone.

Kubernetes có thể hỗ trợ phân bố bằng `topologySpreadConstraints`, pod anti-affinity và các ràng buộc lịch chạy. Tuy nhiên, nếu tài nguyên node không đủ hoặc ràng buộc quá chặt, một số Pod sẽ `Pending`. Luôn cân nhắc giữa mức phân bố mong muốn và khả năng lập lịch thực tế.

## 7. Tăng/giảm replica và cập nhật phiên bản

### 7.1. Scale thủ công

Khi cần tăng từ ba lên năm bản sao:

~~~bash
kubectl -n demo-k8s scale deployment/web-demo --replicas=5
kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s get pods -l app=web-demo -o wide
~~~

Deployment sẽ thay đổi trạng thái mong muốn thành năm replica, ReplicaSet tạo thêm Pod và scheduler tìm node phù hợp. Tăng số replica **không làm tăng vô hạn năng lực xử lý**: các Pod mới cần tài nguyên, image có thể cần tải, và cơ sở dữ liệu hoặc dịch vụ phụ trợ có thể vẫn là nút thắt cổ chai.

Thao tác `kubectl scale` thay đổi trạng thái trên cluster. Nếu sau đó áp dụng lại file `web-demo.yaml` đang khai báo `replicas: 3`, số replica có thể quay về 3. Trong vận hành theo GitOps hoặc cấu hình khai báo, cần cập nhật **nguồn cấu hình được quản lý** để tránh trạng thái bị ghi đè ngoài ý muốn.

### 7.2. Rolling update

Deployment hỗ trợ thay phiên bản dần dần. Ví dụ, chuyển NGINX sang một image mới:

~~~bash
kubectl -n demo-k8s set image deployment/web-demo web=nginx:1.28-alpine
kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s rollout history deployment/web-demo
kubectl -n demo-k8s get pods -l app=web-demo -o wide
~~~

Với chiến lược `RollingUpdate` trong manifest:

- `maxSurge: 1` cho phép có nhiều hơn số replica mong muốn tối đa một Pod trong quá trình cập nhật.
- `maxUnavailable: 1` cho phép tối đa một replica mong muốn tạm thời không sẵn sàng trong quá trình rollout.
- Deployment tạo ReplicaSet cho mẫu Pod mới, dần tăng Pod mới và giảm Pod cũ; readiness probe giúp quyết định khi nào Pod mới sẵn sàng.

Nếu image mới lỗi hoặc probe không đạt, xem sự kiện, trạng thái rollout và log trước khi quyết định quay lui:

~~~bash
kubectl -n demo-k8s describe deployment web-demo
kubectl -n demo-k8s rollout undo deployment/web-demo
kubectl -n demo-k8s rollout status deployment/web-demo
~~~

Rollback đưa mẫu Pod về một revision trước đó nếu lịch sử còn sẵn; **không hoàn tác** dữ liệu đã ghi hoặc các migration của ứng dụng. Khi triển khai hệ thống thật, cần chiến lược tương thích phiên bản dữ liệu, graceful shutdown, health check và kiểm tra hiệu năng, không chỉ dựa vào thông báo rollout thành công.

### 7.3. Autoscaling thay cho scale thủ công

**Horizontal Pod Autoscaler (HPA)** có thể thay đổi số replica theo chỉ số được cấu hình, chẳng hạn CPU sử dụng so với CPU requests. Ví dụ minh họa:

~~~bash
kubectl -n demo-k8s autoscale deployment web-demo \
  --cpu-percent=70 --min=3 --max=10
kubectl -n demo-k8s get hpa
~~~

HPA phụ thuộc vào nguồn metrics hoạt động, thường là Metrics Server với CPU/memory metrics; các metric nâng cao cần thêm adapter hoặc giải pháp tương ứng. NGINX demo có thể không tạo đủ tải để HPA tăng replica. Khi HPA quản lý số bản sao, việc đặt đồng thời `replicas` cố định trong một luồng áp dụng cấu hình liên tục có thể gây tranh chấp về giá trị mong muốn. Cần xác định rõ thành phần nào sở hữu việc scale.

## 8. Khi nào tự phục hồi vẫn chưa đủ?

Kubernetes giúp khôi phục phần **hạ tầng chạy ứng dụng**, nhưng độ sẵn sàng cuối cùng còn phụ thuộc thiết kế dịch vụ.

**Dữ liệu và trạng thái.** Nếu mỗi Pod ghi file vào lớp filesystem tạm của container, dữ liệu có thể biến mất khi container hoặc Pod bị thay thế. Volume có thể giúp lưu trữ theo vòng đời phù hợp, nhưng một PersistentVolume không tự biến thành kho dữ liệu đồng bộ cho nhiều bản sao. Ứng dụng stateful như database, message broker cần chiến lược sao chép dữ liệu, nhất quán, backup/restore và thường dùng StatefulSet cùng lưu trữ phù hợp.

**Phiên người dùng.** Nếu trạng thái đăng nhập chỉ nằm trong bộ nhớ của một Pod, yêu cầu tiếp theo có thể đi sang Pod khác và mất phiên. Cân nhắc session store dùng chung, token phù hợp hoặc cơ chế đồng bộ trạng thái, thay vì giả định Service luôn đưa một người dùng về cùng Pod.

**Phụ thuộc chung.** Ba replica API cùng gọi một database duy nhất không làm database đó trở nên sẵn sàng cao. Phải kiểm tra từng điểm lỗi chung: DNS, mạng, chứng chỉ, lưu trữ, database, gateway và chính cluster control plane.

**Triển khai an toàn.** Readiness probe giúp tránh chuyển yêu cầu đến Pod chưa sẵn sàng; liveness probe chỉ nên kiểm tra điều kiện có thể giải quyết bằng restart. Đối với startup chậm, cân nhắc startup probe. Cấu hình `terminationGracePeriodSeconds`, tín hiệu dừng, connection draining và PodDisruptionBudget có thể giúp giảm gián đoạn trong bảo trì, nhưng không loại bỏ mọi gián đoạn.

**Tài nguyên và bảo mật.** Requests/limits cần dựa trên đo đạc; để quá thấp có thể gây nghẽn hoặc OOM, quá cao khiến scheduler không tìm được chỗ. Sử dụng ServiceAccount và RBAC với quyền tối thiểu; đặt cấu hình qua ConfigMap, dữ liệu nhạy cảm qua Secret và có cơ chế quản lý bí mật phù hợp. Không nên dựa vào số replica để thay thế giám sát, nhật ký và cảnh báo.

## 9. Khắc phục sự cố theo từng lớp

Khi workload không đạt trạng thái mong muốn, kiểm tra theo tuyến **Deployment → ReplicaSet → Pod → Node → Service → EndpointSlice → ứng dụng**. Cách này giúp xác định thành phần chịu trách nhiệm trước khi thay đổi cấu hình.

| Dấu hiệu | Câu hỏi chẩn đoán | Lệnh bắt đầu |
| --- | --- | --- |
| Deployment `READY` thấp hơn mong muốn | Pod đã được tạo chưa, controller báo sự kiện gì? | `kubectl -n demo-k8s describe deployment web-demo` |
| Pod `Pending` | Node có đủ requests, có vướng taint hoặc ràng buộc topology không? | `kubectl -n demo-k8s describe pod POD_NAME` |
| `ImagePullBackOff` | Image/tag có tồn tại và node có quyền kéo image không? | `kubectl -n demo-k8s describe pod POD_NAME` |
| `CrashLoopBackOff` | Tiến trình khởi động thất bại hay liveness probe restart container? | `kubectl -n demo-k8s logs POD_NAME --previous` |
| Pod `Running` nhưng `0/1 Ready` | Readiness probe có đúng đường dẫn, cổng và thời gian khởi động không? | `kubectl -n demo-k8s describe pod POD_NAME` |
| Truy cập Service không được | Selector và nhãn Pod có trùng? Có endpoint ready không? | `kubectl -n demo-k8s describe service web-demo` |
| HPA không tăng replica | Có metrics, requests và điều kiện scale phù hợp không? | `kubectl -n demo-k8s describe hpa` |

Một số lệnh bổ sung:

~~~bash
kubectl -n demo-k8s get pods -o wide
kubectl -n demo-k8s get events --sort-by=.lastTimestamp
kubectl -n demo-k8s logs deployment/web-demo --all-containers=true --tail=50
kubectl -n demo-k8s get endpointslices -l kubernetes.io/service-name=web-demo
kubectl get nodes -o wide
~~~

Các lệnh `logs deployment/...` có thể chọn một Pod đại diện. Nếu cần điều tra lỗi không đồng đều giữa các replica, hãy lấy tên từng Pod và xem log riêng, đồng thời kiểm tra labels, phiên bản image và node nơi Pod chạy. `kubectl describe` thường cho biết sự kiện scheduling/probe; `kubectl logs --previous` đặc biệt có ích khi container vừa restart.

## 10. Đối chiếu từ Docker đơn lẻ sang Kubernetes

| Khi chạy một container | Khi triển khai với Kubernetes |
| --- | --- |
| `docker run IMAGE` | Khai báo container trong mẫu Pod của Deployment, rồi `kubectl apply`. |
| Tự chạy lại tiến trình bằng script hoặc restart policy | Kubelet xử lý restart container; Deployment/ReplicaSet duy trì số lượng Pod. |
| Tự mở thêm container để phục vụ tải | Tăng `replicas` hoặc dùng HPA khi có nguồn metrics. |
| Ghi IP/port của một container | Dùng Service với selector và DNS ổn định trong cluster. |
| Chọn máy chạy bằng tay | Scheduler chọn node theo tài nguyên và ràng buộc đã khai báo. |
| Thay image bằng stop/start | Deployment thực hiện rollout và có lịch sử revision để rollback. |
| Đọc log trực tiếp trên máy | Dùng `kubectl logs` và hệ thống thu thập log tập trung khi vận hành ở quy mô lớn. |
| Mount thư mục/volume trực tiếp | Sử dụng volume, PVC/PV và lớp lưu trữ phù hợp với vòng đời dữ liệu. |

Sự chuyển đổi quan trọng là từ **quản lý từng container cụ thể** sang **mô tả dịch vụ phải tồn tại như thế nào**. Kubernetes lo phối hợp tài nguyên và vòng đời; đội phát triển vẫn chịu trách nhiệm về tính đúng đắn của ứng dụng, kiến trúc dữ liệu và quy trình vận hành.

## 11. Bài tập củng cố

1. **Đọc trạng thái:** triển khai manifest ở phần 5, ghi lại số Pod ready, tên node của từng Pod và địa chỉ ClusterIP. Giải thích vì sao `replicas: 3` không đủ để kết luận có ba máy đang phục vụ.
2. **Quan sát self-healing:** xóa một Pod và theo dõi Pod thay thế. So sánh tên, IP và node trước/sau. Xác định thành phần nào duy trì số replica.
3. **Kiểm tra Service:** đổi `selector` của Service sang nhãn không có Pod nào khớp, quan sát EndpointSlice và thử kết nối, sau đó phục hồi selector. Giải thích vì sao Pod vẫn `Running` nhưng Service không đến được ứng dụng.
4. **Thực hành rollout:** cập nhật image, xem `rollout history` và rollback. Mô tả vai trò readiness probe đối với việc đưa Pod mới vào phục vụ.
5. **Thiết kế tình huống:** giả sử API có bốn replica trên hai node nhưng dùng chung một database duy nhất. Liệt kê các tình huống lỗi mà nhiều replica API xử lý được và những tình huống vẫn gây gián đoạn toàn bộ ứng dụng.

Khi hoàn tất bài thực hành và không cần giữ tài nguyên nữa, có thể dọn dẹp namespace thử nghiệm:

~~~bash
kubectl delete namespace demo-k8s
~~~

Chỉ chạy lệnh trên sau khi xác nhận namespace `demo-k8s` là môi trường thử nghiệm do bạn tạo, vì thao tác xóa **toàn bộ tài nguyên thuộc namespace đó**.

## Ghi nhớ

Một container giải quyết bài toán **đóng gói và chạy ứng dụng**. Kubernetes bổ sung mô hình **trạng thái mong muốn** để vận hành nhiều bản sao trên nhiều node. **Pod** là đơn vị triển khai, **Deployment/ReplicaSet** duy trì và cập nhật các replica, **scheduler** chọn nơi chạy, còn **Service** mang đến điểm truy cập ổn định đến các Pod phù hợp. Muốn thực sự có khả năng chịu lỗi, cần quan tâm vị trí replica, readiness, tài nguyên, kết nối mạng, lưu trữ và các phụ thuộc chung. Số lượng Pod là điểm khởi đầu của độ sẵn sàng, không phải một cam kết tự động về độ sẵn sàng.
