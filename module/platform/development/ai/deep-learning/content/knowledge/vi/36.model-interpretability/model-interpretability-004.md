# Occlusion, perturbation và kiểm tra tính phụ thuộc vào đặc trưng

Một mô hình dự đoán có thể đạt độ chính xác cao nhưng dựa vào tín hiệu không mong muốn: nền ảnh thay vì vật thể, watermark thay vì nội dung, một cảm biến lỗi thay vì trạng thái hệ thống, hoặc metadata tình cờ tương quan với nhãn. Để hiểu mô hình đang sử dụng thông tin nào, ta có thể thay đổi có kiểm soát một phần đầu vào rồi đo dự đoán thay đổi ra sao.

**Occlusion** che một vùng hoặc một nhóm feature và quan sát output. **Perturbation** áp dụng một phép thay đổi đầu vào như xóa, thay thế, nhiễu, hoán vị hoặc làm mờ. **Feature-dependence tests** kiểm tra mức độ dự đoán phụ thuộc vào một feature, nhóm feature hoặc cấu trúc quan hệ cụ thể. Những phép thử này cung cấp bằng chứng hành vi về model tại các input được khảo sát.

Kết quả perturbation không tự động chứng minh quan hệ nhân quả. Khi che một vùng ảnh, xóa token hoặc bỏ node trong graph, input mới có thể nằm ngoài phân phối dữ liệu tự nhiên. Ngoài ra, các feature tương quan có thể thay thế thông tin cho nhau: xóa một feature mà prediction không đổi chưa chứng minh model không dùng feature đó. Vì vậy, thiết kế baseline, nhóm feature, phép thay thế và cách đo output quyết định chất lượng của diễn giải.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài thuộc chương **Giải thích mô hình**, tập trung vào occlusion, perturbation và kiểm tra tính phụ thuộc vào đặc trưng.

Sau bài học, người học có thể:

- Giải thích mục tiêu và giới hạn của occlusion/perturbation analysis.
- Chọn output score và baseline phù hợp với câu hỏi diễn giải.
- Xây dựng occlusion map bằng patch hoặc sliding window.
- Thiết kế feature ablation, permutation và grouped perturbation.
- Phân biệt marginal perturbation với conditional/realistic perturbation.
- Đánh giá bằng deletion, insertion, AOPC, comprehensiveness và sufficiency.
- Kiểm tra tính ổn định, độ nhạy với baseline và artifact.
- Mở rộng phép thử sang văn bản, âm thanh, chuỗi thời gian và đồ thị.
- Viết code PyTorch để đo tác động của occlusion lên model output.
- Trình bày kết quả một cách có giới hạn, tránh diễn giải tương quan thành nhân quả.

## 1. Mục tiêu và phạm vi của perturbation-based explanation

### 1.1. Câu hỏi diễn giải

Giả sử model \(f_\theta(x)\) dự đoán một class hoặc giá trị liên tục. Ta muốn trả lời:

- Những vùng hoặc feature nào làm score của class mục tiêu tăng/giảm?
- Model có nhạy với một nhóm feature cụ thể không?
- Khi loại bỏ một feature, dự đoán có thay đổi đáng kể không?
- Model có dựa vào shortcut như background, source ID hoặc missingness pattern không?
- Giải thích có ổn định khi thay baseline hoặc perturbation strength không?

Các câu hỏi này khác nhau. Một heatmap cho một ảnh không đủ để kết luận model nói chung dựa vào feature nào trên toàn bộ dataset.

### 1.2. Perturbation là một phép thử hành vi

Với input gốc \(x\), feature/group \(G\) và phép thay thế \(r_G\), tạo input đã perturb:

\[
x^{(G\leftarrow r)}=T(x,G,r_G).
\]

Độ thay đổi score:

\[
\Delta_G(x)=
s(f_\theta(x))-s(f_\theta(x^{(G\leftarrow r)})).
\]

Nếu \(\Delta_G(x)>0\), score mục tiêu giảm sau perturbation. Điều đó cho thấy model nhạy với thay đổi đã thực hiện trong điều kiện cụ thể đó.

### 1.3. Local và global explanation

- **Local:** phân tích một input cụ thể, ví dụ vùng nào ảnh hưởng đến dự đoán của một ảnh.
- **Global:** tổng hợp perturbation effects trên nhiều sample để nhận diện xu hướng, ví dụ một model thường phụ thuộc vào metadata hay background.

Local result có thể khác nhau giữa các sample cùng class. Global mean có thể che khuất nhóm nhỏ hoặc tác động trái chiều; nên báo phân phối và subgroup.

### 1.4. Perturbation khác gradient attribution

Gradient attribution đo đạo hàm của output theo input quanh điểm hiện tại. Perturbation đo output sau khi thực sự thay đổi input. Hai cách có thể cho kết quả khác:

- Gradient là thông tin cục bộ và có thể nhỏ trong vùng saturation.
- Perturbation phụ thuộc vào độ lớn và cách thay thế.
- Perturbation có thể tạo input ngoài manifold.
- Gradient có thể không phản ánh tác động của thay đổi rời rạc như xóa token hoặc node.

Không có phương pháp nào là ground truth explanation cho mọi câu hỏi.

### 1.5. Model-agnostic và model-specific

Occlusion và permutation có thể dùng với bất kỳ model nào có thể query prediction, nên thường được xem là model-agnostic. Tuy nhiên, việc định nghĩa feature groups, mask và cách batch query vẫn phụ thuộc modality và kiến trúc. Model-agnostic không có nghĩa là không có giả định.

### 1.6. Cần xác định target trước khi perturb

Với classifier nhiều lớp, có thể chọn:

- Logit của class dự đoán ban đầu.
- Logit của class đúng theo ground truth.
- Probability của class mục tiêu.
- Margin giữa target class và lớp cạnh tranh.

Với regression, có thể chọn output scalar, một component hoặc sai số so với target. Chọn score theo câu hỏi; không đổi target score giữa các perturbations trong cùng một phép so sánh.

### 1.7. Score cố định và predicted class

Khi giải thích một dự đoán ban đầu, thường giữ nguyên target class \(c\) của input gốc trong mọi perturbation:

\[
s_c(x)=f_\theta(x)_c.
\]

Không lấy argmax mới sau mỗi perturbation rồi so các class khác nhau, vì khi đó score không còn cùng ý nghĩa. Có thể phân tích class switch riêng như một outcome.

## 2. Occlusion analysis

### 2.1. Ý tưởng

Occlusion thay một vùng input bằng một giá trị hoặc nội dung thay thế, sau đó đo sự thay đổi của target score. Với ảnh, vùng có thể là patch vuông/tròn hoặc sliding window; với chuỗi thời gian, đó có thể là một time window; với văn bản, một token/span; với graph, một node/edge hoặc subgraph.

### 2.2. Occlusion score

Cho vùng \(G\), score ban đầu \(s(x)\) và score sau che \(s(x_{\setminus G})\):

\[
O(G;x)=s(x)-s(x_{\setminus G}).
\]

Giá trị dương lớn nghĩa là che vùng làm score giảm nhiều. Giá trị âm nghĩa là che vùng làm score tăng. Giá trị gần 0 cho thấy perturbation cụ thể này ít thay đổi score.

### 2.3. Sliding-window occlusion

Với ảnh, di chuyển một window qua các vị trí. Ở mỗi vị trí, thay pixel trong window bằng baseline rồi query model. Score difference được gán lại cho vùng đã che. Lặp lại trên toàn ảnh tạo occlusion map.

### 2.4. Patch size và stride

Patch size quyết định độ phân giải không gian:

- Patch nhỏ: localization tốt hơn nhưng nhiều lần query và nhạy với chi tiết nhỏ.
- Patch lớn: ít query hơn, hiệu ứng tổng hợp nhưng khó xác định ranh giới.
- Stride nhỏ: các vùng chồng lấp, map mượt hơn nhưng chi phí cao.
- Stride lớn: nhanh hơn nhưng có thể bỏ qua vùng quan trọng.

Kết quả phụ thuộc patch size/stride; nên kiểm tra sensitivity ở vài cấu hình hợp lý.

### 2.5. Baseline cho ảnh

Một vùng có thể được thay bằng:

- Giá trị zero hoặc một màu cố định.
- Mean pixel/channel của tập train.
- Blur của chính ảnh.
- Noise phù hợp với normalization.
- Inpainting do model riêng tạo ra.

Mỗi baseline có giả định khác nhau. Zero có thể là màu không tự nhiên; blur giữ cấu trúc thấp tần; mean color có thể tạo vùng phẳng nhân tạo; inpainting có thể tự sinh feature liên quan đến class.

### 2.6. Occlusion map

Với mỗi vị trí window, ghi score drop:

\[
M(i,j)=s_c(x)-s_c(x_{\mathrm{occluded}(i,j)}).
\]

Map có thể được nội suy lên kích thước ảnh gốc để trực quan hóa. Nội suy chỉ làm map dễ nhìn, không tạo thêm độ phân giải thực tế cho phép đo.

### 2.7. Chồng lấp vùng

Khi sliding windows overlap, một pixel có thể xuất hiện trong nhiều perturbations. Không cộng score drops như thể mỗi window là một tác động độc lập. Map thường biểu diễn score drop của từng window tại vị trí tương ứng; nếu cần pixel-level aggregation, định nghĩa rõ cách phân bổ và chuẩn hóa.

### 2.8. Occlusion cho video

Có thể che spatial patch trong một frame, một temporal segment hoặc một tube xuyên nhiều frames. Temporal tube giúp kiểm tra motion cues; che một frame riêng có thể tạo discontinuity không tự nhiên. Chọn temporal extent theo câu hỏi và kiểm tra frame rate/temporal context.

### 2.9. Occlusion không đồng nghĩa importance tuyệt đối

Một vùng có occlusion score thấp có thể:

- Thực sự ít ảnh hưởng.
- Có thông tin trùng lặp với vùng khác.
- Được baseline thay thế bằng nội dung vẫn giữ tín hiệu.
- Bị model bỏ qua vì input sau mask không tự nhiên.

Vì vậy, diễn giải phải gắn với vùng, baseline, patch size và score được đo.

## 3. Các phép perturbation phổ biến

### 3.1. Feature ablation

Feature ablation loại bỏ hoặc thay thế một feature/group rồi đo output difference. Với feature vector \(x=(x_1,\ldots,x_d)\), ablate feature \(i\):

\[
x^{(i\leftarrow r_i)}
=(x_1,\ldots,r_i,\ldots,x_d).
\]

Độ nhạy theo feature:

\[
\Delta_i=s(f(x))-s(f(x^{(i\leftarrow r_i)})).
\]

Kết quả phụ thuộc giá trị thay thế \(r_i\). Zero, mean, median, missing token hoặc learned baseline có thể dẫn đến các kết luận khác nhau.

### 3.2. Group ablation

Khi feature có liên hệ hoặc có ý nghĩa chung, ablate cả nhóm:

- Một nhóm pixel/patch thuộc cùng vật thể.
- Các token tạo thành một entity hoặc cụm từ.
- Một nhóm cảm biến cùng đo một trạng thái.
- Một node và các cạnh liên quan trong graph.

Group ablation giảm nguy cơ tạo tổ hợp feature vô nghĩa, nhưng kết quả không thể phân bổ trực tiếp cho từng feature thành viên.

### 3.3. Permutation test

Permutation importance thay giá trị của một feature bằng giá trị từ sample khác, thường bằng cách hoán vị cột trong validation data. Với feature \(j\):

\[
\operatorname{PI}_j=
L(f,X_{\mathrm{perm}(j)},y)
-L(f,X,y),
\]

trong đó \(L\) là loss/metric dạng càng thấp càng tốt. Nếu metric là score càng cao càng tốt, đảo dấu cho phù hợp. Permutation giữ marginal distribution của từng cột nhưng phá quan hệ giữa feature đó với các feature còn lại.

### 3.4. Repeated permutation

Một lần hoán vị có thể phụ thuộc seed và sample ordering. Thực hiện nhiều permutations:

\[
\overline{\operatorname{PI}}_j
=\frac1R\sum_{r=1}^{R}\operatorname{PI}_{j,r}.
\]

Báo mean và độ phân tán hoặc confidence interval. Nếu các feature tương quan, permutation importance có thể bị chia sẻ hoặc đánh giá thấp.

### 3.5. Noise perturbation

Thêm noise:

\[
x'=x+\epsilon,\qquad \epsilon\sim q(\epsilon).
\]

Đo độ thay đổi output theo noise scale. Noise nhỏ kiểm tra local robustness; noise lớn có thể đổi semantics. Với input đã normalize, noise scale phải được xác định theo từng feature/channel và data range.

### 3.6. Blur, smoothing và low-pass perturbation

Với ảnh/audio/time series, blur hoặc low-pass filtering loại bớt high-frequency information. Nếu score thay đổi, model có thể nhạy với chi tiết tần số cao; tuy nhiên, filter cũng có thể làm mất tín hiệu cần thiết. So sánh nhiều cutoff frequencies và bảo đảm filter phù hợp modality.

### 3.7. Deletion và replacement

Deletion loại bỏ một phần input; replacement thay phần đó bằng một giá trị/nội dung thay thế. Với văn bản, xóa token có thể làm câu sai ngữ pháp; thay bằng [MASK] hoặc neutral token có thể giữ độ dài nhưng tạo token pattern chưa từng thấy. Cần nêu rõ thao tác nào được dùng.

### 3.8. Counterfactual perturbation

Counterfactual thay một thuộc tính theo hướng có ý nghĩa, cố gắng giữ các yếu tố khác không đổi. Ví dụ đổi màu áo trong ảnh hoặc đổi một metadata field. Counterfactual chất lượng cao khó tạo; nếu thay đổi đồng thời nhiều yếu tố, không thể quy score change cho một thuộc tính duy nhất.

### 3.9. Randomized controls

So sánh perturbation quan tâm với một perturbation control có kích thước/tác động tương đương nhưng không mang ý nghĩa giả thuyết. Ví dụ so che vùng được cho là quan trọng với che một vùng ngẫu nhiên có cùng diện tích. Control giúp phân biệt tác động đặc hiệu với tác động chung do mất thông tin.

### 3.10. Perturbation dose-response

Thay đổi mức perturbation theo nhiều mức \(q\), ví dụ che 10%, 20%, 40%, 60% input hoặc tăng noise scale. Vẽ score/metric theo dose. Đường cong cho thấy độ nhạy tăng ra sao, nhưng không nên ngoại suy vượt mức perturbation đã thử.

## 4. Kiểm tra tính phụ thuộc vào đặc trưng

### 4.1. Dependence theo feature/group

Một model phụ thuộc vào feature \(G\) trong một điều kiện perturbation nếu thay đổi \(G\) tạo thay đổi output/loss có hệ thống. Với tập validation:

\[
D_G=
\frac1N\sum_{n=1}^{N}
\left[s(f(x_n))-s(f(T(x_n,G)))\right].
\]

Có thể báo mean, median, quantiles và tỷ lệ sample có score change cùng chiều. Không chỉ báo một giá trị trung bình nếu phân phối có outliers hoặc subgroup trái chiều.

### 4.2. Prediction dependence và performance dependence

Hai phép đo trả lời câu hỏi khác nhau:

- Prediction dependence: output score thay đổi bao nhiêu khi perturb input.
- Performance dependence: metric trên một tập có nhãn thay đổi bao nhiêu khi perturb toàn bộ tập.

Một perturbation có thể làm confidence giảm nhưng class vẫn đúng; hoặc accuracy giữ nguyên nhưng calibration xấu đi. Nên chọn metric theo hệ quả cần hiểu.

### 4.3. Correlated features

Nếu hai feature \(X_1,X_2\) tương quan mạnh, model có thể dùng cả hai như tín hiệu thay thế. Khi ablate riêng \(X_1\), \(X_2\) vẫn cung cấp thông tin nên score ít thay đổi. Điều đó không chứng minh \(X_1\) không được model sử dụng.

Thử:

- Ablate từng feature riêng.
- Ablate nhóm tương quan cùng lúc.
- Permute nhóm đồng bộ để giữ cấu trúc nội bộ.
- So sánh với conditional replacement.

### 4.4. Marginal permutation có thể tạo sample bất thường

Permutation độc lập một cột tạo các cặp feature có thể không xuất hiện tự nhiên. Ví dụ hoán vị tuổi nhưng giữ nguyên cấp học, hoặc hoán vị nhiệt độ nhưng giữ nguyên humidity. Model có thể phản ứng với tổ hợp ngoài phân phối; importance khi đó phản ánh cả sự bất thường do phá tương quan.

### 4.5. Conditional perturbation

Conditional replacement lấy giá trị thay thế từ phân phối có điều kiện:

\[
x_G'\sim p(x_G\mid x_{\bar G}),
\]

trong đó \(x_{\bar G}\) là các feature giữ lại. Cách này cố gắng tạo mẫu hợp lý với context, nhưng phụ thuộc chất lượng conditional model. Nếu conditional model sai, perturbation cũng sai.

### 4.6. Conditional vs marginal dependence

Marginal perturbation hỏi điều gì xảy ra khi phá liên kết giữa \(G\) và các feature khác. Conditional perturbation hỏi model thay đổi thế nào khi thay \(G\) bằng giá trị khả dĩ trong context còn lại. Hai câu hỏi khác nhau; không có một lựa chọn đúng cho mọi mục tiêu.

### 4.7. Feature substitution bằng nhóm tham chiếu

Thay feature bằng một sample tham chiếu có cùng class/domain hoặc subgroup có thể giảm input shift. Tuy nhiên, nếu chọn reference theo target label, phép giải thích có thể dùng thông tin không có trong deployment. Ghi rõ cách chọn reference và tránh leakage.

### 4.8. Shortcut dependence

Để kiểm tra shortcut, xác định feature nghi ngờ như background, watermark, camera ID, timestamp hoặc missingness pattern. Sau đó:

1. Đo baseline trên validation.
2. Perturb hoặc loại feature nghi ngờ.
3. Đánh giá trên subgroup/domain nơi feature đó thay đổi.
4. So với control perturbation.
5. Kiểm tra liệu model có còn dự đoán đúng nhờ feature nội dung hay không.

Nếu hiệu năng giảm mạnh, đó là bằng chứng model nhạy với feature đó trong protocol đã thử. Cần kiểm tra thêm trước khi kết luận đó là nguyên nhân gây lỗi deployment.

### 4.9. Feature interaction

Hai feature riêng lẻ có thể ít ảnh hưởng, nhưng perturb cả hai cùng lúc lại làm score thay đổi mạnh. Tương tác có thể được mô tả bằng:

\[
I_{ij}=
\Delta_{\{i,j\}}-\Delta_i-\Delta_j.
\]

Đây là interaction score phụ thuộc baseline/perturbation; không phải phép phân rã duy nhất của model. Với nhiều feature, số tổ hợp tăng nhanh nên cần chọn nhóm theo giả thuyết.

### 4.10. Stability across samples

Một feature có thể quan trọng với một số sample và không quan trọng với sample khác. Báo distribution của \(\Delta_G(x_n)\), phân tầng theo class/domain/confidence và xem tỷ lệ dấu dương/âm. Mean gần 0 có thể che hai nhóm tác động lớn trái chiều.

## 5. Chọn baseline và phép thay thế

### 5.1. Baseline là một phần của câu hỏi

Perturbation không chỉ xóa feature; nó thay feature bằng một trạng thái khác. Baseline định nghĩa trạng thái đó. Vì vậy, kết luận đúng nên có dạng: “score giảm khi vùng G được thay bằng baseline B”, thay vì khẳng định chung “G là feature quan trọng”.

### 5.2. Zero baseline

Zero dễ thực hiện và rẻ. Nhưng nếu dữ liệu đã normalize, zero có thể là mean training value; nếu chưa normalize, zero có thể nằm ngoài data range. Cần phân biệt hai trường hợp.

### 5.3. Mean/median baseline

Mean/median tạo giá trị đại diện đơn giản. Với categorical features, không thể lấy mean tùy tiện; cần mode, missing category hoặc một valid reference. Với feature skewed, median thường ít nhạy outlier hơn mean nhưng vẫn có thể tạo tổ hợp không tự nhiên.

### 5.4. Blur baseline cho ảnh

Blur thay chi tiết bằng cấu trúc low-frequency của chính ảnh. Điều này giảm artifact của vùng màu phẳng nhưng vẫn thay đổi edges/textures. Kernel size và sigma là hyperparameters; cần ghi rõ.

### 5.5. Inpainting baseline

Inpainting dự đoán nội dung vùng bị che từ context. Nó có thể tạo input tự nhiên hơn nhưng cũng có thể tái tạo lại đúng feature cần loại bỏ. Nếu inpainting model sinh nội dung mang target signal, score drop sẽ đánh giá thấp dependence.

### 5.6. Baseline theo dataset

Có thể thay bằng sample từ training distribution hoặc cùng domain. Chọn baseline theo domain giúp giảm shift, nhưng reference sample có thể chứa confounders khác. Dùng nhiều reference và báo độ nhạy.

### 5.7. Baseline cho token/text

Các lựa chọn gồm xóa token, [MASK], [UNK], neutral token, thay bằng token cùng POS hoặc paraphrase. Model có thể phản ứng với token mask do nó hiếm trong training. So sánh nhiều baseline và giữ cú pháp/ngữ nghĩa càng hợp lý càng tốt.

### 5.8. Baseline cho time series/audio

Có thể dùng zero, local mean, interpolation, noise theo sensor, silence hoặc đoạn nền phù hợp. Silence có thể là một cue có ý nghĩa; zero sau normalization có thể là mức trung bình. Không dùng một baseline chung cho mọi sensor.

### 5.9. Baseline cho graph

Có thể bỏ node/edge, thay node feature bằng mean, thêm virtual mask token hoặc thay bằng subgraph tham chiếu. Xóa node có thể làm thay đổi degree, connectivity và message passing của nhiều node khác. Cần tách tác động feature khỏi tác động cấu trúc.

### 5.10. Baseline ensemble

Thay vì một baseline, có thể lấy trung bình score trên nhiều reference:

\[
\Delta_G(x)=s(f(x))-
\frac1K\sum_{k=1}^{K}
s(f(T(x,G,r_G^{(k)}))).
\]

Ensemble baseline giảm phụ thuộc một reference nhưng tăng compute. Báo cách lấy mẫu, số reference và biến thiên giữa chúng.

## 6. Định lượng tác động của perturbation

### 6.1. Score difference

Với một target score \(s_c(x)\), score difference:

\[
\Delta_G=s_c(x)-s_c(T(x,G)).
\]

Đây là phép đo local trực tiếp, phù hợp để lập occlusion map hoặc xếp hạng nhóm feature trên một input. Score cần cùng scale và cùng target class.

### 6.2. Logit, probability và margin

Logit thường ít bão hòa hơn probability. Probability có diễn giải trực quan nhưng có thể thay đổi rất ít khi softmax đã gần 0 hoặc 1. Margin:

\[
m_c(x)=z_c(x)-\max_{k\ne c}z_k(x)
\]

đo khoảng cách logit giữa class mục tiêu và class cạnh tranh. Nêu rõ score dùng trong báo cáo vì các lựa chọn có thể cho thứ tự perturbation khác nhau.

### 6.3. Deletion curve

Sắp xếp feature/region theo attribution score, rồi lần lượt xóa các feature được xếp hạng cao. Ở mỗi bước, đo target score sau khi xóa top \(k\) phần tử. Một ranking hữu ích thường làm score mục tiêu giảm nhanh hơn ranking ngẫu nhiên, với baseline và perturbation đã định.

### 6.4. Insertion curve

Bắt đầu từ baseline input, rồi lần lượt đưa trở lại các feature theo thứ tự ranking. Nếu ranking giữ được thông tin quan trọng, target score thường tăng nhanh hơn khi thêm các feature đứng đầu.

Deletion và insertion phụ thuộc baseline. Một baseline input quá bất thường có thể khiến insertion curve phản ánh khả năng phục hồi từ input lỗi, không chỉ importance ranking.

### 6.5. Area over the perturbation curve

AOPC (Area Over the Perturbation Curve) tổng hợp score change qua nhiều mức perturbation. Một dạng:

\[
\operatorname{AOPC}=
\frac1K\sum_{k=1}^{K}
\left[s(x)-s(x_{\setminus G_{1:k}})\right].
\]

Trong đó \(G_{1:k}\) là nhóm feature top-k theo ranking. Có nhiều biến thể AOPC; phải ghi rõ score, baseline, step size, số feature và hướng score.

### 6.6. Comprehensiveness

Với tập feature được chọn \(G\), comprehensiveness đo mức score giảm khi xóa nhóm đó:

\[
\operatorname{Comp}(G)=s_c(x)-s_c(x_{\setminus G}).
\]

Giá trị cao cho thấy nhóm được chọn quan trọng đối với score mục tiêu theo phép xóa đã dùng. Nó không chứng minh các feature đó là nguyên nhân duy nhất của dự đoán.

### 6.7. Sufficiency

Sufficiency đo mức score được giữ lại khi chỉ giữ nhóm feature \(G\):

\[
\operatorname{Suff}(G)=s_c(x)-s_c(x_G).
\]

Với định nghĩa này, sufficiency gap càng nhỏ thì nhóm \(G\) càng đủ để duy trì score ban đầu. Một số tài liệu dùng dấu hoặc quy ước khác; cần ghi công thức để tránh nhầm.

### 6.8. Random baseline comparison

So sánh ranking explanation với:

- Random feature order.
- Reverse ranking.
- Ranking theo magnitude đơn giản.
- Perturbation vùng ngẫu nhiên cùng diện tích.

Nếu explanation không tốt hơn random baseline, chưa có bằng chứng nó sắp xếp feature hữu ích.

### 6.9. Stability

Đánh giá ranking có ổn định khi:

- Thay seed hoặc sample.
- Thay baseline.
- Thay patch size/stride.
- Thay perturbation strength.
- Dùng các checkpoint có performance tương đương.

Có thể dùng rank correlation (Spearman/Kendall), overlap@k hoặc similarity giữa maps. Stability cao không tự chứng minh faithfulness; một explanation ổn định vẫn có thể ổn định theo một artifact.

### 6.10. Runtime và query budget

Occlusion/permutation cần nhiều forward passes. Báo số lần query, batch size, latency và chi phí tạo baseline. Khi so sánh phương pháp, dùng query budget tương đương hoặc báo rõ trade-off accuracy/faithfulness so với compute.

## 7. Perturbation theo modality

### 7.1. Ảnh

Các đơn vị perturbation thường là pixel, superpixel, patch hoặc object region. Pixel-level perturbation có độ phân giải cao nhưng dễ tạo noise/artifact; superpixel/object-level perturbation có ngữ nghĩa tốt hơn nhưng phụ thuộc segmentation proposal. Kiểm tra cả vùng foreground và background.

### 7.2. Văn bản

Đơn vị perturbation có thể là token, span, câu hoặc entity. Xóa token đơn lẻ có thể phá ngữ pháp và làm thay đổi vị trí token. Có thể dùng span deletion, neutral replacement hoặc paraphrase giữ nghĩa. Với tokenization subword, nhóm các subword thuộc cùng một từ để tránh kết quả khó diễn giải.

### 7.3. Âm thanh

Perturbation có thể che time-frequency patch trên spectrogram, mute một đoạn waveform, thêm noise, thay đoạn bằng local interpolation hoặc silence. Silence có thể tự mang ý nghĩa như khoảng dừng lời nói; cần so với baseline noise/room tone và giữ thời lượng nhất quán.

### 7.4. Chuỗi thời gian

Che một time window, một sensor channel hoặc một nhóm kênh liên quan. Baseline có thể là local interpolation, seasonal mean, zero sau normalization hoặc sample cùng operating regime. Với forecasting, không dùng dữ liệu tương lai để tạo baseline nếu deployment chỉ có quá khứ.

### 7.5. Đồ thị

Perturbation có thể:

- Mask node features nhưng giữ topology.
- Bỏ node và incident edges.
- Bỏ một edge.
- Thay một subgraph.
- Hoán vị node attributes trong nhóm có cùng role.

Phân biệt feature dependence với topology dependence. Bỏ node thay đổi cả neighborhood của các node khác do message passing; kết quả không chỉ phản ánh feature của node bị xóa.

### 7.6. Dense prediction

Với segmentation/keypoint/detection, chọn target output cụ thể: class logit tại pixel, score của object, confidence của keypoint hoặc aggregate trong region. Khi perturb spatial input, output coordinates có thể cần inverse-transform hoặc mask tương ứng.

### 7.7. Multimodal models

Có thể ablate từng modality hoặc nhóm cross-modal:

- Chỉ ảnh.
- Chỉ văn bản.
- Chỉ audio.
- Ảnh + văn bản.
- Audio + video.

So sánh modality ablation với modality substitution có điều kiện. Nếu xóa một modality làm score giảm, điều đó cho thấy model sử dụng thông tin từ modality đó trong protocol đã thử; không cho biết phần nào của modality là nguyên nhân.

### 7.8. Feature group có cấu trúc

Với time series nhiều sensor, group theo subsystem; với text, group theo phrase/entity; với graph, group theo motif/subgraph. Grouping nên dựa trên domain semantics hoặc giả thuyết trước khi xem kết quả để giảm cherry-picking.

### 7.9. Giữ alignment

Khi perturb một modality, giữ đồng bộ timestamp, sample ID, spatial coordinates và label mapping. Với audio-video, mute một đoạn audio nhưng giữ video cần đồng bộ thời gian. Với graph, giữ node IDs và edge index mapping nhất quán sau khi lọc.

### 7.10. Bảng lựa chọn perturbation

| Modality | Đơn vị perturbation | Baseline có thể thử | Rủi ro chính |
| --- | --- | --- | --- |
| Ảnh | Patch, superpixel, object | Blur, mean, inpainting | Artifact vùng phẳng |
| Văn bản | Token, span, entity | Mask, neutral token, paraphrase | Mất ngữ pháp/ngữ nghĩa |
| Âm thanh | Time segment, spectrogram patch | Silence, room tone, noise | Tạo khoảng dừng bất thường |
| Time series | Window, channel, sensor group | Interpolation, local mean | Phá seasonality/causality |
| Đồ thị | Node, edge, subgraph | Mask feature, edge removal | Thay đổi topology |
| Multimodal | Modality, aligned segment | Conditional replacement | Mất đồng bộ giữa modalities |

## 8. Ví dụ PyTorch: occlusion map cho ảnh

### 8.1. Hàm chấm điểm mục tiêu

Ví dụ giả định model nhận batch ảnh và trả logits có shape `[batch, num_classes]`. Ta giữ class mục tiêu từ ảnh gốc trong toàn bộ phép thử.

~~~python
import torch
import torch.nn.functional as F


@torch.no_grad()
def target_score(model, images, target_class):
    logits = model(images)
    probs = torch.softmax(logits, dim=-1)
    return probs[:, target_class]
~~~

Có thể thay probability bằng logits nếu muốn tránh saturation của softmax. Không đổi score function giữa baseline và occluded inputs.

### 8.2. Sliding-window occlusion

~~~python
@torch.no_grad()
def occlusion_map(
    model,
    image,
    target_class,
    patch_size=16,
    stride=8,
    baseline_value=0.0,
):
    # image: [1, C, H, W]
    if image.ndim != 4 or image.shape[0] != 1:
        raise ValueError("Expected one image with shape [1, C, H, W]")

    _, channels, height, width = image.shape
    if patch_size <= 0 or stride <= 0:
        raise ValueError("patch_size and stride must be positive")

    original_score = target_score(
        model, image, target_class
    )[0]
    score_map = torch.full(
        (height, width),
        float("nan"),
        device=image.device,
        dtype=image.dtype,
    )

    rows = list(range(0, max(height - patch_size + 1, 1), stride))
    cols = list(range(0, max(width - patch_size + 1, 1), stride))
    if not rows or rows[-1] != max(height - patch_size, 0):
        rows.append(max(height - patch_size, 0))
    if not cols or cols[-1] != max(width - patch_size, 0):
        cols.append(max(width - patch_size, 0))

    for top in rows:
        for left in cols:
            bottom = min(top + patch_size, height)
            right = min(left + patch_size, width)
            perturbed = image.clone()
            perturbed[:, :, top:bottom, left:right] = baseline_value

            score_after = target_score(
                model, perturbed, target_class
            )[0]
            score_drop = original_score - score_after
            score_map[top:bottom, left:right] = torch.nan_to_num(
                score_map[top:bottom, left:right],
                nan=0.0,
            )
            score_map[top:bottom, left:right] += score_drop

    return score_map, original_score
~~~

Đây là implementation minh họa; khi window overlap, code cộng score drop vào các pixel nằm trong nhiều patch. Nếu muốn map là score drop riêng cho từng patch, lưu một grid score theo window thay vì phân bổ lên pixel. Nếu muốn pixel attribution, cần định nghĩa cách chuẩn hóa theo số lần pixel được che.

### 8.3. Chuẩn hóa map theo số lần được che

~~~python
@torch.no_grad()
def normalized_occlusion_map(
    model, image, target_class, patch_size=16, stride=8,
    baseline_value=0.0,
):
    _, _, height, width = image.shape
    score_sum = torch.zeros(
        height, width, device=image.device, dtype=torch.float32
    )
    count = torch.zeros_like(score_sum)
    original_score = target_score(
        model, image, target_class
    )[0].float()

    for top in range(0, height, stride):
        for left in range(0, width, stride):
            bottom = min(top + patch_size, height)
            right = min(left + patch_size, width)
            if bottom <= top or right <= left:
                continue
            perturbed = image.clone()
            perturbed[:, :, top:bottom, left:right] = baseline_value
            after = target_score(
                model, perturbed, target_class
            )[0].float()
            drop = original_score - after
            score_sum[top:bottom, left:right] += drop
            count[top:bottom, left:right] += 1

    result = score_sum / count.clamp_min(1.0)
    result = result.masked_fill(count == 0, float("nan"))
    return result, original_score
~~~

Code thứ hai minh họa cách chia tổng score drop cho số lần mỗi pixel bị che. Nó không phải attribution decomposition duy nhất; score drop của patch là hiệu ứng tương tác của cả vùng.

### 8.4. So sánh baseline

~~~python
zero_map, base_score = normalized_occlusion_map(
    model, image, target_class, baseline_value=0.0
)

channel_mean = image.mean(dim=(-2, -1), keepdim=True)
mean_baseline_image = channel_mean.expand_as(image)
~~~

Để dùng mean baseline theo từng patch, thay patch bằng channel mean hoặc mean pixel được xác định từ training data. Lưu ý mean của một ảnh không nhất thiết là baseline đại diện cho toàn bộ training distribution.

### 8.5. Batching perturbations

Code trên gọi model từng patch nên dễ hiểu nhưng chậm. Có thể tạo batch các perturbed images rồi forward cùng lúc. Khi batching:

- Giữ target class giống nhau.
- Giới hạn batch size theo GPU memory.
- Đảm bảo thứ tự score khớp với tọa độ patch.
- Chạy model ở eval mode để BatchNorm/Dropout không thay đổi output giữa các queries.

### 8.6. Overlay visualization

Occlusion map có thể overlay lên ảnh gốc bằng colormap. Trước khi hiển thị:

- Xử lý NaN ở vùng chưa được che.
- Chuẩn hóa scale có chủ đích, ví dụ percentile.
- Hiển thị colorbar ghi rõ score drop.
- Giữ cùng color scale khi so sánh nhiều ảnh.

Không chuẩn hóa từng ảnh theo min/max nếu muốn so sánh magnitude giữa samples, vì thao tác đó xóa thông tin scale.

### 8.7. Model mode và preprocessing

Đặt model ở eval mode, dùng đúng preprocessing của inference và không vô tình perturb ảnh trước khi normalization trong khi baseline được định nghĩa ở normalized space. Nếu input đã normalize, baseline zero tương ứng mean theo normalization channel chứ không phải pixel đen.

## 9. Ví dụ PyTorch: feature ablation và permutation

### 9.1. Score trên một tập dữ liệu

Ví dụ classifier nhận tensor feature vector. Hàm sau giữ cố định target class và trả score cho mỗi sample:

~~~python
@torch.no_grad()
def class_scores(model, features, target_class):
    model.eval()
    logits = model(features)
    return logits[:, target_class]
~~~

Dùng logit làm score để tránh softmax saturation. Nếu cần probability, dùng cùng một hàm cho original và perturbed inputs.

### 9.2. Ablate một feature

~~~python
@torch.no_grad()
def feature_ablation_scores(
    model, features, target_class, feature_index, baseline_value
):
    model.eval()
    original = class_scores(model, features, target_class)
    perturbed = features.clone()
    perturbed[:, feature_index] = baseline_value
    after = class_scores(model, perturbed, target_class)
    return original - after
~~~

Hàm trả về một score difference cho mỗi sample. Baseline phải ở cùng scale/preprocessing với feature tensor. Với categorical feature, dùng một category hợp lệ thay vì số trung bình tùy tiện.

### 9.3. Group ablation

~~~python
@torch.no_grad()
def group_ablation_scores(
    model, features, target_class, feature_indices, baseline_values
):
    model.eval()
    original = class_scores(model, features, target_class)
    perturbed = features.clone()
    perturbed[:, feature_indices] = baseline_values
    after = class_scores(model, perturbed, target_class)
    return original - after
~~~

`baseline_values` có thể là scalar broadcast hoặc vector có độ dài bằng số feature được ablate. Nếu group chứa feature khác units, baseline cần được xác định riêng từng chiều.

### 9.4. Permutation importance

~~~python
@torch.no_grad()
def permutation_importance(
    model, features, labels, metric_fn, repeats=10, seed=0
):
    model.eval()
    generator = torch.Generator(device=features.device)
    generator.manual_seed(seed)

    baseline_metric = metric_fn(model, features, labels)
    num_features = features.shape[1]
    results = torch.zeros(
        repeats, num_features, device=features.device
    )

    for repeat in range(repeats):
        for feature_index in range(num_features):
            order = torch.randperm(
                features.shape[0],
                generator=generator,
                device=features.device,
            )
            permuted = features.clone()
            permuted[:, feature_index] = features[
                order, feature_index
            ]
            permuted_metric = metric_fn(
                model, permuted, labels
            )
            # Assumes metric_fn is a score where larger is better.
            results[repeat, feature_index] = (
                baseline_metric - permuted_metric
            )

    return results.mean(dim=0), results.std(dim=0, unbiased=False)
~~~

Hàm giả định `metric_fn` trả scalar score càng lớn càng tốt, ví dụ accuracy hoặc AUROC. Nếu dùng loss càng thấp càng tốt, công thức importance cần đảo lại. Với GPU, việc tạo permutation index và index tensor phải cùng device; khi dataset lớn, có thể chạy theo batches.

### 9.5. Giới hạn của permutation code

Đoạn code hoán vị một cột độc lập, nên có thể phá correlation giữa feature. Nó phù hợp để đo marginal permutation importance theo protocol này. Với feature tương quan, cân nhắc group permutation hoặc conditional replacement.

### 9.6. Repeated permutation và uncertainty

Trả mean/std qua nhiều repeats giúp thấy độ nhạy theo permutation seed. Nhưng std này chỉ phản ánh variability của phép hoán vị trên dataset đã chọn; nó không bao gồm uncertainty do sampling dataset, model training seed hoặc domain shift. Muốn suy luận rộng hơn cần bootstrap theo sample/group hoặc nhiều model seeds.

## 10. Deletion, insertion và ranking evaluation

### 10.1. Chuẩn bị ranking

Cho attribution map \(A\), flatten các vị trí/feature thành score rồi sắp xếp giảm dần. Với ảnh, có thể rank patch; với text, rank token/span; với graph, rank node/edge. Đảm bảo ranking units trùng với units sẽ perturb.

### 10.2. Deletion protocol

1. Chọn input gốc và target score.
2. Sắp xếp feature theo attribution score.
3. Thay top-k feature bằng baseline.
4. Đo target score sau mỗi bước.
5. Lặp với random/reverse rankings.

Curve giảm nhanh hơn random có thể là bằng chứng ranking xác định được vùng làm score giảm trong protocol. Nếu curve không giảm, có thể ranking yếu, feature dư thừa hoặc baseline không phù hợp.

### 10.3. Insertion protocol

1. Khởi tạo input bằng baseline.
2. Thêm dần top-ranked features từ input gốc.
3. Đo target score ở mỗi bước.
4. So với random/reverse ordering.

Input baseline ban đầu cần được xác định cẩn thận. Với ảnh, baseline đen có thể rất xa dữ liệu tự nhiên; với văn bản, câu toàn mask có thể làm model phản ứng bất thường.

### 10.4. Curve normalization

Khi so sánh input có số feature khác nhau, chuẩn hóa trục x theo tỷ lệ phần trăm feature được perturb. Không chuẩn hóa trục y theo từng sample nếu cần so sánh magnitude tuyệt đối. Báo số bước, step size, baseline và score.

### 10.5. Area under deletion/insertion

Có thể tính diện tích dưới curve bằng trapezoidal rule. Với deletion, score thấp hơn sớm thường tốt hơn cho ranking; với insertion, score cao hơn sớm thường tốt hơn. Vì vậy, hướng tốt/xấu của AUC phụ thuộc curve definition. Luôn báo công thức và chiều tối ưu.

### 10.6. Comprehensiveness và sufficiency theo nhiều k

Không chỉ đánh giá một top-k. Vẽ comprehensiveness/sufficiency theo \(k\) hoặc phần trăm feature được giữ/xóa. Một explanation có thể tốt ở top 5% nhưng kém khi mở rộng top 30%.

### 10.7. Randomized ranking control

Chạy nhiều random permutations để tạo null distribution của curve/AOPC. So sánh explanation với mean và quantiles của random baseline. Một lần random không đủ để xác định ranking có vượt mức ngẫu nhiên ổn định hay không.

### 10.8. Sanity check bằng label/model randomization

Một explanation method nhạy với model cần phản ánh thay đổi khi model weights hoặc labels bị randomize. Nếu heatmap gần như không đổi sau khi randomize model, explanation có thể chủ yếu phản ánh image prior/edge structure thay vì learned decision function. Sanity check này bổ sung cho deletion/insertion chứ không thay thế.

## 11. Diễn giải feature dependence một cách thận trọng

### 11.1. Dependence không phải causality

Nếu xóa feature làm score giảm, chỉ có thể kết luận score phụ thuộc vào perturbation đã định trên sample/model đó. Không thể suy ra thay đổi feature ngoài đời sẽ gây thay đổi outcome theo cùng mức. Causal claim cần thiết kế can thiệp và giả định nhân quả rõ hơn.

### 11.2. Correlation và redundancy

Feature tương quan có thể thay thế lẫn nhau. Ablate riêng từng feature có thể cho importance thấp, trong khi ablate cả group cho score change lớn. Ngược lại, group ablation tạo input xa phân phối và làm score thay đổi quá mạnh. Báo cả individual và grouped tests nếu redundancy là câu hỏi trọng tâm.

### 11.3. Off-manifold perturbations

Perturbation có thể tạo input mà model chưa từng gặp. Ví dụ:

- Ảnh có một mảng màu phẳng bất thường.
- Câu mất chủ ngữ hoặc đảo quan hệ ngữ nghĩa.
- Chuỗi thời gian có một đoạn zero dài không thể xảy ra.
- Graph bị tách thành các thành phần không hợp lệ.

Model response khi đó có thể phản ánh OOD behavior. Kiểm tra realism bằng domain constraints, density/nearest-neighbor diagnostics hoặc human review.

### 11.4. Perturbation severity

Nếu thay đổi quá nhỏ, output gần như không đổi; nếu thay đổi quá lớn, model có thể mất toàn bộ ngữ cảnh. Thử nhiều mức severity và báo dose-response curve. Không chọn duy nhất mức làm kết quả mong muốn nổi bật.

### 11.5. Class switch

Khi perturbation làm argmax chuyển class, ghi lại cả target-class score và predicted class mới. Score của class ban đầu vẫn là target cố định; predicted class mới là một outcome khác, không thay thế score ban đầu.

### 11.6. Calibration

Probability change có thể bị ảnh hưởng bởi calibration. Nếu cần đánh giá decision confidence, dùng calibrated probabilities trên validation set; nếu cần sensitivity của raw decision function, logits/margins có thể phù hợp hơn. Không fit calibration trên test labels.

### 11.7. Data leakage trong reference selection

Chọn baseline/reference từ test labels hoặc subgroup outcome có thể đưa label information vào explanation. Dùng train/validation references theo protocol định trước và tách dữ liệu audit nếu cần human labels.

### 11.8. Multiple comparisons

Quét hàng nghìn patches/features làm tăng khả năng tìm thấy một score drop lớn do ngẫu nhiên. Dùng control perturbations, repeated samples và uncertainty estimates; tránh chỉ báo vùng có score cao nhất mà không nêu search procedure.

### 11.9. Aggregation có thể che subgroup

Một feature có thể quan trọng với domain A nhưng không quan trọng hoặc có tác động ngược ở domain B. Báo per-class/per-domain distributions và sample counts. Không suy rộng từ một local explanation sang toàn bộ model.

### 11.10. Explanation method cũng cần validation

Kiểm tra:

- Sensitivity với model parameters.
- Stability qua baseline/seed.
- Agreement với randomized controls.
- Deletion/insertion performance.
- Plausibility của perturbed samples.
- Consistency giữa các modality/subgroups.

Không một metric đơn lẻ nào chứng minh explanation đúng hoàn toàn.

## 12. Failure modes và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Mọi vùng occlusion đều làm score giảm | Baseline tạo input OOD hoặc model nhạy với mất pixel | Thử blur/conditional baseline và random patches |
| Heatmap đổi mạnh theo patch size | Attribution phụ thuộc scale của perturbation | Báo nhiều patch sizes/strides |
| Background có score cao | Shortcut hoặc vùng background bị mask bất thường | So foreground/background và held-out backgrounds |
| Permutation importance gần 0 | Feature dư thừa/tương quan hoặc metric không nhạy | Group permutation và conditional replacement |
| Một feature có importance rất lớn | Feature leakage hoặc permutation tạo tổ hợp vô lý | Audit data, conditional perturbation, subgroup test |
| Deletion curve không tốt hơn random | Ranking yếu hoặc baseline không phù hợp | Kiểm tra score, ranking unit và baseline |
| Insertion curve tăng chậm | Baseline quá OOD hoặc feature order không hữu ích | Dùng baseline tự nhiên hơn, so random controls |
| Perturbation làm class switch | Target score thay đổi hoặc model bất ổn | Giữ class gốc, báo predicted class riêng |
| Kết quả trái chiều giữa domains | Feature dependence không đồng nhất | Báo theo domain/class và sample counts |
| Explanation ổn định nhưng không faithful | Method phản ánh input prior/artifact | Model/label randomization sanity checks |

### 12.1. Tất cả patch đều có score drop

Nếu mọi patch đều làm score giảm tương tự, có thể model cần toàn bộ context hoặc baseline làm ảnh bất thường. So sánh với random patch controls, blur baseline, patch nhỏ hơn và patch cùng diện tích ở background. Không suy ra toàn bộ ảnh quan trọng như nhau chỉ từ một baseline.

### 12.2. Occlusion map quá nhiễu

Kiểm tra patch size, stride, normalization, target score và model eval mode. Map nhiễu có thể do patch quá nhỏ, output score biến động mạnh hoặc baseline không ổn định. Tăng patch size có thể làm map mượt nhưng giảm localization; báo trade-off thay vì chỉ smoothing đến khi hình đẹp.

### 12.3. Importance của feature tương quan thấp bất ngờ

Permutation độc lập phá tương quan và tạo sample bất thường; ablation một feature có thể được feature khác thay thế. Thử group permutation, conditional replacement và domain-specific subgroup analysis. Giải thích rõ câu hỏi marginal hay conditional dependence.

### 12.4. Importance lớn nhưng model vẫn dự đoán đúng sau perturb

Score có thể giảm nhưng chưa vượt decision boundary. Báo cả score change, class switch và task metric. Độ nhạy của confidence khác với độ nhạy của accuracy.

### 12.5. Score tăng sau khi che

Điều này không nhất thiết là lỗi code. Vùng bị che có thể chứa evidence chống lại class mục tiêu, hoặc baseline vô tình thêm tín hiệu thuận lợi. Kiểm tra sign, target class, perturbation realism và các baseline khác.

### 12.6. Feature ranking phụ thuộc baseline

Nếu ranking thay đổi mạnh giữa zero, mean, blur hoặc inpainting, kết luận chưa robust. Báo từng baseline và mô tả feature nào nhất quán. Không gộp nhiều baseline thành một map nếu chưa định nghĩa cách aggregation.

### 12.7. Permutation làm metric giảm mạnh do OOD

Hoán vị feature có thể phá cấu trúc dữ liệu. So với conditional permutation hoặc group-wise permutation; kiểm tra nearest-neighbor distance/domain plausibility. Nếu không tạo được perturbation hợp lệ, báo hạn chế thay vì diễn giải score drop như importance thuần.

### 12.8. Code có stochastic layers

Dropout hoặc BatchNorm ở train mode có thể làm output thay đổi ngay cả khi input không đổi. Đặt model eval mode, cố định random seeds khi cần và kiểm tra score gốc lặp lại nhiều lần. Với stochastic model có chủ đích, lấy trung bình nhiều forward samples và báo uncertainty.

### 12.9. Attribution map không khớp domain semantics

Một vùng pixel có thể không tương ứng object; token có thể là subword; node có thể đại diện thực thể phức hợp. Chọn grouping có ý nghĩa domain và kiểm tra với chuyên gia khi kết quả dùng cho quyết định quan trọng.

### 12.10. Compute quá lớn

Giảm số query bằng patch stride lớn hơn, batching, subsampling samples hoặc dùng coarse-to-fine search. Ghi rõ thay đổi làm giảm độ phân giải/coverage ra sao. Không so sánh map có query budget khác nhau mà không nêu giới hạn.

## 13. Quy trình thí nghiệm và báo cáo

### 13.1. Xác định giả thuyết

Viết giả thuyết có thể kiểm tra, ví dụ:

- Model phân loại ảnh phụ thuộc vào background hơn object.
- Dự báo lỗi thiết bị phụ thuộc quá nhiều vào một sensor channel.
- Classifier văn bản dựa vào source phrase thay vì nội dung.
- Graph model phụ thuộc vào một loại edge có thể là shortcut.

Nêu feature/group, target score, baseline, expected direction và control perturbation trước khi chạy.

### 13.2. Chọn evaluation set

Dùng validation/test có nhãn độc lập với training. Nếu mục tiêu là phát hiện shortcut theo domain, cần có held-out domain hoặc subgroup nơi feature nghi ngờ thay đổi. Không chọn sample chỉ vì explanation của nó nổi bật.

### 13.3. Xác định target score

Ghi:

- Model output layer.
- Target class/target component.
- Logit, probability, margin hay loss.
- Có giữ class mục tiêu cố định sau perturbation hay không.

Với class explanation, target thường là class gốc hoặc ground-truth class; hai lựa chọn trả lời câu hỏi khác nhau.

### 13.4. Định nghĩa perturbation protocol

Ghi:

- Feature unit/grouping.
- Baseline hoặc replacement distribution.
- Patch/window size và stride.
- Noise scale hoặc deletion fraction.
- Random seed và số repeats.
- Marginal hay conditional replacement.
- Cách xử lý invalid/OOD samples.

### 13.5. Chọn control

Tối thiểu nên có random perturbation cùng kích thước. Khi phù hợp, thêm reverse ranking, feature group đối chứng, baseline khác và model/label randomization sanity check.

### 13.6. Báo cáo định lượng

Bảng báo cáo có thể gồm:

| Model/Group | Baseline | Score drop | Deletion AUC | Insertion AUC | Random control | Samples |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Model A / Group 1 | Blur | ... | ... | ... | ... | ... |
| Model A / Group 2 | Blur | ... | ... | ... | ... | ... |
| Model A / Group 1 | Mean | ... | ... | ... | ... | ... |

Điền số liệu đo thực tế; không xem các dấu ba chấm là kết quả.

### 13.7. Báo cáo uncertainty

Dùng bootstrap theo sample hoặc entity/group khi các observations có tương quan. Báo mean, median, quantiles hoặc confidence interval. Nếu lặp perturbation seeds, phân biệt uncertainty do perturbation sampling với uncertainty do sample selection/model training.

### 13.8. Phân tích subgroup

Tổng hợp theo class, domain, device, time period, demographic groups nếu được phép và phù hợp mục tiêu, hoặc theo chất lượng input. Chú ý sample count; subgroup nhỏ có estimate không ổn định.

### 13.9. Trực quan hóa

Với heatmap:

- Hiển thị ảnh gốc và perturbation baseline.
- Thêm colorbar và đơn vị score.
- Dùng cùng scale khi so sánh.
- Ghi patch size/stride.
- Không che mất vùng score âm.

Với feature importance:

- Hiển thị mean và uncertainty.
- Ghi rõ metric và baseline.
- Nhóm correlated features nếu có lý do.
- Hiển thị random control.

### 13.10. Cách viết kết luận

Kết luận tốt nêu feature, model, dataset/domain, perturbation, baseline, target score và mức uncertainty. Ví dụ: “Trên validation images của camera B, thay patch background bằng blur baseline làm logit lớp xe giảm trung bình 0.8; mức giảm lớn hơn random patches cùng diện tích.” Câu này mô tả đúng protocol, không tuyên bố background là nguyên nhân nhân quả của mọi dự đoán.

### 13.11. Quyết định sử dụng

Nếu phát hiện dependence đáng lo ngại, có thể:

- Thu thập dữ liệu cân bằng hơn.
- Tạo split theo group/domain.
- Augment hoặc counterfactual background.
- Loại metadata shortcut khỏi input.
- Huấn luyện lại và lặp perturbation tests.

Sau can thiệp, cần đánh giá lại accuracy, robustness và dependence; không mặc định heatmap đẹp hơn đồng nghĩa model tốt hơn.

## 14. Bài tập thực hành và tự đối chiếu

Các số liệu dưới đây là giả định để luyện tính toán và thiết kế thí nghiệm, không phải kết quả benchmark.

### Bài 1 — Occlusion score

Một classifier có target logit ban đầu là 3.2. Sau khi che patch A, logit là 1.1; sau khi che patch B, logit là 3.8.

1. Tính occlusion score của A và B theo \(O(G;x)=s(x)-s(x_{\setminus G})\).
2. Diễn giải dấu của từng kết quả.
3. Vì sao không thể kết luận B “không quan trọng” chỉ từ một baseline?

### Bài 2 — Baseline sensitivity

Một vùng ảnh có score drop 1.4 với zero baseline, 0.3 với blur baseline và 0.1 với inpainting baseline.

1. Kết quả cho thấy điều gì về độ nhạy với baseline?
2. Cần báo cáo thế nào?
3. Đề xuất một control perturbation.

### Bài 3 — Permutation importance

Baseline accuracy là 0.90. Sau khi hoán vị feature X1, accuracy là 0.84; sau khi hoán vị X2, accuracy là 0.895.

1. Tính permutation importance theo baseline minus perturbed accuracy.
2. Diễn giải thận trọng kết quả.
3. Nêu một lý do X2 có importance thấp nhưng vẫn có thể được model dùng.

### Bài 4 — Correlated features

Hai sensor A và B đo gần như cùng một đại lượng. Ablate A riêng làm score giảm 0.02; ablate B riêng giảm 0.01; ablate cả A và B giảm 0.45.

Giải thích vì sao kết quả này có thể xảy ra và đề xuất hai phép thử tiếp theo.

### Bài 5 — Deletion curve

Target score ở các mức xóa top-ranked features là:

| Tỷ lệ feature đã xóa | Explanation ranking | Random ranking |
| ---: | ---: | ---: |
| 0% | 0.90 | 0.90 |
| 10% | 0.65 | 0.86 |
| 20% | 0.40 | 0.80 |
| 40% | 0.20 | 0.61 |
| 60% | 0.12 | 0.40 |

1. So sánh hai đường cong.
2. Nêu điều kiện baseline cần được kiểm soát.
3. Vì sao deletion curve chưa chứng minh explanation là causal?

### Bài 6 — Comprehensiveness và sufficiency

Với \(s_c(x)=0.85\), score sau khi xóa nhóm G là 0.30, score khi chỉ giữ G là 0.72.

1. Tính comprehensiveness.
2. Tính sufficiency gap theo định nghĩa bài học.
3. Diễn giải trade-off.

### Bài 7 — Text perturbation

Một sentiment classifier dự đoán positive cho câu có cụm “not bad at all”. Xóa riêng token “not” làm score positive tăng; xóa cả cụm “not bad” làm score thay đổi mạnh hơn.

1. Vì sao token-level deletion và phrase-level deletion có thể khác?
2. Baseline nào có thể giảm artifact ngữ pháp?
3. Nêu giới hạn khi kết luận về dependence.

### Bài 8 — Time series

Một model dự đoán lỗi motor. Che một window quá khứ 10 bước bằng zero làm score lỗi giảm; che cùng window bằng interpolation gần như không đổi.

Giải thích vai trò baseline và đề xuất thêm một phép thử để phân biệt phụ thuộc vào mức tín hiệu với phụ thuộc vào discontinuity.

### Bài 9 — Graph perturbation

Bỏ một node làm score graph classification giảm mạnh. Nêu ít nhất ba thay đổi ngoài node feature có thể xảy ra do node removal và cách tách topology dependence khỏi feature dependence.

### Bài 10 — Shortcut detection

Model nhận diện động vật có accuracy cao trên validation ngẫu nhiên nhưng giảm mạnh trên ảnh chụp ở background mới. Đề xuất protocol perturbation/control để kiểm tra model có dựa vào background.

### Bài 11 — Conditional vs marginal permutation

Trong dataset nhà ở, diện tích nhà và số phòng tương quan mạnh. Permutation độc lập diện tích tạo nhiều cặp diện tích/số phòng bất thường.

1. Vì sao marginal permutation có thể làm importance tăng giả?
2. Conditional permutation thay đổi điều gì?
3. Conditional model có rủi ro gì?

### Bài 12 — Báo cáo kết quả

Một nhóm chỉ báo heatmap của một ảnh, không nêu baseline, patch size, target score hoặc random control. Liệt kê các thông tin cần bổ sung trước khi chấp nhận kết luận.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** A: \(3.2-1.1=\boxed{2.1}\), score giảm mạnh. B: \(3.2-3.8=\boxed{-0.6}\), score tăng sau khi che B. B có thể chứa evidence chống lại class mục tiêu hoặc baseline tạo tín hiệu thuận lợi; cần thử baseline/control khác.

**Bài 2.** Kết quả phụ thuộc mạnh vào baseline. Zero có thể tạo artifact, còn blur/inpainting giữ lại một phần context. Báo từng baseline, patch size và uncertainty; thêm random patch cùng diện tích hoặc conditional inpainting control.

**Bài 3.** X1: \(0.90-0.84=\boxed{0.06}\). X2: \(0.90-0.895=\boxed{0.005}\). X2 có marginal permutation effect nhỏ theo protocol. Nó vẫn có thể được model dùng nhưng thông tin được X1/các feature tương quan thay thế.

**Bài 4.** A và B chứa thông tin dư thừa nên khi bỏ riêng, feature còn lại vẫn hỗ trợ model; bỏ cả hai mới loại tín hiệu chung. Thử group permutation/ablation và conditional replacement; kiểm tra input realism.

**Bài 5.** Explanation ranking làm score giảm nhanh hơn random ở các tỷ lệ đã thử, gợi ý ranking nhạy với target score hơn random. Cần giữ baseline, patch units và query budget như nhau. Perturbation có thể tạo input OOD và không tương đương can thiệp ngoài đời, nên không chứng minh causality.

**Bài 6.** Comprehensiveness \(=0.85-0.30=\boxed{0.55}\). Sufficiency gap \(=0.85-0.72=\boxed{0.13}\). Nhóm G làm score giảm mạnh khi bị xóa và vẫn giữ phần lớn score khi chỉ giữ lại; kết luận vẫn phụ thuộc baseline/perturbation.

**Bài 7.** “Not” đảo nghĩa nên xóa token này làm thay đổi semantics; phrase deletion xóa cả biểu thức và context. Có thể dùng paraphrase giữ nghĩa hoặc replacement có kiểm soát. Kết quả chỉ cho biết score nhạy với thao tác xóa cụ thể, không chứng minh model hiểu negation theo cơ chế con người.

**Bài 8.** Zero tạo discontinuity và giá trị bất thường, còn interpolation giữ tín hiệu mượt. Thử local mean hoặc noise theo sensor, cùng một mask indicator; so sánh trên nhiều windows và operating regimes để phân biệt mức tín hiệu với artifact.

**Bài 9.** Node removal có thể thay degree, connectivity, neighborhood aggregation, graph size và các đường đi message passing. Để tách feature dependence, mask node attributes nhưng giữ node/edges; để đo topology dependence, bỏ edge/node trong khi giữ policy thay feature hợp lệ cho nodes còn lại.

**Bài 10.** Chọn target logit động vật; che/blur background trong khi giữ object, thay background bằng backgrounds cùng domain khác, so với random patches cùng diện tích và object occlusion control. Đánh giá trên held-out backgrounds/cameras và báo score/performance theo subgroup.

**Bài 11.** Marginal permutation phá tương quan và tạo tổ hợp bất thường, làm model phản ứng mạnh với OOD input. Conditional permutation lấy diện tích thay thế từ \(p(\text{area}\mid\text{rooms})\), giữ context plausibility tốt hơn. Conditional model có thể sai hoặc làm mượt quá mức, nên cần audit và uncertainty.

**Bài 12.** Cần target score/class, baseline, patch size/stride, preprocessing, model mode, score map scale/colorbar, sample selection, random control, query count, nhiều baseline/seed, subgroup/domain context và định nghĩa rõ giới hạn kết luận.

</details>

## 15. Checklist occlusion và perturbation analysis

- [ ] Câu hỏi diễn giải và giả thuyết được viết trước khi chạy.
- [ ] Target score/class được xác định và giữ cố định trong phép so sánh.
- [ ] Local hay global explanation được nêu rõ.
- [ ] Feature unit/grouping phù hợp modality và semantics.
- [ ] Baseline/replacement distribution được mô tả đầy đủ.
- [ ] Đã xem xét correlated features và marginal/conditional perturbation.
- [ ] Đã kiểm tra tính hợp lý/OOD của perturbed inputs.
- [ ] Có random/control perturbations cùng kích thước hoặc severity.
- [ ] Occlusion patch size/stride hoặc perturbation dose được ghi lại.
- [ ] Có deletion/insertion hoặc metric phù hợp với câu hỏi.
- [ ] Có repeated runs/uncertainty và phân tích subgroup/domain.
- [ ] Đã kiểm tra model eval mode, preprocessing và stochasticity.
- [ ] Đã xem xét class switch, calibration và score saturation.
- [ ] Báo query budget, runtime và cách chuẩn hóa visualization.
- [ ] Không diễn giải score change thành causal effect nếu thiếu thiết kế nhân quả.
- [ ] Kết luận gắn với model, dataset, baseline và protocol đã thử.
- [ ] Lưu code/config, seeds, references và phiên bản model để tái lập.

**Kết luận:** Occlusion và perturbation là các phép thử hành vi hữu ích để xem model nhạy với vùng, feature hoặc modality nào. Giá trị diễn giải đến từ việc xác định rõ target score, feature grouping, baseline, phép thay thế và control. Correlation, redundancy, off-manifold inputs và baseline sensitivity có thể làm thay đổi kết quả đáng kể. Vì vậy, một kết luận đáng tin cần kết hợp local/global analysis, deletion/insertion hoặc feature-dependence metrics, random controls, subgroup checks và uncertainty, đồng thời giới hạn phát biểu ở đúng protocol đã thực hiện.
