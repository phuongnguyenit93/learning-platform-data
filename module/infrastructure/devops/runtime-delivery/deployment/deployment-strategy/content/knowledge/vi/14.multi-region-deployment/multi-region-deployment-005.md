# Đảm bảo tương thích giữa các vùng đang chạy phiên bản khác nhau

> **Phạm vi bài học:** Triển khai đa vùng (Multi-Region Deployment) trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn duy trì khả năng giao tiếp và phục vụ nghiệp vụ khi các region đang chạy nhiều phiên bản ứng dụng khác nhau trong giai đoạn rollout, failover hoặc rollback. Trọng tâm là tương thích API, schema dữ liệu, event, cache, cấu hình, replication và quy trình phát hành theo vùng.

## 1. Vì sao các region có thể chạy phiên bản khác nhau?

Một hệ thống đa vùng thường không cập nhật tất cả region trong cùng một thời điểm. Nhóm vận hành có thể triển khai lần lượt để giảm blast radius, kiểm tra một region trước khi mở rộng, hoặc giữ một vùng ở phiên bản cũ làm phương án dự phòng. Trong thời gian đó, các phiên bản khác nhau phải cùng tham gia một hệ thống phân tán.

Ví dụ dịch vụ checkout có hai region:

~~~text
                 Global DNS / Traffic Manager
                       /             \
                      /               \
              Region A                 Region B
              app v2                   app v1
              API v2                   API v1
              consumer v2              consumer v1
                  \                       /
                   \                     /
                    Shared event / data platform
~~~

Khi Region A đã lên v2 còn Region B vẫn ở v1, có thể xuất hiện các tình huống:

- Request được xử lý tại Region A nhưng gọi một service ở Region B vẫn chạy v1.
- Region A phát event có field mới mà consumer v1 chưa hiểu.
- Người dùng được định tuyến sang Region B sau failover nhưng session/cache đã được tạo bởi v2.
- Database schema đã được mở rộng bởi release mới trong khi ứng dụng cũ vẫn đọc/ghi.
- Hai region cùng ghi dữ liệu theo logic khác nhau.
- Một region rollback về v1 sau khi region khác đã tạo dữ liệu theo format mới.

Đây là **version skew**: các thành phần cùng hệ thống không ở cùng một phiên bản tại cùng thời điểm. Version skew không phải lúc nào cũng là lỗi; nó là trạng thái bình thường trong rollout dần, nhưng phải được thiết kế và kiểm soát.

Mục tiêu không phải bắt mọi region luôn chạy cùng image trong từng giây. Mục tiêu là đảm bảo mọi tổ hợp phiên bản được phép cùng tồn tại vẫn giao tiếp đúng, xử lý dữ liệu an toàn và có đường phục hồi.

## 2. Các chiều tương thích cần kiểm soát

Tương thích đa vùng rộng hơn việc hai API cùng trả HTTP 200. Cần kiểm tra các hợp đồng và trạng thái mà nhiều phiên bản cùng sử dụng.

| Lớp | Ví dụ khác biệt giữa v1 và v2 | Rủi ro khi không tương thích |
| --- | --- | --- |
| API/request/response | Thêm field, đổi tên field, đổi enum hoặc ý nghĩa status | Service cũ parse lỗi hoặc diễn giải sai |
| Database schema | Thêm cột, đổi kiểu, drop cột | Phiên bản cũ không query/ghi được |
| Event/message | Producer v2 phát schema mới, consumer v1 chưa hỗ trợ | Message bị reject, poison hoặc mất xử lý |
| Cache/session | Đổi serialization, key format hoặc token claim | Cache miss, deserialize lỗi, logout hoặc sai quyền |
| Configuration/feature flag | Hai region nhận config khác thời điểm | Hành vi không nhất quán |
| Protocol/library | TLS, compression, RPC hoặc client library thay đổi | Kết nối giữa các phiên bản thất bại |
| Business semantics | Cùng field nhưng đổi ý nghĩa hoặc quy tắc tính | Giao dịch sai dù schema vẫn hợp lệ |
| Background jobs | Hai phiên bản chạy scheduler/consumer cùng lúc | Side effect trùng, xử lý không đúng thứ tự |
| Replication/consistency | Logic ghi khác nhau, replication lag | Conflict, stale read hoặc split brain |
| Identity/security | Token claim, key rotation, permission model thay đổi | Region khác không xác thực/ủy quyền được |

Một thay đổi có thể tương thích về cấu trúc nhưng không tương thích về ngữ nghĩa. Ví dụ field \`status\` vẫn là string, nhưng v2 thêm giá trị \`SETTLED_PENDING_RECONCILIATION\`; nếu v1 mặc định mọi giá trị chưa biết là \`FAILED\`, dữ liệu vẫn parse được nhưng nghiệp vụ bị sai.

Vì vậy, cần đánh giá cả **wire compatibility**, **data compatibility** và **semantic compatibility**.

## 3. Xây dựng ma trận version skew được phép

Trước khi phát hành, liệt kê các tổ hợp phiên bản có thể cùng tồn tại. Không cần hỗ trợ mọi tổ hợp tưởng tượng; cần hỗ trợ những tổ hợp thực tế có thể xuất hiện trong rollout, failover và rollback.

Ví dụ:

| Thành phần | Region A | Region B | Tổ hợp cần kiểm chứng |
| --- | --- | --- | --- |
| Checkout API | v2 | v1 | API v2 gọi service v1 |
| Order consumer | v2 | v1 | Event do v2 phát được v1 consume |
| Database schema | Expanded S2 | Expanded S2 | v1 và v2 cùng đọc/ghi S2 |
| Cache | key v2 | key v1 | Không deserialize nhầm hoặc mất session |
| Feature flag | revision 42 | revision 41 | Giá trị khác nhau có an toàn không |
| Gateway | route policy 2 | route policy 1 | Routing và header tương thích |
| Token | claim set v2 | validator v1 | Token mới có được region cũ chấp nhận? |

Có thể định nghĩa ma trận release:

| Producer | Consumer | Hỗ trợ? | Điều kiện |
| --- | --- | --- | --- |
| v1 | v1 | Có | Baseline |
| v1 | v2 | Có | v2 đọc schema cũ |
| v2 | v1 | Có điều kiện | Chỉ phát field/event cũ cho đến khi consumer v1 được nâng cấp |
| v2 | v2 | Có | Contract mới |
| v2 rollback về v1 | Data schema S2 | Có điều kiện | S2 vẫn giữ cấu trúc v1 cần dùng |
| v2 | consumer v1 sau failover | Có điều kiện | Message format tương thích ngược |

Đánh dấu rõ các tổ hợp **được hỗ trợ**, **chỉ hỗ trợ trong thời gian chuyển tiếp** và **không được phép**. Nếu v2 không tương thích v1, không được triển khai v2 tại một region trong khi traffic hoặc event vẫn có thể đi tới consumer v1.

## 4. Tương thích API giữa các phiên bản

### 4.1. Ưu tiên thay đổi additive

Các thay đổi thường dễ tương thích hơn:

- Thêm field response optional với default hợp lý.
- Thêm endpoint mới mà không thay endpoint cũ.
- Thêm query parameter optional.
- Mở rộng khả năng xử lý mà vẫn giữ nguyên ý nghĩa field cũ.
- Cho consumer bỏ qua field chưa biết nếu contract cho phép.

Các thay đổi có rủi ro cao:

- Đổi tên hoặc xóa field đang được sử dụng.
- Đổi type, format, đơn vị hoặc nullability.
- Đổi ý nghĩa của status hoặc enum.
- Chuyển field optional thành required.
- Thay đổi thứ tự hoặc quy tắc phân trang.
- Thay đổi authentication/authorization mà không có giai đoạn chuyển tiếp.
- Đổi mã lỗi hoặc retry semantics khiến client cũ xử lý sai.

### 4.2. Ví dụ response tương thích

v1 trả:

~~~json
{
  "orderId": "O-1001",
  "status": "CONFIRMED",
  "totalAmount": 125000
}
~~~

v2 có thể thêm field optional:

~~~json
{
  "orderId": "O-1001",
  "status": "CONFIRMED",
  "totalAmount": 125000,
  "currency": "VND",
  "pricingVersion": "2"
}
~~~

Consumer v1 vẫn hoạt động nếu nó bỏ qua field không biết và không có logic xác thực schema cứng yêu cầu đúng số field. Ngược lại, nếu v2 đổi \`totalAmount\` từ đơn vị đồng sang đơn vị xu mà vẫn giữ tên và type, đây là thay đổi ngữ nghĩa phá vỡ contract dù JSON hợp lệ.

### 4.3. Consumer-driven contract tests

Mỗi service consumer nên có contract test cho các request/response mà nó phụ thuộc. Trước release, kiểm tra:

- Provider v2 vẫn đáp ứng contract mà consumer v1 yêu cầu.
- Consumer v2 vẫn xử lý response của provider v1 trong giai đoạn chuyển tiếp.
- Unknown fields/enum được xử lý theo chính sách rõ ràng.
- Timeout, retry, pagination, error code và auth vẫn tương thích.
- Contract test chạy cho các region hoặc deployment profile có cấu hình khác nhau nếu hành vi khác biệt.

Không chỉ test v2 gọi v2. Tổ hợp quan trọng nhất trong rollout là v2 ↔ v1.

### 4.4. Version negotiation

Khi không thể giữ một contract duy nhất, có thể dùng versioned endpoint, media type hoặc capability negotiation. Tuy nhiên, phải có chính sách rõ về:

- Phiên bản mặc định.
- Thời hạn hỗ trợ phiên bản cũ.
- Cách client/service chọn version.
- Hành vi khi peer không hỗ trợ capability.
- Telemetry để biết còn consumer nào dùng contract cũ.

Không tạo version mới chỉ để che giấu một thay đổi có thể làm additive. Versioning làm tăng số contract cần vận hành và kiểm thử.

## 5. Database schema tương thích khi rollout lệch vùng

Database là điểm rủi ro lớn vì nhiều region có thể dùng chung database, database cluster replicated hoặc mỗi region có database riêng được đồng bộ.

### 5.1. Expand – Migrate – Contract

Một quy trình an toàn thường chia thành ba giai đoạn:

1. **Expand:** thêm cột/bảng/index mới theo cách không phá vỡ code cũ.
2. **Migrate:** deploy code mới có thể đọc/ghi tương thích, backfill dữ liệu và xác minh.
3. **Contract:** chỉ xóa cấu trúc cũ sau khi mọi region, worker và consumer đã ngừng dùng nó, hết thời hạn rollback và có phê duyệt.

Ví dụ đổi \`customer_name\` thành \`display_name\`:

**Giai đoạn Expand**

~~~sql
ALTER TABLE customers ADD COLUMN display_name VARCHAR(200);
~~~

Giữ cột \`customer_name\` để v1 vẫn hoạt động.

**Giai đoạn chuyển tiếp**

v2 có thể đọc \`display_name\` nếu có, fallback sang \`customer_name\`; khi ghi, duy trì dữ liệu theo quy tắc tương thích đã thiết kế. Backfill chạy theo batch, có checkpoint và có thể retry.

**Giai đoạn Contract**

Chỉ xóa \`customer_name\` sau khi xác minh tất cả region đã chạy phiên bản không còn phụ thuộc cột cũ, consumer/job cũ đã hết, dữ liệu đã đối soát và rollback về v1 không còn nằm trong chính sách.

Không chạy migration phá hủy chỉ vì một region đã lên v2. Region khác có thể vẫn chạy v1 hoặc cần rollback về v1 sau sự cố.

### 5.2. Không mặc định DDL replicated giống nhau ở mọi nền tảng

Với database replication, cần hiểu cách DDL được áp dụng:

- Có hệ thống replicate schema change tự động.
- Có hệ thống cần chạy migration riêng trên từng cluster/region.
- Có hệ thống hỗ trợ DDL online nhưng vẫn có lock hoặc replication lag.
- Có hệ thống có writer chính và read replica; migration phải theo đúng thứ tự của nền tảng.

Kiểm tra migration state ở từng database/region. Không chạy migration độc lập song song ở nhiều region nếu nền tảng yêu cầu một migration owner hoặc một primary writer.

### 5.3. Tránh dual-write thiếu kiểm soát

Khi cần ghi cả cột cũ và mới, dual-write có thể tạo inconsistency nếu một thao tác thành công còn thao tác kia thất bại. Cần:

- Transaction nếu hai thay đổi cùng nằm trong một transactional database.
- Outbox/CDC hoặc workflow có retry và reconciliation nếu ghi qua hệ thống khác.
- Idempotency và checkpoint cho backfill.
- Metric đo tỷ lệ bản ghi lệch.
- Quy tắc xác định nguồn dữ liệu chuẩn trong từng giai đoạn.

Không bật dual-write ở một region rồi giả định mọi region khác sẽ có dữ liệu mới ngay lập tức.

## 6. Event và message compatibility giữa các region

Trong hệ thống event-driven, một region có thể publish event còn region khác consume. Producer và consumer thường được nâng cấp ở thời điểm khác nhau.

### 6.1. Quy tắc thay đổi schema event

Ưu tiên:

- Thêm field optional có default rõ.
- Consumer bỏ qua field không biết khi phù hợp.
- Giữ nguyên type và ý nghĩa field hiện có.
- Thêm enum value chỉ khi mọi consumer xử lý unknown value an toàn.
- Dùng schema registry/compatibility check nếu nền tảng hỗ trợ.
- Version hóa event khi không thể thay đổi additive.

Tránh:

- Đổi tên/xóa field đang được consumer dùng.
- Đổi kiểu dữ liệu hoặc đơn vị.
- Thay đổi meaning của event type.
- Đưa field mới thành bắt buộc trước khi consumer được nâng cấp.
- Publish event v2 mà consumer v1 parse strict và reject.

### 6.2. Consumer-first rollout

Một thứ tự thường an toàn:

1. Nâng cấp consumer để đọc được cả event cũ và event mới.
2. Xác minh consumer mới ở mọi region cần xử lý.
3. Nâng cấp producer để phát event mới theo feature flag hoặc capability.
4. Quan sát lag, retry và lỗi parse.
5. Khi hết thời hạn tương thích, dừng phát event cũ và dọn code cũ sau approval.

Nếu producer v2 phát schema mà consumer v1 chưa hiểu, rollout có thể gây lỗi ngay cả khi các API synchronous vẫn hoạt động.

### 6.3. Event replay và retention

Sau failover, một region có thể phải replay message từ offset hoặc checkpoint cũ. Cần đảm bảo:

- Consumer mới xử lý được message lịch sử.
- Event schema được giữ tương thích trong toàn bộ retention window.
- Replay không tạo side effect trùng.
- Idempotency key và deduplication có hiệu lực giữa region.
- Ordering theo partition/aggregate được giữ theo contract.
- Poison message có dead-letter và quy trình xử lý.

Không xóa schema cũ khỏi registry hoặc code decoder khi vẫn còn event cũ có thể được replay.

## 7. Dữ liệu ghi đồng thời và consistency đa vùng

Tương thích phiên bản không đủ nếu hai region cùng ghi dữ liệu theo các quy tắc khác nhau.

### 7.1. Single-writer và multi-writer

**Single-writer:** một region hoặc một database primary chịu trách nhiệm ghi cho một phạm vi dữ liệu. Region khác đọc hoặc nhận failover theo quy trình. Cách này đơn giản hóa conflict nhưng cần thiết kế failover, fencing và replication.

**Multi-writer:** nhiều region có thể ghi đồng thời. Cần quy tắc conflict resolution, version vector/sequence, ownership theo partition hoặc cơ chế đồng bộ phù hợp. Nếu v1 và v2 áp dụng business rule khác nhau, cùng một input có thể tạo state khác nhau ở hai region.

Không bật multi-writer chỉ vì muốn active-active. Phải xác định dữ liệu nào có thể ghi ở nhiều nơi và cách xử lý conflict.

### 7.2. Version skew trong business logic

Ví dụ v1 tính phí giao hàng theo khoảng cách đường thẳng; v2 dùng thời gian di chuyển. Khi hai region cùng ghi đơn hàng, một request định tuyến sang A có thể lưu phí theo v2, request retry sang B có thể tính lại theo v1.

Để tránh kết quả không nhất quán:

- Gắn pricing/ruleset version vào giao dịch.
- Giữ kết quả đã tính ổn định khi retry.
- Dùng idempotency key để tránh tính lại side effect.
- Xác định region hoặc service có quyền quyết định giá.
- Không tính lại dữ liệu đã commit bằng logic phiên bản hiện tại nếu nghiệp vụ yêu cầu giữ kết quả lịch sử.

### 7.3. Replication lag và read-after-write

Sau khi ghi tại Region A, Region B có thể chưa nhìn thấy dữ liệu mới do replication lag. Nếu request tiếp theo được định tuyến sang B, người dùng có thể thấy dữ liệu cũ.

Có thể xử lý bằng:

- Session affinity theo region trong khoảng thời gian phù hợp.
- Read-your-writes token hoặc consistency token.
- Đọc từ primary khi cần consistency mạnh.
- Retry có backoff đến khi watermark/replication position đạt.
- Định tuyến thao tác phụ thuộc dữ liệu vừa ghi về owner region.
- Hiển thị trạng thái pending nếu nghiệp vụ cho phép eventual consistency.

Không giả định chuyển traffic sang region khác là trong suốt với mọi giao dịch. Cần kiểm tra RPO, replication lag và consistency model.

### 7.4. Split brain và fencing

Trong failover, nếu cả hai region cùng tin mình là primary, có thể xảy ra split brain. Cần cơ chế leader election, lease hoặc fencing token để ngăn writer cũ tiếp tục ghi sau khi quyền sở hữu đã chuyển.

Một version mới có thể hiểu fencing token hoặc lease format khác phiên bản cũ; đây cũng là một contract cần tương thích trong giai đoạn rollout lệch vùng.

## 8. Cache, session và token compatibility

Cache và session thường bị bỏ qua trong kế hoạch version skew vì không nằm trong database schema chính. Nhưng chúng có thể khiến failover hoặc routing giữa region thất bại.

### 8.1. Cache key và serialization

Nếu v2 thay đổi cấu trúc cache object, v1 có thể deserialize lỗi hoặc diễn giải sai. Có thể:

- Version hóa cache key, ví dụ \`checkout:v1:\` và \`checkout:v2:\`.
- Dùng serialization format có backward compatibility.
- Cho v2 đọc cả format cũ và mới trong giai đoạn chuyển tiếp.
- Tránh ghi format mới vào namespace mà v1 vẫn đọc nếu chưa tương thích.
- Đặt TTL và kế hoạch invalidation rõ ràng.

### 8.2. Session và sticky routing

Nếu session được lưu local memory tại một region, failover có thể làm mất session. Nếu session shared, cần kiểm tra hai phiên bản đọc/ghi cùng schema. Sticky routing có thể giảm chuyển region đột ngột nhưng không thay thế khả năng failover.

### 8.3. Token và key rotation

Nếu v2 thêm claim mới vào token, validator v1 cần bỏ qua claim chưa biết hoặc được nâng cấp trước. Nếu v2 đổi signing key, mọi region cần trust key mới trước khi token mới được phát hành.

Một trình tự an toàn:

1. Phân phối public key mới đến tất cả region.
2. Xác minh validator cũ chấp nhận key mới.
3. Bắt đầu phát token ký bằng key mới.
4. Giữ key cũ trong thời gian token cũ còn hiệu lực.
5. Chỉ thu hồi key cũ sau khi hết token lifetime và retention cần thiết.

Không rotate signing key đồng thời với rollout phiên bản mà không có kế hoạch tương thích và kiểm tra failover.

## 9. Configuration và feature flag đồng bộ giữa region

Cùng image không có nghĩa các region có cùng hành vi. Cấu hình hoặc flag khác nhau có thể tạo ra một tổ hợp chưa được kiểm thử.

Cần quản lý:

- Config revision và thời điểm áp dụng theo region.
- Flag default và fallback khi control plane mất kết nối.
- Region targeting và cohort assignment ổn định.
- Secret/certificate version.
- Routing weight và maintenance state.
- Thứ tự rollout config so với application code.

Ví dụ v2 chỉ hoạt động khi flag \`checkout.newPricing\` đã được phát đến region. Nếu Region A bật flag trước nhưng Region B còn v1, failover có thể đưa người dùng vào code không hiểu dữ liệu hoặc hành vi mới.

Một chính sách an toàn là deploy code tương thích trước, đồng bộ config/flag sau, rồi mới bật hành vi theo cohort hoặc region. Khi rollback, phải biết flag nào cần OFF, config revision nào cần quay lại và liệu dữ liệu đã được ghi có tương thích không.

Không để mỗi region tự chỉnh flag production mà không có audit và nguồn cấu hình chuẩn. Nếu có override vùng, ghi rõ owner, thời hạn và precedence.

## 10. Chiến lược rollout đa vùng

### 10.1. Rollout theo từng region

Một quy trình tham khảo:

1. Mở rộng schema hoặc contract theo hướng tương thích.
2. Nâng cấp consumer và dependency cần thiết ở tất cả region.
3. Chọn một region ít rủi ro làm canary region.
4. Deploy v2 nhưng giữ hành vi mới OFF nếu có feature flag.
5. Chạy smoke test, contract test và synthetic transaction tại region đó.
6. Chuyển một phần traffic trong region, theo dõi SLI và business metric.
7. Mở rộng sang region tiếp theo khi gate đạt.
8. Giữ các region cũ trong thời hạn tương thích đã định.
9. Sau khi mọi region và consumer đã chuyển, mới bật tính năng hoặc contract mới.
10. Chỉ contract/drop cấu trúc cũ khi hết rollback window và mọi consumer đã được xác nhận.

### 10.2. Vì sao không nâng tất cả region cùng lúc?

Nâng đồng thời làm tăng blast radius. Nếu v2 có lỗi schema, routing hoặc dependency, mọi region có thể gặp sự cố cùng lúc và không còn vùng stable để nhận traffic.

Tuy nhiên, rollout tuần tự cũng tạo giai đoạn version skew dài hơn. Vì vậy, thay đổi phải tương thích trong toàn bộ thời gian chuyển tiếp và có deadline để hoàn tất việc nâng cấp region cũ.

### 10.3. Chọn canary region

Region đầu tiên nên có:

- Đủ traffic để tạo tín hiệu đại diện.
- Khả năng quan sát và rollback tốt.
- Capacity dư để xử lý lỗi.
- Ít phụ thuộc đặc thù chưa được kiểm thử.
- Quy trình failover có thể kiểm soát.
- Người trực và owner sẵn sàng.

Không nhất thiết chọn region có traffic nhỏ nhất nếu nó có dữ liệu, cấu hình hoặc dependency khác biệt đáng kể. Canary region cần đại diện đủ cho rủi ro mà nhóm muốn kiểm chứng.

### 10.4. Region rollout matrix

| Giai đoạn | Region A | Region B | Region C | Điều kiện đi tiếp |
| --- | --- | --- | --- | --- |
| Baseline | v1 | v1 | v1 | Baseline SLI ổn định |
| Canary | v2, flag OFF | v1 | v1 | Smoke/contract pass |
| Expand 1 | v2, traffic nhỏ | v2, flag OFF | v1 | A ổn định, B tương thích |
| Expand 2 | v2 | v2 | v2, flag OFF | Tất cả region Ready |
| Enable | v2 + flag ON theo cohort | v2 + flag ON | v2 + flag ON | Business guardrail đạt |
| Contract | v2 | v2 | v2 | Hết rollback window, không còn consumer cũ |

Đây là mẫu tiến trình. Có thể giữ flag OFF lâu hơn hoặc bật theo region/cohort nếu sản phẩm yêu cầu. Không chuyển sang contract chỉ vì mọi Deployment đều báo Available.

## 11. Failover khi các region chạy khác phiên bản

Failover có thể xảy ra đúng lúc rollout chưa hoàn tất. Đây là bài kiểm tra thực tế của compatibility matrix.

### 11.1. Trước failover

- Xác định region nào đang nhận traffic và region nào có thể nhận failover.
- Kiểm tra version, config revision, schema và event consumer ở từng region.
- Xác định replication lag và RPO hiện tại.
- Kiểm tra capacity của region dự phòng.
- Xác minh route, DNS, certificate, token và session tương thích.
- Đảm bảo region dự phòng không chạy job/worker gây side effect trùng.

### 11.2. Trong failover

- Chuyển traffic theo quy trình đã diễn tập.
- Xác nhận health check ở region đích.
- Theo dõi lỗi do version skew, stale data và dependency.
- Giữ idempotency cho retry và request có thể được gửi lại.
- Ngăn writer cũ tiếp tục ghi nếu quyền primary đã chuyển.
- Không đồng thời tiếp tục rollout trong lúc failover chưa ổn định trừ khi incident commander cho phép.

### 11.3. Sau failover

- Xác nhận traffic thực sự đến region đích.
- Kiểm tra read-after-write và dữ liệu mới nhất có thể nhìn thấy.
- Đối soát event, queue và giao dịch trong thời gian chuyển vùng.
- Kiểm tra SLI, saturation và business metric.
- Quyết định giữ phiên bản hiện tại, rollback hoặc forward fix.
- Chỉ failback sau khi region ban đầu khỏe và dữ liệu đã đồng bộ.

### 11.4. Ví dụ failover từ A v2 sang B v1

Nếu A đang chạy v2 và B vẫn v1, failover sang B chỉ an toàn khi:

- B hiểu API request của client và dữ liệu đã được A ghi.
- Database schema dùng chung vẫn tương thích v1.
- Event do A phát không làm consumer v1 lỗi.
- Token/session mới vẫn được B xác thực.
- B có capacity và config cần thiết.
- Retry không tạo giao dịch trùng.

Nếu bất kỳ điều kiện nào không đạt, có thể cần giữ maintenance, route tới một region tương thích khác hoặc triển khai v2 vào B trước khi mở traffic. Không chuyển route chỉ vì health check của B trả xanh.

## 12. Kubernetes: tổ chức deployment và kiểm tra version theo cluster

Kubernetes Deployment quản lý Pod trong một cluster. Multi-region thường có cluster riêng theo region hoặc một nền tảng quản lý nhiều cluster; mỗi cluster cần được cập nhật và quan sát độc lập.

### 12.1. Gắn version và region label

Ví dụ Pod template:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: v2
        region: region-a
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
~~~

Label \`region\` trong ví dụ là metadata do nhóm gắn; nếu cluster đã có topology labels chuẩn, ưu tiên dùng label node/cluster do nền tảng cung cấp. Không dùng label tự khai báo thay cho xác thực vị trí hạ tầng.

### 12.2. Kiểm tra từng context

~~~bash
kubectl config get-contexts

kubectl --context region-a -n production get deployment checkout
kubectl --context region-a -n production get pods -l app=checkout -L version
kubectl --context region-a -n production rollout status deployment/checkout --timeout=300s

kubectl --context region-b -n production get deployment checkout
kubectl --context region-b -n production get pods -l app=checkout -L version
~~~

Context name chỉ là ví dụ; dùng context đã được tổ chức cấu hình. Trước lệnh thay đổi, xác minh context/cluster để tránh deploy nhầm region.

### 12.3. Dùng manifest và image digest nhất quán

- Dùng image digest bất biến thay vì tag mutable.
- Lưu manifest theo release ID và commit.
- Tách config theo region nhưng có version/revision.
- Kiểm tra policy, secret reference và resource profile khác nhau.
- Dùng GitOps hoặc pipeline có trạng thái theo cluster để biết region nào đã sync.

Không giả định \`kubectl apply\` ở một context đã cập nhật tất cả cluster. Mỗi region có tiến độ, lỗi và trạng thái rollout riêng.

### 12.4. Kiểm tra readiness không đủ để xác nhận tương thích

Readiness chỉ xác nhận Pod có thể phục vụ theo logic probe. Cần bổ sung:

- Contract test giữa service v1/v2.
- Synthetic transaction xuyên region.
- Event publish/consume test.
- Kiểm tra schema migration state.
- Kiểm tra cache/session/token.
- Kiểm tra replication lag và business consistency.
- Failover drill có kiểm soát.

## 13. Ví dụ API/event/schema trong giai đoạn chuyển tiếp

Giả sử v2 thêm trường \`pricingVersion\` vào response và event \`OrderCreated\`.

**Giai đoạn 1 — Consumer-first**

- Deploy consumer mới ở mọi region; consumer đọc được event cũ và mới.
- Không producer nào bắt buộc phát field mới.
- Contract test xác nhận consumer v1/v2 hiểu schema cũ.

**Giai đoạn 2 — Expand schema**

- Thêm cột \`pricing_version\` nullable/default an toàn.
- Mọi region xác nhận schema đã được áp dụng.
- v1 tiếp tục chạy mà không cần field này.

**Giai đoạn 3 — Deploy producer mới**

- Deploy API v2 ở Region A, giữ flag OFF.
- Kiểm tra API v2 gọi service v1 và event v2 consumer v1/v2 theo compatibility matrix.
- Deploy v2 ở các region còn lại.

**Giai đoạn 4 — Enable hành vi**

- Bật flag theo cohort/region.
- Theo dõi event parse error, queue lag, data mismatch và business metric.
- Nếu cần rollback, tắt flag và dùng artifact cũ chỉ khi schema/data còn tương thích.

**Giai đoạn 5 — Contract**

- Xác nhận không còn producer/consumer v1.
- Hết rollback retention window.
- Đối soát dữ liệu và event replay window.
- Sau approval mới drop cột hoặc gỡ decoder cũ.

## 14. Kiểm thử version compatibility trước release

Một bộ kiểm thử đa vùng nên bao gồm:

| Kiểm thử | Cách thực hiện | Điều cần chứng minh |
| --- | --- | --- |
| API contract | Consumer v1 gọi provider v2 và ngược lại nếu được hỗ trợ | Request/response tương thích |
| Schema compatibility | Chạy migration expand cùng code cũ/mới | Không phá v1 |
| Event compatibility | Producer v2 phát event cho consumer v1 | Consumer không reject/diễn giải sai |
| Cache/session | Tạo state ở v2 rồi đọc ở v1 | Serialization/token tương thích |
| Config skew | Giả lập config revision khác nhau | Hành vi fallback an toàn |
| Replication lag | Tăng lag trong môi trường test | Retry/read consistency đúng |
| Failover | Route traffic sang region phiên bản cũ | Request và dữ liệu vẫn hợp lệ |
| Rollback | Rollback một region sau khi region khác đã ghi dữ liệu mới | Phiên bản cũ đọc được state hoặc có forward plan |
| Event replay | Replay event lịch sử vào consumer mới | Decoder và idempotency đúng |
| Load | Tăng traffic tại region nhận failover | Capacity và SLO đạt |

### 14.1. Test matrix tối thiểu

Với v1 và v2, kiểm thử tối thiểu các tổ hợp:

- API v1 ↔ API v2.
- Producer v1 → Consumer v2.
- Producer v2 → Consumer v1 nếu tổ hợp này có thể tồn tại.
- App v1 ↔ schema expanded.
- App v2 ↔ schema expanded.
- Token/session/cache tạo bởi v2 được v1 đọc nếu failover yêu cầu.
- Region A v2 ghi dữ liệu, Region B v1 đọc dữ liệu sau replication.
- Region A v2 fail, traffic chuyển sang Region B v1.
- Rollback một region trong khi region khác tiếp tục v2.

Không cần test mọi cặp nếu kiến trúc chứng minh không có đường giao tiếp hoặc dữ liệu chung. Nhưng phải ghi rõ vì sao tổ hợp đó không thể xảy ra.

## 15. Runbook xử lý lỗi tương thích đa vùng

### Trước release

- Lập compatibility matrix cho app, API, schema, event, cache, token và config.
- Xác định region canary và thứ tự triển khai.
- Chạy consumer/provider contract tests.
- Kiểm tra migration expand và event schema.
- Xác định RPO/RTO, replication lag và writer ownership.
- Xác nhận feature flag, routing và rollback.
- Diễn tập failover khi region chạy phiên bản cũ.

### Trong rollout

- Theo dõi version và config revision theo region.
- Không bật producer/schema mới trước khi consumer tương thích.
- Không drop field/cột/event cũ khi còn region dùng.
- Kiểm tra synthetic transaction xuyên region.
- Theo dõi error, latency, queue lag, replication lag và business metric.
- Giữ rollback window và capacity vùng stable.

### Khi phát hiện incompatibility

1. Dừng mở rộng rollout.
2. Xác định region và tổ hợp phiên bản bị ảnh hưởng.
3. Giữ traffic ở region/backend đã xác minh tương thích.
4. Tắt flag hoặc ngừng producer mới nếu đó là nguồn phát sinh.
5. Không xóa schema/event/cache cần cho rollback.
6. Kiểm tra dữ liệu đã ghi và side effect.
7. Chọn rollback, forward fix hoặc data repair theo compatibility matrix.
8. Xác minh request, event, replication và nghiệp vụ sau phục hồi.

### Trước khi kết thúc

- Xác nhận tất cả region ở trạng thái version/config mong muốn.
- Không còn traffic hoặc event tới consumer cũ ngoài kế hoạch.
- Replication lag và queue backlog trong ngưỡng.
- Schema/event compatibility window đã hết.
- Owner phê duyệt contract/decommission.
- Lưu release matrix, kết quả test, timeline và quyết định.

## 16. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ kiểm tra v2 ↔ v2 | Bỏ sót v2 gọi service v1 trong rollout | Test tổ hợp version skew thực tế |
| Drop cột sau khi một region lên v2 | Region v1 còn lại lỗi query | Expand trước, contract sau khi mọi consumer cũ hết |
| Producer v2 phát event mới trước khi consumer v1 sẵn sàng | Message bị reject hoặc poison | Consumer-first rollout |
| Cùng field nhưng đổi ý nghĩa | JSON parse được nhưng nghiệp vụ sai | Contract test ngữ nghĩa và version hóa ruleset |
| Dùng chung cache key cho format không tương thích | Deserialize lỗi hoặc đọc sai state | Version hóa key/serialization |
| Bật flag không đồng bộ giữa region | Failover tạo hành vi khác nhau | Config revision, propagation metric và fallback |
| Cho hai region cùng ghi mà không có conflict rule | Lost update hoặc split brain | Single-writer/fencing hoặc thiết kế multi-writer rõ |
| Bỏ qua replication lag | Read-after-write không nhất quán | Watermark, consistency token và routing |
| Failover chỉ dựa trên health check | Region khỏe về process nhưng không hiểu dữ liệu mới | Kiểm tra version/schema/event/session trước route |
| Rollback code nhưng giữ migration phá hủy | Code cũ không chạy được | Kiểm tra data compatibility trước rollback |
| Rollout đồng thời mọi region | Blast radius toàn hệ thống | Canary region và rollout theo nấc |
| Không đặt deadline cho version skew | Hệ thống duy trì nhiều contract lâu dài | Đặt sunset date và owner cho từng phiên bản cũ |

## 17. Bài thực hành: rollout v2 khi Region B vẫn chạy v1

### Mục tiêu

- Triển khai v2 ở Region A trong khi Region B vẫn chạy v1.
- Kiểm chứng API/event/schema tương thích.
- Mô phỏng failover từ A sang B.
- Kiểm tra dữ liệu sau replication.
- Thực hiện rollback một region mà không phá region còn lại.

### Điều kiện lab

- Hai Kubernetes cluster thử nghiệm hoặc hai namespace/context mô phỏng hai region.
- Ứng dụng checkout v1/v2 có endpoint version và synthetic transaction.
- Database sandbox có schema expand.
- Message broker hoặc event fixture có producer/consumer v1/v2.
- Global routing giả lập hoặc service gateway có thể đổi backend.
- Dashboard có metric theo region/version.
- Không thực hiện migration phá hủy trên dữ liệu production.

### Thực hành A — API compatibility

1. Deploy API v1 tại Region B.
2. Deploy API v2 tại Region A.
3. Cho v2 gọi dependency v1 và chạy consumer-driven contract test.
4. Thêm field optional vào response v2.
5. Xác nhận consumer v1 vẫn parse và xử lý đúng.
6. Thử đổi đơn vị/ý nghĩa một field trong lab; xác nhận semantic contract test bắt được lỗi.

### Thực hành B — Schema và event compatibility

1. Áp dụng migration expand ở database sandbox.
2. Xác nhận app v1 và v2 đều chạy trên schema expanded.
3. Deploy consumer mới tại cả hai region.
4. Phát event v2 từ Region A.
5. Xác nhận consumer v1 có thể xử lý nếu tổ hợp này được hỗ trợ.
6. Tăng replication lag giả lập và quan sát watermark/read-after-write.
7. Không thực hiện contract/drop field trong giai đoạn v1 còn chạy.

### Thực hành C — Failover

1. Định tuyến traffic chính đến Region A v2.
2. Tạo một giao dịch thử và ghi nhận transaction ID/version.
3. Chặn Region A trong môi trường lab.
4. Chuyển traffic sang Region B v1.
5. Xác nhận B đọc được dữ liệu và token/session của giao dịch.
6. Kiểm tra retry không tạo giao dịch trùng.
7. Đối soát event, queue và replication lag sau failover.

### Thực hành D — Rollback một region

1. Cho cả hai region chạy v2 sau khi rollout thành công.
2. Giữ schema expanded và event consumer tương thích.
3. Rollback Region A về v1 trong khi Region B vẫn v2.
4. Xác nhận cả hai phiên bản đọc/ghi state đúng.
5. Kiểm tra config/flag và traffic routing.
6. Ghi điều kiện cuối cùng để contract schema cũ sau khi hết rollback window.

### Nhật ký lab

| Mốc | Region A | Region B | Schema | Event consumer | Route | Kết quả |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | v1 | v1 | S1 | v1 | A | PASS |
| Expand | v1 | v1 | S2 | v1 | A | v1 vẫn chạy |
| Consumer-first | v1 | v1 | S2 | v2 | A | Consumer đọc event cũ |
| Canary | v2 | v1 | S2 | v2/v1 theo matrix | A | Contract pass |
| Failover | lỗi/đóng | v1 | S2 | v2 | B | Đọc dữ liệu đúng |
| Expand all | v2 | v2 | S2 | v2 | A/B | SLI pass |
| Rollback drill | v1 | v2 | S2 | v2 | A/B | Mixed version vẫn hợp lệ |
| Contract | v2 | v2 | S3 | v2 | A/B | Chỉ sau approval |

Các trạng thái và phiên bản trong bảng là ví dụ. Trong lab thực tế, ghi rõ region, image digest, schema version, event schema ID, config revision và timestamp.

## 18. Tự kiểm tra kiến thức

1. Vì sao version skew là trạng thái bình thường trong rollout đa vùng nhưng vẫn cần kiểm soát?
2. Tổ hợp v2 producer → v1 consumer có thể gây lỗi gì?
3. Vì sao thêm field optional thường an toàn hơn đổi ý nghĩa field hiện có?
4. Khi nào được phép contract/drop cột database cũ?
5. Vì sao cần nâng consumer trước producer trong event-driven system?
6. Nếu Region A ghi dữ liệu rồi failover sang Region B có replication lag, người dùng có thể gặp vấn đề gì?
7. Cache/session/token tạo bởi v2 cần kiểm tra gì trước khi route sang region v1?
8. Vì sao health check xanh không đủ để xác nhận region sẵn sàng nhận traffic sau failover?
9. Cần cơ chế gì để ngăn hai region cùng ghi khi chỉ một region được phép làm primary?
10. Khi nào rollback một region về v1 vẫn an toàn dù region khác tiếp tục chạy v2?

**Gợi ý đối chiếu:** (1) rollout tuần tự và failover tạo ra các phiên bản cùng tồn tại; (2) parse error, poison message hoặc diễn giải sai event; (3) consumer cũ thường có thể bỏ qua field mới, còn đổi meaning phá contract; (4) mọi region/consumer cũ đã ngừng dùng, hết rollback window, dữ liệu đã đối soát và có approval; (5) consumer phải hiểu schema mới trước khi producer phát; (6) stale read, thiếu giao dịch vừa ghi hoặc retry trùng; (7) serialization, key, claim, signing key và TTL; (8) health chỉ kiểm tra process, chưa kiểm tra API/schema/data/event/capacity; (9) leader election, lease và fencing token; (10) schema/event/cache vẫn tương thích và mọi dữ liệu do v2 ghi đều đọc được bởi v1 hoặc có forward recovery plan.

---

**Nguyên tắc vận hành:** rollout đa vùng phải coi version skew là điều kiện thiết kế. Giữ API, schema, event, cache, token và business semantics tương thích trong suốt thời gian chuyển tiếp; nâng consumer trước producer, expand trước contract, kiểm tra failover và chỉ loại bỏ phiên bản cũ sau khi mọi region cùng dependency đã qua gate.
