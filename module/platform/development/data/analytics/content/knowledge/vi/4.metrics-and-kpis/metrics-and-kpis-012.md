# Phát hiện vanity metric và nguy cơ tối ưu chỉ số sai mục tiêu

Một báo cáo có thể trình bày nhiều con số “đẹp” nhưng vẫn không cho biết doanh nghiệp đang tiến gần mục tiêu hay không. Số lượt xem tăng, lượt tải ứng dụng tăng hoặc nhân viên xử lý nhiều yêu cầu hơn đều có thể là tín hiệu hữu ích; tuy nhiên, nếu các chỉ số đó được coi là thành công cuối cùng, nhóm vận hành dễ tối ưu hành vi tạo ra con số thay vì tạo ra giá trị thực.

Bài học thuộc chương **Chỉ số và KPI** trong học phần **DATA_ANALYTICS**. Học phần tập trung chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Ở đây, trọng tâm là **nhận diện vanity metric**, kiểm tra mối liên hệ giữa KPI và mục tiêu kinh doanh, rồi thiết kế bộ chỉ số giúp giảm nguy cơ ra quyết định sai.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **vanity metric**, **actionable metric**, **KPI kết quả**, **chỉ số dẫn dắt** và **chỉ số bảo vệ**.
2. Nhận diện các dấu hiệu KPI tăng nhưng giá trị kinh doanh, chất lượng hoặc hiệu quả vận hành giảm.
3. Phân tích nguy cơ **Goodhart's law** và cách các đội nhóm vô tình hoặc cố ý “chơi theo chỉ số”.
4. Định nghĩa tử số, mẫu số, đơn vị phân tích, cửa sổ đo và phân khúc để tránh kết luận sai.
5. Kết hợp chỉ số mục tiêu với chỉ số bảo vệ, chi phí và độ bất định thành quy tắc ra quyết định.
6. Dùng Python tính và đối chiếu một ví dụ kinh doanh, đồng thời nhận rõ giới hạn suy luận nhân quả.

## 2. Vanity metric là gì?

**Vanity metric** là chỉ số dễ tạo cảm giác thành công nhưng, **trong bối cảnh một quyết định cụ thể**, chưa chứng minh được giá trị đối với mục tiêu cuối cùng và không chỉ ra hành động phù hợp. Nó thường nổi bật, dễ tăng, dễ trình bày, nhưng thiếu mẫu số, yếu tố chất lượng, chi phí hoặc liên hệ với kết quả cần cải thiện.

Ví dụ:

- **Lượt hiển thị quảng cáo** tăng 80% chưa cho biết khách có hoàn tất đơn thuê hay không.
- **Lượt tải ứng dụng** tăng 30% chưa cho biết bao nhiêu người dùng quay lại, đặt thuê và tạo đóng góp kinh tế dương.
- **Số phiếu hỗ trợ đã đóng** tăng 50% chưa cho biết vấn đề đã được giải quyết thực sự hay khách phải liên hệ lại.
- **Số dự báo do mô hình tạo ra** tăng chưa cho biết mô hình dự báo tốt hơn hoặc quyết định kinh doanh nhờ nó có hiệu quả hơn.

Không có chỉ số nào mặc định là “vanity” trong mọi tình huống. Nếu một chiến dịch có nhiệm vụ mua độ phủ, **lượt tiếp cận hợp lệ** là chỉ số tác nghiệp quan trọng. Nhưng khi mục tiêu là **lợi nhuận tăng thêm từ đơn thuê hoàn tất**, lượt tiếp cận không đủ làm KPI thành công cuối cùng. Phải xác định **quyết định và mục tiêu** trước khi đánh giá chỉ số.

### 2.1. Chỉ số theo vai trò trong hệ thống quyết định

| Loại chỉ số | Câu hỏi chính | Ví dụ trên nền tảng đặt thuê | Hạn chế khi dùng riêng |
|---|---|---|---|
| **Chỉ số đầu vào/hoạt động** | Đội đã thực hiện bao nhiêu hoạt động? | Số email gửi, ngân sách quảng cáo, số sản phẩm đăng mới | Không đo giá trị thu được |
| **Chỉ số dẫn dắt (leading)** | Dấu hiệu sớm nào liên quan tới kết quả sau này? | Tỷ lệ khách bắt đầu đặt sau khi xem sản phẩm | Quan hệ với kết quả cần được kiểm chứng |
| **Chỉ số kết quả (lagging/outcome)** | Doanh nghiệp đã đạt kết quả gì? | Đơn thuê hoàn tất, đóng góp sau chi phí | Có thể đến chậm và chịu ảnh hưởng nhiều yếu tố |
| **KPI trọng tâm** | Mục tiêu định lượng nào được dùng để quản lý một quyết định? | Tỷ lệ hoàn tất đơn trên người dùng đủ điều kiện | Cần có phạm vi, mẫu số và quy tắc diễn giải |
| **Chỉ số bảo vệ (guardrail)** | Điều gì không được xấu đi khi tối ưu KPI? | Hủy đơn, khiếu nại, hoàn tiền, lỗi thanh toán | Không thay thế KPI chính; cần ngưỡng và người theo dõi |
| **Chỉ số chẩn đoán** | Vấn đề nằm ở đâu? | Tỷ lệ xem chi tiết → bắt đầu đặt theo thiết bị | Không tự giải thích nguyên nhân |

**KPI không phải một loại công thức đặc biệt**: đó là chỉ số được chọn làm thước đo thực hiện một mục tiêu. Chỉ số dẫn dắt cũng có thể là KPI ở cấp nhóm, nhưng không nên dùng nó thay thế mục tiêu kinh doanh mà không kiểm tra các hệ quả.

### 2.2. Goodhart's law: khi chỉ số thành mục tiêu

Một cách diễn đạt phổ biến của **Goodhart's law** là: *khi một thước đo trở thành mục tiêu, nó thường mất dần giá trị như một thước đo*. Đây là nguyên tắc cảnh báo về động cơ và sai lệch, không phải định luật chứng minh rằng mọi KPI sẽ thất bại.

Ví dụ, nếu bộ phận hỗ trợ được thưởng chỉ theo **số phiếu đóng/ngày**, họ có thể ưu tiên phiếu dễ, đóng phiếu sớm, chia nhỏ phiếu hoặc từ chối các vụ phức tạp. Con số tăng nhưng thời gian giải quyết triệt để và trải nghiệm khách có thể giảm. Kể cả khi không ai cố tình thao túng, việc tập trung nguồn lực vào một thước đo vẫn có thể làm xấu các mục tiêu chưa được đo.

Cơ chế thường gặp:

~~~mermaid
flowchart TD
    A["Mục tiêu kinh doanh: giải quyết vấn đề của khách"] --> B["Chọn chỉ số thay thế: số phiếu đã đóng"]
    B --> C["Đặt thưởng, ưu tiên và quy trình theo chỉ số"]
    C --> D["Hành vi tối ưu số phiếu"]
    D --> E["Số phiếu đã đóng tăng"]
    D --> F["Phiếu đóng sớm hoặc yêu cầu quay lại"]
    F --> G["Giá trị thực và trải nghiệm có thể giảm"]
    G -. "Thông tin phản hồi" .-> A
~~~

Không chỉ có hành vi “gian lận” mới gây vấn đề. Việc tính KPI thiếu chi phí, thay mẫu số, đổi cơ cấu khách hoặc đo sai cửa sổ thời gian có thể dẫn tới cùng một kết luận lệch.

## 3. Bảy câu hỏi phát hiện vanity metric

Trước khi đặt mục tiêu tăng một chỉ số, hãy trả lời bảy câu hỏi dưới đây:

| Câu hỏi kiểm tra | Dấu hiệu cần cảnh giác | Cách cải thiện |
|---|---|---|
| **1. Chỉ số gắn với quyết định nào?** | “Càng cao càng tốt” nhưng không rõ ai dùng để làm gì | Ghi quyết định, đối tượng và ngưỡng hành động |
| **2. Có đường nối tới giá trị thực không?** | Dừng ở lượt xem, lượt tải hoặc số thao tác | Bổ sung đơn hoàn tất, giữ chân, giá trị ròng, chất lượng |
| **3. Có tử số, mẫu số và quần thể đúng không?** | Chỉ báo cáo số tuyệt đối, không biết quy mô đầu vào | Bổ sung tỷ lệ trên đối tượng đủ điều kiện, kèm cỡ mẫu |
| **4. Chỉ số có bị tối ưu mà không đạt mục tiêu không?** | Có thể tăng bằng thông báo rác, giảm chất lượng hoặc “đóng” công việc sớm | Liệt kê cách chỉ số có thể bị chơi theo; thêm guardrail |
| **5. Có chi phí và hệ quả ngoài ý muốn không?** | Tăng đơn bằng giảm giá mạnh, tăng quảng cáo nhưng chi phí lớn hơn lợi ích | Đo đóng góp sau chi phí, hoàn/hủy, tác dụng phụ |
| **6. Chỉ số có bền theo thời gian và phân khúc không?** | Kết quả gộp đẹp, khách mới/khách cũ hoặc nguồn truy cập xấu đi | Phân nhóm, theo dõi cohort và cửa sổ đủ dài |
| **7. Có bằng chứng cho hành động được đề xuất không?** | Tương quan hoặc tăng sau triển khai bị mô tả thành tác động nhân quả | Chọn thiết kế kiểm chứng và nêu giới hạn suy luận |

Một KPI trở nên **có thể hành động** khi người phụ trách hiểu thay đổi nào đáng điều tra, biết giới hạn dữ liệu và có cách kiểm tra hậu quả của hành động. Không thể bảo đảm tính hữu ích chỉ bằng đổi tên chỉ số thành “north star” hay gắn nó lên dashboard.

### Ba dấu hiệu cảnh báo tức thời

1. Chỉ số “thành công” được báo cáo theo **số lượng** nhưng không có **tỷ lệ, chất lượng hoặc chi phí**.
2. Chỉ số được chọn chỉ vì **dễ thu thập**, trong khi kết quả cuối cần quan tâm đo được nhưng bị bỏ qua.
3. Khi hỏi “Nếu chỉ số tăng 20%, ta có chắc khách hàng hoặc doanh nghiệp nhận thêm giá trị không?”, câu trả lời là **không biết** và chưa có kế hoạch kiểm chứng.

## 4. Ví dụ xuyên suốt: lưu lượng tăng nhưng hiệu quả đặt thuê giảm

Giả sử một nền tảng cho thuê thiết bị so sánh hai nhóm phiên đến từ chiến dịch A và B. **Toàn bộ số liệu dưới đây là dữ liệu giả định để học**, không phải số liệu của doanh nghiệp thực tế.

### Quy ước đo dữ liệu

- Mỗi chiến dịch có một **cohort phiên đủ điều kiện** trong 28 ngày, cùng tiêu chuẩn loại bot/trùng lặp.
- Mỗi phiên có thể tạo **tối đa một đơn**. Một đơn “hoàn tất” chỉ được tính nếu đáp ứng quy tắc hoàn tất trong **14 ngày sau khi tạo**; cả hai cohort được theo dõi đủ 14 ngày cho phiên cuối cùng.
- Giá trị thực thu trên một đơn hoàn tất là số tiền sau giảm giá/hoàn trả theo phạm vi định nghĩa; chi phí biến đổi trên đơn bao gồm chi phí trực tiếp tương ứng. Để phép tính minh họa đơn giản, dùng **giá trị trung bình/đơn** và **chi phí biến đổi trung bình/đơn** cho từng cohort.
- Chi phí quảng cáo là khoản chi gắn với đúng cohort; ví dụ chưa phân bổ chi phí cố định, chi phí sản phẩm, chi phí sở hữu vốn hoặc giá trị vòng đời khách hàng.

| Chỉ số | Chiến dịch A | Chiến dịch B |
|---|---:|---:|
| Phiên đủ điều kiện | 40.000 | 60.000 |
| Đơn được tạo | 2.000 | 2.100 |
| Đơn hoàn tất trong cửa sổ theo dõi | 1.600 | 1.500 |
| Giá trị thực thu trung bình/đơn hoàn tất | 500.000 đ | 480.000 đ |
| Chi phí biến đổi trung bình/đơn hoàn tất | 350.000 đ | 340.000 đ |
| Chi phí quảng cáo cho cohort | 80 triệu đ | 130 triệu đ |

Nếu chỉ nhìn **số phiên**, B tăng **50%** so với A. Nếu nhìn **số đơn tạo**, B cũng tăng từ 2.000 lên 2.100 (**+5%**). Hai con số này có thể được đưa lên bản tin tăng trưởng như những kết quả tích cực.

Nhưng hãy hoàn thiện bức tranh:

| Thước đo tính từ dữ liệu trên | Chiến dịch A | Chiến dịch B |
|---|---:|---:|
| Tỷ lệ tạo đơn / phiên đủ điều kiện | 5,00% | 3,50% |
| Tỷ lệ hoàn tất / đơn được tạo | 80,00% | 71,43% |
| **Tỷ lệ hoàn tất / phiên đủ điều kiện** | **4,00%** | **2,50%** |
| Tổng giá trị thực thu từ đơn hoàn tất | 800 triệu đ | 720 triệu đ |
| Đóng góp trước quảng cáo = thực thu − chi phí biến đổi | 240 triệu đ | 210 triệu đ |
| **Đóng góp sau quảng cáo** | **160 triệu đ** | **80 triệu đ** |
| Chi phí quảng cáo / đơn hoàn tất | 50.000 đ | ≈86.667 đ |

### 4.1. Phép tính và cách diễn giải

Đối với A:

\[
\text{Tỷ lệ hoàn tất}_A=\frac{1.600}{40.000}=4\%.
\]

\[
\text{Đóng góp sau quảng cáo}_A
=1.600(500.000-350.000)-80.000.000
=160.000.000\text{ đ}.
\]

Đối với B:

\[
\text{Tỷ lệ hoàn tất}_B=\frac{1.500}{60.000}=2{,}5\%.
\]

\[
\text{Đóng góp sau quảng cáo}_B
=1.500(480.000-340.000)-130.000.000
=80.000.000\text{ đ}.
\]

Diễn giải đúng:

- B có **nhiều phiên hơn 50%** và **nhiều đơn được tạo hơn 5%**.
- Nhưng tỷ lệ hoàn tất/phiên giảm từ **4,00% xuống 2,50%**, tức **−1,50 điểm phần trăm** hoặc **−37,5% tương đối**.
- Số đơn hoàn tất giảm **6,25%** (1.500 so với 1.600), dù số đơn tạo tăng.
- Giá trị thực thu từ đơn hoàn tất giảm **10%** (800 xuống 720 triệu đồng).
- **Đóng góp sau quảng cáo** giảm **50%** (160 xuống 80 triệu đồng) theo đúng phạm vi chi phí đã quy ước.
- Chi phí quảng cáo trên mỗi đơn hoàn tất tăng từ **50.000 đ** lên khoảng **86.667 đ**, tăng khoảng **73,3%**.

Nếu nhóm tăng trưởng được thưởng theo **lượt truy cập** hoặc **đơn được tạo**, chiến dịch B có thể được báo cáo là thành công dù hiệu quả kinh tế trong ví dụ đi xuống.

Tuy nhiên, **không kết luận** “chính chiến dịch B gây ra mức giảm 50% đóng góp” chỉ từ hai bảng số liệu quan sát. Thành phần khách, loại sản phẩm, thời điểm, nhu cầu và mức giá có thể khác nhau. Nếu muốn biết có nên **chuyển ngân sách từ A sang B**, cần đánh giá tính tương đồng và thiết kế kiểm chứng tác động của cách phân bổ ngân sách.

### 4.2. Thước đo nào là vanity trong ví dụ?

“Phiên đủ điều kiện” vẫn rất hữu ích để theo dõi **quy mô và năng lực thu hút**. Nó thành **vanity metric** khi được dùng như **bằng chứng cuối cùng rằng chiến dịch tạo giá trị tốt hơn**. Hợp lý hơn là đọc theo chuỗi:

~~~mermaid
flowchart LR
    S["Phiên đủ điều kiện"] --> O["Đơn được tạo"]
    O --> C["Đơn hoàn tất"]
    C --> V["Giá trị thực thu"]
    V --> P["Đóng góp sau chi phí"]
    P --> K["Quyết định phân bổ ngân sách"]
    X["Chi phí quảng cáo"] --> P
    G["Hủy đơn / lỗi / khiếu nại"] -. "Chỉ số bảo vệ" .-> K
~~~

Chuỗi này là **khung đo lường**, không mặc nhiên là sơ đồ nhân quả đã được chứng minh. Nó giúp nhìn toàn bộ hành trình và đặt câu hỏi ở mỗi bước thay vì chỉ dừng ở con số dễ tăng.

## 5. Tách mục tiêu cuối, chỉ số dẫn dắt và chỉ số bảo vệ

Một bộ KPI khả dụng cần cho người ra quyết định biết **nên tăng cái gì, vì sao và dưới ràng buộc nào**.

### 5.1. Cây chỉ số theo mục tiêu kinh doanh

Trong ví dụ, mục tiêu có thể là **đóng góp kinh tế từ các đơn thuê hoàn tất sau chi phí quảng cáo**. Với giả định mỗi phiên tạo tối đa một đơn và giá trị bình quân được tính đúng trên đơn hoàn tất:

\[
\begin{aligned}
\text{Đóng góp sau quảng cáo}
={}&\text{Phiên đủ điều kiện}\\
&\times\text{Tỷ lệ hoàn tất/phiên}\\
&\times(\text{Thực thu bình quân/đơn} -
\text{Chi phí biến đổi bình quân/đơn})\\
&-\text{Chi phí quảng cáo}.
\end{aligned}
\]

Từ đẳng thức này, có thể xác định các **chỉ số dẫn dắt/chẩn đoán** như lượt tiếp cận hợp lệ, tỷ lệ bắt đầu đặt, tỷ lệ hoàn tất trên đơn tạo, trạng thái lịch trống, lỗi thanh toán. Các chỉ số này giúp đội phụ trách tìm vị trí cần cải thiện nhưng **không thay thế toàn bộ đẳng thức**.

Ngoài ra, phải có **chỉ số bảo vệ**: ví dụ tỷ lệ hủy vì thiếu lịch, số khiếu nại/1.000 đơn, tỷ lệ hoàn tiền, thời gian xử lý đơn, tỷ lệ lỗi giao nhận, mức hài lòng sau thuê. Guardrail giúp tránh việc tăng KPI thông qua một đổi chác gây thiệt hại cho khách hoặc hoạt động kinh doanh.

### 5.2. Ma trận mục tiêu và hệ quả đối nghịch

| KPI đang tối ưu | Cách KPI có thể “đẹp” nhưng mục tiêu xấu đi | Chỉ số kèm theo cần theo dõi |
|---|---|---|
| Lượt cài ứng dụng | Thu hút tải qua quà tặng nhưng không dùng sản phẩm | Người dùng kích hoạt thực sự, giữ chân theo cohort, đơn hoàn tất, chi phí/khách hữu ích |
| Tỷ lệ nhấp quảng cáo (CTR) | Tiêu đề giật gân, nhấp nhầm hoặc khách không đúng nhu cầu | Đơn hoàn tất/nhấp, chất lượng phiên, đóng góp sau quảng cáo, khiếu nại |
| Số đơn tạo | Dồn khách tạo đơn trước khi biết đầy đủ phí và khả dụng | Tỷ lệ hoàn tất, hủy đơn, hoàn tiền, khiếu nại |
| Doanh thu gộp | Giảm giá mạnh hoặc bán loại đơn có biên thấp | Đóng góp sau chi phí, giá trị thực thu, số đơn có lãi |
| Tỷ lệ xử lý phiếu hỗ trợ đúng hạn | Đóng phiếu sớm dù vấn đề chưa hết | Mở lại phiếu, giải quyết ngay lần đầu, thời gian giải quyết triệt để, hài lòng |
| Tỷ lệ chặn gian lận | Chặn quá nhiều giao dịch hợp lệ để giảm sự cố ghi nhận | Tỷ lệ từ chối nhầm, tổn thất gian lận thực, khách bị ảnh hưởng |
| Độ chính xác mô hình phân loại | Dự đoán toàn bộ là lớp đa số khi sự kiện hiếm | Recall/precision, hiệu chỉnh xác suất, hiệu quả quyết định và chi phí sai |
| Số khách được nhóm sales liên hệ | Gọi nhiều nhưng không đúng khách hoặc gây phiền | Tỷ lệ cơ hội chất lượng, chuyển đổi, chi phí và tỷ lệ phản đối/liên hệ lại |

Trong thực hành, các chỉ số có thể xung đột. Nên xác định **chỉ số chính** và những **ràng buộc tối thiểu**, thay vì kỳ vọng tất cả cùng tăng. Nếu mục tiêu là tiết kiệm thời gian hỗ trợ, cần cân bằng thời gian với chất lượng giải quyết; nếu mục tiêu là mở rộng quy mô, cần cân bằng với hiệu quả kinh tế và trải nghiệm.

### 5.3. Chọn một chỉ số trọng tâm không có nghĩa bỏ các chỉ số khác

Một **north star metric** có thể giúp nhiều đội tập trung vào giá trị khách hàng, nhưng chỉ số đơn lẻ thường không chứa đủ thông tin về chi phí, độ bền và rủi ro. Ví dụ, “số đơn thuê hoàn tất” phù hợp hơn “lượt mở ứng dụng” nếu giá trị khách hàng gắn với thuê thành công. Tuy vậy, nó vẫn có thể bị thổi phồng bằng khuyến mãi lỗ hoặc xử lý đơn kém; vì thế phải đi cùng biên đóng góp và chỉ số bảo vệ.

Khi chọn chỉ số, cần nêu rõ **quần thể nào được phục vụ**. Một KPI tổng có thể tốt lên nhờ nhóm khách dễ phục vụ trong khi nhóm có nhu cầu quan trọng bị bỏ lại.

## 6. Nguy cơ sai mục tiêu do tử số, mẫu số, thời gian và phân khúc

### 6.1. Đếm tổng thay vì tỷ lệ có mẫu số phù hợp

“Số đơn hoàn tất tăng” có thể đến từ tăng cơ hội tiếp cận, không phải cải thiện khả năng chuyển đổi. Ngược lại, tỷ lệ chuyển đổi có thể tăng vì đã **loại nhóm khách khó phục vụ** khỏi mẫu số.

Phải định nghĩa:

\[
\text{Tỷ lệ hoàn tất}
=\frac{\text{Đơn hoàn tất trong cửa sổ quy định}}
{\text{Phiên/người dùng đủ điều kiện trong cohort}}.
\]

Không dùng **đơn hoàn tất/người dùng hoạt động hàng tháng** nếu quyết định đang xét chỉ áp dụng cho những người đã truy cập trang đặt thuê, trừ khi mục tiêu được xác định rõ ở cấp người dùng hoạt động. Cũng không so tỷ lệ theo **phiên** với tỷ lệ theo **người dùng** mà không đổi tên và quy tắc đếm.

### 6.2. Chỉ đo kết quả ngắn hạn

Một khuyến mãi có thể tăng đơn tạo trong 24 giờ nhưng làm tăng hủy sau ba ngày hoặc giảm khả năng quay lại sau một tháng. Nếu dừng đo ở sự kiện “nhấp đặt”, KPI đánh giá lệch về lợi ích ngắn hạn.

Nên chốt **cửa sổ trưởng thành của kết quả** trước khi so sánh. Trong ví dụ ở mục 4, cả hai cohort phải có đủ 14 ngày để các đơn tạo cuối kỳ có cơ hội hoàn tất. So một cohort đã đủ thời gian với cohort mới phát sinh sẽ tạo **thiên lệch do quan sát chưa đủ lâu**.

### 6.3. Hiệu ứng cơ cấu và nghịch lý Simpson

Ví dụ, tỷ lệ hoàn tất gộp có thể tăng chỉ vì tỷ trọng khách quay lại tăng, ngay cả khi tỷ lệ hoàn tất **trong cả nhóm khách mới và nhóm khách quay lại** đều giảm. Đây là nguy cơ của **nghịch lý Simpson**: cơ cấu nhóm thay đổi có thể đảo chiều nhận định ở mức gộp.

Vì vậy cần xem cả:

- Tỷ lệ gộp có mẫu số đầy đủ.
- Tỷ lệ và cỡ mẫu từng nhóm (khách mới/quay lại, kênh, thiết bị, loại sản phẩm).
- Tỷ trọng mỗi nhóm giữa các kỳ.
- Kết quả chuẩn hóa theo cùng cơ cấu, khi phép chuẩn hóa trả lời đúng câu hỏi kinh doanh.

Phân khúc giúp **phát hiện bất thường và kiểm tra tính bền**, nhưng tự thân chưa loại bỏ mọi yếu tố gây nhiễu để suy ra quan hệ nhân quả.

### 6.4. “Cải thiện” do thay đổi cách ghi nhận

KPI có thể nhảy vọt sau khi đổi tên sự kiện, bỏ sự kiện lỗi, lọc bot, dùng nhiều thiết bị hoặc thay quy tắc nhận diện một người dùng. Những biến động như vậy là **rủi ro đo lường** trước khi là tín hiệu hành vi.

Mỗi lần theo dõi cần biết: nguồn dữ liệu, phiên bản sự kiện, khóa định danh, quy tắc khử trùng lặp, loại trừ, ngày làm mới và sự thay đổi định nghĩa. Một chỉ số không thể đối soát với dữ liệu nghiệp vụ rất dễ trở thành “con số để trình bày” dù tên KPI nghe hợp lý.

## 7. Viết hợp đồng chỉ số (metric contract) để tránh tối ưu nhầm

**Metric contract** là bản định nghĩa có thể kiểm tra, giúp mọi người dùng cùng một KPI hiểu và tính giống nhau. Ví dụ:

| Trường | Định nghĩa minh họa |
|---|---|
| **Tên** | Tỷ lệ người dùng hoàn tất ít nhất một đơn thuê trong 14 ngày |
| **Mục tiêu kinh doanh** | Đo khả năng người dùng đủ điều kiện nhận được giá trị thuê thành công |
| **Đơn vị phân tích** | Người dùng, không phải phiên |
| **Quần thể đủ điều kiện** | Người dùng lần đầu thấy trang đặt thuê trong cohort, loại tài khoản thử nghiệm nội bộ |
| **Tử số** | Số người dùng trong quần thể có ≥1 đơn hoàn tất trong 14 ngày từ mốc đủ điều kiện |
| **Mẫu số** | Toàn bộ người dùng đủ điều kiện có đủ 14 ngày theo dõi |
| **Cửa sổ theo dõi** | 14 ngày; thời gian theo múi giờ đã thống nhất |
| **Nguồn dữ liệu** | Sự kiện đủ điều kiện, hệ thống đơn và trạng thái hoàn tất đối soát |
| **Phân khúc theo dõi** | Khách mới/quay lại, thiết bị, khu vực, nguồn truy cập |
| **Chỉ số bảo vệ** | Hủy/hoàn tiền, khiếu nại, lỗi thanh toán, biên đóng góp |
| **Cách sử dụng** | Theo dõi thay đổi và đánh giá can thiệp bằng thiết kế thích hợp |
| **Owner và phiên bản** | Người phụ trách KPI, lịch cập nhật, ngày hiệu lực và nhật ký thay đổi |

**Chú ý:** hợp đồng này cố ý dùng đơn vị **người dùng**, khác với ví dụ ở mục 4 dùng **phiên**. Hai tỷ lệ không được đặt cạnh nhau rồi coi là cùng chỉ số, bởi một người dùng có thể có nhiều phiên.

Định nghĩa cần đi kèm **quy tắc xử lý ngoại lệ**: người dùng bị lỗi thanh toán, đơn chờ xác nhận, đơn hủy trong cửa sổ, sự kiện thiếu, giao dịch hoàn tiền sau khi hoàn tất. Nếu một ngoại lệ quan trọng có thể thay đổi quyết định, hãy tách nó thành chỉ số hoặc kiểm tra độ nhạy.

### 7.1. Phân biệt ba kiểu yêu cầu khác nhau

- **“Có bao nhiêu người hoàn tất đơn?”** là câu hỏi mô tả.
- **“Ai có khả năng hoàn tất đơn trong 14 ngày tới?”** là câu hỏi dự đoán, cần đánh giá ngoài mẫu và tránh dùng dữ liệu xảy ra sau thời điểm dự đoán.
- **“Thêm thông báo nhắc đặt có làm tăng số người hoàn tất đơn không?”** là câu hỏi nhân quả, cần nhóm so sánh hợp lệ hoặc thiết kế thử nghiệm thích hợp.

Một KPI được đo chính xác không tự trả lời câu hỏi “vì sao” hoặc “nếu thay đổi chính sách thì sao”. **Chất lượng phép đo và chất lượng suy luận là hai yêu cầu riêng.**

## 8. Phân tích minh họa bằng Python

Đoạn mã sau tái tạo các kết quả ở mục 4 bằng **pandas**. Nó dùng dữ liệu giả định được khai báo trực tiếp, không đọc hệ thống thật.

~~~python
import pandas as pd

data = pd.DataFrame(
    [
        {
            "chien_dich": "A",
            "phien": 40_000,
            "don_tao": 2_000,
            "don_hoan_tat": 1_600,
            "thu_moi_don": 500_000,
            "chi_phi_bien_doi_moi_don": 350_000,
            "quang_cao": 80_000_000,
        },
        {
            "chien_dich": "B",
            "phien": 60_000,
            "don_tao": 2_100,
            "don_hoan_tat": 1_500,
            "thu_moi_don": 480_000,
            "chi_phi_bien_doi_moi_don": 340_000,
            "quang_cao": 130_000_000,
        },
    ]
).set_index("chien_dich")

# Kiểm tra quy tắc một phiên có tối đa một đơn.
assert (
    (data["phien"] >= data["don_tao"])
    & (data["don_tao"] >= data["don_hoan_tat"])
).all()

data["ty_le_tao"] = data["don_tao"] / data["phien"]
data["ty_le_hoan_tat_tren_don"] = data["don_hoan_tat"] / data["don_tao"]
data["ty_le_hoan_tat_tren_phien"] = data["don_hoan_tat"] / data["phien"]
data["thuc_thu"] = data["don_hoan_tat"] * data["thu_moi_don"]
data["dong_gop_truoc_ads"] = (
    data["don_hoan_tat"]
    * (data["thu_moi_don"] - data["chi_phi_bien_doi_moi_don"])
)
data["dong_gop_sau_ads"] = data["dong_gop_truoc_ads"] - data["quang_cao"]
data["ads_tren_don_hoan_tat"] = data["quang_cao"] / data["don_hoan_tat"]

# Đối soát tỷ lệ funnel theo cùng đơn vị phiên.
assert (
    (data["ty_le_tao"] * data["ty_le_hoan_tat_tren_don"]
     - data["ty_le_hoan_tat_tren_phien"]).abs() < 1e-12
).all()

for ten, row in data.iterrows():
    print(
        f"{ten}: phiên={row['phien']:,.0f}, "
        f"đơn hoàn tất={row['don_hoan_tat']:,.0f}, "
        f"tỷ lệ hoàn tất/phiên={row['ty_le_hoan_tat_tren_phien']:.2%}, "
        f"đóng góp sau ads={row['dong_gop_sau_ads'] / 1e6:.0f} triệu đ, "
        f"ads/đơn={row['ads_tren_don_hoan_tat']:,.0f} đ"
    )

# A: phiên=40,000, đơn hoàn tất=1,600,
#    tỷ lệ hoàn tất/phiên=4.00%, đóng góp sau ads=160 triệu đ,
#    ads/đơn=50,000 đ
# B: phiên=60,000, đơn hoàn tất=1,500,
#    tỷ lệ hoàn tất/phiên=2.50%, đóng góp sau ads=80 triệu đ,
#    ads/đơn=86,667 đ

a, b = data.loc["A"], data.loc["B"]
tang_phien = b["phien"] / a["phien"] - 1
doi_dong_gop = b["dong_gop_sau_ads"] / a["dong_gop_sau_ads"] - 1

print(f"Thay đổi phiên: {tang_phien:+.1%}")         # +50.0%
print(f"Thay đổi đóng góp sau ads: {doi_dong_gop:+.1%}")  # -50.0%
~~~

**Giới hạn của ví dụ:** đoạn mã kiểm tra phép tính, không kiểm định hai cohort có tương đồng không và không ước lượng tác động nhân quả của chiến dịch. Một phân tích vận hành thực tế còn cần dữ liệu chi tiết từng đơn, kiểm tra phân khúc, chi phí chưa phân bổ và độ bất định.

## 9. Từ KPI “đẹp” đến quyết định có căn cứ

Để tránh quyết định sai vì chỉ số đại diện kém, nên dùng quy trình sáu bước:

### Bước 1. Chốt mục tiêu và người ra quyết định

Viết mục tiêu thành câu có thể đo: “Tăng đóng góp từ đơn thuê hoàn tất sau các chi phí liên quan, trong khi không làm tăng tỷ lệ hủy vượt mức chấp nhận.”

Ghi rõ **ai** sở hữu quyết định, trong thời gian **nào**, với giới hạn **chi phí** và **rủi ro** nào.

### Bước 2. Lập chuỗi từ hành động đến giá trị

Gắn các chỉ số hoạt động và dẫn dắt với đầu ra cuối. Nếu đề xuất tăng quảng cáo, hãy hỏi:

- Tiếp cận thêm đúng nhóm khách đủ điều kiện hay chỉ tăng nhấp?
- Khách có tạo rồi **hoàn tất** đơn không?
- Đơn đó có tạo ra giá trị sau giảm giá, chi phí biến đổi và quảng cáo không?
- Tỷ lệ hủy, khiếu nại hoặc quá tải vận hành có xấu đi không?

Nếu không có dữ liệu trả lời, đó là **khoảng trống đo lường** cần được nêu trong kế hoạch, không phải lý do mặc định chọn chỉ số dễ có.

### Bước 3. Xác minh công thức và chất lượng dữ liệu

Kiểm tra đơn vị phân tích, tử số, mẫu số, cửa sổ quan sát, quy tắc trùng lặp, bản ghi thiếu và đối soát với hệ thống đơn hàng. Chỉ so sánh hai kỳ khi cách đo tương đồng; nếu đổi định nghĩa, cần báo cáo thành hai chuỗi hoặc xây dựng lại chuỗi có thể so sánh.

### Bước 4. Tìm cách chỉ số có thể bị tối ưu sai

Đặt câu hỏi phản biện: **“Nếu thưởng tiền chỉ dựa trên con số này, nhóm có thể làm nó tăng bằng cách nào mà không cải thiện giá trị khách hàng?”**

Viết ít nhất một “kịch bản chơi theo chỉ số” và gắn với guardrail. Ví dụ: tăng đơn tạo bằng cách ẩn thông tin phụ phí, nên theo dõi tỷ lệ hoàn tất, hủy, hoàn tiền và khiếu nại.

### Bước 5. Kiểm tra theo phân khúc, thời gian và tác động

Kiểm tra xem cải thiện có giữ được theo khách mới/quay lại, thiết bị, khu vực, cohort và cửa sổ đủ dài. Với câu hỏi **“can thiệp có tạo ra cải thiện không?”**, xem xét thử nghiệm A/B hoặc phương pháp nhân quả phù hợp; nếu chỉ có dữ liệu quan sát, kết luận phải giới hạn ở **mối liên hệ** và **thay đổi được quan sát**.

### Bước 6. Quy định trước cách dùng kết quả

Thiết lập:

- **KPI chính:** ví dụ đóng góp tăng thêm trên mỗi người dùng đủ điều kiện hoặc số đơn thuê hoàn tất, tùy mục tiêu đã chốt.
- **Chỉ số bảo vệ:** ví dụ tỷ lệ hủy, lỗi đặt, khiếu nại và biên đóng góp.
- **Ngưỡng hành động:** thay đổi tối thiểu đáng giá sau chi phí, mức xấu đi tối đa có thể chấp nhận ở guardrail, yêu cầu về độ bất định.
- **Điều kiện dừng/kiểm tra lại:** event lỗi, sai phân nhóm thử nghiệm, thay đổi chính sách, độ trễ dữ liệu hoặc dấu hiệu tác dụng phụ.
- **Owner:** ai theo dõi, ai giải thích và ai quyết định triển khai, sửa hoặc dừng.

Ngưỡng phải xuất phát từ chi phí, rủi ro và giá trị thực tế, không tự đặt các mức phần trăm đẹp nhưng thiếu cơ sở.

## 10. Cách kiểm chứng KPI đại diện có thực sự hữu ích

### 10.1. Kiểm tra khả năng dự báo

Nếu một chỉ số được kỳ vọng **dự báo** giá trị tương lai (ví dụ phiên xem chi tiết hôm nay để dự đoán đơn hoàn tất tuần sau), cần đánh giá trên **dữ liệu thời gian chưa từng dùng để xây dựng mô hình**. So sánh với mốc nền đơn giản và theo dõi chất lượng theo phân khúc. Một mối tương quan trong cùng kỳ không bảo đảm khả năng dự đoán về sau.

Không dùng trạng thái đơn hoàn tất sau ngày dự đoán làm đầu vào cho một dự báo được giả định tạo từ trước đó: đây là **rò rỉ dữ liệu**.

### 10.2. Kiểm tra tác động khi can thiệp

Nếu muốn xác nhận “tăng lời nhắc có làm tăng số đơn hoàn tất mà không tăng khiếu nại không?”, có thể:

1. Chọn trước nhóm người dùng đủ điều kiện và đơn vị phân nhóm ngẫu nhiên.
2. Gán nhóm đối chứng giữ trải nghiệm hiện tại và nhóm can thiệp nhận lời nhắc.
3. Định nghĩa trước KPI chính, cửa sổ đo và guardrail; bảo đảm đo kết quả cho toàn bộ người được gán nhóm.
4. Kiểm tra cân bằng phân nhóm, việc thực thi can thiệp, chất lượng logging và ảnh hưởng chéo giữa các nhóm.
5. Ước lượng chênh lệch KPI, khoảng tin cậy/độ bất định, giá trị kinh tế và tác dụng phụ.
6. Ra quyết định theo tiêu chí đã chốt, ghi rõ quần thể có thể áp dụng kết quả.

Nếu nhóm can thiệp tăng **lượt mở ứng dụng** nhưng không tăng **đơn thuê hoàn tất** hoặc làm tăng hủy, kết quả cho thấy chỉ số trung gian đã không đại diện tốt cho mục tiêu trong **bối cảnh thử nghiệm đó**.

### 10.3. Tránh thay đổi KPI sau khi đã xem kết quả

Lựa chọn KPI chính sau khi quan sát dữ liệu làm tăng nguy cơ chọn trúng chỉ số thuận lợi một cách ngẫu nhiên. Với thử nghiệm, nên chốt trước chỉ số chính, phân khúc phân tích và quy tắc dừng; ghi rõ mọi thay đổi là phân tích khám phá. Khi có nhiều chỉ số hoặc nhóm so sánh, cân nhắc vấn đề **kiểm định nhiều lần**. Một p-value nhỏ ở chỉ số phụ không đủ làm bằng chứng chắc chắn rằng toàn bộ mục tiêu được cải thiện.

### 10.4. Khi không thể kiểm chứng nhân quả

Có thể vẫn đưa ra quyết định vận hành từ dữ liệu quan sát nếu lợi ích/rủi ro hợp lý, nhưng phải diễn đạt đúng mức độ tin cậy. Ví dụ: “B có chi phí quảng cáo trên đơn hoàn tất cao hơn A trong hai cohort đã đo; nên phân rã theo nguồn khách và thử điều chỉnh ngân sách có kiểm soát.” Không nói “B chắc chắn là nguyên nhân gây hiệu quả thấp” khi chưa loại trừ khác biệt cơ cấu và thời gian.

## 11. Những lỗi thường gặp và cách sửa

| Nhận định vội | Vấn đề | Phát biểu hoặc hành động đúng hơn |
|---|---|---|
| “Traffic tăng 50%, chiến dịch đã thắng” | Bỏ qua tỷ lệ hoàn tất, chi phí và giá trị thực | So sánh đơn hoàn tất và đóng góp sau chi phí trên cùng phạm vi |
| “Đơn tạo tăng nên trải nghiệm tốt hơn” | Có thể nhiều đơn không hoàn tất, bị hủy hoặc gây phàn nàn | Theo dõi chuyển đổi theo funnel và chất lượng đơn |
| “Tỷ lệ chuyển đổi tăng nên nhóm sản phẩm làm tốt” | Có thể đã thay mẫu số hoặc cơ cấu khách | Kiểm tra định nghĩa, cỡ mẫu, phân khúc và tracking |
| “Doanh thu tăng nghĩa là giá trị tăng” | Giảm giá, hoàn tiền hoặc chi phí có thể tăng mạnh | Tính doanh thu thực thu và đóng góp sau chi phí liên quan |
| “Mô hình đạt accuracy 98% nên có ích” | Lớp mục tiêu có thể rất hiếm; accuracy dễ gây hiểu nhầm | Kiểm tra precision/recall, calibration và hiệu quả quyết định |
| “Dashboard được xem nhiều nên thành công” | Lượt xem không đồng nghĩa đã hỗ trợ quyết định | Ghi nhận quyết định có dùng bằng chứng và kết quả sau hành động |
| “Sau khi thay chính sách KPI tăng, chính sách gây ra tăng” | Có thể bị nhiễu bởi mùa vụ, quảng cáo hoặc thay đổi sản phẩm | Dùng đối chứng/thiết kế nhân quả hoặc chỉ báo cáo quan sát |
| “Tối ưu một KPI là đủ” | Có thể tạo hành vi đối phó và tác dụng phụ | Kết hợp KPI chính, guardrail và kiểm tra chất lượng |
| “Thêm thật nhiều KPI sẽ tránh được sai lệch” | Người dùng không biết chỉ số nào quyết định, có thể chọn số thuận lợi | Chọn bộ chỉ số gắn từng vai trò, mục tiêu và quy tắc hành động |

## 12. Bài tập thực hành

### Đề bài

Sử dụng **dữ liệu giả định của hai chiến dịch A và B ở mục 4**. Giả định các định nghĩa và cửa sổ theo dõi đã được áp dụng nhất quán.

1. **Phát hiện vanity metric:** nhóm marketing báo cáo rằng B vượt A vì số phiên tăng 50%. Hãy chỉ ra điều còn thiếu và đề xuất hai thước đo kết quả phù hợp hơn.
2. **Tính toán:** tính tỷ lệ hoàn tất trên phiên của A và B; nêu chênh lệch **điểm phần trăm** và thay đổi **tương đối**.
3. **Đánh giá kinh tế:** tính đóng góp sau chi phí quảng cáo của A và B từ bảng số liệu. Có thể kết luận B gây ra mức giảm đóng góp không? Vì sao?
4. **Thiết kế KPI:** nếu nhóm vận hành được thưởng theo “số đơn tạo”, hãy nêu hai cách chỉ số này có thể tăng mà giá trị thực không tăng, kèm hai guardrail.
5. **Kế hoạch kiểm chứng:** đề xuất thiết kế ngắn để trả lời “Gửi nhắc đặt thuê có làm tăng số người hoàn tất thuê trong 14 ngày không?”, bao gồm đối chứng, đơn vị phân nhóm, chỉ số chính và ít nhất một guardrail.
6. **Chọn định nghĩa:** vì sao “đơn hoàn tất/phiên” và “người dùng có đơn hoàn tất/người dùng” không thể dùng thay nhau nếu một người có nhiều phiên?

### Gợi ý tự đối chiếu

1. Cần biết số đơn **hoàn tất**, doanh thu thực thu, chi phí và chất lượng đơn. Có thể chọn **tỷ lệ hoàn tất/phiên** và **đóng góp sau quảng cáo** làm hai thước đo; theo dõi cả quy mô tuyệt đối và cỡ mẫu.
2. A \(=1.600/40.000=4,00\%\); B \(=1.500/60.000=2,50\%\). Chênh lệch **−1,50 điểm phần trăm**, thay đổi tương đối \(2,5/4-1=-37,5\%\).
3. A \(=1.600(500.000-350.000)-80.000.000=160\) triệu đồng; B \(=1.500(480.000-340.000)-130.000.000=80\) triệu đồng. B thấp hơn 50% trong hai cohort được quan sát; chưa kết luận chiến dịch **gây ra** chênh lệch nếu các nhóm không tương đồng và không có thiết kế nhận dạng nhân quả.
4. Có thể tăng bằng cách làm nút tạo đơn quá dễ nhưng khiến khách bỏ dở, hoặc không báo rõ phụ phí/khả dụng trước khi tạo đơn. Guardrail tương ứng: tỷ lệ **đơn hoàn tất trên đơn tạo**, **hủy/hoàn tiền** và **khiếu nại**; chọn ít nhất hai và chốt công thức.
5. Phân ngẫu nhiên **người dùng đủ điều kiện** vào nhóm hiện tại và nhóm nhận nhắc; theo dõi **tỷ lệ người dùng có ≥1 đơn hoàn tất trong 14 ngày** từ mốc đủ điều kiện; kiểm tra hủy/hoàn tiền, số lần gửi hoặc khiếu nại. Phân tích theo nhóm được gán và đối soát event.
6. Một người có thể đóng góp nhiều phiên nhưng chỉ một lần vào mẫu số người dùng. Hai KPI có đơn vị, trọng số và ý nghĩa khác nhau; cần chọn theo quyết định và không so trực tiếp nếu chưa chuẩn hóa.

## 13. Checklist trước khi công bố KPI hoặc dùng để thưởng

- [ ] Đã nêu **mục tiêu kinh doanh**, người ra quyết định và hành động được hỗ trợ.
- [ ] KPI có **tử số, mẫu số, đơn vị phân tích, cửa sổ đo** và nguồn dữ liệu rõ ràng.
- [ ] Đã xác minh dữ liệu, loại trùng, mức độ đầy đủ và sự ổn định của tracking.
- [ ] Đã kiểm tra kết quả sau bước trung gian: **hoàn tất, giá trị thực, chất lượng, chi phí**.
- [ ] Có ít nhất một **guardrail** cho tác dụng phụ quan trọng.
- [ ] Đã thử trả lời “Làm sao chỉ số có thể tăng mà không tạo giá trị?”.
- [ ] Có phân khúc/cohort, cỡ mẫu và giới hạn của phép so sánh.
- [ ] Không gọi tương quan hay thay đổi trước/sau là **tác động nhân quả** khi chưa có thiết kế phù hợp.
- [ ] Có người chịu trách nhiệm, ngưỡng hành động và điều kiện đánh giá lại.
- [ ] Có tài liệu phiên bản để tránh thay công thức sau khi đã chốt mục tiêu hoặc công bố kết quả.

**Ghi nhớ:** một chỉ số tốt giúp phát hiện đúng điều cần quan tâm và thúc đẩy hành động đúng. Hãy đánh giá chỉ số theo **giá trị quyết định, công thức đo, khả năng bị tối ưu sai và hệ quả ngoài ý muốn**, không theo mức độ đẹp của con số. Tối ưu KPI có căn cứ là tối ưu kết quả khách hàng và doanh nghiệp trong những ràng buộc được đo lường minh bạch.
