# Trình bày độ lớn tác động cùng khoảng bất định

Trong **Data Analytics**, một kết luận “tính năng mới có tác động có ý nghĩa thống kê” thường chưa đủ để ra quyết định. Người phụ trách kinh doanh còn cần biết: **tác động lớn bao nhiêu, đo bằng đơn vị gì, kết quả có thể dao động trong khoảng nào, và khoảng đó có bao phủ những mức lợi ích không đủ bù chi phí không?**

Một thử nghiệm có thể ước lượng tỷ lệ chuyển đổi tăng từ **10% lên 13%**. Đây vừa là **+3 điểm phần trăm** (*percentage points, pp*) vừa là **+30% tương đối** so với nhóm đối chứng; hai cách nói không tương đương. Nếu khoảng tin cậy 95% cho chênh lệch tuyệt đối xấp xỉ **[+0,21; +5,79] điểm phần trăm**, ta có một tín hiệu tăng dương theo phương pháp đã chọn, nhưng vẫn chưa chứng minh mức tăng **tối thiểu 2 điểm phần trăm** cần thiết để hòa vốn.

Bài thuộc chương **Ước lượng và khoảng tin cậy** này hướng dẫn trình bày **ước lượng điểm, độ lớn tác động và khoảng bất định trong cùng một kết luận**, gắn với ngưỡng quyết định thực tế. Các ví dụ dùng Python, NumPy và pandas để đối chiếu tính toán; nội dung cũng áp dụng cho phân khúc, kiểm định giả thuyết, phân tích thử nghiệm và dự báo.

> **Dữ liệu minh họa:** tất cả kết quả A/B, chi phí, biên lợi nhuận và giá trị trung bình trong bài đều **giả định**, không phải số liệu của doanh nghiệp thật. Không cộng dữ liệu giữa các tình huống minh họa độc lập. Các khoảng được tính theo giả định cụ thể và chỉ có ý nghĩa khi những giả định đó phù hợp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **đại lượng mục tiêu (estimand)**, **ước lượng điểm**, **độ lớn tác động**, **sai số chuẩn**, **khoảng tin cậy** và **ngưỡng hiệu quả kinh doanh**.
2. Trình bày thay đổi tỷ lệ bằng **điểm phần trăm**, **% tương đối**, **risk ratio** và lượng chuyển đổi tăng thêm trên cùng mẫu số.
3. Tính khoảng tin cậy xấp xỉ cho **chênh lệch hai tỷ lệ độc lập** và giải thích miền giá trị mà dữ liệu còn tương thích dưới phương pháp đã chọn.
4. Phân biệt “khoảng tin cậy không chứa 0” với “mức tác động đủ lớn để tạo giá trị kinh doanh”.
5. Dùng **khoảng cho chênh lệch trực tiếp**, tránh so hai khoảng tin cậy riêng lẻ để suy kết luận về khác biệt.
6. Trình bày tác động với đơn vị tiền hoặc KPI liên tục, bao gồm ví dụ **khoảng tin cậy kiểu Welch** cho chênh lệch trung bình.
7. Kiểm tra tính hợp lệ khi có **mẫu nhỏ, hiếm sự kiện, phụ thuộc theo người dùng/cụm, dữ liệu thiếu, nhiều phép so sánh và thay đổi định nghĩa KPI**.

## 2. Một kết quả đầy đủ cần những thành phần nào?

Với một thử nghiệm hoặc nghiên cứu so sánh, báo cáo nên trả lời ít nhất năm câu:

| Thành phần | Câu hỏi phải rõ | Ví dụ |
| --- | --- | --- |
| **Đại lượng mục tiêu** | Đo tác động lên ai, trong kỳ nào, ở đơn vị quan sát nào? | Chênh lệch xác suất chuyển đổi trên **người dùng đủ điều kiện**. |
| **Ước lượng điểm** | Dữ liệu hiện có cho chênh lệch là bao nhiêu? | **+3 điểm phần trăm**. |
| **Thang tác động** | Tuyệt đối, tương đối, theo người, theo 1.000 người hay theo tiền? | **+30 chuyển đổi / 1.000 người dùng**; +30% tương đối. |
| **Khoảng bất định** | Nếu lặp quy trình lấy mẫu/đánh giá, ước lượng có thể dao động ra sao? | Khoảng tin cậy xấp xỉ 95%: **[+0,21; +5,79] điểm phần trăm**. |
| **Ngưỡng quyết định** | Mức thay đổi nào đủ bù chi phí hoặc đáp ứng yêu cầu sản phẩm? | Cần ít nhất **+2 điểm phần trăm** để hòa vốn theo giả định. |

**Độ lớn tác động** không đồng nghĩa với **p-value**. P-value kiểm tra mức độ phù hợp của dữ liệu với một giả thuyết không dưới một mô hình kiểm định; nó không có cùng đơn vị với KPI, không đo trực tiếp lợi ích bằng tiền và không phải xác suất giả thuyết đúng. Khoảng tin cậy thể hiện thêm **độ chính xác của ước lượng**, nhưng tự nó cũng chưa thay thế việc phân tích chi phí, rủi ro và tính đại diện.

### 2.1. Chọn đúng estimand trước khi tính

Một số estimand có thể khác nhau ngay trong cùng một chiến dịch:

- **Hiệu ứng trên tỷ lệ chuyển đổi theo người dùng đủ điều kiện**: người có ít nhất một chuyển đổi / tất cả người dùng đủ điều kiện.
- **Hiệu ứng trên số đơn mỗi người dùng**: tổng đơn / tất cả người dùng, có thể lớn hơn 1.
- **Hiệu ứng trên giá trị đơn trung bình (AOV)**: tổng giá trị đơn / số đơn, bỏ qua người không có đơn theo định nghĩa AOV.
- **Hiệu ứng trên doanh thu mỗi người dùng (ARPU)**: tổng doanh thu / tất cả người dùng, kể cả người không mua.

Các đại lượng này có **mẫu số khác nhau**, nên mức tác động và khoảng tin cậy không thể hoán đổi. Không được thay KPI sau khi xem kết quả chỉ vì chỉ số mới có tín hiệu đẹp hơn.

## 3. Tình huống xuyên suốt: thử nghiệm A/B trên người dùng

Giả sử doanh nghiệp thử một thay đổi trong quy trình đặt hàng. Người dùng đủ điều kiện được **phân bổ ngẫu nhiên theo người dùng** vào một trong hai nhóm trong cùng khoảng thời gian. Mỗi người xuất hiện **một lần** trong tập phân tích và được gắn nhãn có/không có ít nhất một chuyển đổi thành công. Giả định không có giao thoa đáng kể giữa hai nhóm, cách ghi nhận ổn định, dữ liệu đã hoàn tất và mỗi người dùng có một quan sát nhị phân độc lập theo mô hình minh họa.

| Nhóm | Người dùng đủ điều kiện | Có chuyển đổi | Không chuyển đổi | Tỷ lệ chuyển đổi |
| --- | ---: | ---: | ---: | ---: |
| **Đối chứng (C)** | **1.000** | **100** | 900 | **10,00%** |
| **Thử nghiệm (T)** | **1.000** | **130** | 870 | **13,00%** |
| **Tổng quan sát** | **2.000** | **230** | 1.770 | **11,50%** |

Đại lượng chính là **chênh lệch xác suất chuyển đổi của T so với C** trên quần thể người dùng đủ điều kiện theo thiết kế thử nghiệm, trong kỳ quan sát đã định:

\[
\Delta=p_T-p_C.
\]

Ta quan sát:

\[
\hat p_C=\frac{100}{1000}=0{,}10,\qquad
\hat p_T=\frac{130}{1000}=0{,}13.
\]

Ký hiệu mũ \(\hat{}\) cho thấy đây là **tỷ lệ ước lượng từ dữ liệu**, không phải xác suất thật đã biết chính xác. Ngay cả khi phân bổ ngẫu nhiên, biến động chọn mẫu và hành vi người dùng vẫn làm ước lượng từ một thử nghiệm khác với tham số mục tiêu.

**Giới hạn nhân quả:** ngẫu nhiên hóa là một cơ sở mạnh để ước lượng tác động nhân quả nếu phân bổ và triển khai hợp lệ, không có nhiễm chéo, tỷ lệ mất dữ liệu không làm sai lệch, và estimand phù hợp. Từ bảng tổng hợp này **chưa thể xác minh toàn bộ những điều kiện đó**.

## 4. Độ lớn tác động: tuyệt đối, tương đối và mức chuyển đổi tăng thêm

### 4.1. Chênh lệch tuyệt đối — risk difference

\[
\widehat{\Delta}
=\hat p_T-\hat p_C
=0{,}13-0{,}10=\boxed{0{,}03}.
\]

Khi diễn đạt trên thang tỷ lệ:

\[
\boxed{+3{,}00\text{ điểm phần trăm}}.
\]

**Ba điểm phần trăm** không phải **ba phần trăm tương đối**. Đây là thay đổi trực tiếp theo xác suất chuyển đổi, rất hữu ích cho mô hình kinh tế của một nhóm người dùng đủ điều kiện.

### 4.2. Mức tăng tương đối — relative uplift

Nếu tỷ lệ đối chứng khác 0:

\[
\text{Relative uplift}
=\frac{\hat p_T-\hat p_C}{\hat p_C}
=\frac{0{,}03}{0{,}10}
=\boxed{30\%}.
\]

Kết luận **“tăng 30% tương đối”** có nghĩa tỷ lệ thử nghiệm **gấp 1,30 lần** tỷ lệ đối chứng, không phải chuyển đổi tăng **30 điểm phần trăm**. Nếu nền đối chứng chỉ 1%, tăng tương đối 30% chỉ là tăng **0,3 điểm phần trăm**; cùng con số uplift tương đối có thể hàm ý lợi ích tuyệt đối rất khác.

### 4.3. Risk ratio và odds ratio không phải cùng một thứ

Risk ratio (*RR*) trong ví dụ:

\[
\widehat{RR}
=\frac{\hat p_T}{\hat p_C}
=\frac{0{,}13}{0{,}10}
=\boxed{1{,}30}.
\]

Odds của chuyển đổi trong T là \(130/870\), còn trong C là \(100/900\). Odds ratio (*OR*) là:

\[
\widehat{OR}
=\frac{130/870}{100/900}
=\frac{130\times900}{870\times100}
\approx\boxed{1{,}345}.
\]

**OR ≈ 1,345 không có nghĩa xác suất chuyển đổi tăng 34,5%.** OR so **odds**, còn RR so **xác suất**. Khi sự kiện phổ biến hoặc tỷ lệ nền thay đổi, hai thước đo có thể khác đáng kể. Nếu dùng hồi quy logistic, cần ghi rõ hệ số/OR; để người ra quyết định hiểu giá trị kinh doanh, thường nên trình bày thêm tác động trên **xác suất tuyệt đối**.

### 4.4. Quy đổi trên cùng quy mô người dùng

Ước lượng **+3 điểm phần trăm** tương ứng:

\[
1000\times0{,}03=\boxed{30\text{ chuyển đổi tăng thêm trên 1.000 người dùng}}.
\]

Nếu dùng số nghịch đảo \(1/0{,}03\approx33{,}33\), có thể nói **khoảng 34 người dùng được trải nghiệm thay đổi** cho **một chuyển đổi tăng thêm kỳ vọng** so với đối chứng, trong điều kiện tác động giữ nguyên. Đây là cách diễn giải tương tự *number needed to treat* trong bối cảnh kinh doanh, **không phải cam kết cứ đủ 34 người sẽ có thêm đúng một chuyển đổi**.

| Cách diễn đạt | Giá trị | Đơn vị và điều kiện |
| --- | ---: | --- |
| Tỷ lệ C | 10% | Chuyển đổi / người dùng đủ điều kiện |
| Tỷ lệ T | 13% | Cùng định nghĩa với C |
| Chênh lệch tuyệt đối | **+3 điểm phần trăm** | T trừ C |
| Uplift tương đối | **+30%** | Chia cho tỷ lệ C = 10% |
| RR | **1,30** | Xác suất T / xác suất C |
| OR | **≈1,345** | Odds T / odds C |
| Tăng thêm theo quy mô chuẩn | **+30 / 1.000 người** | Ước lượng điểm; không phải kết quả chắc chắn của 1.000 người khác |

## 5. Khoảng bất định cho chênh lệch hai tỷ lệ

Độ lớn tác động **+3 điểm phần trăm** chỉ là một **ước lượng điểm**. Để thấy độ chính xác của ước lượng, ta cần một phương pháp định lượng độ bất định do lấy mẫu và ngẫu nhiên của kết quả chuyển đổi.

### 5.1. Sai số chuẩn theo mô hình hai nhóm độc lập

Với hai mẫu tỷ lệ nhị thức độc lập có đủ quan sát, sai số chuẩn ước lượng của **chênh lệch tỷ lệ không gộp** là:

\[
\widehat{SE}(\widehat{\Delta})
=\sqrt{
\frac{\hat p_T(1-\hat p_T)}{n_T}
+
\frac{\hat p_C(1-\hat p_C)}{n_C}
}.
\]

Thay số:

\[
\widehat{SE}=
\sqrt{
\frac{0{,}13(0{,}87)}{1000}
+
\frac{0{,}10(0{,}90)}{1000}
}
=\sqrt{0{,}0002031}
\approx\boxed{0{,}01425}.
\]

Đơn vị của SE là **tỷ lệ**, tương đương khoảng **1,425 điểm phần trăm**. Nó mô tả mức dao động điển hình của **ước lượng chênh lệch giữa các mẫu/thử nghiệm tương ứng**, không phải độ lệch chuẩn của kết quả 0/1 của một người.

### 5.2. Khoảng tin cậy Wald xấp xỉ 95%

Một khoảng xấp xỉ thường gặp là:

\[
\widehat{\Delta}
\pm 1{,}96\,\widehat{SE}(\widehat{\Delta}).
\]

Trong ví dụ:

\[
0{,}03\pm1{,}96(0{,}01425)
\approx0{,}03\pm0{,}02793.
\]

Do đó:

\[
\boxed{
CI_{95\%}(\Delta)
\approx[0{,}0021;\ 0{,}0579]
}
\]

hay khi trình bày cho kinh doanh:

\[
\boxed{
\text{Chênh lệch }+3{,}00\text{ điểm phần trăm},
\quad CI_{95\%}\approx[+0{,}21;\ +5{,}79]\text{ điểm phần trăm}.
}
\]

**Khoảng có độ bất định đáng kể:** dữ liệu còn tương thích với mức tăng rất nhỏ, chỉ khoảng **0,21 điểm phần trăm**, hoặc mức tăng lớn hơn, gần **5,79 điểm phần trăm**, theo cách dựng khoảng và các giả định đã chọn.

### 5.3. Phương pháp CI nào đang được dùng?

Khoảng trên dùng **xấp xỉ chuẩn Wald không gộp** cho chênh lệch hai tỷ lệ. Với **1.000 người mỗi nhóm** và các tỷ lệ 10%–13%, nó là một minh họa hợp lý, nhưng **không phải lựa chọn tối ưu cho mọi bảng nhị phân**.

- Với mẫu nhỏ, sự kiện rất hiếm hoặc tỷ lệ gần 0 hay 1, khoảng Wald có thể có **độ bao phủ kém** hoặc vượt ngoài miền tỷ lệ hợp lý.
- Có thể xem xét khoảng **Newcombe dùng Wilson**, khoảng theo **score**, phương pháp chính xác có điều kiện phù hợp với câu hỏi, hoặc mô hình/SE theo thiết kế thử nghiệm.
- **Không lấy CI của T trừ CI của C** rồi coi đó là CI của chênh lệch; cần tính trực tiếp **đại lượng chênh lệch** với đúng phương sai/covariance.
- Nếu hai phép đo là **cặp ghép** hoặc có **cùng người dùng**, công thức hai nhóm độc lập ở trên có thể sai vì chưa xét tương quan.

Phương pháp CI phải được chọn theo estimand, loại dữ liệu và thiết kế, không thay đổi tùy tiện sau khi nhìn thấy kết quả.

## 6. Diễn giải 95% CI: kết luận được gì và chưa được gì?

Theo suy luận tần suất (*frequentist*), một **quy trình dựng khoảng tin cậy danh nghĩa 95%** được thiết kế để, qua rất nhiều lần lặp việc lấy mẫu và dựng khoảng trong điều kiện mô hình phù hợp, khoảng **xấp xỉ 95% các khoảng sẽ chứa tham số thật**. Sau khi đã quan sát dữ liệu, tham số thật được xem là **cố định**; khoảng cụ thể là kết quả ngẫu nhiên đã nhận được.

Vì vậy:

- **Đúng:** “Ước lượng tăng +3,00 điểm phần trăm; khoảng tin cậy 95% xấp xỉ từ +0,21 đến +5,79 điểm phần trăm.”
- **Đúng:** “Khoảng này không chứa 0, nên theo phép kiểm định hai phía tương ứng và các giả định phù hợp, dữ liệu cho bằng chứng chống lại giả thuyết **không có chênh lệch** ở ngưỡng 5%.”
- **Sai:** “Có 95% xác suất tác động thật nằm trong khoảng đã quan sát” theo nghĩa xác suất hậu nghiệm của tham số trong cách tiếp cận frequentist.
- **Sai:** “95% người dùng sẽ tăng khả năng chuyển đổi từ 0,21 đến 5,79 điểm phần trăm.”
- **Sai:** “Tác động chắc chắn dương” hoặc “vì khoảng không chứa 0, tính năng chắc chắn đem lại lợi nhuận”.
- **Sai:** “Mọi giá trị bên trong khoảng tin cậy có xác suất bằng nhau.”

CI không phải **khoảng dự đoán** cho kết quả của một người dùng hay một tuần tương lai. CI cũng không bao trùm tất cả rủi ro về **chất lượng dữ liệu, thay đổi thị trường, triển khai sản phẩm và sai lệch thiết kế**.

### 6.1. Không có ý nghĩa thống kê ≠ không có tác động

Giả sử một nghiên cứu khác có ước lượng **+0,5 điểm phần trăm** với CI 95% là **[−1,0; +2,0] điểm phần trăm**. Khoảng này chứa 0, nên chưa đủ bằng chứng hai phía theo ngưỡng tương ứng để bác bỏ chênh lệch bằng 0. Nhưng nó cũng chứa mức tăng thực dụng **+2 điểm phần trăm**, nên **không chứng minh tác động bằng 0**.

Muốn kết luận **tương đương về mặt thực dụng**, cần đặt **biên tương đương** từ trước (chẳng hạn [−2; +2] điểm phần trăm) và dùng quy trình kiểm định/khoảng tin cậy tương ứng, thay vì chỉ thấy p-value lớn rồi viết “hai phương án tương đương”.

### 6.2. Hai CI riêng chồng lấn không trả lời trực tiếp câu hỏi chênh lệch

Nếu hiển thị CI riêng cho tỷ lệ T và C, mức **chồng lấn** giữa hai khoảng **không phải** quy tắc kiểm định chênh lệch đáng tin cậy trong mọi trường hợp. Cách đúng là hiển thị **CI của \(p_T-p_C\)**, hoặc CI của tỷ số nếu thước đo mục tiêu là RR.

Điểm chuẩn 0 trên biểu đồ chênh lệch tuyệt đối và điểm chuẩn 1 trên biểu đồ RR/OR đại diện cho **không có khác biệt**. Không dùng mốc 0 cho RR hoặc mốc 1 cho chênh lệch tuyệt đối.

## 7. Khoảng bất định cho tác động tương đối

Khoảng tin cậy của **+3 điểm phần trăm** không được **tự chia cả hai đầu cho 10%** rồi tuyên bố đó là CI đúng cho uplift tương đối, bởi **tỷ lệ đối chứng 10% cũng là một ước lượng có bất định**.

Với các số thành công \(a_T=130\), \(a_C=100\), mẫu số \(n_T=n_C=1000\), một xấp xỉ theo **log risk ratio** là:

\[
\widehat{SE}(\log\widehat{RR})
=\sqrt{
\frac{1}{a_T}-\frac{1}{n_T}
+
\frac{1}{a_C}-\frac{1}{n_C}
}.
\]

Thay số:

\[
\sqrt{
\frac1{130}-\frac1{1000}
+
\frac1{100}-\frac1{1000}
}
\approx\boxed{0{,}1253}.
\]

Với \(\log(1{,}30)\approx0{,}2624\), khoảng trên thang log:

\[
0{,}2624\pm1{,}96(0{,}1253).
\]

Lấy hàm mũ hai đầu:

\[
\boxed{CI_{95\%}(RR)\approx[1{,}02;\ 1{,}66]}.
\]

Tức uplift tương đối ước lượng **+30%**, với CI xấp xỉ từ **+2% đến +66% tương đối** (sau làm tròn). Đây là khoảng **được tính trên thang RR**, không phải phép chuyển đơn vị trực tiếp từ CI của risk difference.

**Điều kiện:** công thức cần số sự kiện dương ở cả hai nhóm và dữ liệu độc lập phù hợp. Với nhóm có **0 chuyển đổi**, log RR và sai số chuẩn dạng này không dùng nguyên xi được. Khi đó cần phương pháp khoảng phù hợp với số đếm hiếm/ô bằng 0, và mô tả đúng hạn chế của dữ liệu.

### 7.1. Chọn thước đo nào cho người ra quyết định?

| Câu hỏi | Thước đo nên ưu tiên | Vì sao |
| --- | --- | --- |
| Thêm bao nhiêu chuyển đổi trên 1.000 người? | **Chênh lệch tuyệt đối + CI** | Liên hệ trực tiếp với quy mô và chi phí. |
| Tăng bao nhiêu so với mức chuyển đổi hiện tại? | **Uplift tương đối / RR + CI** | Dễ đối chiếu với baseline, nhưng phụ thuộc mức nền. |
| Mô hình logistic báo hệ số nào? | **OR và CI**, kèm xác suất dự báo | OR không phải RR khi tỷ lệ chuyển đổi không nhỏ. |
| Có bù chi phí triển khai không? | **Lợi ích tuyệt đối + CI, chi phí và ngưỡng hòa vốn** | Không đủ nếu chỉ có p-value. |

Không nên lựa chọn thước đo chỉ vì con số trông lớn hơn: **+30% tương đối** dễ gây chú ý hơn **+3 điểm phần trăm**, nhưng cả hai cùng mô tả một bộ kết quả và cần được báo trên đúng đơn vị.

## 8. Đặt khoảng tác động cạnh ngưỡng kinh doanh

Giả sử (chỉ trong tình huống này):

- Một chuyển đổi tăng thêm mang lại **50.000 VND** đóng góp biên sau chi phí biến đổi.
- Triển khai thay đổi tiêu tốn **1.000 VND trên mỗi người dùng được áp dụng**.
- Không có tác động chéo lên hoàn tiền, giữ chân, giỏ hàng, các kênh hoặc chi phí khác — một giả định **rất mạnh** chỉ để minh họa.

Nếu triển khai cho **1.000 người**, chi phí cố định theo quy mô này là:

\[
1000\times1.000=\boxed{1.000.000\text{ VND}}.
\]

Muốn hòa vốn cần:

\[
\frac{1.000.000}{50.000}=\boxed{20\text{ chuyển đổi tăng thêm}},
\]

hay ít nhất **+2 điểm phần trăm** trên 1.000 người.

### 8.1. Quy đổi ước lượng và hai đầu CI sang tiền

| Kịch bản theo ước lượng A/B | Chênh lệch chuyển đổi | Chuyển đổi tăng thêm / 1.000 người | Đóng góp biên trước chi phí triển khai | Lợi ích ròng sau chi phí 1 triệu VND |
| --- | ---: | ---: | ---: | ---: |
| **Đầu dưới CI 95%** | ≈+0,21 điểm % | ≈2,1 | ≈0,10 triệu VND | **≈−0,90 triệu VND** |
| **Ước lượng điểm** | **+3,00 điểm %** | **30,0** | **1,50 triệu VND** | **+0,50 triệu VND** |
| **Đầu trên CI 95%** | ≈+5,79 điểm % | ≈57,9 | ≈2,90 triệu VND | **≈+1,90 triệu VND** |

Các mức **2,1** hoặc **57,9** là **kỳ vọng số chuyển đổi tăng thêm** khi nhân tỷ lệ với 1.000 người, không phải số đếm nguyên quan sát được trong một lần triển khai.

**Kết luận đúng:** điểm ước lượng gợi ý lợi ích ròng **+0,50 triệu VND trên 1.000 người** theo giả định, nhưng **khoảng bất định của tác động chuyển đổi vượt qua ngưỡng hòa vốn +2 điểm phần trăm**. Dữ liệu hiện tại chưa đủ để khẳng định, ở mức 95% theo phương pháp này, lợi ích ròng **luôn dương** theo giả định đã nêu.

**Không hiểu sai khoảng ròng:** hai đầu bảng được tính từ CI của chênh lệch chuyển đổi trong khi coi **50.000 VND/conversion** và **chi phí 1.000 VND/người** là những hằng số biết chắc. Nếu giá trị biên và chi phí cũng bất định, phải **mô hình hóa thêm bất định đó**; bảng không phải CI đầy đủ cho lợi nhuận thật.

### 8.2. Quy tắc hành động cần tách khỏi kiểm định

Một khung quyết định có thể phân biệt:

1. **Tác động khả dĩ dương hay âm?** Đánh giá CI của chênh lệch so với **0**.
2. **Có chứng cứ đủ mạnh rằng tác động vượt ngưỡng hữu ích?** Đánh giá CI so với **+2 điểm phần trăm** hoặc thực hiện kiểm định theo ngưỡng đã đặt trước.
3. **Chi phí thử thêm và rủi ro triển khai là gì?** Có thể tiếp tục thử nghiệm, triển khai giới hạn, hoặc không triển khai tùy chi phí sai lầm và giá trị thông tin bổ sung.

Không mặc định “CI không chứa 0 → triển khai ngay”, cũng không mặc định “CI cắt ngưỡng hòa vốn → bắt buộc dừng”. Thống kê cung cấp **bằng chứng**; quyết định còn phụ thuộc rủi ro, chi phí, tác động phụ và mục tiêu kinh doanh.

## 9. Với KPI liên tục: trình bày chênh lệch trung bình và CI

Trong một **tình huống độc lập** với ví dụ chuyển đổi (không cộng chung dữ liệu), giả sử một thử nghiệm khác theo dõi **giá trị chi tiêu mỗi người dùng trong kỳ**, đơn vị **nghìn VND/người**:

| Nhóm | Số người | Trung bình (nghìn VND/người) | SD mẫu (nghìn VND/người) |
| --- | ---: | ---: | ---: |
| Đối chứng (C) | 100 | 100 | 50 |
| Thử nghiệm (T) | 100 | 120 | 60 |

Ước lượng chênh lệch trung bình:

\[
\widehat{\Delta}_{\mathrm{mean}}
=\bar x_T-\bar x_C
=120-100=\boxed{+20\text{ nghìn VND/người}}.
\]

Nếu hai nhóm **độc lập**, dùng SE cho chênh lệch trung bình không giả định phương sai bằng nhau:

\[
\widehat{SE}(\widehat{\Delta}_{\mathrm{mean}})
=\sqrt{\frac{s_T^2}{n_T}+\frac{s_C^2}{n_C}}
=\sqrt{\frac{60^2}{100}+\frac{50^2}{100}}
=\sqrt{61}
\approx\boxed{7{,}81\text{ nghìn VND/người}}.
\]

Khoảng tin cậy kiểu **Welch** dùng giá trị tới hạn \(t_{0{,}975,\nu}\), với số bậc tự do xấp xỉ:

\[
\nu=
\frac{(s_T^2/n_T+s_C^2/n_C)^2}
{(s_T^2/n_T)^2/(n_T-1)+(s_C^2/n_C)^2/(n_C-1)}
\approx191{,}76.
\]

Với \(t_{0{,}975,191{,}76}\approx1{,}972\), khoảng 95%:

\[
20\pm1{,}972\sqrt{61}
\approx\boxed{[+4{,}6;\ +35{,}4]\text{ nghìn VND/người}}.
\]

**Cách báo cáo:** “Chênh lệch chi tiêu trung bình ước lượng **+20 nghìn VND/người** (CI 95% theo Welch khoảng **+4,6 đến +35,4 nghìn VND/người**).” Không chỉ nói “nhóm T cao hơn 20%” và bỏ qua bất định.

### 9.1. Đơn vị thực tế và độ lệch phải

Mức tăng **+20 nghìn VND/người** tương ứng **+20% tương đối** so với trung bình đối chứng 100 nghìn VND. Tuy nhiên, đây **không phải CI cho % tương đối**; muốn CI của tỷ số hai trung bình cần phương pháp riêng có xét bất định của mẫu số.

Chi tiêu thường có **nhiều số 0 và đuôi phải dài**. Với dữ liệu cực lệch, phụ thuộc hoặc nhóm nhỏ, khoảng Welch dựa trên xấp xỉ cho trung bình có thể kém; cân nhắc kiểm tra ngoại lệ nghiệp vụ, bootstrap **theo đúng đơn vị ngẫu nhiên hóa**, khoảng dựa trên thiết kế hoặc mô hình phù hợp. Không thay một KPI về trung bình bằng KPI về trung vị sau khi nhìn dữ liệu mà không nêu thay đổi estimand.

### 9.2. Chênh lệch chuẩn hóa không thay thế đơn vị kinh doanh

Khi cần so mức tác động giữa nhiều thang đo, có thể dùng **standardized mean difference** như Cohen's \(d\). Nhưng điểm chuẩn hóa phụ thuộc SD và không có đơn vị nghìn VND, nên khó liên hệ trực tiếp với doanh thu hoặc chi phí. Trong báo cáo kinh doanh, ưu tiên đưa ra **chênh lệch theo đơn vị gốc + CI**; tác động chuẩn hóa chỉ là thước đo bổ sung khi phù hợp.

## 10. Đúng SE đòi hỏi đúng đơn vị phân tích

Một khoảng tin cậy có thể rất hẹp và vẫn **không đáng tin** nếu giả định về đơn vị quan sát sai. Hãy xem:

| Tình huống | Đơn vị hợp lý cần xét | Rủi ro nếu dùng công thức độc lập đơn giản |
| --- | --- | --- |
| A/B ngẫu nhiên theo **người dùng**, mỗi người có nhiều phiên | Người dùng hoặc mô hình có cụm người | Đếm nhiều phiên như nhiều người độc lập, SE quá nhỏ. |
| Cùng người **trước và sau** | Cặp người dùng / sai khác theo người | Bỏ tương quan trong cặp, dùng sai phương sai chênh lệch. |
| Ngẫu nhiên theo **cửa hàng** | Cụm cửa hàng | Hàng nghìn giao dịch không tương đương hàng nghìn cụm độc lập. |
| Chuỗi KPI theo ngày | Đơn vị thời gian có tự tương quan | Bỏ phụ thuộc mùa vụ/tự tương quan, CI quá tự tin. |
| Mẫu khảo sát có trọng số | Thiết kế mẫu: tầng, cụm và trọng số | Dùng \(s/\sqrt n\) thuần túy không phản ánh thiết kế. |
| Chỉ có người dùng còn hoạt động mới được đo | Quần thể bị chọn sau can thiệp | Mất dữ liệu không ngẫu nhiên, estimand bị đổi. |

Trong ví dụ A/B xuyên suốt, mỗi dòng được hiểu là **một người dùng duy nhất** với kết quả có/không chuyển đổi. Đó là lý do mô hình hai tỷ lệ độc lập được chọn. Nếu thay dữ liệu đầu vào thành **hàng triệu session của cùng 2.000 người**, không được chỉ thay n=2.000 bằng n=session để CI tự thu hẹp.

### 10.1. Trường hợp đo cặp trước–sau

Nếu đo cùng người trước và sau, đại lượng thường cần là trung bình của **sai khác theo người**:

\[
D_i=Y_{i,\mathrm{sau}}-Y_{i,\mathrm{trước}},
\qquad
\bar D=\frac1n\sum_i D_i,
\qquad
SE(\bar D)=\frac{s_D}{\sqrt n}.
\]

Phương sai của sai khác phụ thuộc vào tương quan giữa trước và sau, nên công thức SE của hai **nhóm độc lập** không thể thay thế tự động. Trong nghiên cứu quan sát trước–sau, **mùa vụ và xu hướng ngoại lai** còn là nguy cơ khác với sai số lấy mẫu.

### 10.2. Dữ liệu thiếu hoặc sai định nghĩa không thể được chữa bằng CI

Nếu nhóm thử nghiệm có lỗi ghi nhận chuyển đổi hoặc mất dữ liệu người dùng khác với nhóm đối chứng, 13% và 10% có thể **không cùng cách đo**. CI hẹp quanh chênh lệch sai không khiến kết luận đúng hơn. Cần kiểm tra tỷ lệ phân bổ, tỷ lệ thiếu, thời điểm chốt, chính sách loại mẫu, đơn vị người dùng và quy tắc attribution trước khi dựng khoảng.

## 11. Phân khúc, nhiều phép kiểm định và lựa chọn sau khi xem dữ liệu

Thử nghiệm ban đầu có một chỉ số chính, nhưng nhà phân tích thường muốn xem thêm tác động theo thiết bị, kênh, khu vực, khách mới/cũ hoặc các mức chi tiêu. Mỗi phân khúc làm **cỡ mẫu nhỏ hơn**, thường khiến khoảng rộng hơn. Nếu chia đủ nhiều nhóm, vài khoảng có thể không chứa 0 **chỉ do ngẫu nhiên**.

### 11.1. Trình bày phân khúc mà không hứa quá mức

Khi báo cáo tác động theo nhóm:

- Nêu **n của C và T**, số thành công, **ước lượng chênh lệch và CI** của từng phân khúc.
- Ghi **phân khúc được xác định trước** hay tìm ra sau khi xem kết quả.
- Nếu muốn kết luận tác động **khác nhau giữa hai phân khúc**, phải ước lượng/kiểm định **tương tác hoặc chênh lệch giữa các tác động**, không chỉ so “nhóm A có ý nghĩa, nhóm B không có ý nghĩa”.
- Với phân khúc hiếm, không công bố bảng quá chi tiết nếu **không đáp ứng chính sách bảo vệ dữ liệu**; độ tin cậy thống kê và an toàn công bố là hai vấn đề riêng.

### 11.2. Nhiều chỉ số cũng là nhiều cơ hội chọn kết quả thuận lợi

Nếu kiểm tra 20 chỉ số hoặc 20 phân khúc rồi chỉ đưa ra kết quả có p-value nhỏ, báo cáo có thể **phóng đại bằng chứng**. Cần chốt KPI chính, cửa sổ quan sát, estimand và kế hoạch phân tích trước; với phân tích khám phá, gắn nhãn **exploratory** và xem xét phương pháp kiểm soát đa kiểm định hoặc xác minh lại trên dữ liệu độc lập.

**Đừng dùng cùng dữ liệu để vừa chọn mô hình/phân khúc có hiệu ứng lớn nhất, vừa báo CI 95% thông thường như thể lựa chọn đó đã được xác định trước.** Điều kiện lựa chọn làm độ bao phủ thực tế có thể khác mức danh nghĩa.

## 12. Độ rộng khoảng phản ánh cỡ mẫu và mức tin cậy

Với cùng tỷ lệ quan sát và hai nhóm độc lập có kích thước tương đương, SE của chênh lệch tỷ lệ thường giảm **xấp xỉ theo \(1/\sqrt n\)** khi cỡ mẫu mỗi nhóm tăng, miễn mô hình và tỷ lệ tương ứng không thay đổi mạnh.

Nếu muốn khoảng hẹp **một nửa**, thường phải có **khoảng bốn lần số người dùng độc lập**, không phải gấp đôi. Tuy nhiên, **n nhiều hơn không sửa được thiên lệch chọn mẫu, lỗi đo hay nhiễm chéo nhóm**.

Với chính SE minh họa \(\widehat{SE}\approx0{,}01425\), nếu chỉ thay mức tin cậy mà giữ nguyên dữ liệu:

| Mức tin cậy danh nghĩa | Hệ số chuẩn gần đúng | CI cho chênh lệch (điểm phần trăm) |
| --- | ---: | --- |
| **90%** | 1,645 | **[+0,66; +5,34]** |
| **95%** | 1,960 | **[+0,21; +5,79]** |
| **99%** | 2,576 | **[−0,67; +6,67]** |

**Mức tin cậy cao hơn → khoảng rộng hơn**, nếu giữ nguyên dữ liệu và phương pháp. Khoảng 99% ở bảng này **chứa 0**. Đó không phải nghịch lý: mức bằng chứng cần để loại bỏ 0 ở mức tin cậy 99% khắt khe hơn mức 95%.

### 12.1. Độ chính xác khác với power

Hai câu hỏi thường bị nhầm:

- **Độ rộng CI:** “Ước lượng của tôi chính xác đến đâu trên thang KPI?”
- **Power (lực kiểm định):** “Nếu hiệu ứng thật bằng một mức giả định, khả năng phép kiểm định phát hiện nó là bao nhiêu?”

Cỡ mẫu dùng để đạt **CI hẹp đủ mức** và cỡ mẫu dùng để đạt **power** mong muốn có thể khác. Kế hoạch trước thử nghiệm nên nêu **mức tác động quan trọng tối thiểu (MDE), baseline, alpha, power, đơn vị ngẫu nhiên hóa, tổn thất mẫu và chi phí**, chứ không chỉ chọn n theo một quy tắc cố định.

## 13. Thực hành Python: tính toán có kiểm tra

Đoạn mã sau dùng **NumPy và pandas** để tính đúng dữ kiện A/B ở mục 3, tránh nhầm **phần trăm tương đối** và **điểm phần trăm**. Phần khoảng Welch ở mục 9 cần thêm SciPy để lấy quantile của phân phối t. Các đoạn mã tự chứa dữ liệu giả định, không kết nối hệ thống ngoài.

### 13.1. Hiệu ứng tỷ lệ và khoảng 95%

~~~python
import numpy as np
import pandas as pd

ab = pd.DataFrame({
    "group": ["control", "treatment"],
    "users": [1000, 1000],
    "conversions": [100, 130],
})

assert ab["group"].is_unique
assert (ab["users"] > 0).all()
assert (ab["conversions"] >= 0).all()
assert (ab["conversions"] <= ab["users"]).all()

ab["rate"] = ab["conversions"] / ab["users"]
ab = ab.set_index("group")

p_c = float(ab.loc["control", "rate"])
p_t = float(ab.loc["treatment", "rate"])
n_c = int(ab.loc["control", "users"])
n_t = int(ab.loc["treatment", "users"])
a_c = int(ab.loc["control", "conversions"])
a_t = int(ab.loc["treatment", "conversions"])

diff = p_t - p_c
rr = p_t / p_c
relative_uplift = rr - 1
se_diff = np.sqrt(
    p_t * (1 - p_t) / n_t
    + p_c * (1 - p_c) / n_c
)
z_95 = 1.96
ci_diff = (
    diff - z_95 * se_diff,
    diff + z_95 * se_diff,
)

assert np.isclose(p_c, 0.10)
assert np.isclose(p_t, 0.13)
assert np.isclose(diff, 0.03)
assert np.isclose(rr, 1.30)
assert np.isclose(relative_uplift, 0.30)
assert np.isclose(se_diff, np.sqrt(0.0002031))
assert np.isclose(ci_diff[0], 0.0021, atol=0.0001)
assert np.isclose(ci_diff[1], 0.0579, atol=0.0001)

print(f"Risk difference: {diff * 100:+.2f} diem %")
print(
    "CI 95%:", tuple(round(x * 100, 2) for x in ci_diff),
    "diem %",
)
print(f"Relative uplift: {relative_uplift * 100:+.1f}%")
~~~

### 13.2. Khoảng theo RR và quy đổi về ngưỡng kinh doanh

~~~python
assert a_t > 0 and a_c > 0
se_log_rr = np.sqrt(
    1 / a_t - 1 / n_t
    + 1 / a_c - 1 / n_c
)
ci_rr = np.exp([
    np.log(rr) - z_95 * se_log_rr,
    np.log(rr) + z_95 * se_log_rr,
])

assert np.isclose(se_log_rr, 0.1253, atol=0.0001)
np.testing.assert_allclose(ci_rr, [1.02, 1.66], atol=0.01)

users_to_rollout = 1000
margin_per_conversion_vnd = 50_000
rollout_cost_per_user_vnd = 1_000

break_even_diff = (
    rollout_cost_per_user_vnd / margin_per_conversion_vnd
)
point_extra = diff * users_to_rollout
ci_extra = np.array(ci_diff) * users_to_rollout

def net_value_vnd(extra_conversions):
    return (
        extra_conversions * margin_per_conversion_vnd
        - users_to_rollout * rollout_cost_per_user_vnd
    )

assert np.isclose(break_even_diff, 0.02)
assert np.isclose(point_extra, 30)
assert np.isclose(net_value_vnd(point_extra), 500_000)

print("CI risk ratio:", np.round(ci_rr, 3))
print("Nhat ky vong them:", np.round(ci_extra, 1))
print(
    "Net value kieu minh hoa / trieu VND:",
    np.round(net_value_vnd(ci_extra) / 1_000_000, 2),
)
~~~

Ở đây `ci_extra` là việc **đổi tuyến tính CI của risk difference** sang mức tăng thêm kỳ vọng trên quy mô 1.000 người. Hàm `net_value_vnd()` cũng là phép đổi tuyến tính với **chi phí và biên lợi nhuận cố định**; nó không mô hình hóa biến động về giá trị chuyển đổi hay tác động dài hạn.

### 13.3. Chênh lệch trung bình bằng Welch

~~~python
import numpy as np
from scipy.stats import t

# Tình huống độc lập về chi tiêu, đơn vị nghìn VND/người.
n_c, mean_c, sd_c = 100, 100.0, 50.0
n_t, mean_t, sd_t = 100, 120.0, 60.0

mean_diff = mean_t - mean_c
v_c = sd_c**2 / n_c
v_t = sd_t**2 / n_t
se_mean_diff = np.sqrt(v_c + v_t)

welch_df = (v_c + v_t)**2 / (
    v_c**2 / (n_c - 1) + v_t**2 / (n_t - 1)
)
critical_t = t.ppf(0.975, welch_df)
ci_mean_diff = (
    mean_diff - critical_t * se_mean_diff,
    mean_diff + critical_t * se_mean_diff,
)

assert np.isclose(mean_diff, 20)
assert np.isclose(se_mean_diff, np.sqrt(61))
assert 191 < welch_df < 193
np.testing.assert_allclose(
    ci_mean_diff, [4.6, 35.4], atol=0.15
)
print("Mean difference (nghin VND):", mean_diff)
print("CI 95% Welch:", tuple(round(x, 1) for x in ci_mean_diff))
~~~

Đừng dùng CI của chênh lệch **trung bình tiền** để kết luận CI của **tỷ lệ chuyển đổi**: hai tình huống có thước đo, quần thể và giả định khác nhau.

## 14. Trực quan hóa tác động cùng bất định

Một biểu đồ **effect plot** nên có:

- **Điểm** tại ước lượng tác động.
- **Đoạn ngang** từ cận dưới đến cận trên CI.
- **Đường mốc không tác động** (0 cho chênh lệch, 1 cho RR/OR).
- **Đường ngưỡng kinh doanh** nếu đã xác định trước.
- **Tên KPI, đơn vị, thời gian, quần thể và phương pháp CI**.

Với kết quả A/B chính, đây là cách tạo biểu đồ **chênh lệch điểm phần trăm** từ các biến ở mục 13.1:

~~~python
import matplotlib.pyplot as plt

point_pp = 100 * diff
lower_pp, upper_pp = 100 * ci_diff[0], 100 * ci_diff[1]

fig, ax = plt.subplots(figsize=(8, 2.8))
ax.errorbar(
    [point_pp], [0],
    xerr=[[point_pp - lower_pp], [upper_pp - point_pp]],
    fmt="o", capsize=5,
)
ax.axvline(0, linestyle="--", label="Khong co chenh lech")
ax.axvline(2, linestyle=":", label="Nguong hoa von: +2 diem %")
ax.set_yticks([])
ax.set_xlabel("Chenh lech ty le chuyen doi T - C (diem phan tram)")
ax.set_title("Uoc luong +3 diem %, CI 95% xap xi")
ax.legend()
plt.tight_layout()
plt.show()
~~~

**Không nên trình bày** hai cột tỷ lệ 10% và 13% thật lớn rồi để khoảng tin cậy rất nhỏ hoặc không có. Một hình có đường 0 và đường +2 điểm phần trăm cho thấy ngay **dữ liệu ủng hộ chênh lệch dương theo mô hình**, nhưng **chưa chắc đủ bù chi phí** theo ngưỡng đã định.

Nếu vẽ nhiều phân khúc, nên đặt **cùng một trục tỷ lệ**, kèm base từng phân khúc và lưu ý điều chỉnh nhiều phép kiểm định. Nếu vẽ RR, dùng **mốc 1** và có thể dùng **trục log** để trình bày tỷ số đối xứng về ý nghĩa; không trộn RR và chênh lệch điểm phần trăm trên một trục mà không phân biệt.

## 15. Quy trình kiểm tra trước khi công bố kết quả

| Bước | Câu kiểm tra | Lý do |
| --- | --- | --- |
| **1. Estimand** | Ai được tính vào mẫu số? KPI đo chuyển đổi/người, chuyển đổi/phiên hay đơn/người? | Không thể diễn giải đúng tác động nếu mẫu số mơ hồ. |
| **2. Thiết kế** | A/B thực sự ngẫu nhiên theo người, cửa hàng hay kênh? Có giao thoa không? | Quyết định SE và khả năng suy nhân quả. |
| **3. Dữ liệu** | Khóa duy nhất, không thiếu nhóm, số chuyển đổi hợp lệ, dữ liệu đã chốt chưa? | CI không sửa lỗi đếm hoặc thiếu dữ liệu. |
| **4. Ước lượng** | Đã báo số thực của mỗi nhóm và chênh lệch T−C chưa? | Cho phép kiểm tra lại phép tính. |
| **5. Đơn vị** | Phân biệt **điểm phần trăm** và **% tương đối** chưa? | Tránh phóng đại hoặc hạ thấp tác động. |
| **6. Khoảng** | CI tính trực tiếp cho estimand, nêu mức tin cậy và phương pháp chưa? | Thể hiện đúng bất định và giả định. |
| **7. Nhiều phép thử** | KPI/phân khúc có được chọn từ trước hay sau khi xem số liệu? | Tránh báo tín hiệu tình cờ như kết luận xác nhận. |
| **8. Hiệu quả thực dụng** | Ngưỡng hòa vốn, chi phí, tác động phụ đã nêu? | “Khác 0” không đồng nghĩa “đáng triển khai”. |
| **9. Độ đại diện** | Tác động có thể áp lên người dùng/kỳ tương lai nào? | Quy đổi quy mô cần giả định ngoài mẫu. |
| **10. Cách diễn đạt** | Có nêu ước lượng, CI, base, đơn vị, giới hạn và hành động tiếp? | Giúp người ra quyết định hiểu phạm vi bằng chứng. |

### 15.1. Mẫu báo cáo đầy đủ

> Trong thử nghiệm A/B giả định với **1.000 người dùng đủ điều kiện mỗi nhóm**, tỷ lệ chuyển đổi tăng từ **100/1.000 = 10,0%** ở đối chứng lên **130/1.000 = 13,0%** ở thử nghiệm. Chênh lệch ước lượng **+3,00 điểm phần trăm** (**+30% tương đối**), với **CI 95% xấp xỉ Wald [ +0,21; +5,79 ] điểm phần trăm**; điều này tương ứng khoảng **+30 chuyển đổi kỳ vọng trên 1.000 người** ở ước lượng điểm. Nếu ngưỡng hòa vốn là **+2 điểm phần trăm**, khoảng vẫn chứa những giá trị nhỏ hơn ngưỡng, nên **chưa thể kết luận chắc chắn tác động vượt mức cần thiết để hòa vốn**. Trước khi triển khai rộng, cần xác minh chất lượng phân bổ/ghi nhận, giá trị biên trên chuyển đổi, chi phí và tác động lên các chỉ số bảo vệ.

Đoạn mẫu cố ý **không nói** “tính năng giúp tăng trưởng chắc chắn 30%” hoặc “đã chứng minh đem lại lợi nhuận”, vì độ bất định thống kê và các giả định kinh tế vẫn phải được làm rõ.

## 16. Những sai lầm thường gặp

1. **Chỉ báo p-value:** không cho biết số chuyển đổi hoặc tiền tăng được bao nhiêu; thiếu độ chính xác và ngưỡng quyết định.
2. **Viết “tăng 3%” thay vì “+3 điểm phần trăm”:** từ 10% lên 13% là +3 điểm phần trăm, nhưng +30% tương đối.
3. **Đọc CI là xác suất 95% của tham số sau khi thấy mẫu:** không đúng cách diễn giải frequentist.
4. **Khoảng không chứa 0 ⇒ lợi nhuận chắc chắn dương:** bỏ qua ngưỡng +2 điểm phần trăm và bất định chi phí.
5. **Khoảng chứa 0 ⇒ không có tác động:** sai; chỉ thể hiện bằng chứng chưa đủ để loại 0 theo phương pháp đó.
6. **Dùng hai CI riêng để kết luận chênh lệch:** phải tính CI trực tiếp của \(T-C\) hoặc tỷ số mục tiêu.
7. **Dùng CI của chênh lệch tuyệt đối làm CI của uplift tương đối:** tỷ lệ đối chứng cũng bất định; cần phương pháp cho RR.
8. **Dùng công thức độc lập cho dữ liệu có cặp/cụm:** SE có thể sai đáng kể, thường quá tự tin nếu đếm dòng trùng người.
9. **Chỉ trình bày phân khúc có kết quả mạnh:** tạo sai lệch do chọn kết quả sau khi xem và đa kiểm định.
10. **Quy đổi sang tiền như thể biên lợi nhuận cố định chắc chắn:** khoảng lợi nhuận cần thêm bất định của giả định kinh tế.
11. **Quên độ lệch/thiếu dữ liệu:** khoảng thống kê hẹp không chữa thiên lệch thiết kế hoặc sự cố tracking.
12. **Dùng khoảng Wald cho nhóm cực nhỏ hoặc gần 0%/100% mà không kiểm tra:** có thể có độ bao phủ kém; cần cách dựng khoảng thích hợp.

## 17. Bài tập vận dụng

Dùng **dữ liệu A/B 100/1.000 và 130/1.000** ở mục 3 cho bài 1–9; bài 10 dùng **tình huống chi tiêu riêng** ở mục 9. Tự tính trước khi xem phần tự đối chiếu.

1. Tính tỷ lệ chuyển đổi của C và T. Nêu **chênh lệch tuyệt đối** theo điểm phần trăm và **uplift tương đối**.
2. Tính RR và OR. Vì sao không thể diễn giải OR là % tăng tương đối của xác suất chuyển đổi?
3. Ước lượng số chuyển đổi tăng thêm trên 1.000 người dùng. Tính số người dùng tương ứng **một chuyển đổi tăng thêm kỳ vọng** ở mức ước lượng điểm.
4. Từ công thức \(SE(\hat p_T-\hat p_C)\), tính SE của chênh lệch và CI Wald xấp xỉ 95% theo **điểm phần trăm**.
5. Dùng công thức log RR tính SE và khoảng xấp xỉ 95% cho RR. Tại sao không nên lấy CI chênh lệch rồi chia hai cận cho 10% để tạo CI cho uplift?
6. Trong giả định mỗi chuyển đổi thêm có đóng góp biên **50.000 VND**, chi phí triển khai **1.000 VND/người**, xác định **ngưỡng hòa vốn theo điểm phần trăm** và lợi ích ròng ước lượng trên 1.000 người.
7. Nếu CI chênh lệch 95% là **[+0,21; +5,79] điểm phần trăm**, có thể kết luận mức tăng chắc chắn vượt **+2 điểm phần trăm** không? Nêu cách diễn đạt phù hợp.
8. Nếu chọn CI 99% thay cho CI 95% với cùng dữ liệu, khoảng thay đổi theo hướng nào? Một khoảng 99% chứa 0 có mâu thuẫn với khoảng 95% không chứa 0 không?
9. Nếu 2.000 người dùng thực tạo ra tổng 12.000 phiên, có thể thay n=1.000 mỗi nhóm bằng n=6.000 phiên để nhận CI hẹp hơn không? Vì sao?
10. Trong tình huống chi tiêu độc lập, C có **n=100, mean=100, SD=50** và T có **n=100, mean=120, SD=60** (đơn vị nghìn VND/người). Tính chênh lệch trung bình, SE và CI 95% xấp xỉ kiểu Welch.
11. Giả sử một phân khúc có 1 chuyển đổi/20 người ở C và 3/20 ở T. Chênh lệch điểm là bao nhiêu? Vì sao không nên tin một CI Wald hoặc kết luận phân khúc riêng mà không xem cỡ mẫu và chính sách công bố?
12. Viết ba câu cho quản lý gồm **số liệu hai nhóm, ước lượng + CI, điều kiện quyết định**, tránh dùng câu “chắc chắn tăng 30%”.

### Tự đối chiếu

1. C **10%**, T **13%**; chênh **+3 điểm phần trăm**; uplift tương đối \((13-10)/10=+30\%\).
2. \(RR=13/10=\mathbf{1,30}\); \(OR=(130/870)/(100/900)\approx\mathbf{1,345}\). OR là tỷ số **odds**, không phải tỷ số xác suất.
3. **+30 chuyển đổi kỳ vọng/1.000 người**. \(1/0,03≈33,33\), nên nói **khoảng 34 người** cho một chuyển đổi tăng thêm kỳ vọng theo mô hình, không phải cam kết trên từng tập 34 người.
4. \(SE=\sqrt{0,13(0,87)/1000+0,10(0,90)/1000}\approx\mathbf{0,01425}\). CI 95% \(0,03±1,96×0,01425≈[0,0021;0,0579]\), hay **[+0,21; +5,79] điểm phần trăm**.
5. \(SE(\log RR)\approx\mathbf{0,1253}\); \(\log RR≈0,2624\); CI trên RR xấp xỉ **[1,02; 1,66]**, tương đương uplift khoảng **+2% đến +66%**. Chia CI chênh lệch cho tỷ lệ C quan sát được bỏ qua bất định của mẫu số C.
6. Chi phí **1.000.000 VND/1.000 người**, cần **20 chuyển đổi thêm** ⇒ ngưỡng **+2 điểm phần trăm**. Điểm ước lượng tăng 30 chuyển đổi ⇒ đóng góp biên **1.500.000 VND**, trừ chi phí còn **+500.000 VND**.
7. **Không.** Cận dưới +0,21 nằm dưới ngưỡng +2, dù ước lượng điểm +3 lớn hơn ngưỡng. Có tín hiệu mức tăng dương theo mô hình 95% đã chọn, nhưng chưa đủ căn cứ kết luận lợi ích vượt hòa vốn ở cùng mức chắc chắn thống kê.
8. CI **rộng hơn**: xấp xỉ 99% là **[−0,67; +6,67] điểm phần trăm**. Không mâu thuẫn; yêu cầu tin cậy 99% khắt khe hơn 95%.
9. **Không.** Ngẫu nhiên hóa theo người và nhiều phiên của cùng người phụ thuộc; coi 12.000 phiên là 12.000 người độc lập gây **pseudo-replication** và SE quá nhỏ.
10. Chênh \(\mathbf{+20}\) nghìn VND/người, SE \(\sqrt{60^2/100+50^2/100}=\sqrt{61}\approx\mathbf{7,81}\). Welch df ≈191,76, CI 95% xấp xỉ **[+4,6; +35,4] nghìn VND/người**.
11. C **5%**, T **15%**, chênh điểm **+10 điểm phần trăm**. Mỗi nhóm chỉ có **20 người**, số sự kiện hiếm và SE lớn; cần khoảng phù hợp với mẫu nhỏ, không suy tác động ổn định hoặc công bố phân khúc nhạy cảm khi không đạt tiêu chuẩn.
12. Ví dụ: “Trong thử nghiệm giả định 1.000 người/nhóm, tỷ lệ chuyển đổi là 10% ở C và 13% ở T. Mức tăng ước lượng **+3 điểm phần trăm** (**+30% tương đối**), CI 95% xấp xỉ **[+0,21; +5,79] điểm phần trăm**. Vì ngưỡng hòa vốn giả định là **+2 điểm phần trăm** và khoảng còn bao gồm mức thấp hơn ngưỡng, cần kiểm tra thêm chi phí, tính ổn định và chất lượng đo lường trước quyết định mở rộng.”

## Ghi nhớ

**Một con số tác động chỉ hữu ích khi đi cùng thang đo, mẫu số, khoảng bất định và ngưỡng quyết định.** Hãy báo **ước lượng chênh lệch theo đơn vị gốc**, giải thích rõ **điểm phần trăm khác % tương đối**, tính **CI cho chính đại lượng mục tiêu**, và đặt **cận khoảng bên cạnh mức lợi ích tối thiểu**. CI không chứng minh nhân quả, không chữa dữ liệu sai, không thay thế chi phí và không biến một ước lượng thành kết quả chắc chắn. Kết luận phân tích có căn cứ luôn tách **điều đã quan sát**, **độ bất định dưới giả định**, **giá trị kinh doanh có thể đạt** và **bằng chứng cần bổ sung** trước khi hành động.
