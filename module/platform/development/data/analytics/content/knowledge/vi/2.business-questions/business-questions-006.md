# Lập issue tree và phân rã câu hỏi thành các phần có thể kiểm chứng

Một yêu cầu như “Vì sao doanh thu giảm và nên làm gì?” thường quá rộng để phân tích trực tiếp. Nếu bắt đầu bằng cách xem hàng chục biểu đồ hoặc thử nhiều mô hình, nhóm phân tích rất dễ tìm được những tương quan thú vị nhưng không trả lời được câu hỏi ra quyết định.

**Issue tree** (cây phân rã vấn đề) giúp biến một câu hỏi kinh doanh lớn thành những câu hỏi nhỏ có cấu trúc, có dữ liệu và có cách kiểm chứng. Trong học phần **DATA_ANALYTICS**, thuộc chương **Câu hỏi kinh doanh**, kỹ năng này là cầu nối giữa việc hiểu nhu cầu kinh doanh và việc lập kế hoạch dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo, rồi đưa ra khuyến nghị có căn cứ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt câu hỏi kinh doanh, issue tree, giả thuyết và phép kiểm chứng.
2. Chọn cách phân rã theo **đẳng thức chỉ số** hoặc theo **nhóm giả thuyết**, không trộn lẫn hai kiểu kết luận.
3. Dùng nguyên tắc MECE để giảm trùng lặp, tránh bỏ sót và xác định phạm vi phù hợp.
4. Biến từng nhánh thành câu hỏi đo lường được: chỉ số, dữ liệu, phân khúc, thời gian, phương pháp và tiêu chí kết luận.
5. Ưu tiên các nhánh có tác động lớn, độ bất định đáng kể và khả năng kiểm chứng khả thi.
6. Diễn giải kết quả phân rã như **đóng góp định lượng**; chỉ khẳng định nguyên nhân khi thiết kế phân tích cho phép.

## 2. Issue tree là gì và dùng khi nào?

Issue tree là một cấu trúc phân cấp, bắt đầu bằng **một vấn đề trung tâm** và tách thành các thành phần nhỏ hơn. Mỗi nhánh trả lời một phần câu hỏi ở cấp trên. Quá trình lặp lại cho đến khi những nhánh cuối đủ cụ thể để giao người phụ trách, truy xuất dữ liệu và kiểm chứng.

Ví dụ, thay vì hỏi chung “Vì sao ít đơn thuê hơn?”, ta có thể bắt đầu bằng:

> Trong hai kỳ cùng dài 28 ngày, số đơn thuê hoàn tất đã thay đổi bao nhiêu? Sự thay đổi xuất hiện ở lượng phiên đủ điều kiện hay ở tỷ lệ hoàn tất? Nếu tỷ lệ hoàn tất giảm, bước nào của hành trình đặt thuê thay đổi?

Issue tree hữu ích khi cần điều tra KPI bất thường, tìm cơ hội tăng trưởng, lập kế hoạch chẩn đoán vận hành, xác định phạm vi phân tích, hoặc chuẩn bị các giả thuyết để thử nghiệm.

Nó **không tự tạo ra bằng chứng**: một nhánh trong cây mới là câu hỏi hoặc giả thuyết. Dữ liệu và thiết kế kiểm chứng quyết định mức độ chắc chắn của câu trả lời.

### Bốn khái niệm dễ nhầm

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| **Câu hỏi kinh doanh** | Nêu quyết định và vấn đề cần giải quyết | “Làm gì để phục hồi doanh thu thuê?” |
| **Issue tree** | Sắp xếp vấn đề thành các phần có logic | “Lượt truy cập × tỷ lệ hoàn tất × giá trị mỗi đơn” |
| **Giả thuyết** | Đưa ra lời giải thích có thể bị bác bỏ bằng dữ liệu | “Hết hàng ở nhóm sản phẩm chủ lực làm ít người bắt đầu đặt thuê hơn” |
| **Phép kiểm chứng** | Quy định dữ liệu, cách so sánh và điều kiện chấp nhận/bác bỏ | “Đo tỷ lệ xem chi tiết → bắt đầu đặt theo mức sẵn hàng, đối chiếu các kỳ và kiểm soát cơ cấu khách” |

Một issue tree tốt giúp **đặt đúng câu hỏi trước khi chọn kỹ thuật**. Không phải nhánh nào cũng cần kiểm định thống kê hoặc machine learning; một phép cộng đối chiếu, một biểu đồ funnel hay kiểm tra chất lượng tracking có thể trả lời nhiều câu hỏi quan trọng.

## 3. Hai cách xây dựng cây: phân rã chỉ số và phân rã giả thuyết

### 3.1. Cây dựa trên đẳng thức chỉ số (metric decomposition)

Dùng khi có thể viết KPI thành một phép tính chính xác. Ví dụ, nếu mỗi phiên đủ điều kiện tạo **tối đa một đơn thuê hoàn tất**, và doanh thu chỉ tính từ những đơn đó:

\[
\text{Doanh thu} =
\text{Số phiên đủ điều kiện}
\times \text{Tỷ lệ hoàn tất}
\times \text{Giá trị trung bình/đơn}
\]

Trong đó:

\[
\text{Tỷ lệ hoàn tất} =
\frac{\text{Số đơn thuê hoàn tất}}{\text{Số phiên đủ điều kiện}},
\qquad
\text{Giá trị trung bình/đơn} =
\frac{\text{Doanh thu}}{\text{Số đơn thuê hoàn tất}}.
\]

Đây là **đẳng thức kế toán** theo định nghĩa. Khi số đơn hoàn tất bằng 0, cần xử lý riêng vì giá trị trung bình/đơn không xác định; không được thay tùy tiện bằng 0 rồi dùng trong mọi phép so sánh.

Cây có thể minh họa như sau:

~~~mermaid
flowchart TD
    R["Doanh thu đơn thuê hoàn tất"] --> S["Số phiên đủ điều kiện"]
    R --> C["Tỷ lệ hoàn tất trên phiên"]
    R --> A["Giá trị trung bình mỗi đơn"]
    C --> P1["Tỷ lệ vào trang chi tiết"]
    C --> P2["Tỷ lệ bắt đầu đặt từ trang chi tiết"]
    C --> P3["Tỷ lệ hoàn tất từ bước bắt đầu đặt"]
~~~

Nhánh tỷ lệ hoàn tất có thể phân rã tiếp thành tích của ba tỷ lệ chuyển bước **khi hành trình được định nghĩa tuần tự, mỗi phiên được đếm một lần và mọi đơn hoàn tất đều đi qua các bước đó**:

\[
\frac{\text{Đơn hoàn tất}}{\text{Phiên đủ điều kiện}}
=
\frac{\text{Phiên xem chi tiết}}{\text{Phiên đủ điều kiện}}
\times
\frac{\text{Phiên bắt đầu đặt}}{\text{Phiên xem chi tiết}}
\times
\frac{\text{Đơn hoàn tất}}{\text{Phiên bắt đầu đặt}}.
\]

Nếu một người dùng có thể bỏ qua trang chi tiết hoặc tạo nhiều đơn trong một phiên, công thức cần được sửa theo hành trình thực tế; không được dùng một funnel thuận mắt nhưng sai cách đếm.

**Ưu điểm:** các nhánh có công thức rõ ràng, kiểm tra được phép tính, nhanh chóng định vị chỉ số thay đổi. **Giới hạn:** biết thành phần nào thay đổi vẫn chưa biết nguyên nhân nào làm nó thay đổi.

### 3.2. Cây giả thuyết (hypothesis tree)

Dùng khi cần tìm **cơ chế có thể giải thích** cho phần KPI đã định vị. Ví dụ, sau khi thấy tỷ lệ bắt đầu đặt từ trang chi tiết giảm, có thể đặt những giả thuyết:

- **H1 — Khả dụng sản phẩm:** nhiều phiên xem sản phẩm không còn lịch trống ở ngày khách muốn thuê.
- **H2 — Trải nghiệm giao diện:** nút bắt đầu đặt bị che khuất hoặc thao tác đặt phức tạp hơn.
- **H3 — Giá/chi phí hiển thị:** tổng giá dự kiến tăng hoặc thông tin phụ phí khiến khách rời đi.
- **H4 — Đo lường:** event “bắt đầu đặt” bị ghi nhận thiếu sau một lần cập nhật ứng dụng.

Các giả thuyết này **có thể xảy ra đồng thời** và có thể có tương tác. Không nên gắn nhãn MECE chỉ vì đã xếp chúng thành một cây: muốn các nhóm nguyên nhân loại trừ nhau thì phải xác định quy tắc phân loại rõ ràng, hoặc giữ chúng dưới dạng một **danh sách giả thuyết có thể cùng đúng**.

Cây chỉ số trả lời **“phần nào của KPI thay đổi?”**; cây giả thuyết dẫn đến **“cơ chế nào có thể tạo ra biến động đó?”**. Khi hỏi **“can thiệp X có gây ra thay đổi Y không?”**, cần thêm thiết kế nhân quả như thử nghiệm ngẫu nhiên hoặc một phương pháp quan sát với giả định được giải thích.

## 4. MECE: bao quát đủ, phân chia không chồng lấn

**MECE** viết tắt của *Mutually Exclusive, Collectively Exhaustive*: các nhóm ở cùng một phép phân chia **không trùng đối tượng** và **cộng lại bao phủ toàn bộ phạm vi**.

Ví dụ, nếu muốn phân rã 48.000 phiên truy cập theo **nguồn đầu vào chính**, có thể định nghĩa mỗi phiên thuộc đúng một trong bốn nhóm: quảng cáo trả phí, tìm kiếm tự nhiên, truy cập trực tiếp hoặc nguồn khác. Quy tắc gán nguồn phải được xác định trước để một phiên không bị tính vào hai nhóm. Khi đó:

\[
N_{\text{tổng}} =
N_{\text{trả phí}} +
N_{\text{tự nhiên}} +
N_{\text{trực tiếp}} +
N_{\text{khác}}.
\]

Ngược lại, phân nhánh thành “khách mới”, “truy cập mobile”, “truy cập quảng cáo” **không MECE**: cùng một phiên có thể thuộc cả ba nhóm. Đây vẫn là ba **lát cắt phân tích** hữu ích, nhưng không thể cộng chúng để giải thích tổng số phiên.

### Kiểm tra một cấp phân rã

1. **Cùng đơn vị:** các nhóm có cùng loại đối tượng và khoảng thời gian không? Không cộng người dùng với phiên hay đơn hàng.
2. **Không đếm trùng:** một đối tượng có thể nằm ở hai nhánh cùng cấp không? Nếu có, dùng thứ tự gán nhóm hoặc đổi thiết kế.
3. **Không bỏ sót:** có nhóm không xác định/khác và có quy tắc xử lý dữ liệu thiếu không?
4. **Có thể đối chiếu:** tổng các nhánh có bằng tổng gốc trong hệ thống dữ liệu không?
5. **Cùng câu hỏi:** các nhánh là các phần của một tổng, hay đang trộn chỉ số, yếu tố tương quan, giả thuyết nguyên nhân và hành động?

MECE là tiêu chí cho **cách phân loại hoặc phân rã**. Với một đẳng thức dạng tích, các yếu tố được xác định rõ và ghép lại thành KPI; chúng không nhất thiết là “nguyên nhân độc lập”. Cùng một thay đổi sản phẩm có thể tác động đồng thời cả lượng truy cập, tỷ lệ hoàn tất và giá trị đơn.

## 5. Ví dụ xuyên suốt: phân rã mức giảm doanh thu

Giả sử nền tảng thuê thiết bị ghi nhận hai kỳ **A và B, mỗi kỳ dài 28 ngày**. Dữ liệu dưới đây **hoàn toàn giả định** để thực hành; không phải số liệu thực tế của một doanh nghiệp.

**Quy ước:** một phiên đủ điều kiện sinh tối đa một đơn hoàn tất; tất cả đơn hoàn tất đều được gắn với phiên đủ điều kiện; doanh thu là giá trị ghi nhận của những đơn hoàn tất trong kỳ, **chưa trừ hoàn tiền phát sinh sau đó**. Quy tắc đo và điều kiện tham gia giống nhau giữa hai kỳ.

| Chỉ số | Kỳ A | Kỳ B | Biến động |
|---|---:|---:|---:|
| Phiên đủ điều kiện | 50.000 | 48.000 | −4,0% |
| Đơn thuê hoàn tất | 2.000 | 1.800 | −10,0% |
| Tỷ lệ hoàn tất | 4,00% | 3,75% | −0,25 điểm phần trăm |
| Giá trị trung bình/đơn | 500.000 đ | 480.000 đ | −4,0% |
| **Doanh thu** | **1.000.000.000 đ** | **864.000.000 đ** | **−13,6%** |

Kiểm tra đẳng thức:

\[
R_A = 50.000 \times 0{,}04 \times 500.000
=1.000.000.000\text{ đ}
\]

\[
R_B = 48.000 \times 0{,}0375 \times 480.000
=864.000.000\text{ đ}.
\]

Mức giảm tuyệt đối là **136 triệu đồng**. Tỷ lệ hoàn tất giảm từ 4,00% xuống 3,75% là giảm **0,25 điểm phần trăm**, tương đương giảm **6,25% tương đối**. Cần phân biệt hai cách biểu diễn để không thổi phồng hoặc làm nhỏ biến động.

### 5.1. Định lượng đóng góp của từng thành phần

Một cách tạo bảng “waterfall” là lần lượt thay từng yếu tố từ mức A sang mức B. Với **thứ tự cố định** là phiên → tỷ lệ hoàn tất → giá trị trung bình/đơn:

| Bước thay thế | Doanh thu tính lại | Chênh so với bước trước |
|---|---:|---:|
| Ban đầu: cả ba chỉ số ở kỳ A | 1.000 triệu đ | — |
| Đổi số phiên sang kỳ B: 48.000 × 4% × 500.000 | 960 triệu đ | **−40 triệu đ** |
| Tiếp tục đổi tỷ lệ hoàn tất: 48.000 × 3,75% × 500.000 | 900 triệu đ | **−60 triệu đ** |
| Cuối cùng đổi giá trị/đơn: 48.000 × 3,75% × 480.000 | 864 triệu đ | **−36 triệu đ** |
| **Tổng cộng** | **864 triệu đ** | **−136 triệu đ** |

Theo **quy tắc phân bổ đã chọn**, mức giảm 136 triệu được chia thành 40 triệu do thay đổi quy mô phiên, 60 triệu do thay đổi tỷ lệ hoàn tất và 36 triệu do thay đổi giá trị trung bình/đơn.

Điểm cần lưu ý: các con số **phụ thuộc thứ tự thay thế** vì đẳng thức có các tích chéo. Nếu thay theo thứ tự khác, đóng góp từng nhánh có thể khác, dù tổng vẫn giảm 136 triệu. Muốn phân bổ không phụ thuộc thứ tự có thể cân nhắc trung bình trên các thứ tự thay thế (ví dụ phân rã kiểu Shapley). Trong mọi trường hợp, đây là **đóng góp số học**, chưa phải bằng chứng rằng “lượng truy cập gây ra mất 40 triệu” theo nghĩa nhân quả.

### 5.2. Đào sâu nhánh tỷ lệ hoàn tất bằng funnel

Dùng thêm số phiên đi qua từng bước, với quy tắc mỗi phiên được tính **tối đa một lần tại mỗi bước**, tiến trình có thứ tự và một đơn hoàn tất luôn đi qua các bước trước:

| Bước | Kỳ A | Kỳ B |
|---|---:|---:|
| Phiên đủ điều kiện | 50.000 | 48.000 |
| Phiên xem chi tiết thiết bị | 20.000 | 19.200 |
| Phiên bắt đầu đặt thuê | 4.000 | 3.600 |
| Đơn thuê hoàn tất | 2.000 | 1.800 |

Suy ra:

| Tỷ lệ chuyển bước | Kỳ A | Kỳ B | Chênh lệch |
|---|---:|---:|---:|
| Xem chi tiết / phiên đủ điều kiện | 40,00% | 40,00% | 0,00 điểm phần trăm |
| Bắt đầu đặt / phiên xem chi tiết | 20,00% | 18,75% | **−1,25 điểm phần trăm** |
| Hoàn tất / phiên bắt đầu đặt | 50,00% | 50,00% | 0,00 điểm phần trăm |

Như vậy, trong cây funnel, phần thay đổi của tỷ lệ hoàn tất từ 4,00% xuống 3,75% được **định vị tại bước xem chi tiết → bắt đầu đặt**. Phép kiểm tra:

\[
0{,}40 \times 0{,}20 \times 0{,}50 = 0{,}04,
\qquad
0{,}40 \times 0{,}1875 \times 0{,}50 = 0{,}0375.
\]

Đây là **phát hiện mô tả có thể kiểm chứng**. Nó giúp thu hẹp nơi cần điều tra; không đủ để kết luận nút đặt thuê, giá hay tồn kho là nguyên nhân.

### 5.3. Từ điểm bất thường đến giả thuyết có thể bác bỏ

Có thể dùng bảng dưới đây để tách từng nhánh thành một yêu cầu phân tích cụ thể.

| Mã | Giả thuyết cần kiểm chứng | Chỉ số/dữ liệu | Cách kiểm chứng bước đầu | Điều kiện cần lưu ý |
|---|---|---|---|---|
| H1 | Số phiên giảm chủ yếu ở kênh trả phí | Phiên theo nguồn chính và ngày; ngân sách, lượt hiển thị, lượt nhấp | Phân rã **48.000 so với 50.000** phiên theo cùng quy tắc nguồn; đối chiếu thay đổi ngân sách | Cơ cấu ngày/chiến dịch, gắn nhãn nguồn và tracking |
| H2 | Tình trạng không có lịch trống liên quan đến việc ít bắt đầu đặt hơn | Khả dụng sản phẩm tại thời điểm xem, ngày thuê mong muốn, event bắt đầu đặt | So sánh tỷ lệ xem → bắt đầu theo trạng thái sẵn hàng, loại sản phẩm và thời gian | Khác biệt nhu cầu và phân khúc có thể gây nhiễu |
| H3 | Giá hiển thị hoặc thay đổi giao diện làm ít khách bắt đầu đặt hơn | Lịch sử giá/phụ phí, phiên bản UI, sự kiện xem/bắt đầu đặt | Kiểm tra mốc thay đổi, đối chiếu nhóm và cân nhắc A/B nếu có thể | Trước/sau hoặc tương quan **không tự chứng minh nhân quả** |
| H4 | Giá trị đơn trung bình giảm vì cơ cấu thời lượng thuê thay đổi | Doanh thu/đơn, số ngày thuê, danh mục, mức giá và ưu đãi | Phân rã AOV theo phân khúc thời lượng và cơ cấu đơn | Không cộng giá trị trung bình các nhóm nếu chưa dùng trọng số đơn |
| H5 | Một phần mức giảm là do mất event tracking | Lịch phát hành ứng dụng, nhật ký lỗi, đơn nguồn đối soát | So sánh funnel với hệ thống đơn hàng và log theo phiên bản | Lỗi đo lường phải được xử lý trước khi kết luận hành vi |

Một giả thuyết tốt có **hướng kỳ vọng và khả năng bị bác bỏ**. Ví dụ H2 có thể viết rõ hơn:

> Nếu độ sẵn hàng là cơ chế chủ yếu, mức giảm ở bước xem chi tiết → bắt đầu đặt sẽ tập trung vào các phiên gặp ngày thuê không còn lịch trống, và chỉ số sẵn hàng của những phiên đó sẽ giảm giữa hai kỳ.

Nếu dữ liệu cho thấy độ sẵn hàng không thay đổi và bước funnel vẫn giảm ở các sản phẩm còn lịch, H2 bị suy yếu. Điều đó chưa tự động chứng minh H3: các giả thuyết khác vẫn cần kiểm chứng.

## 6. Quy trình lập issue tree từ câu hỏi kinh doanh

### Bước 1. Viết rõ quyết định cần hỗ trợ

Hỏi: **Ai sẽ quyết định điều gì khi có kết quả?** Ví dụ: “Trưởng nhóm sản phẩm cần biết nên ưu tiên sửa funnel, tăng đầu tư thu hút phiên hay kiểm tra cách định giá để phục hồi doanh thu trong kỳ tới.”

Tránh ghi mục tiêu kiểu “tìm insight” vì không có điều kiện hoàn thành rõ ràng. Nên thống nhất **chỉ số thành công**, phạm vi kinh doanh, chi phí và những chỉ số không được làm xấu đi.

### Bước 2. Chuẩn hóa câu hỏi thành một KPI có định nghĩa

Ghi rõ:

- **Đơn vị phân tích:** phiên, người dùng, đơn, khách thuê hay sản phẩm.
- **Tử số/mẫu số:** thế nào là hoàn tất, đủ điều kiện; khi nào một sự kiện được tính.
- **Thời gian:** múi giờ, độ dài kỳ, giai đoạn ghi nhận và thời gian trễ.
- **Độ bao phủ:** khu vực, nền tảng, kênh, nhóm khách, loại trừ nội bộ/bot.
- **Nguồn dữ liệu và đối soát:** sự kiện tracking khớp với đơn thực tế đến mức nào.

KPI cùng tên nhưng khác định nghĩa sẽ làm cả issue tree mất giá trị. Nếu một phiên có nhiều đơn, cần dùng công thức phù hợp hơn như số phiên × số đơn trung bình/phiên × giá trị trung bình/đơn.

### Bước 3. Chọn cấp đầu tiên có thể kiểm tra bằng logic

Ưu tiên công thức hoặc cách phân vùng rõ ràng. Ví dụ:

- **Đẳng thức tích:** doanh thu = số phiên × tỷ lệ hoàn tất × giá trị/đơn.
- **Đẳng thức tổng:** số đơn = đơn từ khách mới + đơn từ khách quay lại, khi hai nhóm loại trừ nhau và phủ toàn bộ đơn.
- **Phân rã funnel:** tỷ lệ hoàn tất = tích các tỷ lệ chuyển bước, khi quy tắc luồng dữ liệu cho phép.

Không chia quá sâu ngay từ đầu. Hãy dừng lại khi nhánh hiện tại đủ rõ để có dữ liệu kiểm chứng. Chỉ đào sâu thêm nhánh đáng chú ý hoặc nhánh còn chưa giải thích được.

### Bước 4. Kiểm tra MECE và đối soát định lượng

Với cây dạng tổng, phải kiểm tra **tổng nhánh = tổng gốc**; với cây dạng tích, kiểm tra **tích các yếu tố = KPI gốc**. Giữ nhóm “khác/không xác định” khi cần để tránh mất dữ liệu. Không lấy trung bình đơn giản của tỷ lệ ở các nhóm có mẫu số khác nhau; phải tính tỷ lệ gộp từ **tổng tử số / tổng mẫu số**.

Kiểm tra dữ liệu bất thường trước khi giải thích: thiếu event, đếm trùng, thay đổi cách gán nguồn, bot, sự kiện gửi trễ và chênh lệch dữ liệu với hệ thống nghiệp vụ.

### Bước 5. Tạo các giả thuyết khả kiểm

Mỗi giả thuyết nên được diễn đạt dưới mẫu:

**Nếu [cơ chế X] đang xảy ra, thì [chỉ số/nhóm Y] sẽ thể hiện [dấu hiệu Z] trong [phạm vi thời gian/đối tượng]; ngược lại, quan sát [dấu hiệu đối nghịch] sẽ làm giả thuyết kém phù hợp.**

Ví dụ: “Nếu suy giảm doanh thu liên quan đến thiếu lịch trống ở dòng máy ảnh, tỷ lệ có lịch trống và tỷ lệ bắt đầu đặt của dòng máy ảnh sẽ cùng giảm, đặc biệt vào những ngày có nhu cầu cao.”

Phát biểu này hướng dẫn nơi tìm dữ liệu; nó chưa thay thế thiết kế chứng minh nhân quả.

### Bước 6. Biến lá cây thành kế hoạch kiểm chứng

Với từng nhánh được chọn, ghi ít nhất các trường:

| Trường | Câu hỏi cần trả lời |
|---|---|
| **Câu hỏi nhỏ** | Cần xác nhận sự kiện, chênh lệch hay hiệu quả can thiệp nào? |
| **Chỉ số + đơn vị** | Tính từ tử số/mẫu số nào? Đơn vị là %, điểm phần trăm, số đơn hay đồng? |
| **Nguồn dữ liệu** | Bảng sự kiện, dữ liệu đơn, CRM, log vận hành hoặc dữ liệu giá nào? |
| **Phạm vi + phân khúc** | Kỳ nào, người dùng nào, loại thiết bị/nguồn nào? |
| **Phương pháp** | Đối chiếu KPI, phân rã, kiểm định thống kê, dự báo hay thử nghiệm A/B? |
| **Dấu hiệu ủng hộ/bác bỏ** | Quan sát nào giúp tăng hoặc giảm độ tin cậy vào giả thuyết? |
| **Rủi ro suy luận** | Có nhiễu, thiên lệch chọn mẫu, lỗi đo hoặc rò rỉ dữ liệu không? |
| **Người quyết định** | Nếu tìm thấy kết quả, hành động hoặc thử nghiệm tiếp theo là gì? |

Ví dụ đầu ra rõ ràng hơn “kiểm tra giao diện”: “Theo dõi tỷ lệ xem chi tiết → bắt đầu đặt theo phiên bản ứng dụng và nhóm thiết bị trong hai kỳ 28 ngày, xác minh tên event có giữ nguyên, đối chiếu thay đổi cơ cấu khách; nếu còn nghi vấn ảnh hưởng của UI, đề xuất A/B theo người dùng với chỉ số chính là tỷ lệ hoàn tất và chỉ số bảo vệ là tỷ lệ lỗi đặt.”

### Bước 7. Ưu tiên theo giá trị và độ khả thi

Không cần phân tích mọi nhánh cùng mức chi tiết. Nên xếp hạng dựa trên **mức đóng góp hiện quan sát được**, khả năng hành động khi có câu trả lời, độ bất định và chi phí thu thập dữ liệu. Một bảng ưu tiên có thể như sau; các mức đánh giá chỉ là ví dụ, **không phải xác suất đã được ước lượng**:

| Nhánh | Tín hiệu hiện có | Giá trị nếu giải quyết | Khả năng kiểm chứng | Ưu tiên ban đầu |
|---|---|---|---|---|
| Tỷ lệ hoàn tất | Đóng góp −60 triệu đ theo waterfall | Cao | Có dữ liệu funnel | **1** |
| Lượng phiên | Đóng góp −40 triệu đ | Cao | Có nguồn phiên và chi phí kênh | **2** |
| Giá trị/đơn | Đóng góp −36 triệu đ | Trung bình/cao | Có đơn và thời lượng thuê | **3** |
| Kiểm tra tracking | Chưa định lượng | Là điều kiện để tin các kết quả | Có log, đối soát được | **Kiểm tra ngay** |

Kiểm tra tracking là **cổng chất lượng dữ liệu**, nên thường thực hiện trước hoặc đồng thời với phân tích chi tiết; không nên để mức đóng góp ước lượng bằng 0 khiến bỏ qua lỗi đo.

### Bước 8. Tổng hợp phát hiện thành lựa chọn hành động

Một kết luận tốt nên tách ba lớp:

1. **Đã quan sát:** doanh thu giảm 13,6%; ở phép phân bổ đã định nghĩa, tỷ lệ hoàn tất đóng góp −60 triệu đồng; bước xem chi tiết → bắt đầu đặt giảm 1,25 điểm phần trăm.
2. **Chưa xác định:** chưa biết vì sao bước đó giảm; giả thuyết về tồn kho, giao diện, giá và tracking cần kiểm chứng tiếp.
3. **Hành động hợp lý:** đối soát event và dữ liệu đặt thuê, phân tích sẵn hàng/phiên bản/giá, chọn một can thiệp có thể kiểm soát để thử nghiệm nếu mục tiêu là biết tác động nhân quả.

Khi trình bày cho người ra quyết định, giữ đúng ranh giới giữa **phát hiện mô tả**, **khả năng dự đoán** và **tác động nhân quả**.

## 7. Minh họa phân rã với Python

Đoạn mã dưới đây tái tạo phép phân rã số học từ **bảng tổng hợp giả định ở mục 5**. Dữ liệu là số cố định trong ví dụ, không có kết nối đến hệ thống thực tế.

~~~python
import pandas as pd

kpi = pd.DataFrame(
    [
        {"ky": "A", "phien": 50_000, "don": 2_000,
         "doanh_thu": 1_000_000_000},
        {"ky": "B", "phien": 48_000, "don": 1_800,
         "doanh_thu": 864_000_000},
    ]
).set_index("ky")

kpi["ty_le_hoan_tat"] = kpi["don"] / kpi["phien"]
kpi["gia_tri_moi_don"] = kpi["doanh_thu"] / kpi["don"]

# Phải đúng với định nghĩa KPI ở cả hai kỳ.
doanh_thu_tinh_lai = (
    kpi["phien"]
    * kpi["ty_le_hoan_tat"]
    * kpi["gia_tri_moi_don"]
)
assert (doanh_thu_tinh_lai.round() == kpi["doanh_thu"]).all()

a, b = kpi.loc["A"], kpi.loc["B"]
r0 = a["doanh_thu"]
r1 = b["phien"] * a["ty_le_hoan_tat"] * a["gia_tri_moi_don"]
r2 = b["phien"] * b["ty_le_hoan_tat"] * a["gia_tri_moi_don"]
r3 = b["doanh_thu"]

dong_gop = pd.Series({
    "So phien": r1 - r0,
    "Ty le hoan tat": r2 - r1,
    "Gia tri moi don": r3 - r2,
})

assert round(dong_gop.sum()) == round(r3 - r0)
print((dong_gop / 1_000_000).round(1))
# So phien          -40.0
# Ty le hoan tat    -60.0
# Gia tri moi don   -36.0
print(f"Thay doi tong: {(r3 - r0) / 1_000_000:.1f} trieu dong")
# Thay doi tong: -136.0 trieu dong
~~~

Đối với dữ liệu chi tiết, hãy dựng bảng ở **đúng cấp phiên hoặc đơn**, kiểm tra khóa, gộp và đối soát tổng trước khi áp dụng công thức này. Nếu thay đầu vào bằng dữ liệu của doanh nghiệp khác, phải xem lại toàn bộ định nghĩa chỉ số và giả định một phiên tối đa một đơn.

Để kiểm tra nhánh funnel trong ví dụ:

~~~python
funnel = pd.DataFrame(
    [
        {"ky": "A", "phien": 50_000, "chi_tiet": 20_000,
         "bat_dau": 4_000, "hoan_tat": 2_000},
        {"ky": "B", "phien": 48_000, "chi_tiet": 19_200,
         "bat_dau": 3_600, "hoan_tat": 1_800},
    ]
).set_index("ky")

assert (
    (funnel["phien"] >= funnel["chi_tiet"])
    & (funnel["chi_tiet"] >= funnel["bat_dau"])
    & (funnel["bat_dau"] >= funnel["hoan_tat"])
).all()

ty_le = pd.DataFrame({
    "xem_chi_tiet": funnel["chi_tiet"] / funnel["phien"],
    "bat_dau_dat": funnel["bat_dau"] / funnel["chi_tiet"],
    "hoan_tat_dat": funnel["hoan_tat"] / funnel["bat_dau"],
})
print((ty_le * 100).round(2))
#     xem_chi_tiet  bat_dau_dat  hoan_tat_dat
# A           40.0        20.00          50.0
# B           40.0        18.75          50.0
~~~

Các đoạn mã giúp **tái tạo phép tính và rà soát nhất quán số liệu**. Chúng không kiểm định được các giả thuyết về nguyên nhân từ dữ liệu tổng hợp có sẵn.

## 8. Các lỗi thường gặp khi dùng issue tree

| Lỗi | Tại sao nguy hiểm | Cách sửa |
|---|---|---|
| Bắt đầu bằng giải pháp “phải thay nút đặt” | Chốt nguyên nhân trước khi xem dữ liệu | Bắt đầu bằng KPI, phân rã rồi mới nêu giả thuyết |
| Trộn “nguồn truy cập”, “khách mới”, “mobile” thành các nhánh cộng được | Các nhóm giao nhau, tổng bị đếm trùng | Chia một chiều MECE, dùng các chiều khác như lát cắt |
| Cộng tỷ lệ ở các nhóm hoặc lấy trung bình không trọng số | Làm sai tỷ lệ gộp | Tính từ tổng tử số/mẫu số hoặc dùng trọng số đúng |
| Viết cây chỉ có nhánh quen thuộc | Bỏ sót nhóm “khác”, lỗi đo lường và phân khúc nhỏ | Kiểm tra tổng gốc, tạo nhánh dư nếu cần |
| Càng nhiều tầng càng tốt | Cây lớn, tốn công nhưng nhiều lá không kiểm chứng được | Dừng ở điểm có số liệu, người phụ trách và câu hỏi rõ |
| Coi waterfall là phân tích nhân quả | Đóng góp số học phụ thuộc cách phân bổ và không kiểm soát nhiễu | Gọi là phân rã KPI; dùng thử nghiệm/thiết kế phù hợp nếu hỏi “do X” |
| Chọn nhánh có biểu đồ đẹp hoặc tương quan cao | Dễ bỏ qua tác động, độ bất định và khả năng hành động | Ưu tiên theo tác động quan sát, khả kiểm và giá trị quyết định |
| Bỏ qua tác động ngoài KPI chính | Tăng chuyển đổi nhưng tăng hủy đơn, hoàn tiền, khiếu nại | Xác định trước các chỉ số bảo vệ |

## 9. Bài tập thực hành

### Đề bài

Sử dụng **dữ liệu giả định trong mục 5** và các khái niệm đã học. Không cần truy cập dữ liệu bên ngoài.

1. **Xác định cấu trúc:** hãy ghi công thức phân rã doanh thu thành ba yếu tố và nói vì sao ba yếu tố này chưa phải ba “nguyên nhân” độc lập.
2. **Tính toán:** kỳ B giảm bao nhiêu triệu đồng và bao nhiêu phần trăm doanh thu so với kỳ A? Tỷ lệ hoàn tất giảm bao nhiêu điểm phần trăm?
3. **Khoanh vùng:** dựa vào bảng funnel, bước nào có tỷ lệ chuyển đổi thay đổi? Nêu một giả thuyết giải thích và một quan sát có thể làm giả thuyết đó kém phù hợp.
4. **Sửa lỗi MECE:** một đồng nghiệp chia phiên thành “quảng cáo”, “mobile”, “khách mới” và muốn cộng số phiên ba nhóm. Giải thích vấn đề và đề xuất cách chia có thể đối soát.
5. **Thiết kế kiểm chứng:** người quản lý hỏi: “Nếu hiển thị thông tin lịch trống sớm hơn trên trang chi tiết, tỷ lệ hoàn tất có tăng không?” Đây là câu hỏi mô tả, dự đoán hay nhân quả? Đề xuất đối chứng, chỉ số chính và ít nhất một chỉ số bảo vệ.

### Gợi ý tự đối chiếu

1. \(R = S \times C \times AOV\), với \(S\) là phiên đủ điều kiện, \(C\) là tỷ lệ hoàn tất, \(AOV\) là giá trị trung bình/đơn. Đây là một đẳng thức theo định nghĩa; cùng một yếu tố thực tế có thể tác động nhiều thành phần.
2. Doanh thu giảm **136 triệu đồng**, tức **13,6%**. Tỷ lệ hoàn tất giảm **0,25 điểm phần trăm** từ 4,00% xuống 3,75% (giảm tương đối 6,25%).
3. Bước **xem chi tiết → bắt đầu đặt** giảm từ 20% xuống 18,75%. Ví dụ giả thuyết là giảm khả dụng lịch thuê; nếu khả dụng giữ nguyên trong nhóm so sánh tương đồng, dữ liệu ít ủng hộ giả thuyết này hơn. Vẫn phải kiểm tra nhiễu và tracking.
4. Một phiên có thể là quảng cáo + mobile + khách mới, nên ba nhánh bị trùng. Có thể chọn **nguồn chính** gồm quảng cáo trả phí, tìm kiếm tự nhiên, trực tiếp và khác/không xác định; sau đó phân tích thêm thiết bị hoặc khách mới/quay lại trong từng nguồn.
5. Đây là câu hỏi **nhân quả**. Có thể phân ngẫu nhiên người dùng đủ điều kiện thành nhóm giao diện hiện tại và nhóm hiển thị lịch trống sớm, cố định thời gian đo và phân tích theo nhóm được gán. Chỉ số chính: tỷ lệ người dùng hoặc phiên hoàn tất đặt thuê (định nghĩa trước, nhất quán với đơn vị phân nhóm). Chỉ số bảo vệ: hủy đơn, lỗi đặt, hoàn tiền hoặc mức độ hài lòng; theo dõi rủi ro ảnh hưởng chéo giữa các nhóm.

## 10. Checklist trước khi bàn giao issue tree

- [ ] Đã ghi rõ **quyết định kinh doanh** và KPI cần hỗ trợ.
- [ ] Phạm vi đối tượng, đơn vị, nguồn dữ liệu và thời gian được định nghĩa.
- [ ] Các nhánh đẳng thức cộng/nhân lại **khớp KPI gốc**.
- [ ] Các nhóm cần cộng được là **MECE** hoặc đã nêu rõ ngoại lệ.
- [ ] Phát hiện mô tả, giả thuyết và khẳng định nhân quả được **tách bạch**.
- [ ] Mỗi nhánh được ưu tiên đều có dữ liệu, phép kiểm chứng và dấu hiệu phản chứng.
- [ ] Đã đối soát dữ liệu, kiểm tra thiếu/trùng, thay đổi tracking và sai lệch cơ cấu.
- [ ] Có thứ tự ưu tiên, người ra quyết định và chỉ số bảo vệ phù hợp.

**Ghi nhớ:** issue tree là bản đồ của câu hỏi và các phép kiểm chứng, không phải bản án về nguyên nhân. Cây có ích khi mỗi nhánh đưa nhóm phân tích tiến gần hơn tới một **kết luận đo được, giới hạn rõ ràng và hành động có căn cứ**.
