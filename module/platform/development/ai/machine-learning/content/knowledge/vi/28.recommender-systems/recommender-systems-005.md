# Matrix factorization cho phản hồi tường minh và ngầm định

Hệ gợi ý (*recommender system*) cần dự đoán người dùng có thể thích mặt hàng nào hoặc nên xếp mặt hàng nào lên đầu danh sách. Dữ liệu thường có dạng ma trận user–item rất thưa: mỗi người chỉ đánh giá hoặc tương tác với một phần nhỏ trong toàn bộ danh mục. **Matrix factorization** (phân rã ma trận) biểu diễn mỗi người dùng và mỗi mặt hàng bằng một vector ẩn có số chiều nhỏ, rồi dùng tích vô hướng giữa hai vector để ước lượng mức độ phù hợp.

Hai loại phản hồi thường gặp có bản chất khác nhau:

- **Phản hồi tường minh (explicit feedback):** người dùng trực tiếp cho điểm hoặc đánh giá, chẳng hạn rating 1–5. Giá trị quan sát thể hiện mức thích/không thích theo thang đo đã định nghĩa.
- **Phản hồi ngầm định (implicit feedback):** hệ thống quan sát hành vi như xem, nhấp, mua, nghe hoặc thêm vào danh sách. Hành vi cho biết một mức độ quan tâm, nhưng không nhất thiết xác nhận người dùng thích hay không thích.

Vì vậy, không nên dùng cùng một cách diễn giải cho ô chưa có dữ liệu. Với rating tường minh, ô trống thường là chưa biết rating. Với tương tác ngầm định, việc không thấy tương tác có thể được mô hình hóa như preference mặc định bằng 0 nhưng với confidence thấp, chứ không phải bằng chứng chắc chắn rằng người dùng không thích mặt hàng.

Trong mô-đun **AI_MACHINE_LEARNING**, bài này xây dựng hai mục tiêu học riêng cho hai loại phản hồi, giải thích SGD và ALS, hướng dẫn đánh giá và nêu các giới hạn khi triển khai hệ gợi ý.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Biểu diễn dữ liệu gợi ý dưới dạng ma trận user–item thưa.
2. Giải thích giả định hạng thấp và vector nhân tố ẩn.
3. Xây dựng hàm dự đoán rating có bias cho phản hồi tường minh.
4. Mô tả hàm mất mát và cập nhật tham số bằng SGD hoặc ALS.
5. Phân biệt preference và confidence trong mô hình phản hồi ngầm định.
6. Giải thích mục tiêu weighted matrix factorization cho implicit feedback.
7. Chọn metric phù hợp: RMSE/MAE cho rating và Precision@K, Recall@K, MAP hoặc NDCG@K cho xếp hạng.
8. Tránh leakage, xử lý cold start và theo dõi chất lượng gợi ý sau triển khai.

## 1. Ma trận user–item và bài toán dữ liệu thưa

### 1.1. Biểu diễn dữ liệu

Giả sử có \(m\) người dùng và \(n\) mặt hàng. Ma trận phản hồi:

\[
R\in\mathbb{R}^{m\times n},
\]

trong đó \(R_{ui}\) là rating của người dùng \(u\) cho mặt hàng \(i\), nếu quan sát được.

Ví dụ:

| Người dùng / Mặt hàng | Phim A | Phim B | Phim C | Phim D |
| --- | ---: | ---: | ---: | ---: |
| U1 | 5 | 3 | ? | ? |
| U2 | ? | 4 | 2 | ? |
| U3 | 1 | ? | 5 | 4 |

Dấu ? nghĩa là chưa quan sát được phản hồi. Nó không tự động có nghĩa rating bằng 0 hoặc người dùng không thích.

Trong hệ thống lớn, số người dùng và mặt hàng có thể rất lớn trong khi mỗi người chỉ tương tác với vài chục hoặc vài trăm mặt hàng. Ma trận vì thế rất thưa. Lưu ma trận dense sẽ lãng phí bộ nhớ; thực tế thường lưu danh sách tương tác hoặc sparse matrix.

### 1.2. Ý tưởng hạng thấp

Matrix factorization giả định ma trận phản hồi có thể được xấp xỉ bằng tích của hai ma trận hạng thấp:

\[
R\approx PQ^\mathsf{T},
\]

trong đó:

- \(P\in\mathbb{R}^{m\times k}\): mỗi hàng là vector nhân tố ẩn của một người dùng.
- \(Q\in\mathbb{R}^{n\times k}\): mỗi hàng là vector nhân tố ẩn của một mặt hàng.
- \(k\) là số chiều latent factors, thường nhỏ hơn nhiều so với \(m\) và \(n\).

Dự đoán cơ bản:

\[
\hat r_{ui}=p_u^\mathsf{T}q_i
=\sum_{f=1}^{k}p_{uf}q_{if}.
\]

Mỗi chiều ẩn có thể phản ánh một xu hướng tiềm ẩn như thể loại, phong cách, mức giá hoặc sở thích, nhưng các chiều không được gắn nhãn trước. Không nên mặc định một latent factor cụ thể có ý nghĩa nghiệp vụ rõ ràng chỉ từ trị số của nó.

### 1.3. Ví dụ tính tích vô hướng

Giả sử vector của người dùng U1 là:

\[
p_{U1}=[0{,}5,\ 1{,}0]
\]

và vector của phim A là:

\[
q_A=[1{,}2,\ 0{,}4].
\]

Điểm dự đoán cơ bản:

\[
\hat r_{U1,A}=0{,}5(1{,}2)+1{,}0(0{,}4)=1{,}0.
\]

Đây là điểm latent trước khi thêm bias hoặc hiệu chỉnh theo thang rating. Nó không nhất thiết nằm trong khoảng 1–5.

### 1.4. Bias của người dùng và mặt hàng

Rating thường chịu ảnh hưởng của xu hướng chung:

- Một người dùng thường chấm điểm cao hơn người khác.
- Một bộ phim có thể được nhiều người đánh giá cao hơn mặt bằng chung.

Mô hình có bias:

\[
\boxed{
\hat r_{ui}=\mu+b_u+b_i+p_u^\mathsf{T}q_i
}
\]

trong đó:

- \(\mu\): rating trung bình toàn tập train.
- \(b_u\): độ lệch riêng của người dùng \(u\).
- \(b_i\): độ lệch riêng của mặt hàng \(i\).
- \(p_u,q_i\): vector latent factors.

Bias giúp mô hình phân biệt xu hướng chấm điểm chung với sở thích tương tác cụ thể giữa người dùng và mặt hàng.

## 2. Matrix factorization cho phản hồi tường minh

### 2.1. Dữ liệu tường minh

Ví dụ phản hồi tường minh:

- Người dùng chấm phim từ 1 đến 5 sao.
- Học viên đánh giá khóa học từ 1 đến 10.
- Khách hàng cho điểm sản phẩm sau khi mua.

Giá trị rating là quan sát trực tiếp trên một thang đo. Nếu một người chưa đánh giá phim, ta không biết họ sẽ cho mấy điểm; không thể tự điền 0 như một rating thật.

Gọi \(\Omega\) là tập các cặp user–item đã có rating. Hàm mất mát bình phương có regularization:

\[
\mathcal{L}=
\sum_{(u,i)\in\Omega}
\left(r_{ui}-\mu-b_u-b_i-p_u^\mathsf{T}q_i\right)^2
+
\lambda\left(
\sum_u\|p_u\|_2^2+
\sum_i\|q_i\|_2^2+
\sum_u b_u^2+
\sum_i b_i^2
\right).
\]

Chỉ các rating đã quan sát mới xuất hiện trong tổng sai số. Regularization phạt vector và bias quá lớn, giúp hạn chế quá khớp, đặc biệt khi mỗi người dùng hoặc mặt hàng có ít rating.

### 2.2. Vì sao cần regularization?

Nếu chỉ tối thiểu hóa sai số train, mô hình có thể tăng số chiều hoặc làm vector có trị số lớn để khớp các rating đã thấy. Kết quả có thể rất tốt trên train nhưng dự đoán kém cho các cặp chưa quan sát.

Tham số \(\lambda\) điều khiển mức phạt:

- \(\lambda\) quá nhỏ: mô hình linh hoạt nhưng dễ overfit.
- \(\lambda\) quá lớn: vector bị co về gần 0, mô hình có thể underfit.

Chọn \(\lambda\), số latent factors và learning rate bằng validation; không chọn theo test cuối.

### 2.3. Stochastic Gradient Descent (SGD)

SGD cập nhật tham số sau từng rating hoặc từng mini-batch. Với một cặp \((u,i)\), tính sai số:

\[
e_{ui}=r_{ui}-\hat r_{ui}.
\]

Với learning rate \(\eta\), một dạng cập nhật:

\[
b_u\leftarrow b_u+\eta(e_{ui}-\lambda b_u),
\]

\[
b_i\leftarrow b_i+\eta(e_{ui}-\lambda b_i),
\]

\[
p_u\leftarrow p_u+\eta(e_{ui}q_i-\lambda p_u),
\]

\[
q_i\leftarrow q_i+\eta(e_{ui}p_u^{\text{old}}-\lambda q_i).
\]

Ở cập nhật \(q_i\), dùng vector \(p_u\) trước khi cập nhật để tránh trộn hai phiên bản tham số trong cùng một bước.

Quy trình:

1. Khởi tạo vector và bias nhỏ, thường ngẫu nhiên.
2. Duyệt các rating quan sát được.
3. Tính rating dự đoán và sai số.
4. Cập nhật bias và vector theo gradient.
5. Lặp nhiều epoch, theo dõi loss trên validation.
6. Dừng hoặc giảm learning rate nếu validation không còn cải thiện.

SGD đơn giản và dễ cập nhật theo mini-batch, nhưng kết quả phụ thuộc learning rate, thứ tự dữ liệu, khởi tạo và số epoch.

### 2.4. Alternating Least Squares (ALS) cho rating

ALS tối ưu luân phiên hai nhóm tham số:

1. Giữ \(Q\) và bias mặt hàng cố định, giải các vector/bias người dùng.
2. Giữ \(P\) và bias người dùng cố định, giải các vector/bias mặt hàng.
3. Lặp lại đến khi hội tụ hoặc hết số vòng.

Khi một nhóm tham số được cố định, bài toán theo nhóm còn lại là least squares có regularization. Các người dùng (hoặc mặt hàng) có thể được cập nhật song song vì mỗi bài toán con độc lập khi nhóm tham số đối diện đã cố định.

ALS hữu ích khi muốn tận dụng phép giải hệ tuyến tính và chạy song song; chi phí mỗi vòng phụ thuộc số người dùng, mặt hàng, số rating quan sát và số latent factors. Không có thuật toán tối ưu nào nhanh hơn trong mọi tình huống: SGD thường dễ cập nhật online hơn, còn ALS có thể thuận lợi cho batch training quy mô lớn.

## 3. Phản hồi ngầm định: preference và confidence

### 3.1. Hành vi không phải rating

Phản hồi ngầm định thường được suy ra từ:

- Lượt xem hoặc thời gian xem.
- Click vào sản phẩm.
- Thêm vào giỏ hoặc wishlist.
- Mua hàng, nghe nhạc, hoàn thành bài học.
- Quay lại sử dụng hoặc tương tác lặp lại.

Các sự kiện này khác nhau về cường độ. Một lượt hiển thị không có click là tín hiệu yếu; một lần mua có thể là tín hiệu mạnh hơn. Tuy nhiên, click cũng có thể do tò mò, mua có thể do nhu cầu bắt buộc, và không click có thể do người dùng chưa nhìn thấy mặt hàng.

Do đó, implicit feedback không nên diễn giải như rating tường minh. Ta thường xây dựng hai đại lượng:

- **Preference \(p_{ui}\):** người dùng có biểu hiện quan tâm đến item hay không.
- **Confidence \(c_{ui}\):** mức tin cậy hoặc trọng số dành cho preference đó.

### 3.2. Preference nhị phân

Một cách biểu diễn phổ biến:

\[
p_{ui}=
\begin{cases}
1 & \text{nếu có tương tác được ghi nhận},\\
0 & \text{nếu chưa ghi nhận tương tác}.
\end{cases}
\]

Giá trị 0 ở đây là preference mặc định trong mô hình, không có nghĩa người dùng đã chủ động đánh giá item là không thích.

### 3.3. Confidence theo cường độ tương tác

Gọi \(r_{ui}\) là cường độ tương tác không âm, ví dụ số lần click hoặc số lần nghe sau khi đã gộp theo user–item. Một dạng confidence:

\[
c_{ui}=1+\alpha r_{ui},
\]

với \(\alpha>0\) điều khiển mức tăng confidence.

Nếu không có tương tác, \(r_{ui}=0\) và \(c_{ui}=1\). Nếu tương tác nhiều lần, confidence tăng lên. Trong thực tế có thể biến đổi số đếm bằng \(\log(1+r_{ui})\), TF-IDF hoặc BM25 để giảm ảnh hưởng của người dùng hoạt động quá nhiều và mặt hàng quá phổ biến.

Confidence không phải xác suất người dùng thích item. Nó là trọng số trong hàm mục tiêu, phản ánh mức tin cậy tương đối của quan sát.

### 3.4. Vì sao không coi mọi ô trống là negative chắc chắn?

Một cặp user–item không có tương tác có thể do:

- Người dùng chưa từng nhìn thấy item.
- Item chưa được hiển thị trong phiên đó.
- Người dùng chưa có thời gian tương tác.
- Item không phù hợp hoặc thực sự không được thích.

Không có log hiển thị hoặc cơ hội tiếp xúc, ta không thể phân biệt các nguyên nhân này. Vì vậy, trong weighted implicit factorization, các cặp không quan sát thường có preference mặc định 0 nhưng confidence thấp hơn nhiều so với các tương tác được ghi nhận.

## 4. Weighted Matrix Factorization cho implicit feedback

### 4.1. Hàm mục tiêu

Mô hình implicit thường dùng vector người dùng \(x_u\) và vector mặt hàng \(y_i\). Điểm preference dự đoán:

\[
\hat p_{ui}=x_u^\mathsf{T}y_i.
\]

Hàm mục tiêu weighted squared error:

\[
\boxed{
\mathcal{L}=
\sum_{u,i}c_{ui}
\left(p_{ui}-x_u^\mathsf{T}y_i\right)^2
+
\lambda\left(
\sum_u\|x_u\|_2^2+
\sum_i\|y_i\|_2^2
\right)
}
\]

Khác với explicit objective chỉ cộng sai số trên tập rating quan sát \(\Omega\), implicit objective có cả các cặp không quan sát với confidence cơ sở thấp. Cách viết tổng trên mọi cặp là khái niệm; triển khai hiệu quả khai thác ma trận sparse và cấu trúc confidence nền để không phải lưu một ma trận dense.

### 4.2. Ví dụ confidence

Giả sử \(\alpha=10\) và \(r_{ui}\) là số lần tương tác:

| Cặp user–item | Số tương tác \(r_{ui}\) | Preference \(p_{ui}\) | Confidence \(c_{ui}=1+10r_{ui}\) |
| --- | ---: | ---: | ---: |
| U1–A | 0 | 0 | 1 |
| U1–B | 1 | 1 | 11 |
| U1–C | 4 | 1 | 41 |

Mô hình chú ý mạnh hơn tới cặp U1–C vì có nhiều tương tác. Tuy nhiên, confidence 41 không có nghĩa xác suất thích C là 41 lần hoặc 41%.

### 4.3. Tối ưu bằng ALS

ALS cho implicit feedback lần lượt cố định ma trận item factors và giải vector người dùng, sau đó cố định user factors và giải vector item.

Với một người dùng \(u\), cập nhật vector người dùng có dạng:

\[
x_u=
\left(Y^\mathsf{T}C_uY+\lambda I\right)^{-1}
Y^\mathsf{T}C_up_u,
\]

trong đó:

- \(Y\) là ma trận các item factors.
- \(C_u\) là ma trận đường chéo confidence của các item đối với user \(u\).
- \(p_u\) là vector preference của user \(u\).
- \(I\) là ma trận đơn vị.

Sau đó cập nhật item factors tương tự bằng cách cố định \(X\) và giải theo từng item.

Điểm quan trọng là \(C_u\) chứa confidence cho cả item đã tương tác và item chưa quan sát. Với phần lớn item không quan sát, confidence cơ sở giống nhau; triển khai có thể dùng đại số ma trận để xử lý phần nền này hiệu quả thay vì tạo ma trận confidence dense cho từng user.

### 4.4. Tác động của alpha và regularization

- \(\alpha\) lớn: tương tác quan sát được có trọng số cao hơn so với các cặp không quan sát; mô hình có thể tập trung mạnh vào lịch sử đã ghi nhận.
- \(\alpha\) nhỏ: khác biệt confidence giữa cặp có và không có tương tác giảm.
- \(\lambda\) lớn: regularization mạnh hơn, giảm độ lớn latent factors.
- Số latent factors lớn: mô hình biểu diễn linh hoạt hơn nhưng tăng chi phí và nguy cơ overfit.

Các tham số này cần được chọn bằng validation theo mục tiêu xếp hạng. Không nên chọn alpha chỉ từ tỷ lệ tương tác trong dữ liệu mà không xem kết quả thực nghiệm.

## 5. So sánh explicit và implicit matrix factorization

| Tiêu chí | Explicit feedback | Implicit feedback |
| --- | --- | --- |
| Dữ liệu | Rating/điểm đánh giá trực tiếp | Click, view, purchase, play, dwell time |
| Ý nghĩa quan sát | Mức đánh giá trên thang đo | Bằng chứng hành vi hoặc quan tâm |
| Ô không quan sát | Rating chưa biết | Không ghi nhận tương tác; không chắc là không thích |
| Mục tiêu | Dự đoán rating | Xếp hạng item theo preference/độ phù hợp |
| Hàm mất mát thường dùng | Sai số rating trên các cặp đã quan sát + regularization | Sai số có trọng số trên cả cặp quan sát và chưa quan sát |
| Trọng số | Có thể đồng nhất hoặc điều chỉnh theo độ tin cậy rating | Confidence tăng theo cường độ tương tác |
| Thuật toán | SVD/SGD/ALS cho rating | Weighted ALS, BPR hoặc mô hình ranking khác |
| Metric | RMSE, MAE | Recall@K, Precision@K, MAP@K, NDCG@K |
| Rủi ro | Rating thiên lệch theo người dùng, ít rating | Exposure bias, popularity bias, missing-not-at-random |

Một thuật toán tên SVD trong thư viện có thể là biến thể matrix factorization được tối ưu cho rating, không nhất thiết là phép phân rã SVD tuyến tính đầy đủ của một ma trận đã điền giá trị. Cần đọc đúng định nghĩa estimator và hàm mục tiêu.

## 6. Xây dựng dữ liệu và tránh leakage

### 6.1. Chuẩn bị explicit ratings

Một bảng rating thường có các cột:

| user_id | item_id | rating | timestamp |
| --- | --- | ---: | --- |
| U1 | I7 | 5 | 2026-01-10 |
| U1 | I3 | 3 | 2026-01-13 |
| U2 | I7 | 4 | 2026-01-15 |

Kiểm tra:

- Rating có nằm trong thang cho phép không?
- Một user–item có nhiều rating không? Nếu có, cần quy tắc lấy rating mới nhất hoặc tổng hợp.
- Timestamp có đúng múi giờ và đúng thứ tự không?
- Người dùng hoặc item chỉ xuất hiện trong test có cần được đánh giá riêng như cold start không?

### 6.2. Chuẩn bị implicit interactions

Với dữ liệu hành vi, có thể gộp sự kiện theo user–item:

- Đếm số lần tương tác.
- Gán trọng số theo loại hành động, ví dụ purchase cao hơn view.
- Giảm trọng số sự kiện cũ bằng decay theo thời gian.
- Loại bot, sự kiện trùng hoặc sự kiện do hệ thống tạo tự động.

Ví dụ cường độ:

\[
r_{ui}=w_{\text{view}}n_{\text{view}}
+w_{\text{click}}n_{\text{click}}
+w_{\text{purchase}}n_{\text{purchase}}.
\]

Các trọng số phải dựa trên ý nghĩa nghiệp vụ và được kiểm tra trên validation. Không nên cộng mọi event count thô nếu chúng có tần suất và ý nghĩa rất khác nhau.

### 6.3. Chia tập theo thời gian

Với hệ gợi ý, chia ngẫu nhiên từng dòng có thể gây leakage. Ví dụ, một người dùng có tương tác tháng 3 ở train nhưng tương tác tháng 1 ở test; mô hình được đánh giá trên quá khứ trong khi đã học hành vi tương lai.

Một cách chia phù hợp hơn cho dự đoán tương lai:

1. Chọn mốc thời gian \(t\).
2. Dùng tương tác trước \(t\) làm train.
3. Dùng tương tác trong khoảng sau \(t\) làm validation/test.
4. Chỉ dùng thông tin user/item và tương tác có sẵn tại thời điểm dự đoán.

Nếu mục tiêu là warm-start, test nên có user và item đã xuất hiện trong train nhưng giữ lại các tương tác tương lai. Nếu muốn đánh giá cold-start, cần tạo split riêng cho user mới hoặc item mới.

### 6.4. Exposure bias và negative sampling

Không click không đồng nghĩa không thích. Người dùng chỉ có thể tương tác với item họ được hiển thị. Dữ liệu implicit vì vậy chịu ảnh hưởng của hệ thống xếp hạng hoặc chính sách hiển thị cũ.

Khi tạo negative samples để đánh giá ranking:

- Chỉ lấy negative từ item có thể được xem hoặc từ danh mục ứng viên hợp lý nếu có log exposure.
- Ghi rõ negative được lấy ngẫu nhiên hay theo popularity.
- Không lấy item đã tương tác dương trong tương lai làm negative cho người dùng đó.
- Dùng cùng candidate set khi so sánh mô hình.

Metric trên negative samples ngẫu nhiên có thể cao hơn nhiều so với ranking trên toàn bộ catalog. Cần mô tả cách tạo candidate set để người đọc hiểu kết quả.

## 7. Đánh giá explicit matrix factorization

### 7.1. RMSE và MAE

Với các rating test:

\[
RMSE=
\sqrt{\frac{1}{N}
\sum_{(u,i)\in\Omega_{\text{test}}}
(r_{ui}-\hat r_{ui})^2},
\]

\[
MAE=
\frac{1}{N}
\sum_{(u,i)\in\Omega_{\text{test}}}
|r_{ui}-\hat r_{ui}|.
\]

RMSE phạt sai số lớn mạnh hơn MAE. Cả hai đo độ chính xác dự đoán rating, nhưng không trực tiếp đo chất lượng danh sách top-K.

### 7.2. Baseline cần có

So sánh matrix factorization với các baseline:

- Global mean: dự đoán rating trung bình.
- User mean: dự đoán theo mức chấm điểm trung bình của user.
- Item mean: dự đoán theo rating trung bình của item.
- Bias-only model: \(\mu+b_u+b_i\), chưa có latent factors.

Nếu matrix factorization phức tạp không cải thiện đáng kể so với bias-only model, cần xem lại số latent factors, regularization hoặc chất lượng dữ liệu.

### 7.3. Ví dụ dùng Surprise

Thư viện Surprise cung cấp estimator `SVD` cho rating tường minh. Ví dụ sau dùng split ngẫu nhiên để minh họa API; khi đánh giá triển khai theo thời gian, cần thay bằng split theo timestamp.

~~~python
import pandas as pd
from surprise import Dataset, Reader, SVD, accuracy
from surprise.model_selection import train_test_split

# ratings có các cột: user_id, item_id, rating
reader = Reader(rating_scale=(1, 5))
data = Dataset.load_from_df(
    ratings[["user_id", "item_id", "rating"]],
    reader,
)

trainset, testset = train_test_split(
    data,
    test_size=0.20,
    random_state=42,
)

model = SVD(
    n_factors=50,
    n_epochs=30,
    lr_all=0.005,
    reg_all=0.02,
    random_state=42,
)
model.fit(trainset)

predictions = model.test(testset)
rmse = accuracy.rmse(predictions, verbose=False)
mae = accuracy.mae(predictions, verbose=False)

print("RMSE:", rmse)
print("MAE:", mae)
~~~

Surprise SVD học bias và latent factors từ các rating quan sát. Khi đánh giá, không nên dùng dữ liệu test để fit scaler, chọn số factors hoặc điều chỉnh regularization. Có thể dùng cross-validation trên train để chọn siêu tham số rồi đánh giá một lần trên test cuối.

## 8. Đánh giá implicit matrix factorization

### 8.1. Vì sao RMSE thường không phải metric chính?

Implicit feedback không có rating thật để mô hình dự đoán. Mục tiêu thường là đưa item phù hợp lên đầu danh sách. Ta quan tâm thứ tự hơn là sai số giữa một con số dự đoán và rating quan sát.

Các metric top-K thường dùng:

**Precision@K**

\[
Precision@K=
\frac{\text{số item liên quan trong top-K}}{K}.
\]

**Recall@K**

\[
Recall@K=
\frac{\text{số item liên quan trong top-K}}
{\text{tổng số item liên quan trong test}}.
\]

**Discounted Cumulative Gain (DCG@K)**

\[
DCG@K=\sum_{j=1}^{K}
\frac{rel_j}{\log_2(j+1)},
\]

trong đó \(rel_j\) là mức liên quan của item ở vị trí \(j\). Với nhãn nhị phân, \(rel_j\) thường là 0 hoặc 1.

**Normalized DCG**

\[
NDCG@K=\frac{DCG@K}{IDCG@K},
\]

trong đó IDCG là DCG của thứ tự lý tưởng.

MAP@K tính trung bình Average Precision theo người dùng; nó thưởng cho việc xếp các item liên quan ở vị trí cao. Metric phù hợp tùy sản phẩm: gợi ý ít item cần precision, khám phá nhiều item cần recall, còn vị trí đầu danh sách quan trọng thì NDCG hữu ích.

### 8.2. Đánh giá theo người dùng

Với mỗi user:

1. Tạo danh sách item ứng viên không thuộc lịch sử train.
2. Chấm điểm từng item ứng viên.
3. Lấy top-K item.
4. So sánh top-K với các item có tương tác dương trong giai đoạn test.
5. Tính metric cho user đó rồi lấy trung bình qua các user đủ điều kiện.

Nên báo rõ cách xử lý user không có item dương trong test. Một quy tắc phổ biến là bỏ họ khỏi mẫu số Recall@K, đồng thời báo số user được đánh giá. Không nên lặng lẽ gán Recall bằng 0 hoặc 1 nếu chưa định nghĩa chính sách.

### 8.3. Ví dụ hàm Precision@K, Recall@K và NDCG@K

~~~python
import numpy as np

def precision_at_k(recommended_items, relevant_items, k):
    top_k = recommended_items[:k]
    if k == 0:
        return 0.0
    return len(set(top_k) & set(relevant_items)) / k

def recall_at_k(recommended_items, relevant_items, k):
    if not relevant_items:
        return np.nan
    top_k = recommended_items[:k]
    return len(set(top_k) & set(relevant_items)) / len(relevant_items)

def ndcg_at_k(recommended_items, relevant_items, k):
    top_k = recommended_items[:k]
    dcg = sum(
        1.0 / np.log2(rank + 2)
        for rank, item in enumerate(top_k)
        if item in relevant_items
    )
    ideal_hits = min(len(relevant_items), k)
    if ideal_hits == 0:
        return np.nan
    idcg = sum(
        1.0 / np.log2(rank + 2)
        for rank in range(ideal_hits)
    )
    return dcg / idcg

recommended = ["I7", "I2", "I9", "I4"]
relevant_in_test = {"I2", "I4"}

print("Precision@3:", precision_at_k(recommended, relevant_in_test, 3))
print("Recall@3:", recall_at_k(recommended, relevant_in_test, 3))
print("NDCG@3:", ndcg_at_k(recommended, relevant_in_test, 3))
~~~

Đây là metric minh họa cho một user với relevance nhị phân. Trong benchmark, cần tính trên nhiều user và dùng cùng candidate set cho tất cả mô hình.

### 8.4. Các metric bổ sung

- **Coverage:** tỷ lệ catalog hoặc user mà hệ thống có thể đưa ra gợi ý.
- **Novelty:** mức độ gợi ý item ít phổ biến; có thể giúp tránh danh sách chỉ toàn item phổ biến.
- **Diversity:** mức khác biệt giữa các item trong cùng danh sách.
- **Popularity bias:** mức tập trung gợi ý vào các item phổ biến.
- **Calibration theo sở thích:** danh sách có phản ánh phân phối thể loại hoặc thuộc tính mà user quan tâm không?

Một mô hình có Recall@10 cao nhưng chỉ gợi ý các item phổ biến có thể kém hữu ích với người dùng muốn khám phá. Vì vậy, nên cân bằng relevance với diversity, novelty và mục tiêu sản phẩm.

## 9. Triển khai implicit ALS bằng Python

### 9.1. Tạo ma trận sparse

Thư viện `implicit` cung cấp triển khai ALS cho implicit feedback. Ví dụ sau giả định bảng `interactions_train` đã được chia theo thời gian và có các cột `user_id`, `item_id`, `count`. Chỉ dữ liệu train được dùng để tạo ma trận và fit mô hình.

~~~python
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from implicit.als import AlternatingLeastSquares

# interactions_train chỉ chứa tương tác trước mốc thời gian đánh giá.
user_ids = pd.Index(interactions_train["user_id"].unique())
item_ids = pd.Index(interactions_train["item_id"].unique())

# Gộp nhiều event cùng user-item thành cường độ dương.
train_pairs = (
    interactions_train
    .groupby(["user_id", "item_id"], as_index=False)["count"]
    .sum()
)
user_rows = user_ids.get_indexer(train_pairs["user_id"])
item_cols = item_ids.get_indexer(train_pairs["item_id"])

strength = np.log1p(train_pairs["count"].to_numpy()).astype(np.float32)

user_items = coo_matrix(
    (strength, (user_rows, item_cols)),
    shape=(len(user_ids), len(item_ids)),
    dtype=np.float32,
).tocsr()
~~~

Ma trận đầu vào có hướng **user × item**: mỗi hàng là một user, mỗi cột là một item. Các giá trị dương biểu diễn cường độ tương tác đã biến đổi. Các cặp không xuất hiện trong ma trận sparse được xử lý như preference mặc định 0 với confidence nền theo mô hình implicit ALS.

### 9.2. Huấn luyện ALS

~~~python
model = AlternatingLeastSquares(
    factors=64,
    regularization=0.05,
    alpha=40.0,
    iterations=30,
    random_state=42,
)

model.fit(user_items)
~~~

Trong API `implicit`, ma trận user-item sparse được truyền vào `fit`; tham số `alpha` điều chỉnh trọng số confidence của các tương tác quan sát. Cách biến đổi count trước khi fit và alpha phải được chọn cùng nhau, vì log-count, count thô và trọng số theo loại event tạo ra confidence rất khác nhau. Hãy cố định phiên bản thư viện trong môi trường thực nghiệm để tái lập hành vi API.

### 9.3. Sinh gợi ý cho một user đã biết

~~~python
user_index = 0

item_indices, scores = model.recommend(
    userid=user_index,
    user_items=user_items[user_index],
    N=10,
    filter_already_liked_items=True,
)

recommended_item_ids = item_ids.take(item_indices)
recommendations = list(zip(recommended_item_ids, scores))
print(recommendations)
~~~

Hàm `recommend` trả về chỉ số item và điểm xếp hạng. Điểm này dùng để sắp thứ tự trong mô hình, không nên trình bày như xác suất người dùng mua item. Nếu cần gợi ý cho user mới hoặc item mới chưa có latent vector, cần fallback hoặc bổ sung đặc trưng nội dung.

### 9.4. Chú ý khi đánh giá với test

Khi xây `user_items`, chỉ dùng tương tác train. Với mỗi user có trong train:

- Tạo tập relevant từ tương tác dương trong test.
- Yêu cầu mô hình gợi ý top-K sau khi lọc item đã tương tác trong train.
- So sánh danh sách với relevant test.
- Tổng hợp Precision@K, Recall@K, NDCG@K qua các user có relevant test.

Nếu item trong test chưa từng xuất hiện trong train, mô hình collaborative filtering thuần túy không có vector item để gợi ý. Hãy báo tỷ lệ item cold-start và đánh giá riêng chiến lược fallback; không âm thầm bỏ qua toàn bộ item mới rồi coi đó là coverage đầy đủ.

## 10. Cold start và giới hạn của matrix factorization

### 10.1. Cold-start user

Người dùng mới chưa có lịch sử tương tác nên chưa có vector \(p_u\) hoặc \(x_u\) được học. Các hướng xử lý:

- Gợi ý phổ biến hoặc xu hướng theo ngữ cảnh.
- Thu thập sở thích ban đầu qua onboarding.
- Dùng metadata hoặc nội dung để tạo vector user ban đầu.
- Cập nhật latent vector khi người dùng có thêm tương tác.

### 10.2. Cold-start item

Item mới chưa có tương tác nên chưa có latent vector item. Có thể:

- Dùng content-based features như thể loại, mô tả, thương hiệu hoặc chủ đề.
- Khởi tạo vector từ các item tương tự.
- Tạo gợi ý khám phá có kiểm soát để thu thập tương tác.
- Dùng hybrid recommender kết hợp collaborative và content-based signals.

### 10.3. Ma trận rất thưa và người dùng ít tương tác

Người dùng chỉ có một hoặc hai tương tác cung cấp rất ít thông tin để ước lượng vector. Regularization giúp giảm quá khớp nhưng không tạo ra thông tin mới. Có thể kết hợp bias, metadata, nhóm người dùng tương tự hoặc fallback.

### 10.4. Thay đổi theo thời gian

Sở thích và catalog thay đổi. Một latent vector học từ lịch sử cũ có thể không còn phù hợp. Có thể dùng time decay, retrain định kỳ, cập nhật online hoặc đánh giá theo cửa sổ thời gian.

### 10.5. Giới hạn diễn giải

Latent factors là biến ẩn được học để tối ưu mục tiêu. Hai nghiệm có thể xoay hệ tọa độ latent mà vẫn tạo ra dự đoán gần như giống nhau. Vì vậy, không nên gắn ý nghĩa cố định cho từng chiều vector nếu chưa có phương pháp phân tích bổ sung.

## 11. Quy trình chọn mô hình và báo cáo

Một quy trình thực tế:

1. Xác định nguồn phản hồi: rating tường minh hay hành vi ngầm định.
2. Định nghĩa đơn vị user, item, thời gian và cách gộp event.
3. Tạo baseline đơn giản: global/user/item mean cho rating; popularity hoặc item co-occurrence cho implicit.
4. Chia train/validation/test theo thời gian nếu mục tiêu là dự đoán tương lai.
5. Chọn hàm mục tiêu đúng loại phản hồi.
6. Tuning latent factors, regularization, learning rate hoặc alpha bằng validation.
7. Đánh giá đúng metric: RMSE/MAE cho rating; Recall@K/NDCG@K và coverage cho ranking.
8. Đánh giá riêng warm-start, cold-start và các nhóm người dùng.
9. Theo dõi diversity, novelty, popularity bias và feedback loop.
10. Ghi phiên bản dữ liệu, feature processing, model, ngưỡng và candidate generation để tái lập.

Một bảng báo cáo mẫu:

| Mô hình | Loại phản hồi | Metric chính | Metric bổ sung | Ghi chú |
| --- | --- | --- | --- | --- |
| Bias-only | Explicit | RMSE, MAE | Sai số theo user/item | Baseline |
| MF-SGD | Explicit | RMSE, MAE | Sai số theo độ phổ biến | Rating prediction |
| MF-ALS implicit | Implicit | Recall@K, NDCG@K | Coverage, novelty | Top-K ranking |
| Popularity | Implicit | Recall@K, NDCG@K | Coverage | Baseline đơn giản |

Không so RMSE của mô hình explicit với Recall@K của mô hình implicit như thể cùng một thang điểm. Chúng trả lời những câu hỏi đánh giá khác nhau.

## 12. Bài tập tự luyện

Hãy tự giải trước khi xem gợi ý đối chiếu.

### Bài 1 — Nhận diện loại phản hồi

Một nền tảng phim có hai nguồn dữ liệu:

- Người dùng chấm phim từ 1 đến 5 sao.
- Hệ thống ghi số lần người dùng phát phim và thời gian xem.

a. Nguồn nào là explicit, nguồn nào là implicit?

b. Vì sao không nên coi phim chưa được phát là rating 0?

c. Nêu một cách biến đổi số lần phát thành confidence.

### Bài 2 — Tính điểm latent

Vector user \(p_u=[0{,}5,1{,}0]\), vector item \(q_i=[1{,}2,0{,}4]\), global mean \(\mu=3{,}5\), user bias \(b_u=0{,}2\), item bias \(b_i=-0{,}1\).

a. Tính tích vô hướng \(p_u^\mathsf{T}q_i\).

b. Tính rating dự đoán có bias.

c. Vì sao dự đoán này vẫn cần được đánh giá trên rating test?

### Bài 3 — Hàm mất mát explicit

Một user–item có rating thật 4, rating dự đoán 3,5.

a. Sai số bình phương của cặp này là bao nhiêu?

b. Nếu có regularization, mục tiêu tối ưu còn bao gồm những thành phần nào?

c. Vì sao không cộng ô chưa rating với giá trị 0 vào loss explicit?

### Bài 4 — Preference và confidence

Với \(\alpha=10\), cường độ tương tác của ba cặp lần lượt là 0, 1 và 4.

a. Tính confidence theo \(c_{ui}=1+\alpha r_{ui}\).

b. Preference nhị phân của ba cặp là gì nếu chỉ cặp có tương tác được ghi nhận mới có preference 1?

c. Confidence 41 có phải xác suất thích item bằng 41% không?

### Bài 5 — Chọn metric

Một ứng dụng muốn xếp 10 khóa học phù hợp nhất lên đầu trang. Người dùng có thể chưa xem phần lớn catalog.

a. Vì sao RMSE không phải metric chính phù hợp nhất?

b. Nêu ba metric top-K có thể dùng.

c. Vì sao phải báo cách tạo negative candidates?

### Bài 6 — Leakage và cold start

Một nhóm chia ngẫu nhiên các dòng tương tác vào train/test. Một số tương tác tháng 5 nằm trong train nhưng tương tác tháng 3 của cùng người dùng nằm trong test. Catalog cũng có item chỉ xuất hiện ở test.

a. Vấn đề gì xảy ra với thứ tự thời gian?

b. Đề xuất cách chia lại để đánh giá dự đoán tương lai.

c. Item chỉ có trong test là trường hợp gì và matrix factorization thuần túy gặp khó khăn gì?

### Gợi ý tự đối chiếu

**Bài 1.** a. Rating sao là explicit; số lần phát và thời gian xem là implicit. b. Chưa phát có thể do chưa được hiển thị hoặc chưa có cơ hội tiếp xúc, không phải đánh giá tiêu cực. c. Ví dụ \(c_{ui}=1+\alpha\log(1+\text{play count})\), sau khi chọn alpha bằng validation.

**Bài 2.** a. \(0{,}5(1{,}2)+1(0{,}4)=1{,}0\). b. \(3{,}5+0{,}2-0{,}1+1{,}0=4{,}6\). c. Vì vector học từ train; test độc lập cho biết khả năng dự đoán rating chưa thấy và phát hiện overfit.

**Bài 3.** a. \((4-3{,}5)^2=0{,}25\). b. Bình phương chuẩn các user/item factors và có thể cả user/item biases. c. Ô chưa rating là chưa biết, không phải rating 0; đưa vào loss sẽ tạo nhãn giả.

**Bài 4.** a. \(1,11,41\). b. \(0,1,1\). c. Không; đó là trọng số confidence trong hàm mục tiêu, không phải xác suất.

**Bài 5.** a. Mục tiêu là thứ tự top-K chứ không có rating thật cho phần lớn item. b. Precision@K, Recall@K, NDCG@K, MAP@K. c. Candidate set quyết định độ khó ranking; negative ngẫu nhiên dễ hơn item thực sự có khả năng được hiển thị và có thể làm metric cao giả tạo.

**Bài 6.** a. Train chứa tương tác tương lai so với test, gây leakage theo thời gian. b. Chọn mốc thời gian; train bằng tương tác trước mốc, validation/test bằng tương tác sau mốc. c. Đó là cold-start item; mô hình không có latent vector học từ tương tác train nên cần fallback hoặc content-based/hybrid features.

## Tổng kết

Matrix factorization biểu diễn user và item bằng latent vectors rồi dùng tích vô hướng để dự đoán mức phù hợp. Với explicit feedback, mô hình dự đoán rating trên các cặp đã quan sát, thường có bias và regularization; SGD hoặc ALS có thể tối ưu hàm mất mát. Với implicit feedback, mô hình phân biệt preference và confidence: tương tác được ghi nhận tạo bằng chứng dương có trọng số, còn cặp chưa quan sát có confidence nền thấp chứ không phải negative chắc chắn. Weighted ALS học từ mục tiêu có trọng số và thường được đánh giá bằng metric ranking top-K. Chia tập theo thời gian, xử lý exposure bias, cold start và theo dõi chất lượng danh sách là các bước cần thiết để đánh giá hệ gợi ý đáng tin cậy.
