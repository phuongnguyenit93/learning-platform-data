# Bootstrap, khoảng tin cậy và phép so sánh có ghép cặp

## 1. Vì sao một điểm số chưa đủ để kết luận mô hình tốt hơn?

Giả sử hai mô hình phân loại được đánh giá trên cùng tập test. Mô hình A đạt accuracy 91,2%, mô hình B đạt 90,5%. Chênh lệch quan sát là 0,7 điểm phần trăm. Nhưng nếu tập test chỉ có vài trăm mẫu, một số ít dự đoán thay đổi có thể làm thứ hạng đảo ngược. Nếu dữ liệu gồm nhiều ảnh từ cùng một sản phẩm hoặc nhiều đoạn âm thanh từ cùng người nói, các mẫu còn phụ thuộc nhau; coi tất cả là quan sát độc lập sẽ đánh giá thấp độ bất định.

**Bootstrap** là một phương pháp lấy mẫu lại từ dữ liệu đã quan sát để xấp xỉ phân phối lấy mẫu của một thống kê, chẳng hạn accuracy, macro-F1, AUC, Recall@k hoặc chênh lệch metric giữa hai mô hình. Từ phân phối bootstrap, ta có thể ước lượng **sai số chuẩn** và **khoảng tin cậy** (*confidence interval*, CI).

**So sánh có ghép cặp** (*paired comparison*) tận dụng việc hai mô hình được đánh giá trên **cùng đơn vị test**. Mỗi lần lấy mẫu lại, ta chọn cùng một tập chỉ số cho cả hai mô hình, tính metric của từng mô hình trên tập đó rồi lấy hiệu. Cách này giữ nguyên mối liên hệ giữa những trường hợp mà cả hai mô hình cùng dự đoán đúng, cùng sai hoặc bất đồng.

Trong module **AI_DEEP_LEARNING**, việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị** đòi hỏi so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu dựa trên bằng chứng. Bootstrap và phép so sánh có ghép cặp giúp trả lời câu hỏi: **mức cải thiện quan sát được có ổn định trên các đơn vị đánh giá hợp lệ hay có thể chỉ do biến thiên của mẫu test?**

> Bootstrap không sửa được dữ liệu rò rỉ, nhãn sai, thiết kế test không đại diện hoặc việc chọn mô hình bằng test. Nó lượng hóa độ bất định **theo cơ chế lấy mẫu đã chọn**. Chọn sai đơn vị resampling thì khoảng tin cậy vẫn có thể rất hẹp nhưng không đáng tin.

### 1.1. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Câu hỏi trả lời |
| --- | --- | --- |
| Điểm ước lượng (*point estimate*) | Metric tính trên tập dữ liệu quan sát | Mô hình đạt bao nhiêu trên tập này? |
| Bootstrap replicate | Một tập dữ liệu giả lập được lấy lại từ mẫu quan sát | Nếu mẫu quan sát thay đổi theo cơ chế này, metric có thể dao động ra sao? |
| Bootstrap standard error | Độ lệch chuẩn của các bootstrap replicate | Ước lượng có biến thiên cỡ nào? |
| Confidence interval | Khoảng được xây dựng từ phân phối lấy mẫu/ước lượng | Mức bất định quanh thống kê là bao nhiêu theo phương pháp đã chọn? |
| Paired difference | Hiệu hai metric trên cùng đơn vị lấy mẫu | Mô hình A cải thiện bao nhiêu so với B? |
| Practical significance | Mức cải thiện có ý nghĩa với yêu cầu thực tế | Chênh lệch có đáng để triển khai không? |

### 1.2. Bootstrap không phải là tạo dữ liệu mới

Bootstrap chuẩn thường **lấy mẫu có hoàn lại** (*sampling with replacement*) từ các đơn vị đã quan sát:

1. Có \(n\) đơn vị độc lập trong tập đánh giá.
2. Chọn ngẫu nhiên \(n\) chỉ số từ \(1,\ldots,n\), có hoàn lại.
3. Tính lại thống kê trên mẫu bootstrap.
4. Lặp lại \(B\) lần.
5. Dùng phân phối \(B\) thống kê để ước lượng sai số chuẩn hoặc khoảng tin cậy.

Một đơn vị có thể xuất hiện nhiều lần trong một replicate; đơn vị khác có thể không xuất hiện. Đây là chủ đích của phép lấy mẫu lại, không phải lỗi trùng dữ liệu. **Không** được tạo lại dự đoán bằng cách huấn luyện lại mô hình ở mỗi replicate nếu mục tiêu chỉ là bootstrap độ bất định của metric trên các dự đoán đã cố định.

## 2. Cơ chế bootstrap cơ bản

### 2.1. Ví dụ với accuracy

Với nhãn thật \(y_i\) và dự đoán \(\hat y_i\), accuracy:

\[
\boxed{\widehat{\mathrm{Acc}}
=\frac{1}{n}\sum_{i=1}^{n}
\mathbf{1}[\hat y_i=y_i].}
\]

Giả sử tập test có \(n=5\) mẫu và mô hình dự đoán đúng 4 mẫu, accuracy quan sát là \(4/5=0{,}8\). Một bootstrap replicate có thể lấy các chỉ số \([1,1,2,4,5]\); nếu các mẫu tương ứng có số dự đoán đúng là \([1,1,0,1,1]\), accuracy của replicate đó là \(4/5=0{,}8\). Replicate khác có thể cho \(0{,}6\), \(1{,}0\) hoặc giá trị khác.

Với accuracy, có thể bootstrap trực tiếp vector chỉ báo đúng/sai. Với macro-F1, AUC, mAP hoặc metric phi tuyến khác, cần **tính lại metric hoàn chỉnh trên mỗi replicate**, không lấy trung bình các metric theo từng mẫu nếu định nghĩa metric không cho phép.

### 2.2. Bootstrap standard error

Gọi \(\hat\theta^{*(1)},\ldots,\hat\theta^{*(B)}\) là \(B\) giá trị thống kê bootstrap. Trung bình bootstrap:

\[
\bar\theta^*=\frac{1}{B}\sum_{b=1}^{B}\hat\theta^{*(b)}.
\]

Bootstrap standard error:

\[
\boxed{
\widehat{\mathrm{SE}}_{\mathrm{boot}}(\hat\theta)
=\sqrt{\frac{1}{B-1}
\sum_{b=1}^{B}
(\hat\theta^{*(b)}-\bar\theta^*)^2}.
}
\]

Đây là độ lệch chuẩn **mẫu** của các replicate. Nó ước lượng độ biến thiên của thống kê dưới cơ chế lấy mẫu đã giả định. Không nhầm standard error với độ lệch chuẩn của nhãn, logit hoặc các dự đoán thô.

### 2.3. Chọn số lần bootstrap \(B\)

Một số giá trị thực hành thường gặp:

- \(B=1.000\): có thể đủ cho kiểm tra ban đầu hoặc bài toán rẻ.
- \(B=2.000\) đến \(5.000\): thường là điểm khởi đầu hợp lý cho CI percentile.
- \(B=10.000\) trở lên: có thể hữu ích khi cần ước lượng ổn định hơn ở các đuôi hoặc dùng BCa, nếu chi phí metric cho phép.

Đây là **gợi ý tính toán**, không phải ngưỡng bảo đảm chất lượng. Bootstrap replicate có nhiễu Monte Carlo; tăng \(B\) làm giảm nhiễu do mô phỏng, nhưng **không tạo thêm thông tin độc lập trong dữ liệu gốc** và không sửa được cỡ mẫu quá nhỏ.

Nên chạy với seed cố định để tái lập, rồi kiểm tra CI có thay đổi đáng kể khi tăng \(B\). Với metric rất tốn chi phí (ví dụ truy xuất trên gallery lớn), có thể tối ưu vector hóa hoặc cache phần dự đoán, nhưng không được thay đổi đơn vị resampling một cách âm thầm.

## 3. Xây dựng khoảng tin cậy bootstrap

### 3.1. Percentile confidence interval

Phương pháp percentile lấy hai phân vị của phân phối bootstrap. Với mức tin cậy \(1-\alpha\), CI hai phía:

\[
\boxed{
CI_{\mathrm{percentile}}
=\left[
Q_{\alpha/2}(\hat\theta^*),
Q_{1-\alpha/2}(\hat\theta^*)
\right].
}
\]

Với CI 95%, \(\alpha=0{,}05\), ta lấy phân vị 2,5% và 97,5%.

Ví dụ, sau 5.000 replicate accuracy, phân vị 2,5% là 0,884 và phân vị 97,5% là 0,927. Có thể báo:

**Accuracy = 90,6% (bootstrap percentile 95% CI: 88,4%–92,7%).**

Các con số trên chỉ minh họa cách trình bày, không phải kết quả thực nghiệm của một mô hình cụ thể.

### 3.2. Basic bootstrap interval

Một cách xây dựng khác phản chiếu các phân vị bootstrap quanh điểm ước lượng quan sát \(\hat\theta\):

\[
\boxed{
CI_{\mathrm{basic}}=
\left[
2\hat\theta-Q_{1-\alpha/2}(\hat\theta^*),
2\hat\theta-Q_{\alpha/2}(\hat\theta^*)
\right].
}
\]

Percentile và basic interval có thể khác nhau khi phân phối bootstrap lệch hoặc có bias. Basic interval không mặc nhiên tốt hơn; cần cân nhắc tính chất thống kê, cỡ mẫu và metric.

### 3.3. BCa interval

**Bias-corrected and accelerated (BCa)** điều chỉnh hai yếu tố:

- **Bias correction \(z_0\):** xem ước lượng quan sát nằm ở vị trí nào trong phân phối bootstrap.
- **Acceleration \(a\):** mô tả mức thay đổi của sai số chuẩn theo giá trị tham số, thường ước lượng bằng jackknife.

BCa thay đổi các phân vị đuôi cần lấy thay vì luôn dùng đúng 2,5% và 97,5%. Nó có thể cải thiện coverage trong một số bài toán lệch hoặc phi tuyến, nhưng **không bảo đảm** tốt hơn percentile cho mọi metric. Với dữ liệu nhỏ, metric rời rạc, nhiều ties, class hiếm hoặc đơn vị phụ thuộc, BCa cũng có thể bất ổn.

Khi dùng thư viện, ghi rõ CI là **percentile, basic, BCa hay phương pháp khác**, thay vì chỉ ghi “bootstrap 95% CI”.

### 3.4. Diễn giải đúng 95% confidence interval

Trong diễn giải frequentist, một thủ tục CI 95% có nghĩa là nếu lặp lại quy trình lấy mẫu và xây dựng khoảng trong những điều kiện tương tự rất nhiều lần, khoảng tạo ra sẽ chứa tham số đích khoảng 95% số lần (nếu các giả định của phương pháp phù hợp).

Sau khi đã tính được một CI cụ thể, không nên diễn giải máy móc rằng “xác suất tham số cố định nằm trong khoảng này là 95%”. Tham số trong cách nhìn frequentist là cố định; khoảng là ngẫu nhiên trước khi quan sát dữ liệu. Cũng không có nghĩa 95% mẫu test nằm trong CI.

CI chỉ có ý nghĩa trong **quần thể và cơ chế lấy mẫu được xác định**. Nếu test là một tập tiện lợi không đại diện cho dữ liệu triển khai, CI hẹp không khắc phục được sự khác biệt phân phối.

## 4. So sánh hai mô hình bằng bootstrap có ghép cặp

### 4.1. Tại sao cần ghép cặp?

Giả sử mô hình A và B đều dự đoán trên cùng \(n\) mẫu. Gọi:

\[
m_i^A=m(y_i,\hat y_i^A),\qquad
m_i^B=m(y_i,\hat y_i^B)
\]

là thông tin dự đoán tương ứng của hai mô hình trên cùng đơn vị \(i\). Với metric dạng trung bình theo đơn vị, có thể định nghĩa chênh lệch:

\[
d_i=m_i^A-m_i^B,\qquad
\bar d=\frac{1}{n}\sum_{i=1}^{n}d_i.
\]

Với metric phi tuyến như macro-F1 hoặc AUC, không nhất thiết tồn tại một đóng góp độc lập \(m_i\) sao cho trung bình các đóng góp bằng metric. Khi đó, **phải lấy mẫu lại các chỉ số chung rồi tính lại metric A và B**, sau đó lấy hiệu.

Trong mỗi replicate \(b\):

1. Lấy một vector chỉ số \(I_b=(i_1,\ldots,i_n)\) từ các đơn vị test, có hoàn lại.
2. Dùng **chính vector \(I_b\)** cho nhãn và dự đoán của cả A lẫn B.
3. Tính \(\hat M_A^{*(b)}\), \(\hat M_B^{*(b)}\).
4. Tính \(\Delta^{*(b)}=\hat M_A^{*(b)}-\hat M_B^{*(b)}\).

Sau \(B\) replicate, lấy CI từ phân phối \(\Delta^*\). Dấu dương có nghĩa A tốt hơn B nếu metric càng lớn càng tốt; với loss càng nhỏ càng tốt, cần đảo thứ tự hoặc ghi rõ quy ước.

### 4.2. Vì sao không bootstrap độc lập hai mô hình?

Hai mô hình thường cùng gặp những mẫu dễ và mẫu khó. Nếu bootstrap A và B bằng hai tập chỉ số độc lập, ta phá vỡ tương quan này. Độ biến thiên của hiệu thường bị ước lượng khác đi và thường lớn hơn trong trường hợp hai mô hình có tương quan dương mạnh.

| Cách làm | Chỉ số lấy mẫu | Diễn giải |
| --- | --- | --- |
| Paired bootstrap | Cùng một vector chỉ số cho A và B | So sánh hai mô hình trên cùng đơn vị test |
| Unpaired bootstrap | Lấy mẫu độc lập từ hai nhóm khác nhau | Phù hợp khi hai nhóm thật sự độc lập, không phải hai dự đoán trên cùng test |

Nếu hai mô hình được đánh giá trên hai tập test khác nhau, cần xem thiết kế có thực sự độc lập hay không. Nếu có thể chạy cả hai mô hình trên cùng một tập đánh giá hợp lệ, đó thường là thiết kế mạnh hơn cho câu hỏi so sánh trực tiếp.

### 4.3. Ví dụ tính tay với accuracy

Trên \(n=100\) mẫu, phân loại hai mô hình cho kết quả:

| Quan hệ dự đoán | Số mẫu |
| --- | ---: |
| Cả A và B đều đúng | 82 |
| A đúng, B sai | 8 |
| A sai, B đúng | 3 |
| Cả A và B đều sai | 7 |

Accuracy của A:

\[
\mathrm{Acc}_A=(82+8)/100=0{,}90.
\]

Accuracy của B:

\[
\mathrm{Acc}_B=(82+3)/100=0{,}85.
\]

Chênh lệch ghép cặp:

\[
\boxed{\Delta=0{,}90-0{,}85=0{,}05}
\]

tức A cao hơn 5 điểm phần trăm trên tập test quan sát. Chỉ **11 trường hợp bất đồng** trực tiếp tạo ra chênh lệch: A thắng ở 8 mẫu, B thắng ở 3 mẫu. 82 mẫu cả hai cùng đúng và 7 mẫu cả hai cùng sai không đóng góp chênh lệch accuracy nhưng vẫn là một phần của cấu trúc phụ thuộc.

Bootstrap ghép cặp sẽ giữ nguyên cặp dự đoán trên mỗi đơn vị khi lấy mẫu lại. Nếu chỉ bootstrap riêng số đúng của A và B, ta bỏ qua thông tin bất đồng này.

### 4.4. CI của chênh lệch và ý nghĩa thống kê

Giả sử CI 95% của \(\Delta=M_A-M_B\) là:

- \([0{,}012,\ 0{,}064]\): toàn bộ khoảng dương; dữ liệu hỗ trợ A tốt hơn B theo metric và thủ tục CI đã chọn.
- \([-0{,}010,\ 0{,}025]\): khoảng chứa 0; chưa có bằng chứng rõ rằng chênh lệch khác 0 ở mức tương ứng. Điều này **không chứng minh hai mô hình tương đương**.
- \([-0{,}045,\ -0{,}008]\): toàn bộ khoảng âm; B tốt hơn A nếu metric càng lớn càng tốt.

Đừng nhầm **CI của từng mô hình** với **CI của hiệu**. Hai CI accuracy có thể chồng lấn nhưng CI của chênh lệch ghép cặp vẫn không chứa 0, hoặc ngược lại. Câu hỏi so sánh trực tiếp nên dùng phân phối của \(\Delta\).

### 4.5. Ý nghĩa thực tế khác ý nghĩa thống kê

Giả sử CI 95% của mức cải thiện macro-F1 là \([0{,}001,\ 0{,}004]\). Khoảng hoàn toàn dương nhưng cải thiện chỉ từ 0,1 đến 0,4 điểm phần trăm. Nếu chi phí suy luận tăng 80%, lợi ích có thể không đáng với sản phẩm.

Nên định nghĩa **mức cải thiện tối thiểu có ý nghĩa thực tế** \(\delta_{\mathrm{practical}}\) trước khi đánh giá. Ví dụ, nếu cần tăng ít nhất 1 điểm phần trăm, CI \([0{,}001,\ 0{,}004]\) không hỗ trợ mức cải thiện đó dù CI không chứa 0.

## 5. Chọn đúng đơn vị resampling

Đây là quyết định quan trọng nhất của bootstrap. Không phải lúc nào một hàng trong dataframe, một ảnh, một frame hoặc một token cũng là một đơn vị độc lập.

### 5.1. Bootstrap theo mẫu độc lập (i.i.d. bootstrap)

Lấy mẫu lại từng quan sát với hoàn lại là phù hợp khi các đơn vị test có thể xem là độc lập và cùng được lấy từ một quần thể mục tiêu theo thiết kế đã nêu.

Ví dụ có thể là một mẫu khách hàng độc lập cho tác vụ phân loại, nếu mỗi khách hàng chỉ đóng góp một đơn vị và không có nhóm phụ thuộc chưa được xử lý.

Không nên dùng i.i.d. bootstrap theo từng ảnh nếu một bệnh nhân có hàng trăm ảnh; những ảnh cùng bệnh nhân có thể tương quan. Cũng không nên bootstrap từng time step của chuỗi thời gian tự tương quan mạnh.

### 5.2. Stratified bootstrap

Với phân loại mất cân bằng, một số replicate i.i.d. có thể thiếu hẳn lớp hiếm. **Stratified bootstrap** lấy mẫu có hoàn lại riêng trong từng lớp và giữ nguyên số lượng quan sát mỗi lớp như test gốc.

Ưu điểm: giảm khả năng replicate không có lớp hiếm và cho CI có điều kiện theo số lượng từng lớp quan sát. Hạn chế: nó **điều kiện hóa trên tỷ lệ lớp đã quan sát**, nên không lượng hóa bất định do tỷ lệ lớp trong quần thể thay đổi.

Nếu mục tiêu là ước lượng hiệu năng theo một prevalence triển khai đã biết, stratification hoặc tái trọng số có thể phù hợp. Nếu muốn ước lượng biến thiên cả prevalence, cần một thiết kế khác và phải nói rõ quần thể mục tiêu.

### 5.3. Cluster bootstrap

Khi nhiều quan sát thuộc cùng một nhóm, lấy mẫu lại **cụm** (*cluster*) thay vì từng hàng:

- Nhiều ảnh thuộc cùng bệnh nhân/sản phẩm.
- Nhiều đoạn âm thanh thuộc cùng người nói hoặc bản ghi.
- Nhiều câu thuộc cùng tài liệu/hội thoại.
- Nhiều thiết bị thuộc cùng nhà máy hoặc địa điểm.

Quy trình:

1. Liệt kê \(G\) cluster độc lập.
2. Lấy mẫu lại \(G\) cluster có hoàn lại.
3. Giữ **toàn bộ các quan sát** của cluster được chọn, kể cả khi một cluster được chọn nhiều lần.
4. Dùng cùng danh sách cluster/quan sát cho cả hai mô hình.
5. Tính lại metric và hiệu.

Nếu cluster có kích thước khác nhau, việc nối toàn bộ bản ghi có thể khiến cluster lớn đóng góp nhiều hơn. Điều này phù hợp khi metric đích là theo **quan sát**; nếu mỗi cluster phải có trọng số bằng nhau, hãy tính metric ở cấp cluster rồi tổng hợp theo quy tắc được định nghĩa trước. Hai mục tiêu estimand khác nhau.

### 5.4. Block bootstrap cho chuỗi thời gian

Trong chuỗi thời gian, các điểm liền kề thường tự tương quan. Lấy mẫu từng timestamp độc lập phá vỡ cấu trúc thời gian và tạo CI quá hẹp.

Một cách tiếp cận là **moving block bootstrap** hoặc stationary bootstrap:

- Chia chuỗi thành các block liên tiếp.
- Lấy mẫu các block có hoàn lại để tạo chuỗi giả lập.
- Chọn độ dài block đủ giữ phụ thuộc ngắn hạn có ý nghĩa.
- Tính lại metric theo đúng chân trời dự báo hoặc đơn vị thời gian.

Độ dài block là siêu tham số của phép bootstrap; cần biện minh và có thể làm sensitivity analysis. Với dữ liệu có mùa vụ, nhiều chuỗi thiết bị hoặc thay đổi chế độ, cần thiết kế block/cluster phù hợp. **Không được trộn block qua ranh giới train/test** hoặc làm lộ tương lai khi xây dựng đánh giá dự báo.

### 5.5. Query bootstrap cho retrieval

Với semantic search, image retrieval hoặc speaker retrieval, metric thường được tính **theo query** rồi trung bình. Đơn vị resampling tự nhiên có thể là query độc lập:

1. Lấy mẫu query có hoàn lại.
2. Giữ gallery cố định nếu câu hỏi là độ bất định theo quần thể query khi index đã cố định.
3. Tính lại Recall@k, MRR hoặc mAP trên các query được lấy.
4. Với so sánh A/B, dùng đúng các query được lấy cho cả hai hệ thống.

CI này là **có điều kiện trên gallery cố định**. Nếu muốn lượng hóa cả độ bất định do gallery, bài toán phức tạp hơn vì các query cùng phụ thuộc vào tập ứng viên chung. Cần thiết kế hai chiều hoặc lấy mẫu ở đơn vị thực thể phù hợp, rồi kiểm tra định nghĩa retrieval metric. Không được tự động bootstrap từng cặp query–gallery như các quan sát độc lập.

## 6. Ví dụ Python: percentile CI cho một metric

Ví dụ dùng NumPy và scikit-learn để tính accuracy và macro-F1 trên dự đoán đã có. Đây là **bootstrap trên tập test có sẵn**, không huấn luyện lại mô hình.

### 6.1. Hàm bootstrap tổng quát

```python
import numpy as np
from sklearn.metrics import accuracy_score, f1_score


def bootstrap_metric_ci(
    y_true,
    y_pred,
    metric_fn,
    n_boot=5000,
    alpha=0.05,
    seed=2026,
):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    if y_true.shape[0] != y_pred.shape[0]:
        raise ValueError("y_true và y_pred phải cùng số mẫu")
    n = y_true.shape[0]
    if n == 0:
        raise ValueError("Tập đánh giá rỗng")
    if n_boot < 100:
        raise ValueError("n_boot quá nhỏ cho CI thực hành")
    if not (0 < alpha < 1):
        raise ValueError("alpha phải thuộc (0, 1)")

    rng = np.random.default_rng(seed)
    observed = metric_fn(y_true, y_pred)
    values = np.empty(n_boot, dtype=float)

    for b in range(n_boot):
        idx = rng.integers(0, n, size=n)
        values[b] = metric_fn(y_true[idx], y_pred[idx])

    ci = np.quantile(values, [alpha / 2, 1 - alpha / 2])
    se = values.std(ddof=1)
    return {
        "estimate": float(observed),
        "se": float(se),
        "ci": (float(ci[0]), float(ci[1])),
        "replicates": values,
    }


# Ví dụ: nhãn và dự đoán giả lập, không phải kết quả thực nghiệm.
y_true = np.array([0, 1, 2, 1, 0, 2, 1, 0, 2, 1] * 20)
y_pred = np.array([0, 1, 1, 1, 0, 2, 0, 0, 2, 1] * 20)

acc_result = bootstrap_metric_ci(
    y_true, y_pred, accuracy_score, n_boot=5000, seed=11
)
macro_f1_fn = lambda yt, yp: f1_score(
    yt, yp, labels=[0, 1, 2], average="macro", zero_division=0
)
f1_result = bootstrap_metric_ci(
    y_true, y_pred, macro_f1_fn, n_boot=5000, seed=11
)

print("Accuracy:", acc_result["estimate"], acc_result["ci"])
print("Macro-F1:", f1_result["estimate"], f1_result["ci"])
```

Trong macro-F1, truyền danh sách \`labels\` cố định để quy tắc tính nhất quán giữa các replicate. Nếu một lớp vắng trong replicate, \`zero_division=0\` sẽ xử lý mẫu số bằng 0 theo quy ước của thư viện; lựa chọn này có ảnh hưởng đến phân phối bootstrap. Có thể dùng stratified bootstrap nếu muốn giữ số lượng từng lớp cố định, nhưng phải ghi rõ estimand đã thay đổi.

### 6.2. Stratified bootstrap cho phân loại

Hàm dưới đây lấy mẫu lại trong từng lớp và giữ nguyên số lượng mẫu theo lớp:

```python
import numpy as np


def stratified_bootstrap_indices(y_true, rng):
    y_true = np.asarray(y_true)
    parts = []
    for label in np.unique(y_true):
        class_idx = np.flatnonzero(y_true == label)
        sampled = rng.choice(
            class_idx, size=len(class_idx), replace=True
        )
        parts.append(sampled)
    return np.concatenate(parts)


def paired_stratified_bootstrap_ci(
    y_true, pred_a, pred_b, metric_fn,
    n_boot=5000, alpha=0.05, seed=2026,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)
    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Nhãn và hai dự đoán phải cùng số mẫu")

    rng = np.random.default_rng(seed)
    observed = metric_fn(y_true, pred_a) - metric_fn(y_true, pred_b)
    diffs = np.empty(n_boot, dtype=float)

    for b in range(n_boot):
        idx = stratified_bootstrap_indices(y_true, rng)
        diffs[b] = (
            metric_fn(y_true[idx], pred_a[idx])
            - metric_fn(y_true[idx], pred_b[idx])
        )

    ci = np.quantile(diffs, [alpha / 2, 1 - alpha / 2])
    return float(observed), (float(ci[0]), float(ci[1])), diffs
```

Stratified bootstrap trên đây giả định các **mẫu trong từng lớp là đơn vị độc lập**. Nếu nhiều mẫu thuộc cùng người, sản phẩm, phiên ghi hoặc thiết bị, phải thay bằng cluster-stratified resampling phù hợp; không áp dụng trực tiếp hàm này rồi coi CI đã xử lý phụ thuộc.

## 7. Python: paired bootstrap để so sánh hai mô hình

### 7.1. Hàm paired bootstrap cho metric bất kỳ

```python
import numpy as np


def paired_bootstrap_difference(
    y_true,
    pred_a,
    pred_b,
    metric_fn,
    n_boot=5000,
    alpha=0.05,
    seed=2026,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Ba mảng phải cùng số đơn vị đánh giá")
    n = len(y_true)
    if n == 0:
        raise ValueError("Tập đánh giá rỗng")

    observed_a = metric_fn(y_true, pred_a)
    observed_b = metric_fn(y_true, pred_b)
    observed_delta = observed_a - observed_b

    rng = np.random.default_rng(seed)
    delta_boot = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        # CÙNG chỉ số cho y_true, A và B: giữ pairing.
        idx = rng.integers(0, n, size=n)
        score_a = metric_fn(y_true[idx], pred_a[idx])
        score_b = metric_fn(y_true[idx], pred_b[idx])
        delta_boot[b] = score_a - score_b

    lower, upper = np.quantile(
        delta_boot, [alpha / 2, 1 - alpha / 2]
    )
    return {
        "score_a": float(observed_a),
        "score_b": float(observed_b),
        "delta_a_minus_b": float(observed_delta),
        "ci": (float(lower), float(upper)),
        "se": float(delta_boot.std(ddof=1)),
        "replicates": delta_boot,
    }
```

### 7.2. Dùng cho accuracy và macro-F1

```python
from sklearn.metrics import accuracy_score, f1_score

# Ví dụ giả lập: cùng y_true, mỗi mô hình dự đoán trên cùng mẫu.
rng = np.random.default_rng(42)
y_true = rng.integers(0, 3, size=600)
pred_a = y_true.copy()
pred_b = y_true.copy()

# Tạo một số lỗi khác nhau để minh họa paired comparison.
flip_a = rng.choice(len(y_true), size=45, replace=False)
flip_b = rng.choice(len(y_true), size=60, replace=False)
pred_a[flip_a] = (pred_a[flip_a] + 1) % 3
pred_b[flip_b] = (pred_b[flip_b] + 1) % 3

macro_f1_fn = lambda yt, yp: f1_score(
    yt, yp, labels=[0, 1, 2], average="macro", zero_division=0
)

result = paired_bootstrap_difference(
    y_true, pred_a, pred_b, macro_f1_fn,
    n_boot=5000, alpha=0.05, seed=2026,
)
print("A:", result["score_a"])
print("B:", result["score_b"])
print("A - B:", result["delta_a_minus_b"])
print("Paired bootstrap 95% CI:", result["ci"])
```

Nếu metric càng lớn càng tốt, \`delta_a_minus_b > 0\` có lợi cho A. CI chứa 0 có nghĩa dữ liệu chưa cho thấy chênh lệch rõ theo CI đã chọn; không được kết luận “A và B giống hệt nhau”. Muốn chứng minh tương đương hoặc không thua kém, cần thiết kế **equivalence/non-inferiority** với biên được định nghĩa trước.

### 7.3. Paired bootstrap ở cấp cluster

Giả sử mỗi bệnh nhân có nhiều ảnh. \`cluster_id\` là mã bệnh nhân cho từng ảnh; hai mô hình có dự đoán trên đúng cùng ảnh:

```python
import numpy as np


def cluster_bootstrap_indices(cluster_id, rng):
    cluster_id = np.asarray(cluster_id)
    unique_clusters = np.unique(cluster_id)
    sampled_clusters = rng.choice(
        unique_clusters,
        size=len(unique_clusters),
        replace=True,
    )
    # Nếu một cluster được lấy nhiều lần, toàn bộ bản ghi của
    # cluster đó cũng được đưa vào nhiều lần.
    return np.concatenate([
        np.flatnonzero(cluster_id == cluster)
        for cluster in sampled_clusters
    ])


def paired_cluster_bootstrap_difference(
    y_true, pred_a, pred_b, cluster_id, metric_fn,
    n_boot=3000, alpha=0.05, seed=2026,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)
    cluster_id = np.asarray(cluster_id)
    if not (
        len(y_true) == len(pred_a) == len(pred_b) == len(cluster_id)
    ):
        raise ValueError("Nhãn, dự đoán và cluster_id phải cùng độ dài")

    observed = metric_fn(y_true, pred_a) - metric_fn(y_true, pred_b)
    rng = np.random.default_rng(seed)
    values = np.empty(n_boot, dtype=float)

    for b in range(n_boot):
        idx = cluster_bootstrap_indices(cluster_id, rng)
        values[b] = (
            metric_fn(y_true[idx], pred_a[idx])
            - metric_fn(y_true[idx], pred_b[idx])
        )

    ci = np.quantile(values, [alpha / 2, 1 - alpha / 2])
    return float(observed), (float(ci[0]), float(ci[1]))
```

Ví dụ giả định này coi **cluster là đơn vị độc lập**, nhưng metric vẫn tính theo tất cả bản ghi sau khi ghép các cluster được lấy. Nếu mục tiêu là metric trung bình theo bệnh nhân, cần tổng hợp prediction/metric **ở cấp bệnh nhân** theo quy tắc đã định trước. Cluster có kích thước khác nhau khiến hai cách tính trả lời hai câu hỏi khác nhau.

## 8. Các phép kiểm định có ghép cặp liên quan

Bootstrap CI là một cách lượng hóa độ bất định. Với một số bài toán, có phép kiểm định chuyên biệt có thể bổ sung góc nhìn.

### 8.1. McNemar test cho accuracy hai mô hình trên cùng mẫu

Trong phân loại nhị phân hoặc đa lớp, nếu so accuracy của A và B trên cùng các trường hợp, lập bảng bất đồng:

| | B đúng | B sai |
| --- | ---: | ---: |
| **A đúng** | Cả hai đúng | A đúng, B sai (\(b\)) |
| **A sai** | A sai, B đúng (\(c\)) | Cả hai sai |

McNemar tập trung vào hai ô bất đồng \(b,c\), vì các trường hợp cả hai cùng đúng hoặc cùng sai không tạo khác biệt accuracy. Một thống kê xấp xỉ thường dùng:

\[
\chi^2=\frac{(b-c)^2}{b+c},
\]

hoặc bản hiệu chỉnh liên tục:

\[
\chi^2_{\mathrm{cc}}
=\frac{(|b-c|-1)^2}{b+c}.
\]

Khi số cặp bất đồng nhỏ, có thể dùng **exact binomial McNemar test** thay vì xấp xỉ chi-square. McNemar trả lời một giả thuyết kiểm định về tỷ lệ bất đồng, còn paired bootstrap cung cấp CI cho **độ lớn chênh lệch accuracy hoặc metric khác**. Hai cách bổ sung nhau, không thay thế hoàn toàn.

### 8.2. Paired permutation test

Một phép kiểm định khác là **paired permutation/randomization test**. Với mỗi đơn vị, hoán đổi ngẫu nhiên nhãn mô hình A/B (hoặc dấu của chênh lệch ở cấp đơn vị trong trường hợp phù hợp), tính lại thống kê chênh lệch và so sánh với chênh lệch quan sát. Phép thử dựa trên giả thuyết hoán đổi được dưới null; điều kiện này cần được xem xét, đặc biệt khi có cấu trúc nhóm hoặc metric phi tuyến.

Bootstrap thường nhắm đến **ước lượng phân phối và CI**; permutation test thường nhắm đến **kiểm định giả thuyết null**. Không dùng một p-value permutation thay cho CI nếu cần báo mức cải thiện và độ bất định.

### 8.3. Không nhầm bootstrap với cross-validation

| Phương pháp | Lấy mẫu/đánh giá | Mục đích |
| --- | --- | --- |
| Bootstrap trên test predictions | Lấy mẫu lại các đơn vị test đã quan sát | Ước lượng bất định của metric có điều kiện trên mô hình đã huấn luyện |
| Cross-validation | Chia dữ liệu thành nhiều fold; thường huấn luyện lại mô hình | Ước lượng hiệu năng qua nhiều split và sử dụng dữ liệu hiệu quả |
| Repeated random split | Chia và huấn luyện lại nhiều lần | Xem độ nhạy với cách chia dữ liệu |
| Multiple training seeds | Huấn luyện lại với khởi tạo/ngẫu nhiên khác | Đo biến thiên do quá trình huấn luyện |

Bootstrap dự đoán test không tự lượng hóa sự thay đổi do **huấn luyện lại mô hình**. Nếu muốn phát biểu về cả quy trình huấn luyện và quần thể test, phải bổ sung seed/split hoặc thiết kế phân cấp phù hợp.

## 9. Hai nguồn bất định: tập test và quá trình huấn luyện

### 9.1. Bootstrap trên test giữ mô hình cố định

Khi đã có checkpoint A và B, bootstrap test predictions ước lượng mức biến thiên metric do **thành phần test được lấy mẫu** theo đơn vị resampling. Nó điều kiện hóa trên:

- Các mô hình đã được huấn luyện.
- Cấu hình, preprocessing và checkpoint đã cố định.
- Tập test quan sát và cơ chế bootstrap.

Nó không trả lời trực tiếp: “nếu huấn luyện lại từ đầu với seed khác, mô hình sẽ biến thiên thế nào?”

### 9.2. Biến thiên giữa training seeds

Nếu huấn luyện cùng cấu hình \(S\) lần với các seed, có thể tính metric \(M_s\) cho từng run. Mean và độ lệch chuẩn giữa seed:

\[
\bar M_{\mathrm{seed}}=\frac{1}{S}\sum_{s=1}^{S}M_s,
\qquad
s_{\mathrm{seed}}=
\sqrt{\frac{1}{S-1}\sum_s(M_s-\bar M_{\mathrm{seed}})^2}.
\]

Khi so sánh A/B, dùng **cùng seed pair** nếu thiết kế có thể ghép cặp:

\[
d_s=M_s^A-M_s^B.
\]

Sau đó báo mean và độ biến thiên của \(d_s\). Cùng seed không làm các run hoàn toàn tương ứng nếu kiến trúc hoặc số lượng phép ngẫu nhiên khác nhau; nó chỉ là một cách giảm một phần khác biệt do seed và phải được mô tả đúng.

### 9.3. Bootstrap phân cấp

Nếu muốn phản ánh cả bất định từ **seed** và **đơn vị test**, có thể thiết kế hierarchical bootstrap:

1. Lấy mẫu lại các seed (có ghép cặp A/B theo seed).
2. Trong mỗi seed được chọn, lấy mẫu lại các đơn vị test theo mẫu độc lập/cluster/block phù hợp.
3. Tính metric hoặc hiệu A−B.
4. Tổng hợp thành phân phối bootstrap phân cấp.

Thiết kế này cần đủ số seed và đủ đơn vị độc lập; với chỉ 2–3 seed, thành phần bất định do huấn luyện được ước lượng rất kém. **Không gộp** tất cả dự đoán từ mọi seed thành \(S\times n\) hàng rồi bootstrap từng hàng như thể độc lập, vì các dự đoán từ cùng một test unit và cùng một run có cấu trúc phụ thuộc.

### 9.4. Chọn đúng câu hỏi và cách báo cáo

| Câu hỏi | Đơn vị bất định chính | Báo cáo phù hợp |
| --- | --- | --- |
| Hai checkpoint đã huấn luyện khác nhau bao nhiêu trên quần thể test? | Test units | Paired bootstrap CI trên cùng test |
| Một cấu hình huấn luyện ổn định đến đâu qua khởi tạo? | Training seeds | Mean ± SD/CI giữa seeds |
| A có cải thiện hơn B ổn định qua cả seed và test units? | Seeds và test units | Paired/hierarchical analysis, mô tả rõ hai tầng |
| Kết quả có tổng quát sang nhóm mới? | Nhóm độc lập (người, sản phẩm, thiết bị...) | Cluster bootstrap hoặc group-level split/validation |

## 10. Nhiều metric và nhiều lần so sánh

Một nghiên cứu có thể so sánh nhiều kiến trúc, optimizer, loss, regularizer và nhiều metric. Nếu chỉ báo CI hoặc p-value của cấu hình tốt nhất sau hàng trăm thử nghiệm, kết quả có thể lạc quan do **multiple comparisons** và **selection bias**.

### 10.1. Định nghĩa primary metric và so sánh chính

Trước khi chạy, xác định:

- **Primary metric** dùng để chọn mô hình.
- **Primary comparison** (ví dụ A−baseline).
- Chiều metric tốt hơn và mức cải thiện tối thiểu có ý nghĩa.
- Các metric/so sánh thứ cấp và cách điều chỉnh nếu dùng kiểm định nhiều giả thuyết.

Các metric thứ cấp nên được báo cáo nhưng tránh chọn một metric có lợi sau khi xem kết quả rồi gọi đó là mục tiêu chính ban đầu.

### 10.2. Điều chỉnh multiple testing

Nếu thực hiện nhiều kiểm định, các phương pháp thường gặp:

- **Bonferroni:** điều chỉnh mức ý nghĩa theo số kiểm định; đơn giản nhưng có thể bảo thủ.
- **Holm:** điều chỉnh tuần tự, thường ít bảo thủ hơn Bonferroni và kiểm soát family-wise error rate.
- **Benjamini–Hochberg:** kiểm soát false discovery rate trong các giả định áp dụng.

Điều chỉnh nào phù hợp phụ thuộc mục tiêu và cấu trúc giả thuyết. Bootstrap CI cũng có thể cần điều chỉnh đồng thời nếu muốn coverage đồng thời cho nhiều so sánh; CI riêng lẻ 95% cho từng metric không tạo ra một vùng tin cậy 95% cho toàn bộ bảng.

### 10.3. Test không phải validation thứ hai

Chọn mô hình, threshold, augmentation, checkpoint hoặc hyperparameter dựa trên test sẽ làm test bị tham gia vào quy trình lựa chọn. Bootstrap trên test sau đó **không xóa được selection bias**. Hãy chọn trên train/validation, cố định pipeline rồi mới đánh giá test. Nếu test đã được dùng để ra quyết định, cần một holdout độc lập mới hoặc một giao thức đánh giá lại phù hợp.

## 11. Các lưu ý theo metric

### 11.1. Accuracy và balanced accuracy

Accuracy là trung bình chỉ báo đúng/sai, thường dễ bootstrap. Với dữ liệu mất cân bằng, balanced accuracy hoặc macro-recall có thể phản ánh hiệu năng theo lớp tốt hơn. Nếu dùng stratified bootstrap, ghi rõ tỷ lệ lớp được giữ cố định.

### 11.2. Macro-F1

Macro-F1 là trung bình F1 theo lớp, là metric phi tuyến và phụ thuộc confusion matrix. Trong mỗi replicate phải tính lại toàn bộ F1; không lấy trung bình F1 từng mẫu. Nếu lớp hiếm vắng trong replicate, cần quyết định trước cách xử lý: stratified bootstrap, fixed labels và zero-division convention, hoặc một thiết kế cluster phù hợp.

### 11.3. ROC-AUC và PR-AUC

AUC phụ thuộc thứ tự xếp hạng positive/negative trên tập. Mỗi bootstrap replicate cần lấy lại nhãn và score của cùng chỉ số rồi tính lại AUC. Với lớp rất hiếm, một replicate có thể chỉ chứa một lớp khiến AUC không xác định; stratified bootstrap thường được cân nhắc, nhưng CI khi đó có điều kiện theo số positive/negative quan sát.

PR-AUC có nhiều quy ước tính diện tích (average precision hoặc nội suy đường precision-recall). Ghi rõ implementation và version thư viện.

### 11.4. Regression metrics

Với MAE, RMSE hoặc MSE, lấy mẫu lại đơn vị độc lập rồi tính lại metric. RMSE là căn bậc hai của mean squared error; không thể bootstrap bằng cách lấy trung bình các RMSE từng nhóm nếu mục tiêu là RMSE trên toàn tập. Với chuỗi thời gian, dùng block/cluster resampling thay cho i.i.d. khi có phụ thuộc.

### 11.5. Retrieval metrics

Recall@k, MRR, mAP thường tính theo query. Nếu query là đơn vị độc lập, bootstrap query và dùng cùng query IDs cho A/B. Ghi rõ gallery cố định hay được lấy mẫu lại; cách loại self-match; query không có positive được xử lý ra sao.

### 11.6. Calibration metrics

ECE (Expected Calibration Error) phụ thuộc cách chia bin và số mẫu trong từng bin; bootstrap mỗi replicate phải tính lại binning theo **quy tắc đã định trước**. Brier score và NLL có thể được tính trên từng dự đoán rồi tổng hợp; nhưng vẫn phải resample đúng đơn vị độc lập. Không xem ECE là metric duy nhất về calibration.

## 12. Ứng dụng trong năm miền dữ liệu học sâu

| Miền | Đơn vị bootstrap có thể phù hợp | Metric so sánh | Điều cần tránh |
| --- | --- | --- | --- |
| **Ảnh** | Ảnh, bệnh nhân, sản phẩm hoặc phiên chụp tùy thiết kế | Accuracy, macro-F1, mAP, IoU/Dice | Bootstrap crop/frame như độc lập khi cùng ảnh gốc/đối tượng |
| **Âm thanh** | Người nói, bản ghi, phiên thu hoặc đoạn độc lập | WER/CER, EER, mAP, macro-F1 | Đoạn cắt cùng bản thu/người nói bị xem là độc lập |
| **Văn bản** | Truy vấn, tài liệu gốc, hội thoại hoặc người dùng | Recall@k, MRR, nDCG, F1 | Paraphrase/câu cùng tài liệu bị chia qua nhiều tập |
| **Chuỗi thời gian** | Chuỗi thiết bị hoặc block thời gian | MAE, RMSE, MASE, event recall | Bootstrap từng timestamp độc lập trong chuỗi tự tương quan |
| **Đồ thị** | Graph, component, node group hoặc thời điểm cạnh tùy estimand | ROC-AUC, AP, F1, Recall@k | Lấy mẫu cạnh/nút bỏ qua phụ thuộc cấu trúc và leakage |

### 12.1. Ảnh y tế hoặc ảnh sản phẩm

Nếu một bệnh nhân có nhiều ảnh, đơn vị độc lập thường là **bệnh nhân**, không phải từng ảnh. Nếu mục tiêu là nhận diện sản phẩm mới, đơn vị có thể là mã sản phẩm. Mỗi replicate lấy các bệnh nhân/sản phẩm có hoàn lại và giữ tất cả ảnh liên quan; dự đoán A/B phải được lấy theo cùng cluster. Báo cả metric theo ảnh nếu đó là mục tiêu nghiệp vụ, nhưng CI cần phản ánh cách lấy mẫu thực tế.

### 12.2. Âm thanh và nhận dạng người nói

Một người nói có thể có nhiều câu hoặc phiên thu. Nếu mục tiêu là generalization sang người nói mới, bootstrap theo người nói; nếu mục tiêu là phiên ghi mới của người nói đã biết, có thể cần resampling theo phiên hoặc thiết kế phân cấp người nói→phiên. Với speaker verification, cặp trial có thể dùng chung đoạn ghi âm; không coi tất cả trial là độc lập nếu cùng một utterance xuất hiện ở nhiều cặp. Có thể bootstrap ở cấp speaker/utterance và tạo lại trial theo giao thức.

### 12.3. Văn bản và truy xuất

Với retrieval, query thường là đơn vị metric. Nếu nhiều query được viết bởi cùng người hoặc cùng hội thoại, có thể cần cluster bootstrap theo người/hội thoại. Nếu gallery cố định, CI là bất định do query; nếu gallery cũng là mẫu từ quần thể tài liệu, cần xem xét cả hai phía và quan hệ giữa các query.

### 12.4. Chuỗi thời gian

Với dự báo trên nhiều thiết bị, có thể bootstrap thiết bị nếu muốn suy rộng sang thiết bị mới. Nếu chỉ một chuỗi dài, block bootstrap có thể giữ một phần cấu trúc phụ thuộc. Chọn block length quá ngắn làm CI hẹp giả tạo; quá dài khiến số block độc lập ít và CI bất ổn. Cần nêu độ dài block và kiểm tra độ nhạy.

### 12.5. Đồ thị

Trong node classification transductive, các node chia train/test có thể cùng nằm trong một đồ thị và phụ thuộc qua cạnh. Bootstrap từng node độc lập có thể bỏ qua cấu trúc. Nếu mục tiêu là graph-level generalization, graph có thể là đơn vị độc lập; nếu mục tiêu là node-level, có thể cần cluster/component hoặc phương pháp resampling bảo toàn cấu trúc. Với link prediction, cạnh có chung node cũng phụ thuộc; lấy mẫu cạnh độc lập không mặc nhiên hợp lệ.

## 13. Những lỗi thường gặp khi dùng bootstrap

1. **Lấy mẫu độc lập khi dữ liệu có nhóm:** CI quá hẹp do ảnh/đoạn ghi/cửa sổ cùng nhóm tương quan.
2. **Bootstrap A và B riêng rẽ:** phá pairing dù hai mô hình dùng cùng test.
3. **Tính lại metric sai:** lấy trung bình per-sample F1 trong khi mục tiêu là macro-F1 toàn tập.
4. **Dùng test để chọn mô hình rồi bootstrap:** CI không loại bỏ selection bias.
5. **Nhầm bootstrap test với bootstrap training seeds:** bỏ qua biến thiên do huấn luyện.
6. **Số replicate quá ít:** phân vị đuôi dao động mạnh.
7. **Cỡ mẫu quá nhỏ hoặc metric rời rạc:** phân phối bootstrap có thể chỉ gồm vài giá trị, CI không ổn định.
8. **Bỏ qua lớp hiếm:** nhiều replicate không có positive, AUC không xác định hoặc F1 theo lớp không được xử lý nhất quán.
9. **Không ghi loại CI:** percentile, basic và BCa có thể khác nhau.
10. **Diễn giải CI chứa 0 là hai mô hình tương đương:** chưa đủ bằng chứng khác 0 không chứng minh equivalence.
11. **Chỉ báo p-value:** không cho biết mức cải thiện thực tế hay độ lớn chênh lệch.
12. **Bỏ qua multiple comparisons:** chọn cấu hình tốt nhất sau nhiều lần thử làm kết quả lạc quan.

## 14. Bài tập tự kiểm tra

Hãy tự giải trước khi xem đáp án. Số liệu trong các bài chỉ để luyện phương pháp.

### Bài 1 — Percentile CI

Một thống kê có 2.000 bootstrap replicates. Phân vị 2,5% là 0,81 và phân vị 97,5% là 0,89. Hãy viết CI percentile 95% và giải thích ý nghĩa đúng của khoảng này.

### Bài 2 — Paired versus unpaired

Hai mô hình A/B được đánh giá trên cùng 500 ảnh. Mỗi ảnh có dự đoán từ cả hai mô hình. Vì sao paired bootstrap phải lấy một vector chỉ số rồi dùng cho cả hai mô hình? Điều gì bị mất nếu bootstrap hai mô hình độc lập?

### Bài 3 — Chênh lệch accuracy

Trên 100 mẫu, cả hai mô hình đúng 82 mẫu; chỉ A đúng 8 mẫu; chỉ B đúng 3 mẫu; cả hai sai 7 mẫu. Tính accuracy A, accuracy B và chênh lệch A−B.

### Bài 4 — Chọn đơn vị bootstrap

Một tập test có 1.000 ảnh nhưng chỉ từ 20 bệnh nhân, mỗi bệnh nhân có 50 ảnh. Mục tiêu là suy rộng hiệu năng sang bệnh nhân mới. Có nên bootstrap 1.000 ảnh độc lập không? Nên resample ở cấp nào?

### Bài 5 — Stratified bootstrap

Một bài toán có 95% mẫu âm và 5% mẫu dương. Một số bootstrap replicate i.i.d. không có mẫu dương nên PR-AUC không xác định. Stratified bootstrap giải quyết vấn đề gì và làm thay đổi cách diễn giải CI ra sao?

### Bài 6 — Bootstrap và seed

Bạn có 5 checkpoint được huấn luyện từ 5 seed, nhưng chỉ bootstrap 10.000 lần trên test predictions của một checkpoint. Có thể kết luận độ ổn định qua seed không? Hãy nêu cách phân tích cần bổ sung.

### Bài 7 — CI chứa 0

Chênh lệch metric A−B có paired bootstrap CI 95% là \([-0{,}004,\ 0{,}012]\). Có thể kết luận A và B tương đương không? Nếu cần chứng minh A không thua B quá 0,005, cần xác định điều gì?

### Bài 8 — Multiple comparisons

Một nhóm thử 30 kiến trúc trên cùng validation, chọn kiến trúc tốt nhất rồi tính bootstrap CI trên test. Nếu họ tiếp tục thử kiến trúc dựa vào test CI, vấn đề gì xảy ra? Nên khóa quy trình nào?

### Đáp án và hướng tự đối chiếu

**Bài 1.** CI percentile 95% là **[0,81; 0,89]**. Đây là khoảng do thủ tục bootstrap percentile tạo ra theo mẫu và cơ chế resampling đã chọn. Trong diễn giải frequentist, thủ tục tạo khoảng sẽ chứa tham số đích khoảng 95% trong các lần lặp lấy mẫu tương tự nếu giả định phù hợp; không phải xác suất tham số cố định nằm trong khoảng cụ thể này là 95%.

**Bài 2.** Hai mô hình gặp cùng ảnh nên kết quả có tương quan. Dùng cùng chỉ số giữ nguyên pairing và ước lượng phân phối của hiệu trên cùng các trường hợp. Lấy mẫu độc lập phá tương quan, tạo ra một phép so sánh khác và thường bỏ mất lợi ích của thông tin ghép cặp.

**Bài 3.** Accuracy A \(=(82+8)/100=0{,}90\). Accuracy B \(=(82+3)/100=0{,}85\). Chênh lệch \(=0{,}05\), tức A hơn 5 điểm phần trăm trên tập quan sát.

**Bài 4.** Không nên bootstrap 1.000 ảnh độc lập nếu mục tiêu suy rộng sang bệnh nhân mới, vì ảnh trong cùng bệnh nhân tương quan. Hãy bootstrap **20 bệnh nhân** có hoàn lại và giữ tất cả ảnh của bệnh nhân được chọn; dùng cùng cluster được lấy cho cả hai mô hình. Tuy nhiên, chỉ 20 cluster là ít nên CI có thể bất ổn; cần thận trọng và cân nhắc thêm dữ liệu.

**Bài 5.** Stratified bootstrap lấy mẫu có hoàn lại riêng trong từng lớp, giữ số mẫu âm/dương như test gốc, nên tránh replicate không có lớp dương. CI khi đó **có điều kiện trên tỷ lệ lớp quan sát được**, không lượng hóa biến thiên prevalence của quần thể. Phải ghi rõ cách lấy mẫu.

**Bài 6.** Không. Bootstrap test predictions của một checkpoint chỉ phản ánh bất định do đơn vị test theo cơ chế đã chọn, có điều kiện trên checkpoint đó. Cần tính metric của cả 5 seed, báo mean/SD hoặc CI giữa seed; nếu so sánh A/B, ghép cặp theo seed. Nếu muốn cả hai nguồn bất định, thiết kế hierarchical bootstrap resample seed pairs và test units.

**Bài 7.** Không. CI chứa 0 chỉ cho biết chưa có bằng chứng rõ về khác biệt theo thủ tục này; không chứng minh tương đương. Muốn chứng minh A không thua B quá 0,005, phải định nghĩa **biên non-inferiority** \(\delta=0{,}005\) trước, chọn hướng kiểm định và kiểm tra cận dưới của CI một phía phù hợp lớn hơn \(-0{,}005\) (với quy ước A−B và metric càng lớn càng tốt).

**Bài 8.** Việc dùng test CI để tiếp tục chọn kiến trúc khiến test tham gia vào tối ưu hóa, gây selection bias và mất tính độc lập của đánh giá. Cần chọn kiến trúc/siêu tham số trên train-validation với ngân sách và metric đã định trước, khóa checkpoint/protocol, rồi chỉ dùng test cho đánh giá cuối. Nếu test đã bị dùng lặp để quyết định, cần một holdout mới độc lập.

## 15. Checklist trước khi công bố CI hoặc so sánh mô hình

- [ ] Đã xác định **estimand**: hiệu năng trên quần thể nào, ở cấp mẫu, nhóm, query hay thời gian?
- [ ] Đơn vị bootstrap có phản ánh cấu trúc độc lập thực tế?
- [ ] Hai mô hình có được đánh giá trên cùng đơn vị và dùng **paired resampling** khi phù hợp?
- [ ] Metric được tính lại đúng trên từng replicate, với quy tắc xử lý lớp hiếm/missing rõ ràng?
- [ ] Đã ghi loại CI (percentile/basic/BCa), mức tin cậy, số replicate, seed và thư viện?
- [ ] Đã kiểm tra độ ổn định của phân vị khi tăng số replicate?
- [ ] Đã phân biệt bất định do test sample với biến thiên do training seed/split?
- [ ] Đã xác định primary metric, mức cải thiện thực tế và xử lý multiple comparisons?
- [ ] Test chưa được dùng để chọn mô hình, threshold hoặc hyperparameter?
- [ ] Báo cả điểm ước lượng, CI của từng mô hình khi cần, và **CI của chênh lệch** cho so sánh trực tiếp?
- [ ] Đã công bố giới hạn do cỡ mẫu, cluster ít, time dependence hoặc gallery cố định?

**Ghi nhớ:** Bootstrap tạo phân phối lấy mẫu lại để ước lượng độ bất định; CI percentile/basic/BCa là những cách xây dựng khoảng khác nhau. Khi so sánh hai mô hình trên cùng dữ liệu, **paired bootstrap** giữ nguyên các cặp quan sát và tính CI trực tiếp cho hiệu metric. Điều quan trọng nhất là chọn đúng **đơn vị resampling**, phân biệt bất định từ **test** với bất định do **huấn luyện**, và khóa quy trình lựa chọn trước khi dùng test. Một chênh lệch nhỏ chỉ có giá trị khi được đặt trong cả khoảng bất định, ý nghĩa thực tế và chi phí triển khai.
