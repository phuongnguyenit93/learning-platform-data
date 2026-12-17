# Đánh giá độ ổn định, tính trung thực và sanity check của phương pháp giải thích

Một phương pháp giải thích mô hình có thể tạo ra heatmap đẹp, vùng nổi bật hợp lý hoặc danh sách feature nghe có vẻ thuyết phục. Nhưng hình thức dễ hiểu chưa chứng minh rằng giải thích phản ánh đúng cách mô hình tạo dự đoán. Một bản giải thích cũng có thể thay đổi mạnh chỉ vì thêm một lượng nhiễu nhỏ vào input, hoặc gần như không đổi ngay cả khi các tham số đã học của mô hình bị phá hủy.

Để đánh giá phương pháp giải thích (explainability/XAI), cần tách ít nhất ba câu hỏi:

- **Độ ổn định (stability):** giải thích có giữ được cấu trúc hợp lý khi input thay đổi nhẹ theo cách không làm đổi ý nghĩa, hoặc khi chạy lại cùng quy trình hay không?
- **Tính trung thực (faithfulness):** giải thích có phản ánh hành vi thực tế của mô hình đang được giải thích hay không?
- **Sanity check:** phương pháp giải thích có thực sự phụ thuộc vào mô hình đã học và dữ liệu huấn luyện, đồng thời được triển khai đúng hay không?

Ba thuộc tính này liên quan nhưng không thay thế nhau. Một giải thích ổn định có thể ổn định vì chỉ vẽ cạnh ảnh và bỏ qua mô hình. Một giải thích trung thực với mô hình có thể rất khó hiểu với con người. Một phương pháp vượt qua randomization sanity checks vẫn có thể không ổn định hoặc không hữu ích cho quyết định thực tế.

Bài học này trình bày cách xây dựng protocol đánh giá cho saliency maps, feature attribution, perturbation-based explanations và surrogate explanations; cách dùng deletion/insertion, infidelity, sensitivity và randomization tests; cùng các ví dụ PyTorch để kiểm tra giải thích có hệ thống.

Bài học thuộc chương **Giải thích mô hình** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Không kết luận một explainer tốt chỉ từ một hình minh họa. Hãy kiểm tra stability, faithfulness và sanity checks trên nhiều mẫu, nhiều seeds, nhiều điều kiện perturbation và các mô hình đối chứng; luôn ghi rõ output, baseline, feature grouping và intervention được dùng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt stability, faithfulness, plausibility và usefulness.
2. Xác định rõ mô hình, input, output target và dạng explanation cần đánh giá.
3. Đo độ ổn định của attribution dưới input perturbations có giữ ngữ nghĩa.
4. Đánh giá độ lặp lại qua seeds, checkpoint và cách triển khai.
5. Dùng rank correlation, cosine similarity, top-k overlap và local sensitivity.
6. Thiết kế deletion/insertion tests và hiểu cách chọn baseline.
7. Đánh giá comprehensiveness, sufficiency, infidelity và sensitivity-n.
8. Thực hiện model parameter randomization và label randomization sanity checks.
9. Phân biệt sanity checks với bằng chứng đầy đủ về faithfulness.
10. Nhận diện ảnh hưởng của feature correlation, redundancy và OOD perturbations.
11. Kiểm tra baseline/reference, target score và feature grouping.
12. Viết PyTorch code cho saliency, Integrated Gradients và deletion curves.
13. Thiết kế đánh giá paired, bootstrap và nhiều training seeds.
14. Viết báo cáo giải thích mô hình có giới hạn và tiêu chí chấp nhận rõ ràng.

## 2. Đối tượng được giải thích và câu hỏi đánh giá

Trước khi đo metric, cần xác định chính xác explanation đang nói về điều gì. Một explanation thường phụ thuộc vào:

\[
E(f,x,c;\eta),
\]

trong đó:

- \(f\): mô hình được giải thích;
- \(x\): input;
- \(c\): output/target cần giải thích, ví dụ class logit hoặc regression score;
- \(\eta\): cấu hình explainer, baseline, số samples, perturbation distribution, layer được chọn và các tham số khác.

Nếu thay đổi target class, baseline hoặc layer, explanation có thể thay đổi dù model và input giữ nguyên. Do đó, mọi phép so sánh phải khóa hoặc ghi lại các yếu tố này.

### 2.1. Local explanation

Giải thích một dự đoán cụ thể \(f(x)\). Ví dụ, vì sao ảnh này được phân loại là lỗi; token nào làm sentiment score tăng; thời điểm nào ảnh hưởng forecast.

### 2.2. Global explanation

Tóm tắt hành vi mô hình trên một tập dữ liệu, ví dụ feature importance trung bình, nhóm quy tắc hoặc concept quan trọng. Global explanation cần được đánh giá trên sample đại diện, tránh để một nhóm lớn che khuất nhóm nhỏ.

### 2.3. Feature attribution

Gán điểm đóng góp cho từng feature, pixel, token, timestep hoặc node. Attribution có thể có dấu (tăng/giảm output) hoặc chỉ có độ lớn.

### 2.4. Example-based và surrogate explanation

Example-based methods đưa ra mẫu tương tự hoặc phản thực; surrogate methods như LIME xấp xỉ hành vi model quanh một input. Với surrogate, cần đánh giá cả local fidelity và độ ổn định của quá trình lấy mẫu/fit surrogate.

## 3. Stability, faithfulness, plausibility và usefulness

| Thuộc tính | Câu hỏi chính | Ví dụ phép đo |
|---|---|---|
| Stability | Input/seed thay đổi nhẹ thì explanation thay đổi bao nhiêu? | Rank correlation, top-k overlap |
| Faithfulness | Explanation có phản ánh model behavior không? | Deletion/insertion, infidelity |
| Plausibility | Explanation có phù hợp với kiến thức/con người mong đợi không? | Human review, expert agreement |
| Usefulness | Explanation có giúp người dùng kiểm tra hoặc hành động tốt hơn không? | User study, task performance |
| Completeness | Explanation có tái tạo/giải thích đủ output theo định nghĩa phương pháp không? | IG completeness residual, surrogate fidelity |

Không nên dùng plausibility thay cho faithfulness. Một heatmap tập trung vào vật thể chính có thể hợp lý với con người nhưng mô hình thực tế lại dựa vào watermark hoặc background. Ngược lại, một explanation trung thực có thể chỉ ra shortcut feature mà con người không mong muốn.

## 4. Độ ổn định của giải thích

### 4.1. Stability theo input

Với một input \(x\) và biến đổi nhỏ \(\delta\), so sánh:

\[
E(f,x)
\quad\text{và}\quad
E(f,x+\delta).
\]

Nếu \(\delta\) không làm thay đổi ý nghĩa hoặc target prediction, explanation thường được kỳ vọng không biến động tùy tiện. Tuy nhiên, kỳ vọng cụ thể phụ thuộc modality và phương pháp.

### 4.2. Stability theo phép biến đổi ngữ nghĩa

Với transformation \(g\), explanation trên input đã biến đổi có thể cần được biến đổi tương ứng:

\[
E(f,g(x))\approx T_g(E(f,x)),
\]

trong đó \(T_g\) ánh xạ explanation về hệ tọa độ mới. Ví dụ, khi dịch ảnh sang phải, saliency map cũng nên dịch tương ứng; với văn bản, đổi cách viết nhưng giữ nghĩa có thể cần giữ các cụm quan trọng tương ứng.

### 4.3. Invariance và equivariance

- **Invariance:** explanation gần như không đổi dưới phép biến đổi được cho là không ảnh hưởng đến ý nghĩa.
- **Equivariance:** explanation biến đổi theo input một cách có cấu trúc, ví dụ heatmap dịch chuyển cùng ảnh.

Không áp đặt invariance cho mọi transformation. Với bài toán nhận dạng hướng chữ, lật ảnh có thể đổi nhãn; với dự báo chuỗi thời gian, dịch thời điểm có thể làm đổi ý nghĩa.

### 4.4. Stability theo seed và checkpoint

Huấn luyện lại model với seed khác có thể tạo mô hình có prediction tương tự nhưng attribution khác. Cần phân biệt:

- Cùng một model, explainer chạy lại;
- Cùng architecture và data, model huấn luyện bằng seed khác;
- Checkpoint khác nhau trong cùng training run;
- Explainer dùng sample/perturbation randomness khác.

Đây là các nguồn biến thiên khác nhau, nên báo riêng.

## 5. Thiết kế perturbation để đo stability

### 5.1. Perturbation nhỏ và có kiểm soát

Ví dụ:

- Ảnh: thay đổi brightness nhẹ, sensor noise nhỏ, crop/translation giữ vật thể;
- Audio: noise mức thấp, gain change, room response nhẹ;
- Text: thay đổi whitespace, casing hoặc paraphrase giữ nghĩa;
- Time series: jitter nhỏ, missing points ở mức không làm đổi target;
- Graph: perturb feature nhẹ hoặc edge perturbation chỉ khi semantics được bảo toàn.

### 5.2. Kiểm tra prediction trước khi so explanation

Nếu prediction thay đổi class hoặc score mạnh, explanation cũng có thể thay đổi hợp lý. Nên báo hai kết quả:

1. Stability khi prediction vẫn nhất quán;
2. Stability trên toàn bộ samples, kể cả các trường hợp model prediction không ổn định.

Đừng loại bỏ âm thầm những trường hợp prediction đổi; đó có thể là dấu hiệu model không robust.

### 5.3. Perturbation giữ nhãn không đồng nghĩa giữ output

Một transformation có thể giữ ground-truth label nhưng làm model score thay đổi. Khi đánh giá explanation, ghi rõ điều kiện: giữ nhãn thật, giữ predicted class hay giữ target score trong một tolerance.

### 5.4. Không dùng perturbation tùy tiện

Thêm noise quá mạnh, xóa từ phủ định, cắt mất vật thể hoặc xóa node cầu nối có thể làm đổi task semantics. Khi đó, thay đổi explanation không nhất thiết là instability.

## 6. Metrics cho stability của attribution

Giả sử attribution map được flatten thành vector \(a\) và \(b\), cùng thứ tự feature.

### 6.1. Cosine similarity

\[
\operatorname{CosSim}(a,b)
=
\frac{a^\top b}{\|a\|_2\|b\|_2+\epsilon}.
\]

Cosine đo hướng tương đối, ít nhạy với scale. Vì vậy, nên báo thêm attribution magnitude nếu độ lớn cũng quan trọng.

### 6.2. Spearman rank correlation

Spearman đo tương quan thứ hạng giữa feature importance. Nó hữu ích khi điều quan tâm là thứ tự feature hơn trị số attribution tuyệt đối. Có thể dùng Kendall tau như một phép đo bổ sung.

### 6.3. Top-k overlap

Với hai tập top-k feature \(A_k,B_k\):

\[
\operatorname{Overlap@k}
=
\frac{|A_k\cap B_k|}{k}.
\]

Jaccard:

\[
J(A_k,B_k)=
\frac{|A_k\cap B_k|}{|A_k\cup B_k|}.
\]

Top-k overlap dễ diễn giải nhưng phụ thuộc k; nên báo nhiều k hoặc một đường cong theo k.

### 6.4. Local sensitivity

Một dạng normalized sensitivity:

\[
S_E(x,\delta)=
\frac{\|E(f,x+\delta)-T_g(E(f,x))\|_p}
{\|\delta\|_p+\epsilon}.
\]

Giá trị thấp hơn thường biểu thị explanation ít thay đổi theo perturbation đã chọn. Phải định nghĩa chuẩn hóa và transformation \(T_g\) rõ ràng.

### 6.5. Attribution scale và sign

Nếu attribution có dấu, không nên chỉ so absolute maps vì có thể bỏ mất việc feature đổi từ hỗ trợ sang chống lại prediction. Báo riêng signed similarity, magnitude similarity và ranking nếu phù hợp.

### 6.6. Spatial/temporal localization

Với explanation map cần định vị vùng, có thể đo IoU, Dice hoặc pointing game với vùng annotation. Đây chủ yếu là đánh giá localization/plausibility hoặc task-specific relevance; không tự chứng minh faithfulness với model.

## 7. Độ lặp lại và reproducibility của explainer

### 7.1. Explainer có randomness

LIME, KernelSHAP và các perturbation methods có thể lấy mẫu ngẫu nhiên. Chạy nhiều seeds để đo phương sai attribution, giữ nguyên model/input/target và thay chỉ random seed.

### 7.2. Model có randomness

Để đánh giá explanation giữa các lần huấn luyện, dùng cùng data split và protocol nhưng nhiều training seeds. So sánh prediction agreement trước rồi mới phân tích attribution agreement.

### 7.3. Implementation differences

Thay preprocessing, interpolation, baseline, layer hook hoặc cách aggregate channels có thể tạo explanation khác. Ghi version thư viện, model checkpoint hash, preprocessing, target và explainer parameters.

### 7.4. Báo cáo distribution

Không chỉ báo một cặp cosine similarity. Hãy báo mean, median, quantiles, confidence interval và các trường hợp bất ổn nhất.

## 8. Tính trung thực của giải thích (faithfulness)

### 8.1. Định nghĩa vận hành

Một explanation faithful nếu các feature được đánh giá là quan trọng thực sự có quan hệ với output của mô hình theo một phép kiểm tra/intervention đã xác định.

Faithfulness luôn phụ thuộc cách định nghĩa feature, baseline, target output và intervention. Nó là thuộc tính của cặp (model, explainer) dưới protocol cụ thể, không phải nhãn tuyệt đối độc lập với phép đo.

### 8.2. Model behavior, không phải thế giới nhân quả

Attribution thường giải thích model đã dùng tín hiệu nào, không tự động cho biết nguyên nhân ngoài đời thực. Nếu model dựa vào một watermark tương quan với class, explanation faithful có thể chỉ ra watermark. Muốn kết luận quan hệ nhân quả trong thế giới cần thiết kế causal intervention và giả định riêng.

### 8.3. Local fidelity và global fidelity

Surrogate local như LIME cần xấp xỉ model trong neighborhood của input. Global explanation cần đại diện hành vi trên toàn phân phối. Local fidelity cao không bảo đảm global fidelity và ngược lại.

### 8.4. Target score phải được cố định

Có thể giải thích class logit, probability, margin giữa hai class, loss hoặc regression output. Các target này có thể cho attribution khác nhau. Ghi rõ target scalar nào được dùng trong mọi metric.

## 9. Deletion test

### 9.1. Ý tưởng

Xếp hạng feature theo attribution. Lần lượt xóa các feature quan trọng nhất khỏi input và đo output target của model.

Nếu feature được xếp hạng thật sự quan trọng, xóa chúng nên làm target score giảm nhanh hơn một thứ tự xóa ngẫu nhiên hoặc thứ tự ít quan trọng.

### 9.2. Deletion curve

Với tỷ lệ feature bị xóa \(r\), đo:

\[
s_{\mathrm{del}}(r)=f_c(x_{\mathrm{del}(r)}).
\]

Vẽ score theo r. Với target score càng cao càng tốt, curve giảm nhanh cho thấy ranking có khả năng phản ánh độ nhạy của model với intervention đó.

### 9.3. Area under deletion curve

Có thể tính AUC bằng quy tắc hình thang. AUC thấp hơn thường tốt hơn trong deletion protocol đã định nghĩa, nhưng không thể so sánh nếu baseline, số bước, feature grouping hoặc score khác nhau.

### 9.4. Random ordering baseline

So sánh với thứ tự xóa ngẫu nhiên và thứ tự xóa từ attribution đảo ngược. Một explanation có ích nên vượt baseline phù hợp trên nhiều mẫu, không chỉ một ví dụ.

## 10. Insertion test

### 10.1. Ý tưởng

Bắt đầu từ baseline input, lần lượt khôi phục các feature theo thứ tự attribution từ quan trọng cao xuống thấp. Đo target score tăng nhanh đến đâu.

\[
s_{\mathrm{ins}}(r)=f_c(x_{\mathrm{ins}(r)}).
\]

### 10.2. Diễn giải

Trong protocol thông thường, insertion AUC cao hơn cho thấy các feature được thêm trước giúp khôi phục target score nhanh hơn. Tuy nhiên, kết quả phụ thuộc baseline và cách feature được khôi phục.

### 10.3. Deletion và insertion bổ trợ nhau

Deletion kiểm tra việc loại bỏ feature khỏi input đầy đủ; insertion kiểm tra việc thêm feature vào input nền. Cả hai có thể cho kết luận khác nhau vì baseline và interaction giữa feature khác nhau.

### 10.4. Chọn baseline

Các baseline thường gặp gồm zero/black image, mean image, blur, inpainting hoặc token mask. Không có baseline đúng cho mọi task. Baseline không thực tế có thể tạo artifact mà model chưa từng gặp.

## 11. AOPC, comprehensiveness và sufficiency

### 11.1. Average Output Probability Change

AOPC đo trung bình thay đổi target score khi lần lượt xóa top-k features:

\[
AOPC=
\frac1K\sum_{k=1}^{K}
\left[f_c(x)-f_c(x_{\setminus A_k})\right].
\]

AOPC cao hơn thường có nghĩa top-k features có ảnh hưởng lớn trong deletion setup. Cần báo k, baseline và target score.

### 11.2. Comprehensiveness

Với rationale/feature set R:

\[
Comp(R)=f_c(x)-f_c(x_{\setminus R}).
\]

Giá trị lớn cho thấy loại bỏ R làm target score giảm đáng kể.

### 11.3. Sufficiency

Một quy ước phổ biến:

\[
Suff(R)=f_c(x)-f_c(x_R).
\]

Giá trị gần 0 cho thấy chỉ giữ R vẫn duy trì score gần input gốc. Một số tài liệu định nghĩa sufficiency với dấu hoặc loss khác; phải ghi công thức và hướng tốt/xấu cụ thể.

### 11.4. Cần đọc hai metric cùng nhau

Một rationale có thể comprehensive nhưng không sufficient nếu còn nhiều feature khác cũng cần thiết. Ngược lại, rationale sufficient có thể chứa nhiều feature dư thừa. Đánh giá cả hai và kiểm tra độ dài rationale.

## 12. Infidelity và Sensitivity-n

### 12.1. Infidelity

Với attribution vector \(\Phi(x)\) và perturbation \(\delta\), một định nghĩa phổ biến:

\[
\operatorname{Infidelity}(\Phi,f,x)
=
\mathbb E_{\delta\sim\mathcal D}
\left[
\delta^\top\Phi(x)
-
(f(x)-f(x-\delta))
\right]^2.
\]

Infidelity đo mức độ attribution dự đoán được thay đổi output dưới phân phối perturbation \(\mathcal D\). Giá trị thấp hơn tốt hơn trong đúng phân phối đã chọn.

### 12.2. Phân phối perturbation quyết định ý nghĩa

Nếu \(\mathcal D\) chỉ gồm noise nhỏ, infidelity đánh giá local response. Nếu \(\mathcal D\) gồm xóa feature groups, nó đo response dưới các interventions khác. Phải mô tả perturbation distribution; không so điểm infidelity khi \(\mathcal D\) khác nhau.

### 12.3. Sensitivity-n

Sensitivity-n kiểm tra tổng attribution của một nhóm n features có phù hợp với thay đổi output khi nhóm đó bị thay thế bằng baseline hay không. Một dạng:

\[
Sens_n(\Phi,f,x)=
\mathbb E_{S:|S|=n}
\left[
\sum_{i\in S}\Phi_i(x)
-
(f(x)-f(x_{\setminus S}))
\right]^2.
\]

Dấu và cách xây input \(x_{\setminus S}\) cần nhất quán với attribution convention. Giá trị thấp hơn cho thấy tổng attribution phù hợp hơn với output change trong thiết kế này.

### 12.4. Giới hạn

Infidelity và sensitivity-n đều phụ thuộc baseline/intervention và có thể bị ảnh hưởng bởi feature interaction. Một attribution phân bổ đóng góp cho feature tương quan có thể không khớp phép xóa độc lập.

## 13. Sanity check bằng randomization của model parameters

### 13.1. Câu hỏi

Nếu model chưa học hoặc các tham số học được bị phá hủy, explanation có thay đổi tương ứng không? Một explainer chỉ phản ánh edges/textures của input mà gần như bỏ qua learned parameters có thể tạo ra hình ảnh đẹp nhưng không giải thích model cụ thể.

### 13.2. Progressive parameter randomization

Có thể randomize từng layer hoặc block, từ output layer về input layer, rồi tính lại explanation sau mỗi bước. Ghi similarity giữa explanation gốc và explanation sau randomization.

### 13.3. Kỳ vọng

Khi các phần tham số quan trọng bị randomize, explanation thường phải thay đổi đáng kể nếu explainer nhạy với model. Không yêu cầu mọi attribution biến mất hoàn toàn; kiến trúc và input prior vẫn có thể tạo cấu trúc.

### 13.4. So sánh bằng metric

Dùng cosine similarity, Spearman rank correlation hoặc top-k overlap giữa explanation gốc và explanation sau randomization. Đồng thời theo dõi prediction change để hiểu mức độ model đã bị phá hủy.

### 13.5. Randomize layer có kiểm soát

Giữ input, preprocessing, target index và explainer configuration cố định. Nếu model có normalization buffers, cần xác định reset/copy chúng thế nào. Ghi rõ layer nào được randomize và thứ tự.

## 14. Sanity check bằng label randomization

### 14.1. Thiết lập

Huấn luyện cùng architecture và pipeline trên training labels bị shuffle ngẫu nhiên, sau đó tạo explanation cho các samples tương ứng.

### 14.2. Kỳ vọng

Nếu model học các nhãn ngẫu nhiên, explanation không nên tiếp tục cho thấy cùng một cấu trúc semantic như model được huấn luyện đúng nhãn mà không có lý do. Attribution cần phản ánh mapping mà model thực sự học.

### 14.3. Cách so sánh

- Explanation của model đúng nhãn và model shuffled-label;
- Explanation của model shuffled-label qua nhiều seeds;
- Similarity của top features;
- Prediction behavior và train/validation performance;
- Mức độ explanation thay đổi khi randomize labels.

### 14.4. Lưu ý

Mô hình có thể ghi nhớ random labels; sanity check không yêu cầu prediction trở nên ngẫu nhiên trên training samples. Điều cần kiểm tra là explainer có phản ứng với việc thay đổi quan hệ dữ liệu-label hay không, thay vì luôn tạo ra heatmap giống nhau.

## 15. Sanity check cho implementation và axioms

### 15.1. Gradient finite-difference

So sánh gradient autograd với xấp xỉ sai phân hữu hạn:

\[
\frac{\partial f}{\partial x_i}
\approx
\frac{f(x+\epsilon e_i)-f(x-\epsilon e_i)}{2\epsilon}.
\]

Chỉ kiểm tra trên một số feature và chọn epsilon hợp lý; sai số số học, saturation và non-smooth activations có thể ảnh hưởng kết quả.

### 15.2. Integrated Gradients completeness

Integrated Gradients có tính chất completeness theo giới hạn tích phân:

\[
\sum_i IG_i(x)
\approx f(x)-f(x').
\]

Với số bước hữu hạn, có approximation error. Residual lớn có thể cho biết steps quá ít, baseline không phù hợp với cách diễn giải hoặc implementation sai.

### 15.3. Input invariance

Nếu một phép biến đổi đầu vào và phép điều chỉnh model tương ứng giữ nguyên hàm dự đoán, explanation của phương pháp được kỳ vọng đáp ứng tính chất invariance tương ứng. Đây là test implementation cho một số explainer, không phải yêu cầu áp dụng máy móc cho mọi method.

### 15.4. Parameterization checks

Hai biểu diễn tham số có thể mô tả cùng một hàm model. Một explanation phụ thuộc vào parameterization thay vì function behavior có thể không đạt tính chất mong muốn. Chọn test phù hợp với phương pháp và kiến trúc.

### 15.5. Numerical checks

Kiểm tra NaN/Inf, gradient bằng zero ngoài dự kiến, tensor shape, channel aggregation, interpolation và việc model đang ở eval/train mode đúng yêu cầu.

## 16. So sánh các nhóm phương pháp giải thích

| Phương pháp | Output | Điểm mạnh | Rủi ro cần kiểm tra |
|---|---|---|---|
| Gradient/Saliency | Gradient theo input | Nhanh, local | Gradient saturation/noise |
| Integrated Gradients | Attribution theo baseline path | Completeness theo điều kiện | Baseline/path dependence |
| SmoothGrad | Trung bình gradient qua noisy inputs | Map có thể mượt hơn | Không tự bảo đảm faithfulness |
| Grad-CAM | Heatmap theo feature maps | Trực quan cho CNN | Layer/resolution dependence |
| Occlusion | Output change khi che vùng | Intervention trực tiếp | Baseline artifact, chi phí |
| LIME | Local surrogate | Model-agnostic | Sampling/segmentation instability |
| SHAP | Shapley-style attribution | Có framework phân bổ contribution | Background distribution, compute |
| Counterfactual | Input thay đổi để đổi output | Dễ gắn với hành động | Feasibility và causal assumptions |

Không có phương pháp nào luôn tốt nhất. So sánh trên cùng model, samples, target outputs, feature groups và budget.

## 17. Feature correlation, redundancy và conditional perturbation

### 17.1. Correlated features

Nếu hai feature tương quan mạnh, model có thể dùng một feature thay thế feature kia. Xóa riêng một feature có thể không làm output đổi dù cả hai cùng quan trọng về mặt nhóm.

### 17.2. Marginal perturbation

Thay một feature mà không xét feature còn lại có thể tạo input không thực tế. Ví dụ, xóa một pixel hoặc token giữa câu có thể tạo tổ hợp không xuất hiện tự nhiên.

### 17.3. Conditional perturbation

Thay feature dựa trên phân phối có điều kiện của các feature còn lại có thể tạo input hợp lý hơn, nhưng cần ước lượng conditional distribution đáng tin cậy và có thể tăng compute.

### 17.4. Group attribution

Có thể đánh giá nhóm feature liên quan thay vì từng feature riêng lẻ: superpixels, phrase/token spans, time windows, sensor groups hoặc graph substructures. Ghi rõ cách tạo groups và độ phân giải.

### 17.5. Redundancy

Nhiều feature có thể cùng mang thông tin. Attribution thấp cho một feature không có nghĩa nó vô dụng nếu feature tương đương khác vẫn còn. Xem xét feature interactions và group-level interventions.

## 18. Baseline, reference và target selection

### 18.1. Baseline trong Integrated Gradients

Baseline \(x'\) là điểm tham chiếu mà từ đó attribution tích lũy thay đổi đến input x. Zero image, mean image, blurred image hoặc background sample trả lời các câu hỏi khác nhau.

### 18.2. Background distribution trong SHAP

Background samples đại diện phân phối tham chiếu. Chọn background khác có thể đổi attribution; cần ghi cách sampling và kiểm tra sensitivity với background.

### 18.3. Baseline trong deletion/insertion

Một pixel bị xóa có thể thay bằng zero, mean, blur hoặc inpainting. Baseline phải được áp dụng cùng preprocessing/range và cần có random/least-important baselines.

### 18.4. Output target

Dùng logit thường tránh một số hiệu ứng saturation của softmax; probability phù hợp nếu mục tiêu là xác suất dự đoán. Với multi-class, có thể giải thích logit target class hoặc margin giữa class được dự đoán và class đối thủ.

### 18.5. Multi-output models

Với multi-label, detection hoặc multi-task networks, xác định output cụ thể: class score, bounding box coordinate, mask logit, regression target hay task loss. Không gộp các output khác nghĩa thành một attribution mà không nêu quy tắc.

## 19. Stability và faithfulness theo modality

### 19.1. Ảnh

Stability: dịch/crop/brightness giữ nhãn; map cần dịch hoặc biến đổi tương ứng. Faithfulness: deletion/insertion trên superpixels hoặc patches, kiểm tra vùng model dựa vào. Tránh baseline tạo viền/texture giả.

### 19.2. Âm thanh

Stability: gain, noise thấp, time shift nhỏ hoặc microphone response trong giới hạn. Faithfulness: occlude time-frequency patches, band masking hoặc segment removal. Kiểm tra alignment và việc mask tạo click/artifact.

### 19.3. Văn bản

Stability: paraphrase hoặc thay đổi formatting giữ nghĩa. Faithfulness: xóa/thay token spans và đo logit/score. Cần giữ tokenizer, special tokens và kiểm tra việc xóa token có tạo câu phi tự nhiên.

### 19.4. Chuỗi thời gian

Stability: jitter/missingness nhỏ theo giả định task. Faithfulness: thay thế time windows hoặc sensor channels và đo forecast/decision change. Cẩn trọng temporal leakage và feature autocorrelation.

### 19.5. Đồ thị

Stability: perturb node features/edges nhỏ nhưng giữ cấu trúc ý nghĩa. Faithfulness: xóa node/edge/subgraph hoặc thay feature groups. Kiểm tra graph validity, connectivity và degree distribution.

## 20. Protocol đánh giá tổng thể

Một protocol có thể triển khai theo trình tự:

1. Chọn model checkpoints và tập mẫu đại diện;
2. Khóa preprocessing, output target và explainer configuration;
3. Tạo explanations trên clean inputs;
4. Đo repeatability qua explainer seeds;
5. Tạo perturbations giữ ngữ nghĩa và đo stability;
6. Thực hiện deletion/insertion hoặc các faithfulness tests phù hợp;
7. Chạy parameter randomization và label randomization;
8. Chạy implementation/numerical checks;
9. Phân tích theo class, domain, subgroup và độ khó;
10. Tổng hợp uncertainty intervals, failure cases và giới hạn.

Không cần chạy mọi metric cho mọi method. Chọn phép thử phù hợp với output representation và câu hỏi đánh giá, nhưng phải có sanity checks và baseline rõ ràng.

## 21. PyTorch — saliency map

Ví dụ dưới đây giải thích một class logit cho batch ảnh có shape (B, C, H, W). Attribution map được lấy trung bình độ lớn gradient qua channels.

~~~python
import torch
import torch.nn.functional as F

def saliency_map(model, images, target_class):
    model.eval()
    inputs = images.detach().clone().requires_grad_(True)

    logits = model(inputs)
    target_score = logits[:, target_class].sum()

    gradients, = torch.autograd.grad(
        target_score,
        inputs,
        retain_graph=False,
        create_graph=False,
    )

    # Aggregate channel dimension for visualization/evaluation.
    attribution = gradients.abs().mean(dim=1)
    return attribution.detach()
~~~

Nếu muốn giữ hướng tác động, dùng signed gradients thay vì abs. Với batch có target class khác nhau theo sample, dùng gather theo class index của từng sample. Không dùng softmax nếu câu hỏi cần giải thích logit; hãy chọn score phù hợp và ghi rõ.

## 22. PyTorch — Integrated Gradients và completeness residual

~~~python
def integrated_gradients(
    model,
    images,
    baseline,
    target_class,
    steps=64,
):
    model.eval()
    baseline = torch.broadcast_to(baseline, images.shape)

    alphas = torch.linspace(
        0.0, 1.0, steps + 1, device=images.device
    )

    gradient_sum = torch.zeros_like(images)
    first_gradient = None
    last_gradient = None

    for index, alpha in enumerate(alphas):
        scaled = (
            baseline + alpha * (images - baseline)
        ).detach().requires_grad_(True)

        score = model(scaled)[:, target_class].sum()
        gradients, = torch.autograd.grad(score, scaled)

        if index == 0:
            first_gradient = gradients
        elif index == steps:
            last_gradient = gradients

        gradient_sum += gradients

    # Trapezoidal integration.
    average_gradient = (
        gradient_sum
        - 0.5 * first_gradient
        - 0.5 * last_gradient
    ) / steps

    return ((images - baseline) * average_gradient).detach()


@torch.no_grad()
def integrated_gradients_completeness_error(
    model,
    images,
    baseline,
    attributions,
    target_class,
):
    baseline = torch.broadcast_to(baseline, images.shape)
    input_score = model(images)[:, target_class]
    baseline_score = model(baseline)[:, target_class]

    attribution_sum = attributions.flatten(start_dim=1).sum(dim=1)
    score_difference = input_score - baseline_score

    return (attribution_sum - score_difference).abs()
~~~

Completeness residual nên được báo theo sample và thống kê tổng hợp. Nếu residual lớn, tăng số integration steps để kiểm tra hội tụ, xác minh baseline/target và đảm bảo model forward nhất quán. IG phụ thuộc baseline và đường nội suy; completeness tốt không tự chứng minh explanation ổn định hoặc hợp lý với con người.

## 23. PyTorch — deletion curve với baseline rõ ràng

Ví dụ chỉ áp dụng cho một ảnh (1,C,H,W) và attribution map (H,W). baseline_value phải ở cùng input range với ảnh.

~~~python
@torch.no_grad()
def deletion_curve(
    model,
    image,
    attribution_map,
    target_class,
    fractions=(0.0, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0),
    baseline_value=0.0,
):
    model.eval()
    assert image.ndim == 4 and image.size(0) == 1

    height, width = image.shape[-2:]
    scores = []
    flat_order = attribution_map.reshape(-1).argsort(descending=True)
    total_pixels = height * width

    for fraction in fractions:
        count = int(round(float(fraction) * total_pixels))
        keep_mask = torch.ones(
            (1, 1, height, width),
            device=image.device,
            dtype=image.dtype,
        )
        if count > 0:
            keep_mask.view(-1)[flat_order[:count]] = 0.0

        baseline = torch.full_like(image, float(baseline_value))
        perturbed = image * keep_mask + baseline * (1.0 - keep_mask)
        score = model(perturbed)[0, target_class].item()
        scores.append(score)

    return list(zip(fractions, scores))
~~~

Deletion curve ở đây xóa pixel theo thứ hạng attribution. Với ảnh, superpixel/patch deletion có thể thực tế hơn; với audio/text/time-series, cần thay đơn vị feature tương ứng. Nên so với random ordering và reverse ordering. Đừng so AUC giữa hai thí nghiệm dùng baseline, fractions hoặc preprocessing khác nhau.

## 24. PyTorch — randomization sanity check

Đo cosine similarity giữa explanation của model gốc và model đã randomize một module. Ví dụ này reset một module có phương thức reset_parameters; có thể lặp lại cho các layer từ cuối về đầu để tạo progressive randomization test.

~~~python
import copy
import torch.nn.functional as F

def randomized_model_copy(model, module_name):
    randomized = copy.deepcopy(model)
    modules = dict(randomized.named_modules())

    if module_name not in modules:
        raise KeyError(f"Unknown module: {module_name}")

    module = modules[module_name]
    if not hasattr(module, "reset_parameters"):
        raise TypeError(
            f"Module {module_name} does not expose reset_parameters()"
        )

    module.reset_parameters()
    return randomized


def attribution_cosine_similarity(attribution_a, attribution_b, eps=1e-8):
    a = attribution_a.reshape(1, -1)
    b = attribution_b.reshape(1, -1)
    return F.cosine_similarity(a, b, dim=1, eps=eps).mean()
~~~

Cần gọi cùng explainer với cùng input, target, baseline và preprocessing cho model gốc và model randomized. Reset một layer chỉ là một bước trong test; thực hiện progressive randomization qua nhiều layer và theo dõi cả prediction change. Với custom modules, cần định nghĩa cách reset parameters/buffers phù hợp.

## 25. Phân tích kết quả sanity checks

| Quan sát | Diễn giải có thể | Bước kiểm tra tiếp |
|---|---|---|
| Attribution gần như không đổi sau randomization | Explainer có thể ít phụ thuộc learned weights | Kiểm tra target, model hooks, input-only priors |
| Attribution đổi mạnh sau randomization | Có sensitivity với parameters | Chạy label randomization và faithfulness tests |
| Stability cao, deletion không tốt hơn random | Explanation ổn định nhưng có thể không faithful | Kiểm tra feature grouping/baseline/target |
| Deletion tốt, stability thấp | Attribution nhạy nhưng có thể phản ánh model cục bộ | Kiểm tra perturbation giữ nghĩa và seed variance |
| IG completeness residual lớn | Integration/baseline/implementation có vấn đề | Tăng steps, kiểm tra gradients và target |
| Human plausibility cao, randomization sanity fail | Có thể đang phản ánh input structure thay vì model | Không dùng hình ảnh đẹp làm bằng chứng |
| Attribution thay đổi khi paraphrase nhưng output giữ nguyên | Có thể do tokenizer/feature mapping hoặc explainer instability | So sánh span-level mapping và nhiều paraphrases |

Không có pattern nào tự đưa ra kết luận cuối. Hãy kiểm tra nguyên nhân và đối chiếu với các phép đo khác.

## 26. Human evaluation và expert review

### 26.1. Plausibility review

Người đánh giá xem explanation có tập trung vào thông tin liên quan theo kiến thức miền không. Cần rubric rõ, nhiều reviewers và báo mức độ đồng thuận.

### 26.2. Usefulness study

Đo xem explanation có giúp người dùng phát hiện lỗi model, quyết định khi nào cần review hoặc hoàn thành task tốt hơn không. Chỉ hỏi “giải thích có dễ hiểu không” chưa đo được usefulness.

### 26.3. Blind comparison

Ẩn danh phương pháp và thứ tự hiển thị, cân bằng samples và ghi reviewer background. Tránh để người đánh giá biết model nào được kỳ vọng tốt hơn.

### 26.4. Không thay thế kỹ thuật

Expert agreement giúp đánh giá plausibility và usefulness, nhưng không thay thế faithfulness tests. Con người có thể cũng bị bias bởi heatmap và cách trình bày.

## 27. Thống kê, paired tests và confidence intervals

### 27.1. Unit of analysis

Xác định đơn vị độc lập: sample, patient/entity, session, graph hoặc training seed. Nhiều windows từ cùng một sequence không phải các observations độc lập hoàn toàn.

### 27.2. Paired comparison

So sánh hai explainers trên cùng model/input/target giúp giảm variance do sample composition. Báo distribution của chênh lệch per-sample.

### 27.3. Bootstrap

Bootstrap theo sample hoặc group để ước lượng confidence intervals cho stability/faithfulness metrics. Nếu dữ liệu có cấu trúc nhóm, resample theo group thay vì sample riêng lẻ.

### 27.4. Multiple comparisons

Nếu thử nhiều explainer, baseline, k, corruption và target, nguy cơ chọn được kết quả tốt do may rủi tăng. Định nghĩa primary metric và primary conditions trước; coi các phân tích còn lại là exploratory hoặc điều chỉnh multiple testing.

### 27.5. Sample size

Báo số mẫu, số seeds và số perturbations cho mỗi sample. Confidence interval hẹp từ nhiều perturbations trên một sample không thay thế được nhiều samples độc lập.

## 28. Các lỗi thường gặp

1. **Đánh đồng stability với faithfulness:** giải thích ổn định vẫn có thể không phản ánh model.
2. **Dùng plausibility làm bằng chứng trung thực:** heatmap hợp mắt chưa chứng minh model dùng vùng đó.
3. **Chỉ trình bày một ví dụ đẹp:** không đại diện phân phối dữ liệu.
4. **Không cố định target output:** so attribution của các class/score khác nhau.
5. **Không ghi baseline:** IG, SHAP và deletion phụ thuộc reference.
6. **Xóa feature bằng zero một cách máy móc:** tạo input OOD/artifact.
7. **Bỏ qua correlated features:** xóa từng feature có thể không phản ánh group contribution.
8. **Chỉ dùng cosine:** scale hoặc dấu attribution có thể bị bỏ qua.
9. **Chỉ dùng top-k:** kết quả phụ thuộc k và feature granularity.
10. **Bỏ qua prediction stability:** explanation đổi có thể do model output đổi thật.
11. **Không chạy parameter randomization:** explainer có thể chỉ vẽ input prior.
12. **Không chạy label randomization:** chưa kiểm tra phụ thuộc vào learned data-label mapping.
13. **Coi randomization pass là đủ:** vẫn cần faithfulness và stability metrics.
14. **Dùng một baseline cho mọi modality:** baseline không phù hợp có thể làm sai intervention.
15. **So AUC deletion giữa protocol khác nhau:** không thể diễn giải công bằng.
16. **Không kiểm tra implementation:** gradient, interpolation hoặc channel aggregation có thể sai.
17. **Bỏ qua seed variance:** perturbation explainers có thể không lặp lại.
18. **Không báo confidence intervals:** chênh lệch nhỏ có thể do sampling noise.
19. **Nhầm model attribution với causal explanation:** attribution không tự xác định nguyên nhân thế giới thực.
20. **Không lưu cấu hình explainer:** kết quả không thể tái lập.

## 29. Bài tập thực hành

### Bài 1 — Phân biệt thuộc tính

Một saliency method tạo heatmap gần như giống nhau trên 20 ảnh cùng loại, nhưng sau khi randomize model parameters, heatmap vẫn gần như không đổi.

1. Có thể nói method ổn định không?
2. Có thể nói method faithful không?
3. Sanity check nào đang cảnh báo điều gì?
4. Cần thêm phép thử nào?

### Bài 2 — Stability metrics

Hai explanation vectors có cosine similarity 0,98 nhưng Spearman correlation chỉ 0,42.

1. Vì sao hai kết quả có thể khác nhau?
2. Metric nào nhạy với ranking?
3. Nên báo thêm những thông tin gì?

### Bài 3 — Deletion và insertion

Explainer A có deletion AUC thấp hơn B nhưng insertion AUC cũng thấp hơn B.

1. Deletion gợi ý điều gì?
2. Insertion gợi ý điều gì?
3. Vì sao cần xem baseline và feature interaction trước khi chọn explainer?

### Bài 4 — Infidelity

1. Viết công thức infidelity.
2. Vai trò của perturbation distribution là gì?
3. Có thể so infidelity của hai explainer nếu một bên dùng Gaussian noise và bên kia dùng feature deletion không? Vì sao?

### Bài 5 — Randomization sanity checks

1. Phân biệt parameter randomization và label randomization.
2. Vì sao label-randomized model vẫn có thể fit training data?
3. Kết quả nào cho thấy explainer có thể phụ thuộc input prior hơn learned parameters?

### Bài 6 — Correlated features

Một model dùng hai sensor channels tương quan cao. Attribution của từng channel thấp, nhưng xóa cả hai làm output giảm mạnh.

1. Giải thích redundancy.
2. Nên đánh giá attribution theo feature hay feature group?
3. Perturbation nào có thể tạo input không thực tế?

### Bài 7 — Integrated Gradients

1. Viết công thức IG dạng tích phân.
2. Completeness residual kiểm tra điều gì?
3. Vì sao completeness tốt không bảo đảm stability hoặc plausibility?

### Bài 8 — Thiết kế protocol

Thiết kế protocol so sánh Saliency, Integrated Gradients, Grad-CAM và Occlusion trên một classifier ảnh. Nêu fixed inputs/targets, baselines, stability perturbations, deletion/insertion, parameter/label randomization, seeds, confidence intervals và giới hạn.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Method có thể ổn định trên các ảnh đã chọn, nhưng chưa thể kết luận stability tổng quát. Faithfulness chưa được chứng minh. Parameter randomization không làm heatmap đổi là dấu hiệu explainer có thể không phụ thuộc learned weights. Cần label randomization, deletion/insertion, random baseline comparison và đánh giá trên nhiều samples.

**Bài 2.** Cosine đo hướng vector tổng thể, trong khi Spearman đo thứ hạng. Một số thay đổi ở feature ranking có thể ít ảnh hưởng cosine nhưng làm rank correlation giảm. Báo attribution magnitude, signed/absolute convention, top-k overlap ở nhiều k và distribution qua samples/seeds.

**Bài 3.** Deletion AUC thấp hơn gợi ý A xếp feature quan trọng ở đầu tốt hơn trong deletion protocol. Insertion AUC thấp hơn cho thấy A khôi phục score chậm hơn trong insertion protocol. Baseline và interaction có thể làm hai phép thử khác nhau; cần kiểm tra mask artifact và random/reverse ordering.

**Bài 4.**
\[
\mathbb E_{\delta}
[(\delta^\top\Phi(x)-(f(x)-f(x-\delta)))^2].
\]
Phân phối perturbation định nghĩa loại thay đổi output mà attribution được yêu cầu dự đoán. Không so trực tiếp nếu distribution khác; cần dùng cùng perturbation distribution hoặc báo hai protocol riêng.

**Bài 5.** Parameter randomization phá learned weights trong khi giữ input; label randomization thay training labels rồi huấn luyện lại để kiểm tra phụ thuộc vào quan hệ dữ liệu-label. Model có thể memorization random labels trên train set. Nếu explanation gần như giữ nguyên sau khi randomize parameters/labels, explainer có thể phản ánh input priors hoặc implementation artifacts hơn là learned model behavior.

**Bài 6.** Hai channels thay thế nhau nên từng channel riêng có attribution thấp nhưng group có ảnh hưởng lớn. Đánh giá group attribution và individual attribution. Xóa một channel mà không điều chỉnh channel tương quan có thể tạo trạng thái sensor không thực tế; conditional replacement có thể phù hợp hơn.

**Bài 7.**
\[
IG_i(x)=(x_i-x_i')\int_0^1
\frac{\partial f(x'+\alpha(x-x'))}{\partial x_i}d\alpha.
\]
Completeness residual so tổng attribution với \(f(x)-f(x')\). Completeness là một tính chất tổng hợp theo baseline/path, không bảo đảm map ổn định, đúng vùng với con người hoặc vượt qua randomization tests.

**Bài 8.** Dùng cùng model checkpoint, input IDs, target logits và preprocessing. Chọn baseline phù hợp cho IG/Occlusion; chạy nhiều baseline sensitivity. Stability với perturbations giữ nhãn như brightness/translation nhẹ, transform map tương ứng. Faithfulness bằng deletion/insertion cùng superpixel/patch groups và random/reverse baselines. Randomize parameters theo layer và train model trên shuffled labels. Chạy nhiều seeds của explainer/model, bootstrap theo ảnh, báo mean/CI, class/domain slices và giới hạn do perturbation OOD, baseline và resolution khác nhau.

</details>

## 30. Checklist đánh giá explanation

**Định nghĩa và tái lập**

- [ ] Xác định model checkpoint, input, output target và explanation type.
- [ ] Ghi preprocessing, baseline, layer, feature grouping và explainer parameters.
- [ ] Phân biệt stability, faithfulness, plausibility và usefulness.
- [ ] Có nhiều samples, classes/domains và seeds.

**Stability**

- [ ] Chọn perturbations có giữ ngữ nghĩa và nêu lý do.
- [ ] Kiểm tra prediction stability trước khi so explanation.
- [ ] Đo cosine/rank/top-k hoặc metric phù hợp.
- [ ] Kiểm tra invariance/equivariance theo transformation.
- [ ] Báo attribution scale, sign và distribution qua seeds.

**Faithfulness**

- [ ] Có deletion/insertion hoặc intervention phù hợp.
- [ ] So với random/reverse ordering baseline.
- [ ] Ghi rõ baseline và target score.
- [ ] Xem comprehensiveness/sufficiency hoặc infidelity/sensitivity-n nếu phù hợp.
- [ ] Kiểm tra correlated features và group attribution.
- [ ] Không diễn giải attribution như causal effect nếu chưa có thiết kế nhân quả.

**Sanity checks**

- [ ] Parameter randomization theo layer/block.
- [ ] Label randomization trên training labels.
- [ ] Implementation/numerical checks.
- [ ] Integrated Gradients completeness nếu dùng IG.
- [ ] Kiểm tra explainer có thực sự phụ thuộc learned model.

**Báo cáo**

- [ ] Có confidence intervals và sample counts.
- [ ] Phân tích worst cases và subgroup/domain slices.
- [ ] Tách metric kỹ thuật khỏi human plausibility/usefulness.
- [ ] Ghi rõ giới hạn perturbation, baseline và protocol.
- [ ] Lưu code/config/checkpoint để tái lập.

Một phương pháp giải thích đáng tin cậy cần vượt qua nhiều góc kiểm tra. Stability cho biết giải thích có biến động tùy tiện hay không; faithfulness cho biết attribution có phản ánh hành vi mô hình dưới các intervention đã định nghĩa hay không; sanity checks kiểm tra phương pháp có phụ thuộc vào learned model và được triển khai đúng hay không. Kết quả phải được diễn giải cùng baseline, feature grouping, perturbation distribution và uncertainty. Không có một metric đơn lẻ nào chứng minh explanation hoàn hảo; cần kết hợp phép đo định lượng, kiểm tra ngẫu nhiên hóa, phân tích lỗi và đánh giá theo mục tiêu sử dụng trong **AI_DEEP_LEARNING**.

