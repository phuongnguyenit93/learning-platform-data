# Service không selector cùng quản lý endpoint ngoài Pod

Một ứng dụng Java trong Kubernetes cần gọi **dịch vụ thanh toán cũ** còn chạy trên máy ảo của trung tâm dữ liệu. Đội vận hành muốn ứng dụng dùng một tên ổn định, chẳng hạn **legacy-payment.integration.svc**, thay vì hard-code địa chỉ máy ảo ở nhiều Deployment. Dịch vụ bên ngoài không có Pod và cũng không được quản lý bằng Deployment của Kubernetes. Có thể dùng **Service không có selector** cùng **EndpointSlice được quản lý thủ công hoặc bằng controller riêng** để kết nối từ tên Service nội bộ tới địa chỉ backend thực tế.

Đây là một mô hình hợp lệ, nhưng có trách nhiệm vận hành quan trọng: **Kubernetes không tự khám phá, cập nhật địa chỉ hay kiểm tra sức khỏe của backend bên ngoài chỉ vì Service tồn tại**. Nếu backend đổi IP, ngừng phục vụ hoặc mất đường mạng, người quản lý EndpointSlice phải phát hiện và cập nhật đúng. Nếu khai báo sai endpoint, Service có thể vẫn phân giải DNS bình thường nhưng các request đến backend bị timeout.

Bài thuộc chương **Service và DNS** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung nối Service, Pod, Deployment, mạng và DNS với khả năng tích hợp hệ thống bên ngoài cluster, RBAC, quan sát, vận hành an toàn và quản lý **trạng thái mong muốn**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một **Service có selector** được Kubernetes tự quản lý endpoints còn một **Service không có selector** thì không.
- Thiết kế Service **type: ClusterIP** không khai báo **spec.selector**, đồng thời tạo **EndpointSlice** chỉ tới IP/port của backend thực tế.
- Phân biệt **Service port**, **targetPort**, **EndpointSlice port**, **Pod port** và trách nhiệm định tuyến của Service dataplane.
- Nêu vai trò của hai nhãn **kubernetes.io/service-name** và **endpointslice.kubernetes.io/managed-by** trên EndpointSlice.
- Hiểu vì sao **ClusterIP và DNS nội bộ** vẫn dùng được dù endpoint là máy ảo/thiết bị bên ngoài Kubernetes, nếu đường mạng cho phép.
- Phân biệt mô hình này với **ExternalName**, headless Service, Service có selector và NodePort/LoadBalancer.
- Kiểm tra quy tắc địa chỉ EndpointSlice: đúng IP family, không lấy loopback/link-local hoặc ClusterIP của Service khác làm backend.
- Hiểu rằng **conditions.ready** do bên quản lý EndpointSlice cập nhật, không phải kubelet tự kiểm tra một VM ngoài cluster.
- Thiết kế health check, bổ sung/gỡ endpoint, IP rotation, failover và rollback mà không gây stale endpoint.
- Thực hành với backend Pod mô phỏng để thấy selectorless forwarding, sau đó chuyển nguyên tắc sang backend bên ngoài Pod trong mạng được phép.
- Chẩn đoán DNS đúng nhưng kết nối hỏng, sai port, thiếu route/firewall, stale endpoint, sai labels hoặc EndpointSlice bị controller quản lý nhầm.
- Giới hạn quyền RBAC, kiểm soát egress/TLS và tránh biến EndpointSlice thành đường truy cập nội bộ trái phép.

## 2. Service bình thường có selector hoạt động thế nào?

Khi Deployment tạo Pod, Pod nhận labels. Một **Service có selector** như sau:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: app
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Nếu Pod template mang label **app.kubernetes.io/name: orders-api**, các controller tương ứng có thể tạo/cập nhật **EndpointSlice** phản ánh các Pod được chọn và port backend. Khi Pod mới xuất hiện, bị xóa hoặc thay trạng thái readiness, dữ liệu endpoint được đối soát theo quy tắc của Kubernetes.

~~~mermaid
flowchart TD
    D["Deployment tạo Pod"] --> P["Pod labels + readiness + Pod IP"]
    P --> S["Service có selector"]
    S --> C["EndpointSlice controller chọn Pod khớp"]
    C --> ES["EndpointSlice được quản lý tự động"]
    ES --> DP["Service dataplane"]
    DNS["Service DNS -> ClusterIP"] --> DP
    DP --> P
~~~

Một số điểm quan trọng:

- Service **spec.selector** là **Pod label selector**, không phải Node label selector.
- Controller dùng dữ liệu Pod và Service để quản lý EndpointSlice theo các điều kiện phù hợp.
- **Ready Pod** là tín hiệu backend có thể phục vụ; Pod Running chưa chắc Ready.
- Service DNS thường trỏ tới **ClusterIP** với Service có ClusterIP, còn dataplane chuyển lưu lượng đến endpoint.
- Nếu không có Pod khớp selector, Service có thể tồn tại nhưng không có Ready backend để nhận traffic.

Với backend trên máy ảo/thiết bị ở ngoài Kubernetes, **không có Pod để selector chọn**. Đây là lý do cần mô hình khác.

## 3. Service không selector là gì?

Một Service không selector vẫn là một **Service API object** bình thường, có thể có ClusterIP, cổng và DNS, nhưng **không yêu cầu controller tự liệt kê Pods theo selector để tạo EndpointSlice**.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-payment
  namespace: integration
spec:
  type: ClusterIP
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

Đặc điểm quan trọng: **không có trường spec.selector** trong manifest này.

Kubernetes có thể cấp **ClusterIP** và DNS cho **legacy-payment.integration.svc**. Nhưng nếu không có EndpointSlice được quản lý riêng, client vẫn không có backend tương ứng để nhận request. Để Service hoạt động như cầu nối tới VM, phải tạo một hoặc nhiều EndpointSlice phù hợp.

~~~mermaid
flowchart LR
    A["Pod ứng dụng Java"] --> B["legacy-payment.integration.svc:80"]
    B --> CIP["ClusterIP của Service"]
    CIP --> DP["Service proxy / dataplane"]
    ES["EndpointSlice thủ công: 10.50.20.10:8080"] --> DP
    DP --> VM["VM legacy-payment 10.50.20.10:8080"]
~~~

**10.50.20.10** trong hình là địa chỉ private dùng để mô tả kiến trúc. Nó không phải IP đã được xác minh của môi trường người học. Chỉ sử dụng backend IP thật do đội mạng cung cấp khi triển khai.

### 3.1. Không selector không phải selector khớp tất cả Pod

Một Service **không selector** không có nghĩa Kubernetes chọn mọi Pod trong namespace. Ngược lại, controller **không tự tìm Pod backend bằng nhãn** cho Service đó.

| Kiểu Service | Ai xác định tập backend? | EndpointSlice tự theo Pod readiness? |
| --- | --- | --- |
| **Có selector** | Controller từ Pod labels | Thường có, theo controller/EndpointSlice semantics |
| **Không selector** | Người vận hành hoặc controller riêng tạo EndpointSlice | **Không**, bên quản lý phải tự cập nhật |
| **ExternalName** | DNS alias qua CNAME, không dùng EndpointSlice để proxy như ClusterIP | Không |
| **Headless có selector** | DNS/EndpointSlices theo Pods được chọn | Có cơ chế riêng cho headless discovery |
| **Headless không selector** | EndpointSlice do người dùng/controller riêng quản lý | Không tự khám phá backend ngoài |

Đừng để một Service không selector bị hiểu thành cách “mở toàn bộ Pod của namespace”. Chính việc thiếu selector là tín hiệu cần **quản lý endpoints độc lập**.

### 3.2. Các tình huống sử dụng hợp lý

- Chuyển dần từ máy ảo/bare metal sang Kubernetes: ứng dụng trong cluster gọi hệ thống legacy qua tên Service ổn định.
- Kết nối một hệ thống nội bộ ngoài cluster nhưng được phép truy cập qua VPC, VPN, peering hoặc mạng riêng.
- Dùng cùng tên Service cho một backend đang ở VM trong giai đoạn đầu, rồi chuyển tới Pod-backed implementation bằng một kế hoạch migration đã đánh giá.
- Định nghĩa một tập backend cụ thể không thể hoặc không nên được chọn bằng Pod labels.

**Không phù hợp** nếu chỉ muốn alias tên DNS tới một hostname đã được quản lý độc lập mà không cần Service proxy; trong trường hợp đó **ExternalName** hoặc cấu hình client/proxy có thể phù hợp hơn, tùy TLS, SNI và yêu cầu bảo mật.

## 4. EndpointSlice thủ công nối Service tới backend như thế nào?

**EndpointSlice** là tài nguyên API thuộc **discovery.k8s.io/v1**. Khi quản lý thủ công cho một Service không selector, bạn khai báo backend IP và cổng mà dataplane sẽ sử dụng.

~~~yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: legacy-payment-backends-1
  namespace: integration
  labels:
    kubernetes.io/service-name: legacy-payment
    endpointslice.kubernetes.io/managed-by: platform-integration-controller
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - "10.50.20.10"
    conditions:
      ready: true
  - addresses:
      - "10.50.20.11"
    conditions:
      ready: true
~~~

Đọc ý nghĩa từng phần:

| Trường | Chức năng |
| --- | --- |
| **metadata.namespace** | EndpointSlice cùng namespace với Service mà nó hỗ trợ |
| **metadata.labels["kubernetes.io/service-name"]** | Liên kết EndpointSlice với Service theo tên |
| **metadata.labels["endpointslice.kubernetes.io/managed-by"]** | Chỉ rõ thành phần quản lý slice này; dùng giá trị riêng không giả danh controller Kubernetes |
| **addressType: IPv4** | Endpoints chứa địa chỉ IPv4; dùng IPv6 với địa chỉ và family phù hợp |
| **ports[].name** | Tương ứng tên Service port cần route, ví dụ **http** |
| **ports[].protocol** | Giao thức của backend endpoint, ở ví dụ là TCP |
| **ports[].port** | **Cổng thực trên backend**, ở đây 8080 |
| **endpoints[].addresses** | Danh sách địa chỉ endpoint tương ứng family |
| **endpoints[].conditions.ready** | Trạng thái sẵn sàng do người/controller quản lý xác nhận; **không có health check tự động cho VM** |

### 4.1. Hai nhãn bắt buộc phải hiểu rõ

Để Service xác định EndpointSlices liên quan, sử dụng đúng:

~~~yaml
metadata:
  labels:
    kubernetes.io/service-name: legacy-payment
    endpointslice.kubernetes.io/managed-by: platform-integration-controller
~~~

- **kubernetes.io/service-name** phải khớp **metadata.name của Service**.
- **endpointslice.kubernetes.io/managed-by** nên ghi một định danh riêng của đơn vị/controller quản lý endpoint ngoài. Không dùng nhãn của Kubernetes EndpointSlice controller mặc định để tự nhận mình là một slice do controller chuẩn quản lý.
- EndpointSlice và Service phải ở **cùng namespace**.
- Tên EndpointSlice có thể khác tên Service; mối liên kết không phải là “tên hai object phải bằng nhau”, mà là label service-name.

Nếu viết nhầm **service-name** hoặc đặt EndpointSlice ở namespace khác, Service sẽ không nhận được endpoints như bạn kỳ vọng.

### 4.2. Service port và EndpointSlice port

Ví dụ:

~~~yaml
# Service
spec:
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

~~~yaml
# EndpointSlice
ports:
  - name: http
    protocol: TCP
    port: 8080
~~~

Khi client gọi **legacy-payment.integration.svc:80**, dataplane chuyển tới **10.50.20.10:8080** hoặc backend tương ứng.

**Phân biệt nguồn thông tin:** với Service có selector, controller có thể suy cổng endpoint từ **targetPort** và khai báo Pod. Với **Service không selector**, chính **EndpointSlice.ports[].port** là cổng backend được quản lý trực tiếp; không có Pod controller nào tự suy và sửa sai giá trị đó từ bên ngoài.

Giữ **Service port name/protocol** tương ứng đúng với EndpointSlice ports để tránh mismatch. Với nhiều ports như **http**, **grpc** hoặc **metrics**, phải quản lý từng cổng và protocol đúng, không mặc định có một port chung cho mọi backend.

### 4.3. Không dùng ClusterIP của Service khác làm endpoint

Một EndpointSlice thủ công cần trỏ tới **địa chỉ endpoint thật có thể route được**, không phải một virtual IP của Kubernetes Service khác. Không sử dụng:

- **Loopback** như 127.0.0.1 hoặc ::1 làm backend cho toàn cluster.
- **Link-local** như 169.254.0.0/16 hoặc IPv6 link-local.
- **ClusterIP của một Service Kubernetes khác** để lồng Service ảo vào Service ảo.
- Địa chỉ chưa được xác minh là backend thật.

Kube-proxy và những Service dataplanes không hỗ trợ mọi kiểu virtual IP làm endpoint đích. Đặc biệt, **ClusterIP của một Service khác không phải IP backend phù hợp để khai báo thủ công**.

Nếu muốn gọi Service B trong cluster, thường nên gọi trực tiếp **DNS/ClusterIP Service B** hoặc điều chỉnh client/proxy hợp lý, thay vì tự tạo một tầng EndpointSlice trỏ tới ClusterIP của B.

### 4.4. IPv4, IPv6 và FQDN

**addressType** phải khớp kiểu địa chỉ:

~~~yaml
addressType: IPv4
endpoints:
  - addresses: ["10.50.20.10"]
~~~

Với IPv6 phải có địa chỉ IPv6 hợp lệ và cấu hình Service/IP families/dataplane tương thích. Dual-stack có thể cần nhiều EndpointSlices theo từng **addressType**, không khai báo địa chỉ IPv4 lẫn IPv6 tùy tiện trong một slice.

EndpointSlice API có khái niệm **addressType: FQDN** trong những ngữ cảnh được hỗ trợ, nhưng **đừng giả định kube-proxy sẽ phân giải và dùng hostname FQDN làm destination của Service**. Đối với Service proxy tới backend ngoài, dùng **IP endpoints thực, có controller cập nhật khi DNS/IP thay đổi**, hoặc chọn **ExternalName/proxy DNS-aware** nếu đó mới là kiến trúc phù hợp.

## 5. DNS, ClusterIP và đường đi thực tế

Một **selectorless ClusterIP Service** vẫn có tên DNS như Service khác:

~~~text
legacy-payment.integration.svc
legacy-payment.integration.svc.cluster.local
~~~

**cluster.local** là domain thường gặp, không phải giá trị bắt buộc. Khi ở trong Pod, resolver có thể dùng search domains để cho phép tên ngắn hoặc tên cùng namespace; khi truy cập cross-namespace, dùng tên đầy đủ hơn.

Với Service type ClusterIP có IPv4 ClusterIP:

~~~text
DNS legacy-payment.integration.svc -> ClusterIP của legacy-payment
Client TCP :80 -> Service dataplane -> EndpointSlice IP :8080
~~~

### 5.1. DNS không trả về IP máy ảo trong trường hợp ClusterIP thông thường

Với Service không headless và có ClusterIP, truy vấn DNS Service thông thường trả **ClusterIP** (hoặc IPs phù hợp trong dual-stack), **không nhất thiết trả các địa chỉ EndpointSlice trực tiếp**.

Vì vậy:

~~~bash
nslookup legacy-payment.integration.svc.cluster.local
~~~

chỉ giúp xác nhận **tên DNS Service phân giải được**. Nó **không chứng minh** endpoint 10.50.20.10 thực sự reachable.

Cần thử thêm TCP/HTTP/gRPC request, đọc EndpointSlice và xác minh đường mạng từ cluster tới backend.

### 5.2. Service không selector vẫn có một điểm truy cập ổn định

Khi IP VM thay đổi từ **10.50.20.10** sang **10.50.20.12**, bạn có thể cập nhật EndpointSlice mà giữ nguyên:

- Service name.
- Service ClusterIP.
- Service port.
- DNS name được ứng dụng sử dụng.

Đây chính là lợi ích: **client không phải đổi cấu hình endpoint riêng lẻ khi backend được quản lý lại**. Nhưng việc cập nhật IP trong EndpointSlice **không tự diễn ra**; cần người vận hành hoặc controller.

### 5.3. Đường đi response và SNAT

Lưu lượng Pod → ClusterIP → VM qua Service dataplane có thể bị NAT theo cấu hình Kubernetes và CNI. Backend VM phải có:

- Route nhận packet tới địa chỉ đích thực của nó.
- Firewall cho nguồn phù hợp (Pod CIDR/node IP/SNAT address tùy kiến trúc).
- Đường return traffic hợp lệ về đúng nguồn được nhìn thấy.

Không suy rằng VM luôn thấy **Pod IP gốc**; có thể thấy node IP hoặc địa chỉ sau NAT. Nếu hệ thống cần kiểm soát bằng source CIDR hoặc audit chính xác, phải kiểm thử trên đường mạng thật và xem chính sách CNI/SNAT.

## 6. Ai quản lý readiness và vòng đời endpoint ngoài?

Đây là điểm khác biệt lớn nhất giữa Service có selector và không selector.

**Với Pod-backed Service có selector**, Pod readiness và EndpointSlice được Kubernetes controller phối hợp. **Với backend VM ngoài cluster**, Kubernetes không có kubelet theo dõi process trên VM để tự biết backend đang khỏe.

~~~mermaid
flowchart LR
    M["Platform team / external endpoint controller"] --> HC["Kiểm tra IP, port, health, auth"]
    HC --> ES["EndpointSlice addresses + ready"]
    ES --> K["Service dataplane"]
    C["Pod client"] --> S["Service ClusterIP"]
    S --> K
    K --> V["Backend VM"]
~~~

### 6.1. ready: true là một khẳng định, không phải phép đo

~~~yaml
endpoints:
  - addresses: ["10.50.20.10"]
    conditions:
      ready: true
~~~

**ready: true** có nghĩa bên quản lý EndpointSlice **đang công bố endpoint đó đủ điều kiện để nhận traffic**. Nó không làm Kubernetes tự gửi HTTP GET tới VM để xác nhận.

Nếu VM hỏng nhưng EndpointSlice vẫn để **ready: true**, dataplane vẫn có thể cố chuyển request đến endpoint không phục vụ, gây timeout hoặc lỗi ứng dụng.

Vì vậy cần thiết kế **health checking và automation** độc lập:

1. Kiểm tra TCP/HTTP/gRPC đúng cổng và đúng đường mạng.
2. Phân biệt lỗi tạm thời với lỗi kéo dài bằng timeout, ngưỡng failure/success và hysteresis.
3. Khi backend không thể phục vụ, đưa endpoint ra khỏi danh sách phục vụ hoặc đặt trạng thái phù hợp.
4. Khôi phục endpoint khi kiểm tra đủ điều kiện.
5. Ghi logs/metrics/Events về thay đổi và bảo vệ tránh flapping.
6. Giữ quyền **patch/update EndpointSlice** cho controller/nhóm phụ trách, không cho bất kỳ workload nào tự sửa.

### 6.2. conditions.ready, serving và terminating

EndpointSlice có các condition như **ready**, **serving** và **terminating** để mô tả khả năng phục vụ và quá trình rút endpoint theo semantics Kubernetes.

Với backend ngoài cluster:

- Bên quản lý phải tự phản ánh health/draining lifecycle theo chính sách.
- Khi chuẩn bị bảo trì VM, cần ngừng nhận traffic mới trước khi tắt backend nếu hệ thống hỗ trợ.
- Không tự suy mọi proxy/dataplane sử dụng tất cả condition giống hệt ở mọi phiên bản; cần kiểm chứng cơ chế Service routing đang chạy.

Ở lab đơn giản, ta dùng **ready: true** cho endpoint khỏe và có thể thử **ready: false** để hiểu hậu quả. Trong production, tránh sửa thủ công lặp đi lặp lại và thiếu audit; sử dụng reconciler hoặc automation có kiểm soát.

### 6.3. Đổi IP và kết nối đang mở

Cập nhật EndpointSlice từ IP cũ sang IP mới làm dataplane hội tụ theo trạng thái mới. Nhưng:

- Các kết nối TCP đã được thiết lập có thể vẫn gắn với đích cũ theo conntrack/proxy cho đến khi kết nối kết thúc.
- Không bảo đảm tất cả clients chuyển sang backend mới ngay cùng một thời điểm.
- Nếu backend cũ bị tắt đột ngột, request đang chạy có thể lỗi.
- DNS Service có thể không đổi vì ClusterIP giữ nguyên; không dùng DNS TTL để suy thời gian toàn bộ data path cập nhật.

Nên phối hợp **draining**, health checks, traffic monitoring và thời gian chờ hợp lý khi thay hệ thống bên ngoài.

### 6.4. Không có chủ thể quản lý endpoint là một rủi ro vận hành

Nếu EndpointSlice được tạo một lần bởi một người rồi bỏ quên, mô hình rất dễ trở thành nợ kỹ thuật. Cần có:

- **Owner rõ ràng** và nguồn desired state (GitOps hoặc inventory ngoài).
- Quy trình **IP rotation**, thêm/gỡ backend và phê duyệt thay đổi.
- Health checker hoặc controller có lịch kiểm tra.
- Metrics/alert khi không có backend Ready hoặc khi các địa chỉ không reachable.
- Quy tắc rollback và cleanup tài nguyên thủ công.
- RBAC phân quyền Service và EndpointSlice phù hợp.

**Service abstraction chỉ ổn định nếu thông tin endpoint phía sau nó được duy trì đúng.**

## 7. So sánh với ExternalName và các cách tích hợp khác

Không phải mọi backend ngoài Kubernetes đều cần Service không selector. Hãy chọn dựa trên **đích là IP hay hostname**, **client có xử lý DNS/TLS đúng không** và **có cần Service dataplane chuyển tiếp traffic không**.

### 7.1. ExternalName là DNS alias

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-payment-dns
  namespace: integration
spec:
  type: ExternalName
  externalName: payments.internal.example.com
~~~

Một **ExternalName Service** làm DNS trong cluster cung cấp alias kiểu CNAME tới hostname được khai báo (theo semantics DNS của cluster). Nó **không** tạo ClusterIP hay yêu cầu EndpointSlice để proxy tới IP backend như selectorless ClusterIP.

Ví dụ một Java application gọi **legacy-payment-dns.integration.svc**: DNS có thể dẫn tới hostname **payments.internal.example.com**, rồi resolver/client tự kết nối tới địa chỉ mà hostname đó trả về.

Những điều phải kiểm tra:

- DNS từ **Pod** có phân giải được hostname externalName không?
- NetworkPolicy/egress/firewall có cho phép Pod đi trực tiếp tới IP thực không?
- Nếu dùng **HTTPS**, client gửi **Host header** và **TLS SNI** cho tên nào? Backend certificate có chứa tên đó không?
- Có cần fixed Service ClusterIP cho các clients vốn không hỗ trợ CNAME hoặc không đổi Host/SNI không?
- DNS TTL/IP rotation có được client, JVM DNS cache và resolver xử lý phù hợp không?

**ExternalName không phải transparent HTTP/TLS reverse proxy.** Khi gọi alias khác tên chứng chỉ của backend, TLS hostname verification hoặc virtual hosting có thể thất bại. Không tắt TLS validation để “sửa” mismatch; thiết kế client và proxy đúng tên.

### 7.2. Selectorless ClusterIP + EndpointSlice

~~~yaml
# Service không selector
spec:
  type: ClusterIP
  ports:
    - name: https
      port: 443
      targetPort: 8443
~~~

EndpointSlice thủ công có thể trỏ tới IP/port cụ thể. Service vẫn cấp **ClusterIP** và dataplane chuyển các kết nối phù hợp. Nhưng **kết nối TCP tới 8443 không tự thay TLS Host/SNI**.

Nếu ứng dụng Java sử dụng **https://legacy-payment.integration.svc** nhưng backend TLS certificate chỉ hợp lệ cho **payments.internal.example.com**, hostname verification có thể thất bại. Giải pháp là thiết kế đúng tên chứng chỉ/client/proxy, không dùng selectorless Service để âm thầm bỏ qua kiểm tra TLS.

### 7.3. Bảng chọn giải pháp

| Nhu cầu | Cân nhắc | Điều cần kiểm chứng |
| --- | --- | --- |
| Alias một hostname đã có DNS | ExternalName | Client DNS behavior, HTTP Host, TLS SNI/certificate |
| Một tập IP ngoài cluster cần tên Service nội bộ | Selectorless ClusterIP + EndpointSlice | IP reachability, manual health/rotation |
| HTTP routing, path rewrite, TLS termination | Reverse proxy/Gateway/Ingress phù hợp | Controller, certificates, routes, auth |
| Backend là Pods có nhãn ổn định | Service có selector | Readiness/EndpointSlice controller tự quản |
| Backend cần khám phá từng địa chỉ trực tiếp | Headless Service, service discovery phù hợp | DNS semantics và clients chịu trách nhiệm cân bằng |
| Dữ liệu stateful kết nối từ Java tới DB managed | Provider DNS hoặc Service/Proxy theo kiến trúc | TLS hostname, IP failover, connection pool |

Một Service không selector **không tự tạo thêm các tính năng** của reverse proxy như circuit breaking, retries, TLS termination, HTTP authentication hoặc health-based failover. Những chức năng đó thuộc ứng dụng, proxy/controller hay thành phần ngoại vi thích hợp.

## 8. Headless Service không selector khác ClusterIP như thế nào?

Có thể gặp một Service không selector và **clusterIP: None**:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-direct
  namespace: integration
spec:
  clusterIP: None
  ports:
    - name: http
      port: 8080
      targetPort: 8080
~~~

Với **headless Service**, DNS có thể trả các địa chỉ endpoints liên quan thay vì một ClusterIP duy nhất (theo cấu hình DNS và điều kiện endpoint). Client có thể kết nối trực tiếp tới backend IP và tự thực hiện logic chọn endpoint.

So sánh:

| Đặc tính | Selectorless **ClusterIP** | Selectorless **headless** |
| --- | --- | --- |
| Service ClusterIP | Có | Không (**clusterIP: None**) |
| DNS thông thường | Trả ClusterIP | Có thể trả endpoint addresses |
| Proxy/lựa chọn backend | Service dataplane | Client/DNS discovery tham gia trực tiếp |
| Quản lý endpoint | EndpointSlice thủ công/controller riêng | EndpointSlice thủ công/controller riêng |
| Cần route tới backend ngoài? | Có, từ đường dataplane phù hợp | Có, từ client Pod tới backend |
| Khi backend đổi IP | Update EndpointSlice | Update EndpointSlice, xét thêm DNS/client caching |
| Tình huống ưu tiên | Muốn tên và ClusterIP ổn định | Muốn clients thấy tập endpoint trực tiếp |

**Chỉ dùng headless nếu client hiểu cách chọn và phục hồi endpoint**. Một số thư viện Java chỉ chọn địa chỉ đầu tiên của DNS answer, cache DNS lâu hoặc không xử lý IP hỏng tốt. Với legacy TCP service, ClusterIP selectorless thường dễ giấu biến động IP hơn, nhưng vẫn cần health management.

## 9. Những gì không hoạt động như Pod-backed Service

### 9.1. kubectl port-forward service không selector có thể bị từ chối

Đây là điểm rất quan trọng trong quá trình debugging:

~~~bash
kubectl -n integration port-forward service/legacy-payment 8080:80
~~~

Với **Service không có selector và endpoints không được ánh xạ từ Pod do Kubernetes quản lý**, lệnh **kubectl port-forward service/...** không phải phương án truy cập backend đáng tin cậy và có thể bị API server từ chối.

Lý do bảo mật: API server **không được dùng như một proxy tùy ý tới các IP bên ngoài mà người gọi có thể không được phép truy cập**. Việc port-forward một Service thông thường thường cần tìm được Pod tương ứng để forward, còn selectorless Service không có Pod selector phục vụ bước đó.

Thay vì cố “sửa” bằng cách thêm selector giả:

- Dùng một **Pod client chẩn đoán** trong namespace được phép, có RBAC và NetworkPolicy phù hợp.
- Thử **Service DNS/ClusterIP** từ chính Pod client.
- Kiểm tra routing/firewall trên đường thực tế tới VM.
- Nếu mục đích là kiểm tra app chạy trong Pod lab, có thể port-forward **trực tiếp Pod** bằng quyền được cấp, nhưng đó là đường khác với Service selectorless.

### 9.2. Không dựa vào đối tượng Endpoints cũ để chứng minh EndpointSlice đúng

Kubernetes có cả API **Endpoints** truyền thống và **EndpointSlice**. EndpointSlice là mô hình khuyến nghị để quản lý tập endpoints, hỗ trợ quy mô và metadata tốt hơn.

Nếu bạn tạo **EndpointSlice thủ công** cho một selectorless Service, đừng mặc định **kubectl get endpoints** sẽ hiển thị cùng danh sách một cách chính xác. Hãy kiểm tra đúng EndpointSlices:

~~~bash
kubectl -n integration get endpointslices \
  -l 'kubernetes.io/service-name=legacy-payment' -o wide

kubectl -n integration get endpointslices \
  -l 'kubernetes.io/service-name=legacy-payment' -o yaml
~~~

Không tạo đồng thời legacy Endpoints và EndpointSlice thủ công với cùng backend theo cách thiếu kiểm soát vì có thể gây dữ liệu trùng/mâu thuẫn tùy cơ chế mirroring và dataplane. Tổ chức cần xác định **một nguồn quản lý endpoints chính thức**.

### 9.3. Không tự có readiness như Pod

Backend ở VM không có **Pod.status.conditions** để Kubernetes tự cập nhật. Không có readinessProbe do kubelet thực thi đối với máy ảo đó. Đặt **conditions.ready: true** trong EndpointSlice chỉ phản ánh quyết định của bên quản lý.

Nếu VM sống nhưng API hỏng vì database, TCP connect có thể vẫn thành công nhưng request nghiệp vụ lỗi. Một health checker phù hợp cần đo đúng khả năng phục vụ (ví dụ HTTP readiness) chứ không chỉ mở được socket.

### 9.4. Không tự gán đúng node topology

Với external endpoints, những field như **nodeName**, **zone**, topology hints hoặc locality có thể không có/không tương đương vị trí của Pod trong cluster. Không áp dụng máy móc **externalTrafficPolicy: Local**, topology-aware routing hoặc giả định local endpoint cho IP của máy ảo.

Nếu cần traffic locality giữa các vùng, phải thiết kế và kiểm chứng với network architecture và CNI/dataplane, không chỉ thêm một field nodeName giả.

## 10. Mạng tới backend ngoài Kubernetes

Service proxy có thể biết **10.50.20.10:8080**, nhưng packet vẫn cần đến được VM.

~~~mermaid
flowchart LR
    P["Pod Java trong cluster"] --> C["Service DNS / ClusterIP"]
    C --> D["Kubernetes dataplane / NAT"]
    D --> R["CNI egress / node route / peering / VPN"]
    R --> F["Firewall / security group của VM"]
    F --> V["Backend 10.50.20.10:8080"]
    V --> R
    R --> P
~~~

Sơ đồ logic không cam kết request và response đi cùng từng hop theo đúng thứ tự ở mọi cluster. Điều cần nhớ là **routing hai chiều, NAT và ACL thực** quyết định kết quả.

### 10.1. Những giả định cần xác minh

1. **VM IP có thật và còn được gán cho backend?** Không sử dụng địa chỉ test/documentation như endpoint production.
2. **Node/CNI có route tới subnet VM không?** Có VPC peering, VPN, Direct Connect/ExpressRoute hoặc tuyến nội bộ hợp lệ?
3. **Firewall phía VM cho phép IP nguồn nào?** Source có thể là Pod IP, Node IP hoặc SNAT IP.
4. **Backend đang listen trên đúng port?** Service port 80 không có nghĩa VM nghe 80 khi EndpointSlice port 8080.
5. **NetworkPolicy hoặc policy egress có ảnh hưởng không?** CNI có thực thi cho luồng này và dùng IP nguồn/đích nào?
6. **Return path có hợp lệ?** TCP SYN có thể tới VM nhưng reply không quay được về cluster nếu thiếu route.
7. **TLS certificate và SNI có đúng với hostname mà ứng dụng dùng?**
8. **DNS Service và EndpointSlice có đồng bộ theo desired state không?**

**Kubernetes Service abstraction không thay thế cấu hình mạng vật lý/cloud để đi tới backend ngoài cluster.**

### 10.2. Source IP và firewall

Một firewall có thể được cấu hình chỉ cho nguồn **Pod CIDR**, nhưng mạng đi ra lại SNAT thành **Node IP** hoặc egress gateway IP. Ngược lại, một mạng riêng có thể giữ Pod IP nếu có routing đầy đủ.

Đừng đoán IP nguồn từ Service YAML. Dùng packet captures, flow logs, backend access logs và tài liệu CNI để xác nhận trong môi trường thực.

Nếu backend cần whitelist, ưu tiên **egress gateway hoặc NAT IP ổn định** theo chính sách của nền tảng hơn việc whitelist mọi Node IP biến động, khi giải pháp đó phù hợp.

### 10.3. Có cần mở truy cập Internet không?

Không. Một trường hợp sử dụng rất phổ biến là tích hợp **máy ảo private trong mạng doanh nghiệp**. Service trong cluster có thể proxy qua private network, hoàn toàn không cấp public IP và không lộ NodePort.

Nếu backend ngoài nằm trên Internet, cần đánh giá outbound firewall/egress policy, TLS, hostname verification và security monitoring. Đừng dùng selectorless Service để âm thầm bypass chính sách truy cập ngoài.

## 11. Bảo mật: EndpointSlice có thể định tuyến tới địa chỉ nhạy cảm

Quyền sửa **EndpointSlice** rất đáng chú ý. Với selectorless Service, người có quyền cập nhật endpoint IP có thể khiến workload gọi một đích khác trong mạng, ngay cả khi **Service name không đổi**.

Ví dụ một API đáng tin cậy gọi **legacy-payment.integration.svc**. Nếu kẻ có quyền sửa EndpointSlice thay IP thành một hệ thống nội bộ không được phép, traffic có thể bị gửi sai đích hoặc rò rỉ dữ liệu nghiệp vụ.

### 11.1. RBAC tối thiểu

Đội ngũ hoặc controller thực sự quản lý endpoint có thể cần quyền:

- **get/list/watch** EndpointSlices trong namespace liên quan.
- **create/patch/update** EndpointSlices cụ thể theo mô hình reconciler.
- Quyền đọc Service và các đối tượng quan sát cần thiết.

Không tự động cấp:

- **cluster-admin** cho controller chỉ sửa endpoint trong một namespace.
- Quyền sửa **services/endpointslices** toàn cluster nếu chỉ quản lý một integration.
- Quyền sửa EndpointSlice cho mọi application Service vì tiện dùng chung.

RBAC đối với một số thao tác có thể giới hạn bằng **resourceNames** theo verb và schema API, nhưng **create** thường không thể bị giới hạn bằng resourceNames như một patch theo tên. Nếu cần giới hạn chặt, kết hợp namespace isolation, admission policy và service account riêng.

### 11.2. Phân tách quyền quản lý Service và endpoint

Một mô hình tốt:

- **Application team** quản lý client app và contract Service name/port.
- **Platform/integration team** quản lý tập backend IP, health checks, TLS routing và EndpointSlice.
- **Security/network team** phê duyệt destination CIDRs, egress rules và audit.
- **GitOps/controller** đối soát theo một nguồn desired state được version.

Tách quyền này tránh trường hợp app team vô tình sửa backend của hệ thống nhạy cảm khi chỉ định thay image Java.

### 11.3. Admission, allowlist và kiểm tra endpoint

Với các integration quan trọng, cân nhắc:

- Admission policy giới hạn **destination CIDR**, namespace, Service name, labels và người quản lý.
- Validation ngăn **loopback/link-local**, **ClusterIP của Service khác**, sai addressType và sai port.
- Chỉ cho phép kết nối tới subnet được network team phê duyệt.
- Chứng chỉ TLS mTLS giữa client và backend khi phù hợp.
- Logging/audit cho mọi thay đổi EndpointSlice.
- Controller tránh ghi đè EndpointSlice không thuộc quyền quản lý của mình.

**EndpointSlice không phải cơ chế bảo mật thay TLS/mTLS hoặc authorization của backend**. Nó chỉ mô tả nơi chuyển packet, không xác minh identity ứng dụng đích.

## 12. Quản lý nhiều backend và thay đổi có kiểm soát

Giả sử legacy API có hai VM:

~~~text
10.50.20.10:8080  primary
10.50.20.11:8080  secondary
~~~

Có thể khai báo hai endpoints trong một EndpointSlice như phần 4, hoặc nhiều EndpointSlices do controller quản lý khi tập endpoints lớn. Service dataplane sẽ biết các endpoint phù hợp, nhưng **không có bảo đảm ứng dụng luôn dùng primary trước rồi mới secondary** chỉ vì thứ tự khai báo.

### 12.1. Không dùng thứ tự endpoints làm độ ưu tiên

EndpointSlice không phải cấu hình “primary/backup với ưu tiên 1/2” của application-level load balancer. Nếu nghiệp vụ yêu cầu:

- Chỉ gọi primary trừ khi health fail.
- Giữ sticky session.
- Circuit breaker.
- Retry có jitter, bounded timeout.
- Kiểm tra transaction idempotency.

thì phải triển khai ở tầng ứng dụng, proxy hoặc controller health quản lý tập Ready endpoints. Thứ tự địa chỉ YAML không tự quyết định thuật toán ưu tiên kết nối.

### 12.2. Quản lý rollover IP

Quy trình thực tế:

1. Provision backend mới và kiểm tra mạng, TLS, schema/contract API.
2. Thêm endpoint mới hoặc thay endpoint cũ theo kế hoạch được review.
3. Quan sát tỷ lệ kết nối, lỗi HTTP, latency và backend health.
4. Tạm ngừng đưa kết nối mới tới backend cũ khi cần drain.
5. Đợi kết nối cũ hoặc các transaction hoàn tất trong giới hạn đã định.
6. Gỡ endpoint cũ, giữ rollback window khi phù hợp.
7. Ghi lại Git revision, EndpointSlice change và kết quả xác minh.

Nếu chỉ sửa trực tiếp IP và tắt backend cũ ngay, các kết nối giữ lâu hoặc conntrack entries có thể còn sử dụng đích cũ, gây lỗi ngắn hạn.

### 12.3. Dùng controller/reconciler khi endpoints thay đổi thường xuyên

Nếu backend đến từ CMDB, registry, service discovery, health monitor hoặc cloud API, một controller có thể:

~~~mermaid
flowchart TD
    INV["Source of truth: CMDB / registry / desired config"] --> R["Reconciler"]
    HC["Health checker"] --> R
    R --> V["Validate IP, ports, ownership, limits"]
    V --> ES["Apply EndpointSlice do mình quản lý"]
    ES --> DP["Service dataplane"]
    DP --> B["External backends"]
    ES --> OBS["Metrics / audit / alert"]
~~~

Một reconciler cần:

- Không quản lý những EndpointSlices không mang **managed-by** của mình.
- Duy trì trạng thái mong muốn idempotent khi chạy lại.
- Có timeout, retry/backoff và tránh health flapping.
- Tạo/sửa/xóa theo thứ tự an toàn, không để Service không có backend ngoài ý muốn.
- Thực thi API update với optimistic concurrency/SSA ownership phù hợp.
- Tránh endpoint IP bất hợp lệ hoặc bên ngoài allowlist.
- Dừng hoặc fail safe khi inventory không đáng tin cậy, tránh xóa hàng loạt endpoints chỉ do một lần registry timeout.

### 12.4. OwnerReference và dọn dẹp

Có thể chọn đặt **ownerReferences** tới Service khi vòng đời EndpointSlice phải gắn với Service, nhưng cần đảm bảo UID, namespace, GC behavior và controller ownership đúng. Với EndpointSlice tạo thủ công không có ownerReferences, **xóa Service có thể để lại EndpointSlice mồ côi**.

Đừng giả định Garbage Collector sẽ dọn mọi EndpointSlice thủ công chỉ vì label service-name trỏ tới một Service đã bị xóa. Lab sẽ **xóa EndpointSlice riêng**, rồi mới xóa Service.

## 13. Thông tin nào Kubernetes sẽ không tự suy từ backend ngoài?

| Thuộc tính | Pod-backed Service có selector | Selectorless Service + manual EndpointSlice |
| --- | --- | --- |
| Địa chỉ backend | Pod IP được controller quan sát | Địa chỉ được khai báo/đối soát thủ công |
| Tình trạng Ready | Từ Pod/EndpointSlice controller theo semantics | Bên quản lý tự xác định và cập nhật |
| Cổng đích | Suy từ Service targetPort + Pod port thích hợp | EndpointSlice port phải khai báo đúng |
| Pod lifecycle | Deployment/ReplicaSet/StatefulSet theo dõi | VM/bare metal không do các controller này quản lý |
| NodeName/topology | Có thể lấy từ Pod/Node | Không được tự suy nếu là backend ngoài |
| Thay Pod IP | Controller cập nhật endpoints | Phải cập nhật IP khi backend đổi |
| DNS tên Service | Có với Service phù hợp | Có với Service phù hợp |
| ClusterIP proxy path | Có | Có, nếu dataplane và endpoint IP hợp lệ |
| Liveness/readiness probes | Kubelet chạy trên Pod | Không có kubelet kiểm tra VM từ Service |
| kubectl port-forward service | Thường có thể tìm Pod khi selector phù hợp | Không nên dùng, có thể bị từ chối |
| Network reachability | CNI tới Pod IP | Cần routing/firewall/NAT tới external IP |
| TLS identity | Ứng dụng/proxy quản lý | Vẫn do ứng dụng/proxy quản lý |
| Change audit | Pod/Service/controller history | Cần audit cả EndpointSlice và inventory nguồn |

Một endpoint có **addressType IPv4, ready true, port 8080** hoàn toàn có thể sai về mặt nghiệp vụ nếu server là database khác hoặc đang chạy API không tương thích. Kubernetes không tự xác minh giao thức hay hợp đồng ứng dụng đằng sau IP đó.

## 14. Lab an toàn: Service không selector + EndpointSlice thủ công

Lab chia làm hai giai đoạn:

1. **Mô phỏng backend bằng một Pod đơn lẻ** để có IP thực, endpoint HTTP sẵn sàng và đường mạng test được. Pod này **không được Service chọn bằng selector**; chỉ có **EndpointSlice thủ công** liên kết Pod IP với Service. Điều này chứng minh cơ chế của selectorless Service mà không đòi hỏi máy ảo bên ngoài.
2. **Áp dụng nguyên tắc với backend ngoài Kubernetes**: thay IP/port EndpointSlice bằng địa chỉ của VM/API được cấp phép và có route. Giai đoạn này là phần tích hợp thực tế nhưng chỉ thực hiện nếu có tài nguyên ngoài cluster phù hợp; không dùng địa chỉ tùy tiện.

**Lưu ý trung thực:** backend Pod ở giai đoạn 1 **không phải endpoint ngoài Pod**. Nó chỉ là **giả lập một IP backend** để minh họa dataplane, vì một lab có thể chạy độc lập không thể giả định người học có sẵn VM và đường VPN. Chính khả năng thay IP Pod mô phỏng bằng IP máy ảo ở giai đoạn 2 là điều cần học.

### 14.1. Yêu cầu và an toàn

- Cluster thử nghiệm hoặc namespace riêng được cấp quyền; không sử dụng production.
- kubectl đã kết nối đúng context, quyền tạo Namespace/Pod/Service/EndpointSlice trong namespace lab.
- Cluster có IPv4 Pod network và image **python:3.12-alpine**, **busybox:1.36** có thể kéo. Nếu chỉ IPv6, cần điều chỉnh EndpointSlice addressType và IP tương ứng.
- Không tạo NodePort, LoadBalancer hoặc Ingress; Service chỉ là **ClusterIP**.
- Không sửa kube-proxy/CNI, Node labels, taints, firewall, DNS hoặc EndpointSlices của ứng dụng khác.
- Backend mô phỏng không chứa credentials, không cần service account token, dùng tài nguyên nhỏ, có readinessProbe và health endpoint.
- Xóa rõ EndpointSlice thủ công sau bài vì nó không mặc định được Garbage Collector dọn theo Service.

### 14.2. Bước 1 — Xác minh context và namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace bridge-lab
kubectl auth can-i create pods -n bridge-lab
kubectl auth can-i create services -n bridge-lab
kubectl auth can-i create endpointslices.discovery.k8s.io -n bridge-lab
kubectl auth can-i patch endpointslices.discovery.k8s.io -n bridge-lab
~~~

Nếu namespace **bridge-lab** đã tồn tại, xác nhận nó do bạn sở hữu/dành riêng cho lab. Nếu không có quyền tạo namespace, dùng namespace được cấp và thay đồng bộ **metadata.namespace**, **DNS name** và mọi lệnh **-n** bên dưới.

**Không yêu cầu quyền cluster-admin** chỉ để chạy bài. Nếu tài khoản không có quyền EndpointSlice trong lab, cần được cấp quyền namespace phù hợp hoặc bỏ qua phần apply thực tế; đừng tự cấp quyền rộng hơn chính sách của tổ chức.

### 14.3. Bước 2 — Lưu file backend-and-service.yaml

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: backend-sim
  namespace: bridge-lab
  labels:
    lab-role: external-backend-simulator
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: python:3.12-alpine
      command: ["python", "-u", "-c"]
      args:
        - |
          import json
          import os
          from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

          class Handler(BaseHTTPRequestHandler):
              def do_GET(self):
                  if self.path in ("/healthz", "/readyz"):
                      code, body = 200, b"ok\n"
                  elif self.path == "/":
                      code = 200
                      payload = {"message": "external backend simulator",
                                 "pod": os.environ.get("POD_NAME")}
                      body = (json.dumps(payload) + "\n").encode()
                  else:
                      code, body = 404, b"not found\n"
                  self.send_response(code)
                  self.send_header("Content-Type", "application/json")
                  self.send_header("Content-Length", str(len(body)))
                  self.end_headers()
                  self.wfile.write(body)

          ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
      env:
        - name: PYTHONDONTWRITEBYTECODE
          value: "1"
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      readinessProbe:
        httpGet:
          path: /readyz
          port: http
        periodSeconds: 3
        failureThreshold: 2
      livenessProbe:
        httpGet:
          path: /healthz
          port: http
        periodSeconds: 10
        failureThreshold: 3
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: legacy-bridge
  namespace: bridge-lab
spec:
  type: ClusterIP
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

Quan sát quan trọng:

- Pod **backend-sim** có label **lab-role**, nhưng Service **không có spec.selector**.
- Container lắng nghe thực sự tại **0.0.0.0:8080** trong Pod.
- Service có **port: 80** và **targetPort: 8080** nhưng **không tự sinh EndpointSlice** cho backend-sim.
- Không có secrets hoặc traffic công khai. Security context hạn chế các khả năng không cần thiết.
- Pod mô phỏng không được quản lý bởi Deployment; nếu Pod bị tạo lại với IP khác, EndpointSlice thủ công **không tự cập nhật**. Đây là một minh họa trực tiếp rủi ro stale endpoints.

### 14.4. Bước 3 — Apply và kiểm tra Service chưa có endpoint

~~~bash
kubectl apply --dry-run=server -f backend-and-service.yaml
kubectl apply -f backend-and-service.yaml
kubectl -n bridge-lab wait \
  --for=condition=Ready pod/backend-sim --timeout=180s
kubectl -n bridge-lab get pod backend-sim -o wide
kubectl -n bridge-lab get service legacy-bridge -o yaml
kubectl -n bridge-lab get endpointslices \
  -l 'kubernetes.io/service-name=legacy-bridge'
~~~

Ở bước này, Service đã có ClusterIP và Pod backend-sim đang Ready. **Nhưng Service không có selector, nên chưa có EndpointSlice do controller tự tạo từ Pod**. Lệnh cuối thường không liệt kê slice nào liên quan tới Service.

Nếu namespace có slice lạ xuất hiện với service-name này, dừng trước khi áp dụng. Có thể có controller hoặc người khác cùng sở hữu tài nguyên; không ghi đè/làm sạch khi chưa xác minh.

### 14.5. Bước 4 — Đọc Pod IP mô phỏng backend

~~~bash
kubectl -n bridge-lab get pod backend-sim \
  -o jsonpath='{.status.podIP}{"\n"}'
~~~

Giả sử lệnh trả **10.244.1.23**. Đây chỉ là ví dụ. Hãy ghi lại **IP thật** để điền vào EndpointSlice ở bước tiếp theo.

Đừng dùng **ClusterIP của Service legacy-bridge** làm endpoint. Endpoint phải là **Pod IP thật** của backend mô phỏng hoặc **IP của VM thật** trong phương án production.

### 14.6. Bước 5 — Lưu EndpointSlice thủ công

Lưu vào **legacy-bridge-endpointslice.yaml**:

~~~yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: legacy-bridge-manual
  namespace: bridge-lab
  labels:
    kubernetes.io/service-name: legacy-bridge
    endpointslice.kubernetes.io/managed-by: lab-manual-endpoints
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - "10.244.1.23"
    conditions:
      ready: true
~~~

**Quan trọng: thay 10.244.1.23 bằng Pod IP thật từ bước 4 trước khi apply.** Địa chỉ ví dụ có thể hợp lệ về định dạng nhưng không tồn tại trong cluster của bạn, khiến Service trỏ sai đích.

Hai labels là chủ chốt:

- **kubernetes.io/service-name: legacy-bridge** liên kết slice với Service.
- **endpointslice.kubernetes.io/managed-by: lab-manual-endpoints** cho biết đây là slice được lab quản lý; giá trị label hợp lệ, không giả danh controller hệ thống.

Tương ứng ports:

~~~text
Pod client -> Service legacy-bridge:80
             -> EndpointSlice backend PodIP:8080
~~~

Để ý rằng **cổng 8080 được khai báo trực tiếp trong EndpointSlice**, không được tự sinh từ một Pod selector.

### 14.7. Bước 6 — Xác thực và apply EndpointSlice

~~~bash
kubectl apply --dry-run=server -f legacy-bridge-endpointslice.yaml
kubectl apply -f legacy-bridge-endpointslice.yaml
kubectl -n bridge-lab get endpointslice legacy-bridge-manual -o yaml
kubectl -n bridge-lab get endpointslices \
  -l 'kubernetes.io/service-name=legacy-bridge' -o wide
~~~

Đối chiếu:

- **addressType: IPv4** khớp Pod IP.
- **endpoints[].addresses[0]** là IP thật của backend-sim.
- **ports[].name: http** khớp Service port name.
- **ports[].protocol: TCP** và **ports[].port: 8080** đúng HTTP server.
- **conditions.ready: true** do bạn đặt thủ công.
- Namespace/labels đúng.

**Apply thành công không chứng minh đường forwarding hoạt động**. Phải tạo một client trong cluster để thử.

### 14.8. Bước 7 — Lưu file bridge-client.yaml

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: bridge-client
  namespace: bridge-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          echo "DNS lookup:"
          nslookup legacy-bridge.bridge-lab.svc.cluster.local
          echo "Request through Service:"
          wget -T 5 -qO- http://legacy-bridge.bridge-lab.svc.cluster.local/
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Nếu cluster không dùng DNS domain **cluster.local**, đổi hostname trong command thành **legacy-bridge.bridge-lab.svc** hoặc domain thực của cluster. Tránh nhầm lỗi DNS domain với lỗi EndpointSlice.

Chạy client:

~~~bash
kubectl apply --dry-run=server -f bridge-client.yaml
kubectl apply -f bridge-client.yaml
kubectl -n bridge-lab wait \
  --for=jsonpath='{.status.phase}'=Succeeded \
  pod/bridge-client --timeout=120s
kubectl -n bridge-lab logs pod/bridge-client
~~~

Kỳ vọng:

- **nslookup** trả địa chỉ ClusterIP của Service.
- **wget** qua Service:80 nhận JSON có **"message": "external backend simulator"**.
- Không cần Service selector khớp nhãn của backend Pod vì **EndpointSlice đã được quản lý thủ công**.

Nếu Pod client chưa hoàn tất, xem:

~~~bash
kubectl -n bridge-lab get pods -o wide
kubectl -n bridge-lab describe pod bridge-client
kubectl -n bridge-lab get events --sort-by=.metadata.creationTimestamp
~~~

Phân biệt image pull/quota, DNS failure, NetworkPolicy và lỗi endpoint. **kubectl wait** chỉ đợi điều kiện, không thay logs/Events trong chẩn đoán.

### 14.9. Bước 8 — Kiểm chứng EndpointSlice không tự biết backend hỏng

Một thí nghiệm tùy chọn trong **namespace lab**: giả lập tình trạng endpoint không sẵn sàng **mà không cần tắt Pod**, bằng cách đổi condition thủ công:

~~~bash
kubectl -n bridge-lab patch endpointslice legacy-bridge-manual \
  --type=json \
  -p='[{"op":"replace","path":"/endpoints/0/conditions/ready","value":false}]'

kubectl -n bridge-lab get endpointslice legacy-bridge-manual \
  -o jsonpath='{.endpoints[0].conditions.ready}{"\n"}'
~~~

Dữ liệu EndpointSlice giờ thông báo endpoint **không Ready**. Service dataplane bình thường sẽ không chọn endpoint này cho traffic mới khi không có publishNotReadyAddresses đặc biệt.

Nếu muốn xác minh bằng client mới, xóa **đúng Pod client lab** rồi tạo lại:

~~~bash
kubectl -n bridge-lab delete pod bridge-client --wait=true
kubectl apply -f bridge-client.yaml
kubectl -n bridge-lab get pod bridge-client -w
kubectl -n bridge-lab logs pod/bridge-client
~~~

Kỳ vọng request có thể thất bại vì Service **không có Ready endpoint**, dù Pod backend-sim vẫn đang chạy. Dừng lệnh watch bằng **Ctrl+C** khi đã thấy kết quả; việc dừng watch không xóa Pod.

**Đây là minh họa có chủ đích:** condition EndpointSlice do bên quản lý đặt có thể tách rời sức khỏe thật của backend. Một hệ thống production cần health controller chính xác để điều kiện này không bị sai.

Khôi phục condition rồi tạo client mới nếu muốn:

~~~bash
kubectl -n bridge-lab patch endpointslice legacy-bridge-manual \
  --type=json \
  -p='[{"op":"replace","path":"/endpoints/0/conditions/ready","value":true}]'

kubectl -n bridge-lab delete pod bridge-client --wait=true
kubectl apply -f bridge-client.yaml
kubectl -n bridge-lab wait \
  --for=jsonpath='{.status.phase}'=Succeeded \
  pod/bridge-client --timeout=120s
kubectl -n bridge-lab logs pod/bridge-client
~~~

Nếu có GitOps hoặc reconciler quản lý EndpointSlice, đừng patch thủ công vì nó có thể bị ghi đè hoặc xung đột ownership. Lab giả định chính bạn là người quản lý thủ công.

### 14.10. Bước 9 — Đối chiếu với kết nối trực tiếp tới Pod IP

Để xác nhận forwarding từ Service, có thể thử truy cập backend Pod IP trực tiếp từ một Pod debug có công cụ HTTP (nếu quyền và CNI cho phép). Tuy nhiên, **truy cập PodIP:8080 trực tiếp không chứng minh selectorless Service đang hoạt động**; kiểm tra quan trọng vẫn là **legacy-bridge.bridge-lab.svc:80**.

Sự khác biệt:

~~~text
Trực tiếp:  Pod client -> PodIP:8080
Qua Service: Pod client -> ClusterIP:80 -> EndpointSlice -> PodIP:8080
~~~

Nếu đường trực tiếp thành công nhưng qua Service thất bại, ưu tiên kiểm tra Service/EndpointSlice labels/ports/dataplane. Nếu cả hai thất bại, cần xem Pod process, NetworkPolicy hoặc Pod network.

### 14.11. Bước 10 — Dọn lab

~~~bash
kubectl -n bridge-lab delete pod bridge-client --ignore-not-found
kubectl -n bridge-lab delete endpointslice legacy-bridge-manual --ignore-not-found
kubectl -n bridge-lab delete service legacy-bridge --ignore-not-found
kubectl -n bridge-lab delete pod backend-sim --ignore-not-found
~~~

**Xóa EndpointSlice thủ công một cách tường minh.** Không mặc định việc xóa Service sẽ tự dọn slice nếu nó không có ownerReference phù hợp.

Chỉ xóa namespace **bridge-lab** khi do bạn tạo riêng và đã xác minh không có tài nguyên người khác. Không xóa những EndpointSlices lạ xuất hiện trong namespace chung.

## 15. Từ lab tới backend máy ảo ngoài Pod

Giai đoạn trên dùng **Pod IP** chỉ để mô phỏng một backend reachable. Trong ứng dụng thực tế, **Service không selector** sẽ trỏ tới **IP của VM/bare-metal/API ngoài cluster**, không phải Pod được chọn bởi Kubernetes.

Ví dụ kiến trúc:

~~~text
Java Deployment trong cluster
    |
    v
legacy-payment.integration.svc:80 (ClusterIP)
    |
    v
EndpointSlice:
  10.50.20.10:8080  ready
  10.50.20.11:8080  ready
    |
    v
Hai VM trong subnet riêng qua VPN/peering
~~~

### 15.1. Quy trình chuyển sang endpoint ngoài thực

**Chỉ làm khi đội mạng xác nhận một backend ngoài cluster đã được cấp phép, đã có route và tài khoản kiểm thử.** Không tùy tiện khai báo địa chỉ private của bên khác để “test”.

1. Lấy IP/port thật của backend, giao thức TCP/UDP và hostname/certificate nếu TLS.
2. Kiểm tra đường mạng từ namespace/Pod client đến backend **theo policy được phép**, không sửa firewall trên production chỉ để thử.
3. Tạo selectorless Service tại namespace tích hợp hoặc dùng Service có sẵn theo nguồn desired state.
4. Tạo EndpointSlice với **addressType** và **ports[].port** đúng; thay địa chỉ Pod mô phỏng bằng IP backend thật.
5. Đưa đúng trạng thái **ready**, tốt nhất qua health controller hoặc quy trình kiểm tra độc lập.
6. Kiểm tra từ client trong cluster: DNS Service → ClusterIP → endpoint → response nghiệp vụ.
7. Bật monitoring và cảnh báo endpoint health, latency, timeouts, IP drift.
8. Ghi lại ownership, nguồn inventory và kế hoạch rollback khi backend đổi IP.

Nếu backend là HTTPS, không đơn thuần dùng **wget HTTP** của lab. Dùng client TLS đúng, tin cậy CA phù hợp, kiểm tra hostname/SNI và auth; không dùng **-k/--insecure** làm biện pháp thường trực.

### 15.2. Khi backend đổi IP

Giả sử VM mới có IP **10.50.20.12**:

~~~yaml
endpoints:
  - addresses: ["10.50.20.12"]
    conditions:
      ready: true
~~~

Đây là **đoạn trong EndpointSlice**, không phải YAML độc lập. Khi sửa, phải giữ metadata service-name/managed-by, addressType, port và các endpoints khác theo thiết kế. Đảm bảo backend mới đã được xác minh trước khi gỡ backend cũ.

**Không sửa Service ClusterIP** chỉ để đổi IP backend. Mục đích của abstraction là giữ tên/ClusterIP của Service ổn định trong khi tập endpoints thay đổi.

### 15.3. Nếu VM chỉ có hostname và IP thay đổi thường xuyên

Giải pháp chỉ lưu IP thủ công có thể dễ stale. Chọn một trong các hướng:

- **ExternalName** khi client có thể dùng DNS và TLS hostname đúng.
- Một **reconciler DNS-to-IP** có trách nhiệm resolve, health check và cập nhật EndpointSlice, chú ý TTL và nhiều IP.
- **Proxy/Gateway DNS-aware** được quản lý tập trung.
- Kết nối trực tiếp hostname của backend trong ứng dụng nếu không cần Kubernetes Service abstraction.

Cần phân biệt “service name trong Kubernetes ổn định” với “IP endpoint ổn định”. Chúng không tự trở thành cùng một thứ.

## 16. Chẩn đoán khi Service DNS phân giải nhưng request timeout

Làm từ trong ra ngoài, tránh thử sửa CNI hoặc firewall khi lỗi thật là EndpointSlice rỗng.

### 16.1. Đọc Service và xác nhận không selector

~~~bash
kubectl -n integration get service legacy-payment -o yaml
kubectl -n integration describe service legacy-payment
~~~

Kiểm tra:

- **spec.type** là ClusterIP hoặc loại chủ đích khác.
- **spec.selector** không tồn tại khi đúng mô hình selectorless.
- **spec.ports[].name/port/protocol/targetPort** đúng.
- ClusterIP được cấp và namespace đúng.
- Có controller hoặc GitOps nào đang thêm selector ngoài ý muốn không?

Nếu lỡ thêm selector, controller có thể bắt đầu tự tạo các EndpointSlices cho Pod khớp, làm tập backend khác dự kiến. Không sửa selector trong production khi chưa hiểu ownership và tác động lên traffic.

### 16.2. Đọc EndpointSlice liên kết thật

~~~bash
kubectl -n integration get endpointslices \
  -l 'kubernetes.io/service-name=legacy-payment' -o yaml

kubectl -n integration get endpointslice legacy-payment-backends-1 -o yaml
~~~

Kiểm tra:

- Cùng namespace và **service-name label** khớp.
- Có **managed-by** của đúng bên quản lý.
- **addressType** khớp IP addresses.
- **ports[].name/protocol/port** khớp mục đích Service.
- Endpoints đúng IP backend thật, không bị stale/loopback/link-local/ClusterIP.
- **conditions.ready** phản ánh backend có thể phục vụ.
- Nếu nhiều EndpointSlices, có endpoint trùng, lỗi hoặc stale bị sót không?

### 16.3. So DNS với đường dataplane

Từ Pod client được phép:

~~~text
nslookup legacy-payment.integration.svc
GET/TCP tới legacy-payment.integration.svc:80
GET/TCP trực tiếp tới 10.50.20.10:8080 (nếu policy cho phép)
~~~

Diễn giải:

- **DNS không phân giải:** kiểm tra CoreDNS/search domains, Service name/namespace và DNS policy.
- **DNS có ClusterIP nhưng ClusterIP request lỗi:** kiểm tra EndpointSlice, CNI/Service proxy và backend.
- **ClusterIP lỗi nhưng direct IP thành công:** nghi Service/EndpointSlice mapping hoặc dataplane.
- **Direct IP cũng lỗi:** nghi route/firewall/VM listener/backend health, nhưng còn phải xem nguồn/kênh test và NAT.
- **Kết nối TCP được nhưng HTTP/TLS lỗi:** nghi protocol, host/SNI, auth hoặc application contract.

### 16.4. Kubernetes chỉ thấy mong muốn, không thấy hết trạng thái VM

Kubernetes API có thể hiển thị một EndpointSlice hoàn toàn hợp lệ trong khi VM đã tắt. Vì vậy ngoài lệnh kubectl, cần:

- Backend monitoring/logs từ máy ảo.
- Firewall/VPC flow logs, packet captures khi được phép.
- Health checks thực sự từ mạng có cùng đường đi với client.
- Latency/error rate tại Java client và backend.
- Audit thay đổi IP, firewall, chứng chỉ và endpoint controller.

Không xác định nguyên nhân bằng một lệnh **kubectl get svc** duy nhất.

## 17. Kịch bản migration: từ VM sang Pod-backed Service

Một doanh nghiệp đang đưa một ứng dụng thanh toán legacy từ VM lên Kubernetes, nhưng muốn giữ hostname **legacy-payment.integration.svc** ổn định cho các client Java.

### 17.1. Giai đoạn A — Backend VM ngoài cluster

~~~text
Service legacy-payment (không selector)
  -> EndpointSlice managed-by integration-controller
     -> VM 10.50.20.10:8080
     -> VM 10.50.20.11:8080
~~~

Application pods sử dụng **Service DNS:80** và không cần biết địa chỉ VM.

Tại giai đoạn này cần health checker/endpoint controller hoặc runbook quản lý VM IP, permissions và firewall. Không nên để một file YAML với IP cũ tồn tại vô thời hạn không ai chịu trách nhiệm.

### 17.2. Giai đoạn B — Canary tới backend mới

Có thể tạo một Deployment mới trong cluster và một Service khác **payment-v2** có selector để kiểm tra hành vi và dữ liệu. Đừng cập nhật EndpointSlice production ngay khi chỉ mới build image thành công.

Kiểm tra:

- New backend có tương thích API contract, timeout và lỗi trả về?
- Java client có idempotency key khi retry transaction?
- Cùng một request gửi tới VM và Pod có thể tạo giao dịch trùng không?
- DB schema, token, mTLS và network policies có tương thích?
- Nếu dùng canary theo tỷ lệ hoặc routing HTTP, có nên để reverse proxy/Gateway quyết định thay vì EndpointSlice thuần IP?

**EndpointSlice không phải công cụ định tuyến canary theo phần trăm có bảo đảm.** Dataplane không nhất thiết chia chính xác 10% connections đến backend mới chỉ vì có thêm một địa chỉ vào danh sách.

### 17.3. Giai đoạn C — Chuyển hoàn toàn sang Pod-backed Service

Khi các clients và hệ thống dữ liệu đã tương thích, có thể chuyển Service contract sang **Service có selector** trỏ Deployment mới theo một kế hoạch rollout riêng.

Hệ quả cần quản lý:

- Khi thêm selector vào Service, controller có thể bắt đầu tạo EndpointSlices do nó quản lý.
- EndpointSlices thủ công cũ **không tự biến mất** chỉ vì Service có selector mới.
- Nếu để đồng thời các slices cũ và mới, dataplane có thể có tập backend hỗn hợp **khác mong muốn**.
- Phải có kế hoạch chuyển traffic, drain VM và xóa EndpointSlices thủ công đúng thời điểm.
- Tránh làm Service không có Ready endpoints ngoài ý muốn.
- Khi rollback, cần hiểu nguồn endpoint nào được khôi phục; không tự giả định xóa selector sẽ tái tạo dữ liệu manual cũ.

Một phương án khác là giữ hai Services và thay đổi định tuyến ở tầng proxy/Gateway có canary/rollback rõ ràng; không nhất thiết biến một Service duy nhất qua nhiều loại ownership nếu rủi ro cao.

### 17.4. Ghi lại nguồn desired state

Sau migration, hãy cập nhật GitOps/Helm/controller ownership và dọn backend inventory cũ. Không để đồng thời một reconciler external-endpoints và một controller Pod-backed cùng sửa các slices trỏ tới Service mà không có ranh giới sở hữu rõ ràng.

## 18. NodePort và LoadBalancer với Service không selector

Service không selector **không bị giới hạn về mặt khái niệm ở ClusterIP**. Tùy API/dataplane và nền tảng, một NodePort hoặc LoadBalancer Service có thể sử dụng backend EndpointSlice do người dùng quản lý. Nhưng đây là **bề mặt mạng lớn hơn** và cần kiểm chứng thêm.

~~~mermaid
flowchart LR
    EX["Client bên ngoài"] --> LB["LoadBalancer / NodePort entrypoint"]
    LB --> S["Selectorless Service"]
    ES["Manual EndpointSlice: backend VM IP"] --> S
    S --> VM["Backend VM qua mạng được cấp phép"]
~~~

Những câu hỏi bắt buộc:

- Backend VM ngoài cluster có route/return path phù hợp khi entrypoint là NodePort/LoadBalancer không?
- LB/controller có health checking nào; nó kiểm tra node, Service hay backend thực?
- **externalTrafficPolicy: Local** có semantics phù hợp với external endpoints không có Pod nodeName? Không tự giả định endpoint ngoài VM là local trên node nào.
- Source IP sau NAT/proxy có được backend firewall cho phép?
- Có cần TLS termination, authentication, rate limit và WAF?
- Việc phơi backend legacy tới ngoài cluster có được security phê duyệt không?

**Bài lab chỉ tạo ClusterIP.** Đừng đổi thành NodePort/LoadBalancer để “thử cho dễ truy cập” nếu cluster nối mạng public hoặc chưa có security policy.

## 19. Bảng tình huống và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh/hành động |
| --- | --- | --- |
| DNS Service đúng nhưng TCP timeout | Endpoint stale, thiếu route/firewall, backend không listen | EndpointSlice IP/port, thử direct path được phép, flow logs |
| Service không có EndpointSlice | Chưa tạo slice thủ công hoặc sai service-name/namespace | Tìm theo nhãn kubernetes.io/service-name |
| EndpointSlice tồn tại nhưng Service không dùng | service-name sai, port name/protocol không tương ứng, dataplane chưa hội tụ | So Service và EndpointSlice YAML |
| EndpointSlice ready=true nhưng VM đã chết | Health không được cập nhật | Health check ngoài Kubernetes, sửa readiness hoặc gỡ endpoint |
| Backend healthy nhưng endpoint ready=false | Controller/manual trạng thái stale | Kiểm tra health source và reconciler |
| Endpoint IP là ClusterIP của Service khác | Dùng virtual IP không được hỗ trợ làm endpoint | Trỏ IP backend thật hoặc gọi Service kia trực tiếp |
| Endpoint IP là 127.0.0.1/169.254.x.x | Địa chỉ không phù hợp cho endpoint chung | Sửa sang IP routeable được cấp phép |
| IPv4 backend nhưng addressType IPv6 | Không khớp family | Khai báo family/địa chỉ đúng |
| Sử dụng hostname FQDN trong EndpointSlice để kube-proxy proxy | Dataplane không resolve hostname theo kỳ vọng | Dùng IP và controller update hoặc ExternalName/proxy |
| Client gọi port 8080 của Service thay vì port 80 | Nhầm backend port với Service port | Gọi DNS Service:80, ES backend:8080 |
| TCP connect được nhưng HTTP 404 | Sai path/Host hoặc backend khác hợp đồng | Kiểm tra URL, request headers, backend logs |
| HTTPS lỗi hostname verification | Service alias không khớp certificate/SNI | Thiết kế hostname hoặc proxy TLS đúng |
| Từ VM gọi được nhưng từ Pod không | CNI egress/routing, source SNAT, NetworkPolicy | Test từ Pod client, flow logs, firewall |
| Từ Pod gọi trực tiếp IP được nhưng qua ClusterIP lỗi | Service/EndpointSlice mapping hoặc dataplane | Service ports, labels, conditions, CNI |
| kubectl port-forward service thất bại | Service không selector không map tới Pod | Dùng Pod client, không biến API server thành proxy |
| kubectl get endpoints rỗng nhưng EndpointSlice có dữ liệu | Đang dùng EndpointSlice thủ công, Endpoints API khác | Đọc EndpointSlices theo service-name |
| Client Java chỉ thấy một backend | Long-lived connections, pooling, DNS/affinity | Metrics từng backend, connection pool, retry |
| Traffic vẫn tới VM cũ sau thay IP | Conntrack/long-lived TCP, stale slice khác | So mọi EndpointSlices, drain, connection lifecycle |
| Cùng Service vừa có VM vừa có Pod mới ngoài ý muốn | Manual slices còn lại sau khi thêm Service selector | Rà ownership/labels, kế hoạch migration |
| Health checker liên tục thay ready true/false | Timeout sát ngưỡng, phụ thuộc chập chờn | Backoff, hysteresis, health budget, alert |
| Xóa Service rồi EndpointSlice vẫn còn | Slice thủ công không có ownerRef/cleanup policy | Xóa slice cụ thể và cập nhật automation |
| Không có quyền patch EndpointSlice | RBAC/Admission policy | Dùng ServiceAccount đúng namespace và quyền tối thiểu |
| Service có backend ngoài nhưng chưa bảo mật | IP ngoài allowlist, thiếu TLS/auth | Xác thực destination, TLS, egress policies, audit |
| HPA tăng Pods nhưng VM quá tải | Service proxy không giới hạn năng lực backend | Rate limit, circuit breaker, pool sizing, load test |
| Một IP backend ngoài đổi liên tục | DNS rotation/cloud lifecycle nhưng slice tĩnh | ExternalName/proxy hoặc reconciler tự cập nhật IP |

### 19.1. Tránh sửa những thứ không liên quan

Một số phản ứng không giải quyết nguyên nhân:

- **Tăng replicas Deployment Java** khi backend VM không reachable: có thể tạo nhiều request lỗi hơn.
- **Tăng CPU/memory limit của client** khi IP trong EndpointSlice đã stale.
- **Mở toàn bộ egress ra Internet** khi chỉ thiếu route tới một subnet private.
- **Gắn selector giả vào Service** chỉ để port-forward: có thể đổi tập endpoints và gây mất traffic.
- **Đặt mọi endpoint ready=true** để “có backend”: có thể gửi traffic tới máy đã chết.
- **Tắt TLS certificate verification** khi hostname không phù hợp: tạo lỗ hổng bảo mật.
- **Xóa toàn bộ EndpointSlices namespace** để reset: có thể phá nhiều Services khác.

Hãy đọc đúng **một Service và các EndpointSlices do mình sở hữu**, xác định tầng lỗi rồi thay đổi hẹp nhất có thể.

## 20. Quan sát và runbook vận hành backend ngoài

Một selectorless Service vận hành lâu dài cần thông tin từ cả Kubernetes lẫn hệ thống ngoài:

| Tầng | Tín hiệu nên có |
| --- | --- |
| Service | Tên, namespace, ClusterIP, ports, thay đổi spec và ownership |
| EndpointSlice | Danh sách địa chỉ, ports, conditions, managed-by, thời điểm update |
| Controller/health monitor | Kết quả health, số backend reachable, failed checks, reconcile errors |
| Client app | Request rate, error rate, timeout, latency, circuit breaker state |
| Backend VM | Listener, process, logs, CPU/memory, saturation, TLS cert |
| Mạng | VPC/VPN routes, firewall drops, SNAT source IP, TCP resets, RTT |
| Bảo mật | Audit EndpointSlice writes, allowlist changes, auth/TLS failures |

### 20.1. Những cảnh báo hữu ích

Cân nhắc cảnh báo khi:

- Service không selector **không có EndpointSlice hợp lệ**.
- Số endpoints **ready** xuống 0 hoặc dưới mức tối thiểu.
- Backend latency/error rate vượt ngưỡng hợp đồng SLO.
- EndpointSlice địa chỉ khác inventory/source of truth.
- Reconciler không đối soát thành công trong một khoảng thời gian.
- Endpoint IP thay sang CIDR chưa phê duyệt.
- Chứng chỉ backend gần hết hạn.
- DNS/ClusterIP thành công nhưng request nghiệp vụ thất bại kéo dài.

**Không chỉ monitor Pod Ready** vì backend là VM không có Pod status trong cluster.

### 20.2. Runbook tóm tắt khi backend ngoài không phản hồi

1. Xác nhận context, namespace, Service name và thời điểm lỗi.
2. Đọc Service không selector và EndpointSlices theo **kubernetes.io/service-name**.
3. Kiểm tra IP/port/conditions/managed-by/owner của các slices.
4. Thử từ Pod client trong namespace theo chính sách được phép.
5. Kiểm tra DNS Service, direct backend IP và TLS/app contract theo từng tầng.
6. Xác minh backend VM và flow logs từ đội mạng.
7. Nếu IP lỗi, cập nhật inventory/source of truth rồi reconcile EndpointSlice, không patch ngoài GitOps tùy tiện.
8. Nếu cần drain, gỡ Ready endpoint theo kế hoạch và theo dõi kết nối còn tồn tại.
9. Xác minh response từ client Java, logs và error rate đã khôi phục.
10. Ghi lại nguyên nhân, thay đổi và cách ngăn stale endpoint tái diễn.

### 20.3. Java client cần bảo vệ gì?

Dù Service cung cấp một tên ổn định, Java client vẫn cần:

- **Connect timeout** và **read/request timeout** hợp lý, không đợi vô hạn.
- Retry **có giới hạn** cho lỗi tạm thời, có backoff và jitter.
- Circuit breaker để tránh làm quá tải VM đang suy giảm.
- Connection pool với giới hạn, idle/keepalive phù hợp.
- Idempotency cho request có side effects (thanh toán, gửi thông báo, ghi dữ liệu).
- TLS hostname verification và trust store chuẩn.
- Metrics với label Service/operation thay vì log token hoặc dữ liệu nhạy cảm.
- Xử lý failover mà không tạo giao dịch trùng hoặc gây bão retry khi không còn endpoint Ready.

Kubernetes Service không tự cung cấp những bảo vệ ở tầng ứng dụng đó.

## 21. Checklist trước khi phát hành selectorless Service

### Cấu trúc API

- [ ] Service **thật sự không có spec.selector** và có tên/namespace đúng.
- [ ] Service type, ClusterIP, **ports[].name/port/targetPort/protocol** đúng contract.
- [ ] EndpointSlice có **kubernetes.io/service-name** trùng tên Service.
- [ ] EndpointSlice có **endpointslice.kubernetes.io/managed-by** riêng và owner rõ ràng.
- [ ] EndpointSlice cùng namespace và địa chỉ **addressType** phù hợp.
- [ ] Endpoints dùng **IP backend thật**, không loopback/link-local/ClusterIP Service khác.
- [ ] EndpointSlice ports.name/protocol/port đúng listener.
- [ ] Không có stale/trùng EndpointSlices ngoài ý muốn.

### Mạng và an toàn

- [ ] Node/CNI có route đến subnet backend ngoài và đường về hoạt động.
- [ ] Firewall/VPN/peering cho đúng nguồn đích và source IP sau NAT.
- [ ] Egress NetworkPolicy có tác dụng theo CNI; không giả định tự bảo vệ đủ.
- [ ] TLS/SNI/hostname và authentication được kiểm chứng.
- [ ] Quyền sửa EndpointSlices/Services được giới hạn bằng RBAC và admission.
- [ ] Backend IP thuộc allowlist được phê duyệt, không dùng endpoint ngoài ý muốn.

### Vận hành và thay đổi

- [ ] Health checker/controller xác định **ready** và xử lý VM outage.
- [ ] Có cơ chế thay IP, gỡ/thêm endpoint và chống flapping.
- [ ] Có nguồn desired state, review, audit, monitoring và owner chịu trách nhiệm.
- [ ] Client ứng dụng có timeout/retry/backoff/circuit breaker phù hợp.
- [ ] Có kế hoạch drain và rollback khi endpoint thay.
- [ ] Đã thử DNS/ClusterIP **từ Pod client**, không chỉ kubectl get Service.
- [ ] Không phụ thuộc vào **kubectl port-forward service** với backend ngoài.
- [ ] Có cảnh báo khi không còn Ready endpoints hoặc VM không reachable.
- [ ] Đã xác định cleanup/ownerReference của EndpointSlice thủ công.
- [ ] Khi chuyển sang Pod-backed Service, đã xử lý đồng thời manual và auto endpoints.

## 22. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Không selector nghĩa Service chọn mọi Pod” | Không tự chọn Pod; cần EndpointSlice quản lý riêng |
| “Có ClusterIP/DNS là có backend khỏe” | Phải có endpoints hợp lệ và đường mạng |
| “EndpointSlice được tạo thủ công rồi Kubernetes tự health check VM” | Ready/IP do bên quản lý tự cập nhật |
| “Service port và endpoint port bắt buộc bằng nhau” | Có thể Service:80 → endpoint:8080 |
| “targetPort tự làm Kubernetes tìm port VM” | EndpointSlice.ports[].port khai báo port backend trực tiếp |
| “EndpointSlice chỉ cần trùng tên Service” | Cần label **kubernetes.io/service-name** và namespace đúng |
| “managed-by có thể giả danh controller chuẩn” | Dùng label riêng phản ánh quyền sở hữu thực |
| “ClusterIP của Service B là endpoint hợp lệ cho Service A” | Không dùng Service virtual IP làm backend |
| “IP backend có thể là 127.0.0.1 để trỏ cùng node” | Loopback không phù hợp làm endpoint chung |
| “Kube-proxy tự resolve EndpointSlice FQDN như hostname” | Không giả định hỗ trợ FQDN routing; dùng IP hoặc DNS-aware solution |
| “Service DNS thường trả VM IP trực tiếp” | Selectorless ClusterIP DNS thông thường trả ClusterIP |
| “ExternalName giống ClusterIP+EndpointSlice” | ExternalName là DNS alias, không cùng proxy path |
| “kubectl port-forward service hoạt động với mọi Service” | Selectorless Service không có Pod mapping, API server có thể từ chối |
| “kubectl get endpoints là nguồn duy nhất” | Phải đọc EndpointSlices |
| “Đổi IP VM thì Kubernetes sẽ tự update slice” | Cần controller/runbook riêng |
| “ready=true nghĩa VM chắc chắn khỏe” | Chỉ là trạng thái được khai báo |
| “Đổi EndpointSlice không ảnh hưởng kết nối cũ” | Conntrack/keepalive có thể còn dùng backend cũ |
| “Service proxy cung cấp circuit breaker và HTTP retry” | Ứng dụng/proxy cấp cao phải đảm trách |
| “NetworkPolicy bảo đảm mọi IP VM bị chặn theo mặc định” | Phụ thuộc CNI/policy/egress và NAT |
| “Đổi selector để chuyển migration sẽ xóa các slice thủ công” | Slice thủ công cần được quản lý/xóa đúng chủ thể |
| “Xóa Service sẽ xóa mọi EndpointSlice thủ công” | Không chắc nếu không có ownerReference/cleanup policy |
| “Thêm VM endpoint vào slice tạo tỷ lệ canary cố định” | EndpointSlice không phải công cụ canary phần trăm |

## 23. Câu hỏi tự kiểm tra

1. Khi nào bạn cần **Service không có selector** thay vì Service Pod-backed có selector?
2. Service không selector còn có ClusterIP và DNS nội bộ không?
3. Vì sao Service không selector không tự chọn Pod dù trong namespace có các Pod đang Ready?
4. Hai label nào trên EndpointSlice giúp liên kết Service và xác định bên quản lý?
5. Nếu Service tên **legacy-payment** có port 80 và VM nghe 8080, giá trị nào phải có trong **EndpointSlice.ports[].port**?
6. Nếu khai báo nhầm **addressType: IPv6** cho IPv4 backend, vấn đề gì xảy ra?
7. Vì sao không nên dùng **ClusterIP của Service khác** làm địa chỉ endpoint?
8. **conditions.ready: true** của external endpoint có được kubelet tự đo không?
9. Khi VM tắt nhưng slice vẫn ready=true, client có thể gặp tình huống gì?
10. Vì sao phải kiểm tra đường mạng hai chiều và SNAT/source IP?
11. DNS của selectorless ClusterIP Service thông thường trả ClusterIP hay IP VM?
12. **ExternalName** khác selectorless ClusterIP + EndpointSlice ở đâu?
13. Khi gọi HTTPS qua alias Service, vì sao TLS hostname/SNI có thể lỗi?
14. Vì sao **kubectl port-forward service** không phải cách kiểm tra đáng tin cậy với external endpoint?
15. Lab dùng Pod backend mô phỏng có phải tình huống endpoint ngoài Kubernetes thật không? Phần nào là mô phỏng?
16. Khi backend-sim Pod được tạo lại với Pod IP mới, EndpointSlice thủ công có tự cập nhật không?
17. Nếu Service DNS phân giải nhưng request timeout, những tầng nào cần kiểm tra theo thứ tự?
18. Nếu IP trực tiếp reachable nhưng Service ClusterIP không, cần kiểm tra labels/ports/conditions nào?
19. Vì sao quyền **update EndpointSlice** nhạy cảm về mặt bảo mật?
20. Làm thế nào một health controller cập nhật EndpointSlice mà không gây flapping liên tục?
21. Khi thay từ hai VM cũ sang Pod backend mới, vì sao cần xóa manual slices có kiểm soát?
22. Với headless Service không selector, DNS/client responsibility khác ClusterIP thế nào?
23. Có nên dùng EndpointSlice thuần để bảo đảm gửi 10% request tới canary không? Vì sao?
24. Nếu backend VM đổi IP theo DNS thường xuyên, giải pháp nào phù hợp hơn một danh sách IP thủ công bỏ quên?
25. Để vận hành integration dài hạn, bạn sẽ giám sát những tín hiệu Kubernetes, backend và network nào?

**Ghi nhớ:** **Service không selector giữ một tên/ClusterIP ổn định nhưng không tự tìm Pod hoặc backend.** Bạn phải tạo và quản lý **EndpointSlice** với đúng nhãn **kubernetes.io/service-name**, **endpointslice.kubernetes.io/managed-by**, địa chỉ IP và cổng backend. Khi backend ở ngoài Kubernetes, **readiness, IP rotation, health check, routing/firewall, TLS và bảo mật** là trách nhiệm của controller hoặc đội vận hành tích hợp. Hãy kiểm chứng bằng **Pod client qua Service DNS/ClusterIP**, đối chiếu EndpointSlice với trạng thái thật của VM và quản lý thay đổi theo nguồn desired state, thay vì chỉ dựa vào việc Service đã được apply thành công.
