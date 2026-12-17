# Đánh giá đóng góp của từng phương thức bằng ablation

Trong module **AI_DEEP_LEARNING**, học đa phương thức (multimodal learning) kết hợp thông tin từ nhiều nguồn như ảnh, văn bản, âm thanh, video, cảm biến hoặc dữ liệu bảng. Một mô hình có thể dùng ảnh và văn bản để phân loại nội dung, kết hợp audio/video để nhận diện hành động, hoặc dùng ảnh y tế cùng metadata để dự đoán. Khi mô hình đạt kết quả tốt, cần biết từng phương thức đóng góp bao nhiêu, phương thức nào cung cấp thông tin bổ sung, phương thức nào dư thừa hoặc thậm chí làm giảm hiệu năng.

**Ablation study** trả lời câu hỏi bằng cách loại bỏ, che, thay thế hoặc làm nhiễu một thành phần rồi đo thay đổi hiệu năng theo một protocol cố định. Với multimodal models, cần phân biệt ít nhất hai thí nghiệm: *test-time ablation* giữ nguyên mô hình đã huấn luyện rồi bỏ một phương thức khi đánh giá; và *retrained ablation* huấn luyện lại mô hình mà không sử dụng phương thức đó. Thí nghiệm thứ nhất đo mức độ mô hình hiện tại phụ thuộc vào phương thức; thí nghiệm thứ hai đo giá trị mà phương thức có thể mang lại khi mô hình được tối ưu lại trong điều kiện thiếu phương thức đó.

Bài học thuộc chương **Học đa phương thức** trình bày cách xây dựng baseline full-modality, unimodal và modality-subset; định nghĩa contribution score, synergy, redundancy và Shapley value; thiết kế permutation/corruption controls; xử lý missing modalities; và kiểm soát các yếu tố gây nhiễu như data alignment, parameter count, training budget và test-set leakage. Các ví dụ PyTorch minh họa modality masks, modality dropout, inference-time ablation và cách tổng hợp kết quả. Phần đánh giá nhấn mạnh confidence intervals, subgroup analysis, robustness và chi phí triển khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục tiêu của ablation trong multimodal learning.
2. Phân biệt test-time ablation, retrained ablation và modality dropout.
3. Xây dựng baseline dùng đầy đủ các phương thức.
4. Thiết kế unimodal và subset baselines.
5. Tính marginal contribution của từng modality.
6. Phân biệt unique information, redundancy và synergy.
7. Giải thích giới hạn của leave-one-modality-out ablation.
8. Tính interaction score cho một cặp modalities.
9. Mô tả Shapley value và khi nào cần xấp xỉ.
10. Dùng modality permutation và corruption làm control experiments.
11. Xử lý missing modalities bằng masks hoặc learned missing tokens.
12. Xây dựng PyTorch model có shared fusion và modality-specific encoders.
13. Đánh giá ablation trên cùng test examples và cùng metric.
14. Ước lượng uncertainty bằng paired bootstrap hoặc repeated seeds.
15. Phân tích đóng góp theo subgroup, domain và điều kiện chất lượng.
16. Kiểm soát leakage, alignment errors và chênh lệch training budget.
17. Đánh giá trade-off giữa performance, latency, memory và availability.
18. Thiết kế benchmark có thể tái lập cho từng modality.

## 2. Bài toán multimodal và các phương thức

Giả sử một mẫu có M modalities:

\[
x_i=(x_i^{(1)},x_i^{(2)},\ldots,x_i^{(M)}),
\]

và nhãn tác vụ là y_i. Mỗi modality có thể có encoder riêng:

\[
h_i^{(m)}=f_m(x_i^{(m)}),
\]

sau đó fusion module kết hợp các representations:

\[
h_i^{fusion}=F(h_i^{(1)},\ldots,h_i^{(M)}),
\qquad
\hat y_i=g(h_i^{fusion}).
\]

Ví dụ:
- Image + text: ảnh sản phẩm và mô tả.
- Audio + video: âm thanh và khung hình của cùng một đoạn clip.
- Sensor + metadata: chuỗi cảm biến và thông tin thiết bị.
- Medical image + tabular: ảnh chụp và thông tin lâm sàng.
- Text + graph: câu truy vấn và cấu trúc quan hệ.

### 2.1. Modality có thể khác nhau về cấu trúc

Image encoder có thể là CNN hoặc ViT; text encoder có thể là Transformer; audio encoder có thể xử lý waveform hoặc spectrogram; sensor encoder có thể dùng temporal convolution; graph encoder có thể là GNN.

Do đó, ablation không chỉ là xóa một tensor. Nó có thể làm thay đổi số lượng tokens, chiều embedding, attention context và đường đi qua fusion module.

### 2.2. Alignment giữa modalities

Các modalities cần tương ứng cùng sample hoặc cùng event theo định nghĩa dữ liệu. Ví dụ audio và video phải đồng bộ thời gian; ảnh và text phải thuộc cùng đối tượng; sensor và metadata phải cùng thiết bị/session.

Nếu alignment sai, model có thể học tương quan giả. Khi đó kết quả ablation phản ánh lỗi ghép dữ liệu thay vì đóng góp thật của modality.

## 3. Câu hỏi mà modality ablation trả lời

Ablation có thể được thiết kế để trả lời các câu hỏi khác nhau:

- Mô hình hiện tại dựa vào modality nào nhiều nhất?
- Bỏ modality m có làm metric giảm trên cùng tập test không?
- Nếu huấn luyện lại mà không có modality m, hiệu năng cuối cùng thay đổi thế nào?
- Modality m có thông tin độc lập hay chủ yếu lặp lại thông tin của modality khác?
- Hai modalities có bổ trợ nhau vượt quá tổng đóng góp riêng lẻ không?
- Mô hình có chịu được modality bị thiếu hoặc suy giảm chất lượng không?
- Có thể bỏ một modality để giảm chi phí inference mà vẫn giữ chất lượng chấp nhận được không?

Một con số ablation không trả lời tất cả câu hỏi này. Cần ghi rõ intervention, training protocol, test population và metric.

## 4. Ba loại thí nghiệm cần phân biệt

### 4.1. Test-time ablation

Huấn luyện mô hình với đầy đủ modalities. Khi đánh giá, giữ nguyên weights nhưng che hoặc bỏ một modality.

Mục tiêu là đo mức phụ thuộc của mô hình hiện tại vào modality đó. Đây là phép thử nhanh, nhưng input thiếu modality có thể nằm ngoài phân phối huấn luyện nếu model chưa từng gặp missing inputs.

### 4.2. Retrained ablation

Huấn luyện một mô hình mới chỉ dùng subset modalities. Ví dụ:
- Full: image + text + audio.
- Without image: text + audio.
- Image-only: chỉ image.
- Text-only: chỉ text.

Mục tiêu là đo hiệu năng có thể đạt được khi hệ thống được thiết kế và tối ưu cho subset đó. Kết quả phụ thuộc training budget, model capacity, initialization và hyperparameter tuning.

### 4.3. Modality dropout trong training

Trong quá trình huấn luyện, ngẫu nhiên tắt một hoặc nhiều modalities. Model học cách hoạt động khi một phần đầu vào vắng mặt.

Modality dropout là kỹ thuật tăng robustness, không tự nó là một ablation result. Có thể dùng nó để chuẩn bị model cho test-time missing modalities, sau đó đánh giá bằng các missing patterns định trước.

### 4.4. Bảng phân biệt

| Protocol | Weights | Modality bị bỏ khi nào? | Câu hỏi chính |
|---|---|---|---|
| Test-time ablation | Giữ nguyên full model | Chỉ lúc evaluation | Model hiện tại phụ thuộc modality ra sao? |
| Retrained ablation | Huấn luyện lại | Cả training và evaluation | Model tối ưu cho subset đạt được gì? |
| Modality dropout | Huấn luyện với random missing patterns | Training và evaluation | Model có robust với missing modality không? |

Không gộp ba kết quả thành một bảng mà không ghi rõ protocol.

## 5. Xây dựng baseline full-modality

Baseline full-modality dùng tất cả modalities dự kiến có trong ứng dụng. Đây là mốc để tính mức thay đổi khi can thiệp.

### 5.1. Định nghĩa đầy đủ

Ghi rõ:
- Danh sách modalities.
- Encoder và pretrained checkpoints.
- Fusion architecture.
- Task head và loss.
- Preprocessing riêng từng modality.
- Quy tắc alignment.
- Training data và split.
- Hyperparameters và training budget.
- Missingness policy khi train/inference.

### 5.2. Chọn checkpoint

Checkpoint full model phải được chọn bằng validation theo metric đã xác định trước. Không chọn checkpoint sau khi xem kết quả ablation trên test.

### 5.3. Baseline phải có thể tái lập

Lưu model config, data manifest, preprocessing config, seed, optimizer/scheduler và checkpoint hash hoặc version. Nếu baseline thay đổi giữa các lần chạy, delta ablation không còn cùng một tham chiếu.

## 6. Unimodal và subset baselines

Ngoài full model, nên huấn luyện các baselines chỉ dùng một modality và các tổ hợp nhỏ.

Với ba modalities A, B, C, một bảng subset đầy đủ gồm:

| Subset | Ý nghĩa |
|---|---|
| A | A-only |
| B | B-only |
| C | C-only |
| A+B | Hai modalities |
| A+C | Hai modalities |
| B+C | Hai modalities |
| A+B+C | Full model |

Baseline unimodal giúp biết mỗi modality có thể tự giải quyết tác vụ tới đâu. Subset baselines cho biết hiệu quả khi kết hợp từng cặp.

### 6.1. Vì sao full và unimodal là chưa đủ?

Nếu A-only và B-only đều tốt, không thể kết luận A và B dư thừa khi kết hợp. Có thể chúng bổ sung cho các subgroup khác nhau hoặc tạo synergy trên một số mẫu.

Ngược lại, một modality-only baseline yếu vẫn có thể bổ sung thông tin quan trọng cho full model.

### 6.2. Tổ hợp tăng theo cấp số mũ

Với M modalities, số subset khác rỗng là:

\[
2^M-1.
\]

Khi M lớn, đánh giá mọi tổ hợp tốn kém. Có thể bắt đầu với full, từng modality bị bỏ, unimodal và các cặp có ý nghĩa; sau đó chọn thêm subset dựa trên giả thuyết.

## 7. Leave-one-modality-out ablation

Với tập modalities S, ký hiệu metric của model dùng S là Q(S). Leave-one-modality-out (LOMO) so sánh full model với model bị bỏ một modality tại evaluation hoặc model được retrain không dùng modality đó.

Với metric càng cao càng tốt, contribution score theo test-time ablation:

\[
\Delta_m^{test}
=
Q(M)-Q(M\setminus\{m\}).
\]

Nếu delta dương, việc bỏ modality m làm giảm metric của full model. Delta lớn cho thấy model hiện tại nhạy với modality đó trong protocol đang xét.

### 7.1. Metric càng thấp càng tốt

Với loss/error L:

\[
\Delta_m^{test}
=
L(M\setminus\{m\})-L(M).
\]

Quy ước này giữ dấu dương khi modality m giúp giảm error. Luôn ghi rõ hướng metric để tránh diễn giải ngược.

### 7.2. Test-time contribution khác retrained contribution

Có thể định nghĩa tương tự:

\[
\Delta_m^{retrain}
=
Q(M)-Q_{\text{retrained}}(M\setminus\{m\}).
\]

Đây là chênh lệch giữa hai mô hình đã được tối ưu theo các đầu vào khác nhau. Nó đo giá trị của modality trong điều kiện huấn luyện lại, không đo trực tiếp mức phụ thuộc của full model.

### 7.3. Diễn giải cẩn thận

Delta không phải thuộc tính cố định của modality. Nó phụ thuộc dataset, split, task, metric, model architecture, training budget, modality quality, modalities còn lại và missingness. Không nên kết luận một modality vô dụng chỉ từ một ablation trên một benchmark.

## 8. Modality redundancy và unique information

Hai modalities có thể chứa thông tin trùng lặp. Ví dụ text caption và ảnh có thể cùng mô tả đối tượng; hai cảm biến có thể đo các tín hiệu tương quan.

### 8.1. Redundancy

Nếu A-only và B-only đều đạt hiệu năng cao, còn A+B chỉ cải thiện ít, hai modalities có thể chia sẻ nhiều thông tin liên quan tới task. Tuy nhiên, kết luận này còn phụ thuộc capacity, fusion và noise.

### 8.2. Unique contribution

Nếu full model tốt hơn đáng kể so với model bỏ A, A có thể chứa thông tin hữu ích mà các modalities còn lại chưa thay thế được.

### 8.3. Redundancy có thể hữu ích

Thông tin trùng lặp không nhất thiết vô ích. Hai modalities có thể cung cấp xác nhận chéo khi một modality nhiễu hoặc bị thiếu. Redundancy có thể tăng robustness dù không tăng nhiều metric trên dữ liệu sạch.

### 8.4. Complementarity

Một modality có thể cung cấp ngữ cảnh giúp diễn giải modality khác. Ví dụ audio giúp phân biệt các khung hình video giống nhau; text disambiguates ảnh có nội dung gần nhau. Khi đó giá trị của cặp có thể cao hơn tổng lợi ích riêng.

## 9. Interaction và synergy giữa hai modalities

Với hai modalities A và B, gọi Q(A), Q(B), Q(A,B) và Q(empty) là metric của các subset tương ứng. Với metric càng cao càng tốt, interaction score:

\[
I_{AB}
=
Q(A,B)-Q(A)-Q(B)+Q(\varnothing).
\]

- I_AB dương: kết hợp có synergy theo thước đo này.
- I_AB gần 0: hiệu ứng gần cộng tính.
- I_AB âm: có thể có redundancy, conflict hoặc tối ưu chưa phù hợp.

Q(empty) là baseline chỉ dùng bias/prior hoặc dự đoán theo class distribution, tùy bài toán. Cần định nghĩa rõ và dùng cùng protocol.

### 9.1. Interaction phụ thuộc metric

Synergy theo accuracy có thể khác synergy theo calibration hoặc latency. Một cặp modality có thể cải thiện accuracy nhưng làm tăng false positives hoặc giảm robustness.

### 9.2. Interaction không chứng minh cơ chế

I_AB dương cho thấy lợi ích kết hợp vượt mức cộng tính theo metric đã chọn. Nó không chứng minh model đã học một quan hệ ngữ nghĩa cụ thể. Cần thêm representation analysis hoặc controlled experiments.

### 9.3. Nhiều hơn hai modalities

Với ba hoặc nhiều modalities, có interaction bậc cao. Leave-one-out chỉ đo marginal loss của từng modality khi tất cả modalities khác đang hiện diện; nó không tách hết các tương tác.

## 10. Shapley value cho đóng góp modality

Shapley value phân bổ metric của một hệ thống cho từng modality bằng cách lấy trung bình marginal contribution của modality đó qua mọi thứ tự thêm modalities.

Với M modalities và subset S không chứa m:

\[
\phi_m
=
\sum_{S\subseteq M\setminus\{m\}}
\frac{|S|!(M-|S|-1)!}{M!}
\left[Q(S\cup\{m\})-Q(S)\right].
\]

Shapley value tính tới việc contribution của m có thể thay đổi tùy các modalities đã có.

### 10.1. Ưu điểm

- Tính đến các tổ hợp khác nhau.
- Phân bổ tổng marginal gains theo một quy tắc nhất quán.
- Làm rõ modality có giá trị chủ yếu khi kết hợp với modality nào.

### 10.2. Chi phí

Cần đánh giá nhiều subsets; số subset tăng theo 2^M. Với nhiều modalities, có thể lấy mẫu permutations hoặc subsets để xấp xỉ Shapley value.

### 10.3. Lựa chọn metric và baseline

Shapley value chỉ có ý nghĩa theo Q đã chọn, tập dữ liệu, protocol và baseline. Với error metric thấp là tốt, có thể đổi dấu metric thành -L hoặc định nghĩa marginal gain theo chiều giảm error.

### 10.4. Shapley không phải attribution theo từng sample

Shapley của modality thường được tính trên metric tổng hợp của dataset. Muốn attribution theo từng sample cần định nghĩa game/utility riêng và phải xử lý variance; không đồng nhất nó với Shapley dataset-level.

## 11. Test-time removal: cách che modality

Để bỏ một modality ở inference, cần xác định cách biểu diễn sự vắng mặt.

Các lựa chọn:
- Boolean presence mask.
- Learned missing token.
- Null embedding đã định nghĩa.
- Input baseline như mean/neutral value.
- Modality-specific mask trong attention.
- Bỏ hẳn nhánh encoder nếu kiến trúc hỗ trợ dynamic inputs.

### 11.1. Zeroing input

Đặt raw input bằng 0 có thể tạo input ngoài phân phối. Nếu dữ liệu đã chuẩn hóa zero tương ứng mean train, nó có thể là baseline hợp lý hơn raw zero, nhưng vẫn không tương đương modality thực sự bị thiếu.

### 11.2. Learned missing token

Model nhận presence mask và thay embedding modality vắng mặt bằng một learned token. Cách này cần được huấn luyện với modality dropout hoặc missing patterns tương ứng; nếu token chưa từng được dùng khi training, giá trị của nó không được học.

### 11.3. Attention mask

Trong cross-attention, cần mask đúng các tokens của modality bị thiếu. Chỉ đặt token embedding bằng 0 mà không điều chỉnh attention mask có thể khiến model vẫn attend tới vị trí đó và sinh bias từ positional embeddings.

### 11.4. Bỏ encoder

Nếu bỏ encoder, cần điều chỉnh fusion dimensions hoặc dùng modality token thống nhất. Thay đổi kiến trúc có thể thay đổi parameter count và computational path, nên ghi rõ khi so sánh.

## 12. Permutation control

Một phép thử bổ sung là giữ nguyên phân phối riêng của modality nhưng phá correspondence với các modalities khác bằng cách tráo modality đó giữa các samples.

Ví dụ giữ ảnh đúng sample nhưng tráo text captions giữa các samples trong cùng test set. Nếu hiệu năng giảm, model có thể đang dùng correspondence giữa image và text. Nếu không đổi, model có thể bỏ qua text hoặc task không cần quan hệ cross-modal đó.

### 12.1. Vì sao permutation hữu ích?

Zeroing có thể tạo input ngoài phân phối. Permutation giữ marginal distribution của modality gần như nguyên vẹn nhưng làm sai liên kết sample. Đây là control khác với modality removal.

### 12.2. Giới hạn

Permutation ngẫu nhiên có thể tạo các cặp không hợp lý và quá dễ phát hiện. Nên thử permutation có kiểm soát trong cùng subgroup/domain hoặc tráo giữa samples tương đồng về metadata nhưng khác identity, tùy câu hỏi.

### 12.3. Không tráo giữa train và test

Permutation control chỉ được thực hiện trong split evaluation đã định nghĩa. Không đưa samples test vào training hoặc dùng kết quả permutation để tune trên test.

## 13. Corruption và modality quality ablation

Một modality có thể tồn tại nhưng chất lượng suy giảm. Ví dụ:
- Ảnh bị blur, thiếu sáng hoặc che khuất.
- Audio có noise, clipping hoặc mất đoạn.
- Text bị truncation hoặc OCR errors.
- Sensor có dropout, drift hoặc sampling jitter.
- Video bị frame drop hoặc giảm frame rate.

Đánh giá nhiều mức corruption giúp đo độ nhạy theo chất lượng, không chỉ trường hợp modality có/không.

### 13.1. Corruption curve

Với mức corruption c, đo metric Q(c). Báo cả metric tại từng mức và degradation so với clean input:

\[
D(c)=Q(0)-Q(c)
\]

cho metric càng cao càng tốt. Với error càng thấp càng tốt, đảo chiều tương ứng.

### 13.2. Corruption riêng và kết hợp

Thử từng modality bị corrupt riêng, sau đó thử hai hoặc nhiều modalities cùng suy giảm. Điều này phản ánh tình huống triển khai khi nhiều cảm biến cùng chịu điều kiện xấu.

### 13.3. Corruption phải có ý nghĩa domain

Không dùng noise tùy ý chỉ để tạo độ khó. Hãy mô phỏng lỗi thực tế và kiểm tra mức độ corruption. Với dữ liệu y tế hoặc cảm biến, biến đổi không hợp lý có thể tạo sample không thể xảy ra.

## 14. Missing-modality patterns

Nếu ứng dụng thực tế có missing modalities, cần đánh giá theo pattern vắng mặt.

Với M modalities, presence vector:

\[
r_i=(r_i^{(1)},\ldots,r_i^{(M)}),
\qquad r_i^{(m)}\in\{0,1\}.
\]

Mỗi pattern xác định một subset modalities được quan sát. Ví dụ với image, text, audio:
- [1,1,1]: đủ cả ba.
- [1,1,0]: thiếu audio.
- [1,0,1]: thiếu text.
- [0,1,1]: thiếu image.

### 14.1. Natural missingness và simulated missingness

Natural missingness xảy ra trong dữ liệu thực. Simulated missingness được tạo có chủ đích trong training/evaluation. Cần báo riêng vì pattern tự nhiên có thể liên quan tới domain hoặc outcome.

### 14.2. Coverage theo pattern

Báo số samples, tỷ lệ và metric cho mỗi pattern. Không kết luận robustness nếu một pattern chỉ có vài samples.

### 14.3. Train-test mismatch

Nếu train luôn có đủ modalities nhưng production thường thiếu audio, test-time ablation có thể đánh giá quá bi quan hoặc không phản ánh cách model có thể được huấn luyện để xử lý missingness. Có thể dùng modality dropout để huấn luyện robustness, rồi đánh giá trên natural và simulated missing patterns.

## 15. Kiến trúc fusion và ảnh hưởng tới ablation

Modality contribution phụ thuộc fusion architecture.

### 15.1. Early fusion

Ghép raw features hoặc tokens sớm rồi đưa qua các layers chung. Ablation có thể làm thay đổi số chiều hoặc token sequence. Cần mask và positional encoding đúng.

### 15.2. Late fusion

Mỗi modality được encode riêng, sau đó kết hợp logits hoặc embeddings. Dễ xây unimodal baselines và bỏ từng nhánh, nhưng có thể hạn chế cross-modal interactions sâu.

### 15.3. Cross-attention

Một modality query modality khác qua attention. Nếu modality bị bỏ, phải mask cả keys/values tương ứng và xử lý trường hợp không còn token hợp lệ.

### 15.4. Gated fusion

Gate học trọng số theo sample hoặc modality. Khi ablation, gate có thể phân bổ lại trọng số cho modalities còn lại nếu model được train cho missing inputs. Attention/gate weights không phải thước đo contribution đáng tin cậy nếu không có intervention evaluation.

### 15.5. Capacity confound

Khi xóa encoder branch, parameter count giảm. Nếu performance giảm, nguyên nhân có thể là mất thông tin hoặc giảm capacity. Có thể giữ kiến trúc fusion cố định với missing tokens, hoặc so thêm capacity-matched baselines để tách hai hiệu ứng.

## 16. PyTorch: mô hình có modality masks

Ví dụ sau dùng vector features cho ba modalities. Mỗi modality có encoder riêng; nếu modality vắng mặt, model thay embedding bằng learned missing token. Đây là mô hình minh họa cho cơ chế mask; encoder thực tế có thể là CNN, Transformer hoặc GNN.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F

class MultiModalClassifier(nn.Module):
    def __init__(self, input_dims, hidden_dim, num_classes):
        super().__init__()

        self.modality_names = list(input_dims.keys())
        self.encoders = nn.ModuleDict({
            name: nn.Sequential(
                nn.Linear(input_dim, hidden_dim),
                nn.ReLU(),
                nn.Linear(hidden_dim, hidden_dim),
            )
            for name, input_dim in input_dims.items()
        })

        self.missing_tokens = nn.ParameterDict({
            name: nn.Parameter(torch.zeros(hidden_dim))
            for name in self.modality_names
        })

        self.fusion = nn.Sequential(
            nn.Linear(hidden_dim * len(input_dims), hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
        )
        self.head = nn.Linear(hidden_dim, num_classes)

    def forward(self, inputs, present):
        features = []

        for name in self.modality_names:
            encoded = self.encoders[name](inputs[name])
            is_present = present[name].bool().view(-1, 1)

            missing = self.missing_tokens[name].view(1, -1)
            encoded = torch.where(is_present, encoded, missing)
            features.append(encoded)

        fused = self.fusion(torch.cat(features, dim=1))
        return self.head(fused)
```

### 16.1. Presence masks

`present[name]` có shape (B,) và dtype boolean. True nghĩa modality có dữ liệu hợp lệ cho sample đó. Inputs vẫn có tensor đúng shape; khi modality thiếu, có thể truyền placeholder hữu hạn vì output encoder sẽ bị thay bằng missing token.

Model phải được huấn luyện với missing patterns để học cách sử dụng missing tokens. Nếu không có modality dropout, token có thể chưa được cập nhật đủ.

Trong encoder thực tế có BatchNorm, lưu ý rằng ví dụ vẫn gọi encoder trên placeholder trước khi thay output bằng missing token. Dù gradient của các hàng bị mask không truyền qua encoder, BatchNorm có thể vẫn cập nhật running statistics từ placeholder. Với backbone có BatchNorm, hãy chỉ forward các rows có modality hiện diện, hoặc kiểm soát/recalibrate BN bằng dữ liệu quan sát hợp lệ; không để placeholder làm lệch statistics.

## 17. PyTorch: tạo modality dropout masks

Trong training, có thể ngẫu nhiên tắt modalities để model học cách xử lý missing inputs. Ví dụ sau giữ ít nhất một modality có sẵn cho mỗi sample.

```python
import random

def apply_modality_dropout(present, drop_probability):
    dropped = {}

    for name, mask in present.items():
        keep = torch.rand(mask.shape, device=mask.device) >= drop_probability
        dropped[name] = mask.bool() & keep

    names = list(dropped.keys())
    all_missing = torch.stack(
        [~dropped[name] for name in names],
        dim=0,
    ).all(dim=0)

    for row in all_missing.nonzero(as_tuple=True)[0].tolist():
        available = [
            name for name in names
            if bool(present[name][row])
        ]
        if available:
            chosen = random.choice(available)
            dropped[chosen][row] = True

    return dropped
```

Hàm giả định mỗi sample có ít nhất một modality gốc. Nếu sample vốn không có modality nào, cần loại khỏi training hoặc xử lý bằng missing-sample policy riêng. Drop probability phải được tune theo missing patterns deployment; tắt quá nhiều modalities có thể làm task trở nên bất khả thi.

### 17.1. Training step với modality dropout

```python
import torch.nn.functional as F

for inputs, targets, present in train_loader:
    inputs = {
        name: value.to(device)
        for name, value in inputs.items()
    }
    targets = targets.to(device)
    present = {
        name: value.to(device)
        for name, value in present.items()
    }

    train_present = apply_modality_dropout(
        present,
        drop_probability=0.2,
    )
    logits = model(inputs, train_present)
    loss = F.cross_entropy(logits, targets)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
```

Đoạn loop giả định task là single-label classification. Với multi-label hoặc regression, thay loss tương ứng. Tỷ lệ 0.2 chỉ là ví dụ; nên tune theo missing patterns thực tế và bảo đảm validation bao phủ các tình huống thiếu modality cần hỗ trợ.

## 18. PyTorch: inference-time leave-one-modality-out

Có thể clone masks và tắt một modality mà không thay weights:

```python
def ablate_modality(present, modality_name):
    ablated = {
        name: mask.clone()
        for name, mask in present.items()
    }

    if modality_name not in ablated:
        raise KeyError(f"Unknown modality: {modality_name}")

    ablated[modality_name] = torch.zeros_like(
        ablated[modality_name],
        dtype=torch.bool,
    )
    return ablated
```

Đây là test-time intervention. Nếu model đã được huấn luyện với modality dropout hoặc missing-token examples, mask này có ý nghĩa phù hợp hơn. Với model chỉ train trên đầy đủ modalities, cần báo rõ cách thay thế input và xem kết quả là stress test ngoài phân phối.

### 18.1. Evaluation loop

```python
@torch.no_grad()
def evaluate_accuracy(model, loader, device, ablate=None):
    model.eval()
    correct = 0
    total = 0

    for inputs, targets, present in loader:
        inputs = {
            name: value.to(device)
            for name, value in inputs.items()
        }
        targets = targets.to(device)
        present = {
            name: value.to(device)
            for name, value in present.items()
        }

        if ablate is not None:
            present = ablate_modality(present, ablate)

        logits = model(inputs, present)
        predictions = logits.argmax(dim=1)

        correct += (predictions == targets).sum().item()
        total += targets.numel()

    return correct / max(total, 1)
```

Ví dụ dùng accuracy cho classification. Với class imbalance, nên tính macro-F1/AUROC/AUPRC hoặc metric task-specific. Dùng cùng samples và cùng targets khi so full với từng ablation.

### 18.2. Tính delta

```python
full_score = evaluate_accuracy(
    model, test_loader, device, ablate=None
)

modality_scores = {}
for name in model.modality_names:
    score_without = evaluate_accuracy(
        model, test_loader, device, ablate=name
    )
    modality_scores[name] = {
        "score_without": score_without,
        "contribution_delta": full_score - score_without,
    }
```

Delta ở đây là performance drop khi tắt modality trong cùng checkpoint. Nó không phải retrained contribution. Lưu raw scores, không chỉ delta.

## 19. PyTorch: retrained subset protocol

Để đo retrained ablation, huấn luyện riêng một model cho mỗi subset. Có thể giữ fusion architecture cố định và luôn truyền presence masks, nhưng trong toàn bộ training run đặt modality bị loại là absent.

```python
def restrict_modalities(present, allowed_modalities):
    allowed = set(allowed_modalities)
    restricted = {}

    for name, mask in present.items():
        if name in allowed:
            restricted[name] = mask.clone()
        else:
            restricted[name] = torch.zeros_like(
                mask,
                dtype=torch.bool,
            )

    return restricted


# Example: image and text only
allowed = {"image", "text"}
train_present = restrict_modalities(
    batch_present,
    allowed,
)
```

Mỗi subset cần được huấn luyện và chọn checkpoint theo validation riêng. Nếu dùng cùng kiến trúc, các nhánh bị tắt sẽ không nhận gradient; nếu thay architecture để bỏ hẳn nhánh, hãy báo parameter count và compute khác nhau.

### 19.1. Fair training budget

Khi so retrained models, cần kiểm soát:
- Số optimizer steps.
- Số sample exposures.
- Hyperparameter search budget.
- Initialization/pretraining.
- Augmentation.
- Early stopping rule.
- Seeds.

Nếu full model có nhiều parameters và cần nhiều compute hơn, có thể báo cả quality theo compute budget và best achievable quality trong giới hạn cố định.

## 20. So sánh cùng test samples và thống kê bất định

Test-time ablation nên dùng cùng test examples cho full và ablated predictions. Khi so hai scores trên cùng samples, đây là paired comparison.

### 20.1. Paired bootstrap

Lấy mẫu lại test sample IDs có hoàn lại, tính metric full và ablated trên cùng bootstrap sample, sau đó tính delta. Lặp nhiều lần để tạo confidence interval.

Với dữ liệu có nhiều frames/patches từ cùng subject hoặc video, bootstrap theo subject/video/session thay vì từng frame độc lập.

### 20.2. Repeated seeds

Retrained ablations nên chạy nhiều seeds nếu có ngân sách. Báo mean/std hoặc confidence interval qua seeds; không chỉ chọn run tốt nhất.

### 20.3. Statistical significance và practical significance

Một delta có thể có confidence interval không chứa 0 nhưng quá nhỏ để quan trọng trong ứng dụng. Ngược lại, một delta lớn nhưng interval rộng có thể chưa đủ bằng chứng. Đặt trước minimum practically important difference khi có thể.

### 20.4. Multiple comparisons

Khi thử nhiều modalities, subsets, metrics và subgroups, xác suất tìm thấy kết quả có vẻ tốt do ngẫu nhiên tăng. Hãy xác định metric chính và phân tích chính trước; dùng correction hoặc báo exploratory status cho các so sánh phụ.

## 21. Phân tích theo subgroup và điều kiện chất lượng

Một modality có thể ít quan trọng trung bình nhưng rất quan trọng ở một subgroup. Ví dụ audio giúp nhiều trong môi trường ánh sáng yếu khi video kém; text giúp phân biệt các hình ảnh tương tự về thị giác.

Nên phân tích:
- Domain/site/device.
- Điều kiện ánh sáng/noise.
- Sample length hoặc resolution.
- Class và subgroup nghiệp vụ.
- Modality availability pattern.
- Chất lượng/alignment score.

### 21.1. Conditional contribution

Tính delta_m trên subgroup g:

\[
\Delta_m^{(g)}
=
Q^{(g)}(M)-Q^{(g)}(M\setminus\{m\}).
\]

Báo sample count và uncertainty theo subgroup. Không kết luận từ nhóm quá nhỏ.

### 21.2. Modality availability bias

Nếu modality A chỉ có ở một loại thiết bị hoặc một subgroup, contribution của A có thể bị confound bởi domain. Cần split/group analysis và so sánh trên cùng population có đủ modalities.

### 21.3. Fairness

Nếu thiếu modality không phân bố đều giữa các nhóm, model có thể hoạt động kém cho nhóm thường thiếu nguồn dữ liệu đó. Báo performance theo nhóm và missingness patterns.

## 22. Modality conflict và negative contribution

Một modality không phải lúc nào cũng giúp. Nó có thể làm giảm performance khi:
- Nhiễu hoặc sai alignment.
- Metadata stale hoặc sai.
- Domain shift mạnh.
- Encoder pretrained không phù hợp.
- Fusion module quá tin vào modality có chất lượng thấp.
- Missingness indicator không được xử lý đúng.

Nếu test-time ablation làm score tăng, modality có thể gây hại trong checkpoint hiện tại. Điều này không chứng minh modality vốn vô ích; model có thể chưa học cách dùng nó hoặc data pipeline có lỗi.

### 22.1. Kiểm tra trước khi loại bỏ

- Kiểm tra sample pairing/alignment.
- Kiểm tra preprocessing và normalization.
- Đo quality của modality.
- Thử permutation và corruption controls.
- Huấn luyện retrained subset model.
- Kiểm tra subgroup-specific contributions.

### 22.2. Gating và reliability weighting

Có thể dùng gate dựa trên quality signals để giảm trọng số modality kém tin cậy. Gate cần được huấn luyện và đánh giá; không suy ra contribution chỉ từ gate weights.

## 23. Ablation theo modality và chi phí triển khai

Một modality có thể tăng metric nhưng kéo theo chi phí thu thập, latency, storage hoặc privacy.

Báo riêng:
- Quality gain.
- Encoder FLOPs/parameters.
- End-to-end latency.
- Peak memory.
- Throughput.
- Data acquisition cost.
- Missingness/availability.
- Operational failure rate.

### 23.1. Pareto frontier

Một lựa chọn có thể tốt hơn nếu đạt quality cao hơn ở cùng cost hoặc cost thấp hơn ở cùng quality. Không nên chọn modality chỉ theo contribution delta nếu chi phí tăng quá lớn so với lợi ích.

### 23.2. Modality availability

Nếu một modality chỉ có trong 40% production traffic, full-model score trên samples đầy đủ có thể không phản ánh deployed performance. Cần mô phỏng availability pattern thực tế và đánh giá end-to-end policy.

### 23.3. Privacy và governance

Một modality như audio/video có thể có yêu cầu lưu trữ hoặc consent khác. Ablation có thể giúp xem có thể bỏ nguồn dữ liệu nhạy cảm mà vẫn giữ performance chấp nhận được hay không; tuy nhiên phải đánh giá theo cả task quality và policy requirements.

## 24. Thiết kế benchmark modality ablation

Một benchmark cơ bản nên gồm các protocol sau:

| Thí nghiệm | Training modalities | Evaluation modalities | Mục tiêu |
|---|---|---|---|
| Full baseline | Tất cả | Tất cả | Mốc tham chiếu |
| Test-time LOMO | Tất cả | Bỏ từng modality | Model dependence |
| Unimodal | Một modality | Cùng modality | Standalone capability |
| Pair/subset | Subset | Cùng subset | Complementarity |
| Retrained LOMO | Bỏ một modality | Cùng subset | Value under retraining |
| Permutation | Tất cả | Tráo một modality | Correspondence reliance |
| Corruption | Tất cả | Một modality bị nhiễu | Quality robustness |
| Missing-pattern | Modality dropout | Các availability patterns | Missing-modality robustness |

### 24.1. Giữ cố định

- Dataset version và split.
- Test sample IDs cho các so sánh paired.
- Task labels và metric implementation.
- Preprocessing của modalities còn lại.
- Model checkpoint cho test-time ablation.
- Training budget cho retrained ablations.
- Seeds và validation-based checkpoint selection.
- Batch size/hardware khi so runtime.

### 24.2. Báo cáo kết quả

Bảng kết quả nên có:
- Modalities được dùng.
- Protocol (test-time/retrained/dropout).
- Metric và confidence interval.
- Delta so với baseline.
- Sample count/coverage.
- Parameter count và latency.
- Seed count.
- Missing/corruption pattern.

### 24.3. Ablation matrix

Với nhiều modalities, lưu một matrix subset-to-score. Từ matrix này tính leave-one-out deltas, pair interactions hoặc Shapley approximations. Không chỉ lưu hình chart mà cần giữ raw predictions và sample IDs để audit.

## 25. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Bỏ modality làm score giảm mạnh | Model phụ thuộc modality đó hoặc missing input ngoài phân phối | So model có/không modality dropout |
| Bỏ modality làm score tăng | Modality noisy, misaligned hoặc fusion chưa tốt | Audit alignment, permutation và retraining |
| Test-time delta khác retrained delta | Model có thể thích nghi lại khi retrain | Báo hai protocol riêng |
| Unimodal scores cao nhưng full không tăng | Redundancy, fusion conflict hoặc optimization | Kiểm tra pairwise interactions và gate |
| Một modality có delta âm | Modality làm hại checkpoint hiện tại | Kiểm tra subgroup, quality và data pipeline |
| Zeroing gây sụt mạnh bất thường | Zero input ngoài phân phối | Dùng presence mask/missing token đã train |
| Attention weight cao nhưng ablation delta nhỏ | Attention không tương đương causal contribution | Dựa vào interventions và controls |
| Permutation không đổi score | Model bỏ qua correspondence hoặc task không cần modality | Kiểm tra encoder gradients và subset baselines |
| Retrained model yếu | Training budget/parameter count khác | Match steps, tuning budget và capacity |
| Confidence interval rất rộng | Test set nhỏ hoặc correlated samples | Bootstrap theo independent units, thêm data |
| Chỉ một subgroup hưởng lợi | Modality availability/domain bias | Report subgroup coverage và metrics |
| FID/accuracy tăng nhưng latency quá cao | Modality có cost lớn | Đánh giá quality-cost Pareto frontier |
| Kết quả không tái lập | Seeds, splits hoặc preprocessing khác | Lưu configs, IDs và repeated runs |

## 26. Ví dụ thực tế: image, text và audio

Giả sử một hệ thống phân loại nội dung video có ba modalities:
- Image/video frames.
- Audio segment.
- Text transcript.

Một benchmark nên kiểm tra:
1. Full image+audio+text.
2. Test-time bỏ image, audio hoặc text từng lần.
3. Image-only, audio-only, text-only.
4. Các cặp image+audio, image+text, audio+text.
5. Retrained subset models.
6. Audio corruption và transcript truncation.
7. Missing audio/text theo pattern production.

### 26.1. Cách diễn giải

Nếu text-only đạt tốt trên các clip có transcript rõ, nhưng audio ablation làm giảm performance ở clip không có lời nói, audio có thể bổ sung environmental cues. Nếu bỏ image chỉ ảnh hưởng ít ở clip có transcript đầy đủ nhưng ảnh hưởng lớn ở clip visual-heavy, contribution phụ thuộc nội dung.

### 26.2. Cùng test set

Với test-time ablation, dùng đúng cùng video IDs và target labels. Nếu clip bị thiếu transcript tự nhiên, báo riêng nhóm này; không gộp với nhóm đầy đủ modalities mà không nêu coverage.

### 26.3. Deployment decision

Nếu audio chỉ cải thiện rất ít nhưng có chi phí xử lý cao hoặc yêu cầu consent riêng, có thể cân nhắc bỏ audio trong một số deployment modes. Quyết định cần xét cả metric, subgroup, privacy và operational constraints.

## 27. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Tính leave-one-out delta

Full model đạt accuracy 0.90. Khi bỏ modality A ở test time, accuracy còn 0.84. Tính contribution delta theo quy ước metric cao hơn là tốt.

<details>
<summary>Đáp án bài 1</summary>

Delta_A = 0.90 − 0.84 = 0.06, tức giảm 6 điểm phần trăm khi bỏ A. Đây là test-time dependence của checkpoint hiện tại.

</details>

### Bài 2 — Hướng của error metric

Full model có MAE 0.20, bỏ modality B thì MAE là 0.27. Tính mức lợi ích của B theo quy ước dương khi modality giúp giảm error.

<details>
<summary>Đáp án bài 2</summary>

Delta_B = MAE_without − MAE_full = 0.27 − 0.20 = 0.07. Modality B giảm MAE 0.07 theo protocol này.

</details>

### Bài 3 — Test-time và retrained ablation

Vì sao hai kết quả có thể khác nhau khi bỏ modality C ở test time và khi huấn luyện lại không có C?

<details>
<summary>Đáp án bài 3</summary>

Test-time ablation giữ weights đã học khi C tồn tại, nên model có thể không thích nghi với missing input. Retrained ablation cho model tối ưu lại representation và fusion chỉ với modalities còn lại. Hai thí nghiệm đo hai câu hỏi khác nhau.

</details>

### Bài 4 — Synergy

Giả sử Q(empty)=0.50, Q(A)=0.70, Q(B)=0.68 và Q(A,B)=0.82. Tính interaction I_AB.

<details>
<summary>Đáp án bài 4</summary>

I_AB = 0.82 − 0.70 − 0.68 + 0.50 = −0.06. Theo metric này, kết hợp A và B thấp hơn mức cộng tính so với baseline, có thể do redundancy hoặc conflict.

</details>

### Bài 5 — Permutation control

Tại sao tráo text giữa các samples có thể cung cấp thông tin khác với zeroing text?

<details>
<summary>Đáp án bài 5</summary>

Permutation giữ marginal text distribution nhưng phá correspondence với image/sample. Zeroing loại nội dung text và có thể tạo input ngoài phân phối. So sánh hai control giúp phân biệt việc model cần text nói chung với việc model cần đúng liên kết image-text.

</details>

### Bài 6 — Missing token

Một model có learned missing token nhưng trong training không bao giờ tắt modality. Có thể tin cậy kết quả test-time mask không?

<details>
<summary>Đáp án bài 6</summary>

Không nên mặc định tin cậy. Missing token chưa được dùng trong training nên có thể chưa được học. Cần train với modality dropout/missing patterns hoặc dùng một baseline được định nghĩa và kiểm tra riêng.

</details>

### Bài 7 — Shapley value

Vì sao leave-one-out contribution không đủ để phân bổ công bằng đóng góp khi có nhiều modalities tương tác?

<details>
<summary>Đáp án bài 7</summary>

Leave-one-out đo marginal loss khi bỏ modality khỏi full set, nên chỉ xét một context: tất cả modalities khác đang có mặt. Contribution của modality có thể thay đổi theo subset đã có. Shapley lấy trung bình marginal gains qua các subsets/orderings.

</details>

### Bài 8 — Paired bootstrap

Khi so full model và ablated model trên cùng test samples, vì sao nên bootstrap theo sample IDs giống nhau cho cả hai?

<details>
<summary>Đáp án bài 8</summary>

Paired bootstrap giữ cùng các observations trong mỗi lần resample, nên delta phản ánh thay đổi do intervention và giảm variance từ khác biệt sample composition. Với nhiều frames của cùng subject, cần bootstrap theo subject/session.

</details>

### Bài 9 — Negative contribution

Bỏ modality D làm accuracy tăng 2 điểm phần trăm. Có thể kết luận D không có giá trị không? Nêu hai kiểm tra tiếp theo.

<details>
<summary>Đáp án bài 9</summary>

Chưa thể kết luận. D có thể noisy, misaligned hoặc model chưa học cách dùng. Cần audit preprocessing/alignment và so permutation/corruption; đồng thời retrain subset model và phân tích theo subgroup.

</details>

### Bài 10 — Thiết kế benchmark

Thiết kế benchmark cho image, text và audio. Nêu tối thiểu năm protocol hoặc metric cần có và các yếu tố phải kiểm soát.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Chạy full baseline, test-time leave-one-out, unimodal, pairwise subsets, retrained subsets, permutation và corruption/missing-pattern tests. Báo task metric cùng confidence intervals, subgroup metrics, coverage, latency, memory và parameter count. Giữ test IDs, split, preprocessing, metric, seed policy và training budget nhất quán; chọn checkpoint bằng validation và không tune theo test.

</details>

## 28. Checklist trước khi báo cáo modality ablation

- [ ] Đã định nghĩa modalities và alignment giữa chúng.
- [ ] Đã xác định task, primary metric và hướng tốt/xấu của metric.
- [ ] Đã huấn luyện và lưu full-modality baseline.
- [ ] Đã phân biệt test-time ablation với retrained ablation.
- [ ] Đã có unimodal và subset baselines khi phù hợp.
- [ ] Đã định nghĩa cách biểu diễn missing modality.
- [ ] Đã huấn luyện missing tokens nếu dùng modality masks.
- [ ] Đã kiểm tra zeroing không tạo input ngoài phân phối ngoài ý muốn.
- [ ] Đã thử permutation/corruption controls nếu cần.
- [ ] Đã dùng cùng test sample IDs cho paired comparisons.
- [ ] Đã tính contribution delta với đúng chiều metric.
- [ ] Đã phân tích interactions/synergy khi có nhiều modalities.
- [ ] Đã xem xét Shapley hoặc approximation nếu cần phân bổ toàn cục.
- [ ] Đã kiểm soát parameter count, training steps và tuning budget.
- [ ] Đã chạy nhiều seeds hoặc ước lượng uncertainty phù hợp.
- [ ] Đã bootstrap theo independent unit khi samples có tương quan.
- [ ] Đã báo coverage và performance theo missingness pattern.
- [ ] Đã phân tích subgroup/domain và modality quality.
- [ ] Đã đo latency, memory, throughput và chi phí dữ liệu.
- [ ] Đã giữ validation/test độc lập khỏi tuning và checkpoint selection.
- [ ] Đã lưu raw predictions, sample IDs, configs và ablation matrix.

## 29. Ghi nhớ cốt lõi

Ablation đo thay đổi hiệu năng khi can thiệp vào một modality theo một protocol xác định. Test-time ablation giữ nguyên weights và đo mức phụ thuộc của model hiện tại; retrained ablation huấn luyện lại trên subset để đo giá trị khi model được tối ưu cho các modalities còn lại; modality dropout giúp model học cách xử lý missing inputs. Ba kết quả không thể thay thế nhau.

Với metric càng cao càng tốt, leave-one-out delta là Q(full)−Q(without modality). Với error càng thấp càng tốt, dùng L(without)−L(full) để delta dương biểu thị lợi ích. Modality có thể mang thông tin độc lập, trùng lặp hoặc tương tác tạo synergy; interaction scores và Shapley values giúp phân tích sâu hơn nhưng đòi hỏi nhiều subset experiments.

Zeroing, permutation và corruption là những interventions khác nhau. Cần dùng cùng test samples, giữ preprocessing/alignment đúng, ước lượng uncertainty và báo kết quả theo subgroup/missingness pattern. Một modality có thể cải thiện metric nhưng tăng latency, memory hoặc chi phí dữ liệu. Với **AI_DEEP_LEARNING**, hãy kết luận đóng góp trong phạm vi dataset, model, task và protocol đã đo; không suy diễn một delta đơn lẻ thành giá trị phổ quát của modality.
