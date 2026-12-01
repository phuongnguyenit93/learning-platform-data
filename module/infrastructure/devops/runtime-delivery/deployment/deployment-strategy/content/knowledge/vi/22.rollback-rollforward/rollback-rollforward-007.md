# Xử lý quay lui chỉ một phần trong hệ thống nhiều dịch vụ hoặc nhiều vùng

Trong một hệ thống phân tán, một release thường cập nhật nhiều service, worker, gateway và database theo các thời điểm khác nhau. Khi phát hiện lỗi, đưa toàn bộ hệ thống về cùng một phiên bản cũ có thể không khả thi: một số service đã ghi dữ liệu theo schema mới, một region đã xử lý giao dịch, consumer đã nhận event mới, hoặc một dependency khác vẫn cần API vừa được nâng cấp. Vì vậy, đội vận hành đôi khi phải **quay lui một phần** — chỉ đưa một service, một nhóm workload hoặc một region về trạng thái trước, trong khi phần còn lại tiếp tục chạy.

Bài học này thuộc chương **Rollback và Roll-forward** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Nội dung hướng dẫn nhận diện phạm vi rollback trong hệ thống nhiều dịch vụ/nhiều vùng, phân tích phụ thuộc và version skew, bảo đảm tương thích API/schema/event, kiểm soát traffic và state, lựa chọn rollback hay roll-forward, cùng điều phối khôi phục theo thứ tự có thể kiểm chứng.

## 1. Vì sao rollback một phần thường cần thiết?

Một release phân tán hiếm khi là một thao tác nguyên tử. Ví dụ, một thay đổi checkout có thể bao gồm:

- API Gateway thay route hoặc header.
- checkout-api thay đổi logic tạo đơn.
- pricing-service thay đổi cách tính thuế.
- inventory-service thay đổi event reservation.
- payment-worker thay đổi cách gọi payment provider.
- Database migration thêm schema và backfill.
- Một số region được rollout trước các region khác.

Nếu lỗi xuất hiện ở payment-worker nhưng các service còn lại hoạt động bình thường, có thể chỉ cần dừng candidate worker hoặc chuyển traffic của payment sang phiên bản ổn định. Rollback toàn bộ sẽ tạo thêm thay đổi không cần thiết và có thể làm tăng rủi ro.

Các tình huống thường dẫn tới partial rollback:

- Một microservice có error rate hoặc latency tăng sau deploy.
- Canary candidate lỗi nhưng stable version vẫn phục vụ tốt.
- Một region gặp sự cố về network, dependency hoặc cấu hình.
- Một consumer mới không đọc được event do producer đã phát schema mới.
- Một service mới ghi dữ liệu mà phiên bản cũ không còn đọc được.
- Gateway route sai tới một backend hoặc region cụ thể.
- Một nhóm tenant/cohort bị ảnh hưởng trong khi phần còn lại ổn định.
- Rollout nhiều cluster tiến độ khác nhau và cần dừng ở một số cluster.

Partial rollback giảm phạm vi thay đổi, nhưng làm tăng khả năng nhiều phiên bản cùng tồn tại. Vì vậy, điều kiện tiên quyết là hiểu rõ dependency, contract và trạng thái dữ liệu.

## 2. Phân biệt rollback toàn phần và rollback một phần

| Phạm vi | Nội dung | Ví dụ |
| --- | --- | --- |
| Artifact rollback | Đưa một workload về image/package trước | checkout-api v2 về v1 |
| Service rollback | Đưa một service cùng config về release ổn định | pricing-service candidate về stable |
| Component rollback | Chỉ rollback worker, gateway route hoặc một thành phần | payment-consumer v4 về v3 |
| Region rollback | Chuyển một region về phiên bản/đường phục vụ ổn định | Region B route về backend cũ |
| Cohort rollback | Chuyển một tenant/client group khỏi candidate | Chỉ tenant enterprise dùng stable |
| Traffic rollback | Đổi routing weight/selector về backend cũ | Canary 20% về 0% |
| Data recovery | Khôi phục hoặc sửa state đã thay đổi | PITR, compensating migration hoặc roll-forward |
| System-wide rollback | Phối hợp đưa nhiều thành phần về release trước | Toàn bộ stack quay về một release tương thích |

Những phạm vi này có thể kết hợp. Ví dụ, rollback traffic của một region về backend cũ nhưng vẫn giữ database schema mới vì schema đã được mở rộng và tương thích với cả hai phiên bản.

**Rollback một phần không đồng nghĩa chỉ chạy lệnh undo cho một Deployment.** Cần xem request, event, dữ liệu và các side effect đã đi qua thành phần đó như thế nào.

## 3. Hệ thống nhiều dịch vụ và version skew

Version skew là trạng thái các thành phần giao tiếp với nhau nhưng đang chạy các phiên bản khác nhau. Nó xuất hiện tự nhiên trong Rolling Update, Canary, Blue-Green, multi-cluster và multi-region deployment.

Ví dụ:

~~~text
                    Global Traffic Manager
                             |
                 +-----------+-----------+
                 |                       |
                 v                       v
             Region A                 Region B
             Gateway v3              Gateway v2
                 |                       |
          +------+-----+           +-----+------+
          |            |           |            |
          v            v           v            v
       Orders v3   Pricing v2   Orders v2   Pricing v2
          |            |           |            |
          +------+-----+           +-----+------+
                 |                       |
                 +------ Shared data ----+
                             |
                         Events/DB
~~~

Sơ đồ chỉ minh họa một topology có các version khác nhau; kiến trúc thật có thể dùng database riêng theo region, replication hoặc event backbone khác nhau. Điều quan trọng là các phiên bản có thể cùng tồn tại và phải hiểu contract mà chúng trao đổi.

### Các chiều tương thích cần kiểm tra

- Client cũ gọi gateway mới và ngược lại.
- Gateway cũ route tới service mới và gateway mới route tới service cũ.
- Service A phiên bản mới gọi Service B phiên bản cũ.
- Service A phiên bản cũ nhận response/event từ Service B phiên bản mới.
- Worker cũ xử lý message được producer mới phát.
- Worker mới xử lý message đang tồn tại từ trước release.
- Region cũ đọc dữ liệu do region mới ghi.
- Region mới nhận event được phát từ region cũ.

Không giả định version N và N-1 luôn tương thích. Cần có contract policy và compatibility matrix cho từng dependency quan trọng.

## 4. Dependency graph trước khi rollback

Trước khi quyết định rollback một service, lập dependency graph để biết thành phần nào gọi nó, nó gọi thành phần nào và state nào được chia sẻ.

Ví dụ checkout:

~~~text
Web / Mobile
     |
     v
API Gateway
     |
     v
Checkout API -------> Pricing Service
     |                       |
     v                       v
Orders DB                Tax Rules
     |
     +-------> Inventory Service
     |
     +-------> Payment Worker -------> Payment Provider
     |
     +-------> Order Events ---------> Notification Worker
~~~

Khi rollback Checkout API, cần biết:

- Gateway có route được tới phiên bản checkout cũ không?
- Checkout cũ có gọi được pricing/inventory/payment API hiện tại không?
- Schema Orders DB có còn tương thích với code cũ không?
- Event đã phát từ checkout mới có được consumer cũ hiểu không?
- Payment worker đã thực hiện side effect nào?
- Các request đang chạy hoặc transaction chưa commit được xử lý thế nào?

### Bảng dependency tối thiểu

| Thành phần | Vai trò | Version hiện tại | Contract phụ thuộc | Có thể rollback độc lập? |
| --- | --- | --- | --- | --- |
| API Gateway | Entry point/routing | v3 | Route, header, auth, timeout | Có điều kiện |
| Checkout API | Điều phối tạo đơn | v2 | Pricing, inventory, orders schema | Có điều kiện |
| Pricing Service | Tính giá/thuế | v2 | Request/response pricing | Phụ thuộc consumer |
| Payment Worker | Gọi payment provider | v4 | Payment API, event schema | Có điều kiện |
| Orders DB | State đơn hàng | Schema v7 | Data model | Không phải artifact |
| Event consumer | Xử lý order event | v3 | Event schema/version | Có điều kiện |

Điền rõ owner, endpoint, schema/event version, state được chia sẻ và recovery path. Nếu không biết consumer nào đang dùng contract cũ, việc rollback có thể làm hỏng các caller chưa được kiểm kê.

## 5. Xác định blast radius và phạm vi rollback nhỏ nhất

Blast radius là phạm vi người dùng, dữ liệu, service hoặc region bị ảnh hưởng. Partial rollback nên giảm blast radius mà không tạo trạng thái không tương thích.

Đánh giá:

1. Lỗi chỉ xảy ra ở một Pod, một release, một service, một region hay toàn hệ thống?
2. Lỗi tác động tới request nào, tenant nào và workflow nào?
3. Candidate có ghi dữ liệu hoặc phát event không?
4. Thành phần nào đang gọi candidate?
5. Có backend ổn định đủ capacity để nhận lại traffic không?
6. Việc chuyển traffic có làm tăng tải đột ngột lên stable không?
7. Các region khác có đang phụ thuộc vào dữ liệu/contract của region lỗi không?
8. Có cần dừng side effect mới trước khi rollback không?

### Ví dụ chọn phạm vi

| Triệu chứng | Phạm vi có thể phù hợp | Kiểm tra bắt buộc |
| --- | --- | --- |
| Một Pod bị lỗi do node | Reschedule Pod/replace replica | Xác minh lỗi không nằm ở release/config chung |
| Candidate checkout gây 5xx | Traffic rollback candidate checkout | Schema/API state vẫn tương thích với stable |
| Payment worker mới gửi giao dịch sai | Dừng worker candidate và side effect mới | Tra soát payment đã gửi, in-flight và idempotency |
| Một region có latency cao do dependency cục bộ | Route traffic vùng đó sang region khỏe | Capacity, data residency, replication lag và session |
| Một tenant gặp bug do config | Rollback config/cohort riêng | Không ảnh hưởng tenant khác và config có thể phục hồi |
| Event schema mới không tương thích consumer cũ | Pause producer/consumer hoặc roll-forward adapter | Event đã publish, backlog và replay policy |

Không nên rollback rộng hơn phạm vi cần thiết nếu điều đó làm tăng số thành phần thay đổi. Nhưng nếu lỗi đã lan qua shared data/event, phạm vi phục hồi có thể phải rộng hơn service ban đầu.

## 6. Tương thích API trong thời gian rollback một phần

Trong thời gian version skew, API contract phải cho phép các phiên bản còn hoạt động giao tiếp an toàn.

Các thực hành:

- Thay đổi additive trước khi loại bỏ field cũ.
- Duy trì endpoint/version cũ trong rollback window.
- Client xử lý field tùy chọn và enum chưa biết.
- Không thay đổi semantics của field mà vẫn giữ nguyên tên.
- Giữ status code/error code và retry semantics ổn định.
- Gateway route theo contract rõ ràng, không đoán version từ thông tin thiếu.
- Ghi API version, client version, backend release vào telemetry.

Ví dụ service v2 thêm response field:

~~~json
{
  "order_id": "ord_123",
  "status": "confirmed",
  "delivery_window": {
    "start": "2026-12-01T09:00:00Z",
    "end": "2026-12-01T12:00:00Z"
  }
}
~~~

Nếu service v1 consumer không chấp nhận field lạ, thêm field cũng có thể phá vỡ tương thích. Cần test consumer thực tế và parser behavior thay vì mặc định mọi client bỏ qua field chưa biết.

### Gateway có thể giúp nhưng không thay thế contract

Gateway có thể route theo path/header, áp dụng adapter đơn giản hoặc chuyển đổi format đã định nghĩa. Tuy nhiên, gateway không nên tự suy luận semantics nghiệp vụ, tự tạo giá trị thiếu hoặc che giấu lỗi từ backend. Adapter phải có owner, version, metric và thời hạn loại bỏ.

## 7. Database schema và dữ liệu dùng chung

Database là một trong những lý do khiến rollback service độc lập trở nên khó. Nhiều service/region có thể dùng chung schema hoặc đọc dữ liệu được release mới tạo.

Trước khi rollback code, xác nhận:

- Schema hiện tại có còn hỗ trợ phiên bản cũ?
- Migration đã thêm cột/bảng hay đã xóa/đổi cấu trúc?
- Candidate đã ghi giá trị mới, enum mới hoặc format mới chưa?
- Region/service khác có đọc các giá trị đó không?
- Có dữ liệu bị chuyển đổi mất thông tin không?
- Có side effect hoặc transaction nào đã commit?
- Cần roll-forward hay compensating migration thay vì rollback schema?

### Expand–migrate–contract

Để hỗ trợ rollback một phần:

1. **Expand:** thêm schema mới nhưng giữ cấu trúc cũ.
2. **Migrate:** code mới đọc/ghi tương thích, backfill có checkpoint và theo dõi consumer.
3. **Contract:** chỉ xóa cấu trúc cũ sau khi không còn phiên bản/region nào cần và hết rollback window.

Không chạy contract migration cùng lúc với lần promote đầu tiên nếu cần khả năng quay lại service cũ. Việc giữ schema tương thích không có nghĩa phải dual-write vô thời hạn; cần nguồn dữ liệu chuẩn, metric mismatch và kế hoạch kết thúc rõ.

### Ví dụ

Nếu checkout v2 thêm cột delivery_address nhưng vẫn giữ shipping_address, có thể đưa một region về checkout v1 nếu code cũ tiếp tục đọc cột cũ và dữ liệu mới không làm sai nghiệp vụ. Nếu v2 đã xóa cột cũ hoặc ghi giá trị mới mà v1 không hiểu, rollback artifact có thể không an toàn.

## 8. Event và message khi chỉ rollback một consumer hoặc producer

Trong hệ thống event-driven, rollback producer không thu hồi message đã publish; rollback consumer không hoàn tác side effect đã thực hiện.

Ví dụ:

1. Orders v3 phát event OrderCreatedV3.
2. Payment worker v4 đã nhận một phần event.
3. Notification worker v3 chỉ hiểu schema cũ.
4. Nhóm rollback Orders về v2.

Queue vẫn có thể chứa event v3. Consumer cũ có thể tiếp tục lỗi nếu không hiểu payload. Cần xem:

- Schema version và event ID.
- Producer version đã phát event.
- Consumer group/offset hoặc ack state.
- Message đã xử lý hay mới nhận/in-flight.
- Side effect đã thực hiện.
- DLQ, retry và replay policy.
- Consumer cũ có thể bỏ qua field mới hay cần adapter/roll-forward?

### Chiến lược an toàn

- Giữ event schema tương thích ngược trong cửa sổ hỗ trợ.
- Deploy consumer hiểu cả schema cũ và mới trước khi producer phát schema mới.
- Version hóa event và dùng schema registry/contract tests khi phù hợp.
- Dùng idempotency/deduplication để replay không tạo side effect trùng.
- Có thể pause consumer hoặc quarantine message khi payload lỗi.
- Chỉ replay theo batch sau khi sửa consumer và xác minh nghiệp vụ.

Không xóa queue hoặc reset offset tùy tiện để “quay lại”. Việc này có thể làm mất công việc hoặc xử lý lại giao dịch đã hoàn tất.

## 9. Tác động của partial rollback tới giao dịch phân tán

Một workflow có thể đi qua nhiều service và region. Không có một transaction ACID duy nhất bao phủ toàn bộ side effect. Vì vậy, rollback service chỉ thay đổi code path tương lai; nó không tự đảo trạng thái của workflow đã tiến triển.

Ví dụ một order flow:

~~~text
Create Order
    |
    v
Reserve Inventory
    |
    v
Authorize Payment
    |
    v
Confirm Order
    |
    v
Send Notification
~~~

Nếu lỗi xảy ra sau bước authorize payment nhưng trước confirm order, rollback checkout không tự giải phóng inventory hoặc hủy authorization. Cần workflow state machine, idempotency và compensating action.

### Saga và compensation

Saga chia workflow thành các bước có hành động bù tương ứng:

| Bước đã thực hiện | Hành động bù có thể có | Giới hạn |
| --- | --- | --- |
| Reserve inventory | Release reservation | Có thể hết hạn hoặc hàng đã được xử lý tiếp |
| Authorize payment | Void authorization | Phụ thuộc provider và trạng thái giao dịch |
| Capture payment | Refund | Không xóa lịch sử charge; có thể phát sinh phí/thời gian |
| Create shipment | Cancel shipment | Có thể không hủy được khi hàng đã giao |
| Send email | Không thể thu hồi email | Có thể gửi thông báo đính chính |

Compensation là một giao dịch nghiệp vụ mới, không phải undo vật lý. Chỉ thực hiện dựa trên trạng thái thực tế và quy tắc nghiệp vụ; không tự động refund/cancel mọi giao dịch chỉ vì service rollback.

## 10. Rollback một region trong hệ thống multi-region

Multi-region có thể dùng active-active, active-passive, home-region theo tenant hoặc mô hình độc lập từng vùng. Cách rollback phụ thuộc routing và dữ liệu.

Các câu hỏi trước khi chuyển traffic khỏi region:

- Region đó có đang ghi dữ liệu authoritative không?
- Replication lag và consistency hiện tại là bao nhiêu?
- Region còn lại có đủ capacity nhận thêm traffic không?
- Session, token, cache và sticky routing có phụ thuộc region không?
- Có yêu cầu data residency hoặc locality không?
- Background job/consumer có đang chạy đồng thời ở nhiều region không?
- DNS/global load balancer có thời gian hội tụ bao lâu?
- Có nguy cơ split-brain hoặc hai region cùng nhận quyền ghi không?

### Active-passive

Trong active-passive, region chính phục vụ traffic và region dự phòng nhận replication/standby. Rollback workload ở region chính có thể đơn giản hơn nếu vẫn giữ nguyên database authority. Nhưng nếu cần failover traffic sang passive, phải xác nhận dữ liệu đã replicate tới mốc cần thiết và promotion database được điều phối đúng.

### Active-active

Trong active-active, nhiều region cùng nhận traffic và có thể ghi dữ liệu. Đưa một region về version cũ có thể tạo version skew với các region còn lại. Cần bảo đảm API/event/schema tương thích, conflict resolution và idempotency. Nếu region lỗi vẫn phát event hoặc ghi dữ liệu sai, có thể cần isolate writer trước khi đổi route.

### Home-region / tenant affinity

Nếu mỗi tenant có home region, có thể rollback service trong region đó hoặc chuyển tenant sang region khác. Nhưng việc chuyển tenant cần xét dữ liệu, session, key, encryption, job và quyền ghi; không chỉ đổi DNS.

## 11. Điều phối traffic khi rollback một phần

Routing là cách phổ biến để giới hạn candidate hoặc region bị lỗi. Tuy nhiên, cần xác định chính xác lớp điều khiển traffic.

| Cơ chế | Phạm vi | Điểm cần xác minh |
| --- | --- | --- |
| Kubernetes Service selector | Pod trong một cluster | Label/endpoint và readiness |
| Ingress/Gateway route | Host/path/header/backend | Route accepted, backend health và cache |
| Service mesh | Service-to-service, subset/weight | Destination rule, retry, timeout, mTLS và endpoint |
| Regional load balancer | Backend/zone/region | Health, weight và connection drain |
| Global traffic manager/DNS | Region hoặc origin | TTL, propagation, health policy và client cache |
| Feature flag/cohort routing | Tenant/client/feature | Flag consistency, fallback và audit |

### Trình tự route rollback

1. Xác định traffic đang đi tới candidate nào và tỷ lệ thực tế.
2. Dừng tăng traffic và freeze rollout.
3. Xác nhận stable backend healthy, đủ capacity và tương thích state.
4. Chuyển traffic theo từng bước hoặc đưa candidate về 0% tùy severity.
5. Theo dõi route convergence, in-flight request và error/latency.
6. Giữ candidate isolated để điều tra, tránh xóa trước khi thu thập bằng chứng.
7. Đối soát request đã vào candidate nhưng chưa hoàn tất.

Không giả định thay đổi DNS hoặc load balancer có hiệu lực tức thì. Keep-alive, connection pooling, DNS cache và session affinity có thể giữ request ở backend cũ một thời gian.

## 12. Thứ tự rollback trong dependency graph

Không có thứ tự duy nhất cho mọi hệ thống. Tuy nhiên, một nguyên tắc hữu ích là **ngăn tác động sai tiếp tục trước, sau đó đưa traffic về đường tương thích, cuối cùng mới thay artifact/state**.

Một trình tự tham khảo:

1. Pause promotion và chặn rollout tiếp theo.
2. Disable feature hoặc dừng producer tạo dữ liệu/event mới nếu đó là nguồn gây lỗi.
3. Pause consumer/worker có nguy cơ tạo side effect sai; giữ message an toàn.
4. Xác minh backend stable và dependency còn capacity.
5. Chuyển traffic/route khỏi candidate hoặc region lỗi.
6. Rollback service độc lập nếu state và contract cho phép.
7. Xử lý message, in-flight transaction và workflow đã bắt đầu.
8. Đánh giá data repair, compensation hoặc roll-forward.
9. Reconcile các region/service và mở lại traffic theo chặng.
10. Xác nhận SLO và business invariants trước khi đóng incident.

Trong một số tình huống, phải rollback consumer trước producer; trong tình huống khác, phải dừng producer trước để ngăn thêm event không tương thích. Quyết định dựa trên dependency graph, queue state và side effect. Không áp dụng trình tự máy móc.

## 13. Chọn rollback hay roll-forward cho một phần hệ thống

| Điều kiện | Partial rollback phù hợp khi | Roll-forward thường phù hợp khi |
| --- | --- | --- |
| Artifact | Phiên bản cũ còn chạy được và có capacity | Code cũ không còn tương thích với state hiện tại |
| API/event | Contract cũ vẫn được hỗ trợ | Event/schema mới đã phát và consumer cần hiểu format mới |
| Database | Schema giữ backward compatibility | Migration phá hủy hoặc dữ liệu đã chuyển không thể đảo |
| Side effect | Chưa có hoặc đã xác định được cách xử lý | Giao dịch đã xảy ra và cần sửa logic tiếp theo |
| Region | Region khác có thể nhận traffic an toàn | Dữ liệu/authority chưa sẵn sàng để chuyển |
| Shared dependency | Stable không bị tải quá mức | Rollback làm tăng tải hoặc gây version conflict |
| Khả năng kiểm chứng | Có thể đo rõ traffic/state sau rollback | Cần bản sửa mới để đưa toàn bộ thành phần về trạng thái hợp lệ |

### Những trường hợp không nên rollback mù quáng

- Service cũ không hiểu schema/event mới.
- Migration đã xóa dữ liệu mà code cũ cần.
- Producer đã phát event mà consumer cũ không parse được.
- Payment hoặc side effect đã commit và rollback sẽ tạo giao dịch lặp.
- Region dự phòng chưa có dữ liệu tới mốc cần thiết.
- Stable backend không đủ capacity nhận traffic.
- Phiên bản cũ chứa lỗ hổng bảo mật hoặc đã bị ngừng hỗ trợ.

Trong các trường hợp này, ưu tiên containment, giữ state, roll-forward hoặc migration bù có kiểm soát.

## 14. Orchestration và quản lý release nhiều service/region

Một release nhiều thành phần nên có release manifest hoặc record mô tả version mong muốn, dependency và trạng thái thực tế ở từng nơi.

Thông tin nên bao gồm:

- Release ID và artifact digest của từng service.
- Cluster/region/namespace và trạng thái rollout.
- API contract, schema và event version.
- Dependency graph và thứ tự rollout.
- Traffic weight/cohort routing.
- Migration ID và trạng thái data backfill.
- Feature flag/config version.
- Gate, soak window và quyết định promote/rollback.
- Owner của service, region và dữ liệu.

### Không đồng nhất release ID với một version duy nhất

Một release tổng thể có thể chứa nhiều version service khác nhau. Ví dụ:

| Thành phần | Stable | Candidate | Trạng thái sau partial rollback |
| --- | --- | --- | --- |
| Gateway | v2 | v3 | v2 |
| Checkout | v4 | v5 | v4 |
| Pricing | v2 | v3 | v3 (giữ lại) |
| Payment worker | v3 | v4 | v3 |
| Orders schema | v6 | v7 | v7 (giữ schema mở rộng) |

Đây có thể là một trạng thái hợp lệ nếu Checkout v4 tương thích với Pricing v3 và Orders schema v7. Không cần ép mọi thành phần quay về cùng một số version. Cần ghi lại combination đã được kiểm chứng để vận hành và điều tra.

### Orchestrator nên có guardrail

- Chỉ cho phép promote nếu dependency contract đạt.
- Chặn contract migration khi còn consumer cũ.
- Không rollback service nếu state compatibility chưa được xác nhận.
- Có lock/lease để tránh hai pipeline thay route cùng lúc.
- Ghi audit log cho traffic weight và release state.
- Hỗ trợ pause/hold theo service hoặc region.
- Có health gate và timeout rõ ràng.
- Hiển thị trạng thái partial rollout/partial rollback thay vì một nhãn success/failure tổng quát.

## 15. Observability khi rollback một phần

Sau partial rollback, dashboard phải cho thấy phiên bản nào đang phục vụ ở đâu và request/event đi qua tổ hợp version nào.

Các chiều telemetry cần có:

- Service name, service version, release ID và artifact digest.
- Region, cluster, namespace, zone và route/backend.
- API version, event schema version và client version.
- Stable/candidate subset hoặc traffic cohort.
- Error rate, latency percentile, traffic share và saturation.
- Dependency call target/version và timeout/retry.
- Queue lag, oldest message age, DLQ, consumer group/offset.
- Data replication lag, conflict và reconciliation status.
- Workflow/transaction state và side effect status.

### So sánh trước và sau rollback

| Chỉ số | Trước rollback | Sau rollback cần xác nhận |
| --- | --- | --- |
| Candidate traffic | Tỷ lệ request vào version lỗi | Về 0 hoặc mức được phê duyệt |
| Stable traffic | Tải trên backend ổn định | Tăng trong capacity và không gây saturation |
| Errors | Lỗi theo service/region/version | Giảm về baseline |
| Latency | p95/p99 theo route và region | Phục hồi trong SLO |
| Dependency | Pool, DB, cache, downstream load | Không bị quá tải do traffic chuyển dồn |
| Queue/event | Lag, retry, DLQ và in-flight | Consumer progress trở lại, không mất/duplicate |
| Data | Mismatch, schema version, replication lag | Invariant được xác minh và có recovery owner |

Không chỉ nhìn metric tổng toàn hệ thống. Một region có thể vẫn lỗi trong khi tổng error rate giảm do traffic vùng đó nhỏ.

## 16. Kiểm soát session, cache và kết nối dài

Partial rollback có thể làm một client liên tục đi tới nhiều version hoặc region khác nhau. Cần đánh giá:

- Session có được chia sẻ giữa version/region không?
- Cookie/token có chứa version, key ID hoặc region affinity không?
- Cache key có namespace theo schema/version không?
- Connection pool hoặc keep-alive có giữ kết nối tới backend cũ không?
- WebSocket/gRPC stream có cần drain hoặc reconnect không?
- Sticky session có làm user tiếp tục đi tới candidate lỗi không?
- Distributed lock/lease có owner ở region đang rollback không?

Nếu session format thay đổi, giữ khả năng đọc session cũ trong rollback window. Nếu cache schema thay đổi, dùng namespace/version hoặc dual-read có kiểm soát. Không xóa cache dùng chung chỉ để ép tất cả instance nạp lại nếu việc đó có thể tạo cache stampede.

## 17. Rủi ro đặc thù khi rollback region

| Rủi ro | Tình huống | Kiểm soát |
| --- | --- | --- |
| Data loss | Region đích chưa replicate các write mới nhất | Kiểm tra replication position/lag và RPO trước failover |
| Split-brain | Hai region cùng nhận quyền ghi authoritative | Fencing token, leader/lease và quy trình promote rõ |
| Duplicate processing | Hai region cùng chạy consumer/job | Idempotency, ownership partition và distributed coordination |
| Session loss | Session/cache local không có ở region nhận traffic | Shared session hoặc re-auth/recovery flow |
| Data residency | Tenant bị chuyển sang region không được phép lưu dữ liệu | Policy routing theo residency và legal boundary |
| Capacity overload | Region khỏe nhận toàn bộ traffic vùng lỗi | Load test, headroom, staged traffic shift và admission control |
| DNS convergence | Client vẫn kết nối origin cũ | TTL, health-based routing, connection drain và verification |
| Event ordering | Replication/replay làm event đến sai thứ tự | Sequence/version, idempotency và reconciliation |

Failover và rollback region là hai thao tác liên quan nhưng khác nhau. Failover chuyển phục vụ sang region khác; rollback đưa một phần artifact/config về version trước. Có thể cần failover trước để giảm tác động rồi mới rollback service ở region lỗi.

## 18. Runbook cho partial rollback

Runbook cần nêu rõ phạm vi, điều kiện tương thích và thứ tự hành động. Một mẫu có thể dùng:

### A. Declare and contain

1. Xác định incident, release ID, service/region/cohort bị ảnh hưởng.
2. Chỉ định incident commander và service/data owners.
3. Pause rollout/promotion và ngăn pipeline khác thay đổi cùng dependency.
4. Dừng producer/worker/feature gây side effect sai nếu cần.
5. Lưu log, trace, event ID, release state và dữ liệu bằng chứng.

### B. Assess compatibility

1. Vẽ dependency graph của thành phần lỗi.
2. Xác định caller/provider version đang hoạt động.
3. Kiểm tra API, schema, event và cache compatibility.
4. Xác định transaction, message và side effect đã hoàn tất/in-flight.
5. Xác nhận backend/region stable có đủ capacity.
6. Quyết định rollback, roll-forward, compensation hoặc isolate.

### C. Execute scoped rollback

1. Chọn phạm vi nhỏ nhất đáp ứng mục tiêu giảm tác động.
2. Chuyển traffic/weight hoặc route theo kế hoạch.
3. Rollback artifact/config chỉ khi state tương thích.
4. Pause/replay queue theo policy và kiểm tra idempotency.
5. Không thay đổi database/region authority nếu chưa có quyết định data owner.
6. Theo dõi từng bước và dừng nếu metric/data gate không đạt.

### D. Reconcile and verify

1. Đối soát request, transaction, event và side effect.
2. Kiểm tra replication lag, conflict và consistency theo region.
3. Xác nhận stable/candidate version map đúng dự kiến.
4. Chạy critical journey và contract tests.
5. Theo dõi SLO, queue và dependency sau khi chuyển traffic.
6. Ghi rủi ro còn lại, owner, deadline và điều kiện đóng incident.

## 19. Ví dụ quyết định: rollback Checkout ở một region

**Bối cảnh:** hệ thống thương mại điện tử có Region A và Region B. Checkout v5 được rollout ở cả hai vùng. Region A ổn định; Region B có lỗi tạo đơn do v5 gửi field mới delivery_window tới Pricing v2, nhưng Pricing v2 tại Region B chưa hỗ trợ field đó. Orders schema v7 đã được expand và tương thích với checkout v4/v5. Một số đơn test đã được tạo, chưa có payment capture.

### Phần A — Đánh giá

1. Xác nhận lỗi chỉ xảy ra ở Region B và route/request bị ảnh hưởng.
2. Kiểm tra Pricing v2 và Checkout v4 có tương thích không.
3. Xác nhận schema v7 vẫn hỗ trợ Checkout v4.
4. Kiểm tra queue/event đã phát từ Checkout v5 và consumer có hiểu không.
5. Kiểm tra order test, idempotency và payment state.
6. Xác nhận Region A không phụ thuộc vào route lỗi của Region B.

### Phần B — Chọn phương án

Nếu Checkout v4 có thể đọc/ghi schema v7 và tương thích với Pricing v2, route riêng Region B về Checkout v4. Giữ Region A ở v5 và giữ schema v7. Nếu Checkout v4 không hiểu event đã phát, cần giữ consumer adapter/roll-forward để xử lý event cũ/mới trước khi hoàn tất rollback.

### Phần C — Thực thi

1. Pause rollout v5 tại Region B.
2. Giữ Region A ở trạng thái hiện tại.
3. Đưa traffic Region B về Checkout v4 theo từng bước.
4. Xác minh gateway/load balancer đã route đúng.
5. Theo dõi error/latency và capacity của Checkout v4.
6. Xử lý in-flight request và event v5 theo contract.
7. Đối soát đơn test và payment sandbox.

### Phần D — Xác nhận

1. Region B không còn request vào Checkout v5 ngoài phạm vi điều tra.
2. Checkout v4 xử lý thành công với Pricing v2 và Orders schema v7.
3. Region A tiếp tục phục vụ v5 bình thường.
4. Queue/consumer không có DLQ hoặc lag bất thường.
5. Data consistency và SLO đạt.
6. Ghi version map thực tế và kế hoạch sửa Pricing/Checkout trước lần rollout tiếp theo.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Scope | Service, region, tenant/cohort và release bị ảnh hưởng |
| Dependency | Caller/provider graph và các version đang chạy |
| Compatibility | API/schema/event/cache matrix cho các version còn lại |
| Traffic | Route/weight trước và sau, backend health, convergence |
| Data | Migration version, record/event/transaction state |
| Side effects | Payment, inventory, notification và job đã thực hiện |
| Recovery | Artifact rollback, route rollback, roll-forward hoặc compensation |
| Observability | Errors, latency, traffic, saturation, queue và replication |
| Verification | Critical journey, data reconciliation và SLO |
| Follow-up | Owner, known risk, deadline và release combination đã xác nhận |

## 20. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích vì sao hệ thống phân tán có thể cần rollback một phần.
2. Phân biệt artifact, service, component, traffic, region và data rollback.
3. Lập dependency graph và compatibility matrix cho version skew.
4. Đánh giá blast radius và chọn phạm vi rollback nhỏ nhất an toàn.
5. Kiểm tra API, database schema, event và cache compatibility trước rollback.
6. Xử lý transaction, queue, side effect và saga compensation.
7. Phân tích khác biệt active-passive, active-active và tenant/home-region khi rollback vùng.
8. Điều phối traffic qua Service, Gateway, mesh, regional/global load balancer hoặc feature flag.
9. Chọn rollback hay roll-forward dựa trên state và khả năng tương thích.
10. Xây runbook, orchestration guardrail và telemetry cho partial rollback.
11. Đối soát dữ liệu và xác minh SLO sau khi các service/region chạy phiên bản khác nhau.

Trong hệ thống nhiều dịch vụ hoặc nhiều vùng, trạng thái phục hồi đúng không nhất thiết là mọi thành phần cùng quay về một release number. Điều cần đạt là tổ hợp service, API, schema, event và region còn lại tương thích, traffic đi đúng nơi, dữ liệu nhất quán theo yêu cầu nghiệp vụ và các side effect đã được xử lý. Khi dependency graph, compatibility matrix và runbook được chuẩn bị trước, partial rollback có thể giảm blast radius mà không tạo ra một trạng thái phân tán khó kiểm soát hơn sự cố ban đầu.
