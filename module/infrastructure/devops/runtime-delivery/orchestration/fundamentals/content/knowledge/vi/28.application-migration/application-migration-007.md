# Chuyển lưu lượng theo giai đoạn với tiêu chí dừng và phương án quay lại

## Vì sao cần chuyển lưu lượng theo giai đoạn?

Khi đưa phiên bản ứng dụng mới vào production, chuyển toàn bộ người dùng sang phiên bản đó ngay lập tức có thể tạo ra phạm vi ảnh hưởng lớn nếu xuất hiện lỗi tương thích, hiệu năng, dữ liệu hoặc dependency. Một phiên bản có thể vượt qua unit test và staging nhưng vẫn gặp vấn đề dưới tải thật, với dữ liệu thật hoặc với các luồng traffic ít xuất hiện trong kiểm thử.

Chuyển lưu lượng theo giai đoạn (progressive traffic shifting) đưa phiên bản mới vào phục vụ từng phần traffic, quan sát kết quả ở mỗi bước rồi mới tăng tỷ lệ. Nếu tín hiệu xấu vượt ngưỡng, nhóm vận hành dừng tăng traffic hoặc đưa traffic trở lại phiên bản ổn định.

Trong Kubernetes, việc này cần phối hợp Deployment, Service, readiness probe, Gateway/Ingress hoặc service mesh, telemetry và quy trình release. Kubernetes Deployment có thể thay thế Pod theo chiến lược RollingUpdate, nhưng RollingUpdate tự nó không tạo tỷ lệ traffic chính xác giữa hai phiên bản. Muốn chia traffic theo tỷ lệ, cần một lớp routing hỗ trợ weighted backend hoặc cơ chế tương đương.

Mục tiêu của quy trình là giới hạn blast radius, phát hiện regression sớm, bảo vệ dữ liệu và có thể quay lại trạng thái phục vụ ổn định trong thời gian đã xác định.

## 1. Các mô hình phát hành và chuyển traffic

| Mô hình | Cách hoạt động | Khi phù hợp | Điểm cần lưu ý |
|---|---|---|---|
| Rolling update | Thay dần Pod cũ bằng Pod mới trong cùng workload | Thay đổi tương thích, ứng dụng stateless và có readiness tốt | Không phải traffic split theo phần trăm độc lập giữa hai release |
| Canary | Chuyển một tỷ lệ nhỏ traffic sang phiên bản mới, sau đó tăng dần | Cần kiểm chứng trên traffic thật với blast radius nhỏ | Cần routing theo tỷ lệ và telemetry phân biệt phiên bản |
| Blue/green | Duy trì hai môi trường/nhóm backend; chuyển traffic sang nhóm mới khi sẵn sàng | Cần chuyển đổi nhanh và giữ phiên bản cũ để quay lại | Tốn capacity hơn; dữ liệu và session phải tương thích |
| Shadow/mirroring | Sao chép request tới phiên bản mới nhưng response của phiên bản mới không trả cho người dùng | Kiểm tra hành vi, latency hoặc khả năng xử lý trước khi nhận traffic | Phải ngăn side effect và tránh ghi dữ liệu trùng |
| A/B testing | Phân nhóm người dùng để so sánh biến thể theo mục tiêu sản phẩm | Đánh giá thay đổi giao diện hoặc hành vi theo cohort | Phân nhóm cần ổn định; tiêu chí đánh giá khác canary kỹ thuật |

Canary tập trung vào rủi ro vận hành của release. A/B testing tập trung vào kết quả giữa các nhóm người dùng. Một release có thể dùng cả hai, nhưng không nên coi chúng là cùng một mục tiêu.

### RollingUpdate không đồng nghĩa với weighted routing

Deployment RollingUpdate điều khiển số Pod cũ và mới trong quá trình thay thế thông qua maxSurge và maxUnavailable. Service chọn endpoint dựa trên selector và trạng thái endpoint; Kubernetes Service không có trường weight chuẩn để phân chia 95% request vào Pod cũ và 5% vào Pod mới.

Nếu cần weighted routing, có thể dùng:

- Gateway API với controller hỗ trợ weight trên backendRefs.
- Ingress controller có tính năng canary/weighted routing.
- Service mesh có khả năng chia traffic theo route.
- Load balancer hoặc API gateway bên ngoài có hỗ trợ weighted backend.

Kiểm tra implementation cụ thể của controller. API object được Kubernetes chấp nhận không đảm bảo controller đã hỗ trợ mọi tính năng routing được khai báo.

## 2. Xác định điều kiện trước khi bắt đầu

Trước khi chuyển traffic, phiên bản mới cần đạt điều kiện kỹ thuật và nghiệp vụ tối thiểu.

**Ứng dụng và workload**

- Image đã được kiểm tra và tham chiếu bằng digest bất biến.
- Deployment mới có đủ replica Ready.
- Readiness probe phản ánh khả năng thực sự nhận request.
- Startup/liveness probe không tạo restart loop.
- Resource requests/limits đủ cho tải dự kiến.
- Graceful shutdown và connection draining đã được kiểm tra.

**Routing và nền tảng**

- Gateway/Ingress/service mesh đã nhận cấu hình route.
- Backend Service có EndpointSlice chứa đúng Pod Ready.
- DNS, TLS, NetworkPolicy và egress tới dependency hoạt động.
- Controller hỗ trợ weighted routing và có trạng thái healthy.
- Có capacity dự phòng để giữ hai phiên bản cùng chạy.

**Dữ liệu và tương thích**

- Schema database tương thích với cả phiên bản cũ và mới trong thời gian chuyển đổi.
- Message/event schema tương thích với producer và consumer đang chạy.
- Session, cache và dữ liệu tạm có chiến lược chia sẻ hoặc chuyển đổi rõ ràng.
- Backup, snapshot hoặc phương án phục hồi dữ liệu đã được xác định khi thay đổi có rủi ro.

**Quan sát**

- Có dashboard hoặc truy vấn tách theo release/version.
- Đã ghi nhận baseline của phiên bản ổn định trước khi thay đổi.
- Alert và người trực xử lý được xác định.
- Có release ID liên kết image digest, route change và lần triển khai.

Không bắt đầu canary nếu không thể phân biệt metric của phiên bản mới với phiên bản cũ. Metric tổng hợp toàn service có thể che khuất lỗi chỉ xảy ra ở một nhóm Pod nhỏ.

## 3. Thiết kế traffic stage

Một kế hoạch canary có thể tăng tỷ lệ theo các bước:

~~~text
Stable v1: 100%   Canary v2: 0%
Stable v1: 99%    Canary v2: 1%
Stable v1: 95%    Canary v2: 5%
Stable v1: 90%    Canary v2: 10%
Stable v1: 75%    Canary v2: 25%
Stable v1: 50%    Canary v2: 50%
Stable v1: 0%     Canary v2: 100%
~~~

Đây chỉ là một ví dụ. Tỷ lệ và số bước cần dựa trên lượng traffic, mức độ rủi ro, thời gian quan sát và khả năng phục hồi. Với hệ thống ít request, bước 1% có thể không tạo đủ mẫu để đánh giá; với hệ thống có tác động tài chính hoặc dữ liệu lớn, có thể cần bước nhỏ hơn và thời gian giữ lâu hơn.

Ở mỗi stage, xác định trước:

- Tỷ lệ traffic mới.
- Thời gian bake/observation tối thiểu.
- Số request hoặc số giao dịch tối thiểu cần quan sát.
- Chỉ số so sánh với baseline/control.
- Ngưỡng cảnh báo, ngưỡng dừng và người có quyền quyết định.
- Điều kiện để tăng stage tiếp theo.

Không tăng traffic chỉ vì đã hết một khoảng thời gian. Nếu chưa có đủ mẫu hoặc metric chưa ổn định, giữ nguyên tỷ lệ và tiếp tục quan sát.

## 4. Chọn tiêu chí dừng có thể đo được

Tiêu chí dừng cần được định nghĩa trước khi bắt đầu. Nên kết hợp chỉ số kỹ thuật, tín hiệu nền tảng và kết quả nghiệp vụ.

| Nhóm | Chỉ số hoặc tín hiệu | Ví dụ điều kiện dừng |
|---|---|---|
| Availability | HTTP 5xx, failed request, timeout | Error rate của canary vượt ngưỡng tuyệt đối hoặc cao hơn control đáng kể |
| Latency | p95/p99, duration theo route | Latency vượt SLO hoặc tăng vượt mức cho phép so với baseline |
| Saturation | CPU throttling, memory, connection pool, queue depth | Canary liên tục bão hòa hoặc tạo backlog vượt ngưỡng |
| Workload health | Pod Ready, restart count, OOMKilled, probe failure | Replica không đủ Ready hoặc restart/probe failure tăng bất thường |
| Dependency | Database error, cache miss, broker lag, external API failure | Lỗi dependency tăng do phiên bản mới |
| Data correctness | Tỷ lệ validation failure, duplicate, missing record | Phát hiện sai lệch dữ liệu hoặc giao dịch không nhất quán |
| Business outcome | Checkout success, payment success, job completion | Tỷ lệ hoàn thành nghiệp vụ giảm vượt ngưỡng |
| Security | Admission denial, auth failure, policy violation | Phát hiện truy cập trái phép hoặc vi phạm policy |

### Hard stop và soft stop

- **Hard stop:** có thể gây mất dữ liệu, truy cập trái phép, giao dịch sai, lỗi diện rộng hoặc vi phạm an toàn. Dừng tăng traffic và kích hoạt phương án quay lại ngay.
- **Soft stop:** metric xấu nhưng chưa đủ bằng chứng về tác động hoặc có thể do mẫu nhỏ. Giữ nguyên tỷ lệ, điều tra và chỉ tiếp tục khi có kết luận.

Một ví dụ ngưỡng cho môi trường minh họa:

- Canary 5xx rate cao hơn control ít nhất 1 điểm phần trăm trong hai cửa sổ liên tiếp.
- p95 latency của canary vượt SLO trong hai cửa sổ liên tiếp.
- Tỷ lệ Pod Ready thấp hơn 95% trong thời gian quan sát đã định.
- Bất kỳ dấu hiệu sai lệch dữ liệu hoặc vi phạm bảo mật nào đều là hard stop.

Các con số trên không phải mặc định cho production. Chọn ngưỡng dựa trên SLO, baseline, volume và mức độ chấp nhận rủi ro của dịch vụ.

### Cần đủ mẫu trước khi quyết định

Ở tỷ lệ traffic nhỏ, một vài lỗi có thể làm error rate dao động mạnh. Ngược lại, một tỷ lệ lỗi thấp vẫn có thể đại diện cho nhiều người dùng nếu request volume rất lớn.

Do đó, mỗi stage nên có:

- Minimum request count hoặc transaction count.
- Observation window tối thiểu.
- So sánh canary với control trong cùng khoảng thời gian.
- Phân tích theo route, region, client type hoặc tenant khi cần.
- Quy tắc xử lý khi traffic không đủ hoặc metric bị thiếu.

Không dùng metric thiếu dữ liệu như bằng chứng phiên bản mới khỏe. Nếu telemetry pipeline mất dữ liệu hoặc không phân biệt được version, dừng promotion cho tới khi khả năng quan sát được khôi phục.

## 5. Đo canary và control riêng biệt

Để so sánh công bằng, metric nên có các label có cardinality kiểm soát như service, version/release, route template, status class, cluster và region.

Ví dụ metric:

~~~text
http_server_requests_total{
  service="catalog-api",
  version="v2",
  route="/products/{id}",
  status_class="5xx"
}
~~~

~~~text
http_server_request_duration_seconds_bucket{
  service="catalog-api",
  version="v2",
  route="/products/{id}",
  le="0.5"
}
~~~

Không đưa user ID, request ID hoặc URL chứa ID riêng lẻ vào metric labels vì cardinality có thể tăng rất nhanh. Nếu cần điều tra một request cụ thể, dùng trace ID trong trace/log.

Nên so sánh:

- Error rate theo version và route.
- p50/p95/p99 latency theo version.
- Request volume và phân bố traffic thực tế.
- CPU/memory/connection pool theo workload.
- Business success rate theo release/cohort.

Canary và control cần nhận traffic có tính chất tương đương. Nếu canary chỉ nhận request nhẹ hoặc chỉ nhận một region, kết quả có thể không đại diện cho toàn bộ tải.

## 6. Cấu hình hai backend trên Kubernetes

Một cách tổ chức đơn giản là chạy hai Deployment và hai Service độc lập. Service cũ chọn Pod version v1; Service mới chọn Pod version v2.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-v1
  namespace: commerce
spec:
  selector:
    app: catalog-api
    version: v1
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-v2
  namespace: commerce
spec:
  selector:
    app: catalog-api
    version: v2
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

Deployment tương ứng cần gắn đúng label version vào Pod template. Ví dụ Service v1 không được vô tình chọn Pod v2; hãy kiểm tra selector và EndpointSlice trước khi chuyển traffic.

## 7. Weighted routing bằng Gateway API

Gateway API HTTPRoute có thể khai báo nhiều backend cùng weight. Cần Gateway controller hỗ trợ weighted backendRefs và đã cài CRD phù hợp.

Ví dụ ban đầu chuyển 5% traffic tới v2:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-api
  namespace: commerce
spec:
  parentRefs:
    - name: public-gateway
      namespace: gateway-system
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /products
      backendRefs:
        - name: catalog-v1
          port: 8080
          weight: 95
        - name: catalog-v2
          port: 8080
          weight: 5
~~~

Weight là tỷ lệ tương đối giữa các backend trong cùng rule. Ví dụ 95 và 5 thể hiện tỷ lệ mục tiêu 95:5; không bảo đảm đúng chính xác từng 100 request. Kết quả thực tế chịu ảnh hưởng của connection reuse, session affinity, retry, số request, cách controller triển khai và loại traffic.

Gateway API là API chuẩn, còn dataplane thực tế do Gateway controller cung cấp. Trước production, xác minh controller hỗ trợ HTTPRoute version, weighted backend, protocol cần dùng, status condition và behavior khi backend không healthy.

Trong ví dụ, HTTPRoute nằm ở namespace commerce còn Gateway ở gateway-system. Listener của Gateway phải cho phép HTTPRoute từ namespace commerce qua cấu hình allowedRoutes; nếu không, route có thể không được attach dù YAML hợp lệ. Hai backend Service ở cùng namespace với HTTPRoute nên backendRefs không cần khai báo namespace riêng.

### Tăng tỷ lệ theo từng stage

Mỗi lần thay đổi weight cần được review và ghi nhận cùng release ID. Ví dụ:

| Stage | catalog-v1 | catalog-v2 | Gate trước khi tăng |
|---|---:|---:|---|
| Baseline | 100 | 0 | Baseline được ghi nhận |
| Canary nhỏ | 99 | 1 | Health và telemetry hợp lệ |
| Canary | 95 | 5 | Đủ mẫu, không vi phạm stop criteria |
| Mở rộng | 90 | 10 | Business metrics ổn định |
| Mở rộng | 75 | 25 | Dependency và capacity ổn định |
| Mở rộng | 50 | 50 | Đủ thời gian quan sát |
| Hoàn tất | 0 | 100 | Release được xác nhận thành công |

Nếu một stage không đạt gate, giữ nguyên hoặc quay về weight trước đó theo mức độ sự cố. Không tự động tăng stage tiếp theo khi metric chưa có dữ liệu.

## 8. Canary bằng Ingress hoặc service mesh

Nếu nền tảng đang dùng Ingress controller thay vì Gateway API, kiểm tra tính năng canary/weighted routing của controller. Một số controller dùng annotation hoặc custom resource riêng, vì vậy manifest không portable giữa các implementation.

Service mesh có thể cung cấp routing theo phần trăm request, header, subset hoặc identity. Điều này hữu ích khi cần phân biệt traffic ở tầng L7, gRPC hoặc nhiều route. Tuy nhiên, mesh bổ sung control plane, sidecar/ambient dataplane, policy và telemetry cần được vận hành.

Chọn lớp routing dựa trên nhu cầu:

- Nếu chỉ cần chia traffic HTTP theo weight, Gateway/API gateway có thể đủ.
- Nếu cần routing theo header, retry policy, circuit breaking hoặc mTLS giữa service, service mesh có thể phù hợp.
- Nếu cần chuyển traffic từ ngoài cluster giữa hai endpoint, load balancer hoặc DNS/global traffic manager có thể tham gia, nhưng cần xét TTL và thời gian hội tụ.

Không dùng DNS weight để kỳ vọng rollback tức thì. Resolver, client và proxy có thể cache DNS lâu hơn TTL cấu hình; kết nối hiện tại cũng không bị chuyển đi chỉ vì record thay đổi.

## 9. Readiness, draining và kết nối dài hạn

Khi thay đổi traffic, Pod mới phải Ready trước khi nhận request. Khi giảm traffic hoặc gỡ Pod cũ, cần cho các request đang chạy có thời gian hoàn tất.

Một Pod template có thể cấu hình:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: api
      image: registry.example.internal/catalog/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
      ports:
        - name: http
          containerPort: 8080
      readinessProbe:
        httpGet:
          path: /ready
          port: http
        periodSeconds: 5
        failureThreshold: 2
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 10"]
~~~

Đây là cấu hình minh họa; image phải có shell nếu dùng lệnh preStop như trên. Trong ứng dụng thực tế, nên dùng shutdown hook để ngừng nhận request mới, hoàn tất request đang chạy và đóng connection đúng cách. Thời gian sleep cố định không thay thế logic graceful shutdown.

Khi Pod bị terminate:

1. Pod được đánh dấu terminating.
2. Kubelet bắt đầu preStop hook nếu được cấu hình; đồng thời control plane cập nhật EndpointSlice với trạng thái terminating và ready phù hợp.
3. Dataplane/gateway nhận thay đổi endpoint để ngừng gửi kết nối mới; thời gian propagation phụ thuộc implementation.
4. Sau khi preStop hoàn tất, container nhận tín hiệu kết thúc và có thời gian graceful shutdown.
5. Hết termination grace period, process còn chạy có thể bị kill.

Propagation tới load balancer/gateway không nhất thiết tức thời. Với WebSocket, gRPC stream, TCP connection dài hoặc sticky session, traffic có thể tiếp tục gắn với backend cũ. Cần có connection draining và thời gian tương thích giữa hai phiên bản.

## 10. Bảo đảm tương thích dữ liệu trong thời gian chuyển đổi

Traffic shifting chỉ an toàn khi các phiên bản có thể cùng hoạt động trong giai đoạn overlap.

### Database schema: expand và contract

Một chiến lược phổ biến:

1. **Expand:** thêm cột/bảng/index mới theo cách không làm phiên bản cũ lỗi.
2. **Deploy compatibility:** phiên bản mới có thể đọc/ghi theo schema tương thích; phiên bản cũ vẫn hoạt động.
3. **Backfill:** chuyển dữ liệu cũ sang cấu trúc mới theo batch có kiểm soát.
4. **Switch usage:** chuyển dần logic đọc/ghi sang cấu trúc mới và xác minh.
5. **Contract:** chỉ xóa cột hoặc cấu trúc cũ sau khi mọi phiên bản cũ đã ngừng và dữ liệu đã được kiểm tra.

Không drop hoặc rename cột ngay trước canary nếu phiên bản cũ vẫn đang phục vụ. Rollback binary sẽ không cứu được ứng dụng nếu schema đã bị thay đổi theo cách không tương thích.

### Dual-write và event schema

Dual-write có thể giúp duy trì hai dạng dữ liệu trong migration, nhưng tạo nguy cơ một nơi ghi thành công còn nơi kia thất bại. Nếu dùng, cần idempotency, retry, reconciliation và metric phát hiện sai lệch.

Với queue/event, producer mới có thể phát message mà consumer cũ không hiểu. Cần schema versioning, backward/forward compatibility và kế hoạch triển khai producer/consumer theo thứ tự. Trong thời gian canary, tránh để hai phiên bản cùng xử lý một message nếu không có cơ chế phân phối hoặc idempotency rõ.

### Session và cache

- Session trong memory của Pod cũ không tự xuất hiện ở Pod mới.
- Sticky session có thể làm một nhóm user tiếp tục gắn với backend cũ.
- Cache key hoặc serialization format cần tương thích giữa các phiên bản.
- Token/cookie format mới có thể khiến phiên bản cũ không đọc được sau rollback.

Ưu tiên session store dùng chung hoặc thiết kế session có version compatibility. Nếu không thể, cần xác định user impact và cách xử lý session khi chuyển traffic.

## 11. Shadow traffic và giới hạn của nó

Shadow traffic gửi bản sao request tới phiên bản mới để kiểm tra behavior trong khi response từ phiên bản mới không được trả về client. Cách này có thể phát hiện lỗi parsing, latency hoặc khác biệt response trước khi canary thực sự nhận traffic.

Trước khi bật mirroring:

- Chặn hoặc giả lập side effect như thanh toán, gửi email, tạo đơn hàng và ghi database.
- Dùng dataset hoặc tenant thử nghiệm khi có thể.
- Ẩn/redact dữ liệu cá nhân và credential trong bản sao request.
- Giới hạn số request và thời gian mirroring.
- Kiểm tra phiên bản mới không gây tải gấp đôi lên dependency.

Shadow không chứng minh được toàn bộ hành vi production. Nó có thể không phản ánh đầy đủ session, transaction ordering, race condition hoặc response-dependent client behavior.

## 12. Tiêu chí tăng, giữ, dừng và quay lại

Một quyết định tại mỗi stage nên thuộc một trong bốn trạng thái:

| Quyết định | Điều kiện | Hành động |
|---|---|---|
| Advance | Đủ mẫu, mọi gate đạt, không có hard/soft stop | Tăng weight theo kế hoạch |
| Hold | Chưa đủ mẫu, telemetry thiếu hoặc kết quả chưa rõ | Giữ weight, bổ sung dữ liệu và điều tra |
| Stop | Có regression vượt ngưỡng hoặc điều kiện an toàn không đạt | Dừng tăng traffic, thông báo owner |
| Roll back | Có hard stop hoặc regression đã xác nhận | Đưa weight về phiên bản ổn định và phục hồi dependency nếu cần |

Trước release, cần xác định người có quyền chọn Advance/Hold/Stop/Roll back. Với tự động hóa, policy phải chỉ rõ metric, cửa sổ, sample size, timeout và hành động. Tự động rollback không nên dựa trên một metric đơn lẻ dễ nhiễu nếu chưa đánh giá false positive/false negative.

### Ví dụ quyết định

- Canary 5% có 0 lỗi nhưng mới nhận 20 request: Hold vì chưa đủ mẫu.
- Canary 10% có p95 tăng nhẹ trong một cửa sổ nhưng error rate ổn định: Hold và kiểm tra tải/route mix.
- Canary có tỷ lệ payment failure tăng rõ rệt so với control: Stop hoặc Roll back ngay theo hard stop nghiệp vụ.
- Canary bị OOMKilled liên tục và replica không Ready: Roll back traffic, sau đó điều tra resource/config.
- Telemetry backend ngừng ingest: Hold; không coi metric vắng mặt là thành công.

## 13. Quy trình quay lại phiên bản ổn định

Rollback traffic là thay đổi routing để đưa request mới về backend ổn định. Nó khác với rollback Deployment revision.

Các bước:

1. Đóng băng mọi bước tăng traffic và thông báo incident/release owner.
2. Cập nhật route weight để phiên bản ổn định nhận 100% traffic mới.
3. Xác minh Gateway/Ingress/service mesh đã nhận cấu hình và backend cũ healthy.
4. Theo dõi error rate, latency, request success và business metrics sau chuyển đổi.
5. Giữ phiên bản mới chạy ở mức không nhận traffic nếu cần điều tra, hoặc scale down sau khi xác nhận an toàn.
6. Kiểm tra queue, transaction, session, cache và dữ liệu đã ghi bởi phiên bản mới.
7. Nếu cần, rollback Deployment hoặc GitOps commit riêng sau khi routing ổn định.
8. Ghi nhận release ID, digest, thời điểm, lý do và kết quả phục hồi.

### Ví dụ route rollback

Đưa toàn bộ traffic về v1:

~~~yaml
backendRefs:
  - name: catalog-v1
    port: 8080
    weight: 100
  - name: catalog-v2
    port: 8080
    weight: 0
~~~

Một số controller có thể yêu cầu bỏ backend weight 0 hoặc xử lý backend zero-weight theo semantics riêng. Xác minh trạng thái HTTPRoute/Gateway và behavior của controller sau khi áp dụng. Nếu manifest được quản lý bằng GitOps, revert commit cấu hình route hoặc tạo change commit mới; tránh sửa trực tiếp object rồi để controller ghi đè lại.

Sau khi traffic đã quay lại v1, không xóa ngay v2 nếu cần thu thập log, trace hoặc dữ liệu điều tra. Cũng không rollback schema/database một cách tự động khi chưa đánh giá dữ liệu đã được phiên bản mới ghi.

### Rollback traffic và rollback workload là hai hành động riêng

| Hành động | Tác dụng | Khi thực hiện |
|---|---|---|
| Route weight về v1 | Chuyển request mới khỏi v2 | Ưu tiên khi canary có lỗi |
| Giữ Deployment v2 ở 0 traffic | Giữ hiện trường để điều tra | Khi cần log/trace hoặc kiểm tra |
| Rollback Deployment v2 | Đưa Pod template về revision trước | Khi bản thân workload cần phục hồi |
| Rollback GitOps commit | Khôi phục desired state trong repository | Khi manifest/config release sai |
| Database recovery/migration | Phục hồi hoặc sửa dữ liệu/schema | Theo kế hoạch dữ liệu riêng |

Không cho rằng route weight về 100% phiên bản cũ sẽ tự hoàn tác side effect, message đã phát hoặc dữ liệu đã ghi bởi phiên bản mới.

## 14. Sử dụng Kubernetes để quan sát và kiểm soát rollout

Các lệnh kiểm tra workload:

~~~bash
# Xem hai Deployment và Pod theo version
kubectl get deployments,pods -n commerce -L version -o wide

# Xem Service và selector
kubectl get services -n commerce
kubectl describe service catalog-v1 -n commerce
kubectl describe service catalog-v2 -n commerce

# Xem EndpointSlice của từng backend
kubectl get endpointslices -n commerce -l kubernetes.io/service-name=catalog-v1
kubectl get endpointslices -n commerce -l kubernetes.io/service-name=catalog-v2

# Xem Gateway API route và trạng thái
kubectl get gateway,httproute -A
kubectl describe httproute catalog-api -n commerce

# Theo dõi readiness và rollout
kubectl rollout status deployment/catalog-v1 -n commerce
kubectl rollout status deployment/catalog-v2 -n commerce

# Xem event gần nhất
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp
~~~

Nếu dùng Argo Rollouts hoặc controller progressive delivery khác, dùng CRD và CLI của controller để xem analysis, pause, promote hoặc abort. Các lệnh và semantics phụ thuộc phiên bản controller.

### Kiểm tra traffic thực tế

Không chỉ dựa vào cấu hình weight. Hãy kiểm tra request count theo version tại gateway và application telemetry. Với HTTP keep-alive, HTTP/2, gRPC hoặc WebSocket, tỷ lệ connection có thể khác tỷ lệ request. Sticky session cũng có thể khiến một số user chỉ đi vào một backend.

Thử với client đại diện, cả request mới và kết nối dài hạn. Kiểm tra route status, backend health, endpoint count và response header/version nếu ứng dụng có thể cung cấp thông tin release an toàn.

## 15. Quan sát trong và sau mỗi stage

Dashboard canary nên có ít nhất bốn khu vực:

**Traffic**

- Request count và tỷ lệ traffic theo version.
- Route, region và status class.
- Số connection, request đang chạy và retry.

**Service health**

- Error rate, timeout, p95/p99 latency.
- Business success/failure.
- Dependency latency và error.

**Workload/platform**

- Pod Ready/NotReady, restart, OOMKilled.
- CPU, memory, throttling, network và connection pool.
- Gateway/Ingress route status và backend health.

**Data integrity**

- Duplicate, missing hoặc rejected record.
- Queue lag, retry/dead-letter.
- Reconciliation count và transaction consistency.

Giữ dashboard và alert theo release ID để sau này đối chiếu được lần chuyển traffic. Khi stage hoàn tất, lưu snapshot hoặc link tới dashboard cùng thời điểm và quyết định.

## 16. Các lỗi thường gặp khi chuyển traffic

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Coi RollingUpdate là canary weight | Không kiểm soát được tỷ lệ traffic theo release | Dùng Gateway/Ingress/service mesh có weighted routing |
| Service selector chọn nhầm cả hai version | Traffic không theo backend dự kiến | Tách label version và kiểm tra EndpointSlice |
| Tăng weight theo timer bất kể metric | Regression lan rộng trước khi được phát hiện | Dùng gate, sample size và bake time |
| Chỉ nhìn metric tổng service | Lỗi canary bị hòa lẫn với control | Gắn version/release label |
| Traffic canary không đại diện | Kết quả tốt giả tạo hoặc xấu giả tạo | So sánh route, region, tenant và request mix |
| Quên long-lived connections | Traffic cũ tiếp tục vào backend sau khi đổi weight | Connection draining và theo dõi connection lifetime |
| Rollback image nhưng schema đã phá tương thích | Phiên bản cũ không hoạt động với database | Expand/contract và backward compatibility |
| Shadow request gây side effect | Tạo giao dịch hoặc message trùng | Disable writes hoặc dùng môi trường dữ liệu riêng |
| Rollback route nhưng xóa Pod mới ngay | Mất dữ liệu điều tra và request đang xử lý | Giữ backend để drain và điều tra có kiểm soát |
| GitOps ghi đè thay đổi thủ công | Route quay lại cấu hình cũ hoặc drift khó hiểu | Thực hiện rollback qua source of truth |
| Metric thiếu nhưng vẫn promote | Quyết định dựa trên dữ liệu không đầy đủ | Hold khi telemetry không đáng tin cậy |

## 17. Runbook chuyển traffic theo giai đoạn

**Trước khi bắt đầu**

1. Xác nhận release ID, image digest và owner.
2. Xác nhận v1/v2 healthy, Ready và có capacity.
3. Xác nhận database/message/session tương thích.
4. Kiểm tra Gateway/route, EndpointSlice và telemetry.
5. Ghi baseline, stop criteria, sample size, bake time và người ra quyết định.
6. Xác minh rollback manifest/commit đã sẵn sàng.

**Trong mỗi stage**

1. Cập nhật weight theo stage đã duyệt.
2. Xác minh controller đã nhận cấu hình.
3. Xác minh tỷ lệ request thực tế theo version.
4. Chờ đủ observation window và sample size.
5. Kiểm tra hard stop, soft stop, business metrics và data correctness.
6. Chọn Advance, Hold, Stop hoặc Roll back và ghi lại lý do.

**Sau khi đạt 100%**

1. Giữ phiên bản cũ trong thời gian rollback window.
2. Theo dõi SLI/SLO và lỗi nghiệp vụ trong khoảng thời gian đã định.
3. Xác minh không còn traffic đáng kể tới backend cũ.
4. Hoàn tất cleanup theo kế hoạch, không xóa volume hoặc dữ liệu dùng chung.
5. Cập nhật release record, dashboard và bài học vận hành.

~~~mermaid
flowchart TD
    P[Preflight: health, baseline, rollback ready] --> S[Set next traffic stage]
    S --> O[Observe metrics, traces, logs and data]
    O --> Q{Enough samples and time?}
    Q -->|No| H[Hold current weight]
    H --> O
    Q -->|Yes| C{Any stop criterion?}
    C -->|No| A{Already at 100%?}
    A -->|No| S
    A -->|Yes| D[Complete release and monitor]
    C -->|Soft stop| X[Pause and investigate]
    X --> O
    C -->|Hard stop| R[Route 100% to stable backend]
    R --> V[Verify recovery and data integrity]
    V --> I[Record incident and release outcome]
~~~

## 18. Tự kiểm tra mức độ hiểu

1. RollingUpdate có bảo đảm 5% traffic vào phiên bản mới không? **Không. Nó điều khiển thay thế Pod; weighted routing cần Gateway, Ingress controller, service mesh hoặc load balancer hỗ trợ.**
2. Vì sao cần tách metric theo version? **Để lỗi của canary không bị che bởi số liệu tổng của phiên bản ổn định.**
3. Khi nào nên Hold thay vì Advance? **Khi chưa đủ mẫu, telemetry thiếu hoặc kết quả chưa rõ.**
4. Tỷ lệ weight 95:5 có bảo đảm chính xác 95/5 từng nhóm request không? **Không. Đây là tỷ lệ tương đối mục tiêu; connection reuse, session và implementation làm tỷ lệ thực tế khác đi.**
5. Vì sao phải tương thích database giữa hai phiên bản? **Vì cả hai có thể cùng chạy và cùng đọc/ghi dữ liệu trong thời gian canary hoặc rollback.**
6. Shadow traffic có an toàn để gửi mọi request ghi dữ liệu không? **Không. Cần chặn side effect hoặc dùng môi trường dữ liệu riêng để tránh ghi trùng.**
7. Rollback route có đảo ngược message và dữ liệu đã ghi không? **Không. Cần kế hoạch phục hồi dữ liệu và tương thích schema riêng.**
8. Vì sao không nên xóa backend mới ngay sau khi rollback traffic? **Để drain kết nối, giữ bằng chứng điều tra và xác minh trạng thái dữ liệu.**
9. Điều gì nên xảy ra khi telemetry không có dữ liệu? **Hold promotion cho tới khi có thể đánh giá đáng tin cậy.**

Chuyển traffic theo giai đoạn là một quy trình có kiểm soát giữa routing, workload, dữ liệu và observability. Xác định baseline và stop criteria trước khi bắt đầu; tăng tỷ lệ chỉ khi đủ mẫu và các chỉ số kỹ thuật/nghiệp vụ đạt yêu cầu. Khi có regression, chuyển traffic về backend ổn định trước, sau đó mới xử lý rollback workload hoặc dữ liệu theo đúng lớp. Giữ artifact cũ, schema tương thích và audit trail giúp quá trình phát hành có thể kiểm chứng và phục hồi trong giới hạn rủi ro đã đặt ra.
