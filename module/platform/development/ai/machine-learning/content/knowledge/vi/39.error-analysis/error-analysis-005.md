# So sánh mẫu được mô hình này dự đoán đúng nhưng mô hình khác dự đoán sai

## Mục tiêu học tập

Khi hai mô hình được đánh giá trên cùng một tập dữ liệu, chỉ so sánh accuracy hoặc F1 tổng hợp chưa cho biết chúng khác nhau ở những mẫu nào. Một mô hình có thể sửa được nhiều lỗi của mô hình kia nhưng cũng tạo ra một nhóm lỗi mới. Phân tích các mẫu bất đồng giúp tìm ra phần dữ liệu mà mỗi mô hình xử lý tốt, nhận diện nguyên nhân lỗi và quyết định có nên kết hợp, thay thế hoặc cải tiến mô hình.

Sau bài học, bạn có thể:

1. Thiết kế phép so sánh ghép cặp (paired comparison) trên cùng các mẫu đánh giá.
2. Phân loại mẫu thành bốn nhóm: cả hai đúng, chỉ A đúng, chỉ B đúng và cả hai sai.
3. Đo mức độ bổ sung giữa hai mô hình qua các lỗi riêng và lỗi chung.
4. Dùng kiểm định McNemar để kiểm tra chênh lệch tỷ lệ dự đoán đúng trong phân loại.
5. Dùng paired bootstrap để ước lượng khoảng tin cậy của chênh lệch accuracy, F1 hoặc metric khác.
6. Trích xuất và rà soát các mẫu bất đồng để tìm nguyên nhân lỗi.
7. Phân tích lỗi theo lớp, nhóm đối tượng, nguồn dữ liệu, thời gian và độ tin cậy dự đoán.
8. Phân biệt khác biệt có ý nghĩa thống kê với khác biệt có ý nghĩa nghiệp vụ.
9. Tránh leakage, chọn lọc ví dụ và kết luận quá mức từ tập test.
10. Mở rộng cách phân tích ghép cặp sang bài toán hồi quy bằng sai số theo từng mẫu.

Bài thuộc chương **Phân tích sai số** trong module **AI_MACHINE_LEARNING**. Phân tích sai số giúp hiểu mô hình đang thất bại ở đâu, vì sao thất bại và thay đổi nào có khả năng cải thiện khả năng khái quát hóa. So sánh các mẫu được mô hình này dự đoán đúng nhưng mô hình khác dự đoán sai là một cách trực tiếp để phát hiện điểm mạnh, điểm yếu và tính bổ sung giữa các mô hình.

## 1. Vì sao cần so sánh theo từng mẫu?

Giả sử mô hình A đạt accuracy 86% và mô hình B đạt 84% trên cùng 1.000 mẫu. Hai con số cho biết A đúng nhiều hơn 20 mẫu, nhưng chưa cho biết:

- A sửa được bao nhiêu lỗi mà B mắc phải?
- B sửa được bao nhiêu lỗi mà A mắc phải?
- Hai mô hình thường cùng đúng hay cùng sai?
- Những mẫu chỉ một mô hình làm đúng có điểm chung nào?
- Chênh lệch đến từ lớp nào, nhóm nào hoặc loại dữ liệu nào?

Hai mô hình có thể có accuracy gần nhau nhưng dự đoán khác nhau trên nhiều mẫu. Ngược lại, một mô hình có accuracy cao hơn có thể chỉ sửa được một số ít trường hợp mà không làm thay đổi nhiều hành vi còn lại.

Phân tích theo từng mẫu bổ sung góc nhìn cho metric tổng hợp. Nó giúp trả lời câu hỏi về **mức độ bổ sung (complementarity)** giữa hai mô hình: mô hình B có giải quyết được một nhóm lỗi mà A thường mắc phải hay không?

### 1.1. Điều kiện để so sánh công bằng

Hai mô hình cần được đánh giá trên:

- Cùng các đối tượng hoặc mẫu dữ liệu.
- Cùng nhãn thực tế và cùng định nghĩa target.
- Cùng quy tắc tiền xử lý dữ liệu đầu vào.
- Cùng phạm vi lớp và cùng quy tắc tính metric.
- Cùng thời điểm hoặc cùng cửa sổ dữ liệu nếu có yếu tố thời gian.

Nếu A được đánh giá trên tập dễ hơn B, số mẫu đúng/sai không còn là so sánh ghép cặp. Khi hai tập không trùng nhau, hãy tạo một tập đối chiếu chung hợp lệ; không được ghép các dòng chỉ dựa trên vị trí nếu ID không tương ứng.

### 1.2. Cần chốt mô hình và quy tắc dự đoán

Trước khi phân tích, cần cố định:

- Phiên bản mô hình A và B.
- Preprocessing và feature pipeline.
- Ngưỡng phân loại (threshold), nếu có.
- Cách xử lý lớp thiếu hoặc nhãn không hợp lệ.
- Tập dữ liệu dùng để phân tích.

Nếu threshold của mỗi mô hình được chọn riêng, phải chọn trên validation theo cùng quy trình đã định. Không chọn threshold bằng cách thử nhiều giá trị trên test rồi dùng chính test để kết luận mô hình nào tốt hơn.

## 2. Bốn nhóm kết quả khi so sánh hai mô hình

Với bài toán phân loại, định nghĩa:

- A đúng nếu dự đoán của A bằng nhãn thực tế.
- B đúng nếu dự đoán của B bằng nhãn thực tế.

Mỗi mẫu thuộc đúng một trong bốn nhóm:

| Nhóm | Mô hình A | Mô hình B | Ý nghĩa |
| --- | --- | --- | --- |
| Both correct | Đúng | Đúng | Hai mô hình cùng xử lý tốt mẫu |
| A-only correct | Đúng | Sai | A sửa được trường hợp B mắc lỗi |
| B-only correct | Sai | Đúng | B sửa được trường hợp A mắc lỗi |
| Both wrong | Sai | Sai | Cả hai đều thất bại trên mẫu |

Ký hiệu số lượng:

- \(n_{11}\): cả A và B đều đúng.
- \(n_{10}\): A đúng, B sai.
- \(n_{01}\): A sai, B đúng.
- \(n_{00}\): cả A và B đều sai.

Tổng số mẫu:

\[
N=n_{11}+n_{10}+n_{01}+n_{00}.
\]

### 2.1. Bảng ghép cặp

Có thể biểu diễn bằng bảng 2 × 2:

|  | B đúng | B sai | Tổng |
| --- | ---: | ---: | ---: |
| A đúng | \(n_{11}\) | \(n_{10}\) | \(n_{11}+n_{10}\) |
| A sai | \(n_{01}\) | \(n_{00}\) | \(n_{01}+n_{00}\) |
| Tổng | \(n_{11}+n_{01}\) | \(n_{10}+n_{00}\) | N |

Accuracy của A:

\[
\operatorname{Acc}_A=
\frac{n_{11}+n_{10}}{N}.
\]

Accuracy của B:

\[
\operatorname{Acc}_B=
\frac{n_{11}+n_{01}}{N}.
\]

Chênh lệch accuracy (A trừ B):

\[
\boxed{
\Delta_{\text{Acc}}=
\operatorname{Acc}_A-\operatorname{Acc}_B
=\frac{n_{10}-n_{01}}{N}.
}
\]

Hai nhóm cùng đúng và cùng sai đóng góp như nhau vào accuracy của cả hai, nên triệt tiêu khi lấy hiệu. Chênh lệch chỉ phụ thuộc hai nhóm bất đồng.

### 2.2. Ví dụ tính tay

Giả sử hai mô hình được đánh giá trên cùng 100 mẫu:

| Nhóm | Số mẫu |
| --- | ---: |
| Cả hai đúng (\(n_{11}\)) | 70 |
| Chỉ A đúng (\(n_{10}\)) | 12 |
| Chỉ B đúng (\(n_{01}\)) | 5 |
| Cả hai sai (\(n_{00}\)) | 13 |
| Tổng | 100 |

Accuracy của A:

\[
\operatorname{Acc}_A=\frac{70+12}{100}=0,82.
\]

Accuracy của B:

\[
\operatorname{Acc}_B=\frac{70+5}{100}=0,75.
\]

Chênh lệch:

\[
\Delta_{\text{Acc}}=0,82-0,75=0,07.
\]

A cao hơn B 7 điểm phần trăm trên tập đánh giá này.

Tuy nhiên, nhìn vào hai nhóm bất đồng cho thấy A đúng thêm 12 mẫu, còn B cũng đúng được 5 mẫu mà A sai. Vì vậy B vẫn có hành vi hữu ích trên một số trường hợp, dù accuracy tổng thể thấp hơn.

### 2.3. Mức độ bổ sung và mức độ trùng lỗi

Tỷ lệ mẫu bất đồng:

\[
\operatorname{DisagreementRate}
=\frac{n_{10}+n_{01}}{N}.
\]

Trong ví dụ:

\[
\frac{12+5}{100}=0,17.
\]

Hai mô hình bất đồng về trạng thái đúng/sai trên 17% số mẫu.

Tỷ lệ lỗi chung trên toàn bộ dữ liệu:

\[
\operatorname{JointErrorRate}=\frac{n_{00}}{N}.
\]

Trong ví dụ, cả hai cùng sai trên 13% số mẫu.

Có thể định nghĩa Jaccard giữa hai tập lỗi:

\[
J(E_A,E_B)=
\frac{|E_A\cap E_B|}{|E_A\cup E_B|}
=\frac{n_{00}}{n_{10}+n_{01}+n_{00}}.
\]

Với ví dụ:

\[
J=\frac{13}{12+5+13}=\frac{13}{30}\approx0,433.
\]

Jaccard cao nghĩa là hai mô hình có nhiều lỗi chung hơn trong hợp các lỗi; Jaccard thấp gợi ý tập lỗi riêng biệt hơn. Chỉ số này không cho biết mô hình nào tốt hơn và không thay thế phân tích theo loại lỗi.

Nếu cả hai mô hình đều dự đoán đúng mọi mẫu, hợp của hai tập lỗi rỗng nên Jaccard không xác định theo công thức. Có thể báo là không xác định hoặc quy ước bằng 1, nhưng phải nêu rõ quy ước.

### 2.4. Cần phân biệt đúng/sai với dự đoán giống/khác

Trong phân loại đa lớp, hai mô hình có thể cùng sai nhưng dự đoán thành hai lớp khác nhau. Bảng 2 × 2 ở trên chỉ ghi trạng thái đúng/sai, không lưu lớp mà mỗi mô hình đã dự đoán.

Vì vậy, với nhóm both wrong cần kiểm tra thêm:

- A và B có cùng nhầm sang một lớp không?
- Một mô hình nhầm sang lớp gần nghĩa, mô hình kia nhầm sang lớp hoàn toàn khác?
- Cả hai có nhầm một lớp hiếm sang lớp phổ biến không?
- Nhãn thực tế có mơ hồ hoặc dữ liệu có lỗi không?

Confusion matrix riêng của từng mô hình và bảng các mẫu bất đồng giúp giữ lại thông tin này.

## 3. Phân tích mẫu A đúng, B sai và ngược lại

Hai nhóm quan trọng nhất để tìm tính bổ sung là:

- A-only correct: \(n_{10}\).
- B-only correct: \(n_{01}\).

Không nên chỉ xem các ví dụ A thắng. Cần xem cả các ví dụ B thắng để tránh thiên kiến xác nhận.

### 3.1. Tạo bảng trường hợp bất đồng

Với mỗi mẫu, nên lưu:

| Trường | Ý nghĩa |
| --- | --- |
| sample_id | ID ổn định của mẫu |
| y_true | Nhãn thực tế |
| pred_A | Dự đoán của A |
| pred_B | Dự đoán của B |
| correct_A | A có dự đoán đúng không |
| correct_B | B có dự đoán đúng không |
| score_A | Score/xác suất liên quan của A |
| score_B | Score/xác suất liên quan của B |
| slice/group | Nhóm, nguồn, thời gian hoặc thuộc tính liên quan |

Không đưa thông tin định danh nhạy cảm vào bảng phân tích nếu không cần thiết. Dùng ID giả danh hoặc khóa nội bộ phù hợp với quyền truy cập dữ liệu.

### 3.2. Câu hỏi khi rà soát A-only correct

Với các mẫu A đúng và B sai, hãy hỏi:

1. B thường nhầm sang lớp nào?
2. Những mẫu này có thuộc một nhóm dữ liệu cụ thể không?
3. Feature nào giúp A phân biệt trường hợp này?
4. B có thiếu feature, xử lý preprocessing khác hoặc bị giới hạn biểu diễn không?
5. Score của B có gần ngưỡng quyết định không?
6. Nhãn thực tế có chắc chắn và nhất quán không?

Sau đó lặp lại các câu hỏi tương tự cho B-only correct.

### 3.3. Tìm mẫu hình thay vì chọn vài ví dụ nổi bật

Một ví dụ dễ hiểu không chứng minh mô hình có ưu thế tổng quát. Nên thống kê:

- Số lượng và tỷ lệ mỗi nhóm.
- Phân phối lớp thực tế.
- Phân phối lớp dự đoán sai.
- Nhóm tuổi, khu vực, loại thiết bị hoặc nguồn dữ liệu nếu phù hợp.
- Thời gian, phiên bản dữ liệu hoặc điều kiện thu thập.
- Độ tin cậy dự đoán và khoảng cách giữa hai lớp có score cao nhất.

Khi một mẫu hình lặp lại đủ nhiều, ta có cơ sở hình thành giả thuyết về nguyên nhân lỗi. Giả thuyết vẫn cần được kiểm tra trên dữ liệu validation hoặc một tập đánh giá mới.

## 4. Kiểm định McNemar cho hai mô hình phân loại

McNemar là kiểm định cho dữ liệu nhị phân ghép cặp. Khi áp dụng cho so sánh mô hình phân loại, mỗi mẫu được chuyển thành biến đúng/sai của A và B.

Kiểm định tập trung vào hai ô bất đồng:

- \(n_{10}\): A đúng, B sai.
- \(n_{01}\): A sai, B đúng.

Giả thuyết không:

\[
H_0:P(A\text{ đúng},B\text{ sai})
=P(A\text{ sai},B\text{ đúng}).
\]

Nói cách khác, dưới giả thuyết không, hai hướng bất đồng có xác suất như nhau.

### 4.1. Vì sao không dùng kiểm định hai tỷ lệ độc lập?

Accuracy của A và B được tính trên cùng mẫu nên hai kết quả phụ thuộc. Kiểm định hai tỷ lệ độc lập bỏ qua việc mỗi quan sát tạo thành một cặp và có thể ước lượng sai độ bất định.

McNemar sử dụng chính cấu trúc ghép cặp. Các mẫu cả hai cùng đúng hoặc cùng sai không quyết định thống kê kiểm định; thông tin kiểm định nằm ở các cặp bất đồng.

Kiểm định chuẩn giả định các cặp quan sát độc lập với nhau. Nếu cùng một bệnh nhân, khách hàng hoặc thiết bị đóng góp nhiều mẫu, các cặp trong cùng nhóm có thể tương quan. Khi đó, không nên xem từng dòng là một đơn vị độc lập; cần thiết kế phân tích theo cluster hoặc tổng hợp ở cấp đơn vị độc lập phù hợp.

### 4.2. McNemar exact test

Gọi:

\[
m=n_{10}+n_{01}.
\]

Dưới \(H_0\), số mẫu theo một hướng bất đồng có phân phối nhị thức:

\[
X\sim\operatorname{Binomial}(m,0,5).
\]

Khi m nhỏ, dùng exact binomial test để tính p-value hai phía.

### 4.3. McNemar chi-square approximation

Với số cặp bất đồng đủ lớn, có thể dùng xấp xỉ chi-square:

\[
\chi^2=
\frac{(n_{10}-n_{01})^2}{n_{10}+n_{01}}.
\]

Một biến thể có hiệu chỉnh liên tục:

\[
\chi^2_{\text{cc}}=
\frac{(|n_{10}-n_{01}|-1)^2}{n_{10}+n_{01}}.
\]

Hai công thức không cho cùng giá trị. Cần nêu rõ dùng exact test, xấp xỉ không hiệu chỉnh hay xấp xỉ có hiệu chỉnh.

### 4.4. Diễn giải p-value và effect size

Trong ví dụ:

- \(n_{10}=12\).
- \(n_{01}=5\).
- \(m=17\).
- Chênh lệch accuracy quan sát là 0,07.

Exact McNemar test có p-value xấp xỉ 0,144. Ở mức ý nghĩa 0,05, ta chưa có đủ bằng chứng để bác bỏ giả thuyết không về hai hướng bất đồng có xác suất bằng nhau.

Điều này không chứng minh A và B tương đương. Nó cho thấy với 17 mẫu bất đồng, dữ liệu chưa đủ mạnh để kết luận chênh lệch accuracy ngoài biến động lấy mẫu theo kiểm định này.

Luôn báo cả:

- Chênh lệch accuracy (effect size).
- Số cặp bất đồng theo từng hướng.
- p-value và loại kiểm định.
- Khoảng tin cậy nếu có.

P-value nhỏ không tự động có nghĩa khác biệt đủ lớn để quan trọng về nghiệp vụ. P-value lớn cũng không chứng minh hai mô hình tương đương.

### 4.5. Giới hạn của McNemar

McNemar phù hợp để so sánh tỷ lệ đúng/sai ghép cặp, tức accuracy hoặc error rate. Nó không trực tiếp kiểm định chênh lệch macro F1, weighted F1, ROC-AUC, MAE hoặc calibration.

Với các metric này, có thể dùng paired bootstrap hoặc phương pháp kiểm định phù hợp với metric và thiết kế dữ liệu.

## 5. Paired bootstrap cho chênh lệch metric

Paired bootstrap lấy mẫu lại cùng chỉ số cho nhãn thật và dự đoán của cả hai mô hình. Với mỗi replicate, tính:

\[
\Delta_b^\star=
M(y^\star,\hat y_A^\star)
-M(y^\star,\hat y_B^\star).
\]

Phân phối các chênh lệch này được dùng để ước lượng khoảng tin cậy cho hiệu metric.

### 5.1. Vì sao cần paired bootstrap?

Hai mô hình dự đoán trên cùng mẫu nên độ khó của từng mẫu ảnh hưởng đến cả hai. Resample độc lập A và B sẽ phá cấu trúc ghép cặp. Dùng cùng indices giữ lại quan hệ này và cho phép ước lượng trực tiếp chênh lệch.

### 5.2. Chọn ordinary hay stratified paired bootstrap

- Ordinary paired bootstrap lấy mẫu từ toàn bộ tập test; tỷ lệ lớp có thể thay đổi giữa các replicate.
- Stratified paired bootstrap lấy mẫu có hoàn lại bên trong từng lớp thực tế và giữ support của lớp như tập gốc.

Nếu metric nhạy với lớp hiếm, stratified bootstrap có thể tránh replicate thiếu lớp. Tuy nhiên, khoảng tin cậy này có điều kiện trên số lượng mỗi lớp đã quan sát và không phản ánh đầy đủ bất định của prevalence.

### 5.3. Khoảng tin cậy của chênh lệch

Với percentile bootstrap:

\[
CI_{95\%}(\Delta)=
[q_{0,025}(\Delta^\star),q_{0,975}(\Delta^\star)].
\]

Nếu toàn bộ khoảng nằm trên 0, dữ liệu hỗ trợ A có metric cao hơn B theo cách lấy hiệu A trừ B. Nếu khoảng nằm dưới 0, B có metric cao hơn. Nếu khoảng chứa 0, chưa có bằng chứng rõ về chênh lệch theo thiết kế này; không được tự động kết luận tương đương.

### 5.4. Bootstrap không sửa lỗi thiết kế

Nếu test đã được dùng để chọn mô hình, threshold, feature hoặc siêu tham số, paired bootstrap không khôi phục tính độc lập của test. Khi đó cần một tập đánh giá mới hoặc thiết kế nested evaluation phù hợp.

## 6. Phân tích theo lớp và theo nhóm dữ liệu

Chênh lệch tổng thể có thể che khuất việc một mô hình thắng ở lớp này nhưng thua ở lớp khác.

### 6.1. Phân tích theo lớp thực tế

Với từng lớp k, tính:

- Recall của A và B.
- Precision của A và B.
- F1 của A và B.
- Số mẫu A-only correct và B-only correct có nhãn thực tế k.
- Các lớp mà mỗi mô hình thường nhầm sang.

Recall theo lớp cho biết khả năng tìm được mẫu thuộc lớp đó. Precision cho biết độ chính xác của các dự đoán gán vào lớp đó.

### 6.2. Phân tích theo nhóm (slice analysis)

Có thể chia mẫu theo:

- Nguồn thu thập hoặc phiên bản dữ liệu.
- Khoảng thời gian.
- Nhóm khách hàng hoặc loại đối tượng.
- Thiết bị, kênh hoặc điều kiện đo.
- Độ dài, chất lượng hoặc mức thiếu dữ liệu.
- Nhóm score hoặc confidence.

Với mỗi slice, báo support, accuracy hoặc metric phù hợp, cùng số mẫu bất đồng theo hai hướng. Slice quá nhỏ có thể tạo tỷ lệ dao động mạnh; luôn hiển thị số lượng mẫu.

### 6.3. Tránh kết luận từ quá nhiều slice

Nếu kiểm tra hàng chục hoặc hàng trăm slice, một số khác biệt lớn có thể xuất hiện chỉ do ngẫu nhiên. Hãy:

1. Xác định trước các slice quan trọng về nghiệp vụ.
2. Ghi rõ phần nào là phân tích khám phá.
3. Báo support và khoảng tin cậy.
4. Cân nhắc hiệu chỉnh multiple comparisons, ví dụ Holm, nếu thực hiện nhiều kiểm định xác nhận.
5. Xác nhận mẫu hình trên dữ liệu độc lập trước khi biến nó thành kết luận sản phẩm.

Không nên chọn duy nhất slice có kết quả thuận lợi rồi bỏ qua các slice còn lại.

## 7. Rà soát nguyên nhân của các mẫu bất đồng

Sau khi trích xuất A-only correct và B-only correct, cần đọc dữ liệu đầu vào, nhãn và score để hiểu nguyên nhân.

### 7.1. Các nhóm nguyên nhân thường gặp

| Nhóm nguyên nhân | Dấu hiệu có thể quan sát | Hướng kiểm tra |
| --- | --- | --- |
| Nhãn sai hoặc mơ hồ | Người rà soát không thống nhất với nhãn | Đối chiếu guideline, nguồn gốc và quy trình gán nhãn |
| Thiếu feature | Mô hình không có thông tin cần để phân biệt | Kiểm tra feature availability và dữ liệu đầu vào |
| Tiền xử lý khác nhau | Token, missing value hoặc scale bị xử lý khác | Kiểm tra pipeline và schema |
| Mất cân bằng lớp | Lỗi tập trung ở lớp ít mẫu | Xem support, recall và cách lấy mẫu |
| Overfitting | Một mô hình thắng trên train nhưng thua trên holdout | So sánh train/validation và learning curve |
| Domain shift | Lỗi tập trung ở nguồn hoặc thời gian mới | Kiểm tra phân phối và quy trình thu thập |
| Ngưỡng hoặc calibration | Score gần threshold, xác suất không đáng tin | Kiểm tra calibration và threshold trên validation |
| Thiếu ngữ cảnh | Mẫu riêng lẻ không đủ thông tin | Xem thêm ngữ cảnh được phép và thiết kế dữ liệu |
| Lỗi triển khai | Dự đoán khác giữa offline và serving | Đối chiếu preprocessing, version và runtime |

### 7.2. Rà soát nhãn một cách độc lập

Khi có thể, người rà soát nên kiểm tra mẫu mà không bị dẫn dắt bởi tên mô hình hoặc kết quả kỳ vọng. Có thể ẩn thông tin A/B ở vòng đầu, yêu cầu giải thích nhãn và ghi lại mức độ chắc chắn.

Nếu phát hiện nhãn sai, cần ghi rõ đó là vấn đề dữ liệu/label quality. Không được âm thầm đổi nhãn test để làm kết quả mô hình đẹp hơn. Việc sửa dữ liệu phải theo quy trình quản lý nhãn và một phiên bản đánh giá được xác định rõ.

### 7.3. Tạo giả thuyết có thể kiểm chứng

Ví dụ:

- A tốt hơn B trên ảnh thiếu sáng vì preprocessing của A giữ chi tiết vùng tối tốt hơn.
- B tốt hơn A trên câu ngắn vì tokenizer của B xử lý từ viết tắt phù hợp hơn.
- Cả hai sai trên mẫu có nhãn mơ hồ vì guideline chưa định nghĩa rõ trường hợp biên.

Mỗi giả thuyết cần dự đoán được một mẫu hình có thể kiểm tra trên validation hoặc dữ liệu mới. Không biến một vài ví dụ thành kết luận nhân quả.

## 8. Đọc confidence và score của hai mô hình

Chỉ so sánh nhãn dự đoán có thể bỏ qua thông tin về mức độ chắc chắn.

### 8.1. Score của lớp thực tế

Với phân loại xác suất, có thể xem:

- Xác suất A gán cho nhãn thực tế.
- Xác suất B gán cho nhãn thực tế.
- Xác suất của lớp dự đoán cao nhất.
- Khoảng cách giữa score cao nhất và score đứng thứ hai.

Một mô hình có thể sai nhưng score gần nhau giữa hai lớp, cho thấy trường hợp mơ hồ. Mô hình khác có thể sai với confidence rất cao, gợi ý lỗi hệ thống hoặc calibration.

### 8.2. Không so sánh confidence thô nếu calibration khác nhau

Score 0,9 của A không nhất thiết có cùng ý nghĩa với score 0,9 của B. Nếu cần so sánh xác suất, hãy đánh giá calibration bằng dữ liệu validation độc lập và dùng cùng quy trình hiệu chỉnh phù hợp.

### 8.3. Threshold phải được kiểm soát

Trong binary classification, một mô hình có thể dự đoán khác chỉ vì threshold khác. Nên:

- Báo threshold của từng mô hình.
- Chọn threshold trên validation.
- So sánh thêm ranking metric nếu phù hợp.
- Phân tích các mẫu gần ngưỡng.

Nếu mục tiêu là so sánh kiến trúc hoặc representation, cần phân biệt khác biệt do mô hình với khác biệt do quy tắc quyết định.

## 9. Thực hành Python: phân loại bốn nhóm mẫu

Ví dụ sau nhận nhãn thực tế và dự đoán của hai mô hình trên cùng thứ tự mẫu. Code tạo bảng ghép cặp, tính accuracy, số mẫu bất đồng và trích xuất các trường hợp cần rà soát.

```python
import numpy as np
import pandas as pd


def compare_paired_predictions(
    y_true,
    pred_a,
    pred_b,
    sample_ids=None,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Các mảng phải có cùng số mẫu.")
    if y_true.ndim != 1 or pred_a.ndim != 1 or pred_b.ndim != 1:
        raise ValueError("Ví dụ này yêu cầu ba mảng nhãn một chiều.")
    if len(y_true) == 0:
        raise ValueError("Tập đánh giá không được rỗng.")

    if sample_ids is None:
        sample_ids = np.arange(len(y_true))
    else:
        sample_ids = np.asarray(sample_ids)
        if len(sample_ids) != len(y_true):
            raise ValueError("sample_ids phải cùng số mẫu.")
        if len(np.unique(sample_ids)) != len(sample_ids):
            raise ValueError("sample_ids phải duy nhất.")

    correct_a = pred_a == y_true
    correct_b = pred_b == y_true

    both_correct = correct_a & correct_b
    a_only = correct_a & ~correct_b
    b_only = ~correct_a & correct_b
    both_wrong = ~correct_a & ~correct_b

    counts = {
        "both_correct": int(both_correct.sum()),
        "a_only_correct": int(a_only.sum()),
        "b_only_correct": int(b_only.sum()),
        "both_wrong": int(both_wrong.sum()),
    }

    n = len(y_true)
    accuracy_a = float(correct_a.mean())
    accuracy_b = float(correct_b.mean())

    details = pd.DataFrame({
        "sample_id": sample_ids,
        "y_true": y_true,
        "pred_a": pred_a,
        "pred_b": pred_b,
        "correct_a": correct_a,
        "correct_b": correct_b,
    })

    details["comparison_group"] = np.select(
        [
            both_correct,
            a_only,
            b_only,
            both_wrong,
        ],
        [
            "both_correct",
            "a_only_correct",
            "b_only_correct",
            "both_wrong",
        ],
        default="unknown",
    )

    summary = {
        **counts,
        "n_samples": n,
        "accuracy_a": accuracy_a,
        "accuracy_b": accuracy_b,
        "accuracy_difference_a_minus_b": accuracy_a - accuracy_b,
        "disagreement_rate": float((a_only | b_only).mean()),
    }

    return summary, details


# Thay các mảng minh họa bằng dự đoán thật trên cùng tập test.
y_true = np.array(["cat", "dog", "bird", "cat", "dog", "bird"])
pred_a = np.array(["cat", "dog", "cat", "cat", "bird", "bird"])
pred_b = np.array(["cat", "cat", "bird", "dog", "dog", "bird"])
sample_ids = np.array(["s01", "s02", "s03", "s04", "s05", "s06"])

summary, details = compare_paired_predictions(
    y_true,
    pred_a,
    pred_b,
    sample_ids=sample_ids,
)

print(summary)
print(details)
print("\nA đúng, B sai:")
print(details.loc[details["comparison_group"] == "a_only_correct"])
print("\nA sai, B đúng:")
print(details.loc[details["comparison_group"] == "b_only_correct"])
print("\nCả hai sai:")
print(details.loc[details["comparison_group"] == "both_wrong"])
```

Các mảng y_true, pred_a và pred_b phải được căn theo cùng sample_id. Nếu kết quả được lưu ở các bảng riêng, hãy join theo ID và kiểm tra không thiếu hoặc trùng mẫu trước khi chuyển thành mảng. Không ghép theo vị trí nếu thứ tự hai bảng không được bảo đảm.

## 10. Thực hành Python: McNemar exact test

Có thể dùng scipy để thực hiện exact binomial test trên số cặp bất đồng:

```python
from scipy.stats import binomtest


def mcnemar_exact_from_predictions(y_true, pred_a, pred_b):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Các mảng phải có cùng số mẫu.")
    if y_true.ndim != 1 or pred_a.ndim != 1 or pred_b.ndim != 1:
        raise ValueError("Ví dụ này yêu cầu ba mảng nhãn một chiều.")
    if len(y_true) == 0:
        raise ValueError("Tập đánh giá không được rỗng.")

    correct_a = pred_a == y_true
    correct_b = pred_b == y_true

    n_a_only = int((correct_a & ~correct_b).sum())
    n_b_only = int((~correct_a & correct_b).sum())
    discordant = n_a_only + n_b_only

    if discordant == 0:
        p_value = 1.0
    else:
        p_value = float(
            binomtest(
                k=min(n_a_only, n_b_only),
                n=discordant,
                p=0.5,
                alternative="two-sided",
            ).pvalue
        )

    difference = float(correct_a.mean() - correct_b.mean())

    return {
        "a_only_correct": n_a_only,
        "b_only_correct": n_b_only,
        "discordant_pairs": discordant,
        "accuracy_difference_a_minus_b": difference,
        "mcnemar_exact_p_value": p_value,
    }


print(
    mcnemar_exact_from_predictions(
        y_true,
        pred_a,
        pred_b,
    )
)
```

Đây là McNemar exact test cho chênh lệch tỷ lệ dự đoán đúng. Nó không phải kiểm định trực tiếp cho macro F1 hoặc ROC-AUC. Nếu không có cặp bất đồng, p-value bằng 1 theo quy ước ở đây; dữ liệu không cung cấp thông tin về hướng ưu thế giữa hai mô hình.

## 11. Thực hành Python: paired bootstrap cho chênh lệch F1

Với metric không phải accuracy, có thể dùng paired bootstrap. Ví dụ dưới đây phân tầng theo nhãn thực tế để mỗi replicate giữ nguyên support từng lớp.

```python
from sklearn.metrics import f1_score


def paired_stratified_bootstrap_f1(
    y_true,
    pred_a,
    pred_b,
    n_boot=3000,
    confidence=0.95,
    random_state=42,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Các mảng phải có cùng số mẫu.")
    if y_true.ndim != 1 or pred_a.ndim != 1 or pred_b.ndim != 1:
        raise ValueError("Ví dụ này yêu cầu ba mảng nhãn một chiều.")
    if len(y_true) == 0:
        raise ValueError("Tập đánh giá không được rỗng.")
    if n_boot < 2:
        raise ValueError("n_boot phải ít nhất bằng 2.")
    if not 0 < confidence < 1:
        raise ValueError("confidence phải nằm trong (0, 1).")

    # Bao gồm cả lớp được dự đoán nhưng không xuất hiện trong y_true.
    labels = np.unique(np.concatenate([y_true, pred_a, pred_b]))
    groups = [
        np.flatnonzero(y_true == label)
        for label in labels
    ]
    rng = np.random.default_rng(random_state)

    def macro_f1(y, pred):
        return f1_score(
            y,
            pred,
            labels=labels,
            average="macro",
            zero_division=0,
        )

    point_a = macro_f1(y_true, pred_a)
    point_b = macro_f1(y_true, pred_b)
    point_difference = point_a - point_b

    differences = np.empty(n_boot, dtype=float)

    for b in range(n_boot):
        indices = np.concatenate([
            rng.choice(group, size=len(group), replace=True)
            for group in groups
        ])

        score_a = macro_f1(y_true[indices], pred_a[indices])
        score_b = macro_f1(y_true[indices], pred_b[indices])
        differences[b] = score_a - score_b

    alpha = 1.0 - confidence
    lower, upper = np.quantile(
        differences,
        [alpha / 2, 1 - alpha / 2],
    )

    return {
        "macro_f1_a": float(point_a),
        "macro_f1_b": float(point_b),
        "difference_a_minus_b": float(point_difference),
        "ci_lower": float(lower),
        "ci_upper": float(upper),
        "bootstrap_se": float(differences.std(ddof=1)),
        "confidence": confidence,
        "n_boot": n_boot,
        "method": "paired stratified percentile bootstrap",
    }


print(
    paired_stratified_bootstrap_f1(
        y_true,
        pred_a,
        pred_b,
        n_boot=3000,
        random_state=42,
    )
)
```

Trong mỗi replicate, cùng indices được dùng cho y_true, pred_a và pred_b. Vì lấy mẫu phân tầng theo y_true, khoảng tin cậy có điều kiện trên support từng lớp đã quan sát; nó không mô phỏng biến động của tỷ lệ lớp trong quần thể.

Nếu cần ordinary paired bootstrap, lấy n chỉ số từ toàn bộ tập test có hoàn lại trong mỗi replicate. Với lớp rất hiếm, ordinary bootstrap có thể tạo replicate không có lớp đó; cần xác định trước cách xử lý metric không xác định và báo rõ thiết kế.

## 12. Mở rộng cho bài toán hồi quy

Trong hồi quy, không có khái niệm dự đoán đúng/sai theo nhãn rời rạc nếu chưa đặt ngưỡng sai số. Thay vào đó, so sánh loss theo từng mẫu.

Với mẫu i:

\[
e_{A,i}=y_i-\hat y_{A,i},
\qquad
e_{B,i}=y_i-\hat y_{B,i}.
\]

Chênh lệch absolute error:

\[
d_i=|e_{A,i}|-|e_{B,i}|.
\]

- \(d_i>0\): B có absolute error thấp hơn A trên mẫu i.
- \(d_i<0\): A có absolute error thấp hơn B.
- \(d_i=0\): hai mô hình có absolute error bằng nhau.

Có thể so sánh thêm squared error, pinball loss hoặc loss theo chi phí nghiệp vụ. Sau đó tính trung bình chênh lệch và dùng paired bootstrap trên các cặp quan sát để tạo CI.

Không nên biến residual thành nhãn đúng/sai bằng một ngưỡng tùy tiện nếu mục tiêu thật là so sánh MAE hoặc RMSE. Nếu nghiệp vụ có ngưỡng sai số chấp nhận được, cần định nghĩa ngưỡng trước và giải thích ý nghĩa.

## 13. Từ phân tích lỗi đến quyết định cải tiến

Sau khi xác định mẫu bất đồng và nhóm lỗi, cần biến quan sát thành hành động có thể kiểm chứng.

### 13.1. Khi A thắng ở một nhóm dữ liệu

Hãy kiểm tra:

- Nhóm đó có đại diện trong train không?
- A có feature hoặc preprocessing phù hợp hơn không?
- B có lỗi riêng do tokenization, missing values hoặc giới hạn mô hình không?
- Chênh lệch có lặp lại qua nhiều split/seed hoặc tập dữ liệu mới không?

Nếu mẫu hình được xác nhận, có thể bổ sung dữ liệu, cải thiện feature, điều chỉnh preprocessing hoặc chọn mô hình phù hợp hơn.

### 13.2. Khi cả hai cùng sai

Đây có thể là vùng khó chung:

- Dữ liệu thiếu thông tin.
- Nhãn không rõ.
- Feature không phân biệt được lớp.
- Lớp hiếm hoặc không có đủ ví dụ.
- Cả hai mô hình đều không phù hợp với cấu trúc bài toán.

Không phải mọi lỗi đều giải quyết bằng tăng độ phức tạp mô hình. Có thể cần sửa dữ liệu, định nghĩa target hoặc cải thiện quy trình gán nhãn.

### 13.3. Khi mỗi mô hình sửa lỗi của mô hình kia

Nếu A-only và B-only đều đáng kể, hai mô hình có thể bổ sung cho nhau. Có thể thử:

- Ensemble hoặc voting.
- Stacking với meta-model được huấn luyện trên out-of-fold predictions.
- Mixture-of-experts hoặc routing theo nhóm nếu có căn cứ.
- Quy tắc fallback cho những vùng mà một mô hình hoạt động kém.

Không kết hợp mô hình chỉ vì chúng có lỗi khác nhau trên test. Thiết kế ensemble phải được huấn luyện/chọn trên train hoặc validation, rồi đánh giá trên test độc lập. Stacking cần dùng dự đoán out-of-fold để tránh meta-model học từ dự đoán in-sample.

### 13.4. Kiểm tra lợi ích sau cải tiến

Sau khi sửa lỗi hoặc tạo ensemble:

1. Xác định giả thuyết cải tiến trước.
2. Thử trên train/validation.
3. So sánh bằng cùng protocol và cùng mẫu.
4. Kiểm tra metric tổng thể, metric theo lớp và các slice quan trọng.
5. Đo tốc độ, tài nguyên và độ ổn định nếu triển khai.
6. Đánh giá cuối trên holdout độc lập chưa tham gia quyết định.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| So sánh hai mô hình trên hai tập khác nhau | Khác biệt bị lẫn với độ khó dữ liệu | Dùng cùng mẫu và ID đối chiếu |
| Ghép bảng theo vị trí thay vì sample ID | So sánh nhầm đối tượng | Join theo khóa ổn định và kiểm tra trùng/thiếu |
| Chỉ xem mẫu A thắng | Thiên kiến xác nhận | Xem cả A-only và B-only |
| Chỉ báo accuracy tổng thể | Che khuất lớp hoặc slice yếu | Xem per-class và subgroup metrics |
| Gộp cả hai sai mà không xem predicted labels | Mất loại nhầm lẫn đa lớp | Rà confusion matrix và dự đoán cụ thể |
| Dùng McNemar cho macro F1 hoặc AUC | Sai câu hỏi kiểm định | Dùng paired bootstrap hoặc test phù hợp metric |
| Dùng kiểm định hai tỷ lệ độc lập | Bỏ qua cấu trúc ghép cặp | Dùng McNemar cho accuracy |
| Chỉ báo p-value | Không thể hiện mức chênh lệch thực tế | Báo effect size và CI |
| Xem p-value lớn là hai mô hình tương đương | Kết luận quá mức | Dùng thiết kế equivalence/non-inferiority nếu cần |
| Resample riêng từng mô hình | Phá cấu trúc paired | Dùng chung indices |
| Thử quá nhiều slice rồi chọn slice nổi bật | False discovery và kết quả khó tái lập | Định trước slice, hiệu chỉnh multiple comparisons |
| Chỉnh mô hình theo lỗi trên test rồi báo lại test | Leakage và selection bias | Dùng validation để cải tiến, test mới cho đánh giá cuối |
| So sánh confidence thô giữa mô hình chưa calibration | Diễn giải sai xác suất | Kiểm tra calibration trên validation |
| Kết luận nguyên nhân từ vài ví dụ | Generalization không có căn cứ | Tạo giả thuyết và xác nhận trên dữ liệu mới |

## 15. Bài tập thực hành và tự đối chiếu

### Bài 1 — Phân loại bốn nhóm

Hai mô hình A và B được đánh giá trên 200 mẫu:

- Cả hai đúng: 130 mẫu.
- Chỉ A đúng: 24 mẫu.
- Chỉ B đúng: 16 mẫu.
- Cả hai sai: 30 mẫu.

Tính:

1. Accuracy của A và B.
2. Chênh lệch accuracy A trừ B.
3. Tỷ lệ bất đồng.
4. Tỷ lệ lỗi chung.

### Bài 2 — Diễn giải McNemar

Một phép so sánh có:

- A-only correct = 18.
- B-only correct = 6.

1. Có bao nhiêu cặp bất đồng?
2. Hướng bất đồng nào có lợi cho A?
3. Vì sao không thể chỉ dựa vào chênh lệch 12 mẫu để khẳng định A tốt hơn có ý nghĩa thống kê?
4. McNemar kiểm định metric nào trong trường hợp này?

### Bài 3 — Chọn phương pháp

Bạn muốn so sánh hai mô hình trên cùng test:

- Accuracy.
- Macro F1.
- ROC-AUC.

Hãy chọn phương pháp phân tích phù hợp cho từng metric và giải thích vì sao McNemar không trực tiếp kiểm định cả ba.

### Bài 4 — Rà soát lỗi theo lớp

Mô hình A tốt hơn về accuracy nhưng recall lớp lỗi nghiêm trọng thấp hơn B. Hãy nêu các bảng và metric cần xem trước khi chọn mô hình triển khai.

### Bài 5 — Mẫu bất đồng và ensemble

Hai mô hình có accuracy tương đương. A-only correct = 40 và B-only correct = 38 trên cùng 500 mẫu.

1. Điều này gợi ý gì về mức độ bổ sung?
2. Có thể kết luận ensemble chắc chắn tốt hơn không?
3. Cần thiết kế thử nghiệm nào để đánh giá ensemble?

### Bài 6 — Tránh leakage

Nhóm xem 100 mẫu test mà A sai, tìm ra quy tắc sửa feature rồi cập nhật mô hình. Nhóm muốn dùng lại cùng test để báo kết quả mới.

Giải thích vấn đề và đề xuất quy trình đánh giá tiếp theo.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Accuracy A = (130+24)/200 = 0,77. Accuracy B = (130+16)/200 = 0,73. Chênh lệch = 0,04. Tỷ lệ bất đồng = (24+16)/200 = 0,20. Tỷ lệ cả hai cùng sai = 30/200 = 0,15.

**Bài 2.** Có 24 cặp bất đồng. A-only correct nhiều hơn B-only correct nên hướng bất đồng quan sát nghiêng về A. Tuy nhiên cần xét phân phối nhị thức dưới giả thuyết không và số cặp bất đồng; McNemar exact test kiểm tra chênh lệch tỷ lệ đúng/sai ghép cặp, tức accuracy/error rate, không trực tiếp kiểm định F1 hoặc AUC.

**Bài 3.** Accuracy: McNemar exact hoặc xấp xỉ chi-square trên các cặp đúng/sai. Macro F1: paired bootstrap trên cùng indices, nên cố định danh sách lớp và cân nhắc stratified bootstrap. ROC-AUC: paired bootstrap trên y_true và score của cả hai mô hình bằng cùng indices. McNemar chỉ dùng trạng thái đúng/sai, không giữ đủ thông tin về score và precision/recall để kiểm định F1/AUC.

**Bài 4.** Xem confusion matrix của hai mô hình, precision/recall/F1 theo lớp, support, số A-only/B-only theo lớp, false negative của lớp nghiêm trọng, slice theo nhóm và chi phí sai lầm. Nếu bỏ sót lỗi nghiêm trọng gây thiệt hại lớn, recall lớp đó có thể là điều kiện bắt buộc.

**Bài 5.** Hai nhóm thắng gần cân bằng cho thấy hai mô hình có lỗi riêng và có thể bổ sung. Không thể kết luận ensemble tốt hơn vì kết hợp có thể làm mất các dự đoán đúng hoặc tăng lỗi. Cần huấn luyện/chọn ensemble trên train/validation bằng out-of-fold predictions, rồi đánh giá trên test độc lập.

**Bài 6.** Test đã tham gia vào quá trình phát hiện và sửa feature nên không còn độc lập cho đánh giá mới. Dùng validation để phát triển, chốt quy trình, sau đó đánh giá trên một holdout mới chưa từng được dùng để chọn mô hình; nếu không có dữ liệu mới, phải mô tả kết quả test cũ là exploratory và không xem đó là ước lượng cuối không thiên lệch.

</details>

## Tổng kết

- So sánh mẫu đúng/sai giữa hai mô hình phải dùng cùng các mẫu, cùng nhãn và cùng quy tắc đánh giá.
- Bốn nhóm both correct, A-only correct, B-only correct và both wrong cho biết phần giao nhau và phần lỗi riêng.
- Chênh lệch accuracy A trừ B bằng \((n_{10}-n_{01})/N\), chỉ phụ thuộc hai nhóm bất đồng.
- McNemar kiểm định chênh lệch tỷ lệ đúng/sai ghép cặp; nó không trực tiếp kiểm định macro F1 hoặc ROC-AUC.
- Paired bootstrap dùng cùng indices để ước lượng CI của chênh lệch metric.
- Phân tích theo lớp, slice, confidence và loại nhầm lẫn giúp tìm nguyên nhân thay vì chỉ nhìn ví dụ riêng lẻ.
- Kiểm soát multiple comparisons và tránh dùng test để lặp lại việc chọn mô hình.
- Với hồi quy, so sánh loss theo từng mẫu và dùng paired bootstrap cho chênh lệch MAE, RMSE hoặc loss phù hợp.
- Mọi cải tiến được phát hiện từ phân tích lỗi cần được kiểm chứng trên validation và đánh giá cuối bằng dữ liệu độc lập.

Phân tích mẫu mà một mô hình làm đúng còn mô hình kia làm sai giúp nhận diện tính bổ sung và vùng thất bại của từng mô hình. Kết hợp bảng ghép cặp, kiểm định phù hợp, rà soát dữ liệu và đánh giá độc lập sẽ biến các trường hợp bất đồng thành giả thuyết cải tiến có thể kiểm chứng.
