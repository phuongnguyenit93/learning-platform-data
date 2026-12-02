# Định tuyến theo trọng số, người dùng, tenant hoặc thuộc tính yêu cầu

Canary đưa phiên bản mới tới một phần lưu lượng trước khi mở rộng ra toàn bộ người dùng. Muốn giới hạn đúng phạm vi ảnh hưởng, hệ thống phải quyết định **request nào đi tới phiên bản Stable và request nào đi tới phiên bản Canary**. Quyết định đó có thể dựa trên trọng số traffic, nhóm người dùng, tenant hoặc thuộc tính của request như header, cookie, path và thông tin định danh đã xác thực.

Các cách định tuyến này giải quyết những nhu cầu khác nhau. Định tuyến theo trọng số phù hợp để thử nghiệm một tỷ lệ request tổng thể; định tuyến theo user hoặc tenant giữ một nhóm người dùng nhất quán trong suốt quá trình thử nghiệm; định tuyến theo thuộc tính request giúp giới hạn một loại luồng nghiệp vụ hoặc nhóm request cụ thể. Trong thực tế có thể kết hợp chúng, nhưng cần xác định thứ tự ưu tiên, nguồn dữ liệu đáng tin cậy và cách đo kết quả.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt weighted routing, user/tenant cohort và routing theo thuộc tính request.
2. Tính trọng số backend và hiểu vì sao tỷ lệ thực tế chỉ xấp xỉ tỷ lệ cấu hình.
3. Thiết kế cohort ổn định cho user hoặc tenant, tránh người dùng liên tục đổi phiên bản.
4. Định tuyến theo header, cookie, path, method hoặc claim đã xác thực bằng Gateway/API gateway hoặc service mesh.
5. Cấu hình ví dụ Canary bằng Kubernetes Gateway API và Istio.
6. Bảo vệ routing metadata khỏi giả mạo, theo dõi kết quả theo phiên bản và rollback khi tiêu chí không đạt.

## 1. Ba cách xác định request được vào Canary

### 1.1. Định tuyến theo trọng số (weighted routing)

Router chia request giữa Stable và Canary theo tỷ lệ cấu hình. Ví dụ:

```text
                  95% ┌────────────> Stable (v1)
Client ──> Router ────┤
                   5% └────────────> Canary (v2)
```

Nếu tổng trọng số là 100, cấu hình 95/5 biểu thị tỷ lệ mục tiêu 95% request tới Stable và 5% tới Canary. Tỷ lệ này thường được thực hiện bằng cơ chế chọn backend ở tầng proxy hoặc load balancer. Nó không có nghĩa chính xác 5 trong mỗi 100 request liên tiếp sẽ vào Canary.

Weighted routing phù hợp khi:

- Có lượng request đủ lớn để quan sát thống kê.
- Muốn tăng dần mức phơi bày như 1%, 5%, 10%, 25%, 50% rồi 100%.
- Request tương đối độc lập và việc một người dùng gặp hai phiên bản không gây lỗi trải nghiệm.
- Metrics có thể phân biệt phiên bản và so sánh với baseline.

### 1.2. Định tuyến theo user hoặc tenant

Router xác định danh tính người dùng hoặc tenant rồi đưa toàn bộ request của cùng một nhóm vào một phiên bản trong thời gian thử nghiệm. Ví dụ, một danh sách tenant thí điểm luôn vào Canary, các tenant còn lại vào Stable.

```text
Tenant pilot-01 ───────────────> Canary (v2)
Tenant pilot-02 ───────────────> Canary (v2)
Tenant standard-03 ────────────> Stable (v1)
Tenant standard-04 ────────────> Stable (v1)
```

Ưu điểm là người dùng/tenant có trải nghiệm nhất quán giữa nhiều request, dễ thu thập phản hồi và kiểm tra nghiệp vụ xuyên suốt. Đổi lại, một tenant lớn có thể tạo phần lớn traffic Canary dù chỉ chiếm một mục trong danh sách; cần đánh giá quy mô, mức độ quan trọng và khả năng cô lập dữ liệu của từng tenant.

### 1.3. Định tuyến theo thuộc tính request

Router xét đặc điểm của request để chọn backend, ví dụ:

- Header như `x-release-cohort`, `x-client-version` hoặc loại thiết bị.
- Cookie hoặc session đã được xác thực.
- Path như `/v2/preview/*`, method hoặc loại API.
- Claim trong token đã được xác minh, ví dụ tenant tier hoặc nhóm thử nghiệm.
- Vùng địa lý, region hoặc metadata do gateway đáng tin cậy bổ sung.

Ví dụ, chỉ request đọc báo cáo của nhóm thử nghiệm được đưa tới Canary, trong khi request thanh toán vẫn ở Stable. Cách này cho phép thử nghiệm hẹp theo chức năng, nhưng đòi hỏi hiểu rõ dependency giữa các API. Một luồng nghiệp vụ có thể gọi nhiều endpoint; nếu mỗi endpoint chọn phiên bản độc lập, các bước trong cùng một giao dịch có thể đi vào hai phiên bản không tương thích.

### 1.4. So sánh nhanh

| Cách định tuyến | Đơn vị được phân nhóm | Điểm mạnh | Rủi ro/cần lưu ý |
| --- | --- | --- | --- |
| Theo trọng số | Request hoặc connection tùy router | Tăng traffic theo tỷ lệ, dễ tự động hóa | Tỷ lệ quan sát là xấp xỉ; một user có thể gặp cả hai phiên bản |
| Theo user | Người dùng đã xác thực | Giữ trải nghiệm nhất quán cho một user | Cần định danh tin cậy, xử lý user đăng nhập nhiều thiết bị |
| Theo tenant | Tổ chức/khách hàng | Phù hợp thử nghiệm B2B và cô lập nhóm khách hàng | Tenant có quy mô rất khác nhau; phải tránh chia cắt một tenant |
| Theo thuộc tính request | Loại request/luồng nghiệp vụ | Kiểm tra một tính năng hoặc endpoint cụ thể | Có thể làm luồng nghiệp vụ bị trộn phiên bản |

## 2. Weighted routing và cách tính tỷ lệ

### 2.1. Trọng số là tỷ lệ tương đối

Giả sử router có hai backend với trọng số:

| Backend | Weight | Tỷ lệ mục tiêu |
| --- | ---: | ---: |
| Stable | 95 | 95% |
| Canary | 5 | 5% |

Tổng weight là 100, vì vậy tỷ lệ mục tiêu của Canary là:

\[
P(\text{Canary}) = \frac{5}{95+5} = 0.05 = 5\%
\]

Trọng số có thể không cần cộng đúng 100. Cấu hình Stable 19 và Canary 1 cũng biểu thị tỷ lệ mục tiêu 95/5 vì tỷ lệ tương đối là 19:1. Một số công cụ hiển thị phần trăm, một số cấu hình weight nguyên; hãy đọc đúng ngữ nghĩa của router đang sử dụng.

### 2.2. Tỷ lệ thực tế không phải cam kết tuyệt đối

Nếu có 100 request độc lập và router chọn backend ngẫu nhiên theo xác suất 5%, số request Canary kỳ vọng là 5, nhưng số thực tế có thể là 2, 7 hoặc một giá trị khác. Với số lượng request lớn, tỷ lệ thường tiến gần trọng số cấu hình; với traffic thấp, dao động tương đối lớn.

Ngoài số lượng request, kết quả còn bị ảnh hưởng bởi:

- **Connection reuse:** một kết nối keep-alive có thể gửi nhiều request tới cùng backend nếu router chọn backend ở lúc tạo connection.
- **Session affinity:** cookie hoặc source IP có thể giữ một nhóm request trên cùng backend.
- **Long-lived connection:** WebSocket, gRPC stream hoặc kết nối TCP dài hạn không được phân phối lại cho mỗi message.
- **Retry:** proxy có thể retry request sang backend khác sau lỗi; metrics cần phân biệt request thử đầu tiên và lần retry.
- **Tải không đồng đều:** 5% request có thể tiêu thụ 30% CPU nếu chúng thuộc luồng tính toán nặng.
- **Nhiều router/lớp proxy:** mỗi lớp có thể áp dụng một thuật toán khác nhau.

Do đó, phải đo cả tỷ lệ request, số user/tenant tiếp xúc và tài nguyên backend. Đừng kết luận Canary chỉ nhận 5% tải vì cấu hình weight là 5%.

### 2.3. Các nấc tăng traffic

Một kế hoạch minh họa có thể là:

| Giai đoạn | Stable | Canary | Mục đích |
| --- | ---: | ---: | --- |
| Baseline | 100% | 0% | Thu thập đường cơ sở và xác minh routing |
| Thử nghiệm đầu | 99% | 1% | Kiểm tra lỗi nghiêm trọng với phạm vi nhỏ |
| Mở rộng 1 | 95% | 5% | Thu thập đủ request ban đầu |
| Mở rộng 2 | 90% | 10% | Kiểm tra dưới tải lớn hơn |
| Mở rộng 3 | 75% | 25% | Xác minh hành vi và capacity |
| Mở rộng 4 | 50% | 50% | So sánh hai phiên bản trong điều kiện gần cân bằng |
| Hoàn tất | 0% | 100% | Promote Canary thành phiên bản phục vụ chính |

Đây là ví dụ, không phải lịch cố định. Mỗi nấc cần thời gian quan sát, số request tối thiểu và gate đã thống nhất. Không tăng tỷ lệ chỉ vì đã hết một khoảng thời gian nếu chưa đủ dữ liệu hoặc còn cảnh báo.

## 3. Cohort ổn định theo user và tenant

### 3.1. Vì sao cần cohort ổn định?

Nếu router chọn backend ngẫu nhiên ở mỗi request, cùng một user có thể nhận trang mới ở request đầu nhưng API cũ ở request tiếp theo. Điều đó có thể gây lỗi khi:

- Response của phiên bản mới có cấu trúc khác phiên bản cũ.
- Session hoặc cache được lưu theo định dạng riêng của phiên bản.
- Một quy trình nhiều bước yêu cầu cùng một logic nghiệp vụ.
- User đang thực hiện giao dịch dài hoặc tải nhiều tài nguyên liên quan.

Với định tuyến theo user/tenant, router nên giữ một định danh trong cùng cohort trong suốt thời gian rollout. Khi tỷ lệ Canary thay đổi, cohort đã chọn cần có quy tắc rõ ràng: giữ nguyên cho đến khi rollout kết thúc, hay tính lại theo release ID. Tránh thay đổi mapping liên tục khiến user nhảy qua lại giữa các phiên bản.

### 3.2. Hash định danh để phân nhóm ổn định

Một cách thường dùng là hash định danh đã xác thực cùng release ID, sau đó lấy modulo 100:

```text
bucket = hash(release_id + ":" + tenant_id + ":" + user_id) mod 100

if bucket < canary_percent:
    route to Canary
else:
    route to Stable
```

Ví dụ với `canary_percent = 5`, các bucket từ 0 đến 4 vào Canary. Khi cùng `release_id`, `tenant_id` và `user_id`, kết quả ổn định giữa các request. Dùng hash ổn định và có phân bố tốt; không dùng hàm hash ngẫu nhiên thay đổi theo process restart.

Việc đưa `release_id` vào phép hash giúp mỗi đợt phát hành có thể tạo cohort mới. Nếu muốn giữ cohort qua nhiều release, bỏ hoặc quản lý thành phần này theo chính sách. Quyết định cần nhất quán để việc so sánh kết quả không bị nhiễu.

### 3.3. Chọn cấp user hay tenant?

- **User-level:** phù hợp khi người dùng có thể độc lập thử tính năng; mỗi user được giữ ở cùng phiên bản. Nếu một tổ chức có nhiều user, một phần user có thể ở Canary và phần còn lại ở Stable.
- **Tenant-level:** phù hợp khi dữ liệu, cấu hình, workflow hoặc hợp đồng API được quản lý ở cấp khách hàng. Tất cả user trong cùng tenant được giữ ở một phiên bản.
- **Account/group-level:** có thể dùng khi sản phẩm có nhóm tài khoản, chi nhánh hoặc môi trường con cần được giữ cùng cohort.

Với SaaS B2B, tenant-level thường giảm nguy cơ user trong cùng một tổ chức thấy hành vi khác nhau. Nhưng cần cân nhắc tenant rất lớn: một tenant duy nhất có thể vượt mức tải Canary dự kiến. Có thể chọn tenant thí điểm có quy mô vừa phải hoặc giới hạn thêm số request/feature.

### 3.4. Sticky session không giống cohort ổn định hoàn toàn

Cookie affinity hoặc sticky session thường giữ một client/connection ở backend đã chọn. Nó không nhất thiết tương đương việc phân nhóm theo user/tenant:

- Một user đăng nhập trên nhiều thiết bị có thể được gán vào các backend khác nhau.
- Cookie hết hạn hoặc bị xóa có thể làm user đổi phiên bản.
- Source IP có thể đại diện cho nhiều user sau NAT.
- Sticky session có thể gây mất cân bằng tải khi một backend nhận nhóm session lớn.

Nếu mục tiêu là giữ toàn bộ tenant trong cùng phiên bản, cần dùng tenant identity đã xác thực hoặc một cohort mapping đáng tin cậy; không chỉ dựa vào cookie hoặc IP affinity.

## 4. Định tuyến theo thuộc tính request

### 4.1. Những thuộc tính thường dùng

| Thuộc tính | Ví dụ | Ứng dụng |
| --- | --- | --- |
| HTTP header | `x-release-cohort: canary` | Nhóm thử nghiệm do gateway gán |
| Cookie | `release_cohort=canary` | Giữ cohort của trình duyệt sau khi xác thực |
| JWT claim | `tenant_tier=pilot` | Chọn nhóm khách hàng theo claim đã xác minh |
| Path | `/preview/*`, `/v2/*` | Chỉ định tuyến một API hoặc tính năng |
| HTTP method | `GET`, `POST` | Thử nghiệm luồng đọc trước luồng ghi |
| Query parameter | `?preview=true` | Công cụ kiểm thử nội bộ; không dùng làm cơ chế bảo vệ quyền truy cập |
| Region/zone | `region=ap-southeast-1` | Thử nghiệm trong một khu vực đã chọn |
| Client version | `x-client-version` | Giới hạn phiên bản server mới cho client tương thích |

Không phải mọi router đều hỗ trợ mọi loại match. Hãy kiểm tra khả năng của Ingress/Gateway, service mesh hoặc cloud load balancer cụ thể trước khi thiết kế chính sách.

### 4.2. Thứ tự ưu tiên chính sách

Khi kết hợp nhiều quy tắc, cần xác định thứ tự ưu tiên rõ ràng. Một thứ tự tham khảo:

1. **Quy tắc an toàn/holdback:** request đặc biệt hoặc tenant bị loại khỏi thử nghiệm luôn ở Stable.
2. **Allowlist có kiểm soát:** tenant/user được phê duyệt cho Canary được định tuyến vào Canary.
3. **Cohort ổn định:** user/tenant được gán vào cohort bằng hash hoặc mapping đã lưu.
4. **Weighted default:** các request còn lại được chia theo tỷ lệ toàn cục.
5. **Fallback:** nếu metadata không hợp lệ hoặc thiếu, định tuyến về Stable theo chính sách an toàn.

Quy tắc cụ thể phụ thuộc sản phẩm. Điều quan trọng là không để một match rộng ghi đè allowlist/holdback hoặc khiến request thiếu identity vô tình vào Canary.

### 4.3. Tránh trộn phiên bản trong một luồng nghiệp vụ

Giả sử trang checkout gọi ba API: `cart`, `price` và `payment`. Nếu `cart` được định tuyến theo user nhưng `payment` được định tuyến ngẫu nhiên theo trọng số, cùng một giao dịch có thể đi qua hai phiên bản. Nếu hợp đồng giữa chúng thay đổi, lỗi có thể xuất hiện dù từng endpoint riêng lẻ đều khỏe.

Hãy chọn một trong các cách:

- Giữ cohort ổn định ở cấp user/tenant cho tất cả API thuộc cùng luồng.
- Gắn release context vào request nội bộ và xác thực context đó giữa các service.
- Chỉ Canary một luồng độc lập có hợp đồng tương thích.
- Dùng feature flag để bật logic mới trong cùng phiên bản khi không cần thay đổi backend routing.

Không coi routing theo path là đủ để bảo đảm tính nhất quán xuyên service. Cần xem xét toàn bộ dependency graph và cách truyền cohort context.

## 5. Bảo mật routing metadata

### 5.1. Không tin header do client tự gửi

Header như `x-tenant-id`, `x-user-id` hoặc `x-release-cohort` có thể bị client giả mạo nếu gateway nhận nguyên trạng từ Internet. Nếu router dùng các header này để đưa request tới Canary hoặc mở tính năng thử nghiệm, người dùng có thể tự chọn cohort hoặc truy cập luồng chưa được phép.

Thực hành an toàn:

- Gateway biên xóa các header nội bộ do client gửi vào trước khi xác thực.
- Sau khi xác minh token/session, gateway tạo lại metadata từ identity đã xác thực.
- Chỉ cho phép backend nhận routing metadata từ gateway hoặc proxy tin cậy.
- Dùng mTLS, network policy hoặc cơ chế xác thực service-to-service phù hợp.
- Không dùng cohort assignment để thay thế authorization. User vào Canary vẫn phải qua kiểm tra quyền nghiệp vụ như bình thường.
- Nếu metadata thiếu, sai định dạng hoặc không xác thực được, áp dụng fallback an toàn, thường là Stable hoặc từ chối request tùy chính sách.

### 5.2. JWT claim và tenant identity

Nếu dùng JWT claim, cần xác minh chữ ký, issuer, audience, thời hạn và các claim liên quan trước khi routing. Không đọc một chuỗi `tenant_id` từ header tùy ý rồi xem đó là danh tính thật. Với multi-tenant, backend vẫn phải kiểm tra user có quyền truy cập tenant được yêu cầu; việc route tới Canary không xác thực quyền truy cập dữ liệu.

### 5.3. Quyền riêng tư và dữ liệu quan sát

Không đưa email, số điện thoại, tên hoặc ID cá nhân thô vào metric label. User ID và tenant ID có thể tạo cardinality rất cao, làm tăng chi phí telemetry và lộ dữ liệu. Nên dùng các chiều phân nhóm có giới hạn như `version`, `cohort`, `region`, `tenant_tier` hoặc `route_policy`. Nếu cần điều tra một request cụ thể, dùng trace/request ID có kiểm soát truy cập và chính sách retention.

## 6. Ví dụ triển khai trên Kubernetes

Kubernetes Service tiêu chuẩn chọn endpoint theo label selector. Nó không cung cấp sẵn tỷ lệ phần trăm request giữa hai phiên bản và cũng không match header, cookie hoặc JWT claim. Để định tuyến Canary, cần một thành phần L7 hỗ trợ như Gateway API implementation, Ingress controller, service mesh hoặc cloud load balancer.

### 6.1. Chuẩn bị Stable và Canary Service

Hai Deployment có thể gắn nhãn phiên bản riêng:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-stable
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
      version: stable
  template:
    metadata:
      labels:
        app: orders-api
        version: stable
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.3.0
          ports:
            - name: http
              containerPort: 8080
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-canary
  namespace: production
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
      version: canary
  template:
    metadata:
      labels:
        app: orders-api
        version: canary
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
```

Tạo Service riêng cho từng phiên bản:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-stable
  namespace: production
spec:
  selector:
    app: orders-api
    version: stable
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: orders-canary
  namespace: production
spec:
  selector:
    app: orders-api
    version: canary
  ports:
    - name: http
      port: 80
      targetPort: http
```

Hai selector phải tách biệt để mỗi Service chỉ chọn đúng phiên bản. Không cấu hình một Service chung chọn cả hai label nếu router cần phân phối theo trọng số ở tầng L7.

### 6.2. Weighted routing bằng Kubernetes Gateway API

Nếu Gateway API implementation hỗ trợ weighted backend references, có thể khai báo tỷ lệ Stable/Canary trong HTTPRoute:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-canary-route
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
      namespace: gateway-system
  hostnames:
    - orders.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: orders-stable
          port: 80
          weight: 95
        - name: orders-canary
          port: 80
          weight: 5
```

Trọng số là tỷ lệ tương đối giữa các backend. Implementation của Gateway cần hỗ trợ HTTPRoute và weighted backend routing; khả năng, hành vi khi backend lỗi và các tính năng bổ sung phụ thuộc controller. Trước khi dùng production, kiểm tra CRD/version, trạng thái route, policy và cách controller xử lý request thực tế.

### 6.3. Routing theo header và weight bằng Istio

Istio có thể định tuyến theo header và chia trọng số tới các subset của cùng một host. Khác với ví dụ Gateway API dùng hai Service riêng, ví dụ Istio này dùng **một Service chung** chọn cả hai phiên bản; `DestinationRule` tách subset theo label Pod. Tạo Service chung:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

Sau đó, `DestinationRule` khai báo subset Stable/Canary theo label Pod:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: orders-api
  namespace: production
spec:
  host: orders-api.production.svc.cluster.local
  subsets:
    - name: stable
      labels:
        version: stable
    - name: canary
      labels:
        version: canary
```

`VirtualService` dưới đây đưa request có header cohort được gateway tin cậy gán là `canary` tới Canary; các request còn lại được chia 95/5:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders-api
  namespace: production
spec:
  hosts:
    - orders.example.com
  gateways:
    - gateway-system/public-gateway
  http:
    - match:
        - headers:
            x-release-cohort:
              exact: canary
      route:
        - destination:
            host: orders-api.production.svc.cluster.local
            subset: canary
          weight: 100
    - route:
        - destination:
            host: orders-api.production.svc.cluster.local
            subset: stable
          weight: 95
        - destination:
            host: orders-api.production.svc.cluster.local
            subset: canary
          weight: 5
```

Đây là ví dụ cấu hình theo Istio; cần bảo đảm Gateway, host, namespace, labels, TLS và policy thực tế khớp với cluster. Header `x-release-cohort` phải được gateway tin cậy xóa giá trị client gửi vào rồi tự gán sau khi xác minh danh tính. Nếu client có thể tự gửi header này trực tiếp tới mesh, họ có thể tự đưa request vào Canary.

### 6.4. Routing theo tenant hoặc user

Một gateway có thể xác thực token, đọc claim tenant/user rồi gán header nội bộ như `x-release-cohort` hoặc `x-tenant-tier`. Router phía sau match header đã được gateway tạo. Có thể dùng danh sách tenant thí điểm:

```text
if verified_tenant_id in approved_canary_tenants:
    x-release-cohort = "canary"
else:
    x-release-cohort = "default"
```

Hoặc dùng hash ổn định để chọn một tỷ lệ tenant/user:

```text
bucket = stable_hash(release_id + tenant_id) % 100
if bucket < 5:
    cohort = "canary"
else:
    cohort = "stable"
```

Đây là logic minh họa ở gateway/application, không phải manifest Kubernetes tự thực thi. Cần triển khai bằng plugin, policy engine, gateway filter, service mesh extension hoặc thành phần routing phù hợp. Không dùng raw header từ client làm nguồn định danh.

## 7. Điều phối tăng traffic và quan sát Canary

### 7.1. Gate cho từng nấc

Trước khi tăng từ 5% lên 10%, nhóm phát hành cần trả lời:

- Canary đã nhận đủ request và đủ loại luồng nghiệp vụ để đánh giá chưa?
- Tỷ lệ lỗi, timeout và latency có khác Stable đáng kể không?
- Có regression riêng theo tenant tier, region, client version hoặc route không?
- Backend Canary có đủ CPU, memory, connection pool và capacity không?
- Dependency chung như database/queue có chịu được tải tăng không?
- Có lỗi dữ liệu, bảo mật hoặc phân quyền không?

Nếu thiếu traffic hoặc telemetry, giữ nguyên tỷ lệ hoặc quay về Stable theo policy. Không promote chỉ vì một khoảng thời gian đã trôi qua.

### 7.2. Metrics nên phân tách

Theo dõi tối thiểu:

| Nhóm | Chỉ số | Phân nhóm nên dùng |
| --- | --- | --- |
| Reliability | 5xx, timeout, retry, success rate | `version`, `cohort`, `route_policy` |
| Latency | p50, p95, p99 | `version`, route hoặc loại request |
| Capacity | CPU, memory, throttling, connection pool | workload/version |
| Dependency | DB errors, connection, replication lag, queue backlog | service/version, dependency |
| Business | Thanh toán thành công, tạo đơn, hoàn tất workflow | cohort, tenant tier, luồng nghiệp vụ |
| Routing | Số request và tỷ lệ thực tế theo backend | backend/version, policy |

Không gắn từng `user_id` hoặc `tenant_id` vào metric label vì cardinality và vấn đề riêng tư. Với phân tích theo một tenant cụ thể, dùng trace/log có quyền truy cập, sampling và retention phù hợp.

### 7.3. So sánh với Stable

Canary và Stable cần được so sánh trong cùng khoảng thời gian, loại request và điều kiện tải càng tương đồng càng tốt. Nếu Canary chỉ nhận request đọc nhẹ còn Stable xử lý giao dịch ghi nặng, so sánh latency tổng thể sẽ gây hiểu nhầm. Hãy phân đoạn theo route, method, client version hoặc nhóm nghiệp vụ.

Một tỷ lệ lỗi thấp hơn không luôn chứng minh Canary tốt hơn nếu số mẫu quá ít. Cần quy định số request tối thiểu, thời gian quan sát, độ tin cậy và cách xử lý khi traffic không đủ. Với sự kiện hiếm nhưng nghiêm trọng, kết hợp kiểm thử chủ động và kiểm tra log/trace thay vì chỉ dựa vào tỷ lệ phần trăm.

### 7.4. Tự động promote và rollback

Pipeline hoặc progressive delivery controller có thể thay đổi trọng số theo từng bước và đánh giá metrics. Ví dụ logic tổng quát:

```text
set canary_weight = 5
wait for minimum_requests and observation_window
analyze error_rate, latency, saturation and business_metrics

if critical_error or policy_threshold_breached:
    set canary_weight = 0
    stop rollout
elif evidence_is_insufficient:
    hold current weight
else:
    set canary_weight = 10
    repeat analysis
```

Đây là pseudocode mô tả quy trình, không phải lệnh của một công cụ cụ thể. Ngưỡng, thời gian và quyền promote cần được phê duyệt trước release. Đảm bảo có timeout, người nhận cảnh báo và hành vi an toàn nếu controller hoặc telemetry mất kết nối.

## 8. Rollback và các giới hạn cần tính trước

### 8.1. Đưa traffic Canary về 0

Nếu Canary lỗi, hành động định tuyến thường là đưa weight Canary về 0 hoặc bỏ rule match Canary để mọi request quay về Stable. Với routing theo user/tenant, cần xóa hoặc vô hiệu cohort mapping theo cách có kiểm soát. Sau khi đổi route, xác minh traffic mới thực sự tới Stable và tiếp tục quan sát lỗi.

Không xóa Canary workload ngay lập tức nếu cần logs, traces, core dump hoặc điều tra. Giữ môi trường ở trạng thái không nhận traffic trong thời gian cần thiết, đồng thời bảo vệ dữ liệu nhạy cảm.

### 8.2. Kết nối đang mở và retry

Đổi trọng số không di chuyển request đang xử lý. Connection keep-alive, WebSocket, gRPC stream và session affinity có thể tiếp tục gắn với Canary. Cần drain hoặc đóng kết nối theo cách ứng dụng hỗ trợ; client cần reconnect/retry an toàn.

Retry tự động có thể khiến request lỗi ở Canary được thực hiện lại trên Stable. Điều đó cải thiện trải nghiệm trong một số trường hợp nhưng có thể che khuất lỗi và tạo giao dịch trùng nếu thao tác không idempotent. Theo dõi attempt, backend ban đầu và kết quả cuối; dùng idempotency key cho giao dịch cần bảo đảm không thực hiện lặp.

### 8.3. Dữ liệu và side effect

Đưa Canary về 0 không xóa những gì Canary đã làm:

- Database có thể đã ghi dữ liệu theo schema hoặc logic mới.
- Message đã gửi vào queue vẫn có thể được consumer xử lý.
- Email, webhook hoặc thanh toán đã phát ra không tự biến mất.
- Cache hoặc file có thể chứa định dạng mới.

Giữ tương thích schema bằng lộ trình expand → migrate → contract. Trước release, xác định Stable có thể đọc dữ liệu Canary đã tạo không; nếu không, cần forward-fix, chuyển đổi dữ liệu hoặc phục hồi riêng. Không giả định đổi routing là rollback toàn bộ hệ thống.

## 9. Tình huống lựa chọn routing

### Tình huống A — API công khai có lượng request lớn

API stateless có traffic ổn định, các request tương đối độc lập và metrics phân biệt được version.

**Đề xuất:** bắt đầu weighted routing ở 1–5%, quan sát đủ request, sau đó tăng từng nấc. Đo tỷ lệ request và tải thực tế của Canary; kiểm tra retry và keep-alive để hiểu sai lệch giữa weight cấu hình và traffic thực.

### Tình huống B — SaaS B2B thử nghiệm với một số khách hàng

Sản phẩm có 500 tenant, trong đó 10 tenant đã đồng ý tham gia thử nghiệm. User trong cùng tenant cần thấy cùng hành vi.

**Đề xuất:** dùng tenant allowlist từ nguồn identity đáng tin cậy, gán toàn bộ request của tenant pilot vào Canary và giữ tenant còn lại ở Stable. Đánh giá quy mô traffic của 10 tenant, không chỉ đếm số tenant; cung cấp cơ chế loại tenant khỏi thử nghiệm nếu phát sinh sự cố.

### Tình huống C — Thử nghiệm giao diện theo user

Một thay đổi giao diện không ảnh hưởng API contract hoặc dữ liệu. Nhóm sản phẩm muốn 5% user đăng nhập thấy giao diện mới trong suốt phiên sử dụng.

**Đề xuất:** gán cohort ổn định theo user ID đã xác thực, lưu mapping hoặc dùng hash ổn định. Đảm bảo nhiều thiết bị của cùng user nhận cùng cohort nếu đó là yêu cầu. Không đưa user ID thô vào metrics.

### Tình huống D — Chỉ thử nghiệm API đọc

Phiên bản mới thay đổi cách tạo báo cáo; API ghi và thanh toán chưa sẵn sàng.

**Đề xuất:** match theo route/method hoặc feature flag để chỉ request đọc báo cáo được Canary xử lý. Kiểm tra các service downstream và luồng liên quan để tránh một request bắt đầu ở Stable nhưng gọi nội bộ sang Canary không tương thích.

### Tình huống E — Header cohort có thể bị giả mạo

Gateway đang route `x-release-cohort: canary` vào Canary, nhưng client Internet có thể gửi header này.

**Đề xuất:** xóa header từ request ngoài tại gateway, xác thực user/tenant, sau đó tạo header nội bộ từ claim đã xác minh. Chỉ cho phép backend nhận header từ proxy tin cậy; giữ nguyên authorization ở backend.

## 10. Checklist thiết kế Canary routing

### Trước khi phát hành

- [ ] Xác định mục tiêu thử nghiệm và chọn đơn vị phân nhóm: request, user, tenant hay thuộc tính.
- [ ] Xác định thứ tự ưu tiên giữa allowlist, holdback, cohort và weighted default.
- [ ] Chọn router/controller hỗ trợ đúng kiểu match và weighted backend cần dùng.
- [ ] Xác thực identity; xóa header client có thể giả mạo và tạo metadata tại trust boundary.
- [ ] Đảm bảo cùng user/tenant hoặc workflow giữ cohort nhất quán theo yêu cầu.
- [ ] Stable và Canary tương thích schema, session, cache, queue và API contract.
- [ ] Metrics tách version/cohort, có baseline, số request tối thiểu và ngưỡng dừng.
- [ ] Có người chịu trách nhiệm promote, pause, rollback và thời gian quan sát.

### Trong khi tăng traffic

- [ ] Xác minh tỷ lệ thực tế và backend nhận request.
- [ ] Theo dõi 5xx, timeout, latency, retry, tài nguyên và KPI nghiệp vụ.
- [ ] Phân tích theo route, region, client version hoặc tenant tier khi phù hợp.
- [ ] Không tăng weight khi thiếu dữ liệu hoặc vượt ngưỡng.
- [ ] Đưa Canary về 0 khi cần và xác minh request mới quay về Stable.

### Sau khi hoàn tất hoặc rollback

- [ ] Xác nhận route, cohort mapping và phiên bản đang nhận traffic.
- [ ] Đối soát dữ liệu, queue và side effect phát sinh trong thời gian Canary.
- [ ] Lưu trọng số từng giai đoạn, rule match, digest, metrics và quyết định.
- [ ] Thu hồi Canary hoặc giữ lại để điều tra theo chính sách.
- [ ] Xác minh không còn rule/header/cookie cũ làm người dùng vào nhầm cohort.

## 11. Bài tập thực hành

### Bài tập 1 — Tính weighted routing

Router cấu hình Stable weight 18 và Canary weight 2. Tỷ lệ mục tiêu của Canary là bao nhiêu? Nếu có 250.000 request độc lập, số request Canary kỳ vọng là bao nhiêu? Vì sao số thực tế không nhất thiết đúng bằng kết quả kỳ vọng?

**Gợi ý:** tổng weight là 20, Canary chiếm 2/20 = 10%; số request kỳ vọng là 25.000. Tỷ lệ thực tế dao động do chọn backend, connection reuse, session affinity, retry và tải không đồng đều.

### Bài tập 2 — Chọn user hay tenant cohort

Một khách hàng doanh nghiệp có 200 user dùng chung dữ liệu và quy trình phê duyệt. Nếu chỉ 5 user được gán Canary, những rủi ro nào có thể xuất hiện? Khi nào nên chọn tenant-level cohort?

**Gợi ý:** user trong cùng tenant có thể thấy hành vi khác nhau, giao dịch được tạo ở một phiên bản nhưng người khác xử lý ở phiên bản còn lại. Nếu cần nhất quán cấp tổ chức, gán toàn bộ tenant vào một cohort và đánh giá lượng traffic của tenant đó.

### Bài tập 3 — Thiết kế routing theo thuộc tính

Chỉ API `GET /reports/*` được thử nghiệm ở Canary; tất cả `POST /payments/*` phải ở Stable. Hãy mô tả rule ưu tiên và fallback nếu request có nhiều thuộc tính match.

**Gợi ý:** rule cụ thể cho GET reports có thể vào Canary; rule holdback cho payments phải luôn ưu tiên Stable; các request còn lại theo weighted default hoặc Stable. Xác minh thứ tự ưu tiên theo router implementation.

### Bài tập 4 — Phát hiện header spoofing

Một client gửi `x-release-cohort: canary` và được route vào phiên bản mới dù chưa nằm trong pilot list. Hãy mô tả cách sửa ở gateway và cách kiểm chứng.

**Gợi ý:** xóa header do client gửi, xác thực token, lấy cohort từ claim hoặc allowlist đáng tin cậy, tạo header nội bộ mới và chặn truy cập trực tiếp vào backend. Kiểm thử cả request có header giả và request hợp lệ.

### Bài tập 5 — Quyết định promote

Canary 5% có tỷ lệ 5xx tương đương Stable, nhưng chỉ có 120 request trong 15 phút; latency p99 cao hơn 60% và dashboard KPI chưa nhận dữ liệu. Có nên tăng lên 25% không?

**Gợi ý:** chưa đủ bằng chứng. Giữ tỷ lệ hoặc giảm về 0 theo policy, kiểm tra telemetry và nguyên nhân latency. Định nghĩa số mẫu và thời gian quan sát phù hợp với tải thực tế trước khi promote.

## Ghi nhớ

- Weighted routing chia traffic theo tỷ lệ tương đối; tỷ lệ thực tế có thể lệch do connection, session, retry và đặc tính tải.
- User/tenant cohort giúp giữ trải nghiệm nhất quán; chọn cấp phân nhóm theo ranh giới nghiệp vụ và dữ liệu.
- Routing theo header, cookie, claim, path hoặc method cần router hỗ trợ và quy tắc ưu tiên rõ ràng.
- Chỉ tin routing metadata được tạo từ identity đã xác thực tại gateway tin cậy; header client có thể bị giả mạo.
- Kubernetes Service tiêu chuẩn không tự chia traffic theo weight hoặc match request attribute; cần Gateway API implementation, Ingress, service mesh hay cloud router phù hợp.
- Metrics phải tách Stable/Canary và đủ mẫu; không dùng user ID thô làm metric label.
- Rollback đưa traffic về Stable nhưng không hoàn tác dữ liệu, message hoặc side effect đã phát sinh.
