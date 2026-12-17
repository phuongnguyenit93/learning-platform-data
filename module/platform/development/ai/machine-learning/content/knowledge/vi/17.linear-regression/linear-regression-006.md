# Đa cộng tuyến và tác động đến độ ổn định hệ số

Trong chương **Hồi quy tuyến tính** của học phần **AI_MACHINE_LEARNING**, mô hình thường dùng nhiều đặc trưng để giải thích hoặc dự đoán một đại lượng liên tục. Tuy nhiên, các đặc trưng không phải lúc nào cũng cung cấp thông tin độc lập. Diện tích căn nhà và số phòng ngủ, doanh thu và số đơn hàng, hoặc chiều dài và cân nặng của một vật thể có thể biến thiên cùng nhau. Khi các biến giải thích có quan hệ tuyến tính mạnh, mô hình gặp hiện tượng **đa cộng tuyến** (*multicollinearity*).

Đa cộng tuyến thường làm cho **ước lượng hệ số kém ổn định**: hệ số có thể thay đổi lớn khi thay đổi một số ít quan sát, dấu hệ số có thể đảo chiều giữa các lần lấy mẫu, sai số chuẩn tăng và khoảng tin cậy rộng. Điều này đặc biệt quan trọng khi ta muốn giải thích vai trò riêng của từng đặc trưng. Với mục tiêu dự đoán, tác động có thể khác: mô hình đôi khi vẫn dự đoán tốt trong vùng dữ liệu đã quan sát, dù từng hệ số riêng lẻ khó diễn giải.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này giúp người học phát hiện đa cộng tuyến, hiểu ảnh hưởng của nó và chọn cách xử lý phù hợp với mục tiêu phân tích hoặc dự đoán.

Sau bài học, bạn có thể:

1. Giải thích đa cộng tuyến hoàn hảo và đa cộng tuyến gần hoàn hảo trong hồi quy tuyến tính.
2. Phân tích vì sao tương quan mạnh giữa các biến có thể làm hệ số OLS kém ổn định.
3. Sử dụng ma trận tương quan, VIF, singular value và condition number để chẩn đoán.
4. Phân biệt tác động lên độ bất định của hệ số với tác động lên dự đoán.
5. Đánh giá độ ổn định bằng cách thay đổi mẫu, bootstrap hoặc chia tập theo thời gian.
6. Lựa chọn giữa giữ biến, loại biến, gộp đặc trưng, PCA, Ridge hoặc Elastic Net.
7. Diễn giải hệ số sau chuẩn hóa và regularization một cách thận trọng.

## 1. Đa cộng tuyến là gì?

Xét mô hình hồi quy tuyến tính với $n$ quan sát và $p$ biến giải thích:

$$
y_i=\beta_0+\beta_1x_{i1}+\cdots+\beta_px_{ip}+\varepsilon_i.
$$

**Đa cộng tuyến** xảy ra khi một biến giải thích có thể được biểu diễn hoặc xấp xỉ tốt bằng tổ hợp tuyến tính của một hay nhiều biến giải thích khác. Nói cách khác, các cột của ma trận thiết kế $X$ có quan hệ tuyến tính mạnh.

Ví dụ, trong dữ liệu nhà ở:

- Diện tích sử dụng (m²) thường tăng cùng số phòng ngủ.
- Diện tích sử dụng có thể tăng cùng số phòng tắm.
- Số tầng có thể liên hệ với tổng diện tích sàn.

Nếu đưa tất cả biến này vào một mô hình, chúng có thể cùng mô tả một phần thông tin về quy mô căn nhà. Mô hình khó tách riêng phần đóng góp của từng biến khi các biến gần như luôn thay đổi cùng nhau.

### 1.1. Đa cộng tuyến hoàn hảo

Đa cộng tuyến **hoàn hảo** xảy ra khi có một quan hệ tuyến tính chính xác giữa các cột của ma trận thiết kế. Ví dụ:

$$
x_3=2x_1+5x_2.
$$

Khi đó một cột là tổ hợp chính xác của hai cột còn lại. Ma trận $X$ không đủ hạng cột (*rank deficient*), và ma trận $X^\top X$ không khả nghịch. Công thức nghiệm OLS thông thường:

$$
\hat{\boldsymbol\beta}=(X^\top X)^{-1}X^\top y
$$

không thể áp dụng theo dạng nghịch đảo thông thường.

Có nhiều bộ giải vẫn trả về một nghiệm bằng cách loại cột, dùng giả nghịch đảo hoặc áp dụng quy tắc số học riêng. Điều đó không có nghĩa dữ liệu đã xác định duy nhất từng hệ số. Có thể tồn tại nhiều bộ hệ số khác nhau tạo ra **cùng giá trị dự đoán** trên dữ liệu hiện tại.

Một trường hợp đơn giản là đưa cả diện tích tính bằng mét vuông và diện tích tính bằng feet vuông vào cùng mô hình. Hai cột chỉ khác nhau bởi hệ số đổi đơn vị, nên chứa cùng một thông tin.

### 1.2. Đa cộng tuyến gần hoàn hảo

Đa cộng tuyến **gần hoàn hảo** xảy ra khi quan hệ tuyến tính không chính xác tuyệt đối nhưng rất mạnh. Ví dụ:

$$
x_2\approx 0{,}05x_1+2.
$$

Khi đó nghiệm OLS có thể vẫn tồn tại, nhưng việc phân biệt tác động riêng của $x_1$ và $x_2$ trở nên khó. Những thay đổi nhỏ trong mẫu hoặc nhiễu có thể làm hệ số thay đổi đáng kể.

Đa cộng tuyến gần hoàn hảo thường không làm mô hình thất bại khi huấn luyện; nó nguy hiểm hơn ở chỗ **kết quả vẫn có vẻ hợp lệ nhưng phần giải thích hệ số thiếu ổn định**.

### 1.3. Đa cộng tuyến không đồng nghĩa với tương quan nhân quả

Tương quan giữa hai biến giải thích chỉ cho biết chúng cùng biến thiên trong dữ liệu. Nó không nói biến nào gây ra biến nào. Đa cộng tuyến là vấn đề về cấu trúc tuyến tính của các biến đầu vào trong mô hình, không phải bằng chứng về cơ chế nhân quả.

## 2. Vì sao đa cộng tuyến làm hệ số kém ổn định?

### 2.1. Ý nghĩa của hệ số hồi quy nhiều biến

Trong mô hình có nhiều biến, hệ số $\beta_j$ mô tả mức thay đổi kỳ vọng của $y$ khi $x_j$ tăng một đơn vị **trong khi giữ các biến giải thích khác cố định**, theo dạng mô hình đã chỉ định.

Nếu hai biến luôn gần như tăng cùng nhau, dữ liệu có rất ít trường hợp mà ta có thể quan sát $x_1$ thay đổi trong khi $x_2$ giữ nguyên. Vì vậy, việc ước lượng tác động riêng của từng biến dựa trên rất ít thông tin độc lập.

Ví dụ, nếu diện tích và số phòng ngủ luôn tăng cùng nhau trong tập dữ liệu, khó trả lời từ dữ liệu đó rằng **giữ nguyên diện tích**, thêm một phòng ngủ có liên hệ với giá nhà bao nhiêu. Có thể tồn tại rất ít căn nhà có cùng diện tích nhưng số phòng khác nhau để cung cấp so sánh.

### 2.2. Quan hệ với phương sai của ước lượng OLS

Với các giả định hồi quy tuyến tính cổ điển, khi ma trận thiết kế có hạng đầy đủ và phương sai sai số là $\sigma^2$, phương sai có điều kiện của vector hệ số OLS là:

$$
\operatorname{Var}(\hat{\boldsymbol\beta}\mid X)
=\sigma^2(X^\top X)^{-1}.
$$

Khi các cột của $X$ gần phụ thuộc tuyến tính, một số trị riêng của $X^\top X$ rất nhỏ. Nghịch đảo của ma trận này có các thành phần lớn, làm phương sai của một số tổ hợp hệ số tăng lên. Kết quả thường thấy:

- Sai số chuẩn của hệ số tăng.
- Khoảng tin cậy rộng.
- Ước lượng thay đổi giữa các mẫu.
- Kiểm định riêng từng hệ số có thể không có ý nghĩa thống kê dù mô hình tổng thể có khả năng giải thích tốt.

Đa cộng tuyến **không tự động tạo ra độ chệch OLS** nếu các giả định ngoại sinh và mô hình đúng vẫn được thỏa mãn. Vấn đề chủ yếu là phương sai lớn và độ chính xác thấp của ước lượng hệ số. Nếu có thêm sai dạng mô hình, biến bị bỏ sót hoặc nội sinh, đó là các vấn đề khác cần phân tích riêng.

### 2.3. Một ví dụ về hệ số thay đổi nhưng dự đoán gần như giống nhau

Giả sử diện tích $x_1$ và số phòng $x_2$ rất tương quan. Trên vùng dữ liệu quan sát, hai mô hình sau có thể tạo ra dự đoán tương tự:

$$
\hat y_A=100+3x_1+10x_2,
$$

$$
\hat y_B=120+5x_1-10x_2.
$$

Nếu trong dữ liệu $x_2$ gần bằng $0{,}1x_1+1$, thay quan hệ đó vào hai phương trình sẽ cho:

$$
\hat y_A\approx110+4x_1,\qquad
\hat y_B\approx110+4x_1.
$$

Cả hai mô hình có thể tạo dự đoán gần như giống nhau trong vùng quan sát, dù từng hệ số rất khác nhau. Đây là trực giác của đa cộng tuyến: **dữ liệu có thể xác định khá tốt tổ hợp dự đoán nhưng không xác định tốt cách chia đóng góp giữa các biến**.

Khi dự đoán một căn nhà nằm ngoài quan hệ thường thấy giữa diện tích và số phòng, hai mô hình có thể đưa ra kết quả rất khác. Vì vậy, dự đoán có thể ổn định trong vùng dữ liệu hiện tại nhưng thiếu ổn định khi ngoại suy.

### 2.4. Dấu hệ số có thể trái với tương quan đơn biến

Có thể quan sát thấy:

- Diện tích có tương quan dương với giá nhà.
- Số phòng cũng có tương quan dương với giá nhà.
- Nhưng khi đưa cả hai vào mô hình, hệ số của số phòng trở nên rất nhỏ hoặc âm.

Điều đó không nhất thiết là lỗi tính toán. Hệ số đa biến trả lời câu hỏi **số phòng liên hệ với giá thế nào khi diện tích được giữ cố định**. Trong những căn nhà cùng diện tích, nhiều phòng hơn có thể đồng nghĩa phòng nhỏ hơn, hoặc nhóm căn nhà đó thuộc một phân khúc khác. Dấu hệ số cần được diễn giải theo điều kiện của mô hình, không so trực tiếp với tương quan đơn biến.

## 3. Ví dụ thực tế: diện tích và số phòng của căn nhà

Giả sử một nhóm xây dựng mô hình dự đoán giá nhà từ:

- $x_1$: diện tích sử dụng, đơn vị m².
- $x_2$: số phòng ngủ.
- $y$: giá bán, đơn vị triệu đồng.

Trong mẫu thu thập, nhà lớn thường có nhiều phòng ngủ. Ma trận tương quan giả định:

| Biến | Diện tích | Số phòng ngủ | Giá nhà |
| --- | ---: | ---: | ---: |
| Diện tích | 1,00 | 0,96 | 0,82 |
| Số phòng ngủ | 0,96 | 1,00 | 0,79 |
| Giá nhà | 0,82 | 0,79 | 1,00 |

Các hệ số tương quan trong bảng là **số liệu giả định để minh họa**. Chúng gợi ý diện tích và số phòng có thông tin chồng lấn. Nhưng chỉ nhìn tương quan cặp đôi chưa đủ để kết luận mức đa cộng tuyến của toàn bộ tập đặc trưng.

### 3.1. Hai mô hình cần được phân biệt

**Mô hình A — chỉ dùng diện tích:**

$$
y=\beta_0+\beta_1x_1+\varepsilon.
$$

**Mô hình B — dùng cả diện tích và số phòng:**

$$
y=\beta_0+\beta_1x_1+\beta_2x_2+\varepsilon.
$$

Mô hình B có thể giảm sai số huấn luyện, nhưng sai số chuẩn của $\hat\beta_1$ và $\hat\beta_2$ có thể tăng vì hai biến giải thích chứa thông tin gần trùng nhau. Nếu mục tiêu là giải thích riêng ảnh hưởng của từng biến, đây là vấn đề đáng quan tâm. Nếu mục tiêu là dự đoán, cần so sánh trên dữ liệu chưa thấy để xem việc thêm biến có giúp ích hay không.

### 3.2. Vì sao không nên kết luận chỉ từ p-value của từng hệ số?

Một mô hình có thể có:

- $R^2$ tương đối cao.
- Kiểm định F cho thấy nhóm biến giải thích có ích tổng thể.
- Nhưng p-value riêng của diện tích và số phòng đều lớn.

Tình huống này có thể xảy ra khi các biến cùng giải thích một phần biến thiên của giá nhà nhưng khó tách riêng đóng góp. Không nên vội xóa cả hai chỉ vì từng p-value lớn; cũng không nên khẳng định cả hai đều có tác động riêng chỉ vì $R^2$ cao.

Hãy xem xét câu hỏi nghiên cứu, độ ổn định hệ số, khoảng tin cậy, VIF và hiệu năng trên dữ liệu mới.

## 4. Đa cộng tuyến ảnh hưởng đến điều gì?

| Khía cạnh | Tác động có thể xảy ra | Cần kiểm tra |
| --- | --- | --- |
| **Hệ số** | Độ lớn và dấu thay đổi mạnh giữa các mẫu. | Bootstrap, split stability, khoảng tin cậy. |
| **Sai số chuẩn** | Tăng, làm khoảng tin cậy rộng. | Standard error, VIF, ma trận thiết kế. |
| **Kiểm định từng biến** | Khó phát hiện đóng góp riêng của từng biến. | Kiểm định nhóm biến, giả thuyết và mục tiêu phân tích. |
| **Dự đoán trong vùng quan sát** | Có thể vẫn tốt nếu tổ hợp tuyến tính được xác định ổn định. | Validation/test trên cùng phân phối. |
| **Ngoại suy** | Có thể rất nhạy khi quan hệ giữa các biến thay đổi. | Kiểm tra vùng hỗ trợ, kịch bản ngoài phân phối. |
| **Diễn giải** | Khó gán phần đóng góp riêng cho từng đặc trưng. | Kiến thức miền, thiết kế dữ liệu và phương pháp regularization. |

Do đó, đa cộng tuyến không phải lúc nào cũng là lý do phải loại bỏ biến. Quyết định xử lý phụ thuộc việc ta ưu tiên **suy luận/diễn giải hệ số** hay **dự đoán chính xác**.

## 5. Chẩn đoán ban đầu bằng ma trận tương quan

Ma trận tương quan là bước khám phá dễ thực hiện. Với hai biến số liên tục, tương quan Pearson:

$$
r_{xy}=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sqrt{\sum_i(x_i-\bar x)^2\sum_i(y_i-\bar y)^2}}.
$$

Giá trị gần $+1$ biểu thị quan hệ tuyến tính dương mạnh; gần $-1$ biểu thị quan hệ tuyến tính âm mạnh. Giá trị gần 0 chỉ nói rằng quan hệ tuyến tính cặp đôi yếu, không loại trừ quan hệ phi tuyến hoặc phụ thuộc tuyến tính giữa một biến với **tổ hợp nhiều biến khác**.

### 5.1. Cách đọc ma trận tương quan

- Tìm các cặp có tương quan tuyệt đối lớn.
- Kiểm tra xem các biến đó có đo gần cùng một khái niệm không.
- Xem xét đơn vị, cách tạo feature và quan hệ nghiệp vụ.
- Đối chiếu với VIF hoặc condition number trước khi kết luận.

Ngưỡng như $|r|>0{,}8$ hoặc $|r|>0{,}9$ đôi khi được dùng như tín hiệu cần xem xét, nhưng **không phải quy tắc quyết định phổ quát**. Ngưỡng phù hợp phụ thuộc cỡ mẫu, mục tiêu và cấu trúc đặc trưng.

### 5.2. Vì sao tương quan cặp đôi có thể bỏ sót?

Giả sử:

$$
x_3\approx x_1+x_2.
$$

Từng cặp $(x_1,x_3)$ hoặc $(x_2,x_3)$ có thể không có tương quan quá cao nếu $x_1$ và $x_2$ cùng biến thiên theo cách phức tạp. Tuy nhiên, $x_3$ vẫn có thể được dự đoán rất tốt từ **hai biến cùng lúc**. Đây là lý do VIF và các chẩn đoán dựa trên toàn ma trận thiết kế hữu ích hơn việc chỉ nhìn heatmap.

### 5.3. Tương quan cao có thể là điều mong đợi

Một số feature được tạo ra từ cùng một nguồn hoặc có quan hệ nghiệp vụ rõ ràng. Ví dụ:

- Tổng doanh thu và doanh thu trung bình nhân số giao dịch.
- Diện tích sàn và số phòng.
- Nhiệt độ Celsius và Fahrenheit.

Nếu một biến là phép đổi đơn vị chính xác của biến khác, giữ cả hai trong cùng mô hình tuyến tính thường không cần thiết. Nếu hai biến đo các khía cạnh khác nhau nhưng có tương quan, quyết định giữ hay loại cần dựa vào câu hỏi và độ ổn định thực tế.

## 6. Variance Inflation Factor (VIF)

**VIF** đo mức độ phương sai của hệ số một biến bị phóng đại do quan hệ tuyến tính của biến đó với các biến giải thích còn lại.

Để tính VIF cho biến $x_j$, hồi quy $x_j$ theo tất cả biến giải thích khác và lấy hệ số xác định $R_j^2$. Khi mô hình phụ có intercept:

$$
\operatorname{VIF}_j=\frac{1}{1-R_j^2}.
$$

Nếu các biến khác dự đoán $x_j$ rất tốt, $R_j^2$ gần 1 và VIF lớn. Nếu $x_j$ không được giải thích tuyến tính bởi các biến còn lại, $R_j^2$ gần 0 và VIF gần 1.

### 6.1. Ví dụ tính VIF

Giả sử hồi quy phụ cho biến diện tích có $R_j^2=0{,}96$:

$$
\operatorname{VIF}=\frac{1}{1-0{,}96}=25.
$$

Điều đó cho biết phương sai ước lượng hệ số diện tích trong mô hình nhiều biến cao gấp 25 lần so với tình huống biến đó trực giao với các biến giải thích còn lại, trong điều kiện so sánh phù hợp của công thức VIF. Sai số chuẩn tăng theo căn bậc hai, tức hệ số phóng đại sai số chuẩn là $\sqrt{25}=5$.

VIF không đo độ lớn hệ số và không cho biết biến nào là nguyên nhân nghiệp vụ. Nó chỉ là chẩn đoán về mức độ phụ thuộc tuyến tính trong thiết kế.

### 6.2. Các ngưỡng VIF thường gặp

| VIF | Cách diễn giải tham khảo |
| ---: | --- |
| Gần 1 | Ít bị giải thích tuyến tính bởi các biến còn lại. |
| 1–5 | Có thể có tương quan; thường cần xem xét trong bối cảnh. |
| 5–10 | Có thể đáng chú ý, đặc biệt nếu mục tiêu là diễn giải hệ số. |
| Trên 10 | Thường là dấu hiệu cần điều tra sâu. |

Các mốc 5 và 10 là **quy ước kinh nghiệm**, không phải định luật thống kê. Một mô hình dự đoán có thể chấp nhận VIF cao nếu kiểm định ngoài mẫu tốt và không cần diễn giải riêng từng hệ số. Một nghiên cứu cần ước lượng hệ số chính xác có thể cần xem xét ngay cả khi VIF thấp hơn các mốc này.

### 6.3. Tính VIF bằng Python

Ví dụ dùng pandas và statsmodels:

~~~python
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor

# X chỉ chứa các biến giải thích số đã được làm sạch.
# VIF được tính trên cùng tập quan sát và có intercept.
X = train_data[
    ["area_m2", "bedroom_count", "bathroom_count"]
].dropna()
X_design = sm.add_constant(X, has_constant="add")

vif_table = pd.DataFrame({
    "feature": X.columns,
    "VIF": [
        variance_inflation_factor(X_design.to_numpy(), i + 1)
        for i in range(len(X.columns))
    ],
})
print(vif_table.sort_values("VIF", ascending=False))
~~~

Lưu ý:

- VIF ở đây được tính cho các biến giải thích, không báo VIF cho intercept.
- Các biến phân loại sau one-hot encoding cũng có thể tạo quan hệ tuyến tính, đặc biệt nếu giữ đủ tất cả dummy cùng intercept.
- Nếu có quan hệ tuyến tính hoàn hảo, VIF có thể vô hạn hoặc thư viện báo cảnh báo/sai số số học.
- Cần dùng cùng tập quan sát cho các hồi quy phụ. Việc drop missing theo từng biến khác nhau có thể làm VIF không còn so sánh trực tiếp.
- VIF cao không tự động có nghĩa phải xóa feature; cần hiểu biến nào là thiết yếu và mục tiêu của mô hình.

### 6.4. Dummy variable trap

Giả sử biến khu vực có ba nhóm A, B, C. Nếu mã hóa thành ba cột one-hot và đồng thời có intercept:

$$
D_A+D_B+D_C=1.
$$

Ba cột dummy cộng lại luôn bằng 1, trùng với cột intercept. Đây là **đa cộng tuyến hoàn hảo**. Cách mã hóa tham chiếu thông dụng là giữ hai dummy và chọn một nhóm làm baseline, hoặc dùng bộ mã hóa có xử lý tự động một nhóm tham chiếu. Nếu dùng regularization, cách mã hóa vẫn cần được hiểu vì nó ảnh hưởng cách diễn giải hệ số.

## 7. Condition number và singular value

VIF hữu ích theo từng biến; **condition number** nhìn vào mức độ gần suy biến của toàn ma trận thiết kế. Nó đặc biệt có ích khi phụ thuộc tuyến tính xuất hiện từ tổ hợp nhiều cột.

### 7.1. Singular value decomposition

Ma trận thiết kế có thể phân rã:

$$
X=U\Sigma V^\top,
$$

trong đó các phần tử đường chéo của $\Sigma$ là singular values:

$$
\sigma_1\ge\sigma_2\ge\cdots\ge\sigma_r\ge0.
$$

Nếu singular value nhỏ nhất gần 0, có một hướng trong không gian biến giải thích mà dữ liệu gần như không cung cấp thông tin độc lập. Condition number theo chuẩn 2:

$$
\kappa_2(X)=\frac{\sigma_{\max}(X)}{\sigma_{\min}(X)}.
$$

Nếu $\sigma_{\min}=0$, condition number là vô hạn. Lưu ý:

$$
\kappa_2(X^\top X)=\kappa_2(X)^2
$$

khi ma trận có hạng đầy đủ. Vì vậy condition number của $X$ và của $X^\top X$ có thể khác nhau đáng kể; khi báo cáo cần nói rõ ma trận nào được dùng.

### 7.2. Chuẩn hóa trước khi so sánh condition number

Condition number nhạy với thang đo. Nếu một cột đo diện tích theo mét vuông (hàng trăm) và một cột đo tỷ lệ (0 đến 1), giá trị condition number có thể lớn một phần do khác biệt đơn vị.

Để xem xét cấu trúc tương quan, có thể:

1. Trừ trung bình từng cột.
2. Chia cho độ lệch chuẩn khác 0.
3. Tính condition number của ma trận đã chuẩn hóa.

Chuẩn hóa **không xóa đa cộng tuyến**. Nó chỉ giúp giảm ảnh hưởng do khác thang đo khi chẩn đoán. Khi có intercept, nên xác định rõ có tính intercept trong phép chẩn đoán hay không; một cách thường dùng là chẩn đoán các cột feature đã center/scale riêng.

### 7.3. Tính condition number bằng Python

~~~python
import numpy as np

feature_columns = ["area_m2", "bedroom_count", "bathroom_count"]
X = train_data[feature_columns].dropna().to_numpy(dtype=float)

means = X.mean(axis=0)
scales = X.std(axis=0, ddof=0)
if np.any(scales == 0):
    raise ValueError("A feature is constant; inspect or remove it")

X_standardized = (X - means) / scales
condition_number = np.linalg.cond(X_standardized, p=2)
singular_values = np.linalg.svd(
    X_standardized, compute_uv=False
)

print("Condition number:", condition_number)
print("Smallest singular value:", singular_values[-1])
~~~

Không có một ngưỡng condition number đúng cho mọi bộ dữ liệu. Một số tài liệu dùng các mốc như 10, 30 hoặc 100 để cảnh báo theo cách chuẩn hóa cụ thể, nhưng cần xem **quy mô mẫu, thang đo, số cột và mục tiêu**. Condition number lớn là tín hiệu cần điều tra, không phải bằng chứng tự đủ để loại biến.

## 8. Kiểm tra độ ổn định của hệ số

Chẩn đoán VIF và condition number cho biết cấu trúc của $X$. Để hiểu mức độ ảnh hưởng trong bài toán cụ thể, hãy quan sát **hệ số thay đổi thế nào khi dữ liệu thay đổi hợp lý**.

### 8.1. So sánh hệ số qua các mẫu

Một quy trình đơn giản:

1. Chia dữ liệu thành các mẫu hoặc các fold phù hợp.
2. Fit cùng dạng mô hình trên từng mẫu.
3. Ghi hệ số, sai số chuẩn, khoảng tin cậy và metric ngoài mẫu.
4. So sánh dấu, độ lớn và thứ hạng của các hệ số.
5. Kiểm tra liệu biến động hệ số có tập trung ở các biến VIF cao hay không.

Với dữ liệu thời gian, dùng các giai đoạn hoặc rolling-origin split thay vì chia ngẫu nhiên nếu mục tiêu là dự đoán tương lai. Nếu nhiều hàng thuộc cùng một thực thể, cân nhắc chia theo thực thể hoặc bootstrap theo cụm để phản ánh đúng đơn vị độc lập.

### 8.2. Bootstrap hệ số

Bootstrap lấy mẫu có hoàn lại từ dữ liệu để xem phân phối của ước lượng. Nếu hệ số của một biến biến thiên rộng hoặc đổi dấu qua nhiều mẫu bootstrap, đó là dấu hiệu hệ số riêng lẻ không ổn định.

Bootstrap không sửa được đa cộng tuyến; nó giúp **đo biểu hiện của bất ổn** trên dữ liệu và thiết kế lấy mẫu hiện có. Nếu cấu trúc lấy mẫu có cụm, cần bootstrap theo cụm thay vì lấy từng dòng độc lập.

### 8.3. Độ ổn định hệ số và độ ổn định dự đoán là hai điều khác nhau

Hãy theo dõi cả:

- **Coefficient stability:** hệ số có giữ dấu và độ lớn tương đối qua các mẫu không?
- **Prediction stability:** dự đoán và metric trên các tập kiểm tra có ổn định không?
- **Extrapolation stability:** dự đoán thay đổi thế nào khi đầu vào nằm ngoài quan hệ tương quan thường thấy?

Một mô hình có thể có hệ số rất bất ổn nhưng dự đoán trong vùng quan sát vẫn tốt. Ngược lại, hệ số nhìn ổn định không bảo đảm mô hình dự đoán tốt nếu dạng hàm sai hoặc dữ liệu thay đổi phân phối.

## 9. Thực hành Python: VIF, condition number và bootstrap

Ví dụ sau tạo dữ liệu nhà ở giả lập, trong đó diện tích và số phòng ngủ có quan hệ tuyến tính mạnh. Ta fit OLS, tính VIF, condition number và dùng bootstrap để quan sát độ biến động của hệ số.

Các số liệu là **dữ liệu tổng hợp để học cách chẩn đoán**, không phải kết quả khảo sát thị trường nhà ở.

~~~python
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor

rng = np.random.default_rng(42)
n = 300

area_m2 = rng.normal(loc=100, scale=20, size=n)
bedroom_count = (
    2 + 0.05 * (area_m2 - 100) + rng.normal(0, 0.15, size=n)
)
bathroom_count = (
    1 + 0.025 * (area_m2 - 100) + rng.normal(0, 0.25, size=n)
)

# Gia nha gia lap: don vi trieu dong.
price = (
    80 + 2.8 * area_m2 + 12 * bedroom_count
    + rng.normal(0, 20, size=n)
)

data = pd.DataFrame({
    "area_m2": area_m2,
    "bedroom_count": bedroom_count,
    "bathroom_count": bathroom_count,
    "price_million": price,
})

features = ["area_m2", "bedroom_count", "bathroom_count"]
X = data[features]
y = data["price_million"]
X_ols = sm.add_constant(X, has_constant="add")

ols = sm.OLS(y, X_ols).fit()
print(ols.summary())

# VIF cho tung feature, khong tinh intercept.
vif = pd.DataFrame({
    "feature": features,
    "VIF": [
        variance_inflation_factor(X_ols.to_numpy(), i + 1)
        for i in range(len(features))
    ],
})
print(vif.sort_values("VIF", ascending=False))

# Condition number tren feature da center va scale.
X_array = X.to_numpy(dtype=float)
X_scaled = (
    X_array - X_array.mean(axis=0)
) / X_array.std(axis=0, ddof=0)
print("Condition number:", np.linalg.cond(X_scaled))

# Bootstrap de quan sat do bien dong he so.
bootstrap_coefs = []
for _ in range(300):
    sample_idx = rng.integers(0, n, size=n)
    X_boot = sm.add_constant(
        X.iloc[sample_idx].reset_index(drop=True), has_constant="add"
    )
    y_boot = y.iloc[sample_idx].reset_index(drop=True)
    fit_boot = sm.OLS(y_boot, X_boot).fit()
    bootstrap_coefs.append(fit_boot.params)

bootstrap_table = pd.DataFrame(bootstrap_coefs)
print("Bootstrap coefficient standard deviation:")
print(bootstrap_table.std())
print("Bootstrap coefficient quantiles:")
print(bootstrap_table.quantile([0.025, 0.5, 0.975]))
~~~

### 9.1. Đọc kết quả

Không nên kỳ vọng một con số cố định giống nhau giữa các phiên bản thư viện hoặc môi trường. Hãy tập trung vào cách đọc:

- Bảng tương quan cho thấy biến nào cùng biến thiên.
- VIF cao chỉ ra một biến có thể được giải thích tốt bởi các biến còn lại.
- Condition number lớn sau khi chuẩn hóa gợi ý ma trận thiết kế gần suy biến.
- Độ lệch chuẩn và các phân vị bootstrap cho biết hệ số dao động ra sao khi mẫu thay đổi.
- Nếu hệ số diện tích và số phòng thay đổi mạnh nhưng dự đoán tổng thể ít thay đổi, mô hình đang phân chia thông tin chung giữa các hệ số theo cách thiếu ổn định.

Với dữ liệu thật, cần so sánh thêm khoảng tin cậy, sai số dự đoán trên validation/test và độ ổn định qua các giai đoạn. Bootstrap trong ví dụ lấy mẫu từng dòng độc lập; nếu dữ liệu có nhiều căn nhà trong cùng dự án hoặc khu vực, nên cân nhắc bootstrap theo cụm.

## 10. Cách xử lý đa cộng tuyến

Không có một biện pháp duy nhất phù hợp cho mọi trường hợp. Trước tiên hãy xác định **mục tiêu chính**: giải thích hệ số, ước lượng một quan hệ cụ thể, hay dự đoán trên dữ liệu mới.

### 10.1. Giữ một biến đại diện theo hiểu biết miền

Nếu hai biến gần như đo cùng một khái niệm, có thể chọn biến:

- Được đo tin cậy hơn.
- Có ý nghĩa trực tiếp hơn với câu hỏi.
- Sẵn có tại thời điểm dự đoán.
- Ít thiếu và ổn định hơn khi triển khai.

Ví dụ, nếu tổng diện tích sàn đã được xác định chính xác và mục tiêu là dự đoán giá nhà, nhóm có thể chọn diện tích thay vì đồng thời dùng nhiều biến gần như là phép đo lại quy mô. Tuy nhiên, không nên loại số phòng một cách máy móc nếu nó chứa thông tin riêng có ý nghĩa.

### 10.2. Gộp biến thành một đặc trưng có ý nghĩa

Khi nhiều biến đo các mặt của cùng một khái niệm, có thể xây dựng chỉ số tổng hợp:

- Tổng số phòng chức năng.
- Mật độ phòng trên diện tích.
- Tổng chi tiêu trên mỗi giao dịch.
- Chỉ số quy mô từ nhiều phép đo liên quan.

Phải định nghĩa công thức, đơn vị và cách xử lý thiếu. Một chỉ số tổng hợp dễ giải thích có thể phù hợp hơn một nhóm biến chồng lấn, nhưng nó cũng thay đổi câu hỏi mà hệ số mô hình trả lời.

### 10.3. Loại bỏ biến dư thừa

Nếu một cột là bản sao tuyến tính chính xác của cột khác hoặc là phép đổi đơn vị, loại một cột thường là lựa chọn rõ ràng. Với quan hệ gần đúng, quyết định cần xét:

- Biến nào có chất lượng đo tốt hơn?
- Biến nào cần thiết theo mục tiêu nghiệp vụ?
- Việc loại biến có làm mất khả năng dự đoán hoặc thông tin quan trọng không?
- Kết quả có ổn định qua các split và nhóm dữ liệu không?

Không nên xóa biến chỉ để đưa tất cả VIF xuống dưới một ngưỡng mà không xem xét nội dung bài toán.

### 10.4. Ridge regression

Ridge thêm một hình phạt L2 vào hàm mất mát:

$$
\hat{\boldsymbol\beta}_{\mathrm{ridge}}
=\arg\min_{\boldsymbol\beta}
\left[
\sum_{i=1}^{n}(y_i-\hat y_i)^2
+\lambda\sum_{j=1}^{p}\beta_j^2
\right].
$$

Thông thường intercept không bị phạt. Khi $\lambda$ tăng, các hệ số bị co về gần 0; các biến tương quan có xu hướng chia sẻ trọng số thay vì tạo ra các hệ số rất lớn trái dấu như OLS có thể gặp.

Ridge thường làm **độ ổn định dự đoán và hệ số được cải thiện**, đổi lại ước lượng bị chệch có chủ đích do regularization. $\lambda$ cần được chọn bằng cross-validation trên train, không dùng test để điều chỉnh.

Do hình phạt phụ thuộc độ lớn hệ số, nên chuẩn hóa feature trước khi fit Ridge. Nếu không, biến có đơn vị lớn có thể chịu mức phạt khác biệt không mong muốn.

### 10.5. Lasso và Elastic Net

**Lasso** dùng hình phạt L1:

$$
\hat{\boldsymbol\beta}_{\mathrm{lasso}}
=\arg\min_{\boldsymbol\beta}
\left[
\sum_i(y_i-\hat y_i)^2
+\lambda\sum_j|\beta_j|
\right].
$$

Lasso có thể đưa một số hệ số về đúng 0, tạo mô hình thưa. Tuy nhiên, với nhóm biến tương quan mạnh, nó có thể chọn một biến và loại biến khác theo những thay đổi nhỏ của mẫu; biến được chọn không nhất thiết là biến duy nhất có ý nghĩa khoa học.

**Elastic Net** kết hợp L1 và L2:

$$
\min_{\boldsymbol\beta}
\left[
\mathrm{RSS}
+\lambda\left(
\alpha\sum_j|\beta_j|
+\frac{1-\alpha}{2}\sum_j\beta_j^2
\right)
\right].
$$

Thành phần L2 có thể giúp các biến tương quan được giữ lại theo nhóm ổn định hơn Lasso thuần trong nhiều tình huống. Kết quả vẫn phụ thuộc dữ liệu, chuẩn hóa và tham số được chọn.

### 10.6. Principal Component Analysis (PCA)

PCA biến các feature ban đầu thành các thành phần trực giao theo phương sai của dữ liệu. Dùng các thành phần chính thay cho những biến tương quan có thể giảm phụ thuộc tuyến tính trong không gian mới.

Ưu điểm:

- Các thành phần chính không tương quan tuyến tính trên tập dùng để fit PCA.
- Có thể giảm chiều và giảm nhiễu trong một số bài toán.

Giới hạn:

- Thành phần chính là tổ hợp của nhiều biến gốc, khó diễn giải trực tiếp.
- Thành phần giữ phương sai lớn nhất không nhất thiết giữ thông tin dự đoán tốt nhất cho $y$.
- PCA không tự chọn biến theo mục tiêu hồi quy.
- PCA phải được fit trên train trong pipeline; không fit trên toàn bộ dữ liệu trước khi chia tập.

### 10.7. Thu thập thêm dữ liệu có biến thiên độc lập

Thêm nhiều quan sát không tự động giải quyết đa cộng tuyến nếu dữ liệu mới vẫn tuân theo đúng quan hệ gần tuyến tính cũ. Điều hữu ích là có những quan sát trong đó các biến thay đổi **ít phụ thuộc nhau hơn**.

Ví dụ, nếu mọi căn nhà lớn đều có nhiều phòng, cần thu thập thêm những căn có diện tích tương tự nhưng cách bố trí số phòng khác nhau. Thiết kế khảo sát hoặc thí nghiệm có thể tạo ra thông tin độc lập tốt hơn.

### 10.8. Centering và scaling

Trừ trung bình (*centering*) và chia độ lệch chuẩn (*scaling*) giúp các biến có thang đo tương thích, cải thiện ổn định số học và hỗ trợ regularization.

Nhưng với quan hệ tuyến tính giữa các biến gốc, **chuẩn hóa không loại bỏ đa cộng tuyến**. VIF thường không đổi khi chỉ thay đổi đơn vị tuyến tính của một biến (với intercept và cùng mẫu). Centering đặc biệt có ích với đa cộng tuyến không thiết yếu do tạo biến bình phương hoặc tương tác; nó không phải cách chữa cho mọi quan hệ tuyến tính mạnh giữa các biến gốc.

### 10.9. Residualization

Có thể hồi quy $x_2$ theo $x_1$, sau đó lấy phần dư:

$$
r_2=x_2-\widehat{\mathbb E}[x_2\mid x_1].
$$

Phần dư $r_2$ mô tả phần biến thiên của $x_2$ chưa được giải thích tuyến tính bởi $x_1$. Nếu hồi quy $x_2$ theo **toàn bộ các biến giải thích còn lại** (có xử lý intercept nhất quán) rồi đưa phần dư cùng các biến đó vào mô hình, định lý Frisch–Waugh–Lovell cho biết hệ số của phần dư tương ứng với hệ số của $x_2$ trong mô hình OLS ban đầu trên cùng mẫu.

Residualization vì thế là một cách nhìn vào **phần thông tin riêng còn lại** của biến, không tạo thêm thông tin mới. Nếu phần dư có phương sai rất nhỏ, hệ số vẫn có thể bất ổn; phép biến đổi này không tự giải quyết vấn đề thiếu biến thiên độc lập. Khi dùng như bước tiền xử lý cho dữ liệu mới, phép hồi quy tạo phần dư phải được fit trên train và áp dụng nhất quán cho validation/test/production.

## 11. Ví dụ chọn phương pháp theo mục tiêu

Giả sử mô hình giá nhà có diện tích, số phòng ngủ và số phòng tắm. Nhóm phát hiện VIF của diện tích và số phòng ngủ cao, còn mục tiêu dự án có hai hướng khác nhau.

### 11.1. Nếu mục tiêu là giải thích hệ số

Nhóm muốn ước lượng mối liên hệ riêng của diện tích với giá nhà khi giữ các biến khác cố định. Có thể:

1. Xem lại định nghĩa và chất lượng đo của diện tích, số phòng.
2. Kiểm tra dữ liệu có đủ căn nhà có cùng diện tích nhưng số phòng khác nhau hay không.
3. Xem VIF, sai số chuẩn và khoảng tin cậy.
4. Định nghĩa trước biến nào là biến trọng tâm, biến nào là biến điều chỉnh theo câu hỏi nghiên cứu.
5. Nếu dữ liệu không có đủ biến thiên độc lập, báo cáo rằng hiệu ứng riêng khó xác định; không cố diễn giải một hệ số bất ổn như kết luận chắc chắn.

Loại số phòng có thể làm hệ số diện tích ổn định hơn, nhưng cũng thay đổi câu hỏi ước lượng. Không được diễn giải hệ số mới như thể nó vẫn là tác động của diện tích khi giữ số phòng cố định.

### 11.2. Nếu mục tiêu là dự đoán giá nhà

Nhóm quan tâm giá dự đoán cho các căn nhà tương tự những căn đã quan sát. Có thể:

1. Giữ cả hai biến nếu chúng sẵn có và chất lượng tốt.
2. So sánh OLS với Ridge hoặc Elastic Net.
3. Chọn regularization bằng cross-validation trên train.
4. So sánh RMSE/MAE trên cùng validation và test.
5. Kiểm tra lỗi theo phân khúc diện tích, số phòng và khu vực.
6. Kiểm tra các căn nằm ngoài quan hệ thông thường giữa diện tích và số phòng.

Nếu Ridge có hiệu năng tương đương OLS nhưng hệ số ít biến động hơn, Ridge có thể là lựa chọn phù hợp. Nếu OLS có metric tốt hơn một chút nhưng hệ số thay đổi mạnh, cần cân nhắc chi phí diễn giải và độ ổn định khi triển khai.

### 11.3. So sánh các lựa chọn

| Phương pháp | Khi hữu ích | Đánh đổi |
| --- | --- | --- |
| Giữ nguyên OLS | Mục tiêu dự đoán và kiểm tra ngoài mẫu cho thấy ổn định; hoặc cần mô hình tham chiếu. | Hệ số riêng có thể thiếu ổn định. |
| Loại một biến dư thừa | Có quan hệ xác định hoặc biến không cần cho câu hỏi. | Có thể bỏ mất thông tin riêng. |
| Gộp thành chỉ số | Các biến đo cùng một khái niệm và có công thức nghiệp vụ rõ. | Hệ số chuyển sang diễn giải chỉ số mới. |
| Ridge | Nhiều biến tương quan, muốn giảm phương sai và ổn định dự đoán. | Hệ số bị co, không còn là OLS không chệch. |
| Lasso | Cần mô hình thưa và lựa chọn biến. | Chọn biến trong nhóm tương quan có thể không ổn định. |
| Elastic Net | Cần sparsity nhưng vẫn muốn thành phần L2 cho nhóm biến liên quan. | Cần chọn nhiều tham số; diễn giải vẫn cần thận trọng. |
| PCA | Muốn giảm chiều và chấp nhận thành phần khó diễn giải. | Thành phần tối đa phương sai không chắc tối ưu cho mục tiêu $y$. |
| Thu thập thêm dữ liệu | Có thể mở rộng vùng biến thiên độc lập giữa các feature. | Tốn thời gian/chi phí; thêm dữ liệu cùng cấu trúc có thể không giúp. |

## 12. Thực hành Ridge trên cùng phép chia dữ liệu

Đoạn mã sau minh họa cách so sánh OLS và Ridge trên cùng train/test. Việc chuẩn hóa được đặt bên trong pipeline để tham số scale chỉ được fit từ train. Alpha được chọn bằng cross-validation bên trong tập train.

~~~python
import numpy as np
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.model_selection import (
    GridSearchCV, KFold, train_test_split
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error

feature_columns = [
    "area_m2",
    "bedroom_count",
    "bathroom_count",
]
X = data[feature_columns]
y = data["price_million"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.25, random_state=7
)

ols = LinearRegression()
ols.fit(X_train, y_train)
ols_prediction = ols.predict(X_test)

ridge = Pipeline([
    ("scale", StandardScaler()),
    ("model", Ridge()),
])
cv = KFold(n_splits=5, shuffle=True, random_state=7)
search = GridSearchCV(
    estimator=ridge,
    param_grid={"model__alpha": np.logspace(-3, 3, 50)},
    scoring="neg_root_mean_squared_error",
    cv=cv,
)
search.fit(X_train, y_train)
ridge_prediction = search.predict(X_test)

def report_metrics(name, actual, predicted):
    rmse = np.sqrt(mean_squared_error(actual, predicted))
    mae = mean_absolute_error(actual, predicted)
    print(f"{name}: RMSE={rmse:.3f}, MAE={mae:.3f}")

report_metrics("OLS", y_test, ols_prediction)
report_metrics("Ridge", y_test, ridge_prediction)
print("Selected Ridge alpha:", search.best_params_["model__alpha"])
print("OLS coefficients:", dict(zip(feature_columns, ols.coef_)))
print(
    "Ridge coefficients on standardized inputs:",
    dict(zip(
        feature_columns,
        search.best_estimator_.named_steps["model"].coef_,
    )),
)
~~~

Lưu ý khi diễn giải:

- Đây là phép chia ngẫu nhiên cho dữ liệu giả lập; dữ liệu thực có cấu trúc thời gian hoặc nhóm cần cách chia tương ứng.
- GridSearchCV bao ngoài toàn pipeline nên StandardScaler được fit lại bên trong từng fold; không dùng thống kê scale của toàn bộ train khi đánh giá từng fold.
- Ridge coefficient được biểu diễn trên feature đã chuẩn hóa; không so trực tiếp độ lớn với hệ số OLS tính theo đơn vị gốc.
- Một lần chia train/test chỉ cho một ước lượng hiệu năng; nên dùng cross-validation hoặc nhiều split phù hợp trong giai đoạn phát triển.
- Test chỉ dùng sau khi đã chọn phương pháp và tham số. Không điều chỉnh alpha theo kết quả test.
- Không có số RMSE nào được khẳng định trước; kết quả phụ thuộc dữ liệu được tạo và phiên bản thư viện.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao gây vấn đề? | Cách làm tốt hơn |
| --- | --- | --- |
| Xóa biến có tương quan cao nhất ngay lập tức | Có thể bỏ biến quan trọng hoặc biến đo tốt hơn. | Xem mục tiêu, ý nghĩa và chất lượng đo trước. |
| Coi VIF trên 5 hoặc 10 là luật bắt buộc | Ngưỡng kinh nghiệm không phản ánh mọi bối cảnh. | Dùng VIF cùng condition number, độ ổn định và hiệu năng ngoài mẫu. |
| Chỉ xem tương quan từng cặp | Có thể bỏ sót một biến được giải thích bởi tổ hợp nhiều biến. | Kiểm tra VIF và singular values. |
| Cho rằng đa cộng tuyến luôn làm dự đoán kém | Hệ số có thể bất ổn trong khi dự đoán nội suy vẫn tốt. | Đánh giá riêng coefficient stability và prediction performance. |
| Diễn giải hệ số đa biến như tương quan đơn biến | Hai đại lượng trả lời câu hỏi khác nhau. | Nêu rõ điều kiện giữ các biến khác cố định. |
| Chuẩn hóa rồi cho rằng đa cộng tuyến đã biến mất | Scaling đổi đơn vị, không đổi quan hệ tuyến tính cơ bản. | Dùng scaling cho số học/regularization, xử lý cấu trúc phụ thuộc riêng. |
| Dùng Lasso rồi coi biến được giữ là biến duy nhất quan trọng | Lasso có thể chọn tùy ý một biến trong nhóm tương quan. | Kiểm tra ổn định lựa chọn, cân nhắc Ridge/Elastic Net và kiến thức miền. |
| Fit PCA hoặc scaler trước khi chia tập | Thông tin từ validation/test lọt vào bước học biến đổi. | Đặt biến đổi trong pipeline, fit trên train. |
| Chỉ tăng số dòng nhưng không tăng đa dạng thiết kế | Các feature vẫn gần phụ thuộc tuyến tính như trước. | Thu thập dữ liệu có biến thiên độc lập hoặc thiết kế khảo sát phù hợp. |
| Báo condition number mà không nói cách chuẩn hóa | Người đọc không biết thang đo ảnh hưởng ra sao. | Nêu ma trận, scaling, intercept và chuẩn dùng để tính. |

## 14. Bài tập tự luyện

### Bài 1 — Nhận diện đa cộng tuyến hoàn hảo

Một mô hình có hai cột:

$$
x_2=1000x_1.
$$

a. Đây là đa cộng tuyến hoàn hảo hay gần hoàn hảo?

b. Vì sao không thể ước lượng duy nhất hai hệ số OLS riêng?

c. Nếu $x_1$ là diện tích theo km² và $x_2$ là diện tích theo m², nên xử lý thế nào?

### Bài 2 — Tính VIF

Trong hồi quy phụ của một biến giải thích theo tất cả biến còn lại, ta thu được $R_j^2=0{,}90$.

a. Tính VIF.

b. Sai số chuẩn bị phóng đại theo hệ số bao nhiêu so với trường hợp VIF bằng 1?

c. VIF đó có buộc phải xóa biến không? Giải thích.

### Bài 3 — Diễn giải hệ số đảo dấu

Tương quan đơn biến của diện tích với giá nhà là dương, nhưng trong mô hình có cả diện tích và số phòng, hệ số số phòng âm.

Hãy nêu hai lý do có thể xảy ra và giải thích hệ số số phòng đang trả lời câu hỏi nào.

### Bài 4 — Chọn chẩn đoán

Một ma trận tương quan không có cặp biến nào có $|r|>0{,}8$, nhưng condition number của ma trận feature đã chuẩn hóa rất lớn.

Điều này có thể xảy ra không? Vì sao VIF/condition number giúp phát hiện điều mà kiểm tra tương quan cặp đôi có thể bỏ sót?

### Bài 5 — Chọn biện pháp theo mục tiêu

Bạn cần:

a. Ước lượng hệ số riêng của diện tích nhà khi giữ số phòng cố định.

b. Dự đoán giá nhà cho các căn tương tự dữ liệu đã có.

Với mỗi mục tiêu, hãy đề xuất ít nhất hai bước xử lý hoặc kiểm tra đa cộng tuyến.

### Bài 6 — Ridge và Lasso

Một nhóm biến có tương quan rất mạnh. Hãy so sánh cách Ridge và Lasso xử lý nhóm này. Vì sao Lasso có thể chọn một biến khác nhau giữa các lần lấy mẫu?

### Bài 7 — Bootstrap hệ số

Qua 200 mẫu bootstrap, hệ số diện tích có phân vị 2,5% là -1,0 và phân vị 97,5% là 6,5; hệ số số phòng có phân vị 2,5% là -15 và phân vị 97,5% là 22.

a. Khoảng phân vị gợi ý điều gì về độ ổn định?

b. Có thể kết luận chắc chắn diện tích làm giảm giá nhà không?

c. Cần xem thêm những chỉ số nào nếu mục tiêu chính là dự đoán?

### Gợi ý tự đối chiếu

1. (a) Hoàn hảo. (b) Hai cột chứa cùng một thông tin theo hệ số đổi đơn vị, nên nhiều cặp hệ số tạo cùng dự đoán; ma trận thiết kế không đủ hạng. (c) Chọn một đơn vị biểu diễn, ví dụ m², và bỏ cột còn lại.
2. (a) $VIF=1/(1-0{,}90)=10$. (b) Sai số chuẩn tăng theo $\sqrt{10}\approx3{,}16$ trong cách diễn giải phóng đại phương sai. (c) Không bắt buộc; cần xem mục tiêu, chất lượng đo, các biến khác, độ ổn định và hiệu năng dự đoán.
3. Hai biến có thể cùng mang thông tin về quy mô; khi giữ diện tích cố định, số phòng nhiều hơn có thể gắn với phòng nhỏ hơn hoặc phân khúc khác. Hệ số là mối liên hệ có điều kiện của số phòng khi các biến còn lại giữ nguyên, không phải tương quan đơn biến.
4. Có. Một biến có thể gần bằng tổ hợp tuyến tính của nhiều biến khác dù không có cặp nào tương quan quá cao. VIF hồi quy mỗi biến theo tất cả biến còn lại; condition number xem mức gần suy biến của toàn ma trận.
5. (a) Xác định biến trọng tâm, xem thiết kế dữ liệu có đủ biến thiên độc lập, kiểm tra VIF/SE/CI và báo cáo giới hạn nếu không tách được hiệu ứng. (b) So sánh OLS với Ridge/Elastic Net trên cùng split; kiểm tra metric ngoài mẫu, nhóm dữ liệu và ngoại suy.
6. Ridge co các hệ số về 0 và thường chia sẻ trọng số giữa biến tương quan. Lasso có thể đặt một số hệ số bằng 0 nhưng nhiều biến tương quan có thể thay thế nhau; thay đổi mẫu nhỏ làm biến được chọn đổi.
7. (a) Khoảng phân vị rộng và chứa cả giá trị âm/dương gợi ý hệ số chưa ổn định. (b) Không; phân vị bootstrap không chứng minh quan hệ nhân quả, và dấu âm chỉ là một phần của phân phối ước lượng. (c) Xem RMSE/MAE trên test, residual theo nhóm, độ ổn định qua split, hiệu năng ngoài vùng dữ liệu và độ bất định dự đoán.

## 15. Checklist khi phân tích đa cộng tuyến

- [ ] Đã xác định rõ mục tiêu: diễn giải hệ số, ước lượng quan hệ hay dự đoán?
- [ ] Đã kiểm tra các biến có cùng đơn vị, cùng nguồn hoặc là phép biến đổi tuyến tính của nhau?
- [ ] Đã xem ma trận tương quan và hiểu rằng tương quan cặp đôi không phát hiện mọi phụ thuộc đa biến?
- [ ] Đã tính VIF trên cùng tập quan sát, có xử lý intercept và biến mã hóa phù hợp?
- [ ] Đã tính condition number trên ma trận được mô tả rõ cách chuẩn hóa?
- [ ] Đã xem sai số chuẩn, khoảng tin cậy và độ ổn định hệ số qua split/bootstrap?
- [ ] Đã tách độ ổn định hệ số khỏi chất lượng dự đoán ngoài mẫu?
- [ ] Nếu dùng Ridge/Lasso/Elastic Net, đã chuẩn hóa và chọn tham số chỉ trên train?
- [ ] Nếu dùng PCA hoặc residualization, đã fit biến đổi trong pipeline và hiểu thay đổi diễn giải?
- [ ] Đã kiểm tra hiệu năng theo phân khúc và các tình huống ngoại suy?
- [ ] Đã ghi rõ giới hạn khi dữ liệu không có đủ biến thiên độc lập để tách hệ số?

## 16. Tổng kết

**Đa cộng tuyến** là hiện tượng các biến giải thích có quan hệ tuyến tính mạnh. Khi hoàn hảo, nó làm ma trận thiết kế không đủ hạng và hệ số riêng không được xác định duy nhất. Khi gần hoàn hảo, OLS vẫn có thể fit nhưng sai số chuẩn tăng, hệ số dễ dao động và việc diễn giải đóng góp riêng của từng biến trở nên khó khăn.

Ma trận tương quan là bước khám phá; **VIF** đánh giá mức độ một biến được giải thích bởi các biến còn lại; **condition number và singular values** phản ánh mức gần suy biến của toàn ma trận. Bootstrap và so sánh qua các split cho thấy sự bất ổn thực tế trong hệ số. Không có một ngưỡng duy nhất thay thế được hiểu biết về dữ liệu và mục tiêu.

Nếu cần giải thích, hãy chọn biến theo câu hỏi, chất lượng đo và thiết kế dữ liệu; nếu cần dự đoán, hãy đánh giá OLS cùng Ridge/Elastic Net trên cùng phép chia. Chuẩn hóa giúp xử lý thang đo và regularization nhưng không tự xóa đa cộng tuyến. **Quyết định tốt phải dựa trên cả độ ổn định hệ số, chất lượng dự đoán ngoài mẫu và khả năng giải thích trong bối cảnh nghiệp vụ.**
