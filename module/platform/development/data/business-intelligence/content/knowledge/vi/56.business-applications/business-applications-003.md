# Phân tích hiệu quả tiếp thị, chi phí thu hút và chuyển đổi

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Xây dựng mô hình đo lường hiệu quả tiếp thị từ chi phí, lượt tiếp cận, tương tác, lead, cơ hội đến khách hàng.
2. Phân biệt các chỉ số reach, impression, click, conversion, CAC, CPA, ROAS và ROI.
3. Xác định grain và khóa cho dữ liệu quảng cáo, web analytics, CRM, đơn hàng và chi phí.
4. Chuẩn hóa định nghĩa chuyển đổi, khách hàng mới, doanh thu được ghi nhận và chi phí thu hút.
5. Phân tích phễu chuyển đổi theo kênh, chiến dịch, phân khúc và thời gian.
6. Tính CAC, conversion rate, ROAS và ROI với mẫu số, phạm vi chi phí và attribution phù hợp.
7. Phân tích cohort, độ trễ chuyển đổi và hiệu quả theo vòng đời khách hàng.
8. Nhận diện giới hạn của last-click attribution và phân biệt attribution với incrementality.
9. Thiết kế dashboard tiếp thị có thể hỗ trợ quyết định phân bổ ngân sách.
10. Kiểm tra chất lượng dữ liệu, đối soát nguồn và diễn giải kết quả đúng mức độ tin cậy.

## 1. Vì sao phải đo hiệu quả tiếp thị?

Một chiến dịch có nhiều lượt hiển thị hoặc nhiều lượt nhấp chưa chắc tạo ra khách hàng có giá trị. Một kênh có CAC thấp cũng chưa chắc hiệu quả nếu khách hàng nhanh chóng rời bỏ, giá trị đơn hàng thấp hoặc chi phí phục vụ cao. Ngược lại, một chiến dịch có chi phí trên lead cao có thể tạo ra khách hàng doanh nghiệp với giá trị vòng đời lớn.

Phân tích hiệu quả tiếp thị giúp doanh nghiệp trả lời:

- Ngân sách đang được chi cho kênh, chiến dịch và phân khúc nào?
- Người tiếp cận có chuyển thành lead, cơ hội và khách hàng không?
- Điểm rơi lớn nhất của phễu nằm ở bước nào?
- Chi phí thu hút một khách hàng mới là bao nhiêu?
- Doanh thu được quy gán cho chiến dịch có đủ bù chi phí không?
- Kênh nào tạo ra khách hàng có chất lượng và giá trị dài hạn tốt?
- Thay đổi ngân sách có thực sự tạo thêm chuyển đổi hay chỉ dịch chuyển attribution?

Trong module BUSINESS_INTELLIGENCE, mục tiêu là **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Bài học này áp dụng các nguyên tắc đó vào marketing analytics để biến dữ liệu chiến dịch thành quyết định có thể kiểm chứng.

## 2. Mô hình phễu tiếp thị và chuyển đổi

Một phễu tham khảo:

~~~mermaid
flowchart TD
    A[Reach / Audience] --> B[Impression]
    B --> C[Visit / Click]
    C --> D[Engaged Session]
    D --> E[Lead / Signup]
    E --> F[Qualified Lead]
    F --> G[Opportunity]
    G --> H[New Customer]
    H --> I[Repeat / Retention]
~~~

Không phải doanh nghiệp nào cũng có đủ mọi bước. E-commerce có thể đi từ product view tới add-to-cart, checkout và purchase. B2B có thể có MQL, SQL, opportunity, proposal và closed-won. Cần mô hình hóa theo quy trình bán hàng thực tế.

### 2.1. Định nghĩa các bước

| Bước | Ý nghĩa | Ví dụ sự kiện |
|---|---|---|
| Reach | Số người/tài khoản được tiếp cận theo định nghĩa nền tảng | Reach reported |
| Impression | Số lần nội dung được hiển thị | Ad impression |
| Click | Lượt nhấp vào quảng cáo/liên kết | Ad click |
| Visit | Phiên truy cập hoặc landing page view | Session / page view |
| Engagement | Tương tác đáp ứng điều kiện đã định nghĩa | Engaged session |
| Lead | Người để lại thông tin hoặc đăng ký | Form submit |
| Qualified Lead | Lead đạt tiêu chí chất lượng | MQL/SQL |
| Opportunity | Cơ hội bán hàng được CRM xác nhận | Opportunity created |
| New Customer | Khách hàng mới theo quy tắc doanh nghiệp | First qualifying purchase |
| Retained/Repeat Customer | Khách quay lại hoặc còn hoạt động | Repeat purchase/renewal |

Reach, impression và click thường đến từ nền tảng quảng cáo. Lead và opportunity thường đến từ CRM. Customer và revenue cần đối chiếu với hệ thống đơn hàng hoặc Finance. Không cộng trực tiếp các số này nếu khác định nghĩa hoặc khác phạm vi.

### 2.2. Conversion rate phải có bước đầu và bước cuối

Không có một conversion rate chung cho mọi báo cáo. Luôn ghi rõ:

\[
\text{Conversion Rate}_{A\rightarrow B}
=\frac{\text{Số đối tượng đạt bước B}}
{\text{Số đối tượng đủ điều kiện ở bước A}}\times 100\%
\]

Ví dụ:

- Click-to-visit rate = visits / clicks.
- Visit-to-lead rate = leads / eligible visits.
- Lead qualification rate = qualified leads / leads.
- Opportunity win rate = closed-won opportunities / closed opportunities.
- Lead-to-customer rate = new customers / leads thuộc cùng cohort và cửa sổ quan sát.

Mẫu số cần phản ánh tập đối tượng đủ điều kiện. Không lấy số lead tạo trong tháng chia cho số khách hàng mua trong cùng tháng nếu các khách hàng đó đến từ lead của nhiều tháng trước.

### 2.3. Định nghĩa chuyển đổi chính và phụ

Một chiến dịch có thể ghi nhận nhiều conversion event:

- Primary conversion: purchase, signed contract hoặc qualified lead.
- Secondary conversion: newsletter signup, product view, add-to-cart hoặc download.

Không cộng các conversion khác loại thành một tổng rồi gọi là “số khách hàng”. Một người có thể tạo nhiều event hoặc nhiều đơn. Hãy nêu rõ chỉ số đếm người, session, event, lead hay transaction.

## 3. Chuẩn hóa bộ chỉ số tiếp thị

### 3.1. Reach, impression và frequency

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Reach | Số người/tài khoản duy nhất được nền tảng ước tính đã tiếp cận | Độ phủ |
| Impression | Tổng số lần quảng cáo được hiển thị | Khối lượng hiển thị |
| Frequency | Impression / Reach | Số lần hiển thị trung bình trên mỗi đối tượng được tiếp cận |
| CPM | Cost / Impression × 1.000 | Chi phí cho 1.000 lần hiển thị |

Reach có thể là số ước tính và không đồng nhất giữa các nền tảng. Không cộng reach của nhiều nền tảng để ra tổng reach duy nhất nếu không có cơ chế deduplicate cross-platform.

### 3.2. Click và traffic

| Chỉ số | Công thức | Lưu ý |
|---|---|---|
| CTR | Clicks / Impressions × 100% | Xác định click loại nào |
| CPC | Ad Spend / Clicks | Không đồng nhất với cost per visit |
| Landing Page View Rate | Landing page views / Clicks | Phản ánh khả năng tải trang sau click |
| Bounce/Engagement Rate | Theo định nghĩa analytics đang dùng | Phải ghi rõ phiên bản định nghĩa |

Clicks có thể gồm nhiều loại tương tác. Nếu nền tảng cung cấp outbound clicks, link clicks và all clicks, cần chọn một loại phù hợp và ghi rõ trong metric contract.

### 3.3. Lead và chi phí

| Chỉ số | Công thức | Ý nghĩa |
|---|---|---|
| Cost per Lead (CPL) | Marketing Cost / Leads | Chi phí tạo một lead |
| Cost per Qualified Lead | Marketing Cost / Qualified Leads | Chi phí tạo lead đạt chuẩn |
| Lead Qualification Rate | Qualified Leads / Leads | Chất lượng lead theo tiêu chí |
| Cost per Acquisition (CPA) | Cost / Số hành động chuyển đổi được định nghĩa | Chi phí trên một hành động |
| Customer Acquisition Cost (CAC) | Chi phí thu hút / Số khách hàng mới được thu hút | Chi phí để có khách hàng mới |

CPA và CAC không mặc định giống nhau. CPA có thể đo một purchase, signup hoặc lead; CAC đo khách hàng mới theo định nghĩa đã được doanh nghiệp phê duyệt.

### 3.4. Doanh thu và hiệu quả chi tiêu

**Return on Ad Spend (ROAS):**

\[
\text{ROAS}=\frac{\text{Doanh thu được quy gán cho quảng cáo}}
{\text{Chi phí quảng cáo}}
\]

ROAS = 4,0x nghĩa là mỗi 1 đồng chi phí quảng cáo được gắn với 4 đồng doanh thu theo mô hình attribution đã chọn. Đây không phải lợi nhuận.

**Marketing ROI:**

\[
\text{Marketing ROI}=
\frac{\text{Lợi nhuận đóng góp tăng thêm}-\text{Chi phí marketing}}
{\text{Chi phí marketing}}\times 100\%
\]

Đây là một cách định nghĩa ROI khi đo lợi nhuận đóng góp tăng thêm. Doanh nghiệp có thể dùng định nghĩa khác, nhưng phải ghi rõ numerator, denominator, chi phí được tính và cách xác định incremental impact.

### 3.5. CAC theo phạm vi chi phí

CAC chỉ có ý nghĩa khi xác định rõ chi phí bao gồm:

- Media/ad spend.
- Agency và production cost.
- Marketing tools và platform fees.
- Chi phí nhân sự marketing được phân bổ.
- Chi phí sự kiện, nội dung và hoạt động acquisition.
- Chi phí sales được phân bổ nếu doanh nghiệp dùng blended Sales & Marketing CAC.

Hai chỉ số thường gặp:

- **Paid media CAC:** chỉ tính chi phí quảng cáo trả phí.
- **Blended CAC:** tổng chi phí Sales & Marketing được xác định chia cho số khách hàng mới trong cùng phạm vi.

Không so sánh paid media CAC của một công ty với blended CAC của công ty khác mà không chuẩn hóa phạm vi.

## 4. Xác định grain và mô hình dữ liệu

Marketing analytics thường kết hợp dữ liệu có grain rất khác nhau. Đây là nguồn gây double count phổ biến.

### 4.1. Các fact table thường gặp

| Bảng | Grain gợi ý | Khóa/thuộc tính quan trọng |
|---|---|---|
| Fact Ad Performance | Một dòng theo ngày, platform, campaign, ad group, ad, placement | date, campaign_id, ad_id |
| Fact Web Events | Một dòng mỗi event | event_id, anonymous_id/user_id, event_time |
| Fact Sessions | Một dòng mỗi session | session_id, visitor_id, source/medium |
| Fact Leads | Một dòng mỗi lead | lead_id, created_at, lead_status |
| Fact Opportunities | Một dòng mỗi opportunity hoặc mỗi stage change tùy mục đích | opportunity_id, stage, changed_at |
| Fact Orders | Một dòng mỗi order | order_id, customer_id, order_date, status |
| Fact Order Lines | Một dòng mỗi dòng hàng | order_line_id, order_id, product_id |
| Fact Marketing Cost | Một dòng mỗi khoản chi hoặc daily campaign cost | cost_id, campaign_id, cost_date |
| Fact Touchpoints | Một dòng mỗi touchpoint được ghi nhận | touchpoint_id, person/key, timestamp, channel |

Không join Fact Ad Performance ngày-campaign với Fact Orders theo campaign_id rồi cộng spend và revenue trên kết quả đã nhân dòng. Trước khi kết hợp, xác định grain và aggregate từng fact về grain chung phù hợp.

### 4.2. Dimension dùng chung

- Dim Date.
- Dim Channel.
- Dim Campaign.
- Dim Platform.
- Dim Geography.
- Dim Product.
- Dim Customer/Account.
- Dim Device.
- Dim Creative/Content.

Dimension cần có key ổn định, mô tả và quy tắc lịch sử. Nếu tên campaign hoặc owner thay đổi, quyết định có cần lưu lịch sử bằng Slowly Changing Dimension hay không.

### 4.3. Mô hình dữ liệu tham khảo

~~~mermaid
flowchart TD
    D[Dim Date] --> A[Fact Ad Performance]
    C[Dim Campaign] --> A
    CH[Dim Channel] --> A
    D --> W[Fact Web Events / Sessions]
    CH --> W
    D --> L[Fact Leads]
    C --> L
    D --> O[Fact Opportunities]
    D --> S[Fact Orders]
    CU[Dim Customer] --> S
    P[Dim Product] --> S
    D --> M[Fact Marketing Cost]
    C --> M
    CH --> M
    T[Fact Touchpoints] --> CU
    C --> T
~~~

Sơ đồ là khung logic. Quan hệ thực tế cần dựa trên khóa và grain; không nối các fact trực tiếp chỉ vì chúng có cùng campaign name.

### 4.4. Tổng hợp fact trước khi kết hợp

Chi phí quảng cáo thường có nhiều dòng theo ngày/campaign/ad; attributed revenue có nhiều dòng theo conversion/touchpoint. Nếu join hai bảng chi tiết trực tiếp bằng campaign_id, mỗi khoản chi có thể bị lặp theo số conversion và mỗi conversion có thể bị lặp theo số dòng chi phí.

Hãy tổng hợp từng fact về cùng grain trước khi join:

~~~sql
WITH spend_by_campaign_month AS (
  SELECT
    DATE_TRUNC(cost_date, MONTH) AS month,
    campaign_id,
    channel_id,
    SUM(cost_vnd) AS spend_vnd
  FROM mart.marketing_cost
  GROUP BY month, campaign_id, channel_id
),
attributed_revenue_by_campaign_month AS (
  SELECT
    DATE_TRUNC(conversion_date, MONTH) AS month,
    campaign_id,
    channel_id,
    SUM(attributed_revenue_vnd) AS attributed_revenue_vnd
  FROM mart.conversion_attribution
  GROUP BY month, campaign_id, channel_id
)
SELECT
  s.month,
  s.campaign_id,
  s.channel_id,
  s.spend_vnd,
  COALESCE(a.attributed_revenue_vnd, 0) AS attributed_revenue_vnd,
  SAFE_DIVIDE(
    a.attributed_revenue_vnd,
    s.spend_vnd
  ) AS roas
FROM spend_by_campaign_month AS s
LEFT JOIN attributed_revenue_by_campaign_month AS a
  ON a.month = s.month
 AND a.campaign_id = s.campaign_id
 AND a.channel_id = s.channel_id;
~~~

Truy vấn giả định attributed_revenue_vnd đã được phân bổ theo attribution model và mỗi dòng mang phần doanh thu được ghi công cho touchpoint tương ứng. Nếu dữ liệu attribution lưu toàn bộ conversion value trên mọi touchpoint thay vì fractional credit, cần áp dụng trọng số attribution trước khi SUM. Nếu một campaign có conversion nhưng không có spend trong kỳ, cần truy vấn riêng để phát hiện thay vì để LEFT JOIN từ spend làm mất conversion đó.

## 5. Quản lý campaign, channel và UTM

### 5.1. Chuẩn hóa taxonomy

Nên có quy ước cho:

- source: nền tảng hoặc nguồn giới thiệu.
- medium: paid_search, paid_social, email, organic, referral.
- campaign: tên/mã chiến dịch có cấu trúc.
- content: creative hoặc biến thể.
- term: keyword hoặc nhóm nhắm chọn nếu phù hợp.

Ví dụ UTM:

~~~text
utm_source=search_platform
utm_medium=paid_search
utm_campaign=2026q1_brand_awareness
utm_content=creative_video_a
utm_term=brand_keyword
~~~

Không đặt tên campaign tự do theo từng người. Dùng campaign_id ổn định và bảng mapping để xử lý đổi tên, viết hoa/thường, dấu cách và chiến dịch được đồng bộ từ nhiều nền tảng.

### 5.2. Quy tắc channel mapping

Ví dụ:

| Raw source/medium | Channel chuẩn |
|---|---|
| search_platform / cpc | Paid Search |
| social_network / paid_social | Paid Social |
| company_newsletter / email | Email |
| search_engine / organic | Organic Search |
| partner_site / referral | Referral |
| Direct / none | Direct |

Mapping phải có owner, ngày hiệu lực và thứ tự ưu tiên. Không suy diễn Paid Search chỉ từ tên nguồn nếu medium bị thiếu hoặc UTM sai.

### 5.3. Xử lý UTM thiếu hoặc sai

- Gán Unknown/Unclassified khi không đủ bằng chứng.
- Không tự gán mọi traffic thiếu UTM thành Direct.
- Theo dõi tỷ lệ UTM missing theo campaign và source.
- Tách internal traffic, bot và test traffic.
- Duy trì mapping lịch sử để báo cáo các kỳ trước không đổi bất ngờ.

## 6. Đo phễu chuyển đổi

### 6.1. Xác định đơn vị đếm

Ở mỗi bước, chọn đơn vị phù hợp:

- Impression: số lần hiển thị.
- Click: số lượt click.
- Session: phiên truy cập.
- Lead: số lead duy nhất.
- Opportunity: số cơ hội duy nhất.
- Customer: số khách hàng mới duy nhất.
- Order: số đơn hàng đủ điều kiện.

Không lấy event count làm customer count. Một khách có thể mở nhiều phiên, gửi form nhiều lần và tạo nhiều đơn.

### 6.2. Ví dụ phễu theo cohort

Giả sử một cohort lead được tạo trong tháng 1:

| Bước | Số lượng |
|---|---:|
| Leads created | 1.000 |
| Qualified leads | 400 |
| Opportunities | 160 |
| New customers | 40 |

Tỷ lệ:

- Lead qualification rate = 400 / 1.000 = **40%**.
- Qualified lead to opportunity = 160 / 400 = **40%**.
- Opportunity to customer = 40 / 160 = **25%**.
- Lead-to-customer conversion = 40 / 1.000 = **4%**.

Các tỷ lệ trên dùng cùng cohort và cùng cửa sổ quan sát. Nếu cohort chưa đủ thời gian chuyển đổi, conversion rate cuối phễu sẽ bị thấp giả tạo.

### 6.3. Phân tích điểm rơi

So sánh tỷ lệ qua các bước theo:

- Channel/source/medium.
- Campaign và creative.
- Geography và customer segment.
- Device và landing page.
- Product hoặc offer.
- Lead source và sales team.

Nếu Paid Social có nhiều lead nhưng qualification rate thấp, vấn đề có thể nằm ở audience, thông điệp hoặc form. Nếu qualified lead tốt nhưng opportunity win rate thấp, cần xem thêm quy trình Sales, giá, sản phẩm và thời gian phản hồi. Không mặc định mọi vấn đề sau lead đều do Marketing.

## 7. Tính CAC, CPA, ROAS và ROI

### 7.1. Ví dụ CAC

Trong một kỳ, doanh nghiệp chi:

| Khoản chi | Giá trị |
|---|---:|
| Paid media | 120 triệu |
| Agency/production | 20 triệu |
| Marketing tools | 10 triệu |
| Chi phí marketing phân bổ khác | 10 triệu |
| **Tổng chi phí acquisition** | **160 triệu** |

Doanh nghiệp có 80 khách hàng mới đủ điều kiện trong cùng phạm vi:

\[
\text{Blended CAC}=160.000.000/80=2.000.000\text{ VND}
\]

Paid media CAC nếu chỉ dùng 120 triệu:

\[
120.000.000/80=1.500.000\text{ VND}
\]

Hai con số đều có thể hữu ích nhưng trả lời câu hỏi khác nhau. Khi báo cáo, đặt tên rõ Paid Media CAC và Blended CAC.

### 7.2. Ví dụ ROAS

Nếu doanh thu được quy gán theo attribution model là 640 triệu và paid media spend là 120 triệu:

\[
\text{ROAS}=640/120\approx 5,33x
\]

ROAS 5,33x không có nghĩa doanh nghiệp lãi 5,33 lần. Cần trừ giá vốn, fulfillment, discount, refund, agency, nhân sự và các chi phí liên quan để hiểu lợi nhuận.

### 7.3. Ví dụ contribution và ROI

Giả sử 640 triệu doanh thu attribution có gross margin 40%, tạo ra 256 triệu gross profit. Nếu chi phí marketing được tính là 160 triệu:

\[
\text{Contribution after marketing}=256-160=96\text{ triệu}
\]

\[
\text{ROI proxy}=(256-160)/160=60\%
\]

Đây chỉ là chỉ số proxy trên doanh thu được attribution, chưa chứng minh 256 triệu gross profit là incremental. Nếu muốn đo ROI nhân quả, cần ước lượng phần lợi nhuận tăng thêm do marketing tạo ra so với tình huống không chạy hoạt động đó.

### 7.4. Payback period và LTV:CAC

Với mô hình subscription hoặc mua lặp lại, CAC nên được xem cùng:

- Gross margin contribution theo khách hàng.
- Retention/churn.
- Repeat purchase.
- Customer Lifetime Value (LTV/CLV).
- CAC payback period.

LTV:CAC chỉ có ý nghĩa khi LTV và CAC dùng cùng cohort, cùng định nghĩa margin, cùng currency và phạm vi chi phí. Không so sánh LTV revenue với CAC đầy đủ rồi gọi đó là tỷ lệ lợi nhuận.

## 8. Attribution: doanh thu được ghi công cho kênh nào?

Một khách hàng có thể tương tác với nhiều kênh trước khi mua:

1. Xem video quảng cáo.
2. Tìm kiếm thương hiệu.
3. Đọc email.
4. Nhấp quảng cáo retargeting.
5. Mua hàng trực tiếp.

Attribution model quyết định cách phân bổ conversion value cho các touchpoint. Nó là quy tắc ghi công, không tự chứng minh kênh nào đã tạo ra chuyển đổi theo quan hệ nhân quả.

### 8.1. Một số mô hình attribution

| Mô hình | Cách phân bổ | Hạn chế |
|---|---|---|
| First-touch | 100% cho touchpoint đầu tiên | Bỏ qua ảnh hưởng các bước sau |
| Last-touch | 100% cho touchpoint cuối | Bỏ qua hoạt động tạo nhận biết và nuôi dưỡng |
| Linear | Chia đều cho các touchpoint | Giả định mọi touchpoint có đóng góp bằng nhau |
| Time-decay | Touchpoint gần conversion nhận trọng số cao hơn | Phụ thuộc decay window |
| Position-based | Trọng số cao cho điểm đầu/cuối, phần còn lại chia giữa | Tỷ trọng là giả định |
| Data-driven | Dùng dữ liệu/mô hình để ước lượng phân bổ | Phụ thuộc dữ liệu, thuật toán và khả năng giải thích |

### 8.2. Window và identity resolution

Attribution cần công bố:

- Click-through window.
- View-through window.
- Lookback period.
- Quy tắc cross-device.
- Cách nối anonymous visitor với known customer.
- Cách xử lý nhiều người dùng chung thiết bị.
- Consent và giới hạn tracking.

Nếu không nối được touchpoint với customer một cách hợp lệ, không tự suy diễn danh tính. Báo cáo cần hiển thị phần Unknown/Unattributed.

### 8.3. So sánh nhiều mô hình

Một dashboard có thể trình bày first-touch, last-touch và position-based song song để cho thấy mức độ nhạy của kết quả với giả định. Không chọn mô hình làm kênh thắng chỉ vì nó tạo ROAS cao nhất.

### 8.4. Attribution khác incrementality

Attribution trả lời: “Theo quy tắc ghi công, conversion được phân bổ cho kênh nào?”

Incrementality trả lời: “Nếu không có hoạt động marketing này, có bao nhiêu conversion hoặc lợi nhuận sẽ không xảy ra?”

Các cách ước lượng incrementality:

- Randomized holdout/control group.
- Geo experiments.
- Audience split tests.
- Conversion lift studies.
- Marketing mix modeling ở cấp tổng hợp.

Thiết kế thử nghiệm cần hạn chế contamination, chọn outcome trước khi chạy và xác định sample size, thời gian, guardrail. Không diễn giải tương quan trước/sau thành tác động nhân quả nếu chưa kiểm soát yếu tố khác.

## 9. Cohort và độ trễ chuyển đổi

### 9.1. Cohort acquisition

Nhóm khách hàng theo thời điểm họ trở thành lead hoặc khách hàng mới:

- Lead cohort month.
- First purchase cohort.
- First paid subscription cohort.

Theo dõi conversion sau 7, 30, 60 hoặc 90 ngày tùy chu kỳ bán hàng. Cửa sổ phải đủ dài để các cohort có thể so sánh.

### 9.2. Conversion lag

Một chiến dịch B2B có thể mất nhiều tuần từ lead tới closed-won. Nếu so sánh doanh thu cùng tháng với spend cùng tháng, chi phí và conversion không cùng cohort.

Nên báo cáo:

- Lead created date.
- Opportunity created date.
- Closed-won date.
- First order date.
- Conversion lag distribution.

Khi cần đánh giá hiệu quả chiến dịch theo cohort, gắn customer/opportunity về cohort nguồn theo attribution rule và theo dõi kết quả đến cùng maturity window.

### 9.3. Retention và giá trị sau thu hút

Một kênh có thể tạo khách hàng mua một lần, trong khi kênh khác tạo khách hàng mua lặp lại. Đánh giá CAC cùng retention, repeat rate, gross margin và refund giúp tránh tối ưu cho số khách mới nhưng bỏ qua chất lượng.

## 10. Thiết kế dashboard marketing performance

Dashboard nên được tổ chức theo câu hỏi quyết định, không chỉ theo danh sách metric.

### 10.1. Trang tổng quan điều hành

Hiển thị:

- Spend và budget utilization.
- New customers.
- Blended/Paid Media CAC.
- Revenue theo attribution model.
- ROAS.
- Conversion rate theo phễu.
- Freshness và data quality status.

### 10.2. Trang phễu chuyển đổi

Hiển thị:

- Impression → Click → Visit → Lead → Qualified Lead → Customer.
- Conversion rate giữa từng bước.
- Volume và drop-off.
- Phân tích theo channel/campaign/device.
- Cohort và conversion lag.

### 10.3. Trang hiệu quả kênh và chiến dịch

Hiển thị:

- Spend, CPC, CPL, CPA, CAC.
- Attributed revenue và ROAS.
- New customers và qualified lead rate.
- Trend theo thời gian.
- So sánh campaign cùng mục tiêu và cùng maturity window.

### 10.4. Trang chất lượng dữ liệu và attribution

Hiển thị:

- UTM completeness.
- Unattributed conversion share.
- Duplicate event/lead rate.
- Missing campaign mapping.
- Data freshness.
- Attribution model và lookback window đang áp dụng.
- Chênh lệch giữa ad platform, CRM, order system và Finance.

### 10.5. Quy tắc thiết kế

- Nêu định nghĩa và đơn vị ngay cạnh KPI.
- Tách attributed revenue khỏi recognized revenue.
- Tách CAC trả phí khỏi blended CAC.
- Hiển thị kỳ, timezone, data-as-of và attribution model.
- Dùng cùng màu/nhãn cho trạng thái đạt, cảnh báo và thiếu dữ liệu.
- Cho phép drill từ tổng xuống campaign nhưng không làm thay đổi grain ngầm.
- Không dùng pie chart quá nhiều khi cần so sánh nhiều campaign.
- Không xếp hạng kênh chỉ theo ROAS nếu chưa xem margin và incremental impact.

## 11. Kiểm tra chất lượng dữ liệu marketing

### 11.1. Các lỗi thường gặp

| Lỗi | Hậu quả | Kiểm tra |
|---|---|---|
| UTM thiếu hoặc sai | Gán sai channel/campaign | Missing rate, mapping coverage |
| Event duplicate | Click/lead/purchase tăng giả | Event ID uniqueness, idempotency |
| Lead trùng | CAC/CPL thấp giả tạo | Lead deduplication và identity rule |
| Campaign đổi tên | Trend bị chia thành nhiều campaign | Stable campaign ID |
| Currency khác nhau | Spend và revenue không so sánh được | Currency code và FX policy |
| Refund chưa trừ | Revenue/ROAS cao giả tạo | Refund/credit note linkage |
| Timezone khác | Conversion rơi sai ngày/kỳ | UTC và business timezone |
| Ad spend thiếu phí | CAC/ROAS sai phạm vi chi phí | Reconcile invoice/platform cost |
| Attribution window khác | Kết quả giữa nền tảng không tương đương | Window/model metadata |
| Customer mới bị đếm lại | CAC thấp giả tạo | First qualifying customer date |

### 11.2. Kiểm tra event trùng

~~~sql
SELECT
  event_id,
  COUNT(*) AS row_count
FROM analytics.web_events
GROUP BY event_id
HAVING COUNT(*) > 1;
~~~

Nếu event source không cung cấp event_id ổn định, cần thiết kế khóa deduplication phù hợp và công bố giới hạn. Không deduplicate chỉ bằng timestamp vì hai hành động hợp lệ có thể xảy ra cùng thời điểm.

### 11.3. Kiểm tra UTM thiếu

~~~sql
SELECT
  DATE_TRUNC(event_date, MONTH) AS event_month,
  COUNT(*) AS sessions,
  COUNTIF(utm_source IS NULL OR utm_medium IS NULL) AS missing_utm,
  SAFE_DIVIDE(
    COUNTIF(utm_source IS NULL OR utm_medium IS NULL),
    COUNT(*)
  ) AS missing_utm_rate
FROM analytics.sessions
GROUP BY event_month
ORDER BY event_month;
~~~

### 11.4. Kiểm tra CAC theo cùng kỳ và phạm vi

~~~sql
WITH spend AS (
  SELECT
    DATE_TRUNC(cost_date, MONTH) AS month,
    SUM(acquisition_cost_vnd) AS acquisition_cost
  FROM mart.marketing_cost
  GROUP BY month
),
new_customers AS (
  SELECT
    DATE_TRUNC(first_qualifying_purchase_date, MONTH) AS month,
    COUNT(DISTINCT customer_id) AS new_customers
  FROM mart.customer_acquisition
  WHERE is_eligible_new_customer = TRUE
  GROUP BY month
)
SELECT
  s.month,
  s.acquisition_cost,
  c.new_customers,
  SAFE_DIVIDE(s.acquisition_cost, c.new_customers) AS blended_cac
FROM spend AS s
LEFT JOIN new_customers AS c
  ON c.month = s.month
ORDER BY s.month;
~~~

Đây là ví dụ tính CAC theo tháng ghi nhận chi phí và ngày mua đầu tiên. Nó chỉ phù hợp nếu doanh nghiệp chấp nhận cách ghép cùng tháng đó. Với chu kỳ chuyển đổi dài, nên dùng cohort attribution hoặc lag window thay vì coi chi phí và khách hàng cùng tháng là quan hệ trực tiếp.

### 11.5. Đối soát nguồn

Đối chiếu:

- Ad platform spend với invoice hoặc billing export.
- Leads với CRM theo lead ID và trạng thái.
- Customers/orders với hệ thống bán hàng.
- Recognized revenue với Finance.
- Refund/return với credit note.

Số liệu nền tảng quảng cáo có thể khác Finance do attribution, timezone, modeled conversions, consent, deduplication và cutoff. Ghi rõ định nghĩa thay vì ép các nguồn phải giống tuyệt đối khi chúng đo khái niệm khác nhau.

## 12. Phân tích theo công cụ

### 12.1. Excel và Google Sheets

Phù hợp cho:

- Mapping campaign/UTM.
- Kiểm tra spend export.
- Đối soát mẫu.
- Pivot theo channel và campaign.
- Theo dõi ngân sách và kế hoạch.

Kiểm tra:

- Campaign ID không bị mất leading zero.
- Date/currency được parse đúng locale.
- Không cộng subtotal và detail cùng lúc.
- PivotTable refresh từ đúng range.
- Formula CAC/ROAS dùng đúng numerator và denominator.
- Workbook có data-as-of và nguồn tham chiếu.

Không dùng file thủ công làm nguồn chuẩn lâu dài nếu không có owner, version, validation và lịch cập nhật.

### 12.2. Power BI

Thiết kế star schema với fact riêng cho spend, web events, leads, opportunities và orders. Dùng dimension dùng chung khi grain cho phép.

Measure tham khảo:

~~~dax
Marketing Spend :=
SUM ( MarketingCost[CostVND] )

New Customers :=
CALCULATE (
    DISTINCTCOUNT ( CustomerAcquisition[CustomerID] ),
    CustomerAcquisition[IsEligibleNewCustomer] = TRUE ()
)

Blended CAC :=
DIVIDE ( [Marketing Spend], [New Customers] )

Attributed Revenue :=
SUM ( Attribution[AttributedRevenueVND] )

ROAS :=
DIVIDE ( [Attributed Revenue], [Paid Media Spend] )
~~~

Các measure phải dùng cùng filter scope và định nghĩa đã thống nhất. Không nối trực tiếp hai fact nhiều dòng với nhau rồi cộng cả spend và revenue. Dùng measure riêng, relationship qua dimension hoặc aggregate về grain chung.

### 12.3. Tableau

Sử dụng relationship hoặc logical layer để giữ grain của các bảng fact. Khi dùng physical join, kiểm tra cardinality và khả năng nhân dòng.

Kiểm tra:

- LOD expression đang tính ở cấp nào.
- Filter order có làm thay đổi tập conversion không.
- COUNTD customer có bị cộng sai qua dimension không.
- Extract đã refresh và campaign mapping đã cập nhật chưa.
- Table calculation đang partition/address theo dimension nào.

### 12.4. Looker

LookML cần khai báo relationship đúng với dữ liệu thực:

- Một campaign có nhiều ad.
- Một customer có nhiều order.
- Một lead có thể có nhiều touchpoint.
- Một order có nhiều order line.

Kiểm tra fanout, symmetric aggregates, measure type và join key. Không khai báo many_to_one chỉ để làm tổng trông đúng.

## 13. Tình huống thực hành: so sánh hai kênh tiếp thị

Một doanh nghiệp chạy hai kênh trong cùng kỳ. Các số liệu dưới đây là dữ liệu giả lập, đơn vị chi phí và doanh thu là triệu VND:

| Chỉ số | Paid Search | Paid Social |
|---|---:|---:|
| Ad Spend | 120 | 80 |
| Leads | 600 | 800 |
| Qualified Leads | 300 | 240 |
| New Customers | 60 | 40 |
| Attributed Revenue | 480 | 360 |
| Gross Margin | 40% | 40% |

Giả định:

- Chi phí trong bảng chỉ là paid media spend.
- New Customers đã được deduplicate theo customer_id và đủ điều kiện theo cùng quy tắc.
- Attributed Revenue dùng cùng attribution model và cùng lookback window.
- Chưa tính agency, nhân sự, công cụ, refund hoặc các chi phí phục vụ khác.

Yêu cầu:

1. Tính CPL cho mỗi kênh.
2. Tính cost per qualified lead.
3. Tính paid media CAC.
4. Tính lead-to-customer conversion rate.
5. Tính ROAS.
6. Tính gross profit được quy gán.
7. So sánh hiệu quả theo chi phí, chất lượng lead và giá trị doanh thu.
8. Nêu giới hạn khi dùng attribution để quyết định tăng ngân sách.
9. Đề xuất dữ liệu bổ sung cần có trước khi kết luận kênh nào tạo giá trị tăng thêm cao hơn.

### Gợi ý tự đối chiếu

| Chỉ số | Paid Search | Paid Social |
|---|---:|---:|
| CPL | 120/600 = **0,20 triệu** | 80/800 = **0,10 triệu** |
| Cost/Qualified Lead | 120/300 = **0,40 triệu** | 80/240 ≈ **0,333 triệu** |
| Paid Media CAC | 120/60 = **2,00 triệu** | 80/40 = **2,00 triệu** |
| Lead-to-customer | 60/600 = **10%** | 40/800 = **5%** |
| ROAS | 480/120 = **4,0x** | 360/80 = **4,5x** |
| Attributed gross profit | 480×40% = **192 triệu** | 360×40% = **144 triệu** |

Paid Social có CPL thấp hơn và ROAS cao hơn trong bộ dữ liệu này, nhưng lead-to-customer thấp hơn. Hai kênh có paid media CAC bằng nhau. Chưa thể kết luận Paid Social tạo lợi nhuận tăng thêm tốt hơn nếu chưa xem đầy đủ chi phí, retention, margin theo cohort và incrementality.

## 14. Quy trình phân tích và ra quyết định

Một quy trình có thể áp dụng:

1. **Xác định câu hỏi:** quyết định ngân sách, tối ưu phễu hay đánh giá campaign?
2. **Chốt metric contract:** conversion, CAC, ROAS, ROI, attribution và time window.
3. **Kiểm tra nguồn:** spend, events, CRM, orders, customer và Finance.
4. **Xác minh grain:** mỗi bảng đại diện cho event, session, lead, order hay cost line?
5. **Chuẩn hóa mapping:** channel, campaign, UTM, geography và currency.
6. **Tính funnel/cohort:** theo đúng đối tượng và maturity window.
7. **Đối soát:** kiểm tra tổng, duplicate, missing và nguồn tham chiếu.
8. **Phân tích hiệu quả:** CAC, ROAS, contribution, retention và incrementality.
9. **Diễn giải:** nêu giả định, giới hạn và mức độ tin cậy.
10. **Theo dõi:** đo sau thay đổi ngân sách hoặc chiến dịch.

### 14.1. Các quyết định có thể hỗ trợ

- Dừng hoặc sửa campaign có lead volume cao nhưng chất lượng thấp.
- Điều chỉnh landing page khi click-to-visit hoặc visit-to-lead giảm.
- Tối ưu lead routing khi qualified lead chậm được xử lý.
- Chuyển ngân sách khi có bằng chứng về CAC, contribution và incremental lift.
- Cải thiện UTM hoặc event tracking khi unattributed share cao.
- Xây dựng nurture flow khi conversion lag dài.

Không tự động tăng ngân sách chỉ vì ROAS lịch sử cao. Khi scale, marginal CAC có thể tăng và chất lượng audience có thể thay đổi.

## 15. Checklist trước khi công bố báo cáo marketing

### Định nghĩa và phạm vi

- [ ] Reach, click, lead, customer và conversion được định nghĩa rõ.
- [ ] Primary và secondary conversions được tách riêng.
- [ ] CAC ghi rõ paid media hay blended và các chi phí bao gồm.
- [ ] ROAS ghi rõ attributed revenue, spend và attribution model.
- [ ] ROI ghi rõ lợi nhuận, chi phí và cách xác định incremental impact.
- [ ] Cohort, lookback window và conversion maturity được công bố.

### Mô hình và chất lượng dữ liệu

- [ ] Grain và khóa của từng fact được ghi rõ.
- [ ] Không join các fact khác grain gây fanout.
- [ ] Campaign ID và channel mapping ổn định.
- [ ] UTM missing, event duplicate và lead duplicate được kiểm tra.
- [ ] Currency, timezone, refund và cost allocation nhất quán.
- [ ] Spend, CRM, order và Finance được đối soát.
- [ ] Freshness và data-as-of được hiển thị.

### Diễn giải và quyết định

- [ ] Không cộng reach cross-platform khi chưa deduplicate.
- [ ] Không đồng nhất CPA với CAC.
- [ ] Không diễn giải ROAS thành lợi nhuận.
- [ ] Không coi attribution là bằng chứng nhân quả.
- [ ] Có phân tích chất lượng lead, retention và margin.
- [ ] Giới hạn, giả định và Unknown/Unattributed được công bố.
- [ ] Đề xuất ngân sách có owner, mục tiêu và cách đo sau thay đổi.

## Ghi nhớ

**Một chiến dịch hiệu quả không chỉ tạo nhiều click hoặc lead; nó cần tạo ra khách hàng phù hợp với chi phí và giá trị kinh tế có thể kiểm chứng.** Chuẩn hóa phễu, grain, CAC, ROAS, attribution và cohort trước khi so sánh kênh. Đối soát spend với billing, lead với CRM, customer/revenue với hệ thống bán hàng và Finance. Khi ra quyết định ngân sách, phân biệt doanh thu được quy gán với tác động tăng thêm thực sự.

## Tài liệu tham khảo

- [Google Analytics — Traffic-source dimensions](https://support.google.com/analytics/answer/11080067)
- [Google Analytics — Attribution models](https://support.google.com/analytics/answer/10596866)
- [Google Analytics — Key events and conversions](https://support.google.com/analytics/answer/9267735)
- [Google Ads — About conversion tracking](https://support.google.com/google-ads/answer/1722022)
- [Google Ads — About attribution](https://support.google.com/google-ads/answer/6259715)
- [Meta Business Help Center — About ads reporting](https://www.facebook.com/business/help)
- [Microsoft Learn — Power BI star schema guidance](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Google Cloud — Looker joins](https://cloud.google.com/looker/docs/working-with-joins)
- [Google Cloud — BigQuery GoogleSQL query syntax](https://cloud.google.com/bigquery/docs/reference/standard-sql/query-syntax)
