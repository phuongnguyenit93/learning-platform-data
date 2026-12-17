# Collaborative filtering theo user-user và item-item

## Mục tiêu học tập

Trong chương **Hệ gợi ý** của module **AI_MACHINE_LEARNING**, Collaborative Filtering (CF) khai thác hành vi tương tác hoặc đánh giá của cộng đồng để dự đoán người dùng có thể thích mục nào. Hai cách tiếp cận láng giềng phổ biến là user-user và item-item:

- **User-user CF:** tìm những người dùng có lịch sử tương tác giống người dùng hiện tại, rồi dùng hành vi của họ để gợi ý.
- **Item-item CF:** tìm những mục có mẫu tương tác giống mục người dùng đã thích, rồi gợi ý các mục tương tự.

Sau bài học, bạn có thể:

1. Biểu diễn dữ liệu tương tác bằng ma trận user-item và phân biệt giá trị thiếu với rating bằng 0.
2. Giải thích nguyên lý user-user và item-item neighborhood collaborative filtering.
3. Tính cosine similarity, Pearson correlation và adjusted cosine similarity.
4. Dự đoán rating bằng láng giềng gần nhất có trọng số và baseline đã hiệu chỉnh.
5. Tạo danh sách top-N recommendation từ lịch sử tương tác.
6. Phân biệt explicit feedback và implicit feedback.
7. Xử lý sparsity, cold start, popularity bias và số lượng láng giềng hữu ích.
8. Đánh giá recommendation bằng split theo thời gian, ranking metrics và test độc lập.
9. Triển khai baseline user-user và item-item bằng Python, pandas và scikit-learn.

**Ý tưởng cốt lõi:** User-user CF tìm người có sở thích tương tự; item-item CF tìm mục có mẫu phản hồi tương tự. Cả hai dựa trên ma trận tương tác và độ tương đồng, nhưng khác đối tượng được so sánh. Kết quả phụ thuộc chất lượng dữ liệu, số tương tác chung, cách chuẩn hóa rating và cách đánh giá theo đúng kịch bản gợi ý thực tế.

## 1. Collaborative filtering giải quyết bài toán nào?

### 1.1. Từ hành vi cộng đồng đến gợi ý cá nhân

Một hệ thống gợi ý phim, sách, khóa học hoặc sản phẩm thường có nhiều người dùng và nhiều mục. Mỗi người dùng chỉ xem, mua hoặc đánh giá một phần nhỏ trong tổng số mục.

Collaborative filtering dựa trên giả thuyết rằng:

- Người dùng có hành vi tương tự trong quá khứ có thể có một số sở thích tương tự trong tương lai.
- Những mục được các nhóm người dùng tương tự cùng thích có thể có đặc điểm hoặc giá trị sử dụng gần nhau.

Ví dụ, người dùng A và B cùng đánh giá cao các phim P, Q và R. A còn thích phim S mà B chưa xem. Hệ thống có thể đề xuất S cho B. Đây là ý tưởng user-user.

Nếu người dùng đã thích phim P và Q, trong lịch sử cộng đồng P thường được đánh giá cùng với S, hệ thống có thể đề xuất S. Đây là ý tưởng item-item.

CF không cần mô tả nội dung phim hoặc sản phẩm để tìm mẫu cộng tác. Vì vậy, nó có thể phát hiện quan hệ hành vi mà metadata không thể hiện trực tiếp.

### 1.2. Collaborative filtering và content-based filtering

| Tiêu chí | Collaborative filtering | Content-based filtering |
| --- | --- | --- |
| Dữ liệu chính | Rating, lượt xem, mua, click, tương tác | Thuộc tính nội dung của item và hồ sơ sở thích |
| Cơ sở gợi ý | Tương đồng giữa user hoặc item theo hành vi | Tương đồng giữa nội dung item và sở thích người dùng |
| Cần mô tả item | Không bắt buộc | Thường cần |
| Item mới | Khó nếu chưa có tương tác | Có thể gợi ý nếu metadata đầy đủ |
| Khả năng khám phá | Có thể tìm quan hệ hành vi khó thấy từ metadata | Dễ thiên về nội dung giống những gì đã thích |
| Vấn đề điển hình | Sparse matrix, cold start, popularity bias | Metadata thiếu, feature engineering, overspecialization |

Nhiều hệ thống thực tế kết hợp CF với content-based, popularity, business rules hoặc mô hình học sâu để xử lý các điểm yếu riêng.

## 2. Ma trận user-item

### 2.1. Biểu diễn dữ liệu

Giả sử có $m$ người dùng và $n$ mục. Ma trận tương tác:

\[
\mathbf R\in\mathbb R^{m\times n}
\]

có phần tử:

\[
r_{ui}
\]

là rating hoặc mức tương tác của user $u$ với item $i$.

Ví dụ với rating từ 1 đến 5:

| User / Item | Phim A | Phim B | Phim C | Phim D |
| --- | ---: | ---: | ---: | ---: |
| U1 | 5 | 4 | — | 1 |
| U2 | 4 | 5 | 2 | — |
| U3 | — | 1 | 5 | 4 |
| U4 | 1 | — | 4 | 5 |

Dấu — nghĩa là chưa có rating quan sát được. Nó không có nghĩa rating bằng 0 hoặc người dùng không thích mục đó.

### 2.2. Explicit feedback

Explicit feedback là phản hồi người dùng chủ động cung cấp, ví dụ:

- Rating 1–5 sao.
- Like/dislike.
- Đánh giá hữu ích/không hữu ích.
- Chấm điểm khóa học hoặc sản phẩm.

Ưu điểm là ý nghĩa phản hồi tương đối rõ. Hạn chế là chỉ một phần nhỏ người dùng chịu đánh giá, dẫn tới dữ liệu thưa và thiên lệch tự chọn.

### 2.3. Implicit feedback

Implicit feedback được suy ra từ hành vi:

- Xem một sản phẩm.
- Click vào một bài viết.
- Mua hàng.
- Thêm vào giỏ.
- Nghe một bài hát.
- Tìm kiếm hoặc lưu một mục.

Một tương tác thường chỉ cho biết người dùng đã thực hiện hành động, không trực tiếp cho biết họ thích hay không thích. Không click có thể là chưa nhìn thấy item, không có thời gian hoặc không được hiển thị.

Với implicit feedback, cần xác định ý nghĩa của hành vi và mức độ tin cậy. Ví dụ, mua hàng có thể là tín hiệu mạnh hơn một lần hiển thị; thời gian xem có thể mang thông tin nhưng cũng phụ thuộc vị trí và thiết kế giao diện.

### 2.4. Missing không đồng nghĩa negative

Đây là điểm rất quan trọng:

- Rating thiếu: chưa biết sở thích.
- Không có click: có thể chưa được hiển thị.
- Có click: có tương tác, nhưng chưa chắc là hài lòng.
- Rating thấp hoặc dislike: có thể là tín hiệu tiêu cực rõ hơn.

Không điền mọi ô thiếu bằng 0 rồi coi 0 là dislike. Làm vậy sẽ biến dữ liệu chưa quan sát thành nhãn âm giả và làm sai similarity.

## 3. User-user collaborative filtering

### 3.1. Ý tưởng

Với user cần gợi ý $u$:

1. Tìm những user khác có lịch sử rating tương tự $u$.
2. Tính similarity giữa $u$ và các user đó.
3. Với mỗi item $i$ mà $u$ chưa đánh giá, lấy rating của các neighbor đã đánh giá $i$.
4. Kết hợp rating của neighbor theo trọng số similarity.
5. Xếp hạng item theo rating dự đoán hoặc điểm gợi ý.

Neighborhood của user $u$ là tập các user gần nhất:

\[
N_k(u)=\text{top-}k\text{ users tương tự nhất với }u.
\]

Không phải mọi neighbor đều đã đánh giá item cần dự đoán. Khi dự đoán item $i$, chỉ dùng neighbor vừa thuộc $N_k(u)$ vừa có rating cho $i$.

### 3.2. Cosine similarity giữa hai user

Gọi $I_{uv}$ là tập item mà cả user $u$ và $v$ đều đã đánh giá. Cosine similarity trên các item chung:

\[
sim_{\cos}(u,v)=
\frac{
\sum_{i\in I_{uv}}r_{ui}r_{vi}
}{
\sqrt{\sum_{i\in I_{uv}}r_{ui}^2}
\sqrt{\sum_{i\in I_{uv}}r_{vi}^2}
}.
\]

Cosine đo góc giữa hai vector rating trên phần giao nhau.

Ưu điểm:

- Dễ tính và có thể triển khai hiệu quả.
- Không yêu cầu hai vector có cùng độ lớn.
- Phù hợp làm baseline similarity.

Hạn chế:

- Rating style khác nhau có thể gây sai lệch. Một người thường cho 5 sao, người khác thường cho 3 sao nhưng cùng thứ tự yêu thích.
- Một cặp user chỉ có một hoặc hai item chung vẫn có thể có similarity cực đoan.
- Nếu không có item chung hoặc vector có norm bằng 0, similarity không xác định.

### 3.3. Pearson correlation

Pearson đo tương quan tuyến tính giữa các rating trên item chung:

\[
sim_P(u,v)=
\frac{
\sum_{i\in I_{uv}}
(r_{ui}-\bar r_{u,I_{uv}})
(r_{vi}-\bar r_{v,I_{uv}})
}{
\sqrt{\sum_{i\in I_{uv}}(r_{ui}-\bar r_{u,I_{uv}})^2}
\sqrt{\sum_{i\in I_{uv}}(r_{vi}-\bar r_{v,I_{uv}})^2}
}.
\]

Trong đó, $\bar r_{u,I_{uv}}$ là rating trung bình của user $u$ trên chính tập item chung với $v$.

Pearson giảm ảnh hưởng của thói quen cho điểm cao/thấp khác nhau. Ví dụ, hai người có thể có tương quan cao nếu họ cùng thích và không thích các mục giống nhau, dù một người luôn cho điểm cao hơn.

Hạn chế:

- Cần đủ item chung và phương sai rating khác 0.
- Với rất ít item chung, hệ số tương quan không ổn định.
- Tương quan âm có thể khó sử dụng nếu công thức dự đoán chỉ lấy neighbor dương.

### 3.4. User mean-centered cosine

Một cách thực dụng là trừ rating trung bình của từng user trước khi tính cosine:

\[
r'_{ui}=r_{ui}-\bar r_u.
\]

Sau đó:

\[
sim(u,v)=
\frac{
\sum_{i\in I_{uv}}r'_{ui}r'_{vi}
}{
\sqrt{\sum_{i\in I_{uv}}(r'_{ui})^2}
\sqrt{\sum_{i\in I_{uv}}(r'_{vi})^2}
}.
\]

Cách này điều chỉnh rating style theo trung bình user. Nó gần với ý tưởng Pearson nhưng không hoàn toàn đồng nhất nếu mean dùng trên toàn bộ item user đã đánh giá thay vì chỉ item chung cho từng cặp.

Khi tính similarity trong ma trận thưa, phải cẩn thận với cách xử lý missing values. Điền 0 sau khi center có thể là một cách triển khai cosine trên vector thưa, nhưng mẫu số và tập giao nhau cần được hiểu đúng. Không coi mọi giá trị thiếu là rating thực bằng 0.

## 4. Item-item collaborative filtering

### 4.1. Ý tưởng

Với item cần gợi ý $i$:

1. Tìm các item khác có mẫu rating tương tự $i$.
2. Với user $u$, lấy những item gần $i$ mà $u$ đã tương tác.
3. Kết hợp rating hoặc tín hiệu tương tác của user trên các item lân cận.
4. Dự đoán rating/điểm phù hợp của item $i$.
5. Xếp hạng các item chưa biết hoặc chưa tương tác.

Neighborhood của item $i$:

\[
N_k(i)=\text{top-}k\text{ items tương tự nhất với }i.
\]

Item-item thường hữu ích khi số item ít hơn số user hoặc quan hệ item ổn định hơn theo thời gian. Tuy nhiên, điều đó phụ thuộc quy mô và tốc độ thay đổi catalog.

### 4.2. Cosine similarity giữa hai item

Gọi $U_{ij}$ là tập user đã tương tác với cả item $i$ và $j$. Cosine similarity:

\[
sim_{\cos}(i,j)=
\frac{
\sum_{u\in U_{ij}}r_{ui}r_{uj}
}{
\sqrt{\sum_{u\in U_{ij}}r_{ui}^2}
\sqrt{\sum_{u\in U_{ij}}r_{uj}^2}
}.
\]

Hai item có similarity cao nếu chúng nhận các rating tương tự từ những user chung.

Nhưng cosine thô có thể bị ảnh hưởng bởi việc user dễ cho điểm cao hoặc thấp. Đặc biệt, một nhóm user luôn cho điểm cao có thể làm nhiều item trông tương tự nhau.

### 4.3. Adjusted cosine similarity

Adjusted cosine trừ trung bình rating của từng user trước khi so sánh item:

\[
sim_{AC}(i,j)=
\frac{
\sum_{u\in U_{ij}}
(r_{ui}-\bar r_u)(r_{uj}-\bar r_u)
}{
\sqrt{\sum_{u\in U_{ij}}(r_{ui}-\bar r_u)^2}
\sqrt{\sum_{u\in U_{ij}}(r_{uj}-\bar r_u)^2}
}.
\]

Cách này giảm ảnh hưởng rating style của từng user. Ví dụ, nếu user A thường cho 5 sao còn user B thường cho 2 sao, ta so sánh việc mỗi người đánh giá item cao hay thấp hơn mức bình thường của chính họ.

Adjusted cosine thường được dùng cho item-item neighborhood với explicit ratings.

### 4.4. User-user và item-item khác nhau ở đâu?

| Tiêu chí | User-user | Item-item |
| --- | --- | --- |
| Đối tượng so sánh | User với user | Item với item |
| Similarity dựa trên | Các item user cùng đánh giá | Các user cùng đánh giá item |
| Dự đoán | Rating của neighbor user trên item mục tiêu | Rating của user trên neighbor item |
| Tốt khi | Có đủ user tương tự và lịch sử tương tác | Quan hệ giữa item ổn định, item count có thể quản lý |
| Điểm yếu | User mới, user ít rating, số user lớn | Item mới, item ít tương tác, số item lớn |
| Khả năng giải thích | «Người có sở thích giống bạn thích mục này» | «Mục này tương tự mục bạn đã thích» |

Hai phương pháp có thể cho kết quả khác nhau trên cùng ma trận. Nên so sánh bằng cùng split và metric.

## 5. Dự đoán rating bằng neighborhood

### 5.1. Baseline theo trung bình user

Công thức đơn giản cho user-user:

\[
\hat r_{ui}
=
\bar r_u+
\frac{
\sum_{v\in N_k(u;i)}
sim(u,v)(r_{vi}-\bar r_v)
}{
\sum_{v\in N_k(u;i)}|sim(u,v)|
}.
\]

Trong đó $N_k(u;i)$ là tối đa k neighbor gần nhất của $u$ đã đánh giá item $i$.

Công thức cộng phần lệch rating của neighbor so với trung bình của họ vào mean của user mục tiêu. Điều này giúp không bị chi phối trực tiếp bởi người luôn cho điểm cao.

Nếu không có neighbor phù hợp, có thể fallback về user mean hoặc baseline tổng thể.

### 5.2. Baseline theo global mean và bias user/item

Một baseline mạnh hơn là:

\[
b_{ui}=\mu+b_u+b_i,
\]

trong đó:

- $\mu$ là rating trung bình toàn train.
- $b_u$ là độ lệch rating của user $u$ so với mức chung.
- $b_i$ là độ lệch rating của item $i$ so với mức chung.

Các bias có thể được regularize để tránh ước lượng quá lớn khi số rating ít.

Sau đó dự đoán bằng phần dư:

\[
e_{ui}=r_{ui}-b_{ui}.
\]

Baseline này giúp tách:
- Người dùng thường cho điểm cao/thấp.
- Item thường được đánh giá cao/thấp.
- Tín hiệu tương đồng còn lại giữa các neighbor.

### 5.3. Dự đoán user-user với baseline bias

\[
\hat r_{ui}
=
b_{ui}
+
\frac{
\sum_{v\in N_k(u;i)}
sim(u,v)e_{vi}
}{
\sum_{v\in N_k(u;i)}|sim(u,v)|
}.
\]

Chỉ lấy neighbor có rating cho item $i$. Có thể chỉ giữ similarity dương hoặc dùng cả dấu similarity với mẫu số trị tuyệt đối; lựa chọn phải được xác định và validation.

### 5.4. Dự đoán item-item

Với neighborhood item, một công thức dự đoán dựa trên residual:

\[
\hat r_{ui}
=
b_{ui}
+
\frac{
\sum_{j\in N_k(i;u)}
sim(i,j)e_{uj}
}{
\sum_{j\in N_k(i;u)}|sim(i,j)|
}.
\]

Trong đó $N_k(i;u)$ là các item gần $i$ mà user $u$ đã rating, còn $e_{uj}=r_{uj}-b_{uj}$.

Ý tưởng: nếu user đánh giá item tương tự cao hơn baseline của item đó, tín hiệu này có thể làm tăng dự đoán cho item mục tiêu.

### 5.5. Shrinkage similarity

Một cặp user/item có rất ít tương tác chung có thể có similarity cao chỉ do ngẫu nhiên. Có thể giảm similarity theo số lượng overlap:

\[
sim_{\mathrm{shrunk}}(a,b)
=
\frac{n_{ab}}{n_{ab}+\lambda}sim(a,b),
\]

trong đó $n_{ab}$ là số rating chung và $\lambda>0$ là hệ số shrinkage.

Nếu overlap ít, hệ số co nhỏ; nếu overlap lớn, similarity gần giá trị ban đầu. $\lambda$ cần được chọn bằng validation.

### 5.6. Chọn số láng giềng k

- k quá nhỏ: dự đoán nhiễu, thiếu bằng chứng cộng tác.
- k quá lớn: thêm neighbor ít liên quan, làm loãng tín hiệu.
- Similarity âm: có thể gây triệt tiêu hoặc dự đoán khó giải thích.
- Không đủ neighbor: fallback baseline hoặc phương pháp khác.

Có thể thử nhiều giá trị k, similarity measure và shrinkage trên validation. Không chọn k bằng test cuối.

### 5.7. Giới hạn thang rating

Nếu rating nằm trong [1,5], dự đoán tuyến tính có thể nằm ngoài khoảng này. Khi dùng để hiển thị rating dự đoán, có thể clip về thang hợp lệ sau khi tính. Tuy nhiên, khi đánh giá RMSE/MAE, cần ghi rõ clipping có được áp dụng trong pipeline hay không vì nó ảnh hưởng metric.

## 6. Explicit feedback và implicit feedback trong CF

### 6.1. Với explicit ratings

User-user/item-item thường dự đoán rating bằng weighted average của rating đã center hoặc residual. Metric phù hợp gồm:

- RMSE: phạt mạnh lỗi lớn.
- MAE: dễ diễn giải theo đơn vị rating.
- Coverage: tỷ lệ cặp user-item có thể dự đoán.

Không nên chỉ dùng RMSE nếu mục tiêu cuối là xếp hạng top-N. Mô hình có RMSE tốt hơn chưa chắc tạo danh sách gợi ý tốt hơn.

### 6.2. Với implicit interactions

Với implicit feedback, có thể tạo ma trận tương tác:

\[
p_{ui}=
\begin{cases}
1 & \text{nếu user đã tương tác item},\\
0 & \text{nếu chưa quan sát tương tác}.
\end{cases}
\]

Nhưng 0 ở đây không có nghĩa dislike. Nó chỉ biểu thị không có interaction được ghi nhận trong cửa sổ dữ liệu.

Một cách item-item đơn giản là dùng cosine trên vector nhị phân hoặc tần suất tương tác. Với user $u$, điểm item $i$ có thể là:

\[
score(u,i)=
\sum_{j\in I_u}sim(i,j)w_{uj},
\]

trong đó $I_u$ là tập item user đã tương tác và $w_{uj}$ là trọng số của tương tác (ví dụ click, mua, thời gian xem đã biến đổi).

Có thể chuẩn hóa theo số tương tác hoặc độ phổ biến để hạn chế user hoạt động nhiều và item phổ biến chi phối toàn bộ.

### 6.3. Confidence weighting

Với implicit feedback, nhiều mô hình xem tương tác là mức độ tin cậy chứ không phải rating chính xác. Ví dụ, số lần xem hoặc mua có thể làm tăng confidence rằng user quan tâm item, nhưng mức tăng nên có giới hạn.

Một dạng biến đổi phổ biến:

\[
c_{ui}=1+\alpha f_{ui},
\]

trong đó $f_{ui}$ là tần suất tương tác và $\alpha$ điều khiển mức tăng confidence.

Không nên để số lần click tăng tuyến tính vô hạn nếu hành vi lặp có thể do bot, refresh hoặc autoplay. Cần xử lý event và định nghĩa trọng số phù hợp.

### 6.4. Exposure bias

Một item không được click có thể vì nó chưa từng xuất hiện trên màn hình. Dữ liệu implicit chịu ảnh hưởng của chính recommender trước đó:

- Item được hiển thị nhiều có cơ hội nhận nhiều click.
- Item ít hiển thị có ít tương tác, dù có thể phù hợp.
- Vị trí hiển thị và giao diện ảnh hưởng xác suất click.

Vì vậy, interaction log không phải mẫu ngẫu nhiên từ sở thích thật. Có thể cần logging exposure, thử nghiệm exploration, propensity weighting hoặc đánh giá online có kiểm soát.

## 7. Sparsity và các vấn đề dữ liệu

### 7.1. Ma trận thường rất thưa

Trong hệ gợi ý, số user và item có thể rất lớn nhưng mỗi user chỉ tương tác với một phần nhỏ item. Tỷ lệ quan sát:

\[
Density=
\frac{\text{số tương tác đã quan sát}}{m\times n}.
\]

Sparsity bằng $1-Density$.

Ví dụ, 1 triệu user và 100.000 item tạo ra $10^{11}$ ô có thể có. Nếu chỉ ghi nhận 50 triệu tương tác, density là 0,05%.

### 7.2. Hệ quả

- Nhiều cặp user không có item chung.
- Nhiều cặp item không có user chung.
- Similarity thiếu ổn định nếu overlap ít.
- Nhiều user/item không có đủ neighbor.
- Ma trận dense không thể lưu trong bộ nhớ ở quy mô lớn.

### 7.3. Giảm ảnh hưởng của sparsity

Có thể:

- Dùng sparse matrix thay vì dense matrix.
- Đặt ngưỡng overlap tối thiểu.
- Dùng shrinkage similarity.
- Giới hạn top-k neighbor.
- Kết hợp popularity hoặc content-based fallback.
- Gom nhóm hoặc dùng approximate nearest neighbors khi quy mô lớn.
- Dùng matrix factorization khi neighborhood không đủ hiệu quả.

Ngưỡng overlap quá cao có thể làm mất coverage; quá thấp có thể tạo similarity nhiễu. Cần đánh giá trade-off.

### 7.4. Popularity bias

Item phổ biến có nhiều tương tác và dễ có similarity với nhiều item. Hệ thống có thể tiếp tục gợi ý những item vốn đã phổ biến, làm giảm cơ hội khám phá item ít phổ biến.

Có thể theo dõi:

- Catalog coverage.
- Phân phối popularity trong danh sách gợi ý.
- Novelty.
- Diversity trong từng danh sách.
- Chất lượng theo nhóm item phổ biến/long-tail.

Điều chỉnh popularity cần thận trọng: giảm thiên lệch quá mạnh có thể làm giảm relevance hoặc đẩy item chất lượng thấp lên.

## 8. Cold start

### 8.1. User mới

User mới chưa có lịch sử tương tác nên user-user CF không có vector đủ thông tin để tìm neighbor.

Giải pháp:

- Gợi ý item phổ biến hoặc đang thịnh hành.
- Hỏi người dùng chọn chủ đề/sở thích ban đầu.
- Dùng content-based theo metadata hoặc onboarding.
- Cập nhật CF khi có tương tác đầu tiên.

### 8.2. Item mới

Item mới chưa có rating/interactions nên item-item CF không có vector để so sánh.

Giải pháp:

- Dùng metadata hoặc content-based similarity.
- Gợi ý thử nghiệm cho một nhóm nhỏ để thu thập phản hồi.
- Dùng popularity có điều chỉnh theo item category.
- Kết hợp CF với mô hình nội dung.

### 8.3. Cold start và sparse history

Cold start là trường hợp chưa có dữ liệu; sparse history là có dữ liệu nhưng quá ít. Cả hai có thể làm similarity không ổn định, nhưng giải pháp khác nhau.

Với sparse history, có thể dùng baseline/shrinkage và neighbor đủ overlap. Với cold start hoàn toàn, cần tín hiệu bên ngoài CF.

## 9. Đánh giá mô hình collaborative filtering

### 9.1. Chia dữ liệu theo thời gian

Nếu hệ thống gợi ý item tiếp theo trong tương lai, split ngẫu nhiên theo hàng có thể rò rỉ thông tin:

- Một tương tác tương lai của user có thể nằm trong train.
- Một tương tác trước đó lại nằm trong test.
- Item được gợi ý có thể đã xuất hiện trong lịch sử sau thời điểm dự đoán.

Một đánh giá thực tế nên:

1. Sắp xếp interaction theo thời gian.
2. Dùng dữ liệu trước mốc T làm train.
3. Dùng giai đoạn kế tiếp làm validation.
4. Dùng giai đoạn mới hơn làm test.
5. Chỉ dùng lịch sử có trước thời điểm dự đoán để tạo recommendation.

Với dữ liệu không có timestamp, cần chọn split theo user hoặc item phù hợp và nêu giới hạn.

### 9.2. Rating prediction metrics

Nếu dự đoán explicit rating:

\[
RMSE=
\sqrt{\frac1N\sum_{(u,i)}(r_{ui}-\hat r_{ui})^2}
\]

\[
MAE=
\frac1N\sum_{(u,i)}|r_{ui}-\hat r_{ui}|.
\]

RMSE nhạy với sai số lớn; MAE cho biết sai lệch trung bình theo đơn vị rating.

### 9.3. Ranking metrics

Nếu mục tiêu là top-N recommendation, dùng metric xếp hạng:

- Precision@K: tỷ lệ item liên quan trong top K.
- Recall@K: tỷ lệ item liên quan tìm được trong top K.
- MAP@K: trung bình precision tại các vị trí có item liên quan.
- NDCG@K: đánh giá thứ tự, item liên quan ở vị trí cao có trọng số lớn hơn.
- Hit Rate@K: tỷ lệ user có ít nhất một item liên quan trong top K.

Cần xác định thế nào là relevant, ví dụ rating từ 4 sao trở lên hoặc một interaction có định nghĩa nghiệp vụ rõ. Với implicit data, các item không quan sát được không tự động là negative.

### 9.4. Coverage và chất lượng trải nghiệm

Ngoài relevance, theo dõi:

- User coverage: tỷ lệ user nhận được gợi ý.
- Catalog coverage: tỷ lệ item từng được gợi ý.
- Diversity: mức đa dạng trong danh sách.
- Novelty: mức ít phổ biến của item được gợi ý.
- Freshness: độ mới của gợi ý.
- Latency: thời gian tạo danh sách.
- Stability: mức thay đổi danh sách theo thời gian.

Một hệ thống có Precision@10 cao nhưng chỉ gợi ý một vài item phổ biến có thể không đáp ứng mục tiêu khám phá.

### 9.5. Candidate set phải rõ

Recall@K và ranking metrics phụ thuộc tập candidate. Nếu test chỉ xếp hạng giữa vài item đã chọn, metric có thể cao hơn nhiều so với việc xếp hạng toàn catalog.

Báo cáo cần nêu:

- Candidate items gồm những gì.
- Đã loại item user từng tương tác chưa.
- Có dùng negative sampling không.
- Candidate set được tạo trước hay sau khi xem nhãn test.
- Mỗi user có bao nhiêu candidate.

## 10. Quy trình triển khai user-user và item-item

1. Xác định loại feedback và đơn vị tương tác.
2. Làm sạch user_id, item_id, timestamp và rating/event.
3. Tạo ma trận user-item từ train.
4. Chọn similarity phù hợp: cosine, Pearson hoặc adjusted cosine.
5. Điều chỉnh rating style bằng mean-centering hoặc baseline bias.
6. Áp dụng minimum overlap/shrinkage.
7. Chọn top-k neighbor.
8. Dự đoán rating hoặc tạo recommendation score.
9. Loại item đã tương tác khỏi candidate list nếu mục tiêu là khám phá item mới.
10. Đánh giá offline theo thời gian bằng rating/ranking metrics.
11. So sánh với popularity baseline và phương pháp đơn giản.
12. Theo dõi coverage, latency, popularity bias và chất lượng online.

Không chọn mô hình chỉ theo một metric offline. Nếu có thể, xác nhận bằng A/B test hoặc thử nghiệm online có logging exposure và guardrails phù hợp.

## 11. Ví dụ Python: tạo ma trận user-item

Ví dụ dùng dữ liệu rating nhỏ tự tạo để minh họa. Dấu thiếu được giữ là NaN.

~~~python
import numpy as np
import pandas as pd

ratings = pd.DataFrame([
    ("U1", "A", 5),
    ("U1", "B", 4),
    ("U1", "D", 1),
    ("U2", "A", 4),
    ("U2", "B", 5),
    ("U2", "C", 2),
    ("U3", "B", 1),
    ("U3", "C", 5),
    ("U3", "D", 4),
    ("U4", "A", 1),
    ("U4", "C", 4),
    ("U4", "D", 5),
    ("U5", "A", 5),
    ("U5", "C", 3),
    ("U5", "E", 4),
    ("U6", "B", 4),
    ("U6", "D", 2),
    ("U6", "E", 5),
], columns=["user_id", "item_id", "rating"])

R = ratings.pivot(
    index="user_id",
    columns="item_id",
    values="rating",
)

print(R)
print("Shape:", R.shape)
print("Observed ratings:", int(R.notna().sum().sum()))
print("Density:", R.notna().to_numpy().mean())
~~~

Trong dữ liệu thật, cần kiểm tra bản ghi trùng user-item, timestamp và quy tắc tổng hợp nếu một user tương tác cùng item nhiều lần. Ví dụ này dùng một rating cho mỗi cặp.

## 12. Ví dụ Python: user-user similarity

### 12.1. Center rating theo user

~~~python
from sklearn.metrics.pairwise import cosine_similarity

user_mean = R.mean(axis=1)

# Missing values are left as NaN in R.
# Center observed ratings, then use zero for absent coordinates
# in the sparse-style cosine representation.
R_user_centered = R.sub(user_mean, axis=0).fillna(0.0)

user_similarity = pd.DataFrame(
    cosine_similarity(R_user_centered),
    index=R.index,
    columns=R.index,
)

print(user_similarity.round(3))
~~~

Đây là cosine trên vector rating đã trừ user mean, với tọa độ thiếu được đặt 0 trong biểu diễn vector. Nó là một biến thể triển khai thực dụng; Pearson pairwise chuẩn sẽ tính mean trên đúng tập item chung cho từng cặp user. Với dữ liệu thưa, cần xem xét overlap và shrinkage để tránh similarity không ổn định.

### 12.2. Dự đoán rating bằng top-k neighbor

~~~python
def predict_user_user(user_id, item_id, k=3):
    if user_id not in R.index or item_id not in R.columns:
        return np.nan

    target_mean = user_mean.loc[user_id]

    # Only neighbors who rated the target item are eligible.
    rated_by = R[item_id].dropna().index
    rated_by = rated_by[rated_by != user_id]

    similarities = user_similarity.loc[user_id, rated_by]
    similarities = similarities[similarities > 0]
    neighbors = similarities.sort_values(
        ascending=False
    ).head(k)

    if neighbors.empty:
        return float(target_mean)

    neighbor_ratings = R.loc[neighbors.index, item_id]
    neighbor_deviation = (
        neighbor_ratings - user_mean.loc[neighbors.index]
    )

    weights = neighbors.to_numpy()
    denominator = np.abs(weights).sum()

    if denominator == 0:
        return float(target_mean)

    prediction = (
        target_mean
        + np.dot(weights, neighbor_deviation.to_numpy()) / denominator
    )

    # The example rating scale is 1 to 5.
    return float(np.clip(prediction, 1, 5))


print("U1 rating prediction for C:",
      predict_user_user("U1", "C", k=3))
~~~

Hàm chỉ dùng neighbor có rating cho item cần dự đoán và similarity dương. Nếu không có neighbor phù hợp, nó fallback về trung bình rating của user. Với hệ thống thực tế, có thể dùng global/user/item bias baseline và shrinkage thay cho fallback đơn giản.

## 13. Ví dụ Python: item-item adjusted cosine

### 13.1. Tính similarity giữa item

Để tính adjusted cosine, trừ trung bình rating của từng user rồi so sánh các cột item:

~~~python
R_item_adjusted = R.sub(user_mean, axis=0).fillna(0.0)

item_similarity = pd.DataFrame(
    cosine_similarity(R_item_adjusted.T),
    index=R.columns,
    columns=R.columns,
)

print(item_similarity.round(3))
~~~

Tương tự user-user, đây là cách tính cosine trên vector đã center với tọa độ thiếu đặt 0. Một triển khai production nên kiểm soát số user overlap và có thể áp dụng shrinkage.

### 13.2. Dự đoán rating bằng neighbor item

~~~python
def predict_item_item(user_id, item_id, k=3):
    if user_id not in R.index or item_id not in R.columns:
        return np.nan

    target_mean = user_mean.loc[user_id]

    # Items already rated by this user.
    rated_items = R.loc[user_id].dropna().index
    rated_items = rated_items[rated_items != item_id]

    similarities = item_similarity.loc[item_id, rated_items]
    similarities = similarities[similarities > 0]
    neighbors = similarities.sort_values(
        ascending=False
    ).head(k)

    if neighbors.empty:
        return float(target_mean)

    observed_ratings = R.loc[user_id, neighbors.index]
    deviations = observed_ratings - target_mean

    weights = neighbors.to_numpy()
    denominator = np.abs(weights).sum()

    if denominator == 0:
        return float(target_mean)

    prediction = (
        target_mean
        + np.dot(weights, deviations.to_numpy()) / denominator
    )

    return float(np.clip(prediction, 1, 5))


print("U1 item-item prediction for C:",
      predict_item_item("U1", "C", k=3))
~~~

Công thức code dùng user-mean-centered residual để giữ ví dụ dễ theo dõi. Một phiên bản nâng cao có thể dùng baseline global + user bias + item bias và residual tương ứng.

## 14. Ví dụ Python: tạo top-N recommendations

### 14.1. Gợi ý theo user-user

~~~python
def recommend_user_user(user_id, n_recommendations=3, k=3):
    if user_id not in R.index:
        return pd.DataFrame(columns=["item_id", "predicted_rating"])

    unseen_items = R.columns[R.loc[user_id].isna()]

    candidates = []
    for item_id in unseen_items:
        score = predict_user_user(user_id, item_id, k=k)
        if np.isfinite(score):
            candidates.append((item_id, score))

    return (
        pd.DataFrame(
            candidates,
            columns=["item_id", "predicted_rating"],
        )
        .sort_values("predicted_rating", ascending=False)
        .head(n_recommendations)
        .reset_index(drop=True)
    )


print(recommend_user_user("U1", n_recommendations=3))
~~~

### 14.2. Gợi ý theo item-item

~~~python
def recommend_item_item(user_id, n_recommendations=3, k=3):
    if user_id not in R.index:
        return pd.DataFrame(columns=["item_id", "predicted_rating"])

    unseen_items = R.columns[R.loc[user_id].isna()]

    candidates = []
    for item_id in unseen_items:
        score = predict_item_item(user_id, item_id, k=k)
        if np.isfinite(score):
            candidates.append((item_id, score))

    return (
        pd.DataFrame(
            candidates,
            columns=["item_id", "predicted_rating"],
        )
        .sort_values("predicted_rating", ascending=False)
        .head(n_recommendations)
        .reset_index(drop=True)
    )


print(recommend_item_item("U1", n_recommendations=3))
~~~

Trong hệ thống thật, cần loại item không khả dụng, item đã mua nếu không muốn gợi ý lại, item bị giới hạn theo vùng/độ tuổi và các item vi phạm quy tắc nghiệp vụ trước khi trả danh sách.

## 15. Những lưu ý khi triển khai ở quy mô lớn

### 15.1. Chi phí tính similarity

Nếu có $m$ user, ma trận user-user có kích thước $m\times m$. Nếu có $n$ item, ma trận item-item có kích thước $n\times n$.

Lưu dense similarity matrix có chi phí bộ nhớ bậc hai:

\[
O(m^2)\quad\text{hoặc}\quad O(n^2).
\]

Với hàng triệu user hoặc hàng trăm nghìn item, không thể lưu toàn bộ ma trận dense.

### 15.2. Giảm chi phí

Có thể:

- Chỉ lưu top-k neighbors cho mỗi user/item.
- Tính similarity theo batch hoặc block.
- Dùng sparse matrix và thư viện sparse operations.
- Dùng approximate nearest neighbors cho candidate neighbor.
- Cập nhật similarity định kỳ thay vì tính lại toàn bộ mỗi request.
- Cache recommendation cho user hoạt động nhiều.
- Chọn item-item nếu số item nhỏ hơn đáng kể số user và quan hệ item ổn định.

### 15.3. Cập nhật dữ liệu mới

Hành vi mới có thể làm thay đổi rating mean và similarity. Có thể chọn:

- Batch refresh theo ngày/tuần.
- Incremental update nếu thuật toán hỗ trợ.
- Tách online signals khỏi offline similarity.
- Theo dõi thời điểm cập nhật và độ trễ dữ liệu.

Cần đánh giá trade-off giữa freshness và chi phí tính toán.

### 15.4. Serving

Một hệ thống serving thường gồm:

1. Lấy lịch sử tương tác user.
2. Truy xuất neighbor hoặc candidate item.
3. Tính điểm dự đoán.
4. Áp dụng filter và business constraints.
5. Xếp hạng và trả top-N.
6. Ghi log impression, click, purchase và timestamp để đánh giá.

Ghi cả impression là quan trọng: nếu chỉ ghi click, ta không biết item nào đã được hiển thị nhưng không được chọn.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Điền rating thiếu bằng 0 | Biến chưa quan sát thành dislike giả | Giữ missing riêng và chỉ tính trên overlap |
| Dùng cosine raw khi rating style khác nhau | User dễ cho điểm cao trông giống nhau giả tạo | Mean-center hoặc dùng Pearson phù hợp |
| Bỏ qua số item/user chung | Similarity từ overlap rất nhỏ thiếu ổn định | Minimum overlap và shrinkage |
| Dùng mọi neighbor không giới hạn | Neighbor yếu làm loãng tín hiệu | Chọn top-k và tune trên validation |
| Dùng similarity âm không có quy tắc | Điểm dự đoán khó diễn giải | Quy định rõ giữ neighbor dương hay dùng signed weights |
| Không dùng baseline user/item | Popularity và rating bias lẫn vào similarity | Dùng mean hoặc bias baseline |
| Coi click là rating tích cực tuyệt đối | Tín hiệu implicit bị diễn giải quá mức | Xác định trọng số hành vi và exposure |
| Random split interaction theo hàng | Rò rỉ lịch sử tương lai | Split theo thời gian hoặc user phù hợp |
| Dùng test để chọn k/similarity | Metric test lạc quan | Chọn bằng validation/CV |
| Chỉ đo RMSE cho top-N system | Bỏ qua chất lượng thứ tự | Báo Precision@K, Recall@K, NDCG@K |
| Chỉ kiểm tra item đã được hiển thị | Exposure bias | Log impression và thiết kế exploration/evaluation |
| Bỏ qua cold start | User/item mới không có gợi ý | Popularity, content-based hoặc hybrid fallback |
| Chỉ gợi ý item phổ biến | Giảm diversity và long-tail coverage | Theo dõi coverage, novelty và diversity |
| Lưu similarity dense ở quy mô lớn | Tốn bộ nhớ và latency | Sparse top-k, block computation hoặc ANN |

## 17. Bài tập tự kiểm tra

### Bài 1. Đọc ma trận user-item

U1 đánh giá A=5, B=4 và chưa đánh giá C.

**Câu hỏi:** Có thể xem rating C của U1 bằng 0 không?

**Tự đối chiếu:** Không. Ô thiếu chỉ cho biết chưa có rating quan sát; không thể suy ra người dùng không thích C.

### Bài 2. Chọn hướng CF

U1 và U2 có lịch sử rating giống nhau. U2 thích item X mà U1 chưa xem.

**Câu hỏi:** Đây là ý tưởng của user-user hay item-item?

**Tự đối chiếu:** User-user, vì hệ thống tìm người dùng tương tự rồi dùng rating của neighbor để gợi ý.

### Bài 3. Chọn item tương tự

Người dùng đã thích A. Nhiều người đánh giá A và B tương tự nhau.

**Câu hỏi:** Cách tiếp cận item-item sử dụng tín hiệu nào?

**Tự đối chiếu:** Similarity giữa item A và B dựa trên rating/tương tác của các user chung; B có thể được gợi ý cho người đã thích A.

### Bài 4. Cosine similarity

Hai vector rating trên các item chung là $a=[1,2]$ và $b=[2,4]$.

**Câu hỏi:** Cosine similarity là bao nhiêu?

**Tự đối chiếu:**

\[
\frac{1\cdot2+2\cdot4}
{\sqrt{1^2+2^2}\sqrt{2^2+4^2}}
=1.
\]

Hai vector cùng hướng nên cosine bằng 1.

### Bài 5. Pearson và rating style

User A thường cho điểm cao hơn user B đúng khoảng một mức, nhưng cả hai cùng thích và không thích các item.

**Câu hỏi:** Similarity nào có thể phản ánh mẫu biến thiên tốt hơn cosine raw?

**Tự đối chiếu:** Pearson hoặc cosine trên rating đã mean-center, vì chúng giảm ảnh hưởng mức điểm nền của mỗi user.

### Bài 6. Adjusted cosine

Một user thường cho mọi item 5 sao. Một user khác thường cho mọi item 2 sao. Cả hai cùng đánh giá item A cao hơn mức thường lệ của họ.

**Câu hỏi:** Vì sao adjusted cosine có thể hữu ích cho item-item?

**Tự đối chiếu:** Nó trừ user mean trước khi so sánh item, nên giảm ảnh hưởng thói quen cho điểm cao/thấp của từng người.

### Bài 7. Tính density

Ma trận có 100 user và 50 item, có 500 rating quan sát.

**Câu hỏi:** Density bằng bao nhiêu?

**Tự đối chiếu:**

\[
Density=500/(100\times50)=0{,}10=10\%.
\]

Sparsity là 90%.

### Bài 8. Shrinkage

Hai user có cosine similarity 0,9 nhưng chỉ có 2 item chung. Một cặp khác có similarity 0,75 với 100 item chung.

**Câu hỏi:** Vì sao không nên mặc định cặp đầu đáng tin hơn?

**Tự đối chiếu:** Similarity 0,9 từ hai quan sát có thể rất không ổn định. Shrinkage theo overlap giúp giảm mức tin cậy của cặp ít dữ liệu.

### Bài 9. Cold start

Một item mới chưa có bất kỳ tương tác nào.

**Câu hỏi:** Item-item CF có thể tìm neighbor đáng tin cho item này không?

**Tự đối chiếu:** Chưa, vì không có vector tương tác. Cần metadata/content-based, exploration hoặc fallback khác để thu thập tương tác.

### Bài 10. Chọn metric

Mục tiêu là xếp hạng 10 item phù hợp nhất cho từng user.

**Câu hỏi:** RMSE có đủ để đánh giá không?

**Tự đối chiếu:** Không. Cần ranking metrics như Precision@10, Recall@10, MAP@10 hoặc NDCG@10; đồng thời xem coverage và diversity.

### Bài 11. Temporal leakage

Một tương tác xảy ra tháng 6 nằm trong train, tương tác tháng 4 của cùng user nằm trong test do random split.

**Câu hỏi:** Vì sao cách chia này không mô phỏng dự đoán tương lai?

**Tự đối chiếu:** Mô hình được thấy hành vi tháng 6 trước khi đánh giá dự đoán tháng 4. Cần chia theo thời gian để train chỉ chứa thông tin trước thời điểm test.

## 18. Checklist trước khi triển khai collaborative filtering

- [ ] Xác định explicit hay implicit feedback.
- [ ] Định nghĩa rating/event và cửa sổ thời gian.
- [ ] Giữ missing khác với rating 0 hoặc dislike.
- [ ] Kiểm tra duplicate, user/item ID và timestamp.
- [ ] Tạo ma trận user-item từ train.
- [ ] Chọn user-user hoặc item-item theo quy mô và mục tiêu.
- [ ] Chọn cosine, Pearson hoặc adjusted cosine phù hợp.
- [ ] Mean-center hoặc dùng global/user/item bias baseline.
- [ ] Đặt minimum overlap và shrinkage similarity.
- [ ] Chọn số neighbor k trên validation.
- [ ] Quy định cách xử lý similarity âm và trường hợp không có neighbor.
- [ ] Xử lý cold start bằng popularity/content-based/hybrid fallback.
- [ ] Split theo thời gian hoặc nhóm để tránh leakage.
- [ ] Loại item đã tương tác khỏi candidate nếu phù hợp mục tiêu.
- [ ] Đánh giá rating prediction hoặc ranking theo mục tiêu thực.
- [ ] Theo dõi coverage, diversity, novelty và popularity bias.
- [ ] Log impression để nhận diện exposure bias.
- [ ] Đo bộ nhớ similarity, latency và độ mới dữ liệu.
- [ ] Giữ test độc lập và xác nhận online khi có thể.

## Ghi nhớ

User-user collaborative filtering tìm người dùng có mẫu rating/tương tác tương tự rồi dùng hành vi của họ để dự đoán item chưa biết. Item-item collaborative filtering tìm các item có mẫu phản hồi tương tự rồi dùng lịch sử item của user để tạo gợi ý. Cosine, Pearson và adjusted cosine là các lựa chọn similarity; mean-centering, baseline bias và shrinkage giúp giảm ảnh hưởng rating style và overlap ít.

Ma trận user-item thường rất thưa. Ô thiếu không phải rating 0 hay dislike; implicit interaction cũng không chứng minh người dùng không thích item chưa click. Cold start, popularity bias, exposure bias và chi phí tính similarity cần được xử lý bằng fallback, logging và kiến trúc phù hợp.

Đánh giá phải mô phỏng thời điểm gợi ý: chỉ dùng lịch sử có trước thời điểm dự đoán, chọn k và similarity trên validation, giữ test độc lập. Dùng RMSE/MAE cho dự đoán rating; dùng Precision@K, Recall@K, MAP@K hoặc NDCG@K cho ranking; đồng thời theo dõi coverage, diversity, latency và chất lượng trải nghiệm.
