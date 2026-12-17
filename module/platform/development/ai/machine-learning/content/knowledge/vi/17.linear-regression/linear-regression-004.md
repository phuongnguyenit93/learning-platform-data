# Diễn giải hệ số sau mã hóa và chuẩn hóa đặc trưng

Một mô hình hồi quy tuyến tính dự đoán giá nhà từ diện tích, số phòng ngủ, quận và loại nhà. Sau khi huấn luyện, mô hình trả về một dãy hệ số. Hệ số diện tích là 0,8; hệ số quận A là 12; hệ số quận B là -5. Nếu diện tích được đo bằng mét vuông, quận được mã hóa one-hot và các cột số đã được chuẩn hóa, **những con số này có ý nghĩa gì?** Có thể nói diện tích tăng một mét vuông làm giá nhà tăng 0,8 triệu đồng không? Hệ số quận A có phải là mức giá cao hơn quận tham chiếu 12 triệu đồng không?

Muốn trả lời đúng, phải biết **cách mã hóa và biến đổi từng đặc trưng trước khi đọc hệ số**. Hệ số hồi quy luôn gắn với đơn vị và cách biểu diễn của biến trong mô hình. Mã hóa danh mục tạo ra các cột chỉ báo; chuẩn hóa thay đổi đơn vị; biến đổi mục tiêu cũng thay đổi thang đo của hệ số. Cùng một mô hình dự đoán có thể được biểu diễn bằng các bộ hệ số khác nhau.

Bài học thuộc chương **Hồi quy tuyến tính** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Việc diễn giải hệ số giúp kiểm tra mô hình, trao đổi kết quả với người dùng nghiệp vụ và phát hiện lỗi trong mã hóa hoặc tiền xử lý.

Sau bài học, bạn có thể:

- Diễn giải hệ số hồi quy trên đơn vị gốc và trong điều kiện giữ các biến khác không đổi.
- Đọc đúng hệ số của biến nhị phân, one-hot encoding và biến thứ bậc.
- Chuyển hệ số từ thang chuẩn hóa về thang đo ban đầu.
- Hiểu hệ số khi chuẩn hóa cả X và y, cũng như khi dùng Min-Max hoặc Robust scaling.
- Diễn giải intercept theo điểm gốc và nhóm tham chiếu.
- Hiểu ảnh hưởng của tương tác, đa cộng tuyến và regularization đến hệ số.
- Dùng pipeline scikit-learn để trích xuất hệ số, tên đặc trưng và chuyển đổi về đơn vị dễ hiểu.
- Tránh kết luận nhân quả chỉ từ hệ số hồi quy.

## 1. Hệ số hồi quy có ý nghĩa gì?

Với một biến đầu vào, mô hình tuyến tính đơn:

$$
\hat y=\beta_0+\beta_1x.
$$

- \(\beta_0\) là **intercept** (hệ số chặn): giá trị dự đoán khi \(x=0\).
- \(\beta_1\) là **slope** (hệ số góc): khi \(x\) tăng một đơn vị, dự đoán \(\hat y\) thay đổi \(\beta_1\) đơn vị.

Với nhiều đặc trưng:

$$
\hat y=\beta_0+\beta_1x_1+\beta_2x_2+\cdots+\beta_px_p.
$$

Trong mô hình cộng không có tương tác, \(\beta_j\) là mức thay đổi của giá trị dự đoán khi \(x_j\) tăng một đơn vị và **giữ các đặc trưng còn lại không đổi**. Cách diễn giải này thường gọi là *ceteris paribus*.

Ví dụ, mô hình dự đoán giá nhà theo triệu đồng:

$$
\widehat{price}=500+8\cdot area+30\cdot bedrooms.
$$

Nếu `area` đo bằng mét vuông, `bedrooms` là số phòng ngủ, thì diện tích tăng 1 m² gắn với dự đoán giá cao hơn 8 triệu đồng, **giữ số phòng ngủ không đổi**; số phòng ngủ tăng 1 gắn với dự đoán giá cao hơn 30 triệu đồng, **giữ diện tích không đổi**. Intercept 500 là dự đoán khi diện tích và số phòng ngủ đều bằng 0; điểm này có thể không có ý nghĩa thực tế trong dữ liệu nhà ở.

### 1.1. Đơn vị của hệ số

Đơn vị hệ số là:

$$
\operatorname{unit}(\beta_j)
=\frac{\operatorname{unit}(y)}{\operatorname{unit}(x_j)}.
$$

Nếu y là doanh thu tính bằng triệu đồng và x là số lượt mua, hệ số có đơn vị triệu đồng/lượt mua. Nếu y là thời gian tính bằng phút và x là khoảng cách tính bằng km, hệ số có đơn vị phút/km.

Đổi đơn vị đo x làm đổi trị số hệ số nhưng không nhất thiết làm thay đổi dự đoán. Ví dụ, diện tích từ m² sang 100 m² khiến hệ số đổi theo hệ số 100. Vì vậy, **không thể đọc hệ số nếu chưa biết đơn vị và phép biến đổi của cột**.

### 1.2. Hệ số là liên hệ có điều kiện, không tự động là tác động nhân quả

Hệ số tuyến tính cho biết mối liên hệ giữa một đặc trưng và dự đoán khi giữ các đặc trưng khác trong mô hình cố định. Nó không tự chứng minh rằng can thiệp làm thay đổi kết quả.

Ví dụ, hệ số số giờ học dương trong mô hình điểm thi không chứng minh việc tăng giờ học một cách ngẫu nhiên sẽ làm điểm tăng đúng bằng hệ số. Năng lực nền, chất lượng học tập, điều kiện gia đình hoặc cách chọn mẫu có thể ảnh hưởng cả giờ học lẫn điểm thi.

Muốn diễn giải nhân quả cần thiết kế nghiên cứu và giả định nhận dạng phù hợp, chẳng hạn thử nghiệm ngẫu nhiên hoặc phương pháp nhân quả được biện minh. Hồi quy dự báo thông thường chỉ cung cấp **mối liên hệ có điều kiện trong dữ liệu và mô hình đã xây dựng**.

## 2. Biến phân loại: mã hóa trước khi diễn giải

Mô hình hồi quy cần đầu vào số. Với một đặc trưng phân loại như khu vực, loại hợp đồng hoặc phương thức thanh toán, ta phải chuyển các mức thành biểu diễn số.

### 2.1. Biến nhị phân 0/1

Giả sử biến `has_membership` có 0 = không có thành viên và 1 = có thành viên. Mô hình:

$$
\hat y=\beta_0+\beta_1\cdot has\_membership.
$$

Khi không có thành viên, \(\hat y_0=\beta_0\). Khi có thành viên, \(\hat y_1=\beta_0+\beta_1\). Do đó:

$$
\beta_1=\hat y_1-\hat y_0.
$$

Hệ số là **chênh lệch dự đoán giữa nhóm mã 1 và nhóm mã 0**, giữ các đặc trưng khác không đổi. Nếu đảo cách mã hóa 0/1, dấu hệ số đổi và nhóm tham chiếu đổi, trong khi dự đoán tương ứng vẫn giữ nếu mô hình được biểu diễn lại đúng.

### 2.2. One-hot encoding cho biến danh mục

Giả sử `region` có ba mức: Bắc, Trung, Nam. Ta chọn **Bắc làm nhóm tham chiếu**, rồi tạo hai cột:

| region | region_Trung | region_Nam |
| --- | ---: | ---: |
| Bắc | 0 | 0 |
| Trung | 1 | 0 |
| Nam | 0 | 1 |

Mô hình:

$$
\hat y=\beta_0+\beta_1D_{\text{Trung}}+
\beta_2D_{\text{Nam}}+\gamma x.
$$

Trong đó x là một đặc trưng khác như diện tích.

- \(\beta_0\) là dự đoán cho vùng Bắc khi \(x=0\).
- \(\beta_1\) là chênh lệch dự đoán giữa Trung và Bắc, khi giữ các biến khác cố định.
- \(\beta_2\) là chênh lệch dự đoán giữa Nam và Bắc, khi giữ các biến khác cố định.

Nếu \(\beta_1=25\) và y đo bằng triệu đồng, mô hình dự đoán vùng Trung cao hơn vùng Bắc 25 triệu đồng ở cùng các giá trị đặc trưng còn lại. Đây là **chênh lệch so với nhóm tham chiếu**, không phải “mỗi đơn vị vùng Trung làm giá tăng 25 triệu”.

### 2.3. Vì sao thường bỏ một cột one-hot?

Nếu có K nhóm, tạo K cột chỉ báo và đồng thời có intercept thì:

$$
D_1+D_2+\cdots+D_K=1.
$$

Một cột là tổ hợp tuyến tính chính xác của các cột còn lại và intercept. Đây là **dummy variable trap** (đa cộng tuyến hoàn hảo), khiến ma trận thiết kế không có hạng đầy đủ và hệ số không xác định duy nhất theo OLS.

Một cách phổ biến là dùng K−1 cột và lấy một mức làm nhóm tham chiếu. Với scikit-learn, có thể dùng:

```python
OneHotEncoder(drop="first", handle_unknown="ignore")
```

Nếu bỏ một cột, hệ số của các cột còn lại biểu diễn chênh lệch so với mức bị bỏ. Mức tham chiếu phải được ghi rõ trong báo cáo.

Một lựa chọn khác là giữ đủ K cột nhưng bỏ intercept (`fit_intercept=False`) trong một số thiết kế. Khi đó cách diễn giải hệ số và ràng buộc mô hình khác đi; không nên vừa giữ đủ dummy vừa có intercept mà không xử lý đồng tuyến.

### 2.4. Đổi nhóm tham chiếu có đổi mô hình không?

Với OLS không regularization và mã hóa đầy đủ hạng, đổi nhóm tham chiếu thường **đổi cách biểu diễn hệ số**, nhưng không đổi giá trị dự đoán. Ví dụ lấy Nam thay cho Bắc làm mốc sẽ làm các hệ số thể hiện chênh lệch so với Nam.

Vì vậy:

- Hệ số của một nhóm không có ý nghĩa độc lập với nhóm tham chiếu.
- Có thể kiểm tra chênh lệch giữa hai nhóm bất kỳ bằng hiệu các hệ số hoặc dùng contrast phù hợp.
- Khi so sánh hai báo cáo, phải xem nhóm tham chiếu và cách mã hóa có giống nhau không.

Với Ridge/Lasso, lựa chọn mã hóa và nhóm tham chiếu còn có thể ảnh hưởng đến nghiệm vì penalty áp dụng lên hệ số. Do đó, với mô hình regularized, thay nhóm tham chiếu có thể làm thay đổi cả nghiệm ước lượng và dự đoán, đặc biệt khi dùng cách mã hóa bất đối xứng.

## 3. Biến thứ bậc: mã số có hàm ý khoảng cách

Giả sử mức hài lòng gồm thấp, trung bình và cao. Nếu mã hóa thành 1, 2, 3 và đưa vào hồi quy:

$$
\hat y=\beta_0+\beta_1\cdot satisfaction.
$$

Mô hình giả định chênh lệch từ thấp lên trung bình có cùng mức tác động với chênh lệch từ trung bình lên cao. Đây là giả định **khoảng cách bằng nhau giữa các mức**.

Nếu thang đo chỉ bảo đảm thứ tự mà không bảo đảm khoảng cách, có thể dùng one-hot encoding hoặc một mô hình/contrast thứ bậc thích hợp. Cần chọn theo ý nghĩa thang đo:

| Cách mã hóa | Giả định | Cách đọc hệ số |
| --- | --- | --- |
| Mã thứ bậc 1, 2, 3 | Mỗi bước tăng một mức có cùng ý nghĩa tuyến tính | Tăng một mức làm dự đoán đổi β |
| One-hot K−1 cột | Không ép các khoảng cách giữa mức bằng nhau | Mỗi mức khác biệt so với mức tham chiếu |
| Contrast có cấu trúc | Theo giả thuyết thứ bậc cụ thể | Diễn giải theo contrast đã định nghĩa |

Không nên dùng mã 1, 2, 3 cho danh mục không thứ bậc như Bắc/Trung/Nam, vì mô hình sẽ ngầm giả định thứ tự và khoảng cách không có cơ sở.

## 4. Chuẩn hóa đặc trưng số bằng StandardScaler

Khi các đặc trưng có đơn vị rất khác nhau, ví dụ tuổi tính bằng năm, thu nhập tính bằng triệu đồng và số lượt truy cập tính bằng hàng nghìn, ta thường chuẩn hóa để đưa chúng về thang đo dễ so sánh và giúp thuật toán tối ưu ổn định hơn.

### 4.1. Công thức chuẩn hóa Z-score

Với đặc trưng x_j:

$$
z_j=\frac{x_j-\mu_j}{s_j},
$$

trong đó μ_j là trung bình và s_j là độ lệch chuẩn được ước lượng trên tập train. Sau biến đổi, đặc trưng có trung bình gần 0 và độ lệch chuẩn gần 1 trên tập dữ liệu dùng để fit (tùy quy ước ddof).

Giả sử mô hình được fit trên các biến chuẩn hóa:

$$
\hat y=\alpha_0+\alpha_1z_1+\cdots+\alpha_pz_p.
$$

Thay \(z_j=(x_j-\mu_j)/s_j\):

$$
\hat y=\alpha_0+
\sum_{j=1}^{p}\alpha_j\frac{x_j-\mu_j}{s_j}.
$$

Khai triển:

$$
\hat y=
\left(\alpha_0-\sum_{j=1}^{p}
\frac{\alpha_j\mu_j}{s_j}\right)
+\sum_{j=1}^{p}\frac{\alpha_j}{s_j}x_j.
$$

Do đó hệ số trên thang gốc:

$$
\boxed{\beta_j=\frac{\alpha_j}{s_j}}
$$

và intercept trên thang gốc:

$$
\boxed{\beta_0=\alpha_0-
\sum_{j=1}^{p}\frac{\alpha_j\mu_j}{s_j}}.
$$

Đây là công thức quan trọng: **chia hệ số đã chuẩn hóa cho độ lệch chuẩn của đặc trưng** để lấy hệ số theo đơn vị gốc, và phải điều chỉnh intercept vì đã trừ trung bình ở từng cột.

### 4.2. Ví dụ số

Giả sử chỉ có một đặc trưng `income`:

- Trung bình train: μ = 50 triệu đồng.
- Độ lệch chuẩn train: s = 10 triệu đồng.
- Mô hình trên z-score: \(\hat y=100+20z\), trong đó y đo bằng điểm.

Ta có:

$$
z=\frac{income-50}{10}.
$$

Thay vào:

$$
\hat y=100+20\frac{income-50}{10}
=100+2(income-50)
=2\,income.
$$

Vậy mô hình trên thang gốc là \(\hat y=2\,income\). Hệ số 2 có đơn vị **điểm trên mỗi triệu đồng**. Một triệu đồng tăng thêm gắn với dự đoán tăng 2 điểm trong mô hình.

### 4.3. So sánh hệ số chuẩn hóa

Nếu cả các đặc trưng số đều được chuẩn hóa Z-score và y vẫn ở đơn vị gốc, α_j biểu diễn mức thay đổi dự đoán y khi đặc trưng j tăng **một độ lệch chuẩn**, giữ các biến chuẩn hóa khác không đổi.

Đây là cách so sánh quy mô thay đổi dự đoán theo một đơn vị biến thiên điển hình, nhưng không phải thước đo tầm quan trọng tuyệt đối:

- Một đặc trưng có độ lệch chuẩn nhỏ hoặc bị giới hạn bởi cách lấy mẫu có thể có hệ số chuẩn hóa lớn.
- Đặc trưng tương quan cao có thể chia sẻ hoặc chuyển hệ số cho nhau.
- Hệ số không phản ánh chi phí thu thập, độ ổn định hoặc khả năng can thiệp.
- Với biến nhị phân hoặc one-hot, một độ lệch chuẩn không tương ứng với một lần chuyển từ 0 sang 1.

### 4.4. Scaling và kiểm định hệ số OLS

Với phép đổi thang tuyến tính khả nghịch và cùng một mô hình OLS, hệ số và sai số chuẩn của nó cùng đổi theo một hệ số đơn vị. Vì vậy, kiểm định t cho cùng một giả thuyết về độ dốc thường giữ nguyên khi chỉ đổi đơn vị của đặc trưng; trị số hệ số và sai số chuẩn thay đổi nhưng tỷ số giữa chúng không đổi. Điều này không có nghĩa hệ số trên thang chuẩn hóa và thang gốc có cùng đơn vị.

Khi đổi nhóm tham chiếu cho biến danh mục, từng hệ số đang kiểm tra **một contrast khác**. Vì vậy p-value của một dummy riêng có thể thay đổi; nếu muốn kiểm tra toàn bộ biến danh mục, cần dùng kiểm định chung cho tất cả hệ số của biến đó thay vì chỉ nhìn một hệ số.

## 5. Min-Max scaling và Robust scaling

Không phải mọi phép scaling đều dùng trung bình và độ lệch chuẩn. Công thức đổi hệ số phải khớp với phép biến đổi thực tế.

### 5.1. Min-Max scaling

Đưa x về khoảng [0,1]:

$$
x'=\frac{x-x_{\min}}{x_{\max}-x_{\min}}.
$$

Nếu mô hình:

$$
\hat y=\alpha_0+\alpha_1x',
$$

thì:

$$
\hat y=\alpha_0+
\alpha_1\frac{x-x_{\min}}{x_{\max}-x_{\min}}.
$$

Suy ra:

$$
\boxed{\beta_1=\frac{\alpha_1}{x_{\max}-x_{\min}}}
$$

và:

$$
\boxed{\beta_0=\alpha_0-
\frac{\alpha_1x_{\min}}{x_{\max}-x_{\min}}}.
$$

Nếu MinMaxScaler dùng khoảng [a,b] thay vì [0,1], công thức tổng quát là:

$$
x'=a+\frac{x-x_{\min}}{x_{\max}-x_{\min}}(b-a).
$$

Với dữ liệu mới nằm ngoài min/max của train, giá trị transform có thể nhỏ hơn 0 hoặc lớn hơn 1 nếu không bật clipping. Đó không nhất thiết là lỗi; cần hiểu scaler dùng min/max của train.

Nếu dùng feature range [a,b], hệ số trên đơn vị gốc là:

$$
\beta_1=\alpha_1\frac{b-a}{x_{\max}-x_{\min}},
\qquad
\beta_0=\alpha_0+\alpha_1\left(
a-\frac{x_{\min}(b-a)}{x_{\max}-x_{\min}}
\right).
$$

Nếu đặc trưng không đổi (min = max), công thức chia cho khoảng biến thiên bằng 0 không áp dụng. Một cột hằng không cung cấp thông tin phân biệt trong mẫu train; cần xem xét loại cột hoặc xử lý riêng thay vì diễn giải hệ số của nó.

### 5.2. Robust scaling

RobustScaler thường dùng median và khoảng tứ phân vị:

$$
x'=\frac{x-\operatorname{median}(x)}{IQR(x)}.
$$

Nếu mô hình có hệ số α trên x':

$$
\boxed{\beta=\frac{\alpha}{IQR(x)}},
\qquad
\boxed{\beta_0=\alpha_0-
\frac{\alpha\operatorname{median}(x)}{IQR(x)}}.
$$

Robust scaling có thể ít nhạy hơn StandardScaler trước một số ngoại lệ, nhưng **không loại bỏ ngoại lệ**. Median và IQR vẫn phải fit trên train rồi áp dụng cho dữ liệu khác.

Nếu IQR bằng 0, phép chia theo IQR không xác định theo công thức trên; điều đó thường xảy ra với biến hằng hoặc biến có ít giá trị khác nhau. Hãy kiểm tra cột trước khi diễn giải hệ số.

### 5.3. Công thức affine tổng quát

Nhiều scaler có thể viết dưới dạng:

$$
z_j=\frac{x_j-c_j}{s_j},\qquad s_j>0.
$$

Nếu mô hình fit trên z:

$$
\hat y=\alpha_0+\sum_j\alpha_jz_j,
$$

thì hệ số trên thang gốc:

$$
\boxed{\beta_j=\frac{\alpha_j}{s_j}},
\qquad
\boxed{\beta_0=\alpha_0-\sum_j\frac{\alpha_jc_j}{s_j}}.
$$

Với Min-Max [0,1], c_j là min train và s_j là max trừ min. Với StandardScaler, c_j là mean và s_j là standard deviation. Với RobustScaler, c_j là median và s_j là IQR theo cách triển khai.

## 6. Khi chuẩn hóa cả đặc trưng X và mục tiêu y

Đôi khi người học chuẩn hóa cả đầu vào và mục tiêu, nhất là khi mô hình tối ưu nhạy với thang đo hoặc mục tiêu có đơn vị lớn.

Đặt:

$$
z_j=\frac{x_j-\mu_j}{s_j},
\qquad
z_y=\frac{y-\mu_y}{s_y}.
$$

Mô hình được fit:

$$
\widehat{z_y}=\alpha_0+\sum_j\alpha_jz_j.
$$

Đổi lại thang y:

$$
\hat y=\mu_y+s_y\left(
\alpha_0+\sum_j\alpha_j\frac{x_j-\mu_j}{s_j}
\right).
$$

Suy ra hệ số trên đơn vị gốc:

$$
\boxed{\beta_j=\frac{s_y\alpha_j}{s_j}}
$$

và:

$$
\boxed{\beta_0=\mu_y+s_y\alpha_0-
\sum_j\frac{s_y\alpha_j\mu_j}{s_j}}.
$$

Không được chỉ chia hệ số cho độ lệch chuẩn X nếu y cũng đã được chuẩn hóa; phải nhân thêm độ lệch chuẩn của y. Intercept cũng cần cộng lại trung bình của y.

### 6.1. Ví dụ ngắn

Giả sử:

- y là giá nhà tính bằng triệu đồng, μ_y = 2.000 và s_y = 500.
- x là diện tích m², μ_x = 100 và s_x = 20.
- Mô hình chuẩn hóa là \(\widehat{z_y}=0,1+0,8z_x\).

Hệ số gốc:

$$
\beta_1=\frac{500\times0,8}{20}=20.
$$

Intercept:

$$
\beta_0=2000+500(0,1)-20(100)=50.
$$

Vậy:

$$
\hat y=50+20\cdot area.
$$

Theo các con số giả định, diện tích tăng 1 m² gắn với giá dự đoán tăng 20 triệu đồng. Đây chỉ là minh họa phép đổi thang; dữ liệu nhà thật có thể có hệ số và quan hệ khác.

## 7. Intercept sau chuẩn hóa và mã hóa

Intercept thường bị diễn giải sai vì người đọc quên rằng các cột đã được dịch chuyển hoặc mã hóa.

### 7.1. Sau StandardScaler

Khi các biến số được chuẩn hóa bằng cách trừ mean, z_j = (x_j − μ_j)/s_j, thì z_j = 0 tương ứng x_j = μ_j. Nếu các biến danh mục được one-hot với một nhóm tham chiếu, intercept là dự đoán khi:

- Các biến số ở **giá trị trung bình train**.
- Các biến danh mục ở **nhóm tham chiếu**.
- Các biến chỉ báo khác bằng 0.

Vì vậy intercept có thể có ý nghĩa hơn so với khi dùng biến số thô, nhưng vẫn phải xét liệu tổ hợp trung bình đó có đại diện cho một quan sát thực tế không.

### 7.2. Sau Min-Max

Với scaler [0,1], giá trị 0 tương ứng min train và 1 tương ứng max train. Intercept là dự đoán tại min của tất cả biến được scale (cùng nhóm tham chiếu danh mục nếu có). Tổ hợp này có thể nằm ngoài vùng dữ liệu thực tế nếu min của các cột không xuất hiện cùng một bản ghi.

### 7.3. Không có intercept

Nếu dùng `fit_intercept=False`, mô hình bị ép đi qua gốc trong không gian đặc trưng đã biến đổi. Sau khi đổi về thang gốc, phép biểu diễn có thể xuất hiện một intercept tương đương do các biến đã được trừ tâm, nhưng nó không phải intercept được ước lượng tự do. Chỉ bỏ intercept khi có lý do mô hình hoặc thiết kế rõ ràng.

## 8. Hệ số của one-hot sau khi scaling

Thông thường, pipeline chuẩn hóa cột số và one-hot encode cột danh mục. Các cột one-hot thường được giữ ở dạng 0/1 để hệ số có cách đọc trực tiếp.

Nếu một cột dummy D được chuẩn hóa:

$$
z_D=\frac{D-\mu_D}{s_D},
$$

thì hệ số α_D trên z_D đổi về chênh lệch 0→1 là:

$$
\beta_D=\frac{\alpha_D}{s_D}.
$$

Với biến nhị phân có tỷ lệ 1 là p, độ lệch chuẩn (theo quy ước tổng thể) là \(\sqrt{p(1-p)}\). Vì vậy một hệ số trên một độ lệch chuẩn của dummy không phải chênh lệch trực tiếp giữa nhóm 1 và nhóm 0. Khi cần diễn giải nhóm, hãy đổi về thang 0/1 hoặc tính chênh lệch dự đoán giữa hai trường hợp.

Trong mô hình regularized, scaling dummy cũng làm thay đổi mức phạt tương đối cho hệ số. Do đó cần chọn chiến lược scaling có chủ đích, không chuẩn hóa mọi cột một cách máy móc.

## 9. Tương tác và biến đổi phi tuyến

Khi mô hình có tương tác, hệ số của một biến không còn là mức thay đổi cố định ở mọi giá trị của biến kia.

### 9.1. Tương tác giữa hai biến

Mô hình:

$$
\hat y=\beta_0+\beta_1x_1+\beta_2x_2+
\beta_3x_1x_2.
$$

Tác động biên theo x1:

$$
\frac{\partial\hat y}{\partial x_1}
=\beta_1+\beta_3x_2.
$$

Vì vậy β_1 là độ dốc theo x1 khi x2 = 0, không phải độ dốc chung cho mọi trường hợp. Nếu x2 được chuẩn hóa, 0 thường tương ứng mean train; điều đó làm điểm tham chiếu dễ hiểu hơn.

### 9.2. Tương tác giữa biến số và biến phân loại

Giả sử có nhóm tham chiếu A và nhóm B, với dummy D_B:

$$
\hat y=\beta_0+\beta_1x+\beta_2D_B+
\beta_3(xD_B).
$$

- Nhóm A: intercept β_0, độ dốc theo x là β_1.
- Nhóm B: intercept β_0 + β_2, độ dốc theo x là β_1 + β_3.
- β_2 là chênh lệch giữa B và A tại x = 0.
- β_3 là chênh lệch độ dốc giữa B và A.

Nếu x đã được center hoặc standardize, x = 0 tương ứng điểm trung tâm theo scaler, nên hệ số nhóm có thể được đọc tại mức x trung bình thay vì tại 0 gốc.

### 9.3. Polynomial features

Với mô hình:

$$
\hat y=\beta_0+\beta_1x+\beta_2x^2,
$$

β_1 không phải tác động biên cố định. Đạo hàm:

$$
\frac{d\hat y}{dx}=\beta_1+2\beta_2x.
$$

Phải diễn giải độ dốc tại giá trị x cụ thể hoặc mô tả toàn bộ đường cong. Nếu x được chuẩn hóa trước khi tạo bình phương, các hệ số lại thuộc thang z; thứ tự biến đổi (scale rồi square hay square rồi scale) cũng tạo ra cách tham số hóa khác nhau.

## 10. Regularization và việc so sánh hệ số

Ridge, Lasso và Elastic Net thêm penalty vào hàm mất mát để kiểm soát độ lớn hệ số hoặc khuyến khích nghiệm thưa.

- **Ridge (L2):** phạt tổng bình phương hệ số.
- **Lasso (L1):** phạt tổng trị tuyệt đối và có thể đưa một số hệ số về 0.
- **Elastic Net:** kết hợp L1 và L2.

### 10.1. Vì sao scaling quan trọng?

Nếu một đặc trưng đo bằng đồng có giá trị hàng triệu và một đặc trưng khác đo bằng tỷ lệ 0–1, penalty trên hệ số thô sẽ tác động khác nhau theo đơn vị đo. Scaling giúp penalty áp dụng công bằng hơn trên các thang đặc trưng số.

Với OLS không regularization, thay đổi thang đo tuyến tính của X chủ yếu đổi hệ số theo công thức nhưng không đổi dự đoán nếu mô hình đủ hạng. Với Ridge/Lasso, vì penalty phụ thuộc trị số hệ số, scaling **có thể thay đổi nghiệm và dự đoán**. Do đó phải fit scaler bên trong pipeline.

### 10.2. Hệ số lớn không đồng nghĩa đặc trưng quan trọng hơn

So sánh trị tuyệt đối hệ số chỉ có ý nghĩa hạn chế:

- Hệ số phụ thuộc đơn vị và scaler.
- Tương quan cao giữa các đặc trưng làm hệ số không ổn định.
- Lasso có thể chọn một trong nhiều biến tương quan và bỏ các biến còn lại.
- Hệ số nhỏ có thể thuộc đặc trưng biến thiên mạnh; hệ số lớn có thể thuộc đặc trưng hiếm.
- Hệ số không đo chi phí, độ ổn định, fairness hay giá trị kinh doanh.

Nếu muốn so sánh theo độ lớn, có thể xem hệ số chuẩn hóa trên cùng quy ước; nhưng vẫn phải kết hợp độ bất định, chất lượng đo lường, ý nghĩa nghiệp vụ và kiểm tra ngoài mẫu.

## 11. Đa cộng tuyến và độ ổn định của hệ số

Khi các đặc trưng tương quan mạnh, mô hình có thể dự đoán khá tốt nhưng khó tách riêng đóng góp của từng biến. Một thay đổi nhỏ trong mẫu có thể làm hệ số chuyển đáng kể giữa các biến.

Ví dụ diện tích sàn và số phòng ngủ thường tương quan dương. Nếu giữ cả hai:

- Hệ số diện tích là liên hệ của diện tích khi số phòng ngủ giữ cố định.
- Hệ số số phòng ngủ là liên hệ của số phòng khi diện tích giữ cố định.
- Điều kiện “diện tích giữ nguyên nhưng tăng số phòng” có thể là thay đổi thiết kế khó xảy ra trong dữ liệu thực.

Vì vậy hệ số có thể khó diễn giải theo các thay đổi độc lập thực tế. Có thể xem ma trận tương quan, VIF, condition number, khoảng tin cậy và độ ổn định qua các mẫu. VIF cao là tín hiệu chẩn đoán, không phải quy tắc tự động xóa biến.

## 12. Thực hành với scikit-learn: mã hóa, scale và đọc hệ số

Giả sử dữ liệu dự đoán giá nhà, gồm:

- `area_m2`, `age_years`: đặc trưng số.
- `region`: danh mục gồm Bắc, Trung, Nam.
- `property_type`: danh mục gồm căn hộ và nhà riêng.
- `price_million`: mục tiêu tính bằng triệu đồng.

Dữ liệu phải được làm rõ đơn vị, kiểm tra thiếu và chia train/test theo thiết kế phù hợp trước khi fit. Đoạn mã sau minh họa một pipeline OLS có imputation số, StandardScaler cho số và OneHotEncoder bỏ nhóm tham chiếu cho danh mục.

### 12.1. Xây dựng pipeline

```python
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = ["area_m2", "age_years"]
categorical_features = ["region", "property_type"]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(
        categories=[
            ["Bắc", "Trung", "Nam"],
            ["Căn hộ", "Nhà riêng"],
        ],
        drop="first",
        handle_unknown="ignore",
    )),
])

preprocessor = ColumnTransformer([
    ("num", numeric_pipeline, numeric_features),
    ("cat", categorical_pipeline, categorical_features),
])

model = Pipeline([
    ("preprocess", preprocessor),
    ("regression", LinearRegression()),
])

model.fit(X_train, y_train)
```

Trong cấu hình này:

- Các cột số được điền median và chuẩn hóa bằng thống kê của train.
- Các cột danh mục được điền mode rồi one-hot.
- Thứ tự category được khai báo rõ. Với `drop="first"`, Bắc là nhóm tham chiếu cho region và Căn hộ là nhóm tham chiếu cho property_type.
- Các mức chưa thấy trong train được xử lý theo `handle_unknown="ignore"`; vector one-hot của nhóm chưa biết sẽ toàn 0 ở nhóm đó. Trong mô hình này, điều đó làm mức chưa biết có biểu diễn giống nhóm tham chiếu, nên cần giám sát category mới hoặc định nghĩa chính sách xử lý rõ ràng.

Thứ tự category và nhóm tham chiếu nên được cố định bằng schema nếu cần tính nhất quán giữa các lần huấn luyện. Không nên để thứ tự thay đổi âm thầm giữa các phiên bản dữ liệu.

Nếu một mức được khai báo trong schema nhưng không xuất hiện trong train, hệ số của dummy tương ứng không thể được học từ dữ liệu đó. Không diễn giải hệ số bằng 0 như bằng chứng mức này không có khác biệt; mô hình đơn giản là chưa có quan sát để ước lượng. Cần theo dõi mức mới và thu thập đủ dữ liệu hoặc áp dụng quy tắc nghiệp vụ riêng.

### 12.2. Xem tên cột sau tiền xử lý

```python
preprocess = model.named_steps["preprocess"]
regression = model.named_steps["regression"]

feature_names = preprocess.get_feature_names_out()
coef_scaled = pd.Series(
    regression.coef_,
    index=feature_names,
    name="coefficient",
)

print("Intercept in transformed space:", regression.intercept_)
print(coef_scaled.sort_values(key=np.abs, ascending=False))
```

Tên như `num__area_m2` cho biết cột số đã chuẩn hóa; tên như `cat__region_Trung` là dummy so với nhóm tham chiếu. Hệ số số đang ở thang một độ lệch chuẩn của đặc trưng, còn hệ số dummy vẫn là chênh lệch 0→1 vì cột one-hot không được scale.

### 12.3. Đổi hệ số số về đơn vị gốc

Vì numeric pipeline dùng StandardScaler, có thể đổi hệ số số và intercept:

```python
scaler = preprocess.named_transformers_["num"].named_steps["scaler"]

coef_original = coef_scaled.copy()
numeric_indices = {
    name: index for index, name in enumerate(numeric_features)
}

for name in numeric_features:
    transformed_name = f"num__{name}"
    index = numeric_indices[name]
    coef_original[transformed_name] = (
        coef_scaled[transformed_name] / scaler.scale_[index]
    )

intercept_original = regression.intercept_ - sum(
    coef_scaled[f"num__{name}"] * scaler.mean_[index] / scaler.scale_[index]
    for name, index in numeric_indices.items()
)

print("Intercept with numeric features in original units:",
      intercept_original)
print(coef_original.sort_values(key=np.abs, ascending=False))
```

Ở đây:

- Hệ số `num__area_m2` đã đổi về **triệu đồng trên mỗi m²**.
- Hệ số `num__age_years` đã đổi về **triệu đồng trên mỗi năm tuổi nhà**.
- Hệ số one-hot không đổi vì chúng không được chuẩn hóa.
- Intercept đã điều chỉnh để các đặc trưng số trở lại điểm gốc; các biến danh mục vẫn ở mã dummy và nhóm tham chiếu.

Lưu ý: nếu numeric pipeline có thêm biến đổi phi tuyến như log, polynomial hoặc clipping, công thức affine đơn giản này không đủ để đưa hệ số về một hệ số tuyến tính trên đơn vị gốc. Cần diễn giải theo hàm biến đổi và tính dự đoán/đạo hàm trên những giá trị cụ thể.

### 12.4. Kiểm tra lại dự đoán trong không gian đã biến đổi

```python
X_valid_transformed = preprocess.transform(X_valid)
pred_pipeline = model.predict(X_valid)
pred_from_scaled = (
    regression.intercept_
    + X_valid_transformed @ regression.coef_
)

assert np.allclose(pred_pipeline, pred_from_scaled)
```

Đoạn kiểm tra này xác nhận phép nhân hệ số trên **không gian đã biến đổi** khớp với pipeline. Nếu muốn tự tính bằng hệ số trên đơn vị số gốc, phải lấy các cột numeric gốc và các dummy tương ứng, dùng `intercept_original` cùng `coef_original`; không được nhân hệ số gốc với ma trận đã chuẩn hóa.

## 13. Báo cáo hệ số sao cho người đọc hiểu đúng

Một bảng hệ số nên có ít nhất:

| Trường | Nội dung |
| --- | --- |
| Tên đặc trưng | Tên nghiệp vụ và tên sau encoding |
| Loại biến | Số, nhị phân, danh mục, thứ bậc, tương tác |
| Đơn vị gốc | m², năm, triệu đồng, lượt/tháng |
| Biến đổi | StandardScaler, Min-Max, RobustScaler, one-hot... |
| Hệ số mô hình | Hệ số trên thang đã fit |
| Hệ số quy đổi | Hệ số trên thang gốc nếu có thể quy đổi |
| Nhóm tham chiếu | Mức bị bỏ với one-hot |
| Điều kiện diễn giải | Giữ biến nào cố định; giá trị nào là điểm tham chiếu |
| Độ bất định | Sai số chuẩn/khoảng tin cậy nếu phương pháp cung cấp |
| Phiên bản dữ liệu | Thời điểm, phạm vi và pipeline dùng để fit |

Ví dụ câu diễn giải tốt:

> Giữ diện tích, tuổi nhà và loại bất động sản cố định, mô hình dự đoán nhà ở khu vực Trung có giá cao hơn khu vực Bắc 25 triệu đồng. Bắc là nhóm tham chiếu trong one-hot encoding. Đây là liên hệ có điều kiện của mô hình trên tập dữ liệu đã huấn luyện, không phải kết luận nhân quả.

Ví dụ diễn giải chưa đủ:

> Hệ số khu vực Trung là 25, vậy khu vực Trung làm giá tăng 25 triệu.

Câu thứ hai bỏ qua nhóm tham chiếu, điều kiện giữ các biến khác cố định và giới hạn nhân quả.

## 14. Những lỗi diễn giải thường gặp

| Lỗi | Vì sao sai | Cách diễn giải đúng |
| --- | --- | --- |
| Đọc hệ số sau StandardScaler như hệ số trên đơn vị gốc | Mỗi đơn vị là một độ lệch chuẩn | Chia cho scale và điều chỉnh intercept |
| Chỉ điều chỉnh hệ số mà quên intercept | Đã trừ tâm đặc trưng | Dùng công thức đổi đầy đủ |
| Đọc hệ số one-hot như mức tuyệt đối | Hệ số là chênh lệch so với baseline | Ghi rõ nhóm tham chiếu |
| Dùng mã 1/2/3 cho danh mục không thứ bậc | Áp đặt thứ tự/khoảng cách giả | One-hot hoặc contrast phù hợp |
| Giữ đủ K dummy và intercept trong OLS | Dummy trap, đồng tuyến hoàn hảo | Bỏ một mức hoặc dùng thiết kế không intercept phù hợp |
| So hệ số có đơn vị khác nhau | Trị số phụ thuộc đơn vị | Chuẩn hóa có quy ước hoặc quy đổi về đơn vị gốc |
| Xem hệ số lớn là quan trọng nhất | Bị ảnh hưởng bởi scaling, tương quan và độ biến thiên | Kết hợp hiệu ứng, bất định, ổn định và đánh giá ngoài mẫu |
| Diễn giải hệ số trong mô hình có tương tác như tác động cố định | Độ dốc phụ thuộc biến tương tác | Tính tác động biên tại giá trị cụ thể |
| Gọi hệ số là tác động nhân quả | Hồi quy dự báo không tự nhận dạng nhân quả | Nói là liên hệ có điều kiện |
| Bỏ qua nhóm tham chiếu thay đổi | Hệ số có thể đổi dấu/giá trị | Ghi rõ schema và baseline mỗi phiên bản |
| Quy đổi hệ số regularized rồi coi là OLS | Penalty làm nghiệm thay đổi | Nêu mô hình và quy trình scaling/regularization |

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Hệ số trên đơn vị gốc.** Mô hình dự đoán điểm số từ số giờ học, hệ số giờ học là 3,5. Diễn giải hệ số nếu các biến khác được giữ cố định. Hệ số có chứng minh học thêm 1 giờ sẽ gây tăng điểm đúng 3,5 không?

**Bài 2 — One-hot encoding.** Biến vùng có ba mức Bắc, Trung, Nam; Bắc là nhóm tham chiếu. Hệ số `region_Trung = 18`, `region_Nam = -7`, mục tiêu tính bằng triệu đồng. Diễn giải hai hệ số.

**Bài 3 — Chuẩn hóa X.** Một biến thu nhập có mean train 60 triệu đồng, standard deviation 15 triệu đồng. Mô hình fit trên z-score có hệ số 12 điểm. Hệ số trên đơn vị triệu đồng là bao nhiêu?

**Bài 4 — Intercept sau chuẩn hóa.** Mô hình một biến là \(\hat y=40+10z\) với \(z=(x-20)/5\). Viết lại theo x trên đơn vị gốc, nêu hệ số góc và intercept.

**Bài 5 — Chuẩn hóa cả X và y.** \(s_x=4\), \(s_y=100\), hệ số mô hình chuẩn hóa là \(\alpha=0,6\). Tính hệ số trên thang gốc.

**Bài 6 — Dummy đã chuẩn hóa.** Một dummy có tỷ lệ 1 là 0,25, độ lệch chuẩn tổng thể là \(\sqrt{0,25\times0,75}\). Hệ số trên dummy z-score là 8. Chênh lệch dự đoán giữa mã 1 và mã 0 là bao nhiêu?

**Bài 7 — Tương tác.** Mô hình \(\hat y=5+2x+3D+4xD\), với D=0 là nhóm A và D=1 là nhóm B. Tính intercept và độ dốc theo x của mỗi nhóm.

**Bài 8 — Chọn nhóm tham chiếu.** Một biến danh mục có bốn mức và mô hình OLS có intercept. Vì sao thường chỉ tạo ba dummy? Nếu đổi nhóm tham chiếu, dự đoán OLS có nhất thiết thay đổi không?

**Bài 9 — Diễn giải regularization.** Hai biến số có đơn vị khác nhau rất nhiều. Vì sao nên cân nhắc scale trước Ridge/Lasso? Nếu đổi nhóm tham chiếu one-hot trong mô hình Lasso, kết quả có thể thay đổi vì sao?

### Tự đối chiếu đáp án

1. Khi số giờ học tăng 1 giờ, dự đoán tăng **3,5 điểm**, giữ các biến khác cố định. Đây là liên hệ có điều kiện trong mô hình; không tự chứng minh quan hệ nhân quả.
2. So với Bắc, Trung có dự đoán cao hơn **18 triệu đồng**; Nam có dự đoán thấp hơn **7 triệu đồng**, giữ các biến khác cố định.
3. Hệ số gốc là \(12/15=0,8\) điểm trên mỗi triệu đồng.
4. \(\hat y=40+10(x-20)/5=40+2x-40=2x\). Hệ số góc là **2**, intercept là **0**.
5. Hệ số gốc là \(s_y\alpha/s_x=100\times0,6/4=15\) đơn vị y trên một đơn vị x.
6. Độ lệch chuẩn dummy là \(\sqrt{0,1875}\approx0,4330\). Chênh lệch 0→1 là \(8/0,4330\approx18,48\) đơn vị y.
7. Nhóm A (D=0): intercept **5**, slope **2**. Nhóm B (D=1): intercept **8**, slope **6**.
8. Bốn dummy cộng lại bằng 1, trùng tuyến tính với intercept; bỏ một mức để tránh dummy trap. Với OLS không regularization và thiết kế đầy đủ hạng, đổi baseline đổi cách biểu diễn hệ số nhưng không đổi dự đoán.
9. Scale giúp penalty không bị chi phối bởi đơn vị đo. Lasso phạt trị tuyệt đối hệ số và việc đổi baseline thay đổi biểu diễn/độ lớn các hệ số bị phạt; vì vậy nghiệm và dự đoán có thể đổi.

## Ghi nhớ

Hệ số hồi quy chỉ có thể được diễn giải đúng khi biết **đơn vị, mã hóa, scaler, nhóm tham chiếu và cấu trúc mô hình**. Hệ số biến số cho biết mức thay đổi dự đoán theo một đơn vị của biến trong biểu diễn đang dùng; hệ số one-hot là chênh lệch so với nhóm tham chiếu. Khi chuẩn hóa, phải quy đổi cả hệ số lẫn intercept; nếu y cũng được chuẩn hóa thì cần thêm hệ số scale của y. Tương tác làm độ dốc phụ thuộc giá trị biến khác, còn regularization và đa cộng tuyến có thể làm hệ số thay đổi. Hãy giữ toàn bộ tiền xử lý trong pipeline, lưu lại tham số và schema, rồi diễn giải như **mối liên hệ có điều kiện của mô hình**, không tự suy ra quan hệ nhân quả.
