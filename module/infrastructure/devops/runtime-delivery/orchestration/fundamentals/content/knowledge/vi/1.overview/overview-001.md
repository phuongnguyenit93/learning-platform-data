# Điều phối ứng dụng (orchestration) là gì và giải quyết vấn đề nào

## 1. Khái niệm điều phối ứng dụng

Điều phối ứng dụng (*application orchestration*) là việc tự động hóa và phối hợp các hoạt động cần thiết để triển khai, vận hành và duy trì một ứng dụng gồm nhiều thành phần trên một hoặc nhiều máy tính. Những hoạt động này có thể bao gồm phân bổ workload lên máy phù hợp, giữ đủ số bản chạy, khôi phục khi thành phần gặp lỗi, kết nối các dịch vụ, gắn lưu trữ, cập nhật phiên bản và điều chỉnh tài nguyên theo nhu cầu.

Trong module này, orchestration được xem xét chủ yếu ở phạm vi điều phối container trên một cluster, với Kubernetes là nền tảng tham chiếu. Một cluster tập hợp nhiều máy (gọi là *node*) để chạy các workload. Nền tảng điều phối cung cấp một cách khai báo trạng thái hệ thống mong muốn và liên tục phối hợp các thành phần để đưa trạng thái thực tế tiến gần trạng thái đó.

Ví dụ, một dịch vụ xử lý đơn hàng cần ba bản chạy API để phục vụ yêu cầu, hai bản chạy worker để xử lý tác vụ nền và một cơ sở dữ liệu có dữ liệu lưu bền vững. Khi triển khai trên nhiều node, người vận hành phải giải quyết đồng thời các câu hỏi: đặt từng workload ở đâu, làm sao để luôn có đủ bản chạy, người dùng tìm thấy API bằng cách nào, dữ liệu nằm ở đâu, và hệ thống phản ứng ra sao khi một node hoặc container gặp lỗi. Orchestration cung cấp cơ chế để quản lý những câu hỏi này như một hệ thống thống nhất.

## 2. Vì sao chỉ có container là chưa đủ?

Container đóng gói ứng dụng cùng các thành phần phụ thuộc để ứng dụng có thể chạy nhất quán giữa các môi trường. Một container runtime có thể tạo, chạy và dừng container trên một máy. Tuy nhiên, khi ứng dụng phát triển thành nhiều dịch vụ và cần chạy trên nhiều máy, việc quản lý từng container riêng lẻ nhanh chóng trở nên khó khăn.

Giả sử một ứng dụng có nhiều bản API. Nếu một container dừng, ai sẽ phát hiện và tạo bản thay thế? Nếu máy đang chạy container bị mất kết nối, workload cần được bố trí lại ở đâu? Khi lưu lượng tăng, cần tăng số bản API hay tăng tài nguyên cho từng bản? Sau khi cập nhật phiên bản, làm thế nào để các bản mới lần lượt thay thế bản cũ mà dịch vụ vẫn có thể tiếp nhận yêu cầu? Nếu địa chỉ IP của một container thay đổi, các thành phần khác tìm nó bằng cách nào?

Những việc này đòi hỏi phối hợp giữa nhiều lớp: trạng thái ứng dụng, tài nguyên máy, mạng, lưu trữ, chính sách truy cập và quy trình cập nhật. Orchestration giải quyết phần điều phối ở cấp hệ thống, giúp người vận hành quản lý workload theo mục tiêu thay vì phải thao tác thủ công trên từng máy.

| Khi chưa có cơ chế điều phối phù hợp | Vấn đề phát sinh |
| --- | --- |
| Người vận hành tự chọn máy để chạy từng container | Khó tận dụng tài nguyên đồng đều; một máy có thể quá tải trong khi máy khác còn dư tài nguyên |
| Phải tự theo dõi số container đang chạy | Số bản chạy có thể thấp hơn nhu cầu hoặc khác với cấu hình dự kiến |
| Container hoặc node gặp lỗi | Dịch vụ có thể thiếu bản chạy trong thời gian dài nếu không có cơ chế phát hiện và khôi phục |
| Các container thay đổi địa chỉ khi được tạo lại | Thành phần gọi dịch vụ phải cập nhật địa chỉ thủ công hoặc phụ thuộc vào một cơ chế khám phá dịch vụ khác |
| Cập nhật nhiều bản chạy cùng lúc | Có nguy cơ gián đoạn dịch vụ hoặc khó quay lại phiên bản ổn định |
| Ứng dụng cần dữ liệu tồn tại qua lần tạo lại container | Dữ liệu có thể mất nếu chỉ lưu trong filesystem tạm của container |

## 3. Cốt lõi của orchestration: trạng thái mong muốn và đối soát liên tục

Một nguyên lý quan trọng của Kubernetes là **khai báo trạng thái mong muốn** (*desired state*). Người vận hành mô tả kết quả cần đạt, chẳng hạn ứng dụng `orders-api` phải có ba Pod đang sẵn sàng, sử dụng một phiên bản image cụ thể và yêu cầu một lượng CPU, bộ nhớ nhất định. Hệ thống lưu cấu hình đó dưới dạng tài nguyên API.

Trạng thái mong muốn khác với trạng thái thực tế (*actual state*). Trạng thái thực tế phản ánh những gì đang xảy ra trong cluster: có bao nhiêu Pod đã được tạo, Pod nào đang chạy, Pod nào chưa sẵn sàng và node nào còn khả năng nhận workload. Các controller liên tục quan sát hai trạng thái và thực hiện hành động để giảm khác biệt giữa chúng. Quá trình này thường được gọi là *reconciliation* (đối soát hoặc điều hòa trạng thái).

Ví dụ, cấu hình yêu cầu ba bản API. Nếu một Pod bị xóa, controller phát hiện số bản hiện có thấp hơn số mong muốn và tạo Pod thay thế. Nếu người vận hành đổi cấu hình thành năm bản, controller phối hợp tạo thêm Pod. Nếu đổi xuống hai bản, hệ thống giảm số bản chạy về mức mới.

```mermaid
flowchart TD
    A[Người vận hành khai báo trạng thái mong muốn] --> B[API server tiếp nhận và lưu tài nguyên]
    B --> C[Controller quan sát trạng thái mong muốn và thực tế]
    C --> D{Có khác biệt cần xử lý?}
    D -- Có --> E[Tạo, cập nhật hoặc loại bỏ workload]
    D -- Chưa --> C
    E --> F[Scheduler chọn node phù hợp cho Pod chưa được gán]
    F --> G[Kubelet trên node yêu cầu container runtime chạy container]
    G --> H[Trạng thái workload được cập nhật]
    H --> C
```

Sơ đồ mô tả luồng khái quát. Trong Kubernetes, API server là điểm tiếp nhận yêu cầu đối với tài nguyên cluster; controller thực hiện các vòng đối soát; scheduler chọn node cho Pod chưa được lập lịch; kubelet trên từng node phối hợp với container runtime để hiện thực hóa Pod. Các thành phần có thể hoạt động theo những vòng lặp riêng, nhưng cùng hướng tới trạng thái đã khai báo.

Mô hình này có hai hệ quả thực tế:

- Người vận hành mô tả mục tiêu và các ràng buộc; nền tảng quyết định các thao tác cụ thể để đạt mục tiêu.
- Hệ thống tiếp tục kiểm tra và điều chỉnh sau khi triển khai. Một lần tạo tài nguyên thành công không có nghĩa workload sẽ luôn ở trạng thái đúng; quá trình đối soát vẫn diễn ra khi có thay đổi hoặc sự cố.

Khai báo trạng thái mong muốn không có nghĩa nền tảng có thể bảo đảm mọi yêu cầu của ứng dụng. Ví dụ, controller có thể tạo lại Pod, nhưng không thể tự sửa một lỗi logic khiến chương trình liên tục thoát. Orchestration cung cấp cơ chế vận hành; chất lượng ứng dụng, thiết kế dữ liệu và năng lực hạ tầng vẫn cần được bảo đảm riêng.

## 4. Những bài toán chính mà orchestration giải quyết

### 4.1. Lập lịch và phân bổ workload

Trong cluster, một workload cần được đặt lên node có đủ tài nguyên và thỏa mãn các ràng buộc. Kubernetes gọi quá trình chọn node cho Pod là *scheduling*; thành phần thực hiện việc này là scheduler.

Scheduler xem xét các thông tin như CPU và bộ nhớ được yêu cầu, tài nguyên còn khả dụng, nhãn node, quy tắc affinity/anti-affinity, taint và toleration, cùng các ràng buộc topology nếu được khai báo. Sau khi chọn node phù hợp, scheduler gán Pod vào node đó. Kubelet trên node chịu trách nhiệm yêu cầu container runtime tạo và duy trì các container thuộc Pod.

Việc khai báo tài nguyên giúp scheduler có cơ sở lập lịch và giúp cluster tránh đặt quá nhiều workload lên một node. Tuy nhiên, giá trị `requests` và `limits` cần được chọn hợp lý. Khai báo requests quá cao có thể khiến Pod khó tìm được node; khai báo quá thấp có thể làm kế hoạch phân bổ không phản ánh nhu cầu thực tế. Scheduler cũng không thể tạo thêm năng lực tính toán nếu toàn cluster đã hết tài nguyên.

### 4.2. Duy trì số bản chạy và tự phục hồi

Một dịch vụ quan trọng thường cần nhiều bản chạy để tăng khả năng phục vụ và giảm phụ thuộc vào một tiến trình duy nhất. Với Kubernetes, Deployment quản lý các bản sao Pod thông qua ReplicaSet. Người vận hành có thể khai báo số replica mong muốn; controller sẽ tạo hoặc loại bỏ Pod để đưa số lượng thực tế về mức đó.

Khi container kết thúc bất thường, Pod bị xóa hoặc node được xác định là không còn hoạt động, các controller và cơ chế quản lý node phối hợp xử lý tình huống. Tùy loại workload và điều kiện cluster, Pod có thể được tạo lại hoặc thay thế trên node khác. Cần lưu ý rằng việc phát hiện node lỗi và khởi chạy bản thay thế cần thời gian; quá trình này không nhất thiết diễn ra tức thì.

Khả năng tự phục hồi có giới hạn. Kubernetes có thể khởi động lại hoặc tạo lại workload theo cấu hình, nhưng không tự khắc phục lỗi trong mã nguồn, lỗi cấu hình lặp lại, sự cố của dịch vụ phụ thuộc hay dữ liệu đã bị hỏng. Một Pod mới cũng không tự động khôi phục dữ liệu từng được lưu trong vùng lưu trữ tạm của Pod cũ.

### 4.3. Khám phá dịch vụ và phân phối lưu lượng

Pod có vòng đời linh hoạt: có thể được tạo, xóa hoặc thay thế, và địa chỉ IP của chúng có thể thay đổi. Vì vậy, các thành phần ứng dụng không nên phải ghi cứng địa chỉ của từng Pod.

Trong Kubernetes, Service cung cấp một điểm truy cập ổn định cho một nhóm Pod được chọn bằng label selector. Cơ chế DNS của cluster giúp các workload tìm Service bằng tên. Lưu lượng gửi đến Service được chuyển tới các endpoint phù hợp, thường là những Pod đang đủ điều kiện nhận traffic theo trạng thái sẵn sàng.

Service giúp tách cách gọi dịch vụ khỏi vòng đời của từng Pod. Khi một Pod được thay thế, danh sách endpoint có thể được cập nhật mà ứng dụng gọi dịch vụ vẫn sử dụng tên Service quen thuộc. Với lưu lượng từ bên ngoài cluster, có thể dùng thêm các cơ chế như Ingress hoặc Gateway tùy kiến trúc và thành phần được cài đặt.

### 4.4. Quản lý cấu hình và lưu trữ

Ứng dụng cần cấu hình như URL dịch vụ phụ thuộc, tham số chạy hoặc thông tin xác thực. Kubernetes cung cấp ConfigMap cho dữ liệu cấu hình không nhạy cảm và Secret cho dữ liệu nhạy cảm. Việc dùng các tài nguyên này giúp tách cấu hình khỏi image ứng dụng, nhưng Secret vẫn cần được bảo vệ bằng phân quyền, mã hóa và quy trình quản lý phù hợp.

Với dữ liệu cần tồn tại qua vòng đời Pod, ứng dụng cần một cơ chế lưu trữ bền vững. Kubernetes mô hình hóa yêu cầu lưu trữ qua PersistentVolumeClaim (PVC); PersistentVolume (PV) đại diện cho phần lưu trữ được cung cấp cho cluster, còn StorageClass có thể mô tả cách cấp phát lưu trữ động. Pod có thể gắn volume theo cấu hình và sử dụng nó trong container.

Lưu trữ bền vững giúp dữ liệu không phụ thuộc đơn thuần vào filesystem tạm của container. Tuy nhiên, orchestration không tự thay thế thiết kế sao lưu, phục hồi, sao chép dữ liệu hoặc bảo đảm tính nhất quán của cơ sở dữ liệu. Khả năng gắn volume còn phụ thuộc loại storage, vị trí, chế độ truy cập và topology của hạ tầng.

### 4.5. Cập nhật phiên bản và quản lý vòng đời workload

Khi phát hành phiên bản mới, đội vận hành cần thay thế các bản chạy cũ theo một trình tự có kiểm soát. Deployment hỗ trợ rolling update: tạo dần Pod theo phiên bản mới và thu hẹp số Pod phiên bản cũ theo chiến lược cập nhật đã cấu hình. Các thiết lập như `maxSurge`, `maxUnavailable` và readiness probe ảnh hưởng đến tốc độ cũng như mức độ sẵn sàng trong quá trình cập nhật.

Nếu phiên bản mới gây sự cố, người vận hành có thể đưa Deployment về một revision trước đó khi lịch sử rollout còn khả dụng. Rollback chỉ khôi phục cấu hình workload đã lưu; nó không tự đảo ngược thay đổi schema cơ sở dữ liệu, dữ liệu nghiệp vụ hoặc tác động bên ngoài do phiên bản mới tạo ra. Vì vậy, cập nhật ứng dụng cần được thiết kế tương thích với dữ liệu và quy trình phát hành.

### 4.6. Mở rộng theo nhu cầu

Khi tải tăng, hệ thống có thể cần thêm bản chạy hoặc thêm năng lực cho cluster. Kubernetes hỗ trợ mở rộng theo hai lớp thường gặp:

- **Mở rộng workload:** tăng số replica hoặc dùng Horizontal Pod Autoscaler (HPA) để điều chỉnh số Pod dựa trên metric được cấu hình, chẳng hạn CPU hoặc metric tùy chỉnh.
- **Mở rộng hạ tầng:** bổ sung node khi cluster thiếu chỗ chạy workload. Việc này thường cần cơ chế autoscaling ở cấp node và phải được tích hợp với hạ tầng bên dưới.

Hai lớp mở rộng có liên quan nhưng không đồng nhất. HPA có thể yêu cầu thêm Pod, song các Pod đó vẫn ở trạng thái Pending nếu cluster không có đủ tài nguyên. Ngược lại, thêm node không bảo đảm ứng dụng xử lý được tải nếu bản thân ứng dụng, cơ sở dữ liệu hoặc dịch vụ phụ thuộc đã trở thành nút thắt. Autoscaling cần metric phù hợp, giới hạn min/max và thời gian phản ứng được cân nhắc theo đặc điểm tải.

### 4.7. Kiểm soát truy cập và giới hạn tài nguyên

Một cluster có thể phục vụ nhiều nhóm hoặc nhiều ứng dụng. Cơ chế phân quyền như RBAC xác định người dùng hoặc service account được phép thực hiện hành động nào trên tài nguyên nào. Namespace giúp tổ chức tài nguyên theo phạm vi quản lý; ResourceQuota và LimitRange có thể đặt giới hạn hoặc mặc định về mức sử dụng tài nguyên.

Những cơ chế này hỗ trợ quản trị cluster có trật tự, giảm nguy cơ một nhóm vô tình tác động tới tài nguyên của nhóm khác và giúp kiểm soát việc sử dụng tài nguyên. Chúng cần được thiết kế cùng chính sách mạng, quản lý Secret, bảo mật image và quy trình cấp quyền; việc tạo namespace tự nó không tạo ra ranh giới bảo mật tuyệt đối.

## 5. Các đối tượng Kubernetes thường gặp trong bài toán điều phối

Kubernetes cung cấp nhiều loại tài nguyên để mô tả workload và các nhu cầu vận hành. Một số đối tượng tiêu biểu:

| Đối tượng | Vai trò chính | Trường hợp thường gặp |
| --- | --- | --- |
| Pod | Đơn vị nhỏ nhất có thể được lập lịch; chứa một hoặc nhiều container cùng chia sẻ một số tài nguyên như network namespace và volume | Chạy một instance của ứng dụng |
| Deployment | Quản lý vòng đời và số bản sao của workload dạng stateless thông qua ReplicaSet | API, web frontend, dịch vụ xử lý request |
| StatefulSet | Quản lý Pod cần định danh ổn định và thường gắn với lưu trữ ổn định | Một số hệ thống cơ sở dữ liệu hoặc dịch vụ có trạng thái |
| DaemonSet | Đảm bảo một Pod phù hợp chạy trên các node được chọn | Agent thu thập log, monitoring hoặc network |
| Job / CronJob | Quản lý tác vụ chạy đến khi hoàn thành; CronJob tạo Job theo lịch | Xử lý dữ liệu một lần hoặc tác vụ định kỳ |
| Service | Cung cấp điểm truy cập ổn định cho nhóm Pod | Giao tiếp giữa các dịch vụ trong cluster |
| ConfigMap / Secret | Cung cấp cấu hình và dữ liệu nhạy cảm cho workload | Tham số môi trường, token hoặc thông tin kết nối |
| PVC / PV / StorageClass | Mô tả yêu cầu và tài nguyên lưu trữ bền vững | Dữ liệu cần tồn tại qua lần thay thế Pod |

Việc chọn đúng loại workload rất quan trọng. Deployment phù hợp với nhiều dịch vụ stateless; StatefulSet phù hợp khi ứng dụng cần danh tính và thứ tự ổn định. Dùng StatefulSet không tự biến một cơ sở dữ liệu thành hệ thống có tính sẵn sàng cao: thiết kế replication, backup, failover và phục hồi vẫn thuộc trách nhiệm của giải pháp dữ liệu.

## 6. Ví dụ: triển khai một API có ba bản chạy

Giả sử nhóm phát triển muốn chạy `orders-api` với ba bản sao. Mỗi Pod sử dụng image `registry.example.com/orders-api:1.4.0`, khai báo nhu cầu CPU và bộ nhớ, đồng thời cung cấp endpoint kiểm tra trạng thái sẵn sàng. Deployment mô tả số replica và template Pod; Service cung cấp tên truy cập ổn định cho các Pod mang label tương ứng.

```yaml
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
          image: registry.example.com/orders-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Manifest trên thể hiện một số quyết định quan trọng:

1. `replicas: 3` khai báo số Pod mong muốn. Deployment controller theo dõi và điều chỉnh số lượng thực tế.
2. `resources.requests` cung cấp thông tin để scheduler lập lịch. `limits` đặt giới hạn tài nguyên cho container theo cơ chế của Kubernetes và container runtime.
3. `readinessProbe` cho biết khi nào ứng dụng sẵn sàng nhận traffic. Pod chưa sẵn sàng sẽ không được đưa vào endpoint phục vụ của Service theo cách thông thường.
4. Service chọn Pod bằng label `app: orders-api` và cung cấp cổng ổn định trong cluster. Client có thể gọi Service bằng DNS thay vì lưu địa chỉ IP từng Pod.

Khi một Pod bị xóa, Deployment sẽ tạo Pod thay thế để đạt lại ba replica. Pod mới cần được scheduler xếp lên node phù hợp, sau đó kubelet khởi chạy container. Khi probe báo sẵn sàng, Pod có thể tham gia nhận traffic qua Service. Nếu nhóm cập nhật image sang phiên bản mới, Deployment thực hiện rollout theo chiến lược đã cấu hình.

Ví dụ này giả định cluster còn đủ tài nguyên và image có thể tải được. Trong vận hành thực tế, Pod có thể ở trạng thái Pending do thiếu tài nguyên hoặc ràng buộc scheduling; container có thể không khởi động do image, cấu hình hoặc quyền truy cập sai; readiness probe có thể thất bại do ứng dụng chưa sẵn sàng. Vì vậy, orchestration cần đi cùng quan sát trạng thái và chẩn đoán sự cố.

## 7. Những thành phần nào tham gia vào quá trình điều phối?

Ở mức kiến trúc, Kubernetes chia trách nhiệm giữa control plane và worker node.

| Khu vực | Thành phần tiêu biểu | Trách nhiệm khái quát |
| --- | --- | --- |
| Control plane | API server | Cung cấp API để người dùng và các thành phần hệ thống tương tác với tài nguyên cluster |
| Control plane | etcd | Lưu trữ dữ liệu trạng thái của cluster |
| Control plane | Scheduler | Chọn node cho Pod chưa được gán node |
| Control plane | Controller manager | Chạy các controller để đối soát trạng thái tài nguyên |
| Worker node | Kubelet | Theo dõi Pod được giao cho node và phối hợp tạo, duy trì container |
| Worker node | Container runtime | Tải image và chạy container theo yêu cầu của kubelet |
| Worker node / cluster | Thành phần mạng | Cung cấp kết nối Pod, Service và các luồng mạng theo mô hình mạng của cluster |

Control plane điều phối quyết định ở cấp cluster; worker node cung cấp môi trường thực thi workload. Các thành phần mạng và lưu trữ có thể được triển khai bởi plugin hoặc hệ thống bên ngoài, tùy cách xây dựng cluster. Vì thế, hai cluster Kubernetes có cùng khai báo workload vẫn có thể có đặc tính vận hành khác nhau nếu cấu hình mạng, storage, phiên bản hoặc hạ tầng khác nhau.

## 8. Orchestration không thay thế những lớp nào?

Orchestration là một phần trong chuỗi cung cấp và vận hành phần mềm. Để xác định đúng phạm vi, cần phân biệt nó với một số hoạt động gần kề:

- **Containerization** đóng gói ứng dụng thành image và xác định cách chạy container. Orchestration quản lý nhiều workload và điều kiện vận hành của chúng trên cluster.
- **CI/CD** tự động hóa việc xây dựng, kiểm thử và phát hành phần mềm. Pipeline có thể cập nhật tài nguyên Kubernetes, còn Kubernetes chịu trách nhiệm hiện thực hóa trạng thái workload được khai báo.
- **Service mesh** bổ sung các khả năng giao tiếp dịch vụ như quản lý traffic, mã hóa kết nối hoặc telemetry ở tầng dịch vụ. Nó có thể tích hợp với cluster orchestration nhưng không thay thế scheduler hay controller.
- **Giám sát và quan sát hệ thống** thu thập metric, log, trace và sự kiện để con người hiểu tình trạng hệ thống. Kubernetes cung cấp trạng thái và sự kiện, nhưng một giải pháp observability đầy đủ thường cần thêm công cụ và quy trình.
- **Thiết kế ứng dụng và dữ liệu** quyết định khả năng chịu lỗi, tính nhất quán và cách phục hồi nghiệp vụ. Orchestration có thể khởi động lại workload, nhưng không thể tự bảo đảm logic nghiệp vụ hoặc dữ liệu luôn đúng.

Orchestration cũng không tạo ra tài nguyên vô hạn, không bảo đảm mọi lần rollout đều không gián đoạn và không tự giải quyết mọi sự cố. Kết quả phụ thuộc vào năng lực cluster, cấu hình workload, thiết kế ứng dụng, chính sách mạng và lưu trữ, cũng như khả năng quan sát của đội vận hành.

## 9. Khi nào cần orchestration?

Orchestration đặc biệt hữu ích khi ứng dụng có nhiều thành phần, cần chạy trên nhiều máy, cần mở rộng số bản chạy, yêu cầu phục hồi tự động hoặc phải triển khai thường xuyên với quy trình nhất quán. Nó cũng có giá trị khi nhiều nhóm cùng chia sẻ hạ tầng và cần cơ chế phân quyền, quota cùng chuẩn vận hành.

Với một ứng dụng nhỏ chỉ chạy trên một máy, ít thay đổi và không có yêu cầu sẵn sàng cao, một cách triển khai đơn giản hơn có thể đáp ứng tốt hơn. Kubernetes đem lại nhiều khả năng, đồng thời tạo thêm chi phí về quản trị cluster, bảo mật, nâng cấp, giám sát và đào tạo. Quyết định sử dụng orchestration cần dựa trên độ phức tạp thực tế, yêu cầu sẵn sàng, tốc độ thay đổi và năng lực vận hành của tổ chức.

Khi đánh giá một bài toán, có thể bắt đầu bằng các câu hỏi:

1. Ứng dụng có bao nhiêu thành phần và cần bao nhiêu bản chạy?
2. Workload cần tài nguyên, vị trí chạy hoặc ràng buộc phần cứng nào?
3. Điều gì cần xảy ra khi container, Pod hoặc node gặp lỗi?
4. Các dịch vụ tìm và gọi nhau như thế nào khi địa chỉ workload thay đổi?
5. Dữ liệu nào cần tồn tại qua lần thay thế workload, và được sao lưu ra sao?
6. Cập nhật phiên bản, mở rộng và thu hẹp cần tuân theo điều kiện nào?
7. Ai được phép thay đổi tài nguyên, và đội vận hành sẽ phát hiện sự cố bằng cách nào?

Những câu hỏi này giúp chuyển yêu cầu vận hành thành trạng thái mong muốn, ràng buộc tài nguyên và chính sách có thể khai báo trong nền tảng điều phối.

## 10. Ghi nhớ

Orchestration điều phối vòng đời của workload trên hạ tầng gồm nhiều node. Trong Kubernetes, người vận hành khai báo trạng thái mong muốn; các controller liên tục đối soát trạng thái thực tế; scheduler chọn node cho Pod; kubelet và container runtime thực thi workload. Các đối tượng như Deployment, Service, PVC, HPA và RBAC giải quyết những phần khác nhau của bài toán triển khai, kết nối, lưu trữ, mở rộng và quản trị.

Giá trị cốt lõi của orchestration nằm ở khả năng biến các mục tiêu vận hành thành cấu hình có thể quản lý và duy trì qua thay đổi. Để hệ thống hoạt động tin cậy, cấu hình điều phối phải đi cùng thiết kế ứng dụng phù hợp, tài nguyên đủ dùng, dữ liệu được bảo vệ và quy trình quan sát, chẩn đoán rõ ràng.
