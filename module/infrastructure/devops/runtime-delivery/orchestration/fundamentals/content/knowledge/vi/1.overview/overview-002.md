# Từ chạy container trên một máy đến vận hành ứng dụng trên nhiều máy

## Bối cảnh: container giải quyết được gì?

Container đóng gói ứng dụng cùng các thư viện và cấu hình cần thiết để ứng dụng chạy nhất quán trên những môi trường tương thích. Nhờ vậy, nhóm phát triển có thể xây dựng image một lần rồi chạy image đó trên máy cá nhân, máy kiểm thử hoặc máy chủ. Runtime như containerd, CRI-O hay Docker chịu trách nhiệm tạo và quản lý container trên một máy.

Khi ứng dụng còn nhỏ, một máy chủ có thể chạy nhiều container: một container cho giao diện web, một container cho API, một container cho cơ sở dữ liệu và một số container cho tác vụ nền. Công cụ như Docker Compose giúp khai báo các container, mạng và volume có liên quan trong cùng một ứng dụng. Người vận hành vẫn có thể quan sát và kiểm soát phần lớn hệ thống từ một máy.

Tuy nhiên, container chỉ giải quyết việc đóng gói và thực thi tiến trình. Nó không tự quyết định ứng dụng nên chạy trên máy nào, làm sao thay thế container khi máy chủ hỏng, cách phân phối lưu lượng giữa nhiều bản sao, hay cách phối hợp cập nhật một ứng dụng trải trên nhiều máy. Khi cần vận hành nhiều máy như một hệ thống thống nhất, bài toán chuyển từ quản lý container riêng lẻ sang điều phối workload.

Trong chương **Tổng quan** của module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học tìm hiểu cách điều phối container qua trạng thái mong muốn, scheduling, discovery, lưu trữ và vòng đời workload trên cluster. Các khái niệm phổ biến của Kubernetes được dùng làm mô hình tham chiếu để giải thích rollout, tự phục hồi, autoscaling, phân quyền và chẩn đoán sự cố.

## Giới hạn của cách chạy container trên một máy

Giả sử một máy chủ chạy ba container: web, API và database. Người vận hành có thể khởi động chúng theo thứ tự, nối chúng vào một mạng riêng và gắn volume cho database. Mô hình này đơn giản, nhưng các tài nguyên và điểm lỗi đều tập trung trên cùng máy chủ.

| Khía cạnh | Khi chạy trên một máy | Khi ứng dụng phát triển |
| --- | --- | --- |
| Tài nguyên | Các container chia sẻ CPU, RAM, đĩa và mạng của máy chủ | Máy có thể hết tài nguyên dù các máy khác còn dư |
| Khả năng sẵn sàng | Máy chủ là một điểm lỗi lớn | Hỏng máy có thể làm toàn bộ ứng dụng ngừng hoạt động |
| Triển khai | Người vận hành thường cập nhật container trực tiếp | Cần cập nhật nhiều bản sao mà vẫn giữ dịch vụ hoạt động |
| Mở rộng | Tăng tài nguyên máy hoặc tăng số container trên máy đó | Cần phân bố bản sao qua nhiều máy và cân bằng tải |
| Kết nối | Tên container và cổng thường được cấu hình trong phạm vi máy hoặc mạng Compose | Địa chỉ của container có thể thay đổi khi workload được tạo lại hoặc chuyển máy |
| Lưu trữ | Volume thường gắn với máy chủ cụ thể | Dữ liệu cần được cung cấp an toàn cho workload chạy trên các node khác nhau |
| Khôi phục | Script hoặc người vận hành khởi động lại container và máy | Hệ thống cần phát hiện sai lệch, chọn nơi chạy lại và theo dõi trạng thái phục hồi |

Có thể tăng sức mạnh của một máy bằng cách nâng CPU, RAM hoặc dung lượng lưu trữ. Cách mở rộng này được gọi là mở rộng theo chiều dọc. Nhưng máy vật lý vẫn có giới hạn, và việc nâng cấp thường cần cửa sổ bảo trì. Một hướng khác là chạy nhiều bản sao ứng dụng trên nhiều máy, tức mở rộng theo chiều ngang. Hướng này tăng khả năng phân tải và giảm phụ thuộc vào một máy, nhưng tạo ra các vấn đề phối hợp mới.

Ví dụ, nếu có bốn máy chủ, người vận hành phải biết máy nào còn đủ tài nguyên, đặt container ở đâu, cấp địa chỉ để các thành phần tìm thấy nhau, và xử lý trường hợp một máy biến mất. Nếu cập nhật thủ công từng máy, các phiên bản có thể không đồng nhất. Nếu tăng số bản sao mà không có cơ chế phân phối lưu lượng, một số bản sao có thể nhận quá nhiều yêu cầu trong khi những bản sao khác nhàn rỗi.

## Cluster và bộ điều phối

Cluster là một nhóm máy được quản lý như một môi trường chạy workload chung. Mỗi máy tham gia cluster thường được gọi là node. Node có thể là máy vật lý hoặc máy ảo. Bộ điều phối cung cấp một lớp quản lý ở cấp cluster: người vận hành mô tả workload cần có, còn hệ thống quyết định cách triển khai và duy trì workload trên các node.

Trong Kubernetes, node thường được chia thành hai vai trò logic:

- **Control plane** tiếp nhận yêu cầu, lưu trạng thái cluster, lập lịch và điều khiển các vòng lặp quản lý.
- **Worker node** cung cấp CPU, RAM, mạng và lưu trữ để chạy Pod. Kubelet trên mỗi node theo dõi các Pod được giao cho node đó và phối hợp với container runtime để thực thi chúng.

Các thành phần chính của control plane có trách nhiệm khác nhau. API server là cổng giao tiếp của Kubernetes; các client và thành phần hệ thống gửi yêu cầu qua API này. etcd lưu dữ liệu trạng thái của cluster. Scheduler chọn node phù hợp cho Pod chưa được gán node. Controller manager chạy các controller để so sánh trạng thái hiện tại với trạng thái mong muốn và thực hiện điều chỉnh. Trên worker node, kubelet làm việc với container runtime thông qua Container Runtime Interface (CRI). Plugin mạng thường triển khai kết nối Pod qua CNI; hệ thống lưu trữ có thể tích hợp qua CSI.

~~~mermaid
flowchart TB
    Operator[Người vận hành hoặc CI/CD] --> API[API server]
    API <--> Store[(etcd: trạng thái cluster)]
    API --> Scheduler[Scheduler]
    API --> Controllers[Các controller]
    Scheduler --> API
    Controllers --> API
    API --> Kubelet[Kubelet trên worker node]
    Kubelet --> Runtime[Container runtime]
    Runtime --> Pods[Pod và container]
    Client[Client trong cluster] --> Service[Service / DNS]
    Service --> Pods
~~~

Sơ đồ thể hiện luồng khái niệm. Một cluster thực tế có thể có nhiều worker node và nhiều bản sao workload. Các thành phần mạng và lưu trữ được triển khai qua plugin hoặc dịch vụ tích hợp, vì vậy chi tiết đường đi của gói tin và dữ liệu phụ thuộc vào cấu hình cluster.

Bộ điều phối không làm cho các máy vật lý biến mất. Nó cung cấp một giao diện quản lý thống nhất để người vận hành làm việc ở cấp workload và cluster thay vì phải tự đăng nhập, chọn máy và khởi chạy từng container.

## Trạng thái mong muốn và cơ chế reconciliation

Ý tưởng trung tâm của Kubernetes là khai báo trạng thái mong muốn. Thay vì ra lệnh khởi động chính xác từng container trên từng máy, người vận hành mô tả kết quả cần đạt, chẳng hạn: ứng dụng web phải có ba bản sao, dùng image phiên bản cụ thể và công khai một cổng dịch vụ.

Controller liên tục quan sát trạng thái hiện tại rồi so sánh với trạng thái mong muốn. Nếu mong muốn có ba Pod nhưng hiện chỉ có hai Pod, controller tìm cách tạo thêm một Pod. Nếu một Pod bị xóa hoặc node gặp sự cố, các controller liên quan phối hợp để workload được khôi phục theo chính sách đã khai báo. Chu trình lặp lại này gọi là **reconciliation**.

Cách tiếp cận khai báo có một số lợi ích:

- Cấu hình mô tả kết quả cần đạt, có thể lưu trong hệ thống quản lý phiên bản và rà soát trước khi áp dụng.
- Bộ điều phối tự xử lý nhiều thay đổi phát sinh trong quá trình vận hành.
- Trạng thái mong muốn trở thành căn cứ để phát hiện và sửa sai lệch.
- Việc áp dụng cùng một cấu hình qua các môi trường giúp giảm khác biệt do thao tác thủ công.

Ví dụ dưới đây khai báo một Deployment gồm ba bản sao ứng dụng web và một Service để các thành phần khác truy cập ứng dụng bằng tên ổn định. Tên image, cổng và đường dẫn health check cần được thay bằng giá trị phù hợp với ứng dụng thực tế.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: registry.example.com/team/web:v1.0.0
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
          readinessProbe:
            httpGet:
              path: /ready
              port: http
          livenessProbe:
            httpGet:
              path: /live
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Deployment quản lý ReplicaSet, còn ReplicaSet đảm bảo số Pod phù hợp với số bản sao đã khai báo. Service chọn các Pod có nhãn phù hợp và cung cấp một điểm truy cập ổn định. Khi Pod bị thay thế, địa chỉ Pod có thể đổi nhưng client vẫn dùng tên Service. Cơ chế này giúp tách cách client tìm dịch vụ khỏi vị trí cụ thể của container.

## Scheduling: chọn node để chạy workload

Khi một Pod cần được tạo, scheduler đánh giá các node trong cluster và chọn node đáp ứng các điều kiện. Quyết định này có thể dựa trên tài nguyên còn khả dụng, yêu cầu CPU và bộ nhớ, nhãn node, quy tắc affinity hoặc anti-affinity, taint và toleration, cùng các ràng buộc khác.

Hai trường **requests** và **limits** trong manifest có ý nghĩa khác nhau. **requests** mô tả lượng tài nguyên mà scheduler dùng khi đánh giá khả năng đặt Pod lên node. **limits** đặt giới hạn sử dụng tài nguyên ở cấp container theo cơ chế của Kubernetes và runtime. Nếu khai báo requests quá thấp, node có thể bị đặt quá nhiều workload. Nếu khai báo quá cao, Pod có thể ở trạng thái Pending dù cluster vẫn còn tài nguyên chưa được yêu cầu. Giới hạn CPU có thể khiến tiến trình bị throttling; vượt giới hạn bộ nhớ có thể dẫn đến container bị kết thúc do OOM.

Scheduler không tự tạo thêm năng lực tính toán. Nếu không node nào thỏa điều kiện, Pod có thể tiếp tục ở trạng thái Pending. Người vận hành cần kiểm tra sự kiện của Pod, tài nguyên node và các ràng buộc scheduling để tìm nguyên nhân. Cluster chỉ có thể đặt lại workload khi còn node phù hợp và chính sách cho phép.

Số lượng bản sao cũng không tự đảm bảo tính sẵn sàng cao. Nếu cả ba Pod đều nằm trên cùng một node, sự cố của node đó vẫn có thể làm cả ba bản sao ngừng hoạt động. Có thể dùng topology spread constraints hoặc anti-affinity để phân tán Pod theo node hay vùng lỗi. Việc thiết kế nhiều bản sao cần kết hợp với năng lực thực tế, cân bằng tải và khả năng chịu lỗi của chính ứng dụng.

## Service discovery và giao tiếp giữa các thành phần

Pod là đơn vị triển khai có vòng đời tương đối ngắn. Khi Pod được tạo lại, địa chỉ IP của nó có thể thay đổi. Vì vậy, ứng dụng không nên phụ thuộc vào địa chỉ IP cố định của từng Pod.

Trong Kubernetes, Service cung cấp một địa chỉ và tên ổn định cho một nhóm Pod được chọn bằng label selector. DNS trong cluster cho phép thành phần gọi dịch vụ bằng tên như **web** hoặc **web.namespace.svc.cluster.local**. EndpointSlice phản ánh các endpoint đang được Service sử dụng. Khi Pod không còn sẵn sàng, endpoint tương ứng có thể được loại khỏi tập đích nhận lưu lượng.

Service kiểu ClusterIP thường dùng cho giao tiếp nội bộ cluster. NodePort hoặc LoadBalancer có thể cung cấp đường truy cập từ bên ngoài tùy môi trường. Ingress hoặc Gateway API cung cấp lớp định tuyến HTTP/HTTPS, chẳng hạn định tuyến theo hostname hoặc đường dẫn. Các cơ chế này giải quyết việc tìm và truy cập dịch vụ; chúng không thay thế việc thiết kế timeout, retry, giới hạn kết nối và xử lý lỗi trong ứng dụng.

## Lưu trữ: phân biệt workload không trạng thái và có trạng thái

Container thường được xem là có thể thay thế: khi container bị xóa, hệ thống có thể tạo container mới từ image. Dữ liệu ghi trong filesystem của container có thể mất khi container bị thay thế. Vì vậy, dữ liệu cần tồn tại lâu dài phải được lưu ở nơi có vòng đời độc lập với container.

Trong Kubernetes, volume gắn với Pod cung cấp không gian lưu trữ cho container. PersistentVolume (PV) đại diện cho tài nguyên lưu trữ, PersistentVolumeClaim (PVC) là yêu cầu lưu trữ của workload, còn StorageClass mô tả cách cấp phát động. CSI cho phép tích hợp các hệ thống lưu trữ khác nhau. Khả năng gắn volume, chế độ truy cập và hiệu năng phụ thuộc vào storage provider và cấu hình cluster.

Ứng dụng không trạng thái như web frontend thường dễ nhân bản hơn vì mỗi Pod có thể xử lý yêu cầu độc lập. Cơ sở dữ liệu, hàng đợi và hệ thống giữ trạng thái cần thiết kế riêng về lưu trữ, định danh, sao lưu, phục hồi và nhất quán dữ liệu. StatefulSet hỗ trợ định danh mạng và thứ tự triển khai ổn định cho một số workload có trạng thái, nhưng bản thân StatefulSet không tự cung cấp cơ chế sao chép dữ liệu hay đảm bảo an toàn dữ liệu. Người vận hành vẫn phải cấu hình replication, backup và quy trình khôi phục phù hợp với công nghệ dữ liệu đang dùng.

## Vòng đời workload: triển khai, tự phục hồi và kết thúc an toàn

Workload là cách khai báo một nhóm Pod phục vụ một mục đích. Kubernetes có nhiều loại workload controller:

- **Deployment** phù hợp với ứng dụng không trạng thái và hỗ trợ cập nhật phiên bản theo chiến lược rollout.
- **StatefulSet** dành cho workload cần định danh ổn định hoặc thứ tự triển khai nhất định.
- **DaemonSet** đảm bảo một Pod được chạy trên các node phù hợp, thường dùng cho agent giám sát hoặc thành phần mạng.
- **Job** chạy tác vụ đến khi hoàn tất; **CronJob** tạo Job theo lịch.

Khi cập nhật image hoặc cấu hình của Deployment, controller tạo ReplicaSet mới và thay thế Pod theo chiến lược rollout. Với **RollingUpdate**, hệ thống có thể tạo Pod mới và loại dần Pod cũ theo các giới hạn như **maxSurge** và **maxUnavailable**. Readiness probe cho biết container đã sẵn sàng nhận lưu lượng hay chưa. Liveness probe giúp kubelet phát hiện container không còn hoạt động đúng và khởi động lại container khi probe thất bại theo ngưỡng cấu hình. Startup probe hữu ích với ứng dụng cần thời gian khởi động dài, tránh để các probe khác kết luận quá sớm rằng ứng dụng bị lỗi.

Khi kết thúc Pod, ứng dụng có thể nhận tín hiệu dừng và có một khoảng thời gian để hoàn tất yêu cầu đang xử lý, đóng kết nối hoặc ghi dữ liệu. Ứng dụng cần xử lý graceful shutdown phù hợp với **terminationGracePeriodSeconds**. Nếu tiến trình không dừng trong thời gian cho phép, container có thể bị buộc kết thúc.

Tự phục hồi có nghĩa là bộ điều phối có thể tạo lại Pod hoặc container để đưa số lượng và trạng thái workload về gần trạng thái mong muốn. Điều này không sửa được lỗi logic trong image, dữ liệu đã hỏng, cấu hình sai hoặc phụ thuộc bên ngoài đang ngừng hoạt động. Nếu một phiên bản lỗi được khai báo là trạng thái mong muốn, controller vẫn có thể tiếp tục tạo các Pod chạy phiên bản lỗi đó. Vì vậy, rollout cần health check, quan sát sau triển khai và quy trình rollback.

## Autoscaling và quản lý năng lực

Khi lượng yêu cầu thay đổi, số bản sao workload có thể cần tăng hoặc giảm. Horizontal Pod Autoscaler (HPA) điều chỉnh số replica dựa trên các chỉ số được cấu hình, thường là mức sử dụng CPU hoặc bộ nhớ so với requests, hoặc metric tùy chỉnh. Cluster Autoscaler trong môi trường hỗ trợ có thể điều chỉnh số node để đáp ứng Pod đang chờ hoặc node sử dụng thấp.

Autoscaling cần được thiết kế dựa trên hành vi thực tế của ứng dụng. Nếu ứng dụng không xử lý được thêm yêu cầu do database đã quá tải, tăng số Pod API có thể làm database chịu tải lớn hơn. Nếu requests không phản ánh đúng nhu cầu, HPA có thể phản ứng sai. Nếu thời gian khởi động Pod dài, hệ thống có thể không đáp ứng kịp đợt tăng tải đột ngột. Cần theo dõi cả tầng ứng dụng, dịch vụ phụ thuộc và cluster để chọn ngưỡng, giới hạn và tốc độ scale hợp lý.

## Phân quyền và bảo vệ cluster

Khi nhiều nhóm cùng sử dụng cluster, quyền truy cập cần được kiểm soát. Kubernetes RBAC gắn vai trò với người dùng, nhóm hoặc ServiceAccount để giới hạn hành động được phép trên tài nguyên. Namespace giúp tổ chức tài nguyên theo nhóm hoặc môi trường, nhưng không nên được xem là ranh giới bảo mật hoàn chỉnh nếu thiếu chính sách bổ sung.

Một số nguyên tắc cơ bản gồm cấp quyền tối thiểu cần thiết, dùng ServiceAccount riêng cho workload, quản lý Secret qua cơ chế bảo vệ phù hợp, giới hạn giao tiếp mạng bằng NetworkPolicy khi plugin mạng hỗ trợ, và chỉ triển khai image từ nguồn đáng tin cậy. Trong manifest, trường data của Secret sử dụng Base64 để biểu diễn giá trị; Base64 không phải biện pháp bảo mật. Cần cấu hình mã hóa dữ liệu lưu trữ, kiểm soát quyền đọc Secret và tránh đưa thông tin nhạy cảm vào hệ thống quản lý mã nguồn.

## Quan sát và chẩn đoán sự cố

Điều phối cung cấp trạng thái và sự kiện giúp người vận hành tìm nguyên nhân, nhưng không loại bỏ nhu cầu quan sát hệ thống. Một quy trình chẩn đoán thường đi từ phạm vi rộng đến thành phần cụ thể:

1. Xác định namespace, workload và thời điểm bắt đầu sự cố.
2. Kiểm tra trạng thái Pod, node và số bản sao thực tế so với mong muốn.
3. Đọc event và mô tả Pod để tìm lỗi scheduling, tải image, mount volume hoặc probe.
4. Kiểm tra log của container hiện tại; nếu container vừa khởi động lại, xem log của lần chạy trước.
5. Kiểm tra Service, EndpointSlice và DNS nếu Pod chạy nhưng client không truy cập được.
6. Đối chiếu metric CPU, bộ nhớ, lưu lượng, độ trễ và lỗi của ứng dụng cùng các dịch vụ phụ thuộc.

Các lệnh thường dùng trong Kubernetes gồm:

~~~bash
kubectl get nodes
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl logs <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous
kubectl get services,endpointslices -n <namespace>
kubectl top pods -n <namespace>
~~~

Ví dụ, Pod ở trạng thái **Pending** thường cần kiểm tra event và điều kiện scheduling; **ImagePullBackOff** hướng sự chú ý đến tên image, registry hoặc thông tin xác thực; **CrashLoopBackOff** cho biết container liên tục thoát và cần kiểm tra log, cấu hình cùng probe; Pod **Running** nhưng ứng dụng không truy cập được thì cần kiểm tra readiness, Service selector, EndpointSlice, DNS và đường mạng. Tên trạng thái chỉ là dấu hiệu ban đầu, không tự xác định nguyên nhân gốc.

## Hình dung quá trình chuyển đổi qua một ví dụ

Một nhóm đang chạy ứng dụng gồm web, API và database bằng Docker Compose trên một máy. Khi số người dùng tăng, nhóm cần chạy nhiều bản sao API trên ba máy chủ và cập nhật phiên bản mà không dừng toàn bộ dịch vụ.

Trước hết, nhóm đóng gói từng thành phần thành image có phiên bản rõ ràng và đưa image lên registry. Nhóm xác định thành phần nào không trạng thái, thành phần nào giữ dữ liệu, đồng thời tách dữ liệu bền vững khỏi filesystem của container. Tiếp theo, nhóm chuẩn bị cluster gồm control plane và các worker node, cấu hình mạng, lưu trữ, quyền truy cập và cơ chế quan sát.

Nhóm khai báo API dưới dạng Deployment với số replica mong muốn, requests/limits và probe phù hợp. Service tạo địa chỉ ổn định để web hoặc các client khác gọi API. Scheduler chọn node có đủ tài nguyên; controller duy trì số Pod; kubelet trên từng node yêu cầu runtime chạy container. Khi triển khai image mới, Deployment thực hiện rollout theo chiến lược đã khai báo. Nếu một Pod không sẵn sàng, nó không được đưa vào tập endpoint nhận lưu lượng. Khi node gặp sự cố, workload có thể được lập lịch lại trên node khác nếu cluster còn đủ năng lực và các ràng buộc cho phép.

Database cần được xử lý riêng. Nhóm chọn giải pháp lưu trữ có độ bền phù hợp, thiết lập backup và kiểm thử phục hồi. Nếu database được triển khai trong cluster, nhóm phải hiểu rõ yêu cầu về volume, định danh, replication và nhất quán trước khi chuyển dữ liệu. Chuyển một container database từ máy cũ sang Pod mới mà không có kế hoạch dữ liệu có thể gây mất dữ liệu hoặc gián đoạn dịch vụ.

Sau khi vận hành, nhóm theo dõi tỷ lệ lỗi, độ trễ, mức sử dụng tài nguyên, số lần restart và trạng thái rollout. Khi tải tăng, HPA có thể tăng replica API; nếu cluster thiếu node, cơ chế mở rộng node có thể bổ sung năng lực. Nhóm tiếp tục kiểm tra xem database, cache và các phụ thuộc có chịu được tải tăng thêm hay không.

## Những điều cần nhớ khi vận hành nhiều máy

- Container giúp đóng gói và chạy ứng dụng nhất quán; bộ điều phối quản lý workload trên một nhóm node.
- Cluster cung cấp tài nguyên dùng chung, nhưng scheduling vẫn phụ thuộc vào tài nguyên, ràng buộc và tình trạng node thực tế.
- Trạng thái mong muốn cùng reconciliation giúp hệ thống duy trì số bản sao và cấu hình đã khai báo.
- Service và DNS tách định danh dịch vụ khỏi địa chỉ thay đổi của Pod.
- Workload không trạng thái thường dễ nhân bản; dữ liệu bền vững cần thiết kế lưu trữ, backup và phục hồi riêng.
- Rollout, probe và autoscaling hỗ trợ vận hành liên tục, nhưng cần cấu hình đúng và quan sát kết quả.
- Tự phục hồi của bộ điều phối không thay thế khả năng chịu lỗi, bảo vệ dữ liệu và xử lý lỗi bên trong ứng dụng.

Khi chuyển từ một máy sang cluster, trọng tâm vận hành thay đổi: nhóm không còn quản lý từng container như một đơn vị độc lập mà mô tả workload, chính sách và trạng thái cần duy trì. Hiểu rõ cách cluster lập lịch, tìm dịch vụ, cấp lưu trữ và điều khiển vòng đời là nền tảng để triển khai ứng dụng nhiều máy một cách có kiểm soát.
