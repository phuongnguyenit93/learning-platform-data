# Đánh giá tác động riêng của augmentation, normalization và regularization

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** So sánh thực nghiệm  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào cách thiết kế ablation và controlled experiments để đo tác động của data augmentation, normalization và regularization, đồng thời phát hiện tương tác giữa các kỹ thuật.

Khi một mô hình mới đạt accuracy cao hơn, ta cần biết phần cải thiện đến từ đâu. Có thể augmentation giúp mô hình tổng quát hóa tốt hơn, normalization làm tối ưu ổn định hơn, weight decay giảm overfitting, hoặc một thay đổi khác như batch size, learning rate hay preprocessing mới là nguyên nhân. Nếu bật đồng thời nhiều kỹ thuật rồi chỉ so sánh kết quả cuối, ta không thể quy kết chính xác tác động của từng thành phần.

Đánh giá tác động riêng đòi hỏi một thí nghiệm có đối chứng: xác định một can thiệp cụ thể, giữ các điều kiện còn lại nhất quán, lặp lại trên nhiều random seeds và báo cáo độ bất định. Khi các kỹ thuật có thể ảnh hưởng lẫn nhau, thiết kế factorial experiments giúp đo cả main effects lẫn interaction effects. Chỉ chạy baseline, baseline + augmentation, baseline + normalization và baseline + regularization có thể hữu ích để sàng lọc, nhưng không đủ để kết luận mọi tương tác.

Bài học phân biệt input normalization với normalization layers trong kiến trúc; phân biệt data augmentation với các regularizers như weight decay, dropout và label smoothing; xây dựng ma trận thí nghiệm; chọn metric, seed và ngân sách công bằng; phân tích confidence intervals và hiệu ứng tương tác; cuối cùng triển khai một experiment scaffold bằng PyTorch. Trọng tâm là khả năng trả lời câu hỏi “kỹ thuật nào tạo ra thay đổi nào, trong điều kiện nào?” bằng bằng chứng có thể tái lập.

Sau bài này, người học có thể:

1. Xác định câu hỏi nghiên cứu, treatment, control và estimand cho một ablation.
2. Phân biệt input normalization, normalization layers, augmentation và regularization.
3. Thiết kế one-factor-at-a-time và factorial experiments, hiểu ưu/nhược điểm của từng cách.
4. Kiểm soát dataset split, preprocessing, optimizer, compute budget và random seeds.
5. Đo main effects và interaction effects giữa augmentation, normalization và regularization.
6. Chọn metric chất lượng, generalization, calibration, robustness và chi phí.
7. Báo cáo mean, standard deviation, confidence interval và paired differences.
8. Tránh data leakage, test-set tuning, pseudoreplication và multiple-comparison errors.
9. Xây dựng báo cáo ablation có thể kiểm tra và tái lập.

## 1. Vì sao cần đánh giá tác động riêng?

### 1.1. Kết quả tốt hơn chưa giải thích được nguyên nhân

Giả sử một mô hình baseline đạt 84% accuracy. Một phiên bản mới bật augmentation, normalization và weight decay cùng lúc, đạt 88%. Chênh lệch +4 điểm phần trăm là hiệu quả của toàn bộ gói thay đổi trong cấu hình đó. Ta chưa biết:

- Augmentation đóng góp bao nhiêu?
- Normalization có cải thiện riêng hay chỉ hữu ích khi đi cùng augmentation?
- Weight decay có làm giảm overfitting hay làm underfit?
- Có kỹ thuật nào không cần thiết?
- Hai kỹ thuật có tương tác tích cực hoặc tiêu cực?

Muốn trả lời, phải thiết kế các run cho phép tách các yếu tố.

### 1.2. Correlation không phải causal effect

Nếu nhóm mô hình dùng augmentation cũng có batch size lớn hơn và training lâu hơn, accuracy cao hơn không chứng minh augmentation là nguyên nhân. Các yếu tố đồng biến tạo confounding. Controlled experiment thay đổi treatment theo kế hoạch và giữ hoặc mô hình hóa các yếu tố khác.

### 1.3. Ablation study

Ablation study loại bỏ hoặc thay đổi một thành phần trong hệ thống để xem kết quả thay đổi ra sao. Ví dụ:

- Full model: augmentation + normalization + regularization.
- Remove augmentation: giữ normalization và regularization.
- Remove normalization: giữ augmentation và regularization.
- Remove regularization: giữ augmentation và normalization.

Kiểu remove-one-from-full đo đóng góp có điều kiện của từng thành phần trong cấu hình full. Nó không nhất thiết bằng tác động độc lập của thành phần đó trong baseline.

### 1.4. Controlled experiment

Một thí nghiệm có đối chứng cần xác định:

- Treatment: kỹ thuật hoặc mức cấu hình đang được thử.
- Control: cấu hình tham chiếu.
- Outcome: metric chính và metric phụ.
- Experimental unit: một lần huấn luyện với seed/cấu hình cụ thể, hoặc đơn vị được randomize theo thiết kế.
- Covariates/blocking: seed, data split, device hoặc cohort nếu có.
- Budget: số steps, epochs, tuning trials và tài nguyên.

## 2. Định nghĩa chính xác ba nhóm kỹ thuật

### 2.1. Data augmentation

Data augmentation tạo các biến thể huấn luyện từ dữ liệu gốc nhằm tăng đa dạng quan sát và mã hóa các bất biến phù hợp với nhiệm vụ. Ví dụ:

| Miền dữ liệu | Augmentation | Điều cần kiểm tra |
|---|---|---|
| Ảnh | Crop, flip, rotation, color jitter, blur | Biến đổi có giữ nhãn và ngữ nghĩa không? |
| Âm thanh | Time shift, noise, SpecAugment, speed perturbation | Có làm thay đổi phoneme, speaker hoặc event cần dự đoán không? |
| Văn bản | Back translation, token masking, paraphrase | Có đổi ý nghĩa, phủ định, thực thể hoặc nhãn không? |
| Chuỗi thời gian | Jitter, scaling, window slicing, time warping | Có phá vỡ thứ tự, seasonality hoặc causal structure không? |
| Đồ thị | Edge dropout, feature masking, subgraph sampling | Có làm đổi quan hệ hoặc nhãn cấu trúc cần học không? |

Augmentation thường áp dụng trong training pipeline. Validation/test nên dùng preprocessing xác định, trừ khi protocol đánh giá robustness yêu cầu biến đổi có kiểm soát.

### 2.2. Normalization có hai nghĩa thường gặp

**Input/feature normalization** biến đổi dữ liệu đầu vào bằng thống kê hoặc quy tắc đã xác định, ví dụ chuẩn hóa từng channel ảnh bằng mean/std, z-score feature hoặc log-mel normalization.

\[
x'=\frac{x-\mu}{\sigma},
\]

với \(\mu\) và \(\sigma\) được ước lượng theo protocol chỉ dùng training data hoặc nguồn thống kê công khai đã xác định.

**Normalization layers** là thành phần trong model như BatchNorm, LayerNorm, GroupNorm hoặc InstanceNorm. Chúng chuẩn hóa activation theo các trục và thống kê khác nhau, có hành vi train/eval khác nhau.

Không gộp hai loại này thành một factor nếu mục tiêu là đo tác động riêng. Một thí nghiệm “normalization on/off” phải ghi rõ đang thay input preprocessing hay architecture layer.

### 2.3. Regularization

Regularization là nhóm phương pháp hạn chế overfitting hoặc kiểm soát độ phức tạp hiệu dụng. Các lựa chọn thường gặp:

- **Weight decay:** phạt hoặc shrink weights trong optimizer update.
- **Dropout:** ngẫu nhiên tắt một phần activation trong training.
- **Label smoothing:** làm mềm target distribution.
- **Early stopping:** chọn checkpoint theo validation signal.
- **Stochastic depth:** bỏ qua một số residual blocks trong training.
- **Mixup/CutMix:** pha trộn samples/labels; vừa là augmentation vừa có tác dụng regularization.

Không nên bật weight decay, dropout và label smoothing cùng lúc rồi gọi đó là tác động của “regularization” nếu mục tiêu là tách từng kỹ thuật. Khi thử một regularizer, hãy chỉ rõ loại, vị trí và strength. Nếu thử một bundle, kết luận chỉ áp dụng cho bundle đó.

### 2.4. Normalization không phải regularization thuần túy

BatchNorm có thể tạo hiệu ứng regularization do noise từ batch statistics, nhưng mục tiêu và cơ chế của normalization vẫn khác weight decay hoặc dropout. Thay BatchNorm bằng LayerNorm còn thay đổi inductive bias và cách tính activation statistics. Hãy mô tả can thiệp cụ thể thay vì gán mọi hiệu ứng vào một nhãn chung.

## 3. Xác định câu hỏi và estimand

### 3.1. Câu hỏi có thể kiểm chứng

Ví dụ tốt:

- Với cùng kiến trúc CNN và ngân sách training, random crop + horizontal flip thay đổi validation accuracy và robustness thế nào?
- Input z-score normalization có cải thiện hội tụ so với input thô trên cùng data split không?
- AdamW weight decay 1e-4 làm thay đổi generalization gap so với weight decay bằng 0 bao nhiêu?
- Hiệu quả augmentation có khác khi dùng BatchNorm và không dùng BatchNorm không?

Ví dụ quá mơ hồ: “Kết hợp augmentation, normalization và regularization có tốt hơn không?” Câu hỏi này chưa nêu kỹ thuật, mức cấu hình, outcome hoặc điều kiện so sánh.

### 3.2. Định nghĩa treatment

Ví dụ factor augmentation:

- A=0: không áp dụng stochastic augmentation.
- A=1: random crop padding 4 và horizontal flip với xác suất 0,5.

Factor normalization:

- N=0: không chuẩn hóa input.
- N=1: dùng channel mean/std được tính từ training split.

Factor regularization:

- R=0: AdamW weight decay bằng 0.
- R=1: AdamW weight decay bằng 1e-4.

Đây là ba can thiệp cụ thể. Không thể suy rộng kết quả cho mọi loại augmentation, normalization hay regularization.

### 3.3. Estimand

Estimand là đại lượng ta muốn ước lượng. Ví dụ:

\[
\tau_A=E[Y\mid A=1]-E[Y\mid A=0],
\]

trong đó \(Y\) là validation accuracy trung bình theo protocol đã định. Nếu các yếu tố N và R cùng thay đổi hoặc có tương tác, phải định nghĩa rõ \(\tau_A\) là hiệu ứng trung bình qua các mức N/R hay hiệu ứng có điều kiện tại một cấu hình cố định.

### 3.4. Primary outcome

Chọn một metric chính trước khi chạy. Các metric khác là secondary hoặc diagnostic. Nếu liên tục chọn metric tốt nhất sau khi xem kết quả, nguy cơ p-hacking và false discovery tăng.

### 3.5. Practical significance

Một thay đổi có ý nghĩa thống kê rất nhỏ nhưng không đáng kể về mặt sản phẩm. Đặt minimum practically important difference (MPID), ví dụ tăng ít nhất 0,5 điểm phần trăm accuracy hoặc giảm 10% latency, theo yêu cầu thực tế. Không dùng một ngưỡng chung cho mọi tác vụ.

## 4. Thiết kế one-factor-at-a-time (OFAT)

### 4.1. Cách làm

Giữ baseline cố định, mỗi lần chỉ thay một factor:

| Run | Augmentation | Normalization | Regularization |
|---|---|---|---|
| Baseline | Off | Off | Off |
| A | On | Off | Off |
| N | Off | On | Off |
| R | Off | Off | On |

Các run này ước lượng tác động của từng can thiệp khi hai factor còn lại tắt.

### 4.2. Ưu điểm

- Dễ giải thích.
- Số cấu hình ít.
- Phù hợp sàng lọc ban đầu.
- Dễ phát hiện kỹ thuật gây regression lớn.

### 4.3. Giới hạn

OFAT không đo được interaction giữa các yếu tố. Augmentation có thể hữu ích khi input normalization bật nhưng không hữu ích khi normalization tắt. Nếu chỉ thử A riêng và N riêng, ta không biết sự kết hợp A+N hoạt động thế nào.

### 4.4. Remove-one ablation

Nếu full model có A+N+R, remove-one design là:

| Run | Augmentation | Normalization | Regularization |
|---|---|---|---|
| Full | On | On | On |
| Remove A | Off | On | On |
| Remove N | On | Off | On |
| Remove R | On | On | Off |

Chênh lệch giữa Full và Remove A là đóng góp của augmentation trong bối cảnh N/R đang bật. Đây là conditional contribution, không phải main effect trung bình.

## 5. Factorial design để đo interaction

### 5.1. Full \(2^3\) factorial

Với ba factor nhị phân A, N, R, full factorial có \(2^3=8\) cấu hình:

| Run | A | N | R |
|---|---:|---:|---:|
| 1 | 0 | 0 | 0 |
| 2 | 1 | 0 | 0 |
| 3 | 0 | 1 | 0 |
| 4 | 0 | 0 | 1 |
| 5 | 1 | 1 | 0 |
| 6 | 1 | 0 | 1 |
| 7 | 0 | 1 | 1 |
| 8 | 1 | 1 | 1 |

Với mỗi cấu hình, chạy nhiều random seeds. Nếu có 5 seeds, tổng cộng 40 training runs.

### 5.2. Main effect

Mã hóa factor bằng \(-1,+1\). Main effect của A là trung bình kết quả ở A=+1 trừ trung bình kết quả ở A=-1, lấy trung bình qua mọi tổ hợp N/R:

\[
E_A=\overline{Y}_{A=+1}-\overline{Y}_{A=-1}.
\]

Tương tự cho N và R. Main effect cho biết tác động trung bình qua các mức của các factor còn lại trong thiết kế.
Với hồi quy dùng coding \(-1,+1\), hệ số main-effect \(\beta_A\) bằng contrast \(E_A\) chia cho 2.

### 5.3. Interaction effect

Interaction A×N cho biết tác động của A thay đổi thế nào theo N. Với mã hóa \(-1,+1\), một cách viết:

\[
E_{AN}=
\overline{Y}_{A=+1,N=+1}
-\overline{Y}_{A=+1,N=-1}
-\overline{Y}_{A=-1,N=+1}
+\overline{Y}_{A=-1,N=-1},
\]

trung bình qua R. Một interaction lớn cho thấy hiệu quả của augmentation phụ thuộc vào normalization. Dấu và cách scale hệ số cần được ghi rõ trong báo cáo.

Công thức trên là difference-in-differences trên các cell means. Nếu fit hồi quy với biến A và N mã hóa \(-1,+1\), hệ số của tích A×N bằng contrast này chia cho 4; đừng nhầm hệ số hồi quy với interaction contrast.

### 5.4. Three-way interaction

A×N×R kiểm tra liệu interaction giữa A và N có thay đổi theo R hay không. Với ít dữ liệu hoặc ít seeds, ước lượng three-way interaction có thể rất nhiễu. Chỉ diễn giải khi thiết kế có đủ power và có lý do khoa học.

### 5.5. Khi nào dùng fractional factorial?

Nếu có nhiều factor, full factorial tăng rất nhanh. Fractional factorial hoặc screening design có thể giảm số run, nhưng một số main effects và interactions bị confound/alias. Phải ghi rõ resolution, alias structure và hiệu ứng nào không thể tách. Không kết luận một interaction bằng 0 nếu thiết kế không ước lượng được nó.

## 6. Các yếu tố phải giữ nhất quán

### 6.1. Dataset và split

- Dùng cùng train/validation/test split cho mọi cấu hình.
- Split theo subject, user, patient, recording hoặc time boundary nếu cần tránh leakage.
- Không để các augmented copies của cùng một sample rơi sang validation/test.
- Với time series, không shuffle qua ranh giới thời gian nếu mục tiêu là dự báo tương lai.
- Với graph, tránh để node/edge leakage giữa train và test theo protocol của bài toán.

### 6.2. Model architecture

Giữ kiến trúc, số tham số, initialization scheme và output head giống nhau, trừ khi chính normalization layer là factor đang thử. Nếu bật/tắt BatchNorm làm thay đổi parameter count hoặc computation graph, đó là một phần của treatment và cần báo cáo.

### 6.3. Optimizer và learning rate

Giữ optimizer, learning rate schedule, momentum/betas, gradient clipping và weight decay giống nhau khi chúng không phải factor. Nếu regularization factor chính là weight decay, chỉ thay weight decay; không thay đồng thời optimizer hoặc LR schedule.

### 6.4. Batch size và gradient accumulation

BatchNorm phụ thuộc batch statistics. Thay batch size có thể làm kết quả normalization thay đổi và tạo confounding. Giữ effective batch size cố định, bao gồm gradient accumulation nếu có.

### 6.5. Training budget

Chọn một quy tắc so sánh:

- Cùng số optimizer steps.
- Cùng số epochs trên cùng train set.
- Cùng wall-clock/compute budget.

Không thể luôn giữ cả ba giống nhau khi augmentation làm tăng pipeline cost. Hãy xác định câu hỏi: so sánh chất lượng ở cùng số updates hay hiệu quả trong cùng thời gian triển khai. Báo cả compute và chất lượng.

### 6.6. Hyperparameter tuning

Có hai câu hỏi khác nhau:

1. **Controlled effect:** kỹ thuật có tác động gì khi mọi hyperparameters khác giữ nguyên?
2. **Best achievable performance:** kỹ thuật đạt kết quả tốt nhất ra sao sau khi được tuning hợp lý?

Đối với câu hỏi thứ nhất, giữ hyperparameters cố định. Đối với câu hỏi thứ hai, cấp ngân sách tuning công bằng cho mọi cấu hình và chỉ dùng validation để chọn. Không tune một nhánh nhiều hơn nhánh khác rồi gọi chênh lệch là hiệu ứng thuần của kỹ thuật.

## 7. Đánh giá riêng Data Augmentation

### 7.1. Chọn biến đổi phù hợp ngữ nghĩa

Augmentation phải bảo toàn nhãn hoặc có quy tắc cập nhật nhãn tương ứng. Horizontal flip có thể hợp lý cho ảnh vật thể nhưng sai với chữ viết, biển báo, ảnh y khoa có hướng trái/phải hoặc dữ liệu có orientation semantics.

### 7.2. Control và treatment

Control dùng preprocessing xác định. Treatment thêm một hoặc nhiều stochastic transforms đã định nghĩa. Ghi xác suất, mức độ, thứ tự và interpolation/fill policy.

### 7.3. Augmentation strength

Đánh giá nhiều mức strength có thể cần thiết:

- Weak: crop nhẹ, flip xác suất thấp.
- Medium: crop/scale/color jitter vừa phải.
- Strong: RandAugment, AutoAugment hoặc biến đổi mạnh hơn.

Không chỉ ghi “strong augmentation”; phải ghi policy, magnitude, number of operations và probability.

### 7.4. Đánh giá chất lượng và robustness

Ngoài accuracy trên clean validation, đo robustness trên các perturbations có ý nghĩa với deployment. Augmentation có thể tăng robustness với một số biến đổi nhưng giảm chất lượng trên input clean hoặc làm hỏng nhóm hiếm.

### 7.5. Kiểm soát randomness

Augmentation stochastic nên có seed hoặc generator được quản lý. Không cần tạo cùng một augmented image cho mọi run nếu mục tiêu là đánh giá training stochasticity, nhưng cần cùng policy và distribution. Với paired seed design, giữ seed initialization/split nhất quán và ghi rõ augmentation RNG.

### 7.6. Kiểm tra label-preserving assumption

Lấy mẫu một tập ảnh/audio/text sau augmentation để review. Đo tỷ lệ biến đổi làm nhãn không còn đúng. Nếu nhãn cần biến đổi cùng input, triển khai mapping tương ứng và kiểm tra.

## 8. Đánh giá riêng Normalization

### 8.1. Input normalization

So sánh input thô với input đã chuẩn hóa. Mean/std phải được tính chỉ trên training split hoặc dùng thống kê được công bố trước. Không dùng validation/test để ước lượng thống kê nếu muốn giữ đánh giá độc lập.

### 8.2. Chuẩn hóa theo sample và theo dataset

- Dataset-level normalization dùng một bộ mean/std cho toàn bộ training population.
- Per-sample normalization tính thống kê riêng từng sample.
- Per-channel normalization tính riêng từng channel.

Chúng mã hóa giả định khác nhau. Per-sample normalization có thể loại bỏ thông tin absolute scale quan trọng, ví dụ cường độ tín hiệu hoặc mức nền.

### 8.3. Normalization layers

| Layer | Thống kê chính | Hành vi/đặc điểm |
|---|---|---|
| BatchNorm | Batch và running statistics | Train dùng batch stats; eval thường dùng running stats |
| LayerNorm | Các feature trong từng sample/token | Không phụ thuộc batch size |
| GroupNorm | Nhóm channel trong từng sample | Hữu ích khi batch nhỏ |
| InstanceNorm | Thống kê theo sample/channel | Có thể loại bỏ contrast/style information |

Khi so sánh, phải ghi normalized dimensions, epsilon, affine parameters và track_running_stats nếu có.

### 8.4. Train/eval mismatch

BatchNorm cập nhật running mean/variance trong training và dùng chúng trong eval khi track_running_stats bật. Nếu validation được chạy ở train mode, kết quả có thể bị sai vì statistics tiếp tục thay đổi và dropout vẫn hoạt động. Luôn gọi model.eval() khi đánh giá thông thường.

### 8.5. Augmentation và normalization order

Với ảnh, thường áp dụng geometric/intensity augmentation trên dữ liệu ở miền pixel phù hợp rồi mới Normalize. Nếu color jitter được áp dụng sau Normalize, ý nghĩa tham số brightness/contrast có thể khác. Thứ tự transform là một phần của cấu hình thí nghiệm.

### 8.6. Batch size và distributed training

BatchNorm với local batch nhỏ có thể cho statistics nhiễu. Distributed training có thể dùng SyncBatchNorm hoặc normalization khác. Nếu so sánh BatchNorm và GroupNorm, giữ local/effective batch size rõ ràng và ghi SyncBatchNorm có được bật hay không.

## 9. Đánh giá riêng Regularization

### 9.1. Weight decay

Weight decay làm giảm độ lớn weights theo quy tắc optimizer. Với SGD, L2 penalty và coupled weight decay có quan hệ gần nhau trong một số điều kiện; với Adam, decoupled weight decay như AdamW không tương đương đơn giản với thêm L2 penalty vào loss.

Khi thử weight decay, ghi:

- Optimizer và biến thể decay (coupled hay decoupled).
- Hệ số weight decay.
- Parameter groups được decay.
- Bias/normalization parameters có được loại trừ hay không.
- Learning rate schedule.

### 9.2. Dropout

Dropout ngẫu nhiên zero một phần activation khi training và scale các activation còn lại theo quy tắc implementation. Trong evaluation, dropout thường tắt. Ghi dropout probability và vị trí trong model; đặt dropout trước/sau activation hoặc trong attention block có thể tạo hiệu ứng khác nhau.

### 9.3. Label smoothing

Label smoothing thay one-hot target bằng phân phối mềm hơn. Nó có thể giảm overconfidence, nhưng cũng có thể làm thay đổi calibration và margin. Ghi smoothing factor và loss implementation.

### 9.4. Early stopping

Early stopping chọn checkpoint theo validation metric. Đây là một quy tắc model selection, không chỉ là optimizer setting. Khi so sánh, định nghĩa patience, min_delta, monitored metric và checkpoint selection rule. Nếu dùng cùng test set để quyết định dừng, sẽ gây leakage.

### 9.5. Regularization và underfitting

Regularization quá mạnh có thể làm train performance và validation performance cùng giảm. Không diễn giải mọi validation gain là tốt nếu train loss tăng mạnh hoặc task performance ở critical segments giảm.

### 9.6. Tách từng regularizer

Nếu mục tiêu là đánh giá weight decay, giữ dropout và label smoothing ở baseline. Nếu muốn đánh giá dropout, giữ weight decay cố định. Nếu muốn đánh giá bundle gồm nhiều regularizers, ghi rõ kết luận là hiệu quả tổng hợp và dùng factorial design để tách nếu cần.

## 10. Chọn metric và tiêu chí đánh giá

### 10.1. Primary task metric

Chọn metric theo tác vụ:

| Tác vụ | Metric gợi ý |
|---|---|
| Classification cân bằng | Accuracy, macro-F1 |
| Classification mất cân bằng | Macro-F1, PR-AUC, recall/precision theo class |
| Detection | mAP, AP theo class, recall |
| Segmentation | mIoU, Dice |
| Regression/forecasting | MAE, RMSE, MAPE/SMAPE khi phù hợp |
| Speech recognition | WER, CER |
| Language modeling | Perplexity và task-specific score |
| Ranking | NDCG, MAP, Recall@K |
| Graph learning | Accuracy/F1 hoặc ranking metric theo split protocol |

Metric chính phải được xác định trước. Với metric có chiều “càng thấp càng tốt” như WER/RMSE, cần nhất quán dấu khi tính effect.

### 10.2. Generalization gap

Có thể theo dõi:

\[
G=Q_{\mathrm{train}}-Q_{\mathrm{validation}}
\]

với metric càng cao càng tốt. Gap lớn có thể là dấu hiệu overfitting, nhưng train metric và validation metric cần được đo trong cùng cách tiền xử lý/augmentation. Train metric trong lúc augmentation mạnh không trực tiếp so sánh với validation clean.

### 10.3. Calibration

Nếu xác suất dự đoán được dùng để ra quyết định, đo Expected Calibration Error, Brier score hoặc reliability diagrams. Label smoothing và augmentation có thể thay đổi confidence calibration ngay cả khi accuracy không đổi.

### 10.4. Robustness

Đánh giá trên perturbations hoặc domain shifts đã định nghĩa trước: noise, blur, lighting, missing values, temporal shifts, language/domain changes. Không tự chọn perturbation sau khi thấy model nào có lợi.

### 10.5. Efficiency

Báo:

- Training wall-clock và accelerator hours.
- Samples/tokens/frames per second.
- Peak memory.
- Inference latency p50/p95.
- Model size và FLOPs nếu cần.

Augmentation có thể tăng data pipeline cost; normalization layer có thể tăng hoặc giảm compute tùy backend; regularization có thể thay đổi convergence steps. Chất lượng tăng nhưng chi phí tăng cũng cần được mô tả.

## 11. Random seeds và biến thiên thực nghiệm

### 11.1. Vì sao cần nhiều seeds?

Kết quả training phụ thuộc initialization, data order, augmentation randomness, dropout masks, nondeterministic kernels và distributed scheduling. Một run duy nhất không thể cho biết chênh lệch có ổn định hay chỉ do may rủi.

### 11.2. Matched seeds

Với paired design, dùng cùng seed list cho mọi cấu hình. Ví dụ seed 11, 23, 37, 51, 79. So sánh từng cặp cùng seed để giảm một phần biến thiên do initialization/data order.

Không phải mọi randomness đều có thể được đồng bộ hoàn toàn: khi augmentation bật, số lần gọi RNG có thể thay đổi và làm stream khác nhau. Ghi rõ seed policy, không tuyên bố các run hoàn toàn identical ngoài treatment.

### 11.3. Số seeds

Ba đến năm seeds có thể hữu ích cho screening ban đầu nhưng thường chưa đủ cho kết luận mạnh nếu variance lớn. Chọn số lần lặp dựa trên variance pilot, minimum effect size và power mong muốn. Với kết quả quan trọng, tăng số seeds hoặc báo uncertainty rộng.

### 11.4. Deterministic execution

Đặt seeds cho Python, NumPy và PyTorch; có thể bật deterministic algorithms khi cần. Một số CUDA operations không có deterministic implementation hoặc sẽ chậm hơn. Determinism giúp tái lập nhưng không thay thế nhiều seeds.

### 11.5. Seed là block, không phải sample độc lập tùy ý

Nếu cùng seed được dùng cho tất cả treatment, phân tích paired differences theo seed. Không coi mỗi validation example là một lần huấn luyện độc lập; làm vậy sẽ phóng đại sample size (pseudoreplication).

## 12. Statistical analysis

### 12.1. Tóm tắt nhiều runs

Với scores \(y_1,\ldots,y_n\), báo mean:

\[
\bar y=\frac{1}{n}\sum_{i=1}^{n}y_i
\]

và sample standard deviation:

\[
s=\sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(y_i-\bar y)^2}.
\]

Mean ± standard deviation mô tả biến thiên giữa runs; nó không phải confidence interval của mean.

### 12.2. Paired differences

Với cùng seeds cho baseline và treatment, tính:

\[
d_i=y_{i,\mathrm{treatment}}-y_{i,\mathrm{control}}.
\]

Báo mean difference, standard deviation và confidence interval của các \(d_i\). Đây thường là cách so sánh phù hợp hơn so với kiểm định hai nhóm độc lập khi seed pairing được thiết kế từ đầu.

### 12.3. Confidence interval

Confidence interval cho biết mức bất định của ước lượng theo mô hình lấy mẫu. Có thể dùng paired bootstrap trên seed-level differences hoặc phương pháp thống kê phù hợp với số runs và giả định phân phối. Với rất ít seeds, CI sẽ rộng và không nên diễn giải quá mạnh.

### 12.4. Kiểm định giả thuyết

Paired t-test có thể phù hợp khi các paired differences gần phân phối chuẩn và số runs đủ. Wilcoxon signed-rank hoặc permutation test có thể là lựa chọn khi giả định khác. Không chọn test chỉ vì nó cho p-value nhỏ; nêu giả định và đơn vị phân tích.

### 12.5. Multiple comparisons

Full factorial có nhiều main effects và interactions; thử nhiều augmentation policies, regularizers và metrics càng làm số phép so sánh tăng. Cần định nghĩa primary contrasts, dùng correction như Holm khi phù hợp, hoặc kiểm soát false discovery rate cho phân tích khám phá.

### 12.6. Statistical significance và practical significance

Một chênh lệch có p-value nhỏ có thể quá nhỏ để có ý nghĩa vận hành. Báo cả effect size, CI, MPID và chi phí. Không chỉ báo “significant/not significant”.

### 12.7. Phân tích subgroup

Báo metric theo class, domain, site, device, sequence length hoặc nhóm có ý nghĩa. Nếu subgroup được chọn sau khi xem kết quả, ghi rõ đó là exploratory analysis và cần xác nhận trên dữ liệu độc lập.

## 13. Phân tích interaction và diễn giải

### 13.1. Ví dụ augmentation × normalization

Giả sử accuracy trung bình:

| Augmentation | Normalization | Accuracy |
|---|---|---:|
| Off | Off | 82% |
| On | Off | 84% |
| Off | On | 85% |
| On | On | 90% |

Augmentation tăng 2 điểm khi normalization tắt, nhưng tăng 5 điểm khi normalization bật. Đây là dấu hiệu interaction dương. Không thể kết luận augmentation luôn tăng 2 điểm trong mọi điều kiện.

### 13.2. Difference-in-differences

Interaction trên:

\[
(90-85)-(84-82)=5-2=3
\]

điểm phần trăm. Giá trị 3 điểm là chênh lệch giữa hai hiệu ứng augmentation theo hai mức normalization.

### 13.3. Interaction không chứng minh cơ chế

Interaction cho biết hiệu quả phụ thuộc cấu hình khác. Nó không tự giải thích vì sao. Cần kiểm tra activation distribution, optimization dynamics, data coverage hoặc thêm thí nghiệm cơ chế.

### 13.4. Model/seed variability

Interaction có thể bị chi phối bởi một seed hoặc một subgroup. Vẽ paired differences theo seed, báo CI và xem distribution. Không chỉ nhìn bảng mean.

### 13.5. Khi nào cần thí nghiệm follow-up?

Nếu interaction lớn, mở rộng mức strength hoặc thêm factor liên quan. Ví dụ augmentation có thể chỉ hữu ích với BatchNorm khi batch size đủ lớn; follow-up có thể thay batch size hoặc normalization layer. Đây là thí nghiệm mới với giả thuyết rõ, không sửa kết luận cũ sau khi đã xem kết quả.

## 14. Ví dụ ma trận ablation

### 14.1. Ma trận ba factor

Một full factorial 2×2×2:

| Config | Augmentation | Input normalization | Weight decay |
|---|---|---|---|
| C000 | Off | Off | 0 |
| C100 | On | Off | 0 |
| C010 | Off | On | 0 |
| C001 | Off | Off | 1e-4 |
| C110 | On | On | 0 |
| C101 | On | Off | 1e-4 |
| C011 | Off | On | 1e-4 |
| C111 | On | On | 1e-4 |

Nếu muốn đo BatchNorm thay vì input normalization, thay factor N thành “BatchNorm on/off” và giữ input preprocessing cố định. Không gộp cả hai vào một factor.

### 14.2. Mở rộng strength

Nếu factor có nhiều mức, ví dụ weight decay \(\{0,10^{-5},10^{-4},10^{-3}\}\), dùng multi-level factorial hoặc response-surface design. Không coi mọi mức là treatment nhị phân.

### 14.3. Randomization và run order

Không nhất thiết chạy mọi cấu hình theo thứ tự C000, C100, C010... Nếu hardware nhiệt độ, cluster load hoặc dataset cache thay đổi theo thời gian, randomize run order hoặc block theo ngày/device. Ghi device identity và run timestamp.

### 14.4. Blocking

Nếu nhiều GPU khác nhau về hiệu năng hoặc nhiều dataset shards khác nhau, block/stratify để treatment không bị gắn với một loại thiết bị/shard. Nếu không thể randomize hoàn toàn, ghi covariates và giới hạn kết luận.

## 15. Pipeline dữ liệu không rò rỉ

### 15.1. Split trước, fit sau

Chia train/validation/test trước khi fit scaler, tokenizer vocabulary tùy chỉnh, imputer hoặc feature selector. Các thống kê học từ dữ liệu phải fit trên train split rồi áp dụng nguyên trạng lên validation/test.

### 15.2. Augmentation chỉ trên training

Training dataset có stochastic transforms; validation/test dùng transforms xác định. Không tạo augmented validation examples rồi gộp vào validation metric chính, trừ khi đó là robustness benchmark riêng.

### 15.3. Chuỗi thời gian

Với forecasting, tính normalization statistics từ training window trong quá khứ. Không dùng mean/std toàn chuỗi nếu có dữ liệu tương lai. Window slicing phải giữ temporal order và tránh target leakage.

### 15.4. Nhóm và subject leakage

Nếu nhiều samples thuộc cùng người, video, recording hoặc device, split theo group. Random row split có thể khiến gần như cùng một subject xuất hiện ở train và test, làm metric lạc quan.

### 15.5. Graph leakage

Graph tasks có protocol riêng: transductive và inductive splits khác nhau. Feature normalization và neighborhood sampling cần tuân thủ split protocol; không để labels hoặc edges của test leak vào training nếu benchmark không cho phép.

## 16. Ví dụ PyTorch: cấu hình data pipeline

Ví dụ dùng ảnh RGB kích thước 32×32 để minh họa input augmentation và input normalization. Mean/std dưới đây là placeholders cần tính từ training split của dataset thực tế, không dùng trực tiếp cho mọi dataset.

### 16.1. Tạo transforms

~~~python
from torchvision import transforms

def build_image_transforms(
    augmentation: bool,
    normalization: bool,
    mean,
    std,
):
    train_ops = []
    if augmentation:
        train_ops.extend([
            transforms.RandomCrop(32, padding=4),
            transforms.RandomHorizontalFlip(p=0.5),
        ])

    train_ops.append(transforms.ToTensor())
    if normalization:
        train_ops.append(transforms.Normalize(mean, std))

    eval_ops = [transforms.ToTensor()]
    if normalization:
        eval_ops.append(transforms.Normalize(mean, std))

    return (
        transforms.Compose(train_ops),
        transforms.Compose(eval_ops),
    )
~~~

Validation và test phải dùng cùng deterministic preprocessing. Nếu input normalization là factor, treatment/control cần cùng augmentation policy trong từng matched comparison.

### 16.2. Tính mean/std từ training split

Có thể dùng một DataLoader chỉ có ToTensor, không augmentation, để tính thống kê channel trên training split. Cần tránh lấy validation/test data vào phép tính. Với dữ liệu lớn, có thể dùng online mean/variance hoặc thống kê được cung cấp bởi benchmark và ghi rõ nguồn.

## 17. PyTorch: cấu hình regularization có kiểm soát

### 17.1. Weight decay với AdamW

~~~python
import torch

def make_adamw(model, learning_rate, weight_decay):
    decay_params = []
    no_decay_params = []

    for name, parameter in model.named_parameters():
        if not parameter.requires_grad:
            continue

        # Common heuristic: skip biases and 1-D normalization parameters.
        if name.endswith(".bias") or parameter.ndim == 1:
            no_decay_params.append(parameter)
        else:
            decay_params.append(parameter)

    parameter_groups = [
        {"params": decay_params, "weight_decay": weight_decay},
        {"params": no_decay_params, "weight_decay": 0.0},
    ]
    return torch.optim.AdamW(
        parameter_groups,
        lr=learning_rate,
    )
~~~

Đây là quy tắc phổ biến nhưng không bắt buộc cho mọi kiến trúc. Embeddings, convolution kernels hoặc custom parameters có thể cần policy khác. Khi so sánh weight decay, giữ nguyên cách phân nhóm tham số giữa các run.

### 17.2. Dropout

Đặt dropout trong model factory để factor có thể bật/tắt mà không thay đổi các phần khác:

~~~python
import torch.nn as nn

def make_classifier(input_dim, hidden_dim, num_classes, dropout_p):
    return nn.Sequential(
        nn.Linear(input_dim, hidden_dim),
        nn.ReLU(),
        nn.Dropout(p=dropout_p),
        nn.Linear(hidden_dim, num_classes),
    )
~~~

Để đo dropout, dùng p=0 ở control và một mức đã định trước ở treatment. Không đồng thời thay hidden dimension hoặc learning rate.

## 18. PyTorch: tạo full factorial và quản lý seeds

### 18.1. Sinh ma trận cấu hình

~~~python
from dataclasses import dataclass
from itertools import product

@dataclass(frozen=True)
class ExperimentConfig:
    augmentation: bool
    input_normalization: bool
    weight_decay: float


def build_factorial_configs():
    configs = []
    for augmentation, normalization, regularized in product(
        (False, True),
        repeat=3,
    ):
        configs.append(
            ExperimentConfig(
                augmentation=augmentation,
                input_normalization=normalization,
                weight_decay=1e-4 if regularized else 0.0,
            )
        )
    return configs
~~~

Trong thiết kế này, factor regularization là một weight-decay setting cụ thể. Nếu muốn thử dropout hoặc label smoothing, tạo experiment family riêng hoặc thêm factor riêng vào factorial.

### 18.2. Seed utilities

~~~python
import random
import numpy as np
import torch

def set_experiment_seed(seed, deterministic=False):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    if deterministic:
        torch.use_deterministic_algorithms(True)
        torch.backends.cudnn.benchmark = False
    else:
        torch.use_deterministic_algorithms(False)
        torch.backends.cudnn.benchmark = True
~~~

Deterministic algorithms có thể không hỗ trợ một số operations và có thể làm chậm training. Ghi phiên bản CUDA/cuDNN, device và determinism flags. Không bật/tắt deterministic giữa các cấu hình trong cùng một comparison.

### 18.3. Lập lịch runs

~~~python
SEEDS = [11, 23, 37, 51, 79]

def build_run_manifest(configs, seeds):
    manifest = []
    for config_index, config in enumerate(configs):
        for seed in seeds:
            manifest.append({
                "config_id": f"C{config_index:03d}",
                "config": config,
                "seed": seed,
            })
    return manifest
~~~

Randomize thứ tự manifest trước khi chạy nếu có nguy cơ temporal/device confounding; giữ config ID và seed trong mọi log/checkpoint.

## 19. Lưu kết quả và tính paired effects

### 19.1. Ghi run metadata

~~~python
import json
from pathlib import Path
from dataclasses import asdict

def save_run_result(output_dir, config_id, config, seed, metrics, metadata):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    record = {
        "config_id": config_id,
        "config": asdict(config),
        "seed": seed,
        "metrics": metrics,
        "metadata": metadata,
    }
    file_path = output_path / f"{config_id}_seed_{seed}.json"
    file_path.write_text(
        json.dumps(record, indent=2),
        encoding="utf-8",
    )
    return file_path
~~~

Metadata nên gồm git commit, dataset/split hash, model config, optimizer, scheduler, effective batch size, training steps, preprocessing, library versions, hardware, start/end time và checkpoint rule.

### 19.2. Paired differences

~~~python
import numpy as np

def paired_effect(control_scores, treatment_scores):
    if len(control_scores) != len(treatment_scores):
        raise ValueError("paired arrays must have equal length")
    if len(control_scores) < 2:
        raise ValueError("need at least two paired runs to estimate variability")
    differences = (
        np.asarray(treatment_scores, dtype=float)
        - np.asarray(control_scores, dtype=float)
    )
    return {
        "n_pairs": int(differences.size),
        "mean_difference": float(differences.mean()),
        "std_difference": float(differences.std(ddof=1)),
        "differences": differences.tolist(),
    }
~~~

Hàm giả định thứ tự hai mảng đã được ghép theo cùng seed. Trong pipeline thực tế, join theo seed/config ID thay vì dựa vào thứ tự file.

### 19.3. Confidence interval bằng paired bootstrap

~~~python
import numpy as np

def paired_bootstrap_ci(
    differences,
    n_bootstrap=10000,
    confidence=0.95,
    seed=123,
):
    values = np.asarray(differences, dtype=float)
    if values.size < 2:
        raise ValueError("need at least two paired differences")

    rng = np.random.default_rng(seed)
    sampled_means = np.empty(n_bootstrap, dtype=float)
    for index in range(n_bootstrap):
        sample = rng.choice(values, size=values.size, replace=True)
        sampled_means[index] = sample.mean()

    alpha = 1.0 - confidence
    lower = np.quantile(sampled_means, alpha / 2)
    upper = np.quantile(sampled_means, 1 - alpha / 2)
    return float(lower), float(upper)
~~~

Bootstrap ở đây resample paired run differences, không resample từng prediction như thể mỗi prediction là một training run độc lập. Khi số seeds rất ít, bootstrap CI có thể không ổn định; hãy tăng repeats hoặc báo giới hạn.

## 20. Tính main effects và interactions từ factorial results

### 20.1. Data structure

Mỗi dòng kết quả cần có:

- augmentation: 0/1.
- normalization: 0/1.
- regularization: 0/1.
- seed.
- primary metric.

### 20.2. Main effect theo mean

~~~python
import pandas as pd

def factorial_main_effect(results, factor, metric):
    means = results.groupby(factor)[metric].mean()
    return float(means.loc[1] - means.loc[0])
~~~

Hàm trả main effect dạng chênh lệch mean ở mức 1 và 0, trung bình qua các factor còn lại. Cần xác nhận mọi cell có dữ liệu và cân bằng số seeds; nếu thiếu cell, contrast đơn giản này có thể không còn là ước lượng factorial cân bằng.

### 20.3. Interaction hai yếu tố

~~~python
import pandas as pd

def two_factor_interaction(
    results,
    factor_a,
    factor_b,
    metric,
):
    means = results.groupby([factor_a, factor_b])[metric].mean()
    return float(
        means.loc[(1, 1)]
        - means.loc[(1, 0)]
        - means.loc[(0, 1)]
        + means.loc[(0, 0)]
    )
~~~

Với ba factor, hàm trên lấy interaction trung bình qua factor thứ ba nếu dữ liệu cân bằng. Để ước lượng interaction có điều kiện theo R hoặc three-way interaction, phân tầng theo R hoặc fit mô hình có đầy đủ terms.

### 20.4. Factorial regression

Có thể fit mô hình tuyến tính:

\[
Y=\beta_0+\beta_A A+\beta_N N+\beta_R R
+\beta_{AN}AN+\beta_{AR}AR+\beta_{NR}NR
+\beta_{ANR}ANR+u_{\mathrm{seed}}+\epsilon.
\]

Với coding 0/1, hệ số diễn giải khác coding -1/+1. Nếu dùng seed như block/fixed effect, thêm seed indicators; nếu mô hình hóa random effect, cần phương pháp phù hợp và đủ số groups. Không xem mọi validation examples là independent replicates.

## 21. Đọc kết quả và tìm nguyên nhân

### 21.1. Train tốt hơn, validation không đổi

Có thể treatment cải thiện khả năng fit training data nhưng không cải thiện generalization. Xem generalization gap, augmentation validity và regularization strength.

### 21.2. Train giảm, validation tăng

Có thể augmentation hoặc regularization làm training task khó hơn nhưng cải thiện generalization. So sánh train metrics dưới cùng evaluation transform; train metrics đo trong lúc stochastic augmentation không tương đương clean train evaluation.

### 21.3. Cả train và validation giảm

Có thể treatment quá mạnh, preprocessing sai, normalization stats không phù hợp hoặc optimizer cần điều chỉnh. Kiểm tra pipeline và learning curves trước khi kết luận kỹ thuật không hữu ích.

### 21.4. Accuracy tăng nhưng calibration giảm

Có thể model tự tin hơn nhưng probability quality kém. Kiểm tra ECE/Brier score và threshold-dependent metrics.

### 21.5. Mean tăng nhưng variance tăng

Treatment có thể tạo lợi ích trung bình nhưng kém ổn định. Báo phân phối paired differences và failure rate, không chỉ mean.

### 21.6. Main effect nhỏ nhưng interaction lớn

Một kỹ thuật có thể không có tác động trung bình rõ rệt vì hữu ích ở một điều kiện và có hại ở điều kiện khác. Báo conditional effects và interaction CI.

### 21.7. Kết quả khác nhau theo subgroup

Kiểm tra data volume, label quality, domain shift, class imbalance và augmentation validity theo subgroup. Không gộp mọi nhóm thành một số trung bình nếu nhóm nhỏ có ý nghĩa nghiệp vụ.

## 22. Ví dụ diễn giải kết quả factorial

Giả sử accuracy trung bình qua năm seeds:

| A | N | R | Accuracy |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 82,0% |
| 1 | 0 | 0 | 84,0% |
| 0 | 1 | 0 | 85,0% |
| 0 | 0 | 1 | 83,0% |
| 1 | 1 | 0 | 90,0% |
| 1 | 0 | 1 | 85,0% |
| 0 | 1 | 1 | 86,0% |
| 1 | 1 | 1 | 91,0% |

Các số liệu chỉ minh họa cách tính, không phải benchmark thực tế.

### 22.1. Hiệu ứng augmentation khi N=0, R=0

\[
84,0-82,0=2,0
\]

điểm phần trăm.

### 22.2. Hiệu ứng augmentation khi N=1, R=0

\[
90,0-85,0=5,0
\]

điểm phần trăm.

### 22.3. Interaction A×N khi R=0

\[
(90-85)-(84-82)=3
\]

điểm phần trăm. Điều này cho thấy augmentation có lợi hơn khi input normalization bật trong điều kiện R=0.

### 22.4. Hiệu ứng regularization trong từng điều kiện

Khi A=0,N=0: \(83-82=1\) điểm. Khi A=1,N=1: \(91-90=1\) điểm. Hai điểm này gợi ý weight decay có tác động tương tự trong hai điều kiện, nhưng cần xem các cell còn lại và uncertainty trước khi kết luận không có interaction với R.

### 22.5. Điều chưa thể kết luận

Bảng mean chưa cho biết độ biến thiên giữa seeds, confidence intervals hoặc statistical significance. Cần xem dữ liệu từng run, paired differences và sample size.

## 23. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Bật nhiều kỹ thuật cùng lúc | Không tách được nguyên nhân | Dùng ablation/factorial |
| Chỉ dùng OFAT nhưng kết luận không có interaction | Bỏ sót phụ thuộc giữa factors | Chạy factorial hoặc follow-up |
| Thay batch size cùng BatchNorm | Confounding normalization effect | Giữ effective batch cố định |
| Tính mean/std trên toàn dataset | Data leakage | Fit statistics trên train split |
| Augment validation/test | Metric không phản ánh protocol chuẩn | Dùng deterministic eval transforms |
| Dùng cùng test set để tune | Optimistic bias | Tune bằng validation, test một lần |
| Chạy một seed | Không biết run variability | Lặp nhiều seeds |
| Đổi optimizer và weight decay cùng lúc | Không biết yếu tố nào gây khác biệt | Tách optimizer và decay experiments |
| Gộp dropout, label smoothing, weight decay | Không biết regularizer nào hiệu quả | Thử riêng hoặc factorial |
| Chỉ báo mean | Che variance và failure runs | Báo SD, CI và paired differences |
| Coi từng sample là training replicate | Pseudoreplication | Phân tích ở cấp run/seed |
| Chỉ nhìn accuracy tổng | Bỏ sót subgroup regression | Báo per-class/domain metrics |
| Chạy theo một thứ tự cố định trên shared hardware | Device/time confounding | Randomize hoặc block run order |
| Không ghi transform parameters | Không tái lập được augmentation | Lưu full config và seed policy |
| Dùng compute budget không công bằng | So sánh lệch | Định nghĩa steps/epochs/time budget |

## 24. Checklist thiết kế và báo cáo thí nghiệm

### Trước khi chạy

- [ ] Viết câu hỏi nghiên cứu và giả thuyết cụ thể.
- [ ] Xác định treatment/control và primary outcome.
- [ ] Định nghĩa augmentation, normalization và regularizer cụ thể.
- [ ] Phân biệt input normalization với normalization layer.
- [ ] Chọn OFAT, remove-one hoặc factorial design theo mục tiêu.
- [ ] Xác định interaction cần đo.
- [ ] Cố định dataset splits và group/time boundaries.
- [ ] Fit preprocessing statistics chỉ trên training data.
- [ ] Cố định model, optimizer, batch size và training budget.
- [ ] Định nghĩa hyperparameter tuning budget công bằng.
- [ ] Chọn seed list và số repeats.
- [ ] Chọn primary/secondary metrics và MPID.
- [ ] Định nghĩa statistical analysis trước khi xem kết quả.

### Trong khi chạy

- [ ] Ghi config ID, seed, commit, data split và environment.
- [ ] Lưu training/validation curves.
- [ ] Ghi wall-clock, steps, throughput và resource use.
- [ ] Kiểm tra augmentation có giữ nhãn.
- [ ] Kiểm tra normalization train/eval behavior.
- [ ] Ghi checkpoint selection rule.
- [ ] Theo dõi lỗi và run failures; không âm thầm bỏ run bất lợi.

### Sau khi chạy

- [ ] Tính mean và standard deviation qua runs.
- [ ] Tính paired differences theo seed.
- [ ] Báo confidence intervals và effect sizes.
- [ ] Phân tích main effects và interactions nếu thiết kế cho phép.
- [ ] Điều chỉnh multiple comparisons khi cần.
- [ ] Báo per-class/per-group metrics.
- [ ] So sánh chất lượng với compute, latency và memory.
- [ ] Nêu giới hạn, confounders và những effect chưa đo được.
- [ ] Giữ test set cho đánh giá cuối.
- [ ] Lưu manifest, configs, checkpoints và scripts để tái lập.

## 25. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Xác định confounding

Một thí nghiệm bật augmentation và đồng thời tăng batch size từ 32 lên 128. Accuracy tăng 2 điểm phần trăm. Vì sao chưa thể quy toàn bộ mức tăng cho augmentation?

### Bài 2 — OFAT

Baseline đạt 80%. Augmentation-only đạt 82%, normalization-only đạt 81%, regularization-only đạt 79%. Nêu điều OFAT cho biết và điều nó chưa thể cho biết.

### Bài 3 — Full factorial

Với ba factor nhị phân augmentation, normalization và regularization, cần bao nhiêu cấu hình trong full factorial? Nếu mỗi cấu hình chạy 4 seeds thì tổng số runs là bao nhiêu?

### Bài 4 — Interaction

Khi normalization tắt, augmentation làm accuracy tăng từ 80% lên 82%. Khi normalization bật, augmentation làm accuracy tăng từ 84% lên 89%. Tính interaction A×N bằng difference-in-differences.

### Bài 5 — Paired effect

Với ba matched seeds, baseline scores là [80, 82, 81], treatment scores là [82, 83, 84]. Tính paired differences và mean difference.

### Bài 6 — Data leakage

Một nhóm tính mean/std từ toàn bộ train + validation + test rồi chuẩn hóa trước khi training. Vì sao đây là leakage? Cách sửa?

### Bài 7 — Regularization

Một thí nghiệm bật weight decay, dropout và label smoothing cùng lúc. Kết quả validation tăng 1 điểm. Có thể kết luận kỹ thuật nào đóng góp không? Thiết kế follow-up thế nào?

### Bài 8 — Normalization

Một model dùng BatchNorm được đánh giá trong train mode. Vì sao metric có thể sai và cần làm gì?

### Bài 9 — Thống kê

Một cấu hình có mean accuracy cao hơn baseline 0,3 điểm nhưng CI của paired difference là [-0,4; 1,0]. Nêu cách diễn giải phù hợp và cần cân nhắc thêm yếu tố nào.

### Lời giải tự đối chiếu

**Bài 1.** Batch size là confounder vì ảnh hưởng gradient noise, BatchNorm statistics và optimization. Cần giữ batch size cố định khi so augmentation hoặc chạy factorial thêm batch size như một factor.

**Bài 2.** OFAT cho thấy các hiệu ứng riêng trong baseline: augmentation +2, normalization +1, regularization -1 điểm. Nó không đo interaction hoặc hiệu ứng khi kết hợp các kỹ thuật.

**Bài 3.** \(2^3=8\) cấu hình. Với 4 seeds, tổng cộng \(8\times4=32\) runs.

**Bài 4.** Hiệu ứng augmentation khi N=0 là \(82-80=2\). Khi N=1 là \(89-84=5\). Interaction \(=5-2=3\) điểm phần trăm.

**Bài 5.** Paired differences là [2, 1, 3]. Mean difference \(=(2+1+3)/3=2\) điểm.

**Bài 6.** Statistics đã sử dụng thông tin phân phối của validation/test, khiến quy trình preprocessing không còn độc lập với held-out data. Tính mean/std chỉ trên train split rồi áp dụng nguyên trạng cho validation/test.

**Bài 7.** Không thể tách đóng góp. Chạy từng regularizer riêng với các yếu tố khác cố định; nếu nghi có interaction, dùng factorial design cho các factor regularization.

**Bài 8.** BatchNorm tiếp tục dùng batch statistics và cập nhật running statistics; dropout cũng có thể còn hoạt động. Gọi model.eval() và dùng evaluation pipeline xác định.

**Bài 9.** Point estimate dương nhưng CI chứa 0 và cả hiệu ứng âm, nên bằng chứng chưa đủ để kết luận improvement ổn định. Cần thêm seeds/power, xem MPID, variance và chi phí.

**Ghi nhớ:** Muốn biết augmentation, normalization hoặc regularization thực sự đóng góp gì, phải định nghĩa chính xác treatment, giữ điều kiện so sánh nhất quán, lặp nhiều seeds và phân tích paired effects. OFAT hữu ích để sàng lọc nhưng không đo interaction; full factorial cho phép tách main effects và interactions trong phạm vi thiết kế. Luôn fit preprocessing trên train split, giữ validation/test sạch, báo uncertainty và chi phí cùng chất lượng. Một kết luận tốt phải nêu rõ **kỹ thuật nào có tác động, trong điều kiện nào, với mức bất định bao nhiêu và giới hạn nào chưa được kiểm tra**.
