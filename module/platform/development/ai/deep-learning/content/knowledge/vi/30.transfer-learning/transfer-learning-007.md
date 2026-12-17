# Negative transfer và dấu hiệu biểu diễn nguồn không phù hợp

Học chuyển giao (transfer learning) tận dụng kiến thức đã học từ một miền nguồn (source domain), tác vụ nguồn (source task) hoặc tập dữ liệu lớn để cải thiện mô hình trên miền đích (target domain). Cách làm này thường giúp giảm nhu cầu dữ liệu gán nhãn và thời gian huấn luyện. Tuy nhiên, việc dùng một mô hình pretrained không tự động bảo đảm kết quả tốt hơn.

**Negative transfer** xảy ra khi việc chuyển kiến thức từ nguồn làm hiệu quả trên tác vụ đích kém hơn một phương án không chuyển giao tương ứng. Nguyên nhân có thể là biểu diễn nguồn giữ những đặc trưng không phù hợp, nhấn mạnh tín hiệu giả (spurious features), mã hóa sai cấu trúc nhãn, hoặc tạo điểm khởi tạo và ràng buộc tối ưu khiến mô hình khó thích nghi với dữ liệu đích.

Không phải mọi khác biệt giữa source và target đều dẫn đến negative transfer. Một backbone học trên ảnh tự nhiên vẫn có thể hữu ích cho ảnh y tế dù pixel distribution khác nhau; ngược lại, hai tập ảnh có vẻ giống nhau vẫn có thể cần đặc trưng rất khác nếu mục tiêu dự đoán khác nhau. Cần đánh giá mức độ phù hợp bằng thực nghiệm có baseline, chẩn đoán theo lớp/tầng và kiểm soát dữ liệu.

Bài học thuộc chương **Học chuyển giao** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung nhận diện negative transfer và các dấu hiệu cho thấy biểu diễn từ miền nguồn không phù hợp với miền đích.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa positive transfer, no transfer và negative transfer bằng một baseline đích phù hợp.
2. Phân biệt domain shift với negative transfer.
3. Nhận diện mismatch về modality, task, label space, granularity, thời gian và spurious correlations.
4. Thiết kế thí nghiệm so sánh pretrained initialization với target-only training.
5. Dùng linear probe, k-NN, layer-wise probing và confusion matrix để chẩn đoán biểu diễn.
6. Đọc các dấu hiệu từ feature distribution, representation similarity và gradient conflict.
7. Phân biệt lỗi do biểu diễn nguồn với lỗi do preprocessing, normalization, head hoặc optimization.
8. Chọn layer cần freeze, unfreeze hoặc thay thế.
9. Áp dụng reweighting, adapters, domain adaptation hoặc pretraining khác khi có bằng chứng.
10. Báo cáo kết quả theo class/domain với split không rò rỉ và ngân sách so sánh công bằng.

## 1. Học chuyển giao và biểu diễn nguồn

Một mô hình pretrained thường gồm backbone f_theta_s và head h_psi_s. Backbone ánh xạ dữ liệu đầu vào x thành biểu diễn:

\[
z=f_{\theta_s}(x),
\]

còn head dự đoán target:

\[
\hat y=h_{\psi}(z).
\]

Trong transfer learning, ta thường giữ hoặc khởi tạo từ theta_s, thay head nguồn bằng head phù hợp với target task, rồi chọn một chiến lược huấn luyện:

- **Feature extraction:** đóng băng backbone, chỉ huấn luyện head mới.
- **Partial fine-tuning:** mở một số tầng cuối hoặc một số block.
- **Full fine-tuning:** cập nhật toàn bộ backbone và head.
- **Parameter-efficient tuning:** giữ phần lớn backbone cố định, học adapters, LoRA hoặc prompt parameters tùy kiến trúc.

Mỗi cách có mức độ thích nghi và nguy cơ overfitting khác nhau. Feature extraction kiểm tra trực tiếp biểu diễn pretrained có dùng được cho target hay không; full fine-tuning cho phép thích nghi nhiều hơn nhưng cũng cần đủ dữ liệu và kiểm soát learning rate.

### 1.1. Khi nào transfer được xem là hữu ích?

Giả sử metric M càng cao càng tốt. Có thể định nghĩa:

\[
\Delta_{\mathrm{transfer}}
=
M_{\mathrm{transfer}}-M_{\mathrm{target-only}}.
\]

- \(\Delta_{\mathrm{transfer}}>0\): positive transfer theo metric và protocol đang xét.
- \(\Delta_{\mathrm{transfer}}\approx0\): không có lợi ích rõ ràng.
- \(\Delta_{\mathrm{transfer}}<0\): negative transfer.

Nếu metric là loss/error càng thấp càng tốt, đổi chiều so sánh:

\[
\Delta_{\mathrm{loss}}
=
L_{\mathrm{target-only}}-L_{\mathrm{transfer}}.
\]

Giá trị dương lúc này thể hiện transfer có lợi.

So sánh phải giữ các điều kiện hợp lý tương đương: cùng target split, cùng metric, cùng preprocessing, cùng quy tắc chọn checkpoint và ngân sách tuning/compute đủ công bằng. Một baseline target-only quá yếu hoặc bị giới hạn ngân sách có thể khiến transfer có vẻ tốt giả tạo.

### 1.2. Ba kết quả cần phân biệt

| Kết quả | Ý nghĩa | Diễn giải |
|---|---|---|
| Positive transfer | Nguồn giúp target tốt hơn baseline | Biểu diễn hoặc initialization có ích |
| No measurable transfer | Khác biệt nằm trong độ bất định | Chưa có bằng chứng lợi ích rõ ràng |
| Negative transfer | Transfer kém hơn baseline đích | Nguồn có thể không phù hợp hoặc cách chuyển giao chưa đúng |

Một lần chạy đơn lẻ không đủ để kết luận chắc chắn. Cần nhiều seed hoặc khoảng tin cậy nếu chênh lệch nhỏ so với độ dao động.

## 2. Domain shift không đồng nghĩa negative transfer

Domain shift mô tả khác biệt giữa phân phối nguồn và đích. Negative transfer mô tả hậu quả đối với hiệu quả học trên target. Domain shift có thể tồn tại mà transfer vẫn hữu ích.

### 2.1. Các dạng phân phối khác nhau

Gọi source distribution là P_s(X,Y), target distribution là P_t(X,Y). Một số trường hợp:

- **Covariate shift:** P_s(X) khác P_t(X), nhưng P_s(Y|X) gần tương tự.
- **Label shift:** P_s(Y) khác P_t(Y), trong khi P(X|Y) có thể gần tương tự.
- **Conditional/concept shift:** P_s(Y|X) khác P_t(Y|X).
- **Support shift:** vùng input xuất hiện ở target ít hoặc không có trong source, hoặc ngược lại.
- **Temporal drift:** quan hệ và phân phối thay đổi theo thời gian.
- **Subpopulation shift:** một số nhóm trong target khác nguồn mạnh hơn các nhóm khác.

Các khái niệm này giúp mô tả sự khác biệt dữ liệu; chúng không tự quyết định có negative transfer hay không.

### 2.2. Ví dụ transfer vẫn hữu ích dù domain khác

Một mô hình thị giác pretrained trên ảnh tự nhiên có thể học cạnh, texture và cấu trúc hình dạng. Các đặc trưng này vẫn hỗ trợ nhận diện tổn thương trên ảnh y tế sau fine-tuning, dù màu sắc và texture khác đáng kể.

Nếu target dataset nhỏ, biểu diễn nguồn có thể giúp mô hình cần ít dữ liệu hơn so với khởi tạo ngẫu nhiên. Nhưng phải kiểm tra theo bệnh lý, thiết bị và cơ sở chụp để tránh kết quả trung bình che giấu nhóm bị suy giảm.

### 2.3. Ví dụ domain gần nhưng transfer không tốt

Một mô hình phân loại ảnh sản phẩm pretrained trên catalog có thể dựa mạnh vào watermark, nền studio hoặc góc chụp đặc trưng của nguồn. Target yêu cầu nhận diện lỗi bề mặt trong dây chuyền sản xuất, nơi các tín hiệu đó không còn liên quan. Dù cả hai đều là ảnh sản phẩm, biểu diễn nguồn có thể bỏ qua vết xước nhỏ hoặc coi nền là tín hiệu chính.

Điều quan trọng là quan hệ giữa feature và target task, không chỉ độ giống nhau trực quan của hai dataset.

## 3. Những nguồn gây negative transfer

### 3.1. Mismatch về modality và cấu trúc dữ liệu

Biểu diễn học cho một modality có thể không phù hợp với cấu trúc modality khác:

- Ảnh tự nhiên sang ảnh phổ hồng ngoại hoặc ảnh y tế.
- Âm thanh lời nói sang âm thanh máy móc.
- Văn bản tin tức sang log hệ thống có cú pháp ngắn và nhiều mã định danh.
- Chuỗi thời gian cảm biến sang chuỗi giao dịch có missingness và sampling không đều.
- Graph xã hội sang graph phân tử có node/edge semantics khác.

Một số tầng đầu có thể giữ đặc trưng tổng quát, nhưng tầng sâu thường mã hóa giả định về modality và task nguồn.

### 3.2. Mismatch về mục tiêu học

Hai task có thể dùng cùng input nhưng cần biểu diễn khác nhau:

- Source phân loại đối tượng theo loại; target cần phân biệt lỗi rất nhỏ trong cùng loại.
- Source học nhận dạng danh tính; target cần embedding theo phong cách hoặc trạng thái cảm xúc.
- Source dự báo giá trị trung bình; target cần phát hiện bất thường ở đuôi phân phối.
- Source dự đoán nhãn graph toàn cục; target cần dự đoán thuộc tính ở từng node.

Nếu source objective loại bỏ hoặc bất biến hóa thông tin mà target cần, fine-tuning có thể khó khôi phục.

### 3.3. Mismatch về label space và granularity

Source có thể có nhãn coarse-grained còn target cần nhãn fine-grained. Ví dụ nguồn phân loại “chim”, target phân biệt nhiều loài chim gần nhau. Biểu diễn nguồn có thể gom các khác biệt quan trọng vào cùng một vùng.

Ngược lại, target có thể có nhãn coarse hơn nguồn. Khi đó biểu diễn nguồn quá chi tiết đôi khi vẫn hữu ích, nhưng head và sampling phải gom nhãn đúng cách.

Các vấn đề thường gặp:
- Taxonomy giữa source và target không ánh xạ một-một.
- Một target class tương ứng nhiều source classes.
- Source labels chứa bias địa lý/thiết bị.
- Multi-label target bị ép thành single-label.
- Label definitions thay đổi giữa các phiên bản dataset.

### 3.4. Spurious correlations

Mô hình nguồn có thể học tín hiệu tương quan với nhãn trong source nhưng không ổn định ở target:

- Watermark hoặc logo.
- Màu nền hoặc khung ảnh.
- Thiết bị ghi âm.
- Speaker hoặc accent.
- Tên miền, template hoặc token đặc biệt.
- Device ID hoặc vị trí cảm biến.
- Degree hoặc node ID trong graph.

Khi tương quan đó biến mất hoặc đảo chiều, biểu diễn nguồn có thể làm target prediction sai có hệ thống.

### 3.5. Khác biệt về chất lượng và quy trình thu thập

Source và target có thể khác ở:
- Resolution, compression, blur và noise.
- Sampling rate hoặc codec.
- Tokenization và normalization.
- Missing values và timestamp delay.
- Graph construction, edge direction và node attributes.
- Label noise và annotator policy.

Một pipeline target không đồng bộ với preprocessing của pretrained model có thể tạo ra biểu hiện giống negative transfer. Cần kiểm tra preprocessing trước khi quy lỗi cho biểu diễn.

### 3.6. Temporal leakage và dữ liệu không cùng thời điểm

Nếu source model được huấn luyện trên dữ liệu tương lai so với thời điểm triển khai, hoặc target train/test bị chia ngẫu nhiên qua các thời kỳ có drift, kết quả có thể không phản ánh khả năng transfer trong thực tế.

Với dữ liệu thời gian, phải kiểm tra:
- Thời điểm tạo feature.
- Availability time.
- Thời điểm target xảy ra.
- Phiên bản dữ liệu lịch sử.
- Lịch cập nhật model và retraining.

## 4. Dấu hiệu đầu tiên: pretrained model kém hơn baseline target-only

Đây là dấu hiệu trực tiếp nhất nhưng cần baseline tốt.

### 4.1. Baseline cần có

Nên so ít nhất:

1. **Random initialization:** cùng kiến trúc target model nhưng khởi tạo ngẫu nhiên.
2. **Frozen feature extractor:** backbone pretrained đóng băng, chỉ train head.
3. **Partial fine-tuning:** mở một phần backbone.
4. **Full fine-tuning:** cập nhật toàn backbone.
5. **Target-specific baseline:** một kiến trúc hoặc feature pipeline phù hợp target nếu có.

Nếu pretrained model chỉ kém ở feature extraction nhưng tốt khi fine-tune, biểu diễn nguồn có ích nhưng cần thích nghi. Nếu mọi cách transfer đều kém hơn random initialization sau tuning công bằng, đó là bằng chứng mạnh hơn về mismatch.

### 4.2. So sánh ngân sách công bằng

Không nên so frozen linear probe 5 epoch với target-only model train 200 epoch rồi kết luận chỉ dựa trên metric cuối. Cần báo cả:
- Kết quả ở cùng số epoch/steps.
- Kết quả theo compute budget hoặc tuning budget.
- Learning curves.
- Best validation checkpoint.
- Nhiều random seeds.

Transfer có thể giúp hội tụ nhanh hơn nhưng đạt plateau thấp hơn; hoặc khởi đầu tốt nhưng fine-tuning quá mạnh làm quên kiến thức nguồn. Cần nhìn toàn bộ đường học.

### 4.3. Đánh giá theo nhóm

Một model có thể tăng accuracy toàn cục nhưng gây hại cho nhóm nhỏ. Báo:
- Per-class recall/F1.
- Macro-F1 và balanced accuracy.
- Performance theo domain/site/device.
- Head/tail classes.
- Subgroups có ý nghĩa nghiệp vụ.
- Calibration và error rates nếu xác suất dùng để quyết định.

Negative transfer có thể cục bộ: một số lớp được lợi, một số lớp suy giảm mạnh.

## 5. Dấu hiệu từ linear probe và k-NN

Linear probe là phép thử đơn giản để xem thông tin target có sẵn trong representation hay không.

### 5.1. Linear probe

Quy trình:
1. Chạy target inputs qua frozen source backbone.
2. Lưu feature vectors.
3. Huấn luyện một linear classifier trên target train features.
4. Đánh giá trên target validation/test.
5. So sánh với linear probe trên backbone khác hoặc random features khi cần.

Nếu linear probe trên source representation thấp hơn nhiều so với target-specific representation, source features có thể không tuyến tính tách được target classes. Tuy nhiên, điều này chưa chứng minh biểu diễn hoàn toàn vô dụng; thông tin có thể cần nonlinear head hoặc fine-tuning để khai thác.

### 5.2. k-NN probe

Dùng embedding để tìm K nearest target training examples và dự đoán theo nhãn hàng xóm. k-NN không cần huấn luyện classifier phức tạp, giúp kiểm tra cấu trúc lân cận.

Dấu hiệu không phù hợp:
- Nearest neighbors có nhãn target lẫn lộn.
- Mẫu cùng class nằm xa nhau.
- Mẫu khác class nhưng cùng domain/source artifact lại nằm gần nhau.
- Performance k-NN thấp hơn rõ rệt so với representation target baseline.

Phải chuẩn hóa feature và chọn distance nhất quán. K và temperature/weighting chỉ được chọn bằng validation.

### 5.3. So sánh frozen probe và fine-tuning

| Kết quả | Diễn giải có thể có |
|---|---|
| Frozen probe tốt, fine-tune tốt | Representation nguồn phù hợp; adaptation ổn |
| Frozen probe thấp, fine-tune tăng mạnh | Feature cần thích nghi; nguồn chưa đủ phù hợp ở dạng frozen |
| Frozen probe tốt, fine-tune giảm | Learning rate/regularization hoặc catastrophic forgetting có thể là vấn đề |
| Frozen probe thấp, fine-tune vẫn thấp | Mismatch mạnh, dữ liệu target thiếu hoặc pipeline/head sai |
| Pretrained tốt ở lớp phổ biến, kém ở lớp hiếm | Source bias hoặc coverage không đồng đều |

Đây là chẩn đoán định hướng, không phải quy tắc kết luận tự động.

## 6. Dấu hiệu theo tầng: layer-wise transferability

Không phải mọi tầng của backbone đều chuyển giao tốt như nhau.

Trong nhiều mạng sâu, các tầng đầu học đặc trưng cục bộ/tổng quát hơn; các tầng sâu học đặc trưng gắn với source task. Nhưng quy luật này phụ thuộc kiến trúc, modality và objective, không phải định luật cố định.

### 6.1. Layer-wise linear probes

Có thể lấy activation từ nhiều tầng, huấn luyện một probe riêng trên mỗi tầng và so target performance. Ví dụ:
- Stem/early blocks.
- Middle blocks.
- Late blocks.
- Pooled final representation.

Nếu tầng đầu tốt hơn tầng cuối rõ rệt, source model có thể đã chuyên biệt hóa quá mức cho source task. Có thể thử thay head, mở các tầng phù hợp hoặc dùng multi-layer feature fusion.

### 6.2. Layer freezing experiment

Thiết kế ablation:
- Freeze toàn backbone.
- Freeze early blocks, fine-tune late blocks.
- Fine-tune early blocks, freeze late blocks (khi kiến trúc cho phép).
- Fine-tune toàn bộ với learning rate nhỏ cho backbone.
- Dùng learning rate khác nhau theo tầng.

Theo dõi target validation performance, train/validation gap và độ ổn định. Không chọn layer policy bằng test metric.

### 6.3. Feature geometry

Quan sát:
- Norm và variance của embeddings.
- Khoảng cách intra-class/inter-class.
- Neighborhood purity.
- Cluster overlap.
- Rank/covariance spectrum.
- Feature collapse hoặc nhiều chiều gần hằng số.

Nếu target classes bị trộn trong source feature space, head tuyến tính khó tách. Nếu embedding chủ yếu mã hóa domain/source ID, mô hình có thể dự đoán sai khi domain đổi.

## 7. Dấu hiệu từ phân phối feature và representation similarity

### 7.1. So sánh phân phối source và target features

Có thể dùng:
- Mean/covariance distance.
- Maximum Mean Discrepancy (MMD).
- Wasserstein distance hoặc optimal transport approximation.
- Domain classifier accuracy.
- Feature histogram/embedding visualization.

Các chỉ số này cho biết feature distributions khác nhau, nhưng không chứng minh transfer có hại. Domain classifier phân biệt source/target tốt có thể chỉ ra domain shift; nếu target label geometry vẫn được giữ, transfer vẫn có thể hữu ích.

### 7.2. Domain classifier

Huấn luyện một classifier phân biệt feature đến từ source hay target. Nếu classifier đạt accuracy cao, representation chứa tín hiệu domain rõ rệt.

Cần cẩn thận:
- Source và target có thể khác số lượng hoặc sampling.
- Class composition không cân bằng có thể làm classifier học class prior.
- Split phải tránh cùng entity/recording ở cả train và validation của domain classifier.
- Domain separability không đồng nghĩa task separability.

### 7.3. CKA và representation similarity

Centered Kernel Alignment (CKA) có thể so sánh activation patterns của hai mạng hoặc giữa các layer. Nếu target fine-tuning làm các layer thay đổi mạnh, đó có thể là dấu hiệu model cần thích nghi sâu; nhưng thay đổi lớn không tự động là xấu.

CKA hữu ích để theo dõi layer similarity giữa:
- Source checkpoint.
- Target fine-tuned checkpoint.
- Random-init target model.
- Các checkpoint trong quá trình fine-tuning.

Nên đọc CKA cùng target performance, probe và layer-wise metrics.

### 7.4. Visualization không phải bằng chứng cuối

PCA, t-SNE và UMAP giúp quan sát cụm nhưng có thể làm méo khoảng cách toàn cục hoặc phụ thuộc tham số. Không kết luận negative transfer chỉ từ một hình embedding. Dùng quantitative probes và held-out metrics để xác nhận.

## 8. Dấu hiệu từ optimization: gradient conflict và catastrophic forgetting

Biểu diễn nguồn có thể không chỉ mismatch về feature; objective target còn có thể tạo gradient xung đột với hướng cập nhật duy trì source knowledge.

### 8.1. Gradient conflict

Gọi g_s là gradient từ objective nguồn và g_t là gradient từ objective đích trên cùng tham số. Cosine similarity:

\[
\cos(g_s,g_t)
=
\frac{g_s^\top g_t}
{\|g_s\|_2\|g_t\|_2}.
\]

- Giá trị dương: hai hướng gradient có thành phần đồng thuận.
- Gần 0: gần trực giao.
- Âm: có xung đột theo hướng cập nhật cục bộ.

Nếu không còn source data hoặc source objective, không thể đo trực tiếp g_s trong training thông thường. Có thể dùng proxy tasks, source validation subset được phép hoặc so gradient giữa các target groups. Không diễn giải gradient cosine âm đơn lẻ như bằng chứng chắc chắn negative transfer.

### 8.2. Catastrophic forgetting

Fine-tuning trên target có thể làm giảm mạnh khả năng thực hiện source task. Đây là catastrophic forgetting. Nó không nhất thiết là negative transfer đối với target: nếu target performance tăng và source task không còn quan trọng, forgetting có thể chấp nhận được.

Ngược lại, nếu target performance giảm trong khi source performance cũng giảm, cần kiểm tra learning rate, data quality và optimization instability.

### 8.3. Dấu hiệu optimization thay vì representation mismatch

- Frozen probe tốt nhưng full fine-tune kém: kiểm tra learning rate, weight decay, schedule, batch normalization và catastrophic forgetting.
- Head train tốt nhưng validation kém: overfitting hoặc split mismatch.
- Loss dao động, gradient norm lớn: optimization instability.
- Chỉ một tầng bị gradient quá lớn: learning rate hoặc unfreezing policy không phù hợp.
- BatchNorm statistics lệch mạnh: running mean/variance của source có thể không phù hợp target.

## 9. BatchNorm và preprocessing mismatch

BatchNorm sử dụng running mean/variance từ training distribution để chuẩn hóa activation khi inference. Nếu target distribution khác đáng kể, các thống kê nguồn có thể không còn phù hợp.

### 9.1. Dấu hiệu BatchNorm mismatch

- Frozen backbone kém nhưng cải thiện khi cập nhật running statistics.
- Activation có mean/variance khác lớn giữa source và target.
- Output thay đổi mạnh khi chuyển model train/eval mode.
- Performance thay đổi theo batch composition.
- Target batch nhỏ làm running statistics nhiễu nếu cập nhật không kiểm soát.

### 9.2. Các phương án thử nghiệm

- Giữ BatchNorm ở eval mode và freeze running stats.
- Cập nhật running stats trên target train data.
- Fine-tune affine parameters (gamma/beta) nhưng giữ running stats.
- Thay bằng normalization phù hợp kiến trúc khi có thể.
- So sánh GroupNorm/LayerNorm hoặc domain-specific BN nếu thiết kế model hỗ trợ.

Mọi phương án phải dùng target train data; không dùng test batch để cập nhật running statistics trong protocol đánh giá độc lập.

### 9.3. Kiểm tra preprocessing trước khi đổi backbone

Xác minh:
- Channel order RGB/BGR.
- Pixel range và normalization mean/std.
- Resize/crop policy.
- Sampling rate, tokenization hoặc feature extraction.
- Padding/masking.
- Latent scaling và positional encoding.
- Feature schema và missing-value policy.

Preprocessing sai có thể khiến pretrained model trông như negative transfer dù lỗi nằm ở input pipeline.

## 10. Định lượng mức độ phù hợp giữa source và target

Không có một con số “transferability” phổ quát. Có thể xây bộ diagnostics gồm nhiều phép đo độc lập.

| Diagnostic | Câu hỏi trả lời | Giới hạn |
|---|---|---|
| Frozen linear probe | Target label có tuyến tính tách được từ feature không? | Có thể bỏ sót quan hệ phi tuyến |
| k-NN accuracy/purity | Neighborhood có cùng target labels không? | Nhạy với distance, K và density |
| Layer-wise probe | Tầng nào chuyển giao tốt? | Probe capacity ảnh hưởng kết quả |
| Domain classifier | Feature có chứa tín hiệu domain không? | Domain separability không đồng nghĩa task failure |
| MMD/Wasserstein | Feature distributions lệch bao nhiêu? | Không trực tiếp đo task utility |
| CKA | Activation geometry thay đổi ra sao? | Similarity không phải performance |
| Gradient cosine | Objective có hướng cập nhật xung đột không? | Cần objective/gradient đo được và cùng tham số |
| Per-class/domain metrics | Nhóm nào bị ảnh hưởng? | Cần đủ support và split đáng tin |
| Nearest-neighbor audit | Mẫu gần nhau có đúng quan hệ không? | Cần review/metadata |
| BN activation stats | Running statistics có lệch không? | Không chỉ ra mọi nguyên nhân mismatch |

Nên dùng một bộ nhỏ các diagnostics phù hợp task, không cần chạy mọi metric cho mọi dự án.

## 11. Xử lý khi phát hiện negative transfer

Không có một cách sửa duy nhất. Chọn can thiệp dựa trên bằng chứng.

### 11.1. Thay hoặc chọn source checkpoint khác

Nếu source representation quá chuyên biệt hoặc không chứa thông tin target cần, thử:
- Pretrained model từ domain gần hơn.
- Self-supervised checkpoint trên dữ liệu không nhãn gần target.
- Backbone đa miền hoặc đa nhiệm.
- Model nhỏ hơn nhưng có inductive bias phù hợp.
- Pretraining trên dữ liệu cùng modality và acquisition process.

Chọn checkpoint dựa trên validation, không chỉ tên model hoặc benchmark công bố.

### 11.2. Freeze/unfreeze theo tầng

- Frozen backbone: giảm số tham số cần học, phù hợp khi target data ít và representation đã tốt.
- Unfreeze late blocks: thích nghi feature cấp cao.
- Unfreeze middle/early blocks: cần khi mismatch nằm ở low-level features.
- Full fine-tuning: linh hoạt nhất nhưng dễ overfit/forget nếu target nhỏ.

Dùng learning rate nhỏ hơn cho pretrained backbone so với head mới là một baseline phổ biến. Có thể áp dụng discriminative learning rates theo tầng.

### 11.3. Adapters và parameter-efficient tuning

Adapters/LoRA thêm hoặc cập nhật một lượng tham số nhỏ, giúp model thích nghi mà giữ phần lớn pretrained weights. Chúng hữu ích khi:
- Backbone lớn.
- Cần nhiều target domains.
- Muốn giữ source representation dùng lại.
- Target data hạn chế.

Tuy nhiên, adapter không tự sửa được source feature thiếu thông tin hoặc label mismatch. Nếu target cần đặc trưng đã bị loại bỏ hoàn toàn, adapter nhỏ có thể không đủ.

### 11.4. Reweighting và sampling theo target

Nếu source-target mismatch tập trung ở một số nhóm, có thể:
- Reweight samples theo domain/condition.
- Oversample target subgroups bị thiếu.
- Dùng class-balanced sampling.
- Giảm ảnh hưởng của source-specific examples.
- Dùng importance weighting khi giả định và density ratio được kiểm tra.

Không reweight chỉ để tăng metric validation tổng hợp nếu làm suy giảm nhóm quan trọng khác. Báo per-group outcomes và trọng số được dùng.

### 11.5. Domain adaptation và feature alignment

Một số phương pháp:
- Domain-adversarial training.
- MMD/covariance alignment.
- CORAL.
- Feature normalization.
- Pseudo-labeling có confidence control.
- Self-training hoặc consistency regularization.

Alignment có thể giúp giảm domain discrepancy nhưng cũng có thể xóa thông tin label-discriminative nếu source/target class-conditional distributions khác nhau. Không ép hai phân phối trùng hoàn toàn khi nhãn hoặc semantics không tương thích.

### 11.6. Thay head và label mapping

Nếu mismatch nằm ở label space:
- Xây mapping source-target taxonomy.
- Thay classifier head.
- Dùng multi-label/multi-task head.
- Dùng hierarchical loss hoặc metric learning.
- Giữ unknown/out-of-distribution class nếu target có nhãn mới.

Không cố tái sử dụng source classifier head khi class definitions khác mà không có mapping rõ.

### 11.7. Khi nào nên bỏ transfer?

Cân nhắc target-only training hoặc source khác nếu:
- Frozen probes liên tục kém.
- Fine-tuning có kiểm soát vẫn thấp hơn baseline.
- Các tầng cần cho target không mang thông tin cần thiết.
- Source bias gây lỗi có hệ thống trên target subgroups.
- Pretraining làm tăng compute/tuning nhưng không cải thiện kết quả.
- Không thể đáp ứng yêu cầu an toàn/robustness với biểu diễn nguồn.

Quyết định nên dựa trên target validation, uncertainty và chi phí triển khai, không phải mặc định rằng pretrained luôn tốt hơn.

## 12. PyTorch: so sánh frozen probe và fine-tuning

Ví dụ dưới đây minh họa cách đóng băng backbone pretrained và thay classifier head. Backbone được giả định trả feature vector [B,D], còn num_classes là số lớp target.

~~~python
import torch
import torch.nn as nn

class TransferClassifier(nn.Module):
    def __init__(self, backbone, feature_dim, num_classes):
        super().__init__()
        self.backbone = backbone
        self.head = nn.Linear(feature_dim, num_classes)

    def forward(self, x):
        features = self.backbone(x)
        return self.head(features)

def freeze_backbone(model):
    for parameter in model.backbone.parameters():
        parameter.requires_grad = False

def unfreeze_last_block(model, block):
    for parameter in block.parameters():
        parameter.requires_grad = True

model = TransferClassifier(
    backbone=pretrained_backbone,
    feature_dim=feature_dim,
    num_classes=num_target_classes,
)

freeze_backbone(model)

optimizer = torch.optim.AdamW(
    model.head.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)
~~~

Khi backbone đóng băng, có thể tính feature dưới torch.no_grad() để tiết kiệm memory. Nếu backbone có BatchNorm/Dropout, cần quyết định rõ model mode. model.eval() giữ BatchNorm running statistics và tắt dropout; nhưng head vẫn có thể được train bằng cách đặt head ở train mode riêng. Một lựa chọn khác là giữ backbone ở eval trong mỗi training epoch và head ở train.

### 12.1. Training loop cho frozen backbone

~~~python
import torch.nn.functional as F

for epoch in range(num_epochs):
    model.train()
    model.backbone.eval()

    for images, labels in train_loader:
        images = images.to(device)
        labels = labels.to(device)

        optimizer.zero_grad(set_to_none=True)

        with torch.no_grad():
            features = model.backbone(images)

        logits = model.head(features)
        loss = F.cross_entropy(logits, labels)

        loss.backward()
        optimizer.step()
~~~

Loop này giả định model.head không có dropout hoặc normalization cần train/eval mode khác; nếu có, có thể đặt model.head.train() rõ ràng. Khi fine-tune, bỏ no_grad(), unfreeze các tầng đã chọn và tạo optimizer với learning rate riêng cho backbone/head.

### 12.2. Differential learning rates

~~~python
optimizer = torch.optim.AdamW(
    [
        {"params": model.backbone.parameters(), "lr": 1e-5},
        {"params": model.head.parameters(), "lr": 1e-3},
    ],
    weight_decay=1e-4,
)
~~~

Đây là ví dụ về learning rate thấp hơn cho backbone pretrained. Các giá trị thực tế cần chọn bằng validation và phụ thuộc optimizer, batch size, model size và target data.

## 13. PyTorch: layer-wise linear probe

Có thể đóng băng backbone, lấy features từ một layer rồi train probe tuyến tính. Ví dụ API forward_features là placeholder tùy kiến trúc:

~~~python
@torch.no_grad()
def extract_target_features(backbone, loader, device):
    backbone.eval()
    all_features = []
    all_labels = []

    for images, labels in loader:
        images = images.to(device)
        features = backbone.forward_features(images)
        features = features.flatten(start_dim=1)

        all_features.append(features.cpu())
        all_labels.append(labels.cpu())

    return (
        torch.cat(all_features, dim=0),
        torch.cat(all_labels, dim=0),
    )
~~~

Nếu backbone có nhiều stage, viết hook hoặc phương thức trả về activation của từng stage, rồi huấn luyện probe riêng. Khi so sánh layer, dùng cùng split, cùng probe capacity, optimizer và tuning budget.

Không fit dimensionality reduction hoặc feature normalization trên toàn bộ target data; fit trên target train features rồi áp dụng cho validation/test.

## 14. Phân tích feature geometry và domain shift

Ví dụ tính mean/covariance distance hoặc MMD có thể giúp mô tả sự khác biệt giữa source và target embeddings. Các thống kê này nên được tính từ split được phép và không thay thế task metrics.

~~~python
import torch

def feature_mean_covariance(features):
    features = features.float()
    mean = features.mean(dim=0)
    centered = features - mean
    covariance = centered.T @ centered / max(features.size(0) - 1, 1)
    return mean, covariance

def linear_mmd2(source_features, target_features):
    # Linear-kernel MMD^2: squared distance between feature means.
    source_mean = source_features.float().mean(dim=0)
    target_mean = target_features.float().mean(dim=0)
    return ((source_mean - target_mean) ** 2).sum()
~~~

Linear-kernel MMD ở đây chỉ so mean embeddings; nó không phát hiện mọi khác biệt về covariance hoặc multi-modal structure. Khi dùng RBF kernel hoặc Wasserstein distance, cần mô tả kernel/estimator và chi phí tính toán.

## 15. Quy trình chẩn đoán có hệ thống

Khi pretrained model kém hơn kỳ vọng, thực hiện theo thứ tự:

1. **Xác minh pipeline:** preprocessing, label mapping, input shape, normalization, checkpoint và output head.
2. **Kiểm tra split:** source/target entities, duplicate, thời gian và leakage.
3. **Thiết lập baseline:** random initialization hoặc target-specific baseline với ngân sách hợp lý.
4. **Đo frozen probe:** linear probe/k-NN trên source representation.
5. **Đo theo tầng:** xác định layer nào có thông tin target hữu ích.
6. **Fine-tune có kiểm soát:** partial/full fine-tuning, learning rate theo tầng.
7. **Phân tích nhóm:** per-class, per-domain, subgroup và error slices.
8. **Kiểm tra feature/optimization:** distribution shift, BatchNorm, gradient và forgetting.
9. **Thử can thiệp:** checkpoint khác, adapters, reweighting hoặc domain adaptation.
10. **Chọn trên validation:** khóa test trước khi so sánh cuối.
11. **Đánh giá uncertainty:** nhiều seeds, confidence intervals và support theo nhóm.
12. **Ghi quyết định:** giữ transfer, thay nguồn hoặc dùng target-only; nêu bằng chứng và giới hạn.

### 15.1. Cây quyết định chẩn đoán

~~~text
Pretrained target score thấp
          |
          v
Kiểm tra preprocessing / label mapping / split
          |
          +---- Có lỗi? ----> Sửa pipeline và đánh giá lại
          |
          v
Frozen linear probe có tốt?
          |
       +--+--+
       |     |
      Có    Không
       |     |
       v     v
Fine-tune  Layer-wise probe
có giảm?   + domain/label audit
       |     |
   +---+     +---- Layer đầu tốt?
   |                |
  Có               v
   |         Mismatch ở tầng sâu?
   v                |
Kiểm tra LR,        v
BN, forgetting   Partial fine-tune,
                 adapter hoặc head mới
                      |
                      v
           Vẫn kém target-only?
                      |
                 Cân nhắc nguồn
                 khác / target-only
~~~

Cây quyết định giúp sắp xếp kiểm tra; không thay thế phân tích nguyên nhân và ablation.

## 16. Thiết kế benchmark negative transfer

Một benchmark đáng tin phải trả lời: mô hình chuyển giao có tốt hơn baseline đích hay không, ở nhóm nào, dưới ngân sách nào và với độ bất định bao nhiêu?

### 16.1. Các cấu hình nên so sánh

| Cấu hình | Khởi tạo | Trainable parameters | Câu hỏi |
|---|---|---|---|
| Target-only | Random | Toàn model | Baseline không transfer |
| Frozen probe | Source pretrained | Head | Feature nguồn dùng trực tiếp được không? |
| Partial fine-tune | Source pretrained | Head + một số blocks | Thích nghi một phần có đủ không? |
| Full fine-tune | Source pretrained | Toàn model | Thích nghi đầy đủ có cải thiện không? |
| Adapter/LoRA | Source pretrained | Adapter + head | Có thể thích nghi tiết kiệm tham số không? |
| Alternative source | Checkpoint khác | Cùng policy fine-tune | Nguồn khác có phù hợp hơn không? |

### 16.2. Kiểm soát thực nghiệm

Giữ cố định:
- Target train/validation/test split.
- Input preprocessing và augmentation.
- Label mapping.
- Evaluation metric.
- Quy tắc checkpoint selection.
- Số seed hoặc cách ước lượng uncertainty.

Báo rõ khác biệt về compute, số trainable parameters và tuning budget. Frozen probe vốn rẻ hơn full fine-tune; điều đó là một lợi thế vận hành nhưng không nên xem là so sánh cùng compute nếu câu hỏi nghiên cứu là hiệu năng tối đa.

### 16.3. Metrics

Chọn metric theo task:
- Classification: accuracy, macro-F1, balanced accuracy, AUROC/PR-AUC.
- Regression: MAE, RMSE, R².
- Retrieval/metric learning: Recall@K, mAP, NDCG.
- Detection/segmentation: mAP, IoU, Dice.
- Forecasting: MAE/RMSE theo horizon và backtest temporal.

Báo per-class/per-domain metrics và calibration nếu output probability dùng cho quyết định.

### 16.4. Độ bất định và effect size

Nếu có nhiều seed, báo mean/std hoặc confidence interval. Chênh lệch nhỏ hơn độ dao động có thể chưa đủ bằng chứng về negative transfer.

Với metric higher-is-better, có thể báo:

\[
\Delta=M_{\mathrm{transfer}}-M_{\mathrm{target-only}}.
\]

Ngoài effect size, báo support theo class/domain, số lần chạy và cách tính CI. Nếu các runs dùng cùng split/seed pair, có thể phân tích paired differences để giảm variance.

## 17. Ví dụ thực tế theo modality

### 17.1. Computer vision

Source: ImageNet classification. Target: phát hiện vết nứt rất nhỏ trên bề mặt kim loại.

Dấu hiệu:
- Frozen feature probe không phân biệt được vết nứt với texture nền.
- Tầng cuối chú trọng object semantics hơn chi tiết biên nhỏ.
- Fine-tune chỉ head không cải thiện.
- Per-class recall thấp với lỗi hiếm.

Hướng thử:
- Probe các tầng sớm/trung gian.
- Fine-tune block phù hợp với learning rate nhỏ.
- Tăng resolution hoặc thay stem/patch embedding.
- Dùng target-domain self-supervised pretraining.
- Đánh giá theo loại lỗi và dây chuyền.

### 17.2. Audio

Source: speech recognition. Target: phân loại tiếng động máy móc.

Dấu hiệu:
- Representation nhấn mạnh phonetic content và speaker cues.
- Feature pooling loại bỏ transient events ngắn.
- Domain classifier dễ phân biệt microphone/source.
- Performance giảm mạnh theo thiết bị ghi âm.

Hướng thử:
- Dùng audio pretraining trên environmental sounds.
- Kiểm tra spectrogram parameters, sample rate và normalization.
- Probe các tầng thời gian khác nhau.
- Group split theo thiết bị/recording session.

### 17.3. NLP

Source: văn bản tin tức. Target: log vận hành và mã lỗi.

Dấu hiệu:
- Tokenization phân mảnh mã định danh.
- Pretraining ít gặp cú pháp key-value và chuỗi ngắn.
- Model dựa vào từ tự nhiên phổ biến thay vì cấu trúc log.
- Rare error codes có recall thấp.

Hướng thử:
- Domain-adaptive pretraining trên log train không nhãn.
- Kiểm tra tokenizer/vocabulary và special tokens.
- Dùng structured features kết hợp text encoder.
- Split theo hệ thống/phiên bản/time.

### 17.4. Time series

Source: cảm biến nhiệt độ lấy mẫu đều. Target: dữ liệu giao dịch bất thường với sampling không đều.

Dấu hiệu:
- Model giả định khoảng cách bước thời gian cố định.
- Missingness và availability delay không được mã hóa.
- Feature normalization che mất mức tuyệt đối quan trọng.
- Performance giảm khi đổi site hoặc giai đoạn.

Hướng thử:
- Thêm time-gap/missingness features.
- Kiểm tra event time và availability time.
- Fine-tune normalization và temporal embeddings.
- Temporal split và đánh giá theo horizon/site.

### 17.5. Graph

Source: graph xã hội. Target: graph phân tử.

Dấu hiệu:
- Node/edge semantics khác hoàn toàn.
- Degree-based features không còn ý nghĩa.
- Message-passing depth và aggregation không phù hợp.
- Pretrained embedding dựa vào ID hoặc topology-specific patterns.

Hướng thử:
- Dùng molecular graph pretraining.
- Thay node/edge encoders.
- Kiểm tra feature schema và edge direction.
- Probe theo atom/bond/graph-level tasks.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi mọi domain shift là negative transfer | Kết luận sai về tính hữu ích của pretrained model | Đo target performance so với baseline đích. |
| So pretrained với target-only không cùng split | Chênh lệch do dữ liệu thay vì transfer | Dùng cùng target split và protocol. |
| Chỉ so một checkpoint/seed | Bị ảnh hưởng bởi variance | Chạy nhiều seeds hoặc báo uncertainty. |
| Dùng source classifier head cho target labels khác | Label mapping sai | Thay head và xác minh taxonomy. |
| Chỉ đánh giá metric trung bình | Che giấu nhóm bị negative transfer | Báo per-class/domain/subgroup metrics. |
| Chỉ dùng FID/MMD để kết luận feature không phù hợp | Distribution gap không phản ánh task utility | Kết hợp probe và task metrics. |
| Fine-tune toàn bộ ngay trên target nhỏ | Overfitting/catastrophic forgetting | Bắt đầu frozen/partial và so learning curves. |
| Freeze BatchNorm không đúng | Running stats mismatch | Thử eval/frozen stats và target-stat adaptation có kiểm soát. |
| Dùng test để chọn layer hoặc checkpoint | Test leakage | Chọn bằng validation, khóa test. |
| Thay nhiều yếu tố cùng lúc | Không biết can thiệp nào có tác dụng | Ablation từng yếu tố. |
| Coi gradient cosine âm là bằng chứng cuối | Bỏ qua noise và objective mismatch | Đọc cùng performance, probes và nhiều batches. |
| Căn chỉnh domain quá mạnh | Xóa thông tin phân biệt target labels | Kiểm tra class-conditional alignment và task metrics. |
| Dùng pseudo-label không kiểm soát | Khuếch đại lỗi/confirmation bias | Confidence filtering và audit. |
| Không kiểm tra preprocessing | Nhầm pipeline bug thành representation mismatch | Xác minh input conventions trước. |

## 19. Bài tập tự luyện

**Bài 1 — Định nghĩa negative transfer.** Một target classifier dùng pretrained backbone đạt macro-F1 0,71; cùng kiến trúc random initialization đạt 0,76 trên cùng test protocol. Hãy tính chênh lệch transfer theo metric higher-is-better và nêu hai điều cần kiểm tra trước khi kết luận.

**Bài 2 — Domain shift.** Một model pretrained trên ảnh tự nhiên được dùng cho ảnh X-quang. Feature distributions khác rõ rệt nhưng frozen probe vẫn tốt hơn target-only baseline. Đây có phải negative transfer không? Giải thích.

**Bài 3 — Layer-wise transfer.** Linear probe trên early blocks đạt 0,82, middle blocks 0,85 và final layer 0,61 macro-F1. Đề xuất hai cấu hình fine-tuning và một phép kiểm tra bổ sung.

**Bài 4 — Label granularity.** Source phân loại “xe hơi/xe tải”, target cần nhận diện từng model xe trong cùng loại. Vì sao source representation có thể gây negative transfer? Cần điều chỉnh dữ liệu/loss/head thế nào?

**Bài 5 — Spurious feature.** Model nguồn dựa vào watermark ở góc ảnh. Target không có watermark. Hãy nêu các dấu hiệu nhận biết và thiết kế một kiểm tra counterfactual/ablation.

**Bài 6 — BatchNorm.** Frozen backbone kém, nhưng kết quả cải thiện khi cập nhật running statistics trên target train data. Điều này gợi ý mismatch nào? Làm thế nào tránh dùng test data để cập nhật statistics?

**Bài 7 — Optimization hay representation?** Frozen linear probe tốt nhưng full fine-tuning giảm validation performance. Hãy liệt kê các nguyên nhân optimization có thể có và cách kiểm tra.

**Bài 8 — Thiết kế benchmark.** Bạn chuyển một audio encoder pretrained trên speech sang phân loại tiếng máy móc. Hãy thiết kế baseline, frozen/partial/full fine-tuning, feature probes, split theo recording/device, metric theo class và các thử nghiệm xác định negative transfer.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(\Delta=0,71-0,76=-0,05\), tức transfer kém hơn 5 điểm phần trăm macro-F1. Kiểm tra cùng split/seed/budget, preprocessing, label mapping, checkpoint selection và độ bất định qua nhiều runs.
2. Không. Domain shift có thể tồn tại nhưng transfer vẫn positive vì target performance cao hơn baseline. Cần xác minh protocol và đánh giá theo subgroup.
3. Thử freeze early/middle và fine-tune late blocks; hoặc dùng multi-layer features với head target. Kiểm tra per-class metrics, k-NN neighborhood purity hoặc feature similarity để xác định lớp nào bị trộn.
4. Source objective có thể bất biến hóa khác biệt giữa các model cùng loại xe. Thay target head, dùng fine-grained labels, metric learning/contrastive objective và kiểm tra source-target taxonomy.
5. So sánh prediction khi giữ nguyên ảnh nhưng xóa/che watermark; đo performance theo watermark/no-watermark và kiểm tra saliency/nearest neighbors. Nếu dự đoán đổi mạnh do watermark, đó là dấu hiệu reliance vào spurious cue.
6. Gợi ý running mean/variance nguồn không khớp target. Chỉ cập nhật trên target train (hoặc train+unlabeled adaptation split được định nghĩa trước), giữ validation/test độc lập và không cập nhật ở inference nếu protocol không cho phép.
7. Learning rate quá cao, weight decay, optimizer/scheduler, batch size, BN mode, dropout, catastrophic forgetting hoặc checkpoint selection. Thử differential LR, partial unfreeze, gradient norms và learning curves.
8. So target-only random baseline với frozen linear probe, k-NN, partial/full fine-tuning và alternative audio checkpoint; group split theo recording/session/device; kiểm tra sample rate, spectrogram, normalization; probe các tầng; báo macro-F1, balanced accuracy, per-class recall và performance theo device; nhiều seeds, validation selection và test holdout cuối.

</details>

## Ghi nhớ khi áp dụng

- Negative transfer là kết quả target kém hơn baseline không transfer tương ứng; domain shift tự nó chưa đủ để kết luận.
- So sánh pretrained và target-only trên cùng split, metric, preprocessing và quy tắc chọn checkpoint.
- Frozen linear probe/k-NN kiểm tra thông tin target có sẵn trong representation; layer-wise probes chỉ ra tầng nào phù hợp.
- Feature distribution distance và domain classifier đo khác biệt domain, không trực tiếp đo task utility.
- Per-class/domain metrics phát hiện negative transfer cục bộ bị che bởi điểm trung bình.
- Kiểm tra label mapping, granularity, spurious correlations, BatchNorm và preprocessing trước khi thay backbone.
- Frozen, partial, full fine-tuning và adapters là các mức thích nghi cần so sánh có kiểm soát.
- Domain alignment có thể giúp nhưng cũng có thể xóa thông tin target-discriminative nếu class-conditional semantics khác.
- Dùng validation để chọn nguồn, layer, learning rate và adaptation strategy; khóa test cho đánh giá cuối.
- Báo nhiều seeds, uncertainty, trainable parameters, compute budget và split manifest để kết luận có thể tái lập.
