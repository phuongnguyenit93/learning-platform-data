# Data Studio · Kết nối chi phí quảng cáo với giao dịch từ hai nguồn khác nhau

Một nhóm marketing theo dõi chi phí quảng cáo trong nền tảng quảng cáo, còn doanh thu và đơn hàng được ghi nhận trong website, CRM hoặc hệ thống thương mại điện tử. Khi hai nguồn nằm riêng, người làm BI thường phải xuất CSV, ghép bảng thủ công và tạo báo cáo lại mỗi kỳ. Khi kết nối trực tiếp mà không kiểm soát grain và khóa, một campaign có thể bị nhân doanh thu hoặc chi phí, làm ROAS và CPA sai.

Dự án này xây dựng báo cáo Data Studio kết hợp chi phí quảng cáo với giao dịch bán hàng từ hai nguồn khác nhau. Bài thực hành tập trung vào việc chuẩn hóa campaign ID, ngày, múi giờ, tiền tệ và trạng thái giao dịch; tổng hợp mỗi nguồn về cùng grain; sau đó blend theo khóa ghép phù hợp và tính KPI từ tổng tử số/mẫu số.

Trong tài liệu Google Cloud hiện hành, Looker Studio đã trở lại tên **Data Studio** từ tháng 4/2026. Một số bài viết hoặc giao diện cũ vẫn có thể dùng tên Looker Studio. Tên sản phẩm đổi không làm thay đổi nguyên tắc thiết kế dữ liệu của dự án.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định câu hỏi kinh doanh khi nối chi phí quảng cáo và giao dịch.
2. Phân biệt nguồn Ads, nguồn giao dịch và nguồn attribution.
3. Xác định grain của từng nguồn trước khi blend.
4. Chuẩn hóa campaign ID, UTM, ngày, múi giờ và tiền tệ.
5. Xây dựng bảng mapping campaign giữa hai hệ thống.
6. Tổng hợp dữ liệu quảng cáo và giao dịch về grain ngày-campaign.
7. Tạo blend trong Data Studio bằng nhiều điều kiện join.
8. Chọn join type phù hợp và kiểm tra bản ghi không khớp.
9. Tính Spend, Revenue, Conversions, ROAS, CPA, CPC, CTR, CVR và AOV.
10. Phân biệt attribution theo ngày chuyển đổi và cohort click.
11. Tránh fanout, duplicate transactions và double counting.
12. Thiết kế dashboard campaign performance.
13. Kiểm tra chất lượng, freshness, credentials và reconciliation.
14. Biết khi nào nên dùng Data Studio blend và khi nào nên xử lý ở warehouse.

## 1. Bài toán kinh doanh và kết quả cần bàn giao

### 1.1. Bối cảnh

Doanh nghiệp chạy quảng cáo trên Google Ads hoặc một nền tảng tương tự. Chi phí, lượt hiển thị và lượt nhấp nằm trong nguồn quảng cáo. Đơn hàng, giá trị giao dịch và trạng thái thanh toán nằm trong hệ thống thương mại điện tử hoặc CRM.

Ban marketing muốn trả lời:
- Campaign nào tiêu nhiều tiền nhất?
- Campaign nào mang lại nhiều đơn hàng?
- Chi phí cho một đơn hàng là bao nhiêu?
- Doanh thu được ghi nhận từ các campaign là bao nhiêu?
- ROAS của từng campaign và toàn bộ kênh là bao nhiêu?
- Campaign nào có nhiều click nhưng ít giao dịch?
- Có giao dịch nào chưa gắn được campaign?
- Dữ liệu hai nguồn đã cập nhật đến thời điểm nào?

### 1.2. Hai nguồn dữ liệu chính

| Nguồn | Dữ liệu chính | Ví dụ trường |
|---|---|---|
| Nguồn quảng cáo | Chi phí và hiệu suất phân phối quảng cáo | Date, Campaign ID, Impressions, Clicks, Cost |
| Nguồn giao dịch | Đơn hàng và doanh thu đã ghi nhận | Order ID, Paid Date, Campaign ID/UTM, Status, Net Revenue |

Có thể kết nối trực tiếp bằng connector, dùng Google Sheets làm vùng staging, hoặc nạp hai nguồn vào BigQuery rồi tạo bảng tổng hợp. Dự án mẫu sử dụng một nguồn Ads và một nguồn giao dịch đã được chuẩn hóa.

### 1.3. Kết quả cần bàn giao

- Tài liệu định nghĩa KPI và attribution.
- Data dictionary cho hai nguồn.
- Bảng mapping campaign.
- Hai bảng tổng hợp ở grain ngày-campaign.
- Blend kết nối hai bảng trong Data Studio.
- Dashboard tổng quan và chi tiết campaign.
- Trang kiểm tra dữ liệu không khớp và thời điểm cập nhật.
- Bộ kiểm thử số liệu và checklist nghiệm thu.

### 1.4. Phạm vi

Bài tập giả định doanh nghiệp có thể gắn giao dịch với campaign thông qua Campaign ID hoặc UTM đã được chuẩn hóa. Nếu nguồn giao dịch chỉ có ngày và doanh thu, không có campaign, UTM hoặc click identifier, không thể xác định doanh thu của từng campaign một cách đáng tin cậy chỉ bằng cách join theo ngày.

## 2. Xác định định nghĩa KPI trước khi kết nối

### 2.1. Spend

Spend là chi phí quảng cáo được ghi nhận theo quy tắc của nền tảng hoặc nguồn tài chính.

Cần xác định:
- Dùng Cost trong giao diện quảng cáo hay số tiền đã đối soát trên hóa đơn?
- Có bao gồm thuế, phí agency hoặc phí nền tảng không?
- Chi phí theo tài khoản hay theo campaign?
- Có cần quy đổi tiền tệ không?
- Có điều chỉnh credit/refund quảng cáo không?

Không trộn media spend với phí agency hoặc thuế nếu chưa có định nghĩa rõ.

### 2.2. Conversions

Conversion trong báo cáo có thể là:
- Đơn hàng tạo mới.
- Đơn hàng đã thanh toán.
- Đơn hàng hoàn tất.
- Lead hợp lệ.
- Một sự kiện GA4 được cấu hình là conversion.

Chọn một định nghĩa làm KPI chính. Với báo cáo doanh thu thương mại điện tử, ví dụ này dùng số đơn hàng đã thanh toán thành công và không phải đơn thử nghiệm.

Nếu dùng cả conversion do nền tảng Ads báo cáo và transaction từ hệ thống bán hàng, phải phân biệt rõ hai chỉ số. Chúng có thể khác do attribution model, cửa sổ chuyển đổi, timezone, consent, deduplication và cách ghi nhận trạng thái.

### 2.3. Revenue

Ví dụ này dùng Net Revenue trước hoàn tiền:

- Giá trị hàng hóa sau chiết khấu.
- Loại đơn test và đơn hủy.
- Không cộng trùng các dòng sản phẩm của cùng một order.
- Refund được theo dõi riêng hoặc trừ theo một chính sách đã thống nhất.
- Thuế, vận chuyển và phí được ghi rõ có bao gồm hay không.

Nếu cần Net Revenue sau hoàn tiền, phải xác định ngày ghi nhận refund và cách gắn refund về campaign/order gốc. Không trừ refund vào doanh thu của campaign trong một kỳ tùy ý mà không ghi rõ date basis.

### 2.4. Các KPI chính

| KPI | Công thức | Ý nghĩa |
|---|---|---|
| Ad Spend | Tổng chi phí quảng cáo | Ngân sách đã sử dụng |
| Impressions | Tổng lượt hiển thị | Quy mô phân phối |
| Clicks | Tổng lượt nhấp | Lưu lượng từ quảng cáo |
| Attributed Orders | Số order duy nhất được gán campaign | Chuyển đổi theo chính sách attribution |
| Attributed Revenue | Tổng doanh thu của order được gán campaign | Giá trị giao dịch |
| ROAS | Attributed Revenue / Ad Spend | Doanh thu trên một đơn vị chi phí |
| CPA | Ad Spend / Attributed Orders | Chi phí cho một chuyển đổi |
| CPC | Ad Spend / Clicks | Chi phí trung bình mỗi click |
| CTR | Clicks / Impressions | Tỷ lệ click |
| CVR | Attributed Orders / Clicks | Tỷ lệ chuyển đổi từ click |
| AOV | Attributed Revenue / Attributed Orders | Giá trị đơn hàng trung bình |

ROAS là tỷ số doanh thu/chi phí, không phải lợi nhuận. Để đánh giá lợi nhuận cần thêm giá vốn, margin, hoàn tiền, vận chuyển và chi phí liên quan.

### 2.5. Metric contract tối thiểu

| Trường | Ví dụ |
|---|---|
| Metric ID | MARKETING_ROAS |
| Định nghĩa | Attributed Net Revenue chia cho Ad Spend |
| Numerator | Net Revenue của paid orders được gán campaign |
| Denominator | Ad Spend theo campaign |
| Grain | Date + Campaign ID |
| Attribution | Last non-direct paid campaign trong cửa sổ được duyệt |
| Date basis | Conversion date theo timezone báo cáo |
| Currency | VND |
| Exclusions | Test orders, cancelled, unpaid |
| Owner | Marketing Analytics + Finance |
| Refresh SLA | Theo khả năng của từng nguồn |

Đây là ví dụ, không phải mặc định attribution model cho mọi doanh nghiệp. Marketing và Finance cần phê duyệt trước khi công bố ROAS chính thức.

## 3. Hiểu grain của hai nguồn

### 3.1. Grain nguồn quảng cáo

Nguồn quảng cáo thường có một dòng cho mỗi tổ hợp:
- Ngày báo cáo.
- Campaign.
- Có thể thêm Ad Group, Ad, Device hoặc Network.

Nếu báo cáo theo campaign/ngày và chỉ có một account, grain cần được chốt là:

**Một dòng cho mỗi Date + Campaign ID.**

Nếu kết hợp nhiều account mà Campaign ID không duy nhất toàn hệ thống, grain phải là Date + Account ID + Campaign ID.

Ví dụ:

| Date | Campaign ID | Cost | Impressions | Clicks |
|---|---|---:|---:|---:|
| 2026-11-01 | 101 | 1.000.000 | 10.000 | 500 |
| 2026-11-01 | 102 | 600.000 | 8.000 | 300 |
| 2026-11-02 | 101 | 800.000 | 8.000 | 400 |

Nếu nguồn Ads đang ở Ad Group grain, cần tổng hợp về campaign/day trước khi blend. Không join campaign/day với ad group/day mà không hiểu quan hệ cha-con.

### 3.2. Grain nguồn giao dịch

Nguồn giao dịch thường có một dòng cho mỗi order hoặc mỗi order line.

Nếu một order có nhiều sản phẩm:
- Order header có một dòng cho mỗi Order ID.
- Order line có nhiều dòng cho cùng Order ID.

Khi tính số đơn và doanh thu, phải xác định doanh thu nằm ở header hay line. Nếu revenue header bị lặp trên từng order line, tổng doanh thu sẽ bị nhân theo số sản phẩm.

Đối với báo cáo campaign/day và một account, grain đích là:

**Một dòng cho mỗi Conversion Date + Campaign ID.**

Nếu có nhiều account, thêm Account ID vào grain.

Từ order-level data, tổng hợp:
- COUNT DISTINCT Order ID.
- SUM Net Revenue của các order đủ điều kiện.

### 3.3. Vì sao phải đưa hai nguồn về cùng grain?

Nếu Ads có một dòng mỗi ngày-campaign nhưng Transactions có một dòng mỗi order, join trực tiếp có thể lặp Ad Spend cho từng order.

Ví dụ:
- Campaign 101 ngày 01/11 có Cost 1.000.000.
- Campaign 101 ngày đó có 20 đơn.
- Join Cost với 20 order rows làm Cost xuất hiện 20 lần.
- SUM Cost sau join thành 20.000.000.

Cách đúng là tổng hợp Orders thành một dòng ngày-campaign trước, rồi mới join với Ads daily campaign.

### 3.4. Grain quyết định phép tính

Các measure cộng được như Cost, Clicks, Impressions và Revenue có thể cộng sau khi bảo đảm không nhân bản dòng.

Các measure không cộng được như CTR, CPC, CPA, CVR và ROAS phải được tính lại từ tổng tử số/mẫu số. Không lấy trung bình đơn giản của các tỷ lệ từng campaign để tạo tỷ lệ toàn tài khoản.

## 4. Chuẩn hóa khóa campaign giữa hai nguồn

### 4.1. Không join chỉ bằng Campaign Name

Campaign name có thể:
- Bị đổi tên.
- Có khoảng trắng hoặc ký tự khác nhau.
- Trùng giữa hai tài khoản.
- Khác dấu, chữ hoa/thường.
- Có tên cũ trong dữ liệu lịch sử.

Ưu tiên khóa ổn định như:
- Google Ads Campaign ID.
- Platform Account ID + Campaign ID.
- UTM ID nếu hệ thống đã chuẩn hóa.
- Bảng mapping được quản trị.

Tên campaign dùng để hiển thị, không nên là khóa duy nhất nếu có ID ổn định.

### 4.2. Campaign ID và UTM

Nguồn Ads có thể chứa Campaign ID số 101, trong khi website lưu utm_campaign như spring_sale_search.

Tạo bảng mapping:

| Platform | Account ID | Campaign ID | UTM Campaign | Valid From | Valid To |
|---|---|---|---|---|---|
| Google Ads | ACC01 | 101 | spring_sale_search | 2026-01-01 | 2026-12-31 |
| Google Ads | ACC01 | 102 | brand_vn | 2026-01-01 | 2026-12-31 |

Bảng mapping cần có:
- Platform.
- Account ID.
- Campaign ID.
- UTM ID hoặc UTM Campaign.
- Ngày hiệu lực.
- Trạng thái.
- Người chịu trách nhiệm.

Nếu tên campaign được tái sử dụng, phải dùng effective date hoặc một ID riêng để tránh gán giao dịch lịch sử vào campaign mới.

### 4.3. Chuẩn hóa giá trị UTM

Các thao tác thường cần:
- Trim khoảng trắng.
- Chuẩn hóa chữ hoa/thường.
- Xử lý URL encoding.
- Chuẩn hóa dấu gạch nối và dấu gạch dưới.
- Xử lý giá trị null.
- Tách source, medium, campaign và campaign ID.
- Giữ raw value để truy vết.

Không tự động gộp hai campaign chỉ vì tên gần giống nhau. Mọi quy tắc mapping phải có owner và bằng chứng.

### 4.4. Khi không có campaign key

Nếu transaction source chỉ có:
- Transaction Date.
- Revenue.
- Không có Campaign ID, UTM, click ID hoặc attribution dimension.

Không thể biết campaign nào tạo ra doanh thu. Join theo Date sẽ gắn cùng một tổng doanh thu ngày cho mọi campaign chạy trong ngày đó, khiến ROAS sai.

Các hướng xử lý:
1. Bổ sung UTM tracking vào landing page và lưu campaign khi tạo order.
2. Dùng GA4 hoặc attribution source có campaign dimension phù hợp.
3. Dùng click identifier nếu có cơ sở pháp lý, consent và hệ thống xử lý phù hợp.
4. Ghi phần giao dịch chưa xác định campaign vào Unattributed, không phân bổ tùy ý.

## 5. Xác định attribution và date basis

### 5.1. Attribution là gì?

Attribution là quy tắc gán một chuyển đổi hoặc doanh thu cho một nguồn/campaign/tương tác marketing.

Ví dụ:
- First click: gán cho tương tác đầu tiên.
- Last click: gán cho tương tác cuối cùng theo phạm vi được định nghĩa.
- Last non-direct click: bỏ qua direct khi chọn tương tác trước đó.
- Data-driven: phân bổ theo mô hình dữ liệu của nền tảng.
- Position-based: chia trọng số cho nhiều tương tác theo quy tắc.

Không có một attribution model phù hợp cho mọi doanh nghiệp. Cần chọn một mô hình, cửa sổ chuyển đổi và nguồn chuẩn rồi ghi rõ trong dashboard.

### 5.2. Không cộng conversion của nhiều nền tảng

Một order có thể xuất hiện trong:
- Google Ads conversion report.
- GA4.
- CRM.
- Ecommerce order table.

Nếu cộng các con số này, cùng một order có thể bị tính nhiều lần. Chọn một nguồn giao dịch chuẩn để tính Attributed Orders/Revenue; các nguồn nền tảng khác dùng để so sánh hoặc kiểm tra chênh lệch.

### 5.3. Single-touch và multi-touch attribution

Với single-touch attribution, mỗi order được gán cho đúng một campaign theo quy tắc đã chọn. Khi đó COUNT DISTINCT Order ID theo campaign có thể dùng làm số đơn được ghi nhận cho campaign.

Với multi-touch attribution, một order có thể được chia credit cho nhiều campaign. Không được gán toàn bộ doanh thu và một conversion đầy đủ cho từng campaign rồi cộng lại. Hãy tạo bảng attribution có một dòng mỗi order-campaign và attribution_weight; tổng weight của mỗi order phải bằng 1.

Ví dụ order 500.000 VND được chia:
- Campaign 101: weight 0,7, revenue credit 350.000 VND.
- Campaign 205: weight 0,3, revenue credit 150.000 VND.

Khi đó:
- Attributed Revenue là SUM(revenue credit).
- Attributed Orders có thể là SUM(attribution weight), nếu KPI cần conversion credit phân bổ.
- Distinct Orders Touched là COUNT DISTINCT Order ID theo campaign và phải được đặt tên riêng; tổng giữa các campaign không cộng được.

Chọn single-touch hoặc multi-touch trước khi tạo bảng tổng hợp. Không trộn hai cách trong cùng một KPI.

### 5.4. Conversion date và click date

Hai cách phân tích khác nhau:

- **Conversion Date:** ngày order được ghi nhận. Dùng để xem doanh thu/đơn phát sinh trong ngày, gắn với campaign attribution.
- **Click Date/Cohort Date:** ngày người dùng nhấp quảng cáo. Dùng để theo dõi kết quả của nhóm click sau một cửa sổ chuyển đổi.

Nếu Ads Spend được nhóm theo ngày phân phối quảng cáo còn Transactions theo ngày mua, blend Date + Campaign cho biết chi phí và conversion được ghi nhận trong cùng ngày lịch; nó không tự biến thành phân tích cohort click.

Nếu muốn đo ROAS theo click cohort, cần lưu Click Date hoặc cohort key trên giao dịch đã attribution và chờ đủ conversion window trước khi so sánh.

### 5.5. Attribution window

Ví dụ doanh nghiệp chọn:
- 7 ngày sau click.
- Không tính view-through trong KPI chính.
- Last non-direct paid campaign.
- Chỉ tính order đã thanh toán.

Đây chỉ là ví dụ. Thời hạn thực tế phải phù hợp chu kỳ mua hàng, ngành hàng và chính sách nền tảng.

### 5.6. Timezone

Ads account có thể dùng timezone tài khoản; website/CRM có thể lưu UTC hoặc timezone máy chủ.

Cần:
- Chọn timezone báo cáo, ví dụ Asia/Ho_Chi_Minh.
- Chuyển timestamp giao dịch sang timezone đó trước khi lấy Date.
- Xác định timezone trong Ads source.
- Kiểm tra các giao dịch sát nửa đêm.
- Không join DATE đã được tạo theo hai timezone khác nhau.

Một giao dịch lúc 17:30 UTC có thể thuộc ngày kế tiếp tại Việt Nam. Sai timezone làm doanh thu lệch sang ngày khác và blend không match.

## 6. Chuẩn hóa tiền tệ và doanh thu

### 6.1. Currency

Không cộng trực tiếp:
- Spend bằng USD.
- Revenue bằng VND.

Trước khi tính ROAS:
- Chọn currency báo cáo.
- Chọn FX source.
- Chốt ngày tỷ giá: ngày phát sinh, ngày chốt sổ hoặc tỷ giá bình quân.
- Chuyển đổi từng nguồn về cùng currency.
- Lưu original amount, original currency và converted amount.

Nếu có nhiều currency, thêm Currency vào grain hoặc chuyển đổi về reporting currency trước khi blend.

### 6.2. Cost unit

Một số API quảng cáo lưu chi phí ở đơn vị micros. Ví dụ 1.000.000.000 micros tương đương 1.000 đơn vị tiền tệ.

Kiểm tra schema nguồn:
- Nếu field Cost đã ở đơn vị tiền tệ, không chia thêm.
- Nếu field Cost Micros, chia cho 1.000.000.
- Không áp dụng cùng phép chuyển đổi hai lần.

### 6.3. Revenue definition

Có thể chọn:
- Gross Merchandise Value.
- Revenue sau discount.
- Net Revenue sau refund.
- Revenue chưa VAT hoặc đã gồm VAT.

Ghi rõ tên measure. Không dùng tên chung “Revenue” nếu chưa xác định thành phần.

## 7. Kiến trúc dữ liệu của dự án

### 7.1. Luồng xử lý

~~~mermaid
flowchart TD
    A[Ad platform source] --> C[Normalize campaign, date, currency]
    B[Orders / CRM source] --> D[Normalize status, attribution, date, currency]
    M[Campaign mapping] --> C
    M --> D
    C --> E[Ads daily campaign table]
    D --> F[Transactions daily campaign table]
    E --> G[Data Studio blend on date + campaign ID]
    F --> G
    G --> H[ROAS / CPA / CPC / CTR / CVR]
    H --> I[Marketing dashboard]
    E --> J[Source reconciliation]
    F --> J
    G --> J
~~~

### 7.2. Các lớp dữ liệu

| Lớp | Nội dung | Mục đích |
|---|---|---|
| Raw Ads | Dữ liệu gốc từ nền tảng quảng cáo | Giữ bằng chứng nguồn |
| Raw Transactions | Order/payment/transaction | Giữ giao dịch gốc |
| Campaign Mapping | Mapping Campaign ID và UTM | Chuẩn hóa khóa |
| Ads Daily | Một dòng Date + Campaign ID | Chi phí, clicks, impressions |
| Transactions Daily | Một dòng Date + Campaign ID | Orders và revenue |
| Blend | Kết hợp hai bảng tổng hợp | Trực quan hóa |
| Dashboard | KPI và phân tích campaign | Quyết định marketing |

### 7.3. Chọn nơi xử lý

| Cách làm | Khi phù hợp | Giới hạn |
|---|---|---|
| Blend trực tiếp trong Data Studio | Hai nguồn nhỏ, grain đã chuẩn, phân tích nhanh | Logic gắn trong report, khó tái sử dụng |
| Google Sheets staging | Dữ liệu nhỏ, mapping đơn giản, cập nhật thủ công có kiểm soát | Dễ lỗi thao tác, giới hạn hiệu năng |
| BigQuery/warehouse | Nhiều nguồn, dữ liệu lớn, attribution phức tạp, nhiều dashboard | Cần pipeline và quản trị warehouse |

Data Studio blend hỗ trợ phân tích đa nguồn trong báo cáo. Nếu logic được dùng lại ở nhiều dashboard hoặc cần kiểm toán, nên xử lý chuẩn hóa và attribution ở warehouse rồi đưa bảng mart đã kiểm tra vào Data Studio.

## 8. Chuẩn bị nguồn quảng cáo

### 8.1. Trường cần lấy

| Trường | Kiểu | Vai trò |
|---|---|---|
| Report Date | Date | Ngày phân phối |
| Account ID | Text | Tài khoản quảng cáo |
| Campaign ID | Text | Khóa campaign |
| Campaign Name | Text | Nhãn hiển thị |
| Impressions | Integer | Lượt hiển thị |
| Clicks | Integer | Lượt nhấp |
| Cost | Currency/Number | Chi phí |
| Currency Code | Text | Loại tiền |

Nếu có nhiều account, Campaign ID có thể không duy nhất toàn bộ hệ thống. Khi đó khóa dùng để mapping nên gồm Account ID + Campaign ID hoặc một Campaign Key chuẩn hóa.

### 8.2. Chuẩn hóa nguồn Ads

- Chuyển Campaign ID sang cùng kiểu Text.
- Chuẩn hóa Date thành ngày báo cáo.
- Chọn một cấp campaign/day.
- Loại bỏ dòng tổng cộng nếu nguồn export có grand total.
- Kiểm tra duplicate Date + Account ID + Campaign ID.
- Chuẩn hóa currency.
- Xác định cách xử lý credit/adjustment.
- Giữ Campaign Name để hiển thị, không dùng làm khóa duy nhất.

### 8.3. Ads Daily table

Ví dụ:

| Date | Campaign ID | Cost | Impressions | Clicks |
|---|---|---:|---:|---:|
| 2026-11-01 | 101 | 1.000.000 | 10.000 | 500 |
| 2026-11-01 | 102 | 600.000 | 8.000 | 300 |
| 2026-11-02 | 101 | 800.000 | 8.000 | 400 |

Mỗi khóa Date + Campaign ID chỉ xuất hiện một lần trong ví dụ một account. Với nhiều account, khóa duy nhất là Date + Account ID + Campaign ID.

## 9. Chuẩn bị nguồn giao dịch

### 9.1. Trường cần lấy

| Trường | Kiểu | Vai trò |
|---|---|---|
| Order ID | Text | Khóa giao dịch |
| Transaction Timestamp | Timestamp | Thời điểm giao dịch |
| Conversion Date | Date | Ngày báo cáo sau timezone |
| Account ID | Text | Tài khoản quảng cáo được attribution, nếu cần phân biệt account |
| Campaign ID | Text | Khóa attribution đã chuẩn hóa |
| UTM Source/Medium/Campaign | Text | Dữ liệu attribution |
| Order Status | Text | Trạng thái |
| Net Revenue | Currency/Number | Doanh thu theo định nghĩa |
| Currency Code | Text | Loại tiền |
| Is Test Order | Boolean | Loại đơn thử nghiệm |

Không lấy order line làm conversion count nếu một order có nhiều dòng hàng. Đếm DISTINCT Order ID sau khi lọc trạng thái đủ điều kiện.

### 9.2. Điều kiện giao dịch hợp lệ

Ví dụ:
- Paid hoặc Completed.
- Không phải Test Order.
- Không bị Cancelled.
- Có Order ID.
- Revenue hợp lệ.
- Campaign ID có thể mapping.

Nếu có trạng thái Pending, Failed, Refunded hoặc Partially Refunded, định nghĩa rõ chúng ảnh hưởng đến Conversion Count và Revenue thế nào.

### 9.3. Transactions Daily table

Sau khi gắn campaign và chuẩn hóa ngày, tổng hợp:

| Conversion Date | Campaign ID | Attributed Orders | Attributed Revenue |
|---|---|---:|---:|
| 2026-11-01 | 101 | 20 | 5.000.000 |
| 2026-11-01 | 102 | 6 | 1.800.000 |
| 2026-11-02 | 101 | 12 | 2.400.000 |

Mỗi khóa Conversion Date + Campaign ID chỉ xuất hiện một lần trong ví dụ một account. Với nhiều account, khóa duy nhất là Conversion Date + Account ID + Campaign ID.

### 9.4. Giao dịch không có campaign

Đừng loại bỏ im lặng các order không có Campaign ID.

Phân loại:
- Organic.
- Direct.
- Referral.
- Unattributed.
- Paid nhưng mapping lỗi.
- Unknown.

Nếu mục tiêu là đánh giá paid campaign, giữ các nhóm này để reconciliation nhưng không tự gán doanh thu của chúng cho campaign quảng cáo.

## 10. Tổng hợp hai nguồn trước khi blend

### 10.1. Ads aggregation

Tổng hợp theo:
- Date.
- Account ID nếu có nhiều account.
- Campaign ID.

Metrics:
- SUM Cost.
- SUM Impressions.
- SUM Clicks.

### 10.2. Transaction aggregation

Tổng hợp theo:
- Conversion Date.
- Campaign ID.
- Account/Campaign mapping nếu cần.

Metrics:
- COUNT DISTINCT Order ID.
- SUM Net Revenue của giao dịch đủ điều kiện.

Không tổng hợp theo Product, Order ID hoặc Order Line nếu mục tiêu blend là Date + Campaign.

### 10.3. Ví dụ SQL BigQuery

SQL minh họa dưới đây tạo hai bảng tổng hợp độc lập. Tên bảng và trạng thái cần thay theo schema thực tế.

~~~sql
CREATE OR REPLACE TABLE mart.ads_daily_campaign AS
SELECT
  report_date AS report_date,
  CAST(account_id AS STRING) AS account_id,
  CAST(campaign_id AS STRING) AS campaign_id,
  SUM(cost_micros) / 1000000 AS ad_cost,
  SUM(impressions) AS impressions,
  SUM(clicks) AS clicks
FROM staging.google_ads_daily
GROUP BY
  report_date,
  account_id,
  campaign_id;
~~~

Nếu nguồn đã có Cost ở đơn vị tiền tệ, thay SUM(cost_micros) / 1000000 bằng SUM(cost). Không đoán đơn vị từ tên hiển thị.

~~~sql
CREATE OR REPLACE TABLE mart.transactions_daily_campaign AS
SELECT
  DATE(paid_at, 'Asia/Ho_Chi_Minh') AS conversion_date,
  CAST(account_id AS STRING) AS account_id,
  CAST(campaign_id AS STRING) AS campaign_id,
  COUNT(DISTINCT order_id) AS attributed_orders,
  SUM(net_revenue) AS attributed_revenue
FROM staging.orders
WHERE order_status IN ('PAID', 'COMPLETED')
  AND is_test_order = FALSE
  AND campaign_id IS NOT NULL
GROUP BY
  conversion_date,
  account_id,
  campaign_id;
~~~

Query trên giả định paid_at là TIMESTAMP, mỗi order đã được gán đúng một campaign theo single-touch attribution và staging.orders có một dòng hợp lệ mỗi order. Nếu nguồn dùng DATETIME hoặc timezone khác, điều chỉnh phép chuyển đổi ngày cho đúng kiểu dữ liệu và timezone nguồn. Nếu có nhiều account, account_id phải được lấy từ bảng attribution/mapping đã chuẩn hóa; với một account, có thể bỏ account_id khỏi query và grain.

Nếu dữ liệu transaction có nhiều dòng order item, query phải tổng hợp về một dòng mỗi order trước khi cộng doanh thu header hoặc đếm order. Nếu Net Revenue đã nằm ở line grain, cộng line revenue là hợp lệ nhưng COUNT DISTINCT Order ID vẫn cần giữ đúng.

Nếu dùng multi-touch, thay COUNT(DISTINCT order_id) và SUM(net_revenue) bằng SUM(attributed_order_credit) và SUM(attributed_revenue_credit) từ bảng attribution đã phân bổ trọng số; kiểm tra tổng weight mỗi order bằng 1.

### 10.4. Tạo bảng đối soát đã join ở warehouse

Với dự án lớn hoặc nhiều báo cáo, có thể tạo một mart chung:

~~~sql
CREATE OR REPLACE TABLE mart.marketing_campaign_daily AS
SELECT
  COALESCE(a.report_date, t.conversion_date) AS report_date,
  COALESCE(a.account_id, t.account_id) AS account_id,
  COALESCE(a.campaign_id, t.campaign_id) AS campaign_id,
  COALESCE(a.ad_cost, 0) AS ad_cost,
  COALESCE(a.impressions, 0) AS impressions,
  COALESCE(a.clicks, 0) AS clicks,
  COALESCE(t.attributed_orders, 0) AS attributed_orders,
  COALESCE(t.attributed_revenue, 0) AS attributed_revenue
FROM mart.ads_daily_campaign AS a
FULL OUTER JOIN mart.transactions_daily_campaign AS t
  ON a.report_date = t.conversion_date
 AND a.account_id = t.account_id
 AND a.campaign_id = t.campaign_id;
~~~

Nếu chỉ có một account và cả hai nguồn không có Account ID, có thể bỏ trường này khỏi hai bảng và điều kiện join. Khi Campaign ID chỉ unique trong từng account, không được bỏ Account ID.

### 10.5. Kiểm tra khóa tổng hợp

Trước khi blend, mỗi bảng phải thỏa:
- Không có duplicate theo khóa grain.
- Date có cùng kiểu dữ liệu.
- Campaign ID có cùng kiểu và quy tắc chuẩn hóa.
- Mỗi record chỉ thuộc một campaign theo attribution policy.
- Currency đã thống nhất hoặc nằm trong khóa.
- Các trường tổng hợp đã được kiểm tra với nguồn.

## 11. Bộ dữ liệu mẫu và phép tính

### 11.1. Ads Daily

| Date | Campaign ID | Cost (VND) | Impressions | Clicks |
|---|---|---:|---:|---:|
| 2026-11-01 | 101 | 1.000.000 | 10.000 | 500 |
| 2026-11-01 | 102 | 600.000 | 8.000 | 300 |
| 2026-11-02 | 101 | 800.000 | 8.000 | 400 |
| **Tổng** | | **2.400.000** | **26.000** | **1.200** |

### 11.2. Transactions Daily

| Conversion Date | Campaign ID | Orders | Revenue (VND) |
|---|---|---:|---:|
| 2026-11-01 | 101 | 20 | 5.000.000 |
| 2026-11-01 | 102 | 6 | 1.800.000 |
| 2026-11-02 | 101 | 12 | 2.400.000 |
| **Tổng** | | **38** | **9.200.000** |

### 11.3. Kết quả blend

| Date | Campaign | Cost | Orders | Revenue | ROAS |
|---|---|---:|---:|---:|---:|
| 2026-11-01 | 101 | 1.000.000 | 20 | 5.000.000 | 5,00 |
| 2026-11-01 | 102 | 600.000 | 6 | 1.800.000 | 3,00 |
| 2026-11-02 | 101 | 800.000 | 12 | 2.400.000 | 3,00 |

### 11.4. Tính KPI theo từng dòng

Dòng 2026-11-01, Campaign 101:
- ROAS = 5.000.000 / 1.000.000 = 5,00.
- CPA = 1.000.000 / 20 = 50.000 VND.
- CPC = 1.000.000 / 500 = 2.000 VND.
- CTR = 500 / 10.000 = 5%.
- CVR = 20 / 500 = 4%.
- AOV = 5.000.000 / 20 = 250.000 VND.

### 11.5. Tính KPI toàn bộ dữ liệu

- Spend = 2.400.000 VND.
- Orders = 38.
- Revenue = 9.200.000 VND.
- ROAS = 9.200.000 / 2.400.000 = 3,8333.
- CPA = 2.400.000 / 38 ≈ 63.157,89 VND.
- CPC = 2.400.000 / 1.200 = 2.000 VND.
- CTR = 1.200 / 26.000 ≈ 4,615%.
- CVR = 38 / 1.200 ≈ 3,167%.
- AOV = 9.200.000 / 38 ≈ 242.105,26 VND.

Không lấy trung bình ROAS 5, 3 và 3 để tính ROAS tổng. ROAS tổng phải là tổng Revenue chia tổng Cost, bằng khoảng 3,8333.

## 12. Tạo blend trong Data Studio

### 12.1. Kết nối hai data sources

Trong Data Studio:
1. Mở report mới hoặc report dự án.
2. Chọn Add data.
3. Kết nối nguồn quảng cáo.
4. Kết nối nguồn giao dịch đã chuẩn hóa.
5. Kiểm tra field types và default aggregation.
6. Đổi tên field để người dùng hiểu rõ.
7. Kiểm tra credentials và quyền truy cập.

Nguồn có thể là Google Ads connector, BigQuery, Google Sheets hoặc connector phù hợp. Nếu dùng Community Connector, kiểm tra nhà phát triển, quyền truy cập, chi phí và giới hạn.

### 12.2. Kiểm tra field type

| Field | Type | Aggregation |
|---|---|---|
| Date | Date | Dimension |
| Campaign ID | Text | Dimension |
| Campaign Name | Text | Dimension |
| Ad Cost | Currency/Number | SUM |
| Impressions | Number | SUM |
| Clicks | Number | SUM |
| Attributed Orders | Number | SUM sau khi đã aggregate theo ngày-campaign |
| Attributed Revenue | Currency/Number | SUM |

Không đặt Campaign ID thành Number nếu có thể có leading zeros hoặc ký tự. Join key phải cùng kiểu và cùng định dạng ở hai phía.

### 12.3. Mở Blend Data

Có thể:
- Chọn một chart, vào Data source và chọn Blend data.
- Hoặc mở Resource → Manage blended data → Add a blend.

Thêm hai bảng:
- Table 1: Ads Daily Campaign.
- Table 2: Transactions Daily Campaign.

### 12.4. Chọn dimensions và metrics

Trong Ads table:
- Date.
- Campaign ID.
- Campaign Name nếu cần.
- Ad Cost.
- Impressions.
- Clicks.

Trong Transactions table:
- Conversion Date.
- Campaign ID.
- Attributed Orders.
- Attributed Revenue.

Chỉ đưa field cần dùng vào blend. Một blend chứa quá nhiều dimensions/metrics có thể làm dataset lớn, chậm và tăng chi phí truy vấn.

### 12.5. Cấu hình merge conditions

Chọn hai điều kiện:

1. Ads Date = Transactions Conversion Date.
2. Ads Campaign ID = Transactions Campaign ID.

Nếu nhiều account:
3. Ads Account ID = Transactions Account ID hoặc Account ID sau mapping.

Đây là composite join key. Không chỉ join bằng Date hoặc Campaign ID nếu mỗi trường riêng lẻ không duy nhất.

### 12.6. Chọn join operator

| Join | Khi dùng | Lưu ý |
|---|---|---|
| Left outer | Lấy Ads làm bảng trái, giữ mọi campaign có chi phí | Giao dịch không có Ads match có thể bị bỏ khỏi kết quả |
| Full outer | Muốn thấy cả Ads-only và Transactions-only | Cần xử lý key null và kiểm tra connector |
| Inner | Chỉ xem các khóa có mặt ở cả hai nguồn | Ẩn campaign có spend nhưng chưa có conversion |
| Right outer | Lấy mọi transaction làm phía chính | Spend-only campaign có thể bị loại |
| Cross join | Tạo mọi tổ hợp giữa hai phía | Không dùng cho bài toán ghép campaign/date |

Với dashboard marketing, Left outer từ Ads giúp giữ campaign đã chi tiền nhưng chưa có đơn. Để kiểm tra giao dịch không có spend match, tạo bảng unmatched riêng hoặc dùng Full outer trong trang reconciliation.

### 12.7. Lưu blend và tạo chart

Sau khi Save:
- Tạo scorecards cho Spend, Revenue, Orders, ROAS.
- Tạo table theo Campaign ID/Name.
- Tạo time series theo Date.
- Thêm date range control.
- Thêm campaign filter.
- Kiểm tra tổng của chart với tổng của từng nguồn.

Blend được nhúng trong report nơi tạo. Nếu copy report, blend cũng được copy; blend không phải một data source độc lập để tái sử dụng tự do trong nhiều report. Với nhiều report cần dùng chung logic, cân nhắc tạo mart ở warehouse hoặc reusable data source.

### 12.8. Giới hạn và cách blend hoạt động

Theo tài liệu Data Studio hiện hành:
- Có thể blend tối đa năm bảng/nguồn trong một blend.
- Data Studio nhóm và tổng hợp từng bảng theo dimensions được chọn trước khi merge.
- Nếu dimensions không có unique identifier, các dòng giống nhau có thể bị gộp trước khi join.
- Metrics từ nguồn gốc trở thành numeric dimensions chưa tổng hợp trong blend và có thể được reaggregate theo chart.
- Blend kế thừa data freshness và credentials từ các nguồn bên dưới.

Vì vậy, thiết kế bài này chủ động đưa mỗi nguồn về một dòng Date + Campaign ID trước khi blend. Nếu cố blend từng order với daily spend, cost có thể lặp theo số order. Nếu blend từng dòng click với từng order, số dòng có thể tăng mạnh.

## 13. Tạo calculated fields và tính KPI

### 13.1. ROAS

~~~text
ROAS =
SUM(Attributed Revenue) / SUM(Ad Cost)
~~~

Định dạng Number với số thập phân phù hợp hoặc hiển thị dạng 5,00x. Nếu Ad Cost bằng 0, trả về null hoặc một nhãn phù hợp thay vì chia cho 0.

### 13.2. CPA

~~~text
CPA =
SUM(Ad Cost) / SUM(Attributed Orders)
~~~

Nếu không có order, CPA không xác định. Không hiển thị 0 như thể đã có chi phí cho một đơn hàng.

### 13.3. CPC, CTR và CVR

~~~text
CPC = SUM(Ad Cost) / SUM(Clicks)

CTR = SUM(Clicks) / SUM(Impressions)

CVR = SUM(Attributed Orders) / SUM(Clicks)
~~~

Các tỷ lệ cần được tính lại từ tổng số lượng. Không dùng AVG(CTR) hoặc AVG(CPC) để tính KPI toàn tài khoản nếu mỗi hàng có trọng số khác nhau.

### 13.4. AOV

~~~text
AOV =
SUM(Attributed Revenue) / SUM(Attributed Orders)
~~~

AOV chỉ có ý nghĩa nếu Orders là số đơn duy nhất và Revenue không bị nhân do join.

### 13.5. Xử lý zero và null

Quy tắc:
- Cost = 0 và Revenue > 0: ROAS không xác định theo chi phí paid; kiểm tra attribution hoặc giao dịch không có spend.
- Cost > 0 và Orders = 0: CPA không xác định; hiển thị không có chuyển đổi.
- Clicks = 0: CPC và CVR không xác định.
- Impressions = 0: CTR không xác định.
- Không match transaction: phân biệt zero conversion thật với missing campaign mapping.

Không dùng IFNULL(..., 0) cho mọi trường hợp mà không phân biệt số 0 thực tế và dữ liệu thiếu.

### 13.6. Tỷ lệ không được cộng hoặc trung bình tùy tiện

Không:
- SUM(ROAS).
- AVG(ROAS) để ra ROAS tổng.
- AVG(CPA) để ra CPA tổng.
- SUM(CTR).
- Cộng conversion counts từ hai nguồn attribution khác nhau.

Luôn tính lại từ các thành phần tổng hợp và cùng một định nghĩa.

## 14. Thiết kế dashboard Marketing

### 14.1. Trang Executive Overview

KPI cards:
- Ad Spend.
- Attributed Revenue.
- Attributed Orders.
- ROAS.
- CPA.
- CTR.

Visuals:
- Spend và Revenue theo ngày.
- ROAS theo campaign.
- Top campaign theo Spend.
- Top campaign theo Revenue.
- Bộ lọc Date, Channel, Campaign.

Tiêu đề và tooltip phải ghi rõ attribution model, date basis và currency.

### 14.2. Trang Campaign Performance

Bảng chi tiết:
- Campaign Name.
- Campaign ID.
- Spend.
- Impressions.
- Clicks.
- CTR.
- CPC.
- Attributed Orders.
- Attributed Revenue.
- CVR.
- CPA.
- ROAS.

Cho phép sort theo Spend, ROAS hoặc CPA. Không xếp hạng chỉ theo ROAS khi campaign có số đơn quá ít; có thể thêm ngưỡng volume hoặc khoảng thời gian đủ dài.

### 14.3. Trang Trend Analysis

Biểu đồ theo ngày:
- Spend.
- Clicks.
- Orders.
- Revenue.
- ROAS.

Có thể dùng trục riêng hoặc chart tách để tránh một metric lớn làm các metric khác khó đọc. Hiển thị ngày cập nhật gần nhất.

### 14.4. Trang Funnel

Các bước:
- Impressions.
- Clicks.
- Sessions (nếu có nguồn).
- Attributed Orders.
- Paid Orders.

Không giả định Clicks bằng Sessions hoặc Orders. Mỗi bước có thể dùng cách đếm và cửa sổ khác nhau.

### 14.5. Trang Data Quality & Reconciliation

Hiển thị:
- Ads-only campaign-date keys.
- Transaction-only campaign-date keys.
- Campaign ID chưa mapping.
- Orders không có attribution.
- Duplicate keys.
- Spend source total vs blended total.
- Revenue source total vs blended total.
- Last successful refresh.
- Attribution model và ngày hiệu lực.

Trang này giúp người xem nhận biết số liệu chưa hoàn chỉnh thay vì coi mọi ô trống là 0.

## 15. Kiểm thử và đối soát dữ liệu

### 15.1. Kiểm tra khóa grain

Cho từng bảng:
- COUNT rows.
- COUNT DISTINCT Date + Campaign ID.
- Kiểm tra duplicate key.
- Kiểm tra Campaign ID null.
- Kiểm tra Date null.
- Kiểm tra kiểu dữ liệu và format.

Điều kiện mong đợi: số dòng bằng số khóa Date + Campaign ID duy nhất sau tổng hợp.

### 15.2. Kiểm tra Ads source

- Tổng Cost khớp Ads UI/export trong cùng date range.
- Clicks và Impressions khớp nguồn.
- Không có dòng Total bị cộng như campaign.
- Account ID và Campaign ID đúng.
- Currency đúng.
- Cost micros đã được đổi đúng một lần.

### 15.3. Kiểm tra transaction source

- COUNT DISTINCT Order ID khớp hệ thống đơn hàng sau cùng điều kiện.
- Revenue khớp theo cùng status, timezone và currency.
- Đơn hủy/test không được tính.
- Một order chỉ được gán theo attribution policy đã chọn.
- Order lines không làm nhân bản order header revenue.
- Campaign mapping coverage được đo.

### 15.4. Kiểm tra blend

- Mỗi bảng có unique Date + Campaign ID trước khi join.
- Merge conditions gồm đủ Date và Campaign ID.
- Nếu có nhiều account, Account ID cũng được dùng.
- Left outer không làm mất spend-side rows.
- Full outer reconciliation giữ transaction-only rows.
- Tổng Spend sau blend bằng tổng Spend Ads trong cùng phạm vi.
- Tổng Revenue sau blend bằng tổng Revenue Transactions trong cùng phạm vi.
- Số row blended phù hợp số composite keys sau join.

### 15.5. Kiểm tra unmatched

Phân loại khóa không khớp:
- Campaign có Spend nhưng không có Conversion.
- Conversion có Campaign nhưng không có Spend.
- Campaign ID sai kiểu hoặc sai format.
- UTM không có mapping.
- Ngày lệch do timezone.
- Campaign mới chưa đồng bộ mapping.
- Giao dịch ngoài attribution window.

Không sửa unmatched bằng cách đổi join thành Cross join hoặc join chỉ theo ngày.

### 15.6. Kiểm tra công thức KPI

Dùng bảng mẫu mục 11 để kiểm tra:
- Spend = 2.400.000.
- Revenue = 9.200.000.
- Orders = 38.
- ROAS ≈ 3,8333.
- CPA ≈ 63.157,89 VND.
- CPC = 2.000 VND.
- CTR ≈ 4,615%.
- CVR ≈ 3,167%.
- AOV ≈ 242.105,26 VND.

Nếu dashboard khác các giá trị này, kiểm tra filter, aggregation, duplicate và date range.

## 16. Freshness, performance và credentials

### 16.1. Data freshness theo connector

Tài liệu Data Studio hiện hành ghi nhận các mức tham khảo:
- Google Ads và nhiều sản phẩm marketing/measurement của Google: 12 giờ và không thể tùy chỉnh mức này.
- Google Sheets: 15 phút, 1 giờ, 4 giờ hoặc 12 giờ.
- BigQuery: các ngưỡng từ 1 đến 50 phút hoặc từ 1 đến 12 giờ, tùy lựa chọn.
- Community connectors: tùy connector.

Ngưỡng freshness là cách Data Studio quyết định thời điểm dùng lại kết quả đã lưu trong memory hoặc truy vấn nguồn. Nó không bảo đảm hệ thống nguồn đã hoàn tất xử lý dữ liệu mới.

Với blend, ngưỡng freshness của blend được xác định theo khoảng refresh ngắn nhất trong các nguồn thành phần. Tuy nhiên, điều đó không làm connector nguồn quảng cáo vượt qua giới hạn cập nhật riêng của nó. Một nguồn Ads chưa có dữ liệu mới vẫn có thể khiến dashboard chưa phản ánh hết dữ liệu mới nhất, dù nguồn giao dịch đã cập nhật.

### 16.2. Ghi rõ data watermark

Nên hiển thị:
- Ads data through.
- Transaction data through.
- Last successful pipeline load.
- Last report refresh.
- Timezone.
- Data completeness status.

Không chỉ ghi “Last updated” chung nếu hai nguồn có thời điểm cập nhật khác nhau.

### 16.3. Credentials

Data Studio có các cách xác thực nguồn dữ liệu:
- Owner's credentials: người xem có thể truy cập dữ liệu bằng quyền của chủ credential.
- Viewer's credentials: từng người xem cần quyền truy cập nguồn dữ liệu.
- Service account credentials: tài khoản dịch vụ được ủy quyền; khả dụng trong các điều kiện nền tảng hỗ trợ.

Trước khi chia sẻ:
- Xác nhận ai có thể xem dữ liệu nguồn.
- Kiểm tra quyền của credential owner.
- Không dùng Owner's credentials để chia sẻ report cho người không đáng tin cậy.
- Dùng Viewer credentials hoặc service account khi phù hợp với chính sách truy cập.
- Kiểm tra riêng quyền sửa report và quyền đọc data source.

### 16.4. Tối ưu hiệu năng

- Chỉ đưa field cần thiết vào blend.
- Tổng hợp nguồn trước khi blend.
- Không thêm Order ID vào dimensions nếu mục tiêu là daily campaign và làm Cost bị lặp.
- Tránh Cross join.
- Hạn chế quá nhiều calculated fields phức tạp.
- Dùng BigQuery summary table nếu dataset lớn.
- Theo dõi query cost, quota và thời gian tải.

## 17. Quy trình triển khai dự án từ đầu đến cuối

### Bước 1 – Chốt mục đích và KPI

Marketing/Finance phê duyệt Spend, Orders, Revenue, ROAS, CPA, attribution model, conversion window, timezone và currency.

### Bước 2 – Profile hai nguồn

Kiểm tra schema, grain, null, duplicate, status, campaign key và thời gian cập nhật.

### Bước 3 – Chuẩn hóa campaign mapping

Tạo mapping Campaign ID ↔ UTM hoặc attribution campaign key. Lưu effective date và owner.

### Bước 4 – Chuẩn hóa date/currency/status

Chuyển ngày về timezone thống nhất; chuyển tiền về reporting currency; lọc giao dịch đủ điều kiện.

### Bước 5 – Tổng hợp từng nguồn

Ads Daily: Date + Campaign ID.

Transactions Daily: Conversion Date + Campaign ID.

Đảm bảo mỗi bảng chỉ có một dòng cho mỗi composite key.

### Bước 6 – Kết nối data sources trong Data Studio

Thêm nguồn Ads và nguồn Transactions. Kiểm tra field types, credentials và freshness.

### Bước 7 – Tạo blend

Join bằng Date + Campaign ID, thêm Account ID nếu cần. Chọn join type phù hợp và lưu blend.

### Bước 8 – Tạo calculated fields

Tính ROAS, CPA, CPC, CTR, CVR và AOV từ các tổng.

### Bước 9 – Thiết kế dashboard

Tạo Executive Overview, Campaign Performance, Trend, Funnel và Data Quality.

### Bước 10 – Kiểm thử

Đối soát source totals, composite keys, unmatched rows, formula và freshness.

### Bước 11 – UAT

Marketing xác nhận campaign mapping và attribution; Finance xác nhận revenue/currency; BI xác nhận grain, blend và số liệu.

### Bước 12 – Publish và vận hành

Ghi owner, refresh SLA, data cutoff, credentials, support contact, version và issue process.

## 18. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Join chỉ theo Date | Doanh thu một ngày bị gán cho mọi campaign | Join Date + Campaign ID |
| Join chỉ theo Campaign Name | Sai do đổi tên hoặc trùng tên | Dùng stable Campaign ID và mapping |
| Join daily spend với order rows | Spend bị lặp theo số đơn | Aggregate transactions lên Date + Campaign |
| Join campaign-level với ad-level | Sai grain và fanout | Cùng cấp phân tích hoặc aggregate trước |
| Transaction không có campaign key | Không thể attribution theo campaign | Bổ sung UTM/click ID hoặc giữ Unattributed |
| Dùng hai nguồn conversion cùng lúc | Double counting | Chọn một transaction source of truth |
| Đếm order line thay order | Conversion bị đếm nhiều lần | COUNT DISTINCT Order ID |
| Dùng AVG ROAS | ROAS tổng sai | SUM Revenue / SUM Cost |
| Trộn USD và VND | ROAS vô nghĩa | FX conversion về reporting currency |
| Không thống nhất timezone | Giao dịch lệch ngày, blend không match | Chuẩn hóa timezone trước khi tạo Date |
| Không loại test/cancelled orders | Revenue và conversion tăng giả | Lọc theo metric contract |
| Dùng Left join rồi bỏ qua unmatched transactions | Mất giao dịch không có spend match | Tạo unmatched view hoặc Full outer reconciliation |
| Dùng Cross join | Tăng tổ hợp và có thể quá tải | Dùng join keys đúng |
| Thêm quá nhiều fields vào blend | Chậm, tốn quota/chi phí | Chỉ chọn fields cần cho chart |
| Không tính đến pre-aggregation của blend | Dòng bị gộp hoặc metrics thay đổi | Chọn đúng dimensions và unique ID khi cần |
| Nghĩ refresh report làm nguồn Ads cập nhật ngay | Dashboard vẫn stale | Kiểm tra connector freshness và watermark |
| Chia sẻ bằng Owner credentials không kiểm soát | Người xem có thể thấy dữ liệu qua credential owner | Review credentials và audience |

## 19. Bài tập thực hành

Dùng dữ liệu ở mục 11.

**Câu 1.** Viết grain statement cho Ads Daily và Transactions Daily.

**Câu 2.** Vì sao không nên join hai nguồn chỉ bằng Date?

**Câu 3.** Vì sao Campaign Name không phải khóa tốt bằng Campaign ID?

**Câu 4.** Nếu nguồn transaction chỉ có ngày và doanh thu, không có campaign/UTM, có thể tính ROAS theo campaign không? Giải thích.

**Câu 5.** Tính ROAS cho Campaign 101 ngày 2026-11-01.

**Câu 6.** Tính CPA và CPC cho cùng campaign/ngày.

**Câu 7.** Tính CTR và CVR cho Campaign 102 ngày 2026-11-01.

**Câu 8.** Tính ROAS tổng của cả ba dòng dữ liệu.

**Câu 9.** Vì sao không lấy trung bình ROAS của ba dòng để ra ROAS tổng?

**Câu 10.** Nếu một order có ba order lines, cách đếm conversion đúng là gì?

**Câu 11.** Nếu blend daily Ads với order-level Transactions, vấn đề nào xảy ra?

**Câu 12.** Khi nào dùng Left outer join và khi nào cần Full outer join?

**Câu 13.** Nêu ba cách kiểm tra campaign mapping.

**Câu 14.** Vì sao phải chuẩn hóa timezone trước khi tạo Date?

**Câu 15.** Nếu Cost là USD và Revenue là VND, cần làm gì trước khi tính ROAS?

**Câu 16.** Nêu ba điều cần kiểm tra về Data Studio freshness và credentials.

**Câu 17.** Thiết kế năm trang hoặc khu vực dashboard cho người quản lý marketing.

**Câu 18.** Nêu ít nhất năm test để nghiệm thu blend.

**Câu 19.** Một order 500.000 VND được multi-touch attribution chia 70% cho Campaign 101 và 30% cho Campaign 205. Tính Revenue Credit và Order Credit của từng campaign. Vì sao không cộng Distinct Orders Touched giữa hai campaign?

### Gợi ý tự đối chiếu

1. Ads Daily: một dòng Date + Campaign ID; Transactions Daily: một dòng Conversion Date + Campaign ID.
2. Vì nhiều campaign chạy cùng ngày; doanh thu ngày sẽ bị gắn lặp cho từng campaign.
3. Campaign Name có thể đổi, trùng hoặc khác format; Campaign ID ổn định hơn.
4. Không; thiếu attribution key thì không biết doanh thu thuộc campaign nào.
5. 5.000.000 / 1.000.000 = 5,00.
6. CPA = 1.000.000 / 20 = 50.000 VND; CPC = 1.000.000 / 500 = 2.000 VND.
7. CTR = 300 / 8.000 = 3,75%; CVR = 6 / 300 = 2%.
8. 9.200.000 / 2.400.000 ≈ 3,8333.
9. Vì mỗi dòng có Spend khác nhau; ROAS tổng phải weighted by cost thông qua tổng Revenue chia tổng Cost.
10. COUNT DISTINCT Order ID sau khi lọc trạng thái hợp lệ.
11. Ad Spend bị lặp theo số order rows, gây fanout và double counting.
12. Left outer khi lấy Ads spend làm phạm vi chính; Full outer khi cần nhìn cả campaign có giao dịch nhưng không có spend match.
13. Kiểm tra ID/UTM mapping, coverage rate, unmatched keys và hiệu lực mapping theo ngày.
14. Vì timestamp có thể thuộc ngày khác nhau theo timezone; join sai Date sẽ không match.
15. Quy đổi cả hai về một reporting currency theo FX policy đã thống nhất.
16. Connector refresh interval, nguồn nào cập nhật chậm hơn, credential mode và quyền người xem.
17. Executive Overview, Campaign Performance, Trend, Funnel, Data Quality & Reconciliation.
18. Unique composite key, source totals, unmatched keys, duplicate orders, currency/timezone, attribution status và KPI formulas.
19. Campaign 101 nhận Revenue Credit 350.000 VND và Order Credit 0,7; Campaign 205 nhận Revenue Credit 150.000 VND và Order Credit 0,3. Distinct Orders Touched có thể đếm cùng order ở cả hai campaign nên tổng giữa campaign không cộng được; tổng credit có trọng số bằng một order.

### Checklist nghiệm thu dự án Data Studio

- [ ] Mục đích kinh doanh và audience được ghi.
- [ ] Spend, Conversion, Revenue và ROAS có định nghĩa.
- [ ] Attribution model và conversion window được phê duyệt.
- [ ] Single-touch hoặc multi-touch được chọn rõ; nếu multi-touch, attribution weight mỗi order cộng bằng 1.
- [ ] Chọn một transaction source of truth.
- [ ] Ads source có Campaign ID và Account ID khi cần.
- [ ] Transaction source có Campaign ID/UTM attribution.
- [ ] Campaign mapping có owner và effective date.
- [ ] Không join chỉ bằng Date hoặc Campaign Name.
- [ ] Date và timezone được chuẩn hóa.
- [ ] Currency và FX policy được thống nhất.
- [ ] Test/cancelled/unpaid orders được xử lý đúng.
- [ ] Order-level revenue không bị lặp theo order lines.
- [ ] Ads Daily có một dòng Date + Campaign ID.
- [ ] Transactions Daily có một dòng Date + Campaign ID.
- [ ] Composite keys không duplicate.
- [ ] Blend dùng đủ join conditions.
- [ ] Join type giữ được phạm vi dữ liệu cần phân tích.
- [ ] Unmatched Ads và Transactions được theo dõi.
- [ ] ROAS/CPA/CPC/CTR/CVR được tính từ tổng.
- [ ] Tổng Spend khớp Ads source.
- [ ] Tổng Revenue/Orders khớp transaction source.
- [ ] Data freshness và watermark được hiển thị.
- [ ] Credentials và audience đã được review.
- [ ] Dashboard có trang Campaign Performance và Data Quality.
- [ ] Marketing, Finance và BI đã UAT.
- [ ] Có owner, refresh SLA và support process.

## 20. Tài liệu tham khảo chính thức

- [Welcome to Data Studio](https://docs.cloud.google.com/data-studio/welcome): tên Data Studio, chức năng báo cáo và thông tin đổi tên từ Looker Studio vào tháng 4/2026.
- [How blends work in Data Studio](https://docs.cloud.google.com/data-studio/how-blends-work): blend tối đa năm nguồn/bảng, join operators, pre-grouping, metrics và credentials/freshness.
- [Blending tips and advanced concepts](https://docs.cloud.google.com/data-studio/blending-tips-and-advanced-concepts): row collapse, unique identifiers, performance và giới hạn dữ liệu.
- [Create, edit, and manage blends](https://docs.cloud.google.com/data-studio/create-edit-and-manage-blends): cách tạo blend, cấu hình join/union và điều kiện ghép.
- [Manage data freshness](https://docs.cloud.google.com/data-studio/manage-data-freshness): freshness theo connector, cache, blend và refresh.
- [Data credentials](https://docs.cloud.google.com/data-studio/data-credentials): Owner's, Viewer's và Service Account credentials.
- [About connectors, data sources, and credentials](https://docs.cloud.google.com/data-studio/about-connectors-data-sources-and-credentials): embedded/reusable data sources, connectors và credentials.

**Ghi nhớ:** Chìa khóa của dự án là làm cho hai nguồn có thể so sánh ở cùng grain và cùng định nghĩa. Chuẩn hóa campaign key, ngày, timezone, currency và attribution trước; tổng hợp Ads và Transactions riêng về Date + Campaign ID; sau đó mới blend. Tính ROAS bằng tổng Revenue chia tổng Spend, giữ unmatched records để kiểm tra và ghi rõ freshness. Nếu không có campaign attribution key, không thể suy ra hiệu quả từng campaign chỉ từ ngày và doanh thu.
