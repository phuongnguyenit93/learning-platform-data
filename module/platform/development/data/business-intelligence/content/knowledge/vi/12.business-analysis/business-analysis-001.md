# Phân tích xu hướng, mùa vụ và biến động theo thời gian

Trong **Business Intelligence (BI)**, cùng một con số doanh thu có thể dẫn đến những nhận định rất khác nhau. Doanh thu tháng 12 cao hơn tháng 11 có thể phản ánh tăng trưởng thực chất, chương trình khuyến mại cuối năm, thay đổi số ngày bán, mở thêm cửa hàng hoặc đơn giản là dữ liệu tháng trước chưa được cập nhật đầy đủ. Để báo cáo phục vụ **quyết định kinh doanh**, người phân tích cần tách ba câu hỏi:

1. **Xu hướng (trend):** hoạt động kinh doanh đang tăng, giảm hay ổn định trong dài hạn?
2. **Mùa vụ (seasonality):** có mẫu hình lặp lại theo ngày trong tuần, tháng, quý hoặc dịp lễ không?
3. **Biến động (variation):** kết quả kỳ này khác kỳ trước bao nhiêu, khác kỳ vọng bao nhiêu, và có bằng chứng nào giải thích sự khác biệt?

Bài học thuộc chương **Phân tích kinh doanh**, trình bày quy trình từ chuẩn hóa chuỗi thời gian, tính tăng trưởng **MoM, YoY**, trung bình trượt và chỉ số mùa vụ đến phân tích nguyên nhân biến động, xây truy vấn SQL và trình bày trên **Excel, Power BI, Tableau hoặc Looker**. Mục tiêu cuối cùng không chỉ là một biểu đồ đẹp, mà là kết luận **có mẫu số, kỳ so sánh, mức độ tin cậy và hành động tiếp theo rõ ràng**.

## 1. Phân biệt xu hướng, mùa vụ, chu kỳ và nhiễu

Một **chuỗi thời gian (time series)** là tập giá trị của một chỉ số, được xếp theo thời điểm hoặc kỳ quan sát nhất quán. Ví dụ doanh thu từng ngày, đơn hàng từng tuần hay tồn kho cuối mỗi tháng.

| Thành phần | Đặc điểm | Ví dụ trong BI | Điều cần tránh |
|---|---|---|---|
| **Xu hướng dài hạn** | Hướng thay đổi qua nhiều kỳ, không phụ thuộc một vài điểm riêng lẻ | Doanh thu tăng đều qua nhiều quý | Kết luận từ hai tháng liên tiếp |
| **Mùa vụ** | Mẫu hình tương đối lặp lại theo lịch hoặc sự kiện có chu kỳ xác định | Đơn hàng cuối tuần cao hơn ngày thường; cao điểm cuối năm | Đồng nhất mọi mức tăng tháng 12 với tăng trưởng bền vững |
| **Chu kỳ kinh doanh** | Biến động kéo dài, thời gian và độ dài không nhất thiết cố định | Giai đoạn thị trường tăng trưởng rồi suy giảm | Coi chu kỳ không đều là mùa vụ chắc chắn |
| **Nhiễu/biến động ngẫu nhiên** | Thay đổi nhỏ khó giải thích hoặc thiếu cấu trúc ổn định | Số đơn ngày này hơn ngày khác vài phần trăm | Diễn giải mọi dao động thành nguyên nhân |
| **Cú sốc/sự kiện đặc biệt** | Biến động do sự kiện ngoài mẫu hình thường xuyên | Mở điểm bán, hết hàng, chiến dịch lớn, ngừng hệ thống | Dùng sự kiện một lần để dự báo lặp lại mãi |

Một giá trị thực tế có thể chứa nhiều thành phần cùng lúc. Ví dụ doanh thu tháng 12 vừa hưởng **xu hướng tăng cả năm**, vừa có **mùa mua sắm cuối năm**, lại vừa có **khuyến mại riêng**.

Hai mô hình khái niệm thường dùng:

- **Cộng:** Giá trị quan sát = Xu hướng + Mùa vụ + Phần còn lại. Phù hợp khi biên độ mùa vụ tương đối ổn định theo đơn vị đo.
- **Nhân:** Giá trị quan sát = Xu hướng × Hệ số mùa vụ × Phần còn lại. Hữu ích khi mùa vụ biến thiên theo tỷ lệ với quy mô kinh doanh.

Đây là **mô hình mô tả/ước lượng**, không phải định luật rằng mọi chuỗi đều tách chính xác thành các thành phần. Khi giá trị bằng 0 hoặc âm, mô hình nhân và phép chia điều chỉnh mùa vụ cần được xem xét riêng.

## 2. Chốt định nghĩa KPI, đơn vị và trục thời gian

Phần lớn sai lệch trong phân tích theo thời gian xuất phát từ **so sánh những giá trị không cùng định nghĩa**.

### 2.1. Những câu hỏi bắt buộc

- **Đối tượng:** đang đo doanh thu, đơn hàng đã thanh toán, số khách mua, số lượng hàng, tỷ lệ chuyển đổi hay tồn kho?
- **Grain:** một bản ghi là một dòng bán, một đơn, một khách, một giao dịch hoàn hay một snapshot?
- **Thời điểm:** dùng ngày đặt hàng, xác nhận thanh toán, ngày giao, ngày hoàn hay ngày hệ thống nhận dữ liệu?
- **Múi giờ:** kỳ báo cáo theo **Asia/Ho_Chi_Minh** hay UTC? Có quy tắc cắt ngày kinh doanh đặc biệt không?
- **Phạm vi:** gồm những cửa hàng, kênh, sản phẩm, đơn hợp lệ, thuế, phí và loại tiền nào?
- **Độ đầy đủ:** kỳ đã chốt chưa, có giao dịch đến muộn hoặc điều chỉnh lịch sử không?
- **Quy tắc công bố:** khi số liệu kỳ cũ thay đổi, báo cáo ghi phiên bản hay phát hành lại như thế nào?

Ví dụ một giao dịch thanh toán lúc **2025-11-30 18:30:00Z** tương đương **01:30 ngày 01/12/2025 tại Việt Nam**. Nếu BI nhóm theo ngày UTC trong khi người dùng hiểu ngày Việt Nam, giao dịch sẽ bị đặt vào **tháng 11 thay vì tháng 12**.

### 2.2. Không trộn giá trị dòng và giá trị snapshot

| Loại chỉ số | Cách tổng hợp theo thời gian | Ví dụ |
|---|---|---|
| **Dòng phát sinh (flow)** | Có thể cộng theo ngày/tháng nếu không trùng bản ghi và cùng phạm vi | Doanh thu đã thanh toán, số đơn trong kỳ |
| **Tồn tại mốc (stock/snapshot)** | Chọn giá trị tại mốc hoặc trung bình thời gian theo định nghĩa; không cộng số dư qua các ngày | Tồn kho cuối tháng, số dư tài khoản |
| **Tỷ lệ** | Tổng tử số chia tổng mẫu số ở cấp yêu cầu; không SUM phần trăm | Tỷ lệ hoàn, tỷ lệ chuyển đổi |
| **Số đếm phân biệt (distinct)** | Đếm lại ở cấp tổng hợp vì một đối tượng có thể xuất hiện trong nhiều ngày/cửa hàng | Số khách duy nhất trong tháng |

Nếu có 100 sản phẩm tồn cuối ngày thứ Hai và 90 cuối ngày thứ Ba, tồn cuối thứ Ba là **90**, không phải 190. Nếu tỷ lệ hoàn theo từng cửa hàng khác nhau, không thể cộng các tỷ lệ cửa hàng thành tỷ lệ toàn công ty.

## 3. Bộ dữ liệu minh họa cho hai năm hoàn chỉnh

Để học cách tính, xét một doanh nghiệp bán lẻ giả định. **Dữ liệu dưới đây được tạo cho bài học, không phải số liệu thực của bất kỳ công ty nào.**

Các giả định:

- Doanh thu là **giá trị bán đã thanh toán sau chiết khấu**, **chưa gồm thuế và phí vận chuyển**, **chưa trừ hoàn hàng**.
- Kỳ được tính theo **ngày kinh doanh tại Việt Nam**, toàn bộ tháng đã được xác nhận đầy đủ.
- Cùng tiền tệ **VND** và cùng phạm vi chuỗi cửa hàng, trừ khi phần phân tích nguyên nhân nêu thêm giả định.
- Bảng đã tổng hợp từ các dòng giao dịch có khóa duy nhất và được đối soát; không cộng trùng các dòng đơn khi JOIN danh mục.
- Tất cả số tiền trong bảng dùng đơn vị **triệu VND**; ví dụ giá trị 115 nghĩa là **115 triệu VND**.

### 3.1. Doanh thu từng tháng

| Tháng | 2024 (triệu VND) | 2025 (triệu VND) | Tăng trưởng cùng tháng năm trước (YoY) |
|---|---:|---:|---:|
| 01 | 100 | 115 | +15,00% |
| 02 | 110 | 121 | +10,00% |
| 03 | 120 | 138 | +15,00% |
| 04 | 115 | 132 | +14,78% |
| 05 | 125 | 145 | +16,00% |
| 06 | 130 | 156 | +20,00% |
| 07 | 140 | 168 | +20,00% |
| 08 | 145 | 174 | +20,00% |
| 09 | 150 | 180 | +20,00% |
| 10 | 160 | 192 | +20,00% |
| 11 | 180 | 225 | +25,00% |
| 12 | 240 | 288 | +20,00% |
| **Cả năm** | **1.715** | **2.034** | **+18,60%** |

Ở dòng cả năm, **1.715 triệu VND** là 1.715.000.000 VND, và **2.034 triệu VND** là 2.034.000.000 VND.

Những phép tính tự kiểm chứng:

- Tổng năm 2024 = **1.715 triệu VND**.
- Tổng năm 2025 = **2.034 triệu VND**.
- Chênh lệch = 2.034 − 1.715 = **319 triệu VND**.
- Tăng trưởng cả năm = 319 / 1.715 × 100% ≈ **18,60%**.

Không được suy ra tăng trưởng năm bằng **trung bình cộng đơn giản của 12 tỷ lệ YoY**. Mỗi tháng có quy mô tiền khác nhau; phép đúng trên toàn năm là **tổng doanh thu năm sau / tổng doanh thu năm trước − 1**.

### 3.2. Kết luận ban đầu, chưa kết luận nguyên nhân

Từ bảng có thể **mô tả**:

- Doanh thu 2025 cao hơn 2024 ở tất cả 12 tháng.
- Tháng 12 có giá trị cao trong cả hai năm.
- Tháng 11/2025 tăng **25%** so với tháng 11/2024, cao hơn mức tăng cả năm **18,60%**.
- Quý IV/2025 có doanh thu cao hơn các quý đầu năm.

Nhưng từ hai chuỗi này **chưa đủ để khẳng định** tháng 12 cao do mùa vụ thuần túy, tháng 11 tăng do chiến dịch cụ thể hay doanh nghiệp tăng trưởng bền vững. Cần kiểm tra thêm cửa hàng mới, ngày mở bán, số đơn, giá bán, khuyến mại, số ngày giao dịch và các năm khác.

## 4. Đo biến động: chênh lệch tuyệt đối, MoM và YoY

### 4.1. Chênh lệch tuyệt đối

**Biến động tuyệt đối** = Giá trị kỳ hiện tại − Giá trị kỳ đối chiếu.

Ví dụ tháng 11/2025 so với tháng 10/2025:

225 − 192 = **33 triệu VND**.

Con số 33 triệu cho biết **quy mô thay đổi**. Nó không cho biết mức thay đổi lớn hay nhỏ tương đối so với quy mô ban đầu.

### 4.2. Tăng trưởng tháng so với tháng trước (MoM)

Công thức:

**MoM (%) = (Giá trị tháng này − Giá trị tháng trước) / Giá trị tháng trước × 100%.**

Ví dụ:

- Tháng 11/2025 so với tháng 10/2025: (225 − 192) / 192 × 100% ≈ **17,19%**.
- Tháng 12/2025 so với tháng 11/2025: (288 − 225) / 225 × 100% = **28,00%**.

MoM hữu ích khi theo dõi biến động ngắn hạn. Tuy nhiên, **MoM vào cao điểm mùa vụ không đủ chứng minh tăng trưởng cơ bản**: tháng 12 cao hơn tháng 11 có thể là mẫu hình lặp lại mỗi năm.

### 4.3. Tăng trưởng cùng kỳ năm trước (YoY)

**YoY (%) = (Giá trị kỳ này − Giá trị cùng kỳ năm trước) / Giá trị cùng kỳ năm trước × 100%.**

Ví dụ:

- Tháng 11/2025 so với tháng 11/2024: (225 − 180) / 180 = **25,00%**.
- Tháng 12/2025 so với tháng 12/2024: (288 − 240) / 240 = **20,00%**.
- Cả năm 2025 so với cả năm 2024: (2.034 − 1.715) / 1.715 ≈ **18,60%**.

YoY có ưu điểm so sánh cùng vị trí trong năm để **giảm một phần ảnh hưởng mùa vụ hàng năm**. Nhưng nó vẫn có thể bị ảnh hưởng bởi **Tết âm lịch chuyển giữa tháng 1 và tháng 2**, số ngày khác nhau, chiến dịch không lặp lại hoặc biến động cấu trúc doanh nghiệp.

### 4.4. YTD và so sánh cùng số tháng

**Year-to-date (YTD)** là tổng từ đầu năm đến một thời điểm chốt. Muốn so sánh YTD phải dùng **cùng mốc kỳ**.

Ví dụ YTD đến hết tháng 9:

- YTD 2024 = 100 + 110 + 120 + 115 + 125 + 130 + 140 + 145 + 150 = **1.135 triệu VND**.
- YTD 2025 = 115 + 121 + 138 + 132 + 145 + 156 + 168 + 174 + 180 = **1.329 triệu VND**.
- Chênh lệch YTD = **194 triệu VND**.
- Tăng trưởng YTD = 194 / 1.135 × 100% ≈ **17,09%**.

**Không so YTD đến tháng 9/2025 với tổng 12 tháng/2024.** Phạm vi thời gian khác nhau dẫn đến kết luận sai.

### 4.5. Khi mẫu số bằng 0 hoặc âm

Nếu doanh thu kỳ trước bằng 0 thì phép chia tăng trưởng theo công thức thông thường **không xác định**, không được hiển thị “+∞%” như một tỷ lệ hoạt động hữu ích. Khi kỳ trước âm (ví dụ lợi nhuận, dòng tiền) thì phần trăm thay đổi có thể có cách hiểu khó hoặc gây hiểu lầm; cần xem xét **chênh lệch tuyệt đối và quy tắc KPI được duyệt**.

Một kỳ chưa đủ dữ liệu cũng không phải kỳ có giá trị **0 thật**. Phải lưu trạng thái **chưa hoàn tất/chưa nhận dữ liệu** riêng trước khi tính tỷ lệ.

## 5. Chuẩn hóa kỳ so sánh và tránh bẫy lịch

Doanh thu tháng có thể cao hơn chỉ vì tháng có nhiều ngày bán.

### 5.1. Số ngày lịch và số ngày vận hành

Năm **2024 là năm nhuận**, tháng 2 có **29 ngày**; năm **2025**, tháng 2 có **28 ngày**. Dữ liệu mẫu cho tháng 2:

- Tháng 2/2024: **110 triệu VND**, trung bình theo 29 ngày lịch ≈ **3,79 triệu VND/ngày**.
- Tháng 2/2025: **121 triệu VND**, trung bình theo 28 ngày lịch ≈ **4,32 triệu VND/ngày**.
- YoY tổng tháng = **10,00%**.
- YoY trên **doanh thu bình quân theo ngày lịch** = (121/28) / (110/29) − 1 ≈ **13,93%**.

Cả 10% và 13,93% đều là kết quả tính đúng nhưng **trả lời hai câu hỏi khác nhau**. Nếu cửa hàng đóng vào một số ngày, có thể phù hợp hơn khi chia cho **số ngày thực sự mở bán**, không mặc định chia số ngày lịch.

### 5.2. Tháng đang chạy không được so với tháng đã hoàn chỉnh

Giả sử dữ liệu mới có đến **15/12**. Không so doanh thu **1–15/12** với toàn bộ **1–30/11** rồi kết luận suy giảm. Có thể:

- So cùng số ngày đầu tháng, nếu mô hình hoạt động cho phép.
- So theo ngày trong tuần tương đương, khi lịch cuối tuần tác động mạnh.
- Dùng tốc độ bình quân ngày, có ghi rõ đây **không phải dự báo chắc chắn** cả tháng.
- Hiển thị mức hoàn thành và mốc dữ liệu đã xác nhận đầy đủ.

Ngoài ra cần xem ngày nghỉ, Tết, cao điểm khuyến mại, số ngày làm việc, lịch mở cửa và thay đổi giờ kinh doanh. Một sự kiện theo **lịch âm** không nhất thiết rơi vào cùng tháng dương lịch mỗi năm.

### 5.3. Dùng bảng lịch (date dimension)

Trong mô hình BI, bảng ngày hoặc bảng tháng được quản trị tập trung nên có:

| Trường | Công dụng |
|---|---|
| calendar_date | Một ngày liên tục, không thiếu ngày |
| year, month_number, year_month | Nhóm đúng năm và tháng, sắp xếp đúng thứ tự |
| calendar_quarter | Phân tích quý |
| iso_week / week_start | Phân tích tuần với quy tắc tuần thống nhất |
| weekday, is_weekend | Nhận diện nhịp trong tuần |
| is_holiday / holiday_type | Đánh dấu ngày nghỉ theo lịch phù hợp |
| is_trading_day | Ngày cửa hàng hoặc kênh thực sự hoạt động, theo định nghĩa |
| comparison_date | Ngày đối chiếu tương đương nếu tổ chức có quy tắc lịch riêng |

Một **tháng không có dòng fact** phải được phân biệt với **tháng hoàn chỉnh thật sự có 0 doanh thu**. Bảng lịch giúp tạo chuỗi tháng liên tục, nhưng cần thêm **trạng thái hoàn tất nguồn** trước khi điền 0.

## 6. Tách xu hướng ngắn hạn khỏi biến động từng tháng

Một chuỗi có thể dao động mạnh trong ngắn hạn dù hướng dài hạn khá ổn định. **Trung bình trượt (moving average)** giúp nhìn hướng biến động mượt hơn.

### 6.1. Trung bình trượt 3 tháng

**MA3 tại tháng t = (doanh thu tháng t−2 + t−1 + t) / 3.**

Với năm 2025:

- MA3 kết thúc tháng 11 = (tháng 9: 180 + tháng 10: 192 + tháng 11: 225) / 3 = **199 triệu VND**.
- MA3 kết thúc tháng 12 = (192 + 225 + 288) / 3 = **235 triệu VND**.

MA3 tăng từ 199 lên 235 triệu VND, giúp nhận ra chuỗi đang đi lên. Nhưng đây là **trung bình có chứa chính tháng cần diễn giải**. Nếu muốn dùng MA3 như đường tham chiếu để nhận diện biến động tháng 11, có thể lấy **ba tháng trước tháng 11** là tháng 8–10:

(174 + 180 + 192) / 3 = **182 triệu VND**.

So với đường tham chiếu đơn giản này, tháng 11 thực tế 225 cao hơn **43 triệu VND**, tương đương **23,63%**. Đây **chưa phải bằng chứng bất thường**: đường tham chiếu chưa loại hiệu ứng mùa vụ, chiến dịch hoặc xu hướng tăng.

### 6.2. Nên chọn cửa sổ nào?

| Công cụ | Mục đích | Giới hạn |
|---|---|---|
| **MA3 theo tháng** | Làm mượt biến động vài tháng | Vẫn bị mùa vụ và có độ trễ |
| **MA12 theo tháng** | Giảm ảnh hưởng nhịp mùa vụ trong chu kỳ 12 tháng | Trễ đáng kể khi xu hướng đổi nhanh |
| **Trung bình theo ngày trong tuần** | Phát hiện nhịp thứ Hai–Chủ nhật | Cần đủ tuần, điều chỉnh ngày lễ và chiến dịch |
| **Median hoặc trung bình cắt ngọn** | Ít bị một điểm cực trị kéo lệch | Có thể che đậy sự kiện kinh doanh lớn có thật |

Nên dùng đủ số kỳ trong cửa sổ khi so sánh MA với nhau. Một MA3 chỉ có hai tháng dữ liệu không tương đương một MA3 đủ ba tháng. Nếu có tháng chưa hoàn tất, cần đánh dấu thiếu thay vì mặc định bằng 0 rồi tính trung bình.

### 6.3. Không coi đường MA là dự báo

Đường MA mô tả dữ liệu đã quan sát, có thể hỗ trợ **baseline sơ bộ**. Muốn dự báo phải thêm giả định về xu hướng, mùa vụ, sự kiện, sai số và đánh giá trên dữ liệu chưa dùng để xây mô hình. Một MA tăng không bảo đảm tháng tiếp theo tăng.

## 7. Phân tích mùa vụ: từ nhận diện đến chỉ số điều chỉnh

### 7.1. Nhận diện mẫu hình lặp lại

Có thể bắt đầu bằng ba cách trực quan:

1. **Đường doanh thu theo thời gian:** xem xu hướng và các đỉnh/đáy.
2. **Chồng hai đường theo tháng trong năm:** trục X là tháng 1–12, mỗi năm là một đường, giúp so hình dạng mùa vụ.
3. **Heatmap năm × tháng:** thấy tháng nào thường cao, thấp hoặc có điểm khác biệt.

Từ bảng dữ liệu, tháng 12 là đỉnh của **cả năm 2024 và 2025**. Nhưng **hai năm chỉ là bằng chứng mô tả ban đầu**. Để ước lượng mùa vụ đáng tin hơn, nên xem thêm nhiều năm hoặc nhiều chu kỳ phù hợp, kiểm tra ngày lễ, lịch khuyến mại, cửa hàng mới và xu hướng tăng dài hạn.

### 7.2. Chỉ số mùa vụ tương đối (seasonal index)

Với dữ liệu doanh thu dương và hai năm trọn vẹn, một phương pháp minh họa đơn giản:

**Chỉ số tháng m của năm y = Doanh thu tháng m năm y / (Tổng doanh thu năm y / 12).**

Chỉ số **1,00** tương ứng mức doanh thu **bằng trung bình một tháng của năm đó**. Chỉ số trên 1,00 là cao hơn trung bình năm; dưới 1,00 là thấp hơn.

Tính cho tháng 12:

- Trung bình tháng năm 2024 = 1.715/12 ≈ **142,92 triệu VND**. Chỉ số tháng 12/2024 = 240/(1.715/12) ≈ **1,6793**.
- Trung bình tháng năm 2025 = 2.034/12 = **169,50 triệu VND**. Chỉ số tháng 12/2025 = 288/169,50 ≈ **1,6991**.
- Chỉ số tháng 12 trung bình của hai năm ≈ (1,6793 + 1,6991)/2 ≈ **1,6892**.

Cách diễn giải: trong **bộ dữ liệu minh họa**, doanh thu tháng 12 cao hơn **khoảng 68,92% so với trung bình tháng trong năm tương ứng**, nếu dùng thước đo chuẩn hóa này. Nó **không chứng minh** toàn bộ phần chênh lệch là do mùa vụ.

**Giới hạn phương pháp:** chia cho trung bình cả năm chỉ loại một phần khác biệt quy mô giữa các năm, chưa tách hết xu hướng trong năm. Hai năm dữ liệu là ít để kết luận mùa vụ ổn định; các điểm bất thường và chiến dịch lớn có thể làm chỉ số bị lệch.

### 7.3. Điều chỉnh mùa vụ (deseasonalization)

Với mô hình nhân và giá trị dương:

**Giá trị điều chỉnh mùa vụ ≈ Giá trị thực tế / Chỉ số mùa vụ.**

Ví dụ doanh thu tháng 12/2025 = 288 triệu VND; nếu **tạm dùng hệ số 1,6892**:

288 / 1,6892 ≈ **170,49 triệu VND**.

Đây là giá trị **chuẩn hóa để so với tháng điển hình**, không phải doanh thu thực nhận, không phải mục tiêu đã phê duyệt và không dùng để đối soát sổ sách. Vì chỉ số mùa vụ được tính từ chính hai năm mẫu, con số điều chỉnh có tính minh họa và không nên sử dụng như dự báo chính thức.

Khi chuỗi có giá trị 0/âm hoặc biên độ mùa vụ không tỷ lệ quy mô, nên xem xét phương pháp khác, chẳng hạn mô hình cộng hoặc ước lượng từ dữ liệu chi tiết hơn. Mọi phương pháp cần đánh giá sai số ngoài mẫu.

### 7.4. Mùa vụ trong tuần và trong ngày

Đối với bán lẻ, nhiều biến động xuất hiện ở **ngày trong tuần** hoặc **giờ bán**, không chỉ tháng:

- Cuối tuần có thể nhiều người mua hơn nhưng giá trị đơn trung bình khác.
- Buổi tối có thể có tỷ lệ chuyển đổi cao nhưng ít phiên truy cập.
- Kênh online có nhịp khác cửa hàng vật lý.

So sánh các **thứ Hai tương đương** với nhau hoặc theo **số ngày mở cửa** có thể hợp lý hơn so doanh thu giữa ngày thứ Hai và Chủ nhật. Nhưng nếu ngày lễ trùng cuối tuần, cần giữ biến thông tin lễ để không quy mọi biến động cho thứ trong tuần.

## 8. Phân tích mùa vụ và xu hướng theo quý

Quý giúp giảm nhiễu tháng lẻ, nhưng cũng có thể che đậy sự cố xảy ra trong một tháng.

| Quý | 2024 (triệu VND) | 2025 (triệu VND) |
|---|---:|---:|
| Q1 (tháng 1–3) | 330 | 374 |
| Q2 (tháng 4–6) | 370 | 433 |
| Q3 (tháng 7–9) | 435 | 522 |
| Q4 (tháng 10–12) | 580 | 705 |
| **Tổng** | **1.715** | **2.034** |

Từ bảng:

- Q4/2025 cao hơn Q4/2024: (705 − 580)/580 × 100% ≈ **21,55%**.
- Q4/2025 chiếm 705/2.034 × 100% ≈ **34,66% doanh thu 2025**.
- Tháng 12/2025 chiếm 288/2.034 × 100% ≈ **14,16% doanh thu 2025**.

Q4 cao hơn các quý khác trong mẫu, nhưng không đồng nghĩa tỷ trọng 34,66% sẽ lặp lại chính xác vào những năm sau. Để đánh giá **cơ cấu mùa vụ**, hãy so tỷ trọng của cùng quý trong nhiều năm và bổ sung bối cảnh chiến dịch, ngày bán, mở/đóng cửa hàng.

**Không cộng các tỷ trọng theo tháng với các tỷ trọng theo quý trong cùng một bảng tổng**: các tỷ trọng này bao phủ chồng lấn cùng doanh thu.

## 9. Giải thích biến động: mức tăng đến từ đâu?

Biểu đồ xu hướng cho thấy **điều gì đã thay đổi**, nhưng chưa trả lời **vì sao**. Một bước tiếp theo là phân rã chỉ tiêu thành các yếu tố có ý nghĩa.

### 9.1. Phân rã doanh thu theo số đơn và giá trị trung bình đơn

Nếu mỗi đơn thuộc đúng một lần đếm và không có tính trùng dòng:

**Doanh thu = Số đơn × Giá trị bán bình quân trên đơn (AOV).**

Giả sử để giải thích tổng doanh thu năm trong bộ dữ liệu:

| Chỉ số | 2024 | 2025 |
|---|---:|---:|
| Số đơn hợp lệ | 10.000 | 12.000 |
| AOV (VND/đơn) | 171.500 | 169.500 |
| Doanh thu (VND) | 1.715.000.000 | 2.034.000.000 |

Với phương pháp phân rã theo thứ tự **thay số đơn trước, rồi thay AOV**:

- **Tác động số đơn** = (12.000 − 10.000) × 171.500 = **+343.000.000 VND**.
- **Tác động AOV** = 12.000 × (169.500 − 171.500) = **−24.000.000 VND**.
- **Tổng chênh lệch** = 343.000.000 − 24.000.000 = **+319.000.000 VND**.

Kết quả đối soát với doanh thu đã tính: 2.034.000.000 − 1.715.000.000 = **319.000.000 VND**.

**Đây là phân rã kế toán của một phép nhân, không phải xác định quan hệ nhân quả.** Đơn hàng tăng có thể do mở thêm cửa hàng, nhiều khách, tăng quảng cáo hoặc một yếu tố khác. AOV giảm có thể do cơ cấu sản phẩm, chiết khấu hoặc giá. Nếu chọn thứ tự thay AOV trước rồi thay số đơn, phần đóng góp của từng yếu tố có thể khác nhưng tổng vẫn bằng chênh lệch thực; cần ghi rõ **phương pháp phân bổ hiệu ứng tương tác**.

### 9.2. Cần tách hiệu ứng quy mô và cơ cấu

Ví dụ doanh thu toàn chuỗi tăng nhưng **cửa hàng hiện hữu** giảm trong khi chuỗi mở thêm cửa hàng mới. Khi đó cần xem:

- **Total sales growth:** tăng trưởng tổng doanh thu toàn chuỗi.
- **Same-store / like-for-like growth:** tăng trưởng trên tập cửa hàng đủ điều kiện so sánh, cùng định nghĩa và số ngày vận hành.
- **Giá, lượng, cơ cấu (price–volume–mix):** thay đổi doanh thu do giá, số lượng và tỷ trọng sản phẩm.
- **Kênh và phân khúc:** tăng trưởng đến từ online, cửa hàng, khách mới hay khách quay lại?
- **Tác động ngoại lệ:** hết hàng, sự cố POS, chiến dịch lớn, ngày đóng cửa.

Không so chỉ số của hai tập cửa hàng khác nhau rồi gán mọi chênh lệch cho hiệu quả bán hàng. Danh mục sản phẩm hoặc vùng quản lý có thay đổi theo thời gian cần dùng quy tắc **SCD/nhóm tại thời điểm bán** hoặc nhóm hiện tại đã được chốt rõ.

### 9.3. Cảnh giác với Simpson's paradox

Có thể doanh thu hoặc tỷ lệ chuyển đổi trong **từng kênh** đều cải thiện nhưng tỷ lệ toàn công ty giảm nếu cơ cấu lượng giao dịch dịch chuyển mạnh sang kênh có tỷ lệ thấp. Ngược lại, chỉ số tổng tăng trong khi từng kênh không tăng.

Để tránh kết luận từ dữ liệu tổng một cách máy móc, cần trình bày **tỷ lệ từng nhóm, quy mô mẫu số và thay đổi cơ cấu mẫu**. Việc này đặc biệt quan trọng với tỷ lệ chuyển đổi, tỷ lệ hoàn, lỗi vận hành và hiệu suất chiến dịch.

## 10. Phát hiện điểm bất thường và đánh giá mức độ tin cậy

Một điểm cao/thấp khác thường có thể là tín hiệu kinh doanh, nhưng cũng có thể chỉ là **lỗi dữ liệu**. Quy trình kiểm tra theo thứ tự:

1. **Xác minh dữ liệu:** nguồn đã hoàn tất kỳ chưa; có trùng/mất giao dịch, sai múi giờ, sai mapping, hoàn tiền đến muộn hoặc đổi quy tắc KPI không?
2. **So với các mốc phù hợp:** MoM, YoY, cùng thứ trong tuần, baseline đã điều chỉnh mùa vụ, nhóm cửa hàng tương đương.
3. **Định lượng độ lệch:** chênh tuyệt đối, phần trăm, quy mô đơn hàng và tỷ trọng ảnh hưởng.
4. **Tìm sự kiện liên quan:** khuyến mại, cửa hàng mở mới, đứt hàng, thay đổi giá, sự cố hệ thống, ngày nghỉ.
5. **Đánh giá tính lặp lại:** điểm lệch có xuất hiện qua nhiều kỳ/nguồn hay chỉ một lần?
6. **Ghi mức độ chắc chắn:** quan sát, giả thuyết, bằng chứng và điều cần kiểm nghiệm tiếp.

### 10.1. Ví dụ cảnh báo dựa trên baseline sơ bộ

Trong ví dụ, doanh thu tháng 11/2025 **225 triệu VND** so với MA3 của tháng 8–10 là **182 triệu VND**:

- Chênh lệch tuyệt đối = **43 triệu VND**.
- Chênh lệch tương đối = 43/182 × 100% ≈ **23,63%**.

Một cảnh báo *“cao hơn baseline ngắn hạn 23,63%”* có thể hữu ích để điều tra. Tuy nhiên baseline này **chưa điều chỉnh mùa vụ**, nên không được kết luận *“bất thường 23,63%”* hoặc *“chiến dịch đã tạo thêm 43 triệu”*.

### 10.2. Khi nào dùng độ lệch chuẩn hoặc phương pháp bền vững?

Nếu có đủ quan sát và mẫu hình tương đối ổn định, có thể đánh giá mức lệch so với kỳ vọng bằng **z-score** hoặc khoảng dự đoán. Với dữ liệu lệch mạnh hoặc có điểm cực trị, có thể tham khảo **median** và **median absolute deviation (MAD)**. Nhưng:

- Không áp z-score cho chuỗi còn xu hướng và mùa vụ rõ mà chưa xử lý các thành phần đó.
- Không so biến động tháng 2 với tháng 12 trên một baseline duy nhất nếu hai tháng có tính chất khác nhau.
- Đặt ngưỡng dựa trên tác động kinh doanh và tỷ lệ báo động giả, không chỉ một con số kỹ thuật.
- Giữ kết quả kiểm tra dữ liệu và quyết định nghiệp vụ; phương pháp thống kê không tự giải thích nguyên nhân.

### 10.3. Đừng nhầm tương quan với nguyên nhân

Nếu doanh thu tăng trong tháng quảng cáo mạnh, dữ liệu có thể **gợi ý giả thuyết** rằng chiến dịch đóng góp. Để xác định phần tăng **do chiến dịch**, cần phương pháp đánh giá phù hợp như thí nghiệm có nhóm đối chứng, so sánh nhóm tương đương hoặc thiết kế phân tích tác động có kiểm soát. Chỉ biểu đồ trước–sau không loại được mùa vụ, tăng trưởng nền và biến động thị trường.

## 11. SQL cho xu hướng, tăng trưởng và trung bình trượt

Ví dụ dưới dùng cú pháp gần với **PostgreSQL** để minh họa tư duy; **DATE_TRUNC, INTERVAL, ép kiểu DATE và hàm thời gian** có thể khác trong BigQuery, SQL Server, Snowflake hoặc các công cụ khác.

Giả định bảng fact_sales_line có **business_date** kiểu DATE tại giờ Việt Nam, **sale_value_vnd** là giá trị bán sau chiết khấu đã tính đúng ở mức dòng, **payment_status** và khóa giao dịch đã được kiểm tra. Dataset dùng tháng 2024–2025 đã **hoàn chỉnh**.

### 11.1. Tạo tổng doanh thu từng tháng

~~~sql
SELECT
    DATE_TRUNC('month', business_date)::date AS month_start,
    SUM(sale_value_vnd) AS sales_vnd
FROM fact_sales_line
WHERE payment_status = 'PAID'
  AND business_date >= DATE '2024-01-01'
  AND business_date <  DATE '2026-01-01'
GROUP BY DATE_TRUNC('month', business_date)::date
ORDER BY month_start;
~~~

**Điểm quan trọng:** GROUP BY theo **tháng có kèm năm** (ví dụ ngày đầu tháng), không chỉ theo tháng 1–12, vì nếu không dữ liệu nhiều năm sẽ bị cộng chung.

Khi làm dữ liệu thực, phải xác minh sự kiện hoàn/điều chỉnh được xử lý theo định nghĩa KPI. Ví dụ này chỉ dùng **bán sau chiết khấu**, không tự trừ hoàn trong cùng bảng nếu hoàn nằm ở bảng sự kiện riêng.

### 11.2. Tính MoM, YoY và MA3 với chuỗi tháng liên tục

Một bảng **dim_month** có đúng một dòng cho từng tháng, liên tục và có cờ **is_complete** do quy trình chất lượng xác nhận. Mục đích là phân biệt tháng **thiếu dữ liệu** với tháng **đã hoàn chỉnh nhưng thật sự không bán**.

~~~sql
WITH monthly_fact AS (
    SELECT
        DATE_TRUNC('month', business_date)::date AS month_start,
        SUM(sale_value_vnd) AS sales_vnd
    FROM fact_sales_line
    WHERE payment_status = 'PAID'
      AND business_date >= DATE '2024-01-01'
      AND business_date <  DATE '2026-01-01'
    GROUP BY DATE_TRUNC('month', business_date)::date
),
series AS (
    SELECT
        c.month_start,
        CASE WHEN c.is_complete
             THEN COALESCE(m.sales_vnd, 0)
             ELSE NULL END AS sales_vnd
    FROM dim_month AS c
    LEFT JOIN monthly_fact AS m
      ON c.month_start = m.month_start
    WHERE c.month_start >= DATE '2024-01-01'
      AND c.month_start <  DATE '2026-01-01'
),
lagged AS (
    SELECT
        month_start,
        sales_vnd,
        LAG(sales_vnd, 1) OVER (
            ORDER BY month_start
        ) AS previous_month_vnd,
        LAG(sales_vnd, 12) OVER (
            ORDER BY month_start
        ) AS same_month_last_year_vnd,
        COUNT(sales_vnd) OVER (
            ORDER BY month_start
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS complete_months_in_ma3,
        AVG(sales_vnd) OVER (
            ORDER BY month_start
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS raw_ma3_vnd
    FROM series
)
SELECT
    month_start,
    sales_vnd,
    previous_month_vnd,
    same_month_last_year_vnd,
    ROUND(
        100.0 * (sales_vnd - previous_month_vnd)
        / NULLIF(previous_month_vnd, 0), 2
    ) AS mom_pct,
    ROUND(
        100.0 * (sales_vnd - same_month_last_year_vnd)
        / NULLIF(same_month_last_year_vnd, 0), 2
    ) AS yoy_pct,
    CASE WHEN complete_months_in_ma3 = 3
         THEN raw_ma3_vnd ELSE NULL END AS ma3_vnd
FROM lagged
WHERE month_start >= DATE '2025-01-01'
ORDER BY month_start;
~~~

Giải thích:

- **LAG(...,1)** lấy tháng liền trước, **LAG(...,12)** lấy cùng vị trí tháng năm trước khi chuỗi có **đúng một dòng cho mỗi tháng liên tục**.
- **dim_month** giữ các tháng không có dòng fact; nếu kỳ đã xác nhận hoàn tất và không có giao dịch, COALESCE thành **0 thật**; kỳ chưa hoàn tất giữ **NULL**.
- **COUNT(sales_vnd)** dùng kiểm tra có đủ 3 tháng đã có giá trị trước khi công bố MA3, tránh lấy trung bình khi cửa sổ còn thiếu.
- Mệnh đề **WHERE tháng 2025** nằm ở **lớp ngoài sau khi tính LAG**, để giữ 12 tháng 2024 làm kỳ đối chiếu. Lọc 2025 trước khi tính LAG(12) sẽ làm thiếu dữ liệu năm trước.
- **NULLIF** bảo vệ phép chia cho 0. Kết quả tăng trưởng vẫn cần quy tắc hiển thị khi mẫu số 0 hoặc NULL.

**Cảnh báo về dữ liệu đến muộn:** dim_month.is_complete phải phản ánh **độ đầy đủ đã xác nhận** theo mốc công bố; nó không tự được xác định chỉ bằng ngày lịch đã trôi qua. Nếu một tháng lịch sử có điều chỉnh mới, cần cập nhật số liệu, trạng thái hoặc phiên bản công bố theo quy trình quản trị dữ liệu.

### 11.3. So sánh cùng tháng bằng self join

Khi không có chuỗi tháng liên tục, LAG(12) theo **12 dòng trước** có thể trỏ nhầm kỳ. Có thể nối trực tiếp theo tháng tương ứng:

~~~sql
WITH monthly AS (
    SELECT
        DATE_TRUNC('month', business_date)::date AS month_start,
        SUM(sale_value_vnd) AS sales_vnd
    FROM fact_sales_line
    WHERE payment_status = 'PAID'
    GROUP BY DATE_TRUNC('month', business_date)::date
)
SELECT
    cur.month_start,
    cur.sales_vnd,
    prev.sales_vnd AS sales_same_month_last_year_vnd,
    ROUND(
        100.0 * (cur.sales_vnd - prev.sales_vnd)
        / NULLIF(prev.sales_vnd, 0), 2
    ) AS yoy_pct
FROM monthly AS cur
LEFT JOIN monthly AS prev
  ON prev.month_start = (
      cur.month_start - INTERVAL '1 year'
  )::date
WHERE cur.month_start >= DATE '2025-01-01'
  AND cur.month_start < DATE '2026-01-01'
ORDER BY cur.month_start;
~~~

Self join theo ngày đầu tháng **không bị lệch vị trí dòng** khi một tháng thiếu. Tuy nhiên nó vẫn **không tự phân biệt** tháng thiếu, tháng 0 doanh thu và tháng chưa chốt; cần kết hợp bảng lịch và trạng thái nguồn nếu muốn kết quả sản xuất đáng tin.

### 11.4. Tổng hợp theo quý và đối soát

~~~sql
SELECT
    EXTRACT(YEAR FROM business_date) AS report_year,
    EXTRACT(QUARTER FROM business_date) AS report_quarter,
    SUM(sale_value_vnd) AS sales_vnd
FROM fact_sales_line
WHERE payment_status = 'PAID'
  AND business_date >= DATE '2024-01-01'
  AND business_date <  DATE '2026-01-01'
GROUP BY
    EXTRACT(YEAR FROM business_date),
    EXTRACT(QUARTER FROM business_date)
ORDER BY report_year, report_quarter;
~~~

Đối soát trong ví dụ: tổng bốn quý 2024 = **1.715 triệu VND**, tổng bốn quý 2025 = **2.034 triệu VND**. Khi JOIN với dimension sản phẩm có lịch sử (SCD Type 2), phải dùng khóa phiên bản hoặc điều kiện hiệu lực đúng để không nhân bản dòng bán.

## 12. Chọn biểu đồ và cách kể câu chuyện bằng dữ liệu

Mỗi dạng biểu đồ nên phục vụ **một câu hỏi cụ thể**.

| Câu hỏi | Biểu đồ phù hợp | Lưu ý |
|---|---|---|
| Doanh thu thay đổi thế nào trong 24 tháng? | **Line chart** theo tháng liên tục | Trục thời gian đúng thứ tự; không nối tháng thiếu như 0 |
| Mùa vụ tháng nào cao qua các năm? | **Line chart chồng theo tháng 1–12** hoặc heatmap năm × tháng | Dùng cùng đơn vị và cùng định nghĩa |
| Tháng này khác tháng trước bao nhiêu? | **Cột chênh lệch** hoặc biểu đồ MoM, kết hợp doanh thu tuyệt đối | Phần trăm cao trên mẫu số nhỏ có thể đánh lừa |
| Kỳ này cao hơn cùng kỳ bao nhiêu? | **Bảng/biểu đồ YoY** theo tháng hoặc quý | Chọn đúng cùng kỳ, chú thích số ngày |
| Doanh thu tăng 319 triệu do gì? | **Waterfall** phân rã số đơn và AOV | Nêu rõ phương pháp chia hiệu ứng tương tác |
| Điểm nào lệch khỏi kỳ vọng? | **Line chart thực tế so với baseline/band** | Ghi nguồn baseline, mốc chốt và sự kiện đặc biệt |
| Cửa hàng nào kéo tăng trưởng? | **Small multiples**, bảng xếp hạng đóng góp | So sánh like-for-like khi tập cửa hàng thay đổi |

### Bố cục dashboard đề xuất

Một trang điều hành có thể trình bày:

1. **KPI headline:** doanh thu kỳ hiện tại, chênh tuyệt đối, MoM, YoY, trạng thái kỳ.
2. **Xu hướng 24 tháng:** doanh thu và đường MA3 hoặc MA12 có giải thích.
3. **Mùa vụ:** so từng tháng giữa các năm, có đánh dấu Tết/khuyến mại.
4. **Đóng góp biến động:** thay đổi theo cửa hàng, kênh, nhóm sản phẩm và phân rã số đơn–AOV.
5. **Chất lượng dữ liệu:** mốc thời gian bao phủ, nguồn, lần cập nhật, bản chính thức/sơ bộ.
6. **Kết luận và hành động:** quan sát chính, giả thuyết, kiểm tra tiếp theo, người phụ trách.

**Không để đồ thị thay thế định nghĩa.** Nếu biểu đồ tháng và thẻ KPI dùng ngày sự kiện khác nhau, chúng có thể cho số liệu lệch ngay trên cùng dashboard.

## 13. Thực hiện trong Excel, Power BI, Tableau và Looker

### 13.1. Excel và Power Query

- Dùng Power Query để chuẩn hóa kiểu ngày, nguồn, tiền tệ và trạng thái đơn hàng trước khi tạo PivotTable.
- Tạo bảng tháng với **YearMonth** hoặc ngày đầu tháng, không chỉ cột “Tháng” dạng 1–12 khi có nhiều năm.
- Trong bảng công thức có thể tính **MoM = (tháng này/tháng trước) − 1**, **YoY = (tháng này/cùng tháng năm trước) − 1**; xử lý 0 và ô thiếu bằng nhãn phù hợp thay vì báo kết quả sai.
- Sử dụng PivotTable hoặc biểu đồ đường để đối chiếu doanh thu theo tháng/năm; tách đường thực tế và trung bình trượt rõ ràng.
- Không phụ thuộc thứ tự hàng nhập thủ công nếu công thức dùng hàng trước/hàng sau; kiểm tra thứ tự và kỳ bị thiếu.

### 13.2. Power BI

- Sử dụng **date table** liên tục, có quan hệ đúng với cột ngày nghiệp vụ của fact và được cấu hình phù hợp cho các phép time intelligence.
- Measure doanh thu cần dựa trên fact hợp lệ; measure MoM/YoY phải xác định rõ kỳ và xử lý trường hợp không có kỳ đối chiếu.
- Nếu sử dụng DAX time intelligence, bảo đảm bộ lọc trên ngày và các dimension khác không vô tình thay đổi phạm vi so sánh.
- Khi dùng import hoặc incremental refresh, cần theo dõi **thời điểm nguồn đủ dữ liệu** và trạng thái refresh; kết quả nhanh không có nghĩa kết quả mới.

### 13.3. Tableau

- Phân biệt phép tính ở **mức dòng, mức tổng hợp và table calculation**. Khi dùng các hàm tính chênh so với kỳ trước, kiểm tra **partitioning và addressing** của table calculation để tháng trước thực sự thuộc cùng cửa hàng/chỉ số.
- Dùng đường thời gian, small multiples và highlight cho ngày lễ/sự kiện; không để việc thay bộ lọc làm mẫu số biến động ngoài chủ đích.
- Với extract, cần quản lý lịch cập nhật và cảnh báo dữ liệu chưa đủ kỳ.

### 13.4. Looker

- Thể hiện định nghĩa KPI, dimension thời gian, đơn vị và bộ lọc trong lớp semantic được quản trị.
- Dùng measure/derived calculation nhất quán, đặc biệt với **tỷ lệ trên tổng** hoặc **distinct count** không cộng được.
- Nếu có PDT, aggregate table hoặc cache, xác định lịch làm mới khớp nguồn; không lấy dữ liệu cũ làm bằng chứng về xu hướng mới.

Trong cả bốn công cụ, nên có **một định nghĩa trung tâm** cho doanh thu, kỳ nghiệp vụ, ngày chốt và cách xử lý hoàn hàng. Khi người dùng tải dữ liệu sang bảng tính, metadata tối thiểu cần đi theo: phạm vi, kỳ, đơn vị và ngày cập nhật.

## 14. Quy trình phân tích từ dữ liệu đến quyết định

Một chu trình có thể thực hiện lặp lại:

### Bước 1 — Đặt câu hỏi và quyết định cần hỗ trợ

Ví dụ: *“Doanh thu Q4/2025 tăng so với Q4/2024. Chúng ta có nên tăng ngân sách hàng hóa cho Q4 năm tiếp theo?”* Câu hỏi này không chỉ cần YoY, mà còn cần độ lặp lại của mùa vụ, tình trạng tồn kho, lợi nhuận và rủi ro dự báo.

### Bước 2 — Chốt định nghĩa và dữ liệu so sánh

Xác định doanh thu nào, phạm vi nào, múi giờ nào, dữ liệu đã chốt chưa. Tính lại tổng theo tháng/quý/năm từ cùng một fact và đối soát nguồn.

### Bước 3 — Mô tả biến động đa góc nhìn

Tính **chênh tuyệt đối, MoM, YoY, YTD cùng kỳ**, và nếu cần điều chỉnh theo số ngày bán. Không dùng một tỷ lệ duy nhất để kết luận.

### Bước 4 — Phân tích xu hướng và mùa vụ

Vẽ đường doanh thu, so hình dạng các năm, dùng MA và chỉ số mùa vụ phù hợp. Ghi rõ phương pháp, dữ liệu quan sát và giới hạn số chu kỳ.

### Bước 5 — Phân tích đóng góp

Xác định cửa hàng, kênh, nhóm hàng, số đơn, AOV hoặc lượng hàng nào làm thay đổi KPI. Tách khác biệt phạm vi hoạt động với cải thiện trong cùng tập cửa hàng.

### Bước 6 — Kiểm tra nguyên nhân và giả thuyết

Đối chiếu lịch khuyến mại, Tết, giá, tồn kho, sự cố, thay đổi nguồn và các chương trình marketing. Đưa ra **giả thuyết kiểm tra được**, không tự coi tương quan là nguyên nhân.

### Bước 7 — Khuyến nghị có điều kiện và theo dõi

Ví dụ: *“Q4/2025 tăng 21,55% so với Q4/2024, chiếm 34,66% doanh thu năm. Nên đánh giá lại kế hoạch tồn kho Q4 trên dữ liệu nhiều năm và theo từng nhóm hàng, đồng thời kiểm tra hiệu quả khuyến mại và biên lợi nhuận trước khi quyết định mức tăng tồn kho.”* Đây là **hướng kiểm tra phục vụ quyết định**, không phải lời khẳng định rằng tăng tồn kho chắc chắn có lợi.

Nên ghi lại người chịu trách nhiệm, mốc đánh giá, chỉ số theo dõi và điều kiện điều chỉnh kế hoạch.

## 15. Kiểm tra chất lượng của báo cáo xu hướng

Trước khi sử dụng để ra quyết định, một báo cáo cần qua các kiểm tra:

| Phép kiểm tra | Điều kiện đạt |
|---|---|
| Kỳ dữ liệu | Có đủ tháng/ngày cần so; tháng đang chạy được gắn nhãn |
| Múi giờ | business_date theo quy ước; không trộn ngày UTC và ngày Việt Nam |
| Định nghĩa KPI | Cùng trạng thái đơn, thuế/phí, chính sách hoàn, đơn vị tiền |
| Đối soát tổng | Tổng theo tháng = tổng theo quý = tổng năm trong cùng phạm vi |
| Phạm vi | Tập cửa hàng/sản phẩm có thay đổi được giải thích |
| Dữ liệu muộn | Có mốc chốt, phiên bản điều chỉnh và cách xử lý kỳ đã phát hành |
| Tỷ lệ tăng trưởng | Mẫu số đúng kỳ, xử lý 0/NULL, phân biệt tháng thiếu |
| Trung bình trượt | Đủ số kỳ và không dùng dữ liệu tương lai khi gọi là baseline |
| Mùa vụ | Có đủ chu kỳ, ghi phương pháp và ngoại lệ lịch/chiến dịch |
| Diễn giải | Tách quan sát, giả thuyết, nguyên nhân đã kiểm chứng và hành động |

### Lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| So tháng đang chạy với tháng hoàn chỉnh | Kết luận giảm sai | So cùng số ngày hoặc chờ kỳ chốt, ghi nhãn sơ bộ |
| GROUP BY chỉ theo month_number | Cộng nhiều năm vào cùng một tháng | Nhóm theo year_month hoặc tháng bắt đầu có năm |
| Trung bình các tỷ lệ YoY tháng | Sai tỷ lệ tăng trưởng cả năm | Tổng năm sau / tổng năm trước − 1 |
| Bỏ qua năm nhuận/ngày nghỉ | So sánh tốc độ bán lệch | Thêm chỉ số theo ngày hoạt động |
| Dùng ngày nạp thay ngày nghiệp vụ | Giao dịch đến muộn chạy sang sai kỳ | Lưu cả hai dấu thời gian, nhóm theo định nghĩa KPI |
| Xem đỉnh tháng 12 của hai năm là mùa vụ chắc chắn | Dự báo thiếu căn cứ | Kiểm tra nhiều chu kỳ và yếu tố sự kiện |
| Nhầm MA3 là dự báo có bảo đảm | Quá tin đường mượt | Ghi MA là chỉ số mô tả, đánh giá dự báo riêng |
| JOIN dimension lịch sử không đúng phiên bản | Nhân tiền hoặc đổi nhóm quá khứ | Khóa surrogate/as-of JOIN và kiểm tra số dòng |
| Chỉ xem doanh thu mà không xem số đơn/AOV | Không nhận ra cơ cấu tăng trưởng | Phân rã đóng góp và kiểm tra tập cửa hàng tương đương |
| Tuyên bố chiến dịch “gây tăng trưởng” chỉ từ trước–sau | Nhầm tương quan với nhân quả | Dùng thiết kế đánh giá có đối chứng khi cần |
| Dashboard không có mốc dữ liệu hoàn tất | Người xem tưởng số mới là số đủ | Hiển thị freshness, trạng thái nguồn và phiên bản |

## 16. Bài tập thực hành

### Bài 1 — Tăng trưởng theo nhiều kỳ

Dựa trên bảng ở mục 3:

1. Tính chênh lệch tuyệt đối và MoM của **tháng 11/2025** so với tháng 10/2025.
2. Tính MoM và YoY của **tháng 12/2025**.
3. Tính tăng trưởng YoY của **cả năm 2025**.
4. Giải thích vì sao không được dùng MoM tháng 12 để tuyên bố tốc độ tăng trưởng dài hạn 28%.

### Bài 2 — Trung bình trượt và tính chất mùa vụ

1. Tính MA3 kết thúc tháng 11 và tháng 12/2025.
2. Tính baseline bằng trung bình tháng 8–10/2025 và độ chênh của tháng 11 so với baseline.
3. Xác định hai lý do khiến chênh lệch đó chưa đủ để gọi là “bất thường”.
4. Nêu hai loại dữ liệu ngoài doanh thu cần bổ sung để hiểu liệu tháng 12 cao là do mùa vụ hay chiến dịch.

### Bài 3 — So sánh theo ngày trong tháng 2

1. Tính doanh thu bình quân theo ngày lịch của tháng 2/2024 và 2/2025.
2. Tính tăng trưởng YoY tổng tháng và tăng trưởng trên doanh thu/ngày.
3. Giải thích vì sao hai chỉ số khác nhau và khi nào nên dùng **ngày thực sự mở cửa** thay cho ngày lịch.

### Bài 4 — Chỉ số mùa vụ

1. Tính trung bình doanh thu tháng trong 2024 và 2025.
2. Tính hệ số mùa vụ của tháng 12 cho từng năm theo công thức ở mục 7.
3. Lấy trung bình hai hệ số và ước lượng giá trị tháng 12/2025 sau khi điều chỉnh mùa vụ.
4. Nêu ít nhất hai giới hạn của phép ước lượng khi chỉ có hai năm.

### Bài 5 — Phân rã tăng trưởng

Giả sử năm 2024 có **10.000 đơn, AOV 171.500 VND**; năm 2025 có **12.000 đơn, AOV 169.500 VND**.

1. Kiểm tra tổng doanh thu hai năm.
2. Phân rã chênh lệch doanh thu theo thứ tự **số đơn trước, AOV sau**.
3. Giải thích vì sao phân rã này chưa đủ để kết luận doanh thu tăng **do marketing**.

### Bài 6 — Nhận diện sai phạm vi và tổng hợp

Một bảng fact có tháng 11/2025 đủ dữ liệu. Dashboard A so **tháng 12/2025 đầy đủ** với tháng 11/2025; dashboard B đang xem **1–15/12/2025** nhưng vẫn hiển thị MoM so với cả tháng 11. Dashboard C GROUP BY month_number trên dữ liệu cả hai năm 2024 và 2025.

Hãy xác định lỗi của B và C, đề xuất cách sửa, và nêu hai bước đối soát nên làm trước khi phát hành báo cáo.

### Gợi ý tự đối chiếu

- **Bài 1:** Tháng 11 chênh **+33 triệu VND**, MoM ≈ **+17,19%**. Tháng 12 MoM **+28,00%**, YoY **+20,00%**. Cả năm: (2.034 − 1.715)/1.715 ≈ **+18,60%**. MoM tháng 12 có thể bị mùa vụ kéo lên.
- **Bài 2:** MA3 tháng 11 = **199 triệu VND**, MA3 tháng 12 = **235 triệu VND**. Baseline tháng 8–10 = **182 triệu VND**; tháng 11 cao hơn **43 triệu**, tương đương **23,63%**. Baseline chưa tách xu hướng và mùa vụ; có thể có chiến dịch/khác lịch. Nên bổ sung ngày bán, chương trình marketing, số đơn, cửa hàng mở mới, tồn kho hoặc dữ liệu nhiều năm.
- **Bài 3:** Tháng 2/2024: 110/29 ≈ **3,79 triệu/ngày**; 2/2025: 121/28 ≈ **4,32 triệu/ngày**. Tổng tháng tăng **10,00%**; bình quân ngày tăng ≈ **13,93%**. Năm nhuận làm số ngày khác nhau; với cửa hàng không mở đủ ngày, ngày hoạt động là mẫu số phù hợp hơn theo câu hỏi nghiệp vụ.
- **Bài 4:** Trung bình tháng 2024 ≈ **142,92 triệu**, 2025 = **169,50 triệu VND**. Hệ số tháng 12 tương ứng **1,6793** và **1,6991**; trung bình **1,6892**. Giá trị 288/1,6892 ≈ **170,49 triệu VND**. Hai năm có ít chu kỳ, bị ảnh hưởng bởi chiến dịch, xu hướng trong năm và thay đổi số ngày/phạm vi; không coi đây là doanh thu thực hoặc dự báo đã kiểm định.
- **Bài 5:** Doanh thu 2024 = **1.715 triệu VND**; 2025 = **2.034 triệu VND**. Tác động số đơn **+343 triệu**, AOV **−24 triệu**, tổng **+319 triệu VND**. Chưa đủ bằng chứng nhân quả vì số đơn có thể thay đổi bởi nhiều yếu tố khác marketing.
- **Bài 6:** B so **kỳ một phần với kỳ trọn vẹn**; cần cùng số ngày tương đương hoặc ghi nhãn kỳ chưa chốt. C cộng **tháng trùng số qua hai năm**; phải dùng year_month. Cần đối soát tổng nguồn–tháng–quý–năm, trạng thái hoàn tất, mốc thời gian và các khóa/điều kiện JOIN trước khi công bố.

**Ghi nhớ:** Phân tích thời gian có giá trị khi **đúng định nghĩa KPI, đúng kỳ, đúng lịch và đúng mức chi tiết**. Hãy dùng **MoM** để mô tả biến động gần, **YoY** để so cùng vị trí trong năm, **trung bình trượt** để quan sát xu hướng và **chỉ số mùa vụ** như một công cụ ước lượng có giới hạn. Sau khi xác minh dữ liệu, cần phân rã đóng góp, kiểm tra sự kiện và nêu rõ giả thuyết trước khi chuyển kết quả thành quyết định kinh doanh.
