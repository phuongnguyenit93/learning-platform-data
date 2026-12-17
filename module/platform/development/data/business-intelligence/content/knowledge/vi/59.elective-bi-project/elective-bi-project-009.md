# Data Studio · Dựng báo cáo ROAS và điều tra tổng chi phí bị nhân khi phối dữ liệu

> **Chương:** Dự án BI tự chọn  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một báo cáo quảng cáo thường cần đặt chi phí, doanh thu được quy gán và ROAS cạnh nhau. Lỗi phổ biến là lấy bảng chi phí quảng cáo ở cấp chiến dịch/ngày ghép trực tiếp với bảng đơn hàng ở cấp giao dịch. Khi một chiến dịch có nhiều đơn, một dòng chi phí bị lặp lại theo từng đơn; tổng chi phí và ROAS vì thế sai dù từng nguồn riêng lẻ có vẻ đúng.

Bài thực hành này dùng Data Studio (tên hiện tại là Looker Studio) để dựng báo cáo ROAS và truy tìm nguyên nhân tổng chi phí bị nhân khi phối dữ liệu. Người học sẽ xác định grain của từng nguồn, kiểm tra khóa ghép, tổng hợp dữ liệu về cùng cấp phân tích, tạo trường ROAS và đối soát với nguồn gốc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa ROAS và phân biệt ROAS với ROI hoặc lợi nhuận.
2. Xác định grain của dữ liệu chi phí quảng cáo và doanh thu được quy gán.
3. Nhận diện fanout khi ghép bảng một-nhiều hoặc nhiều-nhiều.
4. Kiểm tra tính duy nhất của khóa ghép và phát hiện bản ghi trùng.
5. Tổng hợp hai nguồn về cùng grain trước khi join hoặc blend.
6. Viết truy vấn SQL tạo bảng dữ liệu báo cáo theo ngày, nền tảng và chiến dịch.
7. Kết nối dữ liệu vào Data Studio/Looker Studio và cấu hình blend an toàn.
8. Tạo trường ROAS dùng tổng doanh thu chia tổng chi phí.
9. Đối soát số liệu, xử lý chiến dịch thiếu dữ liệu và chuẩn hóa ngày/tiền tệ.
10. Bàn giao báo cáo có định nghĩa KPI, kiểm soát chất lượng và lịch cập nhật.

## 2. Bài toán kinh doanh và định nghĩa ROAS

Giả sử nhóm Marketing cần biết chiến dịch nào tạo ra doanh thu được quy gán cao hơn chi phí quảng cáo. Báo cáo cần phân tích theo ngày, nền tảng quảng cáo, chiến dịch và nhóm chiến dịch.

ROAS (Return on Ad Spend) được định nghĩa trong bài:

\[
\text{ROAS} =
\frac{\text{Attributed Revenue}}{\text{Ad Spend}}
\]

Ví dụ, chi 1.000.000 VND và tạo ra 1.800.000 VND doanh thu được quy gán thì ROAS = 1,8 lần, thường đọc là 1,8x.

ROAS không phải lợi nhuận. Chỉ số chưa trừ giá vốn, chi phí vận hành, phí thanh toán, chi phí nhân sự hoặc các chi phí marketing khác ngoài Ad Spend. ROAS 1,8x không tự động có nghĩa chiến dịch có lãi.

### 2.1. Chốt định nghĩa doanh thu được quy gán

Trước khi dựng báo cáo, Marketing và Finance phải thống nhất:

- Doanh thu lấy từ nền tảng quảng cáo hay hệ thống đơn hàng/warehouse?
- Dùng giá trị đơn trước hay sau chiết khấu?
- Có loại VAT, phí giao hàng và khoản thu hộ không?
- Có trừ đơn hủy, hoàn tiền hoặc chargeback không?
- Attribution model là last-click, first-click, data-driven hay mô hình khác?
- Attribution window dài bao nhiêu ngày?
- Có tính view-through conversion không?

Trong bài thực hành, chọn quy ước: Attributed Revenue là doanh thu đơn hàng được hệ thống phân bổ cho chiến dịch theo một attribution model đã duyệt, sau chiết khấu, loại VAT/thuế thu hộ, trước các khoản hoàn tiền phát sinh sau đó. Nếu cần ROAS sau hoàn tiền, xây dựng một chỉ số điều chỉnh riêng với quy tắc ngày ghi nhận hoàn tiền rõ ràng.

Không cộng doanh thu do nhiều nền tảng cùng tự nhận công cho một đơn nếu chưa có quy tắc phân bổ cross-platform. Nếu dùng multi-touch attribution, doanh thu ghi công cho các touchpoint phải là credited revenue có trọng số; tổng trọng số của một conversion theo mô hình phải tuân thủ quy tắc đã chọn.

## 3. Xác định grain của từng nguồn

Grain là ý nghĩa của một dòng dữ liệu. Trước khi join, phải viết được câu mô tả “một dòng đại diện cho điều gì?”.

| Nguồn | Grain ví dụ | Khóa nghiệp vụ |
|---|---|---|
| Ad Spend | Một ngày × nền tảng × chiến dịch × nhóm quảng cáo | Date, Platform, Campaign ID, Ad Group ID |
| Conversion Credit | Một khoản ghi công doanh thu cho conversion và chiến dịch | Conversion ID, Campaign ID, Attribution Model |
| Campaign Map | Một chiến dịch trong một nền tảng | Platform, Campaign ID |

Nguồn quảng cáo có thể ở cấp Ad Group nhưng doanh thu chỉ có Campaign ID. Khi đó phải tổng hợp Ad Spend lên cấp Campaign trước khi ghép. Không được ghép trực tiếp cấp Ad Group với cấp Campaign rồi kỳ vọng tổng vẫn đúng.

Nếu nguồn conversion có nhiều dòng cho một conversion do multi-touch attribution, mỗi dòng có thể là một phần doanh thu được ghi công cho một chiến dịch. Không xóa các dòng này bằng cách giữ tùy ý một campaign; hãy dùng credited revenue theo trọng số đã được phê duyệt.

Nếu cần số conversion cộng được qua các chiến dịch trong mô hình multi-touch, mỗi dòng credit cần có Conversion Credit Weight; tổng trọng số của một conversion theo attribution model bằng 1. Khi đó cộng trọng số để có Attributed Conversions. COUNT DISTINCT conversion_id theo từng campaign là số conversion có chạm campaign đó và không cộng được thành tổng toàn chiến dịch.

Một báo cáo chỉ chọn một attribution model tại một thời điểm. Last-click, first-click và data-driven là các cách phân bổ thay thế nhau; không cộng doanh thu hoặc conversion credit của nhiều model vào cùng một ROAS.

## 4. Ví dụ fanout làm chi phí bị nhân

Giả sử ngày 10/11, chiến dịch CAMP-01 trên một nền tảng có một dòng chi phí:

| Date | Campaign ID | Ad Spend |
|---|---|---:|
| 2026-11-10 | CAMP-01 | 1.000.000 |

Hệ thống đơn hàng ghi nhận ba conversion được quy gán cho cùng chiến dịch:

| Conversion ID | Date | Campaign ID | Attributed Revenue |
|---|---|---|---:|
| CV-01 | 2026-11-10 | CAMP-01 | 600.000 |
| CV-02 | 2026-11-10 | CAMP-01 | 400.000 |
| CV-03 | 2026-11-10 | CAMP-01 | 200.000 |

Nếu join trực tiếp bằng Date và Campaign ID, dòng chi phí 1.000.000 được lặp ba lần:

| Conversion ID | Ad Spend sau join | Revenue |
|---|---:|---:|
| CV-01 | 1.000.000 | 600.000 |
| CV-02 | 1.000.000 | 400.000 |
| CV-03 | 1.000.000 | 200.000 |
| **Tổng sai** | **3.000.000** | **1.200.000** |

ROAS sai = 1.200.000 / 3.000.000 = 0,4x.

ROAS đúng = 1.200.000 / 1.000.000 = 1,2x.

Revenue không bị nhân trong ví dụ này vì mỗi conversion là một dòng; Ad Spend bị lặp theo số conversion. Nếu phía Ad Spend có nhiều dòng Ad Group và phía Revenue có nhiều conversion, join raw có thể tạo tích Descartes trong từng Campaign-Day, làm cả hai tổng bị nhân.

## 5. Dấu hiệu nhận biết chi phí bị nhân

Các dấu hiệu thường gặp:

- Tổng Ad Spend sau blend lớn hơn tổng từ nền tảng quảng cáo.
- Số dòng tăng mạnh sau join dù số chiến dịch/ngày không tăng tương ứng.
- Một chiến dịch có nhiều đơn thì chi phí tăng theo số đơn.
- ROAS thay đổi bất thường khi thêm Order ID hoặc Conversion ID vào bảng.
- Tổng ở cấp chiến dịch đúng nhưng tổng toàn báo cáo sai, hoặc ngược lại.
- Cùng một Ad Spend xuất hiện lặp ở nhiều dòng giao dịch.

Khi điều tra, so sánh ít nhất ba thứ trước và sau join: số dòng, số khóa duy nhất và tổng amount. Không chỉ nhìn một vài dòng trên biểu đồ.

## 6. Cấu trúc dữ liệu báo cáo an toàn

Tạo hai bảng tổng hợp độc lập:

**Spend_By_Campaign_Day:** một dòng cho mỗi Date × Platform × Campaign ID, gồm Ad Spend, Impressions và Clicks đã cộng từ các nhóm quảng cáo.

**Revenue_By_Campaign_Day:** một dòng cho mỗi Conversion Date × Platform × Campaign ID, gồm Attributed Conversions (tổng credit weight) và Attributed Revenue đã cộng từ các khoản ghi công.

Hai bảng chỉ được ghép sau khi mỗi bên đã có tối đa một dòng cho cùng bộ khóa Date × Platform × Campaign ID.

Luồng xử lý:

~~~text
Raw Ad Spend -> Deduplicate -> Aggregate to Campaign-Day --+
                                                           +--> Join on all keys
Raw Conversion Credit -> Validate -> Aggregate to Campaign-Day --+
                                                                  |
                                                                  v
                                                        ROAS Reporting View
                                                                  |
                                                                  v
                                                        Data Studio Dashboard
~~~

Nếu cần giữ chiến dịch chỉ có chi phí hoặc chỉ có doanh thu, tạo tập khóa hợp nhất từ cả hai bảng trước khi ghép. Nhờ đó không làm mất chiến dịch ở một phía khi phía còn lại không có dữ liệu.

## 7. Chuẩn hóa khóa, ngày và tiền tệ

### 7.1. Khóa chiến dịch

- Dùng Campaign ID làm khóa, không dùng Campaign Name vì tên có thể đổi hoặc trùng.
- Campaign ID có thể chỉ duy nhất trong một nền tảng; vì vậy khóa thường phải gồm Platform + Campaign ID.
- Chuẩn hóa kiểu dữ liệu, khoảng trắng và ký tự đặc biệt.
- Dùng Campaign Map để nối ID với tên hiển thị, nhóm chiến dịch và owner.
- Không gộp hai chiến dịch khác ID chỉ vì tên giống nhau.

### 7.2. Ngày báo cáo

- Chọn một reporting timezone, ví dụ Asia/Ho_Chi_Minh.
- Chuyển timestamp conversion và spend về cùng ngày báo cáo theo timezone đó.
- Ghi rõ nền tảng quảng cáo trả ngày theo timezone tài khoản nào.
- Không ghép Date dạng chuỗi với Date dạng timestamp chưa chuẩn hóa.
- Nếu attribution ghi công theo ngày click nhưng warehouse ghi nhận theo ngày đặt đơn, phải chọn một date basis và mô tả rõ.

### 7.3. Tiền tệ và phạm vi chi phí

- Chuẩn hóa Ad Spend và Attributed Revenue về cùng reporting currency.
- Lưu original amount, original currency, exchange rate và rate date để đối soát.
- Xác định Ad Spend là chi phí media trước hay sau thuế/phí nền tảng.
- Không cộng chi phí media với agency fee hoặc production cost nếu KPI được định nghĩa chỉ là ROAS media.
- Nếu muốn đo hiệu quả trên tổng marketing cost, đặt tên chỉ số khác, ví dụ Marketing Efficiency Ratio, và ghi rõ phạm vi.

## 8. SQL BigQuery: tổng hợp trước khi join

Ví dụ sau giả định:

1. Bảng spend có snapshot mới nhất cho mỗi ngày × nền tảng × chiến dịch × nhóm quảng cáo.
2. Trường spend đã quy đổi về reporting currency.
3. Bảng conversion credit đã chuẩn hóa attribution và chỉ chứa các khoản doanh thu được ghi công hợp lệ.
4. Nếu nguồn conversion có multi-touch, mỗi dòng đã chứa credited revenue và Conversion Credit Weight được phân bổ theo trọng số; tổng trọng số của mỗi conversion bằng 1.
5. View chỉ chọn một attribution model đã được duyệt.

~~~sql
WITH spend_latest AS (
  SELECT
    report_date,
    platform,
    campaign_id,
    ad_group_id,
    spend_reporting_currency,
    impressions,
    clicks
  FROM marketing.ads_spend_snapshot
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY report_date, platform, campaign_id, ad_group_id
    ORDER BY extracted_at DESC
  ) = 1
),

spend_by_campaign_day AS (
  SELECT
    report_date,
    platform,
    campaign_id,
    SUM(spend_reporting_currency) AS ad_spend,
    SUM(impressions) AS impressions,
    SUM(clicks) AS clicks
  FROM spend_latest
  GROUP BY report_date, platform, campaign_id
),

revenue_by_campaign_day AS (
  SELECT
    conversion_date AS report_date,
    platform,
    campaign_id,
    SUM(conversion_credit_weight) AS attributed_conversions,
    SUM(credited_revenue_reporting_currency) AS attributed_revenue
  FROM marketing.attributed_conversion_credit
  WHERE is_valid_attribution = TRUE
    AND attribution_model = 'approved_model'
  GROUP BY report_date, platform, campaign_id
),

all_campaign_days AS (
  SELECT report_date, platform, campaign_id
  FROM spend_by_campaign_day
  UNION DISTINCT
  SELECT report_date, platform, campaign_id
  FROM revenue_by_campaign_day
)

SELECT
  k.report_date,
  k.platform,
  k.campaign_id,
  COALESCE(s.ad_spend, 0) AS ad_spend,
  COALESCE(r.attributed_revenue, 0) AS attributed_revenue,
  COALESCE(s.impressions, 0) AS impressions,
  COALESCE(s.clicks, 0) AS clicks,
  COALESCE(r.attributed_conversions, 0) AS attributed_conversions
FROM all_campaign_days AS k
LEFT JOIN spend_by_campaign_day AS s
  USING (report_date, platform, campaign_id)
LEFT JOIN revenue_by_campaign_day AS r
  USING (report_date, platform, campaign_id);
~~~

Kết quả có grain Date × Platform × Campaign ID. ROAS nên được tính trong Data Studio bằng tổng Attributed Revenue chia tổng Ad Spend, để khi người dùng lọc hoặc tổng hợp theo tháng, nền tảng hay chiến dịch, tỷ lệ luôn được tính lại từ hai tổng.

Lưu ý: QUALIFY trên spend chỉ đúng nếu nguồn là snapshot lặp lại và bản ghi mới nhất thay thế bản ghi cũ ở đúng grain. Nếu mỗi dòng là một khoản chi tiêu tăng thêm, phải cộng tất cả giao dịch thay vì giữ bản ghi mới nhất. Nếu nguồn đã có một dòng Campaign-Day thì bỏ Ad Group ID khỏi partition. Điều chỉnh khóa deduplicate theo grain thật của nguồn.

Không cộng đồng thời dòng tổng Campaign và các dòng Ad Group bên dưới nếu nền tảng xuất cả hai cấp trong cùng bảng; đó là hai cách tổng hợp cùng một chi phí. Chọn một grain nguồn duy nhất rồi mới aggregate.

## 9. Kiểm tra trước khi đưa dữ liệu vào Data Studio

Chạy các kiểm tra riêng:

1. Khóa Campaign-Day của Spend_By_Campaign_Day là duy nhất.
2. Khóa Campaign-Day của Revenue_By_Campaign_Day là duy nhất.
3. Tổng Ad Spend trước và sau aggregate bằng nhau.
4. Tổng Attributed Revenue trước và sau aggregate bằng nhau.
5. Không có Campaign ID null hoặc mapping không hợp lệ ngoài các exception được duyệt.
6. Tổng Conversion Credit Weight của mỗi conversion trong attribution model bằng 1 (hoặc đúng quy tắc phân bổ đã được duyệt).
7. Attributed Conversions được đối chiếu với nguồn attribution; nếu dùng COUNT DISTINCT theo campaign thì không cộng các campaign thành tổng.
8. Ngày và currency của hai nguồn dùng cùng quy ước.

Có thể dùng truy vấn kiểm tra khóa trùng:

~~~sql
SELECT
  report_date,
  platform,
  campaign_id,
  COUNT(*) AS row_count
FROM reporting.spend_by_campaign_day
GROUP BY report_date, platform, campaign_id
HAVING COUNT(*) > 1;
~~~

Kết quả mong đợi là không có dòng nào. Chạy kiểm tra tương tự với Revenue_By_Campaign_Day.

Với multi-touch attribution, kiểm tra trọng số:

~~~sql
SELECT
  conversion_id,
  attribution_model,
  SUM(conversion_credit_weight) AS total_credit_weight
FROM marketing.attributed_conversion_credit
WHERE is_valid_attribution = TRUE
GROUP BY conversion_id, attribution_model
HAVING ABS(SUM(conversion_credit_weight) - 1) > 0.000001;
~~~

Nếu hệ thống cho phép một phần credit không phân bổ, thay điều kiện bằng quy tắc chính thức của mô hình và ghi rõ phần unassigned.

## 10. Kết nối nguồn vào Data Studio/Looker Studio

Tên sản phẩm hiện tại là Looker Studio; tài liệu và đội dự án có thể vẫn gọi là Data Studio.

Quy trình đề xuất:

1. Mở Looker Studio và tạo report mới.
2. Kết nối BigQuery view đã được kiểm tra.
3. Chọn đúng project, dataset và reporting view.
4. Xác nhận report date là kiểu Date.
5. Xác nhận Ad Spend và Attributed Revenue là kiểu Currency/Number phù hợp.
6. Đặt aggregation mặc định cho amount là SUM.
7. Đặt Campaign ID làm khóa; Campaign Name chỉ là dimension hiển thị.
8. Thêm bộ lọc Date, Platform, Campaign và Campaign Group.
9. Tạo trường ROAS ở cấp biểu đồ hoặc trong data source đã được chuẩn hóa.
10. Kiểm tra tổng scorecard với truy vấn đối soát.

Nếu BigQuery view đã ghép hai bảng ở đúng grain, hãy dùng view đó làm nguồn duy nhất cho dashboard. Không blend lại cùng một nguồn với bảng raw khác nếu không có lý do rõ ràng.

## 11. Blend dữ liệu trực tiếp trong Data Studio

Khi không thể tạo view upstream, có thể dùng Blend Data nhưng phải chuẩn bị từng nguồn:

- Nguồn Spend đã tổng hợp một dòng mỗi Date × Platform × Campaign ID.
- Nguồn Revenue đã tổng hợp một dòng mỗi Date × Platform × Campaign ID.
- Hai nguồn có kiểu dữ liệu và giá trị khóa tương thích.
- Chọn đủ cả ba dimension làm join keys.
- Chọn đúng join type theo mục tiêu và kiểm tra các chiến dịch chỉ xuất hiện ở một phía.

Nếu dùng Spend làm bảng trái với left join, các chiến dịch có doanh thu nhưng không có spend sẽ không xuất hiện. Để báo cáo đầy đủ hai phía, hãy tạo union key upstream hoặc dùng cách join hỗ trợ giữ bản ghi cả hai nguồn, sau đó kiểm tra các dòng chỉ có một phía.

Không blend bảng chi phí Campaign-Day với bảng conversion từng đơn hàng. Không thêm Order ID hoặc Conversion ID vào blend nếu phía Spend không có cùng grain đó. Không dùng Campaign Name thay cho Campaign ID.

## 12. Tạo trường ROAS trong Data Studio

Tạo calculated field ở cấp biểu đồ với công thức:

~~~text
CASE
  WHEN SUM(Ad Spend) = 0 THEN NULL
  ELSE SUM(Attributed Revenue) / SUM(Ad Spend)
END
~~~

Đặt tên trường là ROAS. Nếu muốn hiển thị dạng số lần, định dạng số thập phân và thêm hậu tố x trong nhãn/tiêu đề. Nếu định dạng phần trăm, ROAS 1,2x sẽ hiển thị 120%; không trộn hai cách trình bày trên cùng dashboard.

Không dùng:

~~~text
AVG(ROAS)
~~~

để tính ROAS tổng. Trung bình các tỷ lệ theo từng chiến dịch/ngày không tương đương doanh thu tổng chia chi phí tổng. ROAS tổng là tỷ lệ có trọng số theo Ad Spend.

## 13. Ví dụ tổng hợp ROAS có trọng số

Giả sử báo cáo có hai chiến dịch:

| Campaign | Ad Spend | Attributed Revenue | ROAS |
|---|---:|---:|---:|
| CAMP-A | 1.000.000 | 1.800.000 | 1,8x |
| CAMP-B | 500.000 | 400.000 | 0,8x |
| **Tổng** | **1.500.000** | **2.200.000** | **1,47x** |

ROAS tổng đúng:

\[
\frac{1.800.000 + 400.000}{1.000.000 + 500.000}
= 1,4667 \approx 1,47x
\]

Trung bình đơn giản của hai ROAS là (1,8 + 0,8) / 2 = 1,3x, không phải ROAS tổng. Hãy để Data Studio tính lại tỷ lệ từ tổng hai amount trong từng filter context.

## 14. Thiết kế dashboard

### 14.1. Trang Executive Overview

- Scorecard: Ad Spend, Attributed Revenue, ROAS, Attributed Conversions.
- Time series: Ad Spend và Attributed Revenue theo ngày/tuần.
- Bar chart: ROAS theo Platform hoặc Campaign Group.
- Bảng chiến dịch: Spend, Revenue, ROAS, Clicks, Attributed Conversions.
- Bộ lọc: Date, Platform, Campaign Group.

### 14.2. Trang Cost Investigation

- Bảng chi phí theo Platform, Campaign ID và Date.
- Số dòng nguồn, số khóa duy nhất và số dòng sau blend.
- Tổng Ad Spend từ nguồn, từ view và từ report.
- Cờ cảnh báo khi chi phí sau join lệch nguồn.
- Bảng chiến dịch có spend nhưng không có revenue và ngược lại.

### 14.3. Trang Attribution Detail

- Attributed Conversions (tổng credit weight) và attributed revenue theo attribution model.
- Nếu hiển thị số conversion distinct có chạm campaign, ghi rõ đây là chỉ số không cộng được giữa các campaign.
- Attribution window và ngày conversion.
- Phân tách click-through/view-through nếu có.
- Danh sách conversion ID phục vụ điều tra với quyền truy cập phù hợp.

Trên mọi trang, ghi rõ reporting timezone, reporting currency, attribution model, attribution window và thời điểm refresh.

## 15. Quy trình điều tra khi tổng chi phí bị nhân

Khi Ad Spend trên dashboard khác nguồn, thực hiện theo thứ tự:

1. Chụp lại bộ lọc và khoảng thời gian của dashboard.
2. Lấy tổng Ad Spend trực tiếp từ nguồn quảng cáo với cùng timezone, currency và trạng thái.
3. Đếm số dòng và số khóa Date × Platform × Campaign ID của nguồn Spend.
4. Đếm số dòng và số khóa của nguồn Revenue.
5. Kiểm tra mỗi nguồn có duy nhất một dòng ở grain dự kiến hay không.
6. So sánh tổng spend trước blend, sau blend và trên dashboard.
7. Thêm từng join key một để xác định key nào thiếu hoặc không tương thích.
8. Xem một Campaign-Day có nhiều conversion hoặc nhiều ad group hay không.
9. Aggregate từng nguồn về cùng grain rồi ghép lại.
10. Chạy lại toàn bộ kiểm soát và ghi nhận nguyên nhân.

Nếu tổng chi phí sau join bằng tổng nguồn nhân gần bằng số conversion trung bình, đó là dấu hiệu fanout, nhưng vẫn cần kiểm tra row-level và khóa để xác định nguyên nhân chính xác.

## 16. Đối soát và kiểm soát chất lượng

| Kiểm tra | So sánh | Điều kiện đạt |
|---|---|---|
| Spend total | Nền tảng quảng cáo với reporting view | Khớp trong tolerance |
| Revenue total | Nguồn attribution với reporting view | Khớp |
| Unique Campaign-Day | Số khóa trước và sau aggregate | Không mất hoặc nhân khóa |
| Join coverage | Khóa chỉ có ở Spend/Revenue | Được liệt kê và giải thích |
| Currency | Currency của spend và revenue | Cùng reporting currency |
| Date basis | Timezone và conversion date | Cùng quy ước đã công bố |
| ROAS total | Tổng revenue / tổng spend | Tính lại từ amount, không average |

Tolerance phải được định nghĩa theo đơn vị tiền, cách làm tròn và độ trễ đồng bộ. Không đặt tolerance lớn để che sai lệch fanout.

## 17. Attribution và độ trễ dữ liệu

ROAS có thể thay đổi sau ngày chạy chiến dịch vì:

- Conversion đến muộn so với click.
- Nền tảng cập nhật attribution trong cửa sổ nhiều ngày.
- Đơn hàng được hủy hoặc điều chỉnh sau khi ghi nhận.
- Consent, trình duyệt hoặc thiết bị làm thiếu tín hiệu.
- Mỗi nền tảng có attribution model và view-through rule khác nhau.
- Warehouse cập nhật theo lịch khác với nền tảng quảng cáo.

Không so sánh hai nền tảng như thể attribution giống nhau nếu mô hình, cửa sổ và phạm vi conversion khác nhau. Ghi rõ thời điểm dữ liệu được xem là đủ ổn định; có thể đánh dấu kỳ gần nhất là provisional.

## 18. Hiệu năng, lịch refresh và quản trị

- Ưu tiên tạo reporting view trong warehouse thay vì blend nhiều bảng raw tại thời điểm mở dashboard.
- Chỉ đưa dimension và metric cần thiết vào view.
- Dùng partition theo ngày và clustering theo Campaign ID khi phù hợp với warehouse.
- Đặt lịch refresh theo độ trễ thực tế của spend và conversion.
- Ghi thời điểm refresh thành công và khoảng dữ liệu đã nạp.
- Cảnh báo khi query lỗi, dữ liệu thiếu ngày hoặc spend lệch ngưỡng.
- Lưu phiên bản định nghĩa ROAS và attribution model.
- Có owner cho Campaign Map và các mã chiến dịch chưa map.

## 19. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Join Spend Campaign-Day với Conversion Detail | Spend lặp theo số conversion | Aggregate Revenue trước join |
| Join Ad Group Spend với Campaign Revenue | Revenue lặp theo số Ad Group | Aggregate Spend lên Campaign-Day hoặc thống nhất grain Ad Group |
| Join bằng Campaign Name | Sai/mất chiến dịch khi đổi tên | Dùng Platform + Campaign ID |
| Dùng AVG(ROAS) | Sai ROAS tổng | SUM(Revenue) / SUM(Spend) |
| Trộn currency | ROAS không có ý nghĩa | Quy đổi về reporting currency |
| Trộn timezone | Ghép nhầm ngày | Chuẩn hóa reporting timezone |
| Cộng cả snapshot cũ và mới | Spend bị cộng lặp | Deduplicate theo snapshot key |
| Xóa conversion trùng bằng cách giữ tùy ý một dòng | Mất attribution credit | Dùng conversion key và attribution rule |
| Bỏ qua chiến dịch chỉ có một phía | Thiếu spend hoặc revenue | Kiểm tra unmatched keys |
| Trừ refund tùy tiện khỏi attributed revenue | ROAS không nhất quán | Tạo metric điều chỉnh riêng, ghi rõ date basis |

## 20. Bảo mật và phân quyền

- Chỉ cấp quyền xem dữ liệu chi tiết conversion cho người có nhu cầu nghiệp vụ.
- Ẩn hoặc loại email, số điện thoại và thông tin cá nhân khỏi báo cáo marketing.
- Giới hạn quyền chỉnh sửa data source, blend và calculated fields.
- Không nhúng credential hoặc token vào query text hay trường báo cáo.
- Dùng quyền truy cập warehouse và report theo nhóm người dùng.
- Kiểm tra quyền tải xuống dữ liệu chi tiết trước khi chia sẻ report.

## 21. Checklist nghiệm thu

### Định nghĩa và nguồn

- [ ] ROAS có tử số Attributed Revenue và mẫu số Ad Spend rõ ràng?
- [ ] Attribution model, window và conversion source đã được ghi?
- [ ] Currency, timezone và date basis đã thống nhất?
- [ ] Phạm vi thuế, discount, refund và phí quảng cáo đã rõ?

### Grain và phối dữ liệu

- [ ] Đã ghi grain của từng bảng nguồn?
- [ ] Spend và Revenue được aggregate về cùng Date × Platform × Campaign ID?
- [ ] Mỗi nguồn chỉ có một dòng cho mỗi join key?
- [ ] Không có join trực tiếp Spend với Conversion Detail?
- [ ] Các khóa chỉ có ở một phía được hiển thị để điều tra?

### Data Studio và kiểm soát

- [ ] Data source dùng reporting view hoặc blend ở đúng grain?
- [ ] Join keys gồm đủ Date, Platform và Campaign ID?
- [ ] ROAS được tính bằng SUM(Attributed Revenue) / SUM(Ad Spend)?
- [ ] Không dùng AVG(ROAS) cho tổng?
- [ ] Tổng spend/revenue khớp nguồn?
- [ ] Có trang Cost Investigation và refresh timestamp?
- [ ] Quyền truy cập dữ liệu chi tiết đã được kiểm tra?

**Ghi nhớ:** Khi phối dữ liệu quảng cáo, tổng chi phí bị nhân thường là lỗi grain và join cardinality. Hãy xác định một dòng đại diện cho điều gì, tổng hợp từng nguồn về cùng cấp phân tích rồi mới ghép. ROAS phải luôn được tính lại từ tổng doanh thu được quy gán chia tổng chi phí quảng cáo trong filter context hiện tại.
