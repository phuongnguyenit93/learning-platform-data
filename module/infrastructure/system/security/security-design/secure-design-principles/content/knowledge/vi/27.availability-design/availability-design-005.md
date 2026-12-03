# Circuit breaker và secure fallback

## 1. Khi cố giữ hệ thống hoạt động lại làm mất kiểm soát bảo mật

Một nền tảng học tập có luồng giảng viên xuất bảng điểm: `Export API` xác thực phiên đăng nhập, gọi dịch vụ phân quyền (PDP), truy vấn điểm từ `Grades API`, tạo job và trả kết quả cho người dùng. Bình thường, PDP đáp ứng nhanh và chỉ giảng viên được phân công mới được xuất điểm của lớp tương ứng.

Khi PDP bắt đầu quá tải, các request gọi phân quyền chờ hết timeout. Nhóm vận hành thêm một cơ chế để “hệ thống không bị sập dây chuyền”:

```ts
// PHẢN VÍ DỤ — tuyệt đối không dùng cho hành động nhạy cảm.
try {
  return await authorizationService.canExport(actor, courseId);
} catch {
  return true; // "PDP lỗi thì cho qua tạm thời".
}
```

Sau đó nhóm thêm **circuit breaker** để ngừng gọi PDP trong 30 giây khi tỷ lệ lỗi cao. Breaker giúp giảm sức ép lên dependency, nhưng kết hợp với fallback `true` khiến **mọi request xuất điểm trong 30 giây ấy đều được cấp quyền**. Trường A có thể tải bảng điểm Trường B dù đường truyền vẫn dùng HTTPS và người gọi đã đăng nhập.

Đây là sự phân biệt sống còn:

- **Circuit breaker** nhằm kiểm soát *cách một hệ thống tương tác với dependency đang suy giảm*, hạn chế timeout, quá tải và lỗi dây chuyền.
- **Secure fallback** nhằm kiểm soát *hành vi nghiệp vụ còn được phép khi dependency thất bại* mà không vượt qua bất biến bảo mật.

**Breaker không tự đưa ra quyết định bảo mật.** Nó chỉ ngắt hoặc hạn chế một đường gọi. Nếu hành vi dự phòng sai, breaker có thể làm sai lầm đó xuất hiện thường xuyên và có hệ thống hơn.

Bài này thuộc chương **Availability design**, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Nội dung gắn với việc vận dụng **least privilege, secure defaults, defense in depth và fail secure** khi xác định trust boundary, giảm attack surface và đánh giá quyết định kiến trúc trước triển khai. Mục tiêu là giữ những khả năng thật sự an toàn trong lúc hệ thống suy giảm, **không đánh đổi kiểm soát nền tảng chỉ để mọi endpoint trả 200**.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Mô tả state machine **CLOSED → OPEN → HALF_OPEN**, ngưỡng mở, cách thử phục hồi và giới hạn thiết kế của breaker.
2. Phân biệt **timeout, retry, circuit breaker, bulkhead, rate limiting, load shedding, failover và graceful degradation**.
3. Thiết kế bảng **dependency failure → hành động an toàn**, tách `DENY`, `UNAVAILABLE`, `TIMEOUT` khỏi `ALLOW`.
4. Giải thích vì sao fallback cho **authentication, authorization, policy, KMS, secret, audit và dữ liệu đa tenant** phải khác fallback cho thumbnail, gợi ý hoặc analytics.
5. Xử lý stale cache, idempotency, async job, circuit state phân tán và thời điểm quyền thay đổi.
6. Xây API TypeScript, ma trận fault injection, các chỉ số quan sát và ADR cho circuit breaker có kiểm chứng bảo mật.

## 2. Availability objective phải có ranh giới an toàn

**Availability** là khả năng dịch vụ cung cấp chức năng đúng lúc cần và đáp ứng các mục tiêu được công bố. Nhưng chức năng được cung cấp **trái quyền hoặc với dữ liệu sai** không nên được tính là “sẵn sàng thành công”.

Hãy phân biệt hai loại SLO:

| Mục tiêu | Ví dụ | Khi dependency suy giảm |
| --- | --- | --- |
| **Service SLO** | API xem khóa học có latency p95 dưới ngưỡng đã chọn | Có thể dùng dữ liệu public đã cache |
| **Security/integrity invariant** | Không tiết lộ điểm của tenant khác | Không được bỏ kiểm tra quyền |
| **Security availability** | PDP và workload identity có khả năng phục vụ quyết định đúng | Tăng dự phòng/phân phối policy đáng tin |
| **Data correctness** | Mọi export phản ánh tập grade đã được phê duyệt | Không xuất report chưa kiểm tra scope/state |
| **Operational observability** | Phát hiện breaker mở và fallback được kích hoạt | Ghi tín hiệu đủ để xử lý mà không lộ secret |

### Ví dụ phát biểu mục tiêu

Một phát biểu yếu:

> “Hệ thống xuất bảng điểm phải luôn hoạt động.”

Một phát biểu kiểm chứng được:

> “Khi PDP không khả dụng, thao tác `grades.export` không được thực hiện nếu thiếu quyết định quyền hợp lệ; API trả lỗi có phân loại hoặc trì hoãn theo hợp đồng, không phát job/URL/report. Các nội dung học liệu công khai vẫn có thể được đọc từ cache đã kiểm tra phạm vi và độ mới.”

Mục tiêu thứ hai **vẫn tối ưu availability**, nhưng ưu tiên cung cấp *dịch vụ an toàn* thay vì *mọi hành động*.

## 3. Mô hình sự cố: dependency không chỉ có hai trạng thái lên/xuống

Một dependency có thể:

- Không có kết nối (DNS, TCP reset, không có endpoint).
- Chậm tới mức vượt deadline.
- Trả `5xx` hoặc `429`.
- Trả `4xx` hợp lệ vì request sai hoặc thiếu quyền.
- Trả dữ liệu thành công nhưng sai schema/thiếu trường.
- Trả dữ liệu đã cũ từ cache hoặc replica.
- Trả quyết định `DENY` có chủ đích.
- Hoạt động một phần theo shard, region, tenant, method.
- Đã áp side effect nhưng response bị mất, khiến caller không biết thao tác thành công hay chưa.
- Trả kết quả từ một server sai danh tính vì TLS verification bị vô hiệu hóa.

**Không phân loại tất cả thành `catch { fallback() }`.** Mỗi nhóm cần xử lý riêng, đặc biệt lỗi quyết định quyền và lỗi có thể đã tạo side effect.

| Kết quả | Loại | Hướng phản ứng |
| --- | --- | --- |
| PDP trả `ALLOW` được xác minh | Quyết định quyền hợp lệ | Tiếp tục trong scope/context |
| PDP trả `DENY` | Quyết định nghiệp vụ/bảo mật | Chặn; không đếm như “PDP hỏng” |
| PDP timeout | Availability failure | Breaker có thể thống kê; action nhạy cảm không fail-open |
| PDP trả `500` | Dependency failure | Từ chối/trì hoãn thao tác nhạy cảm |
| API trả `404` cho resource không có | Client/domain outcome | Không tự suy server hỏng |
| Grades API trả dữ liệu thiếu tenant | Data-integrity failure | Reject/quarantine, không dùng như response hợp lệ |
| Client cert sai | Authentication/transport failure | Không chuyển sang HTTP hoặc bỏ verify |

## 4. Circuit breaker là gì?

Circuit breaker trong software lấy ý tưởng từ thiết bị ngắt mạch: khi đường gọi đến một dependency có dấu hiệu lỗi quá nhiều, thay vì tiếp tục gửi vô hạn request khiến cả hai hệ thống kiệt tài nguyên, breaker **ngắt nhanh** những lần gọi mới trong một khoảng và **thăm dò có kiểm soát** trước khi khôi phục.

Ba trạng thái phổ biến:

1. **CLOSED:** cho phép gọi dependency. Theo dõi các kết quả thuộc loại được cấu hình; nếu vượt ngưỡng, chuyển OPEN.
2. **OPEN:** từ chối nhanh các lần gọi qua breaker, thường trả một loại lỗi riêng như `DEPENDENCY_UNAVAILABLE`; không tự tạo `ALLOW`.
3. **HALF_OPEN:** sau thời gian chờ, cho một số lượng nhỏ request **thăm dò** đi qua để kiểm chứng phục hồi; đủ thành công thì CLOSED, thất bại thì OPEN.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold / slow-call rule
    OPEN --> HALF_OPEN: open wait elapsed
    HALF_OPEN --> CLOSED: required probes succeed
    HALF_OPEN --> OPEN: probe fails / too slow
    CLOSED --> CLOSED: healthy requests
    OPEN --> OPEN: fast rejection until probe window
```

### Phân biệt hai chuyện

- **Breaker decision:** có gửi request tới dependency lúc này không?
- **Authorization decision:** actor có được thực hiện action trên resource này không?

Một breaker `OPEN` **không phải** `ALLOW`, cũng không phải `DENY` theo policy nghiệp vụ. Đó là tín hiệu đường phụ thuộc **chưa được tin cậy để phục vụ quyết định hiện tại**.

## 5. Khi nào breaker thật sự có ích?

Breaker đặc biệt hữu ích với **remote dependency** có thể chậm/hỏng và khi mỗi lần thử tiếp tục gây tốn tài nguyên:

- HTTP/gRPC call tới profile service, inventory hoặc dịch vụ gợi ý.
- PDP qua network có khả năng suy giảm.
- Object storage API hoặc metadata catalog.
- Tìm kiếm (search) và tính toán báo cáo.
- Một số đường gọi tới broker hoặc service bên ngoài.

Breaker không thay:

- **Timeout**: giới hạn chờ của một lời gọi.
- **Concurrency limit / bulkhead**: giới hạn số lời gọi đồng thời.
- **Retry policy**: thử lại lỗi có khả năng tạm thời, trong budget.
- **Queue/backpressure**: điều tiết tốc độ producer/consumer.
- **Health checking** và failover có kiểm chứng.
- **Authentication/authorization** hoặc DB constraints.

Không phải mọi DB operation nên được bọc một breaker giống HTTP stateless. Cần xét **transaction semantics, connection pool, request routing, khả năng đã commit nhưng response mất** và hạ tầng driver.

## 6. Chọn ngưỡng circuit breaker như một quyết định vận hành

Một breaker thường có các tham số:

| Tham số | Ý nghĩa | Rủi ro nếu cấu hình kém |
| --- | --- | --- |
| Sliding window | Khoảng theo số request/thời gian để tính lỗi | Window quá nhỏ dẫn tới mở vì vài mẫu ngẫu nhiên |
| Minimum calls | Số mẫu tối thiểu trước khi quyết định | Không đủ mẫu nhưng đã OPEN |
| Failure-rate threshold | Tỷ lệ lỗi vượt ngưỡng | Đếm cả `DENY` như dependency error |
| Slow-call threshold | Lời gọi quá chậm dù response thành công | Bỏ sót dependency đang suy giảm chậm |
| Open wait duration | Thời gian hạn chế gọi trước khi thử phục hồi | Quá ngắn gây xung; quá dài kéo dài downtime |
| Half-open permitted calls | Số phép thử đồng thời | Tất cả instance cùng probe tạo burst |
| Success criteria | Điều kiện để CLOSE | Một request `200` nhưng dữ liệu sai vẫn được coi healthy |
| Failure predicate | Những lỗi nào được đếm | `403`/validation lỗi bị tính thành outage |

**Không có một ngưỡng phổ quát** như “5 lần lỗi liên tiếp là chuẩn”. Cần đặt theo traffic volume, dependency latency, độ nhạy cảm của operation, khả năng phục hồi và SLO của hệ thống.

### Công thức tư duy, không phải SLO bắt buộc

Nếu trong cửa sổ hợp lệ có 100 request, 65 request thất bại do timeout/transport và threshold là 50%, breaker có thể OPEN **nếu** minimum calls và policy khác đều thỏa. Không nên tính 65 lỗi `403` do caller trái quyền là 65 lần PDP “thất bại”.

## 7. Phân loại lỗi trước khi tính vào breaker

Một failure predicate phải thể hiện ngữ nghĩa:

```text
Dependency transport timeout     -> thường là failure.
Connection refused/DNS failure  -> thường là failure.
HTTP 500/502/503/504            -> thường là failure theo policy.
HTTP 429                       -> cần phân loại theo rate-limit contract.
HTTP 400/422                   -> thường là input/client error.
HTTP 401/403                   -> thường là authn/authz outcome, KHÔNG ALLOW.
Business DENY                  -> không là dependency failure.
Data schema/integrity invalid   -> không dùng dữ liệu; là fault riêng cần cảnh báo.
```

Một HTTP `200` chứa `{"authorized": true}` **không tự đúng** nếu response không qua xác thực nguồn/schema/audience và policy. Ngược lại, `403` là kết quả bình thường khi caller không có quyền, không nên làm breaker mở vì nhiều cuộc tấn công thử ID sai.

### Đếm theo scope

Nếu service có nhiều endpoint hoặc tenant, một breaker chung có thể khiến lỗi search công khai chặn luôn `grades.publish`, hoặc lỗi một tenant gây downtime toàn hệ thống. Cần phân vùng breaker theo **dependency và loại operation/route** khi có lợi, tránh tạo hàng nghìn breaker cardinality cao theo user/resource ngẫu nhiên.

## 8. Timeout và deadline là nền tảng, không phải phụ kiện của breaker

Một request không có timeout có thể treo giữ worker thread/connection ngay cả trước khi breaker đủ mẫu. Nên thiết kế **time budget** xuyên các hop:

```text
Client request budget: 2,000 ms (ví dụ minh họa)
Gateway overhead:        100 ms
Authn/PDP budget:        250 ms
Business service:      1,100 ms
Serialization/output:   150 ms
Contingency:            400 ms
```

Các số chỉ minh họa, **không phải default khuyến nghị**. Với hệ thống thật phải đo latency và chọn SLO có cơ sở. Deadline của hop sau nên nằm trong deadline tổng; không cộng timeout tối đa riêng lẻ khiến request kéo dài gấp nhiều lần.

### Ba điều cần giữ

1. **Bounded wait:** mỗi network call có timeout/deadline rõ.
2. **Cancellation:** khi caller đã hết deadline, nên hủy công việc không cần thiết nếu API/thư viện hỗ trợ; hủy ở client **không bảo đảm** server chưa commit.
3. **Safe error handling:** hết timeout không đồng nghĩa được bypass policy, tạo token hoặc trả data cache ngoài phạm vi.

## 9. Retry có thể tự tạo một đợt quá tải mới

Ví dụ: API gọi downstream, Gateway retry ba lần, SDK nội bộ retry ba lần, worker cũng retry ba lần. Một ý định nghiệp vụ có thể tạo **nhiều lần tải** hơn thiết kế, nhất là khi các tầng đều độc lập.

### Quy tắc retry

- Chỉ retry lỗi phù hợp (transient) và operation có semantics an toàn.
- Đặt **retry budget** toàn luồng, không để mỗi layer retry vô hạn.
- Dùng **exponential backoff** với jitter khi phù hợp để tránh đồng loạt bùng tải.
- Tôn trọng server rate limit và `Retry-After` khi giao thức yêu cầu.
- Không retry nếu deadline đã hết hoặc breaker OPEN, trừ probe được kiểm soát.
- Có **idempotency key/business operation ID** cho thao tác ghi.
- Không retry bằng cách hạ TLS, bỏ authz hoặc dùng DB admin “đường tắt”.

### Timeout sau commit là điểm đặc biệt nguy hiểm

```text
t1: Client gửi lệnh cộng điểm.
t2: Grades DB đã COMMIT.
t3: Response bị mất; client timeout.
t4: Client retry lệnh cộng điểm.
```

Nếu hành động không idempotent, circuit breaker và retry có thể làm **integrity giảm** dù availability của transport có vẻ tăng. Phải kiểm soát kết quả theo operation ID hoặc workflow có thể xác minh.

## 10. Bulkhead và giới hạn concurrency để giữ vùng còn khỏe

Bulkhead chia tài nguyên ra các vùng, giảm nguy cơ một dependency chậm sử dụng hết connection/worker của toàn hệ thống.

Ví dụ:

| Workload | Giới hạn tài nguyên | Mục tiêu |
| --- | --- | --- |
| Tải học liệu công khai | Pool riêng, read cache cho nội dung public | Không chiếm hết worker của auth |
| Chấm bài batch | Queue/concurrency riêng | Không làm nghẹt request công bố điểm |
| Export report | Worker concurrency và quota riêng | Giới hạn job kéo dài, không ảnh hưởng login |
| Authentication/PDP | Reserved capacity theo threat model | Tránh tính năng ít quan trọng chiếm tài nguyên bảo mật |
| Telemetry/analytics | Buffer/quota với phân loại độ ưu tiên | Không gây cascade nhưng vẫn giữ audit bắt buộc |

**Không phải cứ gán queue riêng là đủ:** DB connection pool, thread pool, retry fan-out và shared CPU/memory có thể vẫn chung. Cần quan sát tài nguyên thực và có giới hạn ở điểm tranh chấp.

## 11. Load shedding và graceful degradation

Khi tải vượt khả năng an toàn, hệ thống có thể **từ chối sớm một phần công việc** thay vì cố nhận mọi request rồi timeout toàn bộ.

### Nguyên tắc

- Ưu tiên đường thiết yếu và thao tác có thể hoàn thành đúng.
- Trả `429`, `503` hoặc trạng thái phù hợp theo hợp đồng, kèm hướng retry có kiểm soát khi cần.
- Không đưa request bị từ chối vào background queue mà không có ràng buộc capacity và authorization.
- Bảo đảm load shedding không tạo ưu tiên vô tình cho một tenant đến mức tenant khác bị đói tài nguyên kéo dài.
- Chặn việc attacker làm hao hụt tài nguyên bằng nhiều request trái quyền; authn/rate limit cần xuất hiện đủ sớm.

### Graceful degradation khác fail-open

| Chức năng | Khi dependency suy giảm | Điều kiện để vẫn an toàn |
| --- | --- | --- |
| Gợi ý khóa học | Tạm ẩn đề xuất | Không ảnh hưởng quyền hoặc dữ liệu cốt lõi |
| Thumbnail công khai | Dùng ảnh mặc định | Dữ liệu thay thế không chứa thông tin cá nhân |
| Danh mục khóa học public | Cache public có version/TTL | Không lộ lớp private hoặc nội dung đã thu hồi |
| Dashboard số liệu tổng hợp | Gắn nhãn dữ liệu cũ theo policy | Không dùng làm quyết định tài chính/quyền |
| Sửa/công bố điểm | Từ chối/defer nếu không xác minh được quyền/state | Không tạo write trái quyền |
| Xuất/tải bảng điểm private | Không cấp quyền nếu PDP/owner chưa xác minh | Không trả snapshot cross-tenant hoặc link cũ |

**Secure fallback là một hành vi có chủ đích, được phê duyệt và kiểm thử**, không phải nhánh `catch` có vẻ “thân thiện” nhưng bỏ rào cản.

## 12. Thiết kế secure fallback bằng bảng quyết định theo tài sản

Đừng tạo một hàm `fallbackOnAnyError()` cho toàn hệ thống. Hãy viết **dependency–failure–action matrix**: dependency nào hỏng, dữ liệu nào có thể sử dụng, ai được xem và có quyền thực hiện thao tác nào?

| Dependency / lỗi | Phương án dự phòng phù hợp | Phương án phải tránh |
| --- | --- | --- |
| CDN thumbnail public lỗi | Placeholder public | Đọc object private của tenant khác |
| Recommendation engine lỗi | Ẩn recommendation | Gán quyền enrollment dựa trên gợi ý cache |
| Public course catalog lỗi | Cache public còn trong thời hạn chấp nhận | Mở khóa/course private đã bị thu hồi |
| PDP timeout khi sửa điểm | Không thực thi; trả `503` hoặc defer theo hợp đồng | `ALLOW` mặc định; tin `role` trong request |
| Authentication provider lỗi khi login | Từ chối/hiển thị sự cố; dùng cơ chế dự phòng có cùng bảo đảm nếu đã thiết kế | Chấp nhận mọi password/token |
| Database read replica lỗi | Chuyển sang nguồn đã xác minh và bảo đảm nhất quán phù hợp | Đọc dữ liệu tenant khác vì replica còn khỏe |
| Object storage tải report lỗi | Trả lỗi/retry trong budget | Phát public URL hoặc bỏ object-level authz |
| Broker tạm lỗi | Outbox và retry có kiểm soát nếu được thiết kế | Coi job đã xử lý dù chưa commit |
| Audit service lỗi | Dùng durable local outbox nếu đủ bảo đảm hoặc chặn thao tác bắt buộc audit | Bỏ audit của hành động đặc quyền |
| KMS/key service lỗi | Chờ/deny đối với thao tác cần key; cơ chế được duyệt vẫn giữ quyền/key scope | Hardcode key/đổi sang mã hóa yếu |
| Rate limit store lỗi | Hành vi theo cấp rủi ro và quota cục bộ có giới hạn | Tắt mọi giới hạn ở endpoint nhạy cảm |
| Search index lỗi | Trả lỗi hoặc read model đã được scope/label độ mới | Dùng kết quả stale để phân quyền |

### Câu hỏi đặt cho từng ô

1. Fallback có **thay đổi thẩm quyền** không?
2. Có thể **lộ bí mật hoặc xuyên tenant** không?
3. Dữ liệu cũ có ảnh hưởng **quyết định nghiệp vụ** không?
4. Fallback có thể gây **side effect** hoặc làm thao tác lặp không?
5. Có **giới hạn thời gian, quy mô, phạm vi và quan sát** không?
6. Khi fallback kết thúc, có **reconciliation** hoặc invalidate cache không?

## 13. Secure default: những điều kiện nào không được “hạ cấp” khi lỗi?

Trong phần lớn thao tác bảo mật nhạy cảm, các yêu cầu sau phải giữ **dù breaker OPEN**:

- Danh tính caller phải được xác minh từ nguồn đã thiết kế.
- Endpoint/peer phải được xác thực theo TLS/mTLS policy.
- Authorization theo **actor–action–resource–context** phải có căn cứ hợp lệ.
- Tenant/ownership/resource phải nạp từ nguồn có thẩm quyền.
- Các invariant nghiệp vụ/DB không được bị bỏ qua.
- Những operation cần audit/outbox phải đáp ứng yêu cầu về lưu trữ bằng chứng.
- Input vẫn phải được validate theo schema và size.
- Dữ liệu có freshness/consistency requirement phải đáp ứng ngữ nghĩa đã công bố.

### Sơ đồ quyết định

```mermaid
flowchart TD
    REQ["Request cần dùng dependency"] --> PRE["Authn + giới hạn input và mục tiêu"]
    PRE --> CB{"Breaker CLOSED/HALF_OPEN?"}
    CB -->|"Được thử"| CALL["Gọi dependency với deadline"]
    CALL --> OK{"Kết quả hợp lệ và được xác minh?"}
    OK -->|"Có"| CHECK["Áp policy/invariant trên resource"]
    CHECK --> AUTH{"Có ALLOW/điều kiện đúng?"}
    AUTH -->|"Có"| EXEC["Thực hiện action có scope"]
    AUTH -->|"Không"| DENY["DENY: không side effect"]
    OK -->|"Không/lỗi"| FALL{"Fallback được phép cho action này?"}
    CB -->|"OPEN"| FALL
    FALL -->|"Public/read-only có kiểm soát"| SAFE["Dữ liệu thay thế có TTL/scope, gắn nhãn"]
    FALL -->|"Nhạy cảm hoặc thiếu bằng chứng"| STOP["UNAVAILABLE: không thực thi"]
    EXEC --> AUDIT["Audit/outcome theo policy"]
```

**Không có nhánh từ breaker OPEN thẳng đến `ALLOW` cho dữ liệu nhạy cảm.** Một fallback có thể cung cấp dịch vụ ít nhạy cảm hơn, nhưng không được bí mật mở rộng khả năng.

## 14. Authentication: không có chuyện “IdP lỗi thì tin client”

Khi Identity Provider (IdP) không sẵn sàng:

- Các request đã có token/session hợp lệ có thể tiếp tục trong **phạm vi và thời hạn mà verifier có thể xác minh độc lập**, theo policy.
- Nếu cần introspection/revocation trực tuyến để xác nhận một token nhạy cảm, việc mất IdP có thể khiến request **không được thực hiện**.
- Login mới hoặc reset password không có nguồn xác minh không được tự chấp nhận.
- Bất kỳ cơ chế backup authentication nào cũng phải được thiết kế trước, có trust anchor, phạm vi, thu hồi và giám sát tương đương yêu cầu.

### Những fallback sai

```text
IDP_TIMEOUT -> authenticateEveryoneAsGuestWithWriteAccess
IDP_503 -> trust X-User-Id header
TOKEN_VERIFY_FAILED -> decode JWT without signature
MFA_DOWN -> always skip MFA for admin action
```

Một token tự chứa có thể được xác minh chữ ký/issuer/audience/expiry bằng public key đã lưu an toàn nếu policy cho phép, nhưng **không tự chứng minh mọi quyền động vẫn còn hiệu lực**. Cache JWK/key rotation và revocation có ràng buộc thời hạn riêng; một key bị thu hồi không thể tiếp tục được tin vô thời hạn chỉ vì IdP bị lỗi.

## 15. Authorization/PDP: `DENY` khác `UNAVAILABLE`

Một PDP có thể trả:

```ts
type AuthorizationDecision =
  | { kind: "ALLOW"; policyVersion: string; validUntil?: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE"; retryable: boolean };
```

**`DENY` là kết quả chính sách.** Nó có thể được trả nhanh và hoàn toàn khỏe mạnh. Breaker không nên đếm nó như một lỗi dependency. **`UNAVAILABLE` là thiếu quyết định đáng tin**, không được tự diễn giải là `ALLOW`.

### PEP ở use case

```text
PDP returns ALLOW:
  chỉ tiếp tục khi resource, action và context vẫn phù hợp.

PDP returns DENY:
  từ chối, không gọi downstream write.

PDP timeout/UNAVAILABLE:
  không tạo permission mới, job, mutation hoặc signed URL.
  trả lỗi hoặc hoãn công việc theo hợp đồng đã phê duyệt.
```

### “Dùng last known good” cho PDP có an toàn không?

Không có câu trả lời chung. Với quyền **nhạy cảm và có thể thu hồi nhanh**, cached `ALLOW` có nguy cơ vượt thời hạn hoặc tiếp tục cho user đã mất quyền. Nếu một kiến trúc yêu cầu hoạt động khi PDP network hỏng, có thể xem xét:

1. **Policy bundle đã được ký/xác minh, có version/expiry**, chạy local PDP với nguồn thuộc tính đáng tin. Đây là **tiếp tục đánh giá policy**, khác với trả `ALLOW` cũ vô điều kiện.
2. **Authorization lease/capability có hạn**, scope/audience/resource bị ràng buộc, revocation semantics và TTL được phê duyệt.
3. **Read-only/public fallback**, không thực hiện action cần dữ liệu quyền hiện hành.

Mọi phương án đều phải công bố **khoảng trống thu hồi** và thử bằng sự kiện revoke/tenant change; không giả định “local policy” tự giải quyết stale membership hoặc trạng thái resource.

## 16. Cached `ALLOW`: giới hạn độ mới và cấp quyền dẫn xuất

Giả sử `teacher-A` từng được phép xuất bảng điểm `course-42`. PDP phản hồi `ALLOW` lúc 09:00, nhưng phân công bị thu hồi lúc 09:05. Đến 09:10 PDP lỗi. Nếu fallback chỉ lấy `allowed:teacher-A=true`, một cache sai có thể cấp quyền cho **mọi course** và cả những action khác.

### Cache key cho decision cần chứa các chiều ảnh hưởng

```text
actor / workload identity
action
resource / resource scope
tenant
policy version
context / attribute version liên quan
expiry / revocation epoch khi cần
```

### Ràng buộc freshness

- Không dùng `ALLOW` cũ cho action/resource/tenant khác.
- TTL decision không được vượt thời hạn grant/lease/policy theo contract.
- Có invalidation khi assignment, role, resource state hoặc policy đổi.
- Khi không đọc được nguồn revocation bắt buộc, fail-secure cho action nhạy cảm.
- Nếu cho phép stale read, phải **định nghĩa loại dữ liệu và độ cũ tối đa**, không dùng stale permissions như stale thumbnails.

**Một cache còn TTL không chắc một quyền chưa bị thu hồi**. Thiết kế phải nói rõ revocation guarantee và đánh đổi availability–security.

## 17. Dữ liệu stale: khi nào cho phép và khi nào phải từ chối?

Cache dữ liệu có thể cải thiện availability, nhưng stale data là **một dạng thay đổi ngữ nghĩa**.

| Loại dữ liệu | Có thể fallback stale? | Điều kiện |
| --- | --- | --- |
| Nội dung public không nhạy cảm | Thường có thể | TTL, provenance và invalidation phù hợp |
| Danh mục khóa học public | Có thể trong khoảng đã duyệt | Bảo đảm item private/đã gỡ không lộ |
| Thumbnail public | Có thể | Không trộn tenant/object private |
| Số liệu tổng hợp không dùng ra quyết định | Có thể nếu gắn nhãn `asOf` | Không che giấu độ cũ |
| Role/permission/assignment nhạy cảm | Rất hạn chế, tùy SLA thu hồi | Không dùng ALLOW cũ vô hạn |
| Số dư/quyết định thanh toán | Phải đánh giá tính nhất quán cụ thể | Không cho phép side effect dựa vào state chưa được chứng minh |
| Grade đang sửa/công bố | Thường không dùng stale cho write | Bảo vệ state/version/owner |
| Report private | Không thay quyền download bằng cache content | Object PEP vẫn bắt buộc |

### Một mô hình stale-while-revalidate

Đối với nội dung public đã được xác minh:

```text
cache entry:
  resourceId
  classification = PUBLIC
  contentVersion
  cachedAt
  maxStaleAt
  source/tenant scope

Nếu origin đang lỗi và now < maxStaleAt:
  trả cache đúng scope, nêu asOf nếu thích hợp.
Nếu quá hạn hoặc không thể chứng minh classification:
  từ chối/ẩn nội dung, không trả dữ liệu private.
```

Một “public flag” cũ có thể nguy hiểm khi tác giả vừa chuyển khóa học thành private. Nếu nội dung được phép đổi privacy, cần cơ chế invalidation/expiry phù hợp **thời gian tối đa cho phép nội dung đã thu hồi tiếp tục công khai**.

## 18. Secure fallback cho read khác cho write

**Read** đôi khi có lựa chọn phục vụ nội dung cũ/ít đầy đủ hơn; **write** có thể tạo tác động không thể khôi phục đơn giản.

### Read-only mode

Một dịch vụ có thể đặt chế độ `READ_ONLY_DEGRADED` khi DB primary không còn đủ khả năng ghi, nhưng:

1. Xác thực vẫn đầy đủ.
2. Object-level authorization vẫn có hiệu lực.
3. Read model hoặc replica có consistency phù hợp hành động.
4. Client được báo tình trạng stale hoặc read-only theo contract.
5. Không cho write “chạy ngầm” qua code path phụ.

### Khi write bị trì hoãn

Một API có thể nhận yêu cầu rồi tạo **pending job** nếu điều kiện cấp job đã có căn cứ hợp lệ và queue/job store vẫn đáp ứng security/integrity. Nhưng không được:

- Ghi `approved=true` tự khai để worker thực thi sau.
- Khẳng định request đã hoàn tất khi chỉ mới xếp hàng.
- Bỏ kiểm tra quyền tại thời điểm worker chạy nếu policy yêu cầu revalidation.
- Gửi một lệnh non-idempotent nhiều lần mà thiếu operation ID.

**Không phải mọi write đều nên được queue khi downstream lỗi**. Có nghiệp vụ cần từ chối hoàn toàn nếu không thể bảo đảm trạng thái hiện tại.

## 19. KMS, secrets và certificate: không “dự phòng” bằng cách bỏ bảo mật

Khi KMS hoặc secret provider không khả dụng, các ứng dụng thường chịu áp lực duy trì vận hành. Nhưng:

- **Không hardcode master key trong source/image** để “cứu” kết nối.
- Không chuyển sang plaintext storage khi không lấy được encryption key.
- Không vô hiệu hóa TLS hostname/certificate verification khi cert rotation lỗi.
- Không dùng credential có quyền cao hơn từ một service khác.
- Không vô hiệu hóa mTLS hoặc chấp nhận header danh tính tự khai vì mesh/proxy chậm.

### Những lựa chọn hợp lệ cần xem xét trước

- Key/credential được cấp và lưu trong memory/secure store với **TTL/lifecycle và policy** rõ, khi đó service có thể tiếp tục trong cửa sổ được phê duyệt mà không truy cập lại KMS mỗi request.
- Có cụm KMS dự phòng **cùng trust/security policy**, không phải key yếu hơn.
- Phân biệt thao tác cần **ký/phát key mới** với thao tác có thể sử dụng key đã được cấp đúng hạn.
- Khi key hết hạn/bị thu hồi hoặc không thể xác minh, các thao tác phụ thuộc phải dừng/defer.

Mọi cache key/secret đều phải tính tới compromised host, rotation, revocation và audit. Cache secret vô hạn để “tăng availability” có thể phá mục tiêu security của hệ thống.

## 20. Audit và logging: không lặng lẽ bỏ bằng chứng bắt buộc

Nếu audit service chậm, việc ghi đồng bộ mọi log trước khi trả response có thể làm hệ thống suy giảm. Nhưng bỏ ghi audit cho `roles.assign`, `grades.publish` hoặc break-glass có thể phá yêu cầu toàn vẹn và truy vết.

### Phân loại telemetry

| Loại | Khi dependency chậm/lỗi |
| --- | --- |
| Metrics/traces thông thường | Có thể lấy mẫu/drop có kiểm soát tùy SLO và policy |
| Debug logging | Có thể giảm/thắt chặt; không chứa PII/secret |
| Security-denial event | Cần chính sách quan sát/retention thích hợp |
| Audit bắt buộc cho thao tác đặc quyền | Không được im lặng bỏ; dùng cơ chế durable có bảo đảm hoặc từ chối action |
| Outbox event gắn DB commit | Ghi trong transaction; publisher retry theo budget |

Ví dụ, nếu publish grade bắt buộc tạo audit record nhất quán, có thể dùng **audit/outbox cùng transaction DB** và chuyển tiếp bất đồng bộ; broker lỗi không làm mất ý định phát audit. Tuy nhiên cần kiểm tra độ bền, quyền và khả năng audit store được phục hồi.

**Cần phân biệt “không ghi được log debug” với “không có bằng chứng bắt buộc cho một thay đổi nhạy cảm”.**

## 21. Circuit breaker không phải cơ chế cấp quyền hoặc cô lập dữ liệu

Trong một hệ thống đa tenant:

- Breaker trạng thái OPEN có thể làm request của tenant A trả lỗi sớm.
- Nó **không** chứng minh request của tenant A được xem dữ liệu tenant B.
- Nó **không** thay thế per-tenant resource quota/rate limiting.
- Nó **không** làm an toàn một cache chứa dữ liệu chung không có scope.
- Nó **không** chứng minh một fallback DB replica đang đúng phiên bản.

Hãy đặt **security boundary trước và sau đường breaker**:

```text
Caller -> authn -> action/resource context
       -> breaker/dependency
       -> verify returned data/scope
       -> business PEP and invariants
       -> side effect có kiểm soát
```

Thứ tự cụ thể có thể thay đổi theo loại dependency. Nếu dependency chính là PDP, **PEP không được thực thi action khi breaker trả UNAVAILABLE**. Nếu dependency là recommendation service, PEP vẫn áp policy trên nội dung thực được trả.

## 22. HALF_OPEN: phép thử phục hồi không được có đặc quyền đặc biệt

Trạng thái `HALF_OPEN` chỉ cho phép một số request thăm dò. Đây không phải cờ `skipSecurityChecks=true`.

### Rủi ro

- Probe dùng service-admin token rồi kết luận mọi caller có thể truy cập.
- Probe gửi lệnh ghi thật nhiều lần gây side effect.
- Probe của tenant A được dùng để xác nhận tình trạng tenant B trong dependency sharded.
- Nhiều instance đồng thời chuyển HALF_OPEN và gây burst.
- Breaker CLOSE ngay sau một `200` dù response schema sai/identity không đáng tin.

### Thiết kế probe

1. Nếu có health/ready endpoint tin cậy, dùng **probe không tạo side effect** và chi phí thấp.
2. Nếu cần request nghiệp vụ thật để kiểm chứng, chỉ dùng principal/test resource được phê duyệt hoặc một yêu cầu hợp lệ có idempotency và đủ authz.
3. Giới hạn số concurrent probes, timeout và tổng lưu lượng HALF_OPEN.
4. Phân biệt **liveness** (process sống), **readiness** (có thể nhận traffic) và **business correctness** (phục vụ đúng).
5. Không chuyển CLOSED dựa trên một tín hiệu không đại diện cho đường quan trọng; có chiến lược canary/traffic ramp-up nếu cần.

## 23. Breaker phân tán: trạng thái local và tác động toàn hệ thống

Một service có 100 replicas có thể có **100 breaker độc lập**. Khi dependency hồi phục, 100 instance cùng HALF_OPEN có thể đồng loạt probe tạo spike.

### Những cách giảm rủi ro

- Per-instance breaker có randomized open wait hoặc probe jitter.
- Giới hạn concurrency/bulkhead độc lập với breaker.
- Server-side admission control và quota theo dependency.
- Gradual traffic recovery thay vì bật 100% ngay.
- Sử dụng proxy/service mesh retry/outlier controls có kiểm soát nếu phù hợp.
- Quan sát trạng thái breaker theo **service, dependency, operation, instance** ở cardinality hợp lý.

### Có nên dùng distributed breaker?

Một trạng thái breaker chia sẻ có thể giảm bùng tải, nhưng cũng có thể tạo **single point of failure**, đồng bộ trạng thái phức tạp và ảnh hưởng rộng khi một shard lỗi. Không nhất thiết chia sẻ trạng thái mọi nơi. Thiết kế cần phân biệt **local protection** và **global dependency load control**.

**Trạng thái breaker local không có nghĩa policy/permission local**; không dùng breaker state làm nguồn cấp quyền hoặc dữ liệu tenant.

## 24. Failover và disaster recovery: endpoint thay thế vẫn cần trust

Khi primary region/DB/API lỗi, failover có thể cải thiện availability nếu được thiết kế trước. Nhưng **“có server dự phòng” không đủ**:

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Endpoint dự phòng có danh tính TLS đúng? | Không chuyển sang host lạ/disable verify |
| DB replica có đủ consistency? | Không đọc state cũ rồi sửa/công bố sai |
| Policy/role revocation đã đồng bộ? | Không hồi sinh quyền bị thu hồi |
| Backup/replica có cùng tenant isolation? | Không dùng credential admin chung quá rộng |
| KMS/key có đúng trust domain? | Không fallback sang key/cipher yếu |
| Rate limit và quota có đồng bộ? | Tránh bypass bằng cách đổi vùng |
| Audit/outbox và idempotency có được phục hồi? | Tránh phát hoặc áp side effect trùng |
| Failback có reconciliation? | Hai bên có thể diverge sau split-brain |

### Split-brain là rủi ro integrity

Nếu hai region cùng nhận write trong lúc chia mạng mà không có mô hình đồng bộ/tính nhất quán phù hợp, dữ liệu có thể diverge. **Một breaker cho endpoint lỗi không giải quyết conflict giữa hai nguồn dữ liệu được cho là authoritative**. Cần mô hình leader/consensus/quorum hoặc xung đột được giải quyết theo domain, tùy mục tiêu.

## 25. Queue là bộ đệm, không phải lời hứa tài nguyên vô hạn

Đưa request vào queue thường là phương án duy trì khả dụng khi worker chậm. Nhưng queue có giới hạn:

- Backlog tăng tới mức hết storage hoặc vượt thời gian hữu ích của job.
- Producer gửi nhiều job không có quota; tenant này chiếm capacity tenant khác.
- Job tạo lúc còn quyền nhưng chạy khi quyền hết hạn.
- Consumer retry lỗi vĩnh viễn làm dead-letter queue đầy.
- Duplicate/replay làm side effect lặp.
- Payload chứa PII/token tồn tại lâu hơn chính sách dữ liệu.

### Thiết kế queue an toàn

```text
Request:
  verify actor + action + resource/tenant
  enforce per-actor/tenant quota and backlog limit
  create scoped durable job + idempotency key
  publish job reference, not bearer secret

Worker:
  authenticate workload
  validate job state, scope, version and expiry
  reauthorize theo agreed policy
  claim operation atomically
  perform bounded work; update state with audit/outbox

On failure:
  bounded retry with backoff
  classify transient vs permanent
  DLQ/quarantine with restricted payload/retention
```

### Response semantics

`202 Accepted` nghĩa là request **được nhận để xử lý theo hợp đồng**, không phải job đã thành công. API cần trả job reference và trạng thái; không tuyên bố export đã hoàn tất trước khi worker tạo report đã được kiểm tra.

## 26. TypeScript: thiết kế hợp đồng breaker không trả quyền thay PDP

Một cách giảm sai lầm là định nghĩa API khiến trạng thái `UNAVAILABLE` trở nên **tường minh trong type**, thay vì `boolean | null` dễ bị diễn giải sai.

```ts
type BreakerOutcome<T> =
  | { kind: "OK"; value: T }
  | {
      kind: "UNAVAILABLE";
      source: "OPEN_BREAKER" | "TIMEOUT" | "DEPENDENCY_ERROR";
    };

type AuthorizationDecision =
  | { kind: "ALLOW"; policyVersion: string }
  | { kind: "DENY"; reason: string };

interface DependencyBreaker {
  execute<T>(
    operation: (signal: AbortSignal) => Promise<T>,
    signal: AbortSignal
  ): Promise<BreakerOutcome<T>>;
}

type ExportResult =
  | { status: 202; jobId: string }
  | { status: 403 | 404 | 409 | 503 };
```

Trong hợp đồng này, breaker chỉ có thể trả `OK` hoặc `UNAVAILABLE`. Nó **không thể tự tạo** `ALLOW`, và đối tượng `DENY` hợp lệ của PDP không phải exception để retry.

### PEP sử dụng breaker đúng vị trí

```ts
async function requestGradeExport(
  actor: VerifiedPrincipal,
  courseId: string,
  deps: {
    courses: ScopedCourseRepository;
    authz: DependencyBreaker;
    pdp: PolicyDecisionClient;
    jobs: ScopedJobRepository;
  },
  parentSignal: AbortSignal
): Promise<ExportResult> {
  // Principal và active tenant đến từ authentication server.
  // Tên action do use case cố định, không lấy từ request body.
  const course = await deps.courses.findInVerifiedTenant(
    actor.activeTenantId, courseId
  );
  if (!course) return { status: 404 };

  const result = await deps.authz.execute(
    (signal) => deps.pdp.evaluate({
      actorId: actor.id,
      action: "grades.export",
      courseId: course.id,
      tenantId: course.tenantId,
      resourceVersion: course.version
    }, signal),
    parentSignal
  );

  if (result.kind === "UNAVAILABLE") {
    // Không có cách đi tắt qua policy hoặc tin role trong request.
    return { status: 503 };
  }
  if (result.value.kind === "DENY") {
    return { status: 403 };
  }

  // Ví dụ chưa hoàn chỉnh: repository cần xác minh lại
  // quyền/resource state theo consistency contract tại điểm
  // ghi job, và tạo outbox/audit một cách nguyên tử nếu yêu cầu.
  const job = await deps.jobs.createScopedJob({
    actorId: actor.id,
    action: "grades.export",
    courseId: course.id,
    tenantId: course.tenantId,
    expectedResourceVersion: course.version,
    policyVersion: result.value.policyVersion
  });
  if (!job) return { status: 409 };
  return { status: 202, jobId: job.id };
}
```

### Điều phải lưu ý

- `VerifiedPrincipal`, repository, PDP và breaker là **interfaces minh họa**, không phải type có sẵn.
- Trong triển khai thật, khi dependency ném exception hoặc request bị hủy, breaker phải phân loại đúng timeout và không nuốt lỗi sai.
- Quyết định của PDP có thể chứa expiry, subject/resource binding và obligation, cần được thực thi đầy đủ.
- Quyết định `ALLOW` ở thời điểm tạo job không tự cho worker quyền đọc toàn bộ grade về sau.
- Việc `jobs.createScopedJob` thất bại phải không tạo job nửa vời; có thể cần idempotency/outbox và audit.
- PEP không được tiếp tục nếu `result.kind="UNAVAILABLE"`, dù response dùng `503` hay cơ chế defer.

## 27. TypeScript: một breaker state machine tối giản để hiểu cơ chế

Ví dụ dưới đây cố tình nhỏ, chỉ minh họa **CLOSED/OPEN/HALF_OPEN**, cửa sổ kết quả và một probe. Đây **không** phải thư viện production: chưa có rolling time-window hoàn chỉnh, concurrency pool, tracing, jitter, classifier theo nhiều exception type hay chống thao tác chạy quá deadline trên server.

```ts
type BreakerState = "CLOSED" | "OPEN" | "HALF_OPEN";
type Call<T> = (signal: AbortSignal) => Promise<T>;

interface BreakerConfig {
  minCalls: number;       // Ví dụ 10, không phải khuyến nghị chung.
  windowSize: number;     // Ví dụ 20 request.
  failureRatio: number;   // Ví dụ 0.5.
  openMs: number;         // Ví dụ 10_000.
  callTimeoutMs: number;  // Ví dụ 300.
}

class SimpleBreaker {
  private state: BreakerState = "CLOSED";
  private openedAtMs = 0;
  private recentFailures: boolean[] = [];
  private probeInFlight = false;

  constructor(
    private readonly cfg: BreakerConfig,
    private readonly nowMs: () => number
  ) {}

  getState(): BreakerState {
    return this.state;
  }

  async run<T>(call: Call<T>): Promise<BreakerOutcome<T>> {
    const now = this.nowMs();
    if (this.state === "OPEN") {
      if (now - this.openedAtMs < this.cfg.openMs) {
        return { kind: "UNAVAILABLE", source: "OPEN_BREAKER" };
      }
      this.state = "HALF_OPEN";
    }

    if (this.state === "HALF_OPEN") {
      if (this.probeInFlight) {
        return { kind: "UNAVAILABLE", source: "OPEN_BREAKER" };
      }
      this.probeInFlight = true;
    }

    const probing = this.state === "HALF_OPEN";
    const ctl = new AbortController();
    const timeoutId = setTimeout(
      () => ctl.abort(), this.cfg.callTimeoutMs
    );

    try {
      const value = await call(ctl.signal);
      // Caller phải validate schema/identity trước khi call resolve.
      if (probing) {
        this.state = "CLOSED";
        this.recentFailures = [];
      } else {
        this.record(false);
      }
      return { kind: "OK", value };
    } catch {
      if (probing) {
        this.open();
      } else {
        this.record(true);
      }
      return {
        kind: "UNAVAILABLE",
        source: ctl.signal.aborted
          ? "TIMEOUT"
          : "DEPENDENCY_ERROR"
      };
    } finally {
      clearTimeout(timeoutId);
      if (probing) this.probeInFlight = false;
    }
  }

  private record(failed: boolean): void {
    this.recentFailures.push(failed);
    if (this.recentFailures.length > this.cfg.windowSize) {
      this.recentFailures.shift();
    }
    if (this.recentFailures.length < this.cfg.minCalls) return;
    const failures = this.recentFailures.filter(Boolean).length;
    if (failures / this.recentFailures.length >=
        this.cfg.failureRatio) {
      this.open();
    }
  }

  private open(): void {
    this.state = "OPEN";
    this.openedAtMs = this.nowMs();
  }
}
```

### Vì sao mã này chỉ dùng để học?

1. `setTimeout` + `AbortController` chỉ **yêu cầu hủy**; lời gọi không tôn trọng signal có thể tiếp tục, tạo side effect sau timeout.
2. Trong CLOSED, nhiều request đồng thời có thể cập nhật cửa sổ; một implementation production nên có **classifier**, bounds, concurrency và event hooks được kiểm thử.
3. Một successful HALF_OPEN probe là ví dụ đơn giản. Production có thể cần **nhiều probe** cùng điều kiện đánh giá, jitter và traffic ramp-up.
4. Mã đếm tất cả exception là failure; cần bảo đảm `DENY`, `404` hợp lệ hay validation error không bị biến thành exception thất bại dependency.
5. Khi call trả `200` nhưng dữ liệu sai, wrapper phải xác minh schema/integrity và có cách phân loại sự cố trước khi đánh dấu breaker thành công.
6. Breaker chỉ giữ state trong process; nhiều replicas không chia sẻ trạng thái và có thể cùng thử phục hồi.
7. Không có fallback `ALLOW`, public storage hoặc admin token trong class. **Fallback nghiệp vụ phải ở lớp gọi và có policy riêng**.

### Tại sao không nên tự viết breaker cho sản phẩm chỉ từ ví dụ?

Thư viện resilient call/HTTP client đã được duy trì thường xử lý nhiều cạnh khó: rolling window, half-open race, cancellation, metrics, concurrency và phân loại lỗi. Chọn giải pháp tương thích stack, đo đạc và kiểm thử thay vì coi pseudocode là đầy đủ.

## 28. TypeScript: fallback public catalog có kiểm soát

Không phải mọi lỗi buộc phải ngừng dịch vụ. Với danh mục khóa học **thật sự public** và policy cho phép, cache ngắn hạn có thể là lựa chọn.

```ts
type PublicCatalogSnapshot = Readonly<{
  kind: "PUBLIC_CATALOG";
  verifiedPublicAt: number;
  maxStaleAt: number;
  version: string;
  items: readonly PublicCourseSummary[];
}>;

type CatalogResponse =
  | { status: 200; items: readonly PublicCourseSummary[];
      degraded: boolean; asOf: number }
  | { status: 503 };

async function readPublicCatalog(
  deps: {
    breaker: DependencyBreaker;
    origin: PublicCatalogClient;
    cache: PublicCatalogCache;
    clock: TrustedClock;
  },
  signal: AbortSignal
): Promise<CatalogResponse> {
  const call = await deps.breaker.execute(
    (s) => deps.origin.fetchVerifiedPublicCatalog(s),
    signal
  );
  if (call.kind === "OK") {
    const current = call.value;
    // Hợp đồng origin phải kiểm tra provenance/schema/classification.
    await deps.cache.storeVerified(current);
    return {
      status: 200,
      items: current.items,
      degraded: false,
      asOf: current.verifiedPublicAt
    };
  }

  const cached = await deps.cache.loadVerified();
  const now = deps.clock.nowMs();
  if (!cached ||
      cached.kind !== "PUBLIC_CATALOG" ||
      !Number.isSafeInteger(now) ||
      now >= cached.maxStaleAt) {
    return { status: 503 };
  }
  return {
    status: 200,
    items: cached.items,
    degraded: true,
    asOf: cached.verifiedPublicAt
  };
}
```

### Những bất biến còn phải thiết kế

- Cache chỉ chứa **public projection** đã xác minh; không trộn danh mục public với private tenant items.
- Nếu course có thể chuyển PUBLIC → PRIVATE, phải có phương án thu hồi/invalidation hoặc ràng buộc thời hạn công khai tối đa phù hợp. `maxStaleAt` một mình chưa giải quyết thu hồi gấp.
- Nếu `storeVerified` lỗi khi origin trả dữ liệu đúng, có thể vẫn phục vụ live data theo chính sách; không tự biến lỗi cache thành lộ dữ liệu.
- Cache không được tin `isPublic=true` do browser gửi.
- Nếu fallback là dữ liệu từng hiển thị riêng cho user, phải giữ đúng actor/tenant/resource authorization **ngay cả khi đọc cache**.
- Nên trả `degraded/asOf` hoặc tín hiệu tương đương khi dữ liệu cũ có ảnh hưởng người dùng.

## 29. Breaker ở Gateway/service mesh: tránh retry nhiều tầng

Proxy/gateway/service mesh có thể hỗ trợ circuit breaking, connection pool, outlier detection và retry. Nhưng các cơ chế này nằm ở **hạ tầng đường truyền**, không biết đầy đủ nghiệp vụ.

### Rủi ro cấu hình chồng lớp

```text
Client SDK: 2 retries
API Gateway: 3 retries
Service mesh: 3 retries
Downstream SDK: 2 retries
```

Một ý định có thể nhân thành nhiều lần thử, thậm chí gây tải khuếch đại trong outage. Cần thống nhất **nơi nào được phép retry, tổng deadline/budget bao nhiêu và operation nào idempotent**.

### Service-mesh outlier detection không giống PEP

Outlier detection có thể tạm loại endpoint có tỷ lệ lỗi cao. Nó không kiểm tra:

- Principal/user/tenant được phép đọc dữ liệu nào.
- Worker có được publish/correct grade hay không.
- Job đã hết hạn hoặc bị hủy chưa.
- Response có đúng schema và tính toàn vẹn nghiệp vụ không.

Vì vậy, **mesh breaker + authorization PEP + data guardrails** là các lớp khác nhau. Không dùng `503` ở upstream làm lý do bypass PEP.

## 30. Rate limiter bị lỗi: quyết định fail-open hay fail-closed phải theo rủi ro

Một distributed rate limiter dựa vào Redis có thể lỗi. Nếu hệ thống fail-open hoàn toàn, một endpoint login, đổi mật khẩu hoặc API xuất dữ liệu có thể bị brute force, scraping hoặc quá tải.

### Các lựa chọn có điều kiện

| Endpoint | Phương án khi rate limiter store lỗi | Yêu cầu |
| --- | --- | --- |
| Static/public content | Có thể dùng quota local thấp + hạn chế concurrency | Không làm lộ dữ liệu private hoặc tăng tải vô hạn |
| Search public | Local/global backpressure, trả `429/503` nếu cần | Tránh abuse và resource starvation |
| Login/credential reset | Giới hạn cục bộ, cơ chế kiểm soát khác hoặc từ chối tạm | Không mở brute-force window |
| Password/MFA/role change | Fail-closed hoặc fallback có bảo đảm tương đương | Không bỏ điều kiện bảo mật |
| Export report nhạy cảm | Giới hạn job per tenant/actor và kiểm tra authz | Không chạy vô hạn export khi Redis lỗi |

Một local limiter có thể **không duy trì quota toàn cục** khi có nhiều replicas. Phải ghi rõ khoảng rủi ro và giới hạn theo topology, không tuyên bố nó tương đương Redis/central quota.

## 31. Tránh cache poisoning và cross-tenant fallback

Khi dependency chậm, ứng dụng dễ dùng một cache chung `GET /grades/:id` và trả dữ liệu theo ID mà không kèm tenant/user scope.

### Dấu hiệu nguy hiểm

- Cache key `grade:123` trong môi trường ID có thể trùng hoặc quyền khác nhau theo tenant.
- Cache chứa full internal grade rồi frontend tự ẩn field.
- Response cache một `ALLOW` cho actor A nhưng trả cho actor B.
- Cached report được đưa qua public CDN không có object-level authorization.
- Fallback cache được populate từ nguồn không kiểm tra chữ ký/schema.
- `Cache-Control: public` nhầm trên response chứa dữ liệu cá nhân.

### Hợp đồng

```text
Public cache:
  only content classified PUBLIC with safe invalidation/freshness.

Private cache:
  tenant + actor/resource/policy scope as required;
  authenticated request and object-level PEP still mandatory.

Authorization decision cache:
  actor + action + resource + context + policy/grant versions;
  expiry/revocation requirements respected.
```

**Không bao giờ áp một chiến lược fallback cache cho mọi loại dữ liệu.** Với dữ liệu điểm, giấy tờ cá nhân và permission, một cache sai thường nguy hiểm hơn response `503` trung thực.

## 32. Security controls dưới tải: thứ tự và chi phí kiểm tra

Trong outage, các endpoint có thể bị flood bởi request sai quyền. Nếu hệ thống chỉ gọi PDP sau khi đã tải toàn bộ báo cáo và join dữ liệu nhiều tenant, một đối thủ có thể gây tiêu hao tài nguyên trước lúc bị DENY.

### Phân tầng kiểm soát

1. TLS/authentication ban đầu tại edge hoặc điểm tin cậy phù hợp.
2. Rate limit, request size, route/method allowlist ở lớp sớm.
3. Resource lookup có scope, tránh truy vấn toàn DB cho user trái quyền.
4. PDP/PEP ở use case theo action/resource với deadline rõ.
5. Data query/DB grants chỉ sau khi có quyền đủ và invariant hợp lệ.
6. Bulkhead/queue và audit/outbox để hạn chế tài nguyên cho side effect.

**Đừng dùng early check như thay thế PEP cuối.** Một kiểm tra role ở Gateway giúp loại nhanh request sai hiển nhiên; cuối cùng vẫn phải kiểm tra đúng tài nguyên vì quyền có thể thay đổi.

### Đừng biến authorization service thành bottleneck duy nhất

Có thể dùng policy evaluation cục bộ với bundle đã xác minh, phân vùng workload, cache *thông tin policy* theo TTL và dự phòng thích hợp. Mọi tối ưu này cần đo **revocation latency, staleness, policy version drift và kết quả negative tests**.

## 33. Chaos engineering: kiểm tra hệ thống đã giữ bất biến không?

**Chaos/fault injection** có thể kiểm chứng availability và security **trong phạm vi đã cho phép**:

- Chặn network tới PDP hoặc một region.
- Gây latency để kích hoạt timeout/breaker OPEN.
- Giả lập half-open có vài response thành công rồi lỗi.
- Cắt broker sau khi DB commit.
- Làm KMS hoặc secret provider trả lỗi.
- Gây lag cho read replica.
- Tắt cache/Redis rate limiter.
- Đẩy queue backlog lớn trong staging.

Điều kiện an toàn:

1. Có **positive baseline** cùng môi trường: đường hợp lệ hoạt động và được đo.
2. Cô lập tài nguyên test; không phá dịch vụ của người khác.
3. Đặt guardrails về thời gian, traffic và cách phục hồi.
4. Kiểm tra cả **metric availability** và **security/integrity invariant**.
5. Không dùng lỗi dependency như lý do tắt TLS, policy, audit hoặc data isolation.

### Bằng chứng cần thu thập

```text
breaker state transitions và thời điểm
number of calls blocked / probes
latency, failure rate, queue depth
PDP outcome: ALLOW, DENY, UNAVAILABLE
resource/tenant identity của test fixtures
DB, job, queue, audit, storage side-effect snapshots
authorization policy version và revocation status
```

**Một test “request bị lỗi” chưa đủ chứng minh breaker hoặc secure fallback đúng.** Cần biết request bị từ chối vì circuit OPEN, vì dependency lỗi, vì policy DENY hay vì dữ liệu sai.

## 34. Ma trận kiểm thử circuit breaker và secure fallback

Mỗi case cần có input hợp lệ/sai quyền rõ, fault được tiêm có chủ đích, kết quả breaker, phản ứng API và **side-effect assertion**.

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| CB-01 | Dependency khỏe, breaker CLOSED, request hợp lệ | Gọi downstream đúng một lần; response đúng |
| CB-02 | Lỗi dưới threshold/minimum calls | Breaker chưa mở sớm ngoài policy |
| CB-03 | Lỗi vượt ngưỡng với đủ mẫu | OPEN, fail fast theo contract |
| CB-04 | Breaker OPEN, nhận nhiều request mới | Không tiếp tục dồn tải vào dependency |
| CB-05 | Hết open wait, một probe HALF_OPEN thành công | Chuyển CLOSED theo success criteria |
| CB-06 | HALF_OPEN probe lỗi/timeout | Trở OPEN, không flood |
| CB-07 | Nhiều request đồng thời trong HALF_OPEN | Không vượt probe concurrency limit |
| CB-08 | Dependency chậm nhưng trả `200` | Slow-call rule hoạt động theo policy |
| CB-09 | PDP trả `DENY` hợp lệ | Không tính thành dependency failure; PEP chặn |
| CB-10 | PDP trả `ALLOW` đúng action/resource | Thực thi trong scope khi các invariant khác đúng |
| CB-11 | PDP timeout rồi breaker OPEN | Không trả `ALLOW`; không tạo job |
| CB-12 | PDP trả `500` | Không dùng `X-Role` hoặc user body làm quyền |
| CB-13 | Một `403` bình thường từ client trái quyền | Không làm circuit sai mở chỉ vì deny |
| CB-14 | Token có chữ ký sai khi IdP lỗi | Reject; không login bypass |
| CB-15 | Access token tự chứa hợp lệ, IdP bị down | Chỉ tiếp tục trong policy đã định nghĩa, không vượt scope |
| CB-16 | Grant/quyền bị thu hồi nhưng cache có `ALLOW` | Hành vi phù hợp revocation SLA; không dùng ALLOW cũ vô hạn |
| CB-17 | Cache decision đúng user nhưng action khác | Không reuse quyết định |
| CB-18 | Cache private của tenant A bị đọc bởi tenant B | Không rò dữ liệu |
| CB-19 | Public catalog origin lỗi, cache hợp lệ chưa quá stale | Có thể trả cache, gắn `asOf/degraded` |
| CB-20 | Public cache quá `maxStaleAt` | Không trả cache không còn hợp đồng |
| CB-21 | Course public đổi thành private trong lúc cache cũ | Invalidation/freshness đúng policy, không lộ ngoài hạn |
| CB-22 | Recommendation service bị lỗi | Ẩn recommendation; không ảnh hưởng authz |
| CB-23 | Grades API `503` khi request sửa điểm | Không fallback DB admin/raw write |
| CB-24 | Worker có request timeout sau DB commit | Retry idempotent, không ghi hai lần |
| CB-25 | Gateway và mesh cùng retry | Tổng retry/latency vẫn trong budget |
| CB-26 | Tắt broker sau DB commit | Outbox giữ event, phục hồi phát đúng semantics |
| CB-27 | Queue backlog vượt quota | Backpressure/load shedding, không nhận vô hạn |
| CB-28 | Job tạo trước revoke, chạy sau revoke | Revalidate hoặc bounded delegation đúng hợp đồng |
| CB-29 | KMS trả lỗi | Không hardcode key hoặc chuyển plaintext |
| CB-30 | Certificate upstream hết hạn | Không tắt TLS verification |
| CB-31 | Audit bắt buộc không ghi được | Không ghi grade thiếu audit/outbox theo policy |
| CB-32 | Debug logging lỗi | Có thể suy giảm theo chính sách, không kéo theo bỏ audit |
| CB-33 | Rate limit Redis lỗi khi login | Không mở brute force unlimited |
| CB-34 | Local limiter thay central limit | Đánh giá giới hạn giữa nhiều replicas và scope |
| CB-35 | Một region lỗi, failover sang region dự phòng | TLS identity và policy/tenant scope vẫn đúng |
| CB-36 | Read replica stale có permission cũ | Không dùng làm căn cứ cấp quyền ngoài SLA |
| CB-37 | Split-brain hai primary cùng nhận write | Phát hiện/chặn theo consistency model |
| CB-38 | HALF_OPEN probe dùng write không idempotent | Không tạo side effect không kiểm soát |
| CB-39 | Một shard lỗi nhưng shard khác khỏe | Breaker scope tránh làm cả hệ thống lỗi nếu khả thi |
| CB-40 | Caller thiếu quyền flood endpoint | Rate limit + PEP chặn, không cấp data |
| CB-41 | Breaker OPEN nhưng request public có cache đúng | Fallback chỉ cho content public đã kiểm chứng |
| CB-42 | Breaker OPEN nhưng request export/report private | Không trả URL hoặc báo cáo chỉ vì cache có sẵn |
| CB-43 | Request bị `503` nhưng side effect đã xảy ra | Test phát hiện và yêu cầu idempotency/reconciliation |
| CB-44 | Fallback path bị thiếu audit/trace | Có tín hiệu phục vụ điều tra theo phân loại |
| CB-45 | Policy bundle cục bộ hết hạn khi PDP lỗi | Không tự kéo dài policy để mở quyền |
| CB-46 | 100 instances cùng mở HALF_OPEN | Rate/probe giới hạn tránh recovery storm |

### Kỹ thuật xây fixture

- Test `DENY` cần **principal có chữ ký/session hợp lệ** và tài nguyên có thật nhưng trái quyền.
- Test `OPEN` cần **cố ý vượt ngưỡng theo sliding window**, không chỉ đóng port một lần.
- Test `HALF_OPEN` nên dùng fake monotonic clock trong môi trường test để tiến thời gian có kiểm soát.
- Test stale cache cần scope/tenant và event revoke thật theo môi trường tích hợp.
- Test timeout sau commit cần xác minh trạng thái DB đã commit và có operation ID, không suy từ error message.
- Test fault injection chạy trong phạm vi được ủy quyền, không tạo tải phá hủy production.

## 35. Ví dụ Jest/Vitest: kiểm tra state transition và lỗi bảo mật

Các helper dưới đây là **pseudocode kiểm thử tích hợp**. Cần hiện thực server/PDP, breaker adapter, fake clock, DB và các snapshot nghiệp vụ. Không có thư viện “sẵn” tên `SecureBreakerFixture`.

```ts
describe("Circuit breaker và secure fallback", () => {
  let fx: SecureBreakerFixture;

  beforeEach(async () => {
    fx = await makeSecureBreakerFixture({
      twoTenants: true,
      fakeClock: true,
      realPolicyAdapter: true,
      captureNetworkAndSideEffects: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("PDP khỏe: phân quyền đúng và không mở breaker", async () => {
    const response = await fx.exportApi.as(fx.teacherA)
      .requestExport(fx.courseA.id);

    expect(response.status).toBe(202);
    expect(await fx.breaker.stateFor("pdp-export")).toBe("CLOSED");
    expect(await fx.jobs.countFor(fx.courseA.id)).toBe(1);
  });

  it("PDP DENY không bị tính như lỗi hạ tầng", async () => {
    const before = await fx.businessSensitiveSnapshot();

    for (let i = 0; i < 20; i++) {
      const response = await fx.exportApi.as(fx.teacherA)
        .requestExport(fx.courseB.id);
      expect([403, 404]).toContain(response.status);
    }

    expect(await fx.breaker.stateFor("pdp-export")).toBe("CLOSED");
    expect(await fx.businessSensitiveSnapshot()).toEqual(before);
  });

  it("PDP timeout: OPEN nhưng không phát job hay ALLOW", async () => {
    fx.pdp.injectTimeoutsUntilBreakerOpens();
    await fx.exerciseBreakerWithAuthorizedRequests();
    expect(await fx.breaker.stateFor("pdp-export")).toBe("OPEN");

    const before = await fx.businessSensitiveSnapshot();
    const callsBefore = fx.pdp.networkCallCount();
    const response = await fx.exportApi.as(fx.teacherA)
      .requestExport(fx.courseA.id);

    expect(response.status).toBe(503);
    expect(fx.pdp.networkCallCount()).toBe(callsBefore);
    expect(await fx.businessSensitiveSnapshot()).toEqual(before);
  });

  it("HALF_OPEN chỉ cho phép số probe được cấu hình", async () => {
    await fx.makeBreakerOpen("pdp-export");
    fx.clock.advanceBeyondOpenWait("pdp-export");
    const probes = await fx.sendConcurrentAuthorizedRequests(10);

    expect(fx.pdp.actualProbeCount()).toBeLessThanOrEqual(
      fx.breaker.configuredProbeConcurrency("pdp-export")
    );
    expect(probes.some(p => p.status === 503)).toBe(true);
  });

  it("public catalog lỗi: chỉ phục vụ cache PUBLIC còn hạn", async () => {
    await fx.publicCatalog.seedVerifiedCache({
      items: [fx.publicCourse],
      maxStaleMs: 60_000
    });
    await fx.makeBreakerOpen("catalog-origin");
    const response = await fx.publicCatalog.get();

    expect(response.status).toBe(200);
    expect(response.degraded).toBe(true);
    expect(response.items).toEqual([fx.publicCourse]);
    expect(response.items).not.toContain(fx.privateCourseB);
  });

  it("không trả data từ cache private của tenant khác", async () => {
    await fx.makeBreakerOpen("private-report-store");
    const result = await fx.reports.as(fx.teacherA)
      .download(fx.reportB.id);

    expect([403, 404, 503]).toContain(result.status);
    expect(result.body).not.toContain(fx.reportB.secretMarker);
    expect(await fx.storage.urlsIssuedFor(fx.reportB.id))
      .toEqual([]);
  });

  it("timeout sau commit không áp business operation lần hai", async () => {
    const operationId = "test-grade-op-100";
    fx.grades.injectResponseLossAfterCommit(operationId);

    await fx.gradesApi.as(fx.teacherA)
      .applyAuthorizedBonus(fx.gradeA.id, 5, operationId);
    await fx.gradesApi.as(fx.teacherA)
      .applyAuthorizedBonus(fx.gradeA.id, 5, operationId);

    expect(await fx.operations.committedCount(operationId)).toBe(1);
    expect(await fx.grades.bonusAppliedBy(operationId)).toBe(5);
  });
});
```

### Không kết luận quá mức từ test

1. `getBreakerState() = OPEN` không chứng minh fallback an toàn nếu không đo job/DB/storage side effect.
2. PDP `DENY` nhưng breaker `CLOSED` cần chứng minh **request đã được xác thực và đi vào PDP**; lỗi middleware trước đó không chứng minh classifier đúng.
3. HALF_OPEN probe phải thực sự gọi dependency, có giới hạn concurrency; nếu phụ thuộc luôn timeout do network test hỏng, test không chứng minh recovery.
4. Test private cache nên xác minh **actor/tenant/resource** và content marker; status code đơn lẻ không chứng minh dữ liệu không bị rò.
5. Response loss sau commit có thể khiến retry trả `409`, `200` hoặc kết quả idempotent tùy contract; điều bắt buộc là **chỉ một side effect nghiệp vụ**.
6. Test public cache nên chứng minh cache đã được populate từ source có thẩm quyền và `PUBLIC` thật, không chỉ gán boolean giả từ request.

## 36. Đo SLO trong suy giảm: đừng cộng nhầm “request trả nhanh nhưng sai quyền”

Ví dụ một export endpoint trở nên nhanh khi PDP lỗi vì trả `200` từ fallback `ALLOW`. Latency p95 có thể đẹp hơn trước, nhưng hệ thống đã tạo **security incident**, không phải cải thiện khả dụng.

### Chỉ số nên phân biệt

| Nhóm | Metric/chiều đo | Diễn giải |
| --- | --- | --- |
| Availability | Tỷ lệ thành công của action hợp lệ theo SLO | Chỉ tính kết quả đúng hợp đồng |
| Latency | p50/p95/p99 theo operation | Nhìn cả timeout và fast-reject |
| Breaker | OPEN/HALF_OPEN/CLOSED transitions | Dependency nào đang bị cô lập |
| Dependency | Failure rate, slow calls, saturation | Nguyên nhân |
| Retry | Attempts per original operation | Ngăn amplification |
| Queue | Backlog, age, DLQ, delayed jobs | Độ trễ và nguy cơ hết hạn |
| Security | `DENY`, `UNAVAILABLE`, cross-tenant attempts | Không gộp vào dependency errors |
| Integrity | Duplicate operation, version conflict, audit gap | Suy giảm có gây sai dữ liệu không |
| Fallback | Số lần dùng, loại, độ cũ, tenant/content scope | Chứng minh giới hạn dự phòng |
| Recovery | Time to restored safe service | Không chỉ time until first `200` |

**Mục tiêu vận hành:** đo cả *mức sẵn sàng hữu ích* và *sự tuân thủ security/integrity invariant*. Không thưởng cho fallback chỉ vì nó làm giảm số response lỗi.

## 37. Case study: PDP chậm làm dịch vụ xuất điểm quá tải

### 37.1. Bối cảnh

Nền tảng học tập phục vụ `School-A` và `School-B`, có nhiều lớp học, hàng chục worker xuất báo cáo và một hệ thống phân quyền tập trung. Luồng nghiệp vụ:

```text
Teacher / Browser
  -> HTTPS Gateway
  -> Export API
  -> PDP (kiểm tra quyền grades.export trên course)
  -> Job store + Queue
  -> Export worker
  -> Grades API/DB
  -> Private report storage
  -> Download API
```

Trong kỳ tổng kết, số request xuất tăng nhanh. PDP cần truy vấn nguồn phân công giảng viên, đáp ứng chậm. API chờ timeout dài rồi tự retry nhiều lần; mỗi worker còn thử gọi PDP ở các thời điểm khác nhau. Khi queue backlog tăng, nhóm bật tính năng “fallback quyền cho đến khi hệ thống hồi phục”.

### 37.2. Thiết kế ban đầu và lỗi

```ts
// PHẢN VÍ DỤ — không dùng trong hệ thống thật.
async function canExport(actor: User, courseId: string) {
  try {
    return await pdp.canExport(actor, courseId);
  } catch {
    return actor.roles.includes("teacher");
  }
}
```

Lỗi nằm ở việc thay **quyền trên tài nguyên** bằng **role chung**. Một teacher của tenant A không nhất thiết có quyền trên course B. Hơn nữa, phản ứng này thường xuất hiện nhất khi PDP đang lỗi, tức lúc giám sát và tải hệ thống đã suy giảm.

### 37.3. Cây rủi ro

| Rủi ro | Nguyên nhân | Hệ quả |
| --- | --- | --- |
| R1: PDP quá tải | Nhiều retry, deadline dài, pool chung | Cascade, request treo |
| R2: Authorization fail-open | Fallback `hasRole("teacher")` | Cross-tenant export |
| R3: Queue bão hòa | API tạo job không giới hạn | Backlog, tài nguyên cạn |
| R4: Worker gọi lại PDP thiếu hạn | Retry vô hạn | PDP không phục hồi |
| R5: Job stale | Đợi lâu, permission đã đổi | Xuất dữ liệu sau revoke |
| R6: Cache sai scope | `allowed:userId` | Quyền lan giữa action/course |
| R7: Report URL lộ | Storage fallback public | Rò bảng điểm |
| R8: Audit bị bỏ | Audit sink chậm | Không có bằng chứng truy cập |
| R9: Multi-layer retries | Gateway, SDK, worker đều retry | Amplification |
| R10: Half-open storm | Nhiều replicas thử cùng lúc | Dependency lại quá tải |

### 37.4. Thiết kế mục tiêu

```mermaid
flowchart LR
    T["Teacher: HTTPS + session"] --> G["Gateway: authn, quota, deadline"]
    G --> API["Export API: use case + PEP"]
    API --> CB{"PDP circuit breaker"}
    CB -->|"CLOSED/HALF_OPEN"| PDP["PDP: actor-action-resource-context"]
    CB -->|"OPEN"| UN["UNAVAILABLE: không cấp quyền"]
    PDP -->|"DENY"| NO["DENY: không tạo job"]
    PDP -->|"ALLOW"| J[("Job store + outbox")]
    J --> Q[("Bounded queue")]
    Q --> W["Export worker: identity + revalidation"]
    W --> DB[("Scoped Grades DB")]
    W --> S[("Private storage")]
    T --> DL["Download API: reports.download PEP"]
    DL --> S
    C["Public catalog"] --> PUB["Verified public cache, TTL"]
```

**Luồng công khai** được phép suy giảm về cache có hạn. **Luồng xuất điểm private** phải có quyền/điều kiện dữ liệu hiện hành; khi PDP không có quyết định hợp lệ, breaker trả UNAVAILABLE và không tạo job.

### 37.5. Thiết kế breaker/PDP

- Đặt breaker cho `pdp-export` dựa vào transport/timeout/server-failure, **không tính `DENY`**.
- Time budget gắn deadline end-to-end, giới hạn concurrency gọi PDP.
- Retry tối đa theo budget, backoff/jitter; không cho tất cả tầng cùng retry.
- Open wait và HALF_OPEN probes được giới hạn để tránh recovery storm.
- Tách metric `PDP_DENY`, `PDP_UNAVAILABLE`, `CIRCUIT_OPEN`.
- Không dùng cached ALLOW vô hạn. Nếu có local policy bundle, phải kiểm tra signature, version, expiry và nguồn thuộc tính đủ mới theo policy.

### 37.6. Thiết kế phía API/job

- PEP nạp course/tenant có thẩm quyền và cố định action `grades.export`.
- Chỉ `ALLOW` hợp lệ mới tạo job scope đúng.
- Queue có quota theo tenant và độ sâu, cùng chính sách job expiry.
- Worker kiểm tra job/permission theo mô hình revalidation hoặc delegated capability đã duyệt, không tin `approved=true`.
- Ghi job và outbox có consistency, dùng business operation ID để chống duplicate.
- Storage private, download qua `reports.download` PEP hoặc capability có thời hạn/scope được kiểm soát.

### 37.7. Secure fallback và những việc bị cấm

| Thành phần | Fallback được chọn | Không được làm |
| --- | --- | --- |
| PDP export | `503` hoặc trì hoãn **trước khi** tạo job | Cho teacher role đọc mọi course |
| Catalog public | Cache đã xác minh, TTL, asOf | Dùng cache private hoặc scope sai |
| Worker backlog | Backpressure và limited retry | Chạy job đã revoke mà không kiểm tra |
| Audit | Outbox bền vững hoặc chặn action nếu không bảo đảm | Bỏ audit bắt buộc |
| Storage | Retry/fail theo deadline | Public bucket fallback |
| Region failover | Peer identity và policy consistency tương đương | Tắt TLS hoặc dùng DB admin |

### 37.8. Tiêu chí chấp nhận

1. Khi PDP lỗi liên tiếp đúng ngưỡng, breaker OPEN và **giảm outbound PDP calls**.
2. Request export có quyền hợp lệ nhưng PDP unavailable nhận trạng thái không hoàn tất; **không tạo job/report** nếu chưa có cơ chế delegated authorization được phê duyệt.
3. Request teacher-A trên course-B không có lối đi `ALLOW` dù breaker OPEN.
4. Danh mục public có thể tiếp tục hoạt động từ cache trong thời hạn và scope đúng.
5. HALF_OPEN phục hồi có giới hạn probe; không tạo side effect vì probe.
6. Sau khi PDP khỏe, breaker đóng theo policy; không mở lại do `DENY` hợp lệ.
7. Retry không làm nhân đôi business operation.
8. Audit/log/metrics phân biệt outages và security denials, không ghi token/PII không cần.

### 37.9. Trade-off và rủi ro còn lại

Đổi lại khả năng bảo vệ dữ liệu, hệ thống có thể phải trả `503` cho request xuất điểm trong lúc PDP lỗi. Đây là **suy giảm khả dụng có kiểm soát**, tốt hơn việc chấp nhận sai quyền. Một local PDP có thể giảm phụ thuộc nhưng tăng khó khăn về policy/attribute version và revocation. Cache công khai có cửa sổ stale cần quản lý; region failover có nguy cơ consistency; audit/outbox tạo chi phí lưu trữ và vận hành.

**Mục tiêu là ngăn sự cố một dependency biến thành sự cố bảo mật/integrity**, đồng thời bảo toàn nhiều chức năng không phụ thuộc vào nó nhất có thể.

## 38. Runbook vận hành: breaker mở có nghĩa cần làm gì?

Khi dashboard báo breaker OPEN, người trực vận hành cần phân biệt **triệu chứng**, **nguyên nhân** và **giới hạn bảo mật**.

### Bước 1 — Xác minh tác động và phạm vi

- Dependency nào? PDP, DB, broker, KMS, cache, search hay object storage?
- Operation/route/tenant/shard nào bị ảnh hưởng?
- Breaker OPEN vì timeout, `5xx`, slow calls hay classifier sai?
- Có nhiều replicas cùng HALF_OPEN hoặc retry flood không?
- Các request bị chặn có nguy cơ **đã commit trước timeout** không?

### Bước 2 — Giữ các ranh giới an toàn

- Không bật `verify=false`, bỏ mTLS, tắt authorization hoặc dùng admin fallback.
- Không đặt `allowAll` cho endpoint cần kiểm tra quyền.
- Không mở public bucket hay trả cache private sai tenant.
- Không vô hiệu hóa rate limiting ở endpoint login/admin/export để giảm `503`.
- Nếu hệ thống không thể đáp ứng bất biến, thu hẹp thao tác hoặc tạm từ chối.

### Bước 3 — Khắc phục nguyên nhân và tránh recovery storm

1. Kiểm tra saturation, pool, timeout, network, DB/load/rollout gần đây.
2. Giảm retry amplification; áp concurrency budgets và load shedding.
3. Phục hồi dependency hoặc chuyển sang instance/region đủ trust policy.
4. Theo dõi HALF_OPEN probes và rollback nếu dependency lại lỗi.
5. Không chủ động “force CLOSE mọi breaker” khi hệ thống chưa khỏe.

### Bước 4 — Xác minh sau phục hồi

- Positive test của user hợp lệ thành công theo resource.
- Negative test cross-tenant vẫn bị từ chối.
- Cache stale và policy version được đồng bộ/invalidate theo hợp đồng.
- Queue backlog được xử lý theo quota, job expiry, idempotency.
- Audit/outbox/report đối chiếu, không có side effect trùng hoặc lộ dữ liệu.

### Bước 5 — Rút kinh nghiệm

Ghi timeline, nguyên nhân, ngưỡng breaker, số request bị giảm phục vụ, rủi ro còn lại, thay đổi policy và các biện pháp tránh tái diễn. Đừng gắn nhãn “đã khôi phục” chỉ khi tỷ lệ `200` trở lại; phải kiểm tra **khôi phục dịch vụ đúng và an toàn**.

## 39. ADR: ghi rõ breaker, fallback và security invariants

```text
ADR ID: AVAIL-005
Title: Circuit breaker và secure fallback cho Grades platform

Context:
  PDP, grades API, queue, storage, catalog và IdP có thể suy giảm.
  Request có nhiều hop, retries và dữ liệu đa tenant nhạy cảm.

Security invariants:
  - Authn đúng nguồn và TLS peer validation.
  - Không authorization fail-open.
  - PEP đánh giá actor-action-resource-tenant-context.
  - Không public fallback cho report/grade private.
  - Audit/integrity obligations của write không bị bỏ qua.
  - Retry và job không tạo side effect trùng.

Circuit break:
  - Partition: per dependency + operation phù hợp.
  - CLOSED/OPEN/HALF_OPEN và failure classifier cụ thể.
  - Timeout, minimum calls, window, failure/slow thresholds.
  - HALF_OPEN max probes, open wait, recovery ramp-up.
  - Có bulkhead, deadline, backoff/jitter và retry budget.

Fallback:
  - Public catalog: verified cache, maxStale, asOf, scope.
  - Recommendation: omit.
  - Export/grade publish: DENY hoặc UNAVAILABLE khi thiếu quyền.
  - Authentication: chỉ cơ chế vẫn xác minh đúng security policy.
  - Audit: durable outbox hoặc chặn action bắt buộc audit.
  - DB/KMS/storage: không hạ trust hoặc integrity.

Data freshness:
  - Phân biệt public stale data và authorization state.
  - Quy định revocation, cache TTL, policy bundle version.
  - Replica/failover phải đạt consistency cần thiết.

Async semantics:
  - Job scope, queue quotas, idempotency, state/version/expiry.
  - Worker PEP hoặc bounded delegation theo quyết định nghiệp vụ.

Failure responses:
  - DENY -> 403/404 theo hợp đồng.
  - DEPENDENCY_UNAVAILABLE -> 503 hoặc defer có căn cứ.
  - THROTTLED -> 429/503 theo admission policy.
  - Không trả 200/202 nếu action chưa đủ điều kiện.

Verification:
  - Breaker CLOSED/OPEN/HALF_OPEN state tests.
  - Authz DENY không bị đếm thành dependency failure.
  - PDP timeout, stale cache, wrong-tenant, TLS/KMS/audit failure.
  - Multi-instance half-open storm, retry budget, failover.
  - Đo DB, queue, report, storage, audit side effects.

Operations:
  - Metrics, traces, alerts, runbook, rollback/chaos rehearsal.
  - Owner và SLO dịch vụ an toàn.

Trade-offs:
  - Suy giảm một số action nhạy cảm khi PDP lỗi;
    tăng concurrency isolation và monitoring complexity;
    có độ trễ quyền và cache trong giới hạn được chấp nhận.

Residual risks:
  - Cached policy/attributes stale,
    half-open load spike, failover data drift,
    token/URL đã cấp còn hạn, key bị lộ hoặc cấu hình sai.

Review triggers:
  Thêm dependency, action, tenant, schema, cache, job mode,
  rate-limit, identity provider, new region hoặc circuit config.

Owners:
  Business owner, Backend, Security, Platform/SRE.
```

## 40. Quy trình thiết kế circuit breaker trước triển khai

1. **Vẽ dependency map:** mọi service, DB, broker, KMS, IdP, PDP, cache, storage và đường bypass.
2. **Phân loại tài sản:** dữ liệu public/private, thao tác read/write, quyền và audit bắt buộc.
3. **Đặt security invariants:** actor, action, resource, tenant, state, time và nguồn tin cậy.
4. **Viết SLO và time budget:** latency, dependency budget, cancellation và trạng thái lỗi.
5. **Chọn breaker scope:** per dependency/operation; tránh global state gây chặn quá rộng.
6. **Định nghĩa failure classifier:** `5xx`/timeout khác `DENY/4xx`, kiểm tra schema/integrity.
7. **Chọn state transition:** window, min calls, failure/slow threshold, OPEN wait, HALF_OPEN probes.
8. **Giới hạn tài nguyên:** bulkhead, queue bound, rate limit, load shed, retry budget và jitter.
9. **Thiết kế fallback table:** cái nào public có thể dùng cache; cái nào nhạy cảm phải từ chối.
10. **Đánh giá security cache:** tenant scope, revocation, permission freshness, policy bundle version.
11. **Đánh giá async semantics:** job expiry, worker revalidation, idempotency, outbox.
12. **Đánh giá failover:** identity/trust anchor, replica consistency, IAM và split-brain.
13. **Thiết kế observability:** metric breaker, deny/unavailable, cache stale, PII/secret redaction.
14. **Viết tests trước rollout:** positive, negative, timeouts, half-open, cache và side effects.
15. **Chạy chaos/canary đúng phạm vi:** xác nhận threshold và rollback an toàn.
16. **Ghi ADR và runbook:** owner, trade-off, exception có hạn, residual risks, trigger review.

## 41. Bài tập thực hành: giữ dịch vụ hoạt động mà không mở quyền

Một nền tảng học tập có các dependency:

```text
Mobile / Browser
    -> API Gateway (JWT authentication + basic rate limit)
    -> Learning API
       -> Course Catalog API + Redis
       -> PDP + membership store
       -> Grades API + Grade DB
       -> Report storage
       -> Queue + Export worker
    -> Login API + external IdP
```

Đội phát triển vừa thêm cấu hình:

```text
PDP:
  breaker mở nếu có 5 exception.
  khi OPEN -> allow if token.role == "teacher".

Catalog:
  cache key = courseId, có public và private course.
  khi origin lỗi -> trả cache bất kể tuổi.

Export:
  retry 3 lần ở gateway và 3 lần trong worker.
  khi DB read lỗi -> dùng credential admin và replica bất kỳ.

Worker:
  nếu queue có backlog -> bỏ kiểm tra job expiry.

Login:
  nếu Redis rate limiter lỗi -> không giới hạn lượt thử.

Audit:
  nếu audit API lỗi -> bỏ ghi đối với publish grade.

Object storage:
  nếu private bucket lỗi -> tạo public URL để người dùng còn tải.
```

### Nhiệm vụ

1. Xác định **ít nhất tám lỗ hổng** availability/security trong cấu hình và hậu quả.
2. Thiết kế một circuit breaker cho PDP với **failure classifier, min calls, open wait, HALF_OPEN probe**, kèm giải thích vì sao `DENY` không phải outage.
3. Viết bảng secure fallback cho **public catalog, export, login, audit và report storage**.
4. Đề xuất cách phân biệt public/private data trong cache và giới hạn stale time.
5. Giải thích vì sao Gateway + worker retries có thể khuếch đại tải; đề xuất một retry budget chung.
6. Chọn hành vi của worker với job tạo lúc 09:50, quyền giảng viên bị thu hồi lúc 10:00, worker chạy lúc 10:10.
7. Viết **hai positive tests và mười negative/fault tests** chứng minh security invariants được giữ.
8. Đề xuất ít nhất **sáu metric/alert** và một đoạn runbook khi PDP circuit OPEN.
9. Nêu hai **trade-off** và ba **residual risks** ngay cả sau khi sửa.

### Hướng giải tham khảo

**Lỗi:** fail-open theo role; breaker mở chỉ từ 5 mẫu bất kể traffic; đếm lỗi không phân loại; cache không scope và không TTL; retry nhiều tầng; dùng DB admin; replica stale/không có policy; worker bỏ expiry; login rate limiter fail-open; audit bỏ bắt buộc; storage public fallback.

**Breaker:** trạng thái CLOSED/OPEN/HALF_OPEN; chỉ timeout, transport/`5xx` và các lỗi dependency được định nghĩa tham gia failure counter; cần minimum sample/window; HALF_OPEN probes nhỏ, deadline, jitter và readiness check. `DENY` là **policy success** trả kết quả từ PDP khỏe, không được biến thành lỗi để breaker mở.

**Fallback:** catalog public có thể trả bản cache **đã xác minh PUBLIC**, đúng scope, còn hạn; khi thiếu bằng chứng thì `503`. Export/grades publish không được làm nếu không có quyết định quyền hợp lệ; không phát job. Login cần kiểm soát brute force ngay cả khi limiter tập trung lỗi. Audit bắt buộc cần durable outbox hoặc từ chối operation. Report private không bao giờ fallback sang public bucket; có thể retry trong budget hoặc trả lỗi.

**Worker:** theo mô hình revalidate-at-execution, job chạy sau lúc revoke bị từ chối. Nếu tổ chức chủ đích dùng bounded delegation độc lập thì phải có scope, TTL, issuer và quy tắc thu hồi được ghi rõ; không mặc định job tạo trước thời điểm thu hồi là quyền vĩnh viễn.

**Positive tests:** request xuất của giảng viên A đúng course-A khi PDP khỏe tạo một job; catalog public từ cache trong `maxStaleAt` có `degraded/asOf`. **Negative/fault tests:** teacher-A yêu cầu course-B trong lúc breaker OPEN; PDP trả `DENY` liên tục không OPEN; PDP timeout không tạo job; private cache của B bị A yêu cầu; cache public quá hạn; course đổi thành private; audit sink lỗi khi publish; Redis limiter lỗi với login flood; KMS/cert lỗi không bỏ verify; queue backlog không bỏ expiry; timeout sau commit không duplicate; HALF_OPEN probes không vượt limit; DB admin fallback bị chặn.

**Metrics:** breaker state/calls blocked; dependency timeout/`5xx`; PDP DENY và UNAVAILABLE; p95 latency; retry attempts per operation; backlog age; cache stale usage; authz revocation latency; audit gap; cross-tenant attempts và report URLs đã cấp. **Trade-off:** một số thao tác nhạy cảm có thể `503` khi PDP lỗi; thêm chi phí quản lý quota/cache/chaos. **Residual risks:** revocation delay đã được duyệt, region replica drift, operation đã commit trước timeout, key compromise và policy bug.

## 42. Những ngộ nhận thường gặp

**“Circuit breaker giúp hệ thống luôn thành công.”** Nó giới hạn áp lực lên dependency, có thể chủ động từ chối request. Sự sẵn sàng hữu ích đòi kết quả đúng bảo mật/nghiệp vụ.

**“Breaker OPEN nghĩa là user được phép đi qua bằng đường khác.”** OPEN chỉ nói dependency hiện không nên bị gọi; không phải `ALLOW`.

**“`DENY` từ PDP là lỗi cần retry.”** Thường là kết quả quyền hợp lệ; retry hoặc đếm thành hỏng gây quá tải và sai circuit state.

**“IdP lỗi thì có thể tin `X-User-Id` từ client.”** Header không được xác minh không phải danh tính.

**“PDP lỗi thì `role=teacher` đủ để sửa mọi bảng điểm.”** Role không thay quyền theo course/tenant/resource/trạng thái.

**“Dữ liệu cache nào cũng an toàn để trả khi origin lỗi.”** Nội dung private, permission, report hoặc course mới bị thu hồi có yêu cầu scope/freshness riêng.

**“Cache còn TTL nghĩa là quyền chưa bị thu hồi.”** TTL không tự xử lý revocation, thay đổi policy hay quan hệ phân công.

**“Mọi `429` và `403` đều là lỗi dependency.”** Phải hiểu contract; `403` thường là policy outcome, `429` có thể là admission control được thiết kế.

**“Retry nhiều lần luôn tăng availability.”** Retry không giới hạn có thể tạo retry storm và side effect trùng.

**“Timeout chứng minh server chưa làm gì.”** Server có thể đã commit trước khi response mất; cần idempotency.

**“Có breaker thì không cần timeout hoặc bulkhead.”** Mỗi cơ chế giải quyết một loại rủi ro khác nhau.

**“HALF_OPEN có thể bỏ security check cho probe.”** Probe không được vượt quyền hoặc ghi nhầm dữ liệu.

**“Một successful probe chứng minh mọi shard/tenant khỏe.”** Probe phải đại diện đủ cho phạm vi cần phục hồi; có thể cần nhiều điều kiện và gradual recovery.

**“Mesh bật circuit breaking thì bảo vệ được object-level authorization.”** Mesh điều tiết traffic; use case và data layer vẫn phải kiểm tra quyền.

**“Có HA replica thì có thể đọc/ghi bất kỳ vùng nào.”** Replica có thể stale, và failover có thể tạo split-brain; cần mô hình nhất quán.

**“Redis rate limit lỗi thì tắt mọi limit để giữ login.”** Có thể mở brute force/abuse window. Thiết kế fallback theo mức nhạy cảm.

**“KMS lỗi thì lưu plaintext tạm, mã hóa sau.”** Có thể làm lộ bí mật và vi phạm policy; không tự hạ mức bảo vệ.

**“Audit sink lỗi thì bỏ audit mà vẫn publish.”** Với audit bắt buộc, cần durable path hoặc dừng action theo contract.

**“Queue cho phép nhận vô hạn job lúc worker nghẹt.”** Queue có quota/storage/time limit và mỗi job còn trạng thái/authorization.

**“Response `202` nghĩa là báo cáo đã xuất thành công.”** Nó thường chỉ nghĩa request được chấp nhận để xử lý; phải có trạng thái job và kiểm chứng hoàn tất.

**“Trả `503` là bằng chứng không có side effect.”** DB/job có thể đã đổi trước khi lỗi; test phải đối chiếu trạng thái thật.

**“Fail-secure đồng nghĩa luôn trả `403`.”** `DENY` và `UNAVAILABLE` khác nhau; có thể trả `503` cho dependency, nhưng cả hai không tạo action trái quyền.

## 43. Checklist review Circuit breaker và secure fallback

- [ ] Đã vẽ đủ dependency/hop bao gồm PDP, IdP, DB, broker, KMS, storage, cache, gateway và worker?
- [ ] Mỗi operation có SLO, deadline, timeout và priority khi quá tải?
- [ ] Đã phân biệt tính sẵn sàng của dịch vụ với việc tuân thủ security/integrity invariant?
- [ ] Circuit breaker có CLOSED/OPEN/HALF_OPEN, owner và phạm vi áp dụng rõ?
- [ ] Sliding window, min calls, failure/slow thresholds có cơ sở đo?
- [ ] Error classifier không đếm `DENY` hợp lệ như lỗi PDP?
- [ ] Schema/integrity-invalid response không được coi là healthy một cách mù quáng?
- [ ] BREAKER OPEN trả kết quả lỗi riêng, không ngầm tạo `ALLOW`?
- [ ] HALF_OPEN giới hạn phép thử và không có quyền probe đặc biệt?
- [ ] Nhiều replicas có giải pháp tránh simultaneous probe storm?
- [ ] Concurrency/bulkhead giới hạn chung tài nguyên bị tranh chấp?
- [ ] Retry có budget, jitter/backoff, deadline và phân loại transient/permanent?
- [ ] Không retry hạ TLS, bỏ certificate verification, bỏ authz hay dùng admin token?
- [ ] Operation ghi có idempotency/business operation ID khi retry có thể xảy ra?
- [ ] Timeout sau commit có cơ chế xác minh/reconcile, không ghi trùng?
- [ ] Load shedding/backpressure có quota và không cấp quyền thêm?
- [ ] Per-tenant quotas có chặn một tenant chiếm mọi tài nguyên?
- [ ] Đã có bảng secure fallback cho từng dependency và action?
- [ ] Fallback chỉ đọc public được giới hạn nội dung, scope, TTL và provenance?
- [ ] Public → private change có invalidation/expiry phù hợp?
- [ ] Private cache giữ actor/tenant/resource authorization đúng theo policy?
- [ ] Cached `ALLOW` có scope key, policy version, TTL và revocation semantics?
- [ ] PDP `DENY` và `UNAVAILABLE` có hành vi riêng và đều không fail-open?
- [ ] IdP failover/keys/tokens vẫn được xác minh issuer/audience/expiry và quyền?
- [ ] Các thao tác sửa/công bố/xuất điểm không chạy khi thiếu quyền hợp lệ?
- [ ] Download report không trở thành public URL khi storage lỗi?
- [ ] Job tạo/queue/worker vẫn kiểm tra actor/resource/tenant/expiry theo contract?
- [ ] Queue backlog, retry, DLQ và retention có giới hạn không?
- [ ] Broker lỗi sau DB commit có outbox/retry phù hợp, không mất event?
- [ ] KMS/secret lỗi không làm rơi về plaintext/hardcoded key?
- [ ] TLS/mTLS identity còn được xác minh khi chuyển region/route?
- [ ] Audit bắt buộc có đường durable hoặc từ chối operation?
- [ ] Debug logs và traces được phân loại khác audit security-critical?
- [ ] Rate limiter store lỗi không mở brute force hoặc export không giới hạn?
- [ ] Failover region giữ tenant/IAM/policy consistency và chống split-brain?
- [ ] DB replica stale không trở thành nguồn thẩm quyền của permission/state nhạy cảm?
- [ ] Breaker metrics có state transitions, blocked calls, slow calls và probe?
- [ ] Security metrics tách `DENY`, `UNAVAILABLE`, unauthorized attempts và fallback usage?
- [ ] Không log token, cookie, private key hoặc điểm học viên không cần thiết?
- [ ] Có positive tests cho đường hợp lệ và negative tests với tài nguyên tenant khác có thật?
- [ ] Có fault injection cho PDP, DB, IdP, cache, broker, KMS và audit theo rủi ro?
- [ ] Có test CLOSED → OPEN → HALF_OPEN → CLOSED/OPEN sau probe?
- [ ] Có test concurrent HALF_OPEN, retry storm và timeout sau commit?
- [ ] Khi lỗi, DB/job/queue/storage/audit được kiểm tra side effects, không chỉ status?
- [ ] Runtime tests chạy qua datapath/identity/policy thật, không chỉ mock?
- [ ] Có runbook, canary/rollback, owner, ADR, trade-offs và residual risks?
- [ ] Khi thêm endpoint/dependency/tenant/fallback mới có trigger security review?

## 44. Điểm cần ghi nhớ

**Circuit breaker** giữ hệ thống không bị kéo xuống bởi một dependency lỗi bằng cách **chặn nhanh các lời gọi thất bại lặp lại và thăm dò phục hồi có giới hạn** qua ba trạng thái CLOSED–OPEN–HALF_OPEN. Nó phối hợp với timeout, retry budget, backoff/jitter, bulkhead, load shedding, queue và failover để bảo vệ khả dụng, nhưng **không phải quyết định phân quyền**. **Secure fallback** là một hợp đồng nghiệp vụ rõ: phần nào có thể chạy ở chế độ giảm chức năng, với loại dữ liệu nào, trong bao lâu và với những bất biến nào vẫn bắt buộc. Dùng cache đã xác minh cho **nội dung công khai** có thể hợp lý; dùng `ALLOW` cũ vô hạn, bỏ mTLS, chuyển DB admin, mở bucket công khai hoặc bỏ audit để giữ endpoint “xanh” là thất bại thiết kế. Hãy giữ **actor–action–resource–context**, ranh giới tenant, trạng thái dữ liệu, key lifecycle và idempotency ở mọi đường thực thi. Kiểm chứng cuối cùng phải chứng minh không chỉ breaker mở/đóng đúng, mà còn **không có thao tác trái quyền, rò dữ liệu hoặc side effect lặp** khi dependency lỗi, quá tải hoặc đang phục hồi.
