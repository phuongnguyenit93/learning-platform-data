# Kiểm định tỷ lệ và chi-square cho dữ liệu phân loại

## 1. Từ câu hỏi kinh doanh đến kiểm định dữ liệu phân loại

Trong **DATA_ANALYTICS**, nhà phân tích thường phải trả lời các câu hỏi như: “Tỷ lệ hoàn tất checkout trên App có khác Web không?”, “Loại vấn đề khách hàng gặp phải có liên quan đến kênh sử dụng không?” hoặc “Cơ cấu phản hồi khảo sát có khác phân bố kỳ vọng không?”. Những dữ liệu này thuộc nhóm **phân loại (categorical)**: hoàn tất/chưa hoàn tất, App/Web, nhóm lý do, mức hài lòng được phân nhóm.

Một bảng phần trăm và một biểu đồ cột có thể cho thấy khác biệt, nhưng **khác biệt quan sát được chưa mặc nhiên là bằng chứng rằng tỷ lệ trong quần thể khác nhau**. Kiểm định giả thuyết đặt quan sát vào một mô hình biến động lấy mẫu, giúp đánh giá kết quả có khó xảy ra đến đâu nếu giả thuyết không có khác biệt là đúng.

Hai nhóm công cụ quan trọng trong bài:

- **Kiểm định tỷ lệ:** kiểm tra một tỷ lệ so với mốc giả định hoặc so **hai tỷ lệ độc lập**. Với mẫu đủ lớn, kiểm định z là một xấp xỉ phổ biến; với dữ liệu nhị phân một mẫu hoặc ô nhỏ, các phương pháp exact có thể phù hợp hơn.
- **Kiểm định chi-square (χ²):** so sánh **tần số quan sát** với tần số kỳ vọng. Pearson chi-square dùng để kiểm tra **độc lập/đồng nhất phân bố** trong bảng chéo, hoặc **goodness-of-fit** với một phân bố đã giả định.

Mục đích không chỉ tìm p-value nhỏ. Một kết quả hữu ích cho doanh nghiệp cần giữ được **tử số, mẫu số, kích thước hiệu ứng, khoảng tin cậy, điều kiện áp dụng, sai lệch dữ liệu và giới hạn suy luận nhân quả**.

Sau bài học, bạn có thể:

1. Chọn giữa kiểm định một tỷ lệ, hai tỷ lệ, bảng 2×2, bảng nhiều nhóm và goodness-of-fit.
2. Tính tay thống kê z và Pearson χ² với một ví dụ có thể đối soát.
3. Hiểu quan hệ \(z^2=\chi^2\) trong **bảng 2×2, hai nhóm độc lập, Pearson không hiệu chỉnh liên tục**.
4. Diễn giải p-value cùng **risk difference, risk ratio, odds ratio** và khoảng tin cậy.
5. Biết khi nào cần Fisher exact, mô hình có điều chỉnh, hoặc phương pháp xét thiết kế cụm/trọng số.
6. Dùng Python hoặc R tính kiểm định mà không biến liên hệ thống kê thành kết luận nhân quả.

## 2. Xác định đúng đơn vị quan sát và mẫu số trước phép thử

Tình huống giả định xuyên suốt: một nền tảng đặt thuê muốn biết tỷ lệ **checkout được xác nhận trong 24 giờ** có khác giữa App và Web hay không.

| Thành phần | Quy ước minh họa |
| --- | --- |
| Câu hỏi | Tỷ lệ checkout confirmed trong 24 giờ của App có khác Web? |
| Biến kết quả | converted_24h = yes/no, xác định sau khi đã đủ 24 giờ theo dõi |
| Biến phân nhóm | channel = App hoặc Web tại thời điểm bắt đầu checkout |
| Đơn vị phân tích | **Một checkout hợp lệ duy nhất**, không phải một event hay payment attempt |
| Điều kiện dữ liệu | Nguồn checkout và confirmed đã được xác nhận COMPLETE, không có nhãn đang chờ |
| Độc lập trong bài | Giả định mỗi khách chỉ có một checkout và mỗi quan sát được lấy độc lập theo cơ chế đang xét |
| So sánh | Hai nhóm không chồng lấn, cùng định nghĩa kết quả và thời gian quan sát |
| Giới hạn | App/Web là kênh người dùng có thể tự chọn; **không phải nhóm ngẫu nhiên hóa A/B** |

Nếu một khách tạo nhiều checkout thì các kết quả có thể tương quan. Nếu một checkout có ba event confirmed được gửi lại, phải tính **một checkout đã confirmed**, không phải ba “thành công”. Nếu hôm nay có checkout chưa đủ 24 giờ, không được tự đánh dấu no.

**Kiểm định đúng công thức trên dữ liệu sai grain vẫn cho kết luận sai.** Vì vậy xác nhận một dòng/đối tượng, thời điểm chốt, mức thiếu và cơ chế lấy mẫu là bước bắt buộc trước thống kê.

## 3. Bản đồ lựa chọn phép kiểm định

| Câu hỏi | Dữ liệu cần | Lựa chọn ban đầu | Điều kiện/cảnh báo |
| --- | --- | --- | --- |
| Tỷ lệ yes có khác mốc cố định \(p_0\)? | Một nhóm, số yes và tổng n | Kiểm định một tỷ lệ z hoặc **exact binomial** | Mốc \(p_0\) phải có nghĩa; nếu mốc là một mẫu lịch sử thì không nên coi không có sai số |
| Tỷ lệ App và Web có khác? | Hai nhóm độc lập, yes/no | **Two-proportion z-test** | Tần số kỳ vọng đủ lớn, quan sát độc lập |
| Kênh và kết quả yes/no có liên hệ? | Bảng 2×2 | **Pearson χ² độc lập** | Với cùng giả định, không hiệu chỉnh liên tục thì χ² = z² |
| Hai kênh có phân bố lý do khác nhau? | Bảng 2×k | **Pearson χ² độc lập/đồng nhất** | Nhìn tần số kỳ vọng từng ô và số quan sát |
| Tần số ở k nhóm có khớp tỷ trọng giả định? | Một biến với k nhóm và xác suất kỳ vọng | **χ² goodness-of-fit** | Xác suất kỳ vọng phải được xác định đúng; df phụ thuộc số tham số được ước lượng |
| Bảng 2×2 có số lượng rất ít/ô kỳ vọng thấp? | Bảng 2×2 | **Fisher exact** hoặc phương pháp chính xác phù hợp | Diễn giải theo điều kiện trên tổng biên; không tự coi mọi phương pháp exact giống nhau |
| Dữ liệu cặp trước/sau trên cùng người? | Hai kết quả nhị phân ghép cặp | **McNemar** | Không dùng z/χ² độc lập như hai nhóm khác người |
| Có nhiều yếu tố gây nhiễu hoặc cụm? | Dữ liệu cá thể và cấu trúc thiết kế | Logistic regression, GEE, hoặc survey-adjusted test | Cần đúng thiết kế và mục tiêu, không sửa được mọi vấn đề nhân quả |

**Pearson χ² có nhiều cách dùng:** goodness-of-fit là một biến so với phân bố lý thuyết; độc lập/homogeneity là bảng chéo hai biến phân loại hoặc hai quần thể. Tuy cùng dùng thống kê dạng tổng bình phương sai khác, **giả thuyết không và bậc tự do không giống nhau**.

## 4. Ví dụ chính: bảng 2×2 App/Web và checkout confirmed

Bộ dữ liệu sau là **giả định phục vụ học tập**, độc lập với các bài tập ở phần sau; các checkout đã đủ cửa sổ 24 giờ và được đối soát.

| Kênh | Confirmed trong 24 giờ (yes) | Chưa confirmed (no) | Tổng checkout | Tỷ lệ yes |
| --- | ---: | ---: | ---: | ---: |
| **App** | **80** | 120 | **200** | **40,00%** |
| **Web** | **50** | 150 | **200** | **25,00%** |
| **Tổng** | **130** | **270** | **400** | **32,50%** |

Các phép đối soát ban đầu:

- Tổng hàng App: \(80+120=200\); Web: \(50+150=200\).
- Tổng cột yes: \(80+50=130\); no: \(120+150=270\).
- Tổng cộng \(130+270=400\), khớp \(200+200=400\).
- Tỷ lệ App \(\widehat p_A=80/200=0{,}40\); Web \(\widehat p_W=50/200=0{,}25\).
- Chênh lệch tuyệt đối quan sát là **15 điểm phần trăm (đpt)**, không phải “15%”: \(40\%-25\%=15\) đpt.

Đây là **400 checkout**, không phải 400 khách hàng mặc định. Giả định một checkout/khách trong ví dụ giúp minh họa phép kiểm định độc lập; một hệ thống có nhiều checkout/khách cần kiểm tra phụ thuộc dữ liệu trước khi áp dụng.

## 5. Phát biểu giả thuyết, mức ý nghĩa và hướng kiểm định

Gọi \(p_A\) và \(p_W\) là tỷ lệ xác nhận trong **quần thể mục tiêu** tương ứng với App và Web theo cơ chế lấy mẫu phù hợp.

Với câu hỏi “có **khác** hay không”:

\[
H_0:p_A=p_W,\qquad
H_1:p_A\neq p_W.
\]

Đây là **kiểm định hai phía**. Nếu từ trước khi thu thập/phân tích dữ liệu đã có giả thuyết có cơ sở rằng App **cao hơn** Web, có thể đặt \(H_1:p_A>p_W\) và dùng kiểm định một phía. **Không đổi thành một phía sau khi thấy App đang cao hơn** chỉ để p-value nhỏ đi.

Các thành phần cần xác định trước:

1. **Mức ý nghĩa \(\alpha\)**, ví dụ 0,05, là ngưỡng kiểm soát xác suất sai lầm loại I dưới giả định kiểm định phù hợp.
2. **Đơn vị phân tích và cơ chế lấy mẫu:** đảm bảo độc lập hoặc có phương pháp sửa phụ thuộc.
3. **Một hay hai phía:** chọn dựa vào câu hỏi kinh doanh và kế hoạch phân tích.
4. **Chỉ số chính và số phép thử:** tránh sau khi xem dữ liệu mới chọn cặp nhóm cho kết quả hấp dẫn.
5. **Ngưỡng ý nghĩa kinh doanh:** chênh lệch 1 đpt hay 5 đpt có đáng hành động không, độc lập với p-value.

**Sai lầm loại I:** bác bỏ H0 khi H0 thực sự đúng. **Sai lầm loại II:** không bác bỏ H0 khi có một khác biệt thực thuộc phương án đối lập. **Power** là khả năng phát hiện một hiệu ứng được chỉ định khi hiệu ứng đó tồn tại, dưới mô hình thiết kế và giả định đã chọn.

## 6. Kiểm định z cho hai tỷ lệ độc lập: tính tay

Dưới \(H_0:p_A=p_W\), ước lượng tỷ lệ chung **pooled**:

\[
\widehat p_{\mathrm{pool}}
=\frac{x_A+x_W}{n_A+n_W}
=\frac{80+50}{200+200}
=\frac{130}{400}=0{,}325.
\]

Sai số chuẩn **dưới giả thuyết không** cho chênh lệch hai tỷ lệ:

\[
SE_{H_0} =
\sqrt{\widehat p_{\mathrm{pool}}
(1-\widehat p_{\mathrm{pool}})
\left(\frac1{n_A}+\frac1{n_W}\right)}.
\]

Với dữ liệu của bài:

\[
SE_{H_0}
=\sqrt{0{,}325\times0{,}675
\times\left(\frac1{200}+\frac1{200}\right)}
=\sqrt{0{,}00219375}
\approx0{,}04684.
\]

Thống kê kiểm định:

\[
z=
\frac{\widehat p_A-\widehat p_W}{SE_{H_0}}
=\frac{0{,}40-0{,}25}{0{,}04684}
\approx\boxed{3{,}20}.
\]

Với phân phối chuẩn và kiểm định hai phía:

\[
p\text{-value}=2P(Z\ge |3{,}20|)
\approx\boxed{0{,}00136}.
\]

Với \(\alpha=0{,}05\), p-value nhỏ hơn mức ý nghĩa; **bác bỏ \(H_0\)** trong khuôn khổ mô hình lấy mẫu và giả định kiểm định. Dữ liệu cung cấp bằng chứng về **khác biệt tỷ lệ App/Web trong quần thể tương ứng**, nhưng chưa chứng minh sử dụng App **gây** tăng tỷ lệ confirmed.

**Lưu ý:** SE sử dụng tỷ lệ pooled ở trên dành cho **kiểm định H0 hai tỷ lệ bằng nhau**; khi xây khoảng tin cậy cho chênh lệch, không nhất thiết dùng chính SE này. Việc dùng sai SE khiến khoảng tin cậy và phép thử không còn tương ứng với phương pháp đã công bố.

## 7. Pearson chi-square trên bảng 2×2

Kiểm định Pearson χ² độc lập hỏi: **trong quần thể theo thiết kế lấy mẫu, channel và converted_24h có độc lập không?**

Dưới giả thuyết độc lập, tần số kỳ vọng trong ô \((i,j)\):

\[
E_{ij}=
\frac{(\text{tổng hàng }i)(\text{tổng cột }j)}{N}.
\]

Với tổng hàng của mỗi kênh bằng 200, tổng cột yes = 130, no = 270, \(N=400\):

| Kênh | Yes quan sát | Yes kỳ vọng | No quan sát | No kỳ vọng |
| --- | ---: | ---: | ---: | ---: |
| App | 80 | **65** | 120 | **135** |
| Web | 50 | **65** | 150 | **135** |

Mọi ô kỳ vọng đều lớn hơn 5, nên **xấp xỉ χ² phù hợp ở khía cạnh tần số ô** trong ví dụ (còn cần độc lập và cơ chế lấy mẫu phù hợp).

Thống kê Pearson:

\[
\chi^2=\sum_{i,j}\frac{(O_{ij}-E_{ij})^2}{E_{ij}}.
\]

Thay số:

\[
\begin{aligned}
\chi^2
&=\frac{(80-65)^2}{65}
+\frac{(120-135)^2}{135}\\
&\quad+\frac{(50-65)^2}{65}
+\frac{(150-135)^2}{135}\\
&=2\left(\frac{225}{65}+\frac{225}{135}\right)
=\boxed{10{,}2564}.
\end{aligned}
\]

Bậc tự do của bảng \(r\times c\):

\[
df=(r-1)(c-1)=(2-1)(2-1)=1.
\]

Từ phân phối χ² với 1 bậc tự do, **p ≈ 0,00136**. Kết quả này trùng với kiểm định z hai tỷ lệ ở mục 6 vì:

\[
\boxed{\chi^2_{\mathrm{Pearson,\ 2\times2}}=z_{\mathrm{pooled}}^2}
\]

**khi hai nhóm độc lập, cùng dữ liệu, không dùng hiệu chỉnh liên tục Yates và dùng phép kiểm định Pearson thông thường**. χ² không mang dấu, trong khi z có dấu của chênh lệch \(p_A-p_W\). Bảng tỷ lệ mới cho biết hướng và độ lớn.

**Đừng nhầm:** chi-square chỉ đo mức không phù hợp với giả thuyết độc lập/đồng nhất; nó **không tự cho biết** App cao hơn bao nhiêu, liệu chênh lệch có quan trọng hay nhóm nào góp phần nhiều nhất khi bảng có nhiều cột.

## 8. Với bảng lớn hơn 2×2: chi-square cho phân bố nhiều loại

Giả sử một **bộ khảo sát giả định độc lập** hỏi mỗi người chọn **một nguyên nhân chính** gây khó khăn trong quá trình đặt thuê. Có **200 phản hồi hợp lệ**, mỗi người đúng một lựa chọn trong ba loại:

| Kênh | Giá/chi phí | Các bước quy trình | Kỹ thuật | Tổng |
| --- | ---: | ---: | ---: | ---: |
| App | **30** | **50** | **20** | **100** |
| Web | **50** | **30** | **20** | **100** |
| **Tổng** | **80** | **80** | **40** | **200** |

Đây là dữ liệu **khác** với 400 checkout của mục 4, không được cộng chung hoặc dùng số mẫu của ví dụ chính.

H0: **phân bố ba loại khó khăn không khác giữa App và Web** (hoặc hai biến độc lập, tùy thiết kế lấy mẫu). H1: ít nhất một tỷ lệ danh mục khác.

Tần số kỳ vọng của mỗi kênh:

\[
E_{\mathrm{Giá}}=100\times80/200=40,\quad
E_{\mathrm{Quy\ trình}}=40,\quad
E_{\mathrm{Kỹ\ thuật}}=20.
\]

Các ô kỳ vọng ≥20. Thống kê:

\[
\chi^2=
2\left(\frac{(30-40)^2}{40}
+\frac{(50-40)^2}{40}
+\frac{(20-20)^2}{20}\right)
=\boxed{10}.
\]

Với \(df=(2-1)(3-1)=2\), **p ≈ 0,00674**. Dữ liệu cho bằng chứng rằng **cơ cấu loại khó khăn** giữa App và Web khác nhau theo mô hình kiểm định, nhưng không có một “tỷ lệ thành công” duy nhất để diễn giải như trong bảng 2×2.

### Sau kiểm định tổng thể, kiểm tra ô nào khác?

- So tỷ trọng theo hàng: App có 30% vấn đề về giá, 50% về quy trình, 20% kỹ thuật; Web lần lượt 50%, 30%, 20%.
- Xem **residual** trong các ô để nhận diện phần đóng góp của danh mục, ví dụ App–Giá thấp hơn kỳ vọng 10 phản hồi.
- Nếu tiến hành kiểm định hậu nghiệm cho từng cặp/ô, phải xét **multiple testing**; không coi p của kiểm định tổng thể là p của mọi cặp riêng lẻ.
- Xem lại thiết kế hỏi khảo sát và nonresponse: tỷ lệ phân bố chỉ áp dụng cho **những người có câu trả lời hợp lệ** theo cơ chế lấy mẫu.

Một kích thước liên hệ thường dùng là **Cramér's V**:

\[
V=\sqrt{\frac{\chi^2}{N\min(r-1,c-1)}}
=\sqrt{\frac{10}{200\times1}}
\approx\boxed{0{,}224}.
\]

V nằm trong khoảng 0–1 theo công thức này; **không có một ngưỡng “nhỏ/vừa/lớn” phổ quát** phù hợp mọi ngành, số chiều và quyết định. Với bảng 2×3, còn cần xem tỷ trọng cụ thể từng danh mục để đánh giá ý nghĩa vận hành.

## 9. Chi-square goodness-of-fit: một biến so với phân bố kỳ vọng

Một tình huống khác: doanh nghiệp giả định rằng phân bố ba loại vấn đề **trong cùng một nhóm khách** phải là **50% giá, 30% quy trình, 20% kỹ thuật**, dựa trên một chuẩn được định nghĩa độc lập. Khảo sát **giả định độc lập với cả hai bộ dữ liệu trước** có 100 câu trả lời: **45, 35, 20**.

| Loại | Quan sát \(O_i\) | Tỷ trọng H0 | Kỳ vọng \(E_i=100p_i\) |
| --- | ---: | ---: | ---: |
| Giá | 45 | 50% | 50 |
| Quy trình | 35 | 30% | 30 |
| Kỹ thuật | 20 | 20% | 20 |
| **Tổng** | **100** | **100%** | **100** |

Goodness-of-fit kiểm tra:

\[
H_0:(p_1,p_2,p_3)=(0{,}5,0{,}3,0{,}2).
\]

Thống kê:

\[
\chi^2=\frac{(45-50)^2}{50}
+\frac{(35-30)^2}{30}
+\frac{(20-20)^2}{20}
=\frac{4}{3}\approx1{,}3333.
\]

Nếu ba tỷ trọng kỳ vọng được **xác định trước hoàn toàn** và không ước lượng tham số từ chính mẫu, \(df=3-1=2\). Ta được **p ≈ 0,5134**, chưa đủ bằng chứng bác bỏ H0 ở mức 5%. **Không bác bỏ** không có nghĩa “chứng minh phân bố đúng chính xác” hoặc “đạt tương đương kinh doanh”.

Nếu xác suất kỳ vọng được **ước lượng từ cùng dữ liệu** hoặc chịu ràng buộc thêm, số bậc tự do có thể cần điều chỉnh; không tự lấy \(k-1\) bất kể cách xác định mốc chuẩn. Và nếu mốc 50/30/20 bắt nguồn từ **một khảo sát khác có sai số lấy mẫu**, so sánh hai phân bố bằng phương pháp hai mẫu sẽ phù hợp hơn là coi mốc là hằng số chắc chắn.

## 10. P-value không phải là kích thước hiệu ứng

**P-value** là xác suất, **nếu H0 và các giả định của phép thử đúng**, thu được thống kê kiểm định ít nhất cực đoan như quan sát theo quy tắc của phép thử. Nó **không** phải:

- Xác suất H0 đúng.
- Xác suất doanh nghiệp sẽ tăng trưởng nếu chuyển toàn bộ người dùng sang App.
- Xác suất số liệu “do ngẫu nhiên” theo nghĩa mọi khác biệt đều vô nghĩa.
- Kích thước hoặc tầm quan trọng thương mại của chênh lệch.

Ở ví dụ chính, chênh lệch có nhiều cách đo:

| Thước đo | Công thức | Giá trị | Cách hiểu |
| --- | --- | --- | --- |
| **Risk difference / chênh lệch tuyệt đối** | \(p_A-p_W\) | **0,15 = 15 đpt** | App cao hơn Web 15 điểm phần trăm |
| **Risk ratio (RR)** | \(p_A/p_W\) | **1,60** | Tỷ lệ App bằng 1,6 lần tỷ lệ Web |
| **Odds ratio (OR)** | \((80/120)/(50/150)\) | **2,00** | Odds confirmed của App gấp đôi Web |
| **Pearson χ²** | Tổng \((O-E)^2/E\) | **10,2564** | Độ lệch so với độc lập, không có đơn vị tỷ lệ |
| **P-value hai phía** | Theo χ² df=1 hoặc z hai nhóm | **≈0,00136** | Bằng chứng thống kê chống H0 trong mô hình giả định |

**Odds không phải xác suất.** App có xác suất 0,40 nhưng odds là \(0,40/0,60=2/3\); Web có odds \(0,25/0,75=1/3\). Vì vậy OR = 2 nhưng RR = 1,6. Khi biến cố không hiếm, báo OR là “tỷ lệ tăng gấp đôi” sẽ gây hiểu lầm.

Chênh lệch 15 đpt có thể đáng quan tâm, nhưng phải xem **chi phí, giá trị mỗi checkout, lợi ích có thể thực hiện và bằng chứng nhân quả**. Một p-value nhỏ không tự đề xuất hành động đổi kênh cho mọi người.

## 11. Khoảng tin cậy: chênh lệch và độ bất định

Khi so tỷ lệ, nên báo **ước lượng điểm + khoảng tin cậy** chứ không chỉ p-value. Một xấp xỉ đơn giản cho khoảng chênh lệch khi n khá lớn là **Wald interval không pooled**:

\[
SE_{\mathrm{diff,unpooled}}
=\sqrt{\frac{\widehat p_A(1-\widehat p_A)}{n_A}
+\frac{\widehat p_W(1-\widehat p_W)}{n_W}}.
\]

Thay dữ liệu:

\[
SE_{\mathrm{diff,unpooled}}
=\sqrt{\frac{0{,}40\times0{,}60}{200}
+\frac{0{,}25\times0{,}75}{200}}
=\sqrt{0{,}0021375}\approx0{,}04623.
\]

Khoảng Wald 95% minh họa:

\[
(\widehat p_A-\widehat p_W)
\pm1{,}96SE_{\mathrm{diff,unpooled}}
\approx 0{,}15\pm0{,}0906
\approx\boxed{[0{,}0594;\ 0{,}2406]}.
\]

Tức khoảng **5,94 đến 24,06 điểm phần trăm** cho chênh lệch App − Web, theo xấp xỉ đã nêu.

**Giới hạn:** Wald interval có thể kém đáng tin ở mẫu nhỏ, tỷ lệ gần 0/1 hoặc dữ liệu không độc lập. Trong thực hành, có thể cân nhắc **Wilson interval** cho một tỷ lệ và **Newcombe score interval** cho hiệu hai tỷ lệ, đồng thời chọn cách xử lý thiết kế cụm/trọng số phù hợp. Phép thử pooled trong mục 6 và khoảng Wald unpooled ở mục này dùng **hai ước lượng SE khác nhau vì mục tiêu khác nhau**.

Khoảng tin cậy 95% là thuộc tính của **thủ tục suy luận trên các lần lấy mẫu giả định lặp lại**, không phải tuyên bố theo nghĩa tần suất rằng “tham số cố định có 95% xác suất nằm trong chính khoảng đã nhìn thấy”.

## 12. Khi mẫu nhỏ: Fisher exact và các phép thử thay thế

**Quy tắc tần số kỳ vọng ≥5** ở từng ô là một **heuristic** hữu ích để cảnh giác với Pearson χ², không phải ranh giới toán học tuyệt đối. Khi ô quá ít, bảng rất lệch hoặc số quan sát nhỏ, phân phối χ² xấp xỉ có thể không đủ chính xác.

Ví dụ **độc lập với bộ 400 checkout**:

| Kênh | Yes | No | Tổng |
| --- | ---: | ---: | ---: |
| App | 1 | 9 | 10 |
| Web | 7 | 3 | 10 |
| **Tổng** | **8** | **12** | **20** |

Dưới giả thuyết độc lập, mỗi hàng có yes kỳ vọng **4**, thấp hơn 5. Khi đó:

- **Fisher exact test** cho bảng 2×2 là lựa chọn thường được dùng để kiểm tra liên hệ với mẫu nhỏ, bằng phân phối có điều kiện trên các tổng biên.
- Nêu rõ phép thử **hai phía** và phương pháp tính p-value; với kiểm định exact, định nghĩa “hai phía” có thể khác nhau giữa các phương pháp.
- Báo **số lượng và tỷ lệ** (App 1/10, Web 7/10), không chỉ p-value.
- Nếu mục tiêu là khoảng cho chênh lệch hoặc OR, chọn phương pháp khoảng thích hợp với ô nhỏ; không lấy máy móc Wald interval.

Không có quy tắc “thấy ô nhỏ thì **luôn** Fisher cho mọi bảng”. Bảng nhiều hàng/cột, mô hình điều kiện chọn mẫu khác hoặc cấu trúc phụ thuộc cần phương pháp exact, Monte Carlo hoặc mô hình khác phù hợp.

### Một tỷ lệ với n nhỏ

Nếu chỉ có một nhóm và H0: \(p=p_0\), kiểm định **binomial exact** thường thích hợp hơn z xấp xỉ khi n nhỏ hoặc tỷ lệ gần biên. Kiểm định exact cho một tỷ lệ và **Fisher exact cho bảng 2×2** là hai bài toán khác nhau.

## 13. Kiểm định một tỷ lệ với một mốc giả định đã định nghĩa

Giả sử khảo sát/đo lường muốn hỏi tỷ lệ confirmed của App có khác **30%**, và **30% là mốc giả thuyết được xác định trước, không có sai số lấy mẫu đang cần xét**:

\[
H_0:p_A=0{,}30,\qquad H_1:p_A\neq0{,}30.
\]

Trong bộ giả định chính App có 80/200 = 40%. Với xấp xỉ z của **một tỷ lệ**:

\[
SE_{H_0}=\sqrt{\frac{0{,}30(1-0{,}30)}{200}}
=\sqrt{0{,}00105}\approx0{,}03240,
\]

\[
z=\frac{0{,}40-0{,}30}{0{,}03240}
\approx3{,}086,\qquad
p_{\mathrm{hai\ phía}}\approx0{,}0020.
\]

Đây là **kiểm định một tỷ lệ so với mốc 30%**, **khác** với kiểm định App 40% so Web 25% trong mục 6. Không được lấy p-value của bài toán này rồi dùng làm bằng chứng “App tốt hơn Web”.

Với cùng số lượng yes = 80 và n = 200, **exact binomial test** có thể được tính thay cho z; p-value sẽ không nhất thiết trùng vì một phương pháp chính xác trên phân phối rời rạc, phương pháp còn lại dùng xấp xỉ chuẩn.

Nếu 30% là ước lượng từ một mẫu lịch sử **có cỡ mẫu và sai số riêng**, cần đưa biến động của mẫu lịch sử vào thiết kế so sánh, không đặt 30% như một hằng số đã biết chắc.

## 14. Những giả định phải kiểm tra trước khi tin kiểm định

| Giả định/điều kiện | Câu hỏi kiểm tra | Cách xử lý nếu không đạt |
| --- | --- | --- |
| **Grain đúng** | Một dòng có đại diện đúng một checkout/khách không? | Tổng hợp về khóa nghiệp vụ, không đếm event lặp |
| **Nhóm loại trừ nhau** | Một checkout có thể xuất hiện cả App và Web không? | Xác định kênh theo thời điểm và quy tắc gán nhóm |
| **Kết quả nhất quán** | Yes/no cùng định nghĩa và đủ 24 giờ ở cả hai nhóm? | Loại cohort chưa đủ quan sát hoặc thiết kế censored outcome phù hợp |
| **Lấy mẫu và độc lập** | Có nhiều checkout/khách, theo cửa hàng/địa bàn hoặc theo thời gian? | Dùng cluster-robust SE, GEE, mixed models hoặc survey design đúng |
| **Tần số kỳ vọng** | Ô kỳ vọng quá ít cho χ² xấp xỉ? | Fisher exact hoặc phương pháp thích hợp |
| **Chọn mẫu** | Hai nhóm có được chọn theo cách cho phép suy rộng? | Giới hạn phạm vi, xét trọng số/lấy mẫu không phản hồi |
| **Không có sai số đo lường nghiêm trọng** | Tracking confirmed bị mất ở một kênh? | Audit event, watermark, so reconciliation |
| **Không chọn phép thử theo kết quả** | Đã chọn chiều H1, nhóm và phép thử trước khi thấy p? | Ghi kế hoạch và phân biệt xác nhận với khám phá |
| **Số phép thử** | Đang quét nhiều kênh, tuần, mục khảo sát? | Kiểm soát family-wise error hoặc FDR theo mục tiêu |
| **Giả định mô hình** | Biến nhị phân, nhóm, covariate và sampling design tương thích? | Kiểm tra mô hình thay thế và độ nhạy |

Không có kiểm định nào tự sửa **selection bias, tracking bias, nonresponse hoặc confounding** chỉ vì p-value được tính “đúng”.

## 15. Dữ liệu phân loại có trọng số, cụm và khảo sát

Kiểm định Pearson χ² và z hai tỷ lệ trong ví dụ giả định **quan sát độc lập, không có trọng số thiết kế đặc biệt**. Trong khảo sát thực, người trả lời có thể được chọn theo **tầng, địa bàn/PSU và xác suất khác nhau**, hoặc khách có nhiều checkout cùng người.

Nếu chỉ nhân tần số bằng survey weight rồi đưa bảng có trọng số vào phép **chisq.test** thông thường, phần mềm có thể coi tổng trọng số như số **quan sát độc lập**, làm p-value quá nhỏ và bỏ qua cấu trúc cụm.

Các hướng xử lý:

- Với **khảo sát xác suất phân tầng/cụm/trọng số**, sử dụng phần mềm design-based, chẳng hạn **survey::svychisq** với điều chỉnh Rao–Scott thích hợp, và khai báo strata, PSU, weights, FPC/replicate weights khi có.
- Với **nhiều checkout thuộc một khách**, xác định bài toán thực sự ở cấp checkout hay khách. Có thể dùng logistic regression với **cluster-robust SE**, GEE hoặc mô hình lặp phù hợp.
- Với **A/B test phân bổ theo khách**, đơn vị phân bổ có thể là khách hàng dù kết quả được ghi theo checkout. Không dùng số checkout như số đơn vị độc lập nếu cùng khách tạo nhiều dòng.
- Với **cặp trước/sau trên cùng người**, dùng mô hình hoặc **McNemar** thay vì test độc lập.

**Sửa phương sai cho cụm không tự tạo nhân quả.** Đối chiếu App và Web trong dữ liệu quan sát vẫn có thể bị gây nhiễu bởi nguồn truy cập, loại khách, thị trường, thời gian hoặc giá, ngay cả khi SE đã được tính đúng theo cụm.

## 16. Thiếu dữ liệu, nhóm hiếm và thay đổi cơ cấu

Ba sai lệch phổ biến có thể làm cả bảng lẫn p-value bị hiểu sai:

### 16.1. NULL không tự bằng no

Một checkout **chưa nhận được nhãn** khác với “không confirmed trong 24 giờ” **đã xác minh**. Nếu các checkout của Web đến muộn nhiều hơn App, ép NULL thành no có thể tạo chênh lệch giả. Cần kiểm tra tỷ lệ thiếu và độ trưởng thành (maturity) theo nhóm trước khi tạo bảng 2×2.

### 16.2. Nhóm có ít quan sát

Một danh mục vấn đề hiếm có thể khiến expected count thấp. Gộp nhóm chỉ hợp lý nếu **nội dung nghiệp vụ** cho phép và quy tắc được xác định trước. Gộp sau khi nhìn p-value chỉ để làm phép thử “qua ngưỡng” có thể làm sai mức ý nghĩa.

### 16.3. Simpson's paradox và trọng số nhóm

Tỷ lệ chung có thể đi khác chiều tỷ lệ trong các phân khúc nếu **trọng số phân khúc thay đổi**. Một kiểm định App/Web chung có thể trộn khách mới/cũ, tỉnh thành hoặc thiết bị. Khi EDA cho thấy cơ cấu khác nhau, hãy:

1. Báo bảng tử số/mẫu số theo phân khúc có cơ sở.
2. So chênh lệch trong các phân khúc và tổng thể.
3. Kiểm tra liệu mô hình điều chỉnh hoặc chuẩn hóa cơ cấu có cần thiết.
4. Định nghĩa rõ câu hỏi: hiệu ứng chung, liên hệ có điều kiện hay thay đổi tổng thể?

Không chạy hàng chục kiểm định con rồi chỉ công bố nhóm có p < 0,05. Nghiên cứu phân khúc nên có **kế hoạch hoặc ghi nhãn khám phá** và cách kiểm soát nhiều lần thử.

## 17. Thực hành Python: kiểm định z và Pearson 2×2 trên cùng bảng

Đoạn mã **tự chứa** dưới đây dùng **NumPy, pandas, SciPy và statsmodels**. Các giá trị ví dụ đã được tính tay ở các mục trước; đây là mã để người học tự chạy trong môi trường đã cài thư viện, **không phải mã được thực thi trong quá trình soạn bài**.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency
from statsmodels.stats.proportion import (
    proportions_ztest,
    proportion_confint,
    confint_proportions_2indep,
)

# Một dòng / nhóm; đây là BẢNG TỔNG HỢP từ checkout đủ điều kiện.
summary = pd.DataFrame({
    "channel": ["App", "Web"],
    "yes": [80, 50],
    "no": [120, 150],
})
summary["n"] = summary["yes"] + summary["no"]
summary["rate"] = summary["yes"] / summary["n"]

assert summary["n"].tolist() == [200, 200]
assert summary["yes"].sum() == 130
assert summary["no"].sum() == 270
assert summary["n"].sum() == 400

# H0: tỷ lệ App = tỷ lệ Web; kiểm định hai phía.
z_stat, z_pvalue = proportions_ztest(
    count=summary["yes"].to_numpy(),
    nobs=summary["n"].to_numpy(),
    alternative="two-sided",
)

observed = summary[["yes", "no"]].to_numpy()
# Pearson không hiệu chỉnh liên tục để đối soát z^2.
chi_result = chi2_contingency(observed, correction=False)
chi2_stat = chi_result.statistic
chi_pvalue = chi_result.pvalue
df = chi_result.dof
expected = chi_result.expected_freq

assert df == 1
assert np.allclose(expected, [[65, 135], [65, 135]])
assert np.isclose(z_stat**2, chi2_stat)
assert np.isclose(z_pvalue, chi_pvalue)
assert np.isclose(chi2_stat, 10.256410256410257)

p_app, p_web = summary["rate"].to_numpy()
n_app, n_web = summary["n"].to_numpy()
diff = p_app - p_web
rr = p_app / p_web
odds_ratio = (80 / 120) / (50 / 150)

assert np.isclose(diff, 0.15)
assert np.isclose(rr, 1.6)
assert np.isclose(odds_ratio, 2.0)

# Wald CI của CHÊNH LỆCH: SE không pooled; chỉ là minh họa.
unpooled_se = np.sqrt(
    p_app * (1 - p_app) / n_app
    + p_web * (1 - p_web) / n_web
)
wald_ci = (
    diff - 1.96 * unpooled_se,
    diff + 1.96 * unpooled_se,
)

# Các khoảng score thực hành thường đáng cân nhắc hơn Wald
# khi n nhỏ hoặc tỷ lệ gần 0/1.
app_wilson = proportion_confint(
    80, 200, alpha=0.05, method="wilson"
)
web_wilson = proportion_confint(
    50, 200, alpha=0.05, method="wilson"
)
diff_newcombe = confint_proportions_2indep(
    count1=80, nobs1=200, count2=50, nobs2=200,
    compare="diff", method="newcomb", alpha=0.05
)

print(summary)
print("z / p-value:", z_stat, z_pvalue)
print("Chi-square / df / p-value:", chi2_stat, df, chi_pvalue)
print("Expected counts:", expected)
print("Risk difference / RR / OR:", diff, rr, odds_ratio)
print("Wald 95% CI for difference:", wald_ci)
print("Wilson 95% CI for App and Web:", app_wilson, web_wilson)
print("Newcombe 95% CI for difference:", diff_newcombe)
~~~

**Đọc kết quả:** z ≈ **3,20**, χ² ≈ **10,2564**, p hai phía ≈ **0,00136** và App − Web = **15 đpt**. Các khoảng Wilson/Newcombe là **phương pháp khác**, nên không nhất thiết trùng với khoảng Wald tính tay [5,94; 24,06] đpt.

**Kiểm soát giả định:** bảng input đã được tổng hợp từ checkout đủ điều kiện, không có missing outcome, và ví dụ giả định các checkout độc lập. Nếu nguồn gốc là event có nhiều dòng/checkout, phải xây bảng đúng grain trước khi tạo summary; công cụ thống kê không biết “một khách” có bao nhiêu dòng.

## 18. Python: bảng 2×3, goodness-of-fit và trường hợp số ô nhỏ

Ba ví dụ sau **độc lập với nhau và độc lập với dữ liệu 400 checkout**. Không gộp các bảng vì chúng trả lời các giả thuyết khác nhau.

~~~python
import numpy as np
from scipy.stats import chi2_contingency, chisquare, fisher_exact, binomtest

# A. Hai kênh x ba loại vấn đề: kiểm định độc lập.
issues = np.array([
    [30, 50, 20],  # App: giá, quy trình, kỹ thuật
    [50, 30, 20],  # Web
])
result_23 = chi2_contingency(issues, correction=False)
cramers_v = np.sqrt(
    result_23.statistic
    / (issues.sum() * min(issues.shape[0] - 1, issues.shape[1] - 1))
)
assert result_23.dof == 2
assert np.allclose(result_23.expected_freq, [[40, 40, 20],
                                               [40, 40, 20]])
assert np.isclose(result_23.statistic, 10.0)
assert np.isclose(cramers_v, np.sqrt(0.05))

# B. Goodness-of-fit: quan sát 45/35/20 so tỷ lệ cố định 50/30/20.
observed_gof = np.array([45, 35, 20])
expected_gof = np.array([50, 30, 20])
gof = chisquare(f_obs=observed_gof, f_exp=expected_gof)
assert np.isclose(gof.statistic, 4 / 3)

# C. Bảng 2x2 nhỏ: Fisher exact hai phía.
small = np.array([[1, 9], [7, 3]])
odds_ratio_fisher, p_fisher = fisher_exact(
    small, alternative="two-sided"
)
assert small.sum() == 20

# D. Một tỷ lệ so với p0=30%: exact binomial, KHÔNG PHẢI
# kiểm định hai tỷ lệ App/Web ở ví dụ chính.
binomial_result = binomtest(
    k=80, n=200, p=0.30, alternative="two-sided"
)

print("2x3 chi-square, p, Cramer's V:",
      result_23.statistic, result_23.pvalue, cramers_v)
print("Goodness-of-fit chi-square / p:",
      gof.statistic, gof.pvalue)
print("Fisher odds ratio / p:", odds_ratio_fisher, p_fisher)
print("One-sample exact binomial p:", binomial_result.pvalue)
~~~

Các giá trị kỳ vọng để tự đối chiếu: χ² của bảng 2×3 = **10** (df=2, p ≈ **0,00674**); χ² goodness-of-fit = **4/3** (df=2, p ≈ **0,5134**). Fisher exact và binomial exact được tính trực tiếp khi chạy, không cần đoán p-value từ bảng chi-square.

Đừng dùng p của ví dụ A để nói về tỷ lệ checkout ở ví dụ chính, cũng đừng dùng kết quả goodness-of-fit B để kết luận App/Web có liên quan. **Mỗi bảng có quần thể, biến và H0 riêng.**

## 19. Thực hành R: prop.test, chisq.test và fisher.test

R base có các phép thử thông dụng mà không cần thư viện mở rộng. Đặc biệt, **chisq.test** trên bảng 2×2 có thể áp dụng **Yates continuity correction** mặc định, khiến p khác với kiểm định z không hiệu chỉnh. Để đối soát đúng đẳng thức \(z^2=\chi^2\), ở đây đặt **correct=FALSE**.

~~~r
# A. Cùng bảng 2x2 App/Web của ví dụ chính.
table_22 <- matrix(
  c(80, 120, 50, 150),
  nrow = 2, byrow = TRUE,
  dimnames = list(
    channel = c("App", "Web"),
    converted = c("yes", "no")
  )
)

chi22 <- chisq.test(table_22, correct = FALSE)
two_prop <- prop.test(
  x = c(80, 50),
  n = c(200, 200),
  alternative = "two.sided",
  correct = FALSE
)
stopifnot(
  isTRUE(all.equal(
    unname(chi22$statistic),
    unname(two_prop$statistic)
  ))
)
print(chi22)
print(two_prop)
print(chi22$expected)

# B. Bảng 2x3 riêng: loại vấn đề, một người một câu trả lời.
table_23 <- matrix(
  c(30, 50, 20, 50, 30, 20),
  nrow = 2, byrow = TRUE
)
chi23 <- chisq.test(table_23, correct = FALSE)
stopifnot(abs(unname(chi23$statistic) - 10) < 1e-10)
print(chi23)

# C. Bảng 2x2 ít quan sát: Fisher exact.
small <- matrix(
  c(1, 9, 7, 3), nrow = 2, byrow = TRUE
)
print(fisher.test(small, alternative = "two.sided"))

# D. Một tỷ lệ App so với mốc cố định 30%.
print(binom.test(
  x = 80, n = 200, p = 0.30,
  alternative = "two.sided"
))
~~~

Nếu muốn kiểm tra kết quả theo **thiết kế khảo sát có trọng số/cụm**, R có gói **survey** để khai báo strata/PSU/weights và các phép thử điều chỉnh thích hợp. Không dùng chisq.test thường trên một bảng trọng số đã nhân lên như thể các trọng số là những người độc lập.

## 20. Cỡ mẫu, power và sai lầm khi thử quá nhiều giả thuyết

Một khác biệt **có ý nghĩa kinh doanh** không nhất thiết được phát hiện với n nhỏ; ngược lại, với n cực lớn một chênh lệch rất nhỏ có thể cho p-value nhỏ nhưng ít giá trị vận hành.

Khi thiết kế nghiên cứu so tỷ lệ, nên xác định:

1. **Tỷ lệ baseline** theo nguồn đáng tin hoặc giả định lập kế hoạch.
2. **MDE – minimum detectable effect**, ví dụ cần phát hiện chênh lệch **5 đpt**.
3. **Alpha**, hai phía hay một phía, và **power mục tiêu** (ví dụ 80%).
4. **Tỷ lệ phân bổ mẫu** giữa các nhóm.
5. **Đơn vị ngẫu nhiên hóa/lấy mẫu**, cụm, nonresponse và mức mất dữ liệu.
6. **Số phép thử dự kiến**, nếu theo dõi nhiều KPI hoặc phân khúc.

Một cách tính gần đúng cỡ mẫu **mỗi nhóm** cho hai tỷ lệ độc lập, phân bổ bằng nhau, trong điều kiện xấp xỉ chuẩn:

\[
n \approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+z_{1-\beta}\sqrt{p_1(1-p_1)+p_2(1-p_2)}
\right]^2
}{(p_1-p_2)^2},
\quad
\bar p=\frac{p_1+p_2}{2}.
\]

Đây là **công thức lập kế hoạch xấp xỉ**, chưa tính design effect, điều chỉnh liên tục, kiểm định tuần tự hoặc attrition. Với dữ liệu cụm, không chỉ lấy kết quả n rồi phân đều vào vài cụm: số cụm có thể quyết định phần lớn độ chính xác.

### Thử nghiệm nhiều lần và p-hacking

Nếu kiểm định độc lập 20 giả thuyết thật sự đều đúng ở \(\alpha=0,05\), xác suất có **ít nhất một false positive** là \(1-0,95^{20}\approx64,15\%\) trong mô hình độc lập. Công thức này minh họa rủi ro **nhiều phép thử**, không mặc định mọi kiểm định thực tế độc lập.

- **Bonferroni:** với 5 phép thử thuộc một family và mục tiêu FWER 5%, ngưỡng từng phép thử là **0,05/5 = 0,01**.
- **Benjamini–Hochberg:** kiểm soát **false discovery rate (FDR)** dưới các điều kiện phù hợp; không tương đương kiểm soát xác suất có bất kỳ false positive.
- **Primary metric, đăng ký trước kế hoạch và báo mọi kết quả** giúp tránh chọn hậu nghiệm p-value đẹp nhất.
- Nếu theo dõi dashboard và kiểm định mỗi ngày cho đến khi p<0,05, cần thiết kế **sequential testing/alpha spending** phù hợp; không áp dụng ngây thơ kiểm định một lần nhiều ngày liên tục.

Không tự kết luận “không có hiệu ứng” chỉ vì p≥0,05 trong một nghiên cứu thiếu power. Nếu mục tiêu chứng minh hai tỷ lệ **tương đương** hoặc một phương án **không kém hơn**, cần đặt **equivalence/non-inferiority margin** và phương pháp kiểm định riêng.

## 21. Chuyển kết quả kiểm định thành thông tin ra quyết định

Một báo cáo nên tách **quan sát**, **phương pháp suy luận**, **giới hạn** và **việc cần làm tiếp**.

### Mẫu trình bày cho ví dụ App/Web

**Quan sát.** Trong 400 checkout hợp lệ đã đủ 24 giờ quan sát, App có **80/200 = 40%** confirmed; Web có **50/200 = 25%**. Chênh lệch quan sát là **+15 đpt** (App trừ Web).

**Suy luận thống kê.** Với giả định hai nhóm độc lập, cùng định nghĩa kết quả và đủ điều kiện Pearson, kiểm định hai tỷ lệ z/χ² Pearson 2×2 không hiệu chỉnh cho **z ≈ 3,20**, **χ² ≈ 10,26**, **df=1**, **p≈0,00136**. Khoảng Wald 95% minh họa của chênh lệch là **[+5,94; +24,06] đpt**; có thể dùng khoảng score tốt hơn trong triển khai.

**Diễn giải.** Kết quả là bằng chứng về **khác biệt tỷ lệ**, không tự chứng minh **App tạo ra conversion cao hơn**. Người chọn App có thể khác người dùng Web về thời gian sử dụng, mức quan tâm, loại sản phẩm, thị trường hoặc nguồn quảng cáo.

**Hành động kế tiếp.** Đối soát tracking, xem phân khúc/nguồn lưu lượng và mức độ đầy đủ; nếu muốn biết thay đổi một giao diện có tác động đến conversion hay không, thiết kế A/B test ngẫu nhiên hóa hoặc nghiên cứu nhân quả phù hợp. Xem **chi phí và lợi ích** của một cải thiện dự kiến trước quyết định sản phẩm.

### Báo cáo tối thiểu nên có

| Thành phần | Cần ghi |
| --- | --- |
| Câu hỏi/H0/H1 | Một hay hai phía, đối tượng và phạm vi |
| Dữ liệu | Số nhóm, tử số/mẫu số, ngày, timezone, tình trạng COMPLETE |
| Đơn vị phân tích | Một checkout/khách/event, quy tắc chống đếm trùng |
| Phương pháp | z hai tỷ lệ, Pearson χ², Fisher exact, goodness-of-fit hoặc mô hình điều chỉnh |
| Kiểm tra điều kiện | Độc lập/cụm, tần số kỳ vọng, missing, sampling design |
| Kết quả | Tỷ lệ từng nhóm, chênh lệch, CI, test statistic, df, p-value |
| Kích thước hiệu ứng | Risk difference, RR/OR hoặc Cramér's V phù hợp |
| Nhiều phép thử | Số phép thử và phương pháp hiệu chỉnh nếu có |
| Giới hạn | Selection bias, confounding, power, đo lường, dữ liệu đến muộn |
| Kết luận/hành động | Điều có bằng chứng và điều cần kiểm chứng thêm |

## 22. Bài tập thực hành độc lập

### Đề bài A: hai tỷ lệ và chi-square 2×2

Một dịch vụ trực tuyến đo tỷ lệ người dùng hoàn tất một bước đăng ký ở hai kênh. Đây là **bộ dữ liệu giả định độc lập với tất cả ví dụ trước**:

| Kênh | Yes | No | Tổng |
| --- | ---: | ---: | ---: |
| App | 30 | 70 | 100 |
| Web | 20 | 80 | 100 |
| **Tổng** | **50** | **150** | **200** |

Giả định một người một quan sát, hai nhóm được lấy mẫu độc lập; kết quả đã hoàn tất và không có dữ liệu thiếu. Sử dụng kiểm định **hai phía** ở mức ý nghĩa 5%.

1. Tính tỷ lệ App, Web và chênh lệch tuyệt đối.
2. Phát biểu \(H_0,H_1\) và tính tỷ lệ pooled.
3. Tính SE dưới H0, z và Pearson χ² không hiệu chỉnh; kiểm tra \(z^2=\chi^2\).
4. Xác định df, p-value xấp xỉ và kết luận ở \(\alpha=0,05\).
5. Tính **khoảng Wald 95% minh họa** cho chênh lệch bằng SE không pooled. Nếu khoảng chứa 0 thì có thể kết luận hai tỷ lệ hoàn toàn bằng nhau không?
6. Nếu App/Web là nhóm tự chọn, có được kết luận “dùng App gây tăng khả năng hoàn tất” không?

### Tự đối chiếu đề A

- \(p_A=30/100=30\%\), \(p_W=20/100=20\%\); chênh **+10 đpt**.
- \(H_0:p_A=p_W,\ H_1:p_A\neq p_W\). Pooled \(p=(30+20)/200=\mathbf{0,25}\).
- \(SE_{H_0}=\sqrt{0,25\times0,75\times(1/100+1/100)}
=\sqrt{0,00375}\approx\mathbf{0,06124}\).
- \(z=0,10/0,06124\approx\mathbf{1,633}\); \(\chi^2=z^2=\mathbf{2,6667}\), \(df=1\), **p≈0,1025**. Do \(p>0,05\), **chưa đủ bằng chứng bác bỏ H0** trong điều kiện giả định; không được kết luận chứng minh hai tỷ lệ giống hệt.
- SE không pooled \(=\sqrt{0,30\times0,70/100+0,20\times0,80/100}
=\sqrt{0,0037}\approx0,06083\). Khoảng Wald 95% \(0,10\pm1,96\times0,06083\approx[-0,0192;\,0,2192]\), tức **[−1,92; +21,92] đpt**; vẫn chứa 0.
- Không suy ra nguyên nhân từ kênh tự chọn: cần kiểm tra cơ cấu/điều kiện và thiết kế can thiệp thích hợp.

### Đề bài B: bảng 2×3 riêng

Một khảo sát phân loại người phản hồi theo **một loại trở ngại chính**:

| Nhóm | Giá | Quy trình | Kỹ thuật |
| --- | ---: | ---: | ---: |
| X | 12 | 18 | 10 |
| Y | 18 | 12 | 10 |

Giả định một phản hồi độc lập/người, không thiếu, mỗi người một lựa chọn. Hãy tính các tổng hàng/cột, ô kỳ vọng, thống kê Pearson χ², bậc tự do và kết luận hai phía ở mức ý nghĩa 5%. Đây **không phải** hai tỷ lệ yes/no, nên không dùng ngay z hai tỷ lệ.

### Tự đối chiếu đề B

- Tổng hàng X = 40, Y = 40; tổng cột = **30, 30, 20**; N = 80.
- Mỗi hàng có tần số kỳ vọng **15, 15, 10**; tất cả ô ≥5.
- \(\chi^2=2(9/15+9/15+0)=\mathbf{2,4}\).
- \(df=(2-1)(3-1)=\mathbf2\), p ≈ **0,3010**. Ở mức 5%, **không bác bỏ giả thuyết phân bố danh mục như nhau** giữa X và Y. Điều này không chứng minh các phân bố trong quần thể chắc chắn giống nhau, và với N=80 cần xét power trước khi diễn giải thành “không có khác biệt đáng kể về kinh doanh”.

## 23. Checklist trước khi công bố một kiểm định tỷ lệ/chi-square

- [ ] Câu hỏi kinh doanh, **H0/H1**, một/hai phía và mức ý nghĩa đã xác định.
- [ ] Đã chọn **đúng đơn vị quan sát** và kiểm tra khóa không trùng.
- [ ] Tử số, mẫu số, trạng thái event và cửa sổ quan sát có định nghĩa nhất quán.
- [ ] Các nhóm phân loại **loại trừ nhau** hoặc đã dùng phương pháp dành cho dữ liệu nhiều nhãn/cặp.
- [ ] Đã kiểm tra dữ liệu thiếu, kỳ chưa trưởng thành, tracking và trạng thái COMPLETE.
- [ ] Biết dùng **một tỷ lệ**, **hai tỷ lệ**, **χ² độc lập**, **χ² goodness-of-fit** hay **Fisher exact**.
- [ ] Nếu dùng Pearson χ², đã kiểm tra **tần số kỳ vọng**, không chỉ tần số quan sát.
- [ ] Nếu đối soát z với χ² trên bảng 2×2, đã thống nhất **không hiệu chỉnh liên tục**.
- [ ] Đã kiểm tra **độc lập, PSU/cụm, người dùng lặp, survey weights** và cách lấy mẫu.
- [ ] Với sample nhỏ/ô hiếm, đã cân nhắc Fisher/exact/Monte Carlo hoặc mô hình phù hợp.
- [ ] Đã báo **tỷ lệ từng nhóm, chênh lệch theo đpt, RR/OR hoặc Cramér's V** khi hữu ích.
- [ ] Có **khoảng tin cậy và phương pháp tính**, không chỉ p-value.
- [ ] P-value được diễn giải đúng, không gọi là xác suất H0 đúng hoặc xác suất nguyên nhân.
- [ ] Không coi p≥0,05 là bằng chứng tương đương; nếu cần tương đương, phải định nghĩa margin và test riêng.
- [ ] Nếu có nhiều phép thử/phân khúc, đã ghi số lần thử và phương pháp kiểm soát sai số phù hợp.
- [ ] Kích thước mẫu, power, ý nghĩa kinh doanh và chi phí hành động được xét riêng.
- [ ] Báo rõ khi dữ liệu là **quan sát** thay vì ngẫu nhiên hóa, không gán nhân quả tùy tiện.
- [ ] Lưu phiên bản dữ liệu, mốc as_of, code, phép kiểm tra điều kiện và kết quả để tái lập.

**Ghi nhớ:** Kiểm định tỷ lệ trả lời câu hỏi về **một hoặc hai tỷ lệ**; Pearson chi-square đánh giá sự phù hợp của **tần số quan sát với tần số kỳ vọng**. Với bảng 2×2 độc lập, z hai tỷ lệ pooled và Pearson χ² không hiệu chỉnh có cùng thông tin thống kê qua \(z^2=\chi^2\), nhưng cả hai đều phụ thuộc vào **grain, mẫu số, dữ liệu đã đủ, cơ chế lấy mẫu và tính độc lập**. Hãy báo đồng thời chênh lệch, khoảng tin cậy, kích thước hiệu ứng, p-value và giới hạn suy luận để kết luận có căn cứ cho quyết định kinh doanh.
