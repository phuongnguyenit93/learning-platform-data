# Hard parameter sharing và soft parameter sharing

## 1. Hai cách chia sẻ kiến thức giữa nhiều tác vụ

Học đa nhiệm (multi-task learning, MTL) huấn luyện một mô hình hoặc một nhóm mô hình để giải quyết nhiều tác vụ có liên quan. Ví dụ, một hệ thống thị giác máy tính có thể đồng thời phân loại loại phương tiện, phát hiện đối tượng và ước lượng hướng di chuyển; một mô hình ngôn ngữ có thể dự đoán chủ đề, cảm xúc và ý định của câu; một mô hình chuỗi thời gian có thể dự báo nhiều biến mục tiêu.

Một quyết định kiến trúc quan trọng là **tham số nào được chia sẻ giữa các tác vụ**. Hai lựa chọn nền tảng:

- **Hard parameter sharing:** nhiều tác vụ dùng chung một phần mạng, thường là backbone hoặc các tầng đầu; mỗi tác vụ có head riêng.
- **Soft parameter sharing:** mỗi tác vụ có mạng hoặc nhánh tham số riêng; các mạng được khuyến khích gần nhau bằng regularization hoặc cơ chế trao đổi thông tin.

Hard sharing tiết kiệm tham số và buộc các tác vụ học biểu diễn chung. Soft sharing linh hoạt hơn khi các tác vụ cần feature khác nhau, nhưng tốn bộ nhớ và cần điều chỉnh mức liên kết giữa các nhánh. Không có phương án tốt nhất cho mọi bài toán: nếu tác vụ ít liên quan, chia sẻ quá nhiều có thể gây negative transfer; nếu tác vụ liên quan chặt chẽ, chia sẻ quá ít có thể bỏ lỡ lợi ích học chung.

Trong chương **Học đa nhiệm** của module **AI_DEEP_LEARNING**, bài học này tập trung vào hard parameter sharing và soft parameter sharing. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Chia sẻ tham số là một giả định về mức độ liên quan giữa các tác vụ. Cần kiểm chứng giả định đó bằng kết quả theo từng task, độ ổn định huấn luyện và chi phí vận hành.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả kiến trúc hard parameter sharing và soft parameter sharing.
- Viết objective MTL với loss riêng và trọng số cho từng task.
- Giải thích khi nào chia sẻ giúp tổng quát hóa và khi nào gây negative transfer.
- Phân biệt chia sẻ tham số, chia sẻ biểu diễn và chia sẻ gradient.
- Hiểu regularization giữa các nhánh, cross-stitch units và hybrid sharing.
- Nhận biết task imbalance và gradient conflict.
- Xây dựng ví dụ PyTorch cho hard sharing, soft sharing và cross-stitch.
- Thiết kế thí nghiệm so sánh với single-task baselines và đánh giá theo từng task.

## 2. Thiết lập bài toán học đa nhiệm

### 2.1. Nhiều tác vụ trên cùng dữ liệu

Giả sử có \(K\) tác vụ. Tác vụ \(k\) có input \(x\), target \(y^{(k)}\), mô hình dự đoán \(f_k(x;\Theta)\) và loss:

\[
\mathcal L_k(\Theta)=
\mathbb E_{(x,y^{(k)})\sim\mathcal D_k}
\left[\ell_k(f_k(x;\Theta),y^{(k)})\right].
\]

Các tác vụ có thể dùng chung input nhưng target khác nhau. Ví dụ một ảnh có nhãn lớp, bounding boxes và segmentation mask. Chúng cũng có thể có tập dữ liệu riêng, chẳng hạn một task dùng ảnh ngày và task khác dùng ảnh đêm.

### 2.2. Nhiều tác vụ với dữ liệu không đồng nhất

Không phải mọi task đều có cùng input schema. Một hệ thống có thể kết hợp văn bản, ảnh và metadata; khi đó thường cần encoder/stem riêng cho từng modality trước khi chia sẻ ở một không gian biểu diễn chung. Chỉ có thể dùng chung một tầng nếu tensor shape, semantics và cách mã hóa tương thích.

### 2.3. Objective tổng quát

MTL thường tối ưu tổng có trọng số:

\[
\boxed{
\mathcal L_{\mathrm{MTL}}(\Theta)
=\sum_{k=1}^{K}w_k\mathcal L_k(\Theta)
+\lambda\mathcal R(\Theta).
}
\]

Trong đó:

- \(\mathcal L_k\): loss của tác vụ \(k\).
- \(w_k\ge0\): trọng số tác vụ.
- \(\mathcal R\): regularization bổ sung.
- \(\lambda\): hệ số điều chỉnh regularization.

Với hard sharing, \(\Theta\) chứa shared parameters và task-specific heads. Với soft sharing, \(\Theta\) chứa các mạng riêng và regularization liên kết tham số/biểu diễn giữa chúng.

### 2.4. Các loss khác nhau

Các task có thể dùng objective khác nhau:

| Tác vụ | Output thường gặp | Loss ví dụ |
| --- | --- | --- |
| Binary classification | Một logit | BCEWithLogits |
| Multiclass classification | \(C\) logits | Cross-entropy |
| Multilabel classification | \(C\) logits độc lập | BCEWithLogits |
| Regression | Giá trị liên tục | MSE, MAE, Huber |
| Object detection | Class logits + box coordinates | Classification + box regression |
| Segmentation | Logits theo pixel | Cross-entropy, Dice hoặc kết hợp |

Không nên cộng trực tiếp các loss mà không xem scale, reduction và ý nghĩa của chúng. Ví dụ, detection loss có thể gồm nhiều thành phần và có scale khác classification loss.

### 2.5. Nhãn thiếu và task sampling

Một mẫu có thể chỉ có nhãn cho một số tác vụ. Khi đó, loss của task chỉ được tính trên phần mẫu có nhãn hợp lệ:

\[
\mathcal L_k=
\frac{1}{|\mathcal B_k|}
\sum_{i\in\mathcal B_k}
\ell_k(\hat y_i^{(k)},y_i^{(k)}),
\]

với \(\mathcal B_k\) là tập mẫu trong batch có nhãn task \(k\). Nếu một task không có nhãn trong batch, bỏ task đó khỏi tổng loss của batch thay vì chia cho 0.

Khi mỗi task có dataset riêng, có thể lấy batch riêng theo task và luân phiên hoặc phối hợp cập nhật. Cần ghi rõ sampling schedule vì task xuất hiện thường xuyên hơn có thể chi phối shared trunk.

## 3. Hard parameter sharing

### 3.1. Kiến trúc

Hard sharing dùng một backbone chung \(g_{\theta_s}\) để tạo representation:

\[
z=g_{\theta_s}(x).
\]

Mỗi tác vụ có head riêng:

\[
\hat y^{(k)}=h_{\theta_k}(z).
\]

Tổng tham số:

\[
\Theta=\{\theta_s,\theta_1,\ldots,\theta_K\}.
\]

Sơ đồ:

```text
                 Input x
                    |
             Shared backbone
                    |
              Representation z
          _________|___________
         |         |           |
      Head 1    Head 2      Head K
         |         |           |
      Task 1    Task 2      Task K
```

Backbone nhận gradient từ tất cả tác vụ có loss trong batch. Head riêng học cách diễn giải representation chung theo mục tiêu tương ứng.

### 3.2. Objective

\[
\boxed{
\mathcal L_{\mathrm{hard}}
=\sum_{k=1}^{K}w_k
\mathcal L_k(h_{\theta_k}(g_{\theta_s}(x)),y^{(k)})
+\lambda\|\Theta\|_2^2.
}
\]

Trong đó regularization L2 là tùy chọn; cơ chế hard sharing chính là dùng chung cùng một tập \(\theta_s\), không phải penalty kéo các bản sao tham số lại gần nhau.

### 3.3. Vì sao hard sharing có thể cải thiện tổng quát hóa?

- Các tác vụ liên quan cung cấp tín hiệu giám sát bổ sung cho shared backbone.
- Mô hình có ít tham số hơn so với K mạng hoàn toàn độc lập.
- Shared representation buộc mô hình học đặc trưng có ích cho nhiều mục tiêu.
- Nhiều task có thể đóng vai trò regularizer cho nhau, giảm overfitting vào một nhãn cụ thể.

Ví dụ, phân loại loại xe và ước lượng bounding box cùng cần feature về hình dạng và biên đối tượng. Huấn luyện đồng thời có thể giúp backbone học feature hình học phong phú hơn.

### 3.4. Hạn chế

- Các task phải dùng chung representation, dù nhu cầu feature có thể khác nhau.
- Gradient từ task này có thể làm giảm hiệu quả task khác.
- Task có nhiều mẫu hoặc loss lớn có thể chi phối backbone.
- Khi một task có dữ liệu nhiễu, gradient của nó có thể làm hại các task còn lại.
- Nếu input modalities khác nhau, cần thêm stem riêng trước shared layers.

### 3.5. Khi nào hard sharing phù hợp?

Hard sharing thường là baseline tốt khi các task có input cùng modality hoặc có thể ánh xạ về representation chung; các task có quan hệ ngữ nghĩa hoặc cấu trúc feature đáng kể; muốn tiết kiệm tham số, bộ nhớ và chi phí inference; có đủ dữ liệu đa nhiệm để shared backbone nhận tín hiệu cân bằng; và mức negative transfer đo được thấp hoặc có thể kiểm soát.

## 4. Soft parameter sharing

### 4.1. Kiến trúc

Soft sharing giữ một mạng riêng cho mỗi task:

\[
z_k=g_{\theta_k}(x),\qquad
\hat y^{(k)}=h_{\phi_k}(z_k).
\]

Các mạng có thể có kiến trúc giống nhau nhưng tham số độc lập. Một regularizer khuyến khích các phần tương ứng gần nhau:

\[
\boxed{
\mathcal L_{\mathrm{soft}}
=\sum_{k=1}^{K}w_k\mathcal L_k
+\lambda\sum_{i<j}
\|\theta_i-\theta_j\|_2^2.
}
\]

Ở đây \(\theta_k\) có thể là toàn bộ backbone hoặc chỉ một nhóm layers được chọn. Task heads thường giữ riêng vì output spaces có thể khác.

Sơ đồ:

```text
             Input x
          _____|_____
         |     |     |
      Network 1 ... Network K
         |           |
      Head 1       Head K
         |           |
      Task 1       Task K
         \           /
          Parameter/feature
             regularization
```

### 4.2. Regularization theo tham số

Với hai task:

\[
\mathcal R_{\mathrm{param}}
=\|\theta_1-\theta_2\|_2^2.
\]

Khi \(\lambda\) tăng, hai mạng bị kéo gần nhau hơn. Khi \(\lambda=0\), các mạng được huấn luyện độc lập (trừ khi có chia sẻ khác). Khi \(\lambda\) rất lớn, nghiệm có xu hướng gần hard sharing về tham số, nhưng không hoàn toàn tương đương về kiến trúc, optimizer state hoặc cách gradient được áp dụng.

Với K task, có thể tính penalty trên mọi cặp:

\[
\mathcal R_{\mathrm{pair}}
=\sum_{i<j}\|\theta_i-\theta_j\|_2^2.
\]

Hoặc chỉ liên kết những task có quan hệ phù hợp, dùng task graph với cạnh có trọng số:

\[
\mathcal R_{\mathrm{graph}}
=\sum_{(i,j)\in E_T}
\alpha_{ij}\|\theta_i-\theta_j\|_2^2.
\]

### 4.3. Regularization theo biểu diễn

Thay vì buộc weights gần nhau, có thể buộc representations tương ứng gần nhau:

\[
\mathcal R_{\mathrm{feat}}
=\sum_{i<j}d(z_i,z_j).
\]

Ví dụ \(d\) là MSE, cosine distance, MMD hoặc một loss alignment khác. Cách này phù hợp khi kiến trúc hai nhánh không giống hệt nhưng có representation tương thích.

Feature alignment quá mạnh có thể xóa mất thông tin đặc thù của task. Chỉ align các tầng hoặc subspaces mà các task thực sự chia sẻ.

### 4.4. Ưu điểm

- Mỗi task có thể học feature chuyên biệt.
- Có thể dùng kiến trúc hoặc độ sâu khác nhau.
- Regularization điều chỉnh mức liên kết thay vì buộc weights bằng nhau.
- Có thể liên kết một số layers/tasks và để các phần khác độc lập.
- Dễ biểu diễn task relatedness không đồng đều bằng task graph.

### 4.5. Hạn chế

- Tốn tham số, bộ nhớ và thường tăng inference compute.
- Cần chọn regularization strength và layers được liên kết.
- Hai mạng có neuron permutation hoặc basis khác nhau có thể có chức năng gần nhau nhưng weights xa nhau.
- Penalty tham số không bảo đảm feature semantics tương ứng.
- Với nhiều task, pairwise penalties có thể tăng theo \(O(K^2)\).

### 4.6. Khi nào soft sharing phù hợp?

Soft sharing đáng thử khi các task có liên quan nhưng khác nhau đáng kể; task cần feature specialization; có đủ compute để giữ nhiều nhánh; có thể xác định layers/representations tương ứng; hoặc muốn điều chỉnh mức liên kết theo từng cặp task.

## 5. Hard sharing và soft sharing: so sánh trực tiếp

| Tiêu chí | Hard parameter sharing | Soft parameter sharing |
| --- | --- | --- |
| Backbone | Dùng chung | Mỗi task có backbone/nhánh riêng |
| Task heads | Thường riêng | Thường riêng |
| Cách chia sẻ | Bằng cùng tham số | Bằng regularization/feature exchange |
| Mức chuyên biệt | Thấp hơn trong phần shared | Cao hơn |
| Số tham số | Thường ít hơn | Thường nhiều hơn |
| Inference compute | Có thể tính shared trunk một lần | Thường chạy nhiều nhánh |
| Negative transfer | Có thể mạnh khi task xung đột | Có thể giảm nhờ specialization nhưng không tự biến mất |
| Điều chỉnh mức liên kết | Qua vị trí chia sẻ và kiến trúc | Qua penalty, layer selection hoặc task graph |
| Phù hợp | Task liên quan và feature chung | Task liên quan một phần hoặc cần feature riêng |

Không thể kết luận soft sharing luôn tốt hơn vì linh hoạt hơn. Nếu task thật sự chia sẻ cấu trúc, hard sharing có thể tổng quát hóa tốt hơn và tiết kiệm tài nguyên. Ngược lại, khi task gradients xung đột, một số tầng riêng hoặc soft regularization có thể giảm can thiệp tiêu cực.

## 6. Mức độ liên quan giữa các tác vụ

### 6.1. Related tasks

Hai tác vụ có thể liên quan vì dùng chung input và feature cơ bản; có nhãn phản ánh các thuộc tính bổ sung của cùng đối tượng; có chung cấu trúc không gian/thời gian; hoặc một task là auxiliary task giúp học representation cho task chính.

Ví dụ, phân loại ảnh và segmentation thường cùng cần hiểu đối tượng; dự báo nhiệt độ và độ ẩm ở cùng hệ thống có thể chia sẻ quy luật môi trường.

### 6.2. Task relatedness không chỉ dựa vào tên

Hai task cùng domain có thể có mục tiêu khác nhau và gradient xung đột. Hai task khác tên vẫn có thể chia sẻ feature hữu ích. Cần đo quan hệ qua hiệu quả khi thêm/bỏ task, gradient cosine similarity trên shared parameters, representation similarity ở từng layer, mức cải thiện theo label budget và tính nhất quán theo subgroup/random seeds.

### 6.3. Gradient cosine similarity

Với gradient của hai task trên shared parameters:

\[
g_i=\nabla_{\theta_s}\mathcal L_i,\qquad
g_j=\nabla_{\theta_s}\mathcal L_j.
\]

Cosine similarity:

\[
\boxed{
\operatorname{cos}(g_i,g_j)
=\frac{g_i^\top g_j}
{\|g_i\|_2\|g_j\|_2+\epsilon}.
}
\]

- Dương: hai gradient có thành phần cùng hướng.
- Gần 0: ít tương quan tuyến tính.
- Âm: có xung đột theo hướng cập nhật hiện tại.

Đây là chẩn đoán cục bộ tại batch/step đó. Gradient cosine thay đổi theo thời gian, layer và dữ liệu; không nên dùng một giá trị trung bình duy nhất để quyết định toàn bộ kiến trúc.

### 6.4. Negative transfer

Negative transfer xảy ra khi học chung làm một task kém hơn baseline huấn luyện riêng hoặc baseline phù hợp khác. Dấu hiệu gồm task chính giảm validation score khi thêm auxiliary task, một task cải thiện nhưng nhiều task khác suy giảm mạnh, gradient conflict kéo dài ở các shared layers, hoặc task-specific errors tăng ở subgroup đặc thù.

So sánh với single-task baselines là cách kiểm tra trực tiếp. Một task phụ có loss giảm không chứng minh nó đang giúp task chính.

## 7. Loss weighting và task imbalance

### 7.1. Vì sao cần cân bằng loss?

Giả sử classification loss khoảng 0,5 còn regression loss khoảng 100. Nếu cộng trực tiếp, regression có thể chi phối objective dù classification quan trọng ngang nhau. Scale còn phụ thuộc reduction: sum theo pixels/tokens khác mean theo pixels/tokens.

Trọng số task:

\[
\mathcal L=\sum_k w_k\mathcal L_k.
\]

Nên chuẩn hóa và log loss riêng trước khi chọn weights.

### 7.2. Uncertainty weighting

Một cách học trọng số task là dùng uncertainty \(\sigma_k^2\) theo giả định likelihood phù hợp. Với một số dạng regression Gaussian, objective có dạng:

\[
\mathcal L_k^{\mathrm{weighted}}
=\frac{1}{2\sigma_k^2}\mathcal L_k
+\log\sigma_k.
\]

Có thể tham số hóa \(s_k=\log\sigma_k^2\) để tối ưu ổn định hơn. Công thức chính xác phụ thuộc likelihood/task; không dùng cùng một biểu thức cho mọi loss mà không suy ra từ mô hình xác suất.

### 7.3. GradNorm

GradNorm điều chỉnh task weights để cân bằng tốc độ học tương đối giữa các task, dựa trên gradient norms ở shared parameters và mức giảm loss so với thời điểm ban đầu. Mục tiêu là tránh một task học nhanh chi phối shared representation trong khi task khác bị bỏ lại.

GradNorm thêm cơ chế tối ưu weights và hyperparameters; cần xác định shared layer dùng để đo gradient norm và theo dõi weights theo thời gian.

### 7.4. Sampling frequency

Task imbalance không chỉ do loss scale mà còn do tần suất batch. Dataset lớn có thể xuất hiện thường xuyên hơn; task có nhãn hiếm có thể ít được cập nhật; batch composition khác nhau có thể làm gradient noise không đồng đều.

Có thể dùng balanced task sampling, temperature-based sampling hoặc giới hạn số bước theo task. Cần báo sampling policy và không để task nhỏ bị lặp quá mức dẫn đến overfitting.

## 8. Gradient conflict và cách xử lý

### 8.1. Xung đột gradient

Khi \(g_i^\top g_j<0\), một bước gradient giảm loss task \(i\) có thể làm loss task \(j\) tăng. Đây là vấn đề đặc biệt quan trọng trong hard sharing vì các task trực tiếp cập nhật cùng shared parameters.

### 8.2. PCGrad

Projecting Conflicting Gradients (PCGrad) chiếu gradient task \(i\) khỏi thành phần gây xung đột với gradient task \(j\) khi tích vô hướng âm:

\[
\boxed{
g_i\leftarrow
g_i-\frac{g_i^\top g_j}{\|g_j\|_2^2}g_j
\quad\text{nếu }g_i^\top g_j<0.
}
\]

Sau khi xử lý các cặp theo thứ tự được chọn, gradient task được tổng hợp. PCGrad điều chỉnh cách cập nhật, không thay đổi việc kiến trúc có shared parameters hay không.

### 8.3. Các hướng khác

- CAGrad: tìm hướng cập nhật cân bằng loss tổng và worst-task improvement theo một formulation cụ thể.
- GradNorm: cân bằng gradient norms/tốc độ học.
- Uncertainty weighting: học trọng số loss dựa trên uncertainty.
- Task grouping: chỉ chia sẻ sâu giữa những task liên quan.
- Gradient surgery/projection: giảm thành phần gradient xung đột.

Các phương pháp này giải quyết những khía cạnh khác nhau; không phải tất cả đều phù hợp mọi task hoặc optimizer.

## 9. Kiến trúc chia sẻ lai và chia sẻ từng phần

### 9.1. Shared stem, task-specific upper layers

Một lựa chọn thực tế là chia sẻ các tầng thấp để học edge/texture hoặc feature nền, sau đó tách nhánh ở các tầng cao:

```text
Input
  |
Shared stem
  |
Shared middle layers
  |-------------------|
Task-specific block 1  Task-specific block 2
  |                     |
Head 1                  Head 2
```

Kiến trúc này nằm giữa hard và soft sharing. Tầng nào được chia sẻ là một hyperparameter cần kiểm tra bằng ablation.

### 9.2. Cross-stitch networks

Cross-stitch unit học cách trộn activation từ các nhánh task:

\[
\begin{bmatrix}
\tilde h_1\\
\tilde h_2
\end{bmatrix}
=
\begin{bmatrix}
\alpha_{11}&\alpha_{12}\\
\alpha_{21}&\alpha_{22}
\end{bmatrix}
\begin{bmatrix}
h_1\\
h_2
\end{bmatrix}.
\]

Các hệ số \(\alpha\) được học từ dữ liệu. Khi \(\alpha_{12},\alpha_{21}\) gần 0, hai nhánh ít trao đổi; khi cross-connections lớn, chúng chia sẻ nhiều activation hơn.

Cross-stitch chia sẻ biểu diễn ở activation level, không buộc weights của hai nhánh bằng nhau. Với nhiều task, có thể dùng ma trận trộn lớn hơn hoặc biến thể có sparse constraints.

### 9.3. Sluice networks

Sluice networks cho phép học mức chia sẻ giữa các subspaces/layers, bao gồm chia sẻ giữa các phần của representation. Cách này linh hoạt nhưng có thêm ma trận tham số và cần regularization/tuning.

### 9.4. Attention-based sharing

Một số kiến trúc dùng attention để mỗi task chọn feature từ shared backbone hoặc các task khác. Ví dụ, task-specific attention modules có thể tập trung vào những channels/spatial regions phù hợp với từng mục tiêu. Mức chia sẻ trở thành phụ thuộc input thay vì cố định.

### 9.5. Adapters và low-rank updates

Có thể giữ backbone pretrained chung và thêm adapters/LoRA riêng cho từng task. Đây là cách chia sẻ nền tảng nhưng vẫn cho phép mỗi task điều chỉnh một số tham số nhỏ. Nó hữu ích khi nhiều task cần triển khai từ cùng backbone nhưng có yêu cầu specialization.

## 10. Chọn mức chia sẻ

### 10.1. Cây quyết định thực dụng

1. Xác nhận các task có cùng input schema hoặc có modality-specific stems.
2. Huấn luyện single-task baselines để biết mức hiệu quả độc lập.
3. Thử hard sharing làm baseline nếu task có feature chung hợp lý.
4. Đo per-task performance và gradient conflict.
5. Nếu một số task suy giảm, thử partial sharing hoặc soft sharing cho các nhóm liên quan.
6. Nếu task gần như độc lập, giữ mạng riêng hoặc chỉ dùng chung pretrained initialization.

### 10.2. Chia sẻ theo nhóm task

Với K task, không cần buộc tất cả cùng chia sẻ. Có thể nhóm task theo modality, mục tiêu/label semantics, gradient compatibility, similarity của feature distributions hoặc kết quả ablation và transferability.

Mỗi nhóm dùng backbone chung, các nhóm khác nhau có nhánh riêng. Cách này tạo task graph hoặc hierarchy of sharing.

### 10.3. Mức chia sẻ theo layer

Tầng thấp thường học feature tổng quát hơn trong một số kiến trúc; tầng cao gần task output hơn và có thể chuyên biệt. Tuy nhiên, điều này không phải quy luật phổ quát: với domain shift mạnh, ngay cả tầng thấp cũng có thể cần tách; với task rất gần, tầng cao vẫn có thể chia sẻ.

Thử nhiều split points và báo performance/compute thay vì chọn theo trực giác.

### 10.4. Tài nguyên và triển khai

Hard sharing thường giảm số tham số cần lưu, bộ nhớ inference khi cùng input phục vụ nhiều task và chi phí tính toán của shared trunk.

Soft sharing tăng dung lượng mô hình và có thể chạy từng task riêng để giảm latency nếu chỉ cần một task tại thời điểm inference. Cần đo cả latency theo workload thực tế, không chỉ FLOPs tổng.

## 11. Thực hành PyTorch: hard parameter sharing

### 11.1. Backbone chung và heads riêng

Ví dụ MLP có hai task: phân loại nhị phân và regression. Dữ liệu minh họa giả định mỗi input có thể có target cho cả hai task.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class HardSharingModel(nn.Module):
    def __init__(self, input_dim, hidden_dim=128):
        super().__init__()
        self.shared = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.heads = nn.ModuleDict({
            "classification": nn.Linear(hidden_dim, 1),
            "regression": nn.Linear(hidden_dim, 1),
        })

    def forward(self, x):
        shared_features = self.shared(x)
        return {
            task: head(shared_features)
            for task, head in self.heads.items()
        }


model = HardSharingModel(input_dim=20)
x = torch.randn(32, 20)
outputs = model(x)
print(outputs["classification"].shape, outputs["regression"].shape)
```

Shared layers xử lý input một lần; hai heads tạo dự đoán riêng. Với task classification nhiều lớp, thay output dimension và loss tương ứng.

### 11.2. Loss có mask cho nhãn thiếu

```python
def hard_sharing_loss(
    outputs,
    targets,
    masks,
    task_weights=None,
):
    task_weights = task_weights or {
        "classification": 1.0,
        "regression": 1.0,
    }
    losses = {}
    total = None

    for task, prediction in outputs.items():
        mask = masks.get(task)
        if mask is None:
            mask = torch.ones(
                prediction.shape[0],
                dtype=torch.bool,
                device=prediction.device,
            )
        else:
            mask = mask.to(device=prediction.device, dtype=torch.bool)

        if not mask.any():
            continue

        pred = prediction[mask]
        target = targets[task][mask]

        if task == "classification":
            loss = F.binary_cross_entropy_with_logits(
                pred, target.float()
            )
        elif task == "regression":
            loss = F.mse_loss(pred, target.float())
        else:
            raise ValueError("Unknown task: {}".format(task))

        losses[task] = loss
        weighted = task_weights.get(task, 1.0) * loss
        total = weighted if total is None else total + weighted

    if total is None:
        raise ValueError("Batch không có nhãn hợp lệ cho task nào")
    return total, losses


targets = {
    "classification": torch.randint(0, 2, (32, 1)).float(),
    "regression": torch.randn(32, 1),
}
masks = {
    "classification": torch.rand(32) > 0.1,
    "regression": torch.rand(32) > 0.25,
}

predictions = model(x)
total_loss, task_losses = hard_sharing_loss(
    predictions, targets, masks,
    task_weights={"classification": 1.0, "regression": 0.5},
)
print(total_loss.item(), {k: v.item() for k, v in task_losses.items()})
```

Mask phải căn chỉnh với batch dimension của target và prediction. Với multiclass classification, dùng CrossEntropyLoss và target class indices; với segmentation, mask cần được broadcast đúng theo pixel dimension. Nếu task dùng dataset riêng và không có cùng input batch, tổ chức task-specific dataloaders và lịch cập nhật rõ ràng.

### 11.3. Một bước huấn luyện

```python
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

optimizer.zero_grad(set_to_none=True)
predictions = model(x)
loss, task_losses = hard_sharing_loss(
    predictions, targets, masks,
    task_weights={"classification": 1.0, "regression": 0.5},
)
loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
optimizer.step()
```

Đây là bước minh họa. Trong thực nghiệm, log từng task loss và metric validation riêng; không chỉ theo dõi tổng loss.

## 12. Thực hành PyTorch: soft parameter sharing

### 12.1. Backbone riêng cho từng task

Mỗi task có một backbone độc lập và head riêng. Ví dụ dùng cùng kiến trúc để có thể regularize các parameter tương ứng.

```python
import torch
import torch.nn as nn


class TaskNetwork(nn.Module):
    def __init__(self, input_dim, hidden_dim=128, output_dim=1):
        super().__init__()
        self.backbone = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.head = nn.Linear(hidden_dim, output_dim)

    def forward(self, x):
        return self.head(self.backbone(x))


class SoftSharingModel(nn.Module):
    def __init__(self, input_dim, task_names):
        super().__init__()
        self.tasks = nn.ModuleDict({
            task: TaskNetwork(input_dim)
            for task in task_names
        })

    def forward(self, x):
        return {
            task: network(x)
            for task, network in self.tasks.items()
        }


soft_model = SoftSharingModel(
    input_dim=20,
    task_names=["classification", "regression"],
)
```

Trong ứng dụng thực tế, có thể khởi tạo các backbones từ cùng một pretrained checkpoint để chúng bắt đầu từ một representation chung. Các nhánh sau đó được cập nhật riêng và liên kết bằng regularization.

### 12.2. Pairwise parameter regularization

```python
from itertools import combinations
import torch


def soft_parameter_penalty(task_networks):
    names = list(task_networks.keys())
    if len(names) < 2:
        reference = next(iter(task_networks.values()))
        return next(reference.backbone.parameters()).new_zeros(())

    pair_penalties = []
    for name_a, name_b in combinations(names, 2):
        params_a = dict(task_networks[name_a].backbone.named_parameters())
        params_b = dict(task_networks[name_b].backbone.named_parameters())
        if params_a.keys() != params_b.keys():
            raise ValueError("Backbones phải có parameter names tương ứng")

        layer_penalties = []
        for parameter_name in params_a:
            a = params_a[parameter_name]
            b = params_b[parameter_name]
            if a.shape != b.shape:
                raise ValueError(
                    "Shape mismatch ở {}: {} vs {}".format(
                        parameter_name, a.shape, b.shape
                    )
                )
            layer_penalties.append((a - b).pow(2).mean())

        pair_penalties.append(torch.stack(layer_penalties).mean())

    return torch.stack(pair_penalties).mean()


regularization = soft_parameter_penalty(soft_model.tasks)
print(regularization.item())
```

Penalty được tính trung bình trên parameter tensors và mọi cặp task để giảm phụ thuộc vào số phần tử của từng tensor. Chỉ regularize backbones; heads được giữ riêng vì semantics/output shapes khác nhau. Đây là một lựa chọn normalization, cần báo rõ khi so sánh các hệ số \(\lambda\).

### 12.3. Objective soft sharing

```python
import torch.nn.functional as F


outputs = soft_model(x)
classification_loss = F.binary_cross_entropy_with_logits(
    outputs["classification"], targets["classification"]
)
regression_loss = F.mse_loss(
    outputs["regression"], targets["regression"]
)

task_loss = classification_loss + 0.5 * regression_loss
sharing_penalty = soft_parameter_penalty(soft_model.tasks)
lambda_share = 1e-3
loss = task_loss + lambda_share * sharing_penalty

soft_optimizer = torch.optim.AdamW(soft_model.parameters(), lr=1e-3)
soft_optimizer.zero_grad(set_to_none=True)
loss.backward()
soft_optimizer.step()
```

Để xử lý missing labels, áp dụng mask riêng trong từng task loss giống ví dụ hard sharing. Khi input batch khác nhau theo task, gọi từng network trên batch tương ứng rồi cộng loss và sharing penalty trong cùng optimizer step.

## 13. Thực hành Cross-stitch unit

### 13.1. Trộn activation theo task

Cross-stitch unit nhận feature maps từ các nhánh có cùng channel dimension và học hệ số trộn cho từng task/channel.

```python
import torch
import torch.nn as nn


class CrossStitchUnit(nn.Module):
    def __init__(self, num_tasks, channels):
        super().__init__()
        initial = torch.eye(num_tasks).unsqueeze(-1).repeat(
            1, 1, channels
        )
        self.alpha = nn.Parameter(initial)

    def forward(self, task_features):
        # Each feature has shape [batch, channels, height, width].
        if len(task_features) != self.alpha.shape[0]:
            raise ValueError("Số feature maps phải bằng num_tasks")
        stacked = torch.stack(task_features, dim=0)
        if stacked.shape[2] != self.alpha.shape[2]:
            raise ValueError("Channel dimensions phải giống nhau")

        # alpha: [target_task, source_task, channel]
        # stacked: [source_task, batch, channel, height, width]
        mixed = torch.einsum(
            "ijc,jbchw->ibchw", self.alpha, stacked
        )
        return list(mixed.unbind(dim=0))


stitch = CrossStitchUnit(num_tasks=2, channels=64)
feature_a = torch.randn(8, 64, 16, 16)
feature_b = torch.randn(8, 64, 16, 16)
mixed_a, mixed_b = stitch([feature_a, feature_b])
print(mixed_a.shape, mixed_b.shape)
```

Khởi tạo ma trận identity khiến mỗi task ban đầu chủ yếu giữ feature của chính nó; các hệ số off-diagonal được học để trao đổi thông tin. Các nhánh cần có cùng batch/spatial/channel shapes tại điểm stitch. Nếu task dùng resolution hoặc feature dimensions khác, cần projection/alignment trước khi trộn.

## 14. Đánh giá hard và soft sharing

### 14.1. Baselines cần có

Một so sánh có ý nghĩa nên gồm:

1. Single-task model cho từng task.
2. Hard sharing với một hoặc nhiều split points.
3. Soft sharing với vài giá trị regularization.
4. Partial/hybrid sharing nếu hard sharing gây xung đột.
5. Không chia sẻ hoặc chỉ dùng cùng pretrained initialization để phân biệt lợi ích của representation chung và lợi ích của initialization.

### 14.2. Đánh giá theo từng task

Không chỉ báo average score. Cần ghi metric chính từng task, chênh lệch so với single-task baseline, worst-task performance, per-class/subgroup performance, calibration hoặc uncertainty nếu quan trọng, và learning curves theo số lượng dữ liệu/labels.

Một mô hình có average score tăng nhưng task quan trọng nhất giảm có thể không phù hợp deployment.

### 14.3. Normalized improvement

Khi tasks dùng metric khác nhau, có thể báo relative improvement theo baseline:

\[
\Delta_k=
\frac{M_k^{\mathrm{MTL}}-M_k^{\mathrm{STL}}}
{|M_k^{\mathrm{STL}}|+\epsilon}
\]

cho metric mà cao hơn là tốt hơn. Với loss/error, đảo chiều chênh lệch. Cần công bố công thức và baseline; không cộng trực tiếp accuracy, MAE và mAP thành một số không có ý nghĩa.

### 14.4. Pareto trade-off

MTL có thể tạo trade-off giữa tasks. Một mô hình là Pareto-dominated nếu có mô hình khác không kém ở mọi task và tốt hơn ít nhất một task. Báo vector metrics hoặc Pareto frontier giúp nhìn rõ các phương án thay vì ép tất cả thành một average score.

### 14.5. Đo chi phí

So sánh tổng số parameters và trainable parameters, peak GPU memory, training throughput và thời gian, inference latency khi chạy một task hoặc tất cả tasks, storage/checkpoint size và chi phí cập nhật khi thêm task mới.

Hard sharing có thể tính shared trunk một lần nếu nhiều heads cùng dùng một input. Soft sharing có thể chỉ chạy nhánh task được yêu cầu, nhưng nếu cần mọi task thì có thể phải chạy nhiều backbones.

### 14.6. Ablation

| Thay đổi | Câu hỏi |
| --- | --- |
| Bỏ từng task phụ | Task đó giúp hay làm hại task chính? |
| Thay split point hard sharing | Chia sẻ bao nhiêu tầng là phù hợp? |
| Thay \(\lambda\) soft sharing | Mức liên kết nào tốt? |
| Chỉ regularize tầng thấp/cao | Layers nào nên chia sẻ? |
| Thay task weights | Kết quả có phụ thuộc loss scale? |
| Thay task sampling | Task imbalance ảnh hưởng ra sao? |
| Bật/tắt gradient surgery | Gradient conflict có phải nguyên nhân? |
| Thay initialization | Lợi ích đến từ pretraining hay joint training? |

## 15. Những lỗi thường gặp

### 15.1. Cộng loss khác scale

Task có loss lớn có thể chi phối shared trunk. Log từng loss và gradient norm, kiểm tra reduction và dùng weighting có cơ sở.

### 15.2. Chia sẻ tất cả vì input giống nhau

Cùng input không có nghĩa các task cần cùng feature ở mọi tầng. Ví dụ classification cần semantic invariance trong khi localization cần giữ thông tin vị trí. Có thể dùng shared stem và task-specific upper layers.

### 15.3. Dùng soft parameter penalty cho kiến trúc không tương thích

Parameter-wise L2 cần weights tương ứng về tên, shape và ý nghĩa. Hai mạng khác kiến trúc hoặc có neuron permutation có thể thực hiện chức năng tương tự dù weights xa nhau. Khi đó feature-level alignment hoặc task-specific adapters có thể phù hợp hơn.

### 15.4. Regularization quá mạnh

Nếu \(\lambda\) quá lớn, soft sharing gần như ép các nhánh giống nhau và mất lợi thế specialization. Nếu quá nhỏ, các nhánh gần như độc lập và không trao đổi đủ thông tin.

### 15.5. Chỉ báo cáo average

Average che giấu task bị suy giảm. Luôn báo từng task và worst-task metric; xác định task nào là primary trước khi chọn model.

### 15.6. Nhãn thiếu bị xem như nhãn âm

Không có annotation không đồng nghĩa negative label. Dùng mask để bỏ phần target thiếu; với multilabel classification, phân biệt label unknown và negative.

### 15.7. Leakage giữa tasks

Nếu các task có labels được tạo từ cùng nguồn hoặc cùng entity, split phải theo entity/session/time phù hợp. Không để cùng đối tượng xuất hiện ở train của task này và test của task khác nếu điều đó tiết lộ thông tin mục tiêu.

## 16. Ví dụ lựa chọn kiến trúc

Giả sử một hệ thống camera cần ba output từ cùng ảnh: phân loại loại phương tiện, phát hiện bounding box và ước lượng vùng đường đi.

Các task cùng cần feature thị giác, nhưng yêu cầu khác nhau. Classification cần semantic features; detection cần localization; vùng đường đi cần spatial structure.

Một thiết kế hợp lý để thử:

1. Shared low-level stem cho edge/texture.
2. Shared hoặc partially shared middle layers.
3. Detection head, classification head và segmentation head riêng.
4. Đo gradient conflict và performance từng task.
5. Nếu segmentation hoặc detection suy giảm, thử tách upper layers hoặc task-specific attention.
6. So với ba single-task models và báo compute/inference latency.

Nếu các tác vụ dùng dữ liệu hoặc modality khác nhau, có thể thêm input stem riêng và chỉ chia sẻ sau khi representations tương thích.

## 17. Bài tập tự kiểm tra

Các con số dưới đây là tình huống luyện tập, không phải benchmark.

### Bài 1 — Nhận diện kiến trúc

Một mô hình dùng chung 5 tầng đầu và có 3 heads riêng. Đây là hard hay soft parameter sharing? Giải thích.

### Bài 2 — Objective hard sharing

Có hai task với loss lần lượt là 0,4 và 2,0; weights là 1,0 và 0,25. Tính tổng weighted loss nếu bỏ qua regularization.

### Bài 3 — Soft sharing

Hai task có vector parameters \(\theta_1=(1,2)\), \(\theta_2=(3,2)\). Tính squared L2 distance \(\|\theta_1-\theta_2\|_2^2\). Nếu \(\lambda=0,1\), penalty đóng góp là bao nhiêu?

### Bài 4 — Gradient conflict

Hai gradient có cosine similarity bằng -0,6. Điều này cho biết điều gì? Nêu một phương pháp xử lý.

### Bài 5 — Task imbalance

Task A có loss trung bình 0,2, task B có loss 50 do sum trên nhiều pixels. Vì sao không nên cộng trực tiếp hai loss? Nêu hai cách xử lý.

### Bài 6 — Chọn hard hay soft

Hai task dùng cùng ảnh nhưng một task phân loại toàn ảnh, task kia định vị pixel. Đề xuất kiến trúc chia sẻ ban đầu và một ablation cần làm.

### Bài 7 — Missing labels

Một batch có 32 ảnh, task classification chỉ có nhãn cho 20 ảnh, task regression có nhãn cho 27 ảnh. Loss nên được tính thế nào?

### Bài 8 — Đánh giá

Hard sharing tăng average score 2% nhưng làm task chính giảm 4%. Có nên chọn mô hình đó không? Cần xem thêm những thông tin nào?

### Đáp án và hướng tự đối chiếu

**Bài 1.** Hard parameter sharing ở 5 tầng đầu vì chúng dùng chung đúng một bộ weights; ba heads riêng tạo output theo từng task. Nếu một phần backbone riêng sau tầng thứ năm thì đó là hybrid/partial sharing.

**Bài 2.**

\[
\mathcal L=1{,}0(0{,}4)+0{,}25(2{,}0)
=0{,}4+0{,}5=\boxed{0{,}9}.
\]

**Bài 3.**

\[
\|\theta_1-\theta_2\|_2^2
=(1-3)^2+(2-2)^2=4.
\]

Penalty có trọng số:

\[
\lambda\mathcal R=0{,}1\times4=\boxed{0{,}4}.
\]

**Bài 4.** Gradient có hướng xung đột tại batch/step đang xét: bước giảm loss task này có thể làm loss task kia tăng. Có thể thử PCGrad, GradNorm, CAGrad hoặc giảm mức chia sẻ; cần đo qua nhiều steps/layers.

**Bài 5.** Loss B có scale lớn do reduction sum nên có thể chi phối gradient dù không quan trọng hơn. Có thể đổi reduction về mean phù hợp hoặc chuẩn hóa/điều chỉnh task weights; cũng có thể dùng uncertainty weighting hoặc GradNorm sau khi kiểm tra giả định.

**Bài 6.** Bắt đầu với shared stem/middle layers và heads riêng, giữ spatial features cho task định vị. Ablation split point hoặc tách upper layers để xem localization có cải thiện mà classification vẫn giữ chất lượng không.

**Bài 7.** Tính classification loss trên 20 mẫu có nhãn và regression loss trên 27 mẫu có nhãn, mỗi loss lấy mean trên tập hợp lệ; bỏ task khỏi batch nếu không có nhãn hợp lệ. Không xem 12/5 mẫu thiếu nhãn là negative.

**Bài 8.** Không thể quyết định từ average. Cần xem task chính có ưu tiên nghiệp vụ cao không, per-task/worst-task metrics, confidence intervals, compute và Pareto trade-off. Nếu task chính giảm đáng kể, thử task weights, partial/soft sharing hoặc một baseline khác.

## 18. Checklist trước khi chọn hard hay soft sharing

### Tác vụ và dữ liệu

- [ ] Định nghĩa từng task, input schema, label space và metric.
- [ ] Xác định task dùng chung input hay dataset riêng.
- [ ] Kiểm tra label mapping, missing labels và split leakage.
- [ ] Đánh giá mức liên quan theo feature, gradient và kết quả thực nghiệm.

### Kiến trúc chia sẻ

- [ ] Có single-task baselines.
- [ ] Hard sharing xác định rõ shared trunk và task heads.
- [ ] Soft sharing xác định layers/parameters/features được regularize.
- [ ] Với nhiều modality, có modality-specific stems phù hợp.
- [ ] Thử partial/hybrid sharing khi task chỉ liên quan một phần.

### Tối ưu

- [ ] Log loss và gradient norms riêng theo task.
- [ ] Chuẩn hóa reduction/scale trước khi chọn task weights.
- [ ] Theo dõi task sampling frequency.
- [ ] Kiểm tra gradient conflict trên shared layers.
- [ ] Tune regularization strength bằng validation.

### Đánh giá và triển khai

- [ ] Báo metric từng task, worst-task và average/normalized improvement.
- [ ] Phân tích negative transfer theo class/subgroup.
- [ ] Có ablation task, split point và regularization.
- [ ] Đo parameter count, memory, throughput và latency theo workload.
- [ ] Chọn checkpoint theo validation, không dùng test để tune.

**Ghi nhớ:** Hard parameter sharing dùng cùng shared backbone và task-specific heads; soft parameter sharing giữ các nhánh riêng nhưng liên kết bằng parameter/feature regularization hoặc cơ chế trộn activation. Hard sharing tiết kiệm tài nguyên và có thể tăng tổng quát hóa khi task liên quan; soft sharing linh hoạt hơn khi cần specialization nhưng tốn compute và phải tune mức liên kết. Task relatedness, loss scale, sampling frequency và gradient conflict quyết định hiệu quả thực tế. Hãy so sánh với single-task baselines, báo kết quả từng task và worst-task, kiểm tra negative transfer, rồi chọn mức chia sẻ phù hợp với dữ liệu và mục tiêu triển khai.
