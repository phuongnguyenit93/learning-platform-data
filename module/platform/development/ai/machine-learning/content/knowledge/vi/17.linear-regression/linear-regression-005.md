# Chẩn đoán residual, phương sai thay đổi và điểm ảnh hưởng mạnh

## Mục tiêu học tập

Sau khi huấn luyện hồi quy tuyến tính, một chỉ số như R-squared hoặc RMSE chưa đủ để kết luận mô hình phù hợp. Hai mô hình có thể có sai số tổng thể gần nhau nhưng một mô hình bỏ sót quan hệ phi tuyến, mô hình kia có sai số tăng mạnh ở vùng giá trị lớn, hoặc chỉ một vài quan sát bất thường đang kéo đường hồi quy. **Residual diagnostics (chẩn đoán phần dư)** giúp kiểm tra những vấn đề này và đánh giá mức độ đáng tin của hệ số, sai số chuẩn và dự đoán.

Sau bài học, bạn có thể:

1. Phân biệt **residual**, sai số ngẫu nhiên không quan sát được và prediction error trên dữ liệu mới.
2. Đọc đồ thị residual theo fitted values, theo từng biến giải thích, theo thứ tự thời gian và Q-Q plot.
3. Nhận diện **heteroskedasticity (phương sai thay đổi)**, giải thích ảnh hưởng tới OLS và chọn cách xử lý phù hợp.
4. Phân biệt outlier theo trục Y, điểm có leverage cao và quan sát có ảnh hưởng mạnh tới mô hình.
5. Tính/diễn giải leverage, studentized residual, Cook's distance, DFFITS và DFBETAS.
6. Dùng kiểm định Breusch–Pagan/White, sai số chuẩn vững HC3 và weighted least squares đúng mục đích.
7. Điều tra các điểm bất thường, kiểm tra độ nhạy và báo cáo kết quả mà không xóa dữ liệu chỉ vì một ngưỡng máy móc.

Bài thuộc chương **Hồi quy tuyến tính** trong module **AI_MACHINE_LEARNING**. Chẩn đoán residual nối việc huấn luyện mô hình với phân tích sai số và khả năng khái quát hóa. Mục tiêu là tìm hiểu mô hình đang sai ở đâu, giả định nào có thể không phù hợp và quyết định tiếp theo có căn cứ.

## 1. Residual là gì?

Giả sử ta có dữ liệu gồm n quan sát, mỗi quan sát có biến mục tiêu Y và p biến giải thích. Mô hình hồi quy tuyến tính có dạng:

\[
Y_i=\beta_0+\beta_1X_{i1}+\cdots+\beta_pX_{ip}+\varepsilon_i.
\]

Trong đó:

- Y_i là giá trị thực tế được quan sát.
- \widehat Y_i là giá trị mô hình dự đoán.
- \varepsilon_i là sai số ngẫu nhiên thật của quá trình sinh dữ liệu; ta không quan sát trực tiếp nó.
- **Residual (phần dư)** là sai khác giữa giá trị thực tế và giá trị fitted trên chính dữ liệu dùng để ước lượng:

\[
\boxed{e_i=Y_i-\widehat Y_i.}
\]

Residual có thể dương khi mô hình dự đoán thấp hơn giá trị thực, và âm khi mô hình dự đoán cao hơn giá trị thực.

### Ví dụ nhỏ

| Quan sát | Giá trị thật Y | Giá trị dự đoán Y mũ | Residual e = Y − Y mũ |
| --- | ---: | ---: | ---: |
| 1 | 120 | 110 | +10 |
| 2 | 95 | 100 | −5 |
| 3 | 150 | 130 | +20 |
| 4 | 80 | 90 | −10 |

Residual trên train thường nhỏ hơn prediction error trên dữ liệu mới vì mô hình đã được ước lượng từ train. Không nên dùng residual train như thể chúng là các sai số độc lập, cùng phân phối với sai số dự đoán ngoài mẫu.

### 1.1. Residual trong OLS có một số tính chất đặc biệt

Với mô hình bình phương tối thiểu thông thường (OLS) có intercept và không có ràng buộc, nghiệm tối ưu thỏa:

\[
\sum_{i=1}^{n}e_i=0,
\qquad
\sum_{i=1}^{n}X_{ij}e_i=0
\quad \text{với từng biến }j.
\]

Vì vậy, trung bình residual trên train bằng 0 và residual trực giao với các cột của ma trận thiết kế. Đây là tính chất đại số của nghiệm OLS, **không chứng minh** mô hình đã đúng dạng, các biến giải thích ngoại sinh, residual độc lập hoặc phương sai không đổi.

Nếu mô hình không có intercept, tổng residual không nhất thiết bằng 0. Với mô hình có trọng số, các điều kiện trực giao cũng được xác định theo trọng số.

### 1.2. Residual không phải là sai số thật

Ta quan sát được Y và fitted value nên tính được residual, nhưng không quan sát được \varepsilon_i. Residual là đại lượng ước lượng từ dữ liệu và phụ thuộc vào toàn bộ mẫu dùng để fit. Khi một điểm có leverage cao, fitted value của chính điểm đó có thể bị kéo về gần giá trị thực, làm residual thô nhỏ dù điểm ấy có ảnh hưởng lớn tới hệ số.

Đó là lý do cần kết hợp nhiều công cụ: residual, residual chuẩn hóa/studentized, leverage và influence diagnostics.

## 2. Đọc residual plots trước khi chạy kiểm định

Một đồ thị tốt có thể cho thấy dạng sai lệch mà một con số tổng hợp không biểu lộ. Với hồi quy tuyến tính, các đồ thị nên được đọc như công cụ phát hiện dấu hiệu, không phải phép chứng minh giả định.

### 2.1. Residual versus fitted values

Trục ngang là fitted value \widehat Y_i, trục dọc là residual e_i. Ta mong thấy các điểm phân bố quanh đường ngang 0 mà không tạo thành cấu trúc rõ ràng.

```mermaid
flowchart LR
    A["Residual ngẫu nhiên quanh 0"] --> B["Dạng đám mây không có cấu trúc rõ"]
    C["Đường cong hoặc chữ U"] --> D["Có thể thiếu quan hệ phi tuyến"]
    E["Hình phễu"] --> F["Có thể có phương sai thay đổi"]
    G["Cụm hoặc dải riêng"] --> H["Có thể thiếu biến, nhóm hoặc cấu trúc dữ liệu"]
```

Các mẫu hình thường gặp:

- **Đám mây không có cấu trúc:** phù hợp hơn với giả định trung bình có điều kiện đã được mô hình hóa, dù vẫn cần kiểm tra các giả định khác.
- **Đường cong hoặc hình chữ U:** quan hệ giữa Y và một hoặc nhiều X có thể phi tuyến; mô hình thiếu số hạng bậc hai, tương tác hoặc biến đổi phù hợp.
- **Hình phễu:** độ phân tán residual tăng/giảm theo fitted values; có thể là heteroskedasticity.
- **Các dải song song:** có thể do biến giải thích rời rạc, dữ liệu làm tròn hoặc nhiều nhóm có mức nền khác nhau.
- **Một vài điểm tách xa phần còn lại:** cần kiểm tra outlier, lỗi dữ liệu hoặc quan sát có ảnh hưởng.

Không nên kết luận phương sai thay đổi chỉ vì đồ thị có hình phễu mờ. Hãy kiểm tra thêm residual theo từng biến, theo nhóm, theo thời gian và dùng kiểm định phù hợp khi cần.

### 2.2. Residual versus từng biến giải thích

Vẽ residual theo từng X_j giúp nhận ra dạng quan hệ bị bỏ sót. Ví dụ, residual tăng theo diện tích nhà có thể cho thấy mô hình tuyến tính chưa mô tả đủ ảnh hưởng của diện tích; residual tách thành các cụm theo khu vực có thể cho thấy thiếu biến nhóm hoặc tương tác.

Nếu đồ thị residual theo một biến có hình cong, thử mô hình có số hạng phi tuyến hợp lý như X_j^2, log(X_j) khi miền giá trị cho phép, spline hoặc một dạng biến đổi có căn cứ. Sau khi thay đổi mô hình, phải fit lại và kiểm tra residual mới; không thêm bậc đa thức chỉ để làm đồ thị train phẳng hơn.

### 2.3. Residual theo thời gian hoặc thứ tự quan sát

Nếu dữ liệu được ghi theo ngày, tháng, thiết bị hoặc chuỗi giao dịch, hãy vẽ residual theo thứ tự phù hợp. Các cụm residual cùng dấu kéo dài có thể cho thấy tự tương quan, xu hướng hoặc mùa vụ chưa được mô hình hóa. Một mô hình có residual không đổi phương sai vẫn có thể vi phạm giả định độc lập.

Thứ tự dòng trong file không phải lúc nào cũng là thứ tự thời gian. Cần sắp xếp theo timestamp hoặc đơn vị quan sát trước khi diễn giải. Với dữ liệu bảng theo khách hàng/thiết bị, residual có thể tương quan trong cùng một nhóm; cách chia dữ liệu và suy luận cần phản ánh cấu trúc đó.

### 2.4. Q-Q plot của residual

Q-Q plot so sánh các phân vị residual với phân vị của một phân phối tham chiếu, thường là chuẩn:

- Điểm gần đường thẳng: phân phối residual tương đối gần chuẩn.
- Đuôi lệch khỏi đường: có thể có đuôi nặng hoặc outlier.
- Dạng cong có hệ thống: có thể lệch, đuôi khác chuẩn hoặc phân phối sai số không phù hợp.

Tính chuẩn của sai số **không phải điều kiện để OLS có hệ số không chệch** nếu các giả định về dạng kỳ vọng có điều kiện và ngoại sinh phù hợp. Phân phối chuẩn thường được dùng để có suy luận t/F chính xác trong mẫu hữu hạn dưới mô hình tuyến tính cổ điển; với mẫu đủ lớn, một số kết quả suy luận có thể dựa trên xấp xỉ tiệm cận. Vì vậy, Q-Q plot cần được đọc cùng kích thước mẫu và mục tiêu suy luận.

## 3. Phương sai thay đổi (heteroskedasticity)

Trong hồi quy tuyến tính cổ điển, một giả định thường dùng là phương sai sai số có điều kiện không đổi:

\[
\boxed{
\operatorname{Var}(\varepsilon_i\mid X_i)=\sigma^2
\quad \text{cho mọi }i.
}
\]

Đây là **homoskedasticity** (phương sai đồng nhất). Khi phương sai thay đổi theo X hoặc mức fitted, ta có heteroskedasticity:

\[
\operatorname{Var}(\varepsilon_i\mid X_i)=\sigma_i^2,
\qquad \sigma_i^2 \text{ không giống nhau giữa các }i.
\]

### 3.1. Ví dụ trực quan

Giả sử ta dự đoán giá nhà từ diện tích. Sai số dự đoán của căn nhà nhỏ có thể thường nằm trong khoảng vài chục triệu, trong khi căn nhà lớn có mức biến động giá trị tuyệt đối lên tới vài trăm triệu. Nếu residual càng phân tán khi fitted value tăng, đồ thị có thể có hình phễu.

Heteroskedasticity cũng có thể xuất hiện khi:

- Dữ liệu gộp nhiều nhóm có mức biến động khác nhau.
- Độ nhiễu đo tăng theo quy mô đại lượng.
- Một số biến bị bỏ sót và độ phân tán có điều kiện thay đổi theo chúng.
- Dữ liệu tài chính hoặc giao dịch có biến động phụ thuộc mức giá/trạng thái thị trường.
- Sai số tỷ lệ thuận với giá trị trung bình, thay vì có độ lệch chuẩn cố định.

### 3.2. Hệ quả đối với OLS

Nếu dạng kỳ vọng có điều kiện được chỉ định đúng và điều kiện ngoại sinh phù hợp, heteroskedasticity **không tự động làm hệ số OLS bị chệch**. Tuy nhiên:

1. OLS thường không còn là ước lượng tuyến tính không chệch có phương sai nhỏ nhất trong lớp đang xét (không còn BLUE theo Gauss–Markov).
2. Công thức sai số chuẩn cổ điển dựa trên phương sai đồng nhất có thể sai.
3. Kiểm định t/F, p-value và khoảng tin cậy dùng sai số chuẩn cổ điển có thể không đáng tin cậy.
4. Dự đoán trung bình có thể vẫn hữu ích, nhưng khoảng dự đoán và mức bất định cần được tính phù hợp với cấu trúc phương sai.

Nếu ngoại sinh bị vi phạm, dạng hàm sai hoặc biến bị bỏ sót có liên quan tới X, hệ số có thể bị chệch vì những nguyên nhân khác. Robust standard errors không sửa được các vấn đề này.

### 3.3. Phân biệt phương sai thay đổi với dạng hàm sai

Residual plot có hình quạt không nhất thiết chỉ do phương sai thay đổi. Nếu mô hình bỏ sót quan hệ phi tuyến, residual có thể vừa có cấu trúc trung bình vừa có độ phân tán thay đổi. Hãy kiểm tra:

- Đường xu hướng trung bình residual theo fitted hoặc X.
- Residual theo nhóm và theo thời gian.
- Các biến/ tương tác có thể bị bỏ sót.
- Phân phối và thang đo của Y.

Nếu đường trung bình residual có dạng cong, cần xem lại mô hình trung bình có điều kiện trước hoặc đồng thời với việc xử lý variance.

## 4. Kiểm định heteroskedasticity

Đồ thị là bước đầu. Một số kiểm định thống kê có thể đánh giá dấu hiệu phương sai thay đổi, nhưng kết quả phụ thuộc giả định và kích thước mẫu. Không nên chỉ nhìn p-value để quyết định mô hình.

### 4.1. Breusch–Pagan test

Kiểm định Breusch–Pagan (BP) xem phương sai sai số có liên hệ với một hoặc nhiều biến giải thích hay không. Một dạng ý tưởng là hồi quy bình phương residual lên các biến giải thích:

\[
e_i^2=\gamma_0+\gamma_1Z_{i1}+\cdots+\gamma_qZ_{iq}+u_i.
\]

Giả thuyết:

- H_0: các hệ số độ dốc của hồi quy phụ bằng 0; không có bằng chứng phương sai phụ thuộc các biến Z được chọn.
- H_1: ít nhất một hệ số độ dốc khác 0; có dấu hiệu phương sai thay đổi theo Z.

Thống kê LM thường dựa trên nR-squared của hồi quy phụ và có xấp xỉ phân phối chi-square dưới H_0 với bậc tự do phù hợp. Phiên bản Koenker–Breusch–Pagan điều chỉnh một số yêu cầu về chuẩn tính so với phiên bản BP gốc; phần mềm có thể cung cấp cả thống kê LM và F.

BP chỉ phát hiện dạng phương sai liên hệ với các biến Z đưa vào kiểm định. Nếu chọn Z không phù hợp, kiểm định có thể bỏ sót dạng heteroskedasticity khác.

### 4.2. White test

White test tổng quát hơn bằng cách đưa các biến giải thích, bình phương và tích chéo của chúng vào hồi quy phụ. Kiểm định có thể phát hiện nhiều dạng phụ thuộc phương sai mà không cần chỉ định một dạng cụ thể đơn giản.

Đổi lại, số biến trong hồi quy phụ có thể tăng nhanh theo số biến gốc. Với mẫu nhỏ hoặc nhiều đặc trưng, kiểm định có thể thiếu ổn định hoặc gặp vấn đề bậc tự do.

### 4.3. Diễn giải p-value

Nếu p-value nhỏ hơn mức ý nghĩa đã chọn (ví dụ 0,05), ta có bằng chứng chống lại H_0 theo kiểm định và mẫu đang xét. Điều đó **không cho biết** mức độ nghiêm trọng, nguyên nhân hoặc cách sửa duy nhất.

Nếu p-value lớn, ta chưa có đủ bằng chứng để bác bỏ H_0; điều đó **không chứng minh** phương sai hoàn toàn đồng nhất. Mẫu nhỏ có thể khiến kiểm định ít công suất, và một dạng variance không nằm trong hồi quy phụ có thể bị bỏ sót.

Nên báo cáo cả đồ thị, thống kê kiểm định, p-value, cỡ mẫu, biến dùng trong hồi quy phụ và cách xử lý tiếp theo.

## 5. Các cách xử lý phương sai thay đổi

Không có một phương pháp luôn đúng. Hãy chọn theo mục tiêu: suy luận hệ số, dự đoán trung bình, dự đoán khoảng hay mô tả cơ chế sinh dữ liệu.

### 5.1. Heteroskedasticity-robust standard errors

**Sai số chuẩn vững (robust standard errors)** thay đổi cách ước lượng phương sai của hệ số để không cần giả định phương sai sai số đồng nhất theo dạng cổ điển, dưới những điều kiện tiệm cận phù hợp.

Các biến thể HC0, HC1, HC2, HC3 khác nhau ở cách hiệu chỉnh. HC3 thường được dùng như lựa chọn thận trọng trong nhiều mẫu vừa/nhỏ vì điều chỉnh ảnh hưởng leverage của quan sát; nó không bảo đảm suy luận tốt trong mọi tình huống hoặc khi n rất nhỏ.

Điểm quan trọng:

- Hệ số OLS giữ nguyên.
- Sai số chuẩn, thống kê kiểm định và khoảng tin cậy được tính lại.
- Robust SE không sửa dạng hàm sai, biến bị bỏ sót, nội sinh, tự tương quan hoặc phụ thuộc theo cụm nếu dùng sai loại covariance estimator.
- Robust SE không làm dự đoán điểm tự nhiên tốt hơn; mục tiêu chính là suy luận đáng tin hơn khi variance không đồng nhất.

Nếu sai số còn tương quan theo khách hàng, chi nhánh hoặc thời gian, cần cân nhắc covariance estimator theo cụm hoặc cấu trúc phụ thuộc thích hợp thay vì chỉ HC3.

### 5.2. Weighted least squares (WLS)

Nếu có cơ sở mô hình hóa phương sai:

\[
\operatorname{Var}(\varepsilon_i\mid X_i)=\frac{\sigma^2}{w_i},
\]

ta có thể dùng trọng số w_i tỷ lệ nghịch với phương sai:

\[
\boxed{
\widehat\beta_{\mathrm{WLS}}
=\arg\min_\beta\sum_{i=1}^{n}w_i(Y_i-X_i^\top\beta)^2.
}
\]

Quan sát có variance lớn hơn được gán trọng số nhỏ hơn; quan sát có variance nhỏ hơn được gán trọng số lớn hơn. Trọng số cần tương ứng với **nghịch đảo phương sai**, không phải mặc định là nghịch đảo độ lệch chuẩn.

WLS hữu ích khi dạng variance đã biết hoặc có thể ước lượng đáng tin cậy, ví dụ variance tăng theo bình phương quy mô. Nếu trọng số ước lượng sai, WLS có thể không cải thiện hiệu quả và thậm chí làm suy luận kém hơn. Khi ước lượng trọng số từ dữ liệu, quá trình này phải được thực hiện trong train/fold train.

### 5.3. Biến đổi biến mục tiêu

Nếu độ phân tán tăng theo mức trung bình và Y dương, log transformation hoặc một phép biến đổi khác có thể làm quan hệ phương sai ổn định hơn:

\[
Y'=\log(Y)
\quad \text{khi }Y>0.
\]

Sau biến đổi, cần kiểm tra lại dạng quan hệ và residual. Dự đoán trên thang log khi chuyển ngược có thể cần hiệu chỉnh vì:

\[
E[\exp(Z)]\ne \exp(E[Z])
\]

nói chung. Không được đơn giản lấy exp của fitted log rồi coi đó luôn là ước lượng trung bình có điều kiện trên thang gốc. Cần nêu rõ mục tiêu dự đoán (trung vị, trung bình hình học hay trung bình số học) và hiệu chỉnh phù hợp.

### 5.4. Mô hình hóa cấu trúc phương sai hoặc dùng mô hình khác

Nếu variance phụ thuộc một biến hoặc nhóm cụ thể, có thể xây dựng mô hình variance riêng, dùng GLS khi có cấu trúc covariance phù hợp, hoặc dùng mô hình có phân phối/variance phù hợp với dữ liệu. Với dữ liệu đếm, nhị phân hoặc dương lệch mạnh, mô hình tuyến tính tổng quát (GLM) có thể thích hợp hơn OLS.

Không nên biến đổi dữ liệu chỉ để đồ thị trông đẹp. Cần giải thích cách biến đổi ảnh hưởng tới diễn giải hệ số, dự đoán và khoảng bất định.

## 6. Outlier, leverage và influential observation

Ba khái niệm này liên quan nhưng không giống nhau:

- **Outlier theo Y:** quan sát có giá trị Y khác xa giá trị mô hình dự đoán, thường thể hiện qua residual lớn.
- **High leverage:** quan sát có vị trí X khác biệt so với phần lớn dữ liệu, có khả năng kéo đường hồi quy.
- **Influential observation:** quan sát mà khi bỏ nó hoặc giảm ảnh hưởng của nó, hệ số hoặc dự đoán của mô hình thay đổi đáng kể.

Một điểm có residual lớn nhưng X nằm gần trung tâm có thể là outlier nhưng không có leverage cao. Một điểm X rất xa nhưng nằm sát đường hồi quy có thể có leverage cao nhưng residual nhỏ. Điểm có cả leverage cao và residual lớn thường cần điều tra kỹ hơn.

### 6.1. Minh họa trực quan

```mermaid
flowchart TD
    A["Một quan sát bất thường"] --> B{"Residual lớn?"}
    B -->|"Có"| C["Outlier theo trục Y"]
    B -->|"Không"| D["Có thể không phải outlier theo Y"]
    C --> E{"Leverage cao?"}
    D --> E
    E -->|"Có"| F["Kiểm tra influence: Cook's D, DFFITS, DFBETAS"]
    E -->|"Không"| G["Có thể là outlier ít ảnh hưởng"]
    F --> H["Điều tra dữ liệu, miền nghiệp vụ và độ nhạy"]
```

### 6.2. Vì sao điểm leverage cao nguy hiểm?

Trong OLS:

\[
\widehat{\mathbf y}=\mathbf H\mathbf y,\qquad
\mathbf H=\mathbf X(\mathbf X^\top\mathbf X)^{-1}\mathbf X^\top
\]

khi ma trận X có hạng cột đầy đủ. H là **hat matrix**. Phần tử đường chéo h_ii là leverage của quan sát i:

\[
\boxed{h_{ii}=\mathbf x_i^\top(\mathbf X^\top\mathbf X)^{-1}\mathbf x_i.}
\]

Leverage đo mức độ vị trí của vector đặc trưng x_i khác biệt so với trung tâm hình học của thiết kế. Với mô hình có p tham số (bao gồm intercept), tổng leverage bằng p và leverage trung bình là:

\[
\frac1n\sum_{i=1}^{n}h_{ii}=\frac{p}{n}.
\]

Điểm có leverage lớn có khả năng ảnh hưởng fitted values và hệ số, nhưng leverage cao **không tự nó chứng minh điểm sai**. Một quan sát ở vùng X hiếm có thể là dữ liệu thật quan trọng để mô hình học phạm vi hoạt động rộng hơn.

### 6.3. Standardized và studentized residual

Residual thô có đơn vị của Y nên khó so sánh khi phương sai và leverage khác nhau. Một residual nội bộ được chuẩn hóa thường có dạng:

\[
r_i=\frac{e_i}{s\sqrt{1-h_{ii}}},
\]

trong đó s là ước lượng độ lệch chuẩn residual từ mô hình đầy đủ. Hệ số căn 1−h_ii điều chỉnh việc residual của điểm leverage cao có variance nhỏ hơn trong OLS.

**Externally studentized residual** (deleted studentized residual) dùng ước lượng độ lệch chuẩn được tính sau khi bỏ quan sát i:

\[
t_i=\frac{e_i}{s_{(i)}\sqrt{1-h_{ii}}},
\]

trong đó s_(i) được ước lượng từ mô hình bỏ điểm i. Chỉ số này thường hữu ích để tìm outlier vì điểm đang xét không tham gia ước lượng scale dùng để chuẩn hóa chính nó.

Quy tắc như |t_i| > 2 hoặc > 3 thường chỉ là **ngưỡng sàng lọc**. Khi kiểm tra hàng nghìn điểm, một số residual lớn có thể xuất hiện chỉ do ngẫu nhiên; nếu muốn kiểm định outlier riêng lẻ cần cân nhắc multiple testing và bối cảnh.

## 7. Các chỉ số influence quan trọng

### 7.1. Cook's distance

Cook's distance đo mức thay đổi tổng thể của fitted values khi bỏ quan sát i. Một biểu thức phổ biến trong OLS là:

\[
\boxed{
D_i=
\frac{e_i^2}{p\,\mathrm{MSE}}
\frac{h_{ii}}{(1-h_{ii})^2}.
}
\]

Ở đây p là số tham số ước lượng bao gồm intercept, MSE là mean squared error theo quy ước của mô hình và h_ii là leverage. Công thức này có thể được viết tương đương theo internally studentized residual.

Cook's D kết hợp residual và leverage: residual lớn nhưng leverage nhỏ hoặc leverage cao nhưng residual nhỏ có thể chưa tạo influence lớn; cả hai cùng cao thường làm Cook's D tăng.

Các mốc như D_i > 4/n hoặc D_i > 1 đôi khi được dùng để đánh dấu ứng viên. Đây **không phải ranh giới đúng/sai phổ quát**. Kết quả còn phụ thuộc p, thiết kế, cỡ mẫu và mục tiêu mô hình; hãy dùng chúng để ưu tiên điều tra.

### 7.2. DFFITS

DFFITS đo mức thay đổi fitted value của quan sát i khi mô hình được fit lại mà bỏ chính quan sát đó, theo đơn vị độ lệch chuẩn thích hợp. Nó nhấn mạnh ảnh hưởng của điểm lên dự đoán tại vị trí của chính điểm ấy.

Một ngưỡng sàng lọc thường gặp là:

\[
|\mathrm{DFFITS}_i|>2\sqrt{\frac{p}{n}}.
\]

Đây là quy tắc tham khảo, không phải phép kết luận tự động về lỗi dữ liệu.

### 7.3. DFBETAS

DFBETAS đo mức thay đổi của một hệ số hồi quy cụ thể khi bỏ quan sát i, chuẩn hóa theo sai số chuẩn của hệ số tương ứng. Do đó, một điểm có thể ảnh hưởng mạnh tới hệ số của biến này nhưng ít ảnh hưởng tới hệ số khác.

Ngưỡng sàng lọc thường dùng:

\[
|\mathrm{DFBETAS}_{ij}|>\frac{2}{\sqrt n}.
\]

Nếu nhiều hệ số được xét, cần xem cả số lần kiểm tra và mức độ quan trọng nghiệp vụ của hệ số.

### 7.4. Bảng so sánh

| Chỉ số | Chủ yếu đo điều gì? | Câu hỏi thực tế |
| --- | --- | --- |
| Residual thô | Sai khác Y − fitted | Mô hình dự đoán lệch bao nhiêu đơn vị? |
| Studentized residual | Residual sau điều chỉnh scale và leverage | Điểm có bất thường theo trục Y không? |
| Leverage h_ii | Vị trí X khác biệt | Điểm có nằm xa vùng đặc trưng phổ biến không? |
| Cook's distance | Thay đổi fitted toàn cục khi bỏ điểm | Bỏ điểm này thì mô hình thay đổi nhiều không? |
| DFFITS | Thay đổi fitted tại điểm i | Dự đoán tại điểm này phụ thuộc vào chính điểm đó thế nào? |
| DFBETAS | Thay đổi từng hệ số | Hệ số nào bị điểm này chi phối? |

Không nên dùng một chỉ số duy nhất để gọi một quan sát là “xấu”. Hãy đọc residual, leverage và influence cùng nhau, sau đó kiểm tra dữ liệu gốc.

## 8. Quy trình điều tra điểm ảnh hưởng mạnh

Khi một quan sát bị đánh dấu:

1. **Xác minh bản ghi gốc:** đơn vị, dấu thập phân, mã hóa, thời điểm, lỗi nhập, trùng ID hoặc phép đo thiết bị.
2. **Kiểm tra tính hợp lệ nghiệp vụ:** giá trị có thể xảy ra trong miền thực tế không? Có phải một trường hợp hiếm nhưng hợp lệ?
3. **Kiểm tra phạm vi dữ liệu:** điểm có thuộc quần thể triển khai hay là một nhóm khác cần mô hình riêng?
4. **So sánh mô hình có và không có điểm:** theo dõi thay đổi hệ số, khoảng tin cậy, fitted values và metric validation.
5. **Kiểm tra dạng hàm và biến bị bỏ sót:** điểm có cho thấy cần tương tác, phi tuyến, nhóm hoặc biến giải thích mới?
6. **Chọn cách xử lý có lý do:** sửa lỗi đã xác minh, giữ điểm hợp lệ, mô hình hóa nhóm riêng, dùng phương pháp robust hoặc phân tích độ nhạy.
7. **Ghi lại quyết định:** ID, chỉ số phát hiện, lý do giữ/loại/sửa, người xác nhận và phiên bản dữ liệu.

### Không xóa điểm chỉ vì Cook's D lớn

Một quan sát có influence cao có thể là trường hợp giá trị nhất trong dữ liệu: khách hàng doanh nghiệp lớn, căn nhà rất rộng hoặc tải máy hiếm. Nếu đó là một phần của quần thể triển khai, xóa nó có thể làm mô hình kém tổng quát ở chính vùng đó.

Nếu điểm là lỗi đo đã xác minh, sửa từ nguồn hoặc loại theo quy tắc chất lượng có thể hợp lý. Nếu là quan sát thật nhưng có leverage cao, cân nhắc thu thập thêm dữ liệu trong vùng tương tự, thêm biến mô tả, dùng mô hình khác hoặc báo cáo độ nhạy. Luôn giữ lại dấu vết của thay đổi.

## 9. Python: chẩn đoán residual, heteroskedasticity và influence

Đoạn mã sau dùng pandas, statsmodels và matplotlib. Giả sử bảng dữ liệu có biến mục tiêu price và các biến số area, age. Tên cột chỉ là ví dụ; thay bằng dữ liệu thực tế và kiểm tra missing trước khi chạy.

### 9.1. Fit OLS và tạo các chẩn đoán cơ bản

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm
import matplotlib.pyplot as plt

from statsmodels.stats.diagnostic import het_breuschpagan, het_white


# Chọn đúng các cột dùng trong mô hình và xử lý missing theo pipeline đã định.
model_data = df[["price", "area", "age"]].dropna()
X = sm.add_constant(model_data[["area", "age"]], has_constant="add")
y = model_data["price"]

ols = sm.OLS(y, X).fit()
influence = ols.get_influence()

fitted = ols.fittedvalues
residual = ols.resid
studentized = influence.resid_studentized_external
leverage = influence.hat_matrix_diag
cooks_d = influence.cooks_distance[0]
dffits = influence.dffits[0]

diagnostics = pd.DataFrame({
    "fitted": fitted,
    "residual": residual,
    "studentized_deleted": studentized,
    "leverage": leverage,
    "cooks_distance": cooks_d,
    "dffits": dffits,
}, index=model_data.index)

print(ols.summary())
print(diagnostics.sort_values("cooks_distance", ascending=False).head(10))
```

Ở đây dropna chỉ là cách làm gọn cho ví dụ. Trong dự án thật, việc loại dòng thiếu phải được quyết định theo cơ chế thiếu và mục tiêu; có thể cần imputation được fit trên train. Không nên dùng complete-case một cách mặc định.

### 9.2. Vẽ residual plots và Q-Q plot

```python
from statsmodels.graphics.gofplots import qqplot

fig, axes = plt.subplots(2, 2, figsize=(12, 9))

# Residual versus fitted.
axes[0, 0].scatter(fitted, residual, alpha=0.6)
axes[0, 0].axhline(0, linestyle="--")
axes[0, 0].set_title("Residual vs fitted")
axes[0, 0].set_xlabel("Fitted value")
axes[0, 0].set_ylabel("Residual")

# Residual theo một biến giải thích.
axes[0, 1].scatter(model_data["area"], residual, alpha=0.6)
axes[0, 1].axhline(0, linestyle="--")
axes[0, 1].set_title("Residual vs area")
axes[0, 1].set_xlabel("Area")
axes[0, 1].set_ylabel("Residual")

# Scale-location: căn bậc hai trị tuyệt đối studentized residual.
scale_location = np.sqrt(np.abs(influence.resid_studentized_internal))
axes[1, 0].scatter(fitted, scale_location, alpha=0.6)
axes[1, 0].set_title("Scale-location")
axes[1, 0].set_xlabel("Fitted value")
axes[1, 0].set_ylabel("Sqrt(|standardized residual|)")

# Q-Q plot.
qqplot(residual, line="45", ax=axes[1, 1])
axes[1, 1].set_title("Q-Q plot of residuals")

plt.tight_layout()
plt.show()
```

Scale-location plot dùng căn bậc hai trị tuyệt đối residual chuẩn hóa để quan sát sự thay đổi độ phân tán. Các đồ thị nên được đọc cùng nhau: một đồ thị không có hình phễu không bảo đảm variance đồng nhất theo mọi biến hoặc nhóm.

### 9.3. Breusch–Pagan và White test

```python
bp_lm, bp_lm_pvalue, bp_f, bp_f_pvalue = het_breuschpagan(
    ols.resid,
    ols.model.exog,
)

white_lm, white_lm_pvalue, white_f, white_f_pvalue = het_white(
    ols.resid,
    ols.model.exog,
)

print("Breusch-Pagan LM:", bp_lm, "p-value:", bp_lm_pvalue)
print("Breusch-Pagan F:", bp_f, "p-value:", bp_f_pvalue)
print("White LM:", white_lm, "p-value:", white_lm_pvalue)
print("White F:", white_f, "p-value:", white_f_pvalue)
```

Các hàm trên nhận ma trận exog của mô hình; ma trận có intercept như trong ví dụ. Kết quả phụ thuộc mẫu, số biến và cách chỉ định hồi quy phụ. Hãy báo cả p-value lẫn đồ thị và không diễn giải p-value lớn thành bằng chứng chắc chắn không có heteroskedasticity.

### 9.4. Sai số chuẩn vững HC3

```python
# Giữ nguyên hệ số OLS, tính lại covariance và standard errors kiểu HC3.
ols_hc3 = ols.get_robustcov_results(cov_type="HC3")
print(ols_hc3.summary())
```

So sánh hệ số giữa ols và ols_hc3 sẽ cho thấy chúng giữ nguyên, trong khi sai số chuẩn, thống kê kiểm định và khoảng tin cậy có thể thay đổi. Nếu dữ liệu có phụ thuộc theo nhóm hoặc thời gian, HC3 đơn thuần có thể chưa đủ.

### 9.5. Đánh dấu điểm cần xem xét

```python
n = int(ols.nobs)
p = int(ols.df_model + 1)  # Số tham số, tính cả intercept.

candidate = diagnostics.copy()
candidate["flag_large_studentized"] = (
    candidate["studentized_deleted"].abs() > 3
)
candidate["flag_high_leverage"] = (
    candidate["leverage"] > 2 * p / n
)
candidate["flag_cooks_heuristic"] = (
    candidate["cooks_distance"] > 4 / n
)

to_review = candidate[
    candidate[
        [
            "flag_large_studentized",
            "flag_high_leverage",
            "flag_cooks_heuristic",
        ]
    ].any(axis=1)
]

print(to_review.sort_values("cooks_distance", ascending=False))
```

Các ngưỡng 3, 2p/n và 4/n chỉ là **quy tắc đánh dấu ứng viên**. Không xóa các dòng được in ra chỉ dựa vào cờ này; cần điều tra bản ghi, kiểm tra độ nhạy và quyết định theo mục tiêu triển khai.

## 10. Đọc kết quả chẩn đoán trong một tình huống thực tế

Giả sử mô hình dự đoán giá nhà từ diện tích và tuổi nhà. Sau khi fit:

- Residual versus fitted cho thấy độ phân tán tăng khi giá dự đoán cao.
- Breusch–Pagan có p-value nhỏ.
- Một số căn nhà rất lớn có leverage cao.
- Một căn nhà có residual studentized lớn và Cook's D vượt ngưỡng sàng lọc.

Không nên gộp tất cả thành kết luận “có outlier nên xóa”. Hãy tách câu hỏi:

1. **Phương sai thay đổi:** sai số tuyệt đối tăng theo quy mô nhà hay do một biến/nhóm bị bỏ sót? Nếu chỉ cần suy luận hệ số, thử HC3; nếu variance có dạng ước lượng hợp lý, đánh giá WLS.
2. **Leverage cao:** nhà lớn có phải một phần hợp lệ của thị trường cần dự đoán? Nếu có, cần đủ dữ liệu ở phân khúc này hoặc xem xét mô hình riêng/phi tuyến.
3. **Residual lớn:** có lỗi nhập diện tích, giá, đơn vị hoặc thời điểm không? Nếu dữ liệu đúng, điểm có thể là trường hợp hiếm nhưng hợp lệ.
4. **Ảnh hưởng lên hệ số:** so sánh hệ số và khoảng tin cậy khi giữ/bỏ điểm như một phân tích độ nhạy, không dùng phiên bản bỏ điểm làm kết quả chính nếu không có căn cứ.
5. **Khái quát hóa:** đánh giá trên tập validation/test đại diện cho phân phối triển khai, đặc biệt ở vùng giá trị lớn.

Một báo cáo tốt có thể kết luận rằng mô hình có bằng chứng phương sai thay đổi, một số quan sát có influence cao nhưng được xác minh hợp lệ, và sai số chuẩn HC3 được dùng cho suy luận. Kết luận như vậy rõ ràng hơn việc chỉ liệt kê một ngưỡng rồi xóa điểm.

## 11. Những lỗi thường gặp

| Nhầm lẫn | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| Residual train bằng 0 trung bình nên mô hình không chệch | Đây là tính chất đại số của OLS có intercept | Kiểm tra dạng hàm, ngoại sinh và dữ liệu ngoài mẫu |
| Residual lớn đồng nghĩa điểm có influence lớn | Có thể leverage thấp nên ít kéo hệ số | Xem thêm leverage, Cook's D, DFFITS/DFBETAS |
| Leverage cao nghĩa dữ liệu sai | Điểm có thể hợp lệ nhưng nằm ở vùng X hiếm | Kiểm tra nguồn và miền nghiệp vụ |
| Cook's D lớn là phải xóa | Ngưỡng chỉ sàng lọc; điểm có thể là trường hợp quan trọng | Điều tra và phân tích độ nhạy |
| Heteroskedasticity làm OLS luôn chệch | Không tự động nếu điều kiện ngoại sinh và dạng kỳ vọng đúng | Phân biệt chệch hệ số với sai số chuẩn/hiệu quả |
| Robust SE sửa được mô hình sai | Chỉ điều chỉnh covariance dưới điều kiện phù hợp | Sửa dạng hàm, biến bị bỏ sót, nội sinh và phụ thuộc riêng |
| p-value BP lớn chứng minh variance đồng nhất | Có thể thiếu công suất hoặc sai dạng hồi quy phụ | Kết hợp đồ thị, thiết kế và nhiều bằng chứng |
| Q-Q plot không thẳng nghĩa là OLS vô dụng | Chuẩn tính chủ yếu liên quan suy luận hữu hạn mẫu, không phải điều kiện duy nhất của hệ số | Xem mục tiêu, cỡ mẫu và các giả định khác |
| Xóa mọi điểm ngoài 3 độ lệch chuẩn | Có thể loại nhầm nhóm hợp lệ hoặc điểm quan trọng | Dùng studentized residual, leverage và điều tra nghiệp vụ |
| Chọn WLS với trọng số tùy ý | Trọng số sai có thể làm ước lượng kém hiệu quả | Mô hình hóa variance và xác minh cách tính trọng số |
| Dùng dữ liệu test để tìm điểm ảnh hưởng rồi xóa | Làm thay đổi tập đánh giá và có thể gây leakage | Khóa quy tắc xử lý từ train, giữ test độc lập |

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tính residual

Một mô hình có các giá trị:

| i | Y thực tế | Y dự đoán |
| --- | ---: | ---: |
| 1 | 120 | 110 |
| 2 | 95 | 100 |
| 3 | 150 | 130 |
| 4 | 80 | 90 |

1. Tính residual từng quan sát.
2. Residual dương và âm có ý nghĩa gì?
3. Tổng residual bằng 0 không phải điều kiện bắt buộc cho mọi mô hình hồi quy. Nêu trường hợp OLS nào có tổng residual bằng 0.

### Bài 2 — Nhận diện heteroskedasticity

Một mô hình dự đoán chi phí sửa chữa. Đồ thị residual versus fitted cho thấy các residual quanh 0 ở fitted thấp nhưng phân tán rộng hơn rõ rệt ở fitted cao.

1. Giả định nào đang bị nghi ngờ?
2. Nếu điều kiện ngoại sinh vẫn đúng và dạng trung bình được chỉ định phù hợp, hệ số OLS có tự động bị chệch không?
3. Nêu hai hướng xử lý và mục tiêu chính của từng hướng.

### Bài 3 — Outlier, leverage hay influence?

Ba quan sát có đặc điểm:

- A: residual rất lớn, X gần trung tâm.
- B: residual nhỏ, X nằm rất xa vùng dữ liệu còn lại.
- C: residual lớn và leverage cao.

Với mỗi điểm, hãy mô tả điều có thể kết luận, chỉ số cần kiểm tra tiếp và vì sao chưa thể quyết định xóa.

### Bài 4 — Chọn chỉ số influence

Ghép chỉ số với câu hỏi:

1. Điểm có vị trí X khác biệt đến mức nào?
2. Bỏ điểm thì fitted values tổng thể thay đổi ra sao?
3. Bỏ điểm thì một hệ số cụ thể thay đổi bao nhiêu sai số chuẩn?
4. Residual có bất thường sau khi chuẩn hóa theo leverage và scale không?

Chọn từ: leverage, Cook's distance, DFBETAS, externally studentized residual.

### Bài 5 — Diễn giải kiểm định

Breusch–Pagan cho p-value 0,012 ở mức ý nghĩa 5%.

1. Quyết định thống kê là gì?
2. Kết quả có chứng minh mọi dạng phương sai thay đổi đều đã được phát hiện không?
3. Có thể kết luận hệ số OLS bị chệch không? Vì sao?
4. Nếu mục tiêu là suy luận hệ số và các giả định khác phù hợp, nên cân nhắc gì?

### Bài 6 — Điều tra điểm ảnh hưởng mạnh

Một quan sát có Cook's D lớn hơn 4/n, diện tích nhà cao hơn phần lớn mẫu và residual studentized là 1,1. Hồ sơ xác nhận diện tích và giá đều hợp lệ.

1. Có thể gọi điểm này là outlier theo Y dựa trên residual đã cho không?
2. Điểm có thể có leverage cao không?
3. Vì sao Cook's D vẫn có thể cao dù residual không lớn?
4. Đề xuất cách xử lý và cách báo cáo.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Residual lần lượt là +10, −5, +20, −10. Dương nghĩa mô hình dự đoán thấp; âm nghĩa mô hình dự đoán cao. OLS có intercept, không ràng buộc, fit trên cùng các dòng đang xét có tổng residual bằng 0 theo điều kiện bậc nhất.

**Bài 2.** (1) Phương sai sai số có điều kiện không đổi. (2) Không tự động chệch nếu dạng kỳ vọng và ngoại sinh phù hợp; nhưng sai số chuẩn cổ điển có thể sai và OLS không còn hiệu quả nhất. (3) HC3 điều chỉnh sai số chuẩn cho suy luận; WLS dùng trọng số nghịch đảo variance khi có mô hình variance đáng tin.

**Bài 3.** A có thể là outlier residual nhưng leverage thấp, cần studentized residual và kiểm tra dữ liệu. B có leverage cao nhưng residual nhỏ, chưa chắc ảnh hưởng mạnh; kiểm tra Cook's D/DFBETAS. C có cả hai dấu hiệu, cần xem influence diagnostics và xác minh nghiệp vụ. Không điểm nào được xóa chỉ dựa vào mô tả.

**Bài 4.** (1) Leverage. (2) Cook's distance. (3) DFBETAS. (4) Externally studentized residual.

**Bài 5.** (1) Bác bỏ H_0 ở mức 5%, có bằng chứng heteroskedasticity theo dạng kiểm định. (2) Không; kiểm định chỉ xét hồi quy phụ và mẫu hiện tại. (3) Không thể kết luận hệ số chệch chỉ từ kiểm định này; heteroskedasticity không tự gây chệch nếu điều kiện ngoại sinh phù hợp. (4) Cân nhắc robust SE như HC3; vẫn xem dạng hàm và phụ thuộc dữ liệu.

**Bài 6.** (1) Studentized residual 1,1 không phải dấu hiệu residual cực lớn theo quy tắc sàng lọc thường dùng. (2) Có thể, vì diện tích xa trung tâm. (3) Cook's D kết hợp residual và leverage; leverage lớn có thể khiến điểm ảnh hưởng fitted values/hệ số. (4) Giữ điểm nếu hợp lệ, kiểm tra độ nhạy và dữ liệu phân khúc nhà lớn, xem lại dạng mô hình, báo rõ leverage/influence và lý do không loại.

</details>

## Tổng kết

- **Residual** là giá trị thật trừ fitted value; residual plot giúp phát hiện dạng hàm chưa phù hợp, phương sai thay đổi, phụ thuộc hoặc điểm bất thường.
- **Heteroskedasticity** là phương sai sai số có điều kiện không đồng nhất. Nếu điều kiện ngoại sinh và dạng trung bình phù hợp, nó không tự động làm hệ số OLS chệch, nhưng có thể làm sai sai số chuẩn cổ điển và giảm hiệu quả.
- **Robust SE** điều chỉnh suy luận; **WLS** dùng trọng số nghịch đảo phương sai khi cấu trúc variance có cơ sở; biến đổi Y hoặc mô hình khác cần được đánh giá theo mục tiêu và thang đo.
- **Outlier, leverage và influence** là ba khái niệm khác nhau. Hãy kết hợp studentized residual, leverage, Cook's distance, DFFITS và DFBETAS để tìm ứng viên cần điều tra.
- Ngưỡng influence là quy tắc sàng lọc, không phải lệnh xóa. Kiểm tra nguồn, ý nghĩa nghiệp vụ, độ nhạy hệ số và hiệu năng ngoài mẫu trước khi quyết định.

Chẩn đoán hồi quy có giá trị khi biến dấu hiệu thống kê thành câu hỏi có thể kiểm chứng về dữ liệu và mô hình. Hãy giải thích residual đang cho thấy điều gì, xác minh các quan sát bất thường và báo rõ giới hạn của suy luận để mô hình đáng tin cậy hơn khi áp dụng vào thực tế.
