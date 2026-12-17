# Lập báo cáo lỗi đo lường kèm ví dụ tái hiện và người phụ trách xử lý

Một dashboard cho thấy phiên bản B của luồng tạo yêu cầu thuê có **150 sự kiện `request_created` trên 1.000 người được phân bổ**, còn phiên bản A có **120 sự kiện trên 1.000 người**. Nhóm sản phẩm có thể vội kết luận B giúp tạo thêm yêu cầu. Nhưng nếu một số sự kiện B bị gửi **nhiều lần khi SDK retry**, trong khi hệ thống nghiệp vụ chỉ tạo mỗi yêu cầu một lần, biểu đồ đã thổi phồng chỉ số. Nếu báo lỗi chỉ ghi “Tracking sai, nhờ kiểm tra”, người sửa không biết tái hiện thế nào, người ra quyết định không biết nên tạm dừng kết luận gì, còn người chịu trách nhiệm không có tiêu chí xác nhận đã khắc phục.

Bài học **“Lập báo cáo lỗi đo lường kèm ví dụ tái hiện và người phụ trách xử lý”** thuộc chương **Theo dõi sự kiện sản phẩm** của module **DATA_ANALYTICS**. Đây là mô-đun chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị dựa trên bằng chứng. Để kết luận đáng tin, không chỉ cần phân tích đúng thuật toán, mà còn phải có quy trình **phát hiện, mô tả, tái hiện, giao xử lý và xác minh lỗi đo lường**.

Bài sử dụng **số liệu và mã định danh hoàn toàn giả định**, không phải sự cố thực của nền tảng. Tên vai trò như *Data Engineering on-call* hay *Product Analytics DRI* chỉ là **mẫu phân công**, không ám chỉ người thật hoặc quy trình nội bộ cụ thể.

**Mục tiêu cuối:** Một người chưa từng thấy sự cố phải có khả năng đọc báo cáo, tái hiện sai khác trên một bộ dữ liệu an toàn, xác định phạm vi ảnh hưởng, hiểu việc gì cần tạm dừng, biết **ai chịu trách nhiệm**, và xác minh sửa lỗi bằng tiêu chí định lượng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **bug công cụ đo**, **định nghĩa metric sai**, **độ trễ dữ liệu** và **thay đổi hành vi thật**.
2. Viết báo cáo lỗi có **tên ngắn, thời gian, môi trường, expected vs actual, bằng chứng, bước tái hiện, tác động và chủ sở hữu**.
3. Liên hệ từng sai lệch với **event contract, metric contract, grain, ID, timestamp, phiên bản schema và nguồn chuẩn**.
4. Cung cấp **fixture nhỏ không chứa dữ liệu cá nhân** đủ để người khác thấy bug mà không cần truy cập production.
5. Tái hiện các trường hợp **retry tạo sự kiện trùng, event thất lạc, double JOIN, đổi tên sự kiện và time-window drift**.
6. Định lượng sai số trên chỉ số, phân biệt **events/user**, **requests/user** và **user conversion**.
7. Ước lượng **phạm vi ảnh hưởng và mức độ ưu tiên** mà không võ đoán một giá trị severity cho mọi hệ thống.
8. Xác định **DRI**, vai trò xử lý kỹ thuật, phân tích tác động, kiểm thử và phê duyệt, cùng cách chuyển giao khi vắng mặt.
9. Tạo kế hoạch sửa, **idempotency**, backfill có kiểm soát, xác minh trước/sau và ngăn tái phát.
10. Thực hành phân tích bằng **SQL, Python và R**, viết biên bản đóng lỗi kèm kết quả đối soát và giới hạn còn lại.

## 1. Lỗi đo lường là lỗi của chuỗi ra quyết định

Một metric trên dashboard thường đi qua nhiều mắt xích:

~~~text
Người dùng thực hiện hành động
        |
        v
UI / SDK / server phát event
        |
        v
Event collector / message queue
        |
        v
Ingestion / storage / schema mapping
        |
        v
Transform / deduplicate / JOIN
        |
        v
Metric definition / semantic layer
        |
        v
Dashboard / A-B experiment / alert
        |
        v
Quyết định sản phẩm hoặc vận hành
~~~

Lỗi có thể nằm ở bất kỳ bước nào. Một kết quả không hợp lý **không tự chứng minh tracking bug**: nó cũng có thể là thay đổi hành vi thật, chính sách sản phẩm, mùa vụ, hoặc câu hỏi bị diễn giải khác metric được đo. Do đó báo cáo phải tách:

- **Triệu chứng quan sát:** Điều gì không khớp, ở đâu, từ lúc nào?
- **Bằng chứng xác minh:** Số đếm, IDs giả hoặc đã được làm sạch, log, version, source-of-truth.
- **Giả thuyết nguyên nhân:** Retry, duplicate, clock skew, missing event, JOIN fanout... chưa phải kết luận khi chưa kiểm tra.
- **Tác động và quyết định cần bảo vệ:** KPI nào, nhóm nào, dashboard nào, có A/B test hoặc alert nào dựa vào số sai?
- **Hành động và trách nhiệm:** Ai tái hiện, ai sửa, ai xác nhận, ai chịu trách nhiệm truyền thông?

### 1.1. Không đồng nhất “event sai” với “metric sai”

Ví dụ hai request khác nhau từ cùng người có thể tạo **hai** event `request_created` hợp lệ. Nếu metric là **requests per user**, đếm 2 request là đúng; nếu metric là **user conversion**, người ấy phải được đếm **một** lần. Ngược lại, hai event do retry của **cùng request_id** không phải hai request nghiệp vụ.

Phải biết mục tiêu đo trước khi kết luận dữ liệu có lỗi. Không được xóa mọi bản ghi “trùng user_id” nếu sản phẩm cho phép nhiều yêu cầu hợp lệ trên mỗi người.

### 1.2. Ai cần đọc báo cáo?

| Người đọc | Thông tin họ cần |
| --- | --- |
| **Data Engineering / event owner** | Tái hiện kỹ thuật, payload, request_id, phiên bản SDK, expected/actual |
| **Analytics Engineering** | Cột/grain, pipeline, metric SQL, phạm vi backfill, kiểm tra dữ liệu |
| **Product Analytics** | KPI và estimand bị ảnh hưởng, phân khúc, hướng và độ lớn sai lệch |
| **Product Manager / Experiment owner** | Quyết định nào cần tạm dừng hoặc rút lại, ngưỡng ưu tiên và lịch thông báo |
| **QA / Test Engineering** | Test case xác nhận sửa, hồi quy, nhiều lần retry và các thiết bị |
| **Data Governance / Security** | Quyền truy cập bằng chứng và bảo vệ dữ liệu nhạy cảm khi liên quan |

Báo cáo phải **đủ kỹ thuật để sửa** và **đủ ngôn ngữ kinh doanh để bảo vệ quyết định**, thay vì chỉ một đoạn stack trace hoặc một ảnh chụp dashboard.

## 2. Phân loại lỗi: tìm sai ở lớp nào trước khi giao cho đúng chủ

| Nhóm lỗi | Triệu chứng thường gặp | Kiểm tra ban đầu | Chủ xử lý tiềm năng |
| --- | --- | --- | --- |
| **Phát sự kiện thiếu** | Hành động thành công nhưng không có event | Đối soát nghiệp vụ/server logs, thiết bị, offline | Product Engineering / SDK owner |
| **Phát trùng do retry** | Hai event_id khác nhau, cùng business request_id | Phân tích chuỗi retry, dedup key, idempotency | SDK / Event Pipeline |
| **Đổi event schema** | Cột thành NULL sau release, tên property khác | Schema registry, release version, contract test | Event Producer / Schema owner |
| **Độ trễ ingestion** | Số tăng mạnh sau backfill, cohort cuối thiếu | So event_time và ingested_at, watermark | Data Platform |
| **Time-window/timezone** | Số lệch ở ranh ngày, tuần | UTC/local conversions, cửa sổ nửa mở | Analytics Engineering |
| **JOIN fanout** | Số hồ sơ nhân đôi sau join với event chi tiết | So grain và số dòng trước/sau JOIN | Analytics Engineering |
| **Metric definition drift** | Hai dashboard cùng tên cho hai tỷ lệ | Metric contract/version, mẫu số, filters | Product Analytics + Metric owner |
| **Identity mapping sai** | Một user có nhiều anonymous IDs; conversion đổi | Identity stitching và assignment IDs | Identity / Analytics Engineering |
| **Lọc hậu treatment** | A/B chỉ giữ người đã click, thay mẫu số | Phục hồi assignment cohort và ITT | Experiment Analytics |
| **Source-of-truth mâu thuẫn** | Client báo tạo yêu cầu nhưng server từ chối | Định nghĩa “request_created”, trạng thái server | Backend + Product Analytics |
| **Quyền truy cập sai** | Dữ liệu nhạy cảm vào report/attachment | Sanitize, ACL, retention policy | Security / Data Governance |

Bảng là **định tuyến theo giả thuyết**, không phải một danh sách thủ phạm mặc định. Ví dụ số tăng sau backfill có thể do bản ghi đến muộn *hợp lệ*, chưa chắc ingestion đang hỏng.

## 3. Một báo cáo lỗi hoàn chỉnh cần những trường gì?

Một issue nên tự chứa đủ thông tin để tái hiện mà không cần trao đổi nhiều vòng:

| Trường | Nội dung cần ghi | Ví dụ giả định |
| --- | --- | --- |
| **Issue ID** | Mã duy nhất để theo dõi | `MEAS-EX-011` |
| **Tiêu đề** | Sự kiện + hiện tượng + điều kiện | `request_created` gửi trùng khi retry ở phiên bản B |
| **Trạng thái** | New / Triaging / In Progress / Validating / Resolved / Closed | `TRIAGING` |
| **Detected at** | Thời điểm phát hiện (có timezone) | `2026-12-15T02:00:00Z` |
| **First observed / last known good** | Mốc nghi ngờ bắt đầu và mốc chắc chắn còn đúng | Chưa xác nhận; cần đối chiếu release/log |
| **Environment** | Production/staging, app/web, device, SDK, feature flag | `staging / web / sdk-vX` để tái hiện |
| **Event & schema** | Tên event, version, properties liên quan | `request_created`, `request_id`, `event_id`, `variant` |
| **Metric bị ảnh hưởng** | KPI, denominator, pipeline/dashboard | Raw client event count và requests/user |
| **Expected** | Số/hành vi đúng theo contract | Mỗi request thành công có một business request_id |
| **Actual** | Quan sát có thể xác minh | Hai event client khác event_id cùng request_id |
| **Reproduction** | Preconditions, steps, input, lệnh/query, output kỳ vọng | Bật retry mạng; gửi một request; kiểm tra event |
| **Evidence** | Fixture ẩn danh, trace ID giả, logs được phép, kết quả so nguồn | Bảng 6 event trong bài |
| **Impact** | Thời gian, nhóm, sai lệch KPI, downstream users, reliability | B raw events cao hơn canonical 24 |
| **Severity / priority** | Rủi ro quyết định, phạm vi, urgency, policy | Cần triage nếu A/B quyết định rollout |
| **DRI và phân công** | Một người/vai trò chịu trách nhiệm tổng; kỹ thuật, phân tích, QA | DRI = Data Engineering on-call |
| **Mitigation** | Tạm dừng/cảnh báo gì để tránh quyết định sai | Gắn cảnh báo KPI raw, giữ quyết định rollout |
| **Fix / rollout** | Kế hoạch thay đổi producer/pipeline, migration, rollback | Retry giữ ổn định idempotency key |
| **Validation & closure** | Test pass, đối soát, backfill, owner xác nhận | Unique request count khớp nguồn chuẩn |

Một câu như **“tracking không ổn, đang xem”** không thay được **expected vs actual**, điều kiện tái hiện và DRI. Ngược lại, vài trang log không thay được tóm tắt **tác động tới quyết định**.

### 3.1. Tiêu đề phải có khả năng phân biệt

Kém: “Bug tracking”, “Có lỗi dashboard”, “Check data”.

Tốt hơn:

> **[Measurement] `request_created` lặp `request_id` khi client retry — B raw request events cao hơn nguồn server trong cohort 7 ngày.**

Tiêu đề nên có **event, cơ chế quan sát, phạm vi và hậu quả**, nhưng không kết luận nguyên nhân chưa xác minh như sự thật. Nếu retry mới là giả thuyết, viết “nghi do retry” hoặc “đang điều tra retry” cho tới khi có chứng cứ.

## 4. Event contract và metric contract: nguồn chuẩn để định nghĩa “sai”

**Event contract** mô tả một sự kiện nghiệp vụ được phát ở thời điểm nào, từ nguồn nào và có những thuộc tính bắt buộc nào. **Metric contract** mô tả cách tổng hợp các event/thực thể thành KPI cho một quyết định.

### 4.1. Event contract minh họa cho `request_created`

| Thành phần | Định nghĩa mong muốn |
| --- | --- |
| **Business event** | Yêu cầu thuê đã được **server xác nhận tạo thành công** |
| **Producer** | Backend nghiệp vụ hoặc producer được chứng minh parity với backend |
| **Điều kiện phát** | Chỉ sau commit thành công; không phát chỉ vì nhấp nút |
| **Business key** | `request_id` ổn định và duy nhất cho một yêu cầu nghiệp vụ |
| **Delivery ID** | `event_id` nhận diện bản phát/nhận, không thay business key |
| **Identity** | `user_id` chuẩn, không là email/số điện thoại trong payload kiểm thử |
| **Time** | `occurred_at` theo UTC và `ingested_at` riêng biệt |
| **Experiment** | `assignment_id` hoặc `variant` từ nguồn phân bổ chuẩn |
| **Schema** | `schema_version` và kiểu dữ liệu đã kiểm chứng |
| **Idempotency** | Nhiều lần gửi lại cùng business request không tạo thành nhiều request mới |
| **Failure semantics** | Request bị từ chối phải phát event thất bại riêng nếu contract yêu cầu |
| **Coverage** | Quy tắc cho web/mobile/offline và event đến muộn |

**Event ID khác nhau không đồng nghĩa request khác nhau.** Trong hệ thống at-least-once delivery, cùng business event có thể đến collector nhiều lần. Việc producer dùng **event_id mới cho mỗi lần retry** khiến dedup chỉ theo event_id không đủ nếu metric cần **unique request**.

### 4.2. Metric contract minh họa

| KPI | Tử số | Mẫu số | Grain |
| --- | --- | --- | --- |
| **User conversion 7d** | Số user được phân bổ có ≥1 request thành công trong 7 ngày | Tất cả user đủ điều kiện đã được phân bổ và có đủ 7 ngày đo | Một user |
| **Requests per assigned user 7d** | Tổng `request_id` nghiệp vụ hợp lệ tạo trong 7 ngày | Tổng user đủ điều kiện, trưởng thành | Request/user |
| **Raw client event rate** | Tổng hàng log `request_created` nhận từ client | Số user đã phân bổ | Event/user; **không phải user conversion** |
| **Event parity** | Số business request_id client được đối soát với server | Số business request_id server trong cùng phạm vi | Coverage/parity QA |

Một user có thể tạo nhiều yêu cầu hợp lệ; vì vậy **requests/user** có thể lớn hơn **user conversion**. Không được thay mẫu số, đơn vị hoặc nguồn mà vẫn giữ tên KPI cũ.

### 4.3. Tên event chưa phải bằng chứng nghiệp vụ thành công

Nếu client phát `request_created` ngay khi người dùng nhấn Submit mà server sau đó trả lỗi, event ấy nên được định nghĩa lại hoặc chỉ dùng như **attempt event**. Muốn đếm request đã tạo, cần nguồn xác nhận **server accepted/committed**. Đây là một lỗi khác với **retry duplicate**, dù cả hai có thể thổi phồng raw event count.

## 5. Dữ liệu giả định xuyên suốt: lỗi retry tạo trùng event ở B

Trong một thử nghiệm giả định, 2.000 người dùng đủ điều kiện được phân 1:1, **1.000 A và 1.000 B**. Mọi người có đủ cửa sổ 7 ngày; source-of-truth server ghi yêu cầu thành công, còn client ghi `request_created`. Trong B, SDK retry khiến cùng request_id được phát lại **với event_id mới** ở một số trường hợp.

| Chỉ số sau 7 ngày | A | B |
| --- | ---: | ---: |
| **User được phân bổ đủ điều kiện** | **1.000** | **1.000** |
| **Unique user có ≥1 request server accepted** | **110** | **114** |
| **Unique request_id server accepted** | **120** | **126** |
| **Số hàng client `request_created`** | **120** | **150** |
| **Unique request_id trong client logs hợp lệ** | **120** | **126** |
| **Hàng client thừa trên request_id** | **0** | **24** |

**Giả định bài học:** tập request_id hợp lệ từ client bao phủ đúng tập request_id server trong cửa sổ, không có request thất bại được phát nhầm; mọi sai lệch ở hàng client B là **24 bản phát trùng**. Trong dữ liệu thực, phải kiểm tra riêng sự kiện **thiếu** và **thừa**, vì hai loại có thể triệt tiêu nhau trong tổng số.

### 5.1. Điều dashboard có thể đọc sai

Nếu lấy **tổng event / user**:

\[
r_A^{raw}=\frac{120}{1.000}=0{,}120
\quad\text{event/user},
\]

\[
r_B^{raw}=\frac{150}{1.000}=0{,}150
\quad\text{event/user}.
\]

Chênh raw:

\[
r_B^{raw}-r_A^{raw}
=\boxed{+0{,}030\ \text{event/user}},
\]

tức B cao hơn A **25% tương đối** trên chỉ số *raw event per user* \(0{,}03/0{,}12=25\%\). Nếu dashboard ghi hai giá trị trên thành **“12% và 15% conversion”** thì còn mắc **lỗi đơn vị và estimand**: số event có thể lớn hơn số user nên event/user không phải tỷ lệ user có chuyển đổi.

### 5.2. Đúng nguồn nghiệp vụ: requests/user

\[
r_A^{request}=\frac{120}{1.000}=0{,}120,
\]

\[
r_B^{request}=\frac{126}{1.000}=0{,}126,
\]

\[
r_B^{request}-r_A^{request}
=\boxed{+0{,}006\ \text{request/user}}.
\]

Raw event count **phóng đại độ lớn chênh** từ **+0,006 request/user** thành **+0,030 event/user** nếu bị hiểu sai là cùng một chỉ số. Đây không phải cùng đơn vị nghiệp vụ; cần thay cách đo và diễn giải chứ không chỉ đổi màu dashboard.

### 5.3. Đúng metric user conversion

Từ unique user server accepted:

\[
p_A^{user}=\frac{110}{1.000}=\boxed{11{,}0\%},
\]

\[
p_B^{user}=\frac{114}{1.000}=\boxed{11{,}4\%},
\]

\[
p_B^{user}-p_A^{user}
=\boxed{+0{,}4\ \text{điểm phần trăm}}.
\]

**+0,4 điểm phần trăm** là chênh quan sát trong bộ dữ liệu giả định, **chưa phải chứng nhận tác động A/B có ý nghĩa thống kê**. Cần kiểm tra randomization, dữ liệu thiếu, cỡ mẫu, CI và quy tắc thử nghiệm nếu muốn kết luận nhân quả.

### 5.4. Ba cách nói về mức overcount

Số hàng trùng B:

\[
150-126=\boxed{24\text{ hàng}}.
\]

Phần hàng B là bản thừa trong tổng raw B:

\[
24/150=\boxed{16\%}.
\]

Mức raw B cao hơn số unique request B:

\[
24/126\approx\boxed{19{,}05\%}.
\]

**16% và 19,05% không mâu thuẫn** vì mẫu số khác nhau. Báo cáo phải ghi rõ metric nào có mẫu số nào, không chỉ nói “duplication rate 19%” mà không định nghĩa.

### 5.5. Báo cáo lỗi cần giữ lại những điều chưa biết

Số liệu trên **chỉ chứng minh sai khác nguồn** trong tình huống giả định. Để kết luận nguyên nhân ở hệ thống thật, còn cần kiểm tra:
- Duplicate bắt đầu từ release/feature flag nào?
- Một request_id có nhiều event_id vì SDK retry hay collector replay?
- B có request_id bị thiếu không, ngoài số hàng thừa?
- Backend có nhận hai lệnh tạo khác nhau nhưng vô tình dùng chung request_id không?
- Duplicate có trong cả web và mobile không?
- Các dashboard, experiment readouts và alert nào dùng raw client event count?
- Có phát sinh quyết định rollout hay thanh toán dựa trên số sai chưa?

**Đếm trùng là triệu chứng; quy lỗi cho SDK retry phải có bằng chứng vòng tái hiện và trace.**


## 6. Fixture tối thiểu: bảy hàng client cho năm request thật

Để người xử lý **tái hiện nhanh** không cần production, tạo một dataset độc lập gồm hai request A và ba request B. **Fixture này không phải toàn bộ số liệu 2.000 user của phần 5**, nên không cộng hai bộ số với nhau.

| event_id | variant | user_id | request_id | occurred_at (UTC) | ingested_at (UTC) |
| --- | --- | --- | --- | --- | --- |
| eA01 | A | uA01 | qA01 | 2026-12-10 09:00:00 | 09:00:01 |
| eA02 | A | uA02 | qA02 | 2026-12-10 09:02:00 | 09:02:01 |
| eB01 | B | uB01 | qB01 | 2026-12-10 09:05:00 | 09:05:01 |
| **eB02** | B | uB01 | **qB01** | **2026-12-10 09:05:00** | **09:05:04** |
| eB03 | B | uB02 | qB02 | 2026-12-10 09:07:00 | 09:07:01 |
| eB04 | B | uB02 | qB03 | 2026-12-10 09:10:00 | 09:10:01 |
| **eB05** | B | uB02 | **qB03** | **2026-12-10 09:10:00** | **09:10:03** |

Các request_id hợp lệ trên nguồn server: **qA01, qA02, qB01, qB02, qB03**. Trong hai hàng in đậm, cùng business request_id được gửi lại với **event_id khác** và có thời gian ingestion muộn hơn. Cần lưu cả `occurred_at` và `ingested_at` để tránh xem **retry delivery** như một hành động nghiệp vụ xảy ra lần thứ hai.

Từ fixture:

| Variant | Client raw rows | Client unique request_id | Server unique requests | Extra client rows |
| --- | ---: | ---: | ---: | ---: |
| A | 2 | 2 | 2 | 0 |
| B | 5 | 3 | 3 | **2** |
| **Tổng** | **7** | **5** | **5** | **2** |

**Điểm kỹ thuật:** Đếm `DISTINCT event_id` vẫn cho **5** hàng ở B vì eB01 và eB02 là hai event_id khác nhau. Để đo **yêu cầu nghiệp vụ**, phải dùng **business request_id**/canonical server key theo event contract.

### 6.1. JSON mẫu đã làm sạch

Hai payload dưới đây mô tả **cùng một request thành công**, được collector nhận hai lần. Các ID và thời gian đều giả định.

~~~json
{
  "event_id": "eB01",
  "event_name": "request_created",
  "schema_version": 3,
  "request_id": "qB01",
  "user_id": "uB01",
  "variant": "B",
  "occurred_at": "2026-12-10T09:05:00Z",
  "ingested_at": "2026-12-10T09:05:01Z",
  "transport_attempt": 1
}
~~~

~~~json
{
  "event_id": "eB02",
  "event_name": "request_created",
  "schema_version": 3,
  "request_id": "qB01",
  "user_id": "uB01",
  "variant": "B",
  "occurred_at": "2026-12-10T09:05:00Z",
  "ingested_at": "2026-12-10T09:05:04Z",
  "transport_attempt": 2
}
~~~

Trong báo cáo nên đính kèm **fixture có thể chia sẻ** cùng cách giải thích các trường, thay vì đưa toàn bộ user IDs/thông tin cá nhân thật. Trường `transport_attempt` là thuộc tính minh họa; nếu hệ thống không ghi nó thì **không tự khẳng định retry đã được chứng minh** chỉ từ hai hàng.

### 6.2. Điều kiện tái hiện tốt hơn “bấm vài lần”

Một **reproduction scenario** cần mô tả:

- **Precondition:** Staging, cùng schema version 3, user test đã nhận B, request service/collector có log correlation.
- **Trigger:** Tạo một request thuê thành công với một `request_id`; mô phỏng mất ACK hoặc gửi lại batch client sau khi server đã xử lý thành công.
- **Expected:** Chỉ một request nghiệp vụ và **một phép đếm request** ở semantic layer; nếu raw transport cho phép at-least-once, có thể có nhiều delivery nhưng phải có khóa dedup rõ.
- **Observed:** Hai hàng raw cùng request_id khác event_id; dashboard raw đếm hai.
- **Verification:** Server `request_id` chỉ có một bản ghi committed; kiểm tra cả client log và pipeline.
- **Negative control:** Gửi hai request **khác request_id** từ cùng user thì kết quả **phải là hai request hợp lệ**, không được lọc nhầm.

Không dùng một thao tác thủ công với mạng yếu làm cách tái hiện duy nhất nếu bug xảy ra không ổn định. Có thể tạo **integration test deterministic** giả lập ACK thất lạc/retry theo cơ chế cho phép để test có thể chạy lại nhiều lần.

## 7. Steps to reproduce: người khác phải làm lại được mà không đoán

Một checklist tái hiện cụ thể cho issue `MEAS-EX-011`:

1. **Tạo dữ liệu thử sạch:** user test chưa có request, nhận assignment B, lưu `assignment_id`, `schema_version` và thời điểm.
2. **Bắt đầu trace có quyền:** ghi correlation ID giả/test, request_id server, event_id client; không ghi PII ngoài mức cần thiết.
3. **Gửi một yêu cầu:** nhấn Submit một lần; xác minh server đã commit thành công và trả một request_id.
4. **Mô phỏng transport retry:** chặn ACK collector hoặc kích hoạt tình huống resend của SDK mà không tạo một yêu cầu nghiệp vụ thứ hai.
5. **Quan sát producer/collector:** ghi có bao nhiêu hàng `request_created`, event_id, request_id, `occurred_at`, `ingested_at`.
6. **Đối chiếu nguồn nghiệp vụ:** server vẫn chỉ có một request committed theo request_id.
7. **Chạy query chẩn đoán:** đếm raw rows, unique event_id và unique request_id cho khoảng thử.
8. **Chạy control A và control no-retry:** cùng điều kiện và schema, để xem hành vi có phụ thuộc B/retry không.
9. **Lưu kết quả:** bảng expected vs actual, phiên bản build, kết quả từng lần, logs đã làm sạch và cách bật/tắt môi trường test.
10. **Ghi tính lặp lại:** bug tái hiện 5/5 lần trong fixture hay chỉ 1/10 lần? Không tuyên bố deterministic nếu thực tế không ổn định.

### 7.1. Nếu chưa thể tái hiện tự động?

Ghi rõ **“Reproduction pending”** và các chứng cứ hiện có, không tự hạ trạng thái lỗi xuống “không có bug”. Có thể lưu một **minimal raw-event fixture** có kiểm tra đối chiếu server và tiếp tục yêu cầu kỹ sư producer xác minh trace ở sandbox. Báo cáo phải phân biệt:
- **Confirmed symptom:** raw B cao hơn unique request_id.
- **Root-cause hypothesis:** retry thay event_id.
- **Reproduced causal chain:** giả lập ACK loss → gửi lại → raw duplicate → metric overcount.

Chỉ gắn trạng thái “root cause confirmed” sau khi chuỗi có bằng chứng phù hợp.

### 7.2. Vấn đề môi trường

Nếu lỗi chỉ xảy ra trên mobile offline hoặc bản phát hành đã lên production, staging có thể không tái hiện do khác SDK, hàng đợi hoặc feature flag. Ghi rõ **môi trường cần thiết**, điều kiện khác biệt, và cân nhắc mô phỏng bằng log/fixture được làm sạch dưới quyền phù hợp. Không truy cập dữ liệu người dùng thật trái quyền để tạo bước tái hiện.

## 8. SQL chẩn đoán: đếm hàng, business key và parity

Dưới đây là SQL theo cú pháp **PostgreSQL** dựa trên fixture giả định. Nó có thể được dùng để kiểm tra phép tính logic; không kết nối bất kỳ bảng production nào.

~~~sql
WITH client_events(event_id, variant, user_id, request_id) AS (
    VALUES
    ('eA01', 'A', 'uA01', 'qA01'),
    ('eA02', 'A', 'uA02', 'qA02'),
    ('eB01', 'B', 'uB01', 'qB01'),
    ('eB02', 'B', 'uB01', 'qB01'),
    ('eB03', 'B', 'uB02', 'qB02'),
    ('eB04', 'B', 'uB02', 'qB03'),
    ('eB05', 'B', 'uB02', 'qB03')
)
SELECT
    variant,
    COUNT(*) AS raw_events,
    COUNT(DISTINCT event_id) AS unique_event_ids,
    COUNT(DISTINCT request_id) AS unique_request_ids,
    COUNT(*) - COUNT(DISTINCT request_id) AS extra_rows
FROM client_events
GROUP BY variant
ORDER BY variant;
~~~

Kết quả dự kiến:

| variant | raw_events | unique_event_ids | unique_request_ids | extra_rows |
| --- | ---: | ---: | ---: | ---: |
| A | 2 | 2 | 2 | 0 |
| B | 5 | 5 | 3 | 2 |

### 8.1. Chỉ đếm trùng trong cùng grain hợp lệ

Một query tìm nhóm khóa có nhiều hàng:

~~~sql
WITH client_events(event_id, variant, request_id) AS (
    VALUES
    ('eA01', 'A', 'qA01'),
    ('eA02', 'A', 'qA02'),
    ('eB01', 'B', 'qB01'),
    ('eB02', 'B', 'qB01'),
    ('eB03', 'B', 'qB02'),
    ('eB04', 'B', 'qB03'),
    ('eB05', 'B', 'qB03')
)
SELECT variant, request_id, COUNT(*) AS n_events
FROM client_events
GROUP BY variant, request_id
HAVING COUNT(*) > 1
ORDER BY variant, request_id;
~~~

Kết quả: **(B, qB01, 2)** và **(B, qB03, 2)**. Nếu một request_id được phép dùng lại ở **nhiều tenant/dự án** trong hệ thống thật, dedup key có thể cần `tenant_id + request_id`. Không tự đặt quy tắc chỉ từ tên cột.

### 8.2. Đối soát tập business key, không chỉ số tổng

Giả sử có hai quan hệ `client_request_keys` và `server_request_keys` đã được:
- Lọc **cùng 7-day cohort**, trạng thái server accepted và phiên bản metric.
- Chuẩn hóa cùng business key.
- Dedup ở grain request_id hợp lệ.
- Loại test/bot theo quy tắc giống nhau.

Có thể kiểm tra hai loại lệch:

~~~sql
-- Cú pháp PostgreSQL; dùng trên hai tập request_id đã chuẩn hóa.
SELECT request_id
FROM client_request_keys
EXCEPT
SELECT request_id
FROM server_request_keys;

SELECT request_id
FROM server_request_keys
EXCEPT
SELECT request_id
FROM client_request_keys;
~~~

Nếu cả hai trả 0 hàng, hai tập request_id **khớp nhau** trong phạm vi được đối soát; nhưng raw delivery vẫn có thể dư hàng. Nếu số tổng client và server đều 126 mà có **5 request thiếu và 5 request thừa**, so tổng không phát hiện được; **set difference** mới nhìn ra.

### 8.3. Thiết kế query KPI để tránh count event làm conversion

Một hướng làm đúng (mang tính khung, cần thay theo schema thật):

~~~sql
-- Bảng ví dụ: experiment_assignments một dòng/user,
-- server_requests một dòng/business request,
-- request_accepted_at là timestamp đã commit.
WITH cohort AS (
    SELECT user_id, arm, assigned_at
    FROM experiment_assignments
    WHERE eligible_at_assignment = TRUE
      AND assigned_at >= TIMESTAMP '2026-12-01 00:00:00'
      AND assigned_at <  TIMESTAMP '2026-12-08 00:00:00'
      -- Chỉ chạy khi cohort đã trưởng thành đủ 7 ngày + grace.
),
user_outcome AS (
    SELECT
        c.user_id,
        c.arm,
        CASE WHEN EXISTS (
            SELECT 1
            FROM server_requests r
            WHERE r.user_id = c.user_id
              AND r.status = 'accepted'
              AND r.accepted_at >= c.assigned_at
              AND r.accepted_at < c.assigned_at + INTERVAL '7 days'
        ) THEN 1 ELSE 0 END AS converted_7d
    FROM cohort c
)
SELECT
    arm,
    COUNT(*) AS assigned_users,
    SUM(converted_7d) AS converted_users,
    AVG(converted_7d::numeric) AS user_conversion
FROM user_outcome
GROUP BY arm;
~~~

**Quan trọng:** Đây là khung SQL để giải thích **một user = một outcome**; trong sản phẩm thật phải có khóa assignment duy nhất, UTC/timezone, chính sách bot/test, nguồn user identity, `as_of`, outcome maturity và trạng thái server chuẩn. Không tự chạy SQL với tên bảng minh họa như thể chúng có thật. Chỉ truy vấn có quyền và phiên bản đã được duyệt.

## 9. Python pandas: dựng fixture và đối chiếu với nguồn chuẩn

Mã dưới đây là **ví dụ giáo dục tự chứa**, không truy cập API hay database. Nó dùng một fixture nhỏ **độc lập** với bảng 2.000 người ở phần 5, gồm hai A requests và ba B requests.

~~~python
import pandas as pd

# Raw CLIENT events: 7 hàng, trong đó 2 lần resend của B.
client = pd.DataFrame([
    ("eA01", "A", "uA01", "qA01"),
    ("eA02", "A", "uA02", "qA02"),
    ("eB01", "B", "uB01", "qB01"),
    ("eB02", "B", "uB01", "qB01"),  # retry, new event_id
    ("eB03", "B", "uB02", "qB02"),
    ("eB04", "B", "uB02", "qB03"),
    ("eB05", "B", "uB02", "qB03"),  # retry, new event_id
], columns=["event_id", "arm", "user_id", "request_id"])

# Một row/server accepted request; source-of-truth giả định.
server = pd.DataFrame([
    ("A", "uA01", "qA01"),
    ("A", "uA02", "qA02"),
    ("B", "uB01", "qB01"),
    ("B", "uB02", "qB02"),
    ("B", "uB02", "qB03"),
], columns=["arm", "user_id", "request_id"])

assert client["event_id"].is_unique
assert server["request_id"].is_unique

stats = client.groupby("arm").agg(
    raw_rows=("event_id", "size"),
    unique_event_ids=("event_id", "nunique"),
    unique_request_ids=("request_id", "nunique"),
)
stats["extra_client_rows"] = (
    stats["raw_rows"] - stats["unique_request_ids"]
)

canonical = server.groupby("arm").agg(
    server_unique_requests=("request_id", "nunique"),
    server_converted_users=("user_id", "nunique"),
)

report = stats.join(canonical, validate="one_to_one")
report["raw_minus_canonical"] = (
    report["raw_rows"] - report["server_unique_requests"]
)
print(report.to_string())

duplicates = (
    client.groupby(["arm", "request_id"])
    .agg(n_events=("event_id", "size"))
    .query("n_events > 1")
    .reset_index()
)
print("Duplicate business keys:")
print(duplicates.to_string(index=False))

# Đối soát SET key; không chỉ so tổng.
client_keys = set(client["request_id"])
server_keys = set(server["request_id"])
missing_on_client = server_keys - client_keys
unexpected_on_client = client_keys - server_keys

print("Missing client keys:", missing_on_client)
print("Unexpected client keys:", unexpected_on_client)

assert report.loc["A", "raw_rows"] == 2
assert report.loc["B", "raw_rows"] == 5
assert report.loc["B", "unique_request_ids"] == 3
assert report.loc["B", "server_unique_requests"] == 3
assert report.loc["B", "extra_client_rows"] == 2
assert report.loc["B", "raw_minus_canonical"] == 2
assert len(duplicates) == 2
assert missing_on_client == set()
assert unexpected_on_client == set()

# Tách user conversion khỏi request count.
# Trong fixture này chưa có full eligible cohort -> KHÔNG có mẫu số
# để gọi 2 converted users là 'conversion rate'.
~~~

### 9.1. Diễn giải các kết quả

- `raw_rows` B=5, nhưng `unique_request_ids` B=3.
- `server_unique_requests` B=3: có **hai hàng raw dư**.
- `server_converted_users` B=2 trong fixture vì uB02 tạo hai request; **không được gọi 2/3 là user conversion**, vì 3 là số request, không phải số người đủ điều kiện.
- Hai tập request_id client/server khớp; không có key thiếu/thừa ngoài bản phát lặp.
- Bảng `duplicates` chỉ ra `qB01` và `qB03` có hai raw events mỗi request.

### 9.2. Khi chuyển sang dữ liệu thật

Không phải lúc nào `request_id` toàn cục cũng duy nhất. Trong hệ thống nhiều tenant hoặc nhiều môi trường, cần xác định **composite business key** nếu có. Khi join bảng server/client, giữ rõ grain, dùng kiểm tra `validate` hoặc query fanout, tránh nhân bản request trong kết quả mà lại chẩn đoán nhầm thành producer duplicate.

Mã trên dùng `set` để đối soát key; trên dữ liệu lớn, dùng SQL anti-join/EXCEPT và thống kê count theo phân vùng. Không xuất danh sách request_id thật vào file báo cáo công khai; thay bằng **số tổng và mẫu đã làm sạch**.

## 10. R base: kiểm tra duplicate và parity tương đương

Dùng **base R** với cùng fixture bảy raw events và năm server requests. Không cần package hoặc dữ liệu ngoài.

~~~r
client <- data.frame(
  event_id = c(
    "eA01", "eA02", "eB01", "eB02",
    "eB03", "eB04", "eB05"
  ),
  arm = c("A", "A", "B", "B", "B", "B", "B"),
  user_id = c(
    "uA01", "uA02", "uB01", "uB01",
    "uB02", "uB02", "uB02"
  ),
  request_id = c(
    "qA01", "qA02", "qB01", "qB01",
    "qB02", "qB03", "qB03"
  ),
  stringsAsFactors = FALSE
)

server <- data.frame(
  arm = c("A", "A", "B", "B", "B"),
  user_id = c(
    "uA01", "uA02", "uB01", "uB02", "uB02"
  ),
  request_id = c(
    "qA01", "qA02", "qB01", "qB02", "qB03"
  ),
  stringsAsFactors = FALSE
)

stopifnot(
  length(unique(client$event_id)) == nrow(client),
  length(unique(server$request_id)) == nrow(server)
)

raw_rows <- table(client$arm)

# Unique request_id theo từng arm.
client_unique <- tapply(
  client$request_id, client$arm,
  function(x) length(unique(x))
)
server_unique <- tapply(
  server$request_id, server$arm,
  function(x) length(unique(x))
)
converted_users <- tapply(
  server$user_id, server$arm,
  function(x) length(unique(x))
)

extra <- as.integer(raw_rows) - as.integer(client_unique)
names(extra) <- names(raw_rows)

print(raw_rows)
print(client_unique)
print(server_unique)
print(converted_users)
print(extra)

# Duplicate group: table theo arm và request_id.
event_counts <- aggregate(
  event_id ~ arm + request_id,
  data = client, FUN = length
)
names(event_counts)[3] <- "n_events"
duplicates <- subset(event_counts, n_events > 1L)
print(duplicates)

missing_client <- setdiff(
  server$request_id, client$request_id
)
unexpected_client <- setdiff(
  client$request_id, server$request_id
)

stopifnot(
  as.integer(raw_rows["A"]) == 2L,
  as.integer(raw_rows["B"]) == 5L,
  as.integer(client_unique["B"]) == 3L,
  as.integer(server_unique["B"]) == 3L,
  as.integer(converted_users["B"]) == 2L,
  as.integer(extra["B"]) == 2L,
  nrow(duplicates) == 2L,
  length(missing_client) == 0L,
  length(unexpected_client) == 0L
)
~~~

**Giới hạn:** Base R `table()` và `tapply()` chỉ đếm những hàng trong fixture. Nó **không cho biết 2 user chuyển đổi trên tổng số bao nhiêu user đủ điều kiện**. Không dùng dữ liệu event-only làm mẫu số ITT; cần bảng assignment/eligibility riêng. Cũng không kết luận “retry là root cause” từ kết quả duplicate: cần đối chiếu trace/producer.


## 11. Định lượng tác động: lỗi dữ liệu ảnh hưởng quyết định nào?

Một lỗi đo lường đáng xử lý không chỉ vì số raw events sai, mà vì nó có thể làm sai **KPI, đánh giá A/B, cảnh báo hoặc hoạt động vận hành**.

### 11.1. Bản đồ ảnh hưởng downstream

| Tài sản dữ liệu / quyết định | Rủi ro ở ví dụ B retry | Cách xác minh |
| --- | --- | --- |
| **Raw event dashboard** | B bị đếm 150 thay vì 126 unique requests | So raw events, unique keys và nguồn server |
| **Requests per user KPI** | Nếu lấy raw client events, B thành 0,150 thay vì 0,126 | Kiểm tra SQL, metric version, grain |
| **User conversion KPI** | Nếu lấy raw events/user và gắn nhãn conversion, cả đơn vị lẫn B bị sai | Kiểm tra `COUNT(DISTINCT user_id)`, assignment denominator |
| **A/B readout** | Hiệu quan sát bị thổi phồng, có thể đổi quyết định rollout | Tính lại từ cohort server accepted, kiểm tra inference |
| **Funnel analytics** | Bước “request created” có số vượt bước trước một cách phi lý | Kiểm tra contract các bước và request_id matching |
| **Alert về nhu cầu** | Số event tăng giả kích hoạt cảnh báo hoặc dự báo | Kiểm tra nguồn alert và ngưỡng |
| **Feature store / model training** | Raw event count dư làm sai feature về hoạt động | Trace lineage và các bản snapshot huấn luyện |
| **Báo cáo đối tác** | Có thể báo sai số yêu cầu gửi tới nhà cung cấp | Đối chiếu bản xuất, chính sách sửa lịch sử |

Không phải mọi mục trong bảng **đều đã bị ảnh hưởng**. Issue phải ghi trạng thái **Confirmed / Suspected / Not affected / Pending** kèm bằng chứng. Không nêu “toàn bộ hệ thống dữ liệu bị sai” khi chỉ chứng minh lỗi trong một metric.

### 11.2. Phạm vi thời gian, nền tảng, phiên bản

Tạo ma trận kiểm tra:

| Chiều | Phân nhóm cần đối soát | Mục đích |
| --- | --- | --- |
| **Thời gian** | Theo giờ/ngày release, trước và sau mốc nghi ngờ | Tìm first bad và last known good |
| **Variant** | A/B/không thuộc thử nghiệm | Kiểm tra lỗi tương quan với rollout |
| **SDK/app** | Web, iOS, Android; build/schema version | Xác định producer lỗi |
| **Mạng** | Online, mạng yếu, offline resend | Xem liên hệ với retry |
| **Nguồn** | Client collector, data lake, server canonical | Xác định tầng phát sinh duplicate |
| **Region** | Khu vực hợp lệ và timezone | Tìm lỗi ranh ngày/tính năng theo địa lý |
| **User cohort** | Người mới/quay lại, account test | Xem exposure và coverage |
| **Business outcome** | Accepted/rejected/cancelled | Tránh coi attempt thành accepted |

Nếu không có dữ liệu để xác định first bad, ghi **unknown**, giữ mốc earliest observed riêng. Không sử dụng “thời điểm phát hiện” như bằng chứng bug bắt đầu đúng lúc đó.

### 11.3. Tính mức lệch bằng số học nhưng không đổi đơn vị

Ví dụ phần 5:

| Chỉ số | A | B | Nhận xét |
| --- | ---: | ---: | --- |
| Raw client events | 120 | 150 | B thừa 24 hàng so canonical |
| Unique accepted requests | 120 | 126 | Đơn vị nghiệp vụ đúng theo giả định |
| Unique converted users | 110 | 114 | Khác với requests |
| Raw events/user | 0,120 | 0,150 | Không phải conversion probability |
| Requests/user | 0,120 | 0,126 | Chênh +0,006 request/user |
| User conversion | 11,0% | 11,4% | Chênh +0,4 pp |

**Kết luận tác động có trách nhiệm:** “Trong dữ liệu giả định, 24 raw client events bổ sung ở B là bản phát lặp, khiến raw B request event count tăng từ 126 lên 150. Nếu dashboard dùng raw events để tính requests/user, chênh B−A bị thổi từ +0,006 request/user thành +0,030 event/user. Chỉ số user conversion chuẩn từ server là 11,0% A so 11,4% B, chưa có inference confirmatory.”

Nếu chưa xem các truy vấn thật, phải nói đây là **nguy cơ ở các dashboard phụ thuộc raw event**, không tự xác nhận tất cả dashboard sai.

## 12. Xác định độ nghiêm trọng, ưu tiên và trạng thái xử lý

**Severity** phản ánh mức tác hại thực hoặc tiềm tàng; **priority** phản ánh thứ tự cần xử lý theo tác hại và thời hạn. Không có bảng P0/P1/P2/P3 phổ quát: tổ chức cần áp dụng chính sách incident hiện hành. Bảng sau chỉ là **rubric đào tạo giả định**.

| Mức minh họa | Khi có thể cân nhắc | Phản ứng phù hợp |
| --- | --- | --- |
| **Critical** | Mất dữ liệu không thể khôi phục, lộ dữ liệu nhạy cảm hoặc quyết định vận hành gây hại nghiêm trọng đang diễn ra | Kích hoạt quy trình sự cố/an toàn theo chính sách |
| **High** | KPI quyết định rollout, thanh toán hoặc thông báo đối tác có khả năng sai lớn và đang được dùng | Chặn quyết định dựa metric bị lỗi; giao DRI khẩn |
| **Medium** | Lỗi trong dashboard nội bộ, có nguồn chuẩn thay thế, quyết định chưa được thực hiện | Triage, chú thích dashboard, lập lịch fix |
| **Low** | Lỗi nhãn hoặc dataset test không ảnh hưởng kết luận, có workaround rõ | Ghi nhận, xử lý theo ưu tiên |

**Ví dụ:** Nếu thử nghiệm B sắp ra quyết định rollout sáng mai bằng chỉ số raw event bị thổi phồng, mức **High** có thể hợp lý; nếu chỉ một màn hình staging không được dùng trong quyết định, mức có thể thấp hơn. Cần **ghi lý do và thời hạn thực tế**, không gán severity cố định từ một phép chia 24/126.

### 12.1. State machine minh họa

~~~text
NEW
 |
 v
TRIAGING -- không có đủ chứng cứ --> NEEDS_EVIDENCE
 |
 v
CONFIRMED
 |
 v
IN_PROGRESS
 |
 v
VALIDATING -- test fail --> IN_PROGRESS
 |
 v
RESOLVED
 |
 v
CLOSED
  \
   -> REOPENED nếu regression/backfill sai
~~~

Không đổi `CONFIRMED` chỉ vì một người suy đoán đúng. Không đổi `CLOSED` chỉ vì PR đã merge; cần xác minh **metric downstream và ảnh hưởng lịch sử** đã được xử lý hoặc ghi nhận.

### 12.2. Tách các mốc thời gian

- `detected_at`: lần đầu có alert/người phát hiện.
- `earliest_bad_event_at`: event-time sớm nhất quan sát thấy sai.
- `last_known_good_at`: mốc đã đối soát đúng.
- `triage_started_at`: khi DRI nhận xử lý.
- `mitigation_at`: khi chặn tác động tới người dùng/quyết định.
- `fix_deployed_at`: producer/pipeline phát bản sửa.
- `validated_at`: kiểm tra pass.
- `backfill_completed_at`: khôi phục dữ liệu lịch sử nếu cần.
- `closed_at`: owner ký nhận tiêu chí đóng.

Các mốc này có thể **không trùng nhau**, cần ghi timezone. Để tính thời gian gián đoạn dữ liệu, không dùng `detected_at` thay `earliest_bad_event_at` nếu chưa có chứng cứ.

## 13. Chủ sở hữu: một DRI, nhiều vai trò có trách nhiệm rõ

Một báo cáo “đã giao team data” không có nghĩa ai đó sẽ **chịu trách nhiệm đến cùng**. Nên có **một trực tiếp chịu trách nhiệm phối hợp (DRI)**, các owner kỹ thuật và đầu ra được xác định.

**DRI (Directly Responsible Individual/role)** có trách nhiệm cập nhật trạng thái, điều phối, xác minh đủ điều kiện đóng và bảo đảm không bỏ sót thông báo. DRI có thể không trực tiếp sửa hết mã.

### 13.1. RACI gợi ý cho sự cố giả định

| Hoạt động | Data Engineering on-call | SDK/Backend owner | Analytics Engineering | Product Analytics | QA | PM/Experiment owner |
| --- | --- | --- | --- | --- | --- | --- |
| **Nhận và điều phối incident** | **A/R** | C | C | C | I | I |
| **Tái hiện producer duplicate** | C | **A/R** | C | C | **R** | I |
| **Sửa SDK/idempotency** | C | **A/R** | C | I | R | I |
| **Kiểm tra pipeline/dedup** | C | C | **A/R** | C | R | I |
| **Ước lượng KPI/A-B impact** | C | I | R | **A/R** | C | C |
| **Quyết định tạm dừng readout/rollout** | I | C | C | R | C | **A/R** |
| **Regression và acceptance tests** | C | R | R | C | **A/R** | I |
| **Xác nhận đóng issue** | **A/R** | C | R | R | R | C |

Chú thích: **R** (*Responsible*) thực hiện công việc; **A** (*Accountable*) phê duyệt/chịu trách nhiệm cho đầu ra đó; **C** (*Consulted*) được tham vấn; **I** (*Informed*) được thông báo. Bảng này là **mẫu trách nhiệm theo vai trò**, không phải phân công công ty thật. Thực tế mỗi hoạt động nên có **một A rõ ràng**, dù có nhiều R; quy tắc phê duyệt cuối và escalation có thể theo chính sách tổ chức.

### 13.2. Một bảng owner theo đầu ra

| Deliverable | Owner vai trò minh họa | Điều kiện được xem là hoàn thành |
| --- | --- | --- |
| Trace và reproduction | **SDK owner** | Tái hiện được cùng request_id khác event_id, có test case |
| Dataset impact | **Product Analytics** | KPI trước/sau, cohorts, downstream lineage có ghi trạng thái |
| Producer fix | **SDK/Backend owner** | Retry không tạo count sai; test tích hợp pass |
| Pipeline correction | **Analytics Engineering** | Semantic metric dùng canonical key và đúng grain |
| Backfill runbook | **Data Engineering** | Dry-run, snapshot, rollback, kiểm tra idempotency |
| Acceptance test | **QA** | Retry/no-retry/multi-request/cross-device pass |
| Decision protection | **Experiment owner** | Dashboard chú thích, readout dùng nguồn chuẩn, thông báo người ra quyết định |
| Issue closure | **Incident DRI** | Thu đủ bằng chứng, ký xác nhận fix/impact, ghi residual risk |

Nếu owner vắng mặt, ghi **backup/escalation route**. Không dùng placeholder như `@someone` trong ticket chính thức mà không thay bằng người/nhóm có trách nhiệm và cách liên hệ nội bộ được phép.

### 13.3. Handoff không phải gửi một tin nhắn

Khi chuyển từ Product Analytics tới SDK owner, nên truyền:
- Repro fixture + expected/actual.
- Version và điều kiện tái hiện.
- Nguồn chuẩn đối chiếu.
- Impact ước tính và dashboards đang bị ảnh hưởng.
- Ưu tiên xử lý và người quyết định hold rollout.
- Acceptance criteria và owner xác nhận.
- Hẹn mốc cập nhật theo chính sách thực tế.

Người nhận cần **acknowledge ownership** trên hệ thống issue, không coi tin nhắn “đã tag bạn” là hoàn tất phân công.

## 14. Root cause analysis (RCA): đi từ chứng cứ tới giả thuyết có thể bác bỏ

Giả thuyết chính trong bài:

> “SDK B tạo một `event_id` mới mỗi lần retry gửi lại event của **cùng business request_id**, và downstream metric đếm raw rows thay vì canonical request keys.”

Để xác minh, đặt các câu hỏi **có phép kiểm tra**:

| Giả thuyết | Dấu hiệu xác nhận | Điều có thể bác bỏ |
| --- | --- | --- |
| **Retry đổi event_id** | Trace request_id qB01, cùng `occurred_at`, hai `event_id`, attempt 1/2 | Không có resend hoặc sự kiện đến từ hai request nghiệp vụ thực |
| **Collector replay** | Một event_id được nhận lại do queue at-least-once | Event IDs khác do producer tạo, collector chỉ nhận một lần |
| **JOIN fanout** | Raw producer đúng một hàng, transform nhân khi join bảng phụ | Raw producer đã có duplicate trước JOIN |
| **Server double commit** | Hai accepted request rows thật/khác transaction | Server chỉ một committed request_id |
| **Metric đếm sai grain** | Semantic layer dùng `COUNT(*)` thay `COUNT(DISTINCT request_id)` | Semantic layer đã dùng nguồn canonical chính xác |
| **Time-window drift** | Lệch chỉ quanh ranh ngày hoặc timezone/late arrival | Duplicate request_id xảy ra cùng cửa sổ, không phụ thuộc ranh |

Có thể đồng thời có **producer duplicate** và **metric semantic error**. Chỉ sửa producer không chắc đã khôi phục dữ liệu lịch sử hoặc sửa dashboard vẫn dùng raw event count.

### 14.1. “5 Whys” không thay chứng cứ

Ví dụ mạch lý luận:

1. KPI B tăng giả? Vì raw `request_created` ở B thừa 24 hàng.
2. Vì sao có hàng thừa? Cùng request_id được nhận nhiều lần.
3. Vì sao được nhận nhiều lần? Retry/resend khi ACK thất lạc là **giả thuyết**.
4. Vì sao không được dedup? Event ID thay đổi và semantic layer dùng `COUNT(*)`.
5. Vì sao lỗi không bị chặn? Contract test chưa bao phủ retry/no-retry, chưa có parity alert với server.

Mỗi bước **phải có evidence riêng** trước khi coi là confirmed. Một câu trả lời trong buổi họp không phải RCA nếu thiếu trace hoặc test làm lại được.

### 14.2. Kết luận RCA cần mô tả hai cấp

- **Trigger gần:** Resend trong điều kiện ACK/network.
- **Control thất bại:** Thiếu idempotent key/dedup đúng grain, không có parity test, metric sai nguồn.
- **Gốc hệ thống:** Producer–consumer contract không quy định rõ semantics retry; owner của KPI không có test biến cố trùng.
- **Biện pháp ngăn tái phát:** Contract, integration test, metric test, alert, owner được giao.

Không viết RCA theo hướng đổ lỗi cá nhân như “kỹ sư quên dedup”. Bài học chính là **cách hệ thống cho phép sai lệch đi qua nhiều lớp tới quyết định**.

## 15. Sửa lỗi: producer, consumer, semantic layer và giao diện ra quyết định

Đối với ví dụ retry, kế hoạch sửa nên có **nhiều hàng rào**, không chỉ một câu “thêm DISTINCT”.

### 15.1. Producer và SDK

- Xác định **business operation ID**/idempotency key ổn định qua retry của **cùng thao tác**.
- Không tạo một business request mới khi chỉ resend do timeout/ACK lost.
- Tách `occurred_at` (thời điểm nghiệp vụ) khỏi `ingested_at` (thời điểm nhận).
- Có thể giữ cùng event_id khi resend **cùng logical event**, tùy contract; không áp quy tắc này mù quáng nếu hệ thống chủ đích ghi từng delivery attempt như event riêng.
- Bổ sung test khi mất ACK, retry nhiều lần, offline flush, restart app và cross-device.
- Phiên bản schema cần thay đổi được kiểm soát, tương thích consumer theo chính sách.

### 15.2. Collector và data pipeline

- Xác định semantics của transport: at-most-once, at-least-once hay exactly-once **ở lớp nào**.
- Nếu có at-least-once, dùng khóa idempotency phù hợp tại lớp semantic khi tính **request count**.
- Lưu raw log để điều tra, **không xóa chứng cứ thô** tùy tiện.
- Tách dữ liệu raw/event-delivery khỏi bảng **canonical business event** đã xác minh.
- Kiểm tra late arrivals, watermark, replay và partition logic.
- Dedup theo **business grain hợp lệ** (có thể tenant_id + request_id + event_type), không chỉ theo user_id.

### 15.3. Semantic metric và dashboard

- **User conversion:** từ assignment cohort và canonical request/user keys trong 7 ngày.
- **Requests/user:** từ số unique accepted business requests.
- **Raw event deliveries:** giữ riêng để QA ingestion, không đổi tên thành conversion.
- Gắn metric version và data-quality status cho biểu đồ đang dùng.
- Tính lại các readout bị ảnh hưởng và ghi **sai số trước/sau**.
- Nếu chưa có số đúng, gắn **“data under investigation”** hoặc tạm ngừng hiển thị cho quyết định nhạy cảm, theo quyền quyết định của owner.

### 15.4. Vì sao một `DISTINCT` không phải lúc nào cũng đủ?

- `COUNT(DISTINCT event_id)` không xử lý resend có event_id mới.
- `COUNT(DISTINCT user_id)` có thể đúng cho user conversion nhưng **xóa các request hợp lệ thứ hai** khi mục tiêu là requests/user.
- `COUNT(DISTINCT request_id)` chỉ an toàn nếu request_id có semantics/uniqueness đủ, không NULL và không dùng lại giữa tenants.
- Nếu một request_id bị ghi ở **hai trạng thái accepted/rejected**, cần quy tắc nghiệp vụ chọn trạng thái chuẩn.
- Một event thật bị thiếu không thể hồi phục chỉ bằng dedup các event còn lại.

Sửa đúng cần **event contract + metric contract + đối soát nguồn chuẩn**, không chỉ một thao tác SQL.

## 16. Backfill lịch sử: sửa dữ liệu mà không tạo lỗi mới

Một lỗi tồn tại nhiều ngày có thể đã được materialize trong bảng, dashboard cache, export hoặc feature store. Sửa code từ hôm nay **không tự sửa quá khứ**.

### 16.1. Checklist trước backfill

1. Chốt phạm vi **first bad → last affected**, có bằng chứng và nêu vùng chưa biết.
2. Định nghĩa bản **canonical output** kỳ vọng trên request IDs hợp lệ.
3. Lưu snapshot/backup và **data lineage** của bảng bị ảnh hưởng.
4. Xác định owner phê duyệt thay đổi lịch sử và người dùng báo cáo cần thông báo.
5. Dry-run trên staging hoặc một phân vùng nhỏ bằng fixture/số liệu đã đối soát.
6. Kiểm tra **idempotent backfill**: chạy lại hai lần cho cùng kết quả.
7. Có rollback hoặc restore strategy nếu số count bất thường.
8. Tính delta trước/sau theo ngày, arm, app version, region và metric.
9. Giám sát downstream extracts/models/alerts dùng dữ liệu đã thay đổi.
10. Ghi version, thời điểm chốt và **thông báo sửa lịch sử** nếu báo cáo cũ từng được chia sẻ.

### 16.2. Ví dụ expected trước/sau

| KPI trong cohort minh họa | Trước sửa nếu dùng raw | Sau đối soát canonical | Điều cần xác nhận |
| --- | ---: | ---: | --- |
| B `request_created` delivery rows | 150 | Có thể vẫn 150 trong raw | Raw không nhất thiết bị xóa |
| B canonical accepted requests | Có thể hiển thị 150 sai | **126** | Một request_id nghiệp vụ một đơn vị |
| B requests/user | 0,150 sai | **0,126** | 1.000 assigned users trưởng thành |
| A requests/user | 0,120 | **0,120** | Không đổi nếu A không có duplicate |
| B user conversion | Không suy từ 150 raw | **114/1.000 = 11,4%** | Unique accepted users |
| A user conversion | Không suy từ 120 raw | **110/1.000 = 11,0%** | Unique accepted users |

Raw logs vẫn hữu ích để audit và kiểm tra retry. Backfill phải sửa **bảng canonical/KPI** đúng nguồn mà không phá dữ liệu audit nếu chính sách cho phép giữ log.

### 16.3. Một phép backfill “pass” cần cả tính đúng và an toàn

Không đủ khi job báo exit code 0. Cần:
- Số canonical requests khớp server trong phạm vi.
- Không mất request hợp lệ có nhiều request cùng user.
- Không tăng request ở các phân vùng không bị ảnh hưởng.
- Tái chạy idempotent.
- Dashboard và extract dùng version sau sửa.
- Owners xác nhận không còn quyết định pending dựa trên metric cũ mà chưa được thông báo.

Nếu chỉ khôi phục **một phần dữ liệu** vì không thể truy lại nguồn, ghi `PARTIAL_RECOVERY` và mức thiếu còn lại; không đánh dấu “all fixed” khi có residual bias chưa biết.


## 17. Validation: chứng minh đã sửa đúng, không chỉ “không còn alert”

Một fix được xem là thành công khi:
1. **Bug ban đầu không tái hiện** trong các điều kiện đã ghi.
2. **Hành vi hợp lệ vẫn đúng**: nhiều request thật từ cùng user không bị loại.
3. **Metric downstream** khớp canonical source theo phạm vi và điều kiện chốt.
4. Không phát sinh regression ở A/B, app versions và các điều kiện mạng khác.
5. Lịch sử bị ảnh hưởng đã được **backfill hoặc công bố giới hạn chưa sửa**.
6. Có owner xác nhận và ghi kết quả, không chỉ “đã deploy”.

### 17.1. Test matrix tối thiểu

| Test case | Input / điều kiện | Expected | Người xác nhận |
| --- | --- | --- | --- |
| **T1 — Normal one request** | Một submit được server accepted, không retry | Một accepted request; KPI request count =1 | QA + Backend |
| **T2 — ACK lost / resend** | Một submit accepted, collector ACK thất lạc, SDK resend | Raw delivery có thể >1 nhưng canonical request count =1 | SDK + Data Engineering |
| **T3 — Many legitimate requests** | Cùng user tạo hai request_id khác nhau | Request count =2, user conversion count =1 | Analytics Engineering |
| **T4 — Failed submit** | Server rejected; client attempt tồn tại | Accepted request count =0; attempt metric riêng | Backend + Analytics |
| **T5 — Replay/backfill** | Ingestion lại cùng event/request_id | Canonical output không đổi qua lần chạy thứ hai | Data Engineering |
| **T6 — A/B parity** | Cùng hành động ở A/B trong cùng schema | KPI semantic ngang nhau khi fixture tạo cùng số accepted requests | QA + Analytics |
| **T7 — Late event** | `occurred_at` trong cửa sổ; `ingested_at` đến sau theo grace | Đếm vào đúng kỳ khi dữ liệu đã chốt; không lấy ingestion time làm thời điểm nghiệp vụ | Data Platform |
| **T8 — Boundary** | Event đúng đầu/cuối cửa sổ `[start,end)` | Bao gồm start, loại end; timezone đúng | Analytics Engineering |
| **T9 — Missing key** | request_id NULL hoặc conflict tenant | Vào quarantine/data-quality alert; không silently gộp sai | Schema owner |
| **T10 — Source parity** | Client keys trùng canonical keys sau xử lý, cùng cohort | Không có unexpected/missing keys vượt chính sách đã chốt | Product Analytics |
| **T11 — Multiple platforms** | Web/iOS/Android, online/offline | Same business event semantics; không tăng fake requests | App QA |

### 17.2. Acceptance criteria của sự cố ví dụ

**Không đủ:** “Trong 15 phút qua không còn duplicate thấy trên dashboard”, bởi nếu volume ít hoặc lỗi chỉ xảy ra khi ACK lost, alert có thể im dù bug còn.

Tiêu chí có thể kiểm chứng:

- Trong fixture T2, cùng request_id có retry nhưng **canonical accepted request count =1** qua mọi lần chạy.
- Với fixture T3, hai request_id thật của cùng user được đếm đúng **2 requests**, còn user conversion đếm **1 user**.
- Trong cohort bị ảnh hưởng, unique accepted requests A=120, B=126; unique converted users A=110, B=114, n assigned mỗi arm=1.000 theo nguồn giả định.
- Các metric semantic không còn sử dụng raw client delivery count làm user conversion.
- Truy vấn theo `request_id` tìm được request bị thiếu/thừa; kết quả đối soát được lưu với kỳ chốt.
- Nếu backfill, chạy hai lần không thay count, không đổi phân vùng không liên quan.
- Report và dashboard cũ có **chú thích/revision**; người nhận thông tin trước đã được thông báo nếu cần.
- Owners của kỹ thuật, dữ liệu và nghiệp vụ ghi xác nhận theo phạm vi trách nhiệm.

Các số 120/126/110/114 là **expected của bộ số bài học**. Trong sự cố thực, acceptance phải sinh từ **nguồn chuẩn được đối soát**, không sao chép số này.

### 17.3. Kiểm tra giám sát ngăn tái phát

Các phép đo giám sát có thể gồm:

\[
\text{extra-event ratio}
=
\frac{\text{raw rows}-\text{unique business keys}}
{\text{raw rows}},
\]

\[
\text{server coverage}
=
\frac{\#\text{accepted request keys có client match}}
{\#\text{accepted request keys server}},
\]

\[
\text{unexpected-client ratio}
=
\frac{\#\text{client keys không có server accepted match}}
{\#\text{client keys được xét}}.
\]

Cần xác định **window, late-arrival watermark, key hợp lệ, producer expected semantics và threshold**. Nếu event transport được phép at-least-once, **raw duplicate ratio >0 không mặc nhiên là lỗi**, miễn semantic layer/idempotency đúng. Alert cần nhận diện **KPI lệch nguồn chuẩn** hoặc mức resend bất thường thực sự, không báo giả mỗi lần mạng retry hợp lệ.

### 17.4. Không để “sửa metric” che nguy cơ người dùng

Nếu event duplicate do **server xử lý submit hai lần**, đây có thể không còn là lỗi analytics thuần túy: người dùng có thể vô tình gửi hai yêu cầu thật, cần kiểm tra **tác động nghiệp vụ** và idempotent transaction. Không chỉ dedup dashboard để làm số đẹp; cần sửa nguyên nhân tạo tác vụ lặp nếu sản phẩm bị ảnh hưởng.

## 18. Truyền thông và kiểm soát quyết định khi số liệu chưa đáng tin

Một measurement incident còn mở phải có **thông báo phù hợp với tác động**, đặc biệt nếu KPI ảnh hưởng thử nghiệm A/B, báo cáo lãnh đạo hoặc cảnh báo tự động.

### 18.1. Thông báo ban đầu: ngắn, có thể hành động

Mẫu thông báo bằng chứng trong tình huống giả định:

> **Data quality notice — MEAS-EX-011 (TRIAGING).** KPI được xây từ raw client `request_created` trong nhánh B có dấu hiệu đếm trùng theo `request_id`. Trong cohort minh họa, B có 150 raw events nhưng chỉ 126 accepted request IDs trên server; 24 raw rows thừa. Các biểu đồ và quyết định dựa trên raw request events **không nên dùng để xác nhận tăng conversion** cho đến khi metric owner đối soát. Canonical user conversion cần tính từ assignment và server accepted. **DRI: Data Engineering on-call (vai trò minh họa)**; **impact analyst: Product Analytics**; **technical owner: SDK owner**. Lần cập nhật tiếp theo theo kênh incident đã chọn.

Không dùng câu “toàn bộ dữ liệu sai” hoặc “đã tìm ra nguyên nhân retry” khi chỉ mới có triệu chứng.

### 18.2. Mẫu cập nhật theo tiến độ

| Trạng thái | Nội dung cần gửi |
| --- | --- |
| **Detected** | Triệu chứng, dashboard nghi ảnh hưởng, người nhận và DRI |
| **Triaging** | Bằng chứng, nguyên nhân đang xét, phạm vi chưa biết, mitigations |
| **Fix in progress** | Kế hoạch producer/pipeline, test, rủi ro deployment |
| **Validating** | Kết quả T1–T11, chênh metrics trước/sau, backfill status |
| **Resolved** | Nguồn chính đã ổn, ảnh hưởng lịch sử đã xử lý đến đâu |
| **Closed** | RCA được xem xét, owners ký nhận, cảnh báo ngăn tái phát |
| **Reopened** | Bằng chứng regression hoặc thiếu phục hồi mới phát hiện |

**Một thông báo không đủ nếu dashboard cũ vẫn hiển thị màu xanh “B thắng” mà không có dấu cảnh báo.** Cần sửa trực tiếp điểm tiêu thụ dữ liệu, áp dụng decision hold theo quyền của PM/Experiment owner, và truy vết những bản xuất đã dùng chỉ số cũ.

### 18.3. Nhận trách nhiệm giao tiếp

- **Incident DRI** bảo đảm trạng thái được cập nhật và có lịch review.
- **Product Analytics** nêu con số bị ảnh hưởng/không ảnh hưởng, ngưỡng suy luận và cách tính đúng.
- **Experiment owner/PM** quyết định hoãn/tiếp tục dựa KPI hợp lệ, không giao quyết định kinh doanh cho một alert.
- **Data Engineering/SDK** nêu việc triển khai code và bằng chứng parity, không tự kết luận readout nhân quả.
- **Data Governance/Security** tư vấn nếu log chứa PII, sự cố có liên quan access hoặc thông tin nhạy cảm.

Không gán “PM phải rollback” như quy tắc phổ quát: quyền và quy trình triển khai phụ thuộc hệ thống. Quan trọng là **người có thẩm quyền đã được chỉ định, biết vấn đề và có đường hành động**.

## 19. Mẫu ticket hoàn chỉnh có thể dùng lại

Đây là **mẫu báo cáo minh họa đã điền**, mọi tên, giá trị và thời điểm đều giả. Khi áp dụng thực, thay phần ví dụ bằng bằng chứng và owner thực tế; không dùng các tên vai trò giả thay cho người nhận đã xác nhận.

### 19.1. Issue MEAS-EX-011 — B raw `request_created` bị đếm trùng

**Issue ID:** `MEAS-EX-011`  
**Status:** `TRIAGING`  
**Detected at:** `2026-12-15T02:00:00Z` (mốc giả định)  
**First bad event:** `UNKNOWN; earliest observed 2026-12-10T09:05:00Z`  
**Environment:** `staging/web/sdk-vX` để tái hiện; production impact chưa xác minh  
**Event:** `request_created` schema v3  
**Affected metric:** raw client request events / assigned user; risk đối với requests/user và readout A/B nếu dashboard dùng raw  
**Decision at risk:** diễn giải B có làm tăng request hoặc conversion hay không  
**DRI:** `DE-ONCALL` (vai trò giả định)  
**Producer owner:** `SDK-OWNER`  
**Semantic metrics owner:** `ANALYTICS-ENG`  
**Impact owner:** `PRODUCT-ANALYTICS`  
**Business decision owner:** `EXPERIMENT-PM`  
**QA owner:** `QA-TRACKING`

**Expected behavior:**
- Một committed request_id được đếm **một** ở canonical accepted request metric.
- Retry transport của cùng request không tạo yêu cầu nghiệp vụ mới.
- Nếu một user có hai request_id accepted thật, requests/user đếm cả hai; user conversion đếm user một lần.

**Observed behavior (chứng cứ trong fixture):**
- B có 5 raw rows nhưng 3 unique business request IDs.
- `qB01` và `qB03` mỗi ID có hai event_id khác nhau.
- Server canonical có 3 accepted request IDs B; hai tập business keys client/server khớp.
- Trong bộ số cohort giả định lớn hơn: B=150 client rows so 126 accepted request IDs, extra=24.

**Reproduction steps:**
1. Trên staging với schema v3, gửi một yêu cầu B và lấy request_id.
2. Mô phỏng ACK lost rồi resend cùng business request.
3. Kiểm tra collector có hai event_id cùng request_id.
4. Kiểm tra server chỉ một committed request_id.
5. Chạy truy vấn đếm raw rows/unique request IDs và đối soát source.
6. Chạy control no-retry, A và hai request thật khác ID.

**Expected vs actual:**

| Phép đo B trong fixture | Expected | Actual |
| --- | ---: | ---: |
| Committed request IDs | 3 | 3 |
| Canonical KPI count | 3 | 3 nếu dùng đúng server |
| Raw client delivery rows | Không phải cơ sở KPI | 5 |
| Raw-derived request count **nếu đếm hàng** | 3 | **5 (sai +2)** |

**Impact/Scope:** Confirmed trong dữ liệu mô phỏng; production scope, affected versions và historical window còn **PENDING INVESTIGATION**. Nếu readout dùng raw, các KPI liên quan có thể quá cao. **Không công bố causal lift** cho tới khi đối soát.

**Hypothesis:** SDK tạo event_id mới khi resend và semantic metric đếm raw rows. **Chưa confirmed root cause** nếu chưa có trace producer và code path.

**Immediate mitigation:** Gắn cảnh báo lên metric raw/experiment readout liên quan; thông báo owner giữ quyết định rollout đang phụ thuộc KPI đó; chuyển báo cáo quan sát sang canonical source nếu đã được xác minh.

**Proposed fix:** Cố định idempotent business key trong retry, chuẩn hóa canonical request metric, thêm automated contract tests, lên kế hoạch backfill historical semantic table nếu cần.

**Validation criteria:** T1–T11 theo ma trận phần 17; parity theo request IDs, đúng grain, đúng window, không mất multi-request; backfill idempotent; owners xác nhận.

**Next update / owner:** DRI cập nhật khi có trace xác nhận nguyên nhân và impact window; thời hạn cụ thể cần ghi trong issue thật theo quy định incident của tổ chức.

### 19.2. Mẫu khung ngắn để sao chép cho lỗi khác

~~~text
ISSUE_ID:
TITLE:
STATUS:
DETECTED_AT: <ISO 8601 UTC>
EARLIEST_BAD / LAST_KNOWN_GOOD:
ENVIRONMENT / SDK_VERSION / SCHEMA_VERSION:
EVENT_NAME / EVENT_CONTRACT_LINK:
METRIC_NAME / METRIC_CONTRACT_VERSION:
BUSINESS_DECISION_AT_RISK:
EXPECTED:
ACTUAL:
REPRODUCTION_PRECONDITIONS:
REPRODUCTION_STEPS:
MINIMAL_SAFE_FIXTURE:
EVIDENCE / QUERY / SNAPSHOT:
ROOT_CAUSE_STATUS: hypothesized | confirmed | unknown
AFFECTED_WINDOWS / ARMS / PLATFORMS:
QUANTIFIED_IMPACT / UNCERTAINTY:
SEVERITY_RATIONALE:
DRI / TECH_OWNER / ANALYTICS_OWNER / QA_OWNER:
MITIGATION / DECISION_HOLD:
FIX / BACKFILL / ROLLBACK_PLAN:
ACCEPTANCE_TESTS / RESULTS:
DOWNSTREAM_COMMUNICATIONS:
RESIDUAL_RISK:
NEXT_UPDATE / CLOSURE_APPROVERS:
~~~

Đừng bắt buộc mọi trường đều có dữ liệu ngay khi triage. Nhưng trường chưa xác minh phải được đánh dấu **UNKNOWN/PENDING**, có owner/next step, không tự điền giá trị cho đủ mẫu.

## 20. Những lỗi báo cáo đo lường thường gặp

| Cách báo cáo kém | Vì sao gây hại | Cách viết/sửa |
| --- | --- | --- |
| “Chart trông lạ.” | Không có metric/đối tượng/điều kiện | Ghi metric, window, A/B, expected/actual và link nguồn có quyền |
| “B tăng 25% vì tính năng tốt.” | Raw event/user bị trộn với user conversion | Tách event, request, user và estimand |
| “Đã dedup theo user.” | Có thể xóa nhiều request hợp lệ | Dedup theo business grain; user conversion tính riêng |
| “Hai bảng bằng tổng, chắc không lỗi.” | Có thể vừa thiếu vừa thừa keys | Đối soát set difference và coverage |
| “Chạy DISTINCT là xong.” | Có nhiều loại ID/semantics; data lịch sử chưa sửa | Contract, source parity, backfill và test |
| “Lỗi có từ ngày phát hiện.” | Phát hiện không đồng nghĩa first bad | Ghi earliest observed và last known good riêng |
| “Do team SDK.” | Chưa có trace; không có DRI xuyên suốt | Phân biệt hypothesis/confirmed và giao owner |
| “Đã tag team data.” | Không ai chịu trách nhiệm từng deliverable | DRI, owner, acknowledgment, acceptance |
| “PR đã merge, đóng.” | Dashboard cache/backfill/inference có thể chưa sửa | Validate end-to-end và stakeholder sign-off |
| “P1 vì trùng 24 hàng.” | Severity phụ thuộc quyết định, phạm vi, mức hại | Ghi severity rationale và urgency |
| “Tất cả chỉ số đều sai.” | Khái quát vượt chứng cứ | Liệt kê confirmed/suspected/unaffected |
| “Raw log bị lỗi, xóa tất cả.” | Xóa audit trail và sự kiện thật | Giữ raw có kiểm soát, sửa canonical layer |
| “Thiếu log = user không chuyển đổi.” | Missingness bị ép thành 0 | Kiểm tra nguồn và outcome maturity |
| “Ảnh chụp có user thật gửi mọi người.” | Rò rỉ PII/quyền truy cập | Anonymize, least privilege, retention |
| “Test trên staging pass nghĩa là production sạch.” | Khác platform, build, traffic và lịch sử | Validate theo phạm vi môi trường thật có quyền |
| “Dùng p-value để chứng minh tracking đúng.” | Thống kê không kiểm tra nguồn | Data QA và parity/contract tests trước inference |

Một báo cáo lỗi tốt có thể rất ngắn nếu **bằng chứng đủ và đúng người xử lý**; một báo cáo rất dài vẫn thất bại nếu không có **repro, owner và acceptance criteria**.


## 21. Bài tập độc lập: từ lệch số tới issue có DRI

*Hai tình huống A và B dưới đây là **dữ liệu giả định độc lập**. Không cộng các số này với ví dụ `MEAS-EX-011` hoặc fixture bảy hàng ở các phần trước.*

### Tình huống A — `listing_contact_submitted` bị phát trùng

Một thử nghiệm danh sách tài sản có **1.600 user đủ điều kiện**, được randomize **800 vào A, 800 vào B**. Mọi user đã đủ cửa sổ 7 ngày, source server ghi những yêu cầu liên hệ hợp lệ, event client có tên `listing_contact_submitted`.

| Chỉ số giả định | A | B |
| --- | ---: | ---: |
| User được phân bổ đủ điều kiện | **800** | **800** |
| User có ít nhất một contact request server accepted | **80** | **84** |
| Unique contact request_id server accepted | **88** | **92** |
| Raw client `listing_contact_submitted` rows | **88** | **104** |
| Unique request_id trong client | **88** | **92** |

Giả định trong bài này **không có client request_id thiếu/thừa so server**, không có lỗi khác; phần B có bản phát lặp. Trường `request_id` được định nghĩa duy nhất theo business request trên bộ dữ liệu giả.

**Câu hỏi A1 — Phép tính:**

1. Số raw client events thừa ở B là bao nhiêu?
2. Tính raw events per assigned user của A/B; chênh B−A và lift tương đối trên raw events/user.
3. Tính accepted requests per assigned user của A/B; chênh đúng theo nghiệp vụ.
4. Tính user conversion ở A/B và chênh điểm phần trăm.
5. Bao nhiêu phần trăm raw B là hàng thừa? Raw B cao hơn unique request B bao nhiêu phần trăm, dùng mẫu số canonical?
6. Có thể kết luận B thắng A/B test chỉ từ bảng này không? Cần bổ sung thông tin gì?

**Câu hỏi A2 — Báo cáo sự cố:**

7. Đặt tiêu đề issue chứa event, triệu chứng và điều kiện; phân biệt **đã xác nhận** và **đang giả thuyết**.
8. Viết một dòng **Expected vs Actual** có đúng grain và số liệu.
9. Nêu owner theo vai trò cho DRI, producer, semantic metric, impact analysis, QA và quyết định rollout.
10. Chỉ định một biện pháp **mitigation** giúp tránh quyết định sai trước khi có fix.
11. Ghi ít nhất năm bước **reproduction** trên môi trường an toàn.
12. Đặt bốn **acceptance criteria** để tránh đóng issue chỉ vì PR merge.
13. Severity sẽ khác thế nào nếu đây là dashboard staging không ai dùng và nếu đây là readout định quyết định rollout hôm nay?

### Tình huống B — Mini-fixture tách hai request hợp lệ khỏi ba hàng retry

Một dataset khác **không thuộc toàn bộ cohort ở tình huống A** có sáu raw events:

| event_id | user_id | request_id | Ghi chú |
| --- | --- | --- | --- |
| eX01 | uX01 | x01 | Yêu cầu accepted |
| eX02 | uX01 | x01 | Resend cùng request |
| eX03 | uX01 | x02 | Yêu cầu accepted khác |
| eX04 | uX02 | x03 | Yêu cầu accepted |
| eX05 | uX02 | x03 | Resend cùng request |
| eX06 | uX02 | x03 | Resend lần nữa |

Nguồn server có ba accepted request keys `x01`, `x02`, `x03`. Chưa có danh sách tất cả user đủ điều kiện của thử nghiệm.

**Câu hỏi B:**

14. Có bao nhiêu raw events, unique event_id, unique business request_id và raw rows thừa?
15. Vì sao `COUNT(DISTINCT event_id)` không sửa được overcount?
16. Vì sao `COUNT(DISTINCT user_id)` không phải số request hợp lệ?
17. Nếu thiếu bảng assignment/eligibility, có thể tính “user conversion rate” từ fixture không?
18. Nếu hệ thống thật có hai tenants được phép dùng cùng `request_id`, business key cần xem lại theo hướng nào?
19. Nếu `occurred_at` nằm ngày trước nhưng `ingested_at` đến ngày sau, nên tính event theo mốc nào và điều kiện nào cần có?

### Tình huống C — Chốt owner và hành động

Kỹ sư producer nói “Raw event có thể at-least-once, đây là bình thường”. Nhà phân tích nói “Thế thì dữ liệu tốt rồi”, và PM tiếp tục dùng raw events/user làm conversion.

**Câu hỏi C:**

20. Cả hai phát biểu trên đã đủ chưa? Tách **transport semantics** khỏi **business metric semantics**.
21. Ai chịu trách nhiệm bảo đảm PM không quyết định dựa trên một KPI đang nghi bị sai?
22. Nêu điều kiện đóng issue khi raw log vẫn có duplicate delivery nhưng semantic KPI đã được sửa đúng.
23. Soạn một thông báo **ba câu** gửi người đọc dashboard, vừa trung thực về mức ảnh hưởng vừa có hành động cụ thể.

**Tự làm trước khi xem lời giải.** Đặc biệt, các câu hỏi yêu cầu nhận diện giới hạn phải được trả lời bằng điều kiện/giả định cụ thể, không chỉ “cần kiểm tra thêm”.

## 22. Lời giải tự đối chiếu và lý do

### Đáp án A1 — Số học và metric contract

**1.** Raw B có 104 rows, unique accepted request IDs là 92:

\[
\boxed{104-92=12\text{ raw events thừa}}.
\]

**2. Raw events/user:**

\[
r_A^{raw}=\frac{88}{800}=\boxed{0{,}110},
\quad
r_B^{raw}=\frac{104}{800}=\boxed{0{,}130}.
\]

\[
\Delta_{raw}=0{,}130-0{,}110
=\boxed{+0{,}020\text{ event/user}}.
\]

Lift tương đối của raw events/user là:

\[
\frac{0{,}020}{0{,}110}
\approx\boxed{+18{,}18\%}.
\]

**Không nói “conversion tăng 18,18%”**: đây là sự thay đổi của metric raw events/user đang bị trùng.

**3. Accepted requests/user từ server:**

\[
r_A^{request}=\frac{88}{800}=\boxed{0{,}110},
\quad
r_B^{request}=\frac{92}{800}=\boxed{0{,}115},
\]

\[
\Delta_{request}=\boxed{+0{,}005\text{ request/user}}.
\]

Raw B làm chênh số học tăng từ **0,005 accepted requests/user** thành **0,020 raw events/user** nếu hiểu hai chỉ số như nhau. Phải sửa nguồn/đơn vị trước khi diễn giải.

**4. User conversion:**

\[
p_A^{user}=\frac{80}{800}=\boxed{10{,}0\%},
\quad
p_B^{user}=\frac{84}{800}=\boxed{10{,}5\%}.
\]

\[
\Delta_{user}=\boxed{+0{,}5\text{ điểm phần trăm}}.
\]

**5. Hai mẫu số duplicate:**

\[
\frac{12}{104}\times100
\approx\boxed{11{,}54\%\text{ raw B là hàng dư}},
\]

\[
\frac{12}{92}\times100
\approx\boxed{13{,}04\%\text{ cao hơn canonical}}.
\]

Hai tỷ lệ này khác nhau vì định nghĩa mẫu số khác nhau, không phải vì phép tính mâu thuẫn.

**6. Kết luận A/B:** Chưa đủ để tuyên bố B thắng. Bảng có chênh quan sát user conversion **+0,5 pp**, nhưng cần kiểm tra assignment/eligibility, tracking parity, outcome maturity, số đơn vị độc lập, CI/p-value hoặc phương pháp đã đăng ký, guardrails và ngưỡng lợi ích kinh doanh. Nếu source server đã tin cậy, dùng **tỷ lệ user accepted**, không thay bằng raw events.

### Đáp án A2 — Lập ticket và phân công

**7. Tiêu đề gợi ý:**

> “`listing_contact_submitted` ở B có raw rows nhiều hơn unique accepted request_id — đang kiểm tra khả năng duplicate khi retry.”

**Confirmed:** Raw B 104, unique request B 92, extra 12 trong dữ liệu giả định. **Hypothesized:** Duplicate do retry/SDK nếu chưa có trace và integration test. Không ghi “SDK chắc chắn lỗi” khi chưa đủ bằng chứng.

**8. Expected vs Actual:**

> “Expected requests/user của B là 92/800=0,115 từ 92 accepted business requests; dashboard raw đếm 104/800=0,130 event/user và bị hiểu nhầm là cùng KPI. Raw B thừa 12 delivery rows.”

**9. Owner:**
- **DRI:** Data Engineering on-call (điều phối tới đóng).
- **Producer fix:** SDK/Event producer owner.
- **Semantic KPI:** Analytics Engineering.
- **Impact:** Product Analytics.
- **QA:** Test Engineering.
- **Business decision:** PM/Experiment owner.

Thực tế cần tên người/nhóm được **xác nhận đã nhận trách nhiệm**, không để mã vai trò trong ticket chính thức.

**10. Mitigation:** Gắn data-quality warning cho dashboard raw và yêu cầu PM **tạm hoãn kết luận rollout** dựa trên chỉ số đó; khi được xác minh có thể dùng canonical server metric thay thế theo đúng estimand.

**11. Reproduction:**
1. Tạo user test B trên staging với schema/version được nêu.
2. Gửi một contact request thành công và lưu request_id.
3. Mô phỏng ACK lost và retry của cùng logical request.
4. Thu raw client events, event_id/request_id và thời gian.
5. Đối chiếu server chỉ một accepted request.
6. Chạy query `COUNT(*)` và `COUNT(DISTINCT request_id)`.
7. Chạy control A/no-retry và trường hợp **hai request khác ID** từ cùng user.

**12. Acceptance criteria gợi ý:** (i) retry không tăng canonical request count, (ii) hai request khác ID từ cùng user không bị lọc nhầm, (iii) KPI canonical A/B khớp server và tập key sau backfill, (iv) dashboards/readouts được cập nhật và QA/impact owners xác nhận; thêm regression tests theo app/build và idempotency cho backfill.

**13. Severity:** Nếu chỉ staging không dùng để ra quyết định, mức ưu tiên có thể thấp hơn. Nếu KPI đang chi phối quyết định rollout ngay hôm nay và sai khác đủ lớn, cần ưu tiên cao, **giữ quyết định** và cập nhật stakeholders. Severity phải dựa trên rủi ro thực, phạm vi, tính khôi phục và quy trình tổ chức, không chỉ số hàng dư 12.

### Đáp án B — Business key trong fixture

**14.** Có **6 raw rows**, **6 unique event_id**, **3 unique request_id**, và:

\[
\boxed{6-3=3\text{ raw rows thừa}}.
\]

**15.** Event_id eX01–eX06 đều khác nhau nên `COUNT(DISTINCT event_id)` vẫn bằng **6**, không loại retry. Business request_ids mới là các đơn vị cần đếm.

**16.** Chỉ có **hai user** uX01 và uX02, nhưng ba request hợp lệ. `COUNT(DISTINCT user_id)=2` là một số dùng được cho **unique converted users**, không phải requests.

**17.** Không. Chưa biết **tất cả user đủ điều kiện** trong cohort; 2 unique converted users không có mẫu số ITT. Không gọi \(2/3\) là conversion rate.

**18.** Nếu request_id được dùng lại giữa tenants, có thể cần **(tenant_id, request_id)** là business key, hoặc một khóa toàn cục được hợp đồng dữ liệu xác nhận. Không dedup theo request_id đơn lẻ nếu semantics không bảo đảm uniqueness.

**19.** Thông thường đối với metric nghiệp vụ theo thời điểm xảy ra, dùng **`occurred_at`/server accepted time** đúng event contract, áp cửa sổ nửa mở và timezone đã chốt. Chỉ chốt cohort khi đủ **ingestion grace/watermark**; không tự tính lại theo `ingested_at` mà không đổi định nghĩa. Trường hợp analytics cố ý đo ingestion latency thì ingested_at có thể là outcome phù hợp, nhưng đó là metric khác.

### Đáp án C — Chốt tác động và trách nhiệm

**20.** Producer có thể đúng rằng **raw transport at-least-once cho phép nhiều delivery**. Nhưng không có nghĩa **KPI đếm business requests** được phép đếm mỗi delivery là request mới. Cần một canonical metric đúng grain. Tương tự không vì dashboard trông hợp lý mà coi raw delivery semantics là business semantics.

**21.** **Incident DRI** phải bảo đảm tình trạng và cảnh báo dữ liệu được truyền đạt. **Product Analytics** lượng hóa/giải thích sai lệch. **PM/Experiment owner** có thẩm quyền và trách nhiệm quyết định hold/rollout theo chính sách. Các vai trò phải phối hợp; không đẩy toàn bộ trách nhiệm quyết định xuống SDK owner.

**22.** Có thể đóng nếu canonical metric đã khớp source-of-truth theo key/horizon, các regression tests pass, không mất request hợp lệ, backfill/ảnh hưởng lịch sử được xử lý hoặc ghi residual risk, dashboards được thông báo/cập nhật, và owners ký xác nhận. Raw transport tiếp tục có duplicate delivery **có thể hợp lệ** nếu semantic contract bảo đảm idempotence và quality monitoring phù hợp.

**23. Mẫu thông báo ba câu:**

> “Chúng tôi đang điều tra sự khác biệt giữa raw client event `listing_contact_submitted` và số contact request hợp lệ trên server, tập trung ở nhánh B. Trong dữ liệu đối soát giả định, B có 104 raw events nhưng 92 accepted request IDs, nên chưa nên dùng raw event count để xác nhận B tăng chuyển đổi. Product Analytics và Data Engineering sẽ xác minh phạm vi, điều chỉnh readout theo canonical metric và cập nhật trạng thái qua issue có DRI.”

### Bài học từ bài tập

Một báo cáo lỗi đo lường tốt **không cần tự biết ngay root cause**, nhưng phải có:
- Bằng chứng chính xác về **expected/actual**.
- Một **reproduction fixture** độc lập, an toàn và có test âm.
- Tác động tới **đúng metric và đơn vị**, không chỉ số hàng.
- Phân biệt **confirmed symptom** với **hypothesis**.
- Owner có trách nhiệm, mitigation, acceptance và phương án sửa lịch sử.
- Ngôn ngữ giúp người ra quyết định biết **điều gì chưa đáng tin và phải làm gì ngay**.

## 23. Checklist cuối trước khi gửi hoặc đóng báo cáo lỗi đo lường

### Khi mở issue

- [ ] Tiêu đề có event/metric, triệu chứng và phạm vi, không chỉ “data bug”.
- [ ] Issue ID, status, detected_at và timezone được ghi.
- [ ] Có last known good / earliest observed bad hoặc ghi UNKNOWN.
- [ ] Có môi trường, build/SDK, schema_version và feature flag liên quan.
- [ ] Đã mô tả **business action**, expected event và actual event.
- [ ] Có metric contract cho KPI bị ảnh hưởng (tử số, mẫu số, grain, horizon).
- [ ] Phân biệt event delivery, business request và user conversion.
- [ ] Không suy từ `COUNT(*)` rằng mọi hàng là hành động nghiệp vụ độc lập.
- [ ] Có **source-of-truth** phù hợp cho hành động thành công.
- [ ] Có điều kiện tái hiện và bước thực hiện theo thứ tự.
- [ ] Có fixture nhỏ với ID giả, không đính kèm PII ngoài quyền.
- [ ] Có expected/actual output hoặc assertion kiểm tra rõ.
- [ ] Có test âm: hai request thật cùng user không bị xóa nhầm.
- [ ] Có kiểm tra retry, offline, ranh ngày và late arrivals nếu liên quan.
- [ ] Phân biệt confirmed symptom, suspected cause và root cause confirmed.
- [ ] Ghi chính xác query version, snapshot và thời điểm đối soát.

### Khi triage và phân công

- [ ] Đã thống kê raw rows, unique event IDs và unique business keys.
- [ ] Đã đối soát set keys thiếu/thừa, không chỉ so tổng.
- [ ] Đã phân tách client vs server, producer vs transform vs semantic layer.
- [ ] Đã xác định phạm vi theo arm, platform, cohort và time window.
- [ ] Có số liệu tác động trên KPI đúng đơn vị và mẫu số.
- [ ] Không dùng raw event count làm user conversion nếu contract không cho phép.
- [ ] Đã liệt kê downstream dashboards, A/B readouts, alerts và exports cần kiểm tra.
- [ ] Impact có trạng thái Confirmed/Suspected/Not affected/Pending.
- [ ] Severity có **lý do theo rủi ro quyết định**, không chỉ theo số lượng log sai.
- [ ] Có một DRI điều phối và owner cho producer, metric, impact, QA.
- [ ] Có người chịu trách nhiệm **bảo vệ quyết định kinh doanh** khi KPI chưa đáng tin.
- [ ] Owner đã nhận trách nhiệm; có backup/escalation và mốc cập nhật.
- [ ] Có mitigation như cảnh báo/hold readout nếu cần.
- [ ] Không thay quyết định rollout chỉ bằng một p-value từ nguồn bị lỗi.

### Khi sửa và phục hồi

- [ ] Fix xử lý đúng grain và idempotency key theo contract.
- [ ] Raw delivery logs và canonical semantic tables được phân biệt.
- [ ] Không dùng `DISTINCT user_id` để xóa request hợp lệ thứ hai.
- [ ] Không dựa vào `DISTINCT event_id` nếu retry tạo ID mới.
- [ ] Có test producer, collector, pipeline và dashboard theo phạm vi.
- [ ] Có kiểm tra failed submit không thành accepted request.
- [ ] Có kiểm tra retry không tạo thêm canonical requests.
- [ ] Có test data missing, identity và timezone/window nếu liên quan.
- [ ] Có plan snapshot, dry-run, rollback, idempotent backfill nếu sửa lịch sử.
- [ ] Đã đối soát KPI trước/sau với nguồn chuẩn theo cohort và arm.
- [ ] Có kiểm tra không làm sai các vùng/phiên bản không bị ảnh hưởng.
- [ ] Các xuất bản/đọc kết quả cũ đã được sửa hoặc đánh dấu giới hạn.
- [ ] Có regression/contract test và alert parity phù hợp ingestion grace.

### Khi đóng và học từ sự cố

- [ ] Acceptance criteria đã PASS bằng bằng chứng, không chỉ merge PR.
- [ ] DRI xác nhận đầy đủ owner sign-off theo trách nhiệm.
- [ ] Nếu root cause còn chưa biết, không ghi “đã xác nhận retry” tùy tiện.
- [ ] Backfill chưa đầy đủ phải ghi residual risk và phạm vi ảnh hưởng.
- [ ] Đã thông báo người dùng báo cáo và owner quyết định chịu tác động.
- [ ] Có RCA tách **trigger** và **control failure** với chứng cứ.
- [ ] Có phòng ngừa tái phát: contract, ownership, integration/parity tests.
- [ ] Không giữ dữ liệu nhạy cảm ngoài quyền/retention của nghiên cứu lỗi.
- [ ] Ticket có mốc fix/validation/closure và phiên bản dashboard sau sửa.
- [ ] Có đường **reopen** nếu phát hiện regression hoặc source mismatch mới.
- [ ] Người khác có thể tái lập số liệu và hiểu quyết định nào đã được bảo vệ.

**Ghi nhớ:** Một **báo cáo lỗi đo lường có giá trị** phải trả lời được sáu câu hỏi: *Sai ở đâu? Expected khác actual thế nào? Người khác tái hiện được không? Chỉ số và quyết định nào bị ảnh hưởng? Ai chịu trách nhiệm sửa và xác nhận? Khi nào đủ bằng chứng để đóng?* Trong DATA_ANALYTICS, dữ liệu đúng và có nguồn rõ ràng là tiền đề để mọi phân tích, A/B test, phân khúc và khuyến nghị tiếp theo đáng tin.
