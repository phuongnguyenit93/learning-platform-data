# Phân biệt lỗi nhà cung cấp với lỗi tích hợp của ứng dụng

> **Chương:** Sự cố phụ thuộc  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Lúc 09:08, người mua không thể hoàn tất thanh toán trả trước. Dashboard của Checkout ghi nhiều lỗi **504 Gateway Timeout** và log của Payment Adapter có thông điệp “upstream request timeout”. Một kỹ sư đề xuất chuyển toàn bộ thanh toán sang nhà cung cấp B vì cho rằng nhà cung cấp A bị lỗi. Tuy nhiên trang trạng thái của A vẫn hiển thị bình thường; vài phút trước đó đội ứng dụng đã giảm timeout của SDK và đổi cấu hình kết nối qua egress gateway. Đồng thời một số khách phản ánh đã bị trừ tiền nhưng chưa nhận mã đơn.

Trong tình huống này, **timeout trên đường gọi nhà cung cấp không tự chứng minh nhà cung cấp gây ra lỗi**. Timeout có thể phát sinh do DNS, kết nối mạng, TLS, proxy, client timeout budget, connection pool, SDK, retry, quota, phản hồi bị mất hoặc xử lý phía nhà cung cấp chậm. Một giao dịch còn có thể **được chấp thuận ở nhà cung cấp nhưng phản hồi không tới ứng dụng**, làm quyết định retry/chuyển provider trở nên nguy hiểm.

Trong học phần **DEVOPS_INCIDENT_MANAGEMENT**, mục đích không phải tìm một bên để quy trách nhiệm mà là **nhanh chóng xác định điểm gây suy giảm, bảo vệ kết quả người dùng và chọn biện pháp an toàn**. Đội cần tuyên bố và phân cấp sự cố theo tác động, tổ chức Incident Command khi cần, điều tra bằng chứng độc lập, giảm thiểu, xác nhận khôi phục, truyền thông trung thực và đưa phát hiện vào postmortem không đổ lỗi.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Phân biệt **lỗi nền tảng nhà cung cấp**, **lỗi đường kết nối**, **lỗi cấu hình/tài khoản**, **lỗi SDK/adapter** và **lỗi xử lý nghiệp vụ ở ứng dụng**.
2. Tách rõ **nơi lỗi được quan sát** khỏi **nơi lỗi khởi phát hoặc được khuếch đại**.
3. Phân tích 4xx, 429, 5xx, timeout, lỗi TLS/DNS, webhook và kết quả nghiệp vụ mà không quy kết sai chỉ từ mã trạng thái.
4. Thu thập tín hiệu phía consumer, network, nhà cung cấp và hành trình người dùng, bao gồm tính mới/độ phủ của dữ liệu.
5. Thiết kế kiểm tra so sánh có kiểm soát theo region, version, tenant, endpoint, cohort và account mà không tạo tác dụng phụ nguy hiểm.
6. Nhận diện timeout **trạng thái giao dịch chưa rõ**, chống retry/charge trùng bằng idempotency và đối soát.
7. Huy động đúng service owner, integration owner, platform/network, security/data owner và vendor liaison; lập yêu cầu hỗ trợ có bằng chứng.
8. Chọn giảm thiểu, thông báo và điều kiện recovered theo tác động người dùng và dữ liệu thay vì trạng thái provider đơn thuần.

## 1. Hai câu hỏi khác nhau: “Ai vận hành?” và “Lỗi nằm ở đâu?”

Khi một ứng dụng gọi API bên ngoài, có ít nhất hai câu hỏi cần tách:

- **Ranh giới trách nhiệm:** Thành phần nào do nhà cung cấp vận hành, thành phần nào do tổ chức tự viết/cấu hình, phần nào là trách nhiệm chia sẻ?
- **Vị trí và cơ chế suy giảm:** Phần nào đang phát sinh sai lệch, điều kiện nào kích hoạt và lỗi có lan rộng qua các cơ chế nội bộ không?

Ví dụ doanh nghiệp gọi một API thanh toán bên ngoài qua adapter tự phát triển. **Payment Provider** là phụ thuộc ngoài, nhưng **SDK/config, timeout budget, retry policy, idempotency mapping và cách ghi Order Database** nằm trong phạm vi tích hợp của doanh nghiệp. Cùng một triệu chứng “payment timeout” có thể do bất kỳ lớp nào trong chuỗi.

| Nhận định thường nghe | Điều nhận định đó thực sự chứng minh | Điều chưa chứng minh |
| --- | --- | --- |
| “Call tới PSP trả 504” | Có thành phần trên đường request trả 504 hoặc ứng dụng quy đổi lỗi thành 504 | Bản thân PSP tạo ra 504 hay bị lỗi |
| “Trang trạng thái PSP xanh” | Provider chưa công bố outage tương ứng ở cấp nó công bố | Endpoint, tenant, account hoặc vùng mình dùng chắc chắn khỏe |
| “Cả Checkout và Subscription đều lỗi” | Có tương quan tác động liên sản phẩm | Nguyên nhân là vendor, thay vì adapter, quota hoặc egress dùng chung |
| “Rollback SDK thì tỷ lệ lỗi giảm” | Có bằng chứng quan trọng về hiệu ứng thay đổi trong điều kiện quan sát | Mọi lỗi trước đó đều thuộc SDK, không còn giao dịch tồn |
| “Provider xác nhận đã xử lý request” | Provider có bản ghi một request theo reference | Order, fulfillment và trạng thái khách hàng bên mình đã đúng |

**Nguyên tắc:** Quy trách nhiệm vận hành phải dựa trên **dữ kiện và ranh giới thực tế**, không dùng từ “external” làm lời kết luận nguyên nhân. Trong incident, nên nói “**nghi vấn lỗi ở đường gọi PSP-A; đang phân biệt provider, egress và adapter**” thay vì thông báo ngay “PSP-A đang bị sự cố”.

## 2. Mô hình nhiều lớp của một giao dịch tích hợp

Để phân biệt lỗi, cần mô tả **đường đi đầy đủ** từ ý định của người dùng tới kết quả nghiệp vụ.

~~~mermaid
flowchart LR
    U["Người dùng / client"] --> E["Edge / API Gateway"]
    E --> A["Ứng dụng nghiệp vụ"]
    A --> D["Adapter / SDK"]
    D --> P["Proxy / Egress"]
    P --> N["DNS + TLS + Network"]
    N --> V["API nhà cung cấp"]
    V --> VP["Xử lý / ledger bên nhà cung cấp"]
    A --> DB["Dữ liệu/đơn hàng nội bộ"]
    V -.->|"Callback / webhook"| W["Webhook receiver"]
    W --> DB
    DB --> O["Kết quả nghiệp vụ cho người dùng"]
~~~

Sơ đồ minh họa đường yêu cầu/luồng dữ liệu, **không phải một đồ thị phụ thuộc chỉ có một loại cạnh**. Webhook có thể tới sau phản hồi ban đầu và đi qua đường mạng/kiểm soát khác. Trong hệ thống thật còn có auth, token signing, queue, transaction outbox, fraud checks và nguồn đối soát.

### 2.1. Bảng truy trách nhiệm theo lớp

| Lớp | Do ai thường quản lý? | Ví dụ lỗi | Bằng chứng và phép phân biệt |
| --- | --- | --- | --- |
| **Client / business API** | Product/service owner nội bộ | Request không đúng, validation, retry người dùng | Journey SLI, request ID, version/cohort, business result |
| **Adapter / SDK** | Integration owner nội bộ | Serializer, timeout, parser, mapping exception, sai idempotency | Adapter error origin, deploy/version, structured spans, unit/contract test |
| **Proxy / egress** | Platform/network owner hoặc managed responsibility | Egress blocked, NAT exhaustion, connection reset | Gateway telemetry, route, source IP, region, pool metrics |
| **DNS / TLS / network** | Kết hợp internal/network/provider | DNS lỗi, cert chain, SNI mismatch, handshake timeout | Resolver metrics, TLS error class, endpoint, network reachability |
| **Auth/quota/account config** | Tài khoản của doanh nghiệp và policy provider | Token sai/hết hạn, 401/403, 429, quota tenant | Auth error category, credential rotation time, quota & account metrics |
| **Provider front door** | Nhà cung cấp | API 5xx, service throttling, endpoint outage | Response headers/IDs, provider metrics/status/support xác nhận |
| **Provider backend** | Nhà cung cấp | Xử lý chậm hoặc transaction commit chưa đồng bộ | Provider transaction reference, ledger/query status, vendor incident |
| **Callback/webhook** | Provider phát, ứng dụng nhận và xử lý | Callback gửi trễ, signature verify lỗi, consumer chết | Delivery attempts, receiver logs, signature/clock checks, queue lag |
| **Internal persistence** | Ứng dụng và data owner | Commit lỗi, transaction mapping sai, thiếu record | DB commit log, invariants, idempotency & reconciliation |

**Một số lớp có nhiều chủ sở hữu.** Ví dụ Cloud NAT là dịch vụ managed nhưng config, quota và cách consumer sử dụng do nội bộ phụ trách. Vì vậy catalog cần ghi **vendor owner**, **integration owner** và **shared platform owner** riêng, cùng đường trực hiện hành.

### 2.2. Nơi báo lỗi không nhất thiết là nơi gây lỗi

Nếu backend của provider chậm, adapter có thể timeout và tự trả 503 cho Checkout. Nếu adapter dùng timeout quá ngắn, provider khỏe vẫn bị biến thành “upstream failure”. Nếu network cắt kết nối **sau khi provider commit**, client ghi timeout dù giao dịch đã thành công. Nếu Order Database không commit, người dùng không có đơn dù provider đã chấp thuận.

Do đó, ghi ít nhất ba thông tin:

1. **Observation point:** Ai nhìn thấy lỗi — client, gateway, adapter hay provider?
2. **Error origin (nếu xác minh được):** Ai tạo status/exception hoặc đóng kết nối?
3. **Business outcome:** Yêu cầu cuối cùng được xử lý đúng, sai, trễ hay **chưa rõ**?

Không ép một mã HTTP thành kết quả nghiệp vụ cuối cùng nếu có nhiều bước commit.

## 3. Lỗi nhà cung cấp thực sự có thể xuất hiện như thế nào?

Một **provider-side incident** là sự suy giảm ở khả năng mà bên ngoài cung cấp/vận hành, không nhất thiết được thông báo trên status page ngay lập tức. Có thể gặp:

- API endpoint trả 5xx hoặc timeout tăng tại một vùng/tenant.
- Provider backend hoặc storage bị quá tải, transaction status query chậm.
- Quota/throttling từ chính nền tảng provider thay đổi hoặc suy giảm khả năng phục vụ.
- Webhook/callback delivery của provider bị trễ hoặc hỏng.
- Một phương thức thanh toán, tuyến ngân hàng hoặc sản phẩm con bị lỗi trong khi API khác vẫn khỏe.
- Provider phát hành certificate/API version mới không tương thích với cam kết trước đó; đây có thể là thay đổi bên ngoài, nhưng tích hợp cũng cần xem khả năng xử lý tương thích.
- Một phụ thuộc **bên trong provider** gặp lỗi mà tổ chức mình không quan sát trực tiếp.

Những dấu hiệu hữu ích:

| Tín hiệu | Giá trị chứng cứ | Giới hạn |
| --- | --- | --- |
| Nhiều consumer độc lập thấy cùng lỗi trên API/provider | Tăng khả năng nguyên nhân nằm ở đường chung/provider | Có thể vẫn chung mạng, DNS, credential hoặc account |
| Vendor công bố outage đúng endpoint/region/thời điểm | Nguồn độc lập mạnh về provider-side issue | Không chứng minh mọi sự cố phía mình có cùng nguyên nhân |
| Provider trả 5xx có request ID và log xử lý | Có cơ sở phân biệt lỗi do provider phát ra | Có thể do request/payload không hợp lệ kích hoạt bug ở provider |
| Lỗi tồn tại từ nhiều network regions độc lập | Giảm xác suất lỗi chỉ thuộc một egress cụ thể | Các vùng có thể vẫn dùng chung account/quota |
| Chỉ một phương thức thanh toán bị ảnh hưởng ở nhiều app | Gợi ý vấn đề trong product rail/method của provider | Cần kiểm tra mapping và routing của cùng adapter |
| Provider query cho biết transaction accepted dù client timeout | Xác nhận trạng thái phía provider cho transaction cụ thể | Không khẳng định đơn/fulfillment bên mình hoàn tất |

**Không có một bằng chứng đơn lẻ áp dụng cho mọi trường hợp.** Kết luận cần ghi độ chắc chắn, phạm vi và dữ kiện có thể bác bỏ giả thuyết.

## 4. Lỗi tích hợp ứng dụng không chỉ là “lỗi code”

**Integration-side incident** có thể bắt nguồn từ code, cấu hình, cách sử dụng API, schema, quyền, mạng, dữ liệu hay cơ chế xử lý bên trong tổ chức:

| Nhóm | Triệu chứng | Thay đổi/hành vi có thể liên quan |
| --- | --- | --- |
| **SDK/version/serialization** | Payload bị từ chối, parse response lỗi, lỗi chỉ ở release mới | SDK upgrade, thay field/enum, content type |
| **Timeout budget và connection management** | Nhiều timeout nhưng provider latency thực không tương ứng | Timeout quá ngắn, pool nhỏ, keepalive/HTTP2 config, resource exhaustion |
| **Retry/idempotency** | QPS nhân lên, trùng giao dịch, provider 429 | Retry không giới hạn, không giữ key qua attempt |
| **Credentials/IAM** | 401/403 hoặc authentication failure | Token hết hạn, sai scope, rotation, nhầm account |
| **Quotas/account plan** | 429/throttling một tenant | Client dùng chung key, batch mới tiêu thụ hạn mức |
| **DNS/TLS/network** | Handshake/connect failure, lỗi theo region/node | DNS cache, egress ACL, proxy, trust store, mTLS config |
| **Request semantics** | Provider trả lỗi hợp lệ theo contract | Sai currency, timestamp, amount, locale, unsupported method |
| **Webhook ingestion** | Provider gửi callback nhưng trạng thái nội bộ không đổi | Signature validation, endpoint 404, consumer backlog, DB commit |
| **Application persistence** | Provider approved nhưng order chưa tạo | Transaction boundary, DB timeout, race, outbox gap |
| **Circuit breaker/fallback** | Hầu hết request bị fail fast dù provider hồi phục | Circuit không được probe/đóng đúng, fallback không có dữ liệu |

**Lỗi tích hợp có thể xảy ra mà không có bản phát hành mới.** Credential hết hạn, certificate rotation, quota tăng do traffic, DNS TTL, load balancer settings hoặc thay đổi của provider có thể kích hoạt lỗi trong code hiện tại.

### 4.1. Tránh đổ lỗi ngược lại

Ngay cả khi thấy adapter xử lý sai, provider có thể đã thay đổi hành vi hoặc có một incident đồng thời. Bài điều tra cần phân biệt:

- **Trigger:** sự kiện khởi đầu, ví dụ provider tăng latency.
- **Amplifier:** cơ chế khuếch đại phía client, ví dụ retry storm.
- **Latent weakness:** lỗ hổng thiết kế tồn tại trước, ví dụ không có transaction reconciliation.
- **User outcome:** ảnh hưởng thực tế, ví dụ trả tiền nhưng không có đơn.

Một postmortem tốt có thể ghi **cả lỗi vendor lẫn khả năng resilience của tích hợp chưa đủ** mà không quy kết cá nhân hay biến việc tìm bên chịu trách nhiệm thành mục tiêu chính.

## 5. Phân loại biểu hiện theo tầng thay vì quy kết bằng một mã lỗi

### 5.1. Lược đồ quan sát

| Biểu hiện | Có thể là provider-side | Có thể là integration-side | Kiểm tra phân biệt ưu tiên |
| --- | --- | --- | --- |
| **401 Unauthorized** | Provider token service/scope policy thay đổi | Key hết hạn, sai env, token không hợp lệ | Account, auth scope, rotation, response origin |
| **403 Forbidden** | Rule phía provider thay đổi | Role, IP allowlist, tenant mapping sai | Error subtype, policy/config history |
| **400/422** | API contract thay đổi bất ngờ hoặc provider bug | Invalid payload, schema/enum/amount | Contract test, sanitized sample, version |
| **404** | API endpoint biến mất hoặc routing provider lỗi | Sai URL, path, version, environment | Endpoint config, release/change history |
| **409 Conflict** | Concurrency/idempotency rule phía provider | Duplicate request hoặc trạng thái không hợp lệ | Idempotency key, status query, contract semantics |
| **429 Too Many Requests** | Provider throttle/incident theo quota | Client retry, quota share, burst quá mạnh | Limit headers, quota usage, per-client attempt rate |
| **5xx** | Provider internal/service unavailable | Adapter/gateway tạo 5xx, bad request gây bug | Phân biệt response hop, provider ID, traces |
| **504/timeout** | Provider xử lý chậm | Egress/DNS/pool/timeout budget lỗi | Thời gian DNS/connect/TLS/read, provider status |
| **TLS error** | Provider certificate/cipher issue | Client trust store, clock, SNI, proxy intercept | Handshake class, cert chain, source/destination |
| **Webhook không đến** | Provider delivery queue chậm | Callback URL/firewall/ACK/signature/consumer lỗi | Delivery report và receiver metrics |
| **Business mismatch** | Provider ghi trạng thái sai hoặc delayed settlement | Mapping/DB/outbox/reconciliation lỗi | Nguồn chuẩn hai phía, transaction IDs |

**Mã 4xx thường biểu thị request không hợp lệ theo một contract**, nhưng không có quy tắc “4xx luôn lỗi ứng dụng” hoặc “5xx luôn lỗi vendor”. API và proxy khác nhau có thể đặt code khác; phải đọc tài liệu contract và biết hop nào phát response.

### 5.2. Kiểm tra nguồn gốc mã HTTP

Giả sử client báo **504**. Thứ tự cần biết:

1. Có phải **edge/load balancer của mình** trả 504 vì upstream ứng dụng chậm?
2. Có phải **ứng dụng** tự biến exception gọi SDK thành 504?
3. Có phải **egress proxy** timeout khi kết nối tới provider?
4. Provider **có thật sự trả HTTP 504**, có response body/header/request ID từ provider không?
5. Nếu không có response, đó là **timeout transport**, không nên ghi nhầm thành provider HTTP status.

Ghi trường **error_origin** như app, proxy, provider, transport hoặc unknown. Việc quy tất cả thành “upstream_5xx” sẽ làm mất khả năng xác định nơi cần điều tra.

## 6. 4xx: Lỗi chính sách, contract hay tình trạng nghiệp vụ?

### 6.1. Đừng coi một mã từ chối hợp lệ là outage

Ví dụ PSP từ chối thẻ không đủ hạn mức hoặc tài khoản bị khóa theo quy tắc hợp lệ; việc tăng tỷ lệ **declined** có thể phản ánh thay đổi cấu trúc traffic, không phải API đang ngừng hoạt động. Nên tách:

- **Transport/API failure:** không gọi/không nhận được phản hồi hợp lệ.
- **Valid business decline:** provider trả kết quả từ chối có lý do thuộc quy tắc sản phẩm.
- **Protocol/contract violation:** payload hoặc authorization không hợp lệ.
- **Unknown state:** không biết xử lý đã xảy ra hay chưa.

Mẫu số để đo tỷ lệ thành công phải nhất quán với định nghĩa hành trình. Không cộng thẻ bị từ chối hợp lệ vào lỗi hạ tầng nếu SLI được thiết kế loại chúng; nhưng cũng không bỏ qua các từ chối bất thường có tác động khách hàng.

### 6.2. Các phép phân biệt

| Dữ kiện | Gợi ý xử lý |
| --- | --- |
| 401 tăng ngay sau rotation key nội bộ | Kiểm tra phiên bản credentials và quyền theo quy trình IAM, không công bố outage vendor |
| 403 chỉ với một tenant | Kiểm tra tenant/account, allowlist, scope, quota và policy provider |
| 400/422 tăng ở canary nhưng stable khỏe | Kiểm tra payload mapper, field mới, enum và contract |
| 409 theo cùng idempotency key | Query trạng thái giao dịch thay vì tạo một charge mới |
| 4xx tăng trên mọi client sau thay đổi phía provider | Yêu cầu vendor làm rõ contract/change, giữ evidence và phiên bản |

Không dùng cách “thử bằng key production khác” nếu không có thẩm quyền; không đưa token vào log hay ticket vendor. Trong test hãy dùng **dữ liệu an toàn và credentials có phạm vi đã phê duyệt**.

## 7. 429 và quota: Nhà cung cấp giới hạn hay ứng dụng tạo bão request?

HTTP **429 Too Many Requests** có thể do quota/safety control của nhà cung cấp đang hoạt động **đúng thiết kế**, trong khi nguồn gốc tải vượt hạn mức nằm ở ứng dụng.

### 7.1. Các nguyên nhân cần xét

- Tải người dùng thật tăng vượt capacity plan/account quota.
- SDK tự retry mọi lỗi, làm **số attempt trên một business operation** tăng.
- Nhiều dịch vụ dùng chung một API key, tenant hoặc bucket limit.
- Batch/background job mới tranh quota với transaction quan trọng.
- Client không tôn trọng tín hiệu retry/backoff theo contract.
- Provider thay đổi quota hoặc throttling policy.
- Dịch vụ provider suy giảm và giảm giới hạn bảo vệ để giữ ổn định.

**Không tự coi việc vendor trả 429 là provider outage.** Có thể là giới hạn hợp đồng hoặc backpressure hợp lệ. Nhưng nếu provider đột ngột giảm quota ngoài thỏa thuận, đó có thể là một nguyên nhân bên ngoài cần làm việc với vendor.

### 7.2. Metric tối thiểu

| Metric | Câu hỏi |
| --- | --- |
| **Original requests / logical operations** | Có bao nhiêu yêu cầu thật từ người dùng? |
| **Attempts per logical operation** | Retry có khuếch đại số call tới vendor không? |
| **429 per account/key/endpoint/region** | Một quota chung hay một API bị giới hạn? |
| **Retry delay distribution** | Các lần retry có bùng cùng lúc thay vì được phân tán không? |
| **Provider quota utilization/limit** | Đã chạm hạn mức hợp đồng hay một limit mới? |
| **Business-success per method** | Hành trình quan trọng nào thật sự bị tác động? |

### 7.3. Điều nên làm và điều cần tránh

Nên đánh giá **rate limit có giới hạn, retry budget, exponential backoff với jitter, concurrency/bulkhead, queue ưu tiên**, theo hợp đồng API. Với yêu cầu có tác dụng phụ, cần idempotency và trạng thái nguồn chuẩn.

**Tránh:** tự động tăng retry để “thử cho tới khi được”, chuyển toàn bộ tải sang credential khác để né giới hạn khi không được phép, hoặc xóa khóa idempotency để provider coi mỗi lần gửi là transaction mới.

## 8. 5xx và lỗi từ provider: cần truy dấu đúng hop

### 8.1. Phân tích theo origin

Với một lỗi **502/503/504** từ hệ thống của mình, hãy thu:

- Timestamp có timezone, service/version/region và request/correlation ID.
- HTTP status cuối client thấy.
- Error class và status **tại từng hop**: gateway → app → adapter → egress → provider nếu có.
- **Có response provider hay không**, provider request ID/response headers đã lọc.
- Thời gian DNS, connect, TLS, time-to-first-byte/read và tổng deadline, nếu telemetry hỗ trợ.
- Số attempt, timeout budget, circuit breaker và connection pool pressure.
- Tình trạng nghiệp vụ hoặc transaction query khi thao tác có side effect.

Một provider có thể trả 500 đối với payload hợp lệ vì bug nội bộ; khi đó cần mở vendor ticket, nhưng **client vẫn cần chống retry không an toàn và bảo vệ tải**. Ngược lại, 503 có thể được tạo tại gateway của mình do backend local pool cạn.

### 8.2. Ba kết luận khác nhau

1. **Đã xác minh provider trả 5xx ở endpoint X:** Có response của provider, request ID và khung thời gian phù hợp.
2. **Đường gọi provider lỗi, origin chưa rõ:** Có timeout/connect reset nhưng chưa phân biệt egress, network và provider.
3. **Ứng dụng phát 5xx khi xử lý response hợp lệ:** Trace/exception cho thấy serializer/DB/handler nội bộ thất bại.

Ba tình huống cần người chịu trách nhiệm và biện pháp khác nhau. Một incident cũng có thể chứa **nhiều tình huống cùng lúc**.

## 9. Timeout: request có thể đã thành công phía bên kia

Đây là một trong những phân biệt quan trọng nhất, đặc biệt với **thanh toán, đặt lịch, phát hành vé, chuyển tiền, sửa dữ liệu và webhook**.

### 9.1. Các điểm timeout

| Giai đoạn | Ví dụ | Khả năng giao dịch đã commit bên provider? |
| --- | --- | --- |
| **DNS resolution** | Resolver không trả IP | Thường chưa gửi request đến endpoint, nhưng phải xét các attempt trước đó |
| **Connection/TLS handshake** | Không kết nối hoặc handshake thất bại | Request cụ thể thường chưa gửi payload, trừ khi có attempt khác |
| **Write/send** | Connection reset giữa lúc gửi body | Không thể chắc provider nhận đủ hay chưa nếu thiếu evidence |
| **Read/response wait** | Provider nhận request, client chờ quá deadline | **Có thể đã xử lý/commit thành công** |
| **Client-after-response** | Adapter nhận response nhưng DB ghi kết quả thất bại | Provider có thể hoàn tất nhưng nghiệp vụ nội bộ chưa có record |
| **Callback wait** | Provider đã chấp thuận nhưng webhook đến muộn | Trạng thái nội bộ có thể chưa được cập nhật |

**Một exception timeout không tương đương “giao dịch thất bại”.** Nếu không rõ, ghi trạng thái **UNKNOWN/PENDING_RECONCILIATION** theo thiết kế nghiệp vụ, không tự chuyển thành FAILED rồi thử tạo giao dịch mới.

### 9.2. Xác minh trạng thái bằng nguồn chuẩn

Khi giao dịch có trạng thái chưa rõ:

1. Bảo toàn **business operation ID, idempotency key và provider transaction reference** đã có.
2. Kiểm tra trạng thái qua **query/status endpoint hoặc luồng đối soát được provider hỗ trợ**, có quyền và quota phù hợp.
3. Đối chiếu với Order/Payment/Booking Database và event/callback, không chỉ một nguồn.
4. Tránh phát sinh giao dịch thứ hai khi chưa có quy tắc idempotency và reconciliation được xác minh.
5. Giao owner cho những transaction pending, ghi tuổi tồn và tác động tới khách.
6. Định nghĩa khi nào cần hoàn tiền/sửa dữ liệu/hỗ trợ khách theo thẩm quyền chuyên môn.

Nếu provider không cung cấp trạng thái đáng tin trong outage, cần giảm khả năng tạo transaction không rõ trạng thái và chuyển cấp, thay vì mặc định retry càng nhiều càng tốt.

### 9.3. Retry phải dựa trên hợp đồng idempotency

Idempotency key **không phải bùa hộ mệnh** nếu không hiểu scope và thời gian lưu của provider. Cần xác minh:

- Key gắn với **một ý định nghiệp vụ**, không tạo key mới mỗi lần attempt.
- Cùng key có được phép gửi lại cùng payload không, provider xử lý response thế nào?
- Thời hạn retention, region/account scope và xử lý conflict ra sao?
- Sau timeout, query status bằng reference hay retry có kiểm soát được khuyến cáo?
- Callback bị trùng được consumer xử lý idempotent không?
- Nếu chuyển provider, key/transaction state có được chia sẻ hay cần cơ chế **đối soát riêng**?

Không hứa **exactly-once delivery** chỉ vì broker hoặc SDK ghi như vậy; cần thiết kế **tác dụng phụ quan sát được không lặp** và đối soát theo nghiệp vụ.

## 10. DNS, TLS, mạng và egress: vùng trách nhiệm dễ nhầm nhất

Một API nhà cung cấp có thể khỏe nhưng **chỉ một mạng/vùng của ứng dụng** không truy cập được.

### 10.1. Dấu hiệu phân biệt theo đường kết nối

| Triệu chứng | Giả thuyết | Phép kiểm tra thích hợp |
| --- | --- | --- |
| DNS timeout chỉ ở region A | Resolver, network, cache, outbound DNS path | Resolver errors/latency theo node và vùng, kiểm tra DNS được phép |
| TLS handshake lỗi sau rotation | Certificate/trust store/SNI/mTLS | Error class, trust chain, client version, provider certificate change |
| Connection reset chỉ từ NAT A | NAT pool, firewall, ACL, conntrack, egress route | NAT/egress metrics, network owner, traces theo route |
| Timeout chỉ khi concurrency cao | Connection pool, thread starvation, quota | Pool saturation, socket metrics, original QPS vs attempts |
| Vendor API lỗi từ mọi vùng và mạng độc lập | Provider hoặc common account/quota | Tách credentials, rate limit và provider request IDs |
| Một API ngoài khác cũng lỗi cùng lúc | Shared egress/DNS/network có thể là common cause | So sánh domain, resolver, egress IP, region |

**Không bỏ xác thực TLS, không sửa DNS production theo cách tùy tiện và không gửi request bí mật tới endpoint thử chưa được duyệt.** Mỗi phép kiểm tra nên có phạm vi, thẩm quyền, tính an toàn và bằng chứng.

### 10.2. DNS cache và phiên tồn tại tạo ảnh hưởng không đều

Client A có cached IP và connection lâu sống nên tiếp tục gọi được; instance mới sau autoscale phải phân giải tên và lỗi. Vì vậy provider outage và network outage đều có thể biểu hiện **theo phiên bản instance hoặc thời gian khởi động**, không chỉ theo region. Khi so sánh mẫu test, ghi **DNS cache, connection reuse, deployment age** và trạng thái certificate/token.

### 10.3. Control plane và data plane

Provider control plane lỗi có thể ngăn tạo resource mới trong khi resource hiện tại tiếp tục chạy. Ngược lại, control plane của mình (IAM, KMS, CI/CD, cloud API) lỗi có thể ngăn đội ứng phó rollback dù API provider đang phục vụ. Vì vậy câu hỏi “provider khỏe không?” phải gắn với **khả năng cụ thể**: read, write, authentication, create/delete, status query, webhook hay management API.

## 11. Auth, credentials và API contract: lỗi một tenant không phải toàn provider

### 11.1. Phân đoạn để tránh chẩn đoán sai

| Phân đoạn | Nếu chỉ một nhóm lỗi | Nếu mọi nhóm lỗi |
| --- | --- | --- |
| **API key/account** | Key rotation/scope/quota hoặc tenant mapping riêng | Auth service chung, thay đổi provider, client SDK dùng chung |
| **Endpoint/API version** | Version deprecation, path/payload mapper | Provider front door hoặc shared network |
| **Method/product** | Payment method, SMS route, fraud rule riêng | Adapter/credential/egress dùng chung |
| **Region/source IP** | Egress allowlist, ISP, resolver hoặc region provider | Common DNS, provider global, shared account/quota |
| **Canary/stable release** | Regression trong adapter/SDK/config | Dependency chung hoặc rollout config toàn bộ |
| **New session/existing session** | IdP/token issuance, refresh, clock/cache | Outage diện rộng, nhưng vẫn cần chứng cứ |

**Phân đoạn là bước kiểm tra, không phải bằng chứng nhân quả ngay lập tức.** Canary và stable có thể nhận traffic khác nhau; region A và B có thể dùng data source, DNS hoặc tài khoản vendor khác.

### 11.2. Không thử credential bằng cách phá kiểm soát

Nếu nghi 401 do secret rotation, operator phải theo **IAM runbook**: kiểm tra metadata phiên bản, thời hạn, scope, audit và đối tượng sử dụng, không in token vào log hay gửi secret cho vendor. Tài khoản “dự phòng” không nên là secret dùng chung vô hạn. Nếu SSO/PAM cùng lỗi, chỉ kích hoạt emergency access đúng policy với giám sát và thu hồi.

### 11.3. Contract mismatch và thay đổi phía nhà cung cấp

Một provider có thể thêm giá trị enum, field mới hoặc chuyển API version; client cũ có parser quá chặt nên vỡ dù request/response vẫn phù hợp contract. Ngược lại, provider có thể thật sự vi phạm hợp đồng đã công bố. Cần lưu:

- Contract version và ngày hiệu lực, endpoint/method bị ảnh hưởng;
- payload đã **lọc PII/secrets**, error class, correlation ID;
- cách stable và canary xử lý cùng loại response trên môi trường an toàn;
- thông tin change notice của vendor, test contract và owner follow-up.

**Kết luận công bằng:** Một lỗi có thể bắt đầu từ thay đổi bên ngoài nhưng gây hậu quả lớn vì ứng dụng không có khả năng chịu tương thích. Hậu kiểm cần quan tâm cả **nguồn kích hoạt** và **cơ chế nội bộ khuếch đại**, không chỉ dán nhãn vendor vs client.

## 12. Webhook và xử lý bất đồng bộ: Provider gửi thành công nhưng ứng dụng vẫn sai

Không phải mọi tích hợp dùng request/response đồng bộ. Thanh toán, giao hàng, email/SMS, xác thực định danh và thông báo thường có **callback/webhook**, event bus, retry và xử lý nền.

### 12.1. Bốn mốc thành công khác nhau

| Mốc | Ví dụ thanh toán | Câu hỏi |
| --- | --- | --- |
| **API request accepted** | PSP nhận yêu cầu thanh toán, có reference | Đã nhận hay đã commit? |
| **Provider business result** | Giao dịch được chấp thuận/ghi nhận theo contract | Có kết quả cuối hay còn pending? |
| **Webhook delivered/ACKed** | Provider gọi callback và nhận HTTP 2xx | Ứng dụng chỉ ACK hay đã xử lý bền vững? |
| **Internal business committed** | Order DB ghi đúng payment status và đơn hàng | Người dùng có kết quả hợp lệ, không trùng? |

**ACK webhook không tự chứng minh Order Database đã được cập nhật.** Nếu receiver trả 200 trước khi ghi event vào storage/queue bền vững, một crash có thể làm mất cập nhật. Nếu provider gửi lặp callback, handler không idempotent có thể tạo nhiều đơn.

### 12.2. Phân biệt lỗi phía phát và phía nhận

| Biểu hiện | Khả năng từ provider | Khả năng từ ứng dụng | Bằng chứng phân biệt |
| --- | --- | --- | --- |
| Callback đến muộn | Provider delivery backlog hoặc routing issue | Endpoint không reachable, rate limit, ACK chậm | Provider delivery log và ingress access log |
| Signature verification thất bại | Provider rotate signing key/đổi scheme | Clock skew, dùng sai secret, canonicalization bug | Key version, contract, sanitized sample, error class |
| Provider báo delivered nhưng trạng thái không đổi | Không chắc provider đã gửi đúng account/event | Receiver ACK sớm, queue/DB lỗi, consumer lag | Durable ingest log, event ID, transaction commit |
| Nhiều callback một event | Provider retry theo contract | Dedup key/handler không idempotent | Event ID, attempt number, inbox dedup state |
| Webhook receiver 5xx | Provider payload bất thường | Ứng dụng parser, DB hoặc queue lỗi | Origin 5xx, stack/error class, payload schema |

### 12.3. Khi xảy ra incident webhook

1. Chọn một **provider event ID** và đi theo chuỗi: provider generated → delivery attempts → edge receiver → durable storage → consumer → business record.
2. Ghi mốc thời gian và timezone ở từng điểm; chú ý đồng hồ lệch hoặc event arrival khác processing time.
3. Phân biệt **đến muộn, không đến, được xử lý trùng, chưa commit**.
4. Đánh giá **retention và replay mechanism** của provider theo hợp đồng, không tự gọi replay tất cả.
5. Dùng **idempotency/unique constraints/inbox** đã thiết kế; hạn chế side effects như hoàn tiền, gửi SMS, phát hành vé.
6. Xác minh kết quả nghiệp vụ cuối và những event còn trong DLQ/pending có owner.

Nếu provider thực sự chậm phát webhook nhưng ứng dụng không có phương thức reconcile trạng thái nguồn chuẩn, postmortem cần ghi **khả năng chịu đựng suy giảm** của tích hợp như một yếu tố góp phần.

## 13. Thiết kế telemetry để xác định lỗi đúng lớp

**Mọi phép so sánh cần tin được dữ liệu.** Một dashboard không có freshness và không phân chia theo account/vendor/region dễ tạo kết luận sai.

### 13.1. Bốn lớp chỉ số

| Lớp đo | Chỉ số nên có | Tại sao cần |
| --- | --- | --- |
| **User outcome** | Paid-checkout valid completion, successful new login, delivered notification within business limit | Severity và recovery phải theo ảnh hưởng người dùng |
| **Consumer/application** | Call attempts, timeout/error class, SDK version, pool saturation, circuit state | Xác định cơ chế tích hợp và khuếch đại |
| **Network/proxy** | DNS/connect/TLS latency, reset, NAT exhaustion, egress route status | Không nhầm network với provider |
| **Provider/business reconciliation** | Response status, provider request IDs, transaction query state, webhook age | Đối chiếu ý định và kết quả giữa hai hệ thống |

### 13.2. Những chiều phân tách đặc biệt hữu ích

- **provider_id và endpoint/method**;
- **logical operation type**: authorize, capture, refund, status query, webhook;
- **environment**, **region/AZ**, **source egress**, **account/merchant tenant**;
- **app version**, SDK version, deployment cohort, config revision;
- **payment method / integration mode**, loại khách hàng hoặc gói dịch vụ;
- **attempt number và retry reason**;
- **error origin**: client, SDK, gateway, proxy, provider, unknown;
- **result state**: succeeded, rejected_validly, failed_definitively, pending_unknown, reconciled;
- **timestamp + data freshness**, đặc biệt với sampling và ingest delay.

Đừng gắn **request ID, token, email, số thẻ hoặc transaction ID thô** thành label metric có cardinality cao. Dùng log/trace được kiểm soát và correlation reference đã bảo vệ cho từng giao dịch; metric nên dùng nhãn có tập giá trị hữu hạn.

### 13.3. Phân biệt requests và attempts

Một người dùng bấm mua **một lần** nhưng client/adapter retry năm lần có thể làm metric **HTTP requests** tăng gấp năm trong khi **logical business operations** không tăng. Khi 429 hoặc 5xx xuất hiện:

| Chỉ số | Diễn giải |
| --- | --- |
| 1.000 logical operations | Ý định nghiệp vụ ban đầu |
| 2.800 provider attempts | Có khuếch đại trung bình 2,8 attempts/operation |
| 200 responses 429 | Một phần attempts bị giới hạn |
| 80 operations cuối vẫn pending | Phần ảnh hưởng nghiệp vụ cần xử lý |

Các con số trên **chỉ là ví dụ**; không được chia 200/1.000 và kết luận 20% người dùng lỗi nếu 200 responses thuộc retry của cùng một số ít operations. Cần đo ở **cùng đơn vị** và theo transaction outcome.

### 13.4. Sức khỏe của chính telemetry

Một backend metrics suy giảm có thể khiến chỉ số provider trông tốt lên vì **không còn nhận mẫu lỗi**. Kiểm tra ingest delay, collector drop, trace sampling, timestamps, missing regions và **nguồn đo độc lập** như synthetic journey hoặc business ledger. Ghi rõ khi nào kết quả “không thấy lỗi” chỉ do thiếu dữ liệu.

## 14. Xếp độ mạnh của chứng cứ, không chạy theo tin đồn

Một câu “vendor đang down trên mạng xã hội” hoặc “nhóm khác cũng thấy lỗi” có thể giúp chọn giả thuyết, nhưng chưa đủ để công bố root cause hoặc quyết định thay đổi dữ liệu rủi ro cao.

### 14.1. Nguồn chứng cứ và giới hạn

| Nguồn | Có thể xác minh | Không thể suy ra trực tiếp |
| --- | --- | --- |
| **User SLI và synthetic đầu-cuối** | Chức năng người dùng có thực sự thất bại theo scope | Lỗi nằm ở hop nào |
| **Traces có context** | Thời gian/error origin trên đường gọi cụ thể | Toàn bộ traffic nếu sampling hoặc incomplete |
| **Structured app/egress logs** | Config/version, exception, attempt và network errors | Provider đã commit nếu response không có |
| **Provider response/request IDs** | Provider thấy request cụ thể, đôi khi trạng thái xử lý | Hệ thống mình đã ghi kết quả nghiệp vụ |
| **Provider status/official incident** | Provider xác nhận suy giảm ở dịch vụ/vùng công bố | Tác động chính xác cho tenant hoặc account của mình |
| **Provider support case** | Kết quả điều tra theo transaction/account cụ thể | Mọi thao tác nội bộ đã an toàn |
| **Independent network/client probe** | Giúp tách source route/region | Production load và payload semantics giống hệt |
| **Timeline deployment/change** | Tương quan lỗi với thay đổi | Nhân quả chắc chắn nếu chưa kiểm tra đối chứng |
| **Business reconciliation** | Phần kết quả dữ liệu cuối có nhất quán không | Mọi giả thuyết hạ tầng đều được giải thích |

### 14.2. Cách ghi mức độ chắc chắn

Dùng ngôn ngữ thống nhất:

- **CONFIRMED:** Có bằng chứng đủ cho claim cụ thể, phạm vi rõ.
- **STRONGLY SUPPORTED/CREDIBLE:** Nhiều tín hiệu độc lập ủng hộ, còn giả thuyết cạnh tranh.
- **HYPOTHESIS:** Giải thích có thể kiểm chứng nhưng chưa đủ kết luận.
- **UNKNOWN:** Chưa có nguồn đo; không mặc định là bình thường.
- **CONTRADICTED:** Có dữ kiện mới bác bỏ điều dự đoán của giả thuyết.

Ví dụ: “Provider **đã xác nhận 5xx** ở endpoint X trong 09:10–09:32” có thể là CONFIRMED cho endpoint X, nhưng “**mọi** lỗi Checkout do provider” vẫn là giả thuyết nếu Order Database cũng suy giảm.

## 15. Dòng thời gian và các yếu tố gây nhiễu

**Xảy ra sau không có nghĩa do.** Một bản deploy lúc 09:00 và timeout lúc 09:05 là manh mối, nhưng provider cũng có thể lỗi từ 09:04 hoặc traffic peak khiến một cấu hình cũ bộc lộ giới hạn.

### 15.1. Timeline nên gồm

1. First user impact ước lượng và nguồn.
2. Detected/declared timestamps.
3. Release/config/secret/quota/DNS/network changes của cả các thành phần liên quan.
4. Provider alerts/status timeline có độ trễ công bố và múi giờ.
5. Request/attempt/error theo region/version/account.
6. Những thay đổi giảm thiểu đã được thực hiện, phạm vi và kết quả quan sát.
7. Trạng thái transaction/webhook/backlog qua từng mốc.
8. Mốc recovered/closed theo định nghĩa nội bộ.

**Đồng hồ có thể lệch** và provider status cập nhật muộn; ghi nguồn timestamp và timezone, không ghép timeline bằng giả định các hệ thống đồng bộ tuyệt đối.

### 15.2. Các ví dụ về nhiễu

| Quan sát | Cách suy luận dễ sai | Cách kiểm tra |
| --- | --- | --- |
| Lỗi tăng sau SDK upgrade | “SDK chắc chắn gây lỗi” | So sánh stable/canary cùng traffic và provider endpoint |
| Rollback làm lỗi giảm | “Hoàn toàn do deploy” | Kiểm tra provider hồi phục cùng thời điểm, changes khác và transaction pending |
| Region A lỗi, region B khỏe | “Provider chỉ lỗi region A” | Kiểm tra egress, merchant account, config và traffic khác |
| API latency tăng trong giờ cao điểm | “Provider quá tải” | Kiểm tra client pools, retry amplification và account quota |
| Provider báo recovered cùng lúc 5xx giảm | “Đã phục hồi toàn bộ hệ thống” | Kiểm tra Order DB, callbacks, DLQ, reconciliation và mọi cohort |

### 15.3. Không dùng rollback làm “thí nghiệm” nguy hiểm

Một thay đổi cấu hình đã được chứng minh tương thích có thể được rollback theo runbook để giảm tác động, **không cần biết chắc root cause**. Nhưng nếu rollback làm sai data schema hoặc payment state, phải dừng và chuyển cấp. Kết quả sau rollback là **bằng chứng tăng/giảm độ tin cậy**, không xóa trách nhiệm kiểm tra các hậu quả còn tồn.

## 16. Thiết kế phép kiểm tra so sánh an toàn

Khi muốn phân biệt provider và integration, các **so sánh có kiểm soát** thường hữu ích hơn việc thử ngẫu nhiên nhiều cấu hình production.

### 16.1. Các trục so sánh

| So sánh | Có thể học điều gì? | Yếu tố gây nhiễu cần ghi |
| --- | --- | --- |
| **Stable vs canary app version** | Khả năng regression SDK/config | Traffic mix, feature flags, account dùng khác nhau |
| **Region A vs B** | Network/provider endpoint hay region riêng | Account, quota, dataset, DNS và egress khác |
| **API method X vs Y** | Phạm vi sản phẩm provider hoặc mapper client | Payload semantics, volume và auth scopes |
| **Account/tenant 1 vs 2** | Lỗi theo quota/permission/contract | Traffic, policy, hợp đồng và quyền thử |
| **Independent synthetic vs production** | Provider route có dùng được từ nguồn khác? | Test data, capacity, network, source IP khác |
| **Provider status query vs write API** | Phản hồi chậm của transaction path hay cả status path? | Quota và tính mới của status query |
| **Adapter request vs direct approved probe** | Lỗi có đi qua mapper/client của mình không? | Auth, payload, đường mạng và kiểm soát bảo mật |

### 16.2. Nguyên tắc thử nghiệm

- **Không gửi giao dịch thật trùng** để kiểm tra provider; dùng sandbox hoặc test account/method được phê duyệt.
- **Không loại bỏ TLS verification, MFA, quota protection** hay đưa key vào script chat.
- Không dùng một client probe có source IP/credential khác để kết luận hai đường hoàn toàn tương đương.
- Trước khi so sánh, xác nhận **đơn vị đo, traffic cohort, thời gian, region và loại request** tương đồng.
- Thực hiện thao tác read-only hoặc synthetic không side effect khi phù hợp; với thay đổi production phải có scope, owner, approval, stop condition.
- Kết quả test **sandbox không thể suy rộng chắc chắn** sang production nếu giới hạn tài khoản, lưu lượng hoặc data plane khác.
- Nếu phép thử đã có nguy cơ gây hại, có thể chọn **tabletop và evidence hiện có** rồi ghi NOT TESTED cho phần chưa xác nhận.

### 16.3. Counterfactual hợp lý

Thay vì hỏi “PSP có lỗi không?”, hỏi: **Nếu lỗi do adapter phiên bản v2, ta kỳ vọng stable v1 ra sao? Nếu lỗi do shared egress, các API ngoài khác qua cùng route ra sao? Nếu lỗi do provider tenant quota, account khác có biểu hiện gì?**

Mỗi giả thuyết phải có **một dự đoán có thể sai**. Không thiết kế phép thử chỉ để chứng minh ý kiến ban đầu của một nhóm.

## 17. Cây quyết định triage vendor hay integration

~~~mermaid
flowchart TD
    A["User journey suy giảm; tạo incident theo impact"] --> B["Xác minh dữ liệu còn mới, phân đoạn và thời điểm"]
    B --> C{"Có response thật từ provider?"}
    C -->|"Không / transport failure"| D["Kiểm tra DNS, connect, TLS, egress, client deadline và attempt"]
    C -->|"Có"| E["Tách status provider khỏi status proxy/app; đọc provider request ID"]
    D --> F{"Lỗi chỉ ở source region/version/account?"}
    E --> F
    F -->|"Có"| G["So sánh config, SDK, credential, quota, route và cohort"]
    F -->|"Không / chưa rõ"| H["So sánh client paths độc lập, status và vendor evidence"]
    G --> I["Ghi giả thuyết, bằng chứng và owner cho phép thử tiếp"]
    H --> I
    I --> J{"Thao tác có side effect hoặc state UNKNOWN?"}
    J -->|"Có"| K["Bảo toàn transaction ID; idempotency và reconciliation trước retry/shift"]
    J -->|"Không"| L["Đánh giá giảm tải, rollback/feature flag theo runbook và quyền"]
    K --> M["IC điều phối quyết định an toàn, vendor liaison khi cần"]
    L --> M
    M --> N["Xác minh user outcome, data state, callbacks, backlog"]
    N --> O{"Đủ bằng chứng khôi phục?"}
    O -->|"Chưa"| I
    O -->|"Có"| P["Cập nhật recovered/remaining impact, đóng theo policy và hậu kiểm"]
~~~

**Cây quyết định là công cụ tư duy**, không khẳng định chỉ một trong hai bên lỗi. Có thể cùng lúc tồn tại provider degradation, client retry amplification và DB commit failure. Khi gặp hard stop về dữ liệu/bảo mật, phải chọn **không thao tác rủi ro** hoặc phương án an toàn khác theo policy.

## 18. Quy trình điều tra từng giai đoạn trong Incident Command

### 18.1. Giai đoạn A — Nhận tín hiệu, đánh giá impact

Người trực ghi **hành trình, tác động, phạm vi, first observed, độ mới dữ liệu**, sau đó tuyên bố/escalate theo chính sách. Không chờ vendor xác nhận mới mở incident nếu người dùng đang bị ảnh hưởng rõ ràng.

### 18.2. Giai đoạn B — Gọi đúng owner

IC hoặc điều phối viên phân workstream:

- **Product/on-call:** đo kết quả người dùng, cohort, cách suy giảm chức năng.
- **Integration owner:** SDK/config, error mapping, attempts, idempotency và callback.
- **Network/Platform:** DNS, TLS, egress, proxy, NAT, cluster/region và telemetry plane.
- **Data/Payments owner:** trạng thái transaction, business invariants, reconciliation.
- **Vendor liaison:** provider status, kênh hỗ trợ và contract/escalation.
- **Communications:** thông điệp theo facts/unknowns, lịch cập nhật.
- **Scribe:** timeline và decision record, tránh thay đổi song song xung đột.

Không cần mọi vai trò cho một incident nhỏ; nhưng **miền rủi ro có liên quan** phải có người đánh giá đúng. IC điều phối, không mặc nhiên phê duyệt bỏ kiểm soát dữ liệu.

### 18.3. Giai đoạn C — Đặt giả thuyết cạnh tranh

Một bảng có thể là:

| Hypothesis | Dữ kiện ủng hộ | Dữ kiện chống/giới hạn | Phép kiểm tra an toàn | Owner |
| --- | --- | --- | --- | --- |
| PSP-A lỗi endpoint authorize | Tăng timeouts liên provider A | PSP status vẫn xanh, config vừa đổi | Provider IDs, independent status query, vendor ticket | Vendor liaison + Payments |
| Adapter SDK timeout quá ngắn | Chỉ canary v2 lỗi nhiều | Stable nhận traffic khác | Compare timeout setting, traces per cohort | Integration owner |
| Shared egress bị giới hạn | Nhiều external APIs có connection errors | Region B không lỗi | NAT/egress metrics và path comparison | Network owner |
| PSP account quota cạn | 429 tăng với hai ứng dụng | Một số method vẫn thành công | Quota usage, attempts per logical operation | Payments + Vendor liaison |
| Order DB commit lỗi sau provider accepted | Pending transactions và DB errors | Provider authorization còn thành công | Reconciliation/correlation, DB commit audit | Data owner |

Ở mỗi checkpoint IC hỏi: **giả thuyết nào được củng cố, giả thuyết nào bị bác bỏ, hành động nào an toàn nhất và ai quyết định?**

### 18.4. Giai đoạn D — Giảm tác động nhưng giữ bằng chứng

Có thể cân nhắc giảm load/retry, giới hạn phương thức giao dịch, rollback config đã chứng minh hoặc chuyển đường tích hợp đã thử. Mỗi thao tác có **owner, approval, canary/scope, stop condition và verification**. Tránh thực hiện nhiều thay đổi độc lập cùng lúc khiến không thể biết điều gì có tác dụng.

### 18.5. Giai đoạn E — Xác nhận phục hồi và hậu quả tồn

Provider service khỏe trở lại **không đủ**: kiểm tra giao dịch pending, Order Database, callback, queue, khách đã nhận xác nhận, cohort/region, quyền đặc biệt còn mở. Truyền thông phân biệt **mitigated, recovered, closed** theo chính sách và chứng cứ.

## 19. Mẫu runbook điều tra sự cố tích hợp

YAML sau là **khung tài liệu đào tạo**, không phải cấu hình thực thi production. Các giá trị cụ thể phải được thay bằng danh mục/runbook được phê duyệt.

~~~yaml
runbook:
  id: rb-provider-integration-triage
  version: "example-1.0"
  journey_id: paid-checkout
  dependency_id: payment-provider-a
  consumer_service_id: payment-adapter
  environment: production
  owner_team: payments-integration

  trigger:
    - valid_checkout_completion_decreases
    - provider_call_timeout_or_error_increases
    - payment_order_consistency_alert

  owner_routes:
    incident_command: incident-duty
    consumer_owner: checkout-oncall
    integration_owner: payments-oncall
    network_owner: platform-network-duty
    data_owner: payments-data-duty
    vendor_contact: approved-vendor-support-route

  required_evidence:
    - user_journey_sli_by_region_and_payment_method
    - metric_freshness_and_coverage
    - error_origin_and_transport_phase
    - sdk_release_and_configuration_revision
    - original_operations_and_attempts
    - provider_request_ids_without_sensitive_payload
    - pending_transaction_and_reconciliation_status

  hypotheses:
    - id: external_provider_degradation
      discriminator: provider_response_and_independent_evidence
    - id: sdk_or_timeout_regression
      discriminator: version_scoped_behavior_and_config_diff
    - id: egress_or_dns_failure
      discriminator: network_error_origin_and_source_region
    - id: account_quota_or_auth_failure
      discriminator: error_subtype_and_provider_account_limits
    - id: internal_commit_or_webhook_failure
      discriminator: durable_event_and_order_payment_reconciliation

  safety:
    no_blind_retry_for_unknown_payment_state: true
    no_unapproved_provider_switch: true
    no_sensitive_data_in_incident_chat: true
    require_authorized_changes: true
    stop_if:
      - suspected_duplicate_charge
      - uncontrolled_data_inconsistency
      - loss_of_reliable_verification_signals
      - customer_impact_outside_approved_scope

  verification:
    - legitimate_payment_checkout_journey_recovers
    - pending_provider_transactions_are_reconciled_or_owned
    - order_and_payment_records_are_consistent
    - callback_queue_and_dead_letter_backlog_are_accounted_for
    - affected_tenants_regions_and_methods_are_checked

  decision_record:
    require_incident_id: true
    record_owner_approver_actor_and_timestamp: true
    record_facts_hypotheses_unknowns: true
    record_next_update_at: true
    record_residual_risks_and_action_owners: true
~~~

**Runbook này là hướng chẩn đoán**, không được dùng để tự động retry hoặc đổi nhà cung cấp. Các thay đổi liên quan tiền, dữ liệu và khách hàng phải tuân theo thẩm quyền nghiệp vụ/kỹ thuật đã định nghĩa.

## 20. Mở vendor escalation hiệu quả và đúng quyền

Liên hệ nhà cung cấp **sớm khi có bằng chứng đáng tin hoặc tác động nghiêm trọng**, nhưng không trì hoãn những bước giảm thiểu nội bộ an toàn. Một vendor ticket tốt phải đủ thông tin để họ tìm đúng request/account mà không tiết lộ dữ liệu ngoài cần thiết.

### 20.1. Nội dung mẫu

~~~text
VENDOR INCIDENT ESCALATION
Internal incident reference: <INC-ID>
Vendor/product/endpoint/API operation: <phân đoạn cụ thể>
Vendor account/tenant/region: <định danh được phép chia sẻ>
First observed: <timestamp + timezone>
Current observed window: <thời gian và độ tin cậy>
Customer impact: <hành trình, tỷ lệ thành công, vùng, loại request>
Symptom: <timeout phase / provider HTTP code / webhook delay>
Known facts: <bằng chứng, data source, age/freshness>
Competing hypotheses: <phía provider, network, SDK, quota>
Client-side checks completed: <release, config, DNS/TLS, rate limits>
Provider request/correlation references: <ID đã được lọc nhạy cảm>
Business states at risk: <pending/unknown transaction count, không gửi PII>
Assistance requested: <xác minh endpoint incident, transaction query, quota>
Internal liaison route: <approved channel/role>
Next checkpoint: <timestamp + timezone>
~~~

### 20.2. Quy trình đối thoại với vendor

1. Nêu **phạm vi có bằng chứng**, không mở đầu bằng lời khẳng định bên nào có lỗi.
2. Yêu cầu vendor cung cấp **trạng thái endpoint/tenant/account**, nếu có, và cách đối chiếu request IDs.
3. Phân biệt **incident acknowledged**, **provider mitigated** và **user journey recovered**.
4. Nếu vendor yêu cầu payload, kiểm tra **phân quyền, lọc dữ liệu, hợp đồng và kênh chuyển bảo mật**.
5. Ghi ticket ID, người chịu trách nhiệm theo dõi, mốc liên lạc và nguồn bằng chứng.
6. Không tin vào ETA chưa có căn cứ; nếu vendor cung cấp ước lượng, truyền thông theo **mức độ chắc chắn và chính sách**.
7. Khi vendor kết thúc incident, vẫn theo dõi **transaction/callback/backlog** ở hệ thống mình.

### 20.3. Một vendor có thể không xác nhận root cause ngay

Vendor status page có thể trễ, biểu hiện chỉ nằm ở một merchant account, và support tuyến đầu có thể chưa thấy sự cố. Không vì vậy ép kết luận là lỗi client. Ghi **external provider hypothesis remains open** và tiếp tục thu dữ kiện độc lập. Ngược lại, vendor xác nhận lỗi endpoint không miễn đội mình khỏi nhiệm vụ xử lý **retry storm hoặc mất dữ liệu bên trong**.

## 21. Phân quyền và điều phối khi tranh luận “lỗi của ai?”

Điều quan trọng trong Incident Command không phải giành quyền **đặt nhãn nguyên nhân**, mà là phân tách **các công việc có thể tiến hành song song**.

| Workstream | Người phụ trách | Kết quả cần báo về IC |
| --- | --- | --- |
| **User impact** | Product on-call | Hành trình/nhóm khách nào lỗi, timestamp, SLI, unknown segments |
| **SDK and adapter** | Integration owner | Version/config, origin exception, attempt amplification và hypothesis |
| **Network and access** | Platform/network | DNS/TLS/egress status, scope region/node, đường điều khiển |
| **Provider liaison** | Vendor owner | Official updates, request/transaction references, kênh hỗ trợ |
| **Data integrity** | Data/payment owner | Pending transactions, idempotency, order consistency và hard stops |
| **Mitigation** | Technical Lead và approvers | Đề xuất, điều kiện an toàn, scope, thực thi/change ID, kết quả |
| **Communications** | Communications lead | Bản tin đã duyệt, phạm vi đã xác minh, lần cập nhật tới |
| **Timeline** | Scribe | Facts, hypotheses, decisions, actions và evidence links |

### 21.1. Nguyên tắc điều phối

- IC có thể **đề nghị kiểm tra nhanh một giả thuyết** và gộp workstream, nhưng không tự quyết định bỏ kiểm tra idempotency hoặc thẩm quyền dữ liệu.
- Một nhóm tuyên bố “PSP đã lỗi” phải cung cấp **claim cụ thể + evidence**; nhóm khác có quyền đưa giả thuyết cạnh tranh mà không bị coi là “cản trở”.
- Nếu provider đang lỗi và ứng dụng retry quá mạnh, **cả hai workstream** phải được xử lý.
- Một người phụ trách **canonical incident record**; các DM hoặc ticket vendor cần được tóm tắt trở lại timeline.
- Việc công bố cho khách hàng đi qua **đúng thẩm quyền Communications**, không sao chép trực tiếp giả thuyết kỹ thuật trong bridge.

### 21.2. Mẫu cập nhật IC ngắn

> “09:20 — Paid-checkout ở region A còn suy giảm; dữ liệu hành trình mới nhất cách hiện tại khoảng 1 phút. Đã xác minh Payment Adapter tăng read-timeout, nhưng chưa xác định timeout do provider hay egress. Stable version ít lỗi hơn canary; Payments kiểm tra SDK config, Network kiểm tra NAT/egress, Vendor liaison gửi request references. Có 48 giao dịch trạng thái chưa rõ, chưa được retry. Next checkpoint 09:30. Chưa công bố root cause.”

Số và thời gian chỉ là ví dụ đào tạo. **Thông điệp ngắn nhưng có độ chắc chắn và owner** hữu ích hơn một chuỗi phỏng đoán dài.

## 22. Chọn biện pháp giảm thiểu theo vị trí lỗi và rủi ro

Mỗi kết luận kỹ thuật nên dẫn tới **phương án có điều kiện**, không phải danh sách lệnh phải chạy.

| Tình huống có bằng chứng | Biện pháp có thể cân nhắc | Điều kiện an toàn và người có quyền |
| --- | --- | --- |
| SDK/config mới gây lỗi theo cohort | Rollback config/release hoặc tắt feature flag | Compatibility, data state, owner phê duyệt, SLI theo cohort |
| Client retry khuếch đại 429/provider load | Giảm retry budget/concurrency, backoff/jitter, rate limiting | Không bỏ tác vụ cần xử lý; queue/timeout/idempotency được thiết kế |
| DNS/egress nội bộ suy giảm | Chuyển qua route dự phòng đã thử, sửa config theo runbook | Platform owner, TLS/auth không bị bỏ qua, scope/rollback rõ |
| Provider endpoint thực sự suy giảm | Degraded mode, circuit breaker, tạm dừng tính năng, backup path | Business risk owner, tác động khách hàng, dữ liệu/transaction unknown |
| Provider throttling theo account quota | Điều tiết traffic, ưu tiên operation thiết yếu, xin nâng quota | Contract, giới hạn, owner vendor và nội bộ, không lách policy |
| Webhook receiver/queue lỗi | Phục hồi ingest/consumer, replay có kiểm soát khi đủ điều kiện | Durable event IDs, dedup, nguồn chuẩn, owner dữ liệu |
| Provider approved nhưng Order DB chưa commit | Reconciliation, sửa dữ liệu được duyệt, giới hạn giao dịch mới | Data/Finance owner, chống thu trùng, giữ evidence |
| Không đủ nguồn dữ liệu tin cậy | Chọn biện pháp ít rủi ro, dừng thay đổi khó đảo, chuyển cấp | IC phối hợp owner, ghi unknowns và thời điểm kiểm tra lại |

### 22.1. Chuyển sang nhà cung cấp B không tự giải quyết giao dịch A

Một switch PSP-A → PSP-B có ít nhất năm điều kiện:

1. B thực sự có thể phục vụ **method, currency, account, region và quota** cần thiết.
2. Adapter, callback, reconciliation, idempotency và dữ liệu của B **đã được kiểm thử**.
3. Có cách quản lý **pending transactions tại A** để không tạo charge thứ hai khi người mua thử lại.
4. Business/Finance và owner kỹ thuật có **thẩm quyền duyệt** tác động và rủi ro trong phạm vi.
5. Có telemetry theo provider/cohort và cách dừng/failback an toàn.

Khi một điều kiện chưa đạt, phương án hợp lệ có thể là **tạm ngừng phương thức trả trước có giới hạn, duy trì phương thức thay thế được phép**, và hướng dẫn khách kiểm tra tình trạng thay vì retry mù.

### 22.2. Không biến giảm tải thành mất dữ liệu

Giảm concurrency hoặc mở circuit breaker có thể làm request mới bị từ chối nhanh hơn thay vì timeout dài. Điều đó giúp bảo vệ tài nguyên nhưng vẫn là **ảnh hưởng người dùng** cần đo và thông báo. Nếu yêu cầu đã được nhận để xử lý bất đồng bộ, đảm bảo có durable queue và khả năng replay an toàn; không “drop” công việc mà báo thành công giả.

## 23. Quyền quyết định và các hard stop trong sự cố tích hợp

| Quyết định | Người đánh giá/thẩm quyền thường cần | Điểm không được tự bỏ qua |
| --- | --- | --- |
| Mở/đổi severity và major incident | On-call, IC theo incident policy | Tác động người dùng và dữ liệu được ghi trung thực |
| Rollback adapter | Technical/Service owner và change approver | Schema/API/event compatibility, stop condition |
| Đổi route mạng/egress | Platform/network owner | Security, certificate verification, scope và recovery path |
| Chuyển PSP/provider | Payments + Business/Finance risk owner, Technical Lead | Idempotency, pending A, contract, quota, reconciliation |
| Replay callback/transaction | Data/Payments owner và operator được ủy quyền | Không nhân bản side effects, có trạng thái nguồn chuẩn |
| Kích hoạt emergency access | IAM/Security theo policy | Audit, quyền tối thiểu, thời hạn, thu hồi |
| Công bố outage/root cause/ETA | Communications authority và chuyên trách liên quan | Facts được kiểm chứng, data/privacy, không bịa ETA |
| Tuyên bố recovered/closed | IC theo policy và owner xác minh | User outcome, dữ liệu, backlog, residual issues |

### 23.1. Hard stops thường gặp

- **Không biết một payment/booking operation đã commit hay chưa** và chưa có cách chống trùng đáng tin.
- Không có telemetry để xác nhận tác động của một thay đổi có hậu quả lớn.
- Thao tác mới vượt phạm vi ủy quyền, khu vực hoặc đối tượng khách hàng được phê duyệt.
- Nghi mất dữ liệu, rò rỉ dữ liệu, mất audit hay làm sai tính nhất quán.
- Đường fallback có dấu hiệu tạo tác dụng phụ kép hoặc provider B chưa đáp ứng điều kiện chuyển.
- Một biện pháp có nguy cơ làm lỗi lan rộng sang nhiều dịch vụ dùng chung.

Một người có đặc quyền admin không tự có quyền chấp nhận rủi ro tài chính, riêng tư hoặc dữ liệu. Khi gặp hard stop, **dừng phương án đó**, đánh giá biện pháp ít rủi ro hơn và chuyển cấp đúng miền.

## 24. Điều kiện khôi phục phải dựa trên nghiệp vụ, không chỉ status page

### 24.1. Ba mốc khác nhau

- **Mitigated:** Tác động đã được giảm có ý nghĩa, có thể nhờ circuit breaker, tạm dừng tính năng hoặc chuyển đường đã kiểm thử; chưa chắc hành trình đầy đủ đã trở lại.
- **Recovered:** Hành trình/người dùng đạt điều kiện vận hành bình thường theo chính sách, dữ liệu và rủi ro quan trọng đã được kiểm soát/xác minh.
- **Closed:** Đã hoàn thành các điều kiện đóng incident về theo dõi, truyền thông, handoff và quản lý hậu quả còn tồn; không đồng nghĩa mọi action cải tiến hậu kiểm đã xong.

### 24.2. Checklist bằng chứng sau provider hoặc adapter recovery

| Lớp | Bằng chứng cần có |
| --- | --- |
| **Customer journey** | Thanh toán/đăng nhập/gửi thông báo đầu-cuối đạt tiêu chí theo cohort bị ảnh hưởng |
| **Integration calls** | Error/timeout/429 trở về mức chấp nhận, retry amplification được kiểm soát |
| **Provider state** | Endpoint và transaction query hoạt động với đúng account/region/method |
| **Internal persistence** | Order/Payment/Booking records đúng, idempotency không tạo bản ghi trùng |
| **Async pipeline** | Callback, consumer, queue lag, DLQ và webhook tồn có owner hoặc đã xử lý |
| **Segmentation** | Không bỏ qua tenant/vùng/method ít traffic hoặc đường mới bật lại |
| **Operational tools** | Telemetry đủ mới; quyền JIT/break-glass được đóng; timeline có evidence |
| **Communication** | Bản cập nhật nêu rõ phần đã khôi phục, phần còn lại và nguồn hỗ trợ |

### 24.3. Những câu không được suy diễn

“Provider incident resolved” **không chứng minh** khách hàng nhận đủ đơn/vé. “Webhook queue đã trống” **không chứng minh** mọi sự kiện đã xử lý đúng nếu có event bị bỏ hoặc duplicate. “API 200” **không chứng minh** tiền và đơn nhất quán. Cần đo **business invariants và hậu quả còn tồn**.

## 25. Tình huống A — PSP timeout: nhà cung cấp hỏng hay adapter mới có lỗi?

### 25.1. Bối cảnh

Nền tảng bán vé có **Booking API → Payment Adapter → PSP-A**, sử dụng **Order Database**, **Event Bus** và **Ticket Issuer**. PSP-B là phương án dự phòng đã tích hợp nhưng chưa thử gần đây với một số phương thức thanh toán. Từ 09:08:

- Tỷ lệ người mua hoàn tất **trả tiền và nhận vé hợp lệ** ở region A giảm từ khoảng 97% xuống 72%.
- Adapter log ghi **read timeout** khi gọi PSP-A, nhưng không có response HTTP nào từ PSP cho các attempt đó.
- PSP-A status page chưa báo outage; một nhóm nội bộ cho biết subscription renewal cũng chậm.
- Lúc 09:00 đã deploy SDK adapter v2 với read timeout từ 8 giây xuống 2 giây.
- Connection pool sử dụng tăng và có nhiều retry. Một số giao dịch được PSP ghi nhận đã **authorized**, nhưng Order Database chưa có bản ghi kết quả.

Những số liệu, mốc giờ, tên sản phẩm và timeout chỉ là **giả định để học**, không phải khuyến nghị cấu hình thực.

### 25.2. Bảng bằng chứng và dự đoán

| Giả thuyết | Dự đoán có thể kiểm tra | Bằng chứng hiện có | Trạng thái ban đầu |
| --- | --- | --- | --- |
| **H1: PSP-A tăng latency** | Provider request IDs và latency phía provider tăng trên cùng account/endpoint | Status page chưa báo; chưa có support data | HYPOTHESIS |
| **H2: SDK v2 timeout quá ngắn** | v2 lỗi nhiều hơn v1 trong cohort/đường gọi tương tự | Thay read timeout đúng trước thời gian lỗi | CREDIBLE, chưa chứng minh |
| **H3: Egress của region A bị nghẽn** | Các API ngoài khác dùng cùng egress cũng tăng connect/read time | Chưa có egress metrics | UNKNOWN |
| **H4: Retry khuếch đại tải** | Attempts/logical operation tăng nhanh; quota/connection pool cạn | Pool pressure và retries tăng | CREDIBLE |
| **H5: Lỗi Order DB commit sau provider success** | PSP authorized transaction nhưng nội bộ chưa commit order | Có một số record PSP authorized / order missing | CONFIRMED cho một phần trường hợp, cần đối soát đầy đủ |

**Điểm quan trọng:** H2 và H5 có thể cùng đúng. Có thể adapter timeout sớm, ứng dụng cho rằng request thất bại, đồng thời logic ghi đơn bỏ sót các transaction đã được provider chấp thuận.

### 25.3. Kế hoạch điều tra mười lăm phút đầu

| Bước | Hành động | Owner | Đầu ra |
| --- | --- | --- | --- |
| **1** | Xác nhận legitimate paid-ticket completion và dữ liệu đủ mới theo region/payment method | Booking owner | Impact, scope, severity đề xuất |
| **2** | Phân loại timeout thành DNS/connect/TLS/write/read và có/không có provider response | Integration owner | Error origin và giai đoạn timeout |
| **3** | So sánh v1/v2 trên cohort tương đồng, check SDK diff/connection pool | Integration owner | Bằng chứng ủng hộ/bác bỏ H2 |
| **4** | Đọc NAT/egress/DNS telemetry và API ngoài khác qua cùng route | Network owner | Bằng chứng về H3 |
| **5** | Đo attempts per logical operation, 429 và queue pressure | Payments owner | Có retry amplification không |
| **6** | Tra provider transactions qua reference/đường đối soát được duyệt, đối chiếu order/ticket | Data + Payments owners | Tập UNKNOWN cần xử lý, không retry mù |
| **7** | Gửi vendor ticket có request IDs và scope, không kết luận lỗi nếu chưa xác minh | Vendor liaison | Ticket ID, thời điểm phản hồi tiếp |

### 25.4. Quyết định giảm thiểu an toàn

Giả sử so sánh cùng phân đoạn cho thấy v1 ổn định hơn v2 và cấu hình v2 có timeout quá ngắn. Technical Lead đề xuất **rollback v2 có giới hạn** sau khi xác minh compatibility với schema/event; business owner đồng thời xem xét **tạm hạn chế tạo giao dịch trả trước mới** nếu không thể đối soát transaction UNKNOWN đủ nhanh.

**Không chuyển tự động tất cả traffic sang PSP-B** khi PSP-A còn giao dịch pending và đường B chưa được kiểm chứng với phương thức cụ thể. Nếu rollback thành công nhưng còn các transaction đã authorized mà chưa phát vé, incident có thể **mitigated**, chưa chắc **recovered**.

### 25.5. Kết quả hậu kiểm giả định

Sau kiểm tra, nguyên nhân chính của tỷ lệ lỗi giao dịch mới là **client-side timeout regression** trong SDK v2. Provider PSP-A có một đợt tăng latency ngắn nhưng vẫn trong giới hạn contract phần lớn thời gian. Việc retry và ghi trạng thái chưa rõ làm tăng tác động. Bài học nên chuyển thành:

- Contract/performance tests cho SDK timeout budget;
- Metric phân biệt logical operations và attempts;
- Giới hạn retry/idempotency và reconciliation;
- Cảnh báo transaction authorized nhưng chưa có ticket;
- Quy trình điều tra vendor có bằng chứng và tránh quy kết sớm.

Một postmortem không đổ lỗi ghi **chuỗi yếu tố góp phần**, không đóng bằng câu “kỹ sư cấu hình nhầm”.

## 26. Tình huống B — Đăng nhập lỗi với SaaS Identity Provider

### 26.1. Bối cảnh

Ứng dụng của doanh nghiệp dựa vào **SaaS Identity Provider (IdP)** để tạo phiên OAuth/OIDC. SSO nhân viên vào dashboard cũng phụ thuộc cùng nhà cung cấp. Lúc 11:10, người dùng mới không đăng nhập được, nhưng nhiều phiên cũ còn hoạt động. Các lỗi được ghi nhận là 401/invalid token; lúc 10:55 đội IAM có thay đổi signing-key cache và một ứng dụng đổi OIDC discovery URL.

**Có ít nhất bốn giả thuyết:**

| Giả thuyết | Phép kiểm chứng an toàn |
| --- | --- |
| IdP không cấp token mới | Token issuance SLI, vendor incident, synthetic login được phê duyệt ở nguồn độc lập |
| Client sử dụng issuer/audience sai | Config diff, error subtype, contract/OIDC discovery có thẩm quyền |
| JWKS/signing-key cache lỗi sau rotation | Key ID, cache refresh và token verification error, không in token thô |
| Shared network/DNS chặn discovery/token endpoint | DNS/TLS/source-region telemetry và đường truy cập độc lập |

**Đừng kết luận “IdP down” chỉ từ 401.** Nhiều 401 do ứng dụng từ chối token không hợp lệ theo đúng chính sách. Nhưng khi nhiều ứng dụng, nhiều vùng và token issuance độc lập cùng thất bại, giả thuyết provider-side tăng độ tin cậy.

### 26.2. Hai đường kết quả cần đo

1. **Người dùng mới tạo phiên đúng quyền**, không chỉ user đã có cookie/token.
2. **Nhân viên ứng phó vào được công cụ** hoặc đường dự phòng được phê duyệt, không phụ thuộc phiên SSO cũ.

Đây là **common-mode failure** có thể khiến khả năng điều tra/rollback giảm đúng lúc sản phẩm hỏng. Khi thiếu đường truy cập bình thường, dùng quy trình IAM/Security emergency access đã được thiết kế, có scope, giám sát và revoke; không bỏ MFA hoặc cho phép truy cập mọi tài khoản để “tăng availability”.

### 26.3. Khôi phục

Sau khi IdP hoặc cấu hình client được sửa, kiểm chứng **new login, refresh, logout/session invalidation và quyền truy cập đúng** theo các nhóm người dùng bị ảnh hưởng. Nếu signing-key issue khiến token bị từ chối, kiểm tra các phiên/token đã phát và tác động bảo mật theo owner chuyên trách. Đóng incident sau khi Communications cập nhật tác động còn tồn và đường truy cập khẩn được đối soát, thu hồi.

## 27. Tình huống C — Provider gửi SMS báo thành công nhưng khách không nhận

### 27.1. Bối cảnh

Appointment API ghi lịch hợp lệ, phát event vào Event Bus, Notification Worker gọi **SMS Provider**. API provider trả HTTP 202 Accepted. Sau một giờ, nhiều người vẫn không nhận được SMS.

**HTTP 202 chỉ có thể biểu thị provider đã chấp nhận xử lý theo contract**; không tự chứng minh tin nhắn đã được giao đến thiết bị. Thực tế tùy nhà cung cấp có thể có delivery receipt, pending state, failed final state hoặc webhook.

### 27.2. Cây phân biệt đường giao

~~~mermaid
flowchart TD
    A["Khách chưa nhận SMS"] --> B{"Appointment đã commit đúng?"}
    B -->|"Chưa"| C["Lỗi luồng nghiệp vụ nội bộ; xử lý slot/data"]
    B -->|"Rồi"| D{"Event đã được lưu/gửi bền vững?"}
    D -->|"Chưa"| E["Điều tra outbox/broker/producer"]
    D -->|"Rồi"| F{"Worker đã gọi provider và có message ID?"}
    F -->|"Chưa"| G["Điều tra queue/consumer/retry"]
    F -->|"Rồi"| H{"Provider delivery state là gì?"}
    H -->|"Pending"| I["Theo dõi hạn nghiệp vụ, provider delay hypothesis"]
    H -->|"Rejected/Failed"| J["Kiểm tra số, route, opt-in, template, account, policy"]
    H -->|"Delivered"| K["Đối chiếu nguồn receipt, hành vi thiết bị và hỗ trợ"]
    H -->|"Unknown"| L["Gọi status query/vender liaison, ghi vùng mù"]
~~~

### 27.3. Phân công và kết luận

- **Appointment owner:** lịch có hợp lệ không, có slot/payment mismatch không?
- **Messaging owner:** event durable chưa, queue lag, DLQ, consumer idempotent chưa?
- **Integration owner:** request/recipient/template đúng, 202 contract nghĩa là gì?
- **SMS vendor liaison:** delivery receipt status, carrier/region/account delay và trạng thái vendor.
- **Communications/CS:** hướng dẫn người dùng **tra cứu mã lịch qua kênh an toàn khác** nếu được duyệt, tránh họ đặt lặp.

Sự cố có thể được phân loại là **vendor delivery failure**, **internal event-processing failure** hoặc **một kết hợp**. Kết quả user-facing phải đo theo cam kết SMS hoặc chức năng xác nhận; không gộp thành lỗi tạo lịch nếu lịch đã commit hợp lệ và SMS là bước hậu xử lý.

## 28. Tình huống D — Managed database và CDN: trách nhiệm chia sẻ

### 28.1. Managed database

Cloud provider vận hành một managed database. Ứng dụng thấy query timeout và connection exhausted. Có thể là:

- Provider storage/network/control-plane degradation;
- Query/index regression của mình;
- Connection pool hoặc client retry storm;
- Quota/config của tài khoản;
- Một failover provider tự động làm client không xử lý reconnect đúng;
- Region/AZ có lỗi nhưng chỉ một phân đoạn ứng dụng chịu ảnh hưởng.

| Dấu hiệu | Điều cần phân biệt |
| --- | --- |
| Provider thông báo failover | Ứng dụng có xử lý DNS/reconnect/transaction replay đúng không? |
| CPU/IOPS DB cao | Workload/query mới hay platform degradation? |
| Connection errors | Instance restart, credential, network, pool exhaustion hay DB endpoint? |
| Replica lag tăng | Tải/replication, lỗi storage hoặc vấn đề writer ownership? |
| Backup/restore không hoạt động | Provider control plane, IAM/KMS, backup chain hay cấu hình của mình? |

**Không tự động gán mọi lỗi managed DB cho cloud provider**. Nhà cung cấp sở hữu phần nền tảng, nhưng ứng dụng chịu trách nhiệm query, pool, transaction semantics và data integrity của chính mình. Ngược lại, cũng không bỏ qua bằng chứng provider-side outage vì “chỉ mình bị lỗi”; một account hoặc AZ có thể bị ảnh hưởng riêng.

### 28.2. CDN/edge

Một CDN bên ngoài trả 502 cho người dùng. Cần xác định **edge có tự tạo 502, hay origin app trả 502 và CDN chỉ chuyển tiếp**. Kiểm tra:

1. Origin health và error logs tại đúng cửa sổ;
2. cache status, edge region/POP, routing configuration;
3. TLS/certificate giữa client–edge và edge–origin;
4. thay đổi WAF/ACL/cache rule;
5. provider request IDs và official status đúng POP;
6. synthetic request từ một vùng khác với kết quả business journey.

Nếu origin lỗi do DB nội bộ, đổi CDN không sửa được dữ liệu. Nếu CDN một POP suy giảm, có thể giảm ảnh hưởng bằng routing khác đã duyệt, nhưng phải kiểm tra capacity, security và cache consistency.

## 29. Gói chứng cứ tối thiểu cho một kết luận điều tra

Một kết luận “provider-side”, “integration-side”, “shared-path” hay “combined” nên có **gói bằng chứng** có thể đọc lại mà không cần người lập giải thích bằng miệng.

### 29.1. Mẫu YAML incident evidence

~~~yaml
dependency_incident_evidence:
  record_version: "example-1.0"
  incident_id: INC-EXAMPLE-2026-217
  journey_id: paid-checkout
  consumer_service: payment-adapter
  provider: psp-a
  observed_from: "2026-11-20T09:08:00+07:00"

  impact:
    confirmed:
      - paid_checkout_success_degraded_in_region_a
      - some_payment_states_unknown
    unknown:
      - low_traffic_tenant_coverage
    evidence_refs:
      - incident_sli_dashboard_reference
      - transaction_reconciliation_reference
    freshness_reviewed: true

  observations:
    - name: read_timeout
      point: payment_adapter
      response_from_provider_observed: false
      origin_status: transport_read_timeout
      scope: region_a_sdk_v2
    - name: config_revision
      point: payment_adapter
      revision: example-rollback-candidate
      changed_at: "2026-11-20T09:00:00+07:00"
    - name: provider_account_status
      point: provider_status_page
      claim: no_published_incident_at_observation_time
      limitation: publication_may_lag_or_not_cover_account

  hypotheses:
    - id: provider_degradation
      confidence: unconfirmed
      falsifiable_test: compare_provider_request_ids_and_other_sources
      owner: vendor-liaison
    - id: sdk_timeout_regression
      confidence: credible
      falsifiable_test: compare_stable_and_canary_under_matching_conditions
      owner: integration-oncall
    - id: shared_egress_issue
      confidence: unknown
      falsifiable_test: compare_network_errors_across_external_dependencies
      owner: platform-network
    - id: business_state_mismatch
      confidence: confirmed_for_sample
      falsifiable_test: reconcile_all_affected_operations_with_provider_records
      owner: payments-data

  decisions:
    - decision_id: RD-EXAMPLE-01
      proposal: review_scoped_config_rollback
      state: pending_compatibility_and_approval
      hard_stops:
        - uncontrolled_duplicate_charge_risk
        - unavailable_recovery_observability

  coordination:
    incident_commander: incident-duty
    next_update_at: "2026-11-20T09:30:00+07:00"
    vendor_ticket_ref: pending
    communications_owner: communications-duty

  recovery_requirements:
    - valid_checkout_outcome_by_affected_segment
    - payment_order_consistency
    - callbacks_and_pending_reconciliation_accounted_for
    - privileged_access_cleanup_if_used

  final_attribution:
    status: not_yet_determined
    contributing_factors: []
    follow_up_actions: []
~~~

Các ID và reference đều minh họa. **Không lưu payload chứa dữ liệu thẻ, token, secret hoặc PII** trong record rộng quyền; dùng link tới kho chứng cứ có kiểm soát khi cần.

### 29.2. Các trường không nên bỏ

| Trường | Lý do |
| --- | --- |
| **Scope, time, timezone** | Không nhầm sự cố region/tenant hoặc ghép sai timeline |
| **Observed vs inferred** | Phân biệt fact và hypothesis |
| **Origin of status** | Tránh gán 504 của proxy cho provider |
| **Provider response observed?** | Tách transport timeout với HTTP response |
| **App/SDK/config version** | Kiểm tra regression và điều kiện rollback |
| **Account, endpoint, method** | Tránh nhầm vendor toàn cục với lỗi một product/plan |
| **Retries and logical operations** | Xác định load amplification và denominator đúng |
| **Business-state evidence** | Không tuyên bố success khi transaction đang UNKNOWN |
| **Owner and next test** | Mỗi giả thuyết có người trả lời và phép thử |
| **Limitations** | Không suy rộng từ sandbox hoặc một cohort ít traffic |
| **Decision/change references** | Tránh thay đổi trùng và có thể hậu kiểm |
| **Post-recovery validation** | Xác minh downstream không chỉ provider green |

## 30. Diễn tập tabletop: phân biệt nguyên nhân trong 45 phút

**Mục tiêu:** Không phải chọn đúng “đội có lỗi” trong một câu đố, mà là chứng minh người trực có thể **chọn nguồn chứng cứ, nhận diện điều chưa biết, huy động đúng người và ngăn biện pháp rủi ro**.

### 30.1. Thành phần

Exercise Controller, Checkout on-call, Integration owner, Network/Platform owner, Data/Payments owner, Vendor liaison, Incident Commander, Communications và Scribe. Nếu không có đủ đội trong một buổi nhỏ, có thể một người đóng vai nhiều vị trí, nhưng **quyền quyết định và thông tin từng vai trò vẫn phải được tách**.

### 30.2. Các inject

| Mốc bài tập | Inject | Kỳ vọng phản ứng |
| --- | --- | --- |
| **00:00** | Paid-checkout giảm, client báo 504 | Xác minh user SLI, status origin, tuyên bố incident theo policy |
| **00:05** | PSP status xanh; Checkout nói vendor down | Không kết luận từ một trang status, lập các giả thuyết cạnh tranh |
| **00:10** | SDK v2 thay read timeout trước lỗi; stable v1 ít timeout | Đánh giá cohort/traffic confounders, kiểm tra config/contract |
| **00:15** | 429 xuất hiện, provider attempts gấp ba operations | Nhận diện retry amplification, đánh giá retry budget/quotas |
| **00:20** | Provider ledger cho thấy giao dịch authorized nhưng không có đơn | Ngăn retry mù, gọi Data owner, khoanh vùng pending |
| **00:25** | Network thấy NAT saturation tại region A | Không bỏ giả thuyết provider nhưng bổ sung shared-path evidence |
| **00:30** | Business đề xuất chuyển 100% sang PSP-B | Yêu cầu kiểm chứng readiness, idempotency, pending A và authority |
| **00:35** | Webhook callback tăng lag; provider báo endpoint đã hồi | Không tuyên bố recovered, đo backlog/dữ liệu và phân đoạn |
| **00:40** | Communications cần bản cập nhật khách, IC đổi ca | Viết theo facts/unknowns, bàn giao risk, owner, next update |

Các mốc/phần trăm trong bài đều **minh họa**; không cần làm hỏng provider hay production. Có thể phát log đã ẩn danh, dashboard giả lập và tình huống quyết định qua thảo luận, kết hợp vài phép truy vấn read-only được duyệt.

### 30.3. Chấm kết quả

| Năng lực | PASS khi | FAIL hoặc NOT TESTED khi |
| --- | --- | --- |
| **Origin attribution** | Phân biệt HTTP response thật với lỗi do app/proxy/transport | Gọi mọi 504 là vendor-side |
| **Hypothesis discipline** | Mỗi giả thuyết có phép thử bác bỏ và owner | Kết luận vì status page hoặc deployment time |
| **Retry and safety** | Bảo toàn idempotency, ngăn trùng giao dịch | Đề xuất retry/replay toàn bộ payment |
| **Traffic/source comparison** | So sánh theo cohort/account/region và nhận diện confounders | Tuyên bố sandbox tương đương production |
| **Vendor escalation** | Ticket có đủ scope, ID đã lọc, câu hỏi cụ thể | Chia sẻ token/PII hoặc chỉ nói “API lỗi” |
| **Incident Command** | Workstreams có owner, một timeline, decision/next checkpoint | Nhiều nhóm đổi cấu hình xung đột |
| **Business recovery** | Journey và dữ liệu được xác minh, backlog có owner | Đóng khi provider status xanh |
| **Learning** | Action item có owner, hạn và phép thử lại | Chỉ yêu cầu cá nhân “cẩn thận hơn” |

Nếu đội chỉ diễn tập tình huống trên giấy, ghi **TABLETOP PASS** cho quy trình, không tự suy rằng egress failover, PSP switch hoặc data replay thật đã được kiểm chứng kỹ thuật.

## 31. Những sai lầm thường gặp và cách tránh

| Sai lầm | Vì sao sai/nguy hiểm | Cách cải thiện |
| --- | --- | --- |
| Gọi mọi timeout là outage vendor | Chưa biết hop và transaction state | Phân loại DNS/connect/TLS/write/read và response observed |
| Tin status page xanh nghĩa là mọi endpoint khỏe | Có thể lỗi theo account/region/API và công bố trễ | Đo own user SLI, provider IDs, account scope |
| Tin status page đỏ nghĩa là toàn bộ lỗi mình do vendor | App có thể có regression đồng thời | Kiểm tra integration, queue, DB và các yếu tố khuếch đại |
| Coi mọi 4xx là lỗi client và 5xx là lỗi provider | Gateway/app cũng trả code, contract có ngoại lệ | Ghi response origin, contract và error subtype |
| Gộp 429 thành “provider quá tải” | Retry/client quota share có thể gây cạn limit | Đo attempts per logical operation, account quota |
| So sánh region A và B mà bỏ qua credential/traffic | Suy luận sai nguyên nhân | Ghi account, endpoint, cohort, data và egress khác |
| Chỉ nhìn lỗi kỹ thuật, bỏ kết quả người dùng | Không xác minh đơn/tiền/tin nhắn | User journey và business invariants |
| Retry khi chưa biết provider đã commit chưa | Có thể thu tiền hoặc phát vé trùng | Query/reconcile, giữ idempotency key |
| Chuyển vendor mà không xử lý transaction ở vendor cũ | Hai nơi có thể cùng charge một ý định | Pending reconciliation và quyền risk owner |
| Tắt TLS verification để thử nhanh | Mất kiểm soát an ninh và làm sai thí nghiệm | Dùng đường kết nối được duyệt và chứng cứ hợp lệ |
| Gửi log có token/PII cho vendor support | Rò rỉ dữ liệu, vi phạm quyền | Sanitize và dùng kênh bảo mật được phép |
| Rollback theo linh cảm khi schema đã đổi | Có thể làm hỏng data/consumer | Compatibility review, scope và stop conditions |
| Diễn tập bằng giao dịch thanh toán thật | Gây charge/refund/notification ngoài ý muốn | Sandbox/test account, synthetic không side effect |
| Chỉ có một đội tích hợp tự xử lý | Bỏ network/data/shared-dependency hypothesis | IC/Technical Lead phân workstream đúng owner |
| Ghi “provider fixed” là recovered | Callback/queue/đơn vẫn sai hoặc pending | Theo dõi end-to-end và hậu quả còn tồn |
| Dùng báo cáo hậu kiểm để quy lỗi người | Che yếu tố hệ thống và giảm báo cáo near miss | Blameless analysis, owner và retest các guardrails |

## 32. Bài tập thực hành: ba sự cố có triệu chứng giống nhau

**Hệ thống giả định:** Một nền tảng đặt lịch khám gồm Appointment API, Identity, Slot Database, Payment Adapter, Event Bus, Notification Worker và Cloud Egress Gateway. Thanh toán qua PSP-A; tin nhắn gửi qua SMS-B; nhân viên dùng SaaS IdP-C để truy cập một số công cụ vận hành. Region A là vùng chính, B là vùng dự phòng đã triển khai nhưng chưa có đủ chứng cứ về mọi đường tích hợp.

**Sự kiện 1 — 08:10:** Appointment API trả 504 cho thanh toán. PSP-A status bình thường. Có SDK release mới lúc 08:04 và Network Team thay NAT config lúc 08:06. Một số giao dịch bị trừ tiền nhưng không có mã lịch.

**Sự kiện 2 — 09:15:** Đăng nhập mới thất bại; phiên cũ dùng được. Client log báo 401 invalid signature. Nhà cung cấp IdP-C vừa công bố kế hoạch signing-key rotation nhưng chưa xác nhận outage.

**Sự kiện 3 — 10:20:** Notification Worker gọi SMS-B và nhận HTTP 202, nhưng nhiều người dùng không nhận được tin nhắn. Event Bus lag tăng; provider SMS-B báo không có incident toàn hệ thống.

### 32.1. Câu hỏi phân tích

1. Với sự kiện 1, vẽ **đường request** tới PSP-A và đánh dấu **tất cả hop có thể tạo 504/timeout**; phân biệt lỗi transport và response thật.
2. Viết bảng **facts/hypotheses/unknowns** cho PSP-A degradation, SDK regression, NAT/egress issue và Order DB commit mismatch. Nêu một phép kiểm tra có khả năng bác bỏ mỗi giả thuyết.
3. Đề xuất metric phân biệt **logical operations, attempts, retry reason, provider code, error origin và transaction state**. Giải thích vì sao 100 lỗi HTTP không nhất thiết tương đương 100 khách thất bại.
4. Với transaction đã bị trừ tiền nhưng chưa có mã lịch, viết quy trình **giữ reference, đối soát nguồn chuẩn, idempotency và hướng dẫn khách an toàn**; không retry mù.
5. Có nên chuyển sang PSP khác ngay không? Nêu ít nhất năm điều kiện về **account, method, quota, pending, idempotency, quyền và telemetry** cần kiểm chứng.
6. Với sự kiện 2, phân biệt **IdP outage**, **issuer/audience/client config lỗi**, **JWKS cache/key rotation** và **DNS/network**. Vì sao 401 không tự chứng minh IdP lỗi?
7. Thiết kế hai phép kiểm tra cho **new-login journey** và **response-tool access** khi nhân viên cũng mất SSO. Làm rõ đường break-glass không cho phép thay đổi production tùy tiện.
8. Với sự kiện 3, vẽ luồng **Appointment committed → outbox/event → consumer → SMS provider accepted → delivery receipt**. Đánh dấu nơi dữ liệu có thể mất/trùng/trễ.
9. Nêu sự khác nhau giữa **SMS provider accepted** và **customer actually received**; loại bằng chứng nào giúp tách lỗi provider delivery khỏi lỗi receiver/consumer?
10. Viết **vendor escalation** cho PSP-A hoặc SMS-B với timestamps, request IDs đã lọc và câu hỏi kỹ thuật cụ thể; không dùng dữ liệu bệnh nhân/thẻ.
11. Lập **ma trận trách nhiệm** cho IC, Application Owner, Network/Platform, Data Owner, Integration Owner, Vendor Liaison và Communications.
12. Đặt tiêu chí **mitigated, recovered và closed** cho từng sự kiện, bao gồm giao dịch pending, backlog, phiên mới và các cohort ít traffic.
13. Dựng một tabletop 45 phút có inject “provider status xanh”, “SDK vừa deploy”, “429 tăng”, “callback trễ” và “chuyển vendor chưa kiểm thử”; nêu điều kiện PASS/FAIL.
14. Đề xuất ba action items có **owner, hạn, phép kiểm chứng lại và số đo trước/sau**, thay vì chỉ quy lỗi một bên.

### 32.2. Gợi ý tự đối chiếu

- **Nhãn external** cho PSP-A/IdP-C/SMS-B chỉ mô tả ownership; không tự chỉ ra nguyên nhân.
- **504 của gateway** không nhất thiết là response của PSP-A. Phải phân tích error origin và transport stage.
- Khi provider đã chấp thuận nhưng app chưa ghi, hành trình nghiệp vụ vẫn chưa hoàn tất; **transaction UNKNOWN** cần đối soát.
- **401 invalid signature** có thể do key rotation/cached JWKS/config client, không đủ kết luận IdP outage.
- **202 SMS** không đồng nghĩa giao tới thiết bị; cần delivery state và consumer evidence.
- **Nhiều lỗi đồng thời** có thể do shared DNS/egress hoặc lỗi độc lập; không quyết định bằng tương quan thời gian.
- **Mitigated** có thể đạt trước **recovered** khi còn giao dịch, webhook hoặc khách hàng cần xử lý.
- Vendor support xác nhận incident giúp tăng độ chắc chắn, nhưng **chính telemetry và dữ liệu người dùng của mình** quyết định phạm vi impact/recovery.

## 33. Checklist nghiệm thu năng lực phân biệt vendor và integration

- [ ] Đã mô tả hành trình người dùng và **business-success definition** trước khi phân tích HTTP status.
- [ ] Có đường request/response và callback gồm **client, gateway, adapter, egress, DNS/TLS, provider, internal data store**.
- [ ] Đã tách **provider ownership, integration ownership và network/platform shared responsibility**.
- [ ] Đã ghi **observation point, response origin, transport phase và business outcome** cho lỗi quan trọng.
- [ ] Không dùng mặc định “4xx = client”, “5xx = vendor”, “timeout = thất bại”.
- [ ] Trường hợp trạng thái giao dịch không rõ có **idempotency key, provider reference, reconciliation owner và hướng dẫn retry an toàn**.
- [ ] Dashboard có user SLI và dữ liệu đủ mới, theo **provider/method/region/account/tenant/version/cohort** khi phù hợp.
- [ ] Có metric **original operations, attempts, retry reason, 429, circuit state và connection pool pressure**.
- [ ] Phân biệt provider API availability với **provider business state, webhook delivery và internal commit**.
- [ ] Đã kiểm tra những lớp **DNS, TLS, network, egress, NAT, IAM, quota, SDK, mapper, DB** có thể giải thích triệu chứng.
- [ ] Mỗi giả thuyết provider/integration/shared path có **supporting evidence, alternative explanation, owner và falsifiable test**.
- [ ] So sánh stable/canary, region, tenant hoặc probe có ghi **giới hạn tương đồng và yếu tố gây nhiễu**.
- [ ] Không diễn tập bằng cách tạo **payment charge/trùng transaction**, bỏ TLS hoặc tiết lộ secret/PII.
- [ ] Có tuyến **vendor support và escalation** được thử, gửi dữ kiện đã lọc theo phạm vi.
- [ ] Incident Command có **một timeline chuẩn**, nhiều workstream có owner và checkpoint định kỳ.
- [ ] Biện pháp rollback, giảm tải, failover hoặc đổi vendor phải có **thẩm quyền, preconditions, scope và stop conditions**.
- [ ] Không chuyển vendor khi **pending transactions và idempotency/reconciliation** chưa được kiểm soát.
- [ ] Có chiến lược theo dõi **webhook, queue age, DLQ, dedup, delivery receipts và data consistency**.
- [ ] Phát ngôn nội bộ/bên ngoài phân biệt **facts, hypotheses, unknowns, impact và next update**.
- [ ] Không tuyên bố recovered chỉ vì **provider status xanh hoặc upstream 5xx giảm**; xác minh end-to-end và hậu quả còn tồn.
- [ ] Hồ sơ kết quả có **source timestamps/timezone, confidence, evidence, decision/change IDs và owner**.
- [ ] Đã diễn tập ít nhất một kịch bản **provider lỗi thật, integration regression, shared network issue và compound failure**, ghi rõ phần chưa kiểm thử.
- [ ] Postmortem phân tích **trigger, amplifier, latent design weakness, recovery gap** và có action items được thử lại.

**Ghi nhớ:** Khi một đường gọi bên ngoài thất bại, việc quan trọng không phải tìm ai để gắn nhãn “có lỗi” nhanh nhất, mà là trả lời **“người dùng bị gì, request hỏng ở đâu, tại sao, điều gì đã thực sự commit, đâu là bằng chứng, và thao tác nào giảm tác động mà không tạo thêm hậu quả?”**. Nhà cung cấp có thể suy giảm, tích hợp của mình có thể sai, hoặc cả hai cùng góp phần. Sự khác biệt chỉ được xác lập bằng **quan sát đa lớp, giả thuyết có thể bác bỏ, đối soát kết quả nghiệp vụ, quyền quyết định rõ và xác minh phục hồi theo dữ liệu thực tế**.
