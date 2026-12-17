# Ghép chi phí quảng cáo và đơn hàng theo ngày, kênh và chiến dịch

## 1. Bài toán kinh doanh

Nhóm Marketing cần một báo cáo trả lời được các câu hỏi:

- Mỗi ngày từng kênh quảng cáo đã chi bao nhiêu?
- Mỗi chiến dịch mang về bao nhiêu đơn hàng?
- Doanh thu được quy thuộc cho từng chiến dịch là bao nhiêu?
- Chi phí cho một đơn hàng (CPA) là bao nhiêu?
- Doanh thu quy thuộc trên mỗi đồng chi quảng cáo (ROAS) đạt mức nào?
- Chi phí và đơn hàng biến động ra sao theo ngày, kênh và chiến dịch?

Thông tin thường nằm ở nhiều nguồn:

- Google Ads cung cấp chi phí, lượt nhấp và lượt hiển thị.
- Meta Ads cung cấp chi phí, lượt nhấp và lượt hiển thị.
- Hệ thống đơn hàng hoặc CRM lưu Order ID, thời điểm đặt hàng, doanh thu và thông tin chiến dịch được ghi nhận.
- Một bảng mapping có thể cần thiết để nối mã UTM với mã chiến dịch thực tế trên nền tảng quảng cáo.

Data Studio (tên sản phẩm được dùng trong tài liệu Google hiện hành; nhiều tài liệu và giao diện cũ vẫn gọi Looker Studio) hỗ trợ ghép dữ liệu bằng **Blend Data**. Bài này dùng hai bảng dữ liệu đã chuẩn hóa để tạo báo cáo chi phí và đơn hàng theo cùng một grain.

Mục tiêu là ghép các chỉ số có thể so sánh được, đồng thời giữ rõ định nghĩa doanh thu và ngày quy thuộc. Một bảng ghép khớp kỹ thuật vẫn có thể tạo kết luận kinh doanh sai nếu ngày, chiến dịch hoặc mô hình attribution không thống nhất.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xác định grain phù hợp cho báo cáo ngày, kênh và chiến dịch.
2. Chuẩn hóa ngày, channel và campaign key giữa các nguồn.
3. Chọn các dimension và metric cần đưa vào từng bảng của Blend.
4. Chọn join type theo mục tiêu giữ dữ liệu.
5. Tạo blend từ nguồn quảng cáo và nguồn đơn hàng.
6. Tính ROAS, CPA, CTR và CPC bằng tỷ lệ của tổng.
7. Nhận diện dữ liệu không khớp và các khóa thiếu.
8. Kiểm tra ảnh hưởng của bộ lọc trước và sau khi blend.
9. Đối soát số liệu với từng nguồn độc lập.
10. Xác định khi nào nên chuyển logic ghép sang BigQuery hoặc data warehouse.

## 2. Xác định grain trước khi ghép

Grain là mức chi tiết của một dòng dữ liệu. Với bài toán này, grain mục tiêu là:

**Một dòng cho mỗi ngày + kênh + tài khoản quảng cáo + chiến dịch.**

Ví dụ:

| Ngày | Kênh | Tài khoản | Campaign ID | Chi phí | Đơn hàng |
|---|---|---|---|---:|---:|
| 2025-04-01 | Google Ads | GA-01 | G-001 | 1.000.000 | 2 |
| 2025-04-01 | Meta Ads | MA-01 | M-009 | 800.000 | 1 |
| 2025-04-02 | Google Ads | GA-01 | G-001 | 1.200.000 | 3 |

Grain này cho phép so sánh chi phí và kết quả đơn hàng trên cùng một tổ hợp khóa.

Không ghép ở grain không tương thích. Ví dụ:

- Ads có một dòng theo ngày và chiến dịch.
- Orders có một dòng theo từng sản phẩm trong đơn.

Nếu giữ từng dòng sản phẩm làm dimension trong bảng Orders của blend, một dòng chi phí quảng cáo có thể khớp với nhiều dòng đơn hàng và bị lặp khi tổng hợp.

Cách phù hợp là để mỗi bảng tự tổng hợp về grain ngày-kênh-tài khoản-chiến dịch trước khi ghép.

## 3. Xác định cấu trúc của từng nguồn

### 3.1. Nguồn quảng cáo

Một nguồn quảng cáo có thể chứa các trường:

| Trường | Loại | Ý nghĩa |
|---|---|---|
| Ad Date | Date | Ngày hoạt động quảng cáo theo múi giờ báo cáo. |
| Platform | Text | Nền tảng như Google Ads hoặc Meta Ads. |
| Account ID | Text | Mã tài khoản quảng cáo. |
| Campaign ID | Text | Mã chiến dịch trên nền tảng. |
| Campaign Name | Text | Tên chiến dịch để hiển thị. |
| Cost | Number | Chi phí quảng cáo. |
| Clicks | Number | Lượt nhấp. |
| Impressions | Number | Lượt hiển thị. |

Google Ads và Meta Ads có thể được kết nối thành hai data source riêng, hoặc được chuẩn hóa thành một nguồn quảng cáo chung ở warehouse.

Nếu hai nền tảng được ghép thành hai bảng riêng trong cùng một blend, cần kiểm soát giới hạn số bảng và quy tắc join. Trong ví dụ chính, giả định nguồn quảng cáo đã được chuẩn hóa thành một bảng Ads Daily.

### 3.2. Nguồn đơn hàng

Nguồn Orders có thể chứa:

| Trường | Loại | Ý nghĩa |
|---|---|---|
| Order ID | Text | Mã đơn hàng duy nhất. |
| Order Timestamp | Date & Time | Thời điểm đặt hoặc ghi nhận đơn. |
| Attribution Date | Date | Ngày được chọn theo quy tắc quy thuộc. |
| Source / Medium | Text | Nguồn và phương tiện truy cập. |
| Campaign ID hoặc Campaign Key | Text | Mã chiến dịch đã được mapping. |
| Account ID | Text | Tài khoản quảng cáo nếu có. |
| Order Status | Text | Trạng thái đơn hàng. |
| Attributed Net Revenue | Number | Doanh thu thuần được quy thuộc. |

Nếu Orders có nhiều dòng cho một đơn vì mỗi sản phẩm là một dòng, phải xác định doanh thu ở đúng grain. Có thể dùng doanh thu dòng hàng để SUM, đồng thời đếm Order ID bằng Count Distinct. Không SUM Order Total nếu giá trị tổng đơn bị lặp trên từng dòng sản phẩm.

### 3.3. Bảng mapping chiến dịch

Một số hệ thống đơn hàng chỉ lưu UTM như:

- utm_source = google
- utm_medium = cpc
- utm_campaign = summer_sale_2025

Trong khi nền tảng quảng cáo lưu Campaign ID như G-001. Tên UTM không tự động là Campaign ID.

Nếu không có cùng khóa, cần bảng mapping có quy tắc rõ ràng:

| Platform | Account ID | UTM Campaign | Campaign ID chuẩn |
|---|---|---|---|
| Google Ads | GA-01 | summer_sale_2025 | G-001 |
| Meta Ads | MA-01 | summer_sale_meta | M-009 |

Mapping phải được kiểm soát để một khóa UTM tại một thời điểm chỉ ánh xạ tới chiến dịch đúng. Nếu tên chiến dịch thay đổi hoặc được tái sử dụng, cần bổ sung thời gian hiệu lực hoặc khóa ổn định.

Không nối hai nguồn chỉ bằng tên chiến dịch hiển thị nếu có thể dùng ID chuẩn.

## 4. Thống nhất định nghĩa KPI trước khi ghép

Trước khi tạo blend, hãy xác định rõ từng metric.

| KPI | Định nghĩa cần thống nhất |
|---|---|
| Ad Spend | Chi phí quảng cáo từ nền tảng, đơn vị tiền tệ báo cáo. |
| Orders | Số Order ID duy nhất đạt điều kiện nghiệp vụ. |
| Attributed Revenue | Doanh thu thuần được quy thuộc cho chiến dịch theo mô hình đã duyệt. |
| ROAS | Attributed Revenue chia cho Ad Spend. |
| CPA | Ad Spend chia cho Orders. |
| CTR | Clicks chia cho Impressions. |
| CPC | Ad Spend chia cho Clicks. |

Các câu hỏi phải được trả lời trước:

- Đơn hủy có bị loại không?
- Đơn hoàn một phần được trừ doanh thu như thế nào?
- Doanh thu dùng trước hay sau thuế, giảm giá và hoàn tiền?
- Một khách mua nhiều lần được tính nhiều đơn hay một khách?
- Mô hình attribution là last click, first click hay quy tắc khác?
- Attribution window kéo dài bao nhiêu ngày?
- Tiền quảng cáo và doanh thu được quy đổi về cùng đồng tiền nào?

Không dùng tổng doanh thu của website làm Attributed Revenue nếu chưa có quy tắc phân bổ doanh thu cho kênh và chiến dịch.

## 5. Thiết kế khóa ghép

Khóa ghép cần xác định đúng một nhóm dữ liệu ở mỗi bên.

Với bài này, các điều kiện ghép đề xuất:

1. Ads Ad Date = Orders Attribution Date, với cùng định nghĩa ngày báo cáo.
2. Channel Key = Channel Key.
3. Account ID = Account ID.
4. Campaign ID = Campaign ID.

Nếu Campaign ID duy nhất toàn hệ thống, có thể không cần Account ID. Tuy nhiên, nhiều nền tảng chỉ bảo đảm ID duy nhất trong phạm vi một tài khoản hoặc nền tảng. Vì vậy, giữ Platform/Channel và Account ID thường an toàn hơn.

### 5.1. Campaign Name không phải khóa tốt

Campaign Name có thể:

- Trùng giữa hai tài khoản.
- Bị đổi tên.
- Có khác biệt chữ hoa/chữ thường.
- Có khoảng trắng thừa.
- Bị nhập sai ở UTM.
- Được tái sử dụng cho chiến dịch khác.

Dùng Campaign ID hoặc Campaign Key đã chuẩn hóa để ghép. Dùng Campaign Name để hiển thị.

### 5.2. Khóa thiếu và chiến dịch chưa mapping

Không thay mọi Campaign ID thiếu bằng cùng một giá trị như "UNKNOWN" rồi ghép hai bảng. Việc đó có thể nối các bản ghi không liên quan thành một chiến dịch giả.

Hãy để các bản ghi chưa mapping ở trạng thái chưa xác định, tạo báo cáo kiểm tra riêng và xử lý mapping. Chỉ tạo một nhóm "Unattributed" cho mục đích tổng hợp khi quy tắc nghiệp vụ đã xác nhận; không coi nó là một Campaign ID thật.

## 6. Chuẩn hóa ngày và múi giờ

Ngày là một phần của khóa ghép. Nếu Ads dùng Date nhưng Orders dùng Date & Time hoặc Text, các giá trị có thể không khớp.

Ví dụ:

- Ads Date: 2025-04-01.
- Order Timestamp: 2025-04-01 08:15:00.
- Order Date Text: "01/04/2025".

Các giá trị này cần được chuẩn hóa thành kiểu Date và cùng múi giờ.

Nếu Order Timestamp là Date & Time, có thể tạo calculated field:

~~~text
DATE(Order Timestamp)
~~~

Nếu ngày đang ở dạng text, cần chuyển bằng PARSE_DATE với định dạng đầu vào chính xác, ví dụ:

~~~text
PARSE_DATE("%d/%m/%Y", Order Date Text)
~~~

Nếu timestamp nguồn lưu UTC nhưng báo cáo theo múi giờ Việt Nam, phải chuyển múi giờ trước khi lấy phần ngày. Không chỉ cắt timestamp UTC thành ngày rồi giả định đó là ngày nghiệp vụ.

### 6.1. Chọn đúng ngày attribution

Chi phí quảng cáo thường được ghi nhận theo ngày hoạt động hoặc ngày tương tác quảng cáo. Đơn hàng có thể được ghi nhận theo ngày chuyển đổi.

Nếu một người nhấp quảng cáo ngày 1 nhưng đặt hàng ngày 3:

- Ghép chi phí theo ngày 1 với đơn hàng theo ngày 3 sẽ không khớp nếu dùng cùng ngày.
- Ghép theo ngày chuyển đổi sẽ tạo báo cáo theo ngày ghi nhận đơn.
- Ghép theo ngày tương tác cần dữ liệu attribution có khả năng gán đơn về ngày tương tác.

Vì vậy, phải chọn một định nghĩa ngày thống nhất. Báo cáo ROAS theo ngày chuyển đổi không đồng nghĩa với ROAS theo cohort nhấp quảng cáo. Nếu cần đo hiệu quả theo ngày nhấp, hãy dùng Attribution Date từ hệ thống attribution đã được xác nhận.

## 7. Chuẩn hóa Channel và Campaign Key

### 7.1. Chuẩn hóa Channel

Nguồn Orders có thể ghi "google", "Google", "facebook", "instagram", "paid_social" hoặc "cpc". Cần quy về bộ giá trị chung.

Ví dụ calculated field trong Orders:

~~~text
CASE
  WHEN LOWER(TRIM(Source)) = "google"
       AND LOWER(TRIM(Medium)) = "cpc"
    THEN "google_ads"
  WHEN LOWER(TRIM(Source)) IN ("facebook", "instagram", "meta")
       AND LOWER(TRIM(Medium)) = "paid_social"
    THEN "meta_ads"
  ELSE "other_or_unattributed"
END
~~~

Đây chỉ là ví dụ. Quy tắc mapping thực tế cần dựa trên UTM convention của tổ chức. Không mặc định mọi traffic có medium = cpc đều đến từ Google Ads.

Trong nguồn quảng cáo, tạo Channel Key cố định tương ứng, ví dụ "google_ads" và "meta_ads".

### 7.2. Chuẩn hóa Campaign ID

Nếu Campaign ID có kiểu Number ở một nguồn và Text ở nguồn khác, hãy chuyển về cùng kiểu Text.

Ví dụ:

~~~text
TRIM(CAST(Campaign ID AS TEXT))
~~~

Nếu cần dùng một khóa ghép, nên tạo ở warehouse hoặc tạo trường chuẩn hóa có cùng quy tắc ở cả hai nguồn. Thành phần khóa cần gồm đủ nền tảng/tài khoản nếu ID không duy nhất toàn cục.

### 7.3. Kiểm tra trước khi ghép

Tạo bảng kiểm tra để xem:

- Có bao nhiêu Channel Key khác nhau ở mỗi nguồn?
- Có bao nhiêu Campaign ID NULL?
- Có bao nhiêu Campaign ID không tìm được mapping?
- Có Campaign Key trùng với nhiều Campaign Name không?
- Có giá trị Date sai kiểu hoặc sai múi giờ không?

Chỉ tiến hành blend sau khi khóa ghép có ý nghĩa và tỷ lệ khớp đã được đo.

## 8. Chọn loại Join phù hợp

Data Studio hỗ trợ Inner, Left Outer, Right Outer, Full Outer và Cross Join cho Blend.

| Join | Kết quả | Khi phù hợp |
|---|---|---|
| Inner | Chỉ giữ các khóa khớp ở hai bên. | Chỉ phân tích nhóm có cả chi phí và đơn hàng. |
| Left Outer | Giữ tất cả khóa ở bảng bên trái và phần khớp bên phải. | Lấy Ads làm bảng trái để giữ chiến dịch đã chi tiền dù chưa có đơn. |
| Right Outer | Giữ tất cả khóa ở bảng bên phải và phần khớp bên trái. | Lấy Orders làm phía được bảo toàn. |
| Full Outer | Giữ khóa từ cả hai bên, kể cả không khớp. | Cần thấy cả chi phí không có đơn và đơn không có chi phí ghép được. |
| Cross Join | Kết hợp mọi cặp bản ghi. | Hiếm khi phù hợp cho bài toán này; có thể làm tăng dữ liệu rất lớn. |

### 8.1. Lựa chọn cho báo cáo hiệu quả quảng cáo

Trong ví dụ chính, đặt Ads ở bảng đầu tiên (bên trái) và dùng Left Outer Join.

Kết quả:

- Chiến dịch có chi phí nhưng chưa có đơn vẫn xuất hiện.
- Chiến dịch có đơn khớp được sẽ có thêm Orders và Attributed Revenue.
- Đơn hàng không có bản ghi Ads khớp sẽ không xuất hiện trong blend Left Outer này.

Nếu cần đối soát toàn bộ đơn hàng, kể cả đơn không có chi phí quảng cáo tương ứng, cân nhắc Full Outer Join hoặc báo cáo riêng phần đơn chưa quy thuộc. Khi dùng Full Outer, các dimension từ hai phía có thể bị NULL; cần tạo dimension hiển thị thống nhất bằng COALESCE/IFNULL sau khi kiểm tra ý nghĩa.

Không dùng Inner Join nếu mục tiêu là tìm chiến dịch đã tiêu tiền nhưng chưa có chuyển đổi, vì những chiến dịch đó sẽ bị loại.

## 9. Hiểu cơ chế pre-aggregation của Blend

Đây là điểm quan trọng nhất để tránh nhân số liệu.

Trước khi ghép, Data Studio nhóm và tổng hợp dữ liệu trong từng bảng dựa trên các dimension được chọn ở Blend Editor. Sau đó mới thực hiện join.

Với grain ngày-kênh-tài khoản-chiến dịch:

- Ads được tổng hợp chi phí, clicks và impressions theo bốn dimension.
- Orders được tổng hợp số đơn duy nhất và doanh thu quy thuộc theo cùng bốn dimension.
- Hai bảng sau đó được nối theo các khóa tương ứng.

Nếu thêm Order ID vào danh sách dimension của bảng Orders, grain có thể chuyển thành từng đơn hàng. Khi một dòng Ads ghép với nhiều đơn, chi phí Ads có thể lặp theo từng đơn và bị cộng nhiều lần ở biểu đồ.

Trong bài này, không đưa Order ID vào dimension của Blend. Hãy đưa Order ID vào metric với aggregation Count Distinct để đếm đơn duy nhất ở grain mục tiêu.

Ngược lại, nếu mục tiêu là giữ từng giao dịch riêng lẻ để kiểm toán, cần có unique row ID trong danh sách dimension và thiết kế lại mô hình ghép cho phù hợp. Không dùng cấu hình chi tiết từng dòng rồi mong nó tự hoạt động như một bảng tổng hợp ngày-campaign.

## 10. Chuẩn bị metric trong từng nguồn

### 10.1. Ads Daily

Trong bảng Ads của Blend Editor, chọn:

**Dimensions**

- Ad Date.
- Channel Key.
- Account ID.
- Campaign ID.
- Campaign Name chỉ khi mỗi tổ hợp ngày-kênh-tài khoản-campaign có một tên duy nhất; dùng để hiển thị, không dùng làm khóa.

**Metrics**

- Cost: Sum.
- Clicks: Sum.
- Impressions: Sum.

Không đưa CTR hoặc CPC đã được tính sẵn vào làm metric chính nếu cần tính lại tổng ở các cấp ngày, kênh hoặc chiến dịch. Hãy dùng các metric cơ sở có tính cộng được.

### 10.2. Orders

Trong bảng Orders của Blend Editor, chọn:

**Dimensions**

- Attribution Date.
- Channel Key.
- Account ID.
- Campaign ID.

**Metrics**

- Order ID với aggregation Count Distinct.
- Attributed Net Revenue với aggregation Sum.

Nếu connector không cho phép Count Distinct trên Order ID hoặc trường đang là metric đã tổng hợp sẵn, cần chuẩn bị dữ liệu ở BigQuery/warehouse hoặc một nguồn có Order ID ở dạng dimension chưa tổng hợp.

Nếu Orders là bảng order-line, Order ID vẫn cần Count Distinct; doanh thu phải lấy từ giá trị dòng hàng hoặc được tổng hợp ở grain đơn trước. Không cộng tổng đơn bị lặp trên từng dòng hàng.

## 11. Tạo Blend trong Data Studio

Có thể tạo blend trực tiếp từ chart hoặc qua Blend Editor.

### 11.1. Mở Blend Editor

Cách 1:

1. Chọn một chart trong báo cáo.
2. Trong phần Data source của Properties panel, chọn **Blend Data** hoặc **+ BLEND DATA**.
3. Thêm data source Ads Daily.
4. Thêm data source Orders.

Cách 2:

1. Mở menu **Resource**.
2. Chọn **Manage blended data**.
3. Chọn **Add a blend**.
4. Thêm các data source cần thiết.

### 11.2. Cấu hình bảng Ads ở bên trái

1. Chọn nguồn Ads Daily làm bảng đầu tiên.
2. Thêm Ad Date, Channel Key, Account ID và Campaign ID vào Dimensions.
3. Thêm Cost, Clicks và Impressions vào Metrics.
4. Kiểm tra aggregation của từng metric.
5. Đặt tên bảng dễ hiểu như Ads Daily.

### 11.3. Thêm bảng Orders

1. Chọn **Merge another table**.
2. Chọn nguồn Orders.
3. Thêm Attribution Date, Channel Key, Account ID và Campaign ID vào Dimensions.
4. Thêm Order ID với aggregation Count Distinct.
5. Thêm Attributed Net Revenue với aggregation Sum.
6. Đặt tên bảng Orders Daily.

### 11.4. Cấu hình Merge Conditions

Chọn hộp cấu hình join giữa Ads và Orders.

Đặt:

- Join operator: Left Outer.
- Ads Ad Date = Orders Attribution Date.
- Ads Channel Key = Orders Channel Key.
- Ads Account ID = Orders Account ID.
- Ads Campaign ID = Orders Campaign ID.

Các trường không cần cùng tên, nhưng giá trị và kiểu dữ liệu phải tương thích. Điều kiện join trong Blend chỉ hỗ trợ so sánh bằng giữa các trường.

Nếu hai bảng có trường Campaign ID khác kiểu hoặc giá trị chưa chuẩn hóa, hãy sửa trước khi lưu blend.

### 11.5. Lưu và kiểm tra field

1. Kiểm tra các trường trong Included dimensions and metrics.
2. Bật Hide repeated merge fields nếu muốn chỉ giữ một bản của trường khóa trong output.
3. Chọn Save.
4. Quay lại chart và chọn blend làm data source.
5. Kiểm tra các field ngày, kênh, chiến dịch và metric có sẵn.

Blend có thể chứa tối đa năm bảng. Một blend phải dùng cùng một loại thao tác: toàn bộ là joins hoặc toàn bộ là unions; không trộn hai loại trong cùng blend.

## 12. Bộ dữ liệu mẫu

Giả sử báo cáo sử dụng đồng VND và dữ liệu đã được chuẩn hóa theo ngày attribution đã thống nhất.

### 12.1. Ads Daily

| Date | Channel Key | Account ID | Campaign ID | Cost | Clicks | Impressions |
|---|---|---|---|---:|---:|---:|
| 2025-04-01 | google_ads | GA-01 | G-001 | 1.000.000 | 100 | 5.000 |
| 2025-04-01 | meta_ads | MA-01 | M-009 | 800.000 | 80 | 4.000 |
| 2025-04-02 | google_ads | GA-01 | G-001 | 1.200.000 | 120 | 6.000 |
| 2025-04-02 | meta_ads | MA-01 | M-009 | 700.000 | 70 | 3.500 |
| 2025-04-03 | google_ads | GA-01 | G-001 | 900.000 | 90 | 4.500 |
| 2025-04-03 | meta_ads | MA-01 | M-009 | 1.000.000 | 100 | 5.000 |

### 12.2. Orders Daily sau khi tổng hợp

Bảng Orders nguồn có từng Order ID. Sau khi chọn dimension ngày, kênh, tài khoản và chiến dịch, cùng các metric Count Distinct Order ID và Sum Attributed Net Revenue, dữ liệu minh họa có kết quả:

| Date | Channel Key | Account ID | Campaign ID | Orders | Attributed Net Revenue |
|---|---|---|---|---:|---:|
| 2025-04-01 | google_ads | GA-01 | G-001 | 2 | 4.000.000 |
| 2025-04-01 | meta_ads | MA-01 | M-009 | 1 | 2.000.000 |
| 2025-04-02 | google_ads | GA-01 | G-001 | 3 | 4.500.000 |
| 2025-04-03 | google_ads | GA-01 | G-001 | 1 | 1.200.000 |
| 2025-04-03 | meta_ads | MA-01 | M-009 | 2 | 3.500.000 |

Ngày 2025-04-02 của Meta Ads không có dòng Orders vì không phát sinh đơn trong dữ liệu ví dụ. Left Outer Join vẫn giữ dòng chi phí quảng cáo của ngày đó.

## 13. Kết quả Blend sau khi ghép

Với Ads là bảng trái và Left Outer Join, kết quả theo ngày-kênh-chiến dịch:

| Date | Channel Key | Account ID | Campaign ID | Cost | Orders | Attributed Net Revenue |
|---|---|---|---|---:|---:|---:|
| 2025-04-01 | google_ads | GA-01 | G-001 | 1.000.000 | 2 | 4.000.000 |
| 2025-04-01 | meta_ads | MA-01 | M-009 | 800.000 | 1 | 2.000.000 |
| 2025-04-02 | google_ads | GA-01 | G-001 | 1.200.000 | 3 | 4.500.000 |
| 2025-04-02 | meta_ads | MA-01 | M-009 | 700.000 | NULL | NULL |
| 2025-04-03 | google_ads | GA-01 | G-001 | 900.000 | 1 | 1.200.000 |
| 2025-04-03 | meta_ads | MA-01 | M-009 | 1.000.000 | 2 | 3.500.000 |

NULL ở Orders và Revenue có nghĩa không có dòng Orders khớp trong bảng blend. Nếu kiểm tra xác nhận đây là ngày chiến dịch không có đơn, có thể hiển thị 0 trên chart. Nếu không khớp do lỗi Campaign ID hoặc ngày, phải xử lý nguyên nhân trước khi thay NULL bằng 0.

### 13.1. Tạo metric hiển thị 0 khi không có dòng khớp

Tạo calculated field trong chart hoặc blend:

~~~text
IFNULL(Orders, 0)
~~~

Đặt aggregation là Sum nếu trường được dùng như metric tổng hợp.

Tương tự:

~~~text
IFNULL(Attributed Net Revenue, 0)
~~~

Không áp dụng thay thế NULL một cách máy móc cho mọi trường. Campaign ID hoặc ngày bị thiếu là vấn đề chất lượng khóa, không phải số 0.

## 14. Tạo các KPI sau khi Blend

Vì metric từ các nguồn trở thành giá trị số có thể được tổng hợp lại trong blend, hãy tạo tỷ lệ bằng cách chia tổng của tử số cho tổng của mẫu số.

### 14.1. ROAS

~~~text
SUM(Attributed Net Revenue) / NULLIF(SUM(Cost), 0)
~~~

ROAS cho biết một đồng chi quảng cáo tạo ra bao nhiêu đồng doanh thu được quy thuộc.

Nếu kết quả là 2,5, có nghĩa mỗi 1 đồng chi phí quảng cáo tương ứng 2,5 đồng doanh thu quy thuộc theo định nghĩa đang dùng.

### 14.2. CPA

~~~text
SUM(Cost) / NULLIF(SUM(Orders), 0)
~~~

CPA là chi phí quảng cáo trung bình cho một đơn hàng được tính trong phạm vi báo cáo.

### 14.3. CTR

~~~text
SUM(Clicks) / NULLIF(SUM(Impressions), 0)
~~~

Định dạng kết quả là Percent.

### 14.4. CPC

~~~text
SUM(Cost) / NULLIF(SUM(Clicks), 0)
~~~

CPC là chi phí trung bình cho một lượt nhấp.

### 14.5. Vì sao phải dùng tỷ lệ của tổng?

Không tính ROAS ở từng dòng rồi SUM hoặc AVG các tỷ lệ đó để ra tổng toàn chiến dịch.

Công thức đúng ở cấp tổng:

\[
ROAS = \frac{\sum Attributed\ Revenue}{\sum Cost}
\]

CPA:

\[
CPA = \frac{\sum Cost}{\sum Orders}
\]

CTR:

\[
CTR = \frac{\sum Clicks}{\sum Impressions}
\]

Cách này giữ đúng trọng số của các ngày và chiến dịch có quy mô khác nhau. Nếu tính tỷ lệ từng ngày rồi lấy trung bình đơn giản, ngày chi tiêu nhỏ có thể được cho trọng số bằng ngày chi tiêu lớn.

## 15. Đối chiếu kết quả theo kênh

Tổng hợp dữ liệu mẫu:

| Channel | Cost | Clicks | Impressions | Orders | Revenue |
|---|---:|---:|---:|---:|---:|
| google_ads | 3.100.000 | 310 | 15.500 | 6 | 9.700.000 |
| meta_ads | 2.500.000 | 250 | 12.500 | 3 | 5.500.000 |
| **Total** | **5.600.000** | **560** | **28.000** | **9** | **15.200.000** |

KPI:

| Channel | CTR | CPC | CPA | ROAS |
|---|---:|---:|---:|---:|
| google_ads | 2,00% | 10.000 | 516.667 | 3,13x |
| meta_ads | 2,00% | 10.000 | 833.333 | 2,20x |
| **Total** | **2,00%** | **10.000** | **622.222** | **2,71x** |

Kiểm tra phép tính:

- Google Ads ROAS = 9.700.000 / 3.100.000 = 3,13.
- Meta Ads ROAS = 5.500.000 / 2.500.000 = 2,20.
- Tổng ROAS = 15.200.000 / 5.600.000 = 2,71.
- Tổng CPA = 5.600.000 / 9 = 622.222.

Tổng ROAS không phải trung bình cộng của 3,13 và 2,20. Nó là tổng doanh thu chia tổng chi phí.

## 16. Tránh lỗi với metric tỷ lệ đã tổng hợp sẵn

Một số connector quảng cáo trả sẵn metric tỷ lệ như CTR, CPC hoặc Conversion Rate. Các metric này có thể đã được tính ở nguồn trước khi Data Studio nhận dữ liệu.

Nếu blend cần tính lại ở cấp ngày, kênh hoặc chiến dịch, hãy dùng các metric cơ sở:

- Clicks.
- Impressions.
- Cost.
- Orders.
- Attributed Revenue.

Sau đó tạo tỷ lệ bằng tổng của các metric cơ sở.

Không SUM CTR theo từng ngày. Không AVG CPA theo từng chiến dịch nếu mục tiêu là CPA toàn tài khoản. Các ratio metric đã được tổng hợp sẵn có thể không cho phép tái tổng hợp và có thể gây lỗi như "Unable to aggregate ratio metrics".

## 17. Xử lý bản ghi không khớp

Sau khi blend, hãy kiểm tra ít nhất ba nhóm:

1. Ads có chi phí nhưng không có Orders khớp.
2. Orders có doanh thu nhưng không có Ads khớp.
3. Bản ghi không khớp do lỗi ngày, channel hoặc campaign key.

Với Left Outer Join từ Ads:

- Nhóm 1 vẫn được giữ.
- Nhóm 2 bị loại khỏi blend.
- Nhóm 3 có thể xuất hiện dưới dạng NULL ở phía Orders.

Nếu cần nhóm 2 để đối soát, tạo thêm báo cáo Orders chưa quy thuộc hoặc dùng Full Outer Join.

### 17.1. Full Outer Join và dimension hiển thị

Full Outer giữ bản ghi ở cả hai bên. Khi một bên không có khóa tương ứng, dimension của bên đó có thể NULL.

Có thể tạo trường hiển thị thống nhất, ví dụ:

~~~text
COALESCE(Ads Date, Orders Attribution Date)
~~~

Tương tự với Channel Key và Campaign ID. Chỉ dùng COALESCE sau khi xác định hai field cùng biểu diễn một khái niệm và có kiểu dữ liệu tương thích.

### 17.2. Không khớp không đồng nghĩa không có chuyển đổi

Một chiến dịch không có Orders khớp có thể do:

- Thực sự không có đơn.
- UTM không được ghi nhận.
- Campaign ID chưa được mapping.
- Order Date và Ad Date lệch múi giờ.
- Attribution Date khác ngày tương tác.
- Trạng thái đơn bị loại bởi filter.
- Bộ lọc ngày chỉ áp dụng cho một phía.

Tạo bảng kiểm tra riêng cho unmatched keys trước khi kết luận chiến dịch không hiệu quả.

## 18. Bộ lọc trước và sau Blend

Data Studio truy vấn từng bảng trong blend trước, áp dụng date range, filter và calculated field của bảng, sau đó mới join các kết quả.

Có hai vị trí cần phân biệt:

- **Pre-blend:** filter đặt trong từng bảng của Blend Editor, giới hạn dữ liệu trước khi join.
- **Post-blend:** filter đặt trên chart sử dụng blend, giới hạn kết quả sau khi ghép.

Ví dụ:

- Ads Table có filter chỉ lấy Google Ads.
- Orders Table có filter chỉ lấy trạng thái đơn PAID.
- Chart filter chỉ hiển thị chiến dịch G-001.

Ba filter này tác động ở các bước khác nhau. Nếu đặt filter trạng thái PAID sau blend nhưng field đó không tồn tại trong blend, chart có thể không lọc được.

### 18.1. Date Range Control

Để người dùng chọn khoảng ngày:

1. Đảm bảo blend có Date field chuẩn.
2. Đặt Date Range Dimension phù hợp trên chart.
3. Kiểm tra date range áp dụng tới cả hai bảng nguồn.
4. Kiểm tra bộ lọc ở từng bảng và ở chart.
5. So sánh số dòng trước và sau khi thay đổi khoảng ngày.

Nếu một bảng dùng Ad Date và bảng kia dùng Order Date không cùng định nghĩa, date control có thể tạo ra báo cáo lệch. Hãy dùng cùng trường Report Date theo quy tắc attribution đã thống nhất.

## 19. Kiểm tra chất lượng và đối soát

Không nghiệm thu blend chỉ vì chart đã hiển thị số liệu.

### 19.1. Kiểm tra từng nguồn trước khi ghép

Đối với Ads:

- Tổng Cost khớp nền tảng.
- Tổng Clicks và Impressions khớp.
- Campaign ID không bị trống ngoài dự kiến.
- Date đúng timezone và reporting period.

Đối với Orders:

- Order ID không bị mất hoặc nhân đôi ngoài dự kiến.
- Count Distinct Order ID khớp hệ thống đơn hàng.
- Attributed Revenue khớp định nghĩa Finance/Marketing.
- Đơn hủy và hoàn được xử lý đúng.

### 19.2. Kiểm tra khóa ghép

Tạo bảng hoặc scorecard để đo:

- Số khóa ngày-kênh-tài khoản-chiến dịch ở Ads.
- Số khóa ở Orders.
- Số khóa khớp.
- Số khóa Ads không khớp Orders.
- Số khóa Orders không khớp Ads.

Tỷ lệ khớp:

\[
Match\ Rate = \frac{Matched\ Keys}{Eligible\ Keys}
\]

Mẫu số cần được định nghĩa rõ là số khóa ở Ads, Orders hay hợp của cả hai. Không dùng một tỷ lệ match chung nếu chưa nêu population.

### 19.3. Đối soát tổng

| Kiểm tra | Kết quả mong đợi |
|---|---|
| SUM(Cost) trong Ads nguồn | Bằng SUM(Cost) trong blend ở cùng phạm vi. |
| SUM(Attributed Revenue) trong Orders nguồn | Bằng tổng doanh thu quy thuộc sau blend nếu dùng phạm vi và join phù hợp. |
| Count Distinct Order ID | Khớp số đơn đủ điều kiện. |
| Tổng theo ngày | Cộng được về tổng kỳ khi metric là additive. |
| Tổng theo kênh | Cộng được về tổng toàn kênh nếu các nhóm loại trừ lẫn nhau. |
| ROAS tổng | Tổng Revenue / Tổng Cost. |

Nếu Left Outer Join loại các đơn không có Ads match, tổng Revenue trong blend có thể thấp hơn tổng Revenue toàn Orders. Đây là khác biệt do phạm vi dữ liệu, không nhất thiết là lỗi phép tính.

## 20. Giới hạn và tối ưu hiệu năng

Blend có một số giới hạn cần biết:

- Tối đa năm bảng trong một blend.
- Một blend chỉ dùng joins hoặc unions, không trộn hai loại.
- Join condition chỉ hỗ trợ so sánh bằng.
- Thứ tự bảng ảnh hưởng kết quả; các join được xử lý từ trái sang phải.
- Blend được nhúng trong report nơi tạo, không phải đối tượng reusable dùng chung trực tiếp cho mọi report.
- Blend kế thừa data freshness và credentials từ các data source thành phần.

### 20.1. Chỉ đưa field cần thiết vào Blend

Không đưa mọi dimension và metric vào Blend Editor. Blend lớn có thể làm chậm chart và tăng chi phí truy vấn ở các dịch vụ tính phí.

Chỉ giữ:

- Date.
- Channel Key.
- Account ID.
- Campaign ID.
- Campaign Name nếu cần.
- Cost, Clicks, Impressions.
- Orders, Attributed Net Revenue.

### 20.2. Kiểm tra data freshness

Các connector có chu kỳ làm mới khác nhau. Blend không có cấu hình freshness riêng; nó kế thừa thiết lập từ các nguồn.

Nếu Ads cập nhật chậm hơn Orders, người dùng có thể nhìn thấy hai nguồn có thời điểm dữ liệu khác nhau. Hãy ghi rõ thời điểm cập nhật và tránh so sánh số liệu vừa phát sinh với nguồn chưa refresh.

### 20.3. Khi nào nên chuyển sang BigQuery hoặc warehouse?

Nên xử lý ghép ở tầng dữ liệu nếu:

- Cần tái sử dụng logic cho nhiều báo cáo.
- Dữ liệu lớn hoặc blend chạy chậm.
- Cần join theo quy tắc phức tạp hơn equality.
- Cần xử lý attribution window hoặc lịch sử mapping.
- Cần full outer và chuẩn hóa khóa ở quy mô lớn.
- Cần kiểm soát chính xác grain, deduplication và dữ liệu lịch sử.
- Cần audit và kiểm thử tự động.

Blend phù hợp cho nhu cầu báo cáo gọn, số nguồn ít và logic ghép tương đối rõ. Warehouse phù hợp hơn khi phép ghép trở thành logic nghiệp vụ dùng chung.

## 21. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Chi phí quảng cáo tăng gấp nhiều lần | Orders đang ở grain từng đơn hoặc từng dòng hàng khi join. | Tổng hợp hai bảng về cùng grain trước khi blend. |
| Không có đơn hàng nào khớp | Campaign ID, channel hoặc date không đồng nhất. | Chuẩn hóa khóa và kiểm tra mapping. |
| Ngày không khớp dù cùng ngày hiển thị | Một bên Date, bên kia Date & Time/Text hoặc khác timezone. | Chuẩn hóa kiểu Date và timezone. |
| Chiến dịch bị gộp sai | Dùng Campaign Name thay Campaign ID. | Dùng khóa chiến dịch ổn định và Account ID/Platform. |
| ROAS tổng sai | SUM hoặc AVG các ROAS từng dòng. | Tính SUM(Revenue) / SUM(Cost). |
| CPA tổng sai | Lấy trung bình CPA từng chiến dịch. | Tính SUM(Cost) / SUM(Orders). |
| CTR không thể tái tổng hợp | Dùng ratio metric đã được connector tính sẵn. | Dùng Clicks và Impressions để tính lại. |
| Không thấy đơn không có chi phí | Ads được đặt bên trái với Left Outer Join. | Dùng Full Outer hoặc báo cáo Orders chưa quy thuộc riêng. |
| Chiến dịch không có đơn biến mất | Dùng Inner Join. | Dùng Left Outer từ Ads nếu cần giữ chi phí không có chuyển đổi. |
| NULL bị thay bằng 0 quá sớm | Dữ liệu chưa khớp bị coi là không có đơn. | Kiểm tra unmatched keys trước khi dùng IFNULL. |
| Bộ lọc ngày chỉ ảnh hưởng một nguồn | Filter đặt pre-blend hoặc post-blend không đúng. | Kiểm tra date range và filter ở từng bảng, chart. |
| Tổng đơn hàng bị tăng | Dùng COUNT thay vì Count Distinct Order ID. | Dùng Count Distinct trên Order ID. |
| Blend chạy chậm | Chọn quá nhiều field hoặc dữ liệu quá lớn. | Giảm field, giảm date range hoặc xử lý ở warehouse. |
| Tổng revenue trong blend thấp hơn Orders nguồn | Left join loại các đơn không có Ads match. | Xác định phạm vi KPI hoặc dùng Full Outer. |
| ROAS không phản ánh hành vi click-to-order | Dùng ngày chuyển đổi so với ngày chi phí mà không thống nhất attribution. | Chọn attribution date và cửa sổ quy thuộc rõ ràng. |

## 22. Bài tập độc lập: ghép Ads và Orders theo ngày, kênh, chiến dịch

Một doanh nghiệp chạy hai chiến dịch:

- Google Ads, Campaign ID G-001.
- Meta Ads, Campaign ID M-009.

Báo cáo dùng VND. Dữ liệu Ads Daily:

| Date | Channel | Account ID | Campaign ID | Cost | Clicks | Impressions |
|---|---|---|---|---:|---:|---:|
| 2025-04-01 | google_ads | GA-01 | G-001 | 1.000.000 | 100 | 5.000 |
| 2025-04-01 | meta_ads | MA-01 | M-009 | 800.000 | 80 | 4.000 |
| 2025-04-02 | google_ads | GA-01 | G-001 | 1.200.000 | 120 | 6.000 |
| 2025-04-02 | meta_ads | MA-01 | M-009 | 700.000 | 70 | 3.500 |
| 2025-04-03 | google_ads | GA-01 | G-001 | 900.000 | 90 | 4.500 |
| 2025-04-03 | meta_ads | MA-01 | M-009 | 1.000.000 | 100 | 5.000 |

Nguồn Orders có các đơn đã được gán Campaign ID theo quy tắc attribution đã phê duyệt:

| Order ID | Attribution Date | Channel | Account ID | Campaign ID | Attributed Net Revenue |
|---|---|---|---|---|---:|
| O101 | 2025-04-01 | google_ads | GA-01 | G-001 | 2.500.000 |
| O102 | 2025-04-01 | google_ads | GA-01 | G-001 | 1.500.000 |
| O103 | 2025-04-01 | meta_ads | MA-01 | M-009 | 2.000.000 |
| O104 | 2025-04-02 | google_ads | GA-01 | G-001 | 3.000.000 |
| O105 | 2025-04-02 | google_ads | GA-01 | G-001 | 1.000.000 |
| O106 | 2025-04-02 | google_ads | GA-01 | G-001 | 500.000 |
| O107 | 2025-04-03 | google_ads | GA-01 | G-001 | 1.200.000 |
| O108 | 2025-04-03 | meta_ads | MA-01 | M-009 | 2.000.000 |
| O109 | 2025-04-03 | meta_ads | MA-01 | M-009 | 1.500.000 |

Giả định dữ liệu đã dùng cùng timezone, Account ID tương ứng và cùng quy tắc attribution date. Mỗi đơn được tính một lần. Doanh thu đã là Attributed Net Revenue theo định nghĩa của bài.

### 22.1. Yêu cầu

1. Xác định grain của Ads và Orders trước khi blend.
2. Chọn dimension và metric cần thiết cho mỗi bảng.
3. Xác định các điều kiện merge.
4. Chọn join type để giữ chiến dịch đã chi tiền nhưng không có đơn.
5. Tính Orders bằng Count Distinct Order ID.
6. Tính tổng Cost, Clicks, Impressions và Attributed Revenue.
7. Tạo ROAS, CPA, CTR và CPC.
8. Giải thích vì sao không đưa Order ID vào danh sách dimension của blend.
9. Nêu cách xử lý nếu đơn hàng chỉ có UTM Campaign Name mà không có Campaign ID.
10. Giải thích cách báo cáo các đơn không có Ads match.
11. Đề xuất các bước kiểm tra ngày và timezone.
12. Nêu điều kiện để chuyển logic blend sang BigQuery.

### 22.2. Đáp án tự đối chiếu

**Grain:** ngày-kênh-tài khoản-chiến dịch.

**Join keys:** Ads Ad Date = Orders Attribution Date, Channel Key, Account ID và Campaign ID.

**Join type:** Ads là bảng trái, dùng Left Outer Join để giữ các dòng chi phí quảng cáo dù không có đơn.

**Kết quả theo kênh:**

| Channel | Cost | Orders | Revenue |
|---|---:|---:|---:|
| google_ads | 3.100.000 | 6 | 9.700.000 |
| meta_ads | 2.500.000 | 3 | 5.500.000 |
| **Total** | **5.600.000** | **9** | **15.200.000** |

**KPI:**

| KPI | Kết quả |
|---|---:|
| ROAS Google Ads | 3,13x |
| ROAS Meta Ads | 2,20x |
| ROAS tổng | 2,71x |
| CPA Google Ads | 516.667 VND |
| CPA Meta Ads | 833.333 VND |
| CPA tổng | 622.222 VND |
| CTR tổng | 2,00% |
| CPC tổng | 10.000 VND |

Ngày 2025-04-02 của Meta có Cost 700.000 nhưng không có Orders. Left Outer Join giữ dòng đó. Orders và Revenue có thể hiển thị 0 sau khi xác nhận không có bản ghi khớp thực sự.

Nếu chỉ có UTM Campaign Name, cần bảng mapping sang Campaign ID chuẩn. Không nối bằng tên tự do nếu tên có thể trùng hoặc thay đổi.

## 23. Checklist nghiệm thu báo cáo Ads và Orders

### Nguồn và định nghĩa

- [ ] Đã xác định nguồn Ads và Orders.
- [ ] Đã xác định grain của từng nguồn.
- [ ] Đã thống nhất định nghĩa Orders và Attributed Net Revenue.
- [ ] Đã thống nhất attribution model, attribution window và ngày quy thuộc.
- [ ] Đã thống nhất tiền tệ và timezone.
- [ ] Đã xác định cách xử lý đơn hủy, hoàn và hoàn một phần.

### Khóa ghép và Blend

- [ ] Date ở hai nguồn cùng kiểu và cùng timezone.
- [ ] Channel Key đã được chuẩn hóa.
- [ ] Campaign ID đã được mapping.
- [ ] Account ID/Platform được thêm nếu cần phân biệt khóa.
- [ ] Không dùng Campaign Name làm khóa duy nhất.
- [ ] Các dimension của hai bảng đưa về cùng grain.
- [ ] Order ID dùng Count Distinct, không đưa vào dimension nếu mục tiêu là tổng hợp ngày-campaign.
- [ ] Join type phù hợp với mục tiêu giữ dữ liệu.
- [ ] Blend chỉ chứa các field cần thiết.
- [ ] Đã kiểm tra giới hạn số bảng và thứ tự join.

### KPI và đối soát

- [ ] ROAS tính bằng SUM(Revenue) / SUM(Cost).
- [ ] CPA tính bằng SUM(Cost) / SUM(Orders).
- [ ] CTR tính bằng SUM(Clicks) / SUM(Impressions).
- [ ] CPC tính bằng SUM(Cost) / SUM(Clicks).
- [ ] Không cộng hoặc lấy trung bình ratio metric đã tính sẵn.
- [ ] Đã kiểm tra unmatched keys ở cả hai phía.
- [ ] Đã đối soát Cost với nền tảng quảng cáo.
- [ ] Đã đối soát Orders và Revenue với hệ thống đơn hàng.
- [ ] Đã kiểm tra date range và filter pre-blend/post-blend.
- [ ] Đã kiểm tra data freshness và credentials của các nguồn.
- [ ] Đã thử chart theo ngày, kênh, chiến dịch và tổng kỳ.

## 24. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Google Data Studio hiện hành khi thiết kế Blend:

1. [How blends work in Data Studio](https://docs.cloud.google.com/data-studio/how-blends-work) — cơ chế blend, pre-aggregation, join type và merge conditions.
2. [Create, edit, and manage blends](https://docs.cloud.google.com/data-studio/create-edit-and-manage-blends) — thao tác tạo và chỉnh sửa blend.
3. [Blending tips and advanced concepts](https://docs.cloud.google.com/data-studio/blending-tips-and-advanced-concepts) — thứ tự join, pre-blend/post-blend filter, fanout và hiệu năng.
4. [Use blending to reaggregate data](https://docs.cloud.google.com/data-studio/use-blending-to-reaggregate-data) — cách tính lại tỷ lệ và tổng hợp metric trong blend.
5. [Dates and times](https://docs.cloud.google.com/data-studio/dates-and-times) — kiểu Date, Date & Time và trường ngày trong chart.
6. [DATE function](https://docs.cloud.google.com/data-studio/date) — chuyển Date & Time thành Date.
7. [COUNT_DISTINCT](https://docs.cloud.google.com/data-studio/countdistinct) — đếm ID duy nhất.
8. [What does the 'Unable to aggregate ratio metrics' error mean?](https://docs.cloud.google.com/data-studio/what-does-the-unable-to-aggregate-ratio-metrics-error-mean) — giới hạn khi tái tổng hợp metric tỷ lệ.
9. [Manage data freshness](https://docs.cloud.google.com/data-studio/manage-data-freshness) — cấu hình freshness, credentials và ảnh hưởng tới blend.

**Ghi nhớ:** Hãy đưa chi phí quảng cáo và đơn hàng về cùng grain ngày-kênh-tài khoản-chiến dịch trước khi ghép. Dùng khóa ổn định, ngày và múi giờ thống nhất, chọn join type đúng mục tiêu và tính ROAS/CPA từ tổng doanh thu, chi phí và đơn hàng. Blend chỉ đáng tin khi dữ liệu không khớp được phát hiện, định nghĩa attribution rõ ràng và kết quả được đối soát với từng nguồn gốc.
