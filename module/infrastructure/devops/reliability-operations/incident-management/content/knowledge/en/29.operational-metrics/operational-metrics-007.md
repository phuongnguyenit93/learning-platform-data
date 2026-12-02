# Theo dõi thời lượng ảnh hưởng và số người dùng bị tác động

Một incident có thể kéo dài 90 phút nhưng không phải mọi khách hàng đều bị ảnh hưởng trong suốt 90 phút. Một lỗi checkout chỉ tác động đến một region trong 20 phút đầu, sau đó chuyển sang một nhóm client version cụ thể. Có người dùng thử lại thành công, có người bị lỗi nhiều lần, có tài khoản không thể hoàn tất giao dịch và có khách hàng chỉ biết sự cố sau khi liên hệ support. Nếu dashboard chỉ ghi “incident kéo dài 90 phút, ảnh hưởng 12.000 người dùng”, con số đó chưa trả lời được ai thực sự chịu tác động, trong khoảng thời gian nào và mức độ ra sao.

Đo thời lượng ảnh hưởng và số người dùng bị tác động cần kết hợp dữ liệu kỹ thuật với bằng chứng về hành vi và kết quả nghiệp vụ. Phải phân biệt người dùng duy nhất với số request, session, thiết bị, tài khoản hoặc giao dịch; phân biệt thời gian service degraded với thời gian customer impact; và phân biệt người có bằng chứng bị ảnh hưởng với người chỉ có khả năng đã tiếp xúc với lỗi.

**Một metric impact đáng tin cậy phải xác định population, identity grain, impact condition, start/end boundary, time window, deduplication rule và nguồn dữ liệu.** Nếu thiếu một trong các yếu tố này, số liệu có thể đếm trùng, bỏ sót cohort hoặc tạo cảm giác chính xác hơn bằng chứng thực tế.

Bài thuộc chương **Đo lường vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **theo dõi thời lượng ảnh hưởng và số người dùng bị tác động** để đánh giá quy mô thiệt hại, ưu tiên ứng cứu, cập nhật stakeholder và xác định cải tiến phòng ngừa.

> **Nguyên tắc:** Đếm đúng đơn vị, đo đúng khoảng thời gian và nói rõ mức độ chắc chắn. Một user có thể tạo nhiều request; một account có thể có nhiều user; một incident có thể ảnh hưởng từng cohort vào các thời điểm khác nhau. Không cộng các con số khác grain rồi gọi chung là “users affected”.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt incident duration, service degradation duration, customer impact duration và từng user exposure duration.
2. Xác định impact start/end bằng evidence, interval và confidence.
3. Phân biệt unique users, accounts, sessions, devices, requests, transactions và customers.
4. Định nghĩa impacted user và population eligible theo business journey/SLI.
5. Thiết kế deduplication và identity stitching có giới hạn, tránh đếm trùng hoặc suy đoán danh tính.
6. Tính affected user count, affected account count, affected transaction count, exposure ratio và peak concurrent users.
7. Ước lượng cumulative user-minutes và xử lý impact gián đoạn, lặp lại hoặc nhiều cohort.
8. Phân đoạn theo region, tenant, client version, operation, severity và journey.
9. Kết hợp telemetry, business records, product analytics, support và synthetic evidence.
10. Xử lý missing data, sampling, late events, anonymous users, clock skew và uncertainty.
11. Bảo vệ privacy bằng data minimization, pseudonymous identifiers và access controls.
12. Xây dựng metric contract, dashboard, incident update, Game Day và postmortem actions.

## 1. Bốn khoảng thời gian không nên gộp

Một incident có thể có nhiều mốc thời gian hợp lệ, tùy câu hỏi đang đo.

| Metric | Start | End | Câu hỏi |
| --- | --- | --- | --- |
| **Incident duration** | Incident declared | Incident resolved/closed theo contract | Quy trình incident kéo dài bao lâu? |
| **Service degradation duration** | Service bắt đầu vi phạm tiêu chí kỹ thuật | Service đạt recovery criteria | Service ở trạng thái degraded bao lâu? |
| **Customer impact window** | Tác động user-visible đầu tiên | Tác động user-visible cuối cùng được xác nhận | Có tác động khách hàng trong khoảng thời gian nào? |
| **Individual exposure duration** | User bắt đầu chịu tác động | User hết chịu tác động | Một user cụ thể bị ảnh hưởng bao lâu? |

Customer impact window là khoảng từ impact đầu tiên đến impact cuối cùng; nó có thể chứa các khoảng không có user nào bị ảnh hưởng. Individual exposure duration cũng có thể gồm nhiều episode nếu một user bị lỗi, phục hồi tạm thời rồi gặp lại.

### Ví dụ

- Incident declared: 10:05.
- Service bắt đầu degraded: 10:00.
- User đầu tiên bị ảnh hưởng: 10:02.
- Mitigation áp dụng: 10:20.
- Service đạt technical recovery: 10:25.
- User cuối cùng bị ảnh hưởng do queue backlog: 10:42.
- Incident resolved sau business reconciliation: 11:00.

Khi đó:
- Incident duration theo declared-to-resolved = 55 phút.
- Service degradation duration = 25 phút.
- Customer impact window = 40 phút.
- Business recovery hoàn tất tại 11:00.
- Một số user có thể chỉ bị ảnh hưởng 2–5 phút; user có giao dịch pending có thể bị ảnh hưởng lâu hơn.

Không gọi 55 phút là “khách hàng mất dịch vụ” nếu evidence chỉ cho thấy service degraded 25 phút và residual user impact đến phút 42.

## 2. Định nghĩa customer impact trước khi đếm

Không phải mọi lỗi kỹ thuật đều là customer impact; cũng không phải mọi customer impact đều tạo server error.

### Impact condition cần rõ

- Request thất bại và không có retry thành công trong journey.
- Latency vượt ngưỡng làm thao tác không thể hoàn thành.
- User không thể đăng nhập, tìm kiếm, thanh toán hoặc truy cập dữ liệu.
- Kết quả nghiệp vụ sai hoặc bị trì hoãn.
- Một tính năng bị degraded nhưng fallback vẫn cho phép hoàn thành.
- Data exposure hoặc integrity risk khiến user cần được coi là potentially impacted.
- Notification/email/webhook không được gửi trong SLA nghiệp vụ.
- Queue backlog làm giao dịch hoàn tất muộn dù API trả thành công.

### Phân loại impact

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Unavailable** | Không thể sử dụng journey/service. | Checkout không tạo được order. |
| **Degraded** | Có thể dùng nhưng chất lượng thấp hơn tiêu chí. | Search latency cao, một phần request timeout. |
| **Delayed** | Kết quả đến muộn. | Notification queue bị backlog. |
| **Incorrect** | Kết quả sai hoặc dữ liệu không chính xác. | Order status sai, duplicate charge. |
| **At risk / exposed** | Có khả năng chịu rủi ro, cần xác minh. | Data có thể đã được truy cập ngoài dự kiến. |
| **Recovered with residual impact** | Service đã phục hồi nhưng hậu quả với một số user còn tồn tại. | Payment pending cần reconciliation. |

Định nghĩa impact phải theo service contract, business journey và policy. Không dùng một threshold chung cho mọi service.

## 3. Chọn đúng đơn vị đếm

Từ “người dùng bị ảnh hưởng” thường được dùng cho nhiều loại đơn vị khác nhau.

| Grain | Đếm điều gì? | Khi nào hữu ích? |
| --- | --- | --- |
| **Unique user** | Một danh tính user duy nhất trong population/window. | Trải nghiệm người dùng, user impact. |
| **Customer/account** | Một tổ chức, tenant hoặc account. | B2B impact, hợp đồng, business relationship. |
| **Session** | Một phiên sử dụng. | Phân tích journey/UX. |
| **Device** | Một thiết bị hoặc client installation. | Mobile/IoT/client rollout. |
| **Request** | Một request/API call. | Technical failure volume. |
| **Transaction** | Một business operation. | Payment, order, booking, transfer. |
| **Attempt** | Một lần thử, kể cả retry. | Retry burden và friction. |
| **Subscription/entitlement** | Một đơn vị dịch vụ được cấp. | SaaS availability và tenant coverage. |

Một user có thể có ba sessions và mười failed requests. Không cộng các số đó thành 14 users. Nếu không thể xác định unique user đáng tin, báo đúng grain có sẵn, ví dụ “10.000 failed requests từ 2.300 session IDs quan sát được”.

## 4. Định nghĩa impacted user

Một impacted user là một identity trong population được chọn có bằng chứng thỏa impact condition trong time window của incident.

### Contract phải trả lời

- User có phải đã đăng nhập hay anonymous visitor cũng được tính?
- Chỉ tính user có failed transaction, hay cả người có degraded journey?
- Retry thành công trong cùng journey có vẫn tính affected không?
- User có account nhưng không hoạt động trong incident window có thuộc denominator?
- Một user bị ảnh hưởng ở nhiều region/client được đếm một hay nhiều lần?
- Account shared giữa nhiều người được tính theo account hay user?
- Bot, test account, internal traffic được xử lý thế nào?
- Có tính người dùng có khả năng exposed nhưng không có request record không?

### Ba trạng thái impact

- **Confirmed impacted:** có evidence trực tiếp rằng user/journey bị ảnh hưởng.
- **Potentially impacted:** nằm trong cohort/interval có rủi ro nhưng thiếu evidence cá nhân.
- **Not observed impacted:** chưa có evidence trong nguồn đã kiểm tra; không đồng nghĩa chắc chắn không bị ảnh hưởng.

Báo cáo nên giữ ba nhóm riêng. Không cộng potentially impacted vào confirmed count mà không ghi rõ.

## 5. Xác định population và denominator

Affected count không có ý nghĩa nếu không biết mẫu số.

### Denominator thường gặp

- unique active users trong incident window;
- unique users có attempt vào affected journey;
- eligible users có quyền dùng feature;
- active customer accounts trong affected region;
- total business transactions attempted;
- sessions có hoạt động trên service;
- devices thuộc client version bị ảnh hưởng.

### Ví dụ

Trong một giờ:
- 50.000 users active trên toàn sản phẩm;
- 8.000 users thử checkout;
- 1.200 users có ít nhất một failed checkout attempt;
- 300 users có payment state unknown.

Nếu impact condition là “checkout attempt thất bại hoặc không hoàn tất trong journey”, denominator phù hợp có thể là 8.000 checkout users, affected confirmed count là 1.200; 300 payment-unknown là một nhóm rủi ro riêng nếu đã nằm trong 1.200. Không dùng 50.000 làm denominator nếu mục tiêu là tỷ lệ impact trên checkout journey mà không giải thích.

### Exposure ratio

**Exposure ratio = unique impacted identities / eligible unique identities × 100%**

Phải dùng cùng identity grain, scope, cohort và time window ở tử số và mẫu số. Nếu numerator là accounts nhưng denominator là users, ratio vô nghĩa.

## 6. Đếm unique users và deduplication

### Quy tắc deduplication

- Chọn identity key có semantics phù hợp.
- Đếm distinct trong incident ID + impact scope + window.
- Dùng stable pseudonymous ID nếu được phép.
- Không cộng per-minute unique counts để tính incident-wide unique users.
- Nếu user xuất hiện ở nhiều cohort, đếm một lần trong total và có thể nhiều lần trong breakdown cohort; giải thích cách breakdown.
- Giữ raw event count riêng để không mất thông tin về số lần thất bại.

### Ví dụ

Trong ba cửa sổ:
- 10:00–10:10 có 100 users;
- 10:10–10:20 có 120 users;
- 10:20–10:30 có 80 users.

Nếu có overlap, tổng unique users không phải 300. Cần union identity set theo incident window hoặc approximate distinct algorithm có error bounds.

### Exact vs approximate distinct

- Exact distinct phù hợp khi volume vừa phải và identity data đầy đủ.
- Approximate distinct (ví dụ probabilistic sketch) phù hợp telemetry lớn, nhưng phải ghi thuật toán và sai số ước lượng.
- Không so sánh exact count với approximate count như thể độ chính xác tương đương.

## 7. Identity stitching và các giới hạn

Một người có thể xuất hiện dưới nhiều identifiers:
- anonymous browser ID trước login;
- authenticated user ID sau login;
- mobile installation ID;
- session ID;
- account/tenant ID;
- support/customer reference.

Identity stitching có thể giảm đếm trùng, nhưng dễ tạo suy luận sai hoặc vượt phạm vi privacy.

### Nguyên tắc

- Chỉ nối identity bằng mapping được phép và có semantics rõ.
- Dùng mapping đã tồn tại trong hệ thống identity/customer data.
- Không suy ra người thật từ IP address, user agent hoặc fingerprint khi không có cơ sở và thẩm quyền.
- Giữ anonymous identities riêng nếu không có mapping hợp lệ.
- Ghi tỷ lệ records không thể stitch.
- Tôn trọng consent, retention, access và data minimization policy.
- Nếu mapping thiếu, báo count theo identity grain quan sát được.

Một account shared không tương đương một người. Trong B2B, “affected accounts” thường hữu ích hơn khi số lượng người dùng cuối không thể xác định đáng tin.

## 8. Impact start: khi nào người dùng đầu tiên bị ảnh hưởng?

Start boundary nên dựa trên bằng chứng user-visible hoặc business outcome.

### Nguồn evidence

- first failed transaction;
- first request thuộc affected cohort vượt SLI;
- synthetic journey đầu tiên fail;
- first incorrect business state;
- support/customer report với onset estimate;
- provider callback/webhook delay;
- audit/security event có exposure window.

### Start có thể là interval

Nếu synthetic chạy mỗi phút:
- lần pass cuối: 10:00;
- lần fail đầu: 10:01.

Impact onset nằm trong khoảng (10:00, 10:01]. Nếu business event đầu tiên fail lúc 10:00:18, đây là evidence sớm hơn cho journey đó. Không giả định một probe đại diện mọi user/cohort.

### Lưu confidence

- Verified: source ghi event trực tiếp.
- Corroborated: nhiều nguồn độc lập hỗ trợ.
- Estimated: khoảng ước lượng.
- Inferred: suy ra từ cohort/service state.
- Unknown: chưa xác định.

## 9. Impact end: khi nào người dùng cuối cùng hết bị ảnh hưởng?

Service xanh trở lại không có nghĩa mọi user đã phục hồi.

### End boundary có thể cần nhiều điều kiện

- service SLI trở lại target;
- synthetic critical journey pass;
- backlog được xử lý;
- pending transactions được reconcile;
- data correctness được xác nhận;
- affected cohort có thể hoàn thành journey;
- residual notifications/webhooks đã được gửi;
- customer support xác nhận không còn symptom mới theo cửa sổ quan sát.

### Các mốc cần tách

- mitigation applied;
- technical recovery verified;
- customer impact ended;
- business recovery verified;
- incident resolved.

Nếu service phục hồi lúc 10:20 nhưng queue backlog tiếp tục ảnh hưởng user đến 10:45, customer impact end có thể là 10:45. Nếu chưa có evidence cho user cuối cùng, báo estimated/unknown và observation window.

## 10. Intermittent impact và nhiều episode

Một user có thể bị lỗi 10:02–10:04, hoạt động bình thường 10:04–10:12 rồi gặp lỗi lại 10:12–10:15.

Có ít nhất hai phép đo:
- **First-to-last exposure span:** 13 phút từ impact đầu tiên đến cuối cùng.
- **Cumulative affected duration:** 5 phút nếu chỉ cộng các interval đã xác nhận bị ảnh hưởng.

Không gọi 13 phút là thời gian liên tục bị lỗi. Với user population lớn, cần xác định episode bằng journey/session/transaction IDs và rule về gap.

### Impact episode model

- user/account identity;
- journey/service;
- episode start/end;
- impact type/severity;
- evidence reference;
- recovery/temporary recovery;
- recurrence;
- confidence.

Nếu không thể theo dõi từng user, dùng time bucket/cohort estimate và ghi rõ phương pháp.

## 11. Đo số user đồng thời bị ảnh hưởng

Unique users trong toàn incident khác với số user bị ảnh hưởng tại cùng một thời điểm.

### Peak concurrent impacted users

**Peak concurrent users = max(N(t)) trong incident impact window**

Trong đó N(t) là số identity thỏa impact condition tại thời điểm hoặc bucket t.

Ví dụ:
- 10:00–10:05: 300 users;
- 10:05–10:10: 800 users;
- 10:10–10:15: 450 users.

Peak concurrent estimate là 800 nếu bucket và identity logic đo được đồng thời. Tổng unique users trong cả incident có thể là 1.100 vì các cohort thay đổi theo thời gian.

Peak giúp đánh giá blast radius tức thời và capacity của support/mitigation.

## 12. Cumulative user-minutes

Cumulative user-minutes đo tổng thời gian phơi nhiễm được cộng trên tất cả impacted users. Đây là cách phản ánh impact volume theo cả số người và thời lượng.

**User-minutes = tổng của từng user’s affected minutes**, hoặc xấp xỉ bằng tích phân số user đồng thời bị ảnh hưởng theo thời gian.

### Ví dụ

- 100 users bị ảnh hưởng trong 10 phút;
- 200 users khác bị ảnh hưởng trong 5 phút;
- không có overlap giữa hai nhóm.

Cumulative user-minutes = 100 × 10 + 200 × 5 = 2.000 user-minutes.

Nếu 50 users xuất hiện trong cả hai nhóm, phải deduplicate/episode model theo thực tế; không tính hai nhóm như hoàn toàn độc lập nếu cùng users.

### Bucket approximation

Với bucket 1 phút:

**User-minutes ≈ Σ impacted_users_in_bucket × bucket_duration_minutes**

Đây là estimate nếu count đại diện số user đồng thời trong bucket. Nếu chỉ đếm users từng xuất hiện trong bucket, kết quả có thể overestimate duration. Ghi phương pháp sampling và bucket size.

## 13. Affected transactions và attempts

User count không thể hiện đầy đủ tác động nghiệp vụ.

Đo thêm:
- failed transaction count;
- delayed transaction count;
- unknown outcome count;
- duplicate/replayed attempt count;
- successful retry count;
- permanently failed business operation;
- value/volume affected nếu policy cho phép;
- backlog size và age;
- reconciliation outstanding.

### Ví dụ

Một user thử thanh toán bốn lần:
- 2 attempts timeout;
- 1 attempt retry thành công;
- 1 payment intent ở trạng thái unknown cần reconcile.

User count = 1; failed attempts = 2; successful retry = 1; unknown transaction = 1. Không báo “4 users affected”.

Với payment/data integrity, số transaction unknown có thể quan trọng hơn tổng user count.

## 14. Partial degradation và impact severity

Một service có thể chỉ ảnh hưởng:
- một operation;
- một region;
- một tenant;
- một client version;
- một payment method;
- một phần traffic theo feature flag;
- một loại transaction;
- user có entitlement cụ thể.

### Segment impact

| Dimension | Ví dụ |
| --- | --- |
| Region/zone | Region A bị lỗi, region B bình thường. |
| Tenant/account | Một nhóm enterprise tenants. |
| Client version | App version 5.2. |
| Operation/journey | Checkout create-order, login, search. |
| Dependency/provider | Payment provider X. |
| Feature | Feature flag Y bật. |
| User type | Guest, authenticated, admin. |
| Business tier | Standard, premium, regulated cohort. |

Không dùng aggregate availability để kết luận tất cả user đều ổn. Segment phải có owner và privacy guardrails; tránh cardinality quá lớn hoặc labels chứa raw user identifiers.

## 15. Cohort và denominator theo thời gian

Population thay đổi liên tục. Denominator của 10:00 có thể khác 10:30 do traffic peak, region rollout hoặc campaign.

### Cohort hợp lý

- users active trong incident window;
- users thử affected journey;
- eligible users trong affected region;
- accounts có transaction trong time window;
- devices chạy version bị lỗi;
- users nằm trong rollout/feature exposure group.

### Báo cáo cần nêu

- cohort definition;
- observation window;
- denominator source;
- identity grain;
- inclusion/exclusion;
- late-arriving events;
- sampling/coverage;
- timezone.

Không lấy tổng registered accounts làm denominator nếu chỉ một phần active/eligible trong incident window.

## 16. Đếm customer/account trong môi trường B2B

Trong B2B/SaaS, một tenant có thể có hàng trăm users. Executive thường cần biết cả:
- số tenant/account bị ảnh hưởng;
- số users trong các tenant đó;
- số tenant có critical workflow;
- số tenant bị ảnh hưởng hoàn toàn hay một phần;
- thời lượng ảnh hưởng theo tenant;
- business tier/contractual impact nếu được phép.

### Ví dụ

12 enterprise tenants bị ảnh hưởng:
- 3 tenants mất hoàn toàn checkout 15 phút;
- 5 tenants bị latency cao 30 phút;
- 4 tenants chỉ có một payment method fail.

Báo “12 tenants affected” không thay thế phân loại impact type/duration. Đếm tenant duy nhất và user cuối trong từng tenant theo hai metric riêng.

## 17. Anonymous users, bots và internal traffic

### Anonymous users

Nếu chỉ có cookie/session ID, hãy gọi metric là unique anonymous sessions/identifiers observed, không khẳng định unique people. Một người có thể dùng nhiều browser; nhiều người có thể dùng chung device.

### Bots và automated clients

- loại bot/test traffic theo rule có owner;
- giữ bot impact riêng nếu bot là customer integration hoặc partner workload;
- không loại automation của khách hàng như internal noise;
- ghi version của filtering rules.

### Internal traffic

Internal users có thể là canary/test hoặc employee users. Tách riêng nếu mục tiêu là external customer impact, nhưng vẫn giữ nếu internal workflow critical hoặc impact cần báo cáo. Không xóa khỏi raw evidence.

## 18. Data sources để đo user impact

| Nguồn | Dùng cho | Giới hạn |
| --- | --- | --- |
| **SLI/request telemetry** | Failed/slow requests, operation, region. | Request không đồng nghĩa user. |
| **Business event/ledger** | Order/payment/completion outcomes. | Eventual consistency, correction. |
| **Product analytics** | Sessions, journey steps, cohort. | Sampling, consent, identity stitching. |
| **Synthetic monitoring** | User journey availability. | Probe không đại diện toàn bộ user. |
| **Support/CRM** | Report, complaint, affected account. | Reporting bias, duplicate tickets. |
| **Identity/account registry** | User/account mapping. | Permission, privacy, stale mappings. |
| **Queue/event platform** | Delayed messages and backlog. | Consumer ack không luôn là business completion. |
| **Provider status/API** | Dependency impact and delivery. | External status có thể coarse. |
| **Client telemetry** | App version, device/network symptom. | Offline/buffered events, sampling. |

Chọn nguồn theo impact condition. Nếu journey quan trọng không phát business event hoặc correlation ID, đó là observability gap cần corrective action.

## 19. Reconcile nhiều nguồn và tránh đếm trùng

Một user có thể xuất hiện trong:
- failed request log;
- product analytics event;
- support ticket;
- business transaction record;
- synthetic cohort.

Không cộng số unique từ từng nguồn nếu identities overlap.

### Quy trình reconciliation

1. Xác định grain và identity key của từng nguồn.
2. Xác định incident scope, time window và impact condition.
3. Chuẩn hóa timezone/event time.
4. Map IDs bằng approved identity mapping.
5. Deduplicate theo identity + incident + impact episode.
6. Phân loại confirmed/potentially impacted.
7. Đối chiếu transaction/business outcome.
8. Ghi unmatched/unknown identities.
9. Báo confidence, coverage và source contribution.
10. Giữ source counts để reviewer hiểu phép hợp nhất.

Nếu không có mapping đáng tin, báo các số riêng theo nguồn và không cộng thành một total giả chính xác.

## 20. Missing data, sampling và uncertainty

User impact count thường là estimate vì telemetry có thể sampling hoặc thiếu identity.

### Nguồn sai lệch

- client event không gửi được khi offline;
- sampling bỏ một phần request;
- log retention hết hạn;
- analytics consent không cho thu thập;
- anonymous identity không stitch;
- collector lag hoặc drop;
- mobile app gửi event trễ;
- duplicate retries;
- support chỉ nhận report từ nhóm user chủ động liên hệ;
- low traffic làm ratio biến động mạnh.

### Cách báo cáo

- exact count nếu source đầy đủ và dedup đáng tin;
- lower bound khi chỉ biết số user đã xác nhận;
- estimate/range nếu dùng sampling/expansion factor;
- unknown nếu thiếu evidence để ước lượng;
- coverage/data freshness kèm theo count.

Không nhân sample count với một hệ số nếu sampling không ngẫu nhiên hoặc cohort không đại diện.

## 21. Privacy và data minimization

Đo impact không có nghĩa cần thu thập mọi danh tính cá nhân.

### Nguyên tắc

- chỉ thu identity grain cần thiết;
- ưu tiên pseudonymous/stable incident-scoped identifiers;
- không đưa email, phone, payment details hoặc raw user IDs vào metric labels;
- giới hạn access tới identity mapping;
- aggregate theo cohort khi đủ cho quyết định;
- giữ retention phù hợp policy;
- redaction trước khi chia sẻ timeline/postmortem;
- ghi mục đích và owner của dataset;
- không suy ra danh tính qua IP/device fingerprint khi không được phép.

Executive update thường chỉ cần số users/accounts và impact segment. Technical evidence có thể giữ reference restricted. Nếu cần liên hệ customer, dùng workflow được phê duyệt bởi Customer Support/Business/Privacy owner.

## 22. Tính duration theo user và theo incident

### Incident-level customer impact window

**Impact window = last confirmed impact time − first confirmed impact time**

Dùng để mô tả khoảng thời gian toàn incident có tác động user-visible. Ghi rõ nếu start/end là estimated hoặc interval.

### Per-user cumulative exposure

**User exposure duration = tổng các interval user đó thỏa impact condition**

Nếu user bị ảnh hưởng nhiều lần, cộng episode durations theo rule. Không dùng first-to-last span nếu có khoảng phục hồi mà không giải thích.

### Service-level degraded duration

**Service degraded duration = service recovery verified − service degradation started**

Đo theo SLI/service criteria, có thể khác impact window.

### Không nhân unique users với impact window để tính user-minutes

Phép tính này chỉ đúng nếu mọi user đều bị ảnh hưởng liên tục trong toàn bộ window. Trong thực tế, cohort có thể vào/ra theo thời gian.

## 23. Ví dụ tính impact metrics

Giả sử một incident checkout có các dữ liệu sau:
- 10:00–10:10: 400 unique users có failed attempt;
- 10:10–10:20: 650 unique users có failed attempt, trong đó 250 đã xuất hiện ở bucket trước;
- 10:20–10:30: 300 unique users có failed attempt, trong đó 100 đã xuất hiện ở hai bucket trước;
- eligible checkout users trong window: 5.000;
- peak concurrent impacted estimate: 520;
- impact onset evidence: 10:02;
- last failed transaction evidence: 10:27;
- technical recovery verified: 10:22;
- residual pending transactions resolved: 10:35.

### Tính toán

- Unique impacted users = 400 + (650 − 250) + (300 − 100) = 1.000.
- Exposure ratio = 1.000 / 5.000 × 100% = 20%.
- Customer impact window theo event đầu/cuối = 25 phút (10:02 đến 10:27).
- Service degraded duration cần tính từ service degradation start tới technical recovery; không tự lấy 10:02 nếu service SLI bắt đầu vi phạm ở mốc khác.
- Business residual impact tiếp tục tới 10:35.
- Peak concurrent estimate = 520 theo bucket-level concurrency method.

Nếu chỉ có unique users từng xuất hiện trong mỗi bucket mà không biết overlap, không thể tính exact unique total 1.000. Ví dụ trên giả định đã có identity overlap được xác định chính xác. Nếu overlap là approximate, tổng cũng phải gắn nhãn estimate.

## 24. Ví dụ user-minutes với impact gián đoạn

Trong 15 phút:
- phút 0–5: 100 users đồng thời bị ảnh hưởng;
- phút 5–10: 60 users;
- phút 10–15: 20 users.

Nếu đây là concurrent unique counts theo từng bucket và bucket không overlap theo thời gian, user-minutes estimate:
- 100 × 5 = 500;
- 60 × 5 = 300;
- 20 × 5 = 100;
- tổng = 900 user-minutes.

Unique users toàn incident có thể thấp hơn 180 nếu cùng user xuất hiện nhiều bucket. User-minutes đo tổng exposure, không phải unique people.

## 25. Exposure ratio và impact rate

Một tỷ lệ chỉ hữu ích khi numerator và denominator có cùng semantics.

### Các tỷ lệ

- **User impact rate:** unique impacted users / eligible unique users.
- **Account impact rate:** impacted accounts / eligible accounts.
- **Transaction failure rate:** failed business transactions / attempted business transactions.
- **Session impact rate:** impacted sessions / eligible sessions.
- **Journey completion loss:** baseline completion minus observed completion theo cùng cohort/window.

### Baseline comparison

Nếu traffic thay đổi theo giờ/ngày, baseline phải cùng:
- service/journey;
- region/cohort;
- day/time pattern;
- denominator;
- release/feature state nếu liên quan.

Đừng so 10:00 thứ Hai với 10:00 Chủ Nhật nếu traffic profile khác biệt lớn mà không điều chỉnh.

## 26. Repeat impact và retry burden

Một user có thể bị ảnh hưởng nhiều lần dù unique user count không tăng.

Đo thêm:
- failed attempts per impacted user;
- retry count;
- repeat impact episodes;
- time between failures;
- successful retry rate;
- abandoned journey rate;
- unresolved transaction count;
- support contacts per impacted account.

### Ví dụ

1.000 users bị ảnh hưởng, nhưng có 8.000 failed attempts. Trung bình 8 attempts/user nếu phân phối đều, nhưng thực tế có thể tập trung ở một nhóm nhỏ. Cần percentile/distribution, không chỉ mean.

Retry burden có thể khiến service load tăng và kéo dài incident. Nó cũng có thể tạo duplicate side effects nếu idempotency không được bảo đảm.

## 27. Customer impact theo severity và critical journey

Severity không nên dựa riêng vào tổng số user.

Cân nhắc:
- tỷ lệ population bị ảnh hưởng;
- số account/tenant critical;
- loại journey;
- mức độ unavailable/degraded/incorrect;
- data integrity/security exposure;
- duration và recurrence;
- workaround availability;
- business/contractual obligations;
- geographic/regulatory scope theo policy.

Một lỗi ảnh hưởng 10 users nhưng làm mất dữ liệu hoặc chặn giao dịch critical có thể cần severity cao hơn lỗi latency nhẹ ảnh hưởng nhiều users.

## 28. Dashboard cho impact duration và affected users

### Panel đề xuất

1. Customer impact window và confidence.
2. Service degraded duration vs incident duration.
3. Unique impacted users/accounts theo incident.
4. Confirmed vs potentially impacted.
5. Peak concurrent impacted users.
6. Cumulative user-minutes.
7. Exposure ratio theo eligible cohort.
8. Affected transactions, attempts, unknown outcomes.
9. Impact theo region/tenant/client version/journey.
10. Per-user episode duration distribution nếu được phép.
11. Last impact event và residual backlog.
12. Data coverage, sampling, identity stitch rate và freshness.

### Dashboard annotations

Ghi:
- impact onset/end estimates;
- mitigation applied/verified;
- deployment/config changes;
- cohort expansion/contraction;
- business recovery;
- data backfill/reconciliation;
- metric definition/version changes.

### Cẩn trọng với aggregation

Không cộng distinct users giữa các region nếu user có thể di chuyển hoặc sử dụng nhiều region. Dùng global dedup key hoặc báo region counts riêng và ghi overlap unknown.

## 29. Incident update: báo số liệu impact có trách nhiệm

### Mẫu update

~~~text
INC-902 | 10:30 ICT | STATUS: MITIGATING

Customer impact
- 1,000 unique checkout user IDs confirmed in current analysis.
- 12 enterprise accounts have at least one affected transaction.
- Impact onset evidence: between 10:00 and 10:02 ICT.
- Latest failed transaction observed: 10:27 ICT.
- 300 payment intents remain under reconciliation.

Service status
- Technical SLI returned to target at 10:22 ICT.
- Residual business impact may continue until pending intents are reconciled.

Data quality
- Counts are based on authenticated user IDs and business events.
- Anonymous sessions are reported separately and are not included in unique-user total.

Next update
- 10:45 ICT or earlier if scope changes.
~~~

Mẫu dùng số liệu giả định. Khi dữ liệu còn thay đổi, ghi “ít nhất”, “ước tính”, “đang xác minh” hoặc khoảng thời gian phù hợp. Không đưa số exact nếu identity stitching hoặc sampling chưa đáng tin.

## 30. Runbook điều tra user impact

1. Xác định incident ID, service, journey, severity và scope.
2. Chốt impact condition với Service/Business Owner.
3. Chọn identity grain: user, account, session, device hay transaction.
4. Xác định eligible population và observation window.
5. Lấy first/last known good và first/last bad evidence.
6. Thu business events, request telemetry, synthetic, support và provider evidence.
7. Chuẩn hóa timezone/event time và xử lý late events.
8. Deduplicate identity trong incident window.
9. Tách confirmed, potential và unknown impact.
10. Segment theo region, tenant, client version và operation.
11. Tính impact window, user count, account count, transaction count và exposure ratio.
12. Ước lượng peak concurrent và user-minutes nếu dữ liệu hỗ trợ.
13. Kiểm tra residual impact sau technical recovery.
14. Ghi privacy/data-quality limitations và confidence.
15. Cập nhật IC/Business/Comms theo cadence.
16. Lưu query, source reference và metric definition vào incident record.

Không bắt đầu bằng việc chạy query đếm user nếu chưa thống nhất impact condition và denominator. Query đúng trên population sai vẫn tạo ra kết luận sai.

## 31. Vai trò và trách nhiệm đo impact

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander** | Xác nhận scope/severity, điều phối response và yêu cầu impact update. |
| **Service Owner** | Định nghĩa technical service impact và SLI. |
| **Business Owner** | Xác định journey, eligible population và business outcome. |
| **Data/Analytics Owner** | Identity grain, dedupe, cohort, denominator và query quality. |
| **Observability Owner** | Telemetry coverage, freshness, sampling và metric pipeline. |
| **Customer Support** | Customer reports, affected account evidence và contact patterns. |
| **Privacy/Security Owner** | Access, minimization, sensitive data và exposure classification. |
| **Communications Lead** | Trình bày impact đã xác minh theo audience. |
| **Scribe** | Ghi impact timestamps, source, confidence, decisions và changes. |

Một người có thể kiêm nhiều vai trò ở incident nhỏ, nhưng cần chỉ rõ ai xác nhận số liệu và ai có quyền chia sẻ dữ liệu định danh.

## 32. Case study 1 — Chỉ một region bị ảnh hưởng

Checkout region A fail 100%, region B bình thường. Dashboard global availability vẫn 99,7%.

### Phân tích

- segment theo region và journey;
- denominator là eligible checkout users ở region A;
- đếm unique user/account trong A;
- so failed transaction với total attempts;
- kiểm tra user có fallback sang B không;
- ghi user đã retry thành công và user có pending state;
- tính impact window riêng cho region A.

Không dùng global aggregate để hạ thấp impact nếu một cohort bị outage hoàn toàn.

## 33. Case study 2 — Latency tăng nhưng request cuối cùng thành công

Search latency tăng từ 200 ms lên 8 giây. Nhiều user retry, một số bỏ journey.

### Phân tích

- phân biệt degraded với unavailable;
- đo p50/p95/p99 latency;
- đếm unique users có journey latency vượt SLO;
- đếm abandoned sessions và retry attempts;
- đo completion rate;
- xác định threshold user-visible;
- không tính mọi request chậm thành user duy nhất.

Một request có thể chậm nhưng user vẫn hoàn tất; impact contract phải phản ánh tiêu chí thực tế.

## 34. Case study 3 — Một user bị tính nhiều lần do nhiều device

Một khách hàng đăng nhập trên web và mobile; mỗi thiết bị có installation ID khác nhau. Dashboard báo 2.000 devices affected.

### Phân tích

- giữ device count;
- nếu có identity mapping được phép, tính unique authenticated users riêng;
- không stitch anonymous device nếu không có mapping;
- báo tỷ lệ stitch coverage;
- không dùng device count làm user count;
- bảo vệ mapping và chỉ chia sẻ aggregate.

## 35. Case study 4 — Customer impact tiếp tục sau service recovery

API khỏe lúc 10:20 nhưng queue backlog gửi notification trễ tới 10:45. User đã tạo giao dịch trước đó chưa nhận được kết quả.

### Phân tích

- service recovery 10:20;
- residual impact qua notification journey tới 10:45;
- đo delayed transactions/notifications;
- xác định user/account affected từ business event;
- xác minh delivery và reconciliation;
- đóng customer impact khi workflow đạt outcome theo contract.

Không đóng impact window chỉ vì health check của API đã xanh.

## 36. Case study 5 — Anonymous traffic và identity không đầy đủ

Một public site bị lỗi cho khách chưa login. Web analytics có session IDs nhưng không có user IDs.

### Phân tích

- báo unique anonymous sessions observed;
- không gọi đó là unique people;
- dùng synthetic và request counts bổ sung;
- ghi consent/sampling coverage;
- ước lượng range nếu có phương pháp phù hợp;
- tách authenticated user count;
- không suy danh tính bằng IP fingerprint.

## 37. Case study 6 — Payment timeout với outcome unknown

1.500 users thử thanh toán; 400 request timeout. Ledger xác nhận 250 giao dịch chưa commit, 100 đã commit nhưng response timeout, 50 chưa xác định.

### Phân tích

- unique users khác transaction attempts;
- 50 unknown phải giữ nhóm riêng;
- không tự retry 100 giao dịch đã commit;
- Payments Owner xác nhận ledger/provider;
- đếm affected users/accounts theo identity;
- báo transaction outcomes riêng;
- customer impact có thể kéo dài tới reconciliation.

## 38. Case study 7 — Một tenant bị ảnh hưởng hoàn toàn

Một tenant enterprise có 600 seats; tất cả user của tenant không truy cập được do entitlement sync lỗi, trong khi các tenant khác bình thường.

### Phân tích

- affected account count = 1;
- potential eligible users = 600 seats, nhưng active/attempted users có thể ít hơn;
- đếm confirmed impacted users từ evidence;
- báo tenant-level impact separately;
- xác minh entitlement recovery và user access;
- không chia 600 seats thành 600 confirmed users nếu không có evidence.

## 39. Case study 8 — Impact gián đoạn và tái diễn

Một cohort có lỗi 10:00–10:05, phục hồi 10:05–10:20, rồi lỗi lại 10:20–10:25.

### Phân tích

- customer impact window = 25 phút từ first tới last impact;
- confirmed affected episodes = hai interval;
- cumulative exposure = 10 phút cho user bị ảnh hưởng cả hai episode;
- unique impacted users đếm một lần;
- recurrence event ghi riêng;
- xem liệu mitigation đầu tiên chỉ che symptom tạm thời.

Không ghi “liên tục unavailable 25 phút” nếu có khoảng phục hồi thực sự.

## 40. Metric contract cho impact duration và affected users

### Trường bắt buộc

| Trường | Nội dung |
| --- | --- |
| Metric name | Customer impact window, impacted users, user-minutes… |
| Definition | Điều kiện nào được coi là impact. |
| Grain | User, account, session, device, transaction hoặc bucket. |
| Population | Eligible identities/journeys. |
| Start/end | Event boundary và timezone. |
| Deduplication | Identity key, episode rule và overlap handling. |
| Inclusion/exclusion | Bot, test, internal, anonymous và potential impact. |
| Source of truth | Business events, telemetry, analytics, support. |
| Missing data | Lower bound, estimate, unknown và confidence. |
| Privacy | Pseudonymization, access, retention. |
| Owner/version | Owner và definition version. |

### Ví dụ contract YAML

~~~yaml
metric_id: "incident.customer_impact_users.v1"
name: "Confirmed unique impacted users"
definition: "Distinct eligible user identities with at least one confirmed failed checkout journey during the incident window"
grain: "pseudonymous_user_id"
incident_scope:
  service: "checkout"
  journey: "create-order"
  regions: ["region-a"]
population:
  denominator: "unique eligible users who attempted checkout in the same window and scope"
  source: "approved business event dataset"
impact_condition:
  - "checkout journey failed and no successful completion in the journey window"
start_event: "first confirmed impacted business event"
end_event: "last confirmed impacted business event"
deduplication:
  key: "incident_id + pseudonymous_user_id"
  count_once_per_incident: true
inclusion:
  - "authenticated eligible users"
exclusion:
  - "synthetic test identities"
  - "known internal test accounts"
uncertainty:
  anonymous_sessions: "reported separately"
  incomplete_identity_mapping: "coverage reported"
privacy:
  raw_identifiers_in_dashboard: false
  access: "restricted analytics role"
owner: "Business Data Owner"
definition_version: 1
~~~

Contract minh họa cần được điều chỉnh theo schema, policy và semantics thực tế của tổ chức. Không dùng raw user IDs trong dashboard chỉ vì query thuận tiện.

## 41. Bài tập tính toán và diễn giải

### Bài tập A — Distinct users

Ba bucket có 100, 150 và 90 unique session IDs; overlap lần lượt là 40 và 30. Có thể tính unique people không?

*Gợi ý:* Chỉ tính được unique session IDs theo mapping đã cho; không thể khẳng định unique people nếu session không map tới user. Cần xác định overlap giữa bucket 1 và 3 nữa nếu tính exact union.

### Bài tập B — Impact window

Service degraded từ 09:55 đến 10:30; first customer failure 10:02; last failed transaction 10:41; business reconciliation xong 10:50. Báo các mốc thế nào?

*Gợi ý:* Service degradation duration 35 phút; customer impact window ít nhất 39 phút; residual business recovery đến 10:50. Ghi từng boundary riêng.

### Bài tập C — User-minutes

Bucket 1 có 40 concurrent impacted users trong 5 phút; bucket 2 có 20 users trong 5 phút. Ước lượng user-minutes?

*Gợi ý:* 40×5 + 20×5 = 300 user-minutes nếu counts là concurrent estimates và bucket không overlap theo thời gian.

### Bài tập D — Exposure ratio

Có 500 impacted unique users trong 4.000 eligible users thử journey. Tỷ lệ impact?

*Gợi ý:* 12,5%. Kiểm tra numerator/denominator cùng identity grain, cohort và window.

### Bài tập E — Game Day 30 phút

Phân vai IC, Service Owner, Business Owner, Data Analyst, Observability, Support, Privacy Owner và Scribe. Người hướng dẫn đưa inject:

1. **Phút 0:** Checkout error rate tăng ở region A.
2. **Phút 3:** Dashboard cho biết 700 failed requests; executive hỏi số users.
3. **Phút 6:** Analytics cho 250 session IDs; business events có 180 user IDs.
4. **Phút 9:** Một số users retry thành công; một số payment outcome unknown.
5. **Phút 12:** Region B bình thường; global availability vẫn cao.
6. **Phút 15:** Service SLI trở lại target nhưng queue backlog còn.
7. **Phút 18:** Support có 12 tickets từ 5 enterprise accounts.
8. **Phút 21:** Identity mapping chỉ stitch được một phần anonymous sessions.
9. **Phút 24:** Nhóm tính unique users, accounts, sessions, transaction outcomes và user-minutes với confidence.
10. **Phút 27:** Privacy Owner review audience và dữ liệu có thể chia sẻ.
11. **Phút 30:** IC trình bày customer impact window, residual impact, data quality và next update.

### Tiêu chí đánh giá

- Có chọn đúng grain và denominator?
- Có tránh đổi failed requests thành users?
- Có deduplicate và nêu overlap?
- Có phân biệt confirmed/potential/unknown?
- Có tách service recovery và business recovery?
- Có đo impact theo cohort/region?
- Có ghi uncertainty và data coverage?
- Có bảo vệ identity data?

## 42. Checklist trước khi công bố impact metrics

### Definition và time

- [ ] Impact condition được định nghĩa theo journey/business outcome.
- [ ] Incident, service và customer impact duration tách riêng.
- [ ] Start/end có evidence, timezone và confidence.
- [ ] Intermittent episodes và residual impact được xử lý.
- [ ] Technical recovery khác business recovery.

### Counting và population

- [ ] Grain user/account/session/device/transaction rõ.
- [ ] Denominator cùng grain, cohort và window.
- [ ] Deduplication và identity stitching có policy.
- [ ] Confirmed/potential/unknown được tách.
- [ ] Anonymous/bot/internal traffic có quy tắc.
- [ ] Per-bucket distinct không bị cộng sai thành global unique.
- [ ] Request/attempt/transaction counts không bị gọi là users.

### Data quality và privacy

- [ ] Sampling, missing data, late events và freshness được ghi.
- [ ] Exact/approximate/estimated count được phân biệt.
- [ ] Source of truth và query reference được lưu.
- [ ] Privacy, access, retention và redaction được kiểm tra.
- [ ] Dashboard không lộ raw identity.
- [ ] Owner/version/definition được ghi.

## 43. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gọi failed requests là affected users. | Phóng đại hoặc đếm sai impact. | Chọn identity grain và deduplicate. |
| Cộng unique users từng bucket. | Đếm trùng user xuất hiện nhiều bucket. | Tính union identity set. |
| Dùng incident duration làm customer impact duration. | Kéo dài/thu ngắn impact sai. | Tách declared/resolved, service và user impact. |
| Gọi session IDs là unique people. | Khẳng định quá mức evidence. | Báo unique sessions observed. |
| Dùng registered users làm denominator. | Tỷ lệ không phản ánh eligible population. | Chọn active/eligible journey cohort. |
| Gộp confirmed với potential impact. | Không thể phân biệt evidence và exposure. | Báo hai nhóm riêng. |
| Nhân unique users với impact window để tính user-minutes. | Overestimate exposure. | Tính episode/bucket concurrency. |
| Đóng impact khi health check xanh. | Bỏ sót backlog và transaction residuals. | Verify business recovery. |
| Stitch identities bằng IP fingerprint. | Rủi ro privacy và suy luận sai. | Dùng mapping được phê duyệt. |
| Cộng số từ nhiều nguồn. | Double count. | Reconcile bằng stable IDs. |
| Bỏ unknown transactions. | Che rủi ro data/business. | Báo unknown outcome riêng. |
| Dùng exact count với sampling không rõ. | Tạo precision giả. | Báo range/estimate và coverage. |
| Chỉ nhìn aggregate global. | Bỏ sót region/tenant/client cohort. | Segment impact có kiểm soát. |
| Xếp severity theo user count đơn lẻ. | Bỏ qua data loss/security/critical journey. | Kết hợp impact type, criticality và duration. |

## 44. Postmortem và cải tiến đo lường impact

Postmortem nên xem liệu tổ chức có biết ai bị ảnh hưởng, trong bao lâu và còn residual impact nào sau technical recovery.

### Câu hỏi hậu kiểm

1. Impact condition có phản ánh user-visible/business outcome?
2. Start/end boundary có evidence và confidence?
3. Incident duration có bị dùng thay customer impact window?
4. Grain và denominator có nhất quán?
5. Có đếm trùng do session/device/region overlap?
6. Identity stitching có coverage và privacy controls?
7. Sampling/late events/missing data ảnh hưởng count ra sao?
8. Có phân biệt confirmed/potential/unknown?
9. Service recovery và business recovery có được xác nhận riêng?
10. User-minutes có dựa trên concurrent/episode data phù hợp?
11. Support/customer reports có được reconcile?
12. Dashboard có segment cohort critical?
13. Impact metrics có owner/version/query reference?
14. Corrective action nào cải thiện instrumentation hoặc identity coverage?

### Action mẫu

| Finding | Corrective action | Verification |
| --- | --- | --- |
| Chỉ có request count, không có user grain. | Thêm pseudonymous journey identity theo policy. | Controlled journey test và coverage audit. |
| Session counts bị cộng trùng. | Incident-wide distinct logic và overlap tests. | Synthetic multi-session test. |
| Không đo residual business impact. | Thêm queue/pending/reconciliation event. | Recovery Game Day. |
| Anonymous traffic không rõ. | Báo session metric riêng và identity coverage. | Analytics data-quality review. |
| Không segment region/tenant. | Chuẩn hóa cohort dimensions có kiểm soát. | Region/tenant impact drill. |
| Exact count từ sampled telemetry. | Thêm sampling metadata và estimate bounds. | Sampling simulation. |
| Dashboard lộ raw identity. | Aggregate/pseudonymize và restrict access. | Privacy review. |
| Impact end không có evidence. | Định nghĩa business recovery criteria và observation window. | End-to-end recovery test. |

Mỗi action cần owner, deadline, acceptance criteria, evidence và review date. Không đổ lỗi cho analyst vì số liệu thiếu nếu hệ thống không phát sinh event hoặc không có mapping được phép.

## 45. Ghi nhớ

**Theo dõi impact phải trả lời rõ ai bị ảnh hưởng, theo đơn vị nào, trong khoảng thời gian nào và bằng chứng chắc chắn đến đâu.** Tách incident duration, service degradation duration, customer impact window và individual exposure duration. Phân biệt unique users, accounts, sessions, devices, requests, attempts và transactions; chọn denominator cùng grain, cohort và window. Deduplicate bằng identity key được phép, báo anonymous/potential/unknown riêng, không cộng distinct counts từng bucket hoặc từ nhiều nguồn chưa reconcile. Đo peak concurrent users, user-minutes, exposure ratio và transaction outcomes khi dữ liệu hỗ trợ; xử lý impact gián đoạn và residual business impact sau technical recovery. Ghi sampling, missing data, late events, confidence và privacy controls. **Một con số impact tốt phải có metric contract, source, scope, owner và giới hạn rõ ràng để Incident Commander, Business Owner và Communications Lead đưa ra quyết định đúng mà không phóng đại hay che khuất tác động thực tế.**
