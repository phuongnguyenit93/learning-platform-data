# Phát hiện xung đột gradient giữa các tác vụ

> **Học phần:** **AI_DEEP_LEARNING** — chương **Học đa nhiệm**. Trong học đa nhiệm (multi-task learning, MTL), một mô hình dùng chung một phần tham số để học nhiều mục tiêu. Gradient từ các tác vụ có thể cùng hướng, gần vuông góc hoặc kéo tham số theo những hướng đối lập. Khi các gradient xung đột, một bước cập nhật có thể cải thiện loss của tác vụ này nhưng làm tác vụ khác xấu đi. Bài học trình bày cách đo xung đột trên phần tham số dùng chung, phân biệt xung đột hướng với mất cân bằng độ lớn, chẩn đoán theo layer và thời gian, rồi so sánh các phương pháp xử lý như PCGrad, GradNorm, MGDA và thay đổi kiến trúc chia sẻ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả cấu trúc shared encoder và task-specific heads trong MTL.
2. Tính gradient của từng task loss trên tập tham số dùng chung.
3. Diễn giải gradient dot product, cosine similarity và gradient norm.
4. Phân biệt gradient conflict với gradient magnitude imbalance.
5. Đo tỷ lệ xung đột theo cặp tác vụ, theo layer và qua nhiều minibatch.
6. Giải thích vì sao gradient conflict có thể làm một tác vụ cải thiện trong khi tác vụ khác suy giảm.
7. Trình bày và so sánh PCGrad, GradNorm, MGDA và các hướng xử lý liên quan.
8. Nhận biết khi nào nên điều chỉnh loss weights, sampling hoặc kiến trúc chia sẻ.
9. Cài đặt công cụ chẩn đoán gradient conflict bằng PyTorch.
10. Áp dụng PCGrad ở mức minh họa trên shared parameters.
11. Đánh giá trade-off giữa các tác vụ thay vì chỉ nhìn loss tổng.
12. Thiết kế thí nghiệm có thể tái lập để xác nhận phương pháp giảm xung đột có thực sự hữu ích.

## 2. Gradient trong mô hình học đa nhiệm

### 2.1. Cấu trúc shared representation

Một mô hình MTL thường có shared backbone/encoder và nhiều task heads:

~~~text
                 Input x
                    |
              Shared encoder
                 theta_s
                    |
          shared representation h
             /       |       \
            /        |        \
        Head 1    Head 2    Head 3
       theta_1   theta_2   theta_3
          |         |         |
       Task 1    Task 2    Task 3
        loss      loss      loss
         L1        L2        L3
~~~

Ví dụ trong computer vision, một backbone có thể cùng lúc học:
- classification: ảnh chứa lớp đối tượng nào;
- detection: đối tượng ở đâu;
- segmentation: pixel thuộc lớp nào.

Trong speech, encoder có thể hỗ trợ nhận dạng nội dung, dự đoán speaker attribute hoặc phân loại cảm xúc. Trong chuỗi thời gian, một encoder có thể học representation chung cho dự báo nhiều biến hoặc nhiều mục tiêu vận hành.

Tham số shared được nhiều tác vụ cập nhật. Task-specific head chủ yếu nhận gradient từ loss tương ứng. Vì vậy, xung đột giữa các tác vụ thường được phân tích trên shared parameters.

### 2.2. Loss của từng tác vụ

Giả sử có K tác vụ, mỗi tác vụ có loss:

\[
\mathcal L_1(\theta_s,\theta_1),\ldots,
\mathcal L_K(\theta_s,\theta_K).
\]

Một mục tiêu tổng có trọng số:

\[
\mathcal L_{\mathrm{total}}
=\sum_{i=1}^{K}\lambda_i\mathcal L_i,
\]

trong đó \(\lambda_i\ge0\) là trọng số loss. Nếu dùng trung bình, có thể chia tổng cho K; hệ số chung dương không đổi hướng gradient.

Gradient của task i đối với shared parameters:

\[
g_i=\nabla_{\theta_s}\mathcal L_i.
\]

Gradient tổng trên shared parameters:

\[
g_{\mathrm{total}}
=\sum_{i=1}^{K}\lambda_i g_i.
\]

Với gradient descent, cập nhật là:

\[
\theta_s^{\,new}
=\theta_s-\eta g_{\mathrm{total}},
\]

trong đó \(\eta\) là learning rate.

Gradient tổng là kết quả kết hợp nhiều mục tiêu. Nếu các hướng tương thích, chúng có thể củng cố nhau. Nếu các hướng đối lập, tổng có thể làm giảm lợi ích của một tác vụ hoặc triệt tiêu một phần cập nhật.

### 2.3. Gradient của shared parameters và task head

Với head i, loss của task i cũng tạo gradient trên \(\theta_i\). Tuy nhiên, head riêng của task khác thường không dùng chung tham số đó. So sánh gradient trên các head không cho biết xung đột trong vùng chia sẻ.

Khi đo conflict, cần xác định rõ:
- shared parameter set gồm những layer nào;
- có tính embedding/shared projection hay không;
- có loại bỏ task-specific head không;
- gradient được lấy trước hay sau task weighting;
- có dùng gradient clipping hoặc gradient surgery trước khi đo không.

Nếu backbone chỉ chia sẻ một phần, nên đo riêng từng shared block. Một cặp tác vụ có thể xung đột ở layer đầu nhưng bổ trợ nhau ở layer sâu.

### 2.4. Gradient theo minibatch

Gradient là ước lượng dựa trên minibatch. Với dữ liệu ngẫu nhiên, hướng gradient thay đổi giữa các batch. Một cặp task có thể xung đột ở batch này nhưng tương thích ở batch khác.

Vì vậy, không nên kết luận một mô hình có xung đột nghiêm trọng từ một lần đo. Hãy theo dõi:
- nhiều minibatch;
- nhiều epoch;
- các seed khác nhau;
- các nhóm dữ liệu hoặc domain;
- cùng một protocol lấy mẫu giữa các tác vụ.

## 3. Gradient conflict là gì?

### 3.1. Dot product giữa hai gradient

Với hai gradient \(g_i\) và \(g_j\), tích vô hướng:

\[
g_i^\top g_j
=\sum_{p}g_{i,p}g_{j,p}.
\]

Diễn giải:

- \(g_i^\top g_j>0\): hai gradient tạo góc nhọn, có thành phần cùng hướng.
- \(g_i^\top g_j=0\): hai gradient trực giao.
- \(g_i^\top g_j<0\): hai gradient tạo góc tù, có thành phần đối lập.

Trong nhiều phương pháp gradient surgery, cặp có dot product âm được gọi là conflicting pair.

Dot product phụ thuộc cả hướng lẫn độ lớn. Một gradient rất lớn có thể tạo dot product lớn dù góc giữa hai vector không quá nhỏ. Vì vậy nên xem cùng cosine similarity và norm.

### 3.2. Cosine similarity

Cosine similarity chuẩn hóa độ lớn:

\[
\operatorname{cos}(g_i,g_j)=
\frac{g_i^\top g_j}
{\|g_i\|_2\|g_j\|_2+\epsilon}.
\]

Giá trị nằm xấp xỉ trong [-1,1]:

| Cosine | Diễn giải |
| ---: | --- |
| Gần +1 | Hướng gần song song, hỗ trợ nhau |
| Gần 0 | Gần trực giao, ít thành phần hướng chung |
| Âm | Có thành phần đối lập |
| Gần -1 | Gần ngược hướng |

Cosine không đo độ lớn cập nhật. Hai gradient có cosine bằng 1 nhưng norm chênh nhau hàng nghìn lần vẫn có thể khiến tác vụ có norm lớn chi phối tổng.

Nếu một gradient có norm gần 0, cosine không ổn định hoặc không xác định. Cần đánh dấu cặp đó là unavailable thay vì diễn giải NaN thành conflict.

### 3.3. Gradient norm

Norm của gradient task i:

\[
\|g_i\|_2=
\sqrt{\sum_p g_{i,p}^{\,2}}.
\]

Norm phản ánh độ lớn của tín hiệu cập nhật trên tập tham số đang xét. Chênh lệch norm lớn có thể khiến một tác vụ chi phối tổng update ngay cả khi các hướng không xung đột.

Ví dụ:
- task A có norm 100;
- task B có norm 2;
- cosine giữa hai gradient là 0,6.

Hai gradient có thành phần cùng hướng, nhưng A có thể đóng góp lớn hơn nhiều vào cập nhật. Đây là vấn đề cân bằng độ lớn, không phải xung đột hướng theo định nghĩa dot product âm.

### 3.4. Conflict không đồng nghĩa một task loss lớn

Task có loss lớn chưa chắc có gradient lớn; scale của loss và độ nhạy theo tham số có thể khác nhau. Ngược lại, loss nhỏ vẫn có thể tạo gradient lớn.

Do đó:
- so loss values để hiểu mức lỗi;
- so gradient norms để hiểu độ lớn cập nhật;
- so cosine/dot product để hiểu hướng tương tác.

Không dùng riêng loss magnitude để kết luận task nào đang gây conflict.

### 3.5. Ví dụ hai gradient

Giả sử:

\[
g_1=[1,0],\qquad g_2=[-0.5,1].
\]

Dot product:

\[
g_1^\top g_2=-0.5.
\]

Norm:

\[
\|g_1\|=1,\qquad
\|g_2\|=\sqrt{1.25}.
\]

Cosine:

\[
\operatorname{cos}(g_1,g_2)
=\frac{-0.5}{1\cdot\sqrt{1.25}}
\approx -0.447.
\]

Hai gradient có thành phần đối lập trên chiều thứ nhất, nhưng không hoàn toàn ngược hướng. Nếu cộng trực tiếp:

\[
g_1+g_2=[0.5,1].
\]

Cập nhật tổng vẫn khác zero; task gradient thứ nhất và thứ hai đã ảnh hưởng lẫn nhau.

## 4. Vì sao xung đột gradient quan trọng?

### 4.1. Một bước cập nhật có thể giúp task này, hại task khác

Giả sử cập nhật theo gradient tổng:

\[
\Delta\theta_s=-\eta g_{\mathrm{total}}.
\]

Xấp xỉ bậc nhất thay đổi loss của task i:

\[
\Delta\mathcal L_i
\approx
\nabla_{\theta_s}\mathcal L_i^\top\Delta\theta_s
=-\eta g_i^\top g_{\mathrm{total}}.
\]

Nếu \(g_i^\top g_{\mathrm{total}}>0\), thay đổi loss bậc nhất có xu hướng âm, tức task i được cải thiện. Nếu tích này âm, loss có thể tăng theo xấp xỉ cục bộ.

Đây là xấp xỉ cục bộ tại tham số hiện tại. Learning rate lớn, curvature, optimizer state và thay đổi tham số của task head có thể làm kết quả thực tế khác đi.

### 4.2. Ví dụ trong multi-task vision

Một backbone dùng chung cho:
- classification cần representation bất biến với vị trí;
- localization cần giữ thông tin vị trí;
- segmentation cần chi tiết không gian ở mức pixel.

Nếu backbone bị regularize quá mạnh để loại bỏ thông tin vị trí, classification có thể tốt nhưng localization/segmentation bị ảnh hưởng. Gradient từ các tác vụ có thể kéo representation theo các yêu cầu khác nhau.

### 4.3. Negative transfer

Negative transfer xảy ra khi học chung làm một hoặc nhiều tác vụ kém hơn so với học riêng hoặc một baseline phù hợp. Gradient conflict có thể là một nguyên nhân, nhưng không phải nguyên nhân duy nhất.

Các nguyên nhân khác:
- dữ liệu giữa các tác vụ khác domain;
- nhãn nhiễu hoặc thiếu;
- task weights không hợp lý;
- shared capacity không đủ;
- task sampling mất cân bằng;
- kiến trúc chia sẻ không phù hợp.

Chẩn đoán gradient conflict giúp xác định tương tác tối ưu hóa, nhưng cần đo downstream performance để xác nhận negative transfer.

### 4.4. Xung đột không luôn xấu

Hai task có thể có gradient âm ở một số minibatch nhưng vẫn có lợi khi học chung trên toàn bộ dữ liệu. Một task có thể cung cấp regularization hữu ích hoặc cải thiện generalization dù một số cập nhật cục bộ đối lập.

Không cần ép mọi cosine về dương. Mục tiêu là đạt trade-off downstream tốt, không phải tối đa hóa gradient alignment bằng mọi giá.

## 5. Đo xung đột giữa nhiều tác vụ

### 5.1. Ma trận cosine similarity

Với K tác vụ, tính cosine cho mọi cặp:

\[
C_{ij}=\operatorname{cos}(g_i,g_j).
\]

Ma trận K×K có:
- đường chéo bằng 1 nếu gradient khác zero;
- phần tử đối xứng \(C_{ij}=C_{ji}\);
- phần tử âm biểu thị cặp gradient có hướng đối lập.

Có thể trực quan hóa ma trận theo epoch hoặc theo shared layer. Nếu một cặp task liên tục âm ở nhiều giai đoạn, đó là tín hiệu cần phân tích thêm.

### 5.2. Conflict rate

Một chỉ số đơn giản:

\[
R_{\mathrm{conflict}}=
\frac{\#\{(i,j):i<j,\ g_i^\top g_j<0\}}
{\#\{\text{cặp gradient hợp lệ}\}}.
\]

Chỉ tính cặp có cả hai gradient norm lớn hơn epsilon. Conflict rate cao cho biết nhiều cặp đang có dot product âm, nhưng không đo mức độ nghiêm trọng hay ảnh hưởng downstream.

Có thể bổ sung:
- mean negative cosine;
- median cosine;
- tỷ lệ conflict theo layer;
- số task pairs conflict kéo dài;
- norm ratio giữa các task.

### 5.3. Đo theo layer

Flatten toàn bộ shared backbone thành một vector duy nhất có thể che khuất xung đột cục bộ. Nên đo theo:
- stem/early layers;
- middle blocks;
- late blocks;
- shared projection;
- từng parameter group.

Một task pair có thể conflict ở early features nhưng bổ trợ ở high-level representation. Điều này có thể gợi ý kiến trúc chia sẻ một phần thay vì tách toàn bộ backbone.

### 5.4. Theo dõi qua thời gian

Tạo bảng log mỗi vài minibatch hoặc mỗi epoch:

| Epoch | Task pair | Mean cosine | Conflict rate | Norm task A | Norm task B |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | A–B | -0,18 | 0,62 | 2,4 | 1,9 |
| 2 | A–B | -0,05 | 0,41 | 1,8 | 1,7 |
| 3 | A–B | 0,12 | 0,22 | 1,5 | 1,6 |

Các số chỉ minh họa. Cần ghi rõ gradient được tính trên minibatch nào, layer nào, trước/sau loss weighting và optimizer update nào.

### 5.5. Các yếu tố làm phép đo sai lệch

- Tính gradient trên các minibatch khác nhau giữa tasks.
- Gộp gradient của task head riêng vào vector so sánh.
- Bỏ qua task không có label trong batch nhưng vẫn coi gradient zero là conflict.
- Đo sau khi đã áp dụng gradient surgery mà không ghi rõ.
- So sánh gradient đã scale khác nhau do AMP.
- Dùng parameter groups không tương ứng giữa các lần đo.
- Đọc gradient đã bị clipping hoặc optimizer transformation như raw task gradients.

Để chẩn đoán, lấy raw gradients của từng task trên cùng shared parameter set và ghi rõ protocol.

## 6. Phân biệt gradient conflict và loss imbalance

### 6.1. Loss imbalance

Nếu task loss có thang đo khác nhau, tổng loss có thể bị task có giá trị số lớn chi phối.

Ví dụ:
- classification cross-entropy khoảng 0,4;
- regression MSE khoảng 250;
- segmentation loss khoảng 0,8.

Cộng trực tiếp có thể khiến regression chi phối, nhưng scale loss lớn không chứng minh gradient của nó xung đột với các task khác.

### 6.2. Gradient magnitude imbalance

Ngay cả khi loss values cùng thang, gradient norms có thể khác nhau do:
- số output;
- số nhãn hợp lệ;
- độ nhạy của head;
- kiến trúc và activation;
- normalization;
- batch composition.

Task có gradient norm lớn thường có ảnh hưởng lớn lên tổng update.

### 6.3. Directional conflict

Directional conflict được xác định qua dot product âm hoặc cosine âm. Thay đổi task weight dương làm thay đổi độ lớn đóng góp, nhưng không đổi dấu dot product giữa hai gradient nếu chỉ nhân mỗi gradient với một scalar dương.

Vì vậy, loss reweighting có thể giải quyết dominance nhưng không nhất thiết loại bỏ xung đột hướng.

### 6.4. Bảng chẩn đoán

| Quan sát | Diễn giải có thể | Hướng kiểm tra |
| --- | --- | --- |
| Loss task A lớn, norm A nhỏ | Loss scale không phản ánh gradient size | Xem gradient norm |
| Norm A lớn hơn nhiều, cosine dương | A chi phối nhưng đang cùng hướng | Cân bằng task weights |
| Cosine âm, norms tương đương | Xung đột hướng rõ hơn | PCGrad/MGDA hoặc kiến trúc |
| Cosine âm chỉ ở một layer | Conflict cục bộ | Chia sẻ một phần/adapter |
| Cosine đổi dấu liên tục | Gradient noisy hoặc phụ thuộc batch | Tăng số batch đo, xem EMA |
| Conflict cao nhưng mọi task metric tốt | Xung đột cục bộ có thể chấp nhận được | Không tối ưu alignment chỉ vì metric |
| Một task suy giảm liên tục và conflict cao | Có thể có negative transfer | So baseline riêng và ablation |

## 7. Các phương pháp xử lý

Không có một thuật toán duy nhất giải quyết mọi trường hợp. Trước tiên cần xác định vấn đề là scale, hướng, sampling, dữ liệu hay kiến trúc.

### 7.1. Điều chỉnh loss weights

Dùng:

\[
\mathcal L_{\mathrm{total}}=
\sum_i\lambda_i\mathcal L_i.
\]

Có thể chọn weights:
- theo domain/business priority;
- bằng validation;
- theo độ lớn loss sau normalization;
- theo uncertainty;
- bằng thuật toán tự cân bằng.

Ưu điểm: đơn giản, ít overhead. Hạn chế: weights cố định có thể không phù hợp khi tốc độ học thay đổi. Weighting không đảm bảo xử lý được directional conflict.

### 7.2. Normalize loss và target

Trước khi tự động cân bằng, kiểm tra:
- target scale;
- reduction (mean hay sum);
- số label hợp lệ;
- mask/padding;
- đơn vị regression;
- class imbalance.

Ví dụ MSE tính tổng trên 1000 pixel sẽ có scale khác MSE trung bình trên một scalar nếu reduction không nhất quán. Chuẩn hóa đúng làm loss có ý nghĩa hơn, nhưng không thay thế việc đo gradient.

### 7.3. Uncertainty weighting

Một cách tiếp cận học task weights dựa trên uncertainty của từng task. Với regression Gaussian có variance \(\sigma_i^2\), dạng objective thường gặp:

\[
\mathcal L=
\sum_i
\left(
\frac{1}{2\sigma_i^2}\mathcal L_i
+\log\sigma_i
\right).
\]

Có thể tham số hóa \(s_i=\log\sigma_i^2\) để tối ưu ổn định hơn. Với classification, công thức phụ thuộc likelihood và cách xấp xỉ; không nên áp dụng nguyên công thức regression một cách máy móc.

Phương pháp này điều chỉnh trọng số theo uncertainty/task noise. Nó chủ yếu xử lý weighting, không trực tiếp chiếu bỏ thành phần gradient xung đột.

### 7.4. GradNorm

GradNorm điều chỉnh task weights để cân bằng gradient norms và tốc độ học tương đối.

Gọi \(W\) là một tập tham số shared được chọn để đo gradient. Với task i:

\[
G_i(t)=
\left\|
\nabla_W\left(w_i(t)\mathcal L_i(t)\right)
\right\|_2.
\]

Tốc độ học tương đối có thể dựa trên:

\[
r_i(t)=
\frac{\mathcal L_i(t)/\mathcal L_i(0)}
{\frac{1}{K}\sum_j\mathcal L_j(t)/\mathcal L_j(0)}.
\]

GradNorm đặt target norm:

\[
G_i^*(t)=\bar G(t)\,r_i(t)^\alpha,
\]

với \(\bar G\) là mean gradient norm và \(\alpha\) điều khiển mức ưu tiên cho task học chậm. Các weights được cập nhật để giảm:

\[
\mathcal L_{\mathrm{grad}}=
\sum_i|G_i-G_i^*|.
\]

Sau cập nhật weights, thường chuẩn hóa weights để tổng bằng K.

GradNorm giúp cân bằng magnitude và relative training rates. Nó không trực tiếp đảm bảo cosine giữa các task gradients không âm.

### 7.5. Dynamic Weight Averaging (DWA)

DWA điều chỉnh weights dựa trên tốc độ giảm loss qua các epoch. Task có loss giảm chậm có thể nhận trọng số lớn hơn. Cách này không cần tính gradient từng task để đo norm, nên có thể rẻ hơn một số phương pháp gradient-based.

Tuy nhiên, loss giảm chậm không luôn có nghĩa task cần weight lớn hơn: task có thể noisy, khó hoặc có metric scale khác. Cần đánh giá validation và giới hạn weights.

### 7.6. PCGrad (Projected Conflicting Gradients)

PCGrad xử lý cặp gradient có dot product âm bằng cách loại bỏ thành phần của gradient này chiếu lên gradient kia.

Với \(g_i^\top g_j<0\):

\[
g_i\leftarrow
g_i-
\frac{g_i^\top g_j}
{\|g_j\|_2^2+\epsilon}g_j.
\]

Nếu dot product không âm, giữ nguyên \(g_i\). Sau khi xử lý các cặp task theo một thứ tự (thường được xáo trộn), cộng hoặc lấy trung bình các gradient đã chiếu để cập nhật shared parameters.

Trực giác: bỏ thành phần của \(g_i\) đang chống lại \(g_j\), giữ lại thành phần vuông góc/cùng hướng. Đây là một phép xử lý cục bộ trên gradient, không bảo đảm mọi task đều giảm loss sau bước cập nhật thực tế.

**Ưu điểm:**
- trực tiếp xử lý directional conflict;
- có thể áp dụng trên shared parameters mà không cần đổi backbone;
- dễ kết hợp với nhiều kiến trúc MTL.

**Hạn chế:**
- cần tính gradient từng task, tăng compute và memory;
- kết quả phụ thuộc thứ tự chiếu và minibatch;
- không tự giải quyết task weighting hoặc dữ liệu không tương thích;
- có thể làm giảm thành phần gradient hữu ích cho một task trong tương tác nhiều task.

### 7.7. MGDA (Multiple Gradient Descent Algorithm)

MGDA tìm một tổ hợp lồi của các task gradients:

\[
g^*=\sum_{i=1}^{K}\alpha_i g_i,
\qquad
\alpha_i\ge0,\quad \sum_i\alpha_i=1,
\]

sao cho norm của tổ hợp được tối thiểu hóa:

\[
\min_{\alpha\in\Delta_K}
\left\|\sum_i\alpha_i g_i\right\|_2^2.
\]

Trong đó \(\Delta_K\) là simplex các weights hợp lệ. Ý tưởng multi-objective là tìm hướng cập nhật có xét đồng thời nhiều mục tiêu; điều kiện Pareto-stationary liên quan tới việc không còn hướng giảm đồng thời mọi objective trong xấp xỉ cục bộ.

MGDA có cơ sở multi-objective rõ ràng nhưng có thể cần giải bài toán tối ưu nhỏ trên K tasks mỗi bước. Nếu task gradients gần triệt tiêu, norm nhỏ không có nghĩa mọi task đều đã đạt chất lượng tốt.

### 7.8. CAGrad

Conflict-Averse Gradient Descent (CAGrad) tìm hướng cập nhật cân bằng giữa cải thiện loss trung bình và tránh làm xấu task có gradient bất lợi. Phương pháp xây dựng một regularized direction dựa trên average gradient và worst local task improvement.

CAGrad hướng tới trade-off giữa tối ưu mục tiêu trung bình và bảo vệ task trong điều kiện conflict. Cần dùng implementation/reference đúng với paper vì công thức, tham số và biến thể triển khai có thể khác nhau. Không xem CAGrad là một phép normalize gradient đơn giản.

### 7.9. PCGrad, GradNorm, MGDA và CAGrad khác nhau thế nào?

| Phương pháp | Vấn đề chính | Cơ chế | Có trực tiếp xử lý hướng conflict? |
| --- | --- | --- | --- |
| Static loss weights | Task importance/scale | Trọng số cố định | Không |
| Uncertainty weighting | Khác biệt noise/uncertainty | Học task weights | Không trực tiếp |
| GradNorm | Gradient magnitude và learning rates | Điều chỉnh weights theo norm | Không trực tiếp |
| DWA | Khác biệt tốc độ giảm loss | Điều chỉnh weights theo loss history | Không trực tiếp |
| PCGrad | Cặp gradient đối lập | Chiếu bỏ thành phần conflict | Có |
| MGDA | Nhiều objective đồng thời | Tìm tổ hợp lồi có norm nhỏ | Có xét hình học đa mục tiêu |
| CAGrad | Conflict và cải thiện average objective | Tối ưu hướng cân bằng | Có |

Không nên chọn phương pháp chỉ dựa vào tên. Hãy đo conflict, xác định task trade-off và so sánh trên cùng validation protocol.

## 8. Giải pháp ở mức kiến trúc và dữ liệu

### 8.1. Shared-bottom và task-specific layers

Nếu conflict tập trung ở các layer sâu, có thể:
- giữ một phần encoder chung;
- thêm task-specific blocks;
- tách head sâu hơn;
- dùng adapters hoặc low-rank modules;
- giảm mức chia sẻ giữa nhóm task khác nhau.

Tách toàn bộ backbone có thể giảm conflict nhưng mất lợi ích transfer và tăng số tham số.

### 8.2. Soft parameter sharing

Mỗi task có một nhánh riêng nhưng có regularization khuyến khích tham số gần nhau. Điều này cho phép các task chia sẻ kiến thức mà không buộc mọi gradient tác động trực tiếp lên cùng một vector tham số.

Trade-off là nhiều tham số hơn và cần chọn strength của regularization.

### 8.3. Cross-stitch, sluice và gated sharing

Các kiến trúc này học cách trộn representation giữa các task hoặc chọn mức chia sẻ theo layer/channel. Chúng có thể thích nghi với task similarity nhưng tăng độ phức tạp và cần dữ liệu đủ lớn để học sharing pattern.

### 8.4. Task grouping

Nếu một số task có gradient thường cùng hướng, có thể nhóm chúng vào shared branch; task có conflict mạnh có thể dùng branch riêng hoặc chia sẻ ít hơn.

Grouping phải dựa trên:
- gradient statistics qua nhiều giai đoạn;
- task semantics;
- downstream metrics;
- data/domain overlap.

Không nhóm chỉ từ một minibatch hoặc một cosine matrix.

### 8.5. Sampling và dữ liệu

Một task có thể tạo gradient bất thường vì:
- batch có quá ít label;
- missing labels tập trung ở một nhóm;
- task sampler quá lệch;
- chất lượng annotation thấp;
- distribution khác nhau giữa task datasets.

Cần kiểm tra task sampling, label masks, data balance và preprocessing trước khi thay thuật toán tối ưu.

## 9. Quy trình chẩn đoán gradient conflict

1. **Xác định shared parameters:** liệt kê đúng layer mà nhiều task cùng cập nhật.
2. **Khóa loss protocol:** xác định reduction, masks, target scaling và task weights.
3. **Tạo cùng minibatch context:** lấy gradient task trên cùng forward/data context khi có thể.
4. **Tính raw task gradients:** trước gradient surgery và ghi rõ AMP/clipping state.
5. **Đo norm:** xác định task nào có magnitude chi phối.
6. **Đo dot/cosine:** xác định cặp task có hướng đối lập.
7. **Đo theo layer:** tìm vị trí conflict tập trung.
8. **Theo dõi qua thời gian:** dùng nhiều batches/epochs và nhiều seed.
9. **Liên hệ với metric:** kiểm tra task nào thực sự suy giảm hoặc negative transfer.
10. **Chọn can thiệp nhỏ nhất:** weighting, sampling, PCGrad, MGDA hoặc kiến trúc chia sẻ.
11. **Ablation:** so baseline và từng phương pháp trên cùng compute/data budget.
12. **Đánh giá trade-off:** báo tất cả task metrics và Pareto trade-off.

## 10. Python: đo gradient norm và cosine similarity

Ví dụ dùng PyTorch. shared_parameters chỉ chứa các tham số dùng chung; task heads không được đưa vào danh sách này. Các task_losses phải được tạo từ cùng forward graph hoặc cùng minibatch context phù hợp.

~~~python
import torch


def flatten_task_gradients(task_losses, shared_parameters):
    params = list(shared_parameters)
    flat_grads = []

    for task_index, loss in enumerate(task_losses):
        grads = torch.autograd.grad(
            loss,
            params,
            retain_graph=(task_index < len(task_losses) - 1),
            allow_unused=True,
        )

        pieces = []
        for parameter, grad in zip(params, grads):
            if grad is None:
                pieces.append(torch.zeros_like(parameter).reshape(-1))
            else:
                pieces.append(grad.detach().reshape(-1))

        flat_grads.append(torch.cat(pieces))

    return flat_grads


def gradient_diagnostics(flat_grads, eps=1e-12):
    task_count = len(flat_grads)
    norms = torch.stack([
        torch.linalg.vector_norm(grad)
        for grad in flat_grads
    ])

    cosine = torch.full(
        (task_count, task_count),
        float("nan"),
        device=flat_grads[0].device,
        dtype=flat_grads[0].dtype,
    )
    dot = torch.zeros_like(cosine)

    for i in range(task_count):
        for j in range(task_count):
            dot[i, j] = torch.dot(flat_grads[i], flat_grads[j])

            denominator = norms[i] * norms[j]
            if denominator > eps:
                cosine[i, j] = dot[i, j] / denominator

    valid_pairs = []
    conflicting_pairs = []

    for i in range(task_count):
        for j in range(i + 1, task_count):
            if norms[i] > eps and norms[j] > eps:
                valid_pairs.append((i, j))
                if dot[i, j] < 0:
                    conflicting_pairs.append((i, j))

    conflict_rate = (
        len(conflicting_pairs) / len(valid_pairs)
        if valid_pairs else float("nan")
    )

    return {
        "norms": norms,
        "dot": dot,
        "cosine": cosine,
        "valid_pairs": valid_pairs,
        "conflicting_pairs": conflicting_pairs,
        "conflict_rate": conflict_rate,
    }
~~~

Cách gọi:

~~~python
# outputs = model(inputs)
# loss_a = criterion_a(outputs["a"], target_a)
# loss_b = criterion_b(outputs["b"], target_b)
# loss_c = criterion_c(outputs["c"], target_c)

shared_parameters = [
    parameter
    for parameter in model.shared_encoder.parameters()
    if parameter.requires_grad
]

task_losses = [loss_a, loss_b, loss_c]

flat_grads = flatten_task_gradients(
    task_losses,
    shared_parameters,
)

diagnostics = gradient_diagnostics(flat_grads)

print("norms:", diagnostics["norms"])
print("cosine matrix:", diagnostics["cosine"])
print("conflicting pairs:", diagnostics["conflicting_pairs"])
print("conflict rate:", diagnostics["conflict_rate"])
~~~

Hàm dùng autograd.grad để lấy gradient từng task mà không ghi trực tiếp vào parameter.grad. Gradient None được thay bằng vector zero vì task đó không phụ thuộc tham số tương ứng. Nếu một task không có label hợp lệ trong batch, nên đánh dấu task đó unavailable thay vì truyền loss giả bằng zero rồi đưa vào conflict statistics.

## 11. Python: PCGrad trên shared parameters

Đoạn code sau minh họa PCGrad với vector gradient đã flatten. Mỗi task gradient được chiếu lên gradient task khác khi dot product âm. Thứ tự các task khác được xáo trộn cho mỗi task.

~~~python
import torch


def pcgrad_project(flat_grads, eps=1e-12):
    projected = [grad.clone() for grad in flat_grads]
    task_count = len(flat_grads)

    for i in range(task_count):
        other_indices = [
            j for j in range(task_count) if j != i
        ]

        if other_indices:
            permutation = torch.randperm(len(other_indices)).tolist()
            other_indices = [
                other_indices[index] for index in permutation
            ]

        for j in other_indices:
            reference = flat_grads[j]
            current = projected[i]

            dot = torch.dot(current, reference)
            reference_norm_sq = torch.dot(reference, reference)

            if dot < 0 and reference_norm_sq > eps:
                projected[i] = (
                    current
                    - dot / (reference_norm_sq + eps) * reference
                )

    return projected


def assign_flat_gradient(parameters, flat_gradient):
    parameters = list(parameters)
    sizes = [parameter.numel() for parameter in parameters]
    chunks = torch.split(flat_gradient, sizes)

    for parameter, chunk in zip(parameters, chunks):
        parameter.grad = chunk.view_as(parameter).clone()
~~~

Ví dụ dưới đây lấy gradient từng task trên toàn bộ parameter registry trong cùng forward graph. PCGrad chỉ được áp dụng lên shared encoder; mỗi task head nhận gradient từ loss tương ứng. Giả định các head tách biệt và không chia sẻ tham số với nhau.

~~~python
optimizer.zero_grad(set_to_none=True)

outputs = model(inputs)
task_losses = [
    criterion_a(outputs["a"], target_a),
    criterion_b(outputs["b"], target_b),
    criterion_c(outputs["c"], target_c),
]

shared_parameters = [
    p for p in model.shared_encoder.parameters()
    if p.requires_grad
]
heads = [model.head_a, model.head_b, model.head_c]
head_parameters = [
    [p for p in head.parameters() if p.requires_grad]
    for head in heads
]

all_parameters = (
    shared_parameters
    + [p for group in head_parameters for p in group]
)
shared_count = len(shared_parameters)

all_task_grads = []
for task_index, loss in enumerate(task_losses):
    grads = torch.autograd.grad(
        loss,
        all_parameters,
        retain_graph=(task_index < len(task_losses) - 1),
        allow_unused=True,
    )
    all_task_grads.append([
        torch.zeros_like(parameter)
        if grad is None else grad.detach()
        for parameter, grad in zip(all_parameters, grads)
    ])

shared_flat_grads = [
    torch.cat([g.reshape(-1) for g in task_grads[:shared_count]])
    for task_grads in all_task_grads
]

projected = pcgrad_project(shared_flat_grads)
combined_shared = torch.stack(projected).sum(dim=0)
assign_flat_gradient(shared_parameters, combined_shared)

offset = shared_count
for task_index, parameters in enumerate(head_parameters):
    for parameter in parameters:
        grad = all_task_grads[task_index][offset]
        parameter.grad = grad.clone()
        offset += 1

torch.nn.utils.clip_grad_norm_(
    list(model.parameters()),
    max_norm=1.0,
)
optimizer.step()
~~~

Đoạn code này dùng tổng gradient đã chiếu trên shared encoder, tương ứng mục tiêu tổng loss không chia K. Nếu dùng task weights, cần xác định rõ weights được nhân vào loss trước khi lấy gradient hay áp dụng khi tổng hợp gradient; hai cách có thể cho kết quả khác nhau sau phép chiếu. Với task không có label trong batch, hãy loại task đó khỏi danh sách task đang hoạt động và cập nhật mapping head tương ứng. Trong production, cũng cần xử lý AMP/GradScaler và distributed training theo một protocol thống nhất.

## 12. Các lưu ý triển khai quan trọng

### 12.1. autograd.grad và graph retention

Mỗi lần lấy gradient có thể tiêu thụ computation graph. Nếu cần lấy gradient nhiều task từ cùng forward pass, phải đặt retain_graph=True cho các lần trước lần cuối. Giữ graph quá lâu làm tăng memory; không retain nếu không cần.

### 12.2. Gradient accumulation

Nếu dùng gradient accumulation qua nhiều microbatches, cần quyết định:
- tính conflict riêng từng microbatch rồi tổng hợp;
- hoặc tích lũy gradient mỗi task qua nhiều microbatch rồi mới project.

Hai cách không tương đương vì projection là phép biến đổi phi tuyến theo gradient. Ghi rõ protocol.

### 12.3. AMP và gradient scaling

Với automatic mixed precision, GradScaler nhân loss/gradient để tránh underflow. Nếu so cosine, nhân cùng một positive scale trên tất cả task không đổi cosine; nhưng scale khác nhau giữa task có thể làm norm/dot sai lệch. Khi so sánh raw gradients, unscale đúng cách và dùng cùng precision policy.

### 12.4. Gradient clipping

Clipping từng task trước projection khác với clipping gradient tổng sau projection. Cần chọn và ghi rõ thứ tự. Một protocol thường gặp là kết hợp task gradients, gán vào .grad, sau đó clip global norm rồi optimizer step.

### 12.5. Weight decay và optimizer state

PCGrad điều chỉnh gradient data-loss trên shared parameters. Weight decay, momentum hoặc Adam moments vẫn ảnh hưởng cập nhật thực tế. Cosine dương sau projection không bảo đảm parameter update cuối cùng luôn cải thiện mọi task.

Nếu dùng Adam/AdamW, optimizer biến đổi gradient qua moment estimates. Gradient surgery ở raw gradient space và conflict của actual parameter update là hai khái niệm liên quan nhưng không hoàn toàn giống nhau.

### 12.6. BatchNorm và trạng thái dùng chung

BatchNorm running statistics là trạng thái được cập nhật khi forward, không phải gradient parameter thông thường. Các task có phân phối batch khác nhau có thể làm running statistics lệch dù gradient cosine không âm. Cần xem normalization strategy, task-specific BN hoặc GroupNorm khi domain khác nhau.

### 12.7. Distributed training

Trong DDP, gradient từng task có thể cần all-reduce trước hoặc sau gradient surgery. Hai thứ tự này khác nhau nếu mỗi worker có minibatch/task availability khác nhau. Cần xác định task gradients được tổng hợp toàn worker như thế nào và tránh all-reduce lặp ngoài ý muốn.

## 13. Đánh giá phương pháp giảm conflict

### 13.1. Không chỉ so conflict rate

Một phương pháp có thể giảm conflict rate nhưng downstream metrics không cải thiện. Ngược lại, conflict rate có thể không giảm nhiều nhưng trade-off tổng thể tốt hơn.

Báo đồng thời:
- task metrics trên validation/test;
- loss curves từng task;
- gradient norms;
- cosine/conflict rate;
- training time và memory;
- số tham số;
- stability qua seed.

### 13.2. So sánh với single-task baselines

Để xác định negative transfer, so MTL với:
- model riêng cho từng task;
- shared-bottom baseline;
- task weights cố định;
- phương pháp gradient balancing/surgery;
- kiến trúc chia sẻ một phần.

Giữ compute budget và data split hợp lý. Single-task model có thể tốn nhiều tài nguyên hơn; cần công bố chênh lệch đó.

### 13.3. Pareto trade-off

Trong MTL, một mô hình có thể cải thiện task A nhưng làm task B giảm nhẹ. Không phải lúc nào tồn tại một checkpoint tốt nhất cho mọi task.

Có thể so các checkpoint trên không gian metric:
- một checkpoint Pareto-dominates checkpoint khác nếu không kém ở mọi task và tốt hơn ít nhất một task;
- Pareto frontier gồm các nghiệm không bị nghiệm khác dominate.

Chọn checkpoint theo yêu cầu sản phẩm, SLA hoặc chi phí sai số, không chỉ theo loss tổng tùy ý.

### 13.4. Ablation

Một thí nghiệm có thể so:

| Thí nghiệm | Cấu hình | Mục đích |
| --- | --- | --- |
| A | Shared encoder + equal loss weights | Baseline MTL |
| B | Tuned static weights | Kiểm tra loss balancing |
| C | GradNorm | Cân bằng gradient norms |
| D | PCGrad | Xử lý directional conflict |
| E | MGDA/CAGrad | So sánh multi-objective direction |
| F | Partial sharing/adapters | Kiểm tra kiến trúc |
| G | Single-task models | Mốc negative transfer |

Dùng cùng split, seed policy, optimizer budget và metric. Báo riêng từng task thay vì chỉ đưa average score.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đo gradient cả task heads | Conflict metric không phản ánh phần chia sẻ | Chỉ đo shared parameters |
| Dùng loss value thay gradient norm | Nhầm loss scale với update magnitude | Đo norm trực tiếp |
| Dùng dot product mà bỏ norm | Khó diễn giải ảnh hưởng độ lớn | Báo cosine và norm cùng nhau |
| Xem cosine âm một batch là kết luận | Bỏ qua stochasticity | Theo dõi nhiều batch/seed |
| Xem mọi conflict là xấu | Có thể loại bỏ regularization hữu ích | Đối chiếu downstream metrics |
| Dùng GradNorm như gradient surgery | Nhầm magnitude balancing với direction correction | Phân biệt mục tiêu phương pháp |
| Dùng PCGrad trên toàn model | Can thiệp task-specific head không cần thiết | Project shared subset |
| Quên task không có label | Gradient zero giả làm sai conflict rate | Dùng task availability mask |
| Gọi autograd.grad sau khi graph đã giải phóng | Runtime error | Quản lý retain_graph |
| Gán .grad nhiều lần cho cùng tham số | Mất gradient hoặc overwrite | Registry và assign một lần |
| Không tính gradient của head riêng | Head không được cập nhật | Giữ task-specific gradients |
| AMP scale không nhất quán | Norm/dot không còn so sánh trực tiếp | Unscale và chuẩn hóa protocol |
| Clipping sai thứ tự | Kết quả khác thuật toán dự định | Ghi rõ clipping policy |
| Không so single-task baseline | Không biết có negative transfer | Chạy baseline riêng |
| Chỉ tối ưu conflict rate | Có thể không cải thiện task metrics | Đánh giá toàn bộ trade-off |
| Chia sẻ quá nhiều layer | Task-specific feature bị triệt tiêu | Thử partial sharing/adapters |
| Task sampling lệch | Gradient thống kê không đại diện | Cân bằng sampling và log support |

## 15. Quy trình thực nghiệm đề xuất

1. **Định nghĩa tasks:** mô tả input, target, loss và metric của từng task.
2. **Xác định shared parameters:** ghi rõ layer nào dùng chung và head nào riêng.
3. **Kiểm tra dữ liệu:** label availability, sampling ratio, domain và preprocessing.
4. **Tạo baseline:** equal weights và shared encoder cơ bản.
5. **Đo gradient:** norm, dot product, cosine và conflict rate theo layer.
6. **Theo dõi theo thời gian:** log nhiều minibatch và epoch, nhiều seed.
7. **Chẩn đoán:** phân biệt scale imbalance, directional conflict và data issue.
8. **Chọn phương pháp:** static weights, uncertainty weighting, GradNorm, PCGrad, MGDA/CAGrad hoặc partial sharing.
9. **Huấn luyện đối chứng:** cùng split và budget.
10. **Đánh giá task-wise:** metric từng task, group và điều kiện dữ liệu.
11. **Ablation:** bỏ từng thành phần hoặc thay hyperparameter.
12. **Chọn checkpoint:** dựa trên mục tiêu sản phẩm và Pareto trade-off.
13. **Lưu artifact:** task weights, shared parameter registry, optimizer state, config và seed.
14. **Báo cáo:** nêu cả cải thiện, suy giảm, chi phí và giới hạn.

### 15.1. Bảng log tối thiểu

| Trường | Nội dung |
| --- | --- |
| global_step/epoch | Thời điểm đo |
| task_names | Danh sách task |
| shared_parameter_scope | Layer/parameter group được đo |
| loss_per_task | Loss từng task và reduction |
| valid_count_per_task | Số nhãn hợp lệ |
| gradient_norms | Norm từng task |
| pairwise_dot | Dot product theo cặp |
| pairwise_cosine | Cosine similarity theo cặp |
| conflict_rate | Tỷ lệ cặp dot âm |
| task_weights | Trọng số loss hiện tại |
| optimizer/config | Optimizer, LR, AMP, clipping |
| validation_metrics | Metric riêng từng task |
| runtime/memory | Chi phí tính toán |

## 16. Bài tập và tự đối chiếu

### 16.1. Đề bài

1. Trong MTL, vì sao gradient conflict thường được đo trên shared parameters thay vì toàn bộ tham số model?
2. Cho \(g_1=[1,0]\), \(g_2=[-1,0]\). Tính dot product và cosine similarity. Diễn giải.
3. Cho \(g_1=[1,0]\), \(g_2=[0,2]\). Cặp gradient này conflict theo tiêu chí dot product âm không?
4. Hai task có cosine bằng 0,8 nhưng norm lần lượt là 100 và 1. Vấn đề nào cần được xem xét?
5. Vì sao loss task A lớn hơn loss task B không đủ để kết luận gradient A lớn hơn?
6. Một cặp task có cosine âm ở 20% minibatch nhưng cả hai task đều tốt hơn single-task baseline. Có cần áp dụng PCGrad ngay không?
7. GradNorm chủ yếu cân bằng điều gì? Nó có bảo đảm loại bỏ negative cosine không?
8. PCGrad làm gì khi \(g_i^\top g_j<0\)? Viết công thức projection.
9. MGDA tìm tổ hợp gradient với ràng buộc nào trên hệ số alpha?
10. Một task không có label hợp lệ trong minibatch. Nên đưa gradient zero của task đó vào conflict rate không? Vì sao?
11. Vì sao cần đo conflict theo layer?
12. Nêu hai lý do khiến PCGrad validation tốt hơn nhưng training chậm hơn.
13. Nếu conflict cao nhưng downstream metrics không giảm, nên diễn giải thế nào?
14. Vì sao cần so MTL với single-task baselines?
15. Nêu một trường hợp partial sharing có thể phù hợp hơn PCGrad.

### 16.2. Tự đối chiếu

1. Task-specific heads không dùng chung tham số nên gradient của chúng không kéo cùng một vector tham số. Conflict ảnh hưởng trực tiếp tới shared representation; vì vậy cần đo trên đúng tập tham số chung.
2. Dot product là \(-1\); norm mỗi vector bằng 1 nên cosine là \(-1\). Hai gradient ngược hướng hoàn toàn.
3. Dot product bằng 0, nên không conflict theo tiêu chí dot âm; chúng trực giao.
4. Có thể có gradient magnitude imbalance: task thứ nhất có norm lớn hơn rất nhiều và chi phối update dù hướng tương thích. Cần xem weighting và norm ratio.
5. Loss scale, reduction, số output và độ nhạy tham số khác nhau. Gradient phải được tính trực tiếp.
6. Chưa nhất thiết. Conflict có thể cục bộ nhưng MTL vẫn có transfer tốt. Cần xem task-wise metrics, stability và ablation trước khi thêm overhead.
7. GradNorm cân bằng gradient norms và relative training rates. Nó không bảo đảm cosine giữa các task gradients không âm.
8. Khi dot âm, thay \(g_i\) bằng \(g_i-(g_i^\top g_j/\|g_j\|^2)g_j\), loại bỏ thành phần chống lại \(g_j\).
9. \(\alpha_i\ge0\) và tổng các alpha bằng 1; MGDA tối thiểu hóa norm của tổ hợp lồi gradient.
10. Không nên coi là một gradient quan sát hợp lệ. Task unavailable phải được mask khỏi cặp thống kê; zero do không có label khác với gradient thực sự bằng zero.
11. Conflict có thể tập trung ở một số block. Đo layer-wise giúp quyết định tách layer, thêm adapter hoặc thay sharing.
12. Phải tính gradient riêng từng task và thực hiện projection theo cặp; điều này tăng backward passes, memory và chi phí xử lý.
13. Xung đột cục bộ chưa chắc gây negative transfer. Nếu task metrics và generalization tốt, có thể chấp nhận trade-off thay vì tối ưu cosine bằng mọi giá.
14. Single-task baseline cho biết học chung có giúp hay gây negative transfer so với mô hình tối ưu riêng cho mỗi task.
15. Nếu task cần representation sâu khác nhau, hoặc conflict tập trung ở một số layer liên tục, tách một phần backbone/adapter có thể giữ chia sẻ ở feature chung mà tránh ép task dùng chung mọi biểu diễn.

## 17. Checklist phát hiện và xử lý gradient conflict

- [ ] Đã định nghĩa rõ từng task, loss, metric và label availability.
- [ ] Đã xác định shared parameter set; task heads được tách khỏi phép đo.
- [ ] Đã thống nhất loss reduction, target scaling và task weighting.
- [ ] Đã đo gradient norm từng task.
- [ ] Đã tính pairwise dot product và cosine similarity.
- [ ] Đã bỏ qua cặp gradient unavailable hoặc norm gần zero.
- [ ] Đã theo dõi conflict rate qua nhiều minibatch và epoch.
- [ ] Đã kiểm tra conflict theo layer/parameter group.
- [ ] Đã phân biệt magnitude imbalance với directional conflict.
- [ ] Đã kiểm tra task sampling, label masks và data quality.
- [ ] Đã so sánh với equal-weight và single-task baselines.
- [ ] Đã chọn đúng phương pháp theo vấn đề: weighting, GradNorm, PCGrad, MGDA/CAGrad hoặc partial sharing.
- [ ] Đã xử lý retain_graph, AMP, clipping và optimizer state đúng protocol.
- [ ] Đã đánh giá metric riêng từng task và trade-off Pareto.
- [ ] Đã đo runtime, memory và stability qua seed.
- [ ] Đã lưu config, task weights, shared scope và gradient diagnostics.

**Kết luận:** Gradient conflict là sự đối lập giữa hướng gradient của các tác vụ trên phần tham số dùng chung. Dot product và cosine similarity giúp phát hiện hướng xung đột; gradient norm giúp nhận ra task nào đang chi phối độ lớn cập nhật. Cần đo theo layer và qua nhiều minibatch, sau đó đối chiếu với metric từng task để xác định xung đột có thực sự gây negative transfer hay không. GradNorm chủ yếu cân bằng magnitude/tốc độ học, còn PCGrad chiếu bỏ thành phần gradient đối lập; MGDA và CAGrad tiếp cận bài toán theo tối ưu đa mục tiêu. Lựa chọn cuối cùng phải dựa trên chất lượng của mọi tác vụ, chi phí tính toán và yêu cầu triển khai.
