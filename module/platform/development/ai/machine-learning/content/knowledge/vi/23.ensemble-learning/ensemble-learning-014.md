# Đánh giá cách chọn nhóm nhận can thiệp bằng đường cong uplift trên tập kiểm thử độc lập và báo cáo độ bất định

## Mục tiêu học tập

Trong chương **Mô hình tổ hợp** của module **AI_MACHINE_LEARNING**, nhiều bài toán không chỉ hỏi ai có khả năng phản hồi cao, mà cần biết **ai sẽ phản hồi thêm nhờ được can thiệp**. Ví dụ, một chương trình ưu đãi có thể khiến một số khách hàng mua hàng, nhưng những khách hàng khác vốn đã định mua dù không nhận ưu đãi. Uplift modeling tập trung ước lượng phần thay đổi do can thiệp tạo ra.

Sau bài học, bạn có thể:

1. Phân biệt xác suất phản hồi dưới treatment với uplift (tác động gia tăng do treatment).
2. Giải thích potential outcomes, average treatment effect (ATE) và conditional average treatment effect (CATE).
3. Xây dựng điểm uplift và xếp hạng đối tượng theo lợi ích gia tăng dự kiến.
4. Đọc đường cong uplift, cumulative gain, AUUC và Qini theo một quy ước được xác định rõ.
5. Đánh giá chính sách chọn nhóm can thiệp trên **tập kiểm thử độc lập** có phân bổ treatment/control phù hợp.
6. Tính incremental gain hoặc policy value và đưa chi phí can thiệp vào quy tắc lựa chọn.
7. Báo cáo khoảng tin cậy, độ bất định theo nhóm và hạn chế do cỡ mẫu nhỏ.
8. Nhận diện vì sao so sánh phản hồi thô trên dữ liệu quan sát có thể bị nhiễu bởi confounding.
9. Dùng Python để tạo uplift curve, bootstrap confidence interval và đánh giá một chính sách targeting.

**Nguyên tắc cốt lõi:** Một mô hình uplift tốt cần xếp hạng đúng những người được hưởng lợi nhiều hơn từ can thiệp. Đường cong uplift phải được tính trên dữ liệu có kết quả treatment/control độc lập với quá trình huấn luyện và lựa chọn mô hình. Báo cáo cần thể hiện cả mức lợi ích ước lượng lẫn độ bất định của nó.

## 1. Bài toán chọn nhóm nhận can thiệp

### 1.1. Dự đoán phản hồi không giống dự đoán uplift

Giả sử một doanh nghiệp có ngân sách gửi mã giảm giá cho 20% khách hàng. Một mô hình dự đoán xác suất mua hàng có thể chọn những khách hàng dễ mua nhất.

Nhưng một khách hàng có xác suất mua cao có thể vốn đã định mua mà không cần mã giảm giá. Nếu gửi ưu đãi cho họ, doanh nghiệp có thể chỉ giảm doanh thu biên mà không tạo thêm đơn hàng.

Một khách hàng khác có xác suất mua tự nhiên thấp hơn nhưng lại phản ứng mạnh với ưu đãi. Nhóm này có thể tạo ra nhiều đơn hàng gia tăng hơn.

Cần phân biệt:

- **Response propensity:** xác suất một người phản hồi khi nhận can thiệp, ví dụ $P(Y=1\mid T=1,X)$.
- **Uplift:** phần thay đổi xác suất phản hồi do can thiệp, ví dụ $P(Y=1\mid T=1,X)-P(Y=1\mid T=0,X)$ trong bối cảnh nhân quả phù hợp.

Mục tiêu chọn nhóm là tìm người có **lợi ích gia tăng** cao, không nhất thiết là người có xác suất phản hồi dưới treatment cao nhất.

### 1.2. Ví dụ trực giác

| Nhóm khách hàng | Xác suất mua khi không ưu đãi | Xác suất mua khi có ưu đãi | Uplift |
| --- | ---: | ---: | ---: |
| A: vốn đã muốn mua | 0,85 | 0,90 | +0,05 |
| B: nhạy với ưu đãi | 0,10 | 0,45 | +0,35 |
| C: không quan tâm | 0,15 | 0,16 | +0,01 |
| D: phản ứng tiêu cực | 0,40 | 0,25 | -0,15 |

Nếu chỉ xếp theo xác suất mua khi có ưu đãi, nhóm A đứng đầu. Nếu xếp theo uplift, nhóm B đứng đầu vì ưu đãi làm xác suất mua tăng nhiều nhất.

Nhóm D có uplift âm: can thiệp có thể làm kết quả xấu đi. Trong bài toán thực tế, cần kiểm tra liệu đó là hiệu ứng thật, sai số ước lượng hay vấn đề dữ liệu trước khi ra quyết định.

### 1.3. Các ứng dụng thường gặp

- Chọn khách hàng nhận khuyến mãi hoặc chiến dịch giữ chân.
- Chọn bệnh nhân phù hợp với một chương trình hỗ trợ hoặc nhắc lịch.
- Chọn người dùng nhận hướng dẫn onboarding.
- Chọn cửa hàng nhận hỗ trợ vận hành.
- Chọn nhóm nhận thông báo hoặc can thiệp nhằm thay đổi hành vi.

Trong mọi trường hợp, cần xác định rõ treatment, control, kết quả mong muốn, thời gian đo kết quả và chi phí/ảnh hưởng phụ của can thiệp.

## 2. Potential outcomes và định nghĩa uplift

### 2.1. Hai kết quả tiềm năng

Với mỗi đối tượng $i$, định nghĩa:

- $Y_i(1)$: kết quả nếu đối tượng nhận treatment.
- $Y_i(0)$: kết quả nếu đối tượng không nhận treatment (control).

Tác động treatment ở cấp cá nhân theo định nghĩa potential outcomes là:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Tuy nhiên, trong dữ liệu thực tế ta chỉ quan sát được **một** trong hai kết quả cho mỗi người:

\[
Y_i=T_iY_i(1)+(1-T_i)Y_i(0),
\]

trong đó $T_i\in\{0,1\}$ là chỉ báo treatment assignment.

Ta không thể đồng thời quan sát cả hai kết quả tiềm năng của cùng một người tại cùng thời điểm. Đây là bài toán thiếu dữ liệu phản thực (*counterfactual*).

### 2.2. Average treatment effect (ATE)

ATE là tác động trung bình trong quần thể mục tiêu:

\[
ATE=\mathbb E[Y(1)-Y(0)].
\]

Với kết quả nhị phân như mua/không mua, ATE có thể diễn giải là chênh lệch tỷ lệ phản hồi trung bình giữa treatment và control nếu phân bổ can thiệp theo thiết kế phù hợp.

ATE trả lời: «Nếu can thiệp cho toàn bộ quần thể mục tiêu, kết quả trung bình thay đổi bao nhiêu?» Nó chưa trả lời nên ưu tiên nhóm nào khi ngân sách giới hạn.

### 2.3. Conditional average treatment effect (CATE)

CATE là tác động trung bình có điều kiện theo đặc trưng $X=x$:

\[
\tau(x)=
\mathbb E[Y(1)-Y(0)\mid X=x].
\]

CATE cho biết nhóm đối tượng có đặc trưng $x$ dự kiến thay đổi bao nhiêu khi nhận treatment so với control.

Trong uplift modeling, mô hình thường tạo điểm số ước lượng:

\[
\hat\tau(x)\approx
\hat\mu_1(x)-\hat\mu_0(x),
\]

với:

\[
\hat\mu_1(x)\approx P(Y=1\mid T=1,X=x),
\]

\[
\hat\mu_0(x)\approx P(Y=1\mid T=0,X=x).
\]

Nếu outcome được định nghĩa là kết quả tốt, uplift dương nghĩa là can thiệp làm tăng xác suất kết quả tốt theo mô hình; uplift âm nghĩa là có thể gây hại hoặc làm giảm kết quả tốt.

### 2.4. ATE, CATE và individual treatment effect khác nhau

- ATE là tác động trung bình trên quần thể.
- CATE là tác động trung bình trong nhóm có đặc trưng tương tự.
- Individual treatment effect (ITE) là hiệu số hai potential outcomes của một cá nhân, nhưng không thể quan sát trực tiếp cả hai kết quả để xác nhận ITE của người đó.

Do đó, không nên tuyên bố mô hình đã biết chính xác «tác động thật của từng cá nhân». Mô hình ước lượng tác động có điều kiện dựa trên dữ liệu và giả định.

## 3. Thiết kế dữ liệu để đánh giá uplift

### 3.1. Thử nghiệm ngẫu nhiên treatment/control

Thiết kế đáng tin cậy để đánh giá uplift là randomized controlled trial (RCT):

1. Xác định quần thể đủ điều kiện.
2. Phân ngẫu nhiên đối tượng vào treatment hoặc control.
3. Treatment nhận can thiệp theo quy trình đã định.
4. Control không nhận can thiệp hoặc nhận phương án chuẩn đã xác định.
5. Đo outcome trên cả hai nhóm trong cùng cửa sổ thời gian.
6. Giữ nguyên cơ chế phân bổ và định nghĩa outcome khi đánh giá.

Nếu assignment được ngẫu nhiên hóa đúng, treatment và control có thể so sánh về kỳ vọng; khác biệt kết quả trung bình phản ánh tác động treatment trong thiết kế, không bị confounding hệ thống từ đặc điểm đầu vào đã quan sát hoặc chưa quan sát.

### 3.2. Randomization probability

Gọi:

\[
e(x)=P(T=1\mid X=x)
\]

là xác suất được phân vào treatment (propensity score).

Trong RCT phân bổ 1:1:

\[
e(x)=0{,}5.
\]

Nếu phân bổ 70% treatment và 30% control, xác suất assignment tương ứng là 0,7 và 0,3. Nếu xác suất khác nhau theo tầng hoặc nhóm, cần lưu đúng xác suất assignment cho từng đối tượng.

Không được suy đoán propensity từ tỷ lệ tổng thể nếu thiết kế randomization dùng các xác suất khác nhau theo tầng.

### 3.3. Outcome cần được xác định trước

Ví dụ chiến dịch khuyến mãi:

- Outcome chính: có mua trong vòng 14 ngày sau thời điểm phân nhóm.
- Treatment: nhận mã giảm giá theo đúng điều kiện.
- Control: không nhận mã.
- Đơn vị phân tích: khách hàng đủ điều kiện tại thời điểm bắt đầu.
- Thời điểm bắt đầu: thời điểm assignment.
- Outcome thiếu: cần có quy tắc xử lý đã định trước.

Nếu đo outcome sau 7 ngày cho nhóm này nhưng 30 ngày cho nhóm khác, uplift có thể không còn so sánh được. Cần định nghĩa outcome, cửa sổ thời gian và quy tắc censoring nhất quán.

### 3.4. Đơn vị ngẫu nhiên hóa và đơn vị phân tích

Nếu treatment được phân theo cửa hàng, lớp học, phòng khám hoặc hộ gia đình, các cá nhân trong cùng cụm có thể phụ thuộc nhau.

Khi đó:

- Đơn vị randomization là cụm.
- Đơn vị phân tích có thể là cá nhân hoặc cụm tùy estimand.
- Khoảng tin cậy cần tính đến tương quan trong cụm.
- Bootstrap nên lấy mẫu cụm, không coi mọi cá nhân là độc lập.

Bỏ qua cấu trúc cụm có thể làm khoảng tin cậy quá hẹp.

## 4. Xây dựng điểm uplift

### 4.1. T-learner: hai mô hình theo hai nhánh

Một baseline dễ hiểu là T-learner:

1. Dùng các mẫu treatment để fit mô hình outcome treatment $\hat\mu_1(x)$.
2. Dùng các mẫu control để fit mô hình outcome control $\hat\mu_0(x)$.
3. Với một đối tượng mới, dự đoán cả hai xác suất.
4. Lấy hiệu hai xác suất làm uplift score.

\[
\hat\tau(x)=\hat\mu_1(x)-\hat\mu_0(x).
\]

Ví dụ có thể dùng logistic regression cho hai mô hình nếu outcome nhị phân và quan hệ log-odds phù hợp. Cũng có thể dùng cây, random forest hoặc boosting để học tương tác phi tuyến.

### 4.2. S-learner và các cách khác

S-learner dùng một mô hình outcome duy nhất, đưa treatment $T$ vào như một đặc trưng:

\[
\hat\mu(x,t)\approx E[Y\mid X=x,T=t].
\]

Sau đó dự đoán cùng một $x$ ở hai trạng thái treatment:

\[
\hat\tau(x)=\hat\mu(x,1)-\hat\mu(x,0).
\]

Một số phương pháp khác gồm X-learner, R-learner, causal forest và các mô hình meta-learner khác. Chúng có cách tận dụng dữ liệu treatment/control và giả định khác nhau. Bài này dùng T-learner để minh họa đánh giá, không hàm ý T-learner luôn tốt nhất.

### 4.3. Chọn mô hình uplift

Không nên chỉ chọn mô hình theo accuracy dự đoán outcome. Mô hình dự đoán outcome tốt chưa chắc xếp hạng treatment effect tốt.

Có thể so sánh trên validation có randomization bằng:

- AUUC hoặc Qini theo quy ước đã chọn.
- Incremental gain tại các tỷ lệ targeting quan trọng.
- Policy value hoặc incremental net value.
- Độ ổn định theo nhóm, thời gian và lần chia.
- Calibration uplift theo các nhóm điểm dự đoán.

Mọi lựa chọn mô hình, feature, threshold và tỷ lệ targeting phải được thực hiện trên train/validation. Test cuối cần được giữ riêng.

## 5. Đường cong uplift (uplift curve)

### 5.1. Ý tưởng xếp hạng

Giả sử mô hình tạo uplift score $\hat\tau_i$ cho từng đối tượng trong tập test.

Quy trình:

1. Sắp xếp đối tượng theo $\hat\tau_i$ giảm dần.
2. Chọn một prefix gồm top 5%, top 10%, top 20%... theo thứ hạng.
3. Trong prefix đó, tính tỷ lệ outcome ở treatment và control.
4. Ước lượng uplift của prefix bằng chênh lệch hai tỷ lệ.
5. Nhân với số đối tượng trong prefix để ước lượng số kết quả gia tăng nếu can thiệp cho cả nhóm đó.

Với prefix có $k$ người:

\[
\hat r_1(k)=
\frac{\sum_{i\in S_k}T_iY_i}
{\sum_{i\in S_k}T_i},
\]

\[
\hat r_0(k)=
\frac{\sum_{i\in S_k}(1-T_i)Y_i}
{\sum_{i\in S_k}(1-T_i)}.
\]

Ước lượng incremental gain tích lũy:

\[
\hat G(k)=k[\hat r_1(k)-\hat r_0(k)].
\]

Công thức này dùng chênh lệch tỷ lệ outcome trong prefix của một thử nghiệm ngẫu nhiên với xác suất assignment cố định. Nó ước lượng số kết quả tăng thêm nếu can thiệp cho toàn bộ prefix so với không can thiệp cho nhóm đó.

### 5.2. Trục của đường cong

Đường cong thường biểu diễn:

- Trục X: tỷ lệ quần thể được nhắm chọn, $q=k/n$.
- Trục Y: incremental gain tích lũy $\hat G(k)$.

Ví dụ:

| Tỷ lệ nhắm chọn | Incremental gain ước lượng |
| ---: | ---: |
| 10% | +18 kết quả |
| 20% | +31 kết quả |
| 30% | +38 kết quả |
| 50% | +42 kết quả |
| 100% | +35 kết quả |

Các số trên chỉ minh họa. Nếu thêm nhiều đối tượng có uplift thấp hoặc âm, tổng incremental gain có thể giảm. Vì vậy, đường cong có thể tăng nhanh ở nhóm đầu rồi phẳng hoặc đi xuống.

### 5.3. Baseline nhắm chọn ngẫu nhiên

Nếu không có khả năng xếp hạng uplift, ta có thể nhắm chọn ngẫu nhiên cùng một tỷ lệ quần thể.

Trong quy ước bài học này, baseline ngẫu nhiên là đường thẳng nối $(0,0)$ với tổng incremental gain ở $q=1$:

\[
G_{\mathrm{random}}(q)=q\hat G(1).
\]

Một mô hình xếp hạng tốt nên tạo cumulative gain cao hơn baseline ở các tỷ lệ targeting quan trọng.

Nếu tổng uplift toàn quần thể âm, đường baseline cũng có thể đi xuống. Điều đó không có nghĩa mô hình có ích khi can thiệp cho mọi người; chính sách có thể nên không can thiệp hoặc chỉ chọn nhóm có uplift dương.

### 5.4. Tính ổn định ở các prefix nhỏ

Ở top 1% hoặc 5%, có thể chỉ có rất ít đối tượng treatment hoặc control. Khi mẫu trong một nhánh quá ít:

- Tỷ lệ outcome dao động mạnh.
- Một vài phản hồi có thể làm uplift thay đổi đáng kể.
- Đường cong dễ gấp khúc hoặc tăng giảm bất thường.
- Khoảng tin cậy rộng.

Cần đặt ngưỡng tối thiểu số quan sát ở mỗi nhánh trước khi báo cáo prefix. Không nên diễn giải điểm đầu đường cong nếu chưa có đủ cả treatment và control.

## 6. AUUC và Qini

### 6.1. Area Under the Uplift Curve (AUUC)

AUUC là diện tích dưới đường cumulative uplift theo tỷ lệ targeting:

\[
AUUC=\int_0^1G(q)\,dq.
\]

AUUC lớn hơn có thể biểu thị mô hình tạo cumulative gain cao hơn trên nhiều mức targeting. Tuy nhiên, giá trị phụ thuộc cách chuẩn hóa trục và định nghĩa gain.

Khi báo cáo AUUC, cần nêu:

- Công thức cumulative gain.
- Outcome và chiều tốt/xấu.
- Tập dữ liệu dùng để tính.
- Cách xử lý prefix thiếu treatment/control.
- Có chuẩn hóa diện tích hay không.

Không nên so sánh AUUC từ hai thư viện nếu chúng dùng định nghĩa hoặc scale khác nhau mà chưa quy đổi.

### 6.2. Qini coefficient

Một quy ước thường dùng là diện tích giữa uplift curve và đường nhắm chọn ngẫu nhiên. Theo quy ước của bài này:

\[
Qini=
\int_0^1
[G(q)-qG(1)]\,dq.
\]

- Qini dương: đường cong nằm trên baseline ngẫu nhiên về tổng thể.
- Qini gần 0: xếp hạng gần mức nhắm chọn ngẫu nhiên theo diện tích.
- Qini âm: xếp hạng có thể kém hơn nhắm chọn ngẫu nhiên theo quy ước này.

Các tài liệu và thư viện có thể dùng biến thể Qini với cách scale, chuẩn hóa hoặc hiệu chỉnh khác. Luôn ghi rõ định nghĩa đang dùng.

### 6.3. AUUC và Qini không thay thế đánh giá chính sách

AUUC/Qini tóm tắt chất lượng xếp hạng trên nhiều tỷ lệ targeting. Nhưng doanh nghiệp thường chỉ có ngân sách cho một tỷ lệ nhất định hoặc chỉ can thiệp khi lợi ích ròng dương.

Vì vậy, cần báo cáo thêm:

- Uplift trung bình trong top 10%, 20%, 30%...
- Incremental gain tại tỷ lệ ngân sách thực tế.
- Số người được nhắm chọn.
- Chi phí treatment.
- Net value sau chi phí.
- Khoảng tin cậy của các ước lượng.

Một mô hình có Qini tốt hơn chưa chắc tạo giá trị ròng tốt hơn ở mức ngân sách cụ thể.

## 7. Đánh giá chính sách chọn nhóm trên test độc lập

### 7.1. Vì sao phải giữ test độc lập?

Nếu ta dùng cùng một tập dữ liệu để:

- Huấn luyện mô hình uplift.
- Chọn feature và hyperparameter.
- Chọn tỷ lệ targeting.
- Chọn mô hình tốt nhất.
- Báo cáo AUUC/Qini cuối cùng.

thì kết quả sẽ bị lạc quan do đã điều chỉnh theo nhiễu của tập đó.

Quy trình nên có:

1. **Train:** fit các mô hình outcome/treatment và tạo uplift score.
2. **Validation:** chọn mô hình, tham số, feature, ngưỡng và tỷ lệ targeting.
3. **Test độc lập:** đánh giá một lần sau khi pipeline và chính sách đã được đóng băng.

Tập test phải có treatment/control được phân bổ theo thiết kế đủ tin cậy và outcome được đo theo quy tắc đã định trước.

### 7.2. Không xếp hạng bằng outcome test

Trên test, score phải được tạo từ đặc trưng $X$ và mô hình đã fit trước đó. Không dùng outcome test hoặc treatment label test để thay đổi score hay thứ tự.

Treatment assignment và outcome test chỉ được dùng sau khi xếp hạng đã cố định để ước lượng kết quả thực nghiệm của các prefix.

### 7.3. Chọn tỷ lệ targeting trước khi mở test

Ví dụ ngân sách chỉ đủ cho 20% khách hàng. Tỷ lệ 20% cần được chọn từ yêu cầu nghiệp vụ hoặc validation.

Nếu xem test rồi thử 5%, 10%, 15%, 20%, 25%, 30% và chỉ báo tỷ lệ tốt nhất, test đã trở thành dữ liệu chọn chính sách. Kết quả tại tỷ lệ được chọn sẽ lạc quan hơn đánh giá độc lập.

Có thể báo cáo đường cong trên toàn dải tỷ lệ như mô tả, nhưng quyết định vận hành cụ thể nên được xác định trước hoặc được xác nhận bằng một test mới.

### 7.4. Kiểm tra randomization trên test

Cần xác nhận:

- Treatment/control assignment không phụ thuộc uplift score.
- Tỷ lệ assignment đúng với thiết kế.
- Không có crossover hoặc non-compliance không được ghi nhận.
- Outcome được đo đầy đủ và đồng nhất.
- Không có người xuất hiện nhiều lần làm vi phạm giả định độc lập mà không xử lý cụm.
- Không có can thiệp khác chỉ áp dụng cho một nhánh ngoài thiết kế.

Nếu có non-compliance, phân tích intention-to-treat (ITT) theo assignment thường là điểm bắt đầu phù hợp. Phân tích theo treatment thực nhận cần phương pháp và giả định riêng.

## 8. Đánh giá incremental policy value và chi phí

### 8.1. Chính sách targeting

Một chính sách có thể viết:

\[
\pi(x)=
\begin{cases}
1 & \text{nếu }\hat\tau(x)\text{ nằm trong nhóm được chọn},\\
0 & \text{nếu không}.
\end{cases}
\]

Ví dụ, chọn top 20% theo uplift score. Người thuộc nhóm này nhận treatment; phần còn lại không nhận.

### 8.2. Incremental outcome của chính sách

Nếu assignment xác suất $e_i=P(T_i=1\mid X_i)$ đã biết, có thể ước lượng incremental outcome so với chính sách không can thiệp:

\[
\widehat{\Delta V}(\pi)
=
\frac1n\sum_{i=1}^{n}
\pi(X_i)
\left[
\frac{T_iY_i}{e_i}
-
\frac{(1-T_i)Y_i}{1-e_i}
\right].
\]

Trong RCT 1:1, $e_i=0{,}5$. Ước lượng này dùng trọng số nghịch xác suất assignment để tận dụng cả treatment và control trong đánh giá.

Policy value theo kết quả quan sát kỳ vọng dưới chính sách:

\[
\hat V(\pi)=
\frac1n\sum_{i=1}^{n}
\left[
\frac{\pi_iT_iY_i}{e_i}
+
\frac{(1-\pi_i)(1-T_i)Y_i}{1-e_i}
\right].
\]

Hai công thức trả lời câu hỏi khác nhau:

- $\Delta V(\pi)$: lợi ích gia tăng của chính sách so với không can thiệp cho ai.
- $V(\pi)$: kết quả trung bình dự kiến khi áp dụng chính sách treatment/control.

Các công thức IPW giả định propensity đúng, có positivity (xác suất assignment không bằng 0 hoặc 1 trong nhóm cần đánh giá) và thiết kế/giả định nhân quả phù hợp.

### 8.3. Tính chi phí và lợi ích ròng

Nếu mỗi outcome tốt tạo giá trị $v$ và mỗi treatment tốn chi phí $c$, với tỷ lệ được can thiệp là $q$, giá trị ròng trung bình có thể ước lượng:

\[
NetValue=v\cdot\widehat{\Delta V}(\pi)-c\cdot q.
\]

Nếu chi phí khác nhau theo người, thay $c\cdot q$ bằng chi phí trung bình của nhóm được chọn.

Ví dụ:

- Incremental purchase rate ước lượng: 0,04.
- Giá trị đóng góp của một đơn hàng: 200.000 đồng.
- Chi phí ưu đãi trung bình: 5.000 đồng/người được chọn.
- Tỷ lệ targeting: 20%.

Giá trị gia tăng trung bình trên mỗi người trong quần thể:

\[
200.000\times0{,}04-5.000\times0{,}20
=8.000-1.000=7.000\text{ đồng}.
\]

Đây là ví dụ đơn giản; cần dùng giá trị đóng góp sau chi phí biến đổi, tính chi phí treatment đúng đơn vị và tránh tính trùng doanh thu vốn đã xảy ra trong control.

### 8.4. Ngưỡng can thiệp theo chi phí

Nếu $v$ là giá trị của một outcome tốt và $c$ là chi phí treatment trên mỗi người, một quy tắc đơn giản là can thiệp khi:

\[
\hat\tau(x)>\frac{c}{v}.
\]

Ngưỡng này chỉ phù hợp khi outcome, giá trị và chi phí đã được quy đổi cùng đơn vị kỳ vọng, và không có ràng buộc ngân sách khác. Nếu có giới hạn số lượng, có thể chọn top-k trong số những người có uplift ròng dương.

Không nên tự động can thiệp cho người có uplift dương nhưng lợi ích kỳ vọng nhỏ hơn chi phí hoặc có nguy cơ tác hại khác chưa được đưa vào utility.

## 9. Báo cáo độ bất định

### 9.1. Vì sao điểm uplift cần khoảng tin cậy?

Uplift là chênh lệch giữa hai kết quả phản thực được ước lượng từ hai nhóm khác nhau. Ngay cả trong RCT, kết quả treatment và control có nhiễu lấy mẫu.

Một uplift ước lượng +0,03 có thể có khoảng tin cậy rộng từ -0,04 đến +0,10. Khi đó, chưa đủ bằng chứng để khẳng định nhóm có lợi ích dương.

Không chỉ báo một con số uplift hoặc Qini mà không thể hiện mức độ bất định.

### 9.2. Bootstrap trên tập test

Một cách thực hành là bootstrap các đơn vị kiểm thử:

1. Lấy mẫu có hoàn lại từ các đơn vị test.
2. Giữ lại treatment assignment, outcome và uplift score của từng đơn vị được lấy.
3. Tính lại uplift curve, AUUC/Qini và policy value.
4. Lặp lại nhiều lần.
5. Lấy các percentile 2,5% và 97,5% làm khoảng tin cậy bootstrap 95% theo quy ước percentile.

Trong RCT, có thể bootstrap phân tầng theo treatment arm để giữ số lượng tương đối của hai nhánh. Nếu randomization theo cụm, phải bootstrap cụm. Nếu dữ liệu có lặp theo cá nhân, cần resample theo đơn vị độc lập phù hợp.

### 9.3. Khoảng tin cậy có điều kiện trên mô hình đã fit

Nếu bootstrap chỉ resample test nhưng giữ uplift score đã dự đoán cố định, khoảng tin cậy phản ánh bất định lấy mẫu của **tập test**, có điều kiện trên mô hình đã fit.

Nó chưa bao gồm đầy đủ bất định do chọn mẫu train, chọn feature, chọn hyperparameter và fit mô hình. Muốn phản ánh toàn bộ quy trình, cần lặp lại việc huấn luyện/chọn mô hình trong một thiết kế bootstrap hoặc resampling lồng nhau, điều này tốn kém hơn.

Cần ghi rõ khoảng tin cậy đang phản ánh loại bất định nào.

### 9.4. Khoảng tin cậy cho đường cong

Có thể bootstrap toàn bộ uplift curve để tạo dải percentile tại từng tỷ lệ targeting. Đây thường là **pointwise confidence band**: khoảng tin cậy riêng tại mỗi q.

Không nên diễn giải dải pointwise như một khoảng đồng thời bảo đảm toàn bộ đường cong nằm trong dải với xác suất 95%. Muốn có simultaneous band cần phương pháp điều chỉnh phù hợp, ví dụ dựa trên phân phối cực đại của sai số bootstrap.

### 9.5. So sánh hai mô hình

Nếu so mô hình A và B trên cùng test:

1. Giữ nguyên cùng các test units.
2. Bootstrap cùng một tập chỉ số cho cả hai mô hình.
3. Tính metric của A và B trên từng bootstrap replicate.
4. Tính chênh lệch $M_A-M_B$.
5. Báo khoảng tin cậy của chênh lệch.

Đây là so sánh paired, thường hiệu quả hơn so hai khoảng tin cậy độc lập. Không nên kết luận hai mô hình khác nhau chỉ vì một khoảng tin cậy có chứa 0 còn khoảng kia không; hãy trực tiếp đánh giá khoảng tin cậy của hiệu số.

## 10. Uplift calibration và phân tích theo nhóm

### 10.1. Kiểm tra hiệu chỉnh uplift theo nhóm

Có thể chia đối tượng test thành các nhóm theo uplift score dự đoán, ví dụ 10 nhóm từ thấp đến cao. Trong từng nhóm:

- Tính uplift dự đoán trung bình.
- Tính chênh lệch outcome treatment-control thực nghiệm.
- Báo số lượng treatment và control.
- Báo khoảng tin cậy của chênh lệch.

Nếu mô hình dự đoán uplift trung bình +0,10 trong một nhóm nhưng chênh lệch quan sát chỉ +0,01, mô hình có thể đang quá tự tin hoặc nhóm test chưa đủ mẫu.

Đây là kiểm tra calibration ở cấp nhóm, không phải xác minh ITE cho từng cá nhân.

### 10.2. Phân tích theo nhóm quan trọng

Kiểm tra uplift và policy value theo các nhóm được xác định trước như khu vực, nhóm tuổi hợp lệ, loại khách hàng, kênh hoặc thời gian.

Cần thận trọng:

- Nhóm nhỏ có khoảng tin cậy rộng.
- Thử quá nhiều nhóm làm tăng nguy cơ phát hiện ngẫu nhiên.
- Không chọn nhóm sau khi xem test rồi tuyên bố đó là phát hiện xác nhận.
- Cần kiểm tra cả tác động tích cực, âm và chênh lệch về khả năng tiếp cận treatment.

Đối với các quyết định ảnh hưởng đến con người, ngoài hiệu quả trung bình cần xem tính công bằng, quyền riêng tư, khả năng giải thích và quy trình giám sát phù hợp.

### 10.3. Độ ổn định theo thời gian

Uplift có thể thay đổi khi:

- Nội dung ưu đãi thay đổi.
- Mùa vụ hoặc giá thị trường thay đổi.
- Kênh truyền thông thay đổi.
- Nhóm khách hàng thay đổi.
- Đối tượng đã quen với can thiệp.

Cần đánh giá theo các giai đoạn độc lập hoặc triển khai thử nghiệm mới trước khi mở rộng. Không giả định uplift đo trong một chiến dịch sẽ giữ nguyên ở chiến dịch tiếp theo.

## 11. Dữ liệu quan sát: vì sao chênh lệch thô chưa đủ?

### 11.1. Confounding

Trong dữ liệu quan sát, treatment thường không được phân ngẫu nhiên. Ví dụ, nhân viên bán hàng có thể ưu tiên mã giảm giá cho khách hàng có dấu hiệu sắp rời bỏ. Khi đó, nhóm nhận treatment vốn đã khác nhóm control.

Chênh lệch:

\[
E[Y\mid T=1,X]-E[Y\mid T=0,X]
\]

không tự động bằng tác động nhân quả nếu assignment còn phụ thuộc yếu tố gây nhiễu chưa được kiểm soát.

### 11.2. Các giả định thường cần cho suy luận nhân quả

Với dữ liệu quan sát, một số giả định phổ biến:

- **Conditional exchangeability:** sau khi điều kiện hóa trên các confounders đã đo, treatment độc lập với potential outcomes.
- **Positivity:** mỗi nhóm đặc trưng có xác suất nhận cả treatment và control lớn hơn 0.
- **Consistency:** treatment được định nghĩa rõ và outcome quan sát phù hợp với potential outcome của treatment thực nhận.
- **No interference** ở mức cần thiết: treatment của một đơn vị không làm thay đổi outcome của đơn vị khác, hoặc sự phụ thuộc được mô hình hóa thích hợp.

Nếu có confounder quan trọng chưa đo, IPW hay mô hình outcome không thể tự khôi phục tác động nhân quả đáng tin cậy.

### 11.3. Propensity weighting và doubly robust

Khi dùng dữ liệu quan sát, có thể ước lượng propensity score $e(x)$ và dùng inverse probability weighting (IPW), hoặc phương pháp doubly robust kết hợp mô hình treatment và outcome.

Cần kiểm tra:

- Phân phối propensity và vùng overlap.
- Trọng số cực lớn.
- Effective sample size sau weighting.
- Covariate balance giữa treatment/control sau điều chỉnh.
- Độ nhạy với confounding chưa đo.

Doubly robust không có nghĩa «luôn đúng»: tính nhất quán cần các giả định nhân quả và ít nhất một trong các mô hình nuisance được đặc tả phù hợp theo phương pháp đang dùng.

### 11.4. Khi nào nên ưu tiên RCT?

Nếu quyết định can thiệp có chi phí hoặc rủi ro đáng kể và có thể phân ngẫu nhiên một nhóm holdout hợp lý, RCT thường là cách rõ ràng hơn để đánh giá uplift. Nếu không thể ngẫu nhiên hóa, cần mô tả giả định, giới hạn và phân tích độ nhạy thay vì trình bày chênh lệch quan sát như tác động nhân quả đã xác nhận.

## 12. Ví dụ Python: T-learner và uplift curve trên test độc lập

Ví dụ sau tạo dữ liệu giả lập với treatment được phân ngẫu nhiên 1:1. Outcome là nhị phân, giá trị 1 là kết quả tốt. Dữ liệu được chia train/test trước khi fit hai mô hình outcome.

### 12.1. Tạo dữ liệu và fit T-learner

~~~python
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(42)
n = 6000

X = rng.normal(size=(n, 4))

# Probability of a positive outcome without treatment.
logit_p0 = -1.0 + 0.5 * X[:, 0] - 0.4 * X[:, 1]
p0 = 1.0 / (1.0 + np.exp(-logit_p0))

# Heterogeneous treatment effect: some profiles benefit more,
# while some may have a negative effect.
tau = 0.03 + 0.10 * X[:, 2] / (1.0 + np.abs(X[:, 2]))
p1 = np.clip(p0 + tau, 0.01, 0.99)

# Randomized 1:1 treatment assignment.
T = rng.binomial(1, 0.5, size=n)
p_observed = np.where(T == 1, p1, p0)
Y = rng.binomial(1, p_observed)

# Stratify by treatment and observed outcome.
strata = 2 * T + Y

(
    X_train, X_test,
    T_train, T_test,
    y_train, y_test,
) = train_test_split(
    X,
    T,
    Y,
    test_size=0.30,
    random_state=7,
    stratify=strata,
)

control_model = RandomForestClassifier(
    n_estimators=300,
    min_samples_leaf=30,
    random_state=10,
    n_jobs=-1,
)

treatment_model = RandomForestClassifier(
    n_estimators=300,
    min_samples_leaf=30,
    random_state=11,
    n_jobs=-1,
)

control_model.fit(
    X_train[T_train == 0],
    y_train[T_train == 0],
)

treatment_model.fit(
    X_train[T_train == 1],
    y_train[T_train == 1],
)

p0_hat = control_model.predict_proba(X_test)[:, 1]
p1_hat = treatment_model.predict_proba(X_test)[:, 1]

uplift_score = p1_hat - p0_hat
~~~

Hai mô hình outcome chỉ học từ train. Uplift score trên test được tạo từ đặc trưng test; treatment assignment và outcome test chưa được dùng để huấn luyện hoặc thay đổi thứ hạng.

### 12.2. Tính uplift curve và Qini

Quy ước ở đây: tại mỗi prefix top-k, cumulative incremental gain bằng $k$ nhân chênh lệch tỷ lệ outcome treatment-control trong prefix. Chỉ tính điểm khi mỗi nhánh có ít nhất 20 quan sát.

~~~python
def make_uplift_curve(y, treatment, score, n_points=50, min_arm=20):
    y = np.asarray(y)
    treatment = np.asarray(treatment)
    score = np.asarray(score)

    order = np.argsort(-score)
    y_sorted = y[order]
    t_sorted = treatment[order]

    n = len(y)
    ks = np.unique(
        np.r_[np.linspace(1, n, n_points).astype(int), n]
    )

    rows = [{
        "fraction": 0.0,
        "incremental_gain": 0.0,
        "treated_rate": np.nan,
        "control_rate": np.nan,
        "n_treated": 0,
        "n_control": 0,
    }]

    for k in ks:
        y_top = y_sorted[:k]
        t_top = t_sorted[:k]

        treated_mask = t_top == 1
        control_mask = t_top == 0

        n_treated = int(treated_mask.sum())
        n_control = int(control_mask.sum())

        if n_treated < min_arm or n_control < min_arm:
            continue

        rate_treated = y_top[treated_mask].mean()
        rate_control = y_top[control_mask].mean()

        gain = k * (rate_treated - rate_control)

        rows.append({
            "fraction": k / n,
            "incremental_gain": gain,
            "treated_rate": rate_treated,
            "control_rate": rate_control,
            "n_treated": n_treated,
            "n_control": n_control,
        })

    curve = pd.DataFrame(rows).sort_values("fraction")

    # Random-targeting baseline: straight line from (0, 0)
    # to the estimated gain when the entire test population is targeted.
    total_gain = curve.iloc[-1]["incremental_gain"]
    curve["random_baseline"] = (
        curve["fraction"] * total_gain
    )

    auuc = np.trapz(
        curve["incremental_gain"],
        curve["fraction"],
    )

    qini = np.trapz(
        curve["incremental_gain"] - curve["random_baseline"],
        curve["fraction"],
    )

    return curve, auuc, qini


curve, auuc, qini = make_uplift_curve(
    y_test,
    T_test,
    uplift_score,
)

print("AUUC:", auuc)
print("Qini:", qini)
print(curve.tail())
~~~

Qini ở đây là diện tích giữa cumulative uplift curve và baseline nhắm chọn ngẫu nhiên. Các thư viện có thể định nghĩa Qini khác; khi so sánh kết quả, phải dùng cùng công thức và cùng cách chuẩn hóa.

### 12.3. Vẽ đường cong uplift

~~~python
import matplotlib.pyplot as plt

plt.figure(figsize=(8, 6))
plt.plot(
    curve["fraction"],
    curve["incremental_gain"],
    label="Uplift ranking",
)
plt.plot(
    curve["fraction"],
    curve["random_baseline"],
    linestyle="--",
    label="Random targeting",
)
plt.xlabel("Fraction of population targeted")
plt.ylabel("Estimated cumulative incremental outcomes")
plt.title("Uplift curve on an independent randomized test set")
plt.legend()
plt.grid(alpha=0.25)
plt.show()
~~~

Đường cong chỉ có thể được diễn giải theo quy ước cumulative gain đã nêu. Các điểm đầu bị bỏ qua nếu không đủ số treatment/control tối thiểu; không nên nối hoặc diễn giải những vùng không có dữ liệu hỗ trợ như thể ước lượng chính xác.

### 12.4. Đánh giá chính sách top 20% bằng IPW

~~~python
n_test = len(y_test)
target_fraction = 0.20
k = int(np.ceil(target_fraction * n_test))

top_indices = np.argsort(-uplift_score)[:k]
policy = np.zeros(n_test, dtype=int)
policy[top_indices] = 1

# Known assignment probability in this randomized example.
propensity = np.full(n_test, 0.5)

incremental_value_per_person = np.mean(
    policy * (
        T_test * y_test / propensity
        - (1 - T_test) * y_test / (1 - propensity)
    )
)

print("Targeted fraction:", policy.mean())
print(
    "Estimated incremental outcomes per population member:",
    incremental_value_per_person,
)
print(
    "Estimated incremental outcomes in targeted group:",
    n_test * incremental_value_per_person,
)
~~~

Ước lượng IPW dùng xác suất assignment đã biết là 0,5. Nếu thiết kế có propensity khác nhau theo đối tượng, phải dùng đúng propensity tương ứng. Chính sách top 20% được cố định trước khi đánh giá test; không chọn lại tỷ lệ dựa trên kết quả test.

### 12.5. Bootstrap khoảng tin cậy cho Qini và gain top 20%

Bootstrap dưới đây resample riêng trong treatment và control để giữ số lượng hai nhánh. Uplift score của mô hình đã fit được giữ cố định; vì vậy khoảng tin cậy phản ánh bất định lấy mẫu của test có điều kiện trên mô hình này.

~~~python
def gain_at_fraction(y, treatment, score, fraction=0.20, min_arm=20):
    y = np.asarray(y)
    treatment = np.asarray(treatment)
    score = np.asarray(score)

    n = len(y)
    k = int(np.ceil(fraction * n))
    order = np.argsort(-score)[:k]

    y_top = y[order]
    t_top = treatment[order]

    treated = t_top == 1
    control = t_top == 0

    if treated.sum() < min_arm or control.sum() < min_arm:
        return np.nan

    return k * (y_top[treated].mean() - y_top[control].mean())


def stratified_bootstrap_uplift(
    y,
    treatment,
    score,
    n_boot=1000,
    seed=123,
):
    y = np.asarray(y)
    treatment = np.asarray(treatment)
    score = np.asarray(score)

    treated_indices = np.flatnonzero(treatment == 1)
    control_indices = np.flatnonzero(treatment == 0)

    rng = np.random.default_rng(seed)
    qini_values = []
    gain_values = []

    for _ in range(n_boot):
        sample_t = rng.choice(
            treated_indices,
            size=len(treated_indices),
            replace=True,
        )
        sample_c = rng.choice(
            control_indices,
            size=len(control_indices),
            replace=True,
        )
        sample = np.r_[sample_t, sample_c]

        _, _, qini_b = make_uplift_curve(
            y[sample],
            treatment[sample],
            score[sample],
            n_points=40,
            min_arm=20,
        )

        gain_b = gain_at_fraction(
            y[sample],
            treatment[sample],
            score[sample],
            fraction=0.20,
            min_arm=20,
        )

        qini_values.append(qini_b)
        gain_values.append(gain_b)

    qini_ci = np.quantile(qini_values, [0.025, 0.975])
    gain_ci = np.nanquantile(gain_values, [0.025, 0.975])

    return qini_ci, gain_ci


qini_ci, gain_20_ci = stratified_bootstrap_uplift(
    y_test,
    T_test,
    uplift_score,
    n_boot=1000,
)

print("Qini 95% bootstrap CI:", qini_ci)
print("Top-20% incremental gain 95% CI:", gain_20_ci)
~~~

Trong ứng dụng thực, cần xem tỷ lệ bootstrap replicate bị thiếu prefix do không đủ treatment/control. Nếu tỷ lệ đó đáng kể, dữ liệu test chưa đủ để ước lượng ổn định ở mức targeting đã chọn. Có thể tăng cỡ mẫu, chọn prefix lớn hơn hoặc báo rõ giới hạn.

## 13. Cách đọc báo cáo uplift

Một báo cáo nên có ít nhất:

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Thiết kế thử nghiệm | Treatment/control được phân ngẫu nhiên như thế nào? |
| Outcome | Kết quả tốt/xấu là gì, đo trong bao lâu? |
| Uplift model | Cách tạo score và dữ liệu train là gì? |
| Test độc lập | Test có tách khỏi model selection và policy selection không? |
| Uplift curve | Incremental gain tăng ra sao theo tỷ lệ targeting? |
| Random baseline | Mô hình tốt hơn nhắm chọn ngẫu nhiên ở mức nào? |
| AUUC/Qini | Định nghĩa, scale và khoảng tin cậy là gì? |
| Policy value | Chính sách cụ thể tạo bao nhiêu lợi ích gia tăng? |
| Chi phí | Chi phí can thiệp và net value là bao nhiêu? |
| Độ bất định | Khoảng tin cậy và đơn vị bootstrap là gì? |
| Phân tích nhóm | Kết quả có ổn định theo nhóm và thời gian không? |
| Giới hạn | Có non-compliance, thiếu dữ liệu, confounding hoặc drift không? |

### 13.1. Ví dụ diễn giải kết quả

Giả sử test độc lập cho thấy:

- Top 20% theo uplift score có uplift quan sát +0,08.
- Khoảng tin cậy 95% là [+0,02; +0,14].
- Uplift toàn bộ test là +0,03.
- Qini lớn hơn 0 và khoảng tin cậy không bao gồm 0.
- Net value sau chi phí treatment dương theo giả định giá trị outcome.

Có thể diễn giải: trong thử nghiệm và quần thể được đánh giá, chính sách top 20% có bằng chứng tạo kết quả gia tăng so với không can thiệp và xếp hạng tốt hơn nhắm chọn ngẫu nhiên theo metric đã định nghĩa.

Không nên diễn giải rằng mọi cá nhân trong top 20% chắc chắn hưởng lợi, hoặc kết quả sẽ giữ nguyên ở chiến dịch, thời điểm và quần thể khác.

### 13.2. Khi khoảng tin cậy bao gồm 0

Nếu uplift top 20% là +0,04 nhưng khoảng tin cậy [-0,03; +0,11], dữ liệu chưa cung cấp bằng chứng đủ rõ về uplift dương ở mức đó.

Có thể:

- Tăng cỡ mẫu thử nghiệm.
- Xem lại chất lượng đo outcome.
- Kiểm tra mô hình và độ ổn định.
- Chọn nhóm lớn hơn đã được xác định trước.
- Giữ chính sách hiện tại hoặc chưa mở rộng can thiệp cho tới khi có bằng chứng tốt hơn.

Không nên chỉ chọn một prefix khác trên cùng test để tìm ra con số có ý nghĩa thống kê.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Xếp hạng theo xác suất phản hồi dưới treatment | Chọn người vốn đã phản hồi dù không can thiệp | Xếp hạng theo chênh lệch treatment-control |
| Gọi uplift dự đoán là ITE đã biết | Tuyên bố quá mức về tác động từng cá nhân | Diễn giải là CATE/uplift score ước lượng |
| Dùng cùng dữ liệu để fit và đánh giá uplift | Đường cong lạc quan | Giữ test độc lập với train/validation |
| Chọn tỷ lệ targeting tối ưu trên test | Test bị dùng để chọn chính sách | Chọn tỷ lệ trên validation hoặc xác định trước |
| So sánh tỷ lệ phản hồi khi treatment không ngẫu nhiên | Confounding bị hiểu nhầm thành uplift | RCT hoặc phương pháp nhân quả với giả định rõ |
| Không ghi propensity assignment | IPW sai hoặc không tái lập được | Lưu xác suất assignment theo thiết kế |
| Prefix có quá ít treatment/control | Uplift dao động mạnh | Đặt min count và báo cỡ mẫu từng nhánh |
| Chỉ báo AUUC/Qini không có định nghĩa | Kết quả khó so sánh | Ghi công thức, scale và baseline |
| Không báo khoảng tin cậy | Che giấu độ bất định | Bootstrap theo đơn vị độc lập phù hợp |
| Bootstrap cá nhân khi randomize theo cụm | Khoảng tin cậy quá hẹp | Bootstrap theo cụm |
| Coi xác suất outcome là uplift | Nhầm propensity phản hồi với hiệu quả treatment | Tính $\hat\mu_1(x)-\hat\mu_0(x)$ |
| Bỏ qua chi phí treatment | Chọn nhóm uplift dương nhưng lỗ ròng | Tính net value và ngưỡng hòa vốn |
| Bỏ qua tác động âm | Can thiệp cả nhóm có thể bị hại | Kiểm tra uplift âm và giới hạn chính sách |
| Chỉ báo điểm ước lượng tốt nhất | Chọn kết quả do nhiễu mẫu | Báo CI, độ ổn định và test độc lập |

## 15. Bài tập tự kiểm tra

### Bài 1. Phân biệt response và uplift

Nhóm A có xác suất mua 0,9 khi nhận ưu đãi và 0,85 khi không nhận. Nhóm B có xác suất mua 0,5 khi nhận ưu đãi và 0,2 khi không nhận.

**Câu hỏi:** Nhóm nào có uplift cao hơn?

**Tự đối chiếu:** Nhóm A có uplift $0,9-0,85=0,05$. Nhóm B có uplift $0,5-0,2=0,30$. Nhóm B có uplift cao hơn dù xác suất mua khi nhận ưu đãi thấp hơn nhóm A.

### Bài 2. Tính CATE

Một phân khúc có tỷ lệ outcome 0,32 ở treatment và 0,20 ở control.

**Câu hỏi:** Uplift quan sát của phân khúc là bao nhiêu?

**Tự đối chiếu:** $0,32-0,20=0,12$, tức tăng 12 điểm phần trăm theo ước lượng trong thiết kế phù hợp.

### Bài 3. Potential outcomes

Một khách hàng có $Y(1)=1$ và $Y(0)=0$ trong thế giới phản thực.

**Câu hỏi:** Có thể quan sát cả hai kết quả này cho cùng khách hàng trong cùng thời điểm không?

**Tự đối chiếu:** Không. Chỉ một trạng thái treatment được thực hiện, nên chỉ quan sát một potential outcome. Uplift cá nhân không thể xác nhận trực tiếp từ một lần quan sát.

### Bài 4. Tính cumulative gain

Trong top 100 đối tượng, có 40 treatment với 16 phản hồi và 60 control với 12 phản hồi.

**Câu hỏi:** Ước lượng cumulative incremental gain nếu can thiệp cho cả top 100 là bao nhiêu?

**Tự đối chiếu:**

\[
r_1=16/40=0,40,\quad r_0=12/60=0,20.
\]

\[
G(100)=100(0,40-0,20)=20.
\]

Ước lượng 20 kết quả tăng thêm theo quy ước đường cong của bài học.

### Bài 5. Baseline nhắm chọn ngẫu nhiên

Tổng incremental gain ước lượng ở 100% quần thể là 50. Baseline nhắm chọn ngẫu nhiên tại 20%.

**Câu hỏi:** Incremental gain baseline là bao nhiêu?

**Tự đối chiếu:** $0,20\times50=10$.

### Bài 6. Tính Qini đơn giản

Tại q=0,5, uplift curve có gain 35; random baseline có gain 20.

**Câu hỏi:** Khoảng cách dọc giữa curve và baseline tại q=0,5 là bao nhiêu?

**Tự đối chiếu:** $35-20=15$. Qini coefficient là diện tích tích phân của khoảng cách này trên toàn dải q, không phải chỉ một điểm.

### Bài 7. Chọn nhóm theo chi phí

Giá trị mỗi outcome tốt là 100.000 đồng, chi phí treatment mỗi người là 4.000 đồng.

**Câu hỏi:** Uplift tối thiểu để hòa vốn theo quy tắc đơn giản là bao nhiêu?

**Tự đối chiếu:**

\[
\tau_{\min}=4.000/100.000=0,04.
\]

Cần uplift trên 4 điểm phần trăm để lợi ích kỳ vọng vượt chi phí, nếu các giả định và đơn vị tính phù hợp.

### Bài 8. Khoảng tin cậy

Uplift top 20% ước lượng là +0,06 với khoảng tin cậy 95% [-0,01; +0,13].

**Câu hỏi:** Có thể kết luận uplift dương chắc chắn không?

**Tự đối chiếu:** Chưa. Khoảng tin cậy bao gồm 0, nên còn bất định về dấu tác động. Cần thêm dữ liệu hoặc đánh giá lại thiết kế trước khi mở rộng.

### Bài 9. Confounding

Nhân viên chỉ gửi ưu đãi cho khách hàng có nguy cơ rời bỏ cao. Nhóm nhận ưu đãi có tỷ lệ mua thấp hơn control.

**Câu hỏi:** Có thể kết luận ưu đãi làm giảm mua hàng không?

**Tự đối chiếu:** Không thể kết luận từ chênh lệch thô. Nhóm treatment được chọn vì nguy cơ rời bỏ cao, nên có confounding by indication. Cần RCT hoặc phương pháp điều chỉnh nhân quả với giả định rõ.

### Bài 10. Bootstrap theo cụm

Một thử nghiệm phân treatment theo phòng khám, mỗi phòng khám có nhiều bệnh nhân.

**Câu hỏi:** Khi bootstrap khoảng tin cậy, nên lấy mẫu từng bệnh nhân độc lập hay theo phòng khám?

**Tự đối chiếu:** Theo phòng khám, vì đơn vị randomization là cụm và bệnh nhân trong cùng cụm có thể phụ thuộc nhau.

### Bài 11. Test độc lập

Nhóm thử 10 mô hình uplift và chọn mô hình có Qini cao nhất trên test cuối.

**Câu hỏi:** Qini đó còn là đánh giá độc lập không?

**Tự đối chiếu:** Không. Test đã được dùng để chọn mô hình. Cần chọn trên validation/CV rồi đánh giá trên test chưa từng dùng; nếu đã sử dụng test để chọn, cần một test mới cho đánh giá xác nhận.

## 16. Checklist trước khi triển khai chính sách uplift

- [ ] Định nghĩa treatment, control, outcome, đơn vị phân tích và cửa sổ thời gian.
- [ ] Xác định outcome tốt/xấu và chiều diễn giải uplift.
- [ ] Ưu tiên RCT hoặc mô tả rõ giả định nhân quả nếu dùng dữ liệu quan sát.
- [ ] Lưu treatment assignment và propensity probability đúng theo thiết kế.
- [ ] Tách train, validation và test độc lập.
- [ ] Fit mô hình outcome treatment/control chỉ trên train.
- [ ] Chọn mô hình và tỷ lệ targeting trên validation hoặc xác định trước.
- [ ] Tạo uplift score trên test mà không dùng outcome test để thay đổi thứ hạng.
- [ ] Tính uplift curve với đủ số treatment/control trong từng prefix.
- [ ] Ghi rõ định nghĩa cumulative gain, AUUC, Qini và random baseline.
- [ ] Báo incremental gain, uplift top-k và policy value tại tỷ lệ thực tế.
- [ ] Tính chi phí treatment, lợi ích ròng và tác động âm tiềm tàng.
- [ ] Báo khoảng tin cậy bằng bootstrap theo đơn vị độc lập/randomization cluster phù hợp.
- [ ] Ghi rõ khoảng tin cậy có điều kiện trên mô hình đã fit hay bao gồm bất định huấn luyện.
- [ ] Kiểm tra calibration uplift theo nhóm và độ ổn định theo thời gian.
- [ ] Kiểm tra tính công bằng, quyền riêng tư, non-compliance và tác động phụ.
- [ ] Giữ test xác nhận độc lập sau khi đóng băng chính sách.

## Ghi nhớ

Uplift là phần thay đổi kết quả do treatment tạo ra, được biểu diễn bằng chênh lệch giữa kết quả tiềm năng khi nhận treatment và khi ở control. Trong thực tế, không thể quan sát cả hai potential outcomes của cùng một người; mô hình ước lượng CATE từ dữ liệu và giả định.

Uplift curve xếp hạng đối tượng theo uplift score rồi đo incremental gain tích lũy trong các prefix. AUUC và Qini tóm tắt chất lượng xếp hạng theo một định nghĩa cụ thể, nhưng cần bổ sung policy value, chi phí treatment và khoảng tin cậy tại tỷ lệ targeting thực tế.

Đánh giá đáng tin cậy cần test độc lập với huấn luyện và model selection, treatment/control được phân bổ phù hợp, outcome nhất quán và bootstrap theo đơn vị độc lập. Với dữ liệu quan sát, chênh lệch phản hồi thô không tự chứng minh tác động nhân quả. Chỉ nên mở rộng chính sách khi lợi ích ròng, độ bất định, tính công bằng và điều kiện triển khai đều được xem xét.

