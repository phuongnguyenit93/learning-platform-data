# Kiểm tra residual, phương sai thay đổi và điểm ảnh hưởng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **sai số lý thuyết (error)**, **residual trong mẫu**, **sai số dự báo ngoài mẫu** và giải thích vì sao residual không tự chứng minh một mô hình đúng.
2. Kiểm tra residual theo **giá trị dự đoán, biến giải thích, thời gian**, nhận biết hình dạng cong, phễu, cụm và những điểm bất thường.
3. Giải thích **phương sai thay đổi (heteroscedasticity)**, thực hành kiểm định **Breusch–Pagan** và **White**, đồng thời hiểu giới hạn của p-value trong mẫu nhỏ.
4. Phân biệt **OLS standard errors** với **heteroscedasticity-robust standard errors**, đặc biệt **HC3**; biết trường hợp cân nhắc WLS, biến đổi mô hình hoặc phương pháp theo cụm.
5. Tính và diễn giải **leverage (hat values)**, **studentized residual**, **Cook's distance**, **DFFITS** và **DFBETAS** để phát hiện các quan sát có thể ảnh hưởng mạnh đến hệ số.
6. So sánh mô hình **có và không có** một quan sát được gắn cờ như một kiểm tra độ nhạy có kiểm soát, **không tự xóa điểm** chỉ vì nó làm thay đổi kết quả.
7. Thực hành bằng **Python/statsmodels** hoặc **R** trên dữ liệu giả định, tổng hợp phát hiện thành khuyến nghị có giới hạn cho quyết định kinh doanh.

Trong module **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trong chương **Hồi quy cho phân tích**, việc có một đường hồi quy, hệ số dương và chỉ số \(R^2\) cao **chưa đủ** để tin vào suy luận hay dự báo. Bài này tập trung vào ba câu hỏi chẩn đoán: **mô hình sai ở đâu**, **độ biến thiên phần dư có ổn định không**, và **quan sát nào chi phối kết quả**.

**Thông điệp chính:** Một điểm có residual lớn chưa chắc có leverage cao; điểm có leverage cao chưa chắc là điểm sai; một điểm chỉ được gọi là **ảnh hưởng mạnh** nếu sự có mặt của nó có thể làm thay đổi đáng kể kết quả khớp mô hình. Không có chẩn đoán đơn lẻ nào thay thế việc hiểu cơ chế thu thập dữ liệu và câu hỏi kinh doanh.

## 1. Bài toán xuyên suốt: ngân sách và doanh thu chiến dịch

Giả sử nhóm tăng trưởng muốn hỏi:

> “Doanh thu chiến dịch thường liên hệ thế nào với ngân sách quảng cáo, và có thể tin vào hệ số hồi quy để đánh giá thay đổi ngân sách hay không?”

Đây là **bài toán quan sát giả định**, không phải một thử nghiệm đã ngẫu nhiên hóa ngân sách. Ta dùng mô hình hồi quy tuyến tính một biến để học cách **chẩn đoán**, không tuyên bố chi ngân sách thêm 1 triệu VND chắc chắn **gây ra** doanh thu tăng một lượng bằng hệ số hồi quy.

### 1.1. Định nghĩa dữ liệu

| Thành phần | Ý nghĩa |
| --- | --- |
| **Grain** | Một chiến dịch độc lập theo quy ước minh họa; mỗi campaign_id một dòng. |
| **Biến giải thích X** | **spend_million_vnd** — ngân sách đã chi, đơn vị triệu VND/chiến dịch. |
| **Biến kết quả Y** | **revenue_million_vnd** — doanh thu được ghi nhận, cùng đơn vị triệu VND/chiến dịch. |
| **Cửa sổ đo** | Cùng một quy tắc ghi nhận doanh thu sau khi chiến dịch đủ thời gian chốt số liệu. |
| **Câu hỏi mô hình** | Mean doanh thu **có điều kiện trên X** biến đổi ra sao theo X? |
| **Giả định thực hành** | Tạm coi 20 chiến dịch là những quan sát độc lập để minh họa OLS. |

**Không có dữ liệu thực tế của Rental App trong bảng này.** Toàn bộ mã, tiền và kết quả được tạo **giả định phục vụ bài học**, nhằm minh họa rõ các kiểu chẩn đoán và giới hạn của hồi quy.

### 1.2. Bộ 20 chiến dịch

| campaign_id | Ngân sách X (triệu VND) | Doanh thu Y (triệu VND) | Gợi ý cần kiểm tra |
| --- | ---: | ---: | --- |
| C01 | 2 | 19 | — |
| C02 | 3 | 26 | — |
| C03 | 4 | 26 | — |
| C04 | 5 | 35 | — |
| C05 | 6 | 33 | — |
| C06 | 7 | 44 | — |
| C07 | 8 | 40 | — |
| C08 | 9 | 53 | — |
| C09 | 10 | 47 | — |
| **C10** | **11** | **95** | Doanh thu cao hơn rõ so với các chiến dịch cùng mức X. |
| C11 | 12 | 54 | — |
| C12 | 13 | 71 | — |
| C13 | 14 | 61 | — |
| C14 | 15 | 80 | — |
| C15 | 16 | 68 | — |
| C16 | 17 | 89 | — |
| C17 | 18 | 75 | — |
| C18 | 19 | 98 | — |
| C19 | 20 | 82 | — |
| **C20** | **40** | **142** | Ngân sách rất xa vùng 2–20 của 19 chiến dịch còn lại. |

Đối soát tổng:

\[
n=20,\qquad\sum X_i=249,\qquad \sum Y_i=1.238.
\]

\[
\overline X=249/20=12{,}45,\qquad
\overline Y=1.238/20=61{,}90.
\]

Chiến dịch C10 có **doanh thu bất thường tại mức X phổ biến**. C20 có **X = 40 triệu**, vượt xa phần lớn vùng quan sát của biến giải thích. Chúng ta **chưa biết** hai chiến dịch này có bị nhập sai hay không, và **không được xóa chúng để làm biểu đồ đẹp hơn**.

### 1.3. Hợp đồng dữ liệu cần kiểm tra trước hồi quy

- **Không trùng khóa:** một campaign_id xuất hiện một lần; tránh JOIN nhiều bảng doanh thu làm nhân dòng chi phí.
- **Đơn vị thống nhất:** triệu VND cho cả X và Y; không lẫn nghìn, triệu hay tỷ VND.
- **Cùng định nghĩa revenue:** doanh thu gross/net, quy tắc hoàn tiền, attribution window và thuế phải thống nhất.
- **Cửa sổ hoàn tất:** chiến dịch mới chưa đủ thời gian thu doanh thu không được mặc nhiên so như chiến dịch đã kết thúc đủ kỳ.
- **Không âm nếu hợp đồng yêu cầu:** ngân sách và doanh thu ghi nhận ở đây được giả định không âm.
- **Không suy luận nhân quả:** ngân sách có thể tăng ở những chiến dịch nhiều tiềm năng, vào mùa cao điểm hoặc trên kênh khác; đó có thể là các biến gây nhiễu.

## 2. OLS, fitted value, error và residual

### 2.1. Mô hình và tham số

Mô hình tuyến tính đơn:

\[
Y_i=\beta_0+\beta_1X_i+\varepsilon_i.
\]

Trong đó:

- \(\beta_0,\beta_1\) là các **hệ số quần thể** trong mô hình được giả định.
- \(\varepsilon_i=Y_i-(\beta_0+\beta_1X_i)\) là **error** chưa quan sát được vì hệ số quần thể chưa biết.
- **OLS** ước lượng \(\widehat\beta_0,\widehat\beta_1\) bằng cách tối thiểu hóa tổng bình phương **residual**:

\[
\min_{b_0,b_1}
\sum_{i=1}^{n}(Y_i-b_0-b_1X_i)^2.
\]

Giá trị dự đoán **trong mẫu**:

\[
\widehat Y_i=\widehat\beta_0+\widehat\beta_1X_i.
\]

**Residual trong mẫu**:

\[
\boxed{e_i=Y_i-\widehat Y_i}.
\]

Residual dương nghĩa là **doanh thu quan sát cao hơn doanh thu mà đường hồi quy dự đoán**, residual âm nghĩa là thấp hơn. Residual **không tự bằng lỗi nghiệp vụ hoặc lỗi dữ liệu**.

### 2.2. Kết quả ước lượng của bộ dữ liệu

Với OLS có intercept trên 20 dòng ở mục 1, số làm tròn:

\[
\boxed{
\widehat Y=20{,}4479+3{,}3295X
}.
\]

Ở \(X=10\) triệu VND, fitted revenue là:

\[
\widehat Y(10)\approx20{,}4479+3{,}3295(10)
\approx53{,}7428\ \text{triệu VND}.
\]

Đối với C09, doanh thu thật là 47 triệu nên residual:

\[
e_{\mathrm{C09}}\approx47-53{,}7428=-6{,}7428.
\]

Đối với C10 (\(X=11,Y=95\)):

\[
\widehat Y_{\mathrm{C10}}\approx57{,}0722,\qquad
e_{\mathrm{C10}}\approx\boxed{37{,}9278}.
\]

Đối với C20 (\(X=40,Y=142\)):

\[
\widehat Y_{\mathrm{C20}}\approx153{,}6273,\qquad
e_{\mathrm{C20}}\approx\boxed{-11{,}6273}.
\]

**C10 có |residual| lớn hơn C20**, nhưng điều đó chưa đủ để kết luận C10 **ảnh hưởng lên đường hồi quy mạnh hơn** C20. Lý do nằm ở **vị trí X**, tức leverage.

### 2.3. Những điều đúng theo đại số OLS không chứng minh mô hình đúng

Trong OLS có intercept và ma trận thiết kế hạng đầy đủ, residual trong mẫu thỏa:

\[
\sum_i e_i=0,
\qquad
\sum_i X_i e_i=0
\]

(bỏ qua sai số dấu phẩy động).

Điều đó là **điều kiện tối ưu hóa** của OLS, không phải bằng chứng rằng:

- Dạng tuyến tính là đúng.
- \(E[\varepsilon\mid X]=0\) đúng trong quần thể.
- Phương sai error không đổi.
- Error độc lập theo thời gian/nhóm.
- Không có quan sát có ảnh hưởng mạnh.

Tương tự, \(R^2\) cao chỉ cho biết mức độ biến thiên Y được giải thích **trong mẫu theo một định nghĩa cụ thể**, không tự chứng minh mô hình đã thỏa các giả định hoặc có khả năng ngoại suy an toàn.

### 2.4. Residual trong mẫu khác forecast error

**In-sample residual** được tính từ mô hình đã thấy chính quan sát đó khi ước lượng hệ số, nên nó có thể bị **kéo về 0** tại những điểm có leverage cao.

**Out-of-sample prediction error** của một chiến dịch mới được tính bằng **doanh thu thực tế trừ dự đoán từ mô hình được xây mà không dùng kết quả của chiến dịch mới**. Đây là cơ sở quan trọng cho đánh giá khả năng dự báo và cần quy trình validation không rò rỉ dữ liệu.

Chỉ xem residual trên tập huấn luyện **không đủ** để xác nhận hiệu năng dự báo ngoài mẫu.

## 3. Đọc các biểu đồ residual

### 3.1. Residual vs fitted values

Biểu đồ đặt **\(\widehat Y_i\)** trên trục ngang và **\(e_i\)** trên trục dọc, có đường ngang 0.

Trong một mô hình có mean đúng dạng tuyến tính, phương sai điều kiện ổn định và không có cấu trúc bỏ sót lớn, ta kỳ vọng residual **phân tán tương đối ngẫu nhiên quanh 0**, không có hình dạng có quy luật nổi bật.

Những mẫu hình cần xem:

| Dấu hiệu | Khả năng gợi ý | Bước kiểm tra tiếp |
| --- | --- | --- |
| **Đường cong/U-shape** | Hàm trung bình bị mô hình tuyến tính một biến mô tả sai. | Kiểm tra phi tuyến, tương tác, spline, phân tầng; không vội chỉ sửa SE. |
| **Hình phễu mở rộng** | Phương sai error tăng cùng fitted value hoặc X. | Xem residual theo X, Breusch–Pagan/White, HC3, WLS khi có căn cứ. |
| **Các dải/cụm rời nhau** | Có nhóm nghiệp vụ khác nhau bị bỏ khỏi mô hình. | Kiểm tra channel, campaign type, vùng, mùa vụ. |
| **Một vài residual rất lớn** | Y bất thường so với fitted. | Kiểm tra source, studentized residual, ảnh hưởng tới hệ số. |
| **Biến động theo đoạn thời gian** | Có drift, mùa vụ, biến bị bỏ sót. | Xem theo thứ tự thời gian thực, mô hình theo kỳ, lỗi phụ thuộc. |
| **Không thấy mẫu hình rõ** | Chưa phát hiện dấu hiệu mạnh bằng mắt. | Không suy ra mô hình đúng; tiếp tục kiểm tra thiết kế và độ ổn định. |

**Điểm cần tránh:** Một đường thẳng ngang tại 0 trong residual plot không chứng minh mọi giả định OLS. Những quan hệ phi tuyến yếu, phương sai thay đổi nhẹ hoặc lỗi trong quần thể không được lấy mẫu có thể không hiện rõ.

### 3.2. Residual vs từng biến giải thích

Với nhiều X, một biểu đồ residual–fitted có thể che khuất cấu trúc liên hệ riêng theo **ngân sách, kênh, thời điểm hay cấp khách hàng**. Hãy vẽ residual theo **mỗi biến số quan trọng** và xem:

- Độ phân tán có tăng theo spend hay không?
- Có điểm ở ngoài vùng X thường gặp hay không?
- Có khác biệt residual theo kênh hoặc phân khúc?
- Có mô hình phi tuyến bị một điểm ảnh hưởng che khuất?

Với ví dụ này, các dao động doanh thu được tạo ra để có **độ phân tán tăng ở một số vùng ngân sách**, nhưng C10 và C20 cũng tác động mạnh lên đường OLS. Ta có thể **nghi ngờ** heteroscedasticity; kết luận trên dữ liệu thật cần thêm chẩn đoán, không dựa vào một hình đơn lẻ.

### 3.3. Scale–location plot

Biểu đồ thường đặt:

\[
\sqrt{|r_i|}
\quad\text{theo}\quad \widehat Y_i,
\]

trong đó \(r_i\) là **studentized residual** theo một quy ước đã định. Nếu đường xu hướng của \(\sqrt{|r_i|}\) tăng rõ cùng fitted, đó là một dấu hiệu phương sai có thể thay đổi.

**Không nhầm:** scale–location dùng **biến đổi residual để dễ nhìn độ phân tán**, không làm các residual gốc trở thành homoscedastic.

### 3.4. Normal Q–Q plot

Q–Q plot so sánh phân vị của residual đã chuẩn hóa với phân vị chuẩn:

- Dấu hiệu lệch ở hai đuôi gợi ý **đuôi nặng hoặc quan sát bất thường**.
- Dấu hiệu cong hệ thống có thể gợi ý phân phối residual không gần chuẩn.
- Cỡ mẫu nhỏ khiến đồ thị dao động đáng kể; một điểm lệch chưa tự chứng minh mô hình sai.

**Normality khác heteroscedasticity.** Error có thể phân phối không chuẩn nhưng phương sai vẫn hằng, hoặc chuẩn có điều kiện trên X nhưng phương sai thay đổi theo X. Q–Q plot **không thay** residual-vs-fitted hay kiểm tra phương sai.

Đặc biệt, **OLS không bắt buộc error chuẩn** để tồn tại nghiệm hoặc cho ước lượng điểm có ý nghĩa; tính chuẩn liên quan đến các phân phối suy luận **chính xác trong mẫu hữu hạn** ở mô hình cổ điển. Với các điều kiện hội tụ phù hợp, suy luận xấp xỉ có thể làm việc mà không yêu cầu chuẩn hoàn hảo.

### 3.5. Residual theo thời gian và thứ tự

Nếu chiến dịch có thứ tự ngày thực sự, vẽ residual theo **ngày/tuần** và xem sự phụ thuộc:

- Residual dương nhiều tuần liên tiếp.
- Một mùa cụ thể có residual khác hẳn.
- Độ biến thiên thay đổi theo đợt chiến dịch.

Trong bộ dữ liệu minh họa, C01…C20 **chỉ là mã chiến dịch, không phải thời gian**. **Không dùng thứ tự mã campaign_id như trục thời gian** rồi diễn giải tự tương quan. Khi có ngày thật, có thể kiểm tra ACF hoặc dùng chẩn đoán như Durbin–Watson với đúng thứ tự và mô hình; nếu error phụ thuộc, HC3 **không phải** phương pháp sửa chuẩn cho toàn bộ phụ thuộc.

## 4. Phương sai thay đổi là gì?

### 4.1. Homoscedasticity và heteroscedasticity

Trong một mô hình tuyến tính với mean điều kiện được mô tả đúng:

\[
E[Y_i\mid X_i]=\beta_0+\beta_1X_i.
\]

**Phương sai không đổi (homoscedasticity)**:

\[
\boxed{
\operatorname{Var}(\varepsilon_i\mid X_i=x)=\sigma^2
\quad\text{cho mọi x trong phạm vi xét}.
}
\]

**Phương sai thay đổi (heteroscedasticity)**:

\[
\boxed{
\operatorname{Var}(\varepsilon_i\mid X_i=x)=\sigma^2(x),
}
\]

trong đó độ phân tán error có thể thay đổi theo X.

Ví dụ nghiệp vụ:

- Chiến dịch ngân sách thấp thường tạo doanh thu gần một phạm vi hẹp; chiến dịch ngân sách cao có nhiều cách phân bổ và kết quả doanh thu dao động mạnh hơn.
- Chi tiêu người dùng có mức tuyệt đối và biến động tăng cùng quy mô tài khoản.
- Thời gian xử lý ticket có thể có đuôi dài hơn ở loại yêu cầu phức tạp.

Đây là **những cơ chế khả dĩ**, không phải quy luật bắt buộc. Phải kiểm tra dữ liệu và cách chọn mẫu.

### 4.2. Hệ quả đối với hệ số và suy luận

Trong mô hình OLS có **mean điều kiện đúng, exogeneity phù hợp, dữ liệu độc lập và các điều kiện đều đặn**, việc phương sai thay đổi **không tự khiến ước lượng hệ số OLS bị thiên lệch chỉ vì heteroscedasticity**. Tuy nhiên:

- OLS có thể **không hiệu quả** so với ước lượng khai thác cấu trúc phương sai đúng.
- **Sai số chuẩn OLS cổ điển**, dựa trên giả định phương sai hằng, có thể **sai**.
- Khi đó **p-value, CI và các kết luận** dùng SE cổ điển có thể đáng ngờ.
- Nếu còn **sai dạng hàm trung bình, biến bị bỏ sót, endogeneity hoặc phụ thuộc**, chỉ sửa SE không xử lý hết vấn đề.

**Phân biệt rõ:** Heteroscedasticity chủ yếu ảnh hưởng tới **độ bất định của hệ số theo công thức cổ điển**, trong khi một mô hình bị thiếu biến quan trọng có thể ảnh hưởng **ngay ước lượng hệ số**.

### 4.3. Bốn giả định hay bị nhập làm một

| Giả định/điều kiện | Câu hỏi | Khi vi phạm |
| --- | --- | --- |
| **Mean specification** | \(E[Y\mid X]\) có đúng dạng đã mô hình không? | Hệ số và dự báo có thể sai có hệ thống. |
| **Exogeneity** | \(E[\varepsilon\mid X]=0\) có hợp lý không? | OLS có thể biased/inconsistent, đặc biệt với mục tiêu nhân quả. |
| **Variance stability** | \(\operatorname{Var}(\varepsilon\mid X)\) có hằng không? | Conventional SE có thể sai; HC có thể giúp nếu điều kiện khác đáp ứng. |
| **Independence/dependence** | Error giữa các quan sát có độc lập hoặc cấu trúc phụ thuộc đã mô hình hóa không? | SE phải phản ánh phụ thuộc; HC3 một mình không đủ. |

Hình phễu có thể đồng thời xuất hiện do **phi tuyến bị bỏ sót**; vì vậy nên chẩn đoán **hàm trung bình** trước khi quyết định chỉ sửa **phương sai**.

## 5. Kiểm định Breusch–Pagan và White

### 5.1. Ý tưởng chung

Hai kiểm định hỗ trợ đánh giá liệu bình phương residual có liên hệ hệ thống với X hay không.

**Giả thuyết gốc:**

\[
H_0:\operatorname{Var}(\varepsilon_i\mid X_i)=\sigma^2.
\]

**Giả thuyết đối:** phương sai có thể phụ thuộc X theo những dạng được kiểm định nhận diện.

**Không bác bỏ H0** không chứng minh phương sai bằng nhau; bác bỏ H0 cũng không cho biết mô hình variance cụ thể đúng hay phương pháp nào tự động tối ưu.

### 5.2. Breusch–Pagan

Trong cách triển khai thường dùng kiểu **Koenker studentized Breusch–Pagan**, bình phương residual được hồi quy phụ lên các biến giải thích, và thống kê LM liên hệ với **n × \(R^2\)** của hồi quy phụ dưới các điều kiện phù hợp.

Trực giác:

1. Khớp mô hình OLS chính.
2. Tính residual \(e_i\).
3. Xem \(e_i^2\) có tăng/giảm có hệ thống theo các biến giải thích không.
4. Kiểm định bằng thống kê LM/F được thư viện tính theo biến thể đã chọn.

Breusch–Pagan có sức mạnh đối với **một số dạng variance phụ thuộc regressors**; không bao quát mọi cấu trúc heteroscedasticity. Kết quả còn chịu ảnh hưởng của kích thước mẫu và các quan sát rất khác biệt.

### 5.3. White test

White test thường đưa vào hồi quy phụ:

- Các biến giải thích.
- **Bình phương** của chúng.
- **Tích tương tác** giữa chúng, nếu có nhiều regressors.

Với một X, kiểm tra phương sai có thể phụ thuộc cả **X** và **\(X^2\)**.

White có thể nhận diện các dạng thay đổi phương sai linh hoạt hơn nhưng cần **nhiều bậc tự do hơn**, dễ thiếu ổn định khi mẫu nhỏ hoặc các biến tạo ra quan hệ cộng tuyến. Một kết quả White có ý nghĩa cũng có thể đi kèm **sai dạng hàm trung bình**; không được tự quy mọi tín hiệu vào riêng heteroscedasticity.

### 5.4. Cách đọc p-value của kiểm định chẩn đoán

| Kết quả | Diễn giải có điều kiện | Không được kết luận |
| --- | --- | --- |
| p < 0,05 | Có bằng chứng chống giả thuyết phương sai hằng theo dạng kiểm định tại mức 5%, **nếu giả định kiểm định phù hợp**. | “Mô hình chắc chắn sai toàn bộ” hoặc “HC3 chắc chắn xử lý mọi lỗi”. |
| p ≥ 0,05 | Chưa đủ bằng chứng bác bỏ giả thuyết phương sai hằng. | “Đã chứng minh error homoscedastic”. |
| Hai kiểm định khác nhau | Có thể do dạng variance, bậc tự do và cỡ mẫu. | “Chọn p nào nhỏ hơn để ghi báo cáo”. |

Với bộ dữ liệu **n = 20** có C10 và C20 đặc biệt, việc chạy kiểm định là **một chẩn đoán bổ sung**, không phải máy phán quyết. Nên đối chiếu với biểu đồ residual và phân tích điểm ảnh hưởng.

## 6. Sai số chuẩn vững với phương sai thay đổi: HC0, HC1, HC2, HC3

### 6.1. Công thức phương sai OLS cổ điển

Gọi \(X\) là ma trận thiết kế, gồm cột hằng số 1 và các biến giải thích; \(p\) là **số hệ số ước lượng, bao gồm intercept**.

Với error phương sai hằng:

\[
\widehat{\operatorname{Var}}_{\mathrm{OLS}}(\widehat\beta)
=\widehat\sigma^2(X^\top X)^{-1},
\qquad
\widehat\sigma^2=\frac{\sum_i e_i^2}{n-p}.
\]

Trong dữ liệu này, \(n=20\) và \(p=2\).

Khi variance thay đổi, công thức dạng \(\widehat\sigma^2(X^\top X)^{-1}\) có thể không ước lượng đúng độ bất định của hệ số.

### 6.2. Sandwich covariance

Ước lượng **HC0** có dạng:

\[
\boxed{
\widehat V_{\mathrm{HC0}}
=(X^\top X)^{-1}
X^\top\operatorname{diag}(e_i^2)X
(X^\top X)^{-1}.
}
\]

Các biến thể HC1, HC2, HC3 thay đổi cách hiệu chỉnh để xử lý cỡ mẫu hữu hạn và leverage theo những quy tắc khác nhau:

- **HC0:** dùng \(e_i^2\) trực tiếp trong phần giữa sandwich.
- **HC1:** hiệu chỉnh hệ số theo kích thước mẫu, thường liên hệ \(n/(n-p)\).
- **HC2:** dùng dạng \(e_i^2/(1-h_{ii})\).
- **HC3:** dùng dạng \(e_i^2/(1-h_{ii})^2\).

Trong đó \(h_{ii}\) là **leverage** của quan sát i. Vì \(1-h_{ii}\) nhỏ với điểm leverage cao, **HC3** có cơ chế tăng trọng số phần bất định liên quan điểm đó so với HC0.

**Lưu ý:** “HC3” không có nghĩa CI/p-value được bảo đảm chính xác trong mọi mẫu rất nhỏ. Các phương pháp HC dựa trên giả định và xấp xỉ nhất định; khi có điểm leverage cực cao hoặc chỉ vài đơn vị độc lập, kết quả vẫn có thể mong manh.

### 6.3. Điều HC3 làm và không làm

**HC3 giúp:**

- Ước lượng covariance/SE của **cùng hệ số OLS** theo một công thức có thể chịu variance thay đổi tốt hơn conventional SE.
- Giảm phụ thuộc vào giả định **homoscedasticity** khi suy luận về hệ số, dưới những điều kiện khác thích hợp.

**HC3 không tự:**

- Thay đổi **\(\widehat\beta\)** hoặc fitted values của OLS.
- Sửa thiếu biến, phi tuyến, endogeneity hoặc lỗi ghi nhận doanh thu.
- Xử lý phụ thuộc trong cùng người dùng, nhân viên, cửa hàng hay chuỗi thời gian.
- Làm cho điểm leverage cao biến mất.
- Chứng minh ngân sách **gây ra** doanh thu.

Nếu quan sát phụ thuộc theo **cụm**, có thể cần **cluster-robust covariance** hoặc mô hình phụ thuộc phù hợp. Nếu phụ thuộc theo **thời gian**, cân nhắc phương pháp như **HAC/Newey–West** khi giả định sử dụng tương ứng thỏa; đừng chọn chỉ theo tên.

## 7. WLS, biến đổi và sửa mô hình: khi nào hữu ích?

### 7.1. Weighted least squares (WLS)

Nếu có một mô hình đáng tin cho phương sai điều kiện:

\[
\operatorname{Var}(\varepsilon_i\mid X_i)=\sigma_i^2,
\]

thì **WLS** thường cho trọng số:

\[
w_i\propto\frac1{\sigma_i^2}.
\]

WLS tối thiểu hóa:

\[
\sum_i w_i(Y_i-\beta_0-\beta_1X_i)^2.
\]

**Không lấy trọng số 1/X hoặc 1/Y chỉ vì nhìn residual plot giống phễu.** Cần biện minh bằng cơ chế phương sai, lý thuyết đo lường hoặc mô hình ước lượng variance, rồi kiểm tra độ nhạy và hiệu quả.

Ví dụ hợp lệ về nguyên tắc: mỗi điểm Y là **trung bình của số lượt đo khác nhau**, có ước lượng variance đo lường \(\widehat\sigma_i^2\) đủ đáng tin; có thể cân nhắc trọng số nghịch variance để phản ánh độ chính xác khác nhau. Nhưng cần nhớ **estimand** có thể thay đổi nếu ý nghĩa các dòng và trọng số không được xác định rõ.

### 7.2. Biến đổi log

Với \(Y>0\), mô hình:

\[
\log Y=\beta_0+\beta_1X+\varepsilon
\]

có thể hữu ích khi sai số mang tính **tương đối/nhân** hơn là tuyệt đối. Nhưng hệ số khi đó biểu diễn thay đổi trên **thang log**, không còn là số triệu VND doanh thu trên mỗi triệu VND ngân sách.

Nếu dùng \(\log Y\), dự đoán ngược \(\exp(\widehat{\log Y})\) **không mặc nhiên bằng mean \(E[Y\mid X]\)**, vì biến đổi phi tuyến; có thể cần hiệu chỉnh retransformation như **smearing** theo giả định thích hợp.

**Không biến đổi chỉ để khiến p-value nhỏ hơn**. Chỉ làm khi mô hình mới phù hợp câu hỏi và cơ chế dữ liệu, rồi ghi cách diễn giải mới.

### 7.3. Sửa dạng hàm trung bình

Nếu residual có hình cong, giải pháp có thể là:

- Thêm **biến phi tuyến** có căn cứ như \(X^2\) hoặc spline.
- Thêm **tương tác** khi hiệu ứng của X khác theo kênh/nhóm.
- Thêm biến gây nhiễu đo được nếu mục tiêu là diễn giải hệ số dưới các giả định phù hợp.
- Xem xét mô hình **GLM** khi Y là đếm, nhị phân hoặc có phân phối đặc thù.

**Quan trọng:** Sửa covariance bằng HC3 không giải quyết một **hàm trung bình bị sai**. Với mục tiêu dự báo, cần kiểm tra hiệu năng **ngoài mẫu** và tránh điều chỉnh quá khớp theo 20 chiến dịch minh họa.

## 8. Ba khái niệm khác nhau: residual lớn, leverage cao, influence lớn

### 8.1. Leverage: vị trí X xa vùng dữ liệu phổ biến

Trong OLS:

\[
\widehat Y=HY,
\qquad
H=X(X^\top X)^{-1}X^\top.
\]

Ma trận \(H\) gọi là **hat matrix**; phần tử đường chéo:

\[
\boxed{h_{ii}=H_{ii}}
\]

là **leverage** của quan sát i. Nó mô tả quan sát i có vị trí **hiếm/xa trong không gian biến X** đến mức nào và mức độ tự tác động lên fitted value của chính nó.

Với hồi quy một biến có intercept:

\[
\boxed{
h_{ii}=\frac1n+
\frac{(X_i-\overline X)^2}
{\sum_j(X_j-\overline X)^2}.
}
\]

Các tính chất khi \(X\) hạng đầy đủ:

\[
0\le h_{ii}\le1,\qquad
\sum_i h_{ii}=p,\qquad
\overline h=\frac pn.
\]

Ở đây \(n=20\), \(p=2\), nên **leverage trung bình**:

\[
\frac pn=\frac2{20}=0{,}10.
\]

Một quy tắc gợi ý **2p/n** là **0,20**; một số tài liệu dùng **3p/n** là **0,30**. Đây **chỉ là ngưỡng sàng lọc**, không phải ranh giới xác suất hoặc bằng chứng dữ liệu sai.

### 8.2. Tính leverage cho C20 và C10

Với dữ liệu ở mục 1:

\[
\overline X=12{,}45,\qquad
\sum_i(X_i-\overline X)^2=1.368{,}95.
\]

Với **C20, X = 40**:

\[
\begin{aligned}
h_{\mathrm{C20}}
&=\frac1{20}
+\frac{(40-12{,}45)^2}{1.368{,}95}\\
&\approx\boxed{0{,}604}.
\end{aligned}
\]

Đây là **leverage rất cao** so với trung bình 0,10 và ngưỡng gợi ý 0,20.

Với **C10, X = 11**, gần trung tâm X:

\[
\begin{aligned}
h_{\mathrm{C10}}
&=\frac1{20}
+\frac{(11-12{,}45)^2}{1.368{,}95}\\
&\approx\boxed{0{,}052}.
\end{aligned}
\]

**C10:** X bình thường nhưng Y cao bất thường, có **residual lớn**, **leverage thấp**. **C20:** X khác biệt rõ, có **leverage cao**; residual của C20 nhỏ hơn C10 theo trị tuyệt đối, nhưng ảnh hưởng lên đường hồi quy có thể lớn hơn.

### 8.3. Studentized residual: chuẩn hóa độ bất thường của Y

Residual thô có đơn vị triệu VND; khó so sánh trực tiếp độ lớn giữa các điểm có leverage khác nhau. **Internally studentized residual** thường có dạng:

\[
\boxed{
r_i=\frac{e_i}
{\widehat\sigma\sqrt{1-h_{ii}}}.
}
\]

Với \(\widehat\sigma^2=MSE=\sum e_i^2/(n-p)\).

**Externally studentized residual** hay **deleted studentized residual** dùng một ước lượng \(\widehat\sigma_{(i)}\) từ mô hình **bỏ quan sát i**:

\[
\boxed{
t_i=\frac{e_i}
{\widehat\sigma_{(i)}\sqrt{1-h_{ii}}}.
}
\]

Phương pháp external giảm một dạng che khuất khi điểm bất thường tự làm tăng MSE của chính mô hình. Dùng **|t_i| > 3** như một **gợi ý cần kiểm tra**, không phải chứng nhận điểm sai hoặc một phép kiểm định vô điều kiện 5%. Nếu kiểm tra hàng nghìn điểm, nhiều giá trị lớn có thể xuất hiện do ngẫu nhiên; cần xét đa kiểm định và bối cảnh.

### 8.4. Influence: điểm có thay đổi mô hình đáng kể không?

**Influence** nói về mức thay đổi của kết quả ước lượng khi một quan sát có mặt hoặc được bỏ ra, không chỉ về khoảng cách của nó tới đường fit.

Một điểm có thể:

- **Residual lớn, leverage thấp:** Y khác fitted rõ tại X phổ biến. Có thể ảnh hưởng một số thước đo nhưng không luôn xoay mạnh hệ số dốc.
- **Leverage cao, residual rất nhỏ:** X xa trung tâm nhưng Y nằm sát đường fit. Nó có thể **khóa/neo** độ dốc dù Cook's D tại mô hình hiện tại không nhất thiết lớn.
- **Leverage cao cùng residual đáng kể:** khả năng **influence mạnh** lên hệ số, fitted values và dự báo.

**Không có đồng nhất:** outlier theo Y ≠ high leverage theo X ≠ influential observation.

## 9. Cook's distance, DFFITS và DFBETAS

### 9.1. Cook's distance

Cook's distance \(D_i\) đo mức thay đổi chung của **fitted values hoặc vector hệ số**, tính trong một chuẩn có liên hệ với residual, leverage và MSE.

Với OLS tiêu chuẩn:

\[
\boxed{
D_i=
\frac{e_i^2}{p\,MSE}
\frac{h_{ii}}{(1-h_{ii})^2}
}.
\]

Trong đó **p bao gồm intercept**; trong bài \(p=2\), \(MSE=\sum e_i^2/(n-p)\).

Trực giác:

- **\(|e_i|\)** cao làm D có thể tăng.
- **\(h_{ii}\)** cao cũng làm D có thể tăng mạnh, đặc biệt khi \(1-h_{ii}\) nhỏ.
- Kết quả phụ thuộc cấu trúc của **toàn bộ mẫu** và model fit.

Các quy tắc sàng lọc:

- **\(D_i>4/n\)**: gợi ý kiểm tra. Với n=20: **4/20 = 0,20**.
- **\(D_i>1\)**: thường được xem là cần xem xét nghiêm túc trong nhiều tài liệu thực hành.

Đây **không phải p-value** và không phải quy tắc tự động xóa. Ngưỡng thích hợp còn phụ thuộc n, p, thiết kế và mục đích.

### 9.2. Hai điểm nổi bật của bộ dữ liệu

| Campaign | X | Y | Residual xấp xỉ | Leverage xấp xỉ | Cook's D xấp xỉ |
| --- | ---: | ---: | ---: | ---: | ---: |
| **C10** | 11 | 95 | **+37,93** | **0,052** | **0,292** |
| **C20** | 40 | 142 | **−11,63** | **0,604** | **1,852** |

**C10:** residual lớn nhất và vượt ngưỡng Cook 0,20 một phần. **C20:** residual nhỏ hơn C10 nhưng leverage rất cao, nên **Cook's D lớn hơn nhiều**. C20 là điểm cần kiểm tra mức độ chi phối đường hồi quy, **không có nghĩa C20 chắc chắn sai**.

### 9.3. DFFITS

**DFFITS** chuẩn hóa mức thay đổi **fitted value tại điểm i** khi bỏ chính điểm i khỏi mô hình:

\[
\operatorname{DFFITS}_i
=\frac{\widehat Y_i-\widehat Y_{i(i)}}
{\widehat\sigma_{(i)}\sqrt{h_{ii}}},
\]

trong đó \(\widehat Y_{i(i)}\) là dự đoán tại X_i từ mô hình không có điểm i, và \(\widehat\sigma_{(i)}\) là sai số chuẩn residual của mô hình bỏ i theo quy ước.

Quy tắc sàng lọc hay gặp:

\[
|\operatorname{DFFITS}_i|>
2\sqrt{\frac pn}.
\]

Với n=20,p=2, ngưỡng này:

\[
2\sqrt{2/20}\approx0{,}632.
\]

**DFFITS tập trung vào fitted value tại quan sát**, khác Cook's distance đo ảnh hưởng tổng thể hơn. Các ngưỡng đều là **heuristic**.

### 9.4. DFBETAS

**DFBETAS** chuẩn hóa thay đổi của **từng hệ số** khi bỏ điểm i:

\[
\operatorname{DFBETAS}_{ij}
=\frac{\widehat\beta_j-\widehat\beta_{j(i)}}
{\widehat{SE}_{(i)}(\widehat\beta_j)}
\]

theo quy ước chuẩn hóa của công cụ.

Nếu cần hiểu **quan sát nào tác động lên hệ số ngân sách**, hãy xem **DFBETAS của slope spend**, không chỉ Cook's D của cả mô hình.

Quy tắc sàng lọc hay gặp:

\[
|\operatorname{DFBETAS}_{ij}|>
\frac2{\sqrt n}
\approx0{,}447 \quad (n=20).
\]

**Không so sánh trị tuyệt đối của DFBETAS với số triệu VND:** đây là đại lượng đã chuẩn hóa, không có đơn vị ngân sách/doanh thu.

### 9.5. Không xóa điểm trước khi hiểu ảnh hưởng

Một quy trình kiểm tra an toàn:

1. Đọc **campaign_id**, ngày, kênh, ngân sách và doanh thu của điểm bị gắn cờ.
2. Kiểm tra lỗi nhập đơn vị, nhân bản JOIN, hoàn tiền, phân bổ doanh thu hoặc cửa sổ chưa hoàn tất.
3. Xem điểm có thuộc **đúng quần thể đích** không (chiến dịch đặc biệt vẫn có thể hợp lệ).
4. So sánh hệ số và dự báo **có/không có điểm** như **sensitivity analysis**.
5. Chỉ loại nếu có **quy tắc loại trừ có căn cứ và được công bố**; giữ báo cáo toàn mẫu làm mốc nếu điểm hợp lệ.
6. Nếu muốn mô hình bền với ngoại lệ, cân nhắc **robust regression** hoặc mô hình phân tầng, nhưng phải định nghĩa rõ estimand và giới hạn.

## 10. Phân tích bỏ một điểm (leave-one-out) trên ví dụ

Một cách kiểm chứng thực dụng là khớp lại mô hình **sau khi tạm loại từng điểm** chỉ để đánh giá độ nhạy.

Với bộ 20 chiến dịch:

| Mô hình OLS | n | Intercept xấp xỉ | Slope ngân sách xấp xỉ |
| --- | ---: | ---: | ---: |
| **Đầy đủ 20 chiến dịch** | 20 | **20,4479** | **3,3295** |
| **Tạm bỏ C20 (X=40)** | 19 | **14,5526** | **3,9211** |
| **Tạm bỏ C10 (X=11, Y=95)** | 19 | **17,9211** | **3,3718** |

Đơn vị slope là **triệu VND doanh thu theo mỗi triệu VND chi ngân sách**, dưới mô hình tuyến tính tương ứng. Việc bỏ C20 làm slope từ khoảng **3,33** thành **3,92**, thay đổi **xấp xỉ 0,59**; bỏ C10 làm slope tăng khoảng **0,04**.

Như vậy trong mẫu giả định:

- **C10** là điểm **residual rất lớn** nhưng ít làm thay đổi slope.
- **C20** là điểm **leverage cao, influence mạnh** đối với slope.

**Không kết luận** slope bỏ C20 là “slope thật” chỉ vì nó trông ổn định hơn. Nếu doanh nghiệp thường có ngân sách lên tới 40 triệu, C20 có thể chứa thông tin quan trọng về vùng X cao; bỏ nó làm thay đổi **phạm vi X và quần thể dùng để dự báo**. Nếu C20 là chiến dịch có doanh thu ghi nhận sai hoặc thuộc quy trình khác, đó là một vấn đề kiểm soát dữ liệu/mô hình cần xác minh.

### 10.1. Cân nhắc ngoại suy khi X lớn

Trong bộ 19 chiến dịch không có C20, vùng ngân sách chỉ **2–20 triệu VND**. Nếu dùng mô hình chỉ fit 19 chiến dịch để dự báo tại **40 triệu**, đó là **extrapolation** xa ngoài dữ liệu huấn luyện; dự báo có thể rất không chắc dù SE hệ số trông nhỏ.

Kết hợp **sensitivity analysis** với phạm vi ứng dụng dự báo, thay vì so hai slope rồi tuyên bố một slope có sức nhân quả hơn.

## 11. Thực hành Python: dựng OLS và residual diagnostics

Đoạn mã tự tạo **đúng 20 chiến dịch giả định** ở mục 1, không cần tệp ngoài. Các ví dụ dùng **NumPy, pandas, statsmodels** và tùy chọn **Matplotlib** để vẽ. Chạy các khối theo thứ tự trong cùng notebook.

### 11.1. Tạo dữ liệu và kiểm tra hợp đồng

~~~python
import numpy as np
import pandas as pd
import statsmodels.api as sm

spend = list(range(2, 21)) + [40]
revenue = [
    19, 26, 26, 35, 33, 44, 40, 53, 47, 95,
    54, 71, 61, 80, 68, 89, 75, 98, 82, 142
]

df = pd.DataFrame({
    "campaign_id": [f"C{i:02d}" for i in range(1, 21)],
    "spend_million_vnd": spend,
    "revenue_million_vnd": revenue,
})

assert len(df) == 20
assert df.columns.is_unique
assert df["campaign_id"].notna().all()
assert df["campaign_id"].is_unique
assert df[["spend_million_vnd", "revenue_million_vnd"]].notna().all().all()
assert df["spend_million_vnd"].ge(0).all()
assert df["revenue_million_vnd"].ge(0).all()
assert df["spend_million_vnd"].sum() == 249
assert df["revenue_million_vnd"].sum() == 1238

print(df.to_string(index=False))
~~~

**Dữ liệu thật:** kiểm tra chiến dịch lặp do JOIN, trạng thái và ngày chốt doanh thu trước khi dùng OLS. **Không tự điền NaN bằng 0** nếu ngân sách/doanh thu chưa xác minh là bằng 0; số 0 thật khác missing.

### 11.2. Fit OLS có intercept

~~~python
X = sm.add_constant(
    df[["spend_million_vnd"]],
    has_constant="add"
)
y = df["revenue_million_vnd"]
ols = sm.OLS(y, X).fit()

print(ols.summary())
print("Parameters:", ols.params.to_dict())
print("R-squared:", ols.rsquared)

assert list(X.columns) == ["const", "spend_million_vnd"]
assert np.isclose(ols.params["const"], 20.447898024033, atol=1e-7)
assert np.isclose(
    ols.params["spend_million_vnd"], 3.329486102487, atol=1e-7
)

df["fitted"] = ols.fittedvalues.to_numpy()
df["residual"] = ols.resid.to_numpy()

# Đẳng thức normal equations khi có intercept.
assert np.isclose(df["residual"].sum(), 0.0, atol=1e-10)
assert np.isclose(
    (df["spend_million_vnd"] * df["residual"]).sum(),
    0.0, atol=1e-9
)
~~~

**Giải thích output:** summary cung cấp coefficient, standard error, t, p, CI và một số chẩn đoán khác. **Mặc định** những standard errors OLS là theo công thức cổ điển của OLS; nếu nghi ngờ phương sai thay đổi, cần xem covariance **robust** hoặc mô hình phù hợp, không dùng p-value mặc định như kết luận không cần kiểm tra.

### 11.3. Bảng residual đầy đủ

~~~python
residual_table = df[
    ["campaign_id", "spend_million_vnd",
     "revenue_million_vnd", "fitted", "residual"]
].copy()
residual_table["abs_residual"] = residual_table["residual"].abs()

print(
    residual_table.sort_values(
        "abs_residual", ascending=False
    ).head(8).round(3).to_string(index=False)
)

row_c10 = df.loc[df["campaign_id"].eq("C10")].iloc[0]
row_c20 = df.loc[df["campaign_id"].eq("C20")].iloc[0]
assert np.isclose(row_c10["residual"], 37.9278, atol=0.001)
assert np.isclose(row_c20["residual"], -11.6273, atol=0.001)
~~~

C10 sẽ có residual dương lớn, nhưng ta **chưa gọi** đây là điểm influential nhất vì chưa xem leverage và thay đổi hệ số.

### 11.4. Biểu đồ Y theo X và residual theo fitted

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots()
ax.scatter(df["spend_million_vnd"], y)
order = np.argsort(df["spend_million_vnd"].to_numpy())
ax.plot(
    df["spend_million_vnd"].to_numpy()[order],
    df["fitted"].to_numpy()[order]
)
for code in ["C10", "C20"]:
    row = df.loc[df["campaign_id"].eq(code)].iloc[0]
    ax.annotate(
        code,
        (row["spend_million_vnd"], row["revenue_million_vnd"]),
        xytext=(5, 5), textcoords="offset points"
    )
ax.set(
    title="Doanh thu và ngân sách chiến dịch (giả định)",
    xlabel="Ngân sách (triệu VND)",
    ylabel="Doanh thu (triệu VND)"
)
plt.show()

fig, ax = plt.subplots()
ax.scatter(df["fitted"], df["residual"])
ax.axhline(0, linestyle="--")
for code in ["C10", "C20"]:
    row = df.loc[df["campaign_id"].eq(code)].iloc[0]
    ax.annotate(
        code,
        (row["fitted"], row["residual"]),
        xytext=(5, 5), textcoords="offset points"
    )
ax.set(
    title="Residual vs fitted — cần kiểm tra dạng hàm và variance",
    xlabel="Doanh thu dự đoán (triệu VND)",
    ylabel="Residual (triệu VND)"
)
plt.show()
~~~

Để kiểm tra residual theo biến gốc, cũng có thể thay trục ngang bằng **spend_million_vnd**. **Đừng tự nhìn ra một đường cong** nếu chủ yếu là hiệu ứng của một hoặc hai điểm: nên xem đồ thị với điểm được đánh dấu và so sánh chẩn đoán khác.

### 11.5. Q–Q plot và scale–location

~~~python
influence = ols.get_influence()
df["rstudent_internal"] = (
    influence.resid_studentized_internal
)

# Q-Q của residual đã chuẩn hóa: dấu hiệu ở đuôi.
sm.qqplot(df["rstudent_internal"].to_numpy(), line="45")
plt.title("Q-Q plot — studentized residual")
plt.show()

# Scale-location: xu hướng biên độ residual theo fitted.
fig, ax = plt.subplots()
ax.scatter(
    df["fitted"],
    np.sqrt(np.abs(df["rstudent_internal"]))
)
ax.set(
    title="Scale–location",
    xlabel="Doanh thu dự đoán (triệu VND)",
    ylabel="sqrt(|internally studentized residual|)"
)
plt.show()
~~~

Q–Q lệch ở đuôi không tự là chứng minh heteroscedasticity; scale–location không tự là bằng chứng thiếu biến. Mỗi biểu đồ trả lời một câu hỏi khác nhau và cần phối hợp với hiểu biết nguồn.

## 12. Thực hành Python: Breusch–Pagan, White và HC3

### 12.1. Chạy kiểm định heteroscedasticity

~~~python
from statsmodels.stats.diagnostic import (
    het_breuschpagan, het_white
)

# Mô hình chính có intercept + spend.
# het_breuschpagan mặc định robust=True ở API thường dùng
# (Koenker studentized variant); cần ghi rõ biến thể khi báo cáo.
bp_lm, bp_lm_p, bp_f, bp_f_p = het_breuschpagan(
    ols.resid, ols.model.exog, robust=True
)

white_lm, white_lm_p, white_f, white_f_p = het_white(
    ols.resid, ols.model.exog
)

tests = pd.DataFrame([
    {
        "test": "Breusch-Pagan (Koenker robust)",
        "LM": bp_lm, "LM_p": bp_lm_p,
        "F": bp_f, "F_p": bp_f_p,
    },
    {
        "test": "White",
        "LM": white_lm, "LM_p": white_lm_p,
        "F": white_f, "F_p": white_f_p,
    }
])
print(tests)

assert tests[["LM_p", "F_p"]].notna().all().all()
assert tests[["LM_p", "F_p"]].ge(0).all().all()
assert tests[["LM_p", "F_p"]].le(1).all().all()
~~~

**Vì sao không ghi sẵn p-value làm kết luận?** Bài muốn người học đọc đầu ra thực tế từ môi trường chạy và đánh giá nó **cùng biểu đồ, n=20 và ảnh hưởng của C10/C20**. Các kiểm định phụ này có giả định, độ nhạy và cách triển khai cụ thể; chúng không tự xác nhận toàn bộ mô hình chỉ bằng một dấu sao.

### 12.2. Giữ hệ số OLS, thay covariance sang HC3

~~~python
hc3 = ols.get_robustcov_results(
    cov_type="HC3", use_t=True
)

compare_se = pd.DataFrame({
    "term": list(X.columns),
    "coefficient": np.asarray(ols.params),
    "SE_conventional": np.asarray(ols.bse),
    "SE_HC3": np.asarray(hc3.bse),
    "p_conventional": np.asarray(ols.pvalues),
    "p_HC3": np.asarray(hc3.pvalues),
})

print(compare_se.round(5).to_string(index=False))
print("Conventional 95% CI:\n", ols.conf_int())
print("HC3 95% CI:\n", hc3.conf_int())

assert np.allclose(
    np.asarray(ols.params), np.asarray(hc3.params)
)
assert np.all(np.isfinite(np.asarray(hc3.bse)))
~~~

**Hãy so sánh SE và CI, không chỉ p-value.** HC3 không thay đổi intercept/slope đã fit. Trên dữ liệu có leverage cao, kết quả HC3 có thể chênh rõ conventional SE. Nhưng **không có quy luật robust SE luôn lớn hơn conventional SE** trên mọi dữ liệu; cách dữ liệu phân bổ quyết định hướng và độ lớn.

**Thận trọng ở n=20:** ngay cả HC3 vẫn có bất định cỡ mẫu nhỏ; việc dùng **use_t=True** chỉ nêu rõ lựa chọn suy luận t theo giao diện tương ứng, không biến p/CI thành bảo đảm kiểm định đúng mọi trường hợp. Trong dữ liệu thật cần xem thiết kế lấy mẫu và suy luận theo cụm nếu có.

### 12.3. Phân biệt robust variance với mô hình robust regression

| Cụm từ | Điểm thay đổi | Điều không nên kỳ vọng |
| --- | --- | --- |
| **OLS + HC3 standard errors** | Covariance/SE của **cùng hệ số OLS**. | Không làm hệ số dốc bớt bị C20 chi phối. |
| **Robust regression / M-estimation** | Quy tắc ước lượng hệ số, thường giảm ảnh hưởng của một số residual lớn. | Không tự sửa sai mô hình nhân quả hoặc high-leverage bất kỳ. |
| **WLS** | Quy tắc trọng số theo mô hình variance. | Không đảm bảo đúng nếu trọng số đoán sai. |
| **Cluster-robust covariance** | SE được thiết kế cho cấu trúc phụ thuộc trong cụm phù hợp. | Không sửa omitted-variable bias hay thay đổi tham số đích mặc định. |

Không gọi mọi phương pháp có từ “robust” là cùng một thao tác.

## 13. Thực hành Python: leverage và điểm ảnh hưởng

### 13.1. Tính các chẩn đoán bằng statsmodels

~~~python
influence = ols.get_influence()
p = X.shape[1]            # Bao gồm intercept.
n = len(df)

df["leverage"] = influence.hat_matrix_diag
df["rstudent_internal"] = influence.resid_studentized_internal
df["rstudent_external"] = influence.resid_studentized_external
df["cooks_d"] = influence.cooks_distance[0]
df["dffits"] = influence.dffits[0]

# DFBETAS là ma trận n x p; chọn riêng hệ số spend.
slope_idx = list(X.columns).index("spend_million_vnd")
df["dfbetas_slope"] = influence.dfbetas[:, slope_idx]

lev_cutoff = 2 * p / n
cook_cutoff = 4 / n
dffits_cutoff = 2 * np.sqrt(p / n)
dfbetas_cutoff = 2 / np.sqrt(n)

df["flag_high_leverage"] = df["leverage"] > lev_cutoff
df["flag_cooks"] = df["cooks_d"] > cook_cutoff
df["flag_large_studentized"] = (
    df["rstudent_external"].abs() > 3
)

print({
    "n": n, "p": p,
    "leverage_cutoff": lev_cutoff,
    "cook_cutoff": cook_cutoff,
    "dffits_cutoff": dffits_cutoff,
    "dfbetas_cutoff": dfbetas_cutoff
})
print(
    df[[
        "campaign_id", "spend_million_vnd",
        "revenue_million_vnd", "residual", "leverage",
        "rstudent_external", "cooks_d", "dffits",
        "dfbetas_slope"
    ]].sort_values(
        "cooks_d", ascending=False
    ).round(3).head(8).to_string(index=False)
)
~~~

### 13.2. Đối chiếu số học và phân biệt C10/C20

~~~python
c10 = df.loc[df["campaign_id"].eq("C10")].iloc[0]
c20 = df.loc[df["campaign_id"].eq("C20")].iloc[0]

assert n == 20 and p == 2
assert np.isclose(df["leverage"].sum(), p)
assert np.isclose(df["leverage"].mean(), p / n)

assert np.isclose(c10["leverage"], 0.052, atol=0.002)
assert np.isclose(c20["leverage"], 0.604, atol=0.002)
assert np.isclose(c10["cooks_d"], 0.292, atol=0.005)
assert np.isclose(c20["cooks_d"], 1.852, atol=0.005)

assert abs(c10["residual"]) > abs(c20["residual"])
assert c20["leverage"] > c10["leverage"]
assert c20["cooks_d"] > c10["cooks_d"]

print("C10 high residual, low leverage:", c10["residual"],
      c10["leverage"], c10["cooks_d"])
print("C20 high leverage and influence:", c20["residual"],
      c20["leverage"], c20["cooks_d"])
~~~

C10 và C20 là **hai kiểu điểm cần quan tâm khác nhau**. **C10** được tạo để minh họa residual lớn ở X gần trung tâm; **C20** được tạo để minh họa leverage cao và sự thay đổi hệ số khi thiếu điểm ấy.

### 13.3. Biểu đồ leverage và Cook's distance

~~~python
fig, ax = plt.subplots()
ax.scatter(df["leverage"], df["rstudent_external"])
ax.axvline(lev_cutoff, linestyle="--")
ax.axhline(3, linestyle=":")
ax.axhline(-3, linestyle=":")
for code in ["C10", "C20"]:
    row = df.loc[df["campaign_id"].eq(code)].iloc[0]
    ax.annotate(
        code, (row["leverage"], row["rstudent_external"]),
        xytext=(5, 5), textcoords="offset points"
    )
ax.set(
    title="Leverage vs externally studentized residual",
    xlabel="Leverage h_ii",
    ylabel="Externally studentized residual"
)
plt.show()

fig, ax = plt.subplots()
ax.bar(df["campaign_id"], df["cooks_d"])
ax.axhline(cook_cutoff, linestyle="--")
ax.set(
    title="Cook's distance theo campaign_id",
    xlabel="Chiến dịch",
    ylabel="Cook's D"
)
ax.tick_params(axis="x", rotation=90)
plt.show()
~~~

Biểu đồ Cook cho thấy điểm cần **đọc lại nguồn và kiểm tra độ nhạy**, không phải điểm cần xóa tự động. Trong báo cáo thực tế, nên ghi **campaign_id** và lý do nghiệp vụ của từng điểm bị gắn cờ.

### 13.4. Khớp lại mô hình sau khi tạm bỏ điểm

~~~python
def refit_without(df, excluded_ids):
    subset = df.loc[~df["campaign_id"].isin(excluded_ids)]
    X_sub = sm.add_constant(
        subset[["spend_million_vnd"]],
        has_constant="add"
    )
    model = sm.OLS(
        subset["revenue_million_vnd"], X_sub
    ).fit()
    return {
        "n": len(subset),
        "intercept": model.params["const"],
        "slope": model.params["spend_million_vnd"],
    }

scenarios = [
    ("all", []),
    ("without_C20", ["C20"]),
    ("without_C10", ["C10"]),
]
rows = []
for scenario, excluded_ids in scenarios:
    rows.append({
        "scenario": scenario,
        **refit_without(df, excluded_ids)
    })

sensitivity = pd.DataFrame(rows)
print(sensitivity.round(5).to_string(index=False))

assert np.isclose(
    sensitivity.loc[0, "slope"], 3.3294861, atol=1e-6
)
assert np.isclose(
    sensitivity.loc[1, "slope"], 3.9210526, atol=1e-6
)
assert np.isclose(
    sensitivity.loc[2, "slope"], 3.37184, atol=1e-4
)
~~~

**Đây chỉ là độ nhạy kỹ thuật.** Không sử dụng mô hình “without_C20” làm kết quả chính nếu chưa chứng minh C20 là bản ghi lỗi hoặc thực sự nằm ngoài quần thể phải phân tích. Thêm vào đó, không chọn những dòng cần bỏ dựa vào việc chúng giúp p-value đẹp hơn.

## 14. Thực hành R: residual, BP, HC3 và influence

Trong **base R**, hàm **lm** và các công cụ residual/leverage/Cook/DFBETAS đã có sẵn. Nếu môi trường có thêm hai gói **lmtest** và **sandwich**, có thể dùng BP và HC3 từ các gói ấy. Không bắt buộc cài chúng để học chẩn đoán cơ bản.

### 14.1. Dữ liệu và fit cùng ví dụ

~~~r
campaigns <- data.frame(
  campaign_id = sprintf("C%02d", 1:20),
  spend_million_vnd = c(2:20, 40),
  revenue_million_vnd = c(
    19, 26, 26, 35, 33, 44, 40, 53, 47, 95,
    54, 71, 61, 80, 68, 89, 75, 98, 82, 142
  ),
  stringsAsFactors = FALSE
)

stopifnot(nrow(campaigns) == 20L)
stopifnot(!anyDuplicated(campaigns$campaign_id))
stopifnot(!anyNA(campaigns))
stopifnot(sum(campaigns$spend_million_vnd) == 249)
stopifnot(sum(campaigns$revenue_million_vnd) == 1238)

fit <- lm(
  revenue_million_vnd ~ spend_million_vnd,
  data = campaigns
)
print(summary(fit))

stopifnot(isTRUE(all.equal(
  unname(coef(fit)[["(Intercept)"]]),
  20.447898024033,
  tolerance = 1e-7
)))
stopifnot(isTRUE(all.equal(
  unname(coef(fit)[["spend_million_vnd"]]),
  3.329486102487,
  tolerance = 1e-7
)))
~~~

### 14.2. Residual và thống kê ảnh hưởng

~~~r
campaigns$fitted <- fitted(fit)
campaigns$residual <- resid(fit)
campaigns$leverage <- hatvalues(fit)
campaigns$rstudent <- rstudent(fit)
campaigns$cooks_d <- cooks.distance(fit)
campaigns$dfbetas_slope <- (
  dfbetas(fit)[, "spend_million_vnd"]
)

n <- nrow(campaigns)
p <- length(coef(fit))
leverage_limit <- 2 * p / n
cook_limit <- 4 / n

print(c(
  n = n, p = p,
  mean_leverage = mean(campaigns$leverage),
  leverage_limit = leverage_limit,
  cook_limit = cook_limit
))

print(campaigns[
  order(-campaigns$cooks_d),
  c("campaign_id", "spend_million_vnd",
    "revenue_million_vnd", "residual",
    "leverage", "rstudent", "cooks_d",
    "dfbetas_slope")
][1:8, ])

c10 <- campaigns[campaigns$campaign_id == "C10", ]
c20 <- campaigns[campaigns$campaign_id == "C20", ]
stopifnot(abs(c10$residual) > abs(c20$residual))
stopifnot(c20$leverage > 0.6)
stopifnot(c20$cooks_d > 1)
~~~

### 14.3. Biểu đồ diagnostic base R

~~~r
# Các biểu đồ chuẩn của lm:
# 1: residual vs fitted
# 2: normal Q-Q
# 3: scale-location
# 5: residual vs leverage (các đường Cook)
plot(fit, which = 1)
plot(fit, which = 2)
plot(fit, which = 3)
plot(fit, which = 5)
~~~

R gắn nhãn một số điểm tự động trong diagnostic plots, nhưng ngưỡng/nhãn mặc định **không thay** kiểm tra theo campaign_id. C20 có leverage cao, C10 có residual lớn; xem chúng **trong ngữ cảnh nghiệp vụ** trước khi sửa.

### 14.4. BP và HC3 nếu đã có package

~~~r
if (
  requireNamespace("lmtest", quietly = TRUE) &&
  requireNamespace("sandwich", quietly = TRUE)
) {
  # Koenker-style studentized Breusch–Pagan.
  print(lmtest::bptest(fit, studentize = TRUE))

  # Robust covariance HC3; hệ số point estimate giữ nguyên.
  hc3_cov <- sandwich::vcovHC(fit, type = "HC3")
  print(lmtest::coeftest(fit, vcov. = hc3_cov))
} else {
  message(
    "Cần lmtest + sandwich để chạy bptest/coeftest HC3; ",
    "các chẩn đoán base R ở trên vẫn chạy được."
  )
}
~~~

**Lưu ý đối chiếu:** Python **statsmodels** và R **sandwich/lmtest** có thể có khác biệt trong hiệu chỉnh finite-sample, quy tắc p-value hoặc phiên bản API. Khi so sánh, ghi rõ **covariance estimator, thống kê kiểm định, bậc tự do/định luật tham chiếu** và câu hỏi suy luận; không chỉ so hai cột “p”.

### 14.5. Sensitivity analysis bỏ từng điểm

~~~r
fit_no_c20 <- lm(
  revenue_million_vnd ~ spend_million_vnd,
  data = subset(campaigns, campaign_id != "C20")
)
fit_no_c10 <- lm(
  revenue_million_vnd ~ spend_million_vnd,
  data = subset(campaigns, campaign_id != "C10")
)

slopes <- c(
  full = coef(fit)[["spend_million_vnd"]],
  without_C20 = coef(fit_no_c20)[["spend_million_vnd"]],
  without_C10 = coef(fit_no_c10)[["spend_million_vnd"]]
)
print(slopes)

stopifnot(isTRUE(all.equal(
  unname(slopes[["without_C20"]]),
  3.9210526, tolerance = 1e-6
)))
~~~

Giữ kết quả **toàn mẫu** làm mốc và chú thích rằng đây chỉ là **sensitivity**, trừ khi có căn cứ nghiệp vụ để thay đổi tập đối tượng phân tích.

## 15. Trường hợp nhiều biến: leverage và chẩn đoán phức tạp hơn

Mô hình một X giúp thấy trực giác. Trong dự án thực tế, hồi quy có thể có:

\[
Y_i=\beta_0+
\beta_1\operatorname{spend}_i+
\beta_2\operatorname{season}_i+
\beta_3\operatorname{channel}_i+
\varepsilon_i.
\]

Với nhiều biến:

- Leverage phụ thuộc **toàn bộ hàng X_i**, không chỉ spend.
- Một tổ hợp **spend cao + nhóm kênh hiếm + mùa vụ đặc biệt** có thể có leverage cao dù mỗi biến riêng không quá hiếm.
- **p** trong các ngưỡng gồm cả intercept và các hệ số mã hóa biến phân loại, không phải chỉ số lượng tên biến gốc.
- Phương sai thay đổi có thể phụ thuộc một biến hoặc **tổ hợp biến**.
- Tương tác và phi tuyến làm chẩn đoán conditional mean quan trọng hơn.
- **Đa cộng tuyến** có thể khiến hệ số riêng lẻ rất không ổn định ngay khi không có một Cook's D nổi bật.

### 15.1. Đa cộng tuyến khác leverage

**Multicollinearity** là các cột X có liên hệ tuyến tính mạnh với nhau, làm khó tách ảnh hưởng từng hệ số và có thể tạo SE lớn.

**High leverage** là một **hàng quan sát** ở vị trí khác biệt trong không gian X.

Hai vấn đề có thể cùng xuất hiện nhưng **không phải một**. VIF có thể hỗ trợ đánh giá đa cộng tuyến; Cook, leverage và DFBETAS giúp đánh giá điểm ảnh hưởng. Không dùng một chỉ số để kết luận thay chỉ số khác.

### 15.2. Phụ thuộc theo nhóm và mô hình phân cấp

Nếu mỗi chiến dịch thuộc một cửa hàng hoặc một kênh cố định, error có thể tương quan trong từng nhóm. Số dòng nhiều **không đồng nghĩa** có nhiều đơn vị độc lập. Khi đó:

- Xác định đúng đơn vị ngẫu nhiên hóa/lấy mẫu.
- Cân nhắc **cluster-robust SE**, mô hình phân cấp hoặc phân tích theo đơn vị cụm phù hợp.
- Cần **đủ số cụm** để suy luận cluster-robust đáng tin; vài cụm đơn lẻ có thể cần cách làm chuyên biệt.
- Leverage/Cook từ OLS từng dòng có thể không cho biết đầy đủ ảnh hưởng của việc **bỏ cả một cụm**; cân nhắc cluster-level leave-one-out phù hợp.

### 15.3. Độ ổn định trong dự báo theo thời gian

Nếu mục tiêu là dự báo chiến dịch tương lai:

1. Chia train/validation **theo thời gian** khi có thứ tự thật; tránh rò rỉ kết quả tương lai.
2. Kiểm tra residual ngoài mẫu theo ngân sách và ngày.
3. Giám sát drift ở phần phân phối X (ngân sách) và Y (doanh thu).
4. Xem chiến dịch mới có X ngoài vùng học, tức **extrapolation**.
5. Không biến hóa mẫu/loại điểm dựa trên performance trên validation nhiều lần rồi báo đó là đánh giá độc lập.

## 16. Bảng hành động theo phát hiện chẩn đoán

| Phát hiện | Hành động ưu tiên | Điều cần tránh |
| --- | --- | --- |
| Residual vs fitted hình cong | Kiểm tra dạng hàm và biến bị bỏ sót; thử mô hình phi tuyến có căn cứ, đánh giá ngoài mẫu. | Chỉ chuyển HC3 rồi gọi là đã sửa sai dạng hàm. |
| Residual phân tán lớn hơn ở X cao | Xem scale–location, BP/White, so conventional với HC3; cân nhắc WLS nếu có mô hình variance. | Tự chọn trọng số 1/X không có lý do. |
| Q–Q có đuôi nặng | Kiểm tra ngoại lệ và phân phối; phân tích độ nhạy với mô hình phù hợp. | Tự xóa mọi điểm lệch Q–Q. |
| Leverage rất cao | Kiểm tra X, phạm vi áp dụng, ngoại suy và influence. | Gọi high leverage là dữ liệu sai. |
| Cook's D cao | Đọc ID nguồn, đối soát, fit lại bỏ điểm như sensitivity. | Xóa điểm để làm slope/p-value “đẹp”. |
| Studentized residual rất lớn | Kiểm tra Y, đơn vị, sự kiện đặc biệt, lỗi ghi nhận. | Đồng nhất residual lớn với influence lớn. |
| Residual có chu kỳ theo ngày | Xem mùa vụ, phụ thuộc thời gian; cân nhắc mô hình/time-series SE phù hợp. | Cho rằng HC3 giải quyết autocorrelation. |
| Nhiều dòng cùng khách/nhân viên | Chốt grain và thiết kế cụm; dùng SE/mô hình tương ứng. | Coi các dòng là độc lập chỉ vì khác row_id. |
| Kiểm định hetero p ≥ 0,05 | Ghi chưa có đủ bằng chứng bác bỏ H0, xem biểu đồ và n. | Kết luận đã chứng minh phương sai hằng. |
| Dữ liệu chưa hoàn tất cửa sổ đo | Kiểm tra cutoff, missing/censoring và kỳ attribution. | Điền doanh thu chưa biết bằng 0 rồi hồi quy. |

### 16.1. Chuỗi quyết định thực tế

~~~text
XÁC ĐỊNH CÂU HỎI & ĐƠN VỊ
       |
       v
KIỂM TRA GRAIN / KHÓA / CỬA SỔ / ĐƠN VỊ TIỀN
       |
       v
FIT MÔ HÌNH & VẼ RESIDUAL THEO FITTED / X / THỜI GIAN
       |
       +--> CÓ HÌNH CONG? ---> XEM LẠI CONDITIONAL MEAN
       |
       +--> CÓ HÌNH PHỄU? ---> BP/WHITE + HC3/WLS CÓ CĂN CỨ
       |
       +--> CÓ ĐIỂM LẠ? ---> STUDENTIZED RESIDUAL + LEVERAGE
       |                                        |
       |                                        v
       |                              COOK / DFBETAS / ĐỐI SOÁT NGUỒN
       |                                        |
       |                                        v
       |                              SENSITIVITY, KHÔNG TỰ XÓA
       |
       v
KIỂM TRA ĐỘC LẬP / CỤM / MÙA VỤ / NGOẠI SUY
       |
       v
BÁO HỆ SỐ + CI/SE THÍCH HỢP + PHẠM VI + GIỚI HẠN
~~~

## 17. Diễn giải phát hiện cho người ra quyết định

Với bộ ví dụ **20 chiến dịch giả định**, có thể báo ngắn gọn:

> “Mô hình OLS một biến trên 20 chiến dịch cho hệ số ngân sách khoảng **3,3295** triệu VND doanh thu trên một triệu VND chi tiêu, theo mối liên hệ mô tả trong mẫu. Kiểm tra ảnh hưởng cho thấy **C10** có residual dương khoảng **37,93 triệu** nhưng leverage khoảng **0,052**, trong khi **C20** có leverage khoảng **0,604** và Cook's D khoảng **1,852**. Khi tạm bỏ C20 để đánh giá độ nhạy, slope chuyển từ **3,3295** lên khoảng **3,9211**. Cần xác minh C20 thuộc đúng quần thể và xem phân phối residual, kiểm định phương sai thay đổi, SE HC3, các biến bị bỏ sót và thiết kế dữ liệu trước khi dùng hệ số cho dự báo hoặc quyết định ngân sách.”

Thông điệp này **khác** việc nói “C20 sai nên xóa” hoặc “tăng ngân sách 1 triệu chắc chắn sinh 3,33 triệu doanh thu”. Những kết luận đó đòi thêm **kiểm tra nguồn và thiết kế nhân quả** mà mô hình quan sát một biến chưa có.

### 17.1. Một số chỉ số báo cáo nên đi cùng nhau

| Mục | Cần ghi rõ |
| --- | --- |
| **Mẫu** | Số chiến dịch n=20, kỳ đo, điều kiện loại trừ và đơn vị. |
| **Mô hình** | Y doanh thu triệu VND ~ X ngân sách triệu VND, intercept có/không. |
| **Ước lượng** | Hệ số, CI, SE đã dùng là conventional hay HC3/cluster. |
| **Residual** | Biểu đồ/nhận xét dạng hàm, biên độ, Q–Q và phụ thuộc nếu có. |
| **Variance** | BP/White theo biến thể, p-value và giới hạn n nhỏ. |
| **Influence** | campaign_id, leverage, studentized residual, Cook, DFBETAS. |
| **Sensitivity** | Kết quả toàn mẫu và khi tạm bỏ điểm, **có lý do rõ**. |
| **Giới hạn** | Mẫu quan sát, tính đại diện, ngoại suy, biến bị bỏ sót và nhân quả. |

## 18. Bài tập thực hành

Các bài A–D dùng bộ **20 chiến dịch giả định** ở mục 1. Các tình huống ghi là **độc lập** không được cộng dồn vào dữ liệu chính.

### Bài A — Hiểu residual và hồi quy

1. Nêu **grain** của dữ liệu, biến X, biến Y và đơn vị của từng biến.
2. Từ phương trình \(\widehat Y\approx20{,}4479+3{,}3295X\), tính fitted revenue tại X=10 triệu VND.
3. Tính residual của C09 (X=10, Y=47), C10 (X=11, Y=95) và C20 (X=40, Y=142).
4. Vì sao C10 có residual lớn không chứng minh đó là **lỗi dữ liệu**?
5. Nếu OLS có intercept và tổng residual gần bằng 0, có được kết luận mô hình không bỏ sót biến không? Giải thích.

### Bài B — Phương sai thay đổi

1. Viết \(H_0\) của một kiểm định Breusch–Pagan về phương sai error.
2. Nêu hai mẫu hình residual plot gợi ý **hàm trung bình sai** và **variance thay đổi**.
3. Vì sao OLS hệ số có thể vẫn là ước lượng phù hợp trong một số trường hợp heteroscedasticity, nhưng conventional SE lại sai?
4. So sánh **HC3** và **WLS**: phương pháp nào giữ nguyên hệ số OLS, phương pháp nào thay quy tắc fit?
5. Nếu BP p=0,32 trong một tình huống khác, có thể tuyên bố “đã chứng minh phương sai bằng nhau” không?

### Bài C — Leverage và Cook's distance

1. Với \(n=20,p=2\), leverage trung bình bằng bao nhiêu? Tính ngưỡng gợi ý \(2p/n\) và \(4/n\).
2. Dùng \(h_{ii}=1/n+(X_i-\bar X)^2/S_{XX}\) với \(\bar X=12,45\), \(S_{XX}=1368,95\) để tính leverage gần đúng của C10 và C20.
3. Dựa vào bảng Cook, vì sao C20 có influence cao hơn C10 dù |residual| thấp hơn?
4. DFFITS và DFBETAS tập trung vào những thay đổi nào của mô hình?
5. Có nên xóa ngay tất cả chiến dịch có \(D_i>4/n\) không?

### Bài D — Sensitivity và diễn giải kinh doanh

1. So sánh slope toàn mẫu **3,3295** với slope khi tạm bỏ C20 **3,9211**. Chênh lệch bao nhiêu?
2. Khi bỏ C10, slope khoảng **3,3718**. Điều đó nói gì về ảnh hưởng tới slope của C10 so với C20?
3. Một dự báo tại ngân sách **40 triệu VND** từ mô hình chỉ fit các điểm X=2–20 có rủi ro gì?
4. Vì sao không được kết luận ngân sách làm tăng doanh thu **theo quan hệ nhân quả** chỉ từ hồi quy này?
5. Liệt kê năm kiểm tra nghiệp vụ trước khi đề xuất tăng ngân sách dựa trên hệ số.

### Bài E — Chọn đúng cách sửa mô hình (tình huống độc lập)

Xét các tình huống riêng:

1. Residual có hình **U** theo X, BP p nhỏ.
2. Residual phân tán mở rộng theo X, conditional mean có vẻ phù hợp, các dòng độc lập.
3. Một khách tạo 10 phiên; mô hình hồi quy dùng **mọi phiên như độc lập**.
4. Một chiến dịch có X rất lớn và Cook's D cao nhưng kiểm tra nguồn xác nhận số liệu đúng.
5. Mô hình có Y là **có chuyển đổi/không chuyển đổi** ở cấp người dùng.

Mỗi trường hợp, đề xuất **bước chẩn đoán hoặc mô hình phù hợp hơn**, và nêu một việc **không nên làm**.

### Tự đối chiếu

<details>
<summary>Đáp án và gợi ý</summary>

**Bài A:** Grain là **một chiến dịch**, X ngân sách (triệu VND), Y doanh thu (triệu VND). Ở X=10, \(\widehat Y\approx53,7428\), residual C09 \(\approx47-53,7428=-6,7428\). C10 fitted \(\approx57,0722\), residual \(\approx+37,9278\). C20 fitted \(\approx153,6273\), residual \(\approx-11,6273\). C10 có thể là chiến dịch đặc biệt hợp lệ; cần đối soát nguồn, không tự xóa. Tổng residual gần 0 là **tính chất đại số OLS có intercept**, không chứng minh mean đúng dạng hay exogeneity.

**Bài B:** \(H_0\) là **phương sai error điều kiện trên X không đổi** theo mô hình kiểm định. Residual tạo **đường cong/U-shape** gợi ý mean sai dạng; **phễu** gợi ý heteroscedasticity. Khi mean specification/exogeneity/độc lập và các điều kiện khác phù hợp, heteroscedasticity không nhất thiết làm OLS coefficient biased nhưng làm **conventional SE** không đáng tin. **HC3** đổi covariance/SE của cùng OLS; **WLS** đổi trọng số fit theo mô hình variance. Với p=0,32, chỉ kết luận **không đủ bằng chứng bác bỏ H0**, không chứng minh variance hằng.

**Bài C:** Mean leverage \(p/n=2/20=0,10\); ngưỡng \(2p/n=0,20\); Cook \(4/n=0,20\). C10 \(h\approx0,052\); C20 \(h\approx0,604\). C20 có X rất xa trung tâm và \(1-h\) nhỏ, nên dù residual nhỏ hơn vẫn có Cook's D khoảng **1,852** so với **0,292** của C10. **DFFITS** xem thay đổi fitted value tại chính điểm, **DFBETAS** xem thay đổi riêng từng hệ số khi bỏ điểm. Ngưỡng chỉ dùng **gắn cờ**, không là quy tắc xóa.

**Bài D:** Slope đổi khoảng **3,9211 − 3,3295 = +0,5916** khi tạm bỏ C20; khi bỏ C10 chỉ tăng khoảng **3,3718 − 3,3295 = +0,0423**. Điều đó minh họa C20 ảnh hưởng slope mạnh hơn C10 trong ví dụ, không chứng minh C20 sai. Nếu fit chỉ X=2–20 mà dự báo X=40 thì **ngoại suy xa**. Không kết luận nhân quả vì có thể có các yếu tố gây nhiễu, chọn ngân sách theo tiềm năng, mùa vụ hoặc kênh. Các kiểm tra: campaign_id duy nhất, kỳ attribution đã chốt, đơn vị tiền đúng, hoàn tiền/net-gross nhất quán, kênh và loại chiến dịch, khách/người mua trùng, độc lập/cụm, biến bị bỏ sót, điểm leverage và độ ổn định ngoài mẫu.

**Bài E:** (1) Hình U: xem lại **hàm trung bình** (phi tuyến/spline/biến thiếu), không chỉ dùng HC3. (2) Phễu với mean phù hợp: xem variance, BP/White, HC3, cân nhắc WLS với variance model có căn cứ; không chọn trọng số tùy tiện. (3) Nhiều phiên cùng khách: chốt **grain và đơn vị độc lập**, cân nhắc tổng hợp theo khách hoặc cluster-robust/mô hình phân cấp; không coi 10 phiên là 10 người độc lập. (4) Điểm high influence được xác minh đúng: **giữ trong phân tích đúng quần thể**, báo sensitivity/phạm vi ngoại suy, cân nhắc mô hình phù hợp; không xóa để có p đẹp. (5) Y nhị phân: cân nhắc **logistic/binomial GLM** và chẩn đoán tương ứng với likelihood/estimand, không áp mọi quy tắc residual OLS cơ học.

</details>

## Ghi nhớ

- **Residual \(e_i=Y_i-\widehat Y_i\)** cho biết sai lệch **trong mẫu**, không phải error quần thể hay lỗi dữ liệu chắc chắn.
- **Residual plot** giúp phát hiện dấu hiệu **phi tuyến, heteroscedasticity, ngoại lệ và phụ thuộc**; mỗi dấu hiệu cần kiểm tra đúng giả định.
- **Heteroscedasticity** là phương sai error thay đổi theo X. Nó có thể làm **conventional SE, p-value và CI** không đáng tin dù ước lượng hệ số OLS vẫn hợp lệ dưới những điều kiện khác.
- **Breusch–Pagan và White** là kiểm định hỗ trợ; p không có ý nghĩa không chứng minh homoscedasticity.
- **HC3** điều chỉnh covariance/SE của OLS; **không** sửa phương trình mean, dữ liệu lặp, endogeneity hay ảnh hưởng của điểm leverage.
- **Residual lớn ≠ leverage cao ≠ influence lớn.** Leverage xem vị trí X, studentized residual xem độ lạ Y so với fitted, Cook/DFFITS/DFBETAS xem mức thay đổi fit/hệ số.
- **Ngưỡng \(2p/n\), \(4/n\), \(|t_i|>3\)** chỉ là gợi ý gắn cờ; **không dùng để xóa dữ liệu tự động**.
- **Một điểm đúng nhưng có ảnh hưởng lớn vẫn là thông tin quan trọng.** Kiểm tra nguồn, báo độ nhạy và giới hạn ngoại suy trước quyết định.
- Trong **DATA_ANALYTICS**, mọi chẩn đoán phải kết thúc bằng câu hỏi: **“Mô hình nào phù hợp với dữ liệu và quyết định cần đưa ra, trên quần thể và giả định nào?”**

Trước khi tin một hệ số hồi quy, hãy tự hỏi: **“Residual có cấu trúc nào chưa được mô hình hóa, SE có phù hợp với phương sai và sự phụ thuộc thực tế không, và liệu một vài điểm có đang quyết định toàn bộ kết luận không?”**
