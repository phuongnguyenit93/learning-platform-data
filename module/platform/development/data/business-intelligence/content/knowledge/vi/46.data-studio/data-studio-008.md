# Đối chiếu tỷ lệ chuyển đổi và ROAS khi đổi khoảng ngày hoặc lọc kênh

## 1. Vì sao hai KPI thay đổi khi đổi ngày hoặc kênh?

Một dashboard marketing thường hiển thị tỷ lệ chuyển đổi (Conversion Rate) và ROAS (Return on Ad Spend). Khi người xem đổi khoảng ngày hoặc chọn một kênh, cả hai KPI có thể thay đổi vì tập phiên truy cập, số phiên có chuyển đổi, giá trị chuyển đổi và chi phí quảng cáo trong phạm vi đó đều thay đổi.

Sai lệch thường xuất hiện khi dashboard:

- Dùng ngày phiên truy cập cho một chỉ tiêu nhưng ngày ghi nhận chuyển đổi cho chỉ tiêu còn lại.
- Lấy trung bình các tỷ lệ theo ngày hoặc theo kênh thay vì tính lại từ tổng tử số và mẫu số.
- Lọc dữ liệu Analytics nhưng chi phí quảng cáo từ nguồn khác không chịu cùng bộ lọc.
- Blend dữ liệu ở grain không phù hợp, khiến chi phí hoặc doanh thu bị nhân bản.
- So sánh hai khoảng ngày có độ dài hoặc mức độ hoàn tất dữ liệu khác nhau.

Trong chương **Data Studio (Looker Studio)** của module **BUSINESS_INTELLIGENCE**, bài này hướng dẫn định nghĩa hai KPI, cấu hình date range và filter theo kênh, kết hợp dữ liệu từ Analytics/Ads, kiểm tra công thức và giải thích chênh lệch khi phạm vi báo cáo thay đổi.

Sau bài học, bạn có thể:

- Phân biệt conversion rate theo phiên với conversion rate theo lượt nhấp hoặc theo đơn.
- Tính ROAS từ giá trị chuyển đổi được phân bổ và chi phí quảng cáo.
- Đặt đúng date range dimension cho từng biểu đồ.
- Kiểm soát phạm vi tác động của date range control và channel filter.
- Tính lại KPI từ tổng tử số/mẫu số sau khi lọc.
- Tránh trung bình tỷ lệ theo ngày hoặc theo kênh.
- Blend dữ liệu đúng grain và đúng khóa ngày/kênh.
- Phân tích chênh lệch do attribution, timezone, dữ liệu trễ và chi phí chưa đầy đủ.

## 2. Định nghĩa KPI trước khi tạo báo cáo

Không nên dùng nhãn chung “Conversion Rate” nếu chưa nói rõ chuyển đổi được đo ở cấp nào. Trong bài thực hành, dùng hai định nghĩa sau.

### 2.1. Session Conversion Rate

Đo tỷ lệ phiên truy cập có ít nhất một chuyển đổi:

\[
\text{Session Conversion Rate}
=
\frac{\text{Converted Sessions}}{\text{Sessions}}
\]

- Sessions: tổng số phiên trong phạm vi báo cáo.
- Converted Sessions: số phiên có ít nhất một chuyển đổi được xác nhận.

Mỗi phiên chỉ được tính một lần trong Converted Sessions, kể cả khi phiên có nhiều sự kiện chuyển đổi. Vì vậy, đây là tỷ lệ phiên có chuyển đổi, không phải số sự kiện chuyển đổi chia cho số phiên.

Nếu tổ chức muốn đo Orders/Sessions, hãy đặt tên riêng như **Orders per Session**. Nếu muốn đo Conversions/Ad Clicks, hãy dùng tên **Click Conversion Rate** và mẫu số Clicks. Không trộn các định nghĩa dưới cùng một nhãn.

### 2.2. Return on Ad Spend (ROAS)

Đo giá trị chuyển đổi được quy cho quảng cáo trên mỗi đơn vị chi phí quảng cáo:

\[
\text{ROAS}
=
\frac{\text{Attributed Conversion Value}}{\text{Ad Cost}}
\]

- Attributed Conversion Value: giá trị chuyển đổi được phân bổ cho kênh theo mô hình attribution đã thống nhất.
- Ad Cost: chi phí quảng cáo tương ứng cùng kênh và khoảng thời gian theo quy tắc báo cáo.

ROAS thường được trình bày dạng bội số, ví dụ 3,5x. Có thể trình bày thành 350% nếu quy ước tổ chức dùng phần trăm; phải giữ một cách hiển thị nhất quán.

ROAS không phải lợi nhuận trên chi phí quảng cáo. Nếu cần đo lợi nhuận, phải trừ giá vốn, chi phí vận hành và các khoản chi phí phù hợp theo định nghĩa riêng.

## 3. Bộ dữ liệu thực hành

Dùng dữ liệu minh họa đã tổng hợp theo **kỳ và kênh** để tính toán dễ kiểm tra. P1 là 01–07/01/2026, P2 là 08–14/01/2026; mỗi kỳ có cùng độ dài:

| Period | Channel | Sessions | Converted Sessions | Conversion Value (VND) | Ad Cost (VND) |
|---|---|---:|---:|---:|---:|
| P1 | Search | 1.000 | 50 | 5.000.000 | 1.000.000 |
| P1 | Social | 2.000 | 40 | 4.000.000 | 2.000.000 |
| P1 | Email | 500 | 30 | 3.000.000 | 500.000 |
| P2 | Search | 1.200 | 36 | 3.600.000 | 1.200.000 |
| P2 | Social | 600 | 18 | 1.800.000 | 900.000 |
| P2 | Email | 800 | 56 | 5.600.000 | 700.000 |

Giả định:

- P1 và P2 là hai khoảng ngày liên tiếp có cùng độ dài.
- Tất cả số tiền là VND.
- Converted Sessions là số phiên duy nhất có ít nhất một chuyển đổi.
- Conversion Value đã được attribution cho đúng Channel theo một mô hình cố định.
- Ad Cost và Conversion Value được chuẩn hóa theo cùng quy ước ngày và kênh.
- Không có dữ liệu thiếu hoặc hoàn tiền cần điều chỉnh trong fixture.

Đây là dữ liệu giả định để kiểm tra phép tính, không phải benchmark ngành.

Lưu ý về grain: bảng trên là bản tổng hợp theo Period + Channel để minh họa kết quả của hai khoảng ngày. Trong báo cáo thực tế có date range control cho phép chọn ngày linh hoạt, nguồn phải giữ dữ liệu ở grain **mỗi ngày + mỗi kênh** (Date + Channel), sau đó mới tổng hợp theo khoảng ngày được chọn. Không thể lọc chính xác một phần của P1 nếu nguồn chỉ còn một dòng tổng cho cả P1.

## 4. Tính KPI cho từng khoảng ngày

### 4.1. Kết quả P1

| Channel | Sessions | Converted Sessions | Conversion Value | Ad Cost | Session CVR | ROAS |
|---|---:|---:|---:|---:|---:|---:|
| Search | 1.000 | 50 | 5.000.000 | 1.000.000 | 5,00% | 5,00x |
| Social | 2.000 | 40 | 4.000.000 | 2.000.000 | 2,00% | 2,00x |
| Email | 500 | 30 | 3.000.000 | 500.000 | 6,00% | 6,00x |
| **Tổng** | **3.500** | **120** | **12.000.000** | **3.500.000** | **3,43%** | **3,43x** |

Tổng CVR:

\[
120 / 3.500 = 3,4286\% \approx 3,43\%
\]

Tổng ROAS:

\[
12.000.000 / 3.500.000 = 3,4286x \approx 3,43x
\]

### 4.2. Kết quả P2

| Channel | Sessions | Converted Sessions | Conversion Value | Ad Cost | Session CVR | ROAS |
|---|---:|---:|---:|---:|---:|---:|
| Search | 1.200 | 36 | 3.600.000 | 1.200.000 | 3,00% | 3,00x |
| Social | 600 | 18 | 1.800.000 | 900.000 | 3,00% | 2,00x |
| Email | 800 | 56 | 5.600.000 | 700.000 | 7,00% | 8,00x |
| **Tổng** | **2.600** | **110** | **11.000.000** | **2.800.000** | **4,23%** | **3,93x** |

Tổng CVR:

\[
110 / 2.600 = 4,2308\% \approx 4,23\%
\]

Tổng ROAS:

\[
11.000.000 / 2.800.000 = 3,9286x \approx 3,93x
\]

### 4.3. Gộp P1 và P2

| Chỉ tiêu | P1 | P2 | P1 + P2 |
|---|---:|---:|---:|
| Sessions | 3.500 | 2.600 | 6.100 |
| Converted Sessions | 120 | 110 | 230 |
| Conversion Value | 12.000.000 | 11.000.000 | 23.000.000 |
| Ad Cost | 3.500.000 | 2.800.000 | 6.300.000 |
| Session CVR | 3,43% | 4,23% | 3,77% |
| ROAS | 3,43x | 3,93x | 3,65x |

Khi chọn cả hai khoảng:

\[
\text{CVR} = 230 / 6.100 = 3,7705\% \approx 3,77\%
\]

\[
\text{ROAS} = 23.000.000 / 6.300.000 = 3,6508x \approx 3,65x
\]

Không lấy trung bình đơn giản của CVR P1 và P2: (3,43% + 4,23%) / 2 = 3,83% không phải kết quả gộp. Mỗi khoảng có số phiên khác nhau nên phải cộng tử số và mẫu số rồi chia.

## 5. Tính KPI theo kênh sau khi gộp hai kỳ

Khi lọc theo kênh và chọn cả P1 + P2:

| Channel | Sessions | Converted Sessions | Conversion Value | Ad Cost | Session CVR | ROAS |
|---|---:|---:|---:|---:|---:|---:|
| Search | 2.200 | 86 | 8.600.000 | 2.200.000 | 3,91% | 3,91x |
| Social | 2.600 | 58 | 5.800.000 | 2.900.000 | 2,23% | 2,00x |
| Email | 1.300 | 86 | 8.600.000 | 1.200.000 | 6,62% | 7,17x |
| **Tổng** | **6.100** | **230** | **23.000.000** | **6.300.000** | **3,77%** | **3,65x** |

Nếu người xem chỉ chọn Social:

- Session CVR = 58 / 2.600 = 2,23%.
- ROAS = 5.800.000 / 2.900.000 = 2,00x.

Nếu chỉ chọn Email:

- Session CVR = 86 / 1.300 = 6,62%.
- ROAS = 8.600.000 / 1.200.000 = 7,17x.

Khi bỏ filter Channel và xem tổng, không lấy trung bình ba tỷ lệ kênh. Tổng CVR phải là 230 / 6.100 = 3,77%; tổng ROAS phải là 23.000.000 / 6.300.000 = 3,65x.

## 6. Tạo calculated fields trong Looker Studio

Kết nối nguồn dữ liệu đã có các trường sessions, converted_sessions, conversion_value và ad_cost. Tên field trong công thức phải khớp tên trường của data source.

### 6.1. Session Conversion Rate

Tạo calculated field tên **Session Conversion Rate**:

~~~text
CASE
  WHEN SUM(sessions) = 0 THEN NULL
  ELSE SUM(converted_sessions) / SUM(sessions)
END
~~~

Định dạng field là Percent. Không dùng AVG trên một field CVR đã tính sẵn ở cấp ngày nếu mục tiêu là tỷ lệ gộp cho khoảng ngày.

### 6.2. ROAS

Tạo calculated field tên **ROAS**:

~~~text
CASE
  WHEN SUM(ad_cost) = 0 THEN NULL
  ELSE SUM(conversion_value) / SUM(ad_cost)
END
~~~

Định dạng Number với hai chữ số thập phân và thêm hậu tố x nếu giao diện/định dạng của báo cáo hỗ trợ. Nếu không, đặt tên metric rõ “ROAS (x)” và ghi chú rằng 1,00 tương đương 1x.

### 6.3. Tạo field ở cấp data source hay chart?

- Data source calculated field phù hợp khi công thức chỉ dùng các trường trong cùng một data source và cần tái sử dụng ở nhiều chart.
- Chart-specific calculated field phù hợp khi công thức phụ thuộc cấu hình riêng của biểu đồ hoặc các trường trong blended data.
- Nếu dữ liệu đến từ nhiều hệ thống, cần quyết định blend trước hay chuẩn hóa KPI ở warehouse trước khi viết công thức.

Đừng tạo nhiều field cùng tên nhưng khác công thức ở các chart. Ghi rõ tên, mô tả, đơn vị và phạm vi cho từng metric.

## 7. Cấu hình date range dimension

Date range control chỉ có thể lọc đúng khi chart sử dụng trường ngày phù hợp và trường đó có kiểu Date/Date & Time được nhận diện đúng.

### 7.1. Chuẩn hóa trường ngày

Nên có một trường ngày chuẩn như report_date hoặc session_date:

- Kiểu dữ liệu là Date nếu chỉ cần ngày.
- Dùng cùng múi giờ nghiệp vụ.
- Không trộn chuỗi ngày với timestamp chưa chuẩn hóa.
- Ghi rõ đây là ngày phiên, ngày click, ngày chuyển đổi hay ngày ghi nhận doanh thu.

Với Conversion Rate trong bài, dùng session_date vì cả Sessions và Converted Sessions được quy về ngày bắt đầu phiên. Converted Sessions cần là số phiên duy nhất có chuyển đổi, có thể phải được tạo ở warehouse hoặc từ dữ liệu sự kiện; không thay bằng số conversion events nếu một phiên có thể phát sinh nhiều sự kiện.

Với ROAS, cần chọn quy tắc attribution date rõ ràng. Nếu Conversion Value được ghi theo ngày chuyển đổi còn Ad Cost theo ngày phát sinh click/chi phí, hai nguồn có thể lệch ngày. Có thể dùng ngày tương tác quảng cáo theo mô hình attribution hoặc chuẩn hóa dữ liệu theo quy tắc báo cáo; không ghép hai trường ngày khác nghĩa rồi gọi là cùng kỳ.

### 7.2. Chọn Date range dimension cho chart

Trong Looker Studio:

1. Chọn chart cần kiểm tra.
2. Mở tab **Setup**.
3. Tìm thuộc tính **Date range dimension**.
4. Chọn trường ngày đã chuẩn hóa và đúng với metric của chart.
5. Kiểm tra Default date range của chart.
6. Kiểm tra chart có ghi đè khoảng ngày mặc định hay không.

Nếu chart dùng date field khác nhau, cùng một date range control có thể không tạo ra phạm vi tương đương. Hãy ghi rõ field ngày mà mỗi chart sử dụng.

## 8. Date range control và phạm vi áp dụng

Date range control cho phép người xem thay đổi khoảng ngày trong phạm vi các chart chịu ảnh hưởng. Khi bàn giao, cần xác định control áp dụng cho trang hay báo cáo và chart nào có cấu hình riêng.

Kiểm tra:

- Control có nằm trên đúng page không?
- Control có được cấu hình phạm vi áp dụng phù hợp không?
- Chart có date range dimension đúng không?
- Chart có custom date range ghi đè control không?
- Blend có sử dụng cùng khóa ngày hoặc trường ngày tương thích không?
- Các nguồn có cùng timezone và độ trễ cập nhật không?

### 8.1. Default date range và custom date range

Default date range là phạm vi mặc định của chart hoặc báo cáo. Người xem có thể thay đổi bằng control nếu chart được phép chịu tác động.

Custom date range của chart có thể khiến chart không phản hồi theo control chung như người xem mong đợi. Nếu một chart được cố định ở “Last 30 days” còn các chart khác theo “This month”, KPI không còn cùng kỳ.

Không nên trộn chart cố định và chart tương tác trong cùng một hàng KPI mà không có nhãn rõ ràng.

### 8.2. So sánh hai khoảng ngày

Khi bật so sánh với kỳ trước hoặc cùng kỳ năm trước:

- Kiểm tra hai kỳ có cùng độ dài không.
- Kiểm tra kỳ hiện tại đã có đủ dữ liệu chưa.
- Kiểm tra quy tắc attribution và timezone có giống nhau không.
- Không so một kỳ hoàn chỉnh với kỳ đang chạy mà không cảnh báo.
- Nêu rõ phần trăm thay đổi dựa trên KPI đã tính lại từ tổng.

Nếu kỳ trước có Ad Cost đã chốt còn kỳ hiện tại chưa đồng bộ chi phí, ROAS hiện tại có thể bị cao giả tạo. Cần ghi thời điểm dữ liệu được cập nhật gần nhất.

### 8.3. Tạo Date range control

Trong chế độ Edit report:

1. Chọn **Add a control → Date range control** trên thanh công cụ.
2. Đặt control ở đầu trang, cạnh bộ lọc Channel.
3. Chọn khoảng mặc định phù hợp, ví dụ Last 28 days hoặc khoảng ngày cố định đã thống nhất.
4. Chọn một chart chịu tác động và xác nhận Date range dimension của chart đó.
5. Thử chọn P1, P2 và một khoảng ngày chỉ bao phủ một phần kỳ.
6. Đối chiếu Sessions, Converted Sessions, Conversion Value và Ad Cost sau mỗi lần đổi.

Control không thể tạo ra dữ liệu ngày chi tiết nếu nguồn chỉ chứa tổng theo tuần/tháng. Muốn chọn một phần của kỳ, nguồn cần giữ grain ngày và chart phải dùng trường ngày tương ứng.

## 9. Lọc theo Channel

Channel filter có thể là filter control, chart interaction hoặc filter cố định trong chart. Cần bảo đảm mọi chart so sánh CVR và ROAS dùng cùng định nghĩa channel.

### 9.1. Chuẩn hóa tên kênh

Ví dụ mapping:

| Giá trị nguồn | Channel chuẩn |
|---|---|
| google / cpc | Search |
| paid_social / social_ads | Social |
| email_campaign | Email |

Mapping phải được quản lý ở data source hoặc warehouse để các báo cáo không tự phân loại khác nhau. Nếu một nguồn dùng Campaign Medium còn nguồn khác dùng Channel Group, cần bảng mapping chuẩn thay vì giả định hai dimension tương đương.

### 9.2. Phạm vi của filter control

Kiểm tra filter control:

1. Dimension của control là Channel chuẩn.
2. Control áp dụng cho đúng page/report hoặc nhóm chart đã chọn.
3. Chart dùng field cùng nghĩa hoặc có mapping tương ứng.
4. Chart không có filter cố định loại bỏ kênh mà người xem đang chọn.
5. Blend có khóa Channel tương thích giữa các nguồn.

Nếu filter Social chỉ lọc dữ liệu Analytics nhưng không lọc chi phí Ads, CVR có thể đúng còn ROAS sai. Nếu chi phí không có dimension Channel tương thích, cần chuẩn hóa hoặc blend trước khi trình bày ROAS theo kênh.

### 9.3. Tạo bộ lọc Channel

Trong chế độ Edit report:

1. Chọn **Add a control → Drop-down list**.
2. Đặt Dimension là Channel chuẩn đã mapping.
3. Đặt control cạnh Date range control và đặt tên dễ hiểu, ví dụ Kênh marketing.
4. Xác nhận control áp dụng cho đúng trang hoặc nhóm chart.
5. Kiểm tra mọi chart dùng cùng data source hoặc có field Channel tương thích.
6. Chọn lần lượt Search, Social, Email rồi xóa lựa chọn để kiểm tra kết quả trở về tổng.

Nếu muốn một biểu đồ tự lọc các biểu đồ khác khi người dùng nhấp vào mark, có thể bật tương tác cross-filtering nếu loại chart và cấu hình báo cáo hỗ trợ. Hãy kiểm tra riêng hành vi click mark với filter control dạng dropdown; hai tương tác này có thể có phạm vi khác nhau.

## 10. Kết hợp dữ liệu Analytics và Ads

Trong thực tế, Sessions/Converted Sessions thường đến từ Analytics; Ad Cost đến từ nền tảng quảng cáo; Conversion Value có thể đến từ Analytics, CRM hoặc hệ thống đơn hàng. Muốn tính ROAS theo ngày và kênh, cần định nghĩa rõ nguồn giá trị chuyển đổi và quy tắc attribution.

### 10.1. Grain trước khi blend

Đưa mỗi nguồn về cùng grain:

**Một dòng cho mỗi Date + Channel.**

Ví dụ:

| Source | Date | Channel | Metric |
|---|---|---|---|
| Analytics | 2026-01-01 | Search | Sessions, Converted Sessions |
| Ads | 2026-01-01 | Search | Ad Cost |
| Attribution/CRM | 2026-01-01 | Search | Conversion Value |

Nếu nguồn Ads có một dòng mỗi campaign còn Analytics có một dòng mỗi channel/ngày, cần tổng hợp từng nguồn về cùng grain trước khi blend. Join trực tiếp có thể nhân Ad Cost hoặc Conversion Value.

### 10.2. Khóa blend

Thông thường cần ghép bằng cả Date và Channel:

- Date = Date.
- Channel = Channel chuẩn.

Chỉ join theo Channel khi phạm vi chỉ có một dòng mỗi Channel và không cần phân tích theo ngày. Nếu join nhiều ngày chỉ bằng Channel, mỗi ngày có thể ghép với nhiều ngày của nguồn còn lại, tạo many-to-many fanout.

### 10.3. Chọn kiểu join và xử lý ngày thiếu

Left outer join có thể giữ toàn bộ hàng của nguồn bên trái nhưng bỏ các ngày/kênh chỉ xuất hiện ở nguồn bên phải. Full outer join có thể giữ cả hai phía nếu cấu hình blend hỗ trợ và phù hợp nhu cầu.

Dù chọn kiểu join nào:

- Kiểm tra ngày/kênh chỉ xuất hiện ở một nguồn.
- Phân biệt chi phí thực sự bằng 0 với chi phí chưa tải.
- Không thay NULL cost thành 0 nếu đó là lỗi đồng bộ.
- Kiểm tra tổng trước blend và sau blend.
- Kiểm tra một ngày/kênh mẫu ở cả ba nguồn.

Nếu blend trong Looker Studio khó bảo đảm grain hoặc logic attribution, nên chuẩn bị bảng mart đã chuẩn hóa ở warehouse rồi kết nối một nguồn duy nhất cho dashboard.

## 11. Không lấy trung bình các tỷ lệ đã tính sẵn

Conversion Rate và ROAS là tỷ lệ, không phải measure cộng được. Khi tổng hợp nhiều ngày hoặc nhiều kênh, phải cộng tử số và mẫu số rồi tính lại.

### 11.1. Ví dụ Conversion Rate

Giả sử:

| Ngày | Converted Sessions | Sessions | CVR |
|---|---:|---:|---:|
| Day 1 | 10 | 100 | 10% |
| Day 2 | 20 | 900 | 2,22% |

Trung bình đơn giản của hai CVR:

\[
(10\% + 2,22\%) / 2 = 6,11\%
\]

CVR đúng cho cả hai ngày:

\[
(10 + 20) / (100 + 900) = 3\%
\]

Day 2 có số phiên lớn hơn nhiều, nên phải có trọng số lớn hơn trong tỷ lệ gộp.

### 11.2. Ví dụ ROAS

| Kênh | Conversion Value | Ad Cost | ROAS |
|---|---:|---:|---:|
| Search | 5.000.000 | 1.000.000 | 5x |
| Social | 4.000.000 | 2.000.000 | 2x |

Trung bình đơn giản: (5x + 2x) / 2 = 3,5x.

ROAS gộp đúng:

\[
(5.000.000 + 4.000.000) /
(1.000.000 + 2.000.000) = 3x
\]

Chi phí là trọng số của ROAS. Không lấy trung bình ROAS theo kênh nếu mục tiêu là hiệu quả tổng chi phí.

## 12. Xử lý zero, NULL và dữ liệu chưa hoàn tất

Một tỷ lệ không xác định khi mẫu số bằng 0:

- Sessions = 0: Session CVR không xác định.
- Ad Cost = 0: ROAS không xác định theo công thức đã chọn.

Không tự động đổi kết quả thành 0%, 0x hoặc một giá trị giả. Zero có thể là kết quả hợp lệ khi có mẫu số dương và tử số bằng 0; mẫu số bằng 0 là trường hợp khác.

### 12.1. NULL không đồng nghĩa zero

| Tình huống | Cách hiểu |
|---|---|
| Sessions = 0, Converted Sessions = 0 | Không có phiên; CVR không xác định |
| Sessions > 0, Converted Sessions = 0 | Có phiên nhưng không có phiên chuyển đổi; CVR = 0% |
| Ad Cost = 0, Conversion Value = 0 | Không có chi phí; ROAS không xác định |
| Ad Cost > 0, Conversion Value = 0 | Có chi phí nhưng không có giá trị chuyển đổi; ROAS = 0x |
| Ad Cost = NULL | Chưa có/không lấy được chi phí; không coi là 0 |
| Conversion Value = NULL | Chưa có giá trị attribution; cần điều tra |

### 12.2. Dữ liệu trễ và kỳ chưa hoàn tất

Analytics, Ads và CRM có thể cập nhật theo lịch khác nhau. Một khoảng ngày gần hiện tại có thể chưa đủ:

- Chi phí Ads đã có nhưng chuyển đổi chưa được attribution.
- Phiên đã ghi nhận nhưng sự kiện chuyển đổi đến trễ.
- Đơn hàng đã tạo nhưng doanh thu chưa được xác nhận.
- Hoàn tiền hoặc hủy đơn chưa được cập nhật.

Nên hiển thị Last updated, trạng thái kỳ dữ liệu và quy tắc chốt số. Với báo cáo chính thức, có thể loại các ngày chưa hoàn tất khỏi so sánh hoặc gắn nhãn provisional.

## 13. Kiểm tra attribution và timezone

ROAS phụ thuộc vào mô hình attribution. Cùng một đơn hàng có thể được ghi nhận cho Search, Social hoặc một kênh khác tùy mô hình phân bổ. Không cộng Conversion Value từ nhiều nền tảng nếu chúng ghi nhận cùng một chuyển đổi theo các mô hình attribution khác nhau; việc đó có thể đếm trùng.

Kiểm tra:

- Conversion Value lấy từ nguồn nào?
- Attribution model là gì?
- Cửa sổ chuyển đổi bao nhiêu ngày?
- Giá trị được ghi theo ngày tương tác hay ngày chuyển đổi?
- Có deduplicate order_id/conversion_id không?
- Timezone của Analytics, Ads và warehouse có thống nhất không?
- Tiền tệ có được quy đổi về một currency chuẩn không?

Nếu Ads Cost ghi theo ngày tài khoản quảng cáo còn Conversion Value ghi theo ngày giao dịch tại timezone khác, việc đổi date range có thể làm hai tập dữ liệu lệch nhau ở biên ngày. Chuẩn hóa timezone trước khi so sánh.

## 14. Thiết kế dashboard đối chiếu

Một trang phân tích có thể bố trí:

| Thành phần | Nội dung | Mục đích |
|---|---|---|
| Date range control | Khoảng ngày đang chọn | Đồng bộ phạm vi thời gian |
| Channel control | Search, Social, Email | Chọn kênh cần phân tích |
| KPI card 1 | Session Conversion Rate | Đo tỷ lệ phiên chuyển đổi |
| KPI card 2 | ROAS | Đo giá trị chuyển đổi trên chi phí |
| Scorecard phụ | Sessions, Converted Sessions, Conversion Value, Ad Cost | Cho thấy tử số/mẫu số |
| Bảng theo kênh | Các thành phần và hai tỷ lệ | Giải thích khác biệt giữa kênh |
| Trend theo ngày | CVR và ROAS theo ngày | Nhận biết biến động theo thời gian |
| Data freshness | Last updated / provisional | Cảnh báo kỳ chưa hoàn tất |

Không chỉ hiển thị hai tỷ lệ. Khi KPI thay đổi, người dùng cần thấy mẫu số và tử số để hiểu đó là do lượng phiên, số phiên chuyển đổi, doanh thu attribution hay chi phí thay đổi.

### 14.1. Đặt tên và mô tả KPI

Ví dụ:

- **Session Conversion Rate:** số phiên có ít nhất một chuyển đổi chia tổng số phiên.
- **ROAS:** giá trị chuyển đổi được attribution chia chi phí quảng cáo; hiển thị theo bội số.

Tooltip nên nêu:

- Khoảng ngày áp dụng.
- Kênh đang chọn.
- Ngày dùng cho CVR và ngày attribution dùng cho ROAS.
- Thời điểm dữ liệu cập nhật.
- Quy tắc xử lý mẫu số bằng 0.

### 14.2. Tránh so sánh khác phạm vi

Nếu KPI card dùng Last 28 days nhưng bảng theo kênh dùng This month, hai vùng có thể hiển thị số khác nhau dù người xem nghĩ đang cùng phạm vi. Hãy kiểm tra date range override, filter scope và chart-level filters trước khi bàn giao.

## 15. Ma trận kiểm thử

Dùng fixture ở mục 3:

| Test | Thao tác | Kết quả mong đợi |
|---|---|---|
| T01 — P1 | Chọn P1 | CVR 3,43%; ROAS 3,43x |
| T02 — P2 | Chọn P2 | CVR 4,23%; ROAS 3,93x |
| T03 — Combined | Chọn P1 + P2 | CVR 3,77%; ROAS 3,65x |
| T04 — Search | Lọc Search, cả hai kỳ | CVR 3,91%; ROAS 3,91x |
| T05 — Social | Lọc Social, cả hai kỳ | CVR 2,23%; ROAS 2,00x |
| T06 — Email | Lọc Email, cả hai kỳ | CVR 6,62%; ROAS 7,17x |
| T07 — Clear channel | Bỏ lọc Channel | Trở lại CVR 3,77%; ROAS 3,65x |
| T08 — Change date | Đổi P1 sang P2 | Cả tử số và mẫu số cùng đổi kỳ |
| T09 — Date dimension | Thay date field của chart | Xác nhận đúng ngày nghiệp vụ và phạm vi |
| T10 — Zero sessions | Tạo phạm vi không có phiên | CVR không xác định, không tự gán 0% |
| T11 — Zero cost | Có conversion value nhưng cost bằng 0 | ROAS không xác định theo công thức |
| T12 — NULL cost | Chi phí chưa tải | Hiển thị trạng thái thiếu dữ liệu, không coi là 0 |
| T13 — Blend grain | So tổng trước/sau blend | Không nhân bản cost hoặc conversion value |
| T14 — Attribution/timezone | So một ngày biên giữa các nguồn | Quy tắc ngày và attribution nhất quán |
| T15 — Data freshness | Chọn kỳ đang chạy | Có nhãn dữ liệu chưa hoàn tất nếu cần |

## 16. Bài tập thực hành

Một báo cáo có dữ liệu sau cho hai kênh:

| Period | Channel | Sessions | Converted Sessions | Conversion Value | Ad Cost |
|---|---|---:|---:|---:|---:|
| A | Search | 800 | 40 | 4.000.000 | 1.000.000 |
| A | Social | 1.200 | 24 | 2.400.000 | 1.200.000 |
| B | Search | 1.000 | 30 | 3.000.000 | 1.000.000 |
| B | Social | 500 | 20 | 2.000.000 | 500.000 |

Yêu cầu:

1. Tính CVR và ROAS cho từng kênh trong A và B.
2. Tính tổng CVR và ROAS cho riêng A, riêng B và cả hai kỳ.
3. Tính CVR và ROAS Search khi gộp A+B.
4. Tính CVR và ROAS Social khi gộp A+B.
5. Giải thích vì sao trung bình CVR của hai kỳ không bằng CVR gộp.
6. Viết calculated field trong Looker Studio cho hai KPI.
7. Nêu date range dimension phù hợp cho Session CVR và ROAS.
8. Giải thích vì sao blend chỉ theo Channel có thể nhân dữ liệu khi có nhiều ngày.
9. Nêu cách xử lý khi Ad Cost là NULL hoặc bằng 0.

### Đáp án tự đối chiếu

| Phạm vi | Sessions | Converted Sessions | Value | Cost | CVR | ROAS |
|---|---:|---:|---:|---:|---:|---:|
| A | 2.000 | 64 | 6.400.000 | 2.200.000 | 3,20% | 2,91x |
| B | 1.500 | 50 | 5.000.000 | 1.500.000 | 3,33% | 3,33x |
| A+B | 3.500 | 114 | 11.400.000 | 3.700.000 | 3,26% | 3,08x |
| Search A+B | 1.800 | 70 | 7.000.000 | 2.000.000 | 3,89% | 3,50x |
| Social A+B | 1.700 | 44 | 4.400.000 | 1.700.000 | 2,59% | 2,59x |

Khi blend nhiều ngày, khóa Date + Channel giữ mỗi tổ hợp đúng grain. Nếu chỉ join theo Channel, mỗi ngày ở nguồn này có thể ghép với nhiều ngày ở nguồn kia, làm tổng cost/value bị nhân bản.

## 17. Checklist và ghi nhớ

- [ ] Đã định nghĩa rõ conversion rate theo phiên, click hay đơn hàng.
- [ ] Converted Sessions là số phiên duy nhất có chuyển đổi.
- [ ] ROAS dùng conversion value đã attribution và chi phí cùng phạm vi.
- [ ] Đã thống nhất ngày nghiệp vụ, timezone và attribution window.
- [ ] Date range dimension của từng chart được cấu hình đúng.
- [ ] Date range control không bị chart-level override ngoài ý muốn.
- [ ] Channel được chuẩn hóa giữa Analytics, Ads và CRM.
- [ ] Filter control áp dụng cho tất cả chart cần so sánh.
- [ ] KPI được tính từ tổng tử số/mẫu số, không lấy AVG tỷ lệ.
- [ ] Blend ở grain Date + Channel và đã kiểm tra fanout.
- [ ] NULL, zero và ngày chưa hoàn tất được phân biệt.
- [ ] Dashboard có Last updated và nhãn provisional khi cần.
- [ ] Đã kiểm thử từng kỳ, từng kênh và phạm vi gộp.

Conversion Rate và ROAS thay đổi khi đổi khoảng ngày hoặc lọc kênh vì tập dữ liệu và trọng số của chúng thay đổi. Hãy xác định đúng tử số, mẫu số, ngày nghiệp vụ và attribution; tính lại từ tổng thay vì lấy trung bình các tỷ lệ; chuẩn hóa dữ liệu ở grain Date + Channel trước khi blend. Khi kiểm thử, đối chiếu cả hai KPI lẫn các thành phần cấu thành, phân biệt zero với NULL và ghi rõ độ hoàn tất của dữ liệu.
