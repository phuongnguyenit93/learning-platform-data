# Phân biệt giải thích cục bộ, toàn cục và phân tích cơ chế bên trong

> **Chương:** Giải thích mô hình  
> **Mô-đun:** AI_DEEP_LEARNING

Giải thích mô hình (model interpretability) nghiên cứu cách con người hiểu được mô hình đã dự đoán như thế nào, dựa vào thông tin nào và giới hạn của kết luận đó ở đâu. Một câu hỏi như “Vì sao mô hình từ chối giao dịch này?” cần một lời giải thích cho một dự đoán cụ thể. Câu hỏi “Nhìn chung mô hình dựa vào đặc trưng nào?” cần phân tích trên nhiều mẫu. Câu hỏi “Bên trong mạng nơ-ron, biểu diễn nào và mạch tính toán nào tạo ra hành vi này?” cần quan sát hoặc can thiệp vào cơ chế bên trong.

Ba hướng tiếp cận tương ứng là **giải thích cục bộ (local explanation)**, **giải thích toàn cục (global explanation)** và **phân tích cơ chế bên trong (mechanistic interpretability)**. Chúng khác nhau về phạm vi, đối tượng quan sát và loại kết luận có thể đưa ra. Một biểu đồ SHAP cho một mẫu không mô tả đầy đủ hành vi toàn mô hình; feature importance trung bình không giải thích chắc chắn một dự đoán riêng; attention map hoặc activation visualization cũng không tự động chứng minh một cơ chế nhân quả.

Bài học này phân biệt ba cấp độ, giới thiệu các phương pháp phổ biến như LIME, SHAP, permutation importance, PDP/ICE, Integrated Gradients, Grad-CAM, activation ablation và activation patching. Ví dụ code minh họa cách tạo giải thích cục bộ/toàn cục và kiểm tra chúng. Trọng tâm là đọc lời giải thích một cách có kiểm chứng: một lời giải thích hữu ích cần phù hợp với hành vi mô hình, ổn định trong điều kiện hợp lý và không khẳng định vượt quá bằng chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt interpretability, explainability và transparency trong bối cảnh học sâu.
2. Xác định khi nào cần local explanation, global explanation hoặc mechanistic analysis.
3. Giải thích cách LIME và SHAP tạo attribution cho một dự đoán.
4. Phân biệt permutation feature importance, PDP, ICE và ALE.
5. Mô tả saliency, Integrated Gradients và Grad-CAM cho mô hình neural network.
6. Phân biệt quan sát activation với can thiệp để kiểm tra cơ chế.
7. Đọc attribution theo đúng baseline, background distribution và đơn vị đầu vào.
8. Đánh giá faithfulness, stability, sensitivity và completeness của lời giải thích.
9. Nhận biết các lỗi như correlated features, out-of-distribution perturbations và attention-as-explanation.
10. Thiết kế quy trình giải thích phù hợp với dữ liệu ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

## 1. Interpretability là gì?

### 1.1. Mục tiêu của giải thích mô hình

Một mô hình học sâu có thể đạt metric dự đoán tốt nhưng vẫn khó hiểu. Người dùng hoặc nhóm phát triển có thể cần biết:
- Yếu tố nào ảnh hưởng đến một dự đoán cụ thể?
- Mô hình thường dựa vào những tín hiệu nào trên toàn bộ tập dữ liệu?
- Mô hình có sử dụng shortcut hoặc proxy không mong muốn không?
- Thay đổi một feature có làm dự đoán thay đổi không?
- Một neuron, channel, head hoặc nhóm phép tính có vai trò gì?
- Khi nào lời giải thích không đáng tin và cần chuyển sang kiểm tra khác?

Interpretability không phải một metric duy nhất. Đây là tập hợp phương pháp để quan sát, mô tả và kiểm tra hành vi của mô hình ở các cấp độ khác nhau.

### 1.2. Interpretability, explainability và transparency

Các thuật ngữ này đôi khi được dùng thay thế nhau. Trong bài học này:
- **Interpretability:** mức độ con người có thể hiểu quan hệ giữa input, biểu diễn và output của mô hình.
- **Explainability:** các phương pháp tạo lời giải thích cho dự đoán hoặc hành vi của mô hình.
- **Transparency:** mức độ cấu trúc, tham số, dữ liệu và quy trình của mô hình có thể được kiểm tra trực tiếp.

Một mô hình tuyến tính với ít feature thường minh bạch hơn một Transformer hàng tỷ tham số. Một phương pháp post-hoc có thể giải thích một phần hành vi của Transformer mà không làm mô hình trở nên hoàn toàn transparent.

### 1.3. Hai trục phân loại hữu ích

Không nên chỉ phân loại phương pháp theo tên. Có thể đặt chúng trên hai trục:

**Phạm vi giải thích**
- Local: một input, một dự đoán hoặc một nhóm rất nhỏ.
- Global: hành vi trên một phân phối hoặc tập dữ liệu.

**Cách tiếp cận**
- Model-agnostic: chỉ cần truy cập input-output của mô hình.
- Model-specific: tận dụng gradient, activation, kiến trúc hoặc tham số nội bộ.
- Intrinsic: mô hình được thiết kế để dễ hiểu ngay từ đầu.
- Post-hoc: giải thích được tạo sau khi mô hình đã huấn luyện.

Mechanistic interpretability thường model-specific và nghiên cứu cấu trúc nội bộ; nhưng local/global vẫn có thể áp dụng cho câu hỏi cơ chế tùy phạm vi mẫu hoặc hành vi đang khảo sát.

## 2. Giải thích cục bộ (local explanation)

### 2.1. Câu hỏi cục bộ

Local explanation tập trung vào một input $x$ và output cụ thể $f(x)$. Ví dụ:
- Vì sao mô hình chấm điểm tín dụng thấp cho hồ sơ này?
- Những vùng ảnh nào làm mô hình dự đoán “xe đạp”?
- Token nào ảnh hưởng đến phân loại cảm xúc của câu này?
- Những khoảng thời gian nào góp phần vào cảnh báo bất thường?
- Những node hoặc cạnh nào liên quan đến dự đoán của node đang xét?

Lời giải thích cục bộ có thể là attribution theo feature, vùng ảnh, token, thời điểm, một mô hình surrogate quanh điểm đang xét hoặc một phản thực (counterfactual).

### 2.2. Feature attribution

Với một dự đoán $f(x)$, attribution gán điểm đóng góp cho từng feature:

$$
\phi_1,\phi_2,\ldots,\phi_d.
$$

Một số phương pháp có dạng additive:

$$
f(x)\approx \phi_0+\sum_{i=1}^{d}\phi_i,
$$

trong đó $\phi_0$ là baseline value và $\phi_i$ là attribution của feature thứ $i$. Dấu dương/âm thường thể hiện đóng góp tương đối so với baseline theo quy ước của phương pháp.

Attribution không tự động là tác động nhân quả. Nó mô tả cách một phương pháp phân bổ chênh lệch dự đoán theo giả định nhất định.

### 2.3. LIME: Local Interpretable Model-agnostic Explanations

LIME xây một mô hình đơn giản cục bộ để xấp xỉ hành vi mô hình phức tạp quanh input cần giải thích.

Quy trình khái quát:
1. Chọn một input $x$ cần giải thích.
2. Tạo các perturbations lân cận bằng cách che, bỏ hoặc thay đổi một số thành phần.
3. Chạy black-box model trên các mẫu đã perturb.
4. Gán trọng số cao hơn cho mẫu gần input gốc.
5. Fit một surrogate đơn giản, thường là linear model có regularization.
6. Đọc hệ số surrogate như lời giải thích cục bộ.

Một dạng objective:

$$
\arg\min_{g\in\mathcal G}
\sum_{z\in\mathcal Z}
\pi_x(z)\big(f(z)-g(z)\big)^2
+
\Omega(g),
$$

trong đó:
- $f$ là mô hình cần giải thích.
- $g$ là surrogate dễ hiểu.
- $\pi_x(z)$ là trọng số độ gần giữa $z$ và input $x$.
- $\Omega(g)$ phạt độ phức tạp của surrogate.

**Ưu điểm:** model-agnostic, có thể dùng với nhiều loại mô hình và giải thích một dự đoán riêng.

**Giới hạn:**
- Kết quả phụ thuộc cách tạo perturbations và distance metric.
- Mẫu perturb có thể không hợp lệ hoặc nằm ngoài phân phối thật.
- Surrogate có thể xấp xỉ kém nếu hành vi mô hình phi tuyến mạnh quanh điểm đang xét.
- Seed, kernel width và số perturbations có thể làm lời giải thích thay đổi.

LIME trả lời “một surrogate cục bộ đang mô tả dự đoán này như thế nào?”, không chứng minh surrogate là cơ chế thật bên trong mạng.

### 2.4. SHAP: Shapley additive explanations

SHAP dựa trên ý tưởng Shapley values trong cooperative game theory. Mỗi feature được xem như một người chơi; giá trị của feature được tính bằng đóng góp biên trung bình qua các tập hợp feature khác nhau.

Một biểu thức Shapley value:

$$
\phi_i
=
\sum_{S\subseteq F\setminus\{i\}}
\frac{|S|!(|F|-|S|-1)!}{|F|!}
\left[
v(S\cup\{i\})-v(S)
\right],
$$

trong đó:
- $F$ là tập tất cả features.
- $S$ là một tập con không chứa feature $i$.
- $v(S)$ là giá trị kỳ vọng của mô hình khi chỉ biết các feature trong $S$, theo cách định nghĩa background/missing-feature semantics đã chọn.

SHAP thường biểu diễn dự đoán thành baseline cộng attribution:

$$
f(x)=\phi_0+\sum_i\phi_i
$$

trong các thiết lập additive phù hợp.

**Ưu điểm:**
- Có cơ sở axiomatic rõ ràng trong game-theoretic attribution.
- Có thể so sánh đóng góp feature giữa các mẫu khi cùng cách định nghĩa baseline.
- Có các implementation tối ưu cho cây, linear models và neural networks.

**Giới hạn:**
- Tính toán có thể tốn kém, đặc biệt với mô hình/phương thức phức tạp.
- Kết quả phụ thuộc background distribution và cách xử lý feature bị thiếu.
- Feature tương quan khiến việc phân bổ đóng góp không duy nhất theo trực giác đơn giản.
- Attribution không phải causal effect.

Với feature phụ thuộc mạnh, cách dùng conditional expectation và cách giả định feature độc lập/interventional có thể cho kết quả khác nhau. Phải ghi rõ explainer, masker, background dataset và output đang giải thích.

### 2.5. Counterfactual explanations

Counterfactual tìm một input thay đổi tối thiểu sao cho output chuyển sang kết quả mong muốn:

$$
x^*
=
\arg\min_{x'}
d(x,x')
\quad
\text{subject to}
\quad
f(x')\in\mathcal Y_{\mathrm{desired}}.
$$

Ví dụ:
- Hồ sơ nào cần thay đổi để đạt điều kiện phê duyệt?
- Nếu tăng một chỉ số cảm biến thì cảnh báo có biến mất?
- Những từ nào cần thay đổi để câu được phân loại sang nhãn khác?

Counterfactual hữu ích cho hành động và phản hồi người dùng, nhưng phải thỏa:
- Feature có thể thay đổi trong thực tế.
- Ràng buộc logic/domain.
- Quan hệ giữa các feature không bị phá vỡ.
- Không yêu cầu thay đổi thuộc tính nhạy cảm hoặc bất biến.
- Input mới vẫn nằm trong vùng dữ liệu hợp lý.

Một counterfactual chỉ làm đổi output nhưng tạo ra hồ sơ bất khả thi thì không phải lời khuyên thực tế.

### 2.6. Local explanation không đồng nghĩa causal explanation

Nếu attribution nói feature $x_i$ có đóng góp dương, điều đó không có nghĩa can thiệp tăng $x_i$ sẽ làm output tăng tương ứng. Feature có thể tương quan với biến khác, là proxy cho một yếu tố ẩn hoặc chỉ có vai trò trong mô hình đã học.

Để phát biểu nhân quả, cần giả định causal graph, thiết kế can thiệp hoặc dữ liệu phù hợp. Post-hoc feature attribution thường là giải thích hành vi của predictor, không phải mô hình nhân quả của thế giới.

## 3. Giải thích toàn cục (global explanation)

### 3.1. Câu hỏi toàn cục

Global explanation nghiên cứu hành vi mô hình trên một phân phối hoặc tập dữ liệu đại diện:
- Những feature nào quan trọng nhất nói chung?
- Quan hệ giữa một feature và dự đoán có tuyến tính hay phi tuyến?
- Mô hình có phụ thuộc quá nhiều vào một nguồn dữ liệu không?
- Có nhóm input nào được xử lý khác biệt?
- Mô hình có học shortcut trên toàn bộ dataset không?

Global explanation không đơn giản là lấy một local explanation rồi gọi đó là toàn cục. Cần tổng hợp trên nhiều mẫu, kiểm tra độ biến thiên và xác định phân phối dùng để tổng hợp.

### 3.2. Permutation feature importance

Permutation importance đo mức suy giảm metric khi xáo trộn một feature trên tập đánh giá:

$$
I_j
=
M(f,X,y)
-
M(f,X_{\pi(j)},y),
$$

với:
- $M$ là metric theo hướng càng cao càng tốt.
- $X_{\pi(j)}$ là dữ liệu sau khi hoán vị cột $j$.
- $I_j$ lớn cho thấy metric phụ thuộc vào feature đó trong phép thử này.

Nếu metric càng thấp càng tốt, cần đảo dấu hoặc định nghĩa score tương ứng.

Quy trình:
1. Tính metric baseline trên tập đánh giá.
2. Hoán vị một feature, giữ các cột khác.
3. Tính lại metric.
4. Lặp nhiều lần để ước lượng độ biến thiên.
5. Xếp hạng mức suy giảm trung bình.

**Ưu điểm:** model-agnostic, đo ảnh hưởng tới metric thật trên tập đánh giá.

**Giới hạn:**
- Feature tương quan có thể thay thế lẫn nhau; hoán vị một feature có thể không làm metric giảm dù nhóm feature quan trọng.
- Hoán vị độc lập có thể tạo tổ hợp feature phi thực tế.
- Kết quả phụ thuộc tập đánh giá và metric.
- Đây là importance toàn cục theo phân phối đánh giá, không phải ảnh hưởng nhân quả.

Có thể dùng grouped permutation cho nhóm feature tương quan hoặc hoán vị có điều kiện nếu có phương pháp phù hợp.

### 3.3. Partial Dependence Plot (PDP)

PDP mô tả dự đoán trung bình khi cố định một feature hoặc một nhóm feature ở giá trị nhất định, đồng thời lấy trung bình trên phân phối các feature còn lại:

$$
\operatorname{PD}_j(z)
=
\mathbb E_{X_{-j}}
[
f(z,X_{-j})
].
$$

PDP giúp quan sát quan hệ trung bình giữa feature $j$ và output mô hình.

Hạn chế quan trọng: khi feature có tương quan, việc cố định $x_j=z$ trong khi giữ nguyên các feature khác có thể tạo ra tổ hợp không xuất hiện trong dữ liệu. PDP có thể ngoại suy qua vùng không có support và che khuất khác biệt giữa các subgroup.

### 3.4. Individual Conditional Expectation (ICE)

ICE vẽ đường dự đoán riêng cho từng mẫu khi thay đổi một feature:

$$
\operatorname{ICE}_i(z)
=
f(z,x_{i,-j}).
$$

PDP là trung bình của các ICE curves. ICE cho thấy hiệu ứng không đồng nhất giữa các mẫu mà PDP có thể che đi.

Nếu các ICE curves gần song song, tác động của feature có thể tương tự giữa các mẫu. Nếu chúng giao nhau hoặc có độ dốc khác nhau, mô hình có thể có tương tác hoặc hiệu ứng phụ thuộc ngữ cảnh.

### 3.5. Accumulated Local Effects (ALE)

ALE ước lượng tác động trung bình cục bộ của feature trong các vùng dữ liệu quan sát được. Thay vì thay feature trên toàn bộ phân phối các feature khác như PDP, ALE tính thay đổi dự đoán trong các khoảng nhỏ của feature rồi tích lũy.

ALE thường giảm vấn đề ngoại suy khi feature tương quan, nhưng kết quả vẫn phụ thuộc cách chia bins, sample size và support. ALE cũng không phải causal effect.

### 3.6. Global surrogate

Global surrogate fit một mô hình dễ hiểu $g$ để xấp xỉ dự đoán của mô hình gốc $f$ trên một tập dữ liệu:

$$
g^*
=
\arg\min_{g\in\mathcal G}
\mathbb E_{x\sim P_{\mathrm{explain}}}
[
L(f(x),g(x))
]
+
\Omega(g).
$$

Ví dụ fit decision tree nông để xấp xỉ neural network. Cần báo fidelity của surrogate trên dữ liệu đại diện:
- Accuracy/agreement cho classification.
- R², MAE hoặc residual distribution cho regression.
- Fidelity theo subgroup và vùng input.

Một cây nông chỉ đạt fidelity thấp không thể được dùng để khẳng định “mô hình gốc hoạt động theo các luật trong cây”. Nó chỉ là một bản tóm tắt yếu.

### 3.7. Aggregated SHAP

Có thể tổng hợp local SHAP values qua nhiều mẫu:

$$
I_j
=
\frac1N\sum_{i=1}^{N}|\phi_{ij}|.
$$

Giá trị trung bình tuyệt đối thường được dùng để xếp hạng global importance. Nhưng nó làm mất dấu và có thể che:
- Feature làm tăng output ở nhóm này nhưng giảm ở nhóm khác.
- Tương tác giữa features.
- Phân phối attribution có đuôi dài.
- Khác biệt giữa domain/subgroups.

Nên xem thêm beeswarm/distribution plots, attribution theo nhóm và ví dụ local đại diện.

## 4. Phân tích cơ chế bên trong (mechanistic interpretability)

### 4.1. Câu hỏi cơ chế

Mechanistic interpretability tìm cách hiểu cách tính toán bên trong mạng tạo ra hành vi. Thay vì chỉ hỏi feature nào có liên hệ với output, ta nghiên cứu:
- Neuron hoặc channel nào phản ứng với mẫu nào?
- Mạng mã hóa feature hay khái niệm gì trong activation space?
- Các layer, attention heads hoặc MLP blocks tương tác thế nào?
- Một nhóm activation có cần thiết hoặc đủ để tạo một hành vi không?
- Có thể thay thế activation của một input bằng activation từ input khác và làm output thay đổi dự đoán được không?

Đây là hướng nghiên cứu sâu về biểu diễn và luồng tính toán. Không phải mọi mô hình đều có một neuron tương ứng với một khái niệm đơn giản; feature có thể phân tán hoặc superposed trên nhiều neuron.

### 4.2. Activation visualization

Có thể ghi lại activation tại một layer khi đưa input qua mạng. Sau đó:
- Tìm input kích hoạt mạnh một channel/neuron.
- Xem các vùng ảnh, token hoặc đoạn thời gian liên quan.
- So sánh activation giữa các lớp hoặc nhóm dữ liệu.
- Dùng dimensionality reduction để quan sát embedding.

Activation visualization cho biết đơn vị phản ứng với input nào trong tập quan sát. Nó không chứng minh đơn vị đó cần thiết cho dự đoán hoặc có vai trò nhân quả.

### 4.3. Ablation và intervention

Ablation tắt hoặc thay thế một thành phần rồi đo thay đổi output/metric:
- Zero một neuron/channel.
- Tắt một attention head.
- Bỏ một feature dimension.
- Thay một block bằng identity hoặc activation trung tính.

Nếu hành vi giảm sau ablation, thành phần đó có thể cần thiết trong điều kiện can thiệp đó. Tuy nhiên:
- Ablation có thể tạo activation ngoài phân phối mà mạng chưa từng thấy.
- Nhiều đơn vị có thể bù trừ cho nhau.
- Thành phần quan trọng không nhất thiết là thành phần duy nhất.
- Kết quả phụ thuộc vị trí, cách ablate và metric.

Cần so sánh với control interventions và nhiều inputs.

### 4.4. Activation patching

Activation patching thay activation của một input bằng activation tương ứng từ một input khác tại một vị trí trong mạng, rồi quan sát output thay đổi ra sao.

Ví dụ:
1. Chọn một input “clean” tạo hành vi đúng và một input “corrupted” tạo hành vi sai.
2. Chạy cả hai qua model, lưu activation tại một layer/head/token.
3. Chạy corrupted input nhưng thay activation ở vị trí chọn bằng activation từ clean input.
4. Đo xem output có được “khôi phục” theo hướng dự đoán không.
5. Lặp qua layers, heads, positions để định vị đường tính toán quan trọng.

Patching là một can thiệp trên computation graph của mô hình. Nó cung cấp bằng chứng mạnh hơn correlation của activation, nhưng vẫn phụ thuộc cách chọn clean/corrupted pairs và vị trí patch.

### 4.5. Circuit và feature-level analysis

Một circuit là nhóm thành phần phối hợp để thực hiện một phép tính có thể nhận diện. Phân tích circuit thường kết hợp:
- Activation inspection.
- Feature visualization.
- Ablation.
- Activation patching.
- Causal tracing.
- Kiểm tra tính tổng quát trên nhiều inputs.

Một circuit được đề xuất cần được kiểm tra bằng can thiệp: tắt nó có làm mất hành vi dự đoán không, khôi phục nó có phục hồi hành vi không, và kết quả có lặp lại trên các ví dụ khác không?

### 4.6. Attention weights có phải lời giải thích không?

Attention weights cho biết một query phân bổ trọng số lên các key/value trong một attention operation. Chúng hữu ích để quan sát luồng thông tin trong layer, nhưng không tự động là lời giải thích đầy đủ cho output:
- Residual connections và MLP layers cũng ảnh hưởng output.
- Nhiều heads/layers phối hợp.
- Attention distribution không nhất thiết phản ánh độ quan trọng nhân quả.
- Thay đổi attention có thể bị các đường tính toán khác bù trừ.

Có thể dùng attention như một góc nhìn nội bộ, nhưng cần kiểm tra bằng ablation/patching hoặc phương pháp attribution khác trước khi kết luận về cơ chế.

### 4.7. Mechanistic analysis và feature attribution khác nhau thế nào?

Feature attribution thường phân bổ output cho input features theo một quy tắc. Mechanistic analysis tìm cách xác định phép tính bên trong tạo ra output đó.

Ví dụ:
- Integrated Gradients cho biết pixel/token nào có gradient attribution lớn đối với một output.
- Activation patching kiểm tra layer/head nào mang thông tin cần thiết để khôi phục một hành vi.
- SHAP xếp hạng feature theo đóng góp so với background.
- Circuit analysis đề xuất một đường tính toán nội bộ và kiểm tra nó bằng can thiệp.

Các phương pháp có thể bổ sung nhau nhưng không thay thế nhau.

## 5. Bản đồ lựa chọn phương pháp

| Phương pháp | Phạm vi điển hình | Model access | Đối tượng giải thích | Câu hỏi phù hợp |
| --- | --- | --- | --- | --- |
| LIME | Local | Model-agnostic | Surrogate quanh một mẫu | Vì sao dự đoán này có dạng như vậy? |
| SHAP | Local, có thể aggregate global | Tùy explainer | Feature contributions | Feature nào đóng góp so với baseline? |
| Counterfactual | Local | Model-agnostic hoặc specific | Thay đổi input để đổi output | Cần thay gì để đạt kết quả khác? |
| Permutation importance | Global | Model-agnostic | Metric drop khi xáo feature | Mô hình phụ thuộc feature nào trên tập này? |
| PDP/ICE/ALE | Global/conditional | Model-agnostic | Response khi thay feature | Quan hệ feature-output có dạng nào? |
| Saliency/Integrated Gradients | Local | Model-specific, gradient | Input gradients/attributions | Pixel/token nào ảnh hưởng output? |
| Grad-CAM | Local | Model-specific | Feature maps/gradients | Vùng ảnh nào liên quan output? |
| Activation/feature visualization | Local hoặc tập mẫu | Model-specific | Internal activations | Đơn vị này phản ứng với gì? |
| Ablation/activation patching | Mechanistic/local intervention | Model-specific | Thành phần nội bộ và output change | Thành phần nào cần cho hành vi? |
| Global surrogate | Global | Model-agnostic | Mô hình dễ hiểu xấp xỉ model gốc | Có thể tóm tắt hành vi bằng luật nào? |

Phạm vi chỉ là điển hình. Ví dụ SHAP có thể tính cho một mẫu hoặc aggregate trên nhiều mẫu; Grad-CAM có thể tổng hợp heatmaps theo dataset nhưng thường dùng để giải thích một prediction.

## 6. Ví dụ thực hành: giải thích mô hình tabular

Ví dụ dùng mô hình cây cho bài toán regression. Mục tiêu:
- Permutation importance để phân tích toàn cục.
- PDP để xem xu hướng trung bình.
- SHAP waterfall để giải thích một dự đoán.
- So sánh kết quả với domain knowledge và kiểm tra feature correlation.

### 6.1. Huấn luyện mô hình và tạo tập đánh giá

```python
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import (
    permutation_importance,
    PartialDependenceDisplay,
)
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error


# X là DataFrame features; y là target đã được kiểm tra.
X_train, X_remaining, y_train, y_remaining = train_test_split(
    X,
    y,
    test_size=0.4,
    random_state=42,
)
X_validation, X_test, y_validation, y_test = train_test_split(
    X_remaining,
    y_remaining,
    test_size=0.5,
    random_state=42,
)

model = RandomForestRegressor(
    n_estimators=300,
    min_samples_leaf=3,
    random_state=42,
    n_jobs=-1,
)
model.fit(X_train, y_train)

test_predictions = model.predict(X_test)
print("Test MAE:", mean_absolute_error(y_test, test_predictions))
```

Trong bài toán có nhiều mẫu từ cùng người, thiết bị hoặc phiên, cần split theo group thay vì random split từng hàng. Với dữ liệu chuỗi thời gian, dùng temporal split. Tập test chỉ dùng cho đánh giá cuối; việc lựa chọn mô hình, feature hoặc hyperparameters nên dựa trên validation.

### 6.2. Global: permutation importance

```python
importance = permutation_importance(
    model,
    X_validation,
    y_validation,
    scoring="neg_mean_absolute_error",
    n_repeats=30,
    random_state=42,
    n_jobs=-1,
)

importance_table = pd.DataFrame({
    "feature": X_test.columns,
    "importance_mean": importance.importances_mean,
    "importance_std": importance.importances_std,
}).sort_values("importance_mean", ascending=False)

print(importance_table)
```

Vì scoring là negative MAE (càng cao càng tốt), importance dương nghĩa metric suy giảm khi feature bị hoán vị. Importance âm có thể xuất hiện do noise, sampling variance hoặc feature gây hại trên tập đánh giá. Không nên diễn giải một lần hoán vị là kết luận chắc chắn; xem cả std, lặp lại và nhóm feature tương quan.

### 6.3. Global: PDP

```python
import matplotlib.pyplot as plt
from sklearn.inspection import PartialDependenceDisplay

features_to_plot = [
    X_train.columns[0],
    X_train.columns[1],
]

PartialDependenceDisplay.from_estimator(
    model,
    X_validation,
    features=features_to_plot,
    kind="average",
    grid_resolution=30,
)
plt.tight_layout()
plt.show()
```

PDP ở đây mô tả trung bình trên phân phối $X_{\mathrm{train}}$. Nếu feature tương quan, các điểm trên đường PDP có thể tương ứng với tổ hợp input ít hoặc không xuất hiện. Nên kiểm tra support và xem ICE/ALE khi có tương quan mạnh hoặc hiệu ứng không đồng nhất.

### 6.4. Local: SHAP

```python
import shap

background = X_train.sample(
    n=min(100, len(X_train)),
    random_state=42,
)
evaluation_row = X_validation.iloc[[0]]

explainer = shap.Explainer(
    model.predict,
    background,
)
local_explanation = explainer(evaluation_row)

shap.plots.waterfall(local_explanation[0])
```

Waterfall plot phân rã dự đoán cho một hàng so với baseline do explainer xác định. Trước khi giải thích:
- Kiểm tra model output đang là target raw hay transformed.
- Ghi rõ background rows.
- Kiểm tra feature units và preprocessing.
- Nếu có correlated features, thử các cách masker/feature grouping khác nhau.
- So sánh vài mẫu đúng, sai và nhóm quan trọng thay vì chỉ chọn một ví dụ đẹp.

### 6.5. Aggregate SHAP thành góc nhìn toàn cục

```python
global_explanation = explainer(X_validation)

mean_abs_shap = np.abs(
    global_explanation.values
).mean(axis=0)

global_shap_table = pd.DataFrame({
    "feature": X_validation.columns,
    "mean_abs_shap": mean_abs_shap,
}).sort_values("mean_abs_shap", ascending=False)

print(global_shap_table)
```

Mean absolute SHAP xếp hạng độ lớn attribution trung bình. Nó không cho biết chiều tác động và có thể che việc feature tác động khác nhau giữa các subgroup. Nên kết hợp beeswarm, dependence plots và phân tích theo nhóm.

## 7. Giải thích mô hình neural network theo input modality

### 7.1. Ảnh: saliency và Integrated Gradients

Với classifier $f$, saliency cơ bản lấy gradient của class score theo input:

$$
S(x)=\left|\frac{\partial f_c(x)}{\partial x}\right|.
$$

Pixel có gradient magnitude lớn được xem là nhạy với thay đổi nhỏ quanh input hiện tại. Gradient có thể noisy, bão hòa hoặc bị ảnh hưởng bởi preprocessing.

Integrated Gradients (IG) tích phân gradient dọc đường từ baseline $x'$ tới input $x$:

$$
IG_i(x)
=
(x_i-x_i')
\int_0^1
\frac{\partial f(x'+\alpha(x-x'))}{\partial x_i}
\,d\alpha.
$$

IG có tính chất completeness trong điều kiện toán học phù hợp:

$$
\sum_i IG_i(x)\approx f(x)-f(x').
$$

Trong thực tế, tích phân được xấp xỉ bằng tổng hữu hạn bước; sai số phụ thuộc số bước và đường baseline. Baseline cần có ý nghĩa với modality: ảnh đen không phải lúc nào cũng là baseline tự nhiên, và zero tensor sau normalization có thể tương ứng mean image chứ không phải ảnh đen.

### 7.2. PyTorch: Integrated Gradients đơn giản

```python
import torch


def integrated_gradients(
    model,
    inputs,
    target_class,
    baseline=None,
    steps=64,
):
    if inputs.size(0) != 1:
        raise ValueError("Ví dụ này giải thích một input mỗi lần")
    if steps < 1:
        raise ValueError("steps phải lớn hơn 0")

    model.eval()
    if baseline is None:
        baseline = torch.zeros_like(inputs)
    else:
        baseline = baseline.to(
            device=inputs.device,
            dtype=inputs.dtype,
        )
    if baseline.shape != inputs.shape:
        raise ValueError("baseline phải cùng shape với inputs")

    alphas = torch.linspace(
        0.0,
        1.0,
        steps + 1,
        device=inputs.device,
        dtype=inputs.dtype,
    )

    gradients = []
    for alpha in alphas:
        interpolated = (
            baseline + alpha * (inputs - baseline)
        ).detach().requires_grad_(True)

        logits = model(interpolated)
        score = logits[:, target_class].sum()
        gradient = torch.autograd.grad(
            score,
            interpolated,
            retain_graph=False,
            create_graph=False,
        )[0]
        gradients.append(gradient)

    gradients = torch.stack(gradients, dim=0)

    # Trapezoidal approximation of the path integral.
    average_gradient = (
        gradients[:-1] + gradients[1:]
    ).mean(dim=0) / 2.0

    attributions = (inputs - baseline) * average_gradient
    return attributions
```

Kết quả có cùng shape với input. Với ảnh RGB, có thể tổng hợp theo channel để tạo heatmap, nhưng phép tổng hợp (sum, absolute sum hoặc max) làm thay đổi cách đọc dấu và độ lớn. Không nên chỉ hiển thị heatmap; cần kiểm tra completeness approximation và thử baseline khác có ý nghĩa.

### 7.3. Grad-CAM

Grad-CAM dùng gradient của class score đối với feature maps ở một convolutional layer để tạo heatmap vùng không gian có liên quan đến dự đoán.

Quy trình:
1. Chọn convolutional layer phù hợp.
2. Lưu feature maps $A^k$.
3. Tính gradient của class score theo $A^k$.
4. Lấy trung bình gradient theo spatial dimensions để tạo trọng số channel.
5. Kết hợp weighted feature maps và áp dụng ReLU.
6. Upsample heatmap về kích thước ảnh.

Grad-CAM thường dễ đọc hơn pixel saliency cho CNN, nhưng heatmap thô có độ phân giải thấp và phụ thuộc layer. Nó cho biết vùng feature map liên quan với class score, không chứng minh mô hình chỉ dùng vùng đó.

### 7.4. Văn bản: token attribution

Với Transformer, có thể:
- Tính gradient theo token embeddings.
- Dùng Integrated Gradients theo embedding input.
- Thay hoặc mask token để đo output changes.
- Dùng SHAP/LIME với đơn vị từ, subword hoặc span.

Cần xác định rõ đơn vị giải thích. Một từ có thể bị tokenizer tách thành nhiều subwords; attribution ở subword level không nhất thiết cộng đơn giản thành ý nghĩa từ. Masking token cũng có thể tạo câu không tự nhiên, nên cần baseline/masking strategy phù hợp.

### 7.5. Âm thanh: thời gian và tần số

Với waveform hoặc spectrogram:
- Saliency/IG có thể trả attribution theo sample, frame hoặc time-frequency bin.
- Occlusion có thể che một đoạn thời gian hoặc dải tần rồi đo output change.
- Attribution có thể được tổng hợp thành vùng thời gian để người dùng nghe lại.

Baseline im lặng có thể không phù hợp nếu mô hình được huấn luyện với normalization hoặc noise floor khác. Cần kiểm tra xem perturbation có tạo audio ngoài phân phối không.

### 7.6. Chuỗi thời gian

Có thể giải thích:
- Feature/channel nào ảnh hưởng dự báo.
- Time steps hoặc windows nào quan trọng.
- Lag nào có đóng góp lớn.
- Mô hình phản ứng thế nào khi thay một biến trong khoảng hợp lệ.

Không được xáo trộn thời gian tùy tiện nếu thứ tự mang ý nghĩa. Temporal occlusion nên giữ các cửa sổ hợp lý và tôn trọng availability cutoff để tránh tạo tín hiệu tương lai.

### 7.7. Đồ thị

Graph explanations có thể tìm:
- Node/edge/feature quan trọng cho dự đoán node hoặc graph.
- Subgraph nhỏ giữ được output gần mô hình gốc.
- Cạnh hoặc node khi bỏ đi làm dự đoán thay đổi.
- Motif hoặc neighborhood liên quan đến class.

Một subgraph explanation cần được kiểm tra về connectivity, graph validity và phân phối cấu trúc. Bỏ cạnh có thể tạo graph không hợp lệ hoặc thay đổi message passing theo cách không xuất hiện trong dữ liệu thật.

## 8. Đánh giá chất lượng lời giải thích

Một lời giải thích nhìn hợp lý chưa chắc phản ánh đúng hành vi mô hình. Cần đánh giá nhiều thuộc tính.

### 8.1. Faithfulness

Faithfulness đo mức độ lời giải thích phản ánh hành vi thực của model. Một cách kiểm tra:
- Xóa/che feature được attribution cao rồi đo output change.
- So sánh với việc xóa feature attribution thấp.
- Thay đổi feature theo perturbation hợp lệ.
- Đo fidelity của local/global surrogate trên vùng quan tâm.

Nếu xóa feature được cho là quan trọng mà output không thay đổi, attribution có thể không faithful hoặc có feature thay thế/correlated.

Deletion/insertion tests cần thiết kế cẩn thận: cách thay feature có thể tạo out-of-distribution inputs và làm kết quả khó diễn giải.

### 8.2. Stability

Một lời giải thích ổn định nên không thay đổi quá mạnh khi:
- Input thay đổi rất nhỏ nhưng không đổi ý nghĩa.
- Thay seed hoặc sample background hợp lý.
- Thay một số hyperparameters không ảnh hưởng nhiều đến model performance.
- Chạy lại explainer với perturbations khác.

Stability không có nghĩa mọi input tương tự phải có attribution giống hệt; nếu model thực sự có decision boundary gần đó, lời giải thích có thể thay đổi.

### 8.3. Sensitivity

Lời giải thích cần phản ứng khi mô hình thực sự phụ thuộc vào feature. Nếu thay đổi feature có tác động rõ đến output nhưng attribution luôn bằng 0, phương pháp có thể bỏ sót tín hiệu.

Sensitivity cần kiểm tra bằng controlled tests hoặc synthetic models có ground-truth feature effects.

### 8.4. Completeness và fidelity

Completeness trong một số attribution methods yêu cầu tổng attribution khớp chênh lệch output so với baseline. Integrated Gradients và additive SHAP có các tính chất liên quan trong điều kiện xác định.

Completeness không đồng nghĩa explanation đúng về nhân quả hoặc dễ hiểu với con người. Một phương pháp có thể phân bổ đầy đủ output difference nhưng vẫn dựa trên baseline không phù hợp.

### 8.5. Plausibility không đồng nghĩa faithfulness

Con người có thể thấy heatmap hợp lý vì nó tô vùng vật thể, nhưng mô hình có thể đang dựa vào watermark hoặc background. Ngược lại, một attribution faithful có thể khó hiểu vì feature interactions phức tạp.

Nên phân biệt:
- **Plausibility:** người dùng thấy lời giải thích có vẻ hợp lý.
- **Faithfulness:** lời giải thích phản ánh hành vi mô hình.
- **Usefulness:** lời giải thích giúp người dùng đưa ra quyết định tốt hơn.

Ba thuộc tính cần được đánh giá riêng.

## 9. Các lỗi diễn giải thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Xem SHAP là causal effect | Attribution phụ thuộc baseline và feature semantics | Dùng causal design nếu cần kết luận nhân quả |
| Dùng một local explanation đại diện cả model | Một mẫu không bao phủ toàn phân phối | Tổng hợp nhiều mẫu và subgroup |
| Xếp hạng global importance rồi kết luận từng mẫu | Average có thể che tương tác và dị biệt | Kiểm tra local explanations và ICE |
| Xem attention weights là lời giải thích đầy đủ | Nhiều thành phần khác ảnh hưởng output | Kiểm tra bằng ablation/patching |
| Tin heatmap chỉ vì trông đẹp | Plausibility không bảo đảm faithfulness | Deletion/insertion và sanity checks |
| Bỏ qua correlated features | Attribution có thể chia/đổi vai trò giữa features | Grouped/conditional analysis |
| Perturb tùy tiện | Tạo input ngoài phân phối | Dùng perturbations có ý nghĩa domain |
| Bỏ baseline/background khỏi báo cáo | Attribution không thể tái lập/diễn giải | Ghi rõ baseline, masker và sample set |
| Chỉ báo một metric explanation | Một thuộc tính không đại diện chất lượng tổng thể | Đo faithfulness, stability, sensitivity |
| Coi activation lớn là nguyên nhân | Activation có thể chỉ tương quan với output | Intervention và causal ablation |
| Dùng surrogate fidelity thấp để mô tả model | Surrogate không xấp xỉ đủ tốt | Báo fidelity và giới hạn phạm vi |
| Không kiểm tra subgroup | Explanation có thể khác giữa domain | Báo theo group và slice |

## 10. Quy trình xây dựng một nghiên cứu interpretability

### Bước 1 — Xác định câu hỏi

Viết rõ câu hỏi:
- Giải thích một dự đoán?
- Tóm tắt hành vi trên toàn tập?
- Tìm shortcut?
- Kiểm tra một thành phần nội bộ có cần thiết không?
- Hỗ trợ người dùng thay đổi input?
- Kiểm tra rủi ro hoặc tuân thủ?

Câu hỏi quyết định phạm vi và phương pháp.

### Bước 2 — Chốt model và data version

Ghi:
- Model checkpoint/version.
- Preprocessing/tokenizer.
- Feature definitions.
- Background/reference data.
- Evaluation split.
- Output class/target đang giải thích.

Không thay đổi model sau khi tạo explanations mà không tạo lại kết quả.

### Bước 3 — Chọn đúng phạm vi

- Local: chọn mẫu đại diện, mẫu sai, mẫu khó và mẫu rủi ro.
- Global: chọn tập giải thích phản ánh target distribution và các subgroup.
- Mechanistic: chọn input pairs, layer, head, neuron hoặc feature hypothesis cần kiểm tra.

### Bước 4 — Chọn phương pháp và baseline

Nêu rõ:
- Model-agnostic hay model-specific.
- Baseline/background.
- Perturbation/masking semantics.
- Feature grouping.
- Random seeds và số samples.
- Metric explanation.

### Bước 5 — Kiểm chứng lời giải thích

Dùng ít nhất một phép kiểm tra độc lập:
- Perturbation faithfulness.
- Stability across seeds/backgrounds.
- Surrogate fidelity.
- Sanity check bằng randomization.
- Ablation/intervention cho cơ chế.
- Domain expert review cho tính plausibility/usefulness.

### Bước 6 — Báo cáo giới hạn

Ghi rõ:
- Kết quả chỉ áp dụng cho model/version và population nào.
- Feature nào tương quan.
- Vùng dữ liệu không có support.
- Lời giải thích có thể không phản ánh causal effects.
- Phương pháp không giải thích được phần nào của model.

## 11. Ví dụ diễn giải qua các modality

| Modality | Local explanation | Global explanation | Mechanistic analysis |
| --- | --- | --- | --- |
| Ảnh | IG/Grad-CAM cho một dự đoán | Aggregate saliency, subgroup feature effects | Channel/feature circuits, activation patching |
| Âm thanh | Attribution theo time-frequency của một clip | Importance theo acoustic features hoặc event groups | Activation patterns trong audio encoder |
| Văn bản | Token/span attribution cho một câu | Feature/phrase patterns qua corpus | Attention/MLP feature circuits, causal patching |
| Chuỗi thời gian | Attribution theo channel và time window | PDP/ALE theo sensor variables, lag importance | Internal state/temporal feature analysis |
| Đồ thị | Node/edge/subgraph attribution | Pattern quan trọng trên nhiều graphs | Message-passing path, node/edge intervention |

Các phương pháp cần tôn trọng cấu trúc modality. Ví dụ, hoán vị một frame riêng lẻ có thể phá vỡ tính liên tục video; xóa một node có thể làm thay đổi topology graph; che token có thể tạo câu sai ngữ pháp.

## 12. Checklist trước khi công bố lời giải thích

### Câu hỏi và phạm vi
- [ ] Nêu rõ local, global hay mechanistic.
- [ ] Xác định đối tượng giải thích: input feature, output, layer hay circuit.
- [ ] Chốt model checkpoint và dataset version.
- [ ] Chọn mẫu/nhóm đại diện, bao gồm cả trường hợp sai.

### Phương pháp
- [ ] Ghi rõ model-agnostic/model-specific.
- [ ] Ghi baseline/background và perturbation strategy.
- [ ] Ghi feature grouping, tokenizer hoặc layer được chọn.
- [ ] Ghi seed, số samples và hyperparameters.
- [ ] Kiểm tra input perturbations có hợp lệ không.

### Kiểm chứng
- [ ] Đánh giá faithfulness/fidelity.
- [ ] Đánh giá stability và sensitivity.
- [ ] Kiểm tra correlated features và subgroup effects.
- [ ] Dùng intervention nếu đưa ra tuyên bố về cơ chế.
- [ ] Phân biệt plausibility với faithfulness.
- [ ] Không suy diễn causal effects từ attribution đơn thuần.

### Báo cáo
- [ ] Giải thích baseline và output scale.
- [ ] Báo uncertainty/variance của lời giải thích nếu có.
- [ ] Nêu giới hạn và population áp dụng.
- [ ] Lưu model/data/explainer versions.
- [ ] Không dùng một biểu đồ làm bằng chứng duy nhất.

## 13. Bài tập tự kiểm tra

### Bài 1 — Chọn cấp độ giải thích

Một nhóm hỏi ba câu:
1. Vì sao hồ sơ A bị từ chối?
2. Trên toàn bộ tập validation, feature nào ảnh hưởng mạnh nhất?
3. Attention head nào mang thông tin cần thiết cho hành vi copy một token?

Phân loại từng câu vào local, global hoặc mechanistic và giải thích.

### Bài 2 — LIME và SHAP

Nêu điểm giống và khác giữa LIME và SHAP. Vì sao cả hai có thể cho kết quả khác khi thay background hoặc perturbation strategy?

### Bài 3 — Correlated features

Hai feature “tuổi thiết bị” và “số giờ vận hành” tương quan rất mạnh. Permutation importance từng feature đều thấp, nhưng hoán vị cả nhóm làm metric giảm mạnh. Giải thích hiện tượng.

### Bài 4 — PDP và ICE

PDP cho thấy tác động trung bình của nhiệt độ lên dự báo gần như phẳng, nhưng ICE curves có độ dốc dương ở một nhóm thiết bị và âm ở nhóm khác. Vì sao PDP che khuất điều này? Nên kiểm tra thêm gì?

### Bài 5 — Integrated Gradients

Một ảnh được giải thích bằng IG với baseline zero tensor. Vì sao baseline có thể ảnh hưởng attribution? Nêu hai cách chọn baseline hoặc kiểm tra độ ổn định.

### Bài 6 — Mechanistic interpretability

Activation của một neuron tăng mạnh với ảnh có bánh xe. Vì sao chưa thể kết luận neuron đó là “wheel detector” cần thiết cho dự đoán? Đề xuất một can thiệp.

### Bài 7 — Attention weights

Một bài báo dùng attention heatmap làm bằng chứng mô hình dựa vào một cụm từ. Nêu hai giới hạn và hai kiểm tra bổ sung.

### Bài 8 — Faithfulness và plausibility

Một Grad-CAM tô đúng vùng vật thể theo đánh giá của con người, nhưng randomizing model weights không làm heatmap thay đổi nhiều. Điều này gợi ý gì? Cần kiểm tra thế nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Câu 1 là local explanation cho một prediction. Câu 2 là global explanation trên validation distribution. Câu 3 là mechanistic analysis vì cần kiểm tra một thành phần nội bộ và vai trò của nó trong computation.

**Bài 2:** Cả hai tạo local feature attribution/surrogate explanations. LIME fit surrogate cục bộ dựa trên perturbations và locality weights; SHAP dùng Shapley-value allocation theo background/missing-feature semantics. Thay background/perturbations thay đổi phân phối tham chiếu và các giá trị output được so sánh.

**Bài 3:** Hai feature thay thế thông tin cho nhau. Hoán vị riêng một cột vẫn còn cột kia giữ tín hiệu, nên metric giảm ít; hoán vị cả nhóm loại bỏ thông tin chung. Cần grouped/conditional importance và kiểm tra support.

**Bài 4:** PDP lấy trung bình ICE curves nên hiệu ứng trái dấu có thể triệt tiêu. Kiểm tra ICE theo subgroup, feature interactions, ALE và phân phối dữ liệu của từng nhóm.

**Bài 5:** Zero có thể không phải input tham chiếu hợp lý; nó cũng có thể nằm ngoài phân phối hoặc tương ứng mean image sau normalization. Thử baseline blur/mean hoặc nhiều baseline hợp lệ; so sánh completeness và stability.

**Bài 6:** Activation tương quan với wheel examples không chứng minh neuron cần thiết hoặc đủ. Ablate neuron/channel rồi đo output; patch activation giữa clean/corrupted examples và lặp trên nhiều mẫu, kèm control.

**Bài 7:** Attention không bao gồm toàn bộ residual/MLP computation và trọng số attention không tự chứng minh causal importance. Có thể dùng token ablation/patching, gradient attribution và controlled counterfactuals để kiểm tra.

**Bài 8:** Heatmap có thể phản ánh prior của visualization hoặc không nhạy với model parameters, nên plausibility không đồng nghĩa faithfulness. Thực hiện parameter/data randomization sanity checks, deletion/insertion tests và so sánh với baseline explanations.

</details>

## 14. Tài liệu tham khảo

- [“Why Should I Trust You?” Explaining the Predictions of Any Classifier (LIME)](https://arxiv.org/abs/1602.04938): local surrogate explanations cho mô hình bất kỳ.
- [A Unified Approach to Interpreting Model Predictions (SHAP)](https://arxiv.org/abs/1705.07874): Shapley-based feature attribution.
- [Visualizing and Understanding Convolutional Networks](https://arxiv.org/abs/1311.2901): feature visualization trong CNN.
- [Grad-CAM: Visual Explanations from Deep Networks via Gradient-based Localization](https://arxiv.org/abs/1610.02391): localization heatmaps cho CNN.
- [Axiomatic Attribution for Deep Networks](https://arxiv.org/abs/1703.01365): Integrated Gradients và các thuộc tính attribution.
- [Towards A Rigorous Science of Interpretable Machine Learning](https://arxiv.org/abs/1702.08608): khung đánh giá interpretability.
- [Sanity Checks for Saliency Maps](https://arxiv.org/abs/1810.03292): kiểm tra độ phụ thuộc saliency vào model parameters và data.
- [A Mathematical Framework for Transformer Circuits](https://transformer-circuits.pub/2021/framework/index.html): phân tích cơ chế nội bộ Transformer.
- [The Building Blocks of Interpretability](https://distill.pub/2018/building-blocks/): trực quan hóa và phân tích neuron/feature.

## Tổng kết

Giải thích cục bộ trả lời vì sao một input cụ thể tạo ra dự đoán; giải thích toàn cục mô tả xu hướng hành vi trên một phân phối; mechanistic interpretability nghiên cứu các biểu diễn và phép tính bên trong mạng. Local attribution như LIME, SHAP hay Integrated Gradients không thay thế global analysis; permutation importance, PDP/ICE và global surrogate cũng không giải thích đầy đủ từng trường hợp. Activation visualization và attention maps là công cụ quan sát, còn ablation/activation patching cung cấp bằng chứng can thiệp sâu hơn về cơ chế.

Không có một phương pháp giải thích phù hợp mọi câu hỏi. Hãy bắt đầu từ câu hỏi cần trả lời, chọn đúng phạm vi, ghi rõ baseline/background và kiểm tra faithfulness, stability, sensitivity cùng giới hạn của perturbations. Một lời giải thích hữu ích phải giúp hiểu hành vi mô hình mà không biến attribution thành kết luận nhân quả hoặc biến hình ảnh trực quan thành bằng chứng cơ chế chưa được kiểm chứng.

