# Phân tích funnel, cohort và cơ hội cải thiện giữ chân

Một sản phẩm có thể có hàng nghìn người bắt đầu hành trình, nhưng chỉ một phần nhỏ hoàn tất booking. Những người hoàn tất lần đầu cũng có thể không quay lại trong các tuần tiếp theo. Nếu chỉ nhìn tổng số booking hoặc conversion rate toàn kỳ, nhóm phân tích khó biết người dùng rời ở bước nào, cohort nào có trải nghiệm tốt hơn, và cơ hội cải thiện nằm ở activation, funnel hay retention.

Dự án này kết hợp ba góc nhìn:

- **Funnel analysis** cho biết người dùng đi qua các bước của hành trình đến đâu và rơi rụng ở bước nào.
- **Cohort analysis** nhóm người dùng theo một mốc bắt đầu chung, chẳng hạn tháng hoàn tất booking đầu tiên, để so sánh hành vi theo thời gian kể từ mốc đó.
- **Retention analysis** đo tỷ lệ người dùng quay lại thực hiện một hành vi có ý nghĩa trong các khoảng thời gian tiếp theo.

Ba góc nhìn bổ sung cho nhau. Funnel giúp tìm điểm ma sát trước khi người dùng đạt activation; cohort và retention cho biết sau khi đạt activation, nhóm nào quay lại và duy trì hoạt động tốt hơn. Tuy nhiên, một khác biệt giữa cohort hoặc channel chưa tự chứng minh nguyên nhân. Analyst cần kiểm tra mix, thời gian, seasonality, chất lượng tracking và thiết kế thử nghiệm trước khi khuyến nghị thay đổi.

Bài **“Phân tích funnel, cohort và cơ hội cải thiện giữ chân”** thuộc chương **Dự án thực hành** của học phần **DATA_ANALYTICS**. Học phần chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài hướng dẫn triển khai một dự án đầu-cuối: chuyển câu hỏi kinh doanh thành metric contract, chuẩn hóa event data, dựng funnel và cohort, đo retention, xác định cơ hội, thiết kế thử nghiệm và trình bày khuyến nghị có thể kiểm chứng.

**Toàn bộ tên bảng, tên event, số liệu, ngày tháng, channel, kết quả và quyết định trong dự án là dữ liệu hư cấu phục vụ học tập.** Đây không phải số liệu hay thông tin vận hành thực tế của Rental App. Các bảng minh họa dùng chung một case trừ khi ghi rõ là tình huống độc lập.

## 1. Mục tiêu dự án

Khi hoàn thành, người học có thể:

1. Chuyển câu hỏi “làm sao tăng retention?” thành các câu hỏi phân tích cụ thể.
2. Xác định population, grain, cohort anchor, event window và retention event.
3. Thiết kế metric contract cho funnel và retention.
4. Phân biệt user-level funnel, session-level funnel và booking-level funnel.
5. Xác định điều kiện thứ tự, thời gian và eligibility giữa các funnel steps.
6. Tính conversion giữa hai bước và end-to-end conversion.
7. Xác định drop-off theo số lượng và theo tỷ lệ, không chỉ nhìn một con số.
8. Xây cohort theo thời điểm activation và tính retention theo tuổi cohort.
9. Phân biệt classic retention, rolling retention và return-on-or-after.
10. Xử lý cohort chưa đủ thời gian quan sát (immature cohort).
11. Phân khúc retention theo acquisition channel và các chiều có ý nghĩa.
12. Phát hiện các vấn đề do mix shift và Simpson's paradox.
13. Viết SQL và Python để tạo bảng funnel/cohort có thể tái lập.
14. Kiểm tra duplicate events, timezone, late arrivals và identity stitching.
15. Ước lượng cơ hội cải thiện funnel và retention với giả định minh bạch.
16. Ưu tiên giả thuyết và thiết kế A/B test/rollout có guardrails.
17. Phân biệt quan sát, tương quan và tác động nhân quả.
18. Viết báo cáo, dashboard spec và kế hoạch hành động.
19. Đánh giá giới hạn, rủi ro và chất lượng của kết luận.
20. Hoàn thành bài tập và tự đối chiếu kết quả.

## 2. Câu hỏi kinh doanh và phạm vi dự án

### 2.1. Câu hỏi chính

> Trong hành trình từ người dùng mới đến booking đầu tiên, bước nào có mức rơi rụng đáng ưu tiên? Sau khi hoàn tất booking đầu tiên, cohort và acquisition channel nào có retention tốt hơn, và cơ hội cải thiện nào nên được kiểm định tiếp?

Câu hỏi này có hai phần:
- **Activation/funnel:** làm sao tăng tỷ lệ người dùng mới hoàn tất booking đầu tiên?
- **Post-activation retention:** làm sao tăng tỷ lệ người dùng quay lại tạo một booking start mới sau lần đầu?

Không nên gộp hai phần thành một metric duy nhất. Một thay đổi có thể tăng activation nhưng thu hút người dùng có ý định thấp hơn, khiến retention giảm. Ngược lại, một channel có retention cao có thể mang ít volume.

### 2.2. Phạm vi

Case chính sử dụng:
- Population: người dùng mới đủ điều kiện, có first eligible session trong giai đoạn 01/01/2026–31/03/2026.
- Funnel window: 7 ngày kể từ first eligible session.
- Funnel unit: một user; mỗi user được tính tối đa một lần trong từng stage.
- Activation event: user có booking đầu tiên được xác nhận và hoàn tất theo trạng thái hợp lệ trong cửa sổ 7 ngày.
- Cohort anchor: ngày user hoàn tất booking đầu tiên.
- Retention unit: user.
- Retention event: một `booking_started` mới sau activation, khác booking đầu tiên.
- Retention windows: W1 đến W4, mỗi window là 7 ngày liên tiếp sau ngày activation.
- Snapshot giả định: 31/05/2026; mọi cohort được dùng trong bảng W4 đã đủ thời gian quan sát.

### 2.3. Ngoài phạm vi

Dự án không tự động:
- Chứng minh một channel gây ra retention cao hơn.
- Đánh giá lifetime value đầy đủ hoặc lợi nhuận dài hạn.
- Dự báo chính xác doanh thu tương lai.
- Thay thế nghiên cứu định tính về lý do người dùng rời bỏ.
- Xác nhận một thay đổi sản phẩm hiệu quả nếu chưa có experiment hoặc causal design.

Những câu hỏi này có thể trở thành bước tiếp theo nếu dữ liệu và nguồn lực phù hợp.

## 3. Định nghĩa metric trước khi truy vấn

Funnel và retention rất nhạy với định nghĩa. Cùng một tên “conversion” có thể cho kết quả khác nhau nếu denominator, unit hoặc cửa sổ thời gian khác.

### 3.1. Funnel metric contract

| Thuộc tính | Định nghĩa trong case |
|---|---|
| Metric | New-user first-booking funnel |
| Population | New users có first eligible session trong 01/01–31/03/2026 |
| Grain | Một user |
| Entry event | `eligible_session_started` đầu tiên |
| Steps | Search → Listing viewed → Booking started → Booking confirmed → Booking completed |
| Order | Timestamp phải tăng theo thứ tự step |
| Window | 7×24 giờ từ entry event |
| Dedup | Mỗi user chỉ tính một lần mỗi step; lấy event hợp lệ sớm nhất |
| Denominator | Users đủ điều kiện vào funnel |
| Maturity | Chỉ đưa vào cohort có đủ 7 ngày quan sát |
| Timezone | Asia/Ho_Chi_Minh cho báo cáo; lưu timestamp chuẩn UTC ở nguồn |
| Exclusions | Internal/test accounts, bots, invalid traffic, duplicate identity theo rule được duyệt |
| Owner | Product Analytics / Data owner giả định |

### 3.2. Retention metric contract

| Thuộc tính | Định nghĩa trong case |
|---|---|
| Metric | Weekly repeat-booking-start retention |
| Cohort anchor | Ngày hoàn tất booking đầu tiên hợp lệ |
| Cohort grain | Một user |
| Return event | `booking_started` mới sau activation |
| Exclude | Booking đầu tiên dùng làm activation; event retry/duplicate; booking test/invalid |
| W1 | Ngày7 đến trước ngày14 sau activation |
| W2 | Ngày14 đến trước ngày21 |
| W3 | Ngày21 đến trước ngày28 |
| W4 | Ngày28 đến trước ngày35 |
| Numerator | Distinct cohort users có ít nhất một return event trong đúng window |
| Denominator | Tất cả users trong cohort đủ điều kiện và đã đủ maturity cho window |
| Reporting | Classic weekly retention theo từng window |
| Snapshot | 31/05/2026; chỉ công bố window đã trưởng thành |

### 3.3. Phân biệt các cách tính retention

- **Classic period retention:** user có ít nhất một return event trong chính khoảng Wn.
- **Rolling retention:** user đã quay lại vào hoặc sau mốc Wn; có thể tiếp tục được tính retained ở các mốc sau.
- **Return-on-or-after:** user quay lại vào bất kỳ lúc nào từ mốc đó trở đi.
- **Unbounded retention:** thường dùng để mô tả quay lại ít nhất một lần trong hoặc sau khoảng quan sát được định nghĩa.

Các cách đo không thể thay thế nhau. Trong case chính, dùng classic weekly retention: W2 không bao gồm event ở W1 nếu user không có event trong W2. Vì vậy retention có thể giảm từ W1 sang W2. Nếu muốn trả lời “đã từng quay lại tính đến tuần N”, cần một metric rolling riêng.

### 3.4. Activation và retention là hai outcome khác nhau

Activation là việc đạt hành vi cốt lõi đầu tiên. Retention là việc quay lại sau activation. Không tính chính event activation làm return event, nếu không W0 hoặc W1 có thể bị phồng do cùng một hành trình được dùng cho cả hai mục tiêu.

## 4. Dữ liệu và mô hình bảng

Một dự án tốt cần mô tả nguồn và grain của từng bảng trước khi viết query. Case chính dùng mô hình dữ liệu hư cấu sau.

### 4.1. Bảng `users`

Một hàng trên mỗi user canonical.

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| user_id | string | ID canonical sau identity resolution |
| created_at | timestamp | Thời điểm tạo account |
| acquisition_channel | string | Organic, Paid, Referral |
| country | string | Country code |
| is_internal | boolean | Tài khoản nội bộ/test |
| is_bot | boolean | Cờ traffic bot đã xác minh |

### 4.2. Bảng `events`

Một hàng trên mỗi event được ingest; có thể có duplicate delivery.

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| event_id | string | ID logical event theo contract |
| user_id | string | Canonical user ID |
| booking_id | string, nullable | Booking liên quan |
| event_name | string | Tên event |
| event_ts | timestamp | Event time UTC |
| ingested_at | timestamp | Thời điểm hệ thống nhận |
| source | string | Client/server source |
| schema_version | integer | Phiên bản schema |
| is_test | boolean | Event test |
| payload_valid | boolean | Event đạt validation |

### 4.3. Bảng `bookings`

Một hàng trên mỗi booking canonical, hoặc một bảng snapshot trạng thái đã xác định rõ.

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| booking_id | string | Booking ID |
| user_id | string | Chủ thể booking |
| created_at | timestamp | Thời điểm tạo |
| confirmed_at | timestamp, nullable | Thời điểm xác nhận |
| completed_at | timestamp, nullable | Thời điểm hoàn tất |
| booking_status | string | Trạng thái hiện tại hoặc trạng thái theo snapshot |
| is_test | boolean | Booking test |

Không join event và booking nếu chưa xác định cardinality. Một booking có thể có nhiều status events, payment attempts hoặc audit rows.

### 4.4. Data dictionary và event taxonomy

| Event | Điều kiện hợp lệ | Vai trò |
|---|---|---|
| `eligible_session_started` | Session hợp lệ, user mới, không internal/bot | Entry |
| `search_submitted` | Search có query hợp lệ | Funnel step1 |
| `listing_viewed` | Listing detail thực sự hiển thị | Funnel step2 |
| `booking_started` | Booking draft hợp lệ được tạo | Funnel step3 |
| `booking_confirmed` | Confirmation server-side hợp lệ | Funnel step4 |
| `booking_completed` | Booking đạt trạng thái completed theo contract | Funnel step5 |
| `booking_started` sau activation | Booking ID khác activation booking | Retention event |

Client click không nhất thiết đồng nghĩa hành vi hoàn tất. Với event quan trọng như confirmation/completion, ưu tiên server-side source of truth hoặc reconciliation với booking ledger.

## 5. Case dữ liệu funnel (hư cấu)

Giả sử analyst đã chuẩn hóa event data, loại internal/test/bot traffic, khử duplicate theo event contract và chỉ giữ users có đủ7 ngày theo dõi. Kết quả funnel trong giai đoạn01/01–31/03/2026:

| Stage | Users đạt stage | Conversion từ stage trước | Conversion từ entry | Drop-off từ stage trước |
|---|---:|---:|---:|---:|
| Eligible first session | 10.000 | — | 100,00% | — |
| Search submitted | 7.000 | 70,00% | 70,00% | 3.000 |
| Listing viewed | 5.600 | 80,00% | 56,00% | 1.400 |
| Booking started | 2.800 | 50,00% | 28,00% | 2.800 |
| Booking confirmed | 1.680 | 60,00% | 16,80% | 1.120 |
| Booking completed | 1.428 | 85,00% | 14,28% | 252 |

### 5.1. Cách đọc funnel

- End-to-end activation rate là \(1.428/10.000=14,28\%\).
- Listing viewed → booking started có conversion50%, tương ứng drop-off50%.
- Booking started → confirmed có conversion60%, drop-off40%.
- Booking confirmed → completed có conversion85%, drop-off15%.
- Bước listing → booking start có số users rơi rụng tuyệt đối lớn nhất (2.800), nhưng cần kiểm tra volume, trải nghiệm và khả năng tác động trước khi ưu tiên.

Drop-off count và drop-off rate trả lời hai câu hỏi khác nhau. Bước có số lượng rơi rụng lớn có thể đơn giản vì denominator lớn. Bước có drop-off rate cao có thể ảnh hưởng ít người hơn. Ưu tiên phải xét cả quy mô, mức độ có thể can thiệp, giá trị mỗi outcome, độ tin cậy dữ liệu và chi phí sửa.

### 5.2. Conversion giữa bước và conversion toàn funnel

Với stage \(k\):

\[
StepConversion_k=\frac{UsersReached_k}{UsersReached_{k-1}}
\]

\[
EndToEndConversion_k=\frac{UsersReached_k}{EligibleEntrants}
\]

Không gọi hai metric này bằng cùng một nhãn nếu dashboard không hiển thị denominator. Ví dụ85% ở completed là conversion từ confirmed sang completed; end-to-end conversion đến completed chỉ14,28%.

### 5.3. Funnel không phải lúc nào cũng là chuỗi tuyến tính

Người dùng có thể quay lại search, mở nhiều listings, tạo nhiều booking drafts hoặc bỏ rồi bắt đầu lại. Cần xác định:
- Funnel là strict sequence hay unordered step completion?
- Có cho phép quay lại bước trước?
- Có cho phép nhiều attempt trong window?
- Chỉ lấy first event hay first valid event sau bước trước?
- Một user có thể có nhiều journeys không?

Case này dùng **strict ordered user funnel**: mỗi user chỉ được tính một lần; timestamp của step sau phải lớn hơn timestamp của step trước; mỗi step phải xảy ra trong7 ngày từ entry. Một user có thể xem nhiều listing nhưng chỉ tính một lần ở stage listing.

## 6. Ước lượng cơ hội cải thiện từ funnel

Một funnel chỉ ra nơi cần điều tra, không tự nói thay đổi nào sẽ có hiệu quả. Hãy mô phỏng cơ hội theo giả định rõ ràng, rồi kiểm định bằng experiment.

### 6.1. Scenario: tăng listing-to-booking-start conversion

Giả sử:
- 5.600 users đã xem listing.
- Conversion hiện tại sang booking start là50%, tức2.800 users.
- Scenario mục tiêu là55%, tăng5 percentage points.
- Các bước downstream giữ nguyên conversion60% và85%.

Booking starts bổ sung theo scenario:

\[
5.600\times(55\%-50\%)=280
\]

Completed bookings bổ sung nếu downstream rates không đổi:

\[
280\times0,60\times0,85=142,8\approx143
\]

Đây là **scenario arithmetic**, không phải forecast hay causal estimate. Nó giả định:
- 280 users tăng thêm có cùng xác suất confirmed/completed như nhóm hiện tại.
- Không có cannibalization hoặc thay đổi traffic mix.
- Capacity và inventory đủ đáp ứng.
- Tracking và eligibility không đổi.
- Thay đổi không gây suy giảm guardrails.

### 6.2. So sánh với cơ hội ở bước confirmation

Nếu conversion booking-start → confirmed tăng từ60% lên65%, trên2.800 starts:

\[
2.800\times(65\%-60\%)=140
\]

Nếu completion downstream vẫn85%, số completed tăng thêm theo scenario là:

\[
140\times0,85=119
\]

Không thể so trực tiếp143 và119 như hai cơ hội độc lập chắc chắn. Các giả định và chi phí can thiệp khác nhau; hai thay đổi có thể tương tác hoặc cùng tác động lên một nhóm người dùng.

### 6.3. Ước lượng giá trị và rủi ro

Với mỗi cơ hội, lập range thay vì chỉ một point:
- Potential incremental completed bookings.
- Expected contribution margin sau variable costs.
- Engineering/operations/support cost.
- Risk to cancellation, failed payment, complaints và latency.
- Confidence in measurement và causal evidence.
- Time-to-learn và reversibility.

Không nhân conversion point estimate với toàn bộ traffic rồi gọi đó là doanh thu chắc chắn. Phải nêu population, time horizon, assumptions và uncertainty.

## 7. Xây funnel bằng SQL

Ví dụ dưới đây giả định bảng `events_clean` đã được chuẩn hóa:
- Một logical event duy nhất cho mỗi `event_id`.
- Chỉ event hợp lệ và không phải test/internal/bot.
- `event_ts` đã được chuẩn hóa về UTC.
- User identity đã được canonicalize.
- Các event timestamps đủ tin cậy để sắp thứ tự.

### 7.1. Lấy entry cohort

~~~sql
WITH entrants AS (
    SELECT
        user_id,
        MIN(event_ts) AS entry_ts
    FROM events_clean
    WHERE event_name = 'eligible_session_started'
      AND event_ts >= TIMESTAMP '2026-01-01 00:00:00'
      AND event_ts <  TIMESTAMP '2026-04-01 00:00:00'
    GROUP BY user_id
),
search_step AS (
    SELECT
        e.user_id,
        e.entry_ts,
        MIN(ev.event_ts) AS search_ts
    FROM entrants AS e
    LEFT JOIN events_clean AS ev
      ON ev.user_id = e.user_id
     AND ev.event_name = 'search_submitted'
     AND ev.event_ts > e.entry_ts
     AND ev.event_ts < e.entry_ts + INTERVAL '7' DAY
    GROUP BY e.user_id, e.entry_ts
),
listing_step AS (
    SELECT
        s.user_id,
        s.entry_ts,
        s.search_ts,
        MIN(ev.event_ts) AS listing_ts
    FROM search_step AS s
    LEFT JOIN events_clean AS ev
      ON ev.user_id = s.user_id
     AND ev.event_name = 'listing_viewed'
     AND s.search_ts IS NOT NULL
     AND ev.event_ts > s.search_ts
     AND ev.event_ts < s.entry_ts + INTERVAL '7' DAY
    GROUP BY s.user_id, s.entry_ts, s.search_ts
),
booking_step AS (
    SELECT
        l.user_id,
        l.entry_ts,
        l.search_ts,
        l.listing_ts,
        MIN(ev.event_ts) AS booking_start_ts
    FROM listing_step AS l
    LEFT JOIN events_clean AS ev
      ON ev.user_id = l.user_id
     AND ev.event_name = 'booking_started'
     AND l.listing_ts IS NOT NULL
     AND ev.event_ts > l.listing_ts
     AND ev.event_ts < l.entry_ts + INTERVAL '7' DAY
    GROUP BY
        l.user_id, l.entry_ts, l.search_ts, l.listing_ts
),
confirmed_step AS (
    SELECT
        b.*,
        MIN(ev.event_ts) AS confirmed_ts
    FROM booking_step AS b
    LEFT JOIN events_clean AS ev
      ON ev.user_id = b.user_id
     AND ev.event_name = 'booking_confirmed'
     AND b.booking_start_ts IS NOT NULL
     AND ev.event_ts > b.booking_start_ts
     AND ev.event_ts < b.entry_ts + INTERVAL '7' DAY
    GROUP BY
        b.user_id, b.entry_ts, b.search_ts,
        b.listing_ts, b.booking_start_ts
),
completed_step AS (
    SELECT
        c.*,
        MIN(ev.event_ts) AS completed_ts
    FROM confirmed_step AS c
    LEFT JOIN events_clean AS ev
      ON ev.user_id = c.user_id
     AND ev.event_name = 'booking_completed'
     AND c.confirmed_ts IS NOT NULL
     AND ev.event_ts > c.confirmed_ts
     AND ev.event_ts < c.entry_ts + INTERVAL '7' DAY
    GROUP BY
        c.user_id, c.entry_ts, c.search_ts,
        c.listing_ts, c.booking_start_ts, c.confirmed_ts
)
SELECT
    COUNT(*) AS eligible_users,
    COUNT(search_ts) AS searched_users,
    COUNT(listing_ts) AS listing_users,
    COUNT(booking_start_ts) AS booking_started_users,
    COUNT(confirmed_ts) AS confirmed_users,
    COUNT(completed_ts) AS completed_users
FROM completed_step;
~~~

Đây là SQL minh họa theo cú pháp gần ANSI; biểu thức interval và kiểu timestamp có thể cần chỉnh theo warehouse. Trong thực tế, nên gắn từng confirmation/completion với cùng booking_id của booking start đã chọn. Nếu chỉ join theo user_id, một booking khác của cùng user có thể bị dùng nhầm để hoàn tất journey. Bổ sung booking_id vào pipeline hoặc tạo bảng journey có khóa booking rõ ràng.

### 7.2. Tính step conversion từ kết quả stage

~~~sql
WITH stage_counts AS (
    SELECT 0 AS step_no, 'eligible' AS stage, COUNT(*) AS users
    FROM completed_step
    UNION ALL
    SELECT 1, 'search', COUNT(search_ts)
    FROM completed_step
    UNION ALL
    SELECT 2, 'listing', COUNT(listing_ts)
    FROM completed_step
    UNION ALL
    SELECT 3, 'booking_started', COUNT(booking_start_ts)
    FROM completed_step
    UNION ALL
    SELECT 4, 'confirmed', COUNT(confirmed_ts)
    FROM completed_step
    UNION ALL
    SELECT 5, 'completed', COUNT(completed_ts)
    FROM completed_step
),
rates AS (
    SELECT
        step_no,
        stage,
        users,
        LAG(users) OVER (ORDER BY step_no) AS previous_users,
        FIRST_VALUE(users) OVER (
            ORDER BY step_no
            ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
        ) AS entrants
    FROM stage_counts
)
SELECT
    step_no,
    stage,
    users,
    1.0 * users / NULLIF(previous_users, 0) AS step_conversion,
    1.0 * users / NULLIF(entrants, 0) AS end_to_end_conversion
FROM rates
ORDER BY step_no;
~~~

`COUNT(timestamp)` bỏ qua NULL, nên đếm số users đã đạt stage nếu mỗi user chỉ có một row trong bảng journey. Nếu CTE có nhiều rows/user, các counts sẽ bị phồng; kiểm tra grain trước khi tin kết quả.

### 7.3. Kiểm tra thứ tự và window

Sau khi tạo journey table, kiểm:
- Mọi timestamp stage sau phải lớn hơn timestamp stage trước.
- Mọi stage nằm trong7×24 giờ từ entry.
- User không được tính vào stage sau nếu thiếu stage trước trong strict funnel.
- Event source và schema version có coverage nhất quán.
- Các event trùng timestamp được xử lý theo rule rõ ràng.
- Entry cohort đủ maturity.

Nếu cần funnel không yêu cầu thứ tự, phải tạo metric khác và đặt tên khác. Không đổi logic strict funnel thành unordered giữa các kỳ mà vẫn giữ cùng metric ID.



## 8. Cohort và retention sau activation

Funnel kết thúc ở booking completed đầu tiên. Để hiểu người dùng có quay lại hay không, chuyển sang cohort analysis. Cohort chính được định nghĩa theo **tháng user hoàn tất booking đầu tiên**, không phải tháng account được tạo và không phải tháng event bất kỳ.

### 8.1. Cohort anchor

Với mỗi user:
1. Tìm booking đầu tiên có trạng thái completed hợp lệ.
2. Lưu `first_completed_at` và `first_booking_id`.
3. Gán user vào cohort month theo ngày activation đã chuyển sang timezone báo cáo.
4. Chỉ tính return event xảy ra sau activation.
5. Không tính lại booking activation như một lần quay lại.

Nếu chọn signup month làm cohort anchor, câu hỏi sẽ là retention từ lúc đăng ký. Nếu chọn first completed booking, câu hỏi là retention sau khi user đạt activation. Hai cohort trả lời hai câu hỏi khác nhau; phải đặt tên rõ.

### 8.2. Bảng cohort hư cấu

Snapshot được chốt ở31/05/2026; W4 đã đủ maturity cho toàn bộ cohort trong bảng.

| Cohort activation month | Activated users | W1 retained | W1 rate | W2 retained | W2 rate | W3 retained | W3 rate | W4 retained | W4 rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Jan 2026 | 400 | 168 | 42,0% | 120 | 30,0% | 100 | 25,0% | 88 | 22,0% |
| Feb 2026 | 480 | 216 | 45,0% | 158 | 32,9% | 125 | 26,0% | 110 | 22,9% |
| Mar 2026 | 548 | 274 | 50,0% | 192 | 35,0% | 143 | 26,1% | 120 | 21,9% |
| **Total** | **1.428** | **658** | **46,1%** | **470** | **32,9%** | **368** | **25,8%** | **318** | **22,3%** |

Tổng activated users1.428 khớp số booking completed trong funnel case. Retained counts là distinct users trong từng window; một user có thể xuất hiện ở W1, W2, W3 và W4 nếu có return event ở từng tuần.

### 8.3. Cách diễn giải cohort table

- W1 tăng từ42% ở Jan lên50% ở Mar: cohort mới hơn có tỷ lệ return trong tuần đầu cao hơn trong dữ liệu minh họa.
- W4 của Mar là21,9%, thấp hơn W4 Feb22,9%; cải thiện ở W1 không tự động đồng nghĩa retention dài hơn tốt hơn.
- W1→W4 giảm là bình thường trong classic period retention vì mỗi cột là một cửa sổ riêng.
- Cohort có size khác nhau; khi gộp, phải cộng numerator và denominator, không lấy trung bình không trọng số các tỷ lệ.

### 8.4. Tính retention theo từng tuần

Với cohort \(c\) và tuần \(w\):

\[
Retention_{c,w}
=
\frac{DistinctUsersWithReturnEvent_{c,w}}
{EligibleMatureUsers_c}
\]

Denominator là toàn bộ activated users trong cohort đã đủ thời gian quan sát window đó, kể cả người không quay lại. Không dùng chỉ những người còn active làm denominator; điều đó biến retention thành một tỷ lệ có điều kiện khác.

### 8.5. Không dùng dữ liệu chưa mature làm zero

Nếu snapshot mới chỉ cách activation10 ngày, W2, W3 và W4 chưa quan sát đủ. Không ghi retained=0 cho các tuần tương lai. Dùng NULL/NA hoặc status `immature`, đồng thời hiển thị maturity coverage. Zero nghĩa window đã quan sát đầy đủ nhưng không có return; missing/immature nghĩa chưa thể kết luận.

## 9. SQL tạo cohort retention

Ví dụ giả định:
- `bookings_clean` có một row/booking canonical, `completed_at` là thời điểm hoàn tất hợp lệ.
- `events_clean` đã deduplicate logical events.
- Return event là booking start với booking_id khác booking đầu tiên.
- Tất cả cohort được truy vấn đã mature đến W4 tại snapshot.
- Timestamp trong warehouse được so sánh nhất quán; chuyển timezone chỉ ở bước gán cohort/reporting.

### 9.1. Chọn first completed booking của mỗi user

~~~sql
WITH ranked_activations AS (
    SELECT
        user_id,
        booking_id,
        completed_at AS activation_ts,
        ROW_NUMBER() OVER (
            PARTITION BY user_id
            ORDER BY completed_at, booking_id
        ) AS rn
    FROM bookings_clean
    WHERE completed_at IS NOT NULL
      AND is_test = FALSE
),
cohort_users AS (
    SELECT
        a.user_id,
        a.booking_id AS activation_booking_id,
        a.activation_ts,
        DATE_TRUNC('month', a.activation_ts) AS cohort_month,
        u.acquisition_channel
    FROM ranked_activations AS a
    JOIN users AS u
      ON u.user_id = a.user_id
    WHERE a.rn = 1
      AND a.activation_ts >= TIMESTAMP '2026-01-01 00:00:00'
      AND a.activation_ts <  TIMESTAMP '2026-04-01 00:00:00'
      AND u.is_internal = FALSE
      AND u.is_bot = FALSE
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(*) AS cohort_users
    FROM cohort_users
    GROUP BY cohort_month
),
return_user_weeks AS (
    SELECT DISTINCT
        c.user_id,
        c.cohort_month,
        CAST(
            FLOOR(
                EXTRACT(EPOCH FROM (e.event_ts - c.activation_ts))
                / 604800
            ) AS INTEGER
        ) AS week_no
    FROM cohort_users AS c
    JOIN events_clean AS e
      ON e.user_id = c.user_id
     AND e.booking_id <> c.activation_booking_id
     AND e.event_name = 'booking_started'
     AND e.event_ts >= c.activation_ts + INTERVAL '7' DAY
     AND e.event_ts <  c.activation_ts + INTERVAL '35' DAY
),
weekly_counts AS (
    SELECT
        cohort_month,
        week_no,
        COUNT(*) AS retained_users
    FROM return_user_weeks
    WHERE week_no BETWEEN 1 AND 4
    GROUP BY cohort_month, week_no
)
SELECT
    s.cohort_month,
    s.cohort_users,
    w.week_no,
    COALESCE(w.retained_users, 0) AS retained_users,
    1.0 * COALESCE(w.retained_users, 0)
        / NULLIF(s.cohort_users, 0) AS retention_rate
FROM cohort_sizes AS s
CROSS JOIN (
    SELECT 1 AS week_no
    UNION ALL SELECT 2
    UNION ALL SELECT 3
    UNION ALL SELECT 4
) AS weeks
LEFT JOIN weekly_counts AS w
  ON w.cohort_month = s.cohort_month
 AND w.week_no = weeks.week_no
ORDER BY s.cohort_month, weeks.week_no;
~~~

`EXTRACT(EPOCH...)` và `DATE_TRUNC` có thể khác giữa warehouse. Có thể thay bằng `DATEDIFF` hoặc hàm date diff tương ứng, nhưng phải giữ đúng boundary: W1 từ ngày7 đến trước ngày14, W4 từ ngày28 đến trước ngày35. Nếu `activation_ts` lưu UTC nhưng cohort month theo Asia/Ho_Chi_Minh, hãy chuyển timezone trong biểu thức gán `cohort_month` bằng hàm warehouse tương ứng; không dùng timestamp UTC trực tiếp rồi gọi đó là tháng địa phương. Trong query sản xuất, lọc maturity theo snapshot cho từng window trước khi gán zero; case này giả định mọi cohort đều mature.

### 9.2. Lưu ý về tuần và timezone

Cách chia W1 theo số giây từ activation là rolling 7-day windows kể từ timestamp activation. Nếu business muốn calendar-week retention (tuần lịch), phải định nghĩa tuần bắt đầu ngày nào, timezone nào và xử lý activation giữa tuần ra sao. Không trộn rolling week với calendar week trong cùng trend.

### 9.3. Cohort theo channel

Có thể thêm `acquisition_channel` vào cohort grain để xem composition và retention. Nhưng khi thêm dimension, kiểm:
- Channel có được gán theo first-touch hay last-touch?
- Channel có thể null hoặc thay đổi sau activation không?
- Attribution window có thống nhất không?
- Một user có đúng một channel trong cohort không?

Channel là dimension mô tả acquisition, không phải bằng chứng tự thân rằng channel gây ra retention.

## 10. Phân tích cohort theo acquisition channel

Bảng hư cấu dưới đây chia1.428 activated users theo channel được gán tại thời điểm acquisition. W4 retention là classic weekly retention, cùng definition và maturity với bảng cohort chính.

| Acquisition channel | Activated users | Share of activated users | W4 retained users | W4 retention |
|---|---:|---:|---:|---:|
| Organic | 700 | 49,0% | 175 | 25,0% |
| Paid | 500 | 35,0% | 90 | 18,0% |
| Referral | 228 | 16,0% | 53 | 23,2% |
| **Total** | **1.428** | **100,0%** | **318** | **22,3%** |

### 10.1. Cách đọc channel table

- Paid chiếm35% activated users nhưng có W4 retention18%, thấp hơn Organic25%.
- Organic có volume lớn nhất và W4 rate cao nhất trong ví dụ.
- Referral có sample nhỏ hơn; rate23,2% có uncertainty lớn hơn so với nhóm có nhiều users.
- Tổng W4 retained318 khớp cohort table.

Đây là khác biệt mô tả. Paid users có thể khác về campaign, geography, device, intent, promotion exposure hoặc thời điểm acquisition. Không thể kết luận paid acquisition gây retention thấp chỉ từ bảng này.

### 10.2. Phân biệt mix và performance

Luôn xem đồng thời:
- **Volume:** số activated users theo channel.
- **Rate:** retention trong từng channel.
- **Composition:** tỷ trọng mỗi channel trong toàn cohort.
- **Uncertainty:** khoảng tin cậy hoặc range phù hợp với sample.
- **Quality:** eligibility, event completeness và attribution.

Một channel có rate cao nhưng volume nhỏ có thể đóng góp ít retained users. Một channel có volume lớn nhưng rate thấp có thể là nơi đáng nghiên cứu, nhưng cần hiểu nguyên nhân trước khi cắt ngân sách.

### 10.3. Simpson's paradox và mix shift

Tổng retention có thể thay đổi vì channel mix thay đổi dù retention trong từng channel ổn định. Ví dụ, nếu tháng sau có tỷ trọng Organic cao hơn, overall retention có thể tăng mà không có channel nào cải thiện. Ngược lại, một channel có rate tốt hơn nhưng tỷ trọng giảm có thể làm overall rate giảm.

Cách kiểm:
1. So sánh rate trong từng segment qua thời gian.
2. So sánh tỷ trọng population theo segment.
3. Tính overall rate bằng tổng numerator/tổng denominator.
4. Nếu cần so sánh công bằng, standardize về cùng segment mix đã định trước.
5. Không diễn giải adjusted comparison thành causal effect nếu design không nhận diện nhân quả.

## 11. Tính funnel và cohort bằng Python

Các đoạn code dùng pandas và matplotlib. Input là các bảng aggregate synthetic ở bài, không phải raw personal data. Trong dự án thực, chỉ tải những cột cần thiết từ nguồn được phép và giữ lineage của snapshot/query.

### 11.1. Tạo bảng funnel và kiểm tra tỷ lệ

~~~python
import pandas as pd

funnel = pd.DataFrame(
    {
        "stage": [
            "Eligible",
            "Search",
            "Listing",
            "Booking started",
            "Confirmed",
            "Completed",
        ],
        "users": [10000, 7000, 5600, 2800, 1680, 1428],
    }
)

funnel["previous_users"] = funnel["users"].shift(1)
funnel["step_conversion"] = (
    funnel["users"] / funnel["previous_users"]
)
funnel.loc[0, "step_conversion"] = 1.0

funnel["end_to_end_conversion"] = (
    funnel["users"] / funnel.loc[0, "users"]
)
funnel["dropoff_users"] = (
    funnel["previous_users"] - funnel["users"]
)

print(funnel)
~~~

### 11.2. Kiểm tra invariants của funnel

~~~python
assert funnel["users"].is_monotonic_decreasing
assert funnel["users"].iloc[0] == 10000
assert funnel["users"].iloc[-1] == 1428
assert funnel["users"].between(0, 10000).all()
assert funnel["step_conversion"].dropna().between(0, 1).all()
assert funnel["end_to_end_conversion"].between(0, 1).all()
assert funnel["dropoff_users"].iloc[1:].ge(0).all()
~~~

Các assertions này chỉ kiểm tính nhất quán của bảng aggregate. Chúng không chứng minh event data đúng hoặc journey đã được ghép đúng user/booking.

### 11.3. Vẽ funnel conversion

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 5))
ax.barh(funnel["stage"], funnel["users"])
ax.invert_yaxis()
ax.set_xlabel("Distinct eligible users")
ax.set_title("New-user first-booking funnel")
for y, value in enumerate(funnel["users"]):
    ax.text(value, y, f" {value:,}", va="center")
fig.tight_layout()
~~~

Nếu muốn biểu diễn conversion rate, dùng chart riêng với đơn vị phần trăm. Không dùng cùng trục để trộn counts và rates. Caption cần ghi funnel grain, window, entry population và as-of date.

### 11.4. Tạo cohort table trong pandas

~~~python
cohort = pd.DataFrame(
    {
        "cohort_month": ["2026-01", "2026-02", "2026-03"],
        "cohort_users": [400, 480, 548],
        "W1": [168, 216, 274],
        "W2": [120, 158, 192],
        "W3": [100, 125, 143],
        "W4": [88, 110, 120],
    }
)

for week in ["W1", "W2", "W3", "W4"]:
    cohort[f"{week}_rate"] = (
        cohort[week] / cohort["cohort_users"]
    )

print(cohort)
~~~

### 11.5. Kiểm tra cohort totals và retention

~~~python
assert cohort["cohort_users"].sum() == 1428
assert cohort[["W1", "W2", "W3", "W4"]].sum().tolist() == [
    658, 470, 368, 318
]

for week in ["W1", "W2", "W3", "W4"]:
    assert cohort[week].between(0, cohort["cohort_users"]).all()
    assert cohort[f"{week}_rate"].between(0, 1).all()

overall = {
    week: cohort[week].sum() / cohort["cohort_users"].sum()
    for week in ["W1", "W2", "W3", "W4"]
}
print(overall)
~~~

Khi gộp cohort, phép tính trên là weighted retention theo số users. Không dùng `cohort[f"{week}_rate"].mean()` nếu mục tiêu là overall user-level retention.

### 11.6. Chuyển dữ liệu thành heatmap

~~~python
import matplotlib.pyplot as plt

rate_columns = ["W1_rate", "W2_rate", "W3_rate", "W4_rate"]
matrix = cohort.set_index("cohort_month")[rate_columns].to_numpy()

fig, ax = plt.subplots(figsize=(8, 3.5))
image = ax.imshow(matrix, aspect="auto", vmin=0, vmax=1)
ax.set_xticks(range(4), ["W1", "W2", "W3", "W4"])
ax.set_yticks(
    range(len(cohort)),
    cohort["cohort_month"],
)
ax.set_title("Weekly repeat-booking-start retention")
for row in range(matrix.shape[0]):
    for col in range(matrix.shape[1]):
        ax.text(
            col,
            row,
            f"{matrix[row, col]:.1%}",
            ha="center",
            va="center",
        )
fig.colorbar(image, ax=ax, label="Retention rate")
fig.tight_layout()
~~~

Heatmap cần color scale nhất quán giữa các kỳ; không tự scale từng hàng nếu muốn so sánh mức retention giữa cohort. Hiển thị cohort size bên cạnh hoặc trong label để người đọc không nhầm rate của cohort nhỏ với estimate có precision tương đương cohort lớn.

## 12. Kiểm soát chất lượng dữ liệu và reconciliation

Funnel và retention thường dựa trên event stream. Nếu event bị thiếu, lặp hoặc gắn sai user, kết quả có thể trông hợp lý nhưng sai. Kiểm tra chất lượng trước khi giải thích business.

### 12.1. Event uniqueness và deduplication

- Kiểm tra `event_id` có unique sau canonicalization.
- Nếu event_id lặp, phân biệt retry cùng logical event với event hợp lệ có payload khác.
- Không deduplicate theo `user_id + event_name` vì một user có thể thực hiện cùng hành vi nhiều lần.
- Nếu thiếu event_id, cần composite key được owner phê duyệt; không tự chọn hash tùy tiện.
- Giữ raw layer và lưu số rows bị loại, rule, batch ID và conflict count.

### 12.2. Identity resolution

Một user có thể có anonymous ID trước khi đăng nhập và canonical user ID sau đó. Nếu mapping thay đổi:
- Một người có thể bị đếm thành hai users.
- Hai người có thể bị gộp nhầm thành một user.
- Funnel entry có thể tách khỏi booking event.
- Retention có thể bị tính sai cohort anchor.

Dùng identity map đã được version hóa và ghi rõ cách xử lý historical backfill. Không merge identity chỉ vì cùng device/IP nếu không có policy hợp lệ.

### 12.3. Timestamp, timezone và late-arriving events

- Lưu event timestamp chuẩn UTC.
- Chuyển timezone ở bước cohort/reporting, không cộng trừ offset thủ công ở nhiều query.
- Phân biệt event time với ingestion time.
- Chờ source watermark hoặc late-arrival buffer trước khi đóng cohort.
- Đánh dấu snapshot/as-of và dữ liệu chưa hoàn chỉnh.
- Xử lý clock skew và event timestamps nằm ngoài giới hạn hợp lý.

Nếu booking completed được ingest trễ, một cohort có thể trông như conversion thấp ở lần chạy đầu rồi tăng sau backfill. Trend phải được tính trên snapshot đã chốt hoặc có policy restatement.

### 12.4. Kiểm tra funnel invariants

Với strict funnel lồng nhau:
- Số users ở stage sau không được lớn hơn stage trước.
- Conversion giữa bước nằm trong[0,1].
- End-to-end conversion không tăng khi đi sâu hơn.
- Mọi timestamp stage sau phải lớn hơn timestamp stage trước.
- Mọi stage nằm trong window.
- Mỗi user có một row trong user journey table.

Nếu stage count tăng trở lại, có thể query đang dùng denominator/population khác, join fanout, hoặc funnel không thực sự strict. Dừng diễn giải và sửa logic trước.

### 12.5. Kiểm tra cohort invariants

- Cohort size bằng số distinct users có activation hợp lệ.
- Mỗi user chỉ thuộc một cohort theo anchor đã định.
- Retained users không vượt cohort users đã mature.
- Một user chỉ được tính một lần trong mỗi week.
- W1–W4 có boundary không chồng lấn.
- Cohort immature không bị gán zero.
- Tổng W4 retained theo channel phải khớp tổng W4 retained của cohort nếu channel partition đầy đủ và mutually exclusive.

### 12.6. Reconciliation với nguồn nghiệp vụ

So sánh:
- Số booking completed trong event mart với booking ledger.
- Số users activated với distinct users trong bảng canonical bookings.
- Số return booking starts với booking creation source.
- Funnel stage counts trước và sau dedup.
- Counts theo source/schema version và theo ngày.

Chênh lệch không nhất thiết là lỗi nếu semantics khác, nhưng phải giải thích được. Không ép hai hệ thống khớp bằng cách xóa rows không hiểu.

## 13. Phân tích bất định và so sánh cohort

Retention là tỷ lệ trên sample. Một cohort nhỏ có thể dao động mạnh chỉ vì vài users. Báo rate cùng numerator/denominator và uncertainty.

### 13.1. Wilson interval cho retention rate

Với \(x\) retained users trên \(n\) eligible users, Wilson interval là một lựa chọn tốt hơn Wald interval đơn giản, nhất là khi tỷ lệ gần0 hoặc1:

\[
Center =
\frac{\hat p+\frac{z^2}{2n}}
{1+\frac{z^2}{n}}
\]

\[
HalfWidth =
\frac{z}{1+\frac{z^2}{n}}
\sqrt{
\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}
}
\]

Trong đó \(\hat p=x/n\), \(z\) là quantile chuẩn. Đây là interval binomial; nếu user observations phụ thuộc theo household/region hoặc sampling có weights, cần method phản ánh design.

### 13.2. Không so sánh chỉ bằng việc hai CI riêng có overlap

Nếu so retention của hai cohort, hãy ước lượng difference trực tiếp và tính interval/test cho contrast. Overlap của CI riêng không phải phép kiểm chính thức. Nếu cohort khác nhau về calendar time, acquisition mix, promotion hoặc eligibility, difference cũng chưa phải causal effect.

### 13.3. Sample size và precision

Cùng một rate, denominator lớn hơn thường tạo interval hẹp hơn. Vì vậy:
- Referral có228 users và Organic có700 users; không nên xem rate23,2% và25,0% là precision ngang nhau.
- Chỉ một vài retained users thay đổi có thể làm rate nhóm nhỏ biến động đáng kể.
- Báo số users và interval, tránh xếp hạng channel chỉ theo rate point estimate.

### 13.4. Survival analysis khi follow-up không đồng đều

Nếu người dùng có thời gian quan sát khác nhau hoặc câu hỏi là “bao lâu đến lần booking tiếp theo”, period retention đơn giản có thể gây censoring bias. Cân nhắc Kaplan–Meier hoặc time-to-event methods, xác định event/censoring và assumptions. Không coi người chưa đủ follow-up là churned.

## 14. Từ insight đến giả thuyết có thể kiểm định

Insight mô tả điều xảy ra; hypothesis nêu cơ chế có thể kiểm tra và dự đoán thay đổi quan sát được.

### 14.1. Hypothesis cho funnel

| Quan sát | Giả thuyết cần kiểm tra | Dữ liệu bổ sung |
|---|---|---|
| Listing → booking start conversion50% | Người dùng chưa hiểu tổng giá/fees hoặc availability | Listing view, price breakdown view, availability result, exit survey |
| Booking start → confirmed conversion60% | Payment/confirmation flow tạo ma sát | Payment attempts, failure reason, latency, retry |
| Confirmed → completed conversion85% | Một phần booking bị hủy hoặc không hoàn tất | Cancellation reason, time-to-complete, inventory status |

Không suy nguyên nhân chỉ từ funnel drop-off. Cần event diagnostics, support themes, usability research hoặc experiment.

### 14.2. Hypothesis cho retention

| Quan sát | Giả thuyết cần kiểm tra | Cách kiểm |
|---|---|---|
| Paid W4 retention18%, Organic25% | Paid traffic có intent/mix khác | So sánh campaign, geography, device, promotion và user intent |
| Mar W1 tăng50% nhưng W4 là21,9% | Activation cải thiện nhưng repeat value chưa tăng | Theo dõi W1–W4, cancellation, repeat booking quality |
| W4 thấp hơn W1 nhiều | Nhu cầu có thể không lặp hàng tuần | Nghiên cứu natural usage cadence và retention horizon phù hợp |

Không áp đặt retention hàng tuần nếu sản phẩm có chu kỳ sử dụng dài hơn. Chọn daily/weekly/monthly cadence theo hành vi cốt lõi và business model.

### 14.3. Hypothesis register

Mỗi hypothesis nên ghi:
- Problem/observation.
- Proposed mechanism.
- Target population/segment.
- Intervention có thể thay đổi.
- Primary metric và expected direction.
- Guardrails.
- Evidence hiện có và uncertainty.
- Test design, owner, timeline.
- Điều kiện bác bỏ hypothesis.

Một hypothesis tốt có thể bị bác bỏ. “Cần làm UX tốt hơn” quá rộng; “hiển thị tổng chi phí trước khi user bắt đầu booking sẽ tăng listing-to-booking-start conversion mà không làm tăng cancellation” là câu hỏi có thể kiểm định.

## 15. Ưu tiên cơ hội cải thiện

Không chọn cơ hội chỉ vì có drop-off lớn nhất hoặc channel có retention thấp nhất. Dùng khung ưu tiên có tiêu chí minh bạch.

### 15.1. Bảng cơ hội ban đầu

| Cơ hội | Reach/volume | Potential signal | Confidence hiện tại | Effort/risk | Bước tiếp |
|---|---:|---|---|---|---|
| Listing → booking start | 5.600 users | 50% step conversion | Medium-low | Medium | Research pricing/availability friction |
| Booking start → confirmed | 2.800 users | 40% drop-off | Medium-low | Medium-high | Inspect payment failures |
| Paid W4 retention | 500 activated users | 18% vs25% Organic | Low | Medium | Adjust for mix; interview users |
| Referral W4 retention | 228 activated users | 23,2% | Low | Low | Collect more data before ranking |

Confidence ở đây mô tả chất lượng bằng chứng, không phải xác suất hypothesis đúng.

### 15.2. ICE hoặc RICE chỉ là công cụ hỗ trợ

Có thể chấm Impact, Confidence, Effort hoặc Reach, Impact, Confidence, Effort. Nhưng:
- Định nghĩa thang điểm trước khi chấm.
- Không biến score chủ quan thành kết quả thống kê.
- Ghi lý do và nguồn evidence.
- Tách potential impact khỏi confidence.
- Không bỏ qua safety, compliance, user trust hoặc operational risk.

### 15.3. Tính potential reach một cách minh bạch

Với listing stage:
- 5.600 users đã xem listing.
- Scenario tăng conversion từ50% lên55% tạo280 booking starts.
- Nếu downstream rates giữ nguyên60% và85%, scenario tương ứng khoảng143 completed bookings.

Con số này giúp so sánh quy mô cơ hội, nhưng không chứng minh có thể đạt được5pp uplift. Cần nghiên cứu nguyên nhân, thiết kế experiment và ước lượng uncertainty.

## 16. Thiết kế thử nghiệm cải thiện funnel/retention

Nếu hypothesis đủ cụ thể và có thể thay đổi sản phẩm, thiết kế thử nghiệm để ước lượng tác động.

### 16.1. Ví dụ A/B cho listing friction

- **Population:** eligible new users đạt listing viewed.
- **Randomization unit:** user, không phải event hoặc session nếu một user có nhiều sessions.
- **Control:** listing flow hiện tại.
- **Treatment:** hiển thị tổng chi phí/availability rõ trước CTA booking.
- **Primary metric:** booking starts trên eligible users được assign trong window định trước.
- **Secondary:** confirmed/completed booking trong7 ngày.
- **Guardrails:** cancellation, refund, complaints, failed payment, latency, inventory mismatch.
- **Analysis:** intention-to-treat theo assignment.
- **Duration:** đủ sample và đủ maturity cho primary outcome; không dừng khi p-value vừa thuận lợi.

Nếu treatment chỉ thay đổi ở listing, hãy kiểm tra exposure fidelity. Users assigned treatment nhưng không thực sự thấy treatment vẫn được giữ trong ITT; có thể báo thêm exposure diagnostics, nhưng không thay ITT bằng per-protocol sau khi xem kết quả.

### 16.2. Ví dụ A/B cho retention

- **Population:** users hoàn tất booking đầu tiên.
- **Randomization unit:** user tại thời điểm activation.
- **Treatment:** trải nghiệm hậu booking, ví dụ lưu lựa chọn hoặc nhắc lại phù hợp theo nhu cầu.
- **Primary metric:** W4 repeat-booking-start retention, nếu business cadence phù hợp.
- **Secondary:** W1–W3 retention, repeat completed booking, time-to-next-booking.
- **Guardrails:** unsubscribe/notification opt-out, complaints, cancellations, spam reports.
- **Maturity:** cần ít nhất35 ngày sau activation cho W4, cộng buffer late-arriving data.

Không tối ưu notification click nếu mục tiêu là repeat booking. Click có thể tăng mà hành vi cốt lõi không tăng.

### 16.3. Cỡ mẫu và MDE

Tính sample size dựa trên:
- Baseline conversion/retention.
- Minimum effect có ý nghĩa thực tiễn.
- Alpha và power.
- Allocation ratio.
- Randomization unit và clustering.
- Attrition, missing outcomes và follow-up window.
- Multiple primary metrics nếu có.

Nếu MDE lớn hơn business threshold, thử nghiệm có thể không đủ nhạy để trả lời câu hỏi. Không diễn giải non-significant result là no effect.

### 16.4. Khi chưa thể chạy A/B test

Có thể dùng staged rollout, holdout, quasi-experiment hoặc interrupted time series khi có lý do. Nêu rõ assumptions và threats to validity. Before/after đơn giản không loại được seasonality, campaign, mix shift hay thay đổi tracking.

## 17. Dashboard và báo cáo kết quả

Dashboard cần giúp stakeholder chuyển từ “điều gì xảy ra?” sang “cần điều tra hoặc quyết định gì?”. Không nhồi mọi metric vào một màn hình.

### 17.1. Trang funnel overview

Nên có:
- Entry population, time window, as-of date và maturity coverage.
- Counts từng stage.
- Step conversion và end-to-end conversion.
- Absolute drop-off count và drop-off rate.
- Trend theo ngày/tuần với definition cố định.
- Breakdown theo channel/device/region khi sample đủ.
- Data quality indicators và event coverage.

Không chỉ hiển thị một funnel shape; cần bảng counts/rates để người dùng đọc chính xác.

### 17.2. Trang cohort retention

Nên có:
- Cohort anchor và retention event.
- Cohort size.
- Retention W1–W4 (hoặc cadence phù hợp).
- Heatmap dùng chung color scale.
- Numerator/denominator hoặc tooltip rõ.
- Maturity status cho từng cohort/window.
- Segment breakdown có giới hạn sample.
- Trend theo cohort month và snapshot version.

### 17.3. Trang cơ hội và experiment

Nên có:
- Hypothesis, target segment và mechanism.
- Reach/volume và potential scenario.
- Confidence/uncertainty và evidence quality.
- Experiment status, assignment, sample size và maturity.
- Primary metric, guardrails và effect estimate.
- CI, p-value (nếu phù hợp) và business threshold.
- Decision, owner, next action và review date.

### 17.4. Caption và metric glossary

Mỗi chart cần caption ghi:
- Population, grain và time window.
- Denominator và numerator.
- Cohort anchor/retention definition nếu liên quan.
- Timezone và as-of/snapshot.
- Cách xử lý immature cohort, missing và dedup.
- Giới hạn causal interpretation.

Metric glossary nên lưu metric ID/version, owner, SQL/model reference và effective date. Khi definition thay đổi, version mới và annotate trend break.

## 18. Kế hoạch triển khai dự án

Một kế hoạch thực tế chia thành các workstream với deliverables và acceptance criteria.

| Giai đoạn | Công việc | Deliverable | Điều kiện hoàn thành |
|---|---|---|---|
| 1. Discovery | Chốt business question, stakeholder và decision | Project brief | Câu hỏi và quyết định đích rõ |
| 2. Metric design | Chốt funnel, activation, retention contract | Metric specification | Grain, numerator, denominator, window được duyệt |
| 3. Data audit | Kiểm schema, identity, dedup, timestamps | Data quality report | Reconciliation và maturity đạt |
| 4. Build | Dựng journey/cohort tables | SQL models | Grain và invariants pass |
| 5. Analyze | Funnel, retention, segment, uncertainty | Analysis notebook/report | Kết quả tái lập, limitations rõ |
| 6. Prioritize | Xây hypothesis register và opportunity sizing | Prioritized backlog | Có owner, evidence và next step |
| 7. Validate | Research/experiment design | Experiment plan | Primary metric, guardrails, MDE, stopping rule |
| 8. Communicate | Dashboard, memo và review | Decision package | Stakeholder hiểu evidence và trade-offs |

### 18.1. Project brief mẫu

**Business question:** Tìm điểm rơi rụng đáng ưu tiên trong first-booking funnel và xác định cohort nào có retention thấp.

**Population:** New users có first eligible session trong Q1/2026.

**Primary outcomes:** First booking completed within7 days; W4 repeat-booking-start retention after activation.

**Scope:** User-level strict funnel, monthly activation cohorts, acquisition-channel segmentation.

**Decision:** Chọn tối đa hai hypothesis để nghiên cứu/experiment tiếp theo.

**Constraints:** Không thay metric definition giữa kỳ; không kết luận causal từ cohort comparison; chỉ dùng event và user data được phép.

### 18.2. Deliverable package

1. Metric contract và event taxonomy.
2. Source-to-metric lineage.
3. Data quality/reconciliation report.
4. Funnel journey table ở user grain.
5. Cohort retention table ở user × cohort × week grain.
6. SQL models và Python analysis notebook.
7. Dashboard specification và metric glossary.
8. Opportunity sizing với assumptions/range.
9. Hypothesis register và experiment plan.
10. Executive summary với decision, owner và next review.

## 19. Rủi ro và giới hạn khi diễn giải

### 19.1. Selection bias

Retention cohorts chỉ gồm users đã hoàn tất booking đầu tiên. Họ khác với tất cả signups. Không dùng retention trong activated users để khẳng định retention của toàn bộ người đăng ký.

### 19.2. Survivorship bias

Nếu chỉ phân tích users còn hoạt động hoặc có event gần đây, người đã rời đi bị loại khỏi denominator. Retention sẽ bị phồng. Denominator phải giữ tất cả users đủ điều kiện trong cohort đã mature.

### 19.3. Calendar time và seasonality

Cohort Jan, Feb, Mar trải qua holidays, campaign, supply và seasonality khác nhau. So sánh theo cohort age giúp căn chỉnh thời gian kể từ activation, nhưng không tự loại calendar-time confounding.

### 19.4. Acquisition mix và attribution

Channel labels phụ thuộc attribution rule. First-touch, last-touch và paid assist có thể tạo kết quả khác. Chọn rule trước và không thay đổi giữa cohort mà không version metric.

### 19.5. Right censoring và delayed outcomes

Cohort mới chưa đủ follow-up; booking completion hoặc return event có thể đến trễ. Dùng maturity cutoff và watermark. Không gán zero cho chưa quan sát.

### 19.6. Repeated users và event duplication

Một user có thể tạo nhiều sessions/bookings/events. Chọn đúng unit và dedup theo logical event; không count raw rows như users.

### 19.7. Causal overclaim

Cohort/channel comparison mô tả khác biệt, không tự chứng minh can thiệp gây retention. Để nói về tác động, cần randomized experiment hoặc causal design với assumptions có thể kiểm tra.

### 19.8. Retention không phải toàn bộ giá trị sản phẩm

Một user quay lại nhiều lần nhưng hủy booking, tạo support burden hoặc có contribution margin thấp chưa chắc là user value cao. Cân nhắc repeat completed booking, cancellation, quality, contribution margin và trust guardrails.

## 20. Case tổng hợp và khuyến nghị mẫu

### 20.1. Những gì dữ liệu hư cấu cho thấy

- 10.000 eligible new users đi vào funnel.
- 1.428 users hoàn tất booking đầu tiên trong7 ngày, activation14,28%.
- Listing viewed → booking started có conversion50% và drop-off2.800 users.
- Cohort W4 retention tổng là318/1.428=22,3%.
- W4 theo channel: Organic25,0%, Paid18,0%, Referral23,2%.
- Paid có volume500 users; khoảng cách với Organic là7pp theo point estimate.

### 20.2. Những gì chưa thể kết luận

- Không thể kết luận listing friction là nguyên nhân duy nhất của drop-off.
- Không thể kết luận paid channel gây retention thấp.
- Không thể kết luận nâng conversion listing→booking start5pp là khả thi.
- Không thể khẳng định scenario143 completed bookings sẽ xảy ra.
- Không thể đánh giá LTV/profit nếu thiếu margin, cancellations và long-term behavior.

### 20.3. Khuyến nghị bước tiếp theo

1. Kiểm tra funnel instrumentation và đối soát booking starts/confirmed/completed.
2. Phỏng vấn/usability test users đã xem listing nhưng không bắt đầu booking để tìm friction cụ thể.
3. Phân tích payment failures và time-to-confirm cho nhóm booking starts chưa confirmed.
4. Điều chỉnh paid retention theo campaign, geography, device và promotion trước khi kết luận segment gap.
5. Chọn một hypothesis có mechanism rõ và chạy A/B test với user-level randomization.
6. Đăng ký primary metric, SESOI, sample size, guardrails và stopping rule.
7. Theo dõi W4 retention đủ35 ngày sau activation và chỉ báo cáo cohort đã mature.
8. Review kết quả cùng Product, Marketing, Operations và Data owner trước rollout.

### 20.4. Mẫu executive summary

> Trong case minh họa Q1/2026, 14,28% eligible new users hoàn tất booking đầu tiên trong7 ngày. Bước listing viewed → booking started có conversion50%, với2.800 users không tiến tới booking start; đây là nơi đáng điều tra về ma sát, chưa phải nguyên nhân đã được xác nhận. W4 repeat-booking-start retention là22,3% tổng thể; Paid18,0%, Organic25,0% và Referral23,2%. Chênh lệch theo channel là mô tả và có thể chịu ảnh hưởng acquisition mix. Đề xuất ưu tiên nghiên cứu friction ở listing, kiểm payment failure và điều chỉnh retention theo campaign/device trước khi thiết kế A/B test. Scenario tăng listing conversion5pp tương ứng khoảng143 completed bookings nếu downstream rates giữ nguyên, nhưng đây chỉ là phép tính giả định, không phải forecast hay cam kết kết quả.

## 21. Bài tập thực hành

### Quy ước cho câu hỏi 1–35

Dùng case chính trong bài: funnel 10.000 eligible users → 7.000 search → 5.600 listing → 2.800 booking started → 1.680 confirmed → 1.428 completed. Funnel strict, user-level, cửa sổ7 ngày. Cohort activation gồm Jan400, Feb480, Mar548 users; W4 retained lần lượt88,110,120; tổng318/1.428=22,3%. Channel W4: Organic175/700=25%, Paid90/500=18%, Referral53/228=23,2%. Mọi số liệu là synthetic. Câu36–50 là tình huống độc lập.

1. Viết lại câu hỏi kinh doanh chính thành hai câu hỏi phân tích riêng về activation và post-activation retention.
2. Vì sao cần xác định grain trước khi xây funnel?
3. Phân biệt user-level funnel, session-level funnel và booking-level funnel.
4. Nêu population, entry event và funnel window của case.
5. Vì sao strict ordered funnel cần timestamp step sau lớn hơn step trước?
6. Tính end-to-end activation rate của case.
7. Tính listing-to-booking-start conversion và drop-off rate.
8. Bước nào có absolute drop-off lớn nhất? Bước nào có drop-off rate lớn nhất?
9. Vì sao không nên chỉ ưu tiên stage có drop-off count lớn nhất?
10. Tính conversion từ booking started đến confirmed.
11. Phân biệt step conversion và end-to-end conversion.
12. Một user xem ba listings trong cùng window. User đó được tính bao nhiêu lần ở listing stage theo metric contract?
13. Vì sao confirmation phải gắn cùng booking_id với booking start trong journey?
14. Cohort anchor trong case là gì? Khác signup cohort thế nào?
15. Định nghĩa W1 và W4 theo contract.
16. Phân biệt classic period retention và rolling retention.
17. Vì sao W2 classic retention có thể thấp hơn W1?
18. Tính W4 retention của Jan cohort.
19. Tính W4 retention tổng thể bằng weighted calculation.
20. Vì sao không lấy trung bình không trọng số của ba W4 rates?
21. Cohort chỉ có10 ngày follow-up. Có thể công bố W4 retention bằng0 không? Vì sao?
22. Vì sao không tính activation booking là return event?
23. Tính W4 retention của Paid channel.
24. Khoảng cách W4 giữa Organic và Paid là bao nhiêu percentage points?
25. Vì sao channel gap chưa chứng minh channel gây ra retention gap?
26. Nêu hai ví dụ về event duplication và repeated events hợp lệ.
27. Vì sao không deduplicate theo user_id + event_name?
28. Nêu ba kiểm tra data quality trước khi tin funnel.
29. Nêu ba kiểm tra cohort invariants.
30. Vì sao cần snapshot/as-of date và late-arrival buffer?
31. Tính scenario booking starts bổ sung nếu listing-to-start conversion tăng từ50% lên55%.
32. Với downstream conversion60% và85%, 280 booking starts bổ sung tương ứng bao nhiêu completed bookings?
33. Tính scenario completed bookings nếu start-to-confirm tăng60% lên65% trên2.800 starts, completion giữ85%.
34. Vì sao scenario arithmetic không phải causal estimate hay forecast?
35. Nêu ba guardrails cho experiment cải thiện listing flow.

36. **Tình huống độc lập:** dashboard dùng signup month làm cohort anchor, trong khi báo cáo khác dùng first completed booking month. Vì sao hai bảng không thể so trực tiếp?
37. **Tình huống độc lập:** W4 của cohort tháng gần nhất thấp bất thường nhưng chỉ có20% users đủ35 ngày follow-up. Cần xử lý thế nào?
38. **Tình huống độc lập:** funnel stage booking confirmed có nhiều users hơn booking started. Nêu các nguyên nhân có thể và cách kiểm tra.
39. **Tình huống độc lập:** một user tạo hai booking starts, một booking hoàn tất. Nếu business question là booking-level conversion, cần đổi grain/denominator ra sao?
40. **Tình huống độc lập:** event time lưu UTC, cohort month báo theo timezone Việt Nam. Có thể gán tháng ở bước nào và cần chú ý gì?
41. **Tình huống độc lập:** Paid W4 thấp hơn Organic, nhưng Paid campaign chủ yếu chạy ở region có supply thấp. Thiết kế phân tích tiếp theo ra sao?
42. **Tình huống độc lập:** retention rate tăng sau khi thay đổi notification nhưng đồng thời có campaign lớn. Vì sao before/after không đủ?
43. **Tình huống độc lập:** W4 repeat-booking-start tăng nhưng repeat completed booking không tăng. Cần xem metric nào?
44. **Tình huống độc lập:** team muốn gửi notification hàng ngày để tăng retention. Nêu hypothesis và guardrails phù hợp.
45. **Tình huống độc lập:** event delivery trễ khiến cohort counts thay đổi sau mỗi lần refresh. Cần thiết kế snapshot policy thế nào?
46. **Tình huống độc lập:** channel attribution có first-touch và last-touch khác nhau. Làm sao chọn định nghĩa và báo cáo?
47. **Tình huống độc lập:** retention theo cohort được so sánh bằng heatmap nhưng mỗi hàng tự scale màu. Vấn đề là gì?
48. **Tình huống độc lập:** chỉ12 referral users retained trong cohort nhỏ. Vì sao cần xem uncertainty trước khi xếp hạng?
49. Viết một đoạn insight phân biệt observation, hypothesis và causal claim từ case chính.
50. Lập danh sách deliverables cần có trước khi trình bày cơ hội cải thiện cho Product/Marketing.

## 22. Gợi ý tự đối chiếu và đáp án

Các đáp án dùng đúng case chính đã quy định. Với câu thiết kế, có thể có nhiều cách đúng nếu giữ đúng grain, metric contract, assumptions và giới hạn causal interpretation.

1. **Activation:** bước nào trong first-booking funnel gây mất nhiều cơ hội và có thể cải thiện? **Retention:** cohort nào quay lại sau booking đầu tiên và yếu tố nào có thể giải thích khác biệt?
2. Grain xác định đơn vị đếm và cách tổng hợp. Không có grain dễ đếm event thay user hoặc nhân measure qua join.
3. User-level đếm mỗi user một lần; session-level đếm mỗi session; booking-level đếm mỗi booking. Một user có thể có nhiều sessions và bookings.
4. Population là new eligible users có first eligible session trong Q1/2026; entry event là eligible_session_started đầu tiên; window7 ngày.
5. Để đảm bảo journey có thứ tự thời gian. Nếu không kiểm thứ tự, event sau có thể được tính dù xảy ra trước event trước.
6. \(1.428/10.000=\boxed{14,28\%}\).
7. Listing→booking start=\(2.800/5.600=\boxed{50\%}\); drop-off rate=\(1-50\%=\boxed{50\%}\).
8. Absolute drop-off lớn nhất là listing→booking start (2.800). Drop-off rate lớn nhất cũng50% ở bước này trong case.
9. Count lớn có thể do denominator lớn; cần xét rate, value, intervention feasibility, confidence và cost.
10. \(1.680/2.800=\boxed{60\%}\).
11. Step conversion chia users đạt stage cho users ở stage trước; end-to-end chia cho entrants ban đầu.
12. Một user, vì grain là user và mỗi user chỉ tính tối đa một lần ở listing stage.
13. Nếu chỉ join user_id, confirmation của booking khác có thể được dùng nhầm cho booking start đang phân tích. Cần booking_id hoặc journey key phù hợp.
14. Cohort anchor là ngày first completed booking. Signup cohort bắt đầu từ đăng ký và đo một lifecycle khác.
15. W1 là ngày7 đến trước ngày14 sau activation; W4 là ngày28 đến trước ngày35.
16. Classic period chỉ tính return trong đúng period; rolling tính user đã quay lại vào hoặc sau mốc theo định nghĩa.
17. Vì classic W2 không giữ lại user chỉ quay lại ở W1; mỗi tuần là một window riêng.
18. Jan W4=\(88/400=\boxed{22\%}\).
19. Weighted W4=\((88+110+120)/(400+480+548)=318/1.428\approx\boxed{22,3\%}\).
20. Cohort sizes khác nhau. Trung bình không trọng số cho mỗi cohort trọng số bằng nhau, không đại diện user-level overall rate.
21. Không. W4 chưa mature; hiển thị NA/immature, không phải zero.
22. Vì booking activation là event tạo cohort; dùng lại làm return sẽ đếm cùng một hành vi hai lần và làm phồng retention.
23. Paid W4=\(90/500=\boxed{18\%}\).
24. Organic−Paid=\(25\%-18\%=\boxed{7pp}\).
25. Channel khác về intent, campaign, region, device, promotion, seasonality và supply; bảng chỉ mô tả.
26. Duplicate: cùng event_id được retry hai lần; repeated hợp lệ: một user có nhiều search_submitted hoặc booking_started khác nhau.
27. Vì một user có thể thực hiện cùng event nhiều lần hợp lệ. Dedup phải dựa event identity/idempotency contract.
28. Ví dụ: event_id uniqueness, null/canonical user IDs, timestamp/timezone, event source completeness, duplicate delivery, join cardinality, reconciliation với booking ledger.
29. Ví dụ: mỗi user một cohort; retained users không vượt cohort size đã mature; một user chỉ tính một lần mỗi week; W1–W4 boundary không chồng; channel totals reconcile.
30. Để biết dữ liệu đã đầy đủ đến thời điểm nào và tránh cohort thay đổi do late events. Snapshot policy giúp tái lập báo cáo.
31. \(5.600\times(55\%-50\%)=\boxed{280}\) booking starts.
32. \(280\times0,60\times0,85=142,8\approx\boxed{143}\) completed bookings theo giả định.
33. \(2.800\times(65\%-60\%)=140\) confirmed tăng thêm; \(140\times0,85=\boxed{119}\) completed theo scenario.
34. Vì giả định downstream rates, mix, capacity và behavior giữ nguyên; chưa có counterfactual hoặc experiment xác nhận.
35. Ví dụ cancellation/refund, failed payment, complaints, latency/error, inventory mismatch.
36. Một bảng đo từ signup, bảng kia từ first completed booking; population, anchor và age khác nhau. Cần tính lại cùng contract hoặc đánh dấu không comparable.
37. Không báo W4 rate như zero hoặc final. Đánh dấu immature, chỉ dùng users đủ35 ngày cho denominator mature hoặc đợi snapshot sau.
38. Có thể event order sai, booking_id mismatch, event replay, denominator khác, user-level vs booking-level, hoặc join fanout. Kiểm timestamps, keys, grain, dedup và source reconciliation.
39. Chuyển grain sang booking_id; denominator là eligible booking starts/bookings, numerator là booking IDs hoàn tất theo window. Quy định attempt/retry và booking lifecycle.
40. Lưu UTC ở source; convert sang Asia/Ho_Chi_Minh khi gán cohort month/reporting, chú ý events gần nửa đêm và daylight/timezone rules.
41. Stratify/adjust theo region, campaign, device và supply; kiểm common support, cohort maturity và uncertainty. Sau đó thiết kế experiment/holdout nếu cần causal effect.
42. Campaign là confounder/time-varying change; seasonality và acquisition mix cũng có thể đổi. Cần control group hoặc causal design, kiểm trend pre-period.
43. Xem repeat completed booking, cancellation, failed payment, time-to-confirm và contribution margin; repeat starts có thể không tạo outcome chất lượng.
44. Hypothesis: nhắc lại đúng lúc tăng repeat booking behavior. Guardrails: opt-out/unsubscribe, complaint, spam report, notification disable, cancellation và user trust.
45. Đặt watermark/late-arrival buffer, snapshot ID/as-of, restatement policy và cohort maturity. Không so snapshot khác trạng thái completeness.
46. Chọn attribution rule theo business question, định nghĩa window và touchpoint precedence trước; báo sensitivity nếu cả hai rule có ý nghĩa, không đổi rule âm thầm.
47. Mỗi hàng tự scale khiến cùng màu biểu diễn mức khác nhau; dùng shared scale nếu muốn so mức retention giữa cohort.
48. Cohort nhỏ có sampling uncertainty lớn; một vài users thay đổi rate nhiều. Báo numerator/denominator và interval trước khi xếp hạng.
49. Ví dụ: “Observation: listing→booking start conversion50% và Paid W4 retention18% trong sample. Hypothesis: pricing clarity hoặc paid traffic mix có thể giải thích một phần chênh lệch. Causal claim chưa được hỗ trợ; cần research/adjustment và experiment.”
50. Metric contract, lineage, data quality report, funnel journey table, cohort retention table, SQL/Python, dashboard spec, opportunity sizing/assumptions, hypothesis register, experiment plan và executive summary.

## 23. Checklist trước khi bàn giao dự án

### 23.1. Business question và metric contract

- [ ] Business question gắn với quyết định cụ thể.
- [ ] Population, unit/grain và entry event được xác định.
- [ ] Funnel steps, thứ tự, window và eligibility được duyệt.
- [ ] Activation event và cohort anchor được định nghĩa.
- [ ] Retention event, cadence và period boundaries được ghi.
- [ ] Classic/rolling retention được phân biệt.
- [ ] Timezone, snapshot/as-of và maturity rule được xác định.
- [ ] Numerator, denominator, exclusions và owner có trong metric glossary.

### 23.2. Data quality và implementation

- [ ] Event taxonomy/schema version được kiểm.
- [ ] Event IDs và logical duplicates được xử lý theo contract.
- [ ] Identity resolution được version hóa.
- [ ] Booking/user joins có cardinality được kiểm.
- [ ] Timestamp order và window conditions đạt.
- [ ] Late arrivals và source completeness được xử lý.
- [ ] Funnel stage counts không tăng ngoài strict funnel.
- [ ] Cohort users unique và retained counts không vượt mature denominator.
- [ ] Reconciliation với booking ledger/source-of-truth đạt.
- [ ] SQL model và snapshot có thể tái lập.

### 23.3. Analysis và interpretation

- [ ] Step conversion và end-to-end conversion được tách.
- [ ] Drop-off count và rate cùng được xem.
- [ ] Cohort rates được weighted đúng khi gộp.
- [ ] Immature cohorts được đánh dấu, không gán zero.
- [ ] Channel mix và sample sizes được hiển thị.
- [ ] Uncertainty được xem xét cho cohort/segment nhỏ.
- [ ] Observational differences không bị gọi là causal effect.
- [ ] Scenario assumptions và limitations được ghi.
- [ ] Hypothesis có mechanism và có thể bị bác bỏ.
- [ ] Guardrails và experiment design được xác định trước.

### 23.4. Communication và decision

- [ ] Dashboard có counts, rates, denominators, maturity và as-of.
- [ ] Chart scale/labels/color scale nhất quán.
- [ ] Caption mô tả population, grain, window và metric version.
- [ ] Opportunity sizing không bị gọi là forecast chắc chắn.
- [ ] Decision owner và next action được nêu.
- [ ] Rủi ro, trade-offs và unresolved questions được ghi.
- [ ] SQL, notebook, data dictionary và review record được lưu.
- [ ] Product/Marketing/Operations/Data owner đã review kết quả.

## 24. Tổng kết

Funnel, cohort và retention trả lời những câu hỏi liên quan nhưng khác nhau. Funnel mô tả người dùng tiến qua các bước activation ở đâu; cohort gom users theo một mốc chung để so sánh theo tuổi cohort; retention đo return behavior trong những window đã định nghĩa. Muốn kết quả đáng tin, analyst phải chốt grain, population, event sequence, cohort anchor, return event, denominator và maturity trước khi truy vấn.

Trong case hư cấu, 10.000 eligible users tạo ra1.428 first completed bookings trong7 ngày, tương ứng activation14,28%. Listing viewed → booking started là bước có conversion50% và drop-off2.800 users; đây là điểm đáng điều tra nhưng chưa chứng minh nguyên nhân. W4 repeat-booking-start retention là318/1.428=22,3%. Paid có W4 retention18%, Organic25% và Referral23,2%; đây là khác biệt mô tả cần kiểm tra acquisition mix, campaign, region và uncertainty trước khi ra quyết định.

Scenario tăng listing-to-booking-start conversion5pp tương ứng280 booking starts và khoảng143 completed bookings nếu downstream rates giữ nguyên. Con số này là phép tính giả định, không phải forecast hoặc causal estimate. Bước tiếp theo là xác minh ma sát qua research, chọn hypothesis có cơ chế rõ, đăng ký metric/SESOI/guardrails và chạy thử nghiệm phù hợp.

**Ghi nhớ cuối dự án:** đo đúng hành trình trước khi tìm drop-off; đo retention từ một anchor có ý nghĩa; chỉ so sánh cohort đã mature; tách rate khỏi volume; và không biến khác biệt quan sát thành nguyên nhân. Một khuyến nghị tốt phải đi kèm metric contract, bằng chứng, uncertainty, assumptions, guardrails và hành động tiếp theo có owner.
