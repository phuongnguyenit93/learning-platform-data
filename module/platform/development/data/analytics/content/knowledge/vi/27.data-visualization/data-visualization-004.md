# Khám phá quan hệ hai biến bằng biểu đồ phân tán và bản đồ nhiệt

Khi thấy **tin cho thuê có giá cao dường như có tỷ lệ đặt phòng tốt hơn**, người phân tích có thể muốn khuyến nghị tăng giá. Nhưng một biểu đồ phân tán tổng thể chỉ đang cho thấy **mối liên hệ trong dữ liệu quan sát**. Nếu tin giá cao chủ yếu nằm ở khu vực có nhu cầu tốt hơn, quan hệ đó có thể **đảo chiều khi tách theo khu vực**. Ngược lại, một bản đồ nhiệt được tô màu rất đẹp cũng có thể đánh lừa nếu ô màu đậm chỉ có một vài quan sát hoặc mẫu số nhỏ.

Bài này thuộc chương **Trực quan hóa dữ liệu** của module **DATA_ANALYTICS**. Mục tiêu là dùng Python để khám phá quan hệ giữa hai biến theo cách **đúng đơn vị, có đối soát, đọc được độ phân tán và nhận diện giới hạn**, sau đó chuyển phát hiện thành giả thuyết phân tích, thay vì nhảy thẳng từ màu sắc đến kết luận nhân quả. Các công cụ trọng tâm là:

- **Biểu đồ phân tán (scatter plot):** mỗi điểm đại diện cho một đơn vị quan sát, hai trục đại diện cho hai biến số.
- **Bản đồ nhiệt hai chiều (2D binned heatmap):** chia hai biến thành ô, rồi dùng màu để thể hiện **số quan sát, tổng mẫu số hoặc tỷ lệ được tổng hợp đúng cách**.
- **Bản đồ nhiệt tương quan (correlation heatmap):** dùng màu cho hệ số tương quan của từng cặp biến; không đồng nghĩa bản đồ nhiệt mật độ hay bằng chứng nhân quả.
- **Bản đồ nhiệt theo nhóm:** một trục có thể là nhóm phân khúc, một trục là mức của biến số; dùng để phát hiện chênh lệch bị che khi gộp dữ liệu.

**Dữ liệu tin cho thuê, giá, lượt xem và booking trong bài hoàn toàn giả định để học tập**, không phải dữ liệu của doanh nghiệp. Các ô Python tự chứa để người học có thể chạy lại; lượt biên soạn bài **không thực thi Python hoặc thực hiện Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, người học có thể:

1. Chuyển một câu hỏi kinh doanh thành **cặp biến X–Y**, phân biệt biến liên tục, biến rời rạc, biến phân loại và **đơn vị quan sát**.
2. Chọn **scatter plot** khi muốn nhìn từng điểm, outlier, dạng quan hệ, độ phân tán, cụm và sự khác biệt theo nhóm.
3. Giải thích **trục, đơn vị, màu, kích thước điểm, alpha**, và khi nào nên dùng jitter, transparency, log scale hoặc hexbin.
4. Đọc **mức độ tuyến tính, hướng quan hệ, ngoại lệ và quan hệ phi tuyến** mà không coi chúng là kết luận nhân quả.
5. Phân biệt **Pearson** với **Spearman**, hiểu giới hạn của tương quan trước dữ liệu có phân khúc, outlier, missing hoặc cấu trúc phụ thuộc.
6. Tạo bản đồ nhiệt **số lượng quan sát** và **tỷ lệ theo ô**, bảo đảm ô có tỷ lệ được tính bằng **tổng tử số chia tổng mẫu số**.
7. Phân biệt **ô trống/không có dữ liệu**, **giá trị bằng 0**, **giá trị nhỏ** và **ô có ít mẫu**.
8. Xây bản đồ nhiệt theo khu vực và giá để phát hiện tình huống kiểu **Simpson's paradox**: quan hệ gộp và quan hệ trong nhóm có thể trái chiều.
9. Hiểu tại sao **correlation heatmap không chứng minh biến này gây ra biến kia**, đặc biệt khi có biến là hàm của biến khác.
10. Dùng **pandas, NumPy, matplotlib, seaborn và statsmodels** để khám phá, kiểm tra chất lượng và trình bày có thể tái lập.
11. Viết phần chú thích/trích yếu nêu **dữ liệu, thời gian, nhóm, mẫu số, quy tắc loại ô, đơn vị và hạn chế**.
12. Đề xuất bước tiếp theo: chia nhóm, kiểm tra confounder, đánh giá độ nhạy theo bins, mô hình điều chỉnh hoặc thí nghiệm khi cần kết luận tác động.

## 2. Câu hỏi kinh doanh: giá niêm yết và chuyển đổi từ lượt xem tin

**Câu hỏi minh họa:** “Tin có giá mỗi đêm cao hơn có tỷ lệ lượt xem dẫn đến booking confirmed cao hơn hay thấp hơn? Quan hệ này thay đổi thế nào giữa các khu A, B và C?”

### 2.1. Hợp đồng dữ liệu tối thiểu

| Thành phần | Định nghĩa trong bài |
| --- | --- |
| **Đơn vị quan sát/grain** | Một **tin cho thuê** trong cùng cửa sổ theo dõi 7 ngày; mỗi `listing_id` xuất hiện đúng một lần |
| **Khóa** | `listing_id`; các khu A/B/C là tên **giả định**, không phải địa điểm thật |
| **Biến X** | `price_million_vnd`: giá niêm yết mỗi đêm, đơn vị **triệu VND/đêm** |
| **Biến Y** | `conversion_rate`: tỷ lệ phiên xem tin dẫn đến booking confirmed hợp lệ |
| **Tử số** | `sessions_confirmed`: số phiên xem tin có booking confirmed được quy đúng về tin đó |
| **Mẫu số** | `sessions_view_listing`: số phiên hợp lệ xem tin trong kỳ |
| **Phân khúc** | `market` nhận A, B hoặc C, được gắn bằng metadata trước khi tính outcome |
| **Cửa sổ phiên xem** | **05/10/2026 00:00 UTC** đến trước **12/10/2026 00:00 UTC** |
| **Độ chín kết quả** | Cho mỗi phiên xem tối đa **7 ngày** để quy booking; dữ liệu chốt **19/10/2026 00:00 UTC** |
| **Giả định kỹ thuật của dữ liệu dựng** | Một phiên thuộc đúng **một tin** trong bộ ví dụ, không trùng phiên giữa các tin; giá cố định trong tuần |

Các giả định kỹ thuật trên giúp minh họa phép tính. Ở sản phẩm thật, một phiên có thể xem nhiều tin, giá thay đổi theo ngày hoặc booking được ghi sau đó. Trước khi vẽ cần làm rõ **quy tắc attribution, chống trùng, timestamp, timezone, ngày chốt và trạng thái booking**. Không được cộng số phiên giữa tin rồi gọi đó là số **người dùng duy nhất** nếu người dùng/phiên có thể lặp.

### 2.2. Công thức chuyển đổi và ý nghĩa đơn vị

Với tin \(i\):

\[
r_i=\frac{c_i}{v_i},
\qquad
c_i=\text{số phiên confirmed},\quad
v_i=\text{số phiên xem tin}.
\]

Khi \(v_i>0\), \(r_i\in[0,1]\). Nếu tin có 1.000 phiên xem và 80 phiên dẫn đến booking confirmed:

\[
r_i=\frac{80}{1000}=\boxed{8\%}.
\]

Nếu \(v_i=0\), **tỷ lệ không xác định** (missing/NA), **không phải 0%**. Dùng 0% sẽ ngầm kết luận tin có cơ hội chuyển đổi nhưng không converted, dù thực tế **không có phiên quan sát**.

**Đơn vị cần ghi:** giá là **triệu VND/đêm**, còn tỷ lệ chuyển đổi là **% số phiên**. Không vẽ Y bằng phần trăm mà diễn giải như “số booking/đêm” hay “tỷ lệ khách hàng”.

## 3. Ví dụ nhỏ có thể tính tay: đảo chiều sau khi gộp

Trước khi nhìn đồ thị có hàng trăm điểm, hãy dùng sáu tin giả định với cùng **1.000 phiên xem/tin**:

| Khu | Tin | Giá (triệu VND/đêm) | Phiên xem | Phiên confirmed | Conversion |
| --- | --- | ---: | ---: | ---: | ---: |
| **A** | A-thấp | 0,60 | 1.000 | 80 | **8%** |
| **A** | A-cao | 1,00 | 1.000 | 60 | **6%** |
| **B** | B-thấp | 1,20 | 1.000 | 120 | **12%** |
| **B** | B-cao | 1,60 | 1.000 | 100 | **10%** |
| **C** | C-thấp | 1,80 | 1.000 | 160 | **16%** |
| **C** | C-cao | 2,20 | 1.000 | 140 | **14%** |

### 3.1. Nhìn trong từng khu: giá cao hơn đi cùng conversion thấp hơn

Với hai tin mỗi khu:

- **A:** từ 0,60 lên 1,00 triệu, conversion **8% → 6%**: chênh **−2 pp**.
- **B:** từ 1,20 lên 1,60 triệu, conversion **12% → 10%**: chênh **−2 pp**.
- **C:** từ 1,80 lên 2,20 triệu, conversion **16% → 14%**: chênh **−2 pp**.

Mỗi khu có độ dốc mô tả bằng:

\[
\frac{\Delta r}{\Delta x}
=\frac{-0{,}02}{0{,}40}
=\boxed{-0{,}05}
\]

tức **−5 điểm phần trăm tỷ lệ conversion trên mỗi 1 triệu VND/đêm**, xét riêng **hai tin minh họa** của từng khu. Đây là **độ dốc mô tả hai điểm**, không phải hệ số tác động nhân quả của chính sách tăng giá.

### 3.2. Nhìn toàn bộ sáu tin: xu hướng có thể ngược dấu

Các khu đắt hơn trong dữ liệu dựng cũng có **mức conversion nền cao hơn**. Trung bình theo khu:

\[
r_A=\frac{80+60}{2000}=\boxed{7\%},
\quad
r_B=\frac{120+100}{2000}=\boxed{11\%},
\quad
r_C=\frac{160+140}{2000}=\boxed{15\%}.
\]

Tỷ lệ chung trên sáu tin:

\[
r_{\mathrm{all}}
=\frac{80+60+120+100+160+140}{6000}
=\frac{660}{6000}
=\boxed{11\%}.
\]

Nếu chia tin theo **giá dưới 1,40 triệu** và **từ 1,40 triệu trở lên**:

\[
r_{\mathrm{under\ 1.4}}
=\frac{80+60+120}{3000}
=\frac{260}{3000}
\approx\boxed{8{,}67\%},
\]

\[
r_{\mathrm{at\ least\ 1.4}}
=\frac{100+160+140}{3000}
=\frac{400}{3000}
\approx\boxed{13{,}33\%}.
\]

Khi gộp theo ngưỡng **1,40 triệu**, nhóm giá cao lại có tỷ lệ **cao hơn khoảng 4,67 pp**, trong khi **bên trong từng khu** giá cao hơn đi cùng tỷ lệ thấp hơn **2 pp**. Đây là một ví dụ **đảo chiều do cơ cấu nhóm**, thường được minh họa bằng hiện tượng **Simpson's paradox**.

**Bài học:** kết luận từ scatter tổng thể, correlation toàn bộ hoặc heatmap đã gộp **có thể khác kết luận khi phân nhóm theo yếu tố quan trọng**. Việc bổ sung màu theo khu, facet theo khu hoặc heatmap khu × giá có thể lộ cấu trúc bị che.

### 3.3. Hai nhóm giá không phải cặp so sánh công bằng

Nhóm giá từ 1,40 triệu trở lên chứa tin giá cao của khu B và cả khu C có conversion nền rất cao. Nhóm dưới 1,40 triệu chứa toàn bộ khu A và tin giá thấp của B. So hai nhóm ấy **đang thay đổi cả cơ cấu khu vực**, nên không tách được quan hệ giá–conversion **bên trong cùng khu**.

Đó cũng là lý do **không kết luận “hãy tăng giá, conversion sẽ tăng”** từ đồ thị gộp. Muốn ước lượng tác động của thay đổi giá lên conversion cần thiết kế thí nghiệm, quasi-experiment hoặc chiến lược nhận diện phù hợp, đồng thời đo giá trị booking, doanh thu và các guardrail.

## 4. Biểu đồ phân tán: mỗi điểm đại diện cho điều gì?

### 4.1. Scatter trả lời tốt những câu hỏi nào?

Với X là giá và Y là conversion, scatter giúp thấy:

1. **Hướng**: Y có xu hướng tăng, giảm hay không đổi khi X tăng?
2. **Dạng**: gần đường thẳng, cong chữ U, bão hòa, bậc thang hay nhiều cụm?
3. **Độ phân tán**: ở cùng một mức giá, conversion thay đổi rộng hay hẹp?
4. **Ngoại lệ**: tin nào lệch nhiều so với vùng dữ liệu chung?
5. **Nhóm ẩn**: mỗi khu/cấu hình tin có tập điểm riêng hay không?
6. **Độ dày điểm**: có chồng lấp khiến một vùng trông thưa dù có nhiều quan sát?

**Một chấm ở ví dụ lớn = một tin cho thuê**. Không gọi một chấm là một lượt xem, một khách hoặc một booking khi dữ liệu đang ở grain listing.

### 4.2. Trục phải minh bạch

- Trục ngang: **Giá niêm yết (triệu VND/đêm)**.
- Trục dọc: **Tỷ lệ phiên xem tin được confirmed (%)**.
- Khoảng giá và tỷ lệ phải bao gồm miền thực tế, chú thích nhóm.
- Nếu Y là tỷ lệ và dữ liệu dùng số thập phân 0–1, phải định dạng thành **0%–100%** bằng formatter; không âm thầm nhân 100 khi một biểu đồ khác vẫn dùng 0–1.

Biểu đồ scatter cho phép trục không bắt đầu tại 0 khi muốn nhìn biến thiên, nhưng phải **thể hiện thang và phạm vi rõ ràng**. Nếu trục Y bị cắt rất hẹp (ví dụ 10,0% đến 10,3%) mà không chú thích, người đọc có thể phóng đại khác biệt nhỏ.

### 4.3. Màu, hình và kích thước không được thay thế ngữ nghĩa

Có thể dùng:

| Kênh thị giác | Dữ liệu phù hợp | Lưu ý |
| --- | --- | --- |
| Vị trí X/Y | Hai biến định lượng | Chọn trục theo câu hỏi, không ngầm khẳng định nhân quả |
| **Màu (hue)** | Khu A/B/C hoặc một phân khúc được định nghĩa rõ | Palette dễ phân biệt, legend, hỗ trợ người không phân biệt màu |
| **Hình dạng (style)** | Hai hoặc vài nhóm quan trọng | Hữu ích khi in đen trắng, tránh quá nhiều kiểu |
| **Kích thước chấm** | Mẫu số phiên xem, quy mô hoặc trọng số | Diện tích nhìn nhận không tuyến tính với giá trị nếu scale sai; không thay cho bảng mẫu số |
| **Độ trong suốt (alpha)** | Mật độ các điểm trùng/chồng | Giúp nhìn vùng dày; với ít chấm không cần làm mờ quá |
| **Facet** | Một biểu đồ nhỏ cho mỗi khu | Dễ so độ dốc trong nhóm; cần giữ thang trục nhất quán |
| **Đường xu hướng** | Mô tả quan hệ gần đúng | Không biến thành ước lượng hiệu ứng nhân quả |

Nếu đã dùng màu theo khu, không cần dùng thêm kích thước, hình dạng, viền, nhãn dài cho mọi điểm chỉ để “tận dụng” tất cả kênh thị giác. Ưu tiên **đọc được và đúng đơn vị**.

### 4.4. Overplotting và jitter

Nếu hàng trăm tin có giá tròn như 1,0 hoặc 1,5 triệu và conversion cùng mức, nhiều chấm nằm đè nhau. Biểu đồ có thể đánh lừa về số lượng quan sát.

Cách xử lý:

- giảm kích thước điểm và dùng `alpha`;
- thêm **jitter rất nhỏ chỉ cho mục đích hiển thị**, không sửa dữ liệu gốc;
- dùng **hexbin hoặc 2D histogram** khi có rất nhiều điểm;
- dùng heatmap count để thấy mật độ thực;
- ghi rõ nếu vị trí X/Y đã bị jitter.

**Không** dùng jitter ngẫu nhiên mạnh tới mức làm điểm chuyển sang nhóm giá khác hoặc tỷ lệ ngoài 0–100%.

## 5. Bản đồ nhiệt: trước hết phải chọn đúng đại lượng cho màu

“Heatmap” là một cách **mã hóa giá trị lên ma trận ô bằng màu**, không phải một loại chỉ số tự thân. Cần đọc **trục, giá trị của màu và đơn vị/mẫu số** trước khi diễn giải.

### 5.1. Bản đồ nhiệt mật độ đếm (count heatmap)

Chia giá thành các khoảng và lượt xem thành các khoảng. Với mỗi ô \((a,b)\):

\[
n_{ab}
=\#\{i:x_i\in a,\ v_i\in b\}.
\]

Màu hiển thị **số tin**, không phải số lượt xem hoặc conversion. Ô tối nghĩa là **nhiều listing** nếu palette/legend quy định như vậy.

Nếu muốn vẽ **mật độ phiên xem**, màu phải dùng:

\[
V_{ab}=\sum_{i\in(a,b)}v_i.
\]

Hai đại lượng khác nhau: **5 listing có 2.000 phiên mỗi listing** tạo 5 điểm nhưng 10.000 phiên; **20 listing có 100 phiên mỗi listing** tạo 20 điểm nhưng chỉ 2.000 phiên. Không dùng count listing để suy ra exposure.

### 5.2. Bản đồ nhiệt tỷ lệ (weighted conversion heatmap)

Khi mỗi tin có \((v_i,c_i)\), tỷ lệ chuyển đổi đúng trên một ô là:

\[
\boxed{
R_{ab}
=\frac{\sum_{i\in(a,b)}c_i}
{\sum_{i\in(a,b)}v_i}
}.
\]

**Không mặc định** dùng:

\[
\frac{1}{n_{ab}}\sum_{i\in(a,b)}\frac{c_i}{v_i},
\]

vì đó là **trung bình không trọng số theo tin**, coi tin 20 phiên và tin 2.000 phiên có ảnh hưởng bằng nhau. Hai cách trả lời hai câu hỏi khác nhau:

- **Tổng confirmed / tổng views:** nếu chọn ngẫu nhiên một phiên xem trong ô, tỷ lệ confirmed ước lượng là bao nhiêu?
- **Trung bình tỷ lệ theo listing:** nếu chọn ngẫu nhiên một listing trong ô, tỷ lệ của listing trung bình là bao nhiêu?

Trong bài, KPI được xác định ở **cấp phiên xem**, nên heatmap conversion dùng **tổng tử số / tổng mẫu số**.

### 5.3. Ví dụ trọng số có thể tính tay

Giả sử một ô heatmap có hai tin:

| Tin | Phiên xem | Phiên confirmed | Tỷ lệ |
| --- | ---: | ---: | ---: |
| S | 20 | 4 | 20% |
| L | 980 | 98 | 10% |

Trung bình **không trọng số**:

\[
\frac{20\%+10\%}{2}=\boxed{15\%}.
\]

Tỷ lệ **theo phiên**:

\[
\frac{4+98}{20+980}
=\frac{102}{1000}
=\boxed{10{,}2\%}.
\]

Nếu mục tiêu là **xác suất phiên xem được converted**, 10,2% phù hợp hơn; 15% là trung bình của **hai tin**. Cả hai không tự sai, nhưng **đơn vị và câu hỏi khác nhau**.

### 5.4. Ô thiếu dữ liệu và ô ít dữ liệu

Đối với mỗi ô:

- **Không có listing:** ô **NA/trống**, không có tỷ lệ.
- **Có listing nhưng tổng phiên xem = 0:** tỷ lệ **không xác định**; cần xem lại chất lượng dữ liệu.
- **Có 1 phiên và 1 converted:** tỷ lệ **100%**, nhưng **rất bất định**.
- **Có 10.000 phiên và 1.000 converted:** tỷ lệ **10%** với mẫu số lớn hơn nhiều.

Cần hiển thị **số tin** và **tổng số phiên** hoặc ít nhất công bố ngưỡng mẫu số, ví dụ **ẩn tô màu tỷ lệ nếu tổng phiên trong ô dưới 1.500**. Ngưỡng này là **quy tắc hiển thị/QA minh họa**, không phải một định lý kiểm định.

**Không thay NA thành 0 để “cho heatmap đủ màu”**, vì 0% là một kết quả có thật và khác ô không có quan sát.

## 6. Chọn bins và palette mà không thay đổi câu chuyện tùy ý

### 6.1. Binning là quyết định phân tích

Để vẽ heatmap của hai biến liên tục, phải chọn các khoảng:

- giá: dưới 0,8; 0,8–1,1; 1,1–1,4; 1,4–1,7; 1,7–2,0; 2,0–2,5 **triệu VND**;
- lượt xem: tối đa 400; 401–500; 501–600; 601–700; 701–900 **phiên**.

Các ngưỡng phải được ghi rõ, kể cả **biên trái/phải**, và nên dựa vào câu hỏi nghiệp vụ, độ phân giải dữ liệu, cỡ mẫu hoặc quy tắc được chốt trước. Thay bins có thể:

- làm một cụm nhỏ trở nên nổi bật hoặc biến mất;
- đổi tỷ lệ do trộn các nhóm có baseline khác;
- tạo ô ít mẫu hoặc ô không có dữ liệu;
- che quan hệ cong hoặc làm quan hệ bậc thang giả tạo.

Vì vậy, nên thử **phân tích độ nhạy với nhiều độ rộng bins** và báo kết luận nào ổn định, không chỉ chọn cách chia khiến câu chuyện đẹp nhất.

### 6.2. Màu phải có thang và ý nghĩa

| Trường hợp | Palette khuyến nghị | Lưu ý |
| --- | --- | --- |
| Count, lượt xem, tỷ lệ từ 0 trở lên | **Sequential**: độ sáng tăng/giảm theo độ lớn | Legend có đơn vị; tránh đổi thang giữa các nhóm |
| Chênh so baseline có âm và dương | **Diverging** với tâm 0 | Dùng cùng phạm vi âm/dương khi so sánh |
| Ma trận Pearson/Spearman | Diverging với tâm **0**, miền **−1 đến +1** | Không để hệ thống tự co thang mỗi lần vẽ khiến màu 0,2 trông như 0,9 |
| NA/no data | Màu nền riêng hoặc hatch, không phải màu của 0 | Chú thích “không có dữ liệu” |
| Ô dưới ngưỡng mẫu số | Mask hoặc ký hiệu rõ ràng | Không trộn “ít mẫu” vào dữ liệu 0% |

Ưu tiên palette có trật tự độ sáng dễ đọc, kèm giá trị số/legend. Đừng chỉ dùng đỏ–xanh với ý nghĩa “xấu–tốt” nếu độ tương phản cho người mù màu không đủ hoặc hai trục chưa biết hướng tốt/xấu.

### 6.3. Thang màu tuyệt đối hay tương đối?

Nếu hai heatmap đều là conversion, nên dùng **cùng vmin/vmax** khi muốn so sánh mức tỷ lệ trực tiếp, ví dụ 0–20%. Nếu mỗi heatmap auto-scale, ô 12% có thể nhận màu “đậm nhất” ở vùng này nhưng rất nhạt ở vùng khác.

Khi đo **chênh so mức tham chiếu** (T−C, tuần sau−trước), màu cần thể hiện **giá trị có dấu** và tâm ở 0. Không dùng palette sequential khiến âm/dương khó phân biệt.

## 7. Bản đồ nhiệt tương quan khác bản đồ nhiệt theo hai trục

### 7.1. Pearson correlation

Với hai biến định lượng \(X,Y\), hệ số Pearson:

\[
r_{XY}
=\frac{\operatorname{Cov}(X,Y)}
{\sigma_X\sigma_Y},
\qquad -1\le r_{XY}\le1,
\]

đo **mức độ liên hệ tuyến tính** trên dữ liệu có độ biến thiên đủ. Nó không đo mọi dạng quan hệ.

- \(r\approx+1\): liên hệ tuyến tính dương mạnh trong mẫu.
- \(r\approx-1\): liên hệ tuyến tính âm mạnh.
- \(r\approx0\): không có liên hệ tuyến tính rõ; **vẫn có thể có quan hệ phi tuyến mạnh**.

Nếu một biến gần như hằng số, tương quan có thể **không xác định**; không ép bằng 0.

### 7.2. Spearman correlation

Spearman tính tương quan trên **thứ hạng**, nhạy với quan hệ **đơn điệu** hơn là chỉ tuyến tính, và thường ít bị độ lớn tuyệt đối của một outlier chi phối hơn Pearson. Nhưng:

- hạng bị đồng hạng khi giá tròn nhiều;
- nếu quan hệ chữ U, Spearman có thể gần 0 dù có cấu trúc;
- vẫn bị ảnh hưởng bởi confounding, selection và tập mẫu;
- không tự giải quyết giả định độc lập hoặc suy luận nhân quả.

**Nên nhìn scatter trước rồi mới đọc r**, không đọc màu ma trận tương quan để suy ra dạng quan hệ.

### 7.3. Correlation heatmap

Một correlation heatmap thường có **cả hàng và cột là tên biến**:

| | Giá | Phiên xem | Phiên confirmed | Tỷ lệ conversion |
| --- | --- | --- | --- | --- |
| **Giá** | 1 | \(r_{price,views}\) | \(r_{price,confirmed}\) | \(r_{price,rate}\) |
| **Phiên xem** |  | 1 | \(r_{views,confirmed}\) | \(r_{views,rate}\) |
| **Phiên confirmed** |  |  | 1 | \(r_{confirmed,rate}\) |
| **Tỷ lệ conversion** |  |  |  | 1 |

Ma trận này giúp **quét nhiều cặp biến** và chọn cặp cần vẽ scatter chi tiết. Nhưng tương quan giữa `sessions_confirmed` và `conversion_rate` còn bị ảnh hưởng bởi quan hệ toán học:

\[
\text{conversion_rate}
=\frac{\text{sessions_confirmed}}{\text{sessions_view_listing}}.
\]

Một hệ số cao giữa biến thành phần và tỷ lệ **không phải phát hiện một quan hệ nhân quả mới**. Cũng cần xem giá niêm yết có liên quan khu, loại tài sản hoặc exposure hay không.

### 7.4. Tránh đọc matrix như một “bản đồ quan hệ nhân quả”

Nếu `price` và `conversion_rate` có \(r>0\) ở toàn mẫu nhưng \(r<0\) ở từng khu, **correlation matrix toàn mẫu có thể che sự đảo chiều**. Không kết luận “giá tăng làm conversion tăng” từ màu xanh đậm của một ô.

Nếu muốn hiểu **thay đổi giá có gây thay đổi conversion**, cần thiết kế thực nghiệm giá, giả định quasi-experiment hoặc mô hình nhân quả phù hợp. Scatter, heatmap và correlation chỉ cung cấp **bằng chứng khám phá và sinh giả thuyết**.

## 8. Khi nào nên dùng scatter, heatmap hay cả hai?

| Tình huống | Lựa chọn | Cần nhìn thêm |
| --- | --- | --- |
| Vài chục đến vài trăm quan sát X/Y liên tục | **Scatter** | Outlier, nonlinearity, nhóm, sample size |
| Nhiều điểm bị chồng lấp | Scatter có `alpha`/jitter hoặc **hexbin/2D count heatmap** | Trọng số, độ rộng bins |
| Cần biết vùng giá–lượt xem nào có **nhiều tin** | **Count heatmap** | Tổng phiên và bin definitions |
| Cần biết conversion theo vùng giá–lượt xem | **Weighted-rate heatmap** | Tổng tử/mẫu, ô ít mẫu, maturity |
| Nghi ngờ confounding theo khu | Scatter phân màu/facet **và** heatmap khu × giá | So sánh conditional vs aggregate |
| Cần quét nhiều cặp biến định lượng | Correlation heatmap rồi scatter cặp quan trọng | Pearson/Spearman, outlier, ratio coupling |
| Cần đánh giá tác động causal | Không biểu đồ nào tự đủ | Thiết kế nhận diện và inference riêng |

Một báo cáo tốt thường trình bày **một scatter có màu theo khu**, **một heatmap tỷ lệ kèm mẫu số**, và phần **giải thích sự khác nhau giữa quan hệ gộp và quan hệ trong nhóm**. Thêm biểu đồ chỉ khi giúp trả lời câu hỏi mới.

## 9. Thực hành Python: từ dữ liệu tính tay tới 240 tin giả định

Các ô dùng **pandas, NumPy, matplotlib, seaborn** và **statsmodels**. Tài liệu không cần dữ liệu ngoài. Các bước kiểm tra số liệu đi kèm để người học tự xác nhận dữ liệu đã đúng grain.

**Lưu ý:** code dưới đây được biên soạn nhưng **không thực thi ở lượt viết bài này**; người học hoặc bước QA chuyên môn cần chạy trong môi trường đã có thư viện để xác nhận cả đồ thị và kết quả.

### Ô 1 — Dựng bảng sáu tin, kiểm tra tử/mẫu

~~~python
import numpy as np
import pandas as pd

small = pd.DataFrame([
    ("A", "A-low",  0.6, 1000,  80),
    ("A", "A-high", 1.0, 1000,  60),
    ("B", "B-low",  1.2, 1000, 120),
    ("B", "B-high", 1.6, 1000, 100),
    ("C", "C-low",  1.8, 1000, 160),
    ("C", "C-high", 2.2, 1000, 140),
], columns=[
    "market", "listing_id", "price_million_vnd",
    "sessions_view_listing", "sessions_confirmed",
])

small["conversion_rate"] = (
    small["sessions_confirmed"]
    / small["sessions_view_listing"]
)

assert small.shape == (6, 6)
assert small["listing_id"].is_unique
assert small["sessions_view_listing"].gt(0).all()
assert (
    small["sessions_confirmed"]
    <= small["sessions_view_listing"]
).all()
assert small["conversion_rate"].between(0, 1).all()
assert small["sessions_confirmed"].sum() == 660
assert small["sessions_view_listing"].sum() == 6000
assert np.isclose(
    small["sessions_confirmed"].sum()
    / small["sessions_view_listing"].sum(),
    0.11,
)

print(small.to_string(index=False))
~~~

Bảng ở đây được ghi bằng **triệu VND** để tránh số dài trên trục. Trong hệ thống thật, có thể lưu `price_vnd` dạng nguyên, tạo `price_million_vnd = price_vnd / 1_000_000` chỉ ở bước phân tích/hiển thị; phải giữ dữ liệu tiền gốc và quy tắc tiền tệ.

### Ô 2 — Kiểm tra đảo chiều ở từng khu và khi gộp

~~~python
small["price_level"] = (
    small["listing_id"].str.split("-").str[-1]
)

in_market = (
    small.pivot(
        index="market", columns="price_level",
        values="conversion_rate",
    )
    .sort_index()
)
in_market["high_minus_low_pp"] = (
    100 * (in_market["high"] - in_market["low"])
)

np.testing.assert_allclose(
    in_market["high_minus_low_pp"].to_numpy(),
    [-2, -2, -2],
)

price_groups = small.assign(
    price_group=np.where(
        small["price_million_vnd"] < 1.4,
        "under_1.4_million",
        "at_least_1.4_million",
    )
).groupby("price_group").agg(
    views=("sessions_view_listing", "sum"),
    confirmed=("sessions_confirmed", "sum"),
)
price_groups["weighted_conversion_rate"] = (
    price_groups["confirmed"] / price_groups["views"]
)

assert np.isclose(
    price_groups.loc[
        "under_1.4_million", "weighted_conversion_rate"
    ], 260 / 3000,
)
assert np.isclose(
    price_groups.loc[
        "at_least_1.4_million", "weighted_conversion_rate"
    ], 400 / 3000,
)
assert (
    price_groups.loc[
        "at_least_1.4_million", "weighted_conversion_rate"
    ]
    > price_groups.loc[
        "under_1.4_million", "weighted_conversion_rate"
    ]
)

print(in_market.round(4))
print(price_groups.round(4))
~~~

Giá cao hơn **trong từng khu** đi cùng conversion thấp hơn **−2 pp**, còn nhóm giá cao theo ngưỡng **gộp khu** lại có tỷ lệ cao hơn. Đây không phải lỗi tính toán mà là ví dụ **khác biệt cơ cấu**.

### Ô 3 — Scatter sáu điểm và màu theo khu

~~~python
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.ticker import PercentFormatter

sns.set_theme(style="whitegrid")

fig, ax = plt.subplots(figsize=(8, 5))
sns.scatterplot(
    data=small,
    x="price_million_vnd",
    y="conversion_rate",
    hue="market",
    style="market",
    s=110,
    ax=ax,
)

for row in small.itertuples(index=False):
    ax.annotate(
        row.listing_id,
        (row.price_million_vnd, row.conversion_rate),
        xytext=(4, 5),
        textcoords="offset points",
        fontsize=8,
    )

ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
ax.set(
    xlabel="Giá niêm yết (triệu VND/đêm)",
    ylabel="Phiên xem có booking confirmed (%)",
    title="Sáu tin giả định: giá và conversion theo khu",
)
plt.tight_layout()
plt.show()
~~~

Với **sáu tin**, có thể gắn nhãn từng điểm. Với vài trăm tin, nhãn mỗi điểm sẽ chồng lấp; khi đó nên **để tooltip trong ứng dụng tương tác, chỉ gắn nhãn outlier quan trọng hoặc dùng bảng chi tiết**.

### Ô 4 — Tạo 240 tin giả định với cùng cấu trúc ba khu

Để thử kỹ thuật trực quan trên nhiều điểm, dùng sáu “mẫu” giá và tỷ lệ từ ví dụ nhỏ, tạo **40 tin ở mỗi cặp khu × mức giá**, tức:

\[
3\text{ khu}\times 2\text{ mức giá}\times40\text{ tin}
=\boxed{240\text{ tin}}.
\]

Mỗi tin có **320–799 phiên xem** và conversion được tạo gần tỷ lệ nền, có biến thiên nhẹ và làm tròn sang số phiên confirmed. Đây là **cơ chế sinh dữ liệu do tác giả chọn**, không phải kết quả một mô hình fitted hay quan hệ thực của thị trường.

~~~python
patterns = [
    ("A", "low",  0.6, 0.08),
    ("A", "high", 1.0, 0.06),
    ("B", "low",  1.2, 0.12),
    ("B", "high", 1.6, 0.10),
    ("C", "low",  1.8, 0.16),
    ("C", "high", 2.2, 0.14),
]

rows = []
market_order = {"A": 0, "B": 1, "C": 2}

for market, tier, anchor_price, anchor_rate in patterns:
    market_i = market_order[market]
    tier_i = int(tier == "high")

    for j in range(40):
        listing_id = f"{market}-{tier}-{j+1:03d}"

        # Jitter có cấu trúc nhỏ trong DỮ LIỆU DỰNG,
        # khác jitter chỉ cho mục đích hiển thị.
        price_million = (
            anchor_price + ((j % 7) - 3) * 0.01
        )
        sessions = (
            320 + ((j * 53 + market_i * 29 + tier_i * 17) % 480)
        )

        expected_rate = (
            anchor_rate + 0.002 * np.sin(
                0.7 * j + market_i
            )
        )
        confirmed = int(np.rint(sessions * expected_rate))

        rows.append({
            "listing_id": listing_id,
            "market": market,
            "price_tier": tier,
            "price_million_vnd": price_million,
            "sessions_view_listing": int(sessions),
            "sessions_confirmed": confirmed,
        })

listings = pd.DataFrame(rows)
listings["conversion_rate"] = (
    listings["sessions_confirmed"]
    / listings["sessions_view_listing"]
)

assert listings.shape == (240, 7)
assert listings["listing_id"].is_unique
assert listings.groupby(["market", "price_tier"]).size().eq(
    40
).all()
assert listings["sessions_view_listing"].between(
    320, 799
).all()
assert listings["price_million_vnd"].between(
    0.57, 2.23
).all()
assert listings["conversion_rate"].between(0, 1).all()

print(listings.head(8).to_string(index=False))
~~~

Mục tiêu của dữ liệu 240 tin không phải kiểm tra giả thuyết thống kê mà là **học cách chọn biểu đồ, đối soát tổng và nhận diện cơ cấu**. Biểu đồ được sinh ra là mô tả; **không xem mỗi phiên là đơn vị randomization trong một thử nghiệm giá**.

### Ô 5 — QA trước khi vẽ và tỷ lệ toàn mẫu theo phiên

~~~python
assert not listings.isna().any().any()
assert not listings.duplicated("listing_id").any()
assert listings["market"].isin(["A", "B", "C"]).all()
assert listings["price_tier"].isin(["low", "high"]).all()

assert listings["sessions_view_listing"].gt(0).all()
assert listings["sessions_confirmed"].ge(0).all()
assert (
    listings["sessions_confirmed"]
    <= listings["sessions_view_listing"]
).all()

total_views = int(listings["sessions_view_listing"].sum())
total_confirmed = int(listings["sessions_confirmed"].sum())
global_weighted_rate = total_confirmed / total_views
global_mean_listing_rate = float(
    listings["conversion_rate"].mean()
)

assert total_views > 0
assert 0 <= global_weighted_rate <= 1
assert 0 <= global_mean_listing_rate <= 1

print("Listings:", len(listings))
print("Views:", total_views)
print("Converted sessions:", total_confirmed)
print("Rate across views:", round(global_weighted_rate, 4))
print(
    "Unweighted average of listing rates:",
    round(global_mean_listing_rate, 4),
)
~~~

Hai tỷ lệ tổng có thể **khác nhau** do mỗi listing có mẫu số khác nhau. Khi mô tả KPI conversion theo **phiên xem**, dùng `global_weighted_rate`; khi mô tả **tin trung bình**, `global_mean_listing_rate` là một đại lượng khác.

### Ô 6 — Scatter 240 tin: màu theo khu, alpha để thấy chồng lấp

~~~python
fig, ax = plt.subplots(figsize=(9, 5))
sns.scatterplot(
    data=listings,
    x="price_million_vnd",
    y="conversion_rate",
    hue="market",
    hue_order=["A", "B", "C"],
    alpha=0.45,
    s=38,
    ax=ax,
)

ax.yaxis.set_major_formatter(PercentFormatter(1))
ax.set(
    xlabel="Giá niêm yết (triệu VND/đêm)",
    ylabel="Conversion từ phiên xem (%)",
    title="240 tin giả định: quan hệ gộp bị ảnh hưởng bởi khu",
)
ax.legend(title="Khu")
plt.tight_layout()
plt.show()
~~~

Màu theo khu giúp phân biệt **cụm baseline**. Không chỉ nhìn đường tăng tổng thể khi ba khu vừa có **giá khác nhau**, vừa có **tỷ lệ nền khác nhau**.

### Ô 7 — Facet theo khu, giữ thang trục thống nhất

~~~python
facet = sns.lmplot(
    data=listings,
    x="price_million_vnd",
    y="conversion_rate",
    col="market",
    col_order=["A", "B", "C"],
    col_wrap=3,
    height=3.2,
    aspect=1.1,
    ci=None,  # đường mô tả, không trình bày như CI causal
    scatter_kws={"alpha": 0.5, "s": 24},
    line_kws={"color": "black"},
    facet_kws={"sharex": True, "sharey": True},
)

for ax in facet.axes.flat:
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.set_ylim(0, 0.20)
    ax.set_xlim(0.4, 2.4)

facet.set_axis_labels(
    "Giá (triệu VND/đêm)", "Conversion (%)"
)
facet.fig.suptitle(
    "Quan hệ giá–conversion bên trong từng khu",
    y=1.04,
)
plt.show()
~~~

**Thang trục Y dùng chung** ngăn biểu đồ từng khu bị phóng đại độ dốc khác nhau chỉ vì zoom. Trong dữ liệu dựng, mức giá cao hơn **trong cùng khu** đi với conversion thấp hơn; nhưng đường khớp tuyến tính chỉ là **đường mô tả**.

### Ô 8 — Pearson, Spearman và dấu tương quan theo nhóm

~~~python
# Chỉ diễn giải mô tả; không dùng p-value làm causal claim.
pearson_overall = float(
    listings["price_million_vnd"].corr(
        listings["conversion_rate"], method="pearson"
    )
)
spearman_overall = float(
    listings["price_million_vnd"].corr(
        listings["conversion_rate"], method="spearman"
    )
)

by_market = pd.Series({
    market: grp["price_million_vnd"].corr(
        grp["conversion_rate"], method="pearson"
    )
    for market, grp in listings.groupby("market")
}, name="pearson_within_market").sort_index()

print("Overall Pearson:", round(pearson_overall, 4))
print("Overall Spearman:", round(spearman_overall, 4))
print("Within-market Pearson:")
print(by_market.round(4).to_string())

assert np.isfinite(pearson_overall)
assert np.isfinite(spearman_overall)
assert by_market.notna().all()
~~~

Đoạn mã dùng vòng lặp trên từng nhóm và tính Pearson trên **hai cột đã chọn rõ ràng**, tránh khác biệt về tham số `DataFrameGroupBy.apply` giữa các phiên bản pandas. Dữ liệu giả định được thiết kế để minh họa rằng dấu tương quan **toàn mẫu** có thể khác dấu **bên trong từng khu**, nhưng kết quả thật luôn phải được đối chiếu với dữ liệu vừa dựng.

**Lưu ý phân tích:** Hệ số tương quan không có “đơn vị pp trên 1 triệu VND” như hệ số độ dốc. Nó **không đổi đơn vị** khi nhân giá với hằng số dương, nhưng có thể thay đáng kể khi lọc nhóm, có outlier hoặc thay hàm biến đổi.

### Ô 9 — So hồi quy mô tả gộp với hồi quy có nhóm khu

~~~python
import statsmodels.formula.api as smf

# Tương quan/độ dốc mô tả trong dữ liệu quan sát,
# KHÔNG phải hiệu ứng nhân quả của việc tăng giá.
pooled = smf.ols(
    "conversion_rate ~ price_million_vnd",
    data=listings,
).fit(cov_type="HC3")

with_market = smf.ols(
    "conversion_rate ~ price_million_vnd + C(market)",
    data=listings,
).fit(cov_type="HC3")

coef_compare = pd.DataFrame({
    "model": ["pooled", "with_market"],
    "slope_per_one_million_vnd": [
        float(pooled.params["price_million_vnd"]),
        float(with_market.params["price_million_vnd"]),
    ],
})

print(coef_compare.round(5).to_string(index=False))
print("Pooled R2:", round(float(pooled.rsquared), 4))
print("Market-adjusted R2:",
      round(float(with_market.rsquared), 4))
~~~

Trong **dữ liệu đã được cấu tạo** để có khu A/B/C khác baseline, so dấu độ dốc gộp và độ dốc có `C(market)` là một cách minh họa **Simpson/aggregation**. Thêm nhóm khu vào hồi quy **không tự loại bỏ mọi confounder**, và HC3 chỉ là lựa chọn sai số chuẩn mô tả dưới giả định tương ứng, không làm hệ số thành tác động nhân quả.

### Ô 10 — Chia bins theo giá và số phiên xem

~~~python
price_edges = [0, 0.8, 1.1, 1.4, 1.7, 2.0, 2.5]
view_edges = [0, 400, 500, 600, 700, 900]

listings["price_bin"] = pd.cut(
    listings["price_million_vnd"],
    bins=price_edges,
    include_lowest=True,
    right=True,
)
listings["views_bin"] = pd.cut(
    listings["sessions_view_listing"],
    bins=view_edges,
    include_lowest=True,
    right=True,
)

assert listings["price_bin"].notna().all()
assert listings["views_bin"].notna().all()
assert len(listings["price_bin"].cat.categories) == 6
assert len(listings["views_bin"].cat.categories) == 5

print("Price bins:", listings["price_bin"].cat.categories)
print("Views bins:", listings["views_bin"].cat.categories)
~~~

Với `right=True`, khoảng như `(0.8, 1.1]` **không bao gồm** 0,8 và **bao gồm** 1,1. Biên đầu được mở rộng nhỏ bởi pandas khi `include_lowest=True`. Không nên dùng nhãn “từ 0,8 đến 1,1” rồi để người đọc không biết giá đúng 0,8 nằm ở ô nào.

### Ô 11 — Count heatmap: hai trục định lượng sau khi chia bins

~~~python
# Count = số LISTING trong mỗi ô; không phải tổng phiên xem.
count_matrix = pd.crosstab(
    listings["price_bin"],
    listings["views_bin"],
    dropna=False,
)

assert count_matrix.shape == (6, 5)
assert int(count_matrix.to_numpy().sum()) == 240
assert (count_matrix.to_numpy() >= 0).all()

fig, ax = plt.subplots(figsize=(10, 5))
sns.heatmap(
    count_matrix,
    annot=True,
    fmt="d",
    cmap="Blues",
    cbar_kws={"label": "Số tin cho thuê"},
    ax=ax,
)
ax.set(
    xlabel="Số phiên xem tin trong kỳ (bins)",
    ylabel="Giá (triệu VND/đêm; bins)",
    title="Count heatmap: số tin ở mỗi vùng giá × lượng xem",
)
plt.tight_layout()
plt.show()
~~~

Count heatmap giúp thấy **điểm nào thực sự dày trong scatter**. Một ô màu nhạt có ít listing, **không có nghĩa conversion thấp**; đó là hai đại lượng khác nhau.

### Ô 12 — Tính conversion đúng trọng số trong mỗi ô

~~~python
cells = (
    listings.groupby(
        ["price_bin", "views_bin"],
        observed=True,
    )
    .agg(
        n_listings=("listing_id", "nunique"),
        total_views=("sessions_view_listing", "sum"),
        total_confirmed=("sessions_confirmed", "sum"),
    )
    .reset_index()
)

cells["weighted_conversion_rate"] = (
    cells["total_confirmed"] / cells["total_views"]
)

assert cells["n_listings"].gt(0).all()
assert cells["total_views"].gt(0).all()
assert cells["weighted_conversion_rate"].between(0, 1).all()
assert int(cells["n_listings"].sum()) == 240
assert int(cells["total_views"].sum()) == total_views
assert int(cells["total_confirmed"].sum()) == total_confirmed

print(cells.head(12).round(4).to_string(index=False))
~~~

Không lấy `mean(conversion_rate)` của 10 listing làm **conversion theo phiên** trong ô. Mọi tỷ lệ ở bài đều giữ **tử số/tổng mẫu số gốc** và có thể đối soát tổng về toàn dữ liệu.

### Ô 13 — Heatmap tỷ lệ có ngưỡng tối thiểu và chú thích mẫu số

~~~python
rate_matrix = cells.pivot(
    index="price_bin",
    columns="views_bin",
    values="weighted_conversion_rate",
)
views_matrix = cells.pivot(
    index="price_bin",
    columns="views_bin",
    values="total_views",
)
n_matrix = cells.pivot(
    index="price_bin",
    columns="views_bin",
    values="n_listings",
)

# Không coi ô thiếu là 0% conversion.
min_views_per_cell = 1500
mask = (
    rate_matrix.isna()
    | views_matrix.isna()
    | (views_matrix < min_views_per_cell)
)

annotation = pd.DataFrame(
    "",
    index=rate_matrix.index,
    columns=rate_matrix.columns,
)
for row in range(rate_matrix.shape[0]):
    for col in range(rate_matrix.shape[1]):
        if not bool(mask.iloc[row, col]):
            rate_val = float(rate_matrix.iloc[row, col])
            n_val = int(n_matrix.iloc[row, col])
            views_val = int(views_matrix.iloc[row, col])
            annotation.iloc[row, col] = (
                f"{rate_val:.1%}\n"
                f"{n_val} tin / {views_val} phiên"
            )

fig, ax = plt.subplots(figsize=(12, 6))
sns.heatmap(
    rate_matrix,
    mask=mask,
    annot=annotation,
    fmt="",
    cmap="YlGnBu",
    vmin=0,
    vmax=0.20,
    cbar_kws={"label": "Confirmed / viewed sessions"},
    ax=ax,
)

ax.set(
    xlabel="Phiên xem/tin (bins)",
    ylabel="Giá (triệu VND/đêm; bins)",
    title="Weighted conversion, chỉ tô ô có >=1.500 phiên",
)
plt.tight_layout()
plt.show()
~~~

Câu “ô không tô” bao gồm **không có dữ liệu** hoặc **dưới 1.500 phiên**, vì vậy trong báo cáo thực tế nên dùng **ký hiệu/hatch hoặc một bảng count đi kèm** để phân biệt hai lý do. Màu 0–20% được giữ **cố định**; nếu tự co palette theo từng nhóm, màu sắc có thể gây hiểu sai về độ chênh.

### Ô 14 — Heatmap khu × khoảng giá để phát hiện yếu tố trộn

~~~python
market_price = (
    listings.groupby(
        ["market", "price_bin"],
        observed=True,
    )
    .agg(
        n_listings=("listing_id", "nunique"),
        views=("sessions_view_listing", "sum"),
        confirmed=("sessions_confirmed", "sum"),
    )
    .reset_index()
)
market_price["rate"] = (
    market_price["confirmed"] / market_price["views"]
)

market_rate = market_price.pivot(
    index="market",
    columns="price_bin",
    values="rate",
).reindex(["A", "B", "C"])

assert market_rate.shape == (3, 6)
assert market_rate.notna().sum().sum() == 6

fig, ax = plt.subplots(figsize=(10, 3.8))
sns.heatmap(
    market_rate,
    mask=market_rate.isna(),
    annot=True,
    fmt=".1%",
    cmap="YlGnBu",
    vmin=0,
    vmax=0.20,
    cbar_kws={"label": "Weighted conversion"},
    ax=ax,
)

ax.set(
    xlabel="Khoảng giá (triệu VND/đêm)",
    ylabel="Khu",
    title="Theo khu: mức giá cao hơn có conversion thấp hơn",
)
plt.tight_layout()
plt.show()
~~~

Trong mỗi khu, hai khoảng giá được thiết kế theo baseline **cao–thấp khác nhau**. Các ô trắng là **không có listing ở tổ hợp khu × giá**, không phải **0% conversion**. Heatmap này cho thấy lý do quan hệ gộp cần được điều tra theo nhóm.

### Ô 15 — Correlation heatmap và cảnh báo biến tỷ số

~~~python
numeric_features = [
    "price_million_vnd",
    "sessions_view_listing",
    "sessions_confirmed",
    "conversion_rate",
]

pearson_matrix = listings[
    numeric_features
].corr(method="pearson")

spearman_matrix = listings[
    numeric_features
].corr(method="spearman")

assert pearson_matrix.shape == (4, 4)
assert spearman_matrix.shape == (4, 4)
np.testing.assert_allclose(
    np.diag(pearson_matrix.to_numpy()), np.ones(4)
)
np.testing.assert_allclose(
    pearson_matrix.to_numpy(),
    pearson_matrix.to_numpy().T,
)

fig, ax = plt.subplots(figsize=(7, 5))
sns.heatmap(
    pearson_matrix,
    annot=True,
    fmt=".2f",
    cmap="BrBG",
    center=0,
    vmin=-1,
    vmax=1,
    square=True,
    cbar_kws={"label": "Pearson r"},
    ax=ax,
)

ax.set_title("Correlation heatmap — mô tả, không nhân quả")
plt.tight_layout()
plt.show()
~~~

`sessions_confirmed` được tạo từ số lượt xem và tỷ lệ conversion, nên tương quan giữa các biến này có thể phản ánh **cấu trúc định nghĩa**, không chỉ một mối liên hệ kinh doanh độc lập. Correlation heatmap phù hợp để **ưu tiên cặp cần kiểm tra bằng scatter**, không thay thế scatter, nhóm, độ bất định hoặc thiết kế nhân quả.

### Ô 16 — Kiểm tra độ nhạy với cách chia bins

~~~python
# Hai mức phân giải khác nhau cho BIẾN GIÁ.
# Tỷ lệ theo ô vẫn dùng SUM confirmed / SUM views.
bin_sets = {
    "coarse": [0, 1.0, 1.5, 2.5],
    "fine": [0, 0.8, 1.1, 1.4, 1.7, 2.0, 2.5],
}

sensitivity_rows = []
for label, edges in bin_sets.items():
    tmp = listings.copy()
    tmp["price_group"] = pd.cut(
        tmp["price_million_vnd"],
        bins=edges,
        include_lowest=True,
    )
    grouped = (
        tmp.groupby("price_group", observed=True)
        .agg(
            n_listings=("listing_id", "nunique"),
            views=("sessions_view_listing", "sum"),
            confirmed=("sessions_confirmed", "sum"),
        )
        .reset_index()
    )
    grouped["rate"] = (
        grouped["confirmed"] / grouped["views"]
    )
    grouped["bin_scheme"] = label
    sensitivity_rows.append(grouped)

sensitivity = pd.concat(
    sensitivity_rows, ignore_index=True
)

assert set(sensitivity["bin_scheme"]) == {
    "coarse", "fine"
}
assert sensitivity["rate"].between(0, 1).all()

for scheme, part in sensitivity.groupby("bin_scheme"):
    assert int(part["n_listings"].sum()) == 240
    assert int(part["views"].sum()) == total_views
    assert int(part["confirmed"].sum()) == total_confirmed

print(sensitivity.round(4).to_string(index=False))
~~~

Khi đổi cách chia giá, một ô có thể trộn nhiều khu hơn hoặc ít hơn, khiến tỷ lệ nhìn thấy khác đi. **Tổng tử số, mẫu số phải không đổi** nếu bins bao phủ toàn dữ liệu không trùng lặp. Nếu một scheme làm tổng khác đi, có thể có **giá ngoài biên hoặc NA**, chưa nên so màu.

### Ô 17 — Lưu biểu đồ kèm metadata để tái lập

~~~python
# Ví dụ thao tác lưu trong notebook người học khi cần.
# Bài biên soạn không chạy đoạn này và không tạo file.
fig, ax = plt.subplots(figsize=(9, 5))

sns.scatterplot(
    data=listings,
    x="price_million_vnd",
    y="conversion_rate",
    hue="market",
    alpha=0.55,
    s=42,
    ax=ax,
)

ax.yaxis.set_major_formatter(PercentFormatter(1))
ax.set(
    xlabel="Giá niêm yết (triệu VND/đêm)",
    ylabel="Confirmed / viewed sessions (%)",
    title="Quan hệ giá và conversion theo khu — dữ liệu giả định",
)
ax.text(
    0.01, -0.23,
    "1 điểm = 1 listing; 240 listing; "
    "view window 05–11/10/2026 UTC; outcomes mature 19/10/2026.",
    transform=ax.transAxes,
    fontsize=9,
)
plt.tight_layout()
# Khi thực hành, mở dòng sau để lưu:
# fig.savefig("scatter_price_conversion_demo.png", dpi=180,
#             bbox_inches="tight")
plt.show()
~~~

Một biểu đồ chuyển vào slide hoặc báo cáo nên có **chú thích nguồn, kỳ dữ liệu, n, định nghĩa biến, đơn vị, điều kiện lọc, tác giả/ngày tạo và cách tái lập**. Nếu phần báo cáo được copy khỏi notebook, metadata phải đi theo, tránh một điểm scatter bị hiểu nhầm là một phiên hay một khách.

## 10. Hướng dẫn đọc biểu đồ theo thứ tự thay vì nhìn màu trước

Khi nhận một scatter hoặc heatmap từ đồng nghiệp, hãy hỏi theo trình tự:

1. **Câu hỏi:** người làm biểu đồ đang muốn thấy quan hệ gì và hỗ trợ quyết định nào?
2. **Grain:** một điểm/ô đếm cái gì: khách, tin, booking hay phiên xem?
3. **Cửa sổ:** giai đoạn nào, cùng maturity/cutoff, có trùng lặp quan sát không?
4. **Trục:** X và Y có đơn vị, trục log/linear, thang đầy đủ và điểm gốc rõ không?
5. **Màu:** màu đang thể hiện count, tổng lượt xem, trung bình, tỷ lệ, correlation hay chênh so mốc?
6. **Mẫu số:** nếu là tỷ lệ, được tính bằng tổng numerator/tổng denominator hay trung bình các tỷ lệ?
7. **Chất lượng ô:** ô trống có nghĩa gì, có mask ít mẫu không, có thể xem count matrix không?
8. **Nhóm:** khu, loại tin, ngày, nguồn traffic có ảnh hưởng cả X và Y không?
9. **Ngoại lệ:** điểm cực trị có dữ liệu đáng tin không, hoặc là logging/giá bất thường?
10. **Diễn giải:** biểu đồ mô tả correlation hay có thiết kế giúp kết luận causality?

**Không bắt đầu bằng:** “Màu xanh nhiều hơn đỏ, có nghĩa KPI tốt hơn”. Màu chỉ có nghĩa sau khi biết **colorbar và đơn vị**.

## 11. Sai lầm phổ biến và cách khắc phục

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Một chấm = listing nhưng diễn giải như một khách | Sai grain, có thể sai đơn vị suy luận | Ghi “1 điểm = 1 listing” |
| Conversion vẽ bằng 0,08 nhưng trục ghi “0,08%” | Sai gấp 100 lần | Dùng formatter %, kiểm tra dữ liệu 0–1 |
| Gộp A/B/C rồi kết luận tăng giá tăng chuyển đổi | Confounding và Simpson | Tô màu/facet theo khu, kiểm tra đặc điểm nền |
| Lấy `mean(conversion_rate)` làm tỷ lệ theo phiên | Tin ít phiên được trọng số ngang tin nhiều phiên | Tổng confirmed / tổng views |
| Thay ô NA thành 0% | Không có dữ liệu ≠ không có chuyển đổi | Giữ NA/mask và legend |
| Một phiên đã xem nhiều tin bị cộng thành nhiều “user duy nhất” | Double count | Chốt grain, attribution và distinct key |
| Mẫu số nhỏ nhưng màu đậm nhất | High variance | Ghi n/denominator, ngưỡng hiển thị |
| Đổi bins đến khi xu hướng đẹp | Selection/độ nhạy không công bố | Công bố rule, so nhiều độ phân giải |
| Heatmap count bị đọc như heatmap conversion | Trộn đại lượng | Cbar đơn vị, title chính xác |
| Correlation matrix tự co màu -0,2 đến 0,2 thành hai cực mạnh | Phóng đại khác biệt | Khóa vmin=-1, vmax=1, center=0 |
| Chỉ nhìn Pearson r≈0 và nói “không có quan hệ” | Quan hệ cong/chữ U, outlier có thể bị bỏ qua | Xem scatter, Spearman, nhóm |
| Dùng đường hồi quy khớp như bằng chứng tác động | Tương quan không nhân quả | Ghi “mô tả”, thiết kế nhân quả riêng |
| Tăng kích thước điểm theo views nhưng không có legend | Người đọc không biết chấm lớn nghĩa gì | Có legend kích thước hoặc heatmap tổng views |
| Overplot khiến 100 điểm giống 1 điểm | Che mật độ | Alpha/jitter/hexbin/count |
| Scatter giá với doanh thu không nói doanh thu chứa giá trong công thức | Correlation có yếu tố cơ học | Phân tích định nghĩa biến và denominators |
| So heatmap hai nhóm nhưng scale màu tự đổi | Không thể so trực quan trực tiếp | Cùng vmin/vmax |
| Cho trục Y 12,0–12,1% nhưng không chú thích | Thổi phồng khác biệt nhỏ | Ghi phạm vi, lý do zoom và baseline |
| Thêm loạt điểm bất thường rồi loại nếu không đẹp | Selection hậu nghiệm | Rule QC có log, báo sensitivity |
| Chỉ cho dashboard kết quả nhưng không ghi cửa sổ | Maturity/cutoff có thể sai | Ghi thời gian, watermark, event definition |
| Bỏ qua khả năng giá khác theo loại tài sản | Confounding | Phân nhóm, điều chỉnh/matching theo câu hỏi |
| Tô màu chỉ bằng đỏ–xanh không có số | Khó đọc với người mù màu | Palette phù hợp, annotate và legend |

## 12. Bài tập thực hành

**Bài 1 — Grain.** Một bảng có một dòng **phiên xem tin** nhưng quản lý muốn vẽ **mỗi chấm là một tin** với giá trung bình tuần và conversion. Cần gộp dữ liệu theo khóa nào? Cần tính lại tử số/mẫu số ra sao?

**Bài 2 — Tỷ lệ cơ bản.** Một tin có 1.000 phiên xem và 80 phiên confirmed. Tính tỷ lệ và giải thích đơn vị. Nếu không có phiên xem, có được gán tỷ lệ bằng 0% không?

**Bài 3 — So trong từng khu.** Dùng bảng sáu tin: tính chênh conversion khi chuyển từ mức giá thấp sang cao trong A, B, C. Độ dốc mô tả theo **pp/triệu VND** của mỗi cặp là bao nhiêu?

**Bài 4 — So nhóm giá gộp.** Chia sáu tin theo giá dưới 1,40 triệu và từ 1,40 triệu trở lên. Tính conversion theo **tổng phiên**, rồi nêu vì sao kết luận có thể ngược với phân tích trong khu.

**Bài 5 — Weighted hay unweighted?** Một ô có tin S 20 phiên/4 confirmed và tin L 980 phiên/98 confirmed. Tính (a) trung bình hai tỷ lệ tin; (b) tỷ lệ theo tổng phiên. Hai phép trả lời hai câu hỏi nào?

**Bài 6 — Scatter và overplot.** Có 50.000 listing, giá làm tròn đến 100.000 VND và conversion chỉ lưu một chữ số thập phân. Vì sao scatter mặc định sẽ che dữ liệu? Nêu hai cách xử lý và rủi ro dùng jitter quá mạnh.

**Bài 7 — Heatmap count.** Một ô chứa 12 listing, tổng 4.000 phiên; ô khác chứa 5 listing, tổng 8.000 phiên. Nếu màu là **số listing**, ô nào đậm hơn? Nếu màu là **tổng phiên**, kết luận có đổi không?

**Bài 8 — Ô không có dữ liệu.** Trong heatmap có ô không có listing và ô có 100 phiên nhưng 0 confirmed. Có được tô cùng màu 0% không? Vì sao?

**Bài 9 — Chia bins.** Khi đổi từ bins giá 0,5 triệu sang bins 0,2 triệu, một số ô tỷ lệ nhảy từ 10% lên 25%. Có thể kết luận rằng tác động giá mạnh lên không? Cần kiểm tra gì trước?

**Bài 10 — Pearson và Spearman.** Mô tả một trường hợp Pearson gần 0 nhưng vẫn có quan hệ phi tuyến mạnh. Spearman có nhất thiết phát hiện mọi quan hệ như thế không?

**Bài 11 — Correlation heatmap.** Biến `sessions_confirmed` và `conversion_rate` có thể tương quan cao vì lý do toán học nào? Khi nhìn một ô correlation màu đậm, cần kiểm tra gì ngoài r?

**Bài 12 — Phân nhóm.** Nếu toàn mẫu cho tương quan giá–conversion dương, nhưng trong khu A/B/C tương quan âm, có nên khuyến nghị tăng giá để tăng booking? Hãy nêu một bước phân tích mô tả và một bước nghiên cứu nhân quả phù hợp.

**Bài 13 — Độ nhạy của màu.** Hai heatmap conversion, một vùng biến thiên 7–9%, một vùng 10–14%. Nếu mỗi heatmap tự scale màu riêng, người đọc có thể hiểu nhầm điều gì? Cách sửa?

**Bài 14 — Kiểm tra số liệu.** Bảng 240 tin có 2.400 phiên confirmed, tổng 24.000 views; code heatmap sau groupby chỉ còn 23.500 views. Kết luận nào cần kiểm tra trước khi xem màu của heatmap?

**Bài 15 — Lập báo cáo.** Viết 5–7 câu giải thích một scatter giá–conversion và heatmap khu×giá từ dữ liệu giả định. Phải nêu grain, đơn vị, mẫu số, Simpson, không kết luận nhân quả và hướng kiểm tra tiếp.

**Bài 16 — Thiết kế chart cho stakeholder.** Với nhu cầu “khu nào có nhiều tin giá cao và khu đó có conversion tốt không?”, đề xuất **hai** biểu đồ chính và một bảng kiểm tra; nói rõ màu biểu diễn count hay weighted rate.

### Đáp án tự đối chiếu

1. **Bài 1:** Gộp về đúng **một hàng/listing** trong cùng kỳ. Tử số là số phiên có booking confirmed được quy đúng tin (không đếm trùng), mẫu số là số phiên xem tin hợp lệ. Giá phải có quy tắc thời gian, ví dụ giá tại thời điểm view hoặc giá đại diện tuần đã chốt; không lấy giá của phiên cuối mà không giải thích.
2. **Bài 2:** \(80/1000=\boxed{8\%}\), đơn vị **phiên xem được confirmed/phiên xem**. Nếu denominator 0, rate **NA**, không phải 0%.
3. **Bài 3:** Mỗi khu chênh **−2 pp** khi giá tăng **+0,40 triệu VND**; độ dốc \(-2/0{,}4=\boxed{-5\text{ pp/triệu VND}}\), chỉ là chênh mô tả giữa hai tin.
4. **Bài 4:** Dưới 1,40 triệu: \(260/3000\approx\boxed{8{,}67\%}\); từ 1,40 triệu: \(400/3000\approx\boxed{13{,}33\%}\). Dấu **dương** khi gộp là do cơ cấu khu; bên trong từng khu giá cao hơn gắn với rate thấp hơn.
5. **Bài 5:** Trung bình listing \((20\%+10\%)/2=\boxed{15\%}\); theo phiên \((4+98)/(20+980)=\boxed{10{,}2\%}\). Một cái chọn **tin trung bình**, một cái chọn **phiên trung bình**.
6. **Bài 6:** Nhiều điểm trùng tọa độ che mật độ. Dùng `alpha` và chấm nhỏ, **hexbin/2D count heatmap**, hoặc jitter nhỏ có ghi chú. Jitter quá mạnh tạo cấu trúc/giá trị ngoài bins giả.
7. **Bài 7:** Count listing: ô **12 tin** đậm hơn. Total views: ô **8.000 phiên** đậm hơn nếu cùng palette/scale. Màu chỉ có ý nghĩa theo đơn vị của colorbar.
8. **Bài 8:** **Không.** Ô không có listing là **NA**, còn 0/100 là **0% conversion được quan sát**. Cần mask/legend và có thể hiển thị mẫu số.
9. **Bài 9:** Chưa thể nói “tác động giá mạnh lên”; bins nhỏ làm mẫu số mỗi ô giảm, mix phân khúc đổi và tỷ lệ nhiễu hơn. Kiểm tra n, tổng views, market mix và sensitivity nhiều bins.
10. **Bài 10:** Quan hệ chữ **U** đối xứng quanh trung tâm có thể có Pearson gần 0 dù Y biến đổi mạnh theo X; Spearman cũng có thể gần 0 vì quan hệ **không đơn điệu**. Xem scatter/quan hệ phi tuyến.
11. **Bài 11:** Rate \(=\text{confirmed}/\text{views}\), nên cùng dùng thành phần confirmed và phụ thuộc denominator. Cần xem scatter, nhóm, outlier, n, cách đo và công thức metric, không đọc r như causal effect.
12. **Bài 12:** **Không.** Quan hệ dương gộp có thể do khu có cả giá và nhu cầu nền cao. Vẽ scatter/facet theo khu, phân tích nhạy cảm/covariates; nếu muốn tác động tăng giá, thiết kế price experiment hoặc quasi-experiment phù hợp.
13. **Bài 13:** Màu “đậm” ở vùng 7–9% có thể trông mạnh bằng vùng 10–14%, che khác biệt tuyệt đối. Khóa **vmin/vmax chung** và ghi colorbar/đơn vị.
14. **Bài 14:** **Có mất 500 views khi chia bins/groupby.** Kiểm tra giá/views ngoài biên, NA, filter, nhãn group và cách join; không xuất heatmap tỷ lệ trước khi đối soát tổng tử/mẫu.
15. **Bài 15:** Có thể viết: “Mỗi điểm scatter là một listing; trục X là giá niêm yết triệu VND/đêm và trục Y là tỷ lệ phiên xem tin dẫn đến booking confirmed. Dữ liệu giả định gồm ba khu A/B/C và cửa sổ phiên xem bảy ngày. Nhìn tổng thể, tin giá cao tập trung tại khu có tỷ lệ nền cao, nhưng trong mỗi khu giá cao hơn lại đi với conversion thấp hơn. Heatmap khu×giá sử dụng **tổng confirmed/tổng views** và để trống các ô không có listing. Kết quả phản ánh mối liên hệ mô tả và cơ cấu nhóm, không chứng minh tăng giá giúp booking tăng. Cần kiểm tra độ chín outcome, đặc điểm tin, traffic mix và thiết kế nghiên cứu phù hợp trước quyết định giá.”
16. **Bài 16:** (a) **Count heatmap** khu × giá với màu là **số tin**, cho biết khu nào có nhiều tin giá cao; (b) **weighted conversion heatmap** khu × giá với màu là **tổng confirmed/tổng phiên**, có mask ô ít mẫu. Kèm bảng n tin, tổng views, tổng confirmed và rate để đối soát.

## 13. Checklist tạo và đánh giá biểu đồ

### Trước khi vẽ

- [ ] Câu hỏi và quyết định kinh doanh được viết thành **cặp biến** và một hoặc vài giả thuyết khám phá.
- [ ] Grain rõ: **1 tin/điểm**, hoặc nếu khác thì ghi rõ.
- [ ] Định nghĩa giá, kỳ xem tin, outcome confirmed, attribution và maturity đồng nhất.
- [ ] Khóa listing, phiên, booking được chống trùng theo đúng nguyên tắc.
- [ ] Missing, denominator 0, giá âm/0 bất thường và giá ngoài phân phối được kiểm tra.
- [ ] Tử số không vượt mẫu số khi metric là converted session rate.
- [ ] Phân khúc khu/loại tin được định nghĩa và có nguồn đáng tin.
- [ ] Có bảng tổng tử/mẫu để đối soát với các phép groupby/bins.

### Khi vẽ scatter

- [ ] Trục X/Y có **tên, đơn vị và thang**.
- [ ] Ghi rõ **một chấm đại diện cho gì**.
- [ ] Nếu dùng màu, kích thước hoặc hình dạng, có legend và không lạm dụng.
- [ ] Đã xem overplotting, alpha/jitter/hexbin nếu có nhiều chấm trùng.
- [ ] Nếu dùng facet, thang trục đồng nhất khi mục tiêu là so nhóm.
- [ ] Có kiểm tra outlier và cấu trúc phi tuyến; không đọc r như toàn bộ quan hệ.
- [ ] Mọi đường xu hướng được ghi là mô tả, không khẳng định nhân quả.

### Khi vẽ heatmap

- [ ] Giá trị màu là **count, tổng views, weighted rate, correlation hay chênh**, đã nêu rõ.
- [ ] Nếu có tỷ lệ, tính **tổng numerator/tổng denominator** theo đúng estimand.
- [ ] Bins được công bố cùng biên trái/phải và chính sách NA/out-of-range.
- [ ] Ô không có dữ liệu khác rõ ô giá trị 0; ô ít mẫu có mask/n và chú thích.
- [ ] Palette là sequential/diverging theo ý nghĩa và colorbar có đơn vị.
- [ ] Khi so hai heatmap, thang màu cố định để tránh phóng đại.
- [ ] Đã thử sensitivity với bins và xem quan hệ theo phân khúc.
- [ ] Correlation matrix dùng miền **−1 đến +1** và không bị diễn giải thành quan hệ nhân quả.

### Trước khi bàn giao

- [ ] Ghi nguồn, ngày chốt, cửa sổ dữ liệu, cỡ mẫu và định nghĩa event.
- [ ] Nêu rõ quan hệ **gộp** và **trong nhóm** có thể khác chiều do cơ cấu.
- [ ] Có một đoạn ngắn giải thích **phát hiện, bất định, giới hạn và hành động tiếp theo**.
- [ ] Có đối soát số liệu của heatmap với bảng gốc.
- [ ] Hình dễ đọc ở kích thước trình chiếu, có legend/caption và text thay thế cần thiết.
- [ ] Không đề xuất tăng/giảm giá chỉ dựa trên tương quan.

## Ghi nhớ

- **Scatter nhìn từng điểm; heatmap nhìn giá trị đã gộp vào ô.** Cả hai đều cần đúng grain và chú thích.
- **Mỗi điểm là một tin**, không phải một phiên. Tỷ lệ chuyển đổi tin chỉ có ý nghĩa khi denominator phiên đủ và được quy đúng tin.
- **Heatmap count** và **heatmap rate** trả lời câu hỏi khác nhau. Rate theo phiên phải là **tổng confirmed/tổng views**, không tự lấy trung bình tỷ lệ tin.
- **Ô NA/không có dữ liệu khác 0% conversion**; phải kiểm tra ô ít mẫu và công bố bins.
- **Simpson's paradox có thể đảo dấu quan hệ**: trong A/B/C giá cao hơn đi với conversion thấp hơn, nhưng khi gộp cơ cấu khu, nhóm giá cao lại có conversion cao hơn.
- **Pearson/Spearman là công cụ mô tả quan hệ**, không chứng minh nguyên nhân và không thay thế scatter/nhóm.
- **Màu, kích thước, facet và thang trục là quyết định phân tích**. Palette tự co hoặc thiếu colorbar có thể làm người đọc hiểu sai.
- **Đối soát tổng tử/mẫu sau binning** là kiểm tra không thể thiếu trước khi công bố heatmap.
- **Khuyến nghị kinh doanh cần bằng chứng phù hợp câu hỏi**; muốn nói tăng giá gây thay đổi booking, cần thiết kế nhân quả riêng.

Tư duy **“định nghĩa đơn vị và metric → đối soát dữ liệu → nhìn từng điểm bằng scatter → nhìn phân bố/mẫu số bằng heatmap → kiểm tra nhóm, bins và thang màu → phát biểu quan hệ có giới hạn → đề xuất bước phân tích tiếp theo”** giúp người làm DATA_ANALYTICS tạo biểu đồ đẹp **và đúng**, phục vụ quyết định thay vì kể một câu chuyện ngẫu nhiên từ hình ảnh.
