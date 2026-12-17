# Học không dùng negative tường minh và kiểm soát representation collapse

## 1. Học biểu diễn tự giám sát không cần negative pairs

Self-supervised learning (SSL) tạo tín hiệu huấn luyện từ chính dữ liệu chưa gán nhãn. Với ảnh, một ảnh có thể được biến đổi thành hai góc nhìn (views) bằng crop, color jitter hoặc blur. Mô hình học để biểu diễn hai views có liên hệ với nhau, sau đó dùng encoder đã huấn luyện cho phân loại, truy hồi, phát hiện hoặc tác vụ downstream khác.

Một nhánh SSL phổ biến dùng **contrastive learning**: kéo embedding của positive pair lại gần và đẩy embedding của negative pairs ra xa. Nhưng việc xây dựng negatives có thể khó: batch lớn tốn bộ nhớ, negatives có thể là false negatives, và hiệu quả phụ thuộc cách lấy mẫu.

Các phương pháp **không dùng negative tường minh (negative-free / non-contrastive SSL)** học từ tính nhất quán giữa các views mà không đưa các mẫu khác vào loss như những đối tượng cần đẩy ra xa. Ví dụ tiêu biểu gồm SimSiam, BYOL, Barlow Twins, VICReg, DINO và SwAV. Chúng dùng những cơ chế khác nhau để tránh nghiệm suy biến trong đó mọi input nhận cùng một embedding.

**Representation collapse** là tình trạng biểu diễn mất khả năng phân biệt dữ liệu. Ở dạng toàn phần, mọi input gần như có cùng vector. Ở dạng một phần, mô hình chỉ dùng một số ít chiều hoặc một số ít prototype, làm mất nhiều thông tin dù loss vẫn có thể giảm.

Trong chương **Học tự giám sát** của module **AI_DEEP_LEARNING**, bài học này tập trung vào cách học biểu diễn từ ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị mà không cần negative pairs tường minh. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm.

> **Nguyên tắc:** Không có negatives không có nghĩa là không cần cơ chế chống collapse. Một objective chỉ kéo hai views về gần nhau thường có nghiệm tầm thường: ánh xạ mọi input thành cùng một vector. Kiến trúc, stop-gradient, teacher network hoặc regularization phải làm cho nghiệm đó không còn là nghiệm tối ưu hữu ích.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt contrastive SSL với negative-free SSL.
- Giải thích constant collapse, dimensional collapse và over-invariance.
- Mô tả cơ chế stop-gradient, predictor và EMA target network.
- Trình bày objective của SimSiam, BYOL, Barlow Twins, VICReg, DINO và SwAV.
- Hiểu vai trò của variance, covariance, cross-correlation, centering và balanced assignments.
- Xây dựng baseline VICReg hoặc SimSiam bằng PyTorch.
- Chẩn đoán collapse bằng feature variance, effective rank, similarity và downstream evaluation.
- Thiết kế augmentation và thực nghiệm để giữ lại thông tin có ích cho tác vụ.

## 2. Bối cảnh: hai views và mục tiêu bất biến

### 2.1. Tạo hai views từ một mẫu

Cho một mẫu dữ liệu \(x\), lấy hai phép biến đổi ngẫu nhiên:

\[
x^{(1)}=t_1(x),\qquad x^{(2)}=t_2(x),
\]

trong đó \(t_1,t_2\) được chọn từ một họ augmentation. Encoder \(f_\theta\) ánh xạ mỗi view thành biểu diễn:

\[
z^{(1)}=f_\theta(x^{(1)}),\qquad
z^{(2)}=f_\theta(x^{(2)}).
\]

Mục tiêu consistency khuyến khích hai biểu diễn của cùng mẫu có liên hệ gần nhau. Tùy phương pháp, mô hình có thể so sánh trực tiếp \(z\), projection \(g(z)\), prediction \(h(g(z))\), hoặc phân phối trên prototype assignments.

### 2.2. Invariance không đồng nghĩa giữ mọi thông tin

Augmentation xác định những biến đổi mà mô hình được khuyến khích bỏ qua. Nếu color jitter mạnh, mô hình có thể học bất biến với màu. Điều này có lợi cho nhận dạng đối tượng trong một số tác vụ, nhưng có hại nếu downstream task là phân loại loài hoa dựa vào màu cánh.

Vì vậy, objective có thể được tối ưu đúng nhưng representation vẫn không phù hợp mục tiêu. Cần chọn augmentation theo semantic invariance mà ứng dụng thực sự cần.

### 2.3. Encoder, projector và predictor

Một pipeline thường có ba thành phần:

- **Encoder** \(f_\theta\): tạo representation \(y=f_\theta(x)\), thường được giữ lại cho downstream tasks.
- **Projector** \(g_\theta\): ánh xạ representation sang không gian huấn luyện \(z=g_\theta(y)\).
- **Predictor** \(h_\theta\): dự đoán embedding hoặc target projection, thường xuất hiện trong SimSiam/BYOL.

Projector giúp objective tác động lên không gian phụ, để encoder giữ được thông tin hữu ích hơn. Predictor tạo bất đối xứng trong bài toán so khớp. Không nên mặc định embedding cuối cùng cho downstream task là output của predictor; thường dùng encoder representation.

### 2.4. Negative-free khác contrastive như thế nào?

| Đặc điểm | Contrastive SSL | Negative-free SSL |
| --- | --- | --- |
| Positive views | Có | Có trong nhiều phương pháp |
| Negative pairs tường minh | Có | Không cần |
| Cơ chế phân biệt | Repulsion từ negatives | Asymmetry, stop-gradient, variance/covariance hoặc assignment balancing |
| Rủi ro chính | False negatives, batch/memory lớn | Representation collapse, over-invariance |
| Ví dụ | SimCLR, MoCo | SimSiam, BYOL, Barlow Twins, VICReg, DINO, SwAV |

“Không dùng negative tường minh” không có nghĩa mô hình không học sự khác biệt giữa các mẫu. VICReg duy trì variance; Barlow Twins giảm redundancy; DINO điều chỉnh phân phối teacher; SwAV cân bằng assignments. Những cơ chế đó cung cấp tín hiệu ngăn mọi mẫu bị ánh xạ vào cùng một điểm.

## 3. Các dạng representation collapse

### 3.1. Constant collapse

Đây là dạng đơn giản nhất:

\[
f_\theta(x_i)=c
\quad\text{với mọi }i.
\]

Mọi mẫu có cùng representation \(c\). Consistency loss giữa hai views có thể bằng 0, nhưng embedding không còn phân biệt được dữ liệu.

### 3.2. Dimensional collapse

Representation có thể thay đổi giữa các mẫu nhưng chỉ nằm trong một không gian con có rank thấp. Ví dụ embedding có 1.024 chiều nhưng phần lớn variance tập trung vào vài directions. Mô hình không hoàn toàn constant, song nhiều dimensions không mang thông tin độc lập.

Dimensional collapse thường khó nhận ra nếu chỉ xem norm hoặc reconstruction của một vài mẫu. Cần phân tích covariance spectrum, singular values hoặc effective rank.

### 3.3. Partial collapse và prototype collapse

Một số chiều hoặc một số prototype có thể được dùng quá mức, trong khi phần còn lại gần như không được sử dụng. Với phương pháp dựa trên clustering, prototype collapse xảy ra khi hầu hết samples nhận cùng một assignment.

### 3.4. Over-invariance

Over-invariance không nhất thiết là constant collapse. Mô hình có thể phân biệt dữ liệu nói chung nhưng làm mất một thuộc tính cần cho downstream task. Ví dụ, hai âm thanh khác người nói bị xem là tương tự vì augmentation làm biến dạng đặc trưng speaker; hoặc hai chuỗi thời gian có biên độ khác nhau bị gom lại dù biên độ là tín hiệu quan trọng.

Đây là vấn đề lựa chọn invariance và thông tin được giữ lại, cần đánh giá theo tác vụ.

### 3.5. Collapse có thể cho loss thấp

Nếu loss chỉ yêu cầu \(z^{(1)}\) gần \(z^{(2)}\), nghiệm \(z^{(1)}=z^{(2)}=c\) đạt loss tối thiểu. Do đó, training loss thấp không chứng minh representation tốt. Phải theo dõi sự phân tán giữa các mẫu và chất lượng trên tác vụ downstream.

## 4. Vì sao consistency objective cần cơ chế chống collapse?

### 4.1. Loss bất biến đơn giản

Một objective tối giản:

\[
\mathcal L_{\mathrm{inv}}
=\mathbb E_x
\left[\|f_\theta(t_1(x))-f_\theta(t_2(x))\|_2^2\right].
\]

Nếu encoder trả cùng một vector cho mọi input, loss bằng 0. Objective này chưa có thành phần nào buộc representation phải giữ khác biệt giữa các mẫu.

### 4.2. Vai trò của bất đối xứng

Một số phương pháp tạo hai nhánh không hoàn toàn giống nhau:

- Một nhánh có predictor, nhánh kia không.
- Một nhánh nhận gradient, nhánh target dùng stop-gradient.
- Target network cập nhật chậm bằng EMA thay vì cập nhật trực tiếp bằng gradient.

Bất đối xứng làm thay đổi động lực tối ưu. Trong SimSiam, stop-gradient và predictor tạo cơ chế chống collapse thực nghiệm; trong BYOL, online network học dự đoán target network ổn định hơn.

Tuy vậy, bất đối xứng không phải chứng minh rằng mọi kiến trúc và mọi hyperparameters đều không thể collapse. Cần kiểm tra feature variance và downstream performance.

### 4.3. Vai trò của regularization thống kê

VICReg trực tiếp yêu cầu mỗi chiều có độ biến thiên tối thiểu và giảm tương quan chéo giữa các chiều. Barlow Twins yêu cầu cross-correlation giữa hai views gần ma trận đơn vị. Các ràng buộc này làm nghiệm constant representation có loss variance/redundancy không phù hợp.

### 4.4. Vai trò của phân phối teacher/assignment

DINO dùng teacher distribution được làm ổn định bằng centering và sharpening. SwAV dùng balanced assignments để tránh mọi mẫu rơi vào cùng một prototype. Cả hai kiểm soát phân phối đầu ra theo cách khác với negative-pair repulsion.

## 5. SimSiam: predictor và stop-gradient

### 5.1. Kiến trúc

SimSiam dùng hai views qua cùng encoder và projector. Một predictor được thêm sau projector ở nhánh online:

\[
z_1=g_\theta(f_\theta(x^{(1)})),\quad
z_2=g_\theta(f_\theta(x^{(2)})),
\]

\[
p_1=h_\theta(z_1),\quad p_2=h_\theta(z_2).
\]

Trong loss, target projection ở nhánh đối diện được stop-gradient:

\[
\boxed{
\mathcal L_{\mathrm{SimSiam}}
=-\frac12\left[
\operatorname{sim}(p_1,\operatorname{sg}(z_2))
+\operatorname{sim}(p_2,\operatorname{sg}(z_1))
\right].
}
\]

Ở đây \(\operatorname{sg}\) là stop-gradient và \(\operatorname{sim}\) thường là cosine similarity của vector đã chuẩn hóa.

### 5.2. Predictor có tác dụng gì?

Predictor làm cho online representation phải dự đoán target representation qua một phép biến đổi học được. Kết hợp với stop-gradient, hai nhánh có vai trò khác nhau trong mỗi hướng loss. Đây là một yếu tố quan trọng trong động lực tối ưu của SimSiam.

Nếu bỏ predictor hoặc bỏ stop-gradient, hành vi huấn luyện có thể thay đổi đáng kể. Không nên chỉ copy loss mà bỏ các chi tiết kiến trúc/gradient flow.

### 5.3. Điểm mạnh và giới hạn

Ưu điểm:

- Không cần memory bank hoặc negative samples.
- Kiến trúc tương đối đơn giản.
- Có thể huấn luyện với batch size vừa phải.

Giới hạn:

- Nhạy với predictor, optimizer, learning rate và normalization.
- Không có explicit variance constraint; cần theo dõi collapse trong các thiết lập mới.
- Augmentation và batch statistics có thể ảnh hưởng kết quả.

## 6. BYOL: online network và target network cập nhật bằng EMA

### 6.1. Hai mạng

BYOL có:

- **Online network:** encoder \(f_\theta\), projector \(g_\theta\), predictor \(h_\theta\).
- **Target network:** encoder \(f_\xi\), projector \(g_\xi\), không có predictor trong nhánh mục tiêu.

Online network dự đoán target projection của view còn lại. Target network không nhận gradient trực tiếp:

\[
z_\theta^{(1)}=g_\theta(f_\theta(x^{(1)})),
\quad
p_\theta^{(1)}=h_\theta(z_\theta^{(1)}),
\]

\[
z_\xi^{(2)}=g_\xi(f_\xi(x^{(2)})).
\]

Loss có thể viết dưới dạng negative cosine similarity đối xứng:

\[
\mathcal L_{\mathrm{BYOL}}
=\frac12D(p_\theta^{(1)},\operatorname{sg}(z_\xi^{(2)}))
+\frac12D(p_\theta^{(2)},\operatorname{sg}(z_\xi^{(1)})),
\]

với \(D\) là khoảng cách giữa vector chuẩn hóa, thường liên hệ với squared Euclidean distance.

### 6.2. Exponential Moving Average

Target parameters được cập nhật bằng EMA từ online parameters:

\[
\boxed{
\xi\leftarrow\tau\xi+(1-\tau)\theta,
}
\]

trong đó \(\tau\) gần 1. Target network thay đổi chậm, tạo mục tiêu tương đối ổn định cho online network. Trong huấn luyện, target parameters thường được cập nhật sau optimizer step và không nằm trong optimizer.

### 6.3. Vì sao target network không collapse ngay?

Target network chậm thay đổi, online network có predictor và chỉ nhận gradient từ loss dự đoán. Cấu trúc này tạo động lực khác với việc kéo hai output đối xứng trực tiếp về nhau. BYOL thực nghiệm cho thấy có thể học representation hữu ích mà không cần explicit negatives.

EMA không phải phép bảo đảm tuyệt đối. Nếu target và online cùng rơi vào nghiệm suy biến, hoặc augmentation/optimization không phù hợp, chất lượng vẫn có thể kém. Cần kiểm tra variance và downstream tasks.

### 6.4. Trade-off

- \(\tau\) quá thấp: target thay đổi nhanh, mục tiêu ít ổn định.
- \(\tau\) quá gần 1: target thay đổi chậm, có thể phản ứng chậm với online network.
- EMA schedule có thể tăng dần \(\tau\) trong quá trình train.
- Hai mạng làm tăng bộ nhớ và compute so với một encoder.

## 7. Barlow Twins: redundancy reduction

### 7.1. Cross-correlation giữa hai views

Cho hai batch embeddings sau projector, đã chuẩn hóa theo batch theo từng feature dimension:

\[
Z^{(1)},Z^{(2)}\in\mathbb R^{B\times D}.
\]

Cross-correlation matrix:

\[
\boxed{
C_{ij}=
\frac1B\sum_{b=1}^{B}
Z^{(1)}_{b,i}Z^{(2)}_{b,j}.
}
\]

Barlow Twins khuyến khích \(C\) gần ma trận đơn vị \(I\):

\[
\boxed{
\mathcal L_{\mathrm{BT}}
=\sum_i(1-C_{ii})^2
+\lambda\sum_{i\ne j}C_{ij}^2.
}
\]

### 7.2. Hai thành phần loss

- **Invariance term:** đường chéo \(C_{ii}\) gần 1, nghĩa là cùng feature dimension giữa hai views tương quan cao.
- **Redundancy reduction term:** phần tử ngoài đường chéo gần 0, giảm tương quan giữa các feature dimensions.

Khi mọi embedding constant, sau chuẩn hóa batch variance có thể bằng 0 hoặc không xác định ổn định; diagonal correlation không đạt mục tiêu 1. Điều này làm collapse không phải nghiệm tối ưu của objective đúng cách triển khai.

### 7.3. Ưu điểm và giới hạn

Barlow Twins không cần negatives và có objective rõ ràng dựa trên cross-correlation. Tuy nhiên, ma trận \(D\times D\) tốn bộ nhớ/compute khi embedding dimension lớn; loss phụ thuộc batch statistics và normalization. Hệ số \(\lambda\) điều chỉnh trade-off giữa invariance và redundancy reduction.

## 8. VICReg: invariance, variance và covariance

### 8.1. Ba thành phần

VICReg (Variance-Invariance-Covariance Regularization) kết hợp ba mục tiêu:

1. **Invariance:** hai views của cùng mẫu có representation gần nhau.
2. **Variance:** mỗi feature dimension duy trì độ lệch chuẩn tối thiểu trong batch.
3. **Covariance:** giảm tương quan giữa các dimensions khác nhau.

### 8.2. Invariance loss

Với \(Z^{(1)},Z^{(2)}\in\mathbb R^{B\times D}\):

\[
\boxed{
\mathcal L_{\mathrm{inv}}
=\frac1{BD}\|Z^{(1)}-Z^{(2)}\|_F^2.
}
\]

### 8.3. Variance loss

Độ lệch chuẩn của chiều \(j\):

\[
s_j(Z)=\sqrt{\operatorname{Var}(Z_{:,j})+\epsilon}.
\]

Variance penalty:

\[
\boxed{
\mathcal L_{\mathrm{var}}(Z)
=\frac1D\sum_{j=1}^{D}
\max(0,\gamma-s_j(Z)).
}
\]

Với \(\gamma>0\) là ngưỡng độ lệch chuẩn mục tiêu. Nếu một chiều gần constant, \(s_j\) nhỏ và bị phạt. Tính cho cả hai views:

\[
\mathcal L_{\mathrm{var,total}}
=\mathcal L_{\mathrm{var}}(Z^{(1)})
+\mathcal L_{\mathrm{var}}(Z^{(2)}).
\]

### 8.4. Covariance loss

Covariance matrix của batch:

\[
\operatorname{Cov}(Z)
=\frac1{B-1}(Z-\bar Z)^\top(Z-\bar Z).
\]

Covariance penalty loại đường chéo và phạt các phần tử ngoài đường chéo:

\[
\boxed{
\mathcal L_{\mathrm{cov}}(Z)
=\frac1D\sum_{i\ne j}
\operatorname{Cov}(Z)_{ij}^2.
}
\]

Tổng covariance loss cho hai views là tổng hai penalty.

### 8.5. Objective VICReg

\[
\boxed{
\mathcal L_{\mathrm{VICReg}}
=\lambda\mathcal L_{\mathrm{inv}}
+\mu\mathcal L_{\mathrm{var,total}}
+\nu\mathcal L_{\mathrm{cov,total}}.
}
\]

Ba hệ số điều chỉnh độ quan trọng từng thành phần. Invariance giữ consistency; variance ngăn mỗi chiều trở thành constant; covariance giảm redundancy tuyến tính giữa các chiều.

### 8.6. Variance không đủ một mình

Variance constraint đảm bảo mỗi chiều có biến thiên, nhưng không bảo đảm representation có semantic meaning. Mô hình có thể tạo nhiễu hoặc mã hóa shortcut để đạt variance. Invariance và covariance cùng downstream evaluation giúp đánh giá representation đầy đủ hơn.

### 8.7. Covariance không đồng nghĩa độc lập thống kê

Covariance penalty giảm tương quan tuyến tính bậc hai giữa các chiều. Covariance bằng 0 không chứng minh các chiều độc lập thống kê; chúng vẫn có thể phụ thuộc phi tuyến. Đây là regularization thực dụng, không phải bảo đảm disentanglement hoàn toàn.

## 9. DINO: teacher-student với centering và sharpening

### 9.1. Student và teacher

DINO học bằng cách làm cho student dự đoán phân phối đầu ra của teacher trên các views khác nhau. Teacher thường cập nhật bằng EMA; cả hai mạng tạo logits qua projection head.

Phân phối teacher:

\[
p_t=\operatorname{softmax}
\left(\frac{g_{\xi}(x_t)-c}{T_t}\right),
\]

phân phối student:

\[
p_s=\operatorname{softmax}
\left(\frac{g_{\theta}(x_s)}{T_s}\right).
\]

Loss là cross-entropy giữa teacher distribution và student distribution, với teacher stop-gradient:

\[
\boxed{
\mathcal L_{\mathrm{DINO}}
=-\sum_k p_t^{(k)}\log p_s^{(k)}.
}
\]

Các global/local crops có thể được ghép theo quy tắc view matching của phương pháp.

### 9.2. Centering

Teacher logits được trừ một center vector \(c\), thường cập nhật bằng moving average của batch mean:

\[
c\leftarrow m c+(1-m)\frac1B\sum_{b=1}^{B}g_\xi(x_b).
\]

Centering giúp tránh teacher luôn ưu tiên cùng một output dimension trên mọi mẫu.

### 9.3. Sharpening bằng temperature

Temperature teacher \(T_t\) nhỏ làm phân phối teacher sắc hơn, tập trung xác suất vào ít dimensions hơn. Student temperature \(T_s\) có thể khác teacher temperature. Cần warm-up teacher temperature trong giai đoạn đầu để tránh target quá sắc khi representation chưa ổn định.

Centering và sharpening có vai trò bổ sung: centering hạn chế bias output dimension, sharpening tránh phân phối teacher quá phẳng. Cấu hình không phù hợp có thể gây collapse hoặc huấn luyện bất ổn.

### 9.4. Lưu ý

DINO không dùng negative pairs tường minh, nhưng vẫn dựa vào teacher-student asymmetry và điều chỉnh phân phối đầu ra. Các phiên bản DINO có thể khác nhau về multi-crop, projection head, teacher schedule và patch-level objectives; cần mô tả đúng biến thể sử dụng.

## 10. SwAV: swapped assignments và cân bằng prototype

### 10.1. Prototype assignments

SwAV tạo một tập prototype vectors \(c_1,\ldots,c_K\). Embedding \(z\) được so sánh với prototypes để tạo scores/assignments. Thay vì kéo trực tiếp embedding của hai views lại gần, mô hình dự đoán assignment của view này từ embedding của view kia.

### 10.2. Swapped prediction

Giả sử \(q^{(1)}\) là assignment của view 1 và \(p^{(2)}\) là predicted distribution của view 2 trên prototypes. Loss cross-view có dạng:

\[
\mathcal L_{\mathrm{swap}}
=-\sum_k q_k^{(1)}\log p_k^{(2)}
-\sum_k q_k^{(2)}\log p_k^{(1)}.
\]

### 10.3. Balanced assignments

Nếu tất cả samples nhận cùng prototype, assignment collapse xảy ra. SwAV dùng optimal transport/Sinkhorn-Knopp để tạo assignments gần cân bằng giữa prototypes trong batch, theo các ràng buộc của thuật toán.

Balanced assignments ngăn một prototype chiếm toàn bộ batch, nhưng kết quả phụ thuộc batch size, số prototypes và Sinkhorn iterations. Prototype usage cân bằng không tự động đảm bảo representation semantic tốt.

## 11. So sánh các cơ chế chống collapse

| Phương pháp | Tín hiệu học | Cơ chế chống collapse chính | Điểm cần theo dõi |
| --- | --- | --- | --- |
| SimSiam | Predictor dự đoán projection của view kia | Stop-gradient + predictor asymmetry | Predictor, normalization, batch statistics |
| BYOL | Online dự đoán target EMA | Stop-gradient + slowly moving target + predictor | EMA momentum, target stability |
| Barlow Twins | Cross-correlation giữa views gần identity | Diagonal invariance + off-diagonal redundancy reduction | Batch size, feature normalization, \(\lambda\) |
| VICReg | Invariance giữa views | Variance floor + covariance penalty | \(\gamma,\lambda,\mu,\nu\), covariance scale |
| DINO | Student khớp teacher distribution | EMA teacher + centering + sharpening | Teacher/student temperatures, center update |
| SwAV | Dự đoán swapped prototype assignments | Balanced assignments qua optimal transport | Prototype usage, batch size, Sinkhorn |

Không nên kết luận một phương pháp tốt hơn chỉ dựa trên training loss vì mỗi phương pháp có objective và scale khác nhau. Cần so sánh downstream performance, độ ổn định, compute và bộ nhớ trên cùng protocol.

## 12. Augmentation và semantic consistency

### 12.1. Ảnh

Các biến đổi thường gặp:

- Random resized crop.
- Horizontal flip khi nhãn không phụ thuộc hướng trái/phải.
- Color jitter, grayscale, blur.
- Solarization hoặc multi-crop trong một số phương pháp.

Không dùng vertical flip hoặc crop quá mạnh nếu làm thay đổi semantic label, ví dụ chữ viết, biển báo hoặc ảnh y khoa có định hướng.

### 12.2. Âm thanh

Có thể dùng random crop, gain, background noise, time masking, frequency masking hoặc thay đổi room response. Cần tránh biến đổi làm đổi speaker identity, pitch hoặc loại sự kiện nếu đó là thuộc tính cần học.

### 12.3. Văn bản

Có thể dùng dropout embedding, span masking, token deletion hoặc paraphrase được kiểm soát. Thay từ đồng nghĩa không phải lúc nào cũng bảo toàn nghĩa; xóa phủ định hoặc thực thể có thể làm đổi nhãn.

### 12.4. Chuỗi thời gian

Các biến đổi có thể gồm jitter, scaling, cropping, time warping, permutation theo đoạn hoặc masking. Cần xem xét causal order, tần số, biên độ và phase; permutation tùy tiện có thể phá cấu trúc thời gian.

### 12.5. Đồ thị

Có thể tạo views bằng edge dropout, node feature masking, subgraph sampling hoặc relation dropout. Cần giữ các quan hệ cốt lõi; xóa cạnh quá mạnh có thể biến hai views thành hai graph khác ngữ nghĩa.

### 12.6. Kiểm tra mức độ biến đổi

Một protocol thực tế:

1. Lấy mẫu dữ liệu và tạo hai views.
2. Kiểm tra trực quan/nghe hoặc kiểm tra thống kê.
3. Xác nhận hai views vẫn cùng semantic unit theo mục tiêu.
4. Đo độ mạnh augmentation và tỷ lệ mẫu bị biến đổi quá mức.
5. So sánh downstream performance khi tăng/giảm strength.

## 13. Huấn luyện và các quyết định triển khai

### 13.1. Batch size

Negative-free methods không cần batch để tạo negatives, nhưng batch vẫn quan trọng:

- VICReg/Barlow Twins cần thống kê batch để tính variance/covariance.
- DINO/SwAV cần batch đủ đa dạng để center hoặc balanced assignments ổn định.
- Batch nhỏ làm covariance estimate nhiễu và số mẫu cho mỗi prototype thấp.

Có thể dùng distributed training hoặc gradient accumulation, nhưng gradient accumulation không tự động tương đương batch lớn cho batch statistics nếu thống kê được tính riêng trên từng micro-batch.

### 13.2. Normalization

BatchNorm có thể ảnh hưởng representation và tạo phụ thuộc giữa samples trong batch. Với multi-GPU, cần cân nhắc SyncBatchNorm hoặc chiến lược phù hợp. LayerNorm/GroupNorm có thể thay thế trong một số kiến trúc, nhưng thay normalization có thể thay đổi động lực của phương pháp gốc.

### 13.3. Projector dimension

Projector dimension ảnh hưởng covariance matrix, cross-correlation, memory và khả năng biểu diễn. Dimension lớn tăng chi phí \(O(D^2)\) cho covariance/correlation. Không nên tăng dimension chỉ vì muốn representation “mạnh hơn”; cần đo effective rank và downstream utility.

### 13.4. Optimizer và schedule

Các thiết lập thường cần tune:

- Learning rate và weight decay.
- Warm-up và cosine decay.
- EMA momentum schedule với BYOL/DINO.
- Temperature schedule với DINO.
- VICReg coefficients và target standard deviation.
- Number of prototypes và Sinkhorn iterations với SwAV.

Ghi rõ optimizer, batch size toàn cục, số epochs, augmentation, projector/predictor và schedule để thí nghiệm có thể tái lập.

### 13.5. Mixed precision và số học

Mixed precision giúp giảm memory nhưng covariance, variance, softmax với temperature nhỏ và log-sum-exp có thể nhạy số học. Có thể tính thống kê nhạy trong float32, clamp variance trước sqrt và theo dõi NaN/Inf. Không nên giảm precision toàn bộ phép tính mà không kiểm tra.

## 14. Thực hành VICReg bằng PyTorch

### 14.1. Encoder và projector tối giản

Ví dụ dưới đây dùng ảnh RGB nhỏ. Với dữ liệu thực, có thể thay encoder bằng ResNet hoặc backbone phù hợp. Projector tạo embedding cho objective; representation của encoder vẫn có thể được dùng cho downstream tasks.

```python
import torch
import torch.nn as nn


class SmallEncoder(nn.Module):
    def __init__(self, output_dim=256):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(3, 64, kernel_size=3, stride=2, padding=1),
            nn.GroupNorm(8, 64),
            nn.GELU(),
            nn.Conv2d(64, 128, kernel_size=3, stride=2, padding=1),
            nn.GroupNorm(8, 128),
            nn.GELU(),
            nn.Conv2d(128, 256, kernel_size=3, stride=2, padding=1),
            nn.GroupNorm(8, 256),
            nn.GELU(),
            nn.AdaptiveAvgPool2d(1),
            nn.Flatten(),
            nn.Linear(256, output_dim),
        )

    def forward(self, x):
        return self.net(x)


class VICRegModel(nn.Module):
    def __init__(self, representation_dim=256, projection_dim=512):
        super().__init__()
        self.encoder = SmallEncoder(representation_dim)
        self.projector = nn.Sequential(
            nn.Linear(representation_dim, 512),
            nn.BatchNorm1d(512),
            nn.ReLU(inplace=True),
            nn.Linear(512, projection_dim),
        )

    def forward(self, x):
        representation = self.encoder(x)
        projection = self.projector(representation)
        return representation, projection


model = VICRegModel(representation_dim=256, projection_dim=512)
x = torch.randn(16, 3, 64, 64)
representation, projection = model(x)
print(representation.shape, projection.shape)
```

Ví dụ dùng BatchNorm1d trong projector nên batch train phải đủ lớn và tránh batch cuối chỉ có một mẫu. Trong triển khai phân tán, kiểm tra thống kê batch giữa các thiết bị; có thể dùng SyncBatchNorm nếu phù hợp.

### 14.2. VICReg loss

```python
import torch
import torch.nn.functional as F


def off_diagonal(matrix):
    n, m = matrix.shape
    if n != m:
        raise ValueError("Covariance matrix phải vuông")
    return matrix.flatten()[:-1].view(n - 1, n + 1)[:, 1:].flatten()


def variance_loss(z, gamma=1.0, eps=1e-4):
    if z.shape[0] < 2:
        raise ValueError("Variance loss cần batch size >= 2")
    std = torch.sqrt(z.var(dim=0, unbiased=False) + eps)
    return F.relu(gamma - std).mean()


def covariance_loss(z):
    batch_size, dim = z.shape
    if batch_size < 2:
        raise ValueError("Covariance loss cần batch size >= 2")
    centered = z - z.mean(dim=0)
    cov = centered.T @ centered / (batch_size - 1)
    return off_diagonal(cov).pow(2).sum() / dim


def vicreg_loss(
    z1,
    z2,
    sim_coeff=25.0,
    std_coeff=25.0,
    cov_coeff=1.0,
    gamma=1.0,
):
    if z1.shape != z2.shape:
        raise ValueError("Hai views phải có cùng shape")

    invariance = F.mse_loss(z1, z2)
    variance = variance_loss(z1, gamma) + variance_loss(z2, gamma)
    covariance = covariance_loss(z1) + covariance_loss(z2)

    total = (
        sim_coeff * invariance
        + std_coeff * variance
        + cov_coeff * covariance
    )
    return total, {
        "invariance": invariance.detach(),
        "variance": variance.detach(),
        "covariance": covariance.detach(),
    }


z1 = torch.randn(32, 512)
z2 = torch.randn(32, 512)
loss, parts = vicreg_loss(z1, z2)
print(loss.item(), {k: v.item() for k, v in parts.items()})
```

Các hệ số trên là điểm khởi đầu minh họa, không phải cấu hình tối ưu chung. VICReg thường dùng projector dimension và loss weights được tune theo backbone, batch size và dữ liệu. Không L2-normalize embeddings trước variance term nếu muốn variance penalty kiểm soát độ phân tán theo đúng cách này.

### 14.3. Một bước huấn luyện

```python
import torch


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = VICRegModel(
    representation_dim=256,
    projection_dim=512,
).to(device)
optimizer = torch.optim.AdamW(
    model.parameters(), lr=1e-3, weight_decay=1e-6
)

for view1, view2 in train_loader:
    view1 = view1.to(device, non_blocking=True)
    view2 = view2.to(device, non_blocking=True)

    _, z1 = model(view1)
    _, z2 = model(view2)
    loss, loss_parts = vicreg_loss(z1, z2)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
    optimizer.step()

    # Log loss và từng thành phần riêng.
```

train_loader ở đây cần trả về hai views đã augmentation của cùng mẫu. Cần thêm validation diagnostics và downstream evaluation; không chọn checkpoint chỉ bằng total VICReg loss.

## 15. Thực hành SimSiam và EMA update

### 15.1. Negative cosine loss

```python
import torch
import torch.nn.functional as F


def negative_cosine_similarity(prediction, target):
    prediction = F.normalize(prediction, dim=-1)
    target = F.normalize(target.detach(), dim=-1)
    return -(prediction * target).sum(dim=-1).mean()


def simsiam_loss(p1, z1, p2, z2):
    return 0.5 * (
        negative_cosine_similarity(p1, z2)
        + negative_cosine_similarity(p2, z1)
    )
```

Trong SimSiam, target phải stop-gradient. Nếu bỏ detach, gradient flow thay đổi so với objective gốc. Predictor là thành phần của online branch và cần được tối ưu cùng encoder/projector.

### 15.2. EMA target update cho BYOL

```python
@torch.no_grad()
def update_ema_target(online_model, target_model, momentum=0.996):
    for online_param, target_param in zip(
        online_model.parameters(), target_model.parameters()
    ):
        target_param.mul_(momentum).add_(
            online_param, alpha=1.0 - momentum
        )
```

Đây là minh họa cập nhật parameters. Một triển khai đầy đủ cần đồng bộ cả buffers như running statistics nếu model dùng BatchNorm, và bảo đảm target parameters không được optimizer cập nhật. Cần xác định rõ thứ tự optimizer step và EMA update.

## 16. Chẩn đoán representation collapse

### 16.1. Feature standard deviation

Tính standard deviation trên batch hoặc tập validation:

\[
s_j=\sqrt{\operatorname{Var}(Z_{:,j})+\epsilon}.
\]

Nếu gần như mọi \(s_j\) đều rất nhỏ, có dấu hiệu constant collapse. Nếu chỉ vài chiều có variance đáng kể, có thể là dimensional/partial collapse.

### 16.2. Covariance spectrum và effective rank

Tính eigenvalues \(\lambda_i\) của covariance matrix, chuẩn hóa thành:

\[
p_i=\frac{\lambda_i}{\sum_j\lambda_j}.
\]

Effective rank:

\[
\boxed{
r_{\mathrm{eff}}=
\exp\left(-\sum_i p_i\log(p_i+\epsilon)\right).
}
\]

Nếu effective rank thấp so với embedding dimension, variance tập trung vào ít directions. Đây là chỉ báo, không phải ngưỡng chất lượng phổ quát; dữ liệu vốn có thể nằm trên manifold chiều thấp.

### 16.3. Pairwise similarity

Tính cosine similarity giữa embeddings của các mẫu khác nhau. Nếu gần như mọi cặp đều có cosine gần 1, representation có thể collapse hoặc quá tập trung. Nhưng nếu dữ liệu thật có nhiều mẫu cùng lớp/giống nhau, cần so sánh với nhãn hoặc metadata khi có.

### 16.4. Nearest-neighbor diversity

Lấy nearest neighbors của nhiều query:

- Nếu tất cả query trả về cùng vài items, có thể có collapse hoặc embedding bị lệch.
- Nếu neighbors có ngữ nghĩa liên quan, representation có thể hữu ích.
- Nếu retrieval chỉ gom theo background, thiết bị hoặc nguồn dữ liệu, mô hình có thể học shortcut.

### 16.5. Downstream evaluation

Các phép đánh giá thường dùng:

- Linear probe: đóng băng encoder và huấn luyện classifier tuyến tính.
- k-NN evaluation: phân loại dựa trên neighbors trong embedding space.
- Fine-tuning: đánh giá khả năng thích nghi với nhãn.
- Retrieval: Recall@K, mAP hoặc nDCG.
- Transfer: đánh giá trên domain/dataset khác.

Linear probe đo khả năng tách lớp tuyến tính; fine-tuning đo khả năng thích nghi; retrieval đo cấu trúc lân cận. Không metric nào thay thế hoàn toàn các metric còn lại.

### 16.6. Code chẩn đoán cơ bản

```python
import torch
import torch.nn.functional as F


@torch.no_grad()
def representation_diagnostics(embeddings, eps=1e-8):
    # embeddings: [N, D], lấy từ một tập validation cố định.
    z = embeddings.float()
    if z.ndim != 2 or z.shape[0] < 2:
        raise ValueError("embeddings cần shape [N, D] với N >= 2")
    z_centered = z - z.mean(dim=0, keepdim=True)
    feature_std = z.std(dim=0, unbiased=False)

    covariance = (
        z_centered.T @ z_centered
        / max(z.shape[0] - 1, 1)
    )
    eigenvalues = torch.linalg.eigvalsh(covariance).clamp_min(0)
    total_variance = eigenvalues.sum()
    probabilities = eigenvalues / total_variance.clamp_min(eps)
    entropy = -(
        probabilities * torch.log(probabilities.clamp_min(eps))
    ).sum()
    effective_rank = torch.where(
        total_variance > eps,
        torch.exp(entropy),
        torch.zeros_like(entropy),
    )

    normalized = F.normalize(z, dim=-1)
    similarity = normalized @ normalized.T
    n = similarity.shape[0]
    off_diag = similarity[~torch.eye(n, dtype=torch.bool, device=z.device)]

    return {
        "mean_feature_std": feature_std.mean().item(),
        "min_feature_std": feature_std.min().item(),
        "max_feature_std": feature_std.max().item(),
        "effective_rank": effective_rank.item(),
        "mean_offdiag_cosine": off_diag.mean().item(),
    }
```

Không chạy chẩn đoán trên một batch train duy nhất rồi kết luận. Dùng tập validation đại diện, cùng preprocessing và model checkpoint; khi \(N\) nhỏ hơn \(D\), covariance rank tối đa \(N-1\), nên effective rank bị giới hạn bởi số samples.

## 17. Thiết kế thực nghiệm và lựa chọn phương pháp

### 17.1. Baseline

Một thực nghiệm nên có ít nhất:

1. Random initialization / feature-only baseline nếu phù hợp.
2. Contrastive baseline có negatives (nếu compute cho phép).
3. Một negative-free baseline như SimSiam hoặc VICReg.
4. Một phương pháp teacher-based như BYOL hoặc DINO nếu phù hợp.

So sánh cùng backbone, dữ liệu, augmentation budget, training epochs và downstream protocol khi có thể.

### 17.2. Ablation

| Thay đổi | Câu hỏi |
| --- | --- |
| Bỏ predictor trong SimSiam | Predictor góp phần gì vào stability? |
| Bỏ stop-gradient | Gradient flow thay đổi ra sao? |
| Thay EMA momentum | Target stability ảnh hưởng thế nào? |
| Bỏ variance term VICReg | Representation có giảm diversity? |
| Bỏ covariance term | Redundancy giữa dimensions tăng không? |
| Thay augmentation strength | Invariance có làm mất thông tin? |
| Thay batch size | Batch statistics/assignment có ổn định? |
| Thay projector dimension | Chất lượng và effective rank đổi ra sao? |

### 17.3. Báo cáo kết quả

| Method | Linear probe ↑ | k-NN ↑ | Retrieval mAP ↑ | Effective rank ↑ | GPU hours ↓ |
| --- | ---: | ---: | ---: | ---: | ---: |
| SimSiam | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| BYOL | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Barlow Twins | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| VICReg | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |

Đây là bảng mẫu, không phải kết quả benchmark. Cần báo mean và độ lệch chuẩn qua nhiều seeds nếu kết quả nhạy initialization.

### 17.4. Chọn phương pháp theo ràng buộc

- Nếu muốn baseline đơn giản, SimSiam là lựa chọn dễ bắt đầu.
- Nếu chấp nhận hai mạng và EMA target, BYOL là hướng teacher-student.
- Nếu muốn ràng buộc variance/covariance trực tiếp, VICReg minh bạch và dễ chẩn đoán.
- Nếu muốn redundancy reduction qua cross-correlation, Barlow Twins là lựa chọn phù hợp.
- Với vision Transformer và multi-crop teacher-student, DINO là một họ phương pháp đáng khảo sát.
- Nếu muốn học prototype assignments và clustering, SwAV là lựa chọn phù hợp.

Đây là gợi ý thiết kế thực nghiệm, không phải thứ hạng phổ quát. Compute, modality, augmentation và downstream task có thể làm kết quả thay đổi.

## 18. Những lỗi thường gặp

### 18.1. Chỉ dùng positive consistency

Nếu chỉ minimize khoảng cách giữa hai views, constant collapse là nghiệm tầm thường. Cần chọn phương pháp có anti-collapse mechanism và theo dõi representation statistics.

### 18.2. Augmentation phá hủy nhãn ngầm

Hai views có thể không còn cùng semantic content sau crop/masking quá mạnh. Khi đó mô hình bị yêu cầu bất biến với một khác biệt mà downstream task cần phân biệt.

### 18.3. Đánh giá bằng loss giữa hai views

Loss consistency giảm không chứng minh representation có ích. Cần linear probe/k-NN/retrieval và collapse diagnostics.

### 18.4. Batch quá nhỏ cho thống kê

VICReg/Barlow Twins cần ước lượng variance/covariance. Batch nhỏ làm estimate nhiễu; BatchNorm1d cũng có thể lỗi với batch chỉ một mẫu. Cần thiết kế batch sampler và xử lý batch cuối.

### 18.5. So sánh loss giữa các phương pháp

SimSiam cosine loss, VICReg weighted terms và DINO cross-entropy có scale khác nhau. Không dùng trị số loss thô để xếp hạng phương pháp.

### 18.6. Bỏ qua encoder output và dùng nhầm projector

Projector được tối ưu cho pretext objective. Downstream tasks thường dùng encoder representation; nên thử cả encoder output và projector output nếu có lý do, nhưng phải ghi rõ.

### 18.7. Prototype usage cân bằng nhưng semantic kém

SwAV assignments phân bố đều không đảm bảo prototypes biểu diễn các khái niệm có ý nghĩa. Cần kiểm tra nearest examples, downstream utility và độ ổn định theo seeds.

## 19. Bài tập tự kiểm tra

Các con số dưới đây là tình huống luyện tập, không phải benchmark.

### Bài 1 — Nghiệm collapse

Một objective chỉ minimize \(\|f(t_1(x))-f(t_2(x))\|^2\). Giải thích vì sao ánh xạ mọi input thành cùng vector có thể đạt loss bằng 0. Nêu một nhóm cơ chế để tránh nghiệm này.

### Bài 2 — SimSiam

SimSiam dùng predictor và stop-gradient ở target branch. Nếu bỏ stop-gradient, gradient flow thay đổi thế nào? Vì sao không thể xem đó là cùng một thuật toán?

### Bài 3 — BYOL EMA

Online parameter có giá trị 2, target parameter hiện tại là 5 và momentum \(\tau=0{,}9\). Tính target parameter sau EMA update:

\[
\xi\leftarrow\tau\xi+(1-\tau)\theta.
\]

### Bài 4 — VICReg variance

Một chiều embedding có standard deviation 0,4 và ngưỡng \(\gamma=1\). Tính variance penalty của chiều này theo \(\max(0,\gamma-s)\). Nếu standard deviation là 1,2 thì penalty là bao nhiêu?

### Bài 5 — Barlow Twins

Cross-correlation matrix của hai views gần identity có ý nghĩa gì với đường chéo và phần tử ngoài đường chéo? Thành phần nào giảm redundancy?

### Bài 6 — DINO

Giải thích vai trò khác nhau của centering và sharpening trong teacher distribution. Nếu teacher temperature quá thấp ngay từ đầu, rủi ro nào có thể xuất hiện?

### Bài 7 — Dimensional collapse

Embedding có 512 chiều nhưng covariance spectrum cho thấy chỉ 6 eigenvalues chiếm gần hết tổng variance. Đây có thể là dấu hiệu gì? Nêu hai phép đánh giá bổ sung.

### Bài 8 — Thiết kế thí nghiệm

Bạn muốn pretrain encoder âm thanh không có nhãn bằng VICReg. Đề xuất cách tạo hai views, anti-collapse diagnostics, downstream evaluation và một ablation quan trọng.

### Đáp án và hướng tự đối chiếu

**Bài 1.** Nếu mọi input ánh xạ về cùng vector \(c\), hai views đều cho \(c\), nên khoảng cách bằng 0. Có thể dùng stop-gradient + predictor, EMA target, variance/covariance regularization, cross-correlation identity hoặc balanced assignments.

**Bài 2.** Khi bỏ stop-gradient, gradient từ cả hai nhánh cùng cập nhật target representation; cơ chế bất đối xứng trong SimSiam biến mất. Gradient flow và điểm cân bằng tối ưu thay đổi, nên đó không còn là cùng cấu hình thuật toán.

**Bài 3.**

\[
\xi_{\mathrm{new}}=0{,}9(5)+0{,}1(2)
=4{,}5+0{,}2=\boxed{4{,}7}.
\]

**Bài 4.** Với \(s=0{,}4\):

\[
\max(0,1-0{,}4)=\boxed{0{,}6}.
\]

Với \(s=1{,}2\):

\[
\max(0,1-1{,}2)=\boxed{0}.
\]

**Bài 5.** Đường chéo gần 1 biểu thị cùng chiều feature giữa hai views tương quan cao; phần tử ngoài đường chéo gần 0 biểu thị các dimensions ít tương quan tuyến tính. Off-diagonal penalty giảm redundancy.

**Bài 6.** Centering điều chỉnh bias của teacher logits để tránh một output dimension thống trị trên toàn batch; sharpening làm phân phối teacher tập trung hơn thay vì quá phẳng. Temperature quá thấp sớm có thể tạo target quá sắc/nhiễu khi teacher chưa ổn định, làm training khó hội tụ hoặc collapse.

**Bài 7.** Có thể là dimensional collapse hoặc biểu diễn nằm trên subspace thấp chiều. Kiểm tra feature standard deviations/active dimensions và linear probe/k-NN hoặc retrieval; đồng thời xem nearest-neighbor diversity để loại trừ cấu trúc dữ liệu vốn có.

**Bài 8.** Tạo hai crops/segments độc lập từ cùng recording với gain/noise/time-frequency masking ở mức bảo toàn sự kiện hoặc thuộc tính mục tiêu. Huấn luyện VICReg, theo dõi invariance/variance/covariance loss, per-dimension std và effective rank trên validation. Đánh giá linear probe hoặc retrieval trên split theo recording/source để tránh leakage. Ablation một augmentation (ví dụ bỏ time masking hoặc thay noise strength) để đo ảnh hưởng lên invariance và downstream quality.

## 20. Checklist trước khi dùng negative-free SSL

### Views và dữ liệu

- [ ] Hai views thuộc cùng semantic unit theo mục tiêu.
- [ ] Augmentations bảo toàn thuộc tính cần giữ cho downstream task.
- [ ] Split dữ liệu tránh near-duplicate/source leakage.
- [ ] Preprocessing và sampling policy được version hóa.

### Kiến trúc và objective

- [ ] Xác định rõ encoder, projector và predictor.
- [ ] Ghi rõ nhánh nào stop-gradient.
- [ ] Với BYOL/DINO, target network không nhận optimizer gradients.
- [ ] EMA momentum/temperature/centering schedule được ghi lại.
- [ ] Với VICReg/Barlow Twins, variance/covariance hoặc correlation được tính đúng batch.
- [ ] Với SwAV, theo dõi balanced assignment và prototype usage.

### Chẩn đoán collapse

- [ ] Theo dõi feature standard deviation theo chiều.
- [ ] Kiểm tra covariance spectrum/effective rank.
- [ ] Kiểm tra pairwise cosine và nearest-neighbor diversity.
- [ ] Thử linear probe, k-NN hoặc retrieval.
- [ ] Phân biệt constant collapse, dimensional collapse và over-invariance.

### Thực nghiệm

- [ ] Có baseline và ablation có kiểm soát.
- [ ] So sánh cùng backbone, data, training budget và downstream split.
- [ ] Báo kết quả qua nhiều seeds khi phù hợp.
- [ ] Không xếp hạng phương pháp bằng raw training loss khác objective.
- [ ] Ghi compute, memory, batch size và preprocessing.

**Ghi nhớ:** Negative-free SSL học consistency giữa các views mà không cần negative pairs tường minh. SimSiam dùng predictor và stop-gradient; BYOL dùng target network EMA; Barlow Twins giảm redundancy qua cross-correlation; VICReg kết hợp invariance, variance và covariance; DINO điều chỉnh teacher distribution bằng centering/sharpening; SwAV cân bằng prototype assignments. Những cơ chế này ngăn nghiệm constant representation theo các cách khác nhau, nhưng không tự bảo đảm embedding giữ đúng thông tin cho downstream task. Cần chẩn đoán variance và effective rank, kiểm tra semantic invariance của augmentation, rồi đánh giá bằng linear probe, k-NN, retrieval hoặc transfer trên protocol không leakage.
