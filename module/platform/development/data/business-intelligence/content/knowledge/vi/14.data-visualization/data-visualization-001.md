# Lựa chọn biểu đồ theo mục tiêu so sánh, xu hướng, phân bố và quan hệ

## Mục tiêu bài học

Trong **Business Intelligence (BI)**, một biểu đồ không chỉ có nhiệm vụ làm số liệu dễ nhìn. Biểu đồ phải giúp người đọc trả lời **đúng câu hỏi kinh doanh**, nhìn ra mức độ quan trọng của biến động và quyết định cần kiểm tra hoặc hành động điều gì.

Cùng một bảng dữ liệu có thể được biểu diễn bằng biểu đồ cột, đường, histogram hoặc scatter plot. Mỗi dạng nhấn mạnh một đặc điểm khác nhau. Chọn biểu đồ không phù hợp có thể khiến sự chênh lệch nhỏ trông như rất lớn, biến mối liên hệ thành kết luận nhân quả hoặc che giấu phân bố bất thường.

Bài học thuộc chương **Trực quan hóa** của module **BUSINESS_INTELLIGENCE**: xây dựng báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, mô hình hóa dữ liệu và thiết kế bảng điều khiển bằng Excel, Power BI, Tableau hoặc Looker.

Sau bài học, bạn có thể:

- Xác định mục tiêu chính của một biểu đồ là **so sánh**, **xem xu hướng**, **khảo sát phân bố** hay **tìm mối quan hệ**.
- Chọn giữa biểu đồ thanh/cột, đường, histogram, box plot, scatter plot và các biến thể có điều kiện.
- Nhận biết khi nào nên dùng bảng số, heatmap, stacked bar hoặc small multiples thay vì cố tạo biểu đồ phức tạp.
- Phân biệt **đơn vị quan sát**, **mức tổng hợp**, **thước đo** và **phạm vi lọc** trước khi vẽ.
- Thiết kế trục, nhãn, màu, đơn vị, bộ lọc và chú giải mà không làm sai lệch thông điệp.
- Kiểm tra biểu đồ bằng số liệu đối soát và đưa nó vào dashboard hỗ trợ quyết định.

> **Phạm vi:** Các giá trị cửa hàng, số đơn, giá trị đơn và chi phí marketing dưới đây đều là **giả định phục vụ học tập**. “Giá trị đơn đủ điều kiện” chỉ là một KPI quản trị trong ví dụ, không mặc định là doanh thu kế toán. Không dùng các số giả định để suy ra hiệu quả thị trường thực tế.

## 1. Bắt đầu bằng câu hỏi, không bắt đầu bằng kiểu biểu đồ

Trước khi mở menu chọn visual, hãy viết câu hỏi người dùng muốn trả lời bằng một câu cụ thể:

- **So sánh:** “Trong bốn cửa hàng, cửa hàng nào có giá trị đơn lớn nhất cả kỳ?”
- **Xu hướng:** “Giá trị đơn thay đổi ra sao từ tháng 1 đến tháng 4?”
- **Phân bố:** “Số đơn mỗi cửa hàng–tháng tập trung ở mức nào, có giá trị bất thường không?”
- **Quan hệ:** “Chi phí marketing cửa hàng–tháng có đi cùng giá trị đơn cao hơn không?”

Bốn câu hỏi cần bốn kiểu đọc dữ liệu khác nhau. Bảng tổng hợp theo cửa hàng có thể rất tốt cho câu hỏi thứ nhất nhưng **không tự trả lời** phân bố của giao dịch đơn lẻ. Đường xu hướng có thể cho thấy tăng trưởng nhưng không chứng minh marketing là nguyên nhân.

### 1.1. Ma trận lựa chọn nhanh

| Mục tiêu | Dữ liệu trên trục chính | Biểu đồ nên cân nhắc | Câu hỏi kiểm tra |
|---|---|---|---|
| **So sánh** | Các nhóm rời rạc | Thanh ngang, cột đứng, dot plot | Nhóm nào cao/thấp; chênh bao nhiêu? |
| **Xu hướng** | Thời gian có thứ tự | Đường, area có điều kiện, cột theo thời gian | Thay đổi liên tục hay có điểm gãy? |
| **Phân bố** | Nhiều quan sát cùng một đại lượng số | Histogram, box plot, density khi đủ mẫu | Phần lớn giá trị ở đâu; lệch và ngoại lệ thế nào? |
| **Quan hệ** | Hai biến số trên cùng các đơn vị quan sát | Scatter plot, bubble có điều kiện | Hai biến đi cùng nhau thế nào; có cụm hay ngoại lệ? |

Một số câu hỏi khác như **cơ cấu thành phần**, **phân cấp**, **địa lý** hoặc **luồng quy trình** có thể cần loại hình riêng. Tuy vậy, hãy bắt đầu bằng bốn mục tiêu trên trước khi mở rộng cách trình bày.

### 1.2. Một biểu đồ nên trả lời một câu hỏi chính

Nếu cố đưa giá trị đơn, số đơn, chi phí marketing, tỷ lệ tăng trưởng, tỷ trọng miền và hiệu quả chi phí vào **một biểu đồ duy nhất**, người đọc sẽ không biết nhìn đâu trước. Tốt hơn là:

1. Chọn **một câu hỏi chính**.
2. Xác định thước đo và chiều phân tích cần thiết.
3. Chọn visual phù hợp.
4. Nếu cần thêm ngữ cảnh, đặt **một biểu đồ bổ trợ** hoặc bảng chú giải cạnh đó.

Một dashboard có thể gồm nhiều biểu đồ; mỗi biểu đồ vẫn cần mục đích rõ.

## 2. Sơ đồ chọn biểu đồ theo loại câu hỏi

~~~mermaid
flowchart TD
    A["Bạn muốn người đọc thấy điều gì?"] --> B{"Mục tiêu chính"}
    B -->|Nhóm nào hơn/kém?| C["So sánh"]
    B -->|Thay đổi theo thời gian?| D["Xu hướng"]
    B -->|Giá trị tập trung ở đâu?| E["Phân bố"]
    B -->|Hai biến số liên hệ thế nào?| F["Quan hệ"]
    C --> G["Thanh/cột hoặc dot plot"]
    D --> H["Đường; cột nếu kỳ rời rạc"]
    E --> I["Histogram hoặc box plot"]
    F --> J["Scatter plot"]
    G --> K["Kiểm tra trục, đơn vị, tổng"]
    H --> K
    I --> K
    J --> K
    K --> L["Đối soát với dữ liệu và mục tiêu quyết định"]
~~~

Sơ đồ là **quy trình gợi ý**, không phải luật bất biến. Với năm hoặc sáu thời điểm rời rạc, cột có thể dễ đọc hơn đường. Khi so sánh nhiều nhóm qua thời gian, small multiples hoặc heatmap có thể hiệu quả hơn một biểu đồ đường chứa quá nhiều chuỗi.

## 3. Kiểm tra dữ liệu trước khi vẽ

Chọn đúng dạng biểu đồ vẫn có thể cho kết quả sai nếu **hạt dữ liệu (grain)** hoặc phép tổng hợp không phù hợp.

### 3.1. Grain: một dấu chấm hoặc một cột đại diện cho điều gì?

Ví dụ:

- **Một dòng trên một đơn hàng:** Có thể nghiên cứu phân bố giá trị mỗi đơn.
- **Một dòng trên một cửa hàng–tháng:** Có thể nghiên cứu phân bố số đơn mỗi cửa hàng–tháng, **không thể** suy trực tiếp phân bố giá trị đơn hàng chi tiết.
- **Một dòng trên một khách hàng:** Phù hợp xem phân bố số lần mua/khách hoặc mối liên hệ giữa các biến ở cấp khách.
- **Một dòng trên một ngày:** Phù hợp mô tả thời gian ngày, nhưng không còn chi tiết giờ.

Trước mỗi biểu đồ, ghi rõ:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Đơn vị quan sát | Mỗi dòng hoặc mỗi điểm biểu đồ đại diện cho gì? |
| Dimension | Phân nhóm theo cửa hàng, tháng, kênh, vùng hay khách? |
| Measure | Tổng tiền, số đơn, giá trị bình quân hay tỷ lệ? |
| Bộ lọc | Chỉ đơn đủ điều kiện, cửa hàng đang hoạt động, khu vực nào? |
| Ngày nghiệp vụ | Ngày tạo, xác nhận, giao hay ghi nhận? |
| Đơn vị và tiền tệ | VND, triệu VND, %, đơn; có trộn đơn vị không? |
| Thời điểm dữ liệu | Đã đủ kỳ hay số tạm tính đến giờ cập nhật? |

### 3.2. Measure không phải số nào cũng cộng được

- **Giá trị đơn:** Có thể SUM khi mỗi bản ghi đúng grain và cùng đơn vị tiền, cùng phạm vi nghiệp vụ.
- **Số đơn:** Có thể SUM số đơn đã tổng hợp đúng grain, hoặc COUNT DISTINCT order_id khi có nhiều dòng/đơn.
- **Giá trị đơn bình quân (AOV):** Tổng giá trị / tổng số đơn; **không lấy trung bình đơn giản AOV của nhiều cửa hàng** nếu số đơn khác nhau.
- **Tỷ lệ hoàn thành:** Tử số/tổng mẫu số sau khi áp bộ lọc; **không SUM tỷ lệ phần trăm**.
- **Tỷ giá:** Không cộng tỷ giá; phải có quy tắc quy đổi theo ngày và loại tiền.

Một biểu đồ đẹp nhưng dùng sai công thức measure là một báo cáo sai.

### 3.3. Tránh dùng dữ liệu chưa chuẩn hóa

Nên kiểm tra tên kênh, trạng thái, múi giờ, lịch tài chính, số tiền và khóa JOIN trước khi vẽ. Ví dụ bảng giao dịch bị nhân đôi sau JOIN dim_store sẽ làm tất cả biểu đồ SUM tăng giả; việc chọn lại loại biểu đồ **không sửa được lỗi nguồn**.

## 4. Bộ dữ liệu giả định dùng xuyên suốt bài

Giả sử doanh nghiệp có **bốn cửa hàng** trong hai miền. Dữ liệu đã chuẩn hóa theo **một dòng trên một cửa hàng–tháng**, từ tháng 01 đến tháng 04 năm 2026 tại Việt Nam.

- **Số đơn:** Số đơn đủ điều kiện của cửa hàng trong tháng, mỗi đơn được tính một lần.
- **Giá trị đơn:** Tổng giá trị đơn đủ điều kiện, đơn vị **triệu VND**, không mặc định là doanh thu kế toán.
- **Chi phí marketing:** Chi phí marketing được phân bổ cho cửa hàng–tháng theo quy ước giả định, cũng bằng **triệu VND**.
- Tất cả số liệu đều **dương**, không thiếu dữ liệu, không trùng khóa **(store_id, month)** và không có ngoại tệ.
- Miền Bắc gồm HN01/HN02; miền Nam gồm SG01/SG02.
- Tháng 04 đã hoàn tất; không có kỳ tháng đang chạy trong dữ liệu minh họa.

### 4.1. Bảng nguồn

| Tháng 2026 | Cửa hàng | Miền | Số đơn | Giá trị đơn (triệu VND) | Marketing (triệu VND) |
|---|---|---|---:|---:|---:|
| 01 | HN01 | Bắc | 40 | 80 | 10 |
| 01 | HN02 | Bắc | 30 | 60 | 8 |
| 01 | SG01 | Nam | 50 | 125 | 12 |
| 01 | SG02 | Nam | 20 | 50 | 7 |
| 02 | HN01 | Bắc | 45 | 90 | 11 |
| 02 | HN02 | Bắc | 35 | 70 | 9 |
| 02 | SG01 | Nam | 55 | 143 | 13 |
| 02 | SG02 | Nam | 25 | 65 | 8 |
| 03 | HN01 | Bắc | 50 | 110 | 12 |
| 03 | HN02 | Bắc | 40 | 88 | 10 |
| 03 | SG01 | Nam | 60 | 162 | 14 |
| 03 | SG02 | Nam | 30 | 75 | 9 |
| 04 | HN01 | Bắc | 55 | 121 | 13 |
| 04 | HN02 | Bắc | 40 | 92 | 11 |
| 04 | SG01 | Nam | 65 | 182 | 15 |
| 04 | SG02 | Nam | 35 | 91 | 10 |
| **Tổng** | **16 cửa hàng–tháng** | | **675** | **1.604** | **172** |

**Điểm quan trọng:** Đây là **16 quan sát cấp cửa hàng–tháng**, không phải 16 đơn hàng. Nếu vẽ histogram từ cột **Số đơn**, chúng ta đang xem phân bố **số đơn trong một cửa hàng–tháng**, không phải phân bố tiền của 675 đơn hàng.

### 4.2. Tổng theo tháng để đối soát

| Tháng | Số đơn | Giá trị đơn (triệu VND) | Marketing (triệu VND) |
|---|---:|---:|---:|
| 01/2026 | 140 | 315 | 37 |
| 02/2026 | 160 | 368 | 41 |
| 03/2026 | 180 | 435 | 45 |
| 04/2026 | 195 | 486 | 49 |
| **Tổng** | **675** | **1.604** | **172** |

Kiểm tra tổng giá trị:

~~~text
Tháng 01: 80 + 60 + 125 + 50   = 315 triệu VND
Tháng 02: 90 + 70 + 143 + 65   = 368 triệu VND
Tháng 03: 110 + 88 + 162 + 75 = 435 triệu VND
Tháng 04: 121 + 92 + 182 + 91 = 486 triệu VND

Toàn kỳ: 315 + 368 + 435 + 486 = 1.604 triệu VND
~~~

### 4.3. Tổng theo cửa hàng

| Cửa hàng | Miền | Số đơn | Giá trị đơn (triệu VND) | Marketing (triệu VND) |
|---|---|---:|---:|---:|
| HN01 | Bắc | 190 | 401 | 46 |
| HN02 | Bắc | 145 | 310 | 38 |
| SG01 | Nam | 230 | 612 | 54 |
| SG02 | Nam | 110 | 281 | 34 |
| **Tổng** | | **675** | **1.604** | **172** |

Cả tổng theo tháng và tổng theo cửa hàng phải **khớp 1.604 triệu VND**. Nếu chúng không khớp, cần kiểm tra JOIN, bộ lọc, kỳ hoặc đơn vị trước khi dựng biểu đồ.

## 5. Mục tiêu so sánh: ưu tiên thanh/cột và dot plot

**Câu hỏi:** “Trong bốn cửa hàng, cửa hàng nào đóng góp giá trị đơn nhiều nhất từ tháng 1 đến tháng 4?”

Vì đối tượng là **những nhóm rời rạc** (cửa hàng), lựa chọn mặc định thường tốt là **bar chart** hoặc **column chart**.

### 5.1. Thanh ngang để xếp hạng nhóm

Thứ tự giá trị cả kỳ:

| Thứ hạng theo giá trị | Cửa hàng | Giá trị đơn (triệu VND) |
|---:|---|---:|
| 1 | SG01 | 612 |
| 2 | HN01 | 401 |
| 3 | HN02 | 310 |
| 4 | SG02 | 281 |

Các thanh nên được sắp **giảm dần theo measure** nếu mục đích là so sánh xếp hạng; tên cửa hàng ở trục dọc, giá trị ở trục ngang.

**Vì sao thanh ngang thường phù hợp?**

- Dễ đặt tên danh mục dài.
- So sánh độ dài trên **cùng mốc 0** rõ ràng.
- Tốt khi cần xếp hạng hoặc phát hiện nhóm lớn/nhỏ.
- Ít gây hiểu nhầm hơn biểu đồ tròn khi có nhiều giá trị gần nhau.

Ví dụ với dữ liệu mẫu: **SG01 612 triệu** cao hơn **HN01 401 triệu** là **211 triệu VND**. Tỷ lệ chênh so với HN01 là **211/401 ≈ 52,62%**, nếu cần một phép so sánh tương đối. Nên nói rõ mẫu số thay vì chỉ viết “SG01 hơn 52,6%”.

### 5.2. Cột đứng dùng khi nào?

**Column chart** thuận tiện khi:

- Số nhóm ít và tên ngắn.
- Người dùng quen đọc theo trục ngang.
- Cần so sánh từng kỳ rời rạc như bốn tháng.
- Muốn đặt các nhóm thời gian cạnh nhau mà chưa cần nhấn mạnh tính liên tục.

Nhưng với 30 cửa hàng có tên dài, thanh ngang thường dễ đọc hơn cột dọc.

### 5.3. Trục giá trị của thanh/cột nên bắt đầu từ 0

Chiều dài thanh biểu diễn **độ lớn tuyệt đối**. Nếu cắt trục từ 270 đến 620, khoảng cách giữa **281** và **612** có thể trông lớn hơn rất nhiều so với tỷ lệ thực.

Với ví dụ xếp hạng, trục từ **0 đến trên 612 triệu VND** là lựa chọn minh bạch. Nếu cần làm rõ chênh lệch nhỏ, có thể dùng:

- Bảng số và cột **chênh lệch**.
- **Dot plot** với trục được ghi rõ và ngữ cảnh phù hợp.
- Một biểu đồ hiệu số riêng có mốc tham chiếu.
- Chú thích giá trị trực tiếp.

**Không cắt trục thanh/cột để phóng đại khác biệt**, trừ trường hợp đặc biệt được giải thích minh bạch và không gây hiểu sai độ dài.

### 5.4. Dot plot để so sánh nhiều giá trị chính xác

**Dot plot** đặt một điểm lên trục số chung cho từng nhóm. Nó hữu ích khi:

- Có nhiều danh mục hơn số lượng phù hợp với cột.
- Cần so sánh chênh lệch nhỏ.
- Muốn đặt **hai thời điểm** cạnh nhau bằng dumbbell chart để xem biến động của từng nhóm.

Nếu dùng dumbbell chart cho tháng 01 và 04:

| Cửa hàng | Tháng 01 | Tháng 04 | Thay đổi tuyệt đối (triệu VND) |
|---|---:|---:|---:|
| HN01 | 80 | 121 | +41 |
| HN02 | 60 | 92 | +32 |
| SG01 | 125 | 182 | +57 |
| SG02 | 50 | 91 | +41 |

Biểu đồ hai điểm nối bằng đoạn thẳng cho thấy **mức thay đổi của từng cửa hàng** tốt hơn khi chỉ muốn so hai mốc. Tuy nhiên, nó **không cho biết đường đi của tháng 2 và tháng 3**; muốn thấy xu hướng đầy đủ phải dùng biểu đồ thời gian.

### 5.5. So sánh tuyệt đối hay tương đối?

Cửa hàng nhỏ có thể tăng **tỷ lệ phần trăm** cao hơn nhưng **đóng góp thêm ít tiền** hơn cửa hàng lớn.

Từ tháng 1 đến tháng 4:

~~~text
SG01: 125 → 182, tăng 57 triệu VND
Tăng trưởng so với tháng 01 = 57 / 125 = 45,6%

SG02: 50 → 91, tăng 41 triệu VND
Tăng trưởng so với tháng 01 = 41 / 50 = 82%
~~~

Nếu câu hỏi là **“Ai đóng góp tăng trưởng tuyệt đối nhiều nhất?”**, SG01 đứng đầu (+57 triệu VND). Nếu câu hỏi là **“Ai tăng nhanh nhất so với quy mô ban đầu?”**, SG02 nổi bật (+82%). Hai biểu đồ cần tên KPI và đơn vị khác nhau; không dùng một tiêu đề “Tăng trưởng” mơ hồ.

## 6. Mục tiêu xu hướng: đường khi thứ tự thời gian quan trọng

**Câu hỏi:** “Giá trị đơn đủ điều kiện thay đổi như thế nào từ tháng 1 tới tháng 4?”

Thời gian có thứ tự và các điểm liên tiếp, nên **line chart** là lựa chọn thường dùng.

### 6.1. Ví dụ đường xu hướng tổng giá trị

| Tháng | Giá trị đơn (triệu VND) | Thay đổi so với tháng trước | Tăng trưởng so với tháng trước |
|---|---:|---:|---:|
| 01/2026 | 315 | — | — |
| 02/2026 | 368 | +53 | ≈ 16,83% |
| 03/2026 | 435 | +67 | ≈ 18,21% |
| 04/2026 | 486 | +51 | ≈ 11,72% |

Tổng mức tăng tháng 4 so với tháng 1:

~~~text
486 - 315 = 171 triệu VND
(486 / 315 - 1) × 100% ≈ 54,29%
~~~

**Cách đọc đúng:** Giá trị tăng ở cả ba bước tháng liên tiếp; **tốc độ tăng theo tháng cao nhất ở tháng 3**, thấp hơn ở tháng 4. Không kết luận rằng **nhu cầu thị trường chắc chắn tăng theo mùa** chỉ từ bốn tháng của một năm.

### 6.2. Vì sao đường khác cột theo thời gian?

- **Đường** nhấn mạnh **quỹ đạo** và các đoạn tăng/giảm giữa các mốc.
- **Cột** nhấn mạnh **quy mô từng kỳ**, phù hợp khi các kỳ rời rạc hoặc cần so chính xác chiều cao.
- Với chuỗi thời gian dài và nhịp đều, đường thường gọn và dễ đọc hơn nhiều cột.
- Với chỉ hai hoặc ba mốc, dot plot/cột có thể trực quan hơn.

Đường nối các giá trị tháng **không có nghĩa ta quan sát số liệu từng ngày ở giữa**. Nó chỉ giúp mắt đọc hướng biến động của các điểm tổng hợp theo tháng.

### 6.3. Chọn độ hạt thời gian đúng câu hỏi

Báo cáo theo ngày, tuần, tháng hay quý có thể cho câu chuyện khác nhau:

- **Ngày:** Phát hiện đột biến hoặc ngày nghỉ nhưng có thể nhiễu.
- **Tuần:** Hữu ích cho nhịp vận hành, cần thống nhất tuần bắt đầu thứ mấy.
- **Tháng:** Phù hợp báo cáo quản trị, nhưng tháng có 28–31 ngày.
- **Quý:** Dễ xem xu hướng dài hạn, có thể che biến động trong tháng.

Tháng 2 có ít ngày hơn tháng 1; tổng giá trị tháng tăng không tự chứng minh năng suất bình quân mỗi ngày tăng tương ứng. Nếu câu hỏi là **giá trị bình quân/ngày**, cần tổng tháng chia **số ngày phù hợp** (ngày lịch, ngày hoạt động, ngày làm việc theo định nghĩa). Không mặc định chia mọi tháng cho 30.

### 6.4. Trục y của line chart

Với biểu đồ đường, trục y **không phải luôn bắt đầu từ 0** nếu mục tiêu là xem biến động nhỏ và mức nền được ghi rõ. Tuy nhiên, trục bị cắt có thể khiến thay đổi nhỏ trông lớn.

Thực hành tốt:

- Công bố **trục và đơn vị đầy đủ**.
- Đặt khoảng trục phù hợp để không phóng đại độ dốc.
- Nếu giá trị gần nhau, có thể thêm **bảng số** hoặc cột phần trăm tăng trưởng.
- Không cố dùng hai trục tung chỉ để hai đường “trông có liên hệ”.

### 6.5. Trường hợp nhiều chuỗi thời gian

Muốn xem bốn cửa hàng qua bốn tháng, có thể vẽ **bốn đường** với màu nhất quán. Nhưng nếu có 40 cửa hàng, biểu đồ sẽ trở thành “mớ mì” khó đọc. Các lựa chọn:

- **Small multiples:** Mỗi cửa hàng một biểu đồ nhỏ, cùng trục để so sánh.
- **Heatmap:** Hàng là cửa hàng, cột là tháng, màu biểu diễn giá trị.
- Bộ lọc chọn vài cửa hàng quan trọng; luôn ghi rõ nhóm đã chọn.
- Chỉ dùng **top N** với chú giải phạm vi để tránh người xem tưởng đây là toàn bộ hệ thống.

## 7. Mục tiêu phân bố: histogram và box plot

**Câu hỏi:** “Số đơn theo từng cửa hàng–tháng tập trung ở khoảng nào?”

Ở đây cần xem **phân bố của 16 quan sát số đơn**; không phải so sánh tên cửa hàng riêng lẻ hay xem diễn biến theo tháng.

### 7.1. Histogram khác bar chart

**Bar chart (so sánh):**

- Trục x/y theo **danh mục rời rạc**, ví dụ HN01, HN02, SG01, SG02.
- Chiều cao/thanh có thể là **SUM giá trị** hoặc số đơn theo nhóm.
- Khoảng cách giữa thanh nhấn mạnh các loại khác nhau.

**Histogram (phân bố):**

- Trục số được chia thành các **khoảng liên tiếp** (bins).
- Chiều cao cho biết **bao nhiêu quan sát** nằm trong mỗi khoảng, hoặc tần suất/mật độ được định nghĩa.
- Các bins kế tiếp nhau, phản ánh một đại lượng số liên tục hoặc có thứ tự.

**Không gọi biểu đồ đếm theo cửa hàng là histogram** chỉ vì nó dùng các cột dựng đứng.

### 7.2. Tính histogram từ tập 16 cửa hàng–tháng

Danh sách số đơn:

~~~text
Tháng 01: 40, 30, 50, 20
Tháng 02: 45, 35, 55, 25
Tháng 03: 50, 40, 60, 30
Tháng 04: 55, 40, 65, 35
~~~

Nếu chọn khoảng rộng **10 đơn**:

| Khoảng số đơn mỗi cửa hàng–tháng | Số quan sát | Tỷ trọng trên 16 quan sát |
|---|---:|---:|
| 20–29 | 2 | 12,5% |
| 30–39 | 4 | 25,0% |
| 40–49 | 4 | 25,0% |
| 50–59 | 4 | 25,0% |
| 60–69 | 2 | 12,5% |
| **Tổng** | **16** | **100%** |

Kết quả có thể đọc là: **12/16 quan sát**, tương ứng **75% cửa hàng–tháng**, có số đơn từ 30 đến 59. Đây **không phải** “75% số đơn hàng” vì mỗi quan sát là một cửa hàng–tháng, bất kể quy mô của nó.

### 7.3. Các số tóm tắt bổ trợ

Sắp xếp 16 giá trị:

~~~text
20, 25, 30, 30, 35, 35, 40, 40,
40, 45, 50, 50, 55, 55, 60, 65
~~~

Các chỉ số:

- **Nhỏ nhất:** 20 đơn.
- **Lớn nhất:** 65 đơn.
- **Trung vị:** 40 đơn, vì hai quan sát giữa đều là 40.
- **Trung bình:** 675 / 16 = **42,1875 đơn mỗi cửa hàng–tháng**.
- **Khoảng biến thiên:** 65 − 20 = **45 đơn**.

Histogram cho thấy tần suất theo khoảng, trong khi các số trên giúp kiểm tra tính hợp lý và mô tả tập dữ liệu.

### 7.4. Chọn bin width có thể thay đổi cách nhìn

Nếu chia bins quá rộng, phân bố bị gom thành một vài cột; quá hẹp, kết quả rời rạc và khó nhìn xu hướng. Vì vậy:

1. Ghi rõ **biên khoảng** và quy tắc gồm/không gồm đầu mút.
2. Nếu so hai nhóm, dùng **cùng cách chia khoảng**.
3. Không thay bin width giữa hai biểu đồ để tạo khác biệt thị giác giả.
4. Với số ít quan sát như ví dụ 16 dòng, có thể bổ sung **dot plot của từng quan sát** để người đọc thấy dữ liệu thật.

Quy tắc nửa mở có thể viết như sau:

~~~text
[20,30): 20 đến dưới 30
[30,40): 30 đến dưới 40
[40,50): 40 đến dưới 50
[50,60): 50 đến dưới 60
[60,70): 60 đến dưới 70
~~~

Các bins đều rộng **10**, nên chiều cao tần suất có thể so trực tiếp. Nếu bins có độ rộng khác nhau, phải cẩn trọng dùng **mật độ** để diện tích phản ánh đúng tần suất, thay vì chỉ so chiều cao.

### 7.5. Box plot dùng khi nào?

**Box plot** tóm tắt một phân bố bằng trung vị, các tứ phân vị, khoảng râu theo quy ước và những điểm ngoại lệ. Hữu ích khi:

- Muốn so phân bố của nhiều nhóm, ví dụ số đơn cửa hàng–tháng theo miền.
- Cần nhìn nhanh mức trung tâm, độ phân tán, các điểm xa phần lớn dữ liệu.
- Có đủ số quan sát để tứ phân vị ổn định và người dùng hiểu cách đọc.

Box plot **không hiển thị toàn bộ hình dạng phân bố**. Với mẫu rất nhỏ, hãy cân nhắc hiển thị các điểm dữ liệu cùng box plot hoặc dùng dot plot.

**Không kết luận một điểm là dữ liệu sai chỉ vì nó nằm ngoài râu box plot.** Điểm ngoại lệ có thể là sự kiện kinh doanh thật và cần xác minh trước khi loại.

### 7.6. Phân bố ở cấp giao dịch cần bảng giao dịch

Nếu người dùng hỏi **“Phân bố giá trị của từng đơn hàng?”**, bảng cửa hàng–tháng trong bài **không đủ**. Muốn vẽ histogram giá trị đơn, phải có **giá trị từng đơn** hoặc dữ liệu đã tổng hợp đúng các bins ở cấp đơn. Không được lấy 16 tổng cửa hàng–tháng để trả lời phân bố của 675 đơn.

## 8. Mục tiêu quan hệ: scatter plot cho hai biến số

**Câu hỏi:** “Trong 16 cửa hàng–tháng, chi phí marketing có đi cùng giá trị đơn cao hơn không?”

Khi cả hai biến đều là số và cùng được đo trên một đơn vị quan sát, **scatter plot** là lựa chọn tự nhiên.

### 8.1. Xác định hai trục và điểm dữ liệu

- **Trục x:** Chi phí marketing phân bổ của cửa hàng–tháng, **triệu VND**.
- **Trục y:** Giá trị đơn đủ điều kiện của cùng cửa hàng–tháng, **triệu VND**.
- **Một điểm:** Một cặp **(store_id, month)**. Có **16 điểm** trong tập ví dụ.
- **Màu:** Có thể phân biệt miền Bắc/Nam khi thật sự cần kiểm tra theo vùng.
- **Tooltip:** Cửa hàng, tháng, số đơn, giá trị, chi phí và thời điểm dữ liệu.

Ví dụ một số điểm:

| Cửa hàng–tháng | Marketing x (triệu VND) | Giá trị y (triệu VND) |
|---|---:|---:|
| HN01–01 | 10 | 80 |
| HN01–04 | 13 | 121 |
| SG01–01 | 12 | 125 |
| SG01–04 | 15 | 182 |
| SG02–01 | 7 | 50 |
| SG02–04 | 10 | 91 |

Cần dùng đủ **16 điểm** khi phân tích toàn bộ dữ liệu; bảng sáu điểm chỉ minh họa cách đọc tọa độ.

### 8.2. Scatter plot cho thấy và không cho thấy điều gì?

Có thể quan sát:

- Các điểm tập trung ở vùng x/y nào?
- Các điểm có xu hướng đi lên, đi xuống hay không rõ chiều?
- Có cụm theo miền hoặc cửa hàng?
- Có điểm khác biệt cần điều tra?
- Mối quan hệ có thể phi tuyến hoặc thay đổi theo quy mô?

**Không thể kết luận**: “Chi thêm 1 triệu marketing sẽ chắc chắn tạo thêm X triệu giá trị đơn” chỉ từ scatter plot. Doanh số và chi phí marketing có thể cùng tăng theo **quy mô cửa hàng**, **mùa vụ**, **giá**, **khuyến mại**, **sức mua**, hoặc doanh nghiệp có thể phân bổ nhiều ngân sách hơn cho cửa hàng đang bán tốt.

Trong tập ví dụ, cả hai biến nhìn chung tăng qua các tháng. Đó là **đồng biến quan sát được**, không phải bằng chứng marketing gây tăng trưởng.

### 8.3. Tránh tổng hợp sai cấp độ khi tìm quan hệ

Nếu dùng **giá trị tháng toàn công ty** nhưng **chi phí marketing của từng cửa hàng**, mỗi điểm sẽ kết hợp các cấp phân tích khác nhau và trở nên không có nghĩa.

Cần thống nhất:

~~~text
Một điểm = một cửa hàng × một tháng
x = marketing của đúng cửa hàng–tháng đó
y = giá trị đơn của đúng cửa hàng–tháng đó
~~~

Nếu nhóm lại thành **bốn điểm theo tháng toàn công ty**, có quá ít điểm để đưa ra nhận định ổn định. Nếu nhóm lại thành **bốn điểm theo cửa hàng cả kỳ**, đó là câu hỏi ở cấp cửa hàng. Các hình dạng khác nhau có thể xuất hiện do mức tổng hợp, không phải do nguồn dữ liệu mâu thuẫn.

### 8.4. Correlation và hồi quy cần thận trọng

Có thể thêm đường xu hướng hoặc hệ số tương quan khi:

- Có đủ điểm để kết quả có ý nghĩa phân tích.
- Cách tính, phạm vi, ngoại lệ và độ tin cậy được công bố.
- Đã xem các điểm bất thường và ảnh hưởng của nhóm/cụm.
- Không mô tả tương quan thành tác động nhân quả.

Bộ ví dụ có bốn cửa hàng được quan sát lặp lại qua bốn tháng, nên các điểm **không nhất thiết độc lập**. Một hồi quy đơn giản trên 16 điểm mà bỏ qua cửa hàng và thời gian có thể dẫn đến kết luận sai. Để đánh giá **tác động marketing**, có thể cần thí nghiệm, nhóm đối chứng hoặc thiết kế phân tích có kiểm soát thích hợp.

### 8.5. Bubble chart có thực sự cần thiết?

**Bubble chart** thêm kích thước điểm để biểu diễn biến thứ ba, ví dụ số đơn. Nhưng kích thước hình tròn thường khó so chính xác hơn vị trí trên trục, và điểm lớn có thể che điểm nhỏ.

Chỉ dùng khi câu hỏi thật sự cần biến thứ ba, có chú giải kích thước và cách tỷ lệ diện tích nhất quán. Nếu mục tiêu là xem mối liên hệ giữa hai biến, scatter plot đơn giản thường rõ hơn.

## 9. Khi nào dùng biểu đồ cơ cấu, heatmap và small multiples?

Bốn mục tiêu chính không bao trùm mọi cách trình bày. Một số câu hỏi cần bổ sung:

### 9.1. Cơ cấu theo miền: stacked bar

Từ dữ liệu mẫu:

| Tháng | Miền Bắc (triệu VND) | Miền Nam (triệu VND) | Tổng |
|---|---:|---:|---:|
| 01 | 140 | 175 | 315 |
| 02 | 160 | 208 | 368 |
| 03 | 198 | 237 | 435 |
| 04 | 213 | 273 | 486 |
| **Tổng** | **711** | **893** | **1.604** |

Một **stacked column chart** theo tháng giúp xem **cả tổng và thành phần**. Trong toàn kỳ:

~~~text
Miền Bắc = 711 / 1.604 ≈ 44,33%
Miền Nam = 893 / 1.604 ≈ 55,67%
~~~

Nếu mục tiêu là so **tỷ trọng**, có thể dùng **100% stacked column chart**; nhưng lúc đó mỗi cột đều cao 100%, **không cho thấy quy mô tổng 315 và 486 khác nhau thế nào**. Nên đặt thêm nhãn tổng hoặc biểu đồ tuyệt đối nếu cần xem quy mô.

### 9.2. Pie/donut: dùng hạn chế

Biểu đồ tròn thích hợp nhất khi:

- Các phần **loại trừ nhau và cùng tạo thành một tổng**.
- Có ít nhóm, tỷ trọng khác biệt rõ.
- Câu hỏi chính là **tỷ phần trong một tổng tại một thời điểm**.

Với hai miền, donut có thể trình bày **44,33% và 55,67%**, nhưng thanh 100% hoặc bảng tỷ trọng có thể giúp so sánh tốt hơn. Với 12 kênh, tỷ trọng gần nhau hoặc nhiều mốc thời gian, pie/donut thường khó đọc.

**Không cộng các lát của những mẫu số khác nhau thành một biểu đồ tròn.**

### 9.3. Heatmap: nhiều nhóm × nhiều kỳ

Nếu cần xem 20 cửa hàng qua 24 tháng, bảng heatmap có thể:

- Hàng: cửa hàng.
- Cột: tháng.
- Màu: giá trị đơn hoặc thay đổi theo kỳ.

Tuy nhiên, người đọc có thể khó suy ra **con số chính xác** từ màu; cần tooltip/nhãn hoặc bảng. Thang màu phải nhất quán giữa các phần báo cáo nếu muốn so trực tiếp.

### 9.4. Small multiples: so nhiều chuỗi nhưng giữ trục chung

Bốn biểu đồ đường nhỏ, mỗi cửa hàng một biểu đồ, có thể dễ đọc hơn một biểu đồ bốn đường đè lên nhau.

Khi mục tiêu là **so sánh độ lớn giữa cửa hàng**, giữ **cùng miền giá trị trục y**. Nếu mỗi biểu đồ tự co giãn trục, đường của cửa hàng nhỏ có thể trông biến động mạnh ngang cửa hàng lớn dù mức tiền khác xa.

Nếu muốn so **phần trăm tăng so với tháng đầu**, có thể chuẩn hóa mỗi chuỗi thành chỉ số gốc **100 ở tháng 1**, rồi đặt tên rõ “Chỉ số so với tháng đầu”, không gọi đây là giá trị tuyệt đối.

## 10. Chọn cách biểu diễn theo dạng dữ liệu và số nhóm

Một bảng quyết định thực dụng:

| Tình huống | Nên cân nhắc | Tránh hoặc kiểm tra kỹ |
|---|---|---|
| Xếp hạng 4 cửa hàng | Thanh ngang giảm dần | Pie nhiều lát hoặc thanh cắt trục |
| So 2 kỳ đầu–cuối | Dumbbell/dot plot hoặc cột cạnh nhau | Đường quá dài nếu chỉ có hai điểm |
| Xem tổng mỗi tháng | Đường hoặc cột theo tháng | Trục thời gian đảo thứ tự |
| Xem nhiều cửa hàng theo tháng | Small multiples, heatmap, vài đường có chọn lọc | 30 đường chồng nhau |
| Tìm phân bố số đơn mỗi cửa hàng–tháng | Histogram, dot plot, box plot | Bar theo cửa hàng nhưng gọi là phân bố |
| Tìm mối liên hệ marketing và giá trị đơn | Scatter plot theo cùng cửa hàng–tháng | Hai đường trục kép để gợi quan hệ giả |
| Xem thành phần Bắc/Nam qua tháng | Stacked bar, 100% stacked nếu đo tỷ trọng | Pie riêng từng tháng khó so |
| Cần so chính xác vài số KPI | Bảng số hoặc KPI card có đơn vị | Visual trang trí không mang thông tin |
| Danh sách 300 SKU | Bảng có tìm kiếm hoặc top N có tiêu chí | Cột dày đặc nhãn không đọc được |
| Một tỷ lệ theo mục tiêu | Bullet chart hoặc thanh tiến độ có mốc chuẩn rõ | Gauge nhiều hiệu ứng chỉ để hiện 78% |

Đừng cố dùng biểu đồ khi người quản lý cần **giá trị chính xác**, ví dụ danh sách hóa đơn cần đối soát. Bảng có sắp xếp, lọc và chú thích đôi khi là hình thức tốt nhất.

## 11. Chọn thước đo và mẫu số trước khi chọn màu

Trực quan hóa dễ gây nhầm nhất khi **tên KPI** không tương ứng **công thức**.

### 11.1. Tổng tiền khác giá trị đơn bình quân

Trong mẫu:

~~~text
Tổng giá trị đơn = 1.604 triệu VND
Tổng số đơn      = 675
AOV toàn kỳ      = 1.604 / 675 ≈ 2,3763 triệu VND/đơn
~~~

Nếu muốn so **AOV theo cửa hàng**, hãy tính:

~~~text
HN01: 401 / 190 ≈ 2,1105 triệu VND/đơn
HN02: 310 / 145 ≈ 2,1379 triệu VND/đơn
SG01: 612 / 230 ≈ 2,6609 triệu VND/đơn
SG02: 281 / 110 ≈ 2,5545 triệu VND/đơn
~~~

Không lấy **trung bình đơn giản** của bốn AOV cửa hàng làm AOV toàn kỳ vì số đơn của mỗi cửa hàng khác nhau. Tổng KPI phải tính lại **tổng giá trị / tổng đơn**.

Biểu đồ so AOV với tổng giá trị đơn có thể cho **thứ hạng khác nhau**. Cần nêu rõ người dùng muốn so quy mô hay giá trị đơn bình quân.

### 11.2. Tăng trưởng tuyệt đối khác tăng trưởng phần trăm

- **Tăng tuyệt đối:** Kỳ này − kỳ trước; đơn vị triệu VND.
- **Tăng trưởng %:** (Kỳ này / kỳ trước − 1) × 100%, khi kỳ trước khác 0 và có ý nghĩa.
- **Chênh lệch điểm phần trăm:** Dùng khi so hai tỷ lệ, ví dụ 60% lên 65% là **+5 điểm phần trăm**, không phải +5% theo nghĩa tương đối.

Khi kỳ trước bằng 0 hoặc số âm, tỷ lệ tăng trưởng có thể không xác định hoặc không hữu ích về nghiệp vụ. Không tự hiển thị “∞%” mà không có giải thích.

### 11.3. Tổng khác tỷ trọng

Tháng 4 miền Nam có **273 triệu VND** so với miền Bắc **213 triệu VND**. Nếu câu hỏi là “miền nào lớn hơn?”, dùng giá trị tuyệt đối; nếu “miền nào chiếm tỷ trọng lớn hơn?”, tính trên **mẫu số 486 triệu VND của tháng 4**, không dùng tổng cả bốn tháng.

## 12. Mã SQL minh họa để tạo dữ liệu cho biểu đồ

Các truy vấn dưới dùng giả định bảng **fact_store_month** có một dòng trên **(store_id, month_start)**, các cột **region**, **order_count**, **order_value_million_vnd**, **marketing_million_vnd**. Cú pháp có thể cần điều chỉnh theo hệ quản trị SQL thực tế.

### 12.1. Dữ liệu cho biểu đồ so sánh theo cửa hàng

~~~sql
SELECT
    store_id,
    SUM(order_count) AS orders,
    SUM(order_value_million_vnd) AS order_value_million_vnd
FROM fact_store_month
WHERE month_start >= DATE '2026-01-01'
  AND month_start <  DATE '2026-05-01'
GROUP BY store_id
ORDER BY order_value_million_vnd DESC;
~~~

Kết quả giá trị cần khớp **SG01 612, HN01 401, HN02 310, SG02 281** triệu VND.

### 12.2. Dữ liệu cho biểu đồ xu hướng tháng

~~~sql
SELECT
    month_start,
    SUM(order_count) AS orders,
    SUM(order_value_million_vnd) AS order_value_million_vnd
FROM fact_store_month
WHERE month_start >= DATE '2026-01-01'
  AND month_start <  DATE '2026-05-01'
GROUP BY month_start
ORDER BY month_start;
~~~

Kết quả kỳ vọng: **315, 368, 435, 486** triệu VND theo thứ tự tháng 1–4.

### 12.3. Dữ liệu cho histogram

~~~sql
WITH binned AS (
    SELECT
        CASE
            WHEN order_count >= 20 AND order_count < 30 THEN '20-29'
            WHEN order_count >= 30 AND order_count < 40 THEN '30-39'
            WHEN order_count >= 40 AND order_count < 50 THEN '40-49'
            WHEN order_count >= 50 AND order_count < 60 THEN '50-59'
            WHEN order_count >= 60 AND order_count < 70 THEN '60-69'
            ELSE 'OUTSIDE_BINS'
        END AS order_count_bin
    FROM fact_store_month
    WHERE month_start >= DATE '2026-01-01'
      AND month_start <  DATE '2026-05-01'
)
SELECT
    order_count_bin,
    COUNT(*) AS store_month_observations
FROM binned
GROUP BY order_count_bin;
~~~

Kết quả mong đợi: **2, 4, 4, 4, 2** theo các bin 20–29 đến 60–69; không có OUTSIDE_BINS.

Đây là **COUNT số dòng cửa hàng–tháng** trong bin, **không** phải SUM(order_count) để đếm số đơn. Nếu thay COUNT(*) bằng SUM(order_count), biểu đồ sẽ trả một phân bố có ý nghĩa khác và phải đổi tên.

### 12.4. Dữ liệu cho scatter plot

~~~sql
SELECT
    store_id,
    region,
    month_start,
    marketing_million_vnd AS marketing_x,
    order_value_million_vnd AS order_value_y,
    order_count
FROM fact_store_month
WHERE month_start >= DATE '2026-01-01'
  AND month_start <  DATE '2026-05-01';
~~~

Truy vấn phải trả **16 dòng** nếu bảng đúng grain. Nếu trả 32 hoặc 64 dòng sau khi JOIN bảng phân cấp, phải kiểm tra khóa trùng trước khi đưa vào scatter plot.

### 12.5. Đối soát cùng một phạm vi

~~~sql
SELECT
    COUNT(*) AS store_month_rows,
    SUM(order_count) AS total_orders,
    SUM(order_value_million_vnd) AS total_value_million_vnd,
    SUM(marketing_million_vnd) AS total_marketing_million_vnd
FROM fact_store_month
WHERE month_start >= DATE '2026-01-01'
  AND month_start <  DATE '2026-05-01';
~~~

Kỳ vọng:

~~~text
store_month_rows = 16
total_orders = 675
total_value_million_vnd = 1604
total_marketing_million_vnd = 172
~~~

**Trước khi phát hành biểu đồ**, kiểm tra các tổng trên khớp mô hình chuẩn và nguồn theo cùng điều kiện lọc.

## 13. Nguyên tắc trục, màu, nhãn và khả năng tiếp cận

### 13.1. Trục và đơn vị

Một biểu đồ tốt cần trả lời ngay:

- Trục số đo **triệu VND**, **VND**, **đơn** hay **%**?
- Trục thời gian là **ngày, tuần, tháng hoặc quý tài chính**?
- Các mốc thời gian có đều nhau không?
- Trục đang bắt đầu từ **0** hay bị cắt?
- Có dùng **thang log** hay chuẩn hóa chỉ số không?

Nếu dùng thang log, phải ghi rõ và bảo đảm người xem biết khoảng cách trên trục mang ý nghĩa **tỷ lệ nhân**, không phải chênh lệch số học trực tiếp. Không áp log tùy tiện cho dữ liệu bằng 0 hoặc âm.

### 13.2. Màu có nhiệm vụ, không chỉ trang trí

- **Phân nhóm:** Dùng màu phân biệt miền/kênh, ổn định giữa các biểu đồ.
- **Độ lớn liên tục:** Dùng thang màu có thứ tự từ thấp đến cao.
- **Chênh lệch so với mốc:** Dùng thang phân kỳ quanh điểm 0/mục tiêu nếu có ý nghĩa.
- **Nhấn mạnh ngoại lệ:** Chỉ tô nổi nhóm cần chú ý, các nhóm khác dùng màu trung tính.

Không dùng màu đỏ/xanh để kết luận tốt/xấu khi nghiệp vụ chưa định nghĩa hướng mong muốn. Ví dụ **chi phí thấp** không phải luôn tốt nếu dẫn đến thiếu đầu tư; **tỷ lệ cao** không phải luôn tốt nếu đó là tỷ lệ hoàn trả.

### 13.3. Thiết kế cho người khó phân biệt màu

- Không dùng **chỉ màu** để phân biệt nhóm: bổ sung tên, giá trị, ký hiệu hoặc đường nét.
- Bảo đảm tương phản chữ với nền và các điểm đánh dấu.
- Với đường xu hướng nhiều chuỗi, cân nhắc nhãn trực tiếp ở cuối đường.
- Với heatmap, có tooltip và bảng số cho người cần xem giá trị chính xác.
- Tiêu đề, chú giải và mô tả ngắn nên cho biết thông điệp mà không đòi hỏi người đọc phải giải mã màu.

### 13.4. Nhãn số và độ chính xác

Ví dụ có thể hiển thị **1.604 triệu VND** hoặc **1,604 tỷ VND**, nhưng phải giữ đơn vị nhất quán. Không hiển thị “1.604 VND” khi giá trị lưu là **triệu VND**.

Tỷ lệ tăng **11,72%** có thể làm tròn **11,7%** trong thẻ KPI; nên tránh quá nhiều số lẻ tạo cảm giác chính xác giả. Khi cần đối soát, cung cấp bảng số hoặc tooltip với giá trị phù hợp.

### 13.5. Tiêu đề mô tả câu hỏi thay vì chỉ tên biến

Chưa tốt: **“Sales by Month”**.

Tốt hơn: **“Giá trị đơn đủ điều kiện tăng từ 315 lên 486 triệu VND trong tháng 1–4/2026”**, nếu đây là nội dung biểu đồ thực sự hỗ trợ.

Nhưng tiêu đề không được kết luận nhân quả hoặc dự báo khi biểu đồ chỉ mô tả quá khứ. Ví dụ không viết **“Marketing giúp doanh số tăng 54%”** chỉ vì chi phí marketing và giá trị đơn đều tăng trong mẫu.

## 14. Bẫy trực quan hóa dễ dẫn tới quyết định sai

### 14.1. Cắt trục thanh/cột

Một cột có giá trị **486** có thể trông cao gấp nhiều lần cột **435** nếu trục bắt đầu từ 430. Chênh thực tế chỉ là **51 triệu VND ≈ 11,72%** so với tháng 3. Bắt đầu từ 0 với thanh/cột để độ dài trung thực về quy mô.

### 14.2. Hai trục tung để tạo quan hệ giả

Vẽ giá trị đơn và chi phí marketing trên cùng chart nhưng với **hai trục y tùy ý** có thể khiến hai đường trùng khít hoặc tách xa chỉ do cách chọn thang. Nếu câu hỏi là **quan hệ giữa hai biến**, scatter plot thường thể hiện trực tiếp hơn; nếu chỉ muốn theo dõi từng chuỗi, dùng hai biểu đồ nhỏ có chú giải.

### 14.3. Biểu đồ 3D và hiệu ứng trang trí

Cột 3D, bánh tròn nghiêng, bóng đổ hoặc phối cảnh làm khó so độ dài/diện tích thực. Trong BI phục vụ quyết định, ưu tiên hình 2D, trục rõ và nhãn trực tiếp.

### 14.4. Chọn khoảng histogram để có câu chuyện mong muốn

Thay bins từ 10 đơn sang 25 đơn có thể làm phân bố trông khác đáng kể. Nên công bố quy tắc bins và giữ nhất quán khi so các nhóm; không chọn bins để tạo cảm giác dữ liệu “đều” hoặc “lệch” hơn thực tế.

### 14.5. Gộp nhóm làm mất ngoại lệ

Một cửa hàng có doanh số thấp bất thường có thể biến mất khi chỉ vẽ tổng miền. Nên hỗ trợ drill-down hoặc xem phân bố ở cấp thấp hơn; đồng thời tránh cho phép người dùng SUM các dòng tổng sẵn có và dòng chi tiết cùng lúc.

### 14.6. Dùng top N rồi quên phần còn lại

Chỉ hiển thị top 5 kênh có thể hữu ích, nhưng tổng top 5 **không phải toàn bộ**. Nêu rõ phạm vi top N, cân nhắc thêm nhóm **“Khác”** và kiểm tra tổng.

### 14.7. Lọc dữ liệu rỗng mà không báo

Nếu thiếu một tháng do pipeline lỗi, nối thẳng hai tháng kế tiếp bằng đường có thể gợi xu hướng liên tục giả. Cần phân biệt:

- **0 thật:** Có dữ liệu và giá trị bằng 0.
- **NULL/không có dữ liệu:** Chưa nhận hoặc không áp dụng.
- **Kỳ chưa chốt:** Số tạm tính.

Cách biểu diễn khoảng trống, đường đứt hoặc chú giải cần bám quy tắc dữ liệu.

### 14.8. Phần trăm thay đổi thiếu mẫu số

Nếu KPI tăng từ 1 lên 2, tỷ lệ tăng 100% nhưng mức tăng chỉ 1 đơn. Phải xem **giá trị gốc, cỡ mẫu** và đơn vị trước khi nhấn mạnh phần trăm.

### 14.9. Scatter plot bị che điểm

Nếu nhiều quan sát có cùng tọa độ, một chấm có thể che nhiều dòng. Có thể dùng độ trong suốt, jitter **chỉ khi không làm sai giá trị gốc** hoặc phép đếm chồng điểm. Không kết luận có một quan sát khi thực tế nhiều điểm trùng.

### 14.10. Dùng bản đồ chỉ vì có tên địa điểm

Khi chỉ so giá trị của bốn cửa hàng, **thanh xếp hạng** thường giúp đọc nhanh hơn bản đồ. Bản đồ hữu ích nếu **vị trí và quan hệ địa lý** quan trọng cho quyết định, chẳng hạn vùng phủ, khoảng cách, phân bố theo địa bàn. Không đưa bản đồ vào mọi dashboard có trường tỉnh/thành chỉ để trang trí.

## 15. Quy trình thiết kế biểu đồ trong dự án BI

### Bước 1 — Xác định người xem và quyết định

Ví dụ giám đốc kinh doanh muốn phân bổ thời gian phân tích cho cửa hàng có tăng trưởng hoặc mức hiệu quả bất thường. Câu hỏi nên cụ thể: **cửa hàng nào có giá trị tăng nhanh nhất, theo số tuyệt đối hay tỷ lệ?**

### Bước 2 — Chốt KPI, grain và bộ lọc

Dùng **giá trị đơn đủ điều kiện**, tháng theo ngày nghiệp vụ đã duyệt, đơn vị **triệu VND**, grain **cửa hàng–tháng**. Nếu các công cụ tính số khác nhau, dừng ở bước đối soát định nghĩa.

### Bước 3 — Tạo bảng kết quả trước khi vẽ

Đầu tiên nên có bảng dữ liệu hậu tổng hợp giống mục 4.2 hoặc 4.3. Điều này làm rõ trục, tổng và bộ lọc trước khi chọn visual.

### Bước 4 — Chọn visual theo câu hỏi

- Xếp hạng cửa hàng → thanh ngang.
- Xu hướng tháng → đường.
- Phân bố số đơn/cửa hàng–tháng → histogram.
- Marketing so với giá trị đơn → scatter.
- Tỷ trọng miền theo tháng → stacked column hoặc bảng tỷ trọng.

### Bước 5 — Thiết kế trực quan trung thực

Đặt tiêu đề, đơn vị, trục, mốc 0 phù hợp, màu có ý nghĩa, hiển thị số thiếu và thời gian cập nhật.

### Bước 6 — Kiểm thử bằng câu hỏi ngược

Hãy hỏi một người xem chưa quen dữ liệu:

- Biểu đồ đang trả lời câu hỏi gì?
- Một điểm hoặc một cột biểu thị **bao nhiêu quan sát**?
- Đơn vị tiền và kỳ là gì?
- Khi đổi bộ lọc, tổng có khớp không?
- Người xem có hiểu nhầm tương quan thành nguyên nhân không?

Nếu không trả lời được, sửa biểu đồ hoặc metadata trước khi phát hành.

### Bước 7 — Phát hành và theo dõi

- Kiểm tra pipeline làm mới và trạng thái kỳ.
- Đối soát với báo cáo nguồn sau refresh.
- Giám sát thời gian tải dashboard khi số điểm lớn.
- Lưu phiên bản định nghĩa measure và lý do đổi biểu đồ.
- Thu phản hồi về khả năng đọc/ra quyết định; cải thiện từng lần.

## 16. Cách làm trên Excel, Power BI, Tableau và Looker

Mục đích không phải học tên nút bấm của một phiên bản phần mềm mà là đưa **cùng một thiết kế phân tích** vào từng nền tảng.

### 16.1. Excel

- Dùng **Excel Table/Power Query** để giữ kiểu dữ liệu, phạm vi và làm mới có thể lặp lại.
- Tạo **PivotTable** theo cửa hàng, tháng và các measure đã kiểm tra.
- Dựng bar/line từ kết quả tổng hợp; dựng histogram từ **danh sách số đơn của 16 cửa hàng–tháng**, không từ bốn tổng theo tháng.
- Scatter plot cần hai cột số x/y ở cùng grain, thêm cột nhãn cửa hàng–tháng để kiểm tra.
- Đặt tiêu đề/đơn vị và kiểm tra việc lưu mở ở các locale khác nhau có làm thay đổi định dạng ngày/tiền không.

### 16.2. Power BI

- Định nghĩa measure dùng chung cho **Tổng giá trị đơn**, **Số đơn**, **AOV** trong mô hình ngữ nghĩa.
- Dùng bảng ngày có vai trò và quan hệ đúng để vẽ xu hướng.
- Dùng bar/column cho so sánh, line cho thời gian, scatter cho hai biến số theo từng điểm **store-month**.
- Với histogram, có thể tạo **bins** hoặc bảng nhóm số phù hợp, kiểm soát số lượng quan sát.
- Cấu hình tooltip, thứ tự sắp xếp, tên hiển thị, định dạng, bộ lọc và cross-filter; kiểm thử xem lựa chọn một cửa hàng có ảnh hưởng các biểu đồ theo cách người dùng dự kiến không.

### 16.3. Tableau

- Dùng **dimension và measure** đúng vai trò, tránh công cụ tự SUM trường vốn là tỷ lệ/ID.
- Chọn mark type theo câu hỏi, tổ chức các trường theo cửa hàng/tháng.
- Histogram cần bins của đại lượng đang phân bố; scatter cần hai thước đo số trên cùng đơn vị quan sát.
- Khi tạo calculated field, kiểm tra cấp độ tính toán và bối cảnh bộ lọc để tổng không thay đổi bất ngờ.
- Dùng tooltip, nhãn và dashboard action khi việc lọc/drill-down thực sự hỗ trợ câu hỏi.

### 16.4. Looker

- Định nghĩa dimension/measure đã kiểm soát và truy vấn tại grain mong muốn.
- Xây biểu đồ dựa trên kết quả tổng hợp đúng, tránh JOIN làm nhân số liệu.
- Dùng thời gian với kỳ được chuẩn hóa và tên trường rõ.
- Cấu hình loại hình, định dạng, sắp xếp, tooltip và bộ lọc theo mục tiêu; kiểm tra kết quả khi người xem chọn kỳ/cửa hàng.
- Khi dùng phân tích tự phục vụ, cung cấp mô tả KPI và cảnh báo về các tổ hợp dimension–measure không có ý nghĩa.

**Nguyên tắc chung:** Cùng một bộ dữ liệu, công thức, bộ lọc và đơn vị cần cho **cùng tổng số** giữa Excel, Power BI, Tableau và Looker. Nếu số khác nhau, phải tìm khác biệt ở mô hình hoặc phép tính trước khi đánh giá hình thức biểu đồ.

## 17. Thiết kế một trang dashboard từ bộ dữ liệu ví dụ

Giả sử mục tiêu là giúp người quản lý biết **quy mô đang thay đổi ra sao và khu vực nào cần xem sâu**.

Có thể bố trí:

1. **KPI đầu trang:** 1.604 triệu VND giá trị đơn, 675 đơn, AOV ≈ 2,3763 triệu VND/đơn; ghi rõ kỳ **01–04/2026** và đơn vị.
2. **Biểu đồ đường:** Giá trị đơn theo tháng 315 → 368 → 435 → 486; hỗ trợ câu hỏi xu hướng.
3. **Biểu đồ thanh ngang:** Xếp hạng cửa hàng cả kỳ SG01 612, HN01 401, HN02 310, SG02 281; hỗ trợ so sánh.
4. **Biểu đồ cơ cấu theo miền:** Bắc 711, Nam 893; có thể thay bằng stacked column theo tháng nếu cần hiểu cơ cấu biến động.
5. **Khu vực phân tích sâu:** Histogram 16 giá trị số đơn/cửa hàng–tháng và scatter marketing–giá trị đơn, đặt ở tab phân tích thay vì bắt người xem đọc tất cả trên một trang tóm tắt.

Mỗi visual nên có **mục đích và tương tác rõ**. Ví dụ khi chọn HN01 trên thanh xếp hạng, biểu đồ đường có thể đổi thành xu hướng riêng HN01 **80 → 90 → 110 → 121** triệu VND. Nhưng KPI đầu trang phải cho thấy nó đang bị lọc hay vẫn là tổng toàn doanh nghiệp; nếu không người dùng dễ nhầm.

### 17.1. Câu chuyện phân tích có thể diễn đạt

Từ dữ liệu giả định, một nhận định **có cơ sở mô tả** là:

> Tổng giá trị đơn đủ điều kiện tăng từ 315 lên 486 triệu VND giữa tháng 1 và tháng 4/2026, tương đương khoảng 54,29%. SG01 có tổng giá trị lớn nhất toàn kỳ (612 triệu VND). Để tìm nguyên nhân, cần phân tích thêm cơ cấu đơn hàng, giá bán, số lượng, chiến dịch, mùa vụ và chất lượng dữ liệu; riêng biểu đồ marketing–giá trị không đủ chứng minh tác động.

Điều này khác với nhận định **không có cơ sở**: “Marketing tăng đã khiến doanh thu tăng 54,29%”. Dữ liệu ở ví dụ chỉ cho quan sát đồng biến, chưa có thiết kế xác định tác động nhân quả, và measure thậm chí không được định nghĩa là doanh thu kế toán.

## 18. Checklist nghiệm thu biểu đồ BI

### 18.1. Tính đúng dữ liệu

- [ ] Đã xác định grain của mỗi điểm/cột/đường.
- [ ] Tổng biểu đồ khớp số liệu nguồn theo đúng phạm vi và kỳ.
- [ ] Số tiền, đơn vị, loại tiền và tỷ lệ được tính đúng.
- [ ] JOIN không tạo trùng hoặc mất dòng ngoài quy tắc.
- [ ] Dữ liệu NULL, 0 và kỳ chưa chốt được phân biệt.
- [ ] Có thời điểm làm mới và người sở hữu KPI nếu báo cáo cần kiểm soát.

### 18.2. Lựa chọn hình thức

- [ ] Mục tiêu chính là so sánh, xu hướng, phân bố hoặc quan hệ đã rõ.
- [ ] Loại biểu đồ phù hợp biến trên trục và số nhóm.
- [ ] Trục thanh/cột bắt đầu từ 0 khi so độ dài tuyệt đối.
- [ ] Histogram có bin và đơn vị quan sát được chú giải.
- [ ] Scatter có x/y ở cùng grain, không suy nhân quả.
- [ ] Biểu đồ quá đông chuỗi được thay bằng lọc, small multiples hoặc heatmap khi phù hợp.
- [ ] Pie/donut, 3D, dual axis chỉ được dùng khi có lý do rõ, không vì trang trí.

### 18.3. Khả năng hiểu và sử dụng

- [ ] Tiêu đề nêu câu hỏi và measure, không mơ hồ.
- [ ] Đơn vị, mốc thời gian, kiểu lịch và bộ lọc rõ ràng.
- [ ] Màu có ý nghĩa, có nhãn thay thế để không phụ thuộc hoàn toàn vào màu.
- [ ] Chú giải nhóm UNKNOWN/Khác và top N nếu có.
- [ ] Người dùng hiểu khi một bộ lọc thay đổi KPI nào.
- [ ] Có đường xem bảng số để kiểm tra giá trị chính xác.

### 18.4. Kiểm tra dữ liệu ví dụ

~~~text
Dòng cửa hàng–tháng = 16
Số đơn toàn kỳ = 675
Giá trị đơn toàn kỳ = 1.604 triệu VND
Chi phí marketing toàn kỳ = 172 triệu VND
Tổng bốn tháng = 315 + 368 + 435 + 486 = 1.604
Tổng bốn cửa hàng = 401 + 310 + 612 + 281 = 1.604
Tổng hai miền = 711 + 893 = 1.604
Histogram 5 bins = 2 + 4 + 4 + 4 + 2 = 16 quan sát
~~~

Nếu một phép tổng không khớp, không nên giải quyết bằng cách thay nhãn hoặc ẩn một nhóm trong biểu đồ.

## 19. Bài tập thực hành

Dùng **16 dòng dữ liệu cửa hàng–tháng ở mục 4**, cùng quy ước đơn vị và thời gian. Tách bài tập khỏi phần tự đối chiếu; không tự tạo thêm cửa hàng hoặc đơn hàng.

### Bài 1 — Chọn biểu đồ

Chọn một loại biểu đồ chính và giải thích cho từng câu hỏi:

1. Cửa hàng nào có giá trị đơn lớn nhất toàn kỳ?
2. Tổng giá trị đơn thay đổi qua bốn tháng ra sao?
3. Số đơn mỗi cửa hàng–tháng tập trung trong những khoảng nào?
4. Marketing và giá trị đơn ở cấp cửa hàng–tháng có liên hệ quan sát được không?
5. Tỷ trọng miền Bắc/Miền Nam biến động theo từng tháng thế nào?

### Bài 2 — Đối soát tổng và tăng trưởng

1. Tính tổng giá trị đơn cả bốn tháng.
2. Tính giá trị tháng 04 và tháng 01, rồi tính mức tăng tuyệt đối và phần trăm.
3. Tính tổng miền Bắc và miền Nam cả kỳ.
4. Vì sao dùng tổng theo miền và tổng theo cửa hàng trong cùng một phép SUM có thể sai?

### Bài 3 — Phân bố

1. Liệt kê 16 giá trị số đơn cửa hàng–tháng theo thứ tự tăng.
2. Tính trung vị và bình quân.
3. Dùng bins 20–29, 30–39, 40–49, 50–59, 60–69. Mỗi bin có bao nhiêu quan sát?
4. Một người gọi histogram đó là “phân bố giá trị của 675 đơn hàng”. Câu này sai ở đâu?

### Bài 4 — So sánh tuyệt đối và tương đối

1. Cửa hàng nào có mức tăng tuyệt đối lớn nhất từ tháng 01 đến tháng 04?
2. Cửa hàng nào có tỷ lệ tăng trưởng cao nhất theo cùng hai mốc?
3. Vì sao hai câu trả lời có thể không giống nhau?
4. Đề xuất biểu đồ cho mỗi mục tiêu.

### Bài 5 — Quan hệ và suy luận

Một người nhìn scatter plot marketing–giá trị đơn và kết luận: “Cứ tăng 1 triệu VND marketing thì chắc chắn tăng một lượng giá trị đơn cố định”.

1. Điều gì trong dữ liệu chưa đủ để chứng minh câu đó?
2. Nêu ít nhất ba yếu tố có thể gây nhiễu.
3. Nếu muốn nghiên cứu tác động marketing, cần thêm cách kiểm chứng nào?
4. Vì sao không nên vẽ marketing toàn công ty theo tháng với từng giá trị của cửa hàng như thể chúng cùng grain?

### Bài 6 — Sửa dashboard sai

Một dashboard có bốn lỗi:

- Cột so tháng 03 và tháng 04 dùng trục y bắt đầu từ 430.
- Histogram dùng SUM(order_count) thay cho COUNT(*) theo bins của số đơn.
- Biểu đồ cơ cấu bỏ miền Nam để “đỡ rối” nhưng vẫn mang tiêu đề “Cơ cấu toàn công ty”.
- Biểu đồ đường theo tháng không ghi đơn vị và không cho biết thời điểm dữ liệu.

Nêu cách sửa từng lỗi và kiểm tra nào chứng minh kết quả đúng.

### Bài 7 — Lựa chọn cho đối tượng sử dụng

Cùng dữ liệu, hãy thiết kế **hai visual đầu tiên** cho:

1. **Giám đốc kinh doanh** cần biết quy mô và xu hướng.
2. **Chuyên viên phân tích** đang điều tra mối liên hệ marketing–giá trị đơn và khả năng ngoại lệ.

Giải thích vì sao thứ tự visual có thể khác dù nguồn dữ liệu không đổi.

### Gợi ý tự đối chiếu

**Bài 1:** (1) Thanh ngang giảm dần theo cửa hàng. (2) Đường theo tháng, có thể dùng cột nếu muốn nhấn mạnh tổng từng kỳ. (3) Histogram hoặc dot plot của 16 quan sát. (4) Scatter plot 16 điểm cùng grain. (5) Stacked column theo tháng, dùng 100% stacked khi chỉ hỏi tỷ trọng; có thể bổ sung tổng tuyệt đối.

**Bài 2:** (1) **1.604 triệu VND**; (2) tháng 01 = **315**, tháng 04 = **486**, tăng **171 triệu VND ≈ 54,29%**; (3) Bắc **711**, Nam **893 triệu VND**; (4) vì tổng miền đã bao gồm các cửa hàng, cộng cả tổng và chi tiết sẽ **đếm đôi**.

**Bài 3:** Dãy tăng: **20, 25, 30, 30, 35, 35, 40, 40, 40, 45, 50, 50, 55, 55, 60, 65**. Trung vị **40**, bình quân **675/16 = 42,1875**. Bins có tần suất **2, 4, 4, 4, 2**. Đối tượng của phân bố là **cửa hàng–tháng**, không phải từng đơn hàng; dữ liệu đã tổng hợp không cho biết phân bố giá trị từng đơn.

**Bài 4:** Tăng tuyệt đối: **SG01 +57 triệu VND** lớn nhất. Tăng tương đối: **SG02 (91−50)/50 = 82%** cao nhất. Mẫu số khác nhau nên xếp hạng khác; dùng thanh chênh lệch tuyệt đối và thanh phần trăm tăng hoặc dumbbell theo cùng mục tiêu.

**Bài 5:** Scatter cho tương quan/đồng biến mô tả, không bảo đảm tác động nhân quả. Yếu tố gây nhiễu: **quy mô cửa hàng, mùa vụ, khuyến mại, giá bán, phân khúc khách, nhu cầu địa phương**. Cần thiết kế thử nghiệm/nhóm đối chứng hoặc phân tích có kiểm soát phù hợp. Phải gắn x/y đúng cùng cửa hàng–tháng, không ghép biến tổng toàn công ty với biến chi tiết.

**Bài 6:** (1) Dùng trục cột bắt đầu từ 0 và nhãn giá trị; chênh tháng 04 so tháng 03 **51 triệu VND, khoảng 11,72%**. (2) Histogram phải đếm **16 quan sát cửa hàng–tháng** theo bins, không SUM số đơn như tần suất. (3) Giữ cả Bắc/Nam hoặc ghi rõ “chỉ miền Bắc”; tổng toàn kỳ phải khớp **1.604 triệu VND**. (4) Ghi **triệu VND**, kỳ tháng 01–04/2026 và thời điểm làm mới/chốt, kiểm tra tổng **315/368/435/486**.

**Bài 7:** Giám đốc: KPI toàn kỳ và **đường xu hướng** hoặc **thanh xếp hạng cửa hàng**; ưu tiên quy mô, điểm cần hành động. Chuyên viên phân tích: **scatter marketing–giá trị đơn** và **histogram/box plot** hoặc small multiples để tìm cụm, ngoại lệ và yếu tố nhiễu. Cả hai đều cần định nghĩa measure, grain và khả năng đối soát.

## Ghi nhớ để áp dụng

**So sánh** dùng thanh/cột hoặc dot plot để thấy mức cao thấp; **xu hướng** dùng đường theo thời gian; **phân bố** dùng histogram/box plot để xem tần suất và độ phân tán; **quan hệ** dùng scatter plot để quan sát hai biến trên cùng đơn vị quan sát. Không có biểu đồ “tốt nhất cho mọi dữ liệu”; có biểu đồ **phù hợp nhất với câu hỏi cần trả lời**.

Trước khi phát hành một biểu đồ BI, hãy tự hỏi: **“Biểu đồ đang trả lời câu hỏi gì? Mỗi điểm/cột là đơn vị nào? Thước đo, mẫu số và đơn vị có đúng không? Trục và màu có thể gây hiểu sai không? Người xem sẽ quyết định điều gì và dữ liệu có đủ để hỗ trợ kết luận đó không?”** Nếu các câu hỏi này được giải quyết, trực quan hóa mới thực sự phục vụ quyết định kinh doanh.
