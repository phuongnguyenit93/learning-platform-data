# Đối chiếu SQL với dashboard BI theo cùng kỳ, bộ lọc và quy tắc ghi nhận

## 1. Bối cảnh capstone

Finance gửi câu hỏi: “Báo cáo SQL tháng 1 cho doanh thu thuần 70 triệu đồng, nhưng dashboard BI chỉ hiển thị 68 triệu đồng. Số nào đúng để chốt báo cáo?”

Data Analyst cần giải thích chênh lệch có thể tái lập. Hai con số chỉ so sánh được khi chúng cùng trả lời một câu hỏi: **cùng chỉ tiêu, cùng nguồn/logic ghi nhận, cùng khoảng thời gian, cùng timezone, cùng population và bộ lọc, cùng currency, cùng trạng thái dữ liệu và cùng thời điểm snapshot**.

Một câu lệnh SQL có thể đúng về cú pháp nhưng sai nghiệp vụ. Một dashboard có thể hiển thị đẹp nhưng measure hoặc filter context không khớp. Nhiệm vụ của analyst không phải chọn con số mình tin hơn, mà dựng một cầu nối từ từng dòng dữ liệu đến kết quả tổng hợp, chỉ ra chính xác mỗi chênh lệch đến từ đâu.

Trong mô-đun **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Bài thuộc chương **Dự án tổng hợp Data Analyst** này hướng dẫn đối chiếu SQL với dashboard BI bằng một tình huống doanh thu tổng hợp, từ định nghĩa metric và kiểm tra nguồn đến reconciliation, kết luận và bàn giao.

**Toàn bộ tên đơn hàng, số tiền, thời điểm, nguồn và kết quả trong bài là dữ liệu tổng hợp phục vụ học tập.** Không có dữ liệu khách hàng hoặc giao dịch thực.

## 2. Mục tiêu học tập

Sau bài capstone, người học có thể:

1. Chuyển yêu cầu “SQL khác dashboard” thành một reconciliation question rõ ràng.
2. Xác định metric contract và grain của bảng nguồn.
3. So sánh date field, reporting period và timezone.
4. Đối chiếu filter context giữa SQL, semantic model và dashboard.
5. Phân biệt gross sales, net recognized revenue, cash collection và revenue recognition.
6. Kiểm tra trạng thái posted, refund, credit note, test data và currency.
7. Phát hiện join fanout, duplicate, null và late-arriving data.
8. Dựng reconciliation bridge theo từng nguyên nhân.
9. Viết SQL, DAX, Python và R để tái lập kết quả.
10. Thiết lập tolerance, data freshness và audit trail.
11. Viết báo cáo kết luận với owner và hành động sửa.
12. Tự giải một tình huống độc lập và đối chiếu đáp án.

## 3. Project brief

| Hạng mục | Nội dung |
| --- | --- |
| Business owner | Finance Reporting Lead (vai trò giả định) |
| Analyst | Data Analyst phụ trách doanh thu |
| Nguồn SQL | Revenue ledger trong warehouse |
| Nguồn BI | Semantic model và dashboard doanh thu |
| Kỳ cần đối chiếu | Tháng 1 năm 2026 |
| Currency | VND |
| Market | VN |
| Câu hỏi | Vì sao SQL trả 70.000.000 VND còn dashboard trả 68.000.000 VND? |
| Metric đích | Net recognized revenue, ex-VAT |
| Quyết định | Chốt định nghĩa, sửa measure/filter và xác nhận lại báo cáo |
| Deliverables | Metric contract, query, dashboard audit, reconciliation bridge, sign-off |

## 4. Câu hỏi kinh doanh và phạm vi

**Câu hỏi kinh doanh:** “SQL và dashboard có đang đo cùng một khoản doanh thu trong tháng 1 không? Nếu không, chênh lệch 2 triệu đến từ kỳ, filter hay quy tắc ghi nhận nào?”

Các câu hỏi phân tích:

- SQL và BI dùng cùng metric definition hay một bên là gross sales, bên kia là net revenue?
- Hai bên dùng cùng ngày ghi nhận hay một bên lọc ngày tạo đơn?
- Khoảng tháng 1 có cùng timezone và boundary?
- Dashboard có page-level, report-level hoặc hidden filter không?
- Kênh organic có bị loại?
- Refund/credit note có được trừ?
- Có transaction pending, test hoặc duplicate không?
- Hai nguồn có cùng snapshot/as-of và cùng trạng thái backfill?
- Sau khi chuẩn hóa mọi điều kiện, kết quả có khớp trong tolerance không?

Phạm vi là **đối chiếu một metric tổng hợp cho VN, VND, tháng 1/2026**. Không mở rộng sang LTV, lợi nhuận, cash flow hoặc doanh thu kế toán theo nghĩa pháp lý nếu không có định nghĩa và dữ liệu tương ứng.

## 5. Định nghĩa metric cần so sánh

Trong bài này, metric đích là:

**Net recognized revenue ex-VAT** = tổng các bút toán doanh thu được ghi nhận trong kỳ, không gồm VAT, sau khi trừ refund/credit adjustments được ghi nhận trong cùng kỳ.

\[
\text{Net recognized revenue}
=\sum \text{signed recognized amount ex-VAT}.
\]

Quy ước dấu:

- Sale recognition: số tiền dương.
- Refund recognition: số tiền âm.
- Credit note: số tiền âm.
- Reversal: bút toán đảo có dấu ngược với bút toán gốc.

Đây là metric contract của ví dụ, không phải chuẩn kế toán áp dụng cho mọi doanh nghiệp. Trong dự án thực tế, Finance/Accounting phải phê duyệt cách ghi nhận, thời điểm ghi nhận, VAT basis và các adjustment type.

## 6. Metric contract

| Trường | Định nghĩa |
| --- | --- |
| Metric ID | net_recognized_revenue_ex_vat |
| Version | v1 |
| Measure | SUM(signed recognized amount ex-VAT) |
| Grain nguồn | Một revenue ledger event/line |
| Grain kết quả | Một dòng theo period, market, currency và các dimension được chọn |
| Date basis | recognized_at |
| Reporting timezone | Asia/Ho_Chi_Minh |
| Period | [2026-01-01 00:00, 2026-02-01 00:00) theo giờ VN |
| Market | VN |
| Currency | VND |
| Status | posted |
| Test/internal | Loại |
| Channel | Tất cả channel |
| Sale | Cộng amount dương |
| Refund/credit | Trừ amount âm khi recognized trong kỳ |
| VAT | Không bao gồm |
| Snapshot | Cùng data-as-of đã ghi nhận |

Không so sánh một metric tên “Revenue” với metric khác cũng tên “Revenue” mà bỏ qua version và contract. Tên hiển thị không chứng minh hai measure tương đương.

## 7. Grain và nguồn dữ liệu

Giả sử warehouse có bảng revenue ledger với một dòng cho mỗi event ghi nhận:

| Cột | Ý nghĩa |
| --- | --- |
| revenue_event_id | Khóa duy nhất của bút toán |
| order_id | Đơn hàng liên quan |
| event_type | sale_recognition, refund_recognition, credit_note |
| recognized_at_utc | Thời điểm ghi nhận lưu ở UTC |
| order_created_at_utc | Thời điểm tạo đơn lưu ở UTC |
| market | Thị trường |
| currency | Đơn vị tiền |
| channel | paid hoặc organic |
| status | posted, pending hoặc reversed |
| is_test | Cờ test/internal |
| recognized_amount_ex_vat | Số tiền có dấu, chưa VAT |

Grain là **revenue_event_id**, không phải order_id. Một đơn có thể có nhiều line recognition và nhiều adjustment. Không được deduplicate chỉ theo order_id vì sẽ làm mất những bút toán hợp lệ.

## 8. Kỳ báo cáo và timezone

Kỳ báo cáo là tháng 1/2026 theo giờ Việt Nam:

\[
[2026\text{-}01\text{-}01\ 00{:}00,\ 
2026\text{-}02\text{-}01\ 00{:}00)
\]

Timezone: Asia/Ho_Chi_Minh (UTC+7).

Nếu cột nguồn lưu UTC, hai mốc tương ứng:

- Start inclusive: 2025-12-31 17:00:00 UTC.
- End exclusive: 2026-01-31 17:00:00 UTC.

Dùng khoảng nửa mở [start, end) để không bỏ sót phần giây cuối ngày và tránh double-count khi ghép các tháng liên tiếp.

## 9. Dữ liệu tổng hợp: các bút toán trong kỳ

Các dòng dưới đây đã cùng market VN, currency VND, status posted và không phải test data. Tất cả sale/adjustment đều đủ điều kiện theo contract trừ khi ghi chú khác.

| Event | Order | Event type | Channel | Order created UTC | Recognized UTC | Amount ex-VAT |
| --- | --- | --- | --- | --- | --- | ---: |
| R001 | A | sale_recognition | paid | Jan 2 | Jan 3 | +10.000.000 |
| R002 | A | sale_recognition | paid | Jan 2 | Jan 3 | +5.000.000 |
| R003 | B | sale_recognition | paid | Jan 7 | Jan 8 | +8.000.000 |
| R004 | C | sale_recognition | paid | Jan 14 | Jan 15 | +12.000.000 |
| R005 | D | sale_recognition | paid | Jan 21 | Jan 22 | +6.000.000 |
| R006 | E | sale_recognition | paid | Jan 24 | Jan 25 | +9.000.000 |
| R007 | F | sale_recognition | paid | Jan 28 | Jan 29 | +7.000.000 |
| R008 | G | sale_recognition | organic | Jan 30 | Jan 31 | +4.000.000 |
| R009 | H | sale_recognition | paid | Jan 30 | Jan 31 | +11.000.000 |
| R010 | J | sale_recognition | paid | Dec 31 | Dec 31 | +3.000.000 |
| R011 | B | refund_recognition | paid | Jan 7 | Jan 20 | −2.000.000 |
| R012 | C | credit_note | paid | Jan 14 | Jan 30 | −2.000.000 |
| R013 | E | refund_recognition | paid | Jan 24 | Jan 31 | −1.000.000 |

**Lưu ý đặc biệt cho R010:** order được tạo lúc 2025-12-31 23:30 UTC và doanh thu được ghi nhận lúc 2025-12-31 23:45 UTC. Cả hai timestamp đều thuộc ngày 31/12 theo UTC nhưng thuộc ngày 01/01/2026 theo giờ Việt Nam. Vì vậy R010 nằm trong kỳ tháng 1 theo recognized_at Asia/Ho_Chi_Minh.

Các thời điểm trong bảng rút gọn theo ngày để dễ đọc; riêng R010 có timestamp chính xác như ghi chú.

## 10. Tính tổng bằng tay

Tổng sale recognition:

\[
\begin{aligned}
Gross\ recognized\ sales
&=10+5+8+12+6+9+7+4+11+3\\
&=\boxed{75\ \text{triệu VND}}.
\end{aligned}
\]

Tổng refund và credit note:

\[
Adjustments=-2-2-1=\boxed{-5\ \text{triệu VND}}.
\]

Net recognized revenue:

\[
75-5=\boxed{70\ \text{triệu VND}}.
\]

Đây là kết quả theo metric contract, có tính tất cả channel, ghi nhận trong tháng 1 theo giờ VN và bao gồm các adjustment âm đã posted.

## 11. Kết quả SQL theo metric contract

SQL chuẩn trả:

**SQL theo metric contract: 70.000.000 VND**

Dashboard hiện tại hiển thị:

**Dashboard hiện tại: 68.000.000 VND**

Chênh lệch:

\[
SQL-BI=70-68=\boxed{2\ \text{triệu VND}}.
\]

Đừng sửa một con số bằng cách thêm một adjustment thủ công. Hãy tìm filter, date basis và event type khiến hai phía khác nhau.

## 12. Cấu hình dashboard hiện tại

Audit semantic model và report page cho thấy dashboard đang dùng:

| Thành phần | Cấu hình hiện tại |
| --- | --- |
| Measure | Gross sale amount |
| Event filter | Chỉ sale_recognition |
| Date relationship | order_created_date_utc |
| Date slicer | 01/01/2026–31/01/2026 theo UTC |
| Page filter channel | paid |
| Market | VN |
| Currency | VND |
| Status | posted |
| Test/internal | Exclude |
| Refund/credit | Không được tính |

Dashboard không đo metric contract ở mục 6. Mặc dù người dùng chọn “January 2026”, date basis, channel và event types khác với SQL.

## 13. Tái tạo kết quả dashboard bằng tay

Dashboard lọc channel paid, chỉ sale_recognition và order-created date trong tháng 1 theo UTC.

Do đó:

- Loại R008: organic sale 4 triệu.
- Loại R010: order-created date UTC là 31/12/2025, dù recognized_at thuộc tháng 1 theo giờ VN: 3 triệu.
- Không tính R011, R012, R013 vì chỉ lấy sale_recognition: tổng adjustment âm 5 triệu bị bỏ qua.

Gross paid sales còn lại:

\[
75-4-3=\boxed{68\ \text{triệu VND}}.
\]

Con số này khớp dashboard hiện tại. Điều đó chứng minh dashboard có thể được tái tạo từ filter/measure đang dùng; nó **không chứng minh** measure ấy đúng với metric mà Finance yêu cầu.

## 14. Reconciliation bridge

Bắt đầu từ dashboard 68 triệu và điều chỉnh để khớp metric contract:

| Bước | Điều chỉnh | Giá trị lũy kế |
| --- | ---: | ---: |
| Dashboard gross paid sales | — | 68.000.000 |
| Thêm R010: recognized trong tháng 1 VN, dù order created UTC tháng 12 | +3.000.000 | 71.000.000 |
| Thêm R008: organic channel thuộc phạm vi all channels | +4.000.000 | 75.000.000 |
| Trừ refund/credit được ghi nhận trong tháng 1 | −5.000.000 | **70.000.000** |

Kiểm tra:

\[
68+3+4-5=\boxed{70\ \text{triệu VND}}.
\]

Reconciliation bridge biến chênh lệch 2 triệu thành ba nguyên nhân có thể kiểm tra từng dòng. Nó cũng chỉ ra rằng hai lỗi dashboard đang bù trừ một phần: thiếu 7 triệu (R010 và organic) nhưng lại cao hơn 5 triệu do không trừ adjustments.

## 15. SQL chuẩn: tính net recognized revenue

Truy vấn sau sử dụng UTC boundaries đã quy đổi từ tháng 1 theo giờ Việt Nam:

~~~sql
SELECT
    market,
    currency,
    SUM(recognized_amount_ex_vat) AS net_recognized_revenue_ex_vat
FROM revenue_ledger
WHERE recognized_at_utc >= TIMESTAMPTZ '2025-12-31 17:00:00+00'
  AND recognized_at_utc <  TIMESTAMPTZ '2026-01-31 17:00:00+00'
  AND market = 'VN'
  AND currency = 'VND'
  AND status = 'posted'
  AND is_test = FALSE
GROUP BY market, currency;
~~~

Không filter event_type chỉ còn sale_recognition: các bút toán refund và credit note mang số âm cũng là một phần của net recognized revenue. Không filter channel: contract yêu cầu all channels.

Kết quả kỳ vọng:

| market | currency | net_recognized_revenue_ex_vat |
| --- | --- | ---: |
| VN | VND | 70.000.000 |

## 16. SQL: tái tạo chính xác logic dashboard cũ

Để xác nhận nguyên nhân, viết query thứ hai mô phỏng measure hiện tại:

~~~sql
SELECT
    market,
    currency,
    SUM(recognized_amount_ex_vat) AS gross_paid_sales
FROM revenue_ledger
WHERE order_created_at_utc >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND order_created_at_utc <  TIMESTAMPTZ '2026-02-01 00:00:00+00'
  AND market = 'VN'
  AND currency = 'VND'
  AND status = 'posted'
  AND is_test = FALSE
  AND channel = 'paid'
  AND event_type = 'sale_recognition'
GROUP BY market, currency;
~~~

Kết quả kỳ vọng là **68.000.000 VND**. Query này không phải metric đích; nó chỉ giúp tái tạo dashboard hiện tại để giải thích chênh lệch.

## 17. SQL: reconciliation theo từng thành phần

Một query bridge có thể tính riêng các nhóm cần thêm/trừ:

~~~sql
WITH base AS (
    SELECT *
    FROM revenue_ledger
    WHERE market = 'VN'
      AND currency = 'VND'
      AND status = 'posted'
      AND is_test = FALSE
),
dashboard_scope AS (
    SELECT SUM(recognized_amount_ex_vat) AS dashboard_value
    FROM base
    WHERE order_created_at_utc >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
      AND order_created_at_utc < TIMESTAMPTZ '2026-02-01 00:00:00+00'
      AND channel = 'paid'
      AND event_type = 'sale_recognition'
),
recognized_period AS (
    SELECT SUM(recognized_amount_ex_vat) AS sql_value
    FROM base
    WHERE recognized_at_utc >= TIMESTAMPTZ '2025-12-31 17:00:00+00'
      AND recognized_at_utc < TIMESTAMPTZ '2026-01-31 17:00:00+00'
),
date_boundary AS (
    SELECT SUM(recognized_amount_ex_vat) AS amount
    FROM base
    WHERE revenue_event_id = 'R010'
),
organic AS (
    SELECT SUM(recognized_amount_ex_vat) AS amount
    FROM base
    WHERE revenue_event_id = 'R008'
),
adjustments AS (
    SELECT SUM(recognized_amount_ex_vat) AS amount
    FROM base
    WHERE event_type IN ('refund_recognition', 'credit_note')
      AND recognized_at_utc >= TIMESTAMPTZ '2025-12-31 17:00:00+00'
      AND recognized_at_utc < TIMESTAMPTZ '2026-01-31 17:00:00+00'
)
SELECT
    d.dashboard_value,
    COALESCE(t.amount, 0) AS date_boundary_addition,
    COALESCE(o.amount, 0) AS organic_addition,
    COALESCE(a.amount, 0) AS adjustment,
    r.sql_value,
    d.dashboard_value
      + COALESCE(t.amount, 0)
      + COALESCE(o.amount, 0)
      + COALESCE(a.amount, 0) AS bridged_value
FROM dashboard_scope d
CROSS JOIN recognized_period r
CROSS JOIN date_boundary t
CROSS JOIN organic o
CROSS JOIN adjustments a;
~~~

Vì query bridge dùng event IDs cụ thể để minh họa, trong dự án thật nên tạo các bucket theo điều kiện tổng quát và kiểm tra chúng không overlap. Cột bridged_value phải bằng sql_value; nếu không, còn nguyên nhân chưa được phân loại.

## 18. BI measure chuẩn trong semantic model

Ví dụ DAX cho Power BI khi Date dimension có quan hệ active tới cột **recognized_date_vn** trong revenue ledger:

~~~dax
Net Recognized Revenue Ex VAT :=
CALCULATE(
    SUM('Revenue Ledger'[recognized_amount_ex_vat]),
    'Revenue Ledger'[status] = "posted",
    'Revenue Ledger'[is_test] = FALSE(),
    'Revenue Ledger'[market] = "VN",
    'Revenue Ledger'[currency] = "VND",
    DATESBETWEEN(
        'Date'[Date],
        DATE(2026, 1, 1),
        DATE(2026, 1, 31)
    )
)
~~~

Để measure trả đúng 70 triệu:

- Date dimension phải lọc recognized_date_vn, không phải order_created_date_utc.
- Page/report filter Channel phải là All channels.
- Measure phải cộng amount có dấu, bao gồm sale, refund và credit note.
- Status, test, market, currency phải giống contract.
- Không có hidden visual filter loại adjustment.

Trong semantic model dùng thật, kỳ báo cáo nên đến từ date slicer/parameter thay vì hard-code ngày trong measure. DAX trên cố định tháng 1 để minh họa logic.

## 19. BI measure cũ để tái tạo 68 triệu

Measure hiện tại tương đương:

~~~dax
Gross Paid Sales :=
CALCULATE(
    SUM('Revenue Ledger'[recognized_amount_ex_vat]),
    'Revenue Ledger'[event_type] = "sale_recognition",
    'Revenue Ledger'[channel] = "paid",
    'Revenue Ledger'[status] = "posted",
    'Revenue Ledger'[is_test] = FALSE(),
    'Revenue Ledger'[market] = "VN",
    'Revenue Ledger'[currency] = "VND",
    DATESBETWEEN(
        'Order Date'[Date],
        DATE(2026, 1, 1),
        DATE(2026, 1, 31)
    )
)
~~~

Date table này liên kết với order_created_date_utc theo ngày UTC. Đây là một metric gross paid sales theo order creation, không phải net recognized revenue theo local recognition date. Không đổi tên measure cũ thành Revenue mà không thay đổi định nghĩa và kiểm thử người dùng phụ thuộc.

## 20. Filter context trong dashboard BI

Một giá trị trên card có thể chịu tác động của nhiều lớp:

| Lớp | Ví dụ | Cách kiểm tra |
| --- | --- | --- |
| Measure filter | event_type = sale | Xem DAX/semantic measure |
| Visual filter | Chỉ hiển thị một market | Mở filter pane của visual |
| Page filter | Channel = paid | Kiểm tra toàn trang |
| Report filter | Chỉ VN | Kiểm tra toàn report |
| Slicer | Tháng 1/2026 | Kiểm tra field và interaction |
| Drillthrough | Order category | Kiểm tra context được truyền |
| Relationship | Date → order_created_date | Kiểm tra active/inactive relationship |
| Row-level security | Người xem chỉ thấy một market | Xác minh role và effective identity |
| Hidden filter/bookmark | State được lưu trong bookmark | Reset report và kiểm tra state |

Không chỉ nhìn filter pane của một visual. Hãy kiểm tra semantic model, report/page/visual filters, slicer interactions, bookmarks và RLS dưới đúng tài khoản người dùng.

## 21. Date dimension và quan hệ ngày

Một fact table có thể có nhiều ngày:

- order_created_date
- recognized_date
- settled_date
- fulfilled_date
- refund_recognized_date

Dashboard phải xác định rõ ngày nào điều khiển metric. Có thể dùng role-playing date dimensions hoặc inactive relationships và USERELATIONSHIP trong DAX khi cần. Không để người xem chọn một slicer “Date” mà không biết nó đang lọc cột ngày nào.

Trong ví dụ:

- Metric đích: recognized_date_vn.
- Dashboard cũ: order_created_date_utc.
- R010 nằm trong tháng 1 theo recognition time local nhưng ngoài tháng 1 theo order-created UTC date.

Đây là nguyên nhân date-boundary +3 triệu trong bridge.

## 22. Event type và quy tắc ghi nhận

| Event type | Signed amount | Có vào net recognized revenue? |
| --- | ---: | --- |
| sale_recognition | Dương | Có |
| refund_recognition | Âm | Có, khi recognized trong kỳ |
| credit_note | Âm | Có, khi recognized trong kỳ |
| payment_attempt | Không phải revenue ledger | Không |
| cash_settlement | Không phải revenue recognition | Không |
| pending_adjustment | Chưa posted | Không |
| test_event | Bất kỳ | Không |

Không dùng payment received date để thay recognized_at nếu metric là recognized revenue. Thu tiền, tạo đơn, giao hàng và ghi nhận doanh thu là các mốc khác nhau.

## 23. Status và reversal

Trong dữ liệu thực, phải phân biệt:

- posted: bút toán đã ghi nhận.
- pending: chưa được xác nhận.
- reversed: bút toán đã bị đảo.
- voided: hủy trước khi ghi nhận.
- refunded: hoàn tiền; có thể tạo adjustment riêng.
- chargeback: giao dịch bị thu hồi/tranh chấp.

Nếu reversal được lưu thành một dòng bút toán âm, contract có thể tính cả dòng posted ban đầu và dòng reversal trong kỳ ghi nhận tương ứng. Nếu hệ thống đánh dấu dòng gốc reversed và thay thế bằng trạng thái mới, logic khác. Cần kiểm tra ledger semantics, tránh vừa loại dòng gốc vừa trừ reversal hoặc trừ hai lần.

## 24. Currency và VAT basis

Không cộng số tiền khác currency trước khi quy đổi theo FX policy. Đối chiếu phải cùng:

- Currency giao dịch hay currency báo cáo.
- FX rate source và thời điểm áp dụng.
- Rounding/precision.
- VAT included/excluded.
- Discount, shipping, fees và credit treatment.

Trong bài, tất cả event đã ở VND và amount_ex_vat. Nếu dashboard dùng gross amount gồm VAT còn SQL loại VAT, chênh lệch không phải lỗi làm tròn; đó là metric mismatch cần được sửa trong contract.

## 25. Join fanout có thể làm SQL sai dù dashboard đúng

Giả sử một order có hai dòng revenue và hai adjustment/payment records. Nếu join hai bảng detail theo order_id trước khi aggregate, mỗi dòng bên trái có thể ghép với nhiều dòng bên phải.

Ví dụ:

| order_id | line_id | revenue amount |
| --- | --- | ---: |
| A | 1 | 10 |
| A | 2 | 5 |

| order_id | adjustment_id | adjustment amount |
| --- | --- | ---: |
| A | C1 | −1 |
| A | C2 | −2 |

Join trực tiếp tạo bốn hàng; revenue sum thành 30 thay vì 15, adjustment sum thành −6 thay vì −3. Cách đúng là aggregate revenue và adjustments riêng về order/currency/period rồi mới join, hoặc giữ ledger event grain nếu mọi event đã được chuẩn hóa trong một fact.

## 26. Aggregate từng nguồn trước khi nối

Nếu revenue và adjustments nằm ở hai bảng riêng, pattern an toàn:

~~~sql
WITH revenue_by_order AS (
    SELECT
        order_id,
        currency,
        SUM(amount_ex_vat) AS gross_recognized
    FROM sale_recognition
    WHERE status = 'posted'
      AND recognized_at_utc >= :period_start_utc
      AND recognized_at_utc < :period_end_utc
    GROUP BY order_id, currency
),
adjustments_by_order AS (
    SELECT
        order_id,
        currency,
        SUM(amount_ex_vat) AS recognized_adjustments
    FROM revenue_adjustments
    WHERE status = 'posted'
      AND recognized_at_utc >= :period_start_utc
      AND recognized_at_utc < :period_end_utc
    GROUP BY order_id, currency
)
SELECT
    r.order_id,
    r.currency,
    r.gross_recognized
      + COALESCE(a.recognized_adjustments, 0) AS net_recognized
FROM revenue_by_order r
LEFT JOIN adjustments_by_order a
  ON a.order_id = r.order_id
 AND a.currency = r.currency;
~~~

Nếu adjustment có thể tồn tại mà không có sale recognition trong cùng kỳ, dùng FULL OUTER JOIN hoặc ledger union để không làm mất các dòng đó. COALESCE chỉ thay null thành zero khi đã xác minh rằng null có nghĩa là **không có adjustment**, không phải nguồn bị thiếu hoặc join key lỗi.

## 27. Duplicate và idempotency

Các nguồn event có thể gửi lại cùng một event do retry, replay hoặc backfill. Trước khi SUM:

- Xác định khóa duy nhất của event.
- Kiểm tra duplicate event_id.
- Kiểm tra phiên bản/correction event.
- Chọn bản ghi canonical theo contract.
- Không deduplicate chỉ theo order_id.
- Ghi số dòng trước và sau dedup.

Nếu cùng event_id có hai amount khác nhau, không giữ tùy ý bản mới nhất nếu chưa biết quy tắc correction. Cần source owner xác nhận event version hoặc reversal semantics.

## 28. Null, missing và zero

Ba trạng thái khác nhau:

- **Zero:** giá trị đo được bằng 0.
- **Null:** không có giá trị trong record.
- **Missing source:** dữ liệu không được tải hoặc join không khớp.

Không dùng COALESCE mọi null thành 0 rồi tuyên bố đối soát hoàn tất. Nếu một partition chưa load, zero có thể tạo ra một tổng thấp nhưng nhìn hợp lệ. Kiểm tra row counts, source watermark và coverage trước khi dùng default.

## 29. Data freshness và snapshot parity

SQL có thể chạy sau ETL lúc 10:00, còn dashboard refresh lần cuối lúc 06:00. Hai con số có thể khác dù measure giống nhau.

Đối chiếu freshness:

| Trường | SQL | BI |
| --- | --- | --- |
| Data as-of | Timestamp snapshot/query | Dataset refresh timestamp |
| Source watermark | Max source event time | Semantic model watermark |
| Backfill status | Có/không | Có/không |
| Incremental refresh | Partition được đọc | Partition đã refresh |
| Semantic model version | Query commit/definition | Published model version |
| Cache | Query cache/result cache | Visual/cache tile |

Chỉ so sánh khi hai bên cùng snapshot hoặc đã chốt cách xử lý late-arriving data. Nếu cần, refresh lại BI sau khi warehouse hoàn tất và chạy lại SQL trên cùng data-as-of.

## 30. Incremental refresh và partition boundary

Các lỗi phổ biến:

- Partition chỉ refresh đến ngày hôm qua.
- Tháng hiện tại có late adjustments nhưng partition cũ không được refresh.
- Date filter dùng local time ở một nguồn và UTC ở nguồn kia.
- Refresh policy giữ lại dữ liệu lịch sử quá ngắn.
- Backfill không kích hoạt refresh partition tương ứng.

Đối với báo cáo tháng đã đóng, cần ghi snapshot/version đã chốt. Khi có backfill hoặc adjustment sau close, phải có quy tắc restatement và audit trail.

## 31. Dashboard filter parity checklist

| Điều kiện | SQL chuẩn | Dashboard chuẩn |
| --- | --- | --- |
| Period | recognized_at_utc bounds | Date dimension trên recognized_date_vn |
| Timezone | UTC bounds tương đương VN local | Date dimension đã chuẩn hóa VN |
| Market | VN | VN |
| Currency | VND | VND |
| Status | posted | posted |
| Test | is_test = false | is_test = false |
| Channel | All | All |
| Event types | sale + refund + credit | Signed ledger amount |
| VAT | Ex-VAT | Ex-VAT |
| Snapshot | Cùng as-of | Cùng refresh/as-of |

Hãy so sánh từng hàng, không chỉ so tổng cuối. Một filter sai có thể được bù bởi một filter sai khác và tạo ra hai số gần nhau một cách ngẫu nhiên.

## 32. Python: tái tạo SQL và dashboard từ cùng ledger

Ví dụ pandas với timestamp UTC và amount Decimal:

~~~python
from decimal import Decimal
import pandas as pd

rows = [
    ("R001", "sale_recognition", "paid", "2026-01-03T02:00:00Z", "2026-01-02T08:00:00Z", 10_000_000),
    ("R002", "sale_recognition", "paid", "2026-01-03T02:00:00Z", "2026-01-02T08:00:00Z", 5_000_000),
    ("R003", "sale_recognition", "paid", "2026-01-08T02:00:00Z", "2026-01-07T08:00:00Z", 8_000_000),
    ("R004", "sale_recognition", "paid", "2026-01-15T02:00:00Z", "2026-01-14T08:00:00Z", 12_000_000),
    ("R005", "sale_recognition", "paid", "2026-01-22T02:00:00Z", "2026-01-21T08:00:00Z", 6_000_000),
    ("R006", "sale_recognition", "paid", "2026-01-25T02:00:00Z", "2026-01-24T08:00:00Z", 9_000_000),
    ("R007", "sale_recognition", "paid", "2026-01-29T02:00:00Z", "2026-01-28T08:00:00Z", 7_000_000),
    ("R008", "sale_recognition", "organic", "2026-01-31T02:00:00Z", "2026-01-30T08:00:00Z", 4_000_000),
    ("R009", "sale_recognition", "paid", "2026-01-31T03:00:00Z", "2026-01-30T08:00:00Z", 11_000_000),
    ("R010", "sale_recognition", "paid", "2025-12-31T23:45:00Z", "2025-12-31T23:30:00Z", 3_000_000),
    ("R011", "refund_recognition", "paid", "2026-01-20T02:00:00Z", "2026-01-07T08:00:00Z", -2_000_000),
    ("R012", "credit_note", "paid", "2026-01-30T02:00:00Z", "2026-01-14T08:00:00Z", -2_000_000),
    ("R013", "refund_recognition", "paid", "2026-01-31T03:00:00Z", "2026-01-24T08:00:00Z", -1_000_000),
]

df = pd.DataFrame(
    rows,
    columns=[
        "event_id", "event_type", "channel",
        "recognized_at_utc", "order_created_at_utc", "amount",
    ],
)
df["recognized_at_utc"] = pd.to_datetime(
    df["recognized_at_utc"], utc=True
)
df["order_created_at_utc"] = pd.to_datetime(
    df["order_created_at_utc"], utc=True
)
df["amount"] = df["amount"].map(lambda x: Decimal(str(x)))
df["recognized_at_vn"] = df["recognized_at_utc"].dt.tz_convert(
    "Asia/Ho_Chi_Minh"
)

start_vn = pd.Timestamp("2026-01-01", tz="Asia/Ho_Chi_Minh")
end_vn = pd.Timestamp("2026-02-01", tz="Asia/Ho_Chi_Minh")
start_utc = pd.Timestamp("2026-01-01", tz="UTC")
end_utc = pd.Timestamp("2026-02-01", tz="UTC")

common = pd.Series(True, index=df.index)
sql_period = (
    (df["recognized_at_vn"] >= start_vn)
    & (df["recognized_at_vn"] < end_vn)
)
sql_total = sum(
    df.loc[common & sql_period, "amount"], Decimal("0")
)

bi_period = (
    (df["order_created_at_utc"] >= start_utc)
    & (df["order_created_at_utc"] < end_utc)
)
bi_rows = (
    common
    & bi_period
    & (df["channel"] == "paid")
    & (df["event_type"] == "sale_recognition")
)
bi_total = sum(df.loc[bi_rows, "amount"], Decimal("0"))

assert sql_total == Decimal("70000000")
assert bi_total == Decimal("68000000")
assert sql_total - bi_total == Decimal("2000000")

print({"sql_contract": sql_total, "current_bi_logic": bi_total})
~~~

Để chạy trên dữ liệu thật, bổ sung các cột market, currency, status và is_test rồi áp dụng đúng filter ở hai phía. Code toy lược các cột đó vì toàn bộ dòng đã được giả định cùng VN/VND/posted/non-test.

## 33. Python: tính reconciliation bridge

~~~python
from decimal import Decimal

dashboard = Decimal("68000000")
date_boundary_addition = Decimal("3000000")
organic_addition = Decimal("4000000")
recognized_adjustments = Decimal("-5000000")

bridged = (
    dashboard
    + date_boundary_addition
    + organic_addition
    + recognized_adjustments
)
sql_contract = Decimal("70000000")
variance = sql_contract - bridged

assert bridged == Decimal("70000000")
assert variance == Decimal("0")

print({
    "dashboard": dashboard,
    "date_boundary": date_boundary_addition,
    "organic": organic_addition,
    "adjustments": recognized_adjustments,
    "bridged": bridged,
    "sql": sql_contract,
    "unexplained_variance": variance,
})
~~~

Reconciliation được coi là hoàn tất khi unexplained variance bằng 0 theo precision của metric hoặc nằm trong tolerance đã được phê duyệt. Không dừng ở việc tổng bridge khớp; phải xác minh từng bucket không overlap và có thể truy về event IDs.

## 34. R: tái tạo kết quả và bridge

~~~r
ledger <- data.frame(
  event_id = sprintf("R%03d", 1:13),
  event_type = c(
    rep("sale_recognition", 10),
    "refund_recognition", "credit_note", "refund_recognition"
  ),
  channel = c(
    rep("paid", 7), "organic", "paid", "paid",
    "paid", "paid", "paid"
  ),
  amount = c(
    10000000, 5000000, 8000000, 12000000, 6000000,
    9000000, 7000000, 4000000, 11000000, 3000000,
    -2000000, -2000000, -1000000
  )
)

sql_total <- sum(ledger$amount)
bi_total <- sum(
  ledger$amount[
    ledger$event_type == "sale_recognition" &
    ledger$channel == "paid" &
    !ledger$event_id %in% c("R010")
  ]
)

bridge <- c(
  dashboard = bi_total,
  date_boundary = 3000000,
  organic = 4000000,
  adjustments = -5000000
)
bridged <- sum(bridge)

stopifnot(
  sql_total == 70000000,
  bi_total == 68000000,
  bridged == sql_total
)

print(bridge)
cat("SQL contract:", sql_total, "\n")
cat("BI current logic:", bi_total, "\n")
cat("Unexplained variance:", sql_total - bridged, "\n")
~~~

Đoạn R chỉ tái hiện arithmetic từ các bucket đã xác minh trong toy case; nó không parse timezone. Khi dùng dữ liệu thực, dùng POSIXct có timezone rõ và lọc period giống SQL.

## 35. Data model cho BI

Một semantic model dễ kiểm soát thường có:

- FactRevenueLedger: một dòng cho mỗi revenue_event_id.
- DimDate: ngày theo timezone báo cáo.
- DimMarket: market.
- DimCurrency: currency.
- DimChannel: acquisition/sales channel.
- DimEventType: sale/refund/credit/reversal.
- DimOrder: thuộc tính đơn nếu cần.

Relationships nên có cardinality và direction rõ ràng. Date relationship cho metric này phải đi qua recognized_date_vn. Nếu cùng fact có nhiều date role, tách role-playing dimensions hoặc định nghĩa measure kích hoạt relationship phù hợp.

Không tạo many-to-many relationship không kiểm soát giữa revenue ledger và payment/order lines chỉ để dashboard hiển thị thêm thuộc tính. Nếu cần, xây bridge table với grain và allocation rule rõ.

## 36. Semantic model và source SQL cần cùng logic

Tạo một bảng mapping:

| Business rule | SQL implementation | BI implementation |
| --- | --- | --- |
| Recognized period | recognized_at_utc bounds | Date → recognized_date_vn |
| Signed amount | SUM(recognized_amount_ex_vat) | SUM(amount ex-VAT) |
| Posted only | status = posted | Measure/status filter |
| Exclude tests | is_test = false | Measure/report filter |
| Market | VN | Market dimension/filter |
| Currency | VND | Currency dimension/filter |
| All channels | No channel restriction | Channel = All |
| Sale/refund/credit | Keep all signed ledger events | Do not filter to sale only |
| Snapshot | Same as-of | Same refresh/watermark |

Mapping này nên được version hóa cùng metric contract. Nếu logic thay đổi, tạo version mới và ghi migration impact.

## 37. Tách filter logic khỏi presentation

Dashboard có thể hiển thị:

- Card tổng doanh thu.
- Trend theo ngày.
- Breakdown theo channel.
- Breakdown theo market.
- Drillthrough theo order.

Các visual có thể có filter riêng, nhưng primary KPI card phải có metric contract rõ. Nếu người dùng chọn channel Paid, card có thể đổi theo filter context; cần label nói rõ “Paid channel” thay vì vẫn ghi “Total revenue”.

Nếu KPI được thiết kế cố định all channels, measure có thể chủ động loại channel filter. Nhưng phải thể hiện điều đó trong UX và định nghĩa; không âm thầm bỏ qua slicer mà người dùng nghĩ đang có tác dụng.

## 38. Row-level security

RLS có thể khiến SQL tổng toàn thị trường khác dashboard của một người chỉ được xem một market. Khi so sánh:

1. Xác minh user identity và role đang áp dụng.
2. Chạy SQL với cùng market scope được phép.
3. Không tắt RLS hoặc xuất dữ liệu vượt quyền để ép hai số khớp.
4. Nếu cần total enterprise, dùng role/report được cấp phép.
5. Ghi rõ report đang là subset hay enterprise total.

RLS là một phần của filter context, không phải lỗi dữ liệu. Không kết luận dashboard sai chỉ vì một người xem không có quyền thấy toàn bộ population.

## 39. Data freshness, cache và refresh

Trước khi đối chiếu, ghi:

- SQL query run timestamp.
- Warehouse snapshot ID hoặc transaction snapshot.
- Maximum recognized_at đã ingest.
- ETL/ELT completion timestamp.
- BI dataset refresh timestamp.
- Semantic model published version.
- Cache state và refresh completion.

Nếu SQL đọc dữ liệu mới hơn BI, hãy refresh BI theo quy trình rồi so lại. Nếu dashboard cache chưa invalidated, refresh model có thể chưa đủ; kiểm tra visual cache/tile cache theo nền tảng đang dùng.

## 40. Reconciliation tolerance

Tolerance phải được quy định theo metric và precision:

- Nếu cả hai bên dùng cùng ledger VND integer và không có rounding, kỳ vọng variance bằng 0.
- Nếu có conversion/rounding, tolerance có thể theo đơn vị tiền nhỏ nhất hoặc policy Finance.
- Không dùng tolerance theo tỷ lệ tùy ý để che một khoản adjustment bị bỏ sót.
- Báo cả absolute variance và relative variance.

Trong ví dụ:

\[
Absolute\ variance=|70.000.000-70.000.000|=0.
\]

Sau bridge, unexplained variance là 0 VND. Trước bridge, variance SQL–BI là 2.000.000 VND, cần giải thích chứ không được làm tròn bỏ qua.

## 41. Phân loại nguyên nhân chênh lệch

| Nhóm | Ví dụ | Cách xác minh |
| --- | --- | --- |
| Period/date | order_created vs recognized_at | Kiểm tra event IDs ở boundary |
| Timezone | UTC vs VN local | Quy đổi timestamp và boundary |
| Population/filter | paid vs all channels | So sánh row counts theo filter |
| Measure | gross vs net | Kiểm tra event type và dấu amount |
| Status | posted vs pending/reversed | Đối chiếu lifecycle |
| Currency | VND vs converted currency | FX policy |
| Tax | Ex-VAT vs inclusive VAT | Metric contract |
| Grain/join | Detail fanout | Unique key, cardinality |
| Duplicate | Replay/backfill | Event ID/version |
| Freshness | SQL mới hơn BI | Snapshot/watermark |
| Security | RLS subset | Effective identity/role |
| Semantic model | Measure/relationship sai | Model diff và DAX |

Phân loại trước giúp tránh sửa sai tầng. Ví dụ lỗi timezone cần sửa date relationship, không sửa amount bằng một adjustment giả.

## 42. Quy trình điều tra theo thứ tự

1. Chụp lại hai kết quả, query, dashboard state và timestamp.
2. Lấy metric definitions từ SQL và semantic model.
3. Chốt kỳ, timezone, date field và inclusive/exclusive boundary.
4. So sánh filter context từng lớp.
5. So sánh event types, signed amount, VAT và status.
6. Kiểm tra source snapshot, freshness và RLS.
7. Tái tạo từng phía bằng query độc lập.
8. Dựng bridge có bucket không overlap.
9. Sửa measure/model hoặc query theo owner phê duyệt.
10. Chạy regression checks và yêu cầu business sign-off.

Không sửa dashboard trước khi lưu lại cấu hình hiện tại và hiểu tác động của measure cũ tới các report khác.

## 43. Automated reconciliation checks

Có thể đặt các kiểm tra trước khi dashboard publish:

- Unique revenue_event_id trong snapshot.
- Không có amount null ở event type bắt buộc.
- Currency hợp lệ và không trộn currency trong một aggregate.
- Tất cả event được tính đều có status hợp lệ.
- Recognized timestamp nằm trong period theo timezone.
- Sale/refund/credit types được mapping đầy đủ.
- Sum theo event type khớp tổng signed amount.
- SQL và BI cùng snapshot/as-of.
- Dashboard measure và SQL metric contract có version tương thích.
- Bridge unexplained variance bằng 0 hoặc nằm trong tolerance phê duyệt.

Các check có thể chạy ở data pipeline, semantic model validation hoặc pre-publication workflow. Khi một check fail, hiển thị trạng thái **reconciliation pending** thay vì vẫn xuất một KPI có vẻ chính xác.

## 44. Regression test cho metric

Khi sửa measure hoặc model, giữ bộ dữ liệu fixture nhỏ có kết quả mong đợi:

| Test case | Expected behavior |
| --- | --- |
| Sale posted trong period | Được cộng |
| Refund posted trong period | Được trừ |
| Credit note posted trong period | Được trừ |
| Pending adjustment | Không được tính |
| Test event | Không được tính |
| Organic channel | Được tính khi contract là all channels |
| Order created cuối tháng trước nhưng recognized đầu tháng này | Được tính theo recognized date |
| Recognized đúng boundary end | Không được tính vào tháng trước |
| Duplicate event_id | Phải bị phát hiện/giải quyết theo contract |
| Currency khác VND | Không cộng trực tiếp |

Regression test bảo vệ semantics khi developer thay đổi date relationship, DAX measure, SQL model hoặc refresh logic.

## 45. Reconciliation waterfall

~~~text
Dashboard cũ: 68 triệu
  + 3 triệu: recognition thuộc tháng 1 VN, order-created UTC thuộc tháng 12
  + 4 triệu: organic channel thuộc phạm vi all channels
  - 5 triệu: refund và credit note đã posted trong tháng
  = SQL/BI sau chuẩn hóa: 70 triệu
~~~

Có thể trực quan hóa bridge bằng waterfall chart. Mỗi bar là một bucket có dấu, không phải một metric độc lập. Cần bảo đảm bucket mutually exclusive và exhaustive để không cộng/trừ trùng.

## 46. Reconciliation report mẫu

| Trường | Giá trị |
| --- | --- |
| Reconciliation ID | REV-VN-2026-01-v1 |
| Metric | net_recognized_revenue_ex_vat |
| Period | January 2026, Asia/Ho_Chi_Minh |
| Market/currency | VN / VND |
| SQL contract result | 70.000.000 |
| Current BI result | 68.000.000 |
| Initial variance (SQL − BI) | +2.000.000 |
| Date boundary | +3.000.000 |
| Channel scope | +4.000.000 |
| Recognition adjustments | −5.000.000 |
| Bridged BI | 70.000.000 |
| Unexplained variance | 0 |
| Status | Reconciled after semantic definition alignment |

Report cần đính kèm query revision, semantic model version, snapshot/as-of, filter state, bridge detail và sign-off.

## 47. Mẫu methodology card

~~~yaml
analysis_id: "REV-BI-RECON-2026-01"
metric:
  id: "net_recognized_revenue_ex_vat"
  version: "v1"
  grain: "revenue_event_id"
  amount_field: "recognized_amount_ex_vat"
  sign_rule: "sales positive; refund and credit negative"
period:
  label: "2026-01"
  timezone: "Asia/Ho_Chi_Minh"
  start_inclusive: "2026-01-01T00:00:00+07:00"
  end_exclusive: "2026-02-01T00:00:00+07:00"
filters:
  market: "VN"
  currency: "VND"
  status: ["posted"]
  is_test: false
  channel: "ALL"
sources:
  sql: "warehouse.revenue_ledger"
  bi_model: "Revenue Semantic Model"
  date_relationship: "recognized_date_vn"
reconciliation:
  sql_result: 70000000
  current_bi_result: 68000000
  bridge_result: 70000000
  unexplained_variance: 0
  tolerance: "approved precision rule"
review:
  finance_owner: "assigned-owner"
  data_owner: "assigned-owner"
  analyst: "assigned-analyst"
~~~

Các giá trị là fixture của bài học. Không dùng placeholder owner hoặc snapshot ID để đại diện cho approval thực tế.

## 48. Mẫu dashboard metadata

~~~yaml
dashboard_id: "monthly_revenue_vn"
semantic_model_version: "v2"
metric_id: "net_recognized_revenue_ex_vat"
date_dimension:
  field: "recognized_date_vn"
  timezone: "Asia/Ho_Chi_Minh"
filters:
  market: "VN"
  currency: "VND"
  status: "posted"
  test_data: "excluded"
  channel: "all"
measure:
  amount_field: "recognized_amount_ex_vat"
  include_signed_adjustments: true
freshness:
  refresh_timestamp: "record actual timestamp"
  source_watermark: "record actual watermark"
security:
  rls_role: "record effective role"
~~~

Metadata nên được lưu hoặc truy cập trong semantic model documentation, không chỉ nằm trong đầu người tạo dashboard.

## 49. Bài tập độc lập: SQL và dashboard tháng 2

Một báo cáo khác cần đối chiếu net recognized revenue ex-VAT cho VN, VND trong tháng 2/2026 theo giờ Việt Nam. Tất cả dòng dưới đây đều posted, không phải test data và cùng currency VND.

| Event | Order | Event type | Channel | Recognized date local | Order-created date local | Amount |
| --- | --- | --- | --- | --- | --- | ---: |
| F01 | K | sale_recognition | paid | Feb 2 | Feb 1 | +12.000.000 |
| F02 | L | sale_recognition | organic | Feb 15 | Feb 14 | +8.000.000 |
| F03 | M | sale_recognition | paid | Feb 28 | Feb 27 | +5.000.000 |
| F04 | K | refund_recognition | paid | Feb 20 | Feb 1 | −2.000.000 |
| F05 | L | credit_note | paid | Mar 1 | Feb 14 | −1.000.000 |

Dashboard hiện tại:

- Dùng order-created date theo local date.
- Chỉ tính sale_recognition.
- Channel filter = paid.
- Market VN, currency VND.
- Status posted, test excluded.

Metric contract yêu cầu:

- Net recognized revenue ex-VAT.
- recognized date local Asia/Ho_Chi_Minh.
- All channels.
- Sale, refund và credit note được tính theo signed amount nếu recognized trong tháng 2.
- Kỳ [2026-02-01 00:00, 2026-03-01 00:00) local.

### 49.1. Câu hỏi tự giải

1. Tính SQL net recognized revenue tháng 2.
2. Tính dashboard gross paid sales hiện tại.
3. Tính variance SQL − BI.
4. Dựng bridge từ dashboard tới metric contract.
5. Có tính F05 vào tháng 2 không? Vì sao?
6. Nêu filter/date/measure nào phải sửa trong BI.
7. Viết một kết luận ngắn cho Finance.

## 50. Đáp án bài tập tháng 2

SQL theo contract:

\[
12+8+5-2=\boxed{23\ \text{triệu VND}}.
\]

F05 có recognized date ngày 1/3 nên nằm ngoài kỳ tháng 2, dù order được tạo trong tháng 2. Không tính F05 vào tháng 2.

Dashboard hiện tại chỉ lấy paid sale:

\[
12+5=\boxed{17\ \text{triệu VND}}.
\]

Variance:

\[
23-17=\boxed{6\ \text{triệu VND}}.
\]

Bridge:

| Bước | Điều chỉnh | Lũy kế |
| --- | ---: | ---: |
| Dashboard | — | 17 triệu |
| Thêm organic sale F02 | +8 triệu | 25 triệu |
| Trừ refund F04 | −2 triệu | **23 triệu** |

BI cần dùng recognized date, all channels và signed event amount. Credit note F05 vẫn không được tính vào tháng 2 vì recognized ở tháng 3.

Kết luận mẫu:

> “Dashboard tháng 2 hiển thị 17 triệu VND do chỉ tính paid sales. Theo metric net recognized revenue ex-VAT, cần cộng organic sale 8 triệu và trừ refund 2 triệu, đưa tổng về 23 triệu VND. Credit note 1 triệu được ghi nhận ngày 1/3 nên thuộc kỳ tháng 3. Sau khi cập nhật date relationship, channel scope và signed adjustments, SQL và BI phải cùng trả 23 triệu trên cùng snapshot.”

## 51. Checklist trước khi tuyên bố SQL và BI đã khớp

### Metric và thời gian

- [ ] Hai bên dùng cùng metric ID/version?
- [ ] Cùng amount basis: gross/net, ex-VAT/inclusive VAT?
- [ ] Cùng date field và recognition rule?
- [ ] Cùng timezone và start-inclusive/end-exclusive boundary?
- [ ] Cùng currency và FX policy?

### Filters và population

- [ ] Cùng market, channel và product scope?
- [ ] Cùng status mapping?
- [ ] Cùng test/internal exclusion?
- [ ] Cùng treatment của refund, credit, reversal và pending?
- [ ] Đã kiểm tra visual/page/report filters, slicer, bookmark và RLS?

### Dữ liệu và model

- [ ] Cùng source snapshot/as-of và freshness?
- [ ] Đã kiểm tra late events/backfill?
- [ ] Grain và join cardinality đúng?
- [ ] Duplicate event IDs đã được xử lý?
- [ ] Semantic model relationship đúng date role?
- [ ] Không có cache hoặc incremental refresh stale?

### Reconciliation

- [ ] Có query tái tạo SQL?
- [ ] Có query tái tạo BI hiện tại?
- [ ] Bridge có bucket mutually exclusive?
- [ ] Mỗi bucket có event IDs/row-level evidence?
- [ ] Unexplained variance bằng 0 hoặc nằm trong tolerance được duyệt?
- [ ] Finance và Data owner đã sign-off?

## 52. Kịch bản variance không bằng 0 sau bridge

Nếu bridge vẫn còn chênh lệch, không ép số cuối khớp. Điều tra theo thứ tự:

1. Kiểm tra event IDs có bị trùng hoặc thiếu giữa hai nguồn.
2. So sánh raw row count và sum theo event_type.
3. Kiểm tra timezone boundary ở từng timestamp, đặc biệt đầu/cuối tháng.
4. Kiểm tra status/reversal và late-arriving adjustments.
5. Kiểm tra market/currency mapping và FX rounding.
6. Kiểm tra RLS và effective identity.
7. Kiểm tra model relationships, inactive relationships và filter propagation.
8. Kiểm tra refresh partition, cache và semantic model version.
9. Ghi bucket unexplained variance, owner và thời hạn xử lý.

Một reconciliation có variance chưa giải thích phải được gắn trạng thái **OPEN** hoặc **INCONCLUSIVE**, không được báo “khớp gần đúng” nếu chưa có tolerance phê duyệt.

## 53. Tolerance và materiality

Tolerance không chỉ là một con số kỹ thuật. Finance cần xác định:

- Precision của metric.
- Currency nhỏ nhất được ghi nhận.
- Rounding ở cấp line, invoice hay aggregate.
- Materiality threshold cho báo cáo.
- Có được phép chênh do FX/rounding không?
- Khi nào cần restatement/escalation?

Trong bài VND integer, cùng source và cùng metric thì kỳ vọng exact match. Nếu có tolerance, ghi cả absolute variance và tỷ lệ:

\[
Relative\ variance=
\frac{|SQL-BI|}{\max(|SQL|,\epsilon)}.
\]

Không đặt epsilon/tolerance tùy ý để làm mất một lỗi filter hoặc một adjustment bị bỏ sót.

## 54. Ai chịu trách nhiệm?

| Vai trò | Trách nhiệm |
| --- | --- |
| Analyst | Reproduce, bridge, ghi giả định và evidence |
| Data Engineering | Source ingestion, event dedup, watermark, schema |
| BI Developer | Semantic model, DAX, relationships, refresh |
| Finance/Accounting | Metric recognition, VAT, adjustment policy |
| Dashboard owner | UX, filter labels, report documentation |
| Decision owner | Chấp thuận định nghĩa và sign-off |

Analyst không tự quyết định chính sách kế toán. Nếu Finance chưa phê duyệt metric contract, báo cáo chỉ nên gọi là provisional reconciliation.

## 55. Decision log mẫu

| Trường | Ví dụ |
| --- | --- |
| Decision ID | REV-DEC-001 |
| Metric | net_recognized_revenue_ex_vat v1 |
| Issue | SQL 70M vs BI 68M |
| Root causes | Date basis, channel scope, missing adjustments |
| Agreed period | January 2026, Asia/Ho_Chi_Minh |
| Agreed filters | VN, VND, posted, non-test, all channels |
| Agreed event types | Sale, refund, credit, signed amount |
| BI change | Use recognized_date_vn and net measure |
| Validation | SQL/BI same snapshot, variance 0 |
| Owner | Finance + BI owner |
| Review | After next monthly close |

Đây là ví dụ ghi nhận; quyết định thật cần owner và thời điểm phê duyệt thực tế.

## 56. Báo cáo kết quả mẫu cho Finance

> **Kết quả đối chiếu:** SQL theo metric contract trả **70.000.000 VND** cho net recognized revenue ex-VAT tháng 1/2026 tại VN. Dashboard hiện tại trả **68.000.000 VND**, thấp hơn 2.000.000 VND.
>
> **Nguyên nhân:** Dashboard dùng order-created date UTC thay cho recognized date theo giờ Việt Nam, loại organic channel và chỉ cộng sale events nên bỏ qua refund/credit adjustments. Bridge từ 68 triệu gồm +3 triệu date-boundary, +4 triệu organic và −5 triệu adjustments, cho kết quả 70 triệu.
>
> **Hành động:** Cập nhật semantic model dùng recognized_date_vn, all channels và signed recognized amount; giữ filter posted/non-test, VN/VND. Refresh cùng snapshot và chạy regression test trước khi publish.
>
> **Trạng thái:** Reconciled về mặt số học trên dữ liệu tổng hợp. Finance cần phê duyệt metric contract trước khi áp dụng cho báo cáo chính thức.

## 57. Lỗi thường gặp khi đối chiếu SQL và BI

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ so tên metric | Hai measure khác semantics | So metric contract |
| Dùng order date thay recognition date | Lệch period | Chốt date basis |
| UTC và local time khác nhau | Lệch đầu/cuối tháng | Quy đổi timezone |
| Quên page filter | Khác population | Audit mọi filter context |
| Chỉ lấy sale, bỏ refund/credit | Gross khác net | Dùng signed ledger |
| Paid-only thay all channels | Bỏ organic | Khớp channel scope |
| SUM sau many-to-many join | Fanout nhân amount | Aggregate trước khi join |
| Coi null là 0 | Che thiếu dữ liệu | Kiểm tra completeness |
| SQL mới, BI cũ | Freshness mismatch | Cùng snapshot/as-of |
| Không kiểm RLS | User thấy subset | So effective identity |
| Sửa bằng adjustment thủ công | Không tái lập | Bridge theo event IDs |
| Không version metric | Kết quả lịch sử khó giải thích | Metric versioning |

## 58. Câu hỏi tự đánh giá

1. Vì sao order-created date và recognized date có thể đưa một event vào hai tháng khác nhau?
2. Vì sao dashboard 68 triệu có thể đúng theo measure hiện tại nhưng sai với câu hỏi Finance?
3. Tại sao refund/credit note phải mang dấu âm trong metric đích?
4. Vì sao không được join hai bảng detail rồi SUM?
5. Page filter và RLS khác nhau như thế nào?
6. Vì sao cần so data-as-of và refresh timestamp?
7. Khi nào null có thể được thay bằng zero?
8. Tại sao bridge cần bucket không overlap?
9. Ai phê duyệt recognition policy?
10. Khi nào kết quả phải được gắn OPEN/INCONCLUSIVE?

## 59. Đáp án ngắn

1. Một đơn có thể được tạo trước kỳ nhưng revenue event được ghi nhận trong kỳ; timezone còn có thể đổi ngày UTC sang local.
2. Measure hiện tại tính gross paid sales theo order-created UTC, còn Finance yêu cầu net recognized revenue theo local recognition date và all channels.
3. Refund/credit giảm giá trị revenue được ghi nhận trong kỳ theo metric contract của bài.
4. Một order có nhiều dòng ở cả hai bảng; join tạo fanout và nhân amount.
5. Page filter là filter của trang báo cáo; RLS giới hạn dữ liệu theo quyền của người xem.
6. Hai kết quả từ snapshot khác nhau có thể khác do late events/backfill.
7. Chỉ khi null có nghĩa rõ là không có record/adjustment và source completeness đã được xác minh.
8. Nếu bucket overlap, một event có thể được cộng/trừ nhiều lần.
9. Finance/Accounting owner theo thẩm quyền.
10. Khi còn variance chưa giải thích, source chưa complete hoặc metric contract chưa được duyệt.

## 60. Kết luận

Đối chiếu SQL với dashboard BI không phải là cuộc thi xem công cụ nào đúng hơn. Hãy khóa cùng một metric contract rồi so từng lớp:

\[
\boxed{
\text{Metric}
\rightarrow\text{Grain}
\rightarrow\text{Period/Timezone}
\rightarrow\text{Filters}
\rightarrow\text{Recognition}
\rightarrow\text{Snapshot}
\rightarrow\text{Bridge}.
}
\]

Trong ví dụ tháng 1, SQL theo net recognized revenue ex-VAT trả **70 triệu VND**; dashboard cũ trả **68 triệu VND** vì khác date basis, channel scope và event treatment. Bridge **+3 triệu, +4 triệu, −5 triệu** giải thích đầy đủ variance và đưa cả hai về 70 triệu sau khi chuẩn hóa semantics.

**Ghi nhớ:** hai con số chỉ thực sự so sánh được khi chúng dùng cùng kỳ, cùng timezone, cùng bộ lọc, cùng grain, cùng quy tắc ghi nhận và cùng snapshot. Nếu chưa thể chứng minh các điều kiện đó, hãy báo chênh lệch chưa giải thích thay vì ép hai hệ thống khớp nhau.

