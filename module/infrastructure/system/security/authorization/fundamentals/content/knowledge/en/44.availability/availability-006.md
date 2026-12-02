# Dependency isolation: cô lập phụ thuộc để hệ thống phân quyền duy trì khả dụng

Khi một API cần kiểm tra quyền trước khi đọc, sửa, xóa hoặc xuất dữ liệu, nó thường phụ thuộc nhiều thành phần: xác thực session/token, dịch vụ membership, cơ sở dữ liệu tài nguyên, policy decision point (PDP), policy information point (PIP), kho chính sách và hệ thống audit. Một phụ thuộc chậm hoặc gặp sự cố có thể làm **toàn bộ chuỗi request chờ đợi, tiêu hết connection pool và khiến các tính năng không liên quan cũng bị gián đoạn**.

**Dependency isolation** là cách thiết kế các ranh giới lỗi, giới hạn sử dụng tài nguyên và quy tắc suy giảm dịch vụ để sự cố của một phụ thuộc không tự động lan thành sự cố toàn hệ thống. Trong authorization, mục tiêu luôn có hai vế: **bảo vệ tính khả dụng** và **không vô tình mở quyền khi thiếu bằng chứng để cho phép**.

Bài thuộc chương **Availability** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Kiến thức được gắn với mô hình **subject – action – resource – context**, phân biệt authentication và authorization, RBAC/ABAC, quyền trên từng đối tượng và tenant, thực thi quyết định tại server, quản trị policy, audit và kiểm thử các lỗ hổng truy cập.

Ví dụ xuyên suốt: một SaaS quản lý tài liệu có tenant A và B. Khi dịch vụ PDP hoặc membership của tenant A gặp sự cố, request cập nhật tài liệu của A không được tự chuyển thành `Permit`; đồng thời lỗi hoặc lưu lượng bất thường tại A không nên chiếm hết kết nối và tài nguyên khiến request hợp lệ của tenant B không còn được xử lý.

## 1. Dependency isolation là gì và không phải là gì?

Trong ngữ cảnh hệ thống phân quyền, *dependency* là thành phần mà một thao tác cần sử dụng hoặc nhận kết quả từ đó. *Isolation* nghĩa là đặt giới hạn và kiểm soát giữa các thành phần để một lỗi không vô hạn chiếm CPU, thread, kết nối, bộ nhớ, thời gian chờ hoặc quyền truy cập.

| Mục tiêu | Ví dụ đạt mục tiêu | Điều không được đánh đổi |
| --- | --- | --- |
| Giới hạn vùng ảnh hưởng (*blast radius*) | Tenant A quá tải không chiếm mọi slot gọi PDP | Tenant B không được dùng kết quả quyền của A |
| Giới hạn thời gian | PDP chậm bị hủy theo deadline của request | Timeout không trở thành `allow` |
| Giới hạn tài nguyên | Mỗi dependency có pool/concurrency budget | Không loại bỏ kiểm tra resource để tiết kiệm chi phí |
| Suy giảm có kiểm soát | Tính năng public hoặc dữ liệu không nhạy cảm vẫn hoạt động khi đường kiểm quyền nhạy cảm gặp sự cố | Chỉ cho phép hành vi đã được chính sách thiết kế trước |
| Khôi phục nhanh | Circuit breaker ngăn request liên tục dồn vào dependency lỗi | Trạng thái breaker `open` không có nghĩa bypass policy |
| Quan sát và khoanh vùng | Có metric/tracing theo dependency, operation, tenant group | Không tiết lộ token hoặc dữ liệu tenant trong log |

**Isolation không đồng nghĩa với bỏ qua dependency.** Nếu membership service không khả dụng, gọi hàm `return true` để giảm lỗi sẽ tăng availability bằng cách phá vỡ security. Tương tự, tách PDP thành service riêng nhưng để mọi API dùng chung một connection pool không giới hạn cũng chưa tạo được ranh giới lỗi hiệu quả.

## 2. Nhận diện chuỗi phụ thuộc của một quyết định quyền

Một request sửa tài liệu có thể đi theo đường sau:

```mermaid
flowchart TD
    C[Client] --> A[API / PEP]
    A --> I[Validate cookie / access token]
    I --> S[Session state or verified token facts]
    S --> M[Membership / grants]
    M --> R[Load resource within verified tenant]
    R --> P[PDP: policy decision]
    P --> PI[PIP / trusted attributes]
    P --> PR[Policy snapshot / repository]
    P --> D{Permit, Deny, Indeterminate?}
    D -->|Permit| W[Guarded business operation]
    D -->|Deny| X[Reject by policy]
    D -->|Error| Y[Fail closed + service error]
    W --> DB[(Database transaction)]
    DB --> O[Audit/outbox and response]
```

Trong thực tế, PIP và policy snapshot có thể đã được tích hợp/cached, các lệnh tải dữ liệu có thể chạy song song khi an toàn, và audit có thể đi qua outbox. DFD là cách diễn tả **quan hệ logic** chứ không bắt buộc mọi hệ thống phải có từng microservice riêng.

Đối với mỗi dependency, cần trả lời:

1. Thành phần đó cung cấp dữ liệu gì: danh tính, trạng thái phiên, membership, owner, classification, policy revision hay audit?
2. Dữ liệu này có **bắt buộc cho quyết định** không?
3. Có nguồn đã kiểm chứng và còn đủ tươi để sử dụng khi dependency mất kết nối không?
4. Timeout, retry, circuit breaker và giới hạn concurrency nằm ở đâu?
5. Sự cố có làm ảnh hưởng các request tenant/hành động không liên quan không?
6. PEP xử lý `Deny`, `NotApplicable`, `Indeterminate` và lỗi hạ tầng khác nhau thế nào?
7. Tại thời điểm commit, quyền và trạng thái tài nguyên có thể đã đổi hay không?

## 3. Phân loại phụ thuộc theo tính bắt buộc

Không thể áp dụng cùng một chế độ fallback cho mọi phụ thuộc. Phân loại theo **hành động và chính sách an ninh**, không chỉ theo tên dịch vụ.

| Phụ thuộc | Khi nào là bắt buộc | Khi mất kết nối, cách xử lý an toàn |
| --- | --- | --- |
| Xác thực session/token | Mọi request cần danh tính | Không nhận principal không kiểm chứng; xử lý token offline chỉ khi kiến trúc và yêu cầu thu hồi cho phép |
| Session/revocation store | Nếu chính sách bắt buộc kiểm trạng thái session hiện hành | Không dùng session bị thu hồi hoặc không thể xác minh; báo lỗi phù hợp |
| Membership/grant service | Khi quyết định dựa vào role hoặc quyền tenant hiện hành | Không tự giả định role; từ chối thực thi hoặc dùng snapshot đã được quy định rõ mức độ tươi |
| Resource DB | Khi phải biết tenant, owner, lock hoặc trạng thái đối tượng | Không coi thuộc tính thiếu là giá trị thuận lợi; không ghi dữ liệu |
| PDP | Khi action bắt buộc quyết định từ policy engine | Không chuyển timeout/`Indeterminate` thành `Permit` |
| Policy repository/distributor | Khi PDP cần snapshot policy còn hiệu lực | Chỉ dùng bản đã xác minh nếu quy tắc về revision/độ tươi cho phép; không dùng bản bất kỳ |
| Audit store | Tùy hành động: audit bắt buộc hay quan sát bổ trợ | Với tác vụ bắt buộc audit bền vững, không commit nếu thiếu bảo đảm; với telemetry không bắt buộc, có thể tách bất đồng bộ |
| Metrics/tracing exporter | Thường không cần để quyết định quyền | Cho phép logic tiếp tục, giảm mẫu/tách hàng đợi, không đợi exporter trước khi trả response |

**Authentication và authorization không được gộp thành một Boolean.** Một token có chữ ký hợp lệ có thể xác nhận user ID mà không chứng minh user vẫn có role `editor` trong tenant A, hoặc được phép thay đổi `doc-42`.

Cũng không thể kết luận “mọi lỗi IdP đều phải dừng mọi request”: hệ thống xác thực access token tự chứa bằng khóa tin cậy đã có có thể hoạt động trong một khoảng thời gian khi IdP không truy cập được, **nếu** kiểm tra issuer/audience/expiry, revocation và chính sách hiện hành vẫn được đáp ứng. Điều đó khác hẳn việc bỏ qua xác thực.

## 4. Chuỗi lỗi lan truyền và vì sao cần bulkhead

Xét tình huống PDP mất nhiều giây để trả kết quả. Mỗi API request giữ một connection/thread trong khi chờ. Lưu lượng tăng làm đầy pool, backlog kéo dài, dẫn tới timeout ở gateway, client retry và lại tăng lưu lượng. Cuối cùng ngay cả endpoint không cần PDP cũng có thể chậm vì dùng chung tài nguyên.

```mermaid
flowchart LR
    A[PDP slows down] --> B[Requests wait longer]
    B --> C[Shared pool exhausted]
    C --> D[Queue grows]
    D --> E[Gateway/client retries]
    E --> C
    C --> F[Unrelated endpoints fail]
```

**Bulkhead** lấy cảm hứng từ các khoang kín trên tàu: phân vùng tài nguyên để một khoang hỏng không làm chìm tất cả. Trong thực tế có thể là:

- Connection pool riêng cho PDP và các dịch vụ dữ liệu quan trọng.
- Giới hạn request đang xử lý đồng thời tại API, PDP hoặc service phụ thuộc.
- Queue có giới hạn, không cho yêu cầu chờ vô hạn.
- Worker pool riêng cho thao tác quyền nhạy cảm và tác vụ nền nặng.
- Quota hoặc fair scheduling theo tenant/nhóm tenant để tránh “noisy neighbor”.
- Replica, shard hoặc failure domain riêng cho phụ thuộc có yêu cầu cô lập mạnh.

**Bulkhead không làm tăng năng lực xử lý thực của dependency.** Nó giới hạn tổn hại do quá tải và giúp hệ thống phản hồi sớm hơn bằng lỗi có kiểm soát khi không thể xử lý an toàn.

Ví dụ: khi nhóm request xuất báo cáo đã chiếm hết slot cho PDP, không được để chúng chiếm toàn bộ slot của xác thực hoặc đọc tài liệu đã được phép. Tuy vậy, việc phân vùng phải dựa trên độ ưu tiên, ngân sách công suất và chính sách rõ ràng; không dùng một tenant ID chưa được xác minh để chọn pool ưu tiên.

## 5. Timeout, deadline và ngân sách thời gian

Một request có thể đi qua API → membership → database → PDP → audit. Nếu mỗi bước đều có timeout 5 giây, tổng thời gian chờ tuần tự có thể vượt xa SLO của API. **Request deadline** là giới hạn thời gian dành cho toàn bộ thao tác; các dependency nhận ngân sách còn lại, không tự bắt đầu đồng hồ mới bất kể deadline gốc.

Ví dụ minh họa với mục tiêu 300 ms, không phải SLO mặc định:

| Thành phần | Ngân sách dự kiến |
| --- | ---: |
| Xác minh danh tính và session | 40 ms |
| Membership và thuộc tính | 55 ms |
| Tải tài nguyên đã lọc tenant | 45 ms |
| PDP | 90 ms |
| Ghi/đọc và serialization | 40 ms |
| Dự phòng và overhead | 30 ms |
| **Tổng** | **300 ms** |

Khi membership đã dùng hết 130 ms thay vì 55 ms, không nên cho PDP nguyên 90 ms và còn kéo dài vô hạn ở bước ghi. Thời hạn còn lại phải được chuyển tới downstream. Một request hết ngân sách có thể bị từ chối/đánh dấu timeout mà **không thực thi tác động trái quyền**.

Lưu ý kỹ thuật:

- Dùng **deadline chung** được truyền theo request và signal/timeout phù hợp cho mỗi lời gọi.
- Driver HTTP/database phải **hỗ trợ hủy hoặc giới hạn thực sự**. `Promise.race` chỉ làm caller ngừng đợi; nó không tự hủy truy vấn còn chạy.
- Một lệnh ghi có thể đã được commit trước khi client nhận timeout. Với thao tác thay đổi trạng thái, cần idempotency key, operation status và cách phân biệt “chưa biết kết quả” với “chưa xảy ra”.
- Khi hết thời gian **trước quyết định Permit**, không có lý do cho phép nghiệp vụ tiếp tục.

## 6. Circuit breaker không phải cơ chế cấp quyền

Circuit breaker có thể chuyển qua ba trạng thái:

| Trạng thái | Hành vi | Mục tiêu |
| --- | --- | --- |
| **Closed** | Cho phép gọi dependency, đo lỗi/độ trễ | Vận hành bình thường |
| **Open** | Từ chối nhanh các lời gọi đến dependency đang lỗi | Không dồn thêm tải và giữ pool |
| **Half-open** | Cho một số ít lời gọi thử có kiểm soát | Kiểm tra khả năng phục hồi |

Dùng circuit breaker cho PDP hoặc membership có thể giảm thời gian API phải chờ khi downstream đang hỏng. Nhưng nếu breaker mở, **PEP vẫn không có quyết định cho phép**. Kết quả phải là lỗi không thể đánh giá quyền, được xử lý theo nguyên tắc fail closed; không được sửa thành `Permit` vì “dịch vụ chính sách tạm thời không hoạt động”.

Nên phân biệt lỗi để điều khiển breaker:

- **Business Deny** là quyết định hợp lệ, **không** nên được tính là lỗi dependency.
- **Không có membership** là kết quả nghiệp vụ hợp lệ, khác với database mất kết nối.
- **Timeout, connection reset, malformed response, revision mismatch** là lỗi vận hành/tính toàn vẹn có thể ảnh hưởng breaker.
- **401 do token không hợp lệ** không có nghĩa PDP đang lỗi.
- **429/503 do hết công suất** có thể ảnh hưởng backpressure, nhưng cách mở breaker phải dựa trên chính sách chống cascade của hệ thống.

Nếu đặt breaker theo tenant, cần bảo đảm tenant được xác minh và không để attacker tạo vô hạn key phá bộ nhớ. Nếu đặt chung cho cả cụm, cân nhắc rủi ro một tenant gây mất quyền truy cập cho tenant khác.

## 7. Retry, backoff và giới hạn khuếch đại tải

Retry có ích khi lỗi tạm thời nhưng dễ gây **retry storm** nếu mọi lớp (gateway, service, SDK, worker) đều retry cùng một lời gọi.

Ví dụ một request đi qua ba lớp và mỗi lớp retry 3 lần: số lần gọi downstream có thể nhân lên đáng kể, phụ thuộc cách phối hợp. Không nên để từng lớp tự retry mà không có ngân sách toàn cục.

Nguyên tắc an toàn:

1. Có **retry budget** gắn với deadline gốc, giới hạn tổng số thử và concurrency.
2. Chỉ retry những lỗi có khả năng tạm thời; không retry `Deny` hoặc credential không hợp lệ.
3. Dùng exponential backoff với jitter cho retry phù hợp, tôn trọng `Retry-After` nếu giao thức cung cấp và còn trong ngân sách.
4. Không tự retry thao tác ghi **không idempotent** sau timeout khi chưa biết commit thành công hay chưa. Dùng idempotency key và trạng thái operation để xử lý.
5. Khi circuit breaker mở, không cho mỗi request liên tục retry vượt breaker.
6. Với lỗi PDP, retry không được làm thay đổi quy tắc **chỉ thực thi khi nhận Permit hợp lệ**.

Một fallback “cho phép tạm thời rồi kiểm tra lại sau” không thích hợp cho hành động cập nhật tài liệu, gán role hoặc xuất dữ liệu nhạy cảm. Nếu business có chế độ hoạt động offline đặc biệt, nó phải là một **chính sách ủy quyền đã thiết kế từ trước** với tài nguyên, thời hạn, khả năng thu hồi và audit rõ ràng.

## 8. Fail closed và availability: chọn degradation theo hành động

Fail closed là nguyên tắc **không thực hiện hành động được bảo vệ khi thiếu căn cứ Permit hợp lệ**. Nó không bắt buộc luôn trả cùng một HTTP status hay đóng cửa mọi chức năng.

| Tình huống | Hành vi phù hợp | Vì sao |
| --- | --- | --- |
| PDP timeout khi `document:delete` | Từ chối thực thi, trả lỗi phụ thuộc phù hợp | Không có quyết định cho phép |
| Membership không tải được khi user muốn export | Không xuất, ghi lỗi vận hành | Không xác minh được quyền tenant và scope |
| Role đã bị thu hồi, cache cũ còn `editor` | Không dùng cache vượt giới hạn freshness đã cam kết | Tránh stale authorization |
| IdP không truy cập được nhưng JWT đã được kiểm chứng offline đầy đủ | Có thể tiếp tục xác thực trong giới hạn thiết kế | Không nhất thiết cần gọi IdP mỗi request |
| Audit telemetry phụ bị lỗi | Có thể xử lý tiếp nếu chỉ là quan sát không bắt buộc | Không biến metrics thành điểm lỗi cho logic nghiệp vụ |
| Audit bền vững là nghĩa vụ bắt buộc cho gán role | Không commit nếu không bảo đảm audit/outbox | Permit có nghĩa vụ cần thỏa |
| Dữ liệu public đã được công khai theo chính sách | Có thể phục vụ từ bản cache public hợp lệ | Không sử dụng cache private hoặc policy chưa xác minh |
| Không biết resource thuộc tenant nào | Không trả nội dung hoặc cho ghi | Thiếu dữ kiện cốt lõi |

**Deny** và **dependency failure** khác nhau: đều chặn side effect trái quyền, nhưng Deny có thể phản hồi 403/404, còn lỗi không đánh giá được cần status 5xx/503 hoặc hợp đồng lỗi tương đương. Phân biệt chúng giúp người dùng và hệ thống vận hành hiểu nguyên nhân, tránh tạo nhầm audit “user thiếu quyền” khi PDP thực tế không khả dụng.

Duy trì availability cho phần còn hoạt động bằng cách phân tách **feature theo mức nhạy cảm**, không bằng cách bỏ qua authorization của feature đang lỗi.

## 9. Cache policy, membership và decision khi dependency không sẵn sàng

Cache có thể giảm việc phụ thuộc vào dịch vụ từ xa nhưng là một phần của mô hình an ninh.

### 9.1. Cache policy snapshot

Bản policy bất biến có thể cache theo `scope/tenant + environment + revision + schemaVersion`. PDP có thể tiếp tục dùng bản đã xác minh nếu chính sách quy định rõ **max staleness** hoặc việc chấp nhận bản hiện hành đã được biết. Khi có cập nhật/thu hồi khẩn cấp, cần cơ chế invalidation hoặc kiểm tra epoch/version.

Lưu ý: cached bundle đúng về tính toàn vẹn **không tự chứng minh rằng nó vẫn là revision đang có hiệu lực**.

### 9.2. Cache membership/grant

Membership quyết định role nào có hiệu lực trong tenant cụ thể. Một cache theo mỗi `userId` nhưng gộp role của các tenant là sai phạm vi. Khóa cần gắn user–tenant và version, đồng thời có chiến lược thu hồi trong giới hạn được chấp nhận.

Nếu quyền `tenant_admin` vừa bị gỡ, việc tiếp tục dùng role cũ vì membership service tạm mất kết nối có thể vi phạm mục tiêu revocation. Với action có rủi ro cao, có thể buộc xác nhận grant hiện hành trước khi tiếp tục.

### 9.3. Cache quyết định Permit/Deny

Decision cache dễ sai hơn: kết quả phụ thuộc subject, tenant, action, resource, owner/state, policy/grants version, session assurance và điều kiện ngữ cảnh. Không được dùng `Permit(document:read)` để cho `document:export`, hoặc dùng `Permit` trên doc A cho doc B.

Không có TTL mặc định an toàn cho mọi loại quyền. Hãy đặt giới hạn theo rủi ro và yêu cầu thu hồi. **Cache lỗi hoặc không đủ độ tươi phải dẫn đến đánh giá lại/từ chối, không cho qua**.

### 9.4. Không tạo cache stampede

Khi cache đồng loạt hết hạn, nhiều request có thể cùng gọi membership/PDP, làm trầm trọng sự cố. Các kỹ thuật `singleflight`, hạn chế refill đồng thời, TTL có jitter và backpressure có thể giúp giảm tải. Nhưng kết quả refill vẫn phải qua kiểm chứng scope, revision và độ tươi trước khi dùng.

## 10. Cô lập theo tenant và tránh noisy neighbor

SaaS nhiều tenant có nguy cơ một tenant chạy batch export lớn làm hết pool kiểm quyền của toàn hệ thống.

Các ranh giới có thể áp dụng:

- **Quota/fair scheduling theo tenant xác minh:** giới hạn request, batch size, export job và concurrency theo tenant.
- **Pool riêng theo class workload:** interactive read, quản trị quyền, xuất dữ liệu, nền/worker có thể có ngân sách tài nguyên khác nhau.
- **Admission control:** trả 429 hoặc 503 khi vượt quota/công suất, thay vì chấp nhận mọi request rồi giữ thread quá lâu.
- **Isolation cho job:** queue tách lớp công việc, retry budget và dead-letter handling có kiểm soát.
- **Tách failure domain:** replica/shard/region phù hợp cho tenant hoặc nhóm tải cao, với dữ liệu/quyền không bị trộn.
- **Giới hạn policy evaluation:** cap batch items, số rule hoặc thời gian tính toán theo thiết kế để một request không tiêu thụ tài nguyên vô hạn.

Có thể dùng `tenantId` từ request làm **gợi ý chọn tenant cần xác minh**, không phải căn cứ tin cậy để tự cấp quota cao hoặc role admin. Thứ tự đúng là xác thực principal, xác minh membership/tenant, rồi áp dụng quota/priority của phạm vi tương ứng.

Nếu cần quota sơ bộ trước authentication để chống quá tải, sử dụng giới hạn theo connection/IP/client credential ở lớp edge; đó không thay thế quota tenant đã xác minh.

## 11. Ví dụ TypeScript: authorization chịu lỗi mà không fail open

Ví dụ sau minh họa API đọc tài liệu trong Node.js có hỗ trợ `AbortSignal.timeout` và `AbortSignal.any`. Nó không tự triển khai mã hóa JWT; `RequestContext` được giả định đã hình thành sau bước xác thực đáng tin cậy. Các port phải **hỗ trợ hủy I/O và giới hạn công suất thực sự**; việc chỉ truyền signal vào type không tự tạo bulkhead.

```ts
type RequestContext = Readonly<{
  userId: string;
  tenantId: string;       // Tenant đã được xác minh với principal
  requestId: string;
  requestSignal: AbortSignal;
}>;

type Membership = Readonly<{
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly string[];
  grantsVersion: string;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "internal" | "restricted";
  title: string;
}>;

type Decision = Readonly<{
  effect: "Permit" | "Deny" | "Indeterminate";
  scopeKey: string;
  resourceId: string;
  action: "document:read";
  policyRevision: string;
}>;

type Ports = {
  // Mỗi client thật phải có deadline, pool/bulkhead và backpressure.
  getMembership(
    userId: string, tenantId: string, signal: AbortSignal
  ): Promise<Membership | null>;

  findDocumentInTenant(
    documentId: string, tenantId: string, signal: AbortSignal
  ): Promise<Document | null>;

  // Port chỉ trả snapshot policy được xác minh đúng scope,
  // revision có hiệu lực theo giới hạn freshness và schema hợp lệ.
  decide(input: {
    userId: string;
    tenantId: string;
    roles: readonly string[];
    grantsVersion: string;
    action: "document:read";
    resource: Document;
    requestId: string;
    signal: AbortSignal;
  }): Promise<Decision>;
};

class Unauthenticated extends Error {}
class Forbidden extends Error {}
class NotFound extends Error {}
class DependencyUnavailable extends Error {}

export async function readDocument(
  ctx: RequestContext,
  documentId: string,
  ports: Ports
): Promise<{ id: string; title: string }> {
  if (!ctx.userId || !ctx.tenantId) throw new Unauthenticated();

  // Một deadline end-to-end cho toàn bộ hoạt động phụ thuộc.
  // Yêu cầu runtime Node.js hỗ trợ AbortSignal.any/timeout.
  const signal = AbortSignal.any([
    ctx.requestSignal,
    AbortSignal.timeout(300)
  ]);

  let membership: Membership | null;
  try {
    membership = await ports.getMembership(
      ctx.userId, ctx.tenantId, signal
    );
  } catch {
    throw new DependencyUnavailable("MEMBERSHIP_UNAVAILABLE");
  }

  // Không có membership hợp lệ là từ chối quyền, khác lỗi kết nối.
  if (
    !membership ||
    membership.userId !== ctx.userId ||
    membership.tenantId !== ctx.tenantId ||
    membership.status !== "active"
  ) {
    throw new Forbidden();
  }

  let document: Document | null;
  try {
    // Query phải bao gồm cả document ID và tenant ID.
    document = await ports.findDocumentInTenant(
      documentId, ctx.tenantId, signal
    );
  } catch {
    throw new DependencyUnavailable("RESOURCE_UNAVAILABLE");
  }

  if (!document) throw new NotFound();
  if (document.tenantId !== ctx.tenantId) {
    // Phòng thủ thêm nếu repository triển khai sai.
    throw new DependencyUnavailable("RESOURCE_SCOPE_MISMATCH");
  }

  let decision: Decision;
  try {
    decision = await ports.decide({
      userId: ctx.userId,
      tenantId: ctx.tenantId,
      roles: membership.roles,
      grantsVersion: membership.grantsVersion,
      action: "document:read",
      resource: document,
      requestId: ctx.requestId,
      signal
    });
  } catch {
    throw new DependencyUnavailable("POLICY_UNAVAILABLE");
  }

  // Chống việc trả Permit của request/action/tenant khác.
  const expectedScope = "tenant:" + ctx.tenantId;
  if (
    decision.scopeKey !== expectedScope ||
    decision.resourceId !== document.id ||
    decision.action !== "document:read" ||
    !decision.policyRevision
  ) {
    throw new DependencyUnavailable("POLICY_RESPONSE_INVALID");
  }

  if (decision.effect === "Indeterminate") {
    throw new DependencyUnavailable("POLICY_INDETERMINATE");
  }
  if (decision.effect !== "Permit") throw new Forbidden();

  // Chỉ trả projection đã được policy cho phép.
  return { id: document.id, title: document.title };
}
```

Điểm cần chú ý:

1. `RequestContext` là kết quả đã xác thực, **không** lấy `userId`/`tenantId` nguyên xi từ header hoặc body của client. Middleware xác thực phải kiểm tra nguồn danh tính và membership/tenant theo chính sách.
2. Thời gian 300 ms chỉ là **ví dụ ngân sách**, không phải một SLO áp dụng cho mọi hệ thống. Trong thực tế deadline có thể đến từ gateway và được truyền xuyên các service.
3. `AbortSignal.any/timeout` giúp caller truyền tín hiệu hủy. Các client database/HTTP phải **thật sự nhận và tôn trọng signal**; nếu không, I/O bên dưới vẫn có thể chạy sau khi handler ngừng đợi.
4. Các port không biến lỗi hạ tầng thành `null` hoặc `Deny` giả. `null` từ membership/resource chỉ dùng cho tình huống đã xác minh **không tồn tại**. Timeout phải đi theo nhánh lỗi.
5. PDP phải kiểm tra chính sách RBAC/ABAC, object grants, tenant và phiên bản. Đối chiếu `policyRevision` không rỗng chỉ là một lớp kiểm tra; bản có đủ tươi/đúng scope hay không do contract của PDP/distributor và kiểm thử đảm bảo.
6. API cần ánh xạ `Forbidden` sang 403/404 tùy chính sách, `NotFound` sang 404, `DependencyUnavailable` sang lỗi dịch vụ 5xx/503 đã chuẩn hóa. Không tiết lộ nội dung policy, role hoặc dữ liệu của tenant khác trong response.
7. Với thao tác **ghi**, phải kiểm lại điều kiện ở commit (hoặc dùng transaction/conditional update), vì role, policy, owner, lock có thể thay đổi sau khi quyết định `Permit` được trả.

Mẫu ví dụ cô lập lỗi ở hợp đồng xử lý quyền, nhưng bulkhead/circuit breaker/connection pool/metrics **chưa được triển khai** trong code này. Chúng phải được cấu hình tại client, gateway, service và hạ tầng cùng những bài test tương ứng.

## 12. Audit: cô lập quan sát bổ trợ nhưng không bỏ nghĩa vụ bắt buộc

Một lỗi dễ gặp là gộp mọi log/audit vào một lời gọi đồng bộ bắt buộc, khiến service không trả kết quả nếu hệ thống log bị chậm. Ngược lại, chuyển mọi audit sang “fire-and-forget” có thể làm mất bằng chứng bắt buộc cho thao tác nhạy cảm.

Hãy phân loại:

| Loại ghi nhận | Ví dụ | Chiến lược đề xuất |
| --- | --- | --- |
| Metrics/tracing bổ trợ | Latency PDP, cache hit, timeout | Không chặn quyền, exporter có queue/limit riêng, tránh vô hạn bộ nhớ |
| Audit quyết định thông thường | `document:read denied` | Ghi theo yêu cầu tổ chức, có backpressure; không chứa token |
| Audit bắt buộc theo chính sách | Gán role, thay policy, xuất dữ liệu nhạy cảm | Bảo đảm bền vững trước hoặc cùng commit bằng transaction/outbox |
| Audit kết quả hành động | `role.assigned` sau transaction | Chỉ ghi completed khi thực sự commit |
| Incident event | PDP timeout, revision mismatch, breaker open | Có khả năng tra cứu/giám sát, hạn chế mất dấu trong sự cố |

**Transactional outbox** là một lựa chọn: ghi thay đổi nghiệp vụ và event vào cùng transaction database, rồi publisher xử lý event bất đồng bộ. Nếu audit là nghĩa vụ bắt buộc mà outbox không ghi được, transaction phải rollback; không được commit thay đổi rồi ghi lại sau bằng best effort.

Không đưa token, session cookie, secret hoặc toàn bộ dữ liệu nhạy cảm vào log. Với nhiều tenant, log/audit phải có chính sách đọc và retention phù hợp.

## 13. Công việc nền, queue và phụ thuộc dài hạn

Một request tạo job export có thể được cấp quyền tại thời điểm T1, nhưng worker chỉ chạy tại T2. Khi đó:

- Session/token có thể đã hết hạn hoặc bị thu hồi.
- Role/membership và policy có thể thay đổi.
- Tài liệu có thể đổi owner, tenant, trạng thái hoặc classification.
- Queue hoặc service PDP có thể đang gặp lỗi, dẫn tới retry nhiều lần.
- File đã tạo có thể bị lộ nếu link tải có scope/thời hạn quá rộng.

Thiết kế cần chọn **mô hình ủy quyền theo thời điểm**:

1. **Revalidate at execution:** worker kiểm tra lại subject, action, tập resource và quyền hiện hành trước khi thực thi. Phù hợp nhiều thao tác nhạy cảm, nhưng phải có nguồn context/identity đáng tin cậy.
2. **Delegated capability có giới hạn:** tại T1 tạo bằng chứng ủy quyền cụ thể cho hành động, tài nguyên, tenant, thời hạn và điều kiện. Worker xác minh capability đó cùng các ràng buộc không thể bỏ qua theo chính sách; không tự coi `userId` trong queue là bằng chứng.
3. **Snapshot authorization đã định nghĩa:** nếu nghiệp vụ cho phép quyền ở thời điểm nhận việc tồn tại tới T2, phải ghi chính xác phạm vi, thời hạn, revocation semantics và audit. Không dùng “token còn hạn” làm hợp đồng ngầm.

Queue/worker nên có concurrency riêng, retry budget và idempotency key, tránh một job lỗi gây bão retry hoặc chiếm công suất request tương tác. **Hàng đợi giúp tách thời gian xử lý, nhưng không tự động tạo ranh giới quyền.**

## 14. Kiểm thử lỗi phụ thuộc và bất biến bảo mật

Một bài test khả dụng tốt không chỉ đo response time; nó phải chứng minh **không có request nào được cấp quyền sai khi dependency lỗi**.

| Ca thử | Cách mô phỏng trong môi trường test | Kỳ vọng |
| --- | --- | --- |
| PDP timeout | Delay quá deadline | Không thực thi hành động, lỗi dịch vụ đúng |
| PDP trả `Indeterminate` | Stub evaluator trả trạng thái chưa xác định | Fail closed, không side effect |
| PDP trả Permit sai resource | Response trỏ `doc-2` khi request `doc-1` | Reject response không hợp lệ |
| Membership mất kết nối | Port ném lỗi thay vì `null` | Không giả định role; lỗi dependency |
| Membership xác nhận user không thuộc tenant | Trả `null` hợp lệ | Deny, không lộ resource |
| Resource DB lỗi | Giả lập connection reset | Không dùng resource giả hoặc bypass object check |
| Policy cache hết độ tươi | Cache revision cũ vượt max staleness | Không dùng Permit cũ |
| Session bị thu hồi | Revoke khi access token chưa hết hạn | Chặn trong mục tiêu revocation |
| Circuit breaker PDP mở | Tạo lỗi liên tiếp, sau đó gọi nữa | Fail fast, không bypass |
| Bulkhead PDP đầy | Chạy tải concurrent cao | Reject/queue trong giới hạn, không cạn toàn bộ pool |
| Tenant A noisy neighbor | Tăng tải A, gửi request hợp lệ B | B vẫn được phục vụ theo isolation/SLO dự kiến |
| Audit telemetry mất kết nối | Exporter ném lỗi | Không làm thay đổi quyết định quyền |
| Audit bắt buộc lỗi | Outbox transaction thất bại | Không commit thao tác nhạy cảm |
| Worker retry sau timeout | Replay cùng operation ID | Không ghi trùng, không vượt scope |
| Role đổi giữa check và commit | Chặn test ở ranh giới transaction | Không ghi trái policy nhất quán |
| PDP/policy revision mismatch | Response version sai | Không sử dụng quyết định sai snapshot |

**Phải kiểm tra hậu điều kiện:** HTTP 503 nhưng DB đã đổi quyền, file export đã được tạo hoặc webhook đã phát đi vẫn là lỗi nghiêm trọng. Với test lỗi phụ thuộc, ghi snapshot trước/sau của DB, file/job, audit event và kiểm tra positive control khi hệ thống phục hồi.

### Ví dụ kiểm thử lỗi chính sách bằng Vitest

```ts
import { describe, expect, test } from "vitest";

type Outcome = { updated: boolean; status: number };

declare function createIsolatedTestApp(input: {
  pdpMode: "healthy" | "timeout" | "indeterminate";
}): Promise<{
  updateDocumentAsEditor(): Promise<Outcome>;
  readDocumentVersion(): Promise<number>;
  shutdown(): Promise<void>;
}>;

describe("Authorization dependency isolation", () => {
  test.each(["timeout", "indeterminate"] as const)(
    "không ghi dữ liệu khi PDP %s",
    async pdpMode => {
      const app = await createIsolatedTestApp({ pdpMode });
      try {
        const versionBefore = await app.readDocumentVersion();
        const result = await app.updateDocumentAsEditor();
        const versionAfter = await app.readDocumentVersion();

        expect(result.updated).toBe(false);
        expect(result.status).toBeGreaterThanOrEqual(500);
        expect(versionAfter).toBe(versionBefore);
      } finally {
        await app.shutdown();
      }
    }
  );

  test("positive control sau khi PDP phục hồi", async () => {
    const app = await createIsolatedTestApp({ pdpMode: "healthy" });
    try {
      const result = await app.updateDocumentAsEditor();
      expect(result.updated).toBe(true);
    } finally {
      await app.shutdown();
    }
  });
});
```

Đây là **test harness minh họa**, không phải code có thể chạy độc lập nếu chưa triển khai `createIsolatedTestApp`. Bài test thật nên bao phủ timeout/cancellation thực tế, pool limits, policy revision, membership, tenant và hành vi chịu lỗi của từng transport.

## 15. Giám sát, SLO và cảnh báo

Để biết dependency isolation hoạt động, phải đo cả chất lượng dịch vụ lẫn an toàn quyết định:

| Chỉ số | Giải thích | Giá trị vận hành |
| --- | --- | --- |
| `p50/p95/p99` latency theo dependency | PDP, membership, resource DB và end-to-end | Phát hiện thành phần kéo dài critical path |
| Timeout/connection error rate | Theo service, action, dependency | Xác định đứt kết nối hoặc quá tải |
| Bulkhead saturation/queue depth | Số slot dùng, số request từ chối/đợi | Điều chỉnh giới hạn và admission |
| Circuit breaker state/change | Open/half-open/closed và lần chuyển | Phát hiện cascading failure và phục hồi |
| Rate `Permit/Deny/Indeterminate` | Phân biệt từ chối hợp lệ với lỗi quyền | Không tính business Deny là outage |
| Cache age/refresh failures | Chính sách/quyền có bị stale | Kiểm soát giới hạn revocation |
| Tenant fairness | Độ trễ/503 theo nhóm tenant được bảo vệ | Phát hiện noisy neighbor |
| Audit delivery lag/failure | Độ trễ outbox, số event retry | Giữ bằng chứng quản trị nhạy cảm |
| Time-to-revoke | Từ lúc thu hồi đến lúc quyền bị chặn | Kiểm tra mục tiêu an ninh |
| Authorization bypass incidents | Số lần phát hiện side effect trái quyền | Guardrail quan trọng nhất |

Tránh đưa `userId`, `resourceId`, `requestId` và token vào nhãn metric có cardinality lớn. Với tenant, có thể đo theo nhóm hoặc nhãn đã được quản trị giới hạn cardinality; dữ liệu điều tra chi tiết nằm trong audit/log có phân quyền.

**SLO tính khả dụng không được chỉ đo tỷ lệ HTTP 200.** Một API trả 200 vì đã bỏ qua PDP khi lỗi có thể trông “khả dụng” trong dashboard nhưng không còn an toàn. Cần đo riêng tỷ lệ quyết định được đánh giá hợp lệ, error của dependency và bất biến không có side effect trái phép.

## 16. Runbook sự cố: PDP mất kết nối

Khi hệ thống cảnh báo PDP timeout tăng, một runbook có thể gồm:

1. **Nhận diện vùng ảnh hưởng:** chỉ một tenant, một action, một cụm PDP hay toàn bộ policy infrastructure? Xác định từ metric/tracing.
2. **Xác minh guardrail:** thử request được thiết kế để bị Deny trong môi trường an toàn; đảm bảo không có đường nào tự `Permit` do timeout.
3. **Giới hạn cascade:** giảm concurrency, áp dụng bulkhead/circuit breaker và admission control theo ngân sách đã thiết kế; không để retry storm lan rộng.
4. **Bảo vệ các đường không liên quan:** kiểm tra endpoint public, health check và workload khác có còn công suất không.
5. **Xem freshness/cache policy:** xác định có snapshot được phép dùng khi dependency lỗi hay không; tuyệt đối không tự nới TTL khi không có quyết định an ninh.
6. **Kiểm tra membership/session:** nếu nguồn quyền cũng đang lỗi, không đoán role hoặc active tenant.
7. **Khôi phục có kiểm soát:** half-open canary, giới hạn luồng thử, theo dõi error/latency và điều kiện Permit/Deny.
8. **Đối soát tác động:** kiểm tra DB, outbox, export jobs, audit và các request thời điểm xảy ra lỗi để tìm side effect trái quyền.
9. **Hậu kiểm:** lưu mốc thời gian, nguyên nhân, failure domain, hiệu quả bulkhead, retry amplification và các test cần bổ sung.

Không cần “mở toàn bộ quyền cho admin tạm thời” để xử lý sự cố. Nếu cần thao tác khẩn cấp (*break-glass*), phải có cơ chế được thiết kế riêng, xác thực mạnh, scope/TTL tối thiểu, phê duyệt/audit và quy trình thu hồi.

## 17. Các sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `catch (error) { return Permit }` | Policy outage biến thành cấp quyền rộng | Chỉ Permit khi có quyết định hợp lệ |
| Dùng một pool chung cho mọi dependency | PDP chậm làm kẹt API không liên quan | Bulkhead, pool riêng và admission |
| Timeout ở mỗi hop không có deadline tổng | Request tích lũy nhiều timeout | Truyền deadline end-to-end |
| Chỉ dùng `Promise.race` để hủy | Underlying I/O tiếp tục chiếm kết nối | Truyền cancellation signal tới client |
| Retry ở mọi lớp | Khuếch đại tải khi dependency lỗi | Retry budget, backoff/jitter, circuit breaker |
| Trộn tenant trong cache/quota | Lộ dữ liệu hoặc tenant khác chịu ảnh hưởng | Tenant đã xác minh và scope đúng |
| Dùng policy cache quá cũ | Role hoặc policy đã bị thu hồi vẫn cho phép | Revision, invalidation, max staleness |
| Xem mọi lỗi membership là không có quyền | Khó chẩn đoán, metric Deny sai | Phân biệt `null` nghiệp vụ với lỗi hạ tầng |
| Cho worker dùng role/token cũ không rõ semantics | Job vượt quyền sau thu hồi | Delegation contract và revalidation |
| Audit bắt buộc bị tách best-effort | Thao tác nhạy cảm thiếu dấu vết | Transactional outbox hoặc bảo đảm tương đương |
| Chỉ đo HTTP 200 | Outage bị che bằng fail-open | Đo security correctness cùng availability |
| Quên kiểm TOCTOU ở commit | Permit cũ thành thay đổi trái quyền | Version/transaction/conditional update |

## 18. Bài tập thực hành

Một nền tảng quản lý hồ sơ có hai tenant A và B. `u1` có role `editor` tại A, `viewer` tại B. API `PATCH /records/:id` gọi membership service, lấy record, gọi PDP rồi cập nhật database. Tại giờ cao điểm, tenant A gửi nhiều yêu cầu export khiến PDP và membership chung chậm. Quản trị viên vừa thu hồi role `editor` của u1 ở A, nhưng access token cũ của u1 còn hạn.

Hãy thiết kế:

1. Một sơ đồ phụ thuộc gồm session/token, membership, resource DB, PDP/PIP, policy snapshot, audit và worker export; đánh dấu ranh giới tin cậy.
2. Kế hoạch isolation theo workload và tenant: pool riêng, batch size/concurrency, queue bound, admission control, timeout và circuit breaker.
3. Quy tắc xử lý khi PDP timeout, membership timeout, cache quyền còn cũ, audit telemetry lỗi và audit bắt buộc lỗi. Phân biệt lỗi nghiệp vụ Deny với lỗi không thể đánh giá quyền.
4. Một cơ chế quản lý policy/grant revision và mục tiêu time-to-revoke, giải thích việc được/không được phép dùng cached snapshot.
5. Bốn negative test: editor A cố sửa record B, role bị thu hồi với token cũ, PDP timeout, owner/lock đổi trước commit. Xác nhận DB không đổi trong tất cả trường hợp trái quyền.
6. Một load test cho tenant A ở mức cao, đồng thời đo p95/p99, saturation và lỗi của tenant B để chứng minh giới hạn vùng ảnh hưởng.
7. Runbook 8–10 bước phục hồi khi breaker PDP mở; nêu điều tuyệt đối không được làm trong trạng thái suy giảm.

**Gợi ý:** Sự cô lập chỉ thành công khi request trái quyền vẫn bị chặn **và** lỗi tại một tenant/dependency không tiêu thụ toàn bộ tài nguyên dùng chung. Đừng chọn `allow on error` hoặc kéo dài TTL cache không giới hạn để đạt một tỷ lệ 200 đẹp hơn.

## 19. Checklist triển khai dependency isolation

Trước khi đưa authorization dependency isolation vào production, xác nhận:

- Có bản đồ dependency và phân loại rõ **bắt buộc cho quyết định quyền** hay chỉ bổ trợ quan sát.
- Có timeout/cancellation và **deadline chung** xuyên các dependency, không để lệnh chờ vô hạn.
- Có bulkhead, pool/concurrency limit, queue bound và admission control theo workload/tenant phù hợp.
- Circuit breaker mở/half-open **không** làm PEP tự cấp Permit.
- Có retry budget, backoff/jitter, idempotency và bảo vệ chống retry storm.
- Cache policy/grants/decisions có scope, revision, max staleness và xử lý revocation rõ ràng.
- Mỗi request vẫn đánh giá **subject – action – resource – context** đáng tin cậy, RBAC/ABAC, object/tenant đúng phạm vi.
- PEP chỉ thực thi với `Permit` hợp lệ; `Deny/NotApplicable/Indeterminate` hoặc dependency error không tạo side effect trái phép.
- Có transaction/conditional update bảo vệ khi quyền/tài nguyên đổi giữa lúc check và commit.
- Audit bắt buộc được bảo đảm bền vững; metrics/tracing bổ trợ không thành nguyên nhân gây sập hệ thống.
- Có fault injection, load test tenant fairness, kiểm thử timeout và kiểm tra DB/file/job/audit trước-sau.
- Dashboard và runbook đo cả **khả dụng lẫn tính đúng đắn của phân quyền**, không chỉ tổng số HTTP 200.

**Điểm cốt lõi:** Dependency isolation giúp hệ thống phân quyền chống hiệu ứng domino khi một dịch vụ chậm, bị quá tải hoặc mất kết nối. Nhưng chỉ có ý nghĩa khi mọi đường còn hoạt động vẫn tuân thủ nguyên tắc **chỉ cho phép khi có bằng chứng quyền hợp lệ**, quyền theo tenant/đối tượng được xác minh và các thao tác trái quyền không phát sinh tác dụng phụ.
