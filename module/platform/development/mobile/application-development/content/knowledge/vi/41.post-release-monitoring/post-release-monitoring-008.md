# Thiết lập cảnh báo theo tác động thay vì số lượng log thô

## 1. Cảnh báo tốt trả lời “người dùng bị gì?” trước “log nhiều bao nhiêu?”

Sau khi phát hành ứng dụng di động, một lần kết nối chập chờn có thể tạo hàng nghìn dòng `SocketTimeoutException` do cùng một client retry. Ngược lại, **một** lần backend trả chứng từ của tài khoản A cho tài khoản B có thể không gây crash, chỉ xuất hiện trong một dòng audit nhưng là sự cố bảo mật nghiêm trọng. Vì vậy, **số lượng log thô không phải thước đo đáng tin cậy của tác động**.

Bài **“Thiết lập cảnh báo theo tác động thay vì số lượng log thô”** thuộc chương **“Giám sát sau phát hành”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module là thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS bằng SDK gốc; quản lý lifecycle, quyền, offline storage và background work, đồng thời biết khi nào giải pháp đa nền tảng phù hợp. Trong bài này, các kiến thức đó được kết nối thành **hệ thống báo động sau release dựa trên trải nghiệm và an toàn dữ liệu**, chứ không xây một bộ đếm log để gọi người trực đêm.

Theo [Google SRE — Incident Management Guide](https://sre.google/resources/practices-and-processes/incident-management-guide/) và [Prometheus Alerting Practices](https://prometheus.io/docs/practices/alerting/), cảnh báo nên dựa trên **triệu chứng khách hàng nhìn thấy**, đủ sớm, bao phủ chức năng quan trọng và có hành động cụ thể. **Logs, stack traces, CPU, memory, queue depth** thường rất hữu ích **để chẩn đoán sau khi có tín hiệu tác động**, nhưng không phải tất cả đều xứng đáng tạo page.

### 1.1. Mục tiêu đầu ra

Sau bài học, người học có thể:

1. Phân biệt **log record, failure attempt, logical operation, session, device-active user và unique affected user**.
2. Định nghĩa SLI/SLO cho các hành trình **mở ứng dụng, đăng nhập, lưu chứng từ offline, đồng bộ proof và nhận receipt đúng quyền**.
3. Tính **tỷ lệ lỗi với mẫu số phù hợp**, không để retry làm phình tử số hay số phiên làm giả số người.
4. Tạo cảnh báo **theo mức độ thiệt hại và rủi ro**, đặt bảo mật rò tenant/mất dữ liệu lên trên ngưỡng volume.
5. Dùng **error-budget burn rate**, cửa sổ ngắn/dài, traffic minimum và stale/no-data checks.
6. Phân biệt **page/ticket/dashboard** với log dùng để điều tra, có owner/runbook rõ ràng.
7. Áp dụng nguồn Android vitals, Crashlytics, Apple MetricKit và backend telemetry đúng thời gian/giới hạn lấy mẫu.
8. Thiết kế labels/dedup/notification grouping không tăng cardinality theo user/order ID.
9. Viết quy tắc PromQL minh họa và Kotlin/Swift measurements/testable policy.
10. Theo dõi canary/phased rollout theo release/build/OS/device/country mà không che nhóm nhỏ chịu hậu quả lớn.
11. Phát hiện **absence of data** (SDK không gửi sự kiện) khác **zero errors**.
12. Tạo ma trận 48 ca, 20 bài tập độc lập và runbook ứng cứu bảo vệ user data.

### 1.2. Nguyên tắc chọn tín hiệu

> Một cảnh báo đáng đánh thức người trực phải nói được **bao nhiêu người/hành trình bị ảnh hưởng, mức độ nghiêm trọng, trong khoảng thời gian nào, bản phát hành nào liên quan và người trực có hành động an toàn nào**. Riêng sự cố bảo mật/không toàn vẹn dữ liệu nghiêm trọng có thể cần báo động ngay cả khi chỉ có **một chứng cứ đáng tin**.

Nguyên tắc “báo theo tác động” **không có nghĩa cấm mọi cảnh báo nguyên nhân**. Ví dụ disk space sắp cạn, signing certificate sắp hết hạn, token backend sắp bị revoke hoặc quota toàn hệ thống đang chạm trần là **preemptive alert** có hành động rõ trước khi người dùng thấy lỗi. Tuy nhiên, mỗi cảnh báo phải có owner, playbook và ngưỡng giảm báo giả; **không page cho mỗi dòng WARN**.

## 2. Fixture tự chứa: Delivery Android/iOS build 421→422

Ứng dụng giả định **Delivery** cho phép nhân viên giao hàng chụp/lưu chứng từ khi offline rồi đồng bộ bằng tác vụ nền. Bài sử dụng hoàn toàn **synthetic data**, không có customer logs/metrics thực.

| Thuộc tính | Giá trị giả định | Giải thích |
| --- | --- | --- |
| App | `Delivery`, Android + iOS | App di động native hoặc adapter tương ứng |
| Android release | `android-2.4.1+421` → `+422` | Đo từng versionCode/canary |
| iOS release | `2.4.1 (421)` → `2.4.1 (422)` | Đo build theo `CFBundleVersion` |
| Tài khoản A | `A` thuộc `org-1` | Chỉ có quyền order73 |
| Tài khoản B | `B` thuộc `org-2` | Chỉ có quyền order91 |
| Local proof | `proof-73`, 18 MiB = **18.874.368 byte** | Có owner A, checksum, durable file |
| Upload operation | `op-73` | Idempotency key bất biến |
| Server receipt | `BB-73` | Tối đa một receipt authoritative cho `op-73` |
| B yêu cầu order73 | Backend phải trả `403` | Không phụ thuộc việc app có ký hay crash |
| Baseline window | `30 phút` hoặc `1 giờ` | Phải nêu rõ mẫu số và event time |
| SLO minh họa | `99,9%` đúng hành trình trong 30 ngày | Chỉ fixture của lớp học |
| Thời điểm release | `2026-12-15T08:00:00Z` | Timestamp synthetic |
| Phân phối | Android staged rollout, iOS phased release | Monitor cohort thực sự cài, không chỉ eligible |

**Không có PRACTICE_CONTEXT được giao**, vì vậy các tập số liệu tiếp theo được khai báo rõ và **mỗi bài tập độc lập** khi không nêu timeline. Không cộng số retries từ một nhánh với DAU hoặc receipt của nhánh khác.

### 2.1. Bốn bất biến không được hy sinh cho dashboard xanh

- Chứng từ `proof-73` của A phải giữ được qua mạng yếu, đóng app, background hạn chế và cập nhật 421→422. **Sự kiện “upload request sent” không đồng nghĩa receipt đã commit**.
- Backend phải reject B→order73 **403**; UI/cache/callback của A không xuất hiện trong phiên B.
- Retry `op-73` sau mất ACK phải trả lại cùng authoritative receipt, không tạo `BB-73` lần thứ hai.
- Người dùng không đồng ý optional analytics/tracking vẫn sử dụng được business flow; **mất telemetry không được coi là không có lỗi**.

### 2.2. Hai sự cố trái chiều

~~~text
Incident A — NOISY BUT LIMITED (synthetic)
One device retries upload 500 times due to airplane mode.
App emits 1,500 WARN/ERROR log lines.
Local proof remains durable; no server side-effect.
After reconnect, upload succeeds and receipt is reconciled.
User affected: potentially one delayed journey.
Page? Depends on duration/user risk, not 1,500 log lines.

Incident B — RARE BUT CRITICAL (synthetic)
A single authorized-looking API response lets B read A's proof.
Only 1 backend audit event, no crash, no volume spike.
User/data impact: cross-tenant privacy/security violation.
Page? P0 security escalation after credible verification.
~~~

Đây là ví dụ **để thiết kế chính sách**, không phải sự cố đã xảy ra. Không dùng sự hiếm để hạ cấp một sự cố nghiêm trọng, và không dùng sự ồn ào để tự động gọi tất cả on-call.

## 3. Từ log thô đến các đơn vị quan sát có nghĩa

Một log là **một phát biểu của hệ thống**, không nhất thiết là một đơn vị sản phẩm đã thất bại. Cùng một lỗi có thể đi qua ViewModel → repository → OkHttp → WorkManager → server và mỗi lớp ghi `ERROR` một lần.

### 3.1. Ma trận đơn vị

| Đơn vị | Có thể trùng? | Khi nào hữu ích | Không nên suy ra |
| --- | --- | --- | --- |
| **Log line** | Có, rất nhiều | Debug context/root cause | Số người bị ảnh hưởng |
| **HTTP attempt** | Retry nhiều lần cho cùng operation | Network/server capacity | Số giao dịch nghiệp vụ thất bại |
| **Logical operation** | Một ID ổn định, nhiều attempts | Upload, receipt, checkout | Một operation = một user toàn cầu |
| **Screen/session** | Một user có nhiều sessions | UX responsiveness/funnel | Unique users nếu chưa dedup |
| **Device-day active user** | User nhiều thiết bị tạo nhiều entities | Android vitals official metric | Cross-platform unique people |
| **Distinct affected user** | Cần privacy-safe pseudonym / bounded aggregation | Blast radius | Tự động bằng app instance ID |
| **Affected tenant** | Một tenant có hàng nghìn users | B2B severity/isolation | Cùng mức impact với một user |
| **Pending durable proof** | Có thể đang chờ offline hợp lệ | Data availability/safety | Mọi pending = lỗi |
| **Authoritative server receipt** | Idempotent per op | Transaction correctness | Device UI đã cập nhật ACK |

### 3.2. Các mẫu số phải ghi rõ

Đo crash người dùng: `unique crashed active devices / total daily active devices` hoặc provider-specific `crashed users / all users`, **không lấy số stack traces chia tổng network calls**. Đo upload:

\[
\text{UploadFailureRate}
=\frac{\text{logical operations vi phạm outcome/deadline}}
       {\text{eligible logical operations đã đến hạn quan sát}}.
\]

Chỉ đếm **operations đến hạn theo SLO**; một proof được stage offline khi điện thoại không có mạng và SLO cho phép 24 giờ offline **không thể lập tức coi fail**. Phải chọn start/event time, deadline và eligibility: ví dụ “sau khi có kết nối đủ điều kiện và đã nhận server receipt trong 15 phút” khác “sau khi người dùng bấm lưu”.

### 3.3. Không gộp platform metrics như cùng đơn vị

- Android vitals **daily active device-user** theo ngày; Google Play có định nghĩa cụ thể cho user-perceived crash/ANR.
- Crashlytics có **crash-free users/sessions** theo SDK và khoảng thời gian đã chọn, không nhất thiết trùng Play Console.
- Apple MetricKit gửi metric payload theo kỳ (thường ~24 giờ) và diagnostics dựa vào hệ thống/consent/availability; không phải live counter.
- Backend spans đo requests/operations của **tất cả clients** nếu có request, không quan sát được local proof chưa gửi.
- Telemetry SDK có sampling/opt-in/privacy restrictions; thiếu consent có thể làm sample không đại diện toàn population.

## 4. “Tác động” bao gồm chất lượng, thời gian và hậu quả không thể đảo ngược

Một release gate phải gắn tín hiệu vào **hành trình người dùng** thay vì quy ước `ERROR=critical`.

| Hành trình | User-visible outcome | Impact signal | Hậu quả |
| --- | --- | --- | --- |
| Launch app | App mở usable | Launch failure / launch hang rate | Không thể bắt đầu công việc |
| Login A | Có session đúng scope | Login success/timeout cohort | Không vào đơn hàng |
| Chụp proof | Lưu file bền | `proof_saved_durable` và checksum | Chứng từ có thể mất |
| Đồng bộ proof | Có receipt authoritative | Deadline miss/unique stuck ops | Giao hàng chưa hoàn tất |
| Thay account A→B | Không lộ dữ liệu A | Cross-tenant violation indicator | **P0 privacy** |
| Retry `op-73` | Không tạo side effect thừa | Duplicate receipts per op | **P0/P1 integrity** |
| Hiển thị order | B chỉ thấy order91 | Server authorization deny/allow correctness | Có thể leak/order tampering |
| Camera/photo permission | Có UX fallback | Abandonment due to denied permission | Mất chức năng tùy workflow |
| Background upload | Khôi phục đúng sau kill/reboot | Pending age distribution by cohort | User tưởng proof đã gửi |
| Battery/ANR | Không treo/hao pin bất thường | User-perceived ANR / resource metrics | Mất phiên, giảm tin tưởng |

### 4.1. Severity theo blast radius × hậu quả × khả năng phục hồi

| Priority | Dấu hiệu | Hành động |
| --- | --- | --- |
| **P0** | Cross-tenant data exposure đã xác minh, mất chứng từ không thể khôi phục diện rộng, tạo thanh toán/receipt sai nghiêm trọng | Security/incident page ngay, containment có kiểm quyền, release halt |
| **P1** | User journeys trọng yếu fail diện rộng, SLO burn nhanh, nhiều users không sync dù online | Page đội trực có thể xử lý |
| **P2** | Lỗi nhóm thiết bị nhỏ nhưng kéo dài, tỷ lệ impacted vượt ngưỡng, có workaround | Ticket ưu tiên/on-call business-hours tùy risk |
| **P3** | Log warning tăng không tác động, feature optional degrade | Dashboard và điều tra định kỳ |
| **Unknown** | Source telemetry mất, consent giới hạn, denominator quá thấp | Alert tính đầy đủ dữ liệu/phép đo; cần probe hỗ trợ |

Chính sách severity phải được doanh nghiệp phê duyệt. Một phát hiện nghi cross-tenant từ log đơn lẻ cần **xác minh nhanh, bảo quản chứng cứ và kiểm sự kiện có thật**; không tự động khóa tất cả account chỉ từ một chuỗi log chưa kiểm.

## 5. Xây SLI/SLO: đo đúng hành trình, không thay business outcome bằng HTTP 200

**SLI** là phép đo chất lượng thực (ví dụ “tỷ lệ upload operations có receipt hợp lệ trước deadline”). **SLO** là mục tiêu được đặt cho SLI theo thời gian (ví dụ ≥99,9% trong 30 ngày), không phải cam kết của Android/iOS SDK và không luôn là SLA pháp lý.

### 5.1. Định nghĩa SLO minh họa

| SLI | Tử số tốt | Mẫu số eligible | Window | Ngoại lệ cần giải thích |
| --- | --- | --- | --- | --- |
| Launch usability | Successful usable sessions | Measured launch attempts | 30 ngày | Thiếu client telemetry và opt-out |
| Online proof sync | Receipt đúng, đúng owner, trước 15 phút | Operations có eligible online time | 30 ngày | Không ép offline là fail |
| Login success | Authorized session created | Valid login attempts | 30 ngày | Credential sai không phải service failure mặc định |
| Crash-free users | Active users không crash | Active users telemetry | Ngày/7 ngày | SDK denominator khác Play vitals |
| Authorization safety | **0** accepted forbidden read | Verified negative probes/audit coverage | Liên tục | Không dùng rate-only để “cho phép” một leak |
| Idempotent receipt | Exactly one unique receipt per op | Successful/retried eligible ops | Liên tục | Một op có nhiều attempts không duplicate |

Chất lượng **integrity/privacy** thường là **invariant/gate** hơn là SLO 99,9% có “ngân sách được phép leak”. Không đặt chính sách “cho phép 0,1% user bị lộ chứng từ”. Dữ liệu hậu quả cao có thể cần alert trước khi đủ sample thống kê.

### 5.2. Dự toán error budget

Với SLO **99,9%** theo good-operation ratio trong **30 ngày**, error budget fraction:

\[
1-0.999=0.001=0.1\%.
\]

Nếu có **100.000 eligible operations** (giả định) trong kỳ, budget tương ứng **100 bad operations**. Một operation có **10 retry failures** nhưng cuối cùng receipt đúng trước deadline vẫn **good** theo SLI end-to-end; 10 attempts không được cộng thành 10 bad operations. Ngược lại, 101 unique failed logical operations có thể vượt budget dù chỉ 101 log dòng.

### 5.3. Cửa sổ và time semantics

- **Event time**: lúc user hành động, lúc receipt ghi server, lúc deadline hết; cần UTC/timestamp và clock policy rõ.
- **Ingestion time**: lúc SDK/batch gửi event; có thể trễ vì offline/OS constraints.
- **Processing time**: lúc hệ thống monitor tính metric; có thể khác event time.
- **Server monotonic/authoritative time** phù hợp đo deadline trong backend; client wall clock có thể đổi giờ/timezone.
- Việc xử lý **late-arriving events** cần watermark/correction window và alert về completeness, không giả missing client event = failed user path.

## 6. Error-budget burn rate: cảnh báo khi tốc độ hỏng đe dọa mục tiêu

Với SLO request/operation success **99,9%**, một lỗi thô `2%` không nói rõ tác động nếu không biết traffic, thời gian, eligibility, và tình trạng trước đó. **Burn rate** chuẩn hóa bad-event fraction so với error budget fraction `0,1%`:

\[
\operatorname{BurnRate}(w)
 = \frac{\operatorname{BadOperations}(w)/\operatorname{EligibleOperations}(w)}
        {1-\operatorname{SLOTarget}}.
\]

Ví dụ độc lập: 10.000 eligible operations trong một cửa sổ, 160 bad operations → `160/10000 = 1,6%`. Với budget `0,1%`, burn rate = `1,6/0,1 = 16×`. Cùng 160 bad operations nhưng mẫu số 100.000 → `0,16%`, burn chỉ `1,6×`. Đếm “160 ERROR logs” không tính được hai kết quả này.

### 6.1. Cấu hình khởi điểm từ Google SRE

[Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) trình bày **multiwindow multi-burn-rate (MWMB)** làm starting point cho SLO 99,9% với 30-day rolling window:

| Tầng | Long window | Short window | Burn rate | Alert policy minh họa |
| --- | --- | --- | --- | --- |
| Fast burn | 1 giờ | 5 phút | `>14,4×` | **Page** nếu đồng thời vượt cả hai |
| Sustained burn | 6 giờ | 30 phút | `>6×` | **Page** nếu đồng thời vượt cả hai |
| Slow burn | 3 ngày | 6 giờ | `>1×` | **Ticket** hoặc review có ưu tiên |
| Additional slow signals | Có thể 24 giờ / 2 giờ | Tùy policy | Tùy budget | Không đặt ngẫu nhiên nếu chưa tune |

Đây là **tham khảo SRE cho dịch vụ tương đối nhiều request**, không phải Apple/Android rule hoặc phải dùng y hệt cho mọi mobile cohort. Với SLO99,9%, bad-rate threshold tương ứng:
- `14,4×0,001=0,0144 = 1,44%`;
- `6×0,001=0,006 = 0,6%`;
- `1×0,001=0,001 = 0,1%`.

Hai điều kiện **long AND short** giảm alert từ lỗi đã kết thúc nhưng vẫn tồn tại trong long average. Đối với user-data loss/privacy thì **không chờ MWMB**; một chứng cứ đã xác minh có thể là P0.

### 6.2. Burn khác “mức độ hại” như thế nào?

Một login SLO 99,9% bị 2% lỗi có burn20× nhưng có thể chủ yếu xảy ra ở tài khoản tester. Một breach với 1 người bị lộ trên 100.000 active users có tỷ lệ chỉ 0,001%, burn trên metric crash gần như zero nhưng **P0**. Vì vậy:
- dùng **SLO burn** cho reliability của journeys;
- dùng **invariant alert** cho quyền riêng tư/toàn vẹn dữ liệu;
- thêm **blast-radius evidence** số user/tenant/proofs và ability to recover;
- dùng **resource/preemptive alerts** riêng khi có hành động khắc phục trước user pain.

### 6.3. Tính budget thời gian minh họa

Với **time-availability SLO** 99,9% trong 30 ngày và giả định availability là một trạng thái binary liên tục, tổng thời gian `30×24×60 = 43.200 phút`, error budget là `43,2 phút`. **Không** áp `43,2 phút` cho request-based SLO của Delivery rồi kết luận 43,2 phút lỗi mạng trên mỗi máy bằng budget; đó là hai định nghĩa SLO khác nhau.

## 7. Cửa sổ ngắn/dài: phản ứng nhanh nhưng không nhầm sự cố đã phục hồi

Nếu rule chỉ dùng `rate(errors[1h])`, một lỗi 5 phút rồi hồi phục vẫn kéo trung bình 1 giờ cao. Nếu chỉ dùng `rate(errors[1m])`, một lần timeout có thể page khi traffic thấp. **MWMB** kết hợp độ nhạy và xác nhận xu hướng còn tồn tại.

### 7.1. Ví dụ độc lập cho Fast Burn

~~~text
Good-operation SLO: 99.9% (bad fraction budget = 0.001)
Last 60 min: 25,000 eligible logical operations,
             400 bad operations => 1.6% => burn 16x.
Last 5 min:   2,000 eligible logical operations,
             32 bad operations => 1.6% => burn 16x.
Both >14.4x => Fast-burn PAGE if telemetry trustworthy,
               traffic floor met and owner/runbook present.

Separate branch:
Last 60 min: burn 16x.
Last 5 min: burn 0.5x.
Fast-burn AND condition is FALSE; avoid paging on
historical failure that has ceased.
~~~

Khi sample thấp hoặc windows overlap với late ingestion của offline clients, cần **coverage checks**. Một tỷ lệ thấp nhưng `sample=0` không thể chuyển thành `0% lỗi`; absent vector không phải successful result.

### 7.2. Hysteresis, duration và recovery

- Rule evaluation mỗi 1 phút hoặc theo SLO pipeline latency, có `for` duration để bỏ jitter; đừng nhân đôi thời gian làm alert đến quá muộn trong incident nhanh.
- `keep_firing_for` của Prometheus giúp giảm flapping khi condition tạm biến mất; cần test vì có thể giữ notification active sau phục hồi.
- Nếu collector ngừng gửi data, **không** để alert tự resolve như thể service đã khỏe; có no-data/heartbeat signal riêng.
- Window dài hỗ trợ budget consumption, window ngắn xác nhận hiện tượng đang tiếp diễn.
- Với low-traffic groups, giảm false positives bằng **minimum eligible operations và review absolute affected users**, nhưng không giấu P0.
- Quy tắc escalation của security có thể dùng **verified incident event** thay vì bình quân tỷ lệ.

### 7.3. Ngưỡng “for” không thay kiểm tác động

`for: 10m` cho network error rate có thể hợp lý nếu endpoint thường tự recover trong vài giây. Nhưng một callback làm B nhận ảnh A không được phép “đợi đủ 10 phút” vì tự biến thành mất bảo mật có thời gian ân hạn. Ràng buộc severity quan trọng hơn thói quen cấu hình metric.

## 8. Low-traffic cohort: một lỗi trên 10 yêu cầu không đồng nghĩa sự cố diện rộng

Trên một model iPhone cũ, region nhỏ hoặc cohort rollout 1%, trong 5 phút có thể chỉ có **10 eligible operations**. Một lỗi → 10% bad rate → burn100× với SLO99,9%, dù chỉ có **một** hành trình bị ảnh hưởng. [Google SRE Workbook — Low-Traffic Services](https://sre.google/workbook/alerting-on-slos/#low-traffic-services-and-error-budget-alerting) khuyến nghị cân nhắc signal phụ hoặc alert strategies cho traffic ít.

### 8.1. Policy mẫu theo volume

| Điều kiện | Cách xử lý reliability | Không được đánh đổi |
| --- | --- | --- |
| ≥1.000 eligible ops/5m | Có thể dùng ratio/burn và absolute impacted count | Still audit sample completeness |
| 50–999 ops/5m | Dùng longer windows/threshold + absolute failures | Không lờ nhóm OS/model bị fail nhiều |
| 1–49 ops/5m | Confidence low, synthetic probes và ticket, xem affected users | P0 privacy vẫn page |
| 0 eligible ops | No-data/inactivity check, không giả 0% failure | Backend/device telemetry có thể chết |
| 1 confirmed cross-tenant leak | Security incident regardless of denominator | Không threshold theo sample |
| 1 file proof permanently lost | Data integrity page/escalation theo severity | Không gọi “1/10000 rất nhỏ” |

**Số 1.000/50/49 là ngưỡng minh họa do nhóm tự đặt**, không phải Android/Apple guideline. Khi rollout chỉ có vài user, có thể phải dùng synthetic backend canary + real support reports để phát hiện. Không dùng `minimum sample` làm lý do “không alert” cho sự cố quyền dữ liệu nghiêm trọng.

### 8.2. Wilson interval, Bayesian hoặc ít nhất absolute count

Một rate 10% từ `1/10` rất bất định; 10% từ `1.000/10.000` có bằng chứng mạnh hơn về xu hướng. Có thể bổ sung **confidence interval**, Beta-binomial smoothing hoặc sequential tests; không được dùng smoothing để che actual privacy leak.

Nếu chỉ có một phép đo `0/10` bad, không nên kết luận true rate =0; đây chỉ là estimate của sample. Người trực cần hiển thị **numerator, denominator, sampling/consent coverage** bên cạnh tỷ lệ.

### 8.3. Một thiết bị ồn và nhiều người bị ảnh hưởng

~~~text
Cohort A (synthetic, 30m):
1 device, 300 retries, 900 WARN logs,
1 pending proof preserved, recovered in 4 minutes.

Cohort B:
65 distinct eligible logical operations from 60 devices,
20 deadline misses lasting >15 minutes, only 20 error logs.

Impact priority: Cohort B (many users' work delayed),
unless A has irrecoverable proof loss or a P0 data leak.
~~~

Đây là minh họa severity theo impact, không chứng minh “60 devices” là 60 người thực nếu shared devices; chú thích **distinct devices** và provider definition thay vì gọi unique humans.

## 9. Severity và pager policy: page chỉ khi người nhận có hành động an toàn

Không phải cảnh báo nào cũng cần SMS/lúc nửa đêm. Xây **tầng thông báo** gắn với downstream action và trách nhiệm.

| Level | Page tức thì? | Ví dụ | Hành động mong đợi |
| --- | --- | --- | --- |
| **SEV0 Security/Data** | Có sau xác minh đáng tin | B nhận proof A, receipt duplicated nghiêm trọng | Contain, revoke vulnerable feature, preserve evidence |
| **SEV1 User Journey** | Có | Login fail >burn, proof sync stall diện rộng | Thay config/rollback server, incident command |
| **SEV2 Targeted Regression** | On-call tùy blast radius | Android một model crash >threshold và đủ users | Rollout pause/ticket với ETA nội bộ |
| **SEV3 Diagnostic** | Không, ticket/dash | 5xx log spike nhỏ tự hồi phục | Triaging business hours |
| **Measurement Health** | Nhắc owner | Client SDK telemetry drop to zero | Kiểm pipeline, synthetic monitors |
| **Capacity Preventive** | Có khi có playbook | DB storage 95%, certificate expiry imminent | Thêm capacity/rotate an toàn |

### 9.1. Đặt owner trước khi đặt rule

Mỗi alert phải có:
- **Service và user journey** cụ thể, ví dụ `delivery-proof-sync`.
- **Severity và threshold** đã được review; một câu “đột biến log” không đủ.
- **Owner/on-call rota** có khả năng giảm tác động, người thay khi vắng.
- **Runbook link** đưa ra kiểm trạng thái, rollback/disable, chống data loss.
- **Source freshness**, measurement/data latency và confidence.
- **Release/build/OS cohort** để so sánh với baseline.
- **Dedupe grouping** để một incident không tạo 100 pages.
- **Escalation timeout** và người quyết định pause rollout.
- **Resolution check** trên user-facing outcomes, không phải “stacktrace ít lại”.

### 9.2. Vì sao không page cho mọi WARN/ERROR?

Logging severity là lựa chọn của lập trình viên; release mới có thể thêm DEBUG/WARN lines khiến alert volume tăng mà behavior không đổi. Một `404` khi người dùng mở link đã xóa có thể là expected handling, một `403` của B→73 là **bằng chứng authorization đang hoạt động**, không là backend outage. Ngược lại một `200` trả sai tenant là lỗi **security**, dù không hề có Error log. Alert phải hiểu **semantics**, không chỉ HTTP code.

## 10. Từ log tới incident: grouping, dedup và cardinality có kiểm soát

Vấn đề thường gặp là tạo một alert instance riêng cho mỗi `user_id`, `order_id`, `device_id`, `operation_id`, `request_path` động. Điều này làm bùng time series, tăng chi phí và **phát tán PII qua monitoring systems**.

### 10.1. Nhãn phù hợp vs không phù hợp

| Tín hiệu | Label bounded | Không đưa làm label |
| --- | --- | --- |
| Login failures | `platform, build, endpoint_group, region` | Email, IP raw, session token |
| Proof sync SLO | `platform, build, channel, network_type` | `op-73` cụ thể, order ID, tenant ID |
| Crash/ANR | `platform, app_version, OS_major, device_tier` | Full stacktrace, device serial, user ID |
| Privacy violation | `rule_id, severity, product_area` | User/order/proof IDs làm series |
| Rollout | `build, rollout_ring, platform` | Ngày sinh/device exact/user login |
| Telemetry health | `source, platform, pipeline_stage` | Arbitrary host/IP/user-provided strings |

**High-cardinality evidence** như operation ID có thể lưu trong audit/tracing kho truy cập có kiểm soát, không làm Prometheus label. Nếu cần correlate, dùng trace ID **opaque, random và tách khỏi customer identity**; vẫn phải xét PII classification và TTL.

### 10.2. Correlate theo logical operation mà không tạo 500 incidents

~~~text
One op-73:
  500 HTTP retries → 500 network attempt logs
  3 app repositories log the same timeout
  2 background workers re-evaluate constraints
  1 logical operation and 1 user-facing proof workflow

Dedupe key for reliability:
  service + impact_type + release_ring + affected_cohort
  with bounded set of labels; not per retry or user ID.

Security evidence:
  authoritative verification that B accessed A's proof.
  Open one SEV0 incident, correlate all relevant traces,
  preserve private evidence separately.
~~~

### 10.3. Grouping vs suppression

- Group alerts cùng **root incident** để tránh 200 notifications, nhưng giữ count of affected users/operations.
- **Inhibition**: khi root backend outage page, tạm giảm subordinate SDK timeout notifications với cùng scope; không suppress unrelated privacy violations.
- **Silence**: dùng có hạn/owner/expiry khi bảo trì dự kiến, không im lặng vô thời hạn.
- **Dedupe**: cùng incident không tạo nhiều pages từ mỗi pod/retry, nhưng phân biệt incident mới nếu regression sau fix.
- **Routing**: team mobile nhận crash/ANR; backend nhận auth/receipt; security nhận cross-tenant leak; SRE phối hợp severity user impact.

## 11. Android vitals: nhìn tỷ lệ user-perceived crash và ANR, không chỉ stacktrace

[Android vitals — Crashes](https://developer.android.com/google/play/vitals/crash) và [ANRs](https://developer.android.com/google/play/vitals/anr) đo ảnh hưởng từ thiết bị Android trên Google Play:

- **User-perceived crash rate**: phần trăm active device-users trong ngày gặp ít nhất một crash khi app đang được sử dụng (ví dụ Activity hiển thị hoặc foreground service).
- **User-perceived ANR rate**: phần trăm active device-users trong ngày gặp ít nhất một ANR mà user có khả năng thấy; Android vitals hiện tính `Input dispatching timed out` vào nhóm user-perceived.
- **Multiple crash/ANR rate**: tỷ lệ users gặp lặp lại nhiều lần, giúp nhận diện crash loops.
- **Overall** và **per-device model** khác nhau; một model fail nghiêm trọng có thể chìm trong tỷ lệ toàn app.

### 11.1. Mốc Google Play cần phân biệt với ngưỡng cảnh báo nội bộ

Theo tài liệu Android vitals tại thời điểm 15/12/2026, Google Play có **bad-behavior thresholds**:
- User-perceived crash rate **≥1,09% overall**, **≥8% per phone model**.
- User-perceived ANR rate **≥0,47% overall**, **≥8% per phone model**.

[Play Console Help — Android vitals quality](https://support.google.com/googleplay/android-developer/answer/9844486) giải thích các thresholds có thể ảnh hưởng discoverability và được đánh giá trên dữ liệu đủ thời gian (thường 28 ngày, có thể sớm khi có spike). **Không dùng 1,09% làm ngưỡng page đầu tiên** nếu sản phẩm muốn cảnh báo trước khi bị Play đánh giá xấu: SLO nội bộ và burn rate có thể cần chặt hơn. Đồng thời **không coi threshold 0,47%** như một “định luật” mọi loại latency.

### 11.2. Ví dụ aggregate che nhóm thiết bị

~~~text
Android cohort synthetic, 1 day:
Total observed daily active device-users: 100,000
User-perceived crash affected devices: 500 → 0.50% overall

Model "M-small": 500 observed daily active devices
Affected on M-small: 50 → 10.0% for model
Other models: 450/99,500 ≈ 0.452%.

Interpretation:
Overall 0.50% below Play overall bad-behavior
crash threshold 1.09%, BUT model M-small is
above Play per-model 8% threshold.

Impact:
Targeted cohort of 50 active device-users is affected.
Do not wait for overall rate to exceed 1.09%.
~~~

**50 affected device-users không nhất thiết là 50 con người độc lập**; phải dùng provider definition. Chọn release ring/model/OS và so baseline cùng nhóm, sau đó ticket/page theo severity, crash loop và workaround. Ví dụ giả lập không phải kết quả trên Play Console.

### 11.3. Android-only monitoring bổ sung

- `WorkManager` bị trì hoãn do constraints/battery standby: đo **user journey pending age**, không page mọi “work not run in 10s”.
- Foreground service start restrictions trên OS mới có thể gây lỗi workflow; cần đo ảnh hưởng trong app và cohort OS.
- Low-memory kills/app not responding, battery/partial wake locks, startup time và slow rendering là tín hiệu hữu ích, nhưng **nêu user consequence**.
- Play Console không đủ realtime cho mọi incident phút đầu; bổ sung backend outcomes, Crashlytics velocity, server synthetic probes và release logs.
- Không gửi GPS/order/proof raw vào monitoring tags chỉ để phân tách crash by region.

## 12. Apple MetricKit, crash reports và iOS release: hiểu giới hạn độ trễ

Apple [MetricKit](https://developer.apple.com/documentation/metrickit) thu hiệu năng/năng lượng/diagnostics được hệ thống tạo trên thiết bị iOS thực. Theo tài liệu, **metric reports về khoảng 24 giờ trước** được hệ thống giao cho app **không quá một lần mỗi ngày**, còn diagnostic reports có cơ chế giao nhanh hơn trên OS được hỗ trợ. Vì thế, **MetricKit daily payload không phải pager realtime** cho sự cố xuất hiện 5 phút sau rollout.

### 12.1. Nguồn iOS cho từng mục tiêu

| Nguồn | Có thể giúp đo | Không nên kỳ vọng |
| --- | --- | --- |
| MetricKit daily metrics | Launch duration, hang, memory, battery/performance distributions | Chi tiết realtime từng request |
| MetricKit diagnostics | Crash/hang/resource diagnostic được hệ thống cung cấp | 100% incidents ngay lập tức |
| Apple App Store Connect analytics | Adoption, crash trends, store context | Low-latency all-user operational SLI |
| Xcode Organizer/Crash reports | Crash symbolication và clusters | Proof sync authoritative receipts |
| Third-party crash SDK đã thẩm định | Crash-free user/version and velocity | Đại diện toàn user nếu coverage có consent gap |
| Backend API/receipt ledger | Auth/receipt/deadline SLI của online requests | Biết local proof chưa bao giờ lên mạng |
| In-app operational progress (privacy-safe) | Pending age/staged durable file | Đồng nghĩa backend đã commit |

### 12.2. dSYM và provenance để không nhầm “đã sửa”

Một crash report build `421` phải symbolicate bằng **dSYM có Mach-O UUID khớp binary 421**, không dùng dSYM của build `422` chỉ vì source tương tự. Phải gắn telemetry với `app_version/build/OS_major/release_ring` và phân biệt TestFlight với App Store. Một crash tăng ở iOS18 trong cohort 5% sau build422 có thể là regression, nhưng cần xác nhận **actual installed build**, không suy từ release date.

### 12.3. Khi MetricKit chậm hoặc không có payload

- Chờ metric daily window không có nghĩa users khỏe; phải dựa vào backend readiness, synthetic tests, early crash signals và feedback.
- Nếu app bị kill/tracking opt-out, telemetry có thể không phát hoặc gửi muộn; theo dõi **source freshness** và denominator coverage.
- Không gom một `MXCrashDiagnostic` thành count of distinct users nếu identifier/user scope không có; giữ schema provider.
- Apple đang bổ sung MetricKit APIs theo OS mới (ví dụ `MetricManager` async report APIs từ iOS27); **pin API đúng deployment target** thay vì copy một snippet mới cho tất cả iOS versions.
- Quá trình symbolication/logging có thể chứa đường dẫn/metadata riêng tư; chỉ lưu access-controlled evidence.

## 13. Firebase Crashlytics: issue mới, regression và velocity có giá trị khác nhau

[Firebase Crashlytics Alerting](https://firebase.google.com/docs/crashlytics/alerts) hỗ trợ new fatal/non-fatal, regressed, trending, increasing-velocity issues. **Velocity** dành cho mobile đo một crash/ANR **issue cluster** có tác động tăng theo phần trăm users trong **khoảng 30 phút theo app version**. [Configure velocity alerts](https://firebase.google.com/docs/crashlytics/alerts-default) cho phép ngưỡng theo percentage và minimum impacted users (theo tài liệu, tối thiểu từ 10).

### 13.1. Vì sao issue count thô có thể đánh lừa

| Crashlytics signal | Diễn giải | Định tuyến |
| --- | --- | --- |
| New non-fatal issue | Một loại exception chưa thấy | Ticket nếu không user-impact |
| New fatal affecting 1 QA build | Cần phân biệt environment | Investigate, không tự page tất cả |
| Regressed issue | Lỗi đã closed nay xuất hiện lại | Compare build/adoption và affected users |
| Velocity high, many affected users | Blast radius đang tăng | Candidate page/P1 |
| Crash-free users giảm trong rollout ring | Regression có tác động | Pause ring/QA |
| Crashlytics traffic bằng 0 | Có thể SDK down/consent issue | Telemetry health, **không** báo 100% crash-free |

### 13.2. Crash-free users công thức đúng

[Crashlytics Crash-free metrics](https://firebase.google.com/docs/crashlytics/crash-free-metrics) định nghĩa crash-free users theo time range:

\[
\text{CrashFreeUsers}=1-\frac{\text{CrashedUniqueUsers}}{\text{AllObservedUsers}}.
\]

Nếu **2.000 observed users** có **30 unique users crash** trong cùng khoảng đo: crash-free = `1−30/2000 =98,5%`; crash-affected =`1,5%`. Nếu 30 users tạo tổng **900 crash events** do crash loop, vẫn là **30 users affected**, không là `900/2000 = 45%`.

### 13.3. Thiết lập alert có chống noise

- Bật channel cho alert types thực sự có hành động; không route mọi new non-fatal tới pager.
- Tối thiểu user impacted và percentage threshold có thể giúp phân biệt một thiết bị crash lặp.
- Xem severity/tenant/device/source build; high fatality trong ring mới có thể cần pause rollout sớm hơn.
- Xác nhận SDK collection/consent/privacy status; các consent restrictions không được “khắc phục” bằng thu ID trái phép.
- **Không** so trực tiếp Crashlytics `crash-free sessions` với Android vitals `user-perceived crash rate per daily active device` rồi kết luận lệch do app bug; khác dataset/timeframe/user definitions.
- Duy trì source freshness: nếu SDK không có dữ liệu trong build mới, tạo alert mất quan sát, không coi crash-free users =100%.

## 14. Backend-first impact: login, authorization, receipt và API contract

Ứng dụng mobile có thể **không gửi event** khi offline hoặc process bị kill; backend thường cung cấp tín hiệu đáng tin về **online transactions**. Tuy nhiên, backend không tự thấy tất cả user local state. Để đo đúng hành trình, ghép **backend authoritative outcomes** với **privacy-safe client status** và hỗ trợ khi vắng telemetry.

### 14.1. Trường hợp `HTTP 403` và `HTTP 200`

| Backend response | Context | Có phải lỗi? |
| --- | --- | --- |
| B→order73 = `403` | B không được phép | **ĐÚNG**, không alert outage |
| B→order73 = `200` | B được trả proof A | **P0 security**, dù request success |
| A→order73 = `200` | A authorized | Success nếu payload đúng |
| A upload `op-73` = `202` | Server accepted queued job | Chưa chứng minh receipt đã commit |
| A upload `op-73` = `200` + `BB-73` | Authoritative receipt, owner checked | Business outcome success |
| Retry 500 attempts `503` | Cùng `op-73`, chưa có ACK | 1 logical pending operation, không 500 proof failures |
| Unknown backend response | Client offline | Không thể suy server committed/not committed | Dùng reconcile |

### 14.2. Ba phép đo độc lập

1. **Authentication failure impact:** valid login workflows / eligible login attempts, tách sai mật khẩu cố ý khỏi hệ thống timeout. Login success không được tính chỉ vì HTTP200 nếu token không có đúng scope.
2. **Authorization violation:** `forbidden_success_total` từ test probe/audit rule; có thể page khi có **một** giao dịch xác minh thành công trái phép. Không định mức “cho phép 0,1% violations”.
3. **Idempotent receipts:** unique `receipt_id` gắn một `op_id` cùng owner; alert nếu **một op có nhiều authoritative receipts** hoặc server commit sai owner. Operation ID cần giữ private audit, không đưa làm metric label.

### 14.3. Cần đo offline proof end-to-end

Một lệnh `WorkManager` hoặc `URLSession` hoàn tất network request không chứng minh user nhìn thấy receipt. UI có thể hiển thị “Đã đồng bộ” khi server chưa commit, ACK bị mất hoặc local database transaction chưa cập nhật. SLI phải dựa trên **tình trạng authoritative receipt được client reconcile và hiển thị đúng account** (khi thiết bị có điều kiện kết nối), có đủ tracking các stage và timeouts.

## 15. Offline-first alerting: pending không phải failure, nhưng dữ liệu mất luôn nghiêm trọng

Một app giao nhận phải hoạt động offline; do đó alert kiểu `upload_jobs_pending > 0` sẽ báo cả khi user đi qua vùng không có sóng và hệ điều hành trì hoãn background work theo chính sách tiết kiệm pin.

### 15.1. Tình trạng hàng đợi theo vòng đời

~~~mermaid
flowchart TD
 A["A stages private proof-73 (18 MiB)"]
 B["Commit file/hash/owner/op-73 durably"]
 C["PENDING_OFFLINE (valid state)"]
 D["ELIGIBLE_ONLINE"]
 E["Upload / retry same op-73"]
 F{"Authoritative server receipt?"}
 G["ACKED and reconciled in A UI"]
 H["UNKNOWN: preserve and reconcile"]
 I["Persisted across app restart/update"]
 J["Account B never sees A proof"]
 A --> B --> C --> D --> E --> F
 F -->|Yes, BB-73| G
 F -->|No or lost ACK| H --> I --> D
 H --> J
~~~

### 15.2. Phân biệt ba loại thời gian

- **Offline pending age:** thời gian từ local stage, dùng cho UX “chưa đồng bộ”, không tự là failure.
- **Eligible online wait time:** tổng/cửa sổ thời gian thiết bị có thể sync theo OS/network policy, dùng cho deadline reliability.
- **Business deadline:** ví dụ user cần receipt trước khi hoàn tất ca; chậm có hậu quả dù OS chưa cho background task chạy.

Tính toán deadline phải tránh dựa hoàn toàn vào wall-clock của thiết bị (thay đổi timezone/date). Dùng server timestamps/monotonic duration khi có và ghi các đoạn offline/eligible rõ. Không tính `0 phép thử hiện hữu` thành 0% failure.

### 15.3. Những cảnh báo đúng cho offline data

| Tín hiệu | Action | Severity |
| --- | --- | --- |
| Pending age tăng trên thiết bị offline hợp lệ | UI hint, telemetry summary khi có sync | Không page mặc định |
| Eligible-online proof >15 phút không receipt, nhiều unique ops | Điều tra server/client background regression | P1/P2 theo blast radius |
| Pending local file disappeared after update421→422 | Nguy cơ data loss, recovery | P0/P1 dù 1 case |
| Backend nhận `op-73` nhiều retries nhưng 2 `BB-73` | Integrity failure | P0 |
| A logout/B login khiến B thấy proof A | Cross-tenant privacy | P0 |
| App crash count thấp nhưng 200 proofs không reconciled | Journeys blocked | P1 |
| WorkManager task không chạy đúng thời điểm kỳ vọng khi OS constraints | Không tự coi fail | Check actual eligibility |
| iOS `BGTaskScheduler` không được gọi ngay | Expected OS discretion | Alert only user impact, not task scheduling tick |
| Server cache miss/progress event thiếu | Có thể telemetry missing | Verify authoritative state |

## 16. Release rings, baseline và cohort: tránh làm mờ regression sau cập nhật

Một phiên bản mới `422` có thể chỉ được cài trên **5% thiết bị** trong vài giờ. Dashboard global vẫn chủ yếu phản ánh `421`, do đó tỷ lệ crash tổng có vẻ bình thường khi `422` đang gây lỗi nghiêm trọng.

### 16.1. Bảng giám sát release 421 vs 422 (giả định)

~~~text
Observation window 30 minutes; comparable device/OS mix:
Build 421 control:  4,000 observed users, 8 crash affected
                    => 8/4000 = 0.20%.
Build 422 canary:     500 observed users, 20 crash affected
                    => 20/500 = 4.00%.
Relative risk ratio: 4.00%/0.20% = 20x.
Absolute increase: 4.00% - 0.20% = 3.8 percentage points.

Combined naively:
28 crash affected / 4,500 users ~= 0.622%.
The pooled rate hides a severe regression in build 422.
~~~

Đây là số liệu synthetic trên cohort **định nghĩa cùng kiểu observed user**. Một dashboard pooled `0,622%` có thể qua threshold nội bộ, trong khi canary riêng đạt `4%`. Không báo 20 crashed users là 20 users đã mất proof nếu crash không xảy ra ở workflow đó.

### 16.2. Baseline công bằng

- So **đúng platform/OS major/device tier/network/region** và cùng time-of-day nếu có seasonality.
- Chỉ so **eligible observed users** với denominator cùng định nghĩa; đừng lấy crash-free sessions Firebase chia DAU Play.
- Dùng source build/version từ **actual installed binary**, không infer từ ngày release.
- Xem ring/country targeting: một ring nhỏ có nhiều low-memory devices có thể bất lợi khác global.
- A/B control không hẳn randomized population khi Play/App Store staged cohorts do selection/OS adoption; cần cân nhắc khác biệt.
- Nếu ring mới chưa đủ sample, dùng canary synthetic outcomes và credible risk, không “chờ 1.000 logs”.
- Nếu P0 privacy/data-loss, **dừng rollout khi có bằng chứng** bất kể statistical significance.

### 16.3. Pausing rollout không tự sửa thiết bị đã cập nhật

Pause phased rollout hạn chế **người cài mới**, nhưng không tự downgrade binary đã cài. Cần server-side mitigation an toàn, hotfix theo Store, fallback/recovery và support khi có proof chưa ACK. Không khuyên uninstall khi app còn local data chưa đồng bộ.

## 17. Telemetry là hệ thống có thể hỏng: không có log không có nghĩa “khỏe”

Sau update, Analytics/Crashlytics có thể đổi consent defaults, SDK network lỗi, version tag mất, app crash trước SDK init hoặc privacy settings không cho optional tracking. Dashboard hiển thị **0 crashes** có thể vì **0 measurements**.

### 17.1. Guardrails đo tính toàn vẹn

| Guardrail | Kiểm gì? | Action |
| --- | --- | --- |
| Source heartbeat | Collector/exporter còn gửi đúng nhịp? | Alert observability owner, không gửi false healthy |
| Denominator floor | Đủ sample để ước lượng ratio? | Unknown/low-confidence warning |
| Release coverage | Build422 có data sau devices install? | Kiểm SDK initialization, legal coverage |
| Event-time lag | Client batch offline gửi trễ bao lâu? | Mark incomplete/watermark |
| Cardinality growth | New labels có user/order IDs/dynamic paths? | Reject schema, security/cost review |
| Duplicate events | Retry nhân metric business outcomes? | Dedup aggregation |
| Consent coverage | Bao nhiêu người từ chối optional telemetry? | Backend/synthetic operational signals |
| Synthetic probe | Login/receipt flow vẫn đúng? | Detect independent of SDK |
| Clock sanity | Device time bị thay? | Validate event-time/UTC/monotonic |
| Data retention | Dashboard có raw PII? | Redact/delete theo privacy policy |

### 17.2. Đo completeness không tạo tracking mới

Mục tiêu là **kiểm phép đo có đáng tin không**, không lách ATT/consent để thu dữ liệu mọi user. Backend auth/receipt có legal basis phục vụ nghiệp vụ riêng và không tự trở thành source marketing attribution. Nếu SDK telemetry chỉ bao phủ 30% app instances với selection bias, phải ghi **observed users** và coverage, không tuyên bố 70% còn lại không crash.

### 17.3. No-data rule độc lập

~~~text
Telemetry source A: No samples for 15 minutes.
Dashboard expression: empty vector / null.

WRONG: Render 0% failure and mark SLO PASS.
RIGHT: Set SLI status UNKNOWN / INCOMPLETE.
       Run independent synthetic canary.
       Alert instrumentation/collector owner.
       Keep P0 auth/data checks active.
~~~

Không biến mọi đêm ít traffic thành incident "collector dead": cân nhắc expected traffic, exporter heartbeat, rollout state và windows.

## 18. Kiến trúc cảnh báo: metrics phát hiện, logs/traces giải thích

Một hệ thống hậu phát hành phải phân lớp và tôn trọng ranh giới quyền riêng tư:

~~~mermaid
flowchart TD
 A["Mobile journeys iOS / Android"]
 B["Backend auth/order/receipt ledger"]
 C["Privacy-safe client SLI emitters"]
 D["Android vitals / Crashlytics / MetricKit"]
 E["Collector with validated schema"]
 F["SLI: user/operation/window/build"]
 G["Burn rate + P0 invariants + no-data"]
 H["Alert routing: dedup/inhibit/escalation"]
 I["On-call with actionable runbook"]
 J["Private logs/traces for root cause"]
 K["Containment + release pause/patch"]
 A --> C --> E
 A --> D --> E
 B --> E
 E --> F --> G --> H --> I --> K
 I --> J
~~~

### 18.1. Tín hiệu primary và secondary

- **Primary user-impact signals**: login failures, proof sync deadline misses, user-perceived crash/ANR rate, verified tenant breach, duplicate receipt.
- **Secondary debugging**: exception type/stack, DB latency, retry queue depth, OS wakeups, SDK version, network type, memory.
- **Preventive**: disk capacity, certificate expiry, dependency quota, job runner blocked có imminent user impact và playbook.
- **Measurement health**: missing/late telemetry, denominator collapse, SDK update drop.
- **Business guardrails**: unacked proof count/age, support complaints, critical-path completion; không trộn marketing conversion với reliability khi consent khác.

### 18.2. Aggregator trước Alertmanager

1. Client/backend ghi **typed outcome events** với bounded product/service metadata.
2. Aggregator dedup operations theo ref private/secure, tính good/bad **mỗi logical operation một lần**.
3. Export counters sang Prometheus với bounded labels, không user/order IDs.
4. Prometheus recording/alerting rules tính ratio/burn, no-data, P0.
5. Alertmanager/grouping/inhibition/pager chuyển cho đội có runbook.
6. Điều tra high-cardinality audit ở storage riêng có RBAC; only opaque correlation IDs vào alert.

**Prometheus scrape không tự hiểu logical operation**: nếu backend export HTTP retry attempts như unique business failures, PromQL ratio đúng syntax vẫn sai tác động.

## 19. Prometheus recording rules: định nghĩa metric đúng đơn vị nghiệp vụ

Các tên metric dưới đây là **custom metrics do Delivery backend/aggregator phải tự triển khai**, **không phải** metric mặc định từ Android, Firebase, Apple hoặc Prometheus.

| Custom metric | Type | Đơn vị rõ |
| --- | --- | --- |
| `delivery_proof_outcome_total{outcome="good|bad"}` | Counter | Mỗi eligible logical operation được phân loại một lần tại completion/deadline |
| `delivery_verified_tenant_violation_total{rule="forbidden_read_success"}` | Counter | Sự kiện forbidden read được kiểm chứng |
| `delivery_verified_duplicate_receipt_total` | Counter | Một op có nhiều authoritative receipts đã xác minh |
| `delivery_collector_heartbeat_timestamp_seconds{source=...}` | Gauge | Server UTC timestamp của exporter heartbeat |
| `delivery_proof_pending_age_seconds_bucket` | Histogram | Distribution pending age theo bounded cohorts |
| `delivery_release_installed_observed_total{build=...}` | Counter | Observed version signals, không phải installs thực toàn population |

### 19.1. Recording rules minh họa có zero-fill điều kiện

~~~yaml
groups:
  - name: delivery-proof-sli
    interval: 1m
    rules:
      - record: delivery:proof_ops_bad:sum5m
        expr: |
          (
            sum by (platform, build, rollout_ring) (
              increase(
                delivery_proof_outcome_total{outcome="bad"}[5m]
              )
            )
            or on (platform, build, rollout_ring)
            (
              0 * sum by (platform, build, rollout_ring) (
                increase(
                  delivery_proof_outcome_total{
                    outcome=~"good|bad"
                  }[5m]
                )
              )
            )
          )
      - record: delivery:proof_ops_all:sum5m
        expr: |
          sum by (platform, build, rollout_ring) (
            increase(
              delivery_proof_outcome_total{
                outcome=~"good|bad"
              }[5m]
            )
          )
      - record: delivery:proof_bad_ratio:5m
        expr: |
          delivery:proof_ops_bad:sum5m
          /
          clamp_min(delivery:proof_ops_all:sum5m, 1)
~~~

**Để dùng được**, exporter phải có consistent labels `platform/build/rollout_ring`, counter không tạo high-cardinality time series và **good/bad phải là outcomes hoàn chỉnh, mutually exclusive của same eligible population**. Khi một cohort chỉ có `good` mà chưa có bad series, zero-fill numerator dựa vào denominator hiện hữu là hợp lý; nếu **không có denominator series**, expression không được coi là 0% errors. Với `delivery:proof_ops_all:sum5m=0`, ratio0 chỉ là giá trị tính toán; alert cần traffic floor và no-data signals.

### 19.2. Để triển khai MWMB đầy đủ

Tạo các recording rules `delivery:proof_bad_ratio:1h`, `:30m`, `:6h` và `delivery:proof_ops_all:sum30m` bằng **chính thuật toán đo operations và zero-fill tương ứng**, thay window `5m` bằng `1h/30m/6h`. Với slow-burn, thêm `:3d` và `:6h` theo policy. **Không được copy alert expression rồi quên tạo recording rules**, hoặc so `bad_ratio:1h` của API HTTP attempts với `bad_ratio:5m` của logical operations.

### 19.3. PromQL sai nhưng rất dễ tưởng đúng

~~~promql
# BAD — counts individual retry attempts as failed user journeys.
sum(rate(http_requests_total{status=~"5.."}[5m]))

# BAD — a missing optional client SDK can return zero samples.
# A dashboard showing no value does not mean "zero crashes".

# GOOD DIRECTION — monitor logical bad operations relative
# to all eligible classified logical operations, plus sample floor.
delivery:proof_bad_ratio:5m
and on(platform, build, rollout_ring)
delivery:proof_ops_all:sum5m >= 100
~~~

Biểu thức đầu không có denominator, không thể nói percentage; nó chỉ đo 5xx attempts/sec. Có thể đưa vào dashboard để tìm nguyên nhân sau khi SLO alert nổ.

## 20. Prometheus alert rules: fast burn, verified data-integrity và no-data

Một rule production phải có **metric source**, labels, owner, traffic floor, severity, runbook và test fixtures. File YAML sau **chỉ là ví dụ chưa deploy**.

### 20.1. Rule group minh họa

~~~yaml
groups:
  - name: delivery-impact-alerts
    interval: 1m
    rules:
      - alert: DeliveryProofSyncFastBurn
        expr: |
          (
            delivery:proof_bad_ratio:1h > 0.0144
            and on (platform, build, rollout_ring)
            delivery:proof_bad_ratio:5m > 0.0144
          )
          and on (platform, build, rollout_ring)
          delivery:proof_ops_all:sum5m >= 100
        for: 2m
        keep_firing_for: 5m
        labels:
          severity: page
          team: mobile-backend
        annotations:
          summary: "User proof sync SLO fast burn (cohort)"
          runbook_url: "https://runbooks.example.invalid/proof-sync"

      - alert: DeliveryVerifiedTenantDataExposure
        expr: |
          sum by (rule) (
            increase(
              delivery_verified_tenant_violation_total{
                rule="forbidden_read_success"
              }[5m]
            )
          ) > 0
        labels:
          severity: page
          team: security
        annotations:
          summary: "Verified forbidden cross-tenant data access"
          runbook_url: "https://runbooks.example.invalid/privacy"

      - alert: DeliveryVerifiedDuplicateReceipt
        expr: |
          sum(
            increase(
              delivery_verified_duplicate_receipt_total[5m]
            )
          ) > 0
        labels:
          severity: page
          team: mobile-backend
        annotations:
          summary: "Duplicate authoritative receipt confirmed"
          runbook_url: "https://runbooks.example.invalid/idempotency"

      - alert: DeliveryCollectorHeartbeatMissing
        expr: |
          absent_over_time(
            delivery_collector_heartbeat_timestamp_seconds{
              source="mobile-sli-exporter"
            }[15m]
          )
        for: 2m
        labels:
          severity: ticket
          team: observability
        annotations:
          summary: "Mobile SLI exporter has no heartbeat samples"
          runbook_url: "https://runbooks.example.invalid/telemetry"
~~~

### 20.2. Điều kiện cần trước khi bật rule

1. `delivery:proof_bad_ratio:1h` là **recording rule khác** (mục19 chỉ nêu cách tạo, chưa triển khai). Không thể chạy nhóm alert này độc lập nếu thiếu đủ recording rules/metric sources.
2. `DeliveryCollectorHeartbeatMissing` dùng `absent_over_time` để phát hiện **không có sample**. Nếu exporter vẫn gửi **giá trị timestamp cũ** ở mỗi scrape, cần thêm biểu thức `time() - max(delivery_collector_heartbeat_timestamp_seconds{...}) > 900` và guard no-data, không chỉ absent.
3. `for:2m` và `keep_firing_for:5m` là **giá trị ví dụ** cần tune theo severity, ingest latency và evaluation. Verified data exposure không đợi `for` 10 phút để coi là P0.
4. `delivery_verified_*` chỉ được tăng từ **trusted audit/dedup**, không từ user-provided arbitrary log text; nếu backend lỗi authorization nhưng không phát ra detection metric, rule sẽ không thấy. Cần negative canaries/server audits để đo.
5. **Không đưa user/order/tenant IDs vào labels/annotations**; link evidence private trong incident system.
6. `runbooks.example.invalid` là địa chỉ giả, không có runbook live; phải thay/kiểm trước release.
7. Chạy `promtool check rules` và `promtool test rules` trong CI trên **file rules có thật**, test counter reset, zero denominator, missing series, good-only cohort, low traffic, overlapping windows, alert recovery, no-data và labels.
8. Alertmanager grouping/inhibition phải tránh suppress **security P0** chỉ vì backend root outage đang nổ page.

### 20.3. Không chỉ có MWMB

MWMB 1h/5m có thể mất vài phút để nổ khi outage vừa bắt đầu vì long window chưa cao. Nếu product cần detection gần tức thì cho **gần 100% outage**, thêm **synthetic probe end-to-end** hoặc catastrophic impact threshold riêng, với minimum evidence và runbook. Không chuyển sang `ERROR_LOG_COUNT>0` để “rút ngắn” detection vì dễ bị retry spam.

## 21. Kotlin: policy kiểm cảnh báo theo tác động có thể unit-test

Một service backend hoặc shared Kotlin module có thể dùng **policy thuần** để quyết định `page/ticket/no-data` trước khi gọi paging service. Mẫu dưới đây **không phải Android vitals API** và **không gửi pager**, chỉ kiểm logic với dữ liệu đầu vào đã được aggregation đáng tin.

### 21.1. Loại dữ liệu và công thức

~~~kotlin
enum class AlertDecision {
    PAGE_SECURITY,
    PAGE_RELIABILITY,
    TICKET,
    OBSERVE,
    DATA_UNKNOWN
}

data class ImpactWindow(
    val eligibleOperations5m: Int,
    val badOperations5m: Int,
    val eligibleOperations1h: Int,
    val badOperations1h: Int,
    val affectedDistinctUsers5m: Int,
    val sourceFresh: Boolean,
    val verifiedCrossTenantExposure: Boolean,
    val verifiedDuplicateReceipt: Boolean
)

fun decideImpactAlert(
    window: ImpactWindow,
    minimumTraffic5m: Int = 100,
    sloBadFractionBudget: Double = 0.001
): AlertDecision {
    // These are hard safety gates, not statistical rate tests.
    if (window.verifiedCrossTenantExposure ||
        window.verifiedDuplicateReceipt) {
        return AlertDecision.PAGE_SECURITY
    }

    // Negative samples/inconsistent aggregate -> no "healthy" claim.
    if (!window.sourceFresh ||
        window.eligibleOperations5m < 0 ||
        window.eligibleOperations1h < 0 ||
        window.badOperations5m < 0 ||
        window.badOperations1h < 0 ||
        window.badOperations5m > window.eligibleOperations5m ||
        window.badOperations1h > window.eligibleOperations1h ||
        window.affectedDistinctUsers5m < 0 ||
        minimumTraffic5m <= 0 ||
        sloBadFractionBudget <= 0.0 ||
        sloBadFractionBudget >= 1.0
    ) {
        return AlertDecision.DATA_UNKNOWN
    }

    val enoughTraffic =
        window.eligibleOperations5m >= minimumTraffic5m &&
        window.eligibleOperations1h >= minimumTraffic5m

    if (!enoughTraffic) {
        // Low-sample impact deserves investigation,
        // not a false high-confidence high-burn page.
        return if (window.affectedDistinctUsers5m >= 5) {
            AlertDecision.TICKET
        } else {
            AlertDecision.DATA_UNKNOWN
        }
    }

    val badRatio5m =
        window.badOperations5m.toDouble() /
            window.eligibleOperations5m
    val badRatio1h =
        window.badOperations1h.toDouble() /
            window.eligibleOperations1h
    val burn5m = badRatio5m / sloBadFractionBudget
    val burn1h = badRatio1h / sloBadFractionBudget

    if (burn5m > 14.4 && burn1h > 14.4) {
        return AlertDecision.PAGE_RELIABILITY
    }

    if (window.affectedDistinctUsers5m >= 5 &&
        (burn5m > 6.0 || burn1h > 6.0)) {
        return AlertDecision.TICKET
    }

    return AlertDecision.OBSERVE
}
~~~

**Giới hạn:** Ngưỡng `5 users`, `100 eligible ops` và `>6×` là **policy ví dụ**, không phải Google/Android yêu cầu. Các aggregation events phải xét cùng window/time/unique user definition. Đo `affectedDistinctUsers5m` có thể bị bias do consent/SDK coverage, không tự dùng raw IDFA hay token. `PAGE_SECURITY` ở đây gồm cả duplicate receipt, team thực có thể route integrity page cho backend/data owner thay vì security; mục đích là **không lọt do ít log**. Code không xác minh true severity của metric nguồn; cần trusted audit.

### 21.2. Đừng áp gate cho operational work

Kotlin trên chỉ quyết định **alert**; không được gọi `decideImpactAlert` để cho phép upload `proof-73` của A. Auth và idempotency phải được enforce ở server. Phép đo private phải dựa trên incident event đã verified; không để client tùy ý gửi `verifiedCrossTenantExposure=true` và làm pager spam.

## 22. JUnit: kiểm ồn, nghiêm trọng, no-data và hai cửa sổ

### 22.1. Test policy với tình huống độc lập

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ImpactAlertDecisionTest {
    private fun sample(
        n5: Int = 2000,
        bad5: Int = 0,
        n1h: Int = 25000,
        bad1h: Int = 0,
        affected: Int = 0,
        sourceFresh: Boolean = true,
        breach: Boolean = false,
        duplicate: Boolean = false
    ) = ImpactWindow(
        eligibleOperations5m = n5,
        badOperations5m = bad5,
        eligibleOperations1h = n1h,
        badOperations1h = bad1h,
        affectedDistinctUsers5m = affected,
        sourceFresh = sourceFresh,
        verifiedCrossTenantExposure = breach,
        verifiedDuplicateReceipt = duplicate
    )

    @Test fun logsDoNotEnterImpactDecision() {
        // One user can generate 1,500 retry logs while
        // logical operations remain successful.
        assertEquals(
            AlertDecision.OBSERVE,
            decideImpactAlert(sample())
        )
    }

    @Test fun verifiedForbiddenReadPagesRegardlessOfVolume() {
        assertEquals(
            AlertDecision.PAGE_SECURITY,
            decideImpactAlert(
                sample(n5 = 1, n1h = 1, breach = true)
            )
        )
    }

    @Test fun duplicateAuthoritativeReceiptAlsoPages() {
        assertEquals(
            AlertDecision.PAGE_SECURITY,
            decideImpactAlert(
                sample(n5 = 1, n1h = 1, duplicate = true)
            )
        )
    }

    @Test fun bothBurnWindowsHighCauseReliabilityPage() {
        // 32/2000 = 1.6% = 16x of 0.1% budget
        // 400/25000 = 1.6% = 16x
        assertEquals(
            AlertDecision.PAGE_RELIABILITY,
            decideImpactAlert(
                sample(bad5 = 32, bad1h = 400, affected = 30)
            )
        )
    }

    @Test fun historicalSpikeButRecoveryDoesNotPage() {
        // 1h high; 5m zero after recovery.
        assertEquals(
            AlertDecision.TICKET,
            decideImpactAlert(
                sample(bad5 = 0, bad1h = 400, affected = 10)
            )
        )
    }

    @Test fun OneBadEventOutOfTenDoesNotAutoPage() {
        assertEquals(
            AlertDecision.DATA_UNKNOWN,
            decideImpactAlert(
                sample(
                    n5 = 10, bad5 = 1,
                    n1h = 10, bad1h = 1,
                    affected = 1
                )
            )
        )
    }

    @Test fun lowVolumeFiveAffectedGetsTicket() {
        assertEquals(
            AlertDecision.TICKET,
            decideImpactAlert(
                sample(
                    n5 = 10, bad5 = 5,
                    n1h = 50, bad1h = 5,
                    affected = 5
                )
            )
        )
    }

    @Test fun missingTelemetryCannotBeMarkedHealthy() {
        assertEquals(
            AlertDecision.DATA_UNKNOWN,
            decideImpactAlert(
                sample(sourceFresh = false)
            )
        )
    }

    @Test fun invalidDenominatorCannotHideFailure() {
        assertEquals(
            AlertDecision.DATA_UNKNOWN,
            decideImpactAlert(
                sample(n5 = 20, bad5 = 30)
            )
        )
    }

    @Test fun safetySignalOverridesBrokenTelemetry() {
        assertEquals(
            AlertDecision.PAGE_SECURITY,
            decideImpactAlert(
                sample(n5 = 0, n1h = 0,
                    sourceFresh = false, breach = true)
            )
        )
    }
}
~~~

Ở case historical-spike: long burn16×, short burn0×, no page nhưng `affected=10` và `burn1h>6×` → **TICKET** theo policy của code. **Không** tuyên bố tất cả Test Cases đã chạy; đây là expected assertions. Code này chỉ minh họa pure decision; production cần kiểm statistical validity, trusted input provenance, routing/dedup và CI compile.

### 22.2. Kịch bản logic bị bug do sai mẫu số

Nếu exporter nhận `badAttempts=400` từ một operation retry400 lần nhưng `eligibleOperations=1`, kiểm consistency `400>1` khiến policy trả `DATA_UNKNOWN` thay vì page reliability; **đúng**: đây là lỗi metric schema, cần sửa aggregation. Nếu exporter giả `400 operations bad` để làm ratio hợp lệ mà thực chỉ một op, policy không thể phát hiện: phải test **source metric producer** và audit dedup key.

## 23. Swift: policy phát hiện tác động không phụ thuộc iOS telemetry SDK

iOS có thể dùng policy Swift thuần cho debug/test harness hoặc local safety diagnostics. Không gửi raw user identifiers lên service; kết quả local chỉ là một quyết định, cần backend collector có quyền để alert production.

### 23.1. Model và gate

~~~swift
import Foundation

struct DeliveryImpactSnapshot {
    let eligible5m: Int
    let bad5m: Int
    let eligible1h: Int
    let bad1h: Int
    let affectedObservedUsers5m: Int
    let telemetryFresh: Bool
    let confirmedTenantLeak: Bool
    let confirmedDuplicateReceipt: Bool
}

enum DeliveryAlertRoute: Equatable {
    case securityPage
    case reliabilityPage
    case ticket
    case monitor
    case dataUnknown
}

func classifyDeliveryImpact(
    _ s: DeliveryImpactSnapshot,
    minimum5m: Int = 100,
    errorBudget: Double = 0.001
) -> DeliveryAlertRoute {
    if s.confirmedTenantLeak || s.confirmedDuplicateReceipt {
        return .securityPage
    }
    guard s.telemetryFresh,
          s.eligible5m >= 0, s.eligible1h >= 0,
          s.bad5m >= 0, s.bad1h >= 0,
          s.bad5m <= s.eligible5m,
          s.bad1h <= s.eligible1h,
          s.affectedObservedUsers5m >= 0,
          minimum5m > 0,
          errorBudget > 0, errorBudget < 1 else {
        return .dataUnknown
    }
    guard s.eligible5m >= minimum5m,
          s.eligible1h >= minimum5m else {
        return s.affectedObservedUsers5m >= 5
            ? .ticket : .dataUnknown
    }

    let burn5m =
        Double(s.bad5m) / Double(s.eligible5m) / errorBudget
    let burn1h =
        Double(s.bad1h) / Double(s.eligible1h) / errorBudget

    if burn5m > 14.4 && burn1h > 14.4 {
        return .reliabilityPage
    }
    if s.affectedObservedUsers5m >= 5 &&
       (burn5m > 6 || burn1h > 6) {
        return .ticket
    }
    return .monitor
}
~~~

**Không đặt `confirmedTenantLeak` do app tự đoán là bằng chứng authoritative.** Cần server audit/negative canary/incident verification. Nếu app process đã crash, local function không thể tự page — đây là testable logic minh họa, không là monitoring pipeline hoàn chỉnh. Apple MetricKit cũng có delay và consent/coverage limitations như mục12.

### 23.2. XCTest cho các quyết định

~~~swift
import XCTest

final class DeliveryImpactAlertTests: XCTestCase {
    private func sample(
        eligible5m: Int = 2000,
        bad5m: Int = 0,
        eligible1h: Int = 25000,
        bad1h: Int = 0,
        users: Int = 0,
        fresh: Bool = true,
        breach: Bool = false,
        duplicate: Bool = false
    ) -> DeliveryImpactSnapshot {
        DeliveryImpactSnapshot(
            eligible5m: eligible5m,
            bad5m: bad5m,
            eligible1h: eligible1h,
            bad1h: bad1h,
            affectedObservedUsers5m: users,
            telemetryFresh: fresh,
            confirmedTenantLeak: breach,
            confirmedDuplicateReceipt: duplicate
        )
    }

    func testFastBurnPages() {
        XCTAssertEqual(
            classifyDeliveryImpact(
                sample(bad5m: 32, bad1h: 400, users: 30)
            ),
            .reliabilityPage
        )
    }

    func testSingleConfirmedLeakPages() {
        XCTAssertEqual(
            classifyDeliveryImpact(
                sample(
                    eligible5m: 1, eligible1h: 1, breach: true
                )
            ),
            .securityPage
        )
    }

    func testOneOfTenNotAutomaticReliabilityPage() {
        XCTAssertEqual(
            classifyDeliveryImpact(
                sample(
                    eligible5m: 10, bad5m: 1,
                    eligible1h: 10, bad1h: 1,
                    users: 1
                )
            ),
            .dataUnknown
        )
    }

    func testNoTelemetryIsNotHealthy() {
        XCTAssertEqual(
            classifyDeliveryImpact(sample(fresh: false)),
            .dataUnknown
        )
    }

    func testRecoveredShortWindowNotFastPage() {
        XCTAssertEqual(
            classifyDeliveryImpact(
                sample(bad5m: 0, bad1h: 400, users: 10)
            ),
            .ticket
        )
    }
}
~~~

**Chưa chạy XCTest**; không có iOS project, signing hoặc simulator/device executions trong assignment viết bài. Những tests chứng minh policy theo data fixture; không chứng minh actual MetricKit/Crashlytics exporter hay Apple App Store build đang phát metric đúng.

## 24. Test alert end-to-end: thử cả event producer, collector, rule và pager

Một alert rule có thể cú pháp đúng nhưng **không bao giờ fire** nếu labels mismatch hoặc metric exporter không xuất series. Một dashboard có thể làm tốt nhưng page gửi sai on-call. Cần integration tests cho toàn pipeline.

### 24.1. Bốn lớp bằng chứng

| Lớp | Phép thử | Evidence |
| --- | --- | --- |
| Domain operation | Một op nhiều attempts nhưng một outcome | Backend DB/metric count per op |
| Metric exporter | Labels bounded, counter resets, no PII | Sample scrape/schema test |
| Prometheus | Ratio/window/zero-fill/for/no-data | `promtool test rules` results |
| Notification routing | Page/ticket/inhibit/group/runbook | Synthetic test incident acknowledgment |

### 24.2. Kế hoạch fault-injection synthetic

~~~text
A. Healthy traffic:
   2,000 eligible ops/5m; 0 bad; all sources fresh.
   Expected: no reliability page. Metrics still have samples.

B. Fast burn:
   2,000 ops/5m; 32 bad (=1.6%=16x).
   25,000 ops/1h; 400 bad (=1.6%=16x).
   Expected: page after configured for duration.

C. Recovering issue:
   1h burn16x, 5m burn0x.
   Expected: no new fast-burn page; review ticket/state.

D. No data:
   Collector stops sending heartbeat for >15m.
   Expected: observability alert; not "0% failure".

E. P0:
   Credibly verified one B→A forbidden read succeeded.
   Expected: security page even when only 1 event.

F. Duplicate receipt:
   Same op-73 has 2 authoritative BB-73 receipts.
   Expected: integrity page; not 2 "success" operations.

G. SDK crash-loop:
   1 observed device emits 300 exceptions.
   Expected: user-based severity, not 300 pages.

H. Ineligible offline:
   Proof pending while OS/network offline and valid.
   Expected: not counted bad SLO before deadline.

I. Wrong build labels:
   Tests on 422; metrics accidentally tagged 421.
   Expected: reject/instrumentation incident, not healthy release.

J. Low volume:
   1 failure/10 attempts and a verified leak absent.
   Expected: low-confidence/ticket, not automatic P1.
~~~

Không chạy scripts fault injection trên production customer operations mà không có approval. Dùng synthetic tenants/devices/probes có scope và tránh tạo real receipts/charges. Pipeline test cần assertions cả **không bắn alert** ở trường hợp đúng để đánh giá noise.

### 24.3. `promtool test rules` cần kiểm cả âm/dương

- Counter monotonically increasing per bounded label series; xử lý reset bằng `increase()`.
- `good-only cohort` phải có numerator0 và denominator positive; no-data phải rõ.
- Long/short ratio evaluated ở đúng timestamps/intervals, không lấy future data.
- Low traffic và missing metrics không tạo false confidence.
- Nếu metric là histogram, dùng `histogram_quantile` đúng buckets và **không lấy trung bình p99 của các devices thành p99 toàn population**.
- Dedupe repeated alerts và inhibition không suppress verified security rules.
- Recovery/`keep_firing_for` có expected transitions pending/firing/resolved.
- All annotations không có raw tokens/order IDs; private runbook URL hoạt động.
- Owner thực sự nhận page và có hành động an toàn để giảm user impact.

## 25. Runbook xử lý cảnh báo theo tác động: xác nhận, khoanh vùng, giảm hại, đo lại

Một alert không phải câu trả lời “có bug ở đâu”. Alert tốt cho người trực biết **hành trình đang bị ảnh hưởng**, link tới data nguồn đáng tin và các hành động an toàn có thể thực hiện.

### 25.1. Quy trình 10 bước khi page nổ

1. **Acknowledge** đúng incident, xác định on-call, incident commander khi cần; không tạo nhiều incidents do nhiều raw logs.
2. **Xác minh nguồn:** metric hiện có samples, event-time còn tươi, release ring/build/OS đúng, không phải collector stale/duplicate counter.
3. **Đọc tác động:** numerator/denominator, distinct affected users/ops, time window, có P0 privacy/integrity không; **không chỉ total log rate**.
4. **Kiểm sản phẩm:** user journey nào fail, có workaround, mất dữ liệu hay chỉ chậm; kiểm A/B tenant separation và receipt authority nếu liên quan.
5. **Phân loại severity:** P0 security/data vs P1 broad reliability vs P2 targeted cohorts; nếu chưa rõ, giữ triage uncertainty và escalate theo risk.
6. **Liên kết release/feature flags:** build422 mới, server deployment, auth/DB migration, SDK update, device OS change và rollout.
7. **Chọn containment ít gây hại:** pause rollout; disable optional feature server-side có scope; scale/restore dependency; không xóa `proof-73` hoặc tắt authorization.
8. **Điều tra root cause:** dùng crash symbolication/dSYM, Android vitals clusters, logs/traces và backend ledger, tránh chia customer PII.
9. **Kiểm phục hồi bằng SLI:** good/bad operations, receipt reconciliation, B→73 vẫn 403, no duplicate receipt, crash/ANR rate theo cohort; không chỉ “log count giảm”.
10. **Resolve/learn:** incident timeline, user impact, sampling/telemetry gaps, alert effectiveness, improvement owners, unit/regression tests và feedback cho release gate.

### 25.2. Hành động không nên làm

| Alert | Hành động sai | Hành động an toàn |
| --- | --- | --- |
| Tăng upload retries | Xóa outbox để giảm log | Reconcile op ID và receipt, preserve file |
| Crash spike build422 | Mark fixed vì disable Crashlytics | Verify device outcomes, pause ring/hotfix |
| B→73 trả 200 | Tắt security audit hoặc đổi dashboard | Security containment, backend deny, preserve evidence |
| Backend 403 logs nhiều | Page backend outage không phân loại | Kiểm 403 expected unauthorized denial |
| Unacked proof count tăng | Ép background worker chạy bất cứ lúc nào | Check OS constraints/network and end-to-end delay |
| Missing MetricKit today | Gắn 0 crash rate | Mark delayed/no data, combine other signals |
| Low traffic model-specific 8% crash | Bỏ vì overall rate thấp | Targeted cohort and user-impact investigation |
| 500 errors from one op | Page 500 times | Dedup incidents and count logical affected ops |
| Support report nói proof biến mất | Chờ error budget burn đạt 14.4× | P0/P1 data integrity escalation |

### 25.3. An toàn khi tạm dừng tính năng

Một remote feature flag có thể ngăn luồng upload mới để hạn chế duplicate receipts, nhưng phải **bảo toàn file staged và hiển thị trạng thái trung thực** cho user. Không “rollback” server auth policy bằng cách trả `200` cho tất cả tenant. Nếu app version mới có migration mất local proof, pause rollout bảo vệ người chưa update nhưng **không hồi phục proof đã mất**; cần recovery tool/backup/tenant-safe process và phối hợp support.

### 25.4. Kênh truyền thông incident

- **Nội bộ:** incident ID, severity, user journeys, timeline, affected build/OS, owner, action taken, SLI evidence và next checkpoint.
- **Hỗ trợ người dùng:** mô tả tác động thực tế, không hứa dữ liệu đã phục hồi khi chưa xác minh; hướng dẫn giữ app/data nếu pending proofs.
- **Bảo mật/pháp chế:** nếu có cross-tenant leak hoặc PII, dùng workflow thông báo/điều tra theo nghĩa vụ, không đăng chứng từ thật lên public issue tracker.
- **Store/release:** nếu cần hotfix, build mới phải qua QA và signing; không giả App Store/Play cung cấp downgrade tức thời.

## 26. Tối ưu alert policy sau release: ít page hơn nhưng phát hiện đúng hơn

Một bộ alert tốt không bất biến. Sau incident, đo **time to detect (TTD), time to acknowledge (TTA), time to mitigate (TTM)**, tỷ lệ page có action, false positives/false negatives theo evidence, và các incidents chỉ được phát hiện từ support phản ánh.

### 26.1. Alert quality metrics

| Chỉ số | Công thức / cách đo | Hạn chế |
| --- | --- | --- |
| Precision của page | Actionable true-positive pages / tất cả pages | Cần phân loại hậu kiểm, tránh owner bias |
| Recall của incident | Incident có alert kịp / incident cần page | Incidents ngoài telemetry khó biết |
| Detection latency | Incident event time → first actionable signal | Event time có thể ước lượng |
| Acknowledge latency | Alert sent → owner ack | Không phải mitigation time |
| Mitigation latency | Incident onset → user impact giảm bền vững | Không đo chỉ theo log drop |
| Alert fatigue | Pages per on-call shift, duplicates, silenced alerts | Không tự hạ safety threshold để giảm ồn |
| SLI coverage | User journeys có reliable measurements / journeys quan trọng | Consent/offline bias và measurement health |
| Release catch rate | Regressions được canary alert trước broad rollout | Cần baseline và sample hợp lệ |

### 26.2. Release gate theo tín hiệu ảnh hưởng

| Gate | Điều kiện minh họa | Nếu không đạt |
| --- | --- | --- |
| Safety/integrity | Không có verified tenant leak/duplicate receipts, negative probes pass | **NO_GO / P0** |
| Offline data durability | Build421→422 giữ `proof-73`, owner/hash/op ID | **NO_GO** |
| SLO reliability | No fast/sustained burn in new ring, volume credible | Pause/review |
| Android stability | No user-perceived crash/ANR regression by device | Hold targeted rollout, compare Play core vitals |
| iOS stability | Available diagnostics + early signals, acknowledge MetricKit delay | Hold/review with confidence |
| Backend availability | Login, receipt API SLO + auth negative tests | Block if severe |
| Telemetry health | Version labels/heartbeat/denominator/known coverage valid | **UNKNOWN/BLOCKED**, not PASS |
| Rollback safety | Feature flag and server compatibility tested | Hold if no safe mitigation |
| Notification routing | Owner receives test page/ticket and runbook works | Fix before on-call dependency |
| Privacy compliance | No raw proof/token/user identifiers in telemetry, legal basis | Block and redact |

### 26.3. Severity governance

- P0 privacy/integrity vượt các ngưỡng số lượng: security owner phải có authority dừng release/khóa feature có scope.
- P1 reliability thường theo **SLO burn và actual impacted users**; điều chỉnh theo mùa vụ/hệ điều hành/traffic, review định kỳ.
- P2 targeted device/model cần absolute count và OS segmentation để không bị pooled rate che.
- P3 log volume debug được route dashboard/ticket, không page trừ resource cost/quota có tác động thực.
- Source telemetry mất hoặc sample thiếu tạo **UNKNOWN**, không tự approve rollout.
- Mỗi thay đổi threshold phải có **change review, before/after simulated incident tests và owner**; không “tune” cho đẹp báo cáo sau release.

### 26.4. Một case đã deploy nhưng bị che bởi số log thô

~~~text
Release 422 canary:
  Alert budget "ERROR logs < 100/minute" still green.
  Observed from backend:
  60 unique online proof operations miss receipt deadline
  in a cohort with 1,000 eligible operations (6% bad).
  One OS model shows crash-per-device 9%.

Conclusions:
  6% bad / 0.1% budget = 60x burn.
  Confirm source completeness, windows, severity,
  and cohort-specific impact. Do not wait for 100 logs.
  Pause canary where supported; preserve staged files.
~~~

Số liệu trên synthetic. Nếu source backend 60 operations failed nhưng client đang offline hợp lệ, phải xác minh eligibility trước khi gọi 6% bad; **SLO đúng cần phân loại online eligible và deadline**. Nếu model crash9% nhưng quan sát chỉ 10 devices, confidence thấp; vẫn điều tra targeted user harm, không tự dùng Google Play threshold như absolute release gate.

## 27. Ma trận 48 tình huống cảnh báo theo tác động (PM-01…PM-48)

Ma trận **PM-01…PM-48** là **kế hoạch test và triage chưa chạy**. Các hàng độc lập trừ khi có chuỗi thời gian được nêu. Fixture chung: Delivery Android/iOS bản `421/422`, proof A `18 MiB`/`op-73`, B không được xem order73; SLO reliability99,9% tức error budget fraction0,001. Số liệu "Expected" là phép suy luận từ dữ kiện synthetic, **không là kết quả monitor đã quan sát**.

| ID | Đầu vào/tín hiệu | Expected/tiêu chí ra quyết định |
| --- | --- | --- |
| **PM-01** | Một thiết bị tạo 1.500 WARN logs, một operation hồi phục trước deadline | Không page theo log count; kiểm impact một user |
| **PM-02** | 500 HTTP retries cho một `op-73`, receipt cuối đúng | Một logical operation good, không 500 bad ops |
| **PM-03** | B GET order73 trả 403 | Expected authorization denial, không báo backend outage |
| **PM-04** | B GET order73 trả 200 kèm A proof, một audit event đáng tin | **P0 security page** dù không crash |
| **PM-05** | `op-73` sinh hai authoritative `BB-73` | Integrity P0 page, không tính 2 successes |
| **PM-06** | Offline 2 giờ hợp lệ, file staged còn nguyên | Pending không fail trước eligible deadline |
| **PM-07** | Online eligible 15 phút nhưng 200 proofs chưa receipt | User impact SLO/P1 investigation |
| **PM-08** | App update421→422 làm mất một proof18MiB không phục hồi | Data-loss escalation theo severity |
| **PM-09** | A logout/B login, thumbnail A xuất hiện B | P0 local privacy, backend403 chưa đủ |
| **PM-10** | Một thiết bị tạo 900 crashes, 1 observed user | Crash event count ≠ affected users |
| **PM-11** | 30 unique users crash tổng 900 events, observed 2.000 | Crash-affected =1,5%, crash-free=98,5% |
| **PM-12** | Android overall user-perceived crash1,2% | Vượt Play overall bad-behavior 1,09% (tại thời điểm tài liệu) |
| **PM-13** | Android model cụ thể user-perceived crash10%, overall0,5% | Targeted model vượt 8%, đừng chỉ nhìn overall |
| **PM-14** | User-perceived ANR overall0,5% | Vượt Play threshold0,47% (khác crash threshold) |
| **PM-15** | Crashlytics new non-fatal một lần không user impact | Có thể ticket, không tự page P1 |
| **PM-16** | Crashlytics high velocity 30m ảnh hưởng nhiều users build422 | Điều tra/regression, potential page |
| **PM-17** | iOS MetricKit daily report chưa tới 5 phút sau phát hành | Không coi missing metrics là 0 crashes |
| **PM-18** | dSYM UUID build422 đem symbolicate report build421 | Không khớp, cần exact archive dSYM |
| **PM-19** | No optional telemetry vì user không consent | Không lách consent; dùng lawful backend/synthetic signals |
| **PM-20** | SDK crash trước Analytics init | Đừng cho crash-free=100%; nguồn có thể không phát |
| **PM-21** | Client events thiếu, backend receipt ledger đầy đủ | Monitor authoritative online outcomes |
| **PM-22** | 160 bad/10.000 eligible ops | Bad-rate1,6%; burn16× |
| **PM-23** | 160 bad/100.000 eligible ops | Bad-rate0,16%; burn1,6× |
| **PM-24** | 100.000 eligible ops trong 30d SLO99,9% | Error budget100 bad ops |
| **PM-25** | 30 ngày time-availability99,9% (binary uptime) | Budget43,2 phút, không gộp request SLO |
| **PM-26** | 1h bad1,6%, 5m bad1,6%, volume đủ | Fast-burn >14,4× AND đủ sample, page |
| **PM-27** | 1h burn16×, 5m burn0× | Fast page không fire mới; lịch sử cần review |
| **PM-28** | 1h burn0,5×, 5m burn16× | Chưa qua AND fast-burn, probe catastrophe riêng nếu cần |
| **PM-29** | 6h + 30m cùng burn8×, traffic đủ | Sustained-burn >6× page theo policy |
| **PM-30** | 3 ngày + 6h cùng burn1,2× | Slow-burn ticket, không mặc nhiên midnight page |
| **PM-31** | 1 failure/10 eligible operations | Rate10% nhưng low confidence; không auto broad page |
| **PM-32** | 1.000 failures/10.000 eligible operations | Rate10% + large blast radius, investigate/page |
| **PM-33** | Không có denom trong cửa sổ | SLI unknown, không render 0% error |
| **PM-34** | Cửa sổ mới có good outcomes, không có bad metric series | Zero-fill numerator có denom; xác nhận sample |
| **PM-35** | Collector không gửi heartbeat 15 phút | No-data/source alert, không false healthy |
| **PM-36** | Exporter gửi timestamp cũ nhưng vẫn có samples | Check timestamp age, `absent_over_time` chưa đủ |
| **PM-37** | Counter metric reset sau restart | `increase` phù hợp; kiểm reset/schema |
| **PM-38** | SLI tính raw HTTP503 attempts, không dedup op | Producer sai nghiệp vụ dù PromQL đúng syntax |
| **PM-39** | Query group by user_id/order_id/operation_id | High cardinality + PII risk; reject schema |
| **PM-40** | Label by OS major/build/rollout ring | Bounded cohorts, phù hợp điều tra |
| **PM-41** | Root API outage sinh 200 downstream alerts | Group/inhibit child alerts với same scope |
| **PM-42** | Security breach verified giữa lúc root outage | Không inhibit P0 security |
| **PM-43** | Rule `for:10m` áp vào confirmed data leak | Sai delay, yêu cầu escalation gần tức thì |
| **PM-44** | Page không owner/runbook hoặc không có mitigation | Không actionable; sửa routing/runbook |
| **PM-45** | QA test build422 nhưng dashboard tags build421 | Evidence mismatch, data completeness incident |
| **PM-46** | Canary422 20/500 crash; control421 8/4000 | 4% vs0,2%; risk ratio20× |
| **PM-47** | Global pooled28/4500 crash≈0,622% | Pooled rate che canary regression, segment first |
| **PM-48** | 500 unit tests pass nhưng một P0 B thấy A proof | **NO_GO**, severity/data integrity thắng log count |

### 27.1. Gom 48 ca thành các lớp kiểm thử

| Nhóm | Cases | Primary evidence |
| --- | --- | --- |
| Outcome semantics/privacy | PM-01…PM-09 | Business operations, server auth/receipt, UI A/B |
| Crash/ANR/mobile provider | PM-10…PM-20 | Android vitals/Crashlytics/MetricKit/dSYM |
| SLO/burn/time budget | PM-21…PM-30 | Eligibility and outcome metrics, window math |
| Low-volume/metric health | PM-31…PM-38 | Sample floors, time-series/heartbeat/counters |
| Alert hygiene/routing | PM-39…PM-44 | Labels, grouping/inhibit, runbooks/on-call |
| Canary/GO-NO_GO | PM-45…PM-48 | Installed release identity, cohort metrics, security QA |

### 27.2. Test record chưa chạy phải trung thực

~~~json
{
  "caseId": "PM-26",
  "environment": "SYNTHETIC_NOT_EXECUTED",
  "appBuild": "422",
  "platform": "ios",
  "windowLong": "1h",
  "windowShort": "5m",
  "expectedBurnLong": 16,
  "expectedBurnShort": 16,
  "expected": "PAGE when sample floor and for-condition met",
  "actual": null,
  "status": "NOT_RUN",
  "evidenceUri": null
}
~~~

Không tự điền `PASS` vì phép toán trên giấy đúng; một rule deployed còn phụ thuộc export, ingestion lag, recording rules, Alertmanager routing và owner acknowledgment. Để tái hiện, dùng **synthetic users và operations**, lưu run ID, build/source SHA, OS/device, time windows và redacted evidence. **Không phát raw proof hay token trong metric test data**.

### 27.3. Những cặp bài học cần ghi nhớ

- **PM-01 ↔ PM-04:** số log rất nhiều nhưng tác động nhỏ, ngược lại một bằng chứng rò tenant là P0.
- **PM-26 ↔ PM-27:** cùng long-window error cao, nhưng chỉ case có short-window còn cao mới fast-page.
- **PM-33 ↔ PM-34:** vắng mọi denominator khác với “denom có good outcomes nhưng numerator bad=0”.
- **PM-46 ↔ PM-47:** ảnh hưởng canary không thể suy từ tỷ lệ pooled global.

## 28. Bài thực hành: tính tác động, chọn cảnh báo và kiểm sai lệch mẫu số

### 28.1. Dữ kiện tổng hợp D1–D6

Mỗi câu **P01–P20 độc lập**, trừ khi bảng ghi rõ dùng bộ số liệu D1–D6. Không cộng số logs/operations/users từ các nhánh khác nhau. Không có dữ liệu của người dùng thật.

**D1 — Nhật ký vs operation (fixture độc lập):**

~~~text
Device X:
- 1,500 WARN/ERROR lines in 10 minutes.
- One user, one durable proof operation op-73.
- 500 HTTP retries for the same op-73.
- File proof-73 remains intact, 18 MiB.
- Network recovers, server commits exactly one BB-73.
- Receipt reached before business deadline.
- User A owns proof-73; B is not permitted to read it.

Another independent branch:
- B token GET /orders/73 returns HTTP 200 + A proof
  (verified cross-tenant breach), only one audit line.
~~~

**D2 — 99,9% SLO và MWMB (số liệu synthetic, cửa sổ khác nhau):**

~~~text
Request/operation based SLO: 99.9% good in rolling 30 days.
Budget fraction: 0.001 = 0.1%.
Fast burn page: >14.4x in BOTH long 1h and short 5m
with enough traffic.
Sustained page: >6x in BOTH 6h and 30m.
Slow ticket: >1x in 3d and 6h as a starting policy.
Separate sample W1:
  5m: 2,000 eligible logical ops, 32 bad.
  1h: 25,000 eligible logical ops, 400 bad.
Separate sample W2:
  1h: burn=16x; 5m: burn=0x after recovery.
Separate sample W3:
  6h and 30m: both burn=8x, traffic sufficient.
Separate request-budget example:
  100,000 eligible logical ops in 30 days.
Separate time-availability budget example:
  30 days continuous binary availability, 99.9%.
~~~

**D3 — Android vitals và Crashlytics (khác nguồn, khác mẫu số):**

~~~text
Android 1 day observed active device-users:
  100,000 total, 500 user-perceived crash-affected.
  Model M-small: 500 active device-users; 50 affected.
  Other devices: 99,500 active; 450 affected.
Play thresholds for fixture date Dec 2026:
  overall user-perceived crash 1.09%;
  per-device model user-perceived crash 8%;
  overall user-perceived ANR 0.47%.
Crashlytics separate sampled window:
  2,000 observed users; 30 distinct crashed users;
  those 30 users produce 900 crash events.
~~~

**D4 — Canary so baseline (mẫu số cùng loại):**

~~~text
Build 421 control: 4,000 observed users,
                   8 crash-affected users = 0.2%.
Build 422 canary:    500 observed users,
                    20 crash-affected users = 4.0%.
Observed pooled sample: 4,500 users, 28 affected.
No assumption canary assignment is perfectly randomized.
~~~

**D5 — Offline/data safety (hai nhánh tách nhau):**

~~~text
A/org-1: order73, proof-73 staged 18 MiB, op-73.
B/org-2: order91 only; B→order73 expected HTTP403.
ACK-loss retry preserves op-73; at most 1 BB-73.
Data size: 1 MiB=1,048,576 bytes; chunk size=256 KiB.
Case O: A is offline for 120 minutes, file intact.
Case P: A is online/eligible for >15 minutes, receipt
        still not received for 20 distinct operations.
Separate case: B can open proof-73 despite auth policy.
~~~

**D6 — Telemetry health:**

~~~text
Build 422 launched by some eligible devices, but
the client collector has NO heartbeat for 15 minutes.
Backend synthetic auth probes still run separately.
Privacy policy prevents collecting optional per-user
identifiers from people who declined consent.
The dashboard shows an empty crash series, not a number.
~~~

### 28.2. Hai mươi câu hỏi độc lập

| Nhánh | Dữ kiện | Câu hỏi |
| --- | --- | --- |
| **P01 — D1** | 1.500 logs, một op cuối cùng thành công | Có cần P1 page theo log volume không? |
| **P02 — D1** | 500 HTTP retries cho `op-73` | Có bao nhiêu logical proof operations? |
| **P03 — D1** | B token GET A order73 trả 200 | Cảnh báo severity nào dù chỉ 1 log? |
| **P04 — D5** | B token GET A order73 trả 403 | Đây có phải lỗi backend không? |
| **P05 — D5** | ACK mất, retry tạo 2 `BB-73` | Có nên chờ SLO burn thay vì page? |
| **P06 — D5** | Proof18 MiB, chunks256 KiB | Tính bytes và số chunks |
| **P07 — D5-O** | 120 phút offline hợp lệ | Có tự tính một upload failure không? |
| **P08 — D5-P** | 20 ops online >15m chưa receipt | Alert theo số logs hay impacted ops/deadline? |
| **P09 — D2-W1** | 32 bad/2.000 ops trong 5m | Tỷ lệ lỗi, burn rate? |
| **P10 — D2-W1** | 400 bad/25.000 ops trong 1h | Có thỏa fast-burn AND với P09? |
| **P11 — D2-W2** | Long burn16×, short burn0× | Fast-burn page mới có được phát không? |
| **P12 — D2-W3** | Both 6h and 30m burn8× | Có thỏa sustained page? |
| **P13 — D2** | 100.000 ops/30d, SLO99,9% | Error budget bao nhiêu bad ops? |
| **P14 — D2** | Binary time-availability 30d99,9% | Budget bao nhiêu phút? |
| **P15 — D3** | Crashlytics 30 crashed users/2.000, 900 events | Crash-free users % và vì sao không 900/2.000? |
| **P16 — D3** | Android overall 500/100.000 crash | Có vượt Play overall1,09% không? |
| **P17 — D3** | M-small 50/500 crash | Model này có vượt 8% per-model không? |
| **P18 — D4** | Build422 20/500 vs421 8/4.000 | Rate mỗi build và risk ratio? |
| **P19 — D4** | Pooled 28/4.500 | Tỷ lệ pooled và vì sao có thể che regression? |
| **P20 — D6** | Client metrics empty, collector heartbeat mất | Có thể kết luận crash rate=0%/GO không? |

### 28.3. Bài nộp mở rộng cho đội phát triển

1. Vẽ sơ đồ client/backend/monitoring pipelines tách logs, outcomes, identity/proof privacy và authoritative receipts.
2. Viết một user journey SLI và chỉ rõ numerator/denominator, eligibility, deadline và late events.
3. Khai báo `delivery_proof_outcome_total` count mỗi operation duy nhất, audit retry500 attempts.
4. Thiết kế bộ rules Prometheus zero-fill good-only, missing denom, 1h/5m fast burn và separate verified P0.
5. Viết canary release rules cho Android model, iOS OS major, build/ring với bounded labels.
6. Thiết kế no-data/collector heartbeat rule và test exporter gửi timestamp cũ.
7. Ghi Crashlytics velocity/new-regression alerts riêng, xác định expected affected observed users, không total raw crashes.
8. Tạo bảng Play user-perceived crash/ANR overall + model và owner chịu trách nhiệm.
9. Thiết kế iOS MetricKit daily-report ingestion và source freshness, không giả realtime alerts.
10. Giải thích vì sao `proof_saved_locally` không tương đương server receipt.
11. Viết contract test backend B→73=403 và một `BB-73`/`op-73`.
12. Kiểm 421→422 upgrade với proof18MiB và background session A/B.
13. Thiết kế cảnh báo sớm về queue backlog khi online eligible nhưng chưa receipt, loại offline hợp lệ.
14. Tạo fault injection cho fast burn, recovery, low traffic, missing data và P0 privacy.
15. Viết Kotlin/JUnit test cho decision gate và Swift/XCTest counterpart.
16. Thiết kế Alertmanager grouping/inhibition không suppress security.
17. Viết runbook page P0 cross-tenant với containment scope và privacy redaction.
18. Viết runbook P1 proof sync với lựa chọn pause rollout/server rollback an toàn.
19. Lập dashboard so build421/422 cùng cohort/denom và cảnh báo selection bias.
20. Tạo release quality gate với QA/security/backend/observability owner sign-offs, statuses PASS/FAIL/NOT_RUN.

### 28.4. Đáp án tự đối chiếu

| Nhánh | Đáp án |
| --- | --- |
| **P01** | **Không tự P1** vì 1.500 lines; kiểm một logical op good, delay/user pain và dữ liệu bền |
| **P02** | **Một logical operation**, 500 attempts không thành 500 operations |
| **P03** | **P0 security** vì đã xác minh cross-tenant data exposure; không có “threshold logs” |
| **P04** | **Không**; 403 là expected forbidden access của B |
| **P05** | **Không chờ** burn: duplicate authoritative receipts là integrity failure nghiêm trọng |
| **P06** | **18.874.368 bytes**, `18×1024/256=72 chunks` |
| **P07** | **Không**; chưa tới online-eligible business deadline |
| **P08** | Theo **20 distinct impacted operations và eligible deadline**, xác minh source, không raw log count |
| **P09** | `32/2000=1,6%`; `1,6%/0,1%=16×` |
| **P10** | `400/25000=1,6%=16×`, cùng P09 nên fast-burn AND đạt nếu nguồn/volume hợp lệ |
| **P11** | **Không**; long cao nhưng short đã phục hồi, không tạo new fast-burn page |
| **P12** | **Có**; `8×>6×` trên cả 6h và 30m với volume đủ |
| **P13** | `100000×0,001=100` bad operations ngân sách |
| **P14** | `30×24×60×0,001=43,2 phút` time budget |
| **P15** | `1−30/2000=98,5%` crash-free; `900` là crash events từ chỉ 30 observed users |
| **P16** | `500/100000=0,5%`, **không** vượt Play overall1,09% |
| **P17** | `50/500=10%`, **vượt** 8% per-model |
| **P18** | `421=0,2%`, `422=4%`, `4/0,2=20×` relative risk |
| **P19** | `28/4500≈0,6222%`; pooled rate pha 421 nhiều users che regression 422 |
| **P20** | **Không**; unknown/no telemetry, kiểm collector/canary và owner, không approve vì empty series |

### 28.5. Rubric học tập

- **Đơn vị đo và impact SLI (30%)**: retries ≠ ops, users ≠ events, offline eligibility, time windows.
- **Burn-rate/denominator và nhóm nhỏ (25%)**: 16×, 6×, 30-day budget, per-device, correct baselines.
- **Bảo mật và dữ liệu bền (25%)**: B→73 403, ≤1 receipt, proof18MiB, one credible P0 overrides rates.
- **Implementation/QA/incident ownership (20%)**: recording rules, no-data, Kotlin/Swift tests, canary and playbook.

**Kết luận phần thực hành:** Người làm giám sát thành thạo phải xem được **user-harm evidence** trong 1 lỗi lẻ, đồng thời đủ tự tin **không page** chỉ vì một thiết bị ghi 1.500 logs. Trạng thái `NOT_RUN` vẫn là `NOT_RUN` cho tới khi chạy test thật.

## 29. Runbook phát hành bộ cảnh báo và checklist ngăn false confidence

### 29.1. Hai mươi bước triển khai cảnh báo theo tác động

1. **Chọn top user journeys** cho Delivery: launch, login, order view, proof staging, online sync/receipt, account switch và backend authorization.
2. **Định nghĩa SLI nghiệp vụ**: good/bad logical operation, đúng endpoint/outcome, eligibility và deadline rõ.
3. **Định nghĩa SLO** phù hợp risk: ví dụ 99,9% online proof sync trước 15 phút, không “sao chép SLO mẫu” khi business khác.
4. **Tách safety invariants**: không cross-tenant, một receipt/op, bảo toàn file/owner — không dùng budget cho phép sai lệch.
5. **Inventory nguồn quan sát** Android vitals, Crashlytics, MetricKit, app privacy-safe client events, backend auth/ledger và synthetic probes.
6. **Ghi định nghĩa mẫu số** và khả năng mất mẫu do consent/telemetry, không trộn users với sessions/requests.
7. **Kiểm kiến trúc event producer**: op ID dedup trong storage có quyền, export một `good/bad` outcome cho mỗi eligible op.
8. **Kiểm app release labels**: `build, platform, OS_major, rollout_ring, bounded device_tier`; tránh tenant/order/user label.
9. **Pin source freshness** và event-time lag (offline batches, MetricKit daily), có UNKNOWN thay cho data empty.
10. **Lập Error Budget math**: chosen SLO target, 30-day period, MWMB 14.4×/6× và lower-volume exceptions.
11. **Định nghĩa thresholds riêng** page/ticket/dashboard, absolute affected users/ops, traffic floors, low-traffic/probe rules.
12. **Định nghĩa severity security** không dựa vào lỗi logs; verified forbidden read/duplicate receipt được escalate nhanh.
13. **Tạo recording rules có zero-fill có điều kiện**, không zero-fill no-data, luôn có denominator/valid source.
14. **Tạo alert rules** `for, keep_firing_for`, labels/annotations, owner và link tới runbook thật.
15. **Định tuyến Alertmanager** có dedup/grouping/inhibit, không suppress security P0 và no-data incidents.
16. **Tạo test fixtures** cho healthy/fast burn/recovered/low traffic/collector dead/counter reset/P0 cùng negative cases.
17. **Chạy Kotlin/JUnit, Swift/XCTest và `promtool test rules`** trên code/rules thực; kiểm cả alert không phát sai.
18. **Chạy canary/release device tests** và synthetic backend E2E: A/B privacy, proof18MiB, `op-73` one receipt, OS constraints.
19. **Diễn tập on-call**: page nhận đúng team, acknowledge, containment an toàn và chứng minh phục hồi theo SLI.
20. **Approve rollout/monitor** theo actual build and device cohorts, review noise/precision/recall mỗi incident, giữ backlog cải tiến.

### 29.2. Checklist release và giám sát sau phát hành

- [ ] Hành trình user-facing đã chọn; không chỉ có log/CPU metrics.
- [ ] Mỗi SLI chỉ rõ numerator, denominator, eligibility, deadline, event-time vs ingest-time.
- [ ] Có mục tiêu SLO/window (ví dụ 99,9%/30 ngày) với risk owner phê duyệt.
- [ ] “Good” và “bad” là outcomes mutually exclusive; một op retry500 lần không tạo500 bad operations.
- [ ] Backend receipt authoritative, UI `synced` không đồng nhất HTTP request success.
- [ ] Offline pending hợp lệ không bị page trước SLO online eligibility.
- [ ] Data-loss/tenant-breach/duplicate-receipt là security/integrity gates không cần volume threshold.
- [ ] B token GET order73 returns 403; unexpected 200 là confirmed security signal.
- [ ] A proof18MiB/hash/owner/op ID tồn tại qua update, không bị xóa để giảm log.
- [ ] User A→B không hiển thị chứng từ/callback A; backend auth scope độc lập UI.
- [ ] Play vitals crashed/ANR user-perceived rate được hiểu đúng per daily active device.
- [ ] Play thresholds1,09% crash/0,47% ANR/8% per-device chỉ là store quality thresholds, không thay business SLO.
- [ ] Crashlytics crash-free users dùng unique affected observed users, không raw crash events.
- [ ] Crashlytics velocity phù hợp minimum impacted users/percentage/time window theo SDK.
- [ ] Apple MetricKit daily payload không dùng như tín hiệu minute-level page.
- [ ] dSYM UUID đúng bản build khi symbolicate iOS crash reports.
- [ ] Build/version/OS/device tier/ring được gắn theo actual installed binary.
- [ ] Dashboard canary422 so riêng baseline421 cùng loại denominator và cohort tương đương.
- [ ] Có source heartbeat, no-data alert, sample floor và event-time ingestion lag annotations.
- [ ] Zero denominator không bị render 0% error hoặc 100% crash-free.
- [ ] Telemetry opt-out/consent được tôn trọng; operational auth audit không tái sử dụng marketing.
- [ ] Alert metric labels bounded, không user/email/order/op/proof ID, không raw token.
- [ ] `Prometheus recording` 1h/5m/6h/30m có cùng nguồn và logic metric.
- [ ] Fast/sustained burn rules có guardrails and realistic `for`, evaluated against synthetic fixtures.
- [ ] Security P0 không đợi 10 phút window hoặc bị Alertmanager inhibit vô tình.
- [ ] SRE on-call có runbook/ack/escalation, owner đúng product/backend/security.
- [ ] Có synthetic probes độc lập khi crash SDK không có sample hoặc client hoàn toàn offline.
- [ ] `promtool check/test rules`, Android/iOS SDK/physical test và fail scenarios actual được ghi evidence.
- [ ] Alert routing test chứng minh page thật tới đúng người và không lặp 500 notifications.
- [ ] Pause phased rollout/mitigation không làm mất local proof hoặc tự downgrade devices.
- [ ] SLI phục hồi được xác minh theo affected cohort, không chỉ vì logs giảm.
- [ ] Có incident QA/review noise, false negatives và release gating sign-off.
- [ ] Tài liệu này chưa chạy STEP6 content QA và chưa tạo alert production thực tế.

### 29.3. Anti-pattern đối chiếu

| Anti-pattern | Sai ở đâu | Hướng sửa |
| --- | --- | --- |
| Page khi `ERROR logs >100` | Lặp retry và log level change | Impact rate/affected users/ops |
| `5xx attempts` là `proof fails` | Một op retry nhiều lần | Logical operations with receipt deadline |
| B→73 403 nhiều logs → outage | Security denial hoạt động đúng | Expected denial classification |
| B→73 200 không có log ERROR → healthy | Một leak P0 | Verified forbidden-success alert |
| `WorkManager retry` count nhiều → users all blocked | OS constraints/duplicate attempts | Pending eligibility and outcome |
| iOS MetricKit chưa đến sau release → 0 crash | Metric delayed | Monitor source freshness/early signals |
| Android overall crash dưới1,09% → ignore model10% | Pooled rate che cohort | Per-model/OS/version alert |
| Crash-free users = 1−stacktraces/users | Stacktraces không unique | Unique crashed observed users |
| Missing denominator → ratio0 | Null là no-data | UNKNOWN, heartbeat/probe |
| Tắt SDK để dashboard không có errors | Mất đo, không hết bug | Source health và independent evidence |
| Page cho mỗi `op_id` trong label | Cardinality và PII leak | Bounded aggregation, private trace |
| Sleep all alerts during maintenance | Che P0 security | Scoped inhibition with expiry |
| Một timeout ở 1/10 requests → page broad outage | Sample small, false positive | Low-traffic policy/probes |
| Giảm crash bằng uninstall app | Mất proof unsynced | Safe update/recovery, preserve files |
| Fix alert bằng tăng ngưỡng tới không bao giờ fire | False negatives | Historical incident simulation and owner review |
| Fast-burn long-window còn cao sau recovery → new page | Không check short-window | MWMB AND / hysteresis |
| App version cũ chiếm90% và ratio pooled xanh → release422 tốt | Canary regression masked | Segment by actual build and comparable devices |
| Page không mô tả action/owner | Alert fatigue | Runbook/escalation + actionable decision |
| False positive do empty metric → set good=100% | Che source failures | Observability health alert |
| Release signed IPA valid → backend tenant auth good | Signature ≠ authorization | Separate B→73 negative tests |
| Chỉ unit tests pass → alert đã chạy trong prod | Chưa test exporter/router | `promtool` + end-to-end incident drills |
| 500 logs giảm còn5 → incident resolved | Có thể user mất proof | Verify durable outcome/receipt |
| Có ≥99,9% reliability → cho 0,1% data leaks | SLO budget không áp data safety | Zero-tolerance verified invariants |

### 29.4. Một incident record mẫu với trạng thái trung thực

~~~yaml
incidentId: "DELIVERY-IMPACT-008-FIXTURE"
source: "TRAINING_ONLY"
service: "MOBILE_APPLICATION_DEVELOPMENT"
platform: ["android", "ios"]
releaseBuild: "422"
userJourney: "proof_sync"
sloTarget: 0.999
sloWindow: "30d"
badOperationDefinition: "eligible ops without receipt by deadline"
observedEligibleOperations5m: 2000
observedBadOperations5m: 32
observedEligibleOperations1h: 25000
observedBadOperations1h: 400
expectedBurn5m: 16.0
expectedBurn1h: 16.0
alertRoutingTest: "NOT_RUN"
androidVitalsConfirmed: "NOT_RUN"
iosMetricKitSourceConfirmed: "NOT_RUN"
syntheticBackendBOrder73Forbidden: "NOT_RUN"
verifiedTenantLeakCount: "NOT_MEASURED"
verifiedDuplicateReceiptCount: "NOT_MEASURED"
proof18MiBUpdateIntegrity: "NOT_RUN"
collectorHeartbeatAndCoverage: "NOT_VERIFIED"
deploymentStatus: "NOT_DEPLOYED"
pagerAcknowledged: "NOT_SENT"
decision: "NO_GO_UNTIL_EVIDENCE"
owner: "mobile-sre"
~~~

Số 2.000/32 và 25.000/400 ở mẫu trên **chỉ là fixture đã tính**; các fields `NOT_RUN/NOT_MEASURED` không cho phép kết luận app an toàn hay alert đã deploy. Không lưu raw proof, user tokens, order images hoặc IDs thật trong incident ticket. Các bad outcomes có thể do bug nhân metric, vì vậy cần kiểm source/eligibility/trusted ledger.

### 29.5. Incident runbook đặc biệt: privacy leak một event

~~~text
Trigger: Credible verified B→A forbidden proof read
or a synthetic negative auth probe detects success.

1. Escalate to security/mobile-backend P0 immediately.
2. Preserve minimal evidence in restricted incident store.
3. Do NOT send raw proof image or bearer token to chat.
4. Confirm auth subject/tenant and server response integrity.
5. Contain vulnerable endpoint/feature safely.
6. Do not clear unrelated pending offline proofs.
7. Verify B→order73=403 and no A thumbnail in B UI.
8. Verify op-73 still deduplicates, one BB-73 receipt.
9. Coordinate legal/privacy notification/retention policy.
10. Fix/retest actual release and monitor recurrence.

Never wait for 14.4x SLO burn from this single P0.
~~~

### 29.6. Khi không có dữ liệu đo hoặc không thể triển khai

Nếu không có Xcode/Android test lab, no-data alert không thể đánh `PASS`; ghi `BLOCKED_INFRA`. Nếu Apple MetricKit/Play vitals đang trễ, ghi `SOURCE_DELAYED` và sử dụng backend/synthetic evidence đúng scope. Nếu product không có consent để thu optional identifiers, **không vượt consent để tăng sample**, thay bằng lawful aggregate/operational metrics. Nếu không có on-call owner/runbook hoặc production Prometheus/Alertmanager, status là `NOT_DEPLOYED`, không tuyên bố đã báo động thành công.

## 30. Tài liệu chính thức, tự đánh giá và kết luận

### 30.1. Google SRE và Prometheus — cảnh báo dựa trên triệu chứng/SLO

- Google SRE — [Incident Management Guide](https://sre.google/resources/practices-and-processes/incident-management-guide/): alert timely, actionable, based on **user symptoms not causes**, có owner và incident response.
- Google SRE Workbook — [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): error budget, multiwindow multi-burn-rate, 14,4× trong 1h/5m và 6× trong 6h/30m, slow burn và low-traffic caveats.
- Google SRE Workbook — [Monitoring Systems with Advanced Analytics](https://sre.google/workbook/monitoring/): primary SLI dashboards, secondary debugging metrics, metrics for intended changes.
- Google SRE Book — [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): four golden signals, alert fatigue và actionable monitoring.
- Prometheus — [Alerting Best Practices](https://prometheus.io/docs/practices/alerting/): ít alerts, symptoms, runbook, labels và grouping.
- Prometheus — [Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels, annotations, active/pending/firing.
- Prometheus — [Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tạo series tổng hợp trước khi alert.
- Prometheus — [PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `increase`, `rate`, `absent_over_time`, `clamp_min` và counter resets.
- Prometheus — [Promtool Unit Testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): test recordings/alerts trước production.
- Prometheus Alertmanager — [Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, routing, silencing và inhibition.
- OpenTelemetry — [Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): stable instrument and semantic attributes, cần tuân cardinality/privacy review.

### 30.2. Android/Google Play — người dùng bị crash/ANR chứ không chỉ số exception

- Android Developers — [Android vitals overview](https://developer.android.com/google/play/vitals): các core vitals và tác động lên Play discoverability, scope/OS/device.
- Android Developers — [Crashes](https://developer.android.com/google/play/vitals/crash): user-perceived crash rate, multiple crash rate và Play thresholds.
- Android Developers — [ANRs](https://developer.android.com/google/play/vitals/anr): input-dispatch user-perceived ANR và per-device thresholds.
- Google Play Console Help — [Monitor technical quality with Android vitals](https://support.google.com/googleplay/android-developer/answer/9844486): distinct active device-users, per-model vs overall, 28-day behavior và warning implications.
- Google Play — [Android Vitals](https://google.play/business/vitals/): triage app quality/diagnose stability and affected devices.
- Android Developers — [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): OS-managed deferrable background work/constraints, không đảm bảo chạy đúng giây.
- Android Developers — [Background Work Overview](https://developer.android.com/develop/background-work/background-tasks): lifecycle, scheduling/OS limits và execution constraints.

### 30.3. Apple — iOS diagnostics và signed release provenance

- Apple Developer — [MetricKit](https://developer.apple.com/documentation/metrickit): daily metric/diagnostic reports, performance/energy, nguồn không phải luôn realtime.
- Apple Developer — [Monitor your app with MetricKit](https://developer.apple.com/documentation/metrickit/monitoring-your-app-s-performance-with-metrickit): nhận và phân tích payload ở các OS versions phù hợp.
- Apple Developer — [Crash Reports and Device Logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): crash diagnostics, symbolication, UUID và release debugging.
- Apple Developer — [Building with debug information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information): dSYM/Mach-O UUID được giữ theo archive.
- Apple Developer — [Distribute apps for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases): TestFlight/App Store release identity and build distribution.
- Apple Developer — [App Analytics](https://developer.apple.com/app-store-connect/analytics/): adoption metrics theo app/platform/store, có reporting delays và scope.

### 30.4. Firebase Crashlytics, privacy và release quality

- Firebase — [Crashlytics alerting options](https://firebase.google.com/docs/crashlytics/alerts): new/regressed/trending/increasing-velocity issue alerts và notification channels.
- Firebase — [Configure Crashlytics Alerts](https://firebase.google.com/docs/crashlytics/alerts-default): 30-minute issue velocity và ngưỡng impacted-user count/percentage.
- Firebase — [Crash-free metrics](https://firebase.google.com/docs/crashlytics/crash-free-metrics): công thức crash-free users và period aggregation theo observed SDK users.
- Firebase — [Crashlytics overview](https://firebase.google.com/docs/crashlytics): crashes, ANR, version/device grouping; vendor SDK và privacy considerations.
- Apple Developer — [User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/): ATT, data collection and privacy boundaries.
- Google Play — [User Data Policy](https://support.google.com/googleplay/android-developer/answer/10144311): third-party SDK data collection và disclosure trách nhiệm.
- OWASP — [Mobile Application Security](https://mas.owasp.org/): security/privacy and data-layer testing, không thay Apple/Google policies.

**Hiệu lực kiến thức:** Tài liệu được viết theo nguồn chính thức được đối chiếu vào **15/12/2026**. Android vitals thresholds, Firebase velocity settings, Apple MetricKit APIs, PromQL/Alertmanager có thể được cập nhật theo toolchain hoặc policy; với sản phẩm thật, luôn đối chiếu **documentation current + dashboard nguồn + SDK/Play/App Store versions**. Threshold do bài đề xuất cho minimum traffic hay P1/P2 là **giả định đào tạo**, không phải ngưỡng bắt buộc của Google/Apple.

### 30.5. Hai mươi câu hỏi tự kiểm

1. Vì sao 1.500 ERROR logs từ một thiết bị không tự là 1.500 người bị ảnh hưởng?
2. Một logical upload có 500 attempts, receipt đúng trước deadline: outcome nghiệp vụ là gì?
3. B token GET order73 trả 403 liên tục: có phải backend outage không?
4. B token GET order73 trả 200 kèm proof A đúng một lần: nên chờ vượt SLO error budget không?
5. SLI và SLO khác nhau thế nào?
6. Khi nào offline pending proof được tính bad operation?
7. `99,9%` trên 100.000 operations cho phép bao nhiêu bad operations trước khi vượt budget?
8. Định nghĩa burn rate và threshold1,44% cho SLO99,9% có ý nghĩa gì?
9. Vì sao Google SRE dùng long và short window đồng thời?
10. Khi 1h burn16× còn 5m burn0×, tại sao không new fast-burn page?
11. Một lỗi/10 attempts có đáng tin bằng 1.000 lỗi/10.000 attempts không?
12. Android user-perceived crash rate và Crashlytics crash-free users có phải cùng denominator không?
13. Play thresholds overall crash/ANR tại thời điểm bài là bao nhiêu?
14. Vì sao một model crash10% vẫn nguy hiểm dù overall0,5%?
15. Apple MetricKit daily report có đủ để page trong 5 phút đầu sau release không?
16. `900 crash events` từ 30/2.000 observed users cho crash-free users rate bao nhiêu?
17. `delivery_proof_outcome_total` cần aggregation nào để tránh retry spam?
18. Vì sao không đưa `order_id`, `user_id` và `op_id` vào Prometheus labels?
19. Thiếu telemetry samples thì dashboard nên ghi trạng thái gì?
20. Trong canary421 vs422, vì sao tỷ lệ pooled0,622% không kết luận build422 tốt?

**Tự đối chiếu:**
1. Logs ghi một hành vi nhiều lớp/retries; không là unique users.
2. **Một good logical operation** nếu receipt đúng trước deadline.
3. **Không**: 403 expected policy denial.
4. **Không**: một verified cross-tenant leak là P0.
5. SLI đo outcome, SLO đặt mục tiêu/period.
6. Khi đã **eligible online** và vượt deadline theo đúng business SLI; offline hợp lệ chưa fail.
7. **100 bad operations** cho budget0,1%.
8. `BadRatio/(1−SLO)`; `14,4×0,001=1,44%`.
9. Long phản ánh budget consumption, short xác nhận lỗi đang tiếp diễn.
10. Short cho thấy đã phục hồi; không new fast-page dựa trên lỗi cũ, vẫn điều tra history.
11. **Không**: tỷ lệ cùng10% nhưng confidence/absolute users khác.
12. **Không**: SDK/Play user/session/device-day definitions và windows khác.
13. User-perceived crash **1,09% overall**, ANR **0,47% overall**, per-device model **8%** (theo nguồn thời điểm bài).
14. Pooled bị chi phối bởi số users các models khác; nhóm nhỏ có user harm lớn.
15. **Không**: daily report có độ trễ; dùng backend/synthetic/early signals.
16. `1−30/2000=98,5%`, không `1−900/2000`.
17. Dedup per **eligible logical operation**, mutually exclusive good/bad, deadline rõ.
18. Cardinality tăng/PII leak; bounded labels và private audit.
19. **UNKNOWN/INCOMPLETE**, không zero errors.
20. Canary422 **20/500=4%**, baseline421 **8/4000=0,2%**, tăng20× dù pooled nhỏ.

### 30.6. Mười nguyên tắc cuối

1. **Alert theo user journey và thiệt hại**, không theo raw log severity.
2. **Đơn vị quan sát phải đúng:** retries, events, operations, sessions và users không hoán đổi.
3. **SLO/error budget/burn rate** dành cho reliability; không cấp ngân sách cho cross-tenant leaks.
4. **Long AND short windows** và traffic floor giảm báo giả nhưng không được chặn P0.
5. **Crash/ANR sources khác nhau**, phải đọc đúng denominator, latency và device cohort.
6. **Cohort/build-specific monitoring** phát hiện release regression mà pooled aggregate dễ che.
7. **No data ≠ zero errors**; telemetry health là cổng độc lập.
8. **Bounded labels và private evidence** bảo vệ dữ liệu và chi phí monitoring.
9. **Alert phải actionable**, có owner/runbook, routing, recovery validation, not just graphs.
10. **Offline proof 18 MiB, A/B authorization và một receipt/op** luôn là kiểm chứng cốt lõi của product.

**Kết luận:** Để **thiết lập cảnh báo theo tác động thay vì số lượng log thô**, trước hết phải hiểu điều người dùng thật sự mất: không mở được app, không đăng nhập, mất chứng từ ngoại tuyến, không nhận receipt đúng hạn, hoặc lộ dữ liệu sang tài khoản khác. Từ đó định nghĩa SLI/SLO theo logical operations và affected users, sử dụng error budget/multiwindow burn rate cho reliability, đặt **P0 bảo mật/toàn vẹn dữ liệu tách khỏi ngưỡng số lượng**, bổ sung Android vitals/Crashlytics/Apple MetricKit/backend sources theo đúng độ trễ và denominator. Khi release, giám sát riêng canary/build/OS/model, theo dõi no-data, giới hạn labels, thử cả negative cases và đảm bảo on-call có hành động giảm hại an toàn. **Một dòng audit chứng minh B đã xem proof A quan trọng hơn 1.500 WARN do một thiết bị retry**; đó là phép thử cốt lõi của hệ thống monitoring có ích.

**Phạm vi thực hiện:** Bài này là **tài liệu Markdown đào tạo** với ví dụ PromQL/YAML, Kotlin/JUnit, Swift/XCTest, bảng và bài tập. **Chưa chạy Prometheus/promtool, chưa triển khai alert, chưa chạy Android/iOS SDK hoặc thiết bị thật, chưa đọc production logs/customer data, chưa phát hành ứng dụng và chưa thực hiện QA học thuật STEP 6**.

