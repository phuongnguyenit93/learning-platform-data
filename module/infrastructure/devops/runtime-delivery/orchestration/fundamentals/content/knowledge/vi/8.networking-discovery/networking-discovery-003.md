# Khám phá dịch vụ bằng DNS hoặc cơ chế đăng ký dịch vụ

## Vì sao workload cần khám phá dịch vụ?

Trong một cluster, Pod có vòng đời ngắn và địa chỉ IP có thể thay đổi khi Pod được tạo lại, được lập lịch trên node khác hoặc thay thế trong một lần rollout. Nếu ứng dụng lưu cứng IP của từng Pod, một lần triển khai hoặc tự phục hồi có thể làm các client tiếp tục gọi đến địa chỉ không còn hợp lệ. Vì vậy, workload cần một cách tìm dịch vụ theo danh tính ổn định, đồng thời cập nhật được tập địa chỉ của các instance đang có khả năng phục vụ.

**Service discovery (khám phá dịch vụ)** là quá trình để một client tìm ra địa chỉ và thông tin kết nối của dịch vụ mà nó cần sử dụng. Trong Kubernetes, Service kết hợp với DNS nội bộ và EndpointSlice tạo ra cơ chế khám phá động: client gọi theo tên dịch vụ, còn cluster theo dõi các endpoint tương ứng với những Pod phù hợp. Ở hệ thống phân tán rộng hơn, một service registry có thể lưu thông tin instance để client hoặc proxy tra cứu khi cần kết nối.

Khám phá dịch vụ trả lời câu hỏi “dịch vụ ở đâu và có những instance nào?”. Nó liên quan đến nhưng khác với cân bằng tải, xác thực, mã hóa kênh và kiểm soát quyền truy cập. DNS có thể cung cấp tên hoặc địa chỉ, Service dataplane có thể phân phối kết nối, còn ứng dụng và hạ tầng vẫn cần bảo vệ luồng giao tiếp.

## Danh tính ổn định của Service trong Kubernetes

Một Service cung cấp một điểm truy cập logic cho nhóm Pod. Thay vì gọi trực tiếp IP của Pod, client kết nối đến tên Service và cổng được khai báo. Ví dụ, Service `catalog` trong namespace `production` có thể đại diện cho nhiều Pod cùng mang label `app: catalog`.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Pod đích có thể khai báo cổng tên `http`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: production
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
        - name: api
          image: registry.example.com/catalog:2.0.0
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /ready
              port: http
```

Service chọn Pod qua `spec.selector`. EndpointSlice controller quan sát Service và các Pod phù hợp, sau đó duy trì những EndpointSlice chứa địa chỉ và thông tin endpoint. Pod chưa sẵn sàng vẫn có thể xuất hiện trong EndpointSlice với điều kiện `ready: false`, nhưng thường không được Service dataplane chọn để nhận lưu lượng thông thường; readiness condition vì vậy ảnh hưởng đến nơi client có thể được định tuyến. Service có thể tồn tại ngay cả khi chưa có Pod phù hợp, nhưng khi đó chưa có endpoint sẵn sàng để nhận lưu lượng.

`port` là cổng mà client dùng khi truy cập Service; `targetPort` là cổng trên endpoint Pod. Trong ví dụ, client kết nối cổng 80 của Service, còn lưu lượng được chuyển đến cổng 8080 có tên `http` trên Pod. Dùng tên cổng giúp cấu hình Service dễ đọc và giảm phụ thuộc vào số cổng lặp lại ở nhiều manifest.

## DNS nội bộ của Kubernetes

Kubernetes thường triển khai DNS cluster thông qua CoreDNS. DNS service trong cluster cho phép Pod phân giải tên Service thành địa chỉ tương ứng. Cluster domain mặc định thường là `cluster.local`, nhưng có thể được cấu hình khác tùy môi trường.

Tên đầy đủ của Service theo dạng:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

Với Service `catalog` trong namespace `production`, tên đầy đủ mặc định là:

```text
catalog.production.svc.cluster.local
```

Các dạng tên thường dùng:

| Tên được truy vấn từ Pod | Phạm vi và ý nghĩa |
|---|---|
| `catalog` | Tên ngắn; thường tìm Service trong namespace hiện tại theo search domain của Pod |
| `catalog.production` | Tên Service trong namespace `production` |
| `catalog.production.svc` | Tên Service có phần loại tài nguyên `svc` |
| `catalog.production.svc.cluster.local` | Tên miền đầy đủ (FQDN) theo cluster domain mặc định |

Nếu client và Service ở cùng namespace, dùng tên ngắn thường thuận tiện. Khi gọi qua namespace khác, nên nêu namespace để tránh phân giải nhầm một Service trùng tên trong namespace hiện tại. Với cấu hình cần rõ ràng giữa nhiều môi trường, FQDN giúp thể hiện chính xác đích kết nối.

Trong một Pod, cấu hình DNS thường được kubelet thiết lập để truy vấn DNS service của cluster và thêm search domains tương ứng với namespace. Vì vậy, một truy vấn tên ngắn có thể được thử qua nhiều hậu tố tìm kiếm. Cách phân giải cụ thể phụ thuộc `dnsPolicy`, `dnsConfig`, cluster domain và cấu hình resolver của container.

## DNS trả về gì cho từng loại Service?

Kết quả DNS phụ thuộc loại Service và cách Service được cấu hình.

### ClusterIP Service

Với Service thông thường có ClusterIP, truy vấn bản ghi A hoặc AAAA cho tên Service trả về địa chỉ IP ảo của Service (nếu họ địa chỉ tương ứng được hỗ trợ). Client kết nối đến IP này; dataplane của cluster chuyển kết nối đến một endpoint phù hợp. DNS ở đây cung cấp điểm truy cập ổn định, còn việc phân phối kết nối do cơ chế Service networking thực hiện.

```bash
# Tra cứu tên Service từ trong Pod
nslookup catalog.production.svc.cluster.local

# Có thể dùng công cụ DNS khác nếu image có sẵn
dig catalog.production.svc.cluster.local
```

IP ClusterIP không phải IP của một Pod cụ thể. Khi replica thay đổi, tên Service và ClusterIP thường vẫn ổn định trong vòng đời Service; EndpointSlice cập nhật tập Pod đích phía sau.

### Headless Service

Khi đặt `clusterIP: None`, Service trở thành headless Service. Kubernetes không cấp một ClusterIP để đại diện cho nhóm endpoint. DNS có thể trả về địa chỉ của các endpoint Pod phù hợp thay vì một IP ảo duy nhất.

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

Headless Service thường dùng với StatefulSet hoặc ứng dụng cần khám phá từng instance. Mỗi endpoint có thể được phân giải thành địa chỉ riêng; client có thể tự chọn instance, giữ kết nối đến một replica cụ thể hoặc thực hiện logic phân phối tải ở tầng ứng dụng. Điều này khác với ClusterIP Service, nơi client thường chỉ cần gọi một địa chỉ logic.

Với StatefulSet kết hợp headless Service, các Pod có thể có DNS identity ổn định theo tên Pod, ordinal và subdomain của Service. Ví dụ dạng tên thường gặp là `database-0.database.production.svc.cluster.local`. Cách này hữu ích khi các thành viên có danh tính riêng, chẳng hạn cụm database hoặc hệ thống lưu trữ phân tán.

### Bản ghi SRV cho cổng có tên

Nếu Service khai báo cổng có tên và giao thức phù hợp, DNS có thể cung cấp bản ghi SRV để client tìm cả cổng lẫn tên đích. Với cổng tên `http` và giao thức TCP, tên truy vấn có dạng:

```text
_http._tcp.catalog.production.svc.cluster.local
```

SRV hữu ích khi client cần khám phá cổng dịch vụ thay vì giả định cổng cố định. Với headless Service, các bản ghi SRV có thể mô tả các endpoint cụ thể; với Service có ClusterIP, bản ghi thể hiện đích Service theo quy tắc DNS của Kubernetes.

### ExternalName Service

`ExternalName` ánh xạ tên Service trong cluster sang một tên DNS bên ngoài bằng bản ghi CNAME. Kubernetes không tạo ClusterIP hoặc proxy lưu lượng cho loại Service này.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: payments-legacy
  namespace: production
spec:
  type: ExternalName
  externalName: payments.example.net
```

Client trong namespace `production` có thể truy cập `payments-legacy.production.svc.cluster.local`; DNS trả về CNAME trỏ đến `payments.example.net`. Kết nối thực tế đến hệ thống ngoài cluster vẫn phụ thuộc DNS bên ngoài, định tuyến mạng, firewall và TLS. `ExternalName` không thay thế cho proxy hoặc load balancer khi cần xử lý lưu lượng ở tầng mạng.

## Từ Service đến EndpointSlice: cập nhật instance đang phục vụ

Service selector xác định nhóm Pod theo label. EndpointSlice controller theo dõi các đối tượng liên quan và cập nhật EndpointSlice khi Pod được tạo, xóa, đổi label, đổi địa chỉ hoặc thay đổi readiness. Các endpoint có thể mang các điều kiện như `ready`, `serving` và `terminating`, giúp dataplane hiểu endpoint có phù hợp để nhận traffic hay đang trong quá trình kết thúc.

```mermaid
flowchart TD
    A[Client gọi catalog.production.svc.cluster.local] --> B[CoreDNS phân giải tên Service]
    B --> C[ClusterIP của Service]
    C --> D[Service dataplane]
    D --> E[EndpointSlice]
    E --> F[Pod catalog-1 Ready]
    E --> G[Pod catalog-2 Ready]
    E --> H[Pod catalog-3 Ready]
    I[Deployment / Pod changes] --> J[Service selector và EndpointSlice controller]
    J --> E
```

EndpointSlice là nguồn dữ liệu endpoint có khả năng mở rộng tốt hơn mô hình Endpoints cũ khi một Service có nhiều địa chỉ đích. Người vận hành có thể xem chúng bằng:

```bash
kubectl get service catalog -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog
kubectl describe service catalog -n production
```

Nếu Service không có selector, Kubernetes không tự động tìm Pod để tạo endpoint từ selector. Trường hợp này có thể dùng EndpointSlice được quản lý riêng hoặc một controller bên ngoài để cung cấp địa chỉ đích. Cách làm này phù hợp khi Service đại diện cho hệ thống ngoài cluster hoặc endpoint không phải Pod, nhưng cần quản lý cập nhật địa chỉ và trạng thái endpoint có chủ đích.

## DNS là khám phá tên, không phải bảo đảm kết nối thành công

DNS giúp client tìm địa chỉ, nhưng một kết quả phân giải đúng không bảo đảm ứng dụng đích đang hoạt động. Có thể phân biệt các bước sau:

1. **Phân giải tên:** resolver tìm bản ghi DNS và nhận IP hoặc CNAME.
2. **Kết nối mạng:** client có thể định tuyến đến IP và cổng đích hay không.
3. **Chọn endpoint:** Service dataplane hoặc client chọn một instance trong tập endpoint.
4. **Thiết lập phiên:** TCP, TLS hoặc giao thức ứng dụng có hoàn tất handshake hay không.
5. **Xử lý yêu cầu:** ứng dụng có đủ khả năng và quyền để xử lý request hay không.

Lỗi ở từng bước cần cách chẩn đoán khác nhau. `NXDOMAIN` có thể cho thấy tên Service hoặc namespace sai; timeout DNS có thể liên quan CoreDNS, network policy hoặc cấu hình resolver; DNS trả IP đúng nhưng kết nối bị từ chối có thể do Service port, targetPort, endpoint hoặc ứng dụng chưa lắng nghe. Kết nối thành công nhưng request lỗi có thể do cấu hình ứng dụng, dependency hoặc quyền truy cập.

DNS caching cũng ảnh hưởng tốc độ nhận biết thay đổi. Resolver, thư viện client hoặc ứng dụng có thể lưu kết quả trong một khoảng thời gian. Khi endpoint thay đổi, client có thể tiếp tục dùng kết quả cũ cho đến khi cache hết hạn hoặc được làm mới. Không nên giả định mọi client sẽ truy vấn DNS lại ở mỗi request; cần xem TTL, chính sách cache và cách thư viện kết nối quản lý địa chỉ.

## Cơ chế đăng ký dịch vụ (service registry)

Trong một số hệ thống phân tán, mỗi instance của dịch vụ cần đăng ký thông tin của mình vào một kho đăng ký tập trung (service registry). Thông tin thường bao gồm tên dịch vụ, địa chỉ, cổng, phiên bản, vùng triển khai, metadata và trạng thái sức khỏe. Client hoặc proxy truy vấn registry để tìm các instance hiện có.

Vòng đời đăng ký thường có các bước:

1. **Khởi tạo instance:** ứng dụng hoặc agent biết địa chỉ và cổng mà instance sẽ phục vụ.
2. **Đăng ký:** instance gửi thông tin vào registry với định danh dịch vụ và metadata cần thiết.
3. **Health check hoặc heartbeat:** registry hoặc agent kiểm tra instance còn hoạt động; instance có thể gửi heartbeat định kỳ để gia hạn đăng ký.
4. **Khám phá:** client truy vấn registry theo tên dịch vụ và nhận danh sách instance hợp lệ.
5. **Deregister:** khi instance dừng có kiểm soát, nó hoặc agent xóa đăng ký để client không chọn instance đó nữa.
6. **Hết hạn hoặc loại bỏ:** nếu instance chết đột ngột và không deregister, TTL hoặc health check giúp registry phát hiện đăng ký cũ và loại nó khỏi danh sách khỏe.

Một service registry cần xử lý cập nhật đồng thời, instance chết bất ngờ, đăng ký trùng, cache phía client, phân vùng mạng và tính sẵn sàng của chính registry. Nếu registry ngừng hoạt động, hệ thống có thể vẫn phục vụ nhờ cache cũ nhưng không khám phá được instance mới hoặc không loại bỏ kịp instance lỗi. Vì vậy registry thường được triển khai có tính sẵn sàng cao và có cơ chế TTL/health check rõ ràng.

## Các kiểu khám phá khi dùng service registry

Có hai cách phân phối kết quả registry phổ biến:

| Mô hình | Cách hoạt động | Ưu điểm và đánh đổi |
|---|---|---|
| Client-side discovery | Client truy vấn registry, nhận danh sách instance rồi tự chọn địa chỉ để gọi | Client kiểm soát lựa chọn, có thể dùng thuật toán theo vùng hoặc tải; mỗi client phải tích hợp thư viện khám phá, cache và cân bằng tải |
| Server-side discovery | Client gọi một tên/địa chỉ ổn định của proxy hoặc load balancer; proxy tra registry hoặc nhận danh sách endpoint rồi chọn instance | Client đơn giản hơn; proxy trở thành thành phần quan trọng cần mở rộng, giám sát và bảo đảm sẵn sàng |

Một số hệ sinh thái dùng registry như Consul hoặc Eureka để lưu instance động. DNS cũng có thể được dùng làm giao diện khám phá nếu registry cập nhật bản ghi DNS hoặc cung cấp DNS API; khi đó client vẫn cần xử lý TTL, cache và thay đổi địa chỉ.

Service registry không nhất thiết phải do ứng dụng tự quản lý. Trong Kubernetes, Service và EndpointSlice cùng các controller đã đảm nhận phần lớn chức năng đăng ký và cập nhật endpoint cho workload được quản lý bằng label selector. Người dùng khai báo Service và Pod; Kubernetes tự cập nhật danh sách endpoint khi vòng đời Pod thay đổi. Việc thêm một registry riêng chỉ hợp lý khi cần khả năng liên kết nhiều cluster, nhiều nền tảng, discovery ngoài Kubernetes, metadata nâng cao hoặc mô hình client-side cụ thể mà Service DNS không đáp ứng.

## So sánh DNS-based discovery và registry-based discovery

| Tiêu chí | DNS-based discovery | Registry-based discovery |
|---|---|---|
| Danh tính | Tên DNS ổn định, thường theo service và namespace | Tên logic hoặc ID dịch vụ trong registry |
| Kết quả | IP, CNAME hoặc SRV record | Danh sách instance và metadata |
| Cập nhật | DNS controller hoặc DNS provider cập nhật record; client chịu ảnh hưởng TTL/cache | Instance/agent đăng ký, heartbeat, health check và deregister |
| Chọn endpoint | Có thể do Service dataplane, resolver hoặc client thực hiện tùy kiến trúc | Client hoặc proxy thường chọn instance từ danh sách |
| Metadata | Giới hạn theo loại record DNS | Có thể chứa phiên bản, vùng, tag, trọng số và trạng thái phong phú |
| Tích hợp | Được hỗ trợ rộng bởi hệ điều hành và thư viện mạng | Cần API, agent hoặc thư viện phù hợp với registry |
| Vận hành | Cần bảo đảm DNS, TTL và cache hợp lý | Cần vận hành registry, health check, bảo mật và tính sẵn sàng |

DNS thường phù hợp khi ứng dụng chỉ cần tìm một tên ổn định và để Service hoặc hạ tầng mạng xử lý endpoint. Registry phù hợp khi client cần thông tin instance phong phú, chọn endpoint theo thuộc tính hoặc khám phá xuyên nhiều môi trường. Hai cách có thể kết hợp: registry quản lý instance, sau đó xuất bản kết quả qua DNS hoặc proxy.

## DNS và service discovery trong Kubernetes hoạt động cùng nhau ra sao?

Trong Kubernetes, một luồng gọi dịch vụ điển hình diễn ra như sau:

1. Ứng dụng trong Pod gọi `catalog.production.svc.cluster.local`.
2. Resolver trong container gửi truy vấn đến DNS service của cluster theo cấu hình Pod.
3. CoreDNS tra thông tin Service và trả về ClusterIP (với Service thông thường), hoặc địa chỉ endpoint (với headless Service).
4. Nếu client gọi ClusterIP, dataplane Service chuyển kết nối đến một endpoint đủ điều kiện trong EndpointSlice.
5. Pod đích nhận kết nối và xử lý request.
6. Khi Pod mới trở nên Ready hoặc Pod cũ kết thúc, controller cập nhật EndpointSlice; những lần kết nối sau sử dụng tập endpoint đã được cập nhật sau khi các thành phần quan sát thay đổi.

Service cung cấp tên và điểm truy cập ổn định, DNS phân giải tên, EndpointSlice mô tả instance đích, còn dataplane chuyển lưu lượng. Tách các trách nhiệm này giúp ứng dụng không cần tự theo dõi IP Pod khi dùng mô hình Service thông thường.

## Kiểm tra DNS và Service khi có sự cố

Khi ứng dụng không gọi được dịch vụ, hãy xác định lỗi nằm ở phân giải tên, endpoint hay đường truyền. Có thể dùng một Pod chẩn đoán tạm thời có sẵn công cụ DNS và mạng trong môi trường kiểm thử:

```bash
# Xem Service và ClusterIP
kubectl get svc catalog -n production -o wide

# Xem endpoint slice được tạo cho Service
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog -o wide

# Xem Pod đích và trạng thái readiness
kubectl get pods -n production -l app=catalog -o wide

# Xem cấu hình DNS của Pod ứng dụng
kubectl exec -n production deploy/checkout -- cat /etc/resolv.conf

# Phân giải tên từ một Pod có công cụ nslookup
kubectl exec -n production deploy/checkout -- nslookup catalog
```

Nếu image ứng dụng không có `nslookup`, `dig`, `curl` hoặc `nc`, dùng một image chẩn đoán được tổ chức cho phép trong môi trường phù hợp. Không nên cài thêm công cụ tùy tiện vào container production chỉ để kiểm tra một lần.

| Triệu chứng | Kiểm tra |
|---|---|
| Không phân giải được tên | Tên Service, namespace, cluster domain, `/etc/resolv.conf`, DNS policy, CoreDNS Pod và Service DNS |
| Tên phân giải ra ClusterIP nhưng kết nối timeout | Service port/targetPort, EndpointSlice, CNI, NetworkPolicy, dataplane và firewall |
| ClusterIP có nhưng không có endpoint | Service selector, label Pod, readiness condition và EndpointSlice controller |
| Headless Service không trả về địa chỉ mong muốn | Selector, trạng thái endpoint, namespace, topology và `publishNotReadyAddresses` nếu được cấu hình |
| Chỉ một số client thấy địa chỉ cũ | DNS cache của client, TTL, connection pool và thời điểm cập nhật record |
| ExternalName phân giải được nhưng không kết nối được | DNS bên ngoài, định tuyến egress, firewall, TLS và đích CNAME |

Một số lưu ý khi kiểm tra:

- DNS record có thể phân giải đúng nhưng Service không có endpoint Ready.
- `kubectl get endpoints` vẫn có thể hiển thị đối tượng tương thích cũ, nhưng EndpointSlice là API nên dùng để quan sát tập endpoint hiện đại.
- NetworkPolicy có thể chặn truy cập DNS hoặc kết nối đến Pod đích; cần kiểm tra chính sách ingress/egress của namespace.
- `publishNotReadyAddresses` có thể công bố endpoint chưa Ready cho một số mô hình peer discovery, nhưng cần dùng có chủ đích vì client có thể kết nối đến instance chưa sẵn sàng.
- DNS caching và kết nối TCP dài hạn khiến việc cập nhật endpoint không nhất thiết cắt ngay các kết nối đã được thiết lập.

## Bảo mật và độ tin cậy của discovery

Tên dịch vụ và địa chỉ endpoint thường không phải bí mật, nhưng việc khám phá được một dịch vụ không có nghĩa client được phép truy cập nó. RBAC kiểm soát ai có thể đọc hoặc thay đổi đối tượng Kubernetes; NetworkPolicy và firewall kiểm soát luồng mạng; TLS hoặc mTLS xác thực peer và mã hóa dữ liệu; cơ chế xác thực ứng dụng bảo vệ API.

Với service registry riêng, cần xác thực client đăng ký và truy vấn, phân quyền theo namespace hoặc tenant, bảo vệ thông tin nhạy cảm, mã hóa kết nối và ghi log thay đổi. Một instance không đáng tin không nên được phép tự đăng ký tùy ý vào tên dịch vụ quan trọng. Health check cũng cần phản ánh khả năng phục vụ thực tế; kiểm tra chỉ thấy process còn sống có thể giữ một instance lỗi trong danh sách khám phá.

Độ tin cậy phụ thuộc cả DNS/registry lẫn hành vi client. Client nên đặt timeout, giới hạn retry, dùng backoff có jitter và xử lý trường hợp danh sách endpoint rỗng hoặc địa chỉ đã lỗi thời. Proxy hoặc load balancer cần loại endpoint không khỏe và tránh gửi toàn bộ lưu lượng đến một instance. Cần giám sát tỷ lệ lỗi DNS, độ trễ truy vấn, số endpoint Ready, lỗi kết nối và phân bố request giữa các instance.

## Chọn cơ chế khám phá phù hợp

Với workload nằm trong cùng Kubernetes cluster, Service DNS thường là lựa chọn mặc định vì tên ổn định, EndpointSlice được cập nhật tự động và ứng dụng không cần tích hợp registry riêng. Dùng ClusterIP khi client chỉ cần một điểm truy cập logic; dùng headless Service khi cần khám phá từng endpoint hoặc danh tính Pod ổn định; dùng ExternalName khi cần ánh xạ một tên Service sang tên DNS bên ngoài mà không cần proxy.

Chọn service registry khi hệ thống cần khám phá instance trên nhiều cluster hoặc nhiều nền tảng, cần metadata phong phú để client chọn theo vùng/phiên bản, hoặc cần mô hình client-side discovery. Trước khi bổ sung registry, hãy xác định ai đăng ký và hủy đăng ký, cách health check hoạt động, cách cache được làm mới, cách bảo vệ API và điều gì xảy ra khi registry mất kết nối.

Trong điều phối container, discovery là cầu nối giữa workload có vòng đời thay đổi và ứng dụng cần một đích giao tiếp ổn định. Hiểu cách DNS, Service, EndpointSlice và registry phối hợp giúp người vận hành thiết kế kết nối linh hoạt, chẩn đoán lỗi đúng lớp và duy trì khả năng giao tiếp khi Pod được mở rộng, thay thế hoặc di chuyển trong cluster.
