# Nhận diện ảnh hưởng dùng chung cơ sở dữ liệu, cache hoặc dịch vụ phụ thuộc

## 1. Canary giới hạn traffic, nhưng không tự giới hạn mọi tác động

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách lựa chọn Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này tập trung vào một giới hạn quan trọng của Canary: **chỉ chuyển một phần traffic sang phiên bản mới không có nghĩa chỉ phần traffic đó có thể bị ảnh hưởng**.

Canary thường bắt đầu bằng cách định tuyến một tỷ lệ request hoặc một nhóm người dùng sang v2, trong khi phần còn lại tiếp tục dùng v1. Ví dụ 5% traffic đi tới v2 và 95% tới v1. Cách chia này giới hạn số request được xử lý trực tiếp bởi code mới, nhưng cả hai phiên bản có thể dùng chung database, cache, queue, object storage, identity provider hoặc dịch vụ thanh toán.

Một request v2 có thể ghi dữ liệu mà v1 đọc sau đó. Một worker v2 có thể phát event mà consumer v1 không hiểu. Một migration database có thể khóa bảng được cả hai phiên bản sử dụng. Một cache key mới có thể ghi đè giá trị mà v1 đang đọc. Các tác động này có thể lan tới người dùng đang đi qua v1, dù họ chưa gửi request nào đến v2.

Sau bài học, bạn cần có khả năng:

- Phân biệt phạm vi traffic Canary với phạm vi ảnh hưởng thực tế (blast radius).
- Nhận diện điểm dùng chung giữa v1 và v2 trong database, cache, queue và dịch vụ ngoài.
- Dự đoán cách dữ liệu hoặc side effect từ v2 lan sang request/worker v1.
- Thiết kế giới hạn ghi, namespace, quota, routing và telemetry để giảm rủi ro.
- Đặt điều kiện dừng, rollback và xử lý dữ liệu đã phát sinh trong giai đoạn Canary.

## 2. Ba phạm vi ảnh hưởng cần tách biệt

Khi đánh giá Canary, đừng chỉ hỏi “bao nhiêu phần trăm request đến v2?”. Hãy tách ảnh hưởng thành ba lớp:

1. **Ảnh hưởng ở tầng request:** request được route tới v2 có thể gặp lỗi code, response sai hoặc latency tăng. Đây là lớp mà tỷ lệ traffic Canary mô tả trực tiếp nhất.
2. **Ảnh hưởng ở tầng trạng thái dùng chung:** v2 đọc/ghi database, cache, queue hoặc object mà v1 cũng dùng. Một thay đổi trạng thái có thể ảnh hưởng request của cả hai phiên bản.
3. **Ảnh hưởng ở tầng phụ thuộc và tài nguyên:** v1 và v2 cùng tiêu thụ connection pool, CPU database, quota API ngoài, thread pool, queue throughput hoặc giới hạn cluster. v2 có thể làm dependency quá tải khiến v1 cũng chậm hoặc lỗi.

```mermaid
flowchart TD
    U[Người dùng / client] --> R[Gateway / load balancer]
    R -->|95% ví dụ| V1[Ứng dụng v1]
    R -->|5% ví dụ| V2[Ứng dụng v2]
    V1 --> DB[(Database dùng chung)]
    V2 --> DB
    V1 --> C[(Cache dùng chung)]
    V2 --> C
    V1 --> Q[Queue / event stream]
    V2 --> Q
    V1 --> X[Dịch vụ phụ thuộc]
    V2 --> X
    Q --> W[Worker / consumer]
```

Sơ đồ minh họa các đường giao nhau. Nó không hàm ý mọi hệ thống đều chia sẻ tất cả thành phần hoặc queue luôn phát event cho cả hai consumer. Cần xác minh topology thực tế, cơ chế competing consumer/pub-sub và quyền truy cập của từng phiên bản.

## 3. Vì sao 5% traffic không có nghĩa 5% blast radius?

Tỷ lệ Canary thường là tỷ lệ request được định tuyến trong một cửa sổ thời gian. Blast radius còn phụ thuộc vào dữ liệu mà request thay đổi, số thành phần dùng chung, loại thao tác, số người dùng bị ảnh hưởng gián tiếp và thời gian trước khi phát hiện.

Ví dụ hệ thống đặt hàng có 100.000 request trong một giờ. 5% tương đương 5.000 request đến v2. Nếu 5.000 request này chỉ hiển thị một nhãn mới trong response và không ghi trạng thái dùng chung, phần lớn lỗi có thể giới hạn ở nhóm request đó. Nhưng nếu một request v2 ghi enum `AWAITING_PAYMENT` vào bảng `orders`, v1 có thể đọc hàng nghìn bản ghi mới và lỗi ở những request khác. Phạm vi ảnh hưởng khi đó không còn tỷ lệ thuận với 5% traffic.

Một vài tình huống điển hình:

| Thay đổi của v2 | Ảnh hưởng trực tiếp | Có thể ảnh hưởng v1? | Vì sao |
| --- | --- | --- | --- |
| Response v2 hiển thị sai nhãn, không ghi dữ liệu | Request được route đến v2 | Thường ít, nếu response không được cache/chia sẻ | Lỗi chủ yếu nằm trong đường xử lý v2 |
| v2 ghi enum mới vào bảng dùng chung | Record được v2 cập nhật | Có | v1 có thể đọc record đó và không hiểu enum |
| v2 thay serialization trong cùng cache namespace | Key mà v2 ghi | Có | v1 có thể đọc value mới bằng parser cũ và lỗi |
| v2 chạy migration khóa bảng | Các thao tác DB trong thời gian migration | Có | Query của cả v1 và v2 có thể chờ lock hoặc timeout |
| v2 tăng gấp đôi số lần gọi API thanh toán | Request v2 và quota chung | Có | Dependency dùng chung có thể throttling request v1 |
| v2 phát event schema mới lên topic chung | Consumer nhận event | Có | Consumer v1 có thể từ chối hoặc xử lý sai event mới |

Do đó, không nên tính rủi ro bằng phép nhân đơn giản `5% × tỷ lệ lỗi`. Tỷ lệ traffic chỉ là một yếu tố. Cần đánh giá **đường đi từ request đến trạng thái và dependency dùng chung**.

## 4. Database dùng chung: nơi tác động có thể vượt qua ranh giới traffic

### 4.1. v2 ghi dữ liệu mà v1 không hiểu

Giả sử v1 chỉ hỗ trợ trạng thái đơn hàng `PENDING`, `PAID` và `FAILED`. v2 bổ sung `AWAITING_PAYMENT` và bắt đầu ghi giá trị mới vào bảng `orders`.

```text
Request Canary -> v2 -> UPDATE orders.status = 'AWAITING_PAYMENT'
                                      |
                                      v
                             Database dùng chung
                                      |
Request thông thường -> v1 <- SELECT orders.status
```

Request thứ hai có thể được route tới v1 nhưng đọc record do v2 ghi. Nếu code v1 dùng switch/case không có nhánh fallback, response có thể lỗi, đơn hàng biến mất khỏi màn hình hoặc nghiệp vụ chuyển trạng thái sai. Chỉ 5% request ghi dữ liệu mới vẫn có thể ảnh hưởng những request v1 đọc lại các record đó.

Trước khi mở Canary, kiểm tra cả hai chiều:

- v2 có đọc được record cũ, field null/default và dữ liệu chưa backfill không?
- v1 có đọc được record do v2 ghi, bao gồm enum, trạng thái, constraint và ý nghĩa field không?
- Client cũ có chấp nhận response/API mới không?
- Rollback v2 về v1 có an toàn trên schema và dữ liệu hiện tại không?

### 4.2. Migration có thể tác động mọi phiên bản

Một migration `ALTER TABLE`, tạo index, backfill hoặc thay đổi constraint có thể ảnh hưởng toàn bộ ứng dụng dùng bảng đó. Canary routing không giới hạn tác động của DDL hay lock. Nếu migration giữ lock lâu, cả v1 và v2 có thể tăng latency hoặc timeout. Nếu migration xóa cột cũ, v1 có thể lỗi ngay cả khi 0% traffic mới đến v2.

Ưu tiên quy trình **Expand → Migrate → Contract**:

1. **Expand:** thêm cột/bảng/field theo cách v1 vẫn hoạt động; tránh xóa hoặc đổi ý nghĩa dữ liệu hiện có.
2. **Migrate:** triển khai v2 đọc được cả dạng cũ và mới; backfill theo lô có giới hạn; theo dõi lock, replication lag và lỗi query.
3. **Contract:** chỉ xóa cấu trúc cũ sau khi không còn v1, client cũ, worker hoặc kế hoạch rollback phụ thuộc.

Không gộp migration phá hủy vào cùng một lần Canary nếu chưa có kế hoạch phục hồi được thử nghiệm. Với database lớn, xem xét cách tạo index ít khóa/online phù hợp với hệ quản trị và phiên bản đang dùng.

### 4.3. Dual-write và side effect

Nếu v2 ghi đồng thời trường cũ và trường mới, cần xác định nguồn dữ liệu chuẩn. Trường hợp một lần ghi thành công và lần còn lại thất bại có thể tạo dữ liệu lệch. Cần transaction, outbox, retry idempotent hoặc cơ chế đối soát phù hợp; không giả định hai lệnh ghi riêng luôn thành công cùng nhau.

Với giao dịch thanh toán, gửi email hoặc webhook, request Canary có thể tạo side effect thật. Đưa traffic v2 về 0 không hủy giao dịch đã tạo. Phải ghi nhận idempotency key, transaction ID, event ID và cách đối soát hoặc compensation nếu logic mới có lỗi.

## 5. Cache dùng chung: lỗi format có thể làm hỏng phiên bản cũ

Cache thường bị xem là dữ liệu tạm, nhưng giá trị cache có thể chứa session, giỏ hàng, quyền, trạng thái workflow hoặc object đã serialize. Nếu v1 và v2 dùng chung key nhưng khác format, hai phiên bản có thể phá dữ liệu của nhau.

Ví dụ:

- v1 ghi `cart:123` dưới dạng JSON với `items` là mảng.
- v2 ghi cùng key nhưng đổi `items` thành object chứa `bySku`.
- Request tiếp theo đi đến v1 đọc `cart:123`, parser cũ không hiểu format mới và trả lỗi.

Các cách giảm rủi ro:

- **Version cache key:** dùng namespace như `cart:v1:123` và `cart:v2:123` khi hai format không tương thích.
- **Đọc tương thích:** v2 có thể đọc cả format cũ và mới; v1 không được nhận format mới cho đến khi đã hỗ trợ.
- **Tránh ghi đè key chung:** không thay serializer tại cùng namespace trong lúc hai phiên bản còn hoạt động.
- **Kiểm soát TTL và warm-up:** xác định lúc key hết hạn, cách fallback về database và tải phát sinh khi cache miss tăng.
- **Kiểm tra session/token:** cache session có thể giữ người dùng trên v1 trong khi v2 cập nhật giá trị. Cần đảm bảo hai phiên bản hiểu cùng định dạng hoặc có cơ chế chuyển đổi.

Không xóa toàn bộ cache để “làm sạch” nếu việc đó có thể tạo cache stampede hoặc làm database quá tải. Nếu cần invalidate, thực hiện theo namespace/đợt, đo cache miss và tải backend.

## 6. Dịch vụ phụ thuộc và giới hạn tài nguyên dùng chung

Ngay cả khi database và cache tương thích, v2 vẫn có thể làm v1 lỗi qua dependency hoặc tài nguyên chung.

| Thành phần dùng chung | Cách v2 có thể gây ảnh hưởng | Tín hiệu cần theo dõi | Biện pháp giảm rủi ro |
| --- | --- | --- | --- |
| Database connection pool | Mở nhiều connection hoặc query lâu | Connection active, pool wait, query latency | Giới hạn pool theo version, kiểm soát concurrency |
| API thanh toán/đối tác | Tăng retry hoặc số lần gọi | 429, timeout, quota, lỗi nghiệp vụ | Rate limit, retry có backoff/jitter, idempotency |
| Queue/message broker | Phát event mới hoặc tăng tốc độ publish | Queue lag, consumer error, DLQ | Version schema, topic/consumer riêng, giới hạn producer |
| Object storage | Thay format file hoặc metadata | 4xx/5xx, access denied, object version | Prefix riêng, metadata version, kiểm thử quyền |
| Search index | Thay mapping hoặc document schema | Indexing error, query latency, missing fields | Index version riêng, alias switch, reindex có kế hoạch |
| Identity/session | Đổi token claim hoặc serialization | Login failure, token validation error | Tương thích claim, key rotation có lộ trình |
| CPU/memory/node | v2 tiêu thụ tài nguyên cluster tăng | CPU throttling, OOM, Pending, saturation | Resource requests/limits, quota, capacity headroom |

Ví dụ, v2 gọi API đối tác ba lần thay vì một lần do retry logic mới. Nếu đối tác có quota dùng chung, request v1 cũng có thể nhận HTTP 429. Một Canary chỉ nhận 5% traffic nhưng retry không giới hạn có thể tạo nhiều request ngoài hơn dự kiến.

Với dependency quan trọng, đặt timeout, retry budget, circuit breaker, concurrency limit và rate limit theo service/version nếu hệ thống hỗ trợ. Retry phải có backoff và jitter; không retry vô hạn các thao tác không idempotent.

## 7. Lập bản đồ điểm dùng chung trước khi Canary

Trước release, vẽ đường đi từ client tới mọi thành phần mà v1/v2 sử dụng. Với mỗi thành phần, ghi rõ:

- Dùng chung hay tách riêng?
- Chỉ đọc hay có ghi?
- Phiên bản nào là writer/consumer?
- Dữ liệu hoặc contract có tương thích hai chiều không?
- Tác động có thể lan sang request v1 hoặc tenant khác không?
- Có metric và giới hạn để phát hiện/ngăn tác động không?

Mẫu ma trận:

| Thành phần | v1 | v2 | Dùng chung? | Rủi ro khi overlap | Bằng chứng cần có |
| --- | --- | --- | --- | --- | --- |
| `orders` database | Read/write | Read/write | Có | v1 đọc enum mới | Contract test v1 với record do v2 tạo |
| Redis cart | Serializer cũ | Serializer mới | Có | Deserialize lỗi | Cache key version hoặc test tương thích |
| Payment API | Một call | Retry tối đa ba lần | Có quota | Quá quota, ảnh hưởng cả v1 | Metric 429, retry budget, rate limit |
| Event topic | Consumer v1 | Producer v2 | Có | Consumer không hiểu schema | Schema compatibility, DLQ, queue lag |
| Search index | Mapping v1 | Mapping v2 | Có hoặc tách | Query lỗi hoặc thiếu field | Index version/alias, query test |

Nếu chưa biết một dependency có dùng chung hay không, cần kiểm tra cấu hình runtime, network, IAM, endpoint và telemetry. Không suy ra sự độc lập chỉ vì hai Deployment hoặc hai namespace khác nhau.

## 8. Các mức cô lập để giảm blast radius

Không phải hệ thống nào cũng cần tách hoàn toàn mọi dependency. Có thể chọn mức cô lập phù hợp với loại thay đổi và chi phí vận hành.

### 8.1. Giới hạn cohort và routing

Canary theo tenant, user, region hoặc header giúp giữ nhóm thử nghiệm ổn định. Ví dụ một tenant nội bộ luôn được route tới v2, các tenant còn lại ở v1. Cách này giúp so sánh trải nghiệm và metric theo nhóm, nhưng không cách ly database nếu các tenant dùng chung bảng hoặc tài nguyên.

Đặt giới hạn theo cả tỷ lệ và số lượng tuyệt đối khi phù hợp. Với traffic lớn, 1% có thể là hàng nghìn request mỗi phút. Với traffic nhỏ, 10% có thể không đủ mẫu. Xác định trước số request tối đa, số user/tenant, loại route và thời gian thử nghiệm.

### 8.2. Tách namespace hoặc schema dữ liệu

Có thể tạo cache namespace riêng, topic riêng, search index riêng hoặc schema/database riêng cho v2. Việc tách này giảm một số xung đột format và tác động ghi, nhưng cần quy trình đồng bộ hoặc chuyển đổi dữ liệu nếu v2 phải làm việc với trạng thái production. Tách namespace Kubernetes không tự tạo ranh giới dữ liệu; hai namespace vẫn có thể kết nối cùng database/cache.

### 8.3. Shadow traffic và read-only validation

Shadow traffic gửi bản sao request tới v2 để so sánh response, nhưng không trả response v2 cho người dùng. Chỉ nên dùng với endpoint an toàn, có cách chặn write và side effect. Nếu v2 gửi thanh toán, email hoặc ghi dữ liệu production khi nhận shadow request, có thể tạo giao dịch trùng.

Có thể chạy v2 ở chế độ read-only, dùng database clone hoặc mock dependency để kiểm tra query/response. Cần lưu ý dữ liệu clone phải được bảo vệ và có thể đã cũ; kết quả kiểm tra không chứng minh đầy đủ hành vi trên production data.

### 8.4. Giới hạn tài nguyên và quyền

- Dùng resource requests/limits, quota và autoscaling có kiểm soát cho workload Canary.
- Giới hạn số connection và concurrency của v2 để tránh chiếm hết pool dùng chung.
- Cấp quyền database/API tối thiểu cho v2; tắt quyền migration hoặc quyền ghi không cần thiết trong giai đoạn kiểm tra.
- Dùng rate limit và retry budget riêng nếu gateway/service mesh hỗ trợ.
- Tách worker hoặc consumer group khi cần kiểm thử schema mới; tránh hai phiên bản cùng xử lý một message nếu semantics không hỗ trợ.

### 8.5. Tách write khỏi read khi cần

Một phương án là cho Canary đọc dữ liệu thật nhưng chưa ghi trạng thái nghiệp vụ, hoặc ghi vào vùng dữ liệu thử nghiệm riêng. Khi cho phép write thật, cần có idempotency, giới hạn cohort, audit và cách reconcile. Không dùng dual-write tùy tiện giữa schema cũ/mới vì có thể tạo dữ liệu lệch.

## 9. Thiết kế Canary theo từng giai đoạn

Canary tốt cần có các bước tăng mức tiếp xúc, thời gian quan sát và điều kiện dừng rõ ràng. Các tỷ lệ sau chỉ là ví dụ; chọn theo traffic, rủi ro và khả năng thu thập mẫu.

| Giai đoạn | Ví dụ traffic v2 | Việc cần xác nhận trước khi tăng |
| --- | ---: | --- |
| Internal | Nhóm nhân viên/tenant thử nghiệm | Smoke test, auth, log, write path an toàn |
| Canary nhỏ | 1% | 5xx, latency, lỗi nghiệp vụ, DB/cache/queue không có dấu hiệu xấu |
| Mở rộng 1 | 5% | Có đủ request; không có lỗi dữ liệu lan sang v1 |
| Mở rộng 2 | 20% | Dependency và capacity ổn định; retry/connection trong ngân sách |
| Mở rộng 3 | 50% | Kết quả theo cohort tương đương baseline; rollback vẫn khả thi |
| Hoàn tất | 100% | Đã qua cửa sổ quan sát; kế hoạch kết thúc overlap và contract được duyệt |

Mỗi giai đoạn cần ghi lại thời gian bắt đầu/kết thúc, số request, số user/tenant, tỷ lệ thực tế, metric theo version và quyết định của release owner. Không tăng tỷ lệ chỉ vì đã hết một khoảng thời gian cố định nếu lượng mẫu chưa đủ hoặc tác vụ nền chưa hoàn tất.

## 10. Routing Canary trên Kubernetes

Kubernetes Deployment quản lý replica và Service chọn endpoint phù hợp. Service thông thường không cung cấp weighted HTTP routing tổng quát giữa hai Deployment. Để chia traffic theo phần trăm hoặc cohort, cần Gateway API implementation, Ingress controller, service mesh hoặc cloud load balancer có hỗ trợ.

Ví dụ khái niệm với Gateway API `HTTPRoute`, khi cluster đã cài Gateway API và Gateway controller hỗ trợ weighted backend:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-canary
  namespace: demo
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - checkout.example.com
  rules:
    - backendRefs:
        - name: checkout-v1
          port: 80
          weight: 95
        - name: checkout-v2
          port: 80
          weight: 5
```

Đây là ví dụ cấu hình routing, không phải manifest hoàn chỉnh cho mọi cluster. Cần xác minh Gateway/HTTPRoute đã được cài, parent Gateway tồn tại, hai Service có endpoint Ready, listener cho phép route và controller thực thi trọng số như mong đợi. Trọng số là tỷ lệ phân phối theo cơ chế của implementation; số request thực tế có thể dao động do lưu lượng nhỏ, retry, connection reuse, session affinity hoặc thuật toán cân bằng tải.

Trước khi tăng tỷ lệ, đo request thực tế theo release. Nếu cần Canary theo tenant, cấu hình match/header hoặc cơ chế cohort phù hợp và kiểm tra người dùng có bị đổi nhóm giữa các request hay không.

## 11. Quan sát: theo dõi cả v2 lẫn tác động lên v1

Canary không chỉ cần dashboard của bản mới. Cần so sánh v1 và v2, đồng thời theo dõi dependency dùng chung để phát hiện tác động lan truyền.

| Nhóm tín hiệu | Metric/log cần quan sát | Dấu hiệu cần chú ý |
| --- | --- | --- |
| Routing | Request count, tỷ lệ thực tế theo version/cohort/route | Traffic v2 khác xa trọng số hoặc cohort không ổn định |
| Ứng dụng v2 | 5xx, timeout, latency p95/p99, crash/restart | Lỗi mới hoặc độ trễ tăng so với baseline |
| Ứng dụng v1 | Cùng metric như v2, phân tách theo release | v1 lỗi sau khi v2 ghi dữ liệu hoặc chiếm dependency |
| Database | Connection pool, query latency, lock wait, deadlock, CPU, storage | v1 và v2 cùng chậm, lock hoặc connection tăng |
| Cache | Hit/miss, eviction, deserialize error, key version | Cache miss tăng đột ngột, parser cũ lỗi |
| Queue/event | Publish rate, consumer lag, retry, DLQ, schema error | Consumer v1 từ chối event v2 hoặc backlog tăng |
| Dependency ngoài | 429, timeout, quota, circuit breaker, retry count | v2 gây throttling tác động lên v1 |
| Nghiệp vụ | Thanh toán thành công, tạo đơn đúng, duplicate, refund, đối soát | HTTP 2xx nhưng trạng thái nghiệp vụ sai |

Gắn `release`, `version`, `route`, `tenant/cohort` vào metric/log/trace theo chính sách cardinality của hệ thống. Không thêm user ID hoặc giá trị nhạy cảm tùy tiện làm label metric. Với tenant-level diagnosis, dùng trace/log có kiểm soát và chính sách bảo vệ dữ liệu.

Đặt điều kiện dừng trước release. Ví dụ:

- Tỷ lệ lỗi 5xx của v2 tăng vượt ngưỡng đã thống nhất.
- Tỷ lệ lỗi của v1 tăng sau khi v2 bắt đầu ghi trạng thái mới.
- Query latency, lock wait hoặc connection pool vượt ngưỡng an toàn.
- Cache deserialize error, cache miss hoặc eviction tăng bất thường.
- Queue lag, dead-letter hoặc consumer error tăng liên tục.
- Tỷ lệ thanh toán/đơn hàng thành công giảm hoặc phát sinh duplicate.

Ngưỡng phải dựa trên baseline, SLO, lượng request và độ trễ của nghiệp vụ. Không sử dụng một ngưỡng 5xx hoặc p95 chung cho mọi dịch vụ.

## 12. Khi cần dừng Canary: xử lý theo loại ảnh hưởng

Khi có dấu hiệu bất thường, phân loại vấn đề trước khi chọn hành động:

| Loại vấn đề | Hành động tức thời | Kiểm tra tiếp theo |
| --- | --- | --- |
| Lỗi chỉ nằm trong request v2, không có side effect | Đưa traffic v2 về 0 hoặc pause rollout | Log/trace, config, image và metric v2 |
| v2 ghi dữ liệu v1 không đọc được | Dừng write/traffic v2; xác định record đã thay đổi | Tương thích v1, dữ liệu bị ảnh hưởng, cách sửa hoặc migrate ngược |
| Cache format xung đột | Ngừng ghi key format mới; giữ dữ liệu để điều tra | Namespace, serializer, TTL và fallback về nguồn chuẩn |
| Dependency dùng chung quá tải | Giảm concurrency/retry hoặc traffic v2; bảo vệ v1 | Quota, pool, timeout, circuit breaker và tải nền |
| Event consumer lỗi | Tạm dừng producer hoặc route event phù hợp; bảo toàn message | Schema, DLQ, thứ tự và khả năng replay idempotent |
| Migration/lock gây ảnh hưởng toàn hệ thống | Dừng bước migration tiếp theo nếu an toàn; theo runbook DB | Transaction, lock owner, trạng thái DDL và kế hoạch phục hồi |

Đưa traffic v2 về 0 chỉ ngăn request mới đi vào v2 theo routing. Nó không tự hoàn tác record đã ghi, event đã publish, cache đã thay đổi, job đã chạy hoặc giao dịch đã gọi dịch vụ ngoài. Sau khi dừng traffic, vẫn phải xác định và xử lý các side effect còn tồn tại.

## 13. Rollback Canary khi có dữ liệu dùng chung

Một rollback hoàn chỉnh có ít nhất hai phần:

**Khôi phục luồng request:** đưa tỷ lệ v2 về 0, loại cohort Canary hoặc chuyển route về v1; pause rollout nếu workload đang cập nhật. Xác minh request mới thực sự không còn tới v2 và các endpoint v1 đủ capacity.

**Khôi phục trạng thái và side effect:** xác định record do v2 ghi, migration đã chạy, cache key đã thay, event đã phát, queue backlog, job đã xử lý và giao dịch ngoài đã tạo. Chọn cách giữ, sửa, đối soát hoặc compensation theo quy tắc nghiệp vụ.

Quy trình tham khảo:

1. **Ngừng mở rộng:** đưa traffic v2 về 0 hoặc nhóm an toàn; dừng producer/worker v2 nếu chúng tiếp tục tạo tác động.
2. **Giữ bằng chứng:** lưu release ID, thời gian, route config, trace, migration version, event ID và các metric liên quan.
3. **Xác định phạm vi dữ liệu:** truy vấn record/event/cache bị ảnh hưởng theo mốc thời gian và release marker; tránh sửa dữ liệu đại trà khi chưa hiểu quan hệ.
4. **Kiểm tra khả năng chạy v1:** xác nhận v1 hiểu schema và mọi giá trị mà v2 đã ghi.
5. **Phục hồi có kiểm soát:** forward-fix, chuyển đổi dữ liệu, xóa cache theo namespace, replay event idempotent hoặc compensation giao dịch nếu cần.
6. **Khôi phục traffic:** chỉ mở lại v1 khi dependency ổn định và các invariant nghiệp vụ đạt.
7. **Theo dõi sau rollback:** kiểm tra lỗi v1/v2, DB, cache, queue và các tác vụ phát sinh trễ.

Không rollback database bằng cách restore snapshot cũ một cách máy móc nếu điều đó làm mất giao dịch hợp lệ phát sinh sau snapshot. Với dữ liệu quan trọng, ưu tiên giữ dữ liệu và sửa code/format theo kế hoạch đã phê duyệt.

## 14. Bài thực hành: Canary 5% cho dịch vụ checkout

Một dịch vụ `checkout` có hai Deployment v1 và v2. Gateway chia 95% request đến v1 và 5% đến v2. Hai phiên bản cùng sử dụng PostgreSQL, Redis và queue `orders`. v2 có ba thay đổi:

1. Ghi thêm enum `AWAITING_PAYMENT` vào bảng đơn hàng.
2. Đổi format cache giỏ hàng nhưng vẫn dùng prefix `cart:`.
3. Gọi payment provider với retry tối đa ba lần khi timeout.

Sau 10 phút, dashboard cho thấy 5xx của v2 vẫn thấp, nhưng 5xx của v1 tăng, cache deserialize error tăng và payment provider trả 429 nhiều hơn.

Hãy trả lời:

1. Vì sao chỉ nhìn 5xx của v2 sẽ bỏ sót mức độ sự cố?
2. Request v1 có thể bị ảnh hưởng bởi enum mới qua đường đi nào?
3. Cùng cache prefix tạo rủi ro gì khi hai serializer khác nhau?
4. Vì sao retry của v2 có thể khiến request v1 bị throttling?
5. Bạn sẽ dừng Canary theo thứ tự nào để giảm tác động?
6. Làm thế nào xác định các đơn đã được ghi `AWAITING_PAYMENT` và kiểm tra v1 có xử lý được không?
7. Cần thay đổi gì trước khi thử lại: schema, cache namespace, retry budget, dashboard và ngưỡng dừng?

### Hướng phân tích tham khảo

5% chỉ mô tả tỷ lệ request đi vào v2. v2 ghi enum mới vào database chung; request v1 đọc những record đó có thể lỗi. v2 cũng ghi format cache mới vào cùng prefix, khiến v1 deserialize thất bại. Retry ba lần làm số request tới payment provider tăng lên; quota chung bị tiêu thụ và provider trả 429 cho cả hai phiên bản.

Hành động ban đầu là đưa traffic v2 về 0 hoặc giảm ngay cohort Canary, đồng thời dừng worker/producer v2 nếu có. Giới hạn retry/concurrency để bảo vệ payment provider. Sau đó truy vấn các record đã được v2 thay đổi, kiểm thử binary v1 trên các record đó và xác định có thể giữ dữ liệu hay cần chuyển đổi. Không xóa cache toàn bộ; tách namespace hoặc invalidate theo version sau khi đánh giá tải database. Điều chỉnh v2 để dùng cache key versioned, giữ enum tương thích hoặc không ghi giá trị mới cho đến khi v1 hỗ trợ, và áp dụng retry budget có backoff/jitter. Thêm dashboard theo version cho cả v1/v2 cùng metric database, cache và provider.

Chỉ mở lại Canary khi test chứng minh v1/v2 tương thích với trạng thái dùng chung, dependency đã ổn định và điều kiện dừng được cấu hình trước. Nếu chưa thể chứng minh v1 đọc dữ liệu mới, cần sửa tương thích trước khi chuyển traffic trở lại.

## 15. Checklist trước khi mở Canary

- [ ] Đã xác định tỷ lệ/cohort và biết routing thực tế hoạt động thế nào.
- [ ] Đã vẽ các đường giao nhau giữa v1/v2 và database, cache, queue, object storage cùng dependency ngoài.
- [ ] Đã kiểm tra v1 đọc dữ liệu do v2 ghi và v2 đọc dữ liệu cũ.
- [ ] Migration không phá vỡ phiên bản đang phục vụ; bước Contract được trì hoãn đúng thời điểm.
- [ ] Cache key/serializer tương thích hoặc được version hóa; đã có kế hoạch warm-up/invalidation.
- [ ] Event schema, producer/consumer, retry, DLQ và idempotency đã được kiểm tra.
- [ ] Dependency dùng chung có quota, timeout, retry budget, concurrency limit và circuit breaker phù hợp.
- [ ] Có dashboard theo release cho cả v1/v2 và metric của dependency dùng chung.
- [ ] Đã đặt ngưỡng dừng, cửa sổ quan sát, lượng mẫu và người có quyền dừng.
- [ ] Có cách đưa traffic v2 về 0 và dừng các worker/side effect cần thiết.
- [ ] Có kế hoạch xử lý record, cache, event và giao dịch đã phát sinh nếu rollback.
- [ ] Đã thử rollback trong môi trường phù hợp và lưu bằng chứng.

Canary giảm mức tiếp xúc trực tiếp với code mới bằng cách giới hạn traffic hoặc cohort. Mức ảnh hưởng thực tế còn phụ thuộc dữ liệu và tài nguyên mà các phiên bản cùng chia sẻ. Trước khi mở rộng Canary, hãy kiểm tra v2 có thể làm thay đổi trạng thái mà v1 đọc, làm quá tải dependency mà v1 cần hoặc phát sinh side effect vượt khỏi nhóm thử nghiệm hay không. Chỉ khi các đường giao nhau được hiểu, quan sát và kiểm soát, tỷ lệ Canary mới trở thành một giới hạn rủi ro có ý nghĩa.
