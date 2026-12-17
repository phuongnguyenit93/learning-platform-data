# Đánh giá chất lượng, đa dạng và độ phủ dữ liệu sinh

Một mô hình GAN (Generative Adversarial Network) có thể tạo ra những ảnh rất sắc nét nhưng chỉ lặp lại một vài kiểu mẫu. Một mô hình khác có thể tạo ra nhiều biến thể nhưng phần lớn ảnh không giống dữ liệu thật. Vì vậy, đánh giá GAN không thể chỉ hỏi “ảnh có đẹp không?” hoặc dựa vào một điểm số duy nhất.

Cần tách ít nhất ba khía cạnh:

- **Quality / fidelity (chất lượng, độ trung thực):** mẫu sinh có giống phân phối dữ liệu thật và có ít artifact không?
- **Diversity (đa dạng):** các mẫu sinh có khác nhau đủ mức, hay generator lặp lại cùng một số mẫu/kiểu mẫu?
- **Coverage (độ phủ):** generator có tái hiện được các mode, lớp, cấu trúc và vùng hiếm của phân phối thật không?

Ba khía cạnh có liên quan nhưng không đồng nhất. Một generator có thể đạt precision cao nhưng recall thấp: ảnh được sinh ra trông khá thật, nhưng chỉ bao phủ một phần nhỏ dữ liệu thật. Ngược lại, generator có thể có recall cao nhưng precision thấp: tạo được nhiều kiểu nhưng một phần đáng kể nằm ngoài phân phối thật.

Bài học thuộc chương **Mạng sinh đối kháng** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào protocol và metric để đánh giá chất lượng, tính đa dạng và độ phủ của dữ liệu do GAN sinh ra.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt fidelity, diversity và coverage trong đánh giá GAN.
2. Giải thích cách tính và giới hạn của Inception Score (IS), FID và KID.
3. Hiểu precision-recall cho mô hình sinh và các chỉ số PRDC.
4. Chọn feature extractor phù hợp với domain dữ liệu.
5. Thiết kế tập real reference độc lập và số lượng mẫu sinh phù hợp.
6. Phát hiện mode collapse, memorization và overfitting.
7. Đánh giá GAN có điều kiện theo class hoặc condition.
8. Kết hợp metric tự động, kiểm tra trực quan và đánh giá con người.
9. Tính FID/KID từ feature statistics bằng Python.
10. Báo cáo kết quả có độ bất định, nhiều seed và protocol tái lập.

## 1. Ba câu hỏi khác nhau khi đánh giá GAN

GAN có generator \(G\) nhận latent noise \(z\) và có thể nhận thêm condition \(c\):

\[
\tilde x=G(z),\qquad
\tilde x=G(z,c).
\]

Mục tiêu huấn luyện là làm phân phối sinh \(p_g(x)\) gần với phân phối dữ liệu thật \(p_r(x)\), trong khi discriminator học phân biệt mẫu thật và mẫu sinh theo objective của kiến trúc GAN.

Khi đánh giá, ta cần xem sự gần nhau giữa hai phân phối ở nhiều khía cạnh.

### 1.1. Quality / fidelity

Quality hỏi một mẫu sinh có giống một mẫu hợp lệ từ phân phối thật không. Các lỗi thường gặp:

- Artifact hoặc cấu trúc méo.
- Texture không tự nhiên.
- Vật thể sai hình dạng.
- Màu sắc hoặc ánh sáng bất thường.
- Chi tiết bị lặp hoặc không nhất quán.
- Điều kiện đầu vào không được tuân thủ trong conditional GAN.

Một số metric đo khoảng cách trong feature space; chúng không trực tiếp kiểm tra mọi lỗi pixel hoặc tính hợp lý ngữ nghĩa.

### 1.2. Diversity

Diversity hỏi các mẫu sinh có đủ khác nhau không. Nếu 10.000 ảnh sinh gần như cùng một tư thế hoặc một bố cục, chất lượng từng ảnh có thể cao nhưng generator không đa dạng.

Diversity có thể xem ở nhiều mức:

- Pixel/texture.
- Hình dạng và tư thế.
- Class hoặc semantic attributes.
- Background, lighting và style.
- Các biến thể hiếm trong dữ liệu.

Khoảng cách trung bình lớn giữa ảnh sinh không tự động chứng minh diversity tốt: generator có thể tạo nhiều ảnh nhiễu, artifact hoặc ảnh ngoài domain.

### 1.3. Coverage

Coverage hỏi generator có tái hiện được những mode khác nhau của phân phối thật không. Một tập ảnh có thể đa dạng nội bộ nhưng chỉ nằm trong một vùng hẹp của dữ liệu thật.

Ví dụ, dữ liệu thật có 10 loại đối tượng; generator tạo ra nhiều ảnh khác nhau nhưng chỉ thuộc 3 loại phổ biến. Diversity có thể cao trong 3 loại đó, trong khi coverage của toàn phân phối thấp.

### 1.4. Bảng phân biệt

| Khía cạnh | Câu hỏi | Dấu hiệu suy giảm |
|---|---|---|
| Quality/fidelity | Mẫu sinh có giống dữ liệu thật? | Artifact, méo cấu trúc, feature lệch |
| Diversity | Các mẫu sinh có khác nhau? | Lặp mẫu, ít biến thể, mode collapse |
| Coverage | Các mode của dữ liệu thật có được sinh? | Thiếu class hiếm, thiếu pose/domain |
| Condition fidelity | Mẫu có tuân thủ condition? | Nhãn, attribute hoặc prompt không khớp |
| Memorization | Mẫu có sao chép dữ liệu train? | Nearest neighbor gần như trùng ảnh train |

Không có metric đơn lẻ nào đo đầy đủ tất cả các hàng trong bảng.

## 2. Thiết kế tập đánh giá trước khi tính metric

Metric chỉ có ý nghĩa khi protocol so sánh real và generated được định nghĩa đúng.

### 2.1. Real reference set và generated set

Thông thường cần hai tập:

- **Real reference set:** các mẫu thật dùng làm phân phối tham chiếu khi đánh giá.
- **Generated set:** các mẫu do generator tạo ra theo một sampling protocol cố định.

Real reference nên là holdout độc lập, không được dùng để huấn luyện GAN hoặc fit feature extractor đánh giá. Nếu dữ liệu có train/validation/test, cần ghi rõ metric so sánh generated với split nào. Với FID/KID, dùng real test/reference phù hợp thường giúp đo khả năng khớp phân phối ngoài dữ liệu train.

Nếu generator được chọn checkpoint bằng validation, không nên liên tục điều chỉnh kiến trúc, seed, sampling hoặc hyperparameter dựa trên test FID rồi báo test đó như đánh giá độc lập.

### 2.2. Cùng preprocessing và feature extractor

Real và generated phải đi qua cùng:

- Resize/crop.
- Color space và channel order.
- Pixel range/normalization.
- Feature extractor.
- Layer dùng lấy feature.
- Quy tắc loại mẫu hỏng nếu có.

Nếu real được resize bằng một cách còn generated bằng cách khác, metric có thể phản ánh khác biệt preprocessing thay vì chất lượng generator.

Không được lọc bỏ các ảnh sinh xấu bằng mắt trước khi tính metric, trừ khi sản phẩm thực tế có một bộ lọc hậu xử lý như vậy và protocol đánh giá đo toàn bộ pipeline đó. Mọi bước filtering phải được mô tả và báo tỷ lệ mẫu bị loại.

### 2.3. Số lượng mẫu

FID và KID phụ thuộc số mẫu. Khi so sánh hai generator, cần dùng số lượng real/generated tương đương hoặc nêu rõ cách ước lượng. FID đặc biệt có finite-sample bias; số mẫu ít có thể khiến kết quả dao động và không so sánh công bằng.

Một protocol nên ghi:

- Số real reference samples.
- Số generated samples.
- Số lần sampling/seed.
- Checkpoint generator.
- Sampling temperature/truncation hoặc latent sampling policy.
- Feature extractor và layer.
- Resize/normalization.
- Phiên bản code và thư viện.

### 2.4. Dữ liệu trùng lặp và group split

Nếu dataset có nhiều frame từ cùng video, crop từ cùng ảnh gốc, nhiều ảnh của cùng đối tượng hoặc nhiều phiên chụp gần giống nhau, random split theo file có thể tạo leakage.

Hãy split theo đơn vị độc lập phù hợp:

- Video/session.
- Identity/product/source image.
- Patient/site/device.
- Scene hoặc sequence.
- Thời gian nếu dữ liệu thay đổi theo thời gian.

Điều này đặc biệt quan trọng khi đánh giá memorization và generalization.

## 3. Feature space và vai trò của feature extractor

Nhiều metric GAN không so pixel trực tiếp. Chúng ánh xạ ảnh vào một feature space bằng mạng pretrained, rồi đo phân phối feature.

Gọi:

\[
\phi:\mathcal X\rightarrow\mathbb R^d
\]

là feature extractor. Với ảnh thật \(x_i\), ta có feature \(r_i=\phi(x_i)\); với ảnh sinh \(\tilde x_j\), feature \(g_j=\phi(\tilde x_j)\).

### 3.1. Vì sao dùng feature thay vì pixel?

Hai ảnh có thể khác pixel do vị trí, crop hoặc ánh sáng nhưng vẫn cùng semantic content. Ngược lại, ảnh có MSE thấp vẫn có thể chứa cấu trúc sai mà con người nhận ra ngay.

Feature extractor có thể tạo biểu diễn nhạy với cấu trúc/ngữ nghĩa hơn pixel. Tuy nhiên, feature space phản ánh những gì mạng đó đã học, không phải chân lý phổ quát về chất lượng.

### 3.2. Inception features

FID thường dùng feature từ một mạng Inception pretrained trên ImageNet, thường là activation ở một layer trung gian như pooled feature vector.

Đây là lựa chọn phổ biến cho ảnh tự nhiên, nhưng có giới hạn:

- Không nhất thiết phù hợp với ảnh y tế, ảnh vệ tinh, ảnh công nghiệp hoặc dữ liệu khoa học.
- Có thể bỏ qua chi tiết nhỏ quan trọng với domain.
- Có thể phản ánh bias của ImageNet.
- Resize về input size của mạng có thể làm mất chi tiết.

Với domain đặc thù, cân nhắc feature extractor pretrained hoặc được huấn luyện trên train split của domain đó. Không fit/tune feature extractor bằng real test/reference hoặc generated test outputs.

### 3.3. Feature extractor ảnh hưởng metric

Nếu thay feature extractor, FID/KID có thể thay đổi dù generator không đổi. Vì vậy:

- Không so sánh FID từ hai backbone/layer khác nhau như cùng thước đo.
- Báo tên model, checkpoint, layer và preprocessing.
- Dùng cùng extractor cho tất cả generator trong một so sánh.
- Nếu có domain-specific extractor, mô tả dữ liệu huấn luyện và split của extractor.

## 4. Inception Score (IS)

Inception Score dùng classifier pretrained để đo hai thuộc tính: mỗi ảnh sinh có dự đoán class rõ ràng hay không, và phân phối class trên toàn bộ tập sinh có đa dạng hay không.

Với ảnh sinh \(x\), classifier tạo phân phối:

\[
p(y\mid x).
\]

Phân phối biên trên tập ảnh sinh:

\[
p(y)=\int p(y\mid x)p_g(x)\,dx.
\]

IS được định nghĩa:

\[
\boxed{
IS=
\exp\left(
\mathbb E_{x\sim p_g}
\left[
D_{\mathrm{KL}}(p(y\mid x)\|p(y))
\right]
\right).
}
\]

### 4.1. Trực giác

IS cao khi:

1. Mỗi ảnh có classifier output tương đối tập trung, tức classifier tự tin về class.
2. Tổng thể tập ảnh sinh có phân phối class đa dạng.

Nếu mọi ảnh được classifier gán cùng một class, \(p(y)\) không đa dạng và IS giảm. Nếu mỗi ảnh có output gần uniform, classifier không tự tin và IS cũng giảm.

### 4.2. Giới hạn của IS

IS không dùng real reference set trực tiếp. Do đó nó không đo khoảng cách giữa phân phối sinh và phân phối thật.

Các hạn chế:

- Không phát hiện generator sinh ảnh tự tin nhưng sai domain.
- Phụ thuộc classifier pretrained và taxonomy của classifier.
- Có thể bỏ sót mode hiếm không thuộc các class classifier phân biệt.
- Không đo memorization so với train data.
- Có thể cao dù generator thiếu coverage ở các mode thật không được classifier thể hiện.
- Không phù hợp nếu classifier không có ý nghĩa với domain.

IS nên được xem là chỉ số phụ, không phải tiêu chuẩn duy nhất để kết luận GAN tốt.

## 5. Fréchet Inception Distance (FID)

FID so sánh phân phối feature của real và generated images bằng cách xấp xỉ mỗi phân phối Gaussian đa biến.

Từ feature vectors real, ước lượng mean \(\mu_r\) và covariance \(\Sigma_r\). Từ feature vectors generated, ước lượng \(\mu_g\) và \(\Sigma_g\).

FID:

\[
\boxed{
FID=
\|\mu_r-\mu_g\|_2^2
+
\operatorname{Tr}
\left(
\Sigma_r+\Sigma_g
-2(\Sigma_r\Sigma_g)^{1/2}
\right).
}
\]

FID càng thấp thường được diễn giải là feature distributions càng gần nhau.

### 5.1. Ý nghĩa hai thành phần

- \(\|\mu_r-\mu_g\|_2^2\): khác biệt vị trí trung bình feature.
- Covariance term: khác biệt về độ phân tán và tương quan giữa các chiều feature.

FID phản ánh cả chất lượng lẫn một phần biến thiên của tập sinh, nhưng không tách riêng hai yếu tố đó. Một FID tốt không chứng minh coverage hoàn hảo hoặc không có mode collapse.

### 5.2. Vì sao FID không đủ?

FID có một số giới hạn:

- Gaussian approximation không mô tả đầy đủ phân phối feature nhiều mode hoặc phi Gaussian.
- FID phụ thuộc feature extractor.
- FID có finite-sample bias và thay đổi theo số mẫu.
- Một số kiểu mode dropping có thể không làm FID tăng tương ứng với mức độ nghiêm trọng.
- FID có thể bị ảnh hưởng bởi preprocessing, resize và feature layer.
- FID không trực tiếp kiểm tra ảnh nào được memorized từ training set.
- Hai generator có cùng FID có thể khác đáng kể về artifact, class balance hoặc visual diversity.

Vì vậy, FID cần đi cùng precision/recall, coverage, kiểm tra nearest neighbors và visual inspection.

### 5.3. So sánh FID công bằng

Khi báo FID, cần cố định:

- Real reference split.
- Feature extractor/checkpoint/layer.
- Số lượng real và generated samples.
- Resize, crop, color handling và normalization.
- Sampling policy.
- Code implementation.

Không nên kết luận generator A tốt hơn B chỉ vì FID thấp hơn một lượng rất nhỏ nếu chưa đánh giá variation qua seeds và confidence interval.

## 6. Kernel Inception Distance (KID)

KID cũng so sánh feature distributions nhưng dùng Maximum Mean Discrepancy (MMD) với kernel, thường là polynomial kernel trên Inception features.

Với real features \(r_i\), generated features \(g_j\), kernel \(k\), KID ước lượng:

\[
KID=\operatorname{MMD}^2(\{r_i\},\{g_j\}).
\]

Một polynomial kernel thường dùng có dạng:

\[
k(u,v)=
\left(
\frac{u^\top v}{d}+1
\right)^3,
\]

trong đó \(d\) là số chiều feature. Chi tiết kernel/normalization phải theo implementation được báo cáo.

### 6.1. Ước lượng unbiased

Với \(m\) real features và \(n\) generated features, unbiased MMD-squared estimator:

\[
\widehat{\mathrm{KID}}
=
\frac{1}{m(m-1)}
\sum_{i\ne j}k(r_i,r_j)
+
\frac{1}{n(n-1)}
\sum_{i\ne j}k(g_i,g_j)
-
\frac{2}{mn}
\sum_{i=1}^{m}\sum_{j=1}^{n}k(r_i,g_j).
\]

Estimator unbiased có thể nhận giá trị âm do phương sai hữu hạn mẫu, dù population MMD-squared không âm. Giá trị âm nhỏ không có nghĩa khoảng cách phân phối “âm”; đó là đặc tính của ước lượng hữu hạn mẫu.

### 6.2. KID và FID khác nhau thế nào?

| Thuộc tính | FID | KID |
|---|---|---|
| So sánh | Mean/covariance Gaussian approximation | Kernel MMD |
| Feature | Thường Inception features | Thường Inception features |
| Finite-sample | Có bias phụ thuộc số mẫu | U-statistic có thể unbiased theo estimator |
| Giá trị tốt hơn | Thấp hơn | Thấp hơn |
| Có thể âm? | Thường không, ngoài sai số số học | Có thể âm do estimator |
| Giới hạn | Gaussian approximation, extractor dependence | Kernel/extractor dependence, variance |

KID không giải quyết mọi vấn đề của FID. Nó vẫn phụ thuộc feature extractor và kernel; cần báo số mẫu, cách subsampling và cách tổng hợp các subset estimates.

## 7. Precision và recall cho mô hình sinh

Precision-recall cho generative models tách hai hướng đánh giá:

- **Generative precision:** mẫu sinh có nằm trong vùng phân phối thật không? Gần với câu hỏi quality/fidelity.
- **Generative recall:** generator có bao phủ các vùng của phân phối thật không? Gần với câu hỏi coverage.

Trực giác:

- Precision cao, recall thấp: generator tạo mẫu tương đối thật nhưng thiếu nhiều mode.
- Recall cao, precision thấp: generator phủ được nhiều vùng nhưng cũng tạo nhiều mẫu không giống dữ liệu thật.
- Cả hai cao: vừa fidelity tốt vừa coverage tốt.
- Cả hai thấp: chất lượng và coverage đều kém.

### 7.1. Manifold intuition

Giả sử real features tạo thành một manifold/vùng phân phối. Ta xấp xỉ vùng lân cận của real samples bằng các neighborhood dựa trên k-nearest neighbors.

- Precision hỏi: bao nhiêu generated samples rơi vào vùng được real samples hỗ trợ?
- Recall hỏi: bao nhiêu real samples được vùng generated samples hỗ trợ bao phủ?

Đây là phép xấp xỉ trong feature space; kết quả phụ thuộc k, feature extractor, khoảng cách và số mẫu.

### 7.2. Precision không phải classification precision

Generative precision trong manifold-based evaluation không đồng nghĩa precision của classifier binary TP/(TP+FP). Tương tự, generative recall không nhất thiết là recall của một classifier.

Cần ghi rõ biến thể precision-recall được dùng, feature space, k-nearest-neighbor rule và implementation.

### 7.3. PRD và improved precision-recall

Có nhiều họ phương pháp precision-recall cho generative models, với định nghĩa và estimator khác nhau. PRD (precision-recall for distributions) so sánh phân phối trên các vùng/mixture trong representation space; các phương pháp manifold-based precision-recall dùng neighborhood của samples.

Không nên gộp mọi kết quả dưới tên “precision/recall” mà không nêu paper/implementation. Bài này dùng cách hiểu chung fidelity vs coverage và nhấn mạnh cần báo chính xác estimator đã sử dụng.

## 8. PRDC: Precision, Recall, Density và Coverage

Một bộ metric thường được dùng là PRDC, gồm bốn chỉ số dựa trên k-nearest-neighbor radii trong feature space.

Với mỗi real point, xác định bán kính bằng khoảng cách đến neighbor thứ k trong tập real. Tương tự với generated points. Từ các vùng lân cận đó, tính:

- **Precision:** tỷ lệ generated points nằm trong ít nhất một vùng lân cận của real set.
- **Recall:** tỷ lệ real points nằm trong ít nhất một vùng lân cận của generated set.
- **Density:** số vùng real lân cận trung bình bao phủ một generated point, chuẩn hóa theo k.
- **Coverage:** tỷ lệ real points có nearest generated point nằm trong bán kính real neighborhood tương ứng.

### 8.1. Ý nghĩa density và coverage

Density đo mức độ generated samples được hỗ trợ bởi nhiều vùng lân cận real; nó cung cấp góc nhìn khác với precision nhị phân.

Coverage hỏi mỗi real point có được ít nhất một generated point đại diện trong vùng lân cận hay không. Coverage trực tiếp hữu ích để phát hiện mode của real set bị bỏ qua.

### 8.2. Giới hạn của PRDC

PRDC vẫn phụ thuộc:
- Feature extractor.
- k-nearest-neighbor parameter.
- Số lượng samples.
- Metric distance.
- Cách chuẩn hóa feature.
- Domain và class balance.

Không nên chọn k sau khi xem test score để làm kết quả đẹp hơn. Hãy cố định k trong protocol hoặc dùng validation để xác định trước.

## 9. Đo diversity và phát hiện mode collapse

Mode collapse xảy ra khi generator chỉ tạo một phần nhỏ các mode của phân phối thật, hoặc nhiều latent codes khác nhau dẫn đến output rất giống nhau.

### 9.1. Dấu hiệu mode collapse

- Nhiều ảnh có bố cục gần giống nhau.
- Chỉ xuất hiện một vài class hoặc pose.
- Các mẫu khác latent nhưng output gần trùng.
- Feature embeddings của generated set tập trung trong vùng nhỏ.
- Recall/coverage thấp dù precision hoặc FID có vẻ khá tốt.
- Class distribution của generated set lệch mạnh so với real set.

Mode collapse có thể xảy ra ở mức toàn cục hoặc cục bộ: generator vẫn tạo nhiều class nhưng thiếu biến thể trong từng class.

### 9.2. Pairwise diversity

Có thể tính khoảng cách trung bình giữa các generated embeddings hoặc perceptual features:

\[
D_{\mathrm{pair}}
=
\frac{2}{N(N-1)}
\sum_{i<j}d(\phi(\tilde x_i),\phi(\tilde x_j)).
\]

Khoảng cách lớn hơn có thể biểu thị diversity lớn hơn trong feature space, nhưng cũng có thể do artifact hoặc samples ngoài domain. Cần đọc cùng quality/precision.

### 9.3. MS-SSIM và LPIPS

- **MS-SSIM:** so sánh cấu trúc ở nhiều scale; có thể dùng để xem ảnh sinh có quá giống nhau hay không. Giá trị similarity thấp hơn giữa các cặp sinh có thể gợi ý diversity cao hơn, nhưng phụ thuộc domain và sampling pairs.
- **LPIPS:** đo perceptual distance bằng feature maps của mạng pretrained. Khoảng cách pairwise cao hơn thường gợi ý biến thiên perceptual lớn hơn.

Không nên tối đa hóa pairwise distance một cách độc lập: ảnh nhiễu hoặc artifact có thể làm khoảng cách tăng mà quality giảm. Dùng chúng như diagnostic và kết hợp với precision/coverage.

### 9.4. Class/attribute diversity

Nếu có classifier hoặc attribute detector phù hợp, thống kê phân phối:

- Class frequency.
- Pose/orientation.
- Color/material.
- Object size.
- Scene/background.
- Attribute combinations.

So sánh phân phối sinh với real reference, đồng thời báo từng class hiếm. Class balance giống nhau không bảo đảm diversity bên trong class.

## 10. Coverage và mode dropping

Coverage đo liệu generator có tạo được các vùng của real distribution. Đây là khía cạnh dễ bị che khuất nếu chỉ nhìn một grid ảnh sinh.

### 10.1. Mode dropping

Giả sử real distribution có các mode A, B, C, D. Generator chỉ tạo A và B với nhiều biến thể. Tập sinh có thể đa dạng trong A/B nhưng thiếu C/D.

Mode dropping có thể xuất hiện khi:
- Training mất cân bằng.
- Discriminator quá mạnh hoặc generator collapse.
- Latent space không được khai thác.
- Data distribution có mode hiếm.
- Conditioning hoặc architecture không biểu diễn được một số mode.
- Sampling/truncation loại bỏ vùng latent nhất định.

### 10.2. Coverage theo class

Nếu có class labels, tính:
- Số class xuất hiện trong generated set.
- Recall theo từng class.
- Generated class frequency vs real frequency.
- Per-class FID/KID hoặc feature distance khi đủ mẫu.
- Confusion matrix của condition label so với predicted class.

Không chỉ báo class count; một class có thể xuất hiện một vài lần nhưng chưa được tái tạo đủ biến thể.

### 10.3. Coverage theo feature clusters

Có thể cluster real features trên train/reference policy rồi kiểm tra generated samples có phân bố vào các clusters không. Tuy nhiên, cluster boundaries phụ thuộc extractor và số cluster; đây là công cụ phân tích, không phải ground truth về semantic modes.

Nếu cluster được fit để mô tả dữ liệu, fit trên train/reference được phép theo protocol và không sử dụng test labels để tối ưu generator. Ghi rõ cách fit và cách gán cluster.

## 11. Memorization và overfitting

GAN có thể tạo ảnh rất giống train images thay vì học phân phối tổng quát. FID thấp không tự chứng minh generator không memorized.

### 11.1. Nearest-neighbor analysis

Với mỗi generated image, tìm nearest neighbors trong:
- Training set.
- Validation/reference set.
- Test set.

So sánh cả pixel similarity lẫn perceptual feature distance. Nếu generated sample gần như trùng một train image nhưng không có neighbors tương tự trong held-out data, đó là dấu hiệu cần điều tra.

Nearest-neighbor gần không tự động là memorization: dữ liệu thật có thể chứa nhiều ảnh rất giống nhau. Cần kiểm tra duplicate IDs, source, crop, metadata và phân phối khoảng cách baseline giữa real-real pairs.

### 11.2. Real-real baseline

Để diễn giải generated-to-train distance, hãy tính real validation/test samples đến nearest train neighbors. So sánh phân phối generated-to-train với real-holdout-to-train.

Nếu generated samples gần train hơn đáng kể so với real holdout, có thể có dấu hiệu memorization; nhưng kết luận cần xem thêm duplicate structure và domain.

### 11.3. Train/test overlap

Trước khi đánh giá memorization:
- Loại exact duplicates theo hash nếu phù hợp.
- Phát hiện near-duplicates.
- Group split theo source/identity/video.
- Không để augmentations của cùng ảnh gốc ở nhiều split.
- Giữ danh sách nguồn và split manifest.

Nếu split bị leakage, không thể kết luận generator tổng quát hóa tốt chỉ từ FID hoặc visual samples.

## 12. Conditional GAN: đánh giá chất lượng theo condition

Với conditional GAN:

\[
\tilde x=G(z,c),
\]

condition \(c\) có thể là class, attribute, segmentation map, text embedding hoặc một input ảnh.

Cần đánh giá hai khía cạnh:
1. Ảnh sinh có chất lượng và đa dạng không?
2. Ảnh có tuân thủ condition không?

### 12.1. Condition fidelity

Có thể dùng classifier/detector độc lập để kiểm tra class/attribute được sinh. Với image-to-image translation, có thể đo consistency với input/condition bằng task-specific metrics.

Classifier đánh giá phải phù hợp domain và không được huấn luyện trên generated test outputs theo cách gây thiên lệch.

### 12.2. Per-condition metrics

Tính FID/KID, precision/recall hoặc human rating theo từng class/condition khi đủ mẫu. Báo:
- Số real/generated samples mỗi condition.
- Condition coverage.
- Condition accuracy.
- Per-class quality/recall.
- Macro và weighted aggregate.

Metric toàn cục có thể bị class phổ biến chi phối và che giấu condition hiếm.

### 12.3. Sampling theo condition

Nếu generator được yêu cầu sinh đều các class, phải lấy mẫu condition theo protocol đó. Nếu generator được đánh giá theo phân phối triển khai, hãy dùng condition distribution thực tế. Không trộn hai cách sampling trong cùng một bảng mà không ghi rõ.

## 13. Đánh giá con người và kiểm tra trực quan

Metric tự động hữu ích để so sánh quy mô lớn, nhưng vẫn có thể bỏ sót lỗi semantic hoặc domain-specific. Human evaluation giúp kiểm tra tính hợp lý theo tiêu chí người dùng.

### 13.1. Blinded pairwise comparison

Một thiết kế có thể:
1. Chọn cặp ảnh từ hai generator hoặc real/generated.
2. Ẩn tên model và metadata không cần thiết.
3. Xáo trộn thứ tự hiển thị.
4. Hỏi người đánh giá tiêu chí cụ thể: realism, artifact, condition fidelity hoặc preference.
5. Thu thập nhiều đánh giá cho mỗi cặp.
6. Báo tỷ lệ preference, số người đánh giá và độ đồng thuận.

Không hỏi chung “ảnh nào tốt hơn?” nếu không định nghĩa tốt hơn là chân thực, đẹp, đúng condition hay hữu ích cho task.

### 13.2. Human rating scale

Có thể dùng thang điểm cho:
- Realism.
- Visual artifacts.
- Semantic correctness.
- Condition adherence.
- Diversity trong một batch/grid.

Cần hướng dẫn rubric, kiểm tra inter-rater agreement và báo cách tổng hợp. Người đánh giá cần được chọn mẫu ngẫu nhiên/đại diện, không chỉ xem các ví dụ đã được chọn lọc.

### 13.3. Visual grid và error gallery

Hiển thị:
- Grid mẫu sinh ngẫu nhiên.
- Grid theo từng class/condition.
- Latent interpolation.
- Nearest neighbors của generated samples trong train và real reference.
- Các mẫu kém chất lượng và các mode thiếu.
- Ảnh có score cao/thấp theo metric.

Không chỉ trình bày best samples. Chọn mẫu theo seed/index đã cố định để người khác tái lập.

## 14. Python: trích xuất feature và tính FID

Ví dụ dưới đây giả định đã có feature vectors từ cùng một feature extractor và cùng preprocessing. Hàm tính FID chỉ làm việc trên hai ma trận feature, không tự tải Inception hoặc xử lý ảnh.

~~~python
import numpy as np
from scipy.linalg import sqrtm

def feature_statistics(features):
    features = np.asarray(features, dtype=np.float64)

    if features.ndim != 2:
        raise ValueError("features must have shape [num_samples, feature_dim]")
    if features.shape[0] < 2:
        raise ValueError("at least two samples are required")

    mean = features.mean(axis=0)
    covariance = np.cov(features, rowvar=False)
    return mean, covariance

def calculate_fid(real_features, generated_features, eps=1e-6):
    mu_real, sigma_real = feature_statistics(real_features)
    mu_gen, sigma_gen = feature_statistics(generated_features)

    diff = mu_real - mu_gen
    covmean = sqrtm(sigma_real @ sigma_gen)

    if not np.isfinite(covmean).all():
        offset = np.eye(sigma_real.shape[0]) * eps
        covmean = sqrtm((sigma_real + offset) @ (sigma_gen + offset))

    if np.iscomplexobj(covmean):
        if not np.allclose(np.diag(covmean).imag, 0, atol=1e-3):
            raise ValueError("FID covariance square root has significant imaginary part")
        covmean = covmean.real

    fid = diff @ diff + np.trace(
        sigma_real + sigma_gen - 2.0 * covmean
    )
    return float(fid)
~~~

Các lưu ý:
- Hai feature matrices phải đến từ cùng extractor và cùng layer.
- Cần đủ số samples để covariance ổn định.
- Covariance có thể gần suy biến khi số mẫu ít hoặc feature dimension lớn.
- Numerical implementation có thể cần regularization nhỏ.
- Không so sánh FID từ preprocessing/backbone khác nhau.
- Đây là minh họa tính toán; nên dùng implementation đã được kiểm chứng và đối chiếu khi báo cáo chính thức.

### 14.1. Thu thập feature bằng PyTorch

Một feature extractor cần ở chế độ eval và không cập nhật gradient. Pseudocode:

~~~python
import torch

@torch.inference_mode()
def collect_features(feature_model, dataloader, device):
    feature_model.eval()
    all_features = []

    for images in dataloader:
        if isinstance(images, (tuple, list)):
            images = images[0]

        images = images.to(device)
        features = feature_model(images)

        if isinstance(features, (tuple, list)):
            features = features[0]

        features = features.flatten(start_dim=1)
        all_features.append(features.cpu())

    return torch.cat(all_features, dim=0).numpy()
~~~

Trong pipeline thật, cần bảo đảm feature_model trả đúng activation layer dùng cho metric; preprocessing của real/generated giống nhau; không vô tình lấy logits classifier nếu protocol yêu cầu pooled features.

## 15. Python: tính KID bằng polynomial kernel

Hàm dưới đây tính unbiased MMD-squared trên hai tập feature nhỏ/vừa. Với tập lớn, nên chia subset để giảm bộ nhớ và báo cách tổng hợp.

~~~python
import numpy as np

def polynomial_kernel(x, y, degree=3, gamma=None, coef0=1.0):
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)

    if gamma is None:
        gamma = 1.0 / x.shape[1]

    return (gamma * (x @ y.T) + coef0) ** degree

def calculate_kid_unbiased(real_features, generated_features):
    real = np.asarray(real_features, dtype=np.float64)
    fake = np.asarray(generated_features, dtype=np.float64)

    m, n = len(real), len(fake)
    if m < 2 or n < 2:
        raise ValueError("KID requires at least two samples per set")

    k_rr = polynomial_kernel(real, real)
    k_ff = polynomial_kernel(fake, fake)
    k_rf = polynomial_kernel(real, fake)

    term_real = (
        k_rr.sum() - np.trace(k_rr)
    ) / (m * (m - 1))

    term_fake = (
        k_ff.sum() - np.trace(k_ff)
    ) / (n * (n - 1))

    term_cross = 2.0 * k_rf.mean()

    return float(term_real + term_fake - term_cross)
~~~

KID estimator có thể âm trên một lần lấy mẫu hữu hạn. Khi báo cáo, có thể lặp nhiều subset hoặc bootstrap để thể hiện độ dao động. Phải giữ cùng kernel parameters và feature normalization giữa các lần so sánh.

## 16. Độ bất định, nhiều seed và finite-sample effects

GAN training thường không ổn định. Hai lần train cùng cấu hình có thể tạo kết quả khác nhau do random initialization, data order, augmentation và latent sampling.

### 16.1. Nhiều training seeds

Nếu ngân sách cho phép, chạy nhiều seed độc lập. Báo:
- Mean và standard deviation.
- Median/range nếu phân phối lệch.
- Số seed.
- Checkpoint selection protocol.
- Số generated samples mỗi seed.

Không chỉ báo seed tốt nhất. Chọn best seed sau khi nhìn test metric là selection bias.

### 16.2. Sampling uncertainty

Ngay cả với một generator cố định, generated set khác nhau theo latent random seeds. Có thể lặp sampling để xem metric dao động.

Cần phân biệt:
- Variation giữa các training runs.
- Variation do sampling từ cùng checkpoint.
- Variation do real reference subset.
- Variation do feature extractor/implementation.

Không gộp tất cả thành một standard deviation mà không nói nguồn.

### 16.3. Bootstrap

Có thể bootstrap real/generated feature samples để ước lượng độ bất định của metric. Nếu dữ liệu có cluster (video, identity, patient, product), nên bootstrap theo group thay vì từng ảnh độc lập.

Bootstrap không sửa được leakage hoặc biased sample selection; nó chỉ phản ánh uncertainty theo sampling scheme đã chọn.

### 16.4. FID finite-sample bias

FID là ước lượng từ mean/covariance mẫu nên thay đổi theo sample count. FID giữa hai generator chỉ nên so khi số lượng real/generated samples và protocol tương đương. Có thể báo FID theo nhiều sample counts để xem độ ổn định, nhưng không chọn sample count sau khi xem kết quả để ưu tiên một model.

## 17. Bảng metric và cách diễn giải

| Metric | Đo chính | Tốt hơn | Giới hạn chính |
|---|---|---|---|
| IS | Class confidence và marginal class diversity theo classifier | Cao hơn | Không so trực tiếp với real distribution; phụ thuộc classifier |
| FID | Khoảng cách Gaussian giữa real/generated features | Thấp hơn | Finite-sample bias, extractor dependence, không tách quality/coverage |
| KID | Kernel MMD giữa real/generated features | Thấp hơn | Phụ thuộc kernel/extractor; estimator có thể âm |
| Generative precision | Mẫu sinh nằm trong vùng real support | Cao hơn | Không đo coverage đầy đủ |
| Generative recall | Real support được generated set bao phủ | Cao hơn | Phụ thuộc neighborhood/feature space |
| Density | Mức generated samples được nhiều real neighborhoods hỗ trợ | Cao hơn thường tốt hơn | Nhạy với k và mật độ |
| Coverage (PRDC) | Tỷ lệ real points được generated neighborhoods bao phủ | Cao hơn | Phụ thuộc k và feature space |
| LPIPS pairwise | Perceptual variation giữa mẫu sinh | Không có hướng tốt tuyệt đối | Có thể tăng do artifact |
| MS-SSIM pairwise | Độ tương tự cấu trúc giữa ảnh sinh | Thấp hơn có thể gợi ý đa dạng | Phụ thuộc domain và sampling pairs |
| Human preference/rating | Realism, condition fidelity, usefulness | Theo rubric | Tốn nguồn lực, subjectivity |

Không nên cộng các metric này thành một điểm tổng hợp nếu chưa định nghĩa trọng số và mục tiêu ứng dụng.

## 18. Quy trình đánh giá GAN có thể tái lập

1. **Khóa generator:** ghi checkpoint, architecture, code revision và training seed.
2. **Khóa real reference:** chọn split độc lập, loại duplicate theo protocol.
3. **Khóa sampling:** số mẫu, latent distribution, condition distribution, truncation và seed.
4. **Khóa preprocessing:** resize, crop, color space, pixel range và normalization.
5. **Chọn feature extractor:** ghi backbone, checkpoint, layer và nguồn huấn luyện.
6. **Tính fidelity metrics:** FID/KID và có thể IS nếu phù hợp domain.
7. **Tính precision/recall:** chọn rõ estimator, k và feature space.
8. **Phân tích diversity:** class/attribute distribution, pairwise perceptual distance và visual grids.
9. **Phân tích coverage:** per-class recall, PRDC coverage và mode-specific diagnostics.
10. **Kiểm tra memorization:** nearest neighbors generated-to-train và real-holdout-to-train.
11. **Đánh giá condition:** per-condition fidelity, condition accuracy và class balance.
12. **Đánh giá con người:** blinded sample review theo rubric nếu cần.
13. **Ước lượng uncertainty:** nhiều training seeds, sampling repeats và bootstrap theo group.
14. **Báo giới hạn:** sample count, domain mismatch, feature extractor bias và những mode chưa có đủ dữ liệu.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ báo FID | Bỏ sót mode collapse hoặc thiếu class hiếm | Bổ sung precision/recall, coverage và visual inspection. |
| Chỉ báo IS | Không biết generated distribution có gần real không | Dùng real-reference metrics như FID/KID và PR. |
| Xem diversity cao là luôn tốt | Artifact/noise cũng làm pairwise distance tăng | Đọc diversity cùng fidelity/precision. |
| Xem precision cao là coverage cao | Generator có thể chỉ sinh vài mode | Báo recall/coverage riêng. |
| Dùng feature extractor không hợp domain | Metric không phản ánh chất lượng cần thiết | Chọn extractor phù hợp và mô tả checkpoint. |
| Preprocessing real/fake khác nhau | Metric đo khác biệt pipeline | Dùng chung preprocessing. |
| Dùng số mẫu khác nhau giữa model | FID/KID khó so sánh công bằng | Cố định sample counts và protocol. |
| Lọc bỏ ảnh xấu trước khi tính | Điểm metric bị thổi phồng | Đánh giá toàn bộ pipeline; báo tỷ lệ reject. |
| Dùng test set chọn checkpoint | Test leakage | Chọn trên validation, khóa test. |
| Không kiểm tra nearest neighbors | Bỏ sót memorization | So generated-to-train với real-holdout-to-train. |
| Chỉ xem best samples | Che giấu chất lượng trung bình và mode thiếu | Lấy mẫu ngẫu nhiên, cố định seed và hiển thị grid đầy đủ. |
| Gộp metric mọi class | Class phổ biến che class hiếm | Báo per-class và macro/weighted metrics. |
| Không báo nhiều seeds | Bỏ qua GAN instability | Báo mean/std và số lần chạy. |
| So FID từ backbone khác nhau | So sánh không cùng thước đo | Cố định extractor/layer/implementation. |

## 20. Bài tập tự luyện

**Bài 1 — Phân biệt ba khía cạnh.** Một GAN tạo ra 5.000 ảnh sắc nét nhưng gần như tất cả đều là cùng một loại đối tượng. Quality, diversity và coverage đang thể hiện như thế nào?

**Bài 2 — IS.** Vì sao Inception Score có thể cao dù generator không bao phủ một số mode của real data? Nêu hai giới hạn khác của IS.

**Bài 3 — FID.** FID so sánh những thống kê nào của real và generated feature distributions? Vì sao FID thấp không chứng minh generator không memorized training images?

**Bài 4 — KID.** KID dựa trên ý tưởng nào? Vì sao một ước lượng KID hữu hạn mẫu có thể âm dù MMD-squared population không âm?

**Bài 5 — Precision và recall.** Generator A có precision cao, recall thấp; generator B có precision thấp hơn nhưng recall cao. Hãy giải thích hai kiểu lỗi có thể xảy ra và metric bổ sung cần xem.

**Bài 6 — Feature extractor.** Bạn đánh giá GAN tạo ảnh X-quang nhưng dùng Inception pretrained trên ImageNet. Có rủi ro gì? Đề xuất protocol chọn feature extractor phù hợp.

**Bài 7 — Memorization.** Hãy mô tả cách so nearest-neighbor distance của generated-to-train với real-holdout-to-train để điều tra memorization. Vì sao cần loại duplicate và group split?

**Bài 8 — Thiết kế đánh giá.** Bạn có GAN sinh ảnh sản phẩm theo 12 category, dữ liệu mất cân bằng và nhiều ảnh từ cùng một phiên chụp. Hãy đề xuất real split, sampling conditions, FID/KID, per-class precision/recall, diversity, human review, nearest-neighbor audit và cách báo uncertainty.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Quality có thể tốt; diversity thấp do lặp một kiểu; coverage thấp vì thiếu các mode/class khác của real distribution.
2. IS chỉ đo classifier confidence và marginal class diversity trên generated set; nó không so trực tiếp với real reference và phụ thuộc taxonomy/classifier. Nó có thể bỏ qua mode hiếm hoặc domain ngoài classifier.
3. FID so mean vectors và covariance matrices của feature distributions dưới Gaussian approximation. Nó không so trực tiếp từng generated image với train images nên không phát hiện memorization một cách bảo đảm.
4. KID dùng MMD với kernel, thường polynomial kernel trên feature vectors. Unbiased U-statistic có variance hữu hạn mẫu và có thể âm trong một lần ước lượng.
5. A có thể sinh ảnh thật nhưng chỉ một số mode (mode dropping); B có thể phủ nhiều mode nhưng tạo thêm ảnh ngoài real support/artifacts. Xem FID/KID, PRDC, per-class recall và visual samples.
6. ImageNet feature space có thể không biểu diễn tốt bệnh lý/texture X-quang. Chọn extractor domain-specific huấn luyện trên train split độc lập, khóa backbone/layer trước test và áp preprocessing thống nhất.
7. Tìm nearest neighbor cho từng generated image trong train, đồng thời tìm nearest train neighbor cho real holdout. So phân phối distance và kiểm tra cặp gần trùng bằng mắt/metadata. Duplicate/group leakage làm baseline bị sai và có thể khiến memorization bị che khuất.
8. Split theo session/source hoặc sản phẩm tùy deployment, giữ real test độc lập; lấy mẫu generated theo condition/class có protocol cố định; báo global và per-class FID/KID/precision/recall với support; đo diversity trong class bằng feature/LPIPS và xem grid; human review blinded; nearest-neighbor audit với train; chạy nhiều training seeds/sampling repeats và bootstrap theo session/product group.

</details>

## Ghi nhớ khi áp dụng

- Đánh giá GAN phải tách **quality/fidelity**, **diversity** và **coverage**; không metric đơn lẻ nào mô tả đủ cả ba.
- IS đo classifier confidence và class diversity trong generated set, nhưng không so trực tiếp với real distribution.
- FID so mean/covariance của feature distributions; KID dùng kernel MMD. Cả hai phụ thuộc feature extractor và preprocessing.
- Generative precision phản ánh fidelity; generative recall/coverage phản ánh khả năng bao phủ real modes.
- Diversity cao có thể đến từ artifact; luôn đọc diversity cùng quality/precision.
- Mode collapse có thể chỉ xuất hiện ở class/attribute hiếm; báo metric theo class/condition và xem visual grids.
- Kiểm tra memorization bằng nearest neighbors và so với real-holdout baseline; loại duplicate và group split theo nguồn.
- Conditional GAN cần đo cả chất lượng ảnh lẫn condition fidelity.
- Cố định real reference, số generated samples, feature extractor, layer, preprocessing, sampling policy và checkpoint.
- Báo nhiều training seeds, sampling uncertainty, support và giới hạn domain; chọn checkpoint bằng validation và giữ test độc lập.
