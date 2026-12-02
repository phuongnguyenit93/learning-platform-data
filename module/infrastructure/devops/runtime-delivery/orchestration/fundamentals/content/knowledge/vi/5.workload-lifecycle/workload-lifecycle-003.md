# Thiết lập mạng, lưu trữ và cấu hình trước khi chạy tiến trình

## Vì sao workload cần được chuẩn bị trước khi khởi chạy?

Một container chỉ có thể chạy ứng dụng đúng cách khi các điều kiện bên ngoài đã sẵn sàng: tiến trình phải nhận được cấu hình phù hợp, có quyền truy cập dữ liệu cần thiết, kết nối được với các dịch vụ phụ thuộc và có đủ tài nguyên để hoạt động. Trong Kubernetes, các điều kiện này được khai báo cùng Pod và các tài nguyên liên quan.

Trình tự khởi chạy một workload không chỉ là tải image rồi chạy lệnh khởi động. Trước khi container chính thực thi, hệ thống cần lập lịch Pod lên node, chuẩn bị sandbox và mạng, gắn volume, cung cấp cấu hình và Secret, sau đó chạy các init container nếu có. Chỉ khi các bước cần thiết hoàn tất, container ứng dụng mới bắt đầu.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, nội dung này giúp người học hiểu cách chuẩn bị mạng, lưu trữ và cấu hình để workload chạy nhất quán trên cluster. Các ví dụ sử dụng Kubernetes để minh họa cách khai báo tài nguyên, phối hợp thứ tự khởi tạo và kiểm tra các phụ thuộc trước khi ứng dụng phục vụ yêu cầu.

## Các nhóm điều kiện cần chuẩn bị

Có thể chia điều kiện trước khi chạy tiến trình thành ba nhóm chính:

- **Mạng:** Pod cần được cấp kết nối mạng, có thể phân giải tên dịch vụ và truy cập các endpoint mà ứng dụng phụ thuộc.
- **Lưu trữ:** ứng dụng cần các thư mục tạm, cấu hình được mount hoặc dữ liệu bền vững được cấp qua volume.
- **Cấu hình và thông tin xác thực:** ứng dụng cần biết cổng lắng nghe, chế độ chạy, địa chỉ dịch vụ, khóa bí mật hoặc thông tin đăng nhập.

Các nhóm này liên quan chặt chẽ. Ví dụ, ứng dụng cần mật khẩu database từ Secret, cần phân giải DNS của Service database, và cần một volume để ghi tệp hoặc dữ liệu. Nếu một điều kiện chưa sẵn sàng, ứng dụng có thể khởi động thất bại hoặc chạy nhưng không thể phục vụ yêu cầu.

~~~mermaid
flowchart TD
    Submit[Manifest được gửi đến API server] --> Schedule[Scheduler chọn node]
    Schedule --> Prepare[Node chuẩn bị Pod sandbox]
    Prepare --> Network[CNI cấu hình mạng Pod]
    Network --> Storage[Volume được attach / mount]
    Storage --> Config[ConfigMap, Secret và biến môi trường được cung cấp]
    Config --> Init[Init containers chạy tuần tự]
    Init --> Main[Container ứng dụng khởi chạy]
    Main --> Ready[Readiness probe xác nhận sẵn sàng]
    Ready --> Traffic[Pod có thể nhận lưu lượng qua Service]
~~~

Đây là mô hình khái niệm về các điều kiện chính. Chi tiết thứ tự giữa một số thao tác phụ thuộc loại volume, runtime, plugin mạng và cấu hình cluster. Điểm cốt lõi là container ứng dụng chỉ nên bắt đầu khi các phụ thuộc bắt buộc của nó đã được chuẩn bị.

## Mạng của Pod: nền tảng cho giao tiếp

### Pod có một ngăn xếp mạng dùng chung

Kubernetes áp dụng mô hình mạng trong đó mỗi Pod có địa chỉ IP riêng trong mạng Pod của cluster. Các container trong cùng một Pod dùng chung network namespace, do đó chia sẻ địa chỉ IP và không gian cổng. Chúng có thể giao tiếp với nhau qua **localhost**. Vì chia sẻ cổng, hai container trong cùng Pod không thể cùng lắng nghe trên một địa chỉ IP và một cổng giống nhau.

Các Pod khác nhau thường giao tiếp qua địa chỉ IP Pod, nhưng địa chỉ này có thể thay đổi khi Pod bị tạo lại. Ứng dụng vì vậy không nên lưu cứng IP của một Pod khác làm địa chỉ dịch vụ lâu dài. Service cung cấp địa chỉ ổn định và cơ chế chọn các Pod đích thông qua label selector. DNS trong cluster cho phép ứng dụng gọi Service bằng tên thay vì phải tự theo dõi IP của từng Pod.

### CNI chuẩn bị kết nối mạng

Container Network Interface (CNI) là giao diện plugin được runtime hoặc hệ thống quản lý container sử dụng để cấu hình kết nối mạng cho Pod. Plugin mạng chịu trách nhiệm gắn Pod vào mạng cluster và cấp cấu hình cần thiết như interface, địa chỉ IP và route. Tùy triển khai, plugin còn có thể hỗ trợ NetworkPolicy, định tuyến giữa node, mã hóa lưu lượng hoặc quan sát mạng.

Khi chẩn đoán lỗi mạng lúc khởi chạy, cần phân biệt các lớp:

- Pod chưa được tạo hoặc chưa được gán node: kiểm tra trạng thái scheduling và event.
- Pod sandbox không tạo được: kiểm tra kubelet, container runtime và log plugin CNI.
- Pod đã có IP nhưng không gọi được dịch vụ: kiểm tra route, DNS, Service, EndpointSlice, NetworkPolicy và firewall.
- Pod gọi được một số endpoint nhưng không gọi được endpoint khác: kiểm tra chính sách mạng, cổng, giao thức và đường đi giữa các node.

CNI không quyết định ứng dụng nên gọi dịch vụ nào. Nó cung cấp kết nối mạng cơ bản cho Pod; việc khám phá dịch vụ và định tuyến đến nhóm Pod đích thường do Service, DNS và các thành phần mạng khác đảm nhiệm.

### Service discovery và phụ thuộc mạng

Giả sử ứng dụng catalog cần kết nối đến database. Thay vì ghi địa chỉ IP của Pod database vào cấu hình, ứng dụng nên dùng tên Service như **database** trong cùng namespace hoặc tên DNS đầy đủ như **database.data.svc.cluster.local** nếu dịch vụ nằm ở namespace khác.

Service chọn các Pod đích bằng label selector và cung cấp địa chỉ ổn định. EndpointSlice lưu danh sách endpoint được liên kết với Service. Khi Pod database chưa sẵn sàng, endpoint có thể chưa được đưa vào tập endpoint nhận lưu lượng. Điều này giúp client tránh gửi yêu cầu đến Pod chưa sẵn sàng, nhưng không đảm bảo mọi truy vấn sẽ thành công ngay sau khi Service được tạo.

Ứng dụng vẫn cần xử lý trường hợp dịch vụ phụ thuộc chưa sẵn sàng, kết nối bị từ chối, timeout hoặc database tạm thời khởi động lại. Một lần kiểm tra kết nối thành công trong giai đoạn khởi tạo không bảo đảm kết nối sẽ luôn tồn tại. Ứng dụng cần retry có giới hạn, backoff, timeout và khả năng tái lập kết nối phù hợp.

### Chính sách mạng

Trong cluster nhiều nhóm, không nên mặc định mọi Pod đều cần giao tiếp với mọi Pod khác. NetworkPolicy có thể giới hạn ingress và egress theo namespace, nhãn Pod, địa chỉ IP hoặc cổng. Hiệu lực của NetworkPolicy phụ thuộc plugin mạng hỗ trợ thực thi chính sách đó.

Ví dụ, chính sách sau chỉ cho phép Pod có nhãn **app: catalog** nhận lưu lượng từ Pod có nhãn **app: frontend** trong cùng namespace trên TCP cổng 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-from-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Khi áp dụng chính sách, cần kiểm tra các luồng hợp lệ khác như health check, metrics, truy cập DNS và kết nối đến dịch vụ phụ thuộc. Một chính sách quá chặt có thể khiến Pod khởi chạy thành công nhưng không thể hoạt động.

## Lưu trữ: chuẩn bị dữ liệu cho vòng đời Pod

### Vòng đời dữ liệu và vòng đời container

Filesystem ghi bên trong writable layer của container gắn với vòng đời container. Nếu container bị xóa và tạo lại, dữ liệu được ghi trong lớp này có thể mất. Pod cũng có thể bị thay thế hoặc chuyển node. Vì vậy, dữ liệu cần tồn tại lâu hơn container phải được đặt trên volume có vòng đời và cơ chế lưu trữ phù hợp.

Kubernetes cung cấp nhiều loại volume:

- **emptyDir** tạo thư mục tạm khi Pod được gán vào node. Dữ liệu tồn tại trong vòng đời Pod và bị xóa khi Pod bị loại khỏi node. Các container trong cùng Pod có thể cùng mount volume này để chia sẻ tệp.
- **configMap** và **secret** đưa cấu hình hoặc dữ liệu nhạy cảm vào Pod dưới dạng volume.
- **persistentVolumeClaim (PVC)** yêu cầu một vùng lưu trữ bền vững được cung cấp thông qua PersistentVolume.
- Một số loại volume khác tích hợp dữ liệu từ nguồn hoặc hệ thống lưu trữ cụ thể.

Ví dụ, ứng dụng có thể dùng emptyDir để chia sẻ tệp tạm giữa init container và container chính, đồng thời dùng PVC cho dữ liệu cần giữ lại qua lần tạo Pod mới.

### PersistentVolume, PersistentVolumeClaim và StorageClass

**PersistentVolume (PV)** đại diện cho tài nguyên lưu trữ được cung cấp trong cluster. **PersistentVolumeClaim (PVC)** là yêu cầu lưu trữ của workload, gồm dung lượng và các điều kiện truy cập. **StorageClass** mô tả lớp lưu trữ và có thể kết nối với provisioner để cấp phát PV động khi PVC được tạo.

Luồng cấp phát phổ biến:

1. Nhóm ứng dụng tạo PVC với dung lượng và access mode cần thiết.
2. PVC được bind với một PV phù hợp đã có, hoặc provisioner tạo PV mới theo StorageClass.
3. Khi Pod sử dụng PVC, kubelet và các thành phần lưu trữ phối hợp để mount volume vào node.
4. Container nhìn thấy dữ liệu tại đường dẫn mount đã khai báo.

~~~mermaid
flowchart LR
    App[Workload / Pod] --> Claim[PersistentVolumeClaim]
    Claim --> Class[StorageClass]
    Class --> Provisioner[CSI provisioner]
    Provisioner --> PV[PersistentVolume]
    PV --> Backend[(Storage backend)]
    PV --> Mount[Volume mount trong Pod]
~~~

StorageClass cho phép nhóm nền tảng cung cấp nhiều loại lưu trữ, ví dụ loại ưu tiên hiệu năng, loại tối ưu chi phí hoặc loại có chính sách sao lưu. Tên StorageClass và khả năng thực tế phụ thuộc hạ tầng cluster.

### Access mode và đặc tính lưu trữ

PVC có thể khai báo access mode như:

- **ReadWriteOnce (RWO):** volume có thể được mount read-write bởi một node tại một thời điểm theo định nghĩa của loại volume.
- **ReadOnlyMany (ROX):** volume có thể được mount read-only bởi nhiều node.
- **ReadWriteMany (RWX):** volume có thể được mount read-write bởi nhiều node.
- **ReadWriteOncePod (RWOP):** giới hạn volume được mount read-write bởi một Pod tại một thời điểm, với yêu cầu hỗ trợ tương ứng.

Access mode mô tả cách volume được mount và ràng buộc sử dụng. Nó không tự bảo đảm ứng dụng có thể ghi đồng thời an toàn, không thay thế cơ chế khóa dữ liệu và không đồng nghĩa với replication hay backup. Khả năng hỗ trợ từng mode phụ thuộc CSI driver và storage backend.

Khi chọn lưu trữ, cần xác định:

- Dung lượng và tốc độ tăng dữ liệu.
- Độ trễ đọc/ghi và IOPS cần thiết.
- Số node hoặc Pod cần truy cập cùng dữ liệu.
- Khả năng mở rộng dung lượng và cách xử lý khi hết dung lượng.
- Chính sách reclaim khi PVC bị xóa, chẳng hạn Retain hoặc Delete.
- Cách backup, khôi phục và kiểm tra tính nhất quán dữ liệu.

Không nên coi một PVC là bản backup. PVC có thể giữ dữ liệu khi Pod bị thay thế, nhưng nếu backend hỏng, dữ liệu bị xóa hoặc ứng dụng ghi dữ liệu sai, vẫn cần bản sao lưu và quy trình phục hồi riêng.

## Cấu hình ứng dụng bằng ConfigMap và Secret

### ConfigMap cho cấu hình không nhạy cảm

ConfigMap lưu dữ liệu cấu hình không nhạy cảm, ví dụ tên môi trường, chế độ log, cổng lắng nghe hoặc tên Service phụ thuộc. ConfigMap có thể được đưa vào container qua biến môi trường, command argument hoặc volume mount.

Ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
  namespace: shop
data:
  APP_MODE: production
  HTTP_PORT: "8080"
  DATABASE_HOST: database.data.svc.cluster.local
  LOG_LEVEL: info
~~~

Không nên đưa mật khẩu, token, khóa riêng hoặc dữ liệu nhạy cảm vào ConfigMap. ConfigMap không phải kho bí mật.

### Secret cho thông tin xác thực

Secret lưu dữ liệu nhạy cảm như mật khẩu, token hoặc chứng chỉ. Secret có thể được cung cấp cho container qua biến môi trường hoặc volume. Quyền đọc Secret cần được giới hạn bằng RBAC; dữ liệu trong etcd cần được bảo vệ bằng cấu hình mã hóa at rest và các biện pháp quản trị phù hợp.

Ví dụ minh họa Secret dùng stringData:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-db
  namespace: shop
type: Opaque
stringData:
  username: catalog_app
  password: replace-with-value-from-secret-manager
~~~

Giá trị mật khẩu trong ví dụ chỉ là placeholder. Trong môi trường thực tế, không ghi mật khẩu thật vào Git hoặc tài liệu công khai; nên đưa Secret vào cluster qua quy trình quản lý bí mật được tổ chức phê duyệt. Trường **data** của Secret dùng Base64 để biểu diễn giá trị, nhưng Base64 không phải mã hóa bảo mật.

### Cách cung cấp cấu hình ảnh hưởng đến việc cập nhật

Có khác biệt giữa cấu hình được đưa vào biến môi trường và cấu hình được mount dưới dạng volume:

- Giá trị biến môi trường được chụp tại thời điểm container khởi chạy. Khi ConfigMap hoặc Secret thay đổi, tiến trình đang chạy không tự nhận giá trị mới. Cần khởi động lại hoặc rollout Pod để nạp lại.
- Volume mount từ ConfigMap hoặc Secret có thể được cập nhật sau một khoảng thời gian khi kubelet đồng bộ dữ liệu. Ứng dụng vẫn phải đọc lại tệp hoặc reload cấu hình thì mới dùng giá trị mới.
- Mount một mục bằng **subPath** không nhận các cập nhật tự động từ ConfigMap hoặc Secret theo cơ chế cập nhật volume thông thường.
- Một ứng dụng không hỗ trợ reload cấu hình cần quy trình rollout có kiểm soát khi giá trị thay đổi.

Vì vậy, khi cập nhật cấu hình production, cần xác định cách ứng dụng nạp lại cấu hình, mức độ tương thích giữa phiên bản mới và cũ, và cách rollback nếu thay đổi gây lỗi.

## Init container: chuẩn bị điều kiện trước container chính

Init container là container chạy trước các container ứng dụng trong cùng Pod. Các init container chạy tuần tự: init container sau chỉ bắt đầu khi init container trước hoàn tất thành công. Nếu một init container thất bại, kubelet có thể thử chạy lại theo chính sách khởi động của Pod.

Init container phù hợp cho các công việc chuẩn bị có thể hoàn tất trước khi ứng dụng bắt đầu, ví dụ:

- Kiểm tra cấu hình bắt buộc đã được mount.
- Tạo thư mục hoặc chuẩn bị quyền trên volume dùng chung.
- Tải một tệp dữ liệu ban đầu vào volume tạm.
- Chạy bước chuẩn bị schema hoặc migration có kiểm soát, nếu quy trình triển khai đảm bảo không xung đột với phiên bản ứng dụng khác.
- Chờ một điều kiện phụ thuộc trước khi chạy ứng dụng, với timeout và giới hạn retry phù hợp.

Ví dụ, init container kiểm tra tệp cấu hình và Secret đã có trước khi container catalog khởi chạy:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-check
  namespace: shop
spec:
  initContainers:
    - name: validate-inputs
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          test -s /etc/catalog/APP_MODE
          test -s /run/catalog-secret/username
          test -s /run/catalog-secret/password
      volumeMounts:
        - name: app-config
          mountPath: /etc/catalog
          readOnly: true
        - name: db-credentials
          mountPath: /run/catalog-secret
          readOnly: true
  containers:
    - name: catalog
      image: registry.example.com/shop/catalog:v2.1.0
      volumeMounts:
        - name: app-config
          mountPath: /etc/catalog
          readOnly: true
        - name: db-credentials
          mountPath: /run/catalog-secret
          readOnly: true
  volumes:
    - name: app-config
      configMap:
        name: catalog-config
    - name: db-credentials
      secret:
        secretName: catalog-db
~~~

Ví dụ tập trung vào việc xác minh đầu vào. Trong ứng dụng thực tế, container chính cần biết cách đọc các tệp được mount hoặc chuyển chúng vào cấu hình runtime. Không nên giả định rằng chỉ cần mount Secret là ứng dụng tự sử dụng được mật khẩu.

Init container có thể dùng chung volume với container chính, nhưng có filesystem image riêng. Nếu cần truyền tệp được tạo trong giai đoạn chuẩn bị, hãy dùng volume chung như emptyDir hoặc PVC. Không dùng init container để chờ một dịch vụ mãi mãi; nếu phụ thuộc không sẵn sàng, cần timeout, retry có giới hạn và thông báo lỗi đủ rõ để người vận hành chẩn đoán.

## Phối hợp mạng, lưu trữ và cấu hình trong một workload

Xét ứng dụng catalog gồm API, database và một volume chứa tệp do ứng dụng tạo ra. Để Pod API chạy đúng, cần chuẩn bị:

1. ConfigMap cung cấp chế độ chạy, cổng HTTP và tên Service database.
2. Secret cung cấp thông tin xác thực database.
3. PVC cung cấp vùng lưu trữ bền vững nếu ứng dụng cần giữ tệp qua vòng đời Pod.
4. CNI cấu hình kết nối mạng cho Pod; DNS và Service giúp tìm database.
5. Init container kiểm tra các tệp cấu hình và Secret bắt buộc.
6. Container chính khởi chạy, mở cổng và kết nối database.
7. Readiness probe kiểm tra ứng dụng đã sẵn sàng nhận lưu lượng.

Ví dụ manifest sau minh họa cách một Deployment sử dụng cấu hình, Secret và PVC. Các tên image, StorageClass, đường dẫn health check và tài nguyên cần được điều chỉnh theo ứng dụng và hạ tầng thực tế.

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: catalog-data
  namespace: shop
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-block
  resources:
    requests:
      storage: 20Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      initContainers:
        - name: validate-config
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              set -eu
              test -s /etc/catalog/APP_MODE
              test -s /run/catalog-secret/password
          volumeMounts:
            - name: config
              mountPath: /etc/catalog
              readOnly: true
            - name: credentials
              mountPath: /run/catalog-secret
              readOnly: true
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: DATABASE_HOST
              valueFrom:
                configMapKeyRef:
                  name: catalog-config
                  key: DATABASE_HOST
            - name: DATABASE_PASSWORD_FILE
              value: /run/catalog-secret/password
          volumeMounts:
            - name: config
              mountPath: /etc/catalog
              readOnly: true
            - name: credentials
              mountPath: /run/catalog-secret
              readOnly: true
            - name: catalog-data
              mountPath: /var/lib/catalog
          readinessProbe:
            httpGet:
              path: /ready
              port: http
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
      volumes:
        - name: config
          configMap:
            name: catalog-config
        - name: credentials
          secret:
            secretName: catalog-db
        - name: catalog-data
          persistentVolumeClaim:
            claimName: catalog-data
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: shop
spec:
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Trong ví dụ, init container xác nhận các tệp bắt buộc tồn tại. Container chính nhận tên database từ ConfigMap, đọc mật khẩu từ tệp Secret và ghi dữ liệu vào PVC. Service cung cấp tên ổn định cho client gọi API. Readiness probe chỉ nên thành công khi ứng dụng thực sự có thể phục vụ yêu cầu theo tiêu chí đã chọn.

Ví dụ dùng một replica và chiến lược **Recreate** để minh họa volume kiểu ReadWriteOnce, tránh tạo Pod mới trong khi Pod cũ của Deployment vẫn đang chạy trong một lần cập nhật. Nếu tăng replicas, không thể mặc định rằng nhiều Pod trên nhiều node sẽ cùng mount và ghi an toàn vào volume đó. Cần chọn storage backend và access mode phù hợp, hoặc thiết kế ứng dụng theo mô hình dữ liệu riêng. Với ứng dụng cần cập nhật liên tục và nhiều bản sao cùng truy cập dữ liệu, cần chọn kiến trúc lưu trữ và controller phù hợp thay vì chỉ tăng replicas trên một PVC RWO.

## Thứ tự chuẩn bị và các điểm kiểm tra

Khi Pod không khởi chạy, kiểm tra theo từng lớp sẽ giúp xác định lỗi nằm ở khâu chuẩn bị nào:

| Giai đoạn | Điều cần xác nhận | Dấu hiệu hoặc công cụ |
| --- | --- | --- |
| Scheduling | Có node đáp ứng requests và ràng buộc không? | Pod Pending, event FailedScheduling |
| Pod sandbox và mạng | Runtime tạo sandbox và plugin CNI cấu hình mạng thành công không? | Event của Pod, log kubelet và CNI |
| Volume | PVC đã bind, volume có attach/mount được không? | PVC Pending, event FailedMount, trạng thái CSI |
| Cấu hình và Secret | Tên tài nguyên, key và quyền đọc có đúng không? | CreateContainerConfigError, lỗi mount, mô tả Pod |
| Init container | Tác vụ chuẩn bị có hoàn tất không? | Init:Error, Init:CrashLoopBackOff, log init container |
| Container chính | Image, command, tài nguyên và phụ thuộc có đúng không? | ImagePullBackOff, CrashLoopBackOff, log ứng dụng |
| Readiness | Ứng dụng có đáp ứng health check không? | Pod Running nhưng chưa Ready, probe failure |

Các lệnh thường dùng:

~~~bash
kubectl get pod -n shop -o wide
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp

# Kiểm tra PVC và trạng thái bind
kubectl get pvc -n shop
kubectl describe pvc catalog-data -n shop

# Xem log của init container
kubectl logs <pod-name> -n shop -c validate-config

# Xem log container ứng dụng
kubectl logs <pod-name> -n shop -c catalog

# Kiểm tra Service và endpoint
kubectl get service,endpointslices -n shop
~~~

Một số tình huống thường gặp:

- **FailedScheduling:** Pod chưa được gán node; xem requests, node selector, affinity, taints và tài nguyên còn trống.
- **FailedMount:** volume chưa mount được; kiểm tra PVC, PV, StorageClass, CSI driver, access mode và event.
- **CreateContainerConfigError:** có thể thiếu ConfigMap, Secret hoặc key được tham chiếu; kiểm tra tên và namespace.
- **Init:CrashLoopBackOff:** init container liên tục thất bại; xem log và xác minh các điều kiện nó kiểm tra.
- **Pod Running nhưng 0/1 Ready:** tiến trình có thể đã chạy nhưng readiness probe chưa thành công; kiểm tra endpoint health, cổng, cấu hình và phụ thuộc.
- **Ứng dụng không phân giải được tên database:** kiểm tra DNS, tên Service, namespace, EndpointSlice và chính sách mạng.

Trạng thái chỉ cung cấp dấu hiệu ban đầu. Cần kết hợp event, log, trạng thái tài nguyên và metric để tìm nguyên nhân gốc.

## Những nguyên tắc cần giữ khi chuẩn bị workload

- Khai báo cấu hình không nhạy cảm trong ConfigMap và thông tin xác thực trong Secret; giới hạn quyền đọc Secret.
- Đặt dữ liệu tạm trong emptyDir và dữ liệu cần tồn tại lâu dài trên persistent storage có chính sách phù hợp.
- Dùng Service và DNS thay cho địa chỉ IP Pod cố định; thiết kế ứng dụng để chịu được kết nối gián đoạn.
- Chọn StorageClass, access mode, dung lượng và chính sách reclaim dựa trên yêu cầu dữ liệu.
- Dùng init container cho bước chuẩn bị có điểm kết thúc rõ ràng; thiết lập timeout và xử lý lỗi có thể chẩn đoán.
- Kiểm tra NetworkPolicy cùng các luồng cần thiết như DNS, health check và kết nối dịch vụ phụ thuộc.
- Dùng readiness probe để chỉ đưa Pod vào phục vụ khi ứng dụng thực sự sẵn sàng.
- Kiểm thử cả đường khởi chạy bình thường lẫn tình huống thiếu cấu hình, mất kết nối, PVC chưa bind và dịch vụ phụ thuộc khởi động chậm.

Một workload chỉ vận hành ổn định khi tiến trình có đủ cấu hình, dữ liệu và kết nối cần thiết. Kubernetes cung cấp các đối tượng và cơ chế để chuẩn bị những điều kiện đó trước khi container chính chạy. Hiểu rõ vai trò của CNI, Service, volume, ConfigMap, Secret và init container giúp người vận hành xây dựng quy trình khởi chạy có thể dự đoán, kiểm tra và khôi phục khi có lỗi.
