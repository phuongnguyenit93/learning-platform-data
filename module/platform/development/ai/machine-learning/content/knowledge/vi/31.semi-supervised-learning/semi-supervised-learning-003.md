# Label propagation và label spreading theo cấu trúc dữ liệu

Trong nhiều bài toán, ta có rất nhiều dữ liệu nhưng chỉ một phần nhỏ được gán nhãn. Ví dụ, một nền tảng có hàng trăm nghìn bài viết nhưng chỉ vài trăm bài đã được con người phân loại thành chủ đề. Việc gán nhãn toàn bộ dữ liệu tốn thời gian, trong khi chỉ huấn luyện trên phần đã gán nhãn có thể bỏ phí cấu trúc của phần dữ liệu còn lại.

**Label Propagation** và **Label Spreading** là hai phương pháp học bán giám sát dựa trên đồ thị. Chúng biểu diễn các mẫu dữ liệu thành các nút, nối những mẫu tương tự bằng cạnh có trọng số, rồi lan truyền thông tin nhãn từ các nút đã biết sang các nút chưa biết. Ý tưởng chính là những mẫu nằm gần nhau trong không gian đặc trưng thường có xu hướng thuộc cùng lớp.

Bài học thuộc chương **Học bán giám sát** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Hai thuật toán trong bài là cách tận dụng cả dữ liệu có nhãn và không nhãn để khai thác cấu trúc dữ liệu.

Sau bài học, bạn có thể:

- Giải thích vì sao dữ liệu không nhãn vẫn hữu ích trong học bán giám sát.
- Biểu diễn tập dữ liệu thành đồ thị tương đồng (affinity graph).
- Hiểu ma trận trọng số W, ma trận bậc D và các dạng chuẩn hóa đồ thị.
- Mô tả cơ chế lan truyền nhãn qua các cạnh.
- Viết quy tắc cập nhật của Label Propagation và Label Spreading.
- Phân biệt hard clamping và soft clamping.
- Tính tay một ví dụ lan truyền nhãn trên đồ thị nhỏ.
- Chọn cách xây dựng đồ thị bằng k-nearest neighbors hoặc RBF kernel.
- Thực hành với LabelPropagation và LabelSpreading của scikit-learn.
- Đánh giá kết quả mà không làm rò rỉ nhãn của tập kiểm tra.
- Nhận biết khi nào giả định về cấu trúc lân cận không phù hợp.

## 1. Bài toán học bán giám sát

Giả sử có tập dữ liệu gồm:

- Tập có nhãn \(L=\{(x_i,y_i)\}\), trong đó nhãn \(y_i\) đã biết.
- Tập không nhãn \(U=\{x_j\}\), trong đó chưa biết lớp.

Mục tiêu là dự đoán nhãn cho các mẫu trong U bằng cách kết hợp thông tin từ L và cấu trúc của toàn bộ dữ liệu.

Ví dụ:

| Mẫu | Đặc trưng | Nhãn ban đầu |
| --- | --- | --- |
| A | Bài viết về bóng đá | Thể thao |
| B | Bài viết gần A về nội dung và từ vựng | Chưa biết |
| C | Bài viết gần B | Chưa biết |
| D | Bài viết về lãi suất | Tài chính |

Nếu B và C tương tự A hơn D, ta có lý do để truyền nhãn Thể thao từ A sang B và C. Nhưng điều này chỉ hợp lý nếu cách đo tương đồng phản ánh đúng cấu trúc lớp.

### 1.1. Vì sao không chỉ dùng supervised learning?

Một bộ phân loại có giám sát chỉ học từ các mẫu đã gán nhãn. Khi nhãn hiếm, mô hình có thể không nhìn thấy đủ biến thể của từng lớp. Dữ liệu không nhãn có thể cho biết mẫu nào gần nhau, nhóm nào hình thành cụm và vùng nào có mật độ dữ liệu cao.

Label Propagation và Label Spreading khai thác quan hệ đó trực tiếp. Chúng không tự tạo ra thông tin nhãn mới từ hư không; chất lượng phụ thuộc vào các nhãn mồi và cấu trúc đồ thị.

### 1.2. Giả định nền tảng

Hai phương pháp thường dựa trên giả định trơn theo đồ thị (graph smoothness):

> Nếu hai mẫu được nối với nhau bằng cạnh có trọng số lớn, phân phối nhãn của chúng nên tương tự nhau.

Đây là giả định học tập, không phải quy luật luôn đúng. Nếu hai lớp xen kẽ trong không gian đặc trưng hoặc phép đo khoảng cách không phản ánh ý nghĩa, lan truyền có thể làm sai nhãn hàng loạt.

## 2. Biểu diễn dữ liệu bằng đồ thị tương đồng

Ta xây dựng đồ thị có trọng số:

$$
G=(V,E,W).
$$

Trong đó:

- Mỗi nút \(v_i\in V\) đại diện một mẫu dữ liệu \(x_i\).
- Cạnh \((i,j)\in E\) biểu diễn quan hệ giữa hai mẫu.
- \(w_{ij}\ge0\) là trọng số tương đồng giữa nút i và j.

Thông thường W là ma trận đối xứng:

$$
W=[w_{ij}],\qquad w_{ij}=w_{ji}.
$$

Trọng số lớn biểu thị hai mẫu tương tự hoặc có quan hệ mạnh; trọng số bằng 0 biểu thị không có cạnh hoặc không có tương đồng được giữ lại.

### 2.1. RBF kernel

Với vector đặc trưng liên tục, một cách phổ biến để đo tương đồng là RBF:

$$
w_{ij}=
\exp(-\gamma\|x_i-x_j\|_2^2),
\qquad \gamma>0.
$$

Hai mẫu càng gần nhau thì trọng số càng gần 1; khi khoảng cách tăng, trọng số giảm về gần 0.

Tham số gamma điều khiển phạm vi tương đồng:

- Gamma lớn: trọng số giảm nhanh theo khoảng cách, đồ thị tập trung vào các điểm rất gần.
- Gamma nhỏ: tương đồng lan rộng hơn, nhiều cặp có trọng số đáng kể.

### 2.2. k-nearest neighbors graph

Một cách khác là chỉ nối mỗi nút với k láng giềng gần nhất:

1. Tính khoảng cách giữa các mẫu.
2. Với mỗi nút, tìm k mẫu gần nhất.
3. Tạo cạnh tới các láng giềng đã chọn.
4. Gán trọng số theo khoảng cách hoặc một kernel.

Đồ thị kNN thường thưa hơn đồ thị RBF đầy đủ. Có thể đối xứng hóa theo kiểu union (giữ cạnh nếu một trong hai nút chọn nút kia) hoặc mutual (chỉ giữ cạnh nếu hai nút chọn nhau). Hai lựa chọn tạo cấu trúc và mức liên thông khác nhau.

### 2.3. Ma trận bậc D

Ma trận bậc là ma trận đường chéo, trong đó:

$$
d_i=\sum_j w_{ij},
\qquad
D=\operatorname{diag}(d_1,\ldots,d_n).
$$

Nút có tổng trọng số cạnh lớn có nhiều kết nối hoặc có kết nối mạnh. Dùng D để chuẩn hóa giúp tránh việc nút có bậc lớn áp đảo chỉ vì nó có nhiều láng giềng.

### 2.4. Đồ thị có hướng và tự nối

kNN ban đầu có thể tạo quan hệ có hướng vì i chọn j không đồng nghĩa j chọn i. Nhiều thuật toán lan truyền kinh điển giả định W đối xứng; vì vậy cần chọn quy tắc đối xứng hóa phù hợp.

Self-loop \(w_{ii}\) là cạnh từ một nút tới chính nó. Một số cách dựng đồ thị giữ self-loop, số khác đặt đường chéo W bằng 0. Cần biết thư viện hoặc pipeline đang dùng quy ước nào vì self-loop ảnh hưởng phép chuẩn hóa và mức độ giữ lại nhãn tại nút.

## 3. Ma trận nhãn và phân phối nhãn

Giả sử có C lớp. Ta biểu diễn nhãn đã biết bằng ma trận one-hot:

$$
Y\in\mathbb R^{n\times C}.
$$

Nếu nút i thuộc lớp c:

$$
Y_{ic}=1,\qquad Y_{ik}=0\ (k\ne c).
$$

Với nút chưa có nhãn, hàng tương ứng trong Y thường được đặt bằng vector 0.

Ví dụ ba lớp A, B, C:

| Nút | Lớp A | Lớp B | Lớp C |
| --- | ---: | ---: | ---: |
| Nút 1 đã biết A | 1 | 0 | 0 |
| Nút 2 chưa biết | 0 | 0 | 0 |
| Nút 3 đã biết C | 0 | 0 | 1 |

Trong quá trình lan truyền, ta cập nhật ma trận F, trong đó hàng i biểu diễn mức độ hỗ trợ hoặc phân phối nhãn tại nút i. Sau khi hội tụ, có thể dự đoán:

$$
\hat y_i=\arg\max_c F_{ic}.
$$

Nếu chuẩn hóa hàng F để tổng bằng 1, các phần tử có thể được diễn giải như phân phối nhãn gần đúng. Nếu không, chúng chỉ là điểm tương đối; không nên gọi mọi giá trị trong F là xác suất đã hiệu chỉnh.

## 4. Label Propagation: lan truyền với hard clamping

Label Propagation (LP) truyền nhãn theo đồ thị và giữ nguyên nhãn ban đầu của các nút đã biết ở mọi vòng lặp. Cơ chế giữ cố định này gọi là **hard clamping**.

### 4.1. Chuẩn hóa random-walk

Từ ma trận W và D, tạo ma trận chuyển:

$$
T=D^{-1}W.
$$

Phần tử:

$$
T_{ij}=\frac{w_{ij}}{d_i}
$$

là tỷ trọng kết nối từ nút i sang nút j. Nếu \(d_i>0\), tổng các phần tử trên hàng i bằng 1.

### 4.2. Quy tắc cập nhật

Khởi tạo F bằng Y. Mỗi vòng lặp:

$$
F^{(t+1)}=TF^{(t)}.
$$

Sau khi lan truyền, ghi đè các hàng đã gán nhãn bằng nhãn gốc:

$$
F_L^{(t+1)}=Y_L.
$$

Như vậy, các nút chưa biết nhận thông tin từ láng giềng; các nút có nhãn luôn giữ nguyên giá trị one-hot ban đầu.

### 4.3. Trực giác

Nếu một nút chưa biết có nhiều cạnh mạnh tới các nút thuộc lớp A, nó nhận nhiều tín hiệu từ A. Nếu các láng giềng thuộc nhiều lớp, kết quả là tổng hợp có trọng số và có thể không rõ ràng.

Hard clamping khiến nhãn gốc đóng vai trò nguồn cố định. Nhãn đã lan truyền tới một nút chưa biết có thể tiếp tục truyền sang các nút khác ở vòng tiếp theo.

## 5. Ví dụ tính tay Label Propagation

Xét đồ thị đường gồm bốn nút:

```text
Nút 1 —— Nút 2 —— Nút 3 —— Nút 4
 Lớp A       ?         ?       Lớp B
```

Giả sử ba cạnh đều có trọng số 1, không có cạnh khác và không có self-loop. Nút 1 đã biết lớp A, nút 4 đã biết lớp B; nút 2 và 3 chưa biết.

Với hai nút chưa biết, tại điểm hội tụ của LP, phân phối nhãn bằng trung bình có trọng số của láng giềng:

$$
F_2=\frac{F_1+F_3}{2},
\qquad
F_3=\frac{F_2+F_4}{2}.
$$

Xét riêng thành phần lớp A. Ta có \(F_{1,A}=1\), \(F_{4,A}=0\):

$$
F_{2,A}=\frac{1+F_{3,A}}{2},
\qquad
F_{3,A}=\frac{F_{2,A}}{2}.
$$

Thế phương trình thứ hai vào phương trình thứ nhất:

$$
F_{2,A}=\frac{1+F_{2,A}/2}{2}
=\frac12+\frac14F_{2,A}.
$$

Suy ra:

$$
\frac34F_{2,A}=\frac12
\Rightarrow F_{2,A}=\frac23.
$$

Và:

$$
F_{3,A}=\frac13.
$$

Do chỉ có hai lớp A và B, hai thành phần cộng lại bằng 1:

| Nút chưa biết | Điểm lớp A | Điểm lớp B | Nhãn dự đoán |
| --- | ---: | ---: | --- |
| Nút 2 | 2/3 | 1/3 | A |
| Nút 3 | 1/3 | 2/3 | B |

Ví dụ cho thấy ảnh hưởng của nhãn giảm dần theo khoảng cách trên đồ thị. Trong đồ thị thực, đường đi có thể có nhiều nhánh và trọng số khác nhau; thuật toán tổng hợp tất cả các đường ảnh hưởng thông qua ma trận chuyển.

## 6. Nghiệm hài hòa và cách nhìn theo tập có nhãn/không nhãn

Sắp xếp nút sao cho các nút có nhãn đứng trước, chưa nhãn đứng sau:

$$
T=
\begin{bmatrix}
T_{LL} & T_{LU}\\
T_{UL} & T_{UU}
\end{bmatrix}.
$$

Ở trạng thái hội tụ, các nút chưa nhãn thỏa:

$$
F_U=T_{UU}F_U+T_{UL}Y_L.
$$

Chuyển vế:

$$
(I-T_{UU})F_U=T_{UL}Y_L.
$$

Nếu ma trận \(I-T_{UU}\) khả nghịch:

$$
\boxed{
F_U=(I-T_{UU})^{-1}T_{UL}Y_L
}
$$

Đây là nghiệm hài hòa (harmonic solution) của bài toán lan truyền nhãn. Nó cũng liên hệ với kỳ vọng nhãn ở nơi một random walk bắt đầu từ nút chưa nhãn và dừng khi lần đầu gặp nút đã có nhãn.

Không nên tính nghịch đảo tường minh trong triển khai lớn. Có thể giải hệ tuyến tính bằng phương pháp thưa hoặc dùng lặp đến khi sai khác đủ nhỏ.

### 6.1. Điều kiện và trường hợp không xác định

Nghiệm có ý nghĩa khi các thành phần liên thông chứa nút chưa nhãn có đường đi tới ít nhất một nút có nhãn. Nếu một thành phần chỉ chứa nút chưa nhãn, không có nguồn thông tin lớp trong thành phần đó; thuật toán không thể suy ra nhãn đáng tin cậy chỉ từ các cạnh nội bộ.

Nếu đồ thị có nút cô lập \(d_i=0\), phép chuẩn hóa \(D^{-1}W\) không xác định tại nút đó. Cần xử lý rõ ràng: bỏ nút khỏi đồ thị, nối thêm cạnh hợp lý, hoặc giữ trạng thái chưa biết/đưa qua một mô hình khác.

## 7. Label Spreading: lan truyền với soft clamping

Label Spreading (LS) cũng lan truyền thông tin trên đồ thị nhưng dùng chuẩn hóa đối xứng và không khóa cứng các nút đã gán nhãn. Thay vào đó, mỗi vòng lặp đưa nhãn gốc trở lại như một nguồn neo. Cơ chế này gọi là **soft clamping**.

### 7.1. Chuẩn hóa đối xứng

Tạo ma trận:

$$
S=D^{-1/2}WD^{-1/2}.
$$

Phần tử:

$$
S_{ij}=\frac{w_{ij}}{\sqrt{d_i d_j}}
$$

khi \(d_i,d_j>0\). Chuẩn hóa này điều chỉnh ảnh hưởng của cả nút nguồn và nút đích, giúp giảm thiên lệch do nút có bậc rất lớn.

### 7.2. Quy tắc cập nhật

Khởi tạo:

$$
F^{(0)}=Y.
$$

Sau đó lặp:

$$
\boxed{
F^{(t+1)}=
\alpha S F^{(t)}+(1-\alpha)Y
}
$$

Trong đó \(0\le\alpha<1\):

- \(\alpha\) lớn: tăng mức lan truyền thông tin qua đồ thị.
- \(\alpha\) nhỏ: tăng mức kéo kết quả về nhãn gốc Y.

Khác với LP, hàng của nút đã gán nhãn không nhất thiết giữ nguyên one-hot. Nó có thể thay đổi do thông tin từ hàng xóm, nhưng ở mỗi vòng lặp vẫn được neo về nhãn ban đầu qua thành phần \((1-\alpha)Y\).

### 7.3. Trực giác về soft clamping

Hãy hình dung một nút đã gán nhãn nhưng kết nối mạnh với một cụm thuộc lớp khác. LP luôn giữ nhãn nút đó cố định, nên nó có thể tiếp tục truyền tín hiệu gốc sang cụm. LS cho phép phân phối nhãn của nút thay đổi một phần theo hàng xóm, nhưng liên tục bổ sung lại nhãn gốc để tránh trôi hoàn toàn.

Soft clamping không bảo đảm sửa được nhãn sai. Nếu nhãn mồi sai hoặc đồ thị kết nối sai, thuật toán vẫn có thể lan truyền sai lệch.

## 8. So sánh Label Propagation và Label Spreading

| Tiêu chí | Label Propagation | Label Spreading |
| --- | --- | --- |
| Chuẩn hóa đồ thị thường dùng | \(D^{-1}W\), random-walk | \(D^{-1/2}WD^{-1/2}\), đối xứng |
| Cập nhật | \(F^{(t+1)}=TF^{(t)}\) | \(F^{(t+1)}=\alpha SF^{(t)}+(1-\alpha)Y\) |
| Nhãn đã biết | Hard clamping, giữ nguyên | Soft clamping, được neo về Y |
| Ảnh hưởng của nhãn gốc | Luôn cố định | Được đưa lại vào mỗi vòng |
| Tham số chính | Cách dựng đồ thị, ngưỡng dừng | Thêm hệ số \(\alpha\) |
| Hành vi | Lan truyền mạnh từ nhãn gốc cố định | Cân bằng lan truyền và neo nhãn gốc |

Không có thuật toán nào luôn tốt hơn thuật toán kia. LP có thể phù hợp khi tin tưởng nhãn mồi và muốn giữ chúng bất biến. LS hữu ích khi muốn phân phối nhãn được làm trơn trên đồ thị nhưng vẫn duy trì ảnh hưởng của nhãn gốc.

### 8.1. Nên chọn phương pháp nào?

- Chọn LP khi nhãn đã biết được xem là chính xác và cần giữ nguyên tuyệt đối.
- Thử LS khi muốn giảm tác động quá cứng của một số nút có nhãn trong cấu trúc đồ thị.
- So sánh cả hai trên validation; kết quả phụ thuộc cách tạo đồ thị và dữ liệu nhiều hơn tên thuật toán.
- Nếu nhãn mồi có thể sai, cân nhắc kiểm tra chất lượng nhãn hoặc phương pháp robust learning thay vì kỳ vọng soft clamping tự xử lý mọi nhiễu.

## 9. Xây dựng đồ thị tốt quan trọng hơn chọn tên thuật toán

Chất lượng lan truyền phụ thuộc mạnh vào W. Một thuật toán đúng công thức vẫn có thể dự đoán sai nếu đồ thị không phản ánh quan hệ lớp.

### 9.1. Chuẩn hóa đặc trưng trước khi tính khoảng cách

Nếu một đặc trưng có thang giá trị lớn hơn nhiều đặc trưng khác, nó có thể chi phối khoảng cách Euclidean. Với dữ liệu số, thường cần chuẩn hóa hoặc chuẩn hóa theo miền nghiệp vụ trước khi dựng đồ thị.

Với dữ liệu văn bản, có thể dùng TF-IDF và cosine similarity hoặc embedding đã được chuẩn hóa. Với ảnh, có thể dùng embedding từ mô hình trích xuất đặc trưng. Cần đánh giá chất lượng biểu diễn trên chính bài toán.

### 9.2. Chọn k trong kNN

- k quá nhỏ: đồ thị dễ bị phân mảnh, một số nút không kết nối tới nhãn.
- k quá lớn: cạnh có thể nối qua ranh giới giữa các lớp, làm nhãn lan sang cụm khác.
- k vừa phải: giữ được cấu trúc lân cận mà vẫn tạo đủ kết nối tới các nút có nhãn.

Không có một k tối ưu chung. Chọn trên validation và xem độ liên thông, số thành phần rời rạc, số nút cô lập.

### 9.3. Chọn gamma trong RBF

Gamma điều khiển độ suy giảm của trọng số theo khoảng cách. Nếu gamma quá lớn, phần lớn cạnh gần 0 và đồ thị có thể quá thưa về mặt hiệu dụng. Nếu gamma quá nhỏ, nhiều mẫu xa nhau cũng có trọng số cao, làm mờ ranh giới cụm.

Nên thử một dải gamma trên validation, quan sát phân phối trọng số và cấu trúc thành phần liên thông.

### 9.4. Cạnh âm và quan hệ khác lớp

Các thuật toán cơ bản trong bài giả định trọng số không âm và thường diễn giải cạnh là tương đồng. Nếu dữ liệu có quan hệ “không nên cùng lớp” (must-not-link), không nên đưa cạnh âm vào W rồi áp dụng trực tiếp công thức chuẩn. Cần mô hình đồ thị có dấu (signed graph) hoặc ràng buộc riêng.

### 9.5. Đồ thị thưa và chi phí

Đồ thị đầy đủ có \(O(n^2)\) cặp mẫu, tốn bộ nhớ và thời gian khi n lớn. kNN hoặc ngưỡng tương đồng tạo đồ thị thưa, giúp phép nhân ma trận nhanh hơn. Tuy nhiên, dựng kNN cũng có chi phí; với dữ liệu lớn có thể cần approximate nearest neighbors.

## 10. Thực hành với scikit-learn

scikit-learn cung cấp hai lớp:

- `LabelPropagation`: lan truyền nhãn với hard clamping.
- `LabelSpreading`: lan truyền nhãn với soft clamping và chuẩn hóa đồ thị đối xứng.

Trong ví dụ, dữ liệu đầu vào đã được biến thành ma trận đặc trưng số. Nhãn chưa biết được mã hóa bằng `-1`, theo quy ước của scikit-learn.

### 10.1. Chuẩn bị dữ liệu

```python
import numpy as np
from sklearn.semi_supervised import LabelPropagation, LabelSpreading
from sklearn.metrics import classification_report

# X_labeled: đặc trưng của các mẫu đã có nhãn
# y_labeled: nhãn tương ứng, ví dụ 0, 1, 2
# X_unlabeled: đặc trưng của các mẫu chưa có nhãn
# X_test: đặc trưng test; y_test giữ riêng để đánh giá

n_labeled = len(y_labeled)
n_unlabeled = len(X_unlabeled)
n_test = len(X_test)

# Transductive evaluation: đưa cả mẫu chưa nhãn và mẫu test vào graph,
# nhưng tuyệt đối không đưa y_test vào y_graph.
X_graph = np.vstack([X_labeled, X_unlabeled, X_test])
y_graph = np.concatenate([
    np.asarray(y_labeled),
    np.full(n_unlabeled + n_test, -1, dtype=int),
])
```

Các biến dữ liệu cần được chuẩn hóa và căn chỉnh số chiều trước khi ghép. Trong thiết lập transductive, có thể dùng đặc trưng của test để tạo cấu trúc đồ thị vì nhãn test vẫn bị ẩn; không được dùng nhãn test để dựng đồ thị, chọn tham số hoặc điều chỉnh kết quả.

### 10.2. Chạy Label Propagation

```python
lp = LabelPropagation(
    kernel="knn",
    n_neighbors=10,
    max_iter=1000,
    tol=1e-3,
)

lp.fit(X_graph, y_graph)

test_start = n_labeled + n_unlabeled
y_test_pred_lp = lp.transduction_[test_start:]

print(classification_report(
    y_test,
    y_test_pred_lp,
    zero_division=0,
))
```

`transduction_` chứa nhãn suy ra cho toàn bộ mẫu đã đưa vào đồ thị. Các vị trí test nằm sau phần mẫu có nhãn và phần mẫu không nhãn trong cách ghép ở trên.

### 10.3. Chạy Label Spreading

```python
ls = LabelSpreading(
    kernel="knn",
    n_neighbors=10,
    alpha=0.2,
    max_iter=100,
    tol=1e-3,
)

ls.fit(X_graph, y_graph)

y_test_pred_ls = ls.transduction_[test_start:]

print(classification_report(
    y_test,
    y_test_pred_ls,
    zero_division=0,
))
```

Tham số `alpha` điều khiển mức lan truyền trong Label Spreading. Giá trị lớn tăng ảnh hưởng của đồ thị; giá trị nhỏ tăng mức neo về nhãn gốc. Đây là siêu tham số cần chọn bằng validation.

### 10.4. Xem phân phối nhãn

```python
test_distribution_lp = lp.label_distributions_[test_start:]
test_distribution_ls = ls.label_distributions_[test_start:]

print("LP distributions:", test_distribution_lp[:5])
print("LS distributions:", test_distribution_ls[:5])
```

Phân phối nhãn cho biết mức hỗ trợ tương đối cho từng lớp. Một mẫu có phân phối gần đồng đều thường khó phân loại hơn mẫu có một lớp chiếm ưu thế rõ rệt. Tuy nhiên, các giá trị này không mặc nhiên là xác suất đã calibration.

### 10.5. RBF kernel

Có thể thay kNN bằng RBF:

```python
lp_rbf = LabelPropagation(
    kernel="rbf",
    gamma=0.5,
    max_iter=1000,
)

lp_rbf.fit(X_graph, y_graph)
```

Với RBF, gamma phải được chọn theo thang đo của đặc trưng sau tiền xử lý. Không sao chép gamma từ một bài toán khác mà không kiểm tra khoảng cách và phân phối trọng số.

## 11. Đánh giá trong thiết lập bán giám sát

Đánh giá cần mô phỏng đúng cách mô hình sẽ được sử dụng. Với phương pháp dựa trên đồ thị, có hai thiết lập thường gặp.

### 11.1. Transductive learning

Trong thiết lập transductive, tập mẫu cần dự đoán đã có mặt khi xây dựng đồ thị, nhưng nhãn của chúng bị ẩn. Thuật toán có thể sử dụng đặc trưng của các mẫu này để khai thác cấu trúc lân cận.

Ví dụ ở phần code, X_test được đưa vào X_graph với nhãn -1. Sau khi lan truyền, ta lấy dự đoán tại các vị trí test rồi mới so sánh với y_test được giữ riêng.

Đây không phải leakage nếu nhãn test thực sự bị ẩn trong toàn bộ quá trình. Nhưng nếu dùng y_test để chọn k, gamma, alpha hoặc sửa nhãn sau khi xem kết quả, đánh giá đã bị nhiễm thông tin test.

### 11.2. Inductive learning

Trong thiết lập inductive, ta muốn mô hình dự đoán cho những mẫu mới xuất hiện sau khi quá trình huấn luyện đã hoàn tất. Cần có cách gắn nút mới vào đồ thị hoặc một bước mở rộng từ mô hình đã học.

Không nên mặc định rằng một kết quả transductive sẽ giữ nguyên chất lượng trên dữ liệu mới hoàn toàn. Nếu ứng dụng nhận dữ liệu liên tục, cần thiết kế lại đồ thị khi dữ liệu mới tới hoặc dùng một mô hình inductive phù hợp.

### 11.3. Chia tập đúng cách

Một quy trình đánh giá an toàn:

1. Tách test và giữ nhãn test kín.
2. Từ phần còn lại, chọn một phần nhỏ làm nhãn train; các mẫu còn lại được xem là không nhãn.
3. Đưa các mẫu train có nhãn và không nhãn vào đồ thị.
4. Chọn k, gamma, alpha và cách chuẩn hóa bằng validation.
5. Khóa cấu hình rồi chạy một lần trên test theo đúng thiết lập transductive hoặc inductive đã chọn.

Nếu dữ liệu có nhóm hoặc thời gian, cần chia theo tài liệu, người dùng, thiết bị hoặc thời điểm để tránh cùng nguồn thông tin xuất hiện ở cả train và test.

### 11.4. Chỉ số đánh giá

- Accuracy: tỷ lệ dự đoán đúng tổng thể.
- Precision, recall, F1 theo lớp: xem lỗi ở từng lớp.
- Macro-F1: tính F1 từng lớp rồi lấy trung bình, giúp lớp hiếm có trọng số ngang hơn.
- Confusion matrix: xem các lớp bị nhầm lẫn.

Khi lớp mất cân bằng, không nên chỉ báo accuracy. Cần so sánh với baseline như luôn dự đoán lớp đa số và với mô hình chỉ dùng tập có nhãn.

## 12. Chọn tham số và kiểm tra hội tụ

Kết quả phụ thuộc cả thuật toán lẫn cấu trúc đồ thị. Các tham số nên được chọn trên validation.

### 12.1. Số láng giềng k

Thử nhiều giá trị k, chẳng hạn một dải nhỏ đến vừa theo quy mô dữ liệu. Với mỗi giá trị, kiểm tra số thành phần liên thông, số nút cô lập, mức kết nối giữa các lớp đã biết và validation macro-F1/F1 từng lớp.

Nếu k quá nhỏ, nhãn khó lan tới các vùng xa. Nếu k quá lớn, thông tin có thể vượt qua ranh giới lớp.

### 12.2. Gamma của RBF

Thử một dải gamma trên dữ liệu đã chuẩn hóa. Quan sát histogram của trọng số cạnh hoặc các giá trị tương đồng. Nếu hầu hết trọng số gần 0, đồ thị gần như mất liên kết; nếu mọi trọng số gần nhau, cấu trúc cục bộ có thể bị làm phẳng.

### 12.3. Alpha của Label Spreading

Alpha điều khiển cân bằng giữa lan truyền và nhãn gốc:

- Alpha nhỏ giữ ảnh hưởng nhãn gốc mạnh hơn.
- Alpha lớn cho phép thông tin từ đồ thị lan rộng hơn.

Chọn alpha theo validation, đồng thời theo dõi tốc độ hội tụ và mức thay đổi của các nút có nhãn.

### 12.4. Ngưỡng dừng

Thuật toán thường dừng khi số vòng lặp đạt max_iter hoặc thay đổi giữa hai lần cập nhật nhỏ hơn tol.

Một dạng tiêu chí:

$$
\|F^{(t+1)}-F^{(t)}\|_F<\varepsilon.
$$

Nếu luôn chạm max_iter, có thể thuật toán chưa hội tụ trong giới hạn đã chọn. Nếu hội tụ rất nhanh nhưng validation kém, vấn đề có thể nằm ở đồ thị hoặc giả định, không phải thiếu vòng lặp.

### 12.5. Không tối ưu trên test

Chọn tham số theo kết quả test rồi báo chính kết quả đó sẽ tạo đánh giá lạc quan. Tất cả lựa chọn về đặc trưng, đồ thị, k, gamma, alpha và ngưỡng tin cậy phải được thực hiện trên train/validation.

## 13. Các giả định và trường hợp lan truyền thất bại

### 13.1. Smoothness assumption bị vi phạm

Hai mẫu gần nhau có thể thuộc hai lớp khác nhau. Ví dụ hai loại tế bào có đặc trưng gần nhau nhưng nhãn sinh học khác; hoặc hai chủ đề có từ vựng chung nhưng ý nghĩa khác. Khi đó cạnh mạnh giữa chúng khiến nhãn lan sai.

### 13.2. Cấu trúc cụm không khớp cấu trúc lớp

Các thuật toán đồ thị hoạt động tốt hơn khi mẫu cùng lớp tạo vùng kết nối tương đối đồng nhất. Nếu một lớp gồm nhiều cụm tách biệt nhưng chỉ một cụm có nhãn mồi, các cụm còn lại có thể không nhận được tín hiệu.

### 13.3. Nhãn mồi sai

LP giữ nhãn gốc cố định, nên nhãn mồi sai có thể trở thành nguồn lan truyền sai lệch. LS giảm mức khóa cứng nhưng vẫn neo về nhãn gốc; nó không phải bộ sửa nhãn tự động.

### 13.4. Mất cân bằng lớp

Nếu một lớp có nhiều nút hơn hoặc nằm ở vùng có bậc lớn, tín hiệu của lớp đó có thể lấn át lớp hiếm. Cần xem phân phối nhãn, trọng số cạnh và hiệu năng theo lớp. Có thể cân nhắc chọn mẫu gán nhãn có chiến lược hoặc điều chỉnh cách dựng đồ thị.

### 13.5. Nút cô lập và thành phần không có nhãn mồi

Nút cô lập không nhận được thông tin từ láng giềng. Một thành phần liên thông không chứa bất kỳ nút có nhãn nào cũng không có cơ sở để suy ra lớp. Cần báo số lượng các trường hợp này thay vì âm thầm xem dự đoán mặc định là đáng tin cậy.

### 13.6. Dữ liệu nhiễu và outlier

Outlier có thể kết nối sai với các nút khác hoặc không có đủ láng giềng phù hợp. Có thể loại bỏ/đánh dấu outlier theo quy tắc đã kiểm chứng, giảm trọng số cạnh yếu hoặc giữ dự đoán ở trạng thái chưa chắc chắn.

### 13.7. Nhãn lan truyền không phải xác suất đã hiệu chỉnh

Các thành phần trong label_distributions_ phản ánh điểm/phân phối nhãn do thuật toán tạo ra. Chúng không tự động được calibration như xác suất dự đoán của một mô hình phân loại đã hiệu chỉnh. Nếu cần ra quyết định theo ngưỡng rủi ro, cần kiểm tra calibration riêng trên dữ liệu có nhãn phù hợp.

## 14. Quy trình ứng dụng Label Propagation và Label Spreading

1. **Xác định bài toán:** lớp cần dự đoán, đơn vị mẫu và cách dữ liệu mới xuất hiện.
2. **Chọn mẫu có nhãn:** kiểm tra độ chính xác, tính đại diện và phân bố nhãn mồi.
3. **Chuẩn bị đặc trưng:** xử lý thiếu, chuẩn hóa số, mã hóa dữ liệu và chọn embedding.
4. **Dựng đồ thị:** chọn RBF hoặc kNN, đối xứng hóa cạnh và xác định self-loop.
5. **Kiểm tra cấu trúc:** xem nút cô lập, thành phần liên thông, bậc nút và cạnh nối giữa các lớp đã biết.
6. **Chọn thuật toán:** LP nếu cần giữ nhãn gốc cố định; LS nếu muốn soft clamping.
7. **Tối ưu trên validation:** chọn k, gamma, alpha, tol và max_iter.
8. **Lan truyền:** chạy thuật toán và kiểm tra hội tụ.
9. **Đánh giá:** so với baseline có giám sát, báo macro-F1 và metric theo lớp.
10. **Xử lý độ bất định:** đánh dấu mẫu có phân phối nhãn không rõ ràng để người có chuyên môn xem xét.
11. **Triển khai:** xác định transductive hay inductive, cập nhật đồ thị khi có dữ liệu mới và giám sát drift.

### 14.1. Checklist trước khi tin vào nhãn dự đoán

- Đặc trưng và khoảng cách có phản ánh đúng độ tương tự theo lớp?
- Đồ thị có đủ liên thông tới các nút có nhãn?
- Có nút cô lập hoặc thành phần không có nhãn mồi?
- Nhãn mồi có được kiểm tra độ chính xác?
- k, gamma và alpha được chọn trên validation?
- Nhãn test có hoàn toàn bị ẩn trong quá trình lan truyền và chọn tham số?
- Macro-F1 và kết quả từng lớp có tốt hơn baseline?
- Mẫu có phân phối nhãn mơ hồ có được đánh dấu?
- Thiết lập triển khai là transductive hay inductive?

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Đồ thị.** Có 100 mẫu dữ liệu. Nếu dựng đồ thị đầy đủ, tối đa có bao nhiêu cạnh không hướng giữa các cặp nút khác nhau? Vì sao kNN thường tiết kiệm hơn?

**Bài 2 — Ma trận bậc.** Một nút có ba cạnh với trọng số 0,2; 0,3; 0,5. Tính bậc của nút và tổng xác suất trên hàng tương ứng của \(D^{-1}W\).

**Bài 3 — RBF.** Với \(\gamma=0,5\) và bình phương khoảng cách giữa hai điểm là 2, tính trọng số RBF.

**Bài 4 — Label Propagation.** Trong đồ thị đường bốn nút ở phần ví dụ, hai nút đầu/cuối lần lượt có nhãn A và B. Điểm lớp A tại nút 2 và nút 3 ở trạng thái hội tụ là bao nhiêu?

**Bài 5 — Hard vs soft clamping.** Nêu điểm khác nhau trong cách xử lý nút đã có nhãn của LP và LS.

**Bài 6 — Label Spreading.** Viết ma trận chuẩn hóa S và công thức cập nhật F của Label Spreading. Alpha lớn làm tăng ảnh hưởng của thành phần nào?

**Bài 7 — Thành phần rời rạc.** Một thành phần liên thông chỉ có các nút chưa nhãn. Có thể suy ra lớp của chúng từ LP chỉ bằng các cạnh nội bộ không? Giải thích.

**Bài 8 — Đánh giá.** Vì sao có thể đưa đặc trưng test vào đồ thị trong đánh giá transductive nhưng không được đưa nhãn test vào? Điều gì sẽ là leakage?

**Bài 9 — Chọn k.** Nêu hậu quả khi k quá nhỏ và khi k quá lớn.

### Tự đối chiếu đáp án

1. Số cạnh tối đa là \(100\times99/2=4.950\). kNN chỉ giữ khoảng k láng giềng cho mỗi nút nên đồ thị thưa hơn, dù cần đối xứng hóa và số cạnh thực tế phụ thuộc cách dựng.
2. Bậc \(d_i=0,2+0,3+0,5=1\). Hàng của \(D^{-1}W\) có tổng bằng \(d_i/d_i=1\).
3. \(w=\exp(-0,5\times2)=e^{-1}\approx0,3679\).
4. Điểm lớp A tại nút 2 là \(2/3\), tại nút 3 là \(1/3\). Thành phần lớp B lần lượt là \(1/3\) và \(2/3\).
5. LP dùng hard clamping nên hàng nhãn gốc được giữ nguyên ở mọi vòng; LS dùng soft clamping nên nhãn nút đã biết có thể thay đổi nhưng được neo về Y qua mỗi vòng cập nhật.
6. \(S=D^{-1/2}WD^{-1/2}\), \(F^{(t+1)}=\alpha SF^{(t)}+(1-\alpha)Y\). Alpha lớn tăng ảnh hưởng của lan truyền trên đồ thị.
7. Không. Thành phần đó không có nguồn nhãn để xác định lớp; mọi nhãn suy ra chỉ từ cấu trúc nội bộ sẽ không có căn cứ phân biệt lớp.
8. Thiết lập transductive cho phép biết các điểm đầu vào cần dự đoán để dựng graph, nhưng nhãn thật vẫn phải ẩn. Dùng y_test để dựng cạnh, chọn tham số hoặc chỉnh kết quả là leakage.
9. k quá nhỏ làm đồ thị phân mảnh và có thể khiến nút không kết nối tới nhãn; k quá lớn nối qua ranh giới lớp, khiến nhãn lan sai giữa các nhóm.

## Ghi nhớ

Label Propagation và Label Spreading khai thác đồ thị tương đồng để lan truyền nhãn từ một số mẫu đã biết sang mẫu chưa nhãn. LP thường dùng chuẩn hóa random-walk \(D^{-1}W\) và hard clamping, giữ nhãn gốc cố định. LS dùng chuẩn hóa đối xứng \(D^{-1/2}WD^{-1/2}\) và soft clamping, kết hợp thông tin đồ thị với nhãn gốc qua hệ số alpha. Chất lượng phụ thuộc vào đặc trưng, khoảng cách, k/gamma, độ liên thông và độ tin cậy của nhãn mồi. Cần đánh giá đúng thiết lập transductive/inductive, giữ nhãn test kín, kiểm tra hiệu năng theo lớp và đánh dấu các mẫu không có đủ bằng chứng từ đồ thị.
