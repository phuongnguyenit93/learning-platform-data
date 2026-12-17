# So sánh biểu diễn autoencoder với PCA và biểu diễn có giám sát

Một mô hình học biểu diễn biến dữ liệu đầu vào thành vector đặc trưng gọn hơn hoặc hữu ích hơn cho các bước xử lý tiếp theo. Có nhiều cách học biểu diễn, nhưng ba hướng thường gặp có mục tiêu rất khác nhau:

- **Principal Component Analysis (PCA):** tìm các hướng tuyến tính giữ lại nhiều phương sai nhất của dữ liệu.
- **Autoencoder (AE):** học encoder và decoder để tái tạo đầu vào từ một latent representation.
- **Học biểu diễn có giám sát:** tối ưu biểu diễn để dự đoán nhãn hoặc phân biệt các mẫu theo mục tiêu đã gán.

Không có phương pháp nào luôn tạo ra embedding tốt nhất. PCA có ưu điểm đơn giản, ổn định và dễ diễn giải về phương sai; autoencoder có thể học cấu trúc phi tuyến và mục tiêu tái tạo; mô hình có giám sát tập trung vào thông tin liên quan đến nhãn. Một biểu diễn tái tạo đầu vào rất tốt vẫn có thể không hữu ích cho phân loại, và một biểu diễn phân loại tốt có thể cố ý loại bỏ nhiều biến thiên trong dữ liệu.

Bài thuộc chương **Autoencoder** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Giải thích mục tiêu tối ưu của PCA, autoencoder và supervised representation learning.
- Nêu điều kiện mà linear autoencoder với MSE có thể học cùng principal subspace của PCA.
- Phân biệt latent code tối ưu cho reconstruction với embedding tối ưu cho prediction.
- Nhận diện những loại thông tin mỗi phương pháp có xu hướng giữ hoặc loại bỏ.
- Chọn phương pháp theo mục tiêu nén, khử nhiễu, phát hiện bất thường, phân loại hoặc retrieval.
- Thiết kế thí nghiệm so sánh công bằng với cùng split, preprocessing và latent dimension.
- Đánh giá representation bằng reconstruction, linear probe, kNN, clustering và downstream metrics.
- Nhận biết rủi ro leakage, overfitting và diễn giải quá mức kết quả.

## 1. Representation learning là gì?

Cho đầu vào \(x\in\mathbb{R}^{D}\), một encoder tạo biểu diễn:

$$
z=f_\theta(x),\qquad z\in\mathbb{R}^{d}.
$$

Thông thường d nhỏ hơn D, nhưng không bắt buộc. Biểu diễn z có thể được dùng để:

- Nén và lưu trữ dữ liệu.
- Tìm kiếm các mẫu tương tự.
- Phân cụm hoặc trực quan hóa.
- Phát hiện bất thường.
- Làm đầu vào cho classifier/regressor.
- Chuyển giao sang một tác vụ mới.

Một biểu diễn tốt phải được đánh giá theo mục đích sử dụng. Nếu cần khôi phục dữ liệu, khả năng tái tạo là quan trọng. Nếu cần phân loại, khoảng cách giữa các lớp và khả năng tổng quát hóa mới là trọng tâm. Nếu cần tìm kiếm ngữ nghĩa, các mẫu tương tự về ý nghĩa nên nằm gần nhau trong không gian embedding.

### 1.1. Hai câu hỏi khác nhau

**Biểu diễn giữ lại thông tin nào?** Đây là câu hỏi về thông tin được bảo toàn khi biến đổi x thành z.

**Thông tin đó có hữu ích cho tác vụ nào?** Đây là câu hỏi về quan hệ giữa z và mục tiêu cuối cùng y.

Một phép biến đổi có thể giữ nhiều chi tiết pixel, biên độ hoặc nhiễu mà classifier không cần. Ngược lại, classifier có thể loại bỏ biến thiên nền, ánh sáng hoặc phong cách nếu những biến thiên đó không giúp dự đoán nhãn.

## 2. Ba mục tiêu học biểu diễn

### 2.1. PCA: giữ phương sai tuyến tính

PCA tìm một phép chiếu tuyến tính sao cho dữ liệu sau chiếu giữ lại nhiều phương sai nhất, hoặc tương đương giảm lỗi tái tạo tuyến tính dưới ràng buộc trực giao.

### 2.2. Autoencoder: tái tạo đầu vào

Autoencoder gồm:

- Encoder \(f_\theta\): chuyển x thành latent code z.
- Decoder \(g_\phi\): khôi phục đầu vào từ z.

$$
z=f_\theta(x),\qquad
\hat{x}=g_\phi(z).
$$

Mục tiêu cơ bản:

$$
\min_{\theta,\phi}
\mathbb{E}_{x\sim p_{\mathrm{data}}}
\left[\ell(x,g_\phi(f_\theta(x)))\right].
$$

Với MSE:

$$
\mathcal{L}_{\mathrm{rec}}=
\frac1N\sum_{i=1}^{N}
\|x_i-\hat{x}_i\|_2^2.
$$

AE học cách giữ thông tin cần thiết để decoder tái tạo đầu vào theo loss đã chọn. Với encoder/decoder phi tuyến, biểu diễn có thể mô tả cấu trúc phi tuyến của dữ liệu.

### 2.3. Học biểu diễn có giám sát: giữ thông tin cho nhãn

Mô hình có giám sát nhận cặp \((x,y)\) và học:

$$
z=f_\theta(x),\qquad
\hat{y}=h_\psi(z).
$$

Với phân loại, objective phổ biến là cross-entropy:

$$
\mathcal{L}_{\mathrm{sup}}=
-\frac1N\sum_{i=1}^{N}
\log p_\psi(y_i\mid f_\theta(x_i)).
$$

Mô hình được khuyến khích tạo biểu diễn đủ để dự đoán y. Nó không nhất thiết cần khôi phục mọi chi tiết của x.

Một số phương pháp supervised representation dùng metric learning:

- Contrastive loss.
- Triplet loss.
- Supervised contrastive loss.
- Angular-margin classification loss.

Các loss này điều chỉnh khoảng cách hoặc góc giữa embedding dựa trên quan hệ nhãn, thường hữu ích cho retrieval, verification và recognition.

## 3. PCA: biểu diễn tuyến tính theo phương sai

### 3.1. Center dữ liệu

Cho ma trận dữ liệu \(X\in\mathbb{R}^{N\times D}\), mỗi hàng là một mẫu. Tính mean theo feature:

$$
\mu=\frac1N\sum_{i=1}^{N}x_i.
$$

Center:

$$
X_c=X-\mathbf{1}\mu^\top.
$$

PCA thường được thực hiện trên dữ liệu đã center. Standardization theo từng feature có thể cần thiết khi các feature khác đơn vị hoặc scale rất khác nhau, nhưng đây là một quyết định preprocessing riêng: PCA trên covariance và PCA trên correlation matrix có thể cho kết quả khác nhau.

### 3.2. Covariance và eigenvectors

Ma trận covariance mẫu:

$$
C=\frac{1}{N-1}X_c^\top X_c.
$$

Tìm eigenvectors:

$$
C v_j=\lambda_j v_j,
$$

với eigenvalues sắp xếp giảm dần:

$$
\lambda_1\ge\lambda_2\ge\cdots\ge\lambda_D\ge0.
$$

Các eigenvectors đầu tiên là principal components. Chọn k vector đầu làm ma trận:

$$
W_k=[v_1,v_2,\ldots,v_k].
$$

### 3.3. Chiếu và tái tạo

Biểu diễn PCA:

$$
Z=X_cW_k.
$$

Tái tạo:

$$
\hat{X}=ZW_k^\top+\mathbf{1}\mu^\top.
$$

PCA chọn k-dimensional linear subspace giảm tổng bình phương lỗi tái tạo trong các phép chiếu tuyến tính trực giao.

### 3.4. Explained variance

Tỷ lệ phương sai được giữ bởi k thành phần đầu:

$$
\operatorname{EVR}(k)=
\frac{\sum_{j=1}^{k}\lambda_j}
{\sum_{j=1}^{D}\lambda_j}.
$$

Explained variance ratio giúp chọn k khi mục tiêu là nén dữ liệu theo phương sai. Tuy nhiên, giữ 95% phương sai không đồng nghĩa giữ 95% thông tin dự đoán nhãn. Một feature có phương sai thấp vẫn có thể rất quan trọng cho tác vụ.

### 3.5. Ưu và hạn chế của PCA

Ưu điểm:

- Có nghiệm tối ưu toàn cục cho bài toán tuyến tính MSE với ràng buộc tương ứng.
- Không cần nhãn.
- Tính toán tương đối hiệu quả với SVD/eigendecomposition.
- Dễ giải thích qua principal directions và explained variance.
- Là baseline mạnh cho dimensionality reduction.

Hạn chế:

- Chỉ học phép biến đổi tuyến tính.
- Nhạy với scale và outlier.
- Tối ưu phương sai tổng thể, không trực tiếp tối ưu nhãn hoặc semantic similarity.
- Không mô hình hóa manifold phi tuyến một cách tổng quát.
- Principal components có thể khó diễn giải khi feature tương quan phức tạp.

## 4. Autoencoder: biểu diễn qua reconstruction

### 4.1. Encoder và decoder

Kiến trúc cơ bản:

~~~text
Input x
   |
   v
Encoder f_theta
   |
   v
Latent code z
   |
   v
Decoder g_phi
   |
   v
Reconstruction x_hat
   |
   v
Compare with x
~~~

Encoder học phép biến đổi có thể phi tuyến. Decoder học ánh xạ ngược để khôi phục dữ liệu. Loss tái tạo cung cấp tín hiệu huấn luyện mà không cần nhãn tác vụ.

### 4.2. Undercomplete autoencoder

Undercomplete AE có latent dimension nhỏ hơn input:

$$
d<D.
$$

Bottleneck buộc mô hình nén thông tin. Nếu decoder đủ mạnh nhưng bottleneck quá rộng, mô hình có thể học gần identity mapping và không tạo representation hữu ích.

Undercomplete không tự động bảo đảm biểu diễn có ý nghĩa. Mô hình vẫn có thể học các chi tiết dễ tái tạo hoặc ghi nhớ dữ liệu train.

### 4.3. Overcomplete và regularized autoencoder

Overcomplete AE có d lớn hơn hoặc bằng D. Khi đó, chỉ reconstruction loss có thể cho phép mô hình sao chép đầu vào. Cần regularization hoặc corruption để học cấu trúc thay vì identity mapping.

Một số biến thể:

- **Denoising AE:** nhận đầu vào bị nhiễu, tái tạo đầu vào sạch.
- **Sparse AE:** phạt latent activation để chỉ một số chiều hoạt động.
- **Contractive AE:** phạt độ nhạy của encoder theo thay đổi nhỏ ở input.
- **Variational AE (VAE):** học phân phối latent với regularization xác suất.

Ví dụ sparse objective:

$$
\mathcal{L}=
\mathcal{L}_{\mathrm{rec}}
+\lambda\|z\|_1.
$$

Contractive penalty có thể dựa trên Jacobian:

$$
\mathcal{L}=
\mathcal{L}_{\mathrm{rec}}
+\lambda\left\|
\frac{\partial f_\theta(x)}{\partial x}
\right\|_F^2.
$$

Các regularizer tạo inductive bias khác nhau; cần chọn theo loại dữ liệu và mục tiêu.

### 4.4. Denoising autoencoder

Denoising AE nhận bản nhiễu:

$$
\tilde{x}\sim q(\tilde{x}\mid x)
$$

và học:

$$
\min_{\theta,\phi}
\mathbb{E}_{x,\tilde{x}}
\left[\ell(x,g_\phi(f_\theta(\tilde{x})))\right].
$$

Mục tiêu buộc latent representation giữ thông tin ổn định để khôi phục tín hiệu sạch. Chất lượng phụ thuộc corruption process: nhiễu Gaussian, masking, dropout feature hoặc biến đổi phù hợp domain.

Nếu corruption quá mạnh hoặc không giống nhiễu thực tế, mô hình có thể học một bài toán không phù hợp.

### 4.5. Representation của AE có thể không duy nhất

Nhiều latent code khác nhau có thể tạo reconstruction tương đương. Nếu biến đổi latent bằng một phép đổi cơ sở khả nghịch và decoder bù lại phép biến đổi đó, reconstruction có thể không đổi.

Vì vậy:

- Không nên mặc định mỗi latent dimension tương ứng một yếu tố ngữ nghĩa rõ ràng.
- Hai AE có reconstruction tương tự có thể có latent coordinates rất khác.
- So sánh latent dimensions trực tiếp cần alignment hoặc metric phù hợp.
- Reconstruction tốt không chứng minh embedding có cấu trúc lớp tốt.

## 5. Biểu diễn có giám sát

### 5.1. Classification representation

Một mạng phân loại gồm encoder và prediction head:

$$
z=f_\theta(x),\qquad
\hat{y}=\operatorname{softmax}(Wz+b).
$$

Cross-entropy thúc đẩy embedding giữ thông tin giúp phân biệt nhãn. Mô hình có thể bỏ qua biến thiên trong cùng lớp nếu biến thiên đó không làm thay đổi nhãn.

Ví dụ nhận diện chữ số: nét viết, độ dày bút hoặc nghiêng chữ có thể thay đổi nhưng nhãn vẫn là cùng một chữ số. Một classifier tốt có thể học embedding bất biến tương đối với các biến thiên này.

### 5.2. Metric learning

Với embedding z, metric learning định hình khoảng cách:

$$
d(z_i,z_j).
$$

Mục tiêu thường là:

- Cặp cùng lớp gần nhau.
- Cặp khác lớp cách nhau đủ xa.

Triplet loss:

$$
\mathcal{L}_{\mathrm{triplet}}=
\max\left(
0,
d(z_a,z_p)-d(z_a,z_n)+m
\right),
$$

trong đó a là anchor, p là positive cùng nhãn, n là negative khác nhãn và m là margin.

Supervised contrastive learning mở rộng ý tưởng này bằng cách dùng nhiều positive/negative trong batch. Kết quả phụ thuộc cách lấy mẫu batch và độ tin cậy của nhãn.

### 5.3. Biểu diễn có giám sát giữ gì?

Mô hình có xu hướng giữ thông tin hữu ích cho mục tiêu được gán nhãn. Những yếu tố không liên quan đến nhãn có thể bị loại bỏ hoặc giảm ảnh hưởng.

Điều này hữu ích khi:

- Nhãn đáng tin cậy và đại diện cho tác vụ triển khai.
- Mục tiêu là classification, ranking, verification hoặc retrieval có định nghĩa rõ.
- Có đủ dữ liệu nhãn để học ranh giới quyết định.

Rủi ro:

- Nhãn sai hoặc thiên lệch tạo embedding sai.
- Mô hình có thể học shortcut/correlation giả.
- Biểu diễn có thể kém hữu ích cho tác vụ mới.
- Domain shift làm quan hệ giữa feature và label thay đổi.
- Không thể đánh giá representation chỉ bằng accuracy trên train.

## 6. Quan hệ giữa PCA và linear autoencoder

PCA và linear AE có quan hệ lý thuyết quan trọng.

Xét dữ liệu đã center, một autoencoder tuyến tính có:

$$
z=xW_e,\qquad
\hat{x}=zW_d,
$$

trong đó encoder và decoder không dùng activation phi tuyến. Giả sử latent dimension là k nhỏ hơn D và mô hình tối ưu MSE trên dữ liệu.

Ở nghiệm tối ưu toàn cục, không gian con được mô hình tuyến tính tái tạo tối ưu có thể trùng với principal subspace gồm k hướng phương sai lớn nhất của PCA. Đây là hệ quả của bài toán xấp xỉ ma trận hạng k tốt nhất theo Frobenius norm.

Tuy nhiên, cần phân biệt **principal subspace** với **tọa độ latent cụ thể**:

- PCA chọn các trục trực chuẩn là eigenvectors của covariance.
- Linear AE không nhất thiết học đúng từng principal component theo cùng thứ tự hoặc scale.
- Nếu không ràng buộc trực giao/chuẩn hóa, encoder và decoder có thể biểu diễn cùng subspace bằng các tọa độ latent đã biến đổi.
- Nghiệm tối ưu và kết quả huấn luyện thực tế còn phụ thuộc rank, khởi tạo, regularization và khả năng tối ưu.

Do đó, phát biểu chính xác là linear undercomplete AE với MSE có thể học principal subspace tối ưu của PCA trong các điều kiện phù hợp; không nên khẳng định mọi AE đều tương đương PCA.

### 6.1. Khi nào hai phương pháp khác nhau?

PCA luôn là phép biến đổi tuyến tính. AE có activation phi tuyến và kiến trúc đủ năng lực có thể học manifold phi tuyến.

Ví dụ, dữ liệu nằm gần một đường cong trong không gian 2D. PCA chỉ tìm đường thẳng tốt nhất để xấp xỉ dữ liệu; một AE phi tuyến có thể học cách mã hóa vị trí dọc theo đường cong và tái tạo tốt hơn với cùng latent dimension.

Nhưng khả năng biểu diễn phi tuyến lớn cũng làm tăng rủi ro overfitting, tối ưu khó và latent code khó diễn giải.

## 7. So sánh thông tin được giữ lại

### 7.1. Phương sai không đồng nghĩa với thông tin dự đoán

PCA ưu tiên hướng có phương sai lớn. Nếu biến thiên lớn chủ yếu là ánh sáng, nền, thiết bị hoặc nhiễu, PCA có thể dành nhiều chiều để giữ những yếu tố đó.

Ngược lại, một feature có phương sai nhỏ nhưng tương quan mạnh với nhãn có thể bị PCA bỏ qua ở các thành phần sau.

### 7.2. Reconstruction không đồng nghĩa với semantic representation

AE tối ưu reconstruction. Nếu nền chiếm phần lớn pixel, mô hình có thể ưu tiên tái tạo nền vì nó đóng góp nhiều vào MSE, trong khi một chi tiết nhỏ quyết định nhãn lại được tái tạo kém.

Ví dụ ảnh y tế: vùng tổn thương nhỏ có thể quan trọng cho chẩn đoán nhưng chỉ chiếm tỷ lệ pixel rất thấp. MSE toàn ảnh có thể ưu tiên cấu trúc nền và độ sáng hơn vùng tổn thương.

### 7.3. Supervised objective có thể loại bỏ biến thiên không liên quan

Nếu ánh sáng thay đổi nhưng nhãn không đổi, classifier có thể học embedding ít nhạy với ánh sáng. Điều này có ích cho phân loại, nhưng không phù hợp nếu tác vụ sau cần khôi phục chính xác độ sáng hoặc nhận diện điều kiện chiếu sáng.

Một representation supervised tốt cho task A không nhất thiết tốt cho task B. Khả năng chuyển giao phải được kiểm tra bằng downstream evaluation.

### 7.4. Invariance và equivariance

Một biểu diễn **invariant** với biến đổi g nghĩa là:

$$
f(gx)\approx f(x).
$$

Ví dụ classifier có thể muốn embedding ổn định khi ảnh được dịch chuyển nhẹ.

Biểu diễn **equivariant** giữ quan hệ có cấu trúc với biến đổi:

$$
f(gx)\approx \rho(g)f(x),
$$

trong đó \(\rho(g)\) là phép biến đổi tương ứng trong không gian biểu diễn.

Không phải mọi tác vụ đều cần invariance. Nếu dự đoán vị trí vật thể, loại bỏ thông tin vị trí có thể gây hại. PCA/AE cũng không tự đảm bảo invariance; nó phụ thuộc dữ liệu và objective.

## 8. Bảng so sánh tổng hợp

| Tiêu chí | PCA | Autoencoder | Biểu diễn có giám sát |
|---|---|---|---|
| Mục tiêu | Giữ phương sai tuyến tính | Tái tạo đầu vào | Dự đoán nhãn/quan hệ |
| Cần nhãn | Không | Không | Có |
| Ánh xạ | Tuyến tính | Tuyến tính hoặc phi tuyến | Thường phi tuyến |
| Loss điển hình | Reconstruction/SVD objective | MSE, MAE, perceptual hoặc regularized loss | Cross-entropy, contrastive, triplet |
| Giữ thông tin | Hướng phương sai lớn | Thông tin giúp tái tạo | Thông tin hữu ích cho target |
| Invariance | Không được đảm bảo | Phụ thuộc corruption/regularization | Có thể học theo nhãn và augmentation |
| Diễn giải | Principal directions, EVR | Latent code thường khó diễn giải hơn | Ranh giới/metric theo task |
| Dữ liệu cần | Dữ liệu không nhãn | Dữ liệu không nhãn | Dữ liệu có nhãn hoặc quan hệ |
| Rủi ro | Scale/outlier, bỏ feature phương sai thấp | Identity mapping, overfit, latent không ổn định | Label bias, shortcut, domain shift |
| Dùng tốt khi | Baseline giảm chiều, nén tuyến tính | Reconstruction, denoising, anomaly detection | Classification, ranking, retrieval |

## 9. Ví dụ chọn phương pháp theo ứng dụng

### 9.1. Nén ảnh và khôi phục dữ liệu

Mục tiêu là giữ thông tin hình ảnh để tái tạo:

- PCA là baseline tuyến tính dễ triển khai.
- AE có thể học đặc trưng phi tuyến và cấu trúc ảnh.
- Supervised encoder không phải lựa chọn mặc định nếu không cần nhãn; nó có thể loại bỏ chi tiết không phục vụ nhãn.

Đánh giá bằng reconstruction error, perceptual metrics và chất lượng quan sát; đồng thời báo kích thước latent/bitrate.

### 9.2. Phân loại ảnh

Mục tiêu là phân biệt lớp:

- Supervised representation thường là lựa chọn trực tiếp vì objective dùng nhãn.
- AE có thể pretrain trên dữ liệu không nhãn rồi fine-tune classifier khi nhãn ít.
- PCA là baseline giảm chiều hoặc tiền xử lý, nhưng không tối ưu trực tiếp ranh giới lớp.

Đánh giá bằng accuracy, macro-F1, calibration và performance theo nhóm dữ liệu.

### 9.3. Phát hiện bất thường

AE có thể học phân phối mẫu bình thường và dùng reconstruction error làm anomaly score. PCA cũng có thể dùng reconstruction residual trên principal subspace.

Tuy nhiên, anomaly có thể được tái tạo tốt nếu mô hình quá mạnh hoặc anomaly giống cấu trúc train. Supervised anomaly detection phù hợp khi có nhãn lỗi đáng tin cậy và đủ đại diện; trong nhiều bài toán nhãn hiếm, cần đánh giá theo thời gian và mức độ hiếm.

### 9.4. Retrieval và tìm kiếm tương tự

Nếu mục tiêu là tìm mẫu cùng danh tính hoặc cùng ngữ nghĩa:

- Supervised metric learning có thể tạo embedding phân tách tốt theo nhãn.
- AE có thể giữ chi tiết tổng quát nhưng khoảng cách latent không nhất thiết tương ứng similarity cần tìm.
- PCA có thể giảm chiều embedding trước bước indexing, nhưng cần đo ảnh hưởng tới Recall@k và nDCG.

### 9.5. Dữ liệu không nhãn và ít nhãn

Khi nhãn ít:

- PCA cho baseline nhanh.
- AE hoặc denoising AE có thể pretrain representation trên dữ liệu không nhãn.
- Fine-tune có giám sát hoặc linear probe để đo mức hữu ích cho task.

Phải bảo đảm dữ liệu pretraining không làm rò rỉ test theo protocol; nếu dùng test inputs không nhãn theo transductive setting, cần nêu rõ.

## 10. Đánh giá representation một cách công bằng

Không nên chỉ so reconstruction MSE giữa PCA và AE rồi kết luận phương pháp nào có embedding tốt hơn. Mỗi objective cần được đánh giá theo mục tiêu của nó, đồng thời dùng downstream tasks chung để so tính hữu ích.

### 10.1. Reconstruction metrics

Với input x và reconstruction \(\hat{x}\):

$$
\operatorname{MSE}=
\frac1N\sum_i\|x_i-\hat{x}_i\|_2^2,
$$

$$
\operatorname{MAE}=
\frac1N\sum_i\|x_i-\hat{x}_i\|_1.
$$

Với ảnh có thể bổ sung PSNR, SSIM hoặc perceptual metrics; với âm thanh/văn bản cần metric phù hợp domain. Metric phải tính trên cùng preprocessing và đơn vị.

### 10.2. Linear probe

Đóng băng encoder, lấy embedding z rồi huấn luyện một linear classifier nhỏ:

$$
\hat{y}=Wz+b.
$$

Nếu linear probe đạt điểm cao, embedding có thể đã làm thông tin phân biệt tuyến tính dễ khai thác. Cần dùng cùng train/validation/test split, cùng classifier capacity và cùng quy trình tuning cho mọi representation.

### 10.3. kNN và retrieval

Đánh giá k-nearest neighbors trong latent space:

- kNN accuracy hoặc macro-F1.
- Recall@k.
- Precision@k.
- Mean Reciprocal Rank.
- nDCG.

Chuẩn hóa embedding và chọn distance metric nhất quán. Cosine và Euclidean có thể cho ranking khác nhau; không chọn metric trên test set.

### 10.4. Clustering

Nếu không dùng nhãn khi học representation, có thể đánh giá clustering bằng:

- Silhouette score.
- Adjusted Rand Index (ARI).
- Normalized Mutual Information (NMI).

ARI/NMI cần nhãn để đánh giá sau cùng, nhưng nhãn không được dùng trong quá trình fit representation nếu tuyên bố unsupervised.

### 10.5. Robustness và transfer

Đánh giá representation trên:

- Nhiễu và biến đổi hợp lý.
- Domain khác hoặc thời gian khác.
- Số lượng nhãn train giảm dần.
- Tác vụ downstream mới.
- Nhóm dữ liệu hiếm.

Một representation reconstruction tốt trên train nhưng kém khi domain shift có thể đã học chi tiết đặc thù của nguồn dữ liệu.

## 11. Thiết kế thí nghiệm so sánh

Một so sánh hợp lý nên có các bước:

1. Chọn một bộ dữ liệu và xác định tác vụ downstream.
2. Chia train/validation/test trước khi fit preprocessing.
3. Chuẩn hóa input bằng statistics train.
4. Chọn cùng latent dimension k cho PCA và AE.
5. Huấn luyện supervised encoder trên cùng train labels.
6. Giữ test labels chỉ cho đánh giá cuối.
7. Đánh giá reconstruction trên cùng test inputs.
8. Đóng băng embedding và chạy cùng linear probe/kNN.
9. Lặp nhiều seed với neural models.
10. Báo mean, standard deviation hoặc confidence interval.
11. So sánh số tham số, training time, inference latency và memory.
12. Kiểm tra qualitative examples và lỗi theo nhóm.

### 11.1. Công bằng về capacity

Cùng latent dimension không có nghĩa cùng capacity. PCA có số tham số thấp và cấu trúc tuyến tính; AE có encoder/decoder nhiều tầng và nhiều tham số; supervised model có thêm prediction head.

Nên báo:

- Latent dimension.
- Số tham số trainable.
- Training data và số epoch/compute.
- Hyperparameter search budget.
- Preprocessing và augmentation.
- Inference cost.

Có thể thêm thí nghiệm capacity-matched hoặc compute-matched, nhưng phải nói rõ cách match. Không thể làm mọi yếu tố hoàn toàn tương đương giữa mô hình tuyến tính và mạng sâu.

### 11.2. Không dùng test để chọn representation

Không chọn k, latent dimension, regularization, architecture hoặc threshold bằng test metric. Dùng validation; sau khi khóa cấu hình mới đánh giá test.

Nếu có nhiều downstream tasks, xác định task chính trước. Chọn representation dựa trên test task rồi báo các task còn lại sẽ làm kết quả bị lạc quan.

## 12. Ví dụ Python: PCA và autoencoder

### 12.1. PCA bằng scikit-learn

~~~python
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

# X_train, X_test: [num_samples, num_features]
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

pca = PCA(n_components=32, random_state=42)
Z_train_pca = pca.fit_transform(X_train_scaled)
Z_test_pca = pca.transform(X_test_scaled)

print("Explained variance:",
      pca.explained_variance_ratio_.sum())
~~~

Scaler và PCA đều chỉ fit trên train. Test chỉ được transform bằng statistics và components đã fit.

### 12.2. Autoencoder bằng PyTorch

~~~python
import torch
from torch import nn

class Autoencoder(nn.Module):
    def __init__(self, input_dim, latent_dim):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, 256),
            nn.ReLU(),
            nn.Linear(256, latent_dim),
        )
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, 256),
            nn.ReLU(),
            nn.Linear(256, input_dim),
        )

    def forward(self, x):
        z = self.encoder(x)
        x_hat = self.decoder(z)
        return x_hat, z

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = Autoencoder(input_dim=784, latent_dim=32).to(device)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
criterion = nn.MSELoss()

for epoch in range(50):
    model.train()
    for (x_batch,) in train_loader:
        x_batch = x_batch.view(x_batch.size(0), -1).to(device)

        x_hat, z = model(x_batch)
        loss = criterion(x_hat, x_batch)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

def encode_loader(loader, model, device):
    model.eval()
    chunks = []
    with torch.inference_mode():
        for (x,) in loader:
            x = x.view(x.size(0), -1).to(device)
            _, z = model(x)
            chunks.append(z.cpu())
    return torch.cat(chunks, dim=0)

# Dùng loader không shuffle để giữ thứ tự embedding khớp với nhãn.
z_train_ae = encode_loader(train_eval_loader, model, device)
z_test_ae = encode_loader(test_loader, model, device)
~~~

Ví dụ minh họa một undercomplete AE cho dữ liệu vector 784 chiều. Giả định các loader trả về tuple chỉ chứa input; nếu dataset trả cả label, hãy lấy phần tử đầu tiên. Cần quản lý validation/early stopping, lưu checkpoint tốt nhất và bảo đảm cách flatten/normalize nhất quán. Hai loader dùng để encode phải không shuffle và có thứ tự khớp với nhãn tương ứng.

### 12.3. So sánh bằng linear probe

Sau khi có embedding train/test của mỗi phương pháp, có thể huấn luyện cùng một classifier tuyến tính:

~~~python
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score

probe = LogisticRegression(max_iter=2000)
probe.fit(Z_train, y_train)

pred = probe.predict(Z_test)
print("Accuracy:", accuracy_score(y_test, pred))
print("Macro F1:", f1_score(y_test, pred, average="macro"))
~~~

Chạy probe riêng cho PCA, AE và supervised encoder. Dùng cùng split, classifier, tuning budget và metric. Với embedding AE dạng tensor, chuyển sang NumPy sau khi detach và đưa về CPU.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Kết luận AE tốt hơn vì MSE thấp hơn | Chỉ đánh giá reconstruction | Dùng downstream probe và task metrics |
| Kết luận PCA luôn tuyến tính nên kém | Bỏ qua trường hợp dữ liệu gần subspace tuyến tính | Dùng PCA làm baseline và kiểm tra cấu trúc dữ liệu |
| Nghĩ latent dimension càng nhỏ càng tốt | Có thể mất thông tin quan trọng | Chọn k bằng validation và trade-off |
| Dùng AE overcomplete chỉ với MSE | Mô hình có thể học identity mapping | Thêm bottleneck/regularization hoặc corruption |
| So latent coordinates trực tiếp giữa hai AE | Latent space không duy nhất | So bằng task metrics, alignment hoặc pairwise relations |
| Dùng reconstruction error làm anomaly score mà không kiểm tra | Anomaly cũng có thể được tái tạo tốt | Chọn threshold trên validation và kiểm tra anomaly types |
| Fit scaler/PCA trên toàn bộ dữ liệu trước split | Leakage từ test | Fit preprocessing trên train |
| Dùng nhãn test để chọn latent dimension | Đánh giá lạc quan | Chọn trên validation |
| Chỉ báo explained variance | Không phản ánh task utility | Báo downstream metrics |
| So model với compute budget khác xa | Kết luận không công bằng | Báo parameter, training time và tuning budget |
| Bỏ qua class imbalance | Accuracy có thể che lớp hiếm | Báo macro-F1, per-class recall và confusion matrix |
| Chỉ dùng một seed cho AE | Không thấy biến thiên huấn luyện | Lặp seed và báo độ phân tán |

## 14. Quy trình lựa chọn

1. **Xác định mục tiêu:** reconstruction, compression, denoising, anomaly detection, classification hay retrieval.
2. **Xác định dữ liệu:** kích thước, số chiều, scale, noise, labels và domain shift.
3. **Tạo baseline PCA:** center/scale theo train, thử nhiều k và ghi explained variance.
4. **Huấn luyện AE:** chọn latent dimension, architecture, reconstruction loss và regularization phù hợp.
5. **Huấn luyện supervised encoder nếu có nhãn:** chọn classification hoặc metric objective theo downstream task.
6. **Đánh giá reconstruction:** đo MSE/MAE hoặc perceptual metric phù hợp.
7. **Đánh giá representation:** linear probe, kNN, clustering và retrieval.
8. **Đánh giá robustness/transfer:** nhiễu, domain mới và lượng nhãn hạn chế.
9. **Đo chi phí:** parameter count, training compute, memory và inference latency.
10. **Phân tích trade-off:** chất lượng theo mục tiêu, chi phí, độ ổn định và khả năng diễn giải.
11. **Khóa cấu hình trên validation:** chỉ dùng test cho đánh giá cuối.
12. **Lưu pipeline:** scaler, PCA components, encoder checkpoint, latent dimension và preprocessing version.

## 15. Bài tập tự kiểm tra

1. PCA tối ưu điều gì khi chọn k principal components?
2. Autoencoder học representation thông qua những thành phần nào?
3. Vì sao reconstruction MSE thấp không đảm bảo classification accuracy cao?
4. Trong điều kiện nào linear undercomplete AE có thể học principal subspace của PCA?
5. Vì sao latent coordinates của hai AE có thể khác nhau dù reconstruction tương đương?
6. Một feature có phương sai thấp nhưng dự đoán nhãn rất tốt. PCA có chắc giữ feature đó trong k component đầu không?
7. Supervised representation có thể loại bỏ biến thiên nào? Khi nào điều đó gây hại?
8. Denoising AE khác AE cơ bản ở đầu vào và target như thế nào?
9. Khi nào cần regularization cho overcomplete AE?
10. Nêu một ứng dụng phù hợp với PCA, một ứng dụng phù hợp với AE và một ứng dụng phù hợp với supervised metric learning.
11. Thiết kế thí nghiệm so sánh PCA, AE và supervised encoder với cùng latent dimension.
12. Vì sao phải fit scaler và PCA trên train trước khi transform test?
13. Linear probe đo điều gì về representation?
14. Nếu AE có reconstruction tốt nhưng kNN accuracy thấp, cần diễn giải kết quả ra sao?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Tìm không gian con tuyến tính trực giao k chiều giữ tổng phương sai lớn nhất, tương đương tối thiểu hóa squared reconstruction error trong lớp phép chiếu đó.
2. Encoder tạo latent code, decoder tái tạo đầu vào và reconstruction loss cung cấp tín hiệu học.
3. MSE ưu tiên tái tạo mọi chi tiết theo sai số đầu vào; chi tiết đó có thể không liên quan nhãn, còn feature nhỏ quyết định nhãn có thể bị bỏ qua.
4. Dữ liệu đã center, encoder/decoder tuyến tính, bottleneck k, tối ưu MSE đến nghiệm tối ưu toàn cục và các giả định rank phù hợp; khi đó subspace tái tạo tối ưu trùng principal subspace.
5. Latent basis có thể được đổi bằng phép biến đổi khả nghịch và decoder bù lại, nên tọa độ không có tính duy nhất.
6. Không. PCA ưu tiên phương sai, không ưu tiên tương quan với nhãn.
7. Nó có thể loại biến thiên nền/ánh sáng không liên quan nhãn; điều này gây hại nếu tác vụ mới cần dự đoán chính yếu tố đã bị loại.
8. AE cơ bản nhận x và tái tạo x; denoising AE nhận phiên bản bị corrupt nhưng target là x sạch.
9. Khi bottleneck không hạn chế đủ hoặc mạng có thể học identity mapping; dùng sparsity, denoising, contractive penalty hoặc kiến trúc thích hợp.
10. PCA: giảm chiều dữ liệu tabular gần tuyến tính; AE: nén/khử nhiễu ảnh; supervised metric learning: tìm kiếm khuôn mặt hoặc sản phẩm theo similarity có nhãn.
11. Chia split trước preprocessing; cùng latent dimension, train data, probe và evaluation; lặp seed cho neural models; báo reconstruction, linear probe, kNN, chi phí và confidence interval.
12. Để test không ảnh hưởng mean/scale hoặc principal components, tránh leakage từ phân phối test.
13. Mức độ thông tin phân biệt nhãn có thể được khai thác bằng một classifier tuyến tính đơn giản trên embedding cố định.
14. AE giữ thông tin phục vụ reconstruction nhưng latent neighborhood chưa chắc phù hợp similarity/class; cần xem objective, scaling và thử supervised/metric fine-tuning nếu task yêu cầu.

</details>

**Ghi nhớ:** PCA giữ phương sai theo phép chiếu tuyến tính; autoencoder học latent code để tái tạo đầu vào và có thể mô hình hóa cấu trúc phi tuyến; biểu diễn có giám sát tối ưu cho nhãn hoặc quan hệ của tác vụ. Linear undercomplete AE với MSE có thể học cùng principal subspace PCA trong điều kiện phù hợp, nhưng AE phi tuyến không đồng nghĩa PCA. Hãy đánh giá representation bằng cả reconstruction lẫn downstream tasks, kiểm soát split và preprocessing, rồi chọn phương pháp theo thông tin mà ứng dụng thực sự cần.
