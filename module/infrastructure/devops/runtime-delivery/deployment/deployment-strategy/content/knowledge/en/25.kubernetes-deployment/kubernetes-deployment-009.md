# Phân biệt Canary theo số replica với Canary có trọng số định tuyến

> **Chương:** Triển khai Kubernetes  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích hai cách chia traffic Canary: dựa trên số Pod/replica và dựa trên trọng số định tuyến.
2. Tính tỷ lệ endpoint candidate theo số replica và phân biệt tỷ lệ đó với tỷ lệ request thực tế.
3. Giải thích vì sao Kubernetes Service không cung cấp traffic weight theo từng Pod.
4. Thiết kế Service chung cho stable/canary và hai Service riêng cho weighted routing.
5. Chọn cách chia traffic dựa trên yêu cầu kiểm soát, loại kết nối, hạ tầng gateway và năng lực vận hành.
6. Nhận diện ảnh hưởng của readiness, HPA, session affinity, HTTP keep-alive, HTTP/2, WebSocket và gRPC stream.
7. Đo tỷ lệ traffic thực tế theo version, đánh giá health và điều chỉnh từng bước promotion.
8. Rollback Canary bằng cách scale candidate hoặc đưa routing weight về 0 theo quy trình an toàn.

## 1. Canary có hai cách phân phối traffic phổ biến

Canary là cách đưa phiên bản mới vào production với một phần workload nhỏ, quan sát kết quả rồi tăng dần phạm vi nếu các điều kiện an toàn đạt. Trong Kubernetes, có hai cách triển khai thường gặp:

- **Canary theo số replica:** stable và candidate cùng xuất hiện trong endpoint pool của một Service. Số Pod Ready của mỗi version tạo ra tỷ lệ endpoint tương ứng.
- **Canary có trọng số định tuyến:** stable và candidate có Service riêng. Ingress, Gateway API, service mesh hoặc cloud load balancer chia traffic theo trọng số được cấu hình.

Hai cách có thể cùng hướng tới mục tiêu đưa 5% hoặc 10% traffic tới candidate, nhưng cơ chế điều khiển khác nhau. Số replica điều khiển số endpoint có thể được chọn; routing weight điều khiển tỷ lệ phân phối ở lớp định tuyến mà nền tảng hỗ trợ.

**Tỷ lệ replica không phải cam kết về tỷ lệ request.** Nếu cần một tỷ lệ traffic rõ ràng để thử nghiệm, cần định tuyến có trọng số và đo lại traffic thực tế. Ngay cả routing weight cũng cần được xác minh vì sticky session, connection reuse, retry và cách triển khai của gateway có thể làm phân phối quan sát được khác tỷ lệ cấu hình.

## 2. Canary theo số replica hoạt động thế nào?

### 2.1. Nguyên lý

Một Service chọn các Pod theo label selector. Nếu stable và canary cùng có label được selector chọn, EndpointSlice của Service sẽ chứa endpoint từ cả hai phiên bản.

Ví dụ:

- Stable có 9 Pod Ready.
- Canary có 1 Pod Ready.
- Service chọn cả hai nhóm.

Tổng cộng có 10 endpoint Ready. Tỷ lệ candidate theo số endpoint là:

\[
\text{Candidate endpoint share} =
\frac{\text{Canary ready replicas}}
{\text{Stable ready replicas}+\text{Canary ready replicas}}
\]

Trong ví dụ:

\[
\frac{1}{9+1}=10\%
\]

Con số 10% mô tả tỷ lệ endpoint candidate trong pool. Nó chỉ xấp xỉ tỷ lệ traffic khi các endpoint có năng lực tương đương và cơ chế phân phối thực tế tạo ra tải tương đối đồng đều. Không nên báo cáo đây là 10% request chính xác.

### 2.2. Cấu trúc Deployment và Service chung

Stable và canary dùng label chung để Service chọn cả hai, đồng thời có label riêng để quản lý version.

Ví dụ Deployment stable:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-stable
  namespace: production
spec:
  replicas: 9
  selector:
    matchLabels:
      app: catalog-api
      track: stable
  template:
    metadata:
      labels:
        app: catalog-api
        track: stable
        version: v1
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

Deployment candidate:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-canary
  namespace: production
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog-api
      track: canary
  template:
    metadata:
      labels:
        app: catalog-api
        track: canary
        version: v2
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

Service chung chọn label app, không chọn track:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: production
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

Cả Pod stable và canary đều có label app: catalog-api nên có thể trở thành endpoint của Service. Label track giúp Deployment quản lý Pod của riêng nó, nhưng không giới hạn Service chung.

Nếu Service selector vô tình có thêm track: stable, Pod canary sẽ không được đưa vào endpoint pool và không nhận traffic. Nếu selector không khớp label nào, Service không có endpoint Ready để phục vụ.

### 2.3. Tăng tỷ lệ bằng cách scale replica

Có thể điều chỉnh số replica theo từng giai đoạn:

| Giai đoạn | Stable Ready | Canary Ready | Candidate endpoint share |
|---|---:|---:|---:|
| Bắt đầu | 19 | 1 | 5% |
| Mở rộng | 9 | 1 | 10% |
| Tiếp tục | 7 | 3 | 30% |
| Gần hoàn tất | 1 | 9 | 90% |
| Promote xong | 0 | 10 | 100% |

Các tỷ lệ trong bảng là tỷ lệ endpoint theo số Pod Ready. Chúng không đảm bảo cùng tỷ lệ request, session hoặc người dùng.

Khi thay đổi replica, EndpointSlice cần được cập nhật và kube-proxy/gateway cần hội tụ. Tỷ lệ quan sát có thể chuyển dần thay vì đổi ngay lập tức.

### 2.4. Điểm mạnh

- Dùng Kubernetes Service và Deployment cơ bản.
- Không bắt buộc có gateway hỗ trợ weighted routing.
- Có thể triển khai trong môi trường đơn giản với ít thành phần.
- Tăng/giảm candidate bằng cách scale replica.
- Pod readiness tự loại endpoint chưa sẵn sàng khỏi tập endpoint phục vụ.
- Dễ hiểu khi workload là request ngắn, stateless và các Pod có năng lực tương đương.

### 2.5. Hạn chế

- Chỉ điều khiển tỷ lệ endpoint, không điều khiển chính xác tỷ lệ request.
- Mỗi Pod thường được xem là một endpoint ngang nhau dù CPU, memory hoặc năng lực xử lý khác nhau.
- HPA scale stable/canary có thể làm thay đổi tỷ lệ endpoint ngoài dự kiến.
- Một số client/connection có thể giữ traffic trên một Pod trong thời gian dài.
- Không thuận tiện nếu cần tỷ lệ rất nhỏ như 1% trong khi số replica ít.
- Không dễ chia theo user, tenant, header hoặc cookie.
- Khó tách traffic candidate khỏi stable nếu cả hai cùng nằm trong một Service và không có routing layer khác.

## 3. Vì sao tỷ lệ replica không bằng tỷ lệ request?

### 3.1. Service chọn endpoint, không cấu hình weight cho từng Pod

Kubernetes Service cung cấp một địa chỉ ổn định và phân phối kết nối tới các endpoint phù hợp. Service selector không có field để khai báo Pod A nhận 90% request, Pod B nhận 10%.

Ở tầng dữ liệu, cách phân phối phụ thuộc implementation và network path. kube-proxy có thể dùng iptables hoặc IPVS; CNI, proxy sidecar, gateway và cloud load balancer cũng có thể tham gia. Cần kiểm tra cụ thể cluster đang dùng.

Với nhiều đường đi thông dụng, backend được chọn khi một connection được thiết lập. Vì vậy, số request chạy qua một connection có thể rất khác nhau.

### 3.2. Keep-alive và HTTP/2

Ví dụ một client tạo một HTTP/2 connection tới một Pod và gửi hàng nghìn request multiplex qua connection đó. Nếu backend được chọn ở thời điểm tạo connection, các request tiếp theo trên connection vẫn đi qua cùng backend.

Do đó:

- 10% endpoint candidate không đảm bảo 10% HTTP request candidate.
- Một số connection có thể mang nhiều request hơn các connection khác.
- HTTP/2 multiplex có thể làm request count lệch mạnh so với connection count.
- gRPC streaming và WebSocket có thể giữ connection trong thời gian dài.

Với workload nhiều kết nối dài, số replica càng khó đại diện cho tỷ lệ message hoặc thời lượng traffic.

### 3.3. Năng lực Pod không đồng nhất

Giả sử stable Pod có 2 CPU và canary Pod có 1 CPU. Dù mỗi Pod chiếm một endpoint, năng lực xử lý không giống nhau.

Ngược lại, canary có thể dùng image mới tiêu tốn CPU cao hơn. Nếu chia traffic theo endpoint count, một Pod candidate có thể bị quá tải trước khi tỷ lệ request tới nó đạt mức mong muốn.

Cần quan sát:

- Request/second trên mỗi Pod.
- CPU và throttling.
- Memory/GC.
- Active connections.
- Queue depth.
- Latency và error rate theo version.
- Dependency calls trên mỗi operation.

### 3.4. Session affinity

Nếu Service bật session affinity theo ClientIP, các connection từ cùng IP có thể tiếp tục được gửi tới cùng endpoint trong thời gian affinity có hiệu lực. Một NAT gateway hoặc corporate proxy có thể khiến nhiều user chia sẻ cùng IP.

Điều này làm phân phối theo replica lệch hơn nữa. Cookie affinity ở ingress/gateway cũng có thể giữ user ở một version lâu hơn tỷ lệ endpoint gợi ý.

### 3.5. Readiness và endpoint count

Pod chưa Ready thường không được chọn như endpoint phục vụ thông thường. Vì vậy công thức phải dùng số Pod Ready thực tế, không chỉ desired replicas trong Deployment.

Ví dụ:

- Stable desired replicas: 9, nhưng chỉ 8 Ready.
- Canary desired replicas: 1, nhưng chưa Ready.
- Endpoint pool thực tế có 8 stable và 0 canary.

Tỷ lệ candidate thực tế là 0%, dù cấu hình Deployment thể hiện 1 canary replica.

Cần phân biệt desired replicas, available replicas, ready endpoints và traffic thực sự quan sát được.

## 4. Canary có trọng số định tuyến hoạt động thế nào?

### 4.1. Nguyên lý

Trong weighted routing, stable và candidate được đặt sau hai backend riêng:

- Service stable chỉ chọn Pod stable.
- Service canary chỉ chọn Pod candidate.
- Gateway/Ingress/service mesh chọn backend theo weight.

Ví dụ cấu hình 90/10:

- Stable weight = 90.
- Canary weight = 10.
- Tổng weight = 100.

Gateway có thể phân phối request theo tỷ lệ đã cấu hình ở lớp L7. Tỷ lệ thực tế phụ thuộc implementation, session affinity, retry, connection reuse và phạm vi route.

### 4.2. Hai Service riêng

Service stable:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-stable
  namespace: production
spec:
  selector:
    app: catalog-api
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Service canary:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-canary
  namespace: production
spec:
  selector:
    app: catalog-api
    track: canary
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Mỗi Service chỉ đưa Pod đúng track vào EndpointSlice của nó. Gateway chọn một trong hai Service.

### 4.3. Ví dụ Gateway API HTTPRoute

Ví dụ minh họa dùng Gateway API:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-api
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
      namespace: networking
  hostnames:
    - catalog.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: catalog-stable
          port: 80
          weight: 90
        - name: catalog-canary
          port: 80
          weight: 10
```

Với Gateway API, backendRef weight thể hiện tỷ lệ tương đối giữa các backend trong cùng rule; ví dụ 90 và 10 tương ứng tỷ lệ mong muốn 90/10. Cần xác minh Gateway controller đang dùng hỗ trợ tính năng này và cách nó xử lý lỗi backend, retry, session affinity, connection reuse và cross-namespace reference.

Nếu controller không hỗ trợ hoặc chưa triển khai đầy đủ tính năng, cấu hình có thể bị từ chối hoặc hành vi không như mong đợi. Trạng thái Accepted/Programmed của route cần được kiểm tra trước khi coi việc chuyển traffic đã hoàn tất.

### 4.4. Ví dụ với service mesh

Service mesh có thể cung cấp weighted route tương tự. Ví dụ một VirtualService có thể đặt stable 90 và canary 10 rồi tăng dần theo từng bước.

Dù dùng Gateway API, service mesh hay cloud load balancer, hãy kiểm tra:

- Weight được áp dụng ở request hay connection.
- Có hỗ trợ cookie/header/consistent hash không.
- Retry có thể gửi lại request sang version khác không.
- Health của backend ảnh hưởng weight thế nào.
- Route update được phân phối tới proxy trong bao lâu.
- Có thể quan sát route config version trên từng proxy không.

Không giả định mọi ingress controller hoặc load balancer đều có semantics giống nhau.

## 5. So sánh hai cách Canary

| Tiêu chí | Theo số replica | Weighted routing |
|---|---|---|
| Cách chia | Số endpoint stable/canary | Weight ở gateway/proxy |
| Điều khiển tỷ lệ request | Gián tiếp, gần đúng | Trực tiếp hơn ở lớp routing |
| Hạ tầng cần có | Kubernetes Service/Endpoints | Gateway, service mesh hoặc LB hỗ trợ weight |
| Độ chính xác | Phụ thuộc connection và năng lực Pod | Phụ thuộc routing implementation và session behavior |
| Bước nhỏ | Bị giới hạn bởi số replica | Có thể cấu hình 1%, 5%, 10% nếu nền tảng hỗ trợ |
| HPA | Thay đổi replica có thể đổi tỷ lệ | Có thể scale riêng mà giữ weight |
| Long-lived connection | Dễ lệch request/message share | Weight có thể chỉ áp dụng lúc chọn connection/session |
| Target theo user/tenant | Không thuận tiện | Có thể hỗ trợ header, cookie, identity hoặc hash |
| Độ phức tạp | Thấp hơn | Cao hơn, thêm route/control plane |
| Rollback | Scale candidate về 0 hoặc loại endpoint | Đặt weight candidate về 0 hoặc bỏ backend |
| Phù hợp | Workload đơn giản, ít yêu cầu tỷ lệ chính xác | Release cần kiểm soát exposure và phân tích rõ |

### 5.1. Không nhầm maxSurge với traffic weight

Kubernetes Deployment RollingUpdate có các trường như maxSurge và maxUnavailable. Chúng điều khiển số Pod mới/cũ có thể tồn tại trong quá trình rollout.

- maxSurge không phải tỷ lệ traffic candidate.
- maxUnavailable không phải tỷ lệ request stable.
- Controller điều chỉnh ReplicaSet theo desired state.
- Service chọn các endpoint Ready khớp selector.

Trong một Deployment RollingUpdate, Pod của ReplicaSet cũ và mới có thể cùng nằm sau một Service trong một khoảng thời gian. Tỷ lệ Pod cũ/mới khi đó có thể ảnh hưởng phân phối connection, nhưng không phải một weighted routing policy có tỷ lệ request được bảo đảm.

Nếu cần dừng ở Canary 5%, quan sát, rồi mới quyết định lên 20%, hãy dùng cơ chế orchestration có thể giữ candidate ở một bước rõ ràng thay vì coi maxSurge là traffic percentage.

## 6. Hướng dẫn chọn cách phù hợp

### 6.1. Chọn theo replica khi

- Workload chủ yếu là HTTP request ngắn.
- Các Pod có cấu hình tài nguyên và năng lực gần tương đương.
- Không cần tỷ lệ request chính xác.
- Có thể chấp nhận phân phối gần đúng.
- Không có yêu cầu targeting theo user/tenant.
- Muốn giữ kiến trúc Kubernetes đơn giản.
- Số replica đủ lớn để điều chỉnh tỷ lệ theo bước chấp nhận được.

Cách này phù hợp cho smoke/canary nội bộ hoặc một số dịch vụ stateless có traffic phân phối tương đối đều.

### 6.2. Chọn weighted routing khi

- Cần tỷ lệ traffic rõ như 1%, 5%, 10%, 25%.
- Muốn giữ số replica độc lập với tỷ lệ exposure.
- Cần phân nhóm theo header, cookie, tenant hoặc identity.
- Stable và candidate có capacity khác nhau.
- Cần pause ở từng bước promotion.
- Có Gateway/service mesh/LB hỗ trợ và có khả năng quan sát route.
- Cần tách traffic giữa hai backend mà không dựa vào endpoint count.

Weighted routing thường phù hợp hơn khi cần đánh giá Canary có kiểm soát, nhưng yêu cầu vận hành gateway và route phải được kiểm thử.

### 6.3. Có thể kết hợp hai cách

Một hệ thống có thể dùng weighted routing để kiểm soát traffic và HPA/replica để cấp capacity cho từng backend.

Ví dụ:

- Stable Service có 10 Pod.
- Canary Service có 3 Pod.
- Gateway chia 95/5.
- HPA scale canary khi CPU/request hoặc concurrency tăng.
- Weight chỉ tăng khi metrics và capacity gate đạt.

Trong mô hình này, replica count quyết định năng lực backend; routing weight quyết định exposure. Hai biến được điều khiển riêng.

## 7. Tác động của HPA và autoscaling

### 7.1. Với replica-based Canary

Giả sử stable có 9 Pod, canary có 1 Pod. Candidate endpoint share ban đầu là 10%.

Nếu HPA scale stable lên 18 Pod nhưng canary vẫn 1 Pod:

\[
\frac{1}{18+1}\approx 5.26\%
\]

Candidate endpoint share giảm xuống khoảng 5,26%.

Nếu HPA scale canary từ 1 lên 3 trong khi stable vẫn 9:

\[
\frac{3}{9+3}=25\%
\]

Candidate endpoint share tăng lên 25% dù không có quyết định promotion.

Vì vậy, autoscaling độc lập có thể làm thay đổi exposure ngoài ý muốn. Cần:
- Theo dõi desired/ready replicas của từng track.
- Đặt policy để HPA không tự thay đổi tỷ lệ candidate ngoài giới hạn.
- Có controller điều phối replica ratio nếu dùng cách này.
- Đo actual request share theo version.
- Đặt capacity floor để candidate không bị quá tải.

### 7.2. Với weighted routing

Nếu Gateway giữ weight 95/5 trong khi HPA scale canary từ 2 lên 4 Pod, tỷ lệ routing vẫn hướng tới 5% ở lớp gateway. Tuy nhiên, số Pod canary tăng giúp backend có thêm capacity.

Điều này chỉ đúng khi weight nằm ở routing layer và route không tự thay đổi theo endpoint count. Candidate vẫn có thể quá tải nếu 5% traffic lớn hơn capacity của nhóm Pod hoặc nếu một tenant/cohort tạo tải bất thường.

### 7.3. Capacity planning

Không chọn weight chỉ dựa trên phần trăm. Hãy ước lượng:

- Peak request rate của cohort candidate.
- CPU/memory per request.
- Dependency call rate.
- Concurrent connections/streams.
- Queue depth và background work.
- Headroom khi retry hoặc failover.
- Capacity còn lại của stable khi candidate nhận traffic.

Canary 5% của một dịch vụ có 100.000 RPS vẫn có thể là 5.000 RPS. Tỷ lệ nhỏ không có nghĩa tải nhỏ.

## 8. Readiness, EndpointSlice và Service selector

### 8.1. Readiness quyết định endpoint có sẵn sàng phục vụ hay không

Pod có thể đang Running nhưng chưa Ready. Service thông thường chỉ đưa endpoint đủ điều kiện phục vụ vào tập endpoint Ready. Do đó, số replica trong Deployment khác số endpoint thực tế.

Trong Canary, readiness cần kiểm tra những điều kiện tối thiểu để Pod phục vụ traffic:

- Ứng dụng đã load config cần thiết.
- Dependency bắt buộc kết nối được.
- Schema/protocol tương thích.
- Cache warm-up nếu cần.
- Listener và handler đã sẵn sàng.
- Không đang draining.

Không dùng readiness để thay thế business health analysis. Một Pod có thể Ready nhưng candidate vẫn làm sai kết quả nghiệp vụ hoặc tăng latency.

### 8.2. Selector phải được kiểm tra cẩn thận

Hai cách triển khai cần selector khác nhau:

- Replica-based: một Service chọn label chung của cả stable và canary.
- Weighted routing: hai Service riêng, mỗi Service chọn đúng track.

Sai selector có thể dẫn tới:

- Candidate không nhận traffic.
- Stable và canary cùng lọt vào một backend Service ngoài dự kiến.
- Service canary vô tình chọn Pod stable.
- Endpoint count sai so với số replica.
- Traffic đi tới Pod chưa đúng version.

Kiểm tra EndpointSlice thực tế và nhãn Pod trước khi bắt đầu promotion.

### 8.3. Pod terminating và connection draining

Khi scale candidate xuống hoặc thay Pod, endpoint bị rút khỏi Service nhưng connection hiện tại có thể vẫn tồn tại tùy proxy/network path. WebSocket, gRPC stream và HTTP keep-alive cần graceful drain.

Trước khi scale về 0:

- Ngừng nhận connection mới.
- Đưa Pod vào trạng thái draining/NotReady.
- Cho request đang chạy hoàn tất trong giới hạn.
- Phát close/GOAWAY nếu protocol hỗ trợ.
- Theo dõi active connections và forced close.
- Xác nhận client reconnect hoặc retry an toàn.

## 9. Sticky session, user targeting và long-lived traffic

### 9.1. Connection-based distribution

Một gateway có thể chọn backend khi connection được thiết lập. Với HTTP/2, một connection có thể mang nhiều request; với WebSocket/gRPC streaming, connection có thể tồn tại lâu.

Do đó, cần biết weight được áp dụng tại thời điểm nào:

- Mỗi request.
- Mỗi connection.
- Mỗi session.
- Mỗi user hoặc tenant.
- Mỗi TCP flow.

Nếu gateway chỉ chọn backend khi mở connection, weight 10% có thể tạo ra 10% connection mới vào canary nhưng số message/request thực tế khác nhiều.

### 9.2. Sticky session

Sticky session giữ một user/session ở cùng backend hoặc cùng version trong một khoảng thời gian. Nó giúp trải nghiệm nhất quán nhưng làm traffic không còn là phép chia ngẫu nhiên độc lập ở mỗi request.

Cần xác định:

- Cookie/header nào dùng để affinity.
- TTL của affinity.
- Reconnect có giữ assignment không.
- Failover khi backend unhealthy.
- Session state có tương thích giữa stable/candidate không.
- Một user có nhiều device/session được phân nhóm ra sao.

### 9.3. Target theo tenant hoặc cohort

Nếu cần Canary theo tenant, weighted routing ngẫu nhiên 5% không nhất thiết chọn đúng nhóm tenant mong muốn. Có thể dùng consistent hash hoặc policy theo identity/header để một tenant luôn ở cùng cohort.

Cần bảo đảm:
- Assignment ổn định.
- Không đưa thông tin nhạy cảm vào header không được bảo vệ.
- Authorization được xác minh trước khi dùng identity để route.
- Tenant lớn không chiếm toàn bộ capacity candidate ngoài dự kiến.
- Có khả năng loại cohort hoặc tắt exposure khi có lỗi.

## 10. Cấu hình routing và thay đổi traffic theo từng bước

### 10.1. Promotion schedule

Một lịch promotion minh họa:

| Bước | Canary weight | Cửa sổ quan sát ví dụ | Quyết định |
|---|---:|---:|---|
| Smoke | 0% user traffic | Kiểm tra nội bộ | Chỉ tiếp tục khi health đạt |
| Canary nhỏ | 1% | 10–15 phút và đủ mẫu | Kiểm tra error/latency |
| Canary | 5% | 15–30 phút và đủ mẫu | Kiểm tra business guardrail |
| Mở rộng | 10% | 30 phút hoặc theo tải | Kiểm tra dependency/capacity |
| Mở rộng | 25% | Theo SLO và sample | Promotion gate |
| Mở rộng | 50% | Bao phủ peak window cần thiết | Promotion gate |
| Hoàn tất | 100% | Sau khi đủ bằng chứng | Kết thúc Canary |

Thời gian và tỷ lệ chỉ là ví dụ. Với traffic thấp, cần cửa sổ dài hơn để có đủ mẫu. Với release có rủi ro dữ liệu hoặc thanh toán, cần guardrail và quy trình phê duyệt phù hợp.

### 10.2. Thay đổi weight có kiểm soát

Khi thay weight:

1. Kiểm tra route hiện tại và release ID.
2. Xác minh stable/canary Service có endpoint Ready.
3. Xác minh capacity candidate đủ cho bước mới.
4. Cập nhật weight.
5. Chờ controller/proxy áp dụng cấu hình.
6. Đo actual traffic share theo version.
7. Theo dõi health và business guardrail.
8. Chỉ tăng tiếp khi dữ liệu đủ và điều kiện đạt.

Không gửi nhiều patch liên tiếp mà không chờ route hội tụ. Nếu controller reconcile chậm, lần cập nhật sau có thể ghi đè hoặc tạo khó khăn khi xác định weight đang có hiệu lực.

### 10.3. Pause

Pause có thể là giữ nguyên weight hiện tại, ví dụ 5%, trong khi điều tra. Nếu có hard guardrail vi phạm, cần giảm candidate về 0 hoặc rollback theo runbook.

Pause không tự động có nghĩa là stable khỏe mạnh. Kiểm tra cả stable và shared dependency vì candidate có thể gây spillover.

## 11. Đo lường traffic share thực tế

Không suy ra actual traffic từ số replica hoặc weight cấu hình. Cần đo theo version.

### 11.1. Các số liệu cần thu thập

- Request count theo application version.
- Request count theo route/backend.
- Connection count theo version.
- Active WebSocket/gRPC stream theo version.
- Request rate và error rate.
- Latency histogram p50/p95/p99.
- Retry và timeout.
- Business success/failure.
- CPU, memory và saturation theo backend.
- Dependency latency/load.

### 11.2. Công thức quan sát

\[
\text{Observed candidate request share} =
\frac{\text{Requests served by candidate}}
{\text{Requests served by stable}+\text{Requests served by candidate}}
\]

Tính riêng cho cùng một population, route và time window. Không gộp health check, internal test hoặc synthetic traffic vào denominator nếu chúng không thuộc experiment population.

Nếu một request retry từ canary sang stable, cần ghi nhận logical operation và attempt riêng để tránh hiểu nhầm exposure.

### 11.3. So sánh expected và observed

Ví dụ:

| Chỉ số | Expected | Observed |
|---|---:|---:|
| Candidate routing weight | 10% | 10% |
| Candidate request share | Xấp xỉ 10% | 7,8% |
| Candidate connection share | Xấp xỉ 10% | 12,4% |
| Candidate error rate | Trong guardrail | 0,9% |
| Stable error rate | Baseline | 0,3% |

Các số liệu minh họa. Sự khác nhau giữa request share và connection share có thể xuất hiện do connection reuse, session affinity hoặc tải không đồng đều. Điều tra nguyên nhân trước khi kết luận gateway cấu hình sai.

### 11.4. Gắn nhãn version an toàn

Metric cần có release/version, route/backend, environment và endpoint class. Không dùng raw user ID, token hoặc session secret làm metric label vì cardinality và privacy.

Nếu cần cohort analysis, dùng cohort ID có cardinality giới hạn và quyền truy cập log/trace phù hợp.

## 12. Guardrails và tiêu chí promotion

### 12.1. Guardrail kỹ thuật

- HTTP 5xx và timeout.
- p95/p99 latency.
- CPU throttling và memory pressure.
- Pod restart/OOM.
- Connection saturation.
- Database CPU/connection pool.
- Cache miss/eviction.
- Queue lag.
- Retry rate.
- Dependency error.

### 12.2. Guardrail nghiệp vụ

- Checkout/payment success.
- Tỷ lệ tạo đơn hợp lệ.
- Inventory mismatch.
- Duplicate/lost event.
- Tỷ lệ thao tác thành công.
- Data reconciliation.
- Authorization failure hoặc data isolation violation.

### 12.3. Quyết định

- **Promote:** sample đủ, health và business guardrail đạt, observed traffic hợp lý, capacity còn headroom.
- **Pause:** routing chưa hội tụ, telemetry thiếu, sample chưa đủ hoặc có tín hiệu cần điều tra.
- **Rollback:** hard guardrail vi phạm, lỗi dữ liệu/bảo mật, hoặc candidate gây suy giảm vượt ngưỡng.

Không promote chỉ vì candidate nhận ít traffic hơn dự kiến và do đó có ít lỗi tuyệt đối hơn. So sánh tỷ lệ lỗi trên denominator tương ứng.

## 13. Rollback Canary theo từng phương pháp

### 13.1. Replica-based rollback

Nếu stable và canary cùng nằm trong Service endpoint pool:

1. Dừng tăng candidate replicas.
2. Xác nhận stable đủ capacity để nhận lại traffic.
3. Scale canary về 0 hoặc loại candidate khỏi selector theo quy trình.
4. Chờ EndpointSlice cập nhật và route không còn chọn candidate cho connection mới.
5. Drain connection đang hoạt động.
6. Theo dõi stable health và reconnect/retry.
7. Giữ candidate artifact/log để điều tra nếu cần.

Nếu chỉ scale canary về 0 mà Pod chưa terminate xong, connection hiện tại vẫn có thể còn. Không xóa tài nguyên trước khi xử lý drain.

### 13.2. Weighted-routing rollback

1. Đặt canary weight về 0 hoặc bỏ backend canary khỏi route theo policy.
2. Xác nhận Gateway/controller đã Accepted và Programmed route mới.
3. Đo actual request share candidate về gần 0.
4. Kiểm tra retry, sticky session và connection cũ.
5. Drain candidate connection.
6. Giữ candidate Service/Pod tạm thời nếu cần điều tra.
7. Scale candidate về 0 sau khi an toàn.

Đặt weight về 0 thường ngăn traffic mới tới candidate qua route đó, nhưng không tự di chuyển connection đã thiết lập hoặc đóng stream hiện tại.

### 13.3. Data compatibility

Rollback traffic không đảo ngược dữ liệu candidate đã ghi. Trước khi rollback, xác định:

- Candidate có tạo schema/data mới không?
- Stable có đọc được dữ liệu đó không?
- Event/message đã phát ra có tương thích không?
- Có side effect thanh toán hoặc workflow không thể đảo ngược không?
- Có cần forward fix hoặc compensation không?

## 14. Các sai lầm thường gặp

1. **Coi 1/10 Pod là đúng 10% request.** Đây chỉ là endpoint share lý tưởng; đo request theo version.
2. **Dùng một Service nhưng selector chỉ chọn stable.** Candidate không có endpoint; kiểm tra selector và EndpointSlice.
3. **Dùng cùng Service selector cho weighted routing.** Gateway không thể tách hai backend; tạo stable/canary Service riêng.
4. **Nhầm maxSurge với traffic weight.** maxSurge điều khiển Pod count trong rollout; dùng routing policy nếu cần tỷ lệ request.
5. **Không tính readiness.** Desired replicas không bằng ready endpoints; dùng endpoint count thực tế.
6. **Để HPA thay đổi replica ratio ngoài ý muốn.** Exposure candidate đổi khi autoscaling; tách capacity và routing control hoặc điều phối HPA.
7. **Giả định HTTP/2 chia request đều giữa Pod.** Connection reuse có thể giữ nhiều request trên một backend; đo theo request và connection.
8. **Bỏ qua WebSocket/gRPC stream.** Traffic có thể tiếp tục ở candidate sau khi weight đổi; drain và reconnect có kiểm soát.
9. **Không tính session affinity.** Một nhóm user có thể bị giữ ở cùng version; hiểu TTL và assignment.
10. **Tăng weight khi candidate thiếu capacity.** Backend bị quá tải; kiểm tra RPS, concurrency và dependency headroom.
11. **Đọc weight cấu hình như observed share.** Route có thể chưa hội tụ hoặc traffic mix lệch; kiểm tra metrics/log.
12. **Chỉ nhìn số lỗi tuyệt đối.** Candidate nhận ít traffic nên lỗi ít hơn; so error rate và business outcome.
13. **Không chờ Gateway Programmed.** Traffic có thể vẫn dùng config cũ; kiểm tra status và proxy propagation.
14. **Đặt canary weight về 0 rồi xóa Pod ngay.** Connection cũ có thể còn; thực hiện graceful drain.
15. **Không giữ stable capacity.** Khi rollback, stable không đủ sức nhận toàn bộ traffic; duy trì headroom.
16. **Dùng weight theo request nhưng đánh giá theo user mà không có assignment ổn định.** Một user có thể đi qua cả hai version; chọn unit phân nhóm phù hợp.
17. **Canary và stable dùng schema không tương thích.** Rollback có thể lỗi dù routing đã trở lại; dùng expand-contract và compatibility test.
18. **Chỉ kiểm tra health endpoint.** Pod Ready không chứng minh business behavior đúng; theo dõi guardrail nghiệp vụ.

## 15. Ví dụ thực hành: Canary Catalog API từ v1 sang v2

### 15.1. Bối cảnh

Catalog API chạy trên Kubernetes. Stable v1 có 10 Pod. Candidate v2 thay đổi query tìm kiếm và cách cache kết quả. Mục tiêu là mở candidate cho một phần traffic, quan sát latency và search correctness rồi tăng dần.

### 15.2. Cách A — Theo số replica

- Stable Deployment: 9 Pod.
- Canary Deployment: 1 Pod.
- Một Service chung chọn label app: catalog-api.
- Endpoint share lý thuyết: 10% candidate.

Các bước:

1. Tạo candidate Deployment và chờ readiness.
2. Kiểm tra Service selector chọn cả stable và canary.
3. Đếm EndpointSlice và xác minh version của từng endpoint.
4. Quan sát request share, connection share và RPS theo version.
5. Kiểm tra CPU, memory, latency và cache hit/miss.
6. Nếu đủ điều kiện, scale canary lên 2 Pod và tính lại endpoint share.
7. Điều chỉnh stable replicas có chủ đích để giữ tổng capacity.
8. Khi candidate đạt guardrail, tiếp tục promotion hoặc chuyển sang serving toàn bộ traffic.

Điểm cần lưu ý: 1/10 endpoint không bảo đảm 10% request. Nếu HPA scale stable hoặc canary, tỷ lệ endpoint sẽ thay đổi.

### 15.3. Cách B — Weighted routing

- Stable Deployment có Service catalog-stable.
- Canary Deployment có Service catalog-canary.
- Gateway API HTTPRoute chia 95/5.
- HPA scale mỗi Deployment độc lập theo tải.

Các bước:

1. Tạo hai Deployment và hai Service có selector tách biệt.
2. Chờ stable/canary endpoints Ready.
3. Cấu hình route stable 95, canary 5.
4. Xác nhận Gateway route Accepted/Programmed.
5. Đo observed request share và connection share.
6. Kiểm tra search latency, result correctness, cache behavior và dependency load.
7. Tăng weight theo các bước 10%, 25%, 50% khi guardrail đạt.
8. Đưa candidate lên 100% khi release đủ điều kiện và có quyết định promotion.

Điểm mạnh: HPA không làm thay đổi weight được cấu hình ở gateway. Tuy nhiên, phải bảo đảm candidate có đủ Pod để xử lý lượng request tương ứng.

### 15.4. So sánh kết quả quan sát

| Câu hỏi | Replica-based | Weighted routing |
|---|---|---|
| Candidate nhận bao nhiêu endpoint? | Tính từ Pod Ready | Từ Service candidate |
| Candidate nhận bao nhiêu request? | Phải đo, không suy ra chính xác | Đo để xác nhận weight thực tế |
| HPA thay đổi điều gì? | Có thể đổi endpoint ratio | Thay capacity, không nhất thiết đổi route weight |
| Có thể chọn 5% request? | Khó chính xác khi ít replica | Có thể cấu hình nếu gateway hỗ trợ |
| Có thể target tenant? | Không thuận tiện | Có thể qua policy/hash/identity |
| Rollback | Scale candidate về 0 | Set weight 0/bỏ backend |

### 15.5. Tiêu chí dừng

Pause hoặc rollback nếu:

- Search result correctness giảm.
- p95/p99 vượt SLO.
- Candidate CPU throttling hoặc memory pressure tăng.
- Cache hit rate giảm mạnh và database bị quá tải.
- Observed share không khớp kỳ vọng trong thời gian dài.
- Candidate gây lỗi ở client version cũ.
- Stable không đủ capacity khi nhận lại traffic.

## 16. Checklist trước khi bật Canary

| Hạng mục | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| Canary model | Chọn replica ratio hay weighted route? | Rollout design |
| Scope | Stable/candidate thuộc cùng environment/region? | Deployment manifest |
| Labels | Selector stable/canary có chính xác? | Pod labels |
| Services | Dùng Service chung hay hai Service riêng? | Service manifest |
| Endpoints | EndpointSlice có đúng Pod Ready? | Endpoint inventory |
| Routing | Gateway/controller hỗ trợ weight? | Route status |
| Semantics | Weight áp dụng theo request, connection hay session? | Controller behavior test |
| Capacity | Candidate chịu được traffic dự kiến? | Load test |
| HPA | Autoscaling có làm đổi exposure không? | HPA policy |
| Affinity | Sticky session/hash có ảnh hưởng cohort? | Routing policy |
| Long-lived | WebSocket/gRPC/HTTP2 có drain/reconnect plan? | Integration test |
| Observability | Có request/connection count theo version? | Dashboard |
| Guardrails | Có technical và business threshold? | SLO/experiment plan |
| Promotion | Có bước weight/replica và observation window? | Rollout schedule |
| Rollback | Có thể đưa candidate về 0 an toàn? | Rollback runbook |
| Data compatibility | Stable đọc được dữ liệu candidate tạo? | Compatibility test |

## 17. Câu hỏi tự kiểm tra

**Câu 1.** 9 Pod stable và 1 Pod canary có nghĩa candidate nhận chính xác 10% request không?

*Gợi ý trả lời:* Không. Đó là 10% endpoint share theo số Pod Ready. Phân phối connection, HTTP/2 reuse, session affinity và năng lực Pod có thể làm request share khác.

**Câu 2.** Vì sao weighted routing cần hai Service riêng?

*Gợi ý trả lời:* Gateway cần hai backend độc lập để gán weight. Service stable chọn Pod stable, Service canary chọn Pod candidate.

**Câu 3.** maxSurge có phải traffic percentage không?

*Gợi ý trả lời:* Không. maxSurge điều khiển số Pod bổ sung trong RollingUpdate; traffic distribution vẫn phụ thuộc endpoint và routing layer.

**Câu 4.** HPA scale stable từ 9 lên 18 Pod, canary giữ 1 Pod. Replica-based candidate share thay đổi ra sao?

*Gợi ý trả lời:* Từ 1/10 = 10% xuống 1/19, khoảng 5,26% endpoint share. Request share vẫn cần đo thực tế.

**Câu 5.** Với weighted routing 95/5, HPA scale canary từ 2 lên 4 Pod thì điều gì thay đổi?

*Gợi ý trả lời:* Capacity canary tăng; weight ở gateway vẫn là 5% nếu route không đổi. Cần kiểm tra semantics của gateway và actual share.

**Câu 6.** Vì sao gRPC stream hoặc WebSocket làm tỷ lệ request lệch khỏi tỷ lệ connection?

*Gợi ý trả lời:* Một connection dài có thể mang nhiều message/request. Backend thường được chọn khi connection thiết lập, nên số connection không phản ánh số request hoặc byte.

**Câu 7.** Khi set canary weight về 0, có thể xóa Pod ngay không?

*Gợi ý trả lời:* Không mặc định. Connection hiện tại có thể còn; cần xác nhận route hội tụ, drain stream và kiểm tra client reconnect.

**Câu 8.** Khi nào nên chọn weighted routing thay vì replica-based?

*Gợi ý trả lời:* Khi cần tỷ lệ exposure rõ, bước nhỏ, targeting theo cohort hoặc capacity độc lập với traffic share, và có gateway/service mesh hỗ trợ cùng observability phù hợp.

## Kết luận

Canary theo số replica dùng tỷ lệ Pod Ready trong endpoint pool để tạo exposure gần đúng. Cách này đơn giản nhưng không kiểm soát chính xác request share; HTTP keep-alive, HTTP/2, long-lived connection, session affinity, năng lực Pod và HPA đều có thể làm tỷ lệ thực tế lệch khỏi tỷ lệ replica.

Canary có trọng số định tuyến tách stable và candidate thành hai backend, sau đó dùng Gateway, service mesh hoặc load balancer để điều khiển traffic weight. Cách này phù hợp khi cần promotion theo các bước rõ ràng hoặc targeting theo cohort, nhưng phải xác minh controller hỗ trợ weight và đo actual traffic sau khi route hội tụ.

Hãy chọn cách dựa trên độ chính xác cần thiết, topology và năng lực vận hành. Dùng replica count để quản lý capacity; dùng routing weight để quản lý exposure khi nền tảng hỗ trợ. Trong cả hai trường hợp, theo dõi traffic theo version, readiness, SLO, business correctness và compatibility. Khi rollback, đưa traffic mới về stable, drain connection hiện tại và kiểm tra side effect dữ liệu trước khi kết thúc Canary.

