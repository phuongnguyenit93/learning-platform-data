# Phân biệt địa chỉ logic của dịch vụ với địa chỉ đầu cuối đang phục vụ

## 1. Hai loại địa chỉ giải quyết hai nhu cầu khác nhau

Trong một cluster Kubernetes, ứng dụng gọi dịch vụ thường cần một địa chỉ ổn định, trong khi các Pod thực thi dịch vụ có thể được tạo, xóa, thay thế hoặc chuyển node liên tục. Nếu client phải tự lưu IP của từng Pod, mỗi lần rollout hoặc tự phục hồi đều có thể làm cấu hình client lỗi thời.

Kubernetes giải quyết vấn đề này bằng cách tách **địa chỉ logic của Service** khỏi **địa chỉ đầu cuối thực tế đang phục vụ**:

- **Địa chỉ logic (service address):** tên DNS và, với Service có ClusterIP, địa chỉ IP ảo ổn định mà client sử dụng để gọi một dịch vụ. Địa chỉ này đại diện cho dịch vụ và che giấu việc Pod phía sau thay đổi.
- **Địa chỉ đầu cuối (endpoint address):** địa chỉ IP và cổng của từng backend đủ điều kiện nhận lưu lượng tại một thời điểm, thường là Pod IP cùng target port. Các địa chỉ này có thể thay đổi khi Pod được tạo, xóa, thay thế hoặc chuyển sang trạng thái không sẵn sàng.

Ví dụ, client gọi `orders.production.svc.cluster.local:80`. Tên DNS này phân giải tới ClusterIP của Service `orders`. Cơ chế chuyển tiếp lưu lượng của cluster chọn một endpoint phù hợp, chẳng hạn `10.244.2.17:8080` hoặc `10.244.3.21:8080`. Client giữ nguyên địa chỉ Service trong khi danh sách Pod phía sau có thể thay đổi.

Có thể hình dung luồng như sau:

```mermaid
flowchart LR
    C[Client trong cluster] -->|orders.production.svc:80| DNS[Cluster DNS]
    DNS -->|ClusterIP 10.96.40.12| S[Service orders]
    S --> DP[Service data path]
    DP --> E1[Endpoint 10.244.2.17:8080]
    DP --> E2[Endpoint 10.244.3.21:8080]
    DP --> E3[Endpoint 10.244.4.8:8080]
    E1 --> P1[Pod orders A]
    E2 --> P2[Pod orders B]
    E3 --> P3[Pod orders C]
```

Địa chỉ Service là điểm gọi ổn định. Endpoint là đích mà data path có thể chọn để xử lý một kết nối hoặc luồng lưu lượng. Service không phải là một tiến trình hay một container đang lắng nghe trên ClusterIP; nó là một API abstraction được DNS và cơ chế chuyển tiếp của cluster hiện thực hóa.

## 2. Service cung cấp địa chỉ logic như thế nào?

Một Service là Kubernetes API object mô tả một nhóm backend và cách client truy cập nhóm đó. Với Service thông thường kiểu `ClusterIP`, control plane cấp một IP ảo từ dải Service CIDR. IP này được giữ ổn định trong vòng đời của Service, kể cả khi các Pod backend thay đổi.

Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Các trường quan trọng:

| Trường | Vai trò |
|---|---|
| `metadata.name` và `namespace` | Tạo tên Service trong phạm vi namespace |
| `spec.type` | Chọn cách công bố dịch vụ, ví dụ ClusterIP, NodePort hoặc LoadBalancer |
| `spec.clusterIP` | IP ảo được cấp cho Service kiểu ClusterIP |
| `spec.selector` | Chọn các Pod backend theo label |
| `spec.ports[].port` | Cổng mà client gọi trên Service |
| `spec.ports[].targetPort` | Cổng đích trên endpoint/Pod |
| `spec.ports[].protocol` | Giao thức, thường là TCP nếu không khai báo |

Trong ví dụ, client gọi cổng 80 của Service. Service chuyển tiếp tới cổng có tên `http` trên Pod phù hợp; nếu container khai báo cổng tên `http` là 8080, endpoint sẽ dùng cổng 8080. `containerPort` trong Pod template giúp khai báo và đặt tên cổng cho mục đích tham chiếu, nhưng tự nó không mở firewall hay tạo Service.

### Tên DNS của Service

Cluster DNS, thường được triển khai bằng CoreDNS, tạo bản ghi cho Service. Tên đầy đủ thường có dạng:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

Với ví dụ trên:

```text
orders.production.svc.cluster.local
```

Client trong cùng namespace thường có thể gọi bằng tên ngắn `orders`; client ở namespace khác có thể dùng `orders.production` hoặc tên đầy đủ. Tên cluster domain có thể được cấu hình khác `cluster.local`, nên cần dùng domain thực tế của cluster.

Với Service ClusterIP thông thường, DNS trả về địa chỉ ClusterIP. Client không cần biết Pod IP nào đang tồn tại. Địa chỉ IP ảo này thường được xử lý bởi kube-proxy hoặc một cơ chế data path tương đương do nền tảng mạng cung cấp.

## 3. Endpoint và EndpointSlice chứa địa chỉ backend thực tế

Service selector xác định nhóm Pod theo label. EndpointSlice controller theo dõi Service và các Pod phù hợp, sau đó tạo hoặc cập nhật EndpointSlice để mô tả các endpoint. EndpointSlice là API được dùng để biểu diễn danh sách backend theo từng nhóm nhỏ và có thể mở rộng tốt hơn API Endpoints cũ.

Một EndpointSlice thường chứa:

- `addressType`: loại địa chỉ, thường là IPv4 hoặc IPv6.
- `endpoints[].addresses`: địa chỉ IP của endpoint, thường là Pod IP.
- `endpoints[].conditions`: các điều kiện như ready, serving và terminating.
- `ports`: cổng và giao thức của endpoint tương ứng với Service port.

Ví dụ rút gọn về EndpointSlice được Kubernetes tạo từ các Pod khớp selector:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-abcde
  namespace: production
  labels:
    kubernetes.io/service-name: orders
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.244.2.17
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      name: orders-7b8c9d-abcde
  - addresses:
      - 10.244.3.21
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      name: orders-7b8c9d-fghij
```

Đây là dữ liệu discovery do controller quản lý; người vận hành thường đọc nó để chẩn đoán thay vì tự sửa EndpointSlice được sinh từ Service selector.

`addresses` mô tả các địa chỉ backend. `ports.port` là cổng đích được dùng cho các endpoint trong slice. Địa chỉ backend thường là Pod IP, không phải ClusterIP của Service và cũng không nhất thiết là IP của node đang chạy Pod.

EndpointSlice có thể chia danh sách endpoint thành nhiều object. Không nên giả định một Service chỉ có một EndpointSlice hoặc chỉ có một IP backend. Khi chẩn đoán, hãy truy vấn tất cả EndpointSlice mang label `kubernetes.io/service-name` tương ứng.

### Service selector và Pod labels

Để controller tự động tạo endpoint, selector của Service phải khớp label trên Pod template. Ví dụ Service có selector `app: orders`, còn Pod cần có label tương ứng:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: example/orders:1.4.0
          ports:
            - name: http
              containerPort: 8080
```

Nếu label trên Pod không khớp selector, Service có thể vẫn tồn tại và DNS vẫn phân giải ClusterIP, nhưng không có endpoint backend nào được chọn. Đây là nguyên nhân phổ biến của tình trạng client kết nối được tới địa chỉ logic nhưng không nhận được phản hồi từ ứng dụng.

Service không có selector cũng hợp lệ. Trong trường hợp đó, Kubernetes không tự chọn Pod để tạo endpoint; người vận hành hoặc controller bên ngoài phải quản lý EndpointSlice phù hợp. Cách này có thể dùng để đại diện cho dịch vụ nằm ngoài cluster hoặc backend không phải Pod.

## 4. Địa chỉ Service và địa chỉ endpoint thay đổi theo những cách nào?

Sự khác nhau thể hiện rõ khi workload được rollout hoặc tự phục hồi:

| Sự kiện | Địa chỉ Service | Địa chỉ endpoint |
|---|---|---|
| Tạo thêm replica | Thường giữ nguyên | Thêm Pod IP mới sau khi Pod được tạo và đủ điều kiện |
| Xóa một Pod | Thường giữ nguyên | Endpoint của Pod bị loại hoặc chuyển condition trong quá trình kết thúc |
| Container trong Pod bị restart | Thường giữ nguyên | Pod IP thường giữ nguyên vì Pod object và sandbox mạng vẫn tồn tại; nếu sandbox mạng bị tạo lại, địa chỉ có thể được cấp lại tùy CNI |
| Pod bị thay thế bằng object mới | Thường giữ nguyên | Endpoint cũ được gỡ, endpoint mới được thêm với Pod IP mới |
| Rollout sang image mới | Thường giữ nguyên | Endpoint thay đổi theo tiến độ và readiness của các Pod mới/cũ |
| Thay đổi selector của Service | Địa chỉ logic thường giữ nguyên | Tập endpoint được tính lại theo selector mới |
| Xóa rồi tạo lại Service | Có thể được cấp ClusterIP khác | Endpoint được xây dựng lại từ backend được chọn |

Không nên lưu Pod IP lâu dài trong cấu hình client hoặc file cấu hình ứng dụng. Pod IP là chi tiết của backend và có thể đổi khi Pod được thay thế. Client nên sử dụng tên DNS hoặc ClusterIP của Service để giữ kết nối logic ổn định.

Cũng cần hiểu giới hạn của tính ổn định: ClusterIP ổn định trong vòng đời Service, không phải một IP cố định vĩnh viễn sau khi xóa rồi tạo lại object. Nếu ứng dụng bên ngoài cluster cần địa chỉ công khai lâu dài, cần xem xét cơ chế công bố như LoadBalancer, Ingress hoặc Gateway cùng DNS bên ngoài.

## 5. Readiness quyết định endpoint có đủ điều kiện nhận traffic hay không

Có endpoint trong danh sách không đồng nghĩa Pod chắc chắn đang phục vụ request. EndpointSlice cung cấp các condition để thể hiện tình trạng backend:

- `ready`: endpoint sẵn sàng nhận traffic theo cách Service sử dụng endpoint thông thường.
- `serving`: endpoint có đang phục vụ hay không; hữu ích khi endpoint đang trong quá trình terminating.
- `terminating`: endpoint đang kết thúc.

Với Pod được quản lý bởi EndpointSlice controller, readiness của Pod thường ảnh hưởng đến `ready` của endpoint. Nếu readiness probe thất bại, Pod có thể vẫn ở phase `Running` nhưng không còn Ready; endpoint đó thường không được chọn cho lưu lượng mới.

Ví dụ, Deployment yêu cầu ba replica nhưng chỉ hai Pod vượt qua readiness probe. Service vẫn có ClusterIP và DNS bình thường, song chỉ hai endpoint đủ điều kiện nhận traffic. Client gọi địa chỉ logic không cần biết Pod thứ ba đang lỗi; cơ chế chuyển tiếp chỉ nên chọn backend đủ điều kiện.

Có một số điểm cần lưu ý:

- `readinessProbe` kiểm tra khả năng nhận lưu lượng của container. Nó không tự kiểm tra mọi luồng nghiệp vụ nếu endpoint probe được thiết kế quá đơn giản.
- `publishNotReadyAddresses: true` trên Service thay đổi hành vi công bố endpoint chưa Ready; tùy chọn này thường phục vụ các hệ thống peer discovery cần nhìn thấy Pod trước khi chúng Ready.
- Endpoint đang terminating có thể được biểu diễn với `terminating: true`; `ready` thường là false, trong khi `serving` có thể cho biết endpoint còn đang phục vụ hay không.
- Quá trình cập nhật EndpointSlice và data path có độ trễ ngắn. Ứng dụng vẫn cần xử lý kết nối đang tồn tại và request đến trong lúc rollout hoặc shutdown.

Không nên chỉ đếm số Pod `Running` để kết luận Service có đủ backend. Hãy kiểm tra Pod condition, EndpointSlice conditions và request thực tế.

## 6. Service type và cách công bố địa chỉ logic

Các Service type thay đổi cách client tiếp cận địa chỉ logic; chúng không làm thay đổi nguyên tắc rằng backend thực tế có thể là một tập endpoint động.

| Service type | Địa chỉ/điểm truy cập logic | Backend |
|---|---|---|
| `ClusterIP` | ClusterIP và DNS nội bộ | Endpoint được chọn từ EndpointSlice |
| `NodePort` | Node IP cùng node port, ngoài ClusterIP/DNS nội bộ | Endpoint của Service |
| `LoadBalancer` | Địa chỉ IP hoặc hostname của load balancer ngoài cluster, ngoài ClusterIP nội bộ | Endpoint của Service, tùy triển khai cloud/provider |
| `ExternalName` | DNS CNAME trỏ tới hostname bên ngoài | Không tạo ClusterIP hay EndpointSlice backend theo cách Service selector thông thường |

### ClusterIP

Đây là kiểu mặc định cho giao tiếp nội bộ cluster. Client gọi ClusterIP hoặc tên DNS. Data path chuyển tiếp kết nối tới một endpoint phù hợp.

### NodePort

Kubernetes cấp một cổng trên các node để client bên ngoài có thể truy cập Service. ClusterIP vẫn tồn tại cho giao tiếp nội bộ. Địa chỉ node cùng node port là điểm vào bổ sung; backend cuối cùng vẫn là endpoint của Service.

### LoadBalancer

Nền tảng cloud hoặc bộ điều khiển load balancer có thể cấp một địa chỉ IP/hostname bên ngoài. Client ngoài cluster gọi địa chỉ này; lưu lượng được chuyển tới Service và backend theo cách triển khai của provider. Địa chỉ load balancer là điểm truy cập logic ở biên, còn EndpointSlice vẫn mô tả các endpoint phía sau.

### ExternalName

`ExternalName` tạo bản ghi CNAME trong DNS của cluster trỏ tới hostname bên ngoài, ví dụ một database managed. Service loại này không có ClusterIP và không tự tạo EndpointSlice chứa Pod IP. Đây là bí danh DNS, không phải cơ chế proxy traffic qua ClusterIP.

## 7. Headless Service: khi DNS trả về endpoint thay vì ClusterIP

Một headless Service được khai báo bằng `clusterIP: None`. Kubernetes không cấp ClusterIP ảo cho Service. Với headless Service có selector, DNS có thể trả về địa chỉ của các endpoint phù hợp thay vì một VIP duy nhất.

Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: database
  namespace: production
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: client
      port: 5432
      targetPort: 5432
```

Khi client truy vấn `database.production.svc.cluster.local`, DNS có thể trả về nhiều địa chỉ Pod backend. Client hoặc thư viện discovery sẽ cần xử lý danh sách địa chỉ, chọn endpoint và thích ứng khi danh sách thay đổi.

Headless Service thường hữu ích cho StatefulSet hoặc hệ thống cần khám phá từng thành viên. StatefulSet có thể kết hợp governing Service để tạo DNS ổn định theo từng Pod, ví dụ `database-0.database.production.svc.cluster.local`, trong khi địa chỉ IP của Pod vẫn có thể thay đổi sau khi Pod được tạo lại.

Với headless Service, cần đặc biệt chú ý DNS cache. Client giữ kết quả DNS quá lâu có thể tiếp tục dùng Pod IP đã không còn hợp lệ. TTL của bản ghi, cache trong runtime và cách client thử lại cần phù hợp với nhịp thay đổi endpoint.

## 8. Data path chuyển từ địa chỉ logic tới endpoint ra sao?

ClusterIP là địa chỉ ảo; cách lưu lượng được chuyển tới backend phụ thuộc triển khai mạng của cluster. Trong Kubernetes truyền thống, kube-proxy theo dõi Service và EndpointSlice rồi cài quy tắc chuyển tiếp trên node, chẳng hạn iptables hoặc IPVS. Một số nền tảng dùng eBPF hoặc cơ chế tương đương để thay thế kube-proxy.

Ở mức khái quát:

1. Client mở kết nối tới ClusterIP và Service port.
2. Data path trên node nhận diện Service và tìm endpoint đủ điều kiện.
3. Kết nối được chuyển tới Pod IP và target port đã chọn, có thể kèm NAT hoặc xử lý cân bằng tải tương ứng.
4. Phản hồi quay về client qua data path và cơ chế mạng của cluster.

Không nên suy luận rằng mọi request đều đi qua kube-apiserver hoặc CoreDNS. API server và DNS giúp công bố/duy trì cấu hình discovery; chúng không nằm trên đường xử lý từng packet ứng dụng thông thường. Data path có thể tiếp tục chuyển tiếp bằng quy tắc đã cài đặt ngay cả khi control plane tạm thời không sẵn sàng, tùy nền tảng và tình trạng node.

DNS cũng không phải load balancer của từng request đối với Service ClusterIP thông thường. DNS thường trả về ClusterIP; việc chọn Pod endpoint diễn ra ở data path khi kết nối được xử lý. Với headless Service, DNS trả về endpoint addresses và client có thể tự lựa chọn backend.

## 9. Chẩn đoán khi Service có địa chỉ nhưng không truy cập được

Khi client báo lỗi kết nối, hãy đi từ địa chỉ logic tới backend theo từng lớp. Không nên bắt đầu bằng việc thay Pod IP trong cấu hình client vì điều đó có thể che giấu nguyên nhân discovery.

### Bước 1: Xác nhận Service tồn tại và cấu hình đúng

```bash
# Xem Service, type, ClusterIP và port
kubectl get service orders -n production -o wide

# Xem toàn bộ cấu hình và event liên quan
kubectl describe service orders -n production

# Xem YAML đã được API lưu
kubectl get service orders -n production -o yaml
```

Kiểm tra Service có đúng namespace, selector, port, targetPort và protocol hay không. Client ở namespace khác cần gọi đúng tên namespace. Với Service kiểu LoadBalancer, kiểm tra trạng thái địa chỉ bên ngoài và điều kiện do provider công bố.

### Bước 2: Kiểm tra DNS

Từ một Pod có công cụ DNS, kiểm tra tên Service:

```bash
# Kiểm tra phân giải tên ngắn trong cùng namespace
nslookup orders

# Kiểm tra tên có namespace
nslookup orders.production

# Kiểm tra tên đầy đủ
nslookup orders.production.svc.cluster.local
```

Nếu DNS không phân giải được, kiểm tra CoreDNS, cấu hình DNS của Pod, search domain, cluster domain và network policy cho phép truy cập DNS. Nếu DNS trả về ClusterIP đúng, điều đó chỉ xác nhận discovery tên; chưa chứng minh endpoint hoặc data path hoạt động.

### Bước 3: Kiểm tra EndpointSlice

```bash
# Xem tất cả EndpointSlice thuộc Service orders
kubectl get endpointslices \
  -n production \
  -l kubernetes.io/service-name=orders \
  -o wide

# Xem địa chỉ, port và condition đầy đủ
kubectl get endpointslices \
  -n production \
  -l kubernetes.io/service-name=orders \
  -o yaml

# Xem Pod labels và readiness
kubectl get pods -n production -l app=orders -o wide
```

Nếu Service có selector nhưng không có endpoint, kiểm tra:

- Selector của Service có khớp label thực tế của Pod không?
- Pod có tồn tại trong đúng namespace không?
- Pod có Ready hay đang bị loại khỏi tập endpoint sẵn sàng?
- Pod có đang terminating hoặc bị đánh dấu không phục vụ không?
- `targetPort` có tham chiếu đúng tên cổng và container port không?

Nếu Service không có selector, xác minh EndpointSlice được quản lý riêng có tồn tại, có label `kubernetes.io/service-name` chính xác, đúng address type, port và địa chỉ backend hay không.

### Bước 4: Kiểm tra kết nối tới endpoint

Khi đã biết Pod IP và target port, thử kiểm tra kết nối trực tiếp từ một Pod chẩn đoán trong cùng network context. Nếu endpoint trực tiếp cũng không truy cập được, điều tra ứng dụng, container port, NetworkPolicy, CNI và đường đi giữa node. Nếu endpoint trực tiếp hoạt động nhưng Service IP không hoạt động, tập trung kiểm tra kube-proxy hoặc data path tương đương, rule trên node, Service CIDR và trạng thái đồng bộ EndpointSlice.

### Bước 5: Kiểm tra ứng dụng và readiness

Đọc logs, restart count, probe và metrics của Pod. Một ứng dụng có thể lắng nghe trên `127.0.0.1` thay vì `0.0.0.0`, khiến kết nối từ Pod khác không tới được. Cổng ứng dụng thực tế có thể không khớp `targetPort`; hoặc process chưa sẵn sàng dù container đang Running.

## 10. Các kiểu lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Nơi kiểm tra trước |
|---|---|---|
| DNS không tìm thấy Service | Sai tên/namespace, CoreDNS hoặc cấu hình DNS lỗi | `kubectl get svc`, truy vấn DNS, CoreDNS logs |
| DNS trả ClusterIP nhưng kết nối timeout | Không có endpoint Ready, data path hoặc NetworkPolicy chặn | EndpointSlice, Pod conditions, network policy, kube-proxy/eBPF |
| Service có ClusterIP nhưng không có endpoint | Selector không khớp, Pod chưa Ready, không có Pod hoặc Service không selector mà thiếu EndpointSlice | Service selector, Pod labels, EndpointSlice |
| Endpoint tồn tại nhưng connection refused | Ứng dụng không lắng nghe, targetPort sai, container chưa sẵn sàng | Pod spec, process/listening port, logs và probe |
| Một số request thành công, một số thất bại | Một phần endpoint lỗi hoặc không đồng nhất cấu hình | Từng EndpointSlice endpoint, Pod logs, readiness và rollout |
| Sau rollout client dùng Pod IP cũ bị lỗi | Client hard-code hoặc cache endpoint quá lâu | Cấu hình client, DNS cache, Service usage |
| Headless Service trả nhiều IP nhưng có IP không dùng được | Endpoint cũ, readiness/termination hoặc client cache | EndpointSlice conditions, DNS TTL, retry logic |
| ExternalName không truy cập được | CNAME đích không phân giải hoặc mạng không tới hostname ngoài | DNS từ client, external DNS và egress policy |

Một Service có địa chỉ logic hợp lệ nhưng không có backend phù hợp là tình huống hoàn toàn có thể xảy ra. Tương tự, EndpointSlice có thể chứa địa chỉ nhưng ứng dụng tại endpoint vẫn không phản hồi đúng. Discovery cung cấp thông tin về đích; nó không đảm bảo chất lượng nghiệp vụ của backend.

## 11. Tình huống thực hành: địa chỉ Service ổn định qua rollout

Một Deployment `catalog` ban đầu có hai Pod:

- `10.244.1.10:8080`
- `10.244.2.14:8080`

Service `catalog` có ClusterIP `10.96.18.30`, port 80 và targetPort 8080. Client gọi `catalog.production.svc.cluster.local:80`.

Khi rollout phiên bản mới, Kubernetes tạo Pod mới và chờ readiness thành công. Trong thời gian chuyển đổi:

1. DNS của Service vẫn trả về ClusterIP `10.96.18.30`.
2. EndpointSlice được cập nhật khi Pod mới đủ điều kiện phục vụ.
3. Pod cũ chuyển sang terminating và endpoint tương ứng không còn được chọn cho kết nối mới theo điều kiện của data path.
4. Sau khi rollout hoàn tất, EndpointSlice chứa các Pod mới, ví dụ `10.244.3.7:8080` và `10.244.4.9:8080`.
5. Client tiếp tục gọi cùng tên Service và cùng port 80; client không cần biết Pod IP đã đổi.

Nếu client lưu cứng `10.244.1.10`, nó có thể tiếp tục gọi Pod cũ đã bị xóa. Nếu client gọi tên Service, việc thay backend được Kubernetes và data path xử lý theo cấu hình mới.

Bài học vận hành là giữ địa chỉ logic trong cấu hình client, theo dõi endpoint để hiểu backend thực tế và thiết kế client có timeout/retry phù hợp khi endpoint thay đổi.

## 12. Nguyên tắc thiết kế và vận hành

- Dùng DNS name hoặc địa chỉ Service làm điểm gọi ổn định cho workload trong cluster; tránh lưu cứng Pod IP.
- Khai báo selector nhất quán với label trong Pod template. Khi đổi label hoặc selector, kiểm tra EndpointSlice sau thay đổi.
- Đặt `port` và `targetPort` rõ ràng; ưu tiên đặt tên cổng nhất quán khi dùng nhiều cổng hoặc nhiều container.
- Thiết kế readiness probe phản ánh khả năng nhận traffic. Đừng để endpoint không khỏe tiếp tục được chọn chỉ vì container đang Running.
- Dùng headless Service khi client cần khám phá từng thành viên; thiết kế DNS cache, retry và xử lý IP thay đổi trong client.
- Với Service không selector hoặc backend ngoài cluster, quản lý EndpointSlice rõ ràng và theo dõi tính hợp lệ của địa chỉ.
- Khi rollout, phối hợp readiness, graceful termination và timeout của client để giảm lỗi trong giai đoạn endpoint thay đổi.
- Giám sát cả Service-level metrics và từng endpoint: tỷ lệ request thành công, độ trễ, lỗi kết nối, số endpoint Ready/Serving và thay đổi EndpointSlice.

## 13. Tự kiểm tra

1. Vì sao ClusterIP có thể giữ nguyên khi các Pod backend bị thay thế?
2. Phân biệt `port` và `targetPort` trong Service. Nếu Service port là 80 và targetPort là 8080, client nên gọi cổng nào?
3. EndpointSlice cung cấp thông tin gì mà Service object không liệt kê trực tiếp?
4. Service có ClusterIP và DNS phân giải đúng nhưng không có endpoint Ready. Client có thể gặp hiện tượng gì?
5. Vì sao Pod `Running` chưa chắc được đưa vào tập endpoint sẵn sàng?
6. Headless Service khác Service ClusterIP thông thường ở cách DNS trả kết quả như thế nào?
7. Khi Service không có selector, ai chịu trách nhiệm cung cấp endpoint?
8. Nếu endpoint trực tiếp truy cập được nhưng ClusterIP không truy cập được, nên tập trung kiểm tra lớp nào?

**Gợi ý trả lời:**

1. ClusterIP đại diện cho Service object và không phụ thuộc vòng đời của từng Pod; EndpointSlice controller cập nhật danh sách backend khi Pod thay đổi.
2. `port` là cổng client gọi trên Service; `targetPort` là cổng đích trên endpoint. Client gọi cổng 80.
3. EndpointSlice liệt kê địa chỉ backend, address type, port và condition ready/serving/terminating của endpoint.
4. Client có thể gặp timeout hoặc lỗi không có backend để chuyển tiếp, dù DNS và ClusterIP vẫn đúng.
5. `Running` chỉ mô tả phase của Pod; readiness probe, readiness gate hoặc quá trình terminating có thể khiến endpoint chưa đủ điều kiện nhận traffic.
6. Service ClusterIP thông thường phân giải DNS tới một VIP; headless Service không có VIP và DNS có thể trả về các địa chỉ endpoint.
7. Người vận hành hoặc controller bên ngoài cần quản lý EndpointSlice phù hợp.
8. Kiểm tra Service data path như kube-proxy hoặc eBPF, rule chuyển tiếp trên node, Service CIDR và trạng thái đồng bộ EndpointSlice.
