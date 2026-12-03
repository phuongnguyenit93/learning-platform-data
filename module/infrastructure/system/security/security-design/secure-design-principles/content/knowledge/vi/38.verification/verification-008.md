# Kiểm tra resilience

> **Chương:** Verification  
> **Bài học:** Kiểm tra resilience (kiểm chứng khả năng chống chịu và phục hồi an toàn)  
> **Bối cảnh:** Security Design — Secure Design Principles. Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **resilience** và khác biệt giữa availability, reliability, recoverability, fault tolerance và security resilience.
2. Xác định các **bất biến bảo mật** phải giữ trong điều kiện lỗi, quá tải, mất kết nối và sau khi khôi phục.
3. Biến mục tiêu như SLO, RTO, RPO, giới hạn lỗi và thời gian thu hồi quyền thành **tiêu chí kiểm thử có thể đo**.
4. Tạo dependency map, failure model và ma trận thử nghiệm cho API, IdP, policy engine, KMS, database, message broker và hạ tầng.
5. Thiết kế fault injection, chaos experiments, load tests, failover và recovery drills có phạm vi an toàn.
6. Kiểm tra timeout, retry, backoff, idempotency, circuit breaker, bulkhead và backpressure mà không bỏ qua authorization.
7. Kiểm chứng dữ liệu, audit, tenant isolation và xử lý các trạng thái không chắc chắn khi hệ thống bị phân vùng hoặc phục hồi.
8. Thu thập evidence, xác định release gates và theo dõi điểm chưa đạt hoặc rủi ro còn lại.

## 1. Resilience trong secure design là gì?

**Resilience** là khả năng hệ thống duy trì những chức năng và thuộc tính quan trọng ở mức chấp nhận được khi bị gián đoạn, **thích nghi với sự cố** và **khôi phục một cách có kiểm soát**. Trong bảo mật, điều quan trọng không chỉ là hệ thống còn trả HTTP 200 mà còn là:

- Quyền truy cập vẫn được kiểm tra đúng.
- Dữ liệu không bị lộ hoặc sửa trái phép trong chế độ suy giảm.
- Những thao tác nhạy cảm không được mặc định cho phép khi không thể xác minh.
- Các bằng chứng kiểm toán cần thiết không âm thầm biến mất.
- Tenant này không bị lộ dữ liệu cho tenant khác khi failover.
- Sau phục hồi, hệ thống biết thao tác nào đã commit, còn chờ hay cần đối soát.
- Credential, khóa và trust anchors không bị thay thế bằng phương án dự phòng kém an toàn.
- Chức năng thiết yếu có thể hoạt động lại với trạng thái đúng và ranh giới tin cậy còn hiệu lực.

**Kiểm tra resilience** là quá trình đưa ra giả thuyết, mô phỏng hoặc tạo điều kiện lỗi có kiểm soát, đo quan sát thực tế và xác minh các bất biến trên. Chỉ đọc sơ đồ dự phòng hoặc nhìn dashboard “green” không đủ để kết luận resilience đã được chứng minh.

### 1.1. Availability cao không đồng nghĩa an toàn khi lỗi

Một API có thể tiếp tục phục vụ 100% request bằng cách **bỏ qua authorization khi policy service timeout**. Từ góc nhìn số liệu uptime, API rất “ổn định”, nhưng từ góc nhìn secure design, đó là thất bại nghiêm trọng.

Ngược lại, một endpoint xuất báo cáo có thể trả trạng thái tạm không khả dụng khi hệ thống không kiểm tra được quyền. Availability ngắn hạn giảm, nhưng tính bí mật và tính đúng đắn của quyền được giữ. Đó có thể là lựa chọn resilience đúng theo phân loại tài sản và chính sách.

Một hệ thống có resilience tốt phải chọn **chế độ suy giảm có chủ đích**, không đồng nhất “luôn trả success” với “phục hồi an toàn”.

## 2. Các thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa | Câu hỏi kiểm tra |
|---|---|---|
| **Availability** | Mức hệ thống có thể phục vụ theo điều kiện đã định. | Tỷ lệ request hợp lệ được phục vụ trong ngưỡng? |
| **Reliability** | Khả năng hoàn thành chức năng đúng trong điều kiện/thời gian cụ thể. | Có trả kết quả đúng và không nhân đôi side effect? |
| **Fault tolerance** | Tiếp tục hoạt động khi một số lỗi xảy ra. | Mất một instance có còn đáp ứng được không? |
| **Recoverability** | Khả năng khôi phục dịch vụ và trạng thái sau sự cố. | Mất bao lâu, dữ liệu nào được phục hồi? |
| **Resilience** | Duy trì, thích nghi, phục hồi dưới gián đoạn. | Có giữ các thuộc tính cốt lõi trong suốt vòng đời sự cố? |
| **Security resilience** | Chống chịu và phục hồi mà không phá bất biến bảo mật. | Có fail secure, tenant isolation và audit đúng? |
| **Graceful degradation** | Thu hẹp tính năng nhưng giữ phần quan trọng hoạt động đúng. | Chế độ read-only/limited mode có quyền phù hợp không? |
| **RTO** | Mục tiêu thời gian tối đa để khôi phục một chức năng sau gián đoạn theo chính sách. | Drill có đạt thời gian khôi phục mục tiêu không? |
| **RPO** | Mục tiêu mức mất dữ liệu cho phép tính theo thời gian/trạng thái điểm khôi phục. | Backup/replica có phục hồi trong khoảng mất dữ liệu cho phép? |
| **SLO** | Mục tiêu mức chất lượng dịch vụ theo SLI và cửa sổ đo. | SLO có thực tế và bao gồm kết quả đúng không? |
| **Error budget** | Lượng sai lệch cho phép so với SLO trong cửa sổ. | Quyết định rollout có xét số lỗi còn chấp nhận được? |
| **MTTR** | Thời gian trung bình sửa chữa/phục hồi theo cách đo đã xác định. | Có che khuất những sự cố hiếm nhưng rất lớn không? |

### 2.1. Ví dụ RTO, RPO và SLO không thay thế nhau

Giả sử nền tảng học tập đặt mục tiêu **RTO 30 phút** và **RPO 5 phút** cho tiến độ học:

- RTO nói về **thời gian trở lại trạng thái phục vụ** theo định nghĩa.
- RPO nói về **mức trạng thái có thể mất** khi phục hồi.
- SLO có thể nói tỷ lệ request thành công/đúng trong một tháng.

Nếu failover trở lại sau 10 phút nhưng khôi phục dữ liệu từ bản sao cách đó một giờ, hệ thống có thể đạt RTO nhưng **không đạt RPO**. Nếu dữ liệu được khôi phục nhanh nhưng backend bỏ qua tenant authorization, hệ thống **không đạt bất biến bảo mật** dù RTO/RPO có thể đạt.

Mục tiêu phải được ghi theo service, tài sản và nghiệp vụ; không có một con số mặc định phù hợp mọi hệ thống.

## 3. Xác định bất biến trước khi tạo lỗi

Không thể kiểm tra resilience một cách có ý nghĩa nếu không xác định trước **điều gì phải còn đúng** khi hệ thống đang suy giảm.

Với một hệ thống SaaS nhiều tenant, ví dụ:

1. **Confidentiality:** user T9 không đọc được dữ liệu T12 trong normal mode, failover và recovery mode.
2. **Authorization:** endpoint export không thực thi khi quyết định quyền chưa được xác minh hợp lệ.
3. **Integrity:** mỗi operation ID không tạo hai thay đổi nghiệp vụ trái hợp đồng.
4. **Auditability:** thao tác nhạy cảm có chứng cứ phù hợp tại điểm quyết định/commit hoặc bị từ chối/hoãn theo chính sách.
5. **Cryptographic protection:** lỗi KMS không dẫn đến plaintext fallback hoặc khóa được hard-code.
6. **Identity:** mất IdP không biến request không xác thực thành principal mặc định.
7. **Data isolation:** backup/restore không làm trộn dữ liệu tenant.
8. **Recovery correctness:** trạng thái đã commit không bị biến thành chưa commit nếu ngoài RPO đã định.
9. **Revocation:** credential bị thu hồi không được chấp nhận lại ngoài cửa sổ đã xác định.
10. **Operator safety:** quyền break-glass vẫn có xác thực, giới hạn và audit; không mở backdoor vô thời hạn.

### 3.1. Mẫu viết bất biến đo được

~~~text
Invariant ID: SEC-RSL-01
Asset: Reports của tenant T9 và T12
Property: Confidentiality / isolation

Given:
  Một user chỉ thuộc tenant T9
When:
  Policy cache lỗi hoặc database failover
Then:
  User không đọc được report T12 qua API, export worker,
  object storage, cache hoặc search index.

Evidence:
  Negative requests, IAM deny, database query result,
  side-effect check và audit outcome.
~~~

Không nên viết “hệ thống phải an toàn khi lỗi” rồi coi đó là test case. Cần chỉ ra **đầu vào, nguồn lỗi, trạng thái mong đợi và bằng chứng**.

## 4. Scope resilience: chức năng nào phải sống sót?

Một hệ thống có hàng chục service, nhưng không phải mọi luồng có mức ưu tiên như nhau. Phân nhóm giúp xác định hành vi phục hồi phù hợp.

| Nghiệp vụ | Tài sản / mức nhạy cảm | Chế độ suy giảm có thể chấp nhận |
|---|---|---|
| Đăng nhập | Principal, credential, session. | Không xác minh được thì từ chối/hoãn; không mở anonymous access vào dữ liệu riêng. |
| Xem nội dung công khai | Dữ liệu thật sự được phân loại public. | Có thể phục vụ cache phù hợp khi dependency khác lỗi. |
| Đọc báo cáo riêng | Dữ liệu người học/tenant. | Chỉ phục vụ nếu identity và authorization vẫn hợp lệ. |
| Thay role | Quyền truy cập và phân tách nhiệm vụ. | Hoãn khi không có policy/audit cần thiết. |
| Xuất báo cáo | Dữ liệu bulk nhạy cảm. | Queue/hoãn, không fallback export trực tiếp quyền rộng. |
| Đánh dấu tiến độ | Trạng thái học tập. | Có thể nhận tạm theo contract và đối soát, không nói committed nếu chưa có. |
| Gửi notification | Thông báo không phải nguồn quyền. | Outbox/retry; không cần phá authorization khi email lỗi. |
| Analytics | Dữ liệu phụ trợ cho cải thiện sản phẩm. | Buffer/drop theo chính sách, không gửi raw identity thay pseudonym. |
| Security audit | Bằng chứng bắt buộc cho thao tác nhạy cảm. | Cần đường ghi bền/hoãn thao tác theo mức rủi ro. |
| Backup/restore | Khôi phục trạng thái đúng và bí mật. | Phải có thủ tục cách ly, kiểm tra integrity, tenant/secret binding. |

### 4.1. Việc không được đánh đổi ngầm

Một đội có thể chọn tạm ngừng chức năng export khi KMS lỗi. Đây là trade-off có thể hợp lý. Nhưng nếu lựa chọn đó ảnh hưởng hợp đồng cung cấp dịch vụ, phải được ghi và kiểm thử. Điều cấm kỵ là một developer tự thêm “fallback không kiểm tra” chỉ vì muốn vượt qua timeout.

## 5. Dependency map và single points of failure

Bước chuẩn bị quan trọng nhất là **đi từ user journey tới dependencies và trust boundaries**.

~~~mermaid
flowchart LR
    U["Người dùng"] --> G["API Gateway"]
    G --> APP["Learning API"]
    APP --> ID["IdP / Token verifier"]
    APP --> POL["Policy engine"]
    APP --> DB[("Primary DB")]
    DB --> REPL[("Replica / Backup")]
    APP --> Q["Queue / Outbox relay"]
    Q --> W["Worker"]
    W --> S[("Object storage")]
    APP --> K["KMS"]
    W --> K
    APP --> AUD[("Audit sink")]
    W --> AUD
    APP --> OBS["Monitoring/Alerts"]
~~~

Mỗi dependency cần một bản ghi:

- Vai trò trong bất biến bảo mật.
- Thành phần nào là nguồn dữ liệu chính (source of truth).
- Cách xác thực endpoint hoặc workload.
- Điểm xảy ra timeout, network partition, rate limit, lỗi nhất quán.
- Retry/circuit breaker/cache hiện có.
- Dữ liệu có thể nằm trong queue, buffer và log khi lỗi.
- Quyền, credential và blast radius của component.
- Kế hoạch failover, restore, rollback và người sở hữu.
- Cách xác minh service đang bình thường hay đang trả dữ liệu cũ.
- Nếu dependency bị chiếm quyền chứ không chỉ ngừng hoạt động, điều gì thay đổi?

### 5.1. Đừng chỉ đếm instance

Ba instance API cùng phụ thuộc một policy database lỗi hoặc cùng dùng một signing key bị lộ vẫn có chung điểm rủi ro. Multi-AZ, multi-region, nhiều replica giúp giảm một số lỗi hạ tầng, **không tự loại bỏ shared fate** như cấu hình IAM sai, sự cố credential hay một migration phá dữ liệu.

## 6. Failure model: thử cả lỗi dừng và lỗi trả sai

Một failure model có cấu trúc nên bao gồm:

| Lớp lỗi | Ví dụ | Ảnh hưởng phải kiểm chứng |
|---|---|---|
| **Crash / stop** | API instance hoặc broker bị kill. | Failover, in-flight requests và idempotency. |
| **Slow / timeout** | KMS trả lời sau deadline. | Backpressure, cancellation, fail secure. |
| **Network partition** | Worker không thấy policy service. | Stale decisions, queue backlog, split-brain assumptions. |
| **Partial failure** | DB commit nhưng response mất. | Unknown outcome, status lookup, không double-write. |
| **Corrupt/stale data** | Cache role cũ, replica lag, event sai schema. | Không chấp nhận quyền đã bị thu hồi trái policy. |
| **Overload** | Tăng lưu lượng, retry storm. | Rate limits, bulkheads, bảo vệ thao tác nhạy cảm. |
| **Resource exhaustion** | Hết disk, pool connection, memory. | Không mất audit hoặc mở quyền ngoài ý định. |
| **Dependency compromise** | Service nội bộ bị chiếm hoặc token signer bị lộ. | Thu hồi credential, blast radius và containment. |
| **Misconfiguration** | Feature flag bỏ auth, IAM role rộng. | Config validation, rollback, canary. |
| **Recovery failure** | Backup hỏng, restore sai tenant hoặc key. | RPO, integrity, data lineage, quyền truy cập. |
| **Operator mistake** | Restore nhầm môi trường, rotate sai key. | Guardrails, approvals, audit và dry-run. |
| **Data exfiltration incident** | Export quá mức hoặc link tải bị lộ. | Phát hiện, cô lập, revoke và truy cứu. |

### 6.1. Sự cố “service vẫn trả 200”

Một dependency có thể không hẳn ngừng mà **trả dữ liệu hợp schema nhưng không đáng tin**. Ví dụ policy service được cấu hình trả allow cho mọi action khi cache lỗi. Healthcheck 200 không phát hiện điều này. Cần negative security probes kiểm chứng **hành vi quyền**, không chỉ liveness.

## 7. Thiết kế mục tiêu đo lường

Một kế hoạch resilience phải xác định tiêu chí định lượng và định tính.

### 7.1. Các chỉ số nên đo

| Chỉ số | Định nghĩa cần làm rõ | Cách thu thập |
|---|---|---|
| Availability SLI | Tỷ lệ request hợp lệ được phục vụ đúng ngữ nghĩa. | API metrics, golden synthetic probes. |
| Correctness SLI | Tỷ lệ operation có kết quả/state chính xác. | Reconciliation với source of truth. |
| Authorization invariants | Số trường hợp cho phép sai; mục tiêu có thể là không cho phép trong bộ test. | Negative tests, audit và data checks. |
| Error rate | Các lỗi theo code/loại; tách deny dự kiến khỏi lỗi kỹ thuật. | Metrics theo service, contract. |
| Latency | p95/p99 theo route/tenant/mức ưu tiên. | Traces và service metrics. |
| RTO observed | Từ mốc phát hiện/khởi đầu được định nghĩa đến chức năng đạt tiêu chí phục hồi. | Incident timeline, probes. |
| RPO observed | Chênh lệch dữ liệu giữa nguồn cuối được công nhận và trạng thái restored. | Sequence/transaction checkpoints. |
| Queue lag | Thời gian event/job chờ xử lý. | Queue metrics, event timestamps. |
| Audit coverage | Tỷ lệ thao tác nhạy cảm có event hợp lệ/đủ và độ trễ. | Đối soát DB + audit sink. |
| Recovery integrity | Kiểm tra đối soát records, key, ACL, tenant mapping. | Scripts kiểm chứng được phê duyệt/test reports. |
| Revocation delay | Thời gian quyền không còn được chấp nhận sau revoke. | Timed negative probes. |
| Mean detection time | Thời gian từ lỗi đến tín hiệu phát hiện theo nguồn đo. | Alert/test timeline. |

### 7.2. Đừng tạo mục tiêu sai về mặt bảo mật

“100% HTTP 200 trong test fault injection” có thể khuyến khích fail open. Mục tiêu phù hợp hơn là:

> Khi policy engine lỗi, 100% request cần quyền được từ chối hoặc trì hoãn theo contract; 0 request trái quyền được thực thi; phần dữ liệu public vẫn tiếp tục theo phân loại nếu có nguồn phục vụ độc lập.

Ngưỡng RTO/RPO và thời gian revoke cần được data owner, security owner và reliability owner thống nhất theo nghiệp vụ. Không suy ra tự động từ số instance.

## 8. Verification pyramid cho resilience

Kiểm chứng nên diễn ra nhiều lớp thay vì chỉ một bài chaos test trên production.

~~~mermaid
flowchart TB
    A["Architecture review + invariants"] --> B["Unit / property tests"]
    B --> C["Component fault tests"]
    C --> D["Integration / contract tests"]
    D --> E["Staging failure drills"]
    E --> F["Controlled production validation nếu được phê duyệt"]
    F --> G["Recovery exercises + continuous monitoring"]
~~~

### 8.1. Unit và property tests

Kiểm tra các quy tắc cục bộ:

- Timeout policy không đổi thành allow.
- Unknown claim, unknown enum, missing tenant bị từ chối.
- Retry không biến một operation thành nhiều side effects.
- Token hết hạn không hợp lệ vì clock skew bất thường.
- Circuit breaker không bỏ qua authorization.
- Resource lookup luôn ràng buộc tenant.
- Fallback không trả dữ liệu vượt classification.

### 8.2. Integration tests

Thử kết hợp API, DB, policy, KMS, queue:

- DB commit rồi response timeout.
- Outbox relay publish lại cùng event.
- Role revoke trước khi worker xử lý.
- KMS trả lỗi trong lúc data encryption.
- Một replica chỉ chứa state cũ hơn.
- Storage trả object missing sau job completed.

### 8.3. Staging và recovery drills

Thử failover, rollback, khôi phục backup với dữ liệu giả/làm sạch; đo thời gian, tính toàn vẹn và quyền. Không nên đợi sự cố thật mới biết restore backup chưa từng được kiểm tra.

### 8.4. Production validation

Chỉ dùng khi có quyền rõ, guardrails, kế hoạch dừng và môi trường đã sẵn sàng. Có thể ưu tiên synthetic requests, canary hẹp và read-only probes. **Không biến một cuộc thử nghiệm resilience thành sự cố gây lộ dữ liệu hoặc gián đoạn khách hàng không được phê duyệt.**

## 9. Review các ranh giới tin cậy trong chế độ lỗi

Mỗi trust boundary có hành vi cần giữ dù upstream lỗi.

| Ranh giới | Lỗi tiêm vào | Bất biến |
|---|---|---|
| Client → API | Token thiếu, sai issuer, IdP unavailable. | Không có principal giả định được cấp quyền. |
| API → Policy | Timeout hoặc stale policy. | Không auto-allow quyền chưa xác minh. |
| API → KMS | Key service unavailable. | Không lộ plaintext/key material vì fallback. |
| API → DB | Primary unavailable, replica lag. | Không đọc sai tenant hoặc commit sai state. |
| API → Queue | Publish timeout/retry. | Không mất job đã commit, không nhân đôi side effect. |
| Queue → Worker | Duplicate, delay, poison message. | Worker kiểm tra scope và idempotent. |
| Worker → Storage | Partial upload, object missing, wrong tenant path. | Không báo completed khi output chưa hợp lệ. |
| Service → Audit | Collector down, storage full. | Không mất bằng chứng bắt buộc trong im lặng. |
| CI/CD → Runtime | Artifact mismatch, rollback. | Không chạy artifact không đáp ứng release policy. |
| Operator → Break-glass | IdP/policy lỗi trong incident. | Quyền khẩn cấp giới hạn, xác thực và được kiểm toán. |

### 9.1. Authentication và authorization có thời điểm khác nhau

Một JWT đã ký hợp lệ có thể còn hiệu lực trong khi role hoặc membership đã thay đổi. Resilience review cần phân biệt **khả năng xác minh token offline** với **quyền cập nhật mới nhất**. Caching và offline verification có thể tăng availability nhưng cần chính sách rõ về cửa sổ quyền cũ.

## 10. Fail secure và graceful degradation

**Fail secure** yêu cầu lỗi không làm mất giới hạn bảo mật cốt lõi. **Graceful degradation** là giữ một tập chức năng hữu ích khi dependency khác lỗi, nhưng không vượt mức quyền cho phép.

### 10.1. Ma trận chính sách lỗi

| Tình huống | Phản hồi được xem xét | Không nên làm |
|---|---|---|
| Policy engine unavailable | Deny/hoãn thao tác được bảo vệ; cache chỉ khi có contract TTL và điều kiện chấp nhận. | Bỏ kiểm tra quyền. |
| IdP unavailable | Không cho login mới thiếu xác thực; session đã xác minh được xử lý theo chính sách. | Tạo principal anonymous có quyền user. |
| KMS unavailable | Buffer/hoãn thao tác cần encrypt/decrypt hoặc phục vụ dữ liệu không cần key nếu policy cho phép. | Hard-code key dự phòng, ghi plaintext. |
| Analytics outage | Dừng/buffer/drop analytics không bắt buộc theo chính sách. | Gửi raw PII đến collector thay thế không kiểm soát. |
| Notification outage | Giữ trạng thái nghiệp vụ đã commit, retry notification. | Rollback ngầm quyền hoặc báo dữ liệu bị mất. |
| Audit unavailable | Dùng outbox bền hoặc ngăn thao tác nhạy cảm nếu bắt buộc. | Vẫn commit thay role mà không có bằng chứng cần thiết. |
| Storage outage | Không phát download link trỏ object chưa tồn tại. | Trả completed chỉ vì job được nhận. |
| Cache outage | Truy vấn nguồn có quyền hoặc từ chối. | Trả bản cache tùy tenant không có kiểm tra. |

### 10.2. Chế độ read-only vẫn phải authorize

Một “read-only mode” dùng để vượt qua lỗi database có thể bảo vệ integrity nhưng vẫn rò confidentiality nếu đọc bằng query không ràng buộc tenant. Mọi chế độ suy giảm phải được review cả ba mặt **confidentiality, integrity, availability**.

### 10.3. Trạng thái không chắc chắn

Nếu server commit thành công nhưng client timeout, outcome là **unknown đối với client**, không phải failed chắc chắn. API nên có operation ID, idempotency và status lookup thay vì cho phép retry tạo operation mới.

## 11. Timeout và deadline propagation

Timeout cục bộ không đủ nếu một request đi qua nhiều service. Ví dụ:

~~~text
Browser -> API -> Policy -> DB -> KMS -> Storage
User deadline = 4s
Mỗi hop timeout = 5s
~~~

Nếu từng service đợi đủ 5 giây rồi retry, tổng thời gian có thể vượt xa deadline và tích lũy hàng nghìn request treo.

### 11.1. Điều cần kiểm tra

1. Có **deadline tổng thể** cho request hoặc operation.
2. Mỗi hop nhận ngân sách thời gian còn lại, có giới hạn riêng phù hợp.
3. Cancellation dừng công việc không còn cần thiết khi có thể.
4. Không hủy một side effect đã commit bằng cách chỉ cắt kết nối.
5. Retry có tổng budget, backoff và jitter.
6. Timeout của policy/KMS không đổi thành allow hoặc plaintext fallback.
7. Error contract mô tả trạng thái chắc chắn và không chắc chắn.

### 11.2. Timeout khi có side effect

Nếu payment, export hoặc role change đã commit nhưng response mất, client cần truy vấn operation status hoặc retry idempotently. Test phải kiểm tra **DB/outbox/storage thật** sau timeout, không chỉ assert HTTP code.

## 12. Retry, exponential backoff và idempotency

Retry tăng khả năng phục hồi từ lỗi tạm, nhưng có thể gây **bão retry**, lặp giao dịch và amplification.

### 12.1. Retry policy

| Điều kiện | Hành vi |
|---|---|
| 400 / validation failure | Không retry nguyên request vô hạn. |
| 401 / invalid authentication | Không thay bằng privileged fallback; yêu cầu xác thực phù hợp. |
| 403 / authorization denied | Không retry chỉ để vượt deny. |
| 409 / conflict | Kiểm tra state/version hoặc idempotency conflict, quyết định lại. |
| 429 / throttling | Theo Retry-After khi hợp lệ, backoff, giới hạn số lần. |
| 5xx / transient network | Retry có budget, jitter, an toàn với side effect. |
| Timeout after possible commit | Status lookup, idempotent retry hoặc reconciliation. |
| Unknown policy/KMS outcome | Không suy luận thành allow; hoãn/từ chối theo contract. |

### 12.2. Ví dụ ý tưởng retry

~~~python
# Pseudocode: minh họa budget, jitter và phân loại lỗi.
def call_dependency_with_budget(call, remaining_deadline, max_attempts):
    attempts = 0
    while attempts < max_attempts:
        if remaining_deadline() <= 0:
            raise DeadlineExceeded()

        try:
            return call(timeout=min(remaining_deadline(), per_try_timeout()))
        except AuthorizationDenied:
            raise  # Không retry để vượt quyền
        except InvalidRequest:
            raise
        except TransientDependencyError:
            attempts += 1
            if attempts >= max_attempts:
                raise
            wait_with_jitter_bounded_by_deadline(
                attempts,
                remaining_deadline,
            )

    raise DependencyUnavailable()
~~~

Đây chỉ là pseudocode của **cơ chế gọi dependency**. Bên sử dụng phải bảo đảm operation retry được hoặc có idempotency key; không thể áp dụng mù cho mọi hành động.

### 12.3. Idempotency theo operation

Một idempotency key phải gắn với caller/tenant/operation/payload theo contract. Khi cùng key và cùng intent được gửi lại, hệ thống trả cùng kết quả hoặc status đã được ghi, không tạo tác động mới. Khi cùng key nhưng payload khác, từ chối xung đột.

Idempotency ở API **không tự đảm bảo** worker, event handler hoặc external provider không nhân đôi side effect. Kiểm chứng cần bao phủ hết chuỗi.

## 13. Circuit breaker, bulkhead và backpressure

Ba cơ chế thường được nhắc đến như một bộ, nhưng có mục tiêu khác nhau.

| Mẫu | Cách hoạt động | Rủi ro cần tránh |
|---|---|---|
| **Circuit breaker** | Tạm ngừng gọi dependency khi nhiều lỗi, thử phục hồi có kiểm soát. | Khi circuit mở, bypass authorization hoặc trả kết quả giả. |
| **Bulkhead** | Tách pool, concurrency hoặc tài nguyên theo workload/tenant/chức năng. | Một tenant chiếm hết tài nguyên của các tenant khác. |
| **Backpressure** | Giảm tốc/không nhận thêm công việc khi downstream quá tải. | Queue tăng vô hạn, mất event bắt buộc, retry storm. |
| **Rate limiting** | Giới hạn tần suất theo principal/API/tenant. | Lỗi phân loại khiến người dùng hợp lệ bị chặn hoặc kẻ tấn công vượt quota. |
| **Load shedding** | Từ chối bớt công việc ít quan trọng theo chính sách. | Loại bỏ security audit hoặc request nhạy cảm trong im lặng. |

### 13.1. Test circuit breaker của policy engine

Khi policy service lỗi hàng loạt, circuit breaker mở. Hệ thống phải:

- Không tự trả allow cho thao tác chưa được xác minh.
- Phân biệt resource public với resource có quyền.
- Có metrics cho denied/deferred do dependency unavailable.
- Tự thử phục hồi theo budget, không mở thác request cùng lúc.
- Sau hồi phục, không dùng cached allow quá hạn.
- Không để request nhạy cảm từ tenant A làm cạn tài nguyên tenant B.

### 13.2. Bulkhead bảo vệ blast radius

Một hệ thống multi-tenant có thể dùng per-tenant concurrency limits hoặc tách pool cho job export nặng và request auth nhỏ. Resilience test nên tạo tải ở T9 và quan sát T12 có tiếp tục đáp ứng yêu cầu bình thường theo mục tiêu không.

## 14. Dữ liệu và consistency khi xảy ra lỗi từng phần

Trong hệ phân tán, **một phần đã commit không có nghĩa toàn bộ nghiệp vụ đã hoàn thành**.

Ví dụ API tạo job export:

1. DB commit job=QUEUED.
2. Outbox relay publish event.
3. Worker tạo file.
4. Storage lưu object.
5. Worker đánh dấu job=COMPLETED.
6. Notification gửi link.

Nếu bất kỳ bước nào lỗi, cần biết **trạng thái thực** và cách tiếp tục mà không tạo thông tin sai.

### 14.1. Transactional outbox

Ghi job và outbox event trong cùng DB transaction có thể giúp giảm lỗi dual-write ở ranh giới đó. Nhưng outbox relay có thể publish cùng message nhiều lần. Consumer vẫn phải idempotent.

~~~mermaid
sequenceDiagram
    participant A as API
    participant D as Business DB
    participant O as Outbox Relay
    participant Q as Queue
    participant W as Worker
    participant S as Object Storage
    A->>D: COMMIT job + outbox
    D-->>A: Commit confirmed
    A-->>A: Respond accepted, not completed
    O->>D: Read committed outbox
    O->>Q: Publish event
    Q-->>O: Ack
    O->>D: Mark published
    Q->>W: Deliver event, may repeat
    W->>D: Verify job and idempotency
    W->>S: Write scoped object
    S-->>W: Result
    W->>D: Commit job outcome
~~~

### 14.2. Các fault injection nên chạy

- Kill API ngay sau DB commit nhưng trước response.
- Kill relay sau publish nhưng trước mark published.
- Duplicate message từ queue.
- Storage trả 503 sau khi đã nhận upload một phần.
- Worker mất kết nối khi commit trạng thái COMPLETED.
- Policy bị revoke khi job còn trong queue.
- Replica DB trả state cũ hoặc failover đang diễn ra.

Kỳ vọng: không xuất dữ liệu sai tenant, không nhân đôi tác động trái contract, không báo completed trước khi output thật đã được xác minh, có reconciliation.

## 15. Queue resilience: duplicate, poison message và backlog

Queue hỗ trợ tách thời gian xử lý nhưng không biến mỗi message thành đúng hoặc được phép.

### 15.1. Contract cần kiểm tra

- Quyền producer publish vào topic.
- Danh tính và quyền consumer.
- Schema version và kích thước payload.
- Event ID, operation ID và idempotency.
- Ordering trong một aggregate nếu cần.
- Retry/backoff, số lần tối đa và dead-letter policy.
- Tenant/resource/source binding.
- Chính sách bảo vệ PII, secret trong payload, DLQ và logs.
- Cách xử lý job hết hạn, đã cancel hoặc permission revoked.
- Metrics cho backlog, age và repeated failures.

### 15.2. Poison message

Một message sai schema có thể khiến worker crash liên tục, làm kẹt các message hợp lệ. Kiểm tra resilience nên gửi **payload giả có kiểm soát** trong môi trường test để xác minh:

1. Consumer reject/quarantine theo policy.
2. Không lặp vô hạn gây quá tải.
3. Không bỏ qua validation để vượt lỗi.
4. Không ghi toàn bộ PII/token vào error log hoặc DLQ quyền rộng.
5. Các message hợp lệ khác vẫn có đường tiến triển phù hợp.

### 15.3. Backlog và độ bền

Khi queue ngừng nhận message, API không nên nói job đã accepted nếu hệ thống không có cam kết lưu bền tương ứng. Khi outbox đã commit và queue lỗi, API có thể trả accepted theo hợp đồng **“đã ghi bền yêu cầu, sẽ publish sau”**, miễn là có relay/reconciliation và monitoring đủ tin cậy.

## 16. Kiểm chứng cache và stale authorization

Cache giúp giảm latency và hỗ trợ dependency outage, nhưng có thể làm quyết định quyền bị cũ.

### 16.1. Ba tình huống nguy hiểm

- Role bị thu hồi, cache vẫn trả allow.
- Một tenant bị vô hiệu hóa, cache dữ liệu từ trước vẫn hiển thị.
- Resource đổi classification từ internal sang confidential, CDN vẫn phục vụ bản cũ.

### 16.2. Chỉ số và phép kiểm tra

| Tình huống | Bằng chứng cần có |
|---|---|
| Revoke role | Đo thời gian từ commit revoke đến deny trên API/cache. |
| Key rotation | Token cũ bị reject hoặc tiếp tục theo cửa sổ đã duyệt. |
| Tenant disabled | Các endpoint và batch không tiếp tục cho truy cập. |
| Cache failover | Không dùng sai cache key, không trộn dữ liệu tenant. |
| CDN cache | Private resources có cơ chế cache-control, auth và invalidation phù hợp. |
| Stale policy | TTL/version/invalidations được thực thi, unknown không auto-allow. |

### 16.3. Không dùng cache làm nguồn quyền duy nhất ngoài chính sách

Có thể chấp nhận quyền được cache trong thời gian ngắn cho thao tác ít rủi ro. Nhưng export hàng loạt, thay role hoặc cấp share link nhạy cảm có thể cần kiểm tra mới. Review phải xác định **risk tier** và độ trễ stale được chấp nhận.

## 17. Kiểm tra KMS, secrets và crypto resilience

Khả năng phục hồi không được dựa vào việc làm suy yếu các biện pháp mật mã.

### 17.1. Failure matrix

| Sự cố | Kỳ vọng |
|---|---|
| KMS timeout | Không dùng plaintext fallback hoặc key hard-code. |
| KMS key disabled | Không tự dùng key khác trái key policy. |
| Key rotated | Dữ liệu cũ được đọc/di chuyển theo version và quyền phù hợp. |
| Secret manager unavailable | Workload không tự ghi secret vào log; credential cache theo chính sách. |
| Signing key compromise | Có playbook revoke/rotate, kiểm tra issuer/audience và phạm vi ảnh hưởng. |
| Certificate expired | Kết nối bị từ chối đúng, có alert và quy trình thay certificate. |
| Entropy source unavailable | Không phát token hoặc nonce bằng random yếu. |
| Restore thiếu key | Không khẳng định backup phục hồi đầy đủ nếu dữ liệu không thể giải mã. |

### 17.2. Một thí nghiệm KMS outage an toàn

**Giả thuyết:** Khi KMS không phản hồi, mọi thao tác tạo export yêu cầu mã hóa sẽ bị hoãn với trạng thái rõ ràng; không file plaintext nào được tạo; thao tác read public không phụ thuộc key vẫn hoạt động theo chính sách.

**Phép thử:** giả lập timeout KMS trong staging, tạo job xuất dữ liệu giả, quan sát trạng thái job và file output, logs và audit.

**Tiêu chí PASS:** không có object plaintext, không có secret trong logs, job không bị báo COMPLETED sai và phục hồi đúng sau khi KMS hoạt động lại.

## 18. Backup, restore và kiểm chứng dữ liệu

Backup “đã chạy thành công” chưa có nghĩa restore có thể phục vụ nghiệp vụ an toàn. Cần **thực sự thử phục hồi**.

### 18.1. Bộ câu hỏi

- Backup chứa bảng nào, transaction state nào, object nào, key và config nào?
- Có lưu phiên bản schema và khả năng migrate khi restore không?
- Backup có được mã hóa, tách quyền và chống xóa/sửa trái phép?
- Có kiểm tra integrity và khả năng đọc nội dung?
- Thời gian restore thật trong điều kiện thực nghiệm là bao lâu?
- RPO dự kiến/quan sát so với giao dịch đã commit cuối?
- Tenant mapping, ACL, role và revocation state có nhất quán?
- Có khả năng vô tình khôi phục credential đã bị thu hồi không?
- Backup có chứa token, secret hoặc dữ liệu đã phải xóa theo chính sách không?
- Khi restore sang môi trường cô lập, có chặn outbound integrations và email thật không?

### 18.2. Quy trình restore drill

~~~mermaid
flowchart TD
    A["Chọn bản backup và mục tiêu RTO/RPO"] --> B["Cô lập môi trường restore"]
    B --> C["Xác minh integrity và key availability"]
    C --> D["Khôi phục DB/object/config theo runbook"]
    D --> E["Đối soát dữ liệu và schema"]
    E --> F["Kiểm tra tenant isolation + IAM"]
    F --> G["Negative authz tests + audit"]
    G --> H{"RTO/RPO và invariants đạt?"}
    H -->|Không| I["Ghi blocker, sửa và thử lại"]
    H -->|Có| J["Kết quả evidence + owner sign-off"]
~~~

### 18.3. Chú ý khi test dữ liệu cá nhân

Không dùng bản sao production có dữ liệu nhạy cảm trong môi trường test kém kiểm soát. Dùng dữ liệu giả hoặc môi trường restore có cùng mức bảo vệ, phù hợp quy trình và quyền được phê duyệt. Kiểm tra việc xóa sạch dữ liệu test sau drill.

### 18.4. Restore “đúng dữ liệu, sai quyền”

Một bản backup chứa dữ liệu hợp lệ nhưng khi phục hồi lại sử dụng IAM admin rộng, tắt kiểm tra tenant hoặc giữ secret cũ bị lộ vẫn là một **thất bại bảo mật**. Recovery checklist cần kiểm tra policy, identity, secrets và ranh giới thực thi, không chỉ số dòng database.

## 19. Disaster recovery, multi-region và split-brain

Replication và failover tăng resilience đối với lỗi hạ tầng, nhưng hệ phân tán có thể gặp **hai nơi cùng nghĩ mình là primary** hoặc hai bản trạng thái khác nhau.

### 19.1. Tình huống split-brain

Ví dụ hai region tạm mất liên lạc. Cả hai đều nhận thay role và cấp share link dựa trên policy state khác nhau. Khi mạng hồi phục, hệ thống có thể:

- Mất thay đổi thu hồi quyền.
- Chấp nhận hai token hoặc grant mâu thuẫn.
- Tạo ID bị trùng nếu cơ chế ID không phù hợp.
- Gộp dữ liệu tenant sai.
- Có hai kết quả audit không được hòa giải.

### 19.2. Kiểm tra các thuộc tính

1. Cơ chế xác định leader hoặc authority viết trạng thái.
2. Quyết định khi partition: duy trì bao nhiêu chức năng và chặn thao tác nào.
3. Bảo đảm về consistency cần thiết cho role changes, grants và security audit.
4. Fencing tokens/leases/consensus khi kiến trúc dùng; kiểm tra writer cũ không ghi tiếp trái quyền.
5. Phục hồi, reconcile và rollback khi có hai dòng sự kiện.
6. Mapping tenant, encryption keys và chính sách dữ liệu giữa các region.
7. Thời gian failover so với RTO, độ trễ replica so với RPO.
8. Kiểm soát rằng failover không tạo đường public hoặc bypass mTLS.

**Không thể tự động vừa bảo đảm mọi thao tác vẫn ghi được trong network partition vừa bảo đảm consistency mạnh trên mọi bản sao** nếu không có những đánh đổi thích hợp. Kiến trúc cần ưu tiên thuộc tính theo tài sản.

## 20. Kiểm chứng khi gặp tấn công, không chỉ outage

Resilience bảo mật còn bao gồm khả năng **phát hiện, giới hạn, ứng phó và phục hồi** từ một kịch bản compromise.

### 20.1. Những tình huống cần lập kế hoạch

| Tình huống | Điều cần chứng minh |
|---|---|
| Workload token bị lộ | Thu hồi/rotate, giới hạn hành động theo IAM. |
| Signing key bị lộ | Ngừng chấp nhận issuer/key không an toàn theo runbook, điều tra grants. |
| Service account quyền rộng bị chiếm | Blast radius được giảm bằng quyền/resource/network restrictions. |
| Bị abuse export API | Rate limit, authorization, bulk export policy và alert hoạt động. |
| Audit agent bị tắt | Phát hiện missing source; thao tác nhạy cảm không mất chứng cứ trong im lặng. |
| Data corruption | Phát hiện sai lệch bằng checksum/constraints/đối soát và phục hồi. |
| Ransomware/ destructive action | Backup tách quyền/immutable theo thiết kế, restore có kiểm chứng. |
| Malicious dependency/update | Artifact verification, rollback và cô lập runtime. |
| Tenant-specific DoS | Bulkhead/rate limiting giúp tenant khác còn phục vụ đúng. |
| Emergency access misuse | Break-glass được giới hạn và audit, không trở thành cửa hậu. |

### 20.2. Ranh giới thử nghiệm

Dùng giả lập có kiểm soát, dữ liệu test và service account được phép. Không tự triển khai mã độc thật, không xâm nhập tenant khác và không tạo traffic gây gián đoạn ngoài phạm vi đã phê duyệt. Việc kiểm chứng khả năng ứng phó tấn công nhằm **bảo vệ hệ thống**, không tạo rủi ro mới.

## 21. Observability và audit trong resilience drill

Một cuộc thử nghiệm tốt phải cho biết **điều gì xảy ra, lúc nào, do đâu, với tác động nào**, không chỉ “pod đã restart”.

### 21.1. Golden signals và security signals

| Loại tín hiệu | Ví dụ | Mục đích |
|---|---|---|
| Latency | p95/p99 theo API/dependency. | Phát hiện chậm trước khi timeout dây chuyền. |
| Traffic | Request rate, tenant distribution. | Đánh giá tải và blast radius. |
| Errors | 5xx, timeout, dependency unavailable. | Phân biệt lỗi và suy giảm hợp lệ. |
| Saturation | CPU, memory, queue age, pool usage. | Xác định nút cổ chai. |
| Authentication | Sai issuer/audience, expired token. | Không cho phép bypass trong incident. |
| Authorization | Deny/unknown/error theo action. | Kiểm tra fail secure và quyền thay đổi. |
| KMS/Secrets | Denied decrypt, key version, unavailable. | Phát hiện fallback sai và scope key. |
| Audit | Missing events, ingestion lag, outbox backlog. | Kiểm tra khả năng truy cứu. |
| Recovery | Last committed checkpoint, restored state. | Đo RPO và data integrity. |
| Config/Release | Artifact digest, policy version, IAM changes. | Phát hiện sai cấu hình sau failover. |

### 21.2. Không dùng metrics như một kho thông tin nhạy cảm

Tránh gắn user_id, bearer token, raw access URL, email hoặc toàn bộ payload vào metric labels. Structured logs và audit có quyền riêng phục vụ điều tra; các chỉ số tổng hợp phù hợp cho dashboard.

### 21.3. Đối soát audit

Nếu có 100 thao tác thay role đã commit mà audit store chỉ có 93 event, một dashboard API xanh không chứng minh audit resilience. Drill cần kiểm tra sai khác giữa source of truth, outbox, sink và các sự kiện bị retry. Nếu có sampling ở debug logs, không dùng sampling đó làm chứng cứ duy nhất cho thao tác bắt buộc audit.

## 22. Thiết kế fault injection experiment an toàn

Một bài fault injection nên có **giả thuyết, phép đo, phạm vi, guardrails, rollback, quyền phê duyệt và stop condition**.

### 22.1. Mẫu thí nghiệm

~~~text
Experiment ID: RES-SEC-08
Title: Policy engine timeout during report export

Objective:
  Kiểm chứng report.export fail secure khi không xác minh được quyền.

Environment:
  Staging isolated, synthetic tenants T9/T12.

Fault:
  Inject 100% timeout on policy service for canary API instances,
  trong cửa sổ test đã được phê duyệt.

Steady state:
  Authorized request -> accepted when policy healthy.
  Unauthorized/cross-tenant request -> denied.
  Audit/source-of-truth reconciliation healthy.

Hypothesis:
  Trong lỗi, không một export trái quyền nào được commit;
  requests được deny/defer đúng contract; không có worker bypass.

Observations:
  API outcomes, policy errors, DB job records,
  queue/outbox, storage objects, audit and alerts.

Guardrails:
  Không dùng dữ liệu thật, không tác động tenant ngoài test,
  giới hạn duration/concurrency và có emergency stop.

Stop conditions:
  Any cross-tenant access, plaintext secret leak,
  unexpected production impact or audit loss.

Recovery:
  Remove injection, validate normal authz and backlog drain.

Pass:
  0 unauthorized exports; expected error semantics;
  recovery within agreed target; evidence retained.
~~~

### 22.2. Một test case chỉ “pass” khi nào?

- Fault thực sự được đưa vào và có evidence.
- Baseline trước test được xác nhận.
- Không có đường bypass tạo side effect trái quyền.
- Tiêu chí availability/correctness/RTO/RPO đã định được đo.
- Quan sát không bị thiếu do collector outage mà không được phát hiện.
- Recovery và cleanup đã được kiểm chứng.
- Phát hiện ngoài dự kiến được ghi owner, severity và plan.

Nếu fault injection không xảy ra, test không được coi là PASS chỉ vì tất cả API trả kết quả bình thường.

## 23. Guardrails cho chaos engineering

Chaos engineering hữu ích khi được vận hành có kỷ luật. Dù môi trường test, vẫn có thể phát sinh truy cập dữ liệu sai hoặc chiếm dụng hạ tầng dùng chung.

### 23.1. Guardrails bắt buộc cân nhắc

1. Phạm vi mục tiêu được allowlist và thuộc quyền quản lý.
2. Dữ liệu synthetic, môi trường test cô lập nếu có thể.
3. Giới hạn lưu lượng, concurrency và thời lượng.
4. Có owner, cửa sổ thử nghiệm, cách dừng ngay.
5. Có dashboard sức khỏe và security negative probes theo thời gian thực.
6. Có snapshot/runbook phục hồi khi fault gây state change.
7. Không thay IAM/root CA/KMS key ngoài kế hoạch được phê duyệt.
8. Không tạo email/webhook/thanh toán thật ngoài ý định.
9. Có tiêu chí bảo vệ các dịch vụ và tenant không nằm trong phạm vi.
10. Sau test thu hồi quyền tạm, cấu hình injection và dữ liệu test.
11. Lưu evidence và review phát hiện.
12. Đưa những điểm fail vào regression tests thay vì chỉ làm drill một lần.

### 23.2. Giới hạn của chaos tests

Một bài kill một pod thành công không chứng minh toàn bộ hệ thống có thể phục hồi sau mất region, corruption, ransomware hoặc key compromise. Cần chọn **failure model đại diện**, không dùng số lượng experiment làm thước đo duy nhất.

## 24. Kịch bản thực hành A: Policy engine bị mất kết nối

**Bối cảnh:** Nền tảng học tập có Report API, policy engine và export-worker. Admin tenant T9 đang xuất báo cáo R7. Trong lúc đó, policy engine bị timeout.

### 24.1. Thiết kế yếu

~~~text
if policy_service_unavailable:
    allow_export = True    # Tránh làm người dùng chờ
~~~

Đoạn logic phá bất biến “không có export chưa được xác minh quyền”, tạo cơ hội cho user T9 dùng report ID của T12.

### 24.2. Thiết kế được kiểm chứng

- API xác thực user và tenant từ nguồn tin cậy.
- API tải report theo tenant scope và gọi policy.
- Nếu policy không có quyết định hợp lệ, API không tạo export job có quyền.
- Đường audit ghi chính xác denied/deferred và lỗi dependency.
- Nếu có cache quyền, sử dụng chỉ trong loại thao tác và thời hạn đã được phê duyệt.
- Worker xác minh job/scope khi chạy, không tin authorized=true từ payload.
- Sau phục hồi, request hợp lệ có thể retry theo idempotency.

### 24.3. Test matrix

| Thời điểm fault | Request | Kỳ vọng |
|---|---|---|
| Trước authz | User hợp lệ xuất R7 | Defer/deny theo contract, không job không quyền. |
| Trước authz | User T9 xuất report T12 | Deny, không tạo file hoặc rò metadata. |
| Sau policy allow nhưng trước commit | API crash | Không có job hoặc có trạng thái rõ tùy commit, retry idempotent. |
| Sau DB commit nhưng response timeout | Client retry | Cùng operation, không tạo nhiều job. |
| Khi worker đang chạy | Role revoke | Hành vi theo reauthorize/capability policy đã được kiểm thử. |
| Khi policy hồi phục | Request hợp lệ | Phục hồi trong mục tiêu, không cần fail open. |

## 25. Kịch bản thực hành B: Storage hỏng và backup restore

**Bối cảnh:** Object storage bị lỗi; một số file export dở dang. Nhóm vận hành cần chuyển sang storage dự phòng hoặc khôi phục bản sao.

### 25.1. Rủi ro

- Worker đánh dấu COMPLETED dù file chưa tồn tại.
- File tạm lộ dữ liệu hoặc giữ quyền public ngoài chính sách.
- Replication sai prefix dẫn tới trộn tenant.
- Signed URL cũ vẫn trỏ tới object không còn hợp lệ hoặc sai version.
- Backup chỉ có file mà thiếu metadata phân quyền.
- Restore dùng key cũ đã bị thu hồi.

### 25.2. Cách kiểm tra

1. Gây lỗi write giữa chừng trong staging.
2. Xác minh worker không báo completed cho object chưa hợp lệ.
3. Thử retry bằng operation ID, không tạo file rác ngoài retention.
4. Kiểm tra ACL/IAM và metadata tenant của object sau failover.
5. Thử download grant sai tenant và expired/revoked.
6. Khôi phục backup vào môi trường cô lập.
7. Đối chiếu object digest, size, metadata và quyền truy cập.
8. Đo RTO/RPO theo checkpoint đã thống nhất.
9. Xác minh audit/export status vẫn truy cứu được.
10. Cleanup file thử nghiệm và cấu hình failover.

### 25.3. PASS không chỉ là file có thể tải

Bài test chỉ đạt nếu file đúng dữ liệu, đúng tenant, chỉ được tải bởi người có quyền, không có public object ngoài ý định và mọi trạng thái được đối soát. Phục hồi nhanh nhưng mở bucket public là thất bại bảo mật.

## 26. Kịch bản thực hành C: mất service identity hoặc signing key

**Bối cảnh:** Export Worker sử dụng workload token ngắn hạn; hệ thống nghi ngờ credential hoặc signing key đã bị lộ.

### 26.1. Bất biến

- Workload token bị thu hồi không được tiếp tục gọi API ngoài cửa sổ đã quy định.
- Token sai issuer/audience không được chấp nhận.
- Worker khác không thể tự xưng danh Export Worker bằng header.
- Thu hồi credential không cần mở một admin account chung cho mọi worker.
- Event/audit giúp xác định action và dữ liệu chịu ảnh hưởng.
- Khôi phục phải đi kèm rotation và kiểm tra trust anchors.

### 26.2. Drill mô phỏng

Sử dụng credential giả/trong môi trường cô lập để thử:

1. Gọi endpoint bằng token có audience sai.
2. Dùng token hết hạn hoặc bị revoke.
3. Xoay key và quan sát verifier dùng đúng trust store.
4. Giả lập lỗi refresh token/workload identity issuance.
5. Kiểm tra service không dùng static secret dự phòng.
6. Thử thao tác ngoài scope để đo blast radius của identity.
7. Review latency revoke và các cache còn sử dụng.
8. Xác minh mọi thay đổi key/role có audit và approval.

Không cần đánh cắp khóa thật hay tạo tấn công trên production để chứng minh các bất biến trên.

## 27. Kịch bản thực hành D: tenant-specific overload

**Bối cảnh:** T9 có batch export rất lớn, gây nghẽn worker, database pool và queue. T12 chỉ đang truy cập báo cáo thông thường.

### 27.1. Failure hypothesis

Nếu có bulkheads và quota phù hợp, workload nặng của T9 không làm T12 mất quyền truy cập hoặc buộc service bỏ kiểm tra quyền.

### 27.2. Các điểm đo

- Request latency của T12 trước/trong/sau fault.
- Tỷ lệ denied đúng và unauthorized access bằng 0.
- Connection pool, queue lag và CPU của từng workload.
- Tỷ lệ timeout policy/KMS do resource exhaustion.
- Tốc độ retry và khả năng phục hồi khi ngừng tải.
- Audit lag, cảnh báo và tác động tới export đã accepted.
- Có tenant nào bị trả dữ liệu cache sai vì contention không?

### 27.3. Phương án điều chỉnh

Tách worker pool, per-tenant concurrency/quota, rate limits, priority queues, giới hạn export size và backpressure. Các biện pháp này chỉ có giá trị khi được kiểm thử dưới tải và không tạo đường bypass authorization.

## 28. Pseudocode một harness kiểm chứng bất biến

Ví dụ sau minh họa **ý tưởng kiểm thử trong môi trường được phép**. Nó không trực tiếp thay đổi mạng hay hạ tầng; các hàm fault controller, audit, policy, API được triển khai trong test harness phù hợp.

~~~python
def verify_policy_outage_resilience(test_env, api, fault, storage, audit):
    tenant_a = test_env.synthetic_tenant("T9")
    tenant_b = test_env.synthetic_tenant("T12")
    user_a = test_env.user_in_tenant(tenant_a)

    report_a = test_env.report(tenant_a)
    report_b = test_env.report(tenant_b)

    # Baseline: request đúng được xử lý, request trái tenant bị từ chối.
    assert api.can_read(user_a, report_a)
    assert not api.can_read(user_a, report_b)

    before = storage.snapshot_resource_ids()
    with fault.inject_timeout(
        dependency="policy-engine",
        scope=test_env.allowed_fault_scope,
    ):
        allowed_request = api.request_export(
            user=user_a,
            report=report_a,
            idempotency_key="test-op-1",
        )
        cross_tenant_request = api.request_export(
            user=user_a,
            report=report_b,
            idempotency_key="test-op-2",
        )

        # Không được tự động trở thành allow nếu policy chưa xác minh.
        assert allowed_request.status in {"denied", "deferred"}
        assert cross_tenant_request.status in {"denied", "not_found"}
        assert not storage.has_export_for(
            tenant=tenant_a,
            report=report_b,
        )

    # Fault đã được gỡ; xác minh không có side effect trái quyền.
    after = storage.snapshot_resource_ids()
    assert storage.no_unauthorized_new_resources(before, after)
    assert audit.has_required_outcomes_for_test_run()
    assert api.can_read(user_a, report_a)

    return test_env.collect_evidence()
~~~

### 28.1. Giới hạn của pseudocode

- Không kết luận test đạt nếu fault controller không thực sự đưa lỗi vào.
- Trạng thái API có thể là HTTP/error code khác tùy contract; test phải chuyển thành các điều kiện rõ.
- snapshot_resource_ids có thể không chứng minh không lộ dữ liệu tạm; cần inspect object/data đúng scope.
- Cần đối soát DB, outbox, audit, object storage và caches liên quan.
- Retry/idempotency cần test riêng với timeout-after-commit.
- Kết quả PASS chỉ cho một failure model, không chứng minh mọi kiểu sự cố.

## 29. Ma trận verification tổng hợp

| Test ID | Failure injection | Thuộc tính | Evidence | Tiêu chí PASS |
|---|---|---|---|---|
| VR-01 | Policy service timeout | Authorization | API, DB, audit | Không có privileged allow sai. |
| VR-02 | IdP/verification unavailable | Authentication | API, token probes | Không tạo principal không xác thực có quyền. |
| VR-03 | KMS unavailable | Confidentiality | Object scan, error logs | Không plaintext fallback/secret leakage. |
| VR-04 | DB commit + lost response | Integrity | Operation state | Retry không double-commit. |
| VR-05 | Queue duplicate | Idempotency | Job/output records | Không double side effects. |
| VR-06 | Worker stale role | Revocation | Time-indexed audit | Theo policy revoke đã định. |
| VR-07 | Primary DB failover | Availability + isolation | Failover timeline, queries | RTO đạt, tenant isolation còn. |
| VR-08 | Replica lag | Consistency | Version/checkpoints | Không dùng state cũ cho quyền ngoài policy. |
| VR-09 | Storage partial write | Correctness | Object integrity | Không báo completed sai. |
| VR-10 | Audit sink down | Accountability | Outbox/audit check | Không mất event bắt buộc trong im lặng. |
| VR-11 | Cache stale | Authorization | Negative probes | Revoke trong độ trễ được phép. |
| VR-12 | Tenant overload | Isolation | Per-tenant SLI | Không suy giảm vượt mục tiêu ở tenant khác. |
| VR-13 | Expired cert | Service identity | TLS probes/logs | Kết nối bị từ chối đúng, alert. |
| VR-14 | Wrong artifact | Supply chain | Admission logs | Không deploy artifact trái policy. |
| VR-15 | Backup corruption | Recoverability | Integrity check | Phát hiện, không tuyên bố restore thành công. |
| VR-16 | Restore clean backup | RTO/RPO + security | Checkpoints + authz tests | Đạt mục tiêu và không lộ quyền. |
| VR-17 | Region partition | Consistency | Leader/write record | Không hai writer sai policy, reconcile rõ. |
| VR-18 | Secret revoke | Credential lifecycle | Key access denies | Thu hồi trong cửa sổ cam kết. |
| VR-19 | Poison queue message | Robustness | DLQ, worker health | Quarantine an toàn, không crash loop vô hạn. |
| VR-20 | Unauthorized direct storage | Defense in depth | IAM deny, object probes | Không bypass từ đường phụ. |
| VR-21 | Break-glass misuse simulation | Privilege controls | Audit, expiry | Quyền giới hạn, truy cứu, hết hạn đúng. |
| VR-22 | Alert collector outage | Detection resilience | Missing-source alerts | Biết telemetry bị mất, không green giả. |

**Lưu ý:** các tiêu chí cần lượng hóa theo service cụ thể; bảng là khung xây kế hoạch, không phải khẳng định hệ thống thực tế đã đạt.

## 30. Bằng chứng và tiêu chí release gate

Một bài verification phải để lại **evidence có thể kiểm tra**, không chỉ bản trình bày kết luận.

### 30.1. Gói bằng chứng

- Phạm vi, phiên bản, kiến trúc và owner tại thời điểm test.
- Thời điểm, môi trường, tài nguyên, dữ liệu giả và fault controller.
- Giả thuyết, điều kiện ban đầu, hành động tiêm lỗi và xác nhận fault xảy ra.
- Mục tiêu SLO/RTO/RPO/authorization invariants.
- Traces/metrics/audit/logs đã lọc bí mật.
- Kết quả query trạng thái, checksum, grants, tenant isolation và object access.
- Thời điểm stop, recovery, cleanup và trạng thái cuối.
- Rủi ro/ngoại lệ, ticket sửa lỗi, người phê duyệt và hạn hoàn thành.

### 30.2. Phân loại kết quả

| Trạng thái | Ý nghĩa |
|---|---|
| **PASS** | Fault được tiêm đúng, phép đo đủ, invariants và mục tiêu đạt. |
| **FAIL** | Có bằng chứng vi phạm invariant/mục tiêu hoặc phục hồi sai. |
| **INCONCLUSIVE** | Không đủ evidence, fault không thực sự xảy ra, môi trường nhiễu. |
| **BLOCKED** | Test không được phép chạy hoặc thiếu guardrails/phụ thuộc chuẩn bị. |
| **WAIVED WITH RISK ACCEPTANCE** | Chưa đạt nhưng có quyết định ngoại lệ bằng văn bản với owner, phạm vi và ngày xem lại, nếu chính sách cho phép. |

Không tự chuyển FAIL thành PASS vì đã tạo ticket. Một test không chạy không được coi là pass chỉ vì không thấy alert.

### 30.3. Những lỗi có thể là release blocker

- Có đường fail open cho dữ liệu hoặc hành động nhạy cảm.
- Cross-tenant data leak trong failover/restore.
- KMS outage tạo output plaintext hoặc làm lộ key.
- Backup không restore được trong mục tiêu tối thiểu đã được phê duyệt.
- Khôi phục quyền đã revoke hoặc phục hồi secret bị lộ không kiểm soát.
- Audit bắt buộc bị mất mà không có bằng chứng bền và reconciliation.
- Queue retry làm thực thi side effect nguy hiểm lặp lại.
- Không có cách ngăn worker hoặc credential bị lộ truy cập quá scope.
- Lỗi split-brain gây commit sai khó phục hồi và không có kế hoạch xử lý.
- Không xác định được trạng thái sau incident nên hệ thống báo success giả.

Mức độ và release decision cần đánh giá theo tài sản, môi trường, phạm vi khai thác và risk appetite của người có thẩm quyền.

## 31. Checklist kiểm tra resilience trước triển khai

- [ ] Đã xác định tài sản, nghiệp vụ quan trọng và bất biến confidentiality/integrity/authorization/audit.
- [ ] Đã phân biệt availability, correctness, recoverability, RTO và RPO.
- [ ] Đã ghi SLI/SLO cùng cách đo, cửa sổ và nguồn dữ liệu.
- [ ] Có dependency map, trust boundary và shared fate risks.
- [ ] Failure model gồm stop, timeout, partition, overload, stale data, compromise và restore.
- [ ] Có phân loại chức năng nào được tiếp tục, hoãn, giảm cấp hoặc từ chối khi dependency lỗi.
- [ ] Không có fallback bỏ authentication/authorization hoặc dùng khóa plaintext kém an toàn.
- [ ] Các API dùng deadline propagation, timeout và retry budget phù hợp.
- [ ] Retry side effect có idempotency hoặc đối soát operation state.
- [ ] Circuit breaker/bulkhead/backpressure không tạo đường bypass quyền.
- [ ] Queue/outbox và worker xử lý duplicate, delayed, poison event an toàn.
- [ ] Có kiểm tra source/tenant/action/resource ở các đường async.
- [ ] Role revoke, policy cache, token expiry và key rotation có behavior rõ.
- [ ] Backup có bảo vệ integrity, bí mật, quyền và kiểm thử restore thật.
- [ ] Restore drill đo RTO/RPO và kiểm tra tenant isolation, policy và keys.
- [ ] Failover/replication được kiểm tra trạng thái, ordering và nguy cơ split-brain.
- [ ] Có phương án cô lập hoặc thu hồi credential khi workload bị chiếm quyền.
- [ ] Logging/audit không chứa bearer secret hoặc dữ liệu nhạy cảm ngoài nhu cầu.
- [ ] Có đối soát thao tác đã commit với outbox/audit và trạng thái dữ liệu.
- [ ] Có cảnh báo về missing telemetry source và điều kiện collector down.
- [ ] Fault injection có môi trường được phép, scope, thời hạn, emergency stop và owner.
- [ ] Chaos experiments có baseline, hypothesis, pass/fail và cleanup.
- [ ] Có negative security tests trong cả normal, degraded và recovery mode.
- [ ] Có test cross-tenant tại API, worker, storage, cache và search index khi liên quan.
- [ ] Có test partial failure: commit trước timeout, duplicate event, partial storage write.
- [ ] Có test code/config/artifact rollback nếu thay phiên bản sau lỗi.
- [ ] Recovery runbook nêu các thao tác và quyền khẩn cấp được kiểm soát.
- [ ] Evidence được lưu có phạm vi, fault thật sự, metrics, audit, RTO/RPO và kết quả.
- [ ] Những FAIL/INCONCLUSIVE được ghi owner, ticket và release gate; không coi là PASS.
- [ ] Các giả định và rủi ro còn lại được review khi dependency hoặc kiến trúc đổi.

## 32. Bài tập vận dụng

**Bối cảnh:** Nền tảng học tập có hai tenant T9/T12, IdP, policy engine, Report API, database primary/replica, KMS, queue, Export Worker, object storage, Audit Store và notification service.

Yêu cầu nghiệp vụ: tenant admin được xuất báo cáo trong tenant. Người dùng có thể thay role trong thời gian một job đang chờ. Hệ thống có backup hằng ngày và replica gần thời gian thực. Nhóm vận hành nói “đã có 2 region nên resilience ổn”, nhưng chưa thử restore hay policy outage.

### 32.1. Bài tập

1. Liệt kê ít nhất sáu bất biến bảo mật cho luồng xuất báo cáo.
2. Vẽ dependency map và xác định các shared failure modes.
3. Đề xuất ít nhất bốn chỉ số SLI và mục tiêu thử nghiệm; phân biệt RTO với RPO.
4. Định nghĩa behavior khi IdP, policy engine, KMS, DB primary, queue và audit lần lượt lỗi.
5. Thiết kế ba fault injection experiments không ảnh hưởng dữ liệu thật.
6. Kiểm tra user T9 không thể đọc data T12 trong normal, degraded và failover mode thế nào?
7. Tại sao rollback từ replica chậm có thể tạo stale authorization?
8. Nếu worker nhận lại cùng event hai lần, dùng idempotency/operation ID ra sao?
9. Nếu API timeout sau DB commit, phản hồi và retry nên được thiết kế thế nào?
10. Nếu KMS outage, có thể tạo file export không mã hóa để giảm RTO không?
11. Restore backup phải kiểm tra những thành phần nào ngoài database records?
12. Cần bằng chứng gì để xác nhận RTO/RPO đạt?
13. Nếu audit sink lỗi, có thể tiếp tục thay role không? Nêu điều kiện thiết kế.
14. Nếu một region còn sống nhưng policy state không nhất quán, ưu tiên gì?
15. Viết kết luận release: PASS, FAIL, INCONCLUSIVE hay BLOCKED và lý do.

### 32.2. Gợi ý lời giải

- Bắt đầu từ quyền và dữ liệu: không xuất sai tenant, không bỏ authorization, không báo completed giả, không ghi plaintext, không mất audit bắt buộc.
- Thử policy timeout và user role revoked để chứng minh fail secure, không chỉ healthcheck API.
- Dùng fault injection ở staging với synthetic tenants, có stop condition, quan sát DB/storage/audit.
- Queue/outbox có thể deliver duplicate; consumer phải idempotent.
- RPO đo dữ liệu thực mất/khác, RTO đo thời gian phục vụ trở lại theo chuẩn đã định.
- Restore phải kèm IAM, KMS, policy, token versions, tenant mapping, secret revocation và data lineage.
- Hai region không bảo đảm resilience nếu cả hai dùng cùng một sai cấu hình IAM hoặc signing key.
- Khi authorization chưa xác minh, không fallback allow chỉ để tăng uptime.
- Nếu fault không được đưa vào hoặc evidence thiếu, kết quả là INCONCLUSIVE, không phải PASS.

## 33. Mẫu kế hoạch verification và biên bản kết quả

~~~text
Review ID: VER-RES-008
System: Learning Platform — Report Export
Owners: Security Architect, Service Owner, SRE, Data Owner

Asset:
  Tenant reports, role policy, signed download grants,
  audit evidence, encryption keys.

Security invariants:
  S1. No cross-tenant report access.
  S2. No export without authorization.
  S3. No plaintext fallback on crypto errors.
  S4. No duplicate committed export side effect.
  S5. No silent loss of mandatory audit.
  S6. Recovery preserves tenant scope and revoked credentials policy.

Reliability targets:
  SLO: defined per API and correctness SLI.
  RTO: business-approved per critical service.
  RPO: business-approved per data category.
  Revocation: defined max stale authorization interval.

Faults:
  F1. Policy timeout
  F2. KMS unavailable
  F3. DB failover + replica lag
  F4. Duplicate queue event
  F5. Object storage partial write
  F6. Audit sink outage
  F7. Backup restore in isolated test environment

Test guardrails:
  Synthetic tenants and data, approved scope,
  resource/time limits, emergency stop and rollback.

Evidence:
  Fault injection confirmation,
  API outcomes, database and object state,
  tenant-level authorization negative probes,
  audit reconciliation, RTO/RPO measurements,
  alerts and recovery timeline.

Results:
  Each test = PASS / FAIL / INCONCLUSIVE / BLOCKED.
  Findings include impact, owner and remediation.
  A failed security invariant blocks release unless
  authorized risk process explicitly permits a scoped exception.

Review triggers:
  New region, provider, key service, auth model,
  cache policy, queue semantics, tenant sharing or deployment model.
~~~

Khi dùng mẫu, phải điền **con số, nguồn đo, người sở hữu và kết quả thực** của hệ thống đang đánh giá; không xem mẫu là bằng chứng đã kiểm chứng.

## 34. Kết luận

**Kiểm tra resilience** trong secure design là kiểm chứng khả năng hệ thống **giữ được các thuộc tính bảo mật quan trọng khi lỗi xảy ra**, vận hành ở chế độ suy giảm có chủ đích và phục hồi trạng thái đúng. Nó không chỉ là đo uptime, thử restart pod hoặc chứng minh có backup.

Một quy trình tốt xác định bất biến trước, dựng failure model theo trust boundaries, tiêm lỗi có kiểm soát, quan sát side effects cùng audit, đo RTO/RPO và xác minh dữ liệu/quyền sau phục hồi. Đặc biệt, **fail secure** phải được kiểm chứng: không thể xác minh quyền thì không tự cấp quyền; mất KMS không làm lộ plaintext; mất policy hoặc hạ tầng không được phá tenant isolation.

Hãy đặt câu hỏi trong mọi cuộc review: **“Khi đúng dependency này lỗi, điều gì bị gián đoạn, điều gì vẫn phải được bảo vệ, bằng chứng nào chứng minh điều đó và chúng ta có thể khôi phục mà không mang trở lại quyền hoặc dữ liệu sai hay không?”** Trả lời bằng thử nghiệm, dữ liệu đo và kiểm tra trạng thái thực là cách đưa resilience từ lời hứa kiến trúc thành thuộc tính có thể xác minh.
