# Masking coverage

## 1. Masking coverage là gì?

**Masking coverage** là mức độ mà **những điểm xử lý, hiển thị, ghi log, chia sẻ hoặc xuất dữ liệu có nghĩa vụ che dữ liệu nhạy cảm đã thực sự áp dụng và kiểm chứng cơ chế che phù hợp**. Một hệ thống có chức năng thay số điện thoại bằng ký tự che không đồng nghĩa toàn bộ API, dashboard, export, log, message, bản sao phân tích hay AI prompt đã được bảo vệ.

Chủ đề thuộc chương **Metrics** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ; triển khai **masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ logs, bản sao, dữ liệu kiểm thử trong toàn vòng đời**. Masking coverage kết nối việc **phân loại dữ liệu** với **bằng chứng kiểm soát trên các đường dữ liệu thực tế**.

Ví dụ: một ứng dụng chăm sóc khách hàng che số điện thoại thành **••••••1234** trên màn hình nhưng API JSON vẫn trả toàn bộ số, file CSV export không che, logs chứa request body, và tool AI được truyền CustomerEntity. Khi đó “màn hình đã masking” là kết quả đúng trong phạm vi hẹp; không thể kết luận **masking coverage toàn hệ thống là 100%**.

**Masking không đồng nghĩa xóa dữ liệu.** Một bản dữ liệu được che để hiển thị vẫn có thể còn nguyên tại source hoặc backup. Và che một số ký tự **không tự bảo đảm dữ liệu không thể tái định danh**, đặc biệt nếu kết hợp với những thuộc tính khác.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **masking, redaction, tokenization, pseudonymization, hashing, encryption, anonymization và access denial**.
2. Xác định **khi nào một đường dữ liệu thật sự có nghĩa vụ mask**, thay vì mask tất cả bất kể mục đích.
3. Định nghĩa **masking coverage** bằng mẫu số, tử số, đơn vị đếm, scope, time window và evidence rõ ràng.
4. Tách **declared policy coverage, verified effective coverage, runtime event coverage, protection by denial, masking quality và exposure risk**.
5. Đo coverage theo **field/category, role, purpose, tenant, action, API/UI/log/export/AI, recipient và environment**.
6. Thiết kế **data discovery, field classification, lineage và required masking obligation register**.
7. Áp **source-side data minimization**, không coi output masking là lựa chọn thay thế việc không gửi field thừa.
8. Xây quy tắc che cho **free-text, nested JSON, attachments, media, logs, analytics, CI/test và model contexts**.
9. Kiểm **masked display và unmasked backing API**, xử lý **reveal** theo quyền scoped/time-bound.
10. Tạo **policy-as-code, pseudocode, SQL, monitoring và test fixtures synthetic**.
11. Nhận diện **false assurance, masking bypass, coverage gaps, unknown/unscannable và residual copies**.
12. Dùng KPI để thúc đẩy **bảo vệ hiệu quả** thay vì tăng tỷ lệ bằng cách gạt nguồn khó khỏi phạm vi.

## 2. Những khái niệm không được đánh đồng

| Khái niệm | Tác dụng chính | Giới hạn hoặc khác biệt |
| --- | --- | --- |
| **Presentation masking** | Ẩn một phần giá trị ở UI | API/HTML/DOM/clipboard có thể còn raw |
| **Dynamic data masking** | Biến đổi dữ liệu trên đường đọc theo role/purpose | Không thay đổi source hoặc bản copy trước đó |
| **Static data masking** | Tạo dataset thử nghiệm/bản sao đã thay đổi giá trị | Có thể bị đảo ngược/join nếu thiết kế yếu |
| **Redaction** | Loại bỏ hoặc che toàn bộ phần không cần | Cần kiểm cả metadata và derived copies |
| **Tokenization** | Thay dữ liệu bằng token; ánh xạ lưu tại vault hoặc resolver | Vault/lookup quyền rộng vẫn tái định danh |
| **Pseudonymization** | Giảm khả năng liên kết trực tiếp | Vẫn có thể là dữ liệu cá nhân |
| **Hashing/HMAC** | Biến đổi một chiều theo thiết kế thuật toán/khóa | Domain thấp, lookup hoặc joining có thể suy giá trị |
| **Encryption** | Bảo vệ bytes trước các actor không có key | Bên nhận có quyền decrypt có thể thấy raw |
| **Anonymization** | Loại khả năng nhận diện theo tiêu chuẩn/ngữ cảnh được đánh giá | Không thể kết luận chỉ từ việc xóa name/email |
| **Access denial** | Chặn hành động đọc/xuất | Dữ liệu không bị mask; nên tính protection riêng |
| **Data minimization** | Không thu thập/gửi/lưu field không cần | Thường ưu tiên trước masking |
| **Retention/deletion** | Giới hạn tồn tại dữ liệu và copies | Masked display không hoàn thành xóa |
| **Masking coverage** | Mức đạt những nghĩa vụ che trong scope | Không đo đầy đủ tính không thể tái định danh |

### 2.1. Che bớt ký tự không có một độ an toàn mặc định

Ví dụ che phone còn bốn số cuối có thể phù hợp với một workflow xác nhận, nhưng không mặc định phù hợp cho **small audience, public report, địa chỉ cực hiếm hoặc dữ liệu bệnh án**. Rule che cần **category, actor, purpose, audience, linkability và remaining attributes**.

### 2.2. Backend được phép đọc raw không có nghĩa mọi downstream được phép

Một service có thể cần phone để gọi carrier, nhưng logger, BI export, customer-facing webapp và AI assistant chỉ cần token hoặc status. Mỗi **action/recipient** là một nghĩa vụ khác nhau.

### 2.3. Access denial là bảo vệ nhưng không phải masking

Nếu unauthorized viewer bị HTTP 403, đó là kết quả tốt của authorization, nhưng không nên tính là “masked output”. Báo **denied/protected** riêng, tránh biến masking coverage thành 100% do không có output nào.

## 3. Đơn vị đếm phù hợp cho masking coverage

Một trường **email** có thể xuất hiện ở REST API, GraphQL resolver, CSV export, audit log, PDF invoice, AI prompt, message header và browser tooltip. Đếm “1/1 trường email được che” bỏ qua nhiều đường rò.

### 3.1. Đơn vị chính: required masking obligation (RMO)

Một **RMO** là một tổ hợp duy nhất được phê duyệt, ví dụ:

**asset/source class + field/category + sink/surface + action + actor/role/audience + purpose + environment/recipient + policy version**.

RMO đại diện một **đường hoặc bối cảnh bắt buộc che**. Có thể gộp các role thành **access profile** nếu thực sự cùng entitlement và transformation; không gộp chỉ để giảm mẫu số.

Ví dụ:

| RMO | Field/category | Bề mặt và actor | Nghĩa vụ |
| --- | --- | --- | --- |
| R1 | customer_phone | Support UI, first-line agent | Partial mask |
| R2 | customer_phone | Browser JSON API, first-line agent | No raw in response |
| R3 | customer_phone | CSV export, reporting role | Redact/remove |
| R4 | customer_phone | APM error logs, all operators | Exclude from logs |
| R5 | identity_scan | AI Support tool request | No raw attachment |
| R6 | customer_email | Data mart low-privileged viewer | Tokenize or aggregate per purpose |
| R7 | payment_reference | Authorized payment processor workflow | Approved scoped raw processing, **không RMO** nếu policy cho phép |
| R8 | customer_phone | DB owner restricted maintenance | Authorized raw access với audit, **không RMO** nếu thực sự cần |

### 3.2. Vì sao không đếm từng record?

Hàng triệu records cùng policy path có thể khiến coverage lệch theo volume. **Control-coverage** dùng RMO là đơn vị chính để đánh giá liệu mọi đường bắt buộc có enforcement. Một **runtime event exposure rate** bổ sung giúp thấy tần suất trường hợp thực thi thực sự và tải/rủi ro theo volume.

### 3.3. Khi nên tách RMO

Cùng một REST route nhưng actor khác nhau, action/export khác hoặc model provider/tenant khác có thể có policy khác. Khi đó phải tách nghĩa vụ. Đặc biệt **support view, customer self-service, admin export, webhook, batch ETL, emergency reveal** có bề mặt khác.

### 3.4. Khóa canonical và version

RMO sử dụng **safe identifiers** từ schema/route registry, stable policy rule, source version và actor profile. Một route rename không tự tạo nghĩa vụ mới nếu semantic và destination như cũ; một route mới phát raw field thực sự tạo RMO mới. Mọi thay đổi phải ghi **scope version/lineage**, không đếm trùng do naming.

## 4. Công thức đo chính và các chỉ số liên quan

Ký hiệu cho kỳ quan sát **W** và phạm vi/version **S**:

- **R**: tập các **unique RMO đang có hiệu lực** trong scope, đã xác minh mục đích/actor/category và buộc masking.
- **D**: số RMO trong R **có khai báo control** (policy/config, chưa chắc đang thực thi).
- **V**: số RMO trong R **đã xác minh masking đúng** với **positive/negative tests, kiểm effective runtime path và evidence còn mới**.
- **P**: số RMO có masking được thực thi nhưng **chưa đủ evidence** về effectiveness hoặc completeness.
- **F**: số RMO đã xác minh **masking thất bại hoặc raw lộ ở bề mặt bị cấm**.
- **U**: RMO có **UNKNOWN/missing instrumentation/untestable path**, không được tự coi đạt.
- **T**: tổng số **observed unique runtime exposure opportunities** thuộc các rule buộc mask trong kỳ, sau khử trùng lặp request/retry như contract.
- **M**: số runtime exposure opportunities trong T có **verified required masking applied**, không phải chỉ HTTP 200 hoặc policy flag.
- **B**: số opportunities được **blocked** trước disclosure; báo riêng chứ không gộp vào M.

Giả sử mỗi RMO có một final evidence state tại cutoff, có thể phân hoạch **R = V + P + F + U**. D là tập giao với các trạng thái kia, không mặc định R = D + V.

### 4.1. Effective masking coverage — KPI chính

\[
\operatorname{EffectiveMaskingCoverage}(W,S)=\frac{V}{R}\times100\%.
\]

**Diễn giải:** trong 100 nghĩa vụ che dữ liệu đã xác định là bắt buộc trong scope, có bao nhiêu nghĩa vụ được kiểm chứng hoạt động đúng trong thực tế? Nếu **R = 0**, kết quả là **N/A (no applicable obligations)**, không phải 100%.

### 4.2. Declared masking policy coverage

\[
\operatorname{DeclaredCoverage}=\frac{D}{R}\times100\%.
\]

Có rule/config không có nghĩa API/SDK/log processor thật sự áp đúng. Vì vậy **DeclaredCoverage** thường là leading indicator, không dùng thay effective coverage.

### 4.3. Runtime masking event coverage

\[
\operatorname{RuntimeMaskedEventRate}=\frac{M}{T}\times100\%.
\]

Chỉ tính trên **observed eligible events**, công khai **runtime instrumentation coverage** và sampling; T không bao gồm unobserved traffic. Nếu event bị block, ghi B vào **denied-before-disclosure rate** riêng. Không suy M/T là V/R.

### 4.4. Protection (mask-or-deny) — metric bổ trợ

Với một action phải ngăn raw disclosure, có thể đo:

\[
\operatorname{ProtectedOpportunityRate}=\frac{M+B}{T}\times100\%.
\]

**Chỉ nếu M và B là tập không chồng, T gồm cùng universe of observed eligible opportunities và việc block thực sự xảy ra trước disclosure**. Đặt tên rõ, không gọi là masking coverage.

### 4.5. Evidence gap và failed coverage

\[
\operatorname{UnknownCoverageShare}=\frac{P+U}{R}\times100\%;
\qquad
\operatorname{ConfirmedMaskFailureShare}=\frac{F}{R}\times100\%.
\]

Dù một failure đã được remediation, cần **readback/test lại theo current policy** trước khi chuyển trạng thái sang V. UNKNOWN không tự được tính là pass hoặc fail.

### 4.6. Masking quality khác coverage

Một control có thể chạy trên mọi RMO nhưng **giữ quá nhiều ký tự, cho phép đảo ngược token, hoặc rò qua DOM/alternate field**. Cần đo **residual disclosure, reidentification risk, bypass/reveal tests và source-to-copy propagation**. Nút “Mask enabled” không đủ làm numerator V.

## 5. Ví dụ tính đầy đủ: 200 nghĩa vụ che

Một hệ thống thương mại điện tử lập registry **200 unique active RMOs**. Trong kỳ:

| Evidence state | Số RMO |
| --- | ---: |
| Masking verified effective (V) | 130 |
| Implemented nhưng pending test/evidence (P) | 25 |
| Đã xác minh thất bại hoặc raw disclosure (F) | 20 |
| Missing/unknown instrumentation (U) | 25 |
| **Tổng R** | **200** |

Giả sử trong 200 RMOs có **170** đã khai báo policy/config (D), nhưng chỉ **130** verified effective. Khi đó:

| Metric | Công thức | Kết quả |
| --- | --- | ---: |
| Effective masking coverage | 130 / 200 | **65%** |
| Declared policy coverage | 170 / 200 | **85%** |
| Implemented/pending evidence | 25 / 200 | **12,5%** |
| Confirmed failure share | 20 / 200 | **10%** |
| Unknown share | 25 / 200 | **12,5%** |
| Pending + unknown | (25+25) / 200 | **25%** |

**Không được báo “85% đã masking đúng”** chỉ vì 170 routes có cờ cấu hình. Và cũng không báo “65% dữ liệu cá nhân an toàn”; coverage chỉ là **mức đạt trong 200 obligations đã inventory**, không chứng minh estate chưa biết hay backups/recipient copies đều được bảo vệ.

### 5.1. Metric ở runtime

Giả sử trong kỳ có **50.000 observed eligible opportunities**; **43.000** trả masked output verified, **4.000** bị chặn trước disclosure, **2.000** lộ raw/partial sai và **1.000** chưa xác minh outcome. Nếu T = 50.000:

- Runtime masked event rate **43.000/50.000 = 86%**.
- Protected opportunity rate **(43.000+4.000)/50.000 = 94%** nếu hai tập disjoint và blocked đúng thời điểm.
- Unverified/failed share là **6%** trong observed opportunities.

**86% runtime khác 65% obligation coverage** vì một vài routes phổ biến có volume lớn hơn các routes hiếm. Một route admin export chứa identity scan chạy một lần/tháng vẫn cần kiểm dù làm thay đổi ít số event.

### 5.2. Không thể tính coverage của dữ liệu chưa biết

Nếu inventory mới nhìn được 200 RMOs nhưng một external SDK chưa phát hiện đang gửi phone/raw email, thì **R còn thiếu**. Bổ sung **inventory completeness/egress discovery/coverage of inspected routes**, không đặt “100% estate coverage” từ số có sẵn.

### 5.3. Tránh tự động thay đổi mẫu số

Khi tháng sau thêm 40 RMOs do mở AI provider và schema fields mới, tỷ lệ có thể giảm dù không control nào xấu đi. Báo **scope delta, same-cohort coverage và new-route rollout coverage** cùng tỷ lệ tổng.

## 6. Vì sao “tất cả fields sensitive đều masked” không phải mục tiêu đúng?

Data masking chỉ cần ở **bề mặt mà người nhận hoặc mục đích không cần raw**. Có những hoạt động hợp lệ phải xử lý raw: so sánh với tài khoản payment processor trong phạm vi cho phép, hỗ trợ xác minh có phê duyệt, khôi phục thông tin theo yêu cầu chủ thể hoặc dịch vụ gửi SMS cần số điện thoại.

### 6.1. Quy tắc bắt buộc dựa theo task

Ví dụ cùng field **phone**:

| Task/actor | Quyết định theo policy | Coverage metric |
| --- | --- | --- |
| Internal messaging service gửi SMS hợp lệ | Need raw for delivery, strict access | No RMO ở bước gửi đúng recipient |
| Front-line support xem lịch sử | Mask phần không cần | RMO |
| Supervisor reveal case hợp lệ | Time-bound privileged reveal, audit | Reveal authorization metric |
| General analytics | Remove/tokenize/aggregate | RMO hoặc data-minimization requirement |
| Server error log | Exclude/redact | RMO |
| CRM external export không cần phone | Do not transmit field | **Minimization**, không gọi masked partial |
| Archived backup encrypted at rest | Separate retention/key/access controls | Không tự là masking coverage |

### 6.2. Masking không thay source-side minimization

Nếu một hệ thống status API chỉ cần trả **order status**, gửi masked phone vẫn là field thừa. Ưu tiên **loại field khỏi payload**; sau đó mới dùng mask khi một form cần hiển thị một phần.

### 6.3. Không cho phép purpose mở rộng chỉ vì đã che

Một partner có thể không được phép nhận **even partially masked identity metadata** nếu purpose không cần. Processing/transfer authorization phải được kiểm **trước** transform và outbound routing.

## 7. Nhãn dữ liệu, category và khả năng suy luận

Những nghĩa vụ mask cần xuất phát từ **verified classification** và được điều chỉnh theo **context**.

| Category | Ví dụ | Chiến lược phổ biến nhưng không mặc định |
| --- | --- | --- |
| Contact | Phone/email | Partial display, token, no logs |
| Government ID | Identity number/scan | Strong redaction or restricted viewer |
| Payment | Account/card-related fields | Standards/issuer-specific display limits |
| Secrets | API key, password, bearer token | Never output raw to general UI/log |
| Health/special category | Sensitive conditions/notes | Hide or use approved aggregate |
| HR/internal confidential | Salary, evaluation | Role-scoped reveal/mask |
| Free-text | Support ticket, attachment metadata | Content redaction/review |
| Location | Street address, precise coordinates | Generalize for unneeded purposes |
| Derived/linkable | Hashed IDs, scores, embeddings | Source-aware protection |
| Structured operational | Safe event code | Often no mask if no linkability |
| UNKNOWN | Unclassified attachments/encrypted blob | Restrict/review, not assumed clean |

### 7.1. Category không quyết định một regex cố định

Một health risk code có thể nhạy dù không có tên. Một số điện thoại dummy trong synthetic fixture không nhất thiết là PII thật nhưng cần provenance. Masking policy dựa **semantics, audience, purpose và reidentification risk**.

### 7.2. UNKNOWN phải có trạng thái riêng

Nếu file không thể inspect, category chưa duyệt hoặc schema nested chưa được catalog, không mặc định nó là PUBLIC. Cần **block/restrict hoặc review theo risk**, đồng thời đưa vào **inventory/coverage gap**.

### 7.3. Derived data có thể cần mask

Một dashboard thống kê nhóm 1–2 người, hash email joinable với hệ khác hoặc embedding chứa source chunk vẫn có thể tiết lộ dữ liệu. Đánh giá **combination, group size, resolver access, recipient datasets**, không chỉ string presentation.

## 8. Bản đồ các điểm có nghĩa vụ che dữ liệu

Một RMOs registry nên bắt đầu từ **source → actions → recipients/sinks**, không từ danh sách UI components.

| Surface | Ví dụ | Masking/minimization point |
| --- | --- | --- |
| Web UI | Customer profile card | Backend projection + render-safe view |
| Mobile UI | Account page, notifications | Endpoint view DTO và local cache |
| REST/GraphQL | Response payload/field resolver | Serializer/field authorization |
| Webhook | Partner delivery status | Remove unnecessary sensitive fields |
| Messaging | Kafka event/headers/DLQ | Source schema/producer projection |
| Logs/telemetry | HTTP/APM/SQL bind, traces | Source structured logging |
| Database view | Low-privilege analysts | Governed view/RLS/column projection |
| Analytics/BI | Dashboards, exports | Aggregation/tokenization/role-aware rendering |
| CSV/PDF | Download/export/share | Server-side export policy |
| Email/push | Notifications | Template field allowlist |
| Search/index | Query result/snippets | ACL-filtered projected index |
| AI/RAG/tool calls | Prompts, retrieval chunks | Tool source projection + redaction |
| Support/incident | Screenshots, HAR, dumps | Redacted evidence workflow |
| CI/test | Fixtures, logs, artifacts | Synthetic/static masking before copy |
| Cloud backup | Snapshots/recovery | Retention/encryption/access, masking separate |
| SaaS/third party | CRM, carrier, observability | Approved fields/recipient and contracts |
| Browser DOM | Hidden input/data attribute | Do not send raw if not needed |
| Clipboard/print | Copy/export/screenshot | Restricted action, safe view |

### 8.1. Sinks không giống nhau

Che ngay tại browser có thể ngăn người dùng nhìn thấy số nhưng browser đã nhận raw trong network response. Với policy không cho browser nhận raw, masking ở browser **không đạt** yêu cầu. Phải transform trước khi serialize response hoặc không lấy dữ liệu từ source.

### 8.2. History/backups không tự thuộc masking obligations

Nếu policy yêu cầu **encrypt at rest and restrict access** cho backup, không gán mask RMO chỉ để tạo denominator dễ; tuy nhiên backup được **restore** vào support/test/analytics phải đánh giá RMO tại điểm truy cập và có lifecycle controls riêng.

### 8.3. Flow thay đổi sau khi đánh giá

New REST field, GraphQL operation, vendor feature, AI model fallback, logging middleware hoặc database replication có thể tạo surface mới. Monitoring phải có **drift/change triggers**, không xem RMO inventory như tài liệu bất biến.

## 9. Kiến trúc enforcement và đo coverage

Thiết kế nên kết nối **data catalog, policy decision, runtime policy enforcement, tests, telemetry và evidence** mà không thu raw PII để phục vụ metrics.

~~~mermaid
flowchart LR
    SRC[(Source assets and labels)] --> CONTRACT[Field-category and business contracts]
    CONTRACT --> PDP[Policy decision: actor purpose action recipient]
    PDP -->|Raw permitted| RAW[Task-scoped raw processing]
    PDP -->|Mask required| PEP[Source/service output masking PEP]
    PDP -->|Not permitted| DENY[Block / no field]
    PEP --> OUT[Approved UI/API/log/AI/export sink]
    OUT --> OBS[Safe runtime outcome telemetry]
    CONTRACT --> RMO[Required-masking obligation register]
    PDP --> RMO
    RMO --> TEST[Positive/negative contract tests]
    TEST --> EVID[Versioned effective evidence]
    OBS --> EVID
    EVID --> KPI[Effective coverage, gaps, failure and quality]
    KPI --> OWN[Data owner and security remediation]
~~~

### 9.1. PDP và PEP khác trách nhiệm

**PDP** (Policy Decision Point) xác định phải mask, cho phép raw hoặc deny theo **trusted role, tenant, purpose, action, source label/category và recipient**. **PEP** (Policy Enforcement Point) thực thi ở source query, service serializer, export generator, logging pipeline hay AI gateway. PDP trả **MASK** mà PEP không dùng là coverage failure.

### 9.2. Kiểm ở đúng boundary

Nếu requirement là **không gửi plaintext contact ra ngoài**, một test chỉ đọc UI không đủ. Phải quan sát **serialized HTTP payload, webhook event, logging sink, exported file hoặc tool message**, tùy RMO.

### 9.3. Không log raw để chứng minh mask

Telemetry ghi **safe RMO ref, policy version, category, action, transformation rule code, outcome, test ref, timestamps và evidence level**, không lưu **raw source value, full payload, secret hay partial document image**.

### 9.4. Khả năng đo có giới hạn

Không phải mọi data path đều có observability như nhau. Nếu sensor chỉ nhìn API gateway nhưng background job dùng SDK direct outbound, report **unknown bypass coverage** và xây kiểm soát ở source/egress, không khẳng định không có raw leak.

## 10. Masking động trong UI: vì sao front-end không đủ?

Một trình duyệt không nên nhận raw sensitive values nếu actor chỉ được xem giá trị đã che. Ngay cả UI che bằng CSS/JS, raw có thể còn trong **network response, DOM attribute, Redux/state devtools, source map, browser cache, clipboard hoặc mobile logs**.

### 10.1. Đường an toàn minh họa

Controller nhận authenticated request → policy check theo role/purpose/resource → source query projected fields → masking server-side → DTO không có raw contact ngoài policy → serializer/test response → UI hiển thị safe view.

### 10.2. Mẫu payload

~~~json
{
  "customer_safe_ref": "customer-opaque-204",
  "display_phone": "******1234",
  "phone_masking_state": "MASKED",
  "can_request_scoped_reveal": false,
  "status_code": "ACTIVE"
}
~~~

Mẫu trên là **synthetic**. Không đưa `rawPhone` vào JSON song song rồi mong browser không render nó. `can_request_scoped_reveal` chỉ là UI hint, không thay server authorization.

### 10.3. Những nơi giao diện thường bị bỏ sót

- Tooltip, accessibility label, aria description và hidden form fields.
- Table sorting/search where client dataset contains raw.
- Notification preview, browser history, print view, clipboard.
- Error overlay, devtools, hydration/server-rendered HTML.
- Mobile offline database, local notification và crash logs.
- Screenshot/recording chia sẻ bằng support tools.

Một số đường capture không thể chặn tuyệt đối (ví dụ camera ngoài). RMO coverage phải dựa **effective data disclosure controls** được hỗ trợ, không hứa “không thể chụp màn hình”.

### 10.4. Accessibility không được bỏ qua

Masking phải giữ **context**: field label, định dạng một phần để người dùng phân biệt records khi được phép, accessible message “số đã che”. Không giấu thông tin cần thiết đối với actor được phép; dùng **scoped reveal workflow** phù hợp thay vì bỏ bảo vệ tùy tiện.

## 11. Masking ở API/GraphQL và domain DTOs

API là nơi disclosure vượt khỏi UI. Nếu client không cần full phone/email, **không serialize raw field**. Những fields có thể xuất qua REST, GraphQL, gRPC, WebSocket, SSE, pagination, error body, admin export và debug endpoint.

### 11.1. DTO cụ thể theo actor/task

Không trả một `CustomerEntity` rồi chỉ ẩn phần HTML. Xây **CustomerSupportView, CustomerSelfView, DeliveryStatusView, CarrierHandoffView** với field allowlist/transform đúng purpose, có **server-side authorization**.

### 11.2. GraphQL dynamic selection

Một GraphQL query được phép chọn field `phone` không nghĩa field có thể trả raw cho mọi actor. Resolver/enforcement cần xem **field, parent object, tenant, role, purpose, scope, current policy**; alias/fragments/introspection không tự bypass.

### 11.3. Exception và error serialization

JSON normal response đã che nhưng exception handler có thể echo **request body, validation rejected value hoặc SQL bind params**. RMO cần test **success, partial failure, 4xx/5xx, retries và tracing**, không chỉ happy path.

### 11.4. Streamed responses

SSE/WebSocket hoặc streaming API có thể phát dữ liệu trước khi kiểm xong. Cần **pre-emission projection/redaction** và fail-safe khi detector không chắc. Không trông một bộ lọc sau khi bytes đã gửi tới client.

## 12. Logs, APM, tracing và metrics labels

Logging thường là đường lưu bản sao tồn tại lâu, dễ phát tán sang SIEM/vendor. **Masking coverage logs phải đo tại chỗ dữ liệu được ghi trước khi gửi tới collector**, không chỉ sau khi downstream scanner redact.

### 12.1. Nguồn thường làm lộ dữ liệu

| Log source | Leakage pattern | Control |
| --- | --- | --- |
| HTTP access logs | Full URL có email/token/query | Route template và approved fields |
| App debug | Full request/response JSON | Structured safe event codes |
| SQL diagnostics | Bind parameters, query literals | Fingerprint/safe parameter count |
| Error tracking | Stack trace contextual PII | Sanitized errors |
| Metrics labels | Customer phone/user email | Low-cardinality safe labels |
| Tracing baggage | Token hoặc customer name | Allowlist/propagation discipline |
| Security events | Secrets ghi để debug auth | No secret value, safe event class |
| CI test logs | Production sample record | Synthetic/no raw fixtures |
| Agent/tool traces | Prompt, tool response with PII | Source projection and restricted trace |

### 12.2. Masking ở collector có thể quá muộn

Nếu ứng dụng gửi raw request tới collector B rồi collector redact, dữ liệu **đã lộ cho collector B** và có thể nằm trong buffer/ingest logs. Nếu mục tiêu là ngăn xuất PII từ source, **collector-side masking không đạt RMO**, dù SIEM dashboard hiển thị đẹp.

### 12.3. Tokenization không cần cho mọi diagnostic

Đa số operational metrics chỉ cần **route, error class, latency bucket, policy version, environment, safe trace ref**. Nếu không cần định danh cá nhân, **loại field** tốt hơn tạo persistent token có thể join mọi logs.

### 12.4. Incident evidence cần scope riêng

Một forensic case có thể cần giữ restricted evidence với thẩm quyền và retention riêng. Không xem “debug trong incident” là lý do bỏ mask ở toàn logging pipeline hoặc mở quyền raw cho mọi SRE.

## 13. Static masking cho development/testing

Static masking biến một bản sao dữ liệu dùng test/analysis thành **dataset đã giảm khả năng nhận diện**, tốt nhất tại **nguồn an toàn trước khi xuất**. Trong nhiều trường hợp **synthetic data** phù hợp hơn dùng production records đã che.

### 13.1. Những đặc tính cần giữ cho test

- Referential integrity giữa orders và customers.
- Validation format, boundaries, Unicode và edge cases.
- Distribution cần thiết cho performance tests, khi được phép.
- Không giữ **real phone/email/identity scan/token/secrets**.
- Randomness hoặc deterministic mapping phù hợp, không dễ reverse.
- Tenant isolation, purpose-limited expiry và copy cleanup.

### 13.2. Deterministic masking có rủi ro

Nếu email luôn đổi thành cùng token trên mọi datasets, việc join token giữa sources có thể tái định danh. Có thể dùng **purpose-scoped keyed mapping/rotated domain** khi phù hợp; không coi deterministic mapping là anonymous chỉ vì không có email gốc trong file.

### 13.3. Mapping vault phải được bảo vệ

Một token resolver/vault cho phép lấy raw cần **separate IAM, least privilege, scoped rate limits, audit, retention và incident response**. Không tính dataset “masked safely” nếu mapping table được đặt công khai bên cạnh.

### 13.4. Test đúng đường xuất

Một team mask sau khi copy production DB về laptop đã tạo một bản **raw unmasked copy**. RMO cho **production→test handoff** đòi transform trước khi raw ra khỏi approved boundary hoặc tránh transfer bằng synthetic-first.

## 14. Data warehouses, BI và analytics views

BI có thể cần nhìn **trends/cohorts/revenue** chứ không cần raw customer contact. Masking coverage nên kết hợp **row/column-level authorization, aggregation, suppression, projection và export rules**.

### 14.1. Hệ thống cùng cột, nhiều audiences

- Data engineer có quyền xử lý raw scoped cho ETL.
- Finance analyst chỉ cần invoice refs/amounts đã được phép.
- Marketing dashboard chỉ cần aggregate segments.
- External client chỉ được xem account-specific results.
- Public report có thể cần small-cell suppression.

Một cột được masked trong analyst UI không có nghĩa CSV download, notebook query hoặc linked spreadsheet export cũng masked.

### 14.2. Small-cell disclosure

Che tên và email không tự bảo vệ nếu dashboard hiển thị **một người duy nhất trong nhóm** với sensitive status. Cần policy **group sizes/inference, repeated slicing, cumulative query budget** theo ngữ cảnh. Những safeguards này có thể là **complementary disclosure controls**, không ép gọi tất cả là masking.

### 14.3. Query results và snapshots

Một dashboard đã sửa masking có thể còn **saved extracts, scheduled emails, cached query results, BI workbook files**. Inventory các derived copies, retention và access; coverage hiện tại không chứng minh historic exports đã biến mất.

## 15. CSV/PDF exports, email và chia sẻ sang bên thứ ba

Một hệ thống có masked view trên web nhưng **Export CSV**, scheduled PDF, email digest, partner API hoặc workflow automation vẫn trả raw là lỗi phổ biến. Mỗi action/recipient khác cần obligation và kiểm thử riêng.

### 15.1. Export là hành động khác READ

Một actor có quyền xem masked customer phone trong UI không tự có quyền **download raw file**. Backend phải xác thực **action EXPORT, purpose, source records, tenant, recipient, format, period và category** trước khi tạo file.

### 15.2. Minimize trước khi tạo artifact

Nếu đối tác chỉ cần shipment ref/status, tạo **status-only export**; không tạo CSV raw rồi che trong preview. File staging cũng cần **approved location, encryption, access, TTL và cleanup**.

### 15.3. PDF metadata và ẩn bằng hình vẽ

Tô hình chữ nhật đen lên text của PDF hoặc ảnh có thể để lại **searchable text layer/OCR metadata/attachments**. Redaction đúng cần **loại data layer thực**, không chỉ vẽ overlay; kiểm exported bytes và extracted text trong môi trường test được phép.

### 15.4. Email/push previews

Notification template có thể gửi full OTP, phone, sensitive status hoặc subject ID ra mailbox không đúng recipient. Chỉ đưa **approved minimal text** vào subject/body, dùng action link có scoped authorization khi phù hợp, không gửi file đính kèm raw mặc định.

### 15.5. Onward copies

Một CSV gửi vendor có thể tiếp tục vào backup, ticket attachment hoặc analytics. Masking coverage ở source không tự chứng minh **downstream copying và deletion** được xử lý. Theo dõi recipient and copy lineage và contract controls.

## 16. AI/RAG, tool calls và model response

Ứng dụng AI làm tăng số lần dữ liệu nhạy cảm đi qua **prompt, tool result, retrieval chunks, model tracing, provider logs, vector store, evaluation sets và long-term agent memory**.

### 16.1. Mask trước khi model nhận

Output filtering chỉ chặn câu trả lời cuối, không thay việc **raw personal data đã được gửi vào model provider**. Với RMO cho AI egress, kiểm **tool DTO, retrieved chunks, serialized prompt/messages và provider request**, không chỉ chat UI.

### 16.2. Retrieval và authorization

RAG truy vấn phải **ACL-filtered theo user/tenant/case**, source content cần **classification và expiry**, raw identifiers được **redact/projection** theo purpose. Vector metadata với email hay reference có thể làm lộ dù embedding không có chuỗi PII rõ ràng.

### 16.3. Model function/tool output

Tool trả **CustomerEntity** rồi model chọn không trả phone ra final response vẫn là disclosure tới model/provider. Thay bằng **safe status/ref/approval flags**; nếu task thực sự đòi raw, phải có policy, recipient và legal/security controls riêng.

### 16.4. Provider routing và fallback

Nếu model gateway fallback từ tenant A sang B hoặc region mới, recipient/retention có thể đổi. Masking obligations phải gắn **exact provider/account/region, data-use terms và backup/traces paths**; không để fallback bypass transformations.

### 16.5. Embedding không đồng nghĩa dữ liệu không nhạy

Một embedding cùng source chunk hoặc metadata có thể **linkable/inference-prone**. Không đánh V chỉ vì regex không tìm phone trong vector floats. Đánh giá source provenance, access, semantic leakage và deletion/retention controls riêng.

### 16.6. Prompt/tool log là sink độc lập

Model provider có thể giữ request theo terms, ứng dụng có thể trace tool calls. Nếu prompts đã được redact nhưng application debug trace ghi raw source query, còn **log RMO thất bại**. Đo cả AI egress và local telemetry.

## 17. Search, cache, browser/mobile offline và copy paths

Một hệ thống có thể mask ở API primary nhưng dữ liệu raw đã tồn tại trong **search index, Redis cache, CDN, browser state hoặc mobile local storage**.

### 17.1. Search result snippets

Một search index có raw phone hay internal notes được trả qua highlight/snippet, trong khi profile endpoint masked. Search API cần **same tenant/role/purpose policy**, source version và output projection. Index có thể cần restricted data category và separate retention.

### 17.2. Cache keys và value

Ngay cả cache value đã mask, key như `customer:email@domain` có thể tiết lộ PII. Hash có thể linkable. Áp **opaque scoped keys, TTL, cache segregation**, không chỉ mask JSON value.

### 17.3. Client caches

Nếu raw đã đến browser/mobile, che giao diện về sau không xóa **offline cache, service worker, hydration payload hoặc screenshot** đã lưu. Đo prevention ở **source boundary** và lifecycle exposure riêng.

### 17.4. Replay data

Một old message hoặc snapshot có raw contact có thể được replay vào masked serving path mới. Hệ thống phục hồi phải **reapply current classification/ACL/retention/mask rules**, không chấp nhận policy version đã hết hiệu lực.

## 18. Secrets, credentials và masking quality

Các giá trị như **password, API key, session cookie, refresh token, private key, recovery codes** cần chính sách nghiêm ngặt. Một “partial mask” thường **không đủ cho log hoặc endpoint công khai**, dù một số UI quản trị có thể có approved identification hint.

### 18.1. Không log tiền tố/hậu tố tùy tiện

Ngay cả 4 ký tự cuối của access token cũng có thể làm tăng khả năng liên kết hoặc hỗ trợ điều tra trái phép trong ngữ cảnh khác. Cần **secret-class specific policy**, thường **không ghi giá trị**, chỉ safe ref/issuer/status.

### 18.2. Mask không chữa credential compromise

Nếu một live secret đã đi vào Git/CI, che text khi mở issue không làm secret hết hiệu lực. Phải đánh giá **revoke/rotate, abuse logs, forks/clones, artifacts và external copies**. Masking coverage của future logs là preventive, incident handling là control bổ sung.

### 18.3. Redaction semantic vs regex

Regex có thể bỏ sót token được encode, split nhiều dòng, có prefix chưa biết hoặc nằm trong protobuf/headers. Cần **structured logging allowlist, secret storage policy, nested content tests** và benchmark false negatives.

### 18.4. Không đặt nhận dạng credential bằng raw audit dump

Scanner cần quyền phù hợp; chỉ lưu **category, detector version, match count bucket, safe asset ref**. Nếu cần xác minh live secret, làm trong restricted incident workflow, không gửi nguyên secret vào dashboard.

## 19. Khả năng tái định danh và test masking quality

Một transform “chạy thành công” không có nghĩa đủ an toàn. Masked output có thể còn **nhiều ký tự, pattern, domain, timestamps, quasi-identifiers** cho phép suy người.

### 19.1. Chỉ che name/email có thể không đủ

Một bảng có **birthdate, postal code và rare job title** có thể tiết lộ cá nhân dù name đã bị `***`. Cần phân tích **combination, source audience, group size, side information, repeated queries**.

### 19.2. Evaluation theo category

| Category | Failure pattern | Quality assessment |
| --- | --- | --- |
| Phone | Lộ quá nhiều suffix/prefix | Allowed reveal budget & context |
| Email | Giữ full domain/local-part có thể link | Purpose-specific allowed representation |
| Identity scan | Hình đen nhưng OCR layer còn | Byte/text extraction redaction test |
| Payment | Raw PAN/token trên logs | Rules/standards-specific fields |
| Secrets | Redact chỉ 1 token pattern | Multiple synthetic variants |
| Free text | Name/redacted nhưng context còn | Semantic human review |
| Location | Address che street nhưng coordinate chính xác | Cross-field inference test |
| Analytics | Group size một cá nhân | Re-identification/suppression |
| Tokens | Token + vault wide resolver | Resolver permission and join tests |
| AI prompt | Reply không lộ nhưng tool request raw | Upstream serialized request inspection |

### 19.3. Quality benchmark phải độc lập

Bộ test lấy từ chính detector sẽ không bắt những dữ liệu detector bỏ sót. Xây **synthetic ground truth, multilingual samples, nested payloads, image/PDF, cross-field/encoded variants**, và controlled human review khi có authority.

### 19.4. Privacy risk không có một điểm số vạn năng

Một bộ masked logs có 99% regex pass nhưng vẫn lộ key quan trọng có risk cao. Kết hợp **masking coverage, negative security cases, severity, incident history, exposure duration, recipient permissions**, không suy từ 99% thành 99% privacy protection.

## 20. Evidence levels: declared, exercised, observed, verified

Một masking control có nhiều cấp bằng chứng. Chỉ cấp phù hợp mới được tính numerator **V** của effective masking coverage.

| Evidence | Có thể kết luận | Không nên suy |
| --- | --- | --- |
| **DECLARED** | Có policy/config hoặc annotation | Runtime đã áp |
| **DEPLOYED** | PEP/middleware có ở phiên bản code | Mọi route/branch đều dùng |
| **UNIT_TESTED** | Logic mask pass synthetic values | Serializer/output boundary an toàn |
| **INTEGRATION_TESTED** | Tested route/role/field projection | Tất cả production paths covered |
| **OBSERVED_IN_RUNTIME** | Có telemetry đúng path/outcome | Không có unobserved bypass |
| **VERIFIED_EFFECTIVE_IN_SCOPE** | Positive+negative, current policy, actual boundary readback | Mọi historical copies đã xóa |
| **FAILED_OBSERVED** | Raw/partial sai trên eligible path | Tất cả traffic đều lỗi |
| **UNKNOWN/STALE** | Không đủ current visibility | Automatically safe |

### 20.1. Evidence contract theo RMO

Mỗi RMO nên ghi:
- **safe obligation ref**, source/schema/category và actor profile;
- **policy rule/version, required transform**, purpose và approved exception;
- **PEP location/build version**, actual output sink/tenant;
- **positive + negative test refs** và observation last checked;
- **verification result**, confidence, known blind spots;
- **owner, next review date và remediation state**.

### 20.2. Runtime proof không cần raw PII

Với synthetic sentinel values trong test, có thể assert raw test token không có ở HTTP response/log/file, masked representation đúng, error paths sạch. Trong production, audit **policy decision, code path, category, transform executed và enforcement outcome** cùng safe refs; không log raw value để so sau.

### 20.3. Verified có hạn sử dụng

Sau schema change, deploy mới, config drift hoặc added recipient, evidence cũ có thể stale. Trạng thái V phải tính **đúng phiên bản và kỳ đánh giá**; không coi một integration test năm ngoái chứng minh route hôm nay.

### 20.4. Không tự xác minh mọi external bytes

Đối với provider SaaS hoặc client offline đã nhận raw từ trước, có thể chỉ có **attestation/contract/readback hạn chế**. Coverage của **current source egress** không tự nói mọi external copies đã sanitized.

## 21. Policy-as-code mô tả masking obligations

YAML dưới đây chỉ là **hợp đồng chính sách và metrics minh họa nội bộ**, không phải chuẩn cấu hình của PostgreSQL, Spring Boot, cloud DLP, SIEM hay một quy định pháp lý. Khi triển khai cần chuyển thành **PDP/PEP adapters, field contracts, tests, telemetry và approval system**, có owner chịu trách nhiệm.

~~~yaml
policy_id: masking-coverage-v3
policy_version: 3
state: APPROVED_METRIC_CONTRACT
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Metrics
topic: Masking coverage

trusted_sources:
  categories: verified-field-and-data-copy-catalog
  labels: approved-classification-and-effective-context
  actors: authenticated-service-and-end-user-identities
  authorization: tenant-record-action-purpose-policy
  purposes: approved-processing-and-recipient-register
  sinks: runtime-ui-api-logs-ai-exports-message-and-saas-inventory
  retention: records-approved-copy-lifecycle-register
  holds: scoped-legal-hold-and-evidence-registry

masking_decisions:
  client_says_public: NOT_TRUSTED
  unknown_field_or_payload: RESTRICT_AND_REVIEW
  unsupported_nested_content: UNKNOWN_NOT_CLEAN
  no_processing_purpose: DENY
  permitted_raw_action: REQUIRE_EXACT_ACTOR_TASK_SCOPE
  masking_required: ENFORCE_BEFORE_OUTPUT
  source_field_not_needed: OMIT_PREFERABLY
  unresolved_policy: DENY_OR_RESTRICT_FOR_SENSITIVE
  error_serialization: SAME_OR_STRONGER_POLICY
  direct_sdk_bypass: NOT_COMPLIANT
  consent_or-contract_proof: NOT_SUBSTITUTE_FOR_LEAST_PRIVILEGE

unit:
  name: REQUIRED_MASKING_OBLIGATION
  canonical_key_components:
    - source_asset_and_schema_version
    - effective_field_or-category
    - output_surface_and-action
    - trusted_actor_access-profile
    - processing_purpose
    - recipient_and-environment
    - rule_and-scope-version
  copied_instances:
    track_source_to_recipient_copy_graph: true
  no_double_count:
    - repeated_requests
    - duplicate_detectors
    - alias_routes
    - retry_operations

metric_contracts:
  primary:
    name: verified_effective_masking_coverage
    numerator: current_verified_effective_rmos
    denominator: all_current_required_masking_rmos_in_scope
    unit: percent
    zero_denominator: N_A
    exclude_unverified_from_pass: true
    evidence_freshness_required: true
  declared:
    name: declared_masking_control_coverage
    numerator: rmos_with_approved_deployed_policy_declaration
    denominator: all_current_required_masking_rmos
    unit: percent
  runtime:
    name: observed_runtime_masked_event_rate
    numerator: verified_masked_eligible_events
    denominator: observed_eligible_required-mask-events
    blocked_is_masked: false
    observed_only_caveat: true
  protection:
    name: mask_or_denial_protection_rate
    numerator: disjoint_masked_events_plus_pre-disclosure_blocked_events
    denominator: observed_eligible_events
    unit: percent
  gaps:
    states:
      - IMPLEMENTED_PENDING_EVIDENCE
      - VERIFIED_FAILED_OR_RAW_LEAK
      - UNKNOWN_UNOBSERVED_OR_STALE
    report_separately: true

obligations:
  - id: support-contact-ui
    owner_ref: support-product-data-owner
    category: personal_contact
    action: READ_SUPPORT_VIEW
    surface: server-projected-json-and-ui
    access_profile: first-line-support
    purpose: resolve-active-assigned-case
    required_transform: partial-display-mask-according-to-approved-policy
    guardrails:
      - tenant_and-case_assignment
      - no_raw_contact_in_response
      - error_payload_and-dom_checked
      - no_unauthorized-reveal
  - id: support-contact-csv
    owner_ref: reporting-data-owner
    category: personal_contact
    action: EXPORT_REPORT
    surface: csv-and-scheduled-exports
    access_profile: non-privileged-reporting
    purpose: approved-operational-report
    required_transform: REDACT_OR_OMIT
    guardrails:
      - export_action_authorized
      - server_side_projection
      - source_and-staging_copy_registry
      - no_raw-in-exported-bytes
  - id: app-telemetry
    owner_ref: platform-observability
    category: mixed-operational-and-personal
    action: LOG_EVENT
    surface: source-structured-logs-before-collector
    access_profile: telemetry-consumer
    purpose: approved-debugging-and-observability
    required_transform: OMIT_RAW_VALUES
    guardrails:
      - no-request-body-or-full-url
      - no-sql-bind-params
      - no-secret-token-values
      - safe-route-and-error-codes
  - id: ai-support-tool
    owner_ref: ai-support-owner
    category: personal_contact_and-unstructured-sensitive
    action: MODEL_TOOL_REQUEST
    surface: approved-model-gateway
    access_profile: ai-support-workflow
    purpose: current-authorized-support-answer
    required_transform: MINIMAL_SOURCE_PROJECTION_AND_REDACTION
    guardrails:
      - current-tenant-and-case-authorization
      - no-raw-customer-entity
      - exact-provider-tenant-region
      - no-unapproved-fallback
      - prompt-and-tool-trace-evaluated
  - id: test-data-handoff
    owner_ref: developer-platform-owner
    category: production-personal-data
    action: EXPORT_TO_TEST
    surface: pre-copy-generation-boundary
    access_profile: approved-test-pipeline
    purpose: synthetic-first-testing
    required_transform: SYNTHETIC_OR_APPROVED_STATIC_MASK
    guardrails:
      - no-raw-dev-local-copy
      - referential-integrity-and-linkability-tests
      - safe-mapping-custody
      - artifact-retention-and-cleanup

reveal:
  default: DENY
  requires:
    - authenticated_current_actor
    - exact_subject-and-task-purpose
    - approved-reveal-action-and-recipient
    - least-privilege-and-time-bound-grant
    - safe-metadata-only-audit
    - immediate-revocation-and-access-recheck
  privileged-reveal_is_masking_pass: false
  approved_raw_path_not_in_rmo_requires_review: true

verification:
  require_per_obligation:
    - policy_and-schema-source-version
    - effective-pep-build-and-boundary
    - synthetic-positive-and-negative-tests
    - error-and-bypass-path-tests
    - current-fresh-observation
    - evidence-owner-and-approval
    - known-blind-spots
  states:
    - DECLARED
    - DEPLOYED
    - IMPLEMENTED_PENDING_EVIDENCE
    - VERIFIED_EFFECTIVE_IN_SCOPE
    - VERIFIED_FAILED_OR_RAW_LEAK
    - UNKNOWN_UNOBSERVED_OR_STALE
  test_categories:
    - api-ui-json-dom
    - graphql-grpc-streaming-and-errors
    - logs-traces-metrics
    - exports-csv-pdf-email
    - brokers-retries-dlq
    - ai-prompts-rag-tool-provider-route
    - dev-ci-and-synthetic-data
    - token-vault-reidentification
    - backups-restore-and-recipient-copies

safe_telemetry:
  allow:
    - safe_rmo_ref
    - category-and-label-code
    - action-and-sink-class
    - access-profile-and-purpose-code
    - policy-and-pep-version
    - transform-rule-code
    - enforcement-result
    - observation-and-test-ref
    - evidence_freshness
    - unknown_reason-and-owner
  prohibit:
    - raw-phone-or-email
    - identity-document-content
    - real-secret-token-value
    - complete-request-or-prompt-body
    - signed-object-url
    - raw-sql-bind-values

change_triggers:
  - newly-discovered-sensitive-field
  - source-schema-or-category-updated
  - actor-role-recipient-or-purpose-changed
  - new-ui-api-export-or-graphql-route
  - new-log-field-sink-or-message-schema
  - new-ai-provider-model-tool-or-fallback
  - new-saas-integration-subprocessor-or-backup-region
  - change-to-reveal-or-access-policies
  - masking-bypass-or-risk-incident
  - evidence-sensor-lost-coverage
~~~

### 21.1. Đơn vị RMO không nhất thiết là một row YAML

Một rule YAML có thể expand thành nhiều RMOs theo **tenant, role, destination và action**, nhưng explosion phải quản lý theo **approved access profiles**. Một RMO có thể được generated từ schema and policy graph thay viết tay từng field.

### 21.2. Declared không tự xác nhận deployed

Một YAML rule không chứng minh Spring serializer, CSV exporter hay AI SDK thực sự dùng cùng transform. Cần **build/runtime evidence, contract tests, active sink observations**.

### 21.3. Policy thay đổi phải có version

Nới quyền reveal, thay masked suffix hoặc thêm vendor cần **new policy/evidence snapshot**. Không tái dùng stale verified coverage của policy cũ.

## 22. Pseudocode: quyết định MASK, OMIT, DENY hay RAW

Mã giả Python dưới đây mô tả yêu cầu backend, không phải thư viện sẵn có. Các service interface như authz/catalog/PDP/transform phải được triển khai, có kiểm chứng và ownership. Chính sách đầu tiên là **không lấy field không cần**, sau đó mới quyết định masking.

~~~python
def decide_sensitive_field_output(actor, task, record_ref, field_ref,
                                  sink_ref, services):
    identity = services.identity.require_authenticated(actor)
    task_scope = services.tasks.current_approved(task, identity)
    if task_scope is None:
        return {"decision": "DENY", "reason": "no_task"}

    record = services.records.current_safe_metadata(
        record_ref, identity.tenant_ref
    )
    if record is None:
        return {"decision": "DENY", "reason": "no_authorized_record"}

    category = services.catalog.verified_current_field_category(
        record.source_ref, record.schema_version, field_ref
    )
    if category is None:
        return {"decision": "RESTRICT", "reason": "category_unknown"}

    sink = services.sinks.verified_current_recipient(sink_ref)
    if sink is None:
        return {"decision": "DENY", "reason": "recipient_unknown"}

    if not services.authz.can_perform_action_for_record(
        actor=identity, task=task_scope,
        record=record, action=sink.action,
        category=category
    ):
        return {"decision": "DENY", "reason": "no_action_authority"}

    # Task/sink không cần field -> không query/export.
    if not services.purpose.is_field_necessary(
        task_scope, field_ref, sink
    ):
        return {"decision": "OMIT", "reason": "not_necessary"}

    decision = services.policy.current_field_decision(
        identity=identity, task=task_scope, category=category,
        field_ref=field_ref, sink=sink, record=record
    )
    if decision is None or not decision.current:
        return {"decision": "RESTRICT", "reason": "policy_unavailable"}

    if decision.action == "MASK":
        return {
            "decision": "MASK",
            "transform_rule_ref": decision.transform_rule_ref,
            "policy_version": decision.policy_version,
            "rmo_ref": decision.rmo_safe_ref,
        }

    if decision.action == "RAW_SCOPED":
        if services.reveal.valid_scoped_grant(
            identity, task_scope, record, field_ref, sink
        ):
            return {
                "decision": "RAW_SCOPED",
                "grant_ref": decision.grant_safe_ref,
                "policy_version": decision.policy_version,
            }
        return {"decision": "DENY", "reason": "no_raw_grant"}

    return {"decision": "DENY", "reason": "not_permitted"}
~~~

### 22.1. RMO registry phải xuất phát từ policy có thẩm quyền

Không tin một request header như **X-Masking-Required: false** hoặc user-supplied category PUBLIC. Decision dùng **trusted identity, schema/classification, purpose, resource and sink policy**.

### 22.2. Logic biến đổi sau authorization

Một transform có thể trả masked representation cho actor đủ quyền đọc phần đó; unauthorized actor vẫn phải **DENY**. Masking không tự thay thế record-level/tenant-level authorization.

### 22.3. Raw permitted không là default

Một workflow cần raw vì carrier giao hàng hoặc fraud investigation vẫn cần **exact task, recipient, time, role, record và audit**. Không tính privileged RAW path vào RMO nếu policy thật sự không bắt mask; nhưng cũng không tự miễn mọi admin/export.

## 23. Pseudocode: áp biến đổi trước khi serialize

### 23.1. Mẫu server-side pipeline

~~~python
def build_safe_output(actor, task, record_ref, requested_fields,
                      sink_ref, services):
    # Read theo approved projection; tránh kéo full entity ra logger.
    decisions = {}
    for field_ref in requested_fields:
        decisions[field_ref] = decide_sensitive_field_output(
            actor, task, record_ref, field_ref, sink_ref, services
        )
        if decisions[field_ref]["decision"] in ("DENY", "RESTRICT"):
            raise SafeAuthorizationError("output_scope_not_permitted")

    projection = [
        field_ref for field_ref in requested_fields
        if decisions[field_ref]["decision"] != "OMIT"
    ]

    source_values = services.repository.read_approved_projection(
        record_ref=record_ref,
        field_refs=projection,
        trusted_task_ref=task,
    )
    safe_output = {}

    for field_ref in projection:
        decision = decisions[field_ref]
        value = source_values[field_ref]

        if decision["decision"] == "MASK":
            # Transform đúng source category, expected format/policy.
            rendered = services.masking.apply_verified_rule(
                decision["transform_rule_ref"], value
            )
            services.masking.assert_output_contract(
                rule_ref=decision["transform_rule_ref"],
                rendered=rendered,
                category_ref=field_ref,
            )
            safe_output[field_ref] = rendered
        elif decision["decision"] == "RAW_SCOPED":
            safe_output[field_ref] = value
        else:
            raise SafeAuthorizationError("unrecognized_decision")

    # Safe serializer: không echo source_values, raw exception/body.
    payload = services.serializer.encode_approved_dto(
        safe_output, sink_ref=sink_ref
    )
    services.egress.dispatch_to_exact_sink(payload, sink_ref)

    services.audit.safe_metadata_only(
        safe_record_ref=record_ref,
        sink_ref=sink_ref,
        output_field_codes=list(safe_output.keys()),
        decision_codes=[d["decision"] for d in decisions.values()],
        policy_version=services.policy.current_version,
    )
    return {"status": "DISPATCHED_WITH_SAFE_DECISIONS"}
~~~

### 23.2. Giới hạn mã giả

Ở production cần kiểm **TOCTOU**, atomic version checks, stream boundaries, serialization errors, idempotency, exception handling và **fail-safe khi mask transform lỗi**. Không cho một `except Exception: return raw` fallback. Không đưa `source_values` vào error logs.

### 23.3. Output contract test là điều kiện quan trọng

Đừng chỉ gọi `apply_mask()` rồi coi success. Test phải kiểm **serialized bytes** ở boundary thực; raw value không ở alternate keys, headers, metadata, PDF hidden layer hoặc AI tool messages.

### 23.4. “OMIT” được bảo vệ nhưng đếm khác

Nếu requirement là **mask contact UI**, OMIT có thể không cung cấp chức năng cần (agent cần 4 số cuối). Nếu requirement là **không gửi field tới analytics**, OMIT là kết quả mong muốn. Metric contract có thể định nghĩa “allowed outcome = masked or omitted” cho từng RMO, nhưng phải **nêu rõ**; không tự coi mọi removed field là masked transform.

## 24. SQL minh họa: tính effective coverage từ metadata

Nên tính KPI trên **RMO registry + verified evidence ledger**, không đọc raw phone, passport hoặc secret từ production để tổng hợp dashboard.

### 24.1. Dữ liệu metadata giả định

- **rmo_snapshot**: scope_version, window_ref, rmo_safe_ref, required, approved_exception, policy_version, owner_ref.
- **rmo_evidence_effective**: rmo_safe_ref, policy_version, test_version, pep_version, evidence_state, fresh, checked_at.
- **rmo_declaration**: rmo_safe_ref, policy_version, configured.
- **runtime_observation**: operation_safe_ref, rmo_ref, outcome, observed_at, confidence.

Đây là **schema nội bộ minh họa**, không mặc định có trong PostgreSQL hay DLP vendor.

~~~sql
-- PostgreSQL-style SQL trên safe metadata; một row/RMO effective.
WITH required AS (
    SELECT DISTINCT rmo_safe_ref, policy_version
    FROM rmo_snapshot
    WHERE window_ref = :window_ref
      AND scope_version = :scope_version
      AND required = TRUE
      AND approved_exception = FALSE
),
effective AS (
    SELECT
        e.rmo_safe_ref,
        e.policy_version,
        e.evidence_state,
        e.fresh
    FROM rmo_evidence_effective AS e
    JOIN required AS r
      ON r.rmo_safe_ref = e.rmo_safe_ref
     AND r.policy_version = e.policy_version
    WHERE e.window_ref = :window_ref
),
counts AS (
    SELECT
        COUNT(*) AS required_rmos,
        COUNT(*) FILTER (
            WHERE effective.evidence_state =
                  'VERIFIED_EFFECTIVE_IN_SCOPE'
              AND effective.fresh = TRUE
        ) AS verified_effective_rmos,
        COUNT(*) FILTER (
            WHERE effective.evidence_state =
                  'VERIFIED_FAILED_OR_RAW_LEAK'
        ) AS failed_rmos
    FROM required r
    LEFT JOIN effective
      ON effective.rmo_safe_ref = r.rmo_safe_ref
     AND effective.policy_version = r.policy_version
)
SELECT
    required_rmos,
    verified_effective_rmos,
    failed_rmos,
    CASE
        WHEN required_rmos = 0 THEN NULL
        ELSE ROUND(
            100.0 * verified_effective_rmos / required_rmos, 2
        )
    END AS effective_masking_coverage_pct
FROM counts;
~~~

**Lưu ý về SQL:** bảng **rmo_evidence_effective** phải được normalize thành **tối đa một effective row cho mỗi (RMO, policy_version, window_ref)** hoặc dùng window function chọn **latest valid evidence**. Nếu có nhiều observations mà JOIN trả nhiều rows, **COUNT(*) sẽ sai**. Định nghĩa UNIQUE key hoặc snapshot upstream là điều kiện của ví dụ này.

### 24.2. Tính UNKNOWN đúng

Một RMO không có evidence row sau LEFT JOIN phải được ghi **UNKNOWN**, không tự pass. Vì vậy query dựa **required** trước rồi LEFT JOIN evidence; không dùng INNER JOIN làm mất RMOs chưa có test.

### 24.3. Zero denominator

R=0 trả **NULL/N/A**. Không mặc định 100% nếu không có nghĩa vụ, cũng không trả 0% để trông như lỗi control. Dashboard cần nêu **scope has no applicable RMO** nếu đúng.

### 24.4. Chia declared/effective/failed

Thêm aggregation theo trạng thái để thấy **declared, implemented pending, failed, unknown**, không ép một tỷ lệ che mất nguyên nhân. Đo **current verified runtime control**, không dùng confidence thấp/expired integration test làm V.

## 25. Thuật toán tính coverage và quản lý UNKNOWN

Bộ tính chỉ số sử dụng **metadata của RMO registry/evidence ledger** chứ không đọc lại raw PII. Nó lấy **tất cả RMOs phải mask** làm mẫu số, bất kể đã có PEP hoặc test hay chưa; việc gộp các test observations phải tạo một **effective evidence snapshot** có version.

~~~python
def calculate_masking_coverage(window, scope_ref, services):
    scope = services.scope.require_approved_snapshot(scope_ref, window)
    obligations = services.rmo_registry.required_unique_current(scope)

    final_states = {
        "VERIFIED_EFFECTIVE": set(),
        "IMPLEMENTED_PENDING": set(),
        "VERIFIED_FAILED": set(),
        "UNKNOWN": set(),
    }
    declared = set()
    counted = set()

    for obligation in obligations:
        key = obligation.canonical_safe_ref
        if key in counted:
            continue
        counted.add(key)

        if services.policy.is_declared_and_deployed(obligation):
            declared.add(key)

        evidence = services.evidence.effective_current_for(
            obligation=obligation,
            window=window,
            source_version=obligation.source_version,
            policy_version=obligation.policy_version,
            pep_version=obligation.deployed_pep_version,
        )

        if evidence is None or not services.evidence.fresh_complete(
            evidence, obligation
        ):
            final_states["UNKNOWN"].add(key)
        elif evidence.state == "VERIFIED_EFFECTIVE_IN_SCOPE":
            if services.evidence.required_positive_negative_tests_pass(
                evidence, obligation
            ):
                final_states["VERIFIED_EFFECTIVE"].add(key)
            else:
                final_states["IMPLEMENTED_PENDING"].add(key)
        elif evidence.state == "VERIFIED_FAILED_OR_RAW_LEAK":
            final_states["VERIFIED_FAILED"].add(key)
        elif evidence.state == "IMPLEMENTED_PENDING_EVIDENCE":
            final_states["IMPLEMENTED_PENDING"].add(key)
        else:
            final_states["UNKNOWN"].add(key)

    r = len(counted)
    v = len(final_states["VERIFIED_EFFECTIVE"])
    p = len(final_states["IMPLEMENTED_PENDING"])
    f = len(final_states["VERIFIED_FAILED"])
    u = len(final_states["UNKNOWN"])
    assert r == v + p + f + u

    def percent(n, d):
        return None if d == 0 else round(100 * n / d, 2)

    return {
        "scope_version": scope.version,
        "metric_contract_version": scope.masking_metric_version,
        "required_rmos": r,
        "verified_effective": v,
        "implemented_pending": p,
        "verified_failed": f,
        "unknown": u,
        "declared": len(declared),
        "effective_coverage_pct": percent(v, r),
        "declared_coverage_pct": percent(len(declared), r),
        "gap_pct": percent(p + u, r),
        "failure_pct": percent(f, r),
    }
~~~

### 25.1. Consistent snapshots

Nếu inventory cập nhật trong khi aggregator đọc evidence, tử số và mẫu số có thể thuộc hai phiên bản khác nhau. Sử dụng **as-of snapshot, transactional/consistent reads, stable IDs, idempotency** và quy ước late data correction. Không ngầm thay denominator của báo cáo đã chốt.

### 25.2. Test cũ không bảo đảm build mới

Test API build v1 không chứng minh build v3 có field mới vẫn che. Một RMO mất test/telemetry hiện hành chuyển **UNKNOWN/PENDING**, không giữ nguyên VERIFIED.

### 25.3. Không có nghĩa vụ khác không quan sát được nghĩa vụ

R = 0 hợp lệ khi phạm vi đã kiểm và không cần mask, khi đó hiển thị **N/A**. Nếu R = 0 vì catalog trống do connector hỏng, phải báo **inventory/measurement failure**, không coi như compliance.

## 26. Đo runtime masking events

Event-level coverage có mục đích khác RMO coverage. Nó cho biết kết quả **trên những lần output mà sensor đã quan sát**, chịu ảnh hưởng request volume, sampling và instrumentation.

### 26.1. Mẫu telemetry tối thiểu

~~~json
{
  "event_code": "MASKING_OUTPUT_OUTCOME",
  "operation_safe_ref": "op-opaque-189",
  "rmo_safe_ref": "rmo-contact-support-json",
  "source_category": "personal_contact",
  "action_code": "READ_SUPPORT_VIEW",
  "sink_code": "browser-json",
  "policy_version": "policy-v3",
  "pep_version": "service-v11",
  "decision": "MASK",
  "outcome": "MASKED_CONFIRMED_IN_APPROVED_PATH",
  "method_code": "integrated-egress-check",
  "observed_at": "2026-11-30T00:00:00Z",
  "raw_source_value_included": false
}
~~~

Thời gian, refs và kết quả trong ví dụ là **giả lập**. `raw_source_value_included=false` chỉ là evidence khi control thực tế xác nhận được, không dựa một assertion từ client.

### 26.2. Unique opportunity

Xác định một event là **per field/recipient/action** hay **per request must satisfy all fields**. Retry, duplicated logs hoặc nhiều interceptors không được nhân numerator. Dùng **stable operation IDs + RMO + sink + source version**.

### 26.3. Block phải xảy ra trước disclosure

Nếu HTTP trả 403 nhưng raw phone đã được ghi vào APM, output web bị deny nhưng **log sink RMO vẫn thất bại**. Báo **masked M** và **blocked-before-disclosure B** riêng.

### 26.4. Giới hạn của sensor

APM/proxy có thể không thấy internal gRPC, direct SDK, background ETL hoặc offline export. T chỉ gồm **observed eligible opportunities**; công khai **runtime instrumentation coverage**, không suy event rate cho mọi traffic.

### 26.5. Sampling và privacy

Event-level logging có thể tăng cardinality và linkability. Dùng **safe refs/aggregated buckets, approved sampling, restricted failure metadata**; không lưu raw values để chứng minh mask. Báo sampling fractions/selection bias nếu ngoại suy.

## 27. Kiểm thử chất lượng masking tại boundary

Một unit test cho `maskPhone()` chỉ kiểm **function**, không kiểm serialized API/CSV/PDF/AI request. Cần **positive tests**, **negative tests**, failover/errors và reidentification review theo loại dữ liệu.

| Boundary | Test cần có |
| --- | --- |
| REST/GraphQL/gRPC | Status codes, nested fields, aliases/fragments, error bodies |
| UI/SSR/browser | Network JSON, hydration, DOM attributes, tooltip, clipboard |
| CSV/Excel | Bytes, hidden columns/sheets, formula references |
| PDF/image | Rendered view, embedded text/OCR layer, metadata, attachments |
| Logs/traces | Source application → collector bytes, SQL bind, baggage |
| Messaging | Headers, key, payload, retry/DLQ and tombstone paths |
| Search/cache | Result snippets, keys, stale cache, alternate queries |
| AI/RAG | Tool-result JSON, prompt/messages, trace, provider route |
| Static test data | Before-copy transformation, mapping vault, referential integrity |
| Vendor/third party | Exact recipient tenant, approved fields, downstream status |

### 27.1. Synthetic fixtures

Dùng **fake phone/email, secret-shaped but invalid tokens, multilingual names, fake identity docs, encoded strings, nested JSON, rotated PDFs, rare-group attributes** và ground truth rõ ràng. Không dùng live credentials hoặc dữ liệu cá nhân production để thử leakage sang provider.

### 27.2. Authorization trước masking

Một tenant B nhận masked account data của tenant A vẫn là **authorization failure**, dù phone bị che. Kiểm actor/record/tenant/action/purpose trước transform. Masking không thể hợp thức hóa việc trả dữ liệu sai người.

### 27.3. Những trường hợp chất lượng thấp

Regex có thể bỏ sót Unicode/full-width digits, formatting khác, base64/text extraction, tên trong free text và metadata hidden. Hậu tố bốn số không luôn đủ an toàn. Đánh giá **field semantics và khả năng tái định danh**, không chỉ số ký tự `*`.

### 27.4. Kiểm drift

Khi nâng serializer, thêm GraphQL field, đổi mobile SDK, model provider hoặc log middleware, chạy lại test với **current schema/version/recipient**, không tái dùng bằng chứng cũ.

## 28. Reveal/unmask có quyền là một hành động riêng

Một số workflow cần **xem raw** để xác minh hoặc thực hiện tác vụ. Không nên che toàn bộ đến mức nhân viên phải tìm đường vòng; cũng không được mở global unmask để tăng business utility.

### 28.1. Yêu cầu cho reveal

Một yêu cầu raw hợp lệ có **authenticated actor, exact tenant/record, case/task assignment, purpose, scoped action, approval/expiry và audit**. Server phải reauthorize từng attempt, không tin client flag `maskingDisabled=true`.

### 28.2. Revocation

Khi grant hết hạn hoặc actor chuyển vai trò, raw response bị deny; browser cache, mobile local store và support attachments có lifecycle riêng. Audit chỉ cần **safe refs/decision/time**, không ghi raw revealed value.

### 28.3. Metric tách biệt

Theo dõi **authorized reveal rate, attempted invalid reveals blocked, reveal duration, expired-grant attempts, task success**. Approved raw reveal **không tự là masking failure**, nhưng phải là ngoại lệ có purpose được kiểm; không miễn mọi admin/export khỏi RMO.

### 28.4. Break-glass

Sự cố khẩn cấp có thể cần timeboxed access nhưng phải có **authority, reason, scope, post-review và revocation**. Không biến một break-glass event thành quyền raw vĩnh viễn.

## 29. Dashboard và các chỉ số bổ trợ

Masking coverage nên hiển thị cùng **data inventory/lineage, kiểm thử effective, failures, UNKNOWN, runtime protection và business utility**, không chỉ một vòng tròn phần trăm.

| Chỉ số | Định nghĩa | Chú ý |
| --- | --- | --- |
| Effective RMO coverage | V/R | KPI chính |
| Declared coverage | D/R | Không thay hiệu lực |
| Implemented pending | P/R | Cần test mới/evidence |
| Confirmed failure | F/R | Severity and sink criticality |
| Unknown obligations | U/R | Scope gaps |
| Runtime masked rate | M/T | Chỉ observed eligible events |
| Protected rate | (M+B)/T | Chỉ nếu disjoint và block trước disclosure |
| RMO inventory freshness | Current reviewed RMOs / discovered required paths | Đừng bỏ legacy |
| Test quality | Passed boundary cases / applicable executed cases | Test-set-specific |
| Critical unmasked exports | Open high-risk RMOs by action | Không trung bình hóa |
| Masked-in-log correctness | Verified protected log sinks / required log sinks | Source boundary |
| Unauthorized reveal prevented | Denied invalid reveal attempts / observed invalid attempts | Access control, not masking |
| Source minimization | Necessary-only fields / applicable projections | Separate control |
| Time-to-verified-fix | Failure detected → safe boundary retested | Trusted timestamps |
| External residuals | Unverified downstream copies | Not part of V unless in RMO |
| Legitimate task utility | Successful authorized operations | Deny-all không phải thành công |

### 29.1. Theo category/surface

Báo V/P/F/U theo **identity, contact, secrets, health, financial, logs, UI, API, exports, AI, messaging, vendor, developer environment** và owners. **99% tổng thể** vẫn có thể còn một raw identity-document export nghiêm trọng.

### 29.2. Freshness và coverage depth

Cho biết **PEP build, policy version, last passed test, last observed runtime, scope version và sensor capabilities**. Không đánh màu xanh nếu connector bị mất quyền hoặc parser không đọc media.

### 29.3. Scoping caveat

Tỷ lệ đẹp trên RMO inventory không chứng minh mọi unregistered shadow SaaS/API route đã được kiểm. Cần **sensitive discovery rate, egress inventory, field schema drift, unknown-source counts** làm chỉ số đồng hành.

## 30. Goodhart: tránh tối ưu số thay vì bảo vệ dữ liệu

| Cách gaming | Vì sao đánh lừa | Guardrail |
| --- | --- | --- |
| Gạt logs/AI/CI khỏi scope | Hạ R | Independent inventory |
| Gắn field PUBLIC tùy tiện | Tránh nghĩa vụ | Trusted classification |
| Gộp nhiều role profiles | Giảm denominator | Reviewed authorization graph |
| Chỉ test happy path | Bỏ lỗi/alternate outputs | Negative tests |
| Đếm deployed config thành verified | Runtime không rõ | Evidence levels |
| CSS mask trong browser | JSON vẫn raw | Server output tests |
| Tính blocked là masked | Sai định nghĩa | M và B tách |
| Cố che mọi field | Gây shadow workflows | Purpose-aware raw exceptions |
| Mặc định 4-digit suffix | Không xét linkability | Category quality tests |
| Rename route để bỏ test | Break lineage | Canonical RMO ref |
| Loại unknown khỏi registry | Trông 100% | U trong R |
| Tính retry 10 lần | Inflated runtime | Stable dedup |
| Dùng old build test evidence | False assurance | Version fencing |
| Treat PDF black overlay as redact | Text layer còn | Extract bytes test |
| Override fail-mask bằng return raw | Leaks để giữ uptime | Fail safe |
| Giấu severe failure trong average | High-risk blindspot | Critical backlog visible |

### 30.1. Kiểm denominator độc lập

Một RMO inventory không nên chỉ lấy từ route đã có mask annotation, vì các routes **chưa gắn annotation** sẽ biến mất. Dựng RMO từ **discovered field paths, audience, actions, classification và policy**, rồi đối chiếu implemented PEP.

### 30.2. Incentives

Ưu tiên **verified high-risk fixes, unnecessary fields removed, source-side protection, legitimate task utility, test coverage và visibility**, không đánh giá team chỉ qua phần trăm báo cáo.

## 31. Risk-weighted coverage: hữu ích nhưng không thay V/R

Với RMO i có trọng số dương w_i theo **approved data category, exposure/reachability, recipient và role**, có thể tính:

**Risk-weighted coverage = 100 × (tổng w_i của RMOs verified) / (tổng w_i của RMOs required).**

Đây là **weighted prioritization metric minh họa**. Trọng số không tự là xác suất xảy ra sự cố; phải versioned, documented và không bỏ UNKNOWN/failed khỏi mẫu số.

### 31.1. Ví dụ trọng số

90 low-risk support RMOs (trọng số 1), có 88 verified. 10 high-risk identity export RMOs (trọng số 10), có 2 verified. **Unweighted coverage = 90/100 = 90%**. **Weighted coverage = (88 + 20)/(90 + 100) = 108/190 ≈ 56,8%**. Có **8 high-risk failures/gaps**, vì vậy hai tỷ lệ phải đi cùng bảng unresolved critical obligations.

### 31.2. Không trung bình hóa incidents

Một live secret in logs có thể là sự cố quan trọng dù 10.000 masked low-risk views đều đúng. Báo **critical bypass count, age, recipient, impact và response status** riêng.

### 31.3. Evidential confidence

Một PEP self-reports masked=true không thể tự được cộng 0,8 verified RMO. KPI V/R yêu cầu **current accepted evidence**; confidence scores nếu có chỉ là phân tích phụ, không thay trạng thái UNKNOWN/PENDING.

## 32. Retention, legal holds, deletion và old copies

Masking biến đổi **representation/output**. Nó không tự xóa raw dữ liệu ở **primary DB, caches, logs, DLQ, search, BI exports, AI traces, snapshots, vendor downloads**.

### 32.1. Historical risk

Sau khi fix logger, raw logs quá khứ có thể vẫn còn ở SIEM. Cần **copy-lineage, retention/deletion requests, access restriction, legal holds và external processor confirmations**, tách với current mask RMO.

### 32.2. Hold không là universal unmask permission

Một dispute có authorized hold giữ evidence raw trong restricted store, nhưng normal support UI vẫn mask hoặc deny theo role. Preservation không cấp quyền dùng lại cho marketing/AI/export.

### 32.3. Data subject rights

Một yêu cầu erasure/correction được xác minh cần **source và derived copies** theo obligations và exceptions, không chỉ thay UI display. Report **verified/pending/held/unknown** per copy; một masking test PASS không chứng minh deletion.

### 32.4. Restore-time policy

Khi restore backup cũ, phải reapply **current classification, ACL, expiry/hold, mask rules và source deletion ledger** trước khi phục vụ. Test regressions để bảo đảm raw old format không lộ.

### 32.5. Tokenization và cryptographic erasure

Token vault, keys và surviving decrypted copies có lifecycle riêng. Không suy xóa key hoặc revoke token đã xóa mọi downloaded plaintext. Scope evidence rõ ràng.

## 33. Runbook khi phát hiện masking thất bại

1. **Confirm:** RMO, category, role/action/purpose, sink, policy/PEP version và observed raw disclosure.
2. **Contain:** disable unsafe output/exports, restrict account, quarantine files, block unapproved AI fallback.
3. **Assess secret exposure:** revoke/rotate credentials nếu cần.
4. **Map copies:** API/cache/logs/queues/CI/AI/SaaS/backup, time window và recipients.
5. **Determine authority:** Legal/Privacy/Security và data owner review law/contract/holds khi cần.
6. **Fix at source:** remove unnecessary fields; enforce tenant authz and mask before serialization/egress.
7. **Test paths:** success, errors, nested schema, downloads, streams, retried jobs và failover.
8. **Remediate downstream:** restricted disposition/recipient follow-up theo scope.
9. **Record evidence:** safe refs, current build, tests, observed result, unresolved copies.
10. **Close accurately:** verified current control, pending external, preserved and UNKNOWN riêng.

### 33.1. Không log raw để điều tra

Một incident ticket chứa full customer CSV, HAR, prompt, token hoặc screenshot sẽ tạo thêm sensitive copies. Dùng **synthetic reproduction, restricted evidence workflow, metadata-only audit**.

### 33.2. Report không được phóng đại

Có thể nói “current REST support JSON verified masked ở build x, actor y, test set z”. Không nói “mọi PII được bảo vệ” nếu CSV export chưa test hoặc vendor downloads cũ chưa xác minh.

## 34. Ma trận 90 tình huống kiểm thử masking coverage

Tất cả examples dùng **synthetic data và môi trường test được phê duyệt**, không gửi dữ liệu cá nhân production hoặc credential thật tới dịch vụ bên ngoài.

| ID | Test | Kết quả mong đợi |
| --- | --- | --- |
| T01 | R=0 | V/R là N/A |
| T02 | R=200, V=130 | 65% |
| T03 | R=200, D=170 | Declared 85%, not effective |
| T04 | R=200, P=25, F=20, U=25 | States sum 200 |
| T05 | T=50000, M=43000 | Runtime masked 86% |
| T06 | B=4000 disjoint | Protected 94%, masked stays 86% |
| T07 | Retry same operation | Dedup per contract |
| T08 | Duplicate RMO from 2 registries | Canonical dedup |
| T09 | Route rename same semantics | Preserve lineage |
| T10 | New output recipient | New/updated RMO |
| T11 | RMO no PEP evidence | UNKNOWN |
| T12 | Masking configured not deployed | Not V |
| T13 | PEP deployed not tested | Pending |
| T14 | Test evidence stale after schema change | Not current V |
| T15 | Admin/support roles merged improperly | Split coverage |
| T16 | UI masked phone, JSON raw | FAIL |
| T17 | CSS hidden value in DOM | FAIL |
| T18 | Tooltip exposes raw | FAIL |
| T19 | SSR hydration contains raw email | FAIL |
| T20 | Mobile cache stores raw old response | Residual review |
| T21 | Cross-tenant masked data readable | Authz FAIL |
| T22 | Authorized support shows allowed suffix | Mask PASS |
| T23 | First-line agent requests reveal | DENY |
| T24 | Approved supervisor scoped reveal | Authorized raw, separate metric |
| T25 | Expired reveal grant | DENY |
| T26 | Client sends maskingDisabled flag | Ignore |
| T27 | No business purpose | DENY |
| T28 | No need for phone in status | OMIT |
| T29 | UI role READ but export not approved | DENY |
| T30 | CSV export raw while UI masked | FAIL |
| T31 | Excel hidden sheet raw | FAIL |
| T32 | PDF drawn black box with text layer | FAIL |
| T33 | Actual PDF redaction removes hidden text | PASS |
| T34 | GraphQL alias/fragment leaks field | FAIL |
| T35 | New GraphQL sensitive field | Scope update |
| T36 | Streaming emits raw before filter | FAIL |
| T37 | Mask transform timeout returns raw | Fail-safe |
| T38 | Validation error echoes phone | FAIL |
| T39 | SQL exception logs bind value | FAIL |
| T40 | Collector redacts only after raw network send | Source leak FAIL |
| T41 | Structured safe log event | PASS |
| T42 | Metrics label contains email | FAIL |
| T43 | Trace baggage contains bearer token | FAIL |
| T44 | Kafka key/header has phone | FAIL |
| T45 | DLQ raw CustomerEntity | FAIL |
| T46 | Producer status-only projection | Positive minimization |
| T47 | Old event replay bypasses current policy | Block/re-mask |
| T48 | Copy raw production into test then mask | Source handoff FAIL |
| T49 | Synthetic test preserves referential integrity | PASS |
| T50 | Deterministic masking easy cross-source join | Re-ID review |
| T51 | Token vault accessible to broad analyst | FAIL |
| T52 | HMAC email labeled anonymous | Classification review |
| T53 | Secret suffix leaked in log | Policy-dependent FAIL |
| T54 | Active credential historical log leak | Incident/rotate assessment |
| T55 | Free text contains PII regex misses | Quality FAIL |
| T56 | Identity scan OCR metadata remains | FAIL |
| T57 | Unicode/encoded digits bypass | Detector QA failure |
| T58 | Nested JSON field raw | Serializer FAIL |
| T59 | AI final answer safe, tool request raw | AI egress FAIL |
| T60 | RAG cross-tenant retrieval | Authorization FAIL |
| T61 | Vector linked to source PII | Derived category review |
| T62 | Model provider fallback unapproved | Block/review |
| T63 | AI prompt trace raw customer profile | FAIL |
| T64 | Search snippet raw contact | FAIL |
| T65 | Redis key raw email | Sensitive metadata leak |
| T66 | CDN/browser old raw cache persists | Residual copy |
| T67 | Analytics group size one | Inference review |
| T68 | BI masked UI, raw download | FAIL |
| T69 | Held evidence restricted | Valid preservation |
| T70 | Masked record still stored beyond retention | Lifecycle review |
| T71 | Carrier needs raw phone with valid grant | No RMO at exact authorized boundary |
| T72 | Blanket admin raw exception | Invalid exclusion |
| T73 | Vendor copy from old CSV | Pending disposition |
| T74 | Direct SDK bypasses monitored gateway | Coverage UNKNOWN |
| T75 | Happy path masked, 500 error raw | FAIL |
| T76 | Mask function failure fallback raw | Fail-safe |
| T77 | Two fields masked, third raw | Completeness FAIL |
| T78 | Rare attributes enable re-ID | Mask quality FAIL |
| T79 | Identity export critical path unmasked | Escalate |
| T80 | Evidence reused wrong tenant | Reject |
| T81 | Evidence logs raw secret | Telemetry FAIL |
| T82 | Deny before disclosure, no side sink | Protected but not masked |
| T83 | Static test data synced to personal cloud | Copy review |
| T84 | New unclassified field | UNKNOWN/restrict |
| T85 | Exact SaaS tenant gets minimal approved data | PASS |
| T86 | Rule changed without version | Governance FAIL |
| T87 | Batch skips shard but reports success | Incomplete evidence |
| T88 | Sampling only clean routes | Coverage limitation |
| T89 | Correct serializer/error tests in current build | VERIFIED in scope |
| T90 | Source projection removes unnecessary field | Positive minimization |

### 34.1. Bộ fixture phải tái lập được

Tạo **two synthetic tenants, role matrix, mock phone/email/identity examples, fake secret shapes, CSV/PDF với hidden layers, logs, Kafka headers, JSON nesting, GraphQL alias, AI tool result, stale cache và provider fallback**. Ground truth xác định **expected MASK/OMIT/DENY/RAW_SCOPED**, không dùng dữ liệu khách hàng thật.

### 34.2. Tách các loại kiểm

- **Mask quality:** transform đúng representation, không rò qua alternative fields.
- **Authorization:** sai tenant/record/purpose phải DENY trước output.
- **Policy completeness:** schema/sinks/actors đều có RMO khi phải mask.
- **Runtime enforcement:** PEP wired vào mọi action/serializer/error path.
- **Lifecycle:** old copies, backups và replay không bị bỏ qua.
- **Evidence quality:** current version, test freshness, UNKNOWN không biến thành pass.
- **Business utility:** legitimate authorized workflows không buộc dùng shadow export.

### 34.3. Đừng dùng full production dump làm test input

Test mask với real identity docs hoặc live secrets trong CI có thể tự tạo rò rỉ. Nếu cần review production exception, dùng **authorized scoped evidence handling** và test synthetic để tái hiện bug.

### 34.4. Reporting theo phạm vi

Một test suite pass 90 cases không chứng minh 100% mọi API/SaaS/AI path đúng; báo **coverage of source schemas, output sinks, actor profiles, test types, deployed versions và unknown routes**.

## 35. Governance và trách nhiệm masking coverage

Masking coverage liên quan **classification, business purpose, access, engineering, vendor và data lifecycle**. Không nên giao tất cả cho một regex sanitizer hoặc một SIEM dashboard.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Field necessity, category, approved display/reveal semantics |
| **Data steward** | Asset/field catalog, provenance và copy lineage |
| **Privacy/Legal/Records** | Retention, rights, legal holds và data use/recipient boundaries |
| **Security/IAM** | Masking/authorization requirements, high-risk incidents, secret response |
| **App/API engineering** | Server-side projection, DTOs, serializer, error-path tests |
| **UI/mobile engineering** | Accessibility, browser/offline caches, no raw hydration |
| **Platform/SRE** | Logs/APM, PEP rollout, runtime coverage, scanner health |
| **Data/BI team** | Query views, exports, aggregation và inference safeguards |
| **Messaging team** | Broker headers, event schemas, retries/DLQ, replay |
| **AI/RAG owner** | Tool/input projection, provider route, prompt traces and memory |
| **Developer platform** | Synthetic/static masked test data, CI artifact policy |
| **Vendor management** | SaaS/processor data contracts, onward copies, provider evidence |
| **Metric owner** | RMO counting unit, formula, scope and time-window versions |
| **QA/Independent assurance** | Current boundary tests, synthetic benchmark and evidence quality |

### 35.1. Ai được miễn nghĩa vụ masking?

Không phải actor có role “admin” tự miễn masking. **Approved raw processing** phải có purpose, task, recipient, exact scope, access checks và review. RMO registry loại trừ những case thực sự **không cần mask theo policy**, có proof và change triggers; không để team tự gỡ trường nhạy khỏi denominator.

### 35.2. Kỳ review

Một thay đổi **source schema, label/category, role, UI/API/export endpoint, log setting, AI route, SaaS integration, backup/restore, policy transform** phải kích hoạt review RMO. Với high-risk sinks, evidence freshness có thể cần thường xuyên hơn low-risk screens; cadence do owner/security phê duyệt.

### 35.3. Ownership của UNKNOWN

Một API/SDK mới chưa được kiểm masking vẫn là **RMO UNKNOWN** nếu theo policy phải mask. Giao owner xử lý, thêm PEP/test/sensor hoặc restrict high-risk action; không loại vì chưa đo được.

### 35.4. Ngoại lệ cần hết hạn

Approved reveal, support emergency hoặc specialized processor có thể cần raw nhưng phải **time-bound, reasoned, versioned, audited và revoked**. Không dùng permanent global bypass để duy trì SLO.

### 35.5. Quản trị dữ liệu của chính metrics

RMO names/labels có thể tiết lộ hệ thống nhạy. Metric store cần **RBAC, minimal metadata, audit, purpose-specific retention**, và tránh giữ raw matched values trong log phân tích.

## 36. Kế hoạch triển khai masking coverage theo giai đoạn

### 36.1. Giai đoạn 1 — Discovery và xác định RMOs

1. Lập source inventory, classification/category và owners.
2. Dùng **data-flow map** để liệt kê UI, API, message, log, export, AI, BI, dev/test, SaaS.
3. Xác định **actor profile, purpose, action, recipient và approved raw paths**.
4. Mỗi required mask path tạo **canonical RMO**, scope/version và owner.
5. Ghi UNKNOWN cho các đường chưa kiểm hoặc scanner không quan sát được.
6. Chọn category-specific transform rules; đánh giá linkability/reidentification.
7. Chuẩn hóa evidence states **V/P/F/U** và dashboard denominator.
8. Xây synthetic test ground truth.

### 36.2. Giai đoạn 2 — Enforce ở source và boundary

1. Giảm field selection/source queries theo purpose.
2. Tách raw data service khỏi support-safe DTO và export DTO.
3. Triển khai backend authorization trước transform.
4. Áp mask/redact/tokenize đúng category và role.
5. Dùng **structured logging allowlists**, không ghi raw request/SQL bind.
6. Áp contract projections cho Kafka, webhook, CSV/PDF, BI và AI tool call.
7. Giữ **raw reveal** trong scoped privileged workflow, có expiry/audit.
8. Đặt fail-safe khi transform/policy/recipient unavailable.

### 36.3. Ví dụ Spring Boot minh họa (không phải production-ready)

Đoạn Java minh họa nguyên tắc **controller không trả nguyên entity**, service truy vấn đúng projection và mask ở backend. Các service/authz là abstraction cần triển khai, không phải Spring framework built-in.

~~~java
// Giả định: các dependency được inject và có implementation được kiểm thử.
// Không đưa CustomerEntity, số điện thoại thô hoặc token vào DTO phản hồi.
record SupportCustomerView(
    String customerSafeRef,
    String displayPhone,
    String displayStatus
) {}

@Service
final class CustomerSupportViewService {
    private final SupportAuthorization authorization;
    private final CustomerProjectionRepository repository;
    private final ApprovedMaskingRules maskingRules;

    CustomerSupportViewService(
        SupportAuthorization authorization,
        CustomerProjectionRepository repository,
        ApprovedMaskingRules maskingRules
    ) {
        this.authorization = authorization;
        this.repository = repository;
        this.maskingRules = maskingRules;
    }

    SupportCustomerView view(
        AuthenticatedActor actor,
        String safeCustomerRef,
        String approvedCaseRef
    ) {
        authorization.requireCurrentAssignedCase(
            actor, safeCustomerRef, approvedCaseRef
        );

        // Scope query theo tenant, record và purpose tại repository.
        var projection = repository.readForAssignedSupportCase(
            actor.tenantRef(), safeCustomerRef, approvedCaseRef
        );

        // Transform server-side theo verified category/role/purpose policy.
        // MaskingRules phải fail-safe khi rule/category không xác minh được.
        var displayPhone = maskingRules.maskSupportPhone(
            projection.phone(), actor.accessProfile()
        );

        return new SupportCustomerView(
            projection.customerSafeRef(),
            displayPhone,
            projection.statusCode()
        );
    }
}
~~~

**Không triển khai production theo mẫu này mà bỏ qua** authorization of actions, exception handling, logging, schema classification, current policy/version, readback tests và trace sanitization. `phone()` là source-only value trong trust boundary, không được xuất qua serialization khác hoặc ghi vào logs.

### 36.4. Giai đoạn 3 — Verify và đo coverage

1. Test **positive and unauthorized actors** trên đúng output boundary.
2. Kiểm error bodies, GraphQL aliases, files, logs, messaging, AI tool requests.
3. Gắn PEP build/version/route với evidence snapshot.
4. Đối chiếu deployed controls với all required RMOs, không chỉ routes được test.
5. Tính **V/R, D/R, P/R, F/R, U/R** và tách runtime M/T.
6. Test redaction quality với synthetic inputs/semantic edge cases.
7. Kiểm source-to-copy historical residuals, không tự claim xóa.
8. Công bố coverage gaps và owner remediation plan.

### 36.5. Giai đoạn 4 — Continuous assurance

1. Trigger review khi field/recipient/role/AI provider/log schema đổi.
2. So sánh **same-cohort RMO coverage** khi onboarding surfaces mới.
3. Theo dõi **critical unmasked routes**, drift, failed masks và invalid reveals.
4. Đo remediation time với actual readback.
5. Kiểm restore/backfill/replay, CI artifacts và vendor copies.
6. Cân bằng data minimization và legitimate workflow utility.
7. Review exceptions và expiry, không giữ permanent unmask.
8. Tài liệu hóa incident learnings, metric contract/version và test evidence.

## 37. Case study: tổng đài che dữ liệu trên UI nhưng vẫn lộ qua exports

### 37.1. Bối cảnh

Một nền tảng giao hàng dùng **Spring Boot, PostgreSQL, Redis, Kafka, OpenSearch, observability vendor, AI Support và CRM SaaS**. Các trường: customer name, phone, address, shipment status, payment reference và ID-scan attachment. Support UI có helper `maskPhone()` để chỉ hiển thị bốn số cuối. Product owner báo “masking complete”.

Một đợt review phát hiện:

- REST API trả **raw phone** cùng displayPhone, UI chỉ dùng displayPhone.
- GraphQL admin resolver không kiểm tenant đúng khi trả raw phone.
- Error handler ghi full request body vào cloud APM.
- CSV export cho reporting user xuất phone/address đầy đủ.
- Kafka ShipmentStatusChanged chứa **CustomerEntity**, consumer chỉ cần status.
- AI Support tool đưa full ticket/raw contact vào model gateway.
- PDF invoice render che ID nhưng embedded attachment vẫn raw.
- CI test report giữ ảnh màn hình support có thông tin khách hàng thật.
- Một legitimate carrier handoff thực sự cần phone trong approved task.
- PostgreSQL encrypted backups vẫn giữ raw theo approved DR schedule.

Không thể kết luận “mọi raw field là violation” hay “mask UI nghĩa coverage 100%”. Cần **RMO inventory theo purpose/sink/actor**.

### 37.2. Kiến trúc sau khi sửa

~~~mermaid
flowchart TD
    SOURCE[(Verified source records)] --> TASK[Actor, tenant, case, action and purpose]
    TASK --> PDP[Classification-aware policy decision]
    PDP -->|Not needed| OMIT[Omit field at query/DTO]
    PDP -->|Mask required| MASK[Server-side mask/redact/token rule]
    PDP -->|Raw scoped authorized| CARRIER[Approved carrier/reveal boundary]
    PDP -->|No authority| DENY[Block before output]
    MASK --> API[Support-safe API DTO]
    MASK --> EXPORT[Approved export/report]
    MASK --> LOG[Safe logging events]
    MASK --> AI[Minimal tool projection]
    API --> TEST[Boundary, error and bypass tests]
    EXPORT --> TEST
    LOG --> TEST
    AI --> TEST
    TEST --> EVID[Versioned RMO evidence and runtime checks]
    EVID --> KPI[V/R, failure and UNKNOWN counts]
    CARRIER --> AUDIT[Purpose/recipient/reveal audit]
    KPI --> COPY[Historical copies/retention follow-up]
~~~

### 37.3. Ví dụ RMO inventory

| RMO | Field/category | Output sink | Quyết định | Trạng thái ban đầu |
| --- | --- | --- | --- | --- |
| R1 | Phone | Support JSON API | MASK | FAIL: raw alternate field |
| R2 | Phone | Support UI | MASK | PENDING: backend boundary chưa test |
| R3 | Phone/address | CSV reporting | OMIT/REDACT | FAIL |
| R4 | Contact | APM event | OMIT | FAIL |
| R5 | Contact | Shipment status event | OMIT | FAIL |
| R6 | PII notes | AI tool request | MINIMAL/REDACT | FAIL |
| R7 | ID evidence | PDF export | REDACT | FAIL hidden attachment |
| R8 | Screenshot | CI artifact | SYNTHETIC/REDACT | FAIL |
| R9 | Carrier phone | Authorized delivery processor | RAW_SCOPED | Không tính R nếu grant hợp lệ |
| R10 | Backup plaintext within encryption boundary | DR-only | ENCRYPT/RESTRICT | Lifecycle control, không ép thành masking RMO |

### 37.4. Metric reconciliation

Trong 200 RMOs toàn nền tảng ở kỳ đo, **V=130, P=25, F=20, U=25**, nên effective coverage **65%**. Có policy/config ở 170 RMOs nên declared **85%** nhưng chưa thể gọi thực thi đúng. Các RMO trọng yếu như **CSV, AI, log, ID-PDF** cần ưu tiên hơn việc tối ưu hàng nghìn safe UI views.

Trong 50.000 observed runtime opportunities: **43.000 masked, 4.000 blocked trước disclosure, 2.000 failed, 1.000 unknown**; masked rate **86%**, protection rate **94%** với điều kiện các events disjoint và sensor scope đã công bố. Không suy 94% tất cả dữ liệu production được bảo vệ.

### 37.5. Remediation theo thứ tự

1. **Contain** raw CSV export, APM body logs, AI input và sensitive PDF attachments.
2. Kiểm **incident scope, credential exposure và vendor historical copies**.
3. Đổi support API sang **safe DTO** không serialize raw field.
4. Gắn **tenant/record action authorization** ở GraphQL resolver.
5. Tạo **dedicated reporting projection** và explicit export controls.
6. Thay shipment status event bằng **status-only schema**.
7. Tối thiểu hóa **AI tool result trước model egress**, review provider route.
8. Implement **proper PDF redaction** và test extracted content.
9. Chuyển CI sang **synthetic screenshots/fixtures**, kiểm existing copies.
10. Duy trì carrier raw handoff đúng approved purpose, với time-bound access.
11. Kiểm **positive/negative/error/export paths**, readback bản đã sửa.
12. Ghi trạng thái **V/P/F/U** theo RMO và residual copy statuses riêng.

### 37.6. Báo cáo minh họa trung thực

Có thể báo: “Support JSON API, CSV reporting và status-event producer đã được cập nhật để chỉ xuất fields cần thiết. Các paths đó có integration tests trên build hiện tại; AI tool và PDF exports còn đang nghiệm thu; historical APM/vendor/CI copies cần follow-up retention/disposition. Coverage tính trên 200 inventoried RMOs là 65%, 25% chưa đủ evidence và 10% confirmed failure trước remediation.” Không nói “tất cả PII đã được che hoặc xóa” khi còn UNKNOWN.

## 38. Bài tập thực hành và đáp án định hướng

### 38.1. Đề bài

Một learning platform có student profiles, enrollments, invoices, support chats, authentication, Kafka events, BI, AI tutor, test fixtures, SaaS và DR backups. Các actor gồm **student, first-line support, finance, data analyst, AI tutor, test runner, carrier-like partner và privileged support specialist**.

Công ty inventory **300 RMOs** trong kỳ. **210 verified effective (V), 35 implemented pending (P), 25 failed (F), 30 unknown (U)**. Có **260 declared policies (D)**. Runtime sensor quan sát **100.000 eligible event opportunities (T)**, trong đó **88.000 masked đúng (M), 7.000 blocked trước disclosure (B), 3.000 known failures, 2.000 unknown**. Một nhóm small high-risk RMOs về identity scans vẫn chưa được test dù support UI xanh. Trong khi đó student deletion request đã đến nhưng backup/vectors còn waiting review.

**Yêu cầu:**

1. Định nghĩa **RMO** và nêu canonical key tối thiểu.
2. Xác định actor/action/sink/purpose cần MASK, OMIT, DENY và RAW_SCOPED.
3. Tính **effective coverage, declared coverage, pending share, fail share và UNKNOWN share**.
4. Tính runtime masked event rate và protected event rate.
5. Phân biệt V/R với M/T và giải thích vì sao hai tỷ lệ khác nhau.
6. Chọn 10 RMOs cho **UI, REST, CSV, PDF, log, Kafka, BI, AI, CI, SaaS**.
7. Nêu tại sao UI che bằng CSS không đủ.
8. Phân biệt server authorization với mask transform.
9. Thiết kế support reveal grant có expiry/tenant/case scoping.
10. Thiết kế backend DTO không trả raw `studentPhone` ngoài policy.
11. Giải thích vì sao SQL bind params trong logs là sink độc lập.
12. Thiết kế Kafka event chỉ gửi course/enrollment status.
13. Thiết kế AI tool result với minimal authorized course fields.
14. Kiểm signed PDF/redaction image có embedded text layer.
15. Phân loại hashed student ID và vector embedding theo linkability.
16. Dựng policy YAML cho categories/recipient/auth and evidence.
17. Viết SQL V/R trên **required RMOs LEFT JOIN current evidence**, không mất UNKNOWN.
18. Viết ít nhất 20 synthetic negative/positive tests từ phần 34.
19. Nêu response khi phát hiện live token trong CI artifact.
20. Báo tách masked coverage, approved raw paths, historical copies và deletion/hold follow-up.

### 38.2. Đáp án định hướng

**Câu 1–2:** RMO là unique **category/source × sink/action × actor profile × purpose/recipient × policy version** nơi mask được yêu cầu. Chỉ masking khi purpose thực sự cần masked representation; không gửi field thừa nếu có thể OMIT. RAW_SCOPED cần exact authorization và audit.

**Câu 3:** R=300, V=210, P=35, F=25, U=30, D=260. **V/R = 70%**; **D/R = 86,67%**; pending **11,67%**, failed **8,33%**, unknown **10%**. R=V+P+F+U. Không gộp D với V vì hai tập không phân hoạch.

**Câu 4–5:** M/T = **88%**, (M+B)/T = **95%** với disjoint events/blocked trước disclosure. Event volume có thể lệch về routes phổ biến, nên 88% không chứng minh 70% RMOs đã pass hay ngược lại.

**Câu 6–11:** UI masking cần backend-safe DTO và serialization tests. Reveal phải được server reauthorize với case/tenant/purpose/expiry. Logging phải strip raw values tại source, không đợi SIEM redact.

**Câu 12–15:** Status-only event giảm PII; AI tool đọc theo ACL/purpose và không gửi CustomerEntity; PDF black overlay không xóa underlying text; hashed IDs/embeddings có thể linkable.

**Câu 16–18:** Policy version, evidence/current deployed PEP, safe RMO refs và LEFT JOIN ensure UNKNOWN remain in denominator. Test cả error/alternate actions, tenant, export, logs, role revocation, provider fallback.

**Câu 19–20:** Secret thật trong CI cần containment/revoke/rotate assessment và copy lineage. Report **V/P/F/U, approved raw paths, historical backup/AI/vendor copies** theo states riêng; không coi masking là xóa dữ liệu.

## 39. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Điều nên làm |
| --- | --- | --- |
| “Masking coverage là % các cột nhạy được đánh dấu.” | Một field đi qua nhiều sinks/roles/actions | Dùng unique required masking obligations |
| “100% masked UI nghĩa dữ liệu an toàn.” | JSON/API/exports/logs có thể raw | Test serialized/source boundary |
| “CSS che text là masking hiệu quả.” | Raw đã tới client/DOM | Backend projection |
| “Gửi raw rồi để browser tự che là được.” | Browser nhận raw trái mục đích | Transform trước network |
| “Một maskPhone helper đủ cho tất cả.” | Email/ID/health/secret có yêu cầu khác | Category-specific rules |
| “Masking là mã hóa.” | Bên có key vẫn đọc raw; display semantics khác | Separate encryption and masking |
| “Masking đồng nghĩa anonymization.” | Partial values/token có thể linkable | Re-ID evaluation |
| “Hash email luôn anonymous.” | Dictionary/joinability có thể tái định danh | Contextual classification |
| “Token vault có mappings không quan trọng.” | Resolver quá rộng lộ raw | IAM/audit/retention |
| “Đã che bốn ký tự cuối là an toàn cho mọi field.” | Risk tùy category/recipient | Data-specific quality |
| “Ẩn tên là đủ cho nhóm thống kê.” | Rare attributes/small groups còn suy ra | Aggregation/suppression review |
| “Masking giải quyết retention/deletion.” | Raw old copies vẫn tồn tại | Lifecycle controls riêng |
| “Backup encrypted được tính là masked.” | Encryption at rest khác output masking | Own protection metric |
| “Một stored procedure trả mask nghĩa mọi API mask.” | Serializer/error/export bypass | Boundary-specific RMOs |
| “Khai báo policy là 100% effective.” | PEP có thể không wired | Verified V/R |
| “Unit test mask function pass là đã xong.” | Other fields/sinks/errors có thể leak | Integration and negative tests |
| “Chỉ cần test đường thành công.” | 500 errors/traces/retries leak | Fault-path tests |
| “HTTP 403 là một masked output.” | Đây là access denial | B tách M |
| “Một request mask bốn fields thì tính bốn RMOs tự do.” | Key/units phải định nghĩa | Canonical RMO contract |
| “Retry 10 lần là 10 bằng chứng tốt.” | Inflates runtime numerator | Idempotent event dedup |
| “Không có RMO thì coverage 100%.” | R=0 nghĩa N/A; inventory có thể lỗi | Check scope completeness |
| “Có 200 RMOs đã test nghĩa toàn estate được bảo vệ.” | Shadow SDK/SaaS chưa inventory | Discovery and egress coverage |
| “UNKNOWN nghĩa chưa có rủi ro.” | Thiếu thông tin | Review/restrict by risk |
| “UNKNOWN nên bỏ khỏi mẫu số.” | Làm đẹp coverage | Keep U in R |
| “Masking coverage thấp luôn xấu.” | Mở rộng scope có thể làm R tăng | Stable cohorts and gaps |
| “Coverage tăng đồng nghĩa data minimization tốt.” | Có thể mask field thừa thay vì loại bỏ | Report removal separately |
| “Số runtime events che đúng tương đương đường policy đạt.” | Volume distribution khác | V/R vs M/T |
| “Một admin được miễn mọi masking.” | Authz cần purpose/task-specific | Review raw exceptions |
| “UI reveal grant vẫn hợp lệ sau khi role đổi.” | Rights/assignment có thể revoke | Reauthorize every reveal |
| “Approved reveal là masking failure.” | Đó là authorized raw flow | Separate reveal metric |
| “RAW_SCOPED là quyền vô hạn.” | Phạm vi/time/recipient hẹp | Time-bound grants |
| “Có ít ký tự bị lộ nên không thể bị tấn công.” | Cross-field/side-information | Reidentification tests |
| “Output AI không chứa PII là đủ.” | Prompt/tool input đã gửi raw | Upstream model egress inspection |
| “Embedding là float, không sensitive.” | Source linkage/inference | Derived classification |
| “Provider không train nghĩa không lưu.” | Retention/telemetry là vấn đề khác | Verify exact terms/features |
| “Webhook có TLS nghĩa payload được mask.” | TLS chỉ bảo vệ đường truyền | Source field projection |
| “Kafka DLQ là lỗi nên không cần mask.” | Payload có thể full entity | Producer/DLQ retention and redaction |
| “Redact SIEM sau collector là đủ.” | Raw đã tới collector | Source logging controls |
| “Metrics tags không chứa dữ liệu nhạy.” | Email/device/URL có thể linkable | Label allowlist |
| “PDF black overlay che hoàn toàn.” | Text layer/metadata vẫn còn | True redaction verification |
| “Xuất CSV hợp lệ vì cùng nội dung UI.” | Export action/recipient khác | Dedicated export contracts |
| “Static mask ở laptop không tạo rủi ro.” | Raw production đã copy trước | Synthetic-first/source masking |
| “Tên file sample nghĩa dữ liệu giả.” | Có thể chứa data thật | Provenance and content review |
| “Encrypted ZIP scanner không đọc được là sạch.” | Inspection unavailable | UNKNOWN/restrict |
| “Một lần test năm ngoái đủ dùng.” | Build/schema/policy thay đổi | Fresh effective evidence |
| “Số % cao chứng minh không có leak.” | Critical tail errors còn | Open critical cases |
| “99% risk-weighted là không còn sự cố.” | Một secret leak vẫn nghiêm trọng | Severity reporting |
| “Token bị lộ chỉ cần che lại trong ticket.” | Credential còn có hiệu lực | Revoke/rotate/incident |
| “Legal hold mở quyền xem mọi dữ liệu.” | Hold chỉ bảo tồn đúng scope | Restricted preservation |
| “Xóa current file nghĩa mọi copies đã xóa.” | Backups/vendor/downloads còn | Per-copy disposition |
| “Không thể test masking nếu không dùng PII thật.” | Synthetic fixtures đủ nhiều test | Safe approved test data |
| “Tăng masking bằng cách tắt export là đủ.” | Business có thể tạo shadow workarounds | Purpose-aware alternatives |
| “Số screenshot không thấy PII chứng minh mọi data path sạch.” | Visual chỉ một surface | Structured output and egress tests |
| “Compliance tuân theo công thức 65%.” | Coverage là KPI kỹ thuật trong scope | Legal/Privacy evaluate separately |

### 39.1. Câu hỏi tự kiểm tra

Một màn hình support che phone nhưng response JSON chứa raw phone có thể được tính **mask verified** không? **Không.** Nếu policy yêu cầu browser không nhận raw, RMO tại **JSON response boundary** thất bại. Một export bị deny trước khi tạo file có thể được tính masked không? **Không**, đó là **protected-by-denial** và thuộc metric riêng. Một raw handoff cho carrier đúng business task có bị tính failure không? **Không mặc định**: phải xem purpose/role/recipient/grant và liệu policy thật sự có nghĩa vụ mask tại boundary ấy.

## 40. Checklist và tổng kết

### 40.1. Checklist lập masking coverage có thể kiểm chứng

- [ ] Có metric owner, scope version, time window và data catalog version.
- [ ] Category/label được xác minh, không tin client-supplied PUBLIC.
- [ ] Lập **required RMOs** theo source/field/category × action/sink × access profile/purpose/recipient.
- [ ] RMO key có canonical identity, dedup và source/policy version.
- [ ] Phân biệt source asset và các **copy instances** để không mất lineage.
- [ ] R gồm toàn bộ nghĩa vụ có hiệu lực trong scope, kể cả chưa triển khai/test.
- [ ] Không tự bỏ RMO vì scanner/connector không có quyền.
- [ ] Có state **V/P/F/U** rời nhau và sum bằng R.
- [ ] Effective coverage định nghĩa **V/R** với current verified evidence.
- [ ] Declared coverage **D/R** không được gọi là effective.
- [ ] R=0 hiển thị **N/A**, không báo 100%.
- [ ] Runtime masked rate **M/T** tách khỏi V/R.
- [ ] Blocked-before-disclosure B không nhập vào M.
- [ ] Nếu dùng (M+B)/T phải đặt tên **protected**, đảm bảo disjoint.
- [ ] Có metric instrumentation/observed traffic coverage bên cạnh M/T.
- [ ] Đặt UNKNOWN, stale, unsupported đúng chỗ, không tính pass.
- [ ] Inventory gồm UI, REST/GraphQL/gRPC, WebSocket/SSE và error bodies.
- [ ] Inventory gồm CSV/PDF/Excel, emails/notifications và scheduled exports.
- [ ] Inventory gồm Kafka headers/keys, retry, DLQ, CDC và stream processors.
- [ ] Inventory gồm logs/APM/traces, raw collector ingress và metrics labels.
- [ ] Inventory gồm BI/analytics, search/index, caches, CDN/browser/mobile.
- [ ] Inventory gồm AI prompt/tool/RAG/vector/provider routes/traces.
- [ ] Inventory gồm CI/test fixtures, developer copies và SaaS/third parties.
- [ ] Backup/DR có lifecycle controls và restore-time mask/ACL checks.
- [ ] Ưu tiên **OMIT** khi field không phục vụ business task.
- [ ] Mask/redact ở **source/serializer/egress boundary** đúng nơi cần.
- [ ] Unauthorized actor bị **DENY** trước transform/output.
- [ ] Authorized raw processing chỉ có task/recipient/expiry/case scope hợp lệ.
- [ ] Reveal không tin client flags; server reauthorize mọi lần.
- [ ] Role/tenant/record/purpose checks độc lập với masking.
- [ ] UI không giữ raw ở hydration, DOM attributes, tooltip, offline cache.
- [ ] GraphQL aliases/fragments và nested payloads không bypass.
- [ ] API error/validation/streaming responses áp cùng hoặc chặt hơn policy.
- [ ] CSV/Excel không còn hidden raw columns/sheets/formulas.
- [ ] PDF redaction không để text layer/metadata/attachment raw.
- [ ] Logs không chứa request body, SQL binds, live tokens hay full signed URLs.
- [ ] Tokenization vault/mappings có IAM, scoped resolver và audit.
- [ ] Masking quality kiểm suffix, format, linkability và reidentification.
- [ ] Synthetic fixtures có Unicode, encoded, nested, PDFs, AI/tool samples.
- [ ] Verification ghi **policy, source schema, PEP build, sink, actor profile và tests**.
- [ ] Positive/negative, error-path, retry/failover tests đều có.
- [ ] Không đánh VERIFIED từ một unit test hoặc self-declared flag.
- [ ] Old/stale evidence tự chuyển PENDING/UNKNOWN khi policy/build đổi.
- [ ] Dashboard phân tách category, sink, severity, V/P/F/U và owners.
- [ ] High-risk failures hiện độc lập với weighted average.
- [ ] Metric risk-weighting công khai weights/version và giữ raw V/R.
- [ ] Unregistered new SDK/SaaS/AI routes kích hoạt discovery/RMO review.
- [ ] Data minimization và business utility có KPI riêng.
- [ ] Không log raw matching values để làm evidence.
- [ ] Scanner/monitoring/audit store có least privilege, retention, safe refs.
- [ ] Khi masking lỗi có runbook contain, fix-at-source, test và follow-up copies.
- [ ] Credential lộ phải xem xét revoke/rotate, không chỉ che trong ticket.
- [ ] Legacy logs, vendor exports, backup và model traces có lifecycle tasks riêng.
- [ ] Legal holds/DSAR và disposition không bị đánh đồng với masking.
- [ ] Báo cáo không nói “mọi dữ liệu an toàn” nếu còn UNKNOWN/untested paths.
- [ ] Có 90 test cases tham chiếu và bộ fixture synthetic tái lập.
- [ ] Kiểm các case thực tế sau rollout và update evidence theo thời gian.

### 40.2. Tổng kết

**Masking coverage** trả lời: trong những **đường dữ liệu bắt buộc phải che** theo classification, purpose, actor, action và recipient, bao nhiêu đường đã được **xác minh thực sự che đúng tại boundary cần bảo vệ**. Với mô hình của bài, **Effective Masking Coverage = V/R**, trong đó **R là tất cả RMOs phải mask**, **V là số RMOs có bằng chứng hiệu lực hiện hành**. Cấu hình có sẵn (**D/R**) và runtime masked event rate (**M/T**) là các chỉ số bổ sung, **không được thay thế nhau**.

Một UI hiển thị dấu sao có thể an toàn ở lớp presentation nhưng vẫn lộ raw trong **HTTP JSON, PDF text layer, CSV, error logs, Kafka headers, AI tool requests hoặc external copies**. Che dữ liệu chỉ đủ khi **đúng source category, mục đích/role/recipient, transform phù hợp và được kiểm bằng test thực tại output boundary**. Nếu field không cần, **loại bỏ trước khi gửi** thường tốt hơn masked field thừa.

Bên cạnh coverage, cần theo dõi **mức độ khám phá dữ liệu nhạy cảm, chưa được quan sát, masking quality/reidentification, authz/reveal controls, high-risk failures, retention/deletion của copies và khả năng nghiệp vụ hoạt động hợp lệ**. Báo **VERIFIED, PENDING, FAILED, UNKNOWN** và các residual copies đúng phạm vi evidence; không biến một phần trăm đẹp thành lời hứa bảo vệ tuyệt đối.

**Ghi nhớ:** **Không đếm “có hàm mask” hay “số sao đã hiển thị” như bằng chứng bảo vệ.** Hãy **lập đầy đủ các nghĩa vụ phải mask, thực thi ở đúng source/output boundary, kiểm cả lỗi và đường vòng, giữ UNKNOWN trong mẫu số, tách mask khỏi deny/reveal/deletion**, rồi chỉ tuyên bố đạt trong **phạm vi đã xác minh bằng kiểm thử và quan sát thực tế**.

