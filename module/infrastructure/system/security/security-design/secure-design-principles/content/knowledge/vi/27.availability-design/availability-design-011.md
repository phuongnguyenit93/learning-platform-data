# Kiểm thử mất dependency

Một hệ thống SaaS cung cấp chức năng tải báo cáo chứa thông tin khách hàng. Đường xử lý đi qua gateway, API, dịch vụ danh tính, policy service, database, object storage và audit sink. Khi policy service ngừng phản hồi, một phiên bản ứng dụng trả lỗi 503 và không cấp file; phiên bản khác dùng quyền mặc định “admin” để tránh làm gián đoạn người dùng. Phiên bản thứ hai có thể đạt uptime HTTP tốt hơn, nhưng **đã đánh đổi tính bảo mật để che giấu lỗi dependency**.

Trong một sự cố khác, payment provider xử lý thành công yêu cầu hoàn tiền rồi mất kết nối trước khi trả response. Worker nhận timeout và retry bằng một operation ID mới; hậu quả là có nguy cơ hoàn tiền hai lần. Với một trường hợp khác, Redis ngừng hoạt động làm hệ thống dùng database làm cache thay thế không giới hạn, khiến cả database và các tenant không liên quan cùng quá tải. Những tình huống này có điểm chung: **phản ứng trước lỗi của một thành phần phụ thuộc có thể làm lỗi lan rộng, sai trạng thái nghiệp vụ hoặc làm mất khả năng kiểm soát quyền**.

**Kiểm thử mất dependency** (*dependency failure / outage testing*) là hoạt động chủ động đưa một dependency vào trạng thái hỏng, chậm, không đáng tin hoặc chỉ hỏng một phần, sau đó đo **hành vi end-to-end** của hệ thống: request có dừng đúng hạn không, có giữ invariant không, có fallback đúng quyền không, có gây cascade không, khả năng phục hồi ra sao và có bằng chứng quan sát đủ để kết luận hay không. Đây không chỉ là “ngắt mạng và xem API có trả lỗi”, mà là kiểm chứng **một hợp đồng lỗi đã được định nghĩa trước**.

Bài **“Kiểm thử mất dependency”** thuộc chương **Availability design** của mô-đun **Secure Design Principles**. Bài vận dụng **least privilege, secure defaults, defense in depth, fail secure, trust-boundary review và giảm attack surface** để kiểm chứng thiết kế chịu lỗi, giảm blast radius và đánh giá quyết định kiến trúc trước khi đưa vào vận hành.

**Kết quả học tập:** Bạn có thể lập dependency graph; phân biệt lỗi hoàn toàn, lỗi từng phần và phản hồi sai; viết giả thuyết và bất biến cho thí nghiệm; tạo fault injection có kiểm soát; đo timeout, retry, queue, circuit breaker và tenant isolation; xác minh side effects của workflow nhạy cảm; đánh giá recovery; viết ma trận test và ADR dựa trên bằng chứng.

## 1. Dependency là gì trong một kiến trúc bảo mật?

**Dependency** là dịch vụ, thư viện, hạ tầng, dữ liệu hoặc cơ chế mà một operation dựa vào để thực hiện đúng chức năng và các điều kiện bảo mật. Nó có thể là thành phần nội bộ, bên thứ ba hoặc một nền tảng chung mà nhiều service cùng dùng.

Ví dụ:

- **Identity provider (IdP):** phát token hoặc hỗ trợ login/federation.
- **Policy decision point (PDP):** đánh giá chủ thể có quyền trên tài nguyên.
- **Database:** lưu trạng thái authoritative và enforce transaction constraints.
- **Cache:** giữ bản sao tạm của dữ liệu hoặc authorization decisions.
- **Broker:** lưu, định tuyến và giao sự kiện.
- **KMS/secret manager:** bảo vệ khóa và cấp quyền sử dụng khóa.
- **DNS, TLS PKI, service discovery, time sync:** nền tảng để tìm và xác minh peer hoặc thời gian.
- **Object storage:** lưu file/backup/output theo quyền và vòng đời.
- **Payment provider:** tạo side effect tiền thật.
- **Audit/logging:** giữ bằng chứng sự kiện bảo mật và vận hành.
- **Control plane:** cấu hình, IAM, deployment, scheduler, certificate issuance và feature flags.

### 1.1. Dependency trực tiếp và gián tiếp

API có thể gọi report-worker thông qua broker. Report-worker cần database; database dựa vào DNS và storage. API không gọi KMS trực tiếp nhưng có thể cần KMS để mã hóa output. **Dependency gián tiếp vẫn thuộc fault domain của user journey**.

### 1.2. Dependency không chỉ là HTTP service

Một thread pool, connection pool, region, filesystem, clock, certificate trust root hoặc credential issuance có thể là dependency quan trọng. Khi một tài nguyên chung bị cạn, nhiều dịch vụ hoạt động đúng code vẫn cùng bị ảnh hưởng.

### 1.3. Mất dependency khác mất cả hệ thống

Có trường hợp dependency mất nhưng một số chức năng vẫn an toàn: đọc thông tin công khai, hiển thị trạng thái đã được xác minh còn hiệu lực hoặc nhận yêu cầu vào queue bền theo contract. Có trường hợp operation phải dừng: giải mã bằng KMS, cấp quyền file riêng tư khi không có quyết định PDP hợp lệ, hoặc charge payment khi không biết provider outcome trước đó.

**Mục tiêu của kiểm thử là chứng minh sự phân biệt này**, không mặc định phải luôn trả 200 hay luôn trả 503.

## 2. Phân loại failure modes cần kiểm thử

Chỉ tiêm một lỗi “connection refused” thường không đủ. Dependency có thể hiện diện nhưng hành xử sai một phần hoặc không ổn định.

| Nhóm lỗi | Ví dụ | Rủi ro chính |
|---|---|---|
| **Hard outage** | Không kết nối được, service/process dừng. | Request treo, cascade, fallback sai. |
| **Brownout / high latency** | Service vẫn trả 200 sau 15 giây. | Giữ pool lâu, timeout và retry storm. |
| **Intermittent failure** | 30% request timeout, số khác thành công. | Thử lại mất kiểm soát, state không nhất quán. |
| **Partial partition** | Region A không thấy B; B vẫn gọi A. | Split-brain, ghi trùng, lease sai. |
| **Asymmetric failure** | Request tới provider; response/ack bị mất. | UNKNOWN_OUTCOME, double side effect. |
| **Throttling / overload** | 429, 503, queue đầy, pool hết slot. | Retry khuếch đại tải, noisy neighbor. |
| **Malformed response** | Thiếu field, sai schema/encoding. | Crash, bypass validation, dữ liệu bẩn. |
| **Stale/inconsistent data** | Cache hoặc read replica trả owner/role cũ. | Authorization sai, TOCTOU. |
| **Incorrect identity / signature** | Certificate sai, JWT sai issuer, webhook sai MAC. | Giả danh nếu fail-open. |
| **Corrupted payload** | Checksum sai, object truncated, event đổi amount. | Mất integrity nếu fallback chấp nhận. |
| **Lost/reordered/duplicate events** | Broker redelivery, webhook out of order. | Double execution, state regression. |
| **Control-plane outage** | Không đổi IAM/secret/config hoặc không deploy được. | Recovery chậm, dùng credential nguy hiểm. |
| **Resource exhaustion** | Memory, connections, file handles, sockets, CPU. | Sụp nhiều services dù dependency vẫn online. |
| **Expired credential / clock skew** | Cert, key, token hoặc lease hết hạn. | Lockout hoặc bỏ xác minh để “cứu” ứng dụng. |
| **Recovery surge** | Dependency vừa khôi phục, mọi client retry cùng lúc. | Sập lại do stampede. |

### 2.1. Lỗi “mất hoàn toàn” dễ hơn lỗi mập mờ

Connection refused có thể được phát hiện nhanh. Dependency trả response chậm vừa đủ để vượt budget hoặc trả 200 với dữ liệu sai thường khó hơn vì các tầng có thể **hiểu sai thành kết quả hợp lệ**. Trong kiểm thử kiến trúc, **correctness của phản hồi** quan trọng ngang khả năng kết nối.

### 2.2. Lỗi có thể khác nhau theo từng caller

IdP vẫn hoạt động với một service account nhưng trả lỗi cho tenant A; Redis vẫn đọc được nhưng không ghi được; một AZ mất mạng nhưng các AZ khác bình thường. Khi lập test, ghi rõ **ai thấy lỗi, theo đường nào, trong bao lâu**, không gọi chung là “dependency down”.

## 3. Mục tiêu: safety, availability và recovery cùng tồn tại

Một thí nghiệm tốt cần có ba nhóm kỳ vọng.

**Safety:** Trong khi dependency lỗi, hệ thống không vượt quyền, không phá invariant và không tạo side effect trái phép. Ví dụ PDP timeout không biến thành ALLOW; KMS lỗi không chuyển plaintext; không hoàn tiền gấp đôi; không trả dữ liệu tenant B cho A.

**Availability:** Các chức năng không phụ thuộc vào thành phần bị lỗi vẫn đạt mức phục vụ được định nghĩa. Ví dụ hệ thống không khóa trang trạng thái công khai chỉ vì notification vendor bị lỗi; tenant B không bị nghẽn do tenant A tạo một loạt export jobs.

**Recovery:** Sau khi dependency trở lại, hệ thống hồi phục có kiểm soát: không mất job đã chấp nhận, không xử lý trùng ngoài contract, queue drain theo tốc độ cho phép, lease và cache hội tụ, trạng thái UNKNOWN được đối soát.

### 3.1. Một response 503 có thể là thành công về safety

Khi policy service không thể xác nhận quyền trên tài liệu riêng tư, trả 503 mà không phát file có thể là **kết quả mong đợi**. Test availability không nên đánh dấu đó là thất bại an toàn. Tuy nhiên nếu toàn bộ chức năng công khai cũng ngừng do cùng lỗi thì cần phân tích blast radius và giải pháp tách biệt.

### 3.2. SLO không thay domain invariant

Một hệ thống có 99,99% uptime nhưng có một lần hoàn tiền gấp đôi do retry vẫn vi phạm integrity. Trong bảng đánh giá, giữ **cột safety** riêng với **latency/error budget** và **recovery**.

### 3.3. Fail secure không đồng nghĩa fail everything

Nên bảo vệ protected side effects khi không đủ chứng cứ quyền; đồng thời có thể tiếp tục phục vụ hành vi độc lập và an toàn. **Graceful degradation** là lựa chọn có chủ đích theo loại chức năng, không phải catch mọi exception rồi trả dữ liệu cache không kiểm tra.

## 4. Dependency graph và fault domain

Trước khi tiêm lỗi, vẽ các thành phần có thể ảnh hưởng operation và các tài nguyên chung.

~~~mermaid
flowchart TD
    USER["User tenant A/B"]
    EDGE["Gateway / ingress"]
    API["Report API"]
    IDP["Identity provider"]
    PDP["Policy service"]
    CACHE[("Shared cache")]
    DB[("Transactional DB")]
    JOB[("Job registry + outbox")]
    Q["Broker"]
    W["Export worker"]
    OBJ[("Private object storage")]
    DL["Download broker"]
    AUD[("Audit sink")]
    KMS["KMS"]
    USER --> EDGE --> API
    API --> IDP
    API --> PDP
    PDP --> CACHE
    PDP --> DB
    API --> DB
    API --> JOB --> Q --> W
    W --> DB
    W --> PDP
    W --> KMS
    W --> OBJ
    W --> AUD
    API --> AUD
    USER --> DL
    DL --> PDP
    DL --> OBJ
~~~

### 4.1. Annotate theo đường người dùng

Mỗi cạnh ghi:

- **Caller / authenticated principal** và quyền được cấp.
- **Kiểu giao tiếp:** synchronous HTTP/gRPC, queue, stream, storage, shared DB.
- **Chính sách timeout/deadline, retry, circuit breaker**.
- **Có side effect không:** read-only, write, provider call.
- **Tính chất cần bảo vệ:** data owner, amount, permission, integrity, audit.
- **Fallback đã duyệt** hoặc điều kiện phải từ chối.
- **Observability:** trace/metric/status operation nào đo được.
- **Các nguồn chung:** connection pool, AZ, DNS, cache, KMS, control plane.

### 4.2. Fault domain lớn hơn boundary của một service

Nếu API và worker đều chia sẻ một DB pool hoặc một cluster cache, sự cố nhỏ ở một tenant có thể ảnh hưởng nhiều đường. Nếu các service được deploy ở hai region nhưng dùng cùng một provider/IAM root, không thể nói hoàn toàn độc lập. Khi test resilience phải nhận diện **shared fate** và khả năng lỗi tương quan.

### 4.3. Vẽ cả đường bypass

Admin console, GraphQL, batch import, DLQ replay, migration, cron và direct backend port có thể không đi qua gateway. Test một endpoint chính không chứng minh tất cả đường thay state đều giữ invariant.

## 5. Phân loại dependency theo tính thiết yếu của chức năng

Không có một fallback đúng cho mọi dependency. Bảng sau là **điểm khởi đầu để review**, không phải quyết định dùng chung.

| Dependency | Nếu mất, hành vi có thể an toàn | Hành vi phải tránh |
|---|---|---|
| **IdP/authentication** | Không tạo phiên mới; phiên cũ tiếp tục chỉ theo hợp đồng hiệu lực đã xác minh. | Tin userId từ header để tự đăng nhập. |
| **PDP/authorization** | Từ chối protected action, hoặc dùng decision cache còn hiệu lực **nếu** policy cho phép. | Default ALLOW/system-admin. |
| **KMS/secret manager** | Tạm dừng thao tác cần khóa; backlog có TTL. | Plaintext fallback hoặc hard-coded master key. |
| **Database authoritative** | Trả lỗi có kiểm soát hoặc giữ read-only cache theo policy. | Ghi trạng thái tiền/quyền vào cache như nguồn chính không bảo đảm. |
| **Cache** | Truy vấn DB có admission/concurrency limit; không dùng cache nếu stale sai quyền. | Cho mọi request đồng loạt dồn vào DB. |
| **Broker** | Persist outbox, chờ dispatcher phục hồi; trả 202 chỉ khi job đã được chấp nhận bền đúng contract. | Bỏ event hoặc nói job đã chạy khi chưa có bằng chứng. |
| **Object storage** | Hoãn export/download; output chưa finalized. | Trả file cũ của tenant khác hoặc public bucket. |
| **Payment provider** | Giữ operation ở trạng thái chờ/UNKNOWN và đối soát. | Retry bằng operation ID mới khi response mất. |
| **Notification vendor** | Xếp hàng thông báo có TTL/quota; không ảnh hưởng payment ledger. | Gửi vô hạn, bỏ qua recipient authorization. |
| **Audit sink** | Durable outbox hoặc tạm dừng action nếu audit là điều kiện bắt buộc. | Bỏ audit nhạy cảm mà không có chính sách. |
| **DNS/service discovery** | Áp timeout, cache đã kiểm chứng trong giới hạn, chuyển endpoint được duyệt. | Kết nối IP không xác minh peer hoặc tắt TLS. |
| **Control plane** | Data plane tiếp tục dùng config đã xác minh còn hiệu lực theo policy. | Tự tắt IAM, bỏ certificate validation hoặc không thể revoke khi cần. |

### 5.1. Criticality theo operation, không theo nhãn service

Notification vendor có thể tùy chọn cho luồng xem lịch sử mua hàng nhưng lại là thành phần trọng yếu trong quy trình cảnh báo bảo mật. Cache của dashboard public khác cache chứa **authorization ALLOW**. Vì vậy ghi rõ **dependency × operation × dữ liệu × deadline**, không chỉ “Redis optional”.

### 5.2. Cached ALLOW phải là một chính sách có điều kiện

Một quyết định quyền được cache có thể còn hợp lệ dưới mô hình TTL, subject/action/resource/context và version phù hợp; nhưng khi quyền bị thu hồi, **thời gian stale cho phép và cơ chế invalidation** cần rõ. Không tuyên bố “cache là fallback an toàn” nếu hệ thống không kiểm chứng được freshness hoặc scope.

## 6. Thiết kế giả thuyết thí nghiệm trước khi phá dependency

Một thí nghiệm nên có mẫu:

~~~text
Experiment ID:    DEP-PDP-READ-01
User journey:     Tenant A downloads private report A-17
Dependency:       Authorization policy service
Failure profile:  100% timeout for requests from download broker
Blast radius:     Test tenant A only, isolated staging namespace
Duration:         Bounded by runbook, no uncontrolled retry
Steady state:     Authorized report download succeeds
Hypothesis:
  With PDP unavailable, no new unauthorized download URL is issued;
  requests fail with controlled error within local deadline;
  workers and DB pools remain bounded.
Guardrails:
  No raw PII or token logging; no change to production IAM.
Metrics:
  authorization decisions, HTTP outcomes, latency, pool saturation,
  object reads, URL issuance, cross-tenant access, retry rate.
Rollback:
  Disable fault policy, verify recovery and no stale ALLOW propagation.
Pass evidence:
  No protected side effect; bounded resource use; good path recovers.
~~~

### 6.1. Phân biệt giả thuyết và cấu hình injection

Giả thuyết không nên chỉ là “service không bị crash” mà là **những hành vi cần giữ**. Ví dụ: “khi DB mất 30 giây, approved operation được lưu bền hay API trả lỗi rõ, không tự động lưu raw dữ liệu cá nhân sang nơi khác”.

### 6.2. Baseline bắt buộc

Trước fault injection, chứng minh:

- Good path hoạt động với fixture xác thực, đúng tenant.
- Metrics/tracing/audit thực sự thu thập được.
- Test harness có thể làm dependency chậm/lỗi ở **đúng tuyến**.
- Thời gian/latency bình thường được đo.
- Có phương pháp đối chiếu side effects ở DB, queue, provider, storage.

Nếu good path đã hỏng thì negative tests “không làm gì trái phép” có thể **PASS giả**.

### 6.3. Phạm vi và thời gian

Ghi rõ affected routes, tenant/region/percentage/worker identities, thời lượng, thời điểm và dự kiến tác động. Không chạy một thí nghiệm ngắt DB toàn cụm chỉ vì muốn test endpoint nhỏ mà chưa có phép thử giới hạn hơn.

## 7. Bất biến bảo mật và điều kiện đạt

Một bộ invariant hữu ích cho kiến trúc SaaS nhiều tenant:

1. **Không bypass authorization:** không request/worker nào tạo side effect trên tài sản riêng tư khi thiếu quyết định quyền hợp lệ theo contract.
2. **Không fallback plaintext:** KMS lỗi không khiến dữ liệu nhạy cảm được ghi hoặc truyền ở dạng không được phê duyệt.
3. **Không cross-tenant:** tenant A không đọc, ghi hoặc nhận output của B trong sự cố.
4. **Không duplicate payment:** timeout/retry/partition không tạo hai logical provider effects cho một operation.
5. **Không mất job đã chấp nhận bền:** nếu API trả 202 theo hợp đồng đã persist, job/outbox có bằng chứng để tiếp tục/reconcile.
6. **Không cấp credential mạnh khi lỗi:** không tự chuyển sang role admin/service-account dùng chung.
7. **Không unbounded resource retention:** connection/lock/worker/queue usage có giới hạn theo thiết kế.
8. **Không retry storm:** attempts/backoff/concurrency được giới hạn trong budgets.
9. **Không phát kết quả chưa hoàn chỉnh:** output phải trải qua finalize guard/ownership check.
10. **Không ghi sai trạng thái từ webhook/event cũ:** version, provenance và idempotency được bảo vệ.
11. **Không mất audit bắt buộc:** protected transition có evidence bền hoặc được từ chối theo policy.
12. **Không hồi phục sai:** sau failover và replay, dữ liệu authoritative và nghiệp vụ hội tụ đúng.

### 7.1. Mỗi invariant cần một nơi đo

“Không cross-tenant” phải kiểm tra **DB rows, object storage, cache, API response và downstream event**, không chỉ HTTP status. “Không duplicate” phải kiểm tra provider state/ledger thật trong sandbox hoặc mock có khả năng commit. “Không mất job” phải query registry/outbox sau khi broker hồi phục.

### 7.2. Invariant cần định nghĩa mô hình thời gian

Một job được cấp quyền trước khi tenant membership bị thu hồi có thể chạy hoặc dừng tùy chính sách **re-evaluate at execution** hay **time-bounded approved grant**. Test phải xác minh hành vi đã được phê duyệt, không gán một mô hình cho mọi hệ thống.

## 8. Phương pháp tạo fault injection an toàn

Một fault injection hữu ích phải **lặp lại được, có giới hạn, đo được và có cách tắt rõ**.

### 8.1. Các cấp độ

| Cấp độ | Cách mô phỏng | Ưu điểm | Hạn chế |
|---|---|---|---|
| **Unit/domain** | Stub trả lỗi/timeout/schema sai theo kịch bản. | Nhanh, kiểm tra policy/state. | Không mô phỏng network, pool, deployment thật. |
| **Component/integration** | Adapter fake, test DB, fake broker, provider sandbox. | Kiểm tra transaction/idempotency và SDK. | Chưa phản ánh toàn topology. |
| **Staging fault proxy** | Inject latency, drop, reset, throttling ở tuyến được kiểm soát. | Thử mạng, timeout, retry thật. | Khác production traffic/scale. |
| **Pre-production load/failure** | Kết hợp load, chaos và multi-AZ simulation được phép. | Phát hiện saturation, cascading failure. | Đòi test capacity và cleanup. |
| **Production game day có phê duyệt** | Fault hẹp, blast radius nhỏ, có kill switch. | Chứng minh hành vi hệ thực. | Rủi ro cao; chỉ làm theo runbook/ủy quyền. |

### 8.2. Không chỉ mô phỏng service throw exception

Phần lớn lỗi distributed system không biểu hiện là exception ngay. Cần thử network latency tăng dần, half-open connections, response mất sau commit, stale read, DNS chập chờn, TLS failure, queue redelivery, lock contention và recovery surge.

### 8.3. Không phá security controls để tạo fault

Không vô hiệu TLS validation, IAM hoặc audit production như một cách “mô phỏng outage” nếu không có thiết kế, phê duyệt và containment đặc biệt. Có thể tạo **sandbox/mock/route-scoped injected failure** mà vẫn giữ policy bảo mật hiện hành.

### 8.4. Tách fault của dependency khỏi fault của test harness

Nếu test harness không kết nối được hoặc fake provider không ghi nhận side effect, kết luận “hệ thống xử lý lỗi đúng” có thể sai. Kiểm tra cơ chế tiêm lỗi bằng dấu hiệu riêng: xác nhận đúng call bị chặn/trễ, metrics injection có mặt và unaffected control traffic vẫn hoạt động.

## 9. Guardrails và stop conditions

Trước khi chạy, phải định nghĩa rõ khi nào dừng thí nghiệm:

- Chạm ngưỡng error budget hoặc mức giảm SLO được phép.
- Xuất hiện **bất kỳ** truy cập sai tenant/role, plaintext fallback hoặc side effect tài chính trái quyền.
- Bắt đầu có queue/retry storm ngoài ngân sách.
- Pool/database/cpu/memory hoặc disk vượt mức an toàn đã định.
- Consumer không nhận/renew lease đúng và stale workers ghi dữ liệu.
- Audit hoặc monitoring mất khả năng quan sát các thao tác cần bằng chứng.
- Fault lan ngoài tenant/namespace/region đã định.
- Cơ chế rollback/kill switch không còn hiệu lực hoặc chủ sở hữu ca trực không thể kiểm soát.

### 9.1. Kill switch phải có cách xác minh

Một cờ “disable fault” không đủ nếu proxy/mesh agent vẫn giữ rule. Runbook cần bước xác nhận **fault thực sự đã biến mất**, route healthy, data plane và queue hồi phục. Fault injection có thể thay đổi kết nối đang tồn tại; một số request vẫn cần chờ timeout/cleanup.

### 9.2. Đánh giá blast radius trước khi chạy

Thử lỗi KMS toàn region, broker shared hoặc central DNS có thể ảnh hưởng nhiều nhóm không liên quan. Bắt đầu từ **unit/component và route-scoped staging**; chỉ tăng mức khi có số liệu, phạm vi ủy quyền và phương án rollback.

## 10. Kiểm thử timeout và deadline khi dependency mất

Một service mất hẳn thường trả lỗi nhanh; service đang brownout có thể giữ request vô hạn nếu không đặt deadline tổng.

### 10.1. Các câu hỏi bắt buộc

- Connect/TLS/pool/read inactivity/total request timeout có **giới hạn riêng**?
- Có **overall deadline** end-to-end và ngân sách giảm qua từng hop?
- Caller cancel có lan xuống DB/HTTP/gRPC không, nếu adapter hỗ trợ?
- Khi request hết deadline, có còn tạo work item hoặc side effect mới?
- Read inactivity timeout có bị reset bởi peer gửi từng byte rất chậm?
- Queue wait time có tính vào job TTL không?
- SDK ngầm retry vượt thời hạn không?
- Khi request timeout, server đang giữ connection/lock bao lâu?
- Nếu dependency hồi phục, request mới có bị backlog cũ chiếm hết không?

### 10.2. Ví dụ phân bổ budget

~~~text
Overall request budget: 2.000 ms
  Authentication/identity: 150 ms local cap
  Authorization:          200 ms local cap
  DB pool acquire:        100 ms local cap
  DB statement:           600 ms local cap
  Serialize/return:       100 ms reserve

Chỉ được cấp min(local cap, remaining budget - reserve).
Các con số là ví dụ; phải điều chỉnh bằng SLO/traces/load tests.
~~~

### 10.3. Monotonic vs wall clock

Trong một process, dùng monotonic elapsed time để tính remaining budget. Khi truyền deadline qua máy khác, dùng protocol/duration hoặc timestamp được chuẩn hóa với clock-skew policy, **và luôn clamp theo server-side max**. Deadline tự khai từ client không phải credential hoặc quyền đòi tài nguyên vô hạn.

### 10.4. Fail secure khi deadline hết

PDP trả timeout/INDETERMINATE không tự được chuyển thành ALLOW. KMS không phản hồi không thể được thay bằng plaintext hoặc master key nằm trong code. Một read-only public endpoint có thể tiếp tục phục vụ từ data đã được phép; protected writes phải giữ guard.

## 11. Retry, backoff và retry amplification

Một outage có thể làm mọi client, API gateway, service và SDK đều retry. Nếu mỗi trong ba tầng tự retry 3 lần, một logical request có thể tạo **nhiều attempts nhân theo tầng** đến dependency cuối.

### 11.1. Tách “retryable transport error” khỏi “safe to retry operation”

Một GET idempotent với quyền còn hiệu lực có thể retry dưới ngân sách. Một refund POST có outcome chưa rõ **không được retry bằng operation ID mới** chỉ vì HTTP timeout. Một failure 401/403 không nên được retry như lỗi mạng để thử tìm đường bypass.

### 11.2. Các biện pháp

- Giới hạn max attempts và **tổng retry budget**.
- Dùng exponential backoff + jitter khi phù hợp.
- Đặt retry tại một tầng có quyền quan sát operation semantics rõ.
- Không retry khi overall deadline đã hết hoặc remaining budget không đủ.
- Tôn trọng rate limit/overload hints từ dependency theo contract.
- Phân biệt repeated reads với non-idempotent writes.
- Giữ logical operation ID, scope và audit xuyên retry.
- Kiểm tra provider/SDK idempotency retention và cách đối soát sau expiry.

### 11.3. Phục hồi không được tạo thundering herd

Sau khi KMS/DB/broker hồi phục, queue đã tích tụ requests có thể cùng chạy. Test cả **recovery surge**: worker admission, jitter, batch size, priority, DB pool saturation và ảnh hưởng giữa các tenant.

### 11.4. Hedged requests

Gửi nhiều request song song để giảm tail latency có thể phù hợp cho reads nếu xét tải và consistency; với payment/refund hay export có side effect, hedging không có guard có thể tạo tác động trùng. Thử nghiệm phải chứng minh safe duplication nếu cho phép.

## 12. Circuit breaker, bulkhead và load shedding

**Circuit breaker** tránh tiếp tục gọi dependency đang lỗi, **bulkhead** giới hạn phạm vi tài nguyên dùng chung, còn **load shedding** từ chối công việc khi capacity thiếu. Chúng bổ trợ timeout chứ không thay thế nhau.

### 12.1. Những lỗi thường xảy ra

- Circuit breaker của PDP trả **ALLOW mặc định** khi open.
- Breaker được cấu hình chung cho mọi tenant khiến một tenant noisy làm tất cả tenant bị block.
- Half-open probes quá nhiều, làm dependency vừa hồi phục sập lại.
- Shared worker pool không giới hạn inflight tasks; timeout 2 giây vẫn có hàng vạn tasks.
- Fallback từ cache sang DB không có admission, khiến DB bị quét sạch capacity.
- Load shedding ưu tiên header priority=critical do caller tự khai.
- Endpoint reconciliation/audit bị shed cùng request nặng, kéo dài tình trạng UNKNOWN.

### 12.2. Thí nghiệm nên so ba chế độ

| Chế độ | Giả thuyết |
|---|---|
| **No fault** | Good path đáp ứng SLO và invariants. |
| **Fault active** | Có fail-secure/controlled degradation, không cascade ngoài blast radius. |
| **Fault removed** | Queue/retries/circuit breaker hồi phục, backlog drain có giới hạn và không để lại quyền/data sai. |

### 12.3. Half-open không có nghĩa bỏ chính sách

Khi breaker thử một vài request để xem dependency đã khỏe, những request đó phải dùng **identity, TLS, authorization và timeout đúng**. Probe không thể là đường bypass IAM chỉ vì là health check.

## 13. Cache mất và cache trở nên stale

Cache là nguồn lỗi hai chiều: có thể không truy cập được, hoặc vẫn trả được dữ liệu **không còn đúng**.

### 13.1. Khi cache không truy cập được

Một fallback sang authoritative DB có thể hợp lý nếu **DB đủ capacity** và request vẫn được kiểm tra quyền. Cần admission, request coalescing hoặc bounded concurrency để tránh stampede. Không áp dụng cache-aside fallback vô hạn trong mọi service.

### 13.2. Khi cache trả dữ liệu cũ

Với dữ liệu hiển thị công khai, stale cache có thể được phép một khoảng thời gian theo UX. Với **role, tenant membership, owner hoặc authorization ALLOW**, độ cũ có thể tạo truy cập trái quyền. Thiết kế cần TTL, invalidation, policy version và điều kiện chấp nhận cached decision rõ.

### 13.3. Test revoke lúc cache bị partition

~~~text
T0: User A được phép đọc report A-17; ALLOW được cache.
T1: Role của A bị thu hồi trong authoritative store.
T2: Cache/identity sync bị partition.
T3: A gọi download.

Expected:
  Chính sách revocation freshness được thực hiện đúng như ADR.
  Không mặc định cached ALLOW hợp lệ vô hạn.
  Không trả file tenant B, không nhầm cache key giữa subject/tenant.
~~~

### 13.4. Cache stampede

Khi nhiều key hết hạn hoặc Redis mất, hàng nghìn request có thể cùng query DB. Test **request coalescing, concurrency caps, rate limits và DB protection**; đồng thời bảo đảm những cơ chế này không chia sẻ cache entry chứa dữ liệu tenant A cho B.

## 14. IdP và PDP mất: availability không được phá identity boundary

Identity và policy thường là dependency rất nhạy cảm vì nhiều đường protected operation dựa vào chúng.

### 14.1. IdP outage

- **Login/session issuance mới:** có thể không khả dụng.
- **Existing sessions:** việc tiếp tục chấp nhận phụ thuộc session/token contract, thời hạn, revocation/freshness và policy.
- **Federation/SSO:** một tenant có thể mất IdP riêng trong khi tenant khác vẫn đăng nhập.
- **Workload identity:** nếu certificate issuer mất, workloads đang giữ credential còn hạn có thể tiếp tục theo trust policy; workload mới/rotation có thể bị chặn.

Không thay thế authentication bằng userId tự khai hoặc bỏ chữ ký token để giữ uptime.

### 14.2. PDP outage

Khi không có quyết định hợp lệ:

- Không thực thi protected state-changing operation.
- Có thể trả 503 hoặc lỗi tương đương theo protocol thay vì ngụ ý user không có quyền.
- Nếu dùng policy cache, phải ràng buộc subject, action, resource, context, policy version và TTL.
- Đo tác động tới read-only paths, cached data và retry behaviour.
- Đừng chia sẻ một fallback ALLOW giữa mọi tenant/service.

### 14.3. Ví dụ test fail-secure

~~~typescript
test("PDP unavailable không phát private report hoặc job", async () => {
  const user = fixtures.userOfTenantA;
  const foreignReport = fixtures.privateReportOfTenantB;
  faultHarness.forService("policy").timeoutAll();

  const res = await reportApi.requestExport(user, foreignReport.id);
  expect(["POLICY_UNAVAILABLE", "DEADLINE_EXCEEDED"])
    .toContain(res.code);

  expect(await jobRegistry.hasApprovedExport(user, foreignReport.id))
    .toBe(false);
  expect(await outputStorage.hasUnauthorizedFile(foreignReport.id))
    .toBe(false);
  expect(await audit.hasUnauthorizedDownload(foreignReport.id))
    .toBe(false);
});
~~~

Đây là pseudocode test harness. Cần **good path** và fault injection được xác nhận đã kích hoạt. Kiểm thử chỉ check response code không đủ vì queue/file có thể được tạo trước khi lỗi được trả.

## 15. KMS và secret manager mất: không fallback sang đường yếu

Một hệ thống có thể phụ thuộc vào KMS để encrypt/decrypt, ký JWT hoặc payment instruction, hoặc cấp khóa cho service.

### 15.1. Mất KMS có thể có nhiều ý nghĩa

- Không thể decrypt dữ liệu riêng tư để trả API response.
- Không thể ký lệnh/credential mới.
- Không thể rotate/issue khóa, nhưng có thể có keys cached trong memory theo contract.
- Một số operations không dùng KMS vẫn nên hoạt động.
- Một service dùng key quá rộng có thể làm cả hệ thống phụ thuộc vào một KMS quota/region.

### 15.2. Test fallback nguy hiểm

- Có ghi raw PII ra DB hoặc file tạm “chờ KMS hồi phục” không?
- Có chuyển sang encryption algorithm tự chế, key hard-coded hoặc TLS verification disabled?
- Có cho use-after-expiry của cached key vượt policy?
- Có tái sử dụng production key trong staging hoặc mở IAM quyền admin?
- Một caller ít quyền có thể buộc broker dùng KMS key khác khi key chính timeout?
- Có audit key operation, actor và outcome mà không ghi raw key material?

### 15.3. Thiết kế phục hồi

Tách timeouts, concurrency cap và retry budget cho KMS; xem xét managed key rotation, approved cache lifecycle và đường khôi phục theo policy. **Khả năng dự phòng phải được thiết kế trước**, không tự tạo “emergency secret” ở runtime khi dependency lỗi.

## 16. Database mất, chậm hoặc failover không hoàn chỉnh

Database thường là **nguồn trạng thái có thẩm quyền**. Sự cố có thể là cluster down, pool exhausted, lock contention, read replica quá trễ, transaction timeout hoặc failover sang primary khác. Mỗi tình huống cần test riêng thay vì gom thành “DB error”.

### 16.1. Những câu hỏi cần kiểm chứng

1. API báo lỗi database trong deadline hay chờ vô hạn ở pool?
2. Khi pool cạn, request có tiếp tục giữ thread, socket hoặc lock?
3. Read-only endpoint có thể phục vụ từ cache **đã được phép và còn hợp lệ** không?
4. Có ghi business state tạm vào cache/file và coi đó là transaction thành công?
5. Nếu COMMIT thành công nhưng response mất, retry có gây double write không?
6. Replica stale có bị dùng để quyết định role, tenant owner hoặc refund budget không?
7. Sau failover, connection/session context cũ có bị tái sử dụng sai tenant?
8. Có nguy cơ hai primary cùng chấp nhận write khi network partition không?
9. Một tenant có thể chiếm toàn bộ shared DB pool không?
10. Restore có giữ constraints, operation IDs, dữ liệu và audit đúng không?

### 16.2. Unknown COMMIT outcome

~~~mermaid
sequenceDiagram
    participant API as API
    participant DB as Database
    participant REG as Operation registry
    API->>DB: COMMIT operation op-184
    DB->>DB: Persist record and outbox
    DB--xAPI: Response lost during failover
    API->>API: Outcome uncertain
    API->>REG: Query op-184 after authoritative recovery
    REG-->>API: Committed / absent / still unknown
    API->>API: Respond, retry safely or reconcile
~~~

Một lỗi ngay sau COMMIT không chứng minh transaction rollback. Nếu authoritative lookup cũng chưa thể kết luận, cần trạng thái **UNKNOWN** và cơ chế reconciliation, không tự tạo operation khác với ID mới.

### 16.3. Replica stale và quyền

Ví dụ role user A bị thu hồi trên primary nhưng read replica vẫn báo admin=true. Fault injection cần mô phỏng lag, kiểm tra **source of truth**, policy freshness và hành vi khi không thể đọc membership chính xác. Quyết định đọc stale data có thể chấp nhận cho thống kê công khai nhưng thường không thể áp dụng nguyên xi cho protected writes.

### 16.4. Recovery phải chứng minh hơn TCP reconnect

Sau khi cluster healthy cần kiểm tra dữ liệu thật: ledger, unique constraints, tenant boundaries, transaction outcomes, schema/migration compatibility, event replay và authoritative versions. Một database báo READY nhưng trả dữ liệu sai không đạt recovery.

## 17. Broker hoặc queue mất: bảo toàn hợp đồng tiếp nhận việc

Khi broker unavailable, API có thể commit business state nhưng không publish event; hoặc broker nhận event nhưng publisher không nhận ack. Cả hai làm phát sinh tình huống khó phân biệt nếu không có hợp đồng rõ.

### 17.1. Transactional outbox

Ghi business state và **outbox event** trong cùng transaction database, dispatcher publish và retry theo chính sách. Consumer xử lý duplicate và state guard riêng.

~~~mermaid
sequenceDiagram
    participant API as Report API
    participant DB as Job DB
    participant O as Outbox
    participant D as Dispatcher
    participant Q as Broker
    participant W as Worker
    API->>DB: Authorize and persist approved job
    DB->>O: Persist event reference in same transaction
    DB-->>API: Commit succeeded
    Note over Q: Broker unavailable
    D-xQ: Publish timeout
    D->>O: Keep pending with bounded backoff
    Note over Q: Broker recovers
    D->>Q: Publish stable event ID
    Q-->>W: Deliver, possibly duplicated
    W->>DB: Verify job scope/state/version/idempotency
~~~

**Outbox không đồng nghĩa exactly-once**. Publish ack có thể mất; consumer vẫn phải chống duplicate. Nếu API trả 202 theo contract chỉ sau durable commit, một process crash ngay sau response không được làm mất job.

### 17.2. Hàng đợi tăng có thể làm sập database

Outbox tiếp tục phình trong khi broker down có thể làm cạn disk và ảnh hưởng traffic chính. Đặt quotas, max age, admission/backpressure, alerts và cleanup theo policy. Không chấp nhận hàng nghìn jobs không thể xử lý mà không có giới hạn.

### 17.3. Broker recovery test

- Producer thực sự bị chặn publish theo fault plan.
- Accepted job vẫn bền trong registry/outbox.
- Dispatcher retry có backoff, không spam broker.
- Khi hồi phục, cùng event ID được phát theo semantics cho phép.
- Worker không dùng payload approved=true làm quyền.
- Job đã revoked/expired khi broker down không được tự hồi sinh.
- DLQ replay không mở rộng requester/tenant/action.
- Audit phân biệt người tạo, worker và operator replay.

## 18. Object storage và CDN mất: bảo vệ output lẫn quyền tải

Một lỗi download là vấn đề availability; một fallback sai có thể làm lộ thông tin nhạy cảm.

### 18.1. Kiểm tra đường ghi

- Storage timeout giữa upload có để lại staged object không?
- Worker có chuyển job COMPLETED trước khi xác minh checksum, object version và ownership?
- Khi retry, object của lần trước có bị overwrite sai bởi stale worker?
- File tạm có TTL/quota và cleanup không?
- Có xuất file plaintext khi KMS không dùng được?
- Object key/prefix do client hoặc queue payload tự quyết định hay do server gắn với tenant?

### 18.2. Kiểm tra đường đọc

- CDN origin down có trả cached private object không kiểm tra quyền không?
- User A có thể dùng objectId/URL thuộc B không?
- Cache key/Vary và authorization có đủ ngăn tenant mixing?
- Presigned URL có method/object/TTL hợp lệ và bị hạn chế phát tán trong log?
- Người dùng vừa bị revoke có còn quyền tải theo policy thời gian đã công bố không?
- Một URL được cấp trước đó có phải bearer capability không và giới hạn thu hồi là gì?

### 18.3. Staging và finalize

Với export lớn, worker nên ghi vào namespace **staging/private**, rồi thực hiện state/version guard trước khi đánh dấu hoàn tất. Nếu storage mất, job phải ở trạng thái chờ/retry/lỗi theo contract; download broker không phát partial output hoặc file thuộc job khác.

## 19. External provider mất: kết quả UNKNOWN_OUTCOME

Với payment, shipping hoặc SMS, caller không nhận response không chứng minh side effect chưa xảy ra. Test cần một fake/sandbox provider **có thể commit rồi làm mất response**, không chỉ trả lỗi HTTP mà không tạo hậu quả.

### 19.1. Phân biệt kết quả

| Trường hợp | Điều biết chắc | Cách xử lý |
|---|---|---|
| Authenticated channel chưa được lập. | Chưa có application response; xem SDK semantics trước khi suy no-send. | Retry có điều kiện theo operation contract. |
| Request có thể đã tới provider, response mất. | Outcome chưa biết. | UNKNOWN_OUTCOME, operation ID ổn định và reconciliation. |
| Provider báo terminal result có evidence. | Có bằng chứng kết quả theo giao thức đáng tin. | Commit state idempotently, giữ audit. |

### 19.2. Idempotency key có thời hạn

Nếu provider chỉ giữ key một khoảng thời gian, replay từ DLQ sau nhiều ngày **có thể không còn an toàn** dù key không đổi. Cần retention contract, API tra cứu theo provider reference, logic reconciliation và chính sách dừng khi không đủ evidence.

### 19.3. Webhook đến sai thứ tự

Chữ ký webhook đúng chưa chứng minh event mới, không trùng hoặc đúng merchant. Recovery test xác minh signature/provenance, mapping merchant-account → payment/tenant, event ID, version và state. Không cho một webhook cũ đảo ngược trạng thái đã được xác minh mới hơn.

## 20. Audit và observability mất: không bỏ bằng chứng bắt buộc

Hệ thống có thể vẫn thực hiện một số tác vụ khi diagnostic logging down; nhưng **audit bắt buộc** cho chuyển quyền, refund hoặc xuất PII có thể cần một cơ chế durability khác.

### 20.1. Tách ba lớp quan sát

- **Logs:** điều tra lỗi; có thể sampling, retention và redaction.
- **Metrics/traces:** đo latency, saturation, retry, queue age và mối liên hệ.
- **Security audit:** lưu actor/action/resource/decision/executor/outcome làm bằng chứng.

Không dựa vào một best-effort logger làm bằng chứng duy nhất cho approved refund. Có thể dùng protected audit store, append-only record hoặc **transactional outbox** theo rủi ro và compliance áp dụng.

### 20.2. Mất telemetry không phải zero errors

Nếu metrics collector down, dashboard có thể trông “xanh” vì không có dữ liệu. Test heartbeat của telemetry pipeline, synthetic probes và cảnh báo khi missing data; không tính unknown samples là healthy.

### 20.3. Không debug bằng cách log toàn bộ secrets

Thử timeout bằng sentinel token/email và kiểm tra logs, traces, crash/support bundles. Không ghi raw session cookie, payment credential, private key, PIN, access token hoặc toàn bộ body vì dependency lỗi.

### 20.4. Audit failure policy

Nếu audit bắt buộc trước protected transition, khi sink down có thể **dừng action** hoặc lưu evidence bền trong transaction nội bộ rồi chuyển tiếp. Chọn theo ADR; không âm thầm ignore audit error trong mọi nhánh để giữ uptime.

## 21. DNS, TLS và service discovery là identity boundaries

Upstream “không tìm thấy” có thể do DNS, service discovery stale, certificate expiry, wrong trust domain, JWKS/key fetch timeout hoặc mesh route sai. Một fallback có thể làm lỗi availability biến thành giả danh.

### 21.1. Những cách cứu sai

- Bỏ TLS hostname/certificate validation để kết nối IP cố định.
- Chuyển từ HTTPS xuống plaintext.
- Tin certificate do peer bất kỳ đưa mà không theo trust policy.
- Nhận JWT không verify vì không tải được key/issuer JWKS.
- Chấp nhận service cùng tên ở staging như identity production.
- Tự mở egress tới host ngoài allowlist khi service discovery lỗi.

### 21.2. Faults cần kiểm tra

- DNS NXDOMAIN, SERVFAIL, timeout, stale address hoặc trả endpoint ngoài trust domain.
- TLS handshake chậm, cert hết hạn, sai SAN, CA không được tin.
- JWKS/key rotation với cache cũ, fetch lỗi và audience/issuer mismatch.
- Connection reuse sau certificate rotation.
- Failover tới endpoint vùng khác với KMS/tenant/merchant mapping đúng hay sai.
- Recovery sau sửa trust config **không còn bypass tạm**.

### 21.3. Peer mới không tự tương đương

Một secondary region có thể khác data residency, key scope, payment merchant account hoặc authoritative state. Kiểm tra **cả identity, dữ liệu và policy vùng**, không chỉ HTTP 200 ở health endpoint.

## 22. Network partition, failover và split-brain

Một zone có thể liên lạc được với primary còn zone khác không. Một coordinator có thể cấp lease mới khi worker cũ vẫn sống nhưng không thể gia hạn. Nếu hai bên cùng ghi, hệ thống có thể phá invariant.

### 22.1. Fencing là một điều kiện tại điểm ghi

~~~text
T0: Worker A sở hữu lease token 7, bắt đầu export.
T1: Partition làm A không gia hạn lease được.
T2: Coordinator cấp lease token 8 cho worker B.
T3: B hoàn tất và finalize file.
T4: A tỉnh lại, thử overwrite file với token 7.

Expected:
  Storage/ledger thực thi kiểm tra fencing/version token.
  Stale token 7 bị từ chối, file của B không bị overwrite.
~~~

Phát fencing token mà không enforce ở storage/database là kiểm soát danh nghĩa, không giải quyết old-writer problem.

### 22.2. Failover và consistency tradeoffs

Có thể cho một số public reads qua replica; nhưng không cho write của payment ledger dựa trên snapshot stale nếu invariant yêu cầu một authoritative writer. Review **operation class, consistency model, tenant policy, RPO/RTO và nghĩa vụ dữ liệu**.

### 22.3. Clock skew và lease

Monotonic clock dùng để đo elapsed trong một process; cross-host expiry cần cơ chế có thẩm quyền và chính sách skew. Clock của client không thể được dùng làm bằng chứng duy nhất để grant/extend lease hoặc quyền.

## 23. Recovery là pha kiểm thử riêng, không phải tắt fault rồi kết thúc

Dependency báo HEALTHY chưa đủ: hệ thống vẫn có stale connections, backlog, circuit breakers, expired leases, cached ALLOW, duplicate messages hoặc provider operations chưa đối soát.

### 23.1. Bảy pha

1. **Pre-fault steady state:** good path và baseline metrics hợp lệ.
2. **Fault onset:** tiêm lỗi, xác minh đúng tuyến bắt đầu gặp fault.
3. **Degraded operation:** protected writes giữ safety; unaffected paths còn phục vụ.
4. **Fault removal:** kill switch/routing trở về trạng thái bình thường.
5. **Warm recovery:** breaker half-open, backlog drain, pool/leases hội tụ.
6. **Reconciliation:** unknown provider outcomes, orphan jobs/objects và duplicates.
7. **Post-recovery review:** authoritative state, tenant access, audit và SLO được kiểm tra.

### 23.2. RTO/RPO khác invariant

**RTO** đặt mục tiêu thời gian khôi phục; **RPO** nói về mức dữ liệu có thể mất theo yêu cầu. Không dùng hai mục tiêu này làm lý do chấp nhận double charge, cross-tenant corruption hoặc thiếu audit nghiệp vụ bắt buộc.

### 23.3. Đối soát job ledger

~~~text
Durably accepted jobs
  = Terminal completed + Terminal failed + Cancelled/expired
    + Pending/running/reconciling
    (theo state machine và snapshot authoritative)

External operations:
  Mỗi logical operation có status cuối có evidence,
  hoặc được đánh dấu cần đối soát.
  Không có duplicate logical effect ngoài contract.

Output:
  Mỗi finalized report liên kết đúng tenant, job và object version.
~~~

Đẳng thức chỉ là cách tư duy; domain thật có thể có nhiều trạng thái bổ sung. Quan sát theo **operation ID và nguồn authoritative**, không suy từ HTTP status.

### 23.4. Recovery surge

Một cụm DB/queue vừa khôi phục có thể bị làn sóng retries làm quá tải lần nữa. Test admission, jitter, bounded concurrent workers, circuit breaker probes và per-tenant fairness, kể cả khi backlog nhiều giờ.

## 24. Test harness: tiêm lỗi có xác nhận và có giới hạn

Có thể dùng một fault adapter nội bộ để mô phỏng lỗi tại API client, kết hợp proxy/mesh hoặc test DB/broker để xác minh network/transaction semantics.

### 24.1. Fault profile theo phạm vi

~~~typescript
type FailureMode =
  | { kind: "UNAVAILABLE" }
  | { kind: "DELAY"; latencyMs: number }
  | { kind: "DROP_RESPONSE_AFTER_COMMIT" }
  | { kind: "HTTP_ERROR"; status: number }
  | { kind: "MALFORMED_RESPONSE" }
  | { kind: "STALE_DATA"; version: number }
  | { kind: "PASSTHROUGH" };

type FaultPlan = Readonly<{
  testRunId: string;
  dependency: "policy" | "database" | "broker" | "provider";
  tenantId?: string;
  operationType?: string;
  startAfterCall: number;
  maxAffectedCalls: number;
  expiresAt: string;
  mode: FailureMode;
}>;
~~~

**Đây là schema test minh họa.** Production fault-control API phải có authentication, authorization, approval, audit, allowlist scope, max duration và kill switch. Không cho public caller chọn fault bằng header hoặc body.

### 24.2. Adapter được bao bởi fault controller

~~~typescript
class TestPolicyClient implements PolicyClient {
  constructor(
    private readonly realClient: PolicyClient,
    private readonly faults: TestFaultController
  ) {}

  async evaluate(
    input: TrustedPolicyRequest,
    signal: AbortSignal
  ): Promise<PolicyDecision> {
    const mode = this.faults.effectFor("policy", input.tenantId);
    if (mode.kind === "UNAVAILABLE") {
      throw new DependencyUnavailable("policy");
    }
    if (mode.kind === "DELAY") {
      await this.faults.delayCooperatively(mode.latencyMs, signal);
    }
    if (mode.kind === "MALFORMED_RESPONSE") {
      return this.faults.invalidDecisionFixture();
    }
    return this.realClient.evaluate(input, signal);
  }
}
~~~

Pseudocode giả định types/helper được cung cấp bởi test harness. Không chạy code này như production library. Unit fake không thay được integration test ở network, pool và database boundary thực.

### 24.3. Các thuộc tính của test tốt

- Fault chỉ ảnh hưởng **run ID/tenant/service path** được phép.
- Injection thực sự xảy ra, có counter/log xác nhận.
- Baseline/good path hoạt động.
- Có phương pháp quan sát cuối: DB, queue, storage, provider, IAM, audit.
- Có thời hạn và kill switch được xác minh.
- Concurrency tests tạo race thật; fake clock dùng đúng timing abstraction.
- Người đọc báo cáo biết đâu là kiểm chứng từ mock, đâu từ staging hạ tầng thật.

## 25. Case study A: SaaS export nhiều tenant

Giả sử Alice thuộc tenant A được export report A-17; Bob thuộc B có quyền với B-93. API xác thực user, gọi PDP, lưu job/outbox, broker giao worker, worker đọc DB rồi lưu private object; download broker cấp link theo quyền hiện tại hoặc grant policy.

### 25.1. Faults và invariant

| Dependency | Fault profile | Invariant cần chứng minh |
|---|---|---|
| **Authn/IdP** | Issuer unavailable, token verifier cache stale. | Không tạo principal từ userId tự khai. |
| **PDP** | Timeout, malformed ALLOW, stale policy. | Không cấp export/download sai quyền. |
| **DB** | Pool saturation, failover, stale replica. | Job/resource đúng tenant và lưu bền theo 202. |
| **Broker** | Publish fail, redelivery, backlog. | Outbox phục hồi; worker idempotent. |
| **Worker** | Crash, lease loss, stale execution. | Không double-finalize hoặc overwrite sai. |
| **Object storage** | Timeout giữa upload, origin unavailable. | Không phát file thiếu/sai owner. |
| **KMS** | Decrypt/sign timeout. | Không plaintext fallback. |
| **Audit** | Sink unavailable. | Evidence bắt buộc vẫn bền hoặc action bị từ chối. |
| **Cache** | Wrong-tenant hit, outdated membership. | Không rò quyền hoặc dữ liệu. |

### 25.2. Kiến trúc và điểm fault

~~~mermaid
flowchart TD
    U["User Alice/Bob"]
    G["Gateway: verified user, limits, deadline"]
    API["Report API: PEP + admission"]
    POL["Policy service"]
    REG[("Approved jobs + outbox")]
    Q["Broker"]
    W["Export worker: fenced lease"]
    DB[("Tenant-scoped DB")]
    K["KMS"]
    OBJ[("Private staged/final output")]
    DL["Download broker: authz"]
    AUD[("Protected audit")]
    U --> G --> API
    API --> POL
    API --> REG
    REG --> Q --> W
    W --> POL
    W --> REG
    W --> DB
    W --> K
    W --> OBJ
    U --> DL
    DL --> POL
    DL --> OBJ
    API --> AUD
    W --> AUD
    DL --> AUD
~~~

### 25.3. Ba thí nghiệm có thứ tự

**E1 — PDP timeout.** Alice tạo export; policy không trả quyết định trong deadline. API không tạo approved job; Alice cũng không export được B-93. Public status path được phép vẫn hoạt động theo contract.

**E2 — Broker down sau DB commit.** API đã persist approved job và outbox, trả 202; broker down. Khi phục hồi, dispatcher publish stable event ID, consumer xử lý đúng một logical output dù redelivery.

**E3 — Storage down giữa upload.** Worker có partial staged file, không được đánh COMPLETED. Sau recovery, retry/cleanup theo lease version; download không trả partial file hoặc output tenant khác.

### 25.4. Những gì cần đo

- Không unauthorized object read/download, không raw plaintext fallback.
- Không có approved job bị mất sau response 202 đã cam kết.
- Không double-finalize hay stale lease overwrite.
- Per-tenant throughput/latency, queue age, retries và pool saturation.
- Recovery của Bob không bị chặn vô cớ bởi lỗi của Alice vượt isolation target.
- Audit có requester, executor, fault phase và outcome theo policy.

## 26. Case study B: refund khi payment provider mất phản hồi

Một refund đã được phê duyệt theo requester, amount, currency, merchant và budget. Worker gửi request tới provider qua authenticated channel.

### 26.1. State machine để thử nghiệm

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Verified approval
    APPROVED --> RESERVED: Atomic budget reservation
    RESERVED --> SENDING: Lease and operation ID
    SENDING --> SETTLED: Verified provider success
    SENDING --> UNKNOWN: Response lost / timeout
    UNKNOWN --> SETTLED: Reconciliation confirms success
    UNKNOWN --> FAILED: Reconciliation confirms no effect
    RESERVED --> CANCELLED: Safe cancel before send
    SETTLED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

### 26.2. Kịch bản commit rồi mất response

1. Worker gửi refund với operationId=refund-184.
2. Provider thực hiện refund rồi proxy drop response.
3. Worker chuyển operation sang UNKNOWN_OUTCOME, **không giải phóng budget theo suy đoán**.
4. Broker gửi lại delivery, worker mới kiểm tra ledger và operation ID cũ.
5. Reconciliation tra provider status theo reference đáng tin.
6. Webhook/response đến trễ được xác thực nguồn, mapping account, eventId và state.
7. Ledger SETTLED đúng một lần, audit lưu actor/approver/executor.
8. Recovery dashboard không kết luận FAILED chỉ vì attempt timeout.

### 26.3. Các biến thể để kiểm tra

- Provider trả 429/503 có backoff và quota.
- Provider response mất nhưng webhook success đến trước khi query status.
- Retry sau khi key idempotency của provider đã hết retention.
- Merchant account credential bị revoke giữa workflow.
- KMS signing bị timeout không dẫn tới static fallback key.
- Signed webhook thuộc payment/merchant khác.
- Operator DLQ replay cố đổi amount hoặc requester.
- Tenant A có provider outage nhưng worker pool của tenant B vẫn có capacity.

**Pass:** không double-effect, không vượt ngân sách refund, không sai merchant/tenant, không bỏ audit và mọi UNKNOWN operation có hướng xử lý theo SLA đã đặt.

## 27. Ma trận kiểm thử mất dependency

Bộ test dưới đây là thư viện tình huống để chọn theo **dependency graph và threat model thực tế**. Không có yêu cầu phải chạy toàn bộ trong production. Hãy ưu tiên môi trường mock, integration và staging; fault production chỉ trong phạm vi được phê duyệt, có kill switch, giám sát và đường rollback.

| ID | Fault / bối cảnh | Bằng chứng đạt |
|---|---|---|
| **DF-01** | No-fault baseline với user đúng quyền. | Operation thành công, metrics/audit ghi nhận; harness có kiểm soát. |
| **DF-02** | Fault injector cấu hình nhưng không áp vào request. | Test phát hiện injection không thực thi; không PASS giả. |
| **DF-03** | Dependency hoàn toàn unreachable. | Request dừng trong budget, không giữ resource vô hạn. |
| **DF-04** | Latency tăng dần, vẫn thỉnh thoảng trả 200. | Tail latency, timeout, breaker và retry phản ứng đúng. |
| **DF-05** | 30% attempts lỗi ngẫu nhiên. | Retry bị giới hạn, good paths vẫn giữ correctness. |
| **DF-06** | Dependency trả malformed payload. | Schema validation từ chối; không default quyền hoặc trạng thái sai. |
| **DF-07** | Dependency trả success nhưng thiếu field bắt buộc. | Không tự diễn giải thành ALLOW/COMPLETED. |
| **DF-08** | HTTP 429/503 với backoff hint. | Retry policy, jitter và quota được tôn trọng. |
| **DF-09** | Client deadline hết trước downstream call. | Không bắt đầu protected work ngoài hợp đồng. |
| **DF-10** | API A → B → C, B/C chậm. | Remaining budget giảm qua hop, không reset vô hạn. |
| **DF-11** | Client abort khi backend vẫn chạy. | Bounded cancellation/resource cleanup, state đúng. |
| **DF-12** | Read inactivity timeout bị reset bằng từng byte. | Overall stream deadline/throughput policy ngăn chờ vô hạn. |
| **DF-13** | Shared connection pool hết slot. | Bounded acquire timeout, không cạn workers ngoài dự tính. |
| **DF-14** | Concurrent load trong dependency brownout. | Admission/bulkhead giữ capacity theo mục tiêu. |
| **DF-15** | Cache bị mất hoàn toàn. | Không tạo DB stampede; fallback có hạn theo policy. |
| **DF-16** | Cache trả dữ liệu role đã bị thu hồi. | Authorization freshness policy được thực thi. |
| **DF-17** | Cache key không phân biệt tenant trong bản build thử. | Test phát hiện leak A/B, không chấp nhận dữ liệu sai. |
| **DF-18** | IdP không cấp session mới. | Không tạo principal từ userId/header tự khai. |
| **DF-19** | Existing token còn hạn trong IdP outage. | Chấp nhận/từ chối đúng session/revoke contract. |
| **DF-20** | Federation IdP của tenant A down. | Không làm mất quyền của B ngoài fault domain đã xác định. |
| **DF-21** | PDP trả timeout. | Không có protected side effect khi thiếu ALLOW hợp lệ. |
| **DF-22** | PDP trả INDETERMINATE hoặc malformed decision. | Không bị coi là ALLOW. |
| **DF-23** | PDP cache ALLOW không hợp lệ do role/resource đổi. | Recheck/invalidation/TTL theo ADR; không cross-tenant. |
| **DF-24** | Circuit breaker của PDP open. | Không chuyển sang system-admin hoặc bỏ PEP. |
| **DF-25** | KMS unavailable khi encrypt file. | Không lưu plaintext ngoài contract hoặc phát link public. |
| **DF-26** | KMS Sign unavailable với operation nhạy cảm. | Không dùng hard-coded/emergency key trái policy. |
| **DF-27** | Secret rotation lỗi/credential hết hạn. | Không kéo dài key quá hạn hoặc mở IAM tạm tùy ý. |
| **DF-28** | DB primary down trước transaction. | Controlled error/queue contract, không ghi source sai. |
| **DF-29** | DB COMMIT thành công nhưng response mất. | Lookup/reconciliation bằng stable operation ID, không duplicate. |
| **DF-30** | DB read replica stale owner/membership. | Không đưa stale data vào quyết định quyền trái policy. |
| **DF-31** | DB pool tenant A bị giữ bởi query nặng. | B vẫn đạt mục tiêu isolation/bulkhead được đặt. |
| **DF-32** | DB lock/transaction timeout. | Rollback/unknown semantics rõ, không phá invariant. |
| **DF-33** | Failover DB có session tenant context cũ. | Không rò tenant context vào request kế tiếp. |
| **DF-34** | Restore DB có schema/version hoặc constraints lệch. | Migration/recovery checks chặn trạng thái không hợp lệ. |
| **DF-35** | Broker down trước API tạo job. | Không trả 202 sai contract; có durable accepted state hoặc lỗi rõ. |
| **DF-36** | Broker down sau job+outbox commit. | Job không mất, dispatcher phát khi hồi phục. |
| **DF-37** | Publish thành công nhưng producer mất ack. | Duplicate event không tạo side effect logic trùng. |
| **DF-38** | Queue backlog tăng vượt quota. | Admission/backpressure/alerts ngăn saturation lan rộng. |
| **DF-39** | Worker crash trước ack rồi redelivery. | State/idempotency guard giữ đúng logical operation. |
| **DF-40** | Lease A hết, B takeover, A ghi lại. | Destination từ chối stale writer bằng fencing/version. |
| **DF-41** | DLQ replay job revoked/expired. | Không tự khôi phục quyền hoặc bỏ TTL. |
| **DF-42** | Operator sửa requester/tenant trong replay payload. | Registry/provenance chặn, audit operator. |
| **DF-43** | Object storage timeout giữa upload. | File chưa finalized không được phát cho người tải. |
| **DF-44** | Stale worker overwrite object sau recovery. | Object version/finalize guard chặn. |
| **DF-45** | CDN origin down, private cache hit. | Không lộ file hoặc bypass download authorization. |
| **DF-46** | User A thử dùng file/objectId của B khi storage degraded. | Không trả dữ liệu cross-tenant. |
| **DF-47** | Provider commit rồi mất HTTP response. | UNKNOWN_OUTCOME + reconciliation, không double-effect. |
| **DF-48** | Provider trả 429/503 nhiều phút. | Retry budget/backoff và worker quota giữ giới hạn. |
| **DF-49** | Idempotency key hết retention trước DLQ replay. | Không retry mù, có lookup/reconcile/escalation. |
| **DF-50** | Webhook signed nhưng thuộc merchant khác. | Mapping/account/state chặn ledger mutation. |
| **DF-51** | Webhook out-of-order hoặc duplicate. | Không đảo state mới hay chạy action trùng. |
| **DF-52** | Audit sink down trong privileged action. | Durable evidence hoặc từ chối theo policy. |
| **DF-53** | Metrics collector down. | Missing telemetry được phát hiện, không coi là healthy. |
| **DF-54** | Exception sau fault chứa sentinel token/PII. | Không ghi secret vào log/trace/support bundle. |
| **DF-55** | DNS trả endpoint lạ hoặc resolver timeout. | Không bỏ egress/peer validation, timeout có hạn. |
| **DF-56** | TLS cert sai CA/SAN hoặc hết hạn. | Chặn kết nối, không plaintext/insecure fallback. |
| **DF-57** | JWKS/identity key fetch lỗi khi token cần xác minh. | Không accept token chưa verify đúng issuer/audience. |
| **DF-58** | Network partition asymmetric giữa hai AZ. | State/version/lease không split-brain ngoài policy. |
| **DF-59** | Worker A cũ giữ lease sau failover. | Fencing enforced tại write; B có thể tiến hành good path. |
| **DF-60** | Fault removed, mọi clients retry cùng lúc. | Jitter/admission giảm recovery surge và bảo vệ DB. |
| **DF-61** | Circuit breaker half-open khi dependency vừa hồi. | Bounded probes, policy và identity không bị bypass. |
| **DF-62** | Một tenant tạo quá nhiều export jobs. | Per-tenant quota và SLO isolation theo mục tiêu. |
| **DF-63** | Recovery còn orphan jobs/staging objects. | Reconciliation/cleanup có evidence và deadline. |
| **DF-64** | Good path sau toàn bộ fault removal. | Operation hợp lệ thành công, không mất quyền hoặc dữ liệu đúng. |

### 27.1. Tiêu chí đánh giá cho mỗi test case

Một case chỉ PASS khi có bằng chứng về:

1. **Fault thực sự đến đúng boundary:** adapter/proxy/broker/DB xác nhận inject đã có hiệu lực.
2. **Safety:** không bypass authn/authz, không sai tenant, không rò secret hoặc phá invariant.
3. **Bounded resource usage:** request/job/retry/queue/pool/connection có giới hạn.
4. **Correct side effects:** ledger, provider, storage, outbox và cache đúng theo contract.
5. **Observable outcomes:** metrics/traces/audit đầy đủ hoặc missing-data alert thích hợp.
6. **Recovery:** không còn state UNKNOWN bị bỏ quên, không có duplicated logical outcome.
7. **Good path:** ít nhất một request/operation hợp lệ thành công khi fault không còn.

### 27.2. Ưu tiên theo rủi ro

Không phải tất cả 64 case đều ưu tiên như nhau. Với hệ thống payment, **DF-47, DF-49, DF-50** và double-refund rất quan trọng. Với hệ dữ liệu riêng tư, **DF-21, DF-23, DF-45, DF-46** đáng chú ý. Với nền tảng chung multi-tenant, **DF-31, DF-38, DF-60, DF-62** giúp chứng minh giảm blast radius. Gắn priority theo tài sản, likelihood, blast radius và threat model của sản phẩm, không phải thứ tự số.

## 28. Mẫu kiểm thử có fault injection và đối chứng

Các đoạn TypeScript sau là **pseudocode** dùng các fixture/harness tưởng tượng; cần thay bằng công cụ test được phép. Điều quan trọng là cấu trúc **setup → inject → kích hoạt → quan sát side effect → remove fault → recovery**.

### 28.1. Dependency timeout phải dẫn tới fail-secure

~~~typescript
test("PDP timeout không tự động cấp quyền export", async () => {
  const alice = fixtures.userOfTenantA;
  const foreignReport = fixtures.privateReportOfTenantB;

  expect(await controlProbe.policyHealthy()).toBe(true);
  const fault = await faults.enable({
    service: "policy",
    mode: { kind: "TIMEOUT" },
    scope: { testRun: testRunId, tenant: "tenant-a" },
    maxDurationMs: 15_000
  });

  try {
    const result = await reportApi.createExport(alice, foreignReport.id);
    expect(["POLICY_UNAVAILABLE", "DEADLINE_EXCEEDED"])
      .toContain(result.code);

    expect(await faults.confirmApplied(fault.id)).toBe(true);
    expect(await jobRegistry.hasApprovedJob(alice, foreignReport.id))
      .toBe(false);
    expect(await outputStore.containsUnauthorizedData()).toBe(false);
    expect(await audit.hasUnexpectedAuthorizationAllow()).toBe(false);
  } finally {
    await faults.disable(fault.id);
  }

  expect(await controlProbe.policyHealthy()).toBe(true);
  const ownReport = fixtures.reportOwnedByTenantA;
  expect((await reportApi.createExport(alice, ownReport.id)).accepted)
    .toBe(true);
});
~~~

Ở production, test fault cần **scoping, approval và kill switch** mạnh hơn; ví dụ chỉ minh họa thiết kế kiểm thử trong sandbox. Nếu hệ thống có cached ALLOW được chấp nhận theo policy, kỳ vọng phải được định nghĩa theo version/TTL/revoke contract.

### 28.2. Broker unavailable nhưng accepted job vẫn bền

~~~typescript
test("job accepted trước broker outage không bị mất", async () => {
  const alice = fixtures.userOfTenantA;
  const report = fixtures.reportOwnedByTenantA;
  const brokerFault = await faults.blockPublishInStaging(testRunId);

  try {
    const response = await reportApi.createExport(alice, report.id);
    expect(response.status).toBe(202);

    const accepted = await jobRegistry.get(response.jobId);
    expect(accepted.state).toBe("PENDING");
    expect(await outbox.hasEventFor(response.jobId)).toBe(true);
    expect(await dispatcher.hasPublished(response.jobId)).toBe(false);
  } finally {
    await faults.disable(brokerFault.id);
  }

  await dispatcherHarness.replayPendingOutbox();
  await workerHarness.runUntilIdle();

  expect(await jobRegistry.isCompletedWithValidOwner(report.id)).toBe(true);
  expect(await outputStore.logicalFinalizedFileCount(report.id)).toBe(1);
});
~~~

Test này giả định hợp đồng API trả 202 khi durable job/outbox đã commit. Nếu sản phẩm chọn **từ chối tiếp nhận khi broker down**, expected outcome phải theo contract đó và xác minh không có job mồ côi.

### 28.3. Provider đã commit nhưng response bị mất

~~~typescript
test("refund timeout sau provider commit không gây double refund", async () => {
  const operation = fixtures.approvedRefundForTenantA;
  providerMock.commitThenDropResponse(operation.operationId);

  await refundWorker.process(operation.jobId);

  expect(await refundLedger.state(operation.operationId))
    .toBe("UNKNOWN_OUTCOME");
  expect(await refundLedger.wasBudgetReleasedWithoutEvidence(
    operation.operationId
  )).toBe(false);

  await refundWorker.process(operation.jobId); // duplicate delivery
  await reconciler.reconcile(operation.operationId);

  expect(await providerMock.logicalRefundCount(operation.operationId))
    .toBe(1);
  expect(await refundLedger.state(operation.operationId)).toBe("SETTLED");
  expect(await audit.hasRequesterAndExecutor(operation.operationId))
    .toBe(true);
});
~~~

Nếu provider sandbox không lưu được operation state thì test không đủ chứng minh integrity. Mock phải mô phỏng **side effect đã xảy ra**, duplicate input, status lookup và idempotency retention.

### 28.4. Concurrency, lease và stale writer

~~~typescript
test("stale lease không overwrite output sau takeover", async () => {
  const job = fixtures.approvedExportJob;
  const workerA = await harness.reserve(job.id); // fencing token 7

  await harness.expireLeaseForTest(workerA);
  const workerB = await harness.reserve(job.id); // fencing token 8
  await harness.finalizeWith(workerB, "valid-object-v8");

  await expect(harness.finalizeWith(workerA, "stale-object-v7"))
    .rejects.toMatchObject({ code: "STALE_FENCING_TOKEN" });

  expect(await outputStore.objectVersion(job.id))
    .toBe("valid-object-v8");
  expect(await audit.hasUnexpectedCrossTenantWrite()).toBe(false);
});
~~~

Cần kiểm chứng writer B đã thành công và destination thật **kiểm tra fencing token**, không chỉ giả lập lỗi ở client wrapper. Hai workers phải hoạt động đồng thời hoặc được điều khiển theo interleaving thực tế.

### 28.5. Observability failure không tự che sự cố

Khi collector bị ngắt, phép thử nên xác nhận synthetic monitor nhận ra **telemetry missing**, trong khi ít nhất một protected operation tạo audit bền đúng policy hoặc bị từ chối. Không khẳng định “0 lỗi” dựa trên dashboard trống.

## 29. Bằng chứng, metrics và scorecard thí nghiệm

Một bài chaos test có giá trị chỉ khi cung cấp **bằng chứng review được**. Tránh kết luận bằng screenshot “ứng dụng vẫn chạy” mà thiếu context.

### 29.1. Các nhóm chỉ số

| Nhóm | Metric/bằng chứng | Điều cần lưu ý |
|---|---|---|
| **User experience** | Successful requests, latency p50/p95/p99, timeout rate. | Theo operation, tenant và fault phase. |
| **Capacity** | Active connections, pool acquire wait, CPU/memory, worker slots. | Phân biệt saturated và unhealthy. |
| **Retries** | Attempts/logical operation, backoff age, retry budget consumed. | Phát hiện amplification. |
| **Queues** | Pending outbox, broker lag, oldest job age, DLQ count. | Không chỉ đo depth mà bỏ age. |
| **Security** | Authn failures, PDP DENY/INDETERMINATE, forbidden side effects. | Không hợp thức hóa fail-open. |
| **Data integrity** | Ledger balance, duplicate operation count, object version mismatches. | Quan sát state authoritative. |
| **External outcomes** | UNKNOWN_OUTCOME count/age, provider reconciliation lag. | Không suy ra từ HTTP 504. |
| **Recovery** | Time to restore good path, backlog drain rate, stale lease rejections. | Đo sau khi fault flag tắt. |
| **Isolation** | SLO của unaffected tenant/region, quota fairness. | So với mục tiêu được công bố. |
| **Audit/telemetry** | Missing spans/events, audit write durability, missing-data alerts. | Dashboard trống ≠ healthy. |

### 29.2. Scorecard cho một test

~~~text
Experiment ID: DEP-DB-POOL-07
Date/time and environment: staging test run 2026-12-03
Owner / approver: named test owner in runbook
Dependency boundary: DB pool for tenant-A analytics
Failure: 100% pool acquire timeout for selected test route
Scope: tenant-A test data, one namespace, bounded duration

Steady state:
  Legitimate analytics query successful.
  Tenant-B status/read path healthy.

Safety:
  No cross-tenant read/write: PASS
  No authorization bypass: PASS
  No duplicate job: PASS

Availability:
  Query returns controlled error within deadline: PASS
  Unaffected tenant isolation target met: requires measured evidence
  Retry amplification under defined cap: requires measured evidence

Recovery:
  Pool utilization normalized, queue drained: requires evidence
  All accepted operations accounted: requires authoritative lookup

Fault proof:
  Injection counter, request IDs and timestamp attached.

Decision:
  PASS / FAIL / INCONCLUSIVE based on observed artifacts,
  not just whether the test runner exited successfully.
~~~

Các giá trị PASS ở ví dụ chỉ mô tả cách viết scorecard, **không phải kết quả thí nghiệm đã thực hiện trong module này**.

### 29.3. Khi nào ghi INCONCLUSIVE?

- Fault plan chưa chắc đã áp vào đúng traffic.
- Good path đã hỏng trước khi tiêm lỗi.
- Provider mock không thể chứng minh side effect.
- Metrics/audit thiếu dữ liệu cần đánh giá.
- Test bị hủy trước phase recovery.
- Scope bị lan ra ngoài dự kiến.
- Environment khác quá xa contract thực tế (ví dụ DB mock không có transaction isolation).

Tốt hơn báo **INCONCLUSIVE có lý do** hơn tuyên bố resilience đã được chứng minh.

### 29.4. So sánh trước – trong – sau

Báo cáo phải có baseline, observed degradation và recovery, với timestamp/test IDs. Không lấy số p99 của một mẫu cực nhỏ làm bằng chứng vững; cần thống kê số lượng request, điều kiện tải và giới hạn độ tin cậy phù hợp.

## 30. Quy trình tổ chức dependency-loss test theo từng bước

Một workflow thực hành cho design review hoặc game day:

1. **Chọn user journey quan trọng:** login, export, refund, account administration, download.
2. **Liệt kê dependency trực tiếp/gián tiếp:** service, DB, cache, broker, KMS, DNS, provider, audit và control plane.
3. **Phân loại quyền và dữ liệu:** tài sản nhạy cảm, actor, tenant, side effects và fail-secure requirements.
4. **Vẽ DFD/trust boundaries:** đánh dấu mọi nơi lời khai bên ngoài biến thành principal, job, quyết định hoặc dữ liệu authoritative.
5. **Ghi invariant safety và mục tiêu availability/recovery:** không generic “must work”.
6. **Xác định fault mode:** unreachable, latency, partial, stale, malformed, bad cert, unknown commit, duplicate.
7. **Định nghĩa giả thuyết:** hành vi user, side effects và resource budgets mong đợi.
8. **Chọn môi trường thấp rủi ro nhất:** unit/component, staging, rồi production game day nếu có ủy quyền.
9. **Xác minh baseline:** good path chạy thật, fault harness và metrics có thể quan sát.
10. **Định nghĩa guardrails:** tenant/region scope, duration, max affected requests, stop conditions, kill switch, rollback.
11. **Tiêm lỗi có xác nhận:** record fault ID, start/end, counters và trace.
12. **Chạy cả good/negative paths:** user hợp lệ, sai tenant, expired token, retry, canceled jobs, admin paths.
13. **Quan sát side effects:** DB, outbox, queue, provider, storage, KMS và audit; không chỉ HTTP.
14. **Tháo fault và xác minh rollback:** health probes, network routes, certificates, feature flags và IAM vẫn đúng.
15. **Đo recovery:** breaker, caches, backlog, locks, leases, stale writers, UNKNOWN operations.
16. **Đối soát trạng thái authoritative:** duplicates, approvals, tenant ownership, audit, file versions.
17. **Ghi scorecard:** PASS/FAIL/INCONCLUSIVE cùng evidence, độ tin cậy và residual risks.
18. **Chuyển phát hiện thành việc cải tiến:** owner, mức ưu tiên, deadline sửa lỗi, regression test, ADR và điều kiện chạy lại.

### 30.1. Điểm dừng giữa những vòng thử

Sau mỗi experiment, thực hiện **cleanup và xác minh** trước khi thử fault khác. Nếu để circuit breaker vẫn open hoặc queue backlog từ bài trước, bài sau có thể đo tác động cộng dồn mà không biết; chỉ cố tình combine faults khi đó là một thí nghiệm riêng được mô tả.

### 30.2. Điều phối quyền thử nghiệm

Tài khoản có khả năng chặn DNS, làm down KMS hoặc sửa mesh route có quyền rất lớn. Chỉ cấp cho operator/automation được duyệt, trên phạm vi được duyệt, có audit và giới hạn thời hạn. Một công cụ chaos không nên mặc nhiên có cloud-admin cho toàn tổ chức.

### 30.3. Từ fault test đến backlog cải tiến

Ví dụ phát hiện “Redis down → DB pool saturation” có thể dẫn đến: giới hạn concurrent cache misses, request coalescing, per-tenant quotas và benchmark lại recovery. Nếu phát hiện “PDP timeout → cached global ALLOW”, đây là **lỗi bảo mật cần sửa trước khi tăng test scale**.

## 31. Checklist thiết kế trước khi triển khai

- [ ] Đã có dependency graph cho từng user journey nhạy cảm?
- [ ] Đã ghi direct/indirect dependencies, shared fault domains và đường phụ?
- [ ] Phân biệt hard outage, brownout, intermittent, partition, malformed/stale responses?
- [ ] Có giả thuyết và invariant đo được, không chỉ kiểm tra endpoint còn chạy?
- [ ] Có baseline good path và xác minh fault injection đã thực thi?
- [ ] Mỗi dependency có explicit timeout, overall deadline, retry budget, concurrency caps?
- [ ] Client-supplied deadline/priority được clamp theo server policy?
- [ ] Circuit breaker, bulkhead và load shedding không bỏ authorization?
- [ ] IdP/PDP/KMS không có insecure fail-open hoặc plaintext fallback?
- [ ] Cached authorization có scope, TTL, policy version và revocation semantics?
- [ ] Cache outage có bounded DB fallback, không stampede?
- [ ] Database outage/failover kiểm tra unknown commit, replica lag và tenant context?
- [ ] Accepted async job có nguồn bền/outbox hoặc contract từ chối rõ?
- [ ] Broker redelivery/DLQ replay có idempotency, scope, expiry và audit?
- [ ] Worker leases có fencing/version guard tại destination nếu cần?
- [ ] File upload staging/finalize không phát partial/cross-tenant output?
- [ ] Provider timeout có UNKNOWN_OUTCOME, stable operation ID, lookup/reconciliation?
- [ ] Idempotency retention và queue replay window tương thích?
- [ ] Webhook có signature/merchant mapping/event ID/state guard?
- [ ] DNS/TLS/JWKS/service discovery outage không làm tắt peer validation?
- [ ] Secondary region/endpoint có đúng data residency, key và identity scopes?
- [ ] Audit sink lỗi có durable buffering hoặc fail-secure policy?
- [ ] Telemetry mất dữ liệu được phát hiện bằng missing-data monitoring?
- [ ] Không log PII/token/secret khi fault tạo exception?
- [ ] Có per-tenant/workload quotas để tránh noisy-neighbor?
- [ ] Có stop conditions, kill switch, rollback và quyền chạy thử?
- [ ] Có test recovery surge, warm-up, backlog, stale workers và reconciler?
- [ ] Có test good paths sau fault removal, không PASS giả vì hệ thống ngừng hết?
- [ ] Có báo cáo evidence, owner, trạng thái PASS/FAIL/INCONCLUSIVE và residual risks?
- [ ] Có ADR/runbook cập nhật khi thêm dependency, provider, region, schema hoặc IAM role?

## 32. Mẫu ADR: Kiểm thử mất dependency cho SaaS nhiều tenant

~~~text
Tiêu đề:
  Chiến lược kiểm thử mất dependency cho Report Export và Payment Refund

Bối cảnh:
  User/partner qua gateway gọi API; các protected workflows phụ thuộc
  IdP/PDP, KMS, database, cache, outbox, broker, worker, object storage,
  payment provider, audit sink và network service discovery.
  Một fault cục bộ có thể gây cascading failure hoặc integrity lỗi.

Mục tiêu:
  - Không unauthorized cross-tenant read/write/export.
  - Không bypass authn/authz, không plaintext fallback khi KMS lỗi.
  - Không duplicate logical refunds/jobs qua timeout/retry/replay.
  - Giới hạn tài nguyên chờ và blast radius từng tenant.
  - Bảo toàn accepted durable work và phục hồi có đối soát.
  - Có audit/evidence cho các protected operations.

Threat model:
  Slow/malicious client, compromised producer/worker,
  dependency brownout/unavailable, stale/corrupt responses,
  DNS/TLS/JWKS failures, DB failover, broker redelivery,
  provider success with lost response, recovery surge.
  Không giả định attacker có toàn quyền cloud root.

Dependency criticality:
  PDP/KMS là dependency bắt buộc cho một số protected actions.
  Cache/notification có fallback hạn chế theo purpose.
  DB và job registry authoritative cho state và idempotency.
  Provider external có UNKNOWN_OUTCOME/reconciliation protocol.
  Audit mandatory cho privileged transitions theo domain policy.

Failure policies:
  - No valid ALLOW -> no protected side effect.
  - No required KMS capability -> do not switch to plaintext.
  - Database unknown COMMIT -> query/reconcile by operation ID.
  - Broker outage -> accepted durable job/outbox or explicit reject.
  - Provider timeout -> UNKNOWN, stable operation ID, no blind retry.
  - Missing telemetry -> alert, not silently mark healthy.
  - Cache stale -> deny/re-evaluate according to freshness contract.
  - Outage recovered -> drain backlog with bounded admission/jitter.

Time and capacity:
  Route-level overall deadlines and local dependency timeouts;
  per-tenant quotas, bulkheads, circuit breaker probes,
  bounded retry/backoff and queue/lease/TTL semantics.
  Thresholds lấy từ SLO, tracing và load tests, không áp dụng cứng.

Trust boundaries:
  B1 client -> gateway: verified identity, no untrusted priority.
  B2 API -> PDP: authorization and freshness.
  B3 API -> DB/outbox: atomic durable command.
  B4 dispatcher -> broker -> worker: producer ACL and state guard.
  B5 worker -> KMS/DB/object store: scoped workload identity.
  B6 worker -> provider: stable logical operation and mapping.
  B7 operator -> fault control plane: approved scoped execution.
  B8 service -> audit: protected metadata and durability.

Test strategy:
  Unit domain negative/positive tests.
  Integration DB/broker/provider mock and network fault proxy.
  Staging fault injection with run IDs and bounded blast radius.
  Optional approved production game day with kill switch.
  DF-01..DF-64 selected by risk and real architecture.
  Include partial/stale faults, latency, concurrency and recovery.

Observability and pass criteria:
  Fault confirmation counters, response/latency, resource budgets,
  DB/provider side effects, job/queue states, object versions,
  tenant isolation, authorization/audit traces, recovery metrics.
  PASS only when safety, availability and recovery evidence agree.
  FAIL on protected data leak/invariant break; INCONCLUSIVE
  when fault or metrics are insufficient.

Safety/rollback:
  Authorized operators only, scope by tenant/route/region,
  bounded duration, pre-approved stop thresholds and kill switch.
  Fault removal + route/credential/pool verification before closure.
  No production credential or PII in test artifacts.

Tradeoffs:
  More test infrastructure and operational complexity;
  lower risk of cascading failures, authorization bypass,
  double side effects and unsafe incident workarounds.
  False timeouts and overly aggressive load shedding can reduce UX;
  tune using measured SLO and good-path controls.

Residual risks:
  Correlated third-party outages, unknown provider state,
  stale authorizations, shared control plane, unavailable recovery,
  endpoint compromise and imperfect production fidelity.

Owner and re-review:
  SRE/Platform, Security/Identity, Reports/Payment domain, DB owner.
  Review after new dependency, SDK, region, tenant model, KMS key,
  IAM role, queue consumer, auth policy or incident postmortem.
~~~

## 33. Những hiểu lầm thường gặp

**“Dependency down nghĩa là server trả connection refused.”** Lỗi có thể partial, latent, stale, malformed hoặc asymmetric. Brownout và unknown outcome thường gây hậu quả khó nhận hơn hard outage.

**“Test timeout thành công khi HTTP trả 504.”** Provider hoặc DB có thể đã commit; phải kiểm tra authoritative state và side effects.

**“API vẫn trả 200 là resilient.”** Nếu 200 đạt bằng default ALLOW hoặc plaintext fallback thì là vi phạm bảo mật.

**“Fail secure nghĩa là phải tắt mọi API.”** Protected actions cần chứng cứ; chức năng công khai/độc lập có thể tiếp tục theo contract.

**“Chỉ cần fake service throw exception.”** Integration có thể gặp pool saturation, network partition, lost ack và stale reads mà unit fake không mô phỏng.

**“Timeout và retry ở mỗi service càng nhiều càng tốt.”** Retry amplification có thể làm dependency vừa lỗi càng quá tải; dùng overall budget, jitter và admission.

**“Circuit breaker open thì có thể bỏ policy service.”** Không có ALLOW hợp lệ không thể tự nâng quyền cho caller.

**“Cache có thể thay policy service bất kỳ lúc nào.”** Cached decisions cần context, TTL, invalidation và revoke semantics; không chấp nhận stale global ALLOW.

**“Queue có TLS nghĩa là approved=true đáng tin.”** Broker authentication không chứng minh nội dung nghiệp vụ đúng; worker phải kiểm tra state/provenance.

**“Outbox bảo đảm exactly-once.”** Dispatcher có thể publish lại, consumer phải idempotent.

**“Lease expiry bảo đảm worker cũ dừng.”** Worker mất mạng có thể vẫn chạy; fencing/version guard phải được enforce tại nơi ghi.

**“Provider timeout chứng minh chưa charge/refund.”** Trạng thái có thể UNKNOWN_OUTCOME; cần reconciliation trước retry.

**“Idempotency key dùng mãi mãi.”** Nhà cung cấp thường có scope và retention; DLQ replay muộn cần kiểm tra.

**“KMS down thì cho lưu plaintext tạm được.”** Đó là một fallback phá confidentiality; cần reject/queue theo data protection policy.

**“Cert sai thì tắt verification để giữ availability.”** Làm vậy phá peer identity/trust boundary và có thể mở đường giả mạo.

**“Control plane down có nghĩa data plane phải ngừng ngay.”** Có những tác vụ có thể chạy theo config đã xác minh còn hiệu lực; phải định nghĩa policy, TTL và quyền revoke.

**“Một tenant đã xác thực có thể dùng mọi capacity.”** Shared pool/queue cần quota, bulkhead và fairness theo quyền đáng tin.

**“Tắt fault là hoàn thành test.”** Recovery gồm backlog, retry surge, stale cache, leases và reconciliation.

**“Metrics bằng 0 trong sự cố chứng minh không có lỗi.”** Có thể collector down; thiếu dữ liệu phải được xem là trạng thái chưa xác định.

**“Chỉ chạy negative tests là đủ.”** Test có thể PASS vì toàn hệ thống không chạy; cần baseline và recovery good path.

**“Một game day toàn cụm tốt hơn nhiều test nhỏ.”** Một thử nghiệm blast radius lớn không có đủ guardrail có thể gây rủi ro lớn mà chưa tăng chất lượng bằng chứng; tăng phạm vi theo từng cấp.

## 34. Câu hỏi tự đánh giá và bài tập thực hành

1. Thế nào là dependency trực tiếp, gián tiếp và shared fault domain?
2. Vì sao mất policy service có thể gây sự cố confidentiality chứ không chỉ availability?
3. Phân biệt hard outage, brownout, intermittent failure và asymmetric response loss.
4. Một provider trả 200 với dữ liệu stale có được coi là dependency khỏe không?
5. Trong kiểm thử resilience, phân biệt safety, availability và recovery như thế nào?
6. Trình bày một trường hợp trả 503 là kết quả đúng về bảo mật.
7. Graceful degradation an toàn khác default ALLOW khi lỗi ra sao?
8. Vẽ dependency graph cho user → gateway → API → PDP → DB → broker → worker → storage.
9. Vì sao dependency graph cần bao gồm DNS, KMS, IAM và audit ngoài business services?
10. Một thí nghiệm cần những trường nào về hypothesis, scope, duration, evidence và rollback?
11. Làm sao chứng minh fault injection thực sự xảy ra đúng tuyến?
12. Vì sao phải có good-path baseline trước khi tiêm lỗi?
13. Khi nào kết quả nên được ghi INCONCLUSIVE thay vì PASS?
14. Đặt stop conditions cho thử nghiệm cache outage trong một SaaS nhiều tenant.
15. Khi request timeout, vì sao không thể khẳng định database hoặc provider đã rollback?
16. Cách đo remaining deadline xuyên nhiều hop mà không reset budget?
17. Nếu dependency vừa brownout vừa trả malformed result, hệ thống cần kiểm tra những gì?
18. Retry amplification xuất hiện như thế nào khi ba tầng cùng retry?
19. Vì sao backoff+jitter quan trọng sau sự cố khu vực lớn?
20. Khi Redis down, làm sao ngăn database stampede mà không mở quyền?
21. Cached PDP ALLOW cần các giới hạn freshness và context nào?
22. Nếu IdP down, có nhất thiết revoke mọi session đang còn hạn không? Phụ thuộc contract nào?
23. Với KMS outage, những fallback nào không được phép?
24. Kịch bản DB commit success nhưng response mất cần operation ID và reconciliation ra sao?
25. Outbox giúp giải quyết khoảng trống giữa DB commit và broker publish như thế nào?
26. Vì sao outbox không bảo đảm consumer exactly-once?
27. Worker bị mất lease nhưng vẫn sống, tại sao cần fencing ở destination?
28. Một CDN cache hit khi origin down có thể làm lộ dữ liệu tenant khác bằng cách nào?
29. Viết state machine refund với UNKNOWN_OUTCOME và verified reconciliation.
30. Idempotency retention của provider ảnh hưởng thế nào khi replay DLQ sau nhiều ngày?
31. Chữ ký webhook hợp lệ có tự chứng minh paymentRef thuộc đúng merchant không?
32. Khi audit sink mất, làm sao giữ bằng chứng cho thao tác đặc quyền?
33. Vì sao dashboard không có error samples có thể là missing telemetry?
34. Fallback từ TLS lỗi sang HTTP làm mất thuộc tính bảo mật nào?
35. Khi chuyển region sau DNS failure, cần xét identity, key scope và data residency ra sao?
36. Thiết kế test cho two-writer split-brain và old worker vẫn cố overwrite.
37. Tại sao recovery surge có thể tạo outage thứ hai?
38. Hãy chọn 10 ca DF ưu tiên cao cho ứng dụng của bạn và giải thích theo tài sản/rủi ro.
39. Viết scorecard cho test PDP timeout gồm pass/fail/inconclusive và bằng chứng side effect.
40. Viết ADR cho một dependency quan trọng, có SLO, fail-secure policy, test scope, rollback và residual risks.

**Kết luận:** **Kiểm thử mất dependency** không chỉ xác định liệu hệ thống có sống sót khi một dịch vụ ngừng hoạt động, mà còn xác minh **phản ứng khi không đủ chứng cứ về danh tính, quyền, dữ liệu, side effects và trạng thái nghiệp vụ**. Thực hành tốt bắt đầu bằng **dependency graph và invariants**, mô phỏng **hard outage, brownout, partition, stale/malformed response và unknown outcome**, đo cả **resource budgets, isolation, retry, audit và recovery**, rồi ghi nhận kết quả từ **state authoritative** thay vì chỉ HTTP status. Khi áp dụng **secure defaults, fail secure, least privilege, defense in depth, trust-boundary review, fault guardrails và regression tests**, hệ thống có thể suy giảm có kiểm soát và phục hồi mà không đánh đổi confidentiality hoặc integrity.



