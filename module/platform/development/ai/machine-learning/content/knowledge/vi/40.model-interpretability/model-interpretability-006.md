# SHAP và cách đọc đóng góp theo từng dự đoán

## Mục tiêu

Sau bài học này, người học có thể:

- Giải thích SHAP (SHapley Additive exPlanations) dùng để trả lời câu hỏi nào và vì sao mỗi dự đoán có thể được phân rã thành các phần đóng góp của đặc trưng.
- Đọc giá trị nền, dấu và độ lớn của SHAP value trong một dự đoán cụ thể.
- Phân biệt giải thích cục bộ cho một quan sát với phân tích mức độ quan trọng của đặc trưng trên toàn bộ tập dữ liệu.
- Chọn cách tính SHAP phù hợp với mô hình, dữ liệu nền và thang đầu ra; nhận biết các giới hạn khi diễn giải.
- Dùng SHAP như một phần của quy trình phân tích sai số và kiểm tra khả năng khái quát hóa, thay vì xem nó là bằng chứng nhân quả hoặc chứng nhận mô hình tốt.

## 1. SHAP giải quyết vấn đề gì?

Một mô hình học máy có thể dự đoán khá chính xác nhưng khó trả lời câu hỏi: **vì sao mô hình đưa ra dự đoán này cho quan sát cụ thể?** Chẳng hạn, mô hình dự đoán một khách hàng có chi tiêu tháng tới cao hơn mức thường thấy. Người phân tích cần biết những đặc trưng nào đã đẩy dự đoán lên, những đặc trưng nào kéo dự đoán xuống và mức đóng góp tương đối của chúng.

SHAP là một phương pháp gán phần đóng góp cho từng đặc trưng dựa trên giá trị Shapley trong lý thuyết trò chơi hợp tác. Có thể hình dung:

- Người chơi là các đặc trưng đầu vào.
- Kết quả của trò chơi là đầu ra của mô hình đối với một quan sát.
- Một nhóm đặc trưng cùng tham gia tạo nên dự đoán.
- SHAP phân bổ phần chênh lệch giữa dự đoán và một giá trị tham chiếu cho các đặc trưng, bằng cách xét đóng góp biên của một đặc trưng trong nhiều nhóm đặc trưng khác nhau.

Điểm quan trọng là SHAP giải thích **hành vi của mô hình đã huấn luyện** trên một quan sát và theo một cách xác định dữ liệu tham chiếu. Nó không tự chứng minh rằng đặc trưng đó gây ra kết quả ngoài đời thực.

## 2. Ý nghĩa toán học của SHAP value

Giả sử mô hình có tập đặc trưng \(F\) gồm \(M\) đặc trưng. Với quan sát cần giải thích \(x\), ký hiệu \(v_x(S)\) là giá trị đầu ra được quy ước khi chỉ biết nhóm đặc trưng \(S\subseteq F\), còn các đặc trưng ngoài nhóm được xử lý theo một cơ chế tham chiếu đã chọn.

SHAP value của đặc trưng \(i\) là trung bình có trọng số của mức thay đổi đầu ra khi thêm đặc trưng đó vào mọi nhóm có thể có:

\[
\phi_i(x)=\sum_{S\subseteq F\setminus\{i\}}
\frac{|S|!(M-|S|-1)!}{M!}
\left[v_x(S\cup\{i\})-v_x(S)\right]
\]

Trọng số trong công thức bảo đảm các thứ tự và quy mô nhóm đặc trưng được xét một cách cân bằng. Trong thực tế, không phải lúc nào cũng liệt kê được mọi tập con; các bộ giải thích SHAP sử dụng thuật toán chuyên biệt hoặc xấp xỉ để tính toán hiệu quả.

Với một cách định nghĩa đầu ra và dữ liệu tham chiếu nhất quán, lời giải thích có dạng cộng tính:

\[
f(x)=\phi_0+\sum_{i=1}^{M}\phi_i(x)
\]

Trong đó:

- \(f(x)\): đầu ra của mô hình cần giải thích, trên đúng thang đầu ra mà explainer đang sử dụng.
- \(\phi_0\): giá trị nền (base value), thường là đầu ra kỳ vọng của mô hình trên tập dữ liệu nền được chọn.
- \(\phi_i(x)\): phần đóng góp của đặc trưng \(i\) đối với quan sát \(x\).

Vì vậy, tổng các SHAP value cộng với giá trị nền sẽ khớp với đầu ra được giải thích, trong phạm vi định nghĩa và độ chính xác của explainer. Đây là tính chất **local accuracy** (tính chính xác cục bộ), không có nghĩa mô hình dự đoán đúng nhãn thực tế.

Ba tính chất thường được nhắc đến trong nền tảng SHAP là:

1. **Local accuracy:** các phần đóng góp tái tạo đầu ra của mô hình trên thang đầu ra đang xét.
2. **Missingness:** đặc trưng không được đưa vào lời giải thích theo định nghĩa trò chơi sẽ có đóng góp bằng 0.
3. **Consistency:** nếu đóng góp biên của một đặc trưng không giảm khi mô hình thay đổi, giá trị phân bổ cho đặc trưng đó cũng không giảm.

## 3. Đọc lời giải thích cho một dự đoán

Khi đọc SHAP cho một quan sát, hãy đi theo thứ tự sau.

### Bước 1: Xác định đầu ra đang được giải thích

Trước khi đọc dấu cộng hoặc trừ, cần xác định mô hình đang giải thích đầu ra nào:

- **Hồi quy:** đầu ra thường nằm trong đơn vị của biến mục tiêu, ví dụ số tiền, thời gian hoặc sản lượng.
- **Phân loại nhị phân:** explainer có thể giải thích xác suất, log-odds hoặc đầu ra thô (raw score), tùy mô hình và cấu hình.
- **Phân loại nhiều lớp:** thường cần xem lời giải thích riêng cho từng lớp. Phải kiểm tra lớp hoặc chỉ số đầu ra đang được hiển thị.

Không được mặc định mọi SHAP value đều là điểm phần trăm xác suất. Nếu đầu ra là log-odds, SHAP value cũng nằm trên thang log-odds; muốn diễn giải thành xác suất cần biến đổi toàn bộ tổng đầu ra bằng hàm logistic, chứ không thể coi từng SHAP value riêng lẻ là số điểm phần trăm.

### Bước 2: Đọc giá trị nền

Giá trị nền là mốc tham chiếu để so sánh dự đoán. Nó thường được tính từ đầu ra mô hình trên một tập dữ liệu nền (background data). Tập nền có thể là một mẫu đại diện từ dữ liệu huấn luyện hoặc một nhóm tham chiếu được xác định rõ.

Giá trị nền **không nhất thiết là trung bình của nhãn thực tế**, cũng không nhất thiết là đầu ra trung bình trên mọi người dùng hay mọi bản ghi trong thế giới thực. Nó phụ thuộc vào mô hình, tập nền và cách định nghĩa đặc trưng bị ẩn.

### Bước 3: Đọc dấu và độ lớn

Trên thang đầu ra đang xét:

- \(\phi_i(x)>0\): đặc trưng đẩy đầu ra của mô hình lên so với giá trị nền.
- \(\phi_i(x)<0\): đặc trưng kéo đầu ra của mô hình xuống so với giá trị nền.
- \(|\phi_i(x)|\) càng lớn: phần phân bổ của đặc trưng đó càng lớn đối với dự đoán đang xét.

Dấu không nói rằng đặc trưng là tốt hay xấu. Ví dụ, một đặc trưng làm tăng xác suất rời bỏ khách hàng có thể là tín hiệu rủi ro, nhưng SHAP chỉ cho biết mô hình đã sử dụng thông tin đó như thế nào.

### Ví dụ minh họa

Giả sử mô hình hồi quy dự đoán chi tiêu tháng tới, với đầu ra tính bằng triệu đồng. Giá trị nền là 2,4 triệu đồng. Với một khách hàng, lời giải thích giả định như sau:

| Thành phần | SHAP value (triệu đồng) | Cách đọc |
|---|---:|---|
| Giá trị nền | 2,4 | Mốc đầu ra tham chiếu |
| Số đơn gần đây cao | +0,7 | Đẩy dự đoán lên |
| Thời gian gắn bó dài | +0,5 | Đẩy dự đoán lên |
| Tỷ lệ sử dụng giảm | -0,4 | Kéo dự đoán xuống |
| Nhóm tuổi | +0,3 | Đẩy dự đoán lên |
| Ưu đãi đang áp dụng | +0,0 | Gần như không làm thay đổi đầu ra trong lời giải thích này |
| **Dự đoán** | **3,5** | \(2,4+0,7+0,5-0,4+0,3=3,5\) |

Các con số trên chỉ minh họa cách cộng và đọc đóng góp, không phải kết quả từ một bộ dữ liệu thực. Trong ví dụ, số đơn gần đây là yếu tố đẩy dự đoán lên mạnh nhất đối với khách hàng này; điều đó không có nghĩa số đơn gần đây luôn là yếu tố quan trọng nhất đối với mọi khách hàng.

### Bước 4: Đọc biểu đồ waterfall

Biểu đồ waterfall thường bắt đầu từ giá trị nền rồi lần lượt cộng các đóng góp dương và âm để đi đến dự đoán cuối cùng. Khi đọc biểu đồ:

1. Kiểm tra nhãn đầu ra, lớp và đơn vị.
2. Xác định giá trị nền ở điểm bắt đầu.
3. Đọc các thanh đóng góp theo độ lớn, không chỉ theo màu.
4. Kiểm tra tổng cuối cùng có khớp với đầu ra của mô hình trên cùng thang đo hay không.

Trong cấu hình hiển thị phổ biến, thanh có màu ấm thường biểu thị đóng góp dương và màu lạnh biểu thị đóng góp âm; quy ước màu có thể thay đổi theo công cụ hoặc cấu hình. Hãy dựa vào giá trị số và chú giải của biểu đồ, không chỉ dựa vào màu sắc.

## 4. Từ một dự đoán đến bức tranh toàn cục

SHAP có thể được tổng hợp qua nhiều quan sát để hỗ trợ phân tích toàn mô hình. Tuy nhiên, đây là một bước tổng hợp khác với giải thích cho một dự đoán riêng lẻ.

### Mean absolute SHAP value

Với đặc trưng \(i\), mức quan trọng toàn cục thường được tính bằng:

\[
I_i=\frac{1}{N}\sum_{n=1}^{N}|\phi_i(x_n)|
\]

Trong đó \(N\) là số quan sát được giải thích. Chỉ số này đo độ lớn đóng góp trung bình, không giữ dấu. Vì vậy, nó hữu ích để xếp hạng đặc trưng theo mức độ ảnh hưởng của mô hình, nhưng không cho biết đặc trưng thường làm đầu ra tăng hay giảm.

### Beeswarm plot

Mỗi điểm trên biểu đồ beeswarm biểu diễn một quan sát. Trục ngang là SHAP value; vị trí bên trái hoặc bên phải cho biết đóng góp âm hoặc dương trên thang đầu ra. Màu sắc thường mã hóa giá trị đặc trưng thấp hoặc cao. Biểu đồ giúp nhìn đồng thời:

- Phân bố đóng góp của một đặc trưng trên nhiều quan sát.
- Mức độ biến thiên giữa các quan sát.
- Việc giá trị cao hay thấp của đặc trưng thường đi cùng đóng góp dương hoặc âm.
- Các nhóm ngoại lệ có đóng góp rất lớn.

Không nên suy ra quan hệ đơn điệu chỉ từ màu và vị trí nếu các điểm phân tán mạnh hoặc có tương tác với đặc trưng khác.

### Dependence plot

Dependence plot đặt giá trị thực của một đặc trưng trên trục ngang và SHAP value của nó trên trục dọc. Biểu đồ có thể cho thấy ngưỡng, vùng bão hòa, quan hệ phi tuyến hoặc các cụm quan sát khác nhau. Nếu tô màu theo một đặc trưng thứ hai, biểu đồ có thể gợi ý tương tác; đây là dấu hiệu để điều tra thêm, không tự nó chứng minh cơ chế tương tác nhân quả.

### Bar plot

Bar plot thường hiển thị mean absolute SHAP value để xếp hạng đặc trưng. Nó phù hợp để tóm tắt nhanh nhưng làm mất thông tin về chiều tác động, phân bố và khác biệt giữa các nhóm. Nên đọc cùng beeswarm hoặc dependence plot khi cần hiểu sâu.

## 5. Các cách tính SHAP thường gặp

SHAP là một khung giá trị phân bổ; thuật toán cụ thể phụ thuộc loại mô hình và cách chọn explainer.

| Cách tính | Phù hợp thường gặp | Điểm cần lưu ý |
|---|---|---|
| TreeSHAP | Cây quyết định, Random Forest, Gradient Boosting và các mô hình cây được hỗ trợ | Tận dụng cấu trúc cây để tính hiệu quả; kết quả vẫn phụ thuộc cách xử lý đặc trưng bị ẩn và cấu hình đầu ra. |
| LinearSHAP | Mô hình tuyến tính | Có thể tính hiệu quả khi giả định về phân phối và tương quan đặc trưng phù hợp; tương quan mạnh khiến việc phân bổ cần được diễn giải cẩn trọng. |
| KernelSHAP | Mô hình bất kỳ có thể gọi hàm dự đoán | Không phụ thuộc cấu trúc mô hình nhưng có thể tốn thời gian; thường dùng lấy mẫu và xấp xỉ, nhạy với dữ liệu nền. |
| DeepSHAP | Một số mô hình học sâu | Dựa trên quy tắc lan truyền và xấp xỉ riêng; cần kiểm tra mức hỗ trợ đối với kiến trúc và toán tử của mô hình. |

Nếu dùng thư viện SHAP, `shap.Explainer` có thể chọn explainer phù hợp dựa trên mô hình và dữ liệu được truyền vào. Với mô hình cây, nên kiểm tra explainer thực tế được chọn và cấu hình của nó thay vì cho rằng mọi trường hợp đều có cùng thuật toán.

## 6. Quy trình thực hành với mô hình cây

Ví dụ dưới đây minh họa cho bài toán hồi quy với `RandomForestRegressor`. Giả sử dữ liệu đã được chia thành `X_train`, `X_test`, `y_train`, `y_test`; `X_train` và `X_test` là các DataFrame có cùng cột, đã qua bước tiền xử lý phù hợp. Tập kiểm tra không được dùng để huấn luyện mô hình hoặc chọn tập nền.

```python
import numpy as np
import shap
from sklearn.ensemble import RandomForestRegressor

# Huấn luyện mô hình trên tập huấn luyện.
model = RandomForestRegressor(
    n_estimators=300,
    random_state=42,
    n_jobs=-1,
)
model.fit(X_train, y_train)

# Lấy mẫu dữ liệu nền từ tập huấn luyện, không lấy từ tập kiểm tra.
background = X_train.sample(
    n=min(100, len(X_train)),
    random_state=42,
)

# Tạo explainer và giải thích một tập con của dữ liệu kiểm tra.
explainer = shap.Explainer(model, background)
X_eval = X_test.iloc[:min(100, len(X_test))]
explanation = explainer(X_eval)

# Giải thích một dự đoán cụ thể.
shap.plots.waterfall(explanation[0])

# Xem phân bố đóng góp trên nhiều quan sát.
shap.plots.beeswarm(explanation)

# Xếp hạng theo độ lớn đóng góp trung bình tuyệt đối.
shap.plots.bar(explanation)

# Kiểm tra tính cộng tính cho quan sát đầu tiên (bài toán hồi quy một đầu ra).
base_value = np.asarray(explanation[0].base_values).item()
sum_shap = np.asarray(explanation[0].values).sum()
reconstructed_output = base_value + sum_shap
model_output = model.predict(X_eval.iloc[[0]])[0]

print("Đầu ra tái tạo từ SHAP:", reconstructed_output)
print("Đầu ra mô hình:", model_output)
```

Hai giá trị cuối cần gần nhau trong phạm vi sai số số học và cách cấu hình explainer. Nếu mô hình hoặc explainer đang giải thích đầu ra khác với `model.predict` (ví dụ xác suất của một lớp thay vì raw score), cần so sánh với đúng hàm đầu ra tương ứng, không kết luận rằng SHAP sai chỉ vì đang so hai thang đo khác nhau.

### Khi dữ liệu có bước tiền xử lý

Nếu mô hình được bọc trong `Pipeline`, có mã hóa biến phân loại, chuẩn hóa hoặc tạo đặc trưng, phải xác định rõ SHAP đang giải thích:

- Các cột ban đầu mà người dùng hiểu được; hay
- Các cột sau biến đổi mà mô hình thực sự nhận vào.

Giải thích trên đặc trưng sau biến đổi có thể tạo ra nhiều cột one-hot cho cùng một biến gốc. Khi báo cáo cho người dùng nghiệp vụ, cân nhắc nhóm các cột liên quan về biến gốc và ghi rõ quy tắc tổng hợp. Không cộng tùy tiện các SHAP value nếu chúng thuộc các đầu ra, lớp hoặc thang đo khác nhau.

## 7. Những bẫy diễn giải cần tránh

### 7.1. Nhầm đóng góp của mô hình với quan hệ nhân quả

SHAP mô tả cách mô hình phân bổ đầu ra theo đặc trưng và quy tắc tham chiếu. Nó không trả lời điều gì sẽ xảy ra nếu can thiệp thực sự vào một đặc trưng trong thế giới. Một đặc trưng có SHAP value lớn không đồng nghĩa thay đổi đặc trưng đó sẽ gây ra thay đổi tương ứng ở kết quả thực tế.

### 7.2. Bỏ qua tương quan giữa các đặc trưng

Khi hai đặc trưng tương quan mạnh, việc “ẩn” một đặc trưng trong lúc vẫn giữ đặc trưng kia có thể tạo ra tổ hợp không phổ biến hoặc không thực tế. Tùy cách định nghĩa trò chơi, SHAP có thể phân bổ phần đóng góp khác nhau giữa các đặc trưng tương quan. Vì vậy:

- Ghi rõ lựa chọn xử lý phụ thuộc đặc trưng của explainer, chẳng hạn kiểu interventional hoặc tree-path-dependent nếu có.
- Kiểm tra các đặc trưng đại diện cho cùng một khái niệm và cân nhắc nhóm chúng khi báo cáo.
- Không diễn giải thứ hạng của hai đặc trưng tương quan sát nhau như một kết luận chắc chắn.

### 7.3. Chọn tập nền không phù hợp

Tập nền quyết định mốc so sánh và có thể làm thay đổi lời giải thích. Nếu mục tiêu là giải thích khách hàng hiện tại so với nhóm khách hàng huấn luyện, hãy chọn một mẫu nền đại diện cho nhóm đó. Nếu mục tiêu là so sánh với một phân khúc khác, cần nêu rõ tập tham chiếu mới. Không dùng tập kiểm tra để điều chỉnh mô hình hoặc chọn cấu hình dựa trên kết quả đánh giá cuối cùng.

### 7.4. Đọc sai thang đầu ra

Đối với phân loại, phải xác định rõ lớp được giải thích và SHAP value đang cộng trên xác suất, log-odds hay raw score. Một đóng góp `+0.2` trên log-odds không có nghĩa xác suất tăng 20 điểm phần trăm.

### 7.5. Biến đổi dữ liệu làm khó diễn giải

Các cột one-hot, đặc trưng tương tác, biến chuẩn hóa hoặc đặc trưng tổng hợp có thể khiến tên cột kỹ thuật khó hiểu. Cần lưu lại ánh xạ từ đặc trưng sau biến đổi về đặc trưng gốc, đơn vị đo và quy trình tạo đặc trưng. Nếu không, giải thích có thể đúng về mặt tính toán nhưng không hữu ích cho người đọc.

### 7.6. Xem thứ hạng toàn cục là chân lý cho mọi trường hợp

Mean absolute SHAP value tổng hợp trên một mẫu dữ liệu cụ thể. Thứ hạng có thể đổi khi thay đổi phân khúc, thời điểm, tập nền hoặc phân phối dữ liệu. Một đặc trưng ít quan trọng trung bình vẫn có thể quyết định một số trường hợp đặc biệt.

### 7.7. Dùng SHAP thay cho đánh giá chất lượng mô hình

Một mô hình dự đoán kém vẫn có thể có biểu đồ SHAP đẹp và dễ đọc. SHAP không thay thế các chỉ số phù hợp với bài toán, đánh giá trên dữ liệu chưa thấy, kiểm tra rò rỉ dữ liệu, phân tích sai số, hiệu chuẩn xác suất hoặc kiểm tra độ ổn định theo thời gian.

## 8. Kết hợp SHAP với phân tích sai số và khả năng khái quát hóa

Trong quy trình học máy, SHAP nên được dùng sau khi đã có một mô hình và một quy trình đánh giá đáng tin cậy:

1. **Chốt quy trình đánh giá:** chia dữ liệu đúng theo thời gian, nhóm hoặc đơn vị độc lập nếu bối cảnh yêu cầu; chỉ dùng dữ liệu huấn luyện để fit mô hình và chọn dữ liệu nền.
2. **Đo chất lượng dự đoán:** báo cáo metric phù hợp trên validation/test. Với hồi quy có thể xem MAE, RMSE; với phân loại có thể xem precision, recall, F1, ROC-AUC, PR-AUC, log loss hoặc calibration tùy mục tiêu.
3. **Giải thích các trường hợp đại diện:** chọn cả dự đoán đúng, dự đoán sai, trường hợp gần ngưỡng quyết định và các ngoại lệ có tác động lớn.
4. **So sánh nhóm:** xem phân bố SHAP theo phân khúc, thời gian hoặc nhóm có ý nghĩa nghiệp vụ; kiểm tra liệu một nhóm có bị mô hình dựa quá mức vào một đặc trưng hay không.
5. **Đối chiếu với sai số:** tìm xem các đặc trưng đóng góp lớn có liên quan đến dữ liệu lỗi, dữ liệu thiếu, nhãn không nhất quán, rò rỉ mục tiêu hoặc thay đổi phân phối hay không.
6. **Kiểm tra độ ổn định:** lặp lại trên các fold, seed hoặc mẫu nền hợp lý. Nếu giải thích thay đổi mạnh, ghi nhận sự bất ổn thay vì trình bày một thứ hạng duy nhất như kết luận chắc chắn.
7. **Xác minh với kiến thức miền:** kiểm tra tính hợp lý, khả năng sử dụng tại thời điểm dự đoán, rủi ro công bằng và các ràng buộc nghiệp vụ. Phản hồi chuyên gia có thể chỉ ra giả định hoặc dữ liệu mà mô hình đang khai thác.
8. **Theo dõi sau triển khai:** khi dữ liệu hoặc hành vi người dùng thay đổi, đánh giá lại hiệu năng và phân bố đóng góp. SHAP trên dữ liệu cũ không đảm bảo giải thích còn phù hợp cho mô hình hoặc quần thể mới.

Ví dụ, nếu mô hình dự đoán rủi ro rời bỏ và SHAP cho thấy “số lần liên hệ hỗ trợ” thường đẩy rủi ro lên, nhóm phân tích cần kiểm tra thêm: số lần liên hệ có tăng trước khi khách hàng rời bỏ không, dữ liệu có được ghi nhận trước thời điểm dự đoán không, có nhóm khách hàng nào liên hệ nhiều vì được chăm sóc chủ động không, và mô hình có duy trì hiệu năng trên giai đoạn mới không. Không nên tự động kết luận rằng giảm số lần liên hệ sẽ làm giảm rời bỏ.

## 9. Checklist trước khi công bố một lời giải thích SHAP

- [ ] Đã nêu mô hình, phiên bản dữ liệu và thời điểm tạo lời giải thích.
- [ ] Đã nêu rõ quan sát, lớp hoặc đầu ra đang được giải thích.
- [ ] Đã ghi đơn vị và thang đầu ra (giá trị hồi quy, xác suất, log-odds hoặc raw score).
- [ ] Đã mô tả tập nền và lý do chọn tập đó.
- [ ] Đã kiểm tra tổng giá trị nền và SHAP value có khớp với đầu ra tương ứng.
- [ ] Đã phân biệt đóng góp cục bộ với mức quan trọng toàn cục.
- [ ] Đã xem xét tương quan, đặc trưng biến đổi và cách xử lý giá trị bị ẩn.
- [ ] Đã kiểm tra các trường hợp dự đoán sai và độ ổn định của lời giải thích.
- [ ] Không diễn giải SHAP như bằng chứng nhân quả hoặc bằng chứng rằng mô hình khái quát hóa tốt.

## Kết luận

SHAP cung cấp một cách có nguyên tắc để phân bổ chênh lệch giữa dự đoán và giá trị nền cho các đặc trưng. Với một dự đoán, cần đọc đúng thang đầu ra, giá trị nền, dấu và độ lớn của từng đóng góp. Trên nhiều dự đoán, các biểu đồ tổng hợp giúp tìm đặc trưng quan trọng, mẫu hình và nhóm ngoại lệ. Giá trị của SHAP lớn nhất khi được kết hợp với đánh giá ngoài mẫu, phân tích sai số, hiểu biết miền và kiểm tra độ ổn định. Nó giải thích cách mô hình tạo ra dự đoán theo một quy ước tham chiếu; nó không chứng minh nguyên nhân ngoài đời thực và không thay thế việc kiểm tra mô hình có dự đoán tốt hay không.
