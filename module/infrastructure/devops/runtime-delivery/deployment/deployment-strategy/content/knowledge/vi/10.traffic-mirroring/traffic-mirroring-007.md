# Cô lập tài nguyên để thử nghiệm không làm quá tải hệ thống đang phục vụ

Traffic mirroring (sao chép lưu lượng, còn gọi là shadow traffic) gửi một bản sao của request production tới một môi trường thử nghiệm để đánh giá phiên bản mới. Request gốc vẫn đi tới hệ thống đang phục vụ; response từ môi trường shadow không được trả về cho người dùng. Nhờ vậy, nhóm phát triển có thể quan sát cách phiên bản mới xử lý request thật mà không thay đổi trực tiếp kết quả người dùng nhận được.

Tuy nhiên, sao chép request cũng đồng nghĩa tạo thêm công việc. Nếu shadow dùng chung CPU, network, database, queue hoặc API bên ngoài với production, hoạt động thử nghiệm có thể làm hệ thống đang phục vụ chậm đi hoặc phát sinh side effect trùng lặp. Vì vậy, mục tiêu của bài này là thiết kế **ranh giới tài nguyên và dữ liệu cho môi trường shadow**, giới hạn lượng traffic được sao chép và bảo đảm request thử nghiệm không gây tác động ngoài ý muốn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt traffic mirroring với Canary và Blue-Green.
2. Ước lượng mức tải bổ sung do sao chép request và chọn tỷ lệ mirror an toàn.
3. Cô lập compute, network, database, queue và external side effect cho shadow workload.
4. Dùng namespace, ResourceQuota, LimitRange, NetworkPolicy và node pool riêng trên Kubernetes.
5. Cấu hình ví dụ Istio để mirror một phần traffic tới shadow service.
6. Bảo vệ dữ liệu nhạy cảm, theo dõi kết quả và dừng mirror khi hệ thống vượt ngưỡng.

## 1. Traffic mirroring hoạt động như thế nào?

### 1.1. Request gốc và request được sao chép

Router hoặc proxy nhận request, gửi request chính tới backend Stable và đồng thời tạo một bản sao gửi tới backend Shadow:

```mermaid
flowchart TD
    U[Client] --> R[Gateway / Proxy]
    R -->|Request gốc| S[Stable production]
    R -. Bản sao 5% .-> H[Shadow workload]
    S -->|Response chính| R
    R --> U
    H -. Response shadow không trả client .-> O[Metrics / Logs / Diff]
```

Response từ Stable tiếp tục quyết định nội dung người dùng nhận. Response của Shadow được bỏ qua ở tầng routing; nó chỉ phục vụ quan sát, so sánh hoặc kiểm thử. Việc gửi request shadow thường diễn ra bất đồng bộ, nhưng vẫn tiêu thụ tài nguyên ở proxy, network và backend shadow.

### 1.2. Mirroring khác Canary như thế nào?

| Tiêu chí | Traffic mirroring | Canary |
| --- | --- | --- |
| Request gốc | Vẫn đi tới Stable | Một phần request được route tới phiên bản mới |
| Response người dùng | Lấy từ Stable | Lấy từ phiên bản được chọn, có thể là Canary |
| Mục tiêu | Quan sát cách phiên bản mới xử lý bản sao request thật | Đánh giá phiên bản mới với người dùng/traffic thực |
| Side effect | Có nguy cơ thực hiện trùng nếu shadow ghi dữ liệu hoặc gọi hệ thống ngoài | Phiên bản mới thực hiện thao tác thật cho request được chọn |
| Đánh giá UX | Không chứng minh trực tiếp response shadow tốt với người dùng | Có thể đánh giá hành vi người dùng nhận được |
| Rủi ro chính | Tải bổ sung và side effect trùng | Lỗi trực tiếp ảnh hưởng nhóm người dùng Canary |

Mirroring hữu ích để phát hiện lỗi tương thích, crash, hiệu năng hoặc khác biệt xử lý trước khi promote. Nó không thay thế Canary khi cần kiểm tra response thực tế, trải nghiệm người dùng hoặc chuyển quyền xử lý giao dịch sang phiên bản mới.

### 1.3. Những gì được sao chép?

Tùy proxy và giao thức, bản sao có thể chứa method, path, header, body và một phần context của request. Cần xác định:

- Có sao chép toàn bộ body hay chỉ một số loại request?
- Header nào được giữ, loại bỏ hoặc biến đổi?
- Có sao chép authorization token, cookie, thông tin cá nhân hoặc dữ liệu thanh toán không?
- Request streaming, WebSocket, gRPC stream hoặc upload lớn có được mirror không?
- Request retry ở proxy có tạo thêm bản sao không?
- Shadow nhận cùng correlation ID hay một ID riêng có liên kết với request gốc?

Không giả định mirror chỉ sao chép một phần dữ liệu vô hại. Hãy kiểm tra hành vi thực tế của proxy và chính sách dữ liệu trước khi bật trên production.

## 2. Tính tải bổ sung trước khi bật mirror

### 2.1. Ước lượng request rate

Gọi:

- (R): số request production mỗi giây.
- (p): tỷ lệ mirror, từ 0 đến 1.
- (R_s): số request shadow trung bình mỗi giây.

Khi router mirror theo tỷ lệ request:

\[
R_s \approx R \times p
\]

Ví dụ production nhận 2.000 request/giây và mirror 5%:

\[
R_s \approx 2.000 \times 0,05 = 100\ request/giây
\]

Shadow cần xử lý khoảng 100 request/giây ngoài workload production chính. Đây là mức trung bình ước lượng; burst, retry, request dài và cách proxy chọn request có thể làm tải thực tế khác đi.

### 2.2. Ước lượng CPU và memory

Nếu một request shadow tiêu thụ trung bình (c) CPU-millisecond, tải CPU bổ sung gần đúng là:

\[
CPU_{cores} \approx \frac{R_s \times c}{1000}
\]

Ví dụ 100 request/giây, mỗi request dùng 20 ms CPU:

\[
CPU_{cores} \approx \frac{100 \times 20}{1000} = 2\ cores
\]

Con số này chưa tính sidecar, garbage collection, background task, cache warm-up và các request có chi phí khác nhau. Cần benchmark bằng workload đại diện và cấp headroom cho peak.

Memory thường phụ thuộc concurrency, kích thước payload, cache và connection pool. Nếu shadow giữ request body lớn hoặc queue xử lý chậm, số request đang chờ có thể làm memory tăng dù RPS trung bình thấp.

### 2.3. Ước lượng network

Nếu request trung bình có kích thước (b) byte, băng thông payload bổ sung theo chiều proxy tới shadow gần đúng:

\[
Bandwidth \approx R_s \times b
\]

Ví dụ 100 request/giây, payload trung bình 20 KB tạo khoảng 2 MB/s traffic shadow, chưa tính header, TLS, protocol overhead và response. Response shadow có thể bị bỏ qua ở tầng ứng dụng nhưng vẫn tiêu thụ network chiều về giữa shadow và proxy.

### 2.4. Không chỉ xét RPS

Hai luồng có cùng RPS có thể có chi phí rất khác nhau. Một request đọc cache nhẹ khác với request tạo báo cáo, truy vấn nhiều bảng hoặc xử lý file lớn. Khi chọn tỷ lệ mirror, hãy phân loại theo:

- Route và method.
- Kích thước body/response.
- Loại tenant hoặc workload.
- Mức độ truy cập database, queue và dịch vụ ngoài.
- Thời gian xử lý và số connection được tạo.
- Peak traffic, burst và tỷ lệ retry.

Nên bắt đầu với tỷ lệ nhỏ, route ít rủi ro và có giới hạn đồng thời. Chỉ tăng sau khi đo CPU, memory, network, downstream và độ trễ của production.

## 3. Cô lập tài nguyên shadow

### 3.1. Cô lập compute

Shadow workload nên có resource request/limit riêng để tránh chiếm hết node khi tải thử nghiệm tăng. Có thể dùng:

- Namespace riêng cho shadow workload.
- ResourceQuota giới hạn tổng CPU, memory, số Pod và storage request.
- LimitRange đặt mặc định và giới hạn request/limit cho container.
- Node pool riêng hoặc node có taint để shadow không chạy chung với workload production quan trọng.
- PriorityClass thấp hơn production để Pod shadow bị ưu tiên evict khi node thiếu tài nguyên, theo chính sách cluster.
- HPA riêng với min/max replica được kiểm soát; không cho autoscaler shadow scale vô hạn.

Resource requests giúp scheduler lập lịch và phản ánh mức tài nguyên cần thiết; limits đặt giới hạn runtime. CPU limit có thể gây throttling, memory limit có thể gây OOMKill. Hãy chọn từ benchmark, không đặt quá thấp chỉ để làm đẹp mức sử dụng.

### 3.2. Namespace, ResourceQuota và LimitRange

Ví dụ giới hạn tổng tài nguyên trong namespace `shadow`:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: shadow-budget
  namespace: shadow
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "12"
    limits.memory: 24Gi
    pods: "20"
```

Ví dụ đặt mặc định và giới hạn cho container:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: shadow-container-limits
  namespace: shadow
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 1
        memory: 1Gi
      max:
        cpu: "4"
        memory: 4Gi
```

Các giá trị trên chỉ là ví dụ. Quota áp dụng cho tổng request/limit của namespace; nếu quota không đủ, Pod có thể không tạo được hoặc không được admission. LimitRange áp dụng mặc định/giới hạn cho container mới, không thay thế việc thiết kế resource profile cho từng ứng dụng.

### 3.3. Node pool riêng cho shadow

Với hệ thống cần cách ly mạnh hơn, tạo node pool dành cho workload shadow và gắn taint, ví dụ `dedicated=shadow:NoSchedule`. Pod shadow có toleration và nodeSelector tương ứng:

```yaml
spec:
  nodeSelector:
    workload-tier: shadow
  tolerations:
    - key: dedicated
      operator: Equal
      value: shadow
      effect: NoSchedule
```

Node pool riêng giúp tách CPU/memory contention và có thể áp dụng autoscaling/quota riêng. Cần cấu hình taint trên node shadow và bảo đảm production Pod không có toleration vô tình cho phép chạy vào pool này. Node pool riêng không tự cách ly database, network, storage hay cloud account; các dependency dùng chung vẫn phải có budget.

### 3.4. Giới hạn network và egress

NetworkPolicy có thể giới hạn Pod shadow chỉ nhận traffic từ proxy/gateway được phép và chỉ kết nối tới dependency cần thiết. Tuy nhiên, NetworkPolicy tiêu chuẩn chủ yếu kiểm soát kết nối L3/L4; nó không đặt giới hạn băng thông chính xác hoặc kiểm soát tỷ lệ request HTTP. Nếu cần bandwidth cap, dùng khả năng QoS của CNI, service mesh, node/network policy hoặc cloud network phù hợp.

Không cho shadow mở egress tùy ý ra Internet hoặc các API production có side effect. Chỉ allowlist database/queue/cache sandbox và mock service cần thiết. Nếu dùng external API thật, phải có giới hạn rate, credential riêng và xác nhận không phát sinh giao dịch thực.

## 4. Cô lập database, queue và side effect

### 4.1. Tránh ghi trùng dữ liệu production

Đây là rủi ro lớn nhất của traffic mirroring. Request gốc có thể là `POST /orders`, `POST /payments`, gửi email hoặc tạo message. Nếu bản sao chạy cùng logic ghi dữ liệu, một thao tác của người dùng có thể được thực hiện hai lần.

Các cách bảo vệ:

- **Read-only mode:** shadow chỉ đọc dữ liệu; mọi lệnh ghi bị chặn ở tầng ứng dụng hoặc database role.
- **Database sandbox:** dùng database/schema riêng với dữ liệu giả lập hoặc snapshot đã ẩn danh.
- **Transaction rollback:** có thể dùng cho một số kiểm thử nội bộ, nhưng không đủ nếu ứng dụng gọi hệ thống ngoài hoặc phát message trước rollback.
- **Side-effect adapter:** thay email, payment, webhook, SMS và object storage bằng mock/sink không gửi ra ngoài.
- **Idempotency và deduplication:** bổ sung bảo vệ khi xử lý trùng là không tránh khỏi, nhưng không thay thế cô lập side effect.
- **Request filtering:** chỉ mirror route/method an toàn; loại bỏ request ghi hoặc request có tác động không thể đảo ngược.

Không chỉ dựa vào một biến môi trường như `SHADOW_MODE=true` nếu code không kiểm soát mọi đường ghi. Cần xác minh ở tầng database permission, queue credential và external service adapter.

### 4.2. Database riêng hoặc read replica

Các lựa chọn phổ biến:

| Cách dùng | Ưu điểm | Rủi ro/cần kiểm soát |
| --- | --- | --- |
| Database sandbox riêng | Cô lập ghi và tải truy vấn khỏi production | Dữ liệu có thể cũ; cần snapshot/seed và ẩn danh |
| Read replica riêng | Dữ liệu gần production hơn và có thể chỉ đọc | Shadow vẫn tiêu thụ CPU, I/O và network của replica; replication lag ảnh hưởng kết quả |
| Schema riêng trên cùng database | Dễ tạo môi trường logic tách biệt | Tài nguyên database vẫn dùng chung; quyền/schema phải cấu hình chặt |
| Database production với role read-only | Dữ liệu mới nhất, không cho ghi qua role | Query nặng vẫn làm tăng tải production; cần query budget và timeout |

Nếu mục tiêu là không làm quá tải hệ thống đang phục vụ, read replica riêng có thể giảm tải truy vấn khỏi primary nhưng vẫn cần capacity và monitoring. Dùng sandbox độc lập giúp cô lập mạnh hơn, đổi lại dữ liệu có thể không phản ánh đầy đủ trạng thái production.

### 4.3. Queue và background worker

Nếu shadow consumer dùng cùng queue production, nó có thể cạnh tranh message với consumer thật hoặc ack message trước worker chính. Cách làm an toàn là:

- Dùng queue/topic riêng nhận bản sao message hoặc không bật consumer trong shadow.
- Dùng credential chỉ đọc/không ack nếu broker hỗ trợ mô hình phù hợp.
- Không gửi message shadow tới topic production downstream.
- Chặn scheduler/CronJob phát sinh công việc thật.
- Gắn correlation ID và đánh dấu shadow để phân biệt log/trace.

Không để shadow worker vô tình trở thành consumer cạnh tranh của hệ thống đang phục vụ. Mục tiêu là xử lý bản sao, không giành quyền xử lý message gốc.

### 4.4. External API và các tác động không thể hoàn tác

Các dịch vụ như payment gateway, email/SMS provider, webhook khách hàng và dịch vụ đặt hàng bên thứ ba cần được mock hoặc dùng sandbox credential. Một request shadow không được tạo thanh toán, gửi email thật hoặc gọi webhook production chỉ để so sánh response.

Nếu phải kiểm tra tích hợp thật, dùng tài khoản test, giới hạn rate và dữ liệu thử nghiệm được kiểm soát. Xác định trước cách dọn dữ liệu và người chịu trách nhiệm. Không dùng credential production trong shadow nếu không có lý do và kiểm soát được phê duyệt.

## 5. Bảo vệ dữ liệu khi sao chép request

### 5.1. Giảm thiểu dữ liệu

Request production có thể chứa thông tin cá nhân, token, cookie, địa chỉ, dữ liệu thanh toán hoặc dữ liệu bí mật. Trước khi mirror:

- Loại bỏ `Authorization`, cookie session và header nhạy cảm nếu shadow không cần.
- Mask hoặc tokenize trường dữ liệu nhạy cảm trong body.
- Không mirror route chứa thông tin đặc biệt nếu không có cơ sở và kiểm soát phù hợp.
- Giới hạn quyền truy cập namespace, logs, traces và snapshot shadow.
- Mã hóa dữ liệu khi truyền và lưu; áp dụng retention ngắn theo mục đích.
- Không ghi toàn bộ request body vào log chỉ để so sánh.

Nếu phiên bản mới cần dữ liệu thật để tái hiện lỗi, hãy đánh giá quyền truy cập, mục đích sử dụng và biện pháp bảo vệ dữ liệu trước. Không mặc định việc chỉ gửi bản sao sang một namespace khác là đã ẩn danh.

### 5.2. Token và identity

Token của request gốc có thể hết hạn hoặc mang quyền production. Shadow không nên dùng token đó để gọi dịch vụ ngoài hoặc truy cập tài nguyên vượt phạm vi cần thiết. Có thể thay token bằng identity shadow riêng, dùng service account có quyền tối thiểu và dữ liệu test. Nếu cần giữ context user để kiểm thử logic, truyền một identity giả lập hoặc pseudonymous đã được kiểm soát.

### 5.3. Correlation ID và đánh dấu shadow

Nên gắn một thuộc tính nhận diện shadow như `x-traffic-mode: shadow` ở proxy tin cậy hoặc context nội bộ. Không tin header này từ client; proxy tự thêm và backend xác minh nguồn gọi. Gắn correlation ID liên kết request gốc và bản sao để so sánh log/trace, nhưng không dùng dữ liệu định danh cá nhân thô làm metric label.

## 6. Cấu hình traffic mirroring bằng Istio

### 6.1. Chuẩn bị shadow workload

Ví dụ triển khai shadow trong namespace riêng:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-shadow
  namespace: shadow
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-shadow
  template:
    metadata:
      labels:
        app: catalog-shadow
        traffic-mode: shadow
    spec:
      containers:
        - name: app
          image: registry.example.com/catalog-api:next
          env:
            - name: SHADOW_MODE
              value: "true"
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-shadow
  namespace: shadow
spec:
  selector:
    app: catalog-shadow
  ports:
    - name: http
      port: 8080
      targetPort: http
```

`SHADOW_MODE` chỉ là cờ cấu hình ví dụ. Ứng dụng phải thực sự vô hiệu hóa ghi production, external side effect và consumer nền khi cờ này bật; kiểm tra bằng test và quyền hệ thống. Shadow workload nên dùng service account, secret, database và queue riêng.

### 6.2. Mirror một phần request bằng Istio VirtualService

Istio VirtualService hỗ trợ mirror request tới một destination bổ sung. Ví dụ gửi request chính tới Stable và mirror 5% sang shadow:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: catalog-api
  namespace: production
spec:
  hosts:
    - catalog-api.production.svc.cluster.local
  http:
    - route:
        - destination:
            host: catalog-api.production.svc.cluster.local
            subset: stable
          weight: 100
      mirror:
        host: catalog-shadow.shadow.svc.cluster.local
        port:
          number: 8080
      mirrorPercentage:
        value: 5.0
```

Ví dụ cần có `DestinationRule` khai báo subset Stable cho host chính. Các Pod production cần mang label `app: catalog-api, version: stable`:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: catalog-api
  namespace: production
spec:
  host: catalog-api.production.svc.cluster.local
  subsets:
    - name: stable
      labels:
        version: stable
```

Service `catalog-api` phải chọn các Pod production phù hợp; Service `catalog-shadow` ở namespace `shadow` phải tồn tại, DNS nội bộ hoạt động và mesh cho phép traffic giữa hai namespace. Cần kiểm tra phiên bản Istio, API schema, Gateway/sidecar configuration, mTLS và AuthorizationPolicy trong cluster. Trường `mirrorPercentage` giới hạn tỷ lệ request được mirror; nó không giới hạn CPU hoặc băng thông của shadow một cách trực tiếp.

### 6.3. Giới hạn tỷ lệ ở nhiều lớp

Nếu Gateway đã gửi 10% traffic tới một route rồi VirtualService mirror 5% của route đó, shadow có thể chỉ nhận xấp xỉ 0,5% traffic tổng thể. Hãy tính tỷ lệ hợp thành và đo request thực tế. Tránh cấu hình mirror ở cả edge gateway và service mesh mà không có sơ đồ đường đi rõ ràng, vì có thể sao chép cùng request nhiều lần.

### 6.4. Kiểm tra trạng thái và traffic

Lệnh tham khảo:

```bash
kubectl -n production get virtualservice catalog-api -o yaml
kubectl -n shadow get deployment,service,pods
kubectl -n shadow describe resourcequota shadow-budget
kubectl -n shadow get pods -o wide
```

Theo dõi logs/metrics của shadow để xác nhận request đến đúng phiên bản, đúng tỷ lệ và không có write hoặc external call ngoài dự kiến. Không chỉ dựa vào việc manifest apply thành công.

## 7. Cô lập network và dependency trên Kubernetes

### 7.1. NetworkPolicy giới hạn nguồn và đích

Ví dụ chỉ cho phép shadow Pod nhận request từ workload proxy được chọn trong namespace `production`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: shadow-ingress-from-production-proxy
  namespace: shadow
spec:
  podSelector:
    matchLabels:
      app: catalog-shadow
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: production
          podSelector:
            matchLabels:
              app: catalog-api
      ports:
        - protocol: TCP
          port: 8080
```

Đây là ví dụ theo label; nếu traffic mirroring được thực hiện bởi gateway/sidecar có label khác, phải thay selector cho đúng nguồn thực tế. NetworkPolicy chỉ có hiệu lực nếu CNI hỗ trợ; cần kiểm tra policy ingress/egress khác, DNS và kết nối tới database/queue shadow. Không mở ingress toàn cluster chỉ để tiện thử nghiệm.

### 7.2. Egress allowlist

Shadow chỉ nên gọi những dependency cần thiết. Tạo egress policy cho DNS, database sandbox, queue sandbox và mock service; chặn payment/email/webhook production. Nếu CNI không hỗ trợ FQDN policy, dùng IP/namespace selector, egress gateway hoặc firewall phù hợp. DNS thay đổi IP và cloud endpoint có thể khiến allowlist IP tĩnh cần được quản lý cẩn thận.

### 7.3. Namespace riêng chưa đủ

Namespace tạo ranh giới quản trị và là phạm vi áp dụng nhiều policy, nhưng không tự tách CPU, node, database hay network. Cần kết hợp ResourceQuota, LimitRange, NetworkPolicy, RBAC, service account, node pool và quota ở tầng cloud. Nếu shadow và production cùng dùng một database primary, query shadow vẫn có thể làm tăng tải trên database đó.

## 8. Chọn tỷ lệ mirror và giới hạn áp lực

### 8.1. Bắt đầu nhỏ và tăng có kiểm soát

Một kế hoạch minh họa:

| Giai đoạn | Tỷ lệ mirror | Mục tiêu |
| --- | ---: | --- |
| Baseline | 0% | Đo tải production và xác minh dashboard |
| Thử ban đầu | 1% | Kiểm tra đường mirror, side effect và capacity |
| Mở rộng thấp | 5% | Quan sát lỗi với lượng request thực tế lớn hơn |
| Mở rộng vừa | 10–20% | Đánh giá tài nguyên và downstream dưới tải cao hơn |
| Giới hạn cao | Theo budget đã duyệt | Chỉ dùng khi đã chứng minh shadow không ảnh hưởng production |

Không nhất thiết phải đạt 100%. Nếu mục tiêu là kiểm tra compatibility hoặc response diff, tỷ lệ nhỏ với mẫu đại diện có thể đủ. Nếu cần kiểm thử tải, hãy dùng môi trường load test chuyên biệt thay vì tăng mirror vô hạn trên production.

### 8.2. Rate limit và concurrency limit

Ngoài tỷ lệ, có thể đặt:

- Giới hạn RPS tối đa tới shadow.
- Giới hạn số request đồng thời.
- Timeout ngắn cho shadow request.
- Giới hạn body size hoặc loại trừ upload lớn.
- Sampling theo route hoặc cohort.
- Circuit breaker tự ngừng mirror khi shadow hoặc dependency vượt ngưỡng.
- Queue bounded nếu proxy/app xử lý shadow bất đồng bộ.

Tỷ lệ phần trăm không phải rate limit tuyệt đối. Khi production traffic tăng đột biến, 5% của một lượng request rất lớn vẫn có thể vượt budget. Nên kết hợp tỷ lệ với giới hạn tuyệt đối và tự động tắt mirror khi budget bị vượt.

### 8.3. Bảo vệ production khi shadow quá tải

Theo dõi tác động lên production proxy, node, network, database và downstream. Nếu latency production tăng, CPU proxy cao, packet drop hoặc dependency vượt ngưỡng, giảm tỷ lệ hoặc tắt mirror trước khi điều tra. Không để shadow cạnh tranh tài nguyên quan trọng hoặc tạo retry storm.

Đặt ưu tiên workload shadow thấp hơn production khi cluster hỗ trợ. Tuy nhiên, eviction shadow không tự giải phóng tải ở database/network nếu các request đã được gửi; cần dừng nguồn mirror tại proxy/gateway.

## 9. So sánh kết quả và quan sát

### 9.1. Những gì có thể so sánh?

- Response status code và loại lỗi.
- Latency xử lý của shadow (không cộng vào latency người dùng).
- Kết quả tính toán hoặc response body sau khi chuẩn hóa trường động.
- Log, trace, exception và dependency call.
- Mức sử dụng CPU/memory, connection và queue.
- Khác biệt schema/serialization hoặc hành vi API.

Response shadow không trả về client nhưng vẫn cần ghi nhận thời gian xử lý và kết quả. Nếu proxy không cung cấp response mirror cho ứng dụng so sánh, cần instrument ở tầng gateway hoặc backend để thu thập kết quả.

### 9.2. Chuẩn hóa response trước khi diff

Response có thể khác nhau hợp lệ do timestamp, ID ngẫu nhiên, thứ tự danh sách, cache state hoặc dữ liệu thay đổi giữa hai lần đọc. Trước khi diff, xác định trường nào có ý nghĩa nghiệp vụ và trường nào cần bỏ qua/chuẩn hóa. Không bỏ qua các khác biệt quan trọng như amount, authorization decision hoặc trạng thái giao dịch.

### 9.3. Metrics và correlation

Gắn nhãn `traffic_mode=shadow`, version và route vào logs/traces. Theo dõi:

| Nhóm | Chỉ số |
| --- | --- |
| Volume | Request mirrored, tỷ lệ mirror thực tế, request bị drop |
| Latency | p50/p95/p99 của shadow, timeout |
| Errors | Exception, 4xx/5xx, crash, retry |
| Resources | CPU, memory, throttling, OOM, network bytes |
| Dependencies | DB query/connection, queue lag, cache, external call |
| Production impact | Latency/error của Stable và proxy trước/sau khi bật mirror |
| Data safety | Số write bị chặn, external call bị mock, số side effect phát hiện |

Không đưa user ID, token hoặc dữ liệu nhạy cảm vào metric label. Dùng request ID/trace ID có kiểm soát để điều tra một trường hợp cụ thể.

## 10. Tình huống vận hành

### Tình huống A — Shadow làm database primary tăng CPU

Nhóm bật mirror 20% cho một API đọc báo cáo. Shadow dùng chung database primary và chạy truy vấn nặng. CPU database tăng, latency production tăng theo.

**Cách xử lý:** giảm hoặc tắt mirror tại proxy, chuyển shadow sang read replica hoặc database sandbox, giới hạn query concurrency và timeout. Đo lại tải trước khi tăng tỷ lệ.

### Tình huống B — Request thanh toán bị thực hiện hai lần

Một request `POST /payments` được gửi tới Stable và Shadow. Cả hai backend đều gọi payment provider thật.

**Cách xử lý:** dừng mirror route ghi, kiểm tra giao dịch trùng và đối soát. Shadow phải dùng payment sandbox/mock hoặc chế độ không phát side effect; loại request thanh toán khỏi mirror nếu chưa thể bảo đảm an toàn.

### Tình huống C — Shadow chiếm hết node production

Shadow autoscaler tăng Pod nhanh, scheduler đặt chúng trên node đang chạy production. CPU contention làm Stable chậm.

**Cách xử lý:** đặt quota, giới hạn max replica, resource requests/limits, priority thấp và node pool riêng. Dừng mirror nguồn khi cần; chỉ thêm quota không giải quyết được contention nếu workload vẫn dùng chung node.

### Tình huống D — NetworkPolicy chặn mirror

Proxy production gửi bản sao nhưng shadow không nhận được request do ingress policy chỉ cho phép nhãn Pod khác.

**Cách xử lý:** kiểm tra nguồn kết nối thực tế là sidecar, gateway hay node proxy; cập nhật selector đúng và giới hạn port/namespace. Không mở ingress toàn cluster để khắc phục nhanh.

### Tình huống E — Response diff có nhiều khác biệt giả

Stable và Shadow trả dữ liệu giống nhau về nghiệp vụ nhưng khác timestamp, generated ID và thứ tự trường.

**Cách xử lý:** chuẩn hóa các trường không mang ý nghĩa, giữ lại các field cần so sánh và định nghĩa rule diff theo schema. Đảm bảo không bỏ qua khác biệt giá trị, quyền truy cập hoặc trạng thái nghiệp vụ.

## 11. Runbook bật và tắt traffic mirroring

| Bước | Thao tác | Điều kiện tiếp tục |
| --- | --- | --- |
| 1. Baseline | Đo RPS, latency, error, CPU, network và dependency của production | Dashboard và alert hoạt động |
| 2. Cô lập | Tạo namespace/node pool/quota, database và queue sandbox | Shadow không có đường ghi production |
| 3. Bảo vệ dữ liệu | Mask/redact request, bỏ token/cookie, kiểm soát quyền và retention | Payload mirror phù hợp chính sách dữ liệu |
| 4. Thử nhỏ | Bật mirror 1% cho route an toàn | Shadow nhận request đúng, side effect được chặn |
| 5. Đánh giá | So sánh kết quả và đo tài nguyên | Production không bị tác động ngoài ngưỡng |
| 6. Mở rộng | Tăng tỷ lệ hoặc route theo kế hoạch | Capacity và dependency còn headroom |
| 7. Dừng khi cần | Đưa mirror về 0% tại gateway/mesh | Request mới không còn được sao chép |
| 8. Kết thúc | Đối soát log/dữ liệu, thu hồi shadow resource | Không còn side effect hoặc workload ngoài dự kiến |

Khi cần dừng khẩn cấp, ưu tiên tắt rule mirror tại proxy/gateway. Scale shadow về 0 replica có thể ngăn xử lý tiếp nhưng vẫn để proxy tạo request và có thể gây lỗi/queue; dừng nguồn sao chép là bước kiểm soát chính.

## 12. Checklist trước, trong và sau mirror

### Trước khi bật

- [ ] Xác định mục tiêu kiểm chứng và route/method được phép mirror.
- [ ] Ước lượng RPS, CPU, memory, network và tải dependency bổ sung.
- [ ] Chọn tỷ lệ nhỏ, có rate/concurrency cap và circuit breaker.
- [ ] Shadow dùng namespace/quota/limit và node pool phù hợp.
- [ ] Database/queue/storage/external API được tách hoặc giới hạn an toàn.
- [ ] Mọi write và side effect được chặn, mock hoặc chuyển sang sandbox.
- [ ] Payload được giảm thiểu, redaction và kiểm soát quyền truy cập.
- [ ] Có dashboard, alert, correlation ID và thao tác tắt mirror.

### Trong khi mirror

- [ ] Xác minh request shadow đến đúng version và tỷ lệ thực tế.
- [ ] Theo dõi tài nguyên shadow, proxy, network và dependency dùng chung.
- [ ] Theo dõi latency/error của production để phát hiện ảnh hưởng gián tiếp.
- [ ] Kiểm tra không có write, payment, email, webhook hoặc queue message thật.
- [ ] Giảm/tắt mirror khi budget hoặc ngưỡng an toàn bị vượt.

### Sau khi dừng

- [ ] Xác nhận tỷ lệ mirror về 0 và không còn request mới được sao chép.
- [ ] Đối soát database, queue, external sandbox và side effect.
- [ ] Thu hồi credential, allowlist và quyền truy cập tạm thời.
- [ ] Lưu kết quả diff, metrics, version/digest và quyết định phát hành.
- [ ] Xóa hoặc giữ shadow environment theo chính sách retention.

## 13. Bài tập thực hành

### Bài tập 1 — Ước lượng tải shadow

Production nhận 1.500 request/giây. Nhóm đặt mirror 4%. Trung bình một request shadow tiêu thụ 15 ms CPU. Ước lượng RPS và CPU core bổ sung theo mô hình đơn giản.

**Gợi ý:** (R_s = 1.500 \times 0,04 = 60) request/giây. CPU xấp xỉ (60 \times 15 / 1000 = 0,9) core, chưa tính overhead và peak.

### Bài tập 2 — Chọn database cho shadow

Phiên bản mới thay đổi truy vấn báo cáo. Có ba lựa chọn: dùng primary với role read-only, read replica riêng hoặc database sandbox từ snapshot. Hãy so sánh mức cô lập, độ mới dữ liệu và chi phí.

**Gợi ý:** role read-only ngăn ghi nhưng vẫn tiêu thụ tài nguyên primary; replica giảm tải primary nhưng vẫn có chi phí và replication lag; sandbox cô lập mạnh nhưng dữ liệu có thể cũ và cần ẩn danh/seed.

### Bài tập 3 — Xử lý side effect

Request `POST /orders` vừa ghi database vừa phát message sang queue và gửi email. Hãy thiết kế shadow mode để kiểm tra logic mới mà không tạo đơn hàng/email thật.

**Gợi ý:** dùng database sandbox, queue riêng hoặc sink, email mock, service account riêng; hoặc loại route ghi khỏi mirror. Kiểm tra tất cả nhánh side effect, không chỉ chặn câu lệnh ghi database.

### Bài tập 4 — Dừng mirror khi production bị ảnh hưởng

Sau khi tăng mirror từ 1% lên 10%, latency p95 Stable tăng 25%, database connection gần giới hạn và shadow chưa có lỗi ứng dụng. Hãy xác định hành động ưu tiên.

**Gợi ý:** giảm/tắt mirror tại nguồn proxy/gateway, xác minh production trở về baseline, điều tra dependency và connection. Không chờ shadow crash mới dừng vì mục tiêu là bảo vệ hệ thống đang phục vụ.

### Bài tập 5 — Phân biệt lỗi routing và lỗi quota

VirtualService đã cấu hình mirror 5%, nhưng shadow không nhận request. Pod shadow ở trạng thái Pending và namespace báo vượt ResourceQuota. Hãy nêu thứ tự điều tra.

**Gợi ý:** xác minh rule mirror và route destination; kiểm tra quota, Pod events, resource request và node capacity; điều chỉnh budget hoặc replica theo kế hoạch rồi kiểm tra lại. Không mở rộng quota tùy tiện nếu chưa đánh giá tác động lên cluster.

## Ghi nhớ

- Traffic mirroring gửi bản sao request tới shadow; response shadow không quyết định response người dùng nhận.
- Mirror tạo tải bổ sung ở proxy, network, compute và dependency; tỷ lệ phần trăm không thay thế rate/concurrency cap.
- Cô lập namespace, quota, node pool, database, queue và external API để shadow không cạnh tranh hoặc gây side effect với production.
- Request ghi cần read-only mode, sandbox, mock hoặc bị loại khỏi mirror; không để payment/email/webhook/queue production chạy hai lần.
- Giảm thiểu dữ liệu nhạy cảm, loại token/cookie không cần thiết và kiểm soát quyền/retention.
- NetworkPolicy giới hạn đường kết nối nhưng không đặt bandwidth cap chính xác; cần cơ chế QoS/CNI/cloud khi cần.
- Theo dõi cả shadow lẫn tác động lên Stable; tắt mirror tại nguồn khi production vượt ngưỡng.
- Mirroring hỗ trợ kiểm chứng trước promote nhưng không thay thế Canary khi cần đánh giá response và trải nghiệm người dùng thật.
