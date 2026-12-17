# Sử dụng biểu đồ cột, đường, vùng và biểu đồ kết hợp đúng ngữ cảnh

> **Chương:** Trực quan hóa  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn đúng giữa **biểu đồ cột/thanh**, **đường**, **vùng** và **biểu đồ kết hợp** dựa trên câu hỏi kinh doanh, không dựa vào sở thích hình thức.
- Phân biệt mục đích **so sánh danh mục**, **quan sát xu hướng**, **diễn tả cơ cấu thay đổi theo thời gian** và **đối chiếu hai phép đo**.
- Thiết lập thứ tự trục thời gian, trục số, thang đo, màu, nhãn, chú giải và vùng hiển thị mà không làm méo ý nghĩa số liệu.
- Chọn biểu đồ cột nhóm, cột chồng, cột chồng 100%, đường nhiều chuỗi, vùng thường/vùng chồng, cột–đường kết hợp trong đúng ngữ cảnh.
- Phát hiện lỗi **trục bị cắt**, **trục kép gây liên tưởng giả**, **cộng các tỷ lệ**, **điểm dữ liệu thiếu** hoặc **JOIN nhân bản số liệu** trước khi trực quan hóa.
- Dựng và kiểm tra một bộ ví dụ KPI thống nhất trên Excel, Power BI, Tableau hoặc Looker, kèm các tiêu chí nghiệm thu và bài tập thực hành.

## 2. Chọn biểu đồ từ câu hỏi kinh doanh

Trong BI, trực quan hóa không chỉ là “biến bảng thành hình”. Biểu đồ tốt phải giúp người xem trả lời một câu hỏi và ra quyết định nhanh hơn.

Xét bốn câu hỏi:

1. “**Cửa hàng nào** có doanh thu cao nhất trong tháng?” — cần **so sánh danh mục**.
2. “Doanh thu **thay đổi ra sao trong sáu tháng**?” — cần **xu hướng thời gian**.
3. “Tỷ trọng kênh Online so với Offline **thay đổi theo tháng như thế nào**?” — cần **cơ cấu theo thời gian**.
4. “Doanh thu thực tế **so với mục tiêu từng tháng** ra sao?” — cần **đối chiếu hai chuỗi**, có thể dùng cột nhóm hoặc cột–đường.

| Dạng câu hỏi | Biểu đồ nên cân nhắc | Khi nào không phù hợp |
|---|---|---|
| So sánh giá trị giữa các cửa hàng/sản phẩm | Cột đứng hoặc thanh ngang | Quá nhiều danh mục nhỏ khiến nhãn chồng chéo; dùng bảng hoặc lọc Top N |
| So sánh hai nhóm ở mỗi danh mục | Cột nhóm (clustered) | Có quá nhiều chuỗi làm cụm quá dày |
| Tổng và cấu phần trong mỗi danh mục | Cột chồng (stacked) | Người xem cần so chính xác cấu phần **không cùng đường gốc** |
| Tỷ trọng từng thành phần tại mỗi thời điểm | Cột chồng 100% | Cần nhìn **giá trị tuyệt đối** hoặc quy mô tổng |
| Xu hướng KPI theo ngày/tuần/tháng liên tục | Đường (line) | Trục X thực chất là nhóm không có thứ tự thời gian |
| Quy mô phát sinh tích lũy hoặc cơ cấu giá trị theo thời gian | Vùng/vùng chồng (area/stacked area) | Nhiều chuỗi chồng lấn, phần âm hoặc dữ liệu thiếu gây khó đọc |
| Actual so với Target cùng đơn vị theo tháng | Cột nhóm; hoặc cột Actual + đường Target | Không phân biệt được hai thang đo hoặc thiếu nhãn rõ |
| Doanh thu và tỷ suất lợi nhuận ở cùng kỳ | Hai biểu đồ liên kết hoặc kết hợp có cân nhắc trục phụ | Trục kép bị điều chỉnh khiến hai đường có vẻ liên hệ mạnh hơn thực tế |

**Không có một biểu đồ luôn tốt nhất cho mọi dữ liệu.** Một bảng số là lựa chọn tốt nếu người dùng cần đọc chính xác các giá trị nhỏ, hoặc phải kiểm tra nhiều trường. Mục tiêu của biểu đồ là biểu diễn đúng quan hệ, không nhất thiết là sử dụng tất cả dạng biểu đồ có sẵn.

### 2.1. Quy trình chọn nhanh

~~~mermaid
flowchart TD
    A[Câu hỏi kinh doanh] --> B{Muốn nhấn mạnh gì?}
    B --> C[So sánh danh mục]
    B --> D[Xu hướng qua thời gian]
    B --> E[Cơ cấu thay đổi theo thời gian]
    B --> F[Actual so với Target / hai KPI]
    C --> G[Cột hoặc thanh ngang]
    D --> H[Đường]
    E --> I[Vùng chồng hoặc cột chồng 100%]
    F --> J[Cột nhóm hoặc cột kết hợp đường]
    G --> K[Kiểm tra đơn vị, thứ tự, trục và dữ liệu]
    H --> K
    I --> K
    J --> K
    K --> L[Thử xem bằng bộ lọc thực và đối soát KPI]
~~~

Trước khi dựng bất kỳ hình nào, cần xác định **grain**: một dòng dữ liệu đại diện cho một giao dịch, một ngày–cửa hàng hay một tháng–khu vực? Biểu đồ không thể tự phát hiện rằng các dòng đã bị nhân đôi do nối bảng sai.

## 3. Bộ dữ liệu xuyên suốt: doanh thu sáu tháng

### 3.1. Phạm vi và định nghĩa

Một doanh nghiệp bán lẻ theo dõi **doanh thu thuần từ các đơn đã hoàn tất** trong sáu tháng **07–12/2026**. Dữ liệu dưới đây **hoàn toàn giả lập cho mục đích học tập**.

Quy ước:

- **Doanh thu thực tế (Actual Net Revenue):** tổng doanh thu thuần đơn hoàn tất, đúng kỳ theo ngày hoàn tất, sau giảm giá theo định nghĩa quản trị.
- **Mục tiêu (Target):** doanh thu thuần kế hoạch cùng kỳ, cùng phạm vi.
- **Lợi nhuận gộp (Gross Profit):** doanh thu thuần trừ giá vốn theo dữ liệu giả lập.
- **Biên lợi nhuận gộp (Gross Margin):** lợi nhuận gộp chia doanh thu thuần, tính bằng phần trăm.
- **Số đơn:** số mã đơn hoàn tất duy nhất; chỉ là chiều tham khảo để thấy KPI có **đơn vị khác** doanh thu.
- Kỳ tháng theo lịch dương, múi giờ **Asia/Ho_Chi_Minh**; trong ví dụ không có hoàn hàng, dữ liệu đến muộn hoặc cập nhật sau chốt.
- Tiền thể hiện bằng **triệu VND**, ngoại trừ số đơn và phần trăm.

| Tháng 2026 | Actual (triệu VND) | Target (triệu VND) | Số đơn | Gross profit (triệu VND) | Gross margin |
|---|---:|---:|---:|---:|---:|
| 07 | 800 | 820 | 1.000 | 240 | 30% |
| 08 | 900 | 880 | 1.100 | 288 | 32% |
| 09 | 950 | 950 | 1.150 | 294,5 | 31% |
| 10 | 1.050 | 1.000 | 1.220 | 346,5 | 33% |
| 11 | 990 | 1.100 | 1.170 | 287,1 | 29% |
| 12 | 1.200 | 1.150 | 1.350 | 408 | 34% |
| **Tổng sáu tháng** | **5.890** | **5.900** | **6.990** | **1.864,1** | **31,65% (tính lại)** |

Số tiền có thể cộng được **qua tháng** vì các kỳ không chồng lấn. **Gross margin của cả kỳ** phải tính lại theo tổng, không cộng hoặc lấy trung bình đơn giản sáu tỷ lệ:

- Gross margin kỳ = `1.864,1 / 5.890 × 100 ≈ 31,65%`.
- Trung bình không trọng số sáu tỷ lệ = `(30 + 32 + 31 + 33 + 29 + 34)/6 = 31,50%`; đó là chỉ số **khác**, không phải biên lợi nhuận gộp tổng kỳ.

### 3.2. Những chỉ số dẫn xuất cần giữ nhất quán

| Tháng | Chênh lệch Actual − Target (triệu VND) | Mức đạt mục tiêu | MoM của Actual |
|---|---:|---:|---:|
| 07 | −20 | 97,56% | Không có tháng trước trong tập |
| 08 | +20 | 102,27% | +12,50% |
| 09 | 0 | 100,00% | +5,56% |
| 10 | +50 | 105,00% | +10,53% |
| 11 | −110 | 90,00% | −5,71% |
| 12 | +50 | 104,35% | +21,21% |
| **Toàn kỳ** | **−10** | **99,83%** | **Không cộng các MoM** |

Công thức:

- **Variance** = `Actual − Target`.
- **Attainment** = `Actual / Target`, khi Target khác 0.
- **MoM** = `(Actual tháng này − Actual tháng trước) / Actual tháng trước`, nếu tháng trước có đủ dữ liệu và khác 0.

**Đối soát:** tổng Actual `5.890`, tổng Target `5.900`, sai lệch `−10` triệu VND. Mức đạt mục tiêu của cả kỳ `5.890/5.900 ≈ 99,83%`, **không lấy trung bình sáu tỷ lệ đạt mục tiêu**.

Các con số này là kết quả chuẩn để kiểm tra biểu đồ: nếu một hình cho tổng Actual khác **5.890** hoặc đảo thứ tự tháng, cần kiểm lại bước chuẩn hóa trước khi đổi kiểu chart.

## 4. Biểu đồ cột/thanh: so sánh giữa các danh mục

### 4.1. Khi nào dùng biểu đồ cột?

Biểu đồ cột (column chart) phù hợp khi người dùng muốn **so độ lớn** giữa một số danh mục hoặc kỳ rời rạc; biểu đồ thanh ngang (bar chart) hữu ích khi tên danh mục dài.

Ví dụ:

- So Actual doanh thu của sáu tháng: mỗi tháng một cột, trục Y bằng **triệu VND**.
- So doanh thu giữa các cửa hàng trong một tháng: tên cửa hàng trên trục danh mục hoặc thanh ngang.
- So Actual và Target của từng tháng: hai cột song song mỗi tháng.

Nếu câu hỏi là “tháng nào vượt mục tiêu?” thì cột nhóm Actual–Target hoặc cột chênh lệch so với mốc **0** có thể cho câu trả lời nhanh hơn một cột đơn thuần.

### 4.2. Cột đơn (single series)

Đặc tả biểu đồ Actual sáu tháng:

- **Trục X:** tháng 07, 08, 09, 10, 11, 12 theo thứ tự thời gian.
- **Trục Y:** Actual Net Revenue, **triệu VND**, bắt đầu từ 0.
- **Giá trị:** 800, 900, 950, 1.050, 990, 1.200.
- **Điểm nhấn:** tháng 12 cao nhất, tháng 07 thấp nhất; tháng 11 giảm so với tháng 10.
- **Tiêu đề tốt:** “Doanh thu thuần theo tháng, 07–12/2026 (triệu VND)”.

**Vì sao nên bắt đầu trục số từ 0 với cột?** Người xem đánh giá chiều cao cột bằng diện tích/độ dài. Nếu trục Y bắt đầu tại 900, cột 1.200 có vẻ lớn hơn cột 950 rất nhiều, làm méo tỷ lệ trực quan. Khi cần nhìn chênh lệch nhỏ chính xác, dùng biểu đồ chênh lệch có đường cơ sở 0 hoặc bảng số, thay vì cắt trục cột mà không giải thích.

### 4.3. Cột nhóm (clustered column)

Với Actual và Target cùng **triệu VND**, dùng **hai cột đứng cạnh nhau** cho mỗi tháng. Người xem so trực tiếp Actual–Target tại tháng 11:

- Actual `990` triệu VND.
- Target `1.100` triệu VND.
- Thiếu `110` triệu VND.

Cột nhóm phù hợp khi **chỉ có vài chuỗi**. Nếu mỗi tháng có 12 cửa hàng × 3 bộ chỉ số, cụm cột sẽ quá dày. Khi đó tách biểu đồ, chọn Top N hoặc dùng bảng/heatmap là lựa chọn tốt hơn.

### 4.4. Cột chồng (stacked column)

Cột chồng phù hợp để thể hiện **tổng và phần đóng góp**. Ví dụ doanh thu mỗi tháng chia thành kênh Online và Offline, với điều kiện:

1. Các kênh **loại trừ nhau**: một giao dịch được gán đúng một kênh cho mục tiêu tổng hợp.
2. Hai thành phần dùng **cùng đơn vị tiền**.
3. Tổng các phần bằng **tổng doanh thu của tháng** sau đối soát.

Nếu một đơn được tính đầy đủ cho cả hai kênh, cột chồng sẽ tăng doanh thu giả. Lúc đó cần xử lý quy tắc phân loại hoặc phân bổ trước khi vẽ.

Cột chồng tốt khi muốn xem **quy mô tổng và đóng góp tương đối của vài thành phần**. Nó không tốt để so chính xác chiều cao của các phần ở giữa vì các phần **không có chung đường gốc**.

### 4.5. Cột chồng 100%

Mỗi cột được chuẩn hóa thành **100%**, thể hiện **cơ cấu**, không thể hiện quy mô tuyệt đối. Nếu hai tháng có tổng doanh thu lần lượt 300 và 600 triệu VND nhưng cùng tỷ trọng Online 40%, hai cột 100% trông **cao bằng nhau**.

- Dùng khi câu hỏi là “tỷ trọng Online thay đổi thế nào?”.
- Không dùng một mình khi câu hỏi là “tháng nào tạo nhiều doanh thu hơn?”.
- Ghi rõ mẫu số của tỷ trọng: `Doanh thu Online / Tổng doanh thu đủ điều kiện của tháng`.

### 4.6. Chọn thứ tự danh mục

Với **thời gian**, luôn sắp **theo ngày thực**; không sắp tháng từ doanh thu cao đến thấp nếu muốn phân tích xu hướng. Với **cửa hàng/sản phẩm**, có thể xếp giảm dần để làm nổi bật thứ hạng; ghi rõ nguyên tắc xếp.

Không chọn sắp theo tên chuỗi “Tháng 1, Tháng 10, Tháng 2…” vì thứ tự ký tự không phải thứ tự thời gian. Dùng cột ngày/tháng hoặc khóa sắp xếp số riêng.

## 5. Biểu đồ đường: nhận diện xu hướng và biến động

### 5.1. Khi nào nên nối các điểm thành đường?

Biểu đồ đường phù hợp với **dữ liệu có trật tự liên tục theo thời gian**, đặc biệt khi muốn nhận diện:

- Xu hướng tăng/giảm qua nhiều mốc.
- Mức dao động, bước ngoặt hoặc điểm bất thường.
- Sự khác biệt giữa các chuỗi có cùng đơn vị (Actual so với Target).
- Chỉ số tỷ lệ theo thời gian như conversion rate hoặc gross margin.

Biểu đồ đường phát huy giá trị khi **trục X thực sự có ý nghĩa thứ tự và khoảng cách thời gian**. Không nên nối các nhóm “Miền Bắc, Miền Trung, Miền Nam” bằng đường vì đường ngầm gợi rằng có một trục liên tục từ Bắc đến Nam phục vụ so sánh KPI.

### 5.2. Ví dụ đường doanh thu Actual

Dùng điểm cho các tháng `(07,800)`, `(08,900)`, `(09,950)`, `(10,1050)`, `(11,990)`, `(12,1200)`.

Thông điệp có thể rút ra:

- Actual tăng từ **800** lên **1.050** triệu VND trong tháng 07–10.
- Tháng 11 giảm từ **1.050 xuống 990**, tức **−5,71% MoM**.
- Tháng 12 tăng lên **1.200**, tức **+21,21% MoM** so với tháng 11.

Tuy nhiên, **sáu điểm dữ liệu không đủ để khẳng định xu hướng dài hạn hoặc yếu tố mùa vụ**. Không vẽ một đường kéo dài sang tháng 01/2027 như thể đã có dự báo nếu chưa có mô hình dự báo và ghi chú riêng.

### 5.3. Trục thời gian và điểm thiếu

Hai cách hiển thị trục X cần phân biệt:

- **Category axis:** mỗi nhãn tháng cách đều nhau, phù hợp khi tất cả tháng có dữ liệu liên tục và khoảng thời gian bằng nhau.
- **Continuous date axis:** dựa vào trục ngày thực, quan trọng khi dữ liệu có khoảng trống ngày/tuần hoặc các mốc không đều.

Nếu tháng 11 **thiếu dữ liệu**, không được tự thay bằng **0** rồi nối đường từ tháng 10 xuống 0 và lên tháng 12. “Không có số liệu” khác “doanh thu bằng 0”. Cách biểu diễn có thể là **ngắt đường, chấm đánh dấu thiếu dữ liệu hoặc cảnh báo trạng thái**; chỉ nội suy khi phương pháp được chấp thuận và có nhãn “ước tính”.

### 5.4. Trục Y của biểu đồ đường

Với biểu đồ đường, trục Y **không nhất thiết luôn bắt đầu từ 0**, bởi người xem thường đánh giá **vị trí điểm và mức biến động**, không phải chiều cao cột. Tuy nhiên:

- Phải hiển thị rõ giới hạn trục, đơn vị và bối cảnh.
- Nếu muốn so **mức độ tuyệt đối** của hai doanh thu, trục 0 có thể giúp tránh phóng đại.
- Nếu muốn xem dao động rất nhỏ của tỷ lệ, có thể thu hẹp trục, nhưng phải giải thích phạm vi và không cắt làm méo kết luận.
- Hai chuỗi so trực tiếp nên dùng cùng trục và cùng đơn vị khi có thể.

Biểu đồ tỷ lệ như Gross Margin 29–34% có thể đặt giới hạn khoảng 25–35% để thấy biến động, **nếu nhãn giới hạn và đơn vị % hiển thị rõ**; không dùng thiết kế này để khiến biến động 1 điểm phần trăm có vẻ như thay đổi gấp đôi.

### 5.5. Đường trung bình trượt (moving average)

Một đường trung bình trượt ba tháng có thể giúp giảm nhiễu:

- Trung bình tháng 07–09: `(800 + 900 + 950) / 3 = 883,33` triệu VND.
- Trung bình tháng 10–12: `(1050 + 990 + 1200) / 3 = 1080` triệu VND.

**Không nối đường “trung bình trượt ba tháng” ngay từ tháng 07** với kết quả tính từ một hoặc hai tháng, trừ khi đã công bố rõ đó là cửa sổ chưa đủ dữ liệu. Có thể bắt đầu đường từ tháng 09 khi đủ ba điểm.

Trung bình trượt là **công cụ mô tả xu hướng đã quan sát**, không tự động là dự báo. Khi dữ liệu đến muộn hoặc kỳ chưa khóa, các giá trị trung bình trượt của kỳ liên quan có thể thay đổi.

## 6. Biểu đồ vùng: nhấn mạnh quy mô và cơ cấu qua thời gian

### 6.1. Vùng thường (area chart)

Biểu đồ vùng là một biểu đồ đường được **tô phần giữa đường và đường cơ sở**, thường là 0. Nó nhấn mạnh **quy mô/khối lượng theo thời gian**, nhưng cũng khiến người xem cảm nhận qua diện tích.

Dùng khi:

- Cần nhấn mạnh mức tăng của một chỉ số không âm, chẳng hạn số đơn hoặc doanh thu theo tháng.
- Trục thời gian đủ đều và có thứ tự.
- Vùng tô không che những điểm dữ liệu quan trọng.

Không ưu tiên biểu đồ vùng khi mục tiêu chính là **nhìn dao động nhỏ**: diện tích có thể khiến xu hướng lớn lấn át biến động; đường đơn thuần sẽ rõ hơn.

### 6.2. Vùng chồng (stacked area)

Vùng chồng thể hiện **tổng và cấu phần biến thiên theo thời gian**. Ví dụ Online và Offline đóng góp vào tổng doanh thu mỗi tháng:

- Đường biên trên cùng biểu diễn **tổng doanh thu** của các cấu phần.
- Độ dày mỗi dải biểu diễn **giá trị của cấu phần** theo thời điểm.
- Các cấu phần phải **không bị tính trùng** và cùng đơn vị.

**Cảnh báo:** chỉ dải đáy có đường cơ sở ổn định. So chính xác dải ở giữa hoặc trên cùng rất khó, đặc biệt khi có nhiều kênh. Nếu mục tiêu là so “Online tăng 30 triệu hay 40 triệu?”, dùng **hai đường** hoặc **cột nhóm** để so rõ hơn.

### 6.3. Vùng chồng 100%

Mỗi thời điểm tổng chiều cao bằng 100%. Dùng để thấy **tỷ trọng thành phần thay đổi theo thời gian**, ví dụ tỷ trọng Online của doanh thu.

Nếu doanh thu tăng mạnh nhưng tỷ trọng Online giữ nguyên, vùng chồng 100% sẽ không cho thấy quy mô đã tăng. Có thể đặt bên cạnh biểu đồ đường **tổng doanh thu** để người xem nắm cả hai góc nhìn.

### 6.4. Các điều kiện trước khi dùng vùng

- Thứ tự nhóm/dải **ổn định** giữa các tháng, tránh đổi vị trí chỉ vì thứ hạng thay đổi.
- Màu **nhất quán** cho Online và Offline qua các chart.
- Nếu có giá trị âm hoặc điều chỉnh hoàn tiền, cần hiểu cách công cụ xếp vùng âm/dương; có thể dùng biểu đồ chênh lệch cột quanh 0 thay thế.
- Dữ liệu thiếu không được tự biến thành 0; xử lý trạng thái nguồn thiếu trước khi vẽ.
- Chỉ dùng đường cơ sở rõ ràng; vùng tô tạo cảm giác quy mô nên tránh trục cắt tùy tiện.

## 7. Biểu đồ kết hợp: cột và đường trên cùng vùng vẽ

### 7.1. Khi nào biểu đồ kết hợp có lợi?

**Combo chart** thường dùng cột để thể hiện **quy mô từng kỳ** và đường để biểu diễn **mốc chuẩn hoặc xu hướng liên quan**. Nó phù hợp khi hai chuỗi có sự liên hệ nghiệp vụ đủ rõ và người dùng cần so chúng **trong cùng ngữ cảnh trục X**.

Trong dữ liệu mục 3:

- **Cột:** Actual Net Revenue, triệu VND.
- **Đường:** Target Net Revenue, triệu VND.
- **Trục X:** tháng 07–12/2026.
- **Trục Y:** một trục chung, triệu VND.

Tại tháng 11, cột Actual 990 thấp hơn đường Target 1.100; chênh lệch −110 triệu VND. Việc dùng **cùng một đơn vị và cùng một trục Y** khiến so sánh có ý nghĩa.

### 7.2. Combo hai đơn vị và trục phụ (dual axis)

Một yêu cầu khác là “trên cùng hình, hãy cho thấy **doanh thu triệu VND** và **gross margin %**”. Đây là hai thang đo khác đơn vị. Một số công cụ cho phép cột doanh thu theo trục trái và đường margin theo trục phải.

**Rủi ro:** người thiết kế có thể thay đổi phạm vi trục phụ đến mức đường margin trông như đi sát, cắt hoặc song hành với cột doanh thu, tạo cảm giác tương quan mạnh nhưng không có bằng chứng. Sự giao nhau của hai đường/cột ở hai thang đo khác nhau **không có ý nghĩa số học tự thân**.

Ưu tiên:

1. **Hai biểu đồ nhỏ có chung trục X**, một cho Net Revenue và một cho Gross Margin.
2. Hoặc một **combo có trục phụ được ghi rõ**, màu trục gắn với chuỗi, đơn vị và khoảng giá trị minh bạch, nếu người dùng thật sự cần một hình.

Không dùng **hai trục** chỉ để làm đường và cột “trông cân đối”. Nếu hai chỉ số cùng đơn vị, hãy dùng một trục; nếu khác đơn vị, đánh giá xem đặt chung có thực sự giúp quyết định không.

### 7.3. Không nhầm cùng kỳ với quan hệ nhân quả

Doanh thu và tỷ suất lợi nhuận cùng tăng trong một số tháng **không chứng minh** doanh thu tăng là nguyên nhân làm margin tăng. Các yếu tố như cơ cấu sản phẩm, giá vốn, khuyến mại và thay đổi mùa vụ có thể cùng ảnh hưởng.

Biểu đồ kết hợp giúp **quan sát hai chuỗi**, không tự động chứng minh quan hệ nhân quả hoặc dự báo.

### 7.4. Khi nào dùng cột nhóm thay vì combo?

Nếu Actual và Target là hai phép đo cùng đơn vị và có **ít tháng**, cột nhóm có thể giúp so từng tháng bằng chiều cao trực tiếp. Nếu muốn nhấn mạnh **đường mục tiêu liên tục** xuyên thời gian, combo cột Actual + đường Target hữu ích hơn.

Hãy thử cả hai trên dữ liệu thật và hỏi người dùng: “Bạn nhìn ra tháng 11 hụt 110 triệu VND nhanh hơn ở hình nào?”. Chọn hình dựa vào khả năng đọc số liệu, không chỉ tính thẩm mỹ.

## 8. Những lỗi trực quan hóa có thể dẫn tới quyết định sai

| Lỗi | Vì sao nguy hiểm? | Cách sửa |
|---|---|---|
| **Trục cột bắt đầu từ 900 thay vì 0** | Phóng đại chênh lệch độ cao giữa cột 990 và 1.200 | Cho trục cột bắt đầu 0; nếu cần xem chênh nhỏ, dùng delta chart |
| **Tháng sắp theo giá trị thay vì thời gian** | Phá hỏng xu hướng trên line/area | Sắp bằng month_start/date_key |
| **Vẽ số đơn và doanh thu trên cùng một trục** | Đơn và triệu VND có đơn vị khác, đường không thể so trực tiếp | Tách biểu đồ hoặc dùng trục phụ có giải thích đặc biệt |
| **Cột chồng 100% nhưng kết luận quy mô tăng** | Mọi cột cao bằng 100% nên mất thông tin tổng | Dùng cột chồng giá trị hoặc thêm chart tổng doanh thu |
| **Vùng chồng có mã kênh trùng** | Tổng vùng bị nhân khi một giao dịch thuộc nhiều kênh | Chuẩn hóa kênh hoặc áp dụng quy tắc phân bổ |
| **Đường nối qua tháng thiếu dữ liệu như bình thường** | Người xem tưởng số đã được quan sát liên tục | Đánh dấu thiếu, ngắt đường hoặc chú thích ước tính |
| **Dùng trục phụ để làm hai chuỗi cùng hướng** | Gợi ý tương quan giả do scale tùy chọn | Tách hai chart, ghi rõ trục và khoảng |
| **Trung bình các tỷ lệ tháng** | Margin tổng kỳ sai vì mẫu số khác nhau | Tính tổng lợi nhuận / tổng doanh thu |
| **JOIN nhân dòng trước khi tổng hợp** | Biểu đồ thể hiện sai tổng mặc dù trông đẹp | Kiểm tra grain, cardinality, đối soát trước/sau JOIN |
| **Dùng màu đỏ–xanh làm thông tin duy nhất** | Người xem gặp khó khăn phân biệt màu | Dùng nhãn, ký hiệu, đường mẫu và tương phản đủ |
| **Nhồi 20 chuỗi trên một biểu đồ** | Người dùng không tìm được thông điệp | Lọc, chia nhóm, small multiples hoặc bảng |
| **Không ghi đơn vị, thời điểm cập nhật** | Nhầm triệu VND và nghìn VND, số tạm tính và số chốt | Tiêu đề, nhãn trục, trạng thái và as-of rõ ràng |

### 8.1. Quy tắc thị giác dễ kiểm tra

- **Độ dài cột thể hiện độ lớn:** cột bắt đầu tại 0; ưu tiên thanh ngang cho tên danh mục dài.
- **Vị trí điểm thể hiện xu hướng:** đường có trục thời gian đúng, chấm/mốc rõ khi số điểm ít.
- **Diện tích thể hiện lượng:** vùng phải có đường cơ sở và cấu phần hợp lý.
- **Màu mang ý nghĩa ổn định:** một màu cho Actual, màu khác cho Target; dùng màu cảnh báo chỉ khi thật sự cần.
- **Ghi nhãn đủ nhưng không quá dày:** đặt nhãn trực tiếp cho điểm cuối hoặc trường hợp ngoại lệ; dùng tooltip cho phần chi tiết.
- **Phải đọc được khi không có màu:** có tiêu đề mô tả, đơn vị, chú giải, bảng thay thế khi cần xuất/in.

## 9. Từ dữ liệu nguồn tới biểu đồ đúng: các bước triển khai

### 9.1. Kiểm tra hợp đồng KPI và grain

Trước khi dùng dữ liệu trong Power BI, Excel, Tableau hoặc Looker, hãy xác nhận:

1. Một dòng nguồn là **dòng đơn**, **đơn**, hay **tổng theo tháng**?
2. Có bản ghi **đến muộn, cập nhật, xóa** hoặc trạng thái PENDING/COMPLETED?
3. Trục tháng tính theo ngày tạo hay **ngày hoàn tất**? Múi giờ nào?
4. Actual và Target có **cùng phạm vi cửa hàng/sản phẩm/kênh và cùng đơn vị** không?
5. Có khoản hoàn/giảm giá bị cộng hai lần khi JOIN?
6. Tỷ lệ có tử số/mẫu số phù hợp từng kỳ và từng bộ lọc không?
7. Quyền truy cập khiến người dùng chỉ thấy một vùng trong khi Target vẫn là toàn công ty hay không?

Một hình đúng sau khi lọc vùng phải so Actual của **vùng đó** với Target của **cùng vùng**, trừ khi chủ KPI quy định rõ so với chỉ tiêu toàn công ty. Sai lệch do phạm vi không khớp là lỗi ngữ nghĩa chứ không phải lỗi “chọn sai màu”.

### 9.2. Chuẩn hóa dữ liệu theo tháng

Một bảng phục vụ biểu đồ có thể có cấu trúc:

| Trường | Kiểu đề xuất | Ý nghĩa |
|---|---|---|
| `month_start` | DATE | Ngày đầu tháng để sắp đúng thời gian |
| `region_key` | TEXT hoặc khóa dimension | Vùng/cửa hàng phân quyền và lọc |
| `actual_net_revenue_m_vnd` | NUMERIC | Actual triệu VND |
| `target_net_revenue_m_vnd` | NUMERIC | Target triệu VND, đúng cùng kỳ/phạm vi |
| `gross_profit_m_vnd` | NUMERIC | Lợi nhuận gộp để tính margin |
| `completed_order_count` | INTEGER | Số đơn duy nhất đúng grain |
| `report_as_of` | timestamp | Mốc dữ liệu đã được báo cáo |
| `period_status` | TEXT | Tạm tính/đã khóa, nếu có |

Nếu bảng đã có grain **một tháng × một vùng**, phép JOIN vào danh mục vùng phải có mỗi khóa đúng một bản hiệu lực; nếu không, các KPI bị nhân. Các tỷ lệ như margin nên tính **từ các số gốc**, không chỉ lưu mỗi phần trăm đã được làm tròn.

### 9.3. SQL tạo dữ liệu kiểm thử và chỉ số hiển thị

Truy vấn **PostgreSQL** sau tự chứa dữ liệu sáu tháng ở mục 3 và tính chênh lệch, attainment, MoM cùng biên lợi nhuận:

~~~sql
WITH monthly (
    month_start,
    actual_m_vnd,
    target_m_vnd,
    gross_profit_m_vnd
) AS (
    VALUES
        (DATE '2026-07-01',  800::numeric,  820::numeric, 240::numeric),
        (DATE '2026-08-01',  900::numeric,  880::numeric, 288::numeric),
        (DATE '2026-09-01',  950::numeric,  950::numeric, 294.5::numeric),
        (DATE '2026-10-01', 1050::numeric, 1000::numeric, 346.5::numeric),
        (DATE '2026-11-01',  990::numeric, 1100::numeric, 287.1::numeric),
        (DATE '2026-12-01', 1200::numeric, 1150::numeric, 408::numeric)
),
with_prev AS (
    SELECT
        *,
        LAG(actual_m_vnd) OVER (
            ORDER BY month_start
        ) AS previous_actual,
        AVG(actual_m_vnd) OVER (
            ORDER BY month_start
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS avg_up_to_3_months
    FROM monthly
)
SELECT
    TO_CHAR(month_start, 'YYYY-MM') AS month_label,
    actual_m_vnd,
    target_m_vnd,
    actual_m_vnd - target_m_vnd AS variance_m_vnd,
    ROUND(
        100.0 * actual_m_vnd / NULLIF(target_m_vnd, 0),
        2
    ) AS attainment_pct,
    ROUND(
        100.0 * (actual_m_vnd - previous_actual)
        / NULLIF(previous_actual, 0), 2
    ) AS mom_pct,
    ROUND(
        100.0 * gross_profit_m_vnd
        / NULLIF(actual_m_vnd, 0), 2
    ) AS gross_margin_pct,
    ROUND(avg_up_to_3_months, 2) AS avg_up_to_3_months
FROM with_prev
ORDER BY month_start;
~~~

**Lưu ý:** `avg_up_to_3_months` ở tháng 07 và 08 là **trung bình của 1 hoặc 2 tháng sẵn có**, chưa phải cửa sổ ba tháng đầy đủ. Nếu dùng đường mang tên **“Trung bình trượt 3 tháng”**, hãy chỉ hiển thị từ tháng 09 hoặc gắn nhãn rõ cho cửa sổ chưa đủ. Không nhầm số trung bình trượt với forecast.

Các giá trị SQL mong đợi gồm:

- Tháng 11: variance **−110**, attainment **90%**, MoM **−5,71%**, margin **29%**.
- Tháng 12: variance **+50**, attainment **104,35%**, MoM **+21,21%**, margin **34%**.
- Trung bình trượt ba tháng tại tháng 12: **1.080 triệu VND**.

### 9.4. Các kiểm tra đối soát trước khi phát hành

| Kiểm tra | Kết quả mong đợi với ví dụ | Nếu sai, cần xem |
|---|---|---|
| Số kỳ tháng | **6 tháng riêng biệt** | Nhóm ngày theo chuỗi, thiếu kỳ, nhân dòng |
| Tổng Actual | **5.890 triệu VND** | Dữ liệu nguồn, JOIN, filter và trạng thái đơn |
| Tổng Target | **5.900 triệu VND** | Kế hoạch khác phạm vi/kỳ, nhân bản Target |
| Chênh Actual − Target | **−10 triệu VND** | Công thức hoặc phép cộng sai |
| Attainment toàn kỳ | **99,83%** | Trung bình sai tỷ lệ tháng |
| Gross profit toàn kỳ | **1.864,1 triệu VND** | Sai grain giá vốn, đơn vị hoặc cập nhật |
| Gross margin toàn kỳ | **31,65%** | Không tính lại từ tổng numerator/denominator |
| Thứ tự kỳ | **07 → 08 → 09 → 10 → 11 → 12** | Sort text hoặc xếp theo KPI |
| Tháng 07 MoM | **Không xác định trong tập** | Tự thay tháng trước bằng 0 |
| Trạng thái kỳ | Có nhãn nếu đang tạm tính | Trộn số chưa đủ và số đã khóa |

## 10. Tổ chức biểu đồ trong Excel, Power BI, Tableau và Looker

### 10.1. Excel

- Dùng bảng dữ liệu tháng có cột `month_start` là **ngày thật**, không chỉ tên tháng dạng chuỗi.
- Tạo **Clustered Column** cho Actual–Target; trục Y từ 0.
- Dùng **Line** cho Actual theo tháng và có thể thêm Target cùng đơn vị.
- Dùng **Stacked Area/100% Stacked Area** chỉ khi có cấu phần loại trừ nhau và kiểm tra tổng/tỷ trọng.
- Dùng **Combo** cột Actual + đường Target trên **trục chính cùng đơn vị**.
- Kiểm tra kỹ trục phụ khi đổi loại biểu đồ; Excel có thể cho phép bật secondary axis nhưng không có nghĩa nó cần thiết.
- Nếu dùng PivotTable/PivotChart, kiểm tra thao tác SUM, DISTINCTCOUNT trong Data Model và lịch refresh; một PivotTable cộng số đơn theo sản phẩm có thể đếm trùng đơn.

### 10.2. Power BI

- Dùng **Clustered column chart** để so Actual–Target hoặc cửa hàng.
- Dùng **Line chart** cho xu hướng, với date table để sort đúng thời gian.
- Dùng **Stacked area chart** khi cần xem các phần đóng góp qua các tháng.
- Dùng **Line and clustered column chart** cho cột Actual và đường Target; ưu tiên thang đo chung khi đơn vị trùng.
- Tạo các measure riêng cho Actual, Target, Variance, Attainment; **Attainment = DIVIDE([Actual], [Target])** để tránh chia cho 0.
- Nếu dùng line margin % với cột Actual, kiểm tra trục phụ, định dạng phần trăm và tooltip; khi khó đọc nên chuyển sang hai hình có chung trục thời gian.
- Kiểm tra bộ lọc khu vực, quyền RLS và điều kiện thời gian: Actual lọc vùng mà Target không lọc tương ứng sẽ làm câu chuyện sai.

### 10.3. Tableau

- Dùng bar/column để xếp hạng danh mục; line khi trường ngày là time dimension phù hợp.
- Dùng area hoặc stacked area khi cấu phần có ý nghĩa và đã đối soát.
- Có thể kết hợp cột và đường bằng **dual axis**, nhưng phải kiểm tra hai thang đo, nhãn trục và các dấu hiệu nhận thức sai.
- Nếu dùng hai measure cùng đơn vị, cần xem việc đồng bộ trục và cách hiển thị để không vô tình gán hai scale khác nhau.
- Quan hệ logic và join vật lý có thể cho kết quả khác khi dữ liệu khác grain; kiểm tra tổng doanh thu trước khi kết luận trực quan sai do loại chart.

### 10.4. Looker và Looker Studio

- Trong **Looker**, định nghĩa phép đo (measure) và chiều thời gian nhất quán trong mô hình/Explore, sau đó chọn kiểu visualization cột, đường, vùng hoặc kết hợp tùy khả năng môi trường.
- Với phân tích Actual–Target, đảm bảo model đã ghép kế hoạch cùng grain/kỳ và không nhân doanh thu do JOIN.
- Cấu hình màu, trục, series, đường mục tiêu và tooltip; kiểm tra cảnh báo nếu phép đo có đơn vị khác và cần trục phụ.
- **Looker và Looker Studio là hai sản phẩm khác nhau**. Nếu đang dùng Looker Studio, cần xác định nguồn metric dùng chung được quản trị ở đâu; không mặc định mô hình LookML từ Looker được sử dụng y nguyên.

### 10.5. Nguyên tắc không phụ thuộc công cụ

Các chức năng cụ thể có thể thay đổi theo phiên bản phần mềm. Nhưng kiểm soát cốt lõi không đổi: **đúng định nghĩa KPI, đúng grain, đúng trục/đơn vị, đúng phạm vi lọc, đúng thời gian và số liệu đối soát được**.

Không phải người dùng nào cũng nhìn dashboard trên màn hình lớn. Kiểm tra bản xem di động, bản in PDF, tương phản nhãn, legend và tooltip hoặc bảng dữ liệu thay thế để tránh biểu đồ mất thông tin trong các bối cảnh sử dụng khác nhau.

## 11. Thiết kế một trang dashboard có câu chuyện rõ

Một dashboard doanh thu sáu tháng có thể được bố trí:

~~~text
+--------------------------------------------------------------------+
| DOANH THU THUẦN | 07–12/2026 | Triệu VND | As-of: ... | Trạng thái |
+--------------------------------------------------------------------+
| Actual 5.890 | Target 5.900 | Variance -10 | Attainment 99,83%     |
+-----------------------------------+--------------------------------+
| Combo: Cột Actual / đường Target  | Line: Gross Margin (%)          |
| Trục tháng 07 → 12                | Trục tháng 07 → 12             |
| Cùng đơn vị triệu VND             | Trục riêng, không chồng scale  |
+-----------------------------------+--------------------------------+
| Bảng sai lệch từng tháng          | Ghi chú tháng 11 thiếu 110     |
+-----------------------------------+--------------------------------+
| Phạm vi, định nghĩa, cập nhật và nguồn số liệu                       |
+--------------------------------------------------------------------+
~~~

Cách bố trí này đặt **mục tiêu doanh thu** và **biên lợi nhuận** trong hai hình cùng kỳ nhưng khác trục giá trị, tránh việc trục kép tạo ấn tượng giả. Nếu người dùng thật sự cần một combo doanh thu–margin, có thể làm thêm dưới dạng phân tích chuyên sâu có nhãn trục cẩn thận.

### 11.1. Viết tiêu đề hướng quyết định

So sánh:

- Tiêu đề yếu: “Biểu đồ 1”.
- Tiêu đề mô tả: “Doanh thu thuần thực tế so với mục tiêu theo tháng”.
- Tiêu đề hướng hành động: “Tháng 11 hụt 110 triệu VND so với mục tiêu; tháng 12 phục hồi”.

Tiêu đề hướng hành động phải dựa trên **dữ liệu đã kiểm tra** và không suy diễn nguyên nhân. Từ dữ liệu này, có thể nói “tháng 12 tăng” nhưng **không được tự kết luận vì chương trình quảng cáo** nếu chưa phân tích bằng chứng.

### 11.2. Tooltip, nhãn và chú giải

Với cột tháng 11, tooltip nên có:

- Tháng: **11/2026**, theo kỳ ghi nhận doanh thu thuần.
- Actual: **990 triệu VND**.
- Target: **1.100 triệu VND**.
- Variance: **−110 triệu VND**.
- Attainment: **90%**.
- Trạng thái dữ liệu/as-of nếu số liệu có thể được điều chỉnh.

Không nhồi mọi nhãn lên mặt chart. Có thể chỉ hiển thị nhãn cho điểm cuối, mục tiêu, biến động đáng chú ý và để chi tiết trong tooltip/bảng ở dưới.

## 12. Tiêu chí kiểm thử chấp nhận (Acceptance Criteria)

| Mã | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Dựng cột Actual cho 6 tháng | 6 cột, đúng thứ tự 07–12, trục số từ 0, giá trị 800/900/950/1.050/990/1.200 |
| **AC-02** | So Actual–Target bằng cột nhóm | 2 chuỗi cùng đơn vị triệu VND và cùng phạm vi |
| **AC-03** | Dựng combo Actual cột + Target đường | Tháng 11 Actual 990 dưới Target 1.100, chênh −110 |
| **AC-04** | Tổng KPI khi lọc toàn kỳ | Actual 5.890, Target 5.900, Variance −10 triệu VND |
| **AC-05** | Attainment toàn kỳ | 99,83%, tính từ tổng Actual/tổng Target, không trung bình tháng |
| **AC-06** | Line Actual tháng 10→11→12 | 1.050 → 990 → 1.200, MoM −5,71% rồi +21,21% |
| **AC-07** | Line Gross Margin | 30%, 32%, 31%, 33%, 29%, 34%, đúng đơn vị phần trăm |
| **AC-08** | Biên gộp toàn kỳ | 31,65% từ 1.864,1/5.890, không lấy trung bình đơn giản |
| **AC-09** | Thử trục kép doanh thu–margin | Có nhãn hai trục và cảnh báo/đánh giá; ưu tiên tách hình nếu gây hiểu nhầm |
| **AC-10** | Chèn một tháng thiếu dữ liệu vào tập thử | Hiển thị thiếu/chưa có dữ liệu, không tự coi là 0 hoặc nối sai |
| **AC-11** | Thử dimension có khóa trùng hoặc fact khác grain | Kiểm tra số dòng/tổng trước–sau JOIN, không nhân KPI |
| **AC-12** | Bật filter khu vực | Actual và Target cùng phạm vi; không so Actual vùng với Target toàn công ty ngoài ý muốn |
| **AC-13** | Dùng vùng chồng 100% theo kênh | Mỗi tháng tổng tỷ trọng 100%; có nhãn rõ rằng không thể so tổng tuyệt đối |
| **AC-14** | Xem trên thiết bị nhỏ hoặc bản in | Đọc được tiêu đề, chú giải, nhãn, đơn vị và các trạng thái quan trọng |
| **AC-15** | Công bố dashboard tạm tính | Có as-of, kỳ, trạng thái, định nghĩa KPI và nguồn dữ liệu |

**Giới hạn nghiệm thu:** những ca liên quan RLS, refresh hay hiển thị trên thiết bị thực tế phải được kiểm thử trên môi trường triển khai, không thể chứng minh bằng dữ liệu giả lập trong bài. Với mỗi ca nên ghi bộ lọc, dữ liệu đầu vào, số thực tế, số mong đợi và PASS/FAIL.

## 13. Bài tập thực hành độc lập

Một doanh nghiệp muốn phân tích doanh thu **Online và Offline** trong **ba tháng 01–03/2027**, theo ngày hoàn tất và múi giờ `Asia/Ho_Chi_Minh`. Tiền tính bằng **triệu VND**, các giá trị đã được đối soát, hai kênh là **loại trừ nhau**, không có giao dịch bị tính trùng. Bộ dữ liệu này **độc lập**, không cộng với dữ liệu 07–12/2026 ở mục 3.

| Tháng 2027 | Online (triệu VND) | Offline (triệu VND) | Target tổng (triệu VND) |
|---|---:|---:|---:|
| 01 | 120 | 180 | 320 |
| 02 | 150 | 170 | 330 |
| 03 | 210 | 190 | 390 |

### Yêu cầu

1. Tính **Actual tổng mỗi tháng**, variance so Target và **mức đạt mục tiêu** của tháng 03.
2. Tính tổng Actual, tổng Target, chênh lệch và mức đạt mục tiêu **toàn ba tháng**.
3. Chọn biểu đồ để so **quy mô Online và Offline trong từng tháng**, giải thích khi nào chọn cột nhóm, khi nào chọn cột chồng.
4. Chọn biểu đồ để cho thấy **tỷ trọng Online trong tổng doanh thu thay đổi**; tính tỷ trọng Online mỗi tháng. Vì sao biểu đồ chồng 100% không cho biết tổng tháng 03 lớn hơn tháng 01?
5. Chọn biểu đồ để theo dõi **tổng Actual và Target theo tháng**, đồng thời chỉ rõ có cần trục phụ hay không.
6. Tính tăng trưởng MoM của Actual tháng 02 và 03; nêu một giới hạn khi suy luận xu hướng chỉ từ ba điểm.
7. Đề xuất ít nhất ba tiêu chí kiểm thử trước khi công bố các biểu đồ.

### Gợi ý tự đối chiếu

- **Actual tổng:** tháng 01 `120 + 180 = 300`; tháng 02 `150 + 170 = 320`; tháng 03 `210 + 190 = 400` triệu VND.
- **Variance:** tháng 01 `300 − 320 = −20`; tháng 02 `320 − 330 = −10`; tháng 03 `400 − 390 = +10`. **Attainment tháng 03:** `400/390 × 100 ≈ 102,56%`.
- **Toàn ba tháng:** Actual `300+320+400 = 1.020`; Target `320+330+390 = 1.040`; Variance **−20 triệu VND**; Attainment `1.020/1.040 ≈ 98,08%`.
- **So Online và Offline:** dùng **cột nhóm** nếu ưu tiên so trực tiếp hai giá trị từng tháng; dùng **cột chồng** nếu ưu tiên nhìn tổng và phần đóng góp, với hai kênh không trùng nhau.
- **Tỷ trọng Online:** tháng 01 `120/300 = 40%`; tháng 02 `150/320 = 46,875% ≈ 46,88%`; tháng 03 `210/400 = 52,5%`. Cột/vùng chồng 100% cho thấy tỷ trọng tăng nhưng mọi cột đều cao bằng 100% nên **không thể hiện Actual tăng từ 300 lên 400**.
- **Actual–Target:** cột nhóm hoặc cột Actual + đường Target, **cùng một trục triệu VND** vì cùng đơn vị.
- **MoM:** tháng 02 `(320−300)/300 ≈ 6,67%`; tháng 03 `(400−320)/320 = 25%`. Ba điểm chỉ cho thấy biến động ngắn hạn, không đủ xác nhận mùa vụ hay nguyên nhân.
- **Kiểm thử:** tổng Online+Offline đúng bằng Actual; Actual/Target cùng phạm vi và đơn vị; trục tháng đúng thứ tự; 100% stacked cộng đủ 100%; không dùng trục kép tùy tiện; dữ liệu thiếu được đánh dấu; dashboard có thời điểm cập nhật và bộ lọc phù hợp.

## 14. Checklist trước khi xuất bản biểu đồ

| Câu hỏi | Đạt khi… |
|---|---|
| **Mục đích** | Chart trả lời một câu hỏi rõ ràng: so sánh, xu hướng, cơ cấu hay hai KPI |
| **Dạng chart** | Cột để so độ dài; đường để xem xu hướng; vùng để xem quy mô/cơ cấu; combo khi cần hai chuỗi liên quan |
| **Grain** | Dữ liệu đã khử trùng, tổng hợp đúng kỳ và chiều; không fan-out |
| **Thời gian** | Ngày/tháng thật, đúng thứ tự và múi giờ; dữ liệu thiếu được xử lý |
| **Trục** | Đúng đơn vị, cột bắt đầu 0, trục kép có lý do và nhãn |
| **Measure** | SUM đúng số cộng được; tỷ lệ tính lại từ tử/mẫu tổng |
| **Màu và nhãn** | Dễ phân biệt, có thể đọc khi không dựa vào màu; ít nhiễu |
| **Bộ lọc** | Actual, Target, Gross Profit cùng kỳ/phạm vi; bảo mật được áp dụng |
| **Đối soát** | Tổng nguồn và chart đúng theo bộ dữ liệu kiểm thử |
| **Công bố** | Có định nghĩa KPI, kỳ, đơn vị, as-of, trạng thái và phiên bản phù hợp |

## 15. Ghi nhớ

**Cột/thanh** giúp so sánh độ lớn, **đường** giúp nhận diện thay đổi theo thời gian, **vùng** nhấn mạnh quy mô và cơ cấu, còn **biểu đồ kết hợp** hữu ích khi cần đối chiếu các phép đo có quan hệ nghiệp vụ rõ. Chọn biểu đồ theo **câu hỏi cần trả lời và cách người xem so sánh dữ liệu**, không theo hiệu ứng trang trí. Trước khi công bố trên Excel, Power BI, Tableau hoặc Looker, phải kiểm tra **grain, số liệu, đơn vị, trục, thứ tự thời gian, mẫu số tỷ lệ và phạm vi lọc**. Một biểu đồ tốt không chỉ đẹp mà còn giúp người dùng **đưa ra quyết định trên dữ liệu đáng tin cậy, không bị đánh lừa bởi cách hiển thị**.
