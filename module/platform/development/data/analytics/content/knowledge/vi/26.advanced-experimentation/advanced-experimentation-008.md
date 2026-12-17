# Kiểm tra tương tác để đánh giá khác biệt về tác động giữa các nhóm

Một A/B test có thể cho thấy treatment cải thiện tỷ lệ booking của toàn bộ khách, nhưng câu hỏi tiếp theo thường là: **“Khách mới có được lợi nhiều hơn khách quay lại hay không?”** Nếu chỉ mở bảng theo phân khúc rồi thấy **p-value của khách mới nhỏ hơn 0,05**, còn p-value của khách quay lại lớn hơn 0,05, rất dễ kết luận rằng “treatment chỉ hiệu quả với khách mới”.

Kết luận đó **chưa hợp lệ**. Muốn đánh giá **tác động ở hai nhóm có khác nhau không**, cần kiểm định **chênh lệch giữa hai tác động**, tức **interaction/heterogeneity**, chứ không so hai kết quả “có ý nghĩa/không có ý nghĩa” tách biệt.

Bài này thuộc chương **Thử nghiệm nâng cao** của **DATA_ANALYTICS**, dịch câu hỏi kinh doanh thành một kế hoạch phân tích có kiểm định tương tác, chẩn đoán dữ liệu, code Python và nguyên tắc bàn giao. Trọng tâm là thử nghiệm ngẫu nhiên theo khách với outcome nhị phân, nhưng tư duy có thể mở rộng sang nhiều nhóm, chỉ số liên tục, thiết kế theo cụm và các mô hình phức tạp khác.

**Toàn bộ số khách, booking, chi phí và sự cố trong bài là dữ liệu giả định phục vụ học tập**, không phải kết quả thực tế. Mã Python là các ô thực hành để người học tự chạy; tại bước viết Markdown này **không chạy Python hoặc vòng Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Phát biểu đúng câu hỏi **hiệu ứng treatment khác nhau giữa các nhóm hay không** và xác định **effect modifier** từ trước.
2. Phân biệt **tác động trung bình toàn mẫu**, **tác động trong từng nhóm** và **interaction/difference-of-effects**.
3. Tính tác động **risk difference** (điểm phần trăm), rồi tính tương tác trên **thang cộng** bằng bốn tỷ lệ conversion.
4. Hiểu vì sao **“nhóm A có p<0,05, nhóm B có p>0,05” không chứng minh tương tác**.
5. Ước lượng sai số chuẩn, khoảng tin cậy và p-value của **độ chênh tác động**, với giả định và đơn vị thống kê phù hợp.
6. Viết và đọc tương tác `treatment × subgroup` trong mô hình tuyến tính cho outcome nhị phân, hiểu vai trò của sai số chuẩn vững.
7. Phân biệt **tương tác trên thang risk difference** với **tương tác log-odds** trong hồi quy logistic; không đánh đồng hệ số logistic với điểm phần trăm.
8. Tính **tác động chuẩn hóa theo cơ cấu phân khúc của population đích**, không mặc định mix của test bằng mix triển khai.
9. Lập kế hoạch **power, số nhóm và multiple testing** cho phân tích heterogeneity, tránh tìm nhóm thắng sau khi xem dữ liệu.
10. Phát hiện rủi ro do **phân nhóm theo biến hậu can thiệp, exposure-only, thiếu maturity, SRM, cluster và guardrail**.
11. Biết khi nào cần mô hình có **partial pooling/hierarchical treatment effects** hoặc phương pháp CATE chuyên biệt thay vì hàng chục kiểm định từng phân khúc.
12. Viết báo cáo giải thích đầy đủ **hiệu ứng, tương tác, độ bất định, mức áp dụng và quyết định kinh doanh có điều kiện**.

## 2. Câu hỏi kinh doanh, estimand và đơn vị đo

Giả sử sản phẩm thử **luồng xác nhận booking mới**:

- **Control (C):** luồng hiện tại.
- **Treatment (T):** luồng được điều chỉnh.
- **Đơn vị randomization:** một khách hàng có `user_id` ổn định.
- **Tỷ lệ phân bổ:** 50:50 **trong từng nhóm được xác định trước**.
- **Outcome chính:** khách có **ít nhất một booking confirmed trong 7 ngày từ assignment**.
- **Đơn vị phân tích:** một hàng/khách được gán nhánh, **không phải một hàng/phiên hoặc một hàng/booking**.
- **Phân tích chính:** *intention-to-treat* (ITT), giữ toàn bộ khách đủ điều kiện được assigned, kể cả không đi tới màn hình được thử nghiệm.

### 2.1. Hai nhóm phải được xác định trước khi randomize

Sử dụng dữ liệu lịch sử **trước assignment** để chia:

| Phân khúc | Định nghĩa minh họa, chốt trước assignment | Mã dữ liệu |
| --- | --- | --- |
| **Khách mới** | Chưa có booking confirmed trong lịch sử đủ điều kiện trước thời điểm assignment | `new`, `is_new=1` |
| **Khách quay lại** | Đã có ít nhất một booking confirmed trong lịch sử đủ điều kiện trước assignment | `returning`, `is_new=0` |

Một khách chỉ thuộc **một** trong hai nhóm. Quy tắc lịch sử phải có điểm cắt và cách xử lý tài khoản mới, identity resolution, log đến muộn, booking đã hủy. Không được đổi nhóm sau khi khách được treatment.

**Tại sao phải trước assignment?** Phân khúc được xác định bởi click, exposure, số lần mở màn hình hoặc booking **sau** assignment có thể bị treatment làm thay đổi. Điều kiện hóa trên biến như vậy có thể phá cân bằng ngẫu nhiên và tạo **post-treatment selection/collider bias**.

### 2.2. Câu hỏi nghiên cứu cần tách riêng

| Câu hỏi | Đại lượng | Cách kiểm định/ước lượng |
| --- | --- | --- |
| Treatment cải thiện conversion trung bình trong mẫu không? | \(\Delta_{\mathrm{overall}}\) | So tỷ lệ ITT toàn mẫu |
| Treatment thay đổi conversion của khách mới bao nhiêu? | \(\Delta_{\mathrm{new}}\) | So T−C trong nhóm new |
| Treatment thay đổi conversion của khách quay lại bao nhiêu? | \(\Delta_{\mathrm{returning}}\) | So T−C trong nhóm returning |
| **Hiệu ứng ở hai nhóm có khác nhau không?** | \(\boxed{\delta_I=\Delta_{\mathrm{new}}-\Delta_{\mathrm{returning}}}\) | **Kiểm định tương tác trực tiếp** |
| Nếu cơ cấu khách lúc triển khai khác cơ cấu test, hiệu ứng trung bình dự kiến là bao nhiêu? | \(\Delta_{\mathrm{target}}\) | Trung bình có trọng số của các hiệu ứng nhóm |

Đây là **năm câu hỏi khác nhau**. Không lấy p-value của câu hỏi thứ hai và thứ ba để thay cho kiểm định câu hỏi thứ tư.

## 3. Bộ dữ liệu giả định xuyên suốt: 8.000 khách

Giả sử tính năng được randomize theo khách, **phân tầng trước** bằng trạng thái khách mới/quay lại. Mỗi ô `segment × variant` có **2.000 khách**, tổng cộng **8.000 khách** đã đủ thời gian theo dõi outcome 7 ngày.

| Phân khúc | Nhánh | Khách assigned | Khách confirmed 7 ngày | Conversion ITT | Khách có crash 7 ngày |
| --- | --- | ---: | ---: | ---: | ---: |
| **New** | Control | **2.000** | **200** | **10,00%** | 24 |
| **New** | Treatment | **2.000** | **280** | **14,00%** | 38 |
| **Returning** | Control | **2.000** | **600** | **30,00%** | 30 |
| **Returning** | Treatment | **2.000** | **620** | **31,00%** | 35 |
| **Tổng** | Control | **4.000** | **800** | **20,00%** | **54** |
| **Tổng** | Treatment | **4.000** | **900** | **22,50%** | **73** |

**Ý nghĩa dữ liệu:** mỗi khách có cờ converted 0/1; một khách có nhiều booking vẫn chỉ tạo **một converted customer**. Crash cũng là **cờ khách có ít nhất một crash** trong cửa sổ; số crash event thô có thể lớn hơn số khách crash.

Để kiểm tra nội bộ, các tổng phải khớp:

\[
200+600=800,\qquad 280+620=900,
\]

\[
2000+2000=4000\quad\text{ở mỗi nhánh}.
\]

**Đây là dữ liệu tổng hợp được thiết kế để minh họa**, không phải mẫu được tạo từ một quy trình randomization production đã qua QA. Các phép kiểm định chỉ minh họa kỹ thuật và cần giả định **người dùng là các đơn vị độc lập phù hợp**.

### 3.1. Tác động trung bình toàn mẫu

\[
\hat p_C=\frac{800}{4000}=20{,}00\%,
\qquad
\hat p_T=\frac{900}{4000}=22{,}50\%.
\]

Chênh conversion ITT:

\[
\boxed{
\widehat\Delta_{\mathrm{overall}}
=22{,}50\%-20{,}00\%
=+2{,}50\text{ điểm phần trăm (pp)}.
}
\]

**+2,50 pp** khác **+12,50% relative lift**:

\[
\frac{22{,}5-20}{20}\times100\%
=\boxed{+12{,}50\%\text{ tương đối}}.
\]

Khi báo, không rút gọn “tăng 2,5%” vì có thể bị hiểu là tăng tương đối. Ghi rõ **điểm phần trăm** hoặc **relative lift**.

### 3.2. Tác động ITT trong từng phân khúc

Với khách mới:

\[
\widehat\Delta_{\mathrm{new}}
=\frac{280}{2000}-\frac{200}{2000}
=0{,}14-0{,}10
=\boxed{+0{,}04=+4{,}00\text{ pp}}.
\]

Với khách quay lại:

\[
\widehat\Delta_{\mathrm{returning}}
=\frac{620}{2000}-\frac{600}{2000}
=0{,}31-0{,}30
=\boxed{+0{,}01=+1{,}00\text{ pp}}.
\]

Như vậy, **tác động ước lượng điểm** có vẻ lớn hơn ở khách mới. Nhưng muốn biết khác biệt **có đủ bằng chứng vượt sai số lấy mẫu không**, cần tính tương tác.

### 3.3. Tương tác là hiệu của hai hiệu ứng

\[
\begin{aligned}
\widehat\delta_I
&=\widehat\Delta_{\mathrm{new}}
-\widehat\Delta_{\mathrm{returning}}\\
&=(0{,}14-0{,}10)-(0{,}31-0{,}30)\\
&=0{,}04-0{,}01\\
&=\boxed{+0{,}03=+3{,}00\text{ pp}}.
\end{aligned}
\]

Có thể hiểu là **“difference of treatment differences”**:

| | Control | Treatment | T − C |
| --- | ---: | ---: | ---: |
| New | 10% | 14% | **+4 pp** |
| Returning | 30% | 31% | **+1 pp** |
| **New effect − returning effect** | | | **+3 pp** |

Đây là tương tác trên **thang cộng của xác suất**, được định nghĩa ngay trong estimand. Nó khác với so baseline new 10% và returning 30%: khác baseline không phải interaction.

## 4. Tương tác dưới góc nhìn nhân quả

### 4.1. Kết quả tiềm năng và conditional average treatment effect

Gọi \(Y_i(1)\) là outcome converted của khách \(i\) **nếu nhận treatment**, và \(Y_i(0)\) **nếu nhận control**. Không thể quan sát cả hai cho cùng một khách trong cùng điều kiện.

Khi phân nhóm được chốt **trước** randomization, với các điều kiện cần như assignment ngẫu nhiên hợp lệ trong từng phân khúc, consistency, không interference, outcome được đo đầy đủ, ta quan tâm:

\[
\Delta_g
=E[Y_i(1)-Y_i(0)\mid G_i=g],
\]

với \(g\in\{\mathrm{new},\mathrm{returning}\}\).

Đây là **conditional average treatment effect (CATE)** theo phân khúc xác định trước. Tương tác:

\[
\boxed{
\delta_I=\Delta_{\mathrm{new}}
-\Delta_{\mathrm{returning}}.
}
\]

Nếu \(\delta_I=0\), hai hiệu ứng **bằng nhau trên thang risk difference**; không có nghĩa hai tỷ lệ conversion nền bằng nhau hoặc không có tác động trong từng nhóm.

### 4.2. Giả thuyết cần kiểm định

Với phân tích dị biệt tác động trên **thang cộng**:

\[
H_0:\Delta_{\mathrm{new}}
=\Delta_{\mathrm{returning}}
\quad\Longleftrightarrow\quad
\delta_I=0.
\]

\[
H_1:\Delta_{\mathrm{new}}
\ne\Delta_{\mathrm{returning}}
\quad\Longleftrightarrow\quad
\delta_I\ne0.
\]

Ở ví dụ, dùng kiểm định hai phía và mức ý nghĩa **\(\alpha=0{,}05\)** giả định đã chốt trước khi xem dữ liệu.

**Đây không phải giả thuyết \(H_0:\Delta_{\mathrm{new}}=0\)** và cũng không phải \(H_0:\Delta_{\mathrm{returning}}=0\). Hai giả thuyết nhóm riêng trả lời các câu hỏi khác.

### 4.3. Khi nào có thể đọc hiệu ứng nhóm như causal?

Randomization trong nhóm và biến phân khúc **trước treatment** cho cơ sở tốt để ước lượng chênh T−C trong từng nhóm khi:

- assignment ổn định, phân bổ đúng và không điều kiện hóa lại trên hành vi hậu phân bổ;
- mọi khách eligible/assigned trong cùng định nghĩa phân khúc được theo dõi theo quy tắc ITT;
- outcome 7 ngày matured, chống trùng/thiếu event và cùng cửa sổ ở các nhóm;
- không có spillover lớn, interference hoặc can thiệp đồng thời khiến treatment/control không còn so sánh phù hợp;
- đơn vị suy luận đúng cấp randomization (nếu cluster-randomized phải xét cluster).

**Trong tài liệu này**, số liệu đã được dựng chứ không có bằng chứng production về các điều kiện trên. Các từ “tác động”, “CATE” được sử dụng để giải thích **estimand và thủ tục thiết kế giả định**, không khẳng định một tác động đã xảy ra ngoài đời.

## 5. Vì sao một nhóm “significant” còn nhóm kia “not significant” chưa đủ?

Một lỗi rất phổ biến là nhìn:

- Khách mới: chênh **+4 pp**, p-value kiểm định T−C **rất nhỏ**.
- Khách quay lại: chênh **+1 pp**, p-value **lớn hơn 0,05**.

Rồi nói: “Tác động của treatment khác nhau rõ rệt giữa hai nhóm.”

**Sai ở bước suy luận:** từ **“chênh new khác 0 có ý nghĩa”** và **“chênh returning không được chứng minh khác 0”** không suy ra **“chênh new khác chênh returning có ý nghĩa”**.

Về toán học, cần đánh giá biến ngẫu nhiên:

\[
\widehat\delta_I
=\widehat\Delta_{\mathrm{new}}
-\widehat\Delta_{\mathrm{returning}},
\]

và **sai số chuẩn của chính hiệu số này**. Hai p-value riêng không thể thay thế phép kiểm định đó.

### 5.1. Sai số chuẩn theo bốn ô khi khách độc lập

Với mỗi nhóm \(g\), chênh hai tỷ lệ có sai số chuẩn Wald xấp xỉ:

\[
\widehat{SE}(\widehat\Delta_g)
=
\sqrt{
\frac{\hat p_{T,g}(1-\hat p_{T,g})}{n_{T,g}}
+
\frac{\hat p_{C,g}(1-\hat p_{C,g})}{n_{C,g}}
}.
\]

Nếu hai phân khúc gồm những khách **không trùng nhau** và các đơn vị có tính độc lập thích hợp, phương sai của **chênh hai hiệu ứng** xấp xỉ:

\[
\widehat{SE}(\widehat\delta_I)^2
=\widehat{SE}(\widehat\Delta_{\mathrm{new}})^2
+\widehat{SE}(\widehat\Delta_{\mathrm{returning}})^2.
\]

Với dữ liệu bài:

\[
\widehat{SE}(\widehat\Delta_{\mathrm{new}})
=
\sqrt{\frac{0{,}14(0{,}86)}{2000}
+\frac{0{,}10(0{,}90)}{2000}}
\approx\boxed{0{,}01026}.
\]

\[
\widehat{SE}(\widehat\Delta_{\mathrm{returning}})
=
\sqrt{\frac{0{,}31(0{,}69)}{2000}
+\frac{0{,}30(0{,}70)}{2000}}
\approx\boxed{0{,}01456}.
\]

Vì vậy:

\[
\widehat{SE}(\widehat\delta_I)
\approx\sqrt{0{,}01026^2+0{,}01456^2}
\approx\boxed{0{,}01781=1{,}781\text{ pp}}.
\]

### 5.2. Kiểm định tương tác và khoảng tin cậy

Thống kê Wald xấp xỉ:

\[
z_I=\frac{\widehat\delta_I}{\widehat{SE}(\widehat\delta_I)}
\approx\frac{0{,}03}{0{,}01781}
\approx\boxed{1{,}685}.
\]

P-value hai phía xấp xỉ:

\[
p_I=2\,[1-\Phi(|z_I|)]
\approx\boxed{0{,}092}.
\]

Khoảng tin cậy Wald 95%:

\[
\widehat\delta_I
\pm1{,}96\,\widehat{SE}(\widehat\delta_I)
\approx0{,}03\pm1{,}96(0{,}01781),
\]

hay:

\[
\boxed{
CI_{95\%}(\delta_I)\approx[-0{,}49;\ +6{,}49]\text{ pp}.
}
\]

**Diễn giải chuẩn:** “Hiệu ứng ITT ước lượng ở khách mới cao hơn khách quay lại **3,00 pp**, nhưng CI 95% cho hiệu số tác động còn đi qua **0**; kiểm định tương tác hai phía có p≈0,092. Với phương pháp và cỡ mẫu minh họa, **chưa đủ bằng chứng ở mức 5% để bác bỏ giả thuyết hiệu ứng bằng nhau trên thang risk difference**.”

**Không nên nói:** “Hai nhóm có tác động bằng nhau” hoặc “khách quay lại không được hưởng lợi”. Không bác bỏ tương tác **không chứng minh đồng nhất**, nhất là khi CI còn trải từ khoảng −0,5 tới +6,5 pp.

### 5.3. Bảng kết quả cần hiển thị đủ ba dòng

| Đại lượng | Ước lượng | SE Wald xấp xỉ | CI Wald 95% | p hai phía xấp xỉ |
| --- | ---: | ---: | ---: | ---: |
| ITT effect **new** | **+4,00 pp** | 1,03 pp | **[+1,99; +6,01] pp** | **≈0,0001** |
| ITT effect **returning** | **+1,00 pp** | 1,46 pp | **[−1,85; +3,85] pp** | **≈0,49** |
| **Interaction new − returning** | **+3,00 pp** | 1,78 pp | **[−0,49; +6,49] pp** | **≈0,092** |

Đối chiếu trực tiếp: p của new nhỏ còn p của returning lớn, **nhưng p của interaction vẫn khoảng 0,092**. Đó là bài học chính cần ghi nhớ.

## 6. Tương tác là khái niệm phụ thuộc vào thang đo

### 6.1. Thang chênh xác suất (risk difference)

Trên **thang cộng**:

\[
\Delta_{\mathrm{new}}=0{,}14-0{,}10=0{,}04,
\]

\[
\Delta_{\mathrm{returning}}=0{,}31-0{,}30=0{,}01.
\]

Interaction được định nghĩa là **3 pp**. Thang này thường dễ liên kết với số **khách booking tăng thêm trên mỗi 1.000 khách** và ngưỡng kinh tế.

### 6.2. Thang tỷ số xác suất (risk ratio)

Relative lift trong mỗi nhóm:

\[
RR_{\mathrm{new}}=\frac{0{,}14}{0{,}10}=1{,}40
\quad(+40\%\text{ tương đối}),
\]

\[
RR_{\mathrm{returning}}=\frac{0{,}31}{0{,}30}
\approx1{,}0333
\quad(+3{,}33\%\text{ tương đối}).
\]

Tỷ số của hai risk ratios cũng là một dạng **tương tác trên thang nhân** nếu được chốt làm estimand. Nó **không bằng** interaction +3 pp trên thang cộng.

### 6.3. Hồi quy logistic kiểm định tương tác log-odds

Với mô hình logistic:

\[
\operatorname{logit}\{P(Y=1\mid T,G)\}
=\gamma_0+\gamma_T T+\gamma_G G+\gamma_I(TG).
\]

Trong bài, \(T=1\) là treatment và \(G=1\) là new; returning \(G=0\).

- \(\gamma_T\): log odds ratio treatment so control của **returning**.
- \(\gamma_T+\gamma_I\): log odds ratio treatment so control của **new**.
- \(\gamma_I\): **log tỷ số hai odds ratios**, **không phải +3 pp**.

Với các ô dữ liệu:

\[
OR_{\mathrm{new}}
=\frac{0{,}14/0{,}86}{0{,}10/0{,}90}
\approx1{,}4651,
\]

\[
OR_{\mathrm{returning}}
=\frac{0{,}31/0{,}69}{0{,}30/0{,}70}
\approx1{,}0483.
\]

\[
\frac{OR_{\mathrm{new}}}{OR_{\mathrm{returning}}}
\approx1{,}3976,\qquad
\boxed{\gamma_I\approx\log(1{,}3976)\approx0{,}3348}.
\]

Trong ví dụ, kiểm định Wald logistic cho \(\gamma_I=0\) có thể cho **p khoảng 0,005**, trong khi kiểm định tương tác **risk difference** cho p≈0,092.

**Đây không phải lỗi số học:** hai mô hình kiểm định **hai giả thuyết tương tác khác nhau**. “Không có interaction trên log-odds” và “không có interaction trên risk difference” **không tương đương** khi tỷ lệ nền khác nhau (10% so 30%). Thêm vào đó, odds ratio có các đặc tính **non-collapsibility** khiến cách đọc OR điều kiện/tổng thể cần cẩn trọng.

### 6.4. Chốt thang đo theo câu hỏi kinh doanh

Nếu quyết định cần biết **bao nhiêu khách tăng booking trên 1.000 khách**, chênh tỷ lệ và interaction **pp** thường dễ hành động. Nếu mục tiêu là mô hình hóa odds có điều kiện cho cấu trúc logistic, hệ số logit có thể thích hợp, nhưng phải **chuyển dự báo về xác suất** khi trao đổi với người kinh doanh.

**Không chọn thang nào cho p-value đẹp nhất sau khi xem kết quả**. Ghi rõ thang interaction chính trong analysis plan; các thang khác có thể báo bổ sung với nhãn phù hợp.

## 7. Mô hình hồi quy có tương tác trên thang cộng

Với outcome converted 0/1, một mô hình tuyến tính cho xác suất kỳ vọng (**linear probability model — LPM**) là:

\[
E[Y_i\mid T_i,G_i]
=\beta_0+\beta_T T_i+\beta_G G_i
+\beta_I(T_iG_i).
\]

Ở đây:

- \(T_i=1\) treatment, 0 control.
- \(G_i=1\) khách mới, 0 quay lại.
- \(\beta_0\): tỷ lệ control của **returning**.
- \(\beta_T\): tác động treatment của **returning** trên thang xác suất.
- \(\beta_G\): chênh baseline **new − returning** trong control.
- \(\beta_I\): **interaction new − returning trên thang risk difference**.

Trong bảng minh họa, các ước lượng điểm phù hợp là:

\[
\boxed{
\hat\beta_0=0{,}30,\quad
\hat\beta_T=0{,}01,\quad
\hat\beta_G=-0{,}20,\quad
\hat\beta_I=0{,}03.
}
\]

Đối soát bốn ô:

| Phân khúc/nhánh | Theo mô hình | Tỷ lệ mong đợi |
| --- | --- | ---: |
| Returning control | \(\beta_0\) | 30% |
| Returning treatment | \(\beta_0+\beta_T\) | 31% |
| New control | \(\beta_0+\beta_G\) | 10% |
| New treatment | \(\beta_0+\beta_T+\beta_G+\beta_I\) | 14% |

**Ưu điểm LPM:** interaction \(\beta_I\) có ngay đơn vị **xác suất/điểm phần trăm** sau khi nhân 100. Với dữ liệu Bernoulli, phần dư **không có phương sai không đổi**, nên nếu dùng OLS cho suy luận thông thường cần **heteroskedasticity-robust SE**, chẳng hạn HC3, trong điều kiện người dùng độc lập.

**Hạn chế LPM:** ở những tổ hợp biến ngoài miền quan sát, mô hình có thể dự báo xác suất nhỏ hơn 0 hoặc lớn hơn 1. Nếu cần mô hình xác suất nâng cao với nhiều covariate, cân nhắc logistic rồi tính **marginal risk differences bằng dự báo phản thực tế**, không đọc hệ số logit như pp.

## 8. Quy tắc phân nhóm trước/sau và các bẫy selection

### 8.1. Phân khúc đã có trước randomization

Ví dụ hợp lệ:

- quốc gia, nền tảng, trạng thái khách mới/quay lại được chốt tại assignment;
- gói tài khoản trước thí nghiệm;
- nhóm high-/low-frequency được tính từ lịch sử **trước** thử nghiệm;
- đặc điểm nhân khẩu học được sử dụng có mục đích, được phép và phù hợp quyền riêng tư.

Ngay cả với phân khúc trước treatment, cần báo n/nhánh, data maturity, cách phân lớp và sự ổn định của rule. Nếu nhóm cực nhỏ, ước lượng effect có thể rất nhiễu.

### 8.2. Phân khúc xảy ra sau randomization

Ví dụ **không được tự coi là effect modifier nhân quả**:

- “khách đã exposure” nếu treatment ảnh hưởng khả năng thấy màn hình;
- “khách đã click” nếu click chính là hành vi do treatment đổi;
- “khách đã thêm sản phẩm vào giỏ” sau khi thấy biến thể;
- “khách có booking trong ngày đầu” dùng để nghiên cứu booking ngày thứ bảy;
- “khách có số phiên cao” nếu số phiên được đo **trong kỳ treatment**.

Khi condition trên hành vi hậu phân bổ, treatment và các yếu tố nền liên quan outcome có thể bị liên kết sau lọc. Hai subset không nhất thiết còn có trạng thái phân bổ tương đương.

**Cách sửa:** dùng **phân khúc tiền thí nghiệm**, giữ ITT; nếu muốn đánh giá hiệu ứng của thực sự exposure hoặc tuân thủ treatment, cần thiết kế/giả định bổ sung như instrumental variables/principal stratification trong trường hợp phù hợp, không chỉ lọc rồi chạy lại A/B.

### 8.3. Outcome maturity và tracking

Nếu nhóm returning có tần suất booking lớn hơn, event có thể đến pipeline nhanh hơn; nếu dùng cùng cutoff nhưng chưa đủ 7 ngày theo dõi cho tất cả người, chênh nhóm có thể do **thời gian ghi nhận khác nhau**.

Yêu cầu:

- Assignment được ghi chuẩn và ổn định theo `user_id`.
- Dùng event-time từ nguồn booking confirmed đáng tin.
- Cùng cửa sổ **[assignment, assignment + 7 ngày)**.
- Khách chưa mature không bị âm thầm gán converted=0.
- Chống đếm trùng booking/event, xử lý log đến muộn theo watermark.
- Kiểm tra SRM **trên assignment**, không trên exposed subset.
- Theo dõi mẫu số của mỗi ô `segment × arm`, đối soát tổng về toàn mẫu.

## 9. Lập kế hoạch power riêng cho interaction

### 9.1. Heterogeneity thường khó phát hiện hơn overall effect

Giả sử ước lượng tương tác mục tiêu là \(\delta_I=0{,}03\) trên thang RD. Với **bốn ô độc lập, kích thước mỗi ô bằng \(n\)**, sai số chuẩn xấp xỉ:

\[
SE(\widehat\delta_I)
\approx
\sqrt{
\frac{
p_{C,n}(1-p_{C,n})+
p_{T,n}(1-p_{T,n})+
p_{C,r}(1-p_{C,r})+
p_{T,r}(1-p_{T,r})
}{n}
}.
\]

Đây là **tổng phương sai của bốn tỷ lệ**, nên việc chia thành phân khúc làm mỗi ô nhỏ hơn và **interaction thường có SE lớn**.

Theo tỷ lệ dùng để lên kế hoạch như ví dụ, tổng:

\[
0{,}10(0{,}90)+0{,}14(0{,}86)
+0{,}30(0{,}70)+0{,}31(0{,}69)
=\boxed{0{,}6343}.
\]

Một công thức **xấp xỉ thô** cho kiểm định Wald hai phía mức 5%, power 80%:

\[
n_{\text{mỗi ô}}
\approx
\frac{
(z_{0{,}975}+z_{0{,}80})^2\cdot0{,}6343
}{0{,}03^2}
\approx\boxed{5.532\text{ khách/ô}}.
\]

Tổng gần **22.128 khách** ở bốn ô, **lớn hơn** 8.000 khách của minh họa. Đây chỉ là một xấp xỉ với kích thước ô bằng nhau, tỷ lệ giả định đã biết và các đơn vị độc lập; power thực phải tính cho **thiết kế, phân bổ, covariate, alpha/multiplicity và clustering** cụ thể.

**Không kết luận:** “interaction p≈0,092, vậy treatment tác động giống hệt hai nhóm.” Với 2.000 khách/ô, kiểm định có thể **thiếu power** cho chênh tác động 3 pp.

### 9.2. Vì sao cỡ mẫu cho overall không đủ cho subgroup?

Một thí nghiệm có thể đủ mẫu để phát hiện **ATE chung**, nhưng mỗi phân khúc chỉ nhận một phần tổng số khách. Kiểm định tương tác còn là **hiệu của hai ước lượng**, nên phương sai thường lớn hơn phương sai của một hiệu ứng riêng.

Lập kế hoạch đúng cần:

1. Chốt nhóm phân tích và tỷ lệ dự kiến của từng nhóm.
2. Chốt **MDE cho interaction**, không thay bằng MDE của overall.
3. Chọn thang interaction, alpha, power, phân bổ và số lần nhìn.
4. Tính power với baseline conversion và độ biến thiên của từng nhóm.
5. Kiểm tra tính khả thi theo tốc độ tuyển khách, outcome maturity và thời lượng.
6. Nếu không đủ power, ghi nhãn **exploratory/ước lượng mô tả**, không diễn giải p không nhỏ như chứng minh đồng nhất.

### 9.3. Nhiều phân khúc làm tăng rủi ro chọn nhóm may mắn

Nếu lần lượt thử interaction theo 10 phân khúc, 4 ngưỡng tuổi khách, 3 nền tảng, 5 cửa sổ outcome rồi chọn một kết quả p<0,05, tỷ lệ phát hiện giả có thể cao hơn mục tiêu. Đây là **multiplicity và selective reporting**, kể cả khi mỗi mô hình riêng được tính đúng.

Phương án:

- Chốt một hoặc vài **moderator chính** có lý do sản phẩm trước khi xem dữ liệu.
- Thiết lập hierarchy: ví dụ overall primary trước, sau đó interaction đã chốt nếu kế hoạch cho phép, nhưng phải định nghĩa rõ cách kiểm soát family error.
- Nếu nhiều giả thuyết khẳng định đồng thời, dùng Holm, Bonferroni, closed testing hoặc thủ tục khác phù hợp.
- Với phân tích khám phá nhiều nhóm, báo **toàn bộ nhóm đã xem**, độ bất định và điều chỉnh FDR/FWER theo mục tiêu.
- Đưa phát hiện exploratory vào một **thí nghiệm xác nhận mới** thay vì dùng cùng dữ liệu để vừa khám phá vừa “chứng minh”.

**Một p-value interaction duy nhất đã chốt trước** không tự cần nhân số nhóm khi chỉ có **một giả thuyết interaction chính**; sự điều chỉnh phụ thuộc **family và quy tắc lựa chọn thực tế**.

## 10. Tương tác không tự nói nên rollout cho nhóm nào

### 10.1. Tác động chuẩn hóa theo cơ cấu khách triển khai

Trong test, hai phân khúc chiếm **50%–50%** trong từng nhánh, nên:

\[
\widehat\Delta_{\mathrm{overall}}
=0{,}5(0{,}04)+0{,}5(0{,}01)
=\boxed{0{,}025=+2{,}50\text{ pp}}.
\]

Nếu cơ cấu khách **đích triển khai** có 70% new và 30% returning — giả định độc lập với kết quả thử nghiệm — thì hiệu ứng được **chuẩn hóa theo population đích**:

\[
\widehat\Delta_{\mathrm{target}}
=0{,}7(0{,}04)+0{,}3(0{,}01)
=\boxed{0{,}031=+3{,}10\text{ pp}}.
\]

Con số +3,10 pp **không phải một kết quả được quan sát trực tiếp** từ test 50:50 mix; nó là phép tính **transport/standardization** dưới giả định các hiệu ứng theo phân khúc có thể chuyển sang population mới, các nhóm định nghĩa như nhau và không có effect modifier quan trọng khác bị bỏ sót.

**Cần phân biệt:** đổi cơ cấu quần thể có thể đổi **ATE tổng thể** ngay cả khi **CATE trong từng nhóm không đổi**. Nếu phân bổ treatment/control bị lệch mix ở dữ liệu thực, raw pooled difference có thể không trùng với ATE chuẩn hóa; phải điều chỉnh/standardize đúng estimand.

### 10.2. Một ngưỡng kinh tế giả định

Giả sử trong kế hoạch sản phẩm:

- Mỗi khách converted tăng thêm tạo **200.000 VND lãi đóng góp biên**.
- Với **10.000 khách** triển khai, chi phí phụ trội của treatment là **30.000.000 VND**.
- Không có cannibalization, thay đổi giá trị booking, rủi ro hủy, chi phí khác hay thay đổi thành phần khách.

Ngưỡng hòa vốn:

\[
\Delta^*=
\frac{30.000.000}{10.000\times200.000}
=\boxed{0{,}015=+1{,}50\text{ pp}}.
\]

Nếu lấy chênh **overall trong test +2,50 pp** để tính lợi ích ròng điểm:

\[
10.000\times200.000\times0{,}025
-30.000.000
=\boxed{+20.000.000\text{ VND}}.
\]

Nếu dùng **target mix 70/30 với +3,10 pp**:

\[
10.000\times200.000\times0{,}031
-30.000.000
=\boxed{+32.000.000\text{ VND}}.
\]

**Cả hai đều là kịch bản điểm**, chưa phản ánh độ bất định của hiệu ứng, sai khác population, margin/cost hoặc guardrail. Không nên chọn riêng nhóm new để triển khai chỉ vì hiệu ứng điểm lớn hơn nếu **kiểm định interaction còn chưa rõ** và tác hại đối với returning chưa được hiểu.

### 10.3. Guardrail phải được xem theo nhóm và toàn bộ

Ở dữ liệu minh họa, số khách có crash:

- Control: \(24+30=54\) trên 4.000 → **1,35%**.
- Treatment: \(38+35=73\) trên 4.000 → **1,825%**.
- Chênh treatment − control: **+0,475 pp**, hướng **bất lợi** nếu crash là KPI cần giảm.

Chưa tính CI cho crash trong đoạn này, nên không nói chắc treatment gây tăng crash. Nhưng đây là **tín hiệu guardrail phải điều tra**; không được chỉ báo conversion ở new rồi bỏ qua an toàn của toàn population.

## 11. Quy trình phân tích tương tác có trách nhiệm

| Bước | Câu hỏi kiểm tra | Sản phẩm bàn giao |
| --- | --- | --- |
| 1. Chốt estimand | Tương tác ở thang RD, RR, OR hay một metric liên tục? | Công thức tương tác và đơn vị |
| 2. Chốt moderator | Nhóm được xác định trước assignment chứ? | Rule, timestamp, version phân khúc |
| 3. Chốt family và power | Bao nhiêu interaction sẽ được kiểm định khẳng định? | Analysis plan, alpha/MDE/power |
| 4. Đảm bảo đo đúng | ITT, sample ratio, maturity, outcome, dedupe đúng? | Bảng QA cohort×arm |
| 5. Tính 4 ô | n, successes, tỷ lệ theo nhóm×arm | Bảng conversion đủ bốn ô |
| 6. Tính hiệu ứng nhóm | T−C trong từng nhóm | RD_new, RD_returning kèm CI |
| 7. Tính interaction | Có kiểm định **trực tiếp hiệu của effects**? | \(\hat\delta_I\), CI, p |
| 8. Đối chiếu mô hình | Hệ số interaction LPM khớp phép tính tay? | Regression table và robust SE |
| 9. Kiểm tra thang | Logistic interaction có cùng estimand không? | Scale caveat, OR/pp riêng |
| 10. Kiểm tra độ nhạy | Thêm/bớt covariate pre, population weights, guardrails? | Sensitivity report |
| 11. Quyết định | Bằng chứng có đủ mạnh để rollout phân biệt theo nhóm? | Khuyến nghị, rủi ro, next experiment |

**Nguyên tắc trình bày:** bảng phải cho thấy **ước lượng và khoảng** trước khi gắn nhãn “significant”. Một con số p-value đứng riêng không cho biết hiệu ứng lớn hay có ý nghĩa vận hành.

## 12. Thực hành Python: dữ liệu, tương tác và kiểm tra suy luận

Dùng **NumPy, pandas, SciPy, statsmodels**, tùy chọn **matplotlib** để vẽ. Các ô theo thứ tự. Bộ dữ liệu tạo trong notebook, không cần đọc file hoặc truy cập mạng.

**Lưu ý:** dữ liệu được **ấn định số converted** để kết quả đối soát đúng bảng 8.000 khách; đây không phải một cuộc randomization thực. Kết quả z/CI/p-value phụ thuộc giả định khách độc lập và lựa chọn mô hình, không chứng minh một sản phẩm đã có causal effect.

### Ô 1 — Chốt bốn ô cohort × variant

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm

cells = pd.DataFrame([
    ("new",       "control",   2000, 200, 24),
    ("new",       "treatment", 2000, 280, 38),
    ("returning", "control",   2000, 600, 30),
    ("returning", "treatment", 2000, 620, 35),
], columns=[
    "segment", "variant", "n_assigned",
    "n_converted", "n_crashed",
])

cells["conversion_rate"] = (
    cells["n_converted"] / cells["n_assigned"]
)
cells["crash_rate"] = (
    cells["n_crashed"] / cells["n_assigned"]
)

assert cells.shape == (4, 7)
assert set(cells["segment"]) == {"new", "returning"}
assert set(cells["variant"]) == {"control", "treatment"}
assert not cells.duplicated(["segment", "variant"]).any()
assert cells["n_assigned"].gt(0).all()
assert cells["n_converted"].between(0, 2000).all()
assert cells["n_crashed"].between(0, 2000).all()
assert not cells.isna().any().any()

print(cells.to_string(index=False))
~~~

Mỗi hàng là **một ô tổng hợp**, không phải một khách; các bước đầu tính tỷ lệ từ tổng, sau đó mới dựng dữ liệu một hàng/khách để minh họa hồi quy. Cần phân biệt hai grain.

### Ô 2 — Đối soát mẫu số, tử số và SRM cơ bản

~~~python
rollup = (
    cells.groupby("variant")[[
        "n_assigned", "n_converted", "n_crashed"
    ]]
    .sum()
    .reindex(["control", "treatment"])
)

np.testing.assert_array_equal(
    rollup["n_assigned"].to_numpy(), [4000, 4000]
)
np.testing.assert_array_equal(
    rollup["n_converted"].to_numpy(), [800, 900]
)
np.testing.assert_array_equal(
    rollup["n_crashed"].to_numpy(), [54, 73]
)
assert int(rollup["n_assigned"].sum()) == 8000

from scipy.stats import chisquare

srm_all = chisquare(
    f_obs=rollup["n_assigned"].to_numpy(),
    f_exp=np.array([4000, 4000]),
)

assert np.isclose(srm_all.statistic, 0)
assert np.isclose(srm_all.pvalue, 1)

print(rollup)
print("Illustrative overall assignment SRM p:", srm_all.pvalue)
~~~

**SRM=0 ở dữ liệu dựng** không chứng minh stable bucketing/identity resolution thật; trong A/B thật cần kiểm tra SRM theo nền tảng, thời gian và phân khúc kỹ thuật **trên assigned cohort**. Không dùng exposed-only để suy ra sample allocation.

### Ô 3 — Tính RD theo nhóm và interaction bằng bảng

~~~python
order = ["new", "returning"]

rate = (
    cells.pivot(
        index="segment",
        columns="variant",
        values="conversion_rate",
    )
    .reindex(order)
)

n_by_group = (
    cells.pivot(
        index="segment",
        columns="variant",
        values="n_assigned",
    )
    .reindex(order)
)

effects = pd.DataFrame(index=order)
effects["p_control"] = rate["control"]
effects["p_treatment"] = rate["treatment"]
effects["rd"] = (
    effects["p_treatment"] - effects["p_control"]
)

effects["se_rd"] = np.sqrt(
    effects["p_treatment"]
    * (1 - effects["p_treatment"])
    / n_by_group["treatment"]
    + effects["p_control"]
    * (1 - effects["p_control"])
    / n_by_group["control"]
)

rd_new = float(effects.loc["new", "rd"])
rd_returning = float(effects.loc["returning", "rd"])
interaction_rd = rd_new - rd_returning

assert np.isclose(rd_new, 0.04)
assert np.isclose(rd_returning, 0.01)
assert np.isclose(interaction_rd, 0.03)

print(effects.round(5).to_string())
print("Interaction on RD scale (pp):",
      round(100 * interaction_rd, 2))
~~~

Hãy đọc **interaction = +3 pp** như một **chênh giữa hai effects**, không phải tỷ lệ new−returning tại treatment và cũng không phải effect của riêng nhóm new.

### Ô 4 — Wald test và CI của từng effect và interaction

~~~python
zcrit = float(norm.ppf(0.975))

effects["ci_lower"] = effects["rd"] - zcrit * effects["se_rd"]
effects["ci_upper"] = effects["rd"] + zcrit * effects["se_rd"]
effects["z_wald"] = effects["rd"] / effects["se_rd"]
effects["p_wald_two_sided"] = (
    2 * norm.sf(np.abs(effects["z_wald"]))
)

se_interaction = float(
    np.sqrt(
        effects.loc["new", "se_rd"]**2
        + effects.loc["returning", "se_rd"]**2
    )
)
z_interaction = interaction_rd / se_interaction
p_interaction = float(
    2 * norm.sf(abs(z_interaction))
)
interaction_ci = (
    interaction_rd - zcrit * se_interaction,
    interaction_rd + zcrit * se_interaction,
)

assert 0.0177 < se_interaction < 0.0179
assert 0.08 < p_interaction < 0.11
assert interaction_ci[0] < 0 < interaction_ci[1]
assert effects.loc["new", "p_wald_two_sided"] < 0.001
assert effects.loc["returning", "p_wald_two_sided"] > 0.05

print(effects.round(5).to_string())
print("Interaction RD:", interaction_rd)
print("Interaction 95% CI:", interaction_ci)
print("Interaction two-sided p:", round(p_interaction, 4))
~~~

Cơ sở của công thức: **khách độc lập theo user**, phân khúc tách biệt, outcome 0/1, sample đủ lớn cho Wald approximation. Nếu randomization theo cụm hoặc khách có phụ thuộc trong household, sai số chuẩn phải được xử lý theo thiết kế; không được lấy số event như số khách độc lập.

### Ô 5 — Tổng thể và kiểm tra trung bình có trọng số

~~~python
p_control_overall = (
    rollup.loc["control", "n_converted"]
    / rollup.loc["control", "n_assigned"]
)
p_treatment_overall = (
    rollup.loc["treatment", "n_converted"]
    / rollup.loc["treatment", "n_assigned"]
)

overall_rd = float(
    p_treatment_overall - p_control_overall
)
equal_mix_rd = 0.5 * rd_new + 0.5 * rd_returning

assert np.isclose(p_control_overall, 0.20)
assert np.isclose(p_treatment_overall, 0.225)
assert np.isclose(overall_rd, 0.025)
assert np.isclose(overall_rd, equal_mix_rd)

print("Overall ITT control:", p_control_overall)
print("Overall ITT treatment:", p_treatment_overall)
print("Overall ITT RD (pp):", 100 * overall_rd)
~~~

Vì trong ví dụ **cả control và treatment có cùng mix 50% new/50% returning**, overall RD bằng trung bình 50:50 của hai RD nhóm. Nếu hai nhánh có mix khác nhau, **raw pooled difference** có thể bị ảnh hưởng bởi sự khác biệt thành phần và không trùng một trung bình chuẩn hóa theo population chung.

### Ô 6 — Tạo dữ liệu một hàng/khách để fit hồi quy

~~~python
# Tạo khách giả định từ bốn ô đã chốt, không là randomization thật.
rng_expand = np.random.default_rng(2026)

user_parts = []
for row in cells.itertuples(index=False):
    n = int(row.n_assigned)

    converted = np.concatenate([
        np.ones(int(row.n_converted), dtype=int),
        np.zeros(n - int(row.n_converted), dtype=int),
    ])
    crashed = np.concatenate([
        np.ones(int(row.n_crashed), dtype=int),
        np.zeros(n - int(row.n_crashed), dtype=int),
    ])

    rng_expand.shuffle(converted)
    rng_expand.shuffle(crashed)

    part = pd.DataFrame({
        "user_id": [
            f"{row.segment[0]}-{row.variant[0]}-{j:05d}"
            for j in range(1, n + 1)
        ],
        "segment": row.segment,
        "variant": row.variant,
        "treatment": int(row.variant == "treatment"),
        "is_new": int(row.segment == "new"),
        "converted": converted,
        "crashed": crashed,
    })
    user_parts.append(part)

user_data = pd.concat(user_parts, ignore_index=True)

assert user_data.shape == (8000, 7)
assert user_data["user_id"].is_unique
assert user_data["converted"].isin([0, 1]).all()
assert user_data["crashed"].isin([0, 1]).all()

for row in cells.itertuples(index=False):
    mask = (
        user_data["segment"].eq(row.segment)
        & user_data["variant"].eq(row.variant)
    )
    assert int(mask.sum()) == row.n_assigned
    assert int(user_data.loc[mask, "converted"].sum()) == row.n_converted
    assert int(user_data.loc[mask, "crashed"].sum()) == row.n_crashed

print(user_data.head(10).to_string(index=False))
~~~

**Cẩn trọng:** vì phần này tạo cờ nhị phân theo tổng đã có, nó bảo toàn các tỷ lệ để **minh họa hồi quy và đối soát**. Trong dữ liệu thực, cần dựng user-level table từ assignment registry và nguồn booking có khóa chuẩn, không gán cờ outcome bằng code tổng hợp như trên.

### Ô 7 — Linear Probability Model với tương tác, SE HC3

~~~python
import statsmodels.formula.api as smf

lpm = smf.ols(
    "converted ~ treatment * is_new",
    data=user_data,
).fit(cov_type="HC3")

lpm_params = lpm.params
lpm_ci = lpm.conf_int(alpha=0.05)

assert np.isclose(lpm_params["Intercept"], 0.30, atol=1e-10)
assert np.isclose(lpm_params["treatment"], 0.01, atol=1e-10)
assert np.isclose(lpm_params["is_new"], -0.20, atol=1e-10)
assert np.isclose(
    lpm_params["treatment:is_new"], interaction_rd,
    atol=1e-10,
)

print(lpm.summary())
print(
    "LPM interaction RD in pp:",
    100 * lpm_params["treatment:is_new"],
)
print(
    "HC3 interaction CI in pp:",
    100 * lpm_ci.loc["treatment:is_new"].to_numpy(),
)
~~~

Do mô hình có đúng **bốn ô với tương tác đầy đủ**, các dự báo nhóm khớp tỷ lệ của bốn ô. Hệ số `treatment:is_new` là **+0,03** trên thang xác suất, tương ứng **+3 pp**. HC3 là cách xử lý heteroskedasticity cho suy luận OLS theo giả định các khách độc lập, **không phải phép sửa nhân quả hoặc giải pháp cho cluster-randomized data**.

### Ô 8 — Logistic GLM: tương tác trên thang log-odds

~~~python
import statsmodels.api as sm

logistic = smf.glm(
    "converted ~ treatment * is_new",
    data=user_data,
    family=sm.families.Binomial(),
).fit()

p_nc = float(rate.loc["new", "control"])
p_nt = float(rate.loc["new", "treatment"])
p_rc = float(rate.loc["returning", "control"])
p_rt = float(rate.loc["returning", "treatment"])

or_new = (
    (p_nt / (1 - p_nt))
    / (p_nc / (1 - p_nc))
)
or_returning = (
    (p_rt / (1 - p_rt))
    / (p_rc / (1 - p_rc))
)
ratio_odds_ratios = or_new / or_returning

logit_interaction = float(
    logistic.params["treatment:is_new"]
)
p_logit_interaction = float(
    logistic.pvalues["treatment:is_new"]
)

assert np.isclose(or_new, 1.4651162791)
assert np.isclose(or_returning, 1.0483091787)
assert np.isclose(
    logit_interaction, np.log(ratio_odds_ratios),
    atol=1e-6,
)

print("OR new:", round(or_new, 4))
print("OR returning:", round(or_returning, 4))
print("Ratio ORs:", round(ratio_odds_ratios, 4))
print("Logit interaction:", round(logit_interaction, 4))
print("Logit interaction Wald p:",
      round(p_logit_interaction, 4))
print("RD interaction Wald p:", round(p_interaction, 4))
~~~

Trong bộ dữ liệu này **hai p-value interaction có thể cho hai quyết định kiểm định khác nhau** vì null khác nhau theo thang đo. Không chọn kết quả logistic có p nhỏ hơn rồi quảng bá “new thực sự hưởng lợi hơn” trong khi câu hỏi kinh tế đã được chốt là **chênh tác động theo pp**.

### Ô 9 — Chuẩn hóa hiệu ứng theo cơ cấu population đích

~~~python
# Phân phối population đích GIẢ ĐỊNH: 70% new, 30% returning.
target_weights = pd.Series({
    "new": 0.70,
    "returning": 0.30,
})

assert np.isclose(target_weights.sum(), 1)
assert (target_weights >= 0).all()

target_rd = float(
    (target_weights * effects["rd"]).sum()
)
target_rd_se = float(np.sqrt(
    ((target_weights * effects["se_rd"])**2).sum()
))
target_rd_ci = (
    target_rd - zcrit * target_rd_se,
    target_rd + zcrit * target_rd_se,
)

assert np.isclose(target_rd, 0.031)
assert target_rd_ci[0] < target_rd < target_rd_ci[1]

print("Observed-test overall RD (pp):", 100 * overall_rd)
print("Target-mix standardized RD (pp):", 100 * target_rd)
print("Approx. target-mix CI (pp):",
      100 * np.asarray(target_rd_ci))
~~~

Khoảng xấp xỉ ở đây xem **trọng số 70/30 cố định và đã biết**, bỏ qua bất định khi ước lượng cơ cấu đích và khả năng effect khác ở khách mới của tương lai. Nếu population đích khác điều kiện thí nghiệm, phải kiểm tra khả năng suy rộng, overlap và effect modifiers chưa mô hình hóa.

### Ô 10 — Guardrail crash trên toàn mẫu và từng nhóm

~~~python
crash_rollup = (
    cells.groupby("variant")[["n_crashed", "n_assigned"]]
    .sum()
    .reindex(["control", "treatment"])
)
crash_rollup["crash_rate"] = (
    crash_rollup["n_crashed"]
    / crash_rollup["n_assigned"]
)

crash_gap = float(
    crash_rollup.loc["treatment", "crash_rate"]
    - crash_rollup.loc["control", "crash_rate"]
)

crash_by_group = (
    cells.pivot(index="segment", columns="variant",
                values="crash_rate")
    .reindex(order)
)

assert np.isclose(
    crash_rollup.loc["control", "crash_rate"], 0.0135
)
assert np.isclose(
    crash_rollup.loc["treatment", "crash_rate"], 0.01825
)
assert np.isclose(crash_gap, 0.00475)

print(crash_rollup.round(5).to_string())
print(crash_by_group.round(5).to_string())
print("Crash difference T-C (pp):", round(100 * crash_gap, 3))
~~~

Chênh crash **+0,475 pp** có chiều bất lợi. Để quyết định an toàn cần kiểm tra **mức nghiêm trọng, CI/giới hạn chấp nhận, tracking loss và guardrail policy**, không chỉ số điểm. Heterogeneity conversion có thể không đáng áp dụng nếu một phân khúc bị tác hại kỹ thuật lớn.

### Ô 11 — Minh họa multiplicity khi kiểm định cả ba câu hỏi

~~~python
from statsmodels.stats.multitest import multipletests

# Đây là MỘT FAMILY MINH HỌA nếu cả 3 kiểm định
# được coi là 3 claims khẳng định cùng lúc.
hypotheses = pd.DataFrame({
    "hypothesis": [
        "new_effect_equals_0",
        "returning_effect_equals_0",
        "rd_interaction_equals_0",
    ],
    "p_raw": [
        float(effects.loc["new", "p_wald_two_sided"]),
        float(effects.loc["returning", "p_wald_two_sided"]),
        p_interaction,
    ],
})

reject_holm, p_holm, _, _ = multipletests(
    hypotheses["p_raw"].to_numpy(),
    alpha=0.05,
    method="holm",
)

hypotheses["p_holm"] = p_holm
hypotheses["reject_holm_0_05"] = reject_holm

assert hypotheses.shape == (3, 4)
assert hypotheses["p_holm"].between(0, 1).all()
assert (
    hypotheses["p_holm"] >= hypotheses["p_raw"]
).all()

print(hypotheses.round(5).to_string(index=False))
~~~

Nếu **interaction là một giả thuyết primary duy nhất được chốt trước**, cách phân bổ alpha có thể khác. Bảng Holm này **không biến mọi phép phân tích hậu nghiệm thành khẳng định hợp lệ**, chỉ minh họa điều chỉnh family nếu ba kiểm định đã được xác định là ba claims chung.

### Ô 12 — Xấp xỉ cỡ mẫu riêng cho interaction

~~~python
p_list = np.array([p_nc, p_nt, p_rc, p_rt])
interaction_mde = 0.03
alpha = 0.05
target_power = 0.80

z_alpha = float(norm.ppf(1 - alpha / 2))
z_power = float(norm.ppf(target_power))

variance_sum = float(np.sum(p_list * (1 - p_list)))
n_per_cell_approx = (
    ((z_alpha + z_power)**2)
    * variance_sum / interaction_mde**2
)
total_n_approx = 4 * np.ceil(n_per_cell_approx)

assert np.isclose(variance_sum, 0.6343)
assert 5500 < n_per_cell_approx < 5600
assert total_n_approx > 20_000

print("Approximate n per cell:",
      int(np.ceil(n_per_cell_approx)))
print("Approximate total users:",
      int(total_n_approx))
~~~

Kết quả chỉ là **planning approximation**, không phải power chính xác của một sequential/clustered/multiplicity design. Cỡ mẫu nên được xác nhận bằng mô phỏng hoặc phần mềm power phù hợp với thiết kế thực và rủi ro quyết định.

### Ô 13 — Mô phỏng kiểm định interaction dưới null và alternative

~~~python
rng_sim = np.random.default_rng(42026)
N_SIM = 4000
N_PER_CELL = 2000

def simulate_interaction_rejection_rates(
    p_new_c, p_new_t, p_ret_c, p_ret_t,
):
    # Mỗi hàng là một thí nghiệm 4 ô độc lập.
    counts = rng_sim.binomial(
        N_PER_CELL,
        np.array([p_new_c, p_new_t, p_ret_c, p_ret_t]),
        size=(N_SIM, 4),
    )
    rates = counts / N_PER_CELL

    d_new = rates[:, 1] - rates[:, 0]
    d_ret = rates[:, 3] - rates[:, 2]
    contrast = d_new - d_ret

    se = np.sqrt(
        np.sum(
            rates * (1 - rates) / N_PER_CELL,
            axis=1,
        )
    )
    z = contrast / se
    p = 2 * norm.sf(np.abs(z))
    return float((p < 0.05).mean())

# H0 interaction RD=0 vì cả hai nhóm có effect +2 pp.
type1_rate_estimate = simulate_interaction_rejection_rates(
    0.10, 0.12, 0.30, 0.32,
)

# Alternative: effect new +4 pp, returning +1 pp.
power_rate_estimate = simulate_interaction_rejection_rates(
    0.10, 0.14, 0.30, 0.31,
)

assert 0 <= type1_rate_estimate <= 1
assert 0 <= power_rate_estimate <= 1

print("Estimated type-I rate under RD-interaction H0:",
      type1_rate_estimate)
print("Estimated power under 3pp interaction:",
      power_rate_estimate)
~~~

Mục tiêu là thấy **power của interaction** khi mỗi ô chỉ có 2.000 khách và so với null đúng định nghĩa “hai risk differences bằng nhau”, **không phải** null “không treatment effect ở mọi nhóm”. Đây là mô phỏng Monte Carlo với giả định Bernoulli độc lập, không có cluster, thời gian hay mất event; kết quả cụ thể dao động theo seed/số lượt mô phỏng.

### Ô 14 — Minh họa rủi ro điều kiện hóa trên exposure

~~~python
# CƠ CHẾ GIẢ ĐỊNH CÓ CHỦ ĐÍCH tạo selection:
# khách có xu hướng converted được gán xác suất exposure cao hơn,
# còn variant cũng ảnh hưởng xác suất exposure.
# Đây không phải mô phỏng thứ tự nhân quả ngoài đời.
rng_select = np.random.default_rng(9026)

exposure_probability = (
    np.where(user_data["converted"].to_numpy() == 1,
             0.95, 0.60)
    - 0.05 * user_data["treatment"].to_numpy()
)
user_data["exposed_demo"] = (
    rng_select.random(len(user_data)) < exposure_probability
)

exposed_subset = (
    user_data.loc[user_data["exposed_demo"]]
    .groupby(["segment", "variant"])["converted"]
    .agg(["mean", "size"])
    .reset_index()
)

exposed_wide = exposed_subset.pivot(
    index="segment", columns="variant", values="mean"
).reindex(order)

exposed_rd = (
    exposed_wide["treatment"] - exposed_wide["control"]
)

assert user_data["exposed_demo"].isin([True, False]).all()
assert exposed_subset["size"].gt(0).all()
assert exposed_rd.notna().all()

print(exposed_subset.round(4).to_string(index=False))
print("ITT RD by segment:", effects["rd"].to_dict())
print("Exposed-only RD (diagnostic; not causal):",
      exposed_rd.round(4).to_dict())
~~~

Trong dữ liệu thật, exposure là biến **sau assignment**, chịu ảnh hưởng bởi cơ chế delivery và hành vi khách. Ví dụ cố ý tạo selection để thấy các tỷ lệ exposed-only có thể khác ITT. **Không dùng mô phỏng này làm ước lượng hiệu ứng của exposure**; giữ phân tích chính trên cohort đã randomize.

### Ô 15 — Biểu đồ CI cho effect nhóm và interaction

~~~python
import matplotlib.pyplot as plt

estimate_pp = np.array([
    100 * rd_new,
    100 * rd_returning,
    100 * interaction_rd,
])
lower_pp = np.array([
    100 * float(effects.loc["new", "ci_lower"]),
    100 * float(effects.loc["returning", "ci_lower"]),
    100 * interaction_ci[0],
])
upper_pp = np.array([
    100 * float(effects.loc["new", "ci_upper"]),
    100 * float(effects.loc["returning", "ci_upper"]),
    100 * interaction_ci[1],
])

horizontal_errors = np.vstack([
    estimate_pp - lower_pp,
    upper_pp - estimate_pp,
])

fig, ax = plt.subplots(figsize=(9, 4))
ypos = np.arange(3)
ax.errorbar(
    estimate_pp, ypos, xerr=horizontal_errors,
    fmt="o", capsize=4,
)
ax.axvline(0, linestyle="--")
ax.set_yticks(ypos)
ax.set_yticklabels([
    "ITT effect: new",
    "ITT effect: returning",
    "Interaction: new minus returning",
])
ax.set_xlabel("Effect on risk-difference scale (percentage points)")
ax.set_title("Approximate 95% Wald intervals")
ax.invert_yaxis()
plt.tight_layout()
plt.show()
~~~

Đọc **dòng interaction** để trả lời liệu hiệu ứng khác nhau giữa hai nhóm, thay vì nhìn một dòng có CI không chứa 0 và một dòng chứa 0. Các khoảng ở đây chưa điều chỉnh cho family nhiều giả thuyết và dựa trên xấp xỉ Wald với các đơn vị độc lập.

### Ô 16 — Bảng bàn giao đúng estimand và cảnh báo

~~~python
margin_vnd = 200_000
rollout_users = 10_000
incremental_cost_vnd = 30_000_000
break_even_rd = (
    incremental_cost_vnd / (rollout_users * margin_vnd)
)
target_net_point = (
    rollout_users * margin_vnd * target_rd
    - incremental_cost_vnd
)

assert np.isclose(break_even_rd, 0.015)
assert np.isclose(target_net_point, 32_000_000)

handoff = pd.DataFrame([{
    "experiment_id": "booking_confirmation_interaction_demo",
    "population": "pre-assignment new/returning",
    "n_assigned": len(user_data),
    "subgroup_definition": "prior confirmed booking history",
    "overall_itt_rd_pp": 100 * overall_rd,
    "rd_new_pp": 100 * rd_new,
    "rd_returning_pp": 100 * rd_returning,
    "rd_interaction_pp": 100 * interaction_rd,
    "interaction_ci_lower_pp": 100 * interaction_ci[0],
    "interaction_ci_upper_pp": 100 * interaction_ci[1],
    "interaction_p_wald": p_interaction,
    "interaction_scale": "additive risk difference",
    "target_mix_new": float(target_weights["new"]),
    "target_weighted_rd_pp": 100 * target_rd,
    "crash_gap_pp": 100 * crash_gap,
    "heterogeneity_confirmed_at_0_05": bool(
        p_interaction < 0.05
    ),
}])

assert handoff.shape == (1, 16)
assert handoff.loc[0, "n_assigned"] == 8000
assert np.isclose(handoff.loc[0, "rd_interaction_pp"], 3.0)
assert not handoff.loc[0, "heterogeneity_confirmed_at_0_05"]

print(handoff.round(4).to_string(index=False))
print("Break-even RD (pp):", 100 * break_even_rd)
print("Target-mix point scenario net VND:", target_net_point)
~~~

**Bàn giao production cần bổ sung:** tiêu chí eligibility, thiết kế randomization/stratification, cutoff outcome, số lần nhìn, SRM theo nhóm, tracking QA, cluster structure, danh sách interaction đã thử, phương pháp correction, confidence intervals đã chọn, guardrails và các giả định kinh tế. Không biến cột `heterogeneity_confirmed_at_0_05=False` thành “không có heterogeneity”; nó chỉ cho biết **không vượt một tiêu chí kiểm định cụ thể**.

## 13. Các phương án nâng cao khi có nhiều nhóm hoặc biến liên tục

### 13.1. Nhiều hơn hai phân khúc

Nếu có \(K>2\) nhóm, chọn một nhóm tham chiếu và thêm các tương tác treatment×dummy cho những nhóm còn lại. Muốn kiểm tra **“mọi hiệu ứng nhóm bằng nhau”**, có thể dùng **joint Wald/F test** cho toàn bộ hệ số tương tác tương ứng, thay vì chạy hàng chục p-value riêng rồi kết luận dựa trên một kết quả thuận lợi.

Nếu joint test cho thấy khác biệt, mới chuyển sang các tương phản **đã xác định** giữa nhóm, kèm kiểm soát multiple comparisons. Việc có một tương tác không chứng minh tất cả các cặp nhóm đều khác nhau.

### 13.2. Moderator liên tục

Với thời gian gắn bó trước thí nghiệm \(G\) đo bằng **tháng**, mô hình có thể:

\[
E[Y\mid T,G]
=\beta_0+\beta_T T+\beta_G G+\beta_I TG.
\]

Khi đó hiệu ứng treatment có điều kiện:

\[
\Delta(G)=\beta_T+\beta_I G.
\]

\(\beta_I\) là **thay đổi hiệu ứng treatment theo một đơn vị \(G\)** trong mô hình tuyến tính. Không cần tùy tiện chia một biến liên tục thành 10 nhóm để tìm nhóm thắng; việc chia ngưỡng sau khi xem dữ liệu có thể lãng phí thông tin và gây multiple testing. Nếu quan hệ phi tuyến, cân nhắc spline/tương tác linh hoạt được chốt trước.

### 13.3. Partial pooling khi phân khúc nhỏ

Với hàng chục thành phố/loại khách, nhiều RD nhóm rất nhiễu. Mô hình **hierarchical/partial pooling** có thể dùng cấu trúc chung để **co các ước lượng nhóm ít dữ liệu** về một phân phối chung, giảm các kết quả cực đoan do chọn mẫu nhỏ.

Tuy nhiên:

- lựa chọn prior, cấu trúc mô hình và exchangeability phải được giải thích;
- cần diagnostics và posterior predictive checks nếu dùng Bayes;
- mô hình hóa tốt không tự khôi phục causal identification khi phân khúc là biến hậu treatment;
- kết quả từ việc khám phá heterogeneity trên cùng dữ liệu cần được xác nhận.

### 13.4. Uplift model và CATE machine learning

Các phương pháp CATE/causal forest có thể khám phá heterogeneity phức tạp hơn tuyến tính. Nhưng cần:

- assignment ngẫu nhiên hoặc giả định nhận diện rõ;
- sample đủ lớn để tránh overfitting vào noise;
- **sample splitting/cross-fitting** phù hợp;
- đánh giá **policy value trên dữ liệu độc lập**;
- không lấy subgroup được thuật toán chọn rồi dùng lại chính p-value thông thường như thể nhóm đó đã được chốt trước.

**Có khác biệt CATE dự báo không đồng nghĩa một chính sách targeting đã tăng lợi nhuận**, vì còn chi phí, guardrail, fairness và thay đổi population.

## 14. Những lỗi thường gặp

| Sai lầm | Vấn đề | Cách xử lý |
| --- | --- | --- |
| “New p<0,05, returning p>0,05 nên tác động khác nhau” | So hai mức significance khác kiểm định hiệu của effects | Kiểm định **interaction** |
| Không nêu thang interaction | RD, RR, OR có thể cho kết luận khác | Chốt thang theo estimand/business |
| Lấy logistic interaction 0,335 đọc là +33,5 pp | Hệ số log-odds không phải xác suất | Biến đổi dự báo sang risk/pp |
| Chỉ báo tác động new +4 pp, bỏ returning +1 pp và CI | Selective reporting | Báo đầy đủ bốn ô và tương tác |
| Phân nhóm theo “đã click” sau assignment | Conditioning on post-treatment variable | Dùng moderator tiền assignment |
| Dùng exposure subset thay ITT | Có thể selection bias | Giữ eligible assigned cohort |
| Chạy hàng trăm tương tác rồi chọn p nhỏ | Multiple testing/data dredging | Pre-specify, correction, holdout |
| Không tính power riêng cho interaction | Dễ gọi p lớn là “không có heterogeneity” | MDE/power cho difference-of-effects |
| Dùng số event làm n độc lập | Pseudoreplication | Đúng randomization unit |
| Outcome mới 2 ngày bị gán conversion 7d=0 | Chưa đủ maturity, bias | Cutoff/watermark đồng nhất |
| Dữ liệu test có mix 50/50 nhưng rollout mix 70/30 | ATE không tự suy rộng | Standardization và kiểm tra transportability |
| Đọc riêng CI của từng nhóm mà không tính CI hiệu của effects | Không có độ bất định trực tiếp cho tương tác | CI của contrast |
| Thấy logit interaction significant rồi coi RD cũng significant | Hai null khác thang | Báo rõ mô hình/thang/ước lượng |
| Sử dụng HC3 để giải quyết cluster experiment | HC3 không tự sửa within-cluster dependence | Cluster-level inference phù hợp |
| Chỉ tối đa conversion mà bỏ guardrail | Rủi ro crash/lỗi/chi phí | Báo primary + guardrails |
| Xem nhiều lần rồi dừng ở interaction p<0,05 | Optional stopping làm sai alpha fixed-horizon | Sequential/alpha-spending/always-valid được thiết kế |
| Chọn nhóm rollout dựa trên ước lượng điểm lớn nhất | Winner's curse và regression to mean | Xem CI/power/value, xác nhận ngoài mẫu |
| Gọi p>0,05 là “hai nhóm giống nhau” | Không bác bỏ khác không phải chứng minh tương đương | CI/equivalence design nếu mục tiêu là đồng nhất |
| Tính ROI từ RD điểm mà quên chi phí/cancellation | Giá trị kinh tế có thể sai | Sensitivity cost/margin/cannibalization |
| Không lưu định nghĩa phân khúc pre | Khó tái lập và có thể lộ post-treatment selection | Version segmentation và dữ liệu tại assignment |

## 15. Bài tập thực hành

**Bài 1 — Bốn tỷ lệ.** Từ 2.000 khách mỗi ô, new control 200 confirmed, new treatment 280; returning control 600, returning treatment 620. Tính bốn tỷ lệ và tác động T−C trong từng nhóm.

**Bài 2 — Interaction.** Tính interaction new−returning trên thang **risk difference**. Nêu đơn vị, viết đúng null và alternative cho kiểm định dị biệt tác động.

**Bài 3 — Lỗi suy luận.** Vì sao một p-value riêng cho effect new nhỏ còn p-value effect returning lớn **không** chứng minh treatment có hiệu ứng khác nhau giữa nhóm? Phép kiểm định nào cần làm?

**Bài 4 — SE của interaction.** Với \(p_{Cn}=0{,}10, p_{Tn}=0{,}14, p_{Cr}=0{,}30, p_{Tr}=0{,}31\), mỗi ô \(n=2000\), tính \(\widehat{SE}(\hat\delta_I)\), z hai phía và CI 95% bằng Wald.

**Bài 5 — Đọc CI.** CI 95% cho interaction khoảng [−0,49; +6,49] pp. Có thể kết luận treatment **không khác nhau giữa nhóm** không? Có thể kết luận chắc new hưởng lợi nhiều hơn không?

**Bài 6 — LPM.** Với mô hình \(E[Y]=\beta_0+\beta_T T+\beta_G G+\beta_I TG\), \(G=1\) cho new, hãy tìm \(\beta_0,\beta_T,\beta_G,\beta_I\) từ bốn tỷ lệ trong bài.

**Bài 7 — Logistic vs RD.** Tính odds ratio treatment trong từng nhóm và tỷ số ORs. Vì sao interaction trên log-odds có thể cho p-value khác interaction trên RD, ngay trên cùng dữ liệu?

**Bài 8 — Phân khúc trước/sau.** Chỉ ra phân khúc nào an toàn hơn cho CATE: (a) khách có booking lịch sử trước assignment, (b) khách click nút trong kỳ treatment, (c) khách đã exposure, (d) vùng địa lý tại assignment. Giải thích.

**Bài 9 — Standardization.** Với effect new +4 pp và returning +1 pp, tính ATE chuẩn hóa khi target có 70% new, 30% returning. So với overall ATE của test có mix 50/50.

**Bài 10 — Multiplicity.** Analyst thử 20 ngưỡng tenure, 5 nền tảng, 4 định nghĩa outcome rồi báo interaction có p nhỏ nhất. Có các rủi ro gì? Đề xuất quy trình exploratory và confirmatory.

**Bài 11 — Power.** Giải thích vì sao cần power riêng cho interaction. Với n≈5.532 khách/ô cho MDE 3 pp (theo công thức xấp xỉ), tổng số khách gần bao nhiêu? Nó so với 8.000 trong ví dụ ra sao?

**Bài 12 — Guardrail.** Crash control 54/4000, treatment 73/4000. Tính tỷ lệ và chênh pp. Có nên dựa duy nhất vào conversion effect new +4 pp để quyết định rollout không?

**Bài 13 — Cluster-randomization.** Nếu quận, chứ không phải khách, được randomize; mỗi quận có 1.000 khách, có thể xem 8.000 khách là 8.000 đơn vị randomization độc lập không? Cần điều chỉnh suy luận thế nào?

**Bài 14 — Nhóm có baseline khác.** New baseline 10%, returning baseline 30%. Nếu treatment tạo cùng odds ratio ở hai nhóm thì RD có bắt buộc bằng nhau không? Nếu treatment tạo cùng RD, OR có bắt buộc bằng nhau không?

**Bài 15 — Câu hỏi triển khai.** Với 10.000 khách đích, lãi đóng góp 200.000 VND/converted thêm, chi phí 30 triệu VND, tính ngưỡng hòa vốn theo RD và lợi ích ròng **điểm** của target mix 70/30. Liệt kê ít nhất ba bất định/giới hạn.

**Bài 16 — Viết kết luận.** Soạn một đoạn 5–7 câu cho quản lý có overall +2,50 pp, new +4,00 pp, returning +1,00 pp, interaction +3,00 pp với CI/p, cảnh báo về phân tích nhóm, crash và bước tiếp theo. Không nói rằng p≈0,092 chứng minh hai nhóm bằng nhau.

### Đáp án tự đối chiếu

1. **Bài 1:** New C 10%, T 14% → **+4,00 pp**. Returning C 30%, T 31% → **+1,00 pp**.
2. **Bài 2:** \(\hat\delta_I=(14-10)-(31-30)=\boxed{+3{,}00\text{ pp}}\). \(H_0:\Delta_{\mathrm{new}}=\Delta_{\mathrm{returning}}\); \(H_1:\Delta_{\mathrm{new}}\ne\Delta_{\mathrm{returning}}\) trên **thang cộng của tỷ lệ**.
3. **Bài 3:** Hai kiểm định riêng so từng effect với **0**, còn câu hỏi heterogeneity cần **so hai effects với nhau**. Dùng kiểm định hệ số tương tác hoặc contrast \(\hat\Delta_{\mathrm{new}}-\hat\Delta_{\mathrm{returning}}\).
4. **Bài 4:** \(SE_{\mathrm{new}}\approx0{,}01026\), \(SE_{\mathrm{returning}}\approx0{,}01456\); \(SE_I\approx\boxed{0{,}01781}\), \(z\approx1{,}685\), p hai phía≈**0,092**, CI≈**[−0,49; +6,49] pp**.
5. **Bài 5:** **Không thể** kết luận bằng nhau hoặc chắc chắn new tốt hơn; CI còn bao gồm 0 và các khác biệt effect lớn theo hướng dương. “Không đủ bằng chứng khác nhau ở 5%” là diễn giải đúng hơn.
6. **Bài 6:** \(\beta_0=0{,}30\); \(\beta_T=0{,}01\); \(\beta_G=0{,}10-0{,}30=-0{,}20\); \(\beta_I=0{,}03\). Đơn vị \(\beta_T,\beta_I\) là **xác suất**, nhân 100 để ra pp.
7. **Bài 7:** OR new≈**1,4651**, returning≈**1,0483**, tỷ số OR≈**1,3976**, log tương tác≈0,3348. **Không có interaction theo OR** và **không có interaction theo RD** là hai null khác nhau với baseline 10%/30%.
8. **Bài 8:** (a), (d) là biến **trước assignment** nếu định nghĩa ổn định và được phép sử dụng. (b), (c) xảy ra sau assignment, có thể bị treatment ảnh hưởng và tạo post-treatment selection nếu condition vào.
9. **Bài 9:** Target ATE \(0{,}7\times4+0{,}3\times1=\boxed{3{,}10\text{ pp}}\); overall trong sample mix 50/50 là **2,50 pp**. Cần transportability và rule phân khúc giống nhau.
10. **Bài 10:** Multiple testing, winner's curse, selective reporting và overfitting subgroup. Pre-specify, báo toàn bộ phân tích exploratory, điều chỉnh multiplicity phù hợp và dùng thử nghiệm độc lập để xác nhận.
11. **Bài 11:** Interaction là **hiệu hai effects**, nên SE lớn hơn và mỗi ô nhỏ. \(4\times5532\approx\boxed{22.128}\) khách, hơn 2,7 lần mẫu minh họa 8.000; chỉ là xấp xỉ khi các giả định hợp lệ.
12. **Bài 12:** Crash C \(54/4000=1{,}35\%\); T \(73/4000=1{,}825\%\), chênh **+0,475 pp**. Không; phải xét an toàn, độ bất định, tính nghiêm trọng và khả năng suy rộng.
13. **Bài 13:** **Không.** Đơn vị phân bổ là quận; khách trong quận có thể tương quan và số cụm mới quyết định nhiều phần của inference. Dùng phương pháp theo **cluster**, cân nhắc số cụm ít và power tương tác theo cluster.
14. **Bài 14:** **Không** trong cả hai chiều. Vì baseline khác, cùng OR có thể tạo RD khác, và cùng RD có thể tạo OR khác. Phải chốt thang đo theo business estimand.
15. **Bài 15:** \(\Delta^*=30.000.000/(10.000\times200.000)=\boxed{1{,}50\text{ pp}}\). Target RD 3,10 pp → net điểm \(10.000\times200.000\times0{,}031-30.000.000=\boxed{+32.000.000\text{ VND}}\). Chưa gồm CI hiệu ứng, cost/margin uncertainty, drift, cannibalization, guardrail.
16. **Bài 16:** Có thể viết: “Trong bảng thí nghiệm giả định 8.000 khách được phân theo trạng thái trước assignment, ITT conversion treatment cao hơn control **+2,50 pp** toàn mẫu. Effect new là **+4,00 pp**, returning **+1,00 pp**. Interaction trên RD new−returning ước lượng **+3,00 pp** với CI Wald 95% **[−0,49; +6,49] pp**, p hai phía≈**0,092**. Vì vậy chưa đủ bằng chứng ở mức 5% cho khác biệt effects, không chứng minh chúng bằng nhau. Tỷ lệ khách crash tăng **+0,475 pp** trong dữ liệu minh họa, cần điều tra guardrail và tracking. Trước rollout theo phân khúc, cần power phù hợp hoặc thí nghiệm xác nhận, cùng kiểm tra target mix và giá trị kinh tế.” Không coi đây là kết quả sản phẩm thật.

## 16. Checklist trước khi kết luận heterogeneity

- [ ] Đã chốt **câu hỏi nhân quả**, estimator và thang interaction chính (RD, RR, OR hay metric khác).
- [ ] Moderator/segment định nghĩa từ **thông tin trước assignment**, không dựa vào click, exposure hoặc outcome hậu can thiệp.
- [ ] Randomization unit, ratio, experiment version, eligibility và chống đổi variant được kiểm tra.
- [ ] Outcome 7 ngày đã mature, event-time/cutoff/late events/chống trùng được đối soát.
- [ ] Phân tích primary giữ đúng **ITT assigned cohort**; không lọc exposed-only.
- [ ] Có bảng **n, conversions, tỷ lệ** ở mọi ô segment×arm, khớp tổng toàn mẫu.
- [ ] Đã kiểm tra **SRM trên assignment** và nguyên nhân thiếu dữ liệu/mất phiên bản tracking theo nhóm.
- [ ] Đã tính **effect trong từng nhóm** và **kiểm định interaction trực tiếp**, không suy luận từ so p-value riêng.
- [ ] Có ước lượng, SE/CI/p-value interaction trên **đúng thang đo đã chốt** và đúng randomization unit.
- [ ] Nếu dùng logistic, phân biệt log-odds/OR với RD/pp và khả năng non-collapsibility.
- [ ] Đã lập kế hoạch **MDE/power riêng cho interaction**, không dùng cỡ mẫu overall thay thế.
- [ ] Số hypothesis, family, multiplicity và lịch nhìn/dừng đã được pre-specify hoặc ghi rõ exploratory.
- [ ] Nếu phân khúc nhỏ hoặc nhiều biến, có kiểm tra overfitting, partial pooling hoặc validation khi thích hợp.
- [ ] Có báo **ATE overall**, CATE theo nhóm, interaction và cơ cấu population đích; không chọn riêng số đẹp.
- [ ] Đã kiểm tra **guardrail** theo nhóm và tổng, cùng các giả định chi phí/lãi biên.
- [ ] Nếu targeting theo nhóm, có đánh giá **policy value**, tính công bằng và tác hại ngoài mẫu.
- [ ] Kết luận tránh “không có khác biệt” khi chỉ có p>0,05; có kế hoạch bổ sung mẫu/xác nhận khi cần.
- [ ] Tài liệu bàn giao chứa phiên bản dữ liệu/mã, seed, định nghĩa subgroup, cutoff và nguồn mọi giả định.

## Ghi nhớ

- **Kiểm định tương tác** trả lời “effects khác nhau giữa nhóm hay không”, không phải “nhóm nào có p-value nhỏ”.
- **New +4 pp, returning +1 pp** cho interaction ước lượng **+3 pp**; nhưng CI Wald 95% **[−0,49; +6,49] pp** và p≈0,092 **chưa cho bằng chứng khác biệt effects ở 5%** trên thang RD.
- **“Có ý nghĩa ở một nhóm, không có ý nghĩa ở nhóm kia” không đồng nghĩa “hai nhóm khác nhau có ý nghĩa”.**
- **Thang đo quyết định null:** risk difference, risk ratio và odds ratio có các định nghĩa interaction khác nhau. Hệ số logit không phải tăng điểm phần trăm.
- **Moderator phải là biến tiền assignment** nếu muốn so hiệu ứng causal theo subgroup với nền tảng randomization; conditioning on exposure/click có thể tạo bias.
- **Power của interaction thường thấp hơn power của overall effect**; p không nhỏ không chứng minh đồng nhất.
- **Target mix có thể đổi overall ATE** dù các CATE không đổi; việc ngoại suy cần giả định rõ.
- **Guardrail, chi phí, khả năng suy rộng và multiplicity** quan trọng như chính bảng conversion khi quyết định rollout.

Tư duy **“chốt moderator và thang đo trước → bảo toàn randomization/ITT → tính đủ bốn ô → kiểm định hiệu của hai effects → kiểm tra CI, power và multiple testing → đánh giá target mix, guardrail và giá trị kinh tế → báo giới hạn”** giúp người làm DATA_ANALYTICS nhận diện dị biệt tác động thật sự mà không biến một p-value thuận lợi ở một phân khúc thành bằng chứng sai lệch về hiệu quả thử nghiệm.
