# Trình bày dự báo, ước lượng hệ số và giới hạn của mô hình

Một bảng kết quả hồi quy có thể chứa hàng chục con số: hệ số, sai số chuẩn, p-value, \(R^2\), dự báo từng dòng và khoảng tin cậy. Nhưng người ra quyết định thường cần câu trả lời rõ ràng hơn: **“Tuần tới dự kiến có bao nhiêu booking, những yếu tố nào đi cùng sự thay đổi đó, và có thể tin kết quả tới mức nào?”**

Trong **DATA_ANALYTICS**, hồi quy là công cụ nối câu hỏi kinh doanh với một mô hình định lượng: dùng Python hoặc R để khám phá dữ liệu, ước lượng mối liên hệ, kiểm định giả thuyết, phân tích phân khúc, thử nghiệm hoặc dự báo, rồi đề xuất hành động có căn cứ. Giá trị của mô hình không chỉ nằm ở việc chạy được thuật toán, mà còn ở **cách trình bày đúng ý nghĩa, độ bất định và phạm vi áp dụng**.

Bài này thuộc chương **Hồi quy cho phân tích**, tập trung vào ba đầu ra cần bàn giao cùng nhau:

1. **Dự báo:** giá trị được dự báo, kỳ dự báo, điều kiện đầu vào, sai số trên dữ liệu chưa dùng huấn luyện và khoảng dự báo.
2. **Ước lượng hệ số:** chiều, độ lớn, đơn vị, khoảng tin cậy và ý nghĩa có điều kiện của từng biến giải thích.
3. **Giới hạn mô hình:** sai lệch chọn mẫu, biến bị bỏ sót, phụ thuộc theo thời gian, ngoại suy, dữ liệu rò rỉ, thay đổi chính sách và những điều mô hình **không chứng minh được**.

**Toàn bộ số liệu booking, ngân sách marketing, lịch khuyến mại và kịch bản doanh thu trong bài là dữ liệu minh họa tự tạo**, không phải dữ liệu hoạt động của doanh nghiệp thực. Các ô Python là ví dụ để người học chạy lại; lượt biên soạn Markdown **không thực thi Python hoặc làm Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giá trị dự báo có điều kiện**, **hệ số hồi quy ước lượng** và **tác động nhân quả**.
2. Trình bày phương trình hồi quy tuyến tính với **đơn vị của biến, mức tham chiếu của biến nhị phân và phạm vi dữ liệu**.
3. Diễn giải **hệ số, sai số chuẩn, khoảng tin cậy, p-value** đúng mức, không đánh đồng “có ý nghĩa thống kê” với lợi ích kinh doanh.
4. Phân biệt **khoảng tin cậy cho trung bình điều kiện** với **khoảng dự báo cho quan sát mới**.
5. Đánh giá khả năng dự báo bằng **holdout theo thời gian**, MAE, RMSE, bias và baseline hợp lệ.
6. Lập bảng dự báo theo **kịch bản đầu vào đã biết**, cùng cảnh báo về ngoại suy và điều kiện duy trì mô hình.
7. Kiểm tra nguy cơ **data leakage, confounding, multicollinearity, heteroskedasticity, autocorrelation, drift** và cấu trúc outcome không phù hợp.
8. Biết khi nào cần cân nhắc **Poisson/Negative Binomial**, mô hình chuỗi thời gian, hồi quy logistic hoặc phương pháp nhân quả thay vì OLS tuyến tính đơn giản.
9. Viết báo cáo một trang giúp người dùng kết quả thấy **độ lớn, độ bất định, bằng chứng đánh giá và giới hạn** trước khi hành động.
10. Tự dựng ví dụ pandas/statsmodels có đối soát đầu vào, fit, kiểm tra holdout, dự báo và bảng bàn giao.

## 2. Câu hỏi kinh doanh và hợp đồng dữ liệu

**Câu hỏi minh họa:** “Với ngân sách và lịch khuyến mại đã lên kế hoạch, mô hình dự báo bao nhiêu **booking được xác nhận mỗi tuần**? Hệ số ngân sách/khuyến mại đang nói gì, và khi nào không nên dùng nó để quyết định tăng chi?”

### 2.1. Xác định estimand và grain

| Thành phần | Định nghĩa trong bài |
| --- | --- |
| **Đơn vị quan sát** | Một tuần hoạt động, không phải một booking hay một khách |
| **Khóa** | `week_start`: ngày thứ Hai bắt đầu tuần, duy nhất |
| **Biến kết quả `Y`** | `confirmed_bookings`: **số booking confirmed trong tuần**, đơn vị booking/tuần |
| **Biến `X₁`** | `spend_million_vnd`: ngân sách marketing ghi nhận trong tuần, **triệu VND/tuần** |
| **Biến `X₂`** | `promotion`: 1 nếu tuần có khuyến mại theo kế hoạch, 0 nếu không |
| **Biến `X₃`** | `peak_calendar`: 1 nếu tuần thuộc nhóm nhu cầu cao theo lịch **đã biết trước**, 0 nếu không |
| **Biến `X₄`** | `week_no`: chỉ số tuần liên tiếp, bắt đầu từ 1 |
| **Chiều tốt của KPI** | Booking confirmed nhiều hơn chỉ có thể tốt **nếu lợi nhuận, chất lượng và các guardrail không xấu đi** |
| **Thời gian dữ liệu giả định** | 50 tuần bắt đầu từ **05/01/2026** đến tuần **14/12/2026** |
| **Kiểm tra ngoài mẫu** | 38 tuần đầu để fit; **12 tuần cuối** để đánh giá |
| **Tuần cần dự báo** | Tuần bắt đầu **21/12/2026**, tức `week_no = 51` |
| **Cơ chế dữ liệu** | Ví dụ tổng hợp có quy luật và nhiễu ngẫu nhiên, không phải thí nghiệm nhân quả |

**Lưu ý grain:** số booking trong tuần không đồng nghĩa số **khách** có ít nhất một booking hay tỷ lệ chuyển đổi **phiên truy cập**. Một khách có thể đặt nhiều booking. Trước khi fit, phải định nghĩa event confirmed, timezone, quy tắc hủy/hoàn, chốt cuối kỳ và chống đếm trùng.

### 2.2. Vì sao biến đầu vào phải có trước lúc dự báo?

Dự báo tuần 21/12 chỉ có giá trị vận hành nếu tại thời điểm ra quyết định ta **đã biết hoặc có kế hoạch đáng tin** cho ngân sách, lịch khuyến mại và cờ lịch nhu cầu cao.

- Ngân sách **đã lên kế hoạch** có thể dùng làm đầu vào kịch bản.
- `peak_calendar` phải dựa trên lịch xác lập **trước tuần cần dự báo**, không được tính từ **chính số booking của tuần đó**.
- `week_no` biết chắc theo lịch.
- Không được đưa **tổng booking cùng tuần, doanh thu cuối tuần hay số khách chuyển đổi đã phát sinh** vào biến giải thích khi tuyên bố dự báo trước tuần đó.

Khi một biến chỉ được biết **sau** khi kết quả xảy ra, việc dùng nó lúc kiểm tra mô hình tạo **rò rỉ thông tin (data leakage)** và làm sai đánh giá khả năng dự báo thật.

## 3. Phương trình hồi quy và ba thứ cần tách

Trong minh họa, xét hồi quy tuyến tính có điều kiện:

\[
Y_t=\beta_0+\beta_1 X_{1t}+\beta_2 X_{2t}
+\beta_3 X_{3t}+\beta_4 t+\varepsilon_t.
\]

Trong đó:

- \(Y_t\): số booking confirmed của tuần \(t\).
- \(X_{1t}\): ngân sách marketing, đơn vị **triệu VND**.
- \(X_{2t}\): cờ khuyến mại 0/1.
- \(X_{3t}\): cờ tuần nhu cầu cao theo lịch 0/1.
- \(t\): số thứ tự tuần.
- \(\varepsilon_t\): phần sai khác không được giải thích bởi các biến trong mô hình.

Giá trị trung bình có điều kiện theo mô hình:

\[
E[Y_t\mid X_t]
=\beta_0+\beta_1 X_{1t}+\beta_2 X_{2t}
+\beta_3 X_{3t}+\beta_4 t.
\]

Sau khi fit trên tập huấn luyện, ta có:

\[
\boxed{
\widehat Y_t
=\widehat\beta_0+\widehat\beta_1 X_{1t}
+\widehat\beta_2 X_{2t}
+\widehat\beta_3 X_{3t}+\widehat\beta_4 t
}.
\]

**Ba lớp thông tin khác nhau:**

| Đầu ra | Câu hỏi trả lời | Những điều không tự chứng minh |
| --- | --- | --- |
| **Dự báo `Ŷ`** | Với đầu vào đã nêu, mô hình dự kiến **bao nhiêu booking/tuần**? | Giá trị thật tương lai sẽ bằng đúng `Ŷ` |
| **Hệ số `β̂`** | Nếu giữ các biến còn lại cố định, biến này **liên hệ với trung bình outcome** thế nào theo mô hình? | Thay đổi chủ động biến ấy sẽ **gây ra** đúng mức tăng/giảm |
| **CI/PI và kiểm tra ngoài mẫu** | Độ bất định theo mô hình, mức sai số thực nghiệm ra sao? | Mọi nguồn sai lệch hoặc thay đổi tương lai đã được tính hết |

Mô hình có thể **dự báo khá tốt mà hệ số không có ý nghĩa nhân quả**. Ngược lại, một hệ số được ước lượng có ý nghĩa thống kê chưa bảo đảm **dự báo ngoài mẫu tốt** khi mùa vụ hoặc cơ chế kinh doanh đổi.

## 4. Tình huống dữ liệu giả định dùng xuyên suốt

Để minh họa, ta tạo 50 tuần có quy luật giả định trước khi cộng nhiễu:

\[
\mu_t
=65+3{,}8\,X_{1t}+17\,X_{2t}
+12\,X_{3t}+0{,}45t.
\]

Số booking quan sát được được tạo gần như:

\[
Y_t=\operatorname{round}(\mu_t+\epsilon_t),
\qquad \epsilon_t\sim\mathcal N(0,7^2).
\]

Đây là **cơ chế sinh dữ liệu do tác giả bài học tự đặt**; các hệ số 65, 3,8, 17, 12 và 0,45 **không phải hệ số hồi quy đã ước lượng**. Người học sẽ dùng dữ liệu có nhiễu và tự fit để tìm \(\widehat\beta\). Kết quả fit **không nhất thiết bằng đúng** các hệ số sinh dữ liệu vì có ngẫu nhiên và làm tròn số đếm.

### 4.1. Thử một phép tính bằng tay

Với tuần 51 giả định đã biết:

- ngân sách marketing **14 triệu VND/tuần**;
- khuyến mại **có**, tức `promotion = 1`;
- là tuần được đánh dấu nhu cầu cao, tức `peak_calendar = 1`;
- `week_no = 51`;

giá trị nền **của cơ chế tạo dữ liệu giả định** trước nhiễu và làm tròn là:

\[
65+3{,}8\times14+17\times1
+12\times1+0{,}45\times51
=\boxed{170{,}15\text{ booking/tuần}}.
\]

**Đây không phải kết quả dự báo mà mô hình fit bắt buộc phải in ra**, và 170,15 không có nghĩa tồn tại 0,15 booking thật. Một dự báo trung bình **có thể là số lẻ** dù số booking thực tế là số nguyên. Bảng báo cáo có thể làm tròn cho người đọc, nhưng phép tính/đối soát nên giữ giá trị chưa làm tròn.

Nếu khuyến mại đổi từ 1 thành 0 trong **cơ chế sinh dữ liệu đã chỉ định**, giữ các biến khác không đổi, giá trị nền giảm 17 booking. Với **dữ liệu kinh doanh quan sát thật**, không được lấy chênh kịch bản của hồi quy như **hiệu ứng nhân quả của khuyến mại** nếu chưa có thiết kế nhận diện tương ứng.

### 4.2. Vì sao có 50 tuần chứ không dùng một bảng 4 dòng?

Mục tiêu không chỉ là minh họa hệ số mà còn đánh giá **sai số dự báo theo thời gian**. Bốn dòng dễ giúp cộng tay, nhưng không đủ để làm một mô hình nhiều biến có đánh giá ngoài mẫu hợp lý. 50 tuần ở đây vẫn là **mẫu nhỏ cho dự báo thực tế**, nên các kết quả chỉ nên dùng để học cách trình bày.

## 5. Trình bày bảng hệ số hồi quy

Một bảng hệ số tốt cần trả lời: **biến nào, một đơn vị thay đổi nghĩa là gì, chiều liên hệ, độ lớn, mức không chắc chắn và phạm vi áp dụng**.

### 5.1. Cách đọc hệ số theo đơn vị

| Hệ số | Diễn giải **có điều kiện** khi giữ các biến khác cố định | Cảnh báo |
| --- | --- | --- |
| \(\widehat\beta_0\) — intercept | Trung bình dự báo khi ngân sách=0, không khuyến mại, không peak, tuần=0 | **Week 0 và ngân sách 0 ngoài phạm vi dữ liệu**; intercept chủ yếu là mốc toán học |
| \(\widehat\beta_1\) — ngân sách | Khi ngân sách cao hơn **1 triệu VND/tuần**, trung bình dự báo thay đổi khoảng \(\widehat\beta_1\) **booking/tuần**, giữ các biến khác | Liên hệ thống kê, **không tự là ROI hoặc causal uplift** |
| \(\widehat\beta_2\) — khuyến mại | Chênh trung bình dự báo **promotion=1 so với 0**, cùng ngân sách/lịch/tuần | Nếu lịch khuyến mại đi cùng nhu cầu/ưu đãi khác, có thể confounding |
| \(\widehat\beta_3\) — lịch peak | Chênh trung bình dự báo giữa cờ peak=1 và 0 tại các biến khác cố định | Không tự chứng minh peak tạo ra booking; là nhãn điều kiện |
| \(\widehat\beta_4\) — xu hướng tuần | Thay đổi trung bình dự báo khi chỉ số tuần tăng **1**, giữ các biến khác | Có thể trộn với trưởng thành sản phẩm, mùa vụ, thay đổi tracking |

**Đơn vị của hệ số rất quan trọng.** Vì ngân sách đo bằng **triệu VND**, \(\widehat\beta_1=4\) (nếu xuất hiện) nghĩa là **khoảng 4 booking thêm trong trung bình điều kiện khi ngân sách hơn 1 triệu VND**, không phải 4 booking trên mỗi đồng VND. Nếu biến đầu vào đổi sang VND thay vì triệu VND, con số hệ số sẽ nhỏ hơn **1.000.000 lần** nhưng mô hình dự báo không đổi.

### 5.2. Sai số chuẩn và khoảng tin cậy cho hệ số

Khi fit OLS dưới những điều kiện suy luận cổ điển, bảng thường có:

| Trường | Ý nghĩa |
| --- | --- |
| **Estimate** | \(\widehat\beta_j\): hệ số ước lượng từ tập train |
| **Std. Error** | Sai số chuẩn ước lượng của \(\widehat\beta_j\) theo mô hình phương sai đã chọn |
| **95% CI lower/upper** | Khoảng tin cậy tần suất cho hệ số; phụ thuộc giả định và thủ tục tính |
| **t statistic / p-value** | Bằng chứng đối với một giả thuyết hệ số, thường \(H_0:\beta_j=0\), **không phải xác suất hệ số bằng 0** |
| **n, df residual** | Cỡ mẫu/bậc tự do dùng ước lượng |
| **Model specification** | Biến nào đã điều chỉnh, nhóm tham chiếu, phép biến đổi nào đã áp dụng |

Với giả định OLS thích hợp, CI hai phía 95% thường có dạng:

\[
\widehat\beta_j
\pm t_{0{,}975,\nu}\,SE(\widehat\beta_j),
\]

trong đó \(\nu\) là bậc tự do phần dư. Đây là **khoảng cho hệ số**, không phải khoảng dự báo booking tuần tới.

**Không viết:** “p-value=0,03 nghĩa là có 97% xác suất biến có tác động.” P-value không có diễn giải đó, và ngay cả hệ số được ước lượng khác 0 cũng **chưa tự xác lập tác động nhân quả**.

### 5.3. Cẩn trọng với quan hệ giữa các biến

Ngân sách, khuyến mại và nhu cầu có thể biến động cùng nhau. Nếu mỗi tuần có khuyến mại đều đồng thời có ngân sách cao, mô hình có thể khó **tách riêng hệ số của hai biến** (multicollinearity). Dự báo kết hợp đôi khi vẫn tốt trong vùng dữ liệu, nhưng **hệ số riêng lẻ kém ổn định**, CI rộng hoặc đổi mạnh khi thêm/bớt biến.

Hệ số \(\widehat\beta_j\) cũng phụ thuộc **những biến đã đưa vào mô hình**. Thêm một biến có liên quan đến cả \(X_j\) và \(Y\) có thể làm thay đổi hệ số đáng kể; đó không nhất thiết là lỗi thuật toán mà là hệ quả của câu hỏi “giữ cố định những gì?”.

## 6. Trình bày dự báo: điểm, khoảng và điều kiện đầu vào

### 6.1. Cần phân biệt ba đại lượng

Với cùng một bộ đầu vào \(x_*\):

1. **Dự báo điểm** \(\widehat y_*=x_*^\top\widehat\beta\): giá trị trung bình điều kiện mà mô hình ước lượng.
2. **Confidence interval của trung bình điều kiện:** bất định do việc ước lượng \(E[Y_*\mid X=x_*]\) từ một mẫu huấn luyện hữu hạn.
3. **Prediction interval của một quan sát tuần mới:** thường rộng hơn vì còn có dao động của \(Y_*\) quanh trung bình điều kiện.

Trong OLS cổ điển với cùng bộ tham số được ước lượng và một quan sát độc lập mới:

\[
SE_{\mathrm{mean}}(x_*)=
\sqrt{\widehat\sigma^2
x_*^\top(X^\top X)^{-1}x_*},
\]

\[
SE_{\mathrm{new}}(x_*)=
\sqrt{\widehat\sigma^2+
\widehat\sigma^2 x_*^\top(X^\top X)^{-1}x_*}.
\]

Do cộng thêm thành phần nhiễu quan sát, **prediction interval cho booking tuần mới thường rộng hơn confidence interval của trung bình kỳ vọng**.

Các công thức này yêu cầu thiết kế OLS và giả định tương ứng như phương sai nhiễu phù hợp, độc lập và gần chuẩn khi suy luận với mẫu hữu hạn. Với dữ liệu **chuỗi thời gian có autocorrelation, phân phối count, heteroskedasticity hoặc drift**, khoảng từ OLS mặc định có thể **không được hiệu chỉnh tốt**.

### 6.2. Bảng dự báo cần trường gì?

| Trường | Đọc như thế nào |
| --- | --- |
| Tuần đích | Tuần bắt đầu **21/12/2026**, không phải giá trị trung bình năm |
| Dữ liệu dùng để fit | 38 tuần đầu, ngày chốt rõ |
| Điều kiện kịch bản | Ngân sách 14 triệu, promo 0/1, peak calendar=1, week_no=51 |
| Dự báo điểm | Số **booking/tuần** trung bình theo mô hình |
| 95% CI cho mean | Khoảng cho **trung bình có điều kiện**, nếu giả định hợp lệ |
| 95% PI cho tuần mới | Khoảng cho **booking thực tế của một tuần mới**, nếu giả định hợp lệ |
| Đánh giá ngoài mẫu | MAE, RMSE, bias trên 12 tuần kiểm tra, so với baseline |
| Lưu ý | Dự báo theo kịch bản, không tự suy ra hiệu quả nhân quả của thay đổi ngân sách/khuyến mại |

**Sai lầm phổ biến:** báo khoảng CI của **mean** là “95% booking thực tế tuần tới sẽ nằm trong khoảng này”. Đây là nhầm lẫn về đối tượng của khoảng; nếu yêu cầu khoảng cho **kết quả thực tế**, cần **prediction interval** hoặc phân phối dự báo thích hợp.

### 6.3. Khoảng dự báo không phải cam kết vận hành

Ngay cả khi mô hình được hiệu chỉnh tốt, một khoảng dự báo danh nghĩa 95% **không** có nghĩa tuần nào cũng nằm trong khoảng. Nó phản ánh tính chất bao phủ **theo thủ tục và giả định** khi dùng lặp lại trong điều kiện phù hợp.

Khoảng cũng **không bao gồm mặc định** mọi rủi ro từ thay đổi thuật toán phân phối traffic, gián đoạn tracking, biến động thị trường, sai sót kế hoạch ngân sách hoặc một chương trình khuyến mại chưa từng quan sát. Nếu những nguồn bất định đó quan trọng, cần mô hình/kịch bản riêng.

## 7. Đánh giá khả năng dự báo bằng dữ liệu chưa sử dụng để fit

### 7.1. Vì sao chia train–test theo thời gian?

Trong bài, tuần 1–38 làm train, tuần 39–50 làm **holdout**. Điều này mô phỏng tình huống một nhóm phân tích chỉ được dùng **lịch sử đã có** để dự báo **những tuần đến sau**.

Không nên trộn ngẫu nhiên các hàng rồi đánh giá như thể mô hình dự báo tương lai tốt, nếu dữ liệu có xu hướng, mùa vụ hoặc đặc tính thay đổi theo thời gian. Chia ngẫu nhiên đôi khi khiến các tuần rất gần nhau xuất hiện ở cả train và test, làm kết quả **quá lạc quan**.

**Quy tắc đánh giá:** không fit mô hình, chuẩn hóa đầu vào, chọn feature hay điều chỉnh hyperparameter bằng **nhãn booking của tập test**, rồi vẫn gọi test là đánh giá ngoài mẫu độc lập. Nếu cần tinh chỉnh, nên có validation trong train hoặc dùng **rolling/expanding window** đúng thời gian; giữ một test cuối cùng chưa dùng lựa chọn mô hình.

### 7.2. Ba chỉ số sai số chính

Với \(m\) tuần test, \(y_t\) là giá trị thực và \(\hat y_t\) là dự báo:

\[
\operatorname{MAE}
=\frac1m\sum_t|y_t-\hat y_t|.
\]

**MAE** là sai số tuyệt đối trung bình, đơn vị **booking/tuần**; dễ diễn giải.

\[
\operatorname{RMSE}
=\sqrt{\frac1m\sum_t(y_t-\hat y_t)^2}.
\]

**RMSE** cùng đơn vị booking/tuần nhưng phạt sai số lớn mạnh hơn; hữu ích khi một tuần dự báo sai quá nhiều gây hậu quả cao.

\[
\operatorname{Bias}_{\mathrm{forecast}}
=\frac1m\sum_t(\hat y_t-y_t).
\]

Trong bài định nghĩa bias theo chiều **dự báo trừ thực tế**. **Dương** nghĩa mô hình dự báo cao hơn thực tế trung bình; **âm** nghĩa dự báo thấp. Nếu một báo cáo khác dùng chiều \(y-\hat y\), dấu sẽ ngược; luôn ghi công thức.

### 7.3. Phải có baseline

Với 12 tuần test, một baseline đơn giản là dự báo mỗi tuần bằng **trung bình số booking của 38 tuần train**. Đây là baseline yếu nhưng minh bạch, đủ để học cách so sánh.

Nếu hồi quy có MAE = 8 booking còn baseline MAE = 12 booking **trong một kết quả minh họa**, có thể nói hồi quy giảm sai số tuyệt đối trung bình ngoài mẫu 4 booking/tuần so với baseline ấy. Nhưng **không tự khẳng định** con số 8 và 12 là đầu ra của mã thực hành bên dưới; mã sẽ tính kết quả từ seed.

Trong dự báo sản xuất, baseline đáng so hơn có thể là **tuần trước**, **cùng tuần mùa vụ trước**, **seasonal naive** hoặc mô hình đang vận hành, và phải bảo đảm baseline chỉ dùng thông tin thật sự có sẵn lúc dự báo.

### 7.4. Chú ý các chỉ số phần trăm

**MAPE** có vấn đề khi booking thực tế bằng 0; với số đếm nhỏ, một sai số nhỏ cũng có thể tạo phần trăm cực lớn. **WAPE** dùng tổng mẫu số có thể che hiệu quả kém ở các phân khúc nhỏ. Đừng chọn chỉ số làm mô hình trông tốt; chọn metric theo **chi phí của sai số**, phân phối outcome và mục tiêu vận hành.

### 7.5. Độ bao phủ trên holdout

Ngoài MAE/RMSE, kiểm tra tỷ lệ tuần test mà số booking thực tế rơi vào **prediction interval 95%**.

Nếu chỉ có **12 tuần**, tỷ lệ quan sát như 11/12 hay 10/12 **rất nhiễu**; không đủ kết luận hệ thống đã được hiệu chỉnh 95%. Để đánh giá calibration bền vững cần nhiều giai đoạn, phân khúc, mức dự báo, thay đổi mùa vụ và phương pháp khoảng phù hợp.

## 8. Giới hạn và giả định phải nói rõ

### 8.1. Tuyến tính và đặc tả mô hình

OLS giả định trung bình outcome theo các biến đưa vào có thể mô tả bằng tổng tuyến tính. Nếu quan hệ giữa ngân sách và booking có **bão hòa**, chi phí cận biên thay đổi hoặc hiệu ứng khuyến mại phụ thuộc mùa, một đường thẳng cố định có thể sai cấu trúc.

Kiểm tra phần dư theo giá trị fitted, ngân sách và thời gian. Nếu còn hình cong có hệ thống, cân nhắc biến đổi, spline, tương tác hoặc một mô hình phù hợp hơn — nhưng cần đánh giá ngoài mẫu, không thêm biến chỉ để tăng \(R^2\).

### 8.2. Heteroskedasticity

Nếu phần dư biến động mạnh hơn trong tuần doanh số cao, giả định phương sai không đổi bị vi phạm. **HC3 robust standard errors** có thể giúp suy luận hệ số vững hơn đối với một số loại heteroskedasticity dưới giả định **các quan sát độc lập thích hợp**. Nhưng HC3:

- **không** tự thay đổi hệ số OLS hoặc dự báo điểm;
- **không** sửa biến bị bỏ sót hay nhân quả;
- **không** tự xử lý autocorrelation theo thời gian;
- **không** tự làm các prediction interval OLS truyền thống trở thành khoảng dự báo đã hiệu chỉnh dưới heteroskedasticity.

Với dữ liệu tuần có tự tương quan, cần xem mô hình sai số chuỗi thời gian, **HAC/Newey–West** nếu mục tiêu là suy luận hệ số với điều kiện phù hợp, hoặc phương pháp forecast uncertainty mô hình hóa tương quan/dynamics.

### 8.3. Autocorrelation theo tuần

Nếu sai số tuần này liên quan sai số tuần trước, quan sát không độc lập như trong công thức OLS đơn giản. Điều này có thể làm **SE/CI/p-value quá tự tin** và làm khoảng dự báo cho tuần mới không chính xác.

Tín hiệu chẩn đoán:

- phần dư có chuỗi dương/âm kéo dài;
- autocorrelation theo lag 1, 2, 4…;
- sai số lớn xuất hiện cùng các đợt thay đổi sản phẩm hoặc chiến dịch.

Kiểm tra đồ thị và đặc tính theo thời gian, không chỉ một p-value kiểm định autocorrelation.

### 8.4. Multicollinearity và thay đổi tập biến

Nếu ngân sách thường tăng trong tuần khuyến mại, hai hệ số có thể **khó tách**. Chỉ số như VIF là tín hiệu để xem xét nhưng **không có một ngưỡng ma thuật** bảo đảm loại bỏ confounding; loại biến sau khi nhìn p-value có thể đổi câu hỏi và tạo thiên lệch chọn mô hình.

Phải ghi danh sách feature, cách mã hóa cờ, chuẩn hóa/biến đổi và nhóm tham chiếu khi xuất bảng hệ số.

### 8.5. Omitted variable bias và causal claims

Số booking có thể cùng tăng với ngân sách vì **nhu cầu nền cao**, thương hiệu, chất lượng traffic, giá tài sản, mùa vụ hoặc hoạt động đối thủ. Nếu các yếu tố đó ảnh hưởng cả quyết định ngân sách và booking nhưng không được đưa vào mô hình, hệ số ngân sách có thể bị lệch.

**Không viết:** “Cứ tăng ngân sách thêm 1 triệu thì chắc chắn tạo \(\widehat\beta_1\) booking mới.” Đó là câu hỏi **can thiệp/nhân quả**, cần thí nghiệm, thiết kế quasi-experiment hoặc chiến lược nhận diện có giả định rõ. Hồi quy dự báo theo ngân sách quan sát được vẫn có thể hữu ích cho **dự báo có điều kiện**, nhưng **không thay thế bằng chứng hiệu quả tăng chi**.

### 8.6. Ngoại suy ngoài phạm vi dữ liệu

Dữ liệu giả định chỉ có ngân sách trong khoảng **8–18 triệu VND/tuần** và tuần 1–50. Dự báo với ngân sách **50 triệu VND** hoặc cho một năm sau là **ngoại suy lớn**:

- quan hệ ngân sách–booking có thể bão hòa;
- phân phối khách, nguồn quảng cáo và mục tiêu kinh doanh có thể đổi;
- dự báo tuyến tính có thể cho số âm hoặc vượt năng lực vận hành.

Khi đầu vào nằm ngoài phạm vi lịch sử, phải gắn cờ, thận trọng hoặc từ chối sử dụng như một dự báo đáng tin. Ngay cả tuần 51, chỉ ngoại suy **một tuần** theo xu hướng vẫn cần giám sát drift.

### 8.7. Outcome số đếm có giới hạn riêng

Booking/tuần là **số đếm không âm**. OLS có thể sinh **dự báo âm**, và phương sai đếm thường không cố định. Khi số booking thấp, phân phối lệch hoặc overdispersion rõ:

- cân nhắc **Poisson GLM** với log link nếu giả định và mục tiêu phù hợp;
- cân nhắc **Negative Binomial** khi overdispersion cần mô hình hóa;
- nếu số khách đủ điều kiện khác nhiều giữa tuần, cân nhắc **offset exposure** hoặc mô hình tỷ lệ phù hợp;
- nếu dự báo **cờ khách có chuyển đổi**, chuyển sang **logistic/binomial**, không sử dụng hồi quy count để giải thích probability.

Hệ số của log-link GLM **không còn là số booking tăng trực tiếp mỗi đơn vị X**; thường diễn giải nhân \(\exp(\beta)\) trên kỳ vọng có điều kiện. Phải giữ công thức, đơn vị và mục tiêu nhất quán khi chuyển mô hình.

### 8.8. Sự thay đổi của môi trường

Ngay cả mô hình dự báo tốt trên 12 tuần test vẫn có thể thất bại khi:

- quy tắc attribution thay đổi;
- giao diện sản phẩm hoặc định nghĩa confirmed thay đổi;
- ngân sách tăng sang vùng chưa quan sát;
- thị trường/cạnh tranh có cú sốc;
- tính mùa vụ vào dịp cuối năm khác các tuần trong train;
- hệ thống ghi nhận trễ hoặc thiếu dữ liệu.

Vì vậy, cần kế hoạch **monitoring sai số, kiểm tra drift, thời điểm huấn luyện lại và người chịu trách nhiệm**. Bảng hệ số không phải văn bản có hiệu lực vĩnh viễn.

## 9. Quy trình viết báo cáo hồi quy có trách nhiệm

Một báo cáo hữu dụng nên được đọc theo đúng thứ tự:

1. **Điều cần quyết định:** chuẩn bị vận hành cho tuần 21/12, chứ không chỉ “OLS có \(R^2\) cao”.
2. **Dự báo chính:** booking dự báo, đơn vị, khoảng dự báo và kịch bản đầu vào.
3. **Độ tin cậy thực nghiệm:** holdout 12 tuần theo thời gian, MAE/RMSE/bias so baseline.
4. **Hệ số và giải thích:** bảng estimate/CI/đơn vị/điều kiện giữ cố định; không phóng đại nhân quả.
5. **Giới hạn:** ngoài phạm vi, leakage, omitted variables, phụ thuộc, đặc tả count, thay đổi kinh doanh.
6. **Hành động phù hợp:** chuẩn bị năng lực với biên dự phòng, tiếp tục đánh giá, yêu cầu dữ liệu/thiết kế khác nếu muốn tính ROI do thay đổi chính sách.

### 9.1. Mẫu bảng ba phần

| Khối | Nội dung phải có | Ví dụ cách viết |
| --- | --- | --- |
| **Forecast** | Tuần, inputs, point forecast, CI mean, PI tuần mới | “Với kế hoạch 14 triệu, promo=1, peak=1, tuần 51, dự báo … booking; PI 95% …” |
| **Coefficient** | Hệ số, đơn vị, 95% CI, cách điều chỉnh covariates | “Ngân sách cao hơn 1 triệu đi cùng thay đổi \(\widehat\beta_1\) booking/tuần trong trung bình có điều kiện…” |
| **Limitations** | Holdout, drift, causal caveat, data quality, phạm vi | “12 tuần kiểm tra; ngân sách chỉ 8–18 triệu; không dùng hệ số để kết luận tăng chi sẽ tạo thêm booking…” |

**Không tự điền các dấu “…” bằng số đoán từ công thức tạo dữ liệu**. Bảng thực tế ở phần mã sẽ tính từ mô hình đã fit.

## 10. Thực hành Python bằng pandas và statsmodels

Ví dụ dưới đây có **một bộ dữ liệu xuyên suốt**, được tạo có seed để người học tái lập, gồm 50 tuần dữ liệu. Thực hiện các ô theo thứ tự. Cần môi trường Python có **NumPy, pandas, statsmodels**; phần vẽ biểu đồ dùng **matplotlib** nếu có.

Mã nhằm minh họa quy trình và đối soát đầu ra; **không khẳng định notebook đã được thực thi hoặc kết quả đã được QA chuyên môn ở bước viết Markdown**.

### Ô 1 — Tạo 50 tuần giả định có khóa, biến và outcome

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)

n_weeks = 50
week_no = np.arange(1, n_weeks + 1)
week_start = pd.date_range(
    start="2026-01-05", periods=n_weeks, freq="W-MON"
)

# Các biến được giả định đã biết hoặc được lập kế hoạch
# trước khi mỗi tuần bắt đầu.
spend_million = np.round(
    rng.uniform(8.0, 18.0, size=n_weeks), 1
)
promotion = np.resize(
    np.array([0, 1, 0, 0, 1, 0, 1, 0], dtype=int),
    n_weeks,
)
peak_calendar = np.isin(
    week_no % 10, [0, 1, 2]
).astype(int)

# QUY TẮC TẠO DỮ LIỆU GIẢ ĐỊNH.
# Đây không phải hệ số hồi quy ước lượng.
latent_mean = (
    65.0
    + 3.8 * spend_million
    + 17.0 * promotion
    + 12.0 * peak_calendar
    + 0.45 * week_no
)
noise = rng.normal(0.0, 7.0, size=n_weeks)
bookings = np.rint(latent_mean + noise).astype(int)

data = pd.DataFrame({
    "week_start": week_start,
    "week_no": week_no,
    "spend_million_vnd": spend_million,
    "promotion": promotion,
    "peak_calendar": peak_calendar,
    "confirmed_bookings": bookings,
})

assert data.shape == (50, 6)
assert data["week_start"].is_unique
assert data["week_start"].is_monotonic_increasing
assert data["week_no"].tolist() == list(range(1, 51))
assert not data.isna().any().any()
assert data["promotion"].isin([0, 1]).all()
assert data["peak_calendar"].isin([0, 1]).all()
assert data["spend_million_vnd"].between(8, 18).all()
assert data["confirmed_bookings"].gt(0).all()
assert str(data["week_start"].iloc[-1].date()) == "2026-12-14"

print(data.head(10).to_string(index=False))
print(data.tail(5).to_string(index=False))
~~~

Các giá trị `confirmed_bookings` là số đếm **đã được giả lập có nhiễu và làm tròn**. Nếu muốn đọc cơ chế sinh dữ liệu, xem phần 4; trong phân tích thật, không có quyền biết trước phương trình tạo số liệu.

### Ô 2 — Chia train và holdout theo thời gian

~~~python
train = data.iloc[:38].copy()
test = data.iloc[38:].copy()

assert len(train) == 38
assert len(test) == 12
assert train["week_no"].max() == 38
assert test["week_no"].min() == 39
assert train["week_start"].max() < test["week_start"].min()

features = [
    "spend_million_vnd",
    "promotion",
    "peak_calendar",
    "week_no",
]
target = "confirmed_bookings"

def make_X(frame):
    """Thiết kế cùng tên/cùng thứ tự cột cho train/test/future."""
    import statsmodels.api as sm
    raw = frame.loc[:, features].astype(float)
    X = sm.add_constant(raw, has_constant="add")
    return X.loc[:, ["const", *features]]

X_train = make_X(train)
X_test = make_X(test)
y_train = train[target].astype(float)
y_test = test[target].astype(float)

assert X_train.shape == (38, 5)
assert X_test.shape == (12, 5)
assert X_train.columns.tolist() == X_test.columns.tolist()
assert X_train.notna().all().all()
assert X_test.notna().all().all()

print("Training dates:", train["week_start"].min(),
      "to", train["week_start"].max())
print("Holdout dates:", test["week_start"].min(),
      "to", test["week_start"].max())
~~~

Hãy **giữ nguyên** 12 tuần holdout cho vòng đánh giá đầu tiên. Nếu thử hàng chục mô hình rồi chọn theo chính holdout này, kết quả không còn là phép kiểm tra độc lập cho mô hình đã chọn; phải có validation riêng hoặc đánh giá lại trên kỳ dữ liệu mới.

### Ô 3 — Fit OLS và xác minh phạm vi tham số

~~~python
import statsmodels.api as sm

ols = sm.OLS(y_train, X_train).fit()

assert ols.nobs == 38
assert int(ols.df_model) == 4
assert int(ols.df_resid) == 33
assert ols.params.index.tolist() == [
    "const", *features
]
assert np.isfinite(ols.params.to_numpy()).all()
assert np.isfinite(ols.fittedvalues.to_numpy()).all()

print(ols.summary())
print("Train R-squared:", round(float(ols.rsquared), 3))
print(
    "Train adjusted R-squared:",
    round(float(ols.rsquared_adj), 3)
)
~~~

`R²` ở trên được tính **trên train**. Nó cho biết tỷ phần biến thiên trong train được giải thích theo công thức R² của OLS có intercept; **không** bảo đảm khả năng dự báo tương lai. Dữ liệu thật có biến động theo chuỗi thời gian cần kiểm tra ngoài mẫu và phần dư, không được chỉ chọn mô hình có train R² cao nhất.

### Ô 4 — Xuất bảng hệ số có đơn vị và 95% CI

~~~python
coef_ci = ols.conf_int(alpha=0.05)

coefficients = pd.DataFrame({
    "term": ols.params.index,
    "estimate": ols.params.to_numpy(dtype=float),
    "std_error": ols.bse.to_numpy(dtype=float),
    "ci_lower_95": coef_ci.iloc[:, 0].to_numpy(dtype=float),
    "ci_upper_95": coef_ci.iloc[:, 1].to_numpy(dtype=float),
    "p_value": ols.pvalues.to_numpy(dtype=float),
})

unit_map = {
    "const": "booking/tuần, mốc mô hình",
    "spend_million_vnd": "booking/tuần trên 1 triệu VND",
    "promotion": "booking/tuần, cờ 1 so 0",
    "peak_calendar": "booking/tuần, cờ 1 so 0",
    "week_no": "booking/tuần trên 1 tuần",
}
coefficients["unit"] = coefficients["term"].map(unit_map)

assert coefficients.shape == (5, 7)
assert coefficients["term"].is_unique
assert coefficients["unit"].notna().all()
assert (
    coefficients["ci_lower_95"]
    <= coefficients["estimate"]
).all()
assert (
    coefficients["estimate"]
    <= coefficients["ci_upper_95"]
).all()

print(coefficients.round(4).to_string(index=False))
~~~

**Cách ghi kết luận:** “Theo mô hình OLS huấn luyện trên 38 tuần, giữ các biến khác không đổi, hệ số ngân sách được ước lượng là … booking/tuần trên mỗi **1 triệu VND** (CI 95% …), trong phạm vi dữ liệu quan sát.” Không gọi đó là **số booking do một triệu VND gây ra** nếu chỉ có dữ liệu quan sát.

### Ô 5 — Đối chiếu HC3 cho sai số chuẩn hệ số

~~~python
# HC3 thay đổi cách ước lượng độ bất định của hệ số,
# không thay đổi hệ số hay điểm dự báo OLS.
hc3 = ols.get_robustcov_results(cov_type="HC3")
hc3_interval = np.asarray(hc3.conf_int(alpha=0.05))

robust_compare = pd.DataFrame({
    "term": ols.model.exog_names,
    "estimate_ols": ols.params.to_numpy(dtype=float),
    "se_classic": ols.bse.to_numpy(dtype=float),
    "se_hc3": np.asarray(hc3.bse, dtype=float),
    "hc3_ci_lower": hc3_interval[:, 0],
    "hc3_ci_upper": hc3_interval[:, 1],
})

np.testing.assert_allclose(
    robust_compare["estimate_ols"],
    np.asarray(hc3.params, dtype=float),
)

print(robust_compare.round(4).to_string(index=False))
~~~

Trong ví dụ mã, HC3 là một **đối chiếu độ nhạy của suy luận hệ số**. Nó **không** tự sửa phụ thuộc theo tuần, biến bị bỏ sót hay prediction interval cho tuần mới. Nếu phần dư có autocorrelation, cần phương pháp phương sai hoặc mô hình chuỗi thời gian tương ứng trước khi đọc CI như bằng chứng.

### Ô 6 — Dự báo trên holdout và so với baseline

~~~python
pred_train = np.asarray(
    ols.predict(X_train), dtype=float
)
pred_test = np.asarray(
    ols.predict(X_test), dtype=float
)

baseline_value = float(y_train.mean())
baseline_test = np.repeat(
    baseline_value, repeats=len(test)
)

actual_test = y_test.to_numpy(dtype=float)

def forecast_scores(actual, predicted):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    if actual.shape != predicted.shape:
        raise ValueError("actual và predicted phải cùng shape")
    errors = predicted - actual
    return {
        "mae_bookings": float(np.abs(errors).mean()),
        "rmse_bookings": float(np.sqrt(np.square(errors).mean())),
        "mean_bias_pred_minus_actual": float(errors.mean()),
    }

scores = pd.DataFrame([
    {
        "model": "ols",
        **forecast_scores(actual_test, pred_test),
    },
    {
        "model": "train_mean_baseline",
        **forecast_scores(actual_test, baseline_test),
    },
])

print(scores.round(3).to_string(index=False))

assert scores.shape == (2, 4)
assert scores["mae_bookings"].ge(0).all()
assert scores["rmse_bookings"].ge(0).all()
assert np.isfinite(scores.select_dtypes("number")).all().all()
~~~

**Đọc bảng theo đơn vị booking/tuần:** MAE bằng 8 (nếu xuất hiện) nghĩa là trung bình mỗi tuần dự báo lệch **8 booking theo độ lớn tuyệt đối** trên holdout, không có nghĩa tuần nào cũng lệch đúng 8. Bias dương nghĩa dự báo cao hơn thực tế trung bình vì trong code dùng **predicted − actual**.

Nếu OLS tệ hơn baseline, phải nói rõ thay vì chọn metric hoặc phân khúc thuận lợi để giấu kết quả.

### Ô 7 — Khoảng tin cậy mean và prediction interval trên holdout

~~~python
test_intervals = (
    ols.get_prediction(X_test)
    .summary_frame(alpha=0.05)
    .reset_index(drop=True)
)

required_interval_columns = [
    "mean", "mean_ci_lower", "mean_ci_upper",
    "obs_ci_lower", "obs_ci_upper",
]
assert all(
    col in test_intervals.columns
    for col in required_interval_columns
)

test_report = pd.DataFrame({
    "week_start": test["week_start"].to_numpy(),
    "actual_bookings": actual_test,
    "predicted_mean": pred_test,
})

for col in required_interval_columns:
    test_report[col] = test_intervals[col].to_numpy(dtype=float)

test_report["inside_95_prediction_interval"] = (
    (test_report["actual_bookings"]
     >= test_report["obs_ci_lower"])
    & (test_report["actual_bookings"]
       <= test_report["obs_ci_upper"])
)

empirical_coverage = float(
    test_report["inside_95_prediction_interval"].mean()
)

assert len(test_report) == 12
assert np.isclose(
    test_report["predicted_mean"].to_numpy(),
    test_report["mean"].to_numpy(),
)
assert 0 <= empirical_coverage <= 1
assert (
    test_report["mean_ci_lower"]
    <= test_report["predicted_mean"]
).all()
assert (
    test_report["predicted_mean"]
    <= test_report["mean_ci_upper"]
).all()
assert (
    test_report["obs_ci_lower"]
    <= test_report["predicted_mean"]
).all()
assert (
    test_report["predicted_mean"]
    <= test_report["obs_ci_upper"]
).all()

print(
    test_report[[
        "week_start", "actual_bookings",
        "predicted_mean", "obs_ci_lower", "obs_ci_upper",
        "inside_95_prediction_interval",
    ]].round(2).to_string(index=False)
)
print("Empirical holdout coverage:", round(empirical_coverage, 3))
~~~

Ở ví dụ OLS cổ điển, `mean_ci_*` dành cho **trung bình có điều kiện**, còn `obs_ci_*` là khoảng dự báo **quan sát mới**. Chỉ số bao phủ trên **12 tuần** có độ biến động lớn; không khẳng định mô hình được hiệu chỉnh tốt chỉ vì số thực nghiệm gần 95%.

### Ô 8 — Dự báo tuần 21/12/2026 theo hai kịch bản

~~~python
future = pd.DataFrame([
    {
        "scenario": "without_promotion",
        "week_start": pd.Timestamp("2026-12-21"),
        "week_no": 51,
        "spend_million_vnd": 14.0,
        "promotion": 0,
        "peak_calendar": 1,
    },
    {
        "scenario": "with_promotion",
        "week_start": pd.Timestamp("2026-12-21"),
        "week_no": 51,
        "spend_million_vnd": 14.0,
        "promotion": 1,
        "peak_calendar": 1,
    },
])

X_future = make_X(future)
future_intervals = (
    ols.get_prediction(X_future)
    .summary_frame(alpha=0.05)
    .reset_index(drop=True)
)

future_report = future[[
    "scenario", "week_start", "spend_million_vnd",
    "promotion", "peak_calendar", "week_no",
]].copy()

for col in required_interval_columns:
    future_report[col] = future_intervals[col].to_numpy(dtype=float)

assert future_report.shape == (2, 11)
assert future_report["week_no"].eq(51).all()
assert future_report["week_start"].eq(
    pd.Timestamp("2026-12-21")
).all()
assert future_report["mean"].gt(0).all()

print(future_report.round(2).to_string(index=False))
~~~

Bảng xuất ra chứa **hai điểm dự báo và hai loại khoảng** với cùng thời gian/ngân sách/peak, khác duy nhất cờ khuyến mại. **Không diễn giải chênh kịch bản này thành booking gia tăng nhân quả**: đó là khác biệt dự báo có điều kiện của mô hình, cần bằng chứng riêng nếu dùng làm quyết định chạy khuyến mại.

### Ô 9 — Đối soát chênh kịch bản bằng hệ số promotion

~~~python
no_promo_pred = float(
    future_report.loc[
        future_report["scenario"].eq("without_promotion"),
        "mean",
    ].iloc[0]
)
with_promo_pred = float(
    future_report.loc[
        future_report["scenario"].eq("with_promotion"),
        "mean",
    ].iloc[0]
)

conditional_difference = with_promo_pred - no_promo_pred
promotion_coefficient = float(ols.params["promotion"])
promotion_ci = ols.conf_int(
    alpha=0.05
).loc["promotion"].to_numpy(dtype=float)

assert np.isclose(
    conditional_difference, promotion_coefficient
)

print(
    "Conditional scenario difference:",
    round(conditional_difference, 3),
    "bookings/week",
)
print("Coefficient CI 95%:", np.round(promotion_ci, 3))
~~~

Vì hai kịch bản có cùng các biến khác và mô hình **tuyến tính cộng**, chênh dự báo bằng **hệ số promotion**. Nếu muốn CI cho **chính chênh trung bình hai kịch bản**, trong bài toán tuyến tính này có thể đọc CI hệ số `promotion` theo điều kiện mô hình.

**Không lấy** “cận trên PI của kịch bản 1 trừ cận dưới PI của kịch bản 0” làm CI cho chênh trung bình kịch bản. Các dự báo có **tương quan** vì dùng chung mô hình và phần lớn cùng đầu vào; cách trừ hai PI riêng rẽ không phải phép xây khoảng đúng cho contrast.

### Ô 10 — Một phép tính kinh tế và giới hạn nhân quả

~~~python
# Các giả định KINH TẾ để minh họa, chưa được xác thực.
margin_per_extra_booking_vnd = 100_000
incremental_promotion_cost_vnd = 1_500_000

break_even_incremental_bookings = (
    incremental_promotion_cost_vnd
    / margin_per_extra_booking_vnd
)

association_based_net_vnd = (
    conditional_difference * margin_per_extra_booking_vnd
    - incremental_promotion_cost_vnd
)

assert np.isclose(break_even_incremental_bookings, 15.0)
assert np.isfinite(association_based_net_vnd)

print(
    "Break-even needed incremental bookings:",
    break_even_incremental_bookings,
)
print(
    "Arithmetic scenario net (NOT causal ROI):",
    round(association_based_net_vnd),
)
~~~

Ngưỡng hòa vốn giả định là **15 booking tăng thêm thật sự do khuyến mại tạo ra**. Nhưng `conditional_difference` tính từ hồi quy dữ liệu quan sát **không tự là booking gia tăng nhân quả**; do đó `association_based_net_vnd` chỉ là **phép tính minh họa**, không phải dự báo ROI có thể trình duyệt.

Nếu mục tiêu quyết định là “có nên tăng ngân sách hoặc bật khuyến mại?”, cần thiết kế **thí nghiệm A/B**, phân tích quasi-experiment hoặc chiến lược nhân quả khác có giả định phù hợp; đồng thời đo chi phí, lãi biên và cannibalization.

### Ô 11 — Kiểm tra phần dư và rủi ro theo thời gian

~~~python
from statsmodels.stats.stattools import durbin_watson

residual_check = pd.DataFrame({
    "week_start": train["week_start"].to_numpy(),
    "fitted_bookings": np.asarray(
        ols.fittedvalues, dtype=float
    ),
    "residual_bookings": np.asarray(
        ols.resid, dtype=float
    ),
})

lag1_autocorr = residual_check[
    "residual_bookings"
].autocorr(lag=1)
dw_stat = float(durbin_watson(ols.resid))

assert len(residual_check) == len(train)
assert np.isfinite(
    residual_check[[
        "fitted_bookings", "residual_bookings",
    ]].to_numpy()
).all()
assert 0 <= dw_stat <= 4

print("Lag-1 residual autocorrelation:", lag1_autocorr)
print("Durbin-Watson statistic:", round(dw_stat, 3))
print(residual_check.tail().round(3).to_string(index=False))
~~~

Chỉ số Durbin–Watson gần 2 thường gợi ý phần dư không có **tự tương quan bậc một mạnh** trong điều kiện kiểm định phù hợp, nhưng không chứng minh độc lập hoàn toàn hoặc mô hình đúng. Cần xem thêm đồ thị, lag khác, tác động mùa vụ, điểm thay đổi chế độ và kiểm tra theo kỳ.

### Ô 12 — Vẽ actual, dự báo và khoảng dự báo trên holdout

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(10, 4))

ax.plot(
    test_report["week_start"],
    test_report["actual_bookings"],
    marker="o", label="Actual",
)
ax.plot(
    test_report["week_start"],
    test_report["predicted_mean"],
    marker="x", label="OLS forecast",
)
ax.fill_between(
    test_report["week_start"],
    test_report["obs_ci_lower"],
    test_report["obs_ci_upper"],
    alpha=0.2,
    label="Approx. 95% prediction interval",
)

ax.set_title("Holdout: 12 weeks, confirmed bookings")
ax.set_xlabel("Week start")
ax.set_ylabel("Confirmed bookings / week")
ax.legend()
fig.autofmt_xdate()
plt.tight_layout()
plt.show()
~~~

Biểu đồ giúp thấy **tuần nào sai lớn, sai lệch có kéo dài và khoảng dự báo có hợp lý không**. Nếu nhận thấy phần dư có quy luật theo tuần hoặc cùng chiều liên tục, cần điều tra thay vì chỉ báo một MAE chung.

### Ô 13 — Kiểm tra ngoại suy của kế hoạch và tạo bảng bàn giao

~~~python
# Đánh giá phạm vi các biến liên tục trong train.
historical_ranges = {
    col: (
        float(train[col].min()),
        float(train[col].max()),
    )
    for col in ["spend_million_vnd", "week_no"]
}

future_report["spend_outside_train_range"] = ~(
    future_report["spend_million_vnd"].between(
        *historical_ranges["spend_million_vnd"]
    )
)
future_report["week_outside_train_range"] = ~(
    future_report["week_no"].between(
        *historical_ranges["week_no"]
    )
)

assert future_report["week_outside_train_range"].all()
# 51 là ngoại suy một tuần so với dữ liệu đầy đủ 1..50,
# nhưng 13 tuần so với train 1..38. Đây là điểm cần ghi rõ.
assert historical_ranges["week_no"] == (1.0, 38.0)

handoff = future_report[[
    "scenario", "week_start", "spend_million_vnd",
    "promotion", "peak_calendar", "week_no",
    "mean", "mean_ci_lower", "mean_ci_upper",
    "obs_ci_lower", "obs_ci_upper",
    "spend_outside_train_range", "week_outside_train_range",
]].copy()

handoff["model_family"] = "OLS_linear"
handoff["target_unit"] = "bookings_per_week"
handoff["train_weeks"] = len(train)
handoff["holdout_weeks"] = len(test)
handoff["causal_effect_identified"] = False

assert handoff.shape == (2, 18)
assert not handoff["causal_effect_identified"].any()
print(handoff.round(2).to_string(index=False))
~~~

**Chi tiết quan trọng về horizon:** fit trên tuần **1–38**, đánh giá trên tuần **39–50**, rồi dự báo tuần **51** bằng **mô hình chỉ fit trên tuần 1–38**. Vì vậy, dự báo tới tuần 51 là **13 bước tuần sau tuần cuối của train**, không phải một bước sau train. Việc có dữ liệu test đến tuần 50 **không** làm fit tự biết các outcome ấy.

Nếu muốn vận hành dự báo thực sự vào tuần 21/12, một lựa chọn quy trình là **chốt phương pháp sau kiểm tra holdout rồi fit lại cùng đặc tả trên toàn bộ 50 tuần đã quan sát**, khi đó tuần 51 là **một bước sau train mới**. Khi refit, hệ số và khoảng dự báo có thể đổi; không được báo kết quả của mô hình refit như thể đã được đánh giá ngoài mẫu bằng chính 12 tuần vừa dùng để fit.

### Ô 14 — Refit có kiểm soát sau đánh giá và dự báo một bước

~~~python
# Chỉ thực hiện SAU khi đã chốt đặc tả và hoàn tất đánh giá.
X_all = make_X(data)
y_all = data[target].astype(float)

final_model = sm.OLS(y_all, X_all).fit()

final_future_intervals = (
    final_model.get_prediction(make_X(future))
    .summary_frame(alpha=0.05)
    .reset_index(drop=True)
)

final_forecast = future[[
    "scenario", "week_start", "week_no",
    "spend_million_vnd", "promotion", "peak_calendar",
]].copy()

for col in required_interval_columns:
    final_forecast[col] = (
        final_future_intervals[col].to_numpy(dtype=float)
    )

assert int(final_model.nobs) == 50
assert final_forecast.shape == (2, 11)
assert final_forecast["mean"].gt(0).all()

print(
    "Operational-style refit forecast (not independently "
    "backtested on the data used in refit):"
)
print(final_forecast.round(2).to_string(index=False))
~~~

Bảng `final_forecast` mới gần hơn với quy trình vận hành: **train đến tuần 50, dự báo tuần 51**. Nhưng mô hình vẫn mang giới hạn về tuyến tính, tính ổn định qua thời gian, sai số và khoảng dự báo cổ điển. **Khi báo chính thức, phải chỉ rõ đang dùng bảng từ mô hình 38 tuần hay mô hình refit 50 tuần**.

## 11. Cách diễn giải kết quả trước người ra quyết định

### 11.1. Mẫu đoạn về dự báo

> Dựa trên dữ liệu minh họa, mô hình hồi quy dự báo **số booking confirmed mỗi tuần** theo ngân sách marketing, lịch khuyến mại, cờ nhu cầu cao và xu hướng tuần. Với kế hoạch tuần **21/12/2026** có ngân sách **14 triệu VND**, cần báo riêng hai kịch bản `promotion=0` và `promotion=1`, giá trị dự báo điểm cùng **khoảng dự báo cho một tuần mới**. Độ chính xác được đánh giá bằng MAE/RMSE và bias trên **12 tuần lịch sử chưa dùng fit** và được so với baseline. Dự báo có điều kiện theo các giả định của mô hình; nếu lịch, hành vi khách hoặc cơ chế marketing đổi, sai số có thể khác.

Khi điền kết quả từ notebook, dùng **con số chính xác đã tính**, làm tròn chỉ ở bước hiển thị. Không đặt dấu “±” sau một dự báo nếu không ghi đó là **CI của mean hay PI của quan sát**, mức bao phủ và giả định.

### 11.2. Mẫu đoạn về hệ số

> Hệ số ngân sách có đơn vị **booking/tuần trên mỗi 1 triệu VND ngân sách**. Các hệ số promotion và peak so sánh trạng thái cờ 1 với 0, sau khi giữ các biến còn lại cố định trong đặc tả OLS. Bảng cung cấp ước lượng, sai số chuẩn và CI 95% tương ứng; chúng cho biết **mối liên hệ có điều kiện trong dữ liệu đã quan sát**, chưa chứng minh việc thay đổi ngân sách hoặc chạy khuyến mại sẽ gây ra đúng mức biến động dự báo.

Nếu bài toán mục tiêu là tác động nhân quả, phải thay **mô tả liên hệ** bằng thiết kế kiểm định hoặc mô hình nhận diện phù hợp — không chỉ thay từ “liên quan” thành “gây ra”.

### 11.3. Mẫu đoạn về giới hạn

> Mô hình sử dụng dữ liệu tổng hợp **50 tuần** và ngân sách trong vùng **8–18 triệu VND/tuần**, với 12 tuần cuối được giữ làm holdout trước refit. OLS trên biến đếm có thể tạo dự báo không thực tế ở vùng ngoại suy; khoảng cổ điển dựa trên giả định sai số và tính ổn định của quan hệ. Dữ liệu tuần có thể mang mùa vụ, autocorrelation, thiếu biến quan trọng hoặc thay đổi tracking. Trước khi áp dụng để lập ngân sách hoặc quyết định khuyến mại, cần kiểm tra độ phù hợp ngoài mẫu, guardrail chất lượng, chi phí biên và thiết kế đánh giá tác động riêng.

## 12. Những lỗi thường gặp khi trình bày hồi quy

| Lỗi | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| “\(R^2=0,9\) nên dự báo chắc chắn đúng 90%” | \(R^2\) không là xác suất dự báo đúng | Báo MAE/RMSE, baseline và khoảng |
| “Hệ số ngân sách = 4, nghĩa là tăng 1 VND sẽ thêm 4 booking” | Nhầm đơn vị triệu VND với VND | Ghi rõ **booking trên 1 triệu VND** |
| Hệ số dương = quan hệ nhân quả | Có confounding/selection | Ghi “liên hệ có điều kiện”, đánh giá causal riêng |
| CI 95% của hệ số = khoảng booking tuần tới | Sai đại lượng cần khoảng | Dùng prediction interval cho outcome mới |
| PI được tính với dữ liệu cùng train rồi báo là độ chính xác ngoài mẫu | Leakage và đánh giá lạc quan | Holdout theo thời gian |
| Dùng chính outcome tuần tới làm feature | Không thể dự báo thật | Feature chỉ từ thông tin có trước cutoff |
| Không ghi thời gian đào tạo/khả năng dữ liệu đến muộn | Dự báo có thể đã dùng dữ liệu tương lai | Khóa dữ liệu tại forecast origin |
| Trộn booking, customer và session | Sai grain và mẫu số | Định nghĩa KPI/khóa trước fit |
| Bỏ qua intercept tại vùng không quan sát | Diễn giải phi thực tế | Báo intercept là mốc toán học |
| Dùng p-value để chọn mọi biến rồi coi CI như đã được chốt trước | Selection làm suy luận quá tự tin | Pre-specify, validation và phương pháp phù hợp |
| HC3 “sửa hết” vấn đề dữ liệu | HC3 không xử lý bias hoặc autocorrelation | Chọn sai số chuẩn/mô hình đúng thiết kế |
| Dự báo 50 triệu từ lịch sử tối đa 18 triệu | Ngoại suy lớn, có thể vô nghĩa | Gắn cờ/giới hạn miền triển khai |
| Lấy trung bình dự báo làm số booking chắc chắn | Outcome thực có nhiễu | Báo PI, độ chính xác ngoài mẫu |
| Gọi chênh giữa hai kịch bản là uplift nhân quả | Cùng hệ số fit observational | Thiết kế thí nghiệm/nhận diện |
| Refit trên test rồi vẫn trưng MAE test như đánh giá độc lập của refit | Đánh giá sai vai trò holdout | Phân biệt model backtested và model refit |
| Dùng số booking OLS âm mà tự cắt 0 trong báo cáo không ghi chú | Thay đổi mô hình ngầm, mất hiệu chỉnh | Nêu giới hạn, cân nhắc count model |
| Tin PI 95% dù residual rõ phụ thuộc theo tuần | Khoảng mặc định có thể sai bao phủ | Mô hình sai số/cỡ mẫu kiểm tra phù hợp |
| Làm tròn đầu vào quá sớm | Sai số tính cộng dồn và đối soát | Làm tròn hiển thị, tính với số gốc |
| Chỉ báo trung bình sai số toàn bộ | Có thể che lỗi nghiêm trọng ở peak/promo | Đánh giá theo phân khúc, thời gian và tail |

## 13. Bài tập tự thực hành

**Bài 1 — Grain và biến đích.** Một bảng có nhiều booking của cùng khách trong cùng tuần. Quản lý muốn dự báo **số booking confirmed/tuần**, không phải số khách converted. Hãy xác định grain bảng huấn luyện và cách gộp trước khi fit; vì sao không được tính mỗi dòng booking là một tuần độc lập?

**Bài 2 — Diễn giải hệ số.** Giả sử một bảng hồi quy riêng có \(\hat\beta_1=3{,}5\) cho ngân sách triệu VND và \(\hat\beta_2=12\) cho promo. Viết câu diễn giải có điều kiện, đúng đơn vị và cảnh báo nhân quả. Nếu đổi ngân sách sang **VND**, hệ số ngân sách số học sẽ thành bao nhiêu?

**Bài 3 — Tính giá trị nền giả định.** Dùng phương trình sinh dữ liệu ở phần 4, tính giá trị nền trước nhiễu cho tuần 51, ngân sách 14 triệu VND, promo=1 và peak=1. Kết quả ấy có bắt buộc bằng dự báo OLS ước lượng trên 38 tuần không?

**Bài 4 — CI mean và PI.** Một kết quả dự báo có điểm 160 booking, CI 95% của trung bình **[155,165]** và PI 95% cho tuần mới **[140,180]** (chỉ là số minh họa). Khoảng nào nên dùng khi lập kế hoạch năng lực có rủi ro tuần tới khác trung bình? Tại sao hai khoảng khác nhau?

**Bài 5 — Đánh giá sai số.** Cho 3 tuần test có actual **[100,120,140]**, predicted **[110,118,132]**. Tính MAE, RMSE và bias theo chiều **predicted − actual**. Hãy ghi đơn vị và diễn giải dấu bias.

**Bài 6 — Baseline và holdout.** Vì sao mô hình có train \(R^2\) cao nhưng holdout MAE tệ hơn dự báo trung bình train là một dấu hiệu cần điều tra? Vì sao không nên shuffle ngẫu nhiên dữ liệu tuần rồi gọi đó là phép dự báo tương lai hợp lệ?

**Bài 7 — Chênh dự báo kịch bản.** Với một mô hình tuyến tính có `promotion` 0/1 và các biến còn lại giống nhau, chứng minh chênh dự báo point giữa hai kịch bản bằng hệ số promotion. Có thể lấy hiệu hai PI để tạo CI đúng cho chênh trung bình hai kịch bản không?

**Bài 8 — Ngoại suy.** Model được fit trên ngân sách **8–18 triệu VND**, tuần 1–38. Một người muốn dùng nó với 50 triệu VND ở tuần 100. Có những lý do nào khiến kết quả thiếu đáng tin? Đề xuất cách xử lý.

**Bài 9 — Lệch do biến bị bỏ sót.** Các tuần có nhu cầu cao thường được tăng ngân sách cùng lúc với nhiều thay đổi sản phẩm. Hệ số ngân sách dương có thể phản ánh điều gì ngoài tác động trực tiếp của ngân sách? Nếu cần chứng minh ROI tăng ngân sách, bước nghiên cứu nào phù hợp hơn?

**Bài 10 — Heteroskedasticity và autocorrelation.** Nếu residual có phương sai tăng theo fitted và autocorrelation lag1 lớn, vì sao chỉ chạy HC3 rồi đọc PI mặc định là chưa đủ? Nêu ít nhất hai điều cần kiểm tra hoặc thay đổi.

**Bài 11 — Outcome count.** Vì sao OLS có thể không phù hợp cho các nhóm tuần có booking rất thấp? Poisson hoặc Negative Binomial thay đổi cách diễn giải hệ số thế nào? Khi lượng khách đủ điều kiện mỗi tuần khác nhau, biến nào có thể phải bổ sung?

**Bài 12 — Viết báo cáo.** Từ bảng được tính ở Ô 4, 6, 8 và 14 trong notebook, soạn đoạn cho quản lý gồm: (a) forecast tuần 51 và PI; (b) MAE/RMSE/bias holdout so baseline; (c) ít nhất hai hệ số có đơn vị và CI; (d) giới hạn dữ liệu/thử nghiệm; (e) điều không thể suy ra về causal ROI. Không tự điền số liệu nếu chưa chạy notebook.

### Đáp án tự đối chiếu

1. **Bài 1:** Grain mô hình là **một hàng/tuần**; tổng số booking confirmed theo `week_start`, với khóa booking đã được loại trùng và định nghĩa trạng thái/nhãn đúng kỳ. Không dùng từng booking làm quan sát tuần độc lập.
2. **Bài 2:** Mỗi **1 triệu VND** ngân sách cao hơn liên hệ với **3,5 booking/tuần** trong trung bình có điều kiện nếu giữ các biến khác; promo=1 liên hệ với **+12 booking/tuần** so với 0 theo mô hình. **Không tự nói nhân quả**. Nếu đơn vị là VND, hệ số thành \(3{,}5/1.000.000=\boxed{0{,}0000035}\) booking trên 1 VND.
3. **Bài 3:** \(65+3{,}8\times14+17+12+0{,}45\times51=\boxed{170{,}15}\). Đây là **giá trị nền của cơ chế tạo số giả định**, không bắt buộc bằng dự báo của hồi quy fit từ mẫu có nhiễu.
4. **Bài 4:** **PI [140,180]** phù hợp hơn khi cần thể hiện biến động của một **tuần mới** theo giả định; **CI mean [155,165]** chỉ nói về trung bình có điều kiện. Một tuần thực tế còn có nhiễu riêng.
5. **Bài 5:** Sai số predicted−actual là **[+10,−2,−8]**. MAE \(=(10+2+8)/3=\boxed{6{,}67}\) booking; RMSE \(=\sqrt{(100+4+64)/3}=\sqrt{56}\approx\boxed{7{,}48}\) booking; bias \(=(10-2-8)/3=\boxed{0}\) booking. **Bias 0 không có nghĩa mô hình không sai**.
6. **Bài 6:** Có thể là overfitting, cấu trúc thay đổi, phân phối test khác train hoặc leakage trong đánh giá. Holdout theo thời gian mô phỏng đúng chiều quá khứ→tương lai; shuffle có thể làm mô hình học thông tin gần tương lai một cách thiếu thực tế.
7. **Bài 7:** Giữ mọi biến khác, \(\hat y(P=1)-\hat y(P=0)=\widehat\beta_{\mathrm{promo}}\). CI cho chênh cần dùng **phương sai contrast**/CI hệ số theo mô hình, **không trừ hai PI độc lập**.
8. **Bài 8:** Ngân sách 50 triệu và tuần 100 nằm xa miền huấn luyện; quan hệ có thể bão hòa, thay đổi mùa vụ hoặc chính sách. Không coi output là dự báo đáng tin; cần dữ liệu/mô hình ở vùng mới, kiểm tra nhạy cảm và gắn cảnh báo ngoại suy.
9. **Bài 9:** Hệ số có thể phản ánh **nhu cầu nền, thay đổi sản phẩm, mùa vụ hoặc chiến dịch đồng thời**. Muốn ước lượng causal ROI, thiết kế thí nghiệm tăng ngân sách/geo experiment hoặc một nghiên cứu nhân quả có nhận diện phù hợp.
10. **Bài 10:** HC3 không tự xử lý autocorrelation và không biến PI mặc định thành khoảng được hiệu chỉnh. Cần xem phần dư theo thời gian, các lag, mô hình sai số/forecast interval phù hợp và phương pháp HAC/cluster nếu mục tiêu là SE hệ số theo thiết kế.
11. **Bài 11:** Count không âm, có thể skew/variance tăng theo mean; OLS có thể dự báo âm và PI không đúng. Poisson/NB với **log link** diễn giải hệ số qua \(\exp(\beta)\) như thay đổi theo tỷ lệ kỳ vọng; cân nhắc **offset log(exposure)** khi số khách đủ điều kiện thay đổi.
12. **Bài 12:** Cấu trúc tối thiểu: “Với các inputs tuần 51, point forecast là … booking/tuần, PI 95% …; trên holdout 12 tuần, MAE … và baseline …; hệ số ngân sách … booking trên 1 triệu VND (CI …), promo … booking theo trạng thái (CI …); kết quả chỉ là liên hệ có điều kiện và bị giới hạn bởi dữ liệu 50 tuần/ngoại suy/sai số. Không thể kết luận ROI nhân quả khi thiếu thiết kế đánh giá tác động.” Điền số từ notebook, **không bịa số từ phương trình sinh dữ liệu**.

## 14. Checklist bàn giao mô hình hồi quy

- [ ] Đã ghi **câu hỏi quyết định, estimand, grain, biến đích, đơn vị, cửa sổ thời gian và nguồn dữ liệu**.
- [ ] Dữ liệu đã kiểm tra trùng khóa, missing, định nghĩa confirmed, cửa sổ tuần và thời điểm cutoff.
- [ ] Biến giải thích có thực sự **sẵn có tại lúc dự báo** không?
- [ ] Có tách **train/validation/test** đúng thời gian; không dùng test chọn mô hình rồi gọi là độc lập.
- [ ] Đã ghi phương trình, biến/đơn vị, cách mã hóa cờ, các biến tham chiếu và phạm vi của dữ liệu.
- [ ] Bảng hệ số có estimate, SE, CI, đơn vị và diễn giải **có điều kiện**.
- [ ] Không diễn giải p-value hoặc hệ số thành xác suất đúng/quan hệ nhân quả.
- [ ] Bảng dự báo có kỳ đích, input kịch bản, point, **CI mean và PI quan sát phân biệt rõ**.
- [ ] Đã báo MAE, RMSE, bias **trên holdout**, so với baseline hợp lệ.
- [ ] Đã kiểm tra độ bao phủ PI trên dữ liệu chưa fit và nhắc đến giới hạn cỡ mẫu.
- [ ] Đã xem phần dư, heteroskedasticity, autocorrelation, nonlinearity và điểm ảnh hưởng lớn.
- [ ] Đã kiểm tra multicollinearity, biến thiếu và sự ổn định của hệ số khi đổi đặc tả.
- [ ] Có cảnh báo **ngoại suy** theo ngân sách, thời gian và phân khúc.
- [ ] Khi outcome là count/tỷ lệ, đã xem mô hình phù hợp hơn nếu OLS vi phạm cấu trúc dữ liệu.
- [ ] Nếu báo kịch bản thay đổi ngân sách/khuyến mại, ghi rõ **conditional association ≠ causal effect**.
- [ ] Đã phân biệt **mô hình fit train để backtest** với **mô hình refit toàn bộ lịch sử để vận hành**.
- [ ] Kế hoạch giám sát sau triển khai có kiểm tra drift, chất lượng dữ liệu, sai số và người chịu trách nhiệm.
- [ ] Khuyến nghị kinh doanh có chi phí, guardrail và dữ liệu/thiết kế bổ sung cần thiết.

## Ghi nhớ

- **Dự báo** và **ước lượng hệ số** là hai đầu ra khác nhau của cùng một mô hình; không được dùng hệ số như bằng chứng nhân quả khi thiết kế không cho phép.
- **Hệ số cần đơn vị, chiều và điều kiện giữ cố định**; intercept có thể không có ý nghĩa tại điểm ngoài miền dữ liệu.
- **CI cho trung bình điều kiện** khác **PI cho một quan sát mới**; PI thường rộng hơn vì thêm dao động thực tế của outcome.
- **Dữ liệu train không đủ để chứng minh dự báo tốt**; cần holdout theo thời gian và baseline.
- **MAE/RMSE/bias** đo khía cạnh khác nhau; bias trung bình 0 vẫn có thể có sai số lớn.
- **Hệ số có p-value nhỏ không tự đồng nghĩa hiệu quả kinh tế**; cần đo chi phí, lợi nhuận, độ bất định và chiến lược nhân quả nếu muốn quyết định can thiệp.
- **Hồi quy tuyến tính trên count** là công cụ minh họa thuận tiện, nhưng có thể không phù hợp với phương sai và miền giá trị của booking.
- **Ngoại suy, rò rỉ dữ liệu, biến bị bỏ sót, autocorrelation và drift** là các lý do quan trọng khiến kết quả có vẻ chính xác trở nên thiếu tin cậy.

Thói quen **“xác định câu hỏi và đơn vị → fit đúng dữ liệu quá khứ → đánh giá dự báo ngoài mẫu → báo hệ số và khoảng có ý nghĩa → kiểm tra miền áp dụng và giới hạn → đề xuất hành động theo mức chứng cứ”** giúp người làm DATA_ANALYTICS trình bày hồi quy như **một công cụ hỗ trợ quyết định có thể kiểm chứng**, không phải một bảng hệ số hứa hẹn chắc chắn về tương lai.
