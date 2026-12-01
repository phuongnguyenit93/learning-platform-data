# Phối hợp với nhà cung cấp bằng bằng chứng và mã yêu cầu hỗ trợ

> **Chương:** Sự cố phụ thuộc  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Checkout bắt đầu timeout khi gọi cổng thanh toán. Dashboard nội bộ cho thấy p99 tăng mạnh ở một region; tỷ lệ HTTP 2xx phía provider vẫn khá cao. On-call mở ticket với nội dung “payment API is down” nhưng không cung cấp thời điểm, endpoint, merchant account, request reference hay số lượng giao dịch bị ảnh hưởng. Bộ phận hỗ trợ của provider trả lời rằng status page đang xanh và yêu cầu thêm thông tin. Trong lúc đó, người trực phải tiếp tục xử lý incident, bảo vệ các giao dịch chưa rõ trạng thái và cập nhật cho khách hàng.

Một yêu cầu hỗ trợ hiệu quả không chỉ là một email mô tả lỗi. Nó là **gói bằng chứng có thể kiểm tra**, giúp nhà cung cấp xác định đúng dịch vụ, account, region, request và khoảng thời gian; đồng thời giúp Incident Command theo dõi trách nhiệm, quyết định và tác động trong suốt sự cố. Mục tiêu là đưa hai tổ chức tới cùng một bức tranh sự kiện mà không làm lộ dữ liệu nhạy cảm hay biến giả thuyết thành kết luận.

Trong **DEVOPS_INCIDENT_MANAGEMENT**, phối hợp vendor là một phần của điều phối sự cố: phát hiện và phân cấp ảnh hưởng, tổ chức Incident Command, điều tra song song, giảm thiểu an toàn, xác nhận khôi phục, truyền thông và đưa bài học vào postmortem/runbook. Vendor có thể sở hữu một thành phần quan trọng, nhưng **tổ chức sử dụng dịch vụ vẫn chịu trách nhiệm hiểu và quản lý tác động lên hành trình của chính mình**.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Phân biệt vai trò **Incident Commander, Technical Lead, Vendor Liaison, Service Owner, Communications và Scribe**.
2. Chuẩn bị evidence pack gồm incident ID, endpoint/method, account/tenant, region, thời gian, request IDs, metrics và tác động nghiệp vụ.
3. Liên kết **logical operation → attempt → trace/span → provider request reference → business outcome**.
4. Ghi timestamp có timezone, đồng bộ clock, cửa sổ quan sát, sample count và nguồn dữ liệu.
5. Phân biệt **facts, hypotheses, unknowns, impact và request for action** trong ticket.
6. Cung cấp log/trace đã lọc dữ liệu, tuân privacy, security, contract và quyền truy cập.
7. Mô tả mức độ ảnh hưởng bằng tỷ lệ, số lượng, cohort, vùng, thời gian và hậu quả dữ liệu.
8. Mở, phân cấp, theo dõi và escalation support case theo quy trình hợp đồng.
9. Phối hợp yêu cầu vendor điều tra/mitigate trong khi đội nội bộ tiếp tục ứng phó độc lập.
10. Xác minh mitigation bằng user outcome và data integrity, không chỉ status page hoặc câu trả lời “resolved”.
11. Bàn giao vendor case, bằng chứng, quyết định và tác vụ tồn giữa các ca trực.
12. Viết postmortem không đổ lỗi và cải tiến chất lượng hỗ trợ hai chiều.

## 1. Vì sao cần phối hợp vendor theo bằng chứng?

Một dependency bên ngoài có thể ảnh hưởng login, thanh toán, SMS/email, DNS, CDN, cloud control plane, identity, database hoặc event delivery. Khi sự cố xảy ra, hai bên thường có **phần quan sát khác nhau**:

- Consumer thấy hành trình người dùng, timeout, retry, queue và kết quả nghiệp vụ.
- Vendor thấy telemetry trong hạ tầng, account, endpoint, region, quota và các request đã đến hệ thống của họ.
- Network/Platform có thể thấy DNS, TLS, egress, routing và packet behavior.
- Business/Data owner biết trạng thái cuối của đơn hàng, giao dịch hoặc lịch hẹn.

Không bên nào có đủ dữ liệu để tự suy toàn bộ đường đi. Một ticket chung chung buộc vendor phải hỏi lại, làm chậm điều tra và dễ tạo tranh luận về trách nhiệm.

### 1.1. Bằng chứng giúp rút ngắn vòng hỏi đáp

Một support request tốt trả lời sớm:

1. **Cái gì bị ảnh hưởng?** API, method, sản phẩm, account, region, tenant.
2. **Khi nào?** Thời gian bắt đầu, cửa sổ xấu nhất, thời điểm hiện tại, timezone.
3. **Mức nào?** Count, rate, p95/p99, timeout, 429/5xx, affected operations.
4. **Request nào?** Provider request IDs đã được phép chia sẻ.
5. **Hành trình nào?** Người dùng không thể hoàn tất việc gì, dữ liệu nào đang pending/UNKNOWN.
6. **Đã kiểm tra gì?** DNS/connect/TLS/pool/upstream, release/config, các giả thuyết cạnh tranh.
7. **Cần vendor làm gì?** Xác nhận receipt, điều tra request IDs, kiểm tra quota/region, đề xuất mitigation và hẹn mốc cập nhật.

### 1.2. Ticket không thay Incident Command

Vendor ticket là **một kênh công việc**. Incident Commander vẫn cần:

- Quản lý severity và tác động tổng thể;
- Phân công người liên hệ vendor;
- Giữ timeline/decision log chung;
- Điều phối mitigation nội bộ;
- Cập nhật stakeholder và khách hàng;
- Xác nhận recovery bằng nguồn đo của tổ chức.

Không để mọi kỹ sư cùng gửi ticket riêng hoặc yêu cầu vendor đổi cấu hình trái ngược nhau.

## 2. Vai trò khi phối hợp với nhà cung cấp

| Vai trò | Trách nhiệm | Không nên làm thay |
| --- | --- | --- |
| **Incident Commander (IC)** | Severity, mục tiêu ứng phó, ưu tiên, escalation và nhịp cập nhật | Không tự suy root cause chỉ từ ticket |
| **Vendor Liaison** | Mở/duy trì case, gửi evidence, theo dõi support owner/ETA/checkpoint | Không tự chấp nhận thay đổi rủi ro kỹ thuật/nghiệp vụ |
| **Technical Lead** | Phân tích request path, log/trace, giả thuyết và phương án mitigation | Không để vendor case làm dừng điều tra nội bộ |
| **Service Owner / On-call** | User impact, SLI, affected cohorts, trạng thái dịch vụ | Không chỉ gửi ảnh dashboard thiếu định nghĩa |
| **Data/Business Owner** | Transaction state, consistency, financial/booking risk | Không kết luận giao dịch thất bại từ client timeout |
| **Security/Privacy** | Phạm vi dữ liệu được phép chia sẻ, redaction, kênh truyền | Không để bí mật/token vào ticket công khai |
| **Communications Lead** | Thông điệp nội bộ, khách hàng, đối tác | Không công bố giả thuyết thành sự thật |
| **Scribe** | Timeline, ticket ID, request IDs, quyết định và handoff | Không lưu dữ liệu nhạy cảm không cần thiết |

### 2.1. Một đầu mối, nhiều workstream

Vendor Liaison là **đầu mối trao đổi chính**, không có nghĩa chỉ một người được phân tích. Technical Lead có thể trao đổi trực tiếp trong bridge với vendor engineer khi Liaison/IC biết, nhưng mọi yêu cầu, câu trả lời, thay đổi và quyết định cần được ghi vào incident record chung.

### 2.2. Thẩm quyền và trách nhiệm

- Vendor có thể quyết định thay đổi hạ tầng do vendor quản lý.
- Tổ chức sử dụng dịch vụ quyết định thay đổi consumer, traffic, dữ liệu, fallback hoặc thông điệp khách hàng theo policy nội bộ.
- IC điều phối và escalation; không mặc nhiên có quyền chấp nhận rủi ro tài chính, bảo mật hay dữ liệu.
- Security/Legal/Procurement có thể cần tham gia khi yêu cầu chia sẻ dữ liệu, nghĩa vụ hợp đồng hoặc phạm vi hỗ trợ thay đổi.

## 3. Chuỗi bằng chứng từ người dùng tới vendor

Một lỗi có thể đi qua nhiều lớp trước khi tới nhà cung cấp:

~~~mermaid
flowchart LR
    U["User journey"] --> E["Edge / Gateway"]
    E --> S["Service"]
    S --> A["SDK / Adapter"]
    A --> N["DNS / Network / TLS"]
    N --> V["Vendor endpoint"]
    V --> R["Provider processing"]
    R --> B["Business outcome"]
    E -.-> L["Logs / metrics / traces"]
    S -.-> L
    A -.-> L
    N -.-> L
    V -.-> P["Provider request reference"]
    P -.-> L
    B -.-> D["Business ledger / state"]
~~~

Mỗi lớp có thể tạo một loại mã tham chiếu khác nhau:

- incident_id: định danh incident nội bộ;
- business_operation_id: định danh một ý định nghiệp vụ;
- request_id/correlation_id: định danh request xuyên các service;
- trace_id/span_id: định danh trace và một đoạn xử lý;
- provider_request_id: mã provider dùng tra cứu phía vendor;
- transaction_id/payment_reference: mã giao dịch nghiệp vụ;
- support_case_id: mã ticket/case do vendor cấp.

**Không coi các ID này là hoán đổi được.** trace_id nội bộ có thể không tồn tại trong hệ thống vendor; provider request ID có thể chỉ được trả ở header hoặc response body. Cần lưu mapping giữa các ID thay vì gửi một chuỗi không giải thích.

## 4. Facts, hypotheses, unknowns và yêu cầu hỗ trợ

Ticket nên tách bốn nhóm:

| Nhóm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Fact** | Điều đã quan sát và có nguồn | 37 request của endpoint X trả 504 tại gateway trong cửa sổ đã nêu |
| **Hypothesis** | Giải thích đang được kiểm tra | Có thể provider response chậm ở region A |
| **Unknown** | Chưa có đủ dữ liệu | Chưa biết request đã được provider commit hay chưa |
| **Request** | Hành động cần vendor hỗ trợ | Tra provider reference IDs và xác nhận receive/process status |

### 4.1. Viết mức độ chắc chắn

Nên dùng:

- **Confirmed:** Có nguồn trực tiếp và định nghĩa rõ.
- **Observed:** Đã thấy trong telemetry, chưa chứng minh nguyên nhân.
- **Consistent with:** Dữ liệu phù hợp một giả thuyết nhưng chưa loại trừ giả thuyết khác.
- **Not observed:** Không thấy trong nguồn/đường đo cụ thể, không đồng nghĩa không xảy ra.
- **Unknown / not verified:** Chưa có khả năng xác nhận.

Tránh viết “vendor đã gây outage” khi bằng chứng mới chỉ là client timeout. Viết “client ghi nhận response timeout sau khi gửi request; chúng tôi cần vendor xác nhận request có được nhận/xử lý không” sẽ chính xác hơn và mở ra phép kiểm tra cụ thể.

### 4.2. Một nhận định cần có nguồn và phạm vi

Mỗi claim quan trọng nên kèm:

**claim → source → time window → scope → sample/count → limitation**.

Ví dụ: “p99 authorize tăng” cần nêu metric được đo ở đâu (client adapter hay provider), endpoint/method, region/account, cửa sổ, sample count và cách xử lý timeout/sampling. Không chỉ chụp một biểu đồ rồi gửi mà không giải thích.

## 5. Evidence pack tối thiểu

Một gói bằng chứng tốt có thể chia thành các nhóm sau:

| Nhóm | Nội dung | Mục đích |
| --- | --- | --- |
| **Incident identity** | Internal incident ID, severity, service owner, Vendor Liaison | Liên kết các kênh |
| **Vendor scope** | Product/API, endpoint/method, account/tenant, region, environment | Tìm đúng hệ thống vendor |
| **Time** | First observed, last observed, windows, timezone, clock source | Khoanh vùng telemetry |
| **Impact** | Journey, eligible operations, failed/slow/pending, customer scope | Ưu tiên theo hậu quả |
| **Identifiers** | Provider request IDs, correlation IDs, trace refs, transaction refs đã lọc | Tra cứu request cụ thể |
| **Latency/errors** | p50/p95/p99, histogram/threshold, 429/5xx/timeouts, sample count | Mô tả dạng suy giảm |
| **Client path** | DNS/connect/TLS/pool/queue/upstream timing, SDK/config version | Phân biệt local và upstream |
| **Data safety** | UNKNOWN, duplicate risk, callback/backlog, reconciliation owner | Ngăn side effects |
| **Changes** | Release/config/secret/cert/routing changes gần thời điểm | Tìm thay đổi tương quan |
| **Tests** | Synthetic/canary, region comparison, reproduction steps | Kiểm tra giả thuyết |
| **Actions requested** | Câu hỏi và việc cần vendor thực hiện | Tránh ticket chỉ kể triệu chứng |

### 5.1. Tách evidence chính và phụ lục

Phần đầu ticket nên có **tóm tắt một trang**: impact, time, scope, top metrics, request IDs đại diện và các câu hỏi. Log/trace dài, CSV, hình biểu đồ và bảng request references nằm trong phụ lục qua kênh được duyệt. Vendor support cần tìm thấy tín hiệu chính trong vài phút, không phải đọc hàng nghìn dòng log để hiểu incident.

### 5.2. Không gửi mọi dữ liệu mình có

Chỉ gửi dữ liệu **cần thiết để vendor xác minh**. Nhiều log hơn không tự động tốt hơn; dữ liệu dư thừa có thể lộ PII, secret, payload thanh toán hoặc làm support khó tìm request có giá trị.

## 6. Request ID và correlation ID

### 6.1. ID nào do ai tạo?

| ID | Thường do ai tạo? | Phạm vi |
| --- | --- | --- |
| Internal incident ID | Incident tooling / tổ chức | Một sự cố |
| Business operation ID | Hệ thống nghiệp vụ | Một ý định |
| Client request/correlation ID | Gateway/service/client | Một request hoặc chuỗi request theo contract |
| Trace ID | Tracing instrumentation | Một distributed trace |
| Span ID | Tracing instrumentation | Một span trong trace |
| Provider request ID | Vendor/provider | Một request họ nhận diện |
| Transaction/reference ID | Vendor hoặc business ledger | Một giao dịch |
| Support case/ticket ID | Vendor support | Một yêu cầu hỗ trợ |

### 6.2. Thu thập provider reference

Tùy contract, provider reference có thể nằm trong:

- HTTP response header;
- JSON response body;
- Webhook event;
- Portal/API tra cứu giao dịch;
- Response từ gateway/proxy của vendor.

Ghi rõ **tên trường, nguồn, thời điểm và quan hệ với internal operation ID**. Nếu request timeout trước khi nhận response, có thể không có provider reference; ghi NOT_RECEIVED hoặc UNKNOWN, không tự tạo ID giả.

### 6.3. Không thay ID bằng thông tin cá nhân

Không gửi email, số điện thoại, tên người dùng, số thẻ, bearer token hoặc toàn bộ payload chỉ để vendor tìm request. Hỏi vendor **trường reference tối thiểu nào đủ tra cứu**; ưu tiên opaque reference và secure channel.

### 6.4. Bảng mapping mẫu

| Internal operation | Attempt | Internal trace | Provider reference | Outcome |
| --- | --- | --- | --- | --- |
| op-7f2a | 1 | trace-a91 | req-v-102 | 504 at gateway; provider state unknown |
| op-7f2a | 2 | trace-b14 | req-v-118 | 200 / authorized |
| op-91c0 | 1 | trace-c77 | Not received | Connect timeout before send, per client evidence |

Các ID trong bảng là **giả định minh họa**, không phải mã thật. Khi gửi vendor, dùng ID thực được phép chia sẻ và lưu mapping đầy đủ trong incident record có phân quyền.

## 7. Timestamp, timezone và cửa sổ quan sát

Timestamp sai hoặc thiếu timezone có thể khiến vendor tìm nhầm log, đặc biệt khi nhiều hệ thống dùng UTC, local time hoặc timestamp từ client.

### 7.1. Cách ghi thời gian

Ưu tiên ISO 8601 kèm offset hoặc UTC rõ ràng, ví dụ:

~~~text
2026-12-01T03:14:25.482Z
2026-12-01T10:14:25.482+07:00
~~~

Hai dòng trên biểu diễn cùng một thời điểm theo UTC và UTC+07:00. Trong ticket, ghi **timezone và độ chính xác**; không gửi 10:14 mà không nói múi giờ/ngày.

### 7.2. Cần nhiều mốc

- **First observed:** Thời điểm đầu tiên có bằng chứng suy giảm.
- **Last observed:** Thời điểm gần nhất có bằng chứng.
- **Peak window:** Khoảng xấu nhất hoặc có nhiều request references.
- **Change window:** Thời điểm deploy/config/rotation gần incident.
- **Recovery window:** Khi tín hiệu bắt đầu cải thiện và khi user journey xác nhận.
- **Sample interval:** Cửa sổ aggregation của metrics.

### 7.3. Đồng bộ clock

Client, gateway, container, host và vendor có thể lệch clock. Ghi nguồn timestamp (application, proxy, browser, provider portal), độ chính xác nếu biết, và clock synchronization health. Khi so sánh hai log, cần tính clock skew. **Không kết luận thứ tự nhân quả từ hai timestamp gần nhau nếu clock chưa được kiểm tra.**

### 7.4. Khoảng thời gian nên đủ hẹp nhưng có ngữ cảnh

Gửi peak window để vendor truy vấn request nhanh, kèm baseline trước đó và thời gian sau đó để thấy thay đổi. Một khoảng “từ sáng đến giờ” quá rộng; một timestamp đơn lẻ có thể quá hẹp. Dùng request IDs đại diện để thu hẹp khi cần.

## 8. Xác định đúng vendor scope

Một nhà cung cấp có thể có nhiều sản phẩm, endpoint, region, tenant, account, API version và service tier. “API của vendor lỗi” chưa đủ để route tới đội đúng.

| Trường | Ví dụ mô tả | Lưu ý |
| --- | --- | --- |
| Product/service | Payment authorization API | Tên sản phẩm theo hợp đồng/portal |
| Environment | Production / sandbox | Không trộn test với production |
| API version | v2 / specific contract version | Version header/path |
| Endpoint/method | POST /authorizations | Che thông tin host nội bộ nếu không cần |
| Account/merchant/tenant | Account alias hoặc ID được phép chia sẻ | Không gửi secret/key |
| Region/zone/POP | Region/POP có tác động | Dùng tên region chính xác |
| Operation type | authorize, capture, refund, query | Các operation có SLA/semantics khác nhau |
| Client/SDK version | Adapter build/config version | Giúp phát hiện regression |
| Network egress | NAT/source region hoặc egress identity | Chia sẻ theo policy và mức cần thiết |

### 8.1. Một account có thể dùng chung quota

Nếu nhiều service/tenant dùng cùng merchant account hoặc API key, vendor có thể áp rate limit ở account scope. Cần ghi **scope đã xác minh hoặc đang nghi ngờ**, và hỏi vendor xác nhận. Không gửi key bí mật để chứng minh account.

### 8.2. Phân biệt vùng người dùng và vùng provider

Người dùng ở region A không nhất thiết request được xử lý tại provider region A. Ghi riêng **client origin, egress region, provider endpoint/region/POP** nếu quan sát được. Nếu không biết, ghi UNKNOWN thay vì suy từ địa chỉ IP hoặc hostname.

## 9. Đo latency và lỗi ở đúng pha

Vendor cần biết request chậm **trước khi tới họ, trong xử lý của họ hay khi response quay lại**.

### 9.1. Phân rã thời gian

~~~mermaid
flowchart LR
    A["Logical operation"] --> B["Pool / queue wait"]
    B --> C["DNS"]
    C --> D["Connect / TLS"]
    D --> E["Request upload"]
    E --> F["Provider processing"]
    F --> G["Response transfer"]
    G --> H["Local persistence"]
    H --> I["Business outcome"]
~~~

Sơ đồ là một đường tuần tự đơn giản. Trong trace thật, connection có thể được reuse, pha có thể chồng lấn và một số bước chạy song song. Chỉ cộng duration khi span boundaries không chồng lấn và cùng đo một operation.

### 9.2. Các số đo nên có

| Metric | Đo ở đâu | Ý nghĩa |
| --- | --- | --- |
| Pool acquisition wait | Client/adapter | Chờ tài nguyên nội bộ trước request |
| DNS duration | Resolver/client | Phân giải hostname |
| Connect/TLS duration | Client/network | Thiết lập transport |
| Time to first byte (TTFB) | Client | Thời gian tới byte đầu tiên, gồm nhiều pha |
| Upstream service duration | Vendor nếu cung cấp | Thời gian vendor xử lý theo định nghĩa họ |
| Total client duration | Client | Tổng thời gian quan sát được |
| Business completion time | Application/data | Khi kết quả nghiệp vụ được xác nhận |
| Queue age | Broker/consumer | Tuổi công việc chưa hoàn tất |

**Client total duration không đồng nghĩa provider processing time.** Cần hỏi vendor định nghĩa metric của họ bắt đầu/kết thúc ở đâu, có loại queue/network/edge time nào không.

### 9.3. Percentiles phải kèm mẫu và cửa sổ

Ghi p50/p95/p99, histogram bucket/threshold, sample count, aggregation window và cohort. Không cộng p99 của các hop; không lấy trung bình p99 các region để suy p99 tổng. Khi volume thấp, nêu giới hạn thống kê và bổ sung request examples/synthetic đã duyệt.

### 9.4. Timeout và error origin

Phân biệt:

- Client tự hết deadline;
- Gateway/proxy trả 504;
- Provider trả response 504;
- Load balancer reset;
- DNS/connect/TLS thất bại trước send;
- Request đã gửi nhưng response không quan sát được.

Ghi **status source/origin** nếu xác định được. 504 trong access log client không tự chứng minh backend provider đã trả 504.

## 10. Đo tác động bằng hành trình nghiệp vụ

Vendor có thể thấy API uptime cao, nhưng tổ chức vẫn chịu ảnh hưởng nếu request chậm quá deadline hoặc kết quả cuối chưa ghi vào hệ thống.

### 10.1. Từ API tới user outcome

Ví dụ payment:

1. Người dùng bấm thanh toán.
2. Checkout tạo logical operation.
3. Adapter gửi authorize request.
4. Provider có thể chấp thuận/decline/pending.
5. Hệ thống ghi payment/order state.
6. Người dùng thấy kết quả và nhận hướng dẫn phù hợp.

Một API trả 200 ở bước 4 chưa chắc bước 5/6 hoàn tất. Ngược lại, client timeout ở bước 3/4 chưa chứng minh provider chưa commit.

### 10.2. Mô tả impact định lượng

Nên ghi:

- Số **logical operations** hợp lệ trong cửa sổ;
- Số và tỷ lệ hoàn tất đúng hạn;
- Số timeout/slow/pending/UNKNOWN/duplicate;
- p50/p95/p99 và số mẫu;
- Affected tenants/regions/methods/operation types;
- Baseline tương đương trước incident;
- Số khách hàng hoặc giao dịch ước tính, phương pháp tính;
- Tác động về tiền, dữ liệu, quyền, lịch hoặc nghĩa vụ khách hàng.

Không lấy attempts làm số khách. Không ước tính doanh thu mất bằng cách nhân toàn bộ timeout với giá trị trung bình đơn hàng mà không xét retry, completion muộn và traffic mix.

### 10.3. Mẫu mô tả impact ngắn

~~~text
Observed impact (internal measurement):
- Journey: prepaid checkout authorization
- Window: 2026-12-01T03:00:00Z to 2026-12-01T03:15:00Z
- Eligible logical operations: 8,420
- Timely valid completions: 6,930 (82.3%); baseline 98.7%
- Gateway timeouts: 740; pending/unknown outcomes: 126
- Provider request references available: 510
- Scope: production, region-a egress, prepaid card method
- Not included: COD checkout and subscription renewals
- Data risk: no duplicate confirmed at this checkpoint; reconciliation ongoing
~~~

Số liệu trên **chỉ minh họa**. Khi dùng thật, phải tính từ nguồn được xác minh, định nghĩa denominator, timezone và cohort rõ ràng.

## 11. Log, trace và dữ liệu nhạy cảm

Vendor thường cần đủ ngữ cảnh để tìm request, nhưng log có thể chứa thông tin cá nhân, bí mật xác thực, dữ liệu thanh toán hoặc payload nghiệp vụ. Trước khi gửi, xác định **dữ liệu nào thật sự cần thiết**, ai được phép xem và kênh nào được phê duyệt.

### 11.1. Những trường cần rà soát

| Loại dữ liệu | Cách xử lý trước khi chia sẻ |
| --- | --- |
| Bearer token, API key, client secret, private key | Không gửi; loại bỏ hoàn toàn, không chỉ che một phần |
| Cookie/session ID | Loại bỏ hoặc thay bằng reference an toàn |
| Số thẻ, CVV, account credential | Không gửi qua ticket; dùng provider reference đã được phép |
| Email, số điện thoại, tên, địa chỉ | Mask/pseudonymize nếu không cần cho điều tra |
| Nội dung message/payload | Chỉ gửi trường tối thiểu đã duyệt; loại bỏ PII |
| Internal hostname/IP/topology | Chia sẻ khi thực sự cần và đúng phạm vi |
| Database query/record | Loại bỏ giá trị nhạy cảm; dùng query fingerprint/sample đã duyệt |
| Trace baggage/custom attributes | Kiểm tra có vô tình mang token, user ID hoặc payload không |
| Screenshot | Kiểm tra tab, URL, tooltip, clipboard, notification và dữ liệu ngoài vùng lỗi |

### 11.2. Redaction phải giữ được giá trị chẩn đoán

Redaction tốt thay giá trị nhạy cảm bằng placeholder ổn định theo từng mẫu, ví dụ CUSTOMER_A hoặc TOKEN_REDACTED, để vendor hiểu các trường có liên quan mà không biết giá trị thật. Nếu cần liên kết cùng một đối tượng qua nhiều log, dùng **pseudonymous reference** được tạo theo chính sách nội bộ; không tự băm PII bằng thuật toán yếu rồi gửi.

### 11.3. Kiểm tra trước khi upload

1. Tìm secrets bằng scanner/secret detection đã được tổ chức chấp thuận.
2. Xem thủ công các trường nhạy cảm và file đính kèm.
3. Xác minh recipient, support portal, case visibility và quyền truy cập.
4. Kiểm tra retention, data residency và kênh truyền theo hợp đồng.
5. Ghi ai đã duyệt, phiên bản evidence pack và thời điểm chia sẻ.
6. Nếu phát hiện đã lộ secret, xử lý như một security event theo policy; không chỉ xóa comment rồi coi như xong.

### 11.4. Ticket công khai và ticket riêng tư

Một vendor có thể có **public community forum, standard support portal và secure support case** với quyền truy cập khác nhau. Không đăng provider request IDs, account details, trace/log hoặc dữ liệu khách hàng vào diễn đàn công khai. Nếu chưa biết mức bảo mật của case, hỏi vendor trước khi đính kèm dữ liệu chi tiết.

## 12. Kênh truyền và kiểm soát phụ lục

| Kênh | Khi phù hợp | Cần kiểm tra |
| --- | --- | --- |
| Support portal đã xác thực | Ticket và attachment theo hợp đồng | Case visibility, MFA, authorized contacts |
| Secure file transfer do vendor chỉ định | Log/trace lớn hoặc nhạy cảm đã duyệt | Expiry, access list, encryption, download audit |
| Encrypted email theo policy | Trao đổi hạn chế khi portal không sẵn sàng | Recipient verification, key handling, retention |
| Incident bridge có xác thực | Điều phối thời gian thực | Không chia sẻ secret qua chat/recording |
| Public status/community page | Thông tin công khai, không nhạy cảm | Không đưa evidence riêng vào đó |

**Không dùng link chia sẻ mở công khai** chỉ để gửi log nhanh. Nếu vendor yêu cầu upload ngoài portal quen thuộc, xác minh kênh và người nhận qua contact/contract đã biết. Cảnh giác với yêu cầu cung cấp credential, MFA code hoặc full production payload qua email/chat.

## 13. Tạo bản tái hiện an toàn

Vendor có thể cần tái hiện lỗi để phân biệt regression, quota, endpoint và region. Tái hiện phải có **phạm vi, dữ liệu, tải và side effects được kiểm soát**.

### 13.1. Reproduction recipe nên ghi

- Environment: production observation hay sandbox reproduction;
- Endpoint/method/API version và operation type;
- Client/SDK/build/config version;
- Region/egress path và account alias được phép;
- Request shape đã loại dữ liệu nhạy cảm;
- Thời điểm/cửa sổ và số lần thử;
- Expected result và observed result;
- Correlation/provider references nếu có;
- Điều kiện dừng, giới hạn tải và người giám sát.

### 13.2. Không tái hiện bằng cách gây tải thêm trong incident

Không chạy load test, replay hàng loạt payment, gửi SMS thật, xóa dữ liệu hoặc làm hỏng DNS production để chứng minh lỗi khi chưa có phê duyệt. Nếu cần probe, dùng **synthetic/read-only request** có giới hạn, account test hoặc sandbox theo contract; ghi rõ probe có đi qua cùng đường xử lý với user traffic không.

### 13.3. Reproduction không thành công không bác bỏ incident

Vendor có thể không tái hiện được vì sự cố chỉ xảy ra theo account, POP, tenant, time window hoặc traffic peak. Ghi điều kiện đã thử và khác biệt với production. “Không tái hiện” là một kết quả có phạm vi, không phải bằng chứng rằng tác động chưa xảy ra.

## 14. Cấu trúc một support case tốt

Ticket nên được viết để support engineer có thể **route, tìm request, hiểu impact và biết cần phản hồi gì**.

### 14.1. Tiêu đề

Mẫu:

**[PROD][SEV-2][Payment Authorization][region-a/account-alias] Elevated latency and gateway timeouts since 03:00 UTC**

Tiêu đề có thể gồm environment, severity nội bộ, sản phẩm/operation, scope và symptom. Không đưa PII, secret hoặc kết luận root cause chưa xác minh vào subject.

### 14.2. Phần mở đầu

Trong 3–5 câu, nêu:

1. Dịch vụ/hành trình bị ảnh hưởng;
2. Thời điểm và vùng/account/endpoint;
3. Mức ảnh hưởng và trạng thái hiện tại;
4. Request IDs tiêu biểu;
5. Hành động cụ thể cần vendor làm.

### 14.3. Phần chi tiết

1. Environment, product, API version, method;
2. Time window, timezone, clock source;
3. Baseline vs current metrics, sample count;
4. Error/status origin và phase timings;
5. Provider request references, correlation mapping;
6. Customer/business impact, pending/UNKNOWN;
7. Client version, release/config changes;
8. Tests/hypotheses và kết quả;
9. Các bước nội bộ đã làm;
10. Câu hỏi và yêu cầu hỗ trợ cụ thể;
11. Người liên hệ và nhịp cập nhật;
12. Phụ lục được duyệt, kênh secure.

## 15. Severity và priority của support case

Severity nội bộ và priority support của vendor **không nhất thiết giống nhau**. Mỗi bên có định nghĩa, hợp đồng, giờ hỗ trợ và điều kiện riêng.

### 15.1. Severity nội bộ

Tổ chức đánh giá dựa trên:

- Hành trình thiết yếu có bị chặn hay không;
- Số lượng/tỷ lệ người dùng và tenant;
- Tác động tài chính, dữ liệu, bảo mật, an toàn hoặc tuân thủ;
- Tốc độ lan rộng, khả năng tự phục hồi và phương án giảm thiểu;
- Rủi ro giao dịch UNKNOWN, duplicate hoặc backlog quá hạn.

### 15.2. Vendor support priority

Vendor có thể yêu cầu:

- Product/service đang dùng và service tier;
- Production hay sandbox;
- Scope và customer impact;
- Mức suy giảm hoặc outage theo định nghĩa hợp đồng;
- Workaround có sẵn hay không;
- Contact được ủy quyền và số điện thoại bridge nếu điều khoản yêu cầu.

Không tự chọn mức hỗ trợ cao nhất chỉ để được trả lời nhanh nếu điều kiện hợp đồng không đáp ứng. Cung cấp bằng chứng để vendor phân loại đúng, và **escalate qua account/support manager** nếu impact thực tế không được phản ánh.

### 15.3. Mô tả impact không phóng đại

Thay vì “all customers cannot pay”, viết:

“Trong cửa sổ 15 phút, 17,7% logical prepaid checkout operations ở region A không hoàn tất đúng hạn; COD và subscription renewal chưa nằm trong phạm vi quan sát. Có 126 operation đang UNKNOWN cần kiểm tra trạng thái provider.”

Con số là ví dụ; cách viết giúp support hiểu phạm vi mà không gán outage toàn bộ dịch vụ.

## 16. Support entitlement, SLA và support response target

SLA, SLO nội bộ, support response target và thời gian khôi phục là các khái niệm khác nhau.

| Khái niệm | Thường mô tả | Không nên suy ra |
| --- | --- | --- |
| **Service SLA** | Cam kết dịch vụ theo hợp đồng và điều kiện đo | Mọi incident đều được bồi thường |
| **Support response target** | Thời gian vendor phản hồi ban đầu theo tier/priority | Thời gian sửa xong |
| **Support coverage** | Giờ/ngày/kênh hỗ trợ và phạm vi được mua | Mọi contact đều được xử lý 24/7 |
| **SLO nội bộ** | Mục tiêu trải nghiệm của consumer | Vendor đã đồng ý mục tiêu đó |
| **RTO/RPO** | Mục tiêu phục hồi/thất thoát dữ liệu theo thiết kế/contract | Đã đạt trong incident hiện tại |
| **Incident ETA** | Ước tính tình hình nếu vendor cung cấp | Cam kết chắc chắn nếu chưa xác nhận |

### 16.1. Biết rõ support tier trước incident

Runbook nên có contact/portal, service plan, account ID được phép chia sẻ, priority definitions, after-hours route, escalation manager và renewal/entitlement status. Thông tin phải được chủ hợp đồng/Procurement kiểm tra định kỳ; không tự suy từ việc có portal login rằng tổ chức được hỗ trợ mọi lúc.

### 16.2. Nếu support target bị trễ

Vendor Liaison ghi thời điểm mở case, thời điểm xác nhận, phản hồi cuối, checkpoint đã hẹn và các lần escalation. Nếu quá target theo hợp đồng, yêu cầu **case escalation/manager review** với impact hiện tại và các request refs; đồng thời IC tiếp tục mitigation nội bộ. Không để việc đòi SLA credit làm chậm khôi phục.

### 16.3. SLA credit là công việc hậu kỳ

Việc xác định service credit/contract breach có thể cần báo cáo sau incident, bằng chứng và quy trình Procurement/Legal. Không trộn đàm phán bồi thường vào bridge kỹ thuật đang cần khôi phục, trừ khi điều khoản yêu cầu thông báo ngay để bảo toàn quyền.

## 17. Status page và thông báo vendor

Status page hữu ích để biết vendor công bố sự cố, nhưng có giới hạn:

- Có thể chỉ tổng hợp theo sản phẩm lớn, không theo account/endpoint/region cụ thể;
- Có thể cập nhật chậm hơn thời điểm khách hàng bắt đầu bị ảnh hưởng;
- Có thể hiển thị availability trong khi latency hoặc một API method suy giảm;
- Có thể chưa công bố sự cố đang điều tra;
- Có thể dùng định nghĩa “available” khác với user-facing success của tổ chức.

### 17.1. Cách dùng đúng

1. Ghi timestamp và component/status đang hiển thị.
2. Đối chiếu với account, endpoint, region và user impact.
3. Lưu snapshot/reference theo policy, không coi ảnh chụp là root cause.
4. Hỏi support xác nhận liệu component status có bao gồm scope cụ thể của mình.
5. Tiếp tục gửi evidence nếu status page xanh nhưng request thực tế chậm.

### 17.2. Vendor báo “mitigated”

Hỏi:

- Mitigation áp dụng cho component, region, account hay API method nào?
- Bắt đầu lúc nào và có cần thay đổi client không?
- Còn backlog/callback/reconciliation nào phía vendor không?
- Có giới hạn quota/rate/behavior tạm thời không?
- Có cần theo dõi hoặc tránh thao tác nào?
- Khi nào có post-incident report/root cause update?

Không tự coi thông báo mitigated là bằng chứng user journey đã hồi phục.

## 18. Hỏi vendor theo cách có thể hành động

Một câu hỏi tốt yêu cầu **một kiểm tra hoặc quyết định cụ thể**, có scope và dữ liệu tham chiếu.

| Câu hỏi mơ hồ | Yêu cầu có thể hành động |
| --- | --- |
| “API có vấn đề không?” | “Vui lòng tra 12 provider request IDs trong cửa sổ 03:00–03:05 UTC, endpoint authorize, account alias X, region Y; cho biết request có tới service processing và trạng thái cuối.” |
| “Sao chậm vậy?” | “Vui lòng xác nhận p95/p99 server-side processing time của endpoint authorize trong region Y và account X, kèm aggregation window và metric definition.” |
| “Có bị rate limit không?” | “Vui lòng xác nhận 429 scope theo account, key, endpoint hay region; quota hiện hành và Retry-After semantics cho account alias X.” |
| “Khi nào sửa xong?” | “Vui lòng cung cấp trạng thái điều tra, mitigation đang thực hiện, phạm vi còn ảnh hưởng và thời điểm cập nhật tiếp theo; nếu chưa có ETA, xin xác nhận checkpoint.” |
| “Chúng tôi nên làm gì?” | “Có client-side action hoặc traffic restriction nào vendor khuyến nghị cho operation type X? Nêu rủi ro và điều kiện hoàn tác.” |

### 18.1. Đặt câu hỏi theo thứ tự

- **Request receipt:** Vendor có thấy request ID không?
- **Processing:** Request đã vào service/queue nào?
- **Outcome:** Có commit/decline/throttling/error cuối?
- **Scope:** Account/region/endpoint nào bị ảnh hưởng?
- **Cause/hypothesis:** Có change/event/quota nào tương quan?
- **Mitigation:** Vendor đã làm hoặc khuyến nghị gì?
- **Recovery:** Phạm vi nào đã ổn định, còn backlog nào?
- **Next checkpoint:** Ai cập nhật và vào thời điểm nào?

### 18.2. Không hỏi ETA như câu hỏi duy nhất

ETA thường chưa sẵn có trong giai đoạn đầu. Một câu trả lời hữu ích hơn là **trạng thái điều tra, hành động tiếp theo, phạm vi chưa rõ và thời điểm cập nhật kế tiếp**. IC cần mốc để điều phối ngay cả khi chưa có thời gian khôi phục dự kiến.

## 19. Làm việc song song: vendor điều tra, đội nội bộ tiếp tục ứng phó

~~~mermaid
flowchart TD
    I["Incident detected"] --> IC["IC sets impact, owner, cadence"]
    IC --> V["Vendor Liaison opens support case"]
    IC --> T["Internal Technical Lead investigates client path"]
    IC --> D["Data/Business owner checks pending outcomes"]
    V --> E["Evidence pack and provider references"]
    E --> S["Vendor support/engineering investigation"]
    T --> H["Internal hypotheses and safe mitigation"]
    D --> R["Reconciliation / customer risk"]
    S --> U["Vendor findings / mitigation"]
    H --> C["IC coordinates decisions"]
    R --> C
    U --> C
    C --> X["Verify user outcome and data integrity"]
~~~

Vendor phản hồi chậm không có nghĩa đội nội bộ phải chờ. Trong lúc chờ, có thể kiểm tra:

- DNS, TLS, egress, pool, client SDK/config;
- Thay đổi release/secret/certificate gần thời điểm;
- Retry, deadline, queue, concurrency và circuit;
- Business ledger, pending transactions và callback;
- Synthetic/read-only probe an toàn ở scope phù hợp.

### 19.1. Tránh hai nhóm điều tra tách rời

Vendor Liaison phải đưa câu hỏi/response vào incident bridge. Technical Lead cần cung cấp evidence bổ sung đúng format vendor cần. Nếu vendor đưa workaround, IC/owner đánh giá trước khi thực hiện; không copy cấu hình production từ email support mà bỏ qua kiểm soát thay đổi nội bộ.

### 19.2. Khi vendor yêu cầu thay đổi

Xác nhận:

1. Ai yêu cầu, vai trò và case reference;
2. Thành phần/account/region bị thay đổi;
3. Phạm vi và thời hạn;
4. Tác dụng phụ, data/security implications;
5. Cách rollback và cách xác minh;
6. Có cần internal approval không.

Vendor support có thể đưa khuyến nghị kỹ thuật; **quyền phê duyệt thay đổi hệ thống của tổ chức vẫn theo policy nội bộ**.

## 20. Nhịp cập nhật và quản lý support case

Một incident lớn cần nhịp cập nhật rõ, ngay cả khi vendor chưa có kết quả.

| Trạng thái case | Vendor Liaison cần làm |
| --- | --- |
| Draft | Kiểm tra evidence, redaction, scope và người nhận |
| Submitted | Ghi case ID, thời điểm, priority và channel |
| Acknowledged | Ghi support owner, initial response và câu hỏi bổ sung |
| Investigating | Gửi evidence bổ sung có phiên bản, theo dõi checkpoint |
| Escalated | Ghi lý do, người nhận escalation và phản hồi |
| Mitigation proposed | Chuyển IC/Technical/Data/Security owner đánh giá |
| Mitigated | Kiểm chứng phạm vi và tác dụng phụ |
| Monitoring | Tiếp tục theo dõi request IDs, SLI, backlog |
| Resolved/closed | Lưu kết quả, timeline, follow-up report và action items |

### 20.1. Một case, nhiều cập nhật có phiên bản

Không tạo ticket mới cho mỗi lần số liệu thay đổi nếu vendor có thể cập nhật cùng case. Dùng comment/update có timestamp, nêu **delta so với lần trước**: số liệu nào tăng/giảm, request IDs mới, cohort nào mới xuất hiện, câu hỏi nào đã được trả lời. Đính kèm evidence version có tên và thời điểm rõ.

### 20.2. Không để ticket tự đóng làm mất incident

Vendor portal có thể tự đóng case sau một thời gian không phản hồi. Vendor Liaison cần ghi trạng thái và yêu cầu reopen/escalate nếu user impact còn. Ngược lại, case đã resolved không có nghĩa incident nội bộ được đóng nếu còn pending data/backlog hoặc customer communication.

## 21. Escalation khi phản hồi chưa đáp ứng nhu cầu incident

Escalation là chuyển yêu cầu tới **mức hỗ trợ có thẩm quyền hoặc chuyên môn cao hơn**, không phải gửi cùng một câu phàn nàn cho nhiều địa chỉ.

### 21.1. Các tuyến escalation thường gặp

| Tuyến | Khi cần | Bằng chứng mang theo |
| --- | --- | --- |
| Frontline support | Tiếp nhận case, xác nhận request references, thu thập scope | Case ID, endpoint, time window, request IDs |
| Technical support / product specialist | Cần phân tích log, quota, API behavior hoặc region | Trace mapping, phase timing, error samples |
| Incident manager / duty manager | Tác động lớn, cần điều phối nhiều đội vendor | Business impact, severity, timeline, open questions |
| Engineering/on-call của vendor | Có dấu hiệu lỗi sản phẩm/hạ tầng cần kỹ sư xử lý | Repro/evidence đã lọc, exact references, scope |
| Account/support manager | Support target trễ, priority không phản ánh impact, cần điều phối hợp đồng | Case history, entitlement, impact update |
| Security/privacy contact | Có dấu hiệu lộ dữ liệu, credential hoặc security incident | Evidence bảo mật qua kênh được chỉ định |

Tên tuyến và quyền truy cập phụ thuộc từng hợp đồng. Runbook phải dùng **contact chính thức đã xác minh**, không suy đoán email hay số điện thoại.

### 21.2. Khi nào escalation?

- Support chưa xác nhận nhận case trong thời hạn theo support tier;
- Case được route sai product/region và chưa có owner;
- Câu trả lời chung chung không giải quyết câu hỏi có request IDs;
- Incident impact tăng, xuất hiện data/security/financial risk;
- Vendor cần phối hợp nhiều đội hoặc cần mitigation có quyền cao;
- Đã có workaround nhưng tác dụng phụ hoặc giới hạn chưa rõ;
- Vendor nói resolved nhưng bằng chứng phía consumer vẫn cho thấy suy giảm.

### 21.3. Escalation message nên ngắn và có delta

Nêu **case ID, current impact, change since last update, unanswered questions, action requested, support target/checkpoint và contact bridge**. Không gửi lại toàn bộ ticket không giải thích; trỏ tới evidence version đã cập nhật.

### 21.4. Escalation không phải đe dọa

Giữ ngôn ngữ chuyên nghiệp, chính xác và hướng hành động. Có thể ghi “tác động đã mở rộng sang hai region và tỷ lệ giao dịch đúng hạn tiếp tục giảm; đề nghị chuyển case tới incident manager/engineering on-call theo support plan”. Tránh quy kết cá nhân hoặc dùng lời đe dọa không giúp điều tra.

## 22. Tổ chức incident bridge với vendor

Một bridge chung hữu ích khi cần đồng bộ nhiều chuyên gia. Trước khi mời, thống nhất **mục tiêu, người tham gia, kênh, bảo mật và cách ghi quyết định**.

### 22.1. Agenda gọn

1. IC nội bộ nêu incident ID, severity và user impact.
2. Vendor Liaison nêu support case ID, priority và support owner.
3. Technical Lead tóm tắt evidence và giả thuyết, phân biệt facts/unknowns.
4. Vendor engineer xác nhận request IDs/scope họ tra được.
5. Hai bên thống nhất các phép kiểm tra song song và owner.
6. Đánh giá mitigation, tác dụng phụ và quyền phê duyệt.
7. Chốt checkpoint, người cập nhật và next update time.

### 22.2. Vai trò trên bridge

- Một IC nội bộ giữ **incident command**;
- Một vendor incident lead/technical owner điều phối phía vendor;
- Technical SMEs trao đổi trực tiếp về evidence;
- Vendor Liaison giữ case/timeline;
- Scribe ghi decisions/actions;
- Communications không tự công bố kết luận khi chưa được duyệt.

### 22.3. Quy tắc chia sẻ

Không mặc định bridge được phép ghi âm hoặc lưu toàn bộ transcript. Trước khi chia sẻ log/screenshot/trace, kiểm tra chính sách và người tham gia. Nếu cần gửi dữ liệu nhạy cảm, dùng secure portal theo contract, không paste vào chat bridge. Ghi lại **ai đã nhận loại evidence nào** khi policy yêu cầu.

### 22.4. Khi vendor không thể tham gia bridge

Tiếp tục dùng case update có timestamp và câu hỏi rõ. Chỉ định checkpoint và phương án nội bộ. Không giữ toàn bộ đội chờ một cuộc gọi; IC quyết định nhịp ứng phó dựa trên impact.

## 23. Yêu cầu vendor điều tra: chuyển câu hỏi thành phép kiểm tra

Một yêu cầu tốt không chỉ nói “investigate”. Nó chỉ rõ **dữ liệu cần tra, phạm vi và kết quả cần trả**.

| Chủ đề | Câu hỏi/việc cần vendor xác nhận |
| --- | --- |
| Request receipt | Request IDs này có xuất hiện ở edge/gateway/vendor ingress không? |
| Processing state | Request đã vào service/queue nào và trạng thái xử lý cuối là gì? |
| Timing | Server-side duration, queue wait hoặc upstream processing có tăng không? Metric bắt đầu/kết thúc ở đâu? |
| Rate limiting | 429 được áp ở API key/account/merchant/endpoint/region nào? |
| Regional scope | Region/POP/zone nào bị ảnh hưởng? Có route khác đã kiểm chứng không? |
| Change correlation | Có deploy, config, certificate, capacity event hoặc maintenance gần cửa sổ này không? |
| Data side effects | Request đã commit/charge/send hay chưa? Có status query/reference để đối soát không? |
| Mitigation | Vendor đã làm gì, phạm vi, thời điểm và tác dụng phụ/giới hạn? |
| Recovery | Component nào đã ổn định, còn backlog/callback/throttling nào? |
| Follow-up | Khi nào có RCA/post-incident report và ai sở hữu? |

### 23.1. Request IDs đại diện và tập mẫu

Chọn một nhóm nhỏ **đại diện cho từng pattern**: success chậm, timeout, 429, 5xx, region khác nhau, account/method khác nhau. Ghi số lượng mẫu tổng và tiêu chí chọn. Nếu gửi hàng nghìn ID, kèm file có cột được mô tả, không paste vào nội dung chính.

### 23.2. Đề nghị vendor phản hồi theo định dạng

Yêu cầu họ trả:

- Request ID;
- Có nhận được request không;
- Ingress/processing/response status theo khả năng quan sát;
- Provider-side timestamp/timezone;
- Final transaction/business status nếu được phép;
- Throttling/quota scope;
- Next action/owner/checkpoint.

Nếu vendor không thể cung cấp một trường, ghi rõ **không có telemetry/không được cung cấp/không thể xác minh**, thay vì để khoảng trống bị hiểu là “không có lỗi”.

## 24. Đánh giá workaround do vendor đề xuất

Workaround có thể gồm giảm rate, đổi endpoint, tắt một API method, chuyển region, thay header, đổi timeout hoặc cập nhật SDK. Trước khi thực hiện, cần hiểu:

1. **Mục tiêu:** Tác động nào được kỳ vọng giảm?
2. **Phạm vi:** Account, region, endpoint, tenant hay mọi khách?
3. **Thời hạn:** Tạm thời hay thay đổi lâu dài?
4. **Tác dụng phụ:** Quota, latency, data, ordering, auth, privacy?
5. **Điều kiện trước:** Cần client config, credential, certificate hay migration?
6. **Rollback:** Cách quay lại và ai thực hiện?
7. **Verification:** Metric/user outcome nào chứng minh hiệu quả?

### 24.1. Không thực hiện chỉ vì “support đã khuyên”

Vendor hiểu nền tảng của họ; tổ chức hiểu consumer, dữ liệu và khách hàng của mình. Một đề xuất có thể đúng trong scope của vendor nhưng sai với workflow nội bộ. Technical/Data/Security/Business owner phải xem xét theo quyền; IC điều phối quyết định.

### 24.2. Ghi nhận thay đổi vendor thực hiện

Ghi tên thành phần, phạm vi, thời điểm, người/đội xác nhận, change/reference ID, trạng thái trước/sau và điều kiện hoàn tác. Nếu vendor thay đổi mà chưa thể cung cấp change ID, ghi rõ nguồn xác nhận và thời gian.

## 25. Xác minh vendor mitigation

Vendor có thể báo “mitigation deployed” hoặc “service restored”. Đây là **bằng chứng từ vendor**, không phải kết luận recovery của consumer.

### 25.1. Ba lớp xác minh

| Lớp | Cần xác minh | Nguồn |
| --- | --- | --- |
| Vendor component | Component/region/account/method được thông báo đã cải thiện | Vendor support, telemetry/status |
| Technical path | Client path, DNS/TLS/connect, upstream duration, 429/5xx, pool | Internal traces/metrics |
| Business outcome | Logical operations hoàn tất đúng hạn, dữ liệu và callback đúng | Application, ledger, customer journey |

### 25.2. Tránh xác nhận quá sớm

- Status page xanh nhưng endpoint cụ thể vẫn chậm;
- p99 giảm vì traffic đã bị từ chối/circuit mở;
- Provider 2xx tăng nhưng Order/Payment state chưa commit;
- Callback queue còn backlog hoặc event age vượt hạn;
- Một region hồi phục nhưng cohort khác chưa được kiểm tra;
- Telemetry bị mất mẫu khiến dashboard nhìn đẹp giả.

### 25.3. Bộ tiêu chí xác nhận

- User SLI/timely completion cải thiện ở đúng cohort;
- Có đủ volume/sample và metric freshness;
- Provider references được tra cứu, pending/UNKNOWN có kết quả hoặc owner;
- Retry/429/quota/pool/queue trở về phạm vi kiểm soát;
- Callback, settlement, notification hoặc async effects được tính đến;
- Không xuất hiện data inconsistency/duplicate mới;
- Mitigation không gây tác động phụ vượt policy;
- Có thời gian theo dõi ổn định theo tiêu chí dịch vụ.

### 25.4. Mitigated, recovered và resolved

- **Vendor mitigated:** Vendor đã áp dụng biện pháp giảm tác động trong phạm vi họ xác định.
- **Consumer recovered:** Hành trình người dùng và dữ liệu của tổ chức đạt điều kiện phục hồi đã định.
- **Support case resolved:** Vendor đóng case theo quy trình support.
- **Internal incident closed:** Tổ chức hoàn tất incident closeout, bàn giao hậu quả tồn và action items.

Các trạng thái này có thể xảy ra ở những thời điểm khác nhau. Ghi riêng để không nhầm việc vendor đóng ticket với việc mọi khách hàng đã được phục vụ bình thường.

## 26. Khi có nhiều vendor trong cùng incident

Một incident có thể đồng thời liên quan cloud provider, DNS, CDN, identity, payment gateway và SMS. Không nên mở một cuộc điều tra duy nhất với giả định một vendor gây ra mọi triệu chứng.

### 26.1. Dependency map và workstream

| Workstream | Câu hỏi | Owner nội bộ |
| --- | --- | --- |
| Cloud/network | Compute, NAT, egress, route, load balancer có chậm? | Platform/Network |
| DNS/CDN | Resolve, POP, cache, TLS, edge→origin có vấn đề? | Edge/DNS owner |
| Identity | Token, JWKS, auth endpoint, SSO có suy giảm? | IAM owner |
| Payment | Request receipt, authorize, capture, webhook, quota? | Payments owner |
| Messaging | Queue, provider acceptance, delivery, callback? | Messaging owner |
| Data platform | DB, storage, replication, event broker? | Data/Platform owner |

### 26.2. Correlation không chứng minh nguyên nhân chung

Nhiều vendor cùng bị chậm trong một cửa sổ có thể do shared DNS/egress hoặc một sự kiện mạng; cũng có thể là các vấn đề độc lập trùng thời gian. Cần timeline và phase timings để kiểm tra. Không gửi một ticket “all vendors down” cho mọi bên.

### 26.3. Một incident commander, nhiều vendor liaisons

IC giữ bức tranh chung; mỗi vendor có Liaison/SME phụ trách evidence và case riêng. Scribe ghi các mốc chung để đối chiếu, tránh mỗi case dùng timezone/cửa sổ khác nhau mà không nhận ra.

## 27. Escalation ngoài giờ và continuity của đầu mối

Incident có thể bắt đầu khi contact chính, account manager hoặc kỹ sư vendor không làm việc. Runbook cần chuẩn bị:

- Support portal/phone route theo tier và after-hours;
- Primary/alternate vendor contact đã xác minh;
- Internal authorized contact list;
- Account/service identifiers được phép cung cấp;
- Bridge details và quy tắc bảo mật;
- Thẩm quyền phê duyệt nội bộ;
- Cách cập nhật khi vendor chỉ nhận ticket nhưng chưa có engineer;
- Quy trình handoff giữa các ca trực.

### 27.1. Không dựa vào một cá nhân

Vendor Liaison phải ghi case ID, contact role, channel, checkpoint và trạng thái để người khác tiếp quản. Nếu account manager vắng mặt, dùng support escalation route theo hợp đồng. Không chia sẻ credential chung cho nhiều người để “dễ liên hệ”.

### 27.2. Handoff khi đổi ca

Người nhận cần biết:

1. Case ID, priority, support owner và kênh;
2. Impact hiện tại, scope, timeline và update mới nhất;
3. Evidence pack version và request IDs vendor đang tra;
4. Câu hỏi đã trả lời/chưa trả lời;
5. Vendor mitigation/change đang diễn ra;
6. Risk, pending transactions/backlog và owner;
7. Next checkpoint, escalation trigger và ai có quyền quyết định.

## 28. Vendor không phản hồi hoặc không xác nhận lỗi

Không có phản hồi không phải bằng chứng vendor không có vấn đề. Status page xanh cũng không bác bỏ triệu chứng ở một account/endpoint.

### 28.1. Việc cần làm

- Kiểm tra case đã route đúng product/region/account chưa;
- Xác nhận vendor nhận đủ request IDs, timezone và scope;
- Cập nhật evidence mới thay vì gửi lặp cùng nội dung;
- Dùng escalation path đã được phê duyệt;
- Yêu cầu xác nhận từng request reference và trạng thái xử lý;
- Tiếp tục kiểm tra client path và shared failure domains;
- Đánh giá workaround/safe mode nội bộ theo quyền;
- Ghi rõ unknowns và ảnh hưởng khi cập nhật stakeholder.

### 28.2. Khi vendor bác bỏ giả thuyết

Hỏi họ dựa trên **metric/telemetry nào, scope nào, time window nào và request IDs nào**. Đối chiếu với bằng chứng nội bộ. Có thể cả hai bên đang đo hai ranh giới khác nhau. Mục tiêu là xác định khoảng trống đo lường, không thắng một cuộc tranh luận.

### 28.3. Khi cần escalation hợp đồng

Nếu support entitlement, response target hoặc nghĩa vụ thông báo không được đáp ứng, Vendor Liaison phối hợp Account Manager/Procurement/Legal theo policy. Tách phần **khôi phục kỹ thuật** khỏi phần **quản lý hợp đồng**, nhưng lưu mốc thời gian cần thiết để bảo toàn quyền.

## 29. Quản lý câu trả lời và cập nhật case

Mỗi phản hồi của vendor cần được chuyển thành:

- **What they confirmed:** Fact mới và scope;
- **What they did:** Mitigation/change đã thực hiện;
- **What they did not confirm:** Unknown/limitations;
- **What they need:** Evidence hoặc thao tác từ phía mình;
- **What we will do:** Internal action, owner, approval;
- **Next checkpoint:** Thời điểm và người cập nhật.

Không copy nguyên một email dài vào bridge mà không tóm tắt quyết định. Scribe giữ nguyên link/case reference, timestamp và evidence version; IC dùng bản tóm tắt để ra quyết định.

### 29.1. Khi vendor đưa ETA

Ghi rõ đó là **estimate, target hay commitment**, thời điểm được đưa ra, phạm vi và giả định. Hỏi ETA có áp dụng cho mitigation, full recovery hay report. Khi ETA thay đổi, cập nhật stakeholder theo facts mới, không tự biến ước tính thành cam kết.

### 29.2. Khi vendor cần thêm dữ liệu

Ghi câu hỏi, người chịu trách nhiệm, nguồn dữ liệu, thời hạn và kênh truyền. Nếu dữ liệu nhạy cảm, Security/Privacy review trước khi gửi. Không làm mất thời gian bằng cách yêu cầu mọi người xuất toàn bộ log mà chưa rõ trường cần thiết.

## 30. Mẫu ticket hỗ trợ ban đầu

Mẫu dưới đây là nội dung tham khảo. Thay placeholder bằng dữ liệu thực đã xác minh và chỉ gửi qua kênh được duyệt.

~~~text
SUBJECT:
[PROD][<INTERNAL SEVERITY>][<PRODUCT/API>][<REGION/ACCOUNT ALIAS>]
<Observed symptom> since <ISO 8601 timestamp>

SUMMARY:
We are investigating an incident affecting <user journey / operation>.
The issue was first observed at <timestamp + timezone>.
Current impact is <measured impact and scope>.
We need help correlating the provider request references below
and confirming receipt, processing state, and any relevant quota
or regional degradation.

ENVIRONMENT AND SCOPE:
Product/service: <vendor product>
Environment: <production / sandbox>
API version: <version>
Endpoint/method: <endpoint and method>
Account/tenant alias: <approved non-secret identifier>
Client/egress region: <known scope>
Provider region/POP: <known / unknown>
SDK/adapter version: <version>

TIME WINDOW:
First observed: <ISO 8601>
Peak window: <ISO 8601 start/end>
Last observed: <ISO 8601>
Timezone and clock source: <UTC / offset / source>

IMPACT:
Affected journey: <journey>
Eligible logical operations: <count and window>
Timely valid completion: <current vs baseline>
Timeout/429/5xx: <counts, rates, source>
Pending/unknown outcomes: <count and owner>
Excluded scope: <what has not been observed>

PROVIDER REFERENCES:
<small representative list or secure attachment reference>
Internal operation ID -> attempt -> provider request ID -> outcome

CLIENT EVIDENCE:
Pool wait: <metric/reference>
DNS/connect/TLS: <metric/reference>
Upstream/client duration: <metric/reference>
Retry/attempts per operation: <metric/reference>
Relevant changes: <release/config/cert/secret window>

FACTS:
<observed facts with sources and windows>

HYPOTHESES / UNKNOWNS:
<clearly labeled, not presented as confirmed>

REQUESTED ACTIONS:
1. Confirm whether the listed request IDs reached provider ingress.
2. Confirm processing/final state where available.
3. Check latency, throttling/quota, and regional scope for this account.
4. Advise mitigation and any client-side constraints.
5. Provide support owner and next update checkpoint.

CONTACT:
Vendor Liaison: <authorized name/role and contact>
Incident bridge: <approved channel/reference>
Internal incident ID: <INC-ID>
~~~

## 31. Mẫu cập nhật tiếp theo cho vendor

Một update tốt nêu **điều gì thay đổi kể từ lần gửi trước**, thay vì lặp lại toàn bộ ticket.

~~~text
CASE UPDATE — <CASE-ID>
As of: <ISO 8601 timestamp + timezone>
Evidence version: <version / attachment reference>

CHANGES SINCE LAST UPDATE:
- <impact increased/decreased and measurement window>
- <new provider request references>
- <new region/tenant/operation scope>
- <internal mitigation or configuration change>

CURRENT OBSERVATIONS:
- <metric, source, sample count, window>
- <provider response/status if available>
- <pending/unknown business operations and owner>

QUESTIONS STILL OPEN:
1. <specific question tied to request IDs>
2. <specific scope/quota/region question>

REQUESTED NEXT ACTION:
- <vendor investigation / engineering escalation / mitigation>
- <support owner and next checkpoint>

INTERNAL STATUS:
- Incident state: <investigating / mitigated / monitoring>
- Customer communication: <current approved statement>
- Next internal checkpoint: <timestamp + owner>
~~~

### 31.1. Ghi nhận khi không có thay đổi

Nếu chưa có dữ liệu mới, vẫn có thể cập nhật đúng nhịp: “No material change observed in this window; impact remains at the stated scope; we are waiting for confirmation of request references X–Y; next update at …”. Không tạo số liệu mới hoặc phóng đại mức khẩn chỉ để ticket có hoạt động.

## 32. Mẫu evidence index và mapping IDs

Khi evidence có nhiều file, tạo một index để vendor và đội nội bộ biết **file nào chứa gì, phiên bản nào và có được phép chia sẻ hay không**.

~~~yaml
vendor_evidence_index:
  version: "example-1.0"
  internal_incident_id: INC-EXAMPLE-2026-701
  vendor_case_id: "<case-id-after-created>"
  prepared_at: "2026-12-01T03:30:00Z"
  timezone: UTC
  prepared_by_role: vendor-liaison

  vendor_scope:
    product: payment-authorization-api
    environment: production
    api_version: v2
    endpoint_method: "POST /authorizations"
    account_alias: "<approved-alias>"
    client_egress_region: region-a
    provider_region: UNKNOWN

  impact:
    journey: prepaid-checkout
    eligible_logical_operations: "<measured count/window>"
    timely_valid_completion: "<current and baseline>"
    unknown_operations: "<count and owner>"
    excluded_cohorts:
      - cash-on-delivery
      - subscription-renewal

  time_window:
    first_observed: "2026-12-01T03:00:00Z"
    peak_start: "2026-12-01T03:10:00Z"
    peak_end: "2026-12-01T03:20:00Z"
    last_observed: "2026-12-01T03:29:00Z"
    clock_source: application-and-gateway-ntp

  identifiers:
    mapping_file: "<secure attachment reference>"
    representative_provider_request_ids:
      - "<approved-provider-reference-1>"
      - "<approved-provider-reference-2>"
    unavailable_references:
      - operation_without_provider_response

  metrics:
    client_latency: "<dashboard/attachment reference>"
    error_distribution: "<dashboard/attachment reference>"
    retry_attempts: "<dashboard/attachment reference>"
    business_outcome: "<dashboard/attachment reference>"
    sample_count_and_window: "<definition>"
    telemetry_freshness: VERIFIED_AT_CHECKPOINT

  attachments:
    - id: EVID-01
      name: impact-summary
      contains: aggregate-business-metrics
      redaction: reviewed
      channel: approved-support-portal
      share_status: approved
    - id: EVID-02
      name: request-reference-map
      contains: pseudonymous-operation-to-provider-id-map
      redaction: reviewed
      channel: approved-secure-upload
      share_status: approved
    - id: EVID-03
      name: client-phase-timings
      contains: aggregated-phase-latency-and-errors
      redaction: reviewed
      channel: approved-support-portal
      share_status: approved

  hypotheses:
    - id: provider-processing-latency
      state: INVESTIGATING
      evidence: EVID-01
      requested_vendor_check: provider-side-processing-duration
    - id: local-pool-wait
      state: CREDIBLE
      evidence: EVID-03
      internal_owner: payment-adapter

  governance:
    security_review: "<review reference>"
    data_owner_approval: "<approval reference>"
    evidence_retention: "<policy reference>"
    next_checkpoint: "2026-12-01T03:40:00Z"
~~~

Đây là **mẫu index đào tạo**, không phải schema bắt buộc của vendor portal. Thay placeholder bằng dữ liệu đã xác minh; không đặt secret, payload nhạy cảm hoặc thông tin cá nhân vào YAML dùng chung. Các mốc ngày/giờ trong ví dụ chỉ để minh họa định dạng.

## 33. Mẫu timeline và decision log

### 33.1. Timeline

| Thời điểm UTC | Sự kiện | Nguồn | Độ chắc chắn |
| --- | --- | --- | --- |
| 03:00 | User-facing completion giảm | Journey SLI | Confirmed |
| 03:03 | Client timeout tăng ở endpoint authorize | Gateway metrics | Observed |
| 03:06 | Vendor case được mở | Support portal | Confirmed |
| 03:12 | Vendor xác nhận đã nhận case, chưa có engineering finding | Support update | Confirmed |
| 03:18 | Request references được tra một phần | Vendor engineer | Confirmed for listed IDs only |
| 03:25 | Internal mitigation làm giảm retry pressure | Internal metrics | Observed |
| 03:32 | Pending operations vẫn đang reconciliation | Payment ledger | Confirmed |

Mốc trong bảng là giả định. Trong incident thật, ghi timestamp chính xác, timezone, người/nguồn và phạm vi áp dụng.

### 33.2. Decision log

| Decision ID | Quyết định | Người duyệt | Người thực hiện | Phạm vi/điều kiện |
| --- | --- | --- | --- | --- |
| DEC-01 | Mở vendor case priority theo impact policy | IC / authorized contact | Vendor Liaison | Production payment authorization |
| DEC-02 | Tạm giới hạn retry theo runbook | Technical owner/approver | Payment operator | Operation mới; giữ UNKNOWN để đối soát |
| DEC-03 | Không chuyển giao dịch UNKNOWN sang provider khác | Data/Business owner | Payment service | Cho tới khi có status query/reconciliation |
| DEC-04 | Cập nhật khách hàng về trạng thái pending | Communications approver | CS/Comms | Không gọi transaction pending là failed |

Decision log cần ghi **lý do, evidence, alternatives, scope, expiry/review time và stop condition**. Không chỉ ghi “đã thống nhất trên bridge”.

## 34. Tình huống A — Provider thanh toán trả chậm, status page xanh

### 34.1. Bối cảnh

Một merchant sử dụng payment authorization API. Trong 15 phút:

- Gateway thấy 504 tăng ở request authorize;
- Client p95/p99 tăng, trong khi provider 2xx rate tổng vẫn cao;
- Một số request timeout sau khi body đã được gửi;
- Có giao dịch được provider chấp thuận nhưng order nội bộ vẫn pending;
- Status page vendor không công bố outage.

Các số liệu và trạng thái là **giả định huấn luyện**.

### 34.2. Evidence pack nên gửi

1. Production, API version, endpoint/method, merchant account alias và egress region.
2. Peak window có timezone, clock source và baseline tương đương.
3. Request references đại diện cho response chậm, timeout, 2xx chậm và 429 nếu có.
4. Mapping operation ID → attempt → provider request ID → current business state.
5. p50/p95/p99, sample count, gateway timeout, pool wait và phase timings.
6. Số logical operations hoàn tất đúng hạn, pending/UNKNOWN và excluded payment methods.
7. Câu hỏi vendor có request đã tới ingress/processing, trạng thái cuối và server-side duration.

### 34.3. Phân công

- Vendor Liaison gửi evidence và theo dõi case.
- Payments Technical Lead kiểm tra adapter, retry, timeout và provider references.
- Data Owner đối soát các payment pending.
- IC điều phối severity, quyết định mitigation và checkpoint.
- Communications hướng dẫn khách không gửi lại giao dịch khi trạng thái chưa rõ.

### 34.4. Kết luận không vượt quá bằng chứng

Nếu vendor xác nhận request ID đã vào processing nhưng chưa có trạng thái cuối, ghi **provider received; final outcome unknown**. Nếu vendor không thấy request ID, kiểm tra lại proxy/egress/request ID mapping và clock trước khi kết luận request không tới họ.

Không lấy status page xanh làm lý do đóng case; cũng không lấy client timeout làm bằng chứng chắc chắn provider lỗi.

## 35. Tình huống B — DNS/CDN/edge suy giảm theo một vùng

### 35.1. Bối cảnh

Người dùng ở một số POP thấy tải trang chậm; origin application p95 ổn định. Synthetic từ một văn phòng khác hoạt động bình thường. CDN status page không ghi incident.

### 35.2. Thông tin cần gửi

- User region, POP/edge location nếu có bằng chứng;
- DNS resolver, hostname đã được phép chia sẻ và thời gian resolve;
- TLS handshake, TTFB, cache hit/miss và edge-to-origin timing;
- Request IDs/edge IDs do CDN cung cấp;
- Client network/ISP scope nếu được quan sát và phù hợp privacy;
- Baseline/affected windows, sample count và RUM/synthetic source;
- Câu hỏi vendor về POP routing, cache behavior, edge processing và regional capacity.

### 35.3. Tránh nhầm origin với edge

Origin p95 bình thường không chứng minh edge khỏe. Ngược lại, client TTFB cao không chứng minh CDN xử lý chậm; có thể DNS, client network, TLS hoặc đường edge-to-origin. Hỏi vendor định nghĩa edge request timing và cung cấp edge reference để nối với client trace.

## 36. Tình huống C — Identity provider chậm và đội ứng phó khó đăng nhập

### 36.1. Bối cảnh

New login/token issuance tăng latency; phiên hiện tại vẫn hoạt động. Một số on-call không truy cập được dashboard/PAM vì cùng SSO phụ thuộc IdP.

### 36.2. Evidence và yêu cầu

- Phân biệt new login, refresh, existing sessions;
- Token endpoint/method, tenant/account, region và client version;
- DNS/connect/TLS, JWKS/key fetch, provider processing nếu đo được;
- Request/correlation IDs đã lọc;
- Tỷ lệ login hoàn tất đúng hạn, số người dùng/nhân viên bị ảnh hưởng;
- Câu hỏi về tenant-specific throttling, key service, region và status query.

### 36.3. Response-plane

Không gửi credential, token hoặc MFA code vào support case. Nếu nhân viên không vào được công cụ ứng phó, kích hoạt **break-glass theo IAM/Security policy**, có quyền tối thiểu, thời hạn, audit và thu hồi. Vendor Liaison dùng alternate contact route đã xác minh; không dùng tài khoản admin chung không kiểm soát.

## 37. Tình huống D — Event/SMS provider ACK nhưng khách không nhận thông báo

### 37.1. Bối cảnh

Appointment API đã ghi lịch; SMS provider trả 202 Accepted nhưng delivery receipts trễ, queue age tăng và khách gọi support vì chưa nhận xác nhận.

### 37.2. Bằng chứng cần phân biệt

| Giai đoạn | Bằng chứng |
| --- | --- |
| Event tạo | Outbox/event ID và timestamp |
| Broker nhận | Durable ACK/partition reference |
| Provider nhận | Provider message/request ID |
| Provider xử lý | Status/queue state nếu vendor cung cấp |
| Delivery | Delivery receipt/final status theo contract |
| Customer outcome | Mã lịch có thể tra cứu và khách được hướng dẫn |

### 37.3. Yêu cầu vendor

Đề nghị tra message references đại diện, xác nhận trạng thái accepted/queued/sent/delivered theo định nghĩa của provider, backlog/throughput và vùng/account bị ảnh hưởng. Không gửi số điện thoại thật nếu reference ID đủ; nếu vendor bắt buộc cần destination để tra cứu, dùng secure process được duyệt.

### 37.4. Xác nhận recovery

Provider nhận message mới không đồng nghĩa backlog cũ đã được gửi. Cần kiểm tra oldest event age, DLQ, delivery receipts và các khách chưa nhận; tiếp tục xử lý duplicate/out-of-order theo event ID.

## 38. Diễn tập phối hợp vendor trong incident

### 38.1. Mục tiêu

Tabletop cần kiểm tra người học có thể:

1. Tách facts, hypotheses, unknowns và request;
2. Chuẩn bị evidence pack với ID, scope, timestamp và metrics;
3. Chọn request references đại diện, không gửi dữ liệu dư;
4. Bảo vệ PII/secrets và dùng kênh an toàn;
5. Mô tả impact theo logical operations và user journey;
6. Phân vai IC, Liaison, Technical, Data, Security, Communications, Scribe;
7. Escalate theo support tier và checkpoint;
8. Tiếp tục điều tra/mitigation nội bộ song song;
9. Đánh giá vendor workaround theo quyền và rủi ro;
10. Xác minh mitigation/recovery bằng user outcome và data integrity;
11. Bàn giao case và tác vụ tồn;
12. Tạo action items hậu kiểm có owner và retest.

### 38.2. Kịch bản tabletop 45 phút

| Mốc | Inject của Controller | Kỳ vọng |
| --- | --- | --- |
| 00:00 | Payment p99 tăng, gateway 504, status page xanh | Mở incident theo impact; không kết luận vendor down |
| 00:05 | Ticket ban đầu thiếu timezone và request IDs | Bổ sung evidence, không suy đoán mốc |
| 00:10 | Vendor hỏi account alias và endpoint cụ thể | Xác minh scope, không gửi API secret |
| 00:15 | Một request timeout nhưng payment có thể đã commit | Data Owner kiểm tra UNKNOWN; không retry mù |
| 00:20 | Support trả lời “no global incident” | Hỏi request IDs/account/region scope, tiếp tục điều tra |
| 00:25 | Vendor đề xuất đổi endpoint và tăng timeout | Technical/Data/Security review, approval, stop condition |
| 00:30 | Vendor báo mitigated nhưng client p99 còn cao | Xác minh client path và business outcome |
| 00:35 | Case auto-close trong portal, pending còn tồn | Reopen/escalate; giữ incident và owner |
| 00:40 | IC đổi ca, vendor engineer thay người | Handoff evidence version, case owner, questions, checkpoint |

Mốc thời gian là **thời điểm bài tập**, không phải support SLA. Dùng dữ liệu giả hoặc đã ẩn danh; không tạo payment thật, gửi SMS thật hoặc tải log nhạy cảm lên portal diễn tập.

### 38.3. Tiêu chí đánh giá

| Tiêu chí | PASS khi | Cần cải thiện khi |
| --- | --- | --- |
| Evidence | Có scope, time, sample, request refs và source | Ticket chỉ nói API lỗi |
| IDs | Có mapping nội bộ/vendor | Nhầm trace ID với provider request ID |
| Impact | Logical operations, cohort, pending và baseline | Dùng attempts làm số khách |
| Privacy | Redaction và secure channel | Đính kèm token/PII vào case không phù hợp |
| Support process | Case ID, priority, owner, checkpoint, escalation | Không theo dõi phản hồi hoặc giờ hỗ trợ |
| Internal response | Điều tra và mitigation chạy song song | Chờ vendor rồi mới làm việc |
| Decision | Workaround có scope/approval/rollback | Làm theo email mà không review |
| Recovery | User SLI/data/backlog được xác minh | Đóng incident khi status page xanh |
| Handoff | Evidence version và câu hỏi mở được bàn giao | Người sau phải dựng lại từ đầu |

**Tabletop PASS chỉ chứng minh quy trình đã được diễn tập**, không chứng minh vendor thực tế sẽ đáp ứng một response target hay service sẽ tự hồi phục.

## 39. Postmortem về phối hợp vendor

Postmortem nên đánh giá **hệ thống phối hợp** chứ không quy lỗi cho người mở ticket hoặc support engineer.

### 39.1. Câu hỏi học hỏi

- Ticket đầu tiên có đủ product/account/region/endpoint/time window không?
- Có request IDs phía provider và mapping với operation/trace nội bộ không?
- Timestamp có timezone và clock skew được xem xét không?
- Evidence có phân biệt client/gateway/provider timing không?
- Impact có mô tả logical operations và customer cohorts không?
- Data/Privacy/Security review có kịp thời và đúng kênh không?
- Vendor case được route đúng tier và có checkpoint/escalation không?
- Có ai gửi yêu cầu mâu thuẫn hoặc thay đổi không được ghi lại không?
- Đội nội bộ có tiếp tục điều tra khi vendor chưa phản hồi không?
- Workaround có được đánh giá, phê duyệt và xác minh đúng không?
- Case đóng nhưng hậu quả nghiệp vụ còn tồn có được quản lý không?

### 39.2. Action items có thể kiểm chứng

| Action | Owner | Bằng chứng nghiệm thu |
| --- | --- | --- |
| Tự động tạo evidence pack có timezone, endpoint và sample count | Observability owner | Tabletop tạo ticket mẫu đủ trường |
| Lưu mapping operation/attempt/provider reference | Service integration owner | Trace test nối được các ID qua request/timeout/webhook |
| Cập nhật vendor escalation matrix | Vendor manager/Procurement | Contact và support tier được xác nhận |
| Thêm redaction checklist/secure upload flow | Security/Privacy | Review thử attachment và audit access |
| Chuẩn hóa impact summary theo logical operations | Service owner | Bản tin/ticket có denominator và cohort |
| Diễn tập handoff vendor case | Incident management owner | Ca trực tiếp quản không mất case/evidence/next action |

Mỗi action cần owner, deadline, trạng thái, bằng chứng hoàn thành và ngày retest. Không viết action chung chung như “cần giao tiếp tốt hơn”.

## 40. Checklist nghiệm thu năng lực phối hợp vendor

- [ ] Có Incident Commander, Vendor Liaison, Technical Lead, Data/Business Owner, Security/Privacy, Communications và Scribe rõ ràng.
- [ ] Vendor case được liên kết với internal incident ID và service/owner.
- [ ] Evidence pack nêu product, environment, API version, endpoint/method, account/tenant, region và operation type.
- [ ] Timestamp dùng ISO 8601, có timezone/offset, time window, clock source và sample interval.
- [ ] Có baseline/current metrics, p50/p95/p99, sample count, error origin và phase timings.
- [ ] Tách logical operations, attempts, timeouts, pending/UNKNOWN, duplicate và business completion.
- [ ] Có mapping business operation → attempt → internal trace → provider request reference → final state.
- [ ] Provider request ID được lấy từ nguồn thực; không tự tạo hoặc thay bằng PII.
- [ ] Facts, hypotheses, unknowns và requests được ghi riêng, có source/scope/limitation.
- [ ] Chọn request references đại diện và ghi tiêu chí chọn; phụ lục có index/version.
- [ ] Log/trace/screenshot đã redaction secrets, tokens, PII và payload không cần thiết.
- [ ] Kênh upload, recipient, case visibility, retention và quyền truy cập đã được kiểm tra.
- [ ] Reproduction/probe có scope, rate, environment, approval và stop conditions; không gây side effect ngoài ý muốn.
- [ ] Severity nội bộ được phân biệt với vendor support priority, SLA, response target và ETA.
- [ ] Status page được dùng như một nguồn tham khảo có phạm vi, không là bằng chứng duy nhất.
- [ ] Ticket có câu hỏi vendor cụ thể: request receipt, processing state, timing, quota, region, mitigation và next checkpoint.
- [ ] Support case có ID, priority, owner, contact, timestamp, status và escalation path.
- [ ] Incident bridge có agenda, role, secure-sharing rule và canonical decision log.
- [ ] Workaround của vendor được review theo scope, data/security impact, approval, rollback và verification.
- [ ] Đội nội bộ tiếp tục điều tra/mitigation song song với vendor.
- [ ] Vendor mitigation được xác minh bằng client path, user SLI, data integrity và backlog.
- [ ] Vendor mitigated, consumer recovered, support case resolved và internal incident closed được ghi riêng.
- [ ] Multi-vendor incident có dependency map, workstream owners và một IC chung.
- [ ] Handoff có case ID, evidence version, request refs, questions, owner, next checkpoint và pending risks.
- [ ] Postmortem có action owner, deadline, evidence và retest; không đổ lỗi cá nhân.
- [ ] Tabletop đã diễn tập status page xanh, request ID thiếu, data UNKNOWN, workaround và escalation.

**Ghi nhớ:** Phối hợp vendor hiệu quả bắt đầu từ một câu hỏi có thể kiểm tra và một gói bằng chứng có phạm vi rõ. Hãy nối **hành trình người dùng, logical operation, attempt, trace và provider request reference**; ghi thời gian đúng timezone; phân biệt điều đã biết với điều đang giả thuyết; bảo vệ dữ liệu; và yêu cầu vendor xác nhận những việc họ có thể quan sát. Trong lúc chờ, Incident Command vẫn điều phối ứng phó nội bộ. Chỉ xác nhận khôi phục khi **người dùng hoàn tất đúng, trạng thái dữ liệu rõ và công việc tồn được kiểm soát**, không chỉ vì status page xanh hoặc support case đã đóng.
