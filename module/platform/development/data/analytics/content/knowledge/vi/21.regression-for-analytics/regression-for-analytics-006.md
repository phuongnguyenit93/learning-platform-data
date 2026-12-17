# Đa cộng tuyến và độ ổn định của ước lượng

> **Điểm cốt lõi:** **Đa cộng tuyến** (*multicollinearity*) xảy ra khi một biến giải thích trong mô hình hồi quy có thể được dự đoán tốt bằng **tổ hợp các biến giải thích khác**. Khi đó, dữ liệu chứa ít thông tin để **tách riêng hệ số** của từng biến: hệ số có thể rất nhạy với thay đổi nhỏ của dữ liệu, có sai số chuẩn lớn hoặc đổi dấu, dù **dự báo trên những tổ hợp biến đã quan sát** vẫn khá ổn định. Đa cộng tuyến không tự chứng minh mô hình vô dụng, cũng không tự cho biết biến nào gây ra kết quả.

Bài thuộc chương **Hồi quy cho phân tích** của module **DATA_ANALYTICS**. Trong công việc phân tích dữ liệu, ta chuyển câu hỏi kinh doanh thành kế hoạch, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Chủ đề này đặc biệt quan trọng khi một mô hình được dùng để **giải thích tác động riêng của từng yếu tố**, ví dụ chi quảng cáo so với lượt tiếp cận, thay vì chỉ **dự báo kết quả**.

**Sau bài học, bạn có thể:**

1. Phân biệt **đa cộng tuyến hoàn hảo**, **gần đa cộng tuyến** và tương quan giữa biến giải thích với biến mục tiêu.
2. Giải thích đa cộng tuyến làm ảnh hưởng đến **phương sai/sai số chuẩn của hệ số**, dấu hệ số, khoảng tin cậy và độ ổn định qua các mẫu.
3. Tính và diễn giải **ma trận tương quan**, **VIF**, **tolerance**, **rank** và **condition number**.
4. Dùng dữ liệu minh họa tự chứa chứng minh **một thay đổi rất nhỏ trong `y` có thể làm hệ số OLS thay đổi mạnh**, trong khi dự báo trong vùng dữ liệu vẫn gần nhau.
5. Chọn cách xử lý phù hợp với mục tiêu **diễn giải nhân quả, ước lượng liên hệ hay dự báo**; hiểu vai trò và giới hạn của Ridge/Lasso/PCA và việc thiết kế thêm dữ liệu.
6. Báo cáo kết quả trung thực về **đơn vị, grain, rủi ro ngoại suy, độ bất định, chất lượng dữ liệu và giới hạn khuyến nghị**.

## 1. Bắt đầu từ câu hỏi kinh doanh: dự báo hay giải thích?

Giả sử nhóm kinh doanh của một nền tảng cho thuê muốn xem doanh thu chiến dịch liên quan thế nào đến:

- `ad_spend_million`: chi phí quảng cáo, đơn vị **triệu VND**;
- `reach_thousand`: số lượt tiếp cận chiến dịch, đơn vị **nghìn lượt**;
- `revenue_million`: doanh thu ghi nhận, đơn vị **triệu VND**.

Chi phí quảng cáo và lượng tiếp cận thường tăng cùng nhau: chi nhiều tiền thường mua được nhiều lượt tiếp cận. Vì vậy, hai biến giải thích có thể gần như **mang cùng thông tin về quy mô chiến dịch**.

Đó là vấn đề khác nhau tùy mục tiêu:

| Câu hỏi cần trả lời | Có thật sự cần tách riêng hệ số từng biến? | Tiêu chí chính |
|---|---|---|
| “Dựa vào thông tin chiến dịch, dự báo doanh thu kỳ tới được không?” | **Không nhất thiết.** Hai biến có thể đồng thời hữu ích nếu dự báo ngoài mẫu tốt. | Sai số trên tập đánh giá hợp lệ; khả năng tổng quát; ổn định của dự báo. |
| “Tăng thêm 1 triệu VND chi quảng cáo **và giữ reach cố định** liên quan đến doanh thu thay đổi thế nào?” | **Có.** Cần dữ liệu đủ biến thiên độc lập để xác định hệ số có điều kiện. | Hệ số, SE, CI, dấu, miền dữ liệu được hỗ trợ. |
| “Nếu thực sự **can thiệp tăng ngân sách**, doanh thu sẽ tăng bao nhiêu?” | **Có**, nhưng đa cộng tuyến chỉ là một vấn đề. | Thiết kế nhân quả, confounding, biến trung gian, sự can thiệp khả thi. |
| “Đội vận hành cần phân bổ nguồn lực theo quy mô chiến dịch ra sao?” | Có thể chỉ cần một thước đo tổng hợp hoặc dự báo tổng. | Tính ổn định, dễ giải thích, chi phí đo lường. |

**Không suy diễn nhân quả từ hệ số hồi quy:** Trong dữ liệu quan sát, chi quảng cáo có thể tăng vì doanh thu kỳ trước cao, mùa vụ hoặc thị trường tiềm năng; reach có thể là kết quả của chính chi quảng cáo. Đa cộng tuyến không thay thế việc lập sơ đồ quan hệ nhân quả và xác định estimand.

### Hợp đồng dữ liệu trước khi mô hình hóa

- **Grain:** một chiến dịch hợp lệ (`campaign_id`), một dòng. Nếu nhiều bản ghi về cùng chiến dịch bị join một–nhiều, phải tổng hợp về đúng grain.
- **Thời điểm:** định nghĩa chi phí và reach trong khoảng đo **trước hoặc phù hợp với thời điểm dự báo**; không dùng thông tin tương lai cho mô hình dự báo vận hành.
- **Doanh thu:** một đơn vị tiền tệ và một quy tắc nhất quán cho hoàn tiền, hủy, thuế và cửa sổ ghi nhận.
- **Độ đầy đủ:** phân biệt 0 thật với `NULL`; không thay thiếu tiền hoặc reach bằng 0 mà không có quy tắc.
- **Thiết kế quan sát:** các chiến dịch cùng nhóm khách, thị trường hoặc thời kỳ có thể phụ thuộc; SE IID của OLS không tự xử lý dữ liệu theo cụm/thời gian.
- **Mục tiêu:** mô tả liên hệ có điều kiện, dự báo hay tác động của một can thiệp thực sự? Cùng một bảng dữ liệu có thể cần các mô hình khác nhau.

Tất cả số liệu ở bài này là **dữ liệu giả định để học**, không phải dữ liệu doanh nghiệp thật.

## 2. Đa cộng tuyến nằm trong ma trận X, không phải trong y

Một mô hình hồi quy tuyến tính có chặn:

\[
y_i=\beta_0+\beta_1x_{1i}+\beta_2x_{2i}+\varepsilon_i.
\]

Trong ký hiệu ma trận:

\[
\mathbf y=\mathbf X\boldsymbol\beta+\boldsymbol\varepsilon.
\]

**Đa cộng tuyến** nói về **các cột trong `\mathbf X`**, tức các biến giải thích. Nó không có nghĩa “`x` tương quan mạnh với `y`”; tương quan giữa biến giải thích và mục tiêu là khái niệm khác.

### 2.1. Hai dạng cần phân biệt

**Đa cộng tuyến hoàn hảo:** một cột của `\mathbf X` là tổ hợp tuyến tính **chính xác** của các cột khác. Ví dụ:

\[
x_2=2x_1,\quad\text{hoặc}\quad x_3=x_1+x_2.
\]

Khi `\mathbf X` **không đủ hạng cột** (*not full column rank*), các hệ số riêng không được nhận diện duy nhất. Với OLS thông thường, `(\mathbf X^\top\mathbf X)^{-1}` không tồn tại. Một thư viện có thể trả ra một nghiệm nhờ **pseudoinverse**, nhưng không có nghĩa dữ liệu đã xác định được một bộ hệ số duy nhất.

**Gần đa cộng tuyến:** một cột **gần** là tổ hợp tuyến tính của các cột khác, nhưng không chính xác. `\mathbf X` có thể vẫn đủ hạng, nên OLS có nghiệm duy nhất, song hệ số dễ bị nhiễu làm thay đổi mạnh.

### 2.2. Vì sao đa cộng tuyến làm hệ số thiếu ổn định?

Trong mô hình tuyến tính với `E(\varepsilon\mid X)=0`, phương sai sai số có điều kiện đồng nhất `\sigma^2` và sai số không tương quan có điều kiện theo `X`, khi `X` đủ hạng:

\[
\widehat{\boldsymbol\beta}
=(X^\top X)^{-1}X^\top y,
\]

\[
\operatorname{Var}(\widehat{\boldsymbol\beta}\mid X)
=\sigma^2(X^\top X)^{-1}.
\]

Nếu các cột `X` gần phụ thuộc tuyến tính, `X^\top X` có hướng với trị riêng rất nhỏ; phép nghịch đảo **khuếch đại nhiễu** theo các hướng ấy.

Hệ quả có thể thấy:

- Hệ số riêng có **SE lớn**, khoảng tin cậy rộng, hệ số `t` nhỏ dù mô hình dự báo chung tốt.
- Dấu của một hệ số có thể đảo sau khi thay vài dòng, thay đổi kỳ đo hoặc thêm/bớt một biến rất giống nó.
- Nhiều tổ hợp hệ số tạo ra **giá trị dự báo gần như giống nhau** trên những `X` quan sát được.
- Ước lượng riêng tác động của việc thay đổi **một biến trong khi giữ các biến khác cố định** có thể khó bảo vệ, vì dữ liệu hầu như không có tình huống như vậy.

**Điểm quan trọng:** Dưới các giả định OLS tiêu chuẩn và `X` đủ hạng, **bản thân đa cộng tuyến không tự tạo độ chệch (bias) cho hệ số OLS**. Vấn đề chủ yếu là **phương sai/độ chính xác**, độ nhạy số học và khả năng diễn giải có điều kiện. Bias vẫn có thể xuất hiện vì confounding, biến bị bỏ sót, sai mô hình, đo sai hoặc chọn mẫu.

## 3. Một bộ dữ liệu tự chứa: hai biến gần như trùng nhau

Có **8 chiến dịch độc lập theo giả định minh họa**; đây chỉ là các số được thiết kế để nhìn rõ hình học OLS. Không dùng chúng để kết luận gì về một nền tảng thật.

| campaign_id | ad_spend_million (`x_1`) | reach_thousand (`x_2`) | revenue_million (`y`) |
|---|---:|---:|---:|
| C01 | 1 | 1,1 | 103,5 |
| C02 | 2 | 1,9 | 105,5 |
| C03 | 3 | 2,9 | 109,5 |
| C04 | 4 | 4,1 | 111,5 |
| C05 | 5 | 5,1 | 114,5 |
| C06 | 6 | 5,9 | 118,5 |
| C07 | 7 | 6,9 | 120,5 |
| C08 | 8 | 8,1 | 124,5 |
| **Tổng** | **36** | **36,0** | **908,0** |

Hai biến giải thích gần như giống nhau theo số học. Dãy được tạo bởi:

\[
x_1=(1,2,3,4,5,6,7,8),
\]

\[
v=(1,-1,-1,1,1,-1,-1,1),
\qquad x_2=x_1+0{,}1v.
\]

Đặt thêm:

\[
u=(1,-1,1,-1,-1,1,-1,1),
\qquad y=100+3x_1+0{,}5u.
\]

**Vì sao cố tình thiết kế như vậy?** Vector `v` có tổng bằng 0 và trực giao với phần đã trừ trung bình của `x_1`; vector `u` có tổng bằng 0 và trực giao với cả phần đã trừ trung bình của `x_1` lẫn `v`. Nhờ đó, ta có thể chứng minh các hệ số hồi quy và phần dư **bằng đại số**, không cần dựa vào một con số ngẫu nhiên khó đối soát.

**Không diễn giải `u` thành nhiễu thực đã được kiểm định IID.** Mẫu chỉ có 8 dòng, được dựng có chủ đích để minh họa độ nhạy; mọi SE từ OLS bên dưới là **SE danh nghĩa theo giả định mô hình**, không phải kết quả nghiên cứu thực nghiệm.

## 4. Tương quan rất cao, nhưng cần diễn giải đúng

Với `x_1` từ 1 tới 8, trung bình là `4,5` và tổng bình phương đã trừ trung bình:

\[
S_{11}=\sum_i(x_{1i}-4{,}5)^2=42.
\]

Đối với `v`:

\[
\sum_i v_i=0,\qquad
\sum_i v_i^2=8,\qquad
\sum_i(x_{1i}-4{,}5)v_i=0.
\]

Vì `x_2=x_1+0{,}1v`:

\[
\begin{aligned}
S_{22}&=\sum_i(x_{2i}-4{,}5)^2
=42+(0{,}1)^2\times8
=42{,}08,\\
S_{12}&=\sum_i(x_{1i}-4{,}5)(x_{2i}-4{,}5)
=42.
\end{aligned}
\]

Hệ số tương quan Pearson:

\[
r_{12}=\frac{S_{12}}{\sqrt{S_{11}S_{22}}}
=\frac{42}{\sqrt{42\times42{,}08}}
\approx\boxed{0{,}99905}.
\]

Mức tương quan gần +1 cho thấy hai biến có quan hệ tuyến tính rất chặt. Nhưng:

- **Tương quan cao là dấu hiệu**, chưa nói ngay nó gây vấn đề gì cho quyết định kinh doanh.
- **Tương quan từng cặp thấp không loại trừ đa cộng tuyến nhiều biến.** Ví dụ `x_1` và `x_2` không tương quan nhưng `x_3=x_1+x_2` thì ba biến vẫn phụ thuộc tuyến tính hoàn hảo.
- Tương quan cao có thể do **thiết kế đo** (hai biến là hai cách đo cùng quy mô), **quy trình nghiệp vụ** hoặc **lỗi pipeline** như join/định dạng lặp.
- Cần kiểm tra liên hệ giữa **các predictor**, không nhầm với tương quan giữa predictor và doanh thu `y`.

## 5. VIF: đo mức độ thiếu biến thiên riêng

**Variance inflation factor (VIF)** của predictor `x_j` trong hồi quy tuyến tính có chặn được định nghĩa:

\[
\operatorname{VIF}_j
=\frac{1}{1-R_j^2},
\]

trong đó `R_j^2` là hệ số xác định khi **hồi quy predictor `x_j` lên các predictor còn lại và chặn** (*auxiliary regression*).

Diễn giải: nếu `x_j` gần được dự đoán hoàn toàn bởi các biến còn lại, `R_j^2` gần 1, **VIF tăng rất cao**; ít biến thiên của `x_j` còn lại để phân biệt hệ số riêng.

### 5.1. Tính VIF trên ví dụ

Với **chỉ hai biến giải thích**, `R_1^2=R_2^2=r_{12}^2`. Ta vừa có:

\[
r_{12}^2
=\frac{42}{42{,}08}
=\frac{525}{526}
\approx0{,}99810.
\]

Suy ra:

\[
\operatorname{VIF}_1
=\operatorname{VIF}_2
=\frac{1}{1-525/526}
=\boxed{526}.
\]

**Tolerance** (*phần biến thiên riêng*) theo định nghĩa `1/\operatorname{VIF}`:

\[
\operatorname{Tolerance}
=1-\frac{525}{526}
=\frac1{526}
\approx0{,}00190.
\]

Nghĩa là chỉ khoảng **0,19% phương sai của một predictor** không được giải thích bởi predictor còn lại trong hồi quy phụ trợ. Đây là cách diễn giải đúng ở mô hình tuyến tính đang xét; không có nghĩa “chỉ 0,19% khách hàng độc lập”.

### 5.2. VIF 526 nên hiểu như thế nào?

Dưới các giả định OLS tiêu chuẩn và **giữ nguyên** phương sai sai số, thang đo của predictor và lượng biến thiên của predictor đó, VIF ≈ 526 tương ứng **hệ số khuếch đại phương sai của hệ số riêng** so với tình huống không có cộng tuyến tương ứng. Sai số chuẩn (căn phương sai) có thể bị khuếch đại theo `\sqrt{526}\approx22{,}9` lần trong phép so sánh giả định đó.

**Không** nói “SE tăng 526 lần”. Cũng không dùng VIF như xác suất lỗi, p-value hoặc tỷ lệ thiếu dữ liệu.

Các mốc VIF như **5** hay **10** đôi khi được dùng làm dấu hiệu rà soát, **không phải ngưỡng đúng sai tuyệt đối**. Một predictor có VIF cao vẫn có thể hữu ích cho dự báo; một predictor có VIF thấp vẫn có thể bị confounding hoặc sai đặc tả mô hình.

### 5.3. VIF phụ thuộc cách xây mô hình

- VIF phải được tính trên **đúng các predictor thực sự đưa vào mô hình** (sau chọn mẫu, biến đổi, mã hóa danh mục), không chỉ bảng nguồn.
- Khi dùng intercept, auxiliary regression cũng cần **intercept**, nếu không công thức và diễn giải có thể sai.
- Với tương tác, đa thức, nhóm biến giả hoặc mô hình không tuyến tính, VIF thông thường vẫn giúp xem sự phụ thuộc trong **ma trận thiết kế**, nhưng phải diễn giải phù hợp; đôi khi cần chỉ số nhóm như generalized VIF.
- **Chuẩn hóa bằng nhân chia đơn vị không tự giảm VIF** khi biến đổi tuyến tính của từng cột và thiết kế giữ nguyên. Trái lại, **trừ trung bình trước khi tạo đa thức/tương tác** có thể thay đổi phụ thuộc do cách tham số hóa.
- Không được tính VIF trên `y`: nó là chỉ số đối với các **biến giải thích**.

## 6. Condition number, singular values và full rank

VIF chỉ ra vấn đề của **từng predictor**. Condition number cho thấy ma trận thiết kế nhạy đến mức nào theo các hướng tuyến tính.

Với ma trận đã **center và scale** các predictor, ký hiệu các singular values lớn nhất và nhỏ nhất là `s_{\max},s_{\min}`:

\[
\kappa(X_{\mathrm{scaled}})
=\frac{s_{\max}}{s_{\min}}.
\]

- Nếu `s_{\min}=0`, ma trận không đủ hạng trong phần predictor; có sự phụ thuộc tuyến tính hoàn hảo.
- Nếu `s_{\min}` rất nhỏ, việc ước lượng một số tổ hợp hệ số có thể nhạy với nhiễu.
- Condition number của `X^\top X` xấp xỉ **bình phương** condition number của `X` khi ma trận đủ hạng.

**Điểm dễ nhầm:** Condition number của ma trận thô với intercept có thể lớn chỉ vì predictor đo bằng các **đơn vị/thang đo rất khác nhau**. Do đó cần xem kết quả trên ma trận predictor đã **trừ trung bình và chuẩn hóa**, cùng cách mã hóa phù hợp, không áp một ngưỡng vô điều kiện lên mọi thiết kế.

Với **hai predictor đã chuẩn hóa** có tương quan `r>0`, trị riêng của ma trận tương quan là `1+r` và `1-r`. Condition number của ma trận predictor chuẩn hóa có dạng:

\[
\kappa
=\sqrt{\frac{1+r}{1-r}}.
\]

Với `r\approx0,99905` ở ví dụ, `\kappa` **lớn hơn 45**. Con số lớn thể hiện cùng vấn đề **một hướng biến thiên rất ít** mà VIF đã nêu. Không có một ngưỡng condition number duy nhất chứng minh mô hình tốt hay xấu trong mọi mục tiêu.

### Dummy variable trap

Nếu có ba thị trường A/B/C, đưa **cả ba cột one-hot** cùng với **intercept** sẽ tạo quan hệ:

\[
1=\mathbf1(\text{A})+\mathbf1(\text{B})+\mathbf1(\text{C}).
\]

Đây là **đa cộng tuyến hoàn hảo**. Thường chọn một mức tham chiếu và bỏ một dummy (hoặc bỏ intercept theo một tham số hóa nhất quán). Không được tùy tiện xóa một biến confounder quan trọng chỉ vì VIF cao mà không xét thay đổi estimand.

## 7. Minh họa trọng tâm: hệ số đổi mạnh nhưng fitted value ít đổi

Ta giữ nguyên toàn bộ **8 chiến dịch và hai predictor** ở mục 3. Dữ liệu gốc được thiết kế:

\[
y=100+3x_1+0{,}5u.
\]

Do `u` trực giao với intercept, `x_1` và `x_2=x_1+0{,}1v`, phương trình OLS có chặn cho **dữ liệu gốc** là:

\[
\boxed{\hat y=100+3x_1+0x_2}.
\]

Tức hệ số riêng (đơn vị phù hợp) là:

| Hệ số | OLS trên dữ liệu gốc |
|---|---:|
| Intercept | **100** |
| `\hat\beta_{\mathrm{spend}}` | **+3** |
| `\hat\beta_{\mathrm{reach}}` | **0** |

**Giả sử có một nhiễu đo lường nhỏ hoặc cập nhật dữ liệu**: thay `y` bằng `y'=y+0{,}2v`. Vì `v_i` chỉ bằng ±1 nên **mỗi doanh thu quan sát chỉ đổi 0,2 triệu VND về trị tuyệt đối**.

Mặt khác:

\[
x_2-x_1=0{,}1v
\quad\Longrightarrow\quad
0{,}2v=2(x_2-x_1).
\]

Suy ra:

\[
\begin{aligned}
y'
&=100+3x_1+0{,}5u+2(x_2-x_1)\\
&=100+1x_1+2x_2+0{,}5u.
\end{aligned}
\]

Vì `u` vẫn trực giao với các predictor, hồi quy OLS cho dữ liệu **đã nhiễu nhẹ** trả:

\[
\boxed{\hat y'=100+1x_1+2x_2}.
\]

### 7.1. So hai ước lượng

| Đại lượng | Mô hình gốc | Mô hình sau nhiễu nhỏ | Thay đổi |
|---|---:|---:|---:|
| Intercept | 100 | 100 | 0 |
| Hệ số `x_1` | **3** | **1** | **−2** |
| Hệ số `x_2` | **0** | **2** | **+2** |
| Tổng hai hệ số | **3** | **3** | **0** |
| Chênh lệch fitted value lớn nhất **trên 8 dòng gốc** | — | — | **0,2 triệu VND** |

**Bài học quan trọng:** Một thay đổi `y` chỉ ±0,2 triệu VND có thể làm hệ số của `x_1` và `x_2` dịch **tới 2 đơn vị** theo hai hướng ngược nhau, trong khi fitted value trên những tổ hợp predictor đã quan sát chỉ dịch tối đa 0,2 triệu VND.

Không được nói hai mô hình “giống hệt nhau”: fitted value **khác nhau** và ngoài miền dữ liệu chúng có thể khác rất mạnh. Điểm cần thấy là **thông tin để phân biệt đóng góp riêng của hai predictor rất yếu**.

### 7.2. Vì sao tổng hai hệ số lại ổn định?

Do `x_2\approx x_1` trên miền dữ liệu, dự báo gần như phụ thuộc vào:

\[
\hat\beta_1x_1+\hat\beta_2x_2
\approx(\hat\beta_1+\hat\beta_2)x_1.
\]

Dữ liệu cung cấp nhiều thông tin cho **tổng hệ số theo hướng hai biến cùng tăng**, nhưng ít thông tin để xác định hệ số nào “chịu trách nhiệm”. Chính sự khác biệt giữa **tổ hợp được nhận diện tốt** và **hệ số riêng nhận diện yếu** là trọng tâm đa cộng tuyến.

### 7.3. Danh nghĩa về SE của hai hệ số

Trong ví dụ gốc, phần dư OLS là `0{,}5u`; có 8 dòng, 3 tham số (intercept và hai slope), nên:

\[
RSS=8(0{,}5)^2=2,\qquad
\hat\sigma^2=\frac{RSS}{8-3}=\frac25=0{,}4.
\]

Sau khi hồi quy `x_2` lên intercept và `x_1`, phần dư của predictor là `0{,}1v`, có tổng bình phương:

\[
SSE_{x_2\mid x_1}=8(0{,}1)^2=0{,}08.
\]

Sai số chuẩn OLS **danh nghĩa** của hệ số `x_2`:

\[
\widehat{SE}(\hat\beta_2)
=\sqrt{\frac{\hat\sigma^2}{SSE_{x_2\mid x_1}}}
=\sqrt{\frac{0{,}4}{0{,}08}}
=\boxed{\sqrt5\approx2{,}236}.
\]

Còn SE của **tổ hợp hai slope `\hat\beta_1+\hat\beta_2`** theo cùng giả định:

\[
\widehat{SE}(\hat\beta_1+\hat\beta_2)
=\sqrt{\frac{0{,}4}{42}}
\approx\boxed{0{,}0976}.
\]

So sánh hai SE cho thấy: **hệ số riêng của reach bất định lớn**, còn **tổ hợp hai slope theo hướng biến thiên chủ yếu của dữ liệu** được ước lượng danh nghĩa tốt hơn nhiều.

**Không dùng hai SE này như bằng chứng thực nghiệm:** Dữ liệu `u,v` được thiết kế có chủ đích, chỉ có 8 mẫu; giá trị SE dựa trên công thức OLS dưới giả định IID/homoskedasticity. Mục đích là **minh họa hình học**. Với chiến dịch thật, cần kiểm tra phân phối sai số, phụ thuộc theo thị trường và sự phù hợp của mô hình trước khi diễn giải CI hoặc p-value.

## 8. Dự báo trong vùng dữ liệu ổn, nhưng ngoại suy có thể rất rủi ro

Giả sử chúng ta xét một tổ hợp **chưa được quan sát**, trong đó:

- `x_1=8` triệu VND chi quảng cáo;
- `x_2=1` nghìn lượt tiếp cận.

Trong dữ liệu huấn luyện, khi `x_1≈8` thì `x_2≈8`. Tổ hợp mới `(8,1)` **rời xa quan hệ từng quan sát**, nên là phép **ngoại suy ngoài miền hỗ trợ** (*off-manifold extrapolation*).

Hai mô hình từ mục 7 dự báo:

\[
\begin{aligned}
\hat y_{\mathrm{gốc}}&=100+3(8)+0(1)=\boxed{124},\\
\hat y_{\mathrm{nhiễu}}&=100+1(8)+2(1)=\boxed{110}.
\end{aligned}
\]

Chỉ một nhiễu ±0,2 trên dữ liệu học đã tạo **chênh lệch dự báo 14 triệu VND** cho tổ hợp không được hỗ trợ bởi dữ liệu.

**Đây không phải hai kịch bản kinh doanh có thể xác nhận chỉ bằng bảng gốc.** Không được suy “tăng chi quảng cáo mà giữ reach cố định chắc chắn cho kết quả như một trong hai mô hình” khi gần như không có chiến dịch nào như thế. Muốn ước lượng đáng tin cho vùng đó, cần thêm **biến thiên độc lập, dữ liệu thích hợp hoặc thiết kế can thiệp**.

Với mục tiêu dự báo, nên kiểm tra mô hình trên tập đánh giá phản ánh **cách sử dụng tương lai**, theo thời gian, nhóm khách hoặc chiến dịch nếu có phụ thuộc. Một `R^2` huấn luyện cao **không** bảo đảm dự báo ngoại suy đúng.

## 9. Python: dựng dữ liệu, tính VIF và kiểm tra độ ổn định OLS

Ví dụ dùng **Python 3**, NumPy, pandas và `statsmodels`. Tất cả dữ liệu dựng trong bộ nhớ. Phần mã tái hiện **đúng 8 dòng** đã công bố; các `assert` là đối soát số học, **không phải kiểm định mô hình trên dữ liệu thật**.

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor

x1 = np.arange(1.0, 9.0)
v = np.array([1, -1, -1, 1, 1, -1, -1, 1], dtype=float)
u = np.array([1, -1, 1, -1, -1, 1, -1, 1], dtype=float)

x2 = x1 + 0.1 * v
y = 100.0 + 3.0 * x1 + 0.5 * u

df = pd.DataFrame({
    "campaign_id": [f"C{i:02d}" for i in range(1, 9)],
    "spend_million": x1,
    "reach_thousand": x2,
    "revenue_million": y,
})

# 1) Chất lượng dữ liệu và cấu trúc mô hình.
assert len(df) == 8
assert df["campaign_id"].is_unique
assert df[["spend_million", "reach_thousand",
           "revenue_million"]].notna().all().all()
assert (df[["spend_million", "reach_thousand"]] >= 0).all().all()
assert np.isclose(df["revenue_million"].sum(), 908.0)

# Kiểm tra các vectơ được dựng trực giao theo chủ đích.
x1_centered = x1 - x1.mean()
assert np.isclose(v.sum(), 0)
assert np.isclose(u.sum(), 0)
assert np.isclose(x1_centered @ v, 0)
assert np.isclose(x1_centered @ u, 0)
assert np.isclose(v @ u, 0)

# 2) VIF tính từ đúng design matrix có intercept.
predictor_cols = ["spend_million", "reach_thousand"]
X = sm.add_constant(df[predictor_cols], has_constant="add")
X_values = X.to_numpy(dtype=float)

assert np.linalg.matrix_rank(X_values) == 3

vif = {
    col: variance_inflation_factor(
        X_values, X.columns.get_loc(col)
    )
    for col in predictor_cols
}

corr = df[predictor_cols].corr().loc[
    "spend_million", "reach_thousand"
]

assert np.isclose(corr ** 2, 525 / 526)
assert np.isclose(vif["spend_million"], 526, rtol=1e-8)
assert np.isclose(vif["reach_thousand"], 526, rtol=1e-8)

# 3) Condition number trên hai predictor đã center/scale.
A = df[predictor_cols].to_numpy(dtype=float)
A_standardized = (
    (A - A.mean(axis=0)) / A.std(axis=0, ddof=0)
)
condition_scaled = np.linalg.cond(A_standardized)

assert condition_scaled > 45

# 4) OLS gốc.
fit_original = sm.OLS(df["revenue_million"], X).fit()

# 5) Cùng X, chỉ thay y mỗi dòng một lượng +/-0.2.
df["revenue_perturbed"] = df["revenue_million"] + 0.2 * v
fit_perturbed = sm.OLS(df["revenue_perturbed"], X).fit()

assert np.allclose(
    fit_original.params.to_numpy(), [100, 3, 0],
    atol=1e-8
)
assert np.allclose(
    fit_perturbed.params.to_numpy(), [100, 1, 2],
    atol=1e-8
)

max_y_change = np.max(
    np.abs(df["revenue_perturbed"] - df["revenue_million"])
)
max_fitted_change = np.max(np.abs(
    fit_perturbed.fittedvalues - fit_original.fittedvalues
))

assert np.isclose(max_y_change, 0.2)
assert np.isclose(max_fitted_change, 0.2)

# 6) SE danh nghĩa và tổ hợp slope được ước lượng ổn hơn.
se_reach = fit_original.bse["reach_thousand"]
assert np.isclose(se_reach, np.sqrt(5), atol=1e-7)

slope_cov = fit_original.cov_params().loc[
    predictor_cols, predictor_cols
].to_numpy()
direction = np.array([1.0, 1.0])
se_slope_sum = np.sqrt(direction @ slope_cov @ direction)

assert np.isclose(se_slope_sum, np.sqrt(0.4 / 42), atol=1e-7)

# 7) Ngoại suy off-manifold: cùng x1=8 nhưng x2 chỉ 1.
new_X = np.array([[1.0, 8.0, 1.0]])  # const, spend, reach
pred_original = float(fit_original.predict(new_X)[0])
pred_perturbed = float(fit_perturbed.predict(new_X)[0])

assert np.isclose(pred_original, 124.0)
assert np.isclose(pred_perturbed, 110.0)

print("Hệ số tương quan:", corr)
print("VIF:", vif)
print("Condition number (đã chuẩn hóa):", condition_scaled)
print("Hệ số OLS gốc:", fit_original.params.to_dict())
print("Hệ số OLS sau nhiễu:", fit_perturbed.params.to_dict())
print("SE slope reach:", se_reach)
print("SE của tổng hai slope:", se_slope_sum)
print("Max fitted change trong mẫu:", max_fitted_change)
print("Dự báo ngoài miền:", pred_original, pred_perturbed)
```

### 9.1. Kết quả kỳ vọng

| Kiểm tra | Giá trị kỳ vọng |
|---|---:|
| Số chiến dịch | **8** |
| `corr(spend,reach)` | **≈ 0,99905** |
| `R_j^2` trong auxiliary regression | **525/526 ≈ 0,99810** |
| VIF của mỗi predictor | **526** |
| Condition number của hai predictor chuẩn hóa | **lớn hơn 45** |
| Hệ số `(intercept, spend, reach)` gốc | **(100, 3, 0)** |
| Hệ số sau thêm `0,2v` vào `y` | **(100, 1, 2)** |
| `SE` danh nghĩa cho hệ số reach | **≈2,236** |
| `SE` danh nghĩa cho tổng hai slope | **≈0,0976** |
| Thay đổi fitted value lớn nhất trên 8 dòng | **0,2 triệu VND** |
| Hai dự báo tại `(spend=8,reach=1)` | **124 và 110 triệu VND** |

**Cách đọc:** VIF lớn và hệ số rất nhạy **cùng xuất hiện** vì thiết kế này có hai predictor gần phụ thuộc tuyến tính. Nhưng một ví dụ không chứng minh “mọi mô hình có VIF cao đều dự báo kém”: điều đó phụ thuộc mục tiêu sử dụng và miền dữ liệu tương lai.

### 9.2. Kiểm tra cộng tuyến hoàn hảo

Đổi tạm biến `reach` thành đúng `spend` trong một **kịch bản khác**, chỉ để kiểm tra rank:

```python
X_perfect = sm.add_constant(
    pd.DataFrame({
        "spend_million": x1,
        "reach_exact_copy": x1,
    }),
    has_constant="add",
)

assert np.linalg.matrix_rank(X_perfect.to_numpy()) == 2
assert X_perfect.shape[1] == 3

# Không nên dựa vào OLS với X_perfect để diễn giải
# hai hệ số riêng: design matrix không đủ rank.
```

**Không có mâu thuẫn nếu `statsmodels.OLS` vẫn trả hệ số** cho `X_perfect`: thư viện có thể dùng pseudoinverse. Nhưng thiếu hạng nghĩa là **dữ liệu không xác định duy nhất các hệ số**, và các suy luận riêng theo chúng không đáng tin.

## 10. R: cùng ví dụ, đối soát hệ số và VIF

R cơ bản có `lm()`, `cor()` và `kappa()`. Ví dụ không cần tải dữ liệu bên ngoài:

```r
x1 <- as.numeric(1:8)
v <- c(1, -1, -1, 1, 1, -1, -1, 1)
u <- c(1, -1, 1, -1, -1, 1, -1, 1)

x2 <- x1 + 0.1 * v
y <- 100 + 3 * x1 + 0.5 * u

df <- data.frame(
  campaign_id = sprintf("C%02d", 1:8),
  spend_million = x1,
  reach_thousand = x2,
  revenue_million = y
)

stopifnot(
  nrow(df) == 8L,
  !anyDuplicated(df$campaign_id),
  sum(df$revenue_million) == 908,
  sum(v) == 0,
  sum(u) == 0,
  sum((x1 - mean(x1)) * v) == 0,
  sum((x1 - mean(x1)) * u) == 0,
  sum(v * u) == 0
)

# OLS trên dữ liệu gốc.
fit1 <- lm(revenue_million ~ spend_million + reach_thousand,
           data = df)

# Dữ liệu chỉ bị nhiễu +/-0.2 theo vector v.
df$revenue_perturbed <- df$revenue_million + 0.2 * v
fit2 <- lm(revenue_perturbed ~ spend_million + reach_thousand,
           data = df)

stopifnot(
  isTRUE(all.equal(
    as.numeric(coef(fit1)), c(100, 3, 0), tolerance = 1e-8
  )),
  isTRUE(all.equal(
    as.numeric(coef(fit2)), c(100, 1, 2), tolerance = 1e-8
  ))
)

# VIF với đúng hai predictor và intercept:
# R^2 từ auxiliary regression x1 ~ x2.
r2_aux <- summary(lm(spend_million ~ reach_thousand,
                     data = df))$r.squared
vif1 <- 1 / (1 - r2_aux)

stopifnot(
  isTRUE(all.equal(r2_aux, 525 / 526, tolerance = 1e-8)),
  isTRUE(all.equal(vif1, 526, tolerance = 1e-8))
)

# Condition number trên predictor đã center và scale.
A_scaled <- scale(df[c("spend_million", "reach_thousand")],
                  center = TRUE, scale = TRUE)
condition_scaled <- kappa(A_scaled, exact = TRUE)

stopifnot(condition_scaled > 45)

# Tổ hợp hai slope: dùng ma trận hiệp phương sai ước lượng.
b1 <- summary(fit1)$coefficients
se_reach <- b1["reach_thousand", "Std. Error"]
slope_names <- c("spend_million", "reach_thousand")
cov_slopes <- vcov(fit1)[slope_names, slope_names]
se_sum <- sqrt(as.numeric(c(1, 1) %*% cov_slopes %*% c(1, 1)))

stopifnot(
  isTRUE(all.equal(se_reach, sqrt(5), tolerance = 1e-7)),
  isTRUE(all.equal(se_sum, sqrt(0.4 / 42),
                   tolerance = 1e-7))
)

# Ngoại suy ngoài miền dữ liệu.
outside <- data.frame(
  spend_million = 8,
  reach_thousand = 1
)
p1 <- as.numeric(predict(fit1, newdata = outside))
p2 <- as.numeric(predict(fit2, newdata = outside))

stopifnot(
  isTRUE(all.equal(p1, 124)),
  isTRUE(all.equal(p2, 110))
)

print(coef(fit1))
print(coef(fit2))
print(c(vif = vif1, condition_number = condition_scaled,
        se_reach = se_reach, se_slope_sum = se_sum))
print(c(original_prediction = p1,
        perturbed_prediction = p2))
```

**Chú ý:** `car::vif()` (nếu có gói `car`) có thể tính VIF/GVIF cho mô hình nhiều biến; ví dụ dùng công thức thủ công để minh bạch việc VIF xuất phát từ **auxiliary `R^2`**. Đối với nhân tố có nhiều bậc tự do, generalized VIF cần diễn giải khác VIF một biến liên tục; không so thẳng các giá trị chưa hiệu chỉnh.

### 10.1. R và Python có thể khác đầu ra vì những lý do nào?

- Một thư viện tự loại dòng `NA` trong khi thư viện kia giữ/báo lỗi.
- Dữ liệu số bị đọc sai decimal separator hoặc đơn vị triệu/nghìn.
- Mức tham chiếu của biến danh mục hoặc cách xây tương tác khác.
- Dùng `intercept` hay không, hoặc chuẩn hóa đầu vào ở các bước khác nhau.
- Một bộ dữ liệu bị lọc trước khi tính VIF, còn bộ kia tính VIF trên toàn tập.
- Khi ma trận đúng/sát suy biến, **solver và ngưỡng nhận diện rank** có thể khác, nên hệ số riêng nhạy.

Khi đối soát, so **dữ liệu sau làm sạch, số dòng, thứ tự cột, design matrix, rank, dự báo và định nghĩa thống kê** trước khi kết luận thuật toán hồi quy bị lỗi.

## 11. Đa cộng tuyến có ảnh hưởng thế nào đến kiểm định giả thuyết?

Một tình huống hay gặp: mô hình có `R^2` tương đối cao và dự báo trong mẫu tốt, nhưng hệ số của hai predictor cùng có **p-value lớn** và CI rộng. Điều này **có thể** do cộng tuyến làm SE hệ số riêng lớn. Tuy nhiên, **không** kết luận chỉ từ dấu hiệu ấy; p-value còn phụ thuộc cỡ mẫu, mức nhiễu, đặc tả mô hình và giả định về SE.

### 11.1. T-test của hệ số riêng và F-test của nhóm biến khác nhau

Trong hồi quy tuyến tính, kiểm định:

\[
H_0:\beta_1=0
\]

hỏi đóng góp của `x_1` **khi đã có những predictor còn lại trong mô hình**, dưới các giả định kiểm định. Khi `x_1` và `x_2` gần tương đương, rất khó tách riêng tác dụng của `x_1` giữ `x_2` không đổi.

Một kiểm định nhóm:

\[
H_0:\beta_1=\beta_2=0
\]

hỏi liệu **cả nhóm biến** có cung cấp tín hiệu so với mô hình chỉ có intercept. Có thể nhóm biến dự đoán `y` rõ nhưng từng hệ số riêng không chính xác. Đây không phải nghịch lý: hai kiểm định hỏi **hai câu khác nhau**.

Một tổ hợp hệ số như:

\[
H_0:\beta_1+\beta_2=0
\]

có thể được ước lượng tốt khi dữ liệu cung cấp nhiều biến thiên theo hướng `x_1` và `x_2` cùng tăng. Nhưng `\beta_1+\beta_2` không tự là một tác động nhân quả; nó chỉ có ý nghĩa theo **đơn vị và can thiệp phối hợp** được định nghĩa.

### 11.2. Đọc CI thay vì chỉ p-value

Khi VIF cao, hãy báo **hệ số ± CI**, cỡ mẫu, đơn vị và chênh lệch khi thay đặc tả. Không dùng “`p>0,05`” như bằng chứng rằng predictor vô tác dụng hoặc xứng đáng bị xóa. CI rộng có thể cho thấy **dữ liệu chưa đủ thông tin để định lượng đóng góp riêng**.

Nếu hai predictor là confounder cần thiết cho mục tiêu nhân quả, việc xóa một biến chỉ để giảm VIF có thể tạo **omitted-variable bias**. Ngược lại, nếu một biến là **mediator sau can thiệp**, đưa nó vào có thể thay đổi câu hỏi từ tổng tác động sang liên hệ có điều kiện. Cần quyết định từ thiết kế phân tích, không phải từ VIF đơn lẻ.

## 12. Chọn cách xử lý theo mục tiêu

Không có một thao tác duy nhất như “VIF trên 10 thì drop cột” áp dụng đúng cho mọi bài toán.

| Cách xử lý | Khi nào cân nhắc? | Lợi ích | Đánh đổi/điều không tự giải quyết |
|---|---|---|---|
| **Giữ cả biến, báo bất định** | Các biến quan trọng theo lý thuyết và mục tiêu là liên hệ có điều kiện. | Bảo toàn đặc tả có lý do nghiệp vụ. | CI riêng có thể rộng; không tự tạo biến thiên độc lập. |
| **Bỏ một biến trùng chức năng** | Hai phép đo gần như lặp lại cùng một đại lượng, một biến không thiết yếu cho estimand. | Mô hình đơn giản hơn, hệ số còn lại dễ đọc hơn. | **Estimand thay đổi**; có thể bỏ confounder hoặc thông tin hữu ích. |
| **Tạo một chỉ số tổng hợp** | Muốn biểu diễn **quy mô chiến dịch** hơn là hiệu ứng riêng của spend/reach. | Phù hợp tín hiệu dữ liệu thật sự nhận diện. | Mất khả năng kết luận riêng, cần quy tắc trọng số/đơn vị rõ. |
| **Center trước đa thức/tương tác** | `x` với `x^2` hoặc tương tác tạo phụ thuộc do tham số hóa. | Có thể giảm phụ thuộc không thiết yếu và cải thiện diễn giải intercept. | Không cứu được thiếu biến thiên thật; không giảm VIF chỉ bằng đổi đơn vị tuyến tính. |
| **Ridge (L2)** | Mục tiêu chính là **dự báo** với nhiều predictor tương quan. | Co hệ số, thường giảm phương sai và cải thiện độ ổn định dự báo. | Tạo **bias có chủ đích**; hệ số không còn OLS, không tự là tác động nhân quả. |
| **Lasso (L1)** | Muốn chọn biến và dự báo, có lý do kỳ vọng giải pháp thưa. | Có thể đưa một số hệ số về 0. | Giữa các biến rất tương quan, biến được chọn có thể **không ổn định**; lựa chọn không tự có nghĩa nhân quả. |
| **Elastic Net** | Predictor nhiều và tương quan, cần cân bằng L1/L2. | Có thể ổn định chọn nhóm biến hơn Lasso thuần. | Phải tune và đánh giá; vẫn có bias do regularization. |
| **PCA/PCR/PLS** | Mục tiêu dự báo dựa trên các hướng biến thiên của predictors. | Giảm chiều, tránh các hướng suy biến hoặc gần suy biến. | Component khó diễn giải theo đơn vị kinh doanh; PCA dựa biến thiên `X` không bảo đảm hướng tốt nhất cho `y`. |
| **Thu thập thêm dữ liệu có biến thiên độc lập** | Muốn phân biệt đóng góp riêng hay tác động của spend và reach. | Cải thiện **khả năng nhận diện**, nếu thiết kế thực sự tạo biến thiên cần thiết. | Tăng số bản ghi trên cùng một quan hệ gần cứng nhắc chưa chắc giải quyết. |
| **Thiết kế thí nghiệm thích hợp** | Cần tác động nhân quả của hai yếu tố có thể can thiệp. | Có thể tạo variation có kiểm soát và giảm confounding. | Phải khả thi/đạo đức; mediators, spillover, tuân thủ nhóm và power vẫn quan trọng. |

### 12.1. Vì sao tăng `n` đôi khi vẫn chưa đủ?

Nếu cứ thu thêm các chiến dịch có `reach\approx spend` với cùng tỷ lệ gần như bất biến, tăng `n` có thể giảm bất định phần nào nhưng **không tự tạo tình huống spend cao mà reach thấp**, hoặc ngược lại. Nếu quan hệ là **chính xác** do định nghĩa, thêm bao nhiêu dòng cũng không làm ma trận đủ hạng.

Muốn ước lượng riêng, phải có **biến thiên độc lập và đủ rộng** giữa các predictors hoặc lựa chọn estimand khác. Trong một thiết kế can thiệp, không được tự đề xuất giữ reach cố định khi điều đó **không khả thi về mặt cơ chế**.

### 12.2. Ridge làm gì về mặt toán học?

OLS tối thiểu hóa:

\[
\sum_i(y_i-\beta_0-x_i^\top\beta)^2.
\]

Ridge tối thiểu hóa tổng sai số bình phương cộng phạt:

\[
\sum_i(y_i-\beta_0-x_i^\top\beta)^2
+\lambda\sum_{j=1}^{p}\beta_j^2,
\qquad\lambda\ge0.
\]

Thường **không phạt intercept** và cần **chuẩn hóa predictor** trước khi phạt để tránh một biến bị phạt mạnh hơn chỉ vì đơn vị đo. `\lambda` lớn hơn thường co slope mạnh hơn, giảm biến động hệ số nhưng có thể làm dự báo bị chệch. Đây là **đánh đổi bias–variance**, không phải kỹ thuật khôi phục hiệu ứng nhân quả riêng đã không được dữ liệu nhận diện.

### 12.3. Quy trình dự báo tránh leakage

Nếu định triển khai mô hình dự báo:

1. Chọn **đơn vị và thời điểm dự báo**; chỉ dùng feature thật sự sẵn có tại thời điểm đó.
2. Chia tập đánh giá phù hợp **theo thời gian hoặc theo nhóm** nếu có phụ thuộc; không trộn ngẫu nhiên nhiều bản ghi của cùng khách vào cả train/test.
3. **Fit scaler, xử lý thiếu, lựa chọn biến và tune `\lambda` chỉ trên training folds**; dùng `Pipeline` để tránh leakage.
4. So sánh OLS, Ridge và baseline đơn giản bằng **metric dự báo trên dữ liệu chưa thấy**, không bằng p-value hệ số hoặc `R^2` huấn luyện.
5. Kiểm tra sai số theo thị trường, loại chiến dịch, mức chi và những **tổ hợp predictor chưa có trong training**.
6. Chọn mô hình theo metric đã định và guardrail, báo độ bất định hiệu năng và giới hạn ngoại suy.

Bộ dữ liệu **8 dòng trong bài không đủ** cho một đánh giá dự báo có độ tin cậy kinh doanh; các bước dưới đây minh họa kỹ thuật, không phải kết quả benchmark.

## 13. Ví dụ Python mở rộng: Ridge với chuẩn hóa

Nếu môi trường có `scikit-learn`, có thể minh họa regularization trên **chính bộ dữ liệu dựng ở mục 9**. Đoạn mã này **không phải thử nghiệm hiệu năng**; nó giúp nhìn **độ nhạy hệ số** khi thay `y` và so với OLS.

```python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge

features = df[["spend_million", "reach_thousand"]]
target1 = df["revenue_million"]
target2 = df["revenue_perturbed"]

# Scaler được fit bên trong pipeline, intercept của Ridge không bị phạt.
ridge1 = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
ridge2 = make_pipeline(StandardScaler(), Ridge(alpha=1.0))

ridge1.fit(features, target1)
ridge2.fit(features, target2)

coef1 = ridge1.named_steps["ridge"].coef_
coef2 = ridge2.named_steps["ridge"].coef_

# Ridge co hệ số trên thang dữ liệu đã chuẩn hóa.
ridge_coefficient_shift = np.linalg.norm(coef2 - coef1)

# Chênh lệch này được tính trên một ví dụ tổng hợp cỡ n=8.
# Không dùng nó để tuyên bố Ridge luôn tốt hơn OLS.
print("Ridge beta (standardized feature scale), original:", coef1)
print("Ridge beta (standardized feature scale), perturbed:", coef2)
print("Norm thay đổi hệ số Ridge:", ridge_coefficient_shift)
```

**Chú ý về thang đo:** `ridge1.named_steps["ridge"].coef_` là hệ số của **feature đã chuẩn hóa**, không cùng đơn vị với hệ số OLS `spend_million`/`reach_thousand` ở mục 7. Muốn so chênh lệch có ý nghĩa, phải đưa về **cùng thang đo** hoặc so sự ổn định dự báo trên một tập đánh giá thích hợp.

Trong sản xuất, `alpha=1.0` là một giá trị minh họa, **không** phải tham số tối ưu. Cần tune bằng validation phù hợp, thường kèm **nested cross-validation** nếu dùng kết quả tune để ước lượng năng lực tổng quát; với chuỗi thời gian/cụm, fold phải tôn trọng cấu trúc. Đừng dùng toàn dữ liệu để chuẩn hóa rồi mới chia folds.

## 14. Đa cộng tuyến, quan hệ nhân quả và biến trung gian

Một sơ đồ giả định trong bối cảnh quảng cáo:

```mermaid
flowchart LR
    U["Sức hấp dẫn thị trường / nhu cầu (U)"] --> S["Chi quảng cáo (spend)"]
    U --> Y["Doanh thu"]
    S --> R["Lượt tiếp cận (reach)"]
    R --> Y
    S -. "có thể có đường tác động khác" .-> Y
```

Sơ đồ là **giả thuyết nghiệp vụ cần kiểm tra**, không phải kết quả đã được dữ liệu chứng minh.

Nếu `spend` làm tăng `reach` và `reach` dẫn tới doanh thu, thì **reach có thể là biến trung gian** cho một phần tác động của spend. Khi muốn ước lượng **tổng tác động** của spend, việc đưa reach sau can thiệp vào mô hình có thể **chặn một đường tác động**, làm estimand thay đổi.

Đa cộng tuyến cao trong trường hợp này còn phản ánh rằng việc nói “tăng spend nhưng giữ reach cố định” có thể gần như **không có hỗ trợ dữ liệu** và/hoặc không hợp lý theo cơ chế thực. Không được “sửa” bằng cách xóa reach hoặc spend chỉ vì VIF cao; hãy xác định câu hỏi **tổng tác động**, **tác động trực tiếp có điều kiện** hay **dự báo**.

**Ngược lại, VIF thấp không chứng minh không có confounding.** Một biến gây nhiễu chưa đo được vẫn có thể làm mọi hệ số chệch. Đa cộng tuyến là vấn đề **độ xác định của tổ hợp predictor**, còn nhân quả đòi **thiết kế nhận diện và giả định**.

## 15. Những lỗi thường gặp khi xử lý đa cộng tuyến

| Sai lầm | Hậu quả | Hướng xử lý tốt hơn |
|---|---|---|
| “VIF cao → bắt buộc xóa biến.” | Có thể bỏ confounder hoặc làm sai estimand; mô hình dự báo có thể không cần xóa. | Chốt mục tiêu rồi cân nhắc mô hình và CI/validation. |
| “VIF thấp → các hệ số là nhân quả.” | Không xử lý selection, confounding, reverse causality hoặc đo sai. | Xem thiết kế và DAG, không chỉ chẩn đoán X. |
| “Tương quan `x` với `y` cao chính là đa cộng tuyến.” | Nhầm giữa tín hiệu dự báo và phụ thuộc giữa predictors. | Chẩn đoán tương quan, rank, VIF của các cột **X**. |
| “Không có cặp predictor nào corr trên 0,8 nên không đa cộng tuyến.” | Bỏ qua phụ thuộc **tuyến tính nhiều biến** như `x_3=x_1+x_2`. | Xem VIF, singular values, rank của toàn ma trận thiết kế. |
| “Chỉ cần z-score tất cả cột là VIF sẽ nhỏ.” | Biến đổi affine riêng từng cột không loại quan hệ phụ thuộc tuyến tính. | Chuẩn hóa giúp điều kiện số và regularization, nhưng không tạo thông tin mới. |
| “`R^2` cao thì các coefficient đều được ước lượng tốt.” | Dự báo chung có thể ổn trong khi hệ số riêng rất thiếu chính xác. | Báo SE/CI, độ nhạy tham số và kết quả validation. |
| “Coefficient đổi dấu thì dữ liệu chắc chắn sai.” | Có thể là cộng tuyến, khác biệt estimand, hoặc noise. | Kiểm tra thiết kế, ổn định và miền hỗ trợ trước khi kết luận lỗi. |
| “`p>0,05` của reach nghĩa reach không liên quan.” | SE lớn do cộng tuyến có thể làm kiểm định thiếu power. | Báo CI, mục tiêu kiểm định nhóm và thiết kế. |
| “Ridge giải được mọi vấn đề nhân quả.” | Ridge co hệ số nhưng không loại confounder hoặc xây can thiệp khả thi. | Tách rõ dự báo/regularization và causal identification. |
| “Lasso chọn spend nên reach chắc chắn vô dụng.” | Giữa biến tương quan mạnh, lựa chọn Lasso có thể bất ổn. | Kiểm tra stability, nhóm biến và hiệu năng out-of-sample. |
| “Thêm hàng triệu dòng cùng quan hệ spend≈reach là đủ.” | Nếu thông tin riêng hầu như không có, ước lượng vẫn kém xác định. | Thu thập biến thiên phù hợp, cân nhắc thiết kế thí nghiệm. |
| “Dự báo tốt trong mẫu suy ra có thể thay spend độc lập với reach.” | **Ngoại suy off-manifold** có thể sai rất lớn. | Kiểm tra miền hỗ trợ và kịch bản triển khai thực tế. |
| “VIF đo từ toàn bộ data trước khi chia train/test.” | Với mô hình chọn biến dựa trên dữ liệu, có thể rò rỉ cấu trúc validation vào quyết định xây feature. | Chọn đặc trưng trong training pipeline; kiểm tra hiệu năng ngoài mẫu độc lập. |
| “Đổi hệ số sang đơn vị nghìn để hết đa cộng tuyến.” | Đổi thang đo có thể cải thiện condition number thô nhưng không loại phụ thuộc X. | Báo VIF và condition number đã chuẩn hóa. |
| “Bỏ intercept để fit được tất cả dummy.” | Có thể thay ý nghĩa hệ số và so sánh với mô hình cũ. | Dùng một tham số hóa full rank có chủ đích, giải thích reference. |
| “Bootstrap toàn bộ dòng bất chấp nhiều giao dịch cùng user.” | SE/CI thiếu tin cậy do sai đơn vị resample. | Resample theo đúng cụm/đơn vị độc lập hoặc dùng phương pháp thiết kế. |

## 16. Một quy trình kiểm tra có thể kiểm toán

```mermaid
flowchart TD
    A["Chốt câu hỏi: dự báo hay ước lượng hệ số riêng?"] --> B["Xác định estimand, grain, đơn vị và thời điểm"]
    B --> C["Kiểm tra khóa, missing, join, biến hậu can thiệp"]
    C --> D["Xây đúng design matrix, nhóm biến và intercept"]
    D --> E["Xem correlation, VIF, rank, singular values"]
    E --> F{"Có phụ thuộc tuyến tính mạnh?"}
    F -->|Không| G["Vẫn kiểm tra sai mô hình, confounding và validation"]
    F -->|Có| H["So CI/SE và độ nhạy hệ số qua mẫu/đặc tả"]
    H --> I{"Mục tiêu chính là gì?"}
    I -->|Dự báo| J["Ridge/PCA/feature selection trong pipeline + đánh giá ngoài mẫu"]
    I -->|Giải thích riêng| K["Kiểm tra hỗ trợ dữ liệu; đổi estimand hoặc thiết kế thêm biến thiên"]
    J --> L["Báo hiệu năng, độ ổn định, giới hạn ngoại suy"]
    K --> L
    G --> L
```

### Checklist trước khi gửi kết quả cho nhóm kinh doanh

1. **Quyết định:** kết quả sẽ thay đổi việc phân bổ ngân sách, mở rộng chiến dịch hay chọn mô hình dự báo?
2. **Đơn vị quan sát:** mỗi dòng là chiến dịch, người dùng, giao dịch hay ngày? Có giao dịch lặp, cụm hoặc chuỗi thời gian không?
3. **Thời điểm biến:** reach có được đo sau khi spend gây tác động không? Feature có sẵn tại thời điểm dự báo chưa?
4. **Định nghĩa KPI:** doanh thu có thống nhất tiền tệ, hoàn tiền, kỳ ghi nhận và đơn vị không?
5. **Design matrix:** có intercept, dummy đầy đủ/thiếu, tương tác/đa thức, predictor gần trùng nhau không?
6. **Chẩn đoán:** báo corr, VIF, rank, condition number **trên ma trận thích hợp**, không chỉ một threshold.
7. **Hệ số:** báo hệ số cùng đơn vị, CI/SE và độ nhạy khi thay kỳ, tập con hoặc nhiễu hợp lý.
8. **Dự báo:** đánh giá trên thời điểm/nhóm chưa thấy; có vùng ngoại suy không?
9. **Xử lý:** vì sao giữ, loại, gộp, thêm dữ liệu hoặc dùng Ridge? Có làm đổi estimand không?
10. **Nhân quả:** biến nào là confounder, mediator hoặc collider, thiết kế nào cho phép nói về can thiệp?
11. **Bất định:** mô hình sai số có heteroskedasticity, cluster, serial correlation hay cỡ mẫu quá nhỏ không?
12. **Minh bạch:** lưu phiên bản dữ liệu, cách tính, giả định, các phương án không chọn và giới hạn áp dụng.

### Mẫu đoạn báo cáo phù hợp

> “Trong **8 chiến dịch giả định**, hai biến chi quảng cáo và reach có tương quan `r≈0,99905`, với **VIF ≈526** cho từng biến trong mô hình hai predictor. Khi doanh thu của mỗi chiến dịch được thay đổi không quá **0,2 triệu VND** trong một kịch bản độ nhạy, hệ số chi quảng cáo đổi từ **3 xuống 1**, còn hệ số reach từ **0 lên 2**, dù fitted value trên dữ liệu đã quan sát chỉ đổi tối đa **0,2 triệu VND**. Điều này chỉ ra **khả năng tách riêng đóng góp của hai predictor yếu**. Không nên dùng hệ số riêng để khẳng định lợi ích của việc tăng chi mà giữ reach cố định; nếu mục tiêu là dự báo cần đánh giá ngoài mẫu, còn nếu cần tác động riêng cần dữ liệu/thiết kế tạo được biến thiên độc lập, cùng kiểm tra confounding và khả năng can thiệp.”

Đoạn báo cáo dùng kết quả **số học của ví dụ minh họa**, không khẳng định tác động hay KPI của một hệ thống thực tế.

## 17. Bài tập tự kiểm tra

Các bài dưới đây dùng **đúng bộ 8 chiến dịch** ở mục 3, trừ khi đề bài nêu một giả định riêng. Hãy tự tính trước rồi mới mở đáp án.

**Bài 1 — Khái niệm.** Multicollinearity là tương quan cao giữa predictor và `y`, hay sự phụ thuộc giữa **các predictor**? Nêu một ví dụ cộng tuyến hoàn hảo.

**Bài 2 — Tính correlation.** Cho `x_1=1,2,\ldots,8`, `x_2=x_1+0,1v` với `v=(1,-1,-1,1,1,-1,-1,1)`. Biết `S_{11}=42` và `\sum v_i^2=8`, tính `S_{22}`, `S_{12}` và corr.

**Bài 3 — VIF.** Với `r^2=525/526` và chỉ hai predictor trong mô hình có intercept, VIF của mỗi biến bằng bao nhiêu? Tolerance là bao nhiêu? VIF là số lần tăng SE hay **phương sai** theo phép so sánh chuẩn?

**Bài 4 — Hệ số đổi nhưng fitted value ít đổi.** Dữ liệu gốc `y=100+3x_1+0,5u` và `x_2=x_1+0,1v`. Nếu `y'=y+0,2v`, hãy biến đổi đại số để viết `y'` dưới dạng intercept + slope của `x_1` + slope của `x_2` + phần dư. Hai slope mới là gì?

**Bài 5 — Sai số chuẩn.** Với `RSS=2`, `n=8`, 3 tham số và `SSE_{x_2\mid x_1}=0,08`, tính `\hat\sigma^2` và SE danh nghĩa của hệ số `x_2`. Vì sao đây chưa phải chứng cứ thống kê tin cậy về thị trường thật?

**Bài 6 — Ngoại suy.** Từ hai mô hình `\hat y=100+3x_1` và `\hat y'=100+x_1+2x_2`, tính dự báo tại `(x_1,x_2)=(8,1)`. Vì sao không nên dùng chênh lệch này để kết luận hiệu ứng nhân quả?

**Bài 7 — Dummy trap.** Với biến thị trường ba mức A/B/C, mô hình có intercept và ba dummy đầy đủ. Giải thích quan hệ tuyến tính chính xác và một tham số hóa full rank.

**Bài 8 — VIF thấp có đủ chưa?** Một mô hình có mọi VIF dưới 2 nhưng chỉ phân tích khách đã hoàn tất đặt chỗ. Có thể kết luận ước lượng tác động nhân quả không thiên lệch không? Vì sao?

**Bài 9 — Prediction vs interpretation.** Nếu mục tiêu là dự báo doanh thu, vì sao không nhất thiết phải loại reach dù nó tương quan rất mạnh với spend? Cần dùng tiêu chí nào để lựa chọn?

**Bài 10 — Ridge.** Viết mục tiêu tối ưu của Ridge và giải thích vì sao cần chuẩn hóa predictor trước khi phạt. Ridge có làm hệ số riêng trở thành nhân quả không?

**Bài 11 — Tăng dữ liệu.** Thu thêm 10.000 chiến dịch với quan hệ chính xác `reach=spend` có làm hệ số riêng của hai biến được xác định không? Trường hợp gần tương đương thì điều gì vẫn cần để tách hiệu ứng?

**Bài 12 — Mediator.** Nếu spend làm tăng reach và reach tác động doanh thu, đưa reach vào hồi quy có điều kiện làm thay đổi ý nghĩa của hệ số spend thế nào khi mục tiêu ban đầu là **tổng tác động**?

**Bài 13 — Quy trình phân tích.** Hãy đề xuất một kế hoạch gồm: hai kiểm tra dữ liệu, ba chẩn đoán đa cộng tuyến, một đánh giá độ ổn định, và một tiêu chí quyết định giữa giữ biến/gộp biến/Ridge/thu thập thêm dữ liệu.

**Bài 14 — Tương quan từng cặp không đủ.** Xét hai predictor đã chuẩn hóa và không tương quan `x_1,x_2`, thêm `x_3=x_1+x_2`. Vì sao vẫn có đa cộng tuyến hoàn hảo dù `corr(x_1,x_2)=0` và `corr(x_3,x_1)=corr(x_3,x_2)\approx0,707`?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Đa cộng tuyến là quan hệ tuyến tính giữa các **cột `X`**; ví dụ `x_2=2x_1` hoặc `x_3=x_1+x_2`.
- **Bài 2:** `S_{22}=42+0,01\times8=42,08`, `S_{12}=42`, nên `r=42/\sqrt{42\times42,08}\approx0,99905`.
- **Bài 3:** `VIF=1/(1-525/526)=526`; tolerance `=1/526≈0,00190`. VIF là hệ số khuếch đại **phương sai** trong phép so sánh thích hợp, còn khuếch đại **SE** xấp xỉ `\sqrt{526}≈22,9`.
- **Bài 4:** `0,2v=2(x_2-x_1)`, nên `y'=100+1x_1+2x_2+0,5u`; slope mới **1** và **2**, so với gốc **3** và **0**.
- **Bài 5:** `\hat\sigma^2=2/(8-3)=0,4`; `SE(\hat\beta_2)=\sqrt{0,4/0,08}=\sqrt5≈2,236`. Mẫu và residual được thiết kế, thiếu bằng chứng về IID, phân phối/sai mô hình và đại diện.
- **Bài 6:** Dự báo gốc `124`, dự báo sau nhiễu `110`, chênh **14 triệu VND**. Điểm (8,1) nằm ngoài quan hệ `reach≈spend` trong training; không đủ hỗ trợ để ước lượng thay đổi một predictor độc lập hay suy nhân quả.
- **Bài 7:** `1=I(A)+I(B)+I(C)` nên thiếu hạng khi có intercept; bỏ một dummy làm mốc tham chiếu (hoặc dùng tham số hóa không intercept nhất quán).
- **Bài 8:** **Không.** VIF thấp không chữa selection bias, confounding hay phân tích chỉ tập hoàn tất; phải xác định quần thể/thiết kế và missingness.
- **Bài 9:** Hai predictor tương quan vẫn có thể tăng năng lực dự báo; cần kiểm tra **hiệu năng ngoài mẫu, drift, ổn định, miền hỗ trợ và chi phí đo feature** thay vì chỉ ngưỡng VIF.
- **Bài 10:** Min `\sum_i(y_i-\beta_0-x_i^\top\beta)^2+\lambda\sum_j\beta_j^2`, thường không phạt intercept. Chuẩn hóa để cùng mức phạt theo đơn vị; Ridge tạo bias để giảm variance, **không chứng minh nhân quả**.
- **Bài 11:** **Không.** Khi `reach=spend` chính xác, rank vẫn thiếu dù n lớn. Nếu chỉ gần bằng nhau, cần dữ liệu có **biến thiên độc lập/đủ mạnh** hoặc thiết kế can thiệp phù hợp để tách đóng góp.
- **Bài 12:** Reach có thể là **mediator** của tác động spend, nên điều chỉnh reach có thể chặn đường tác động; hệ số spend có điều kiện không còn đại diện trực tiếp cho **tổng tác động** như câu hỏi ban đầu.
- **Bài 13:** Ví dụ: kiểm tra `campaign_id` duy nhất và tiền tệ/cửa sổ đo; chẩn đoán corr, VIF, rank/condition; so hệ số dưới nhiễu/đổi kỳ hoặc bootstrap đúng grain; ra quyết định dựa trên mục tiêu **dự báo hay hiệu ứng riêng** và tính hỗ trợ dữ liệu.
- **Bài 14:** Dù corr từng cặp tối đa chỉ khoảng `0,707`, `x_3` là tổ hợp tuyến tính **chính xác** của `x_1,x_2`; toàn ma trận `X` không đủ hạng.

</details>

## Ghi nhớ

- **Đa cộng tuyến là phụ thuộc tuyến tính giữa các predictor**, không phải tương quan của predictor với biến mục tiêu. **Cộng tuyến hoàn hảo** làm hệ số riêng không được xác định duy nhất; **gần cộng tuyến** làm hệ số nhạy với nhiễu và SE lớn.
- **VIF = 1/(1−R² phụ trợ)** phản ánh mức khuếch đại **phương sai hệ số** trong điều kiện phù hợp; xem thêm rank và condition number **đã xét thang đo**. Không dùng một ngưỡng VIF cứng để tự động xóa biến.
- Trên bộ 8 chiến dịch giả định, **VIF = 526** và chỉ thêm nhiễu `±0,2` vào `y` đã đổi hệ số từ **(3,0)** sang **(1,2)**, dù fitted value trên dữ liệu học thay đổi tối đa **0,2**.
- **Dự báo trong vùng dữ liệu có thể ổn trong khi hệ số riêng không ổn định**; ngoại suy ra tổ hợp predictor chưa được quan sát có thể rất rủi ro.
- Chọn **giữ/gộp biến, thay estimand, Ridge/Lasso/PCA hoặc thiết kế thêm dữ liệu** theo mục tiêu phân tích. Regularization hỗ trợ dự báo nhưng không tự chữa confounding hay tạo tác động nhân quả.
- Khuyến nghị cần có **ước lượng và CI/SE, độ ổn định, chất lượng dữ liệu, đơn vị, thiết kế lấy mẫu, giới hạn ngoại suy và tiêu chí kinh doanh**, không chỉ một danh sách p-value hoặc `R^2`.

