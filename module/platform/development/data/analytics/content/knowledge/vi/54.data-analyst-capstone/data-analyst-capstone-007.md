# Giải thích vì sao doanh số tháng 2 tăng từ 100 lên 120 còn tiền thuần giảm từ 100 xuống 30

Doanh số tăng không đảm bảo tiền mặt tăng cùng chiều. Doanh số thường ghi nhận giá trị đơn hàng hoặc doanh thu theo thời điểm phát sinh; dòng tiền phụ thuộc vào thời điểm khách thanh toán, thu hồi công nợ, hoàn tiền và lịch chi cho hàng hóa, vận hành, phí thanh toán, marketing. Một doanh nghiệp có thể bán được nhiều hơn nhưng thu tiền chậm hơn, chi phí để tạo và giao đơn cao hơn, hoặc phải hoàn tiền nhiều hơn.

Bài capstone này yêu cầu Data Analyst giải thích một biến động tưởng như mâu thuẫn: **doanh số tăng từ 100 lên 120, nhưng tiền thuần giảm từ 100 xuống 30**. Người học sẽ dựng cầu nối dòng tiền (cash bridge), kiểm tra định nghĩa metric, phân rã biến động, truy vấn dữ liệu giao dịch, kiểm tra phân khúc và đề xuất hành động. Dữ liệu số trong tình huống là **fixture tổng hợp để học tập**, không phải số liệu của một doanh nghiệp cụ thể.

## 1. Mục tiêu của dự án tổng hợp

Sau khi hoàn thành, người học có thể:

1. Phân biệt doanh số ghi nhận, tiền thu được, lợi nhuận và dòng tiền thuần.
2. Kiểm tra định nghĩa, grain, kỳ ghi nhận và dấu của từng thành phần tài chính.
3. Đối chiếu doanh số với tiền thu từ đơn hàng cùng kỳ và thu hồi công nợ từ kỳ trước.
4. Dựng cầu nối giải thích biến động tiền thuần giữa hai tháng.
5. Định lượng đóng góp của hoàn tiền, giá vốn/giao hàng, marketing, phí và khoản chi khác.
6. Phân biệt thay đổi về quy mô, cơ cấu đơn hàng, tỷ lệ thu tiền và chi phí trên mỗi đơn.
7. Dùng SQL để tổng hợp giao dịch ở grain phù hợp, tránh nhân đôi do join.
8. Dùng Python để tính toán, kiểm tra đối chiếu và trực quan hóa bridge.
9. Phân tích theo kênh, sản phẩm, khách hàng mới/cũ và cohort thanh toán.
10. Xây dựng giả thuyết có thể kiểm chứng thay vì suy đoán nguyên nhân.
11. Phân biệt tương quan, đóng góp kế toán và quan hệ nhân quả.
12. Đưa ra khuyến nghị kèm owner, chỉ số theo dõi và điều kiện đánh giá lại.

## 2. Câu hỏi kinh doanh và định nghĩa cần chốt

Ban điều hành đặt câu hỏi: “Tháng 2 doanh số tăng 20%, vậy vì sao tiền thuần chỉ còn 30 thay vì 100? Có nên tăng ngân sách marketing vì bán được nhiều hơn không?”

Trước khi phân tích, Data Analyst phải hỏi lại “doanh số” và “tiền thuần” đang được tính theo định nghĩa nào. Trong bài học, ta thống nhất:

- **Doanh số ghi nhận (booked sales):** giá trị đơn hàng hợp lệ ghi nhận trong tháng, trước các khoản chi tiền mặt trong kỳ. Đơn hủy trước khi ghi nhận không được tính.
- **Tiền thu từ đơn hàng tháng hiện tại:** tiền thực nhận trong tháng từ các đơn ghi nhận trong chính tháng đó.
- **Thu hồi công nợ kỳ trước:** tiền thực nhận trong tháng từ đơn đã ghi nhận ở các kỳ trước.
- **Tiền thuần hoạt động (net operating cash):** tổng tiền thu trong kỳ trừ các khoản tiền hoàn và khoản chi hoạt động đã liệt kê trong fixture.

Tiền thuần trong bài **không phải lợi nhuận kế toán**, cũng không phải số dư tiền mặt cuối kỳ. Nó là dòng tiền thuần hoạt động của tháng theo phạm vi đã định nghĩa. Thuế, đầu tư tài sản, vay/trả nợ và biến động vốn lưu động khác chỉ được đưa vào nếu metric thực tế có bao gồm và có dữ liệu đối chiếu.

## 3. Fixture tổng hợp: hai tháng cần giải thích

Đơn vị trong toàn bộ bảng là **triệu đồng**. Các dòng tiền thu là số dương; các khoản chi được trình bày dưới dạng số dương trong bảng và sẽ bị trừ khi tính tiền thuần.

| Chỉ tiêu | Tháng 1 | Tháng 2 | Thay đổi |
| --- | ---: | ---: | ---: |
| Doanh số ghi nhận | 100 | 120 | +20 |
| Thu từ đơn hàng ghi nhận trong tháng | 95 | 90 | −5 |
| Thu hồi công nợ từ các kỳ trước | 45 | 60 | +15 |
| **Tổng tiền thu** | **140** | **150** | **+10** |
| Hoàn tiền cho khách hàng | 5 | 15 | +10 |
| Tiền trả nhà cung cấp/giá vốn và giao hàng | 20 | 45 | +25 |
| Chi marketing đã thanh toán | 10 | 40 | +30 |
| Phí nền tảng và thanh toán | 5 | 10 | +5 |
| Chi hoạt động khác trong phạm vi metric | 0 | 10 | +10 |
| **Tổng tiền chi** | **40** | **120** | **+80** |
| **Tiền thuần hoạt động** | **100** | **30** | **−70** |

Đối chiếu số học:

\[
\text{Tiền thuần}=\text{Tổng tiền thu}-\text{Tổng tiền chi}.
\]

Tháng 1: \(140-40=100\). Tháng 2: \(150-120=30\). Như vậy doanh số tăng 20, tổng tiền thu chỉ tăng 10, còn tổng tiền chi tăng 80. Chênh lệch ròng là \(+10-80=-70\).

## 4. Đọc đúng biến động: doanh số, tiền thu và tiền thuần

Ba chỉ tiêu trả lời ba câu hỏi khác nhau:

| Chỉ tiêu | Tháng 1 | Tháng 2 | Ý nghĩa |
| --- | ---: | ---: | --- |
| Doanh số ghi nhận | 100 | 120 | Giá trị đơn hàng được ghi nhận trong kỳ. |
| Tổng tiền thu | 140 | 150 | Tiền thực vào tài khoản trong kỳ, gồm cả thu công nợ cũ. |
| Tiền thuần hoạt động | 100 | 30 | Tiền thu trừ các khoản chi trong phạm vi metric. |

Doanh số tăng 20%:

\[
\frac{120-100}{100}=20\%.
\]

Tiền thuần giảm 70%:

\[
\frac{30-100}{100}=-70\%.
\]

Không thể lấy doanh số tháng 2 trừ tiền chi tháng 2 rồi gọi là lợi nhuận nếu các khoản chi chưa đầy đủ hoặc doanh số được ghi nhận khác thời điểm thu tiền. Cũng không thể suy ra doanh nghiệp mất khả năng thanh toán chỉ từ hai tháng dữ liệu.

## 5. Dựng cash bridge từ tháng 1 sang tháng 2

Một bridge tốt bắt đầu từ tiền thuần tháng 1 và cộng/trừ từng thay đổi trong thành phần:

| Thành phần bridge | Tác động lên tiền thuần |
| --- | ---: |
| Tiền thuần tháng 1 | **100** |
| Tiền thu từ đơn tháng hiện tại giảm 95 xuống 90 | −5 |
| Thu hồi công nợ kỳ trước tăng 45 lên 60 | +15 |
| Hoàn tiền tăng 5 lên 15 | −10 |
| Giá vốn/giao hàng tăng 20 lên 45 | −25 |
| Marketing tăng 10 lên 40 | −30 |
| Phí nền tảng/thanh toán tăng 5 lên 10 | −5 |
| Chi hoạt động khác tăng 0 lên 10 | −10 |
| **Tiền thuần tháng 2** | **30** |

Kiểm tra tổng tác động:

\[
-5+15-10-25-30-5-10=-70.
\]

Bridge chỉ ra các khoản đóng góp vào thay đổi kế toán/dòng tiền theo định nghĩa. Nó chưa chứng minh vì sao từng khoản tăng. Ví dụ marketing tăng 30 có thể do chủ động tăng ngân sách, hóa đơn thanh toán dồn kỳ, hoặc phân bổ chiến dịch khác tháng; cần xem chứng từ và lịch thanh toán trước khi kết luận.

## 6. Tách phần tăng doanh số khỏi phần tiền thực nhận

Tỷ lệ thu tiền từ đơn ghi nhận trong cùng tháng theo fixture:

| Chỉ tiêu | Tháng 1 | Tháng 2 |
| --- | ---: | ---: |
| Doanh số ghi nhận | 100 | 120 |
| Tiền thu từ đơn trong tháng | 95 | 90 |
| Tỷ lệ thu cùng tháng | 95% | 75% |
| Phần chưa thu từ doanh số tháng đó (xấp xỉ) | 5 | 30 |

Tỷ lệ thu cùng tháng giảm 20 điểm phần trăm. Vì vậy, doanh số ghi nhận tăng nhưng tiền nhận từ các đơn tháng hiện tại lại giảm 5. Phần tiền thu hồi công nợ cũ tăng 15 giúp tổng tiền thu tăng 10, nhưng không đủ bù các khoản chi tăng 80.

Đây là chỉ báo để điều tra độ trễ thanh toán, điều khoản tín dụng, phương thức thanh toán, tỷ lệ thanh toán thất bại và chất lượng khách hàng. Không gọi toàn bộ 30 là “nợ xấu”: đây chỉ là phần chưa thu trong tháng của doanh số tháng 2 theo giả định đơn giản. Cần bảng công nợ theo invoice/order và tuổi nợ để biết số nào còn trong hạn, quá hạn hay đã mất khả năng thu hồi.

## 7. Phân biệt dòng tiền và lợi nhuận

Lợi nhuận kế toán thường dựa trên nguyên tắc dồn tích: doanh thu và chi phí được ghi nhận khi phát sinh theo chuẩn mực/chính sách kế toán, không nhất thiết cùng thời điểm tiền di chuyển. Dòng tiền ghi nhận lúc thực thu/thực chi.

Ví dụ:

- Một đơn hàng tháng 2 được ghi nhận doanh số 10 nhưng khách trả tiền tháng 3: doanh số có thể nằm ở tháng 2, tiền thu nằm ở tháng 3.
- Hàng nhập kho tháng 2 nhưng thanh toán nhà cung cấp tháng 3: giá vốn/chi phí và dòng tiền có thể khác kỳ.
- Khách được hoàn tiền tháng 2 cho đơn tháng 1: dòng tiền tháng 2 giảm dù doanh số tháng 2 không đổi.
- Chiến dịch marketing được chạy trong tháng 2 nhưng nhà cung cấp xuất hóa đơn hoặc thu tiền ở thời điểm khác: chi phí kế toán và dòng tiền có thể lệch kỳ.

Khi người dùng nội bộ nói “tiền thuần”, hãy xác định họ muốn **net cash flow**, **net revenue**, **gross profit**, **contribution margin** hay **net income**. Các chỉ tiêu này không thể thay thế cho nhau.

## 8. Giả thuyết cần kiểm chứng

Từ bridge, hình thành các giả thuyết có thể kiểm tra:

| Giả thuyết | Dấu hiệu trong dữ liệu | Phép kiểm tra |
| --- | --- | --- |
| H1. Khách thanh toán chậm hơn | Tỷ lệ thu cùng tháng giảm 95% xuống 75% | Cohort theo tháng đặt hàng, ngày đến hạn, ngày thu tiền, payment success. |
| H2. Hoàn tiền tăng | Refund 5 lên 15 | Refund rate theo đơn, lý do, sản phẩm, kênh và thời gian xử lý. |
| H3. Chi phí giao hàng/giá vốn tăng | 20 lên 45 | Chi phí trên đơn, mix sản phẩm, phí vận chuyển, nhà cung cấp. |
| H4. Marketing chi tiền nhiều hơn | 10 lên 40 | Hóa đơn, ngày thanh toán, campaign, kênh, CAC và doanh thu theo cohort. |
| H5. Phí nền tảng/thanh toán tăng | 5 lên 10 | Tỷ lệ phí trên tiền thu, phương thức, refund/chargeback fees. |
| H6. Cơ cấu đơn hàng thay đổi | Tổng doanh số tăng nhưng margin có thể giảm | Phân rã theo sản phẩm, kênh, khách mới/cũ, giá trị đơn. |
| H7. Sai lệch ghi nhận hoặc trùng giao dịch | Số liệu báo cáo không khớp sổ cái | Reconciliation với payment ledger, order ledger và bank statement. |

Không chọn một giả thuyết làm nguyên nhân chính chỉ vì nó có con số lớn trong bridge. Ví dụ marketing là khoản tăng lớn nhất trong fixture, nhưng muốn kết luận marketing làm giảm tiền thuần cần xác minh khoản chi, thời điểm thanh toán, hiệu quả tăng thêm và phản thực tế.

## 9. Cấu trúc dữ liệu cần có

Để giải thích tình huống trong dữ liệu thực, cần thống nhất grain và khóa:

| Bảng logic | Grain đề xuất | Trường quan trọng |
| --- | --- | --- |
| Orders | Một dòng/order; order lines ở bảng riêng | order_id, customer_id, created_at, recognized_at, status, gross_amount, discount, currency, channel. |
| Payments | Một dòng/payment attempt hoặc capture/refund event | payment_id, order_id, event_type, amount, event_at, status, method, settlement_id. |
| Refunds | Một dòng/refund event | refund_id, order_id, amount, reason, created_at, paid_at. |
| Receivables | Một dòng/invoice hoặc khoản phải thu | invoice_id, order_id, due_at, outstanding_amount, collected_amount, aging_bucket. |
| Fulfillment/COGS | Một dòng/order line hoặc shipment cost | order_id, product_id, supplier_id, unit_cost, shipping_cost, paid_at. |
| Marketing spend | Một dòng/invoice/campaign-day | campaign_id, channel, spend_amount, invoice_date, paid_at, attribution_window. |
| Fees | Một dòng fee event hoặc settlement line | payment_id, order_id, fee_type, amount, posted_at. |
| Calendar/FX | Một dòng/ngày hoặc cặp tiền tệ/ngày | date, business_day, holiday, currency, exchange_rate. |

Không join trực tiếp Orders với nhiều dòng Payments, Refunds và Fees rồi cộng gross_amount: một order có thể có nhiều lần thanh toán, hoàn tiền hoặc phí, khiến doanh số bị nhân bản. Hãy tổng hợp từng bảng về grain order hoặc tháng trước khi join, hoặc dùng bridge table có quy tắc phân bổ rõ ràng.

## 10. Data contract và quy tắc chất lượng

Trước khi phân tích, xác nhận:

- Múi giờ và thời điểm chốt tháng; dùng một timezone thống nhất cho báo cáo.
- Định nghĩa doanh số: gross hay net of discounts, VAT, cancellations, shipping.
- Tiền thu là authorized, captured, settled hay thực sự ghi có vào ngân hàng.
- Refund được ghi nhận lúc tạo yêu cầu, phê duyệt hay thực chi.
- Chi phí được lấy theo invoice date, accounting date hay cash paid date.
- Currency và quy tắc quy đổi; không cộng trực tiếp nhiều loại tiền.
- Trạng thái đơn nào được tính; xử lý đơn test, duplicate và fraud.
- Khóa duy nhất, idempotency và event reversal.
- Phân biệt NULL, zero, pending và missing record.
- Quy tắc xử lý giao dịch đến muộn hoặc backdated.

Một khoản không có bản ghi không đồng nghĩa số tiền bằng 0. Chẳng hạn không có refund event có thể là không hoàn tiền, nhưng cũng có thể do pipeline refund bị trễ. Đối chiếu số lượng và tổng tiền với nguồn thanh toán/kế toán trước khi diễn giải.

## 11. SQL: tổng hợp doanh số và tiền thu theo tháng

Ví dụ PostgreSQL giả định bảng Orders có một dòng/order, Payments có một dòng cho mỗi lần capture/settlement, Refunds có một dòng/refund, còn các bảng chi phí lưu ngày tiền thực trả. Tên schema/bảng là minh họa; cần thay bằng data contract đã được xác nhận.

Điểm quan trọng là **tổng hợp từng nguồn về grain tháng trước khi ghép**. Query không join đồng thời raw Payments, Refunds và Fees vào từng order line, vì quan hệ một-nhiều có thể nhân bản số tiền.

~~~sql
WITH sales_by_month AS (
    SELECT
        DATE_TRUNC('month', recognized_at)::date AS month,
        SUM(booked_amount) AS booked_sales
    FROM analytics.orders
    WHERE recognized_at >= DATE '2026-01-01'
      AND recognized_at <  DATE '2026-03-01'
      AND status IN ('CONFIRMED', 'FULFILLED')
      AND is_test = FALSE
    GROUP BY 1
),
cash_by_month AS (
    SELECT
        DATE_TRUNC('month', p.settled_at)::date AS month,
        SUM(p.amount) FILTER (
            WHERE DATE_TRUNC('month', o.recognized_at)
                = DATE_TRUNC('month', p.settled_at)
        ) AS cash_from_current_month_orders,
        SUM(p.amount) FILTER (
            WHERE DATE_TRUNC('month', o.recognized_at)
                < DATE_TRUNC('month', p.settled_at)
        ) AS cash_from_prior_orders,
        SUM(p.amount) FILTER (
            WHERE DATE_TRUNC('month', o.recognized_at)
                > DATE_TRUNC('month', p.settled_at)
        ) AS cash_advance_for_future_orders
    FROM analytics.payments p
    JOIN analytics.orders o
      ON o.order_id = p.order_id
    WHERE p.settled_at >= TIMESTAMP '2026-01-01'
      AND p.settled_at <  TIMESTAMP '2026-03-01'
      AND p.event_type = 'CAPTURE'
      AND p.status = 'SETTLED'
    GROUP BY 1
),
refunds_by_month AS (
    SELECT
        DATE_TRUNC('month', paid_at)::date AS month,
        SUM(amount) AS refunds
    FROM analytics.refunds
    WHERE paid_at >= DATE '2026-01-01'
      AND paid_at <  DATE '2026-03-01'
      AND status = 'PAID'
    GROUP BY 1
),
fulfillment_by_month AS (
    SELECT DATE_TRUNC('month', paid_at)::date AS month,
           SUM(amount) AS fulfillment_cost
    FROM analytics.fulfillment_cash_costs
    WHERE paid_at >= DATE '2026-01-01'
      AND paid_at < DATE '2026-03-01'
    GROUP BY 1
),
marketing_by_month AS (
    SELECT DATE_TRUNC('month', paid_at)::date AS month,
           SUM(amount) AS marketing_cash
    FROM analytics.marketing_invoices
    WHERE paid_at >= DATE '2026-01-01'
      AND paid_at < DATE '2026-03-01'
    GROUP BY 1
),
fees_by_month AS (
    SELECT DATE_TRUNC('month', paid_at)::date AS month,
           SUM(amount) AS payment_fees
    FROM analytics.payment_fees
    WHERE paid_at >= DATE '2026-01-01'
      AND paid_at < DATE '2026-03-01'
    GROUP BY 1
),
other_by_month AS (
    SELECT DATE_TRUNC('month', paid_at)::date AS month,
           SUM(amount) AS other_operating_cash
    FROM analytics.other_operating_cash_outflows
    WHERE paid_at >= DATE '2026-01-01'
      AND paid_at < DATE '2026-03-01'
    GROUP BY 1
),
month_spine AS (
    SELECT month FROM sales_by_month
    UNION SELECT month FROM cash_by_month
    UNION SELECT month FROM refunds_by_month
    UNION SELECT month FROM fulfillment_by_month
    UNION SELECT month FROM marketing_by_month
    UNION SELECT month FROM fees_by_month
    UNION SELECT month FROM other_by_month
),
reconciled AS (
    SELECT
        m.month,
        COALESCE(s.booked_sales, 0) AS booked_sales,
        COALESCE(c.cash_from_current_month_orders, 0)
            AS cash_current_orders,
        COALESCE(c.cash_from_prior_orders, 0)
            AS cash_prior_orders,
        COALESCE(c.cash_advance_for_future_orders, 0)
            AS cash_advance_future_orders,
        COALESCE(r.refunds, 0) AS refunds,
        COALESCE(f.fulfillment_cost, 0) AS fulfillment_cost,
        COALESCE(a.marketing_cash, 0) AS marketing_cash,
        COALESCE(p.payment_fees, 0) AS payment_fees,
        COALESCE(x.other_operating_cash, 0)
            AS other_operating_cash
    FROM month_spine m
    LEFT JOIN sales_by_month s USING (month)
    LEFT JOIN cash_by_month c USING (month)
    LEFT JOIN refunds_by_month r USING (month)
    LEFT JOIN fulfillment_by_month f USING (month)
    LEFT JOIN marketing_by_month a USING (month)
    LEFT JOIN fees_by_month p USING (month)
    LEFT JOIN other_by_month x USING (month)
)
SELECT *,
    cash_current_orders + cash_prior_orders
        + cash_advance_future_orders AS total_cash_in,
    refunds + fulfillment_cost + marketing_cash
        + payment_fees + other_operating_cash AS total_cash_out,
    cash_current_orders + cash_prior_orders
        + cash_advance_future_orders
        - refunds - fulfillment_cost - marketing_cash
        - payment_fees - other_operating_cash AS net_operating_cash
FROM reconciled
ORDER BY month;
~~~

Query trên là khung tổng hợp, không tự bảo đảm metric đã khớp sổ cái. Các biểu thức COALESCE về 0 chỉ hợp lệ sau khi xác nhận feed của tháng đã đầy đủ và không có dòng thực sự có nghĩa là không phát sinh; nếu chưa xác nhận completeness, phải giữ NULL/QUALITY HOLD thay vì coi là zero. Cần kiểm tra đơn có nhiều capture, capture bị reversal, refund một phần, phí bị đảo, currency và ngày settlement. Khoản khách trả trước ngày ghi nhận đơn được tách vào cash advance để không bị bỏ khỏi tổng tiền thu. Nếu có giao dịch tiền thu nhưng không gắn được order (ví dụ nạp ví hoặc điều chỉnh thủ công), cần phân loại riêng thay vì bỏ khỏi cash ledger.

## 12. SQL: tạo bridge giữa hai tháng

Sau khi có bảng tổng hợp tháng đã được kiểm tra, có thể pivot hai tháng thành một dòng rồi tính delta. Trong môi trường thật, nên lưu bảng tháng đã reconcile thành một view có lineage và snapshot.

~~~sql
WITH m AS (
    SELECT
        MAX(booked_sales) FILTER (
            WHERE month = DATE '2026-01-01'
        ) AS sales_m1,
        MAX(booked_sales) FILTER (
            WHERE month = DATE '2026-02-01'
        ) AS sales_m2,
        MAX(cash_current_orders) FILTER (
            WHERE month = DATE '2026-01-01'
        ) AS current_cash_m1,
        MAX(cash_current_orders) FILTER (
            WHERE month = DATE '2026-02-01'
        ) AS current_cash_m2,
        MAX(cash_prior_orders) FILTER (
            WHERE month = DATE '2026-01-01'
        ) AS prior_cash_m1,
        MAX(cash_prior_orders) FILTER (
            WHERE month = DATE '2026-02-01'
        ) AS prior_cash_m2,
        MAX(cash_advance_future_orders) FILTER (
            WHERE month = DATE '2026-01-01'
        ) AS advance_cash_m1,
        MAX(cash_advance_future_orders) FILTER (
            WHERE month = DATE '2026-02-01'
        ) AS advance_cash_m2,
        MAX(refunds) FILTER (
            WHERE month = DATE '2026-01-01'
        ) AS refunds_m1,
        MAX(refunds) FILTER (
            WHERE month = DATE '2026-02-01'
        ) AS refunds_m2,
        MAX(fulfillment_cost) FILTER (
            WHERE month = DATE '2026-01-01'
        ) AS fulfillment_m1,
        MAX(fulfillment_cost) FILTER (
            WHERE month = DATE '2026-02-01'
        ) AS fulfillment_m2,
        MAX(marketing_cash) FILTER (
            WHERE month = DATE '2026-01-01'
        ) AS marketing_m1,
        MAX(marketing_cash) FILTER (
            WHERE month = DATE '2026-02-01'
        ) AS marketing_m2,
        MAX(payment_fees) FILTER (
            WHERE month = DATE '2026-01-01'
        ) AS fees_m1,
        MAX(payment_fees) FILTER (
            WHERE month = DATE '2026-02-01'
        ) AS fees_m2,
        MAX(other_operating_cash) FILTER (
            WHERE month = DATE '2026-01-01'
        ) AS other_m1,
        MAX(other_operating_cash) FILTER (
            WHERE month = DATE '2026-02-01'
        ) AS other_m2
    FROM analytics.monthly_cash_reconciliation
    WHERE month IN (DATE '2026-01-01', DATE '2026-02-01')
)
SELECT
    sales_m1, sales_m2,
    current_cash_m2 - current_cash_m1 AS delta_current_cash,
    prior_cash_m2 - prior_cash_m1 AS delta_prior_cash,
    advance_cash_m2 - advance_cash_m1 AS delta_advance_cash,
    -(refunds_m2 - refunds_m1) AS delta_refunds,
    -(fulfillment_m2 - fulfillment_m1) AS delta_fulfillment,
    -(marketing_m2 - marketing_m1) AS delta_marketing,
    -(fees_m2 - fees_m1) AS delta_fees,
    -(other_m2 - other_m1) AS delta_other
FROM m;
~~~

Các cột delta trong bridge dùng quy ước **tác động lên tiền thuần**: khoản thu tăng là dương; khoản chi tăng là âm. Query này giả định mỗi tháng có đúng một dòng trong view reconciliation. Nếu thiếu một tháng, không dùng MAX để che lỗi; phải kiểm tra completeness trước khi pivot.

## 13. Python: dựng bảng tháng và kiểm tra bridge

Đoạn code sau tái tạo đúng fixture ở mục 3. Nó giúp kiểm tra tổng thu, tổng chi, tiền thuần và từng đóng góp bridge.

~~~python
import pandas as pd

monthly = pd.DataFrame([
    {
        "month": "M1",
        "sales": 100,
        "cash_current": 95,
        "cash_prior": 45,
        "cash_advance": 0,
        "refunds": 5,
        "fulfillment": 20,
        "marketing": 10,
        "fees": 5,
        "other": 0,
    },
    {
        "month": "M2",
        "sales": 120,
        "cash_current": 90,
        "cash_prior": 60,
        "cash_advance": 0,
        "refunds": 15,
        "fulfillment": 45,
        "marketing": 40,
        "fees": 10,
        "other": 10,
    },
])

cash_in = ["cash_current", "cash_prior", "cash_advance"]
cash_out = ["refunds", "fulfillment", "marketing", "fees", "other"]

monthly["total_cash_in"] = monthly[cash_in].sum(axis=1)
monthly["total_cash_out"] = monthly[cash_out].sum(axis=1)
monthly["net_cash"] = (
    monthly["total_cash_in"] - monthly["total_cash_out"]
)

assert monthly["sales"].tolist() == [100, 120]
assert monthly["total_cash_in"].tolist() == [140, 150]
assert monthly["total_cash_out"].tolist() == [40, 120]
assert monthly["net_cash"].tolist() == [100, 30]

print(monthly[[
    "month", "sales", "total_cash_in",
    "total_cash_out", "net_cash"
]])
~~~

Bridge từ M1 sang M2:

~~~python
m1 = monthly.set_index("month").loc["M1"]
m2 = monthly.set_index("month").loc["M2"]

bridge = pd.Series({
    "Starting net cash": m1["net_cash"],
    "Current-month collections": (
        m2["cash_current"] - m1["cash_current"]
    ),
    "Prior-period collections": (
        m2["cash_prior"] - m1["cash_prior"]
    ),
    "Customer advances": (
        m2["cash_advance"] - m1["cash_advance"]
    ),
    "Refunds": -(m2["refunds"] - m1["refunds"]),
    "Fulfillment": -(m2["fulfillment"] - m1["fulfillment"]),
    "Marketing": -(m2["marketing"] - m1["marketing"]),
    "Fees": -(m2["fees"] - m1["fees"]),
    "Other operating cash": -(m2["other"] - m1["other"]),
})

ending_net_cash = bridge.sum()
assert ending_net_cash == 30
print(bridge)
print("Ending net cash:", ending_net_cash)
~~~

Nếu assertion thất bại, dừng báo cáo và tìm thành phần bị thiếu, sai dấu hoặc bị tính trùng. Không chỉnh tay con số cuối để ép bridge khớp.

## 14. Phân tích tỷ lệ: chỉ số nào giúp tìm nguyên nhân?

Từ fixture, có thể tính một số tỷ lệ mô tả:

| Tỷ lệ | Tháng 1 | Tháng 2 | Diễn giải ban đầu |
| --- | ---: | ---: | --- |
| Thu cùng tháng / doanh số ghi nhận | 95,0% | 75,0% | Thu tiền từ đơn mới chậm hơn hoặc lệch kỳ hơn. |
| Hoàn tiền / doanh số ghi nhận | 5,0% | 12,5% | Tỷ lệ hoàn tiền cao hơn theo proxy này. |
| Fulfillment cash / doanh số ghi nhận | 20,0% | 37,5% | Chi tiền giao hàng/giá vốn tăng nhanh hơn doanh số. |
| Marketing cash / doanh số ghi nhận | 10,0% | 33,3% | Chi marketing tăng mạnh; cần kiểm tra lịch thanh toán và hiệu quả. |
| Phí / tổng tiền thu | 3,6% | 6,7% | Phí chiếm tỷ trọng tiền thu cao hơn. |

Đây là tỷ lệ giữa hai chỉ tiêu có thể khác grain/thời điểm ghi nhận. Chúng dùng để tạo giả thuyết, không mặc nhiên là unit economics chính thức. Ví dụ refund cash trong tháng có thể liên quan doanh số các tháng trước; refund rate chuẩn cần ghép refund với cohort đơn gốc.

## 15. Phân rã doanh số: số đơn, giá trị đơn và cơ cấu

Doanh số ghi nhận thường có thể phân rã:

\[
\text{Doanh số}=\text{Số đơn hợp lệ}\times\text{Giá trị đơn trung bình}.
\]

Nếu doanh số tăng 20%, cần biết:

- Số đơn tăng do traffic, conversion hay khách quay lại?
- Giá trị đơn trung bình (AOV) tăng do giá, bundle hay sản phẩm đắt hơn?
- Discount có tăng không?
- Tỷ lệ hủy trước ghi nhận có thay đổi không?
- Mix sản phẩm/kênh/khách mới có đổi không?

Ví dụ, doanh số tăng nhờ nhiều đơn giá trị thấp có thể kéo theo phí xử lý, đóng gói và giao hàng tăng. Nếu doanh số tăng do sản phẩm biên lợi nhuận thấp, tiền chi có thể tăng nhanh hơn doanh số. Không thể kết luận điều này nếu chưa có order count, AOV và chi phí ở cùng grain.

## 16. Phân tích chi phí theo đơn và theo kênh

Với từng kênh hoặc sản phẩm, tạo bảng gồm:

- Doanh số ghi nhận.
- Số đơn hợp lệ.
- Tiền thu từ đơn cùng kỳ và tỷ lệ thu.
- Refund theo đơn gốc.
- Giá vốn và chi phí fulfillment.
- Marketing spend và ngày thực trả.
- Phí thanh toán/nền tảng.
- Contribution cash hoặc contribution margin theo định nghĩa rõ.

Không so sánh tổng chi marketing của một kênh với doanh số attribution của kênh khác mà không chuẩn hóa attribution window, refund và thời điểm. Một kênh có ROAS cao vẫn có thể tạo dòng tiền yếu nếu khách thanh toán chậm hoặc đơn hoàn nhiều.

## 17. Cohort thanh toán và tuổi công nợ

Để xác định tiền thu chậm đến từ đâu, nhóm đơn theo tháng ghi nhận (order cohort), sau đó theo dõi phần tiền đã thu ở các mốc thời gian:

| Cohort đơn | Trong tháng đặt | Tháng kế tiếp | Sau 2 tháng | Còn phải thu |
| --- | ---: | ---: | ---: | ---: |
| M1 | 95% | Chưa có dữ liệu | Chưa có dữ liệu | 5% tại thời điểm chốt M1 |
| M2 | 75% | Chưa có dữ liệu | Chưa có dữ liệu | 25% tại thời điểm chốt M2 |

Đây chỉ là tỷ lệ thu trong tháng ghi nhận của fixture, chưa phải vintage curve hoàn chỉnh. Khi có dữ liệu, hãy theo dõi cumulative collection theo D+7, D+30, D+60, tỷ lệ quá hạn, days sales outstanding (DSO) và tỷ lệ write-off. So sánh cohort cùng độ trưởng thành; cohort M2 chưa có đủ thời gian thu tiền nên không thể so sánh trực tiếp với cohort cũ ở D+60.

## 18. Kiểm tra hoàn tiền và chargeback

Refund tăng từ 5 lên 15 là khoản làm tiền thuần giảm 10 trong bridge. Để tìm nguyên nhân, phân nhóm theo:

- Ngày đặt đơn và ngày thực chi refund.
- Lý do: hàng lỗi, giao trễ, đổi ý, sai mô tả, hủy đơn.
- Sản phẩm, nhà cung cấp, kho và đơn vị vận chuyển.
- Kênh bán và phương thức thanh toán.
- Refund toàn phần hay một phần.
- Refund rate theo cohort đơn gốc, không chỉ theo tháng trả tiền.

Tách refund khỏi chargeback và payment reversal. Kiểm tra refund trùng, refund đã phê duyệt nhưng chưa trả, và hoàn tiền được ghi ở tháng khác tháng doanh số. Nếu refund tăng vì một batch lỗi, đây có thể là vấn đề chất lượng/vận hành cần xử lý; nếu do lịch thanh toán dồn kỳ, tác động lên cash tháng có thể không phản ánh tỷ lệ lỗi mới.

## 19. Marketing: chi tiền tăng chưa chứng minh hiệu quả giảm

Chi marketing đã thanh toán tăng 10 lên 40, làm giảm 30 trong bridge. Tuy nhiên, khoản chi có thể bao gồm:

- Ngân sách cho chiến dịch mới.
- Hóa đơn của chiến dịch tháng trước được thanh toán trong tháng này.
- Chiết khấu/credit từ nền tảng quảng cáo được hạch toán khác kỳ.
- Chi phí agency, production hoặc phí nền tảng.
- Chi phí thu hút khách mới và remarketing khách cũ.

Đối chiếu ngày chạy, ngày invoice, ngày paid, campaign ID, channel và attribution window. Tính CAC, payback và contribution margin theo cohort thay vì dùng ROAS ngắn hạn đơn lẻ. Nếu marketing chi trong M2 nhưng doanh thu và tiền thu xuất hiện trong M3, cần xem cohort đủ trưởng thành trước khi đánh giá hiệu quả.

## 20. Cây quyết định điều tra

Một trình tự hữu ích:

1. **Metric có đúng không?** Nếu doanh số/tiền thu/chi phí không khớp nguồn tài chính, xử lý reconciliation trước.
2. **Tiền thu có giảm không?** Nếu thu từ đơn hiện tại giảm, phân tích collection rate, payment failure và aging.
3. **Refund có tăng theo cohort đơn gốc không?** Nếu có, tìm sản phẩm/lý do/kênh gây tăng.
4. **Chi phí giao hàng/giá vốn trên đơn có tăng không?** Nếu có, kiểm tra mix, giá nhà cung cấp, vận chuyển và đơn nhỏ.
5. **Marketing cash tăng do spend mới hay hóa đơn dồn kỳ?** Đối chiếu campaign và invoice.
6. **Cơ cấu đơn/kênh thay đổi không?** Tính contribution theo từng nhóm để xác định nhóm kéo tiền thuần xuống.
7. **Có sự kiện một lần không?** Kiểm tra khoản chi bất thường, điều chỉnh kế toán và timing.

Chỉ sau khi trả lời các câu hỏi này mới nên viết kết luận nguyên nhân chính. Nếu nhiều khoản cùng thay đổi, báo cáo theo đóng góp định lượng và mức độ bằng chứng của từng giả thuyết.

## 21. SQL: phân tích contribution theo kênh mà không nhân bản đơn

Để so sánh kênh, trước tiên tổng hợp payment, refund và fulfillment về một dòng/order. Sau đó mới join với bảng Orders. Query giả định Orders có đúng một dòng/order; nếu nguồn là order lines, phải tổng hợp doanh số về order trước khi join để COUNT và SUM không bị nhân bản. Ví dụ dưới đây dùng doanh số ghi nhận và tiền thu thực tế theo order; các khoản chi được gắn theo order nếu hệ thống có khóa phân bổ.

~~~sql
WITH order_base AS (
    SELECT
        order_id,
        DATE_TRUNC('month', recognized_at)::date AS order_month,
        channel,
        booked_amount
    FROM analytics.orders
    WHERE recognized_at >= DATE '2026-01-01'
      AND recognized_at < DATE '2026-03-01'
      AND status IN ('CONFIRMED', 'FULFILLED')
      AND is_test = FALSE
),
payments_per_order AS (
    SELECT order_id, SUM(amount) AS cash_collected
    FROM analytics.payments
    WHERE event_type = 'CAPTURE'
      AND status = 'SETTLED'
      AND settled_at < TIMESTAMP '2026-04-01'
    GROUP BY order_id
),
refunds_per_order AS (
    SELECT order_id, SUM(amount) AS refund_paid
    FROM analytics.refunds
    WHERE status = 'PAID'
      AND paid_at < TIMESTAMP '2026-04-01'
    GROUP BY order_id
),
fulfillment_per_order AS (
    SELECT order_id, SUM(amount) AS fulfillment_paid
    FROM analytics.fulfillment_cash_costs
    WHERE paid_at < TIMESTAMP '2026-04-01'
    GROUP BY order_id
),
order_level AS (
    SELECT
        o.*,
        COALESCE(p.cash_collected, 0) AS cash_collected,
        COALESCE(r.refund_paid, 0) AS refund_paid,
        COALESCE(f.fulfillment_paid, 0) AS fulfillment_paid
    FROM order_base o
    LEFT JOIN payments_per_order p USING (order_id)
    LEFT JOIN refunds_per_order r USING (order_id)
    LEFT JOIN fulfillment_per_order f USING (order_id)
)
SELECT
    order_month,
    channel,
    COUNT(*) AS orders,
    SUM(booked_amount) AS booked_sales,
    SUM(cash_collected) AS collected_cash,
    SUM(refund_paid) AS refunds,
    SUM(fulfillment_paid) AS fulfillment_cash,
    SUM(cash_collected - refund_paid - fulfillment_paid)
        AS contribution_cash_before_marketing_and_fees
FROM order_level
GROUP BY order_month, channel
ORDER BY order_month, channel;
~~~

Query này xem các đơn của tháng 1–2 và cộng tiền thu/refund/fulfillment tích lũy đến hết ngày 31/03/2026 (điều kiện trước 01/04) để so sánh cohort theo kênh; nó không phải cash flow riêng của tháng đặt đơn. Đây là contribution cash **trước marketing và phí** vì hai khoản đó có thể chỉ có ở cấp campaign/kênh hoặc invoice, không gắn duy nhất với order. Nếu phân bổ, phải nêu quy tắc và kiểm tra tổng phân bổ bằng tổng sổ chi. Không gọi cột contribution ở query này là lợi nhuận ròng.

## 22. Python: tính các tỷ lệ chẩn đoán và đóng góp bridge

Đoạn code sau tái sử dụng DataFrame monthly đã tạo ở mục 13:

~~~python
monthly["collection_rate_current"] = (
    monthly["cash_current"] / monthly["sales"]
)
monthly["refund_to_sales"] = (
    monthly["refunds"] / monthly["sales"]
)
monthly["fulfillment_to_sales"] = (
    monthly["fulfillment"] / monthly["sales"]
)
monthly["marketing_to_sales"] = (
    monthly["marketing"] / monthly["sales"]
)
monthly["net_cash_to_sales"] = (
    monthly["net_cash"] / monthly["sales"]
)

print(monthly[[
    "month",
    "collection_rate_current",
    "refund_to_sales",
    "fulfillment_to_sales",
    "marketing_to_sales",
    "net_cash_to_sales",
]].round(3))

assert monthly["collection_rate_current"].tolist() == [0.95, 0.75]
assert monthly["refund_to_sales"].tolist() == [0.05, 0.125]
assert monthly["marketing_to_sales"].round(3).tolist() == [0.10, 0.333]
~~~

Các tỷ lệ giúp tìm nơi cần điều tra, nhưng không thay thế metric chính thức. Ví dụ net cash / booked sales là 100% ở M1 và 25% ở M2 trong fixture; tỷ lệ này có thể vượt 100% khi thu công nợ cũ nhiều, nên không gọi nó là profit margin.

## 23. Kiểm tra tính đầy đủ và đối chiếu sổ

Một phân tích tài chính đáng tin cần có bước reconciliation độc lập:

1. Tổng tiền capture/settlement đối chiếu với payment provider và bank statement.
2. Tổng refund paid đối chiếu với refund ledger và bank payout.
3. Giá vốn/fulfillment đối chiếu với payable và chứng từ thanh toán.
4. Marketing cash đối chiếu invoice, payment date và tài khoản chi.
5. Phí đối chiếu settlement report; kiểm tra phí bị giữ lại trực tiếp trong payout để không trừ hai lần.
6. Tổng các tháng đối chiếu với general ledger/cash flow report theo cùng phạm vi.
7. Kiểm tra giao dịch pending, reversal, chargeback và khoản không gắn order.

Đặc biệt, nếu payment provider thanh toán theo payout ròng sau khi trừ phí/refund, không được cộng payout ròng vào cash receipts rồi tiếp tục trừ lại phí và refund. Hãy chọn một cách trình bày nhất quán: gross receipts rồi trừ từng khoản, hoặc net settlement rồi chỉ trừ những khoản chưa được netting.

## 24. Mùa vụ, ngày làm việc và sự kiện một lần

So sánh hai tháng liền kề có thể bị ảnh hưởng bởi:

- Tháng có số ngày khác nhau hoặc số ngày làm việc khác nhau.
- Tết, ngày lễ, chương trình sale hoặc thay đổi lịch giao hàng.
- Kỳ thanh toán của nhà cung cấp/đối tác rơi vào một tháng.
- Một đợt nhập hàng lớn hoặc khoản chi marketing trả trước.
- Sự thay đổi chính sách thanh toán, refund hoặc credit.
- Độ trưởng thành của cohort cuối tháng.

Nếu có lịch sử, so sánh tháng 2 với tháng 2 năm trước, cùng số ngày hoạt động, rolling 3 tháng và cùng cohort maturity. Đánh dấu khoản một lần thay vì xóa nó khỏi dữ liệu. Có thể trình bày cả dòng tiền báo cáo và dòng tiền điều chỉnh cho khoản one-off, nhưng phải cho thấy phép điều chỉnh và không thay số báo cáo gốc.

## 25. Hai tháng dữ liệu không đủ để kết luận nhân quả

Bridge giải thích **về mặt số học** khoản nào làm tiền thuần thay đổi. Nó không chứng minh rằng một chiến dịch marketing, thay đổi giá hoặc chính sách thanh toán gây ra thay đổi đó.

Ví dụ, marketing cash tăng 30 đồng thời net cash giảm 70. Không thể suy ra marketing làm net cash giảm 30 theo nghĩa tác động nhân quả nếu chưa biết:

- Chi marketing có tạo thêm đơn và lợi nhuận tương lai hay không.
- Hóa đơn có phải chi cho chiến dịch tháng trước hay không.
- Không chạy chiến dịch thì doanh số/tiền thu sẽ ra sao.
- Có mùa vụ, thay đổi giá, mix khách hàng hoặc thay đổi kênh đồng thời không.

Muốn đánh giá nhân quả, có thể thiết kế thử nghiệm holdout theo khách hàng/khu vực khi phù hợp; hoặc dùng difference-in-differences nếu có nhóm so sánh và giả định xu hướng song song hợp lý. Cần định nghĩa outcome và cửa sổ quan sát đủ dài để phản ánh thanh toán, refund và chi phí.

## 26. Khuyến nghị theo thứ tự ưu tiên

Với fixture, một bản khuyến nghị thận trọng có thể gồm:

| Ưu tiên | Hành động | Lý do | Chỉ số theo dõi |
| --- | --- | --- | --- |
| **1** | Điều tra tỷ lệ thu tiền cùng tháng giảm 95% xuống 75%; phân tích aging và payment failure. | Tiền thu từ đơn tháng hiện tại giảm 5 dù doanh số tăng 20. | Collection rate D+0/D+7/D+30, overdue balance, payment success. |
| **2** | Phân rã refund tăng 5 lên 15 theo cohort, SKU và lý do. | Refund cash tăng thêm 10. | Refund rate theo order cohort, chargeback, defect/delivery reasons. |
| **3** | Kiểm tra giá vốn và fulfillment tăng 20 lên 45. | Đây là khoản outflow tăng thêm 25. | Fulfillment cost/order, shipping subsidy, supplier price, margin by SKU. |
| **4** | Đối chiếu marketing invoice/payment và hiệu quả theo cohort. | Marketing cash tăng thêm 30; chưa biết là spend mới hay timing. | CAC, incremental contribution, payback, cohort collection. |
| **5** | Kiểm tra phí và khoản chi khác. | Phí tăng 5, khoản khác tăng 10. | Fee rate, payout reconciliation, one-off expense register. |

Không tự động cắt marketing chỉ vì đó là khoản bridge âm lớn nhất. Nếu marketing tạo ra khách hàng có giá trị lâu dài, cắt ngay có thể làm giảm tiền thu các tháng tiếp theo. Trước khi thay đổi ngân sách, cần phân tích incremental return và thời gian hoàn vốn.

## 27. Mẫu executive summary cho ban điều hành

> Trong fixture tổng hợp, doanh số ghi nhận tăng 20% từ 100 lên 120 triệu đồng, nhưng tiền thuần hoạt động giảm 70% từ 100 xuống 30 triệu đồng. Tổng tiền thu chỉ tăng 10 triệu đồng (140 lên 150), trong khi tổng tiền chi tăng 80 triệu đồng (40 lên 120). Phần tăng tiền chi chủ yếu đến từ marketing (+30), fulfillment/giá vốn (+25), hoàn tiền (+10), phí (+5) và khoản khác (+10). Tỷ lệ thu từ đơn ghi nhận trong cùng tháng giảm từ 95% xuống 75%, dù thu hồi công nợ cũ tăng 15. Vì vậy, cần ưu tiên kiểm tra collection cohort, refund theo đơn gốc và chi phí giao hàng/marketing theo kênh. Bridge là phân rã kế toán theo dữ liệu giả định, chưa chứng minh nguyên nhân nhân quả; chưa nên quyết định tăng/giảm ngân sách marketing cho tới khi đối chiếu invoice, payment ledger và hiệu quả cohort.

## 28. Các lỗi phân tích thường gặp

1. Gọi doanh số, tiền thu, lợi nhuận và tiền thuần là cùng một metric.
2. So sánh booked sales với cash collected mà không xét thời điểm.
3. Trừ refund theo tháng thanh toán nhưng gắn nó với doanh số tháng hiện tại.
4. Join nhiều bảng một-nhiều rồi cộng doanh số bị nhân bản.
5. Cộng payout ròng rồi tiếp tục trừ phí/refund đã netted.
6. Trộn nhiều currency hoặc timezone.
7. Coi giao dịch pending là settled.
8. Bỏ khoản thu công nợ cũ hoặc khoản chi trả trước.
9. Chia refund cash tháng cho sales tháng và gọi đó là refund rate cohort.
10. Coi marketing cash là chi phí marketing phát sinh cùng tháng.
11. Gọi contribution cash trước marketing là lợi nhuận ròng.
12. Xem hai tháng là đủ để kết luận mùa vụ hoặc xu hướng.
13. Diễn giải bridge như bằng chứng nhân quả.
14. Cắt ngân sách theo khoản chi tăng lớn nhất mà không xem incremental return.
15. Không ghi lại định nghĩa metric, snapshot và giả định reconciliation.

## 29. Checklist trước khi trình bày kết quả

| Hạng mục | Câu hỏi kiểm tra |
| --- | --- |
| **Metric contract** | Doanh số, tiền thu, tiền chi và tiền thuần đã có định nghĩa/đơn vị/kỳ ghi nhận? |
| **Scope** | Phạm vi tài khoản, pháp nhân, kênh và currency có nhất quán? |
| **Grain** | Mỗi bảng đã được tổng hợp đúng grain trước khi join? |
| **Timing** | Order date, recognition date, settlement date, refund paid date và cost paid date đã tách? |
| **Signs** | Thu dương, chi trừ; reversal/refund không bị đếm hai lần? |
| **Reconciliation** | Payment, refund, fees, payable và bank/GL đã đối chiếu? |
| **Bridge** | Tổng các tác động bằng đúng chênh lệch tiền thuần? |
| **Cohorts** | Đã so sánh các cohort cùng độ trưởng thành? |
| **Segments** | Đã phân tích kênh, sản phẩm, khách mới/cũ và order value? |
| **Causality** | Kết luận phân biệt mô tả, accounting bridge và causal effect? |
| **Actions** | Mỗi khuyến nghị có owner, KPI, thời hạn và điều kiện đánh giá lại? |
| **Limitations** | Dữ liệu thiếu, timing, one-off và giả định đã được nêu? |

## 30. Bài tập capstone

Sử dụng fixture tại mục 3, đơn vị triệu đồng. Doanh số ghi nhận tháng 1/2 lần lượt là 100/120; tiền thu từ đơn ghi nhận trong tháng là 95/90; thu hồi công nợ kỳ trước là 45/60; refund là 5/15; fulfillment/giá vốn tiền mặt là 20/45; marketing cash là 10/40; phí là 5/10; chi hoạt động khác là 0/10. Tiền thuần hoạt động bằng tổng tiền thu trừ tổng tiền chi.

1. Giải thích bằng lời sự khác nhau giữa doanh số ghi nhận và tiền thuần hoạt động.
2. Tính tốc độ tăng doanh số từ tháng 1 sang tháng 2.
3. Tính tổng tiền thu và tổng tiền chi của từng tháng.
4. Kiểm tra tiền thuần 100 và 30 có khớp công thức không.
5. Tính mức thay đổi tiền thu, tiền chi và tiền thuần.
6. Dựng bridge từ 100 xuống 30, liệt kê từng tác động.
7. Tính tỷ lệ thu cùng tháng trên doanh số cho hai tháng.
8. Tính tỷ lệ refund cash/doanh số và nêu giới hạn của tỷ lệ này.
9. Tính tỷ lệ fulfillment cash/doanh số và marketing cash/doanh số.
10. Khoản nào có đóng góp âm lớn nhất trong bridge? Vì sao chưa thể kết luận nó là nguyên nhân nhân quả?
11. Nêu ba trường dữ liệu cần có để phân tích độ trễ thanh toán.
12. Vì sao phải tổng hợp Payments và Refunds trước khi join với Orders?
13. Viết SQL tính tiền thu từ đơn tháng hiện tại và công nợ kỳ trước theo tháng.
14. Viết ít nhất ba assertion để kiểm tra bridge trong Python.
15. Đề xuất phân tích refund theo cohort đơn gốc.
16. Nêu hai lý do marketing cash tháng 2 có thể không bằng marketing expense phát sinh tháng 2.
17. Nếu payout đã trừ phí và refund, cần thay đổi reconciliation ra sao?
18. Vì sao không nên kết luận doanh nghiệp có lãi chỉ vì net operating cash vẫn dương?
19. Viết một đoạn executive summary ngắn cho ban điều hành, có giới hạn bằng chứng.
20. Đề xuất ba hành động ưu tiên và KPI tương ứng.

### Tự đối chiếu

1. Doanh số ghi nhận đo giá trị đơn được ghi nhận theo chính sách; tiền thuần hoạt động đo tiền thực thu trừ các khoản chi thực trả trong phạm vi đã định nghĩa. Hai chỉ tiêu khác thời điểm và phạm vi.
2. \((120-100)/100=\boxed{20\%}\).
3. Tháng 1: tiền thu \(95+45=140\), tiền chi \(5+20+10+5+0=40\). Tháng 2: tiền thu \(90+60=150\), tiền chi \(15+45+40+10+10=120\).
4. Tháng 1: \(140-40=\boxed{100}\). Tháng 2: \(150-120=\boxed{30}\).
5. Tiền thu tăng \(150-140=+10\); tiền chi tăng \(120-40=+80\); tiền thuần giảm \(30-100=-70\).
6. Bridge: bắt đầu 100; current collections −5; prior collections +15; refunds −10; fulfillment −25; marketing −30; fees −5; other −10; kết thúc \(\boxed{30}\).
7. Tháng 1: \(95/100=\boxed{95\%}\). Tháng 2: \(90/120=\boxed{75\%}\), giảm 20 điểm phần trăm.
8. Tháng 1: \(5/100=5\%\); tháng 2: \(15/120=12,5\%\). Đây là proxy theo tháng trả tiền, không phải refund rate cohort nếu refund liên quan đơn cũ.
9. Fulfillment: 20% và 37,5%. Marketing: 10% và khoảng 33,3%. Đây là tỷ lệ tiền mặt chi trong tháng trên booked sales, không mặc nhiên là unit cost/margin theo đơn.
10. Marketing có tác động âm lớn nhất, −30. Chưa biết spend là chiến dịch mới hay invoice dồn kỳ; cũng chưa có phản thực tế về doanh số/tiền thu nếu không chạy chiến dịch.
11. order_id, recognized_at/order date, due_at, settled_at và amount/status của từng payment. Có thể thêm customer_id, payment method và aging bucket.
12. Một order có thể có nhiều payment/refund/fee event. Join raw các bảng sẽ nhân dòng order và làm SUM booked_amount bị đếm lặp; tổng hợp về một dòng/order trước khi join.
13. Join Payments với Orders để biết tháng ghi nhận và tháng settlement; dùng conditional aggregation theo việc hai tháng có trùng nhau hay không. Query đầy đủ được minh họa ở mục 11.
14. Ví dụ: tổng tiền thu phải bằng 140 và 150; tổng tiền chi phải bằng 40 và 120; net cash phải bằng 100 và 30; tổng bridge phải bằng 30.
15. Gắn mỗi refund với order_id gốc, nhóm theo order_month, tính tỷ lệ/giá trị refund cumulative ở D+7/D+30/D+60 và so sánh cohort cùng tuổi.
16. Invoice có thể được trả trong tháng 2 dù chiến dịch chạy tháng 1; hoặc chiến dịch chạy tháng 2 nhưng invoice được thanh toán tháng 3. Cần phân biệt campaign date, invoice date và paid date.
17. Dùng payout net làm cash receipt rồi không trừ lại phí/refund đã bị netted; hoặc tái dựng gross settlement và trừ từng thành phần riêng. Đối chiếu payout với bank statement để tránh double count.
18. Net operating cash không bao gồm nhất thiết toàn bộ doanh thu/chi phí dồn tích, thuế, capex, lãi vay và các khoản ngoài phạm vi. Dòng tiền dương không đồng nghĩa lợi nhuận kế toán dương.
19. Cần nêu sales +20%, net operating cash 100→30, receipts +10, outflows +80, các thành phần bridge lớn, tỷ lệ thu cùng tháng 95%→75%, và nhấn mạnh cần xác minh timing/refund/cost trước khi kết luận nhân quả.
20. Ưu tiên điều tra collection aging/payment failure (KPI collection rate D+7/D+30, overdue balance); refund theo cohort/SKU (refund rate, defect/delivery reasons); fulfillment cost/order và marketing incremental contribution/payback. Mỗi hành động cần owner và thời hạn.

## Ghi nhớ

**Doanh số tăng không đồng nghĩa tiền thuần tăng.** Trước khi giải thích, hãy chốt định nghĩa và thời điểm ghi nhận của từng metric. Trong fixture, doanh số tăng 20% từ 100 lên 120, tổng tiền thu tăng 10 từ 140 lên 150, nhưng tiền chi tăng 80 từ 40 lên 120; do đó tiền thuần hoạt động giảm 70 từ 100 xuống 30. Bridge chỉ ra tiền thu từ đơn hiện tại giảm 5, thu công nợ cũ tăng 15, còn refund, fulfillment, marketing, phí và khoản khác làm giảm tổng cộng 80. Đây là phân rã số học trên dữ liệu giả định; nguyên nhân vận hành và tác động nhân quả cần kiểm tra bằng payment/refund/cost ledger, cohort, phân khúc và thiết kế đánh giá phù hợp. Báo cáo tốt phải reconcile với nguồn tài chính, nêu rõ giới hạn và gắn mỗi khuyến nghị với KPI có thể theo dõi.
