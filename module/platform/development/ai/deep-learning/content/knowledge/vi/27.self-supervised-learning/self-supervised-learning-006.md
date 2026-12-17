# Triplet learning, hard negative mining và rủi ro false negative

Triplet learning là một phương pháp metric learning học embedding sao cho các mẫu có quan hệ tương tự nằm gần nhau trong không gian biểu diễn, còn các mẫu không tương tự nằm xa nhau. Mỗi ví dụ huấn luyện gồm ba phần: **anchor** (mốc), **positive** (mẫu cùng lớp/quan hệ với anchor) và **negative** (mẫu khác lớp/quan hệ).

Mục tiêu là làm cho khoảng cách anchor-positive nhỏ hơn khoảng cách anchor-negative ít nhất một biên margin. Tuy nhiên, hiệu quả của phương pháp phụ thuộc mạnh vào cách tạo triplet. Negative quá dễ thường tạo gradient ít hữu ích; negative quá khó có thể là mẫu bị gán nhãn sai hoặc thực chất cùng ngữ nghĩa với anchor. Trường hợp thứ hai là **false negative** và có thể khiến mô hình đẩy hai biểu diễn đáng lẽ gần nhau ra xa.

Bài học thuộc chương **Học tự giám sát** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào triplet-based metric learning, chiến lược hard negative mining và cách kiểm soát false negatives trong quá trình học biểu diễn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích anchor, positive, negative và embedding space.
2. Viết triplet loss với margin cho squared Euclidean, Euclidean hoặc cosine distance.
3. Phân biệt easy, hard và semi-hard negatives.
4. Thiết kế batch sampler P×K để tạo nhiều positive pairs trong batch.
5. So sánh online mining, offline mining, batch-hard và distance-weighted sampling.
6. Giải thích vì sao hard negative có thể là false negative.
7. Nhận diện false negatives do nhãn thiếu, lớp đa nghĩa, near-duplicate hoặc quan hệ phân cấp.
8. Xây dựng mining có kiểm soát và giảm trọng số/loại bỏ cặp không chắc chắn.
9. Cài đặt triplet loss và batch-hard mining bằng PyTorch.
10. Đánh giá embedding bằng retrieval metrics và split không rò rỉ.

## 1. Metric learning và embedding space

Metric learning học một hàm ánh xạ:

\[
f_\theta:\mathcal X\rightarrow\mathbb R^d,
\]

biến một mẫu đầu vào \(x\) thành embedding:

\[
\mathbf z=f_\theta(x).
\]

Mục tiêu là để khoảng cách giữa hai embedding phản ánh mức độ tương tự theo quan hệ của bài toán. Ví dụ:

- Ảnh của cùng một người: embedding nên gần nhau.
- Hai ảnh sản phẩm cùng mã hàng: embedding nên gần nhau.
- Câu có ý nghĩa tương đương: embedding nên gần nhau.
- Hai đoạn âm thanh cùng nguồn/sự kiện: embedding nên gần nhau.
- Node hoặc graph có cùng vai trò/nhãn: embedding nên gần nhau nếu task định nghĩa quan hệ đó.

“Gần” và “xa” phải được định nghĩa theo mục tiêu ứng dụng. Hai ảnh có cùng nhãn coarse-grained chưa chắc giống nhau ở mọi chi tiết; hai câu khác từ ngữ có thể cùng nghĩa; hai mẫu khác class có thể vẫn rất giống về nội dung.

### 1.1. Hàm khoảng cách

Các lựa chọn phổ biến:

**Euclidean distance**

\[
d(\mathbf a,\mathbf b)
=
\|\mathbf a-\mathbf b\|_2.
\]

**Squared Euclidean distance**

\[
d^2(\mathbf a,\mathbf b)
=
\|\mathbf a-\mathbf b\|_2^2.
\]

**Cosine similarity**

\[
s_{\cos}(\mathbf a,\mathbf b)
=
\frac{\mathbf a^\top\mathbf b}
{\|\mathbf a\|_2\|\mathbf b\|_2}.
\]

Có thể định nghĩa cosine distance là:

\[
d_{\cos}(\mathbf a,\mathbf b)=1-s_{\cos}(\mathbf a,\mathbf b).
\]

Nếu embedding được L2-normalize, cosine similarity và squared Euclidean distance có quan hệ:

\[
\|\mathbf a-\mathbf b\|_2^2
=
2-2\,\mathbf a^\top\mathbf b
=
2(1-s_{\cos}(\mathbf a,\mathbf b)).
\]

Quan hệ này chỉ áp dụng khi cả hai vector có norm bằng 1. Cần ghi rõ loại distance và normalization khi báo margin, vì margin 0.2 trên squared distance không tương đương margin 0.2 trên Euclidean hoặc cosine distance.

### 1.2. L2 normalization

Một cách phổ biến là chuẩn hóa embedding:

\[
\hat{\mathbf z}
=
\frac{\mathbf z}{\|\mathbf z\|_2+\epsilon}.
\]

Sau normalization, embedding nằm trên mặt cầu đơn vị. Điều này giúp cosine similarity và dot product dễ diễn giải hơn, đồng thời hạn chế mô hình giảm loss chỉ bằng cách thay đổi độ lớn vector.

Normalization không bắt buộc cho mọi triplet model. Nếu dùng Euclidean distance không chuẩn hóa, norm embedding có thể mang thông tin nhưng cũng khiến scale trở thành một phần của bài toán tối ưu.

## 2. Triplet: anchor, positive và negative

Một triplet được ký hiệu:

\[
(a,p,n),
\]

trong đó:

- \(a\): anchor sample.
- \(p\): positive sample có quan hệ tương tự với anchor.
- \(n\): negative sample được xem là không tương tự với anchor theo nhãn/quan hệ đã định nghĩa.

Encoder dùng chung thường ánh xạ cả ba mẫu:

\[
\mathbf z_a=f_\theta(a),\quad
\mathbf z_p=f_\theta(p),\quad
\mathbf z_n=f_\theta(n).
\]

Triplet loss khuyến khích:

\[
d(\mathbf z_a,\mathbf z_p)
+
m
<
d(\mathbf z_a,\mathbf z_n),
\]

với \(m>0\) là margin.

### 2.1. Ví dụ ảnh

Giả sử mục tiêu là nhận dạng danh tính:

- Anchor: ảnh người A ở góc nhìn thứ nhất.
- Positive: ảnh khác của cùng người A.
- Negative: ảnh người B.

Mô hình cần học embedding để ảnh của A gần anchor hơn ảnh của B ít nhất một khoảng margin.

Positive không nhất thiết là ảnh giống pixel. Khác ánh sáng, pose, camera hoặc nền vẫn có thể là cùng identity. Đây là lý do metric learning hữu ích cho retrieval và verification.

### 2.2. Ví dụ văn bản

Với semantic retrieval:

- Anchor: “Làm thế nào đổi mật khẩu tài khoản?”
- Positive: “Hướng dẫn đặt lại mật khẩu.”
- Negative: “Cách thay pin điện thoại.”

Nếu negative được chọn là “Tôi không đăng nhập được vì quên mật khẩu”, cặp này có thể thực chất liên quan đến cùng intent. Nếu dataset gán nhãn coarse hoặc thiếu quan hệ semantic, nó có thể là false negative.

### 2.3. Quan hệ nhãn phải phản ánh task

Không phải mọi cặp khác class đều là negative trong mọi ứng dụng. Ví dụ:

- Phân loại loài: hai giống chó khác nhau có thể cùng nhóm chó.
- Nhận dạng sản phẩm: hai SKU khác nhau có thể gần như cùng một sản phẩm nhưng khác màu.
- Tìm kiếm văn bản: hai câu khác annotation ID có thể trả lời cùng câu hỏi.
- Đồ thị: hai graph có label khác nhưng cấu trúc gần tương đương theo một thuộc tính khác.

Trước khi xây triplet, phải định nghĩa positive/negative theo quan hệ mà sản phẩm thực sự cần phân biệt.

## 3. Triplet loss và margin

Một dạng triplet loss phổ biến:

\[
\boxed{
L_{\mathrm{triplet}}
=
\max\left(
d(a,p)-d(a,n)+m,\ 0
\right).
}
\]

Với batch gồm \(B\) triplets:

\[
L=
\frac{1}{B}
\sum_{i=1}^{B}
\max\left(
d(a_i,p_i)-d(a_i,n_i)+m,\ 0
\right).
\]

Nếu negative đã xa anchor hơn positive ít nhất \(m\), loss bằng 0. Nếu chưa đạt margin, loss dương và gradient điều chỉnh embedding.

Một số tài liệu dùng squared Euclidean distance:

\[
L_{\mathrm{sq}}
=
\max\left(
\|\mathbf z_a-\mathbf z_p\|_2^2
-
\|\mathbf z_a-\mathbf z_n\|_2^2
+m,\ 0
\right).
\]

Hai dạng này khác nhau về scale và gradient. Margin phải được chọn cùng distance function; không copy margin giữa các implementation mà không kiểm tra.

### 3.1. Ý nghĩa margin

Margin \(m\) tạo khoảng cách an toàn giữa positive và negative.

- Margin quá nhỏ: mô hình có thể học separation yếu.
- Margin quá lớn: nhiều triplets khó thỏa mãn, gradient có thể không ổn định hoặc mô hình khó hội tụ.
- Margin phù hợp: đủ phân biệt nhưng vẫn có lượng triplets đóng góp loss hữu ích.

Margin không phải ngưỡng phân loại xác suất. Nó hoạt động trong không gian distance/score của embedding.

### 3.2. Hinge loss và active triplets

Triplet chỉ đóng góp loss khi:

\[
d(a,p)-d(a,n)+m>0.
\]

Đó là active/violating triplet. Khi mọi negative đều đủ xa, loss bằng 0 và gradient từ triplet đó bằng 0.

Nếu phần lớn triplets là easy, mô hình nhận ít tín hiệu học. Mining giúp chọn những negative còn vi phạm hoặc gần biên. Nhưng nếu chỉ chọn mẫu cực khó, training có thể bị chi phối bởi outliers, nhãn sai hoặc false negatives.

### 3.3. Triplet loss không đảm bảo global ranking hoàn hảo

Triplet loss áp ràng buộc trên các triplets được lấy mẫu. Mô hình có thể thỏa mãn triplets trong training mà vẫn xếp hạng kém trên candidate pool mới. Kết quả phụ thuộc:

- Cách lấy anchor/positive/negative.
- Mức bao phủ class và domain.
- Số triplets và số lần cập nhật.
- Batch construction.
- Distance và margin.
- Split/evaluation protocol.

Vì thế cần đánh giá retrieval trên held-out entities hoặc queries, không chỉ báo training loss.

## 4. Easy, hard và semi-hard negatives

Đặt:

\[
d_{ap}=d(a,p),\qquad d_{an}=d(a,n).
\]

Phân loại negative thường dựa vào khoảng cách tương đối:

### 4.1. Easy negative

\[
d_{an}\ge d_{ap}+m.
\]

Negative đã nằm ngoài biên cần thiết; triplet loss bằng 0. Mẫu này ít tạo gradient tại bước hiện tại.

Ví dụ anchor là ảnh mèo, negative là ảnh xe tải; mô hình dễ phân biệt ngay từ đầu.

### 4.2. Hard negative

\[
d_{an}<d_{ap}.
\]

Negative còn gần anchor hơn positive. Đây là mẫu vi phạm mạnh và thường tạo loss lớn.

Hard negative có thể giúp mô hình học ranh giới tinh tế, nhưng cũng có thể là:

- Nhãn bị sai.
- Positive chưa được gán nhãn.
- Mẫu đa nghĩa hoặc cùng nội dung ở mức semantic.
- Outlier hoặc corrupt sample.
- Cặp thuộc quan hệ khác với định nghĩa task.

Không nên mặc định mọi hard negative đều là negative đúng.

### 4.3. Semi-hard negative

\[
d_{ap}<d_{an}<d_{ap}+m.
\]

Negative xa anchor hơn positive nhưng chưa đủ margin, vì vậy loss vẫn dương. Semi-hard thường là lựa chọn cân bằng: có gradient hữu ích nhưng ít cực đoan hơn hard negative.

Một số định nghĩa trong tài liệu có thể dùng điều kiện khác tùy distance và loss. Khi triển khai, cần nêu rõ quy tắc mining đang dùng.

### 4.4. Minh họa bằng khoảng cách

Giả sử:

\[
d_{ap}=0.6,\qquad m=0.2.
\]

- Negative có \(d_{an}=1.0\): easy, vì \(1.0\ge0.8\).
- Negative có \(d_{an}=0.7\): semi-hard, vì \(0.6<0.7<0.8\).
- Negative có \(d_{an}=0.4\): hard, vì \(0.4<0.6\).

Triplet loss tương ứng:

- Easy: \(\max(0.6-1.0+0.2,0)=0\).
- Semi-hard: \(\max(0.6-0.7+0.2,0)=0.1\).
- Hard: \(\max(0.6-0.4+0.2,0)=0.4\).

Hard negative tạo loss lớn hơn, nhưng không có nghĩa nó luôn là mẫu tốt hơn để huấn luyện.

## 5. Xây batch để có đủ triplets

Nếu mỗi batch chứa một mẫu của mỗi class, gần như không có positive pair trong batch. Batch sampler cần chọn nhiều mẫu thuộc cùng class.

### 5.1. P×K batch sampling

Một cách thường dùng:

- Chọn \(P\) class/identity.
- Chọn \(K\) samples cho mỗi class.
- Batch size \(B=P\times K\).

Ví dụ \(P=8,K=4\) tạo batch 32 samples, mỗi class có bốn mẫu. Với mỗi anchor, có \(K-1\) positive candidates cùng class và nhiều negative candidates từ class khác.

Ưu điểm:

- Có positive và negative candidates ngay trong batch.
- Có thể tính pairwise distance matrix hiệu quả.
- Hỗ trợ batch-hard mining.
- Giảm phụ thuộc vào triplets được tạo offline cố định.

Điều kiện: mỗi class được chọn phải có ít nhất hai samples. Nếu class hiếm chỉ có một mẫu, cần sampler đặc biệt hoặc bỏ class đó khỏi batch mining.

### 5.2. Batch-hard mining

Với mỗi anchor \(a_i\):

- Chọn positive xa nhất trong batch cùng class.
- Chọn negative gần nhất trong batch khác class.

\[
p_i^*=
\arg\max_{p:y_p=y_i,\ p\ne i}d(a_i,p),
\]

\[
n_i^*=
\arg\min_{n:y_n\ne y_i}d(a_i,n).
\]

Loss:

\[
L_{\mathrm{BH}}
=
\frac{1}{B}
\sum_i
\max(d(a_i,p_i^*)-d(a_i,n_i^*)+m,0).
\]

Batch-hard tạo thử thách mạnh vì chọn positive khó nhất và negative khó nhất trong batch. Nhưng negative gần nhất có thể là false negative hoặc annotation error. Nếu batch có nhiều mẫu cùng semantic subclass, mining theo class ID thô có thể đẩy những mẫu đáng lẽ gần nhau ra xa.

### 5.3. Batch-all mining

Batch-all dùng mọi triplet hợp lệ trong batch:

\[
L_{\mathrm{BA}}
=
\frac{1}{|\mathcal T|}
\sum_{(a,p,n)\in\mathcal T}
\max(d(a,p)-d(a,n)+m,0).
\]

Có thể chỉ lấy trung bình trên active triplets để tránh nhiều zero-loss triplets làm loãng gradient. Cần định nghĩa reduction rõ ràng.

Batch-all có độ phủ rộng nhưng số triplets tăng nhanh theo batch size và có thể bị chi phối bởi các cặp dễ hoặc noisy labels.

### 5.4. Batch-hard và batch-all không phải luôn tốt hơn nhau

- Batch-hard tập trung vào biên khó, gradient mạnh, nhưng nhạy với false negatives/outliers.
- Batch-all dùng nhiều quan hệ hơn, nhưng tốn tính toán và có thể pha loãng tín hiệu.
- Semi-hard mining chọn các negative trong vùng vi phạm vừa phải.
- Random negative sampling đơn giản, hữu ích làm baseline và giảm chi phí.

Nên bắt đầu bằng baseline ổn định, theo dõi tỷ lệ active triplets và false-negative audits, sau đó tăng độ khó mining.

## 6. Hard negative mining: online và offline

### 6.1. Online mining

Online mining chọn negative ngay trong batch hoặc từ embedding hiện tại trong quá trình huấn luyện.

Quy trình:

1. Lấy batch theo P×K.
2. Chạy encoder tạo embeddings.
3. Tính pairwise distances.
4. Xác định positive/negative masks theo labels.
5. Chọn hard hoặc semi-hard negatives.
6. Tính triplet loss và cập nhật model.

Ưu điểm: embedding và mining đồng bộ với model hiện tại; không cần lưu danh sách negative cố định. Nhược điểm: mining chỉ nhìn thấy candidates trong batch, do đó batch composition ảnh hưởng mạnh đến độ khó.

### 6.2. Offline mining

Offline mining tạo danh sách triplets hoặc negative candidates trước một giai đoạn training:

1. Encode tập dữ liệu bằng checkpoint hiện tại.
2. Tìm nearest neighbors hoặc candidate negatives.
3. Lọc theo labels/metadata.
4. Lưu triplets hoặc candidate lists.
5. Huấn luyện trên danh sách đó trong một số bước/epoch.
6. Mining lại khi embedding thay đổi đáng kể.

Ưu điểm: có thể tìm candidates trên corpus lớn hơn batch và dùng nearest-neighbor index. Nhược điểm: embeddings cũ dần khi model cập nhật; negative list trở nên stale và có thể tập trung vào lỗi đã được sửa hoặc false negatives.

### 6.3. Memory bank và cross-batch memory

Memory bank lưu embeddings của samples từ các batch trước để mở rộng candidate pool. Cross-batch memory tương tự nhưng thường giữ một queue/buffer ngắn hơn.

Lợi ích:
- Nhiều negatives hơn mà không tăng batch size.
- Có thể mining candidates từ nhiều class.
- Hữu ích khi batch bị giới hạn bởi GPU memory.

Rủi ro:
- Embeddings trong bank được tạo bởi phiên bản encoder cũ.
- Cùng một entity có thể xuất hiện nhiều lần.
- False negatives có thể tồn tại lâu trong queue.
- Cần đồng bộ labels, IDs và version/update policy.

Có thể giảm stale embeddings bằng queue ngắn, refresh định kỳ hoặc dùng momentum encoder; nhưng không biện pháp nào tự giải quyết nhãn thiếu.

### 6.4. Distance-weighted sampling

Trong không gian embedding chuẩn hóa có chiều cao, nhiều negative có thể tập trung ở khoảng cách tương tự. Chọn negative gần nhất một cách tuyệt đối đôi khi quá cực đoan. Distance-weighted sampling điều chỉnh xác suất lấy mẫu theo phân phối khoảng cách để ưu tiên vùng informative mà không luôn chọn nearest neighbor.

Một dạng trực giác là giảm trọng số cho negative quá gần hoặc quá xa và lấy mẫu theo một phân phối đã điều chỉnh. Công thức cụ thể phụ thuộc giả định hình học, chuẩn hóa và implementation. Không nên áp dụng một density correction mà không kiểm tra numerical stability hoặc phân phối embedding thực tế.

## 7. False negative là gì?

False negative xảy ra khi một cặp được coi là negative trong training nhưng theo quan hệ thực tế của task, hai mẫu đáng lẽ là positive hoặc ít nhất không nên bị đẩy xa mạnh.

Triplet loss giả định:

\[
y(a)=y(p),\qquad y(a)\ne y(n).
\]

Nếu điều kiện thứ hai sai theo semantic/identity/relationship cần học, gradient sẽ đẩy hai mẫu liên quan ra xa.

### 7.1. Nhãn thiếu (incomplete labels)

Dataset có thể chỉ gán một số positive relationships:

- Hai ảnh cùng người nhưng chỉ một ảnh có identity metadata đầy đủ.
- Hai câu hỏi tương đương nhưng annotation chỉ đánh dấu một câu trả lời.
- Hai sản phẩm gần như cùng loại nhưng catalog dùng hai category ID khác nhau.
- Hai protein tương tác nhưng database chưa ghi nhận quan hệ.
- Hai node có vai trò tương tự nhưng label chưa được cập nhật.

Nếu cặp không được ghi nhận bị coi là negative, mining gần nhất sẽ thường chọn đúng những cặp tương tự chưa được gán nhãn.

### 7.2. Nhãn coarse và quan hệ phân cấp

Một taxonomy có thể có nhiều mức:

- Cùng lớp con.
- Khác lớp con nhưng cùng lớp cha.
- Khác lớp cha.
- Không liên quan.

Nếu task muốn phân biệt class con, một số cặp cùng class cha có thể được xem là negative; nhưng đẩy chúng xa mạnh có thể làm hỏng cấu trúc semantic mong muốn.

Có thể dùng hierarchical labels, multi-similarity labels hoặc graded relevance thay cho binary positive/negative.

### 7.3. Mẫu đa nghĩa và multi-label

Một mẫu có thể thuộc nhiều lớp hoặc nhiều intent. Ví dụ ảnh có cả xe đạp và người; câu hỏi vừa liên quan thanh toán vừa liên quan tài khoản; âm thanh chứa nhiều nguồn.

Nếu ép mỗi mẫu vào một class duy nhất, cặp có quan hệ chồng lấn có thể bị gán negative sai. Cần định nghĩa relation theo multi-label, partial label hoặc annotation policy.

### 7.4. Near-duplicate và augmentations

Hai bản ghi gần trùng có thể xuất hiện với ID khác nhau:

- Crop/resize của cùng ảnh.
- Hai frame liền kề trong video.
- Cùng câu được chuẩn hóa khác nhau.
- Cùng bản ghi âm qua codec khác.
- Hai graph snapshot gần giống.

Nếu split/metadata không giữ source IDs, mô hình có thể coi bản sao là negative. Ngược lại, nếu hai augmentation của cùng mẫu bị đưa thành positive trong cùng batch nhưng augmentation làm thay đổi semantics, positive pair cũng có thể không hợp lệ.

### 7.5. Hardest negative thường chứa rủi ro cao hơn

Negative gần anchor nhất có thể là:
- Một mẫu khác lớp nhưng thật sự rất giống (hard negative hợp lệ).
- Một positive chưa được gán nhãn (false negative).
- Một mẫu nhiễu hoặc corrupt.
- Một mẫu thuộc lớp khác nhưng có semantic overlap.
- Một duplicate chưa phát hiện.

Vì vậy, tỷ lệ hard negatives được xác minh là true negatives quan trọng hơn chỉ số khoảng cách trung bình của negative.

## 8. Dấu hiệu phát hiện false negatives

Không có một phép thử duy nhất. Nên kết hợp metadata, cấu trúc label, nearest-neighbor inspection và đánh giá thủ công.

### 8.1. Nearest-neighbor audit

Với mỗi anchor, xem top-K nearest neighbors và nhãn/metadata của chúng. Tìm các trường hợp:

- Nhãn khác nhưng nội dung gần như giống.
- Hai mẫu cùng source/entity nhưng ID khác.
- Cùng intent/topic nhưng label khác.
- Quan hệ positive được ghi nhận ở nguồn dữ liệu khác.
- Nhãn không chắc chắn hoặc thiếu.

Nên lấy mẫu audit từ nhiều class, domain và khoảng cách, không chỉ chọn các lỗi rõ nhất.

### 8.2. Tỷ lệ nhãn không nhất quán

Có thể theo dõi:
- Tỷ lệ nearest neighbors khác class nhưng được người đánh giá xem là tương tự.
- Tỷ lệ negative candidate bị loại sau audit.
- Tỷ lệ hard negatives có duplicate/source ID trùng.
- Tỷ lệ annotator disagreement.
- Tỷ lệ cặp không đủ thông tin để xác định quan hệ.

Các số này là diagnostic, không phải metric chất lượng embedding độc lập.

### 8.3. Mining stability

Nếu một mẫu liên tục là nearest negative của nhiều anchor và bị chọn qua nhiều epoch, hãy xem xét nó. Nó có thể là:
- Một negative thực sự khó.
- Một outlier.
- Một mislabeled sample.
- Một positive chưa được gán nhãn với nhiều anchor.

Theo dõi ID và lịch sử mining giúp ưu tiên kiểm tra các mẫu xuất hiện lặp lại.

### 8.4. Manual review và adjudication

Quy trình review:
1. Hiển thị anchor, positive và negative candidate.
2. Hiển thị metadata liên quan và nguồn dữ liệu.
3. Yêu cầu annotator đánh giá quan hệ theo guideline của task.
4. Nếu cần, dùng annotator thứ hai để adjudicate disagreement.
5. Ghi nhãn confirmed negative, possible positive hoặc uncertain.
6. Không tự động biến mọi uncertain pair thành positive.

Đánh giá phải độc lập với việc model muốn kéo cặp đó gần hay xa; tránh để dự đoán của chính model quyết định ground truth.

## 9. Giảm false negative và làm mining an toàn hơn

### 9.1. Loại cặp đã biết có quan hệ

Dùng metadata/source IDs để loại:
- Cùng identity.
- Duplicate/near-duplicate.
- Cùng group positive đã biết.
- Quan hệ tương đương theo ontology.
- Cặp đã được xác nhận là positive ở nguồn ngoài.

Với graph incomplete hoặc retrieval, cần lưu positive relations đã biết từ nhiều nguồn và xác định snapshot thời gian.

### 9.2. Ignore uncertain negatives

Nếu không chắc cặp có phải negative, có thể bỏ cặp khỏi mining/loss thay vì gán nhãn 0 chắc chắn.

Ví dụ, tạo masks:
- Positive mask: quan hệ positive đã biết.
- Negative mask: quan hệ negative được xác nhận.
- Ignore mask: unknown/ambiguous.

Cách này giảm lượng training pairs nhưng có thể làm mất một phần hard examples. Cần theo dõi số active triplets và coverage.

### 9.3. Multi-positive learning

Thay vì chọn đúng một positive, có thể dùng nhiều positives cho mỗi anchor. Ví dụ supervised contrastive loss tổng hợp nhiều positives trong batch. Điều này giúp biểu diễn một class có biến thiên nội tại tốt hơn.

Tuy nhiên, multi-positive chỉ hữu ích khi positive labels đáng tin cậy. Nếu cùng class ID chứa nhiều semantics không tương thích, gom tất cả thành positive vẫn gây label noise.

### 9.4. Soft labels và graded relations

Có thể gán mức độ tương tự \(r(a,n)\) thay vì binary. Ví dụ:
- 1.0: cùng identity/intent.
- 0.5: cùng nhóm cha hoặc có liên quan.
- 0.0: không liên quan.

Loss cần được thiết kế để phản ánh graded relevance; không nên chỉ thay nhãn 0/1 trong triplet loss mà không định nghĩa toán học. Một lựa chọn là margin phụ thuộc quan hệ hoặc ranking objective có relevance levels.

### 9.5. Debiased negative sampling

Trong contrastive/metric learning, sampling negatives ngẫu nhiên từ batch có thể vô tình lấy positive chưa được gán nhãn. Debiased sampling cố gắng giảm xác suất hoặc ảnh hưởng của những cặp có khả năng là positive tiềm ẩn.

Các hướng thực tế:
- Loại candidates có metadata overlap.
- Dùng confidence score của negative.
- Hạn chế chọn nearest neighbor quá sát khi nhãn chưa chắc.
- Giảm trọng số uncertain pairs.
- Audit và cập nhật positive graph/label set.
- Báo sensitivity khi thay đổi negative sampling policy.

Không có heuristic nào bảo đảm loại hết false negatives nếu quan hệ thực tế chưa được quan sát.

### 9.6. Curriculum mining

Có thể tăng độ khó mining theo tiến trình:

1. Bắt đầu bằng random/easy negatives để ổn định embedding.
2. Chuyển sang semi-hard negatives khi mô hình đã học cấu trúc cơ bản.
3. Thêm hard negatives đã được xác minh.
4. Giảm cường độ mining nếu training loss dao động hoặc false-negative rate tăng.

Curriculum giúp tránh đưa các cặp cực khó vào quá sớm. Tuy nhiên, cần xác định lịch dựa trên validation/audit chứ không chỉ số epoch cố định.

## 10. PyTorch: triplet loss cơ bản

PyTorch có sẵn TripletMarginLoss. Ví dụ:

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F

embedding_net = nn.Sequential(
    nn.Linear(128, 256),
    nn.ReLU(),
    nn.Linear(256, 64),
)

triplet_loss = nn.TripletMarginLoss(
    margin=0.2,
    p=2,
    eps=1e-6,
    reduction="mean",
)

anchor_x = torch.randn(16, 128)
positive_x = torch.randn(16, 128)
negative_x = torch.randn(16, 128)

anchor_z = F.normalize(embedding_net(anchor_x), p=2, dim=-1)
positive_z = F.normalize(embedding_net(positive_x), p=2, dim=-1)
negative_z = F.normalize(embedding_net(negative_x), p=2, dim=-1)

loss = triplet_loss(anchor_z, positive_z, negative_z)
~~~

Đây là ví dụ minh họa shape và API; dữ liệu random không có quan hệ positive/negative thực nên không phải thí nghiệm metric learning có ý nghĩa.

### 10.1. Tự viết squared-distance triplet loss

~~~python
def pairwise_squared_distance(x, y):
    return ((x - y) ** 2).sum(dim=-1)

def squared_triplet_loss(anchor, positive, negative, margin=0.2):
    d_ap = pairwise_squared_distance(anchor, positive)
    d_an = pairwise_squared_distance(anchor, negative)
    losses = F.relu(d_ap - d_an + margin)
    return losses.mean()
~~~

Hàm này dùng squared Euclidean distance. Margin 0.2 trong hàm này không tương đương margin 0.2 của TripletMarginLoss, vì API trên dùng Euclidean norm.

## 11. PyTorch: batch-hard mining từ distance matrix

Giả sử batch có embeddings z shape [B,D] và labels shape [B]. Ta tính pairwise distance giữa mọi mẫu.

~~~python
import torch
import torch.nn.functional as F

def pairwise_euclidean_distance(embeddings, eps=1e-12):
    dot = embeddings @ embeddings.t()
    sq_norm = torch.diagonal(dot)
    dist_sq = sq_norm[:, None] + sq_norm[None, :] - 2 * dot
    dist_sq = dist_sq.clamp_min(0.0)
    return torch.sqrt(dist_sq + eps)

def batch_hard_triplet_loss(embeddings, labels, margin=0.2):
    distances = pairwise_euclidean_distance(embeddings)

    labels = labels.view(-1, 1)
    same = labels.eq(labels.t())
    eye = torch.eye(
        labels.size(0),
        dtype=torch.bool,
        device=labels.device,
    )

    positive_mask = same & ~eye
    negative_mask = ~same

    has_positive = positive_mask.any(dim=1)
    has_negative = negative_mask.any(dim=1)
    valid_anchor = has_positive & has_negative

    if not valid_anchor.any():
        # Không có triplet hợp lệ trong batch.
        return embeddings.sum() * 0.0

    hardest_positive = distances.masked_fill(
        ~positive_mask, float("-inf")
    ).max(dim=1).values

    hardest_negative = distances.masked_fill(
        ~negative_mask, float("inf")
    ).min(dim=1).values

    losses = F.relu(
        hardest_positive[valid_anchor]
        - hardest_negative[valid_anchor]
        + margin
    )
    return losses.mean()
~~~

Hàm này loại self-pairs khỏi positive mask và bỏ anchor không có positive hoặc negative candidate. Nếu batch có một class duy nhất hoặc mọi class chỉ có một sample, loss trả về zero có gradient hợp lệ thay vì lỗi reduce trên tensor rỗng.

Cần lưu ý: batch-hard ở đây chọn negative gần nhất trong mọi class khác. Nó không biết cặp đó có phải false negative về semantic hay không. Với dữ liệu incomplete labels, cần bổ sung ignore masks hoặc lọc candidate bằng metadata.

### 11.1. P×K sampler đơn giản

Một sampler có thể chọn P labels và K indices cho mỗi label. Mã dưới đây minh họa ý tưởng với label dạng số nguyên và mỗi class có ít nhất K samples:

~~~python
import random
from collections import defaultdict

def build_label_to_indices(labels):
    mapping = defaultdict(list)
    for index, label in enumerate(labels):
        mapping[int(label)].append(index)
    return mapping

def sample_pk_indices(label_to_indices, p, k):
    eligible = [
        label for label, indices in label_to_indices.items()
        if len(indices) >= k
    ]
    if len(eligible) < p:
        raise ValueError("not enough classes with at least K samples")

    chosen_labels = random.sample(eligible, p)
    batch_indices = []

    for label in chosen_labels:
        batch_indices.extend(random.sample(label_to_indices[label], k))

    return batch_indices
~~~

Trong DataLoader thực tế, nên triển khai BatchSampler để sinh batch indices trực tiếp, đặt seed cho Python/NumPy/PyTorch và đảm bảo không vô tình lặp lại cùng một sample trong batch nếu không chủ đích.

## 12. Semi-hard mining với masks

Một chiến lược semi-hard tìm negative có khoảng cách lớn hơn positive nhưng vẫn nhỏ hơn positive distance cộng margin:

\[
d_{ap}<d_{an}<d_{ap}+m.
\]

Nếu có nhiều candidates, có thể chọn một semi-hard negative ngẫu nhiên hoặc chọn candidate có khoảng cách gần nhất trong vùng semi-hard. Nếu không có semi-hard candidate, có thể:
- Bỏ triplet ở anchor đó.
- Dùng random negative hợp lệ.
- Dùng hard negative đã qua kiểm tra.
- Tạm thời không tính loss cho anchor đó.

Không nên tự động fallback sang nearest negative mà không xem xét false-negative risk.

Một hàm kiểm tra khái niệm cho một anchor:

~~~python
def select_semi_hard(dist_ap, negative_distances, margin):
    valid = (
        (negative_distances > dist_ap)
        & (negative_distances < dist_ap + margin)
    )
    candidates = negative_distances[valid]

    if candidates.numel() == 0:
        return None

    # Chọn semi-hard gần nhất trong vùng hợp lệ.
    return candidates.min()
~~~

Trong code huấn luyện thật, cần giữ index của candidate để lấy embedding và label/metadata, không chỉ giữ distance.

## 13. Đánh giá embedding sau triplet learning

Training loss không trực tiếp cho biết embedding hữu ích trong ứng dụng. Đánh giá nên mô phỏng retrieval/verification thực tế.

### 13.1. Retrieval protocol

1. Tạo gallery embeddings từ tập reference.
2. Tạo query embeddings từ tập query độc lập.
3. Tính similarity/distance query-gallery.
4. Xếp hạng candidates.
5. Tính metric dựa trên relevance labels.

Nếu query và gallery chứa cùng ảnh gốc, crop hoặc identity ở cả hai tập trái protocol, kết quả có thể bị lạc quan. Cần group split theo identity/source/session tùy mục tiêu.

### 13.2. Recall@K

Recall@K đo tỷ lệ query có ít nhất một positive trong top K hoặc tỷ lệ positives được truy hồi trong top K; cần ghi rõ định nghĩa. Một định nghĩa hit-based thường dùng:

\[
\mathrm{Recall@K}
=
\frac{1}{Q}
\sum_{q=1}^{Q}
\mathbb 1[
\text{có positive trong top-K của }q
].
\]

Với nhiều positives/query, có thể dùng fraction-of-relevant-items recall:

\[
\mathrm{Recall@K}
=
\frac{1}{Q}\sum_q
\frac{|\mathrm{TopK}(q)\cap R_q|}{|R_q|}.
\]

Hai cách không giống nhau; báo cáo phải nói rõ.

### 13.3. Precision@K, MAP và NDCG

- **Precision@K:** tỷ lệ top-K candidates là relevant.
- **Average Precision (AP):** tổng hợp precision tại các vị trí có relevant items; MAP là mean AP qua queries.
- **NDCG@K:** đánh giá ranking với relevance có thể graded và discount theo vị trí.

Với multi-positive retrieval, MAP/NDCG có thể cung cấp góc nhìn sâu hơn một hit-based Recall@K.

### 13.4. Verification metrics

Nếu ứng dụng quyết định hai mẫu có cùng identity/quan hệ hay không:

- ROC-AUC.
- Precision-recall curve/AP.
- FAR/FRR tại threshold.
- Equal Error Rate (EER) trong một số bài toán verification.
- Calibration nếu score được diễn giải như xác suất.

Threshold phải chọn trên validation, không tối ưu trực tiếp trên test.

### 13.5. Retrieval theo slice

Báo kết quả theo:
- Class/identity.
- Số positives trong gallery.
- Domain/camera/device.
- Độ khó query.
- Chất lượng ảnh/âm thanh/văn bản.
- Head/tail classes.
- Tỷ lệ label uncertainty.

Điều này giúp phát hiện embedding chỉ hoạt động tốt trên class phổ biến hoặc domain train.

## 14. Thiết kế thí nghiệm và kiểm soát leakage

### 14.1. Split theo đơn vị độc lập

Tùy ứng dụng:
- Person re-identification: split theo identity nếu mục tiêu là identity mới.
- Image retrieval: group theo source image/product/session.
- Semantic text retrieval: split theo query intent/document cluster để tránh paraphrase trùng.
- Audio retrieval: split theo recording/session/speaker khi phù hợp.
- Graph embedding: split theo graph/entity hoặc thời gian.

Không random split các augmentation/crop từ cùng mẫu gốc vào cả train và test.

### 14.2. Mining chỉ trên tập train

Hard negative mining phải dùng candidates được phép từ train. Không lấy test embeddings/labels để tìm negative cho training. Nếu dùng external memory bank, ghi rõ nguồn dữ liệu và đảm bảo không chứa test entities theo protocol.

Validation có thể dùng để chọn margin, mining strategy hoặc checkpoint; test chỉ dùng đánh giá cuối sau khi khóa quyết định.

### 14.3. Kiểm soát biến trong ablation

Một so sánh mining nên giữ cố định:
- Encoder architecture và embedding dimension.
- Preprocessing/augmentation.
- Optimizer, learning rate và training steps.
- Batch size/P×K.
- Margin và distance function (trừ khi đó là biến đang nghiên cứu).
- Dataset split và candidate protocol.
- Random seeds hoặc số lần chạy.

Ablation có thể so:
- Random negatives vs semi-hard vs batch-hard.
- Euclidean vs squared Euclidean vs cosine distance.
- L2 normalization on/off.
- Margin khác nhau.
- Batch composition P×K.
- Có/không lọc uncertain pairs.
- Có/không dùng multiple positives.

### 14.4. Báo cáo mining diagnostics

Nên theo dõi:
- Tỷ lệ active triplets.
- Phân phối \(d_{ap}\) và \(d_{an}\).
- Tỷ lệ easy/hard/semi-hard negatives.
- Số anchor hợp lệ trong mỗi batch.
- Tỷ lệ anchor không có positive/negative.
- Tỷ lệ negative bị loại vì metadata/uncertainty.
- Tỷ lệ false negative phát hiện qua audit.
- Training/validation retrieval metrics.
- Gradient norm và loss stability.

Nếu hard mining làm training loss giảm nhưng validation retrieval giảm, hãy kiểm tra false negatives, outliers, split và candidate distribution trước khi tăng thêm độ khó mining.

## 15. Các lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Positive và negative được định nghĩa chỉ bằng ID mà không theo task | Cặp semantic tương tự bị đẩy xa | Xây relation policy và xử lý multi-label/hierarchical labels. |
| Dùng toàn random negatives | Phần lớn triplets quá dễ, ít gradient | Theo dõi active triplets, thử semi-hard mining. |
| Luôn chọn nearest negative | False negatives/outliers chi phối gradient | Audit nearest neighbors, lọc uncertain pairs. |
| Batch chỉ có một mẫu mỗi class | Không có positive pairs | Dùng P×K sampler hoặc memory positives. |
| Không loại self-pair | Anchor có thể được chọn làm positive của chính nó | Mask diagonal của distance matrix. |
| Không xử lý anchor thiếu positive/negative | NaN hoặc lỗi reduce trên tensor rỗng | Mask valid anchors và kiểm tra sampler. |
| Nhầm Euclidean với squared Euclidean | Margin và loss scale không còn tương thích | Ghi rõ distance và hiệu chỉnh margin. |
| Quên L2 normalization khi giả định cosine geometry | Khoảng cách bị ảnh hưởng bởi vector norm | Chuẩn hóa nhất quán hoặc dùng distance phù hợp. |
| Offline negatives không được refresh | Candidate list stale theo encoder | Mining lại định kỳ và lưu model version. |
| Memory bank quá cũ | Score không phản ánh embedding hiện tại | Queue ngắn/refresh và quản lý ID/version. |
| Xem non-edge/non-match là negative chắc chắn | False negative từ nhãn thiếu | Dùng unknown/ignore policy và audit. |
| Dùng test để mining hoặc chọn threshold | Test leakage | Mining trên train, chọn bằng validation. |
| Chỉ báo triplet loss | Không biết retrieval có tốt lên không | Báo Recall@K/MAP/NDCG hoặc verification metrics. |
| Random split duplicate/near-duplicate | Kết quả retrieval quá lạc quan | Group split theo source/entity/session. |

## 16. Bài tập tự luyện

**Bài 1 — Triplet loss.** Cho \(d(a,p)=0.6\), \(d(a,n)=0.7\), margin \(m=0.2\). Tính triplet loss. Đây là easy, hard hay semi-hard negative?

**Bài 2 — Phân loại negative.** Với \(d_{ap}=0.6\), \(m=0.2\), phân loại các negative có khoảng cách 1.0, 0.7 và 0.4. Tính loss tương ứng.

**Bài 3 — P×K sampling.** Batch có \(P=6\) classes và \(K=4\) samples mỗi class. Batch size là bao nhiêu? Mỗi anchor có bao nhiêu positive candidates trong batch nếu bỏ chính nó?

**Bài 4 — Batch-hard.** Vì sao batch-hard chọn positive xa nhất và negative gần nhất? Nêu hai rủi ro nếu batch có label noise.

**Bài 5 — False negative.** Một hệ thống semantic search có hai câu khác document ID nhưng cùng trả lời một intent. Nếu chúng được dùng làm anchor và hard negative, gradient có thể gây ra điều gì? Đề xuất cách xử lý.

**Bài 6 — Distance.** Với hai embedding đã L2-normalize và cosine similarity bằng 0.8, tính squared Euclidean distance. Vì sao margin trên squared distance không thể dùng trực tiếp như margin trên Euclidean distance?

**Bài 7 — Retrieval evaluation.** Phân biệt hit-based Recall@K với fraction-of-relevant-items Recall@K. Khi query có nhiều positive documents, metric nào cung cấp thông tin chi tiết hơn?

**Bài 8 — Thiết kế mining.** Bạn xây embedding cho sản phẩm có nhiều biến thể màu và kích thước. Hãy định nghĩa positive/negative, chọn batch sampler, mining strategy, false-negative audit, split và retrieval metrics. Nêu cách tránh đẩy hai biến thể có quan hệ gần nhau ra quá xa nếu mục tiêu tìm kiếm cần xem chúng là related.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(L=\max(0.6-0.7+0.2,0)=0.1\). Vì \(0.6<0.7<0.8\), đây là semi-hard negative.
2. \(d_{an}=1.0\): easy, loss 0. \(d_{an}=0.7\): semi-hard, loss 0.1. \(d_{an}=0.4\): hard, loss 0.4.
3. Batch size \(6\times4=24\). Mỗi anchor có \(K-1=3\) positive candidates cùng class.
4. Positive xa nhất là positive khó nhất; negative gần nhất là negative khó nhất trong batch, tạo ràng buộc mạnh. Rủi ro: positive bị gán sai làm kéo nhầm embedding; nearest negative có thể là false negative hoặc outlier và đẩy hai mẫu liên quan ra xa.
5. Model bị phạt vì đặt hai câu cùng intent gần nhau; gradient đẩy chúng xa và làm hỏng semantic retrieval. Dùng intent/cluster metadata, multi-positive relations, ignore uncertain pair và manual audit.
6. Với vector chuẩn hóa, \(d^2=2(1-0.8)=0.4\). Euclidean distance là \(\sqrt{0.4}\approx0.632\). Margin áp lên hai thang đo khác nhau nên không thể sao chép nguyên giá trị.
7. Hit-based Recall@K chỉ hỏi có ít nhất một positive trong top K; fraction recall đo tỷ lệ toàn bộ positives được truy hồi. Khi nhiều positive/query, fraction recall cung cấp thông tin đầy đủ hơn về coverage.
8. Định nghĩa same SKU/identity là positive nếu task cần exact match; biến thể màu/kích thước có thể là graded-related hoặc positive theo mục tiêu search. Dùng P×K theo SKU/group, semi-hard trước rồi hard negatives đã xác minh; audit nearest neighbors và loại uncertain pairs; split theo product family/source/session để tránh duplicate leakage; đánh giá Recall@K, MAP/NDCG và slice theo category/variant. Có thể dùng hierarchical/graded relevance thay vì coi mọi variant khác SKU là negative tuyệt đối.

</details>

## Ghi nhớ khi áp dụng

- Triplet gồm **anchor, positive, negative**; loss yêu cầu positive gần anchor hơn negative ít nhất một margin.
- Ghi rõ distance function, embedding normalization và margin; Euclidean, squared Euclidean và cosine distance có scale khác nhau.
- Easy negatives thường cho loss bằng 0; semi-hard còn vi phạm margin; hard negatives gần anchor hơn positive.
- Batch P×K tạo positive và negative candidates trong cùng batch; batch-hard chọn positive xa nhất và negative gần nhất.
- Hard negative có thể là true negative khó, nhưng cũng có thể là false negative, outlier hoặc mẫu gán nhãn sai.
- Nhãn thiếu, semantic overlap, multi-label và quan hệ phân cấp là các nguồn false negatives phổ biến.
- Dùng metadata, nearest-neighbor audit, ignore masks, multi-positive hoặc graded relevance để giảm tác động cặp không chắc chắn.
- Online/offline mining và memory bank có trade-off về candidate coverage, chi phí và stale embeddings.
- Đánh giá bằng retrieval/verification metrics trên split độc lập; không chỉ dựa vào triplet training loss.
- Mining chỉ trên dữ liệu train; chọn margin/strategy bằng validation; khóa test và lưu candidate/split protocol để tái lập.
