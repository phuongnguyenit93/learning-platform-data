# Kiểm tra shortcut learning và đặc trưng gây nhiễu

> **Học phần:** **AI_DEEP_LEARNING** — chương **Giải thích mô hình**. Một mô hình có thể đạt độ chính xác cao nhờ học các dấu hiệu dễ khai thác trong tập huấn luyện, dù những dấu hiệu đó không phản ánh quy luật cần dự đoán. Hiện tượng này thường được gọi là shortcut learning: mô hình dựa vào nền ảnh, watermark, thiết bị thu thập, nguồn dữ liệu, độ dài văn bản, tiếng ồn nền hoặc một biến tương quan tình cờ với nhãn. Khi môi trường thay đổi, shortcut biến mất hoặc đảo chiều và chất lượng mô hình suy giảm. Bài học trình bày cách nhận diện đặc trưng gây nhiễu, phân biệt tương quan với quan hệ ổn định, thiết kế split theo nhóm/môi trường, thực hiện ablation và kiểm tra phản thực, đánh giá worst-group/OOD, rồi chọn biện pháp giảm shortcut phù hợp với dữ liệu ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa shortcut learning, spurious correlation, nuisance feature và confounding.
2. Phân biệt tín hiệu liên quan đến mục tiêu với dấu hiệu chỉ tương quan trong tập train.
3. Giải thích vì sao ERM có thể ưu tiên đặc trưng dễ học nhưng không bền vững.
4. Nhận diện shortcut trong ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
5. Phân tích quan hệ giữa nhãn, đặc trưng mục tiêu, đặc trưng gây nhiễu và môi trường thu thập.
6. Thiết kế train/validation/test split theo group, source, time hoặc environment.
7. Kiểm tra shortcut bằng metadata audit, probe, ablation, occlusion và counterfactual tests.
8. Phân biệt feature attribution với bằng chứng nhân quả.
9. Đánh giá hiệu suất IID, OOD, subgroup và worst-group.
10. Đo độ phụ thuộc vào shortcut và độ nhạy khi thay đổi nuisance factors.
11. Áp dụng data balancing, augmentation, reweighting, group DRO và invariant learning có kiểm soát.
12. Viết các hàm Python để tính group metrics, kiểm tra metadata và đánh giá can thiệp.
13. Xây dựng quy trình kiểm tra lại sau khi thay đổi dữ liệu hoặc mô hình.
14. Trình bày giới hạn và trade-off của từng biện pháp khắc phục.

## 2. Shortcut learning là gì?

### 2.1. Định nghĩa

Shortcut learning xảy ra khi mô hình đạt hiệu suất tốt bằng cách khai thác một quy luật dễ nhận biết trong dữ liệu huấn luyện nhưng quy luật đó không phải tín hiệu cần thiết hoặc không ổn định đối với mục tiêu triển khai.

Ví dụ:
- Bộ phân loại chim dựa vào nền nước để dự đoán vịt và nền cây để dự đoán chim sẻ.
- Mô hình chẩn đoán ảnh X-quang dựa vào ký hiệu bệnh viện hoặc viền máy chụp liên quan với nhãn.
- Mô hình phân loại văn bản dựa vào tên nguồn, template hoặc cụm từ của người gán nhãn.
- Mô hình nhận dạng âm thanh dựa vào tiếng quạt của phòng thu thay vì nội dung âm thanh chính.
- Mô hình dự báo chuỗi thời gian dựa vào mã thiết bị hoặc dấu hiệu sau sự kiện thay vì tín hiệu trước thời điểm dự báo.
- Mô hình đồ thị dựa vào node degree hoặc graph size vì các thuộc tính này vô tình tương quan với nhãn.

Shortcut không nhất thiết là một lỗi lập trình. Nó thường xuất hiện khi dữ liệu có tương quan thật trong một môi trường, nhưng tương quan đó không ổn định khi chuyển sang môi trường khác.

### 2.2. Spurious correlation

Spurious correlation là tương quan thống kê giữa một đặc trưng và nhãn không đại diện cho quan hệ mục tiêu ổn định. Nó có thể xuất hiện do:
- cách lấy mẫu;
- quy trình gán nhãn;
- nguồn dữ liệu;
- thiết bị hoặc người thu thập;
- thời điểm;
- selection bias;
- một biến thứ ba;
- trùng lặp hoặc leakage.

Một tương quan có thể rất mạnh trên train và validation IID nhưng biến mất trên test từ bệnh viện, camera, mùa hoặc nhóm người dùng khác.

### 2.3. Nuisance feature

Nuisance feature là biến thể hoặc yếu tố ảnh hưởng tới dữ liệu quan sát nhưng không phải yếu tố mục tiêu cần mô hình dựa vào trong tác vụ đã xác định.

Ví dụ:
- ánh sáng thay đổi khi nhận dạng vật thể;
- micro khác nhau khi nhận dạng từ;
- font hoặc template khi phân loại nội dung;
- độ lệch cảm biến khi dự báo;
- node ordering khi phân loại đồ thị.

Không phải mọi nuisance feature đều phải bị loại bỏ. Một số biến môi trường có thể cần thiết để đạt hiệu suất thực tế. Câu hỏi là liệu mô hình có phụ thuộc quá mức vào biến đó, và biến đó có ổn định trong môi trường triển khai hay không.

### 2.4. Confounding và shortcut có liên quan nhưng không đồng nghĩa

Confounder là biến có quan hệ nhân quả với cả biến giải thích và kết quả trong một mô hình nhân quả thích hợp. Shortcut là cách mô hình khai thác một tín hiệu dự đoán dễ nhưng có thể không bền vững.

Ví dụ ảnh y tế:
- bệnh viện có thiết bị chụp riêng;
- bệnh viện tiếp nhận nhóm bệnh nhân khác nhau;
- nhãn bệnh cũng khác prevalence giữa bệnh viện;
- watermark hoặc viền ảnh giúp mô hình suy ra bệnh viện.

Hospital/site có thể là confounder trong một causal model tùy cấu trúc sinh dữ liệu. Watermark là proxy của site và có thể trở thành shortcut. Không thể kết luận quan hệ nhân quả chỉ từ correlation hoặc saliency map; cần hiểu quy trình tạo dữ liệu và thiết kế can thiệp phù hợp.

## 3. Vì sao mô hình học shortcut?

### 3.1. Empirical risk minimization

ERM tối ưu loss trung bình trên phân phối train:

\[
\theta^*=
\arg\min_\theta
\mathbb E_{(x,y)\sim P_{\mathrm{train}}}
[\mathcal L(f_\theta(x),y)].
\]

Nếu một dấu hiệu dễ học dự đoán nhãn tốt trên train, ERM có thể tận dụng dấu hiệu đó. ERM không tự biết đặc trưng nào là quan hệ nhân quả hoặc sẽ ổn định trong môi trường tương lai.

Một shortcut có thể cần ít dữ liệu hơn hoặc dễ tối ưu hơn tín hiệu mục tiêu. Vì vậy, ngay cả khi mô hình có đủ capacity để học cả hai, gradient descent có thể học shortcut trước và đạt loss thấp mà không cần xây dựng biểu diễn mong muốn.

### 3.2. Tương quan trong tập train

Giả sử:
- Y: nhãn loài chim;
- C: đặc trưng của con chim;
- B: nền ảnh;
- E: môi trường thu thập.

Trong train, ảnh vịt thường chụp trên mặt nước và ảnh chim sẻ thường chụp trên cành cây. Mô hình có thể dùng B để dự đoán Y vì B tương quan mạnh với Y.

Khi test ở môi trường khác, vịt được chụp trên bãi cỏ và chim sẻ trên nền nước. Quan hệ B-Y đảo hoặc yếu đi; mô hình dựa vào nền bị sai.

### 3.3. Minh họa quan hệ dữ liệu

~~~text
Environment / data collection process
             |                 |
             v                 v
      Background B        Target label Y
             |                 ^
             v                 |
       Observed image X <--- Object feature C
             |
             v
       Neural network
             |
             v
       Prediction Y_hat
~~~

Sơ đồ này là một mô hình khái niệm đơn giản: môi trường có thể ảnh hưởng cả nền và phân phối nhãn; ảnh chứa cả object feature lẫn background. Mô hình có thể dùng bất kỳ tín hiệu dự đoán được nào trong X. Cấu trúc nhân quả thực tế cần được xác định theo quy trình thu thập cụ thể.

### 3.4. Shortcut có thể đến từ pipeline

Các nguồn shortcut thường gặp:
- resize/crop khác nhau giữa class;
- augmentation chỉ bật ở một split;
- padding hoặc tokenization khác nhau;
- file name chứa class label;
- thứ tự mẫu hoặc batch correlated với nhãn;
- dữ liệu tổng hợp có watermark;
- ảnh duplicate giữa train và test;
- timestamp sau sự kiện lọt vào feature;
- target encoding hoặc normalization fit trên toàn bộ dataset.

Một số trường hợp là data leakage trực tiếp; một số là shortcut correlation. Cần phân biệt để chọn cách sửa.

## 4. Các dạng shortcut theo modality

### 4.1. Ảnh và video

Shortcut có thể là:
- background, texture hoặc màu nền;
- watermark, logo, scale marker;
- viền ảnh, góc crop hoặc độ phân giải;
- camera/site identity;
- ánh sáng, mùa, thời tiết;
- người hoặc vật thể phụ thường đi kèm nhãn;
- video compression hoặc frame rate;
- vùng annotation hoặc bounding-box artifacts.

Ví dụ: mô hình nhận diện bò dựa vào đồng cỏ, hoặc nhận diện bệnh dựa vào marker của máy chụp.

### 4.2. Âm thanh và tiếng nói

Shortcut có thể là:
- noise floor của phòng thu;
- microphone hoặc codec;
- speaker identity;
- accent hoặc channel;
- silence duration;
- clipping artifacts;
- âm thanh nền tương quan với class;
- đoạn đầu/cuối file do quy trình cắt.

Ví dụ: mô hình nhận diện tiếng còi xe trong dataset chỉ có tiếng còi ghi bằng một điện thoại, còn negative examples được ghi bằng micro khác. Mô hình có thể phân biệt thiết bị thay vì âm còi.

### 4.3. Văn bản và ngôn ngữ

Shortcut có thể là:
- tên nguồn, tên người viết hoặc template;
- cụm từ chỉ thị nhãn do annotator thêm;
- độ dài câu;
- punctuation, HTML tags hoặc boilerplate;
- keyword xuất hiện trong câu trả lời nhưng không phải nội dung cần hiểu;
- thứ tự câu hoặc document position;
- token đặc biệt của một domain.

Ví dụ: mô hình dự đoán review tiêu cực dựa vào cụm “verified purchase” do cụm này chỉ xuất hiện trong một nguồn có nhiều review tiêu cực.

### 4.4. Chuỗi thời gian

Shortcut có thể là:
- timestamp tuyệt đối;
- ID thiết bị hoặc sensor channel;
- drift theo ngày;
- giá trị sau thời điểm dự báo;
- padding pattern;
- missingness pattern;
- seasonality tương quan với nhãn trong một giai đoạn;
- target leakage qua rolling window.

Ví dụ: mô hình dự báo lỗi máy dùng sensor value được ghi sau khi lỗi đã xảy ra hoặc dựa vào mã thiết bị chỉ xuất hiện trong nhóm lỗi.

### 4.5. Đồ thị

Shortcut có thể là:
- node degree;
- graph size;
- node ordering;
- identifier hoặc index;
- subgraph motif do generator tạo;
- train/test graph source;
- label-dependent preprocessing.

Ví dụ: graph generator vô tình tạo graph nhiều node cho class 1 và graph ít node cho class 0. Model đạt accuracy cao bằng cách đếm node thay vì học cấu trúc quan hệ mục tiêu.

### 4.6. Multimodal shortcuts

Trong mô hình đa phương thức, một modality có thể làm shortcut cho modality khác:
- caption chứa trực tiếp đáp án của VQA;
- audio channel cho biết speaker class;
- metadata cho biết source label;
- text transcript được tạo sau sự kiện lọt vào forecast;
- image watermark dự đoán nhãn trong khi nội dung text không liên quan.

Cần đánh giá từng modality riêng, từng modality pair và các trường hợp modality missing.

## 5. Xác định đặc trưng mục tiêu và đặc trưng gây nhiễu

### 5.1. Bắt đầu từ định nghĩa tác vụ

Trước khi tìm shortcut, hãy xác định:
- mô hình cần dự đoán điều gì;
- dự đoán tại thời điểm nào;
- thông tin nào có sẵn tại inference;
- môi trường triển khai dự kiến;
- nhóm dữ liệu nào quan trọng;
- feature nào được phép sử dụng theo nghiệp vụ.

Một biến có thể là nuisance trong tác vụ này nhưng là tín hiệu mục tiêu trong tác vụ khác. Ví dụ timestamp không nên dự báo lỗi nếu chỉ là proxy của lịch bảo trì trong một dataset, nhưng timestamp có thể hợp lệ nếu tác vụ là dự báo mùa vụ và triển khai có cùng lịch.

### 5.2. Xây dựng feature hypothesis

Lập bảng giả thuyết:

| Feature/hypothesis | Vì sao có thể là shortcut? | Cách kiểm tra |
| --- | --- | --- |
| Background | Tương quan với class do cách thu thập | Background-only probe, swap |
| Watermark/site | Proxy cho nguồn/label prevalence | Crop/remove marker, site split |
| Speaker ID | Correlated với nhãn cảm xúc | Speaker-held-out evaluation |
| Text length | Khác nhau giữa nhãn do template | Length-only baseline |
| Timestamp | Có thể mã hóa thời điểm sau target | Temporal audit |
| Device ID | Proxy cho sensor drift hoặc label source | Device-held-out split |
| Graph size | Generator tạo size theo class | Size-only baseline |

Không cần khẳng định trước feature chắc chắn là shortcut. Đây là giả thuyết cần kiểm tra.

### 5.3. Metadata audit

Kiểm tra phân phối:
- label theo source/site/device;
- label theo time period;
- label theo annotator;
- label theo background category;
- label theo sequence length;
- label theo graph size;
- missingness theo class.

Nếu metadata dự đoán nhãn rất tốt, đó là tín hiệu cần điều tra. Tuy nhiên, metadata predictive không tự chứng minh mô hình chính đang dùng metadata; cần probe/ablation trên model input hoặc can thiệp.

### 5.4. Baseline chỉ dùng nuisance feature

Huấn luyện một baseline đơn giản chỉ nhận:
- background descriptor;
- source ID;
- image border;
- file length;
- timestamp;
- graph size.

Nếu baseline này đạt điểm cao, dataset có thể chứa shortcut mạnh. Nhưng kết quả cần được diễn giải theo split phù hợp: random split có thể cho phép source ID dự đoán nhãn, còn source-held-out split có thể loại bỏ mối liên hệ đó.

### 5.5. Feature probe

Một probe đơn giản kiểm tra feature có mang thông tin về nhãn hoặc environment không. Có thể:
- train linear classifier trên embedding;
- dự đoán source/site từ representation;
- dự đoán label từ nuisance metadata;
- kiểm tra representation có giữ thông tin domain quá mạnh hay không.

Probe chỉ đo khả năng giải mã thông tin từ representation; nó không chứng minh downstream model dùng feature đó như nguyên nhân duy nhất.

## 6. Thiết kế split để phát hiện shortcut

### 6.1. Random IID split

Random split thường giữ phân phối gần giống train và test. Nó hữu ích để đo interpolation trong cùng nguồn dữ liệu, nhưng có thể che shortcut nếu correlation tồn tại ở cả hai split.

### 6.2. Group split

Chia theo đơn vị có tương quan:
- patient;
- speaker;
- user;
- recording;
- camera;
- hospital;
- device;
- geographic site;
- graph source.

Không để cùng một group xuất hiện ở train và test nếu mục tiêu là tổng quát hóa sang group mới.

### 6.3. Environment-held-out split

Tạo train/validation/test từ các môi trường khác nhau:
- train: camera A, B;
- validation: camera C;
- test: camera D hoặc site mới.

Một environment có thể được định nghĩa bởi domain, device, time period, background, source hoặc acquisition protocol. Phải mô tả rõ environment taxonomy.

### 6.4. Temporal split

Với time series hoặc dữ liệu cập nhật theo thời gian:
- train dùng giai đoạn cũ;
- validation dùng giai đoạn kế tiếp;
- test dùng giai đoạn mới hơn.

Dùng temporal split để phát hiện shortcut theo lịch, mùa vụ hoặc hệ thống logging. Tất cả feature phải được giới hạn theo thời điểm dự báo; không dùng dữ liệu tương lai.

### 6.5. Compositional split

Giữ lại các tổ hợp feature chưa thấy:
- object + background;
- device + operating condition;
- speaker + topic;
- entity + relation type.

Ví dụ train thấy vịt trên nước và chim sẻ trên cây; test thấy vịt trên cây và chim sẻ trên nước. Compositional split kiểm tra model có kết hợp được các thành phần thay vì ghi nhớ cặp thường gặp hay không.

### 6.6. Không chỉ một OOD split

Một test environment đơn lẻ có thể quá dễ hoặc quá khó. Nên có:
- nhiều held-out groups;
- nhiều time windows;
- nhiều environment seeds;
- IID test;
- challenge set theo shortcut hypothesis.

Báo hiệu suất riêng từng environment, không chỉ average gộp.

## 7. Các phép kiểm tra shortcut

### 7.1. Nuisance-only baseline

Huấn luyện model chỉ dùng feature nghi ngờ. Nếu score cao, dataset có thể cho phép dự đoán bằng shortcut.

Ví dụ:
- classifier chỉ dùng background crop;
- classifier chỉ dùng source ID;
- text classifier chỉ dùng length và punctuation;
- time-series classifier chỉ dùng timestamp/device ID;
- graph classifier chỉ dùng node count.

### 7.2. Target-only hoặc foreground-only baseline

Nếu có thể tách object/foreground:
- huấn luyện trên foreground;
- huấn luyện trên background;
- so sánh với ảnh gốc.

Nếu background-only model đạt gần model đầy đủ, cần điều tra. Nếu foreground-only giảm mạnh, có thể mask/crop đã loại mất context hữu ích hoặc làm hỏng object; không nên kết luận chỉ từ một ablation.

### 7.3. Ablation khi inference

Che hoặc thay feature nghi ngờ ở inference:
- xóa watermark;
- blur background;
- mask metadata;
- thay noise nền;
- bỏ timestamp;
- shuffle nuisance channel;
- loại node attributes không mục tiêu.

Đo thay đổi logits, confidence và task metric. Đây là test sensitivity, không phải causal proof vì can thiệp có thể tạo input ngoài phân phối.

### 7.4. Ablation bằng retraining

Huấn luyện lại model sau khi loại feature/nguồn shortcut. So với chỉ che feature ở inference:
- inference ablation đo phụ thuộc của model hiện tại;
- retraining ablation đo khả năng học khi feature đó không còn sẵn.

Hai kết quả trả lời câu hỏi khác nhau. Nếu retraining model từ đầu với data khác, cần giữ compute, seed policy và model capacity hợp lý.

### 7.5. Counterfactual test

Tạo cặp input chỉ thay nuisance factor trong khi giữ nội dung mục tiêu càng ổn định càng tốt.

Ví dụ:
- cùng một con chim, thay nền nước thành nền cây;
- cùng một câu nói, thêm noise phòng thu khác;
- cùng một đoạn văn, đổi template nguồn;
- cùng một chuỗi tín hiệu, thay device offset;
- cùng một graph, đổi node ordering mà không đổi cấu trúc.

Đo:
- thay đổi predicted class;
- thay đổi probability;
- logit difference;
- consistency rate;
- task metric trên bộ counterfactual.

Counterfactual chỉ hợp lệ nếu phép biến đổi giữ nguyên nhãn theo định nghĩa tác vụ. Nếu thay nền làm thay đổi ngữ cảnh thật của nhãn, phép thử không còn là counterfactual phù hợp.

### 7.6. Occlusion và perturbation

Occlusion che một vùng hoặc thành phần, perturbation thay đổi một feature theo cách kiểm soát. Có thể đo độ nhạy:

\[
\Delta(x,\tilde x)=
d(f(x),f(\tilde x)),
\]

trong đó d có thể là logit distance, probability distance hoặc thay đổi decision.

Nên thử nhiều mức perturbation và kiểm tra input quality. Một phép che bất thường có thể khiến model phản ứng vì artifact mới chứ không phải vì feature bị loại.

### 7.7. Saliency và attribution

Gradient saliency, Integrated Gradients, Grad-CAM hoặc occlusion maps có thể gợi ý vùng input ảnh hưởng tới output.

Tuy nhiên:
- attribution có thể không ổn định;
- saliency có thể phản ánh gradient local;
- heatmap không chứng minh feature là nguyên nhân;
- vùng nổi bật có thể tương quan với shortcut lẫn target;
- một mô hình có thể dùng feature không nổi bật trên heatmap.

Dùng attribution để tạo giả thuyết, sau đó xác minh bằng intervention, ablation và held-out environments.

## 8. Đo độ phụ thuộc vào shortcut

### 8.1. Performance gap giữa IID và OOD

Với metric cao hơn tốt hơn:

\[
Gap_{\mathrm{OOD}}=
M_{\mathrm{IID}}-M_{\mathrm{OOD}}.
\]

Gap lớn gợi ý mô hình không bền vững khi môi trường thay đổi. Nhưng OOD có thể khác cả độ khó, label quality và prevalence; cần báo những khác biệt này.

### 8.2. Worst-group accuracy

Nếu có G nhóm:

\[
M_{\mathrm{worst}}=\min_{g\in\{1,\ldots,G\}}M_g.
\]

Worst-group metric cho thấy nhóm nào đang chịu chất lượng thấp nhất. Với classification mất cân bằng, nên báo cả group support để tránh một nhóm rất nhỏ chi phối kết luận mà không có uncertainty.

### 8.3. Group gap

\[
Gap_{\mathrm{group}}=
\max_g M_g-\min_g M_g.
\]

Group gap cao có thể cho thấy mô hình không đồng đều. Cần xác định nhóm theo domain/shortcut hypothesis và kiểm tra các nhóm có đủ mẫu.

### 8.4. Counterfactual consistency

Với cặp counterfactual \((x_i,\tilde x_i)\) giữ nhãn không đổi, consistency rate:

\[
CR=
\frac{1}{N}
\sum_i
\mathbb 1[
\hat y(x_i)=\hat y(\tilde x_i)
].
\]

Có thể bổ sung mean probability/logit shift. Consistency cao không đủ chứng minh đúng: model có thể nhất quán nhưng dự đoán sai cả hai.

### 8.5. Nuisance sensitivity

Một metric đơn giản là mức thay đổi output khi can thiệp nuisance:

\[
S_{\mathrm{nuisance}}=
\frac{1}{N}\sum_i
d(f(x_i),f(\tilde x_i)).
\]

Chọn d theo mục tiêu:
- absolute probability difference;
- KL divergence;
- logit L2 distance;
- change in predicted class.

Không so sensitivity giữa các model nếu input perturbations khác mức hoặc khác chất lượng.

### 8.6. Coverage và uncertainty

Với từng group/environment, báo:
- sample count;
- class support;
- confidence interval;
- accuracy/F1/AUROC;
- calibration metrics;
- failure examples.

Một OOD score thấp trên group có vài mẫu không đáng tin bằng một ước lượng trên group lớn. Báo uncertainty để tránh diễn giải quá mức.

## 9. Biện pháp giảm shortcut

### 9.1. Sửa nguồn dữ liệu

Thường là bước có tác động bền vững:
- thu thập thêm ví dụ đa dạng về background/site/device;
- cân bằng class trong từng environment khi phù hợp;
- loại watermark hoặc metadata không hợp lệ;
- chuẩn hóa acquisition protocol;
- kiểm tra annotation artifacts;
- loại duplicate và leakage;
- ghi provenance.

Không xóa nuisance feature một cách máy móc nếu feature đó cần thiết trong production hoặc có ý nghĩa nghiệp vụ.

### 9.2. Data augmentation

Augmentation có thể làm yếu tương quan shortcut:
- background randomization hoặc replacement;
- color/texture augmentation;
- noise/channel augmentation cho audio;
- paraphrasing/template variation cho text;
- time warping hoặc amplitude scaling cho time series;
- node permutation và feature masking cho graph.

Augmentation phải giữ nhãn hợp lệ. Ví dụ time reversal có thể làm thay đổi ý nghĩa một chuỗi có quan hệ nhân quả; thay background có thể làm thay đổi class nếu background là một phần định nghĩa nhãn.

### 9.3. Balanced sampling

Lấy batch có đại diện từ nhiều groups/environments giúp model không chỉ học một tương quan chiếm đa số. Có thể cân bằng:
- class;
- source;
- group;
- class × environment.

Cân bằng quá mức có thể làm phân phối train xa production. Cần đánh giá cả prevalence-weighted và worst-group metrics.

### 9.4. Reweighting

Gán trọng số mẫu để tăng đóng góp của nhóm hiếm hoặc nhóm có loss cao:

\[
\mathcal L=
\frac{1}{N}\sum_{i=1}^{N}w_i
\mathcal L(f_\theta(x_i),y_i).
\]

Weights cần được xác định bằng train data hoặc protocol được công bố. Trọng số cực lớn có thể làm gradient noisy và overfit nhóm nhỏ.

### 9.5. Group Distributionally Robust Optimization

Group DRO tối ưu loss của nhóm xấu nhất thay vì chỉ trung bình:

\[
\min_\theta \max_{q\in\Delta_G}
\sum_{g=1}^{G}q_g L_g(\theta),
\]

trong đó \(\Delta_G\) là simplex phân phối trọng số trên groups.

Cách này có thể cải thiện worst-group performance khi groups được định nghĩa đúng và có đủ support. Nó không tự phát hiện nhóm ẩn, và có thể overfit nhóm nhỏ/noisy nếu không regularize hoặc theo dõi validation.

### 9.6. Invariant Risk Minimization và invariant representation

Invariant learning tìm biểu diễn hoặc predictor có quan hệ ổn định qua nhiều environments. Ý tưởng là đặc trưng mục tiêu có thể giữ predictive relation trong khi shortcut thay đổi giữa môi trường.

Hạn chế:
- cần nhiều environments có biến thiên phù hợp;
- environment labels có thể sai hoặc thiếu;
- giả định invariance có thể không đúng;
- thuật toán có thể khó tối ưu;
- invariant representation vẫn có thể loại bỏ tín hiệu hữu ích.

Không xem IRM hoặc domain adversarial training là bảo đảm causal discovery.

### 9.7. Domain adversarial learning

Một domain classifier cố dự đoán environment từ representation. Encoder được huấn luyện để làm khó domain classifier trong khi vẫn giữ task performance.

Mục tiêu là giảm domain-specific information. Tuy nhiên, domain information có thể chứa tín hiệu cần thiết cho task; loại bỏ toàn bộ domain signal có thể làm giảm hiệu suất hoặc fairness.

### 9.8. Feature disentanglement và modularity

Có thể tách:
- content representation;
- style/background representation;
- environment/domain representation.

Sau đó chỉ dùng phần phù hợp cho task hoặc điều kiện hóa rõ ràng theo domain. Disentanglement không tự đảm bảo các latent factor tương ứng với causal factors; cần kiểm tra bằng intervention và domain tests.

### 9.9. Model architecture

Một số lựa chọn:
- attention/pooling tập trung vào vùng object;
- separate encoders cho content và metadata;
- domain-specific normalization;
- adapters theo environment;
- invariant feature heads;
- graph positional encoding invariant với node permutation.

Kiến trúc có thể giảm một số shortcut nhưng không thay thế dữ liệu đa dạng và protocol đánh giá OOD.

## 10. Ví dụ xuyên suốt: phân loại chim và nền ảnh

### 10.1. Giả thuyết

Dataset có hai class:
- duck;
- sparrow.

Trong train:
- 90% duck xuất hiện trên water background;
- 90% sparrow xuất hiện trên tree background.

Mô hình có thể đạt accuracy cao bằng background. Test IID giữ nguyên tỷ lệ này; test counterfactual hoán đổi background.

### 10.2. Ma trận phân phối giả định

| Class | Water | Tree | Total |
| --- | ---: | ---: | ---: |
| Duck | 900 | 100 | 1.000 |
| Sparrow | 100 | 900 | 1.000 |

Trong train, background dự đoán class với độ chính xác 90% nếu dùng rule:
- water → duck;
- tree → sparrow.

Đây là một shortcut mạnh. Tín hiệu hình thái của chim vẫn có thể hiện diện, nhưng model không buộc phải học nó để đạt train accuracy cao.

### 10.3. Counterfactual evaluation

Tạo các cặp:
- cùng ảnh duck, thay water thành tree;
- cùng ảnh sparrow, thay tree thành water.

Nếu prediction đổi theo background trong khi object và nhãn được giữ nguyên, đó là bằng chứng mô hình nhạy với nuisance factor.

Cần kiểm tra ảnh composite có tự nhiên và giữ nhãn. Nếu viền ghép ảnh hoặc texture bất thường tạo artifact mới, kết quả có thể phản ánh artifact của phép biến đổi.

### 10.4. Environment split

Có thể tạo:
- train: correlation dương giữa species và background;
- validation: correlation yếu;
- test: correlation đảo chiều.

Đây là kiểm tra mạnh hơn random split. Báo metric theo từng environment và class.

### 10.5. Các can thiệp

So sánh:
1. ERM trên dữ liệu gốc;
2. balanced background sampling;
3. background augmentation;
4. foreground-focused model;
5. group DRO theo class × background;
6. test trên background mới.

Không chỉ báo average accuracy. Cần báo worst-group accuracy, class-wise performance và counterfactual consistency.

## 11. Ví dụ Python: group metrics và shortcut audit

### 11.1. Group-wise metrics

~~~python
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score


def group_classification_metrics(
    y_true,
    y_pred,
    groups,
    min_group_size=1,
):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    groups = np.asarray(groups)

    if not (len(y_true) == len(y_pred) == len(groups)):
        raise ValueError("Inputs must have equal length")

    frame = pd.DataFrame({
        "y_true": y_true,
        "y_pred": y_pred,
        "group": groups,
    })

    rows = []
    for group, subset in frame.groupby("group", dropna=False):
        if len(subset) < min_group_size:
            continue

        rows.append({
            "group": group,
            "count": len(subset),
            "accuracy": accuracy_score(
                subset["y_true"], subset["y_pred"]
            ),
            "macro_f1": f1_score(
                subset["y_true"],
                subset["y_pred"],
                average="macro",
                zero_division=0,
            ),
        })

    result = pd.DataFrame(rows)
    if result.empty:
        return {
            "per_group": result,
            "worst_group_accuracy": float("nan"),
            "group_accuracy_gap": float("nan"),
        }

    return {
        "per_group": result,
        "worst_group_accuracy": float(result["accuracy"].min()),
        "group_accuracy_gap": float(
            result["accuracy"].max() - result["accuracy"].min()
        ),
    }
~~~

Dùng group như hospital, camera, background category hoặc time period. Group definitions phải được xác định trước; nếu group nhỏ bị loại bởi min_group_size, hãy báo rõ số lượng bị loại.

### 11.2. Nuisance-only baseline

Nếu có một bảng metadata với các biến nghi ngờ, hãy thử dự đoán nhãn chỉ từ những biến đó. Ví dụ với scikit-learn:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression


def build_nuisance_probe(categorical_columns, numeric_columns):
    categorical_pipe = make_pipeline(
        SimpleImputer(strategy="most_frequent"),
        OneHotEncoder(handle_unknown="ignore"),
    )
    numeric_pipe = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
    )

    preprocessing = ColumnTransformer([
        ("categorical", categorical_pipe, categorical_columns),
        ("numeric", numeric_pipe, numeric_columns),
    ])

    return make_pipeline(
        preprocessing,
        LogisticRegression(max_iter=1000),
    )


# Fit on training metadata only, evaluate on held-out groups:
# probe = build_nuisance_probe(
#     categorical_columns=["site_id", "camera_id"],
#     numeric_columns=["image_width", "image_height"],
# )
# probe.fit(train_metadata, y_train)
# nuisance_predictions = probe.predict(test_metadata)
~~~

Probe phải dùng cùng group/time split với mô hình chính. Nếu random split cho score cao nhưng site-held-out split giảm mạnh, site ID có thể là proxy cho nhãn trong môi trường train.

### 11.3. Counterfactual consistency

~~~python
def counterfactual_consistency(
    original_predictions,
    counterfactual_predictions,
):
    original = np.asarray(original_predictions)
    changed = np.asarray(counterfactual_predictions)

    if original.shape != changed.shape:
        raise ValueError("Prediction arrays must have the same shape")
    if original.size == 0:
        raise ValueError("Need at least one counterfactual pair")

    return float(np.mean(original == changed))


def mean_probability_shift(
    original_probabilities,
    counterfactual_probabilities,
):
    original = np.asarray(original_probabilities, dtype=float)
    changed = np.asarray(counterfactual_probabilities, dtype=float)

    if original.shape != changed.shape:
        raise ValueError("Probability arrays must have the same shape")
    if original.size == 0:
        raise ValueError("Need at least one counterfactual pair")
    if not (
        np.isfinite(original).all()
        and np.isfinite(changed).all()
    ):
        raise ValueError("Probabilities must be finite")

    return float(np.abs(original - changed).mean())
~~~

Consistency đo việc class có giữ nguyên khi can thiệp nuisance hay không. Nên báo cùng accuracy trên original và counterfactual inputs; consistency cao nhưng cả hai prediction đều sai vẫn là kết quả không tốt.

### 11.4. Permutation test cho nuisance metadata

Có thể kiểm tra quan hệ label-metadata bằng cách hoán vị metadata trong train split rồi so sánh probe score. Việc hoán vị phải giữ đúng đơn vị độc lập nếu dữ liệu có group. Đây là kiểm tra association, không chứng minh causal effect.

~~~python
def permutation_association_test(
    X_train_metadata,
    y_train,
    X_eval_metadata,
    y_eval,
    estimator,
    score_fn,
    n_permutations=200,
    seed=0,
):
    from sklearn.base import clone

    rng = np.random.default_rng(seed)
    X_train_metadata = X_train_metadata.reset_index(drop=True)
    X_eval_metadata = X_eval_metadata.reset_index(drop=True)
    y_train = np.asarray(y_train)
    y_eval = np.asarray(y_eval)

    if len(X_train_metadata) != len(y_train):
        raise ValueError("Training metadata and labels must have equal length")
    if len(X_eval_metadata) != len(y_eval):
        raise ValueError("Evaluation metadata and labels must have equal length")
    if n_permutations < 1:
        raise ValueError("n_permutations must be at least 1")

    observed_model = clone(estimator)
    observed_model.fit(X_train_metadata, y_train)
    observed_score = score_fn(
        y_eval,
        observed_model.predict(X_eval_metadata),
    )

    null_scores = []
    for _ in range(n_permutations):
        shuffled = rng.permutation(y_train)
        model = clone(estimator)
        model.fit(X_train_metadata, shuffled)
        null_scores.append(
            score_fn(y_eval, model.predict(X_eval_metadata))
        )

    null_scores = np.asarray(null_scores)
    p_value = (
        1 + np.sum(null_scores >= observed_score)
    ) / (n_permutations + 1)

    return {
        "observed_score": float(observed_score),
        "null_mean": float(null_scores.mean()),
        "p_value": float(p_value),
        "null_scores": null_scores,
    }
~~~

Đoạn code dùng train split để fit và evaluation split độc lập để tính score; nếu dữ liệu theo group, hãy tạo split theo group và permutation phải tôn trọng group structure. Phép thử chỉ kiểm tra association dự đoán được từ metadata, không diễn giải p-value như bằng chứng feature có quan hệ nhân quả.

## 12. Kiểm tra attribution và occlusion

### 12.1. Input occlusion

Với ảnh, che từng patch hoặc vùng:
- tính output gốc;
- thay vùng bằng baseline hợp lý;
- tính output mới;
- đo thay đổi logit/probability.

Với văn bản, có thể mask span; với âm thanh, mute hoặc thay đoạn; với time series, thay một window bằng baseline; với graph, ablate node/edge hoặc feature.

### 12.2. Baseline của perturbation

Baseline cần phù hợp modality:
- ảnh: inpainting, blur hoặc background replacement;
- audio: noise nền/segment imputation;
- text: mask token hoặc paraphrase có giữ nghĩa;
- time series: interpolation/seasonal baseline;
- graph: remove node/edge theo quy tắc hợp lệ.

Một baseline không tự nhiên có thể tạo out-of-distribution artifacts. Nên thử nhiều baseline hoặc dùng perturbation tự nhiên hơn.

### 12.3. Attribution stability

Thử:
- nhiều random seeds;
- nhiều baseline;
- nhiều layer;
- nhiều perturbation magnitudes;
- các mẫu cùng class nhưng khác environment.

Nếu attribution thay đổi mạnh giữa các cấu hình, không nên dựa vào một heatmap để kết luận.

### 12.4. Sanity checks

Có thể kiểm tra attribution bằng:
- randomize model weights;
- randomize labels và retrain;
- so attribution trước/sau khi randomize;
- kiểm tra sensitivity với input perturbations.

Nếu saliency gần như không đổi khi randomize model, phương pháp attribution có thể đang phản ánh cấu trúc input hoặc prior của thuật toán hơn là model đã học.

## 13. Đánh giá sau khi giảm shortcut

### 13.1. Bảng so sánh tối thiểu

| Model | IID accuracy | OOD accuracy | Worst-group | Counterfactual consistency | NLL/ECE |
| --- | ---: | ---: | ---: | ---: | ---: |
| ERM baseline | ... | ... | ... | ... | ... |
| Balanced sampling | ... | ... | ... | ... | ... |
| Augmentation | ... | ... | ... | ... | ... |
| Reweighting/Group DRO | ... | ... | ... | ... | ... |
| Invariant/domain method | ... | ... | ... | ... | ... |

Không phải mọi phương pháp đều cải thiện tất cả metric. Một model có thể giảm IID score nhẹ nhưng cải thiện OOD/worst-group. Trade-off cần được báo minh bạch.

### 13.2. Confidence intervals

Dùng bootstrap hoặc repeated seeds theo đơn vị độc lập:
- image: patient/site/video nếu có cluster;
- audio: speaker/recording;
- text: author/source/document;
- time series: entity/series/time block;
- graph: graph/source.

Không bootstrap từng frame hoặc token như IID nếu chúng phụ thuộc trong cùng sequence.

### 13.3. Stress test theo mức độ

Tạo nhiều mức nuisance severity:
- background similarity tăng dần;
- noise SNR giảm dần;
- text template thay đổi;
- sensor drift tăng;
- graph degree distribution đổi.

Vẽ metric theo severity. Một điểm OOD duy nhất không cho biết ngưỡng suy giảm và mức độ nhạy.

### 13.4. Calibration theo group

Mô hình có thể đạt accuracy tương tự nhưng confidence khác nhau giữa groups. Báo NLL/ECE/Brier theo environment nếu xác suất được dùng trong quyết định downstream. Không chỉ kiểm tra global calibration.

### 13.5. Regression và continuous outcomes

Với regression, có thể đánh giá:
- MAE/RMSE theo group;
- error gap;
- residual shift;
- sensitivity khi nuisance thay đổi;
- coverage của prediction intervals nếu model xuất uncertainty.

Không dùng accuracy hoặc worst-group classification metric cho regression nếu chưa định nghĩa cách chuyển đổi.

## 14. Trade-off và giới hạn của các phương pháp

### 14.1. Xóa feature có thể làm mất tín hiệu hợp lệ

Một biến có thể vừa chứa shortcut vừa chứa thông tin mục tiêu. Ví dụ ánh sáng vừa là domain nuisance vừa liên quan tới điều kiện quan sát thực tế. Xóa toàn bộ có thể làm model kém trong production.

### 14.2. Augmentation có thể tạo domain không thực

Background replacement hoặc time warping quá mạnh có thể tạo dữ liệu không tự nhiên. Mô hình có thể học artifact của augmentation mới.

### 14.3. Group balancing thay đổi prevalence

Balanced sampling làm thay đổi phân phối train. Nếu production prevalence khác, cần calibration hoặc threshold policy phù hợp và đánh giá trên test đại diện.

### 14.4. Group DRO có thể overfit group nhỏ

Worst-group objective nhạy với nhóm có ít mẫu hoặc nhãn nhiễu. Cần:
- min support;
- regularization;
- group validation;
- theo dõi loss variance;
- xác minh taxonomy.

### 14.5. Invariance không phải mục tiêu tuyệt đối

Một số environment features là cần thiết. Ví dụ dự báo nhu cầu năng lượng có thể cần mùa hoặc giờ trong ngày. Ép representation bất biến với mọi domain feature sẽ loại bỏ tín hiệu hợp lệ.

Mục tiêu là bất biến đối với những thay đổi không nên ảnh hưởng quyết định theo định nghĩa tác vụ, không phải bất biến với mọi biến đầu vào.

## 15. Quy trình kiểm tra shortcut learning

1. **Định nghĩa deployment task:** target, prediction time, environments và thông tin hợp lệ tại inference.
2. **Liệt kê shortcut hypotheses:** background, source, device, speaker, timestamp, length, graph size...
3. **Audit dữ liệu:** class distribution theo group/source/time và duplicate/leakage.
4. **Tạo baseline ERM:** lưu metric IID và per-group.
5. **Train nuisance-only probes:** kiểm tra metadata hoặc feature nghi ngờ có dự đoán nhãn không.
6. **Thiết kế split khó:** group-held-out, environment-held-out, temporal hoặc compositional.
7. **Chạy ablation:** inference masking và retraining ablation.
8. **Tạo counterfactual pairs:** chỉ thay nuisance factor, giữ nhãn theo định nghĩa tác vụ.
9. **Kiểm tra attribution:** dùng saliency/occlusion như giả thuyết và chạy sanity checks.
10. **Đo robustness:** IID/OOD, worst-group, counterfactual consistency, severity curves.
11. **Chọn biện pháp:** sửa dữ liệu, augmentation, balancing, reweighting, Group DRO hoặc invariant methods.
12. **Ablation remediation:** chỉ thay một thành phần mỗi lần khi có thể.
13. **Đánh giá trade-off:** task quality, group quality, calibration, compute và data cost.
14. **Lưu provenance:** split IDs, environments, transformation configs, seeds và model version.
15. **Theo dõi production:** drift, subgroup metrics và failure examples theo thời gian.

### 15.1. Mẫu báo cáo shortcut audit

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| Task/deployment context | ... |
| Suspected shortcut | ... |
| Why it may correlate with label | ... |
| Data source/environment | ... |
| IID split protocol | ... |
| Group/OOD split protocol | ... |
| Nuisance-only probe | ... |
| Inference ablation | ... |
| Retraining ablation | ... |
| Counterfactual transformation | ... |
| Counterfactual validity check | ... |
| IID/OOD metrics | ... |
| Worst-group and group gap | ... |
| Calibration by group | ... |
| Attribution sanity checks | ... |
| Mitigation method | ... |
| Side effects/trade-offs | ... |
| Remaining risks | ... |

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ xem random IID test | Shortcut còn nguyên ở test | Thêm group/environment-held-out splits |
| Gọi mọi correlated feature là confounder | Sai diễn giải nhân quả | Dựng causal hypothesis theo quy trình dữ liệu |
| Chỉ nhìn heatmap | Nhầm attribution với causal evidence | Intervention, ablation và held-out environments |
| Dùng metadata test để tune | Leakage | Định nghĩa audit protocol và split trước |
| Background swap làm ảnh méo | Đo artifact của transform | Kiểm tra tính tự nhiên/label preservation |
| Chỉ báo average accuracy | Che worst-group failure | Báo per-group và worst-group metrics |
| Chỉ dùng nuisance-only baseline trên random split | Probe học source ID dễ dàng | Thêm group-held-out evaluation |
| Che feature ở inference rồi kết luận model đã sửa | Chỉ đo model hiện tại | Retrain ablation và đánh giá lại |
| Cân bằng group mà không kiểm tra prevalence | Train/test mismatch | Báo balanced và deployment-weighted metrics |
| Dùng Group DRO với group quá nhỏ | Overfit/noisy gradients | Support threshold, regularization và validation |
| Augmentation phá semantics | Nhãn không còn đúng | Domain review và label-preservation tests |
| Bỏ timestamp mà bỏ cả seasonality hữu ích | Mất tín hiệu hợp lệ | Phân biệt nuisance proxy và temporal target |
| Binning tùy ý sau khi xem test | Audit không còn độc lập | Chốt taxonomy/binning trước |
| Counterfactual không giữ nhãn | Kết quả consistency vô nghĩa | Xác minh invariance theo định nghĩa task |
| Không kiểm tra duplicate/near-duplicate | Leakage làm metric ảo | Dedup theo nguồn/group |
| Chỉ test một OOD domain | Khái quát hóa quá mức | Nhiều environment và seeds |
| Không báo sample support | Worst-group metric thiếu tin cậy | Báo count và uncertainty |
| Coi invariant learning là causal discovery | Khẳng định quá mức | Báo giả định và kiểm tra can thiệp |

## 17. Bài tập và tự đối chiếu

### 17.1. Đề bài

1. Định nghĩa shortcut learning và nêu một ví dụ không liên quan đến ảnh.
2. Phân biệt spurious correlation, nuisance feature và confounder.
3. Vì sao ERM có thể học background thay vì object?
4. Một mô hình X-quang đạt accuracy cao trên random split nhưng giảm mạnh ở hospital-held-out test. Nêu hai giả thuyết shortcut.
5. Vì sao nuisance-only baseline có ích?
6. Phân biệt inference ablation và retraining ablation.
7. Một counterfactual background swap làm prediction đổi class. Khi nào đây là bằng chứng nhạy với shortcut?
8. Vì sao saliency map không đủ để chứng minh mô hình dựa vào feature nào?
9. Tính OOD gap nếu IID accuracy là 0,94 và OOD accuracy là 0,71.
10. Một model có group accuracies 0,92; 0,88; 0,60. Worst-group accuracy và group gap là bao nhiêu?
11. Vì sao random transition split không phù hợp cho time series hoặc trajectory data?
12. Group DRO tối ưu mục tiêu nào?
13. Vì sao augmentation có thể làm giảm hiệu suất nếu phép biến đổi phá nhãn?
14. Với graph classification, node count có thể trở thành shortcut như thế nào?
15. Một mô hình đa phương thức đạt tốt khi có text nhưng thất bại khi text missing. Cần kiểm tra gì?
16. Nêu ba metric nên báo ngoài average accuracy khi audit shortcut.
17. Khi nào invariant learning có thể loại bỏ tín hiệu hợp lệ?
18. Đề xuất một protocol kiểm tra shortcut cho mô hình audio event classification.

### 17.2. Tự đối chiếu

1. Shortcut learning là dùng dấu hiệu dễ dự đoán nhưng không bền vững với mục tiêu triển khai. Ví dụ mô hình speech emotion dựa vào speaker identity thay vì prosody/nội dung cảm xúc.
2. Spurious correlation là tương quan không ổn định; nuisance feature là yếu tố không phải target nhưng ảnh hưởng input; confounder là biến có quan hệ nhân quả với cả predictor và outcome trong một causal model.
3. Background tương quan mạnh với label và có thể dễ học hơn hình thái object; ERM chỉ tối ưu loss train nên không ưu tiên tính bền vững.
4. Watermark/viền máy chụp mã hóa hospital; device protocol hoặc patient population khác nhau làm nhãn tương quan với site.
5. Nó đo xem dấu hiệu nghi ngờ có tự dự đoán nhãn trong dataset hay không; score cao là cảnh báo về shortcut availability.
6. Inference ablation can thiệp vào input của model đã train; retraining ablation huấn luyện model mới khi feature bị loại khỏi dữ liệu.
7. Khi phép đổi chỉ thay nuisance factor và giữ nguyên target semantics/label. Cần xác minh transform tự nhiên và không tạo artifact.
8. Attribution là tín hiệu phụ thuộc model/gradient/baseline, không chứng minh quan hệ nhân quả; cần intervention và evaluation ngoài môi trường gốc.
9. \(0,94-0,71=0,23\), tức giảm 23 điểm phần trăm.
10. Worst-group accuracy là 0,60; group gap là \(0,92-0,60=0,32\).
11. Các bước gần nhau và cùng episode phụ thuộc; random split có thể đặt bản ghi gần trùng ở cả train/test, tạo leakage.
12. Tối thiểu hóa worst-group expected loss bằng cách tối đa hóa theo phân phối trọng số trên các group.
13. Nếu transform làm thay đổi class semantics, model nhận input và label không còn nhất quán; augmentation trở thành nguồn label noise.
14. Nếu generator tạo graph size khác nhau theo class, model có thể dự đoán bằng số node mà không học cấu trúc quan hệ.
15. Kiểm tra modality ablation, text leakage/answer cues, missingness pattern, gating/cross-attention dependence và fallback performance khi chỉ còn audio.
16. Worst-group accuracy, OOD gap, counterfactual consistency, calibration theo group, failure rate hoặc robustness theo severity.
17. Nếu feature thay đổi theo environment nhưng thực sự mang tín hiệu dự báo hợp lệ trong deployment, ép invariance có thể loại bỏ thông tin đó.
18. Ghi source/microphone/speaker metadata; tạo speaker/device-held-out splits; train noise-only/device-only probes; thay noise/channel trong counterfactual pairs; báo event metrics và worst-group theo speaker/device; kiểm tra OOD recording conditions.

## 18. Checklist kiểm tra shortcut learning

- [ ] Đã định nghĩa target, prediction time và deployment environments.
- [ ] Đã liệt kê feature mục tiêu và nuisance/shortcut hypotheses.
- [ ] Đã phân biệt correlation với causal/confounding hypothesis.
- [ ] Đã audit class distribution theo source, site, device, time và annotator.
- [ ] Đã kiểm tra duplicate, near-duplicate và data leakage.
- [ ] Đã xây baseline ERM và ghi IID metrics.
- [ ] Đã thử nuisance-only probes hoặc metadata-only baselines.
- [ ] Đã tạo group-held-out và environment-held-out splits.
- [ ] Đã tạo temporal/compositional splits khi phù hợp.
- [ ] Đã thử inference ablation và retraining ablation.
- [ ] Đã tạo counterfactual pairs có kiểm tra label preservation.
- [ ] Đã dùng attribution như giả thuyết, kèm sanity checks.
- [ ] Đã báo OOD gap, worst-group và group gap.
- [ ] Đã báo sample counts và uncertainty theo group.
- [ ] Đã kiểm tra calibration và failure rates theo environment.
- [ ] Đã chọn mitigation phù hợp: data, augmentation, balancing, reweighting, Group DRO hoặc invariance.
- [ ] Đã xác minh augmentation không phá semantics.
- [ ] Đã đo trade-off giữa IID, OOD, safety và compute.
- [ ] Đã lưu split IDs, environment taxonomy, seeds và transformation configs.
- [ ] Đã lập kế hoạch theo dõi shortcut/drift sau triển khai.

**Kết luận:** Shortcut learning xảy ra khi mô hình dựa vào dấu hiệu dễ dự đoán nhưng không ổn định với mục tiêu triển khai. Muốn phát hiện đáng tin cậy, cần bắt đầu từ giả thuyết về cách dữ liệu được tạo, kiểm tra metadata và nuisance-only baselines, sau đó dùng group/environment splits, ablation và counterfactual tests. Saliency có thể gợi ý nơi cần điều tra nhưng không thay thế can thiệp. Hiệu quả khắc phục phải được xác nhận bằng IID, OOD, worst-group, calibration và robustness metrics; không có một phương pháp augmentation hay invariance nào bảo đảm loại bỏ mọi shortcut trong mọi môi trường.
