# Đánh giá cơ chế chọn backend trên từng yêu cầu hoặc từng kết nối

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, điều phối lưu lượng quyết định request hoặc kết nối của người dùng được chuyển đến instance nào. Một điểm khác biệt quan trọng là bộ cân bằng tải có thể chọn backend ở tầng kết nối (L4) hoặc tầng ứng dụng (L7). Hai cách này tạo ra hành vi khác nhau khi hệ thống sử dụng HTTP keep-alive, HTTP/2, gRPC, WebSocket, connection pooling hoặc sticky session.

Nếu bộ cân bằng tải chọn backend một lần khi thiết lập TCP connection, nhiều request trên cùng kết nối có thể tiếp tục đến cùng một backend. Nếu proxy hiểu HTTP và chọn upstream cho từng request, các request liên tiếp trên cùng kết nối client có thể được chuyển đến các backend khác nhau, tùy chính sách và trạng thái session. Vì vậy, tỷ lệ kết nối đến một phiên bản không nhất thiết bằng tỷ lệ request được phiên bản đó xử lý.

Hiểu đúng cơ chế chọn backend giúp thiết kế Canary và Blue-Green chính xác hơn, phân phối tải công bằng, giới hạn phạm vi ảnh hưởng và tránh kết luận sai khi quan sát metric. Bài học này phân tích cách hoạt động ở L4/L7, ảnh hưởng của giao thức và kết nối dài, các thuật toán cân bằng tải, health check, draining và cách kiểm chứng trên Kubernetes hoặc cloud.

Trong bốn chiến lược của module, Recreate thay thế workload sau khi dừng phiên bản cũ; Rolling Update thay instance theo từng batch; Blue-Green chuyển route giữa hai môi trường; Canary điều chỉnh phần traffic dành cho phiên bản mới. Cơ chế chọn backend quyết định cách lưu lượng thực sự đi qua các instance trong các chiến lược này, đặc biệt khi nhiều phiên bản cùng hoạt động hoặc khi cần giới hạn traffic theo request.

## 1. Phân biệt chọn backend theo kết nối và theo request

### 1.1. Chọn backend theo kết nối (connection-level)

Với cân bằng tải ở tầng L4, thiết bị thường không phân tích nội dung HTTP. Khi một TCP flow được thiết lập, load balancer chọn backend dựa trên thuật toán như round-robin, least-connections hoặc hash trên địa chỉ IP/port. Các packet thuộc cùng flow tiếp tục được chuyển đến backend đã chọn cho đến khi kết nối kết thúc hoặc trạng thái flow hết hạn.

Ví dụ, client mở một TCP connection đến load balancer. Load balancer chọn Pod A. Nếu client gửi 100 HTTP/1.1 request tuần tự qua kết nối keep-alive đó, cả 100 request có thể được phục vụ bởi Pod A. L4 không nhìn thấy ranh giới của từng HTTP request để chọn Pod khác cho từng request.

Đặc điểm chính:

- Quyết định chọn backend diễn ra khi tạo flow hoặc kết nối.
- Backend thường giữ nguyên trong suốt vòng đời kết nối.
- Có overhead xử lý thấp và phù hợp với TCP/UDP hoặc giao thức không cần phân tích nội dung ứng dụng.
- Kết nối dài có thể làm tải phân phối không đều, dù số kết nối giữa các backend có vẻ cân bằng.
- Muốn thay backend cần chờ kết nối cũ kết thúc, drain hoặc áp dụng cơ chế timeout/termination phù hợp.

### 1.2. Chọn backend theo request (request-level)

Với cân bằng tải L7, proxy kết thúc hoặc phân tích giao thức ứng dụng như HTTP. Khi nhận một request, proxy có thể áp dụng route, header, cookie, path, method, trọng số hoặc chính sách khác để chọn upstream. Quyết định có thể được thực hiện lại cho request tiếp theo ngay cả khi nhiều request đến trên cùng một kết nối client.

Ví dụ, client giữ một kết nối HTTP/1.1 keep-alive đến ingress. Request đầu tiên được chuyển đến Pod A, request tiếp theo có thể được chuyển đến Pod B nếu proxy chọn upstream mới cho mỗi request và không có affinity ràng buộc. Cách này cho phép điều phối theo tỷ lệ request, theo phiên bản hoặc theo đặc tính nghiệp vụ.

Đặc điểm chính:

- Proxy hiểu request và có thể định tuyến dựa trên nội dung hoặc metadata ứng dụng.
- Có thể áp dụng weighted routing, header-based routing, cookie affinity hoặc route theo path.
- Phù hợp với Canary, A/B testing, Blue-Green và chính sách định tuyến phức tạp.
- Tốn thêm tài nguyên proxy và có thể tăng độ trễ do phải xử lý tầng ứng dụng, TLS hoặc policy.
- Tỷ lệ request thực tế vẫn có thể lệch trọng số cấu hình do sticky session, retry, request dài, giới hạn mẫu hoặc cách quản lý upstream connection.

### 1.3. Sơ đồ luồng xử lý

```mermaid
flowchart TD
    C[Client] --> L[Load Balancer / Proxy]
    L --> Q{Chọn backend ở tầng nào?}
    Q -->|L4 - connection| F[Chọn backend khi mở TCP flow]
    F --> A[Backend A]
    Q -->|L7 - request| H[Phân tích HTTP request]
    H --> P[Áp dụng route / weight / header / cookie]
    P --> B[Backend B hoặc C]
```

L4 và L7 không nhất thiết là hai sản phẩm tách biệt. Một hệ thống cloud load balancer có thể cung cấp listener L4 và listener L7; ingress hoặc service mesh có thể xử lý L7 ở phía sau một L4 load balancer. Cần xác định chính xác thành phần nào đưa ra quyết định backend trong đường đi thực tế của request.

## 2. HTTP keep-alive và connection reuse làm thay đổi tỷ lệ phân phối

HTTP keep-alive cho phép client tái sử dụng kết nối TCP cho nhiều request thay vì tạo kết nối mới cho từng request. Điều này giảm chi phí bắt tay TCP/TLS và thường cải thiện hiệu năng. Nhưng nó cũng có nghĩa là số kết nối mới không bằng số request.

Giả sử một load balancer L4 phân phối đều 100 kết nối đến hai backend. Nếu mỗi kết nối gửi đúng một request, mỗi backend có thể nhận gần 50 request. Nhưng nếu một nửa số kết nối gửi 100 request và nửa còn lại chỉ gửi một request, backend nhận nhóm kết nối dài sẽ xử lý phần lớn request, dù số kết nối vẫn chia đều.

Ví dụ:

| Backend | Số kết nối | Request trên mỗi kết nối trung bình | Tổng request |
|---|---:|---:|---:|
| A | 50 | 100 | 5.000 |
| B | 50 | 1 | 50 |
| Tổng | 100 | — | 5.050 |

Mỗi backend nhận 50% số kết nối, nhưng A xử lý khoảng 99% request. Đây là lý do không thể dùng connection count làm đại diện cho request share trong workload có kết nối sống lâu hoặc tải không đồng đều.

Ở L7, proxy có thể chọn upstream cho từng request nhận được từ client, nhưng cần phân biệt kết nối client đến proxy và kết nối proxy đến backend. Proxy có thể duy trì một pool upstream keep-alive tới mỗi backend. Nếu proxy chọn backend cho từng request rồi gửi qua kết nối upstream sẵn có tương ứng, request-level routing vẫn hoạt động. Nếu proxy ghim cả client session hoặc stream vào một upstream, hành vi sẽ gần với connection-level routing hơn.

## 3. HTTP/1.1, HTTP/2, gRPC và WebSocket

Các giao thức và kiểu kết nối khác nhau tạo ra ranh giới định tuyến khác nhau.

| Giao thức / kiểu kết nối | Đặc điểm | Hệ quả đối với chọn backend |
|---|---|---|
| HTTP/1.1 không keep-alive | Mỗi request thường dùng kết nối riêng | L4 có thể gần với phân phối theo request nếu mỗi connection chỉ mang một request |
| HTTP/1.1 keep-alive | Nhiều request tuần tự trên một TCP connection | L4 thường giữ các request trên cùng backend; L7 có thể chọn upstream theo từng request |
| HTTP/2 | Nhiều stream đồng thời được multiplex trên một TCP connection | L4 chọn backend cho cả connection; L7 proxy có thể route từng stream/request nếu implementation hỗ trợ |
| gRPC | Thường dùng HTTP/2 với stream dài hoặc nhiều RPC trên một connection | L4 có thể ghim nhiều RPC vào một backend; L7 proxy có thể cân bằng từng RPC nhưng stream đang chạy vẫn gắn với backend đã chọn |
| WebSocket | Nâng cấp từ HTTP sang kết nối hai chiều kéo dài | Backend thường được chọn khi handshake; toàn bộ phiên WebSocket ở lại backend đó |
| TCP database protocol | Kết nối lâu dài, nhiều lệnh trên cùng connection | Thường chọn backend theo connection; cần proxy hiểu giao thức nếu muốn route sâu hơn |

Với HTTP/2, một kết nối TCP có thể mang nhiều stream. L4 không nhìn thấy từng stream ở tầng HTTP nên toàn bộ connection được gán cho một backend. L7 proxy có thể giải mã HTTP/2 và chọn upstream cho từng stream, nhưng hành vi cụ thể phụ thuộc cách proxy xử lý multiplexing và connection pool.

Với gRPC, cần xác định đang cân bằng theo RPC hay theo stream. Một RPC unary ngắn có thể được định tuyến độc lập nếu proxy hỗ trợ. Một server-streaming hoặc bidirectional stream kéo dài thường ở lại backend đã nhận stream cho đến khi hoàn tất. Vì vậy, phân phối 10% số RPC không đồng nghĩa 10% số connection hay 10% thời lượng CPU.

WebSocket thường được định tuyến khi handshake HTTP ban đầu. Sau khi nâng cấp, kết nối hai chiều kéo dài và không thể chuyển từng message sang backend khác theo cách thông thường. Khi triển khai phiên bản mới, cần connection draining, thông báo đóng phiên hoặc chính sách reconnect để giảm gián đoạn.

## 4. Thuật toán chọn backend

Tầng định tuyến xác định đơn vị được phân phối; thuật toán xác định backend nào được chọn trong đơn vị đó.

| Thuật toán | Cách hoạt động | Phù hợp / giới hạn |
|---|---|---|
| Round Robin | Lần lượt chọn backend theo vòng | Đơn giản; giả định backend có năng lực tương đương và request có chi phí gần nhau |
| Weighted Round Robin | Chọn backend theo trọng số cấu hình | Hữu ích khi backend có năng lực khác nhau hoặc cần phân phối tỷ lệ; ý nghĩa trọng số phụ thuộc tầng chọn |
| Least Connections | Ưu tiên backend có ít kết nối đang hoạt động | Có ích với kết nối dài; số kết nối không phản ánh chính xác CPU hoặc request cost |
| Least Requests | Ưu tiên backend có ít request đang xử lý | Phù hợp proxy L7 nếu có số liệu request in-flight đáng tin cậy |
| Random / Power of Two Choices | Chọn ngẫu nhiên hoặc chọn trong hai backend rồi lấy backend ít tải hơn | Giảm độ phức tạp trạng thái; hiệu quả phụ thuộc phân phối và metric tải |
| Consistent Hash / IP Hash | Dùng key như client IP, cookie hoặc user ID để chọn backend ổn định | Hỗ trợ affinity/cache locality; có thể tạo hotspot nếu key phân bố lệch |
| Weighted Random | Chọn backend theo xác suất từ trọng số | Thường dùng cho weighted traffic split; tỷ lệ hội tụ khi có đủ số request độc lập |

Không có thuật toán nào bảo đảm tải CPU, số request, số kết nối và độ trễ đều bằng nhau cùng lúc. Hãy chọn theo đặc tính workload và quan sát chỉ số thực tế. Least Connections có thể phù hợp với WebSocket dài nhưng không bảo đảm cân bằng số request. Round Robin theo request có thể không công bằng nếu một request xử lý 2 ms còn request khác xử lý 30 giây.

## 5. Sticky session và affinity

Sticky session (session affinity) cố định một client hoặc session vào backend trong một khoảng thời gian. Cơ chế này có thể dựa trên cookie, client IP, header hoặc key do proxy tạo.

Ưu điểm:

- Giữ trạng thái trong bộ nhớ của một backend nếu ứng dụng chưa tách session ra kho dùng chung.
- Tăng cache locality cho client thường xuyên truy cập cùng dữ liệu.
- Giảm việc người dùng bị chuyển giữa các instance có trạng thái cục bộ khác nhau.

Giới hạn:

- Phân phối request có thể lệch nếu một số user tạo tải lớn hơn.
- Một backend quá tải có thể tiếp tục nhận traffic từ các session đã ghim.
- Khi backend chết hoặc bị loại, session có thể mất hoặc người dùng phải đăng nhập lại.
- Weighted routing không nhất thiết chia chính xác từng request nếu cookie affinity giữ user ở một phiên bản.

Nếu cần session affinity, ưu tiên lưu trạng thái session ở hệ thống dùng chung hoặc token stateless có thiết kế phù hợp. Nếu vẫn cần sticky session, hãy đo theo user/session và backend; đồng thời xác định thời gian affinity, cách xử lý khi backend bị loại và tác động đến Canary.

## 6. Weighted routing trong Canary và Blue-Green

Với Canary, nhóm thường muốn chuyển một phần request đến phiên bản mới, ví dụ 5% hoặc 10%. Cơ chế weighted routing L7 có thể phân phối request giữa hai Service hoặc backend pool.

Ví dụ Gateway API `HTTPRoute`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout
spec:
  parentRefs:
    - name: public-gateway
  rules:
    - backendRefs:
        - name: checkout-stable
          port: 80
          weight: 90
        - name: checkout-canary
          port: 80
          weight: 10
```

Hai Service trỏ đến các nhóm Pod riêng. Gateway implementation phân phối request phù hợp theo trọng số. Cần kiểm tra Gateway API implementation hỗ trợ phiên bản và tính năng tương ứng, trạng thái route và metric thực tế. Weight 90/10 mô tả tỷ lệ phân phối kỳ vọng theo cơ chế của Gateway; không bảo đảm mọi cửa sổ nhỏ đều đúng tuyệt đối 90%/10%, nhất là khi có session affinity, request dài hoặc số mẫu thấp.

Với Blue-Green, nhóm thường chuyển phần lớn hoặc toàn bộ traffic từ môi trường Blue sang Green tại một điểm điều khiển. L7 routing có thể hỗ trợ chuyển theo weight 0/100, 10/90 hoặc các bước trung gian. Nếu dùng DNS hoặc L4 connection-level routing, chuyển đổi có thể chịu ảnh hưởng của cache DNS, kết nối đang mở và thời gian hết hạn flow.

### 6.1. Tỷ lệ cấu hình và tỷ lệ quan sát

Tỷ lệ request thực tế cần được tính từ metric ở backend hoặc proxy:

\[
R_{canary}=\frac{Requests_{canary}}
{Requests_{canary}+Requests_{stable}}\times100\%
\]

Nếu trong năm phút canary nhận 8.000 request và stable nhận 92.000 request thì tỷ lệ quan sát là 8%. Nếu cấu hình weight 90/10 nhưng số đo khác đáng kể, hãy kiểm tra:

- Metric có đếm request logic hay upstream attempt sau retry?
- Cửa sổ đo có đủ dài và cỡ mẫu có đủ lớn không?
- Sticky session, HTTP/2 multiplexing hoặc connection reuse có ảnh hưởng không?
- Có route hoặc traffic nội bộ không đi qua cùng Gateway không?
- Request lỗi, timeout, bị hủy hoặc cache hit có được tính vào mẫu số không?

Đừng suy ra request share từ số Pod, số connection hoặc trọng số cấu hình mà không xác minh bằng telemetry.

## 7. Health check, endpoint và connection draining

Chọn backend chỉ an toàn khi hệ thống biết backend nào đủ điều kiện nhận traffic. Health check có thể chạy ở nhiều tầng:

- **Readiness của ứng dụng:** instance có thể xử lý request hay không.
- **Health check của load balancer:** backend có phản hồi theo endpoint và thời gian kiểm tra đã cấu hình hay không.
- **Active health check:** bộ cân bằng chủ động gửi probe đến backend.
- **Passive health check:** phát hiện lỗi từ request thực tế, timeout hoặc tỷ lệ lỗi.

Trên Kubernetes, Service chọn Pod qua label selector và EndpointSlice phản ánh endpoint đủ điều kiện. Readiness probe thất bại sẽ làm Pod không còn được xem là endpoint sẵn sàng cho Service. Tuy nhiên, các kết nối đã thiết lập có thể vẫn tồn tại trong một khoảng thời gian tùy dataplane và giao thức.

Khi loại backend khỏi pool, connection draining cho phép request hoặc session hiện tại kết thúc trong thời gian grace period. Nếu đóng kết nối ngay, người dùng có thể gặp reset, lỗi RPC hoặc upload/download dở dang. Nếu giữ quá lâu, backend cũ tiếp tục tiêu thụ tài nguyên và kéo dài thời gian chuyển phiên bản.

Một quy trình draining nên:

1. Ngừng nhận kết nối hoặc request mới đến backend cần loại.
2. Đánh dấu backend không còn sẵn sàng hoặc thay đổi route/pool.
3. Cho request đang chạy hoàn tất trong giới hạn thời gian đã định.
4. Với WebSocket hoặc stream dài, gửi tín hiệu đóng có kiểm soát hoặc yêu cầu client reconnect nếu giao thức hỗ trợ.
5. Kết thúc backend sau khi hết thời gian drain; ghi nhận request bị ngắt hoặc timeout.

Các giá trị timeout phải phù hợp với thời gian request, giới hạn của load balancer và thời gian kết thúc Pod. Không đặt drain timeout quá ngắn cho workload streaming; cũng không để vô hạn khiến rollout không thể giải phóng instance cũ.

## 8. Retry, timeout và tính đúng đắn của request

L7 proxy có thể retry request khi backend lỗi hoặc timeout. Retry có thể cải thiện khả năng phục vụ nhưng cũng làm phức tạp việc đo traffic và có thể tạo side effect trùng lặp.

Ví dụ một request logic được gửi đến canary, canary timeout sau khi đã ghi dữ liệu, proxy retry sang stable và stable thực hiện lại thao tác. Backend có thể ghi nhận hai upstream attempts cho một hành động của người dùng. Nếu API không idempotent, retry có thể tạo đơn hoặc thanh toán hai lần.

Cần kiểm tra:

- Retry chỉ áp dụng cho method và lỗi có thể retry an toàn.
- Có idempotency key hoặc cơ chế chống xử lý trùng với thao tác ghi.
- Timeout tổng của request lớn hơn thời gian retry và xử lý nhưng vẫn nằm trong SLO.
- Số lần retry bị giới hạn và có backoff phù hợp.
- Metric phân biệt logical request, upstream attempt, retry, timeout và response cuối cùng.
- Retry không vô tình chuyển request giữa phiên bản có hành vi hoặc schema không tương thích.

Khi đo tỷ lệ backend, hãy xác định đang đếm request đến proxy, số lần thử upstream hay request hoàn tất ở ứng dụng. Ba số liệu này trả lời các câu hỏi khác nhau.

## 9. Chọn cơ chế theo mục tiêu vận hành

| Mục tiêu | Cơ chế phù hợp | Lưu ý |
|---|---|---|
| Cân bằng kết nối TCP đơn giản, throughput cao | L4 connection-level | Theo dõi tải trên mỗi connection và connection duration |
| Chia request theo phiên bản hoặc tỷ lệ Canary | L7 request-level weighted routing | Xác minh request share, affinity và retry |
| Giữ client ở cùng backend | Cookie/IP/session affinity | Có thể gây hotspot; nên cân nhắc session store dùng chung |
| Phân phối workload có request dài | Least Connections hoặc least requests phù hợp tầng | Đo concurrency và thời lượng request, không chỉ số request |
| Chuyển Blue-Green nhanh | L7 route/backend switch hoặc target group switch | Kiểm tra connection draining và hội tụ cấu hình |
| WebSocket hoặc gRPC stream dài | Connection/stream-aware routing | Lập kế hoạch drain, reconnect và thời gian giữ backend cũ |
| Canary theo nhóm người dùng | Header/cookie/cohort routing | Đo user/session duy nhất, không chỉ request count |

Một kiến trúc có thể kết hợp nhiều tầng: cloud L4 load balancer phân phối TCP connection đến các ingress replica; ingress L7 phân phối từng HTTP request đến Service stable hoặc canary; Service chọn Pod endpoint trong nhóm tương ứng. Khi điều tra sai lệch traffic, phải tìm đúng tầng đang chọn backend và đo ở mỗi chặng.

## 10. Ví dụ thực hành: cùng một tỷ lệ kết nối nhưng request share khác nhau

Giả sử một L4 load balancer phân phối 100 TCP connection đều cho hai backend A và B. Mỗi connection của A gửi trung bình 100 request; mỗi connection của B gửi một request trong cùng cửa sổ.

| Chỉ số | Backend A | Backend B |
|---|---:|---:|
| Connection | 50 | 50 |
| Connection share | 50% | 50% |
| Request trên mỗi connection | 100 | 1 |
| Tổng request | 5.000 | 50 |
| Request share | 99,0% | 1,0% |

Load balancer đã cân bằng số kết nối nhưng chưa cân bằng số request. Nếu A là phiên bản canary, nó đang nhận gần như toàn bộ request dù chỉ có một nửa connection.

Nhóm thay đổi kiến trúc để terminate HTTP tại L7 proxy và áp dụng weighted routing theo request. Hai backend stable/canary được tách Service; proxy đo request được gửi đến mỗi upstream. Sau khi tạo đủ request độc lập, nhóm so sánh trọng số cấu hình với tỷ lệ quan sát, đồng thời kiểm tra HTTP/2, sticky session và retry.

Nếu ứng dụng dùng WebSocket, nhóm không thể kỳ vọng mỗi message trong cùng phiên được cân bằng sang backend khác. Phiên WebSocket được gán khi handshake; muốn chuyển phiên bản, cần drain và để client reconnect hoặc dùng một cơ chế quản lý session phù hợp.

## 11. Checklist xác minh cơ chế chọn backend

- [ ] Đã xác định thành phần nào chọn backend: L4 load balancer, ingress, Gateway, service mesh hay Service dataplane.
- [ ] Đã xác định đơn vị chọn là flow/connection, HTTP request, RPC, stream hay user/session.
- [ ] Đã kiểm tra hành vi với HTTP keep-alive, HTTP/2 multiplexing, gRPC và WebSocket nếu dịch vụ sử dụng.
- [ ] Đã hiểu connection pool giữa proxy và backend; biết proxy chọn upstream theo request hay giữ affinity.
- [ ] Thuật toán cân bằng tải phù hợp với thời lượng và chi phí request.
- [ ] Sticky session được bật có chủ đích và có metric theo user/session.
- [ ] Weighted routing được hỗ trợ bởi implementation và tỷ lệ quan sát đã được đo.
- [ ] Metric phân biệt connection, request logic, upstream attempt, retry, byte và lỗi.
- [ ] Health check và readiness loại backend không khỏe khỏi pool.
- [ ] Connection draining phù hợp với request dài, stream và graceful shutdown.
- [ ] Có kiểm tra sau khi chuyển traffic và runbook quay lại backend ổn định.

Lựa chọn backend theo kết nối phù hợp với giao thức và workload cần điều phối flow ở tầng vận chuyển. Lựa chọn theo request phù hợp khi cần kiểm soát phiên bản, route hoặc tỷ lệ người dùng ở tầng ứng dụng. Thiết kế tốt phải xác định rõ ranh giới định tuyến, hiểu hành vi kết nối thực tế và xác minh bằng metric ở cả proxy lẫn backend.
