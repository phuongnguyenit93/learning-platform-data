# Ghi lại assumption và trade-off

## 1. Vì sao phải ghi giả định và đánh đổi trong design review?

Một bản thiết kế có thể đúng trong ngày được phê duyệt nhưng trở nên không an toàn sau vài tháng dù không ai cố ý sửa một quy tắc bảo mật. Nguyên nhân thường là **assumption** (giả định làm cơ sở cho quyết định) đã thay đổi: dịch vụ không còn chỉ chạy trong mạng nội bộ, cache quyền sống lâu hơn dự kiến, một đối tác mới được cấp quyền đọc dữ liệu hoặc số tenant tăng đến mức phải tách database.

Ví dụ một nhóm quyết định xác thực ở API Gateway rồi để các dịch vụ nội bộ tin header `X-User-Id`. Quyết định này âm thầm dựa trên giả định rằng **không có đường nào từ nguồn không tin cậy đi trực tiếp tới service**, và gateway luôn xóa header do client gửi trước khi gắn danh tính đã xác thực. Nếu sau này một service được công khai để tích hợp với đối tác, hoặc cấu hình proxy thay đổi, giả định ấy có thể không còn đúng; một đường giả mạo danh tính xuất hiện dù đoạn code kiểm tra token ở gateway vẫn hoạt động.

**Ghi lại assumption và trade-off** là một phần của design review giúp biến lập luận kiến trúc thành bằng chứng có thể kiểm tra, vận hành và xem xét lại. Mỗi quyết định cần giải thích:

1. Hệ thống đang cố đạt mục tiêu nào và phải giữ những **bất biến bảo mật** nào?
2. Nhóm biết điều gì là **sự thật đã kiểm chứng**, điều gì chỉ là giả định?
3. Những lựa chọn khả thi là gì, mỗi lựa chọn được/mất gì?
4. Vì sao phương án được chọn phù hợp với mô hình đe dọa hiện tại?
5. Rủi ro còn lại được giảm thiểu, chấp thuận và theo dõi thế nào?
6. Tín hiệu nào sẽ khiến quyết định **phải được review lại**?

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, nội dung này kết nối trực tiếp với **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai**. Một quyết định có thể được chấp thuận vì cân bằng hiệu năng, độ phức tạp và khả dụng, nhưng không được đánh đổi một bất biến bắt buộc chỉ bằng câu “chấp nhận rủi ro”.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt fact, assumption, constraint, unknown, decision, trade-off và residual risk.
- Viết một giả định **cụ thể, có thể bác bỏ**, có owner, bằng chứng và điều kiện hết hiệu lực.
- Lập bảng so sánh phương án dựa trên bất biến bảo mật và điều kiện vận hành, không chỉ sở thích công nghệ.
- Ghi quyết định bằng ADR (Architecture Decision Record) và liên kết với assumption ledger, threat model, test và release.
- Phân biệt giảm thiểu rủi ro, chấp nhận rủi ro và trường hợp bắt buộc chặn phát hành.
- Thiết kế trigger và telemetry để kiểm tra lại assumption khi hệ thống thay đổi.
- Dẫn dắt buổi review có câu hỏi sắc nét, kết luận, trách nhiệm và thời hạn hành động rõ ràng.

## 2. Từ vựng cần thống nhất trước khi review

| Khái niệm | Định nghĩa thực dụng | Ví dụ trong kiến trúc |
| --- | --- | --- |
| **Fact / Evidence** | Điều đã được quan sát, thử nghiệm hoặc chứng minh trong phạm vi và thời điểm rõ ràng | Test xác nhận gateway xóa `X-User-Id` từ request bên ngoài trên bản release hiện tại |
| **Assumption** | Mệnh đề tạm dùng làm cơ sở ra quyết định nhưng chưa hoặc không thể bảo đảm tuyệt đối | Mọi ingress công khai đều đi qua gateway quản lý |
| **Constraint** | Giới hạn phải tuân thủ khi thiết kế | Dữ liệu của tenant phải tách phạm vi truy cập; khóa bảo mật không xuất ra log |
| **Unknown** | Điều chưa biết và chưa có đủ dữ liệu để kết luận | Người cung cấp token có bảo đảm revocation trên mọi vùng không? |
| **Decision** | Phương án được chọn cùng phạm vi và điều kiện áp dụng | Mỗi service thực hiện object-level authorization tại điểm truy cập dữ liệu |
| **Trade-off** | Lợi ích và chi phí của các phương án khi mục tiêu cạnh tranh | Kiểm tra quyền trực tuyến tăng latency nhưng giảm cửa sổ dùng quyền cũ |
| **Risk** | Khả năng xảy ra sự kiện không mong muốn và hậu quả của nó trong bối cảnh nhất định | Worker dùng entitlement stale để xuất dữ liệu đã bị thu hồi quyền |
| **Mitigation / Control** | Biện pháp giảm xác suất, mức tác động hoặc khả năng lan truyền | Quyền ngắn hạn, PEP ở worker, epoch revocation, giới hạn egress |
| **Residual risk** | Rủi ro còn lại sau các kiểm soát đã áp dụng | Vẫn có thể trì hoãn xử lý job khi PDP không sẵn sàng |
| **Acceptance** | Quyết định quản trị chịu trách nhiệm đối với rủi ro còn lại trong phạm vi cụ thể | Risk owner chấp thuận chế độ đọc công khai bị trễ tối đa theo điều kiện đã duyệt |

**Không đồng nhất assumption với fact.** Một tài liệu ghi “mọi traffic đi qua gateway” có thể là giả định, ngay cả khi điều đó đúng trong staging. Nếu chưa kiểm tra production, quản trị ingress, private link, job hoặc đường admin, chưa có bằng chứng đủ để coi đây là một tính chất được bảo đảm.

**Không đồng nhất constraint với trade-off.** Nếu tổ chức yêu cầu không có truy cập xuyên tenant trái phép, việc bỏ kiểm tra tenant để đạt latency thấp không phải một đánh đổi tự do; đó là một phương án vi phạm điều kiện bắt buộc. Giải pháp phải thỏa điều kiện, hoặc escalated exception qua đúng thẩm quyền nếu có khả năng hợp lệ, chứ không tự coi điểm hiệu năng cao là bù đắp cho lỗ hổng.

### 2.1. Assumption không phải cam kết của nhà cung cấp

Một dịch vụ bên ngoài có thể mô tả tính năng “high availability”, “encryption enabled” hoặc “token revocation supported”. Cần hỏi rõ **phạm vi**:

- Encryption áp dụng ở tầng nào, ai quản lý khóa, metadata và bản sao nào nằm ngoài phạm vi?
- “High availability” được đo ở API hay gồm nguồn kiểm tra quyền?
- Revocation xảy ra khi thu hồi phiên, khi token hết hạn hay khi mỗi request được introspect?
- SLA là cam kết hợp đồng hay chỉ là số đo lịch sử, và hành vi ra sao khi phân vùng mạng?

Nếu chưa xác minh điều kiện áp dụng, những lời mô tả ấy phải được xem là **đầu vào cần đánh giá**, không phải chứng cứ toàn hệ thống đã an toàn.

## 3. Đặc tả assumption để có thể kiểm chứng

Một assumption hữu ích là mệnh đề đủ hẹp để có thể kết luận **đúng, sai hoặc chưa có bằng chứng**, đồng thời có người chịu trách nhiệm và cách theo dõi hiệu lực. Nó cần trả lời “**đúng ở đâu, với điều kiện nào, tới khi nào, và nếu sai sẽ ảnh hưởng gì?**”.

### 3.1. Cấu trúc một bản ghi giả định

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `assumption_id` | ID ổn định để liên kết với ADR/test/incident | ASM-014 |
| `statement` | Mệnh đề cụ thể, có thể kiểm tra | Không có ingress internet trực tiếp tới invoice-worker |
| `scope` | Service, environment, tenant, action, thời điểm | Production, invoice-worker, các vùng đang hoạt động |
| `reason` | Vì sao giả định cần cho quyết định | Thiết kế xem worker là thành phần chỉ nhận message tin cậy |
| `evidence` | Kết quả test, sơ đồ, policy, observation có nguồn và thời điểm | Kiểm tra cấu hình network + test kết nối không thành công ở release R12 |
| `confidence` | Mức tin cậy có giải thích, không phải xác suất bịa ra | Trung bình: chưa thử tuyến private link mới |
| `impact_if_false` | Rủi ro nếu giả định mất hiệu lực | Có thể bypass API-level authentication |
| `owner` | Nhóm/người chịu trách nhiệm kiểm tra | Platform Security |
| `valid_until/review_on` | Thời điểm hoặc sự kiện cần kiểm tra lại | Khi mở ingress, thay route, thêm vùng |
| `validation` | Cách chứng minh lại | Tự động liệt kê ingress + thử đường truy cập trái phép |
| `response_if_false` | Hành động giảm thiểu an toàn | Chặn ingress, bắt buộc authn/authz tại worker, mở incident |

**Confidence** nên có nghĩa rõ: có thể dùng `high/medium/low` kèm tiêu chí; không ghi “95% an toàn” nếu không có phương pháp định lượng đủ cơ sở. Bằng chứng tốt cũng có **giới hạn áp dụng**. Một integration test hôm qua không chứng minh một private endpoint vừa mở hôm nay vẫn bị chặn.

### 3.2. Viết giả định kiểm chứng được thay vì khẩu hiệu

| Giả định mơ hồ | Giả định có thể kiểm chứng |
| --- | --- |
| “Internal network an toàn” | “Trong production, không có route từ internet hoặc partner network đến port của worker; egress/ingress được kiểm tra sau mọi thay đổi topology” |
| “Token luôn mới” | “Các thao tác `invoice.export` kiểm tra trạng thái quyền hiện hành tại thời điểm thực thi; token JWT tự chứa không được dùng làm bằng chứng revocation” |
| “Không ai dùng API cũ” | “Không có traffic hợp lệ vào endpoint v1 trong hai chu kỳ release, xác nhận bằng log và owner consumer” |
| “Dữ liệu được xóa sớm” | “Bản sao được định danh trong inventory; tiến trình xóa kiểm tra kết quả và bảo đảm restore không đưa dữ liệu đã xóa trở lại theo chính sách” |
| “Dependency đáng tin” | “Build pin digest và nguồn package; artifact cần thiết có owner, provenance và review thay đổi” |
| “Monitoring sẽ phát hiện sự cố” | “Alert khi policy digest ở PEP lệch bản được phép quá ngưỡng đã duyệt; runbook được thử qua fault injection” |

### 3.3. Chuyển assumption thành yêu cầu hành động

Chỉ ghi giả định mà không có test/monitor/trigger sẽ tạo **kho tài liệu nhanh lỗi thời**. Một luồng kiểm soát tốt:

~~~text
Assumption
   |
   +--> Ranh giới / asset bị ảnh hưởng
   |
   +--> Evidence hiện có và khoảng trống
   |
   +--> Test hoặc kiểm tra định kỳ
   |
   +--> Owner và trigger xem xét lại
   |
   +--> Plan nếu sai (chặn, sửa, rollback, đánh giá rủi ro)
~~~

Nếu một assumption quan trọng chưa có bằng chứng, đừng điền ô `evidence` bằng “đội vận hành tin rằng đúng”. Hãy ghi **chưa xác minh**, đưa thành action item và giới hạn hoặc chặn triển khai theo mức tác động.

## 4. Thu thập giả định từ ranh giới tin cậy và luồng dữ liệu

Trong security design review, cần xem **trust boundary** như nguồn phát sinh assumption. Mỗi khi một component tin vào dữ liệu, danh tính, chính sách hoặc trạng thái do component khác cung cấp, nhóm thiết kế đang chấp nhận một giả định về ranh giới.

### 4.1. Ví dụ luồng đa dịch vụ

~~~text
[Browser/User]
    |
    | Token, request body, query parameters  [Untrusted]
    v
[API Gateway]
    |
    | Trusted identity context?             [Boundary B1]
    v
[Order Service] ----> [Entitlement Store]  [Boundary B2]
    |
    | Order reference + business event      [Boundary B3]
    v
[Queue] ---> [Export Worker] ---> [Object Store]  [Boundary B4]
                  |
                  +---> [Audit/Telemetry] [Boundary B5]
~~~

Với mỗi ranh giới, hỏi: ai là nguồn sự thật, có thể bị giả mạo hay không, kiểm tra tại đâu, quyền được truyền có phù hợp không, bản sao tồn tại bao lâu và hành vi khi thành phần phụ không sẵn sàng.

| Ranh giới | Assumption cần ghi | Kiểm soát / bằng chứng |
| --- | --- | --- |
| B1 Client → Gateway → Service | Gateway xác thực danh tính và xóa header do client tự khai; service không có ingress bypass | Test header injection, inventory ingress, xác thực workload |
| B2 Service → Entitlement Store | Quyền đọc được cập nhật đủ nhanh cho hành động nhạy cảm | Contract revocation, kiểm tra epoch/online, fault injection |
| B3 Service → Queue | Message không tự mang quyền vĩnh viễn hoặc thông tin giả mạo | Xác thực producer, schema, kiểm tra quyền lại ở consumer |
| B4 Worker → Storage | Worker chỉ ghi/đọc tài nguyên trong phạm vi đã duyệt | IAM scope, object-level authorization, test cross-tenant |
| B5 Service → Telemetry | Logs không chứa secrets/PII ngoài mục đích điều tra | Schema allowlist, kiểm thử redaction và retention |

### 4.2. Nhóm assumption thường phải tìm

1. **Danh tính:** token issuer, audience, signature, clock skew, session và thu hồi quyền.
2. **Phân quyền:** tenant isolation, object ownership, trạng thái resource, quyền của service account.
3. **Mạng:** ingress/egress, network policy, private endpoint, mTLS, phân vùng.
4. **Dữ liệu:** loại dữ liệu nhạy cảm, đường nhân bản, backup, retention và quyền xóa.
5. **Dependency:** registry, code bên thứ ba, install hook, khóa và nguồn artifact.
6. **Khả dụng:** timeout, retry, queue, cache, degraded mode và thứ tự khôi phục.
7. **Con người:** ai được đổi policy, ai có quyền break-glass, ai chịu trách nhiệm audit.
8. **Vòng đời:** nâng cấp schema, phiên bản policy, rollover khóa, thay tenant và đổi provider.

Không nên dùng checklist này thay việc vẽ luồng thực. Assumption mang rủi ro cao thường nằm ở **chỗ giao giữa hai nhóm**: security nghĩ platform bảo vệ ingress, platform nghĩ service sẽ tự xác minh, còn developer tin gateway đã làm đủ.

## 5. Trọng tâm của design review: bất biến trước, phương án sau

Một buổi review dễ thất bại khi bắt đầu bằng câu “dùng gateway nào, thư viện nào?” trước khi đồng thuận **điều gì không được xảy ra**. Trước khi cân nhắc trade-off, phải định nghĩa các bất biến có thể kiểm thử.

### 5.1. Bất biến về confidentiality, integrity và availability

| Tài sản | Bất biến | Ví dụ test |
| --- | --- | --- |
| Dữ liệu khách hàng đa tenant | Không đọc bản ghi tenant khác nếu thiếu quyền xuyên tenant có kiểm soát | Gửi ID tài nguyên tenant B từ user tenant A |
| Chính sách phân quyền | Không nhận `allow` từ policy không hợp lệ/đã thu hồi | Giả lập artifact sai chữ ký hoặc policy cũ |
| Giao dịch tiền | Không phê duyệt khi thiếu điều kiện xác thực/assurance | Timeout evaluator và test giao dịch không được commit |
| Audit nhạy cảm | Không được mất hoặc sửa chứng cứ mà không có phát hiện trong phạm vi yêu cầu | Test quyền xóa audit, mất collector và alert |
| Phiên người dùng | Quyền bị thu hồi không được chấp nhận sau mốc hiệu lực đã cam kết | Thử token còn hạn ở nhiều node sau revoke |
| Hệ thống công khai | Đường đọc public theo policy rõ ràng vẫn có thể hoạt động khi dịch vụ phân quyền nhạy cảm lỗi | Test chế độ degraded chỉ cho public |

**Availability cũng là mục tiêu bảo mật** khi mất dịch vụ có hậu quả nghiêm trọng, nhưng phải phân biệt giữa giảm khả dụng có kiểm soát và quyết định mở quyền trái phép. Chọn `fail open` để đáp ứng SLA mà không định nghĩa phạm vi an toàn có thể phá bất biến về bí mật và toàn vẹn.

### 5.2. Phân loại yêu cầu

Để tránh “đánh đổi mọi thứ”, hãy phân tầng:

- **Bắt buộc:** ranh giới tenant, kiểm tra quyền trên hành động nhạy cảm, bảo vệ secrets, kiểm tra nguồn policy.
- **Mục tiêu có ngưỡng:** P95 latency, độ trễ đồng bộ quyền được chấp nhận, thời gian khôi phục, chi phí mỗi giao dịch.
- **Ưu tiên mềm:** thuận tiện phát triển, số lượng component, công nghệ đã quen, độ dễ vận hành.
- **Chưa rõ:** lưu lượng tăng trưởng, hành vi nhà cung cấp khi partition, số consumer API cũ.

Một phương án không đạt yêu cầu bắt buộc phải được loại **trước** khi xếp hạng theo ưu tiên mềm. Một ngưỡng có thể thay đổi cần được sở hữu và phê duyệt, không tự hạ ngưỡng chỉ để hợp thức hóa quyết định đã chọn.

### 5.3. Assumption nằm ngay trong bất biến

Ví dụ bất biến “không cho phép xuất dữ liệu sau khi thu hồi quyền” phụ thuộc vào định nghĩa:

- Mốc `revocation_effective` là khi admin nhấn nút, khi database commit hay sau acknowledgment?
- Request đang chạy được xử lý ra sao?
- JWT, queue và background worker có phải kiểm tra lại quyền không?
- Vùng mất kết nối được phép làm gì?

Nếu không ghi những assumption này, hai nhóm có thể cùng tuyên bố “đã hỗ trợ revocation” nhưng một nhóm nghĩa là “hết hạn token sau 30 phút”, nhóm kia nghĩa là “mọi quyết định mới đều deny sau commit”.

## 6. Phân tích trade-off mà không làm mờ rủi ro bảo mật

Trade-off là **mất một lợi ích để đạt lợi ích khác**, không phải “mọi thứ đều chấp nhận được nếu triển khai nhanh”. Một phân tích hữu ích phải so sánh **cùng phạm vi yêu cầu**, chỉ ra những bất biến luôn được giữ và mô tả hậu quả/rủi ro của từng lựa chọn.

### 6.1. Ma trận đánh giá có căn cứ

Giả sử ứng dụng cần kiểm tra quyền `invoice.export` với cơ chế thu hồi nhạy cảm:

| Tiêu chí | A. JWT tự chứa + TTL dài | B. PDP trực tuyến | C. Local policy + freshness proof |
| --- | --- | --- | --- |
| Kiểm tra quyền sau revoke | Có thể tiếp tục allow trong cửa sổ TTL nếu không có cơ chế khác | Có thể đáp ứng nếu PDP và nguồn quyền có consistency phù hợp | Phụ thuộc freshness proof và contract |
| Độ trễ trên đường request | Thường thấp hơn, không cần gọi ngoài | Thêm network round trip và phụ thuộc PDP | Có thể thấp ở steady state, thêm chi phí refresh |
| Hành vi khi mất mạng | Có thể tiếp tục với quyền cũ, rủi ro ở hành động nhạy cảm | Phải deny/tạm hoãn thao tác không xác minh được | Chỉ cho phép trong phạm vi stale được phê duyệt |
| Tính phức tạp vận hành | Ít thành phần trực tuyến nhưng khó revoke ngay | Cần HA, capacity, timeouts và observability | Cần quản trị epoch, lease, phân phối và revocation |
| Khả năng kiểm toán | Cần ghi issuer, token claims, policy và trạng thái quyền | Có thể log decision ID từ PDP | Cần audit digest, epoch, proof và nguồn thuộc tính |
| Điều kiện để hợp lệ | Chỉ phù hợp nếu chấp nhận cửa sổ stale hoặc có guardrail khác | Chứng minh consistency/availability theo hành động | Chứng minh bound, anti-rollback và thời điểm chặn |

Đây là **so sánh định tính theo giả định**, không phải benchmark hiệu năng. Muốn ghi “P95 nhanh hơn 20 ms” phải có đo trên workload liên quan và mô tả môi trường, thời điểm, phân bố và độ tin cậy của kết quả.

### 6.2. Không đánh tráo “độ trễ trung bình” với bảo đảm bảo mật

Một hệ thống có P99 propagation 3 giây vẫn có thể có một node offline nhiều phút. Nếu bất biến yêu cầu **mọi node** từ chối sau revoke, percentile không chứng minh giới hạn tối đa. Nhóm phải phân biệt:

- **Observed performance:** số đo từ tải thử nghiệm hoặc production.
- **SLO/target:** mục tiêu vận hành, không tự là guarantee.
- **Security guarantee:** điều kiện đúng/sai tại mọi đường thực thi được xác định.
- **Residual risk:** khoảng chưa kiểm soát hoặc điều kiện ngoại lệ được chấp thuận.

Không đưa một con số hiệu năng đẹp để thay cho chứng cứ rằng đường đi vòng đã được đóng.

### 6.3. Các trade-off phổ biến

| Cặp mục tiêu | Lựa chọn cân bằng | Bất biến không được bỏ |
| --- | --- | --- |
| Latency ↔ trạng thái quyền hiện hành | Cache có TTL và kiểm tra trực tuyến cho action nhạy cảm | Không `allow` theo quyền đã thu hồi ngoài contract |
| Availability ↔ fail closed | Tách endpoint public/degraded khỏi giao dịch cần authz | Không tự chuyển lỗi evaluator thành cấp quyền |
| Observability ↔ privacy | Structured logs, correlation ID, điều tra đặc biệt có thời hạn | Không log raw secret/PII không cần |
| Chi phí ↔ phòng vệ chiều sâu | Ưu tiên bảo vệ các trust boundary có rủi ro cao và kiểm soát bù trừ | Không để đường đọc dữ liệu nhạy cảm không được bảo vệ |
| Tốc độ phát triển ↔ độ phức tạp dependency | Adapter hẹp, dependency được đánh giá và lockfile | Không chạy gói không tin cậy với quyền bí mật tùy ý |
| Linh hoạt policy ↔ nhất quán phân tán | Bundle bất biến, rollout theo scope, guardrail bắt buộc | Không cho node cũ tiếp tục lỗ hổng đã được thu hồi |
| Tiện lợi người dùng ↔ thu thập tối thiểu | Progressive collection và kết quả xác minh hẹp | Không thu thập dữ liệu nhạy cảm không có mục đích cụ thể |

Một quyết định tốt thường là **thiết kế lại để giảm xung đột**: ví dụ tách public endpoint khỏi các thao tác cần kiểm tra quyền hiện hành, thay vì chọn giữa “toàn hệ thống chậm” và “mở quyền khi PDP lỗi”.

## 7. Ghi quyết định bằng Architecture Decision Record (ADR)

**Architecture Decision Record** là một bản ghi ngắn, có phiên bản và liên kết rõ ràng để giải thích một quyết định kiến trúc. Nó không nhằm thay thế code, kiểm thử hoặc threat model; giá trị chính là lưu **bối cảnh và lập luận** vốn dễ biến mất sau khi nhóm triển khai.

Một ADR nên ghi **điều gì đã được chọn**, nhưng quan trọng hơn là **vì sao** và **khi nào không còn phù hợp**. Đặc biệt với hệ thống bảo mật, chỉ viết “chọn giải pháp B vì dễ triển khai” sẽ không đủ để điều tra khi một ranh giới tin cậy thay đổi.

### 7.1. Thành phần tối thiểu của ADR bảo mật

| Trường | Câu hỏi phải trả lời |
| --- | --- |
| ID/title/status | Đây là quyết định gì, đang đề xuất/được chấp thuận/bị thay thế? |
| Context / scope | Hệ thống, môi trường, tenant, data class và hành động nào chịu tác động? |
| Problem / drivers | Vấn đề gì buộc phải ra quyết định? Chất lượng nào cần đạt? |
| Security invariants | Điều gì không được vi phạm, kể cả khi xử lý lỗi? |
| Assumptions & evidence | Giả định nào được dùng, mức tin cậy và căn cứ kiểm chứng? |
| Constraints / dependencies | Quy định và hệ thống nào bắt buộc phải tương thích? |
| Alternatives | Những phương án khả thi đã thực sự được xem xét? |
| Decision & rationale | Vì sao chọn phương án này so với các phương án còn lại? |
| Trade-offs | Tăng/giảm latency, complexity, privacy, blast radius, khả dụng ra sao? |
| Threats & mitigations | Đường tấn công và kiểm soát còn thiếu/thêm gì? |
| Residual risk & owner | Rủi ro còn lại là gì, ai có thẩm quyền chấp thuận, trong bao lâu? |
| Verification | Test, fault injection, telemetry, release gates và tiêu chí đạt? |
| Revisit triggers | Thay đổi nào sẽ vô hiệu giả định hoặc đòi review lại? |
| Rollback/containment | Nếu quyết định sai thì chặn tác động và khôi phục thế nào? |

### 7.2. Mẫu ADR ngắn có thể sao chép

~~~markdown
# ADR-024: Kiểm tra quyền tại thời điểm xuất dữ liệu

Status: PROPOSED
Owner: Invoice Platform
Security reviewer: AppSec
Review date: 2026-12-03
Scope: production / invoice-export

## Context
Worker xử lý job sau khi được enqueue; user có thể bị thu hồi quyền.

## Security invariants
- Không xuất dữ liệu tenant khác.
- Không tiếp tục export theo quyền đã bị thu hồi sau mốc hiệu lực.
- Lỗi nguồn quyền không tự chuyển thành allow.

## Assumptions and evidence
- ASM-014: Worker không có ingress public.
  Evidence: network policy test, cần xác minh sau topology change.
- ASM-015: Nguồn kiểm tra quyền đáp ứng contract revocation.
  Evidence: pending consistency/fault-injection test.

## Alternatives
A. Tin quyền trong JWT ở lúc enqueue.
B. Kiểm tra quyền trực tuyến ở lúc worker thực thi.
C. Cấp capability theo job với TTL và revocation có kiểm soát.

## Decision
Chọn B cho export nhạy cảm; worker chỉ xử lý khi nguồn quyền
có thể xác minh trạng thái hiện hành.

## Trade-offs
- Thêm độ trễ và phụ thuộc vào availability của nguồn quyền.
- Không cần mở rộng thời hạn JWT hoặc cho phép cache quyền cũ.
- Khi timeout, job tạm hoãn thay vì xuất dữ liệu.

## Verification
- Cross-tenant negative tests.
- Revoke sau enqueue, trước khi worker chạy.
- Network partition và PDP timeout; không có file được tạo.
- Audit có decision ID, policy digest và entitlement revision.

## Residual risk / owner
- Tăng thời gian chờ job khi nguồn quyền không sẵn sàng.
- Owner: Invoice Platform; xem xét sau load test và chaos test.

## Revisit triggers
- Export được xử lý offline.
- Đổi mô hình entitlement hoặc thêm vùng mới.
- Thay SLA/contract revocation.

## Rollback / containment
- Tạm dừng export nhạy cảm nếu nguồn quyền không kiểm chứng được.
- Không quay về phương án A nếu mở lại quyền đã bị thu hồi.
~~~

Đây là **mẫu minh họa**, với ID, ngày và trạng thái giả định. Trong hệ thống thật, chỉ chuyển ADR sang **ACCEPTED** khi bằng chứng và các điều kiện chặn đã được xử lý đúng thẩm quyền. Đặc biệt, không ghi “approved” rồi bỏ qua dòng `Evidence: pending` ở một bất biến bắt buộc.

### 7.3. ADR là lịch sử bất biến, không phải tài liệu viết lại quá khứ

Khi môi trường đổi và quyết định cũ không còn phù hợp, nên:

1. Giữ lại ADR cũ để biết lý do trước đây.
2. Tạo ADR hoặc revision mới với **supersedes/superseded-by** rõ ràng.
3. Ghi assumption nào đã sai hoặc hết hiệu lực và bằng chứng mới.
4. Liên kết migration, test, release và thời gian chuyển đổi.
5. Thông báo owner các thành phần phụ thuộc.

Nếu sửa nội dung cũ mà không lưu lịch sử, incident reviewer khó xác định tại thời điểm phát hành nhóm đã biết điều gì và chấp thuận rủi ro trên cơ sở nào.

## 8. Assumption ledger: sổ theo dõi các giả định đang sống

ADR lưu lý do của từng quyết định; **assumption ledger** giúp theo dõi giả định dùng chung giữa nhiều ADR, owner và thời điểm cần xác minh lại. Một giả định về network topology có thể ảnh hưởng đồng thời đến gateway, worker, vault và cơ chế audit.

### 8.1. Ví dụ định dạng có thể quản lý bằng code

~~~yaml
id: ASM-021
statement: >-
  Trong môi trường production, invoice-export-worker chỉ nhận job
  từ queue đã xác thực và không có ingress công khai.
scope:
  environment: production
  components:
    - invoice-export-worker
    - export-queue
status: VERIFY_REQUIRED
owner: platform-security
related_decisions:
  - ADR-024
evidence:
  - type: integration-test
    reference: "TEST-INGRESS-021"
    observed_at: "2026-11-29"
confidence: medium
impact_if_false: >-
  Kẻ tấn công có thể gọi worker hoặc truyền message ngoài luồng
  được xác minh, dẫn đến bypass kiểm tra tại gateway.
validate_by: >-
  Kiểm tra ingress, broker ACL, identity workload và test không
  thể gửi message từ principal trái phép.
review_on:
  - "network-topology-change"
  - "queue-acl-change"
  - "new-region-onboarding"
response_if_false: >-
  Chặn đường ingress/message trái phép, điều tra đường thực thi,
  yêu cầu worker kiểm chứng danh tính và quyền trước khi xử lý.
~~~

Trường `status` ở đây chỉ là **trạng thái của một assumption trong ví dụ**, không liên quan đến YAML trạng thái bài học. Tên trường, enum và hệ thống quản trị giả định có thể được tổ chức tự quy ước. Không nên coi chuỗi `confidence: medium` là bằng chứng; phải xem giới hạn test và phiên bản cấu hình được kiểm tra.

### 8.2. Vòng đời của một giả định

~~~text
Proposed -> Under validation -> Supported -> Monitored
                   |              |          |
                   v              v          v
                Rejected        Changed    Expired
                   |              |          |
                   +--------------+----------+
                                  |
                   Review ADR / block rollout /
                   add control / accept bounded risk
~~~

Một assumption có thể được **supported** trong một phạm vi và vẫn cần **monitored** vì môi trường thay đổi liên tục. Không có trạng thái “đã chứng minh mãi mãi” cho một điều kiện phụ thuộc vào topology, người quản trị, nhà cung cấp, quy mô hoặc cấu hình deploy.

### 8.3. Đặt trigger là sự kiện kỹ thuật, không chỉ lịch hẹn

Ví dụ các trigger:

- Mở public ingress, private endpoint, route mới hoặc thay network ACL.
- Thêm nhà cung cấp, dependency, SDK hoặc external identity provider.
- Thay đổi policy cache TTL, lifetime token, cách revoke hoặc session.
- Chuyển workload sang vùng địa lý mới.
- Thêm tenant tier có mô hình chia sẻ tài nguyên khác.
- Bắt đầu xử lý dữ liệu nhạy cảm hơn hoặc mở rộng mục đích sử dụng.
- Có incident, near miss, CVE liên quan hoặc audit finding.
- Thay đổi khả năng backup/restore, quy trình xóa hoặc cách logging.
- Kết quả test mới bác bỏ giả định đã được ghi.

Mốc lịch định kỳ vẫn hữu ích; nhưng **review-on-change** đặc biệt quan trọng cho thiết kế liên tục được cập nhật. Một assumption về không có ingress public cần được kiểm tra khi ingress thay đổi, chứ không nên chờ cuộc họp định kỳ quý sau.

## 9. Đánh giá rủi ro và bất định một cách có trách nhiệm

Trong design review, nhiều cuộc tranh luận xảy ra vì một bên nói “rủi ro thấp”, bên kia nói “rủi ro cao” nhưng chưa thống nhất thước đo. Nên dùng một quy trình minh bạch:

1. Xác định **tài sản và mục tiêu** cần bảo vệ.
2. Mô tả **sự kiện rủi ro cụ thể** (attacker/điều kiện → đường đi → hậu quả).
3. Ghi **đường tấn công và điều kiện tiên quyết**.
4. Liệt kê **kiểm soát đang có và bằng chứng chúng hoạt động**.
5. Phân loại **mức tác động, khả năng/phơi lộ và mức bất định** theo tiêu chí của tổ chức.
6. Ghi **rủi ro còn lại**, owner và hành động cần làm.
7. Chọn tiêu chí chấp thuận, chặn hoặc thử thêm.

### 9.1. Bảng rủi ro minh họa

| Rủi ro | Điều kiện khai thác | Kiểm soát đang đề xuất | Điều chưa biết | Hành động |
| --- | --- | --- | --- | --- |
| Export sau khi revoke | Worker dùng JWT/cache quyền cũ | Kiểm tra quyền tại execution | Độ mới của nguồn entitlement khi partition | Fault injection, chặn rollout nếu còn allow |
| Cross-tenant data leak | API lọc theo ID nhưng không theo tenant | Object authz + query tenant-scoped + RLS nếu phù hợp | Admin account có quyền bypass không? | Test API/database và IAM |
| Log làm lộ PII | Debug ghi raw request | Structured logging + redaction | SDK bên thứ ba có log header không? | Kiểm tra log end-to-end |
| Policy artifact bị thay | Registry hoặc quyền CI bị chiếm | Digest, ký, phân quyền CI, runtime verify | Quy trình thu hồi khóa hiệu quả thế nào? | Diễn tập key rotation/revocation |
| Nhà cung cấp mất kết nối | PDP không hoạt động trong một vùng | Deny sensitive, degraded public | Tỷ lệ tác vụ nhạy cảm bị trì hoãn | Load/chaos test, thiết kế queue |

### 9.2. Đừng tạo điểm số giả chính xác

Một ma trận 1–5 có thể hữu ích để **xếp hạng tương đối** theo quy ước nội bộ, nhưng không nên tuyên bố “risk = 12, nên an toàn” nếu điểm số không phản ánh xác suất, tác động và tương quan. Hai rủi ro cùng điểm có thể khác bản chất: rò dữ liệu nhiều tenant không thể được “bù” bằng giảm latency vài phần trăm.

Nếu có dữ liệu định lượng đáng tin, hãy nêu cách đo và khoảng bất định. Ví dụ “P99 kiểm tra quyền tăng 18 ms dưới cấu hình benchmark X” cần kèm phiên bản build, thiết bị, số mẫu, phân bố và điều kiện mạng. Đừng dùng số minh họa làm bằng chứng của hệ thống thực.

### 9.3. Phân tích nhạy cảm với assumption

Một quyết định nên được thử dưới các kịch bản giả định bị thay:

| Assumption | Khi còn đúng | Khi sai | Quyết định còn hợp lệ? |
| --- | --- | --- | --- |
| Mạng giữa worker và PDP luôn có sẵn | Kiểm tra quyền online ít lỗi | Worker mất kết nối | Chỉ hợp lệ nếu worker deny/tạm hoãn an toàn |
| Chỉ có một vùng production | Gọn về version policy | Có thêm vùng B với độ trễ | Cần kiểm tra consistency và routing |
| Không có dữ liệu PII trong event | Event có thể gửi rộng hơn trong nội bộ | Một payload mới thêm số điện thoại | Cần review schema, quyền broker và retention |
| SDK không chạy postinstall | CI ít đường thực thi ngoài dự kiến | Bản nâng cấp thêm script | Phải hạn quyền build và review dependency |
| Export có kích thước nhỏ | Có thể xử lý đồng bộ | Báo cáo hàng triệu dòng | Cần stream, giới hạn nguồn lực, kiểm tra quyền lúc job |

**Assumption càng quan trọng và càng thiếu bằng chứng, càng cần kiểm soát bù trừ hoặc giới hạn phạm vi thử nghiệm.** Không đợi đến sau incident mới hỏi “vì sao chúng ta từng tin điều đó?”.

## 10. Case study: lựa chọn kiểm tra quyền export trong hệ nhiều vùng

### 10.1. Bối cảnh

Một nền tảng SaaS có hai vùng production; khách hàng được cấp các quyền `invoice:read` và `invoice:export` riêng. Export được đưa vào queue và chạy bởi worker bất đồng bộ. Nhóm vận hành muốn giảm độ trễ PDP và giữ khả dụng khi mạng bị phân vùng.

Một thành viên đề xuất: “Chỉ cần kiểm tra JWT một lần tại API lúc enqueue, worker tin job là hợp lệ; đỡ gọi AuthZ nhiều lần”.

**Thách thức:** quyền `invoice:export` có thể bị thu hồi ngay sau khi request được enqueue. Bản export chứa dữ liệu khách hàng nhạy cảm, nên không thể xem job cũ như giấy phép dùng quyền vô thời hạn.

### 10.2. Assumption đầu vào

| ID | Mệnh đề | Bằng chứng hoặc lỗ hổng |
| --- | --- | --- |
| ASM-031 | Gateway xác minh token, audience và loại bỏ header danh tính do client gửi | Test pipeline hiện có; phải rà soát cả internal ingress |
| ASM-032 | Worker chỉ nhận message từ producer có danh tính được phép | Broker ACL đã cấu hình; chưa thử message injection khi retry |
| ASM-033 | Nguồn entitlement có thể cung cấp trạng thái thu hồi hiện hành theo contract được yêu cầu | Chưa chứng minh khi phân vùng mạng |
| ASM-034 | Token có thể còn hiệu lực sau khi quyền export bị thu hồi | Đặc tính token tự chứa; không thể coi token expiry là revocation |
| ASM-035 | Export được tạo và lưu ở object storage với quyền hẹp theo tenant | Cần kiểm tra bucket policy và khả năng tải qua URL |
| ASM-036 | Job có thể đợi khi không xác minh được quyền thay vì tạo file | Product owner xác nhận chế độ chờ, cần thử SLA thực tế |

ASM-033 là **điểm chưa xác minh quan trọng**. Không chấp nhận phương án cần bảo đảm revocation tức thì nếu nguồn quyết định chỉ eventual consistency mà không có guardrail khác.

### 10.3. So sánh phương án

**Phương án A — Quyền lúc enqueue:** có độ trễ thấp nhưng cho phép job chạy theo trạng thái cũ. Chỉ khả thi nếu chính sách cho phép quyền đã xác thực lúc enqueue tiếp tục có hiệu lực theo điều kiện giới hạn cụ thể; không đáp ứng yêu cầu ví dụ.

**Phương án B — Kiểm tra quyền tại worker bằng nguồn hiện hành:** thêm phụ thuộc và latency; cho phép từ chối/tạm hoãn khi không xác minh được. Cần bảo đảm nguồn quyền đủ nhất quán và kiểm tra sát điểm thực thi.

**Phương án C — Capability riêng cho job với scope, hạn dùng và revocation:** có thể hỗ trợ throughput tốt nhưng phức tạp hơn. Nếu capability không thể thu hồi khi cần, vẫn có cửa sổ dùng quyền cũ; phải thiết kế tính hiệu lực và audit chi tiết.

| Tiêu chí | A: AuthZ tại enqueue | B: AuthZ tại worker | C: Capability theo job |
| --- | --- | --- | --- |
| Revocation sau enqueue | Không đảm bảo với job đã có | Có thể đáp ứng nếu nguồn quyền và TOCTOU được xử lý | Phụ thuộc cơ chế thu hồi capability |
| Độ phức tạp thực thi | Thấp | Trung bình | Cao hơn |
| Khi PDP/network lỗi | Worker có thể vẫn chạy quyền cũ | Deny/tạm hoãn action nhạy cảm | Phụ thuộc hạn capability và trạng thái revocation |
| Audit theo hành động | Phải liên kết quyết định cũ với execution | Quyết định tại execution rõ hơn | Cần audit cấp, tiêu thụ và thu hồi capability |
| Điều kiện để phê duyệt | Bất biến cho phép quyền tại enqueue còn hiệu lực | Chứng minh tính hiện hành, scope và fail-safe | Chứng minh scope, expiry, chống replay và revocation |

### 10.4. Quyết định có điều kiện

**Chọn B trong phạm vi export nhạy cảm**, với các điều kiện chặn phát hành:

1. PEP ở worker là điểm không thể bypass; worker xác thực producer và không tin cờ `authorized=true` trong payload.
2. Subject, tenant và resource được lấy từ nguồn phù hợp, không chỉ từ request cũ.
3. Nguồn quyền phải đáp ứng contract về thời điểm thu hồi; khi không thể xác minh, worker **tạm hoãn hoặc deny**, không xuất dữ liệu.
4. Điều kiện phân tách tenant được kiểm tra tại truy xuất dữ liệu và quyền storage.
5. Job retry/replay phải kiểm tra quyền và có idempotency.
6. Audit có quyết định đúng thời điểm thực thi, policy digest/epoch và trạng thái freshness tương ứng.
7. Test phân vùng, timeout, revocation sau enqueue và export đã chạy một phần.

**Trade-off chấp nhận được:** một số job có thể chờ thêm khi nguồn quyền lỗi. **Trade-off không chấp nhận:** worker xuất dữ liệu theo quyền đã bị thu hồi chỉ vì “SLA tốt hơn”.

### 10.5. Bằng chứng và trigger sau phát hành

| Hạng mục | Bằng chứng cần có | Trigger review lại |
| --- | --- | --- |
| Worker enforcement | Negative tests và kiểm tra thao tác thực tế | Thêm loại worker, queue hoặc điểm export mới |
| Revocation consistency | Fault injection nhiều vùng và contract test | Thay identity provider, TTL, cache hoặc source quyền |
| Latency/availability | Benchmark P95/P99 với workload hợp lệ; số job bị chờ | Vượt SLO đã duyệt hoặc tăng tải lớn |
| Tenant boundary | Cross-tenant tests và rà soát IAM/RLS | Thay database schema, storage hoặc mô hình tenant |
| Audit | Decision log, reason code, policy digest và thời gian | Thay pipeline logging hoặc phát hiện thiếu log |

Trường hợp kiểm thử fail hoặc thiếu bằng chứng của một bất biến bắt buộc phải được ghi **BLOCKED/PENDING**, không chuyển thành “accepted risk” không có thẩm quyền.

## 11. Case study: trade-off giữa khả năng quan sát và quyền riêng tư

### 11.1. Đề xuất ban đầu

Nhóm SRE gặp lỗi hiếm khi xử lý API đặt hàng, muốn ghi **toàn bộ request/response body trong 180 ngày** để tái hiện mọi trường hợp. Nhóm Security lo ngại token, số điện thoại, địa chỉ, dữ liệu giao nhận và thông tin nghiệp vụ sẽ bị nhân bản sang hệ thống log.

Nếu chỉ hỏi “debug dễ hay bảo vệ privacy?”, hai phía dễ rơi vào lựa chọn cực đoan: ghi tất cả hoặc không ghi gì. Design review cần **thu hẹp mục tiêu**: loại lỗi cần điều tra là gì, field nào thực sự giúp tái hiện, điều kiện bật debug, ai được truy cập và chứng cứ nào có thể thu thập theo yêu cầu khi xảy ra sự cố?

### 11.2. Các assumption và unknown

- **ASM-041:** đa số lỗi có thể khoanh vùng qua request ID, error code, schema version, event type và kết quả validation, không cần body đầy đủ. *Cần kiểm chứng qua incident mẫu.*
- **ASM-042:** hệ thống log tập trung có quyền truy cập ít nhất và retention phù hợp. *Cần kiểm chứng ở môi trường production và backup.*
- **ASM-043:** SDK và middleware không ghi authorization header, cookie hoặc PII vào exception message. *Cần kiểm thử khi bật debug, kể cả đường lỗi.*
- **Unknown:** có lớp lỗi nào chỉ tái hiện được bằng giá trị nhạy cảm nguyên bản, hay có thể dùng dữ liệu tổng hợp/ẩn thích hợp?
- **Constraint:** không được log secrets ở mức mặc định và không lưu dữ liệu không cần cho mục đích.

### 11.3. Phương án so sánh

| Phương án | Lợi ích | Rủi ro/chi phí | Kết luận ban đầu |
| --- | --- | --- | --- |
| A. Ghi toàn bộ body mặc định | Nhiều dữ liệu cho tái hiện sự cố | Sao chép dữ liệu nhạy cảm, quyền đọc log rộng, retention lớn | Không phù hợp nếu chưa chứng minh tính cần thiết và bảo vệ |
| B. Structured logs + trace ID + error codes | Ít dữ liệu, dễ thống kê và theo dõi | Cần chuẩn hóa schema, đôi khi không đủ context | Nên là mặc định |
| C. Chế độ ghi chi tiết có phê duyệt, thời hạn và lọc field | Có thể phục vụ incident khó | Quy trình phức tạp hơn, cần kiểm soát truy cập chặt | Lựa chọn bổ sung khi bằng chứng cho thấy cần |
| D. Replay trên dữ liệu tổng hợp/anonymized phù hợp | Giảm đưa dữ liệu production vào môi trường thử | Không tái hiện mọi biến thể hiếm | Bổ sung cho B/C, phải đánh giá nguy cơ tái nhận dạng |

### 11.4. Quyết định và kế hoạch kiểm chứng

**Chọn B làm mặc định**, kết hợp C trong các tình huống đã có mục đích và phê duyệt. Các điều kiện cần ghi trong ADR:

1. Log schema dùng **allowlist**; không serialize toàn bộ request/headers.
2. `trace_id`, `operation`, `error_code`, `policy_version`, `duration` được giữ theo scope cần thiết.
3. Trường cho chế độ debug được rà soát và redacted **trước khi gửi ra ngoài service**, thay vì chỉ che khi hiển thị dashboard.
4. Quyền truy cập log, thời hạn lưu, bản sao backup và đường xuất dữ liệu được giới hạn.
5. Bật debug có ticket, scope, TTL và audit; tự tắt sau thời hạn, không yêu cầu thay đổi quyền vĩnh viễn.
6. Có test với chuỗi dữ liệu giả nhạy cảm ở mọi đường lỗi; xác minh chúng không xuất hiện trong log.

**Trade-off còn lại:** có thể mất khả năng tái hiện một lỗi rất hiếm nếu dữ liệu tối thiểu không đủ. Đây là vấn đề cần đo và cải tiến telemetry, không phải lý do tự động thu thập vô hạn mọi request.

### 11.5. Trigger xem xét lại

Nếu xuất hiện incident không điều tra được bằng structured telemetry, nhóm có thể đề xuất thêm **trường cụ thể**, nhưng phải gắn mục đích, giới hạn thời gian, kiểm soát truy cập và test rò rỉ. Nếu chuyển sang nhà cung cấp log mới, giả định về retention và quyền truy cập phải được review lại trước khi mở traffic.

## 12. Case study: đánh đổi tốc độ tích hợp với dependency trust

### 12.1. Tình huống

Một nhóm cần gửi thông báo đến khách hàng. SDK do đối tác cung cấp hỗ trợ nhiều chức năng và tích hợp nhanh, nhưng có dependency bắc cầu, script cài đặt và khả năng đọc thông tin môi trường khi chạy ở CI. Phương án khác là gọi API qua một adapter hẹp tự viết dựa trên HTTP client đã được hệ thống quản lý.

Ở đây, không có đủ dữ liệu để khẳng định tự viết adapter luôn an toàn hơn SDK, hoặc ngược lại. Decision record phải mô tả những tiêu chí thực sự:

| Tiêu chí | SDK đối tác | Adapter hẹp |
| --- | --- | --- |
| Thời gian tích hợp | Có thể nhanh do nhiều chức năng dựng sẵn | Cần tự xử lý auth, retry, timeout, quota |
| Bề mặt phụ thuộc | Phụ thuộc cả direct/transitive và install hooks | Có thể ít mã hơn nhưng nhiều trách nhiệm duy trì |
| Quyền build/runtime | Cần đánh giá scripts, network, credentials | Có thể cô lập quyền tốt hơn nếu interface hẹp |
| Cập nhật giao thức | Upstream có thể hỗ trợ | Nhóm nội bộ phải theo dõi thay đổi |
| Bảo vệ dữ liệu | Cần kiểm tra SDK gửi telemetry gì | Dễ thiết kế payload allowlist hơn, nhưng phải test |
| Khả năng kiểm chứng | Cần inventory, provenance, SBOM | Cần security tests, code review và dependency inventory |

### 12.2. Assumption cần xác minh

1. SDK được duy trì, artifact có provenance/integrity phù hợp và nguồn phát hành đáng tin.
2. Mã SDK không tự gửi thông tin khách hàng ngoài payload đã được phê duyệt.
3. Script cài đặt không cần quyền đọc production secrets.
4. Adapter hẹp có thể tuân thủ chính sách TLS, timeout, retry, chống SSRF và hạn chế dữ liệu.
5. API đối tác có contract ổn định hoặc có cơ chế xử lý thay đổi.

**Quyết định có thể là giữ SDK nhưng cô lập trong service quyền thấp**, hoặc dùng adapter khi nhu cầu rất hẹp. Không được lược bỏ review chỉ vì phương án “chỉ là thêm một thư viện”.

### 12.3. Kiểm soát ranh giới dữ liệu

~~~text
Business Service -> Notification Port -> Integration Worker
                                             |
                                       allowlisted payload
                                             |
                                       restricted egress
                                             |
                                      Partner API / SDK
~~~

Nhờ ranh giới này, service nghiệp vụ không cần biết cấu trúc SDK, worker chỉ được gửi những trường cần thiết cho mục đích thông báo. Quyền xuất dữ liệu và secrets nằm ở thành phần có owner cụ thể. Nếu sau này nhà cung cấp thay SDK, review lại **dependency graph, loại dữ liệu truyền ra và hành vi runtime**, không chỉ version number.

## 13. Quản lý unknown, residual risk và quyết định chặn phát hành

Một buổi review tốt không buộc mọi câu hỏi đều có câu trả lời ngay. Nó phải làm rõ **điều gì đã quyết, điều gì chưa biết và cái gì phải được giải quyết trước khi triển khai**.

### 13.1. Phân biệt ba loại kết luận

| Kết luận | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Accepted with evidence** | Thiết kế đáp ứng bất biến; rủi ro còn lại có owner và phạm vi hợp lệ | Chấp thuận cache ngắn cho endpoint public ít nhạy cảm theo giới hạn đã duyệt |
| **Conditional / pending** | Thiết kế có thể phù hợp nhưng còn bằng chứng hoặc kiểm soát chưa hoàn tất | Chờ fault-injection test xác minh worker deny khi PDP timeout |
| **Blocked** | Vi phạm invariant bắt buộc hoặc không có cơ chế bảo vệ phù hợp | Bỏ object-level authz để giữ latency, cho phép dữ liệu cross-tenant |

**Pending không đồng nghĩa accepted**, và “đã tạo ticket” không có nghĩa kiểm soát bảo mật đã tồn tại. Review cần tách rõ **quyền merge**, **quyền deploy vào staging**, **quyền bật traffic production** và **quyền bật tính năng cho tenant nhạy cảm**. Một thay đổi có thể merge code có feature flag nhưng không được mở production trước khi kiểm chứng các điều kiện chặn.

### 13.2. Risk acceptance phải có giới hạn

Nếu tổ chức có quy trình chấp nhận rủi ro, bản ghi nên có:

- Mô tả rủi ro và hệ quả cụ thể; không dùng “có thể có issue”.
- Phạm vi dữ liệu, action, tenant, môi trường và người bị ảnh hưởng.
- Các biện pháp bù trừ hiện có cùng bằng chứng hoạt động.
- Chủ thể có **thẩm quyền** chấp nhận rủi ro theo chính sách.
- Thời hạn và điều kiện phải review lại.
- Ngưỡng và tín hiệu kích hoạt containment.
- Kế hoạch xử lý dài hạn, owner và deadline.
- Những điều kiện **không thể chấp nhận** theo quy định hoặc chính sách bắt buộc.

**Một lời chấp thuận không làm mất tính chất của lỗ hổng.** Nếu một phương án cho phép người dùng truy cập dữ liệu tenant khác, việc ghi “risk accepted” không tự biến kiến trúc thành an toàn. Nó có thể yêu cầu sửa bắt buộc, giới hạn chức năng hoặc ngừng phát hành.

### 13.3. Không biến mitigation thành lời hứa chưa kiểm chứng

Một bảng action item:

| Issue | Biện pháp đề xuất | Owner | Bằng chứng hoàn thành | Gate |
| --- | --- | --- | --- | --- |
| Thiếu kiểm tra quyền tại worker | Thêm PEP với entitlement hiện hành | Export Team | Test revoke-after-enqueue + audit | Chặn production |
| Chưa biết quyền storage của admin tool | Audit IAM và test cross-tenant | Platform | Policy diff + kết quả kiểm thử | Chặn quyền admin rộng |
| Thiếu telemetry policy drift | Metric version/digest + alert có runbook | Security Ops | Diễn tập node stale | Bắt buộc trước full rollout |
| API public có latency tăng | Cache dữ liệu không nhạy cảm | API Team | Load test và review cache key | Cho phép thử có kiểm soát |

Điều kiện **Gate** phải được thực thi trong quy trình review/release, không chỉ tồn tại trên bảng công việc.

### 13.4. Rollback cũng có assumption và trade-off

Ví dụ quay về bản release trước có thể khôi phục latency nhưng cũng khôi phục một lỗ hổng phân quyền đã được vá. Vì vậy, khi ghi `rollback_plan`, cần kiểm tra:

1. Bản cũ có còn đáp ứng bất biến bắt buộc không?
2. Dữ liệu/permission nào đã thay đổi và rollback có tương thích không?
3. Token/queue/cache có trạng thái mới không thể hạ cấp an toàn không?
4. Nếu không rollback được, phương án **containment** nào giảm tác động? Ví dụ tạm dừng export, chỉ cho phép read-only.
5. Ai có quyền kích hoạt rollback, và audit thế nào?

Rollback không được là câu mặc định “quay về bản trước nếu có lỗi” khi bản trước đã bị loại vì rủi ro an ninh.

## 14. Giữ assumption và trade-off có hiệu lực trong vòng đời phát triển

Một tài liệu thiết kế chỉ được đọc một lần không tạo ra hệ thống an toàn lâu dài. Cần gắn assumption và quyết định với kiểm thử, CI/CD, change management, observability và incident response.

### 14.1. Liên kết từ quyết định đến bằng chứng

~~~text
Threat model / Trust boundary
             |
             v
         Assumption ID <------ Dependency / platform change
             |
             v
      ADR + security invariant
             |
             v
   Code / infrastructure control
             |
             v
      Test and deployment gate
             |
             v
   Runtime telemetry / incident review
             |
             +------> Revisit / supersede ADR
~~~

Các liên kết cần đủ cụ thể để tìm được bằng chứng. Ví dụ, **ADR-024 → ASM-033 → TEST-REVOCATION-041 → Release R13 → Alert AUTHZ-STALENESS** giúp nhóm kiểm toán hiểu một quyết định dựa vào giả định nào và release đã xác minh giả định đó ra sao.

### 14.2. Các kiểm tra tự động có thể thiết kế

Không phải mọi mệnh đề được tự động xác minh dễ dàng. Tuy nhiên, một số giả định có thể chuyển thành máy kiểm:

- Không có resource public ingress chưa được phê duyệt.
- Không có role ứng dụng có quyền bypass database isolation ngoài danh sách được duyệt.
- API và worker nhạy cảm có test deny khi thiếu principal/quyền.
- Artifact policy được khóa digest và có bằng chứng nguồn đáng tin.
- Dependency graph không tự bổ sung package rủi ro cao mà không review.
- Log pipeline không có trường bí mật nằm ngoài allowlist.
- Assumption thuộc mức rủi ro cao không quá hạn review hoặc thiếu owner.
- ADR mới có liên kết tới test và điều kiện rollback/containment.

Một bộ kiểm tài liệu có thể làm **lint** với cấu trúc giả định như:

~~~text
for each decision in architecture_decisions:
    assert decision.owner is not empty
    assert decision.security_invariants is not empty
    assert decision.alternatives contains at least 2 options

for each assumption referenced by accepted_decisions:
    assert assumption.owner is not empty
    assert assumption.validation is defined
    assert assumption.review_triggers are defined

for each blocker in security_release_gates:
    assert blocker.has_verified_resolution_before_enablement
~~~

Đây là pseudocode mô tả quy tắc quản trị, **không phải tool đang tồn tại hoặc code có thể chạy trực tiếp**. Kiểm tra cấu trúc giúp tránh bỏ trống trường, nhưng không chứng minh nội dung kỹ thuật đúng. Cần reviewer và bằng chứng thực nghiệm cho những rủi ro lớn.

### 14.3. Khi production cho tín hiệu khác assumption

Giả sử giả định “mọi request nhạy cảm đi qua PDP” nhưng metric cho thấy một nhóm worker có thao tác xuất dữ liệu mà không có `decision_id`. Không nên kết luận ngay “chắc telemetry bị lỗi”, cũng không tự quy kết có lỗ hổng trước khi điều tra. Cần:

1. Khoanh vùng đường xử lý và mức độ ảnh hưởng.
2. Xác minh có phải lỗi instrumentation hay một đường enforcement bị bỏ qua.
3. Nếu nghi ngờ có bypass với dữ liệu nhạy cảm, áp containment theo runbook.
4. Đối chiếu release, cấu hình, policy và thay đổi hạ tầng.
5. Sửa kiểm soát, kiểm thử hồi quy, cập nhật assumption/ADR.
6. Ghi nhận kết quả và rủi ro còn lại.

Nhờ đó, assumption ledger trở thành một phần của **kiến trúc có thể tiến hóa an toàn**, chứ không phải tệp tài liệu tồn tại độc lập với production.

## 15. Các anti-pattern khi ghi assumption và trade-off

| Anti-pattern | Vì sao gây vấn đề | Cách sửa |
| --- | --- | --- |
| **“Assume network is trusted”** không có phạm vi | Bỏ qua private link, admin route, workload bị chiếm quyền | Chỉ rõ ingress, environment, nguồn tin cậy và kiểm thử bypass |
| Ghi giả định như một sự thật vĩnh viễn | Không ai xem lại khi topology hoặc policy đổi | Owner, evidence, ngày quan sát và trigger review |
| Chỉ mô tả phương án được chọn | Không biết vì sao các lựa chọn khác bị loại | Ghi ít nhất hai phương án khả thi, ưu/nhược và lý do |
| “Security vs performance” không có bất biến | Dễ hợp thức hóa bỏ authz để giảm latency | Định nghĩa điều kiện không thể đánh đổi trước |
| Chấm điểm rủi ro bằng số tự tạo | Tạo cảm giác chính xác mà không có dữ liệu | Phân loại theo tác động/phơi lộ/bất định, ghi căn cứ |
| “Có TLS nên an toàn” | TLS không tự ngăn service bị chiếm quyền truy cập sai object | Kiểm tra danh tính, action, resource và trust boundary |
| “Đã có unit test nên quyết định đúng” | Test có thể bỏ qua đường retry, queue, production config | Integration, fault injection và kiểm thử ở tài nguyên |
| “PDP lỗi thì cho qua để giữ SLA” | Lỗi vận hành trở thành mở quyền | Định nghĩa degraded mode và deny cho action nhạy cảm |
| Ghi `risk accepted` không có người chịu trách nhiệm | Rủi ro bị bỏ quên, không có thời hạn | Risk owner có thẩm quyền, phạm vi, expiry và biện pháp bù |
| “Rollback luôn về bản trước” | Có thể tái mở lỗ hổng đã vá | Kiểm tra bất biến của phiên bản đích và containment |
| Khẳng định “các service đều theo policy mới” | Node stale/queue/offline có thể còn rule cũ | Đo digest/epoch ở PEP, kiểm thử propagation và chặn node yếu |
| Chỉ đo HTTP 5xx khi rollout authz | Sai quyết định allow có thể trả 200 thành công | Đo semantic diff, bất biến và dữ liệu truy cập thực |
| Assumption không gắn với owner và test | Mọi người nghĩ người khác đang kiểm tra | Ledger có trách nhiệm và bằng chứng rõ |
| Review tập trung vào tên công nghệ | Bỏ lỡ đường tấn công và điều kiện nghiệp vụ | Bắt đầu bằng asset, trust boundary, action và threat model |
| Viết lại ADR cũ khi quyết định thay đổi | Mất lịch sử lập luận và audit | Supersede với liên kết và mốc chuyển đổi |

### 15.1. Sự khác biệt giữa “chưa thấy lỗi” và “có bằng chứng”

Không có incident không chứng minh kiến trúc an toàn. Một biện pháp phòng vệ cần được đánh giá bằng **điều kiện nó phải ngăn**:

~~~text
Lập luận yếu:
"Chưa từng thấy người dùng đọc nhầm tenant, vậy endpoint an toàn."

Lập luận mạnh hơn:
"Endpoint thực thi tenant-scoped query + object-level authorization,
 và bài test từ user tenant A với invoice tenant B chứng minh không
 có dữ liệu được trả trong bản build và topology đã kiểm tra."
~~~

Lập luận mạnh vẫn phải có giới hạn: test trên một endpoint không tự chứng minh worker, search index hoặc object storage áp cùng kiểm soát. Tránh biến bằng chứng cục bộ thành kết luận toàn hệ thống.

## 16. Tổ chức một buổi design review có quyết định rõ ràng

Mục tiêu cuộc họp không phải “mọi người đồng ý kiến trúc này nghe hợp lý”, mà là tạo **một danh sách quyết định, assumption, bằng chứng, điều kiện chặn và owner có thể hành động**.

### 16.1. Chuẩn bị trước review

Người đề xuất nên cung cấp một gói vừa đủ:

1. Một trang mô tả mục tiêu, phạm vi, đối tượng sử dụng và dữ liệu cần bảo vệ.
2. Sơ đồ thành phần, ranh giới tin cậy, entry points và luồng dữ liệu.
3. Các bất biến bảo mật, yêu cầu pháp lý/chính sách có liên quan nếu đã xác định.
4. Các lựa chọn khả thi và phương án đang được ưu tiên.
5. Danh sách assumption và evidence, kể cả những chỗ chưa rõ.
6. Threat scenarios trọng yếu, controls dự kiến và rủi ro còn lại.
7. Kế hoạch test, observability, rollout, rollback và trigger review.

Không cần mô tả mọi chi tiết triển khai khi quyết định còn ở mức khái niệm, nhưng phải đủ để reviewer phát hiện đường đi vòng và những giả định không được hỗ trợ.

### 16.2. Vai trò nên tham gia

| Vai trò | Đóng góp |
| --- | --- |
| Người đề xuất/architecture owner | Giải thích mục tiêu, phương án, giả định và trách nhiệm triển khai |
| Security reviewer | Kiểm tra threat model, trust boundary, least privilege và fail-safe behavior |
| Domain/data owner | Xác định dữ liệu nhạy cảm, tác động nghiệp vụ, điều kiện không thể đánh đổi |
| Platform/SRE | Đánh giá phân vùng, độ trễ, cache, rollback, observability và khả năng vận hành |
| Người phụ trách kiểm thử | Chuyển bất biến thành test có thể chứng minh và release gates |
| Risk/compliance owner (khi cần) | Xác nhận phạm vi và thẩm quyền đối với ngoại lệ/chấp nhận rủi ro |

Không phải mọi buổi review cần đầy đủ vai trò; **mức tham gia phải tương xứng với tài sản và rủi ro**. Đối với thay đổi làm rộng quyền dữ liệu hoặc ranh giới tenant, review độc lập và phê duyệt theo chính sách cần được ưu tiên.

### 16.3. Trình tự review 6 bước

1. **Xác nhận mục tiêu và bất biến:** “Nếu chỉ giữ được ba điều, ba điều nào không được sai?”
2. **Đi dọc luồng dữ liệu:** review từng trust boundary, không chỉ sơ đồ cấp cao.
3. **Chất vấn assumption:** “Điều gì khiến chúng ta tin điều này? Test nào bác bỏ được nó?”
4. **So sánh phương án:** đánh đổi theo cùng tiêu chí, loại phương án vi phạm bất biến.
5. **Chốt quyết định/gate:** accepted, conditional hoặc blocked với lý do cụ thể.
6. **Giao trách nhiệm và lịch xem lại:** ai bổ sung evidence, ai chặn release, trigger nào mở lại ADR.

### 16.4. Mười câu hỏi thường phát hiện giả định nguy hiểm

1. Nếu client tự sửa `tenant_id`, hệ thống dựa vào đâu để từ chối?
2. Nếu request không đi qua gateway, điểm nào còn chặn thao tác?
3. Nếu quyền bị thu hồi sau khi request được enqueue, worker làm gì?
4. Nếu policy engine không liên lạc được, loại hành động nào vẫn có thể chạy?
5. Nếu một node vẫn dùng policy cũ, attacker có chọn đường tới node đó không?
6. Nếu log bị lộ, trong đó có những trường dữ liệu nào không cần cho mục đích vận hành?
7. Nếu dependency/SDK cập nhật kéo thêm package có script cài đặt, ai phát hiện và phê duyệt?
8. Nếu backup được restore, cơ chế xóa và quyền bị thu hồi có bị khôi phục sai không?
9. Nếu rollback về phiên bản trước, điều kiện bảo mật nào có thể bị mất?
10. Nếu thành phần chịu trách nhiệm assumption nghỉ việc hoặc chuyển nhóm, ai tiếp nhận bằng chứng và trigger?

Nếu một câu hỏi chưa có câu trả lời, ghi **unknown + owner + validation + deadline** thay vì tranh luận theo cảm giác.

### 16.5. Biên bản sau review cần đủ để hành động

Một biên bản ngắn nên gồm:

~~~text
Review ID: DESIGN-REVIEW-057
Decision: CONDITIONAL
Scope: invoice-export / production

Selected option: Authorize again at worker execution
Mandatory invariants:
  - no cross-tenant export
  - no export with revoked privileges
  - no implicit allow on PDP failure

Open blockers:
  - TEST-REVOCATION-041: partition fault test not yet passed
  - TEST-IAM-022: verify export bucket scope

Risk owner: Invoice Platform
Security reviewer: AppSec
Release gate: production enablement blocked until tests pass
Revisit when:
  - identity provider or entitlement model changes
  - a new export worker or region is added
  - incident indicates policy or cache inconsistency
~~~

Các ID trong ví dụ đều giả định. Không đánh dấu **ACCEPTED** chỉ vì cuộc họp đã kết thúc. Điều kiện **CONDITIONAL** phải được theo dõi tới khi có bằng chứng và người có thẩm quyền xác nhận.

## 17. Bài tập thực hành

### Bài tập A — Biến một assumption mơ hồ thành mệnh đề kiểm chứng được

Một nhóm viết trong ADR:

> “Vì các service chỉ gọi nhau qua mạng nội bộ nên không cần xác thực service-to-service. Sau này sẽ bổ sung nếu cần.”

Hãy:

1. Viết lại giả định với phạm vi production, các đường ingress và danh tính workload.
2. Nêu ít nhất ba cách giả định có thể sai: ingress mới, workload bị chiếm, header giả mạo hoặc partner network.
3. Xác định invariant liên quan và điều kiện nào phải chặn triển khai.
4. Đề xuất ít nhất hai phương án bảo vệ khác nhau (ví dụ workload identity với kiểm tra quyền nghiệp vụ tại service).
5. Lập bản ghi assumption có owner, evidence, confidence và trigger review.

**Tiêu chí đạt:** không đồng nhất “nội bộ” với “được tin”; có test chứng minh không có đường bỏ qua.

### Bài tập B — ADR cho phương án fail closed

Hệ thống cho phép người dùng thực hiện giao dịch có giá trị cao. Policy engine thỉnh thoảng timeout; nhóm vận hành đề xuất “allow khi PDP không phản hồi để không ảnh hưởng SLA”.

Hãy viết ADR với:

- Mục tiêu availability và các bất biến về integrity/authorization.
- Ba lựa chọn: allow khi timeout, deny/tạm hoãn, dùng một cơ chế kiểm tra cục bộ được xác minh và giới hạn hiệu lực.
- Bảng trade-off latency, rủi ro, triển khai và vận hành.
- Những assumption về nguồn quyền, cache, revocation và clock.
- Kế hoạch fault injection và rollback.
- Quyết định nào cần chặn, quyết định nào có thể đưa vào thử nghiệm có kiểm soát.

**Gợi ý:** cân nhắc tách tính năng đọc public khỏi giao dịch nhạy cảm; không lấy lý do giảm 5xx để cấp quyền trái chính sách.

### Bài tập C — Xác định thời điểm phải review lại

ADR về xử lý đơn hàng được chấp nhận sáu tháng trước trên cơ sở:

~~~text
ASM-1: Chỉ có một vùng production.
ASM-2: Worker không truy cập dữ liệu cá nhân.
ASM-3: Dữ liệu backup được giữ theo vòng đời đã thiết kế.
ASM-4: Không có service nào cấp direct database access cho partner.
~~~

Hôm nay có bốn thay đổi: thêm vùng B, worker bắt đầu xử lý số điện thoại, nhà cung cấp backup đổi retention và một API partner mới được mở.

Hãy tạo bảng **assumption → thay đổi → ranh giới tin cậy bị ảnh hưởng → bằng chứng cần bổ sung → kiểm soát chặn → owner**. Cho biết ADR nào phải được supersede và những kiểm thử regression phải chạy trước production.

### Bài tập D — Tranh luận trade-off dựa trên bằng chứng

Một nhóm muốn giảm chi phí từ ba thành phần: **PDP trực tuyến**, **redaction service** và **audit storage**. Họ đề xuất:

- Chỉ kiểm tra token lúc login, sau đó tin role trong token 24 giờ.
- Ghi toàn bộ payload vào log rồi che khi hiển thị.
- Giảm thời gian lưu audit xuống một ngày mà chưa đánh giá nhu cầu điều tra.

Trong vai reviewer, hãy:

1. Xác định assumption và các unknown nằm sau mỗi đề xuất.
2. Nêu invariant và loại dữ liệu bị ảnh hưởng.
3. Đề xuất phương án giảm chi phí mà không bỏ kiểm soát trọng yếu.
4. Chọn metric/test để chứng minh chi phí giảm và bất biến vẫn đúng.
5. Viết kết luận `ACCEPTED`, `CONDITIONAL` hoặc `BLOCKED` kèm lý do và gate.

### Bài tập E — Đọc lại một quyết định sau incident

Một sự cố làm worker xuất file sai tenant. ADR ban đầu ghi “các message luôn do API tin cậy tạo” nhưng không có kiểm chứng nguồn message, không có negative test ở worker và không có owner của assumption.

Hãy lập **timeline quyết định**:

1. Giả định nào đã được dùng nhưng thiếu bằng chứng?
2. Đường tấn công nào bị bỏ qua trong threat model?
3. Điều kiện nào đáng lẽ phải chặn rollout?
4. Kiểm soát và audit nào giúp phát hiện sớm?
5. ADR và ledger mới phải thay thế những gì để ngăn tái diễn?

**Tiêu chí đạt:** không dừng ở việc “nhắc developer cẩn thận”; phải sửa trust boundary, enforcement, test và quy trình review.

## 18. Checklist ngắn trước khi chấp thuận design review

### 18.1. Assumptions

- [ ] Mọi giả định quan trọng đều có câu phát biểu cụ thể, phạm vi và owner.
- [ ] Fact được phân biệt với giả định và unknown; có nguồn bằng chứng và thời điểm.
- [ ] Đã tìm assumption ở mọi trust boundary và đường đi phụ.
- [ ] Các assumption rủi ro cao có test, monitor hoặc control bù trừ.
- [ ] Có trigger khi topology, policy, dữ liệu, dependency, region hoặc quyền thay đổi.
- [ ] Không còn assumption quan trọng chỉ được ghi “theo kinh nghiệm”.

### 18.2. Trade-offs và decision

- [ ] Các bất biến bảo mật bắt buộc được viết trước khi so sánh phương án.
- [ ] Có ít nhất hai lựa chọn khả thi và lý do chọn/loại rõ ràng.
- [ ] Các số liệu hiệu năng, chi phí hoặc availability có nguồn và điều kiện đo.
- [ ] Đã xem trường hợp input không tin cậy, thiếu dữ liệu, timeout, phân vùng và stale cache.
- [ ] Quyết định giữ đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu.
- [ ] Không chấp thuận bypass hay mở quyền khi thiếu chứng cứ chỉ để đạt SLA.
- [ ] Rủi ro còn lại có owner, scope, thời hạn và thẩm quyền chấp thuận.

### 18.3. Thực thi và vòng đời

- [ ] ADR liên kết tới assumption ledger, threat model, test và release.
- [ ] Các điều kiện chặn phát hành được phân biệt với công việc có thể làm sau.
- [ ] Có kế hoạch kiểm thử đường đi vòng và quan sát kết quả ở tài nguyên thực.
- [ ] Có logging/audit tối thiểu để tái dựng quyết định mà không lộ secrets.
- [ ] Rollback/containment không mở lại lỗ hổng hoặc quyền đã thu hồi.
- [ ] Có tiêu chí đo lường, alert và trigger xem lại sau triển khai.
- [ ] Quyết định mới có thể supersede quyết định cũ mà không xóa lịch sử.

## 19. Tổng kết

**Ghi lại assumption và trade-off** không chỉ là viết biên bản cho đủ thủ tục. Đó là cách chuyển từ “chúng ta nghĩ thiết kế này an toàn” sang **“chúng ta biết thiết kế phụ thuộc vào những điều kiện nào, đã kiểm chứng chúng ra sao, đánh đổi điều gì và sẽ hành động như thế nào khi điều kiện thay đổi”**.

Trong thiết kế an toàn, assumption quan trọng cần có **phạm vi, bằng chứng, owner, trigger và phương án khi sai**. Trade-off cần được so sánh trên cùng mục tiêu, **không đánh đổi những bất biến bảo mật bắt buộc**. ADR ghi lý do quyết định và các phương án bị loại; assumption ledger theo dõi điều kiện còn hiệu lực; tests, release gates và telemetry giúp biến tài liệu thành kiểm soát có thể vận hành.

Trước khi chấp thuận một kiến trúc, hãy hỏi ba câu:

1. **Giả định nào nếu sai sẽ biến quyết định này thành lỗ hổng?**
2. **Chúng ta có bằng chứng và kiểm soát gì để phát hiện/giảm tác động khi giả định sai?**
3. **Phương án được chọn có vẫn bảo vệ ranh giới tin cậy trong lỗi, rollback, scale và thay đổi tương lai không?**

Nếu câu trả lời còn mơ hồ, kết luận đúng của design review không phải là đoán, mà là **ghi rõ unknown, bổ sung kiểm chứng, định nghĩa điều kiện chặn và giao trách nhiệm** trước khi đưa hệ thống vào phạm vi rủi ro cao hơn.
