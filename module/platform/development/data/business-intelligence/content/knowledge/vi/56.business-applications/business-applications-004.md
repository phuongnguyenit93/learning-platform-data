# Theo dõi hành vi khách hàng, mức giữ chân và giá trị vòng đời

## Mục tiêu bài học

Phân tích hành vi khách hàng giúp doanh nghiệp hiểu khách hàng tìm đến từ đâu, sử dụng sản phẩm hoặc mua hàng như thế nào, có quay lại hay không và tạo ra giá trị kinh tế trong thời gian quan hệ với doanh nghiệp. Một báo cáo chỉ hiển thị tổng doanh thu hoặc tổng số khách hàng thường không trả lời được vì sao khách hàng ngừng mua, nhóm nào có xu hướng quay lại và hoạt động nào đang tạo ra giá trị dài hạn.

Để trả lời các câu hỏi đó, hệ thống BI cần kết hợp dữ liệu sự kiện, giao dịch, khách hàng, sản phẩm, kênh và chiến dịch. Các chỉ số như repeat purchase rate, retention, churn, cohort retention, RFM và Customer Lifetime Value (CLV) phải có định nghĩa, đơn vị, grain và khoảng thời gian rõ ràng. Nếu không, hai nhóm có thể cùng nói về “khách hàng quay lại” nhưng dùng tiêu chí khác nhau.

Bài học này hướng dẫn **theo dõi hành vi khách hàng, mức giữ chân và giá trị vòng đời**. Bạn sẽ xác định câu hỏi nghiệp vụ, thiết kế dữ liệu hành vi, xây mô hình phân tích khách hàng, tính retention và churn, phân tích cohort, phân khúc RFM, ước tính CLV, thiết kế dashboard và chuyển insight thành hành động có thể kiểm chứng.

Sau bài học, bạn có thể:

- Xác định hành vi và giai đoạn vòng đời khách hàng cần theo dõi.
- Thiết kế event data và customer identifier phù hợp.
- Chọn grain cho event, order, customer snapshot và subscription.
- Tính repeat purchase rate, retention, churn, purchase frequency và recency.
- Xây dựng cohort theo signup, first purchase hoặc first product use.
- Đọc retention matrix và nhận biết cohort chưa đủ thời gian quan sát.
- Phân khúc khách hàng bằng RFM và hành vi sản phẩm.
- Phân biệt CLV lịch sử, CLV dự báo, contribution margin và CAC.
- Phân tích customer journey, funnel và kênh thu hút.
- Thiết kế dashboard phục vụ quyết định giữ chân và phát triển khách hàng.
- Kiểm tra chất lượng, quyền riêng tư và giới hạn của dữ liệu hành vi.
- Đánh giá hiệu quả chương trình retention bằng thử nghiệm hoặc nhóm so sánh.

Bài thuộc chương **Ứng dụng nghiệp vụ** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Một doanh nghiệp bán lẻ trực tuyến muốn biết khách hàng mua lần đầu từ kênh nào, bao nhiêu người quay lại trong các tháng tiếp theo và nhóm khách hàng nào tạo ra biên lợi nhuận cao. Sales và Marketing cần một dashboard để xác định nhóm có nguy cơ rời bỏ, lựa chọn chương trình chăm sóc và đánh giá giá trị dài hạn của từng cohort.

## 1. Xác định câu hỏi nghiệp vụ về khách hàng

### 1.1. Theo dõi hành vi để hỗ trợ quyết định nào?

Các câu hỏi thường gặp:

- Khách hàng mới đến từ kênh nào?
- Họ thực hiện hành động đầu tiên nào sau khi đăng ký?
- Bao nhiêu người hoàn tất giao dịch đầu tiên?
- Khách hàng có quay lại mua hoặc sử dụng sản phẩm không?
- Họ quay lại sau bao lâu?
- Nhóm khách hàng nào có tần suất mua cao?
- Nhóm nào có dấu hiệu giảm tương tác?
- Khách hàng có giá trị vòng đời cao đến từ kênh nào?
- Chương trình chăm sóc có cải thiện retention không?
- Khách hàng rời bỏ ở giai đoạn nào của hành trình?

Mỗi câu hỏi cần gắn với một quyết định, ví dụ thay đổi onboarding, điều chỉnh ngân sách acquisition, thiết kế loyalty program hoặc chủ động liên hệ nhóm khách hàng có dấu hiệu giảm hoạt động.

### 1.2. Phân biệt hành vi, kết quả và giá trị

| Nhóm | Ví dụ | Ý nghĩa |
|---|---|---|
| Acquisition | Signup, first purchase, acquisition channel | Khách hàng đến từ đâu |
| Engagement | Session, product use, feature adoption | Khách hàng tương tác ra sao |
| Conversion | Add to cart, checkout, completed order | Khách hàng chuyển sang hành động có giá trị |
| Retention | Repeat purchase, active customer, renewal | Khách hàng tiếp tục quan hệ |
| Churn | Cancellation, lapse, inactivity rule | Khách hàng ngừng hoặc có nguy cơ ngừng |
| Value | Revenue, contribution margin, CLV | Giá trị kinh tế của quan hệ |

Không dùng số lượt truy cập thay cho số khách hàng. Một khách hàng có thể tạo nhiều session và nhiều event.

### 1.3. Xác định đơn vị phân tích

Chọn rõ đối tượng được đếm:

- Customer: một khách hàng đã được nhận diện.
- Account: một tài khoản hoặc tổ chức, phù hợp B2B.
- Household: một hộ gia đình nếu nghiệp vụ quản lý theo hộ.
- Subscription: một hợp đồng hoặc gói đăng ký.
- Session: một phiên tương tác.
- Order: một đơn hàng.
- Event: một sự kiện hành vi.

Ví dụ repeat purchase rate thường đo trên customer, trong khi checkout conversion có thể đo trên session hoặc customer. Không so sánh hai tỷ lệ nếu mẫu số khác nhau.

## 2. Thu thập dữ liệu hành vi khách hàng

### 2.1. Event tracking

Event là bản ghi một hành động xảy ra tại một thời điểm. Ví dụ:

- **page_view**
- **product_view**
- **search**
- **add_to_cart**
- **begin_checkout**
- **purchase**
- **refund**
- **signup**
- **login**
- **feature_used**
- **subscription_renewed**
- **subscription_cancelled**

Tên event phải có glossary, quy ước đặt tên và định nghĩa điều kiện phát sinh. Event purchase chỉ nên phát ra khi giao dịch đạt trạng thái đã thống nhất; không dùng event nhấn nút thanh toán làm bằng chứng giao dịch thành công.

### 2.2. Event schema tối thiểu

Một event record thường có:

| Trường | Mô tả |
|---|---|
| event_id | ID duy nhất để deduplicate |
| event_name | Tên hành động |
| occurred_at | Thời điểm hành động thực sự xảy ra |
| received_at | Thời điểm hệ thống nhận event |
| customer_key | Khóa khách hàng đã được chuẩn hóa hoặc giả danh |
| anonymous_id | ID ẩn danh nếu được phép dùng |
| session_id | ID phiên |
| product_key | Sản phẩm hoặc tính năng liên quan |
| channel/campaign | Nguồn hoặc chiến dịch |
| properties | Thuộc tính bổ sung có schema rõ |

occurred_at và received_at khác nhau khi event đến muộn. Dùng thời điểm nhận thay cho thời điểm hành động có thể làm sai cohort, funnel và thứ tự hành vi.

### 2.3. Kết hợp event với giao dịch

Event data mô tả hành vi tương tác; transaction data là nguồn chuẩn cho đơn hàng, doanh thu, refund và trạng thái thanh toán. Khi đo giá trị khách hàng, ưu tiên nguồn giao dịch đã đối soát.

Không cộng giá trị event purchase với giá trị order table nếu hai nguồn mô tả cùng một giao dịch. Điều này có thể đếm trùng doanh thu.

### 2.4. Consent và mục đích sử dụng

Trước khi thu thập và kết hợp dữ liệu, xác định:

- Mục đích phân tích.
- Cơ sở và trạng thái consent theo chính sách áp dụng.
- Event nào được phép thu thập.
- Thời hạn lưu.
- Ai được truy cập dữ liệu chi tiết.
- Trường nào cần loại bỏ hoặc giả danh.
- Cách xử lý yêu cầu truy cập, chỉnh sửa hoặc xóa dữ liệu theo quy định.

Chỉ thu thập thuộc tính cần thiết cho mục đích đã xác định. Không đưa thông tin cá nhân trực tiếp vào event properties nếu không có nhu cầu và phê duyệt phù hợp.

## 3. Nhận diện khách hàng và chất lượng identity

### 3.1. Customer key

Một người có thể tương tác trên nhiều thiết bị hoặc kênh. Hệ thống cần quy tắc liên kết identity để tránh đếm một người thành nhiều khách hàng hoặc gộp nhầm nhiều người thành một.

Ưu tiên deterministic matching dựa trên identifier được phép và có quy tắc rõ. Probabilistic matching có thể tạo sai liên kết, cần đánh giá rủi ro và không nên dùng cho quyết định có tác động cao nếu chưa được kiểm chứng.

### 3.2. Anonymous và known identity

Một hành trình có thể bắt đầu khi người dùng chưa đăng nhập rồi mới liên kết với customer ID sau signup hoặc login. Cần ghi:

- Thời điểm liên kết.
- Quy tắc ưu tiên identifier.
- Trường hợp nhiều account cùng liên kết.
- Cách xử lý thiết bị dùng chung.
- Cách xử lý identity merge hoặc split.
- Ảnh hưởng tới lịch sử cohort và attribution.

Không tự động gộp mọi anonymous ID có cùng IP hoặc thiết bị thành một khách hàng.

### 3.3. Identity resolution và lịch sử

Khi hai customer key được xác định là cùng một người, việc merge có thể làm thay đổi số khách hàng, first purchase date, cohort và CLV. Cần có audit trail và quy tắc restatement để giải thích chênh lệch lịch sử.

### 3.4. Kiểm tra chất lượng identity

Theo dõi:

- Tỷ lệ event không có customer/session key.
- Tỷ lệ event bị duplicate.
- Tỷ lệ customer có nhiều identity.
- Số lần merge/split.
- Tỷ lệ order không gắn được customer.
- Tỷ lệ identity mapping bị thay đổi sau kỳ báo cáo.

## 4. Mô hình dữ liệu phân tích khách hàng

### 4.1. Chọn grain cho từng bảng

Không nên gom mọi dữ liệu vào một bảng customer lớn. Các bảng có grain khác nhau:

| Bảng | Grain | Nội dung |
|---|---|---|
| Fact Events | Một dòng mỗi event | Hành vi và timestamp |
| Fact Orders | Một dòng mỗi order | Giao dịch cấp đơn |
| Fact Order Lines | Một dòng mỗi order line | Sản phẩm, quantity, margin |
| Fact Subscription Snapshot | Một dòng mỗi account/subscription tại thời điểm snapshot | Trạng thái đăng ký |
| Fact Customer Activity | Một dòng mỗi customer và kỳ | Trạng thái hoạt động theo kỳ |
| Dim Customer | Một dòng mỗi customer version | Thuộc tính khách hàng |
| Dim Date | Một dòng mỗi ngày | Lịch, kỳ, ngày lễ |
| Dim Channel | Một dòng mỗi channel | Kênh acquisition/marketing |
| Bridge Customer Identity | Một dòng mỗi liên kết identity có hiệu lực | Mapping ID |

### 4.2. Customer dimension

Các thuộc tính có thể gồm:

- Customer key.
- Signup date.
- Acquisition channel.
- Customer segment.
- Region hoặc thị trường.
- Ngày bắt đầu và kết thúc hiệu lực nếu dùng SCD Type 2.
- Trạng thái consent hoặc cờ sử dụng dữ liệu theo policy, nếu phù hợp.

Không sao chép PII không cần thiết vào semantic model phục vụ người dùng rộng.

### 4.3. Fact customer activity

Một bảng snapshot theo tháng có thể lưu:

- Customer key.
- Snapshot month.
- Active flag.
- Order count.
- Net revenue.
- Contribution margin.
- Last activity date.
- Recency days.
- Segment.

Phải xác định active có nghĩa là có giao dịch, có đăng nhập, có sử dụng tính năng hay còn subscription hiệu lực. Không trộn các định nghĩa này trong một cột is_active chung.

### 4.4. Relationship và double counting

Khi nối Fact Events với Fact Orders, một customer có nhiều event và nhiều order. Join trực tiếp có thể nhân bản dòng và làm tăng doanh thu giả tạo.

Tổng hợp mỗi fact về grain tương thích trước khi kết hợp, hoặc dùng dimension chung và measure phù hợp. Kiểm tra số dòng và tổng measure trước/sau join.

## 5. Chuẩn hóa các chỉ số hành vi

### 5.1. Active customer

Active customer là khách hàng có ít nhất một hành động đủ điều kiện trong kỳ. Định nghĩa phải ghi rõ hành động nào được tính.

Ví dụ:
- E-commerce: có ít nhất một completed purchase trong kỳ.
- SaaS: có ít nhất một lần sử dụng tính năng cốt lõi.
- Subscription: subscription đang active theo trạng thái hợp đồng.

Login hoặc page view không nhất thiết thể hiện giá trị sử dụng.

### 5.2. Repeat purchase rate

Repeat Purchase Rate = Số khách hàng có từ hai giao dịch đủ điều kiện trở lên trong kỳ / Số khách hàng có ít nhất một giao dịch đủ điều kiện trong kỳ × 100%.

Cần xác định:
- Order nào được tính là giao dịch hợp lệ?
- Refund toàn phần có loại khỏi mẫu không?
- Đếm theo customer hay account?
- Khoảng thời gian quan sát là bao lâu?

### 5.3. Purchase frequency

Purchase Frequency = Số giao dịch đủ điều kiện / Số khách hàng mua hàng trong kỳ.

Đây là số giao dịch trung bình trên mỗi khách hàng mua hàng trong kỳ. Nếu mẫu số là toàn bộ customer base thay vì buyer, chỉ số mang ý nghĩa khác và cần tên khác.

### 5.4. Average order value

AOV = Net Order Revenue / Số đơn hàng hợp lệ.

Ghi rõ net/gross, refund, shipping, tax, currency và trạng thái đơn được tính. AOV cao hơn không tự động đồng nghĩa CLV cao hơn.

### 5.5. Recency

Recency là khoảng thời gian từ lần hoạt động hoặc mua gần nhất đến ngày đánh giá.

Recency = As-of Date − Last Qualifying Activity Date.

Nêu rõ activity nào đủ điều kiện và timezone/date basis. Với subscription, recency có thể không phù hợp nếu khách hàng không cần tương tác thường xuyên để duy trì hợp đồng.

### 5.6. Conversion rate

Conversion Rate = Số đơn vị phân tích đạt bước chuyển đổi / Số đơn vị đủ điều kiện ở bước đầu × 100%.

Đơn vị có thể là session, user hoặc customer. Cần định nghĩa cửa sổ thời gian, thứ tự event và cách xử lý nhiều lần thử.

## 6. Đo lường retention

### 6.1. Retention là gì?

Retention đo tỷ lệ khách hàng tiếp tục có hành vi hoặc trạng thái được xem là còn hoạt động sau một khoảng thời gian. Định nghĩa phụ thuộc mô hình kinh doanh.

- E-commerce: khách hàng mua lại trong kỳ.
- SaaS: khách hàng tiếp tục dùng sản phẩm hoặc subscription.
- Subscription: hợp đồng còn hiệu lực hoặc được gia hạn.
- B2B: account tiếp tục hoạt động theo tiêu chí quan hệ đã thống nhất.

### 6.2. Period retention

Một cách tính phổ biến:

Period Retention Rate = Số khách hàng của nhóm ban đầu còn hoạt động trong kỳ / Số khách hàng của nhóm ban đầu × 100%.

Cần nói rõ mẫu số cố định là cohort ban đầu hay số khách hàng active đầu kỳ. Hai cách trả lời hai câu hỏi khác nhau.

### 6.3. Classic retention và rolling retention

- Classic/period retention: khách hàng có hoạt động trong đúng kỳ được đo.
- Rolling retention: khách hàng có hoạt động trong kỳ đo hoặc bất kỳ thời điểm nào sau kỳ đó, theo quy tắc đã chọn.

Với rolling retention, một người quay lại sau thời gian im lặng vẫn có thể được tính là retained. Không so trực tiếp hai phương pháp mà không đổi nhãn.

### 6.4. Customer retention và revenue retention

Customer retention đo số khách hàng tiếp tục quan hệ. Revenue retention đo doanh thu định kỳ được giữ lại.

Với subscription:
- Gross Revenue Retention (GRR) thường loại phần doanh thu mới và không tính expansion.
- Net Revenue Retention (NRR) có thể tính cả expansion, contraction và churn của nhóm khách hàng đầu kỳ.

Cần thống nhất treatment của upgrade, downgrade, discount và currency. Một tổ chức có thể giữ được số khách hàng nhưng mất doanh thu nếu khách hàng giảm gói.

### 6.5. Repeat purchase khác retention

Repeat purchase rate đo khách hàng mua nhiều lần trong cửa sổ quan sát. Retention cohort đo khách hàng quay lại trong các kỳ sau mốc bắt đầu. Một khách hàng có thể mua hai lần trong tháng đầu nhưng không quay lại ở các tháng sau.

## 7. Phân tích cohort

### 7.1. Cohort là gì?

Cohort là nhóm khách hàng có chung một mốc bắt đầu hoặc đặc điểm trong cùng khoảng thời gian. Ví dụ:

- Signup cohort: nhóm đăng ký trong cùng tháng.
- First purchase cohort: nhóm mua lần đầu trong cùng tháng.
- First use cohort: nhóm bắt đầu sử dụng tính năng trong cùng tuần.

Chọn cohort anchor theo câu hỏi nghiệp vụ. Muốn đo khả năng quay lại mua hàng, first purchase cohort thường phù hợp hơn signup cohort.

### 7.2. Retention matrix

Một cohort table thường có:
- Rows: cohort month.
- Columns: số kỳ kể từ cohort start (Month 0, Month 1, Month 2...).
- Cells: retained customers hoặc retention percentage.

Ví dụ dữ liệu giả lập:

| Cohort | Month 0 | Month 1 | Month 2 | Month 3 |
|---|---:|---:|---:|---:|
| Jan | 100% | 40% | 30% | 25% |
| Feb | 100% | 45% | 32% | — |
| Mar | 100% | 42% | — | — |
| Apr | 100% | — | — | — |

Dấu — nghĩa là chưa đủ thời gian quan sát, không phải retention bằng 0%.

### 7.3. Cohort size và retention formula

Cohort Size = Số customer duy nhất có cohort anchor trong kỳ.

Retention tại kỳ n = Số customer thuộc cohort có qualifying activity ở kỳ n / Cohort Size × 100%.

Với Month 0, tỷ lệ thường là 100% nếu cohort được tạo từ chính hành vi activity đó và dữ liệu đầy đủ.

### 7.4. SQL ví dụ tính cohort retention

Ví dụ dưới đây dùng cú pháp PostgreSQL. Điều chỉnh hàm ngày theo warehouse thực tế. Giả định fact_orders có một dòng ở grain order, customer_id đã được chuẩn hóa, và chỉ tính đơn completed.

~~~sql
WITH completed_orders AS (
    SELECT customer_id, order_id, order_date
    FROM fact_orders
    WHERE order_status = 'completed'
      AND customer_id IS NOT NULL
),
first_purchase AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', MIN(order_date))::date AS cohort_month
    FROM completed_orders
    GROUP BY customer_id
),
activity_months AS (
    SELECT DISTINCT
        customer_id,
        DATE_TRUNC('month', order_date)::date AS activity_month
    FROM completed_orders
),
cohort_activity AS (
    SELECT
        f.cohort_month,
        a.activity_month,
        (
            EXTRACT(YEAR FROM AGE(a.activity_month, f.cohort_month)) * 12
            + EXTRACT(MONTH FROM AGE(a.activity_month, f.cohort_month))
        )::int AS months_since_cohort,
        COUNT(DISTINCT a.customer_id) AS active_customers
    FROM first_purchase f
    JOIN activity_months a
      ON a.customer_id = f.customer_id
    GROUP BY
        f.cohort_month,
        a.activity_month
),
cohort_size AS (
    SELECT cohort_month, COUNT(*) AS cohort_customers
    FROM first_purchase
    GROUP BY cohort_month
)
SELECT
    ca.cohort_month,
    ca.months_since_cohort,
    cs.cohort_customers,
    ca.active_customers,
    ROUND(
        100.0 * ca.active_customers
        / NULLIF(cs.cohort_customers, 0),
        1
    ) AS retention_pct
FROM cohort_activity ca
JOIN cohort_size cs
  ON cs.cohort_month = ca.cohort_month
ORDER BY ca.cohort_month, ca.months_since_cohort;
~~~

Truy vấn là ví dụ nền tảng. Trong môi trường thật cần thêm giới hạn kỳ, timezone, quy tắc refund/cancel, deduplication và điều kiện dữ liệu hoàn chỉnh. Nếu bảng nguồn ở grain order line, phải bảo đảm không đếm trùng customer khi tổng hợp.

### 7.5. Cách diễn giải cohort

- So sánh các cohort ở cùng tuổi cohort, ví dụ Month 1 với Month 1.
- Không so Month 1 của cohort mới với Month 6 của cohort cũ.
- Xem cohort size trước khi diễn giải phần trăm.
- Kiểm tra mùa vụ và campaign acquisition.
- Ghi ngày dữ liệu đầy đủ đến đâu.
- Phân biệt retention thấp do chất lượng acquisition với vấn đề onboarding hoặc sản phẩm.

## 8. Đo churn và trạng thái không hoạt động

### 8.1. Churn trong subscription

Với customer/account churn:

Customer Churn Rate = Số customer churn trong kỳ / Số customer active đầu kỳ × 100%.

Cần xác định churn event là cancellation có hiệu lực, hợp đồng hết hạn không gia hạn hay một trạng thái khác. Nếu khách hàng tạm dừng và quay lại, chính sách cần quy định cách tính.

### 8.2. Revenue churn

Revenue churn đo phần doanh thu recurring bị mất từ nhóm khách hàng đầu kỳ. GRR và NRR cần có định nghĩa về expansion, contraction, churn, reactivation và one-time fee.

Không dùng công thức customer churn để tính revenue churn.

### 8.3. Churn trong mô hình non-contractual

Với bán lẻ, khách hàng có thể im lặng vài tháng rồi quay lại. Không có cancellation event rõ ràng, vì vậy “không mua trong 90 ngày” thường là inactivity rule hoặc churn proxy, không phải sự thật chắc chắn rằng khách hàng đã rời bỏ.

Chọn inactivity threshold dựa trên chu kỳ mua tự nhiên, phân phối thời gian giữa các lần mua và đặc thù sản phẩm. Ví dụ sản phẩm mua hàng tuần có thể dùng ngưỡng khác sản phẩm mua hàng năm.

### 8.4. Early warning

Có thể theo dõi:
- Recency tăng bất thường.
- Purchase frequency giảm.
- Session hoặc feature usage giảm.
- Ticket khiếu nại tăng.
- Subscription sắp hết hạn.
- Cart abandonment tăng.
- Refund hoặc return tăng.

Các dấu hiệu là tín hiệu cần điều tra, không phải bằng chứng chắc chắn một customer sẽ churn.

### 8.5. Reactivation

Reactivation đo khách hàng quay lại sau một khoảng thời gian không hoạt động theo rule đã định. Cần ghi inactivity window, qualifying event và cohort reactivation để tránh tính một khách hàng nhiều lần không nhất quán.

## 9. Phân khúc khách hàng bằng RFM

### 9.1. Ba thành phần RFM

- **Recency (R):** lần mua hoặc hoạt động đủ điều kiện gần nhất cách ngày đánh giá bao lâu.
- **Frequency (F):** số giao dịch đủ điều kiện trong cửa sổ quan sát.
- **Monetary (M):** doanh thu hoặc tốt hơn là contribution margin trong cửa sổ đó.

RFM giúp mô tả hành vi gần đây, tần suất và giá trị giao dịch. Nó không phải mô hình dự báo CLV.

### 9.2. Cách tính và chấm điểm

1. Chọn as-of date.
2. Chọn observation window, ví dụ 12 tháng.
3. Tính Recency, Frequency và Monetary theo customer.
4. Chia từng phân phối thành nhóm hoặc percentile.
5. Gán điểm theo quy tắc nhất quán.
6. Tạo segment có ý nghĩa hành động.

Với Recency, ít ngày hơn thường được chấm điểm cao hơn. Với Frequency và Monetary, giá trị cao hơn thường được chấm điểm cao hơn. Có thể dùng quintile 1–5 nhưng cần công bố chiều điểm.

### 9.3. Ví dụ phân khúc

| Segment minh họa | Đặc điểm | Hành động có thể thử |
|---|---|---|
| Champions | Mua gần đây, thường xuyên, margin cao | Loyalty, ưu tiên dịch vụ |
| Loyal | Mua đều, giá trị ổn định | Cross-sell phù hợp |
| Potential loyalists | Mới mua và có dấu hiệu quay lại | Onboarding, nhắc mua hợp lý |
| At risk | Từng mua thường xuyên nhưng recency tăng | Khảo sát, chăm sóc có chọn lọc |
| Hibernating | Lâu không mua, frequency thấp | Thử chiến dịch win-back chi phí thấp |
| New customers | Vừa có giao dịch đầu tiên | Hướng dẫn và trải nghiệm sau mua |

Tên segment và điều kiện phải được tổ chức định nghĩa. Không lấy tên gọi phổ biến làm tiêu chuẩn cố định.

### 9.4. Lưu ý khi dùng RFM

- Một đơn hàng lớn không nhất thiết là khách hàng trung thành.
- Monetary theo revenue có thể ưu tiên khách hàng có doanh thu cao nhưng margin thấp.
- Nhóm nhỏ có thể có percentile không ổn định.
- So sánh RFM giữa thị trường hoặc loại sản phẩm cần chuẩn hóa.
- Khách hàng mới chưa có đủ thời gian để được đánh giá Frequency.
- Không dùng segment để phân biệt đối xử hoặc áp dụng chính sách trái quy định.

## 10. Giá trị vòng đời khách hàng (CLV)

### 10.1. CLV là gì?

Customer Lifetime Value (CLV hoặc LTV) là giá trị kinh tế dự kiến hoặc đã ghi nhận từ mối quan hệ với khách hàng trong một khoảng thời gian. Tổ chức phải nói rõ đang đo doanh thu, gross profit hay contribution margin, và có trừ chi phí acquisition hay chưa.

CLV không phải tổng doanh thu khách hàng trong tháng hiện tại và cũng không đồng nghĩa với số tiền đã thu được.

### 10.2. Historical value và predictive CLV

- **Historical customer value:** tổng doanh thu hoặc contribution margin đã phát sinh trong cửa sổ quan sát.
- **Predictive CLV:** giá trị kỳ vọng trong tương lai dựa trên xác suất khách hàng còn hoạt động, hành vi mua và margin dự kiến.

Historical value mô tả quá khứ. Predictive CLV phụ thuộc mô hình và giả định; cần backtest và theo dõi sai số dự báo.

### 10.3. Contribution margin

Khi có thể, dùng contribution margin thay vì doanh thu thuần đơn thuần. Margin cần phản ánh chi phí biến đổi liên quan như giá vốn, fulfillment, payment fee, discount, return/refund và chi phí phục vụ biến đổi theo chính sách Finance.

Không tự trừ cùng một khoản chi phí ở nhiều bước.

### 10.4. Mô hình đơn giản

Một xấp xỉ có thể dùng cho mô hình non-contractual:

Expected Customer Contribution
= Contribution Margin per Order
× Expected Orders per Active Period
× Expected Active Periods.

Net CLV có thể được định nghĩa là Expected Customer Contribution trừ CAC và các chi phí được chọn theo policy.

Công thức này đơn giản hóa churn, thời điểm dòng tiền, tăng trưởng chi tiêu và sự khác biệt giữa các cohort. Chỉ dùng khi giả định phù hợp và ghi rõ.

### 10.5. Predictive CLV có chiết khấu

Một dạng tổng quát:

\[
CLV_{\text{gross}} =
\sum_{t=1}^{T}
\frac{P(\text{active at }t)\times E(\text{contribution margin}_t)}
{(1+d)^t}
\]

Trong đó:
- \(T\): chân trời dự báo.
- \(P(\text{active at }t)\): xác suất còn hoạt động ở kỳ \(t\).
- \(E(\text{contribution margin}_t)\): margin kỳ vọng ở kỳ đó.
- \(d\): tỷ lệ chiết khấu theo kỳ.

Nếu định nghĩa net CLV sau acquisition cost, trừ CAC theo cách tính nhất quán. Nếu CAC được phân bổ theo kỳ hoặc phát sinh ở thời điểm khác, cần phản ánh thời điểm dòng tiền phù hợp.

### 10.6. So sánh CLV và CAC

CLV/CAC thường được dùng như chỉ số tham khảo cho hiệu quả acquisition. Cần bảo đảm:
- CLV và CAC cùng cohort hoặc cùng population.
- Cùng currency và khoảng thời gian.
- CLV dựa trên margin hay revenue được ghi rõ.
- CAC gồm những chi phí nào.
- Chân trời dự báo và giả định churn được công bố.

Không so CLV dự báo 5 năm với CAC chỉ gồm một chiến dịch ngắn hạn mà không giải thích phạm vi.

### 10.7. Dự báo và kiểm định

Theo dõi:
- CLV dự báo theo cohort.
- CLV thực tế tích lũy sau 3/6/12 tháng.
- Sai số dự báo.
- Calibration của xác suất retention.
- Khác biệt giữa channel, segment và thị trường.
- Độ nhạy khi thay đổi churn, margin hoặc discount rate.

Mô hình CLV cần được cập nhật và kiểm định theo thời gian. Không giữ nguyên hệ số khi hành vi khách hàng hoặc kinh tế đơn vị thay đổi.

## 11. Phân tích customer journey và funnel

### 11.1. Customer journey

Một hành trình đơn giản có thể gồm:

Awareness → Visit → Signup → Product/Service Use → First Purchase → Repeat Purchase → Loyalty/Advocacy.

Không phải mọi ngành đều có cùng journey. Với B2B, có thể cần account, lead, opportunity, contract, onboarding và renewal.

### 11.2. Funnel conversion

Ví dụ funnel e-commerce:

| Bước | Đơn vị đếm | Ví dụ |
|---|---|---:|
| Product view | Customer có view | 10.000 |
| Add to cart | Customer có add | 2.500 |
| Begin checkout | Customer có checkout | 1.500 |
| Purchase | Customer có completed order | 900 |

Nếu mẫu số dùng customer duy nhất ở từng bước, conversion view-to-purchase = 900 / 10.000 = 9%. Nếu dùng session, tỷ lệ sẽ khác. Cần ghi rõ cửa sổ thời gian và thứ tự event.

### 11.3. Drop-off

Drop-off tại bước i = Số đơn vị ở bước i nhưng không chuyển sang bước tiếp theo theo quy tắc đã định.

Một khách hàng có thể quay lại và hoàn tất sau đó. Cần định nghĩa attribution window, session boundary và việc có cho phép bỏ qua bước hay không.

### 11.4. Journey path

Phân tích chuỗi hành động có thể phát hiện:
- Bước onboarding bị bỏ qua.
- Feature được dùng trước khi mua.
- Kênh hỗ trợ có liên hệ với retention.
- Trang sản phẩm có tỷ lệ thoát cao.
- Hành vi trước cancellation.

Các path phổ biến là mô tả dữ liệu quan sát. Chúng không tự chứng minh rằng một bước gây ra chuyển đổi hoặc churn.

## 12. Phân tích acquisition channel và cohort value

### 12.1. Acquisition channel

Theo dõi channel gắn với customer acquisition hoặc first purchase theo định nghĩa đã thống nhất. Lưu source, medium, campaign, referral và attribution window nếu được phép.

### 12.2. Attribution rule

Các cách attribution phổ biến:
- First touch: kênh đầu tiên được ghi nhận.
- Last touch: kênh cuối cùng trước conversion.
- Multi-touch: phân bổ credit cho nhiều điểm chạm theo mô hình.

Attribution là quy tắc phân bổ credit, không tự chứng minh tác động nhân quả của kênh. Tracking loss, consent, cross-device identity và campaign tagging có thể làm sai kết quả.

### 12.3. So sánh channel bằng CLV

Có thể so:
- CAC theo channel.
- First purchase conversion.
- Repeat purchase rate.
- Retention theo cohort.
- Contribution margin tích lũy.
- Predictive CLV.
- CLV/CAC.

So sánh trên cohort có cùng độ tuổi quan sát. Cohort mới có ít thời gian tạo margin hơn cohort cũ; không xếp hạng CLV tích lũy của chúng như thể cùng cửa sổ.

## 13. Thiết kế dashboard theo dõi khách hàng

### 13.1. Trang tổng quan

Có thể gồm:
- New customers.
- Active customers theo định nghĩa.
- Repeat purchase rate.
- Retention theo cohort.
- Churn hoặc inactivity proxy.
- Contribution margin.
- CLV/CAC theo cohort/channel.
- Data As Of và quality warning.

### 13.2. Trang cohort

Hiển thị:
- Cohort anchor.
- Cohort size.
- Retention matrix.
- Retention curve.
- Bộ lọc channel, product và region.
- Cảnh báo cohort chưa đủ tuổi quan sát.

### 13.3. Trang phân khúc

Hiển thị:
- RFM segment size.
- Revenue và contribution margin.
- Retention và repeat purchase.
- Recency distribution.
- Movement giữa các segment theo kỳ.
- Hành động chăm sóc đang chạy.

### 13.4. Trang journey/funnel

Hiển thị:
- Các bước funnel.
- Conversion giữa các bước.
- Drop-off.
- Thời gian giữa các bước.
- Filter theo channel, device, product và cohort.

Ghi rõ đơn vị đếm và attribution window.

### 13.5. Trang CLV

Hiển thị:
- Historical contribution value.
- Predictive CLV.
- CAC.
- CLV/CAC.
- Cohort maturity.
- Model version và ngày dự báo.
- Prediction error hoặc calibration indicator.

Không trộn CLV dự báo và realized margin trong cùng một KPI card mà không có nhãn phân biệt.

## 14. Chất lượng dữ liệu và quản trị

### 14.1. Các lỗi dữ liệu phổ biến

- Duplicate event hoặc order.
- Event đến muộn hoặc sai thứ tự.
- Customer ID không ổn định.
- Identity merge sai.
- Consent không được áp dụng.
- Refund/cancel không cập nhật.
- Timezone và date basis không thống nhất.
- Bot hoặc internal traffic.
- Campaign tag thiếu hoặc sai.
- Subscription status cập nhật trễ.
- Customer bị đếm nhiều lần do join fanout.

### 14.2. Kiểm soát chất lượng

Thiết lập test:
- event_id duy nhất.
- Event name nằm trong taxonomy.
- occurred_at hợp lệ.
- customer_key có thể liên kết theo policy.
- Order key duy nhất ở grain quy định.
- Refund không vượt logic giao dịch nếu policy không cho phép.
- Identity mapping có hiệu lực hợp lệ.
- Cohort size và active customer không âm hoặc vượt giới hạn hợp lý.
- Retention rate được tính trong miền hợp lệ theo định nghĩa.
- CLV không trộn currency hoặc kỳ.

### 14.3. Quyền truy cập và bảo vệ dữ liệu

- Ưu tiên customer key giả danh trong semantic model.
- Giới hạn quyền xem event-level hoặc transaction-level.
- Mask/ẩn trường nhận dạng trực tiếp khi không cần.
- Phân quyền export.
- Ghi audit truy cập dữ liệu chi tiết.
- Áp dụng retention và deletion policy.
- Không dùng dữ liệu nhạy cảm để phân khúc hoặc targeting ngoài mục đích được phép.

### 14.4. Metric governance

Mỗi metric cần owner, definition, formula, grain, filter, date basis, source, effective date và version. Khi thay đổi inactivity threshold hoặc cohort anchor, phải ghi version vì kết quả retention lịch sử có thể thay đổi.

## 15. Chuyển insight thành hành động và đánh giá hiệu quả

### 15.1. Từ segment đến giả thuyết

Ví dụ:
- Nhóm mới mua lần đầu có retention Month 1 thấp.
- Giả thuyết: hướng dẫn sau mua chưa đủ rõ.
- Hành động: thử onboarding message hoặc hướng dẫn sử dụng.
- Kết quả mong đợi: tăng tỷ lệ mua lại hoặc sử dụng tính năng cốt lõi.

Không mặc định gửi discount cho mọi nhóm có retention thấp. Cần hiểu nguyên nhân và chi phí incentive.

### 15.2. Thiết kế thử nghiệm

Nếu phù hợp:
1. Xác định population đủ điều kiện.
2. Chọn treatment và control group.
3. Ngẫu nhiên hóa nếu có thể và hợp lệ.
4. Chọn primary metric trước khi chạy.
5. Đặt observation window.
6. Theo dõi guardrail như refund, complaint hoặc margin.
7. Phân tích kết quả và độ bất định.
8. Chỉ mở rộng khi có bằng chứng phù hợp.

Không thử nghiệm với nhóm hoặc dữ liệu bị hạn chế theo chính sách.

### 15.3. Đo uplift

Uplift = Outcome rate của treatment − Outcome rate của control.

Ví dụ treatment repeat purchase rate 24%, control 20%, uplift quan sát là +4 điểm phần trăm. Cần kiểm tra cỡ mẫu, randomization, contamination và khoảng tin cậy trước khi kết luận.

### 15.4. Theo dõi sau hành động

Ghi:
- Segment và population được tác động.
- Hành động/campaign.
- Thời điểm.
- Cost và incentive.
- Primary metric.
- Guardrail metrics.
- Kết quả theo cohort.
- Quyết định tiếp tục, điều chỉnh hay dừng.

## 16. Ví dụ thực hành: retention cohort và CLV

### 16.1. Cohort retention

Một cohort có 100 khách hàng mua lần đầu trong tháng 1. Số khách hàng có completed purchase trong các kỳ:

| Kỳ | Khách hàng active | Retention |
|---|---:|---:|
| Month 0 | 100 | 100% |
| Month 1 | 40 | 40% |
| Month 2 | 30 | 30% |
| Month 3 | 25 | 25% |

Retention Month 2 = 30 / 100 × 100% = 30%.

Đây là period retention theo completed purchase trong đúng tháng. Một khách hàng không mua ở Month 1 nhưng mua lại Month 2 vẫn được tính ở Month 2. Nếu dùng rolling retention, kết quả sẽ khác.

### 16.2. Xấp xỉ contribution value

Giả định cho một customer thuộc nhóm phân tích:

- Contribution margin trung bình mỗi order: 180.000 VND.
- Số order kỳ vọng mỗi active month: 1,4.
- Expected active lifetime: 8 tháng.
- CAC: 250.000 VND.

Contribution mỗi active month = 180.000 × 1,4 = 252.000 VND.

Expected contribution trước CAC, chưa chiết khấu = 252.000 × 8 = 2.016.000 VND.

Net CLV đơn giản sau CAC = 2.016.000 − 250.000 = 1.766.000 VND.

Đây là mô hình xấp xỉ không chiết khấu, giả định margin và tần suất ổn định trong 8 tháng. Nó không phải CLV dự báo đã được kiểm định.

### 16.3. Xấp xỉ có chiết khấu

Nếu giả định khách hàng tạo ra contribution 252.000 VND vào cuối mỗi tháng trong 8 tháng và discount rate là 1% mỗi tháng (chưa mô hình hóa xác suất rời bỏ riêng cho từng kỳ), giá trị hiện tại của 8 khoản margin xấp xỉ 1.928.223 VND:

\[
PV = \sum_{t=1}^{8}\frac{252.000}{(1+0,01)^t}
\]

Sau đó trừ CAC 250.000 VND, net CLV có chiết khấu xấp xỉ 1.678.223 VND. Đây vẫn là phép tính minh họa với dòng margin giả định chắc chắn trong 8 kỳ. Trong mô hình đầy đủ, nên dùng xác suất active riêng theo từng kỳ thay vì giả định khách hàng chắc chắn hoạt động đủ 8 tháng.

### 16.4. Diễn giải

- Retention Month 1 là 40%; cần xem cohort khác có cùng acquisition mix không.
- Retention giảm qua các tháng, nhưng cohort mới chưa có đủ kỳ quan sát không được coi là churn bằng 100%.
- Net CLV xấp xỉ 1,766 triệu VND sau CAC theo giả định đã nêu.
- Cần kiểm tra CLV theo channel, contribution margin và cohort maturity trước khi quyết định tăng ngân sách acquisition.
- Không dùng một cohort nhỏ để khẳng định chính sách mới hiệu quả.

## 17. Checklist triển khai phân tích khách hàng

### Business definition

- [ ] Câu hỏi và quyết định cần hỗ trợ được xác định.
- [ ] Customer/account và đơn vị đếm được thống nhất.
- [ ] Active, retained, churned và reactivated có định nghĩa.
- [ ] Cohort anchor và observation window được ghi.
- [ ] Metric owner và version có sẵn.

### Data and identity

- [ ] Event taxonomy và schema được tài liệu hóa.
- [ ] occurred_at và received_at được phân biệt.
- [ ] Event và order được deduplicate.
- [ ] Identity resolution có quy tắc và audit.
- [ ] Transaction source được đối soát.
- [ ] Consent, access và retention policy được áp dụng.

### Metrics and analysis

- [ ] Retention method được ghi rõ.
- [ ] Cohort size và cohort maturity được hiển thị.
- [ ] Churn rule phù hợp mô hình kinh doanh.
- [ ] RFM window và scoring direction rõ.
- [ ] CLV phân biệt historical/predictive, margin/revenue và CAC.
- [ ] Attribution rule và limitation được ghi.
- [ ] So sánh cùng tuổi cohort và cùng currency.

### Dashboard and action

- [ ] Dashboard có Data As Of và quality status.
- [ ] Funnel nêu đơn vị đếm và attribution window.
- [ ] CLV dự báo có model version và assumption.
- [ ] Segment gắn với hành động cụ thể.
- [ ] Experiment có control, primary metric và guardrail.
- [ ] Kết quả và giới hạn được review với owner.

## 18. Bài tập thực hành

Dùng tình huống doanh nghiệp bán lẻ trực tuyến ở phần mở đầu.

### Bài 1 — Chọn metric theo câu hỏi

Chọn metric phù hợp cho các câu hỏi: khách hàng quay lại mua, khách hàng còn subscription, người dùng bỏ checkout và giá trị kinh tế dự kiến của một cohort. Giải thích mẫu số và grain.

### Bài 2 — Thiết kế event schema

Đề xuất schema cho event purchase và refund. Phân biệt event time, received time, customer key, order key và event ID.

### Bài 3 — Mô hình dữ liệu

Thiết kế các fact/dimension cần có để phân tích first purchase, repeat purchase, cohort retention và contribution margin. Nêu grain và khóa.

### Bài 4 — Tính cohort retention

Một cohort có 200 khách hàng. Month 1 có 70 khách hàng mua lại, Month 2 có 54, Month 3 có 40. Tính retention từng kỳ và giải thích dấu hiệu cần xem thêm.

### Bài 5 — Phân tích RFM

Một customer có lần mua gần nhất cách ngày đánh giá 12 ngày, có 5 đơn trong 12 tháng và contribution margin 3,6 triệu VND. Mô tả cách xếp RFM và dữ liệu cần có để so sánh với các customer khác.

### Bài 6 — Tính CLV đơn giản

Dùng margin 180.000 VND/order, 1,4 order/active month, lifetime 8 tháng và CAC 250.000 VND. Tính contribution trước CAC và net CLV đơn giản. Nêu ít nhất ba giả định.

### Bài 7 — Diễn giải channel

Channel A có CAC thấp nhưng cohort mới chỉ quan sát được 1 tháng; Channel B có CAC cao hơn nhưng cohort đã quan sát 12 tháng. Nêu cách so sánh công bằng và các chỉ số bổ sung.

### Bài 8 — Đánh giá retention campaign

Treatment group có repeat purchase 24%, control group 20%. Tính uplift điểm phần trăm và nêu thông tin cần kiểm tra trước khi kết luận campaign hiệu quả.

## 19. Gợi ý tự đối chiếu

### Bài 1

- Mua lại: repeat purchase rate hoặc cohort purchase retention.
- Còn subscription: subscription/customer retention theo trạng thái hợp đồng.
- Bỏ checkout: checkout abandonment hoặc funnel drop-off với session/customer và cửa sổ thời gian rõ.
- Giá trị cohort: historical contribution value hoặc predictive CLV, nêu rõ định nghĩa.

### Bài 2

purchase cần event_id, customer_key, order_id, occurred_at, received_at, currency, amount và status theo policy. refund cần refund_id/event_id, order_id, customer_key, refund amount, currency, occurred_at và reason code. Giao dịch chuẩn vẫn cần đối soát với order/finance source.

### Bài 3

Có thể dùng Fact Events ở grain event, Fact Orders ở grain order, Fact Order Lines ở grain order line, Fact Customer Activity ở grain customer-period, Dim Customer, Dim Date, Dim Product, Dim Channel và Bridge Customer Identity. Nêu rõ cách liên kết và tránh join fanout.

### Bài 4

- Month 1 = 70 / 200 = 35%.
- Month 2 = 54 / 200 = 27%.
- Month 3 = 40 / 200 = 20%.

Cần xem cohort acquisition channel, seasonality, order eligibility, refund, sample size và dữ liệu có hoàn chỉnh không. Period retention không yêu cầu khách hàng phải active ở tất cả các tháng trước đó.

### Bài 5

Recency = 12 ngày; Frequency = 5 đơn trong cửa sổ 12 tháng; Monetary = 3,6 triệu VND contribution margin trong cùng cửa sổ. Chấm điểm cần phân phối R/F/M của population, as-of date và scoring direction. Không thể gọi segment Champions hay At risk chỉ từ một customer nếu chưa có ngưỡng và peer group.

### Bài 6

Contribution mỗi active month = 180.000 × 1,4 = 252.000 VND. Contribution 8 tháng = 252.000 × 8 = 2.016.000 VND. Net CLV đơn giản = 2.016.000 − 250.000 = 1.766.000 VND. Giả định: margin ổn định, tần suất ổn định, lifetime 8 tháng hợp lý, không chiết khấu, CAC được đo đúng population và không trừ trùng chi phí.

### Bài 7

Chờ hoặc chuẩn hóa theo cùng tuổi cohort; so sánh CAC, first purchase conversion, Month 1 retention, contribution margin tích lũy cùng kỳ và predictive CLV đã kiểm định. Ghi attribution rule, seasonality, campaign mix và sample size. Không xếp hạng realized CLV tích lũy của cohort 1 tháng với cohort 12 tháng.

### Bài 8

Uplift = 24% − 20% = +4 điểm phần trăm. Cần kiểm tra randomization, sample size, confidence interval, treatment contamination, thời gian quan sát, chi phí incentive, margin, refund và guardrail trước khi mở rộng.

## Ghi nhớ để áp dụng

Phân tích khách hàng phải bắt đầu từ định nghĩa nghiệp vụ và đơn vị đếm. Event, order, customer, account và subscription có grain khác nhau; identity resolution, consent, event time và nguồn giao dịch ảnh hưởng trực tiếp đến kết quả. Hãy xây event taxonomy, customer model và metric catalogue trước khi tính retention hoặc CLV.

Retention cần cohort anchor, observation window và mẫu số rõ. Churn trong subscription khác inactivity proxy của bán lẻ. RFM mô tả recency, frequency và monetary; CLV cần phân biệt giá trị lịch sử với dự báo, doanh thu với contribution margin và gross với net sau CAC. So sánh cohort ở cùng tuổi và ghi các giả định.

Dashboard cần hiển thị cohort size, freshness, định nghĩa metric và giới hạn dữ liệu. Insight chỉ trở thành giá trị khi được chuyển thành hành động có owner và được đánh giá bằng thử nghiệm hoặc nhóm so sánh phù hợp. Không coi tương quan hành vi là quan hệ nhân quả và không dùng dữ liệu khách hàng ngoài mục đích được phép.

Trước khi công bố phân tích, hãy xác nhận: **customer được nhận diện theo quy tắc nào? event và giao dịch đã được đối soát chưa? retention/churn có định nghĩa và cửa sổ rõ không? cohort đã đủ tuổi quan sát chưa? CLV dùng margin, CAC và giả định nào? insight dẫn tới hành động nào và kết quả được kiểm chứng ra sao?**
