# Định danh dịch vụ ổn định khi các bản sao thay đổi vị trí hoặc địa chỉ

## Vấn đề của địa chỉ Pod

Trong Kubernetes, Pod là đơn vị chạy workload có vòng đời tương đối ngắn. Khi Deployment tăng hoặc giảm số bản sao, Pod có thể được tạo mới hoặc xóa. Khi node gặp sự cố, Pod được thay thế có thể được lập lịch lên node khác và nhận địa chỉ IP mới. Vì vậy, địa chỉ IP của một Pod không phải định danh lâu dài để các thành phần khác lưu cố định trong cấu hình.

Giả sử ứng dụng frontend cần gọi ba bản sao của API catalog. Nếu frontend ghi cứng IP của từng Pod, mỗi lần Pod được thay thế, nhóm vận hành phải cập nhật lại cấu hình frontend. Cách làm này dễ tạo lỗi và khiến các thành phần phụ thuộc chặt vào vị trí triển khai hiện tại.

Kubernetes giải quyết vấn đề bằng **Service**. Service cung cấp một điểm truy cập ổn định cho một nhóm Pod, thường được chọn bằng label selector. Khi Pod thay đổi, tập endpoint phía sau Service được cập nhật; client tiếp tục gọi cùng một tên và địa chỉ Service.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu cách Service tách định danh dịch vụ khỏi vòng đời và địa chỉ của từng Pod. Cơ chế này là nền tảng cho service discovery, mở rộng số bản sao, tự phục hồi và triển khai ứng dụng trên cluster.

## Service cung cấp định danh ổn định

Service là một đối tượng API mô tả cách truy cập một nhóm endpoint. Với Service thông thường kiểu ClusterIP, Kubernetes cấp một địa chỉ IP ảo ổn định trong vòng đời của đối tượng Service. Client gửi lưu lượng đến địa chỉ này; data plane của cluster chuyển lưu lượng đến một endpoint phù hợp trong nhóm Pod đích.

Service có thể được nhận diện bằng:

- Tên Service trong namespace, ví dụ **catalog**.
- Tên DNS đầy đủ, ví dụ **catalog.shop.svc.cluster.local** trong cluster dùng miền DNS mặc định **cluster.local**.
- ClusterIP, nếu client cần dùng địa chỉ IP ảo thay vì DNS.

Tên DNS đầy đủ có dạng:

~~~text
<service-name>.<namespace>.svc.<cluster-domain>
~~~

Tên miền cluster có thể được cấu hình khác nhau tùy môi trường. Trong cùng namespace, client thường chỉ cần gọi tên ngắn như **catalog**. Khi gọi Service ở namespace khác, nên chỉ rõ namespace, chẳng hạn **catalog.shop** hoặc tên DNS đầy đủ.

Service giữ nguyên định danh truy cập khi các Pod phía sau thay đổi. Địa chỉ IP ảo thường ổn định trong vòng đời Service; nếu xóa Service rồi tạo một Service mới, IP có thể được cấp lại khác. Vì vậy, ứng dụng nên dựa vào tên DNS của Service thay vì lưu cố định ClusterIP.

Service không tự tạo Pod, không giữ số bản sao và không lập lịch workload. Deployment hoặc controller khác quản lý số Pod; Service cung cấp cách tìm và truy cập các endpoint hiện có.

## Cách Service tìm các Pod đích

Service thường dùng **selector** để chọn Pod theo label. Mỗi Pod có các label do template của workload khai báo. Service đối chiếu selector với label của Pod và xác định những Pod thuộc nhóm đích.

Ví dụ, Deployment tạo các Pod có label **app: catalog**. Service có selector cùng giá trị sẽ chọn các Pod đó. Khi một Pod mới được tạo và có label khớp, nó có thể trở thành endpoint của Service sau khi đáp ứng điều kiện sẵn sàng. Khi Pod bị xóa, endpoint tương ứng được loại khỏi tập đích.

~~~mermaid
flowchart TD
    Client[Frontend hoặc client] --> Name[Tên DNS: catalog.shop]
    Name --> Service[Service: ClusterIP ổn định]
    Service --> DataPlane[Data plane của cluster]
    DataPlane --> E1[Pod catalog - endpoint 1]
    DataPlane --> E2[Pod catalog - endpoint 2]
    DataPlane --> E3[Pod catalog - endpoint 3]
    Controller[Deployment / ReplicaSet controller] --> E1
    Controller --> E2
    Controller --> E3
    Controller -. Pod được thay thế .-> NewPod[Pod mới với IP mới]
    NewPod --> DataPlane
~~~

Sơ đồ mô tả quan hệ logic. Client tiếp tục dùng tên Service, còn tập endpoint được hệ thống cập nhật khi Pod được tạo, xóa hoặc thay đổi trạng thái.

Ví dụ Deployment và Service:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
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
      protocol: TCP
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Trong ví dụ:

- Deployment duy trì ba Pod có label **app: catalog**.
- Service chọn các Pod có label đó.
- Client truy cập Service qua cổng 80.
- Lưu lượng được chuyển đến cổng có tên **http** của Pod, tương ứng với containerPort 8080.
- Readiness probe giúp xác định Pod đã sẵn sàng nhận lưu lượng hay chưa.

Selector phải khớp với label thực tế của Pod. Nếu viết nhầm khóa hoặc giá trị, Service có thể không có endpoint dù Pod vẫn ở trạng thái Running. Label của Deployment selector và Pod template cũng phải được thiết kế nhất quán để controller quản lý đúng nhóm bản sao.

## EndpointSlice cập nhật tập endpoint

Kubernetes dùng **EndpointSlice** để biểu diễn các endpoint phía sau Service. EndpointSlice chứa địa chỉ endpoint, cổng và các điều kiện liên quan. Controller của Kubernetes theo dõi Service và Pod, sau đó tạo hoặc cập nhật EndpointSlice tương ứng.

Khi Pod được thêm, xóa hoặc thay đổi trạng thái sẵn sàng, tập endpoint được cập nhật để data plane biết đích nào có thể nhận lưu lượng. EndpointSlice chia danh sách endpoint thành nhiều phần để hệ thống quản lý hiệu quả hơn khi Service có nhiều Pod.

Có thể kiểm tra Service và EndpointSlice bằng:

~~~bash
kubectl get services -n shop
kubectl get endpointslices -n shop
kubectl describe service catalog -n shop
kubectl get endpointslices -n shop -l kubernetes.io/service-name=catalog
~~~

Trong EndpointSlice, trường **addresses** chứa địa chỉ endpoint; trường **ports** mô tả cổng đích; **conditions** thể hiện trạng thái như ready, serving hoặc terminating. Client và data plane sử dụng thông tin này theo cách triển khai của cluster.

Với Service thông thường, endpoint chưa sẵn sàng thường không được đưa vào tập đích nhận lưu lượng. Cờ **publishNotReadyAddresses** có thể thay đổi hành vi công bố endpoint chưa sẵn sàng, thường dùng cho một số mô hình discovery cần biết các thành viên trước khi chúng Ready. Chỉ bật tùy chọn này khi ứng dụng có lý do rõ ràng và tự xử lý trạng thái endpoint.

Không nên nhầm EndpointSlice với một bộ cân bằng tải độc lập. Nó là dữ liệu mô tả các endpoint. Việc chuyển tiếp gói tin được thực hiện bởi data plane của cluster.

## DNS trong service discovery

Kubernetes thường triển khai DNS nội bộ thông qua CoreDNS. Khi Service được tạo, DNS trong cluster cung cấp bản ghi tương ứng để Pod có thể tìm Service bằng tên.

Với Service kiểu ClusterIP, tên DNS thông thường phân giải thành ClusterIP của Service. Client gửi yêu cầu đến IP ảo đó; data plane chọn endpoint phù hợp. Với Service headless, DNS trả về địa chỉ của các endpoint thay vì một ClusterIP dùng làm điểm truy cập chung.

Ví dụ:

| Tên được gọi | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| **catalog** | Cùng namespace | Tên ngắn của Service catalog trong namespace hiện tại |
| **catalog.shop** | Trong cluster | Service catalog thuộc namespace shop |
| **catalog.shop.svc.cluster.local** | Trong cluster | Tên DNS đầy đủ theo cluster domain mặc định |
| **database.data.svc.cluster.local** | Trong cluster | Service database thuộc namespace data |

Khi một ứng dụng gọi **catalog.shop**, DNS tìm Service trong namespace **shop**. Nếu tên không phân giải được, cần kiểm tra Pod có cấu hình DNS phù hợp, Service có tồn tại, namespace có chính xác và DNS cluster có hoạt động hay không.

Service có cổng được đặt tên còn có thể cung cấp bản ghi DNS SRV. Điều này hữu ích khi client cần khám phá tên cổng và giao thức của dịch vụ thay vì chỉ lấy địa chỉ IP.

DNS caching có thể khiến một client tiếp tục giữ kết quả cũ trong một khoảng thời gian. Ứng dụng cần xử lý lỗi kết nối và phân giải lại khi thích hợp; không nên giả định DNS sẽ cập nhật tức thời trong mọi client hoặc runtime.

## Phân biệt port, targetPort và nodePort

Trong Service, ba trường cổng có vai trò khác nhau:

- **port** là cổng mà client dùng để truy cập Service.
- **targetPort** là cổng trên endpoint Pod mà Service chuyển lưu lượng đến. Có thể là số cổng hoặc tên cổng đã khai báo trong container.
- **nodePort** là cổng được mở trên các node cho Service kiểu NodePort hoặc LoadBalancer trong các cấu hình phù hợp.

Ví dụ, client gọi Service qua TCP cổng 80, còn ứng dụng trong Pod lắng nghe ở cổng 8080. Khi đó Service khai báo **port: 80** và **targetPort: 8080**. Client không cần biết cổng nội bộ của từng Pod nếu Service giữ hợp đồng cổng ổn định.

Dùng tên cổng như **http** có thể làm manifest dễ đọc hơn và giảm lặp lại số cổng. Tên cổng phải khớp với cổng được khai báo trong Pod template.

## Các loại Service và phạm vi truy cập

### ClusterIP: truy cập nội bộ cluster

ClusterIP là loại Service mặc định. Nó cung cấp địa chỉ IP ảo để các workload trong cluster gọi dịch vụ. Đây là lựa chọn phổ biến cho giao tiếp giữa frontend, API, worker và các dịch vụ nội bộ.

ClusterIP không tự công khai dịch vụ ra Internet. Để người dùng bên ngoài truy cập, có thể dùng Ingress hoặc Gateway API, LoadBalancer hoặc một thành phần edge phù hợp với kiến trúc cluster.

### NodePort: mở cổng trên các node

NodePort mở một cổng trên địa chỉ IP của các node để lưu lượng bên ngoài có thể đi vào Service. Data plane chuyển lưu lượng từ node port đến endpoint của Service. NodePort thường được dùng trong môi trường cần điểm vào đơn giản hoặc làm nền cho một số giải pháp cân bằng tải bên ngoài.

NodePort không tự cung cấp tên miền, TLS hay định tuyến HTTP theo hostname/path. Những chức năng đó cần lớp gateway hoặc proxy phù hợp.

### LoadBalancer: tích hợp bộ cân bằng tải bên ngoài

Service kiểu LoadBalancer yêu cầu môi trường cluster cấp một địa chỉ hoặc bộ cân bằng tải bên ngoài. Khả năng thực hiện phụ thuộc cloud provider, bare-metal load balancer controller hoặc tích hợp của nền tảng.

Client bên ngoài truy cập địa chỉ được cấp; lưu lượng sau đó được chuyển tới các endpoint của Service theo cấu hình. LoadBalancer phù hợp khi cần một điểm vào mạng ngoài cluster cho một dịch vụ cụ thể.

### ExternalName: bí danh DNS cho tên bên ngoài

ExternalName tạo một bản ghi CNAME trỏ đến hostname bên ngoài. Nó không cấp ClusterIP và không tạo proxy chuyển tiếp lưu lượng như Service selector thông thường. Client cần hỗ trợ xử lý CNAME và kết nối đến hostname đích. Khi dùng cho dịch vụ HTTPS, cần xem xét hostname, TLS certificate và SNI.

## Headless Service: khám phá từng endpoint

Một Service headless được khai báo với **clusterIP: None**. Nó không cung cấp ClusterIP ảo để phân phối lưu lượng. Thay vào đó, DNS trả về địa chỉ của các endpoint thuộc Service.

Headless Service phù hợp khi client cần biết từng thành viên của một nhóm, chẳng hạn các node database, broker hoặc workload có định danh ổn định. Nó thường được dùng cùng StatefulSet.

Ví dụ Service headless cho StatefulSet:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: database-peer
  namespace: data
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: peer
      port: 7000
      targetPort: peer
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: data
spec:
  serviceName: database-peer
  replicas: 3
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      containers:
        - name: database
          image: registry.example.com/data/database:v1.0.0
          ports:
            - name: peer
              containerPort: 7000
~~~

Với cấu hình phù hợp, StatefulSet tạo các Pod có định danh ổn định như **database-0**, **database-1** và **database-2**. DNS có thể cung cấp tên theo từng Pod, ví dụ **database-0.database-peer.data.svc.cluster.local**. Tên này gắn với định danh Pod và governing Service, không phụ thuộc IP hiện tại của Pod.

Headless Service không tự cân bằng tải giữa các Pod. Client nhận các địa chỉ endpoint và tự chọn thành viên theo giao thức hoặc logic của ứng dụng. Đây là khác biệt quan trọng so với Service ClusterIP thông thường.

Nếu cần công bố cả endpoint chưa sẵn sàng để các thành viên tìm thấy nhau trong quá trình bootstrap, có thể xem xét **publishNotReadyAddresses: true**. Việc này thay đổi cách công bố endpoint; ứng dụng phải tự phân biệt thành viên đang khởi tạo và thành viên có thể phục vụ yêu cầu.

## Service không có selector

Service thông thường dùng selector để chọn Pod trong cluster. Tuy nhiên, có thể tạo Service không có selector khi muốn cung cấp một tên ổn định cho hệ thống bên ngoài Kubernetes, hoặc khi endpoint được quản lý thủ công.

Trong trường hợp này, người vận hành hoặc controller bên ngoài cần tạo EndpointSlice tương ứng và gắn với Service theo quy ước Kubernetes. Cách làm này hữu ích khi chuyển dần một hệ thống cũ vào cluster hoặc khi ứng dụng cần truy cập một database nằm ngoài Kubernetes.

Không nên tạo selector trống với kỳ vọng Service tự tìm endpoint. Cần có EndpointSlice hợp lệ và cơ chế cập nhật địa chỉ khi endpoint bên ngoài thay đổi.

## Cách lưu lượng được chuyển tới endpoint

Với Service ClusterIP, client thường thực hiện các bước sau:

1. Ứng dụng phân giải tên Service qua DNS, nhận ClusterIP.
2. Client mở kết nối đến ClusterIP và cổng Service.
3. Data plane trên node xử lý lưu lượng, chọn một endpoint phù hợp từ tập endpoint được công bố.
4. Lưu lượng được chuyển tới IP và cổng của Pod đích.
5. Pod xử lý kết nối và trả dữ liệu về client.

Trong nhiều cluster, kube-proxy cài đặt các quy tắc chuyển tiếp để thực hiện Service. Một số nền tảng dùng data plane thay thế, chẳng hạn giải pháp dựa trên eBPF. Chi tiết triển khai khác nhau, nhưng hợp đồng của Service vẫn là cung cấp điểm truy cập ổn định và chuyển lưu lượng đến các endpoint phù hợp.

Cơ chế cân bằng tải Service thường chọn endpoint ở cấp kết nối hoặc luồng mạng. Một kết nối TCP đang mở có thể tiếp tục gắn với một Pod trong suốt thời gian kết nối. Vì vậy, Service không đảm bảo mọi HTTP request trên cùng một kết nối đều được phân phối lại giữa các Pod. Nếu cần phân phối theo request, định tuyến theo nội dung HTTP hoặc retry thông minh, cần thêm proxy, service mesh hoặc gateway có khả năng tương ứng.

Ứng dụng cũng cần xử lý kết nối đang mở tới Pod bị kết thúc. Khi rollout hoặc node gặp sự cố, kết nối có thể bị reset hoặc timeout. Client nên có timeout, retry có giới hạn, backoff và cơ chế xử lý yêu cầu lặp an toàn.

## Service, readiness và thay đổi số bản sao

Service có thể tồn tại trước khi có Pod endpoint. Ví dụ, người vận hành tạo Service trước Deployment; DNS và ClusterIP có thể đã tồn tại, nhưng chưa có endpoint nào để nhận lưu lượng.

Khi Deployment tạo Pod, controller cập nhật EndpointSlice theo label và trạng thái Pod. Readiness probe giúp kubelet xác định container có sẵn sàng nhận yêu cầu hay không. Pod chưa Ready thường không được dùng làm endpoint phục vụ thông thường. Khi Pod trở nên Ready, endpoint có thể được đưa vào tập đích.

Khi scale Deployment từ ba lên năm replicas, hai Pod mới được tạo và sau khi sẵn sàng sẽ tham gia nhóm endpoint. Khi scale xuống hoặc Pod bị thay thế, endpoint tương ứng được cập nhật. Client vẫn gọi cùng tên Service trong suốt quá trình.

Readiness probe cần kiểm tra điều kiện phản ánh khả năng phục vụ thật sự, ví dụ ứng dụng đã mở cổng và hoàn tất khởi tạo cần thiết. Không nên kiểm tra quá sâu mọi phụ thuộc nếu điều đó khiến Pod liên tục bị loại khỏi Service trong khi ứng dụng vẫn có thể phục vụ một phần chức năng. Cần chọn tiêu chí readiness phù hợp với hợp đồng của dịch vụ.

## Chẩn đoán khi Service không truy cập được

Khi client không gọi được Service, hãy kiểm tra lần lượt từ tên đến endpoint và đường mạng:

1. Service có tồn tại trong đúng namespace không?
2. DNS có phân giải tên Service không?
3. Selector của Service có khớp label của Pod không?
4. EndpointSlice có chứa địa chỉ Pod mong muốn không?
5. Pod có Ready và ứng dụng có lắng nghe đúng targetPort không?
6. NetworkPolicy, firewall hoặc data plane có chặn lưu lượng không?
7. Ứng dụng có phản hồi đúng giao thức và cổng không?

Các lệnh hữu ích:

~~~bash
# Kiểm tra Service và ClusterIP
kubectl get svc -n shop
kubectl describe svc catalog -n shop

# Kiểm tra label của Pod và selector
kubectl get pods -n shop --show-labels
kubectl get svc catalog -n shop -o yaml

# Kiểm tra EndpointSlice
kubectl get endpointslices -n shop -l kubernetes.io/service-name=catalog -o yaml

# Kiểm tra trạng thái sẵn sàng của Pod
kubectl get pods -n shop -o wide
kubectl describe pod <pod-name> -n shop

# Kiểm tra DNS từ một Pod có công cụ phù hợp
kubectl exec -n shop <client-pod> -- nslookup catalog.shop.svc.cluster.local
~~~

Một số dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| DNS không phân giải được tên Service | Sai tên hoặc namespace, DNS cluster lỗi, Pod dùng cấu hình DNS không phù hợp | Kiểm tra Service, CoreDNS và DNS config của Pod |
| Service có ClusterIP nhưng không có endpoint | Selector không khớp label, Pod chưa tồn tại hoặc chưa Ready | Kiểm tra selector, label và EndpointSlice |
| Endpoint có địa chỉ nhưng kết nối timeout | NetworkPolicy, route, firewall hoặc data plane có vấn đề | Kiểm tra policy, CNI và kết nối giữa node |
| Kết nối bị từ chối | Ứng dụng không lắng nghe targetPort hoặc dùng sai giao thức | Kiểm tra port, log ứng dụng và cấu hình container |
| Chỉ một số client gặp lỗi | DNS cache, network policy theo nguồn, session affinity hoặc đường mạng khác nhau | So sánh DNS, nguồn kết nối và cấu hình client |

Nếu Pod chạy nhưng chưa Ready, cần xem readiness probe và log ứng dụng. Nếu Service không có endpoint, việc kiểm tra ClusterIP đơn thuần không đủ để xác định nguyên nhân.

## Nguyên tắc thiết kế service discovery

- Dùng Service để client truy cập nhóm Pod bằng tên ổn định, không lưu cứng IP Pod.
- Dùng selector rõ ràng và thống nhất với label của Pod template.
- Dùng EndpointSlice để quan sát tập endpoint thực tế và điều kiện sẵn sàng.
- Dùng DNS ngắn trong cùng namespace và DNS đầy đủ khi cần gọi dịch vụ ở namespace khác.
- Chọn ClusterIP cho giao tiếp nội bộ, headless Service khi client cần khám phá từng endpoint, và NodePort/LoadBalancer hoặc Gateway cho nhu cầu truy cập bên ngoài.
- Dùng readiness probe phản ánh khả năng phục vụ và kiểm tra luồng cập nhật endpoint khi scale hoặc rollout.
- Hiểu rõ port và targetPort để tránh Service trỏ sai cổng của ứng dụng.
- Thiết kế timeout, retry và xử lý lỗi kết nối vì endpoint và Pod có thể thay đổi trong lúc client đang hoạt động.
- Chỉ dùng ExternalName hoặc Service không selector khi hiểu rõ cách DNS và endpoint được quản lý.

Service tạo ra một lớp định danh ổn định giữa client và các bản sao workload. Pod có thể được tạo lại, chuyển node hoặc thay đổi IP mà client vẫn gọi cùng một tên dịch vụ. Khi kết hợp Service, EndpointSlice, DNS và readiness, Kubernetes giúp các ứng dụng tìm thấy nhau và duy trì giao tiếp trong suốt quá trình mở rộng, cập nhật và tự phục hồi.
