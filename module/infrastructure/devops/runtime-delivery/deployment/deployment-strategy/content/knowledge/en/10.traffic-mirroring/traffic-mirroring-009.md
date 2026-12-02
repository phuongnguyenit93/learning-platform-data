# Nhận diện giới hạn kiểm chứng và điều kiện chuyển từ shadow sang phục vụ thật

## 1. Shadow traffic giúp kiểm tra điều gì?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Traffic mirroring (còn gọi là shadow traffic) là kỹ thuật gửi một bản sao của request thật đến phiên bản mới để quan sát hành vi, trong khi response của phiên bản mới không được trả về cho người dùng.

Ví dụ, Gateway chuyển request chính đến v1 và đồng thời sao chép request đến v2. Người dùng vẫn nhận response từ v1. Nhóm vận hành thu thập response hoặc telemetry của v2 để so sánh, đánh giá lỗi, latency, khả năng xử lý payload và mức tiêu thụ tài nguyên.

Shadow hữu ích khi muốn kiểm tra v2 trên mẫu request thực tế mà chưa để v2 quyết định kết quả của người dùng. Tuy nhiên, nó không chứng minh toàn bộ hành vi production an toàn. Bản sao request có thể gây ghi dữ liệu, gửi email, tính phí, phát event hoặc tiêu thụ quota nếu v2 gọi dependency thật. Shadow cũng không tự kiểm tra được những luồng phụ thuộc vào response của v2, vì response này bị bỏ đi.

Sau bài học, bạn có thể:

- Phân biệt traffic mirroring với Canary và replay test.
- Xác định phần nào của request/response có thể so sánh đáng tin cậy.
- Nhận diện side effect, dữ liệu nhạy cảm và tải phụ thuộc do request sao chép tạo ra.
- Thiết kế môi trường shadow an toàn, giới hạn tỷ lệ và quan sát kết quả.
- Xác định tiêu chí đủ bằng chứng để chuyển từ shadow sang phục vụ traffic thật.
- Kết hợp shadow với Canary, health check và rollback theo từng bước.

## 2. Mô hình hoạt động và khác biệt với Canary

Trong traffic mirroring, request chính vẫn được xử lý bởi phiên bản đang phục vụ. Một bản sao được gửi đến phiên bản shadow để quan sát. Response của shadow không tham gia trả lời người dùng.

```mermaid
flowchart TD
    U[Client] --> G[Gateway / Proxy]
    G -->|Request chính| V1[Service v1: phục vụ thật]
    G -. bản sao request .-> V2[Service v2: shadow]
    V1 -->|Response trả về| U
    V2 -->|Response chỉ dùng quan sát| O[Telemetry / response diff]
    V2 --> D[(Dependency của shadow)]
```

| Đặc điểm | Traffic mirroring / shadow | Canary |
| --- | --- | --- |
| Request chính | v1 xử lý | Một phần request được route đến v2 |
| Response cho người dùng | Response v1 | Response của v1 hoặc v2 tùy route |
| Mục tiêu | Quan sát v2 trên bản sao request | Xác minh v2 trong một phần lưu lượng thật |
| Tác động trực tiếp tới người dùng | Thường không qua response v2, nếu hệ thống shadow không tạo side effect | Có, nhóm được route tới v2 nhận response v2 |
| Kiểm tra write path | Chỉ khi có môi trường/thiết kế an toàn cho write; không nên phát sinh side effect thật ngoài ý muốn | Có thể kiểm tra write thật trong cohort giới hạn nếu đã được phê duyệt |
| Giới hạn chính | Không chứng minh đầy đủ hành vi end-to-end mà người dùng nhận từ v2 | Exposure có giới hạn nhưng lỗi v2 có thể ảnh hưởng người dùng và dữ liệu thật |

Traffic mirroring không phải là một chiến lược cutover. Nó là kỹ thuật kiểm chứng trước hoặc song song với progressive delivery. Khi kết quả shadow đạt, bước tiếp theo thường là Canary nhỏ, nơi v2 bắt đầu trả response cho một nhóm request đã chọn.

## 3. Những giới hạn kiểm chứng cần hiểu rõ

### 3.1. Response shadow không được trả về cho client

Vì response v2 bị bỏ đi, shadow không kiểm chứng được người dùng thực sự nhìn thấy response đó như thế nào qua toàn bộ đường đi. Nó cũng không kiểm chứng được hành vi client sau khi nhận response v2, chẳng hạn app mobile xử lý field mới, redirect, cookie, cache-control hoặc mã lỗi.

Có thể so sánh response v1 và v2 ở tầng proxy hoặc application test harness, nhưng kết quả chỉ là bằng chứng về sự khác biệt giữa hai response. Nó không thay thế contract test với client, end-to-end test hoặc Canary phục vụ thật.

### 3.2. Không tự kiểm chứng được write path và side effect an toàn

Một request POST được mirror có thể tạo đơn hàng thứ hai, trừ tiền lần nữa, gửi email trùng, tạo webhook hoặc publish event. Gateway chỉ sao chép request; nó không biết nghiệp vụ nào là an toàn để chạy hai lần.

Trước khi mirror, phân loại endpoint:

- **Read-only:** GET hoặc thao tác chỉ đọc, nhưng vẫn cần xác nhận không tạo audit event, cache mutation hoặc tác động phụ.
- **Idempotent write:** có idempotency key và cơ chế chống trùng đã được kiểm chứng. Dù vậy, không mặc định cùng một key có thể dùng an toàn giữa hai môi trường.
- **Non-idempotent write:** tạo giao dịch, thanh toán, gửi thông báo hoặc thay đổi trạng thái không thể lặp. Không mirror trực tiếp tới dependency production có side effect.
- **Async/batch:** request khởi chạy job, worker hoặc event. Phải kiểm soát consumer và tác vụ phát sinh sau request.

Đối với write path, dùng database clone, dependency giả lập, sandbox provider, chế độ dry-run hoặc một adapter chỉ ghi vào vùng shadow riêng. Nếu v2 vẫn kết nối dependency production, phải có cơ chế chặn side effect ở tầng ứng dụng và xác minh bằng test, không chỉ dựa vào ý định của người triển khai.

### 3.3. Dữ liệu đầu vào có thể nhạy cảm

Request thật có thể chứa thông tin cá nhân, access token, cookie, địa chỉ, thông tin thanh toán hoặc dữ liệu nghiệp vụ. Sao chép request sang môi trường shadow làm mở rộng nơi dữ liệu được xử lý và lưu trữ.

Trước khi bật mirroring:

- Xác định trường nào được phép sao chép và mục đích sử dụng.
- Mask hoặc loại bỏ token, cookie, credential, payment data và trường nhạy cảm không cần thiết.
- Giới hạn quyền truy cập log, trace, payload capture và database shadow.
- Đặt thời hạn lưu, chính sách xóa và audit access.
- Xác nhận vùng lưu trữ, encryption và quy định dữ liệu áp dụng cho môi trường shadow.

Không ghi nguyên request/response body vào log mặc định nếu chưa có kiểm soát dữ liệu. Thường nên log metadata an toàn, request ID đã chuẩn hóa và kết quả so sánh đã loại bỏ trường nhạy cảm.

### 3.4. Tải shadow có thể ảnh hưởng hệ thống đang phục vụ

Mirroring tăng lượng công việc mà hạ tầng phải xử lý. Nếu 100% request được mirror, v2 có thể nhận gần bằng toàn bộ lưu lượng v1. Nếu v2 dùng chung database, cache hoặc API ngoài, nó có thể làm tăng connection, query, cache miss, quota và queue lag, khiến v1 bị chậm dù response v2 không được dùng.

Giới hạn tỷ lệ mirror, concurrency, request rate và timeout. Theo dõi tải ở cả v1, v2 và dependency dùng chung. Nếu shadow gây quá tải, giảm hoặc tắt mirror theo runbook; không chờ đến khi người dùng thấy lỗi.

### 3.5. Request được mirror có thể không tái hiện đúng bối cảnh

Một bản sao request có thể thiếu hoặc thay đổi một số ngữ cảnh: client connection, TLS identity, cookie/session, source IP, header đã được proxy sửa, thời gian xử lý, thứ tự request, sticky session hoặc state được tạo bởi request trước đó.

Một request đơn lẻ cũng không tái hiện được chuỗi thao tác của người dùng. Ví dụ v2 nhận request cập nhật giỏ hàng nhưng database shadow chưa có giỏ hàng được tạo từ bước trước. Kết quả lỗi có thể do thiếu state trong môi trường kiểm thử, không phải do code xử lý sai.

Kiểm tra cách proxy tạo bản sao, các header được giữ/bỏ, thứ tự và tính nhất quán của state. Với luồng stateful, cần replay một chuỗi sự kiện có kiểm soát hoặc tạo fixture phù hợp; không kết luận từ một request rời rạc.

### 3.6. Shadow không bao phủ mọi loại traffic

WebSocket, streaming response, gRPC streaming, upload lớn, long polling, request đã bị hủy hoặc giao thức đặc thù có thể không được mirror đầy đủ tùy proxy. Một số hệ thống chỉ mirror HTTP request theo cấu hình nhất định. Cần kiểm tra tài liệu và hành vi của đúng Gateway/mesh/version đang dùng.

Traffic được sampling cũng có thể bỏ qua các trường hợp hiếm: request rất lớn, tenant đặc biệt, client cũ, vùng địa lý ít traffic hoặc thời điểm batch. Hãy bổ sung test có chủ đích cho nhóm ít xuất hiện nhưng có mức rủi ro cao.

## 4. Các dạng sai lệch khi so sánh response

Không phải mọi khác biệt giữa v1 và v2 đều là lỗi. Response có thể chứa timestamp, request ID, thứ tự phần tử không ổn định, URL ký, token hoặc trường ngẫu nhiên. Trước khi diff, cần chuẩn hóa các trường biến động và xác định contract mong đợi.

| Loại khác biệt | Ví dụ | Cách đánh giá |
| --- | --- | --- |
| Khác biệt không quan trọng | `request_id`, timestamp tạo response | Chuẩn hóa hoặc bỏ khỏi phép so sánh |
| Thay đổi có chủ đích | Thêm field optional hoặc sửa wording | Đối chiếu API contract và client compatibility |
| Thay đổi có thể phá vỡ | Xóa field, đổi kiểu dữ liệu, đổi mã lỗi | Kiểm tra contract test và client cũ |
| Khác biệt nghiệp vụ | Tổng tiền, trạng thái đơn, quyền truy cập | So sánh theo invariant; cần điều tra ngay nếu sai |
| Khác biệt do dữ liệu môi trường | v1 và v2 đọc hai database khác snapshot | Xác minh fixture, snapshot time và consistency trước khi kết luận |
| Khác biệt do không xác định | Thứ tự kết quả, ranking, randomization | Xác định semantics; dùng tiêu chí so sánh phù hợp thay vì byte-for-byte |

Đối với response JSON, có thể chuẩn hóa các trường biến động rồi so sánh schema, field bắt buộc, kiểu dữ liệu và giá trị nghiệp vụ. Với dữ liệu tài chính, kiểm tra invariant như tổng tiền, currency, phí, thuế và số lần ghi nhận; không chỉ so sánh chuỗi JSON.

## 5. Thiết kế môi trường shadow an toàn

Một kiến trúc shadow an toàn phải làm rõ dữ liệu đi đâu và v2 được phép làm gì.

### 5.1. Tách dependency hoặc giới hạn quyền ghi

Các lựa chọn thường dùng:

- Database shadow được tạo từ snapshot đã mask dữ liệu.
- Read replica chỉ đọc nếu workload phù hợp và độ trễ được chấp nhận.
- Cache namespace riêng, ví dụ `shadow:v2:*`.
- Queue/topic riêng; tắt consumer gửi thông báo hoặc xử lý giao dịch thật.
- Payment/email/webhook sandbox hoặc mock server.
- Object storage prefix riêng và quyền IAM giới hạn.
- Feature flag tắt các thao tác có side effect.

Không phải mọi hệ thống có thể tách hoàn toàn. Nếu dùng chung dependency, ghi rõ giới hạn, quota, quyền và cơ chế ngăn side effect. Kiểm tra bằng test hoặc audit log rằng v2 thực sự không thể thực hiện thao tác bị cấm.

### 5.2. Tách cấu hình và định danh release

Gắn định danh release/shadow vào log, trace và metric. Dùng cấu hình riêng cho database endpoint, cache prefix, queue, credentials và external provider. Không dùng chung credential production rộng quyền cho môi trường shadow nếu chỉ cần quyền đọc hoặc quyền sandbox.

### 5.3. Giới hạn exposure và tài nguyên

Chọn tỷ lệ mirror theo tải, rủi ro và dung lượng có thể dành cho v2. Ví dụ bắt đầu ở 1% rồi tăng lên 5%, 20% hoặc cao hơn khi telemetry và capacity ổn định. Đây là ví dụ, không phải lộ trình bắt buộc.

Đặt concurrency limit, rate limit, timeout và circuit breaker cho shadow. Nếu cần mirror 100% để kiểm tra tải, thực hiện trong cửa sổ hoặc môi trường được phê duyệt, có kế hoạch bảo vệ dependency. Không tăng mirror chỉ để có thêm dữ liệu nếu hệ thống chưa đủ capacity.

## 6. Quy trình triển khai traffic mirroring

Một quy trình tham khảo gồm các bước sau:

1. **Chốt mục tiêu kiểm chứng:** xác định v2 cần xác minh contract, lỗi, latency, khả năng xử lý payload hay tài nguyên.
2. **Chọn phạm vi request:** endpoint, method, route, tenant, region, client version và tỷ lệ mirror.
3. **Phân loại side effect:** xác định request nào read-only, idempotent, non-idempotent hoặc kích hoạt job/event.
4. **Chuẩn bị môi trường shadow:** tách hoặc giới hạn database, cache, queue, object storage và dịch vụ ngoài.
5. **Bảo vệ dữ liệu:** mask payload, giới hạn quyền, thời gian lưu và audit.
6. **Kiểm tra cấu hình proxy:** xác nhận request chính vẫn tới v1, bản sao tới v2, response v2 bị loại và timeout không làm chậm request chính ngoài dự kiến.
7. **Bắt đầu với tỷ lệ nhỏ:** quan sát lỗi, latency, tài nguyên, response diff và dependency.
8. **Tăng mirror có kiểm soát:** chỉ tăng khi không có guardrail xấu và capacity đủ.
9. **Tổng hợp bằng chứng:** ghi sample size, cohort, các endpoint đã bao phủ, sai lệch, lỗi và giới hạn còn lại.
10. **Đánh giá readiness:** quyết định sửa tiếp, lặp shadow, bổ sung test hoặc chuyển sang Canary phục vụ thật.

## 7. Ví dụ traffic mirroring với Istio

Istio hỗ trợ mirror HTTP traffic bằng cấu hình `VirtualService`. Ví dụ khái niệm dưới đây gửi request chính tới `checkout-v1` và bản sao tới `checkout-v2`:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: checkout
  namespace: demo
spec:
  hosts:
    - checkout.example.com
  http:
    - route:
        - destination:
            host: checkout-v1
            port:
              number: 8080
      mirror:
        host: checkout-v2
        port:
          number: 8080
      mirrorPercentage:
        value: 5.0
```

Đây là ví dụ cho môi trường đã cài Istio và có các Service tương ứng; cần xác minh API version và khả năng của phiên bản Istio đang dùng. Cấu hình mirror không biến v2 thành backend phục vụ response. Response của mirror được proxy bỏ đi.

Trước khi áp dụng, kiểm tra:

- Host/port của destination và mirror trỏ đúng Service, namespace và subset nếu dùng DestinationRule.
- v2 được cấu hình shadow mode và không tạo side effect production ngoài ý muốn.
- Tỷ lệ mirror đúng với kế hoạch; metric thực tế xác nhận số request nhận được.
- Header, body, auth context và thông tin cần thiết được xử lý đúng theo chính sách bảo mật.
- Timeout, retry và connection pool của proxy không làm ảnh hưởng đường request chính.
- Có cách tắt mirror nhanh mà không cần thay đổi image hoặc xóa Deployment.

Không giả định mọi Ingress/Gateway hỗ trợ mirroring giống nhau. Nếu dùng Gateway API, service mesh khác hoặc cloud load balancer, hãy kiểm tra tài liệu implementation và cách nó xử lý request/response, body, streaming, timeout và retry.

## 8. Đo lường và so sánh kết quả shadow

Theo dõi cả phiên bản chính và shadow, đồng thời gắn release ID và request correlation ID đã được bảo vệ.

| Nhóm | Chỉ báo cần theo dõi | Mục đích |
| --- | --- | --- |
| Coverage | Số request v1, số bản mirror, tỷ lệ thực tế theo route/cohort | Xác nhận shadow đã nhận đúng mẫu |
| Correctness | Response diff, schema validation, invariant nghiệp vụ | Tìm khác biệt có ý nghĩa |
| Reliability | 5xx, timeout, crash, restart, readiness | Phát hiện lỗi của v2 |
| Performance | p50/p95/p99, CPU, memory, concurrency | Đánh giá năng lực xử lý của v2 |
| Dependency | DB connection/query/lock, cache, queue, external API | Phát hiện tải hoặc side effect lan truyền |
| Data safety | Write attempts, rejected operations, audit, duplicate key | Xác nhận shadow không làm thay đổi dữ liệu production ngoài kế hoạch |
| Security/privacy | Redaction, access audit, secret leak, policy violation | Đảm bảo dữ liệu sao chép được bảo vệ |

Khi so sánh response, phân loại kết quả thành:

- **Expected match:** khác biệt nằm trong trường được cho phép hoặc response tương đương theo contract.
- **Expected change:** khác biệt đã được mô tả trong release và có test chứng minh.
- **Unexpected but non-critical:** khác biệt cần điều tra nhưng chưa vi phạm guardrail.
- **Critical mismatch:** sai dữ liệu, quyền, số tiền, trạng thái hoặc contract bắt buộc.
- **Not comparable:** request thiếu state, môi trường dữ liệu khác, response không đủ hoặc request không được mirror đúng.

Không gộp `Not comparable` vào nhóm thành công. Báo cáo nên cho thấy rõ tỷ lệ request có thể so sánh, số mẫu và lý do loại trừ.

## 9. Những điều shadow không thể chứng minh

Shadow có giới hạn tự nhiên. Dù kết quả tốt, vẫn cần test bổ sung hoặc Canary cho các nội dung sau:

1. **Trải nghiệm client với response v2:** client chưa thực sự nhận response v2 trong shadow.
2. **Luồng ghi production hoàn chỉnh:** nếu write bị chặn hoặc đưa sang database riêng, kết quả không chứng minh mọi write production an toàn.
3. **Tương tác stateful theo chuỗi:** request độc lập không tái hiện đầy đủ session, transaction, workflow và thứ tự sự kiện.
4. **Hành vi khi tải toàn phần:** tỷ lệ mirror thấp không chứng minh v2 chịu được 100% traffic hoặc tải đỉnh.
5. **Side effect ngoài hệ thống:** mock/sandbox không chứng minh hoàn toàn hành vi của provider thật, còn gọi provider thật có thể gây side effect.
6. **Tất cả nhóm người dùng:** sampling có thể bỏ sót client cũ, tenant nhỏ, region hoặc request hiếm.
7. **Tính đúng đắn sau thời gian dài:** lỗi batch, TTL, queue lag, reconciliation hoặc tác vụ chạy theo lịch có thể xuất hiện muộn.

Vì vậy, kết quả shadow là một phần của hồ sơ readiness. Không dùng nó như bằng chứng duy nhất để bỏ qua contract test, load test, migration rehearsal, security review hoặc rollback rehearsal.

## 10. Điều kiện chuyển từ shadow sang phục vụ thật

Chuyển từ shadow sang serving là thay đổi mức rủi ro: v2 bắt đầu quyết định response mà người dùng nhận, và có thể thực hiện write production. Cần một cổng quyết định rõ ràng.

| Nhóm điều kiện | Bằng chứng cần có trước khi chuyển |
| --- | --- |
| Coverage | Đủ mẫu theo route, method, cohort và client version quan trọng; tỷ lệ mirror thực tế được xác minh |
| Correctness | Không có critical mismatch; khác biệt đã được giải thích và được chấp nhận theo contract |
| Reliability | 5xx, timeout, crash và readiness trong ngưỡng đã định trước |
| Performance | Latency và tài nguyên đáp ứng mục tiêu; capacity được đánh giá ở tải dự kiến cao hơn |
| Data compatibility | v1/v2 đọc được dữ liệu cần thiết; migration theo hướng tương thích; write path được kiểm thử |
| Side effects | Payment, email, webhook, queue và worker có cơ chế an toàn, idempotency và quyền rõ ràng |
| Security/privacy | Payload được xử lý đúng chính sách; credentials và quyền shadow/serving được kiểm soát |
| Observability | Dashboard tách release, alert, baseline và điều kiện dừng đã được xác nhận |
| Rollback | Có thể đưa traffic về v1; dữ liệu do v2 ghi không làm v1 lỗi; runbook đã được diễn tập |
| Ownership | Release owner, người theo dõi, người có quyền dừng và cửa sổ quan sát đã được xác định |

Không có một số giờ hoặc tỷ lệ mirror cố định để tự động cho phép chuyển. Thời gian cần thiết phụ thuộc lượng traffic, chu kỳ nghiệp vụ, độ trễ queue, tác vụ batch và mức độ rủi ro. Một dịch vụ giao dịch có thể cần quan sát qua chu kỳ đối soát; một API read-only có thể cần mẫu và coverage khác.

### 10.1. Lộ trình chuyển tiếp an toàn

Một lộ trình phổ biến:

1. Shadow 1% để xác minh routing, telemetry và side effect.
2. Tăng mirror lên mức đủ đại diện khi capacity cho phép; kiểm tra response diff và dependency.
3. Hoàn tất test contract, load, security, data compatibility và rollback còn thiếu.
4. Chuyển sang Canary serving rất nhỏ, ví dụ 1% request hoặc một cohort nội bộ đã được chọn.
5. Theo dõi response v2 thực sự trả cho client, tỷ lệ lỗi nghiệp vụ và tác động lên v1/dependency.
6. Tăng dần tỷ lệ theo guardrail; giữ khả năng đưa traffic về v1.
7. Khi đạt 100% và qua cửa sổ ổn định, kết thúc release theo quy trình; chỉ bỏ tương thích cũ khi không còn nhu cầu rollback.

Shadow và Canary có thể cùng tồn tại trong một số kiến trúc, nhưng phải phân biệt request nào là mirror và request nào là traffic phục vụ thật. Nếu v2 vừa nhận request chính vừa nhận bản sao, cần tính tổng tải và tránh xử lý trùng.

## 11. Rollback và tắt mirroring

### 11.1. Tắt shadow

Nếu v2 gây quá tải, side effect hoặc lỗi nghiêm trọng, tắt mirror hoặc giảm tỷ lệ về 0 theo cơ chế routing. Sau đó xác minh:

- Gateway không còn gửi bản sao request đến v2.
- Không còn worker, consumer hoặc job shadow đang xử lý backlog.
- Dependency không tiếp tục nhận request do tác vụ đã enqueue trước đó.
- Không có write hoặc giao dịch ngoài ý muốn cần đối soát.
- Telemetry và log vẫn được giữ đủ để điều tra.

### 11.2. Rollback sau khi đã chuyển sang serving

Khi v2 đã phục vụ thật, đưa traffic về v1 theo runbook, nhưng cần kiểm tra tương thích dữ liệu trước. Tắt route v2 không tự hoàn tác record, event, cache, payment hoặc email đã phát sinh. Xác định side effect, kiểm tra v1 có đọc được dữ liệu do v2 ghi, và dùng forward-fix/compensation khi cần.

Nếu migration phá hủy đã chạy, rollback binary có thể không an toàn. Ưu tiên migration tương thích và trì hoãn bước Contract đến sau cửa sổ rollback. Không restore database snapshot cũ một cách máy móc nếu có thể làm mất giao dịch hợp lệ.

## 12. Bài thực hành: kiểm chứng checkout v2 bằng shadow traffic

Một API `checkout` đang chạy v1 và muốn thử v2. Gateway có thể mirror 5% request đến v2. v2 thay đổi cách tính phí vận chuyển, thay cấu trúc cache giỏ hàng và gọi payment provider. Database, Redis và queue hiện được dùng chung với v1.

Hãy lập kế hoạch:

1. Phân loại endpoint read-only, write, idempotent và non-idempotent.
2. Chỉ ra request nào có thể mirror an toàn; request nào phải chặn side effect hoặc dùng sandbox.
3. Thiết kế database/cache/queue shadow hoặc quyền giới hạn để v2 không ghi vào trạng thái production ngoài ý muốn.
4. Xác định trường nhạy cảm cần mask và cách lưu log/trace.
5. Chọn metric, tỷ lệ mirror, minimum sample, thời gian quan sát và điều kiện dừng.
6. Định nghĩa response normalization và các invariant nghiệp vụ cần so sánh.
7. Nêu những điều shadow không thể chứng minh và test bổ sung cần chạy.
8. Viết điều kiện promote từ shadow sang Canary serving 1%.
9. Lập runbook tắt mirror và rollback nếu phát hiện dữ liệu hoặc side effect bất thường.

### Hướng giải quyết tham khảo

Có thể bắt đầu bằng các request read-only đã mask dữ liệu và mirror 5% đến v2. v2 dùng cache namespace riêng, database clone/read-only hoặc adapter không cho ghi production; payment provider dùng sandbox/mock và queue consumer bị tắt hoặc trỏ đến topic riêng. Với endpoint tạo giao dịch, không gửi bản sao đến provider thật. Theo dõi response diff sau khi chuẩn hóa timestamp/request ID, schema compatibility, kết quả tính phí, p95/p99, CPU/memory, DB connection và lỗi dependency.

Shadow không chứng minh payment write production hoạt động an toàn, cũng không chứng minh client mobile xử lý response v2 đúng. Cần contract test với client, integration test với sandbox, kiểm tra tương thích schema/cache, load test và rehearsal rollback. Trước Canary serving 1%, xác nhận v1 đọc được dữ liệu do v2 có thể ghi, idempotency/side effect đã được kiểm soát, dashboard phân biệt v1/v2 và có thao tác đưa traffic về v1.

Nếu trong shadow xuất hiện connection wait tăng hoặc cache deserialize error ở v1, dừng mirror và kiểm tra liệu v2 có đang dùng chung dependency. Không chờ đến khi v2 nhận traffic thật mới xử lý tác động đã thấy.

## 13. Checklist trước khi bật shadow và trước khi chuyển serving

### Trước khi bật traffic mirroring

- [ ] Đã xác định mục tiêu, endpoint, method, cohort và tỷ lệ mirror.
- [ ] Đã phân loại side effect và xác nhận v2 không tạo giao dịch production ngoài kế hoạch.
- [ ] Đã tách/giới hạn database, cache, queue và dependency hoặc có cơ chế chặn write được kiểm chứng.
- [ ] Đã mask dữ liệu nhạy cảm và giới hạn quyền truy cập/log retention.
- [ ] Đã đặt rate limit, concurrency, timeout và capacity cho shadow.
- [ ] Đã xác nhận response shadow không được trả về client.
- [ ] Có dashboard theo release, coverage và dependency dùng chung.
- [ ] Có cách tắt mirror nhanh và người chịu trách nhiệm.

### Trước khi chuyển sang phục vụ thật

- [ ] Đủ mẫu và coverage cho route/cohort quan trọng.
- [ ] Không còn critical response mismatch hoặc lỗi nghiệp vụ chưa giải thích.
- [ ] Contract test với client và integration test đã đạt.
- [ ] Data/schema/cache/event compatibility đã được kiểm tra hai chiều cần thiết.
- [ ] Write path, idempotency và side effect đã được thử nghiệm an toàn.
- [ ] Performance và capacity đáp ứng tải dự kiến; dependency có đủ headroom.
- [ ] Dashboard, alert, guardrail và cửa sổ quan sát đã được xác nhận.
- [ ] Có Canary serving nhỏ, người có quyền dừng và runbook rollback đã diễn tập.
- [ ] Rủi ro còn lại và quyết định Go/No-Go đã được ghi nhận.

Traffic mirroring cho phép quan sát phiên bản mới trên bản sao request mà chưa giao response cho người dùng. Giá trị của nó nằm ở khả năng tìm lỗi và khác biệt sớm; giới hạn của nó nằm ở write path, side effect, stateful flow, dữ liệu nhạy cảm, tải dependency và response mà client chưa thực sự nhận. Chỉ chuyển sang serving khi những giới hạn này đã được bù bằng kiểm thử, kiểm soát dữ liệu, quan sát và kế hoạch rollback. Sau đó dùng Canary để xác minh v2 trên traffic thật theo từng bước có giới hạn.
