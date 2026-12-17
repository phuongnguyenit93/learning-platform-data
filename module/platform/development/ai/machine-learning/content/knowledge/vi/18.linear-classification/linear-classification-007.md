# Diễn giải hệ số cùng giới hạn về quan hệ nhân quả

Một mô hình logistic có thể cho biết hệ số của biến `training_hours` là dương: trong mô hình, người có số giờ đào tạo cao hơn thường có odds đạt chứng nhận cao hơn khi giữ các biến khác không đổi. Nhưng từ đó **chưa thể kết luận tăng giờ đào tạo chắc chắn làm một người đạt chứng nhận**. Người chủ động tham gia đào tạo có thể vốn đã có động lực hoặc năng lực cao hơn; các yếu tố đó vừa ảnh hưởng việc tham gia, vừa ảnh hưởng kết quả.

Bài học thuộc chương **Phân loại tuyến tính** của module **AI_MACHINE_LEARNING**. Ta học cách diễn giải hệ số logistic regression trên thang log-odds, đổi sang odds ratio, hiểu tác động của đơn vị đo, biến phân loại và tương tác; sau đó phân biệt **liên hệ thống kê có điều kiện** với **hiệu ứng nhân quả**. Mục tiêu là sử dụng mô hình phân loại để dự đoán và phân tích một cách chính xác, không biến một hệ số hồi quy thành tuyên bố nhân quả khi thiết kế dữ liệu chưa hỗ trợ kết luận đó.

Các số liệu, nhân vật và tình huống trong bài là **ví dụ giả định để học tập**, không đại diện cho một nghiên cứu hoặc tổ chức thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải hệ số logistic regression là thay đổi log-odds có điều kiện khi một đặc trưng tăng một đơn vị.
2. Chuyển hệ số thành odds ratio và giải thích đúng giới hạn của cách diễn giải này.
3. Diễn giải hệ số của biến phân loại, biến đã chuẩn hóa và biến tương tác.
4. Đọc khoảng tin cậy, sai số chuẩn và nhận biết hệ số thiếu ổn định.
5. Phân biệt tương quan, liên hệ có điều kiện, năng lực dự đoán và hiệu ứng nhân quả.
6. Giải thích vai trò của biến gây nhiễu, biến trung gian, collider và biến được đo sau can thiệp.
7. Nhận biết vì sao odds ratio có điều kiện và odds ratio biên có thể khác nhau ngay cả khi không có nhiễu.
8. Nêu các giả định và thiết kế cần thiết trước khi diễn giải một hệ số như hiệu ứng nhân quả.

## 1. Hệ số logistic regression biểu diễn điều gì?

### 1.1. Mô hình trên thang log-odds

Với nhãn nhị phân \(Y\in\{0,1\}\), logistic regression mô hình hóa xác suất lớp 1:

\[
p(x)=P(Y=1\mid X=x)
=\frac{1}{1+\exp[-(w^\mathsf{T}x+b)]}.
\]

Lấy logit:

\[
\boxed{
\log\frac{P(Y=1\mid X=x)}{1-P(Y=1\mid X=x)}
=b+\sum_{j=1}^{d}w_jx_j.
}
\]

Trong công thức:

- \(p(x)\) là xác suất có điều kiện của lớp 1 theo các đặc trưng được đưa vào mô hình.
- \(w_j\) là hệ số của đặc trưng \(X_j\).
- \(b\) là intercept.
- Vế trái là **log-odds có điều kiện** của lớp 1.

Vì vậy, \(w_j\) không trực tiếp biểu diễn mức thay đổi xác suất. Nó mô tả mức thay đổi log-odds khi \(X_j\) tăng một đơn vị và các biến khác trong mô hình được giữ cố định.

### 1.2. Từ hệ số sang odds ratio

Giữ các biến khác không đổi, tăng \(X_j\) từ \(x_j\) lên \(x_j+1\) làm log-odds thay đổi:

\[
\Delta\operatorname{logit}(p)=w_j.
\]

Lấy hàm mũ:

\[
\boxed{\operatorname{OR}_j=\exp(w_j).}
\]

Đây là **odds ratio có điều kiện** cho một đơn vị tăng của \(X_j\), với các biến khác trong mô hình giữ cố định.

- Nếu \(w_j>0\), odds lớp 1 tăng theo \(X_j\).
- Nếu \(w_j<0\), odds lớp 1 giảm theo \(X_j\).
- Nếu \(w_j=0\), odds không đổi theo \(X_j\) trong mô hình.
- Nếu \(\exp(w_j)=1{,}5\), odds cao hơn 50% cho một đơn vị tăng, không có nghĩa xác suất cao hơn 50 điểm phần trăm.

Ví dụ \(w_j=0{,}4\):

\[
\operatorname{OR}=\exp(0{,}4)\approx1{,}492.
\]

Odds lớp 1 tăng khoảng 49,2% cho mỗi đơn vị tăng của đặc trưng, nếu các giả định của mô hình tuyến tính trên log-odds phù hợp. Cách diễn giải này vẫn là **liên hệ có điều kiện**, chưa phải kết luận rằng chủ động tăng đặc trưng sẽ gây ra thay đổi đó.

### 1.3. Odds ratio không phải xác suất ratio

Giả sử xác suất ban đầu là \(p_0\). Odds ban đầu:

\[
o_0=\frac{p_0}{1-p_0}.
\]

Nếu odds ratio là \(r\), odds mới là \(o_1=ro_0\), và xác suất mới:

\[
p_1=\frac{ro_0}{1+ro_0}.
\]

Với cùng \(r=2\):

- Nếu \(p_0=0{,}10\), odds mới gấp đôi, xác suất mới khoảng 0,182.
- Nếu \(p_0=0{,}50\), xác suất mới khoảng 0,667.
- Nếu \(p_0=0{,}80\), xác suất mới khoảng 0,889.

Odds đều tăng gấp đôi nhưng xác suất tăng lần lượt khoảng 8,2; 16,7 và 8,9 điểm phần trăm. Vì vậy, không diễn giải OR là phần trăm thay đổi xác suất. Khi người đọc cần hiểu thay đổi xác suất, nên bổ sung **xác suất dự đoán ở các mức đặc trưng cụ thể** hoặc chênh lệch xác suất biên.

## 2. Diễn giải theo đơn vị, chuẩn hóa và loại biến

### 2.1. Đơn vị đo làm thay đổi cách đọc hệ số

Giả sử `income` đo bằng đồng. Hệ số cho một đồng có thể rất nhỏ và khó đọc. Nếu đổi sang triệu đồng, hệ số đổi theo thang đo nhưng dự đoán của mô hình có thể giữ nguyên nếu chuyển đổi nhất quán.

Nếu \(X_j'=X_j/1000\), một đơn vị \(X_j'\) tương ứng 1.000 đơn vị ban đầu. Hệ số mới là \(w_j'=1000w_j\), sao cho \(w_j'X_j'=w_jX_j\).

Do đó, khi báo cáo cần ghi:

- Đặc trưng đo bằng đơn vị gì.
- Hệ số ứng với một đơn vị hay một độ lệch chuẩn.
- Có log-transform, winsorization hoặc chia tỷ lệ trước khi fit hay không.

### 2.2. Đặc trưng đã chuẩn hóa

Nếu chuẩn hóa:

\[
X_j'=\frac{X_j-\mu_j}{s_j},
\]

với \(\mu_j,s_j\) được tính từ tập train, thì hệ số \(w_j'\) diễn giải cho **một độ lệch chuẩn tăng** của \(X_j\), giữ các biến khác cố định. Đây là cách hữu ích để so sánh độ lớn hệ số giữa các biến có đơn vị khác nhau, nhưng không nên so hệ số chuẩn hóa như thể chúng là mức ảnh hưởng nhân quả.

Khi đánh giá, \(\mu_j,s_j\) phải được fit trên train/fold và áp dụng cho validation/test qua cùng pipeline. Nếu chuẩn hóa trước khi chia dữ liệu, thông tin phân phối của tập đánh giá đã lọt vào bước tiền xử lý.

### 2.3. Biến phân loại và nhóm tham chiếu

Giả sử biến `plan_type` có ba mức `basic`, `standard`, `premium`. Với one-hot encoding và `basic` làm nhóm tham chiếu, mô hình có thể chứa:

\[
\operatorname{logit}(p)
=b+w_1x_1+\beta_sI(\text{standard})
+\beta_pI(\text{premium}).
\]

Khi các biến khác giữ cố định:

- \(\exp(\beta_s)\) là OR của `standard` so với `basic`.
- \(\exp(\beta_p)\) là OR của `premium` so với `basic`.

Đổi nhóm tham chiếu sẽ đổi hệ số được hiển thị, nhưng không đổi xác suất dự đoán nếu mô hình được tham số hóa tương đương. Không diễn giải hệ số của `premium` là so với mọi gói còn lại; nó đang so với **nhóm tham chiếu đã chọn**.

### 2.4. Tương tác giữa các đặc trưng

Nếu mô hình có tương tác:

\[
\operatorname{logit}(p)
=b+\beta_1X_1+\beta_2X_2+\beta_3X_1X_2,
\]

thì độ dốc theo \(X_1\) là:

\[
\frac{\partial\operatorname{logit}(p)}{\partial X_1}
=\beta_1+\beta_3X_2.
\]

Do đó, \(\exp(\beta_1)\) chỉ là OR cho một đơn vị tăng \(X_1\) khi \(X_2=0\). Nếu \(X_2\) không có giá trị 0 mang ý nghĩa thực tế, nên center biến tương tác hoặc báo OR tại những mức \(X_2\) có ý nghĩa.

Trong mô hình không có tương tác, mô hình giả định hệ số của \(X_1\) trên log-odds giống nhau ở mọi mức của biến khác. Đây là giả định về dạng hàm, không phải sự thật tự nhiên. Nếu tác động thay đổi theo nhóm, cần cân nhắc tương tác hoặc biểu diễn phi tuyến và đánh giá trên dữ liệu chưa thấy.

## 3. Hệ số, độ bất định và độ ổn định

### 3.1. Khoảng tin cậy trên thang log-odds và odds ratio

Một ước lượng hệ số không hoàn chỉnh nếu không xét độ bất định. Với ước lượng \(\hat\beta\) và sai số chuẩn \(SE(\hat\beta)\), khoảng tin cậy Wald xấp xỉ 95%:

\[
\hat\beta\pm1{,}96\,SE(\hat\beta).
\]

Đổi sang thang OR bằng cách lấy hàm mũ hai đầu:

\[
\boxed{
\left[
\exp(\hat\beta-1{,}96SE),
\exp(\hat\beta+1{,}96SE)
\right].
}
\]

Ví dụ \(\hat\beta=0{,}4\), \(SE=0{,}15\):

\[
CI_\beta=[0{,}106,\ 0{,}694],
\]

\[
CI_{OR}\approx[1{,}112,\ 2{,}002].
\]

Khoảng OR này không chứa 1 trong xấp xỉ Wald 95%. Điều đó không chứng minh hiệu ứng nhân quả; nó phản ánh độ bất định lấy mẫu theo mô hình thống kê và giả định đã dùng.

### 3.2. p-value không phải xác suất giả thuyết đúng

p-value thường được tính dưới giả thuyết không \(H_0:\beta=0\), theo một mô hình kiểm định. Nó không phải xác suất \(H_0\) đúng, cũng không đo độ lớn hay ý nghĩa thực tiễn của hệ số.

Khi báo cáo, nên có:

- Hệ số và OR.
- Khoảng tin cậy.
- Số quan sát, số sự kiện lớp dương và số tham số.
- Định nghĩa mô hình, cách xử lý missing, regularization và cách lấy mẫu.
- Mức độ quan trọng thực tế, không chỉ dấu sao thống kê.

Với nhiều đặc trưng hoặc nhiều phép kiểm định, nguy cơ phát hiện ngẫu nhiên tăng; cần xác định giả thuyết trước hoặc điều chỉnh phù hợp cho nhiều so sánh.

### 3.3. Đa cộng tuyến và hệ số không ổn định

Nếu hai đặc trưng tương quan mạnh, mô hình khó tách riêng phần liên hệ của từng biến. Hệ số có thể đổi độ lớn hoặc dấu khi thêm/bỏ biến, dù dự đoán tổng thể thay đổi ít. Điều này không nhất thiết có nghĩa dữ liệu “sai”; có thể các biến đang chia sẻ thông tin.

Các dấu hiệu:

- Sai số chuẩn lớn hoặc khoảng tin cậy rộng.
- Hệ số thay đổi mạnh giữa các fold hoặc mẫu bootstrap.
- Dấu hệ số đổi khi thêm một biến liên quan.
- Mô hình dự đoán tương đối ổn nhưng cách diễn giải từng hệ số không ổn định.

Có thể xem ma trận tương quan, VIF trong mô hình tuyến tính thích hợp, thử regularization hoặc gộp biến theo kiến thức miền. Regularization giúp ổn định dự đoán nhưng làm thay đổi ý nghĩa suy luận cổ điển của hệ số; khoảng tin cậy thông thường từ mô hình không phạt không thể áp dụng máy móc cho hệ số L1/L2 đã chọn.

### 3.4. Separation và dữ liệu thưa

Nếu một đặc trưng hoặc tổ hợp đặc trưng phân tách hoàn hảo hai lớp trong mẫu, logistic regression không regularization có thể có hệ số tiến rất lớn về độ lớn (*complete/quasi-complete separation*). Ước lượng MLE hữu hạn có thể không tồn tại hoặc thuật toán báo hội tụ kém.

Category rất hiếm, số sự kiện dương ít so với số hệ số hoặc dữ liệu phân tách gần hoàn hảo đều có thể tạo ước lượng không ổn định. Cần kiểm tra số mẫu/sự kiện theo nhóm, cân nhắc regularization hoặc phương pháp ước lượng phù hợp (ví dụ Firth logistic trong một số tình huống), và báo rõ giới hạn.

## 4. Liên hệ thống kê không tự động là nhân quả

### 4.1. Ba câu hỏi khác nhau

| Câu hỏi | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Dự đoán** | Với dữ liệu hiện có, mô hình dự đoán kết quả của đối tượng mới tốt đến đâu? | Tài khoản nào có nguy cơ rời dịch vụ cao? |
| **Liên hệ thống kê** | Hai biến có thay đổi cùng nhau không, có điều kiện theo các biến trong mô hình? | Tài khoản tham gia đào tạo nhiều có odds đạt chứng nhận cao hơn không? |
| **Nhân quả** | Kết quả sẽ thay đổi ra sao nếu cùng một đối tượng nhận một can thiệp khác? | Nếu cung cấp thêm khóa đào tạo, xác suất đạt chứng nhận có tăng không? |

Một đặc trưng có thể hữu ích cho dự đoán dù không phải nguyên nhân. Ví dụ mã bưu chính có thể dự đoán nhu cầu dịch vụ vì nó đại diện cho nhiều yếu tố khác; thay đổi mã bưu chính không làm nhu cầu thay đổi.

Ngược lại, một nguyên nhân thật có thể có sức dự đoán yếu trong dữ liệu nếu được đo nhiễu, tác động nhỏ hoặc các yếu tố khác chi phối. Vì vậy, feature importance và hệ số logistic không phải bảng xếp hạng nguyên nhân.

### 4.2. Phản thực và hiệu ứng nhân quả

Với một can thiệp \(A\), ký hiệu:

- \(Y(1)\): kết quả tiềm năng nếu đối tượng nhận can thiệp.
- \(Y(0)\): kết quả tiềm năng nếu đối tượng không nhận can thiệp.

Hiệu ứng nhân quả cá thể thường được biểu diễn:

\[
Y(1)-Y(0).
\]

Nhưng tại một thời điểm, mỗi đối tượng chỉ được quan sát dưới một trạng thái can thiệp; ta không đồng thời quan sát cả \(Y(1)\) và \(Y(0)\). Đây là **vấn đề cơ bản của suy luận nhân quả**. Ta cần thiết kế hoặc giả định để ước lượng hiệu ứng trung bình như:

\[
ATE=E[Y(1)-Y(0)].
\]

Hệ số logistic từ dữ liệu quan sát chỉ trở thành ước lượng cho một hiệu ứng nhân quả cụ thể nếu định nghĩa can thiệp, quần thể, kết quả, thời điểm và các giả định nhận dạng phù hợp.

### 4.3. Mô hình dự đoán không phải mô hình nhân quả

Mục tiêu dự đoán là giảm lỗi trên dữ liệu tương lai. Thuật toán có thể tận dụng mọi tín hiệu dự đoán hợp lệ tại thời điểm sử dụng, kể cả proxy. Mục tiêu nhân quả là ước lượng kết quả dưới can thiệp; một biến dự đoán tốt chưa chắc nên được điều chỉnh trong mô hình nhân quả.

Ví dụ, nếu muốn ước lượng tác động của một chương trình đào tạo, việc điều chỉnh một biến được tạo ra **sau khi tham gia chương trình** có thể loại bỏ một phần tác động cần đo hoặc tạo sai lệch. Chọn biến chỉ theo tương quan với nhãn có thể làm hỏng thiết kế nhân quả.

## 5. Biến gây nhiễu: vì sao hệ số thay đổi sau điều chỉnh?

### 5.1. Confounding là gì?

Một biến \(C\) là biến gây nhiễu tiềm năng khi nó:

1. Liên quan đến việc đối tượng nhận can thiệp \(A\).
2. Là nguyên nhân chung hoặc liên quan nhân quả đến kết quả \(Y\).
3. Không phải biến trung gian nằm trên đường tác động mà ta muốn giữ trong tổng hiệu ứng.

Ví dụ: muốn đánh giá việc tham gia khóa đào tạo \(A\) có làm tăng khả năng đạt chứng nhận \(Y\) hay không. Năng lực ban đầu \(C\) có thể làm người học dễ tham gia khóa đào tạo hơn và cũng làm họ dễ đạt chứng nhận hơn.

Sơ đồ giả định:

~~~mermaid
flowchart LR
  C["Năng lực ban đầu (C)"] --> A["Tham gia đào tạo (A)"]
  C --> Y["Đạt chứng nhận (Y)"]
  A --> Y
~~~

Nếu bỏ \(C\), liên hệ giữa \(A\) và \(Y\) có thể trộn lẫn hiệu ứng của đào tạo với khác biệt năng lực ban đầu. Điều chỉnh \(C\) có thể giúp chặn đường backdoor trong sơ đồ giả định, nhưng chỉ khi sơ đồ và các biến đo được phản ánh đúng cấu trúc nhân quả.

### 5.2. Ví dụ Simpson: tỷ lệ tổng có thể đánh lừa

Giả sử một chương trình hỗ trợ có tỷ lệ hoàn thành cao hơn ở cả nhóm nhiệm vụ dễ và khó, nhưng chương trình đó nhận phần lớn nhiệm vụ khó:

| Độ khó | Chương trình A | Tỷ lệ A | Chương trình B | Tỷ lệ B |
| --- | ---: | ---: | ---: | ---: |
| Dễ | 90/100 | 90% | 19/20 | 95% |
| Khó | 1/10 | 10% | 18/80 | 22,5% |
| **Tổng** | **91/110** | **82,7%** | **37/100** | **37%** |

Trong từng tầng, B cao hơn A; tổng thể, B thấp hơn vì phân bổ nhiệm vụ khó khác nhau. Đây là ví dụ đảo chiều kiểu Simpson. Phân tầng giúp thấy khác biệt phân bổ, nhưng để kết luận tác động nhân quả còn cần xác định độ khó có thật sự là biến gây nhiễu, đo đủ các yếu tố liên quan và đáp ứng các giả định khác.

### 5.3. Không phải cứ thêm nhiều biến là tốt hơn

Điều chỉnh biến không phù hợp có thể tạo sai lệch:

- Không điều chỉnh biến gây nhiễu quan trọng có thể để lại confounding.
- Điều chỉnh biến trung gian có thể chặn một phần tổng hiệu ứng.
- Điều chỉnh collider có thể mở một đường liên hệ giả.
- Điều chỉnh biến sau can thiệp có thể gây overadjustment hoặc leakage nhân quả.

Vì vậy, không nên chọn tập biến điều chỉnh chỉ bằng p-value, stepwise selection hoặc tương quan với nhãn. Cần định nghĩa câu hỏi nhân quả và sơ đồ quan hệ trước.

## 6. Mediator, collider và biến sau can thiệp

### 6.1. Biến trung gian (mediator)

Giả sử chương trình đào tạo \(A\) cải thiện kỹ năng \(M\), rồi kỹ năng giúp đạt chứng nhận \(Y\):

~~~mermaid
flowchart LR
  A["Đào tạo (A)"] --> M["Kỹ năng sau đào tạo (M)"]
  M --> Y["Kết quả (Y)"]
  A --> Y
~~~

Nếu câu hỏi là **tổng hiệu ứng** của đào tạo, điều chỉnh kỹ năng sau đào tạo có thể loại bỏ đường \(A\to M\to Y\), khiến hệ số còn lại gần với một dạng hiệu ứng trực tiếp có điều kiện chứ không còn là tổng hiệu ứng. Muốn ước lượng hiệu ứng trực tiếp cần định nghĩa rõ loại hiệu ứng và giả định bổ sung.

### 6.2. Collider (biến va chạm)

Giả sử cả đào tạo \(A\) và động lực cá nhân \(U\) đều ảnh hưởng việc được chọn vào nhóm theo dõi \(S\):

~~~mermaid
flowchart LR
  A["Đào tạo (A)"] --> S["Được chọn vào mẫu (S)"]
  U["Động lực (U)"] --> S
  U --> Y["Kết quả (Y)"]
~~~

\(S\) là collider trên đường \(A\to S\leftarrow U\). Nếu chỉ phân tích những người được chọn (\(S=1\)), ta có thể tạo liên hệ giữa \(A\) và \(U\) dù trước đó chúng không liên hệ; vì \(U\) ảnh hưởng \(Y\), liên hệ giả có thể xuất hiện giữa \(A\) và \(Y\).

Đây là lý do dữ liệu chỉ gồm người đã được duyệt, đã mua hàng hoặc đã hoàn tất quy trình có thể tạo selection bias. Thêm biến “được chọn” vào hồi quy không phải lúc nào cũng sửa sai lệch; đôi khi chính việc điều kiện hóa trên nó gây sai lệch.

### 6.3. Biến sau can thiệp (post-treatment variable)

Nếu \(A\) là can thiệp, bất kỳ biến nào được đo sau \(A\) cần được xem xét kỹ:

- Nó có phải mediator?
- Nó có bị ảnh hưởng bởi cả can thiệp và yếu tố không đo được?
- Nó có được xác định sau khi kết quả bắt đầu xảy ra không?
- Nó có được dùng để chọn mẫu hoặc quyết định ai có nhãn không?

Ví dụ, khi đánh giá tác động của chương trình nhắc thanh toán lên việc trả đúng hạn, số lần khách mở ứng dụng **sau khi nhận nhắc nhở** có thể là mediator. Điều chỉnh nó trong mô hình tổng hiệu ứng có thể loại bỏ một phần cơ chế mà chương trình tạo ra.

## 7. Odds ratio có điều kiện và odds ratio biên

Trong logistic regression, hệ số thường biểu diễn OR có điều kiện theo các biến được đưa vào mô hình. Ngay cả khi không có confounding, OR có điều kiện và OR biên (không điều kiện theo biến phân tầng) có thể khác nhau. Tính chất này gọi là **non-collapsibility của odds ratio**.

Điều đó có nghĩa:

- OR thay đổi sau khi thêm một biến vào mô hình không tự chứng minh biến mới là confounder.
- Khác biệt giữa hệ số logistic thô và hệ số đã điều chỉnh có thể đến từ confounding, non-collapsibility, sai dạng mô hình hoặc nhiều nguyên nhân cùng lúc.
- Không nên đánh giá confounding chỉ bằng quy tắc “hệ số đổi hơn 10% khi thêm biến”.

### 7.1. Vì sao cần phân biệt?

Giả sử muốn báo cáo tác động của một can thiệp cho toàn bộ quần thể. Một OR có điều kiện trả lời câu hỏi so sánh odds giữa hai trạng thái can thiệp **ở cùng giá trị các biến điều chỉnh**. Một OR biên so sánh odds của xác suất đã lấy trung bình theo phân phối quần thể. Hai đại lượng có định nghĩa khác nhau nên không nhất thiết bằng nhau.

Nếu mục tiêu là truyền đạt tác động tuyệt đối dễ hiểu, có thể báo thêm:

- Xác suất dự đoán đã chuẩn hóa dưới \(A=1\).
- Xác suất dự đoán đã chuẩn hóa dưới \(A=0\).
- Chênh lệch nguy cơ (*risk difference*).
- Tỷ số nguy cơ (*risk ratio*), khi phù hợp.

Các đại lượng chuẩn hóa vẫn cần giả định nhận dạng nhân quả nếu được gọi là hiệu ứng nhân quả. Chỉ thay cách trình bày không khắc phục được confounding.

## 8. Khi nào có thể diễn giải nhân quả?

### 8.1. Thử nghiệm ngẫu nhiên

Trong thử nghiệm ngẫu nhiên có thiết kế phù hợp, việc phân bổ can thiệp độc lập với các yếu tố nền theo kỳ vọng. Điều này giúp cân bằng confounder đã đo và chưa đo giữa các nhóm, dù sai lệch vẫn có thể xuất hiện do mất theo dõi, không tuân thủ, đo lường sai hoặc can thiệp chéo.

Một quy trình cơ bản:

1. Xác định quần thể, can thiệp, đối chứng, kết quả và thời gian theo dõi.
2. Phân bổ ngẫu nhiên theo quy trình đã định.
3. Định nghĩa estimand (ví dụ intention-to-treat).
4. Đo kết quả theo cùng quy tắc giữa các nhóm.
5. Phân tích theo kế hoạch, báo hiệu ứng và khoảng tin cậy.

Randomization hỗ trợ nhận dạng nhân quả nhưng không tự giải quyết mọi vấn đề triển khai hoặc tuân thủ.

### 8.2. Dữ liệu quan sát

Với dữ liệu quan sát, một số phương pháp thường dùng:

- **Adjustment/regression:** điều chỉnh tập confounder đã xác định.
- **Propensity score:** mô hình hóa xác suất nhận can thiệp theo biến nền; dùng matching, weighting hoặc stratification tùy thiết kế.
- **Inverse probability weighting:** xây trọng số để tạo quần thể giả định cân bằng theo confounder đã đo.
- **G-computation/standardization:** dự đoán kết quả dưới từng trạng thái can thiệp rồi lấy trung bình theo quần thể mục tiêu.
- **Difference-in-differences, instrumental variables, regression discontinuity:** dùng khi thiết kế và giả định riêng của từng phương pháp phù hợp.

Không phương pháp nào tự động biến dữ liệu quan sát thành thử nghiệm. Phải nêu giả định, kiểm tra độ nhạy và giải thích giới hạn.

### 8.3. Các giả định nhận dạng thường gặp

Đối với nhiều phương pháp nhân quả quan sát, cần xem xét:

1. **Consistency:** can thiệp được định nghĩa đủ rõ; kết quả quan sát phù hợp với kết quả tiềm năng ở trạng thái can thiệp thực tế.
2. **Conditional exchangeability / no unmeasured confounding:** sau khi điều kiện hóa trên tập confounder đã đo, trạng thái can thiệp độc lập với kết quả tiềm năng.
3. **Positivity:** trong mỗi nhóm covariate thuộc quần thể mục tiêu, có xác suất nhận từng trạng thái can thiệp cần so sánh.
4. **Correct measurement/modeling:** biến, thời gian, nhãn và mô hình được đo/đặc tả đủ phù hợp; cần kiểm tra độ nhạy với sai mô hình.
5. **No problematic interference:** can thiệp của một đối tượng không ảnh hưởng kết quả của đối tượng khác, hoặc sự phụ thuộc đó được mô hình hóa.

Nếu một nhóm gần như luôn nhận can thiệp và nhóm khác gần như không bao giờ nhận, thiếu overlap có thể khiến ước lượng dựa vào ngoại suy. Nếu confounder quan trọng không được đo, regression hoặc propensity score không thể tự loại bỏ nó.

### 8.4. Hệ số logistic có thể là một phần của phân tích nhân quả, không phải toàn bộ thiết kế

Logistic regression có thể được dùng để:

- Ước lượng OR có điều kiện sau khi xác định tập điều chỉnh phù hợp.
- Mô hình hóa kết quả trong g-computation.
- Mô hình hóa propensity score.
- Phân tích kết quả nhị phân trong một thử nghiệm.

Nhưng việc dùng logistic regression không tự bảo đảm mô hình đang ước lượng hiệu ứng nhân quả. **Câu hỏi nghiên cứu, thiết kế, cách chọn biến và giả định nhận dạng** mới quyết định ý nghĩa của hệ số.

## 9. Ví dụ Python: biến gây nhiễu trong dữ liệu giả lập

Ta tạo một ví dụ về chương trình đào tạo:

- `ability`: năng lực ban đầu, ảnh hưởng khả năng tham gia và khả năng đạt chứng nhận.
- `training`: có tham gia đào tạo hay không.
- `passed`: có đạt chứng nhận hay không.

Trong cơ chế giả lập, đào tạo có tác động lên kết quả và năng lực ban đầu là nguyên nhân chung của việc tham gia và kết quả. Mô hình thô chỉ dùng `training`; mô hình điều chỉnh thêm `ability`. Dữ liệu này được tạo từ một cơ chế đã biết để minh họa, nhưng trong dữ liệu thật ta thường không biết đầy đủ cơ chế như vậy.

### 9.1. Tạo dữ liệu và fit hai mô hình

~~~python
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

rng = np.random.default_rng(42)
n = 8000

def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))

# Năng lực ban đầu là biến nền, có trước khi quyết định tham gia.
ability = rng.normal(0, 1, size=n)

# Người có năng lực ban đầu cao có xác suất tham gia cao hơn.
p_training = sigmoid(-0.2 + 0.9 * ability)
training = rng.binomial(1, p_training)

# Cả đào tạo và năng lực ban đầu đều liên hệ với kết quả.
p_pass = sigmoid(-0.4 + 0.55 * training + 1.0 * ability)
passed = rng.binomial(1, p_pass)

df = pd.DataFrame({
    "ability": ability,
    "training": training,
    "passed": passed,
})

# Mô hình thô: chưa điều chỉnh năng lực ban đầu.
model_crude = smf.logit(
    "passed ~ training", data=df
).fit(disp=False)

# Mô hình điều chỉnh: đưa năng lực ban đầu vào.
model_adjusted = smf.logit(
    "passed ~ training + ability", data=df
).fit(disp=False)

print(model_crude.summary())
print(model_adjusted.summary())
~~~

### 9.2. Đọc hệ số dưới dạng odds ratio

~~~python
def report_training_or(model, name):
    beta = model.params["training"]
    ci_low, ci_high = model.conf_int().loc["training"]
    return {
        "model": name,
        "beta_log_odds": beta,
        "odds_ratio": np.exp(beta),
        "or_ci_low": np.exp(ci_low),
        "or_ci_high": np.exp(ci_high),
    }

report = pd.DataFrame([
    report_training_or(model_crude, "crude"),
    report_training_or(model_adjusted, "adjusted"),
])
print(report.round(3))
~~~

Mô hình thô mô tả liên hệ giữa đào tạo và kết quả khi không điều kiện hóa theo năng lực. Mô hình điều chỉnh mô tả OR của đào tạo **ở cùng mức năng lực ban đầu** theo dạng hàm đã chỉ định. Trong dữ liệu giả lập này, năng lực được tạo ra là confounder nên điều chỉnh có ý nghĩa theo cơ chế sinh dữ liệu. Với dữ liệu quan sát thực tế, không thể biết điều đó chỉ bằng cách nhìn hệ số trước/sau.

Ngoài ra, OR thô và OR điều chỉnh có thể khác nhau một phần do non-collapsibility, ngay cả khi không có confounding. Không diễn giải toàn bộ mức thay đổi của hệ số là “phần confounding đã được loại bỏ”.

### 9.3. Chuẩn hóa xác suất theo quần thể giả định

Nếu các giả định nhân quả được chấp nhận, có thể dùng mô hình kết quả để dự đoán xác suất cho cùng phân phối năng lực dưới hai trạng thái can thiệp:

~~~python
df_if_trained = df.copy()
df_if_untrained = df.copy()
df_if_trained["training"] = 1
df_if_untrained["training"] = 0

mean_p1 = model_adjusted.predict(df_if_trained).mean()
mean_p0 = model_adjusted.predict(df_if_untrained).mean()
standardized_risk_difference = mean_p1 - mean_p0

print("Standardized P(Y=1 | set training=1):", round(mean_p1, 3))
print("Standardized P(Y=1 | set training=0):", round(mean_p0, 3))
print("Standardized risk difference:",
      round(standardized_risk_difference, 3))
~~~

Đây là minh họa **g-computation/standardization**: đặt can thiệp ở hai trạng thái cho từng dòng, dự đoán theo cùng phân phối covariate rồi lấy trung bình. Trong dữ liệu giả lập, ta biết năng lực ban đầu đã được đưa vào cơ chế sinh. Với dữ liệu thật, chênh lệch này chỉ có diễn giải nhân quả nếu đáp ứng consistency, exchangeability, positivity, đo lường và đặc tả mô hình phù hợp. Đoạn mã không tự kiểm chứng các giả định đó.

## 10. Quy trình diễn giải hệ số có trách nhiệm

Trước khi viết một kết luận, hãy đi qua các bước:

1. **Xác định mục tiêu:** dự đoán, mô tả liên hệ hay ước lượng tác động của một can thiệp?
2. **Định nghĩa biến:** nhãn, thời điểm, đơn vị, nhóm tham chiếu và cửa sổ quan sát có rõ không?
3. **Đọc mô hình:** hệ số là log-odds có điều kiện theo những biến nào? Có tương tác, spline, chuẩn hóa hoặc regularization không?
4. **Báo bất định:** hệ số, OR, khoảng tin cậy, số mẫu/sự kiện và độ ổn định qua fold.
5. **Kiểm tra cấu trúc nhân quả:** confounder, mediator, collider, biến sau can thiệp và cơ chế chọn mẫu có được cân nhắc không?
6. **Kiểm tra dạng mô hình:** logit có tuyến tính theo biến liên tục không? Có separation, đa cộng tuyến hoặc thiếu overlap không?
7. **Chọn cách trình bày:** OR có điều kiện, xác suất dự đoán, chênh lệch xác suất hay một estimand nhân quả được định nghĩa rõ?
8. **Viết giới hạn:** nêu rõ biến chưa đo, sai lệch chọn mẫu, khả năng tổng quát hóa và giả định cần thiết.

### 10.1. Mẫu câu diễn giải

**Diễn giải liên hệ thống kê:**

> Trong mô hình logistic đã điều chỉnh theo tuổi tài khoản và loại gói, một đơn vị tăng của số giờ sử dụng liên hệ với odds thuộc lớp 1 cao hơn khoảng X lần (OR = X; KTC 95%: L–U), giữ các biến trong mô hình không đổi. Kết quả mô tả liên hệ có điều kiện trong dữ liệu phân tích; không tự chứng minh số giờ sử dụng gây ra thay đổi kết quả.

**Diễn giải nhân quả khi thiết kế hỗ trợ:**

> Theo estimand đã xác định, ước lượng hiệu ứng của việc được phân bổ can thiệp lên kết quả trong quần thể mục tiêu là ... Phân tích dựa trên thiết kế/phương pháp ..., với các giả định ...; kết quả cần được diễn giải trong phạm vi các giả định và giới hạn đã nêu.

Không dùng mẫu câu thứ hai nếu chỉ có một hồi quy logistic quan sát và chưa có lập luận nhận dạng nhân quả.

## 11. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Nói hệ số 0,4 nghĩa xác suất tăng 40% | Hệ số nằm trên thang log-odds. | Đổi thành OR \(e^{0,4}\), rồi tính xác suất ở mức nền cụ thể nếu cần. |
| Gọi OR là risk ratio | Odds và risk khác nhau, đặc biệt khi kết quả phổ biến. | Ghi rõ odds ratio; báo risk difference/risk ratio khi cần. |
| Nói “giữ mọi thứ khác không đổi” như thể đã loại mọi confounder | Chỉ giữ các biến có trong mô hình, còn biến không đo vẫn có thể gây nhiễu. | Ghi rõ tập biến điều chỉnh và giới hạn dữ liệu. |
| Thấy hệ số giảm sau điều chỉnh rồi kết luận đã loại confounding | Có thể do non-collapsibility, sai dạng mô hình hoặc selection. | Xác định DAG và estimand; không dùng thay đổi hệ số làm tiêu chuẩn duy nhất. |
| Điều chỉnh tất cả biến có sẵn | Có thể điều chỉnh mediator/collider hoặc biến sau can thiệp. | Chọn tập điều chỉnh theo câu hỏi nhân quả và cấu trúc thời gian. |
| Xem p-value nhỏ là bằng chứng nhân quả | p-value không giải quyết confounding hoặc sai lệch thiết kế. | Phân biệt suy luận thống kê và nhận dạng nhân quả. |
| Bỏ qua đơn vị và nhóm tham chiếu | OR bị diễn giải sai đối tượng so sánh. | Ghi rõ mỗi đơn vị tăng và nhóm tham chiếu. |
| Báo OR nhưng không báo khoảng tin cậy | Che giấu độ bất định. | Báo estimate, CI, số mẫu/sự kiện và độ ổn định. |
| Dùng biến sau kết quả để giải thích kết quả trước đó | Có thể leakage hoặc post-treatment bias. | Kiểm tra event time, availability time và thứ tự nhân quả. |

## 12. Bài tập tự luyện

### Đề bài

**Bài 1 — Diễn giải hệ số.** Logistic regression có hệ số của `age` là \(0{,}25\). Tính OR cho một năm tăng thêm. Diễn giải đúng bằng một câu, giữ các biến khác không đổi.

**Bài 2 — OR và xác suất.** Một nhóm có xác suất nền 0,20. Một đặc trưng làm odds nhân 2. Tính xác suất mới. Vì sao không phải 0,40?

**Bài 3 — Biến phân loại.** Mô hình dùng `basic` làm nhóm tham chiếu, hệ số `premium` là \(-0{,}3\). Tính OR của `premium` so với `basic`. Nếu đổi nhóm tham chiếu, giá trị hệ số hiển thị có giữ nguyên không?

**Bài 4 — Tương tác.** Mô hình có \(\operatorname{logit}(p)=b+0{,}4A+0{,}2B+0{,}5AB\). OR của A khi \(B=0\) là bao nhiêu? Khi \(B=1\) là bao nhiêu?

**Bài 5 — Confounding.** Năng lực ban đầu ảnh hưởng cả việc tham gia khóa đào tạo và khả năng đạt chứng nhận. Nếu hồi quy kết quả theo đào tạo mà bỏ năng lực, hệ số đào tạo có thể bị ảnh hưởng thế nào? Vẽ sơ đồ nhân quả đơn giản.

**Bài 6 — Mediator hay confounder?** Khi đánh giá tổng tác động của khóa đào tạo, kỹ năng đo sau khóa học có thể là mediator. Vì sao điều chỉnh kỹ năng có thể làm thay đổi câu hỏi đang ước lượng?

**Bài 7 — Collider.** Việc được chọn vào mẫu phụ thuộc cả trạng thái điều trị và động lực cá nhân; động lực cũng ảnh hưởng kết quả. Vì sao chỉ phân tích người được chọn có thể tạo sai lệch?

**Bài 8 — Non-collapsibility.** Hệ số OR thô khác OR điều chỉnh. Vì sao không thể kết luận toàn bộ khác biệt là confounding?

**Bài 9 — Causal claim.** Một mô hình logistic quan sát cho OR = 1,8 giữa việc dùng ứng dụng và khả năng hoàn thành nhiệm vụ. Có thể kết luận bật ứng dụng làm tăng khả năng hoàn thành không? Nêu ít nhất ba thông tin còn thiếu.

**Bài 10 — Chọn cách báo cáo.** Người quản lý muốn biết chương trình làm xác suất hoàn thành tăng bao nhiêu điểm phần trăm. Chỉ báo OR có đủ không? Hãy đề xuất đại lượng bổ sung và điều kiện diễn giải.

### Gợi ý đối chiếu

1. \(OR=e^{0,25}\approx1,284\). Mỗi năm tuổi tăng thêm liên hệ với odds lớp 1 cao hơn khoảng 28,4%, giữ các biến khác trong mô hình không đổi; không diễn giải là xác suất tăng 28,4%.
2. Odds nền \(=0,2/0,8=0,25\); odds mới \(=0,5\); xác suất mới \(=0,5/(1+0,5)=0,333\). OR nhân odds, không nhân trực tiếp xác suất.
3. \(OR=e^{-0,3}\approx0,741\), tức odds của `premium` thấp hơn khoảng 25,9% so với `basic`, có điều kiện theo biến khác. Đổi nhóm tham chiếu làm thay hệ số biểu diễn; dự đoán tương đương nếu tham số hóa nhất quán.
4. Khi \(B=0\), hệ số hiệu dụng của A là \(0,4\), OR \(=e^{0,4}\approx1,492\). Khi \(B=1\), hệ số là \(0,4+0,5=0,9\), OR \(=e^{0,9}\approx2,460\).
5. Năng lực là nguyên nhân chung của đào tạo và kết quả; bỏ nó có thể trộn lẫn liên hệ do năng lực với liên hệ của đào tạo. Sơ đồ: năng lực \(\to\) đào tạo; năng lực \(\to\) đạt; đào tạo \(\to\) đạt.
6. Kỹ năng sau đào tạo nằm trên đường tác động đào tạo \(\to\) kỹ năng \(\to\) kết quả. Điều chỉnh nó có thể chặn một phần tổng hiệu ứng; hệ số còn lại không còn trả lời cùng câu hỏi tổng hiệu ứng.
7. Điều kiện hóa trên collider “được chọn” có thể tạo liên hệ giữa điều trị và động lực, dù ban đầu độc lập; động lực ảnh hưởng kết quả nên liên hệ giả xuất hiện giữa điều trị và kết quả.
8. OR là non-collapsible: OR có điều kiện và OR biên có thể khác ngay cả khi không có confounding. Cần xác định estimand và cấu trúc nhân quả, không chỉ so hệ số trước/sau.
9. Chưa thể kết luận nhân quả. Cần biết thiết kế phân bổ, confounder đã đo/chưa đo, thời điểm đo, cách chọn mẫu, positivity/overlap, định nghĩa can thiệp và kết quả, sai lệch mất theo dõi và mô hình có phù hợp không.
10. OR không trực tiếp cho biết tăng bao nhiêu điểm phần trăm. Có thể báo xác suất chuẩn hóa dưới can thiệp/đối chứng và risk difference; gọi là hiệu ứng nhân quả chỉ khi thiết kế và giả định nhận dạng phù hợp.

## Ghi nhớ

- Hệ số logistic là thay đổi **log-odds có điều kiện**; \(\exp(\beta)\) là odds ratio, không phải phần trăm thay đổi xác suất.
- Cách diễn giải phụ thuộc đơn vị, chuẩn hóa, nhóm tham chiếu và tương tác; phải nêu rõ “mỗi đơn vị tăng” và “giữ biến nào cố định”.
- Khoảng tin cậy, cỡ mẫu, đa cộng tuyến, separation và độ ổn định cần được xem cùng hệ số; p-value nhỏ không chứng minh quan hệ nhân quả.
- **Dự đoán, liên hệ thống kê và nhân quả là ba câu hỏi khác nhau.** Hệ số logistic từ dữ liệu quan sát mặc định chỉ mô tả liên hệ theo mô hình.
- Confounder, mediator, collider, biến sau can thiệp và selection bias có thể làm việc điều chỉnh biến thay đổi ý nghĩa hoặc tạo sai lệch.
- Muốn diễn giải nhân quả cần estimand rõ, thiết kế phù hợp và giả định nhận dạng được bảo vệ; hồi quy logistic chỉ là một thành phần của phân tích.
