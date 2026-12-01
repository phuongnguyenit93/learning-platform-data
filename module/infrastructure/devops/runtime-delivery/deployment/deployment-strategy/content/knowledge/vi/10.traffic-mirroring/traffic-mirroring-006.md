# So sánh phản hồi khi có thời gian, dữ liệu hoặc thứ tự xử lý khác nhau

> **Phạm vi bài học:** Sao chép lưu lượng (Traffic Mirroring / Shadow Traffic) trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn gửi bản sao request production đến phiên bản candidate để so sánh hành vi và phản hồi, xử lý khác biệt do thời gian, dữ liệu và thứ tự xử lý, đồng thời kiểm soát tải, side effect và thông tin nhạy cảm. Trọng tâm là xây dựng phép so sánh có ý nghĩa trên Kubernetes hoặc service mesh trước khi quyết định phát hành.

## 1. Traffic Mirroring dùng để làm gì?

Traffic Mirroring là kỹ thuật sao chép một phần hoặc toàn bộ request đang đi đến phiên bản ổn định (Stable) rồi gửi bản sao đến phiên bản mới (Shadow). Phiên bản Stable tiếp tục xử lý request thật và trả response cho người dùng. Phiên bản Shadow xử lý bản sao để nhóm vận hành quan sát log, metric, lỗi và response của phiên bản mới.

~~~text
                         ┌── Stable v1 ──> response thật ──> Client
Client ──> Gateway/Proxy ┤
                         └── Shadow v2 ──> response chỉ để so sánh
                                            (không trả về Client)
~~~

Mục tiêu là kiểm tra v2 bằng hình dạng request và tải gần với production trước khi chuyển traffic. Ví dụ, nhóm nâng cấp API checkout từ v1 lên v2. Thay vì đưa 5% người dùng sang v2 như Canary, proxy có thể tiếp tục gửi 100% request thật đến v1 và sao chép 10% request sang v2. Người dùng vẫn nhận response từ v1; response v2 được lưu để phân tích.

Traffic Mirroring đặc biệt hữu ích khi:

- Thay đổi framework, runtime, database driver hoặc cách serialize dữ liệu.
- Viết lại một API và cần so sánh response của hai phiên bản.
- Thay đổi query, cache, thuật toán tính giá hoặc bộ lọc tìm kiếm.
- Kiểm tra khả năng chịu tải và hành vi của candidate dưới request thực tế.
- Phát hiện các khác biệt chỉ xuất hiện với dữ liệu production, tenant hoặc chuỗi request đặc biệt.

**Mirroring không phải Canary.** Canary gửi một phần request thật đến phiên bản mới và response mới có thể đến người dùng. Mirroring gửi bản sao request để kiểm tra; response Shadow bị bỏ qua và không quyết định kết quả request thật. Vì vậy, Mirroring giảm rủi ro tác động trực tiếp đến response người dùng, nhưng không tự chứng minh v2 an toàn để phục vụ production.

## 2. So sánh Traffic Mirroring với các chiến lược phát hành khác

| Kỹ thuật | Request thật được xử lý bởi | Response người dùng nhận | Mục tiêu chính | Rủi ro cần kiểm soát |
| --- | --- | --- | --- | --- |
| **Traffic Mirroring** | Stable; bản sao được gửi thêm đến Shadow | Stable | So sánh hành vi/response trên request gần thực tế | Tăng tải, duplicate side effect, dữ liệu nhạy cảm |
| **Canary** | Stable và một tỷ lệ request đến phiên bản mới | Phiên bản đã xử lý request | Đánh giá trải nghiệm người dùng theo từng tỷ lệ | Người dùng thật có thể gặp lỗi v2 |
| **Blue-Green** | Môi trường đang được route | Môi trường active | Chuyển toàn bộ hoặc phần lớn traffic giữa hai môi trường | Chuyển route, session, dữ liệu và rollback |
| **Rolling Update** | Các Pod Ready của phiên bản cũ/mới theo selector | Pod xử lý request | Thay Pod dần theo tiến độ rollout | Hai phiên bản cùng phục vụ, tương thích API/schema |
| **Recreate** | Không có backend trong thời gian thay thế | Có thể gián đoạn | Dừng bản cũ rồi tạo bản mới | Downtime và khả năng phục hồi |

Có thể kết hợp Mirroring với các kỹ thuật khác. Ví dụ, trước khi Canary, nhóm mirror 10% traffic vào v2 để so sánh; sau khi response và nghiệp vụ đạt yêu cầu, bắt đầu Canary 1% rồi tăng dần. Hai giai đoạn có mục tiêu và tiêu chí thành công khác nhau.

## 3. Điều gì khiến hai response khác nhau?

So sánh response bằng cách so sánh từng byte thường tạo ra nhiều cảnh báo giả. Hai phiên bản có thể xử lý cùng một request nhưng trả về các giá trị khác nhau do thời gian, dữ liệu, môi trường hoặc thứ tự thực thi. Cần phân biệt **khác biệt kỹ thuật vô hại**, **khác biệt được phép theo contract** và **khác biệt nghiệp vụ cần điều tra**.

### 3.1. Khác biệt do thời gian

Ví dụ hai phiên bản trả về:

~~~json
{
  "orderId": "ord-1001",
  "status": "CONFIRMED",
  "createdAt": "2026-11-30T09:00:00.120Z",
  "processedAt": "2026-11-30T09:00:00.150Z"
}
~~~

~~~json
{
  "orderId": "ord-1001",
  "status": "CONFIRMED",
  "createdAt": "2026-11-30T09:00:00.180Z",
  "processedAt": "2026-11-30T09:00:00.220Z"
}
~~~

Khác biệt timestamp có thể đến từ:

- Hai backend xử lý request ở hai thời điểm khác nhau vì mirror là bất đồng bộ.
- Độ chính xác timestamp khác nhau (milliseconds, microseconds, nanoseconds).
- Clock giữa node/container không đồng bộ hoàn toàn.
- Một phiên bản dùng UTC, phiên bản kia format theo timezone.
- Một trường phản ánh thời điểm nhận request, trường khác phản ánh thời điểm ghi DB.
- Thời gian phụ thuộc dữ liệu hoặc dịch vụ bên ngoài.

Cần xác định timestamp có ý nghĩa gì trong API contract. Nếu trường chỉ mô tả thời điểm xử lý, có thể so sánh độ lệch trong ngưỡng cho phép. Nếu timestamp quyết định thứ tự giao dịch, thời hạn, hiệu lực coupon hoặc ngày hạch toán, không được loại bỏ nó khỏi phép so sánh một cách tùy tiện.

### 3.2. Khác biệt do ID hoặc giá trị sinh tự động

Một phiên bản có thể sinh UUID mới, request ID, trace ID, số thứ tự hoặc token khác với phiên bản kia. Giá trị khác nhau không nhất thiết là lỗi nếu contract cho phép sinh mới; nhưng ID liên kết giữa các đối tượng hoặc khóa idempotency có thể mang ý nghĩa nghiệp vụ.

Ví dụ:

~~~json
{
  "result": "accepted",
  "requestId": "a7b1",
  "status": "PENDING"
}
~~~

~~~json
{
  "result": "accepted",
  "requestId": "f92c",
  "status": "PENDING"
}
~~~

Nếu requestId chỉ là định danh trace, có thể chuẩn hóa hoặc loại khỏi phép so sánh body. Nếu đó là orderId được lưu và dùng để truy vấn, phải so sánh tính duy nhất, khả năng truy xuất và liên kết dữ liệu, không chỉ bỏ qua giá trị.

### 3.3. Khác biệt do dữ liệu thay đổi giữa hai lần xử lý

Stable có thể đọc dữ liệu ở thời điểm T1, còn Shadow nhận bản sao sau đó và đọc dữ liệu ở T2. Trong khoảng chênh lệch, một người dùng khác có thể cập nhật hồ sơ, giá, tồn kho hoặc trạng thái đơn hàng.

Ví dụ:

- Stable thấy tồn kho còn 2 sản phẩm.
- Một giao dịch khác mua hết hàng.
- Shadow xử lý muộn và thấy tồn kho bằng 0.

Hai response khác nhau có thể đều đúng theo trạng thái dữ liệu mà mỗi phiên bản nhìn thấy. Nếu cần đánh giá logic, phải kiểm soát snapshot hoặc xác định rõ dữ liệu nào là nguồn so sánh.

Các nguồn gây drift dữ liệu gồm:

- Database chính thay đổi liên tục.
- Replica có replication lag.
- Cache Stable và Shadow không đồng bộ.
- Feature flag hoặc cấu hình khác nhau.
- Tenant, quyền truy cập hoặc dữ liệu thử không tương đương.
- Background job cập nhật state giữa hai lần xử lý.

### 3.4. Khác biệt do thứ tự xử lý

Traffic Mirroring không bảo đảm bản sao được xử lý cùng thời điểm hoặc theo đúng thứ tự với request gốc. Điều này đặc biệt quan trọng với các chuỗi request có quan hệ phụ thuộc:

~~~text
Request A: tạo giỏ hàng
Request B: thêm sản phẩm
Request C: thanh toán
~~~

Nếu Stable nhận A → B → C nhưng Shadow nhận B → A → C, kết quả có thể khác vì trạng thái giỏ hàng chưa tồn tại khi B được xử lý.

Các nguyên nhân thường gặp:

- Proxy gửi bản sao bất đồng bộ.
- Nhiều worker xử lý song song.
- Retry làm một request xuất hiện nhiều lần.
- Queue partition hoặc consumer concurrency khác nhau.
- Request có cùng key nhưng thời điểm đến khác nhau.
- Event timestamp và processing timestamp không giống nhau.

Nếu nghiệp vụ phụ thuộc thứ tự, phải có correlation key, sequence number hoặc cơ chế replay giữ thứ tự. Không thể kết luận thuật toán sai chỉ từ một response diff khi thứ tự đầu vào khác nhau.

### 3.5. Khác biệt do môi trường và nondeterminism

- Random number hoặc thuật toán sampling.
- Giá trị phụ thuộc locale, timezone hoặc cấu hình.
- Database query không có ORDER BY nên thứ tự kết quả không được đảm bảo.
- Floating-point calculation khác nhau do runtime/CPU hoặc thứ tự phép tính.
- Cache hit/miss và dữ liệu warm-up.
- External API trả kết quả khác theo thời gian.
- Feature flag hoặc secret khác giữa hai môi trường.

Cần xác định các yếu tố nào thuộc contract, yếu tố nào chỉ là chi tiết triển khai, và yếu tố nào cần được cố định trong test harness.

## 4. Thiết kế phép so sánh response có ý nghĩa

### 4.1. So sánh theo lớp

Không nên chỉ có một kết quả PASS/FAIL cho toàn bộ JSON. Nên chia thành các lớp:

| Lớp so sánh | Nội dung | Ví dụ |
| --- | --- | --- |
| Transport | HTTP status, timeout, protocol | 200 vs 500 là khác biệt nghiêm trọng |
| Contract | Field bắt buộc, type, nullability, enum | v2 thiếu field orderStatus |
| Semantic | Ý nghĩa nghiệp vụ của giá trị | Tổng tiền, trạng thái đơn, quyền truy cập |
| Structural | Cấu trúc object/array và quan hệ dữ liệu | Thiếu item, duplicate item |
| Temporal | Timestamp, expiry, duration | Sai timezone hoặc thời điểm hiệu lực |
| Ordering | Thứ tự item/event/step | Kết quả tìm kiếm hoặc chuỗi sự kiện |
| Performance | Latency, CPU, memory, downstream calls | p95 v2 cao hơn đáng kể |
| Side effect | Ghi DB, gửi message, thanh toán, webhook | Bản Shadow tạo giao dịch thật |

Một response có thể giống cấu trúc nhưng sai ý nghĩa. Ví dụ cả hai trả 200 và cùng field total, nhưng v2 tính tổng tiền thiếu thuế. Ngược lại, hai response có requestId khác nhau nhưng cùng kết quả nghiệp vụ có thể được xem là tương đương.

### 4.2. Xây dựng bộ quy tắc chuẩn hóa

Trước khi diff, chuẩn hóa các biến động được phép:

- Bỏ hoặc thay thế trace ID, request ID và nonce chỉ phục vụ tracing.
- Chuẩn hóa timestamp về UTC và độ chính xác thống nhất.
- So sánh timestamp theo tolerance nếu contract cho phép.
- Chuẩn hóa định dạng số và tiền tệ theo quy tắc nghiệp vụ.
- Chuẩn hóa thứ tự object key vì thứ tự key trong JSON object không có ý nghĩa.
- Chỉ sắp xếp array nếu API contract xác định array đó là tập hợp không có thứ tự.
- Chuẩn hóa whitespace hoặc định dạng text nếu không ảnh hưởng ngữ nghĩa.

Ví dụ policy:

~~~yaml
comparison:
  ignoreFields:
    - traceId
    - requestId
    - debug.processedAt
  timestampFields:
    - path: createdAt
      timezone: UTC
      toleranceMs: 500
  unorderedArrays:
    - path: recommendations
      key: productId
  numericFields:
    - path: totalAmount
      tolerance: 0.01
  requiredEqualFields:
    - status
    - currency
    - orderId
~~~

Đây là cấu hình minh họa cho công cụ diff tự xây dựng, không phải schema chuẩn của Kubernetes hoặc Istio. Mỗi trường cần được service owner xác nhận; không tự động bỏ mọi timestamp, ID hoặc array để làm tỷ lệ tương đồng tăng lên.

### 4.3. Không chuẩn hóa quá mức

Nếu bỏ một field vì nó thường thay đổi, có thể che giấu lỗi thật. Ví dụ:

- Bỏ createdAt có thể che lỗi ghi dữ liệu sai ngày.
- Bỏ orderId có thể che lỗi tạo đơn trùng hoặc liên kết sai.
- Sắp xếp mọi array có thể che việc thứ tự ưu tiên sản phẩm thay đổi.
- Dùng tolerance quá lớn cho totalAmount có thể che lỗi tính tiền.
- Bỏ status có thể che việc v2 trả CONFIRMED thay vì REJECTED.

Mỗi quy tắc ignore/tolerance phải có lý do, owner, phạm vi endpoint và kiểm thử xác nhận rằng nó không làm mất tín hiệu quan trọng.

### 4.4. So sánh array đúng theo contract

JSON object không phụ thuộc thứ tự key, nhưng array có thể biểu diễn danh sách có thứ tự. Cần phân biệt:

- **Ordered list:** thứ tự là một phần của contract, ví dụ bước xử lý, dòng giao dịch hoặc kết quả được xếp hạng.
- **Unordered set:** thứ tự không có ý nghĩa, ví dụ tập nhãn hoặc tập quyền.
- **Multiset:** thứ tự không quan trọng nhưng số lần xuất hiện có ý nghĩa; duplicate vẫn phải phát hiện.

Nếu array là unordered set, có thể canonicalize bằng business key trước khi diff. Nếu là ordered list, so sánh index và thứ tự. Nếu là multiset, so sánh số lượng mỗi phần tử thay vì chỉ biến thành Set và làm mất duplicate.

## 5. Kiểm soát thời gian khi replay và so sánh

### 5.1. Ghi lại nhiều mốc thời gian

Mỗi request mirrored nên có các mốc:

- Original received time.
- Original response time.
- Shadow dispatch time.
- Shadow received time.
- Shadow response time.
- Data snapshot/version nếu có.
- Event time và processing time nếu request tạo sự kiện.

Từ đó có thể tính:

\`\`\`
mirrorDelay = shadowReceivedAt - originalReceivedAt
stableLatency = originalResponseAt - originalReceivedAt
shadowLatency = shadowResponseAt - shadowReceivedAt
responseCompletionDelta = shadowResponseAt - originalResponseAt
\`\`\`

Không dùng timestamp từ hai node chưa đồng bộ để kết luận độ trễ chính xác tuyệt đối. Với đo latency, ưu tiên monotonic clock trong cùng tiến trình hoặc telemetry đã hiệu chỉnh clock skew. Wall clock hữu ích để đối chiếu timeline giữa hệ thống nhưng có thể lệch.

### 5.2. Time-dependent logic

Nếu logic phụ thuộc thời gian, cần xác định thời điểm nào là đầu vào nghiệp vụ:

- Thời điểm request được tạo ở client.
- Thời điểm request đến Gateway.
- Thời điểm backend nhận request.
- Thời điểm transaction commit.
- Thời điểm sự kiện có hiệu lực.

Một API tính phí trễ hạn có thể cần dùng event time của giao dịch, không phải thời điểm Shadow nhận bản sao muộn hơn. Nếu phiên bản mới dùng processing time thay vì event time, response khác nhau có thể chỉ ra lỗi thiết kế.

Trong môi trường test, có thể inject clock hoặc dùng fixed timestamp để kiểm tra logic. Trong production shadow, không nên tự sửa request timestamp nếu trường đó là dữ liệu nghiệp vụ thật; cần giữ nguyên payload và ghi riêng thời điểm mirror nhận request.

### 5.3. Tolerance theo ngữ nghĩa

Không nên áp một ngưỡng chung cho mọi timestamp. Ví dụ:

| Field | Cách so sánh gợi ý | Lý do |
| --- | --- | --- |
| processedAt | Sai lệch trong một khoảng nhỏ | Phản ánh thời điểm backend xử lý |
| createdAt | Kiểm tra cùng transaction hoặc cùng business event | Có thể là thời điểm nghiệp vụ quan trọng |
| expiresAt | So sánh theo quy tắc hết hạn và timezone | Sai vài giây có thể làm thay đổi quyền sử dụng |
| eventSequence | Phải khớp thứ tự/quan hệ | Quyết định thứ tự xử lý |
| latencyMs | So sánh phân bố p50/p95/p99 | Không nên so từng request đơn lẻ mà bỏ qua tải |

## 6. Kiểm soát khác biệt dữ liệu

### 6.1. Snapshot và data parity

Muốn so sánh logic, hai phiên bản cần nhìn thấy dữ liệu tương đương. Có thể sử dụng:

- Snapshot database nhất quán tại cùng thời điểm.
- Read replica có watermark hoặc replication lag được đo.
- Dataset đã ẩn danh và cố định cho test.
- Fixture tạo từ cùng input và state ban đầu.
- Bản sao dữ liệu chỉ đọc dành cho Shadow.
- Version marker hoặc record version để biết dữ liệu đã thay đổi.

Trong production mirroring, Stable và Shadow thường không xử lý đúng cùng một transaction snapshot. Nếu nghiệp vụ cần snapshot isolation, phải thiết kế data fixture hoặc replay chuyên biệt thay vì giả định service mesh sẽ đồng bộ DB.

### 6.2. Read-only shadow

Với các request có side effect, không nên để Shadow thực hiện hành động thật. Các lựa chọn:

- Shadow chỉ chạy đến bước tính toán/validation và không commit.
- Dùng database riêng hoặc schema riêng cho Shadow.
- Dùng fake/sandbox payment, email, webhook và notification provider.
- Chặn outbound network tới hệ thống gây side effect.
- Gắn cờ chế độ shadow trong ứng dụng và từ chối thao tác ghi.
- Chỉ phát log/metric biểu diễn ý định thay đổi thay vì thực hiện thay đổi.

Ví dụ request POST tạo đơn hàng được mirror sang v2. Nếu v2 dùng cùng DB và cùng payment gateway, bản sao có thể tạo đơn và thu tiền lần thứ hai. Điều đó có thể xảy ra dù response Shadow bị bỏ qua. Việc không trả response cho client **không có nghĩa không có side effect**.

### 6.3. Idempotency và duplicate request

Mirroring, retry và queue delivery có thể khiến cùng request được xử lý nhiều lần. Shadow cần:

- Dùng namespace/idempotency key riêng hoặc cơ chế deduplicate an toàn.
- Không dùng cùng key trên hệ thống thanh toán thật.
- Tách database, queue và storage.
- Giới hạn quyền service account.
- Ghi nhận request đã xử lý để tránh replay lặp ngoài ý muốn.

Nếu mục tiêu là so sánh tính toán, nên tách logic thuần (pure computation) khỏi phần ghi dữ liệu và side effect. Điều này giúp chạy cùng input qua hai implementation mà không tạo ra hai giao dịch thật.

### 6.4. Dữ liệu nhạy cảm

Request production có thể chứa token, thông tin cá nhân, địa chỉ, dữ liệu thanh toán hoặc nội dung riêng tư. Trước khi mirror:

- Xác định loại dữ liệu và quyền được phép sao chép.
- Mask/tokenize trường nhạy cảm nếu vẫn giữ được ý nghĩa kiểm thử.
- Mã hóa đường truyền và storage.
- Giới hạn ai có thể đọc payload, log và response diff.
- Đặt retention và quy trình xóa dữ liệu.
- Không ghi token, secret hoặc dữ liệu thanh toán thô vào log.
- Dùng synthetic/anonymized data khi có thể.

Mask dữ liệu có thể làm thay đổi hành vi ứng dụng; ví dụ email giả có thể bỏ qua nhánh validation thật. Cần đánh giá trade-off và ghi rõ giới hạn của kết quả.

## 7. Giữ đúng thứ tự khi so sánh chuỗi request

### 7.1. Correlation key và sequence number

Với request có quan hệ, cần gắn metadata để ghép đúng cặp:

- correlationId: nhóm request thuộc cùng một workflow.
- requestId: định danh từng request.
- idempotencyKey: chống xử lý lặp theo contract.
- entityId/aggregateId: đối tượng nghiệp vụ.
- sequenceNumber/version: thứ tự sự kiện.
- originalTimestamp: thời điểm nghiệp vụ gốc.

Ví dụ workflow đơn hàng:

~~~text
correlationId = checkout-abc
  sequence 1: CreateCart
  sequence 2: AddItem
  sequence 3: ReserveInventory
  sequence 4: ConfirmOrder
~~~

Shadow cần nhận được các request theo cùng quan hệ thứ tự hoặc phải có khả năng buffer và xử lý event theo sequence. Nếu chỉ mirror từng request HTTP độc lập, proxy không tự đảm bảo thứ tự của toàn workflow.

### 7.2. Partition theo aggregate

Với event-driven system, có thể partition theo entityId/aggregateId để các event cùng một đối tượng được xử lý tuần tự trong cùng partition. Tuy nhiên, cách partition phải khớp với hệ thống thực tế; thay đổi partition key có thể làm thay đổi thứ tự và concurrency.

### 7.3. Phát hiện missing, duplicate và out-of-order

Không chỉ diff response. Cần thống kê:

- Request gốc không có bản mirror.
- Bản mirror bị gửi nhiều lần.
- Shadow xử lý request sau trước request trước.
- Event bị bỏ qua hoặc xử lý trùng.
- Request bị timeout trước khi Shadow hoàn tất.
- Response không ghép được với request gốc.

Đây là các chỉ số coverage và integrity của phép thử. Nếu thiếu request hoặc thứ tự khác nhau, không nên kết luận hai phiên bản tương đương chỉ từ những response đã ghép được.

## 8. Đo lường và phân loại response diff

### 8.1. Ghi nhận từng cặp kết quả

Một bản ghi so sánh nên có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| releaseId | Đợt phát hành đang kiểm tra |
| originalRequestId | ID request Stable |
| shadowRequestId | ID request Shadow |
| correlationId | Workflow hoặc nhóm sự kiện |
| endpoint/method | API được gọi |
| stableVersion/shadowVersion | Hai phiên bản |
| statusStable/statusShadow | HTTP status |
| latencyStable/latencyShadow | Thời gian xử lý từng backend |
| payloadHash | Hash payload sau khi chuẩn hóa hoặc policy-approved fingerprint |
| diffCategory | TIME, DATA, ORDER, CONTRACT, SEMANTIC, PERFORMANCE |
| diffSeverity | INFO, WARNING, ERROR, CRITICAL |
| dataVersion/snapshot | Phiên bản dữ liệu dùng để so sánh |
| mirrorDelay | Độ trễ từ request gốc đến Shadow |

Không lưu raw body mặc định nếu body có dữ liệu nhạy cảm. Có thể lưu diff đã mask, hash, field path và metadata đủ để điều tra.

### 8.2. Phân loại mức độ khác biệt

| Mức | Ví dụ | Hành động |
| --- | --- | --- |
| **INFO** | Trace ID khác, object key order khác | Chuẩn hóa hoặc bỏ qua theo policy |
| **WARNING** | Timestamp lệch trong tolerance, array không có thứ tự bị đảo | Xác minh contract và rule canonicalization |
| **ERROR** | Thiếu field, HTTP status khác, latency tăng đáng kể | Điều tra trước khi Canary |
| **CRITICAL** | Sai tổng tiền, sai quyền truy cập, mất dữ liệu, duplicate side effect | Dừng thử nghiệm, containment và incident process |

Tỷ lệ diff cần được tính trên tập request ghép cặp hợp lệ, đồng thời báo coverage. Nếu chỉ 60% request được mirror hoặc ghép cặp, tỷ lệ tương đồng 99% trên số còn lại không phản ánh đầy đủ chất lượng.

### 8.3. Metric nên theo dõi

- mirror attempted / mirror delivered / mirror completed.
- mirror drop, timeout và queue backlog.
- response status mismatch.
- semantic diff rate và contract diff rate.
- field-level mismatch theo endpoint.
- missing/duplicate/out-of-order request.
- latency p50/p95/p99 của Shadow.
- CPU, memory, connection pool và downstream load.
- side effect blocked/attempted.
- coverage theo endpoint, tenant, region và cohort.

Không lấy metric mirror error làm metric availability của Stable. Một Shadow lỗi không nhất thiết làm request thật lỗi, nhưng có thể chỉ ra v2 chưa sẵn sàng.

## 9. Triển khai Traffic Mirroring trên Kubernetes với Istio

Kubernetes Service thuần không có API chuẩn để sao chép request HTTP đến một backend khác. Tính năng mirror thường do service mesh, proxy hoặc API gateway cung cấp. Ví dụ dưới đây dùng Istio VirtualService; cần kiểm tra phiên bản Istio và CRD đã cài.

### 9.1. Tách Stable và Shadow Service

Giả sử namespace là demo-mirror. Stable v1 có Service checkout-stable; Shadow v2 có Service checkout-shadow. Pod Shadow phải chạy chế độ không tạo side effect và có tài nguyên riêng.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-stable
  namespace: demo-mirror
spec:
  selector:
    app: checkout
    version: v1
  ports:
    - name: http
      port: 8080
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-shadow
  namespace: demo-mirror
spec:
  selector:
    app: checkout
    version: v2
  ports:
    - name: http
      port: 8080
      targetPort: 8080
~~~

Stable và Shadow có selector riêng để proxy có thể route chính và mirror độc lập. Không để Shadow Service có public ingress nếu không cần; giới hạn truy cập bằng network policy và service identity.

### 9.2. Istio VirtualService mirror 10% request

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: checkout
  namespace: demo-mirror
spec:
  hosts:
    - checkout.example.com
  http:
    - route:
        - destination:
            host: checkout-stable.demo-mirror.svc.cluster.local
            port:
              number: 8080
      mirror:
        host: checkout-shadow.demo-mirror.svc.cluster.local
        port:
          number: 8080
      mirrorPercentage:
        value: 10
~~~

Trong ví dụ:

- Request chính vẫn được route đến checkout-stable.
- Proxy gửi bản sao theo tỷ lệ mirror đến checkout-shadow.
- Response từ checkout-shadow không được dùng làm response trả cho client.
- Tỷ lệ 10% là cấu hình lấy mẫu traffic; cần kiểm tra số request mirror thực tế bằng metric.
- Mirroring là best-effort theo cơ chế proxy; không giả định mọi bản sao đều được giao hoặc hoàn tất.

Để mirror 100% trong lab, có thể đặt mirrorPercentage.value thành 100 sau khi xác nhận capacity và side effect đã được kiểm soát. Không bắt đầu ở 100% trên production nếu chưa đánh giá tải nhân đôi và downstream.

### 9.3. Kiểm tra cấu hình và endpoint

~~~bash
kubectl -n demo-mirror get pods -l app=checkout,version=v1
kubectl -n demo-mirror get pods -l app=checkout,version=v2
kubectl -n demo-mirror get endpointslices \
  -l kubernetes.io/service-name=checkout-stable
kubectl -n demo-mirror get endpointslices \
  -l kubernetes.io/service-name=checkout-shadow
kubectl -n demo-mirror get virtualservice checkout -o yaml
~~~

Xác minh:

- Stable và Shadow đều có endpoint Ready.
- Service selector trỏ đúng version.
- VirtualService route chính vẫn trỏ Stable.
- Mirror destination trỏ đúng Shadow.
- Không có route khác vô tình gửi người dùng thật đến Shadow.
- Log/metric của Shadow có thể phân biệt request được mirror.

### 9.4. Giới hạn của ví dụ Istio

Manifest trên minh họa HTTP mirroring cơ bản. Cần bổ sung DestinationRule, TLS, authentication, AuthorizationPolicy, NetworkPolicy, resource limits và traffic policy phù hợp môi trường. Một số phiên bản hoặc proxy có thể thay đổi header/host khi mirror; ứng dụng không nên dựa vào header đó như bằng chứng duy nhất về danh tính request.

Istio không tự cô lập DB hoặc side effect. Shadow workload phải được thiết kế và cấu hình an toàn riêng. Nếu cần lọc header/body, redaction hoặc giữ thứ tự request, có thể cần gateway/proxy/filter hoặc replay service chuyên biệt; không phải tính năng nào cũng có trong VirtualService.

## 10. Thiết kế Shadow để không gây tác động phụ

### 10.1. Chế độ shadow trong ứng dụng

Một ứng dụng Shadow có thể nhận cờ cấu hình để:

- Cho phép validation, calculation và serialization.
- Chặn commit transaction.
- Không gửi email, SMS, webhook hoặc push notification.
- Không gọi payment capture/refund thật.
- Không tạo shipment, reservation hoặc external ticket thật.
- Ghi kết quả dự kiến vào kho so sánh riêng.
- Ghi nhận các thao tác ghi đáng lẽ sẽ thực hiện dưới dạng intent/log.

Cờ shadow cần được kiểm thử để đảm bảo mọi đường side effect đều bị chặn. Một flag đặt ở controller nhưng background worker vẫn gửi message có thể chưa đủ.

### 10.2. Tách dependency

Ưu tiên:

- Shadow DB/schema riêng hoặc read-only account.
- Queue riêng, topic riêng hoặc consumer bị vô hiệu hóa.
- Cache namespace riêng.
- Sandbox provider cho payment/email/webhook.
- Storage bucket riêng.
- Service account có quyền tối thiểu.
- Egress policy chỉ cho phép dependency cần thiết.

Nếu Shadow đọc DB production, cần đánh giá tải query và quyền đọc. Nếu dùng read replica, đo replication lag để giải thích data drift.

### 10.3. Giới hạn tải

Traffic Mirroring tạo thêm request cho Shadow. Nếu Stable nhận 10.000 request/giây và mirror 50%, Shadow có thể nhận khoảng 5.000 request/giây trước khi tính retry, fan-out và request size. Đây là tải bổ sung, không phải chia lại tải của Stable.

Cần:

- Bắt đầu với tỷ lệ nhỏ.
- Giới hạn concurrency và queue backlog.
- Có timeout cho Shadow request.
- Không retry vô hạn.
- Áp dụng rate limit/circuit breaker cho dependency.
- Theo dõi CPU, memory, DB connections và downstream QPS.
- Giảm hoặc tắt mirroring khi Shadow làm ảnh hưởng Stable.

Không để Shadow dùng hết connection pool, CPU hoặc quota của hệ thống dùng chung. Tách resource requests/limits và quota để kiểm soát blast radius.

## 11. Quy trình phân tích response diff

Một quy trình so sánh có thể thực hiện theo các bước:

1. **Capture:** lấy request gốc theo policy, gắn requestId/correlationId và releaseId.
2. **Mirror:** gửi bản sao đến Shadow, ghi thời điểm dispatch và tỷ lệ mirror.
3. **Collect:** thu response, latency, log và metadata của cả hai phiên bản.
4. **Pair:** ghép đúng cặp bằng correlation/request ID; loại bản ghi không ghép được khỏi mẫu so sánh và báo coverage.
5. **Normalize:** áp dụng rule chuẩn hóa thời gian, ID, số và array theo contract.
6. **Diff:** so sánh status, schema, semantic field, ordering, latency và side effect.
7. **Classify:** gắn category và severity; phân biệt khác biệt dự kiến với lỗi.
8. **Investigate:** kiểm tra data snapshot, request order, config, trace và dependency.
9. **Decide:** tiếp tục mirror, điều chỉnh rule, sửa v2 hoặc dừng thử nghiệm.
10. **Release gate:** chỉ chuyển sang Canary/Blue-Green khi guardrail đạt và owner chấp thuận.

### 11.1. Ví dụ một response diff

Stable:

~~~json
{
  "orderId": "O-100",
  "status": "CONFIRMED",
  "total": 125.50,
  "currency": "VND",
  "processedAt": "2026-11-30T09:00:00.120Z",
  "items": [
    {"sku": "A", "quantity": 1},
    {"sku": "B", "quantity": 2}
  ]
}
~~~

Shadow:

~~~json
{
  "orderId": "O-100",
  "status": "CONFIRMED",
  "total": 125.5,
  "currency": "VND",
  "processedAt": "2026-11-30T09:00:00.430Z",
  "items": [
    {"sku": "B", "quantity": 2},
    {"sku": "A", "quantity": 1}
  ]
}
~~~

Đánh giá:

- total: 125.50 và 125.5 có thể tương đương nếu quy tắc decimal/currency cho phép.
- processedAt: lệch 310 ms; kiểm tra tolerance và ý nghĩa trường.
- items: thứ tự đảo; nếu API contract quy định thứ tự thì đây là diff, nếu là danh sách không thứ tự thì có thể canonicalize theo SKU.
- orderId/status/currency: phải khớp vì mang ý nghĩa nghiệp vụ.

Không kết luận PASS chỉ vì ba field quan trọng giống nhau. Cần xác minh orderId có đại diện cùng một transaction trong Shadow hay chỉ là bản sao ghi độc lập, và không có side effect nào đã xảy ra.

### 11.2. Xây dựng diff report

Một báo cáo tốt cần tổng hợp:

| Chỉ số | Ví dụ |
| --- | ---: |
| Request Stable | 100.000 |
| Mirror attempted | 10.000 |
| Mirror completed | 9.850 |
| Pairable responses | 9.800 |
| Coverage trên mirror attempted | 98,5% |
| Contract mismatch | 12 |
| Semantic mismatch | 3 |
| Time-only difference | 420 |
| Order-only difference | 85 |
| Shadow timeout | 150 |
| Critical side effect blocked | 0 |

Số liệu chỉ minh họa. Cần báo cả mẫu số và tỷ lệ coverage; không dùng riêng tỷ lệ response giống nhau nếu mirror bị drop hoặc không ghép cặp.

## 12. Tiêu chí dừng, tiếp tục và chuyển sang Canary

### Tiếp tục Mirroring

- Coverage đủ cao và ổn định.
- Không có semantic/contract diff nghiêm trọng.
- Timestamp/order diff đã được giải thích bằng contract.
- Shadow không gây side effect.
- Tài nguyên và dependency không bị ảnh hưởng.
- Đủ request đại diện cho endpoint, tenant, region và peak load.

### Tạm dừng hoặc giảm tỷ lệ mirror

- Shadow latency tăng và backlog lớn.
- Mirror delivery giảm hoặc proxy bị quá tải.
- Metric provider mất dữ liệu.
- Phát hiện request chứa thông tin nhạy cảm ngoài policy.
- Có nghi ngờ side effect hoặc dependency dùng chung.
- Chưa đủ mẫu để kết luận.

### Dừng thử nghiệm ngay

- Shadow thực hiện thanh toán/gửi thông báo/ghi dữ liệu thật ngoài kế hoạch.
- Phát hiện rò rỉ dữ liệu hoặc quyền truy cập vượt phạm vi.
- Mirror load làm suy giảm Stable hoặc dependency quan trọng.
- Response sai nghiêm trọng như tổng tiền, quyền truy cập hoặc trạng thái giao dịch.
- Request order hoặc duplicate gây side effect không thể kiểm soát.

### Chuyển sang Canary

Chỉ nên chuyển khi:

- Bộ diff rule được owner phê duyệt.
- Các semantic/contract mismatch quan trọng đã được xử lý.
- Tải Shadow đã được đo và có capacity cho traffic thật.
- Dữ liệu và migration tương thích.
- Feature flag và rollback đã được thử.
- Có dashboard/alert theo version.
- Có guardrail và tỷ lệ Canary khởi đầu phù hợp.

Mirroring không chứng minh latency người dùng của v2 bằng latency shadow trong mọi điều kiện. Proxy dispatch, network path, concurrency và dependency có thể khác; cần đánh giá performance riêng và sau đó Canary với traffic thật.

## 13. Bài thực hành: so sánh Stable và Shadow

### Mục tiêu

- Dựng hai backend có version riêng.
- Mirror request qua Istio.
- Ghép cặp response theo correlation ID.
- Chuẩn hóa timestamp, ID và array theo contract.
- Phân loại diff do thời gian, dữ liệu và thứ tự.
- Ngăn Shadow tạo side effect.

### Điều kiện lab

- Kubernetes cluster thử nghiệm có Istio sidecar/gateway và CRD VirtualService.
- Namespace demo-mirror.
- Service checkout-stable v1 và checkout-shadow v2.
- Ứng dụng demo có endpoint version và correlation ID.
- Kho log/metric hoặc script diff response.
- Shadow được cấu hình read-only hoặc dùng sandbox.
- Không mirror request thanh toán thật hoặc payload nhạy cảm trong production.

### Thực hành A — Mirror request read-only

1. Deploy Stable v1 và Shadow v2.
2. Xác nhận hai Service có endpoint Ready.
3. Áp dụng VirtualService mirror 10%.
4. Gửi một lượng request GET/read-only qua hostname.
5. Xác nhận client nhận response v1.
6. Kiểm tra log Shadow nhận bản sao và có correlation ID.
7. Tăng mirror lên 50% trong lab, theo dõi CPU, latency và downstream.
8. Giảm tỷ lệ về 0 và xác nhận không còn request mirror mới.

### Thực hành B — So sánh timestamp và ID

1. Gửi cùng một input tới Stable và Shadow.
2. Thu response và lưu thời điểm nhận/xử lý của mỗi backend.
3. Tạo report diff thô.
4. Chuẩn hóa requestId/traceId và timestamp theo tolerance đã định.
5. So sánh lại và xác nhận các field nghiệp vụ vẫn được kiểm tra.
6. Thử thay đổi một timestamp mang ý nghĩa expiry để xác nhận diff không bị bỏ qua.

### Thực hành C — So sánh array và thứ tự request

1. Gửi workflow CreateCart → AddItem → Checkout.
2. Mirror các request với cùng correlation ID.
3. Cố ý delay request đầu hoặc gửi event đảo thứ tự trong môi trường lab.
4. Quan sát response diff và log sequence.
5. Bổ sung sequence number/buffer hoặc replay giữ thứ tự.
6. Xác nhận duplicate và out-of-order được phát hiện riêng.

### Thực hành D — Kiểm tra side effect

1. Gửi request POST tạo đơn giả lập.
2. Xác nhận Stable ghi vào sandbox của lab.
3. Kiểm tra Shadow chỉ tính toán/ghi kết quả so sánh, không tạo giao dịch thật.
4. Cố ý bật một nhánh side effect trong môi trường lab để xác nhận guardrail phát hiện.
5. Tắt mirroring, thu thập log và kiểm tra không có dữ liệu ngoài dự kiến.

### Nhật ký lab

| Bước | Mirror rate | Request ghép cặp | Semantic diff | Time/order diff | Side effect | Quyết định |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Baseline | 0% | — | — | — | Không | Chuẩn bị |
| Read-only | 10% | Ghi số liệu | Ghi số liệu | Ghi số liệu | Không | Tiếp tục |
| Increased | 50% | Ghi số liệu | Ghi số liệu | Ghi số liệu | Không | HOLD/PASS |
| Fault injection | 50% | Ghi số liệu | Có chủ đích | Có chủ đích | Bị chặn | Điều tra |
| Disabled | 0% | — | — | — | Không | Kết thúc |

## 14. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Coi Mirroring là Canary | Nghĩ rằng response Shadow đã được người dùng trải nghiệm | Phân biệt response path và mục tiêu thử nghiệm |
| So sánh JSON byte-for-byte | Nhiều cảnh báo giả do ID, timestamp, key order | Normalize theo contract rồi semantic diff |
| Bỏ qua mọi timestamp | Che lỗi expiry, thời điểm giao dịch hoặc audit | Xác định ý nghĩa từng field |
| Sort mọi array | Che lỗi thứ tự ưu tiên hoặc workflow | Chỉ canonicalize array unordered theo contract |
| Dùng chung DB và payment provider | Tạo giao dịch/side effect trùng | Shadow read-only, sandbox và tách dependency |
| Không gắn correlation ID | Ghép nhầm response hoặc không tìm được cặp | Propagate request/correlation ID |
| Không kiểm tra data drift | Kết luận sai do Stable/Shadow đọc state khác nhau | Snapshot, watermark và data version |
| Mirror 100% ngay từ đầu | Tăng tải, làm quá tải dependency | Tăng dần tỷ lệ và đặt giới hạn |
| Chỉ nhìn response diff | Bỏ sót latency, missing request và side effect | Theo dõi coverage, performance, ordering và data |
| Log toàn bộ payload | Rò rỉ token và dữ liệu nhạy cảm | Mask, minimize, access control và retention |
| Xem không có response diff là đủ | Có thể thiếu coverage hoặc request chưa được mirror | Báo sample size, coverage và missing/duplicate |
| Không kiểm tra request order | Sai khác do workflow được xử lý khác thứ tự | Correlation, sequence và replay policy |

## 15. Tự kiểm tra kiến thức

1. Trong Traffic Mirroring, phiên bản nào trả response cho client?
2. Vì sao response Shadow có thể khác timestamp dù hai phiên bản chạy cùng logic?
3. Khi nào được phép sắp xếp array trước khi so sánh?
4. Vì sao không nên mirror POST thanh toán vào backend dùng chung payment gateway?
5. Nếu Stable và Shadow đọc DB ở hai thời điểm khác nhau, cần bằng chứng gì để phân biệt data drift với lỗi logic?
6. Vì sao pause hoặc tắt route mirror không chắc đã dừng mọi request đang xử lý?
7. Một response có orderId giống nhau nhưng total khác nhau. Có nên bỏ qua vì timestamp lệch không?
8. Vì sao cần báo coverage cùng tỷ lệ response giống nhau?
9. Traffic Mirroring có chứng minh performance người dùng của v2 không?
10. Những điều kiện nào cần đạt trước khi chuyển từ Mirroring sang Canary?

**Gợi ý đối chiếu:** (1) Stable; (2) mirror bất đồng bộ, clock skew và processing time khác nhau; (3) chỉ khi contract xác định array là unordered; (4) bản sao có thể tạo giao dịch thật lần thứ hai; (5) snapshot/version/watermark và timeline dữ liệu; (6) kết nối đang mở hoặc request đã dispatch vẫn có thể hoàn tất; (7) không, total là semantic field cần điều tra; (8) mẫu không ghép được hoặc bị drop có thể làm kết quả tương đồng bị thiên lệch; (9) không hoàn toàn, đường proxy và dependency có thể khác; (10) diff quan trọng đã xử lý, side effect bị chặn, coverage/tải đạt, dữ liệu tương thích, rollback và guardrail sẵn sàng.

---

**Nguyên tắc vận hành:** Traffic Mirroring chỉ có giá trị khi hai response được ghép đúng, khác biệt được đánh giá theo contract và Shadow không tạo side effect ngoài ý muốn. Chuẩn hóa các biến động vô hại nhưng giữ nguyên tín hiệu nghiệp vụ quan trọng; đo coverage, thời gian, dữ liệu và thứ tự để biết chính xác điều gì đã được kiểm chứng trước khi chuyển sang Canary.
